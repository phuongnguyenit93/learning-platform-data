# Chọn failover với nhận thức về nhất quán và nguy cơ split-brain

Failover có thể khôi phục dịch vụ khi primary mất khả năng phục vụ, nhưng cũng là một trong những quyết định có hậu quả dữ liệu lớn nhất trong vận hành hệ thống phân tán. Một replica trông khỏe chưa chắc đã có mọi giao dịch đã được xác nhận; một primary không phản hồi chưa chắc đã ngừng ghi; và hai vùng mất liên lạc với nhau có thể cùng tin rằng mình là nơi có quyền ghi. Nếu promote một candidate thiếu dữ liệu hoặc không fence được writer cũ, đội ứng cứu có thể biến outage thành **mất giao dịch, phân kỳ dữ liệu và split-brain**.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là giúp người ứng cứu đánh giá tính nhất quán và durability trước failover, phân biệt failover với switchover, nhận diện network partition và split-brain, chọn candidate theo bằng chứng, kiểm soát quyền ghi, phối hợp Incident Command, phục hồi các giao dịch chưa rõ trạng thái, failback/rejoin an toàn, truyền thông và cải tiến runbook.

> **Nguyên tắc trung tâm:** Chỉ chuyển quyền ghi khi đội có căn cứ rằng **candidate được chọn là nguồn có thể tiếp tục đúng**, **writer cũ đã bị fence hoặc được chứng minh không thể ghi**, và **các rủi ro về commit đã ACK/RPO được hiểu, chấp thuận theo thẩm quyền**. “Primary không ping được”, “replica lag nhỏ” hoặc “DNS đã trỏ sang node mới” không đủ làm bằng chứng.

Các mốc thời gian, nhãn severity, LSN và cấu hình trong bài là ví dụ đào tạo, không phải SLA, lệnh failover hay policy áp dụng sẵn. Quyết định promote, thay leader, fencing, sửa dữ liệu, failback và khôi phục phải theo quy trình được tổ chức phê duyệt, có người chịu trách nhiệm và kế hoạch kiểm chứng. Bài dùng PostgreSQL để minh họa một số phép quan sát đọc; semantics thực tế khác nhau theo engine, version, topology và nhà cung cấp.

## 1. Failover, switchover và recovery là những quyết định khác nhau

### 1.1. Định nghĩa

| Thuật ngữ | Mục tiêu | Điều kiện điển hình |
|---|---|---|
| **Failover** | Chuyển phục vụ sang một node/region khác khi primary hiện tại lỗi hoặc không thể tiếp tục phục vụ | Khẩn cấp; primary có thể không truy cập được hoặc chưa rõ trạng thái |
| **Planned switchover** | Chuyển vai trò có kế hoạch, có thời gian phối hợp và drain | Nguồn cũ còn kiểm soát được; có thể đồng bộ, fence và xác nhận |
| **Restart/recovery tại primary** | Khôi phục node hiện tại sau lỗi process/hạ tầng | Có thể an toàn hơn chuyển vai trò nếu dữ liệu và storage còn đáng tin |
| **Read-only/degraded mode** | Giữ một phần dịch vụ trong khi ngăn ghi nguy hiểm | Chưa đủ điều kiện chọn writer mới hoặc cần bảo vệ consistency |
| **Rejoin/failback** | Đưa node cũ trở lại làm replica hoặc chuyển quyền về topology ban đầu | Đã xác định lineage, xử lý divergence và fencing theo policy |

Failover không đồng nghĩa restore từ backup; switchover không đồng nghĩa failover; failback không phải chỉ đổi DNS về node cũ. Mỗi thao tác có **cổng quyền hạn, consistency và data reconciliation** riêng.

### 1.2. Ba câu hỏi cần tách

1. **Availability:** node nào có thể phục vụ người dùng ngay?
2. **Consistency/durability:** node đó chứa những ghi nào, thiếu những ghi nào và có thể tiếp tục ghi an toàn không?
3. **Authority:** hệ thống có thể chứng minh chỉ một writer được phép commit hay không?

Một node có thể sẵn sàng về process nhưng không có quyền ghi; một candidate có dữ liệu gần nhất nhưng không có quorum để giành quyền; một primary có thể còn ghi được nhưng đường mạng từ đội ứng cứu tới nó bị lỗi.

## 2. Xác định nguồn chuẩn và topology trước khi chọn node

### 2.1. Vẽ luồng ghi, log và điều khiển quyền

```mermaid
flowchart TD
    C["Client / API"] --> R["Routing / Proxy"]
    R --> P["Primary writer"]
    P --> WAL["WAL / commit log"]
    WAL --> S1["Standby A"]
    WAL --> S2["Standby B"]
    P --> M["Control plane / consensus / lease"]
    M --> P
    M --> S1
    M --> S2
    O["Operator / Incident Command"] --> M
```

Cần vẽ thêm các thành phần thực tế: DNS, load balancer, proxy, service discovery, scheduler, background workers, CDC, replication slots, backup/PITR, external side effects và các client có endpoint cache. **Một cụm database không chỉ có primary và replica**; quyền ghi có thể còn tồn tại ở job, proxy hoặc vùng khác.

### 2.2. Định nghĩa source of truth

Nguồn chuẩn phải được xác định bởi **hợp đồng dữ liệu và cơ chế quyền**, không phải chỉ tên node hoặc giá trị LSN lớn nhất. Cần biết:

- Node nào hiện giữ lease/epoch/quorum và quyền commit?
- Các transaction đã ACK ở nguồn đó được lưu bền vững tới đâu?
- Có một sổ cái hoặc event source độc lập để đối soát không?
- Replica có lọc bảng, transform hoặc khác data contract không?
- Có ghi trực tiếp vào replica, local cache hay vùng thứ hai ngoài thiết kế không?
- Sau failover, node nào sẽ là nguồn chuẩn và ai công bố quyết định?

Nếu chưa thể xác định nguồn chuẩn, ghi rõ **source of truth unknown** và chuyển cấp cho database/platform owner. Không tự chọn node “có vẻ mới nhất” để biến thành nguồn chuẩn.

### 2.3. Inventory bắt buộc

| Thành phần | Thông tin cần ghi |
|---|---|
| Primary hiện tại | Node/region, DB role, version, timeline/epoch, last known contact |
| Standby/candidate | Node/region, receive/flush/replay position, health, read route |
| Control plane | Quorum members, lease/leader state, fencing mechanism, last decision |
| Client routing | DNS TTL, proxy pool, cached endpoints, region pinning |
| Writers khác | Job, scheduler, CDC sink, service credentials, manual operator |
| Data recovery | WAL/archive, backup, snapshot, restore point, retention |
| Dependencies | Queue, cache, search, payment partner, downstream reports |
| Owners | IC, DBA, platform, network, data, business, security |

Inventory không có nghĩa phải đọc các file ngoài phạm vi được giao trong STEP 4; đây là nội dung cần xây vào runbook của hệ thống.

## 3. Nhất quán và replication: replica nào mới nhất theo nghĩa nào?

### 3.1. Đồng bộ và bất đồng bộ

| Cơ chế | Commit acknowledgment | Rủi ro khi primary mất đột ngột |
|---|---|---|
| **Asynchronous replication** | Primary có thể ACK trước khi standby nhận/flush/replay WAL | Candidate có thể thiếu các commit đã ACK; RPO có thể lớn hơn 0 |
| **Synchronous replication** | Commit chờ một điều kiện xác nhận từ standby/quorum theo cấu hình | Cần biết chính xác chờ remote write, flush hay apply, số standby và hành vi khi standby mất |
| **Quorum-based replication** | Một số lượng thành viên xác nhận theo protocol | Phải hiểu quorum, membership, epoch và khả năng mất liên lạc; không phải mọi node đều chứa cùng dữ liệu |
| **Logical/CDC** | Consumer apply event theo checkpoint riêng | Offset đã tiến không tự chứng minh sink đầy đủ/đúng; schema/filter/retry có thể gây lệch |

Không nói “sync nên không mất dữ liệu” nếu chưa kiểm tra **cấu hình đang hiệu lực tại thời điểm commit**, synchronous standby thực tế, commit mode và failure model. Một policy synchronous có thể có nhánh degrade khi không đủ standby hoặc cấu hình thay đổi.

### 3.2. Receive, write, flush và replay

Trong PostgreSQL streaming replication, các mốc WAL có ý nghĩa khác nhau:

- **Sent:** primary đã gửi tới vị trí nào.
- **Write:** standby đã ghi WAL tới đâu theo báo cáo.
- **Flush:** WAL đã được flush bền vững tới vị trí được báo.
- **Replay:** standby đã áp dụng WAL tới đâu để query đọc có thể thấy thay đổi tương ứng.

Một candidate có receive/flush gần nhất nhưng replay chậm có thể chưa phục vụ read-after-write đúng theo yêu cầu. Ngược lại, timestamp transaction cuối replay cũ không tự chứng minh lag nếu primary không phát sinh commit mới.

### 3.3. LSN chỉ so sánh được khi lineage phù hợp

LSN (Log Sequence Number) biểu diễn vị trí log trong một lịch sử WAL. Sau khi promote và phát sinh timeline mới, **LSN đơn thuần không phải trục toàn cục** để so sánh mọi nhánh. Phải xem timeline history, ancestor relationship và protocol/engine semantics.

Không chọn candidate chỉ vì số LSN của nó lớn hơn một node khác; nếu hai nhánh đã fork, cần xác định **các transaction nào thuộc nhánh nào** và nguồn nào được chấp thuận làm chuẩn.

### 3.4. Consistency theo hợp đồng ứng dụng

- **Strong/read-after-write:** người dùng phải thấy ghi vừa được ACK.
- **Monotonic reads:** người dùng không bị quay về phiên bản cũ hơn đã thấy.
- **Eventual consistency:** bản sao có thể chậm nhưng kỳ vọng hội tụ khi pipeline ổn định.
- **Causal consistency:** các thay đổi phụ thuộc phải được thấy theo thứ tự nhân quả.
- **Business consistency:** số dư, đơn hàng, tồn kho và quyền phải thỏa bất biến nghiệp vụ.

Một read replica có lag nhỏ vẫn có thể vi phạm read-your-writes đối với giao dịch trọng yếu. Một warehouse lag 15 phút có thể đúng theo data contract. **Failover candidate cần đáp ứng semantics của hành trình sẽ phục vụ**, không chỉ trạng thái replication.

## 4. RPO, RTO và tập giao dịch có nguy cơ mất

### 4.1. Định nghĩa đúng

- **RPO (Recovery Point Objective):** lượng mất dữ liệu theo thời gian tối đa tổ chức chấp nhận trong kịch bản khôi phục. Đây là mục tiêu, không phải số liệu đã đạt.
- **RTO (Recovery Time Objective):** thời gian mục tiêu đưa dịch vụ về mức hoạt động chấp nhận được, với correctness được định nghĩa.
- **Observed replication lag:** đo tiến độ tại một số mốc, không tự động bằng RPO thực tế.
- **Potential data loss window:** cửa sổ có thể chứa commit đã ACK ở nguồn cũ nhưng không có ở candidate.
- **Confirmed lost transactions:** tập giao dịch được chứng minh không còn trong nguồn/candidate và không thể tái dựng từ chứng cứ hợp lệ.

### 4.2. Ví dụ transaction timeline

| Thời điểm | Sự kiện | Ý nghĩa |
|---|---|---|
| 10:00:00 | Primary commit transaction T101 và ACK client | Client tin giao dịch đã thành công |
| 10:00:01 | Standby A nhận WAL tới trước T101 | A chưa nhận commit T101 |
| 10:00:02 | Primary mất kết nối với một vùng | Chưa biết primary có dừng ghi không |
| 10:00:05 | Nhóm cân nhắc promote A | Có nguy cơ T101 không hiện diện trên candidate |
| 10:00:10 | Ứng dụng retry T101 vì response trước không rõ | Có thể tạo duplicate nếu thiếu idempotency |
| Sau promote | Candidate trở thành nguồn ghi mới | Cần reconciliation T101 và các retry/side effects |

Đây là ví dụ về **uncertain commit**. Nếu client timeout, có thể DB đã commit nhưng response bị mất. Không thể kết luận thất bại chỉ từ client error. Cần transaction ID, idempotency key, audit, WAL/CDC và trạng thái đối tác.

### 4.3. Không dùng một con số lag làm quyết định RPO

Ví dụ candidate trễ 2 MB nhưng phần đó chứa một thanh toán đã ACK giá trị lớn; hoặc candidate trễ 10 GB do một batch tái tạo index không trọng yếu. Byte gap không thể thay thế:

- Commit semantics của nguồn;
- Mức độ bền vững của các ACK;
- Tốc độ tạo WAL và cửa sổ thời gian;
- Nội dung giao dịch trong khoảng thiếu;
- Khả năng phục hồi từ WAL archive, backup hoặc nguồn độc lập;
- Chấp nhận rủi ro của chủ nghiệp vụ theo policy.

**RPO mục tiêu** và **RPO quan sát được trong incident** phải được ghi tách.

## 5. Network partition và split-brain: lỗi nguy hiểm nhất của failover

### 5.1. Partition không đồng nghĩa primary đã chết

Một network partition có thể khiến:

- Đội vận hành không kết nối được primary;
- Một vùng không nhận heartbeat;
- Proxy của một số client không tới được primary;
- Primary vẫn nhận kết nối từ các client khác;
- Control plane không có đủ thành viên để xác định leader mới.

Nếu đội ứng cứu promote replica trong khi primary cũ vẫn nhận ghi, **hai writer có thể cùng hoạt động**. Đây là tình huống split-brain.

### 5.2. Minh họa hai nhánh ghi

```mermaid
flowchart TD
    C1["Client region A"] --> P1["Primary cũ"]
    C2["Client region B"] --> P2["Primary mới được promote"]
    P1 --> D1["Nhánh dữ liệu A"]
    P2 --> D2["Nhánh dữ liệu B"]
    N["Network partition"] -.x.-> P1
    N -.x.-> P2
    D1 -. "Hai nhánh không tự hội tụ" .-> D2
```

Sau khi kết nối lại, hai nhánh có thể chứa các cập nhật khác nhau cho cùng entity. Không có một thao tác “merge LSN” tổng quát có thể tự quyết định dữ liệu nào đúng. Phải có **nguồn chuẩn, transaction reconciliation và quy tắc xử lý conflict** được chủ dữ liệu phê duyệt.

### 5.3. Những dấu hiệu nghi split-brain

- Hai node cùng báo writable/leader hoặc cùng nhận commit.
- Hai epoch/lease/leader identity được quan sát đồng thời.
- Client ở các vùng nhận giá trị khác nhau cho cùng entity/version.
- Audit ghi nhận transaction mới ở cả primary cũ và candidate.
- Hai timeline diverge hoặc replication topology không còn đường ancestry đơn giản.
- DNS/proxy routing khác nhau theo region và cache không hết hạn đồng bộ.
- Failover automation và thao tác thủ công có thể chạy đồng thời.

Một dấu hiệu riêng lẻ có thể là telemetry stale; cần xác minh bằng **nguồn độc lập** và giữ log cả hai bên.

### 5.4. Quorum và fencing là hai cơ chế cần hiểu rõ

- **Quorum/consensus:** tập thành viên đủ điều kiện để quyết định leader/membership theo protocol. Mất quorum thường phải hy sinh khả năng ghi để bảo vệ tính nhất quán, tùy kiến trúc.
- **Lease:** quyền lãnh đạo có thời hạn, cần semantics đồng hồ, renewal và expiry được thiết kế an toàn.
- **Epoch/term/generation:** số thế hệ tăng khi quyền lãnh đạo thay đổi; writer cũ phải bị từ chối ở nơi commit.
- **Fencing token:** tài nguyên được bảo vệ chỉ chấp nhận thao tác từ token/epoch hợp lệ mới nhất.
- **STONITH/power fencing:** cách cô lập hoặc tắt node cũ theo hạ tầng; chỉ dùng theo runbook và thẩm quyền.

**Chuyển DNS hoặc tắt pod ở một nơi không nhất thiết là fencing.** Một process cũ có thể vẫn ghi qua đường mạng khác hoặc credential còn hiệu lực. Fencing phải được cưỡng chế tại lớp bảo vệ dữ liệu hoặc qua cơ chế hạ tầng được chứng minh.

## 6. Khi nào failover được xem là an toàn để cân nhắc?

### 6.1. Sáu cổng đánh giá candidate

| Cổng | Câu hỏi | Bằng chứng mong đợi |
|---|---|---|
| **G1 — Authority** | Ai có quyền quyết định, control plane có quorum/lease/epoch hợp lệ? | Leader state, membership, phê duyệt và decision log |
| **G2 — Old writer fenced** | Primary cũ có thể tiếp tục commit không? | Fencing enforced, lease revoked/expired theo semantics hoặc isolation được chứng minh |
| **G3 — Candidate lineage** | Candidate có thuộc lineage hợp lệ và không phải nhánh phân kỳ? | Timeline/history, role, source và replication state |
| **G4 — Data durability** | Commit đã ACK nào có thể thiếu? | WAL/LSN/commit IDs, sync semantics, archive/backup và RPO analysis |
| **G5 — Capacity/dependencies** | Candidate có đủ capacity, network, storage, credentials, proxy và downstream? | Read/write readiness, volume health, dependency map |
| **G6 — Recovery path** | Nếu chọn sai, có cách quay lại/reconcile không? | Snapshot, logs, old primary quarantine, plan và owner |

Nếu một cổng quan trọng là **unknown**, phải ghi unknown; không chuyển thành pass chỉ vì thời gian outage tăng. Incident Commander có thể phải quyết định trong điều kiện bất định, nhưng quyết định phải nêu **trade-off, người có thẩm quyền và rủi ro được chấp nhận**.

### 6.2. Ma trận lựa chọn

| Tình trạng | Hướng xem xét | Không nên suy ra |
|---|---|---|
| Primary còn khỏe, standby lag nhẹ, có thể drain | Planned switchover có xác minh và đồng bộ | Cần failover khẩn |
| Primary không truy cập được từ một vùng, control plane chưa xác nhận lỗi | Kiểm tra partition, leader/lease và các đường client khác | Primary đã chết |
| Primary lỗi phần cứng, candidate đồng bộ đủ theo contract | Failover theo quy trình được duyệt | Không cần kiểm tra fencing |
| Candidate thiếu WAL/commit ACK | Cân nhắc candidate khác, phục hồi WAL hoặc quyết định RPO có phê duyệt | Lag nhỏ nên promote luôn |
| Không có quorum/fencing đáng tin | Giữ degraded/read-only hoặc escalations theo thiết kế | Tự promote một node để lấy availability |
| Có dấu hiệu hai writer | Kích hoạt split-brain containment và bảo toàn cả hai nhánh | Chỉ cần trỏ mọi client về node “mới” |
| Primary còn hoạt động nhưng storage sắp hỏng | Đánh giá chuyển vai trò có kiểm soát, bảo toàn log và dữ liệu | Restart/failover ngay không cần biết durability |

### 6.3. Availability không được phép âm thầm ghi đè consistency

Trong một số kiến trúc, khi mất quorum, **ngừng ghi** là hành vi đúng để tránh hai phía cùng commit. Đội ứng cứu cần biết điều này từ trước; không ép hệ thống hoạt động hai phía chỉ để giảm lỗi 5xx. Nếu business owner chấp nhận một chế độ degraded, phải định nghĩa rõ **thao tác nào vẫn được phép**, có queue bền vững hay không và khi nào replay.

## 7. Chuẩn bị trước khi failover: preflight và decision log

### 7.1. Thông tin cần thu thập

1. Incident ID, hành trình bị ảnh hưởng, current/peak severity theo policy.
2. Primary hiện tại, candidate, region/AZ, node ID, timeline/epoch.
3. Quorum, lease, fencing mechanism và kết quả kiểm tra.
4. Receive/write/flush/replay LSN hoặc progress tương đương của từng candidate.
5. Commit đã ACK trong cửa sổ nghi ngờ và khả năng truy xuất transaction ID.
6. Replication mode: async/sync/quorum; cấu hình thực tế tại thời điểm commit.
7. WAL archive, backup/PITR, retention và khả năng restore đã thử.
8. Network partition scope, client routes, DNS TTL, proxy sessions và cached endpoints.
9. Writers khác: cron, batch, CDC sink, background worker, operator credentials.
10. Candidate capacity: CPU, memory, disk, connection budget, IOPS, network và dependencies.
11. Kế hoạch bảo toàn primary cũ để điều tra/rejoin, không cho ghi lại tùy tiện.
12. Người đề xuất, phê duyệt, thực thi, xác minh và kênh escalation.

### 7.2. Mẫu quyết định

> **INC-FAILOVER-EXAMPLE — Đề xuất chuyển primary**
>
> **Tác động:** checkout vùng A không ghi được từ 10:00; vùng B còn phục vụ một phần.
>
> **Primary cũ:** không truy cập được từ vùng A; trạng thái ở vùng B và quyền ghi thực tế đang xác minh.
>
> **Candidate:** standby B, cùng lineage được xác nhận; replay progress thấp hơn nguồn cuối đã quan sát; chưa biết có transaction đã ACK bị thiếu.
>
> **Fencing:** chưa được chứng minh hoàn tất.
>
> **Rủi ro:** nếu promote trước khi fence, có thể split-brain; nếu promote candidate thiếu commit, có thể vi phạm RPO.
>
> **Lựa chọn:** tiếp tục containment theo quyền và hoàn tất xác minh fencing/transaction set; nếu buộc phải chuyển trong bất định, IC/approver ghi rõ trade-off và kế hoạch reconciliation.
>
> **Người quyết định/thực thi:** các vai trò có thẩm quyền theo policy; scribe ghi timestamp và evidence IDs.
>
> **Recovery gates:** một writer, candidate đủ điều kiện, transaction reconciliation, user journey và downstream consistency.

Mẫu này **không chứa lệnh promote**; runbook production phải gắn với công cụ/cluster cụ thể, đã được diễn tập và phân quyền.

## 8. Quy trình failover có kiểm soát

### 8.1. Luồng quyết định tổng thể

```mermaid
flowchart TD
    A["Primary unavailable / degraded"] --> B["IC xác định tác động và topology"]
    B --> C["Xác minh partition, quorum, lease và leader"]
    C --> D{"Có thể chứng minh old writer bị fence?"}
    D -->|"Chưa"| E["Containment/read-only, escalation và thu thập bằng chứng"]
    E --> C
    D -->|"Có"| F["Đánh giá candidate lineage, replay và RPO"]
    F --> G{"Candidate đáp ứng cổng dữ liệu và capacity?"}
    G -->|"Không"| H["Chọn candidate khác hoặc recovery plan được duyệt"]
    H --> F
    G -->|"Có/được chấp nhận có điều kiện"| I["Approver cho phép chuyển vai trò theo runbook"]
    I --> J["Cập nhật control plane/route theo quy trình"]
    J --> K["Xác minh một writer và end-to-end read/write"]
    K --> L["Reconcile ACKed commits, retries và downstream"]
    L --> M{"Correctness + stability đạt?"}
    M -->|"Chưa"| N["Giữ incident, containment và data workstream"]
    N --> L
    M -->|"Đạt"| O["Monitoring, handoff và postmortem"]
```

Không phải quy trình tuyến tính cứng: trong outage khẩn, các nhóm có thể kiểm tra song song. Nhưng **quyền ghi phải được kiểm soát trước khi mở rộng traffic ghi tới candidate**.

### 8.2. Tám bước vận hành khái quát

**Bước 1 — Declare incident:** IC tập hợp owner, xác định impact và mức chắc chắn.

**Bước 2 — Xác minh trạng thái nguồn cũ:** kiểm tra network path khác, DB role, lease, quorum, heartbeat, logs và khả năng primary vẫn nhận ghi.

**Bước 3 — Fence writer cũ:** sử dụng cơ chế được thiết kế/ủy quyền; xác minh enforcement ở điểm commit. Không dựa vào DNS hoặc lệnh stop đơn lẻ.

**Bước 4 — Đánh giá candidate:** lineage/timeline, replication progress, commit ACK, durability, storage và capacity.

**Bước 5 — Quyết định có ghi nhận trade-off:** IC/approver có thẩm quyền xem RPO/RTO, rủi ro dữ liệu và hậu quả nghiệp vụ.

**Bước 6 — Chuyển vai trò theo runbook:** chỉ thao tác trên đúng candidate, giữ old primary cách ly, cập nhật routing/endpoint có kiểm soát.

**Bước 7 — Xác minh sau promote:** một writer duy nhất, transaction commit mới, read route, idempotency, downstream, replication và audit.

**Bước 8 — Reconciliation/handoff:** xử lý các commit chưa rõ, thông báo stakeholder, đặt owner và điều kiện tái escalation.

### 8.3. Tại sao không nên có “một lệnh failover chung”?

Mỗi nền tảng có semantics riêng về promotion, fencing, consensus, recovery, synchronous mode, replication slots, proxies và client routing. Một lệnh đúng ở PostgreSQL cluster manager có thể sai ở managed database hoặc distributed SQL. **Runbook phải mô tả preconditions và postconditions**, không chỉ liệt kê command.

## 9. Quan sát trạng thái PostgreSQL bằng truy vấn đọc

Các ví dụ dưới đây chỉ nhằm **quan sát**, với phiên bản và quyền giám sát phù hợp. Tên cột/thông số có thể khác theo PostgreSQL version hoặc dịch vụ managed. Kết quả là snapshot, có thể stale; không thay thế cluster manager, quorum service hoặc audit.

### 9.1. Xem primary đang gửi WAL tới standby nào

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

**Cách đọc:**

- `sync_state` cho biết trạng thái liên quan cấu hình synchronous replication, không nói toàn bộ topology.
- `sent_lsn`, `write_lsn`, `flush_lsn`, `replay_lsn` là các mốc tiến độ khác nhau.
- `replay_lag` có thể NULL, không có nghĩa 0.
- Standby mất kết nối có thể không xuất hiện.
- Cần xác nhận query chạy trên **primary đang có thẩm quyền**, không phải node khác.

### 9.2. Trên standby: nhận và replay đến đâu?

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

Timestamp transaction cuối replay không phải đồng hồ lag chính xác khi primary không có commit mới hoặc clock lệch. Phải so LSN trên cùng timeline hợp lệ và xem lịch sử role.

### 9.3. Quan sát WAL receiver

```sql
SELECT
    status,
    sender_host,
    latest_end_lsn,
    latest_end_time,
    last_msg_receipt_time
FROM pg_stat_wal_receiver;
```

Không có hàng có thể do node không dùng receiver này, receiver chưa chạy hoặc cấu hình khác; không kết luận toàn cluster đã dừng.

### 9.4. Kiểm tra session/transaction đang hoạt động

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY transaction_age DESC NULLS LAST
LIMIT 50;
```

Thông tin session có thể nhạy cảm. `idle in transaction` có thể giữ lock/connection dù không chạy query. Không hủy PID chỉ vì transaction age lớn; cần owner và đánh giá side effects.

### 9.5. Những gì SQL không thể chứng minh

Các view PostgreSQL trên không tự xác nhận:

- Quorum/lease/epoch của control plane;
- Writer cũ đã bị fence tại storage hay chưa;
- DNS/proxy mọi vùng đã trỏ cùng một endpoint;
- Mọi commit đã ACK có trên candidate;
- Không có background worker nào giữ credential ghi;
- Data invariants và user journey đã phục hồi.

Cần kết hợp platform/cluster telemetry, audit, network, client route và **đối soát nghiệp vụ**.

## 10. Client, proxy và routing sau chuyển vai trò

### 10.1. DNS flip không kết thúc failover

Sau promote, client có thể còn:

- DNS cache theo TTL hoặc resolver riêng;
- Connection pool giữ session tới primary cũ;
- Proxy/backend pool chưa cập nhật;
- Service discovery cache;
- Worker chạy theo endpoint tĩnh;
- Region pinning hoặc connection string khác;
- Prepared statement/session state không còn hợp lệ.

Vì vậy cần kiểm tra **mọi writer** và các endpoint thực tế. Không mở lại toàn bộ traffic chỉ vì DNS record đã đổi.

### 10.2. Retry có thể biến uncertain commit thành duplicate

Nếu request đã commit trên primary cũ nhưng response mất, client có thể retry vào primary mới. Nếu giao dịch không có idempotency key hoặc deduplication đúng, kết quả có thể bị nhân đôi.

Trước khi bật retry rộng:

1. Xác định transaction IDs/idempotency keys trong cửa sổ mất kết nối.
2. Kiểm tra commit status ở các nguồn chứng cứ còn lại.
3. Xác định payment/partner/outbox side effects đã xảy ra chưa.
4. Dùng retry policy có backoff, jitter và giới hạn.
5. Giữ một nguồn chuẩn cho mỗi entity/transaction.
6. Đối soát kết quả sau khi replay/retry.

Không trả lời khách hàng “thử lại nhiều lần” cho thao tác tiền hoặc tạo đơn nếu chưa biết request trước có commit hay không.

### 10.3. Read path có thể phục vụ dữ liệu stale sau failover

Sau promote, read replica khác có thể chưa theo primary mới. Cache, search index, materialized view hoặc CDC projection có thể còn dựa trên timeline cũ. Cần xác định:

- Route đọc nào yêu cầu read-your-writes;
- Consumer nào cần re-seed hoặc bắt kịp;
- Version fence/commit marker nào được dùng;
- Cache invalidation và stale-read behavior;
- Downstream có thể xử lý event trùng/đến muộn không.

**Primary mới sẵn sàng** không có nghĩa mọi read model đã nhất quán.

## 11. Xử lý hai nhánh dữ liệu khi nghi split-brain

### 11.1. Containment trước reconciliation

Khi nghi hai writer:

1. **Kích hoạt IC và database/platform/security owner** theo severity/policy.
2. Xác định mọi writer, endpoint, credential, lease và region có thể ghi.
3. Dùng cơ chế fencing/containment được ủy quyền để ngăn commit mới trên nhánh không hợp lệ.
4. Bảo toàn log, WAL/CDC, snapshots và transaction IDs của **cả hai nhánh**.
5. Không promote thêm node hoặc chạy sync một chiều trong lúc chưa có nguồn chuẩn.
6. Ghi lại thời điểm cuối mỗi nhánh có thể ghi và bằng chứng fencing.
7. Đối soát entity keys, versions, transaction IDs và side effects.
8. Chọn hướng reconciliation với data/business owner và phê duyệt riêng.

### 11.2. Không dùng “last write wins” một cách mặc định

Last-write-wins có thể phá dữ liệu vì:

- Đồng hồ hai vùng lệch;
- Timestamp không biểu diễn thứ tự nhân quả;
- Hai transaction cùng cập nhật một entity theo ý định khác nhau;
- Một nhánh có trạng thái thanh toán đã thực hiện bên ngoài;
- Một update cũ có thể chứa trường không có trong update mới;
- Delete và recreate có thể tạo ID/identity conflict.

Quy tắc merge phải dựa **ngữ nghĩa nghiệp vụ**. Ví dụ sổ cái tiền cần đối chiếu transaction/entry ID và tổng số dư; inventory cần event sequence và quy tắc reservation; user profile có thể cần field-level merge có owner. Không tự viết script merge tổng quát.

### 11.3. Bốn tập dữ liệu khi đối soát

| Tập | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Confirmed on authoritative branch** | Giao dịch được xác minh là hợp lệ trên nguồn chuẩn | Bảo toàn, không ghi đè |
| **Only on old branch** | Có trên primary cũ, chưa thấy ở primary mới | Xác minh ACK, commit, nghiệp vụ và side effects |
| **Only on new branch** | Có trên candidate mới sau promote | Xác minh nguồn, tránh xóa tự động |
| **Conflict / unknown** | Cùng key nhưng version/giá trị khác, hoặc không đủ chứng cứ | Quarantine/owner review theo policy, không tự merge |

Tập **verified unaffected** cũng cần bằng chứng về coverage; không lấy phần bù của các mismatch đã tìm được khi log không đầy đủ.

## 12. Failback và rejoin primary cũ

### 12.1. Primary cũ không tự trở thành primary hợp lệ lần nữa

Sau failover, node cũ có thể:

- Chứa transaction chưa có ở primary mới;
- Có timeline/epoch cũ;
- Vẫn giữ credential hoặc client connection;
- Có trạng thái local write không được đồng bộ;
- Bị thay đổi schema/config trong khi cách ly;
- Có filesystem hoặc storage lỗi chưa giải quyết.

Chỉ bật lại node này với quyền ghi có thể tạo split-brain lần nữa. **Rejoin như replica** và **failback thành primary** là hai quyết định khác nhau.

### 12.2. Các cổng trước khi rejoin

- Đã xác định và fence quyền ghi của node cũ.
- Đã bảo toàn snapshot/log/transaction evidence.
- Data owner xác định nhánh nào là nguồn chuẩn và conflict nào cần xử lý.
- Cơ chế re-seed/recovery phù hợp timeline đã được DBA/platform phê duyệt.
- Replica mới theo đúng primary/epoch và bắt kịp tới consistency point cần thiết.
- Client, proxy, background job và secrets không thể route ghi về node cũ.
- Có kiểm tra replication, read route, capacity, backups và monitoring.

### 12.3. Failback có kế hoạch

Failback thường nên là **planned switchover** sau khi node cũ đã trở lại trạng thái replica đáng tin cậy, có thể drain, đồng bộ, fence và chuyển quyền có kiểm chứng. Không cần failback chỉ để topology “đẹp như trước”; lợi ích phải lớn hơn rủi ro và downtime.

## 13. Incident Command: quyền, vai trò và quyết định

### 13.1. Ma trận vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Severity/priority, tác động, điều phối, phê duyệt trong phạm vi được giao, nhịp cập nhật |
| **Database/Replication Lead** | Candidate health, LSN/timeline, sync mode, RPO, data integrity và reconciliation |
| **Platform/Consensus Owner** | Quorum, lease, epoch, fencing, leader election và control plane |
| **Network/Traffic Owner** | Partition, DNS, proxy, routes, connection pools và client reachability |
| **Application Owner** | Retry/idempotency, in-flight transactions, client behavior và user journey |
| **Data/Business Owner** | Nguồn chuẩn, invariants, transaction ACK, conflict resolution và hậu quả nghiệp vụ |
| **Security/Privacy Owner** | Sai quyền, data exposure, credential và quy trình bảo mật |
| **Communications Lead/Scribe** | Decision log, timeline, stakeholder updates, unknowns và handoff |

Kỹ sư có quyền CLI không tự có quyền **promote, fence hoặc chấp nhận mất dữ liệu**. Quyền truy cập kỹ thuật, quyền ra quyết định và quyền chấp nhận business impact phải được phân biệt.

### 13.2. Cấp quyền khẩn

Một số tổ chức có emergency authority để fence writer hoặc chuyển chế độ dịch vụ khi chờ quy trình thông thường làm tăng thiệt hại. Chỉ dùng nếu:

- Policy mô tả rõ điều kiện và phạm vi;
- Người thực thi được cấp quyền;
- Hành động có thể kiểm chứng và audit;
- Người có thẩm quyền/backup được thông báo;
- Hậu kiểm và thu hồi quyền được thực hiện.

Nếu không có emergency authority phù hợp, escalate theo secondary/manager-on-call. Không tự suy quyền từ việc có thể đăng nhập máy.

### 13.3. Decision log tối thiểu

Mỗi quyết định quan trọng cần ghi:

- Điều đã xác nhận, điều nghi ngờ và nguồn bằng chứng;
- Topology, candidate, timeline/epoch và cửa sổ giao dịch;
- Lựa chọn được cân nhắc, trade-off về availability, RPO và correctness;
- Ai đề xuất, ai phê duyệt, ai thực thi;
- Bằng chứng fencing và trạng thái writer sau thao tác;
- Transaction IDs cần reconciliation;
- Mốc đánh giá tiếp, điều kiện dừng và đường tái escalation.

## 14. Tám tình huống để luyện quyết định failover

### Tình huống A — Primary không phản hồi từ một vùng nhưng vẫn hoạt động ở vùng khác

**Quan sát:** Vùng A không kết nối được primary, vùng B vẫn có transaction commit; replica ở A có thể promote.

**Phân loại:** Có thể là network partition, không phải primary failure toàn cụm.

**Quyết định:** Xác minh leader/quorum và khả năng ghi ở vùng B; không promote chỉ vì A timeout. Nếu buộc chuyển, phải fence writer cũ và xác minh quyền ghi.

**Khôi phục:** Một writer duy nhất, routes các vùng thống nhất, transaction không bị nhân đôi hoặc phân kỳ.

### Tình huống B — Standby lag nhỏ nhưng thiếu giao dịch đã ACK

**Quan sát:** Candidate chỉ chậm vài KB WAL, nhưng khoảng thiếu có một payment commit đã được ACK.

**Phân loại:** RPO risk nghiêm trọng dù lag byte nhỏ.

**Quyết định:** Đối chiếu transaction ID, sync/async semantics, archive và nguồn độc lập; IC/approver chấp nhận trade-off nếu không thể lấy lại commit.

**Khôi phục:** Payment được xác minh/reconcile, số dư và side effects đúng, quyết định RPO được ghi.

### Tình huống C — Hai node cùng nhận ghi sau network partition

**Quan sát:** Primary cũ và node được promote đều báo writable; cùng order ID có hai version khác nhau.

**Phân loại:** Split-brain đã có dấu hiệu data divergence.

**Quyết định:** Fence nhánh không hợp lệ theo quyền, giữ bằng chứng hai nhánh, dừng merge tự động; xác định source of truth theo transaction/business semantics.

**Khôi phục:** Tập conflict được xử lý có owner/phê duyệt, chỉ một writer, downstream được reconcile.

### Tình huống D — Control plane mất quorum nhưng một node vẫn có thể ghi

**Quan sát:** Một vùng giữ kết nối DB trực tiếp, control plane không đủ quorum để xác nhận leader mới.

**Phân loại:** Authority/consensus uncertainty.

**Quyết định:** Không tự promote candidate hoặc ép hai phía ghi. Dùng chế độ an toàn được thiết kế, escalate platform owner và xác minh fencing tại storage.

**Khôi phục:** Quorum/leader state hợp lệ, fencing được chứng minh, user journeys được mở theo policy.

### Tình huống E — Primary storage hỏng, standby chưa replay hết

**Quan sát:** Primary báo I/O error; candidate khỏe nhưng replay thấp hơn nguồn cuối đã biết.

**Phân loại:** Availability outage kèm durability risk.

**Quyết định:** Bảo toàn primary/backup/log nếu còn khả năng, kiểm tra candidate lineage, RPO và transaction IDs; không restart/failover mù quáng.

**Khôi phục:** Candidate được promote theo quyết định có thẩm quyền; giao dịch thiếu được reconciliation, old primary cách ly và rejoin đúng.

### Tình huống F — DNS đã đổi nhưng worker cũ vẫn ghi vào primary cũ

**Quan sát:** API pods mới trỏ candidate, nhưng cron worker dùng connection string tĩnh vẫn kết nối node cũ.

**Phân loại:** Incomplete fencing/routing; nguy cơ split-brain.

**Quyết định:** Inventory mọi writer/credential/route, fence ở điểm commit hoặc cơ chế hạ tầng đáng tin, không dựa vào DNS.

**Khôi phục:** Audit xác nhận không còn commit ở nhánh cũ, các workers route đúng, transaction pending được xử lý.

### Tình huống G — Client retry sau failover tạo giao dịch trùng

**Quan sát:** Nhiều request timeout trước chuyển vai trò; sau đó client retry trên primary mới và phát sinh duplicate order/payment.

**Phân loại:** Uncertain commit + idempotency failure.

**Quyết định:** Giới hạn retry theo policy, đối soát transaction ID/payment partner/outbox, repair có phê duyệt; không xóa duplicate thiếu business owner.

**Khôi phục:** Mỗi ý định nghiệp vụ có kết quả đúng, tiền/đơn/đối tác khớp và retry được bảo vệ.

### Tình huống H — Failback quá sớm làm primary cũ tạo nhánh mới

**Quan sát:** Node cũ được bật ghi để giảm tải sau khi candidate mới phục vụ; hai node có timeline khác nhau.

**Phân loại:** Rejoin/failback không an toàn.

**Quyết định:** Dừng chuyển quyền tiếp, fence node cũ, bảo toàn log, đưa nó về quy trình re-seed/rejoin đã phê duyệt.

**Khôi phục:** Node cũ là replica hợp lệ trên lineage hiện tại; failback chỉ khi có kế hoạch switchover và cổng đồng bộ.

## 15. Truyền thông: nói rõ rủi ro nhất quán và điều chưa biết

### 15.1. Cách diễn đạt

| Không nên nói | Nên nói |
|---|---|
| “Primary chết rồi” khi chỉ một vùng không kết nối | “Một số đường mạng không tới được primary; trạng thái writer ở các vùng khác đang được xác minh” |
| “Replica khỏe, lag nhỏ nên không mất dữ liệu” | “Candidate có tiến độ gần nguồn quan sát; đang đối chiếu commit đã ACK và RPO trước quyết định” |
| “Đã failover xong, mọi thứ an toàn” | “Primary mới đang phục vụ; đang xác minh writer cũ bị fence, transaction và downstream consistency” |
| “DNS đổi rồi nên không còn split-brain” | “Routing đã cập nhật; đang xác minh các worker, pool và đường ghi trực tiếp” |
| “Retry lại mọi request timeout” | “Một số request có thể đã commit; cần đối soát theo transaction/idempotency key trước retry” |
| “Failback là xong incident” | “Node cũ đang được rejoin theo quy trình; correctness và stability vẫn được kiểm tra” |

### 15.2. Mẫu cập nhật incident

> **10:18 ICT — INC-FAILOVER-EXAMPLE — Đang giảm thiểu**
>
> **Đã xác nhận:** Một phần client vùng A không truy cập được primary. Candidate B có replication progress thấp hơn nguồn cuối quan sát; hiện chưa đủ bằng chứng mọi giao dịch đã ACK đều có ở candidate.
>
> **Rủi ro:** Nếu hai vùng tiếp tục ghi độc lập có thể xảy ra split-brain; nếu promote candidate sớm có thể thiếu một số transaction.
>
> **Hành động:** Platform owner xác minh quorum/lease/fencing; DBA kiểm tra timeline và commit evidence; application owner hạn chế retry không an toàn; data owner chuẩn bị reconciliation.
>
> **Quyết định:** Chưa mở ghi rộng tới candidate cho tới khi cổng authority/fencing được xác minh hoặc có quyết định khẩn được phê duyệt và ghi nhận trade-off.
>
> **Cập nhật tiếp:** Sau khi xác định trạng thái writer và phạm vi giao dịch có nguy cơ.

### 15.3. Thông báo khách hàng

Thông báo nên nêu hành trình bị ảnh hưởng, vùng/phạm vi, chế độ degraded nếu có, liệu người dùng có cần tránh retry thao tác nhạy cảm theo hướng dẫn nghiệp vụ đã duyệt, và mốc cập nhật tiếp. Không khẳng định không mất dữ liệu nếu chưa hoàn tất reconciliation.

## 16. Mẫu incident record và runbook gates

### 16.1. YAML minh họa

Đây là ví dụ đào tạo, không phải schema hay cấu hình điều khiển production:

```yaml
incident_id: INC-FAILOVER-CONSISTENCY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating

impact:
  affected_journey: checkout
  affected_regions: [region-a]
  confirmed_user_impact: "Một số request không tới được primary"
  data_loss_status: unknown
  peak_severity: "Theo policy"

topology:
  old_primary: primary-a
  candidate: standby-b
  replication_mode: asynchronous
  old_primary_reachable_from_all_regions: unknown
  candidate_timeline: "Đang xác minh"
  old_primary_epoch: "Đang xác minh"
  candidate_epoch: "Đang xác minh"

consistency:
  sent_lsn: "Evidence reference"
  write_lsn: "Evidence reference"
  flush_lsn: "Evidence reference"
  replay_lsn: "Evidence reference"
  acknowledged_transactions: "Đang đối soát"
  potential_missing_commits: unknown
  source_of_truth: "Chưa công bố"

authority:
  quorum_state: unknown
  lease_state: unknown
  fencing_enforced: false
  old_writer_isolated: false
  promotion_authorized: false

decision:
  incident_commander: ic-oncall
  database_owner: db-oncall
  platform_owner: platform-oncall
  business_owner: payments-owner
  chosen_path: "Containment và xác minh authority"
  approval_reference: pending
  next_review: "Sau khi có bằng chứng fencing và RPO"

recovery:
  single_writer_verified: pending
  acknowledged_commits_reconciled: pending
  retry_idempotency_verified: pending
  read_write_journeys_pass: pending
  downstream_consistency_pass: pending
  old_primary_rejoin_plan: pending
```

Không điền `false` chỉ vì chưa có bằng chứng; dùng `unknown`/`pending` để giữ đúng mức chắc chắn. Trong hồ sơ thật phải có timestamps tuyệt đối, evidence ID, người phê duyệt và quyền truy cập phù hợp.

### 16.2. Mã giả decision gate

```text
impact = assess_user_and_business_harm()
topology = inspect_roles_membership_routes_and_timelines()

if primary_is_unreachable_from_one_path:
    verify_other_paths_and_control_plane()
    do_not_assume_primary_is_stopped()

if split_brain_is_possible:
    request_authorized_fencing()
    preserve_both_branches_and_transaction_evidence()

candidate = evaluate_candidate_lineage_replay_and_capacity()

if not old_writer_fenced:
    keep_writes_restricted_under_approved_policy()
elif candidate_has_unresolved_acknowledged_commit_risk:
    quantify_rpo_and_request_authorized_tradeoff()
else:
    obtain_promotion_approval()
    execute_platform_specific_runbook()

after_role_change:
    verify_single_writer_and_client_routes()
    reconcile_uncertain_commits_and_side_effects()
    verify_user_journeys_and_data_invariants()

record_decisions_peak_severity_unknowns_and_next_review()
```

Mã giả không thực thi promotion, fencing hoặc DML. Cơ chế cụ thể phải đến từ platform/DB runbook đã kiểm thử.

## 17. Xác nhận khôi phục sau failover

### 17.1. Các cổng cần đạt

| Cổng | Bằng chứng | Không đủ |
|---|---|---|
| **G1 — Single writer** | Audit/control plane và fencing chứng minh một writer hợp lệ | DNS trỏ một endpoint |
| **G2 — Candidate consistency** | Lineage, timeline, replication progress và commit set được đánh giá | LSN lớn hơn node khác |
| **G3 — Durability/RPO** | Commit ACK đã được đối chiếu hoặc phần thiếu có quyết định nghiệp vụ được duyệt | Lag metric gần 0 |
| **G4 — Client routing** | App, proxy, workers, jobs, regions route đúng | API pod mới đã Ready |
| **G5 — Idempotency/retry** | Request uncertain không tạo duplicate; payment/outbox/partner state khớp | Client không còn timeout |
| **G6 — Data correctness** | Key/version/invariants, split-brain conflicts và downstream được reconcile | DB health check xanh |
| **G7 — Stability** | Capacity, replication, backup, monitoring và user journeys ổn định qua cửa sổ phù hợp | Vừa promote xong và một query thành công |
| **G8 — Old primary handling** | Node cũ bị cách ly hoặc rejoin đúng lineage, không còn quyền ghi cũ | Node cũ đã khởi động lại |

### 17.2. Re-escalation triggers

- Phát hiện commit mới trên primary cũ sau khi đã promote;
- Quorum/lease/fencing mất tính tin cậy hoặc epoch không đồng nhất;
- Candidate có mismatch hoặc transaction ACK thiếu ngoài giả định;
- Duplicate payment/order hoặc side effects bất nhất;
- Replica/CDC downstream tiếp tục lag hoặc apply lỗi;
- Client region còn route tới writer cũ;
- Backup/PITR không phục hồi được theo kế hoạch;
- Telemetry mất freshness hoặc coverage không đủ để xác nhận trạng thái.

Giữ **peak severity** và timeline theo policy. Hạ mức hiện tại chỉ sau khi các cổng dữ liệu và người dùng đạt, không chỉ vì failover automation trả success.

## 18. Diễn tập và postmortem không đổ lỗi

### 18.1. Sáu bài tabletop

**Bài tập A — Network partition nhưng primary vẫn ghi.** Một vùng không kết nối được, vùng khác vẫn giao dịch. Nhóm phải xác định quyền leader, quorum, fencing và tránh promote tạo split-brain.

**Bài tập B — Async standby thiếu commit đã ACK.** Candidate chỉ trễ một transaction nhưng đó là thanh toán trọng yếu. Nhóm đánh giá RPO, nguồn phục hồi, quyền chấp nhận trade-off và reconciliation.

**Bài tập C — DNS đã đổi nhưng worker cũ còn kết nối.** API trỏ primary mới, cron vẫn ghi node cũ. Nhóm inventory writers, xác minh fencing tại điểm commit và ngăn duplicate.

**Bài tập D — Hai nhánh có cùng key nhưng giá trị khác.** Nhóm bảo toàn cả hai nhánh, phân loại conflict và xây quy tắc merge theo nghiệp vụ; không dùng last-write-wins.

**Bài tập E — Failover automation và thao tác thủ công đồng thời.** Control plane có thể đã bầu leader trong khi operator đang promote node khác. Nhóm xử lý authority, decision log và cách tránh race.

**Bài tập F — Failback quá sớm.** Primary cũ trở lại nhưng timeline khác. Nhóm thiết kế rejoin, re-seed, replication và cổng planned switchover.

Đánh giá dựa trên **mức độ đúng của topology, consistency reasoning, fencing, RPO, quyền quyết định, bảo toàn dữ liệu và truyền thông**.

### 18.2. Câu hỏi postmortem

- Vì sao một đường mạng mất kết nối bị hiểu là primary đã dừng?
- Quorum/lease/epoch và fencing có được quan sát, kiểm thử và tài liệu hóa?
- Có writer nào ngoài database primary: job, worker, credential, proxy hoặc region?
- RPO được định nghĩa theo commit đã ACK hay chỉ replication lag?
- Candidate selection có xét timeline/lineage và business-critical transaction không?
- Client retry có idempotency và xử lý uncertain commit không?
- Có cách xác minh DNS/proxy/session cache sau chuyển vai trò?
- Quy trình failback/rejoin đã được diễn tập hay chỉ được viết trên giấy?
- Ai có quyền chấp nhận mất dữ liệu và trade-off availability/consistency?
- Thông tin giữa DBA, platform, network, app và business có cùng một timeline?
- Monitoring có phát hiện hai writer và commit ở nhánh cũ không?
- Có hành động cải tiến với owner, deadline và tiêu chí nghiệm thu?

Kết quả postmortem nên tạo cải tiến như fencing tests, topology inventory, leader-state alert, candidate lag/RPO dashboard, uncertain-commit reconciliation, idempotency coverage, client routing drills, backup/PITR tests và tabletop định kỳ. Không quy lỗi cho người trực khi hệ thống thiếu cơ chế fencing hoặc policy không rõ.

## 19. Checklist chọn failover an toàn

- [ ] Xác định **user impact, current/peak severity và hành trình trọng yếu**.
- [ ] Phân biệt **failover khẩn, planned switchover, restart/recovery và failback**.
- [ ] Có **topology và inventory** primary, candidate, quorum, lease, routes, writers, CDC và backup.
- [ ] Đã xác minh primary có thực sự dừng ghi hay chỉ không thể truy cập từ một path.
- [ ] Đã kiểm tra **quorum, leader identity, epoch/term/lease và fencing enforcement**.
- [ ] Không dùng DNS flip, pod stop hoặc ping timeout làm bằng chứng fencing.
- [ ] Đã xác minh candidate **lineage/timeline**, receive/write/flush/replay và capacity.
- [ ] Đã hiểu **sync/async/quorum commit semantics** đang hiệu lực lúc giao dịch được ACK.
- [ ] Đã xác định **commit ACK, uncertain commit, potential loss window và RPO**.
- [ ] Không dùng byte gap hoặc một LSN lớn hơn làm quyết định failover duy nhất.
- [ ] Có **approver, executor, verifier và decision log** đúng thẩm quyền.
- [ ] Nếu split-brain nghi ngờ, đã bảo toàn cả hai nhánh và ngăn writer không hợp lệ.
- [ ] Client, proxy, DNS, jobs và background workers có kế hoạch chuyển route đầy đủ.
- [ ] Retry có idempotency, giới hạn và đối soát trước khi chạy lại thao tác nhạy cảm.
- [ ] Sau promote đã xác minh **single writer, read/write journey, data invariants và downstream**.
- [ ] Đã reconciliation giao dịch đã ACK, payment/partner side effects và conflict theo nghiệp vụ.
- [ ] Old primary được cách ly hoặc rejoin đúng lineage, không tự cấp lại quyền ghi.
- [ ] Có **RPO/RTO, residual risk, recovery gates và re-escalation triggers** rõ ràng.
- [ ] Truyền thông phân biệt **đã xác nhận, có nguy cơ, chưa biết** và mốc cập nhật.
- [ ] Postmortem có owner/hạn cho fencing, monitoring, idempotency, rejoin và diễn tập.

**Ghi nhớ:** Failover chỉ an toàn khi đội biết **ai có quyền ghi, candidate chứa những commit nào, writer cũ đã bị fence chưa và dữ liệu nào cần reconciliation**. Khi không thể chứng minh một writer duy nhất, đừng để DNS hoặc thao tác promote tự quyết định nguồn chuẩn. Bảo toàn cả hai nhánh, hiểu RPO và transaction đã ACK, chuyển vai trò theo quyền, rồi xác nhận người dùng có thể đọc/ghi đúng trước khi tuyên bố incident đã phục hồi.
