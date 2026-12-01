# Phân biệt quyền điều phối với quyền quyết định chuyên môn

Trong một sự cố dịch vụ, **Incident Commander (IC)** phải giữ cho các nhóm hành động thống nhất; nhưng để giảm thiểu tác động, nhóm còn cần người **đủ năng lực chuyên môn** chọn biện pháp kỹ thuật, người **đủ quyền thực thi** trên production và người **có thẩm quyền chấp nhận rủi ro** khi một lựa chọn có hậu quả đáng kể. Nhầm lẫn các quyền này dễ gây ra hai tình huống nguy hiểm: IC biến mình thành người ra lệnh kỹ thuật mà không có đủ dữ kiện, hoặc nhiều chuyên gia tự triển khai các thay đổi xung đột mà không ai chịu trách nhiệm điều phối toàn cục.

Bài học thuộc chương **Tổ chức chỉ huy** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Phạm vi module là quản lý sự cố dịch vụ từ phát hiện, đánh giá và phân cấp tác động, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Trọng tâm ở đây là **ranh giới ra quyết định trong lúc ứng cứu**, đặc biệt khi áp lực khôi phục tăng cao, dữ liệu còn chưa đầy đủ và các nhóm có những ưu tiên khác nhau.

> **Nguyên tắc chính:** IC quyết định **mục tiêu, thứ tự ưu tiên, nhịp điều phối và khi nào cần chuyển cấp** trong phạm vi được ủy quyền. Người chịu trách nhiệm chuyên môn quyết định hoặc đề xuất **cách làm khả thi, an toàn và tiêu chí kiểm chứng** trong phạm vi năng lực và thẩm quyền. **Quyền phê duyệt rủi ro** và **quyền thực thi hệ thống** là những quyền riêng, không tự phát sinh từ hai vai trò trên.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyết định điều phối, quyết định chuyên môn, phê duyệt rủi ro, thực thi thay đổi và công bố thông tin.
2. Xác định ai là người chịu trách nhiệm với từng loại quyết định mà không dựa đơn thuần vào cấp bậc quản lý hoặc người nói to nhất trong cuộc gọi.
3. Chuyển mục tiêu do IC đặt ra thành phương án kỹ thuật có bằng chứng, giới hạn tác động, điều kiện dừng và cách xác minh.
4. Điều phối khi IC và chuyên gia bất đồng, khi có nhiều nhóm chuyên môn hoặc khi phương án cần phê duyệt khẩn cấp.
5. Ghi nhận quyết định, bàn giao quyền chỉ huy và bảo toàn thông tin để thực hiện postmortem không đổ lỗi.

## 1. Vì sao cần phân định quyền trong thời gian sự cố?

Hãy xét tình huống giả định: checkout không thể hoàn tất sau một lần triển khai. IC nói “ưu tiên khôi phục thanh toán trong phạm vi an toàn”. Technical Lead (TL) đề xuất quay về bản phát hành trước. Database Owner phát hiện bản cũ có thể không hiểu dữ liệu vừa được ghi. Người trực production đang có quyền triển khai, còn Business Owner lo ngại việc tạm dừng checkout ảnh hưởng doanh thu.

Nếu IC nói “tôi chịu trách nhiệm chỉ huy nên cứ rollback ngay”, nhóm có thể gây lỗi dữ liệu. Nếu TL tự rollback mà không báo IC, các nhóm khác có thể đồng thời bật một feature flag hoặc chuyển lưu lượng khiến việc xác minh trở nên bất khả thi. Nếu Business Owner chỉ yêu cầu “không được dừng bán hàng”, nhóm có thể tiếp tục xử lý sai giao dịch. Vấn đề cốt lõi không chỉ là **ai có chức danh cao hơn** mà là **ai có thông tin, năng lực, quyền hạn và trách nhiệm phù hợp với loại quyết định đang đưa ra**.

Một cơ chế Incident Command tốt cần đạt cả bốn mục tiêu:

- **Tốc độ:** các quyết định có owner và thời hạn, không chờ mọi người đồng thuận vô hạn.
- **An toàn:** phương án kỹ thuật được người có chuyên môn đánh giá, thao tác và phê duyệt đúng quyền.
- **Nhất quán:** một mục tiêu ưu tiên được truyền đạt; các thay đổi không xung đột.
- **Truy vết:** quyết định có dữ kiện, người quyết định, người phê duyệt, kết quả và thời điểm đánh giá lại.

## 2. Năm loại quyền cần tách biệt

### 2.1. Quyền điều phối (*coordination authority*)

Quyền điều phối cho phép IC **tổ chức hoạt động ứng cứu**: tuyên bố hoặc quản lý incident theo chính sách, đánh giá mức độ ảnh hưởng, triệu tập nhóm, phân công vai trò, chốt ưu tiên, sắp checkpoint, điều phối truyền thông, xử lý xung đột nguồn lực, yêu cầu đánh giá lại và chuyển cấp.

Ví dụ hợp lệ trong phạm vi ủy quyền: “Trong 10 phút tới, ưu tiên kiểm chứng khả năng rollback an toàn; TL checkout làm chủ phương án, DBA xác nhận dữ liệu, Operator chưa thay đổi production trước khi hoàn tất preflight; Comms cập nhật tình trạng đang điều tra lúc 14:20.”

IC chịu trách nhiệm **một bức tranh chung**. Điều đó không yêu cầu IC phải là chuyên gia sâu nhất về cơ sở dữ liệu, mạng, bảo mật hoặc dịch vụ thanh toán.

### 2.2. Quyền quyết định chuyên môn (*technical/professional decision authority*)

Người có chuyên môn liên quan, như TL, DBA, Security Lead, Network Lead, Service Owner hay người phụ trách dữ liệu, chịu trách nhiệm **đánh giá tính đúng đắn và an toàn của các giải pháp thuộc lĩnh vực họ sở hữu**. Tùy quy trình, họ có thể trực tiếp quyết định trong giới hạn đã được ủy quyền hoặc chỉ có quyền khuyến nghị để một người khác phê duyệt.

Ví dụ: “Rollback r42 về r41 không an toàn vì r42 vừa ghi cấu trúc sự kiện mới; đề xuất tắt feature flag giới hạn ở luồng checkout mới, sau đó kiểm tra giao dịch và backlog.”

Một đánh giá chuyên môn tốt phải làm rõ **bằng chứng, độ bất định, lựa chọn, điều kiện tiên quyết, rủi ro, khả năng quay lui và cách xác minh**. Thẩm quyền chuyên môn không đồng nghĩa được bỏ qua quy trình change management.

### 2.3. Quyền phê duyệt và chấp nhận rủi ro (*approval / risk acceptance authority*)

Một số hành động cần sự chấp thuận của vai trò được tổ chức chỉ định: chủ hệ thống, người phê duyệt emergency change, Data Owner, Security, Privacy/Legal, Business Owner hoặc cấp có quyền chấp nhận tổn thất tài chính.

Người duyệt trả lời một câu hỏi khác TL: **“Tổ chức có cho phép thực hiện thay đổi này và chấp nhận đánh đổi cụ thể này không?”**. Việc TL chứng minh thao tác có thể làm được không tự chứng minh tổ chức đã chấp nhận rủi ro liên quan.

Quyền phê duyệt có thể đã được giao trước qua runbook hoặc emergency change policy; khi đó nhóm vẫn phải kiểm tra **điều kiện áp dụng, phạm vi và bằng chứng ghi vết**. Không suy ra một ngoại lệ chỉ vì incident có cấp độ SEV cao.

### 2.4. Quyền thực thi (*execution authority*)

Operator hoặc người thực thi thay đổi phải có **quyền truy cập, kỹ năng và chỉ dẫn cụ thể** để thao tác trên môi trường liên quan. Một lệnh từ IC không cấp quyền production. Một quyết định được phê duyệt cũng không làm operator được phép tự mở rộng sang vùng, cluster, tài nguyên hay phiên bản khác.

Người thực thi có trách nhiệm **readback phạm vi**, kiểm tra đích, trạng thái ban đầu, điều kiện dừng, khả năng hoàn tác, ghi nhận kết quả và báo ngay điều bất thường. Khi phát hiện sai target, mất quyền hoặc dấu hiệu nguy cơ mới, operator cần **ngừng mở rộng thao tác và báo TL/IC**, theo quy trình an toàn.

### 2.5. Quyền phát ngôn và công bố (*communication authority*)

Communications Lead tổ chức các bản cập nhật dựa trên dữ kiện do IC/TL và các đầu mối cung cấp. Quyền **soạn**, **duyệt** và **phát** bản thông báo phải được phân biệt. Một IC hoặc TL có thể trả lời nội bộ trong kênh incident nhưng không mặc nhiên được công bố thông tin bảo mật, cam kết bồi thường hoặc xác nhận nghĩa vụ pháp lý.

| Loại quyền | Câu hỏi cốt lõi | Vai trò thường tham gia | Giới hạn phải nhớ |
| --- | --- | --- | --- |
| Điều phối | Ưu tiên việc gì, ai phối hợp, khi nào đánh giá lại? | IC | Không tự cho phép thao tác rủi ro hoặc vượt quyền chuyên môn. |
| Chuyên môn | Cách làm nào an toàn/khả thi, bằng chứng và tiêu chí kiểm chứng? | TL, Service Owner, DBA, Security Lead, SME | Không tự thay đổi ưu tiên chung hoặc bỏ approval bắt buộc. |
| Phê duyệt/rủi ro | Ai có quyền chấp thuận hành động và hậu quả này? | Approver, Data Owner, Business/Risk Owner | Chỉ có hiệu lực trong phạm vi được ủy quyền. |
| Thực thi | Ai được thao tác lên đúng hệ thống/đích? | Operator, on-call có quyền | Không tự thay phạm vi hay kết luận dịch vụ phục hồi. |
| Công bố | Ai được đưa thông tin nào đến đối tượng nào? | Communications, Security/Legal, người phát ngôn được ủy quyền | Chỉ dùng dữ kiện xác minh và nội dung được phép chia sẻ. |

**Một người có thể giữ nhiều vai**, nhưng mỗi hành động vẫn cần được đánh giá theo đúng loại quyền. Khi tổ chức yêu cầu phê duyệt độc lập hoặc kiểm tra hai người, kiêm nhiệm không làm mất yêu cầu đó.

## 3. Ranh giới cụ thể giữa IC và Technical Lead

### 3.1. IC quyết định “cái gì cần đạt trước”

IC thường chịu trách nhiệm về:

1. **Mục tiêu ứng cứu:** giảm lỗi người dùng, cô lập ảnh hưởng, bảo vệ tính toàn vẹn dữ liệu hoặc khôi phục luồng nghiệp vụ quan trọng.
2. **Thứ tự ưu tiên:** phương án nào cần được đánh giá trước, nhóm nào phải tạm dừng thay đổi để giảm nhiễu, nguồn lực nào cần tập trung.
3. **Người và nhịp làm việc:** TL của từng nhóm, owner từng nhánh, checkpoint, đường chuyển cấp và đầu mối truyền thông.
4. **Quyết định điều phối sau kết quả:** tiếp tục điều tra, đổi hướng, tăng viện, chuyển sang monitoring hoặc đóng incident khi tiêu chí được xác minh.
5. **Đánh giá tác động xuyên nhóm:** khi nhiều phương án ảnh hưởng đến các dịch vụ hoặc stakeholder khác nhau, IC giữ sự nhất quán và yêu cầu các bên có quyền phê duyệt tham gia.

Ví dụ: “Dừng mở rộng phạm vi rollout mới cho đến khi TL xác định mức ảnh hưởng; ưu tiên xác minh khả năng khôi phục checkout, sau đó mới tối ưu độ trễ dịch vụ tìm kiếm.” Mọi yêu cầu dừng triển khai hoặc thay đổi nhịp vận hành phải nằm trong quyền điều phối được tổ chức trao.

### 3.2. TL quyết định hoặc khuyến nghị “làm bằng cách nào”

TL thường phụ trách:

1. Thu thập telemetry, xác minh triệu chứng, tách **quan sát** khỏi **giả thuyết**.
2. Chia các hướng điều tra cho chuyên gia, xác định sự phụ thuộc giữa các biện pháp.
3. Đánh giá lựa chọn: rollback, cô lập lưu lượng, tắt feature flag, failover, giảm tải, restart, sửa cấu hình hoặc giữ nguyên trong khi thu thập bằng chứng.
4. Xác nhận điều kiện kỹ thuật: phiên bản tương thích dữ liệu, khả năng khôi phục, blast radius, guardrail và bước dừng.
5. Chỉ định kết quả mong đợi và bằng chứng kiểm tra: error rate, p95 latency, queue lag, tỷ lệ giao dịch hoàn tất, lỗi dữ liệu.
6. Cập nhật IC bằng khuyến nghị rõ: **lựa chọn, độ chắc chắn, rủi ro, approval cần thiết, owner, thời gian đánh giá lại**.

Ví dụ: “Không nên rollback phiên bản hiện tại vì schema đã thay đổi không tương thích. Tôi khuyến nghị tắt tính năng mới cho 10% lưu lượng đang thử nghiệm, theo dõi giao dịch thành công và mở rộng phạm vi nếu đạt ngưỡng.” Đây là nội dung chuyên môn TL cần cung cấp; nếu việc tắt tính năng ảnh hưởng doanh thu hoặc cần phê duyệt change, phải có đúng người chấp thuận.

### 3.3. Điều phối không đồng nghĩa “ra lệnh làm bất kỳ cách nào”

So sánh:

| Yêu cầu của IC | Nhận xét | Cách diễn đạt tốt hơn |
| --- | --- | --- |
| “Khôi phục luồng thanh toán an toàn trước khi điều tra sâu root cause.” | Mục tiêu điều phối rõ ràng. | Giữ mục tiêu, giao TL đề xuất phương án và bằng chứng. |
| “Cứ xóa queue vì tôi là IC.” | Vượt sang quyết định kỹ thuật và rủi ro dữ liệu. | “TL/Queue Owner đánh giá backlog, idempotency và phương án xử lý; báo rủi ro và người duyệt cần thiết.” |
| “Tôi quyết định mọi nhóm dùng chung một dashboard, cập nhật trước 14:30.” | Thuộc hoạt động điều phối thông tin. | Nêu owner chuẩn bị dữ liệu và timestamp/múi giờ cụ thể. |
| “DBA phải failover ngay, không cần kiểm tra replication lag.” | Có thể gây mất dữ liệu/split-brain, vượt quyền chuyên môn. | “DBA xác minh điều kiện failover và đề xuất phương án khôi phục trong hạn; báo ngay nếu rủi ro vượt giới hạn.” |
| “Đã hết cảnh báo nên đóng incident.” | Thiếu điều kiện khôi phục nghiệp vụ. | “TL, Service Owner và đại diện nghiệp vụ xác nhận tiêu chí recovery; tôi sẽ xét chuyển resolved theo chính sách.” |

Không cần tranh luận cách gọi quyền giữa cuộc gọi khẩn cấp nếu mọi người đã hiểu trách nhiệm. Tuy nhiên khi yêu cầu **có thể gây tác động lớn**, việc nêu đúng ranh giới là một bước an toàn quan trọng.

## 4. Ma trận thẩm quyền và trách nhiệm mẫu

Ma trận dưới đây để **diễn tập cách phân định quyết định**, không thay thế RACI hoặc policy của một tổ chức cụ thể. Ký hiệu: **ĐP** = chủ trì điều phối; **CM** = chủ trì đánh giá chuyên môn; **TH** = thực thi; **PD** = phê duyệt nếu được ủy quyền; **XN** = cung cấp/xác nhận dữ liệu; **TT** = biên tập/công bố theo quyền.

| Hoạt động/Quyết định | IC | TL / SME | Operator | Approver / Risk Owner | Comms / Support |
| --- | --- | --- | --- | --- | --- |
| Tuyên bố incident, cập nhật SEV theo policy | ĐP | XN tác động | XN dữ kiện | XN khi quy trình yêu cầu | Nhận trạng thái, phản hồi tác động |
| Chốt mục tiêu và thứ tự ưu tiên ứng cứu | ĐP | CM về tính khả thi | XN năng lực thao tác | TV về rủi ro khi cần | XN ảnh hưởng người dùng |
| Xác minh nguyên nhân giả định và lựa chọn kỹ thuật | Điều phối checkpoint | CM | XN trạng thái hệ thống | TV nếu có rủi ro vượt giới hạn | XN tín hiệu khách hàng |
| Phê duyệt rollback, failover hoặc thay đổi nhạy cảm | Phối hợp người duyệt | CM và kiểm tra an toàn | Chuẩn bị thao tác | PD theo chính sách | Cập nhật tác động nếu cần |
| Thực thi thay đổi đúng phạm vi đã cho phép | Theo dõi kế hoạch | Giám sát chuyên môn | TH | PD khi quy trình yêu cầu | Nhận thông tin kết quả |
| Đánh giá dừng thao tác khi guardrail vi phạm | ĐP đáp ứng và chuyển cấp | CM xác nhận rủi ro | TH bước dừng/hoàn tác được phép | PD nếu cần quyết định rủi ro mới | Cập nhật tác động |
| Kiểm chứng phục hồi kỹ thuật và nghiệp vụ | Tổng hợp | CM, XN metric | XN trạng thái thay đổi | XN rủi ro tồn dư | XN phản ánh/ticket |
| Chuyển resolved theo tiêu chí hiện hành | ĐP | XN kỹ thuật | XN trạng thái cuối | XN rủi ro theo quyền | TT thông báo kết quả |
| Công bố thông tin đối ngoại | Đồng bộ trạng thái | XN nội dung kỹ thuật | XN kết quả thực | PD nếu nội dung cần duyệt | TT theo chính sách |

Trong thực tế có thể tồn tại nhiều chuyên gia có quyền ở những mảng khác nhau: TL ứng dụng **không tự thay** DBA quyết định an toàn dữ liệu; Network Lead không tự thay Security Lead quyết định xử lý nghi xâm nhập. Nếu phạm vi phân quyền giao nhau, **IC điều phối tìm đúng người có quyền**, yêu cầu đánh giá liên ngành và chuyển cấp khi cần.

### Phân biệt “owner của kết quả” với “người có quyền duyệt”

Ví dụ, nhiệm vụ “đưa checkout trở lại hoạt động ổn định” có TL làm owner chuyên môn và IC chịu trách nhiệm điều phối tổng thể. Nhưng việc “rollback production” có thể cần Change Approver phê duyệt và Operator có quyền thao tác. Tất cả có thể cùng liên quan tới một hành động mà **không ai được tự xem quyền của mình thay thế quyền còn lại**.

## 5. Quy trình chuyển một mục tiêu điều phối thành hành động an toàn

Một quy trình thực dụng gồm **bảy bước**, áp dụng lặp lại trong ứng cứu:

1. **Nêu mục tiêu:** IC nói rõ tác động người dùng cần giảm, giới hạn rủi ro và mốc cần có phương án.
2. **Xác minh bằng chứng:** TL cùng các chuyên gia ghi triệu chứng, phạm vi, nguồn dữ liệu, độ chắc chắn và những điều chưa biết.
3. **Đề xuất lựa chọn:** TL mô tả phương án ưu tiên và phương án dự phòng, thời gian thực hiện, blast radius, điều kiện tiên quyết.
4. **Kiểm tra thẩm quyền:** IC/TL xác định approver, quyền thực thi, chính sách emergency change, rủi ro dữ liệu và bảo mật.
5. **Đọc lại kế hoạch:** Operator xác nhận đúng đối tượng, phiên bản, phạm vi, guardrail, điều kiện dừng và nguồn giám sát; TL xác nhận lại.
6. **Thực hiện và quan sát:** Operator thao tác có ghi vết; TL và người phụ trách nghiệp vụ đánh giá kết quả thực tế.
7. **Quyết định vòng tiếp:** IC dựa trên chứng cứ để tiếp tục, chuyển phương án, tăng viện, giảm SEV hoặc chuyển monitoring/resolved; Comms cập nhật theo quy trình.

~~~mermaid
flowchart TD
    A["IC nêu tác động ưu tiên và mốc checkpoint"] --> B["TL/SME xác minh dữ kiện, so sánh phương án"]
    B --> C{"Đủ cơ sở kỹ thuật và điều kiện an toàn?"}
    C -- "Chưa" --> D["Bổ sung kiểm chứng, đổi phương án hoặc escalations"]
    D --> B
    C -- "Đủ" --> E{"Quyền/phê duyệt bắt buộc đã hợp lệ?"}
    E -- "Chưa" --> F["Tìm approver, ghi blocker và chọn biện pháp trong quyền"]
    F --> E
    E -- "Rồi" --> G["Operator readback đúng đích, giới hạn và fallback"]
    G --> H["Thực hiện thay đổi có ghi vết"]
    H --> I{"Kết quả và guardrail đạt?"}
    I -- "Không" --> J["Dừng mở rộng, báo TL/IC, hoàn tác theo kế hoạch được phép"]
    J --> B
    I -- "Có" --> K["TL + nghiệp vụ xác minh khôi phục"]
    K --> L["IC cập nhật ưu tiên, trạng thái và truyền thông"]
~~~

Không phải mọi hoạt động đều cần chờ phê duyệt thủ công mới. Một số biện pháp đã được **ủy quyền trước** trong runbook cho người trực; khi đó kiểm tra điều kiện áp dụng và ghi vết vẫn cần thiết. Với thay đổi có thể mất dữ liệu, rủi ro bảo mật hoặc vượt quyền, cần người có thẩm quyền thực sự.

## 6. Ra quyết định dưới bất định: IC hỏi gì, chuyên gia trả lời gì?

Khi còn thiếu dữ liệu, IC không nên đòi “root cause chắc chắn” trước mọi biện pháp giảm thiểu. Nhưng cũng không nên dùng sự cấp bách để bỏ qua đánh giá nguy cơ của hành động khó hoàn tác.

### Bộ câu hỏi cho IC

- Tác động hiện tại **đã xác minh** là gì? Đối tượng, vùng, luồng nghiệp vụ và xu hướng?
- Mục tiêu nhỏ nhất giúp giảm đau cho người dùng mà **không làm rủi ro dữ liệu lớn hơn** là gì?
- Có bao nhiêu phương án khả thi? Cái nào an toàn, có thể hoàn tác và cho tín hiệu kiểm chứng nhanh nhất?
- Ai có chuyên môn để đánh giá? Ai có quyền chấp thuận? Ai sẽ thực thi?
- Ta sẽ biết quyết định đúng/sai bằng chỉ số nào, tại checkpoint nào?
- Nếu không thể giải quyết blocker trước mốc, đường chuyển cấp hoặc phương án dự phòng là gì?

### Bộ câu hỏi cho TL/chuyên gia

- Quan sát nào hỗ trợ và quan sát nào **bác bỏ** giả thuyết hiện tại?
- Nếu dùng biện pháp này, **blast radius** bao nhiêu? Có ảnh hưởng tính nhất quán hay dữ liệu giao dịch không?
- Điều kiện tiên quyết nào chưa đủ: migration, replication lag, quyền truy cập, trạng thái lưu lượng, runbook?
- Thao tác có idempotent không? Có thể làm lại hoặc rollback an toàn không?
- Khi nào phải dừng? Tín hiệu bất thường và cách phản hồi là gì?
- Có phương án giảm tác động **ít rủi ro hơn** dù không giải quyết dứt điểm nguyên nhân không?
- Cần chuyên gia khác hoặc sự chấp thuận của vai trò nào?

### Bảng so sánh lựa chọn tại checkpoint

| Lựa chọn giả định | Tác động kỳ vọng | Rủi ro quan trọng | Quyền cần xác minh | Cách kiểm chứng |
| --- | --- | --- | --- | --- |
| Tắt feature flag cho tính năng mới | Cô lập một luồng lỗi nhanh nếu flag có thiết kế an toàn. | Giao dịch đang dở, trạng thái lưu giữa hai nhánh. | Chủ dịch vụ/feature owner; người vận hành được quyền; approval nếu cần. | Tỷ lệ giao dịch mới thành công, sai lệch dữ liệu, error rate. |
| Rollback ứng dụng | Khôi phục phiên bản ổn định trước đó. | Schema, định dạng message, trạng thái cache, migration không tương thích. | TL/DBA đánh giá; change approver và operator trong quyền. | Release thực chạy, latency, 5xx, hành trình người dùng. |
| Chuyển vùng lưu lượng | Tránh thành phần đang lỗi. | Vùng dự phòng không đủ tải, phiên bản/dữ liệu lệch, session hoặc DNS cache. | Network/Platform Lead, Service Owner, approver liên quan. | Traffic split, tỷ lệ lỗi vùng mới, saturation, transaction success. |
| Failover dữ liệu | Phục hồi khi primary không dùng được. | RPO, replication lag, nguy cơ split-brain hoặc mất ghi nhận mới nhất. | DBA/Data Owner và người chấp nhận rủi ro theo policy. | Tính nhất quán read/write, replication, nghiệp vụ, hậu kiểm dữ liệu. |
| Tạm ngừng nhận giao dịch | Bảo vệ dữ liệu khỏi ghi trùng hoặc sai trạng thái. | Khách không thể thực hiện giao dịch mới, rủi ro doanh thu và cam kết. | Business/Risk Owner, TL/Service Owner, change approver nếu cần. | Không phát sinh bản ghi sai; trạng thái người dùng rõ ràng. |

Bảng không khẳng định một phương án luôn là “an toàn nhất”; quyết định phụ thuộc kiến trúc, thời điểm, mức độ ảnh hưởng và quyền đã được xác lập.

## 7. Khi IC và chuyên gia không đồng ý

Bất đồng có thể là dấu hiệu tốt: nó cho thấy một người đã nhìn thấy **đánh đổi hoặc rủi ro** mà người khác chưa thấy. Mục tiêu không phải thắng tranh luận mà là đưa ra quyết định đủ rõ với mức bất định và thẩm quyền phù hợp.

### 7.1. Quy trình giải quyết trong cuộc gọi

1. **Phát biểu điểm khác nhau theo sự thật.** “IC ưu tiên rollback để giảm thời gian ảnh hưởng; TL cho rằng rollback có nguy cơ không tương thích schema.”
2. **Yêu cầu căn cứ và hậu quả.** TL/DBA nêu dữ liệu, mức chắc chắn, hậu quả xấu nhất hợp lý và cách kiểm chứng.
3. **Tạo lựa chọn và giới hạn.** Có thể tạm cô lập lưu lượng hoặc tắt chức năng thay vì rollback toàn bộ; nêu điều kiện dừng và khả năng hoàn tác.
4. **Xác định quyết định thuộc quyền nào.** IC chốt mục tiêu và thứ tự ưu tiên; chuyên gia chịu trách nhiệm đánh giá phương án; người có quyền duyệt chấp nhận rủi ro vượt giới hạn.
5. **Đặt mốc kiểm chứng hoặc chuyển cấp.** Không tranh luận vô hạn; nếu thiếu dữ kiện, giao một phép kiểm tra có giới hạn thời gian.
6. **Ghi nhận kết quả và người chịu trách nhiệm.** Scribe ghi cả bất đồng, bằng chứng và quyết định cuối trong timeline/decision log.

Ví dụ hội thoại:

~~~text
IC: Cần giảm lỗi checkout trước 15:00 nếu có phương án an toàn.
TL: Rollback bản r42 về r41 có nguy cơ vì schema vừa đổi. Tôi chưa thể xác nhận tương thích.
IC: Rủi ro cụ thể là gì và cần ai xác nhận?
TL: Có thể đọc sai dữ liệu giao dịch mới. Cần DBA đối chiếu migration; mất 5 phút để kiểm tra.
IC: Giao DBA kiểm tra và báo ở checkpoint 14:45. Trong lúc đó,
    TL đánh giá tắt feature flag để cô lập luồng mới.
Operator: Tôi chưa thao tác rollback khi chưa đủ preflight và approval.
Scribe: Đã ghi blocker schema, owner DBA, hai phương án và giờ đánh giá lại.
~~~

Trong ví dụ này, IC vẫn thực hiện quyền chỉ huy: **thay đổi thứ tự công việc và huy động đúng chuyên gia**, đồng thời tôn trọng kết luận chuyên môn về an toàn kỹ thuật.

### 7.2. Không ai phải thực thi thao tác rõ ràng không an toàn

Khi phát hiện sai production target, thay đổi vượt phạm vi cho phép, nguy cơ mất dữ liệu chưa được đánh giá hoặc điều kiện dừng đã bị vi phạm, người thực thi cần **dừng hoặc không mở rộng thao tác, giữ trạng thái an toàn theo runbook và báo ngay**. Đây là trách nhiệm bảo vệ hệ thống trong phạm vi quy trình, không phải hành vi “chống lệnh” cần xử phạt.

Tuy nhiên việc dừng một thay đổi đang tiến hành cũng có thể có rủi ro, đặc biệt với migration/failover không thể đảo ngược. Operator phải tuân theo điều kiện dừng an toàn của thao tác, báo TL/IC và triệu tập chuyên gia thay vì tự hủy một nửa quy trình có tính nguyên tử.

### 7.3. Chuyển cấp khi bất đồng không thể giải quyết

Nếu rủi ro vượt thẩm quyền hoặc các chuyên gia có kết luận đối lập, IC cần tìm **người chịu trách nhiệm phán định chuyên môn hoặc chấp nhận rủi ro tương ứng**. Ví dụ:

- Bất đồng về replication lag: mời DBA/Data Owner.
- Bất đồng về cô lập kết nối hay thu giữ bằng chứng khi nghi xâm nhập: mời Security Incident Lead.
- Bất đồng về dừng checkout gây ảnh hưởng kinh doanh: mời Business/Risk Owner có quyền.
- Bất đồng về trách nhiệm giữa nhiều dịch vụ: mời các Service Owner và technical leads, IC giữ điều phối.

Trong thời gian chờ, đội chọn các hành động **đã được phép và có mức rủi ro phù hợp**; không suy rằng im lặng của approver nghĩa là đồng ý.

## 8. Thẩm quyền khi thay đổi production và emergency change

Sự cố có thể cần thay đổi nhanh: rollback, thay đổi routing, cập nhật feature flag, tăng replica, failover, chỉnh quyền hoặc cô lập thành phần. Các thao tác này phải đáp ứng **quy trình quản lý thay đổi khẩn cấp** đã thiết kế.

### 8.1. Bốn câu hỏi kiểm tra quyền

| Câu hỏi | Người thường xác nhận | Điều cần ghi |
| --- | --- | --- |
| Thay đổi **có hợp lệ về chuyên môn** không? | TL, Service Owner, DBA/Security SME tùy hệ thống. | Căn cứ, điều kiện tiên quyết, rủi ro, giới hạn. |
| Thay đổi **có được phê duyệt** không? | Change Approver/Risk Owner theo policy. | Ai duyệt, lúc nào, phạm vi/điều kiện phê duyệt, ticket. |
| Người thao tác **có quyền thực thi** không? | Operator/on-call và kiểm soát truy cập. | Môi trường, account, cluster, namespace, quyền truy cập và audit. |
| **Ai chịu trách nhiệm điều phối** với các nhóm khác? | IC. | Mục tiêu, owner, checkpoint, cảnh báo thay đổi xung đột và truyền thông. |

Nếu một trong bốn câu hỏi chưa có lời đáp phù hợp, nhóm cần đánh giá blocker và chuyển cấp. Những hành động an toàn, được ủy quyền trước có thể được thực hiện theo runbook mà không phải chờ phê duyệt lại ngoài yêu cầu của policy.

### 8.2. Quyền truy cập khẩn cấp không phải “quyền trắng”

Cơ chế truy cập khẩn cấp (*break-glass*) nếu tổ chức có cấp thường đòi hỏi xác thực, giới hạn thời gian/phạm vi, lý do, ghi vết và đánh giá sau đó. IC **không tự cấp quyền** bằng lời nói. Không chia sẻ token/mật khẩu giữa người trực, không tắt audit log, không tự đưa secret vào tài liệu incident và không dùng một tài khoản quyền cao để bỏ qua kiểm soát.

### 8.3. Chấp nhận rủi ro dữ liệu và nghiệp vụ

Các quyết định “mất tối đa bao nhiêu dữ liệu”, “có cho phép tạo giao dịch trong lúc đối soát chưa hoàn tất” hay “có tạm dừng thanh toán” cần **Data Owner, Business/Risk Owner hoặc vai trò được ủy quyền** khi vượt giới hạn thông thường. TL cung cấp phương án và rủi ro kỹ thuật; IC điều phối lựa chọn và đường phê duyệt; không ai nên âm thầm đẩy hậu quả cho người dùng.

## 9. Tình huống 1: rollback nhanh nhưng có nguy cơ không tương thích dữ liệu

*Tình huống giả định nhằm luyện phân quyền; thời gian, chỉ số, SEV và quyền phê duyệt không phải chuẩn chung.*

### 9.1. Bối cảnh

Lúc **14:05 ICT**, sau khi triển khai phiên bản r42, tỷ lệ HTTP 5xx của checkout tăng từ **0,3% lên 28%** tại vùng A. Một phần khách hàng báo không hoàn tất giao dịch. IC tuyên bố **SEV-2 tạm thời** theo ngưỡng nội bộ và yêu cầu tập trung khôi phục checkout. TL nghi release mới có tương quan với triệu chứng và đề xuất rollback. DBA báo có migration khiến dữ liệu vừa ghi có thể không tương thích với bản r41.

### 9.2. Ranh giới quyết định qua timeline

| Mốc (ICT) | Quyết định/đóng góp | Thuộc loại quyền nào? |
| --- | --- | --- |
| **14:08** | IC đặt mục tiêu giảm lỗi thanh toán, mở incident, phân vai TL, DBA, Operator, Comms. | **Điều phối**. |
| **14:12** | TL nhận thấy lỗi chỉ xuất hiện ở một phiên bản/vùng, đưa giả thuyết release và lựa chọn rollback. | **Đánh giá chuyên môn**, chưa khẳng định root cause. |
| **14:14** | DBA phát hiện migration không tương thích ngược; khuyến nghị dừng kế hoạch rollback cho đến khi chứng minh an toàn. | **Kết luận/đánh giá chuyên môn dữ liệu**. |
| **14:15** | IC yêu cầu TL đánh giá feature flag và routing, DBA kiểm tra khả năng cô lập luồng ghi; đặt checkpoint 14:20. | **Điều phối ưu tiên và nhịp xử lý**. |
| **14:20** | TL xác minh feature flag có thể tắt chức năng mới mà không làm mất giao dịch đang dở, đề xuất thao tác giới hạn vùng A. | **Khuyến nghị kỹ thuật có guardrail**. |
| **14:22** | Người có thẩm quyền change duyệt phạm vi; Business Owner xác nhận ảnh hưởng chức năng tạm thời nằm trong quyền được ủy quyền. | **Phê duyệt change và đánh đổi nghiệp vụ**. |
| **14:24** | Operator có quyền thực hiện tắt flag theo runbook sau khi readback target và điều kiện dừng. | **Thực thi**, có ghi vết. |
| **14:30** | TL kiểm tra 5xx còn 0,8%, latency giảm; Payments Owner còn đối soát giao dịch cũ. | **Kiểm chứng kỹ thuật và nghiệp vụ**. |
| **14:45** | IC chuyển sang monitoring khi tiêu chí tạm thời đạt, tiếp tục theo dõi giao dịch tồn. | **Điều phối trạng thái** dựa trên dữ kiện. |

IC không “mất quyền” khi TL bác phương án rollback. IC vẫn chịu trách nhiệm mục tiêu, tiến độ và điều phối lựa chọn khác. TL và DBA không “tự chỉ huy” khi nêu rủi ro; họ đang làm đúng nhiệm vụ bảo vệ chất lượng quyết định kỹ thuật. Operator không “chậm chạp” khi chưa có approval; đó là điều kiện phải thỏa trước thao tác.

### 9.3. Nếu Comms cần thông báo trước khi có nguyên nhân

Thông điệp phù hợp:

> “Một số giao dịch thanh toán đang không hoàn tất. Đội kỹ thuật đã xác định phạm vi ảnh hưởng ban đầu và đang triển khai biện pháp giảm thiểu có kiểm soát. Chúng tôi chưa xác nhận nguyên nhân hoặc thời gian khôi phục. Bản cập nhật tiếp theo vào 14:40 ICT.”

Không viết “lỗi do r42” chỉ vì rollback được bàn luận; cũng không hứa “đã sửa xong” khi mới giảm 5xx mà chưa xác minh giao dịch.

### 9.4. Bài học của tình huống

- IC **chốt mục tiêu và quyết định ai đánh giá lựa chọn nào**.
- TL/DBA **chứng minh khả năng và rủi ro** của thay đổi.
- Approver **cho phép** hành động trong giới hạn đã định.
- Operator **thực thi đúng kế hoạch** và dừng khi guardrail không đạt.
- TL/Business **kiểm chứng kết quả**, IC quyết định bước điều phối tiếp theo.

## 10. Tình huống 2: failover cơ sở dữ liệu và đánh đổi mất dữ liệu

*Tình huống giả định, không phải hướng dẫn thao tác failover thực tế.*

Primary database ở vùng A không đáp ứng request. Replica vùng B còn sống nhưng replication lag khoảng **90 giây**. TL hạ tầng đề xuất failover để giảm downtime; DBA cảnh báo có thể thiếu những bản ghi gần nhất nếu vùng B được đẩy thành primary. IC đang chịu áp lực vì trang đặt hàng không hoạt động.

### Có ba quyết định khác nhau

1. **Mục tiêu điều phối của IC:** ưu tiên bảo toàn tính đúng đắn dữ liệu và giảm thời gian người dùng không thể đặt hàng; tìm phương án chặn việc ghi sai trong khi đánh giá failover.
2. **Đánh giá chuyên môn của DBA/Data Owner:** khả năng đồng bộ, RPO/RTO thực tế, nguyên nhân primary chưa phục hồi, nguy cơ split-brain, cách bảo vệ/đối soát các giao dịch gần nhất và các phương án như read-only.
3. **Quyết định chấp nhận rủi ro:** ai trong tổ chức được phép chấp nhận dữ liệu có thể thiếu, ảnh hưởng tài chính hoặc quy trình bồi hoàn nếu failover? Nếu vượt giới hạn, phải chuyển cấp.

Một chỉ thị sai: “IC bảo failover ngay, cứ mất vài phút dữ liệu cũng được.” Chức danh IC không tự bao gồm quyền chấp nhận mất dữ liệu.

Một phương án điều phối đúng:

~~~text
IC: Mục tiêu là tránh ghi dữ liệu sai và khôi phục khả năng phục vụ an toàn.
    DBA hãy báo lag, RPO, điều kiện failover và phương án ít rủi ro trong 5 phút.
DBA: Replica B trễ 90 giây. Chưa đủ cơ sở để bảo đảm không mất bản ghi gần nhất.
TL: Có thể tạm chuyển luồng đặt hàng sang chế độ bảo trì được chuẩn bị sẵn.
Business Owner: Tôi sẽ báo tác động nghiệp vụ và tìm approver của đánh đổi dữ liệu.
IC: Đồng ý ưu tiên đánh giá chế độ bảo trì trong quyền đã cấp.
    Chưa thực hiện failover cho đến khi quyền và điều kiện kỹ thuật rõ.
Scribe: Ghi rủi ro dữ liệu, approver, phương án tạm thời và checkpoint.
~~~

Nếu đã có **runbook failover tự động được phê duyệt trước**, nhóm áp dụng theo điều kiện và kiểm soát thực tế của runbook. Nếu tình huống vượt các điều kiện đó, không tự suy rộng quyền được cấp.

### Câu hỏi phân tích

- Replica chậm **90 giây** có nghĩa chính xác là gì đối với giao dịch đang chờ và các bản ghi đã xác nhận với khách hàng?
- Có cách **cô lập lưu lượng hoặc đặt ở chế độ chỉ đọc** mà không tạo trạng thái sai trong thời gian chờ không?
- Nếu failover diễn ra, bằng chứng nào xác nhận **không có primary thứ hai** và dữ liệu được khôi phục đến mức nào?
- Ai chịu trách nhiệm đối soát và thông báo những giao dịch có nguy cơ bị ảnh hưởng?

Không có câu trả lời chung từ một bài học; chuyên gia và người được quyền phải xác định theo hệ thống thực tế.

## 11. Tình huống 3: nghi vấn sự cố bảo mật đồng thời với outage

Giả sử hệ thống gặp lỗi xác thực, đồng thời Security phát hiện dấu hiệu tài khoản đặc quyền bị sử dụng bất thường. TL ứng dụng muốn khởi động lại cụm để phục hồi nhanh; Security Lead lo thao tác sẽ làm mất bằng chứng cần điều tra.

IC cần:

1. **Kích hoạt quy trình ứng cứu bảo mật** và xác nhận ai giữ vai trò điều phối Security Incident, tránh hai đầu mối phát chỉ thị xung đột.
2. **Nêu rõ mục tiêu chung:** bảo vệ người dùng và dữ liệu, cô lập nguy cơ, phục hồi có kiểm soát.
3. **Yêu cầu TL và Security Lead đánh giá phương án**: có thể thu thập bằng chứng/cô lập trước khi restart không; thao tác nào có thể làm tình hình xấu đi?
4. **Xác định quyền phê duyệt** đối với thao tác phá hủy bằng chứng, thay đổi xác thực, thu hồi quyền hoặc thông báo dữ liệu cá nhân.
5. **Điều phối Comms** chỉ công bố thông tin được Security/Privacy/Legal xác minh và duyệt, không suy đoán “không có rò rỉ”.

IC không tự thay vai trò Security Lead và cũng không được để yêu cầu điều tra vô thời hạn ngăn mọi biện pháp an toàn; khi có đánh đổi, tìm đúng người có quyền và ghi nhận quyết định cùng giới hạn.

## 12. Phối hợp nhiều nhóm chuyên môn mà vẫn có một nhịp chỉ huy

Trong sự cố phức tạp, có thể đồng thời xuất hiện TL ứng dụng, DBA Lead, Network Lead, Security Lead, Payments Owner và bên cung cấp dịch vụ ngoài. IC cần **một owner chuyên môn cho mỗi hướng điều tra** cùng một điểm tổng hợp.

~~~mermaid
flowchart TD
    IC["Incident Commander: mục tiêu, ưu tiên và escalations"]
    IC --> APP["App TL: giả thuyết ứng dụng và giảm thiểu"]
    IC --> DB["DBA/Data Lead: tính nhất quán và dữ liệu"]
    IC --> NET["Platform/Network Lead: lưu lượng, hạ tầng"]
    IC --> SEC["Security Lead: an toàn và bằng chứng bảo mật"]
    IC --> BUS["Business/Support: tác động người dùng"]
    APP --> SUM["Checkpoint chung: bằng chứng, phương án, rủi ro"]
    DB --> SUM
    NET --> SUM
    SEC --> SUM
    BUS --> SUM
    SUM --> IC
    IC --> COMMS["Communications Lead: cập nhật đã xác minh"]
    IC --> SCRIBE["Scribe: timeline, quyết định, nhiệm vụ"]
~~~

### Quy tắc để tránh thay đổi xung đột

- **Mỗi nhánh có owner rõ ràng**, mục tiêu kiểm chứng và checkpoint; IC biết nhánh nào đang điều tra hay thay đổi resource nào.
- **Một operator chính kiểm soát mỗi tài nguyên tại một thời điểm** khi có nguy cơ thay đổi chồng chéo; các thao tác đồng thời cần TL phối hợp.
- **Giả thuyết của nhóm này không tự phủ quyết dữ kiện nhóm khác**. Khi dashboard và ticket mâu thuẫn, đánh giá độ trễ, vùng, phiên bản, mẫu khách hàng và số liệu nghiệp vụ.
- **Không yêu cầu chuyên gia phải đồng thuận giả tạo.** IC ghi rõ điểm bất đồng, người cần phân xử, phép kiểm tra và mốc quyết định.
- **Kênh phát ngôn thống nhất.** Các nhóm kỹ thuật cập nhật IC/Comms; không tự đưa nhiều ETA hoặc tuyên bố root cause khác nhau ra ngoài.

## 13. Cách ghi lại quyết định để bảo toàn quyền hạn

Một **decision log** đủ tốt phải cho người đọc biết **ai quyết định điều gì, dựa trên dữ kiện nào, trong phạm vi quyền nào và kết quả được kiểm tra ra sao**.

### Mẫu decision record

~~~yaml
# Mẫu ghi chép sự cố, không phải cấu hình triển khai.
incident_id: INC-042
decision_id: DEC-09
decided_at: "2026-12-01T14:20:00+07:00"
coordination_owner: "Incident Commander"
goal: "Giảm lỗi checkout vùng A mà không gây sai lệch giao dịch"
observations:
  - "5xx checkout vùng A khoảng 28%; các vùng khác chưa thấy cùng triệu chứng"
  - "Bản phát hành mới có tương quan thời gian với lỗi"
unknowns:
  - "Nguyên nhân gốc chưa xác nhận"
  - "Rollback r42 -> r41 có thể không tương thích schema"
technical_assessment_owner: "Checkout TL và DBA"
options:
  - "Rollback sau khi chứng minh tương thích"
  - "Tắt feature flag giới hạn vùng A"
technical_recommendation: "Ưu tiên đánh giá tắt feature flag"
decision_scope: "Chọn ưu tiên đánh giá; chưa là quyền thực thi"
approval_required: "Change approver theo quy trình"
executor: "On-call có quyền đối với vùng A"
guardrails:
  - "Không tác động vùng B"
  - "Dừng mở rộng nếu giao dịch lỗi hoặc dữ liệu sai lệch tăng"
verification:
  - "Checkout 5xx/p95 trở lại ngưỡng vận hành"
  - "Giao dịch thử nghiệm thành công, không xuất hiện trạng thái sai mới"
checkpoint: "2026-12-01T14:30:00+07:00"
evidence_links:
  - "Dashboard/trace và change ticket có phân quyền"
~~~

Trong ví dụ, **coordination_owner** không thay thế **technical_assessment_owner**, **approval_required** hoặc **executor**. Nếu approver chưa xác nhận, không ghi rằng thay đổi đã được phê duyệt. Nếu kết quả chưa đủ, không ghi “khôi phục hoàn tất”.

### Checklist chất lượng của một quyết định

| Trường | Kiểm tra |
| --- | --- |
| **Mục tiêu** | Có liên quan trực tiếp đến tác động người dùng/độ tin cậy? |
| **Dữ kiện** | Có nguồn, thời gian, phạm vi và mức chắc chắn? |
| **Phương án** | Có rủi ro, blast radius, khả năng hoàn tác và lựa chọn thay thế? |
| **Thẩm quyền** | Đã tách người điều phối, chuyên gia, approver và operator? |
| **Hành động** | Có đúng target, owner, điều kiện tiên quyết và guardrail? |
| **Kiểm chứng** | Có số liệu kỹ thuật, luồng nghiệp vụ và mốc theo dõi? |
| **Truyền thông** | Có người phụ trách cập nhật stakeholder đúng thời điểm? |
| **Lưu vết** | Có link ticket, log, quyết định, phê duyệt và kết quả? |

## 14. Truyền thông về quyết định mà không nhầm quyền

Trong khủng hoảng, cách nói có thể tạo ấn tượng rằng **phương án đã được phê duyệt** trong khi nó mới là đề xuất. Trước khi phát thông điệp, Communications Lead cần xác nhận trạng thái chính xác với IC và TL:

| Trạng thái thực tế | Cách thông báo phù hợp | Cần tránh |
| --- | --- | --- |
| Chỉ đang xem xét rollback | “Đội đang đánh giá phương án rollback và các rủi ro liên quan.” | “Chúng tôi đã quyết định rollback” nếu approval chưa có. |
| Đã duyệt, chưa triển khai | “Phương án giảm thiểu đã được cho phép; đội đang chuẩn bị thực hiện.” | “Biện pháp đã có hiệu quả” khi chưa thao tác. |
| Operator hoàn thành thay đổi | “Một biện pháp khôi phục đã được triển khai; đội tiếp tục xác minh tác động.” | “Đã khôi phục hoàn toàn” chỉ dựa trên kết quả lệnh. |
| Metric tốt nhưng backlog còn tồn | “Dịch vụ cho giao dịch mới đã cải thiện; một số trường hợp trước đó vẫn đang được xử lý.” | “Mọi giao dịch đã bình thường” khi chưa đối soát. |
| IC xác nhận resolved | “Chức năng chính đã khôi phục; phần tồn đọng có kênh và người phụ trách riêng.” | Khẳng định root cause hoặc trách nhiệm cá nhân nếu chưa hậu kiểm. |

Một người làm truyền thông không cần tự chọn biện pháp kỹ thuật; họ cần **đúng thông tin, đúng trạng thái quyết định và đúng người phê duyệt nội dung**. Nếu có yếu tố bảo mật, dữ liệu cá nhân hoặc nghĩa vụ hợp đồng, phải phối hợp Security/Privacy/Legal và các đầu mối được ủy quyền.

## 15. Bàn giao vai trò mà không đánh mất quyền quyết định

Khi IC hoặc TL đổi ca, quyền hạn cần được **chuyển giao rõ và có xác nhận**, đặc biệt nếu đang có nhiều thay đổi chưa hoàn tất.

**IC bàn giao:** mục tiêu ưu tiên, tình trạng/SEV, người giữ các vai, nhánh điều tra, quyết định đang chờ, người phê duyệt cần tìm, checkpoint, lịch truyền thông và các rủi ro lớn.

**TL bàn giao:** dữ kiện và giả thuyết, lựa chọn đã đánh giá, rủi ro/giới hạn kỹ thuật, thao tác đang chạy, điều kiện dừng, phương án quay lui, metric kiểm chứng và chuyên gia phụ thuộc.

**Operator bàn giao:** môi trường/target, phiên bản hiện tại, bước đã thực hiện, trạng thái bất đồng bộ, approval/ticket, ai được phép thao tác tiếp và những lệnh không được chạy lại khi chưa xác minh tính idempotent.

**Scribe/Comms bàn giao:** quyết định đã ghi có nguồn, thông điệp đã công bố, nội dung chưa duyệt, giờ cập nhật tiếp và liên kết incident record.

Mẫu bàn giao ngắn:

~~~text
INCIDENT: [ID] | SEV / trạng thái: [...]
MỤC TIÊU ĐIỀU PHỐI HIỆN TẠI: [...]
IC cũ -> IC mới: [...] | thời điểm xác nhận nhận chỉ huy: [...]
TL cũ -> TL mới: [...] | phạm vi chuyên môn: [...]
QUAN SÁT / GIẢ THUYẾT / ĐỘ BẤT ĐỊNH: [...]
QUYẾT ĐỊNH ĐÃ CHỐT: [ID, ai quyết định, phạm vi, lý do]
QUYẾT ĐỊNH ĐANG CHỜ: [approver, blocker, hạn]
CHANGE ĐANG CHẠY: [target, operator, tình trạng, điều kiện dừng]
TIÊU CHÍ KIỂM CHỨNG: [...]
CHECKPOINT TIẾP: [giờ và múi giờ]
TRUYỀN THÔNG TIẾP: [giờ, người soạn/duyệt/phát]
RỦI RO CÒN LẠI / CHỦ SỞ HỮU: [...]
XÁC NHẬN: "Tôi đã nhận vai và các mốc từ [thời điểm]".
~~~

Nếu chỉ thay IC, **thẩm quyền chuyên môn và người phê duyệt không tự đổi**. Nếu thay TL, IC phải biết ai nhận trách nhiệm tổng hợp kỹ thuật nhưng không cần tự chọn giải pháp thay TL. Nếu vai trò hiện tại đang thực hiện thao tác nhạy cảm, xác nhận handoff thao tác độc lập với handoff chỉ huy.

## 16. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| IC cho rằng “chịu trách nhiệm cuối” nghĩa là được tự chọn và chạy mọi lệnh. | Vượt quyền kỹ thuật, change và truy cập. | IC đặt mục tiêu, yêu cầu đánh giá và chuyển cấp phê duyệt; operator thao tác đúng quyền. |
| TL tự ra lệnh cho nhiều nhóm mà không cập nhật IC. | Thay đổi xung đột, ưu tiên toàn cục bị phân mảnh. | TL đề xuất với IC, công bố phạm vi, owner và mốc kiểm chứng. |
| Business Owner coi yêu cầu doanh thu là quyền bỏ qua rủi ro dữ liệu. | Giao dịch sai hoặc mất dữ liệu; nghĩa vụ vượt thẩm quyền. | Lượng hóa đánh đổi và xin đúng người có quyền chấp nhận rủi ro. |
| IC ép rollback khi TL/DBA báo schema không tương thích. | Có thể gây lỗi nghiêm trọng hơn hiện trạng. | Ghi blocker, đánh giá phương án khác và chuyên gia/phê duyệt phù hợp. |
| Người phê duyệt không có mặt nên mọi người mặc định đã được duyệt. | Phá vỡ kiểm soát và không có audit. | Theo emergency approval path, gọi approver dự phòng; không suy ra đồng ý từ im lặng. |
| Operator đọc “đã chốt rollback” thành lệnh mở rộng mọi vùng. | Phạm vi thay đổi lớn ngoài dự định. | Readback target, version, vùng, guardrail và người phê duyệt. |
| Một chuyên gia tuyên bố root cause và đội dừng kiểm chứng. | Bỏ sót giả thuyết hoặc tác động tồn dư. | Phân biệt quan sát/giả thuyết/kết luận, yêu cầu bằng chứng bác bỏ. |
| Coi exit code thành công là recovery. | Bỏ sót backlog, giao dịch lỗi hoặc nhóm khách hàng khác. | TL/Service Owner/Business xác nhận bằng metric và luồng nghiệp vụ. |
| Bất đồng bị xem là chống đối cá nhân. | Người thực thi ngại báo rủi ro, tăng xác suất lỗi. | Khuyến khích nêu rủi ro có căn cứ và dùng postmortem không đổ lỗi. |
| Không ghi ai có quyền quyết định việc khó. | Ca sau lặp tranh luận, rủi ro không rõ ai chấp nhận. | Decision log có chủ quyết định, approver, bằng chứng và hạn. |

## 17. Checklist thực hành phân định quyền

### Dành cho Incident Commander

- [ ] Tôi đã công khai ai là IC, TL, các SME, operator và Communications Lead.
- [ ] Tôi xác định **tác động và mục tiêu ưu tiên**, chưa ép nhóm vào một lệnh kỹ thuật khi thiếu đánh giá.
- [ ] Mỗi hướng điều tra hoặc giảm thiểu có owner, deadline/checkpoint và kết quả mong đợi.
- [ ] Các thay đổi có nguy cơ xung đột được phối hợp và ghi nhận.
- [ ] Tôi biết ai có quyền phê duyệt thay đổi, dữ liệu, nghiệp vụ và bảo mật nếu cần.
- [ ] Tôi yêu cầu TL nêu **rủi ro, giả định, phương án dự phòng và điều kiện dừng**.
- [ ] Tôi xử lý bất đồng bằng dữ kiện, mốc kiểm tra và escalations thay vì mệnh lệnh cảm tính.
- [ ] Tôi chỉ chuyển trạng thái theo tiêu chí đã được xác minh, gồm tác động nghiệp vụ.
- [ ] Truyền thông và timeline phản ánh **đúng trạng thái quyết định**.

### Dành cho Technical Lead và các chuyên gia

- [ ] Tôi phân biệt điều đã quan sát và giả thuyết chưa xác minh.
- [ ] Tôi hiểu mục tiêu IC đang ưu tiên và giới hạn rủi ro.
- [ ] Tôi đã so sánh phương án, tính khả thi, khả năng hoàn tác và blast radius.
- [ ] Tôi đưa ra khuyến nghị rõ, không chỉ nói “không được” mà không nêu nguyên nhân hoặc cách giải quyết.
- [ ] Tôi biết phần nào thuộc quyền chuyên môn của mình và khi nào phải mời DBA, Security, Data/Business Owner.
- [ ] Tôi không tự mở rộng thay đổi production, không tự bỏ qua approval bắt buộc.
- [ ] Tôi đã định nghĩa guardrail và bằng chứng phục hồi, gồm dữ liệu/nghiệp vụ.
- [ ] Tôi báo IC sớm khi phát hiện điều kiện làm phương án trở nên không an toàn.

### Dành cho người phê duyệt và operator

- [ ] Quyền phê duyệt của tôi áp dụng đúng loại rủi ro, phạm vi và thời điểm.
- [ ] Phê duyệt được ghi rõ kèm điều kiện, không chỉ là câu “OK” mơ hồ.
- [ ] Operator có quyền và đã kiểm tra đúng môi trường, target, version, phạm vi.
- [ ] Mọi thay đổi có preflight, readback, điều kiện dừng và phương án phản hồi khi kết quả bất thường.
- [ ] Khi thao tác không an toàn hoặc ngoài quyền, operator dừng theo runbook và báo đúng người.
- [ ] Kết quả, thời gian, link change, metric và rủi ro tồn dư đã được ghi lại.

## 18. Bài tập tình huống và gợi ý đáp án

### Bài tập A — Ai có quyền ra lệnh?

Checkout đang lỗi 20% request. IC yêu cầu “xóa toàn bộ message trong hàng đợi để giảm backlog”. TL phản đối vì không biết message có chứa giao dịch đã thu tiền nhưng chưa ghi đơn hàng. Ai đang giữ loại quyền nào và bước đúng là gì?

*Gợi ý:* IC có quyền đặt mục tiêu giảm ảnh hưởng và điều phối chuyên gia, không tự quyết định xóa dữ liệu. TL/Queue Owner/Payments Owner đánh giá an toàn, tính idempotent và khả năng đối soát. Nếu có nguy cơ mất dữ liệu, người có thẩm quyền phải phê duyệt; operator không tự xóa. IC đặt checkpoint và ưu tiên phương án không phá hủy dữ liệu trong lúc chờ.

### Bài tập B — Phương án đã được duyệt có chắc phải chạy?

Change Approver đã cho phép rollback vùng A. Khi chuẩn bị, operator phát hiện đang đăng nhập nhầm cluster ở vùng B; sau đó thấy trạng thái migration thay đổi so với preflight. Operator nên làm gì?

*Gợi ý:* Dừng trước khi tác động sai target, xác minh lại môi trường; báo TL/IC về sự thay đổi điều kiện. Approval cũ không cho phép thao tác ở vùng B và có thể không còn đáp ứng điều kiện ban đầu. Chỉ tiếp tục khi kế hoạch/preflight/quyền/approval phù hợp được xác nhận.

### Bài tập C — Hai chuyên gia bất đồng

Network Lead đề xuất chuyển 100% lưu lượng sang vùng B vì vùng A lỗi. Database Lead cảnh báo replica B trễ khoảng 2 phút. IC cần ra quyết định thế nào trong 5 phút tới?

*Gợi ý:* IC yêu cầu đánh giá ảnh hưởng của replication lag đến giao dịch, làm rõ loại lưu lượng có thể chuyển an toàn, tìm Data Owner/Risk Owner nếu có nguy cơ mất dữ liệu và giao nhiệm vụ có mốc. Trường hợp có chế độ chỉ đọc hoặc phân đoạn lưu lượng được cho phép, đánh giá nó làm phương án tạm thời. Không tự ra lệnh failover toàn bộ chỉ vì áp lực thời gian.

### Bài tập D — Khôi phục kỹ thuật nhưng nghiệp vụ chưa ổn

TL báo HTTP 5xx đã dưới ngưỡng, nhưng CS còn phản ánh đơn không được tạo và queue lag tăng. IC được quyền đóng incident ngay không?

*Gợi ý:* Quyền điều phối trạng thái thuộc IC theo policy, nhưng phải dựa trên **tiêu chí recovery đã thống nhất**. Cần TL/Service Owner/Business xác minh giao dịch mới, backlog, các nhóm ảnh hưởng và rủi ro tồn dư; nếu chưa đủ thì tiếp tục giám sát/ứng cứu hoặc chuyển công việc có owner theo tiêu chí chính thức. Không coi một metric duy nhất là đủ.

### Bài tập E — Truyền thông về quyết định chưa hoàn tất

Comms nhận tin nhắn “TL đang chuẩn bị failover; IC muốn làm sớm”. Bạn hãy viết thông báo 3 câu cho stakeholder mà không làm người đọc hiểu rằng failover đã được phê duyệt hoặc hoàn tất.

*Gợi ý:* “Chúng tôi đang điều tra tình trạng suy giảm của [dịch vụ]. Đội chuyên trách đang đánh giá các phương án khôi phục và điều kiện an toàn; hiện chưa có thời gian phục hồi đáng tin cậy. Chúng tôi sẽ cập nhật tiếp lúc [giờ + múi giờ].”

### Bài tập F — Diễn tập phân quyền

Hãy sử dụng một sự cố giả lập có ba nhánh: lỗi API, nghẽn database và giao dịch treo. Chia các vai IC, TL ứng dụng, DBA, Operator, Change Approver, Business Owner, Communications Lead, Scribe. Yêu cầu từng vai viết **một câu quyết định thuộc quyền mình** và **một câu nêu việc cần hỏi/người có quyền khác**. Sau diễn tập, kiểm tra:

- Có hành động nào thiếu owner, approver hoặc điều kiện dừng không?
- Có chỗ nào IC quyết định thay chuyên gia, hoặc chuyên gia đổi ưu tiên toàn cục mà IC không biết không?
- Có hành động nào nhận approval sai phạm vi hoặc kết luận recovery khi chưa kiểm chứng không?
- Decision log có đủ dữ kiện, lựa chọn, chủ quyết định, thời gian và kết quả không?

## Ghi nhớ

**Quyền điều phối** trả lời “phải đạt mục tiêu nào, ưu tiên việc gì, ai phối hợp và khi nào đánh giá lại?”. **Quyền quyết định chuyên môn** trả lời “phương án nào đúng và an toàn trong điều kiện hiện tại?”. **Quyền phê duyệt rủi ro**, **quyền thực thi** và **quyền công bố** tiếp tục là các lớp trách nhiệm riêng. Một Incident Command hoạt động hiệu quả khi những quyền này **được phân định rõ nhưng phối hợp chặt chẽ**, để ứng cứu nhanh mà vẫn bảo vệ dữ liệu, người dùng và khả năng học từ sự cố qua postmortem không đổ lỗi.
