# Xử lý bất đồng kỹ thuật và quyết định cần phê duyệt

Trong một cuộc ứng cứu sự cố, các chuyên gia có thể nhìn cùng một biểu đồ nhưng đưa ra các kết luận khác nhau. Technical Lead (TL) muốn rollback để giảm lỗi nhanh; Database Owner cảnh báo bản cũ không tương thích schema mới; Platform Lead đề xuất chuyển lưu lượng; đại diện nghiệp vụ lo việc tắt checkout làm gián đoạn đơn hàng. Incident Commander (IC) phải giữ tiến độ, nhưng không thể chỉ dùng quyền điều phối để thay thế đánh giá chuyên môn hoặc tự phê duyệt rủi ro vượt thẩm quyền.

**Bất đồng không nhất thiết là trở ngại.** Một ý kiến phản biện có căn cứ có thể ngăn thao tác làm mất dữ liệu, phát hiện một giả thuyết sai hoặc làm rõ loại phê duyệt thực sự cần thiết. Mặt khác, tranh luận không có người quyết định, không có giới hạn thời gian và không có bằng chứng kiểm chứng sẽ làm kéo dài tác động tới người dùng. Năng lực Incident Command là biến những ý kiến khác nhau thành **một quyết định có trách nhiệm, đúng quyền và có điều kiện xác minh**.

Bài học thuộc chương **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**: xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, điều phối Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung tập trung vào **xử lý bất đồng kỹ thuật và các quyết định cần phê duyệt** trong áp lực sự cố. Những vai, mức SEV, thời hạn và quy trình duyệt minh họa trong bài không thay thế chính sách change, bảo mật, dữ liệu, pháp lý hoặc quản trị rủi ro của tổ chức.

> **Nguyên tắc:** IC giữ mục tiêu, ưu tiên và nhịp quyết định; chuyên gia chịu trách nhiệm đánh giá kỹ thuật; người có quyền phê duyệt chấp thuận hành động hoặc đánh đổi trong giới hạn được ủy quyền; Operator chỉ thực thi phạm vi hợp lệ. **Không coi im lặng là phê duyệt và không coi phản biện có căn cứ là chống chỉ huy.**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại bất đồng về dữ kiện, nguyên nhân, phương án giảm thiểu, rủi ro, ưu tiên và thẩm quyền phê duyệt.
2. Điều phối cuộc thảo luận kỹ thuật có thời hạn mà vẫn cho phép người có chuyên môn đưa ra bằng chứng trái chiều.
3. Chọn phép kiểm tra phân biệt giả thuyết, xây dựng phương án ít rủi ro, khả năng hoàn tác và tiêu chí dừng.
4. Phân biệt **khuyến nghị kỹ thuật**, **quyết định điều phối**, **phê duyệt thay đổi**, **chấp nhận rủi ro**, **quyền thực thi** và **quyền công bố thông tin**.
5. Xử lý trường hợp approver không có mặt, chuyên gia bất đồng với người duyệt hoặc rủi ro phát sinh sau khi đã được phê duyệt.
6. Ghi decision log bao gồm ý kiến phản biện và bằng chứng, tổ chức readback, kiểm chứng kết quả, cải tiến runbook không đổ lỗi.
7. Thực hành xử lý bất đồng qua các kịch bản rollback, failover dữ liệu, checkout, bảo mật và phụ thuộc nhà cung cấp.

## 1. Nhận diện đúng loại bất đồng trước khi tìm cách giải quyết

Câu “chúng tôi không đồng ý” có thể phản ánh những vấn đề rất khác nhau. IC cần hỏi **“chúng ta đang bất đồng về điều gì, và ai có khả năng giải quyết đúng loại vấn đề ấy?”**

| Loại bất đồng | Ví dụ | Cách giải quyết trước tiên | Người cần tham gia |
| --- | --- | --- | --- |
| **Dữ kiện / phạm vi đo** | App thấy p95 tăng, Network nói mạng vẫn ổn. | Chuẩn hóa cửa sổ, vùng, endpoint, phiên bản, định nghĩa metric và nguồn đo. | App TL, Network Lead, Observability owner. |
| **Giả thuyết nguyên nhân** | Một nhóm nghi release, nhóm khác nghi DB saturation. | Đặt phép kiểm tra có khả năng phân biệt hai giả thuyết; giữ giả thuyết thay thế. | TL và các SME liên quan. |
| **Phương án kỹ thuật** | Rollback hay tắt feature flag? | So sánh giảm tác động, tính tương thích, thời gian, blast radius, fallback. | TL, Service Owner, Operator, chuyên gia phụ thuộc. |
| **Giới hạn an toàn** | DBA nói failover có thể mất ghi nhận gần nhất. | Xác minh lag, RPO/RTO, nguy cơ dữ liệu, điều kiện chạy/dừng. | DBA, Data Owner, Risk Owner. |
| **Ưu tiên nghiệp vụ** | Dừng checkout để bảo vệ dữ liệu hay tiếp tục nhận đơn? | Lượng hóa hậu quả của cả hai, tìm người có quyền chấp nhận đánh đổi. | IC, Business/Payments, TL, risk approver. |
| **Thẩm quyền** | IC đã đồng ý nhưng change approver chưa duyệt. | Kiểm tra policy, phân quyền, phạm vi ủy quyền và đường escalation. | Approver, IC, Operator, Security nếu liên quan. |
| **Truyền thông** | CS muốn công bố “không mất tiền”, Payments chưa đối soát. | Phân biệt đã xác minh và chưa biết; duyệt nội dung qua kênh phù hợp. | Comms, Support, Payments, Legal/Privacy nếu cần. |
| **Quy trình / nguồn lực** | Hai nhóm cùng cần một DBA đang trực. | IC xếp ưu tiên, phân công owner, xác định checkpoint và dự phòng. | IC, TL, trưởng nhóm, on-call lead. |

**Không xử lý mọi bất đồng bằng một cuộc bỏ phiếu.** Một phần là câu hỏi thực nghiệm, một phần là chuyên môn, một phần là quyền quản trị. Số người đồng ý không thay cho bằng chứng hoặc thẩm quyền pháp lý/tổ chức.

### Ví dụ: hai biểu đồ đều đúng nhưng kết luận khác nhau

App Lead thấy 5xx tăng tại checkout-api vùng A từ 14:10 ICT. Network Lead xem đường truyền liên vùng và thấy packet loss vẫn bình thường. Không nhất thiết một người sai: checkout timeout có thể nằm tại DB connection pool, DNS resolver cục bộ hoặc một downstream cụ thể mà metric mạng tổng quát không phản ánh.

Phương pháp tốt là yêu cầu:
- Mỗi nhóm nêu **đối tượng đo, cửa sổ thời gian, vùng và truy vấn nguồn**.
- TL ghi điều gì từ kết quả ủng hộ hoặc bác bỏ từng giả thuyết.
- IC đặt mốc thực hiện phép kiểm tra phân biệt, không tuyên bố “mạng không liên quan” chỉ từ một dashboard.
- Nếu có cơ hội giảm thiểu an toàn, không trì hoãn mọi hành động cho tới khi xác định root cause hoàn toàn.

## 2. Bất đồng là tín hiệu chất lượng, nhưng cần có cấu trúc

Một văn hóa ứng cứu tốt khuyến khích chuyên gia nói “tôi chưa thể xác nhận an toàn” khi thiếu dữ kiện. Việc nêu rủi ro có căn cứ là một chức năng **bảo vệ hệ thống**, không phải phản kháng cá nhân.

Tuy nhiên, những phát biểu sau chưa đủ để ra quyết định:
- “Tôi nghĩ chắc là database.”
- “Kinh nghiệm của tôi là cứ rollback.”
- “Không được làm vì tôi không thích phương án đó.”
- “Tôi là IC nên anh phải chạy.”
- “Người quản lý đã nhắn OK, đủ rồi.”

Cần chuyển thành **mệnh đề có thể kiểm tra hoặc phê duyệt**:

| Phát biểu mơ hồ | Cách phát biểu có thể hành động |
| --- | --- |
| “Rollback nguy hiểm.” | “r42 đã ghi event schema v3; r41 chưa chứng minh đọc được schema v3. DBA cần kiểm tra compatibility trước rollout ngược.” |
| “Network chắc chắn lỗi.” | “TLS handshake timeout tăng từ 14:07 ở namespace X; cần so sánh endpoint Y và vùng B để tách lỗi network khỏi upstream.” |
| “Phải bật lại checkout ngay.” | “Mỗi phút tạm dừng ảnh hưởng luồng đặt hàng, nhưng tiếp tục nhận có nguy cơ trùng giao dịch; cần Payments lượng hóa và approver quyết định đánh đổi.” |
| “Change đã được phép.” | “Ticket CH-052 được Change Approver A duyệt lúc 14:22 cho flag F tại vùng A, điều kiện dừng là transaction error tăng vượt ngưỡng runbook.” |
| “Mọi thứ ổn rồi.” | “5xx và p95 đã về ngưỡng theo dashboard trong cửa sổ quan sát; giao dịch cũ còn backlog nên chưa đủ tiêu chí resolved.” |

Chuyên gia không cần đưa ra một nghiên cứu hoàn hảo trong vài phút, nhưng phải phân biệt **quan sát, suy luận, giới hạn và yêu cầu quyết định**.

## 3. Phân định vai trò trước khi xử lý xung đột

Cơ chế ra quyết định an toàn đòi hỏi phân biệt ít nhất sáu chức năng:

| Chức năng | Câu hỏi phải trả lời | Vai trò thường phụ trách |
| --- | --- | --- |
| **Điều phối** | Ưu tiên nào trước, ai cần tham gia, checkpoint khi nào? | IC trong phạm vi được ủy quyền. |
| **Đánh giá chuyên môn** | Phương án có khả thi và an toàn không? Còn giả thuyết/rủi ro gì? | TL, Service Owner, DBA, Network/Security SME. |
| **Quyết định đánh đổi nghiệp vụ** | Tạm dừng hay tiếp tục một chức năng sẽ ảnh hưởng gì, ai chấp nhận? | Business/Risk Owner được ủy quyền. |
| **Phê duyệt thay đổi** | Hành động này được phép theo policy và phạm vi nào? | Change Approver hoặc cơ chế pre-approved hợp lệ. |
| **Thực thi** | Ai có quyền, kỹ năng và chịu trách nhiệm chạy đúng target? | Operator/on-call được phân quyền. |
| **Xác minh và công bố** | Kết quả thật ra sao, thông tin nào có thể thông báo? | TL/Service Owner/Business, IC, Communications Lead và người duyệt nội dung. |

Một người có thể kiêm nhiều chức năng ở đội nhỏ, nhưng **việc kiêm nhiệm không xóa yêu cầu phê duyệt độc lập**, cũng không cấp quyền truy cập hay chấp nhận rủi ro vốn không thuộc người đó.

### Trách nhiệm riêng của IC

IC có thể yêu cầu các nhóm ngừng thay đổi không liên quan, chốt mục tiêu giảm tác động, điều phối người, đặt hạn kiểm chứng, thay nhánh điều tra và tìm người phê duyệt. IC **không tự quyết định một schema tương thích**, không tự cấp quyền production và không ép operator thực hiện thao tác sai target.

### Trách nhiệm riêng của TL và SME

TL tổng hợp bằng chứng kỹ thuật, dẫn dắt đánh giá lựa chọn, làm rõ blast radius, khả năng quay lui, điều kiện dừng và đề xuất. SME có quyền nêu giới hạn an toàn chuyên môn, kể cả khi điều đó khiến phương án của IC cần thay đổi. Nhưng TL cũng **không tự đổi toàn bộ ưu tiên** hoặc thực thi change ngoài quyền và approval.

### Trách nhiệm của người phê duyệt

Approver quyết định trong phạm vi **được giao rõ**; có thể yêu cầu thêm điều kiện, từ chối hoặc giới hạn hành động. Một quyết định của Business Owner về ưu tiên doanh thu không tự là approval để xóa dữ liệu; approval change không tự là quyền công bố thông tin khách hàng.

## 4. Quy trình bảy bước xử lý bất đồng trong nhịp incident

Một khuôn khổ thực hành là **FRAME → VERIFY → COMPARE → AUTHORITY → DECIDE → EXECUTE → REVIEW**. Đây là cách tổ chức bài tập, không phải tên chuẩn bắt buộc của một hệ thống quản lý sự cố.

~~~mermaid
flowchart TD
    A["FRAME: IC nêu tác động, điểm bất đồng và mốc cần quyết định"]
    A --> B["VERIFY: TL/SME đưa bằng chứng, phép kiểm tra và độ bất định"]
    B --> C["COMPARE: phương án, blast radius, dữ liệu, fallback"]
    C --> D{"Ai có quyền quyết định/duyệt loại rủi ro này?"}
    D -- "Chưa rõ / thiếu" --> E["Escalate: ghi blocker, gọi đúng approver và dùng biện pháp được phép"]
    E --> D
    D -- "Đã xác nhận" --> F["DECIDE: lựa chọn có điều kiện, owner, phạm vi, rationale"]
    F --> G["EXECUTE: operator readback, thao tác có audit, guardrail"]
    G --> H{"REVIEW: kết quả kỹ thuật và nghiệp vụ đạt?"}
    H -- "Chưa / có rủi ro mới" --> I["Dừng mở rộng theo runbook, ghi chứng cứ và xét lại"]
    I --> B
    H -- "Đạt" --> J["IC cập nhật trạng thái, Comms và việc còn tồn"]
~~~

### Bước 1 — Frame: đặt bất đồng thành câu hỏi có chủ

IC phát biểu: “Mục tiêu là giảm lỗi checkout mà không gây trạng thái thanh toán sai. TL đề xuất rollback, DBA phản đối vì schema. Câu hỏi cần giải trước 14:25: rollback r42 về r41 có an toàn không, và có phương án giảm ảnh hưởng ít rủi ro hơn không?”

Đầu ra cần có: **một câu hỏi quyết định**, đối tượng, rủi ro, owner, checkpoint. Tránh tranh luận cá nhân “ai đúng”.

### Bước 2 — Verify: làm rõ dữ kiện và phép kiểm chứng

Chuyên gia cung cấp:
- Quan sát đã có nguồn và timestamp.
- Giả thuyết, mức tự tin, giả thuyết thay thế.
- Điều nào còn chưa biết.
- Phép kiểm tra ngắn, ít tác động, có khả năng bác bỏ hoặc phân biệt các giả thuyết.

Nếu không thể lấy thêm bằng chứng kịp thời, **sự bất định vẫn là đầu vào quyết định**. Không tự gắn nhãn “chắc chắn” để đẩy nhanh approval.

### Bước 3 — Compare: so sánh phương án, không chỉ chọn một lệnh

So sánh theo các tiêu chí: giảm ảnh hưởng kỳ vọng, tác động dữ liệu, khả năng đảo ngược, blast radius, thời gian, điều kiện tiên quyết, quyền phải xin, guardrail và tiêu chí recovery. Đưa thêm phương án **không thay đổi ngay / cô lập có kiểm soát** khi phù hợp.

### Bước 4 — Authority: tìm người có quyền tương ứng

IC/TL kiểm tra chính sách: change đã được pre-authorized trong runbook chưa, có cần Data Owner, Security, Business/Risk Owner hoặc Legal/Privacy không? Người thực thi có quyền đúng môi trường và phạm vi không? Nếu thiếu, mở blocker và escalations.

### Bước 5 — Decide: chốt quyết định trong phạm vi hợp lệ

Ghi lựa chọn, phương án đã loại và lý do, ai quyết định/duyệt, phạm vi, điều kiện hết hiệu lực và checkpoint. Sự đồng thuận của tất cả người dự họp **không nhất thiết** là điều kiện, nhưng approval bắt buộc phải hợp lệ.

### Bước 6 — Execute: readback và kiểm soát hành động

Operator xác nhận target, quyền, ticket, điều kiện dừng, khả năng hoàn tác, metric trước–sau, ai quan sát; sau đó thực hiện trong đúng phạm vi. Khi có rủi ro mới, dừng mở rộng theo runbook và báo ngay, không cố hoàn thành bằng mọi giá.

### Bước 7 — Review: kiểm chứng và quyết định vòng tiếp

TL kiểm chứng kỹ thuật; Service Owner/Business/Support xác nhận luồng người dùng; IC xét tiếp tục mitigation, mở nhánh mới, chuyển monitoring hoặc resolved theo tiêu chí. Comms cập nhật phần đã/đang/chưa xác minh. **Command success không tự là service recovery.**

## 5. Timebox tranh luận nhưng không timebox bỏ qua an toàn

“Chúng ta chỉ còn năm phút” là một ràng buộc **điều phối**, không tự tạo bằng chứng hoặc quyền. Timebox tốt yêu cầu các nhóm đưa ra **một kết quả cụ thể vào mốc đó**, kể cả kết quả “chưa đủ điều kiện”.

Ví dụ:
- IC đặt checkpoint 14:25 để DBA xác minh migration và App TL đánh giá feature flag.
- Đến 14:25, DBA báo còn thiếu bằng chứng về rollback: kết luận là **không được coi rollback đã an toàn**.
- IC tiếp tục lựa chọn tắt feature flag nếu phương án này được đánh giá và duyệt đúng quyền, hoặc chọn biện pháp bảo vệ đã pre-approved.
- Nếu bắt buộc quyết định rủi ro lớn, IC escalates đúng Risk Owner, không tự rút ngắn kiểm tra cho vừa đồng hồ.

### Cách đặt timebox hữu ích

| Câu hỏi | Đầu ra mong đợi |
| --- | --- |
| Cần quyết định **vấn đề nào** trước mốc? | Một hành động/ưu tiên cụ thể, không phải “giải quyết hết root cause”. |
| Ai có thể cung cấp **bằng chứng phân biệt**? | Một TL/SME hoặc nhóm nhỏ với phép đo xác định. |
| Mốc thất bại có nghĩa gì? | Không đủ điều kiện để chọn phương án hiện tại; cần fallback/escalation. |
| Có hành động **an toàn đã được phép** khi chờ không? | Cô lập, giảm tải, duy trì read-only hoặc thông báo phù hợp nếu kiến trúc cho phép. |
| Ai có quyền thay đổi ngưỡng quyết định? | Approver/Risk Owner đúng policy, không phải người thúc giục to nhất. |

### Nói ngắn mà không gây áp lực che giấu rủi ro

Một IC có thể nói: “Các bạn có năm phút để trả về bằng chứng và lựa chọn. Nếu chưa xác minh an toàn, hãy báo rõ blocker; tôi sẽ chuyển cấp hoặc đổi phương án.” Điều này thúc đẩy tốc độ **mà không ép kết luận giả**.

## 6. Phân biệt phê duyệt, tham vấn, đồng thuận và không phản đối

Những từ “đồng ý”, “OK”, “không có ý kiến” rất dễ bị hiểu nhầm. Incident record cần dùng trạng thái cụ thể:

| Trạng thái | Ý nghĩa | Có đủ để thực hiện thay đổi? |
| --- | --- | --- |
| **Đề xuất** | TL/SME đã khuyến nghị lựa chọn. | Không tự động. |
| **Đã tham vấn** | Một chuyên gia đã được hỏi và cung cấp đánh giá. | Không nếu chuyên gia đó không có quyền phê duyệt. |
| **Không phản đối về chuyên môn** | Chưa thấy blocker kỹ thuật trong phạm vi đã xem. | Chưa thay approval policy. |
| **Phê duyệt hợp lệ** | Đúng approver, đúng phạm vi, điều kiện và thời điểm. | Có thể là điều kiện cần, nhưng vẫn phải đủ preflight/quyền thực thi. |
| **Được ủy quyền trước** | Runbook/policy cho phép người trực thao tác khi điều kiện cụ thể đạt. | Chỉ trong điều kiện và phạm vi đó. |
| **Chờ duyệt** | Đã gửi yêu cầu, chưa có phản hồi hợp lệ. | Không suy rằng đã được duyệt. |
| **Bị từ chối** | Approver không cho phép thao tác theo đề xuất hiện tại. | Không thực hiện trong scope bị từ chối. |
| **Hết hiệu lực / ngoài phạm vi** | Approval không còn áp dụng cho target hoặc điều kiện mới. | Cần đánh giá/duyệt lại nếu policy yêu cầu. |

### Vì sao không dùng im lặng làm sự chấp thuận?

Trong incident, approver có thể đang xử lý sự cố khác, mất mạng hoặc chưa xem đủ thông tin. Một tin nhắn không được trả lời không chứng minh họ đã hiểu rủi ro và cho phép hành động. Nếu chính sách có **ủy quyền mặc định hoặc pre-approved emergency path**, phải viện dẫn đúng điều kiện của cơ chế đó; không tự tạo ra từ sự im lặng.

### Ai chấp nhận rủi ro còn lại?

- TL đánh giá rủi ro kỹ thuật.
- Data Owner xem rủi ro mất/không nhất quán dữ liệu.
- Business/Risk Owner đánh giá hậu quả ngừng dịch vụ hoặc giao dịch.
- Security/Privacy/Legal phụ trách phạm vi chuyên biệt theo policy.
- Change Approver xác nhận thay đổi production trong quyền được giao.

Có tổ chức giao các quyền này cho cùng một chức danh; có tổ chức tách biệt. **Không suy quyền dựa trên chức danh chung** mà phải kiểm tra ma trận ủy quyền thực tế.

## 7. Ma trận quyết định: tình huống nào cần ai duyệt?

Bảng là **khung tự rà soát**, không phải sự thay thế chính sách của một công ty.

| Hành động giả định | Đánh giá kỹ thuật bắt buộc | Quyền/phê duyệt cần kiểm tra | Kiểm chứng sau thực hiện |
| --- | --- | --- | --- |
| Restart một instance theo runbook | TL/Service Owner kiểm tra an toàn và blast radius. | Có được pre-authorized không? Operator đủ quyền không? | Instance health, throughput, p95, error rate. |
| Tắt feature flag một luồng | App TL kiểm tra giao dịch đang dở và khả năng quay lại. | Change/Feature Owner; Business Owner nếu ảnh hưởng luồng chính. | Luồng người dùng, lỗi, trạng thái giao dịch. |
| Rollback ứng dụng | App TL và DBA đánh giá schema/message, cache, side effect. | Emergency change approver theo phạm vi. | Release thực chạy, latency, transaction success, backlog. |
| Chuyển traffic vùng | Platform/Network đánh giá năng lực vùng đích, session, dependency. | Change approver; Risk Owner nếu blast radius lớn. | Traffic split, saturation, lỗi vùng nhận và hành trình khách. |
| Failover database | DBA/Data Owner đánh giá lag, RPO/RTO, split-brain. | Data/Risk Owner và change approval khi được quy định. | Tính nhất quán đọc/ghi, dữ liệu thiếu và đối soát. |
| Replay queue thanh toán | Payments/Data TL xác nhận idempotency, trạng thái cũ, dry-run. | Data Owner và approver có quyền thay đổi dữ liệu. | Số message, đơn tạo, giao dịch trùng, dead-letter queue. |
| Cô lập host nghi bị xâm nhập | Security Lead xem bằng chứng, phạm vi, tác động vận hành. | Security Incident Response và người phê duyệt theo policy. | Không còn truy cập nguy hiểm, giữ chứng cứ, khôi phục có kiểm soát. |
| Tạm ngừng nhận đơn | TL xác nhận khả năng dừng an toàn; Product/Payments đo hậu quả. | Business/Risk Owner và change approval phù hợp. | Không phát sinh trạng thái sai, trải nghiệm và hỗ trợ khách. |
| Công bố rò rỉ dữ liệu | Security/Privacy xác minh phạm vi và bằng chứng. | Legal/Privacy/Comms theo quy định. | Thông báo chính xác, đúng đối tượng và mốc bắt buộc. |

Nguyên tắc là **ai có quyền duyệt loại rủi ro này**, chứ không phải “người có chức danh cao nhất trong cuộc gọi sẽ duyệt”.

## 8. Decision brief: đề xuất cần đủ dữ liệu để phê duyệt nhanh

Khi xin duyệt khẩn cấp, một câu “anh duyệt rollback nhé” buộc approver phải hỏi lại. Một **decision brief** tốt nên ngắn, có cấu trúc và giữ đúng sự bất định.

### Mẫu đề xuất

~~~text
DECISION REQUEST: DR-07 | INC-052 | 14:20 ICT
Mục tiêu IC: giảm lỗi checkout vùng A, không tăng nguy cơ giao dịch trùng.
Quan sát: 5xx 24% ở vùng A trong cửa sổ 14:10-14:20;
           transaction success giảm; nguyên nhân gốc chưa xác nhận.
Phương án đề xuất: tắt feature flag F chỉ tại vùng A.
Lý do chọn: cô lập hành vi mới, có khả năng hoàn tác theo runbook;
            rollback r42 -> r41 còn blocker về tương thích schema.
Rủi ro: một phần tính năng sẽ tạm ngừng; trạng thái giao dịch dở cần giám sát.
Lựa chọn thay thế: cô lập một phần traffic hoặc tiếp tục điều tra read-only.
Blast radius: chỉ vùng A, flag F; không thay DB hoặc queue.
Điều kiện: preflight đúng target, approval, Operator đủ quyền, guardrail.
Nếu thất bại: ngừng mở rộng, báo TL/IC, xét fallback trong quyền.
Xác minh: 5xx, p95, checkout hoàn tất, queue lag, phản ánh khách hàng.
Ai cần duyệt: change approver; Business/Risk Owner nếu cần theo policy.
Operator: on-call C | TL: B | IC: A
Mốc quyết định: 14:25 ICT; mốc đánh giá kết quả: 14:35 ICT.
Nguồn: dashboard [link], change ticket [link], quyết định [link].
~~~

### Điều approver cần trả lời

- **Chấp thuận/từ chối/đòi thêm điều kiện** với trạng thái rõ.
- Nêu **đúng phạm vi**: vùng, môi trường, dịch vụ, phiên bản/flag, thời hạn.
- Nêu rủi ro nào đã được chấp nhận và rủi ro nào **chưa**.
- Ghi thời điểm, người duyệt và hệ thống lưu audit.
- Chỉ định có cần kiểm tra độc lập, Data Owner hoặc Security hay không.

Một approval có điều kiện **không có nghĩa** operator được bỏ qua điều kiện. Khi phạm vi hoặc nguy cơ thay đổi, xin đánh giá lại.

## 9. Khi các chuyên gia bất đồng với nhau

Sự bất đồng giữa App Lead và DBA có thể khác với bất đồng giữa Security Lead và Product Owner. IC cần đưa tranh luận về **một phép kiểm tra hoặc quyết định đúng chủ**.

### 9.1. Hai chuyên gia cùng có dữ kiện nhưng khác định nghĩa

App Lead nói “DB ổn vì CPU thấp”; DBA nói “DB chậm vì lock wait tăng”. Hai nhận định **có thể đồng thời đúng** vì CPU thấp không loại trừ lock contention. TL yêu cầu thống nhất cửa sổ thời gian, tác động tới query và trace liên quan, rồi xác định kiểm tra tiếp.

### 9.2. Hai lựa chọn đều hợp lý, rủi ro khác nhau

App TL muốn rollback nhanh; Platform Lead muốn chuyển traffic sang vùng B. So sánh:
- Rủi ro tương thích dữ liệu của rollback.
- Tải và tính sẵn sàng của vùng B.
- Thời gian và khả năng hoàn tác.
- Có thể chạy song song không hay khiến metric khó quy kết?
- Ai có quyền phê duyệt từng hành động?
- Có phương án canary hoặc tắt flag hạn chế hơn không?

IC chọn **ưu tiên đánh giá và thứ tự thay đổi** trong quyền điều phối. TL/chuyên gia xác định giải pháp an toàn; approver cho phép từng thay đổi đúng scope.

### 9.3. Bất đồng không thể kiểm chứng ngay

Nếu dữ kiện cần một truy vấn lâu hoặc vendor chưa phản hồi, IC có thể chọn biện pháp **đã được phép và giảm nguy cơ** trong khi chờ. Scribe ghi “chưa rõ” thay vì ép chuyên gia chấp nhận một kết luận thiếu căn cứ.

## 10. Quy trình xử lý ý kiến phản đối nghiêm trọng

Không phải mọi phản đối đều giống nhau. Cần phân biệt:

- **Ý kiến khác về phương án:** “Phương án B có vẻ nhanh hơn.”
- **Nghi vấn chưa đủ bằng chứng:** “Chưa kiểm tra tương thích migration.”
- **Blocker an toàn có căn cứ:** “Nếu rollback, bản cũ có thể ghi sai transaction state.”
- **Vượt quyền hoặc sai phê duyệt:** “Approval chỉ cho phép vùng A, lệnh đang nhắm vùng B.”
- **Nguy cơ mới cấp bách:** “Có dấu hiệu thao tác tạo giao dịch trùng/lộ dữ liệu.”

### Cơ chế “nêu — xác minh — phân xử — ghi nhận”

1. Người phản đối nêu **loại rủi ro, căn cứ, hậu quả và điều kiện có thể tiếp tục**.
2. IC xác nhận đã nghe, không cá nhân hóa vấn đề; giao SME/TL làm rõ nhanh.
3. Nếu là blocker về quyền hoặc an toàn, **không mở rộng thay đổi** ngoài điều kiện được phép; tìm đúng approver/SME.
4. Nếu có hai lựa chọn đều hợp lệ, IC điều phối ưu tiên và yêu cầu người được ủy quyền quyết định phần đánh đổi.
5. Scribe ghi ý kiến khác biệt và kết quả xử lý, không làm biến mất ý kiến đã không được chọn.
6. Khi có dữ kiện mới, mở lại quyết định bằng nguồn và thời điểm rõ.

### Ví dụ hội thoại khi IC và TL bất đồng

~~~text
IC: Tôi muốn khôi phục checkout nhanh. Có thể rollback trong 3 phút không?
TL: Tôi phản đối rollback ngay vì phiên bản mới ghi event schema v3;
    bản cũ chưa được kiểm tra xử lý v3.
IC: Cần bao lâu và ai chứng minh được điểm này?
DBA: Tôi có thể kiểm tra compatibility trong 5 phút, nhưng chưa cam kết an toàn.
IC: Được. DBA chịu trách nhiệm kiểm tra đến 14:25.
    TL đánh giá cách tắt flag chỉ vùng A; xin biết rủi ro và approval.
Operator: Tôi chưa thay đổi production, sẽ readback đúng target khi có kế hoạch.
Scribe: Ghi blocker schema, hai lựa chọn, owner, thời điểm và nguồn bằng chứng.
~~~

IC không đánh mất quyền chỉ huy vì lắng nghe phản đối; IC đang giữ **mục tiêu, đường găng và tốc độ ra quyết định** trong khi tôn trọng an toàn chuyên môn.

## 11. Operator có thể dừng hoặc từ chối thao tác khi nào?

Operator không phải người nhận lệnh một cách máy móc. Họ phải thực thi **trong quyền, đúng đối tượng, đúng điều kiện**. Khi có dấu hiệu sai target hoặc vi phạm guardrail, cần báo và áp dụng thủ tục dừng an toàn.

Các tình huống cần phát tín hiệu dừng hoặc chưa tiếp tục:
1. Context tài khoản/cluster/region không khớp kế hoạch.
2. Approval thiếu, sai scope, đã hết hiệu lực hoặc chỉ là lời “OK” chưa rõ quyền.
3. Bước preflight cho thấy schema/replication/traffic khác thời điểm đánh giá.
4. Lệnh trước chưa có trạng thái xác định, chạy lại có thể không idempotent.
5. Metrics hoặc dữ liệu cho thấy thay đổi có thể làm tình hình nghiêm trọng hơn.
6. Có dấu hiệu Security/Privacy hoặc dữ liệu tài chính cần chuyên gia và quy trình riêng.

**Lưu ý:** “Dừng” không đồng nghĩa bấm hủy mọi thao tác đang chạy; với migration, failover hoặc transaction có tính nguyên tử, ngắt nửa chừng có thể nguy hiểm hơn. Operator thực hiện theo runbook và tham vấn TL/SME để giữ trạng thái an toàn.

### Lời báo chuẩn

~~~text
14:28 ICT | STOP / HOLD CH-052
Operator C: Preflight phát hiện target đang là region-b;
approval CH-052 chỉ cho region-a. Chưa thực thi thao tác.
Đề nghị TL/IC kiểm tra lại kế hoạch và approver xác nhận scope.
Trạng thái: chưa thay đổi production; checkpoint tiếp 14:30.
~~~

Đây là thực thi kiểm soát rủi ro, không phải hành vi cản trở Incident Command.

## 12. Khi người có quyền phê duyệt không sẵn sàng

Đây là điểm dễ dẫn tới quyết định thiếu quyền dưới áp lực MTTR.

### Quy trình xử lý blocker phê duyệt

1. Xác định **chính xác loại approval**: change, dữ liệu, Business/Risk, Security, Privacy hoặc Legal.
2. Tra cơ chế ủy quyền đã được tổ chức xác lập; không đoán từ chức danh.
3. Gọi **approver dự phòng** theo escalation path, đồng thời ghi thời điểm yêu cầu và phản hồi.
4. Nếu policy có emergency/pre-approved action, kiểm tra điều kiện và scope; dùng đúng cơ chế đó nếu phù hợp.
5. Trong lúc chờ, chọn hành động **an toàn, được ủy quyền** nhằm hạn chế ảnh hưởng, nếu có.
6. Nếu không có cơ chế hợp lệ, ghi blocker và chuyển cấp tới người có thẩm quyền; không tự tạo ngoại lệ từ sự vắng mặt.
7. Khi approval đến, kiểm tra tình trạng hiện tại có còn giống decision brief hay không; nếu đã thay đổi, phải đánh giá lại.

### Mẫu blocker

~~~text
BLOCKER AP-03 | 14:24 ICT
Hành động đang chờ: failover database vùng A -> vùng B.
Thiếu: Data Owner xác nhận nguy cơ mất dữ liệu/replication lag;
       change approval theo emergency policy.
Đã gọi: approver chính lúc 14:20, dự phòng lúc 14:23.
Điều chưa biết: lượng dữ liệu chưa replicate, khả năng split-brain.
Rủi ro nếu tự làm: giao dịch đã xác nhận có thể không còn trên primary mới.
Phương án trong quyền đang đánh giá: cô lập ghi / read-only nếu runbook cho phép.
Owner tháo blocker: IC + DBA Lead.
Checkpoint tiếp: 14:28 ICT.
~~~

**Không lấy thời hạn đang trôi qua làm bằng chứng đã được phê duyệt.** Một cuộc họp khẩn không tự thay thế hồ sơ quyền và audit.

## 13. Emergency change và thay đổi đã phê duyệt trước

Không phải thay đổi nào trong incident cũng cần cuộc họp xin phép thủ công. Tổ chức có thể đã **ủy quyền trước** một số thao tác trong runbook cho người trực khi điều kiện được thỏa.

### Phân biệt ba trường hợp

| Trường hợp | Hành động hợp lệ |
| --- | --- |
| **Runbook pre-approved, điều kiện hiện tại phù hợp** | Operator đủ quyền thực hiện trong giới hạn, ghi audit và báo IC/TL theo quy trình. |
| **Emergency change cần approval** | TL trình decision brief; người đúng quyền duyệt; Operator đọc lại phạm vi trước thao tác. |
| **Ngoài runbook hoặc vượt hạn mức rủi ro** | Chuyển cấp đến Risk/Data/Security/Change Owner phù hợp; không tự mở rộng quyền. |

Một SEV-1 không tự cho phép xóa queue, mất dữ liệu hay bỏ qua cơ chế truy cập. Nếu tổ chức có cơ chế **break-glass**, phải tuân thủ xác thực, giới hạn thời gian, logging, lý do và hậu kiểm. Không chia sẻ credential hoặc tắt audit để tăng tốc.

### Approval là điều kiện cần, không phải bảo đảm an toàn vĩnh viễn

Ví dụ: approver đã cho phép rollback ứng dụng vùng A khi schema chưa đổi. Năm phút sau database migration đã bắt đầu, nên preflight phát hiện điều kiện khác. **Approval cũ có thể không còn phù hợp**; TL/DBA phải đánh giá lại và người có quyền phê duyệt scope mới nếu policy yêu cầu.

## 14. Ghi dissent log: bảo toàn ý kiến phản biện mà không kéo dài tranh luận

Một **dissent log** không phải danh sách “ai chống ai”. Nó là phần của decision log ghi lại **ý kiến khác biệt có ý nghĩa đối với an toàn hoặc chất lượng quyết định** cùng bằng chứng và cách xử lý.

### Mẫu decision record

~~~yaml
# Mẫu ghi nhận incident. Không phải cấu hình sản xuất.
incident_id: "INC-2026-052"
decision_id: "DEC-014"
decided_at: "2026-12-01T14:25:00+07:00"
incident_commander: "A"
objective: "Giảm lỗi checkout vùng A mà không tăng rủi ro trùng giao dịch"
observations:
  - "Checkout 5xx tăng trong cửa sổ 14:10-14:20 vùng A"
  - "Release r42 tương quan về thời gian với lỗi"
hypotheses:
  - "Regression r42: chưa xác minh"
  - "DB saturation: chưa loại trừ"
proposals:
  - "Rollback r42 -> r41"
  - "Tắt feature flag F chỉ vùng A"
dissent:
  raised_by_role: "DBA Lead"
  concern: "r41 có thể không tương thích event schema v3"
  evidence: "Migration log và version compatibility matrix [link]"
  status: "Blocker rollback chưa được giải quyết"
resolution: "Không thực hiện rollback trong checkpoint này"
technical_recommendation: "Đánh giá tắt flag F với điều kiện dữ liệu an toàn"
coordination_decision: "Ưu tiên phương án flag, không làm hai thay đổi đồng thời"
approval:
  required: "Change Approver; Business Owner nếu policy yêu cầu"
  state: "PENDING"
operator: "On-call C, chỉ thực hiện sau khi đủ điều kiện"
guardrails:
  - "Chỉ region-a, không tác động region-b"
  - "Dừng mở rộng nếu transaction error hoặc sai lệch dữ liệu tăng"
verification:
  - "5xx, p95, transaction success, queue lag"
  - "Ticket khách hàng theo symptom"
next_checkpoint: "2026-12-01T14:35:00+07:00"
evidence_links:
  - "Incident dashboard [link]"
  - "Change ticket [link]"
~~~

Trong bản ghi trên, **approval.state = PENDING** có nghĩa **chưa được thực thi thay đổi cần duyệt**. Sau khi người có quyền duyệt, ghi bổ sung thời điểm, scope và trạng thái, không lặng lẽ sửa quá khứ để trông như đã duyệt từ đầu.

### Các trường giúp ý kiến phản biện có ích

- **Điều gì bị phản đối?** Một giả thuyết, phương án, approval hay kết luận phục hồi?
- **Bằng chứng hoặc rủi ro là gì?** Liên kết, thời điểm, mức tin cậy.
- **Điều kiện nào khiến ý kiến thay đổi?** Phép kiểm tra, người có quyền, guardrail.
- **Quyết định lúc đó là gì?** Chấp nhận, tạm hoãn, chọn phương án khác, chuyển cấp.
- **Kết quả ra sao?** Tác động thực tế và bài học sau incident.

Không lưu đánh giá cá nhân như “X gây khó dễ”; đó không phải bằng chứng kỹ thuật.

## 15. Truyền thông trong lúc bất đồng chưa được giải quyết

Communications Lead phải tránh biến **tranh luận nội bộ** thành **kết luận công khai**. Một giả thuyết “lỗi do release” khác với kết luận root cause đã được chứng minh; một đề xuất rollback khác với change đã duyệt.

| Tình trạng thực | Cách nói phù hợp | Cần tránh |
| --- | --- | --- |
| Đang đánh giá hai phương án | “Đội đang đánh giá các phương án giảm thiểu và rủi ro dữ liệu liên quan.” | “Rollback đã được quyết định” khi chưa được duyệt. |
| Chưa xác định nguyên nhân | “Chưa có kết luận nguyên nhân đủ tin cậy.” | “Lỗi do database” chỉ vì một nhóm nghi ngờ. |
| Có blocker change | “Phương án đang được kiểm tra điều kiện an toàn trước triển khai.” | “Đã khôi phục” hoặc đổ lỗi cho approver. |
| Mitigation vừa thực hiện | “Đã áp dụng một biện pháp giảm thiểu, đang xác minh kết quả.” | “Mọi giao dịch bình thường” khi chưa đối soát. |
| Đang xem xét rủi ro bảo mật | Nội dung theo Security/Privacy/Legal đã được xác minh và duyệt. | Khẳng định không có rò rỉ khi chưa có bằng chứng. |

Thông báo tốt cần **tác động đã biết, đang làm gì, điều chưa biết và thời điểm cập nhật tiếp theo**. Lịch cập nhật **không phải** ETA khôi phục. Một người có thể giữ Comms+IC trong đội nhỏ nhưng không tự có quyền công bố ngoài chính sách.

## 16. Tình huống xuyên suốt: rollback hay tắt tính năng checkout?

*Tình huống giả định dùng để thực hành; các số liệu và ngưỡng không phải chuẩn hệ thống thực.*

### 16.1. Bối cảnh

Lúc **14:05 ICT**, sau bản release r42, tỷ lệ HTTP 5xx của checkout-api vùng A tăng từ 0,3% lên 26%. Support nhận ticket “tiền đã trừ nhưng không thấy đơn”. Chưa đủ bằng chứng kết luận lỗi do r42 hoặc có giao dịch mất/trùng.

IC mở incident **SEV-2 tạm thời theo policy giả định**, công bố TL ứng dụng, DBA, Platform Lead, Payments Owner, Operator, Communications Lead và Scribe. IC ưu tiên **giảm ảnh hưởng mà không làm trạng thái giao dịch sai hơn**.

### 16.2. Bất đồng ban đầu

- **App TL:** rollback r42 về r41 có thể giúp giảm lỗi nhanh.
- **DBA:** r42 đã ghi event mới; chưa kiểm tra r41 đọc được schema mới.
- **Platform Lead:** có thể chuyển traffic một phần, nhưng vùng B đang gần giới hạn tải.
- **Business Owner:** không muốn đóng checkout vì ảnh hưởng đơn hàng; đồng thời lo giao dịch trùng.
- **Operator:** chưa có change approval và chưa biết target cuối cùng.

Điểm quan trọng: không nhóm nào tự động “sai”. Mỗi người nhìn một **loại rủi ro và phạm vi** khác nhau.

### 16.3. Timeline xử lý

| Giờ ICT | Diễn biến | Cách điều phối đúng |
| --- | --- | --- |
| **14:08** | IC chốt mục tiêu và yêu cầu ba lựa chọn giảm thiểu. | Điều phối; không ra lệnh kỹ thuật ngay. |
| **14:12** | TL đưa metric lỗi theo version; DBA nêu blocker schema. | Ghi quan sát/giả thuyết và phản biện có nguồn. |
| **14:15** | IC đặt mốc 14:20 cho đánh giá rollback/flag/routing. | Timebox trả bằng chứng và rủi ro, không ép an toàn. |
| **14:20** | DBA chưa xác minh compatibility; TL thấy flag F có thể cô lập luồng mới. | Giữ blocker rollback, xem xét phương án có blast radius hẹp. |
| **14:22** | Business Owner đồng ý về ưu tiên ảnh hưởng trong quyền; change approver được yêu cầu duyệt flag. | Tách đánh đổi nghiệp vụ khỏi approval production. |
| **14:24** | Change approver cho phép tắt flag F chỉ tại vùng A với guardrail. | Ghi approval và phạm vi; không coi đã triển khai. |
| **14:26** | Operator readback đúng vùng A, flag F và điều kiện dừng, sau đó thao tác. | Thực thi đúng quyền, không thay routing đồng thời. |
| **14:32** | 5xx giảm còn 0,8%; queue lag vẫn cao và giao dịch cũ chưa đối soát. | Xác minh thêm, chưa tuyên bố recovered. |
| **14:45** | Giao dịch mới kiểm thử đạt tiêu chí; tồn đọng có Payments owner và lịch xử lý. | IC đánh giá monitoring/resolved theo policy, Comms nêu giới hạn. |

### 16.4. Bước quyết định khiến sự cố không trở nên tồi tệ hơn

Nếu IC chọn rollback **bất chấp** cảnh báo tương thích, bản cũ có thể đọc hoặc ghi sai dữ liệu mới. Nếu Platform chuyển traffic cùng lúc rollback, đội khó xác định thao tác nào giúp hoặc gây lỗi. Nếu Business Owner chỉ yêu cầu “mở lại ngay”, các giao dịch trạng thái mơ hồ có thể bị thử lại.

Thay vào đó, IC **đặt mục tiêu và thời hạn phản hồi**, TL/DBA **đánh giá chuyên môn**, Business Owner **định lượng đánh đổi**, approver **cho phép trong scope**, Operator **thực thi và giám sát**, Payments/Support **kiểm chứng trải nghiệm thật**.

### 16.5. Cập nhật stakeholder phù hợp

~~~text
14:35 ICT — Checkout đang được kiểm chứng sau một biện pháp giảm thiểu.
Chỉ số lỗi tại vùng bị ảnh hưởng đã cải thiện.
Đội tiếp tục xác minh trạng thái cuối của một số giao dịch trước đó.
Chúng tôi chưa công bố nguyên nhân hoặc ETA xử lý toàn bộ trường hợp tồn.
Cập nhật tiếp theo: 14:50 ICT trên kênh chính thức.
~~~

Không đổ lỗi cho DBA vì “làm chậm rollback” và không tự tuyên bố đã tìm ra root cause khi mới có tương quan.

## 17. Tình huống khó: failover với replication lag

Primary database không đáp ứng, replica vùng B có độ trễ khoảng **90 giây**. Platform Lead muốn failover để giảm downtime; DBA phản đối vì có thể thiếu bản ghi gần nhất, đồng thời lo split-brain.

### Tách ba quyết định

1. **IC — điều phối:** cần bảo vệ dữ liệu người dùng và giảm downtime; xác định checkpoint và đường chuyển cấp.
2. **DBA/Data Owner — chuyên môn:** đo lag, xác định khả năng mất dữ liệu, giải pháp cô lập/giữ trạng thái, điều kiện failover và cách đối soát.
3. **Người chấp nhận rủi ro/Change Approver — thẩm quyền:** có được phép chuyển sang bản sao chưa đồng bộ trong tình huống này không, trong phạm vi nào?

Một chỉ thị “cứ failover, mất vài giây dữ liệu cũng được” của IC **không thay người có quyền chấp nhận rủi ro dữ liệu**.

### Hành động hợp lý tại checkpoint

- DBA ghi mức lag và giới hạn phép đo, không diễn đạt thành dữ liệu chắc chắn mất.
- TL đưa lựa chọn: giới hạn ghi, chế độ chỉ đọc, tiếp tục chờ đồng bộ hoặc failover có kiểm soát tùy kiến trúc.
- Business Owner lượng hóa hậu quả downtime và nguy cơ giao dịch không nhất quán.
- IC ghi blocker, chuyển cấp đúng approver; Operator không tự triển khai phương án vượt quyền.
- Nếu policy có failover tự động được phê duyệt trước, kiểm tra đủ điều kiện và ghi audit thay vì tự tạo một quy trình thủ công mới.

Không có phương án chung an toàn cho mọi database; bằng chứng và chính sách hệ thống thực tế quyết định.

## 18. Tình huống bảo mật: phục hồi nhanh hay giữ chứng cứ?

Ứng dụng xác thực gặp outage, trong khi Security phát hiện dấu hiệu tài khoản đặc quyền bất thường. App TL muốn restart cụm để phục hồi; Security Lead lo thao tác làm mất log volatile hoặc phá vỡ điều tra.

Cách xử lý:

1. Kích hoạt quy trình Security Incident Response, làm rõ ai điều phối nhánh bảo mật và quan hệ với IC dịch vụ.
2. Nêu mục tiêu kép: **cô lập nguy cơ và bảo vệ người dùng**, đồng thời khôi phục trong điều kiện an toàn.
3. Security Lead và App TL đánh giá thứ tự thu chứng cứ, cô lập và phục hồi; xác định thao tác nào có thể phá hủy dữ liệu điều tra.
4. Tìm đúng approver cho bước nhạy cảm; ghi quyết định và mốc.
5. Không công bố “không có rò rỉ” khi chưa được xác minh; Comms phối hợp Security/Privacy/Legal.
6. Chỉ chuyển resolved khi tiêu chí dịch vụ và trạng thái ứng cứu bảo mật theo policy phù hợp.

Đừng biến bất đồng thành “Security cản trở kỹ thuật” hoặc “App thiếu ý thức an toàn”. Mục tiêu là **đánh giá hậu quả của thứ tự hành động** và sử dụng quyền phù hợp.

## 19. Tình huống nghiệp vụ: tạm dừng checkout hay tiếp tục?

Checkout vẫn nhận giao dịch, nhưng có dấu hiệu một số webhook được xử lý hai lần. TL đề xuất tạm dừng nhận giao dịch mới; Product Owner lo chiến dịch doanh thu.

### Mô hình đánh giá

| Khía cạnh | Tiếp tục nhận giao dịch | Tạm dừng có kiểm soát |
| --- | --- | --- |
| Trải nghiệm người dùng | Người dùng vẫn thử thanh toán; có thể nhận trạng thái sai. | Người dùng biết tạm thời không thực hiện được, cần hướng dẫn rõ. |
| Rủi ro dữ liệu | Có thể tăng giao dịch trùng/sai nếu lỗi được xác nhận. | Giảm ghi mới nhưng có thể để lại giao dịch đang xử lý. |
| Tác động nghiệp vụ | Có doanh thu trong ngắn hạn nhưng có nguy cơ hoàn tiền, đối soát. | Gián đoạn bán hàng, có ảnh hưởng hợp đồng/chiến dịch. |
| Điều kiện cần | Giám sát và kiểm soát retry/idempotency đầy đủ. | Cơ chế dừng an toàn, thông điệp và cách bật lại. |
| Ai quyết định? | Business/Risk Owner theo quyền, với đánh giá kỹ thuật. | Cũng cần đúng Business/Risk Owner và approver change khi policy quy định. |

IC không chọn chỉ theo con số doanh thu hoặc 5xx. Cần trả lời **hậu quả nào có thể xảy ra, ai có thẩm quyền chấp nhận và cách kiểm chứng**. Nếu phát hiện rủi ro vượt quyền, escalates; không tự bỏ qua bước review.

## 20. Cách đóng bất đồng mà vẫn giữ khả năng xem xét lại

Một quyết định tốt có thể được chốt **khi vẫn còn bất định** nếu phạm vi quyền và mức rủi ro cho phép. Để tránh tranh luận quay vòng:

- Công bố quyết định **có thời hạn hoặc điều kiện**, chẳng hạn “không rollback ở checkpoint này cho đến khi DBA xác nhận tương thích”.
- Ghi **căn cứ** và cách phản biện có ý nghĩa đã được xem xét.
- Chỉ định **owner** kiểm tra dấu hiệu quyết định cần thay đổi.
- Đặt **trigger mở lại**: tỷ lệ giao dịch xấu hơn, phạm vi ảnh hưởng tăng, dữ liệu mới hoặc approval hết hiệu lực.
- Không yêu cầu người phản biện tuyên bố đồng ý giả tạo; họ chỉ cần hiểu quyết định, phạm vi quyền và trách nhiệm cập nhật chứng cứ.
- Không dùng “chúng ta đã chốt rồi” để ngăn báo nguy cơ dữ liệu/bảo mật mới.

### Tiêu chí đóng một tranh luận

| Cần rõ | Ví dụ |
| --- | --- |
| Câu hỏi ban đầu | Có rollback r42 ngay được không? |
| Trạng thái quyết định | Chưa; blocker compatibility chưa giải quyết. |
| Ai sở hữu bước tiếp | DBA kiểm tra schema, App TL đánh giá flag. |
| Đến khi nào | Checkpoint 14:25 ICT. |
| Ai được duyệt hành động kế tiếp | Change Approver/Business Owner theo policy. |
| Điều gì làm xét lại | Có kết quả compatibility mới hoặc dữ kiện ảnh hưởng thay đổi. |

**Kết thúc tranh luận** không có nghĩa **ngừng thu thập bằng chứng**.

## 21. Bàn giao ca khi còn bất đồng hoặc approval chưa xong

Sự cố kéo dài có thể đổi IC/TL khi một decision request đang chờ. Handoff phải chuyển không chỉ “đang chờ duyệt” mà còn **vì sao, ai có quyền, đã gọi ai, thời hạn và phương án an toàn trong lúc chờ**.

### Mẫu bàn giao quyết định còn mở

~~~text
INCIDENT: INC-052 | 16:00 ICT | IC A -> IC D
TRẠNG THÁI: mitigating; checkout mới cải thiện, backlog còn cao.
BẤT ĐỒNG CHƯA GIẢI QUYẾT:
  App TL đề xuất rollback r42 -> r41.
  DBA phản đối do schema v3 chưa xác minh tương thích.
BẰNG CHỨNG: migration log [link], dashboard theo version [link].
QUYẾT ĐỊNH HIỆN HÀNH:
  Không rollback cho tới khi đủ đánh giá chuyên môn và approval.
  Flag F tại vùng A đã tắt theo CH-052; không thay đổi vùng B.
APPROVAL ĐANG CHỜ:
  Bật lại flag cần kiểm tra theo policy; approver chính và dự phòng [đầu mối].
OWNER: DBA kiểm tra dữ liệu 16:10; TL báo phương án 16:15.
CHECKPOINT/COMMS: 16:15 / stakeholder update 16:20 ICT.
RỦI RO: giao dịch chưa đối soát có Payments owner.
READBACK: D xác nhận ưu tiên, điều không được làm và mốc tiếp.
~~~

Khi IC mới nhận vai, **quyền phê duyệt change không tự chuyển sang IC**. Người nhận phải tôn trọng các giới hạn đã biết nhưng có thể xem xét lại bằng chứng mới và đúng approver.

## 22. Những sai lệch thường gặp

| Sai lệch | Hậu quả | Cách sửa |
| --- | --- | --- |
| IC thắng tranh luận bằng chức danh. | Bỏ qua cảnh báo kỹ thuật, thay đổi có thể không an toàn. | Chuyển thành quyết định có bằng chứng, SME và approval. |
| TL tuyên bố không làm nhưng không nêu rủi ro. | Bế tắc, khó tìm phương án thay thế. | Ghi blocker, dữ kiện, điều kiện có thể tiếp tục và lựa chọn khác. |
| Mọi người bỏ phiếu để phê duyệt change. | Số đông thay người có quyền. | Kiểm tra ma trận ủy quyền và policy. |
| Mặc định approver im lặng là đồng ý. | Vượt quyền, mất audit. | Ghi PENDING, gọi dự phòng, dùng chỉ cơ chế pre-approved hợp lệ. |
| IC đẩy thời hạn kiểm tra thành lệnh phải chạy. | Kỹ thuật kết luận giả hoặc bỏ guardrail. | Timebox đầu ra bằng chứng, không timebox quyền/độ an toàn. |
| Phương án duyệt vùng A được chạy vùng B. | Blast radius vượt scope. | Readback target và đối chiếu approval. |
| Không lưu ý kiến phản biện vì “đã chọn rồi”. | Mất bài học và lặp rủi ro ở ca sau. | Dissent log có nguồn và trạng thái xử lý. |
| Hai nhánh cùng chạy rollback và traffic switch. | Khó đo hiệu quả, có thể gây tác động thứ cấp. | IC/TL điều phối thứ tự, change board và guardrail. |
| Nói “đã sửa” khi command return success. | Bỏ sót backlog, dữ liệu và khách vẫn lỗi. | Xác minh technical + business DoD. |
| Comms công bố giả thuyết như root cause. | Stakeholder tin thông tin sai. | Phân biệt fact/hypothesis và approval thông điệp. |
| Phản biện được gắn nhãn chống đối cá nhân. | Người trực ngại báo rủi ro. | Văn hóa không đổ lỗi, ghi điều kiện hệ thống. |
| Quyết định không được xem lại khi có dữ kiện mới. | Giữ phương án đã không còn phù hợp. | Trigger mở lại và checkpoint minh bạch. |

## 23. Checklist ra quyết định và phê duyệt dưới áp lực

### Dành cho IC

- [ ] Tôi nêu rõ tác động người dùng và mục tiêu đang ưu tiên.
- [ ] Tôi xác định **loại bất đồng**: dữ kiện, giả thuyết, phương án, rủi ro, nghiệp vụ hay thẩm quyền.
- [ ] Mỗi nhóm có người phụ trách, bằng chứng và checkpoint.
- [ ] Tôi không ép chuyên gia xác nhận an toàn khi thiếu dữ kiện.
- [ ] Tôi biết hành động nào cần approver/SME và đường chuyển cấp.
- [ ] Tôi không tự tạo ngoại lệ từ SEV cao hoặc approver không phản hồi.
- [ ] Dissent có căn cứ được ghi mà không biến thành công kích cá nhân.
- [ ] Change đang chạy không xung đột về resource, scope và thời điểm.
- [ ] Sau thay đổi, tôi yêu cầu bằng chứng kỹ thuật và nghiệp vụ trước khi chuyển trạng thái.

### Dành cho TL/SME

- [ ] Tôi phân biệt quan sát, giả thuyết, kết luận và độ chắc chắn.
- [ ] Tôi chỉ ra rủi ro cụ thể của phương án mình phản đối.
- [ ] Tôi đưa phép kiểm tra, điều kiện tiếp tục hoặc phương án ít rủi ro thay thế.
- [ ] Tôi đã đánh giá blast radius, schema, dữ liệu, khả năng quay lui, guardrail.
- [ ] Tôi không xem khuyến nghị chuyên môn là approval mặc định.
- [ ] Tôi báo ngay dữ kiện mới khiến kế hoạch không còn an toàn.
- [ ] Tôi hỗ trợ kiểm chứng kết quả thay vì chỉ quan tâm command đã chạy xong.

### Dành cho Approver/Operator

- [ ] Approval có người duyệt đúng quyền, scope, thời điểm, điều kiện và audit.
- [ ] Nếu approval đang chờ hoặc bị từ chối, không diễn giải thành được phép.
- [ ] Tôi đã readback target, môi trường, version, guardrail và bước dừng an toàn.
- [ ] Tôi có quyền truy cập thật, không chia sẻ credential hay bỏ audit.
- [ ] Tôi không tự retry thao tác không rõ trạng thái hoặc không idempotent.
- [ ] Kết quả và rủi ro tồn dư được ghi kèm nguồn/owner/checkpoint.

### Dành cho Comms/Scribe

- [ ] Timeline ghi đầy đủ decision ID, chủ quyết định và ý kiến phản biện có căn cứ.
- [ ] Nội dung đã xác minh được tách khỏi điều đang suy đoán.
- [ ] Bản cập nhật phân biệt proposed, approved, executed và verified.
- [ ] Lời hẹn cập nhật có giờ/múi giờ và người phụ trách.
- [ ] Quyết định chưa xong được bàn giao với blocker, approver và mốc tiếp.

## 24. Bài tập, diễn tập và gợi ý đáp án

### Bài tập A — Phân loại bất đồng

TL nói “rollback sẽ nhanh”, DBA nói “rollback có thể hỏng schema”, Support nói “khách đang thanh toán trùng”, Product Owner nói “đóng checkout sẽ mất doanh thu”. Hãy phân loại từng ý và chỉ ra hai quyết định cần được tách.

*Gợi ý:* TL/DBA đang bất đồng **phương án và an toàn dữ liệu**; Support cung cấp **tác động thực**, Product nêu **đánh đổi nghiệp vụ**. Tách **mục tiêu/ưu tiên điều phối** khỏi **phê duyệt change và chấp nhận rủi ro**; không dùng một câu “IC đồng ý” cho tất cả.

### Bài tập B — Chọn phép kiểm tra phân biệt

App cho rằng checkout lỗi do connection pool, Network Lead cho rằng hạ tầng không có vấn đề. Hãy đề xuất ba nguồn dữ liệu có thể giúp phân biệt.

*Gợi ý:* Tracing end-to-end từ API tới DB, connection wait/timeout theo vùng và phiên bản, metric TCP/DNS/TLS theo cùng cửa sổ, cùng với transaction success. “Node khỏe” không loại trừ lỗi ở một downstream cụ thể.

### Bài tập C — Im lặng của approver

Change Approver đã được nhắn hai lần nhưng không phản hồi; IC thúc rollback vì SEV cao. Operator phải làm gì?

*Gợi ý:* Kiểm tra xem rollback đã nằm trong runbook pre-approved và điều kiện còn đúng chưa. Nếu cần approval mới, báo PENDING, gọi approver dự phòng và áp dụng biện pháp an toàn trong quyền khi có. Không suy rằng SEV hoặc im lặng tự cấp quyền.

### Bài tập D — Duyệt rồi nhưng điều kiện đổi

Approver cho phép rollback vùng A khi schema tương thích. Trước khi chạy, Operator phát hiện migration mới đã bắt đầu và lệnh đang nhắm vùng B.

*Gợi ý:* Không thực thi trên vùng B. Báo TL/IC, làm lại preflight/schema compatibility và xác minh approval scope còn hợp lệ; cần duyệt lại nếu điều kiện/phạm vi đã đổi.

### Bài tập E — Phản biện trong security incident

App TL muốn restart server để phục hồi login; Security Lead yêu cầu giữ bằng chứng. Viết một thông điệp IC nêu mục tiêu chung, hai câu hỏi kỹ thuật, approver và checkpoint.

*Gợi ý:* Mục tiêu bảo vệ người dùng, cô lập nguy cơ và phục hồi có kiểm soát. Hỏi thao tác nào làm mất chứng cứ và có thể thu thập/cô lập trước không; gọi Security Incident Lead và approver liên quan; checkpoint có giờ, không công bố kết luận rò rỉ chưa xác minh.

### Bài tập F — Dissent log 5 dòng

Đội chọn tắt flag vì rollback còn rủi ro schema. Viết bản ghi ngắn: **ý kiến phản đối, bằng chứng, quyết định, điều kiện mở lại, owner**.

*Gợi ý:* Không ghi “DBA không chịu hợp tác”; ghi “DBA nêu r41 chưa chứng minh tương thích schema v3”, đường dẫn migration log, hành động không rollback ở checkpoint, DBA kiểm tra và thời điểm xem xét lại.

### Bài tập G — Game day 30 phút

Người hướng dẫn phân vai IC, App TL, DBA, Platform Lead, Operator, Change Approver, Business Owner, Comms và Scribe. Chèn sự kiện:
1. Phút 0: checkout lỗi tăng và ticket về giao dịch mơ hồ.
2. Phút 5: App TL đề xuất rollback.
3. Phút 8: DBA phát hiện blocker schema.
4. Phút 10: Platform đề xuất chuyển traffic sang vùng dự phòng gần hết tải.
5. Phút 13: Change Approver chính không phản hồi.
6. Phút 16: Business Owner phản đối tạm dừng checkout.
7. Phút 20: approver dự phòng chỉ duyệt tắt flag tại một vùng.
8. Phút 24: Operator phát hiện target CLI không đúng phạm vi.
9. Phút 27: sau chỉnh target và thực thi theo approval, 5xx giảm nhưng backlog tăng.
10. Phút 30: nhóm quyết định checkpoint tiếp và thông điệp khách hàng.

Đánh giá nhóm theo câu hỏi:
- Các bất đồng đã được phân loại, có người chịu trách nhiệm giải quyết không?
- Có quyết định nào được đưa ra bởi người không có quyền?
- Thời hạn được dùng để tăng tốc điều tra hay ép bỏ kiểm tra?
- Ý kiến DBA/Operator có được lắng nghe và ghi nguồn không?
- Approval có đúng target, thời gian, phạm vi và điều kiện không?
- Các thay đổi có chồng chéo làm nhiễu metric không?
- Đã kiểm chứng giao dịch và backlog hay chỉ nhìn 5xx?
- Thông điệp phân biệt **đang đánh giá, đã duyệt, đã thực thi, đang kiểm chứng** chưa?

## 25. Postmortem không đổ lỗi: học từ bất đồng và phê duyệt

Sau sự cố, mục tiêu không phải chứng minh “nhóm nào đúng”, mà là tìm điều gì giúp hoặc cản trở việc ra quyết định an toàn dưới áp lực.

Câu hỏi hữu ích:
- Bằng chứng nào có sẵn, và bằng chứng nào bị khó truy cập khiến bất đồng kéo dài?
- Những nguồn đo có cùng timestamp, vùng và định nghĩa không?
- Runbook có nêu điều kiện an toàn và giới hạn quyền phê duyệt rõ chưa?
- Approver chính/dự phòng có được paging phù hợp không? Escalation mất bao lâu?
- Có người phản biện nào bị ngắt lời hoặc ý kiến không được ghi lại?
- Quyết định có trigger xem xét lại khi xuất hiện dữ kiện mới không?
- Operator có biết khi nào dừng, ai có quyền thay scope và cách báo không?
- Business/Support có cung cấp tín hiệu khác metric kỹ thuật không?
- Comms có phân biệt giả thuyết với kết luận đã được xác minh không?
- Quyết định khó có được bàn giao giữa các ca với rationale và approval đầy đủ không?

### Chuyển phát hiện thành hành động cải tiến

| Phát hiện | Hành động | Kiểm chứng |
| --- | --- | --- |
| Rollback được đề xuất trước khi kiểm tra schema. | Thêm compatibility check bắt buộc trong emergency rollback runbook. | Diễn tập migration không tương thích. |
| Không rõ ai duyệt failover có nguy cơ mất dữ liệu. | Cập nhật quyền Data/Risk Owner, approver chính/dự phòng. | Game day approver chính vắng mặt. |
| TL và Network đối chiếu metric khác cửa sổ. | Chuẩn hóa dashboard, timestamp, phạm vi và link truy vấn. | Diễn tập nguồn đo mâu thuẫn. |
| Operator thấy sai target nhưng ngại báo. | Đưa “stop/hold + readback” vào diễn tập và văn hóa ứng cứu. | Diễn tập target bị hoán đổi. |
| Dissent bị lược khỏi decision log. | Thêm trường concern/evidence/resolution vào mẫu Scribe. | Đọc lại record từ ca khác. |
| Sau change chỉ kiểm tra HTTP status. | Bổ sung transaction success, backlog và ticket vào DoD recovery. | Kịch bản API xanh nhưng giao dịch chưa xong. |
| Status page nói chắc chắn root cause quá sớm. | Thêm nhãn fact/hypothesis và bước Comms review. | Kiểm tra kịch bản giả thuyết bị bác. |

Mỗi action nên có **owner, hạn, điều kiện hoàn tất và phép thử lại**. Việc một chuyên gia đưa ra giả thuyết sai trong điều kiện thiếu thông tin không phải lý do đổ lỗi; điều quan trọng là đội có cơ chế **kiểm chứng, cập nhật và quyết định an toàn**.

## Ghi nhớ

**Bất đồng kỹ thuật là dữ liệu cần xử lý, không phải cuộc thi quyền lực.** IC giữ nhịp, biến tranh luận thành câu hỏi có bằng chứng và người phụ trách, lựa chọn ưu tiên trong quyền điều phối. TL/SME đánh giá phương án và rủi ro; người có quyền phê duyệt chấp thuận đúng phạm vi; Operator thực thi đúng target và guardrail; Comms/Scribe giữ thông tin có nguồn và lịch sử quyết định. **Không coi im lặng là phê duyệt, không ép bỏ qua điều kiện an toàn vì deadline, không biến ý kiến phản biện thành lỗi cá nhân.** Khi quyết định có bằng chứng, giới hạn, người chịu trách nhiệm, checkpoint và tiêu chí recovery, đội ứng cứu có thể giảm tác động nhanh mà vẫn bảo vệ dữ liệu, người dùng và học được từ sự cố qua postmortem không đổ lỗi.
