# Ghi lại cấu hình để người khác tái hiện kết quả

## 1. Vì sao một kết quả kiểm thử cần đi kèm cấu hình?

Một test API thanh toán chạy thành công trên staging vào buổi sáng. Buổi chiều, một thành viên khác chạy lại cùng test case nhưng nhận kết quả khác: lần đầu payment provider trả trạng thái APPROVED, lần sau trả PENDING. Cả hai người đều dùng cùng test ID và cùng dữ liệu đơn hàng. Khi điều tra, nhóm phát hiện feature flag khác nhau, sandbox provider đã đổi scenario mặc định và timeout của HTTP client cũng không giống nhau.

Test case giống nhau không có nghĩa điều kiện chạy giống nhau. Kết quả còn phụ thuộc vào build, runtime, cấu hình ứng dụng, feature flag, database/schema, dependency, quyền truy cập, thời gian, dữ liệu và tài nguyên môi trường. Nếu những thông tin này không được ghi lại, người khác có thể không biết mình đang tái hiện cùng một phép thử hay một tình huống khác.

**Cấu hình kiểm thử (test configuration)** là tập hợp các tham số và lựa chọn quyết định cách hệ thống, test runner và dependency hoạt động trong một lần chạy. Ghi lại cấu hình giúp liên kết kết quả với điều kiện đã tạo ra nó, hỗ trợ tái hiện failure, so sánh giữa build/môi trường và đánh giá giới hạn của bằng chứng.

Mục tiêu không phải lưu mọi biến môi trường hoặc sao chép bí mật vận hành vào báo cáo. Mục tiêu là ghi lại đủ thông tin có ảnh hưởng đến hành vi, chỉ ra nguồn và phiên bản của cấu hình, đồng thời bảo vệ secret và dữ liệu nhạy cảm.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Môi trường và cô lập**, tập trung vào cách ghi lại cấu hình để người khác hiểu và tái tạo điều kiện của một test run.

Sau bài học, bạn có thể:

- Giải thích vì sao test result phải gắn với cấu hình và phiên bản môi trường.
- Phân biệt cấu hình, dữ liệu, build, môi trường và trạng thái runtime.
- Xác định các nhóm thông tin cần ghi theo mục tiêu và rủi ro kiểm thử.
- Tạo configuration manifest hoặc snapshot có thể truy nguyên.
- Ghi nhận nguồn, precedence, version và giá trị hiệu lực của cấu hình.
- Bảo vệ secret, token và thông tin nhạy cảm trong artifact kiểm thử.
- Phát hiện configuration drift và phân tích khác biệt giữa các lần chạy.
- Xác định mức độ tái hiện được và giới hạn khi dependency hoặc môi trường biến động.

## 2. Cấu hình ảnh hưởng đến hành vi kiểm thử như thế nào?

Một giá trị cấu hình có thể thay đổi nhánh code, cách kết nối, quyền truy cập, thời gian chờ hoặc cách diễn giải dữ liệu. Vì vậy, hai test run dùng cùng input nhưng cấu hình khác có thể cho kết quả khác nhau mà không có thay đổi ở test case.

### 2.1. Ví dụ feature flag

Giả sử ứng dụng có hai cách tính phí:

- \`shipping-v1\`: tính phí theo khu vực.
- \`shipping-v2\`: tính phí theo hạng thành viên và ngưỡng đơn hàng.

Test dùng cùng giỏ hàng và customer, nhưng:

- Run A có \`shipping-v2 = false\`.
- Run B có \`shipping-v2 = true\`.

Kết quả khác nhau có thể là hành vi dự kiến vì hai run đang kiểm tra hai phiên bản quy tắc. Nếu báo cáo không ghi feature flag, nhóm có thể kết luận nhầm rằng build thay đổi hoặc test không ổn định.

### 2.2. Ví dụ timeout và retry

Một HTTP client có:

- Timeout 2 giây.
- Retry tối đa 1 lần.

Run khác có:

- Timeout 10 giây.
- Retry tối đa 3 lần.

Một dependency chậm 4 giây có thể làm run đầu FAIL nhưng run sau PASS. Nếu mục tiêu là kiểm tra retry policy, timeout và retry count là một phần trực tiếp của test basis, phải ghi rõ.

### 2.3. Cấu hình có thể thay đổi cả expected result

Các ví dụ:

- Locale và timezone thay đổi cách định dạng hoặc diễn giải ngày giờ.
- Thuế suất và policy version thay đổi tổng tiền.
- Role mapping thay đổi quyền truy cập.
- Cache TTL thay đổi thời điểm dữ liệu mới được nhìn thấy.
- Currency precision và rounding mode thay đổi số tiền.
- Database collation ảnh hưởng so sánh chuỗi.
- Feature flag thay đổi luồng xử lý.

Không phải mọi cấu hình đều cần ghi ở mọi test. Cần ghi những cấu hình có thể ảnh hưởng tới mục tiêu, expected result hoặc khả năng tái hiện.

## 3. Phân biệt cấu hình với các thành phần khác của điều kiện chạy

Một báo cáo tốt không gom mọi thứ vào một trường “environment”. Nên phân biệt các nhóm để người đọc biết điều gì có thể cần khôi phục.

| Thành phần | Mô tả | Ví dụ |
| --- | --- | --- |
| **Build/artifact** | Phiên bản mã và gói triển khai | Commit SHA, image digest, build number |
| **Runtime/platform** | Nền tảng thực thi | OS, runtime, framework, architecture |
| **Configuration** | Tham số và lựa chọn điều khiển hành vi | Feature flag, timeout, retry, locale |
| **Environment/topology** | Hạ tầng và cách các thành phần được bố trí | Staging, container, region, replica count |
| **Dependency** | Dịch vụ/thư viện được gọi hoặc tích hợp | Database, broker, payment sandbox, API version |
| **Test data** | Dữ liệu dùng để kích hoạt hành vi | Customer, order, voucher, seed data |
| **Initial state** | Trạng thái trước khi test chạy | Order PENDING_PAYMENT, account LOCKED |
| **Execution context** | Điều kiện thực thi của test | Runner version, command, browser, worker |
| **Observation/evidence** | Bằng chứng thu được | Response, log, trace, DB state, report |

Ví dụ, ghi “staging” là chưa đủ. Cần biết staging đang chạy build nào, config nào, database version nào, dependency nào và test data set nào.

### 3.1. Cấu hình hiệu lực khác với cấu hình được khai báo

Một file config có thể đặt timeout là 5 giây, nhưng environment variable có thể override thành 2 giây. Một feature flag mặc định false có thể được bật riêng cho tenant. Một secret manager có thể cung cấp endpoint khác với giá trị trong manifest.

Vì vậy, cần ghi:

- Nguồn cấu hình.
- Thứ tự ưu tiên (precedence).
- Giá trị hiệu lực tại thời điểm chạy.
- Cách lấy giá trị và thời điểm snapshot.

Chỉ lưu file cấu hình gốc có thể không đủ để tái hiện hành vi.

## 4. Những nhóm cấu hình thường cần ghi lại

Không phải mọi trường dưới đây đều bắt buộc. Chọn theo mục tiêu và rủi ro của phép thử.

| Nhóm | Thông tin nên ghi | Ví dụ |
| --- | --- | --- |
| Build | Commit, build ID, artifact/image digest | \`git_sha\`, \`image_digest\` |
| Runtime | OS, runtime, framework, architecture | Linux x86_64, Java runtime version |
| Application config | Profile, endpoint, timeout, retry, cache | \`http_timeout_ms=2000\` |
| Feature flags | Tên flag, giá trị, scope | \`shipping-v2=true\` cho tenant test |
| Policy/business rules | Version, effective date, tenant scope | Pricing policy V3 |
| Database | Engine/version, schema migration, collation, isolation | PostgreSQL version, migration 018 |
| Dependencies | Service version, API version, sandbox scenario | Promotion sandbox scenario A |
| Identity/security | Role, scopes, issuer, certificate reference | Test role \`ORDER_VIEWER\` |
| Time | Clock mode, timezone, fixed instant, time source | Fixed UTC instant |
| Network | Region, proxy, TLS mode, latency profile | Simulated latency 100 ms |
| Resources | CPU/memory limits, replicas, connection pool | 2 replicas, 1 GiB memory |
| Client | Browser, OS, device, locale, viewport | Browser version, vi-VN |
| Test runner | Framework, runner version, parallelism, seed | pytest version, seed 4815 |
| Data | Fixture version, generator seed, dataset ID | \`checkout-fixture-v4\` |

### 4.1. Ghi đúng phiên bản thay vì chỉ ghi tên

“Database PostgreSQL” chưa đủ nếu các phiên bản có behavior hoặc optimizer khác nhau. “Chrome” chưa đủ nếu test phụ thuộc browser behavior. “Payment sandbox” chưa đủ nếu provider có nhiều API version hoặc scenario.

Ghi version cụ thể hoặc reference tới artifact/version manifest. Nếu không thể biết chính xác version, nêu rõ điều đó thay vì đoán.

### 4.2. Ghi giá trị hiệu lực, không chỉ giá trị mặc định

Một test run có thể lấy config từ nhiều nơi:

- Default trong code.
- File config theo profile.
- Environment variables.
- Command-line arguments.
- Secret/config manager.
- Remote feature flag service.
- Tenant-level overrides.

Nên ghi nguồn nào đã quyết định giá trị cuối cùng. Nếu có override theo tenant hoặc request, ghi scope đó.

## 5. Nguồn cấu hình và thứ tự ưu tiên

Trong nhiều ứng dụng, cấu hình được hợp nhất từ nhiều nguồn. Thứ tự ưu tiên tùy framework và kiến trúc, không có một precedence chung cho mọi hệ thống.

### 5.1. Ví dụ chuỗi nguồn

~~~text
Code defaults
    ↓
Environment profile file
    ↓
Environment variables
    ↓
Deployment/Helm values
    ↓
Secret/config manager
    ↓
Remote feature flag / tenant override
    ↓
Effective runtime configuration
~~~

Sơ đồ là ví dụ minh họa. Thứ tự thực tế có thể khác, và một số nguồn có thể được hợp nhất thay vì ghi đè toàn bộ.

### 5.2. Ghi lại precedence

Ví dụ manifest có thể ghi:

~~~yaml
configuration_sources:
  - name: application-defaults
    revision: "commit:abc123"
    priority: 10
  - name: staging-profile
    revision: "config-repo:4f2a91"
    priority: 20
  - name: deployment-values
    revision: "release:2.4.1"
    priority: 30
  - name: remote-flags
    snapshot_id: "flags-20261214-001"
    priority: 40
~~~

Đây là định dạng minh họa, không phải schema bắt buộc. Cần ghi precedence theo đúng cơ chế ứng dụng đang dùng.

### 5.3. Snapshot cần ghi tại thời điểm nào?

Giá trị cấu hình có thể đổi trong lúc test:

- Feature flag được cập nhật từ remote service.
- Secret được rotate.
- ConfigMap được deploy lại.
- Tenant override thay đổi.
- Autoscaling thay đổi số replica.

Nếu test kéo dài, một snapshot lúc bắt đầu có thể không mô tả đầy đủ điều kiện ở giữa hoặc cuối run. Với test dài hoặc có rủi ro cao, ghi thời điểm snapshot, version/config revision và các thay đổi xảy ra trong run.

## 6. Configuration manifest cho một test run

**Configuration manifest** là bản mô tả có cấu trúc các phiên bản, giá trị và reference cần thiết để hiểu hoặc tái tạo điều kiện chạy.

Manifest nên:

- Có ID gắn với test run.
- Có timestamp và timezone.
- Chỉ ra build/artifact.
- Ghi các giá trị cấu hình hiệu lực quan trọng.
- Ghi version của dependency và data set.
- Ghi nguồn, revision và precedence.
- Chỉ chứa secret reference hoặc trạng thái đã redacted, không chứa secret thô.
- Có thể được lưu cùng test report hoặc artifact CI.

### 6.1. Ví dụ manifest rút gọn

~~~yaml
test_run:
  id: "RUN-CHECKOUT-20261214-001"
  started_at: "2026-12-14T09:00:00Z"
  timezone: "UTC"
  purpose: "Verify checkout pricing and payment callback"

application:
  build: "2.4.1"
  commit: "abc123def456"
  image_digest: "sha256:example-digest"

runtime:
  os_image: "linux-test-image-v7"
  runtime_version: "runtime-version-pinned"

configuration:
  profile: "staging"
  policy_version: "pricing-v3"
  http_timeout_ms: 2000
  retry_max_attempts: 1
  flags:
    shipping_v2: true
    payment_callback_v2: false

dependencies:
  database:
    engine: "postgresql"
    version: "pinned-test-version"
    schema_revision: "migration-018"
  payment_provider:
    mode: "sandbox"
    api_version: "provider-api-v2"
    scenario: "approved-then-callback"

test_data:
  fixture_version: "checkout-fixture-v4"
  seed: 4815
  namespace: "run-checkout-20261214-001"

execution:
  runner: "test-runner-version-pinned"
  parallel_workers: 2
  browser: "not-used"

secrets:
  payment_api_key:
    reference: "secret-manager://test/payment/key"
    status: "available-at-runtime"
    value: "[REDACTED]"
~~~

Các version, ID và URI ở trên chỉ là placeholder minh họa. Không dùng chúng làm giá trị cấu hình thật. Manifest phải phản ánh dữ liệu thực của run và tuân thủ policy bảo mật của tổ chức.

### 6.2. Manifest không cần lưu mọi giá trị

Một manifest có thể ghi reference tới:

- Commit hoặc artifact.
- Config repository revision.
- Secret manager path/version.
- Feature flag snapshot.
- Dataset/fixture version.
- Container image digest.

Reference phải ổn định và người có quyền cần truy xuất được. Nếu reference bị xóa hoặc không còn quyền đọc, khả năng tái hiện sẽ giảm.

## 7. Ghi cấu hình theo mục tiêu và cấp độ kiểm thử

Không phải test level nào cũng cần cùng một manifest.

| Mục tiêu/cấp độ | Cấu hình quan trọng | Có thể không cần ghi chi tiết |
| --- | --- | --- |
| Unit test | Runtime, thư viện, locale/clock nếu ảnh hưởng, test data và seed | Topology production, provider ngoài không dùng |
| Component test | Build, component profile, dependency mode, policy và feature flags | Hạ tầng toàn hệ thống |
| Integration test | API/schema versions, DB/broker version, auth, timeout, network và transaction settings | Browser UI nếu không thuộc phạm vi |
| System test | Build của các service, routing, flags, IAM, data set, sandbox và topology | Chi tiết nội bộ không ảnh hưởng tới kết luận |
| Acceptance/UAT | Release candidate, role, workflow, policy, locale và dữ liệu đại diện | Các thông số thấp tầng không tác động tiêu chí chấp nhận |
| Performance test | Resource limits, replicas, workload, data volume/distribution, network, cache và DB config | Nội dung UI không liên quan tới bottleneck |
| Security test | IAM, role/scope, TLS, gateway, policy, dependency version và test identity | Secret thô hoặc dữ liệu cá nhân thật |

### 7.1. Unit test

Unit test thường chạy trong process và có ít phụ thuộc. Tuy nhiên, cần ghi runtime và thư viện nếu chúng ảnh hưởng precision, parsing, date/time hoặc serialization. Nếu dùng random generator, lưu seed.

### 7.2. Integration test

Ghi rõ dependency thật hay mô phỏng. Ví dụ database version, schema revision, transaction isolation, broker version, API contract và auth scope có thể quyết định kết quả.

### 7.3. System/performance test

Với system test, ghi build của các service liên quan và cấu hình routing/feature flags. Với performance test, ghi thêm resource limits, topology, workload profile, data volume, cache state và network profile. Nếu thiếu các thông tin này, so sánh throughput giữa hai run có thể không có ý nghĩa.

## 8. Ghi nhận cấu hình bảo mật mà không làm lộ secret

Khả năng tái hiện không phải lý do để lưu password, API key hoặc private key vào báo cáo, log hay repository.

### 8.1. Những gì không nên ghi ở dạng giá trị thô

- Password, API key, access token, refresh token.
- Private key, signing key, certificate private material.
- Database credential.
- Session cookie.
- OTP hoặc mã khôi phục.
- Thông tin cá nhân không cần thiết.

### 8.2. Ghi reference và metadata thay thế

Có thể ghi:

- Tên secret reference hoặc secret manager path.
- Secret version ID nếu hệ thống hỗ trợ.
- Trạng thái secret được cấp khi chạy.
- Scope/role mà credential test được cấp.
- Thời điểm rotate hoặc expiry nếu liên quan.
- Hash/fingerprint an toàn nếu policy cho phép và không thể dùng để suy ngược secret.

Ví dụ:

~~~yaml
credential:
  identity: "test-runner-payment"
  role: "PAYMENT_SANDBOX_CLIENT"
  secret_reference: "secret-manager://qa/payment-client"
  secret_version: "version-12"
  raw_value: "[OMITTED]"
~~~

Không đưa giá trị bí mật vào manifest chỉ để người khác copy lại. Người tái hiện cần được cấp quyền riêng qua cơ chế quản lý secret.

### 8.3. Redaction phải được kiểm tra

Trước khi chia sẻ artifact:

- Kiểm tra log, screenshot, request/response và manifest.
- Che token, cookie, email/phone và dữ liệu định danh nếu không cần.
- Kiểm tra stack trace có in environment variables hay không.
- Không lưu secret trong command line nếu nó có thể xuất hiện trong process list hoặc log.
- Hạn chế quyền đọc artifact và thời gian retention.

Redaction không nên xóa mất mọi dấu vết cần thiết. Hãy giữ secret reference, identity, scope và version để người có quyền có thể chuẩn bị lại điều kiện.

## 9. Cấu hình thời gian, locale và randomness

Đây là các nguồn khác biệt dễ bị bỏ qua.

### 9.1. Time và timezone

Ghi:

- Clock là real-time hay fixed/test clock.
- Timestamp bắt đầu và kết thúc của run.
- Timezone của runner, ứng dụng và dữ liệu.
- Timezone của tenant/cửa hàng nếu có.
- Clock skew hoặc cơ chế đồng bộ nếu kiểm tra phân tán.

Ví dụ, test voucher hết hạn lúc 00:00 theo Asia/Ho_Chi_Minh sẽ khác với 00:00 UTC. Chỉ ghi “ngày 1/1” là chưa đủ.

### 9.2. Locale và định dạng

Ghi locale và cấu hình có thể ảnh hưởng:

- Dấu phân cách thập phân và hàng nghìn.
- Định dạng ngày/tháng.
- Ngôn ngữ và collation.
- Quy tắc sắp xếp chuỗi.
- Đơn vị tiền và hiển thị số.

Ví dụ \`1,234\` có thể được diễn giải khác theo locale. Nếu test parsing/formatting, locale là một phần của test condition.

### 9.3. Random seed và generator

Với test sinh dữ liệu ngẫu nhiên:

- Ghi seed.
- Ghi generator version.
- Ghi cấu hình phân bố và giới hạn.
- Lưu input gây lỗi tối thiểu.
- Ghi thứ tự thực thi nếu test phụ thuộc thứ tự.

Seed giống nhau không bảo đảm tái hiện nếu generator version hoặc thứ tự tiêu thụ random khác. Vì vậy, khi failure quan trọng, lưu cả input đã sinh chứ không chỉ seed.

## 10. Ghi cấu hình dependency và network

Dependency có thể đổi version hoặc behavior mà không thay đổi mã ứng dụng đang kiểm thử.

### 10.1. Thông tin dependency

- Tên service/library và version.
- API/schema/contract version.
- Mode: real, sandbox, fake, stub hoặc service virtualization.
- Scenario/configuration ID.
- Endpoint identifier/region, không nhất thiết ghi URL có chứa secret.
- Timeout, retry, circuit breaker và connection pool.
- Rate limit và quota nếu liên quan.
- Certificate/CA reference nếu kiểm tra TLS.

### 10.2. Network profile

Nếu test liên quan network, ghi:

- Region hoặc network segment.
- Proxy/gateway.
- TLS version và certificate reference.
- Latency profile, packet loss, bandwidth.
- DNS/routing assumptions.
- Firewall/security group revision.

Không cần ghi tất cả chi tiết network cho một unit test thuần. Chỉ ghi khi có ảnh hưởng đến mục tiêu.

### 10.3. Sandbox scenario có thể thay đổi

Payment sandbox có thể cung cấp nhiều scenario: approved, declined, pending, timeout, callback duplicate. Ghi tên scenario và version/snapshot nếu có. Nếu chỉ ghi “sandbox”, người khác không biết test đã kích hoạt phản hồi nào.

## 11. Phát hiện configuration drift

**Configuration drift** là sự khác biệt giữa cấu hình hiện tại với baseline hoặc cấu hình dự kiến. Drift có thể xảy ra giữa hai môi trường hoặc trong cùng một môi trường theo thời gian.

### 11.1. Ví dụ drift

- Staging có \`retry_max_attempts=3\`, production có 1.
- Một tenant được bật feature flag thủ công.
- DB migration ở staging mới hơn production.
- Certificate đã rotate nhưng test runner dùng certificate cũ.
- Cache TTL thay đổi sau deployment.
- Một service dùng API version mới, service khác vẫn dùng version cũ.

### 11.2. So sánh manifest

Khi hai run khác kết quả, so sánh:

1. Build/artifact và commit.
2. Effective configuration và nguồn override.
3. Feature flag và scope.
4. Runtime và dependency versions.
5. Database/schema và seed data.
6. Identity, role và secret version reference.
7. Time, locale và random seed.
8. Network, resources và topology.

Đừng chỉ so sánh file YAML gốc nếu runtime có override từ environment variables hoặc remote config.

### 11.3. Config diff cần có ngữ cảnh

Không phải mọi khác biệt đều là nguyên nhân. Một khác biệt chỉ có ý nghĩa khi nó có thể ảnh hưởng hành vi đang kiểm tra. Ghi:

- Giá trị trước/sau.
- Nguồn thay đổi.
- Thời điểm thay đổi.
- Scope áp dụng.
- Mục tiêu test bị ảnh hưởng.
- Owner hoặc change ID.

Không cần làm test thất bại chỉ vì một giá trị metadata không liên quan khác nhau.

## 12. Tạo snapshot và đảm bảo khả năng tái hiện

### 12.1. Snapshot bất biến

Với test run quan trọng, lưu snapshot hoặc reference tới:

- Commit/build/image digest.
- Config repository revision.
- Feature flag snapshot.
- Schema/migration revision.
- Dependency version.
- Data fixture/generator version.
- Test runner version và command.

Artifact nên được lưu theo run ID và không bị ghi đè bởi lần chạy khác.

### 12.2. Configuration as code

Quản lý cấu hình bằng code/manifest có version giúp:

- Review thay đổi.
- So sánh các môi trường.
- Tạo lại environment.
- Xác định ai đã thay đổi cấu hình.
- Liên kết config với build.

Secret vẫn cần được quản lý riêng, không commit vào repository.

### 12.3. Tái hiện có thể có nhiều mức

Không phải lúc nào cũng tái hiện tuyệt đối được:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Exact reproduction** | Khôi phục cùng build, config, data, dependency và điều kiện cần thiết | Test deterministic trong container được pin version |
| **Functional reproduction** | Khôi phục điều kiện đủ để tái hiện hành vi/defect | Dùng sandbox tương thích thay provider thật |
| **Approximate reproduction** | Chỉ tái hiện một phần điều kiện, còn khác biệt được ghi | Dùng DB nhỏ hơn cho lỗi logic không phụ thuộc scale |
| **Not reproducible yet** | Thiếu thông tin hoặc dependency không còn truy cập | Sandbox scenario đã bị xóa, không còn snapshot |

Báo cáo phải nêu mức nào đạt được. Không gọi approximate reproduction là exact.

### 12.4. Tái hiện không đồng nghĩa chạy lại đúng thứ tự thời gian

Với race condition hoặc distributed system, kết quả có thể phụ thuộc scheduling, network jitter và concurrency. Manifest giúp tái tạo nhiều điều kiện, nhưng có thể không tái tạo chính xác timing. Cần lưu trace, event sequence, seed, concurrency profile và các mốc thời gian liên quan.

## 13. Cấu hình trong CI/CD và test automation

Pipeline có thể chạy test trên nhiều runner, container hoặc environment. Cấu hình cần được gắn với mỗi run.

### 13.1. Thông tin pipeline cần lưu

- Pipeline/job/run ID.
- Source commit và artifact digest.
- Runner image và tool versions.
- Parameters, profile và feature flags.
- Environment/namespace.
- Test suite và test selection.
- Parallel workers/sharding.
- Random seed.
- Dependency versions và service modes.
- Exit status, report và artifact locations.

### 13.2. Không để config ngầm

Tránh phụ thuộc vào:

- Biến môi trường có trên một máy nhưng không được khai báo.
- File config cục bộ không commit.
- Giá trị default khác nhau giữa runner.
- Thứ tự chạy test ngẫu nhiên nhưng không lưu seed.
- Remote flag thay đổi giữa lúc test đang chạy.

Nên khai báo rõ profile và version, validate cấu hình đầu run, và lưu snapshot các giá trị hiệu lực được phép công bố.

### 13.3. Kiểm tra cấu hình trước khi chạy

Có thể có một bước preflight tự động:

- Xác minh build và config revision.
- Kiểm tra dependency health/version.
- Kiểm tra schema migration.
- Kiểm tra feature flag bắt buộc.
- Xác minh test data namespace.
- Kiểm tra secret reference có sẵn mà không in secret.
- Ghi manifest trước khi test bắt đầu.

Nếu preflight fail, báo BLOCKED hoặc environment failure theo quy ước; không chạy tiếp rồi gán lỗi cho sản phẩm.

## 14. Ví dụ: tái hiện failure trong checkout

Giả sử test run A báo tổng tiền 405.000 VND nhưng run B báo 415.000 VND với cùng test data. Nhóm nghi ngờ cấu hình.

### 14.1. So sánh hai run

| Thành phần | Run A | Run B | Có thể ảnh hưởng? |
| --- | --- | --- | --- |
| Build | 2.4.1 | 2.4.1 | Chưa thấy khác biệt |
| Pricing policy | V3 | V3 | Không khác |
| Feature flag \`shipping-v2\` | true | false | Có, chọn nhánh tính phí khác |
| Tax policy | V2 | V2 | Không khác |
| Locale | vi-VN | en-US | Có thể ảnh hưởng parsing/format nếu input là chuỗi |
| Database schema | migration-018 | migration-018 | Không khác theo snapshot |
| Promotion provider | sandbox scenario A | sandbox scenario A | Chưa thấy khác biệt |
| Test data | fixture-v4 | fixture-v4 | Cần kiểm tra trạng thái thực tế |

Run A và B có cùng build nhưng feature flag khác. Điều này đủ để giải thích vì sao hai run có thể thực hiện hai luồng logic khác nhau. Cần kiểm tra effective flag scope và xác minh test đã dùng đúng profile.

### 14.2. Quy trình điều tra

1. Giữ lại report và manifest của cả hai run.
2. Xác minh cùng input và initial state.
3. So sánh effective feature flags.
4. Xác minh nguồn override và thời điểm snapshot.
5. Chạy lại với cấu hình được pin theo mục tiêu.
6. Nếu kết quả vẫn khác, tiếp tục kiểm tra locale, data state, dependency và timing.
7. Ghi kết luận: defect sản phẩm, config drift hay test setup issue.

Không nên sửa expected từ 405.000 thành 415.000 chỉ để test PASS. Trước hết phải xác định policy và cấu hình nào được yêu cầu cho run.

## 15. Báo cáo test result gắn với configuration manifest

Một báo cáo tốt giúp người đọc trả lời:

- Test nào đã chạy?
- Trên build và môi trường nào?
- Cấu hình hiệu lực là gì?
- Dữ liệu và trạng thái ban đầu nào được dùng?
- Dependency thật hay mô phỏng?
- Kết quả và evidence ở đâu?
- Những khác biệt nào giới hạn khả năng kết luận?

### 15.1. Mẫu báo cáo

~~~text
Test Run ID:
Purpose / Risk:
Test Suite / Test IDs:
Started / Finished (timezone):

Build:
  - Commit:
  - Artifact/image digest:

Environment:
  - Environment ID:
  - Runtime / OS:
  - Topology / resources:

Effective configuration:
  - Profile:
  - Config revision:
  - Feature flags and scope:
  - Policy version:
  - Timeout / retry / cache:
  - Locale / timezone / clock:

Dependencies:
  - Service/API versions:
  - Real / sandbox / stub / fake:
  - Scenario IDs:

Data:
  - Fixture/dataset version:
  - Namespace / seed:
  - Initial state:

Execution:
  - Runner/framework version:
  - Command/parameters:
  - Parallelism:

Results:
  - PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE:
  - Defect IDs:
  - Evidence links:

Security:
  - Secret references only; no raw secret
  - Redaction status:

Known differences / assumptions:
Reproduction level:
Owner / reviewer:
~~~

### 15.2. Gắn manifest với defect report

Khi mở defect, liên kết:

- Test run ID.
- Build/commit.
- Config manifest hoặc snapshot reference.
- Test data ID và initial state.
- Request/correlation/trace ID.
- Actual/expected result.
- Reproduction steps.

Nhờ đó developer có thể khôi phục điều kiện cần thiết mà không phải hỏi lại nhiều vòng.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ ghi tên môi trường “staging” | Không biết build/config/dependency thực tế | Ghi environment ID, build và config revision |
| Chỉ lưu file config gốc | Bỏ qua override và giá trị hiệu lực | Snapshot effective config và precedence |
| Không ghi feature flags | Cùng build nhưng chạy nhánh khác | Ghi flag value, scope và snapshot ID |
| Ghi “database” mà không có version/schema | Khó tái hiện query/transaction behavior | Ghi engine, version, migration và isolation |
| Không ghi timeout/retry | Failure timing không thể giải thích | Ghi network/client policy liên quan |
| Lưu secret thô trong manifest | Rò rỉ credential | Dùng secret reference/version và redaction |
| Chỉ ghi random seed | Không tái hiện nếu generator/order thay đổi | Lưu seed, generator version và input gây lỗi |
| Coi manifest là ảnh chụp toàn bộ runtime | Bỏ sót thay đổi trong lúc test | Ghi snapshot time và runtime changes |
| Không ghi test data version | Cùng test ID nhưng dữ liệu khác | Gắn fixture/dataset version và namespace |
| So sánh hai run mà không xét config | Kết luận nhầm defect hoặc flaky test | Diff manifest và xác định khác biệt có liên quan |
| Gọi approximate reproduction là exact | Người đọc đánh giá quá mức bằng chứng | Nêu rõ reproduction level và giới hạn |

## 17. Quy trình ghi lại cấu hình

1. **Xác định mục tiêu và rủi ro:** cấu hình nào có thể ảnh hưởng hành vi?
2. **Liệt kê nguồn cấu hình:** code defaults, profile, env vars, deployment, secret manager, remote flags.
3. **Xác định precedence:** nguồn nào thắng khi có override?
4. **Thu thập giá trị hiệu lực:** lấy snapshot ở thời điểm phù hợp.
5. **Gắn phiên bản:** build, runtime, dependency, schema, policy, fixture và runner.
6. **Ghi context môi trường:** topology, resources, network, identity, time và locale khi liên quan.
7. **Bảo vệ secret:** chỉ lưu reference/version và metadata an toàn.
8. **Tạo manifest bất biến:** gắn run ID và lưu cùng report/artifacts.
9. **Kiểm tra drift:** so sánh với baseline hoặc run trước khi cần.
10. **Chạy test và lưu evidence:** request ID, trace, logs và kết quả.
11. **Ghi giới hạn:** dependency không cố định, khác biệt môi trường và reproduction level.
12. **Lưu trữ/cleanup:** áp dụng retention và quyền truy cập phù hợp.

### 17.1. Checklist trước khi chạy

- [ ] Build/commit/artifact đã được xác định.
- [ ] Config revision và profile được ghi.
- [ ] Effective feature flags và scope đã được xác minh.
- [ ] Policy/config version phù hợp với test basis.
- [ ] Dependency versions/modes/scenarios đã được ghi.
- [ ] Database/schema/seed data được xác định nếu liên quan.
- [ ] Identity/role/tenant đã được kiểm soát.
- [ ] Timezone/clock/locale đã được xác định khi liên quan.
- [ ] Runner version, parameters, parallelism và seed được ghi.
- [ ] Secret reference được dùng thay cho secret thô.
- [ ] Manifest được gắn với test run ID.

### 17.2. Checklist sau khi chạy

- [ ] Kết quả có liên kết tới manifest và build.
- [ ] Evidence có request/correlation/trace ID phù hợp.
- [ ] Có ghi nhận thay đổi cấu hình trong lúc run.
- [ ] Known differences và assumptions được nêu.
- [ ] Defect report có đủ thông tin tái hiện.
- [ ] Artifact không chứa secret hoặc dữ liệu nhạy cảm ngoài phạm vi.
- [ ] Reproduction level được đánh giá đúng.
- [ ] Data/environment cleanup và retention được thực hiện theo policy.

## 18. Bài tập thực hành

### Bài 1 — Tìm nguyên nhân hai run khác kết quả

Hai test run cùng build và test data nhưng run A PASS, run B FAIL. Run A có \`payment_callback_v2=true\`, run B có false; timeout cũng lần lượt là 5 giây và 1 giây.

**Câu hỏi:** Những khác biệt nào có thể giải thích kết quả? Cần thu thập thêm gì?

**Gợi ý:** Feature flag có thể chọn luồng callback khác; timeout có thể làm run B hết thời gian trước khi callback. Cần ghi effective config, flag scope, dependency scenario, timestamp và trace.

### Bài 2 — Viết manifest tối thiểu

Bạn cần tái hiện một integration test với PostgreSQL và message broker.

Hãy liệt kê ít nhất 10 trường cấu hình/phiên bản cần ghi.

**Gợi ý:** Build/commit, runner version, DB engine/version, schema revision, isolation level, broker version, topic/config, service versions, timeout/retry, test data namespace, seed, feature flags và environment ID.

### Bài 3 — Xử lý secret trong báo cáo

Một test report đang chứa access token và database password để người khác copy chạy lại.

Hãy đề xuất cách thay thế nhưng vẫn giữ khả năng truy nguyên.

**Gợi ý:** Xóa raw values; ghi secret manager reference/version, identity, role/scope và cách yêu cầu quyền. Kiểm tra log/artifact khác để redaction.

### Bài 4 — Phân biệt config với test data

Trong test voucher, các yếu tố sau thuộc nhóm nào: feature flag, voucher code, voucher status, tax policy version, random seed, database schema?

**Gợi ý:** Feature flag và tax policy version là config/policy; voucher code là input/test data; voucher status là state data; random seed là execution/generator configuration; database schema là dependency/environment version. Một số yếu tố có thể được phân loại theo metadata model của đội nhưng phải ghi rõ.

### Bài 5 — Đánh giá mức tái hiện

Một defect chỉ tái hiện được trên staging với payment sandbox scenario đã bị xóa. Nhóm có build, config snapshot và test data nhưng không thể khôi phục scenario provider.

**Câu hỏi:** Có thể gọi đây là exact reproduction không? Cần ghi giới hạn gì?

**Gợi ý:** Không. Đây là reproduction chưa đầy đủ hoặc approximate nếu có thể mô phỏng phần còn lại. Ghi scenario không còn, dependency khác biệt và bằng chứng còn thiếu.

### Bài 6 — So sánh configuration drift

Lập một bảng so sánh hai môi trường test của cùng một ứng dụng. Chọn ít nhất sáu chiều, nêu khác biệt, mức liên quan tới test objective và cách xử lý.

**Gợi ý:** So sánh build, flags, DB/schema, dependency, timeout/retry, identity, timezone, resources và data version. Không phải khác biệt nào cũng là blocker; cần gắn với failure mode và rủi ro.

## 19. Ghi nhớ

**Kết quả kiểm thử chỉ có thể được hiểu và tái hiện khi gắn với cấu hình hiệu lực và điều kiện chạy liên quan.** Ghi tên môi trường hoặc file config gốc là chưa đủ nếu build, feature flag, dependency, policy, dữ liệu, clock và giá trị override có thể thay đổi hành vi.

Hãy tạo manifest theo test run, ghi nguồn và precedence của cấu hình, snapshot giá trị hiệu lực, version hóa build/dependency/data và bảo vệ secret bằng reference thay vì giá trị thô. Khi hai lần chạy khác nhau, so sánh manifest trước khi kết luận defect hoặc flaky test. Nêu rõ mức tái hiện và các khác biệt còn lại. **Một bản ghi cấu hình tốt giúp người khác hiểu test đã chạy trong điều kiện nào, tái tạo điều kiện đó trong phạm vi có thể và đánh giá đúng giới hạn của kết quả.**
