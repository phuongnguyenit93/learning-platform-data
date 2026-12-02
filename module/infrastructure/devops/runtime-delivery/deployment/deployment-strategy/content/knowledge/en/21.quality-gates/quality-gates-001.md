# Xác định cổng kiểm soát trước, trong và sau triển khai

## 1. Cổng kiểm soát bảo vệ release như thế nào?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Một chiến lược triển khai mô tả cách thay phiên bản và chuyển traffic; cổng kiểm soát (quality gate) xác định bằng chứng nào phải đạt trước khi release được đi tiếp.

Cổng kiểm soát là một điều kiện có thể kiểm tra, gắn với một giai đoạn và một quyết định phát hành. Gate có thể chạy tự động trong CI/CD, được đánh giá bởi hệ thống quan sát hoặc cần người có trách nhiệm phê duyệt. Mục tiêu là phát hiện lỗi trước khi phạm vi ảnh hưởng tăng lên, dừng rollout khi có tín hiệu xấu và xác nhận release hoạt động đúng sau khi nhận traffic thật.

Một pipeline có thể build thành công nhưng artifact chưa an toàn để production. Unit test có thể đạt nhưng migration không tương thích với phiên bản cũ. Pod có thể Ready nhưng request nghiệp vụ vẫn lỗi. Canary có thể có error rate thấp nhưng số mẫu quá ít để kết luận. Vì vậy, chất lượng release cần được đánh giá xuyên suốt ba giai đoạn:

- **Trước triển khai:** xác nhận artifact, kiểm thử, cấu hình, bảo mật, dữ liệu, capacity và kế hoạch phục hồi đã sẵn sàng.
- **Trong triển khai:** xác nhận từng bước rollout, health, routing, warm-up, traffic và metric không vượt guardrail.
- **Sau triển khai:** xác nhận release tiếp tục hoạt động production, nghiệp vụ đúng, không còn lỗi tồn đọng và có thể kết thúc cửa sổ quan sát.

Sau bài học, người học có thể:

1. Giải thích vai trò của quality gate trong quy trình release.
2. Phân biệt gate trước, trong và sau triển khai.
3. Xây dựng tiêu chí PASS, FAIL, WAIT và ngoại lệ có kiểm soát.
4. Chọn bằng chứng và nguồn dữ liệu phù hợp cho từng gate.
5. Đặt threshold dựa trên SLO, baseline và mức rủi ro.
6. Kết hợp kiểm thử tự động, phân tích canary và phê duyệt thủ công.
7. Thiết kế hành vi pause, abort, rollback hoặc roll forward.
8. Áp dụng gate cho Recreate, Rolling Update, Blue-Green và Canary.
9. Lưu lại quyết định, người phê duyệt và bằng chứng release.

## 2. Một quality gate tốt cần có những thành phần nào?

Một gate không nên chỉ là một câu “đã kiểm tra”. Nó cần xác định rõ điều kiện, dữ liệu đầu vào, thời điểm đánh giá và hành động khi không đạt.

Mỗi gate nên mô tả:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Gate ngăn loại rủi ro nào? |
| Phạm vi | Áp dụng cho service, release, environment hay cohort nào? |
| Điều kiện | Những tiêu chí nào phải đúng? |
| Nguồn bằng chứng | Test report, scan, metric, log, trace hay approval nào chứng minh? |
| Threshold | Ngưỡng định lượng hoặc tiêu chí định tính là gì? |
| Cửa sổ đánh giá | Đo trong bao lâu, với bao nhiêu mẫu? |
| Owner | Ai sở hữu tiêu chí và ai quyết định ngoại lệ? |
| Kết quả | PASS, FAIL, WAIT hay SKIP theo policy? |
| Hành động | Tiếp tục, chờ, pause, abort, rollback hay roll forward? |
| Audit | Lưu release ID, thời điểm, kết quả và bằng chứng ở đâu? |

Ví dụ, gate “Canary error rate” cần chỉ rõ service và release nào, traffic candidate nào được tính, so với stable hay baseline nào, đo trong cửa sổ bao lâu, mẫu tối thiểu là bao nhiêu, ngưỡng lỗi nào kích hoạt pause và ai được quyền override.

### 2.1. PASS, FAIL, WAIT và SKIP

Nên có trạng thái kết quả rõ ràng:

- **PASS:** có đủ bằng chứng và mọi điều kiện bắt buộc đạt.
- **FAIL:** có bằng chứng vi phạm một điều kiện bắt buộc.
- **WAIT:** chưa đủ mẫu, telemetry chưa sẵn sàng hoặc một tác vụ còn đang chạy.
- **SKIP:** gate không áp dụng theo policy đã định nghĩa và có lý do được ghi nhận.

WAIT không phải PASS. Hết timeout khi đang WAIT không nên tự động biến thành PASS. Tùy mức rủi ro, timeout nên làm gate FAIL hoặc giữ release ở trạng thái cần người xử lý.

SKIP không được dùng để bỏ qua một gate đang fail. Ví dụ, nếu release không thay đổi database, migration gate có thể được đánh dấu not applicable theo metadata release. Nếu release có migration nhưng migration job chưa chạy, không thể SKIP chỉ để pipeline tiếp tục.

### 2.2. Hard gate và advisory gate

**Hard gate** chặn release khi không đạt. Ví dụ:

- Unit/integration test bắt buộc thất bại.
- Image chưa được ký hoặc provenance không hợp lệ theo policy.
- Migration phá tương thích với phiên bản đang chạy.
- Critical vulnerability vượt ngưỡng chấp nhận.
- Canary vi phạm error budget hoặc guardrail nghiệp vụ.
- Không có phương án phục hồi cho thay đổi dữ liệu có rủi ro cao.

**Advisory gate** cung cấp cảnh báo hoặc thông tin để người vận hành cân nhắc. Ví dụ:

- Coverage giảm nhẹ nhưng vẫn trên ngưỡng tối thiểu.
- Một cảnh báo non-blocking chưa ảnh hưởng runtime.
- Tài liệu release thiếu phần không bắt buộc.

Không nên biến mọi cảnh báo thành hard gate. Nếu gate quá nhạy hoặc thường xuyên false positive, đội ngũ sẽ tìm cách bypass. Ngược lại, các rủi ro nghiêm trọng phải có hard gate rõ ràng.

### 2.3. Gate phải có owner

Mỗi tiêu chí cần có người chịu trách nhiệm:

- Engineering owner: correctness và khả năng tương thích.
- Security owner: vulnerability, secret, image provenance và policy.
- Platform/SRE: health, capacity, rollout và observability.
- Data owner: schema, migration, backfill và restore.
- Product/business owner: luồng nghiệp vụ và trải nghiệm khách hàng.
- Release manager hoặc người trực: quyết định triển khai và xử lý ngoại lệ theo quyền được giao.

Nếu không có owner, gate dễ trở thành một bước pipeline không ai duy trì hoặc một cảnh báo bị bỏ qua.

## 3. Kiến trúc các cổng kiểm soát theo vòng đời release

Một release có thể đi qua các giai đoạn sau:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Pre-deployment gates"]
    B --> C{"All required gates PASS?"}
    C -->|No| X["Block / Fix / Re-run"]
    C -->|Yes| D["Deploy to initial scope"]
    D --> E["In-deployment gates"]
    E --> F{"Health and guardrails PASS?"}
    F -->|WAIT| W["Hold / Observe"]
    W --> E
    F -->|FAIL| R["Pause / Abort / Rollback"]
    F -->|PASS| G["Promote next stage"]
    G --> H["Post-deployment gates"]
    H --> I{"Stable and business-correct?"}
    I -->|No| R
    I -->|Yes| J["Release complete"]
~~~

Trong pipeline thực tế, một số gate có thể chạy song song, nhưng các bước phụ thuộc cần được tuần tự hóa. Ví dụ, không thể chạy smoke test trên candidate trước khi backend đã đăng ký và nhận traffic thử nghiệm; không thể promote canary trước khi có đủ dữ liệu quan sát.

### 3.1. Không phải mọi release đều cần cùng một gate

Phạm vi gate nên dựa trên thay đổi:

- Chỉ thay đổi text hoặc tài liệu có thể dùng bộ gate nhẹ hơn.
- Thay đổi code xử lý request cần test, security scan và runtime health.
- Thay đổi schema cần compatibility, migration và dữ liệu.
- Thay đổi network, ingress hoặc service mesh cần kiểm tra routing và rollback hạ tầng.
- Thay đổi authentication/authorization cần kiểm tra bảo mật và phân quyền.
- Thay đổi có blast radius lớn cần canary hoặc phê duyệt theo risk policy.

Một risk classification giúp chọn gate phù hợp mà không làm mọi release đều phải qua quy trình nặng nhất.

## 4. Pre-deployment gates: kiểm soát trước khi đưa artifact vào môi trường

Pre-deployment gate kiểm tra những gì có thể xác minh trước khi thay đổi runtime production. Kết quả cần gắn với artifact bất biến để tránh kiểm thử một build rồi deploy một build khác.

### 4.1. Source và change gate

Trước khi build hoặc release:

- Pull request đã được review theo chính sách repository.
- Branch protection và required checks đã đạt.
- Thay đổi có ticket/issue hoặc release record phù hợp.
- Không có file ngoài phạm vi hoặc secret bị commit.
- API contract và migration thay đổi đã được review.
- Các dependency và license được kiểm tra theo policy.

Review không chỉ là số lượng approvals. Người review cần hiểu ảnh hưởng tới API, database, event, session, security và vận hành.

### 4.2. Build và artifact gate

Artifact cần được build một cách tái lập và có thể truy xuất nguồn gốc:

- Build hoàn tất với toolchain và dependency đã xác định.
- Không dùng dependency hoặc base image không được phép.
- Image/package có digest bất biến.
- SBOM được tạo theo yêu cầu.
- Artifact được ký hoặc attestation được tạo nếu policy yêu cầu.
- Build metadata ghi commit, branch, build ID và toolchain.
- Artifact được lưu trong registry/repository tin cậy.

Không deploy bằng tag mutable như `latest` nếu cần bảo đảm chính xác artifact đã qua kiểm thử. Pipeline nên promote cùng một digest qua staging và production thay vì build lại một artifact khác ở mỗi environment.

### 4.3. Test gate

Bộ kiểm thử có thể bao gồm:

| Loại kiểm thử | Phát hiện | Gate thường dùng |
|---|---|---|
| Unit test | Lỗi logic ở đơn vị nhỏ | Hard gate cho test bắt buộc |
| Integration test | Lỗi tương tác database, queue, cache, API | Hard gate cho luồng quan trọng |
| Contract test | Producer/consumer hoặc API không tương thích | Hard gate với contract đã công bố |
| Component test | Hành vi service trong môi trường cô lập | Theo mức rủi ro |
| End-to-end test | Luồng nghiệp vụ xuyên service | Hard gate cho luồng critical |
| Regression test | Hành vi cũ bị phá vỡ | Theo phạm vi thay đổi |
| Performance test | Latency, throughput, resource regression | Hard gate khi thay đổi có ảnh hưởng hiệu năng |
| Resilience test | Timeout, retry, failover, dependency failure | Theo mức độ critical |
| Migration test | Schema/data conversion và rollback/forward path | Hard gate khi có thay đổi DB |

Không nên chỉ dùng tổng tỷ lệ test pass. Một test critical fail không thể được bù bằng hàng nghìn test không liên quan thành công. Kết quả cần chỉ rõ suite bắt buộc, test bị skip, flaky test và lý do.

### 4.4. Security gate

Security gate có thể kiểm tra:

- SAST và lỗi code có mức độ nghiêm trọng cao.
- Dependency vulnerability và package provenance.
- Container image scan.
- Secret scanning.
- IaC/Kubernetes manifest policy.
- Quyền IAM/RBAC và cấu hình network.
- SBOM và license compliance.
- Image signature và nguồn build.

Threshold cần gắn với severity, exploitability, môi trường và thời hạn xử lý. Không phải mọi CVE đều có cùng mức rủi ro; nhưng ngoại lệ phải có owner, lý do, phạm vi ảnh hưởng và thời hạn hết hiệu lực. Không để exception vô thời hạn.

### 4.5. Configuration gate

Kiểm tra cấu hình theo environment trước deploy:

- Required environment variables tồn tại.
- Secret reference hợp lệ và có quyền truy cập.
- Feature flag mặc định đúng.
- Resource request/limit và replica phù hợp.
- Probe endpoint và timeout hợp lệ.
- Service selector, port, ingress route và network policy đúng.
- Không có cấu hình debug hoặc test endpoint không được phép.
- Config schema tương thích với artifact.

Nên validate config trước khi áp dụng. Một ứng dụng có thể build và test tốt nhưng crash loop vì thiếu secret hoặc sai config production.

### 4.6. Database và data compatibility gate

Nếu release có migration hoặc thay đổi truy vấn:

- Migration đã được review và kiểm thử trên dữ liệu tương đương.
- Schema mới tương thích với binary đang chạy trong giai đoạn mixed-version.
- Backfill có batch, checkpoint và khả năng resume.
- Index/constraint có kế hoạch tránh lock không cần thiết.
- Migration Job có concurrency control.
- Có kiểm tra row count, nullability và dữ liệu sau migration.
- Có quyết định rollback code, down migration hoặc forward fix.
- Backup/PITR được kiểm tra nếu mức rủi ro yêu cầu.

Không nên chạy destructive migration trước khi mọi reader/writer đã chuyển. Với expand–migrate–contract, pre-deployment gate xác nhận giai đoạn expand và code tương thích đã sẵn sàng; contract có thể được giữ lại tới release riêng sau khi hết rollback window.

### 4.7. Release readiness gate

Trước khi bấm deploy production, xác nhận:

- Artifact và digest chính xác.
- Release notes và phạm vi thay đổi đã rõ.
- Owner và người trực đã được xác định.
- Capacity và quota đủ cho chiến lược rollout.
- Dashboard, alert và log sẵn sàng.
- Runbook, rollback hoặc forward-fix plan đã được chuẩn bị.
- Các dependency liên quan đang ở trạng thái phù hợp.
- Maintenance window hoặc change freeze được tuân thủ nếu có.
- Gate thủ công cần thiết đã được ghi nhận.

Đây là gate tổng hợp, không thay thế các kiểm tra kỹ thuật chi tiết ở trên.

## 5. In-deployment gates: kiểm soát khi rollout đang diễn ra

Trong khi deploy, gate cần đánh giá trạng thái runtime và traffic. Các điều kiện này thay đổi theo thời gian, nên cần cửa sổ quan sát và hành động rõ ràng.

### 5.1. Deployment progress gate

Kiểm tra:

- Pod/instance mới được tạo thành công.
- Image pull và container startup thành công.
- Startup probe đạt.
- Warm-up hoàn tất theo readiness contract.
- Pod Ready và endpoint được công bố.
- Backend registration/target health đạt nếu có.
- Deployment rollout tiến triển trong deadline.
- Không có Pod Pending, CrashLoopBackOff hoặc OOM bất thường.

Không chỉ nhìn số replica desired và available. Cần đối chiếu release ID/digest trên các Pod thực tế để xác nhận đúng artifact.

### 5.2. Smoke test gate

Smoke test kiểm tra một số đường đi thiết yếu sau khi backend đã được đưa vào môi trường:

- Health endpoint qua đúng network path.
- Authentication và authorization cơ bản.
- Một request đọc dữ liệu.
- Một thao tác ghi an toàn trên dữ liệu test.
- Kết nối tới database/cache/queue cần thiết.
- Route qua ingress hoặc gateway.
- Response có version/release metadata để xác nhận request đến đúng candidate.

Smoke test phải tránh side effect thật. Với thao tác ghi, dùng tenant/test data, idempotency key và cleanup có kiểm soát.

### 5.3. Traffic routing gate

Xác minh traffic thực tế:

- Candidate nhận đúng tỷ lệ hoặc cohort đã cấu hình.
- Stable vẫn nhận phần traffic dự kiến.
- Không có request đi tới backend chưa healthy.
- Tenant/user không bị đổi cohort ngẫu nhiên.
- Session, connection và message routing hoạt động đúng.
- Không có traffic bypass gateway hoặc policy ngoài dự kiến.

Cấu hình route chỉ là ý định. Access log, metric theo version và synthetic request mới chứng minh traffic thực sự đi đúng nơi.

### 5.4. Health gate

Health gate theo dõi:

- Pod readiness và restart count.
- 4xx/5xx theo route và version.
- Timeout, connection error và retry.
- p50/p95/p99 latency.
- CPU, memory, throttling và saturation.
- Database connection, query latency và lock.
- Queue lag, retry và DLQ.
- Cache hit/miss, eviction và error.
- Dependency health và circuit breaker state.

Health cần được đánh giá ở cả candidate và toàn hệ thống. Candidate có thể khỏe riêng nhưng tạo tải quá mức lên database dùng chung.

### 5.5. Canary analysis gate

Canary analysis so sánh candidate với stable hoặc baseline trong một cửa sổ đã định nghĩa. Có thể so sánh:

- Error rate.
- Latency distribution.
- Throughput.
- Resource usage.
- Business success rate.
- Tỷ lệ retry và timeout.
- Chỉ số theo tenant/segment/region.

Phải có minimum sample size. Nếu candidate chỉ nhận 10 request, 0 lỗi không đủ để kết luận an toàn. Khi traffic thấp, kéo dài cửa sổ hoặc dùng synthetic test phù hợp, nhưng không giả vờ có đủ bằng chứng.

Canary không nên chỉ có một metric tổng hợp. Một lỗi chỉ ảnh hưởng một tenant lớn hoặc một route quan trọng có thể bị che bởi traffic lành mạnh ở nơi khác.

### 5.6. Capacity gate

Khi rollout tăng số Pod hoặc traffic candidate:

- Tổng CPU/memory vẫn nằm trong capacity.
- Node còn đủ tài nguyên cho maxSurge.
- Database connection pool không vượt giới hạn.
- Redis, broker và downstream service không bị quá tải.
- Autoscaler có thể phản ứng trong thời gian cần thiết.
- Có headroom cho failure của một zone hoặc node.
- Warm-up không tạo spike vượt ngưỡng.

Một rollout có thể làm tăng tài nguyên tạm thời đáng kể. Cần đánh giá cả steady-state và surge capacity.

## 6. Post-deployment gates: xác nhận sau khi traffic đã chuyển

Post-deployment gate xác nhận release tiếp tục hoạt động sau khi rollout hoàn tất. Không nên đánh dấu release thành công ngay khi Deployment báo Available.

### 6.1. Stability window

Đặt một cửa sổ quan sát sau khi promote. Thời lượng phụ thuộc:

- Tần suất request.
- Chu kỳ nghiệp vụ.
- Thời gian xử lý background job.
- Batch schedule.
- Độ trễ event/queue.
- Mức độ quan trọng của dịch vụ.

Một API nhiều traffic có thể có đủ mẫu sau vài phút. Một batch chạy mỗi ngày cần cửa sổ dài hơn hoặc kiểm thử tương đương. Không chọn thời gian cố định chỉ vì pipeline cần hoàn tất nhanh.

### 6.2. Business correctness gate

Theo dõi kết quả nghiệp vụ, ví dụ:

- Tỷ lệ checkout hoàn tất.
- Tỷ lệ thanh toán thành công.
- Tỷ lệ tạo đơn và xử lý đơn.
- Tính chính xác của hóa đơn.
- Số giao dịch duplicate hoặc bị bỏ sót.
- Tỷ lệ workflow hoàn thành.
- Độ trễ cập nhật read model.
- Số ticket hoặc complaint liên quan release.

Một release có 5xx thấp vẫn có thể sai nghiệp vụ nếu trả HTTP 200 nhưng tính sai tiền hoặc cập nhật sai trạng thái. Business gate cần kiểm tra dữ liệu và outcome, không chỉ status code.

### 6.3. Data integrity gate

Sau deploy, kiểm tra:

- Row count hoặc record count có bất thường không.
- Tổng giá trị hoặc invariant nghiệp vụ có còn đúng không.
- Không có orphan record ngoài dự kiến.
- Migration/backfill hoàn tất và có thể đối chiếu.
- Event được publish/consume đúng số lượng.
- Không tăng duplicate, missing event hoặc DLQ.
- Read/write giữa phiên bản cũ và mới không tạo sai lệch.

Với dữ liệu lớn, có thể dùng sampling, checksum, reconciliation theo batch hoặc truy vấn invariant thay vì quét toàn bộ dữ liệu trên production trong giờ cao điểm.

### 6.4. Security and access gate

Xác nhận sau rollout:

- Authentication và authorization hoạt động.
- Không có truy cập trái phép hoặc tenant data leakage.
- Secret và token không xuất hiện trong log.
- Audit event được ghi.
- Rate limit và abuse protection còn hiệu lực.
- Không có endpoint debug hoặc quyền tạm thời bị mở ngoài ý muốn.

### 6.5. Release closure gate

Chỉ đóng release khi:

- Các ring/cohort cần thiết đã được promote.
- Stability window đạt.
- Business/data integrity đạt.
- Không còn alert nghiêm trọng chưa xử lý.
- Background job và queue đã ổn định.
- Runbook và release record cập nhật.
- Artifact cũ được giữ theo retention policy cần thiết.
- Cửa sổ rollback và điều kiện dọn tài nguyên được xác định.

Release closure không nhất thiết xóa ngay phiên bản cũ. Blue-Green có thể cần giữ pool cũ trong thời gian rollback; schema/session cũ có thể cần giữ lâu hơn do retention.

## 7. Đặt threshold có căn cứ

Gate chỉ hữu ích khi threshold phản ánh rủi ro thực tế. Threshold quá lỏng bỏ lọt lỗi; threshold quá chặt gây false positive và chặn release lành mạnh.

### 7.1. Dựa trên SLO và error budget

Nếu service có SLO availability, gate có thể kiểm tra tỷ lệ lỗi candidate và tác động toàn hệ thống so với error budget. Không nên dùng một con số chung cho mọi service. API thanh toán, trang nội bộ và batch analytics có mức độ quan trọng khác nhau.

Có thể đặt:

- Hard threshold: vượt ngưỡng thì pause/abort.
- Warning threshold: cần quan sát hoặc review thêm.
- Recovery threshold: điều kiện để resume sau khi pause.

Threshold phải có owner và thời điểm review. SLO thay đổi thì policy gate cần được cập nhật theo.

### 7.2. So sánh với baseline

Candidate nên được so với stable trong cùng khoảng thời gian và cùng loại traffic khi có thể. Cần điều chỉnh yếu tố:

- Ngày trong tuần và giờ cao điểm.
- Tenant/segment.
- Route và loại request.
- Khu vực và dependency.
- Traffic volume và mix.
- Batch hoặc campaign đang diễn ra.

So sánh p95 giữa hai nhóm có cơ cấu request khác nhau có thể dẫn tới kết luận sai. Nếu candidate chỉ nhận request nhẹ, latency thấp không chứng minh nó chịu được tải thực.

### 7.3. Minimum sample và confidence

Một tỷ lệ phần trăm không có mẫu số có thể gây hiểu nhầm. 1 lỗi trên 10 request là 10%; 100 lỗi trên 100.000 request là 0,1%. Tác động thực tế và độ chắc chắn khác nhau.

Gate cần xác định:

- Minimum request count hoặc transaction count.
- Minimum duration.
- Phân đoạn theo route/tenant/region quan trọng.
- Cách xử lý traffic thấp.
- Khi nào dùng confidence interval hoặc phương pháp thống kê.
- Khi nào không đủ dữ liệu để quyết định.

Không promote chỉ vì thời gian đã hết nếu minimum sample chưa đạt. Kết quả đúng lúc đó là WAIT.

### 7.4. Ví dụ threshold minh họa

| Chỉ số | Warning | Hard gate minh họa | Ghi chú |
|---|---:|---:|---|
| Candidate 5xx | Tăng 10% tương đối | Vượt 2% và đủ mẫu | Cần so với baseline cùng route |
| p95 latency | Tăng 10% | Tăng 25% liên tục | Không dùng nếu sample quá thấp |
| Pod restart | Có restart mới | Crash loop hoặc restart lặp | Phân tích nguyên nhân và phạm vi |
| Queue lag | Tăng nhẹ | Vượt SLA xử lý | Xét tốc độ tăng và khả năng drain |
| Business success | Giảm nhẹ | Giảm vượt ngưỡng nghiệp vụ | Ưu tiên metric critical |
| DB saturation | Headroom giảm | Vượt capacity safe limit | Bao gồm stable và candidate |

Các con số chỉ minh họa cách viết policy. Mỗi service phải đặt ngưỡng dựa trên SLO, lịch sử và mức độ rủi ro, không sao chép nguyên xi.

## 8. Gate theo từng chiến lược triển khai

Cùng một gate có thể áp dụng cho nhiều chiến lược nhưng hành động và phạm vi khác nhau.

| Chiến lược | Gate trước | Gate trong rollout | Gate sau |
|---|---|---|---|
| Recreate | Artifact, migration, downtime plan, backup | Startup/readiness, smoke test, capacity | Stability và business correctness |
| Rolling Update | Mixed-version compatibility, maxSurge capacity | Mỗi batch Pod Ready, health, error rate | Tất cả replica đúng digest và ổn định |
| Blue-Green | Green warm-up, target registration, data compatibility | Synthetic test, route switch, LB health | Green ổn định; Blue giữ sẵn cho rollback |
| Canary | Candidate readiness, cohort/traffic policy, baseline | Sample size, canary analysis, guardrails | Promote đủ phạm vi và stability window |

### 8.1. Recreate

Recreate có thể tạo downtime khi dừng phiên bản cũ trước khi phiên bản mới sẵn sàng. Gate cần kiểm tra:

- Downtime được chấp nhận và thông báo.
- Có maintenance window nếu cần.
- Database migration tương thích với trạng thái phục hồi.
- Backup/restore hoặc forward fix plan phù hợp.
- Phiên bản mới warm-up và health check thành công trước khi mở traffic.
- Sau khi mở, smoke test và business check đạt.

### 8.2. Rolling Update

Rolling Update cần gate ở từng batch:

- Pod mới Ready và Available đủ thời gian.
- Không giảm capacity dưới mức an toàn.
- Pod cũ được drain đúng.
- Error rate/latency không tăng vượt threshold.
- Không có mixed-version incompatibility ở API, event, session hoặc database.
- Rollout không vượt progress deadline.

Nếu một batch fail, pause rollout để điều tra. Không tiếp tục tạo Pod mới chỉ vì controller vẫn còn khả năng tiến triển.

### 8.3. Blue-Green

Blue-Green có thể chuyển traffic nhanh nên gate trước cutover rất quan trọng:

- Green đủ replica và resource.
- Warm-up và target registration hoàn tất.
- Synthetic test qua đường routing thực tế thành công.
- Schema và session tương thích.
- Có metric phân biệt Blue/Green.
- Rollback route về Blue đã được thử.

Sau cutover, giữ Blue trong cửa sổ rollback. Chỉ dọn Blue khi release closure gate đạt và dữ liệu/session không còn phụ thuộc.

### 8.4. Canary

Canary cần gate theo tỷ lệ traffic và cohort:

- Candidate healthy trước khi nhận traffic.
- Assignment ổn định.
- Có minimum sample.
- So sánh cùng route và phân khúc.
- Hard guardrail cho reliability và business.
- Có bước tăng traffic và thời gian quan sát rõ.
- Có tự động pause/abort khi vi phạm.

Không tăng từ 1% lên 100% chỉ vì candidate có ít lỗi. Mỗi bước cần đủ mẫu và capacity.

## 9. Automated gate và manual approval

### 9.1. Gate tự động

Tự động hóa phù hợp với điều kiện có thể đo và lặp lại:

- Test pass/fail.
- Artifact signature/provenance.
- Vulnerability threshold.
- Manifest policy.
- Migration compatibility.
- Pod readiness và target health.
- Canary metric và sample size.
- SLO/error budget.
- Data reconciliation theo invariant đã định nghĩa.

Gate tự động cần có timeout, retry policy và nguồn dữ liệu đáng tin cậy. Nếu Prometheus hoặc telemetry backend mất kết nối, query trả về empty series có thể bị hiểu sai thành zero error. Gate phải phân biệt không có lỗi với không có dữ liệu.

### 9.2. Manual approval

Manual approval phù hợp với quyết định cần bối cảnh hoặc trách nhiệm:

- Release có rủi ro cao.
- Thay đổi dữ liệu không thể đảo ngược.
- Ngoại lệ security.
- Mở rộng tới tenant hoặc region quan trọng.
- Thực hiện cutover hoặc restore.
- Đóng cửa sổ rollback.

Approval phải gắn với release ID, người phê duyệt, thời điểm, lý do và bằng chứng. Không dùng một nút “Approve” chung mà không chỉ rõ người đó đang chấp nhận rủi ro gì.

### 9.3. Tránh approval fatigue

Nếu mọi release đều cần nhiều cấp phê duyệt, người duyệt sẽ bấm theo thói quen. Hãy phân loại risk:

- Low risk: tự động nếu hard gates đạt.
- Medium risk: owner review hoặc một approval phù hợp.
- High risk: nhiều chuyên gia liên quan, canary và kế hoạch phục hồi đã xác minh.
- Critical/destructive: quy trình thay đổi riêng, xác nhận dữ liệu và người chịu trách nhiệm.

Phê duyệt thủ công không thay thế test hoặc telemetry.

## 10. Pause, abort, rollback và roll forward

Gate phải gắn với hành động vận hành cụ thể.

### 10.1. Pause

Pause giữ nguyên phạm vi hiện tại, không promote thêm traffic hoặc replica. Dùng khi:

- Chưa đủ mẫu.
- Telemetry bị gián đoạn.
- Có cảnh báo cần điều tra.
- Dependency đang có incident.
- Candidate chưa ổn định nhưng chưa có bằng chứng cần rollback ngay.

Trong lúc pause, cần có timeout và owner. Pause vô thời hạn mà không có người xử lý sẽ khiến release bị bỏ quên.

### 10.2. Abort

Abort dừng release trước khi tiếp tục mở rộng. Có thể hủy candidate, ngừng job hoặc đóng rollout. Cần xác định trạng thái của migration, message, job và side effect đã chạy.

Abort không đồng nghĩa database tự quay lại trạng thái trước.

### 10.3. Rollback

Rollback đưa traffic hoặc code về phiên bản trước khi điều kiện tương thích cho phép. Trước khi rollback, kiểm tra:

- Binary cũ có đọc được schema/data mới không?
- Event/message mới có còn trong queue không?
- Session/token có tương thích không?
- Có side effect đã xảy ra không?
- Có cần compensation hoặc reconciliation không?
- Backend cũ còn capacity và healthy không?

### 10.4. Roll forward

Roll forward triển khai bản sửa tiếp theo trên trạng thái hiện tại. Dùng khi schema/data đã tiến về phía trước hoặc rollback không an toàn. Gate cần kiểm tra migration mới, compatibility và khả năng phục hồi trước khi tiếp tục.

### 10.5. Hard stop và blast radius

Một số lỗi cần dừng ngay mà không chờ hết cửa sổ phân tích:

- Rò rỉ dữ liệu hoặc lỗi authorization.
- Sai lệch thanh toán/giao dịch nghiêm trọng.
- Mất dữ liệu hoặc corruption.
- Tác động lan rộng tới dependency.
- Tỷ lệ lỗi vượt ngưỡng incident.
- Phát hiện artifact/provenance không đáng tin cậy.

Hard stop phải được định nghĩa trước và có hành động rõ ràng. Không chờ metric tổng hợp đủ mẫu nếu đã có bằng chứng lỗi nghiêm trọng.

## 11. Ngoại lệ và cơ chế bypass gate

Có thể có tình huống cần phát hành khẩn cấp khi một gate không thể chạy hoặc có false positive. Ngoại lệ cần được kiểm soát chặt:

- Chỉ rõ gate nào được bypass.
- Lý do và bằng chứng thay thế.
- Phạm vi release và môi trường.
- Người có quyền chấp nhận rủi ro.
- Thời hạn hết hiệu lực.
- Kế hoạch khắc phục và kiểm tra bù.
- Audit trail không thể sửa âm thầm.

Không nên cho phép developer tự đặt biến môi trường để bỏ qua hard gate production. Nếu có break-glass, quyền phải hạn chế, được log và rà soát sau incident.

Một số gate có thể được thay bằng bằng chứng tương đương. Ví dụ, nếu integration test environment đang lỗi, có thể cần chạy test trong môi trường cô lập khác. Nhưng nếu không có bằng chứng đủ tin cậy, trạng thái phải là WAIT/FAIL theo policy.

## 12. Release record và audit evidence

Một release record nên lưu:

~~~yaml
release:
  service: orders-api
  releaseId: rel-2026-11-30-042
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:APPROVED_DIGEST
    sourceCommit: abcdef123456
  strategy: canary
  gates:
    - id: unit-tests
      stage: pre-deployment
      result: PASS
      evidence: test-report-482
    - id: migration-compatibility
      stage: pre-deployment
      result: PASS
      evidence: schema-check-119
    - id: candidate-health
      stage: in-deployment
      result: PASS
      evidence: dashboard-snapshot-77
    - id: canary-analysis
      stage: in-deployment
      result: WAIT
      reason: minimum sample not reached
  decision:
    action: HOLD
    owner: release-oncall
~~~

Đây là cấu trúc minh họa. Tên field và hệ thống lưu record tùy tổ chức. Không ghi secret hoặc dữ liệu cá nhân vào evidence. Link tới report cần có quyền truy cập và retention phù hợp.

Audit evidence giúp trả lời:

- Artifact nào đã được deploy?
- Gate nào đã chạy trên artifact đó?
- Ai phê duyệt và dựa trên bằng chứng nào?
- Khi nào traffic được chuyển?
- Threshold nào được sử dụng?
- Có ngoại lệ nào?
- Vì sao release được promote, pause hoặc rollback?

## 13. Ví dụ pipeline gate theo ba giai đoạn

Một pipeline khái quát:

~~~text
PRE-DEPLOYMENT
  verify_source_and_review()
  build_immutable_artifact()
  verify_signature_and_provenance()
  run_required_tests()
  scan_dependencies_and_image()
  validate_configuration()
  check_database_compatibility()
  verify_capacity_and_recovery_plan()
  require_approval_if_risk_policy_says_so()

DEPLOYMENT
  deploy_initial_scope()
  wait_for_startup_and_readiness()
  verify_backend_registration()
  run_smoke_tests()
  verify_routing()
  observe_health_and_capacity()
  analyze_canary()
  if WAIT: hold()
  if FAIL: pause_or_abort()
  if PASS: promote_next_stage()

POST-DEPLOYMENT
  observe_stability_window()
  verify_business_metrics()
  reconcile_critical_data()
  inspect_queue_and_background_jobs()
  verify_security_and_access()
  close_release_record()
  retain_rollback_artifacts_as_required()
~~~

Các hàm là pseudocode mô tả trình tự, không phải cú pháp pipeline của một nền tảng cụ thể. Trong implementation, mỗi bước cần exit code, timeout, log và evidence reference.

### 13.1. Gate theo môi trường

Có thể áp dụng mức gate khác nhau:

| Environment | Mục tiêu | Gate chính |
|---|---|---|
| Local/CI | Phản hồi nhanh | Lint, unit, static checks |
| Integration | Kiểm tra tương tác | Integration, contract, migration test |
| Staging | Gần production | E2E, performance smoke, config, deployment rehearsal |
| Pre-production | Xác nhận release candidate | Security, capacity, backup/restore rehearsal theo rủi ro |
| Production | Bảo vệ người dùng và dữ liệu | Approval, progressive rollout, health, SLO và business gates |

Staging không tự động chứng minh production an toàn. Khác biệt về dữ liệu, traffic, IAM, network và dependency cần được tính tới.

## 14. Gate và các tín hiệu quan sát

### 14.1. Health không phải business correctness

Health check trả 200 chỉ chứng minh một endpoint đáp ứng hợp đồng của nó. Nó không chứng minh người dùng hoàn tất được nghiệp vụ. Cần kết hợp:

- Liveness/readiness/startup.
- Synthetic transaction.
- Error rate và latency.
- Business success metric.
- Data integrity và reconciliation.
- Queue/worker completion.

### 14.2. Metric phải phân đoạn đúng

Khi có stable/candidate, metric nên phân biệt:

- Release ID hoặc version.
- Route/API operation.
- Region/zone/cluster.
- Tenant segment hoặc cohort với cardinality được kiểm soát.
- Dependency.
- Error type.

Không dùng user ID, order ID hoặc session ID làm label metric có cardinality cao. Có thể dùng trace/log có kiểm soát để điều tra một request cụ thể.

### 14.3. Không để telemetry mất tích thành PASS

Nếu metric backend không nhận dữ liệu, query trả về empty series có thể bị hiểu sai thành zero error. Gate phải phân biệt:

- Có metric và giá trị nằm trong ngưỡng.
- Không có metric do traffic thấp.
- Không có metric do pipeline telemetry hỏng.
- Metric stale hoặc query lỗi.

Khi thiếu dữ liệu quan trọng, trạng thái nên là WAIT hoặc FAIL tùy policy. Cần health check cho chính hệ thống quan sát.

## 15. Bài thực hành: xây dựng release gates cho orders-api

### Mục tiêu

Thiết kế một bộ gate trước, trong và sau triển khai cho dịch vụ orders-api. Release thay đổi code xử lý checkout và thêm một field database. Người học phải chọn gate, đặt threshold, mô phỏng kết quả và đưa ra quyết định promote/pause/rollback.

### Chuẩn bị

- Một artifact stable và candidate có digest.
- Pipeline CI/CD thử nghiệm.
- Bộ unit/integration/contract test.
- Migration thêm field theo expand–migrate–contract.
- Kubernetes Deployment hoặc môi trường cloud tương đương.
- Dashboard metric stable/candidate.
- Synthetic checkout test dùng tenant/dữ liệu thử nghiệm.
- Release record và người phê duyệt giả lập.

### Bước 1 — Phân loại rủi ro

Ghi các thay đổi:

- Code checkout thay đổi.
- Database thêm field optional.
- Candidate tạo thêm một event.
- Feature flag chỉ bật cho cohort nhỏ.

Phân loại mỗi thay đổi theo impact, likelihood, blast radius và khả năng phục hồi. Từ đó xác định gate hard/advisory.

### Bước 2 — Xác định pre-deployment gates

Thiết lập tối thiểu:

- Source review và required checks.
- Artifact digest/signature.
- Unit/integration/contract test.
- Security scan.
- Config validation.
- Migration compatibility và backfill plan.
- Capacity cho candidate và maxSurge.
- Dashboard, alert và rollback plan.

Ghi evidence reference cho từng gate.

### Bước 3 — Triển khai candidate

1. Deploy candidate vào phạm vi nhỏ.
2. Chờ startup/readiness và backend registration.
3. Chạy smoke test qua ingress/gateway.
4. Xác nhận traffic candidate thực tế.
5. Theo dõi Pod health, resource và dependency.
6. Chỉ mở traffic thật khi các gate bắt buộc đạt.

### Bước 4 — Mô phỏng các kết quả gate

Thử các tình huống:

- Unit test fail.
- Image scan phát hiện critical vulnerability.
- Migration compatibility chưa đạt.
- Candidate Ready nhưng target LB chưa healthy.
- Canary có 0 lỗi nhưng chưa đủ sample.
- Error rate vượt hard threshold.
- Metric backend mất dữ liệu.
- Business success giảm dù HTTP 5xx không tăng.

Với mỗi tình huống, ghi trạng thái PASS/FAIL/WAIT/SKIP và hành động cần thực hiện.

### Bước 5 — Promote hoặc rollback

- Promote một bước traffic khi sample và guardrail đạt.
- Pause khi chưa đủ mẫu hoặc telemetry không đáng tin.
- Abort khi hard gate vi phạm.
- Thử rollback code và xác minh schema/event/session tương thích.
- Nếu rollback không an toàn, lập forward-fix plan.

### Bước 6 — Post-deployment closure

- Theo dõi stability window.
- Chạy synthetic transaction và kiểm tra business metric.
- Đối chiếu record/event quan trọng.
- Kiểm tra queue, worker và DLQ.
- Xác nhận không còn alert nghiêm trọng.
- Hoàn tất release record và lưu evidence.

### Bảng ghi gate

| ID | Giai đoạn | Điều kiện | Loại | Evidence | Kết quả | Hành động |
|---|---|---|---|---|---|---|
| G-01 | Trước | Required tests đạt | Hard |  |  |  |
| G-02 | Trước | Artifact provenance hợp lệ | Hard |  |  |  |
| G-03 | Trước | Migration tương thích | Hard |  |  |  |
| G-04 | Trong | Candidate Ready và registered | Hard |  |  |  |
| G-05 | Trong | Smoke test đạt | Hard |  |  |  |
| G-06 | Trong | Canary đủ mẫu và guardrail đạt | Hard |  |  |  |
| G-07 | Sau | Business metric ổn định | Hard |  |  |  |
| G-08 | Sau | Data integrity và queue đạt | Theo rủi ro |  |  |  |
| G-09 | Sau | Release record đầy đủ | Hard |  |  |  |

### Câu hỏi phân tích

- Vì sao build thành công không đủ để cho phép deploy?
- Khi nào một gate nên là hard gate và khi nào advisory?
- Vì sao WAIT khác PASS?
- Nếu telemetry mất kết nối, pipeline nên làm gì?
- Làm thế nào đặt minimum sample cho canary?
- Vì sao candidate health tốt nhưng business correctness vẫn có thể sai?
- Gate nào cần owner security, data hoặc product phê duyệt?
- Khi rollback code, những trạng thái nào không tự quay lại?
- Làm sao bảo đảm evidence gắn với đúng artifact digest?
- Điều kiện nào cho phép đóng release và dọn phiên bản cũ?

### Tiêu chí hoàn thành

- Có gate map cho cả ba giai đoạn.
- Mỗi gate có owner, threshold, evidence và action.
- Phân biệt PASS/FAIL/WAIT/SKIP.
- Có risk classification và hard/advisory policy.
- Có smoke, health, canary và business checks.
- Có phương án pause/abort/rollback/forward fix.
- Có release record liên kết artifact digest và evidence.
- Đã mô phỏng ít nhất một gate fail và một gate wait.
- Có post-deployment stability window và closure criteria.

## 16. Checklist thiết kế quality gates

- [ ] Gate gắn với mục tiêu rủi ro cụ thể.
- [ ] Có owner và phạm vi áp dụng.
- [ ] Có điều kiện định lượng hoặc định tính rõ ràng.
- [ ] Có nguồn evidence và retention phù hợp.
- [ ] Có threshold, sample size và cửa sổ đánh giá.
- [ ] Phân biệt hard gate và advisory gate.
- [ ] Có PASS, FAIL, WAIT và SKIP với semantics rõ.
- [ ] Timeout không tự động biến WAIT thành PASS.
- [ ] Pre-deployment kiểm tra source, artifact, test, security, config, data và capacity.
- [ ] In-deployment kiểm tra startup/readiness, registration, smoke, routing, health và canary.
- [ ] Post-deployment kiểm tra stability, business correctness, data integrity và security.
- [ ] Metric được phân đoạn theo release/version và route phù hợp.
- [ ] Telemetry thiếu hoặc stale không bị hiểu là zero error.
- [ ] Có minimum sample và cách xử lý traffic thấp.
- [ ] Có hành động pause/abort/rollback/roll forward.
- [ ] Rollback được kiểm tra cùng schema, event, session và side effect.
- [ ] Ngoại lệ có người chấp nhận, lý do và thời hạn.
- [ ] Release record lưu artifact digest, gate results và approvals.
- [ ] Gate được rà soát định kỳ để giảm false positive và tránh bypass.
- [ ] Release closure có stability window và tiêu chí dọn tài nguyên.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể thiết kế một bộ quality gate xuyên suốt trước, trong và sau triển khai. Người học cần nêu rõ gate nào chặn release, gate nào chỉ cảnh báo, dữ liệu nào chứng minh kết quả và hành động nào xảy ra khi điều kiện không đạt.

**Sai lầm cần tránh:** coi pipeline xanh là bằng chứng production an toàn; chỉ kiểm tra Pod Ready mà bỏ qua routing và business outcome; dùng threshold không có baseline hoặc sample size; coi thiếu telemetry là không có lỗi; cho phép bypass hard gate không audit; và đóng release ngay khi rollout controller báo hoàn tất.

Kết quả cuối cùng là một quy trình phát hành có thể giải thích và kiểm toán: artifact được xác minh trước khi deploy, rollout chỉ mở rộng khi runtime và traffic đạt guardrail, sau đó release chỉ được đóng khi độ ổn định và kết quả nghiệp vụ đã được xác nhận. Cổng kiểm soát được thiết kế tốt giúp phát hiện rủi ro sớm, giới hạn blast radius và đưa ra quyết định nhất quán giữa các lần phát hành.

