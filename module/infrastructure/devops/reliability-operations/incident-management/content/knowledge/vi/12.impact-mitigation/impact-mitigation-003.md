# Vô hiệu hóa tính năng bằng feature flag

Trong quản lý sự cố dịch vụ (*Incident Management*), đôi khi cách giảm tác động nhanh nhất là **ngừng chạy một tính năng gây lỗi** để giữ cho luồng nghiệp vụ quan trọng tiếp tục hoạt động. *Feature flag* là một cơ chế thường được dùng để làm việc này: hệ thống kiểm tra một giá trị cấu hình khi xử lý yêu cầu và quyết định đi vào nhánh chức năng nào, từ đó có thể tắt một phần hành vi mà không cần phát hành lại toàn bộ ứng dụng.

Bài học thuộc chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`. Việc tắt tính năng phải gắn với đánh giá mức nghiêm trọng, điều phối *Incident Command*, xác minh khôi phục, truyền thông khẩn cấp và xử lý nguyên nhân qua postmortem không đổ lỗi, cải tiến runbook, diễn tập ứng phó. Đây là một **biện pháp giảm thiểu**, không tự động đồng nghĩa đã sửa lỗi tận gốc.

**Mục tiêu học tập**

- Hiểu feature flag và vai trò của *kill switch* trong ứng cứu sự cố.
- Đánh giá điều kiện tiên quyết để thao tác OFF an toàn, tác động tới từng nhóm người dùng và các phụ thuộc.
- Tổ chức quy trình quyết định, tắt flag, kiểm chứng hiệu lực, hoàn tác hoặc tiếp tục giảm thiểu nếu biện pháp thất bại.
- Phân biệt trạng thái cấu hình, trạng thái đang chạy trên các instance và kết quả phục hồi dịch vụ.
- Ghi quyết định, truyền thông tác động và quản lý vòng đời flag sau sự cố.

## 1. Feature flag là gì và khi nào dùng làm kill switch?

**Feature flag** (còn gọi là *feature toggle*) là một điểm ra quyết định trong mã hoặc cấu hình vận hành, điều khiển việc thực thi một hành vi. Thay vì phát hành lại mỗi khi muốn ngừng chức năng, người có quyền có thể đổi giá trị flag trên nền tảng quản lý cấu hình; ứng dụng sẽ dùng giá trị đó khi đánh giá đường xử lý.

Ví dụ: trang chi tiết sản phẩm đang tải thêm đề xuất cá nhân hóa. Khi dịch vụ gợi ý bị chậm và kéo độ trễ trang tăng mạnh, đội trực có thể tắt flag `product.recommendations.enabled` để trang tiếp tục hiển thị sản phẩm, giá và nút mua hàng **mà không gọi dịch vụ gợi ý**.

*Kill switch* là cách dùng flag nhằm **vô hiệu hóa nhanh một nhánh hành vi có nguy cơ gây hại**. Nó có thể là một flag riêng được thiết kế cho ứng cứu, hoặc một release flag đã được chuẩn bị sẵn và thử nghiệm đường OFF.

### Các kiểu flag và ý nghĩa trong sự cố

| Kiểu flag | Mục đích bình thường | Khả năng dùng khi có sự cố |
|---|---|---|
| **Release flag** | Bật dần chức năng mới, tách deploy khỏi release | Tắt đường mới, quay về đường đã kiểm chứng khi còn tương thích |
| **Operational/kill switch** | Ngừng nhanh hành vi hoặc phụ thuộc có rủi ro | Thường phù hợp nhất cho giảm thiểu nếu thiết kế OFF an toàn |
| **Experiment flag** | Phân chia nhóm A/B, đo thử nghiệm | Có thể đưa nhóm lỗi về nhánh đối chứng, nhưng phải tính tới trạng thái đã sinh |
| **Permission/entitlement flag** | Gắn quyền tính năng với tài khoản hoặc gói dịch vụ | **Không** tùy tiện tắt hoặc dùng thay cơ chế xác thực/phân quyền; có thể làm sai cam kết và quyền truy cập |

**Flag không phải công tắc thần kỳ:** nếu mã ứng dụng không kiểm tra flag tại điểm cần thiết, hoặc khi OFF vẫn gọi phụ thuộc hỏng, đổi flag sẽ không giải quyết sự cố. Flag cũng không tự dừng các tác vụ đã vào hàng đợi, không tự hoàn tác ghi dữ liệu và không bảo đảm các máy khách nhận cấu hình mới ngay lập tức.

## 2. Điều kiện để một flag thực sự giúp giảm thiểu tác động

Một feature flag nên được thiết kế **trước sự cố** với các đặc tính có thể kiểm chứng:

1. **Nhánh OFF có hành vi rõ ràng.** Tắt gợi ý vẫn hiển thị sản phẩm; tắt tính năng ghi bổ sung vẫn giữ dữ liệu cốt lõi nhất quán. Không để trạng thái OFF trả lỗi 500 hoặc trỏ sang một nhánh chưa từng thử nghiệm.
2. **Kiểm soát đúng nơi.** Flag ở backend cần thực sự ngăn lời gọi/ghi dữ liệu nguy hiểm. Chỉ ẩn nút trên giao diện không ngăn được API, ứng dụng cũ hay job nền tiếp tục gọi.
3. **Không phụ thuộc cứng vào thành phần đang lỗi.** Nếu việc đọc flag cần gọi dịch vụ quản lý flag đang mất kết nối, phải biết hành vi mặc định, cache và thời gian hết hạn. Giá trị mặc định cần chọn theo **an toàn của luồng cụ thể**, không có quy tắc OFF cho mọi chức năng.
4. **Biết phạm vi tác động.** Có thể tắt toàn cục, theo vùng, tenant, nhóm người dùng, môi trường hoặc từng phần trăm lưu lượng. Các nhóm khác nhau có thể nhận cấu hình khác nhau do quy tắc ưu tiên.
5. **Có bằng chứng flag đã có hiệu lực.** Hệ thống quan sát được giá trị thực tế ứng dụng đang đánh giá, tỉ lệ thực thi nhánh mới, lỗi và độ trễ của luồng người dùng.
6. **Quyền đổi cấu hình và nhật ký kiểm toán.** Người trực được cấp quyền phù hợp, mỗi thay đổi ghi lại ai, khi nào, giá trị trước/sau, lý do và sự cố liên quan.
7. **Có cách thử và bật lại an toàn.** Đường OFF/ON được kiểm thử trong môi trường thích hợp; quy trình tái kích hoạt dùng rollout có kiểm soát nếu tính năng còn rủi ro.

### Ba lớp trạng thái phải phân biệt

| Lớp | Câu hỏi xác minh | Ví dụ |
|---|---|---|
| **Cấu hình mong muốn** | Bảng điều khiển ghi flag là OFF chưa? | `product.recommendations.enabled=false` được lưu lúc 10:12 |
| **Hiệu lực thực tế** | Backend, worker, edge và client đang đánh giá giá trị nào? | 98% request đã đi nhánh OFF; một vùng còn cache cũ |
| **Tác động người dùng** | Lỗi, độ trễ, số giao dịch thành công và dữ liệu đã cải thiện chưa? | p95 trang sản phẩm giảm, nhưng một nhóm khách hàng vẫn bị lỗi |

**Thao tác đổi giá trị thành công chỉ chứng minh lớp thứ nhất.** Kết luận “đã giảm thiểu thành công” đòi hỏi đo lớp thứ hai và lớp thứ ba.

## 3. Thiết kế nhánh OFF: giảm lỗi mà không phá luồng chính

### Ví dụ mã giả cho tính năng tùy chọn

Ví dụ Python dưới đây minh họa cách đặt điểm kiểm tra flag tại **backend** trước khi gọi dịch vụ gợi ý. Đây là mã mô tả kiến trúc, không phải đoạn tích hợp trực tiếp với một SDK cụ thể.

```python
def build_product_page(request, feature_flags, catalog, recommender):
    # Dữ liệu cốt lõi được lấy độc lập với tính năng tùy chọn.
    product = catalog.get_product(request.product_id)

    # Flag được đánh giá tại backend, đúng phạm vi tenant.
    recommendations_enabled = feature_flags.evaluate(
        "product.recommendations.enabled",
        context={"tenant_id": request.tenant_id},
        default=False,  # Chỉ an toàn vì gợi ý là tùy chọn.
    )

    recommendations = []
    if recommendations_enabled:
        # Trong triển khai thật cần timeout, circuit breaker và quan sát lỗi.
        recommendations = recommender.for_product(request.product_id)

    return render_page(
        product=product,
        recommendations=recommendations,
    )
```

Ở đây, nhánh OFF trả danh sách gợi ý rỗng và **không gọi `recommender`**; chức năng sản phẩm chính vẫn tồn tại. Giá trị `default=False` chỉ phù hợp vì đây là chức năng tùy chọn, và phải được kiểm thử khi SDK hoặc nguồn cấu hình không thể truy cập.

Không sao chép mặc định này sang các cờ liên quan đến **xác thực, phân quyền, chặn gian lận, kiểm tra tuân thủ hay tính đúng đắn giao dịch**. Với những hành vi đó, lựa chọn khi nguồn flag lỗi phải được phân tích theo mô hình rủi ro và thiết kế an toàn riêng; mất kết nối với dịch vụ flag tuyệt đối không được làm bỏ qua kiểm soát bảo vệ.

### Trường hợp OFF vẫn có thể gây lỗi

- Giao diện ẩn nút nhưng backend và tác vụ nền vẫn ghi dữ liệu theo đường mới.
- Nhánh OFF ít được sử dụng và không tương thích schema/database sau các thay đổi gần đây.
- Việc tắt luồng ghi làm phát sinh trạng thái “đã nhận yêu cầu” nhưng không có tác vụ nào xử lý.
- Có người dùng dở dang một phiên giao dịch cũ; thay đổi logic giữa chừng tạo kết quả không nhất quán.
- Flag SDK dùng dữ liệu cache trong thời gian dài; phiên bản ứng dụng cũ không có điểm kiểm tra.
- Các flag phụ thuộc hoặc rule ưu tiên ghi đè cấu hình OFF; ví dụ tenant override vẫn bật.
- OFF làm tăng tải bất thường vào fallback hoặc vùng dự phòng, gây sự cố dây chuyền.

Do đó, khi đánh giá flag, phải xem cả **đường ON, đường OFF, các tác vụ đang chạy và trạng thái đã được tạo ra**.

## 4. Chọn phạm vi vô hiệu hóa: ít tác động nhất mà vẫn hiệu quả

Không phải mọi sự cố đều nên tắt flag trên toàn bộ người dùng. Trước khi đổi, cần tìm vùng hoặc nhóm chịu lỗi, nơi feature được thực thi và các quy tắc phân phối cấu hình.

| Phạm vi | Khi phù hợp | Điểm cần kiểm tra |
|---|---|---|
| **Một tenant/nhóm** | Lỗi xuất hiện theo dữ liệu hoặc tính năng của nhóm cụ thể | Rule ưu tiên, khả năng định danh đúng nhóm, tính công bằng và thông báo |
| **Một vùng** | Lỗi hạ tầng/phụ thuộc tập trung tại một region | Định tuyến người dùng xuyên vùng, dữ liệu đồng bộ, job nền |
| **Một phần trăm lưu lượng** | Muốn kiểm chứng có kiểm soát khi bật lại | Phân nhóm ổn định, session stickiness, lượng mẫu đủ để phát hiện lỗi |
| **Toàn cục** | Lỗi ảnh hưởng rộng hoặc có nguy cơ gây tổn hại lan rộng | Mất chức năng với tất cả khách hàng, hỗ trợ khách hàng, dịch vụ hạ nguồn |

**Chọn phạm vi nhỏ nhất đủ chặn nguồn gây hại.** Nếu nguy cơ là ghi sai dữ liệu hoặc trừ tiền trùng ở mọi vùng, tắt toàn cục có thể cần thiết dù làm giảm tính sẵn sàng. Ngược lại, một nhánh gợi ý chỉ hỏng tại một vùng có thể được cô lập cục bộ khi rule được kiểm chứng.

Với flag có rollout theo phần trăm, cần hiểu rõ thuật toán phân nhóm ổn định theo người dùng/session. Một thay đổi rule có thể đẩy người dùng giữa các nhánh xử lý, dẫn tới trải nghiệm hoặc trạng thái dở dang; trong luồng giao dịch, tránh thay đổi nhánh giữa chừng khi chưa có chiến lược tương thích.

## 5. Quy trình vô hiệu hóa feature flag trong Incident Command

```mermaid
flowchart TD
    A["Xác nhận tác động và chức năng nghi gây lỗi"] --> B["Xác minh flag điều khiển đúng nhánh thực thi"]
    B --> C{"Nhánh OFF an toàn và có thể đo?"}
    C -->|Có| D["IC thống nhất phạm vi, owner, ngưỡng dừng"]
    C -->|Chưa| E["Thu thêm bằng chứng hoặc chọn biện pháp giảm thiểu khác"]
    E --> B
    D --> F["Ghi trạng thái trước, đổi flag trong hệ thống có audit"]
    F --> G["Xác minh cấu hình lan tới các điểm đánh giá"]
    G --> H{"Tác động giảm và dữ liệu vẫn đúng?"}
    H -->|Chưa| I["Dừng, khôi phục giá trị hoặc chuyển phương án an toàn"]
    I --> B
    H -->|Có| J["Theo dõi, đối soát, truyền thông suy giảm"]
    J --> K["Điều tra lỗi, kiểm thử sửa chữa, bật lại có kiểm soát"]
    K --> L["Gỡ workaround, cập nhật runbook và postmortem"]
```

### Bước 1 — Xác định tác động và giả thuyết

Ghi nhận lúc bắt đầu, nhóm người dùng bị ảnh hưởng, chức năng đang lỗi, mức nghiêm trọng theo quy ước SEV của tổ chức, tốc độ lan rộng và tín hiệu đo. Tạo giả thuyết cụ thể: “Lời gọi recommendation service khi bật phiên bản mới làm trang sản phẩm timeout”, thay vì “ứng dụng chậm”.

Đo đường nền trước thay đổi: tỉ lệ lỗi, p95/p99, số yêu cầu gọi phụ thuộc, thời gian hiển thị trang, các luồng mua hàng cốt lõi và hiện trạng backlog nếu có.

### Bước 2 — Kiểm tra tính phù hợp và tính an toàn của OFF

Trước khi bấm nút, người phụ trách kỹ thuật xác nhận:

1. Flag chính xác, môi trường chính xác và rule đang có hiệu lực; giá trị trước thay đổi được ghi lại.
2. Điều kiện OFF thực sự ngừng nhánh gây lỗi, bao gồm backend, job nền và các kênh gọi có liên quan; nếu không, giới hạn rõ phần **không** được kiểm soát bởi flag.
3. Đường OFF đã được kiểm thử với schema, API, định dạng dữ liệu và phiên bản client hiện tại.
4. Không ngăn thao tác cốt lõi hoặc bỏ qua kiểm soát bảo vệ; nếu buộc phải suy giảm chức năng, biết thông điệp dành cho người dùng.
5. Có cách đo hiệu lực của thay đổi và tín hiệu bắt buộc dừng/đánh giá lại.
6. Có đường quay lại giá trị trước nếu thay đổi xấu đi; hiểu rằng bật lại **không hoàn tác dữ liệu** đã ghi hoặc xóa.

Với sự cố nghiêm trọng, thời gian kiểm tra nên được giới hạn theo mức nguy cấp, nhưng những ràng buộc an toàn dữ liệu và bảo mật thiết yếu vẫn phải được đảm bảo. Nếu OFF chưa từng được thử, cần xem nó là thay đổi có rủi ro, không mặc định là an toàn chỉ vì thao tác đơn giản.

### Bước 3 — Chốt vai trò và thông tin quyết định

- **Incident Commander (IC):** điều phối mức ưu tiên, phạm vi vô hiệu hóa, người chịu trách nhiệm, mốc cập nhật và quyết định khi kết quả không đạt kỳ vọng.
- **Technical lead/on-call:** xác nhận flag, nhánh OFF, phụ thuộc, thực hiện thay đổi và đo trạng thái trước/sau.
- **Communications lead:** thông báo ảnh hưởng và phần chức năng tạm dừng cho nhóm hỗ trợ và các bên liên quan, đồng thời đặt mốc thông tin tiếp theo.
- **Chuyên gia nghiệp vụ/dữ liệu/bảo mật (khi cần):** đánh giá các hậu quả khó đảo ngược và cách xử lý dữ liệu tồn.

Một người có thể kiêm vai trò ở sự cố nhỏ, nhưng cần ghi rõ ai có quyền ra quyết định và ai đã thực hiện thao tác để tránh thay đổi chồng chéo.

### Bước 4 — Ghi trạng thái trước và thực hiện một thay đổi có kiểm soát

Ghi **tên flag, môi trường, rule, phạm vi, giá trị cũ, giá trị mới, phiên bản cấu hình, thời điểm, người thực hiện và incident ID**. Dùng giao diện/API quản lý flag đã được tổ chức cấp quyền và có audit log. Nếu có chế độ kiểm tra chéo đối với thay đổi toàn cục hoặc rủi ro cao, tuân theo quy trình khẩn cấp.

Chỉ thay một nhóm rule được hiểu rõ mỗi lần nếu điều kiện cho phép, để còn quy kết được hiệu quả. Việc chuyển `enabled=true` thành `false` là bước thực hiện; đừng đánh dấu sự cố đã khôi phục ngay tại đây.

### Bước 5 — Xác nhận flag có hiệu lực trên đường xử lý

Cần phân biệt **thời điểm lưu cấu hình** và **thời điểm ứng dụng dùng giá trị mới**. Tùy kiến trúc, cấu hình có thể lan qua streaming, polling, cache hoặc bundle trong client; việc lan truyền có thể có độ trễ và không đồng đều.

Kiểm tra bằng các tín hiệu phù hợp:

- Metric/log không chứa dữ liệu nhạy cảm về số lần đánh giá flag theo biến thể và vùng/phiên bản, với nhãn được giới hạn để tránh cardinality cao.
- Tần suất gọi dịch vụ bị tắt giảm đúng dự kiến; không chỉ nhìn dashboard của nhà cung cấp flag.
- Các instance, worker, client và vùng quan trọng đang áp dụng giá trị OFF theo thiết kế.
- Không có rule riêng hoặc cache cũ tiếp tục để một phần người dùng đi vào nhánh lỗi.

Nếu không đo trực tiếp biến thể flag, có thể dùng trace được lấy mẫu, luồng thử nghiệm hoặc tỉ lệ gọi phụ thuộc để tăng độ tin cậy; nêu rõ điều gì vẫn chưa được xác minh.

### Bước 6 — Xác nhận giảm thiểu và xử lý hậu quả còn lại

So sánh chỉ số trước/sau trên cùng tập người dùng và thời gian đủ để quan sát. Kiểm tra **tác động người dùng**: trang tải được, API cốt lõi thành công, tỉ lệ đơn hàng hợp lệ, lỗi hạ nguồn giảm. Đồng thời kiểm tra **dữ liệu và công việc tồn**: hàng đợi, timeout, retry, session đang xử lý, tính đúng đắn các giao dịch đã khởi tạo.

Nếu lỗi không giảm hoặc phát sinh vấn đề mới, IC quyết định theo ngưỡng dừng đã thống nhất: hoàn tác flag khi **an toàn**, thu hẹp tác động hoặc chuyển sang rollback, rate limiting, circuit breaker, cô lập phụ thuộc. Không cố bật tắt nhiều lần vô kiểm soát làm khó phân tích nguyên nhân và làm người dùng đổi trạng thái liên tục.

Khi dịch vụ chính đã phục hồi nhưng tính năng phụ vẫn OFF, thông báo **đã giảm thiểu/khôi phục có suy giảm**, kèm phần chức năng chưa khả dụng và người theo dõi. Không tuyên bố “đã sửa triệt để” nếu mã nguồn lỗi còn đó.

## 6. Minh họa: tắt gợi ý sản phẩm để bảo vệ trang bán hàng

Tình huống sau **chỉ là giả định đào tạo**; các số liệu là ví dụ để thực hành quy trình, không phải SLO hoặc ngưỡng chuẩn cho mọi hệ thống.

Một bản phát hành mới bật `product.recommendations.enabled` cho toàn bộ người dùng. Recommendation API đôi lúc mất 4–6 giây trả kết quả; ứng dụng đợi đồng bộ nên trang sản phẩm cũng chậm theo. Khách hàng khó thêm hàng vào giỏ, trong khi dữ liệu sản phẩm và tồn kho vẫn đúng.

| Mốc giả định | Quan sát và thao tác | Cách hiểu |
|---|---|---|
| 10:05 | p95 tải trang sản phẩm tăng từ 450 ms lên 5,2 giây; giảm tỉ lệ thêm hàng vào giỏ | Tác động chức năng chính, cần xử lý |
| 10:08 | On-call xác nhận trace bị chặn khi chờ Recommendation API; nhánh OFF bỏ qua lời gọi này | Có cơ sở chọn kill switch |
| 10:10 | IC đồng ý tắt flag toàn cục; kỹ thuật viên lưu trạng thái cũ, đổi ON → OFF và ghi audit | **Đã thực hiện giảm thiểu**, chưa xác nhận hiệu lực |
| 10:12 | Metrics cho thấy phần lớn lượt tải trang không còn gọi Recommendation API; kiểm tra một vùng còn cache cũ | Xác minh mức độ lan truyền, xử lý nhóm chưa nhận cấu hình |
| 10:17 | p95 giảm còn 600 ms, thêm hàng vào giỏ ổn định; kiểm tra giá, tồn kho và checkout bình thường | Bằng chứng phục hồi luồng chính; gợi ý vẫn tắt |
| Sau ổn định | Nhóm sửa timeout/fallback của recommendation, bổ sung test đường OFF và kiểm tra tải | Công việc sửa lỗi lâu dài |
| Trước bật lại | Canary theo vùng/nhóm nhỏ, đo p95 và lỗi, tăng phạm vi từng bước | Đảm bảo vấn đề cũ không tái xuất hiện |

**Phân tích:** thay đổi OFF có giá trị vì phần gợi ý là phụ và nhánh OFF đã được kiểm thử. Tuy nhiên, trang sản phẩm nhanh hơn **không đủ** nếu giá, tồn kho, đặt hàng hoặc checkout bị sai. Bên cạnh đó, việc OFF chưa sửa cơ chế timeout đồng bộ; cần sửa để tính năng gợi ý lỗi vẫn không làm hỏng luồng mua hàng.

### Nếu flag không có tác dụng thì sao?

Giả sử bảng điều khiển đã hiển thị OFF nhưng 40% request vẫn gọi Recommendation API. Các giả thuyết cần kiểm tra gồm cache cấu hình, rule ưu tiên theo tenant, bản ứng dụng cũ không kiểm tra flag hoặc lời gọi còn nằm ở đường khác. Thay đổi tiếp cần dựa trên bằng chứng: xác định đúng các điểm đánh giá, cập nhật cấu hình/rule hoặc chọn giải pháp khác như cắt đường gọi tại tầng backend. Không tiếp tục bật/tắt flag liên tục khi chưa biết vì sao có chênh lệch.

## 7. Một số tình huống phải đặc biệt thận trọng

| Tình huống | Có thể làm gì | Không được bỏ qua |
|---|---|---|
| Tính năng gợi ý/trang trí gây timeout | Tắt tính năng tùy chọn, bảo vệ luồng chính | Chỉ số chuyển đổi, cache và tải trang, trải nghiệm suy giảm |
| Luồng retry thanh toán tạo nguy cơ tính phí trùng | Cô lập nguồn retry hoặc chặn yêu cầu mới khi cần | Idempotency, trạng thái giao dịch đang chờ, đối soát với nhà cung cấp |
| Tính năng upload mới ghi sai metadata | Ngừng nhánh ghi lỗi, có thể chuyển sang chế độ tạm dừng | File đã tải, metadata đã ghi, task nền, quy trình sửa dữ liệu |
| Giao diện mới gây lỗi nhưng API vẫn xử lý | Có thể tắt UI rollout để trở về luồng cũ | Client cũ còn mở, server có hỗ trợ đường cũ và schema tương thích không |
| Cơ chế xác thực/kiểm tra gian lận đang lỗi | Kích hoạt chế độ suy giảm an toàn được thiết kế và phê duyệt | **Không** đơn giản dùng flag để bỏ qua xác thực, phân quyền hoặc kiểm soát bảo mật |
| Flag hệ thống/SDK không khả dụng | Kiểm tra giá trị cache, TTL và hành vi mặc định đã thiết kế | Tránh suy luận mọi instance đang OFF; không thay đổi mặc định thiếu kiểm chứng |

Với luồng có tác dụng phụ không thể thu hồi như chuyển tiền, xóa dữ liệu, gửi thông báo hàng loạt hoặc đồng bộ bên ngoài, **“OFF” chỉ dừng tương lai** nếu điểm đánh giá nằm đúng trước tác dụng phụ. Tác động đã phát sinh cần kiểm kê và xử lý bù theo quy trình nghiệp vụ.

## 8. Runbook mẫu cho thao tác kill switch

Một runbook hữu ích cần đủ cụ thể để người trực khác sử dụng khi căng thẳng, nhưng phải dùng **giá trị thực của hệ thống** thay cho ví dụ. Dưới đây là mẫu ghi quyết định, không phải cấu hình có thể chạy trực tiếp.

```yaml
incident_id: "INC-EXAMPLE-105"
service: "product-page"
flag_key: "product.recommendations.enabled"
environment: "production"
action: "disable"
decision_owner: "Incident Commander"
executor: "On-call product-page"
requested_scope: "Tất cả vùng"
previous_state: "enabled=true; lưu rule và revision trước thay đổi"
new_state: "enabled=false"
started_at: "Ghi timestamp có múi giờ tại lúc thao tác"
reason: "Recommendation API chậm, kéo p95 trang sản phẩm tăng"
preconditions:
  - "Nhánh OFF không gọi Recommendation API"
  - "Giá, tồn kho và checkout hoạt động độc lập"
  - "Đã xác minh rule và phạm vi tác động"
expected_effect:
  - "Tần suất gọi Recommendation API giảm"
  - "p95 trang sản phẩm và tỉ lệ lỗi trở lại mức chấp nhận"
validation:
  - "Kiểm tra giá trị thực tế flag theo vùng và phiên bản"
  - "So sánh metric tải trang và hành trình thêm vào giỏ"
  - "Xác nhận dữ liệu sản phẩm và checkout đúng"
stop_conditions:
  - "Lỗi trang sản phẩm tăng sau đổi flag"
  - "Luồng checkout hoặc dữ liệu phát sinh sai lệch"
backout: "Khôi phục rule cũ sau khi đánh giá an toàn; không bật lại mù quáng"
residual_risks:
  - "Gợi ý sản phẩm chưa khả dụng"
  - "Một số client có thể dùng cấu hình cũ"
review_at: "Mốc được thống nhất trong ca trực và bàn giao"
follow_up: "Sửa timeout/fallback, kiểm thử canary, bật lại có kiểm soát"
```

Ngoài bản ghi này, runbook thực tế nên chỉ rõ **đường dẫn điều khiển flag, quyền cần thiết, thông tin về thứ tự ưu tiên rule, cơ chế cache/TTL, dashboard theo dõi và người có thể quyết định bật lại**. Không đưa token API hoặc thông tin bí mật trực tiếp vào tài liệu runbook.

## 9. Bật lại tính năng và gỡ flag sau sự cố

Tắt flag chỉ là trạng thái tạm thời trong nhiều tình huống. Giữ flag OFF mãi mãi có thể khiến hành vi sản phẩm phân nhánh khó kiểm thử, khách hàng không được cung cấp chức năng đã cam kết và các nhóm quên vì sao phải giữ trạng thái đó.

Quy trình bật lại có kiểm soát:

1. **Xác minh nguyên nhân và bản sửa:** dùng log/trace/test để xác nhận cơ chế gây lỗi; không chỉ dựa vào việc sự cố đã yên.
2. **Kiểm thử cả hai nhánh:** ON và OFF với schema hiện tại, client cũ/mới, đường retry, cache, các phụ thuộc và dữ liệu đã được tạo ra.
3. **Đặt điều kiện chấp nhận:** mức lỗi/độ trễ, độ đúng của dữ liệu, cảnh báo, tốc độ tiêu backlog và ngưỡng dừng theo đặc tính hệ thống.
4. **Bật trên phạm vi hạn chế:** nhóm canary hoặc vùng có khả năng quan sát tốt; kiểm tra hiệu quả trước khi tăng dần.
5. **Theo dõi đủ lâu:** đặc biệt với lỗi chỉ xuất hiện sau nhiều giờ hoặc dưới tải lớn. Nếu lỗi cũ quay lại, có phương án tắt flag ngay.
6. **Đóng vòng lặp:** cập nhật thông tin trạng thái, runbook và postmortem; quyết định giữ flag như kill switch lâu dài hoặc xóa release flag khi không còn cần.

Phân biệt hai loại kết thúc:

- **Giữ operational kill switch:** nếu flag là công cụ phòng vệ lâu dài có chủ sở hữu, tài liệu, cảnh báo và diễn tập đều đặn.
- **Gỡ release/experiment flag đã hết vòng đời:** sau khi nhánh cần giữ được xác định và ổn định, loại bỏ code/đường cũ, rule và dashboard thừa một cách có kiểm soát; tránh nợ kỹ thuật từ cờ lâu không dùng.

Trong postmortem không đổ lỗi, cần hỏi: Vì sao lỗi tính năng tùy chọn lại ảnh hưởng luồng chính? Đường OFF có được kiểm thử không? Tại sao đội ứng trực mất thời gian tìm flag? Việc lan truyền có đủ nhanh? Các câu hỏi này dẫn đến hành động cải tiến kiến trúc, khả năng quan sát, tài liệu và diễn tập.

## 10. Sai lầm thường gặp

| Ngộ nhận | Rủi ro | Cách làm đúng |
|---|---|---|
| “Dashboard đã ghi OFF, vậy người dùng hết lỗi.” | Các instance/client vẫn dùng cache cũ hoặc nhánh hỏng vẫn chạy. | Đo biến thể được đánh giá, lời gọi phụ thuộc và SLI thực tế. |
| “Feature flag luôn có thể đảo ngược.” | Dữ liệu và tác dụng phụ trước đó không tự quay lại. | Đánh giá schema, giao dịch, queue, webhook và cách đối soát. |
| “Ẩn nút trên UI là đủ để ngăn request.” | API, job và client cũ vẫn có thể gọi. | Đặt điểm kiểm soát ở backend hoặc nguồn phát sinh tác dụng phụ. |
| “Cứ OFF tất cả khi có sự cố.” | Mất chức năng rộng và có thể tắt nhầm kiểm soát quan trọng. | Chọn đúng flag, phạm vi, nhánh OFF và rủi ro nghiệp vụ. |
| “Mọi flag lỗi kết nối đều nên mặc định OFF.” | Một số hành vi bảo vệ cần fail-closed hoặc thiết kế riêng. | Kiểm thử chiến lược mặc định cho từng luồng, đặc biệt với bảo mật và giao dịch. |
| “Tắt được rồi thì không cần sửa mã.” | Cùng lỗi tái phát khi bật lại, flag trở thành nợ vận hành. | Giao việc sửa lỗi, xác minh, bật lại có kiểm soát và theo dõi. |
| “Không cần ghi ai đã đổi flag.” | Thiếu khả năng bàn giao, truy vết và phân tích quyết định. | Ghi audit, lý do, người quyết định, owner và thời điểm đánh giá lại. |

## 11. Bài tập tình huống

**Tình huống A — Lựa chọn đúng flag.** Sau khi bật tính năng gợi ý, API trang sản phẩm có p95 tăng gấp bốn. Có hai flag: `recommendations.ui_visible` chỉ ẩn khu vực trên web và `recommendations.backend_enabled` ngăn backend gọi dịch vụ gợi ý. Bạn sẽ tắt cờ nào?

*Gợi ý:* Nếu gốc gây chậm nằm ở lời gọi backend, chỉ ẩn giao diện **không đủ**. Nên xác minh và dùng cờ dừng lời gọi ở backend, sau đó đo số request tới Recommendation API và p95 trang. Nếu giao diện còn lưu trạng thái hoặc hiển thị lỗi, có thể cần phối hợp cả hai theo đúng runbook.

**Tình huống B — Có thể bật lại ngay không?** Sau khi tắt flag retry thanh toán, lỗi 5xx giảm nhưng còn 500 giao dịch trạng thái “đang xử lý” và chưa rõ nhà cung cấp đã ghi nhận thanh toán chưa. Một thành viên đề nghị bật lại retry để giải phóng hàng đợi.

*Gợi ý:* Chưa đủ điều kiện bật lại. Cần đối soát trạng thái và idempotency trước; replay có thể tạo giao dịch trùng. IC nên yêu cầu người phụ trách nghiệp vụ/thanh toán xác nhận kế hoạch xử lý bù, rồi mới quyết định tái kích hoạt.

**Tình huống C — OFF không lan truyền.** Bảng điều khiển đã OFF trên production nhưng một vùng còn 15% request đi nhánh ON trong 10 phút. Nhóm trực thấy app ở vùng này dùng cached flag và một số phiên bản chưa được nâng cấp.

*Gợi ý:* Không tuyên bố đã giảm thiểu toàn bộ. Xác định cache TTL, rule và phiên bản code; cân nhắc đường cô lập lưu lượng hoặc phương án ứng cứu khác khi chờ lan truyền không đáp ứng mức nguy cấp. Ghi rõ phần người dùng vẫn chịu tác động trong cập nhật sự cố.

**Tình huống D — Trạng thái mặc định nguy hiểm.** Một flag điều khiển kiểm tra quyền truy cập có cấu hình mặc định `false` khi không kết nối được dịch vụ flag. Mã ứng dụng hiểu `false` là “bỏ qua kiểm tra quyền”. Đề xuất là dùng cùng mẫu này cho mọi flag vì giúp dịch vụ ít lỗi hơn.

*Gợi ý:* Đây là thiết kế không an toàn. Quyết định khi nguồn flag lỗi phải bảo vệ quyền truy cập theo chính sách của hệ thống; không cho phép default khiến kiểm soát bị bỏ qua. Cần sửa luồng quyền độc lập với kiểu rollout và kiểm thử thất bại của nguồn cấu hình.

## 12. Checklist dùng trong ca trực

Trước khi tắt:

- [ ] Xác nhận tác động, giả thuyết lỗi và nhánh tính năng do flag điều khiển.
- [ ] Xác nhận đúng môi trường, tên flag, phạm vi, rule ưu tiên và giá trị hiện tại.
- [ ] Kiểm tra đường OFF, hệ quả dữ liệu, luồng quan trọng và các thành phần không chịu ảnh hưởng bởi flag.
- [ ] Có owner, quyền thực hiện, đường quay lui, chỉ số thành công và điều kiện dừng.

Sau khi tắt:

- [ ] Ghi giá trị trước/sau, thời điểm, người thực hiện, lý do và incident ID.
- [ ] Kiểm tra cấu hình lan truyền tới các điểm đánh giá thực tế.
- [ ] Xác minh người dùng và dữ liệu an toàn, lỗi/độ trễ/backlog cải thiện.
- [ ] Truyền thông phần chức năng tạm dừng, mức phục hồi và mốc cập nhật tiếp.
- [ ] Mở công việc xử lý nguyên nhân, điều kiện bật lại và mốc rà soát flag.

## Ghi nhớ

Feature flag là một **công cụ giảm thiểu tác động mạnh khi đã được thiết kế và thử nghiệm cho tình huống OFF**, đặc biệt với tính năng có thể tách khỏi luồng cốt lõi. Quyết định tốt trong Incident Command luôn nối ba câu hỏi: **Tắt đúng hành vi chưa? Hệ thống thực sự nhận cấu hình mới chưa? Người dùng và dữ liệu đã phục hồi an toàn chưa?** Nếu chỉ trả lời được câu đầu tiên, công việc ứng cứu vẫn chưa hoàn tất.

Sau sự cố, cần sửa nguyên nhân gốc, thử nghiệm bật lại có kiểm soát và đưa bài học vào runbook, postmortem, diễn tập. Một kill switch được vận hành minh bạch giúp giảm thời gian phục hồi; một flag thiếu chủ sở hữu và đường OFF chưa được kiểm chứng có thể trở thành nguồn của sự cố tiếp theo.
