# Quản lý hàng đợi hành động và tránh nhiều người sửa cùng một chỗ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết lập **hàng đợi hành động (action queue)** dùng chung cho một sự cố, phân biệt việc đang được đề xuất, chờ điều kiện, đang thực thi, đang xác minh và đã kết thúc.
2. Sắp xếp công việc theo **mức giảm ảnh hưởng, độ an toàn, phụ thuộc và khả năng thực thi**, thay vì để ai nhận được cảnh báo trước thì tự sửa trước.
3. Phát hiện **xung đột thao tác** khi nhiều người định thay đổi cùng tài nguyên hoặc những tài nguyên có quan hệ phụ thuộc, kể cả các thay đổi qua công cụ và kênh khác nhau.
4. Áp dụng cơ chế **một người điều phối thay đổi, một đầu mối thực thi được xác nhận, điều kiện vào/ra và kiểm soát đồng thời** phù hợp với runbook và hạ tầng.
5. Khôi phục điều phối an toàn khi chủ việc mất kết nối, khóa/lease hết hạn, hành động chạy dở, tự động hóa retry hoặc phải ưu tiên một can thiệp khẩn cấp.
6. Viết bản ghi hàng đợi, thông báo giữ quyền thay đổi, quyết định GO/NO-GO, nhật ký kết quả và tình huống bàn giao mà Incident Commander (IC) có thể kiểm chứng.

Bài thuộc chương **Điều phối ứng phó** trong **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực quản lý sự cố dịch vụ bao gồm phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Ở giai đoạn điều phối, hàng đợi hành động giúp các nhóm cùng tiến lên mà vẫn giữ **một trình tự thay đổi production có thể giải thích và truy vết**.

> **Nguyên tắc trung tâm:** Nhiều người có thể **quan sát và phân tích song song**, nhưng các thay đổi có khả năng xung đột trên cùng tài nguyên cần **một thứ tự thực thi đã thống nhất và một người chịu trách nhiệm thao tác tại mỗi thời điểm**. Hàng đợi là công cụ điều phối; cơ chế khóa/kỹ thuật kiểm soát đồng thời mới ngăn được va chạm khi có nhiều hệ thống cùng ghi.

## 1. Vấn đề: hành động đúng riêng lẻ có thể thành sai khi chạy cùng nhau

Giả sử Payments API đang lỗi sau một lần triển khai. Trong cùng ba phút:

- Kỹ sư A bắt đầu rollback release.
- Kỹ sư B tăng replica và thay cấu hình connection pool để xử lý saturation.
- Kỹ sư C chạy lại pipeline triển khai phiên bản mới vì nghĩ bản cũ có lỗi.
- Một automation tự retry thay đổi routing bị timeout.

Nếu từng thao tác hợp lý khi xét riêng, trạng thái cuối vẫn có thể trở nên khó đoán: pipeline ghi đè rollback; scaling kích hoạt rollout mới; retry lặp lại can thiệp; dữ liệu trước/sau không còn phản ánh tác động riêng của hành động nào. Người trực có thể tưởng “lỗi không giảm” vì rollback thất bại, trong khi nguyên nhân là một thay đổi khác diễn ra cùng lúc.

**Race condition trong ứng phó** xảy ra khi kết quả phụ thuộc vào thứ tự các thao tác đồng thời mà nhóm không kiểm soát. Dạng phổ biến:

| Kiểu xung đột | Ví dụ | Hậu quả có thể xảy ra |
| --- | --- | --- |
| **Ghi đè cùng cấu hình** | Hai người cùng sửa traffic weight của một route | Giá trị sau cùng không còn là phương án được IC phê duyệt. |
| **Thao tác đối nghịch** | Một người rollback, người khác roll forward cùng deployment | Trạng thái thay đổi liên tục, khó xác minh. |
| **Đụng tài nguyên phụ thuộc** | Restart DB lúc nhóm khác đang failover traffic | Lỗi lan rộng hoặc làm vô hiệu phép đo. |
| **Retry không an toàn** | Lệnh timeout khiến operator chạy lại khi lần đầu đã hoàn tất phía server | Có thể tạo side effect lặp lại, nhất là với nghiệp vụ không idempotent. |
| **Phép thử làm nhiễu kết quả** | Load test trong lúc Ops đo hiệu quả giảm tải | Khó phân biệt xu hướng tự nhiên với tác động can thiệp. |
| **Chủ cũ tiếp tục ghi** | Owner mất mạng, người mới tiếp quản rồi owner cũ kết nối lại và chạy thao tác cũ | Hai kế hoạch xung đột dù đã có bàn giao trên chat. |

Cách giải quyết có hai lớp: **điều phối tổ chức** (hàng đợi, owner, quyền quyết định, kênh chính, nhật ký) và **bảo vệ kỹ thuật** (kiểm tra phiên bản, cơ chế khóa/lease hoặc nền tảng quản lý thay đổi, idempotency, giới hạn quyền, phép đo). Cần phối hợp cả hai: một lời nhắn “đừng sửa” không thể tự bảo đảm hệ thống ngăn ghi, còn khóa kỹ thuật không giúp IC hiểu vì sao một thay đổi được ưu tiên.

## 2. Hàng đợi hành động là gì?

**Action queue** là danh sách được quản lý chung các hành động ứng phó đã được đề xuất hoặc chấp thuận, cùng trạng thái, ưu tiên, chủ sở hữu, điều kiện tiên quyết, vùng ảnh hưởng và mốc báo cáo. Nó là công cụ để IC và Operations Lead (Ops) trả lời:

- Việc nào **cần làm tiếp để giảm ảnh hưởng hoặc rủi ro**?
- Việc nào đã có owner thực sự ACK nhận?
- Việc nào có thể thực hiện **song song an toàn**, việc nào phải **chờ**?
- Có thao tác nào đang thay đổi production hoặc giữ quyền thao tác trên tài nguyên đó?
- Ai đang chờ quyết định/phê duyệt hoặc bằng chứng từ một việc khác?
- Khi nào có kết quả mới để cập nhật SITREP và truyền thông?

Hàng đợi có thể nằm trong incident-management tool, task board, ticket có liên kết hoặc một bảng ghim ngắn trong kênh chính. Chọn **một nơi là nguồn trạng thái chuẩn**, dùng chung incident ID, tránh nhiều bảng có thứ tự và owner mâu thuẫn.

### 2.1. Những thứ không nên đưa chung một loại vào hàng đợi

| Loại công việc | Thường có thể song song? | Cần quản lý ra sao? |
| --- | --- | --- |
| Quan sát metrics, đọc trace/log an toàn | Có, nếu không làm quá tải hệ thống và tuân quyền dữ liệu | Ghi owner, câu hỏi và mốc báo; tránh điều tra trùng. |
| Phép thử có thể tác động production | Tùy rủi ro, mức tải và phạm vi | Đánh giá xung đột và approval trước khi chạy. |
| Thay đổi cấu hình, rollout, rollback, failover | Có thể xung đột trực tiếp hoặc gián tiếp | Đưa vào **hàng đợi thay đổi có điều phối**, ghi tài nguyên và điều kiện GO/NO-GO. |
| Replay, backfill, sửa giao dịch, thay đổi schema | Thường rủi ro cao và có side effect lâu dài | Cần quyền duyệt, đối soát, guardrail và cơ chế chống lặp phù hợp. |
| Soạn tin nhắn, tổng hợp CS, cập nhật trạng thái | Thường song song với việc kỹ thuật | Owner/phê duyệt thông tin rõ, không phát suy đoán. |
| Kiểm chứng sau hành động | Có thể song song theo nguồn đo, nhưng phụ thuộc thao tác đã hoàn tất | Ghi cửa sổ đo, tiêu chí và người xác minh. |

Không phải mọi task đều cần **khóa độc quyền**. Điều tra chỉ đọc có thể làm song song với một thao tác thay đổi, nếu phép điều tra không làm tăng tải hoặc dùng trạng thái không nhất quán. Quy tắc “chỉ một người làm tất cả” khiến phản ứng chậm; mục tiêu là **chặn các phần thực sự xung đột** và tận dụng tính song song ở phần độc lập.

## 3. Mỗi hành động cần một bản ghi có thể ra quyết định

Mẫu action record tối thiểu:

| Trường | Vai trò | Ví dụ |
| --- | --- | --- |
| `incident_id` | Mã incident thống nhất | `INC-20260416-0042` |
| `action_id` | Mã riêng của hành động, giữ ổn định khi đổi owner/trạng thái | `MIT-07` |
| `objective` | Kết quả mong muốn cho dịch vụ/người dùng | Giảm checkout 5xx mà không gây ghi trùng |
| `action` | Bước can thiệp hoặc câu hỏi cần kiểm tra | Chuyển 10% traffic từ pool A sang pool B |
| `target_resources` | Tài nguyên tác động và phụ thuộc liên quan | `gateway/payments-route`, `pool-b` |
| `scope` | Khu vực, cluster, version, môi trường | APAC production |
| `risk_class` / `guardrails` | Blast radius, dữ liệu, giới hạn và điều kiện dừng | Không vượt capacity, không replay giao dịch |
| `owner` / `acknowledged_at` | Một đầu mối thực thi đã nhận | `@ops-a`, ACK 09:22 ICT |
| `decision` / `approved_by` | Quyết định và người có quyền theo runbook | D-04, người duyệt vận hành |
| `dependencies` | Điều kiện tiên quyết/việc chờ | Kiểm tra capacity đích và rủi ro dữ liệu |
| `state` | Đang đề xuất, chờ, chạy, xác minh hay đã xong | `READY` |
| `report_by` | Mốc báo tình trạng, kể cả khi chưa hoàn tất | 09:30 ICT |
| `verify` | Nguồn đo, tiêu chí thành công và cửa sổ quan sát | 5xx, synthetic checkout, DB pool, transaction integrity |
| `rollback_plan` | Điều kiện và cách dừng/đảo ngược an toàn | Ngừng chuyển, trả route về giá trị trước |
| `execution_record` | Link lệnh/change/job và kết quả | URL change log, timeline |

Tùy công cụ, nhiều trường có thể được liên kết thay vì chép lại. Nhưng riêng **target_resources** thường bị bỏ quên, khiến không phát hiện hai thay đổi cùng một chỗ.

### 3.1. Phạm vi tài nguyên phải thực tế

“Cùng một chỗ” không chỉ là **cùng một file**. Có thể là:

- Cùng Kubernetes Deployment, StatefulSet, ConfigMap, Secret hoặc cấu hình ingress.
- Cùng cờ tính năng, nhóm routing, autoscaling policy hoặc bộ cân bằng tải.
- Cùng bảng/cột dữ liệu, migration, transaction stream hoặc hàng đợi công việc.
- Cùng một dịch vụ phụ thuộc có capacity hữu hạn; thay đổi ở service A có thể gây quá tải service B.
- Cùng pipeline GitOps/IaC có controller liên tục đối chiếu trạng thái khai báo.

Ngược lại, hai thay đổi ở những tài nguyên khác nhau **vẫn có thể xung đột** nếu cùng tiêu thụ một giới hạn (capacity, quota, lock database) hoặc làm nhiễu phép đo. Vì vậy cần xem **tài nguyên trực tiếp và phụ thuộc/bán kính ảnh hưởng**, không chỉ so chuỗi tên resource.

## 4. Trạng thái và quy tắc đưa việc vào thực thi

Một vòng đời đủ rõ cho hàng đợi thay đổi:

| Trạng thái | Ý nghĩa | Điều kiện chuyển bước |
| --- | --- | --- |
| `PROPOSED` | Có đề xuất, chưa được ưu tiên hoặc đánh giá đủ | IC/Ops xác định mục tiêu và cần thiết. |
| `NEEDS_INFO` | Thiếu dữ kiện, phạm vi, owner hoặc đánh giá rủi ro | Bổ sung kết quả điều tra/phương án. |
| `PENDING_ACK` | Đã gọi owner nhưng chưa nhận việc | Có ACK hoặc phân lại người. |
| `BLOCKED` | Chờ phụ thuộc, approval hoặc tài nguyên đang bận | Điều kiện chờ được giải quyết, ghi quyết định. |
| `READY` | Có owner ACK, approval và đủ điều kiện vào; chưa chiếm tài nguyên | Kiểm tra xung đột lần cuối, cho phép bắt đầu. |
| `EXECUTING` | Đang thao tác theo kế hoạch đã duyệt | Theo dõi trạng thái job, điều kiện dừng và owner. |
| `VERIFYING` | Đã dừng thao tác, đang kiểm tra kết quả/tác dụng phụ | Có bằng chứng đủ để kết luận hoặc quay lại xử lý. |
| `DONE` | Kết quả của **action** đạt tiêu chí, đã lưu chứng cứ | Cập nhật SITREP, đóng/tiếp tục các việc phụ thuộc. |
| `CANCELLED` / `SUPERSEDED` | Bỏ hoặc thay phương án | Ghi lý do, chủ việc xác nhận dừng, xử lý thao tác đang chạy. |

Các trạng thái là **mẫu tham khảo**, không bắt buộc khớp tên trạng thái của incident-management tool. Một số công cụ có thêm `AWAITING_APPROVAL`, `PAUSED`, `ROLLING_BACK` hoặc `FAILED`; cần định nghĩa rõ chúng trong runbook.

**READY không phải EXECUTING.** Một mục trên đầu hàng đợi không được coi là tự động có quyền can thiệp nếu còn thay đổi chưa kết thúc hoặc thiếu điều kiện an toàn. Và **DONE của một action không tự động đồng nghĩa incident RECOVERED**.

### 4.1. Mẫu bảng hành động ở kênh chính

| Ưu tiên | Action | Tài nguyên | Owner | Điều kiện trước khi chạy | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| P0 | `MIT-07` cô lập route lỗi | `gateway/payments-route` | @ops-a, ACK | D-04 đã duyệt, capacity pool B đủ | EXECUTING |
| P0 | `INV-05` kiểm tra idempotency | Dữ liệu giao dịch, chỉ đọc | @db-b, ACK | Quyền truy vấn thích hợp | IN_PROGRESS |
| P1 | `MIT-08` rollback bản Gateway | `gateway/deployment`, route có liên quan | @release-c, ACK | Chờ MIT-07 hoàn tất và đo tác động | BLOCKED |
| P1 | `VER-03` kiểm tra checkout end-to-end | Synthetic + transactions | @ops-d, ACK | Chờ MIT-07 thao tác xong | BLOCKED |
| P1 | `COM-02` cập nhật CS | SITREP đã xác minh | @comms-e, ACK | Duyệt nội dung đúng quy trình | IN_PROGRESS |

Những việc có thể song song vẫn có owner và điểm báo riêng. **MIT-08 chờ MIT-07** vì cùng thay đổi đường đi của người dùng hoặc làm khó diễn giải tác động; bảng chỉ ra lý do thay vì xếp một hàng theo giờ tạo task.

## 5. Ưu tiên hàng đợi dựa trên tác động và rủi ro

Không nên xử lý hàng đợi theo thứ tự **FIFO đơn thuần**. Một nhiệm vụ đọc log được tạo trước không nhất thiết quan trọng bằng việc ngăn ghi trùng giao dịch vừa phát hiện.

Một cách đánh giá gọn:

| Yếu tố | Câu hỏi của IC/Ops |
| --- | --- |
| **Giảm ảnh hưởng người dùng** | Việc này dự kiến giải quyết chức năng quan trọng hoặc ngăn suy giảm lan rộng đến đâu? |
| **An toàn và tính toàn vẹn** | Có cần ưu tiên bảo toàn dữ liệu, bí mật, tài chính hoặc an toàn vật lý? |
| **Độ chắc chắn** | Phương án có bằng chứng, runbook đã kiểm chứng và phép đo khả thi không? |
| **Khả năng đảo ngược** | Khi tác động xấu, có thể dừng/đổi hướng an toàn không? |
| **Phụ thuộc** | Đây có phải việc mở khóa cho các công việc khác? Có cần chờ phê duyệt hoặc tài nguyên? |
| **Chi phí cơ hội** | Cần bao nhiêu chuyên gia/khoảng thời gian; có cản những việc có lợi ích cao hơn? |
| **Blast radius** | Nếu sai, bao nhiêu dịch vụ, người dùng hoặc giao dịch bị ảnh hưởng? |

Tổ chức có thể dùng hạng P0/P1/P2 **cho task trong cùng incident**, nhưng không nhầm với severity SEV-1/SEV-2 của incident. Đừng biến công thức điểm số tự đặt thành luật bất biến: **IC phải giải thích quyết định dựa trên bằng chứng và ràng buộc thực tế**.

### 5.1. Ví dụ sắp xếp khi có rủi ro giao dịch

Giả sử Ops có ba đề xuất:

- **A — Replay 100.000 callback tồn đọng:** có thể giảm backlog nhưng chưa xác minh idempotency.
- **B — Tạm dừng rollout vào cluster lỗi:** giảm nguy cơ lan rộng, có runbook và khả năng đảo ngược.
- **C — Đối soát 100 giao dịch timeout mẫu:** giúp đánh giá rủi ro của A, chỉ cần quyền đọc.

Thứ tự hợp lý có thể là **B và C song song**, trong khi **A BLOCKED** cho tới khi dữ liệu, quyền và guardrail đủ. Không nên tự động ưu tiên A vì backlog lớn nhất. Khi C phát hiện khả năng ghi trùng, IC phải cập nhật mức rủi ro và đánh giá lại việc replay.

### 5.2. Việc bị chặn vẫn cần owner và điểm báo

Một task BLOCKED cần ghi rõ:

- Blocker nào: quyền, capacity, owner, approval, dữ liệu hay xung đột với task khác.
- Ai có thể tháo blocker và khi nào sẽ báo lại.
- Phần việc nào làm được an toàn trong lúc chờ.
- Điều kiện nào khiến task trở thành READY hoặc phải hủy.

Không “để đó” cho tới khi IC hỏi. Owner vẫn báo đúng mốc `report_by`, kể cả chỉ có thông tin: “chưa chạy vì MIT-07 đang chiếm quyền thay đổi Gateway; đang chuẩn bị kế hoạch rollback”.

## 6. Ngăn cùng lúc nhiều người sửa chung tài nguyên

Cần nhận ra hai mức kiểm soát:

**Mức điều phối con người.** IC/Ops xác định một **change coordinator** (người quản lý thứ tự thay đổi) và một **executor** (người thao tác). Nhóm công bố nơi/ai đang giữ quyền thao tác, nhiệm vụ nào đang chờ và điểm kết thúc. Mọi người tự tuân thủ kế hoạch.

**Mức bảo vệ kỹ thuật.** Nền tảng áp dụng quyền, lock/lease, kiểm tra phiên bản, admission hoặc triển khai qua một controller; các thao tác stale hoặc đồng thời có khả năng bị từ chối. Đây mới là lớp chống xung đột đáng tin khi chat, con người hoặc kết nối gặp sự cố.

### 6.1. Chuỗi kiểm soát cho một thay đổi có nguy cơ xung đột

```mermaid
flowchart TD
    A["Task READY, owner đã ACK, quyền và guardrail đủ"] --> B["Xác định tài nguyên trực tiếp/phụ thuộc"]
    B --> C{"Có thao tác đang chạy hoặc phạm vi xung đột?"}
    C -- "Có" --> D["BLOCKED: xếp thứ tự hoặc đổi phạm vi"]
    D --> C
    C -- "Không" --> E["Kiểm tra quyền, phiên bản và xin quyền thay đổi"]
    E --> F{"Được hệ thống/cơ chế quản lý change chấp thuận?"}
    F -- "Không" --> G["Dừng; cập nhật trạng thái và báo IC"]
    F -- "Có" --> H["EXECUTING: thay đổi có chủ sở hữu và nhật ký"]
    H --> I["Đo kết quả và kiểm tra điều kiện dừng"]
    I --> J{"Đạt yêu cầu và an toàn?"}
    J -- "Không" --> K["Dừng/hoàn nguyên theo runbook; báo IC"]
    J -- "Có" --> L["VERIFYING → ghi kết quả, đóng action"]
    K --> M["Xác nhận trạng thái tài nguyên ổn định"]
    L --> M
    M --> N["Bàn giao quyền thay đổi, mở khóa task phụ thuộc"]
```

Ở mức vận hành, thông báo cần thể hiện rõ **ai được phép bắt đầu** và **đến khi nào phần việc đang chạy được coi là kết thúc**. Không dùng câu “tôi xong rồi” nếu công cụ còn đang rollout hoặc bộ điều khiển chưa hội tụ về trạng thái mong muốn.

### 6.2. Một mẫu xin quyền thao tác trên tài nguyên

```text
[CHANGE REQUEST] INC-20260416-0042 | MIT-07 | 09:22 ICT
Executor: @ops-a (đã ACK)
Change coordinator: @ops-lead
Target: production/APAC gateway/payments-route
Intent: Chuyển có kiểm soát một phần traffic khỏi pool A.
Preconditions: capacity pool B đã kiểm tra; decision D-04 được duyệt.
Conflict check: MIT-08 rollback Gateway đang BLOCKED, không ai khác sửa route.
Guardrails: Ngừng nếu pool B quá tải, checkout lỗi tăng hoặc có rủi ro dữ liệu.
Validation: So sánh 5xx/latency/synthetic theo cùng vùng và cửa sổ phù hợp.
Rollback: Quay về cấu hình route đã kiểm chứng, theo quyền đã duyệt.
Please record GO/NO-GO and control/lock ownership before execution.
```

Sau khi cho phép:

```text
[CHANGE ACTIVE] INC-20260416-0042 | MIT-07 | 09:23 ICT
Owner thực thi: @ops-a | Tài nguyên: gateway/payments-route APAC
Trạng thái: EXECUTING; các thay đổi xung đột đang BLOCKED.
Change/job link: <đường dẫn nội bộ>
Đánh giá đầu tiên: 09:28 ICT hoặc ngay khi chạm guardrail.
```

Thông báo này là **tín hiệu phối hợp**, không phải khóa kỹ thuật. Nếu công cụ đã có chức năng lock/queue/change management, phải lấy trạng thái trực tiếp từ công cụ để làm căn cứ; người viết chat không thể chỉ tuyên bố “đã khóa” mà tạo được bảo vệ thực.

## 7. Chọn cơ chế kiểm soát đồng thời phù hợp

Không có một loại khóa duy nhất phù hợp mọi hệ thống. Những cơ chế sau xử lý các kiểu xung đột khác nhau:

| Cơ chế | Dùng khi nào | Giới hạn quan trọng |
| --- | --- | --- |
| **Một owner và hàng đợi thủ công** | Nhóm nhỏ, công cụ không có khóa, thay đổi ít và dễ phối hợp | Dựa vào kỷ luật; không ngăn người hoặc automation ngoài kênh tự ghi. |
| **Serialization qua pipeline/change controller** | Mọi thay đổi một tài nguyên đi qua một đầu thực thi được quản lý | Cần bảo đảm không có đường thay đổi khác bỏ qua pipeline. |
| **Optimistic concurrency / kiểm tra phiên bản** | API hỗ trợ `ETag/If-Match`, revision hoặc `resourceVersion` | Khi phiên bản thay đổi, thao tác phải bị từ chối và đọc lại; không retry ghi đè mù. |
| **Mutex/lock có phạm vi** | Cần một writer cho tài nguyên hoặc tập tài nguyên có xung đột | Lock phải có cơ chế cấp phát nguyên tử, giám sát chủ sở hữu và xử lý mất kết nối. |
| **Lease có thời hạn** | Owner giữ quyền có thể gặp sự cố, cần tránh giữ khóa vĩnh viễn | Hết hạn không đảm bảo process cũ đã dừng; cần ngăn writer cũ tiếp tục ghi. |
| **Fencing token** | Hệ thống phân tán cần chặn owner cũ sau khi lease được cấp lại | Mọi lệnh ghi tại tài nguyên đích phải kiểm tra token tăng đơn điệu; chỉ phát token mà không kiểm tra là vô nghĩa. |
| **Idempotency key** | Retry có khả năng tạo cùng side effect nhiều lần | Giảm thao tác trùng cùng yêu cầu; không giải quyết mọi xung đột giữa hai ý định khác nhau. |
| **Giới hạn concurrency/rate limit** | Failover, replay, scale hoặc tải lên phụ thuộc có capacity hữu hạn | Không thay thế kiểm soát thứ tự cho những thay đổi yêu cầu độc quyền. |

Ví dụ **optimistic concurrency**: hai người cùng đọc routing revision `42`. A cập nhật thành revision `43`. Nếu B gửi thay đổi với điều kiện “chỉ ghi khi revision còn 42”, nền tảng nên trả lỗi xung đột; B phải đọc revision 43 và đánh giá lại phương án. Không tự bỏ điều kiện phiên bản để ghi cho “thành công”.

Ví dụ **lease + fencing**: A giữ lease thứ 101 rồi mất kết nối; lease hết hạn, B được lease 102. Nếu A vẫn có thể gửi lệnh sau khi kết nối trở lại, một dịch vụ đích **không kiểm tra fencing token** có thể chấp nhận ghi cũ. Bởi vậy lease chỉ hữu ích khi kiến trúc bảo đảm writer hết quyền không thể cập nhật trạng thái được bảo vệ; cơ chế cụ thể phụ thuộc nền tảng.

**Không tự tạo “khóa” bằng một dòng trong file chia sẻ hoặc một biến shell** nếu có nhiều máy, controller và automation cùng thay đổi. Cơ chế khóa phải được cung cấp bởi thành phần có tính nguyên tử và độ tin cậy phù hợp, hoặc mọi thay đổi phải được đưa qua một đường thực thi có khả năng tuần tự hóa.

### 7.1. GitOps và controller tự khôi phục trạng thái

Trong môi trường GitOps/IaC, việc thay đổi trực tiếp resource có thể bị controller đưa về trạng thái khai báo. Hai luồng “sửa manifest” và “patch trực tiếp cluster” có thể đạp lên nhau dù chỉ có một người chạm từng nơi.

Trước khi thao tác, Ops cần xác định:

1. **Nguồn cấu hình có thẩm quyền** là Git, control plane, operator hay công cụ khác?
2. Có controller nào đang reconcile hoặc automation nào tự retry?
3. Emergency override có quy trình và thời hạn được phép không?
4. Khi khôi phục xong, thay đổi tạm được đồng bộ trở lại nguồn khai báo thế nào?
5. Làm thế nào phát hiện thay đổi ở ngoài kênh điều phối?

Nếu tạm dừng reconciliation được runbook cho phép, ghi ai quyết định, phạm vi, điểm khôi phục và người chịu trách nhiệm bật lại. Không tùy tiện tắt mọi controller khi chưa đánh giá tác động và quyền hạn.

## 8. Tránh công việc chồng chéo bằng phụ thuộc và vùng xung đột

Một hành động trong hàng đợi có thể cần chờ tác vụ khác để tránh xung đột về tài nguyên hoặc kết quả đo. Biểu diễn quan hệ trong **đồ thị phụ thuộc** thay vì chỉ xếp thời gian.

```mermaid
flowchart LR
    INV["INV-05: Kiểm tra rủi ro giao dịch"] --> REPLAY["MIT-10: Xem xét replay"]
    CAP["CAP-01: Xác nhận capacity pool B"] --> ROUTE["MIT-07: Chuyển traffic"]
    ROUTE --> VERIFY["VER-03: Đo tác động và backlog"]
    VERIFY --> ROLLBACK{"Cần rollback Gateway?"}
    ROLLBACK --> MIT08["MIT-08: Rollback theo quyết định"]
```

Ở ví dụ này:

- **CAP-01** là điều kiện tiên quyết trước khi chuyển traffic.
- **MIT-07** và **MIT-08** không cùng thao tác lên đường đi checkout khi chưa có quyết định về thứ tự.
- **INV-05** chặn **MIT-10** vì replay có nguy cơ trùng giao dịch.
- **COMMS** có thể soạn thông điệp song song, nhưng trạng thái “đang cải thiện/đã khôi phục” phụ thuộc bằng chứng xác minh.

Phụ thuộc có thể là:

- **Hard dependency:** chưa được phép thực thi cho tới khi có approval, quyền hoặc điều kiện an toàn.
- **Soft dependency:** có thể chuẩn bị trước, nhưng kết quả tốt hơn khi có thêm dữ liệu.
- **Resource conflict:** cùng tài nguyên hoặc phụ thuộc; chỉ một thay đổi được thực thi trong cửa sổ rủi ro.
- **Observation dependency:** cần một khoảng đo ổn định sau hành động trước khi đánh giá hành động tiếp.

Ghi riêng **thời gian chạy lệnh** và **thời gian chờ hệ thống hội tụ/đo**. Một thay đổi có thể hoàn tất ở control plane trong vài giây nhưng traffic, backlog và dữ liệu cần quan sát lâu hơn. Tùy chính sách, không nên mở một thay đổi xung đột trong cửa sổ chưa đủ để xác minh kết quả.

## 9. Quy tắc cập nhật và bàn giao quyền thay đổi

Một người được giao task có thể vẫn chưa có quyền thực thi. Với action có xung đột, cần phân biệt **task owner**, **change coordinator**, **executor** và **người phê duyệt**:

| Vai trò | Chịu trách nhiệm |
| --- | --- |
| **Task owner** | Bảo đảm có đầu ra, theo dõi mốc báo, blocker và báo lại IC. |
| **Change coordinator** | Nhìn toàn bộ thay đổi trên các tài nguyên liên quan, sắp thứ tự, chống đụng nhau và mở đường khi an toàn. |
| **Executor** | Thực hiện thao tác đúng phạm vi/quyền được duyệt, ghi trạng thái job và kết quả. |
| **Approver** | Phê duyệt hoặc từ chối theo quyền hạn có sẵn của tổ chức, đặc biệt với hành động rủi ro cao. |
| **Verifier** | Kiểm chứng trạng thái/ảnh hưởng thực tế bằng nguồn đo phù hợp; có thể tách người với executor. |
| **Incident Commander** | Chốt ưu tiên chung, xử lý xung đột giữa luồng và quyết định điều phối/escalation. |

Ở sự cố nhỏ, một người có thể kiêm các vai trò theo chính sách; cần **công bố đang kiêm**, không tự bỏ bước phê duyệt được yêu cầu.

### 9.1. Hợp đồng bàn giao

Trước khi executor mới nhận quyền, phải rõ:

- Tài nguyên nào đang được thay đổi, trạng thái thực của job/transaction ra sao.
- Có thao tác bất đồng bộ nào còn chạy không; làm thế nào xác minh đã dừng hoặc hoàn tất.
- Giá trị cấu hình trước/sau, revision và nguồn cấu hình hiện hành.
- Những điều kiện dừng, đường lui, quyền và phê duyệt còn hiệu lực không.
- Ai nhận quyền kế tiếp, họ đã ACK và có công cụ/quyền phù hợp chưa.
- Timeline có mốc kết thúc quyền người cũ và mốc bắt đầu quyền người mới.

```text
[CHANGE HANDOFF PROPOSED] INC-20260416-0042 | MIT-07
Tài nguyên: gateway/payments-route APAC
Executor cũ: @ops-a | Đề xuất người mới: @ops-b
Trạng thái job: Đã hoàn tất phần cấu hình; đang VERIFYING.
Revision hiện tại: 43 (đã xác minh trong control plane).
Giới hạn: Không thay route tiếp trước khi đọc số liệu synthetic/backlog.
Bằng chứng: <change link>, <dashboard>, <timeline>
Báo lại tiếp: 10:12 ICT.
@ops-b vui lòng ACK sau khi kiểm tra job, quyền và trạng thái thực.

[ACK CHANGE HANDOFF] @ops-b nhận theo dõi MIT-07 từ 10:00 ICT,
đã xác minh revision 43, không có job cũ đang chạy theo nguồn theo dõi.

[CHANGE OWNER UPDATE] Chuyển @ops-a → @ops-b hiệu lực 10:00 ICT.
```

Nếu chưa có ACK, **không coi là bàn giao thành công**. Nếu chủ cũ không thể tiếp tục, IC/Ops dùng cơ chế dự phòng và xác nhận trạng thái hệ thống trước khi cấp quyền cho người mới.

## 10. Khi công cụ hoặc con người gặp sự cố trong lúc thao tác

### 10.1. Operator mất kết nối sau khi gửi lệnh

Một timeout ở terminal **không chứng minh lệnh đã thất bại**. Quy trình:

1. Giữ task ở trạng thái chưa xác định kết quả, không chạy lại theo phản xạ.
2. Kiểm tra trạng thái phía server qua job ID, audit log, revision hoặc phép đo thực tế.
3. Xác định lệnh idempotent hay có side effect lặp; kiểm tra cơ chế idempotency nếu có.
4. Khi cần người mới, chỉ bàn giao sau khi đã biết thao tác cũ còn chạy hay đã dừng.
5. Ghi sự không chắc chắn và quyết định tiếp theo vào timeline; báo IC nếu ảnh hưởng tăng.

Với tác vụ thay đổi dữ liệu hoặc giao dịch, **không retry chỉ vì giao diện báo timeout**. Cần kiểm tra backend đã xử lý yêu cầu chưa và tuân thủ runbook dữ liệu.

### 10.2. Lock hoặc lease bị “kẹt”

Đừng tự xóa khóa khi chưa biết có writer nào còn hoạt động. Xác định owner và trạng thái job từ nguồn có thẩm quyền; đánh giá liệu hệ thống hỗ trợ **fencing** hoặc hủy an toàn. Nếu cơ chế khóa có nguy cơ lỗi, dừng những thao tác xung đột và escalation cho người có thẩm quyền vận hành. Ghi bằng chứng giải phóng quyền và đường phục hồi.

Một cờ `locked=true` đã cũ trong chat là dấu hiệu để kiểm tra, không đủ làm kết luận rằng writer cũ đã dừng.

### 10.3. Tự động hóa retry trong lúc con người can thiệp

Nếu automation/controller có thể tiếp tục gửi thay đổi, queue thủ công chưa kiểm soát được toàn bộ writer. Ops cần tìm nguồn can thiệp tự động, trạng thái job, lịch retry và quy trình tạm dừng/đồng bộ được phê duyệt. Ưu tiên **một nguồn thay đổi chuẩn**, có audit trail. Khi gỡ tạm dừng, xác nhận không replay hàng loạt các thao tác cũ.

### 10.4. Khẩn cấp phải chen vào hàng đợi

Một rủi ro mới như có khả năng mất dữ liệu có thể khiến IC nâng một task bảo vệ an toàn lên ưu tiên cao nhất. Tuy nhiên, “ưu tiên cao” không tự động cho phép vượt qua thay đổi đang chạy. Cần:

- Kiểm tra có thể **dừng an toàn** thao tác hiện hành không.
- Ghi quyết định ưu tiên mới, người có quyền, điều kiện dừng và trạng thái của task bị ngắt.
- Đóng hoặc tạm giữ tài nguyên đúng cách trước khi cấp cho executor mới.
- Sau hành động khẩn, đánh giá lại tác động và các task cũ; không tự khởi động tiếp mọi task đã bị hoãn.

### 10.5. Hai người cùng nhận quyền vì thông tin không đồng bộ

Nếu phát hiện hai executor cùng nghĩ họ có quyền, **dừng mở thêm thay đổi xung đột**. Chuyển sang người điều phối thống nhất, kiểm tra nguồn trạng thái thực tại hạ tầng và xác định thao tác nào đang chạy. Không ép người sau ghi đè để “trả đúng” phiên bản nếu chưa đánh giá side effect. Scribe ghi thứ tự sự kiện, các giả định sai và quyết định khôi phục; postmortem xem quy trình/công cụ nào làm quyền thao tác trở nên mơ hồ.

## 11. Case study: hai nhóm cùng định sửa routing thanh toán

Tình huống mô phỏng: Checkout APAC lỗi 5xx tăng, một số request timeout có thể đã được xử lý ở backend. Incident `INC-20260416-0042` đã tuyên bố `SEV-2` tạm, IC/Operations Lead đang điều phối. Các con số, thời gian và tài nguyên chỉ để thực hành.

### 11.1. Điều gì có thể sai nếu không có hàng đợi?

Trong cùng lúc:

- **Team Gateway** muốn giảm traffic vào pool A, vì pool A saturation.
- **Team Payments** muốn rollback Payments API, vì tỷ lệ timeout tăng sau deploy.
- **Pipeline tự động** có một thay đổi routing cũ đang chờ retry.
- **DB on-call** muốn kiểm tra tình trạng transaction trước khi Ops cân nhắc replay callback.

Nếu Gateway đổi route và pipeline retry một phiên bản cũ, route có thể quay ngược lại. Nếu rollback API trùng thời gian với route change, các chỉ số giảm không cho biết phương án nào có tác dụng. Nếu replay khi chưa xác minh idempotency, giao dịch có thể được ghi hai lần.

### 11.2. Hàng đợi sau vòng triage của IC

| ID | Hành động | Tài nguyên | Phụ thuộc, kiểm soát | Trạng thái |
| --- | --- | --- | --- | --- |
| `CAP-01` | Xác nhận capacity pool B | Chỉ đọc metrics/đích | Có owner ACK; báo 09:19 | IN_PROGRESS |
| `INV-05` | Đối soát timeout/commit và idempotency | Dữ liệu, chỉ đọc có quyền | Có owner ACK; báo ngay khi có rủi ro | IN_PROGRESS |
| `MIT-07` | Chuyển traffic từng phần | `gateway/payments-route` | Chờ CAP-01, change authority và kiểm tra controller | BLOCKED |
| `MIT-08` | Rollback Payments API | `payments/deployment` và tuyến giao dịch liên quan | Chờ đánh giá MIT-07/điều kiện version compatibility | BLOCKED |
| `MIT-10` | Replay callback backlog | Giao dịch/hàng đợi | Chờ INV-05 và phê duyệt bắt buộc | BLOCKED |
| `COM-02` | Cập nhật CS | SITREP | Phê duyệt nội dung; không nêu root cause | IN_PROGRESS |

Lợi ích ở đây không phải làm tất cả **xếp hàng tuần tự**. CAP-01, INV-05 và COM-02 có thể đi song song; các thay đổi xung đột được giữ chờ quyết định.

### 11.3. Chuỗi thao tác có kiểm soát

| Giờ ICT | Sự kiện | Tác động đến hàng đợi |
| --- | --- | --- |
| **09:16** | IC đặt mục tiêu giảm checkout thất bại và bảo vệ dữ liệu; bảng action queue mở. | Có cùng mục tiêu, ID và đầu mối điều phối. |
| **09:18** | Ops xác nhận đang có automation retry cấu hình route. | MIT-07 chưa READY; yêu cầu xử lý nguồn writer tự động theo runbook. |
| **09:19** | CAP-01 xác nhận pool B còn capacity cho một phần traffic. | MIT-07 đã giải quyết một phụ thuộc, vẫn cần quyền/phạm vi và xác nhận không có writer khác. |
| **09:21** | INV-05 phát hiện một số client timeout nhưng transaction đã commit. | MIT-10 tiếp tục BLOCKED; bổ sung guardrail không replay đại trà. |
| **09:22** | Change coordinator xác nhận một nguồn thay đổi đã được kiểm soát, MIT-07 được phê duyệt. | MIT-07 READY; MIT-08 giữ BLOCKED để tránh nhiễu/xung đột. |
| **09:23** | Executor ACK, bắt đầu chuyển traffic từng phần với job ID được ghi lại. | MIT-07 EXECUTING, có người giữ quyền thao tác và điều kiện dừng. |
| **09:27** | Chuyển traffic xong, Gateway 5xx giảm từ khoảng 16% còn 5%; synthetic chưa ổn định mọi vùng. | MIT-07 VERIFYING; chưa giải phóng các thay đổi xung đột theo chính sách. |
| **09:32** | Ops xác nhận không có job cũ đang chạy, kết quả đo đủ cho bước tiếp theo; IC cập nhật SITREP. | MIT-07 có thể kết thúc theo tiêu chí task; đánh giá lại MIT-08. |
| **09:39** | Synthetic và kiểm tra giao dịch đạt tiêu chí khôi phục của runbook; backlog được xử lý theo quyết định riêng. | IC xem xét xác nhận khôi phục; Comms cập nhật, không suy từ mỗi 5xx. |

Mốc thời gian là ví dụ. Trong hệ thống thật, không áp mặc định “5% là đủ an toàn”, “đợi 5 phút” hoặc “IC có quyền phê duyệt mọi thay đổi”; tiêu chí và thẩm quyền phải dựa trên SLO, runbook và chính sách từng tổ chức.

### 11.4. Tin nhắn điều phối minh họa

```text
[QUEUE UPDATE] INC-20260416-0042 | 09:21 ICT
CAP-01 DONE: pool B có capacity trong phạm vi đã kiểm tra.
INV-05 IN_PROGRESS: có request timeout đã commit; MIT-10 replay BLOCKED.
MIT-07 BLOCKED: chờ xác nhận automation writer và approval D-04.
MIT-08 BLOCKED: rollback sẽ đánh giá sau MIT-07 và cửa sổ đo.
COM-02 IN_PROGRESS: chuẩn bị cập nhật khách hàng theo dữ kiện đã duyệt.
Mục tiêu: Giảm checkout lỗi mà không làm mất/ghi trùng giao dịch.
IC: @ic-oncall | Change coordinator: @ops-lead
Next queue review: 09:24 ICT.

[GO] INC-20260416-0042 | MIT-07 | 09:22 ICT
Approval: <người có thẩm quyền/link D-04>
Executor: @ops-a (ACK), target gateway/payments-route APAC.
Các writer/automation xung đột đã được kiểm soát theo runbook.
Phạm vi: chuyển traffic từng phần, không replay.
Stop: pool B quá tải, synthetic xấu đi hoặc rủi ro dữ liệu tăng.
Thực thi theo job: <link> ; báo kết quả: 09:28 ICT.

[VERIFY] INC-20260416-0042 | MIT-07 | 09:28 ICT
Thao tác cấu hình hoàn tất; 5xx đang giảm nhưng synthetic chưa đủ mẫu.
Giữ bước xác minh mở, MIT-08 chưa bắt đầu.
Bằng chứng: <dashboard/link> ; báo lại 09:32 ICT.
```

SITREP và thông điệp cho khách hàng chỉ phản ánh **mức cải thiện đã quan sát**, không phỏng đoán root cause hoặc ETA từ thời điểm thao tác của queue.

## 12. Dữ liệu có cấu trúc để quản lý queue

Đây là mẫu YAML **dữ liệu vận hành minh họa**, không phải định dạng metadata của bài học và không bắt buộc mọi công cụ dùng cùng tên trường:

```yaml
incident_id: INC-20260416-0042
updated_at: "2026-04-16T09:22:00+07:00"
change_coordinator: ops-lead
actions:
  - action_id: CAP-01
    objective: "Đảm bảo pool đích chịu được traffic dự kiến"
    kind: observe
    owner: gateway-sme
    state: DONE
    evidence_url: "<dashboard-capacity>"
  - action_id: MIT-07
    objective: "Giảm lỗi checkout APAC an toàn"
    kind: production_change
    owner: ops-a
    acknowledged_at: "2026-04-16T09:22:00+07:00"
    target_resources:
      - "production/apac/gateway/payments-route"
      - "production/apac/pool-b"
    dependencies:
      - CAP-01
    conflicts_with:
      - MIT-08
    state: READY
    decision_id: D-04
    approval_url: "<approved-change>"
    guardrails:
      - "Không để pool B quá tải"
      - "Không replay giao dịch khi chưa kiểm chứng idempotency"
    rollback_plan_url: "<approved-runbook>"
    report_by: "2026-04-16T09:28:00+07:00"
    verification:
      - "Gateway 5xx theo route và cửa sổ"
      - "Synthetic checkout end-to-end"
      - "Transaction integrity và backlog"
  - action_id: MIT-08
    objective: "Đánh giá rollback nếu route change không đủ"
    kind: production_change
    owner: release-oncall
    state: BLOCKED
    blocked_by:
      - "Chờ kết quả và cửa sổ đo của MIT-07"
    conflicts_with:
      - MIT-07
```

Lưu trạng thái queue trong công cụ có lịch sử thay đổi và quyền phù hợp. Đừng để người dùng sửa một file tĩnh mà tưởng nó **đã khóa** được hạ tầng. Nếu có API cập nhật phiên bản hoặc transaction, dùng đúng điều kiện cập nhật để tránh hai người ghi đè trạng thái action record.

## 13. Checklist trước, trong và sau can thiệp

**Trước khi một action được phép chạy:**

- [ ] Có incident ID, action ID, mục tiêu ưu tiên và owner đã ACK.
- [ ] Đã xác định tài nguyên trực tiếp, controller/writer khác và phụ thuộc quan trọng.
- [ ] Đã xem queue: có ai đang thao tác lên tài nguyên này hoặc phụ thuộc có xung đột không?
- [ ] Có phương án, blast radius, quyền/approval, giới hạn an toàn và đường lui.
- [ ] Có người điều phối thay đổi và người thực thi, trạng thái quyền thao tác rõ ràng.
- [ ] Có dữ liệu baseline và cách xác minh người dùng/dữ liệu sau thay đổi.
- [ ] Có điểm báo cáo lại, điều kiện báo khẩn và nơi ghi timeline.

**Trong khi can thiệp:**

- [ ] Chỉ executor được giao thực thi đúng phạm vi; các thay đổi xung đột đang được chặn/hoãn theo cơ chế thực tế.
- [ ] Trạng thái job, revision hoặc kết quả phía server được quan sát; timeout không được coi ngay là thất bại.
- [ ] Không retry thao tác có side effect khi chưa biết kết quả trước và cơ chế chống lặp.
- [ ] Nếu chạm guardrail, chủ việc báo ngay và dừng/hoàn nguyên theo runbook.
- [ ] Scribe ghi thời gian, người quyết định, quyền phê duyệt, hành động và kết quả.

**Sau can thiệp hoặc khi bàn giao:**

- [ ] Xác nhận writer/job đã dừng hoặc hoàn tất và trạng thái cấu hình đã hội tụ.
- [ ] Đã đo trước/sau, synthetic, backlog và dữ liệu theo tiêu chí phù hợp.
- [ ] Có kết luận mức độ hiệu quả; task DONE và incident RECOVERED được xem xét riêng.
- [ ] Giải phóng quyền thao tác theo cơ chế an toàn, mở queue cho action tiếp khi đã đủ điều kiện.
- [ ] Nếu đổi owner, có tóm tắt, ACK và mốc chuyển trách nhiệm.
- [ ] Cập nhật SITREP, Comms và liên kết bằng chứng vào timeline.
- [ ] Ghi những điểm chưa rõ, cải tiến runbook/control để dùng cho postmortem không đổ lỗi.

## 14. Bài tập thực hành và tự đánh giá

### Bài tập A — Xếp hàng hành động

Một dịch vụ Auth API bị lỗi đăng nhập ở EU. Trong 3 phút, nhóm đề xuất:

- `ACT-1`: Đọc traces và so sánh lỗi theo version (chỉ đọc).
- `ACT-2`: Rollback deployment Auth API về bản trước (thay đổi production).
- `ACT-3`: Restart các pod Auth API (thay đổi production cùng deployment).
- `ACT-4`: Soạn thông báo tác động cho CS (truyền thông).
- `ACT-5`: Kiểm tra khả năng khôi phục qua synthetic login sau thay đổi (xác minh).

**Yêu cầu:** Chọn việc có thể song song, việc cần chờ và điều kiện vào hàng READY. Ghi owner, phạm vi tài nguyên và một điểm báo lại cho mỗi action.

*Gợi ý đáp án:* ACT-1 và ACT-4 có thể khởi động song song; ACT-2 và ACT-3 cần điều phối vì thay đổi cùng nhóm pod/deployment và làm nhiễu kết quả. IC/Ops chọn phương án ưu tiên theo bằng chứng, guardrail, quyền và khả năng đảo ngược; không chạy cả hai cùng lúc. ACT-5 chờ một thay đổi được hoàn tất và có cửa sổ đo phù hợp. Nếu chưa có ACK hoặc approval, giữ PENDING_ACK/BLOCKED thay vì EXECUTING.

### Bài tập B — Timeout có phải lệnh thất bại?

@ops-a gửi lệnh chuyển traffic. Sau 8 giây terminal timeout, không có phản hồi. @ops-b đề nghị chạy lại ngay để “đỡ mất thời gian”. Tool phía server có khả năng đã nhận yêu cầu.

**Yêu cầu:** Nêu bốn bước trước khi có thể phát hành lệnh mới.

*Gợi ý đáp án:* Đánh dấu kết quả chưa xác định; kiểm tra job/audit/revision phía server; kiểm tra idempotency và khả năng side effect nếu retry; bảo đảm không có writer đang chạy, rồi mới quyết định chạy lại hoặc đảo ngược theo quyền và runbook. Báo IC và ghi timeline, đặc biệt nếu cần bàn giao executor.

### Bài tập C — Hai người cùng có quyền thay đổi

Trong kênh chat, @ops-a nhắn đã “khóa Gateway”. Nhưng GitOps controller vẫn đang reconcile và @release-b đã chuẩn bị pipeline rollout cùng route. Ai có quyền thực sự? Có thể chạy MIT-07 chưa?

*Gợi ý đáp án:* Tin nhắn chat không đủ chứng minh khóa kỹ thuật. Phải kiểm tra nguồn trạng thái có thẩm quyền, pipeline/controller và thay đổi đang chạy; chọn một đường thực thi có kiểm soát, bảo đảm writer khác không ghi đè. Chỉ chuyển READY → EXECUTING khi điều kiện, quyền, phê duyệt và cơ chế tránh xung đột được xác nhận.

### Bài tập D — Hết hạn lease và owner cũ trở lại

A giữ lease thay đổi route, mất kết nối. Lease hết hạn, B nhận lease mới. Sau đó A kết nối lại và cố ghi cấu hình đã chuẩn bị trước.

**Yêu cầu:** Giải thích vì sao lease đơn thuần có thể chưa đủ và cần cơ chế kỹ thuật nào để từ chối ghi cũ.

*Gợi ý đáp án:* A có thể vẫn chạy vì không nhận được thông báo lease hết hạn. Hệ thống cần kiểm tra quyền/phiên bản hiện hành ở điểm ghi; trong kiến trúc thích hợp có thể dùng fencing token tăng đơn điệu do tài nguyên đích bắt buộc kiểm tra, hoặc một cơ chế tương đương bảo đảm writer cũ không thể ghi. Kênh điều phối phải ghi bàn giao và trạng thái job, nhưng không thay thế kiểm soát kỹ thuật.

### Bài tập E — Diễn tập nhóm: phối hợp ba nguồn thay đổi

Chia người tham gia thành IC, Ops/change coordinator, executor Gateway, executor Payments, Investigation Lead và Comms/Scribe. Tình huống có 5xx cao, một pipeline tự retry, một đề xuất rollback, một đề xuất chuyển traffic và nguy cơ callback bị replay.

Trong vòng diễn tập:

1. Tạo action queue có ID, owner ACK, target resources, dependencies, guardrails và `report_by`.
2. Chọn tác vụ quan sát có thể chạy song song và hai thay đổi phải tuần tự hóa.
3. Người hướng dẫn báo pipeline timeout; nhóm phải xác minh trạng thái phía server trước khi retry.
4. Người hướng dẫn đưa bằng chứng về khả năng giao dịch đã commit; nhóm cập nhật thứ tự ưu tiên và chặn replay chưa an toàn.
5. Thực hiện một GO/NO-GO có quyền phê duyệt, ghi kết quả trước/sau và chuyển action sang VERIFYING.
6. Mô phỏng mất kết nối của executor, bàn giao có ACK rồi quyết định khi nào được mở task tiếp.

**Tiêu chí quan sát:** Một thành viên mới vào phòng có thể đọc action board/timeline và biết ngay **tài nguyên nào đang bị thay đổi, ai thực thi, thay đổi nào phải chờ, điều kiện nào cho phép tiếp tục, dữ liệu nào chứng minh hiệu quả và ai có quyền chốt quyết định**.

### Câu hỏi tự kiểm tra

1. Vì sao hàng đợi ứng phó không nên mặc định FIFO?
2. Khi hai task tác động đến hai resource khác nhau, có chắc chúng độc lập không?
3. Khác biệt giữa owner task, executor, change coordinator và approver là gì?
4. Tại sao chat “đã khóa” không bảo đảm loại trừ thay đổi từ automation?
5. Cơ chế kiểm tra phiên bản giúp phát hiện điều gì? Nên làm gì khi cập nhật bị từ chối vì revision đã thay đổi?
6. Vì sao lease hết hạn chưa đủ để biết writer cũ đã dừng? Fencing token có tác dụng khi nào?
7. Một lệnh thao tác thành công có đủ để giải phóng quyền thay đổi ngay và đóng incident không?
8. Khi một task khẩn phải chen vào hàng đợi, những điều kiện nào cần kiểm tra trước khi dừng và thay task đang chạy?
9. Những dữ kiện nào phải giữ lại để postmortem giải thích được sự cố xung đột hành động mà không đổ lỗi cá nhân?

**Kết quả mong đợi:** Người học có thể biến nhiều đề xuất ứng phó thành một **hàng đợi có ưu tiên, chủ sở hữu, phụ thuộc và điều kiện kiểm chứng**, đồng thời bảo đảm các thay đổi production có nguy cơ xung đột được thực hiện theo thứ tự có thẩm quyền, tránh ghi đè, thao tác lặp hoặc mất dấu kết quả. Nhờ đó Incident Command vừa giảm tác động nhanh, vừa giữ được tính an toàn và khả năng truy vết phục vụ khôi phục và cải tiến dài hạn.
