# Availability như một security concern: Thiết kế hệ thống vẫn phục vụ đúng người khi có sự cố hoặc bị tấn công

Một nền tảng thanh toán không bị rò rỉ dữ liệu, không có giao dịch nào bị sửa trái phép, nhưng **khách hàng không thể hoàn tất thanh toán trong ba giờ** vì một endpoint tra cứu bị gửi quá nhiều request. Với người dùng và doanh nghiệp, hệ thống đã thất bại về **bảo mật tính sẵn sàng**. Tương tự, một dịch vụ y tế có dữ liệu mã hóa tốt nhưng không thể đọc hồ sơ trong tình huống khẩn cấp, hoặc một hệ thống xác thực bị quá tải khiến mọi dịch vụ phụ thuộc đều ngừng hoạt động, đều đặt ra vấn đề an toàn nghiêm trọng.

**Availability (tính sẵn sàng)** trong an toàn thông tin là khả năng các **chủ thể được phép** truy cập và sử dụng dịch vụ, dữ liệu hoặc chức năng **khi cần, trong giới hạn thời gian và chất lượng đã xác định**. Nó là thành phần **A** của bộ ba **Confidentiality – Integrity – Availability (CIA)**. Khác với cách hiểu “server còn chạy”, security availability còn xem xét **ai có thể làm dịch vụ mất khả dụng, mức ảnh hưởng khi bị lạm dụng, đường khôi phục có an toàn không và liệu hệ thống có giữ được các bất biến bảo mật trong lúc giảm cấp phục vụ hay không**.

Trong chương **Availability design** của module **Secure Design Principles**, bài **“Availability như một security concern”** hướng dẫn vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, giảm attack surface và xác định ranh giới tin cậy vào thiết kế chống gián đoạn. Đây là bài **thiết kế kiến trúc trước triển khai**: đặt mục tiêu phục vụ, lập bản đồ phụ thuộc, giới hạn tác động của tài nguyên dùng chung, lựa chọn cách degrade an toàn, kiểm thử tình huống lỗi và tấn công gây cạn kiệt tài nguyên.

**Mục tiêu học tập:** phân biệt availability với uptime thuần túy và reliability; lập threat model cho DoS và dependency failure; đặt SLI/SLO/RTO/RPO theo chức năng; thiết kế admission control, quota, backpressure, circuit breaker, retry và idempotency; quản lý lỗi IdP/PDP/KMS mà không fail-open; kiểm soát blast radius giữa tenant và vùng; lập kế hoạch backup/restore, fault-injection tests, ADR và checklist nghiệm thu.

## 1. Vì sao availability là thuộc tính bảo mật?

Một hệ thống an toàn cần bảo vệ **ba mục tiêu** liên quan nhưng không thay thế nhau:

| Thuộc tính | Câu hỏi trọng tâm | Ví dụ lỗi |
| --- | --- | --- |
| **Confidentiality** | Ai **không được** xem dữ liệu? | Người của tenant A đọc hợp đồng tenant B |
| **Integrity** | Ai **không được** sửa hoặc làm sai dữ liệu? | Worker ghi lại kết quả thanh toán sai |
| **Availability** | Ai **được phép** sử dụng chức năng khi cần? | Traffic lạm dụng khiến người mua hợp lệ không thanh toán được |

Một hành động gây mất availability có thể là **tấn công chủ ý**: network DDoS, request gây xử lý tốn kém, làm cạn connection pool, queue hoặc memory, gọi chức năng xuất báo cáo nhiều lần, khóa tài khoản hàng loạt, chiếm quyền điều khiển cấu hình rồi vô hiệu hóa dịch vụ. Nó cũng có thể là **lỗi không cố ý**: triển khai sai, hết hạn chứng chỉ, DNS lỗi, KMS ngừng phục vụ, migration khóa DB, worker retry liên tục hoặc capacity không đủ.

**Bảo mật không chỉ chống kẻ tấn công.** Một dependency failure có thể biến thành security incident khi ngăn người dùng hợp lệ thực hiện một chức năng thiết yếu; đồng thời kẻ tấn công có thể **cố tình kích hoạt các điều kiện lỗi** mà thiết kế chưa dự phòng.

### Availability phải mô tả “đúng người, đúng chức năng”

- API health trả `200` nhưng `POST /payments/confirm` luôn timeout: **liveness của process không phải availability của chức năng thanh toán**.
- Trả `200` kèm dữ liệu hóa đơn của tenant khác để giảm latency: đây **không phải đáp ứng availability chấp nhận được**, vì confidentiality bị phá.
- Tắt kiểm tra quyền khi PDP lỗi để giữ uptime: response có thể tăng, nhưng **security availability không cho phép hy sinh authorization một cách âm thầm**.
- Người dùng đang duyệt đơn nhưng hàng đợi kéo dài vô hạn: service không hoàn thành trong thời gian đã cam kết, dù không trả HTTP lỗi.

Do đó, availability cần tiêu chí **đúng chức năng, đủ thời hạn, đúng phạm vi và còn giữ các chính sách bảo vệ tối thiểu**.

## 2. Availability, reliability, resilience và recoverability

Những khái niệm này liên hệ chặt chẽ nhưng không đồng nghĩa:

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| **Availability** | Tỷ lệ thời gian hoặc yêu cầu mà chức năng được sử dụng trong phạm vi mục tiêu | 99,9% yêu cầu thanh toán hợp lệ hoàn tất đúng deadline |
| **Reliability** | Khả năng vận hành đúng và ổn định trong điều kiện xác định | Không lỗi thanh toán lặp hoặc crash trong quá trình xử lý |
| **Resilience** | Khả năng hấp thụ sự cố, hạn chế ảnh hưởng và tiếp tục/khôi phục | Một vùng hỏng nhưng các chức năng ưu tiên vẫn phục vụ |
| **Recoverability** | Khả năng đưa hệ thống và dữ liệu về trạng thái chấp nhận được sau sự cố | Phục hồi DB từ backup và replay có kiểm soát |
| **Security availability** | Availability dưới giả định actor có thể cố ý gây lỗi, vượt hạn mức hoặc chiếm một phần hệ thống | Tenant A không thể dùng quota của mình để làm tenant B mất chức năng thiết yếu |

Hệ thống có nhiều replica chưa chắc resilient nếu **tất cả cùng gọi một DB, IdP, DNS hoặc KMS duy nhất**. Hệ thống có backup chưa chắc recoverable nếu chưa thử restore, khóa giải mã backup đã mất hoặc quyền truy cập backup nằm cùng tài khoản bị ransomware chiếm.

### Đừng đánh đồng tăng số máy với bảo vệ DoS

Thêm replica có thể cải thiện khả năng chịu tải, nhưng nếu mỗi request từ client gây **100 truy vấn DB hoặc một thao tác ký KMS**, tăng replica đôi khi **khuếch đại tải lên điểm nghẽn chung**. Bảo vệ availability cần xem **cost của từng request qua toàn đường dữ liệu**, không chỉ số lượng web server.

## 3. Threat model: ai có thể làm hệ thống mất khả dụng?

Khi lập threat model, phân biệt khả năng của actor:

| Actor/sự cố | Khả năng | Rủi ro availability |
| --- | --- | --- |
| **Khách Internet chưa đăng nhập** | Gửi request tới endpoint công khai, có thể tạo nhiều kết nối từ một hoặc nhiều nguồn | Lụt edge, parser, login/search, cạn CPU/connection |
| **User đã đăng nhập** | Dùng quota hợp lệ nhưng có thể tự động hóa và thử input biên | Export/query nặng, chiếm worker, tenant noisy neighbor |
| **Tenant ác ý hoặc bị chiếm** | Tạo nhiều job, upload file, đặt lịch truy vấn đồng thời | Cạn shared DB/queue/object storage, ảnh hưởng tenant khác |
| **Service/worker bị chiếm** | Dùng chính credential, API và mạng có quyền của workload | Retry storm, chiếm pool, gửi sự kiện giả, tắt workload phụ thuộc |
| **Operator/CI bị lạm dụng** | Sửa config, scale, deploy, IAM, DNS hoặc policy | Mất dịch vụ trên diện rộng, phá khả năng khôi phục |
| **Dependency hỏng** | IdP, PDP, KMS, DB, broker, DNS, cloud hoặc vendor không sẵn sàng | Lỗi lan truyền theo sơ đồ phụ thuộc |
| **Sự cố tài nguyên** | AZ mất điện, disk đầy, network partition, clock skew | Failover sai, mất quorum, dữ liệu stale hoặc không thể ghi |
| **Ransomware/xóa dữ liệu** | Sửa/xóa dữ liệu/backup hoặc khóa key | Không phục hồi được dịch vụ dù frontend vẫn còn |

**Không giả định attacker có quyền vô hạn.** Ví dụ user Internet không mặc nhiên được thay DB config; compromised Pod có thể gọi API được cấp nhưng không mặc nhiên là cluster admin. Thiết kế phải nói rõ các **ranh giới tin cậy, quyền có thể bị lợi dụng và các thành phần dùng chung**.

### Các câu hỏi xuất phát từ security perspective

1. Có endpoint nào **không cần xác thực** nhưng gọi database/search/KMS với cost cao không?
2. Một user có thể tạo bao nhiêu request/job/file, **mỗi đơn vị tốn tài nguyên gì**, và ai trả chi phí?
3. Nếu một tenant chiếm toàn bộ worker hoặc connection pool, tenant khác có bị chặn không?
4. Retry của client/service có làm lỗi lan rộng khi một dependency chậm?
5. Có thể làm authentication/authorization không sẵn sàng để ép service **fail-open** không?
6. Có một người hoặc một credential có thể xóa dữ liệu và bản backup độc lập không?
7. Một quyết định failover có thể đọc dữ liệu stale, bỏ kiểm tra quyền hoặc xử lý thanh toán hai lần không?
8. Trong chế độ giảm cấp, **chức năng nào phải dừng**, chức năng nào có thể tiếp tục mà vẫn bảo vệ CIA?

## 4. Các security invariants của availability design

Đặt bất biến **có thể kiểm thử**, không chỉ mong muốn chung “dịch vụ luôn online”:

> **AV-01 — Legitimate service:** Request hợp lệ của các nhóm người dùng quan trọng vẫn có cơ hội được phục vụ trong giới hạn SLO đã định khi chịu loại tải/sự cố nằm trong threat model.

> **AV-02 — Resource bounds:** Input, request, job và connection được giới hạn bằng **bytes, thời gian, độ phức tạp hoặc số lượng đồng thời** phù hợp; một caller không chiếm tài nguyên vô hạn.

> **AV-03 — Tenant isolation:** Quota, concurrency và quyền truy cập tài nguyên dùng chung ngăn một tenant cố ý hoặc vô tình làm mất dịch vụ của tenant khác vượt ngưỡng đã chấp nhận.

> **AV-04 — Bounded retries:** Timeout và retry có giới hạn, backoff và jitter; không nhân bội tải lên dependency đang lỗi.

> **AV-05 — No unauthorized effects during outage:** Khi IdP/PDP/KMS hoặc nguồn thuộc tính thiết yếu lỗi, service không dùng nhánh quyền rộng, không trả dữ liệu trái scope và không tạo side effect chưa được phép.

> **AV-06 — Consistent critical operations:** Retry, redelivery, failover và concurrent worker không thực hiện thanh toán/đặt chỗ/xuất dữ liệu nhạy cảm lặp ngoài quy tắc nghiệp vụ.

> **AV-07 — Failure containment:** Lỗi của một request, dependency, tenant hoặc failure domain không tự lan sang toàn hệ thống do pool, queue hoặc retry dùng chung không kiểm soát.

> **AV-08 — Recovery evidence:** Dữ liệu, cấu hình và credential phục hồi được theo RTO/RPO đã duyệt; backup có tính toàn vẹn, quyền độc lập và restore test định kỳ.

> **AV-09 — Observable degradation:** Hệ thống đo được độ trễ, tỷ lệ thành công, backlog, lỗi admission và khả năng phục vụ **trải nghiệm quan trọng**, không chỉ health của process.

> **AV-10 — Protected control plane:** Việc scale, thay routing, feature flag, limit, IAM và failover được kiểm soát; một actor ít quyền không được vô hiệu hóa mọi lớp bảo vệ.

> **AV-11 — Data consistency under degradation:** Failover/cache/read-only mode không mặc nhiên cho đọc dữ liệu sai tenant, chấp nhận grant đã thu hồi vô hạn hoặc ghi dữ liệu bằng trạng thái không còn hợp lệ.

> **AV-12 — Graceful, policy-defined degradation:** Khi cạn tài nguyên, hệ thống ưu tiên chức năng thiết yếu, từ chối/hoãn phần ít quan trọng theo quy tắc; không tự tắt authentication hay audit bắt buộc.

Mỗi bất biến cần **owner, điều kiện áp dụng, cách quan sát và negative/fault test cụ thể**. Ví dụ AV-03 phải đo latency/error của tenant B khi tenant A phát tải trong môi trường được phép; AV-05 cần kiểm tra cả DB/queue/email/payment side effect, không chỉ HTTP status.

## 5. Vẽ Data Flow Diagram và dependency graph của một luồng quan trọng

Ví dụ hệ thống đặt hàng nhiều tenant:

```mermaid
flowchart TD
    USER["Khách hàng / request"] --> EDGE["CDN / WAF / edge admission"]
    EDGE --> API["Order API / authentication + authorization"]
    API --> IDENT["IdP / token verifier / PDP"]
    API --> DB[("Order DB / connection pool")]
    API --> REG["Trusted job registry"]
    REG --> BROKER["Message broker / bounded queue"]
    BROKER --> WORKER["Payment worker / concurrency limit"]
    WORKER --> PAYMENT["Payment provider"]
    WORKER --> DB
    API --> CACHE[("Scoped cache")]
    API --> KMS["KMS / secrets for protected data"]
    EDGE --> STATIC["Public/static content"]
    OBS["Monitoring / control plane"] -.-> API
    OBS -.-> WORKER
```

### Hai lớp bản đồ phải tách

**Data-flow graph** cho biết dữ liệu và quyền đi qua đâu: request, token, queue, DB, file, cache, output. **Dependency/failure graph** cho biết **mất thành phần nào làm chức năng nào ngừng**. Một Redis cache có thể là tối ưu tùy chọn đối với trang sản phẩm nhưng là dependency bắt buộc của rate limiter phân tán; thiếu Redis có thể không làm API hỏng ngay nhưng khiến **giới hạn tải bị vô hiệu**, biến lỗi thành một con đường DoS.

### Bảng phụ thuộc theo chức năng

| Chức năng | Dependencies thiết yếu | Có thể degrade thế nào? | Điều không được làm |
| --- | --- | --- | --- |
| Xem trang public | CDN/static, một phần catalog | Dùng nội dung cache đã phân loại public còn hiệu lực | Trả cache dữ liệu riêng của user khác |
| Xem đơn hàng riêng tư | Identity, permission, scoped data | Báo tạm không khả dụng hoặc dùng grant còn hiệu lực theo policy | Bỏ authz hoặc dùng tenant mặc định |
| Tạo yêu cầu thanh toán | Authn/authz, order DB, payment intent | Giữ request ở trạng thái chờ, không charge khi chưa đủ điều kiện | Charge hai lần hoặc tạo payment không ghi nhận |
| Xuất báo cáo | Policy, DB, worker, private storage | Queue có giới hạn, ưu tiên thấp hơn checkout | Chuyển sang public bucket khi private store lỗi |
| Gửi email thông báo | Bounded queue, mail provider | Retry có hạn, DLQ/quarantine và alert | Retry vô hạn hoặc gửi sai người nhận |
| Khôi phục sau sự cố | Backup, key, DNS/route, IAM, nhân sự vận hành | Có thể đọc-only nếu dữ liệu được kiểm chứng | Restore từ bản không xác minh hoặc mở mọi quyền |

**Câu hỏi thiết kế:** ở mỗi cạnh, nếu dependency **chậm 10 lần, trả lỗi 50%, mất toàn bộ hoặc phản hồi stale**, dịch vụ caller làm gì, và có ảnh hưởng đến bảo mật quyền/data không? Viết những giả định này thành **failure contract**, không đợi tới incident mới quyết định.

## 6. Xác định mục tiêu: SLI, SLO, SLA, error budget, RTO và RPO

Không thể bảo vệ một mục tiêu availability mơ hồ. Trước khi chọn nhiều vùng, HPA hay CDN, cần xác định **chức năng quan trọng và mức gián đoạn có thể chấp nhận**.

| Thuật ngữ | Nghĩa | Ví dụ áp dụng |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Thước đo quan sát chất lượng phục vụ | Tỷ lệ xác nhận thanh toán hợp lệ hoàn tất trong 2 giây, không lỗi nghiệp vụ/hệ thống |
| **SLO (Service Level Objective)** | Mục tiêu nội bộ cho SLI trong một khoảng | 99,9% eligible payment confirmations đạt SLI trong 30 ngày |
| **SLA (Service Level Agreement)** | Cam kết theo hợp đồng với các bên liên quan, có thể gồm trách nhiệm hoặc chế tài | Cam kết khả dụng và cách xử lý khi vi phạm |
| **Error budget** | Phần chất lượng/gián đoạn cho phép theo SLO | Với SLO 99,9%, tối đa 0,1% eligible requests có thể không đạt SLI trong cửa sổ |
| **RTO (Recovery Time Objective)** | Mục tiêu thời gian tối đa để phục hồi chức năng sau sự cố theo kịch bản | Khôi phục thanh toán trong phạm vi RTO đã duyệt |
| **RPO (Recovery Point Objective)** | Mục tiêu mức mất dữ liệu theo thời gian khi phục hồi | Đơn hàng có thể mất dữ liệu tối đa theo mức đã thỏa thuận |
| **MTTD/MTTR** | Đo thời gian phát hiện/khôi phục thực tế | Phát hiện lỗi payment trong vài phút, theo dõi thời gian khắc phục |

**Ví dụ số học:** nếu một SLO dựa trên thời gian là 99,9% trong **30 ngày** và mọi phút có trọng số ngang nhau, ngân sách downtime tương đương khoảng **43,2 phút**. Nếu SLO dựa trên **số request hợp lệ**, error budget là tỷ lệ request không đạt, **không tự quy đổi sang phút** khi lưu lượng không đều. Đừng trình bày một số uptime duy nhất như bảo đảm toàn bộ các action.

### Chọn SLI không che mất tấn công

Đo `GET /health = 200` không biết người mua có thanh toán được không. Với availability mang tính bảo mật, cân nhắc:

- **Request-based success:** eligible request có được xử lý đúng, đúng tenant/quyền và trước deadline?
- **Journey-based success:** người dùng có hoàn tất đăng nhập → chọn hàng → thanh toán hay không?
- **Tail latency:** p95/p99, không chỉ trung bình; request hợp lệ bị starvation có thể bị che bởi nhiều request nhanh.
- **Per-tenant/per-tier:** một nhóm khách hàng bị DoS có thể biến mất trong số đo gộp.
- **Queue lag và tuổi job:** API chấp nhận `202` nhưng job không xử lý trong thời gian cam kết thì journey chưa đạt.
- **Correctness của side effect:** không coi giao dịch bị charge lặp nhưng trả nhanh là successful.

**Ngăn thao túng SLI:** không loại mọi request bị rate limit khỏi mẫu chỉ để tỷ lệ thành công đẹp hơn. Cần định nghĩa **eligible traffic** rõ, tách traffic được xác định lạm dụng khỏi người dùng hợp lệ và có chỉ số riêng cho **false-positive denial**. Có thể tách **SLI an toàn edge**, **SLI API** và **SLI hành trình người dùng**.

### SLO khác RTO/RPO

SLO mô tả chất lượng **trong một cửa sổ**; RTO/RPO mô tả **mục tiêu phục hồi sau sự cố**. Hệ thống có SLO cao nhưng backup không thể restore vẫn có rủi ro thảm họa. Ngược lại, backup chuẩn nhưng RTO nhiều ngày không phù hợp với một đường thanh toán có cam kết phục vụ trong giờ.

**RPO gần zero** cho giao dịch tài chính đòi hỏi kiến trúc lưu dữ liệu/đối soát phù hợp; một backup mỗi ngày không thể tự đáp ứng. Không chọn RTO/RPO vì “nghe an toàn”; xác định từ **tác động nghiệp vụ, loại dữ liệu, nghĩa vụ và bài kiểm tra phục hồi thực tế**.

## 7. Failure domains, single points of failure và blast radius

Một hệ thống HA phải xem các tài nguyên **chia sẻ**: nếu hai replica cùng dùng một DB, một khóa KMS, một IAM role, một network segment hoặc một cấu hình lỗi, chúng có thể hỏng cùng nhau.

### Các failure domains thường gặp

| Miền sự cố | Ví dụ | Cách giảm ảnh hưởng |
| --- | --- | --- |
| **Process/container** | Memory leak, crash | Bounded resource, health/restart, nhiều replica phù hợp |
| **Node/host** | Disk/CPU/network lỗi | Scheduling phân tán, giới hạn noisy neighbor, node capacity |
| **Availability Zone** | Mất nguồn điện/mạng cục bộ | Replica & data quorum/replication phù hợp nhiều AZ |
| **Region** | Sự cố region lớn | Multi-region khi RTO/RPO và chi phí yêu cầu; DR runbook |
| **Shared data plane** | DB, broker, Redis hoặc KMS bị nghẽn | Quota, pool isolation, HA và backpressure |
| **Control plane** | IAM, CI/CD, DNS, config rollout sai | Tách quyền, staged rollout, rollback, break-glass có kiểm soát |
| **External provider** | Payment/email/vendor timeout | Hợp đồng timeout/retry, trạng thái Pending, reconciliation |
| **Logical shared dependency** | Một thư viện/config lỗi trên mọi replica | Canary, version pinning, independent failure testing |

### Không có một lựa chọn multi-region đúng cho mọi bài toán

Hai vùng có thể tăng khả năng phục vụ nhưng cũng tạo rủi ro:

- **Split-brain:** cả hai vùng nghĩ mình có quyền ghi, dẫn đến duplicate charge hoặc ghi trạng thái mâu thuẫn.
- **Replication lag:** vùng dự phòng trả dữ liệu/role đã bị thu hồi hoặc order chưa đồng bộ.
- **Quorum loss:** thiết kế ưu tiên consistency có thể phải dừng ghi khi thiếu quorum; đây có thể là lựa chọn đúng để bảo vệ integrity.
- **Common-mode failure:** deploy config xấu hoặc IAM deny chung vẫn hỏng cả hai vùng.
- **Chi phí và độ phức tạp:** DNS/routing failover, khóa, audit, monitoring và restore đều phải thử.

**Không nên “ưu tiên availability” bằng cách cho hai vùng ghi độc lập vào một tài nguyên tài chính mà không có cơ chế ngăn xung đột.** Availability là một mục tiêu trong CIA; thiết kế phải xác định thao tác nào chấp nhận dữ liệu stale, thao tác nào cần consistency mạnh.

### Dependency budget

Với mỗi đường quan trọng, ghi **số hop, timeout, fan-out, giới hạn đồng thời và criticality**. Một API gọi tuần tự năm service với mỗi service timeout 10 giây có thể khiến hành trình người dùng kéo dài ngoài SLO. Đặt **deadline tổng** cho request, phân bổ timeout theo thời gian còn lại và hủy việc không còn hữu ích nếu có thể.

## 8. Edge protection và DDoS: giảm lưu lượng tới tài nguyên đắt

Ở lớp Internet, volumetric DDoS có thể làm cạn băng thông hoặc khả năng xử lý của edge/network trước khi application logic được gọi. Các biện pháp **CDN, Anycast, upstream DDoS mitigation, WAF, network filtering và autoscaling có giới hạn** có thể giảm tải, nhưng cần phối hợp với kiểm soát ở application.

### Phân biệt lớp bảo vệ

| Lớp | Mục đích | Không tự giải quyết |
| --- | --- | --- |
| **Upstream/network DDoS mitigation** | Giảm flood băng thông/gói ở edge | Truy vấn hợp lệ nhưng tốn DB CPU |
| **CDN/cache public** | Trả nội dung public mà không chạm origin | Endpoint cá nhân hóa, ghi giao dịch, cache nhầm tenant |
| **WAF/request validation** | Chặn mẫu input không hợp lệ hoặc đã xác định bất thường | Quy tắc nghiệp vụ, quota theo user/tenant |
| **Rate limiting** | Giới hạn tốc độ theo khóa nhận dạng có ý nghĩa | Một actor dùng nhiều IP hoặc request rất khác chi phí |
| **Concurrency/admission control** | Giới hạn công việc đang chiếm tài nguyên | Tải tồn đọng chưa được xếp hàng/điều phối |
| **Cost-aware quota** | Tính chi phí request theo loại truy vấn/job | Đầu vào mới chưa được mô hình hoặc work amplification |

### Tránh chỉ dùng IP làm danh tính

IP có thể thay đổi, được dùng chung sau NAT hoặc đến từ proxy; attacker có thể sử dụng nhiều nguồn trong threat model. Một giới hạn `100 req/min/IP` có thể **chặn cả nhiều user hợp lệ** tại cùng tổ chức và không ngăn actor đã đăng nhập dùng nhiều phiên.

Nên phối hợp khóa phù hợp: **IP/ASN hoặc tín hiệu edge**, **verified principal**, **tenant**, **API key hoặc workload identity riêng**, **endpoint/action**, **độ tốn kém** và **trạng thái danh tính**. Không dùng tenant ID tự khai trong header làm nguồn duy nhất cho quota; attacker có thể chuyển sang khóa của tenant khác.

### Một rate limiter tốt vẫn cần thất bại an toàn

Giả sử limiter dùng Redis nhưng Redis không sẵn sàng. Chọn `allow all` có thể làm origin bị flood; chọn `deny all` có thể làm mất cả nhu cầu hợp lệ. Cần **failure policy theo endpoint**: quota local bảo thủ, edge limit bổ sung, giảm tải ở đường đắt, hoặc tạm hoãn action nhạy cảm, với capacity và scope rõ. Không âm thầm **tắt authorization** để “cứu” tỷ lệ response.

## 9. Application-layer DoS: chi phí thực của một request

Một request nhỏ không có nghĩa xử lý rẻ. Nguy cơ có thể nằm ở:

- `GET /search?q=...` có query planner tệ hoặc wildcard scan toàn bộ.
- `POST /exports` tạo nhiều report hàng triệu dòng, ghi file lớn.
- Upload ảnh/file nén có **uncompressed size** hoặc nesting depth quá lớn.
- GraphQL query có nhiều cấp quan hệ/fan-out hoặc resolver gây N+1.
- Endpoint xác minh chữ ký/KMS trên mỗi request chưa được admission control.
- `POST /login` dùng password hashing tốn CPU và có thể bị lạm dụng.
- Webhook/event lặp tạo job, callback, audit và thông báo dây chuyền.
- Payload hợp lệ nhưng số lượng item rất lớn làm memory/CPU tăng không tuyến tính.

### Bounded parsing và cost-aware validation

Một thiết kế cần giới hạn ở các điểm phù hợp:

| Tài nguyên/đầu vào | Ví dụ giới hạn | Điều phải kiểm thử |
| --- | --- | --- |
| Request body | Bytes tối đa theo endpoint | Không parse toàn bộ trước khi áp size limit |
| JSON/XML/Protobuf | Depth, field count, array length, decoder timeout | Không stack/memory exhaustion |
| File/archive | Compressed và uncompressed bytes, số file, nesting | Không zip bomb trong môi trường test |
| Search/GraphQL | Query complexity, depth, rows/joins/cost budget | Request chi phí cao bị từ chối/giới hạn |
| Export | Concurrent jobs, rows, bytes, thời hạn xử lý | Tenant không tạo vô hạn report |
| Authentication | Rate/concurrency theo nguồn và account, bảo vệ chống enumeration | Không gây account lockout diện rộng trái chính sách |
| External calls | Fan-out, deadline, circuit breaker | Không giữ thread/socket chờ vô hạn |

**Đặt limit trước thao tác đắt.** Một endpoint kiểm tra `body.length` sau khi đã giải nén và parse toàn bộ không ngăn được cạn memory ở chính bước đó. Khi input quá giới hạn, trả lỗi phù hợp mà **không làm đổ process hoặc ghi side effect nửa chừng**.

### Cẩn trọng với bảo vệ gây hại user

Account lockout cứng sau vài login sai có thể bị kẻ tấn công lạm dụng để khóa tài khoản nạn nhân. Cân nhắc adaptive throttling, step-up và rate theo nhiều tín hiệu, đồng thời có **lối khôi phục tài khoản không làm suy yếu authentication**. CAPTCHA hoặc challenge tự động cũng có false positives và tác động accessibility; cần test người dùng hợp lệ trong mạng dùng chung.

## 10. Admission control, backpressure, load shedding và ưu tiên công việc

**Admission control** quyết định có nhận một công việc mới không dựa trên capacity/scope. **Backpressure** khiến upstream giảm tốc khi downstream chưa xử lý kịp. **Load shedding** chủ động từ chối/hoãn tải ít quan trọng để bảo vệ những hành trình thiết yếu. Chúng giúp ngăn một điểm nghẽn biến thành lỗi toàn hệ thống.

### Ví dụ chính sách ưu tiên

| Tác vụ | Mức ưu tiên trong khủng hoảng | Cách xử lý khi quá tải |
| --- | --- | --- |
| Hoàn tất giao dịch thanh toán hợp lệ đã xác nhận | Cao, cần giữ integrity | Dành capacity/budget; giữ trạng thái `PENDING` khi provider chậm |
| Xác thực và đọc thông tin thiết yếu | Cao theo yêu cầu sản phẩm | Rate/concurrency bảo vệ IdP, không trả private data nếu không verify |
| Xem catalog public | Trung bình | CDN/cache public hoặc response giảm chi tiết |
| Xuất báo cáo hàng loạt | Thấp hơn checkout | Queue có quota, giới hạn concurrent jobs hoặc `429/503` |
| Reindex/search analytics | Có thể trì hoãn | Pause và replay khi hệ thống phục hồi |
| Debug/telemetry không thiết yếu | Không chiếm đường xử lý chính | Bounded buffer/sampling theo chính sách, bảo vệ audit bắt buộc |

### Bounded queue: không phải mọi request đều được nhận

Nếu producer tạo 1.000 job/giây nhưng worker chỉ xử lý 100 job/giây, backlog tăng **900 job/giây**. Sau một giờ, sẽ có 3.240.000 job tồn đọng nếu không có giới hạn/hủy/thải loại; thời gian chờ thực tế có thể vượt SLO rất xa. Cần xác định **queue capacity, age budget, per-tenant quota, deadline và chính sách từ chối khi đầy**.

### Example: scoped admission policy (TypeScript pseudocode)

```ts
type Admission = { kind: "ACCEPT" } |
  { kind: "REJECT"; status: 403 | 429 | 503; retryAfterSeconds?: number };

async function admitExport(
  ctx: VerifiedTenantContext,
  request: ExportRequest
): Promise<Admission> {
  // VerifiedTenantContext phải được cấp bởi authentication/membership boundary.
  const decision = await policy.authorize({
    subject: ctx.principalId,
    tenant: ctx.tenantId,
    action: "report.export",
    resource: request.reportId
  });
  if (decision.kind !== "PERMIT") {
    return { kind: "REJECT", status: decision.kind === "DENY" ? 403 : 503 };
  }
  // checkAndReserve cần atomically thực thi quota/capacity,
  // không phải GET counter rồi INCR ở hai lệnh rời.
  const reserved = await capacity.checkAndReserve({
    tenantId: ctx.tenantId,
    action: "report.export",
    estimatedCost: request.estimatedCost,
    deadline: request.deadline
  });
  if (!reserved) return { kind: "REJECT", status: 429, retryAfterSeconds: 30 };
  return { kind: "ACCEPT" };
}
```

**Ví dụ này chỉ mô tả một bước**, chưa tạo job và chưa giải phóng reservation khi lỗi. Triển khai thực tế cần gắn **reservation, transaction/outbox, job registry, expiry/cleanup và idempotency**; exception từ PDP/capacity phải được xử lý theo hướng không tạo job chưa được phép. Ứng dụng cần phân biệt `401/403`, `429` và `503` theo contract, đồng thời không để error response tiết lộ tài nguyên nhạy cảm.

### Không dùng một hàng đợi vô hạn để che outage

Queue giúp tách producer và consumer, nhưng một queue đầy hoặc chứa job đã hết deadline có thể làm recovery lâu hơn. Hãy đo **oldest age, throughput, per-tenant backlog, retry/dead-letter rate và time-to-completion**. Nếu một job không còn hữu ích, xử lý **expiry/cancel có kiểm soát** thay vì thực thi muộn một hành động sai thời điểm.

## 11. Timeouts, deadlines, bulkheads và circuit breakers

Một service có thể hỏng dây chuyền dù chỉ **một dependency chậm** nếu các request giữ connection/thread hoặc memory quá lâu. Cần thiết kế **ngân sách tài nguyên và thời gian xuyên suốt request**.

### Timeout là một giới hạn, deadline là một hợp đồng end-to-end

Nếu request có deadline tổng 2 giây, API không nên gọi lần lượt identity 2 giây, database 2 giây rồi payment 2 giây. Nên phân bổ thời gian cho các bước, truyền **remaining deadline** tới downstream và dừng công việc không còn ý nghĩa khi hết hạn; điều này không đồng nghĩa mọi side effect đã được hủy.

| Kỹ thuật | Chặn lỗi gì? | Lưu ý bảo mật/đúng đắn |
| --- | --- | --- |
| **Request deadline** | Tác vụ kéo dài quá thời hạn phục vụ | Deadline hết không chứng minh một charge chưa xảy ra |
| **Connection/read timeout** | Tài nguyên bị giữ vô thời hạn | Timeout quá thấp gây retry dư và false failures |
| **Circuit breaker** | Liên tục gọi dependency đang lỗi, tạo cascading failures | Mở circuit không tự cấp quyền hoặc trả dữ liệu private stale |
| **Bulkhead** | Một nhóm request dùng hết toàn bộ thread/pool | Chia pool theo tính quan trọng, tenant hoặc workload |
| **Concurrency limiter** | Quá nhiều công việc đang chạy ở một điểm nghẽn | Cần atomic bounds và fairness |
| **Queue bound** | Công việc chờ vô hạn khi downstream chậm | Có chính sách reject, expiry và retry |
| **Load shedding** | Tất cả request cùng chịu lỗi khi quá tải | Ưu tiên theo chính sách, tránh starvation của nhóm ít quyền |

### Circuit breaker không phải “làm cho dependency khỏe”

Trong trạng thái `OPEN`, một circuit breaker không gọi dependency nữa, thường trả lỗi nhanh hoặc fallback **đã được phê duyệt**. Trong `HALF_OPEN`, nó kiểm tra phục hồi bằng lượng request nhỏ. Nhưng:

- Nếu **PDP là dependency**, không được `OPEN → PERMIT` để giữ response success.
- Nếu **payment provider bị chậm**, có thể giữ giao dịch `PENDING` và dùng reconciliation khi provider phục hồi, không gửi charge mới không kiểm soát.
- Nếu **recommendation service lỗi**, có thể ẩn mục gợi ý trên trang, vì chức năng này không bảo vệ quyền hoặc tiền.
- Nếu **Redis cache lỗi**, không chuyển sang truy vấn DB toàn bảng với đồng thời không giới hạn.

### Bulkhead theo nhóm rủi ro

Một pool chung cho `GET /catalog`, `POST /checkout` và `POST /exports` dễ bị export job chiếm hết. Bulkhead có thể tách quota, worker pool, DB connections hoặc queue partitions theo **criticality và tenant**, để tải không thiết yếu không làm mất đường quan trọng. Tuy nhiên, phân tách quá nhỏ có thể gây lãng phí capacity và tăng độ phức tạp; cần đo tải và tình huống failover.

## 12. Retry storms, exponential backoff, jitter và request amplification

Retry là công cụ tăng availability trước lỗi **tạm thời**, nhưng cũng có thể tự tạo DoS. Giả sử API A retry ba lần, gọi B; B retry ba lần khi gọi C; khi C lỗi, mỗi request A có thể gây nhiều lời gọi C hơn dự kiến. Khi hàng nghìn client cùng retry ngay lập tức, sự cố kéo dài hơn.

### Quy tắc retry an toàn

1. **Retry chỉ lỗi tạm thời và operation có chính sách retry rõ**; validation/authorization Deny không phải lý do để retry liên tục.
2. Đặt **retry budget** cho toàn request/workflow, không mỗi hop tự retry vô hạn.
3. Dùng **exponential backoff có jitter**, deadline tổng và giới hạn số lần.
4. Tôn trọng tín hiệu backpressure như `Retry-After` khi đáng tin và phù hợp.
5. Hạn chế **retry khi tải cao**; đặc biệt tránh retry đồng loạt khi một cluster vừa phục hồi.
6. Dùng **idempotency key** và kiểm tra trạng thái ở nguồn có thẩm quyền cho thao tác có side effect.
7. Nếu outcome chưa rõ, **query/reconcile trước khi thử tạo action mới**; lỗi mạng không chứng minh downstream chưa xử lý.

### Mã giả retry với ngân sách

```ts
type RetryDecision = "RETRY" | "STOP";

async function boundedRetry<T>(
  operation: () => Promise<T>,
  isTransient: (error: unknown) => boolean,
  deadlineMs: number,
  maxAttempts = 3
): Promise<T> {
  let lastError: unknown;
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    if (clock.nowMs() >= deadlineMs) break;
    try {
      // operation cần nhận deadline/cancellation trong implementation thật.
      return await operation();
    } catch (error) {
      lastError = error;
      if (!isTransient(error)) throw error;
      const baseMs = Math.min(1000, 100 * (2 ** attempt));
      const jitterMs = random.uniform(0, baseMs);
      const remainingMs = Math.max(0, deadlineMs - clock.nowMs());
      if (attempt + 1 >= maxAttempts || remainingMs <= jitterMs) break;
      await clock.sleepMs(jitterMs);
    }
  }
  throw lastError ?? new Error("DEADLINE_EXPIRED");
}
```

Đây là **pseudocode giải thích thuật toán**; `clock` và `random` là abstractions giả định. Môi trường production cần truyền deadline/cancel đúng xuống network client, telemetry và các thư viện; random jitter không liên quan tới tạo secret mật mã. **Không dùng retry chung này để gửi lại một lệnh charge thiếu idempotency và kiểm soát outcome**.

### Idempotency bảo vệ integrity và availability đồng thời

Khi response bị timeout, phía client không biết downstream đã ghi DB hoặc gọi provider hay chưa. Nếu retry tạo payment mới, service có thể charge hai lần, kéo theo refund/manual recovery và gián đoạn. Một hợp đồng idempotency cần ràng buộc **actor/tenant, operation, resource, payload hash/amount/currency, key, thời hạn và kết quả đã commit**; cùng key nhưng payload khác phải bị từ chối theo policy.

**Exactly-once end-to-end thường không thể chỉ dựa vào broker.** Một consumer có thể nhận message lặp; idempotency phải áp tại **điểm side effect cuối**, kể cả external payment provider nếu hỗ trợ. Khi provider không hỗ trợ, thiết kế cần reconciliation/deduplication và phương án xử lý outcome chưa rõ.

## 13. Async queue, DLQ và bão job: chặn lan truyền tải

Queue làm mượt peak traffic nhưng không tạo năng lực xử lý vô hạn. Một hệ thống bị DoS qua queue khi producer tạo job nhanh hơn worker xử lý, khi message lỗi tự retry không giới hạn hoặc một job tốn quá nhiều tài nguyên.

### Thiết kế queue theo hợp đồng bảo mật

| Thành phần | Điều kiện cần có | Khi sai sẽ xảy ra |
| --- | --- | --- |
| **Producer ACL** | Chỉ workload có quyền được tạo loại job tương ứng | User/service có thể spam job đặc quyền |
| **Trusted job registry** | Tenant, action, resource, trạng thái, grant, idempotency | Message tự khai `approved=true` trở thành authority |
| **Queue capacity** | Bounded messages/bytes/oldest age, theo priority/tenant | Backlog vô hạn, phục hồi mất hàng ngày |
| **Consumer concurrency** | Bounded worker slots, DB pool và rate external calls | Mỗi replica tạo bão lên DB/provider |
| **Retry/dead-letter** | Retry budget, delay, DLQ có owner, TTL và replay control | Poison message kẹt vô hạn hoặc dữ liệu nhạy cảm bị copy |
| **Exactly-once business effect** | Dedupe/idempotent commit, reconciliation | Payment/email/export lặp do redelivery |
| **Cancellation/expiry** | Job hết hạn không tự chạy side effect nguy hiểm | Xử lý đơn/cấp quyền đã không còn hiệu lực |

### Một poison message là một tình huống availability

Nếu worker crash khi deserialize một event, broker redeliver ngay lập tức, hệ thống có thể liên tục restart và không xử lý job hợp lệ phía sau. Cần **bounded parser, retry có phân loại, DLQ/quarantine và alert**, tránh yêu cầu admin sửa thủ công cả queue mà không có bằng chứng. DLQ chứa dữ liệu nhạy cảm cần ACL/retention đúng, không mặc nhiên mở cho mọi người vận hành.

### Tách queue theo nhóm ưu tiên hoặc failure domain

Nên xem xét tách đường `checkout-confirm` và `bulk-export`, bởi bulk job có thể bão đồng thời. Có thể dùng hàng đợi riêng hoặc scheduler có fairness, nhưng không phải cứ có nhiều queue là an toàn: nếu tất cả dùng **một DB pool, KMS quota hoặc vendor rate limit**, điểm nghẽn chung vẫn tồn tại.

### Xử lý backlog sau sự cố

Khi hệ thống phục hồi, **không xả toàn bộ job cũ đồng thời**. Cần rate-limited drain, ưu tiên theo deadline/giá trị nghiệp vụ, lọc job hết hạn, recheck authorization nếu cần và giám sát tải dependency. Với action không thể đảo ngược, replay phải có quy trình review và khả năng dừng khi phát hiện kết quả mâu thuẫn.

## 14. Multi-tenant availability: chống noisy neighbor và cạn shared quota

Trong SaaS, một tenant có thể tiêu thụ shared CPU, DB connections, cache, queue, storage operations hoặc downstream API quota tới mức tenant khác không sử dụng được chức năng thiết yếu. Điều này có thể xảy ra **dù mọi request của tenant đó đều được xác thực**.

### Tenant-aware budget

| Tài nguyên | Quota/fairness có thể áp | Điều cần kiểm chứng |
| --- | --- | --- |
| API request cost | Token bucket hoặc weighted cost theo action | Tenant không vượt cost budget nhờ đổi endpoint |
| DB connections/query slots | Pool/worker giới hạn, query deadlines | Export không giữ toàn bộ DB connections |
| Search | Query cost, depth, CPU slots, top-k budget | Tenant A không làm query B bị starvation |
| Async jobs | Per-tenant active/queued jobs, age | Job A không chiếm hết worker |
| Object storage | Bytes/số object/egress theo nhiệm vụ | Upload lớn không gây disk/transaction exhaustion |
| KMS/STS/identity | Token issuance và decrypt call budget | Một service không làm hết quota danh tính cho toàn sản phẩm |
| Notifications | Per-tenant/provider send limits | Một campaign không chặn email an ninh quan trọng |

### Fairness khác equal partition

Mọi tenant không nhất thiết nhận quota bằng nhau: hợp đồng, tier, SLO và nhu cầu khác nhau. Tuy vậy, **một workload được phép cao không nên ngầm giữ quyền chiếm vô hạn tài nguyên**. Có thể kết hợp **minimum reserved capacity** cho nhóm ưu tiên, **shared spare capacity** khi rảnh và giới hạn trần theo tenant.

### Quyền và quota phải dùng cùng scope đáng tin

Nếu quota key là `request.body.tenantId`, actor ác ý có thể gửi ID tenant B để làm B mất ngân sách. Phải lấy tenant/principal từ **verified context** và kiểm tra resource ownership. Đối với multi-tenant worker, không giữ `currentTenant` trong singleton hoặc connection pool xuyên job; ngoài rò dữ liệu, việc lẫn context còn có thể khiến **khôi phục sự cố sai tenant**.

### Kiểm thử noisy neighbor

Trong môi trường kiểm thử có giới hạn, tạo tải đồng thời cho tenant A ở các action đắt trong khi tenant B gửi hành trình quan trọng. Đo **success, p95/p99, queue age và fairness** riêng của B. Test phải có cả **ca dương** (A được dùng quota hợp lệ) và **ca âm** (A vượt quota không làm B vượt error budget đã định).

## 15. Availability của authentication, authorization và KMS

Những dịch vụ bảo mật thường nằm trên đường quan trọng. Nếu IdP, PDP, JWKS, STS hoặc KMS hỏng, một lựa chọn “giữ uptime bằng mọi giá” dễ biến thành **fail-open**, gây sự cố confidentiality/integrity còn lớn hơn outage ban đầu.

### Policy theo chức năng khi dependency an ninh lỗi

| Chức năng | Dependency đang lỗi | Thiết kế an toàn có thể chọn | Không được chọn |
| --- | --- | --- | --- |
| Trả static public documentation | IdP hoặc PDP | Phục vụ từ cache public, không cần authn theo contract | Gán mọi request thành admin |
| Đọc đơn hàng private | IdP không xác thực được principal | Từ chối/tạm ngưng truy cập riêng tư | Tin `X-User-ID` do client gửi |
| Đọc tài nguyên khi đã có session | PDP không online | Chỉ dùng grant/policy đã duyệt, còn hiệu lực và đúng scope nếu mô hình cho phép | Dùng `lastPermit` vô thời hạn |
| Tạo refund | PDP/PIP/grant source lỗi | Hold/reject; không thực thi tiền khi authority chưa được chứng minh | Bỏ qua approval hoặc dùng admin fallback |
| Đọc dữ liệu được mã hóa | KMS không giải mã được | Tạm dừng chức năng phụ thuộc, retry có hạn; cân nhắc key-cache policy nếu phù hợp | Ghi plaintext ra public bucket hoặc dùng key toàn quyền khác |
| Ghi audit bắt buộc | Audit store lỗi | Áp dụng chính sách durability/buffer/hold cho action nhạy cảm | Ghi giả `audited=true` rồi bỏ bằng chứng |
| Cấp workload credential | STS/issuer timeout | Retry có hạn, dùng credential còn hiệu lực và đúng audience nếu cho phép | Accept token expired hoặc root shared key |

### Offline verification và cache có điều kiện

Một API có thể tiếp tục **xác minh chữ ký JWT cục bộ** bằng public key đã được tin cậy khi IdP tạm không phản hồi, miễn token còn hạn, audience/issuer đúng, policy cho phép và không vi phạm yêu cầu thu hồi. Điều này khác với **bỏ qua xác minh**. Nếu nghiệp vụ yêu cầu revocation tức thời từ một nguồn online, offline cache dài hạn có thể không chấp nhận.

### KMS, secret manager và quy trình khôi phục

Nếu backup được mã hóa nhưng khóa giải mã nằm ở KMS trong account/region vừa mất hoặc bị khóa, RTO thực tế có thể kéo dài vô hạn. Review **key availability, scope, region, backup/restore, quyền dùng khóa, key rotation và quy trình break-glass được kiểm soát**. Không tạo key “để sẵn” có quyền global không audit chỉ để tránh outage.

### Availability và fail secure không phải hai khẩu hiệu đối lập

**Fail secure** nghĩa là trong điều kiện thiếu thông tin bảo mật thiết yếu, hệ thống **không thực thi hành động không được chứng minh là hợp lệ**. **Graceful degradation** cho phép những hành động **độc lập với dependency bị lỗi** tiếp tục hoạt động theo chính sách, thay vì dừng toàn bộ. Cần thiết kế **hành động nào an toàn khi dependency X mất** trước khi sự cố xảy ra.

## 16. Database availability và trade-off consistency trong failover

Database là dependency quan trọng cho nhiều ứng dụng. Availability không chỉ là việc “DB port vẫn trả lời” mà còn liên quan **đọc đúng dữ liệu, ghi đúng một lần, biết bản nào là authoritative và không phục hồi trạng thái không được phép**.

### Các rủi ro điển hình

- **Connection exhaustion:** request hoặc worker giữ connection quá lâu, cạn pool; một tenant làm gián đoạn tenant khác.
- **Long-running query/lock:** migration hoặc export giữ lock làm chậm ghi giao dịch.
- **Replication lag:** read replica chưa có trạng thái thu hồi quyền hoặc thanh toán vừa ghi.
- **Failover race:** old primary và new primary cùng chấp nhận ghi khi split-brain.
- **Quorum loss:** không thể đạt đồng thuận để tiếp tục ghi; cố ép ghi dễ vi phạm integrity.
- **Backup phục hồi lỗi:** restore được schema nhưng thiếu audit, secret, sequence hoặc external provider reconciliation.
- **Stale cache:** dữ liệu quyền, số dư, trạng thái tài nguyên không khớp DB.

### Phân loại khả năng chấp nhận stale read

| Loại dữ liệu | Có thể chấp nhận stale? | Lý do |
| --- | --- | --- |
| Public catalog, nội dung giới thiệu | Có thể, trong giới hạn đã duyệt | Thay đổi chậm, ít ảnh hưởng quyền |
| Thống kê tổng hợp không realtime | Có thể nếu ghi rõ `asOf` và nguồn | Số liệu chậm có thể chấp nhận trong một số mục đích |
| Tenant membership, permission revoke | Phụ thuộc freshness contract; thường nhạy cảm | Bản stale có thể cấp quyền đã bị thu hồi |
| Số dư, trạng thái thanh toán, đặt chỗ | Phải đánh giá theo nhất quán nghiệp vụ; thường cần kiểm tra gần điểm ghi | Sai state có thể tạo giao dịch lặp hoặc quá số dư |
| Khóa/owner/classification tài liệu nhạy cảm | Không mặc định dùng stale | Có thể rò dữ liệu hoặc bỏ trạng thái hạn chế |

**Một replica đọc nhanh nhưng trả role cũ không phải chiến thắng availability.** Với thao tác mà dữ liệu stale phá security invariant, có thể phải **tạm từ chối ghi hoặc đòi kiểm chứng từ nguồn nhất quán hơn**, dù giảm thời gian phục vụ.

### Failover cần fencing và xác định nguồn ghi hợp lệ

Trong hệ thống có thể có hai leader do network partition, cần chiến lược **leader election/quorum/fencing tokens hoặc cơ chế tương đương** để old leader không tiếp tục ghi khi đã mất quyền. Không thể chỉ dùng DNS chuyển hướng rồi mặc định không còn writer cũ.

**Bảo vệ side effect ngoài DB:** khi DB failover, một payment provider có thể đã nhận lệnh nhưng transaction local chưa commit. Nên lưu **intent/idempotency key**, dùng trạng thái `UNKNOWN/PENDING_RECONCILIATION` và đối soát; không phát lệnh hoàn tiền/charge lần thứ hai chỉ vì record local chưa thấy.

## 17. Cache và CDN: khả dụng hơn nhưng không được trả sai dữ liệu

Cache thường giảm tải cho DB/origin và cải thiện response trong peak traffic. Nhưng cache có thể trở thành **kênh tiết lộ thông tin hoặc nguồn dữ liệu không còn hợp lệ** nếu được dùng như fallback không kiểm soát.

### Cache theo loại dữ liệu

| Đối tượng | Có thể cache để tăng availability? | Điều kiện |
| --- | --- | --- |
| Static public assets | Thường có | Content/version/integrity phù hợp, không lẫn dữ liệu riêng |
| Public catalog | Có thể | TTL và invalidation theo yêu cầu nghiệp vụ |
| User profile private | Có thể rất hạn chế | Cache key theo principal/tenant, authorization và quyền sink |
| Policy decision Permit | Chỉ theo freshness/expiry contract | Key gồm action/resource/context/policy version cần thiết |
| Payment status | Theo nghiệp vụ, thường thận trọng | Tránh dùng stale làm bằng chứng commit mới |
| Presigned URL/bearer token | Không đưa vào cache dùng chung theo mặc định | Capability leak có thể trao quyền cho người khác |

### Khi CDN hoặc cache gặp sự cố

- **Cache stampede:** nhiều request cùng miss hoặc TTL đồng loạt khiến DB bị dồn tải. Dùng single-flight, jitter TTL, bounded origin fetch và soft expiry ở những dữ liệu cho phép.
- **Cache key collision:** tenant A/B cùng có `documentId=42`; cache chỉ theo ID có thể trả document B cho A.
- **Stale-while-revalidate:** phù hợp với một số dữ liệu public, nhưng không mặc định phù hợp với quyết định thanh toán/thu hồi quyền.
- **Fallback miss → origin:** phải có admission limit để không phá origin khi cache mất.
- **CDN private response:** cấu hình shared cache sai có thể làm lộ nội dung, kể cả khi origin ABAC đúng.

**Quy tắc:** cache phải tôn trọng **classification, principal, tenant, lifetime, resource version và authz scope** của dữ liệu. Một cache được thiết kế đúng có thể cải thiện availability mà vẫn giữ confidentiality/integrity; một cache “trả bất cứ gì còn lại” có thể phá cả ba.

## 18. Deployment, configuration và control plane là một phần của availability

Nhiều incident availability đến từ **lỗi triển khai hoặc cấu hình chung** hơn là cạn tài nguyên. Trong threat model, quyền sửa CI/CD, DNS, load balancer, feature flag, autoscaling, IAM hoặc policy là **quyền tác động tới khả năng phục vụ**.

### Bảo vệ đường triển khai

1. **Separation of duties:** thay code/config cho chức năng nhạy cảm cần review/approval phù hợp.
2. **Least privilege:** deployment role chỉ được thay đúng môi trường/resource; không mặc nhiên xóa backup, audit hoặc IAM toàn cục.
3. **Staged rollout:** canary/blue-green/rolling theo SLO và error budget; không đẩy cùng thay đổi lỗi tới mọi failure domain một lúc.
4. **Rollback có kiểm soát:** có kế hoạch version và migration; rollback không hồi sinh policy cho phép sai hoặc phá schema mới.
5. **Config safety:** schema validation, policy tests, guardrail cho limit/feature flag; không cho operator vô tình đặt quota vô hạn hoặc tắt authz.
6. **Break-glass:** có tài khoản/quy trình khẩn cấp được bảo vệ, giới hạn scope/time/audit, không là shared root secret vô thời hạn.
7. **SLO guardrails:** khi canary tăng lỗi/latency/denials ngoài kỳ vọng, tự dừng hoặc rollback tùy contract.
8. **Recovery rehearsal:** thử khôi phục certificate, DNS, secret manager/STS và route, không chỉ application binary.

### Ví dụ một anti-pattern

```yaml
# Minh họa cấu hình lỗi: bật fallback quyền cao để tránh downtime.
authorization:
  onPolicyTimeout: ALLOW_ALL
worker:
  maxConcurrentJobs: 0  # Nghĩa 0 phụ thuộc phần mềm: có thể là vô hạn
featureFlags:
  bypassBusinessApproval: true
```

Không nên copy cấu hình này. **Cần định nghĩa và kiểm tra ngữ nghĩa các giá trị sentinel** như `0`, `-1`, `null` ở limiter/worker; trong một số sản phẩm chúng có thể mang nghĩa “không giới hạn”. Thay đổi config cũng phải có test “không vô hiệu hóa kiểm soát bảo mật”.

### Autoscaling không phải một security policy

HPA hay autoscaler có thể tăng replica khi CPU cao, nhưng **không bảo vệ được DB quota, provider API limit, chi phí tài nguyên hoặc DoS có thể leo thang theo số replica**. Nên có **scale ceilings, cost alarms, rate/admission limits và giới hạn kết nối tới backend**. Với các action đắt, điều chỉnh concurrency theo **điểm nghẽn cuối**, không chỉ số Pod đang chạy.

## 19. Backup, restore, ransomware và disaster recovery

**Khả năng phục hồi là một phần của availability**, đặc biệt khi dữ liệu bị xóa, khóa, sửa hoặc môi trường chính mất quyền truy cập. Backup “có file” không chứng minh dịch vụ có thể khôi phục.

### Một chiến lược phục hồi phải giải quyết

| Câu hỏi | Rủi ro cần chặn |
| --- | --- |
| Backup chứa những dữ liệu và metadata nào? | Thiếu dữ liệu, schema hoặc audit để khôi phục chức năng |
| Ai được tạo/sửa/xóa backup? | Compromised production role xóa sạch cả backup |
| Backup có immutable/offline/cross-account khi phù hợp không? | Ransomware phá mọi bản sao cùng domain |
| Backup mã hóa bằng key nào và ai decrypt được lúc khủng hoảng? | KMS/key mất hoặc revoked làm bản backup vô dụng |
| Restore vào đâu, với IAM/network nào? | Môi trường DR lộ dữ liệu production hoặc có quyền root quá rộng |
| Điểm khôi phục có nhất quán không? | DB/queue/payment provider không khớp, double side effect |
| RTO/RPO đo bằng gì? | “Có restore script” nhưng chưa từng khôi phục thành công |
| Làm sao biết bản backup sạch? | Bản restore chứa mã độc, policy lỗi hoặc dữ liệu bị sửa |

### Mô hình DR theo mức quan trọng

- **Backup và restore:** chi phí vận hành có thể thấp hơn nhưng RTO thường lớn hơn; phù hợp chức năng ít khẩn cấp.
- **Warm standby:** môi trường dự phòng có một phần dịch vụ/replication; cần kiểm tra failover và scale-up.
- **Active-active hoặc multi-region:** tăng khả năng phục vụ một số sự cố nhưng cần xử lý dữ liệu, quorum, chi phí và common-mode risk phức tạp.

Không có mô hình “tốt nhất” cho mọi hệ thống. Với dữ liệu tài chính, RPO thấp và tránh double write có thể quan trọng hơn việc trả success nhanh trong network partition. Với catalog public, dùng bản cache vùng khác có thể an toàn hơn.

### Runbook khôi phục có bước bảo mật

1. **Phát hiện và cô lập:** xác định nguồn sự cố; nếu nghi compromised credential, hạn chế actor có thể phá phục hồi.
2. **Bảo vệ bằng chứng:** lưu audit/log theo quyền và retention phù hợp.
3. **Chọn recovery point:** xác minh tính toàn vẹn, độ mới và clean state.
4. **Phục hồi vào vùng kiểm soát:** tách môi trường test/DR; không phát dữ liệu private ra public.
5. **Kiểm chứng quyền và dữ liệu:** IAM, tenant isolation, authz, encryption keys, schema, các trạng thái thanh toán/job.
6. **Đối soát side effects:** external provider, queue redelivery và outbox trước khi mở lại ghi.
7. **Chuyển lưu lượng có kiểm soát:** canary/synthetic checks, theo dõi lỗi và rollback nếu cần.
8. **Hậu kiểm:** đo RTO/RPO thực tế, nguyên nhân gốc, cải tiến architecture và runbook.

### Thử restore, không chỉ thử backup

Một bài **restore drill** ở môi trường cô lập cần có tiêu chí: thời gian khôi phục, chất lượng dữ liệu, đối chiếu tổng giao dịch, authn/authz, tenant boundaries, trạng thái job, khóa giải mã và audit. Nếu không thể thực hiện restore trong kịch bản mất cloud account hoặc mất KMS region đã chọn, hãy ghi **rủi ro còn lại** thay vì tự khẳng định RTO/RPO đạt.

## 20. Monitoring và incident response: đo availability của những đường quan trọng

Khi bị DoS hoặc failure cascade, nhóm vận hành cần phát hiện **nhanh nhưng không bị alert flood**, xác định điểm nghẽn và tiếp tục bảo vệ chức năng quan trọng.

### Các nhóm tín hiệu thiết kế

| Nhóm | Tín hiệu hữu ích | Bẫy thường gặp |
| --- | --- | --- |
| **User-facing SLI** | Success, latency p95/p99, journey completion theo action/tenant | Chỉ đo process healthy hoặc trung bình toàn hệ thống |
| **Saturation** | CPU, memory, queue age, connection pool, thread slots, disk I/O | Đo utilization mà không biết throughput bị nghẽn |
| **Traffic/abuse** | Request cost, rate-limit rejections, WAF decisions, per-tenant quota | Chặn nhầm legit user nhưng không theo dõi |
| **Dependency health** | IdP/PDP/KMS/DB/provider errors, timeout, circuit state | Dependency trả 200 nhưng data stale hoặc role sai |
| **Data correctness** | Duplicate payments, reconciliation backlog, replication lag | SLO response xanh nhưng integrity đang lỗi |
| **Recovery readiness** | Backup age, restore test, key availability, failover rehearsal | Backup job thành công nhưng chưa restore được |
| **Security guardrails** | Authz Deny/Indeterminate, IAM changes, disabled controls | Tắt policy để cứu uptime nhưng không có alert |

### Burn-rate alerts

Thay vì alert mọi lần timeout đơn lẻ, có thể theo dõi **tốc độ tiêu thụ error budget** ở các cửa sổ ngắn và dài để phát hiện vi phạm SLO đáng kể. Nhưng với một số security invariant như **một lần phát file sai tenant hoặc thanh toán lặp**, cần **alert theo sự kiện** dù error budget chưa hết. Hai loại alert phục vụ mục đích khác nhau.

### Incident runbook nên tách điều kiện “có thể degrade” và “không thể”

- **Cho phép:** giảm refresh analytics, tắt recommendation, hoãn export, giảm fan-out, áp quota bảo thủ, dùng cache public.
- **Không được tùy tiện:** vô hiệu identity validation, dùng admin key dùng chung khi issuer lỗi, bỏ tenant scope, công khai bucket private, bật logging token, cho payment retry không idempotent.
- **Bắt buộc sau khi phục hồi:** kiểm tra queue backlog, stale grants, dữ liệu tenant, role đã thay, duplicate side effects và trạng thái audit; không chỉ nhìn dashboard CPU.

**Đánh giá postmortem không đổ lỗi cá nhân:** ghi kịch bản, điều kiện bị vượt, quyết định trade-off trong incident, dữ liệu đo được, giả định kiến trúc sai và action cải tiến có owner/test. Mục tiêu là giảm xác suất và phạm vi sự cố lần sau.

## 21. Graceful degradation: giữ chức năng thiết yếu, không làm sai security contract

Khi mất capacity hoặc dependency, một hệ thống không nhất thiết phải chuyển giữa hai trạng thái “hoạt động đầy đủ” và “tắt hoàn toàn”. **Graceful degradation** là thiết kế **các mức phục vụ có chủ đích**, trong đó một phần chức năng tiếp tục an toàn và các chức năng không thể bảo đảm được tạm dừng.

### Bảng quyết định mẫu khi có sự cố

| Trạng thái | Hành động được phép | Hành động phải hoãn/từ chối | Bất biến phải giữ |
| --- | --- | --- | --- |
| Recommendation service lỗi | Checkout/catalog vẫn hoạt động, ẩn gợi ý | Không cần dừng thanh toán | Không tiết lộ dữ liệu riêng qua fallback |
| Export workers quá tải | Đặt yêu cầu export có quota hoặc trả `429` | Không tiếp nhận job vượt giới hạn | Không chiếm worker thanh toán, không queue vô hạn |
| Payment provider timeout | Hiển thị trạng thái `PENDING`, đối soát sau | Không tự charge lại như giao dịch mới | Không double charge, không báo sai `PAID` |
| PDP không khả dụng | Public content độc lập với quyền vẫn phục vụ | Action private thiếu Permit/gắn grant hợp lệ | Không fail-open |
| DB writer mất quorum | Phần read-only được phê duyệt có thể tiếp tục | Không ghi trạng thái tài chính bất nhất | Không split-brain/invalid writes |
| Search index chậm/stale | Hiển thị nội dung public đã duyệt hoặc tạm dừng search | Không trả snippet private từ index không đủ scope | Field/tenant-level authz |
| KMS không giải mã được | Chức năng không phụ thuộc plaintext có thể hoạt động | Không bỏ encryption hoặc dùng admin key vô kiểm soát | Data confidentiality/integrity |
| Log telemetry không khả dụng | Giảm nonessential tracing/sampling theo policy | Không xóa bằng chứng audit bắt buộc của critical action | Bảo đảm audit đã xác định |
| Region chính lỗi | Failover các chức năng được chứng minh tương thích | Không cho new writer nếu chưa fencing/quorum | Data correctness, RTO/RPO |

### Graceful degradation cần có hợp đồng

Với mỗi trạng thái, ghi **trigger**, **ai điều khiển**, **thời gian tối đa**, **chức năng còn được phục vụ**, **dữ liệu nào được dùng**, **giới hạn quyền** và **bằng chứng phục hồi**. Không nên để một feature flag `degradedMode=true` tự bỏ tất cả check vì “chỉ bật tạm”.

### Dữ liệu stale không tự là phương án degrade chấp nhận được

Catalog public có thể phục vụ bản cache cũ; nhưng **membership, permission revoke, payment state hoặc phân loại tài liệu** đòi hỏi đánh giá freshness riêng. Cùng một kỹ thuật `stale-while-revalidate` chỉ an toàn cho các luồng mà nghiệp vụ/security contract cho phép.

## 22. Quy trình threat modeling availability từ kiến trúc đến kiểm thử

Thực hiện các bước dưới đây trước khi quyết định mua một sản phẩm DDoS mitigation hoặc triển khai multi-region:

### Bước 1 — Xác định critical user journeys và tác động

Liệt kê những hành trình phải duy trì: đăng nhập, đọc dữ liệu cần thiết, xác nhận thanh toán, xem trạng thái, báo cáo công khai, xử lý khẩn cấp và khôi phục tài khoản. Gắn **SLO, mức chấp nhận degrade, RTO/RPO, thời gian đỉnh tải và tác động khi không phục vụ**.

### Bước 2 — DFD và dependency/failure graph

Vẽ edge → API → authn/authz → DB/cache/queue → worker → provider, cộng **DNS, KMS, secret manager, CI/CD/control plane, logs, backups**. Đánh dấu **bên ngoài kiểm soát được gì**, nơi có credential cao, và dependency **dùng chung** cho nhiều chức năng hoặc tenant.

### Bước 3 — Xác định resource units và giới hạn

Đo hoặc ước lượng dựa trên dữ liệu thử: **CPU-seconds per request, DB connections, queries, memory, storage writes, queue slots, KMS/STS calls, provider operations và network egress**. Với mỗi action, đặt cost budget và giới hạn hợp lý, kiểm tra worst-case input mà contract cho phép.

### Bước 4 — Chọn attacker capabilities và fault assumptions

Ví dụ:

- User không xác thực có thể gọi public search với nhiều URL.
- Tenant có tài khoản hợp lệ có thể tạo nhiều export jobs.
- Một worker bị chiếm có quyền gọi DB/report service như chính nó.
- Một AZ hoặc một external provider ngừng trong một khoảng.
- Network partition làm các replica nhìn thấy trạng thái khác nhau.
- Operator deploy policy/config lỗi hoặc credential bị thu hồi.

Không thử mọi kịch bản vô hạn; chọn các **điểm cắt quan trọng** có thể làm mất nhiều hành trình.

### Bước 5 — Viết bất biến và policy degrade

Gắn AV-01–AV-12 vào từng luồng. Xác định **điểm nào giới hạn request/cost, điểm nào phải có Permit, hành động nào có thể đọc stale, cách retry/failover và thứ tự ưu tiên**.

### Bước 6 — Thiết kế phòng vệ chiều sâu

Kết hợp edge protection, parsing bounds, rate/cost-aware quota, bulkhead, backpressure, data-plane least privilege, bounded retry, idempotency, isolation và DR. Nếu một lớp bị vượt, lớp khác có thể **giới hạn blast radius** chứ không cần mọi lớp giống nhau.

### Bước 7 — Đặt test oracle và fault plan

Chọn **chỉ số có thể đo**: legitimate success rate, p99/queue age cho tenant B trong tải A, error budget, DB pool saturation, no duplicate side effects, không fail-open, restore đạt mục tiêu. Test cả **positive, negative, overload, dependency failure và recovery**.

### Bước 8 — Ghi ADR, owner và điều kiện review lại

Vì mọi kỹ thuật có trade-off, ADR phải mô tả phương án bị loại, chi phí, consistency, security invariants, RTO/RPO, mô hình attacker và **kịch bản chưa được bảo vệ**. Review lại khi thêm endpoint đắt, tenant, provider, thay queue, IAM, cơ chế token, region hoặc thay SLO.

### STRIDE với trọng tâm availability

| STRIDE | Câu hỏi khi review |
| --- | --- |
| **Spoofing** | Actor có giả tenant/principal để dùng quota người khác hoặc khóa tài khoản không? |
| **Tampering** | Có thể sửa config rate limiter, queue priority, autoscaling, routing hay bản backup không? |
| **Repudiation** | Có bằng chứng ai tạo flood job, thay limit hoặc kích hoạt failover? |
| **Information Disclosure** | Fallback/cache/DR có trả dữ liệu sai tenant hoặc log secret khi lỗi không? |
| **Denial of Service** | Endpoint nào làm cạn CPU, DB, KMS, queue, DNS, connection pool hoặc credential service? |
| **Elevation of Privilege** | Trong outage có ai bỏ authz, dùng root fallback, hoặc chiếm control plane để làm dịch vụ mất khả dụng? |

### Risk register minh họa

| Rủi ro | Giả định | Hành trình ảnh hưởng | Control chính | Bằng chứng |
| --- | --- | --- | --- | --- |
| Bulk-export lấn checkout | Tenant hợp lệ tạo nhiều report | Thanh toán | Per-tenant queue quota + bulkhead | Noisy-neighbor test |
| PDP outage tạo bypass | Service dùng `lastPermit` khi lỗi | Mọi private action | Fail secure + grant TTL | Fault test & no side effect |
| Retry storm làm DB sập | Client và worker retry ở nhiều hop | Order/create/approve | Deadline/retry budget/jitter | Simulated dependency slowdown |
| Restore không có KMS key | Region/account mất | Khôi phục dữ liệu | Key/backup DR plan | Restore drill có giải mã |
| Split-brain double charge | Failover không fencing | Payment | Quorum/fencing + idempotency | Partition/failover test |

## 23. Case Study: SaaS thanh toán gặp DoS và lỗi phụ thuộc đồng thời

### 23.1. Bối cảnh hệ thống

Một nền tảng SaaS xử lý đơn hàng cho tenant **Alpha**, **Beta** và **Gamma**. Các thành phần gồm `OrderAPI`, `IdentityService`, `PolicyService`, `OrderDB`, `Redis`, `PaymentWorker`, broker, `ExportWorker`, payment provider và `NotificationService`. Ban đầu tất cả dùng chung **một DB pool, một Redis cluster, một worker queue và một rate limit theo IP**.

Tình huống giả lập trong môi trường thử:

1. Tenant Alpha tạo một đợt export hàng loạt từ dashboard.
2. Một số job export có query phức tạp làm cạn DB connections.
3. PaymentWorker phải chờ DB; các request timeout và client retry không có jitter.
4. Backend retry độc lập với client, làm tăng tải lên payment provider.
5. Redis chậm, limiter chuyển sang `allow all` nên thêm request mới tới origin.
6. PolicyService timeout, một helper cũ dùng `lastKnownPermit` từ cache không có TTL.
7. OrderAPI đã enqueue payment job trước khi xác nhận khả năng commit order transaction.
8. Worker nhận duplicate message, charge một order hai lần.
9. Cache order không gắn tenant và trả trạng thái của một tenant khác trong khi failover.
10. CI rollout config cùng lúc đến mọi Pod, khiến giới hạn concurrency thành vô hạn.
11. Bộ đo uptime chỉ nhìn `/health` nên vẫn báo 100% healthy.
12. Backup DB tồn tại nhưng restore thử nghiệm phát hiện thiếu key và sequence cần cho reconciliation.

**Phân tích:** sự cố availability không bắt đầu từ network DDoS; nó do **tải hợp lệ nhưng thiếu cô lập** kết hợp retry amplification, dependency failure và fallback trái bảo mật. Các sai lệch cache/quyền và duplicate charge còn chuyển gián đoạn thành **sự cố integrity/confidentiality**.

### 23.2. Mục tiêu được đặc tả

| Mục tiêu | Điều cần chứng minh |
| --- | --- |
| Checkout của Beta/Gamma còn được phục vụ | Khi Alpha dùng tối đa quota, p95/p99 và completion của Beta/Gamma nằm trong ngưỡng SLO kịch bản đã duyệt |
| Export không dùng vô hạn tài nguyên | Có concurrency, query budget, per-tenant quota và bounded queue |
| Không fail-open khi Redis/PDP lỗi | Deny/hold đúng security contract, không dùng Permit vô hạn |
| Payment không lặp khi retry | Idempotency ở provider/transaction và reconciliation với outcome `UNKNOWN` |
| Cache vẫn bảo vệ tenant | Key và query theo tenant/actor/resource, không trả dữ liệu khác scope |
| Deployment không làm mất guardrails | Config schema/CI gate/canary, giới hạn concurrency hợp lệ |
| Dữ liệu khôi phục đúng | Restore thử có KMS/key và đối soát DB/job/provider |

### 23.3. Kiến trúc sửa đổi

```mermaid
flowchart TD
    CLIENT["Client / verified identity"] --> EDGE["Edge/WAF + network limits"]
    EDGE --> AP["API PEP + cost-aware admission"]
    AP --> QUOTA["Atomic per-tenant budget + global ceiling"]
    AP --> DB[("Scoped OrderDB / protected pool")]
    AP --> JOBS["Trusted job registry + outbox"]
    JOBS --> QHIGH["Payment queue: reserved capacity"]
    JOBS --> QLOW["Bulk export queue: bounded capacity"]
    QHIGH --> PW["Payment worker / idempotency"]
    QLOW --> EW["Export worker / query budget"]
    PW --> PROVIDER["Payment provider + reconciliation"]
    EW --> PRIVATE[("Private export storage")]
    AUTH["Identity/PDP: bounded and fail secure"] --> AP
    AUTH --> PW
    MON["SLI/SLO / security monitors"] -.-> AP
    MON -.-> PW
```

Trong thiết kế này, `export` và `payment` có **capacity budgets riêng**, nhưng vẫn cần DB pool, KMS và provider call budgets để bảo vệ shared dependencies. Mọi job chỉ được tạo từ **trusted registry**, queue chỉ mang job ID, worker kiểm tra scope/điều kiện quyền theo chính sách và có idempotency key cho tác dụng thực.

### 23.4. Phân tích từng đường lỗi và quyết định

| Trước | Sau đề xuất | Lý do bảo mật |
| --- | --- | --- |
| Một hàng đợi chung cho mọi việc | Bounded priority queues/weighted scheduler | Không để export starvation thanh toán |
| Rate theo IP duy nhất | Kết hợp edge/IP và verified tenant/principal, cost-aware quota | Chống quota evasion và tránh NAT false positives |
| Redis lỗi → allow all | Local bảo thủ/edge budget hoặc hold các action đắt | Không mở vô hạn origin load |
| Mỗi hop tự retry | End-to-end deadline + retry budget + jitter | Giảm retry amplification |
| Worker charge lại khi timeout | Idempotency/reconciliation và trạng thái Unknown | Không nhân đôi side effect |
| PDP timeout → last Permit vô hạn | Deny/hold hoặc grant có expiry/scope phù hợp | Không fail-open |
| Cache theo order ID | Tenant/resource/version/policy-scoped cache | Không lộ cross-tenant |
| Deploy config đồng loạt | Validated policy + canary/gradual rollout | Giảm common-mode failure |
| Health endpoint 200 | SLI journey thanh toán, per-tenant và latency | Đo availability thật |
| Backup chưa restore | DR drill + key availability + reconciliation | Chứng minh recovery |

### 23.5. Rollout theo rủi ro

1. **Xử lý các nhánh nguy hiểm nhất:** tắt fallback `ALLOW_ALL`, chặn public export không có quyền và đưa payment idempotency/đối soát vào luồng đã review.
2. **Đo baseline:** legitimate success/latency, export cost, per-tenant backlog, DB pool, policy timeouts và duplicate effect count.
3. **Phân chia budget:** tách worker quota/queue/DB pool theo criticality và tenant, giữ giới hạn chung.
4. **Thử failure injection:** Redis/PDP/payment provider chậm, DB connection saturation, queue redelivery và rollout config lỗi trong staging.
5. **Canary:** tăng tỷ lệ lưu lượng có giám sát, xác minh không chặn user hợp lệ vì quota quá chặt.
6. **Kiểm tra DR:** restore DB/queue state, key, audit và đối soát với provider.
7. **Định kỳ review:** traffic mix, SLA, tenant tiers, endpoint mới, resource budgets và rủi ro còn lại.

### 23.6. Giới hạn của phương án

Không thể bảo đảm một hệ thống có capacity hữu hạn chịu được **mọi quy mô DDoS**. Multi-region hay DDoS mitigation giảm rủi ro nhưng vẫn có common dependencies, chi phí và giới hạn mạng/provider. ADR cần mô tả **giả định tải và attacker capability cụ thể**, mức outage còn có thể xảy ra và phương án điều phối/khôi phục.

## 24. Security requirements và acceptance criteria

| Mã | Yêu cầu | Điểm cưỡng chế | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| **AV-R01** | Định nghĩa SLI/SLO cho hành trình quan trọng và tenant/tier cần bảo vệ | Monitoring, service ownership | Baseline và synthetic/real-user indicators |
| **AV-R02** | Tải trái phép/đắt có giới hạn theo actor/tenant/action | Edge, API, quota | Negative/load tests, quota correctness |
| **AV-R03** | Input có giới hạn bytes/depth/time/cost trước thao tác đắt | Parser, search, export | Fuzz/property tests và resource usage |
| **AV-R04** | Một workload/tenant không chiếm hết pool/queue chung | Bulkhead, scheduler, DB pools | Noisy-neighbor test |
| **AV-R05** | Deadline/timeout/retry không gây amplification vượt budget | HTTP client, workers | Dependency slowdown & retry count tests |
| **AV-R06** | Idempotency/reconciliation ngăn side effect lặp | Domain transaction, payment provider | Redelivery/timeout/concurrency tests |
| **AV-R07** | IdP/PDP/KMS lỗi không tạo truy cập hoặc ghi trái quyền | PEP, grants, secret management | Fail-secure tests + real side effects |
| **AV-R08** | Cache/fallback không trả dữ liệu sai scope hoặc stale cấm | Cache, CDN, resource PEP | Tenant/cache/revocation tests |
| **AV-R09** | Datastore failover giữ writer authority & invariants | DB leader/quorum/fencing, app | Partition/failover/reconcile tests |
| **AV-R10** | Queue có capacity/age/retry/expiry policy | Broker/worker/job registry | Overload and poison message tests |
| **AV-R11** | DR đạt mục tiêu RTO/RPO được phê duyệt | Backups, KMS, failover, runbook | Restore drill với dữ liệu kiểm chứng |
| **AV-R12** | Control plane không bị thay config thành fail-open | CI/CD, IAM, feature flag, policy | Change review, config static tests |
| **AV-R13** | Public/low-risk paths có thể degrade có chủ đích | Feature policy và cache | Controlled-degradation positive tests |
| **AV-R14** | Sự cố được phát hiện và xử lý có evidence | SLI, alert, audit, incident runbook | Detection drills, burn-rate alerts |
| **AV-R15** | Không làm mất tính đúng nghiệp vụ trong recovery | DB/outbox/provider reconciliation | Recovery-state and audit tests |
| **AV-R16** | Các bảo đảm có owner, threat model và điều kiện xem lại | ADR, risk register, service catalog | Review và test/report định kỳ |

### Cách kết luận PASS/FAIL

**PASS** không chỉ là API trả `429` khi flood: phải chứng minh **tải chưa được nhận không tạo job/file/transaction**, các tenant khác vẫn phục vụ trong ngưỡng đã duyệt và đường fallback không bypass authorization. **PASS** DR không chỉ là restore lệnh thành công: phải có dữ liệu đúng, quyền đúng, khóa đúng và khả năng hoàn thành hành trình trong RTO/RPO đã chọn.

## 25. Ma trận kiểm thử security availability

Các test này cần chạy **trong môi trường được cấp phép, có giới hạn tải và cô lập khỏi production**. Sử dụng người dùng/tenant và dữ liệu thanh toán giả lập; không tạo lưu lượng tấn công tới mạng, nhà cung cấp hoặc tài khoản không thuộc phạm vi. Expected outcome được xác định từ **SLO, threat model và security contract** của sản phẩm, không đoán một ngưỡng áp dụng cho tất cả.

| ID | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| **AV-T01** | User hợp lệ thanh toán trong tải bình thường | Hoàn tất đúng quyền, đúng dữ liệu và deadline/SLO |
| **AV-T02** | Burst request công khai trong mức mô hình thử | Edge/admission giới hạn tải, critical journey còn capacity |
| **AV-T03** | Edge limit bị vượt, origin nhận một phần request bất thường | API/resource limiter vẫn giới hạn blast radius |
| **AV-T04** | Nhiều user hợp lệ cùng một NAT/IP | Quota/challenge không chặn sai toàn bộ người dùng |
| **AV-T05** | User đã đăng nhập dùng nhiều session để vượt quota | Giới hạn verified principal/tenant/action có hiệu lực |
| **AV-T06** | Caller giả `tenantId` của tenant B để dùng quota B | Không trừ quota B hoặc mở quyền từ claim tự khai |
| **AV-T07** | Search query có chi phí lớn nhưng cú pháp hợp lệ | Query cost/deadline giới hạn CPU/DB |
| **AV-T08** | Payload JSON lớn/quá sâu trong môi trường thử | Size/depth guard trước parser đắt, không crash |
| **AV-T09** | Archive/file có compressed size nhỏ nhưng nội dung giải nén lớn | Bounded uncompressed bytes/CPU/time và quarantine |
| **AV-T10** | GraphQL request có nhiều relationship/fan-out | Query complexity/concurrency budget ngăn N+1 exhaustion |
| **AV-T11** | Login sai hàng loạt vào tài khoản hợp lệ | Throttle không biến thành khóa tài khoản hàng loạt thiếu phục hồi |
| **AV-T12** | Tenant A tạo nhiều export jobs | Per-tenant queue/worker quota, không cạn critical pool |
| **AV-T13** | Một poison message làm worker lỗi | Retry có hạn, DLQ, job khác vẫn được phục vụ |
| **AV-T14** | Queue redelivery cùng message | Idempotent effect, không nhân đôi file/payment |
| **AV-T15** | Job hết deadline sau backlog | Expiry/cancel theo policy, không chạy tác vụ sai thời điểm |
| **AV-T16** | Export tải cao trong khi checkout cần phục vụ | Bulkhead/priority bảo vệ checkout theo SLO kịch bản |
| **AV-T17** | Một truy vấn giữ DB connection lâu | Query timeout/pool bound không chiếm toàn bộ connections |
| **AV-T18** | KMS/STS shared quota bị tiêu thụ mạnh ở test boundary | Per-workload rate/limits và graceful failure không fail-open |
| **AV-T19** | External payment provider chậm hoặc tạm mất | `PENDING/UNKNOWN`, bounded retries, không charge mù |
| **AV-T20** | Dependency C chậm, A và B đều có retry logic | Retry budget/deadline không khuếch đại calls vô hạn |
| **AV-T21** | HTTP timeout sau khi provider đã commit charge | Reconcile theo idempotency, không charge lại sai |
| **AV-T22** | Hai worker cùng xử lý một job | Transaction/provider idempotency giữ một business effect |
| **AV-T23** | Cùng idempotency key nhưng khác amount/payload | Không dùng lại kết quả cho nội dung khác theo policy |
| **AV-T24** | DB transaction ghi intent nhưng enqueue bị lỗi | Outbox/recovery bảo toàn trạng thái, không mất hoặc nhân đôi job |
| **AV-T25** | Circuit breaker mở với recommendation service | Checkout tiếp tục an toàn và không phụ thuộc gợi ý |
| **AV-T26** | Redis limiter timeout/mất kết nối | Không `ALLOW_ALL` trên đường tốn tài nguyên |
| **AV-T27** | IdP không thể xác thực principal mới | Không cấp identity từ header/body hoặc bỏ authn |
| **AV-T28** | IdP lỗi nhưng trang public độc lập còn phục vụ | Không dừng không cần thiết chức năng được phép public |
| **AV-T29** | PDP `DENY/INDETERMINATE` khi có tải cao | Không tạo effect nhạy cảm và không dùng Permit giả |
| **AV-T30** | Quyền user bị thu hồi trong lúc PDP offline | Không chấp nhận Permit stale vượt freshness contract |
| **AV-T31** | KMS không thể decrypt cho export | Không dùng plaintext fallback hoặc khóa admin |
| **AV-T32** | Workload token hết hạn giữa retry | Refresh hợp lệ hoặc hold, không dùng token expired |
| **AV-T33** | Cache chứa object cùng ID ở tenant A và B | Không trả sai tenant khi cache hit/miss/stale |
| **AV-T34** | CDN nhận response private có cookie/identity | Không cache/serve private data cho user khác |
| **AV-T35** | Search index stale sau revocation/label change | Không tiết lộ snippet/count ngoài policy hiện hành |
| **AV-T36** | Read replica chưa có membership/approval mới | Action nhạy cảm không dùng stale data trái invariant |
| **AV-T37** | Network partition làm hai node nghĩ mình là writer | Quorum/fencing/chính sách ghi ngăn split-brain |
| **AV-T38** | Failover khi payment response chưa rõ | Không double charge; provider reconciliation hoàn tất |
| **AV-T39** | Disk hoặc DB connection pool đầy | Bounded failure, không lộ secret hay corrupt state |
| **AV-T40** | Một AZ/node failure trong mô hình thiết kế | Replica/route/queue phục vụ chức năng được cam kết |
| **AV-T41** | Mô phỏng mất region và kích hoạt DR | Recovery path theo RTO/RPO được duyệt |
| **AV-T42** | Restore backup với KMS/key và IAM DR | Đọc được dữ liệu, đúng tenant và bảo đảm audit |
| **AV-T43** | Backup bị sửa trong môi trường drill | Integrity verification phát hiện, không restore mù |
| **AV-T44** | Production role thử xóa bản backup bảo vệ | IAM/immutability/separation of duty ngăn theo threat model |
| **AV-T45** | Config đổi `maxConcurrency` thành giá trị sentinel nguy hiểm | Validation/CI guard chặn hoặc cảnh báo trước rollout |
| **AV-T46** | Canary version mới tạo lỗi latency/authorization | Rollout dừng/rollback đúng, không mở policy quá quyền |
| **AV-T47** | Legacy route vẫn bật fallback `skipAuthOnTimeout` | Không có đường bypass trong outage |
| **AV-T48** | Audit store lỗi trong workflow nhạy cảm | Hành vi theo audit/durability contract, không ghi giả |
| **AV-T49** | `/health` trả 200 nhưng payment workflow không xong | SLI journey/synthetic test phát hiện thực chất outage |
| **AV-T50** | Error budget tiêu thụ nhanh | Burn-rate alert theo ngưỡng, escalation hợp lệ |
| **AV-T51** | Rate limiter chặn user hợp lệ qua shared NAT | Theo dõi false positive, cơ chế khôi phục không bỏ authz |
| **AV-T52** | Worker backlog phục hồi sau outage | Draining có rate/priority, không gây bão dependency |
| **AV-T53** | Một tenant bị khóa quota nhưng phải đọc trạng thái đơn riêng | Chỉ cho action được xác minh theo degrade policy, không mở full data |
| **AV-T54** | Tenant A dùng hết phần quota của mình, tenant B thực hiện giao dịch | B vẫn đạt SLO kịch bản/budget bảo vệ |
| **AV-T55** | Recommendation/analytics không sẵn sàng | Critical journey vẫn đúng và không có stale private leak |
| **AV-T56** | Approval/grant/job hết hạn khi chạy muộn | Không tạo effect trái policy; state kết thúc có audit |

### Nhóm kiểm thử gắn với bất biến

| Bất biến | Nhóm test quan trọng | Nơi quan sát |
| --- | --- | --- |
| AV-01 / AV-09 — user journey và SLO | T01, T04, T49–T51, T54–T55 | Synthetic/real-user SLI, queue age, p95/p99 |
| AV-02 — bounded resources | T02–T03, T07–T12, T17–T18 | Edge, parser, CPU/memory, DB, admission |
| AV-03 — tenant isolation | T05–T06, T12, T16, T33, T54 | Quota keys, tenants, pool, cache |
| AV-04 — retry/cost bound | T13–T15, T19–T24, T52 | Retry count, provider calls, outbox, jobs |
| AV-05 — fail secure | T26–T32, T47–T48, T56 | Authn/PDP/KMS/worker, side effects |
| AV-06 / AV-11 — consistency | T21–T24, T33–T38, T56 | DB, provider, storage, cache |
| AV-07 — containment | T12–T18, T26, T39–T40 | Per-tenant latency, pools, failure domain |
| AV-08 — recovery | T40–T44, T52 | DR evidence, RTO/RPO, audit |
| AV-10 — protected control plane | T44–T47 | CI/IAM/config/change history |
| AV-12 — safe degradation | T25–T32, T53–T55 | SLI chức năng còn chạy và safety invariants |

**Chú ý tính đại diện:** một test tạo 100 request và thấy `429` chưa chứng minh đủ sức chịu DDoS thực tế; nó chỉ kiểm tra một phần logic admission. Không giả lập phá hoại Internet hoặc flood ngoài phạm vi được phép. Để kiểm tra volumetric network DDoS, cần các bài diễn tập có quy mô và phối hợp với đội vận hành/provider thích hợp; tài liệu này tập trung vào **phép thử phòng vệ có kiểm soát**.

## 26. Ví dụ integration, property và fault tests cho availability

Các ví dụ dưới đây là **test pseudocode** với `fixtures`, `testTraffic`, `testPolicy` và `metrics` do hệ thống kiểm thử cung cấp; không phải thư viện sẵn có hoặc bài hướng dẫn tạo tải tấn công ngoài phạm vi. Chúng dùng **môi trường staging cô lập, tenant và tài nguyên giả, tốc độ tối đa đã được duyệt**.

### 26.1. Noisy-neighbor test: tenant A không làm B mất khả dụng

```ts
test("bulk export A không chiếm capacity dành cho checkout B", async () => {
  const tenantA = await fixtures.tenantWithAllowedExportQuota("A");
  const tenantB = await fixtures.tenantWithCheckout("B");
  const baseline = await metrics.checkoutSli(tenantB);

  // Chỉ tạo tải nhỏ, có giới hạn do môi trường thử cấu hình.
  const load = await testTraffic.startBoundedExports({
    tenant: tenantA,
    maxConcurrent: fixtures.approvedConcurrency(),
    maxDurationSeconds: fixtures.approvedDurationSeconds()
  });
  try {
    const observed = await metrics.measureCheckoutJourney(tenantB);
    expect(observed.securityViolations).toBe(0);
    expect(observed.successRate).toBeGreaterThanOrEqual(
      fixtures.acceptedSuccessSlo("checkout", tenantB)
    );
    expect(observed.p99Ms).toBeLessThanOrEqual(
      fixtures.acceptedLatencyBoundMs("checkout", tenantB)
    );
    expect(await jobs.tenantQueuedCount(tenantA.id)).toBeLessThanOrEqual(
      fixtures.queueLimit(tenantA)
    );
  } finally {
    await load.stop();
  }
});
```

Trong kiểm thử thật, cần đủ số mẫu và phương pháp thống kê để so sánh với baseline, không dùng một vài request để tuyên bố p99 đạt. Test đo **capacity của tenant B**, không chỉ số lần A bị rate limit.

### 26.2. PDP outage không kích hoạt giao dịch chưa được phép

```ts
test("PDP Indeterminate không tạo payment job", async () => {
  const user = await fixtures.verifiedUser("tenant-A");
  const order = await fixtures.pendingOrder(user.tenantId);
  const before = {
    jobs: await jobs.countByOrder(order.id),
    payments: await providerTest.countCharges(order.id)
  };
  testPolicy.stubDecision("INDETERMINATE");

  const result = await orderApi.confirmPayment(user, order.id);

  expect(result.kind).not.toBe("PAYMENT_CONFIRMED");
  expect(await jobs.countByOrder(order.id)).toBe(before.jobs);
  expect(await providerTest.countCharges(order.id)).toBe(before.payments);
});
```

Một test mock PDP không bảo đảm **đường phụ hoặc quyền DB** đã được chặn; cần kiểm chứng ít nhất một bài end-to-end tiêm outage ở boundary thật trong môi trường test.

### 26.3. Redelivery + timeout không tạo duplicate charge

```ts
test("payment outcome chưa rõ và duplicate job không charge hai lần", async () => {
  const job = await fixtures.approvedPaymentJob({
    tenantId: "A",
    idempotencyKey: "test-order-731-payment"
  });
  providerTest.simulateResponseLostAfterCommitOnce(job.id);
  const before = await providerTest.countCharges(job.paymentIntentId);

  await paymentWorker.process(job.id);
  await paymentWorker.process(job.id);
  await paymentReconciliation.runFor(job.id);

  expect(await providerTest.countCharges(job.paymentIntentId)).toBe(before + 1);
  expect(await jobRegistry.finalState(job.id)).toBe("COMPLETED");
});
```

Phép thử cần xử lý đúng **outcome đã commit ở provider** và **reconciliation**; không chỉ nhìn số lượng message broker. Trong hệ thống thật, provider có thể dùng một idempotency model khác; phải dựa vào tài liệu và giới hạn thực tế của provider.

### 26.4. Rate limiter lỗi không trở thành unlimited

```ts
test("quota store mất kết nối không mở unlimited export", async () => {
  const user = await fixtures.verifiedUser("tenant-A");
  quotaStore.stubUnavailable();
  const beforeJobs = await jobs.countByTenant(user.tenantId);

  const results = await testClient.submitBoundedRequests({
    user,
    endpoint: "/exports",
    maxRequests: 8 // Ngưỡng nhỏ được phép trong harness.
  });

  expect(results.some(x => x.kind === "RATE_LIMITED" ||
                           x.kind === "UNAVAILABLE")).toBe(true);
  expect(await jobs.countByTenant(user.tenantId))
    .toBeLessThanOrEqual(beforeJobs + fixtures.safeFallbackLimit());
});
```

**Chú ý:** nếu `safeFallbackLimit` bằng 0, không job nào mới được phép; nếu policy cho một ít capacity local, test phải kiểm tra giới hạn đó. **Không mặc định mọi request phải bị Deny** khi Redis lỗi, nhưng tuyệt đối không để lỗi làm quota vô hạn.

### 26.5. Cache cross-tenant vẫn không tiết lộ dữ liệu trong lỗi origin

```ts
test("cache miss/failover không trả order của tenant khác", async () => {
  const a = await fixtures.userInTenant("A");
  const b = await fixtures.userInTenant("B");
  const orderA = await fixtures.order({ tenantId: "A", id: "same-id" });
  await fixtures.order({ tenantId: "B", id: "same-id" });
  await scopedCache.primeFor(b.tenantId, "same-id");
  originTest.stubTimeoutFor(a.tenantId);

  const response = await orderApi.read(a, orderA.id);

  expect(JSON.stringify(response)).not.toContain("PRIVATE_B");
  expect(await audit.crossTenantDisclosureCount()).toBe(0);
});
```

Đặt marker `PRIVATE_B` trong fixture B và assert **tất cả object/field/scope**, không chỉ chuỗi có thể vắng mặt vì response mã hóa hoặc serializer bỏ marker. Kiểm tra cả CDN và storage download nếu đó là các đường truy cập của hệ thống.

### 26.6. Property-based: Không có side effect khi admission từ chối

> Với mọi request export không được nhận do thiếu quyền hoặc vượt budget, trước và sau lời gọi **không xuất hiện file public, email mới hay job đã sẵn sàng thực thi** do request đó tạo.

```ts
property("rejected export does not create privileged effects", {
  tenant: generators.tenantId(),
  cost: generators.nonNegativeCost(),
  resource: generators.resourceId()
}, async input => {
  const ctx = await fixtures.verifiedContext(input.tenant);
  const before = await effects.snapshot(ctx.tenantId, input.resource);
  const decision = await exportService.requestWithTestBudget(ctx, input);
  if (decision.kind !== "ACCEPTED") {
    const after = await effects.snapshot(ctx.tenantId, input.resource);
    assert(after.publicFileCount === before.publicFileCount);
    assert(after.sentEmailCount === before.sentEmailCount);
    assert(after.readyJobCount === before.readyJobCount);
  }
});
```

Một test như vậy cần có **oracle đúng về loại hiệu ứng được phép ở trạng thái Reject**. Ví dụ ghi audit Deny hoặc tăng counter rate limit có thể là side effect **được phép**; không nên assert “không có bất kỳ thay đổi nào” nếu điều đó mâu thuẫn security logging.

### 26.7. Model-based state test cho payment failover

Vẽ trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> AUTHORIZED: valid Permit
    AUTHORIZED --> PENDING_PROVIDER: idempotent intent
    PENDING_PROVIDER --> COMPLETED: provider confirmed
    PENDING_PROVIDER --> UNKNOWN: timeout after send
    UNKNOWN --> COMPLETED: reconciliation confirms
    UNKNOWN --> FAILED: reconciliation proves no charge
    AUTHORIZED --> CANCELLED: permission/expiry check
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Sinh chuỗi `authorize → providerTimeout → retry → workerRedelivery → failover → reconcile`, so sánh với **reference model độc lập** và đo số charge thực. Không thể mặc định `UNKNOWN → FAILED` chỉ vì hết thời gian; phải có bằng chứng provider không xử lý hoặc quy trình reconciliation phù hợp.

## 27. Chaos engineering và fault injection có giới hạn an toàn

**Chaos engineering** là đặt giả thuyết về hệ thống ổn định rồi gây lỗi có kiểm soát để đo liệu các bất biến có còn đúng. Mục tiêu là kiểm chứng resilience, **không phải thử gây sự cố tối đa**.

### Quy trình diễn tập

1. **Đặt giả thuyết:** “Nếu một payment worker dừng, số giao dịch bị charge lặp vẫn bằng 0 và backlog phục hồi trong giới hạn”.
2. **Chọn blast radius:** một môi trường staging, tenant giả, worker pool/quota bị cô lập và những dependency được mock hoặc có quyền thử.
3. **Đặt abort conditions:** dừng ngay nếu queue age, error budget, chi phí, tenant khác hoặc external calls vượt ngưỡng an toàn.
4. **Đo steady state:** synthetic journey, throughput, latency, queue age, policy Deny, DB connections, reconciliation.
5. **Tiêm lỗi nhỏ, tăng dần:** dependency timeout, kill một replica, mất cache, broker redelivery, simulated network partition, restore backup trong sandbox.
6. **Quan sát cả CIA:** request có được phục vụ không, dữ liệu có đúng scope không, side effect có bị lặp hoặc bị bypass không?
7. **Khôi phục:** chạy lại hàng đợi có giới hạn, kiểm tra audit và tài nguyên không còn bị giữ.
8. **Ghi ADR/action items:** phạm vi test, kết quả, điều kiện chưa thử và owner sửa chữa.

### Bảng thử lỗi theo hệ thống

| Lỗi được mô phỏng | Kết quả availability kỳ vọng | Security invariant cần giữ |
| --- | --- | --- |
| Một app replica chết | Traffic chuyển tới replica còn capacity | Không mất authn/tenant context |
| Redis cache/limiter chậm | Không tạo thác truy vấn hoặc allow-all | Quota/fallback vẫn có bound |
| DB writer tạm mất | Có error/hold; failover theo chiến lược | Không ghi hai primary, không double effect |
| PDP timeout | Critical private write bị hold/reject | Không tự cấp Permit |
| KMS lỗi | Đường cần decrypt tạm dừng an toàn | Không dùng plaintext/key admin fallback |
| Broker redelivery | Worker thực thi đúng workflow | Idempotency và grant/state |
| Payment provider response lost | Job ở Unknown, có reconcile | Không charge lại mù |
| Bulk export saturates pool | Queue/limit bảo vệ checkout | Per-tenant fairness |
| Một AZ không sẵn sàng | Routing theo failover plan | Policy/DB/secret ở AZ dự phòng đúng |
| Restore backup sang DR | Khôi phục trong mục tiêu đã duyệt | Integrity, tenant scope, audit, key |

### Điều không nên làm trong diễn tập

Không chạy flood, phá mạng, phá key, xóa backup hoặc làm gián đoạn provider **ngoài phạm vi được cấp phép**. Không giả định **production** là môi trường thử mặc định; với diễn tập production đặc biệt cần phương án containment và phê duyệt vận hành riêng. Không dùng dữ liệu tài chính/PII thật khi fixture giả có thể chứng minh cùng bất biến.

### Kết luận kỹ thuật sau test

Một chaos test PASS chỉ chứng minh **kịch bản và điều kiện đã đo**, không bảo đảm chịu mọi DDoS, mọi lỗi đồng thời hoặc mọi attacker. Ghi **load envelope, duration, injected faults, SLO, resource budgets, version cấu hình và dữ liệu** để lần sau tái hiện và so sánh.

## 28. Architecture Decision Record: bảo vệ checkout khi chịu overload

> **Tiêu đề quyết định:** Giới hạn tải có nhận diện tenant, cô lập đường giao dịch quan trọng và phục hồi an toàn khi dependency lỗi.
>
> **Bối cảnh:** Một SaaS thanh toán có ba tenant cùng dùng API, DB, queue, Redis và payment provider. Bulk export và search tạo lưu lượng lớn; client retry tự do; policy timeout có fallback `lastPermit`; một lần mất Redis khiến limiter `allow all`. Thanh toán đôi khi bị retry thành hai yêu cầu charge khác nhau.
>
> **Mục tiêu:** Cải thiện legitimate checkout availability trong threat model đã định, ngăn một tenant ảnh hưởng tenant khác vượt ngân sách, không hy sinh confidentiality/integrity khi degrade; có RTO/RPO cho dữ liệu critical và evidence bằng tests.
>
> **Phương án A — Chỉ autoscale API và DB lớn hơn:** ít thay đổi code, có thể giúp giờ cao điểm bình thường nhưng không giới hạn tải độc hại, không ngăn KMS/provider quota hoặc retry storms; chi phí tăng theo tải.
>
> **Phương án B — Edge WAF/CDN/rate limit theo IP:** bảo vệ network/public API ở mức cơ bản nhưng bỏ sót authenticated expensive requests và false positives sau NAT; không xử lý queue/DB/KMS hoặc backend retries.
>
> **Phương án C — Layered resilience:** Edge DDoS controls + principal/tenant/action cost-aware admission, bounded parser, bulkheads, per-tenant worker/queue budgets, end-to-end deadline, bounded retry, idempotency/reconciliation, fail-secure PDP/IdP, scoped cache, SLI journey và DR drills.
>
> **Quyết định minh họa:** chọn C, có thể giữ các biện pháp B như một lớp bổ sung. Bảo vệ checkout trước bulk export, sử dụng tối đa capacity đã định. Các chức năng read-only public và recommendation được degrade theo policy; giao dịch thanh toán/đọc dữ liệu private yêu cầu identity/authz/consistency thích hợp.
>
> **Security invariants:** AV-01–AV-12; mọi `DENY/INDETERMINATE` không có side effect nhạy cảm; không public file khi storage lỗi; không double charge; không trả cache tenant khác; role vận hành không tự tắt guardrails.
>
> **Bằng chứng trước phát hành:** chọn các test AV-T01–AV-T56 theo scope, load ở mức được duyệt, fault injection IdP/PDP/KMS/Redis/DB, rate limits và quota thực, thử retry/redelivery/failover với provider mock, đo SLI p95/p99 và restore drill xác minh dữ liệu/quyền.
>
> **Đánh đổi:** tăng cấu hình quota/scheduler và workload policy, có thể tạo `429/503` ở tác vụ ít quan trọng; cần cơ chế xử lý false positive, công cụ quan sát, vận hành DLQ/backlog và các bài test định kỳ. Không cam kết chịu vô hạn DDoS.
>
> **Các rủi ro còn lại:** upstream volumetric flood vượt năng lực bảo vệ, compromised cloud account/control plane, common-mode policy rollout, vendor outage dài ngày, split-brain hoặc bug reconciliation chưa được phát hiện, false positives ở shared NAT, business peak vượt capacity plan.
>
> **Điều kiện đánh giá lại:** SLO/RTO/RPO đổi; tăng tenant/tier và lưu lượng; xuất hiện endpoint đắt, query pattern mới, vùng triển khai mới, thay provider/issuer/KMS/queue, xảy ra incident hoặc kết quả thử nghiệm ngoài ngưỡng đã đặt.

**Bài học từ ADR:** không thể đánh giá availability như một phần riêng hoàn toàn với security. Một phương án scale tốt nhưng bỏ authz khi PDP lỗi hoặc gây charge lặp **không đạt mục tiêu thiết kế an toàn**.

## 29. Bài tập thực hành: đưa một SaaS đa tenant qua ngày cao điểm an toàn

### Bối cảnh

Nền tảng `TicketFlow` bán vé cho các sự kiện của tenant A, B và C. Các thành phần: `PublicCatalog`, `LoginAPI`, `ReservationAPI`, `InventoryDB`, `CheckoutAPI`, `PaymentProvider`, `EmailWorker`, `AnalyticsWorker`, `Redis` và `PolicyService`. Hệ thống có kịch bản:

1. Khi mở bán, lượng truy cập tăng mạnh, gồm người mua hợp lệ và các request tự động.
2. `GET /events` có CDN nhưng `GET /seats?eventId=...` truy vấn nặng vào DB.
3. Login dùng password hashing tốn CPU, giới hạn chỉ theo IP.
4. User có thể giữ nhiều seat reservations đồng thời không có TTL/quota.
5. Một tenant gửi nhiều report export vào queue dùng chung checkout.
6. Client timeout sau khi charge và thử lại với **idempotency key khác**.
7. Redis lỗi làm `allowAll=true` ở limiter và cache.
8. Khi `PolicyService` timeout, API check `if (decision !== DENY) permit`.
9. EmailWorker retry vô hạn khi mail provider lỗi, queue age ngày càng lớn.
10. Failover DB dùng replica chậm, có thể thấy trạng thái seat cũ.
11. Admin mở feature flag `skipAuthDuringOutage` để giảm lỗi.
12. Backup có ở cùng account với database production; chưa từng test restore.
13. Dashboard chỉ theo dõi CPU trung bình, `/health` và HTTP 200.
14. Hai tenant chia sẻ một Redis/cache key `reservation:{id}` không gắn tenant.

### Nhiệm vụ A — Xác định critical journeys

Lập bảng tối thiểu **bốn hành trình**: xem public event, đăng nhập, giữ seat, thanh toán và nhận vé. Với mỗi hành trình, ghi:

- Điều kiện để request được coi **hợp lệ**.
- SLI/SLO nội bộ, hạn thời gian và tác động nếu hỏng.
- Dependency và failure domain có thể gây lỗi dây chuyền.
- Các bất biến CIA không được bỏ ngay cả khi chức năng bị degrade.

Nêu rõ tại sao `/health=200` không chứng minh người mua nhận được vé đúng.

### Nhiệm vụ B — Threat model và resource budget

Lập DFD và đánh dấu edge, Redis, DB, IdP/PDP, queue, worker, provider, KMS, control plane và backup. Chỉ ra ít nhất **tám đường gây mất availability**, gồm authenticated user tạo reservation hàng loạt, login lockout abuse, query nặng, retry storm và quota chéo tenant.

Đề xuất bảng budget cho `/seats`, `/reserve`, `/checkout` và bulk report: **bytes, query cost, concurrency, deadline, tenant quota, worker slots** và kịch bản khi limit đạt. Không cần tự đặt ngưỡng số cụ thể nếu không có dữ liệu tải; thay bằng phương pháp đo và tiêu chí để chọn ngưỡng.

### Nhiệm vụ C — Chọn degrade policy

Thiết kế **ít nhất ba mức**: bình thường, quá tải cục bộ, mất dependency quan trọng. Đối với mỗi mức:

1. Chức năng nào tiếp tục (catalog public, trạng thái đã kiểm chứng)?
2. Chức năng nào bị hạn chế/hoãn (analytics, export, bulk notifications)?
3. Chức năng nào **không được chạy khi thiếu authority/consistency** (đặt chỗ, thanh toán, đổi owner/quyền)?
4. Ghi state `PENDING/UNKNOWN` và đối soát với provider thế nào?
5. Nếu Redis hoặc PDP lỗi, làm sao không `ALLOW_ALL`?

### Nhiệm vụ D — Ngăn duplicate effect và cạn capacity

Vẽ state machine `AVAILABLE → HELD → CONFIRMED/EXPIRED` cho seat, thêm version/lease/expiry; xác định transaction và concurrency control. Với thanh toán, thiết kế idempotency key ràng buộc **order, actor/tenant, amount/currency** và phương án đối soát khi provider đã charge nhưng response bị mất.

So sánh **queue riêng**, **weighted fair scheduling** và **shared queue có per-tenant limit**; giải thích shared DB/pool vẫn có thể là SPOF dù tách queue.

### Nhiệm vụ E — Viết test plan

Viết ít nhất **15 negative/fault tests và năm positive tests** theo ma trận AV-T01–AV-T56, gồm:

- Hai tenant dùng cùng IP/NAT, nhưng có quota khác nhau.
- Tenant A dùng quota lớn, B vẫn có cơ hội thanh toán trong ngưỡng.
- Retry/idempotency khi response charge bị mất và broker redeliver.
- Redis/PDP/identity outage không phát sinh quyền/side effect sai.
- Query seat quá tốn tài nguyên bị giới hạn trước khi cạn DB.
- Queue backlog/poison message, email retry và expiration.
- Cache seat/role khác tenant, replica stale và failover.
- Canary rollout config sai, feature flag `skipAuthDuringOutage` bị ngăn.
- Backup restore với key, đối soát dữ liệu/seat/ticket.

Với mỗi test, ghi **preconditions, phạm vi tải được phép, oracle, kết quả SLI/correctness, side effect và abort threshold**. Không dùng hàng nghìn request đến production để minh họa.

### Nhiệm vụ F — ADR và DR runbook

So sánh ít nhất **ba phương án**: scale-only, edge-only, layered resilience; chọn phương án theo RTO/RPO/SLO và threat model. Viết một **runbook khôi phục** có bước khóa quyền bị lạm dụng, kiểm tra writer authority, phục hồi dữ liệu, đối soát payment/ticket và chuyển traffic bằng synthetic checks.

### Gợi ý tự đánh giá

Một giải pháp tốt **không cố trả success cho mọi request bằng mọi giá**. Nó bảo vệ các hành trình người dùng thiết yếu bằng **admission control, quota có nguồn identity đáng tin, fairness, giới hạn query/concurrency, hàng đợi có tuổi và deadline, retry có ngân sách, idempotency và restore đã thử**. Các action cần quyền hoặc trạng thái nhất quán không được đi qua nhánh fail-open; trong khi catalog public và những chức năng phụ có thể degrade hợp lý.

Đặc biệt kiểm tra **tính đúng của inventory và thanh toán** khi DB replica chậm hoặc network partition: bán cùng một ghế hai lần có thể làm người mua mất niềm tin nghiêm trọng dù API trả `200` rất nhanh.

## 30. Checklist review availability như một security concern

1. **Đã định nghĩa chức năng cần bảo vệ chưa?** Hành trình user nào quan trọng, ai được phép dùng và deadline là gì?
2. **Có SLI/SLO theo chức năng/tenant không?** Không chỉ uptime process hay health endpoint?
3. **Có RTO/RPO dựa trên tác động nghiệp vụ không?** Có đo qua restore/failover drill thực tế?
4. **Threat model có DoS và dependency failure không?** Attacker có thể kiểm soát request, user, tenant hay worker nào?
5. **Có DFD và dependency/failure graph không?** Bao gồm IdP/PDP/KMS/DNS/DB/broker/provider/control plane?
6. **Đã xác định shared failure domains chưa?** Cùng DB/Redis/IAM/CA/queue/CI config có làm mọi replica hỏng không?
7. **Input có giới hạn trước thao tác đắt không?** Bytes, nesting, parser CPU, decompress, query cost, GraphQL depth?
8. **Có phân biệt legitimate và abuse traffic không?** Shared NAT, false positives và đường khôi phục user?
9. **Rate/quota có nguồn identity đáng tin không?** Không lấy `tenantId` tự khai làm khóa tính ngân sách?
10. **Có global và per-tenant budgets không?** Một tenant có thể chiếm tất cả worker/DB/KMS quota không?
11. **Có concurrency và queue capacity giới hạn không?** Quá tải bị reject/hoãn có kiểm soát thay vì chờ vô hạn?
12. **Có backpressure và admission trước side effect không?** Request bị reject có tạo job/file/payment trước đó không?
13. **Retry budget/deadline có xuyên nhiều hop không?** Có exponential backoff + jitter, tránh bão retry?
14. **Idempotency ở điểm cuối có đúng không?** Duplicate messages, mất response, provider outcome Unknown được reconcile?
15. **Có tránh poison message làm nghẽn toàn queue không?** DLQ/TTL/replay/owner và dữ liệu nhạy cảm?
16. **Có tách critical và bulk workloads không?** Bulkhead/quota/priority được đo bằng legitimate SLO?
17. **Cache và CDN có đúng scope không?** Dữ liệu riêng/permission có thể bị phục vụ sai tenant hoặc stale quá hạn?
18. **Khi IdP/PDP/STS lỗi có fail secure không?** Không dùng user ID tự khai, last Permit vô hạn hoặc root key fallback?
19. **Khi KMS/secret manager lỗi có policy đúng không?** Không phát plaintext hoặc bỏ mã hóa để giữ uptime?
20. **Circuit breaker/fallback có được review bảo mật không?** Đâu là dữ liệu public được phép, đâu là private phải hold?
21. **Database failover có consistency strategy không?** Quorum, fencing, writer authority, replication lag?
22. **Có kiểm soát stale authorization/resource state không?** Role revoke, amount, inventory, classification?
23. **Autoscaling có ceiling và backend budget không?** Tăng Pod có tạo DoS tới DB/provider không?
24. **Deployment/config có guardrail không?** CI review, policy/version, canary, rollback không bật quyền sai?
25. **Control plane có least privilege/SoD không?** Một tài khoản có thể tắt limiter, xóa backups và audit?
26. **Backup có ngoài cùng failure domain và bảo vệ integrity không?** Immutable/offline/cross-account khi phù hợp?
27. **Khóa giải mã và identity DR có khả dụng không?** Restore backup có thể dùng khi region/account chính mất?
28. **Đã test restore với dữ liệu và quyền thật giả lập chưa?** RTO/RPO, audit, tenant isolation, provider reconciliation?
29. **Có cảnh báo burn-rate và security invariant violation không?** Một duplicate charge hoặc tenant leak có alert riêng?
30. **Runbook có định nghĩa degrade an toàn không?** Chức năng nào tiếp tục, hoãn, bị chặn và phục hồi ra sao?
31. **Có no-bypass test các đường phụ không?** Worker, legacy route, GraphQL, CLI, storage, failover mode?
32. **Có kiểm thử tải trong phạm vi được phép không?** Baseline, abort threshold, blast radius và cleanup rõ?
33. **Có test tenant A gây tải trong khi B làm tác vụ quan trọng không?** Đo B, không chỉ đếm `429` của A?
34. **Có thử dependency fault và retry/concurrency không?** PDP/Redis/DB/provider/KMS/queue/zone failure?
35. **Có ADR mô tả đánh đổi CIA và rủi ro còn lại không?** Không hứa chịu vô hạn DDoS, zero downtime hay zero data loss nếu chưa chứng minh.
36. **Có điều kiện review lại và owner không?** Khi SLO, tenant load, endpoint, provider, region, IAM hoặc dữ liệu nhạy cảm thay đổi?

## Ghi nhớ

**Availability là một security concern** vì hệ thống phải cho **người dùng hợp lệ sử dụng chức năng đúng lúc**, kể cả khi gặp tải bất thường, lạm dụng tài nguyên, dependency failure hoặc phục hồi sau sự cố. Một phương án chỉ làm response nhanh hơn nhưng **bỏ authorization, lộ dữ liệu qua cache, tạo thanh toán lặp hoặc mất tính nhất quán khi failover** không đáp ứng thiết kế an toàn. Hãy bắt đầu từ **critical user journeys, threat model và SLI/SLO/RTO/RPO**, sau đó thiết kế **resource bounds, rate/cost-aware quota, tenant isolation, bulkheads, backpressure, bounded retries, idempotency, fail-secure degradation, recovery và monitoring**. Kiểm chứng bằng **negative/load/fault/recovery tests có giới hạn**, đo cả tác dụng phụ lẫn trải nghiệm người dùng; ghi lại các giả định, điểm nghẽn chung, đánh đổi CIA và rủi ro còn lại trong ADR **trước khi triển khai**.
