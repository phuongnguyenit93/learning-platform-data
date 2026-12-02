# Kiểm thử và xác minh

## Kiểm thử trước triển khai và kiểm chứng sau triển khai khác nhau thế nào

Kiểm thử trước triển khai và kiểm chứng sau triển khai đều giúp giảm rủi ro phát hành, nhưng trả lời hai câu hỏi khác nhau. Kiểm thử trước triển khai xác minh artifact và thay đổi có đáp ứng yêu cầu trong những điều kiện được kiểm soát hay không. Kiểm chứng sau triển khai xác minh phiên bản đã được đưa vào môi trường đích có thực sự hoạt động đúng với cấu hình, dữ liệu, dependency, mạng và traffic tại đó hay không.

Một bộ test xanh không chứng minh production đã khỏe. Ngược lại, một smoke test production thành công cũng không chứng minh mọi trường hợp biên, tải cao, lỗ hổng bảo mật hoặc lỗi dữ liệu đã được kiểm tra. Hai hoạt động bổ sung cho nhau và cần được đặt ở các điểm khác nhau trong vòng đời phát hành.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, kiểm thử và xác minh là các gate nối quá trình build, triển khai, rollout và phát hành. Mỗi gate cần có mục tiêu, phạm vi, bằng chứng và hành động khi kết quả không đạt.

### 1. Hai câu hỏi khác nhau

**Pre-deployment testing** (kiểm thử trước triển khai) diễn ra trước khi artifact được đưa vào môi trường đích. Nó thường chạy trên mã nguồn, package/container image, môi trường CI, môi trường tích hợp hoặc staging.

Các câu hỏi chính:

- Mã có biên dịch và đóng gói được không?
- Logic có đúng với yêu cầu và các trường hợp biên không?
- Các service có tương thích API, message và schema không?
- Artifact có đáp ứng tiêu chuẩn bảo mật và chất lượng không?
- Hiệu năng, khả năng chịu lỗi và migration có đạt yêu cầu trong điều kiện thử nghiệm không?
- Artifact được build có đúng là artifact sẽ được promote lên production không?

**Post-deployment verification** (kiểm chứng sau triển khai) diễn ra sau khi artifact đã được cài vào môi trường đích. Nó kiểm tra trạng thái thật của workload và kết quả khi ứng dụng kết nối với cấu hình, secret, network, database, service phụ thuộc và traffic của môi trường đó.

Các câu hỏi chính:

- Đúng artifact và cấu hình có đang chạy không?
- Instance có khởi động và sẵn sàng nhận request không?
- DNS, network, identity, secret và dependency có hoạt động không?
- Luồng nghiệp vụ đại diện có hoàn tất đúng không?
- Error rate, latency, saturation và metric nghiệp vụ có nằm trong guardrail không?
- Phiên bản mới có gây ảnh hưởng đến stable hoặc dependency dùng chung không?

| Khía cạnh | Kiểm thử trước triển khai | Kiểm chứng sau triển khai |
|---|---|---|
| Thời điểm | Trước khi thay đổi được đưa vào môi trường đích | Sau khi workload đã được triển khai |
| Đối tượng | Code, artifact, cấu hình mẫu, tích hợp trong test/staging | Workload, cấu hình thực, endpoint, dependency và traffic thật |
| Mục tiêu | Phát hiện lỗi trước khi tạo ảnh hưởng production | Phát hiện lỗi chỉ xuất hiện trong môi trường đích |
| Dữ liệu | Fixture, synthetic data, dữ liệu đã làm sạch hoặc môi trường mô phỏng | Dữ liệu và trạng thái thực tế; chỉ dùng giao dịch kiểm tra có kiểm soát |
| Tác động | Thường giới hạn trong CI/test/staging | Có thể tác động người dùng và hệ thống production |
| Bằng chứng | Test report, scan, benchmark, contract result | Health, smoke/synthetic result, telemetry, business outcome |
| Hành động khi fail | Chặn artifact/release trước triển khai | Pause rollout, chuyển traffic, rollback hoặc điều tra |

### 2. Vì sao không thể thay thế cho nhau?

Kiểm thử trước triển khai có thể xác minh ứng dụng xử lý đúng một bộ dữ liệu và môi trường mô phỏng, nhưng không thể bảo đảm production có DNS, quyền IAM, secret, quota, certificate, network route hoặc dependency giống hệt. Những sai khác về cấu hình, dữ liệu thật, tải và phiên bản dịch vụ phụ thuộc có thể chỉ xuất hiện sau khi deploy.

Kiểm chứng sau triển khai có thể xác nhận một số luồng thật hoạt động, nhưng chạy tất cả test trên production vừa tốn kém vừa nguy hiểm. Test có thể ghi/xóa dữ liệu, gửi thông báo, tạo thanh toán, làm nóng cache hoặc gây tải lên dependency. Một tập smoke test nhỏ không thay thế unit, integration, security, performance và migration test.

Ví dụ, integration test trong CI xác nhận `orders-api` gọi database bằng schema thử nghiệm. Sau khi deploy production, ứng dụng vẫn có thể lỗi vì secret reference trỏ nhầm, database pool không đủ kết nối hoặc policy mạng chặn hostname. Ngược lại, một health endpoint production trả 200 không chứng minh phép tính phí vận chuyển xử lý đúng mọi loại đơn.

Do đó, cần kiểm tra trước để giảm xác suất phát hành lỗi và kiểm chứng sau để xác nhận hệ thống thật đang hoạt động như dự kiến.

### 3. Kiểm thử trước triển khai gồm những lớp nào?

Một bộ kiểm thử phù hợp thường kết hợp nhiều lớp. Lớp càng gần logic đơn vị thì chạy càng nhanh và dễ cô lập; lớp càng gần hành vi production thì càng tốn tài nguyên và khó chẩn đoán.

| Lớp kiểm thử | Phạm vi | Ví dụ |
|---|---|---|
| Static checks | Mã và cấu hình mà không chạy ứng dụng | Lint, type check, static analysis, policy validation |
| Unit test | Hàm hoặc module nhỏ | Tính phí, validate input, chuyển đổi trạng thái |
| Component test | Một thành phần với dependency giả lập hoặc cục bộ | Repository adapter, worker handler |
| Integration test | Kết nối giữa các thành phần thật hoặc gần thật | API với database, service với broker |
| Contract test | Hợp đồng giữa provider và consumer | API schema, event/message schema |
| End-to-end test | Một luồng nghiệp vụ qua nhiều thành phần | Tạo đơn, thanh toán, xác nhận đơn |
| Performance test | Thời gian phản hồi và tài nguyên dưới tải | Load, stress, soak và capacity test |
| Resilience test | Hành vi khi dependency hoặc instance gặp lỗi | Timeout, retry, failover, restart |
| Security test | Lỗ hổng và hành vi bảo mật | Dependency scan, SAST, DAST, authorization test |
| Migration test | Tương thích schema và chuyển đổi dữ liệu | Expand/contract, backfill, rollback compatibility |

Không cần mọi repository chạy mọi loại test ở mọi commit. Hãy chọn theo rủi ro và thay đổi: sửa logic nhỏ có thể cần unit và component tests; thay đổi API cần contract tests; thay đổi schema cần migration và compatibility tests; thay đổi concurrency hoặc cache có thể cần performance/resilience tests.

### 4. Artifact cần được kiểm thử và promote nhất quán

Một pipeline có thể chạy test trên source rồi build lại artifact khi deploy. Nếu lần build sau dùng dependency, base image hoặc tham số khác, artifact production có thể không phải artifact đã được kiểm thử.

Để bảo đảm tính nhất quán:

1. Build artifact từ source revision đã xác định.
2. Gắn định danh bất biến như image digest hoặc package checksum.
3. Chạy các kiểm tra cần thiết trên chính artifact đó.
4. Lưu test report, scan result, provenance và digest.
5. Promote cùng artifact qua staging và production; không build lại chỉ để đổi môi trường.
6. Xác minh môi trường đích đang chạy đúng digest đã được phê duyệt.

Tag như `latest` hoặc tag có thể bị ghi đè không đủ để chứng minh nội dung bất biến. Digest giúp xác định chính xác image. Nếu có bước đóng gói lại hoặc ký lại, cần ghi nhận quan hệ giữa artifact trước/sau và xác minh nội dung cuối cùng.

### 5. Kiểm thử cấu hình và khác biệt môi trường

Ứng dụng có thể đúng nhưng cấu hình sai. Kiểm thử trước triển khai cần xác minh cấu hình theo schema và policy:

- Required key có tồn tại không?
- Giá trị có đúng kiểu và miền cho phép không?
- Port, hostname, protocol và route có nhất quán không?
- Resource request/limit có hợp lý không?
- Health probe có trỏ đến endpoint đúng không?
- Config reference và secret reference có tồn tại ở môi trường đích không?
- Feature flag hoặc rollout policy có đúng scope không?
- Không có secret dạng rõ trong manifest, log hoặc artifact?

Một số giá trị chỉ có thể kiểm tra đầy đủ ở môi trường đích, ví dụ quyền đọc secret thực tế hoặc DNS resolve từ network namespace của Pod. Khi đó, preflight cần kiểm tra khả năng và quyền truy cập bằng identity tương đương workload, còn post-deployment verification xác minh ứng dụng thực sự dùng được.

Không nên giả định staging giống production chỉ vì dùng cùng manifest. Có thể khác về số replica, quota, dữ liệu, network segmentation, IAM, TLS, service version hoặc traffic profile. Cần ghi nhận những khác biệt có chủ đích và kiểm thử rủi ro còn lại.

### 6. Integration test và contract test

Integration test kiểm tra các thành phần tương tác với nhau. Ví dụ, `orders-api` ghi đơn vào PostgreSQL và phát event đến broker. Test cần xác minh transaction, timeout, lỗi kết nối, retry và kết quả cuối.

Contract test tập trung vào hợp đồng giữa consumer và provider. Nó giúp phát hiện thay đổi API hoặc message schema có thể làm một phiên bản service khác thất bại, ngay cả khi test của service mới vẫn pass.

Trong môi trường nhiều phiên bản cùng chạy, contract test nên bao gồm các tổ hợp còn được hỗ trợ:

- Consumer cũ với provider mới.
- Consumer mới với provider cũ nếu rollout có thể xảy ra theo thứ tự đó.
- Message được tạo bởi producer cũ và xử lý bởi consumer mới.
- Message được tạo bởi producer mới và xử lý bởi consumer cũ trong thời gian tương thích.

Contract test không chứng minh toàn bộ hệ thống production hoạt động, nhưng giúp phát hiện sớm sự không tương thích trước khi rollout.

### 7. Kiểm thử schema và migration trước khi triển khai

Thay đổi database cần được kiểm tra độc lập với logic ứng dụng:

- Migration chạy được trên schema đại diện.
- Migration có thể chạy theo đúng thứ tự và không bị áp dụng trùng.
- Lock, thời gian chạy, dung lượng và replication lag nằm trong giới hạn dự kiến.
- Backfill có checkpoint và khả năng chạy lại an toàn.
- Dữ liệu cũ và mới cùng được ứng dụng xử lý trong giai đoạn chuyển tiếp.
- Phiên bản cũ vẫn hoạt động sau bước expand.
- Constraint mới không từ chối dữ liệu hiện có hoặc ghi hợp lệ.
- Có phương án rollback/roll-forward và backup/restore phù hợp.

Với bảng lớn, test trên database nhỏ có thể đánh giá thấp thời gian và tác động lock. Nên dùng dataset có kích thước/phân bố gần production hoặc benchmark riêng. Không chạy migration phá hủy dữ liệu thật chỉ để thử khả năng rollback.

Post-deployment verification vẫn cần kiểm tra schema version, migration state và dữ liệu thực tế sau khi migration chạy. Test migration trong CI không chứng minh mọi bản ghi production đã được backfill chính xác.

### 8. Kiểm thử hiệu năng, tải và khả năng phục hồi

Performance test giúp tìm giới hạn trước khi release:

- **Load test:** kiểm tra hệ thống ở mức tải dự kiến.
- **Stress test:** tăng tải vượt mức bình thường để tìm điểm bão hòa và hành vi khi quá tải.
- **Spike test:** tăng/giảm tải đột ngột để quan sát khả năng thích ứng.
- **Soak test:** duy trì tải trong thời gian dài để phát hiện memory leak, connection leak hoặc suy giảm dần.
- **Capacity test:** xác định năng lực và tài nguyên cần thiết cho mục tiêu tải.

Resilience test kiểm tra hành vi khi một thành phần lỗi: database chậm, broker mất kết nối, Pod bị restart, DNS lỗi hoặc một zone không khả dụng. Mục tiêu là xác nhận timeout, retry, circuit breaker, queue và failover không khuếch đại sự cố.

Kết quả benchmark phụ thuộc môi trường, dataset, request mix, cache warm-up và tài nguyên. Không nên so sánh hai phiên bản bằng các lần chạy có điều kiện khác nhau. Lưu baseline, cấu hình test, artifact digest và phân phối latency để kết quả có thể tái lập.

### 9. Kiểm thử bảo mật trước triển khai

Security testing nên nằm trong pipeline ở các điểm phù hợp:

- SAST và static analysis trên source.
- Dependency/container scan.
- Secret scanning trên repository và artifact.
- IaC/manifest policy scan.
- DAST hoặc API security test trên môi trường phù hợp.
- Authentication và authorization tests.
- Kiểm tra cấu hình TLS, certificate, headers và network policy.
- Kiểm tra provenance, signature và artifact integrity.

Kết quả scan cần được đánh giá theo severity, exploitability, exposure và policy của tổ chức. Một finding được chấp nhận ngoại lệ cần có owner, lý do, phạm vi, biện pháp giảm thiểu và thời hạn xem xét.

Post-deployment verification bổ sung việc xác minh cấu hình và quyền thực tế: workload dùng đúng identity, endpoint không vô tình public, secret reference hợp lệ và policy mạng đang áp dụng. Không nên thực hiện DAST hoặc security probe gây tải/side effect trên production nếu chưa có phạm vi và sự cho phép phù hợp.

### 10. Staging và test environment có vai trò gì?

Staging là môi trường gần production để kiểm tra tích hợp, cấu hình, rollout và các luồng nghiệp vụ trước khi phát hành. Nó hữu ích nhưng không phải bản sao hoàn hảo của production.

Staging nên phản ánh các thuộc tính quan trọng:

- Phiên bản runtime, orchestrator và service phụ thuộc.
- Manifest, network policy, identity và cách cấp secret.
- Schema và migration sequence.
- Cấu hình TLS, DNS và routing.
- Observability stack và health check.
- Cơ chế rollout, autoscaling và rollback.

Những khác biệt như dữ liệu thật, quy mô tải, quota, region hoặc quyền production có thể không được sao chép. Cần ghi rõ những rủi ro không thể kiểm thử đầy đủ trong staging và bù bằng preflight hoặc post-deployment verification an toàn.

### 11. Post-deployment verification gồm những lớp nào?

Sau khi deploy, không nên chỉ xem trạng thái job. Cần kiểm tra từ workload đến kết quả người dùng:

1. **Deployment state:** đúng artifact digest, config version, replica count và rollout revision.
2. **Startup:** process khởi động, nạp cấu hình và hoàn tất khởi tạo.
3. **Readiness:** instance thực sự có thể nhận request.
4. **Connectivity:** DNS, network, TLS, identity, secret và dependency truy cập được.
5. **Smoke test:** các luồng cơ bản hoạt động trên endpoint mới.
6. **Synthetic transaction:** một giao dịch mô phỏng có kiểm soát đi qua các thành phần quan trọng.
7. **Telemetry:** metric, log và trace có dữ liệu gắn với release.
8. **Business verification:** kết quả nghiệp vụ và dữ liệu đúng.
9. **Traffic/rollout:** tỷ lệ routing thực tế đúng và không có backend cũ ngoài dự kiến.
10. **Stability window:** hệ thống giữ được SLO/guardrail trong cửa sổ quan sát.

Các lớp này có thể được thực hiện theo nhiều vòng. Trước khi chuyển traffic, có thể kiểm tra startup, readiness và smoke test qua route nội bộ. Sau khi chuyển một phần traffic, cần quan sát metric và business outcome trước khi tăng tiếp.

### 12. Deployment success không đồng nghĩa release success

Một công cụ có thể báo deployment thành công khi tài nguyên đã được cập nhật. Nhưng ứng dụng có thể chưa Ready, route chưa chuyển, request bị lỗi hoặc nghiệp vụ trả kết quả sai.

Phân biệt các trạng thái:

- **Apply success:** hệ thống đích chấp nhận thay đổi cấu hình/workload.
- **Deployment success:** instance mới đã được tạo và đạt điều kiện triển khai.
- **Traffic success:** routing đã chuyển đến đúng endpoint theo kế hoạch.
- **Release success:** người dùng và luồng nghiệp vụ nhận được hành vi đúng, các guardrail đạt.

Pipeline nên dùng các trạng thái riêng hoặc các gate tương đương. Không đánh dấu release hoàn tất chỉ vì lệnh apply trả exit code 0.

### 13. Health check, smoke test và synthetic transaction

Ba loại kiểm tra thường bị nhầm:

**Health check** cung cấp tín hiệu trạng thái của instance hoặc ứng dụng. Startup probe xác nhận khởi tạo hoàn tất; liveness xác nhận process còn tiến triển; readiness cho biết có thể nhận traffic mới. Health check thường nhẹ, chạy thường xuyên và không nên thực hiện giao dịch nghiệp vụ nặng.

**Smoke test** là tập kiểm tra ngắn xác nhận các chức năng thiết yếu sau khi deploy. Ví dụ: endpoint chính trả response hợp lệ, xác thực hoạt động, service đọc được cấu hình và một API cơ bản thực hiện đúng.

**Synthetic transaction** mô phỏng một hành trình người dùng hoặc giao dịch nghiệp vụ qua nhiều thành phần. Ví dụ, tạo đơn thử, xác nhận trạng thái và kiểm tra event được phát. Nó cung cấp bằng chứng sâu hơn smoke test nhưng có thể tạo side effect nên cần dữ liệu, tài khoản và cleanup riêng.

| Kiểm tra | Phạm vi | Tần suất | Side effect |
|---|---|---|---|
| Health probe | Trạng thái instance/process | Thường xuyên | Nên rất thấp |
| Smoke test | Các chức năng cơ bản | Sau deploy và khi cần | Có thể có, cần giới hạn |
| Synthetic transaction | Luồng nghiệp vụ nhiều thành phần | Sau deploy hoặc định kỳ | Có thể tạo dữ liệu/giao dịch |

Không dùng endpoint readiness để chạy một giao dịch thanh toán hoặc kiểm tra dependency không cần thiết. Health probe cần phản ánh khả năng phục vụ theo hợp đồng đã định; smoke/synthetic test đảm nhận kiểm tra hành vi sâu hơn.

### 14. Thiết kế smoke test an toàn trên production

Smoke test production cần nhỏ, xác định và có thể chạy lại mà không gây tác động ngoài ý muốn.

Nguyên tắc:

- Ưu tiên endpoint hoặc luồng chỉ đọc khi có thể.
- Dùng tài khoản và dữ liệu test riêng biệt.
- Đánh dấu request bằng correlation ID hoặc test identity.
- Nếu cần tạo dữ liệu, dùng namespace/tenant thử nghiệm và cleanup rõ ràng.
- Không gửi email, SMS, thanh toán hoặc webhook ra bên ngoài nếu chưa cô lập.
- Dùng timeout và giới hạn số lần chạy.
- Không đưa secret hoặc dữ liệu cá nhân vào test report.
- Kiểm tra response và side effect mong đợi, không chỉ status code.
- Đảm bảo synthetic data không bị hiểu nhầm là giao dịch thật trong báo cáo.

Một smoke test trả HTTP 200 nhưng response chứa dữ liệu sai vẫn phải được coi là thất bại. Kiểm tra cần xác minh nội dung hoặc invariant tối thiểu phù hợp với mục tiêu.

### 15. Kiểm chứng cấu hình, identity và dependency thực tế

Sau khi deploy, cần xác minh ứng dụng thật sự dùng đúng cấu hình:

- Config version hoặc checksum đúng với release.
- Secret reference được resolve và workload nhận được version dự kiến.
- Workload identity có đúng subject/audience và quyền tối thiểu.
- Database connection dùng đúng endpoint, TLS và credential.
- DNS resolve từ network context của workload.
- Service-to-service authentication và authorization hoạt động.
- Certificate còn hạn và trust chain hợp lệ.
- Resource limits, quota và autoscaling không gây throttling bất thường.

Không ghi giá trị secret vào log để chứng minh đã nạp. Có thể xác minh secret version, reference, trạng thái kết nối hoặc một fingerprint an toàn do hệ thống quản lý cung cấp.

Dependency health cần được diễn giải theo mức độ bắt buộc. Nếu một dịch vụ tùy chọn không khả dụng nhưng chức năng cốt lõi vẫn hoạt động, ứng dụng có thể ở trạng thái degraded thay vì not-ready. Quy tắc này phải phù hợp với service contract.

### 16. Quan sát metric sau triển khai

Metric sau triển khai cần có chiều release/version để so sánh phiên bản mới với baseline:

| Nhóm | Metric gợi ý | Mục đích |
|---|---|---|
| Availability | Request success, 5xx, timeout, reset | Phát hiện lỗi phục vụ |
| Latency | p50, p95, p99 theo route | Phát hiện chậm, đặc biệt ở tail |
| Saturation | CPU, memory, queue, worker pool, connection pool | Phát hiện bão hòa |
| Dependency | Database errors, broker lag, cache miss, upstream latency | Phát hiện tác động dây chuyền |
| Runtime | Restart, OOM, throttling, GC pause | Phát hiện lỗi tiến trình/tài nguyên |
| Business | Order success, payment success, task completion, data mismatch | Xác minh hành vi nghiệp vụ |
| Rollout | Ready replicas, traffic share, version distribution | Xác nhận rollout thực tế |

So sánh theo route, region, replica, tenant/cohort và release khi cần. Metric tổng hợp toàn service có thể che giấu một nhóm nhỏ người dùng bị lỗi hoặc một replica bị quá tải.

Với latency, dùng histogram và percentile phù hợp. Không lấy trung bình các p95 của từng replica để suy ra p95 toàn service; cần tổng hợp observations/histogram đúng cách. Cũng cần xem xét request mix để tránh quy khác biệt workload thành lỗi phiên bản.

### 17. Log và trace trong post-deployment verification

Metric cho biết xu hướng; log và trace giúp xác định nguyên nhân.

Một release verification nên nối được:

- Release ID và artifact digest.
- Service, environment, region và replica.
- Route/operation và status.
- Correlation ID hoặc trace ID.
- Dependency span và lỗi upstream.
- Config version hoặc migration version không nhạy cảm.
- Thời điểm bắt đầu rollout, chuyển traffic và xảy ra lỗi.

Không ghi token, password, cookie xác thực hoặc payload nhạy cảm. Khi chạy smoke/synthetic test, gắn test identity để có thể phân biệt request kiểm tra với traffic người dùng và tránh làm méo business metric.

### 18. Progressive rollout: xác minh trước mỗi lần tăng traffic

Với canary hoặc rolling rollout có điều khiển, post-deployment verification cần chạy theo từng giai đoạn:

1. Triển khai canary nhưng chưa nhận traffic production.
2. Xác minh artifact, startup, readiness và cấu hình.
3. Chạy smoke test qua route kiểm thử.
4. Chuyển một tỷ lệ nhỏ traffic.
5. Quan sát health, error rate, latency, saturation và business metric.
6. Đợi đủ thời gian và số mẫu.
7. Promote tỷ lệ tiếp theo khi guardrail đạt.
8. Pause hoặc abort khi có lỗi nghiêm trọng, dữ liệu thiếu hoặc metric vượt ngưỡng.
9. Sau khi đạt 100%, tiếp tục theo dõi trong stability window.

Replica share không nhất thiết bằng traffic share. Cần đo traffic thực tế theo phiên bản. Nếu canary chỉ có một replica, nó có thể bão hòa dù tỷ lệ traffic nhỏ; cần theo dõi capacity và phân bố theo zone.

### 19. Quyết định PASS, FAIL và UNKNOWN

Kết quả xác minh cần có ngữ nghĩa rõ ràng:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Các điều kiện bắt buộc có bằng chứng và đạt | Cho phép chuyển giai đoạn |
| FAIL | Có kiểm tra bắt buộc không đạt hoặc lỗi nghiêm trọng được xác nhận | Dừng tăng traffic, điều tra, rollback/roll-forward theo kế hoạch |
| UNKNOWN/HOLD | Thiếu telemetry, chưa đủ mẫu hoặc chưa xác định được trạng thái | Giữ nguyên rollout, thu thập thêm bằng chứng |
| WAIVED | Ngoại lệ được người có thẩm quyền chấp nhận theo policy | Chỉ tiếp tục trong phạm vi và thời hạn được ghi nhận |

Không có dữ liệu không có nghĩa là không có lỗi. Nếu metric collector ngừng hoạt động, smoke test không truy cập được hoặc nhãn release bị thiếu, kết quả cần là UNKNOWN/HOLD thay vì PASS.

Một lỗi correctness, authorization hoặc dữ liệu sai có thể đủ để abort ngay cả khi tỷ lệ lỗi HTTP tổng thấp. Ngược lại, một cảnh báo CPU ngắn có thể cần điều tra trước khi rollback. Hành động phải dựa trên severity, guardrail và runbook, không chỉ màu của dashboard.

### 20. Xử lý khi post-deployment verification thất bại

Khi một kiểm tra sau deploy không đạt:

1. Dừng tự động tăng traffic hoặc tiếp tục rollout.
2. Xác định phạm vi: release, region, replica, route, tenant và dependency.
3. Kiểm tra actual artifact digest, config version và trạng thái rollout.
4. Đối chiếu thời điểm lỗi với thay đổi cấu hình, migration và traffic shift.
5. Xác định lỗi có ảnh hưởng người dùng, dữ liệu hoặc dependency dùng chung không.
6. Chọn hành động: giữ nguyên để điều tra, chuyển traffic về stable, rollback artifact hoặc roll-forward.
7. Xử lý side effect và dữ liệu đã phát sinh trong giai đoạn phiên bản mới nhận traffic.
8. Chạy lại các kiểm tra có kiểm soát sau khi khắc phục.
9. Ghi nhận bằng chứng, quyết định và người chịu trách nhiệm.

Rollback ứng dụng không tự đảo ngược schema hoặc giao dịch đã ghi. Nếu phiên bản mới đã tạo dữ liệu theo định dạng mới, cần xác nhận phiên bản cũ có đọc được hay phải thực hiện migration bù. Với lỗi dữ liệu, ưu tiên ngăn phát sinh thêm sai lệch trước khi quyết định khôi phục.

### 21. Ví dụ: kiểm thử và xác minh release orders-api

Giả sử `orders-api 6.1.0` thay đổi logic tính phí và thêm một trường trong response.

**Trước triển khai**

1. Unit test kiểm tra các mức phí, miễn phí vận chuyển và giá trị biên.
2. Component/integration test xác minh truy vấn database và API phụ thuộc.
3. Contract test xác minh consumer cũ có thể xử lý response mới.
4. Migration test xác nhận schema được expand và phiên bản trước vẫn hoạt động.
5. Security scan kiểm tra dependency, image và secret.
6. Performance test so sánh latency và database pool dưới request mix đại diện.
7. Artifact được pin bằng digest và test report gắn với digest đó.

**Sau triển khai**

1. Xác minh production đang chạy đúng digest `6.1.0`.
2. Chờ startup/readiness và kiểm tra secret/config version.
3. Smoke test endpoint tra cứu đơn và tạo đơn thử trong tenant kiểm thử.
4. Xác minh database write, event publish và response field.
5. Chuyển 5% traffic canary, đo error rate, p95, database pool wait và order success.
6. Kiểm tra phí tính ra bằng các invariant nghiệp vụ, không chỉ HTTP status.
7. Nếu đủ mẫu và guardrail đạt, tăng tỷ lệ theo kế hoạch.
8. Sau khi đạt 100%, theo dõi stability window và xác nhận không có consumer lỗi.

Nếu canary trả 200 nhưng một nhóm đơn có phí sai, post-deployment verification phải FAIL. Chuyển traffic về phiên bản trước có thể ngăn lỗi mới nhưng nhóm vẫn phải rà soát các đơn đã tạo và thực hiện điều chỉnh nghiệp vụ nếu cần.

### 22. Những nhầm lẫn thường gặp

**Cho rằng test xanh nghĩa là production sẽ hoạt động.** Test không thể bao phủ toàn bộ cấu hình, dữ liệu, quyền và dependency thực tế. Cần post-deployment verification.

**Cho rằng smoke test production thay thế unit/integration test.** Smoke test chỉ kiểm tra một tập luồng ngắn. Lỗi logic và trường hợp biên cần được phát hiện trước deploy.

**Chỉ kiểm tra HTTP status.** Response 2xx có thể chứa kết quả sai hoặc side effect không mong muốn. Kiểm tra nội dung và invariant nghiệp vụ.

**Coi readiness là kiểm thử nghiệp vụ.** Readiness chỉ phản ánh khả năng nhận request theo hợp đồng health; nó không chứng minh mọi luồng nghiệp vụ đúng.

**Chỉ xem deployment job status.** Apply thành công không chứng minh traffic đã chuyển hoặc release đạt SLO. Cần kiểm tra actual state và người dùng.

**Giả định staging giống production.** Quy mô, dữ liệu, quota, IAM, network và traffic có thể khác. Ghi rõ rủi ro còn lại và xác minh sau deploy.

**Promote khi telemetry bị thiếu.** UNKNOWN không phải PASS. Giữ rollout ở trạng thái HOLD đến khi có đủ bằng chứng.

**Không phân biệt traffic test và traffic thật.** Synthetic transaction có thể làm sai business metric nếu không được gắn nhãn và lọc đúng.

**Rollback ngay khi một metric nhiễu.** Một cảnh báo đơn lẻ có thể không phản ánh lỗi release. Kết hợp severity, nhiều tín hiệu và runbook; lỗi dữ liệu/bảo mật nghiêm trọng cần phản ứng ngay.

### 23. Danh sách kiểm tra trước và sau triển khai

**Trước triển khai**

- [ ] Artifact được xác định bằng digest/checksum và đúng với bản đã kiểm thử.
- [ ] Unit, component, integration và contract tests phù hợp đã đạt.
- [ ] Migration/schema compatibility đã được kiểm tra.
- [ ] Security, dependency, secret và manifest policy checks đã đạt.
- [ ] Performance/resilience tests đã được thực hiện khi thay đổi có rủi ro tương ứng.
- [ ] Cấu hình, identity, secret reference và dependency đã được xác minh.
- [ ] Test data không chứa dữ liệu production nhạy cảm ngoài phạm vi cho phép.
- [ ] Có test report và release evidence gắn với artifact.

**Sau triển khai**

- [ ] Môi trường đích đang chạy đúng artifact digest và config version.
- [ ] Startup và readiness đạt; không có restart loop bất thường.
- [ ] DNS, network, TLS, identity, secret và dependency hoạt động.
- [ ] Smoke test kiểm tra response và hành vi cơ bản.
- [ ] Synthetic transaction có kiểm soát và side effect được quản lý.
- [ ] Metric/log/trace có nhãn release và dữ liệu đầy đủ.
- [ ] Error rate, latency, saturation và business metric nằm trong guardrail.
- [ ] Traffic share thực tế khớp kế hoạch; stable/canary được phân biệt.
- [ ] Đủ sample và observation window trước mỗi lần promote.
- [ ] Có hành động pause/abort/rollback rõ ràng khi verification fail.
- [ ] Dữ liệu và side effect phát sinh trong rollout đã được xem xét.
- [ ] Stability window sau 100% traffic đã đạt trước khi đóng release.

### Kết luận

Kiểm thử trước triển khai xác minh mã, artifact, hợp đồng, cấu hình và rủi ro trong môi trường được kiểm soát; kiểm chứng sau triển khai xác minh workload thật, cấu hình thực, dependency, traffic và kết quả nghiệp vụ trong môi trường đích. Một hoạt động không thay thế hoạt động còn lại. Hãy gắn test report với artifact bất biến, dùng staging để giảm khác biệt, sau deploy kiểm tra từ readiness đến smoke/synthetic transaction và telemetry, rồi chỉ promote khi có đủ bằng chứng. Khi trạng thái thiếu dữ liệu được giữ ở UNKNOWN/HOLD và có quy trình xử lý khi verification fail, nhóm có thể phát hiện lỗi production sớm và giới hạn ảnh hưởng của release.
