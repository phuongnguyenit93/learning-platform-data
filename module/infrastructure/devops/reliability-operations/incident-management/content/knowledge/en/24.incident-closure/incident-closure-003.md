# Ghi trạng thái của bản sửa, biện pháp tạm thời và rủi ro còn lại

Khi hệ thống đã phục vụ người dùng trở lại, câu hỏi **“sự cố đã được sửa chưa?”** thường không thể trả lời trung thực bằng một chữ “rồi”. Đôi khi đội ứng trực mới rollback phiên bản lỗi; database đang ổn định vì các job báo cáo bị giới hạn; một feature flag vẫn OFF; vài giao dịch chưa rõ kết quả đang được đối soát; còn bản sửa dài hạn chưa được triển khai. Nếu hồ sơ chỉ ghi “Resolved” mà không nói rõ **cái gì đã sửa, cái gì đang được che chắn tạm thời và rủi ro nào chưa hết**, ca trực tiếp theo có thể gỡ nhầm biện pháp bảo vệ và làm sự cố tái diễn.

Trong chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`, kỹ năng này nối quá trình phát hiện, phân cấp ảnh hưởng, điều phối *Incident Command*, điều tra và giảm thiểu với xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Mục tiêu là để mọi bên hiểu **trạng thái thực của hệ thống tại thời điểm chốt**, biết ai chịu trách nhiệm cho những việc chưa hoàn tất và có đủ bằng chứng để tiếp tục xử lý an toàn sau khi Incident Command kết thúc.

**Thông điệp chính:** *Khôi phục dịch vụ* là kết quả đối với người dùng; *bản sửa* là thay đổi nhằm xử lý cơ chế lỗi; *biện pháp tạm thời* là cách giảm tác động trong khi điều kiện gốc chưa chắc đã hết; *rủi ro còn lại* là khả năng và hậu quả có thể tiếp tục xảy ra. Bốn khái niệm có liên quan nhưng **không thay thế cho nhau**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bản sửa triệt để, bản sửa một phần, mitigation, workaround, thay đổi bù trừ và rủi ro tồn dư.
2. Ghi chính xác trạng thái đề xuất, triển khai, áp dụng, xác minh, giám sát và gỡ bỏ của từng thay đổi.
3. Lập sổ theo dõi biện pháp tạm thời với giá trị trước–sau, chủ sở hữu, thời hạn đánh giá, điều kiện gỡ và phương án an toàn nếu gỡ thất bại.
4. Mô tả rủi ro tồn dư theo kịch bản, mức phơi nhiễm, phạm vi người dùng/dữ liệu, tín hiệu phát hiện, biện pháp bảo vệ, người chấp nhận và điều kiện escalation.
5. Dùng bằng chứng kỹ thuật và nghiệp vụ để xác minh trạng thái; tránh tuyên bố “đã sửa” khi mới gửi lệnh hoặc chưa kiểm thử.
6. Bàn giao thông tin và truyền thông mức phục hồi một cách trung thực, nhất quán trước khi đóng sự cố.

## 1. Vì sao cần ghi ba loại trạng thái riêng?

Một sự cố checkout có thể trải qua chuỗi sau:

1. Release mới tạo retry storm khiến database quá tải.
2. On-call rollback về release cũ và giảm concurrency của report worker.
3. Checkout hợp lệ phục hồi, nhưng report queue tiếp tục tích công việc.
4. Đội kỹ thuật chuẩn bị bản sửa retry budget; bản sửa mới chỉ qua staging, chưa deploy production.
5. Phần dữ liệu từ giao dịch timeout đang được đối soát, chưa xác nhận toàn bộ.

Ở thời điểm này:

- **Phục hồi luồng chính:** có thể đã được xác minh.
- **Rollback:** đã áp dụng và hiệu quả, nhưng không chắc là một *permanent fix*.
- **Giới hạn report worker:** vẫn là biện pháp tạm đang có hiệu lực.
- **Bản sửa retry:** chưa deploy production, chưa thể ghi “fixed in prod”.
- **Nguy cơ tái phát và backlog:** vẫn hiện hữu, cần owner và cảnh báo.

Nếu ghi chung một trạng thái `FIXED` sẽ che mất các điều kiện này. Một hồ sơ đáng tin nên quản lý **ba danh mục liên kết**:

| Danh mục | Trả lời câu hỏi | Đối tượng theo dõi | Ví dụ |
|---|---|---|---|
| **Bản sửa / thay đổi** (*fix & change ledger*) | Thay đổi nào xử lý cơ chế lỗi, đã tới đâu và được kiểm chứng thế nào? | Code, config, schema, data correction, hạ tầng, kiểm soát lâu dài | Retry budget fix đã merged, chưa rollout |
| **Biện pháp tạm** (*mitigation inventory*) | Điều gì đang giữ dịch vụ an toàn nhưng cần theo dõi/gỡ bỏ? | Flag OFF, traffic shift, quota giảm, worker pause, manual guard | Report concurrency đang bị siết |
| **Rủi ro còn lại** (*residual risk register*) | Điều gì vẫn có thể xảy ra, ảnh hưởng đến ai và ai quản lý? | Rủi ro tái diễn, dữ liệu chưa rõ, backlog, DR gap, giới hạn giám sát | Backlog có thể vượt deadline nếu traffic tăng |

Một mục có thể liên kết nhiều danh mục: feature flag OFF là mitigation; nó có thể tạo rủi ro mất chức năng gợi ý và có action item cải thiện retry; nhưng **không sao chép thông tin thiếu nhất quán sang nhiều ticket riêng**. Nên có ID, liên kết và một nguồn trạng thái được xác định cho từng mục.

## 2. Thuật ngữ: giảm thiểu, sửa lỗi và phục hồi không đồng nghĩa

| Thuật ngữ | Định nghĩa làm việc | Điều đã được chứng minh | Điều còn phải kiểm tra |
|---|---|---|---|
| **Mitigation** | Hành động hạ tác động hiện tại hoặc ngăn lỗi lan rộng | Một đường gây hại đã giảm theo metric/SLI | Lỗi gốc còn tồn không, hậu quả phụ và điều kiện gỡ |
| **Workaround** | Cách vận hành thay thế để tiếp tục phục vụ trong điều kiện không bình thường | Đường thay thế đạt mức phục vụ chấp nhận được | Tính bền vững, nghĩa vụ khách hàng, chi phí và rủi ro phát sinh |
| **Partial fix** | Bản sửa chỉ giải quyết một tập điều kiện/biến thể lỗi | Kịch bản được kiểm thử đã cải thiện | Các variant, tenant, region, phiên bản cũ |
| **Permanent fix candidate** | Giải pháp dự kiến loại bỏ hoặc kiểm soát cơ chế gốc dài hạn | Có thiết kế, code hoặc thử nghiệm phù hợp | Deploy production và bằng chứng vận hành |
| **Fix verified in production** | Bản sửa đã áp dụng trên phạm vi dự định và được kiểm tra với tải/kịch bản đại diện | Hiệu quả theo acceptance criteria và guardrails đã định | Theo dõi hồi quy, hành vi ở tải/điều kiện chưa xuất hiện |
| **Restoration** | Chức năng/hành trình người dùng đạt điều kiện phục hồi | Outcome đầu cuối và an toàn dữ liệu trong phạm vi xác minh | Chưa chắc root cause đã được loại bỏ |
| **Rollback** | Quay code/config về trạng thái khác để giảm lỗi | Phần hành vi được đảo đã thực sự có hiệu lực | Dữ liệu, schema, queue, external side effects không tự được đảo |
| **Residual risk** | Kịch bản bất lợi vẫn có khả năng xảy ra sau các kiểm soát hiện tại | Đã có mô tả về phơi nhiễm, hậu quả, tín hiệu và owner | Rủi ro có được chấp nhận, giảm thêm hay phải duy trì ứng cứu |

Từ “permanent” cần dùng thận trọng: một bản sửa đã kiểm chứng có thể loại bỏ **cơ chế lỗi đã biết**, chứ không chứng minh dịch vụ sẽ không bao giờ có sự cố tương tự. Khi root cause còn là giả thuyết, nên ghi `candidate fix` và phạm vi bằng chứng thay vì tự nâng lên “root cause fixed”.

### Đối chiếu trạng thái incident với trạng thái bản sửa

| Tình trạng | Có thể đóng Incident Command không? | Ghi thế nào cho trung thực? |
|---|---|---|
| Luồng chính ổn định nhờ rollback; bug vẫn ở release mới | Có thể, tùy policy và rủi ro | “Service restored on previous release; fix for v2 pending” |
| Bản sửa merged nhưng chưa deploy | Không lấy đây làm căn cứ tự đóng | “Fix merged, not in production”; closure phải dựa trên outcome thực |
| Feature flag tắt tính năng không thiết yếu trong thời gian có hạn | Có thể nếu được nghiệp vụ chấp thuận | “Core recovered; recommendations degraded, flag OFF, owner & review date” |
| Queue sắp vượt TTL và mất quyền lợi đã nhận | Thường chưa an toàn để đóng | “Residual impact active; escalation/mitigation required” |
| Vấn đề bảo mật/phân quyền vẫn cho phép truy cập trái phép | Không đóng chỉ bằng cách tạo follow-up | “Safety guardrail not met; contain and escalate” |
| Bản sửa production đã kiểm chứng; hậu kiểm kiến trúc còn mở | Thường có thể theo policy | “Fix verified; long-term prevention tracked in follow-up” |

**Đóng ứng cứu** và **hoàn thành sửa chữa dài hạn** có thể là hai cột mốc khác nhau. Nhưng rủi ro vẫn đang gây hại hoặc chưa được kiểm soát không thể biến thành “việc sau sự cố” chỉ bằng thao tác chuyển trạng thái ticket.

## 3. Mô hình trạng thái cho một bản sửa

Trạng thái của bản sửa nên phản ánh **bằng chứng**, không phản ánh sự tự tin chủ quan của người thực hiện.

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Implementing: Đã chọn hướng sửa
    Implementing --> ReadyForValidation: Code/config/data change sẵn sàng
    ReadyForValidation --> ValidatedPreProd: Kiểm thử đạt trong phạm vi rõ
    ValidatedPreProd --> RollingOut: Bắt đầu phát hành có kiểm soát
    RollingOut --> AppliedInProd: Có bằng chứng thay đổi thực sự áp dụng
    AppliedInProd --> VerifiedInProd: SLI và safety guardrails đạt
    VerifiedInProd --> Monitoring: Theo dõi hồi quy và tác động trễ
    Monitoring --> Sustained: Có kết quả ổn định theo cửa sổ đã chọn
    RollingOut --> Halted: Có stop condition
    AppliedInProd --> Halted: Có stop condition
    Halted --> Reassess: Đánh giá rollback/roll-forward an toàn
    Reassess --> Implementing: Chỉnh hướng sửa
```

Sơ đồ **minh họa**; không bắt buộc mọi tổ chức phải sử dụng các tên trạng thái này. Một patch khẩn cấp có thể được triển khai trước khi đủ mọi thử nghiệm pre-production, nhưng cần ghi rõ **phạm vi kiểm tra còn thiếu và quyết định chấp nhận rủi ro**. Không tự gắn `VerifiedInProd` vì CI xanh hoặc vì deploy controller báo thành công.

### Sáu câu hỏi xác minh một bản sửa

1. **Mục tiêu:** bản sửa giải quyết cơ chế lỗi nào, và giả thuyết nguyên nhân có chắc chưa?
2. **Artifact:** commit, image digest, config revision, migration ID hoặc thay đổi dữ liệu nào?
3. **Phạm vi:** đã áp dụng ở production nào, region/cluster/tenant nào, có client cũ/worker nền nào chưa nhận?
4. **Hiệu lực:** lưu lượng thực, cấu hình chạy, log/trace và trạng thái dữ liệu có thể hiện đường sửa đang hoạt động?
5. **Kết quả:** hành trình người dùng, SLI, error/retry và guardrails có đạt mục tiêu?
6. **Hồi quy:** có phát sinh tác động ở vùng/nhóm khác, khi tải thay đổi hoặc khi gỡ mitigation không?

Chỉ khi trả lời được các phần liên quan mới ghi “đã kiểm chứng” với **ngữ cảnh và cửa sổ cụ thể**.

### Mẫu bảng trạng thái bản sửa

| ID | Cơ chế lỗi / mục tiêu | Artifact & phạm vi | Trạng thái thực | Bằng chứng | Bước kế tiếp và owner |
|---|---|---|---|---|---|
| FIX-01 | Giảm retry amplification ở Inventory | Commit/digest được liên kết; staging | Validated pre-prod | Test timeout + load đạt điều kiện | Canary production, Checkout owner |
| FIX-02 | Giảm transaction lock của báo cáo | Query/index revision trên một shard | Applied, validation pending | DB query QPS giảm, thiếu mẫu cao điểm | Kiểm tra business SLI và lock wait |
| FIX-03 | Phục hồi record sai đã xác minh | Data correction plan, danh sách đối soát bảo mật | Proposed/awaiting approval | Đã kiểm kê ID và kết quả nguồn | Owner dữ liệu đánh giá tác dụng phụ |

Ví dụ trên không phải việc thực của một hệ thống cụ thể. Giá trị production phải lấy từ change log, hệ thống deploy và telemetry đáng tin; không để các field `owner`, `evidence`, `next review` rỗng khi ảnh hưởng đang tiếp diễn.

## 4. Những loại bản sửa cần bằng chứng khác nhau

### 4.1. Code và deployment

- Lưu **commit SHA, image digest hoặc build ID** bất biến, không chỉ tag có thể bị ghi đè như `latest`.
- Ghi release/revision trước–sau, tỷ lệ canary, vùng áp dụng, thời điểm deploy và thời điểm traffic thực chuyển.
- Xác minh readiness **và serving**, đặc biệt với rollout nhiều vùng, client version cũ hoặc worker chạy lịch riêng.
- Đối chiếu SLI theo operation, retry attempts, business completions và downstream capacity.
- Kiểm tra rollback có còn khả thi nếu schema/data đã thay đổi hay không.

**CI passed** và **deployment succeeded** là bằng chứng về quy trình, **không thay thế xác minh hiệu quả ngoài production**.

### 4.2. Cấu hình, feature flag và service mesh

Thay đổi config thường nhanh nhưng có thể **không lan truyền đồng nhất** vì cache, client-side evaluation, sidecar, thứ tự ưu tiên policy hoặc controller tự ghi đè.

Ghi:

1. Key/path/rule và phạm vi cấu hình.
2. Giá trị trước, sau, revision và người phê duyệt.
3. Cách xác minh runtime behavior thật, ví dụ số request sang dependency trước/sau.
4. TTL/timebox, quyền thay đổi và cách gỡ.
5. Nguy cơ việc gỡ gây tải dồn hoặc làm lộ lỗi chưa sửa.

Một flag ở trạng thái OFF sau incident cần có **lý do và ngày review**. Nếu flag còn chặn một phụ thuộc chưa phục hồi, không tự bật lại chỉ vì muốn hoàn tất checklist.

### 4.3. Bản sửa dữ liệu hoặc schema

Đây là nhóm **khó hoàn nguyên**. Ghi riêng:

- Phạm vi record và nguồn danh sách xác minh; bảo vệ dữ liệu nhạy cảm.
- Migration version, compatibility matrix giữa code cũ/mới.
- Bản ghi đã thay đổi, trạng thái transaction và checkpoint.
- Đối soát trước–sau, kiểm tra các tác dụng phụ bên thứ ba.
- Kế hoạch backup/restore phù hợp RPO/RTO và cách tránh ghi đè giao dịch hợp lệ.
- Nếu cần action bù, nêu rõ nó **không phải rollback tự động**.

Rollback code không hoàn tác hóa đơn đã phát hành, tiền đã thu hoặc record đã commit. Một script sửa dữ liệu trả exit code 0 không tự chứng minh dữ liệu đúng; phải kiểm tra kết quả nghiệp vụ và ngoại lệ.

### 4.4. Thay đổi hạ tầng và topology

Với database failover, region routing, cache reshard hoặc tăng replica, cần xác minh:

- Owner của writer/leader và cơ chế fencing nếu có ghi stateful.
- Replication lag, data freshness, idempotency, quota và dịch vụ dùng chung.
- Desired/Ready/Serving replicas, network route, long-lived sessions và traffic tồn dư.
- Khả năng xử lý tải cao điểm, cold cache và rollback/failback.

Một region mới nhận traffic thành công không có nghĩa **vùng cũ đã an toàn để failback**, nhất là nếu dữ liệu đã nhận ghi mới ở vùng dự phòng.

## 5. Danh mục biện pháp tạm thời: mọi workaround phải có vòng đời

Biện pháp tạm có thể duy trì dịch vụ, nhưng nếu bị quên sẽ trở thành **nợ vận hành không có ai chịu trách nhiệm**: một quota quá thấp làm khách hàng bị từ chối; một job bị pause khiến báo cáo quá hạn; một routing workaround khiến chi phí và độ trễ liên vùng tăng.

### 5.1. Những trường tối thiểu

| Trường | Nội dung | Lý do |
|---|---|---|
| **ID và loại biện pháp** | MIT-01, feature flag/traffic shift/pause/concurrency limit | Truy vết chính xác |
| **Lý do kích hoạt** | Giả thuyết và tác động đang cần giảm | Biết khi nào không còn cần nữa |
| **Phạm vi** | Service, operation, region, tenant, queue, cluster | Không vô tình gỡ sai nơi |
| **Trạng thái** | Active, partially active, planned removal, safely removed | Không nhầm yêu cầu cấu hình với hành vi thật |
| **Giá trị trước–sau** | Replica, flag, quota, retry, route, concurrency | Có điểm tham chiếu để xem xét quay lại |
| **Bằng chứng hiệu quả** | SLI người dùng, workload, downstream, dữ liệu | Không giữ workaround vô hiệu |
| **Tác dụng phụ được biết** | Từ chối người dùng, queue age, tính mới dữ liệu | Đánh đổi phải minh bạch |
| **Owner và quyền quyết định** | Người trực tiếp theo dõi, người phê duyệt gỡ | Không để lệnh chạy khi không ai sở hữu |
| **Timebox/mốc review** | Thời điểm xem lại, không nhất thiết là tự động hết hạn | Chặn workaround tồn tại vô thời hạn |
| **Điều kiện gỡ** | Fix verified, headroom, dữ liệu an toàn, canary và cửa sổ đo | Tránh mở lại quá sớm |
| **Cách gỡ và đường dừng** | Drain, staged resume, rollback/roll-forward, escalation | Không tạo sự cố thứ hai |
| **Liên kết** | Incident, fix, risk, runbook, dashboard và ticket | Giữ trạng thái nhất quán |

### 5.2. Vòng đời một workaround

```mermaid
flowchart LR
    A["Đề xuất"] --> B["Đã kích hoạt và có hiệu lực"]
    B --> C["Đang theo dõi / còn tác động"]
    C --> D{"Đủ điều kiện gỡ?"}
    D -->|Chưa| E["Duy trì có hạn, review và cập nhật rủi ro"]
    E --> C
    D -->|Có| F["Gỡ theo giai đoạn, có ngưỡng dừng"]
    F --> G{"Luồng chính + dữ liệu vẫn an toàn?"}
    G -->|Có| H["Đã gỡ và xác minh; đóng MIT"]
    G -->|Không| I["Dừng gỡ, điều chỉnh/khôi phục bảo vệ khi an toàn"]
    I --> C
```

Với tình huống cần chặn lỗi dữ liệu ngay, có thể kích hoạt mitigation khẩn cấp trước khi mọi bước đánh giá hoàn chỉnh; **bổ sung hồ sơ và owner ngay sau khi hệ thống an toàn**.

### 5.3. Mẫu danh mục cho các biện pháp phổ biến

| Biện pháp | Điều phải theo dõi khi còn bật | Điều kiện gỡ tham khảo | Rủi ro nếu gỡ vội |
|---|---|---|---|
| **Feature flag OFF** | Mức chức năng suy giảm, lời gọi backend còn tồn, tác dụng lên dữ liệu/event | Dependency/fix đã khỏe, canary ON, SLI đạt | Retry/timeout tái diễn, mất dữ liệu bắt buộc |
| **Tăng rate limit/load shedding** | Rejected/original requests, công bằng tenant, retry, downstream saturation | Có headroom, tăng quota theo bậc có guardrail | Lưu lượng dồn gây sập lần hai |
| **Giảm worker concurrency / pause job** | Queue oldest age, TTL, DLQ, SLA và ACK/lease | Có capacity an toàn, backlog/drain plan, idempotency | Job trùng, hết retention, writer quá tải |
| **Traffic shift khỏi region/revision** | Vùng đích, chi phí/quota, session cũ, data consistency | Vùng nguồn và dữ liệu được xác minh, failback runbook | Split-brain, cache lạnh, mất kết nối |
| **Retry budget siết chặt** | Tỷ lệ lỗi thoáng qua, business success, downstream QPS | Điểm nghẽn đã được sửa, nới policy có kiểm soát | Retry storm |
| **Circuit breaker cưỡng bức OPEN** | Rejections, fallback đúng/sai, luồng người dùng, probe | Upstream phục hồi và half-open kiểm thử đạt | Chặn lâu làm mất chức năng hoặc đóng vội gây tải dồn |
| **Scale thêm replicas** | CPU, Ready/Serving, DB connections, quota, chi phí | Baseline tải và headroom đủ, drain an toàn | Cắt job in-flight hoặc tăng lại nghẽn |
| **Thao tác vận hành thủ công** | Ai đang chạy, cadence, audit, sai sót có thể xảy ra | Tự động hóa/đường chuẩn đủ an toàn | Mất kiểm soát khi đổi ca |

Lưu ý: “khôi phục cấu hình cũ” **không luôn là lựa chọn đúng**. Nếu cấu hình cũ tạo ra lỗi, việc gỡ workaround cần đi qua một **trạng thái mục tiêu an toàn mới**, không nhất thiết quay lại mọi giá trị trước sự cố.

## 6. Rủi ro còn lại: mô tả một kịch bản, không ghi một nhãn chung

Một dòng “RISK: Medium” không giúp người trực biết làm gì khi sự cố tái diễn. **Residual risk** cần được viết như một **kịch bản có điều kiện và hậu quả**:

> “Nếu worker báo cáo vẫn bị giới hạn trong khi lưu lượng tạo báo cáo tăng cao, tuổi message có thể vượt thời hạn hoàn thành trước khi fix được triển khai, khiến khách hàng nhận báo cáo muộn; hệ thống đang có cảnh báo oldest queue age và owner có thể tăng xử lý theo quota DB an toàn.”

Mẫu câu:

**Nếu** [điều kiện kích hoạt] **thì** [sự kiện xấu] **sẽ có thể** [ảnh hưởng] **đối với** [đối tượng], **do** [lỗ hổng/giới hạn kiểm soát], **hiện được** [biện pháp giảm thiểu] **giám sát bằng** [tín hiệu], **phản ứng khi** [ngưỡng] **do** [owner].

### 6.1. Hồ sơ rủi ro tối thiểu

| Trường | Cần có |
|---|---|
| **ID, nguồn** | RISK-01 liên kết incident/fix/MIT liên quan |
| **Kịch bản kích hoạt** | Tải trở lại đỉnh, vendor lỗi, cache TTL hết, replica lag tăng |
| **Phạm vi tác động** | Chức năng, người dùng, tenant, region, dữ liệu hoặc nghĩa vụ |
| **Hậu quả** | Chậm, từ chối, mất/trùng dữ liệu, bảo mật, DR, tài chính |
| **Mức phơi nhiễm hiện tại** | Tần suất hoặc điều kiện hệ thống đang gặp; nếu chưa đo, ghi UNKNOWN |
| **Khả năng xảy ra và mức độ hậu quả** | Theo thang chính sách, kèm giả định/độ tin cậy |
| **Kiểm soát đang hoạt động** | Workaround, quota, guardrail, giám sát, runbook |
| **Điều chưa thể xác minh** | Thiếu client telemetry, callback muộn, tải cao điểm chưa thử |
| **Tín hiệu phát hiện/điều kiện escalation** | SLI, queue age, replication lag, duplicate detector, 429/503 |
| **Owner và người chấp nhận** | Người quản lý hàng ngày, cấp phê duyệt rủi ro theo policy |
| **Hạn review/giảm rủi ro** | Ngày/mốc đánh giá, công việc và tiêu chí nghiệm thu |
| **Phương án nếu rủi ro xảy ra** | Ngăn hại, rollback/roll forward, thông báo, reopen incident |

### 6.2. Không lấy điểm số làm lý do bỏ qua rủi ro nghiêm trọng

Một ma trận *likelihood × impact* có thể giúp **xếp thứ tự ưu tiên**, nhưng số điểm không thay thế ràng buộc an toàn. Rủi ro thu tiền trùng, lộ dữ liệu giữa tenant, bỏ qua quyền truy cập hoặc hai writer cùng ghi có thể **không được chấp nhận** ngay cả khi tần suất quan sát thấp. Phải theo chính sách bảo mật, pháp lý, dữ liệu và nghĩa vụ kinh doanh của tổ chức.

Ví dụ bảng định tính:

| Mức hậu quả / khả năng | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Hậu quả thấp, dễ đảo** | Có thể theo dõi với owner | Xem xét giảm tiếp | Ưu tiên sửa trong thời gian gần |
| **Hậu quả đáng kể** | Cần kiểm soát và phê duyệt phù hợp | Thường phải có kế hoạch cụ thể trước closure | Có thể chưa đủ điều kiện đóng |
| **Hậu quả nghiêm trọng/khó đảo** | Không mặc định chấp nhận; đánh giá chuyên môn | Ưu tiên containment/escalation | Không chuyển thành follow-up hành chính |

Đây **không** phải ma trận chính sách chính thức. Thang ngưỡng và người có quyền chấp thuận do tổ chức quyết định; nếu không có quy định, ghi rõ chưa có chấp thuận thay vì tự đánh dấu “risk accepted”.

### 6.3. Phân biệt đã quản lý với chưa biết

- **Known and controlled:** có bằng chứng, kiểm soát hiện tại hiệu quả, owner và ngưỡng phản ứng.
- **Known but not yet controlled:** biết kịch bản và ảnh hưởng, nhưng mitigation/monitoring chưa đủ.
- **Unknown exposure:** chưa có dữ liệu để đánh giá phần phơi nhiễm hoặc không thể xác định phạm vi bị tác động.
- **Accepted residual:** rủi ro được chấp thuận **bởi đúng thẩm quyền**, trong thời hạn và giới hạn cụ thể.

**UNKNOWN không phải PASS**, và cũng không tự trở thành `ACCEPTED` khi kết thúc ca trực. Thiếu telemetry cho tác dụng phụ nghiêm trọng cần bổ sung bằng chứng, giữ bảo vệ hoặc escalations trước khi quyết định closure.

## 7. Liên kết ba danh mục thành một bản ghi có thể hành động

Thay vì một checklist liệt kê “fix pending, flag OFF, risk medium”, hãy liên kết:

```mermaid
flowchart TD
    I["Incident INC-EXAMPLE"] --> F["FIX-01: giới hạn retry ở Inventory"]
    I --> M["MIT-01: Recommendation flag OFF"]
    I --> R["RISK-01: retry storm tái diễn khi bật flag"]
    I --> Q["RISK-02: báo cáo backlog quá hạn"]
    F -. "Điều kiện gỡ" .-> M
    M -. "Đang làm giảm phơi nhiễm" .-> R
    Q --> W["MIT-02: giới hạn concurrency report"]
    F --> V["Bằng chứng test, deploy, production SLI"]
    M --> X["Owner, review_at, restore steps"]
    R --> Y["Trigger, impact, acceptance, alert"]
    Q --> Y
```

**Một rủi ro có thể được nhiều biện pháp bảo vệ cùng kiểm soát**, và một mitigation có thể gây ra **nhiều rủi ro mới**. Ví dụ tạm pause consumer bảo vệ DB nhưng làm tăng backlog, trong khi bật lại 100% consumer có thể gây đợt tải dồn. Bản ghi cần giúp đội quyết định **phương án ít gây hại nhất tại trạng thái hiện tại**.

### Mối quan hệ trạng thái nên trả lời được

1. MIT nào đang được giữ vì FIX nào chưa được xác minh?
2. Nếu FIX triển khai thành công, MIT nào được xem xét gỡ trước, theo thứ tự nào?
3. Gỡ MIT có thể làm tái kích hoạt RISK nào, metric nào phát hiện sớm?
4. RISK nào vẫn tồn tại **dù** bản sửa đã deploy, ví dụ giao dịch phải đối soát?
5. Ai có quyền đánh dấu risk accepted hoặc đóng residual item?
6. Nếu closure được duyệt, ai sở hữu trạng thái sau khi IC không còn điều phối?

## 8. Chứng minh bằng chứng và gắn thời điểm cho mỗi trạng thái

Một trong những lỗi phổ biến nhất là **một trạng thái đúng tại 10:00 nhưng không còn đúng lúc 14:00** vẫn được sử dụng trong báo cáo và bàn giao.

### 8.1. Các trường về nguồn và thời điểm

| Trường | Cách dùng |
|---|---|
| `observed_at` | Thời gian metric/event được đo; có timezone |
| `recorded_at` | Thời gian người vận hành ghi nhận trong hồ sơ |
| `effective_at` | Thời điểm hành vi thay đổi được xác minh |
| `verified_at` | Thời điểm/chốt cửa sổ đã đạt điều kiện nghiệm thu |
| `as_of` | Trạng thái áp dụng cho snapshot nào |
| `source` | Link dashboard/query, trace, audit, deploy hoặc ledger |
| `scope` | Region/cluster/tenant/operation/revision mà chứng cứ bao phủ |
| `confidence` | Confirmed, estimated, unknown theo quy tắc định nghĩa rõ |

Ưu tiên timestamp ISO 8601 kèm múi giờ, ví dụ `2026-11-20T09:24:00Z`. Dùng một định dạng chuẩn trong hồ sơ và phân biệt event-time với ingestion-time nếu log, webhook hoặc queue có độ trễ.

**“Đã xác minh production” phải gắn phạm vi/cửa sổ quan sát.** Một canary 2% traffic chạy tốt không đủ kết luận tất cả tenant và region khỏe, cũng không đủ để khẳng định bug chỉ xảy ra khi peak đã biến mất.

### 8.2. Kiểm tra trạng thái runtime thay vì chỉ bảng cấu hình

| Thao tác | Bằng chứng cấu hình | Bằng chứng hiệu lực | Bằng chứng nghiệp vụ |
|---|---|---|---|
| Rollback code | Revision/digest deploy cũ | Request/worker thật chạy revision đó | Valid completions và dữ liệu đúng |
| Flag OFF | Flag store revision OFF | Không còn lời gọi nhánh bị chặn | Luồng cốt lõi đúng, chức năng phụ suy giảm đúng cam kết |
| Giảm concurrency | Worker config/desired replicas | In-flight, dequeue, DB QPS giảm thực tế | Checkout cải thiện, backlog an toàn |
| Chuyển region | Routing weight mới | RPS, kết nối và writer ở nguồn/đích | Người dùng ở cả hai vùng có kết quả đúng |
| Tăng replica | Desired count | Ready/Serving và traffic phân phối | Completed transactions tăng, downstream không quá tải |
| Sửa bản ghi | Script/job báo completed | Record/ledger sau cập nhật được đối soát | Không còn sai lệch nghiệp vụ hay tác dụng phụ mới |

Một dashboard đẹp trên service bị rút traffic không phải bằng chứng người dùng đã phục hồi; cần đo **nơi nhận traffic và mẫu số yêu cầu gốc**. Tương tự, queue depth giảm có thể do message hết TTL hoặc vào DLQ, không nhất thiết đã hoàn tất.

## 9. Đánh giá điều kiện đóng khi bản sửa vẫn chưa hoàn thành

Không có một quy tắc phổ quát rằng tất cả bản sửa lâu dài phải deploy trước khi đóng sự cố. Quy trình phụ thuộc loại sự cố, rủi ro và thẩm quyền của tổ chức. Tuy nhiên, để kết thúc **ứng cứu chủ động** một cách có trách nhiệm, cần phân biệt:

- **Phục hồi đã được xác minh:** người dùng thực hiện hành trình quan trọng đúng; lỗi và capacity ở mức chấp nhận.
- **Tính đúng đắn và an toàn:** không còn bất biến dữ liệu/bảo mật đang bị phá hoặc nguy cơ không được kiểm soát.
- **Tính bền vững của workaround:** có thể duy trì trong thời hạn cho phép, hậu quả và chi phí đã được đánh giá.
- **Rủi ro tồn:** có owner, điều kiện kích hoạt, ngưỡng phát hiện và chấp thuận đúng thẩm quyền.
- **Kế hoạch sửa lâu dài:** fix ticket có phạm vi, người phụ trách, hạn, tiêu chí nghiệm thu và phụ thuộc cần hoàn tất.
- **Bàn giao và truyền thông:** ca trực, hỗ trợ và bên liên quan biết chính xác điều gì vẫn chưa hoạt động bình thường.

### Quy tắc quyết định khái niệm

```mermaid
flowchart TD
    A["Ứng cứu đã giảm tác động"] --> B["Xác minh user outcome, safety và downstream"]
    B --> C{"Còn tác động nghiêm trọng / bất biến bị phá?"}
    C -->|Có| D["Giữ ứng cứu, ngăn hại và escalation"]
    C -->|Không| E["Kiểm kê FIX + MIT + RISK"]
    E --> F{"Mỗi MIT active có owner, timebox và restore plan?"}
    F -->|Không| G["Bổ sung owner/runbook hoặc tiếp tục ứng cứu"]
    F -->|Có| H{"Residual risk nằm trong giới hạn và được phê duyệt đúng quyền?"}
    H -->|Không/Unknown| I["Bổ sung evidence, containment hoặc xin quyết định"]
    H -->|Có| J["Chốt snapshot, bàn giao, thông báo"]
    J --> K["IC/người được ủy quyền quyết định closure"]
    K --> L["Theo dõi rủi ro, nghiệm thu fix và gỡ MIT có kiểm soát"]
    G --> E
    I --> E
```

Nếu một biện pháp vẫn làm chậm một quyền lợi theo hợp đồng và sắp vượt deadline, không thể chỉ ghi “risk accepted” thiếu phê duyệt để đóng. Nếu có dấu hiệu thu tiền trùng hoặc sai quyền, ưu tiên containment, đối soát và thủ tục bảo mật/nghiệp vụ phù hợp.

### “Chấp nhận rủi ro” cần những gì?

Ít nhất phải xác định: **người có thẩm quyền chấp nhận, bằng chứng đã xem, giới hạn phạm vi, thời hạn, điều kiện phát hiện vượt ngưỡng và ai chịu trách nhiệm giảm tiếp**. Việc kỹ sư on-call thấy khả năng tái phát thấp không đồng nghĩa bộ phận nghiệp vụ, dữ liệu hoặc an ninh đã chấp thuận.

## 10. Incident Command: từ thay đổi khẩn cấp đến bàn giao có trách nhiệm

### 10.1. Vai trò và quyền quyết định

| Vai trò | Trạng thái bản sửa | Biện pháp tạm thời | Rủi ro còn lại |
|---|---|---|---|
| **Incident Commander** | Xác nhận mục tiêu ứng cứu/điều kiện chốt | Kiểm kê thay đổi vẫn active và người chịu trách nhiệm | Quyết định hoặc escalations việc chấp thuận theo policy; chốt closure |
| **Technical Lead / on-call** | Cung cấp build, config, scope, deploy & SLI evidence | Chủ động điều khiển, thử restore, xác minh hậu quả | Xác định kỹ thuật, trigger, alert và khả năng ứng phó |
| **Data / Security Owner** | Xác minh sửa dữ liệu, quyền, writer, tính nhất quán | Đánh giá biện pháp thay đổi dữ liệu/stateful | Đánh giá các bất biến không được phá và quyền chấp thuận |
| **Product / Business Owner** | Chốt tiêu chí thành công nghiệp vụ | Đánh giá chức năng chậm/tắt, deadline và quyền lợi | Đánh giá hậu quả và chấp thuận đánh đổi thuộc thẩm quyền |
| **Communications Lead** | Diễn đạt đúng “fix chưa/đã xác minh” | Thông báo chức năng còn suy giảm | Truyền thông rủi ro/giới hạn đã xác nhận, không phỏng đoán |
| **Scribe / Incident Recorder** | Lưu liên kết bằng chứng và timeline | Tập hợp danh mục MIT và mốc review | Duy trì risk register, quyết định, người duyệt và version |

Một người có thể kiêm nhiều vai trò trong đội nhỏ, nhưng **không được bỏ qua việc chỉ định ai có thẩm quyền chấp thuận rủi ro** và ai nhận trách nhiệm sau khi IC rời kênh.

### 10.2. Cuộc review trước closure

Một chu trình ngắn:

1. **Technical lead:** “Service đang chạy version nào? Bản sửa nào có bằng chứng production? Cái gì mới là fix candidate?”
2. **On-call/SRE:** “Flag, quota, routing, worker, breaker nào đang khác baseline? Biện pháp nào được cố ý giữ?”
3. **Data/Domain owner:** “Có giao dịch chưa rõ, event thiếu/trùng, replication lag, job quá hạn hoặc quyền truy cập bất thường không?”
4. **Product/Business:** “Phần chức năng suy giảm có còn trong giới hạn và khách hàng cần được hỗ trợ gì?”
5. **Communications:** “Thông báo resolved có phản ánh đúng phần được xác minh và phần chưa phục hồi không?”
6. **IC:** “Từng fix/MIT/risk đã có owner, bằng chứng, mốc review, hành động khi ngưỡng bị vượt chưa? Các ngoại lệ có được chấp thuận?”
7. **Scribe:** Ghi snapshot version, thời gian, người xác nhận và follow-up tickets.

Điểm quan trọng: **trước khi IC kết thúc điều phối, trách nhiệm không được biến mất cùng phòng họp**.

## 11. Tình huống xuyên suốt: checkout khôi phục nhưng retry fix chưa lên production

**Bối cảnh giả định:** Nền tảng thương mại điện tử có Checkout API, Recommendation API, Report workers và database dùng chung. Sau một release, Recommendation phản hồi chậm làm Checkout retry nhiều hơn, trong khi report worker tranh DB connection. Incident Commander điều phối rollback và giảm tải nền. Luồng đặt hàng chính phục hồi, nhưng bản sửa retry lâu dài vẫn đang kiểm thử.

Những mốc và số liệu sau **chỉ minh họa**, không phải metric, SLO hoặc threshold áp dụng chung.

### 11.1. Các mốc quan sát

| Thời gian UTC | Sự kiện và bằng chứng | Diễn giải trạng thái |
|---|---|---|
| 09:03 | Checkout valid completion giảm, p95 và timeout tăng | Sự cố đang gây tác động |
| 09:06 | Alert fires; on-call xác minh và mở incident | Detection/triage |
| 09:10 | Trace cho thấy Recommendation timeout + retry tăng | Giả thuyết kỹ thuật, chưa chứng minh nguyên nhân duy nhất |
| 09:12 | IC duyệt rollback checkout v2 và tạm giảm report concurrency | Hành động mitigation được quyết định |
| 09:16 | Request mới chủ yếu tới v1; report QPS giảm; DB headroom phục hồi | Mitigation có hiệu lực |
| 09:24 | Valid checkout completion và latency đạt ngưỡng đã chốt; dữ liệu được kiểm tra | Luồng chính được xác minh phục hồi |
| 09:32 | Report queue còn 18.000 job, retention đủ theo đánh giá hiện tại | MIT đang có tác dụng phụ được quản lý |
| 09:41 | Bản sửa retry budget hoàn tất code review và staging test | Fix candidate, **chưa** verified production |
| 10:00 | Owner dữ liệu đối soát các checkout pending trong phạm vi được xác định | Data gate có bằng chứng theo snapshot |
| 10:15 | IC review FIX/MIT/RISK, owner nhận các mục còn tồn | Có thể xem xét closure theo policy nếu các gate khác đạt |

### 11.2. Sổ bản sửa tại snapshot 10:15

| ID | Trạng thái đúng | Bằng chứng | Không nên nói | Tiếp theo |
|---|---|---|---|---|
| FIX-01: rollback v2 → v1 | Applied & user recovery verified trong phạm vi đã đo | Deploy revision, route RPS, checkout SLI | “Bug v2 đã được sửa triệt để” | Giữ v1, theo dõi SLO, duy trì rollback window |
| FIX-02: retry budget cho v2 | Validated in staging; production rollout pending | Code review, test retry storm | “Đã sửa production” | Canary v2, đo attempts/original, lỗi và data |
| FIX-03: giảm tranh chấp DB lâu dài | Investigation/action item proposed | Trace/DB lock baseline | “Đã tối ưu database” | Profile, thử tải, đánh giá tách pool/quota |

### 11.3. Danh mục mitigation còn hiệu lực

| ID | Active state | Hậu quả/guardrail | Owner và điều kiện gỡ |
|---|---|---|---|
| MIT-01: routing về v1 | Traffic mới trên v1; v2 được cô lập | Theo dõi session cũ, schema compatibility, SLI v1 | Checkout owner; canary lại v2 sau FIX-02 được xác minh |
| MIT-02: report concurrency giảm | Queue tiếp tục tích công việc nhưng DB ổn | Oldest age, TTL, DLQ, báo cáo quá hạn | Reporting owner; mở theo bậc khi DB có headroom |
| MIT-03: Recommendation optional path OFF | Gợi ý không hiển thị ở một số luồng | Không mất dữ liệu bắt buộc, không bỏ kiểm tra giá | Product owner; thử bật từng cohort khi upstream khỏe |

### 11.4. Rủi ro còn lại

| RISK | Kịch bản | Tác động | Kiểm soát và owner | Quyết định |
|---|---|---|---|---|
| RISK-01 | V2 bật lại trước khi retry policy được kiểm chứng | Retry storm, checkout gián đoạn | Freeze rollout v2, canary gate, alert attempts/original; Checkout owner | Không gỡ MIT-01 cho đến khi gate đạt |
| RISK-02 | Report backlog tăng nhanh hơn năng lực drain | Báo cáo vượt hạn, khách hàng khiếu nại | Queue age/TTL alert, giảm producer nếu cần, quota DB an toàn; Reporting owner | Chỉ chấp nhận trong giới hạn đã phê duyệt |
| RISK-03 | Có checkout pending được callback muộn | Trạng thái giao dịch chưa rõ, nguy cơ retry trùng | Idempotency ID, reconciliation, hỗ trợ; Payment owner | Phải kiểm tra mức rủi ro và phê duyệt đúng policy |
| RISK-04 | Recommendation phải bật lại khi upstream chưa khỏe | Tăng latency/fan-out checkout | Flag OFF, monitoring, staged enable; Product owner | Review theo cửa sổ đã chốt |

**Điểm khó:** Checkout đã khỏe nhưng không có nghĩa cả platform đã trở lại 100% tính năng. Một tổ chức có thể cho phép đóng Incident Command **với các residual đã được quản lý/chấp nhận**; tổ chức khác yêu cầu fully restored. Điều kiện bắt buộc là hồ sơ **không đánh dấu FIX-02 verified**, không ẩn backlog và không để rủi ro dữ liệu chưa kiểm soát.

### 11.5. Thông điệp chốt phù hợp

> “Luồng đặt hàng chính đã được xác minh phục hồi sau khi chuyển về revision ổn định và giới hạn tải nền. Một số chức năng gợi ý và xử lý báo cáo vẫn ở chế độ giảm chức năng có kiểm soát. Bản sửa retry dài hạn đang trong quá trình phát hành và kiểm chứng, chưa triển khai đầy đủ ở production. Backlog và các giao dịch đang đối soát có owner, theo dõi và điều kiện escalation riêng. Trạng thái đóng điều phối sẽ được quyết định theo chính sách closure sau khi xác minh các gate bắt buộc.”

Không ghi “sự cố đã sửa hoàn toàn” khi root cause chưa được sửa hay các biện pháp bảo vệ vẫn đang gánh tác động.

## 12. Tình huống khó: payment timeout và sửa dữ liệu không hoàn nguyên đơn giản

Một Payment worker đã gửi lệnh thu tiền tới gateway nhưng timeout trước khi nhận phản hồi; sau đó consumer retry. Đội ứng trực dừng retry và bật trạng thái `pending reconciliation` cho các giao dịch không rõ. Bản sửa code nhằm dùng idempotency key đã được viết, nhưng chưa hoàn thành kiểm chứng với nhà cung cấp.

**Ghi ba danh mục như sau:**

- **FIX:** Bản sửa idempotency đang ở trạng thái candidate/under validation; chưa khẳng định có hiệu quả end-to-end trong production.
- **MIT:** Tạm dừng retry cho nhóm giao dịch chưa rõ; có owner, số lượng, timeout và quy trình tra cứu/đối soát thay thế.
- **RISK:** Có thể đã thu tiền nhưng trạng thái nội bộ chưa đồng bộ; nguy cơ tạo duplicate charge nếu retry không bảo vệ, tác động tài chính và quyền lợi người dùng.

**Không** đóng tình huống này bằng cách đánh dấu tất cả pending là failed, ACK message hoặc hoàn nguyên code rồi bỏ qua tác dụng đã xảy ra. Cần phân loại theo transaction ID/idempotency key, ledger và phản hồi vendor; công việc bù như hoàn tiền phải được phê duyệt và đối soát. Nếu còn giao dịch **đang được lặp không kiểm soát**, đó là rủi ro an toàn đang diễn ra, không phải residual bình thường để chuyển sang ticket.

### Bằng chứng xác minh cần ghi

| Câu hỏi | Bằng chứng đáng tin | Lỗ hổng cần nói rõ |
|---|---|---|
| Gateway đã thu tiền hay chưa? | Tra cứu transaction ID và event/ledger phía vendor | Response timeout không chứng minh thất bại |
| Có giao dịch trùng? | Idempotency audit, đối soát vendor và sổ nội bộ | Log client có thể bỏ sót callback muộn |
| Retry thật sự đã dừng? | Attempts per logical operation, worker dequeue, policy effective | Tắt retry tại một tầng chưa chặn các tầng khác |
| Bản sửa có an toàn? | Test failure injection, sandbox và canary production theo hợp đồng | Test staging không bao phủ mọi điều kiện vendor |
| Có thể đóng? | Rủi ro được kiểm soát, giao dịch không còn bị gây hại, owner/hạn/duyệt phù hợp | Không có chuẩn chung thay policy thanh toán |

## 13. Tình huống khó: failover database và biện pháp không thể “undo”

Sau sự cố region A, database writer được promote sang region B. Ứng dụng ở B phục vụ tốt, nhưng A vẫn chưa hoàn thành đồng bộ dữ liệu để failback. Đội dự định đóng incident và ghi “rollback available”.

Đây là cách ghi **nguy hiểm** vì:

- Failback không đơn thuần là đảo DNS hay load balancer.
- Sau promote, B có thể đã nhận ghi mới, A chưa có những record ấy.
- Writer ownership, fencing và replication phải được xác minh trước khi đổi vai.
- Một trạng thái DR suy giảm có thể tạo rủi ro lớn nếu region B lại lỗi.

Hồ sơ phù hợp hơn:

| Mục | Trạng thái |
|---|---|
| **FIX/infra change** | Failover sang B đã có hiệu lực và luồng ghi được xác minh trong phạm vi đo |
| **MIT** | B đang phục vụ làm primary tạm hoặc dài hạn theo quyết định; cấu hình route/writer ownership được ghi |
| **RISK** | Giảm khả năng dự phòng cho đến khi DR được phục hồi; RPO/RTO phụ thuộc trạng thái bản sao |
| **Điều kiện an toàn** | Writer fencing, replication, data correctness, failback theo runbook stateful |
| **Owner** | Data Platform/DBA, IC hoặc vai trò chấp thuận rủi ro theo policy |

Có thể đóng ứng cứu khi B phục vụ an toàn và rủi ro DR đã được đánh giá/chấp thuận đúng quyền, tùy quy trình. **Không** được đóng chỉ bằng HTTP 200 nếu vẫn có nguy cơ split-brain hoặc không xác định được writer nào có quyền ghi.

## 14. Tình huống đặc biệt: workaround được giữ quá lâu

Giả sử sau sự cố search cluster, đội tắt indexing và chỉ phục vụ dữ liệu cũ. Người dùng có thể tìm kiếm, 5xx gần như không còn, nên một thành viên cho rằng “dịch vụ đã bình thường”.

Sau vài ngày, chỉ số freshness vượt hợp đồng; người dùng không tìm thấy dữ liệu mới. **Workaround ban đầu đã biến thành nguồn tác động mới**.

Để ngăn việc này:

1. Mỗi MIT active có **mốc review**, nhưng không tự động bật lại nếu hệ thống chưa an toàn.
2. Có cảnh báo **suy giảm chức năng riêng**, chẳng hạn tuổi index, độ mới dữ liệu, queue oldest age.
3. Có owner tại ca trực tiếp theo và một đường khôi phục theo bậc.
4. Có tiêu chí escalation khi vượt thời hạn hoặc quyền lợi khách hàng.
5. Nếu biện pháp phải trở thành trạng thái dài hạn, cần **đánh giá thiết kế/chính sách và thông báo phù hợp**, không để một override tình thế bí mật tồn tại vô hạn.

Một workaround có thể là giải pháp tạm hiệu quả, nhưng **không tự biến thành giải pháp vĩnh viễn chỉ vì chưa ai gỡ**.

## 15. Mẫu runbook YAML: hồ sơ FIX / MIT / RISK tại closure

Mẫu dưới đây là **khung ghi quyết định minh họa**, không phải file cấu hình tự động của incident platform. Giá trị, mức độ và thẩm quyền cần được điền theo SLO, quy trình, luật/chuẩn và tình trạng production thật. Không sao chép số liệu ví dụ thành báo cáo sự cố thực.

```yaml
incident:
  id: "INC-EXAMPLE-2403"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Đóng sự cố"
  title: "Checkout lỗi, giảm tải Recommendation và Reporting"
  severity: "Theo policy SEV nội bộ"
  phase: "closure_review"
  as_of: "2026-11-20T10:15:00Z"
  record_version: 1
  decision_owner: "Incident Commander hoặc vai trò được ủy quyền"
  state:
    core_journey: "RECOVERED_WITH_EVIDENCE"
    full_restoration: "PENDING"
    closure_approval: "NOT_YET_APPROVED"
  evidence:
    - "Link dashboard valid checkout completions/original attempts"
    - "Link reconciliation giao dịch được phân quyền"
    - "Link deployment/feature-flag/change audit"

fixes:
  - id: "FIX-01"
    objective: "Cô lập revision checkout v2 gây tải lỗi"
    mechanism: "Rollback traffic về revision v1"
    artifact: "Tham chiếu image digest và deployment revision"
    scope: "Production region được xác minh"
    status: "VERIFIED_MITIGATION_NOT_ROOT_FIX"
    applied_at: "Timestamp có timezone"
    verified_at: "Mốc và cửa sổ SLI sau rollout"
    evidence:
      - "Runtime routing đến v1"
      - "Valid checkout completions, p95, data guardrails"
    owner: "Checkout On-call"
    next_action: "Giữ v1 an toàn đến khi fix retry được xác minh"

  - id: "FIX-02"
    objective: "Giới hạn retry amplification ở checkout v2"
    mechanism: "Retry budget, backoff/jitter, deadline và idempotency"
    artifact: "Liên kết commit/image digest/test"
    scope: "Staging; production rollout chưa thực hiện"
    status: "VALIDATED_PREPROD_NOT_DEPLOYED"
    evidence:
      - "Test lỗi dependency và thử tải trong staging"
    owner: "Checkout Team"
    next_action: "Canary production, quan sát attempts/original và business SLI"
    due_at: "Ngày đã cam kết qua change ticket"
    acceptance:
      - "Bản sửa chạy ở đúng scope production"
      - "Retry không khuếch đại phụ thuộc dưới failure injection"
      - "Không phát sinh duplicate hoặc missing side effects"

mitigations:
  - id: "MIT-01"
    type: "worker_concurrency_limit"
    scope: "Report consumer production"
    reason: "Giảm tranh DB connection với checkout"
    before: "Giá trị concurrency trước incident và revision"
    current: "Quota thấp hơn theo runbook đã kiểm thử"
    status: "ACTIVE_VERIFIED"
    evidence: "Dequeue/DB QPS thực và checkout SLI"
    business_impact: "Báo cáo có thể hoàn tất chậm"
    safeguards:
      - "Queue durability và oldest age"
      - "Retention, DLQ, deadline và idempotency"
    owner: "Reporting On-call"
    review_at: "Mốc IC chốt và mỗi lần bàn giao"
    restore_preconditions:
      - "Database đủ headroom với tải hiện tại"
      - "Backlog và deadline được kiểm kê"
    restore_steps:
      - "Nới concurrency từng mức"
      - "Đo DB, user SLI, queue age, duplicate/missing"
      - "Dừng nới nếu downstream saturation tăng nguy hiểm"
    linked_risks: ["RISK-01"]

  - id: "MIT-02"
    type: "feature_flag"
    scope: "Recommendation path, production"
    before: "enabled=true ở scope đã xác minh"
    current: "enabled=false; hành vi thực đã xác nhận"
    status: "ACTIVE_VERIFIED"
    business_impact: "Tạm ẩn gợi ý sản phẩm"
    owner: "Product API On-call"
    review_at: "Mốc đánh giá dựa trên sức khỏe Recommendation"
    restore_preconditions:
      - "Dependency và circuit/retry policy an toàn"
      - "Canary và tính đúng đắn dữ liệu đạt tiêu chí"
    linked_risks: ["RISK-02"]

residual_risks:
  - id: "RISK-01"
    scenario: "Backlog báo cáo vượt deadline khi quota thấp"
    scope: "Khách hàng đã yêu cầu export"
    impact: "Báo cáo nhận chậm hoặc không đúng cam kết"
    exposure: "Có backlog, đo oldest age"
    controls: ["MIT-01", "Queue age alert", "Ưu tiên job theo deadline"]
    detection: "Oldest message age, DLQ và report completion"
    escalation: "Theo ngưỡng SLA/retention cụ thể đã phê duyệt"
    treatment: "REDUCE_AND_MONITOR"
    owner: "Reporting Owner"
    acceptance:
      status: "PENDING_OR_APPROVED_PER_POLICY"
      authorized_by: "Tên vai trò/người được phép, không tự giả định"
      as_of: "Thời điểm quyết định"
      expires_at: "Mốc hết hiệu lực phê duyệt"
    mitigation_link: "MIT-01"
    action_link: "Ticket backlog drain"

  - id: "RISK-02"
    scenario: "Bật Recommendation trước khi sửa retry gây tái phát"
    scope: "Product/Checkout shared capacity"
    impact: "Checkout latency, failure rate và DB overload"
    controls: ["MIT-02", "Canary gate", "Retry budget"]
    detection: "Attempts/original, DB pool, valid completions"
    escalation: "Dừng canary, giữ bảo vệ và kích hoạt on-call"
    treatment: "AVOID_UNTIL_FIX_VERIFIED"
    owner: "Checkout Technical Owner"
    acceptance:
      status: "NOT_ACCEPTED_TO_REMOVE_GUARD"
    fix_link: "FIX-02"

closure_handoff:
  required_gates:
    - "User journeys được xác minh phục hồi theo scope"
    - "Dữ liệu/transaction và quyền truy cập an toàn"
    - "Từng active MIT có owner, review và restore plan"
    - "Residual risks có quyết định đúng thẩm quyền"
    - "Monitoring và communications còn hoạt động"
  final_decision: "PENDING_IC_APPROVAL"
  communications: "Thông điệp phản ánh core recovered và phần suy giảm"
  follow_up:
    - "Triển khai/kiểm thử FIX-02"
    - "Drain reporting backlog và gỡ MIT có kiểm soát"
    - "Postmortem không đổ lỗi, bổ sung runbook/diễn tập"
  amendment_policy: "Ghi version và nguyên nhân khi bằng chứng mới xuất hiện"
```

**Lưu ý an toàn:** Đừng ghi token, secret, số thẻ, email khách hàng hay transaction ID nhạy cảm vào hồ sơ chung. Dùng liên kết nguồn có phân quyền và số tổng hợp; để điều tra giao dịch cụ thể trong công cụ phù hợp. Các tên trạng thái trong YAML là **minh họa**, cần ánh xạ sang enum/trạng thái chính thức của tổ chức.

## 16. Một phép kiểm tra cấu trúc hồ sơ trước khi đề xuất closure

Mã giả Python dưới đây giúp minh họa **sự đầy đủ của thông tin** chứ không tự động phê duyệt rủi ro hoặc đóng sự cố:

```python
def check_closure_handoff(record):
    blockers = []

    if record["user_recovery_evidence"] is None:
        blockers.append("Missing verified user outcome evidence")

    if not record["data_safety_verified"]:
        blockers.append("Data safety is not verified")

    for mit in record["active_mitigations"]:
        required = ("owner", "review_at", "restore_plan", "guardrails")
        missing = [key for key in required if not mit.get(key)]
        if missing:
            blockers.append(f"{mit['id']}: missing {', '.join(missing)}")

    for risk in record["residual_risks"]:
        required = ("owner", "scenario", "detection", "escalation")
        missing = [key for key in required if not risk.get(key)]
        if missing:
            blockers.append(f"{risk['id']}: missing {', '.join(missing)}")

        # Một công cụ kiểm tra không thể tự quyết định ai có thẩm quyền.
        if risk.get("requires_approval") and not risk.get("approval_evidence"):
            blockers.append(f"{risk['id']}: approval not evidenced")

    return {
        "ready_for_human_review": len(blockers) == 0,
        "blockers": blockers,
    }
```

`ready_for_human_review=true` **không có nghĩa “an toàn để đóng”**. Dữ liệu đầu vào có thể sai, mức rủi ro có thể không chấp nhận được và những bất biến dữ liệu/bảo mật có thể còn vi phạm. Quyết định closure vẫn dựa trên bằng chứng, chính sách và người có quyền; tự động hóa chỉ giúp không bỏ trống trường quan trọng.

## 17. Truyền thông: tránh bốn kiểu tuyên bố quá mức

### 17.1. “Đã sửa xong”

Nếu chỉ rollback và còn candidate fix chưa production, nên nói:

> “Dịch vụ đã được khôi phục bằng cách quay về phiên bản ổn định. Bản sửa cho cơ chế lỗi đã được chuẩn bị và đang trong quá trình xác minh trước khi triển khai rộng. Chúng tôi tiếp tục theo dõi các chỉ số và sẽ chỉ gỡ biện pháp bảo vệ khi điều kiện an toàn được đáp ứng.”

### 17.2. “Mọi chức năng hoạt động bình thường”

Nếu chức năng gợi ý hoặc báo cáo còn suy giảm:

> “Luồng đặt hàng chính đã phục hồi và được xác minh trong phạm vi giám sát hiện tại. Một số báo cáo có thể nhận chậm do giới hạn xử lý tạm thời. Đội đang theo dõi backlog và sẽ khôi phục theo từng bước khi hạ nguồn có đủ năng lực.”

### 17.3. “Không có rủi ro còn lại”

Nếu còn rủi ro đã chấp thuận hoặc chưa đủ bằng chứng:

> “Các tác động đang diễn ra đã được kiểm soát trong phạm vi xác minh. Một số điều kiện về tải cao điểm và dữ liệu đến muộn tiếp tục được theo dõi với người chịu trách nhiệm và tiêu chí escalation rõ ràng.”

Không công bố chi tiết nội bộ nhạy cảm không cần thiết, nhưng cũng không giấu ảnh hưởng còn tồn đối với khách hàng.

### 17.4. “Đã rollback nên dữ liệu được hoàn nguyên”

Nếu đã có giao dịch commit hoặc external side effects:

> “Ứng dụng đã trở lại phiên bản ổn định. Các thao tác phát sinh trước khi chuyển phiên bản được đối soát riêng; việc rollback code không tự đảo các giao dịch đã thực hiện.”

Những phát biểu này cần được điều chỉnh theo **bằng chứng thật và chính sách thông báo**. Không dự báo ETA hoặc cam kết sửa triệt để khi chưa có cơ sở.

## 18. Chuyển giao sau closure và quản lý trạng thái sống

### 18.1. Từ Incident Command sang owner thường trực

Trước khi giải tán IC, danh mục FIX/MIT/RISK phải được đưa vào **hệ thống theo dõi mà đội thường trực thực sự sử dụng**. Một đoạn chat có thể bị trôi, người tham gia có thể đổi ca; link và owner không được phụ thuộc vào trí nhớ cá nhân.

Handoff tối thiểu nên nói:

- **Hệ thống hiện đang chạy gì?** Release/config/routing/worker mode thực tế.
- **Những thứ chưa sửa:** fix nào pending và đến lúc nào được xem xét.
- **Biện pháp đang giữ:** giá trị hiện tại, lý do và tác dụng phụ.
- **Rủi ro đã biết:** trigger, impact, người chấp nhận, ngưỡng escalation.
- **Điều kiện kiểm tra lại:** review_at, phụ thuộc vendor, chạy qua peak, batch, queue retention.
- **Đường can thiệp:** ai có quyền thay đổi, runbook, guardrail và cách báo sự cố tái diễn.

### 18.2. Sự thật thay đổi theo thời gian

Một hồ sơ closure là **snapshot** ở thời điểm cụ thể. Sau đó, FIX-02 có thể từ `ValidatedPreProd` sang `VerifiedInProd`; MIT-02 có thể được gỡ; RISK-01 có thể giảm do backlog đã tiêu hết. Cần cập nhật nguồn theo dõi **không sửa âm thầm lịch sử**:

1. Giữ version/as-of của quyết định closure.
2. Ghi timestamp, thay đổi, bằng chứng, người phê duyệt và ID liên kết.
3. Khi risk hoặc MIT được đóng, đính kèm **bằng chứng điều kiện gỡ và kiểm chứng sau gỡ**.
4. Nếu phát hiện hại mới hoặc thiếu dữ liệu, kích hoạt on-call/Incident Command theo policy, không chỉ mở lại ticket kiểu hành chính.
5. Đưa dữ kiện mới có ý nghĩa vào postmortem qua amendment, giữ lịch sử kết luận cũ.

### 18.3. Chuyển MIT thành kiểm soát lâu dài khi hợp lý

Đôi khi biện pháp tạm cho thấy một giải pháp kiến trúc tốt, ví dụ tách connection pool báo cáo và checkout hoặc giới hạn retry bằng ngân sách chung. Khi muốn duy trì, **phải đổi trạng thái một cách có chủ đích**: thiết kế, kiểm thử, owner, SLO, theo dõi, chi phí, tài liệu và nghiệm thu. Không để một override ngẫu nhiên tiếp tục chạy chỉ vì “có vẻ ổn”.

## 19. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Ghi “Fixed” khi mới merged PR | Production vẫn lỗi, đội trực ngừng bảo vệ sớm | Tách merged, deployed, effective và verified |
| Coi rollback là permanent fix | Release lỗi vẫn còn, bug chưa được xử lý | Ghi rollback là mitigation, tạo fix candidate riêng |
| Không ghi giá trị config trước/sau | Không biết hệ thống đang ở chế độ nào | Lưu revision, scope và hiệu lực thực |
| Workaround không có owner và hạn review | Flag OFF/worker pause tồn tại vô hạn | MIT inventory với review, restore plan và escalation |
| Gỡ mọi workaround cùng lúc sau closure | Retry storm, cache miss, backlog burst | Gỡ theo giai đoạn, có guardrail và ngưỡng dừng |
| Chỉ báo màu rủi ro “Medium” | Không biết trigger, impact, người chấp nhận | Mô tả scenario, phơi nhiễm, owner và phát hiện |
| Đánh dấu UNKNOWN là ACCEPTED | Che thiếu telemetry hoặc bất biến dữ liệu | Bổ sung bằng chứng và xin phê duyệt đúng quyền |
| Chuyển việc dữ liệu đang sai thành follow-up thường | Hại tiếp diễn khi IC đã giải tán | Ngăn hại/đối soát/escalation trước closure |
| Chỉ đo HTTP 200 và CPU | Giấu rejected, pending, duplicate transactions | Đo hành trình gốc và kết quả dữ liệu |
| Bỏ qua tác động của bản sửa lên vùng khác | Đích nhận tải có thể quá tải, tenant khác lỗi | Theo dõi cross-region/tenant/downstream |
| Ghi “risk accepted” nhưng không có người phê duyệt | Rủi ro thực tế chưa được chấp thuận | Gắn quyết định, giới hạn, thời hạn và authority |
| Cho rằng rollback code hoàn tác dữ liệu | External side effects còn nguyên | Đối soát, correction/compensation theo nghiệp vụ |
| Không cập nhật trạng thái sau closure | Hồ sơ sống và snapshot mâu thuẫn | Versioning, audit trail và cập nhật có liên kết |
| Đóng alert để yên tĩnh rồi đóng incident | Mất khả năng phát hiện tái phát | Kiểm tra alert route và monitor residual risk |

## 20. Bài tập thực hành

**Tình huống A — PR đã merged, có được ghi fixed?** Một bug gây timeout checkout đã được sửa trong nhánh chính và kiểm thử staging, nhưng production vẫn đang chạy revision cũ. Người phụ trách muốn đánh dấu `FIX-01=RESOLVED`.

*Gợi ý:* Ghi chính xác trạng thái `validated pre-prod`, production pending. Nếu checkout đang khỏe nhờ rollback, báo **core recovered via rollback**, không nói bug đã được kiểm chứng production. Phải có owner rollout/canary và guardrails.

**Tình huống B — Feature flag OFF không có thời hạn.** Recommendation bị tắt trong sự cố. Một tháng sau có người muốn bật lại để trả chức năng nhưng không biết vì sao tắt, dependency có khỏe hay không.

*Gợi ý:* MIT thiếu owner, review_at, điều kiện gỡ và nguồn bằng chứng. Không tự bật ON. Xác minh cause và capacity, thử một cohort nhỏ, đo latency/fan-out và giữ ngưỡng dừng. Cập nhật danh mục trước khi đổi.

**Tình huống C — Report queue tăng.** Giảm concurrency giúp checkout ổn định. Queue còn 150.000 report jobs; producer tăng 400 job/giây, consumer xử lý an toàn 600 job/giây sau khi mở lại.

*Gợi ý:* Công suất ròng khoảng 200 job/giây, thời gian drain backlog lý thuyết \(150.000/200=750\) giây nếu tải và tốc độ không đổi. Kiểm tra oldest age, retention, SLA, DLQ, quota database. Chỉ accepted residual nếu có năng lực, owner và phê duyệt theo policy.

**Tình huống D — Scale-out có hiệu quả cục bộ nhưng DB sát trần.** Sau tăng pod, app CPU hạ và latency giảm tạm, nhưng DB connections tăng từ 60% lên 96% ngân sách an toàn. Một người muốn ghi “FIX verified”.

*Gợi ý:* Đánh giá guardrail downstream chưa đạt. Dừng scale mở rộng, xem connection budget, retry, completed valid transactions và rủi ro tái phát. Trạng thái cần phản ánh **hiệu quả cục bộ nhưng chưa ổn định toàn tuyến**.

**Tình huống E — Payment worker đã ngừng retry nhưng còn 40 giao dịch unknown.** Không thấy thu tiền trùng trong logs ứng dụng; vendor callbacks chưa đến đủ.

*Gợi ý:* Không đánh dấu rủi ro “0%” hoặc tất cả failed. Ghi rủi ro chưa rõ có owner đối soát, nguồn vendor/ledger và quy tắc chống retry mù; xem rủi ro còn đang gây hại hay đã được cách ly an toàn và phê duyệt theo policy.

**Tình huống F — Failback writer sau closure.** Region B đã làm primary mới, A phục hồi. Nhóm muốn đưa routing về A theo nút Undo để “gỡ workaround”.

*Gợi ý:* Failback stateful không phải đảo config đơn giản. Cần writer ownership, fencing, replication, RPO, schema và runbook riêng. Giữ trạng thái B an toàn nếu điều kiện chưa đủ; ghi DR residual risk và owner.

**Tình huống G — Rủi ro “Medium” không có trigger.** Ticket ghi “Risk of recurrence: Medium” nhưng không có monitor, owner hoặc cảnh báo.

*Gợi ý:* Chưa phải risk register hữu dụng. Viết lại theo *nếu–thì–tác động*, gắn phạm vi và tín hiệu, kế hoạch giảm, người chấp thuận và thời hạn. Nếu không thể giám sát rủi ro nghiêm trọng, cân nhắc chưa đóng.

**Tình huống H — Đã khôi phục checkout, gợi ý vẫn tắt.** IC chuẩn bị gửi thông báo “Mọi tính năng đã khôi phục hoàn toàn” dù flag Recommendation vẫn OFF.

*Gợi ý:* Phải phân biệt core recovered với fully restored. Thông điệp nên nêu gợi ý vẫn suy giảm và cách theo dõi. Đóng theo policy cho accepted residual nếu phù hợp, không tuyên bố toàn bộ chức năng bình thường.

**Tình huống I — Sau closure phát hiện retry bản sửa gây duplicate.** Bản sửa được đánh `verified in production` sau canary, nhưng một ngày sau đối soát tìm thấy bản ghi trùng ở trường hợp hiếm.

*Gợi ý:* Cập nhật bản ghi có version và bằng chứng mới; bảo vệ dữ liệu, đánh giá rollback/roll forward an toàn và kích hoạt ứng cứu theo policy. Không tự xóa nhãn VERIFIED cũ khỏi lịch sử như thể chưa từng xác minh trong phạm vi canary; cần ghi giới hạn bằng chứng và sự kiện mới.

## 21. Checklist dùng khi chốt và bàn giao

**Bản sửa**

- [ ] Mỗi FIX có mục tiêu/cơ chế lỗi, artifact, release/config revision, scope và owner.
- [ ] Phân biệt `proposed / pre-prod validated / deployed / effective / verified / monitored`.
- [ ] Có bằng chứng production tương ứng với phạm vi, SLI người dùng và safety guardrails.
- [ ] Bản sửa dữ liệu/schema có đối soát và đánh giá khả năng đảo ngược.
- [ ] Fix chưa hoàn thành có ticket, hạn, kế hoạch thử nghiệm/rollout và tiêu chí nghiệm thu.

**Biện pháp tạm thời**

- [ ] Liệt kê đầy đủ feature flags, routing, rate/concurrency limit, paused jobs, retry, breaker và thao tác thủ công còn active.
- [ ] Ghi giá trị trước–sau, nơi áp dụng, thời điểm có hiệu lực và tác dụng phụ đang chấp nhận.
- [ ] Mỗi MIT có owner, mốc review, monitor, điều kiện gỡ và runbook có guardrail.
- [ ] Gỡ mitigation theo từng mức, không tạo tải dồn hoặc xóa việc đã được tiếp nhận.
- [ ] Không tự quay về trạng thái cũ nếu nó có thể tái tạo lỗi hoặc không tương thích dữ liệu.

**Rủi ro còn lại**

- [ ] Mô tả kịch bản kích hoạt, hậu quả, đối tượng bị ảnh hưởng và mức phơi nhiễm/độ chắc chắn.
- [ ] Gắn mitigation liên quan, tín hiệu phát hiện, ngưỡng escalation và owner.
- [ ] Rủi ro dữ liệu, bảo mật, writer ownership và nghĩa vụ pháp lý được đánh giá theo thẩm quyền.
- [ ] Accepted risk có người chấp thuận, giới hạn, thời hạn và điều kiện đánh giá lại.
- [ ] Không đánh dấu UNKNOWN thành PASS hoặc chuyển tác động đang gây hại thành ticket thường.

**Closure, truyền thông và theo dõi**

- [ ] IC hoặc người được ủy quyền xác nhận user recovery, data safety, technical stability và các closure gates.
- [ ] Hồ sơ FIX/MIT/RISK dùng snapshot `as_of`, liên kết nguồn và version.
- [ ] Mọi việc còn lại được giao cho hệ thống theo dõi sống với owner/hạn và đường escalation.
- [ ] Alert/monitoring hoạt động; ca trực sau biết điều kiện kích hoạt ứng cứu trở lại.
- [ ] Thông báo nội bộ và khách hàng nói rõ chức năng đã phục hồi, phần còn suy giảm và điều chưa xác minh.
- [ ] Postmortem không đổ lỗi, cải tiến runbook và diễn tập đã có người phụ trách.

## Ghi nhớ

**Đóng sự cố có trách nhiệm không đòi hỏi giả vờ rằng mọi thứ đã được sửa triệt để.** Nó đòi hỏi một bản chốt trung thực, có bằng chứng: **bản sửa đang ở trạng thái nào, biện pháp tạm nào vẫn được dùng, và rủi ro nào còn tồn cùng người chịu trách nhiệm**. Một release đã merged không phải một fix đã kiểm chứng production; một rollback khôi phục luồng chính không tự đảo dữ liệu; một feature flag OFF hiệu quả vẫn phải có điều kiện gỡ; một residual risk không thể chỉ là màu xanh/vàng/đỏ.

Trong Incident Command, hãy gắn **mỗi kết luận với phạm vi, timestamp, nguồn, owner và bước tiếp theo**. Chỉ kết thúc điều phối khi tác động đang diễn ra và bất biến an toàn đã được kiểm soát theo chính sách, mọi workaround có vòng đời, những rủi ro còn lại được quản lý và truyền thông chính xác. Sau closure, theo dõi các FIX/MIT/RISK tiếp tục qua chủ sở hữu thường trực, postmortem không đổ lỗi, runbook và diễn tập — để sự cố thật sự để lại một hệ thống dễ vận hành và đáng tin hơn.
