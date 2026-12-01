# Ghi quyết định, lý do lựa chọn và người chịu trách nhiệm

Trong quá trình ứng phó sự cố, nhóm vận hành phải đưa ra quyết định khi thông tin vẫn chưa đầy đủ: nên rollback bản triển khai mới, tạm tắt tính năng, chuyển lưu lượng, tăng tài nguyên, cách ly một dependency hay tiếp tục điều tra? Quyết định có thể đúng trong bối cảnh lúc đưa ra nhưng sau đó trở nên không còn phù hợp khi có thêm bằng chứng. Nếu cuộc trao đổi chỉ tồn tại trong phòng họp hoặc kênh chat, người tiếp ca khó biết **ai đã chọn phương án nào, vì sao lựa chọn đó hợp lý tại thời điểm ấy, ai được giao thực hiện và điều kiện nào buộc phải đổi hướng**.

Bài học thuộc chương **Thông tin và bằng chứng** trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**, nơi người học xây dựng năng lực từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trong chuỗi hoạt động này, **nhật ký quyết định** (*decision log*) là bộ nhớ điều hành của sự cố: nó liên kết dữ kiện đã biết, lựa chọn được chốt, trách nhiệm thực hiện và kết quả kiểm chứng.

> **Nguyên tắc:** Một quyết định có giá trị vận hành chỉ khi người đọc trả lời được: **Quyết định gì? Vào lúc nào? Ai có thẩm quyền chốt? Dựa trên dữ kiện nào? Đã cân nhắc điều gì khác? Ai thực hiện? Thành công hoặc thất bại được xác nhận thế nào? Khi nào cần xem xét lại?**

Không cần chờ tìm được nguyên nhân gốc mới ra quyết định giảm tác động. Nhưng cũng không được biến một giả thuyết chưa kiểm chứng thành “nguyên nhân đã xác nhận” chỉ vì nhóm đã chọn phương án hành động dựa trên giả thuyết đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **quan sát**, **giả thuyết**, **đề xuất**, **quyết định được phê duyệt**, **hành động thực thi** và **kết quả kiểm chứng**.
2. Lập một decision log thống nhất với timeline, evidence log và action tracker của cùng Incident ID.
3. Ghi rõ người ra quyết định, phạm vi thẩm quyền, người thực hiện, người xác nhận kết quả và trách nhiệm truyền thông.
4. Viết lý do lựa chọn có căn cứ, nêu được những phương án thay thế đáng chú ý, rủi ro, điều kiện tiên quyết và điểm chưa chắc chắn.
5. Quy định trước các tiêu chí kiểm chứng, giới hạn thời gian, điều kiện dừng và phương án đảo ngược cho quyết định giảm thiểu.
6. Ghi đè, thay thế hoặc thu hồi quyết định theo cách giữ lịch sử và hỗ trợ bàn giao ca.
7. Dùng decision log để đánh giá diễn biến trong postmortem không đổ lỗi, cập nhật runbook và diễn tập ứng phó.

## 2. Tại sao phải ghi quyết định thành một hiện vật riêng?

Xét một đoạn chat giả định trong sự cố thanh toán:

~~~text
10:12 UTC | IC: Rollback gateway về v2.7.0.
10:14 UTC | Gateway Lead: Đã bắt đầu rollback.
10:18 UTC | Deployment bot: Rollback complete.
10:20 UTC | On-call SRE: 5xx vẫn cao.
10:23 UTC | IC: Chuyển canary 10% sang tuyến thanh toán dự phòng.
~~~

Nếu chỉ copy đoạn chat vào tài liệu, còn thiếu nhiều thông tin thiết yếu: IC dựa trên bằng chứng nào khi phê duyệt rollback? Có xem xét tạm bật rate limiting không? Ai kiểm tra rủi ro khi chuyển sang provider dự phòng? Biện pháp có phải đảo ngược nếu xuất hiện giao dịch trùng? Làm thế nào biết checkout đã phục hồi?

**Decision log** bổ sung các thông tin đó một cách có cấu trúc. Nó còn phân biệt điều được **quyết định** với điều đã **thực hiện** và kết quả **thực tế**. Trong ví dụ, “rollback complete” là bằng chứng job triển khai đã kết thúc; không chứng minh người dùng đã hết lỗi. “Chuyển 10% lưu lượng” có thể là quyết định phê duyệt, nhưng chưa phải sự kiện chuyển tuyến đã xảy ra.

### 2.1. Những loại bản ghi không nên gộp làm một

| Loại | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Observation / evidence** | Nguồn nào cho thấy điều gì? | “Trong 10:05–10:10 UTC, dashboard E1 đo 5xx checkout vùng sg khoảng 18%” |
| **Hypothesis** | Cơ chế nào có thể giải thích triệu chứng? | “Bản gateway mới có thể làm thay đổi timeout khi gọi provider P” |
| **Proposal** | Một người đang đề xuất làm gì? | “Technical Lead đề xuất rollback trước khi chuyển tuyến” |
| **Decision** | Ai đã chốt làm hoặc không làm gì, theo phạm vi nào? | “IC phê duyệt rollback gateway về v2.7.0 lúc 10:12 UTC” |
| **Action** | Ai nhận và thực hiện công việc, trạng thái thế nào? | “Gateway Lead bắt đầu rollback lúc 10:14 UTC; job hoàn tất 10:18 UTC” |
| **Outcome / verification** | Phép đo cho thấy tác dụng gì? | “Trong cửa sổ sau rollback, 5xx vẫn dao động 18–22%” |
| **Communication** | Những ai được thông báo, lúc nào? | “Comms Lead gửi cập nhật nội bộ lúc 10:15 UTC” |

Một quyết định *có thể* được ghi ngay trong timeline như sự kiện “IC phê duyệt”, nhưng nội dung giải thích đầy đủ nên nằm tại một mục có mã riêng trong decision log. Timeline trỏ tới mã quyết định đó; action tracker trỏ tới cùng mã khi giao việc.

### 2.2. Các tình huống cần ghi quyết định

Không phải mọi câu lệnh kỹ thuật đều cần một bản ghi dài. Nên ưu tiên ghi rõ các lựa chọn có tác động đến:

- Mức độ nghiêm trọng và phạm vi Incident Command: khai báo incident, đổi severity, chuyển vai trò, chuyển ca, kết thúc ứng phó.
- Biện pháp kỹ thuật: rollback, failover, chuyển lưu lượng, tắt feature flag, throttle/rate limit, dùng chế độ suy giảm chức năng có kiểm soát.
- Khách hàng và dữ liệu: tạm dừng giao dịch, đưa hệ thống về read-only, đối soát hoặc phát lại request, điều chỉnh quy trình hoàn tiền.
- An toàn và bảo mật: thay đổi cơ chế xác thực, tạm cách ly thành phần, xử lý thông tin nhạy cảm theo thẩm quyền riêng.
- Truyền thông: thông điệp khẩn cấp, mốc cập nhật, đính chính hoặc thông báo khôi phục.
- Phân bổ nguồn lực: huy động nhóm chuyên môn, escalations, quyết định không thực hiện thao tác nhiều rủi ro.

Đặc biệt cần ghi cả **quyết định trì hoãn hoặc không hành động** khi nhóm đã cân nhắc một phương án quan trọng. Ví dụ: “Chưa restart cơ sở dữ liệu vì khả năng ảnh hưởng giao dịch đang xử lý cao; sẽ xem lại nếu tỷ lệ lỗi vượt ngưỡng X hoặc đọc được bằng chứng Y”.

## 3. Một quyết định diễn ra theo vòng đời nào?

Nên xem quyết định là một chuỗi có trạng thái, thay vì một câu “đồng ý” rời rạc.

~~~mermaid
flowchart TD
    A[Quan sát tác động và câu hỏi cần quyết định] --> B[Thu thập bằng chứng, đề xuất phương án]
    B --> C[Đánh giá rủi ro, phương án khác, quyền phê duyệt]
    C --> D{Đã có người có thẩm quyền chốt?}
    D -- Chưa --> E[Đề xuất còn mở, xin dữ liệu hoặc escalation]
    E --> B
    D -- Có --> F[Ghi Decision ID, người chốt, thời điểm và lý do]
    F --> G[Phân công action owner và điều kiện thực thi]
    G --> H[Thực hiện, ghi event time và bằng chứng]
    H --> I[Đo kết quả theo tiêu chí đã định]
    I --> J{Tiêu chí đạt và rủi ro còn chấp nhận?}
    J -- Có --> K[Xác nhận kết quả, cập nhật trạng thái và truyền thông]
    J -- Không --> L[Đảo ngược hoặc tạo quyết định thay thế]
    L --> F
    K --> M[Giữ lịch sử cho bàn giao và postmortem]
~~~

Ở thực tế, một số bước diễn ra song song và với nhịp rất nhanh. Đội có thể phải quyết định trong vài phút vì khách hàng đang chịu tác động. Tuy nhiên, **thời gian gấp không xóa bỏ trách nhiệm làm rõ người chốt, người làm và điều kiện kiểm chứng**. Scribe có thể ghi ngắn gọn trong lúc thao tác, rồi bổ sung dữ kiện có dấu thời gian sau đó.

### 3.1. Các trạng thái nên phân biệt

| Trạng thái | Nghĩa đề xuất | Không nên diễn giải thành |
| --- | --- | --- |
| `PROPOSED` | Một lựa chọn đang được xem xét | Đã được phê duyệt |
| `APPROVED` | Người có thẩm quyền đã chốt, có thể có điều kiện | Hành động đã bắt đầu |
| `IN_PROGRESS` | Owner đã bắt đầu thực hiện theo quyết định | Biện pháp đã hiệu quả |
| `IMPLEMENTED` | Bước thực thi đã xong | Dịch vụ đã phục hồi |
| `VERIFIED_EFFECTIVE` | Đạt tiêu chí kiểm chứng được xác định trước | Nguyên nhân gốc đã được chứng minh |
| `INEFFECTIVE` | Không đạt tiêu chí hoặc chưa cho hiệu quả dự kiến trong cửa sổ quan sát | Quyết định trước đó chắc chắn vô lý |
| `SUPERSEDED` | Có quyết định mới thay thế | Có thể xóa lịch sử cũ |
| `CANCELLED` | Quyết định được thu hồi trước hoặc trong khi thực hiện | Mọi tác động đã tự động được hoàn tác |

Các nhãn trên chỉ là **mẫu tổ chức dữ liệu**. Công cụ quản lý sự cố có thể dùng workflow khác; nhóm cần định nghĩa rõ. Một quyết định phê duyệt với điều kiện chưa thỏa thì phải đánh dấu “chưa được phép thực thi” thay vì mặc định owner đã có quyền làm ngay.

## 4. Cấu trúc tối thiểu của một dòng decision log

Đối với một sự cố có nhiều vai trò, nên dùng các trường sau. Không phải tất cả phải hoàn tất ngay trong 30 giây đầu; trường chưa biết phải để `CHƯA XÁC NHẬN`, không tự bịa cho đủ mẫu.

| Trường | Nội dung cần ghi | Vì sao quan trọng |
| --- | --- | --- |
| **Incident ID và Decision ID** | Ví dụ `INC-20261014-042 / D01` | Liên kết đúng sự cố và tham chiếu xuyên timeline/action |
| **Vấn đề cần quyết định** | “Có nên rollback gateway không?” | Người đến sau hiểu lựa chọn đang giải quyết điều gì |
| **Decided at (UTC)** | Thời điểm người có thẩm quyền chốt | Tái dựng trình tự điều phối chính xác |
| **Recorded at (UTC)** | Thời điểm Scribe ghi vào tài liệu | Nhận diện nội dung bổ sung hồi cứu |
| **Decision maker / authority** | Người chốt, vai trò và phạm vi thẩm quyền | Phân biệt quyết định của IC với đề xuất của chuyên gia |
| **Quyết định và phạm vi** | Chọn làm hoặc không làm gì; service/region/version/traffic % | Ngăn thực thi rộng hơn phạm vi được duyệt |
| **Bối cảnh, tác động hiện tại** | Severity, ảnh hưởng người dùng, mục tiêu ưu tiên | Đánh giá quyết định theo thông tin tại thời điểm đó |
| **Bằng chứng đã biết** | Link E1/E2, số liệu, khung giờ, các quan sát phản bác | Truy xuất lại cơ sở lý luận |
| **Giả định/chưa biết** | Điểm thiếu chắc chắn về nguyên nhân, dữ liệu hoặc khả năng tương thích | Tránh trình bày suy đoán thành sự thật |
| **Phương án đã cân nhắc** | Lựa chọn chính và ít nhất các phương án đáng kể khác; lý do không chọn | Thể hiện đánh đổi và tránh lập luận hồi cứu |
| **Rủi ro, điều kiện tiên quyết** | Blast radius, tác động dữ liệu, yêu cầu xác nhận trước thao tác | Giảm nguy cơ biện pháp gây sự cố mới |
| **Action owner và mốc kiểm tra** | Người chịu trách nhiệm thực hiện, thời gian bắt đầu/hạn kiểm tra | Không để công việc không có người nhận |
| **Tiêu chí thành công/thất bại** | Metric, vùng/route, cửa sổ quan sát, hành trình người dùng | Phân biệt thao tác hoàn tất với kết quả |
| **Điều kiện đảo ngược/thay thế** | Trigger rollback/failback, ai chốt và cơ chế quay lui | Kiểm soát rủi ro khi kết quả không đúng dự đoán |
| **Kết quả và quyết định liên quan** | Đạt/chưa đạt, timestamp, evidence, decision thay thế | Khép vòng kiểm chứng và giữ lịch sử |
| **Truyền thông** | Ai phải biết, bản tin nào đã gửi, thời điểm | Các bên không dùng trạng thái lỗi thời |

Không cần tạo ra một số “điểm chất lượng quyết định” giả định. Điều quan trọng là dữ liệu cho phép trả lời được **quyết định có hợp lý với điều kiện lúc đó không**, và **biện pháp có hiệu quả hay không**. Đây là hai câu hỏi độc lập.

### 4.1. Quy tắc về thời gian

Ghi mọi mốc có ngày đầy đủ và múi giờ, ưu tiên UTC theo ISO 8601:

- `2026-10-14T10:12:00Z`: IC **chốt** rollback.
- `2026-10-14T10:12:23Z`: Scribe **ghi** quyết định vào tài liệu.
- `2026-10-14T10:14:00Z`: Gateway Lead **bắt đầu** job rollback.
- `2026-10-14T10:18:00Z`: Job rollback **hoàn tất**.
- `2026-10-14T10:20:00Z`: Phép đo sau thao tác **được xem xét**.

Không thay tất cả bằng một dòng “10:12 rollback”. Nếu kỹ sư báo quyết định vào chat trễ, giữ thời điểm ra quyết định thực sự được xác minh và thời điểm ghi nhận, không bí mật sửa để timeline trông liền mạch. Khi nguồn timestamp chưa chắc chắn, ghi rõ mức độ bất định.

### 4.2. Quy tắc về nguồn

Khi viết “lỗi 5xx khoảng 18%”, nên gắn bằng chứng có:

- Dashboard/log/trace URL hoặc mã bằng chứng, bộ lọc service, vùng, route và cửa sổ thời gian.
- Cách tính metric, độ phân giải, mẫu số và giới hạn độ chính xác khi cần.
- Mốc quan sát và thời điểm nhóm nhận được thông tin.
- Phần chưa xác nhận như phạm vi người dùng riêng biệt, độ trễ log hoặc clock skew.

Decision log không thay thế kho log, trace hay hệ thống deployment. Nó giữ liên kết và diễn giải **những dữ kiện có sẵn tại thời điểm chốt**, trong khi bản gốc được lưu đúng nơi có quyền truy cập và retention thích hợp.

## 5. Ai ra quyết định, ai thực hiện và ai chịu trách nhiệm?

Trong Incident Command, “người chịu trách nhiệm” không nên là một nhãn duy nhất mơ hồ. Ít nhất có ba loại trách nhiệm cần tách:

1. **Decision maker:** người có thẩm quyền chọn phương án và chấp nhận đánh đổi trong phạm vi được giao.
2. **Action owner:** người chịu trách nhiệm điều phối hoặc trực tiếp thực hiện thao tác cụ thể, báo tiến độ và kết quả.
3. **Verification owner:** người hoặc vai trò xác nhận tiêu chí đạt/chưa đạt dựa trên bằng chứng đáng tin.

Người ra quyết định có thể kiêm hành động trong sự cố nhỏ, nhưng vẫn phải ghi rõ đang hành động theo vai trò nào. Một thao tác ảnh hưởng dữ liệu hoặc bảo mật có thể cần phê duyệt của người sở hữu hệ thống hoặc vai trò chuyên trách ngoài IC theo quy định của tổ chức; **IC không mặc nhiên có quyền vượt mọi cơ chế kiểm soát**.

### 5.1. Bảng trách nhiệm mẫu

| Vai trò | Trách nhiệm liên quan tới quyết định |
| --- | --- |
| **Incident Commander (IC)** | Duy trì ưu tiên ứng phó, chốt hoặc điều phối chốt các quyết định trong thẩm quyền, giải quyết xung đột, chỉ định owner và lịch xem lại |
| **Technical Lead** | Đưa ra phương án, giải thích rủi ro kỹ thuật, cung cấp bằng chứng, tiêu chí đo và đường quay lui; xác nhận tính khả thi |
| **Service Owner / Data Owner / Security Approver** | Phê duyệt khi quyết định vượt quyền của IC hoặc có ràng buộc dữ liệu, tài chính, bảo mật, tuân thủ hay kiến trúc theo chính sách |
| **Action Owner** | Thực hiện đúng phạm vi được phê duyệt, ghi giờ, phiên bản/cấu hình, kết quả và blocker; dừng hoặc báo escalation khi chạm điều kiện dừng |
| **Scribe / Incident Recorder** | Ghi nguyên văn ý chính của quyết định, căn cứ, người chốt, mốc UTC; liên kết evidence, action, kết quả và đính chính |
| **Communications Lead** | Chuyển trạng thái được IC xác nhận thành thông điệp phù hợp đối tượng; ghi người duyệt, thời điểm gửi và đính chính nếu cần |
| **Verification Owner** | Đo và xác nhận hiệu quả theo chỉ số, synthetic, backlog, dữ liệu giao dịch; báo điểm chưa chắc chắn trước khi đóng trạng thái |

Điều cần tránh là ghi “team DevOps xử lý” mà không ai nhận trách nhiệm cụ thể. Đối với một hành động có nhiều người tham gia, nên chỉ định **một owner đầu mối** và ghi thêm những người phối hợp nếu cần.

### 5.2. Quyền phê duyệt không chỉ đến từ cấp bậc chức danh

Một chuyên gia kỹ thuật có thể biết cách rollback nhưng không có quyền quyết định chuyển trạng thái dữ liệu khách hàng. Ngược lại, IC có thể chịu trách nhiệm chọn ưu tiên, nhưng cần sự đánh giá của service owner trước khi thay đổi dữ liệu. Do vậy, lưu:

- **Ai đề xuất?** Và trên cơ sở quan sát nào?
- **Ai đã tham vấn?** Technical Lead, Data Owner, Security, Business Owner?
- **Ai chốt?** Với quyền phê duyệt nào theo runbook/chính sách?
- **Ai làm?** Có nhận việc và nhắc lại phạm vi thực thi?
- **Ai kiểm chứng và chấp nhận kết quả?** Chỉ số, điều kiện, người xác nhận?

Nếu vai trò phê duyệt không có mặt, kích hoạt luồng escalation theo quy định hiện hành. Không viết “được duyệt” chỉ vì một người có mặt trong cuộc gọi tỏ ý đồng tình nhưng không có quyền quyết định.

## 6. Ghi lý do lựa chọn mà không bóp méo sự thật

Một lý do tốt thường có bốn phần: **mục tiêu**, **căn cứ**, **đánh đổi**, **giới hạn**.

Ví dụ thiếu chiều sâu:

> “Rollback vì deploy gây lỗi.”

Ví dụ tốt hơn:

> “Trong cửa sổ 10:05–10:10 UTC, tỷ lệ 5xx checkout vùng sg tăng lên khoảng 18% theo dashboard E1. Gateway v2.7.1 được triển khai ngay trước cửa sổ này theo release log E2. Cơ chế gây lỗi **chưa xác nhận**, nhưng rollback về v2.7.0 là biện pháp có phạm vi rõ và đường quay lui đã được Technical Lead kiểm tra; IC chọn thử rollback để giảm tác động. Phương án giữ nguyên và tiếp tục điều tra có nguy cơ kéo dài ảnh hưởng; chuyển provider ngay có rủi ro tương thích và giao dịch trùng, cần kiểm tra thêm. Sau rollback, đánh giá 5xx, latency và synthetic checkout trước khi quyết định bước tiếp.”

Trong ví dụ, **triển khai trước lỗi** là dữ kiện thời gian; “triển khai gây lỗi” vẫn chỉ là giả thuyết. IC có thể ra quyết định hợp lý trong điều kiện thiếu bằng chứng hoàn chỉnh, nhưng không được nói rằng đã giải quyết được nguyên nhân chỉ vì biện pháp được chọn.

### 6.1. Ghi phương án thay thế và lý do không chọn

| Phương án cho checkout đang tăng lỗi | Lợi ích có thể có | Rủi ro/chi phí | Lý do lựa chọn tại thời điểm giả định |
| --- | --- | --- | --- |
| **Rollback gateway** | Có thể đảo ngược thay đổi gần nhất, thao tác quen thuộc | Chức năng mới tạm không có; có thể không liên quan lỗi | Ưu tiên thử trước nếu phạm vi và điều kiện quay lui rõ |
| **Chuyển provider thanh toán** | Cách ly đường gọi đang nghi ngờ | Cần xác minh idempotency, đối soát, giới hạn năng lực provider dự phòng | Chưa chọn ngay vì chưa kiểm tra đủ điều kiện an toàn |
| **Tăng retry/timeout** | Có thể giảm một số lỗi transient | Có thể khuếch đại tải, kéo dài latency hoặc gây giao dịch trùng | Không ưu tiên nếu chưa hiểu hành vi retry và khả năng xử lý |
| **Chỉ tiếp tục quan sát** | Không tạo thay đổi mới | Tác động tới khách hàng kéo dài | Chỉ phù hợp nếu tác động thấp hoặc mọi thao tác có rủi ro cao hơn |
| **Tạm dừng một luồng** | Hạn chế thao tác gây hậu quả dữ liệu | Mất khả năng phục vụ một phần nhu cầu | Cân nhắc nếu có rủi ro toàn vẹn dữ liệu được xác nhận |

Không bắt buộc luôn chọn phương án có “điểm số” cao nhất. Các ràng buộc an toàn, phạm vi tác động và quyền phê duyệt có thể là **điều kiện loại trừ**, không thể dùng một bảng điểm đơn giản để bù trừ.

### 6.2. Ghi cả giả định và điều chưa biết

Một quyết định nên nói rõ:

- “Chúng ta **đã biết** rollback v2.7.1 về v2.7.0 là thao tác được hỗ trợ theo runbook.”
- “Chúng ta **đang giả định** thay đổi gần nhất có thể là yếu tố gây lỗi; bằng chứng nhân quả chưa đủ.”
- “Chúng ta **chưa biết** số giao dịch bị ảnh hưởng hoặc dependency có bất thường độc lập hay không.”
- “Nếu sau rollback tỷ lệ lỗi không giảm theo cửa sổ đo quy định, **xem lại phương án**, không giữ nguyên giả thuyết cũ.”

Ghi nhận bất định bảo vệ chất lượng quyết định và giúp postmortem đánh giá bối cảnh thực tế. Nó không làm giảm quyền điều hành của IC.

## 7. Gắn rủi ro, điều kiện dừng và tiêu chí kiểm chứng vào quyết định

Quyết định kỹ thuật chưa hoàn chỉnh nếu chỉ ghi “làm X”. Cần nêu **khi nào X được phép bắt đầu, làm trong phạm vi nào, theo dõi kết quả nào và khi nào phải dừng/đổi hướng**.

### 7.1. Thiết kế tiêu chí trước khi thực hiện

Giả sử IC duyệt rollback gateway. Một bộ điều kiện minh họa:

| Thành phần | Ví dụ cần ghi |
| --- | --- |
| Phạm vi | Gateway checkout, vùng sg, từ v2.7.1 về v2.7.0; không mở rộng các vùng khác nếu chưa phê duyệt |
| Điều kiện tiên quyết | Technical Lead xác nhận bản trước tương thích schema và có thể phục hồi; hệ thống deploy cho phép rollback theo runbook |
| Rủi ro | Chức năng mới bị tạm vô hiệu; phiên bản cũ có thể làm thay đổi đường gọi hoặc định dạng request |
| Owner | Gateway Lead |
| Thành công ở mức thao tác | Job deploy báo hoàn tất; các instance mục tiêu chạy đúng phiên bản |
| Thành công ở mức dịch vụ | Tỷ lệ 5xx checkout, độ trễ và synthetic transaction trở về ngưỡng vận hành chấp nhận; theo dõi đủ thời gian |
| Điều kiện dừng/escalation | Xuất hiện lỗi toàn vẹn dữ liệu, lỗi tăng mạnh hoặc kết quả vượt phạm vi được phê duyệt |
| Hạn kiểm tra | Đánh giá chỉ số trong cửa sổ đã thống nhất sau khi rollout hoàn tất |
| Phương án kế tiếp | Nếu không cải thiện, xem lại giả thuyết, dependency và phương án chuyển tuyến qua provider dự phòng |

Các giá trị ngưỡng phải theo SLO, runbook và chính sách cụ thể; **không nên tự tuyên bố một ngưỡng chung áp dụng mọi dịch vụ**. Khi chưa có ngưỡng, ghi owner cần xác nhận với IC trước khi coi bước kiểm chứng hoàn chỉnh.

### 7.2. Hiệu quả không đồng nghĩa nguyên nhân gốc

Nếu 5xx giảm sau rollback, điều đó là **quan sát về hiệu quả của hành động** trong một cửa sổ. Có thể còn các thay đổi đồng thời: traffic giảm, autoscaler mở rộng, dependency phục hồi. Khi chưa loại trừ, ghi “sau rollback tỷ lệ lỗi giảm”, không viết “đã chứng minh bản v2.7.1 là nguyên nhân gốc”.

Ngược lại, nếu rollback không hiệu quả, điều đó làm yếu giả thuyết “chỉ cần trở về phiên bản cũ là lỗi hết”, nhưng không nhất thiết bác bỏ hoàn toàn khả năng bản mới là một yếu tố góp phần. Dữ liệu có thể chưa đủ hoặc lỗi đã tạo hậu quả tồn đọng.

### 7.3. Quyết định với tác động không dễ đảo ngược

Với các thao tác như phát lại thanh toán, xóa dữ liệu, đổi khóa bảo mật, bỏ qua bước xác thực hoặc hoàn tiền hàng loạt, khả năng **đảo ngược có thể thấp hoặc không có**. Decision log phải làm rõ:

- Phạm vi đối tượng dữ liệu, khách hàng hoặc tài sản bị ảnh hưởng.
- Kiểm tra an toàn, điều kiện phê duyệt chuyên trách và bằng chứng đồng thuận.
- Phương án khắc phục hậu quả nếu xảy ra vấn đề, thay vì giả định có thể rollback.
- Khả năng phát sinh giao dịch trùng, lỗi idempotency hoặc mất tính nhất quán.
- Điều kiện dừng và theo dõi sau thao tác.

Nếu chưa đáp ứng điều kiện được quy định, quyết định có thể là **chưa thực hiện và cần escalation**. Không dùng tính cấp bách của sự cố để mặc nhiên vượt quyền vận hành.

## 8. Mẫu decision log dùng ngay

Dưới đây là **mẫu đề xuất** để dùng trong tài liệu trung tâm của từng incident. Giữ mã quyết định bất biến để tham chiếu từ timeline và action tracker. Có thể điền bản ngắn trong khi sự cố đang nóng rồi bổ sung căn cứ ở phần tiếp theo, với dấu thời gian cập nhật rõ ràng.

~~~markdown
## Decision log — INC-<YYYYMMDD-NNN>

### D01 — <Câu hỏi/quyết định ngắn>
- **Status:** APPROVED | IN_PROGRESS | IMPLEMENTED | VERIFIED_EFFECTIVE |
  INEFFECTIVE | SUPERSEDED | CANCELLED
- **Decided at (UTC):** <YYYY-MM-DDTHH:mm:ssZ>
- **Recorded at (UTC):** <YYYY-MM-DDTHH:mm:ssZ>
- **Decision maker / authority:** <tên, vai trò, căn cứ thẩm quyền>
- **Consulted:** <Technical Lead, Service Owner, các vai trò liên quan>
- **Decision & scope:** <làm/không làm gì, dịch vụ, vùng, phiên bản, % lưu lượng>
- **Goal:** <giảm tác động gì, bảo vệ dữ liệu/hành trình nào>
- **Known facts at decision time:** <E01, E02, nguồn và thời gian>
- **Hypotheses / unknowns:** <điều chưa xác nhận>
- **Alternatives:** <phương án khác, lý do chưa chọn>
- **Rationale / tradeoffs:** <vì sao phương án được chọn phù hợp ở thời điểm đó>
- **Preconditions / approval gates:** <các kiểm tra trước khi cho phép thao tác>
- **Risks / blast radius:** <ảnh hưởng, độ đảo ngược, rủi ro còn lại>
- **Action owner / action ID:** <người nhận việc, A01>
- **Start / check deadline (UTC):** <mốc dự kiến, không nhầm với mốc thực tế>
- **Success & failure criteria:** <metric, scope, cửa sổ đo, synthetic/backlog>
- **Stop / rollback / replacement trigger:** <ngưỡng, hành động và người chốt>
- **Communication owner:** <người cập nhật và đối tượng nhận>
- **Observed outcome:** <bằng chứng sau hành động hoặc CHƯA CÓ>
- **Follow-up decision / correction:** <D02, D03 hoặc CHƯA CÓ>
~~~

Một bản ghi cấu trúc cho hệ thống tự động hóa có thể dùng các trường tương đương. Ví dụ YAML sau minh họa trường bắt buộc và tình trạng quyết định **đang chờ thực thi**, không phải một schema do công cụ cụ thể quy định:

~~~yaml
incident_id: INC-20261014-042
decision_id: D01
status: APPROVED
decided_at_utc: "2026-10-14T10:12:00Z"
recorded_at_utc: "2026-10-14T10:12:23Z"
decision_maker:
  role: Incident Commander
  name: "IC truc ca (vi du)"
question: "Co rollback gateway v2.7.1 khong?"
choice: "Rollback gateway checkout, region=sg, ve v2.7.0"
goal: "Giam HTTP 5xx cua checkout"
observations:
  - ref: E01
    finding: "5xx tang trong 10:05-10:10 UTC"
  - ref: E02
    finding: "v2.7.1 vua trien khai truoc cua so loi"
hypotheses:
  - "Deploy co the la yeu to gay loi; chua xac nhan"
alternatives:
  - "Chuyen provider du phong: cho kiem tra an toan giao dich"
action:
  id: A01
  owner_role: Gateway Lead
  state: TODO
verification:
  owner_role: On-call SRE
  success_criteria:
    - "Phien ban dich dich vu khop v2.7.0"
    - "5xx, latency va synthetic checkout ve nguong da duyet"
  pending: true
superseded_by: null
~~~

Sử dụng giá trị `null` hoặc “chưa xác nhận” cho trường chưa có dữ liệu; không tự sinh người duyệt hay mốc thời gian giả từ mẫu. Ví dụ minh họa tên vai trò thay vì danh tính thật để tránh gán trách nhiệm cho cá nhân không tồn tại.

### 8.1. Bảng tóm tắt dành cho người vừa vào ca

Với sự cố nhiều quyết định, nên đặt một bảng ngắn ở đầu:

| ID | Thời điểm UTC | Người chốt | Quyết định | Owner | Trạng thái / kết quả |
| --- | --- | --- | --- | --- | --- |
| D01 | 10:12 | IC | Rollback gateway về v2.7.0 | Gateway Lead | IMPLEMENTED; 5xx chưa cải thiện |
| D02 | 10:23 | IC, sau kiểm tra điều kiện | Chuyển canary 10% sang provider Q | Payments Lead | VERIFIED_EFFECTIVE trong phạm vi canary |
| D03 | 10:34 | IC | Mở rộng chuyển tuyến Q có kiểm soát | Payments Lead | IMPLEMENTED; đang theo dõi |
| D04 | 10:55 | IC | Chuyển giai đoạn MONITORING | On-call SRE | Tiếp tục kiểm tra backlog, giao dịch |
| D05 | 11:12 | IC | Xác nhận RESOLVED theo tiêu chí mô phỏng | On-call SRE | VERIFICATION COMPLETE |

Đây là dữ liệu **giả định** của ví dụ ở phần tiếp. Mỗi ô “kết quả” phải trỏ về evidence, thời điểm đo và phép kiểm tra ở bản ghi chi tiết; không tự coi một nhãn trạng thái là bằng chứng đầy đủ.

## 9. Ví dụ xuyên suốt: checkout tăng lỗi và hai lần chọn hướng giảm thiểu

**Tình huống giả định, không phải dữ liệu sản xuất:** Dịch vụ checkout tại vùng Singapore có HTTP 5xx tăng sau một đợt deploy gateway. Nhóm khai báo `INC-20261014-042`; IC điều phối Technical Lead, Gateway Lead, Payments Lead, On-call SRE và Communications Lead.

### 9.1. Dữ kiện đội đã có lúc 10:12 UTC

| Mã | Thời điểm / phạm vi | Dữ kiện có thể kiểm chứng | Phần chưa chắc chắn |
| --- | --- | --- | --- |
| E01 | 10:05–10:10 UTC, `POST /checkout`, `region=sg` | Dashboard ghi 5xx tăng, khoảng 18% request trong cửa sổ này | Tỷ lệ người dùng riêng biệt thất bại; dữ liệu vùng khác |
| E02 | 10:00 UTC | Job deploy gateway v2.7.1 báo hoàn tất | Chưa biết deploy có gây lỗi hay không |
| E03 | 10:07 UTC | Alert checkout 5xx kích hoạt; on-call xác nhận đã nhận sau đó | Alert time không tự động là lúc bắt đầu ảnh hưởng |
| E04 | 10:11 UTC | Một tập trace lỗi cho thấy timeout khi gọi provider P | Mẫu chưa chứng minh mọi lỗi đều do P |

IC xác định mục tiêu ưu tiên là **giảm lỗi checkout mà không tạo rủi ro mất hoặc nhân đôi thanh toán**. Dữ kiện thời gian gợi ý kiểm tra deploy, nhưng chưa thể chốt root cause. Quyết định đầu tiên là một biện pháp giảm thiểu có thể kiểm soát.

### 9.2. Quyết định D01: rollback có điều kiện

| Trường | D01 |
| --- | --- |
| **Decided at** | `2026-10-14T10:12:00Z` |
| **Decision maker** | IC đang trực, trong phạm vi runbook rollback dịch vụ |
| **Decision & scope** | Rollback gateway checkout vùng sg từ v2.7.1 về v2.7.0 |
| **Rationale** | Deploy trước lúc lỗi tăng; rollback là thao tác đã có đường thực thi và xác minh theo Technical Lead |
| **Known facts** | E01 (5xx tăng), E02 (thời điểm deploy), E04 (timeout trên trace mẫu) |
| **Uncertain** | Chưa xác nhận deploy gây lỗi; cũng có thể liên quan provider P, mạng hoặc tải |
| **Alternatives** | Chuyển provider Q: chưa đủ kiểm tra an toàn giao dịch; tiếp tục chờ: kéo dài ảnh hưởng |
| **Preconditions** | Gateway Lead xác nhận tương thích phiên bản/schema và khả năng quay lại nếu phát sinh rủi ro |
| **Action owner** | Gateway Lead, hành động A01 |
| **Success checks** | Phiên bản mục tiêu được áp dụng; 5xx/latency và synthetic checkout cải thiện đạt ngưỡng runbook |
| **Review trigger** | Nếu chỉ số không cải thiện bền vững, xem lại giả thuyết và phương án thay thế |

**Diễn biến:** A01 bắt đầu lúc 10:14 UTC, job deploy hoàn tất lúc 10:18 UTC. Đến 10:20 UTC, dashboard trong cùng phạm vi đo vẫn cho thấy 5xx dao động khoảng 18–22%. Scribe cập nhật **D01: IMPLEMENTED; hiệu quả giảm lỗi chưa được xác nhận, quan sát hiện tại không đạt kỳ vọng**. Đội không xóa D01 và cũng không viết “rollback thất bại vì quyết định sai”: đây là phép thử thực tế cung cấp thông tin mới.

### 9.3. Quyết định D02: chuyển canary sang tuyến dự phòng

Dữ liệu sau rollback làm giảm mức tin cậy của giả thuyết “phiên bản v2.7.1 là nguyên nhân duy nhất”. Technical Lead đề xuất chuyển một phần lưu lượng qua provider Q. Trước khi phê duyệt, cần xem xét an toàn giao dịch, khả năng idempotent, khả năng đối soát, limits, hành vi retry và đường quay về P.

| Trường | D02 |
| --- | --- |
| **Decided at** | `2026-10-14T10:23:00Z` |
| **Decision maker** | IC sau khi tham vấn Payments Lead và chủ sở hữu tích hợp thanh toán theo quy trình ví dụ |
| **Decision & scope** | Chuyển canary tối đa 10% checkout hợp lệ tại vùng sg sang provider Q; chỉ thực hiện sau khi đạt điều kiện an toàn |
| **Rationale** | Trace E04 cho thấy timeout ở đường gọi P; rollback không cải thiện; Q là lựa chọn giảm tác động có phạm vi nhỏ trước |
| **Alternatives** | Chuyển toàn bộ ngay: phạm vi rủi ro quá lớn; tăng retry: có nguy cơ làm nặng tải hoặc trùng giao dịch |
| **Preconditions** | Xác nhận idempotency, mapping trạng thái thanh toán, circuit breaker và đối soát; nếu không đạt thì không mở canary |
| **Action owner** | Payments Lead, hành động A02 |
| **Verification owner** | On-call SRE và Payments SME |
| **Success checks** | Canary Q có tỷ lệ giao dịch thành công, độ trễ và số lỗi tốt hơn P với bộ lọc tương đương; không có dấu hiệu trùng giao dịch |
| **Stop / fallback** | Dừng mở rộng và báo IC nếu lỗi thanh toán, mất tính nhất quán, giao dịch trùng hoặc provider Q có dấu hiệu quá tải |

**Diễn biến mô phỏng:** Các điều kiện kỹ thuật được Payments Lead xác nhận lúc 10:25 UTC; canary bắt đầu 10:27 UTC. Đến 10:32 UTC, kết quả kiểm tra cùng cửa sổ cho thấy tỷ lệ lỗi ở canary Q thấp hơn tuyến P, synthetic checkout thành công và chưa thấy tín hiệu giao dịch trùng trong tập kiểm chứng. **D02 được đánh giá có hiệu quả trong phạm vi canary**, chưa đủ căn cứ tự động chuyển 100%.

### 9.4. Quyết định D03: mở rộng theo giai đoạn và kiểm chứng

Lúc 10:34 UTC, IC phê duyệt **mở rộng định tuyến qua Q tới 70% lưu lượng đủ điều kiện**, theo từng bước được Payments Lead kiểm soát. Ghi rõ phần lưu lượng còn lại tiếp tục xử lý qua P để đối chiếu, điều kiện dừng và thẩm quyền duyệt việc mở rộng tiếp theo. Việc mở rộng hoàn tất lúc 10:38 UTC.

Đến 10:42 UTC, số liệu tổng hợp checkout trong phạm vi sự cố trở về mức 5xx dưới 1% theo ngưỡng giả định của runbook; latency và synthetic transaction ở các luồng mục tiêu cũng cải thiện. Tỷ lệ này ổn định trong cửa sổ quan sát 10 phút tới 10:52 UTC. Scribe ghi E09 kèm đường dẫn truy vấn, số mẫu, route, region, thời điểm và bộ lọc.

**Lưu ý:** Ngưỡng dưới 1% và cửa sổ 10 phút là **giả định minh họa**, không phải tiêu chuẩn áp dụng cho mọi hệ thống. Khi đưa vào vận hành, phải dựa trên SLO, đường cơ sở, rủi ro thanh toán và quy định runbook đã phê duyệt.

### 9.5. D04 và D05: không nhầm giảm lỗi với khôi phục hoàn toàn

- **D04, 10:55 UTC:** IC chuyển sang `MONITORING` sau khi chỉ số chính ổn định trong cửa sổ yêu cầu. Chỉ định On-call SRE tiếp tục giám sát, Payments SME đối chiếu các giao dịch bị lỗi/chờ xử lý và Communications Lead cập nhật trạng thái.
- **D05, 11:12 UTC:** Sau khi dữ liệu trong mô phỏng cho thấy synthetic transaction đầu cuối thành công, không phát hiện backlog bất thường và các tiêu chí theo runbook đều được xác nhận, IC chốt `RESOLVED`. Công việc phân tích nguyên nhân và đánh giá tác động dài hạn chuyển sang postmortem với owner cụ thể.

Quyết định đóng giai đoạn ứng phó **không đồng nghĩa đã chứng minh lỗi ở phía provider P**. Lưu lại các giả thuyết về mạng, cấu hình client, timeout và bản deploy để kiểm tra trong hậu kiểm.

### 9.6. Gộp timeline, decision log và action tracker

| Event time UTC | Sự kiện | Tham chiếu |
| --- | --- | --- |
| 10:00 | Deploy gateway v2.7.1 hoàn tất | E02 |
| 10:07 | Alert 5xx checkout kích hoạt | E03 |
| 10:12 | IC phê duyệt rollback | D01 |
| 10:14–10:18 | Gateway Lead thực hiện rollback | A01; deployment job |
| 10:20 | Chưa quan sát cải thiện bền vững | E05; cập nhật outcome D01 |
| 10:23 | IC phê duyệt canary Q với điều kiện tiên quyết | D02 |
| 10:25 | Payments Lead xác nhận điều kiện an toàn | A02 |
| 10:27 | Canary Q bắt đầu | A02 |
| 10:32 | Canary Q có kết quả thuận lợi theo tiêu chí | E07; outcome D02 |
| 10:34 | IC cho mở rộng Q tới 70% | D03 |
| 10:38 | Mở rộng hoàn tất | A03 |
| 10:42–10:52 | Metrics đạt ngưỡng và ổn định trong cửa sổ theo dõi | E09 |
| 10:55 | IC chuyển sang MONITORING | D04 |
| 11:12 | IC xác nhận RESOLVED sau kiểm chứng đầu cuối | D05 |

Người nhận ca thấy được **thời điểm chốt**, **thời điểm thi hành** và **thời điểm kiểm chứng**. Một cột “quyết định” trong timeline có thể trỏ tới D01–D05, tránh chép lại toàn bộ rationale ở nhiều nơi rồi sinh mâu thuẫn khi cập nhật.

## 10. Thay đổi, thu hồi và ghi đè quyết định

Trong incident kéo dài, IC có thể đổi người, severity thay đổi, bằng chứng mới xuất hiện và phương án đang làm trở nên kém hiệu quả. Ghi lịch sử quyết định phải đủ linh hoạt nhưng **không xóa dấu vết**.

### 10.1. Quy tắc kế thừa quyết định

Mỗi quyết định mới có thể chứa:

- `supersedes`: mã quyết định bị thay thế, ví dụ D02 thay thế hướng giảm thiểu ưu tiên D01.
- `reason_for_change`: bằng chứng hoặc rủi ro mới làm thay đổi lựa chọn.
- `effective_at`: thời điểm hướng xử lý mới có hiệu lực, nếu khác thời điểm phê duyệt.
- `remaining_actions`: công việc từ quyết định cũ còn tiếp tục hay phải dừng.
- `notification_owner`: ai cần được báo để không thực hiện theo lệnh lỗi thời.

Không nên sửa D01 thành “quyết định chuyển provider Q” rồi xóa dấu vết rollback. D01 đã xảy ra và có tác động trong hệ thống. D02 phải là bản ghi mới, liên kết lịch sử và nêu căn cứ điều chỉnh.

### 10.2. Trường hợp hai quyết định có vẻ mâu thuẫn

Giả sử IC cũ cho phép restart một thành phần, IC mới yêu cầu tạm ngừng vì phát hiện nguy cơ mất dữ liệu. Đội nên:

1. Kiểm tra ai đang giữ vai trò IC theo bản ghi bàn giao; xác định quyết định nào có hiệu lực sau.
2. Tạo quyết định thu hồi hoặc thay thế **có thời gian UTC**, lý do và căn cứ thẩm quyền.
3. Giao một người thông báo rõ cho action owner và người đang thao tác; không giả định họ đã đọc chat.
4. Ghi thao tác đã bắt đầu/chưa bắt đầu, các bước cần dừng hoặc phục hồi, và kết quả kiểm tra.
5. Ghim trạng thái mới ở phần đầu tài liệu và kênh điều phối, để tránh có hai phiên bản lệnh song song.

Nếu không thể xác định ai có thẩm quyền, phải escalation theo quy trình. Không tự chọn “người nói sau cùng” làm nguồn sự thật duy nhất khi quyền phê duyệt chưa rõ.

### 10.3. Sửa ghi nhầm mà vẫn có lịch sử

Nếu Scribe nhập sai thời điểm hoặc tên người chốt, cập nhật bản ghi hiện tại và thêm chú thích đính chính có mốc, ví dụ:

> “10:46 UTC — Đính chính D02: người phê duyệt là IC trực, Payments Lead xác nhận điều kiện kỹ thuật; bản trước ghi nhầm Payments Lead là người chốt. Đối chiếu recording/ticket nội bộ E12.”

Tận dụng version history của công cụ. Không thay đổi lặng lẽ lịch sử khi thông tin sai có thể ảnh hưởng quyền hạn, đánh giá quyết định hoặc truyền thông.

## 11. Giao thức cập nhật trong thời gian ứng phó

Khi thời gian ngắn, một cuộc hội thoại ra quyết định nên dùng cấu trúc ngắn có thể đọc thành tiếng:

> “**Quyết định D02:** Tôi, IC trực, phê duyệt canary tối đa 10% checkout vùng sg qua Q **sau khi** Payments Lead xác nhận idempotency và đối soát. Payments Lead thực hiện, On-call SRE kiểm chứng 5xx, latency, giao dịch và rủi ro trùng trong cửa sổ đã thống nhất. Nếu gặp lỗi giao dịch hoặc không đạt kiểm tra, dừng mở rộng và báo IC. Scribe ghi thời điểm và link evidence.”

Scribe nhắc lại **một câu xác nhận** nếu có nội dung mơ hồ: “Đã phê duyệt 10% có điều kiện, chưa phê duyệt toàn bộ lưu lượng, đúng không?”. Việc nhắc lại phạm vi đặc biệt hữu ích với thao tác có hậu quả lớn.

### 11.1. Chốt quyết định khi không đủ người trên cuộc gọi

Một số quyết định được phê duyệt qua công cụ có audit trail hoặc nhắn tin trong kênh được quy định. Ghi lại:

- Người gửi lệnh và cơ chế xác minh danh tính theo hệ thống đang dùng.
- Bằng chứng được cung cấp để người chốt đánh giá.
- Nội dung được phê duyệt chính xác, mốc thời gian và điều kiện giới hạn.
- Người tiếp nhận và xác nhận đã hiểu phạm vi.
- Kênh/record liên kết để kiểm tra sau sự cố.

Không biến “đề xuất gửi qua chat” thành “đã được duyệt” khi chưa có phản hồi của người có thẩm quyền. Tình huống khẩn cấp được xử lý theo quy tắc escalation hoặc cơ chế khẩn cấp đã có, không tự thiết kế quyền mới trong sự cố.

### 11.2. Bàn giao ca

Một bản bàn giao tốt gồm:

1. **Quyết định đang có hiệu lực:** D nào đang điều khiển hướng ứng phó hiện tại?
2. **Phạm vi và điều kiện:** quyết định nào có điều kiện chưa được đáp ứng hoặc sắp hết cửa sổ thử?
3. **Action owner:** ai thực hiện bước nào, trạng thái, hạn kiểm tra và liên hệ.
4. **Kết quả:** những bước nào đã thực thi, metric nào đã cải thiện, còn điểm chưa chắc chắn nào.
5. **Rủi ro và ngưỡng dừng:** điều gì buộc IC mới phải đổi hướng ngay?
6. **Nhịp truyền thông:** thông báo nào đã gửi, bản tiếp theo dự kiến khi nào, ai chịu trách nhiệm.

Người nhận ca xác nhận tiếp quản vai trò và hiểu các điều kiện dừng. Ghi thời điểm handoff, không chỉ tên người mới. Một quyết định có owner là người đã rời ca phải được tái phân công rõ ràng.

## 12. Kết nối quyết định với truyền thông và chứng cứ

Decision log hỗ trợ Communications Lead nói đúng về hướng xử lý nhưng **không thay thế quy trình phê duyệt nội dung đối ngoại**.

| Điều nội bộ đã quyết | Thông tin có thể chuyển tải | Điều tránh khẳng định |
| --- | --- | --- |
| IC phê duyệt rollback có điều kiện | “Đội đang triển khai biện pháp giảm tác động và sẽ kiểm tra chỉ số” | “Đã sửa lỗi” khi thao tác chưa bắt đầu |
| Rollback hoàn tất, 5xx chưa giảm | “Biện pháp vừa áp dụng chưa cho thấy cải thiện bền vững; đang đánh giá phương án khác” | “Root cause chắc chắn không phải bản deploy” |
| Canary Q đạt tiêu chí trong phạm vi 10% | “Đội đang kiểm tra một phương án định tuyến thay thế theo giai đoạn” | “Toàn bộ thanh toán đã bình thường” |
| IC xác nhận MONITORING | “Các chỉ số chính đã cải thiện; chúng tôi tiếp tục theo dõi và kiểm tra giao dịch” | “Mọi hậu quả đã được giải quyết” khi còn backlog |
| IC xác nhận RESOLVED với bằng chứng | “Dịch vụ đã khôi phục theo tiêu chí vận hành đã kiểm tra” | “Đã kết luận nguyên nhân” nếu hậu kiểm chưa xong |

Nhật ký truyền thông cần lưu **người duyệt, đối tượng, kênh, nội dung/link đã phát và thời điểm phát thực tế**. Thời điểm IC quyết định gửi thông báo không đồng nghĩa thời điểm tin nhắn đã được gửi. Nếu thông tin cập nhật thay đổi, cần đính chính theo kênh phù hợp và giữ dấu vết.

### 12.1. Phân loại tài liệu công khai và nội bộ

Decision log thường chứa chi tiết topology, cấu hình, dữ liệu giao dịch, ID nội bộ, quyền phê duyệt và giả thuyết chưa xác nhận. Khi truyền thông rộng:

- Chỉ trích dữ kiện phù hợp, được người có trách nhiệm xác nhận.
- Không đưa token, khóa bí mật, thông tin cá nhân, ID giao dịch nhạy cảm hoặc log gốc chứa dữ liệu khách hàng vào tài liệu phổ biến rộng.
- Giữ evidence gốc trong kho phân quyền, trích phần đủ cho điều phối và liên kết có kiểm soát.
- Tách trạng thái “đã phê duyệt gửi” và “đã gửi” để biết người nhận thật sự được thông báo lúc nào.

## 13. Decision log phục vụ postmortem không đổ lỗi

Postmortem không đổ lỗi không có nghĩa mọi quyết định đều hợp lý hoặc không cần cải tiến. Nó nghĩa là đánh giá **quá trình ra quyết định trong điều kiện thông tin thực tế, áp lực thời gian và ràng buộc hệ thống**, thay vì quy lỗi người chốt sau khi đã biết kết quả.

Một postmortem có thể dùng decision log để hỏi:

| Câu hỏi | Dữ liệu cần nhìn |
| --- | --- |
| Tại thời điểm IC chọn rollback, đội **biết chắc** điều gì? | Snapshot nhận định, E01–E04 và thời điểm chúng có sẵn |
| Vì sao ưu tiên rollback trước failover? | Rationale, khả năng đảo ngược và rủi ro giao dịch |
| Có tín hiệu nào bị bỏ lỡ vì công cụ quan sát thiếu? | Trace, timestamp đến muộn, độ bao phủ metric |
| Khi rollback không hiệu quả, nhóm có đổi hướng kịp thời? | D01 outcome, D02 decision time và action timeline |
| Rủi ro nào trong canary Q đã được kiểm tra và rủi ro nào chỉ được giả định? | Preconditions, verification evidence và blind spots |
| Runbook có đủ hướng dẫn owner, rollback trigger và phương pháp đo chưa? | Các quyết định phải đưa ra ngoài quy trình có sẵn |
| Giao tiếp có phản ánh chính xác mức độ chắc chắn không? | Communications log và trạng thái duyệt/gửi |

Các phát hiện có thể biến thành cải tiến cụ thể:

- Thêm bước kiểm tra idempotency và đối soát vào runbook chuyển provider.
- Chuẩn hóa decision template, trường thời gian UTC và liên kết bằng chứng.
- Tự động gắn deployment job, dashboard và action owner vào Incident ID.
- Bổ sung cảnh báo khi rollback hoàn tất nhưng SLI chưa trở về ngưỡng.
- Diễn tập tình huống IC thay ca khi một quyết định có điều kiện đang được thực thi.
- Định nghĩa quyền phê duyệt cho thao tác ảnh hưởng dữ liệu, tránh tranh cãi trong lúc khẩn cấp.

Không chỉ dựa vào kết quả cuối cùng để kết luận “lẽ ra phải chuyển provider ngay”. Có thể lúc 10:12 đội **chưa biết** các điều kiện an toàn của tuyến dự phòng; chọn rollback trước là quyết định cần được đánh giá theo dữ kiện và rủi ro đã biết khi đó.

## 14. Các lỗi thường gặp

| Dấu hiệu | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Đã quyết rồi” nhưng không ghi ai chốt | Không rõ phạm vi thẩm quyền, khó bàn giao | Ghi người ra quyết định, vai trò, mốc UTC và kênh xác nhận |
| Ghi “do deploy” khi chỉ biết deploy xảy ra trước lỗi | Suy đoán biến thành sự thật, thiên lệch điều tra | Liệt kê quan sát và giả thuyết riêng; gắn bằng chứng |
| Một dòng “rollback lúc 10:12” | Không phân biệt duyệt, thực thi và kiểm chứng | Tách decided_at, started_at, completed_at, verified_at |
| Chỉ ghi phương án được chọn | Không biết đánh đổi đã cân nhắc | Ghi phương án thay thế đáng kể và lý do không chọn |
| Mọi hành động gán cho “team” | Không có owner đầu mối | Chỉ định action owner cụ thể và thời hạn kiểm tra |
| Quyết định không có điều kiện tiên quyết | Hành động bị hiểu thành phê duyệt vô điều kiện | Ghi approval gates, người xác nhận và điều kiện dừng |
| “Job thành công” được coi là “dịch vụ khôi phục” | Đóng sự cố quá sớm | Định nghĩa kiểm chứng SLI, synthetic, backlog và ổn định |
| Quyết định cũ bị sửa thành quyết định mới | Mất lịch sử tư duy và lệnh đã phát | Giữ D cũ, thêm D mới với `supersedes` và thời gian |
| Handover chỉ có vài dòng chat | Người trực mới không biết ngưỡng dừng và rủi ro | Bàn giao bản tóm tắt quyết định có hiệu lực và owner |
| Ghi quá chi tiết khiến Scribe không theo kịp | Không có decision log đúng thời điểm | Ghi 5–7 trường cốt lõi trước, bổ sung có dấu thời gian sau |
| Đưa log/tokens/PII vào decision log chia sẻ rộng | Rủi ro bảo mật và tuân thủ | Giữ nguồn gốc ở kho được phân quyền, chỉ lưu link/metadata an toàn |
| Postmortem chỉ trích người chốt vì outcome xấu | Giảm động lực báo cáo và thử nghiệm có kiểm soát | Đánh giá căn cứ, áp lực, quyền hạn và điều kiện hệ thống lúc quyết định |

## 15. Bài tập thực hành: ghi một quyết định có thể kiểm toán

### 15.1. Tình huống

Một API xác thực bắt đầu trả lỗi nhiều hơn sau khi thay đổi cấu hình kết nối. Các tin nhắn sau đến từ phòng xử lý trong **tình huống giả định**:

~~~text
09:00 UTC | Deploy bot: cập nhật config auth-service phiên bản cfg-17 hoàn tất.
09:05 UTC | Alert: tỷ lệ HTTP 503 tăng trên route /login.
09:08 UTC | On-call: "Có thể do cfg-17, nhưng database cũng đang chậm".
09:10 UTC | Technical Lead: "Đề xuất trả config về cfg-16".
09:11 UTC | IC: "Đồng ý, nhưng phải kiểm tra tương thích key/session và có cách quay lại".
09:12 UTC | Scribe: ghi nháp "Đã rollback".
09:14 UTC | Auth Owner: xác nhận điều kiện tương thích; bắt đầu rollback.
09:17 UTC | Deploy bot: áp dụng cfg-16 hoàn tất.
09:21 UTC | Monitor: 503 vẫn cao, đang phân tích mẫu mới.
~~~

### 15.2. Yêu cầu

1. Tạo `Decision ID D01`; ghi chính xác **thời điểm phê duyệt**, người chốt và phạm vi. Giải thích vì sao dòng “đã rollback” lúc 09:12 chưa phải bằng chứng thao tác hoàn tất.
2. Ghi hai quan sát đã xác nhận, ít nhất một giả thuyết chưa xác nhận và một phương án thay thế.
3. Ghi **điều kiện tiên quyết** IC đưa ra, action owner và mốc bắt đầu/hoàn tất thực thi.
4. Đề xuất ít nhất ba phép kiểm chứng kết quả, trong đó có phép đo trải nghiệm người dùng.
5. Cập nhật trạng thái D01 tại 09:21 và đề xuất câu hỏi cần kiểm tra trước quyết định D02.
6. Viết một thông điệp nội bộ ngắn, không khẳng định cfg-17 là root cause.

### 15.3. Đáp án gợi ý

**D01 — Chấp thuận rollback cấu hình có điều kiện**

| Trường | Câu trả lời mẫu |
| --- | --- |
| Decision maker / decided_at | IC trực, `2026-10-14T09:11:00Z` theo dữ liệu giả định |
| Quyết định | Rollback `auth-service` từ `cfg-17` về `cfg-16`, **chỉ sau khi** Auth Owner kiểm tra key/session compatibility và đường quay lại |
| Known facts | Deploy config lúc 09:00; alert HTTP 503 trên `/login` lúc 09:05 |
| Hypotheses | cfg-17 có thể làm thay đổi kết nối; database chậm cũng có thể góp phần |
| Alternatives | Tiếp tục điều tra thêm khi chưa rollback; giảm tải/điều chỉnh kết nối nếu chứng minh saturation |
| Action owner | Auth Owner; xác nhận điều kiện lúc 09:14, bắt đầu rollback lúc 09:14 |
| Completed at | Job deploy báo `cfg-16` áp dụng lúc 09:17 |
| Success checks | Phiên bản config trên instance mục tiêu, 503 của `/login`, độ trễ, synthetic login và tỷ lệ login thành công |
| Outcome lúc 09:21 | Job hoàn tất, nhưng 503 vẫn cao: **chưa đạt kỳ vọng về phục hồi dịch vụ** |
| Next investigation | Kiểm tra trace và độ trễ database, phạm vi client, ảnh hưởng session; cân nhắc D02 dựa trên bằng chứng mới |

Bản ghi của Scribe lúc 09:12 nên là “IC **đã phê duyệt rollback có điều kiện**; chưa thực thi”, rồi bổ sung thời điểm thực tế 09:14 và 09:17. Nếu quyết định được ghi vào tài liệu lúc 09:12, giữ `recorded_at=09:12Z` khác với `decided_at=09:11Z`. Việc ghi sai “đã rollback” cần được đính chính có dấu vết, không xóa im lặng.

Thông điệp nội bộ tham khảo:

> “09:21 UTC — API xác thực đang gặp HTTP 503 tăng trên tuyến /login. IC đã phê duyệt rollback cấu hình cfg-17 về cfg-16 sau khi xác nhận điều kiện kỹ thuật; job hoàn tất 09:17 UTC. Các chỉ số 503 chưa trở về ngưỡng vận hành, nhóm tiếp tục kiểm tra độ trễ dependency và khả năng đăng nhập đầu cuối. Chưa có đủ bằng chứng kết luận nguyên nhân gốc. Cập nhật tiếp theo theo lịch của IC.”

### 15.4. Tiêu chí tự chấm

Bài làm đạt yêu cầu nếu người khác có thể nhìn log và biết:

- Lệnh nào đã được **phê duyệt**, lệnh nào chỉ mới **đề xuất**, và khi nào owner thực sự thao tác.
- Ai có quyền chốt, ai nhận việc và ai chịu trách nhiệm xác nhận chỉ số.
- Quyết định được đưa ra vì dữ kiện nào; còn điều gì chỉ là giả thuyết.
- Điều kiện an toàn và phương án thay thế là gì; khi nào cần xem xét lại.
- Kết quả sau thao tác là gì và liệu đã được phép tuyên bố khôi phục hay chưa.
- Bằng chứng và lịch sử đính chính có thể truy vết được sau khi đổi ca.

## 16. Checklist quyết định trước, trong và sau sự cố

Trước khi xem một quyết định quan trọng là “đã ghi đủ”, kiểm tra:

- **Định danh:** có Incident ID, Decision ID, tiêu đề và vấn đề phải giải quyết?
- **Quyền hạn:** ai đề xuất, ai chốt, có đúng thẩm quyền hoặc điều kiện escalation?
- **Mốc thời gian:** có decided_at UTC, recorded_at UTC và thời gian thực thi riêng?
- **Bối cảnh:** tác động và severity tại thời điểm chốt đã được nêu, có đường dẫn bằng chứng?
- **Lý do:** lựa chọn gắn với mục tiêu, dữ kiện, giả định và ít nhất phương án thay thế đáng kể?
- **Phạm vi:** service, vùng, phiên bản, tỷ lệ lưu lượng, dữ liệu hoặc nhóm người dùng được xác định?
- **An toàn:** các điều kiện tiên quyết, rủi ro, blast radius và điều kiện dừng đã rõ?
- **Phân công:** có một action owner đầu mối, người kiểm chứng, mốc kiểm tra và cách escalation?
- **Kết quả:** tiêu chí thành công được định nghĩa trước, có phép đo sau thao tác, không đồng nhất job success với service recovery?
- **Thay đổi:** quyết định bị sửa/thu hồi có link tới quyết định thay thế và lịch sử đính chính?
- **Truyền thông:** ai phải được cập nhật, tin nào đã gửi và khi nào; có tránh nêu nguyên nhân chưa chứng minh?
- **Hậu kiểm:** có giữ những dữ kiện **đã biết khi ra quyết định** để phân tích công bằng và cải tiến runbook?

**Ghi nhớ:** quyết định tốt trong quản lý sự cố không chỉ là lựa chọn cuối cùng đem lại kết quả tốt. Nó là lựa chọn **có căn cứ tại thời điểm chốt**, nằm trong quyền hạn phù hợp, có người chịu trách nhiệm thực thi, được đo bằng tiêu chí rõ ràng và được xem xét lại khi bằng chứng thay đổi. Decision log làm rõ điều đó để Incident Command phối hợp nhất quán, giảm tác động nhanh, bàn giao ca an toàn, truyền thông trung thực và rút kinh nghiệm qua postmortem không đổ lỗi cùng các buổi diễn tập.
