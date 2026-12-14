# Khác biệt giữa môi trường phát triển, kiểm thử và vận hành

> **Chương: Môi trường và cô lập** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một phần mềm có thể chạy đúng trên máy của developer nhưng lỗi khi triển khai lên môi trường kiểm thử hoặc production. Nguyên nhân có thể đến từ cấu hình, phiên bản dependency, dữ liệu, quyền truy cập, network, dịch vụ bên ngoài hoặc cách triển khai. Vì vậy, kiểm thử cần hiểu rõ mỗi môi trường được tạo ra để làm gì, khác nhau ở đâu và bằng chứng thu được có thể áp dụng tới mức nào. Bài học này giải thích sự khác biệt giữa **development, testing và production**, cách quản lý cấu hình/dữ liệu, cô lập test, duy trì độ tương đồng cần thiết và chuyển build an toàn giữa các môi trường.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả mục đích, người sử dụng và đặc điểm của môi trường development, testing và production.
2. Phân biệt môi trường kiểm thử như integration, QA, UAT, performance và staging/pre-production.
3. Giải thích vì sao cùng một artifact có thể hoạt động khác nhau khi cấu hình, dữ liệu hoặc dependency thay đổi.
4. Xác định thành phần tạo nên một môi trường: ứng dụng, cấu hình, hạ tầng, dữ liệu, dịch vụ ngoài, quyền và quan sát.
5. Chuẩn bị dữ liệu kiểm thử an toàn, có thể tái tạo và cô lập giữa các test run.
6. Nhận diện environment drift và lựa chọn mức độ parity phù hợp với rủi ro.
7. Thiết kế quy trình promote cùng artifact qua các môi trường và xác minh sau triển khai.
8. Phân biệt lỗi sản phẩm với lỗi cấu hình, dữ liệu, dependency hoặc môi trường.

## 2. Môi trường phần mềm là gì?

**Môi trường phần mềm (software environment)** là tập hợp điều kiện mà ứng dụng được xây dựng, chạy, kiểm thử hoặc vận hành. Một môi trường không chỉ là một máy chủ hay một URL. Nó bao gồm nhiều thành phần:

- **Artifact và phiên bản:** binary, container image, package, commit, schema version.
- **Runtime và nền tảng:** hệ điều hành, ngôn ngữ, runtime, framework, thư viện, container platform.
- **Cấu hình:** endpoint, feature flag, timeout, giới hạn, locale, múi giờ và tham số vận hành.
- **Hạ tầng:** compute, network, storage, database, cache, queue và load balancer.
- **Dữ liệu:** dữ liệu thử, dữ liệu nghiệp vụ, seed, snapshot, dữ liệu đã ẩn danh.
- **Dependency:** dịch vụ nội bộ, nhà cung cấp ngoài, sandbox, simulator hoặc mock.
- **Danh tính và quyền:** tài khoản, role, secret, certificate, policy truy cập.
- **Quan sát và vận hành:** log, metric, trace, alert, dashboard, backup và runbook.

Hai môi trường có cùng mã nguồn nhưng khác runtime, cấu hình hoặc dữ liệu vẫn có thể tạo ra hành vi khác nhau. Vì vậy, khi báo cáo test, cần ghi rõ build, môi trường, cấu hình quan trọng và dependency được sử dụng.

### 2.1. Phân biệt môi trường với cấu hình

Môi trường là bối cảnh tổng thể; cấu hình là một phần của bối cảnh đó. Ví dụ, QA là một môi trường, còn URL của Payment Gateway sandbox, mức log và feature flag là các giá trị cấu hình trong QA.

Không nên dùng một biến môi trường duy nhất như tên môi trường để suy ra mọi hành vi. Một ứng dụng có thể có cùng deployment environment nhưng nhiều cấu hình tenant, feature flag hoặc endpoint theo khu vực.

## 3. Ba nhóm môi trường chính

### 3.1. Development environment — môi trường phát triển

**Mục đích:** giúp developer xây dựng, chạy và kiểm tra thay đổi nhanh trong quá trình phát triển.

**Người sử dụng:** developer, đôi khi có designer hoặc kỹ sư tích hợp.

**Đặc điểm thường gặp:**

- Có thể chạy trên laptop, container cục bộ hoặc namespace dùng riêng.
- Có hot reload, debugger, log chi tiết và công cụ phát triển.
- Dùng dữ liệu giả lập, seed data hoặc database cục bộ.
- Dependency có thể được thay bằng mock/stub để phát triển độc lập.
- Cấu hình ưu tiên tốc độ phản hồi và khả năng chẩn đoán.
- Thay đổi thường xuyên, có thể chưa ổn định và không đại diện cho bản phát hành.

**Ví dụ:** developer chạy API trên máy cá nhân, dùng database container với vài tài khoản và sản phẩm mẫu, Payment Gateway được thay bằng simulator.

Môi trường development phù hợp để phát hiện lỗi logic sớm. Nó không đủ để chứng minh tích hợp thật, cấu hình triển khai hoặc hành vi production.

### 3.2. Testing environment — môi trường kiểm thử

**Mục đích:** cung cấp bối cảnh có kiểm soát để tester và nhóm liên quan xác minh chức năng, tích hợp, chất lượng và tiêu chí chấp nhận.

**Người sử dụng:** QA/tester, developer, product owner, business user, automation runner và nhóm vận hành tùy loại test.

**Đặc điểm thường gặp:**

- Có build/artifact được định danh và triển khai theo quy trình.
- Cấu hình gần với cách ứng dụng được triển khai thật ở những phần quan trọng.
- Dữ liệu được chuẩn bị, ẩn danh hoặc tạo riêng cho mục tiêu kiểm thử.
- Dependency có thể là thật, sandbox hoặc simulator; phải ghi rõ.
- Có quyền truy cập theo vai trò và thời gian.
- Log, metric, trace và công cụ thu thập evidence được bật phù hợp.
- Có thể được chia thành nhiều môi trường theo mục tiêu: integration, QA, UAT, performance, staging.

Môi trường kiểm thử cần ổn định đủ để tái hiện kết quả, nhưng vẫn có thể thay đổi theo lịch triển khai và hoạt động test. Nếu nhiều nhóm dùng chung, cần có quy tắc đặt lịch, dữ liệu và quyền sở hữu.

### 3.3. Production environment — môi trường vận hành

**Mục đích:** phục vụ người dùng thật và hoạt động nghiệp vụ thật.

**Người sử dụng:** khách hàng, nhân viên vận hành, hệ thống đối tác và đội hỗ trợ được phân quyền.

**Đặc điểm thường gặp:**

- Chứa dữ liệu thật và có thể chứa dữ liệu cá nhân, tài chính hoặc thông tin nhạy cảm.
- Có yêu cầu cao về bảo mật, tính sẵn sàng, tính toàn vẹn và khả năng phục hồi.
- Cấu hình được quản lý chặt, thay đổi theo quy trình phê duyệt.
- Truy cập production có kiểm soát và audit.
- Có monitoring, alert, backup, incident response và runbook.
- Thay đổi cần kế hoạch triển khai, rollback hoặc forward recovery.
- Kiểm thử phải tránh gây giao dịch giả, mất dữ liệu hoặc ảnh hưởng người dùng.

Production không phải môi trường để thử tùy ý. Một số kiểm tra an toàn như health/readiness, synthetic monitoring hoặc canary có thể chạy trong production khi đã được thiết kế, phê duyệt và giới hạn tác động.

### 3.4. Bảng so sánh tổng quan

| Khía cạnh | Development | Testing | Production |
| --- | --- | --- | --- |
| Mục tiêu | Xây dựng và debug | Xác minh chất lượng, rủi ro và tiêu chí | Phục vụ nghiệp vụ thật |
| Người dùng chính | Developer | Tester, QA, nghiệp vụ, automation | Khách hàng và vận hành |
| Tần suất thay đổi | Cao | Theo build/test cycle | Có kiểm soát chặt |
| Dữ liệu | Giả lập/seed/cục bộ | Test, ẩn danh hoặc snapshot được phép | Dữ liệu thật |
| Dependency | Có thể mock/stub | Thật, sandbox hoặc simulator theo scope | Dịch vụ production |
| Log | Chi tiết phục vụ debug | Đủ điều tra test, tránh lộ dữ liệu | Theo chính sách vận hành và bảo mật |
| Quyền | Developer sandbox | Theo vai trò test và thời hạn | Least privilege, audit và phê duyệt |
| Ổn định | Có thể thay đổi liên tục | Cần đủ ổn định để tái hiện | Cần độ tin cậy và sẵn sàng cao |
| Tác động dữ liệu | Thấp nếu dùng dữ liệu cục bộ | Được kiểm soát và cleanup | Có thể ảnh hưởng người thật |
| Quyết định | Sửa và phát triển | Pass/fail/blocked, readiness | Vận hành, release và incident |

Các đặc điểm trên là thông lệ phổ biến, không phải quy tắc cứng cho mọi tổ chức. Một nhóm có thể dùng container development gần production hoặc dùng testing environment có cấu hình tối giản. Điều quan trọng là biết sự khác biệt và giới hạn bằng chứng.

## 4. Các loại môi trường kiểm thử

Không phải mọi môi trường testing đều có cùng mục đích.

| Loại môi trường | Mục tiêu | Ví dụ kiểm tra |
| --- | --- | --- |
| **Local/dev integration** | Kiểm tra các component phối hợp trong quá trình phát triển | API và database cục bộ |
| **Integration test environment** | Xác minh contract và tương tác giữa service | Order Service gọi Inventory Service |
| **QA/test environment** | Kiểm tra chức năng và regression trên build được triển khai | Luồng đặt hàng, quyền, dữ liệu biên |
| **UAT environment** | Cho người dùng/nghiệp vụ xác nhận nhiệm vụ và tiêu chí chấp nhận | Nhân viên xử lý đơn theo quy trình thật |
| **Performance environment** | Đo hiệu năng, tải, khả năng mở rộng và tài nguyên | Load test với dataset và cấu hình xác định |
| **Security test environment** | Kiểm tra bảo mật theo phạm vi được phép | Phân quyền, xác thực, cấu hình bảo mật |
| **Staging / pre-production** | Diễn tập triển khai và xác minh gần production | Smoke, migration, cấu hình và luồng chính |

Một môi trường có thể phục vụ nhiều mục tiêu, nhưng cần tách dữ liệu, quyền và lịch chạy để test không ảnh hưởng lẫn nhau. Ví dụ, load test có thể làm chậm QA nếu cùng dùng database hoặc queue.

### 4.1. Staging không đồng nghĩa production

Staging thường được thiết kế gần production để kiểm tra quy trình triển khai và một số rủi ro cấu hình. Tuy nhiên, staging có thể khác production ở:

- Kích thước và số lượng node.
- Dữ liệu và mức tải.
- Endpoint sandbox của đối tác.
- Chính sách quyền và secret.
- Tính sẵn sàng, backup và cơ chế failover.
- Feature flag hoặc dịch vụ bị vô hiệu hóa.

Do đó, kết quả staging không tự động chứng minh production sẽ có hành vi giống hệt. Cần ghi rõ mức parity và những điểm khác biệt quan trọng.

## 5. Vì sao cùng một ứng dụng chạy khác nhau giữa các môi trường?

Các khác biệt thường gặp:

### 5.1. Cấu hình

- API endpoint trỏ tới dịch vụ khác.
- Timeout, retry, cache TTL hoặc connection pool khác nhau.
- Feature flag bật ở QA nhưng tắt ở production hoặc ngược lại.
- Locale, timezone, currency và định dạng ngày khác.
- CORS, callback URL hoặc allowed origin không giống nhau.

Một cấu hình sai có thể khiến ứng dụng kết nối nhầm database, gọi nhầm sandbox/production hoặc xử lý ngày hết hạn khác nhau.

### 5.2. Runtime và dependency

- Phiên bản runtime hoặc thư viện không giống.
- Hệ điều hành, kiến trúc CPU hoặc locale khác.
- Container image được build lại giữa các môi trường thay vì promote cùng artifact.
- Dependency bên ngoài có phiên bản hoặc contract khác.
- Certificate hoặc trust store không giống.

Nếu lỗi chỉ xảy ra trên một runtime, test ở local có thể không phát hiện được.

### 5.3. Dữ liệu

- Số lượng, phân bố và độ cũ của dữ liệu khác.
- Database schema hoặc migration chưa đồng bộ.
- Dữ liệu test thiếu trạng thái hiếm hoặc quan hệ phức tạp.
- Cache chứa dữ liệu cũ.
- Dữ liệu production có giá trị, độ dài hoặc tính không đồng nhất mà dữ liệu test không có.

### 5.4. Network và topology

- DNS, firewall, proxy hoặc routing khác.
- Service chạy cùng máy trong local nhưng qua network trong testing/production.
- TLS, certificate, service discovery và load balancer có cấu hình khác.
- Nhiều instance trong production làm lộ race condition hoặc session không chia sẻ đúng.

### 5.5. Tải và hành vi người dùng

- Local chỉ có một người dùng; production có nhiều request đồng thời.
- Dataset production lớn hơn.
- Background jobs và scheduler chạy thường xuyên hơn.
- Queue, cache và database chịu tải khác.

Một test pass trên local không chứng minh ứng dụng đáp ứng tải hoặc điều kiện đồng thời trong production.

## 6. Quản lý cấu hình theo môi trường

Cấu hình nên được tách khỏi mã nguồn và quản lý theo nguyên tắc an toàn, có thể truy vết.

### 6.1. Những gì thường thay đổi theo môi trường

- Endpoint của database, cache, queue và API.
- Credential/secret được cấp riêng.
- Log level và telemetry sampling.
- Timeout, retry, rate limit và pool size.
- Feature flags.
- Email/payment/storage provider.
- Locale, timezone và currency nếu được cấu hình theo deployment.

### 6.2. Ví dụ cấu hình minh họa

```yaml
app:
  environment: testing
  log_level: INFO

dependencies:
  payment:
    mode: sandbox
    base_url: https://payment-sandbox.example.test
  inventory:
    timeout_ms: 1500

features:
  new_checkout: true
```

Đây là cấu trúc minh họa, không phải cấu hình thực tế. Endpoint và giá trị phải được cấp bởi hệ thống quản lý cấu hình của dự án.

### 6.3. Nguyên tắc quản lý cấu hình

- **Tách config khỏi artifact:** cùng một artifact có thể được triển khai với cấu hình phù hợp từng môi trường.
- **Không lưu secret trong source code:** dùng secret manager hoặc cơ chế quản lý bí mật được phê duyệt.
- **Không sao chép secret production sang testing/dev:** cấp credential riêng, giới hạn quyền và thời hạn.
- **Validate config khi khởi động:** thiếu biến bắt buộc hoặc sai định dạng cần báo rõ.
- **Có version và audit:** biết ai thay đổi cấu hình, thay đổi gì và khi nào.
- **Giới hạn quyền sửa:** không để mọi tester hoặc developer có thể thay đổi config production.
- **Tránh cấu hình ngầm:** ghi rõ giá trị mặc định và nguồn override.
- **Review khác biệt:** so sánh config theo schema/allowlist, không in secret ra log.

### 6.4. Feature flag cần được kiểm thử

Một feature flag tạo thêm các trạng thái cần xem xét:

- Flag bật và tắt.
- Flag bật cho một nhóm người dùng/tenant.
- Flag thay đổi trong khi phiên người dùng đang hoạt động.
- Flag không đọc được hoặc giá trị mặc định không mong muốn.
- Rollback code nhưng flag vẫn bật.

Không nên chỉ kiểm tra một cấu hình “bật tất cả”. Cần xác định ma trận flag có liên quan tới rủi ro và tránh tạo quá nhiều tổ hợp không có giá trị.

## 7. Dữ liệu giữa development, testing và production

Dữ liệu là khác biệt quan trọng và có thể là nguồn lỗi hoặc rủi ro quyền riêng tư.

### 7.1. Dữ liệu development

Thường dùng:

- Seed data nhỏ, có thể reset.
- Fixture được quản lý phiên bản.
- Dữ liệu giả lập do developer tạo.
- Mock response hoặc simulator.

Mục tiêu là phát triển và debug nhanh. Dữ liệu cần đại diện cho các trường hợp quan trọng, nhưng không cần sao chép toàn bộ production.

### 7.2. Dữ liệu testing

Dữ liệu kiểm thử có thể gồm:

- Synthetic data được tạo theo quy tắc.
- Dữ liệu đã ẩn danh hoặc giả danh theo quy trình được phê duyệt.
- Snapshot đã được làm sạch và giới hạn quyền truy cập.
- Fixture cho giá trị biên, trạng thái hiếm và lỗi.
- Dữ liệu riêng cho từng test run hoặc tenant.

Trước khi sử dụng snapshot từ production, phải có cơ sở được phép, biện pháp giảm thiểu dữ liệu nhạy cảm, kiểm soát quyền, thời hạn lưu và quy trình xóa. Không mặc định dữ liệu production được phép đưa vào QA chỉ vì mục tiêu là làm test thực tế hơn.

### 7.3. Dữ liệu production

Production chứa dữ liệu thật, cần:

- Phân quyền theo nhiệm vụ và nguyên tắc tối thiểu cần thiết.
- Audit truy cập và thay đổi.
- Backup, retention và xóa theo chính sách.
- Bảo vệ dữ liệu cá nhân, tài chính và bí mật.
- Không dùng để thử nghiệm tùy ý hoặc chạy test có tác động không kiểm soát.

### 7.4. Synthetic data và dữ liệu ẩn danh

**Synthetic data** là dữ liệu được tạo ra để mô phỏng đặc điểm cần thiết mà không sao chép trực tiếp bản ghi thật. Nó hữu ích cho dữ liệu biên, dữ liệu hiếm và test lặp lại.

**Data masking/anonymization** biến đổi dữ liệu để giảm khả năng nhận diện cá nhân. Cần phân biệt:

- Masking có thể chỉ che một phần giá trị; dữ liệu vẫn có thể nhận diện nếu kết hợp với thông tin khác.
- Pseudonymization thay định danh bằng giá trị khác nhưng vẫn có thể liên kết lại nếu còn bảng ánh xạ.
- Anonymization cần đánh giá khả năng tái nhận diện theo bối cảnh; không chỉ đổi tên hoặc xóa một cột.

Hãy theo chính sách dữ liệu và hướng dẫn chuyên môn của tổ chức. Không tự khẳng định dữ liệu đã an toàn chỉ vì đã bỏ tên hoặc email.

## 8. Cô lập môi trường và test data

**Test isolation** giúp một test run không làm thay đổi kết quả của test khác và không gây ảnh hưởng ngoài phạm vi dự kiến.

### 8.1. Những gì cần cô lập

- Database/schema hoặc namespace dữ liệu.
- Tài khoản, session và quyền.
- Queue, topic và event consumer.
- File storage, object bucket và đường dẫn.
- Cache key và dữ liệu cache.
- Port, network route và resource dùng chung.
- Feature flag, clock và random seed.
- External sandbox account hoặc test merchant.

### 8.2. Các mức cô lập phổ biến

| Cách cô lập | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| Fixture riêng | Mỗi test tạo dữ liệu riêng và cleanup | Unit/API/integration nhỏ |
| Transaction rollback | Test chạy trong transaction và rollback sau test | Database hỗ trợ và thao tác nằm trong cùng transaction |
| Schema/database riêng | Mỗi suite hoặc worker dùng namespace riêng | Test song song, cần dữ liệu độc lập |
| Tenant/namespace riêng | Tách dữ liệu theo định danh logic | SaaS hoặc môi trường dùng chung |
| Ephemeral environment | Tạo môi trường tạm cho branch/PR/test run rồi xóa | Integration/system test cần hạ tầng riêng |
| Mock/simulator | Thay dependency bằng hành vi điều khiển được | Unit test hoặc kiểm tra tình huống dependency khó tái hiện |

Không có một cách cô lập phù hợp cho mọi test. Ví dụ, transaction rollback có thể không khôi phục được message đã gửi ra queue hoặc email đã gửi tới sandbox; cần cleanup/compensation riêng.

### 8.3. Quy tắc setup và cleanup

Một test đáng tin nên:

1. Tạo dữ liệu cần thiết với định danh duy nhất.
2. Xác minh tiền điều kiện trước khi thực thi.
3. Chạy hành động cần kiểm tra.
4. Quan sát actual result và hậu điều kiện.
5. Cleanup dữ liệu và tài nguyên do test tạo.
6. Ghi nhận cleanup failure vì nó có thể làm nhiễm test sau.

Cleanup cần chạy cả khi assertion fail hoặc test bị timeout. Với dữ liệu có giá trị hoặc tác động bên ngoài, dùng namespace riêng và quy trình xóa được kiểm soát.

## 9. Độ tương đồng giữa môi trường kiểm thử và production

**Environment parity** là mức độ tương đồng giữa các môi trường ở những yếu tố có ảnh hưởng tới hành vi cần kiểm tra.

Không nhất thiết mọi môi trường phải giống production hoàn toàn. Mục tiêu là tái tạo đủ các đặc tính liên quan tới rủi ro:

- Cùng artifact và phiên bản runtime khi cần.
- Cấu hình tương đương ở các tham số quan trọng.
- Cùng loại database, cache, queue hoặc giao thức.
- Topology và network đủ đại diện.
- Dependency thật/sandbox có contract và khác biệt được ghi rõ.
- Dữ liệu có phân bố, độ lớn và trạng thái đại diện.
- Quyền và cơ chế xác thực phù hợp.
- Logging/monitoring đủ để quan sát.

### 9.1. Ví dụ khác biệt làm lỗi chỉ xuất hiện ở production

Trong development, ứng dụng chạy một instance và session lưu trong bộ nhớ. Trong production, có nhiều instance sau load balancer. Nếu session không được chia sẻ hoặc sticky session không được bảo đảm, người dùng có thể đăng nhập ở request đầu nhưng mất phiên ở request tiếp theo.

Để phát hiện:

- Testing environment cần topology nhiều instance hoặc một test tương đương.
- Test cần gửi request qua load balancer, không cố định vào một instance.
- Expected result dựa trên chính sách session đã duyệt.
- Log/trace cần giúp xác định request đi qua instance nào.

Một test local một instance không thể chứng minh hành vi này.

### 9.2. Parity theo rủi ro

Ưu tiên parity ở những thành phần có thể làm thay đổi kết quả:

| Rủi ro | Yếu tố parity quan trọng |
| --- | --- |
| Lỗi truy vấn hoặc migration | Database engine, version, schema và dữ liệu |
| Race condition | Số instance, transaction, isolation level và tải đồng thời |
| Sai callback | Network, TLS, endpoint, contract và retry |
| Lỗi session | Load balancer, session store và topology |
| Sai thời gian | Clock, timezone, locale và scheduler |
| Sai hiệu năng | CPU/memory, dataset, cache, network và load profile |
| Sai quyền | Identity provider, role, policy và token scope |

Khi không thể tạo parity đầy đủ, ghi rõ giới hạn và bổ sung kiểm tra phù hợp ở staging, canary hoặc production monitoring có kiểm soát.

## 10. Environment drift — môi trường bị lệch theo thời gian

**Environment drift** xảy ra khi môi trường thay đổi dần và không còn khớp với cấu hình/phiên bản được mong đợi hoặc với các môi trường khác.

Nguyên nhân:

- Thay đổi thủ công trên máy chủ.
- Một service được cập nhật nhưng service khác chưa cập nhật.
- Secret/certificate hết hạn hoặc được thay mới không đồng bộ.
- Migration chạy ở một môi trường nhưng chưa chạy ở môi trường khác.
- Feature flag hoặc biến cấu hình khác nhau ngoài dự kiến.
- Dependency được nâng phiên bản không qua quy trình.
- Test data và fixture cũ không còn tương thích.

### 10.1. Dấu hiệu

- Test pass ở QA nhưng fail ở staging với cùng artifact.
- Một instance chạy khác các instance còn lại.
- Build được deploy nhưng config version không được ghi nhận.
- Kết quả thay đổi sau khi có thao tác sửa môi trường thủ công.
- Không thể tái tạo môi trường đã tạo ra defect.

### 10.2. Cách giảm environment drift

- Quản lý hạ tầng và cấu hình bằng code khi phù hợp.
- Dùng versioned configuration và schema validation.
- Ghi lại image digest, artifact ID, runtime và migration version.
- Hạn chế thay đổi thủ công; nếu có, phải được ghi nhận và review.
- So sánh cấu hình bằng allowlist/schema, không xuất secret.
- Tạo lại môi trường từ định nghĩa đã quản lý thay vì sửa chữa thủ công kéo dài.
- Có kiểm tra sau deploy và lịch rà soát certificate/secret.

## 11. Promote cùng artifact qua các môi trường

Một quy trình tốt nên build artifact một lần rồi promote artifact đó qua các môi trường, thay vì build lại mỗi lần với kết quả có thể khác.

```mermaid
flowchart LR
    A["Source commit"] --> B["Build artifact"]
    B --> C["Unit / static checks"]
    C --> D["Deploy Development / Integration"]
    D --> E["Integration tests"]
    E --> F["Deploy QA"]
    F --> G["Functional / Regression / Security checks"]
    G --> H["Deploy Staging"]
    H --> I["Smoke / UAT / Release rehearsal"]
    I --> J["Approval and controlled promotion"]
    J --> K["Production"]
    K --> L["Health / Synthetic monitoring"]
```

Tên và thứ tự môi trường tùy quy trình của tổ chức. Sơ đồ minh họa nguyên tắc:

- Artifact cần có định danh bất biến hoặc digest để xác nhận cùng một bản build.
- Cấu hình và secret được cung cấp riêng cho từng môi trường.
- Mỗi lần promote có evidence và người/automation chịu trách nhiệm.
- Nếu phải rebuild, cần coi đó là artifact mới và chạy lại các cổng kiểm tra phù hợp.
- Rollback/forward recovery cần được chuẩn bị trước khi release.

### 11.1. Kiểm tra sau deploy

Sau khi triển khai:

1. Xác nhận đúng artifact/version đã chạy.
2. Kiểm tra readiness/health và dependency bắt buộc.
3. Chạy smoke checks an toàn cho luồng cốt lõi.
4. Xác minh migration/schema và feature flag.
5. Theo dõi error rate, latency, saturation và các chỉ số nghiệp vụ.
6. Nếu có bất thường, áp dụng quy trình rollback hoặc khắc phục đã duyệt.

Smoke pass không đồng nghĩa release đã hoàn tất mọi kiểm thử. Nó chỉ cung cấp bằng chứng ban đầu rằng build hoạt động trong scope đã chạy.

## 12. Kiểm thử an toàn trong production

Production có dữ liệu và người dùng thật, vì vậy kiểm thử phải được giới hạn và kiểm soát.

### 12.1. Các dạng kiểm tra có thể được phép

- **Health/readiness monitoring:** kiểm tra dịch vụ và dependency theo cách không gây thay đổi nghiệp vụ.
- **Synthetic monitoring:** dùng tài khoản và dữ liệu thử được thiết kế riêng, có cleanup và không ảnh hưởng khách hàng.
- **Canary validation:** triển khai cho một tỷ lệ nhỏ hoặc nhóm được kiểm soát, theo dõi chỉ số và điều kiện rollback.
- **Read-only checks:** xác minh trạng thái hoặc cấu hình với quyền chỉ đọc.
- **Operational verification:** kiểm tra backup, alert, dashboard và runbook theo quy trình được phê duyệt.

### 12.2. Những kiểm soát cần có

- Phê duyệt và phạm vi rõ ràng.
- Tài khoản/dữ liệu synthetic được tách biệt.
- Không gửi email, SMS, thanh toán hoặc đơn hàng thật ngoài kế hoạch được duyệt.
- Rate limit và giới hạn tác động.
- Có người theo dõi, tiêu chí dừng và cách rollback.
- Log không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- Dữ liệu test được nhận diện và cleanup.

Không chạy destructive test, load test lớn, fuzzing hoặc thao tác dữ liệu thật trong production nếu chưa có quy trình và phê duyệt phù hợp. Mục tiêu kiểm thử production phải được xác định rõ và tác động có thể kiểm soát.

## 13. Phân biệt lỗi sản phẩm và lỗi môi trường

Khi test fail, môi trường là một giả thuyết cần kiểm tra, không phải lý do mặc định để bỏ qua failure.

| Tín hiệu | Khả năng | Bằng chứng cần xem |
| --- | --- | --- |
| Cùng artifact pass ở local nhưng fail ở QA | Config, dependency, dữ liệu, runtime hoặc defect chỉ lộ khi tích hợp | Build ID, config diff, log, version và test data |
| Chỉ một instance fail | Environment drift hoặc lỗi phụ thuộc instance | Instance ID, image digest, config và trace |
| API timeout khi sandbox ngừng hoạt động | Dependency/environment hoặc xử lý timeout của sản phẩm | Health sandbox, request timing, retry và trạng thái cuối |
| Migration thiếu ở một môi trường | Triển khai/schema drift | Migration history, schema version và deployment log |
| Test fail sau khi dữ liệu dùng chung bị thay đổi | Thiếu isolation hoặc test data không ổn định | Fixture, audit dữ liệu, lịch chạy song song |
| Lỗi tái hiện trên nhiều môi trường với cùng điều kiện | Có thể là defect sản phẩm | Oracle, actual result, log và reproduction steps |

### 13.1. Quy trình điều tra

1. Ghi build/artifact, environment ID và thời điểm.
2. Xác nhận test data, role, feature flag và dependency.
3. So sánh cấu hình liên quan bằng công cụ an toàn.
4. Xem log/trace và xác định instance hoặc service gây lỗi.
5. Tái hiện trong môi trường kiểm soát có cùng điều kiện quan trọng.
6. Phân loại product defect, config defect, data issue, dependency issue hoặc test issue.
7. Ghi rõ phần chưa xác minh và người phụ trách.

Không sửa trực tiếp production để thử giả thuyết. Mọi thay đổi môi trường cần đi theo quy trình được phép và có audit.

## 14. Ví dụ tổng hợp: một build qua ba môi trường

Giả sử ứng dụng bán hàng có thay đổi trong luồng checkout.

### 14.1. Development

- Developer build một artifact có commit ID rõ.
- Dùng database cục bộ và synthetic data.
- Payment Gateway được thay bằng mock trong unit test.
- Chạy unit tests cho công thức tổng tiền và chuyển trạng thái.
- Kiểm tra nhanh API/service trước khi đẩy lên môi trường tích hợp.

**Bằng chứng:** logic cô lập và hành vi với dependency giả lập trong điều kiện local.

**Giới hạn:** chưa chứng minh contract gateway thật, network, cấu hình triển khai hoặc tải production.

### 14.2. Testing / QA

- Promote đúng artifact đã build.
- Dùng database test với migration tương ứng.
- Kết nối Payment Gateway sandbox.
- Chạy integration tests cho request/response, callback, timeout và idempotency.
- Chạy system tests cho luồng tạo đơn, lưu đơn, giữ hàng và hiển thị trạng thái.
- Dùng test data có định danh riêng và cleanup.

**Bằng chứng:** tích hợp và luồng ứng dụng trong cấu hình QA đã ghi.

**Giới hạn:** sandbox có thể không giống hoàn toàn provider production; quy mô dữ liệu và tải có thể nhỏ hơn.

### 14.3. Staging / pre-production

- Promote cùng artifact và cấu hình staging đã version.
- Dùng topology gần production, load balancer và các service cần thiết.
- Kiểm tra migration, feature flags, callback URL và quyền.
- Chạy smoke, UAT và release rehearsal theo scope.
- Kiểm tra backup/rollback hoặc forward recovery theo quy trình.

**Bằng chứng:** khả năng triển khai và các luồng quan trọng trong môi trường gần production.

**Giới hạn:** dữ liệu, tải, dependency và quyền vẫn có thể khác production.

### 14.4. Production

- Triển khai theo canary/rollout đã phê duyệt.
- Xác nhận artifact, health và các chỉ số vận hành.
- Theo dõi error rate, latency, checkout success và các chỉ số nghiệp vụ.
- Dùng synthetic checks an toàn nếu được phép.
- Dừng rollout hoặc rollback theo ngưỡng đã định.

**Bằng chứng:** hành vi vận hành thực tế trong phạm vi quan sát được.

Production monitoring không thay thế toàn bộ test trước release. Nó bổ sung tín hiệu từ điều kiện thật và giúp phát hiện khác biệt chưa tái tạo được ở testing.

## 15. Checklist chuẩn bị môi trường kiểm thử

### Artifact và phiên bản

- [ ] Có build ID, commit hoặc image digest.
- [ ] Runtime, dependency và schema version được ghi nhận.
- [ ] Artifact được promote đúng phiên bản, không build lại ngoài quy trình.
- [ ] Có liên kết tới kết quả build và test trước đó.

### Cấu hình và dependency

- [ ] Endpoint, feature flag, timeout và locale đúng môi trường.
- [ ] Secret được cấp riêng, không nằm trong source/log.
- [ ] Dependency thật/sandbox/mock được ghi rõ.
- [ ] Certificate, DNS, network và quyền truy cập sẵn sàng.
- [ ] Khác biệt cấu hình quan trọng đã được review.

### Dữ liệu và cô lập

- [ ] Test data có nguồn hợp lệ, an toàn và đại diện.
- [ ] Dữ liệu nhạy cảm được xử lý theo chính sách.
- [ ] Mỗi suite/test run có namespace hoặc dữ liệu riêng khi cần.
- [ ] Setup, reset và cleanup có thể tái hiện.
- [ ] Test song song không ghi đè hoặc làm nhiễm dữ liệu nhau.

### Vận hành và quan sát

- [ ] Health/readiness đạt theo contract.
- [ ] Log, metric, trace và correlation ID có thể truy cập.
- [ ] Quyền tester và automation theo least privilege.
- [ ] Có owner môi trường và kênh xử lý sự cố.
- [ ] Có tiêu chí dừng và cách khôi phục khi test gây tác động ngoài dự kiến.

## 16. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng một cấu hình giống nhau cho mọi môi trường mà không xét dependency | Gọi nhầm endpoint hoặc dùng sai quyền | Quản lý config theo môi trường, validate và review khác biệt |
| Rebuild artifact ở mỗi môi trường | Nội dung binary có thể khác nhau | Build một lần, promote artifact bất biến |
| Dùng dữ liệu production trực tiếp trong QA | Rủi ro riêng tư và tác động dữ liệu | Synthetic data hoặc dữ liệu được xử lý/phê duyệt |
| Nhiều nhóm dùng chung dữ liệu không cô lập | Test phụ thuộc nhau, flaky | Namespace, fixture riêng hoặc môi trường tạm |
| Chỉ test trên local | Bỏ sót lỗi deploy, network, runtime và topology | Bổ sung integration/QA/staging theo rủi ro |
| Xem staging giống hệt production | Đánh giá quá mức bằng chứng | Ghi parity và giới hạn thực tế |
| Sửa môi trường thủ công không ghi nhận | Environment drift | Infrastructure/configuration as code và audit |
| Dùng secret production trong dev/test | Tăng nguy cơ lộ và lạm dụng | Credential riêng, least privilege, rotation |
| Test production bằng giao dịch thật tùy ý | Ảnh hưởng người dùng và dữ liệu | Synthetic monitoring/canary có kiểm soát |
| Gọi mọi failure là lỗi môi trường | Bỏ qua defect sản phẩm | Triage dựa trên evidence và reproduction |
| Không ghi build/environment trong test report | Không thể tái hiện hoặc so sánh | Gắn metadata cho mọi test run |

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân biệt ba môi trường

Một developer chạy ứng dụng với database container, mock email và log DEBUG. QA chạy build được deploy, database test và email sandbox. Production dùng database managed, email provider thật và log theo chính sách vận hành.

**Câu hỏi:** Nêu mục tiêu và giới hạn bằng chứng của từng môi trường.

**Đáp án gợi ý:**

- Development: kiểm tra nhanh logic và debug; mock email không chứng minh provider thật.
- Testing/QA: kiểm tra tích hợp và luồng với build triển khai; sandbox không hoàn toàn đại diện provider production.
- Production: phục vụ người dùng và theo dõi hành vi thật; kiểm tra cần được giới hạn, phê duyệt và tránh tác động dữ liệu.

### Bài tập 2 — Điều tra lỗi chỉ xuất hiện ở QA

Một test pass ở local nhưng fail ở QA với lỗi timezone.

**Câu hỏi:** Những yếu tố nào cần so sánh?

**Đáp án gợi ý:** Timezone của OS/container, cấu hình ứng dụng, dữ liệu timestamp, định dạng API, database session timezone, clock và locale. Ghi lại build/config rồi tái hiện với clock cố định để xác định nguyên nhân.

### Bài tập 3 — Dữ liệu test

Nhóm muốn copy toàn bộ database production sang QA để có dữ liệu thực tế.

**Câu hỏi:** Những rủi ro nào cần xem xét và lựa chọn nào phù hợp hơn?

**Đáp án gợi ý:** Dữ liệu cá nhân/tài chính, quyền truy cập, retention, tái nhận diện, secret và tác động ngoài ý muốn. Ưu tiên synthetic data hoặc snapshot đã được xử lý, phê duyệt và giới hạn quyền; ghi quy trình xóa.

### Bài tập 4 — Cô lập test

Hai test song song cùng sửa một tài khoản dùng chung. Một test đổi role trong khi test kia kiểm tra quyền.

**Câu hỏi:** Vì sao kết quả không ổn định? Đề xuất cách cô lập.

**Đáp án gợi ý:** Shared fixture tạo race và phụ thuộc thứ tự. Tạo tài khoản riêng cho từng test, namespace riêng hoặc reset dữ liệu có kiểm soát; nếu mục tiêu là kiểm tra cạnh tranh quyền thật, thiết kế concurrency test riêng với oracle rõ.

### Bài tập 5 — Environment parity

QA chạy một instance, production chạy nhiều instance sau load balancer. Session chỉ lưu trong memory của instance.

**Câu hỏi:** Rủi ro gì có thể bị bỏ sót? Nên bổ sung kiểm tra nào?

**Đáp án gợi ý:** Request tiếp theo có thể tới instance khác và mất session. Tạo staging/integration topology nhiều instance hoặc test tương đương; gửi request qua load balancer và xác minh session theo chính sách.

### Bài tập 6 — Promote artifact

Pipeline build lại image riêng cho QA, staging và production từ cùng commit.

**Câu hỏi:** Rủi ro nào xuất hiện và nên thay đổi gì?

**Đáp án gợi ý:** Build có thể khác do dependency, thời gian, base image hoặc quy trình. Build một artifact bất biến, ghi digest và promote qua môi trường; chỉ cấu hình/secret được cung cấp riêng.

### Bài tập 7 — Production smoke

Nhóm muốn chạy test checkout trên production bằng tài khoản cá nhân và thẻ thật.

**Câu hỏi:** Vì sao cách này không phù hợp? Cần kiểm soát nào?

**Đáp án gợi ý:** Có thể tạo đơn, thu tiền, gửi email và ảnh hưởng dữ liệu/người dùng thật. Dùng synthetic account/payment method được cấp phép, giao dịch có giới hạn và cleanup/void theo quy trình; cần phê duyệt, người giám sát, stop criteria và audit. Nếu không có cơ chế an toàn, chỉ chạy read-only/health checks.

### Bài tập 8 — Phân loại failure

Test fail vì QA không kết nối được database, nhưng local pass.

**Câu hỏi:** Có thể kết luận ứng dụng đúng và QA sai không?

**Đáp án gợi ý:** Chưa. Kiểm tra network, credential, DNS, database health, schema và cấu hình. Nếu môi trường không sẵn sàng, đánh dấu blocked/environment issue. Nếu kết nối thành công nhưng query hoặc transaction sai, có thể là defect sản phẩm hoặc cấu hình cần điều tra.

## 18. Checklist trước khi dùng kết quả kiểm thử để ra quyết định

- [ ] Đã ghi rõ môi trường và mục tiêu của môi trường đó.
- [ ] Build/artifact và phiên bản dependency được định danh.
- [ ] Config, feature flags và endpoint quan trọng được xác minh.
- [ ] Dữ liệu có nguồn hợp lệ, an toàn và đủ đại diện cho rủi ro.
- [ ] Dependency thật, sandbox, mock và simulator được phân biệt.
- [ ] Isolation đủ để test không ảnh hưởng lẫn nhau.
- [ ] Mức parity và khác biệt với production được ghi rõ.
- [ ] Log, metric, trace và evidence đủ để điều tra.
- [ ] Quyền truy cập phù hợp với vai trò và thời hạn.
- [ ] Kết quả fail được phân loại theo evidence, không đổ mặc định cho môi trường.
- [ ] Các giới hạn của môi trường được nêu trong test report.
- [ ] Nếu kiểm tra production, đã có phê duyệt, giới hạn tác động và phương án dừng/khôi phục.

---

## Ghi nhớ

Development hỗ trợ xây dựng và debug nhanh; testing cung cấp môi trường có kiểm soát để xác minh chức năng, tích hợp, rủi ro và tiêu chí chấp nhận; production phục vụ người dùng và dữ liệu thật nên mọi kiểm tra phải được kiểm soát. Môi trường được tạo thành từ artifact, runtime, cấu hình, hạ tầng, dữ liệu, dependency, quyền và khả năng quan sát. Khác biệt ở bất kỳ thành phần nào cũng có thể làm thay đổi hành vi. Hãy quản lý cấu hình và secret riêng, dùng dữ liệu an toàn, cô lập test run, duy trì parity theo rủi ro và promote cùng artifact qua các môi trường. Khi test fail, điều tra cả sản phẩm lẫn cấu hình/dữ liệu/dependency; khi báo cáo pass, nêu rõ môi trường và giới hạn bằng chứng. **Kết quả kiểm thử chỉ đáng tin trong bối cảnh mà nó đã được tạo ra và xác minh.**
