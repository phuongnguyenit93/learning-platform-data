# Các giai đoạn từ phát hiện đến xác nhận phục hồi và đóng sự cố

Một dịch vụ có thể gặp lỗi dù hệ thống vẫn đang chạy: người dùng không thể thanh toán, hàng đợi xử lý đơn hàng tăng liên tục hoặc dữ liệu vừa ghi không xuất hiện ở nơi cần đọc. Quản lý sự cố (incident management) là quy trình phối hợp để **khôi phục trải nghiệm và mức dịch vụ chấp nhận được trong thời gian ngắn nhất, đồng thời kiểm soát rủi ro và ghi lại bằng chứng**.

Trong phạm vi **DEVOPS_INCIDENT_MANAGEMENT**, bài học này đi xuyên suốt vòng đời từ phát hiện tín hiệu bất thường, đánh giá ảnh hưởng, công bố sự cố, tổ chức Incident Command, điều tra và giảm thiểu, đến xác nhận phục hồi và đóng sự cố. Truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập là những công việc gắn với các mốc đó.

**Mục tiêu sau bài học:** xác định được trạng thái hiện tại của một sự cố, người chịu trách nhiệm và điều kiện chuyển trạng thái; phân biệt “đã áp dụng biện pháp giảm thiểu” với “đã phục hồi được xác nhận”; biết bằng chứng nào cần có trước khi đóng sự cố.

## 1. Bắt đầu bằng ngôn ngữ chung

| Khái niệm | Ý nghĩa trong vận hành | Ví dụ |
|---|---|---|
| **Event (sự kiện)** | Một thay đổi hoặc quan sát được ghi nhận; chưa chắc cần xử lý. | Pod được khởi động lại một lần. |
| **Alert (cảnh báo)** | Tín hiệu vượt điều kiện theo dõi, cần con người hoặc tự động hóa kiểm tra. | Tỷ lệ yêu cầu HTTP 5xx tăng bất thường. |
| **Incident (sự cố)** | Gián đoạn hoặc suy giảm dịch vụ cần phối hợp ứng phó; có thể được phát hiện từ alert, khách hàng hoặc đội nội bộ. | Nhiều người dùng không hoàn tất thanh toán. |
| **Impact (ảnh hưởng)** | Ai bị tác động, chức năng nào, ở đâu, trong bao lâu và ở mức nào. | 25% giao dịch thanh toán tại khu vực A thất bại trong 10 phút. |
| **Mitigation (giảm thiểu)** | Hành động làm giảm ảnh hưởng trước mắt, có thể chưa xử lý tận gốc. | Tắt tính năng mới bằng feature flag. |
| **Recovery (phục hồi)** | Trải nghiệm, luồng nghiệp vụ và chỉ số dịch vụ quay về mức chấp nhận được. | Thanh toán thành công ổn định, hàng đợi đã xử lý hết. |
| **Resolution/closure (giải quyết/đóng)** | Ghi nhận phục hồi đã được xác nhận, kết thúc điều phối khẩn cấp và bàn giao việc tiếp theo. | Incident Commander phê duyệt đóng sau cửa sổ theo dõi. |
| **Postmortem** | Phân tích sau sự cố để học và ngăn tái diễn, không quy trách nhiệm cá nhân. | Phân tích điều kiện khiến đợt triển khai lỗi lọt qua kiểm thử. |

**Sự cố không đồng nghĩa với một cảnh báo.** Một cảnh báo có thể là nhiễu; ngược lại, phản ánh của khách hàng có thể xác lập sự cố ngay cả khi hệ thống giám sát chưa báo động. **Khắc phục nguyên nhân gốc** cũng không phải lúc nào là điều kiện để phục hồi: có thể khôi phục nhanh bằng rollback và xử lý thiết kế lỗi sau đó.

Trong thực tế, các giai đoạn **có thể lặp hoặc diễn ra song song**. Đội kỹ thuật vừa giảm thiểu vừa điều tra; khi biện pháp mới thất bại, sự cố có thể quay lại giai đoạn ứng phó. Sơ đồ bên dưới thể hiện các điểm kiểm soát chính, không phải một quy trình tuyến tính cứng nhắc.

```mermaid
flowchart TD
    A[Phát hiện tín hiệu] --> B[Đánh giá ảnh hưởng và phân cấp]
    B --> C{Cần công bố incident?}
    C -->|Chưa, tiếp tục theo dõi| A
    C -->|Có| D[Công bố và lập Incident Command]
    D --> E[Điều tra song song với giảm thiểu]
    E --> F[Theo dõi sau hành động]
    F --> G{Ảnh hưởng đã hết và ổn định?}
    G -->|Chưa| E
    G -->|Có| H[Xác minh phục hồi đa tín hiệu]
    H --> I{Đạt tiêu chí đóng?}
    I -->|Chưa| E
    I -->|Có| J[Thông báo, đóng và bàn giao]
    J --> K[Postmortem, hành động phòng ngừa, diễn tập]
```

## 2. Phát hiện: nhận ra tác động càng sớm càng tốt

Nguồn phát hiện thường gồm giám sát tự động, kiểm tra tổng hợp (synthetic checks), phản hồi người dùng, bộ phận hỗ trợ và các nhóm phụ thuộc dịch vụ. Tín hiệu tốt nhất trả lời câu hỏi **“Người dùng có đang bị ảnh hưởng không?”** thay vì chỉ cho biết một thành phần có bất thường kỹ thuật.

Với hệ thống thanh toán, những tín hiệu đáng ưu tiên là:

- **SLI hướng người dùng:** tỷ lệ thanh toán thành công, tỷ lệ lỗi của API, độ trễ p95/p99, tỷ lệ timeout.
- **Dấu hiệu luồng nghiệp vụ:** số giao dịch thất bại, đơn hàng treo, sự kiện không được xử lý, độ tuổi thông điệp tồn đọng.
- **Dấu hiệu hạ tầng và phụ thuộc:** độ bão hòa CPU, kết nối database, lỗi gọi cổng thanh toán, thay đổi cấu hình và bản triển khai gần nhất.
- **Báo cáo thực tế:** ticket hỗ trợ, phản hồi của khách hàng, cảnh báo từ nhà cung cấp bên thứ ba.

Các chỉ số hạ tầng hỗ trợ điều tra nhưng không luôn phản ánh mức độ nghiêm trọng. CPU cao khi batch chạy đúng thiết kế chưa chắc là sự cố; CPU bình thường trong khi toàn bộ thanh toán lỗi lại là sự cố nghiêm trọng.

### Việc cần làm khi nhận tín hiệu

1. **Ghi nhận thời điểm phát hiện** và nguồn tín hiệu; phân biệt thời điểm phát hiện với thời điểm ảnh hưởng thực sự bắt đầu nếu ước lượng được.
2. **Xác thực nhanh bằng nguồn độc lập**, chẳng hạn biểu đồ tỷ lệ lỗi cộng với thử nghiệm giao dịch end-to-end hoặc ticket khách hàng. Đừng đợi biết nguyên nhân gốc mới hành động.
3. **Khoanh vùng tác động ban đầu:** dịch vụ, vùng triển khai, nhóm người dùng, phiên bản, loại giao dịch; ghi rõ cả những điều chưa biết.
4. **Tìm người chịu trách nhiệm tiếp nhận** theo lịch trực và quy tắc escalation. Cảnh báo chưa được xác nhận cần tự động chuyển cấp nếu vượt giới hạn phản hồi.

Ví dụ về ghi nhận đúng: “09:00: phát hiện tỷ lệ lỗi `POST /checkout` tăng từ mức nền 0,2% lên 18%; bắt đầu thấy ảnh hưởng khoảng 08:57; chưa biết có liên quan đến triển khai 08:55 hay không”. Câu “database hỏng” ở thời điểm này chỉ là giả thuyết, không phải kết luận.

### Đo thời gian cho nhất quán

| Mốc thời gian | Cách hiểu |
|---|---|
| **Impact start** | Thời điểm bắt đầu ảnh hưởng, có thể được hiệu chỉnh sau. |
| **Detected** | Lần đầu hệ thống hoặc con người nhận ra tín hiệu sự cố. |
| **Acknowledged** | Người trực nhận trách nhiệm xử lý tín hiệu. |
| **Mitigated** | Ảnh hưởng giảm rõ rệt sau hành động ứng phó. |
| **Recovered/Resolved** | Bằng chứng đủ để xác nhận dịch vụ đã hồi phục. |
| **Closed** | Điều phối sự cố kết thúc và công việc theo sau đã có chủ sở hữu. |

MTTD (mean time to detect) và MTTA (mean time to acknowledge) có thể được tính từ các mốc trên; **thời gian khôi phục** nên dùng một định nghĩa nhất quán trong tổ chức, ví dụ từ *impact start* đến *recovered*. Không cộng trừ các mốc có tên giống nhau nhưng khác định nghĩa giữa các báo cáo. Trường hợp chưa biết chính xác thời điểm bắt đầu, hãy đánh dấu đó là ước lượng.

## 3. Đánh giá ảnh hưởng, phân cấp và quyết định công bố sự cố

**Triage** là đánh giá đủ nhanh để quyết định mức khẩn cấp, phạm vi huy động và hành động ban đầu. Trong phút đầu, dữ liệu chưa hoàn chỉnh là bình thường; có thể nâng hoặc hạ cấp mức độ khi có bằng chứng mới. Ưu tiên bảo vệ người dùng thay vì tranh luận quá lâu về nhãn severity.

Thông tin tối thiểu cần thu thập:

| Câu hỏi | Bằng chứng hữu ích |
|---|---|
| Ai bị ảnh hưởng? | Số/tỷ lệ người dùng, khách hàng lớn, vùng hoặc tenant chịu tác động. |
| Người dùng mất khả năng gì? | Không đăng nhập được, không thanh toán được, dữ liệu hiển thị chậm/sai. |
| Mức suy giảm và xu hướng? | Tỷ lệ thành công, số giao dịch thất bại, lỗi tăng hay giảm, phạm vi lan rộng. |
| Có phương án thay thế không? | Kênh thanh toán dự phòng, chuyển vùng, rollback, tắt tính năng lỗi. |
| Rủi ro ngoài thời gian gián đoạn? | Mất hoặc sai lệch dữ liệu, bảo mật, tác động hợp đồng và pháp lý. |
| Độ tin cậy thông tin? | Đã xác minh, mới suy đoán, hay chưa có dữ liệu. |

Ví dụ *ma trận tham khảo* dưới đây cần được đội vận hành hiệu chỉnh theo SLO, sản phẩm, thời gian phục vụ và cam kết của mình:

| Mức | Dấu hiệu điển hình | Phương thức phản ứng |
|---|---|---|
| **SEV1 – nghiêm trọng** | Luồng nghiệp vụ cốt lõi ngừng trên diện rộng; rủi ro mất/sai dữ liệu đáng kể; không có biện pháp thay thế hữu hiệu. | Công bố ngay, chỉ định Incident Commander, huy động nhóm liên quan và truyền thông liên tục. |
| **SEV2 – cao** | Một phần đáng kể người dùng hoặc chức năng quan trọng suy giảm; có thể có biện pháp giảm thiểu. | Công bố, thiết lập người điều phối và nhịp cập nhật, ưu tiên phục hồi. |
| **SEV3 – vừa** | Phạm vi hạn chế, tác động có kiểm soát và cách giải quyết tạm thời khả thi. | Có người sở hữu rõ ràng, theo dõi/escalate nếu mở rộng. |

Một số tổ chức sử dụng P1/P2/P3 hoặc tên khác; **không tự giả định SEV1 tương đương P1** nếu chính sách nội bộ quy định khác. Nếu còn nghi ngờ liệu sự cố có lan rộng, có thể **tạm phân cấp cao hơn và đánh giá lại** để tránh thiếu nhân lực ở giai đoạn quan trọng.

### Điều kiện công bố incident

Công bố khi tác động đã hoặc có khả năng vượt ngưỡng ứng phó của tổ chức, hoặc cần nhiều nhóm phối hợp và truyền thông có kiểm soát. Không phải chờ xác định lỗi ở tầng nào. Thông báo khởi tạo cần có **ID sự cố**, mức độ tạm thời, mô tả ảnh hưởng, thời điểm, kênh điều phối, Incident Commander và mốc cập nhật tiếp theo.

Ví dụ:

> `INC-2026-041` — SEV2 (tạm thời). Từ khoảng 08:57, nhiều yêu cầu thanh toán tại khu vực A thất bại; tỷ lệ lỗi hiện khoảng 18%. Chưa xác định nguyên nhân. IC: nhóm vận hành trực. Đang xác minh phạm vi và phương án giảm thiểu; cập nhật tiếp lúc 09:15.

## 4. Thiết lập Incident Command và nhịp phối hợp

Khi ứng phó có nhiều bên, việc chỉ định **một người điều phối thống nhất** thường tiết kiệm thời gian hơn để mọi người xử lý riêng lẻ. Các vai trò có thể do một người kiêm nhiệm khi nhóm nhỏ, nhưng phải làm rõ trách nhiệm và thời điểm bàn giao.

| Vai trò | Trách nhiệm chính | Điều cần tránh |
|---|---|---|
| **Incident Commander (IC)** | Giữ bức tranh tổng thể, xác định ưu tiên, phân công, quản lý rủi ro, quyết định chuyển giai đoạn và tuyên bố phục hồi/đóng. | Sa vào debug chi tiết rồi bỏ quên điều phối. |
| **Operations/Technical Lead** | Điều tra kỹ thuật, tổ chức nhóm thực thi, đề xuất và kiểm chứng biện pháp giảm thiểu. | Tự ý đưa nhiều thay đổi xung đột lên production. |
| **Communications Lead** | Duy trì thông báo đúng đối tượng, thời điểm, kênh và mức chắc chắn của thông tin. | Khẳng định nguyên nhân khi chưa có bằng chứng. |
| **Scribe/Timeline keeper** | Ghi mốc thời gian, quyết định, người thực hiện, kết quả và liên kết bằng chứng. | Để các sự kiện chỉ tồn tại trong cuộc gọi thoại. |
| **Subject-Matter Experts (SME)** | Cung cấp kiến thức về database, network, ứng dụng, nhà cung cấp, bảo mật... | Bị kéo vào quá nhiều kênh thiếu người điều phối. |

Với một SEV1/SEV2, IC thường khởi tạo kênh incident chuyên dụng và cầu họp nhanh; duy trì một **nguồn trạng thái chính** gồm vấn đề hiện tại, ảnh hưởng, hành động đang chạy, chủ sở hữu, mốc cập nhật. IC có quyền yêu cầu ngừng các thay đổi không cấp thiết nếu chúng làm tăng rủi ro hoặc phá vỡ khả năng quan sát sự cố.

Một vòng cập nhật hiệu quả có thể diễn ra theo nhịp: **trạng thái hiện tại → giả thuyết/bằng chứng → hành động tiếp theo → người thực hiện → thời hạn kiểm tra**. Nhịp 10–15 phút cho sự cố nghiêm trọng chỉ là ví dụ; thực tế phải theo chính sách đội và nhu cầu khách hàng. Mọi thay đổi quan trọng trong mức ảnh hưởng, severity hoặc kế hoạch khôi phục cần được truyền ngay, không cần chờ tới nhịp cập nhật định kỳ.

**Bàn giao IC** phải có người nhận xác nhận, bản tóm tắt trạng thái, hành động đang chạy, các rủi ro chưa khép và thời điểm cập nhật tiếp. Một chức danh trên bảng phân công mà không có người thực sự cầm lái là điểm lỗi của quy trình.

## 5. Điều tra và giảm thiểu: ưu tiên giảm ảnh hưởng có kiểm chứng

Khi sự cố đang diễn ra, đội kỹ thuật thường theo đuổi hai luồng song song:

1. **Giảm thiểu ảnh hưởng:** khôi phục đường đi hoạt động bằng cơ chế có sẵn, ưu tiên thay đổi nhỏ, nhanh, có thể đảo ngược và quan sát được.
2. **Điều tra nguyên nhân:** đối chiếu biểu đồ, log, trace, thay đổi gần đây, trạng thái phụ thuộc và các giả thuyết để tìm lời giải thích phù hợp.

Không nên trì hoãn giảm thiểu an toàn chỉ để tìm được nguyên nhân gốc. Đồng thời, “có thay đổi gần thời điểm lỗi” chỉ là dấu hiệu tương quan, chưa đủ chứng minh quan hệ nhân quả.

### Các lựa chọn ứng phó thường gặp

| Biện pháp | Phù hợp khi | Rủi ro cần kiểm tra |
|---|---|---|
| **Rollback** phiên bản/cấu hình | Lỗi xuất hiện sau thay đổi và bản cũ từng hoạt động ổn. | Schema/database không tương thích ngược, dữ liệu đã biến đổi, cache hoặc job đã chạy. |
| **Tắt bằng feature flag** | Một tính năng mới có thể tắt độc lập mà không ảnh hưởng cốt lõi. | Flag có phủ hết đường gọi không; có giao dịch đang xử lý dở không. |
| **Chuyển hướng/failover** | Có vùng hoặc dependency dự phòng đủ khả năng phục vụ. | Đồng bộ dữ liệu, split-brain, năng lực dự phòng, độ trễ khi chuyển vùng. |
| **Rate limit/circuit breaker** | Một dependency suy giảm làm lan lỗi sang phần còn lại. | Người dùng nào bị chặn; cơ chế retry có tạo thêm tải không. |
| **Mở rộng tài nguyên** | Có bằng chứng nghẽn công suất và nút thắt thực sự được giải quyết bằng scale. | Quá tải dependency phía sau; chi phí và giới hạn kết nối. |
| **Chế độ suy giảm có kiểm soát** | Có thể giữ chức năng tối thiểu trong khi một phần không thiết yếu tạm dừng. | Sai lệch hành vi nghiệp vụ; thông báo đúng cho người dùng. |

Trước mỗi hành động thay đổi production, IC/Technical Lead nên hỏi: **Tác động dự kiến là gì? Ai thực hiện? Làm sao biết có hiệu quả? Khi nào phải dừng hoặc đảo ngược?** Với các hành động có nguy cơ mất dữ liệu, phải tuân thủ phê duyệt và runbook thích hợp, kể cả khi đang khẩn cấp.

### Vòng lặp hành động có thể kiểm toán

```text
Giả thuyết: Đường định tuyến checkout mới tăng lỗi 5xx tại vùng A.
Bằng chứng: Lỗi tăng sau deploy 08:55; trace cho thấy timeout ở nhánh mới.
Hành động: Tắt nhánh định tuyến mới qua feature flag đã có sẵn.
Người thực hiện: On-call ứng dụng; IC xác nhận phạm vi và kế hoạch đảo ngược.
Kỳ vọng: Tỷ lệ lỗi giảm về ngưỡng vận hành trong 5 phút.
Theo dõi: 5xx, p95 latency, success rate thanh toán, số job bị treo.
Nếu thất bại: Hoàn nguyên flag, mở rộng điều tra dependency hoặc rollback.
```

Nên thực hiện **một thay đổi có kiểm soát rồi quan sát**, trừ khi mức khẩn cấp buộc phải ứng phó đồng thời. Nếu nhiều nhóm tác động lên cùng dịch vụ cùng lúc, rất khó xác định hành động nào giúp hoặc gây hại.

Các lệnh quan sát có thể dùng trong môi trường Kubernetes (chỉ là ví dụ, phải thay namespace và tên workload phù hợp):

```bash
kubectl -n production get deploy checkout-api
kubectl -n production rollout history deployment/checkout-api
kubectl -n production rollout status deployment/checkout-api
kubectl -n production get pods -l app=checkout-api
```

Những lệnh này xem trạng thái và lịch sử rollout, **không chứng minh dịch vụ đã phục hồi với người dùng**. Quyết định rollback, thay cấu hình hoặc tắt flag phải dựa trên runbook và cơ chế kiểm soát của từng hệ thống.

## 6. Giảm thiểu thành công chưa đồng nghĩa đã phục hồi

**Mitigated** là khi biện pháp đã giúp tác động giảm, ví dụ tỷ lệ lỗi từ 18% xuống 0,4%. Nhưng vẫn có thể còn yêu cầu lỗi ở một vùng ít lưu lượng, giao dịch bị treo chưa xử lý, bộ nhớ hàng đợi tăng hoặc người dùng vẫn không nhận được email xác nhận. Vì vậy, cần tách ba câu hỏi:

1. **Biện pháp đã có tác dụng?** Chỉ số liên quan thay đổi đúng hướng sau hành động, không xuất hiện tác động phụ nghiêm trọng.
2. **Dịch vụ đã trở lại trạng thái chấp nhận được?** Các SLI và luồng nghiệp vụ chính đều đạt tiêu chí phục hồi đã thỏa thuận.
3. **Trạng thái phục hồi có đủ ổn định để kết thúc chế độ khẩn cấp?** Đạt tiêu chí trong khoảng quan sát hợp lý, không có backlog hoặc rủi ro tức thời chưa xử lý.

Sự khác biệt đặc biệt quan trọng đối với hệ thống bất đồng bộ. API có thể trả HTTP 200 nhưng message queue chứa hàng triệu tác vụ chờ, khiến kết quả nghiệp vụ chưa tới người dùng. Với hệ thống dữ liệu, “service healthy” nhưng đọc dữ liệu sai hoặc mất đồng bộ cũng chưa phải phục hồi.

## 7. Xác nhận phục hồi bằng tiêu chí định trước và nhiều nguồn tín hiệu

Tốt nhất, runbook hoặc tiêu chuẩn dịch vụ đã quy định **điều kiện xác nhận phục hồi** trước khi xảy ra sự cố. Nếu chưa có, IC cùng nhóm kỹ thuật phải công khai điều kiện cụ thể trong quá trình ứng phó, tránh cảm tính “trông có vẻ ổn”.

### Bộ tiêu chí minh họa cho dịch vụ checkout

| Nhóm tín hiệu | Điều kiện xác nhận minh họa | Mục đích |
|---|---|---|
| **Khả dụng** | Tỷ lệ lỗi của checkout dưới 1% liên tục ít nhất 15 phút, trên các vùng có lưu lượng đủ đại diện. | Tránh đóng khi chỉ một vài điểm dữ liệu vừa cải thiện. |
| **Hiệu năng** | p95 latency trở về dải vận hành được chấp nhận, không có timeout tăng bất thường. | Tránh trường hợp không lỗi 5xx nhưng quá chậm. |
| **Nghiệp vụ** | Giao dịch end-to-end thành công, đối soát số đơn và kết quả thanh toán chính xác. | Xác nhận người dùng hoàn tất luồng chính. |
| **Xử lý nền** | Hàng đợi và độ tuổi thông điệp trở về giới hạn chấp nhận; giao dịch lỗi được retry hoặc đưa vào quy trình xử lý riêng. | Phát hiện hậu quả còn treo sau khi API hồi phục. |
| **Phạm vi** | Các vùng, phiên bản, tenant và loại giao dịch từng chịu ảnh hưởng đều được kiểm tra. | Không bỏ sót “đuôi dài” của sự cố. |
| **Độ ổn định** | Không có tín hiệu tái phát trong cửa sổ theo dõi; dashboard và alert đủ tin cậy. | Ngăn đóng quá sớm. |

Ngưỡng **1% và 15 phút chỉ là ví dụ học tập**, không phải chuẩn chung. Hệ thống ít lưu lượng có thể cần cửa sổ dài hơn, kiểm thử chủ động hoặc xác nhận bằng giao dịch mẫu thay vì suy ra từ vài request. Cũng phải phân biệt tỷ lệ lỗi tính trên *toàn bộ request* với tỷ lệ lỗi của một bước nghiệp vụ nhỏ.

### Quy trình xác nhận

1. **Xác lập bằng chứng trước và sau:** ảnh chụp dashboard hoặc liên kết truy vấn, thời điểm biện pháp có hiệu lực, các chỉ số từ nhiều nguồn.
2. **Kiểm thử đường đi người dùng:** synthetic transaction, nghiệp vụ end-to-end, kiểm tra nhóm người dùng từng chịu ảnh hưởng; không chỉ dùng health check `/health`.
3. **Kiểm tra hậu quả tồn đọng:** backlog, retry, dead-letter queue, giao dịch trùng, đối soát dữ liệu và các vấn đề được hỗ trợ khách hàng báo.
4. **Theo dõi trong cửa sổ ổn định:** thời lượng phù hợp đặc điểm tải, chu kỳ xử lý và SLO; chú ý vùng vừa ít request hoặc có độ trễ phát hiện.
5. **Xin xác nhận từ các chủ sở hữu cần thiết:** Technical Lead xác thực chỉ số, Operations xác minh hạ tầng/phụ thuộc, nhóm nghiệp vụ hoặc hỗ trợ xác minh tác động khách hàng khi cần. IC quyết định và lưu lý do.

**Nếu tiêu chí chưa đạt, tiếp tục ứng phó hoặc theo dõi có chủ sở hữu rõ ràng.** Không được đổi trạng thái thành “resolved” chỉ vì thao tác rollback đã hoàn tất hoặc một biểu đồ xanh trở lại.

## 8. Đóng sự cố: kết thúc điều phối, giữ lại trách nhiệm

Đóng sự cố là **quyết định vận hành có bằng chứng**, không chỉ là đổi trạng thái ticket. Người ra quyết định thường là IC theo quy định tổ chức, sau khi các nhóm xác nhận phục hồi và các công việc còn tồn được phân công.

Checklist trước khi đóng:

- [ ] Ảnh hưởng đối với người dùng và nghiệp vụ đã kết thúc theo tiêu chí được ghi nhận.
- [ ] Dịch vụ và dependency quan trọng ổn định qua cửa sổ quan sát phù hợp.
- [ ] Backlog, dữ liệu chưa đối soát, lỗi cần retry hoặc trường hợp khách hàng đặc biệt đã được xử lý **hoặc** có ticket tiếp tục, người phụ trách và thời hạn rõ ràng; không che giấu ảnh hưởng còn tồn.
- [ ] Thời gian bắt đầu, phát hiện, công bố, giảm thiểu, xác nhận phục hồi và đóng đã được ghi; mốc chưa chắc chắn có chú thích.
- [ ] Biện pháp đã thực hiện, kết quả, liên kết biểu đồ/log và các quyết định quan trọng có trong timeline.
- [ ] Các bên liên quan đã nhận **thông báo phục hồi** với phạm vi, thời điểm, trạng thái thực tế và hành động cần làm (nếu có).
- [ ] Có chủ sở hữu cho postmortem, vấn đề còn mở, sửa chữa dài hạn và cải tiến runbook/alert.

Một tổ chức có thể dùng các trạng thái như `Investigating → Identified → Monitoring → Resolved → Closed`; tổ chức khác dùng `Declared → Mitigated → Recovered → Closed`. **Tên trạng thái tùy công cụ; điều kiện chuyển trạng thái mới là trọng tâm.** Đặc biệt, `Resolved` (dịch vụ phục hồi) có thể đi trước `Closed` (hoàn tất ghi nhận và bàn giao).

Nếu lỗi tái phát ngay trong giai đoạn theo dõi, trở lại ứng phó và cập nhật bản ghi hiện hữu theo chính sách. Nếu tái phát sau khi đã đóng, quyết định mở lại incident hay lập incident liên kết mới dựa trên quy tắc nội bộ, nhưng luôn giữ được liên hệ để phân tích xu hướng.

### Hậu sự cố vẫn tiếp tục sau mốc đóng

Postmortem không đổ lỗi tập trung vào **điều kiện hệ thống và quyết định trong bối cảnh thông tin lúc đó**, ví dụ: thiếu thử nghiệm tương thích, cảnh báo chỉ đo CPU mà không đo tỷ lệ thanh toán thành công, runbook rollback có bước chưa rõ. Đầu ra nên có hành động cụ thể với chủ sở hữu và thời hạn: bổ sung synthetic check, thêm canary guardrail, cải thiện thời gian escalation, tập diễn tập cắt vùng. **Không cần chờ mọi hành động phòng ngừa hoàn thành mới đóng điều phối sự cố**, nhưng phải theo dõi chúng đến khi kết thúc.

## 9. Truyền thông là một luồng công việc xuyên suốt vòng đời

Người ứng phó kỹ thuật cần đủ thời gian phục hồi dịch vụ; người chịu ảnh hưởng cũng cần biết tình trạng và thời điểm cập nhật kế tiếp. Đặt **Communications Lead** giúp tránh việc mỗi kỹ sư trả lời riêng, thông tin mâu thuẫn hoặc im lặng quá lâu.

| Thời điểm | Nội dung cần phát đi | Người nhận điển hình |
|---|---|---|
| **Công bố** | Chức năng bị ảnh hưởng, mức chắc chắn, thời điểm bắt đầu ước tính, đang điều tra, lần cập nhật tiếp. | Đội ứng phó, hỗ trợ khách hàng, stakeholder; khách hàng nếu chính sách yêu cầu. |
| **Đang ứng phó** | Ảnh hưởng hiện tại, điều đã biết/chưa biết, biện pháp đang thử, thay đổi về mức độ ảnh hưởng. | Các kênh nội bộ và trang trạng thái nếu phù hợp. |
| **Đã giảm thiểu/đang theo dõi** | Dịch vụ đã cải thiện ra sao, phần chưa ổn định, thời gian quan sát tiếp. | Các bên đã nhận thông báo ban đầu. |
| **Đã phục hồi** | Chức năng phục hồi, thời điểm xác nhận, tác động tồn dư hoặc việc người dùng cần thực hiện. | Khách hàng và stakeholder liên quan. |
| **Sau sự cố** | Tóm tắt nguyên nhân được xác minh, học được gì, hành động cải tiến và tiến độ công bố theo chính sách. | Nội bộ, đối tác hoặc khách hàng tùy cam kết. |

Ví dụ cập nhật khi **chưa rõ nguyên nhân**:

> 09:15 — Chúng tôi tiếp tục điều tra lỗi thanh toán ảnh hưởng một phần người dùng tại khu vực A. Đội kỹ thuật đã khoanh vùng luồng định tuyến, đang áp dụng phương án giảm thiểu và theo dõi tỷ lệ giao dịch thành công. Chưa xác nhận nguyên nhân cuối cùng. Cập nhật tiếp lúc 09:30.

Ví dụ cập nhật **đang xác minh phục hồi**:

> 09:20 — Tỷ lệ lỗi đã giảm rõ rệt sau thay đổi cấu hình. Chúng tôi đang kiểm tra giao dịch đầu-cuối và xử lý các tác vụ tồn đọng; sự cố vẫn ở trạng thái đang theo dõi. Cập nhật tiếp lúc 09:35.

Ví dụ thông báo **đã phục hồi**:

> 09:43 — Luồng thanh toán tại khu vực A được xác nhận phục hồi lúc 09:38 sau thời gian theo dõi và kiểm tra giao dịch. Các tác vụ tồn đọng đã được xử lý theo quy trình; đội kỹ thuật tiếp tục phân tích nguyên nhân và cải tiến kiểm soát triển khai.

Không công bố thời điểm sửa xong nếu chưa có căn cứ; nếu cần ETA, phải ghi đó là **dự kiến có thể thay đổi**. Trong tất cả thông báo, mô tả mức ảnh hưởng đã biết, tránh dùng các cụm từ tuyệt đối như “mọi khách hàng” nếu chỉ có dữ liệu của một vùng.

## 10. Ví dụ xuyên suốt: sự cố thanh toán sau triển khai

Giả định một hệ thống có checkout API, cổng thanh toán bên ngoài và hàng đợi ghi nhận đơn. Mức nền lỗi 5xx thường khoảng 0,2%; nhóm trực nhận một cảnh báo về tỷ lệ lỗi tăng đột ngột. Các mốc dưới đây chỉ dùng để minh họa quy trình:

| Thời gian | Giai đoạn | Hành động và bằng chứng | Trạng thái sau mốc |
|---|---|---|---|
| **08:55** | Bối cảnh | Triển khai phiên bản định tuyến thanh toán mới vào vùng A. | Chưa biết có sự cố. |
| **08:57** | Ảnh hưởng bắt đầu (ước lượng) | 5xx checkout tăng lên 18%, giao dịch thất bại; phân tích log sau đó xác nhận mốc gần đúng. | Dịch vụ suy giảm. |
| **09:00** | Phát hiện | Alert SLI bật; on-call kiểm tra tỷ lệ thành công và trace. | Đang xác thực. |
| **09:04** | Đánh giá/công bố | On-call xác nhận tác động; mở `INC-2026-041`, tạm SEV2, chỉ định IC và kênh phối hợp. | Incident declared. |
| **09:08** | Điều tra | Phát hiện lỗi tăng sau deploy và tập trung ở đường định tuyến mới; coi đây là giả thuyết có bằng chứng. | Đang ứng phó. |
| **09:12** | Giảm thiểu | IC duyệt tắt đường định tuyến mới bằng feature flag; Technical Lead theo dõi tác động. | Đã triển khai biện pháp. |
| **09:17** | Đánh giá giảm thiểu | 5xx giảm còn 0,4%, giao dịch mới thành công; vẫn còn message queue tồn đọng. | Mitigated, chưa resolved. |
| **09:20** | Truyền thông | Gửi cập nhật “đang theo dõi”, chưa tuyên bố phục hồi. | Monitoring. |
| **09:34** | Xác minh | Tỷ lệ lỗi/độ trễ ổn định đủ cửa sổ; kiểm tra các vùng, đối soát giao dịch và hoàn tất xử lý backlog. | Đủ bằng chứng kỹ thuật sơ bộ. |
| **09:38** | Xác nhận phục hồi | Technical Lead và bên nghiệp vụ xác nhận; IC ghi nhận thời điểm recovered. | Resolved. |
| **09:43** | Đóng | Gửi thông báo phục hồi; tổng hợp timeline, giao chủ sở hữu postmortem và cải tiến alert. | Closed. |

Theo định nghĩa trong ví dụ: thời gian từ **bắt đầu ảnh hưởng 08:57 đến phát hiện 09:00 là 3 phút**; thời gian từ **phát hiện đến nhận trách nhiệm/công bố lúc 09:04 là 4 phút**; thời gian từ **bắt đầu ảnh hưởng đến xác nhận phục hồi lúc 09:38 là 41 phút**. Đây là thời gian của **một sự cố**, không phải các giá trị “mean” thống kê trên nhiều sự cố. Nếu tổ chức đo MTTR từ lúc công bố hoặc từ lúc phát hiện, con số sẽ khác; báo cáo phải ghi rõ quy ước.

Điểm quyết định quan trọng nhất ở ví dụ này nằm tại **09:17**. Việc 5xx trở lại 0,4% không đủ để đóng, bởi queue còn tồn đọng và có khả năng người dùng chưa nhận được kết quả. Hệ thống chỉ được đánh dấu recovered sau khi kiểm tra được cả hành vi đồng bộ lẫn luồng bất đồng bộ và thời gian ổn định.

### Mẫu bản ghi sự cố ngắn gọn

```yaml
incident_id: INC-2026-041
severity: SEV2                # Tạm thời, cập nhật nếu phạm vi đổi
summary: Checkout lỗi tại vùng A
impact_start: '08:57'         # Ước lượng sau khi đối chiếu số liệu
detected_at: '09:00'
declared_at: '09:04'
mitigated_at: '09:17'
recovered_at: '09:38'         # Đã kiểm tra chỉ số, nghiệp vụ, backlog
closed_at: '09:43'
incident_commander: 'IC ca trực'
customer_impact: 'Một phần giao dịch checkout tại vùng A thất bại'
mitigation: 'Tắt đường định tuyến mới bằng feature flag'
evidence: 'Dashboard SLI, trace, kết quả giao dịch E2E, queue metrics'
follow_up_owner: 'Nhóm checkout'
follow_up: 'Postmortem; canary guardrail; synthetic checkout'
```

Trong hệ thống thực tế, mốc thời gian nên lưu với **ngày và múi giờ rõ ràng** (chẳng hạn ISO 8601) và liên kết bằng chứng cụ thể. Bản ghi trên rút gọn giờ chỉ để dễ theo dõi diễn biến.

## 11. Các lỗi quy trình thường gặp và cách phòng ngừa

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Đợi tìm nguyên nhân gốc mới công bố sự cố. | Escalation chậm, thiếu người phối hợp, khách hàng không được cập nhật. | Công bố dựa trên ảnh hưởng và mức khẩn cấp, ghi rõ điều chưa biết. |
| Đánh severity bằng CPU hoặc số alert thay vì tác động người dùng. | Đánh giá sai mức độ, phân bổ sai nguồn lực. | Dùng SLI và luồng nghiệp vụ, xem xét phạm vi và thời gian ảnh hưởng. |
| Không có IC hoặc nhiều người đồng thời ra quyết định. | Hành động chồng chéo, thiếu timeline, khó truy vết. | Chỉ định một IC và người phụ trách kỹ thuật/truyền thông rõ ràng. |
| Thực hiện nhiều thay đổi production không có kế hoạch quan sát. | Không biết thay đổi nào có tác dụng, tăng rủi ro thứ cấp. | Mỗi hành động có giả thuyết, chủ sở hữu, chỉ số thành công và đường lui. |
| Đóng ngay khi alert hết đỏ. | Backlog, dữ liệu sai hoặc một vùng nhỏ vẫn lỗi. | Xác minh đa tín hiệu qua cửa sổ ổn định và đối soát nghiệp vụ. |
| Truyền thông khi đã có kết luận cuối cùng. | Stakeholder phải tự suy đoán; tạo thông tin không nhất quán. | Cập nhật định kỳ điều đã biết, chưa biết và bước tiếp theo. |
| Postmortem chỉ tìm người mắc lỗi. | Giảm khả năng báo cáo trung thực; lặp lại lỗi hệ thống. | Phân tích điều kiện, lớp bảo vệ còn thiếu và hành động sửa chữa đo được. |

## 12. Bảng điều khiển quyết định nhanh cho người trực

Khi một sự cố đang xảy ra, có thể dùng chuỗi câu hỏi sau làm **khung thao tác**, cùng với runbook cụ thể của tổ chức:

| Nếu đang ở... | Hỏi ngay | Đầu ra cần có để tiến tiếp |
|---|---|---|
| **Detected** | Người dùng bị tác động không? Ai đã tiếp nhận? | Tín hiệu đã kiểm chứng, chủ sở hữu, mốc phát hiện. |
| **Triaged** | Phạm vi nào, mức khẩn cấp nào, cần gọi ai? | Severity tạm thời, quyết định công bố/escalate, bằng chứng ảnh hưởng. |
| **Declared** | Ai điều phối, ai sửa, ai truyền thông, cập nhật khi nào? | Incident ID, IC, kênh chính, phân vai, nhịp cập nhật. |
| **Responding** | Hành động nào giảm ảnh hưởng nhanh và an toàn nhất? | Giả thuyết, kế hoạch giảm thiểu, chủ sở hữu, tiêu chí đánh giá/đảo ngược. |
| **Mitigated** | Còn người dùng lỗi, hàng đợi hoặc dữ liệu chưa xử lý không? | Bằng chứng ảnh hưởng giảm và danh sách hậu quả tồn đọng. |
| **Recovering** | Đã đạt mọi điều kiện phục hồi trong khoảng thời gian đủ tin cậy chưa? | Kết quả SLI, nghiệp vụ, phụ thuộc, backlog và xác nhận chủ sở hữu. |
| **Resolved** | Đã thông báo và bàn giao phần việc còn lại chưa? | Thời điểm phục hồi, thông báo, timeline, follow-up có người chịu trách nhiệm. |
| **Closed** | Lần sau làm sao phát hiện sớm và xử lý tốt hơn? | Postmortem không đổ lỗi, thay đổi runbook, cảnh báo và diễn tập. |

**Nguyên tắc xuyên suốt:** phân cấp theo **tác động**, điều phối theo **vai trò**, giảm thiểu theo **giả thuyết có thể kiểm chứng**, xác nhận phục hồi theo **trải nghiệm người dùng và dữ liệu**, rồi mới **đóng có bằng chứng**. Vòng đời hoàn chỉnh vừa rút ngắn thời gian gián đoạn hiện tại vừa tạo dữ liệu và thói quen giúp ứng phó tốt hơn ở lần sau.
