# Business necessity

## 1. Business necessity là gì?

**Business necessity (tính cần thiết cho mục đích kinh doanh/nghiệp vụ)** là việc chứng minh một hoạt động xử lý dữ liệu cụ thể thực sự cần để đạt **mục đích đã xác định, hợp lệ và có thể giải thích được**, ở mức chi tiết, quy mô, phạm vi người nhận và thời gian phù hợp. Trong quản trị dữ liệu, câu hỏi quan trọng không phải chỉ là “dữ liệu này có ích không?” mà là **“không xử lý dữ liệu này theo cách đang đề xuất thì mục tiêu nghiệp vụ có thực sự không thể đạt được, hoặc có phương án ít xâm lấn hơn đáp ứng yêu cầu tương đương không?”**.

Đây là bài **“Business necessity”** thuộc chương **Mục đích xử lý** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Business necessity cung cấp **lý do có thể kiểm chứng** để quyết định dữ liệu nào được thu thập, sử dụng, chia sẻ và giữ lại.

Sau bài này, người học có thể:

1. Phân biệt **mục tiêu kinh doanh**, **mục đích xử lý**, **sự cần thiết**, **sự thuận tiện** và **căn cứ/điều kiện được phép xử lý**.
2. Sử dụng một quy trình đánh giá có bằng chứng để quyết định một trường dữ liệu hoặc luồng xử lý có thật sự cần thiết.
3. Liên hệ quyết định “cần hay không” với **phân loại rủi ro**, tối thiểu hóa, phân quyền, chia sẻ và quản lý retention.
4. Thiết kế metadata và kiểm soát kỹ thuật thể hiện **purpose binding**: mỗi hoạt động chỉ dùng đúng dữ liệu cần cho mục đích được duyệt.
5. Nhận diện trường hợp không thể dùng lý do “phục vụ kinh doanh” để mở rộng thu thập hoặc sử dụng dữ liệu tùy ý.
6. Rà soát, đo lường và ngừng một hoạt động xử lý khi mục đích đã kết thúc hoặc có phương án ít dữ liệu hơn.

## 2. Phân biệt mục tiêu, mục đích và tính cần thiết

Một hệ thống bán hàng có thể có mục tiêu “tăng tỷ lệ giao hàng thành công”. Đó là **mục tiêu kinh doanh**. Mục đích xử lý cụ thể có thể là “sử dụng số điện thoại người nhận để liên lạc khi giao đơn được phân công”. Khi đã xác định mục đích, nhóm mới có thể xem **có cần số điện thoại đầy đủ không, ai cần xem, ở thời điểm nào và phải giữ tới bao giờ**.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục tiêu kinh doanh** | Tổ chức muốn đạt kết quả nào? | Giảm tỷ lệ đơn giao thất bại |
| **Mục đích xử lý** | Dữ liệu được xử lý để thực hiện hoạt động cụ thể nào? | Cho phép người giao hàng liên hệ người nhận của đơn đang được giao |
| **Business necessity** | Những dữ liệu và thao tác nào cần cho mục đích đó? Có cách ít dữ liệu hơn không? | Chỉ số điện thoại của đơn được phân công, trong giai đoạn giao hàng |
| **Sự thuận tiện (convenience)** | Có giúp thao tác nhanh hơn nhưng không thật sự cần? | Xuất toàn bộ lịch sử số điện thoại cho mọi nhân viên để “tra cứu dễ” |
| **Căn cứ hoặc điều kiện xử lý** | Hoạt động có được phép theo chính sách, thỏa thuận và pháp luật áp dụng không? | Căn cứ phù hợp và các điều kiện cụ thể được bộ phận có thẩm quyền xác nhận |
| **Biện pháp bảo vệ** | Nếu được phép xử lý, làm cách nào để giảm rủi ro? | Quyền theo vai trò, giới hạn bản ghi, che thông tin, logging tối thiểu |

**Business necessity không tự động là căn cứ pháp lý.** Việc một hoạt động có lợi cho doanh nghiệp, hoặc thậm chí cần cho một chức năng, **không tự nó cho phép** thu thập hay chia sẻ dữ liệu cá nhân. Tùy bối cảnh và khu vực pháp lý, phải đánh giá căn cứ xử lý, nghĩa vụ thông báo, quyền của chủ thể dữ liệu, hạn chế mục đích và các điều kiện liên quan. Tính cần thiết còn phải được đánh giá **theo từng căn cứ xử lý cụ thể** nếu quy định áp dụng có yêu cầu.

Tương tự, **người dùng đồng ý** với một hoạt động không có nghĩa mọi trường dữ liệu được thu đều cần thiết hoặc mọi mục đích khác đều phù hợp. Cần xét tính hợp lệ của sự đồng ý, phạm vi của nó và nguyên tắc hạn chế dữ liệu theo chính sách và quy định áp dụng.

### 2.1. Những lý do chưa đủ để chứng minh sự cần thiết

- “Dữ liệu này **có thể hữu ích** khi phát triển sản phẩm sau này”.
- “Đối thủ cũng thu thập trường đó”.
- “Công cụ analytics mặc định gửi mọi thuộc tính”.
- “Có dữ liệu đầy đủ sẽ dễ debug hơn”.
- “Đã mã hóa nên có thể giữ vô thời hạn”.
- “Nhóm khác từng xin dữ liệu, cứ giữ phòng khi họ cần lại”.
- “Tốn thời gian sửa hệ thống cũ để bỏ trường”.

Những lý do trên có thể là đầu mối để xem xét chi phí hoặc khả năng thực hiện, nhưng **không thay thế được việc mô tả mục đích cụ thể và đánh giá phương án ít xâm lấn hơn**. Đối với một số nhiệm vụ kỹ thuật, phương án thực tế cần cân bằng tính sẵn sàng, an toàn và kiểm toán; quyết định phải được giải trình bằng bằng chứng, không áp dụng khẩu hiệu “càng ít dữ liệu càng tốt” một cách máy móc.

## 3. Kiểm tra business necessity bằng bảy câu hỏi

Một đánh giá có thể thực hiện theo tuần tự:

| Bước | Câu hỏi trọng tâm | Bằng chứng hoặc đầu ra |
| --- | --- | --- |
| **1. Mục đích rõ ràng** | Mục đích cụ thể, hợp lệ và gắn với hoạt động nào? | Mô tả purpose, quy trình nghiệp vụ, chủ sở hữu |
| **2. Kết quả cần đạt** | Hệ thống cần quyết định, tính toán hoặc hành động gì? | Điều kiện chấp nhận, đầu ra chức năng, chỉ số nghiệp vụ |
| **3. Quan hệ nhân quả** | Dữ liệu đang xin có giúp trực tiếp hoàn thành đầu ra không? | Ánh xạ trường → chức năng/điều kiện |
| **4. Phương án ít dữ liệu hơn** | Có thể không thu, suy ra, giảm độ chính xác, tổng hợp hoặc xử lý tại nguồn không? | Phân tích phương án và tác động tới chức năng |
| **5. Phạm vi tối thiểu** | Cần trường nào, bao nhiêu bản ghi, bao nhiêu bên nhận, trong bao lâu? | Field scope, record scope, role scope, retention |
| **6. Điều kiện và rủi ro** | Có căn cứ xử lý, phê duyệt, nghĩa vụ bảo vệ và rủi ro đáng kể nào? | Nhãn phân loại, security/privacy review, quyết định/ngoại lệ |
| **7. Xác minh và rà soát** | Có thể kiểm thử rằng hệ thống chỉ xử lý đúng phạm vi đã duyệt không? | Test, audit evidence, owner, review trigger |

Nếu câu trả lời ở bước 1 quá chung như “cải thiện trải nghiệm người dùng”, chưa thể dùng nó làm lý do cho mọi hoạt động profiling, ghi log hoặc chia sẻ cho đối tác. Hãy tách mục đích thành hoạt động đo được, ví dụ: **đưa ra thời gian giao hàng dự kiến từ trạng thái vận chuyển đang hoạt động**.

### 3.1. Mô hình quyết định

~~~mermaid
flowchart TD
    A[Đề xuất xử lý dữ liệu] --> B{Mục đích đủ cụ thể và được xem xét?}
    B -->|Chưa| C[Làm rõ mục đích và người chịu trách nhiệm]
    B -->|Có| D{Dữ liệu có liên hệ trực tiếp với đầu ra cần đạt?}
    D -->|Không| E[Không thu hoặc loại khỏi luồng]
    D -->|Có| F{Có cách ít dữ liệu hơn đáp ứng yêu cầu?}
    F -->|Có| G[Chọn hoặc thử nghiệm phương án ít dữ liệu hơn]
    F -->|Chưa rõ| H[Thử nghiệm phương án và thu thập bằng chứng]
    F -->|Không| I[Giới hạn trường, bản ghi, người nhận, thời gian]
    G --> J[Kiểm tra điều kiện xử lý và rủi ro]
    H --> J
    I --> J
    J --> K{Đáp ứng yêu cầu và có thẩm quyền phê duyệt?}
    K -->|Không| L[Điều chỉnh, từ chối hoặc chuyển phê duyệt]
    K -->|Có| M[Thực thi, kiểm chứng và rà soát]
~~~

Sơ đồ là khung đánh giá nội bộ. Khi cần thẩm định theo một quy định pháp lý cụ thể, tổ chức phải thực hiện đúng bài kiểm tra và nghĩa vụ riêng của quy định đó.

## 4. Một nhu cầu nghiệp vụ có thể có nhiều phương án dữ liệu

Giả sử sản phẩm cần **đếm đơn giao thành công theo tỉnh và theo tháng**. Có ít nhất ba cách thực hiện:

| Phương án | Dữ liệu xử lý tại điểm nhận | Nhận xét |
| --- | --- | --- |
| **A. Export toàn bộ đơn** | Họ tên, số điện thoại, địa chỉ, mã khách hàng, thời gian, trạng thái, số tiền | Nhiều dữ liệu cá nhân không cần cho kết quả thống kê |
| **B. Export bản ghi đã lọc** | Tỉnh, tháng, trạng thái của từng đơn | Ít trường hơn nhưng vẫn là dữ liệu ở mức bản ghi; có thể suy luận khi kết hợp |
| **C. Tổng hợp tại nguồn** | Tỉnh, tháng, số đơn thành công | Thường phù hợp hơn nếu người nhận chỉ cần bảng tổng hợp; phải xem xét nhóm quá nhỏ |

Nếu phương án C đáp ứng chức năng và các ràng buộc hợp lý, khó giải thích việc bắt công cụ báo cáo nhận toàn bộ danh tính khách hàng chỉ vì “dễ viết truy vấn”. Ngược lại, nếu một quy trình điều tra khiếu nại hợp lệ cần kiểm tra **một đơn cụ thể**, kết quả tổng hợp không đủ; có thể cấp quyền truy cập có điều kiện vào **đúng đơn và đúng trường cần kiểm tra**.

Ví dụ SQL minh họa với hệ quản trị hỗ trợ DATE_TRUNC:

~~~sql
SELECT
    DATE_TRUNC('month', delivered_at) AS delivery_month,
    destination_province,
    COUNT(*) AS delivered_orders
FROM shipment_events
WHERE status = 'DELIVERED'
  AND delivered_at >= :start_time
  AND delivered_at < :end_time
GROUP BY DATE_TRUNC('month', delivered_at), destination_province;
~~~

Một truy vấn tổng hợp **không tự động bảo đảm ẩn danh**. Cần đánh giá khả năng suy ra cá nhân từ nhóm nhỏ, bộ lọc quá chi tiết hoặc kết hợp với các báo cáo khác. Quy tắc hạn chế nhóm nhỏ, kiểm soát số lần truy vấn và quyền xuất dữ liệu có thể cần thiết tùy ngữ cảnh.

## 5. Áp dụng necessity theo năm chiều tối thiểu hóa

Tính cần thiết không chỉ nằm ở quyết định có thu **một cột** hay không. Mỗi hoạt động xử lý cần xem ít nhất năm chiều:

| Chiều | Ví dụ câu hỏi necessity | Cách giới hạn |
| --- | --- | --- |
| **Thuộc tính/độ chi tiết** | Có cần ngày sinh chính xác, hay chỉ cần kết quả xác minh đủ tuổi? | Chỉ trả kết quả kiểm tra, giảm độ chính xác, loại trường thừa |
| **Phạm vi bản ghi** | Có cần đơn của mọi khách hàng hay chỉ đơn được phân công? | Lọc theo người dùng/tenant/đơn/khung thời gian |
| **Thao tác xử lý** | Có cần sửa, tải xuống, sao chép hay chỉ đọc? | Quyền riêng cho read, update, export; chặn bulk export nếu không cần |
| **Người và bên nhận** | Dịch vụ nào cần giá trị gốc, dịch vụ nào chỉ cần kết quả tổng hợp? | Tách DTO, quyền theo vai trò, mục đích, hợp đồng và phê duyệt |
| **Thời gian tồn tại** | Cần giữ bao lâu cho chức năng, khiếu nại, kiểm toán hoặc nghĩa vụ khác? | TTL, retention schedule, xóa/khử nhận dạng khi không còn cơ sở giữ |

Ví dụ, một ứng dụng xác minh độ tuổi có thể nhận ngày sinh để kiểm tra ban đầu trong một quy trình được phép, nhưng các dịch vụ tiếp theo chỉ cần nhận **đã đạt điều kiện tuổi**. Giữ ngày sinh thật trong log chẩn đoán hoặc dashboard của toàn bộ nhân viên thường cần lời giải thích riêng, chứ không được kế thừa mục đích của bước xác minh đầu tiên.

## 6. Business necessity gắn với phân loại dữ liệu

**Phân loại (classification)** trả lời mức tác động nếu dữ liệu bị tiết lộ, sửa, mất hoặc sử dụng sai. **Necessity** giúp quyết định dữ liệu đó có nên hiện diện và được xử lý tại một điểm hay không. Cần kết hợp cả hai vì một trường dữ liệu có thể vừa thật sự cần cho chức năng, vừa có mức nhạy cảm cao.

| Dữ liệu | Nhu cầu nghiệp vụ | Quyết định tham khảo |
| --- | --- | --- |
| **Địa chỉ giao hàng** | Hoàn thành đơn và xử lý giao nhận | Có thể cần ở hệ thống giao hàng trong thời gian xác định; giới hạn ai xem |
| **Địa chỉ giao hàng** | Thống kê số đơn theo vùng | Chỉ cần địa bàn đã tổng hợp hoặc kết quả đếm, không cần địa chỉ đầy đủ tại BI |
| **Token API đang hoạt động** | Xác thực với nhà cung cấp | Cần tại thành phần được quản lý secret; không cần trong log/test/report |
| **Số điện thoại người nhận** | Gọi khi giao hàng thất bại | Có thể cần theo đơn được phân công; hạn chế hiển thị cho vai trò khác |
| **Thông tin thanh toán chi tiết** | Tính doanh thu theo tháng | Thường không cần chuyển nguyên dữ liệu thanh toán vào báo cáo tổng hợp |
| **Vị trí chính xác liên tục** | Đề xuất chi nhánh gần nhất một lần | Cần xem có thể tính tại thời điểm yêu cầu và không lưu lịch sử hay không |

Nhãn dữ liệu **không hạ xuống** chỉ vì đã mã hóa, đặt trong mạng nội bộ hoặc chỉ có một bản ghi. Ngược lại, kết quả đã biến đổi có thể có nhãn riêng sau khi đánh giá rủi ro tái nhận dạng, quy mô, nội dung và khả năng ghép nối.

**Nguyên tắc thứ tự:** nếu không cần dữ liệu, ưu tiên **không thu/không chuyển/không lưu**. Nếu thật sự cần, áp dụng phân loại và kiểm soát tương ứng. Masking, mã hóa và phân quyền làm giảm rủi ro nhưng không phải lý do để giữ dữ liệu thừa.

## 7. Xuyên suốt vòng đời: không chỉ kiểm tra lúc thu thập

Một mục đích xử lý có thể thay đổi theo thời gian. Hệ thống phải kiểm tra necessity ở cả nơi dữ liệu phát sinh, nơi nó được sao chép và nơi nó kết thúc vòng đời.

| Giai đoạn | Ví dụ kiểm tra necessity | Biện pháp |
| --- | --- | --- |
| **Thiết kế biểu mẫu** | Trường nào thật sự cần cho chức năng hiện tại? | Bỏ trường không có lý do, chọn độ chính xác tối thiểu |
| **API và tích hợp** | Consumer cần nhận những trường và bản ghi nào? | Request/response projection, record scope, quyền theo mục đích |
| **Xử lý nghiệp vụ** | Chương trình cần bản gốc hay chỉ một kết quả suy ra? | Tính toán tại nguồn, trả boolean/trạng thái/tổng hợp |
| **Analytics** | Phân tích cần định danh cá nhân hay tổng số theo nhóm? | Tổng hợp, phân tách kho ánh xạ, kiểm soát export |
| **Log và giám sát** | Vận hành cần thông tin gì để điều tra lỗi? | Sự kiện và mã lỗi thay cho payload, tuyệt đối tránh secret |
| **Cache/queue/file tạm** | Bản sao cần tồn tại hết vòng xử lý không? | Payload tối thiểu, TTL, dọn khi lỗi hoặc timeout |
| **Backup/khôi phục** | Bản sao nào cần cho mục tiêu phục hồi được duyệt? | Số bản vừa đủ, quyền khôi phục, vòng đời backup |
| **Staging/test** | Kiểm thử có cần dữ liệu production thật không? | Synthetic data, credential riêng, ngoại lệ có kiểm soát |
| **Chia sẻ bên thứ ba** | Bên nhận cần giá trị gì, trong bao lâu, có được tái sử dụng không? | Phạm vi field/record, mục đích, điều kiện giữ và xóa |
| **Kết thúc mục đích** | Còn nghĩa vụ giữ hoặc mục đích hợp lệ khác không? | Ngừng xử lý không còn được phép, xóa/khử nhận dạng theo chính sách |

### 7.1. Ví dụ: log phục vụ điều tra lỗi

Một yêu cầu hỗ trợ vận hành hợp lý là biết **lệnh giao hàng bị từ chối vì đâu**. Nhưng không nhất thiết phải ghi nguyên request chứa tên, số điện thoại, địa chỉ và credential:

~~~text
# Thiết kế không phù hợp: chứa dữ liệu không cần thiết
ERROR delivery.failed payload={name: ..., phone: ..., address: ..., token: ...}

# Thiết kế giảm dữ liệu
ERROR delivery.failed request_id=evt-62c9
      order_ref=ORD-1024 error_code=DELIVERY_PROVIDER_TIMEOUT
      retryable=true
~~~

Mã đơn cũng có thể liên kết với cá nhân trong hệ thống, nên vẫn cần phân quyền truy cập log và retention phù hợp. Việc **ẩn giá trị trong giao diện xem log** chưa loại dữ liệu gốc khỏi lưu trữ; cách chắc chắn hơn là không ghi payload hoặc secret tại nguồn. Nếu phát hiện credential có hiệu lực trong log, phải xử lý như vấn đề bảo mật thực tế, gồm đánh giá phạm vi lộ và thu hồi/đổi credential khi cần.

### 7.2. Ví dụ: bản sao và backup

Lý do “cần khôi phục sau sự cố” có thể giải thích việc tồn tại backup theo chính sách, nhưng **không mặc nhiên giải thích mọi bản snapshot vô hạn**. Cần tài liệu xác định mục tiêu phục hồi, khoảng giữ, quyền truy cập, vùng lưu và quy trình hết hạn. Với backup bất biến không hỗ trợ xóa chọn lọc ngay, tổ chức cần quy trình kiểm soát tồn tại tới hết hạn và ngăn khôi phục làm sống lại dữ liệu đã xóa khỏi hệ thống chính.

### 7.3. Ví dụ: dữ liệu kiểm thử

Để kiểm thử tính đúng của luồng đặt hàng, nhóm có thể tạo **đơn giả lập** với địa chỉ và số điện thoại không thuộc người thật. Nhu cầu tái hiện lỗi không tự động hợp thức hóa việc copy toàn bộ production vào staging. Nếu trường hợp đặc biệt thật sự không thể tái tạo bằng dữ liệu tổng hợp giả, cần đánh giá và phê duyệt ngoại lệ riêng, giới hạn trường/số dòng, biện pháp khử nhận dạng và lịch dọn bản sao.

## 8. Hồ sơ quyết định necessity: ghi sao để kiểm chứng được?

Không cần một tài liệu dài cho mọi phép đọc thông thường; có thể quản lý các quyết định ở mức **purpose/processing activity**, rồi liên kết tới dữ liệu và luồng. Với xử lý nhạy cảm, thay đổi mục đích hoặc chia sẻ mới, cần mức giải trình sâu hơn.

### 8.1. Trường metadata cần có

| Trường | Ý nghĩa |
| --- | --- |
| **purpose_id và mô tả cụ thể** | Xác định hoạt động và đầu ra dự định |
| **business_owner/data_owner** | Ai chịu trách nhiệm, ai có thẩm quyền phê duyệt |
| **processing_operation** | Thu thập, đọc, biến đổi, chia sẻ, xuất, lưu giữ hay xóa |
| **data_asset và field_scope** | Tài sản/trường được phép xử lý |
| **record_scope** | Đối tượng, tenant, thời gian và điều kiện lọc |
| **recipients** | Ai có quyền nhận và vì mục đích nào |
| **necessity_reason** | Vì sao từng trường hoặc thao tác cần cho đầu ra |
| **alternatives_considered** | Phương án bỏ trường, rút gọn, tổng hợp, tính tại nguồn và lý do chọn |
| **classification và control_refs** | Nhãn và kiểm soát tương ứng |
| **authority_review_ref** | Quyết định/phê duyệt/căn cứ áp dụng do người có thẩm quyền xác nhận |
| **retention_rule và deletion_trigger** | Giữ tới khi nào và khi nào chấm dứt xử lý |
| **verification và review_trigger** | Bằng chứng, người xác minh và sự kiện rà soát lại |

Không ghi dữ liệu nhạy cảm dạng thô vào hồ sơ necessity. Catalog nên giữ **metadata và tham chiếu** tới hệ thống chứng cứ có kiểm soát.

### 8.2. YAML ví dụ cho một mục đích xử lý

~~~yaml
purpose_id: delivery.contact_recipient
purpose_name: "Liên hệ người nhận để hoàn thành đơn giao"
business_owner: order-operations
data_steward: order-domain-steward
status: approved_for_defined_scope
expected_outcome: "Người giao được liên hệ người nhận của đơn được phân công"
processing_operations:
  - read
  - transmit_to_approved_delivery_partner
data_assets:
  - asset_id: order.delivery_contact
    classification: CONFIDENTIAL
    allowed_fields:
      - order_id
      - recipient_name
      - recipient_phone
      - delivery_address
    record_scope: assigned_active_shipments_only
necessity_reason: >
  Người giao cần xác định nơi nhận và phương thức liên lạc phù hợp
  trong giai đoạn thực hiện đơn được phân công.
alternatives_considered:
  - "Không chuyển lịch sử các đơn đã kết thúc"
  - "Không chuyển thông tin thanh toán và lịch sử mua hàng"
  - "Ưu tiên phương thức liên hệ trung gian nếu đáp ứng chức năng"
recipients:
  - name: approved-delivery-partner
    purpose: fulfill_delivery
    onward_sharing: subject_to_approved_agreement
controls:
  - role_and_record_scope_enforcement
  - audit_access_without_raw_contact_payload
  - secure_transport
  - time_bounded_access
retention_rule_ref: approved-delivery-retention
deletion_trigger_ref: delivery-data-lifecycle-rule
authority_review_ref: reviewed-processing-activity-record
verification:
  evidence_refs:
    - delivery-api-contract-test
    - delivery-partner-field-review
  recheck_on:
    - purpose_change
    - new_recipient
    - new_sensitive_field
    - bulk_export_request
~~~

Đây là **mẫu minh họa**, không phải schema chung hoặc bằng chứng rằng một hoạt động cụ thể đã được cho phép theo luật. Các mã tham chiếu phải dẫn tới quyết định thật và cấu hình được kiểm chứng khi triển khai.

## 9. Biến purpose thành kiểm soát ở API và pipeline

Chính sách “chỉ sử dụng đúng mục đích” sẽ yếu nếu việc thực thi chỉ dựa trên một chuỗi do client tự gửi như purpose=delivery. Server phải **xác thực người gọi, xác minh quyền gắn với mục đích được phê duyệt, giới hạn bản ghi/trường và kiểm tra mọi đường xuất**.

### 9.1. Ví dụ pseudocode kiểm tra theo mục đích

~~~python
def authorize_delivery_read(user, shipment, approved_context):
    return (
        user.is_authenticated
        and approved_context.purpose == "fulfill_delivery"
        and user.role in approved_context.allowed_roles
        and shipment.id in user.assigned_shipment_ids
        and shipment.status in {"READY", "IN_TRANSIT"}
    )

def get_delivery_view(user, shipment, approved_context):
    if not authorize_delivery_read(user, shipment, approved_context):
        raise PermissionError("Access denied")

    # Chỉ trả các trường cần để hoàn thành đơn đang xử lý.
    return {
        "order_id": shipment.order_id,
        "recipient_name": shipment.recipient_name,
        "delivery_address": shipment.delivery_address,
        "recipient_phone": shipment.recipient_phone,
    }
~~~

Đoạn mã minh họa logic nghiệp vụ, chưa đủ để triển khai production: hệ thống thật cần xác minh phân công từ nguồn đáng tin, kiểm soát multi-tenant, tránh lỗi kiểm tra quyền, bảo vệ đường quản trị/batch và áp dụng cấu hình audit phù hợp. Với trường hợp chỉ cần kết quả trạng thái, API khác nên trả DTO nhỏ hơn.

### 9.2. Các điểm kiểm soát kỹ thuật

- **Thu thập:** schema validation và quy tắc từ chối trường thừa nếu chúng không thuộc hợp đồng nghiệp vụ.
- **Truy vấn:** lọc theo tenant, vai trò, đối tượng và thời gian; không để tham số tự do vượt scope.
- **Response:** dựng DTO/field projection phía server, tránh trả nguyên database entity.
- **Batch và event:** payload tối thiểu cho consumer; giới hạn bản ghi, retention hàng đợi và dead-letter queue.
- **Export:** quyền riêng, mục đích được duyệt, giới hạn số dòng và giám sát khi xuất dữ liệu nhạy cảm.
- **Log/tracing:** chỉ sự kiện/định danh cần điều tra; ngăn secret và payload nhạy cảm.
- **Retention:** lịch riêng cho nguồn, bản sao, cache, log, analytics, test và backup.
- **Thay đổi mục đích:** phát hiện bằng change review hoặc policy check khi thêm field, endpoint, bên nhận hay báo cáo.

Các kiểm soát khác như encryption, masking và phân tách kho ánh xạ vẫn cần thiết với dữ liệu được phép giữ; chúng bổ sung cho bằng chứng necessity chứ không thay thế nó.

## 10. Rà soát purpose mới hoặc thay đổi purpose

Giả sử ban đầu số điện thoại người nhận được dùng để **liên hệ giao hàng**. Sáu tháng sau, nhóm marketing muốn dùng số điện thoại đó để gửi quảng cáo. Đây là **mục đích khác**. Việc số điện thoại đã có sẵn không chứng minh hoạt động marketing cần hoặc được phép sử dụng số đó.

Quy trình rà soát nên đi theo các câu hỏi:

1. **Mục đích cũ và mới có khác nhau?** Ghi riêng mục đích và kết quả mong muốn.
2. **Phạm vi dữ liệu có thay đổi?** Trường, khối lượng, thời hạn và người nhận có mở rộng không?
3. **Có phương án ít xâm lấn?** Ví dụ phân tích xu hướng theo nhóm thay cho sử dụng thông tin liên hệ cá nhân.
4. **Điều kiện xử lý có đáp ứng?** Bộ phận có thẩm quyền đánh giá căn cứ, thông báo, lựa chọn của cá nhân và điều kiện khác theo quy định áp dụng.
5. **Rủi ro thay đổi ra sao?** Xem khả năng suy luận hành vi, phân loại dữ liệu, bảo vệ kỹ thuật và rủi ro khi gửi tới công cụ bên ngoài.
6. **Ai phê duyệt và hệ thống kiểm soát thế nào?** Lưu quyết định, cập nhật access policy, data map, retention và kiểm thử.

Không có lý do để suy luận rằng “mục đích mới tương tự mục đích cũ” là đủ hợp lệ. **Tính tương thích của mục đích** và điều kiện xử lý phải được đánh giá theo chính sách, thỏa thuận và khung pháp lý thực tế; các hệ thống không nên tự cho phép mục đích mới chỉ dựa trên sự giống nhau của tên trường.

## 11. Vai trò và trách nhiệm ra quyết định

| Vai trò | Phần việc trong đánh giá necessity |
| --- | --- |
| **Business owner/Product owner** | Mô tả chức năng, kết quả cần đạt và tác động nếu không xử lý dữ liệu |
| **Data owner** | Chịu trách nhiệm về mục đích và phạm vi sử dụng trong quyền hạn được giao; phê duyệt hoặc chuyển phê duyệt phù hợp |
| **Data steward** | Duy trì hồ sơ mục đích, ánh xạ trường và luồng, điều phối đánh giá dữ liệu thừa và rà soát |
| **Security/Privacy/Legal** | Đánh giá rủi ro và nghĩa vụ áp dụng; hướng dẫn biện pháp, căn cứ, giới hạn hoặc ngoại lệ theo chuyên môn |
| **Engineering/Data team** | Đề xuất phương án kỹ thuật ít dữ liệu, thực thi quyền/DTO/TTL/xóa và cung cấp bằng chứng kiểm thử |
| **Data consumer/đối tác** | Chứng minh nhu cầu nhận dữ liệu, tuân thủ phạm vi đã phê duyệt và quy tắc chia sẻ tiếp |

Trong mô hình nhỏ, một người có thể đảm nhiệm nhiều vai trò; tuy nhiên cần phân biệt **người đề xuất, người phê duyệt và người thực thi**, nhất là khi xử lý nhạy cảm hoặc thay đổi mục đích lớn.

### 11.1. Điều kiện chấp nhận quyết định

Một yêu cầu business necessity chỉ nên được đóng khi:

- Có **mục đích và đầu ra cụ thể** kèm chủ sở hữu rõ ràng.
- Có **ánh xạ mỗi trường và thao tác** với nhu cầu nghiệp vụ.
- Đã xem xét và ghi nhận **phương án ít dữ liệu hơn**.
- Đã xác định **phạm vi người nhận/bản ghi/thời gian**, nhãn dữ liệu và kiểm soát.
- Các **điều kiện xử lý và phê duyệt** thuộc thẩm quyền đã được xác minh.
- Có **bằng chứng thực thi**, hạn rà soát và các sự kiện cần đánh giá lại.

Nếu bằng chứng còn thiếu, có thể ghi trạng thái “chờ làm rõ/chờ phê duyệt” và **không tự suy diễn rằng việc xử lý đã được cho phép**.

## 12. Cách đo hiệu quả của business necessity

Một biểu mẫu được điền đủ ô chưa chứng minh dữ liệu đã được tối thiểu hóa. Nên quan sát các chỉ số và kiểm thử thực tế:

| Chỉ số | Cách theo dõi | Giới hạn khi diễn giải |
| --- | --- | --- |
| **Tỷ lệ trường có purpose mapping** | Số trường có mục đích và owner hợp lệ / tổng trường trong phạm vi | Cần kiểm tra mục đích có cụ thể và đúng thực tế |
| **Trường không sử dụng** | Trường đang thu hoặc lưu nhưng không có consumer được xác nhận | Ít truy cập chưa chắc nghĩa là không còn nghĩa vụ giữ |
| **Số trường nhạy cảm trên API/BI** | So schema trước và sau thay đổi | Cần xem bối cảnh, không chỉ đếm cột |
| **Số bản sao không còn mục đích** | Bản sao thiếu người nhận, lý do hoặc retention | Phải xác minh trước khi xóa dữ liệu phục vụ phục hồi bắt buộc |
| **Tỷ lệ luồng có retention được thực thi** | Luồng có lịch và bằng chứng TTL/xóa / tổng luồng cần quản lý | Tên chính sách không chứng minh đã áp dụng |
| **Số mục đích thay đổi chưa rà soát** | Đếm đề xuất thêm trường, đối tác, use case chưa có quyết định | Cần ưu tiên theo tác động và mức nhạy cảm |
| **Kết quả kiểm thử purpose/field scope** | Test API từ chối sai quyền, không trả trường ngoài hợp đồng | Cần kiểm tra cả đường batch, export và quyền quản trị |

Ví dụ, việc giảm số trường gửi sang BI từ 20 xuống 5 **không tự động giảm 75% rủi ro**. Mức giảm phụ thuộc dữ liệu còn lại, quyền, khối lượng, khả năng tái nhận dạng và các điểm sao chép. Chỉ số có ý nghĩa nhất khi gắn với bằng chứng rằng **đầu ra nghiệp vụ vẫn đạt** và dữ liệu thừa đã thực sự được loại khỏi các điểm xử lý.

## 13. Các tình huống dễ đánh giá sai

| Cách lập luận sai | Vì sao chưa đủ | Hướng đánh giá đúng |
| --- | --- | --- |
| “Dùng cho kinh doanh nên được thu” | Mục tiêu quá rộng và chưa nêu nhu cầu theo từng trường | Tách mục đích cụ thể, đánh giá phương án ít dữ liệu |
| “Người dùng đã đồng ý nên thu bao nhiêu cũng được” | Đồng ý không xóa bỏ các giới hạn khác; phạm vi đồng ý có thể hẹp | Kiểm tra điều kiện xử lý và tối thiểu hóa độc lập |
| “Cần debug nên log toàn bộ request” | Debug thường có thể dùng sự kiện, request ID, mã lỗi | Thiết kế log tối thiểu, không ghi token hoặc dữ liệu nhạy cảm thô |
| “Đã mã hóa nên cứ giữ bản sao” | Mã hóa không tạo ra nhu cầu sử dụng hay thời hạn giữ | Cần purpose, owner, retention riêng cho từng bản |
| “Dữ liệu đã có sẵn thì dùng tiếp” | Mục đích mới có thể ngoài phạm vi đã duyệt | Rà soát mục đích, điều kiện và quyền trước khi tái sử dụng |
| “Băm email là đã ẩn danh” | Giá trị băm có thể đoán/đối chiếu và liên kết | Kiểm tra tái nhận dạng, xử lý dữ liệu dẫn xuất phù hợp |
| “Chỉ cần đếm số bản ghi nên BI cần bảng gốc” | Thống kê có thể thực hiện tại nguồn | Tổng hợp trước khi chia sẻ, xét nhóm nhỏ |
| “Hết chiến dịch là xóa ngay tất cả” | Có thể có nghĩa vụ giữ hồ sơ hoặc yêu cầu giải quyết tranh chấp | Xác định lịch và ngoại lệ đã duyệt, dừng xử lý không còn căn cứ |
| “Staging phải có toàn bộ production để test” | Phần lớn chức năng có thể dùng dữ liệu giả và test case biên | Synthetic data; ngoại lệ riêng có thời hạn và bảo vệ |

## 14. Bài tập tình huống: chứng minh business necessity

**Bối cảnh:** Một ứng dụng bán hàng sắp bổ sung màn hình “Hiệu suất giao nhận”. Nhóm phân tích đề xuất đồng bộ mỗi đêm toàn bộ bảng đơn hàng sang dịch vụ BI bên thứ ba. Bảng gồm mã đơn, họ tên và số điện thoại người nhận, địa chỉ đầy đủ, giá trị đơn, phương thức thanh toán, thời gian đặt, thời gian giao và trạng thái. Dashboard dự kiến hiển thị **số đơn giao thành công, thời gian giao trung bình và tỷ lệ hoàn hàng theo tỉnh/tháng**. Nhóm kỹ thuật muốn giữ bản copy trong BI vô thời hạn để tránh xử lý lại, đồng thời sao chép vào staging để kiểm thử.

Hãy trả lời:

1. Viết lại mục đích xử lý thành một câu cụ thể và xác định các đầu ra cần thiết.
2. Phân loại trường nào có thể **không cần chuyển** vào BI, trường nào có thể thay bằng dữ liệu dẫn xuất.
3. Đề xuất một phương án ít dữ liệu hơn, mô tả quyền và thời gian lưu phù hợp.
4. Liệt kê các câu hỏi còn thiếu trước khi xác nhận việc chia sẻ cho nhà cung cấp BI.
5. Nêu cách kiểm chứng dashboard vẫn đáp ứng chức năng và dữ liệu nhạy cảm không xuất hiện tại BI, staging hay log.

### 14.1. Đáp án định hướng

**Mục đích cụ thể:** “Tạo báo cáo hằng tháng theo tỉnh về số đơn hoàn tất, tỷ lệ hoàn và thời gian giao trung bình để theo dõi hiệu quả vận hành giao nhận”. Mục đích này không yêu cầu người xem báo cáo phải biết ai là người nhận từng đơn.

**Trường có thể loại:** họ tên, số điện thoại, địa chỉ đầy đủ, thông tin thanh toán không cần cho kết quả tổng hợp theo mô tả. Mã đơn và giá trị đơn cũng không cần chuyển nếu không phục vụ chỉ số. Tại nguồn có thể dùng tỉnh, thời gian đặt/giao, trạng thái và phép tính cần thiết rồi **chỉ chuyển kết quả tổng hợp**.

**Phương án ít dữ liệu:** tính số liệu theo tỉnh/tháng tại nguồn hoặc trong tầng xử lý có kiểm soát; công cụ BI nhận những cột như tháng, tỉnh, số đơn hoàn tất, số đơn hoàn/tổng số đơn phù hợp và tổng thời gian giao hoặc thời gian trung bình. Đánh giá giới hạn nhóm nhỏ và các khả năng suy luận. Đặt role cho người xem dashboard, quyền export và retention theo thời gian cần phân tích thực tế, không mặc định giữ vô hạn.

**Câu hỏi về bên nhận:** dịch vụ BI đặt dữ liệu ở đâu, được nhận những trường nào, có lưu cache/extract/log không, ai được quyền truy cập, có chia sẻ tiếp không, khi kết thúc hợp tác xóa theo cơ chế nào, và điều kiện xử lý/chia sẻ có được phê duyệt chưa.

**Kiểm chứng:** đối chiếu schema/contract pipeline và dữ liệu đầu ra mẫu đã xử lý an toàn; test dashboard tính đúng chỉ số; xem quyền BI; xác minh staging dùng synthetic data, log không ghi payload nhạy cảm; kiểm tra lịch dọn dẹp các bản sao, xuất file và cơ chế xóa.

### 14.2. Checklist trước khi phê duyệt một mục đích xử lý

- [ ] Mục đích được viết **cụ thể**, có đầu ra kiểm chứng và người chịu trách nhiệm.
- [ ] Đã ánh xạ mỗi trường, bản ghi, thao tác với nhu cầu nghiệp vụ.
- [ ] Đã xem xét cách **không thu**, giảm độ chi tiết, tổng hợp hoặc tính tại nguồn.
- [ ] Có quyết định về **nhãn phân loại, phạm vi quyền và bên nhận**.
- [ ] Đã xác minh điều kiện/căn cứ xử lý và phê duyệt theo chính sách, nghĩa vụ áp dụng.
- [ ] Có quy tắc chia sẻ tiếp và giới hạn export phù hợp với bên nhận.
- [ ] Có retention cho dữ liệu gốc, dữ liệu dẫn xuất, cache, log, backup và môi trường test liên quan.
- [ ] Có trigger dừng sử dụng, xóa/khử nhận dạng khi hết mục đích và nghĩa vụ lưu giữ.
- [ ] Đã kiểm tra dữ liệu không cần thiết không đi vào API, BI, log, test và file export.
- [ ] Có bằng chứng, người phê duyệt, ngày xác minh và sự kiện kích hoạt đánh giá lại.

**Ghi nhớ:** business necessity là **bài kiểm tra có bằng chứng** nối mục đích nghiệp vụ với phạm vi xử lý thực tế. Tổ chức cần giải thích vì sao phải dùng từng nhóm dữ liệu, vì sao những phương án ít xâm lấn hơn chưa đủ, ai được nhận và giữ tới khi nào. Kết quả chỉ có giá trị khi được chuyển thành giới hạn thu thập, phân quyền, masking, retention, xóa và kiểm soát các bản sao trong toàn bộ vòng đời.
