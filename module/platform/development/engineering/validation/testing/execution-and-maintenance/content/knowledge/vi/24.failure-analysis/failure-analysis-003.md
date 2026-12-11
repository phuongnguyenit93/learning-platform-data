# Tái hiện test thất bại bằng lệnh, dữ liệu và cấu hình đã lưu

Một test chỉ thật sự hữu ích khi nhóm có thể hiểu vì sao nó fail và tái hiện được điều kiện gây lỗi. Chạy lại test bằng nút Retry đôi khi làm lỗi biến mất, nhưng không chứng minh nguyên nhân đã hết. Lần chạy sau có thể dùng commit khác, dữ liệu đã bị thay đổi, seed mới, thứ tự test khác, cấu hình khác hoặc dependency đã phục hồi.

Để tái hiện một failure, cần bảo toàn ba nhóm đầu vào: **lệnh thực thi**, **trạng thái dữ liệu** và **cấu hình môi trường**. Đồng thời phải ghi nhận source revision, phiên bản công cụ, dependency, test selection, seed, thứ tự chạy và bằng chứng của lần fail đầu tiên. Khi các đầu vào này được lưu cùng một Test Run ID, nhóm có thể dựng lại cùng điều kiện và phân biệt regression thật với lỗi do môi trường hoặc tính không xác định.

## 1. Tái hiện failure có nghĩa là gì?

Tái hiện failure là chạy lại cùng test trong điều kiện đủ tương đương để quan sát cùng hành vi lỗi. Mục tiêu không nhất thiết là tạo ra cùng timestamp, process ID hoặc thứ tự log tuyệt đối; mục tiêu là giữ lại những yếu tố có ảnh hưởng đến kết quả.

Một lần tái hiện đáng tin cậy cần trả lời được:
- Source code nào đã chạy?
- Lệnh nào đã khởi chạy test và test selector nào được áp dụng?
- Test nhận dữ liệu ban đầu nào?
- Cấu hình và feature flag nào có hiệu lực?
- Runtime, build tool, dependency và service version nào được dùng?
- Test chạy với seed, thứ tự và concurrency nào?
- Failure xuất hiện ở assertion, timeout, setup, teardown hay hạ tầng?
- Có bằng chứng nào cho thấy lần chạy mới tương đương lần fail ban đầu?

Không phải mọi failure đều tái hiện được ngay. Một lỗi phụ thuộc race condition có thể chỉ xuất hiện khi chạy song song; lỗi thời gian có thể phụ thuộc clock hoặc network; lỗi dữ liệu có thể cần snapshot trạng thái trước khi test thay đổi. Vì vậy, cần phân biệt **tái hiện cùng điều kiện**, **tạo lại cùng triệu chứng** và **tìm ra nguyên nhân gốc**. Đây là ba mức bằng chứng khác nhau.

## 2. Phân biệt regression, flaky test và lỗi môi trường

| Loại failure | Dấu hiệu thường gặp | Cách xác minh |
|---|---|---|
| Regression | Bắt đầu xuất hiện sau một thay đổi source/config/dependency; lặp lại ổn định với cùng đầu vào | So sánh revision tốt và revision lỗi; chạy cùng test và dữ liệu |
| Flaky test | Cùng revision và cấu hình nhưng kết quả thay đổi giữa các lần chạy | Lưu mọi attempt, seed, thứ tự, worker và timing |
| Environment failure | Phụ thuộc runner, network, quota, service hoặc tài nguyên | So sánh môi trường, service health và resource metrics |
| Data-dependent failure | Chỉ xuất hiện với một trạng thái database, fixture hoặc payload cụ thể | Khôi phục snapshot/seed và kiểm tra dữ liệu trước test |
| Order-dependent failure | Chỉ xuất hiện sau một test khác hoặc trong một thứ tự nhất định | Lưu thứ tự chạy và chạy lại chuỗi test liên quan |
| Concurrency failure | Chỉ xuất hiện khi chạy nhiều worker/thread | Giữ concurrency, shard và resource sharing như lần fail |
| Time-dependent failure | Liên quan ngày giờ, timezone, clock hoặc deadline | Cố định clock và ghi timezone/locale |
| External dependency failure | API, broker, database hoặc sandbox trả lỗi khác thường | Lưu endpoint/version/correlation ID và trạng thái dependency |

Một test pass ở lần chạy thứ hai không tự động chứng minh failure đầu là false positive. Lần chạy thứ hai có thể đã dùng trạng thái dữ liệu khác hoặc không tái tạo được race condition. Giữ nguyên report và artifact của từng attempt để có thể so sánh.

## 3. Bảo toàn bằng chứng ngay khi failure xảy ra

Trước khi bấm rerun, lưu lại bằng chứng của lần fail:
- Console output đầy đủ, exit code và thời điểm chạy.
- Test report gốc, bao gồm tên test, exception, assertion và stack trace.
- Log của ứng dụng, test server, database, broker và dependency liên quan.
- Screenshot, video, browser trace, network trace hoặc request/response đã làm sạch nếu có.
- Test Run ID, Test Execution ID, Attempt ID, worker và shard.
- Commit SHA, branch, trạng thái working tree và patch chưa commit.
- Lệnh thực thi, working directory và các tham số truyền vào.
- Seed, thứ tự test, số worker, thread count và retry policy.
- Snapshot hoặc script tạo dữ liệu trước test.
- Cấu hình đã resolve, phiên bản runtime và dependency.

Không để lần chạy sau ghi đè report hoặc log của lần đầu. Mỗi attempt cần thư mục riêng, ví dụ theo Test Run ID và Attempt ID. Nếu pipeline chỉ giữ artifact cuối cùng, hãy sửa quy trình lưu artifact trước khi điều tra sâu vì evidence ban đầu có thể đã mất.

### 3.1. Ghi lại source revision

Các lệnh Git sau giúp xác định source đã chạy:
 
```bash
git rev-parse HEAD
git branch --show-current
git status --short
git diff --cached --binary
git diff --binary
```

HEAD không đủ nếu working tree có thay đổi chưa commit. Lưu cả patch đã stage và chưa stage; nếu có file untracked ảnh hưởng đến test, lưu chúng cùng metadata phù hợp. Đặt patch trong kho evidence có quyền truy cập phù hợp. Không đưa secret, file cấu hình cá nhân hoặc dữ liệu nhạy cảm vào patch artifact.

Nếu test chạy từ merge commit, pull request merge ref hoặc generated source, ghi đúng revision mà CI checkout. Không dùng tên branch làm định danh duy nhất vì branch có thể di chuyển sau đó.

### 3.2. Ghi phiên bản công cụ

Ví dụ:
 
```bash
java -version
./mvnw -version
./gradlew --version
```

Trên Windows, dùng mvnw.cmd và gradlew.bat tương ứng. Ghi cả OS/architecture, JDK vendor/version, build tool wrapper version và container image digest nếu có. Wrapper giúp cố định phiên bản build tool; JDK vẫn cần được ghi riêng.

## 4. Lưu chính xác lệnh thực thi

Lệnh là một phần của test input. Hai lệnh cùng chọn một test class nhưng dùng profile, system property hoặc environment khác nhau có thể cho kết quả khác.

Lưu:
- Executable được gọi: Maven wrapper, Gradle wrapper, JUnit Console Launcher hoặc script nội bộ.
- Working directory.
- Test selector: class, method, tag, package hoặc module.
- Profile và build task.
- System properties, environment variables và JVM arguments.
- Test framework options, retry count, timeout và parallelism.
- Exit code và thời gian bắt đầu/kết thúc.

### 4.1. Ví dụ với Maven

Chạy một test class:
 
```bash
./mvnw -pl service-module \
  -Dtest=OrderServiceTest \
  -DfailIfNoTests=false \
  test
```

Chạy một method theo provider hỗ trợ:
 
```bash
./mvnw -pl service-module \
  -Dtest=OrderServiceTest#createsOrder \
  test
```

Cú pháp chọn method phụ thuộc Surefire/Failsafe version và test provider. Hãy lưu lệnh thực tế từ CI và kiểm tra report cho biết đúng test nào đã được chạy. Không tự đổi test selector khi cố tái hiện.

### 4.2. Ví dụ với Gradle

Chạy một task test và chọn class:
 
```bash
./gradlew :service-module:test \
  --tests "com.example.order.OrderServiceTest" \
  --info
```

Chọn một method:
 
```bash
./gradlew :service-module:test \
  --tests "com.example.order.OrderServiceTest.createsOrder"
```

Gradle có thể chạy nhiều test worker hoặc dùng daemon. Ghi lại task path, test filter, worker count, JVM arguments và plugin retry. Nếu CI gọi một task aggregate, lưu cả task graph hoặc command line đầy đủ thay vì chỉ lưu tên module.

### 4.3. Không rút gọn lệnh khi lưu evidence

Các cách viết sau có thể làm mất thông tin:
- Chỉ lưu tên test class mà bỏ module và profile.
- Chỉ lưu câu lệnh build nhưng bỏ system properties.
- Chỉ lưu script wrapper mà không lưu tham số đầu vào.
- Ghi một lệnh đã chỉnh sửa sau khi failure xảy ra và coi đó là lệnh ban đầu.
- Dùng alias hoặc script nội bộ nhưng không lưu phiên bản script.

Lưu command line gốc và command line dùng để tái hiện thành hai trường riêng. Nếu có thay đổi để cô lập failure, ghi rõ từng thay đổi và lý do.

## 5. Lưu dữ liệu test ở trạng thái có thể khôi phục

Một test có thể phụ thuộc vào dữ liệu tồn tại trước khi bắt đầu. Chỉ lưu payload đầu vào là chưa đủ nếu kết quả còn phụ thuộc vào quan hệ giữa nhiều bảng, sequence, trạng thái transaction hoặc dữ liệu do service khác quản lý.

Thông tin dữ liệu nên có:
- Fixture/test data version hoặc seed script revision.
- Database engine/version và schema migration level.
- Snapshot ID hoặc cách tạo lại database state.
- Các record/ID liên quan và quan hệ giữa chúng.
- Trạng thái trước test và dữ liệu mà test dự kiến thay đổi.
- Clock/timezone nếu dữ liệu có ngày giờ.
- Tenant, account hoặc namespace test đã làm sạch.
- Dependency data như message, cache, object storage hoặc search index.

### 5.1. Ưu tiên fixture có thể tạo lại

Ví dụ seed script:
 
```sql
INSERT INTO customers (id, email, status)
VALUES ('CUS-TEST-1042', 'customer-1042@example.test', 'ACTIVE');

INSERT INTO products (id, sku, available_quantity)
VALUES ('SKU-TEST-008', 'TEST-008', 20);
```

Ví dụ trên chỉ minh họa dữ liệu test tổng hợp. Trong hệ thống thực, cần bảo đảm khóa định danh không xung đột giữa worker và run. Có thể tạo namespace từ Test Run ID, Test Execution ID và Attempt ID, sau đó gắn namespace đó vào record để truy vết và cleanup.

Fixture cần có:
1. Setup rõ ràng và có thể chạy lặp theo quy tắc đã định.
2. Giá trị đầu vào xác định.
3. Kiểm tra trạng thái sau setup.
4. Teardown có ownership, chỉ xóa dữ liệu của test.
5. Log phiên bản fixture và namespace đã sử dụng.

### 5.2. Snapshot và seed script phục vụ hai mục đích khác nhau

| Cách lưu | Phù hợp khi | Giới hạn |
|---|---|---|
| Seed script | Dữ liệu nhỏ, cấu trúc rõ, cần tạo mới nhanh | Phải lưu đủ quan hệ và thứ tự khởi tạo |
| Database snapshot | Trạng thái lớn, phức tạp hoặc khó tạo bằng script | Phụ thuộc engine/version và dung lượng lưu |
| Sanitized export | Cần tái hiện dữ liệu gần thực tế | Phải loại bỏ dữ liệu cá nhân và secret |
| API fixture setup | Dữ liệu được tạo qua luồng nghiệp vụ | Phụ thuộc service và có thể chậm |
| Recorded interaction/stub | Failure liên quan hợp đồng dependency | Không chứng minh hành vi của dependency thật |

Snapshot nên được tạo tại mốc trước test hoặc trước bước gây lỗi. Snapshot sau khi test đã thay đổi dữ liệu có thể không tái hiện trạng thái ban đầu.

### 5.3. Bảo toàn trạng thái sau failure

Nếu test làm thay đổi dữ liệu rồi fail, teardown có thể đã xóa bằng chứng. Trong lúc điều tra:
- Ghi rõ teardown có chạy hay không.
- Lưu query result hoặc snapshot trước khi cleanup nếu cần.
- Tạm giữ fixture trong namespace cô lập theo chính sách.
- Không tắt cleanup toàn cục khiến dữ liệu của worker khác bị rò rỉ.
- Sau khi lưu bằng chứng, khôi phục môi trường để lần tái hiện tiếp theo bắt đầu từ cùng trạng thái.

Không dùng database production hoặc dữ liệu cá nhân thật để tái hiện. Dùng dữ liệu tổng hợp hoặc bản đã được xử lý theo chính sách bảo vệ dữ liệu.

## 6. Lưu cấu hình đã có hiệu lực

Cấu hình được lấy từ nhiều nguồn: file mặc định, profile, environment variable, system property, secret store, feature flag và tham số command line. Chỉ lưu file cấu hình trong repository có thể không phản ánh giá trị cuối cùng mà test thực sự sử dụng.

Một bản ghi cấu hình tái hiện cần có:
- Profile/environment đang active.
- Giá trị đã resolve của các cấu hình ảnh hưởng đến test.
- Feature flag và phiên bản cấu hình.
- JVM arguments, heap size và system properties.
- Timeout, retry, concurrency và test ordering.
- Locale, timezone, encoding và clock.
- Endpoint/service discovery target.
- Browser, driver và runtime version nếu là UI test.

Không lưu secret plaintext. Thay vào đó, ghi tên secret reference, version hoặc secret identifier có thể truy vết trong hệ thống được cấp quyền. Để tái hiện, lấy secret qua cơ chế bảo mật được phê duyệt.

### 6.1. Kiểm tra environment variables

Trên PowerShell:
 
```powershell
Get-ChildItem Env: |
  Sort-Object Name |
  Select-Object Name
```

Chỉ liệt kê tên biến khi chưa có cơ chế lọc secret. Không dump toàn bộ giá trị environment vào log CI vì có thể lộ token hoặc credential. Với từng biến cần thiết, lưu giá trị không nhạy cảm hoặc reference/version đã được quản lý.

### 6.2. Cấu hình theo thứ tự ưu tiên

Nếu một giá trị có thể đến từ nhiều nguồn, ghi lại nguồn cuối cùng đã thắng. Ví dụ:
- application-test.yml cung cấp timeout mặc định.
- Profile ci ghi đè endpoint.
- Environment variable ghi đè connection pool size.
- Command line đặt seed.
- Secret store cấp credential runtime.

Nếu không biết nguồn nào có hiệu lực, hai lần chạy có thể trông giống nhau trong file nhưng thực tế dùng cấu hình khác. Nên log resolved configuration đã loại bỏ secret ở thời điểm test bắt đầu.

## 7. Lưu seed, thứ tự test và concurrency

Các lỗi phụ thuộc ngẫu nhiên hoặc thứ tự chạy thường biến mất khi chỉ chạy lại test method riêng lẻ.

Ghi:
- Run seed và per-test seed nếu có.
- Randomized test order seed.
- Danh sách test theo thứ tự thực tế.
- Shard assignment và worker ID.
- Số test worker, thread pool size và concurrency limit.
- Retry/rerun count của test runner.
- Attempt number và lý do rerun.

Nếu lỗi chỉ xuất hiện khi chạy cả suite, lưu command chạy suite và thứ tự test. Chạy riêng một method có thể bỏ qua trạng thái do test trước tạo ra.

### 7.1. Phân biệt seed của dữ liệu và seed của thứ tự

Seed sinh dữ liệu ngẫu nhiên và seed xáo trộn test order là hai yếu tố khác nhau. Một lần chạy có thể dùng dữ liệu giống nhau nhưng thứ tự test khác; hoặc thứ tự giống nhau nhưng payload khác.
 
```text
run_seed = 20261211
data_seed = 1042
order_seed = 8831
worker_count = 4
runner_attempt = 1
```

Các giá trị trên chỉ là ví dụ minh họa. Khi tái hiện, giữ nguyên seed tương ứng với failure. Nếu test có seed riêng theo test ID, lưu cả công thức sinh seed và test ID đầu vào.

### 7.2. Tái hiện lỗi phụ thuộc thứ tự

Quy trình:
1. Chạy lại toàn suite với cùng revision, dữ liệu, seed và worker count.
2. Nếu failure xuất hiện, lưu danh sách test đã chạy trước test lỗi.
3. Chạy chuỗi test liên quan trong cùng thứ tự.
4. Bỏ dần test trước đó theo phương pháp delta debugging để tìm test tạo trạng thái gây lỗi.
5. Xác minh test lỗi vẫn tái hiện khi chạy cùng fixture và trạng thái đầu vào.
6. Tạo regression test độc lập hoặc ghi rõ dependency order nếu hành vi đó là yêu cầu nghiệp vụ.

Không thay đổi nhiều biến cùng lúc. Nếu vừa giảm worker, đổi seed và reset database, kết quả không cho biết yếu tố nào làm failure biến mất.

## 8. Lưu thông tin dependency và môi trường

Test có thể phụ thuộc vào:
- Database engine, version, extension và schema.
- Message broker, topic/queue và delivery semantics.
- API/service version, endpoint và feature flag.
- Container image digest và architecture.
- Browser, browser driver và OS.
- DNS, proxy, certificate và network policy.
- Cache state, object storage và search index.
- Locale, timezone, system clock và encoding.

Ưu tiên dùng version hoặc immutable image digest thay vì tag có thể thay đổi. Nếu dùng service dùng chung, lưu deployment/build ID và thời điểm truy cập. Nếu dependency là external sandbox, lưu correlation ID và trạng thái health tại thời điểm failure.

### 8.1. Chọn giữa dependency thật và stub

Dùng dependency thật khi failure nằm trong giao thức tích hợp, transaction, network hoặc behavior của service. Dùng stub/recorded interaction khi cần cô lập logic client hoặc tạo response lỗi lặp lại chính xác.

Stub có thể giúp tái hiện một response cụ thể nhưng không chứng minh dependency thật đã hoạt động như vậy. Ghi rõ test dùng real service, sandbox, mock hay replay fixture để người đọc hiểu phạm vi kết luận.

### 8.2. Clock và timezone

Failure có thể phụ thuộc:
- Thời điểm gần nửa đêm hoặc chuyển ngày.
- Daylight saving time ở timezone có áp dụng.
- Clock skew giữa runner và service.
- Token/record hết hạn.
- Scheduled job hoặc timeout dựa trên thời gian thực.

Lưu timezone, locale, clock source và thời điểm bắt đầu. Với test có thể kiểm soát clock, dùng fixed clock cho logic thời gian; với integration test cần clock thật, ghi timestamp và độ lệch giữa các service.

## 9. Quy trình tái hiện failure có kiểm soát

Thực hiện theo thứ tự để mỗi bước có thể so sánh:
 
1. **Đóng băng bằng chứng.** Lưu report, log, artifact và metadata của attempt fail đầu tiên.
2. **Khôi phục source.** Checkout đúng commit và áp dụng patch chưa commit nếu có.
3. **Chuẩn bị toolchain.** Dùng đúng JDK, build wrapper, plugin và container image.
4. **Khôi phục dữ liệu.** Restore snapshot hoặc chạy đúng fixture revision.
5. **Khôi phục cấu hình.** Dùng đúng profile, resolved config, feature flag và secret reference.
6. **Khôi phục dependency.** Đưa service, broker, database và sandbox về version/trạng thái tương đương.
7. **Khôi phục execution.** Dùng đúng command, selector, working directory, seed, order và concurrency.
8. **Chạy một lần có ghi nhận.** Tạo Test Run ID mới nhưng liên kết với failure gốc.
9. **So sánh kết quả.** Đối chiếu assertion, exception, stack, dữ liệu và timeline.
10. **Thay đổi từng biến.** Nếu chưa tái hiện, chỉ thay một yếu tố mỗi lần và ghi lại kết quả.
11. **Thu hẹp điều kiện.** Giảm test sequence hoặc data set mà vẫn giữ failure.
12. **Xác minh sau sửa.** Chạy lại cùng bộ đầu vào đã lưu và regression suite liên quan.

Một lần chạy tái hiện nên tạo evidence bundle mới, không sửa bundle gốc. Gắn quan hệ parent failure ID để biết lần chạy mới nhằm tái hiện lần nào.

## 10. Ví dụ: tái hiện failure của test tạo đơn hàng

Giả sử CI báo OrderServiceTest.createsOrder thất bại do số lượng tồn kho không đúng. Một lần chạy cục bộ pass không đủ để đóng issue.

### 10.1. Gói đầu vào cần lưu

| Nhóm | Giá trị cần ghi |
|---|---|
| Source | Commit SHA, branch, dirty patch |
| Test | Module, class/method, framework/provider |
| Command | Maven/Gradle command đầy đủ |
| Data | Customer, product, stock snapshot, fixture revision |
| Config | Profile, currency, timezone, feature flag |
| Runtime | JDK, OS, container image |
| Dependency | Database version, schema migration, service build |
| Randomness | Data seed, order seed |
| Parallelism | Worker count, shard và thread count |
| Evidence | Report, SQL query result, application log, correlation ID |

### 10.2. Khôi phục và chạy lại

Ví dụ lệnh:
 
```bash
./mvnw -pl order-service \
  -Dtest=OrderServiceTest#createsOrder \
  -Dspring.profiles.active=ci \
  -Dtest.seed=1042 \
  test
```

Đây chỉ là ví dụ. Tên property phải khớp với test harness thực tế. Nếu test ban đầu chạy trong suite với bốn worker, chạy riêng một method chỉ là bước cô lập tiếp theo; trước đó cần thử lại đúng suite/concurrency để xác minh failure ban đầu.

### 10.3. So sánh kết quả

Kiểm tra:
- Số lượng tồn kho trước và sau test.
- Order ID và trạng thái order.
- Số lần service nhận request.
- Transaction commit/rollback.
- Test có dùng cùng customer/product namespace không.
- Có test khác cập nhật stock đồng thời không.
- Assertion fail có giống attempt đầu không.

Nếu lần tái hiện fail cùng assertion và trạng thái dữ liệu tương đương, failure đã được tái hiện ở mức hành vi. Nếu chỉ xuất hiện stack trace giống nhưng dữ liệu đầu vào khác, chưa đủ để kết luận cùng nguyên nhân.

## 11. Khi failure không tái hiện được

Không tái hiện được không có nghĩa lỗi không tồn tại. Có thể đã thiếu một điều kiện quan trọng hoặc môi trường gốc đã thay đổi.

Dùng bảng kiểm tra:
 
| Khả năng | Cách kiểm tra |
|---|---|
| Source revision sai | Đối chiếu commit SHA và dirty patch |
| Lệnh khác | So sánh command line, task selector, profile và working directory |
| Dữ liệu đã đổi | Khôi phục snapshot trước test và fixture revision |
| Secret/config khác | So sánh secret reference version và resolved config |
| Dependency đã được deploy | Đối chiếu service build, endpoint và schema |
| Thứ tự test khác | Lưu execution order và test trước failure |
| Concurrency khác | Giữ worker count, shard assignment và thread pool |
| Seed không được truyền | Kiểm tra runtime property và log seed thực tế |
| Clock/timezone khác | So sánh clock source, timezone và timestamp |
| Retry đã che failure | Kiểm tra attempt đầu và report của từng rerun |
| Hạ tầng thay đổi | Đối chiếu runner image, CPU/RAM, network và quota |

Nếu chưa tái hiện được, báo cáo rõ những điều kiện đã khôi phục, điều kiện còn thiếu và các lần thử đã thực hiện. Không tự gán nhãn false positive chỉ vì test pass trên máy cá nhân.

## 12. Thu hẹp failure bằng cách thay đổi một biến

Khi đã có một failure có thể tái hiện, thu hẹp phạm vi để tìm nguyên nhân:
- Giữ nguyên command, đổi riêng data snapshot.
- Giữ nguyên data, đổi riêng concurrency.
- Giữ nguyên concurrency, chạy serial để kiểm tra race condition.
- Giữ nguyên source, đổi riêng dependency version.
- Giữ nguyên mọi thứ, đổi seed để xem lỗi phụ thuộc dữ liệu ngẫu nhiên.
- Chạy test liên quan trước/sau để tìm order dependency.

Mỗi lần thử cần ghi:
- Biến được thay đổi và giá trị cũ/mới.
- Các biến được giữ nguyên.
- Test Run ID và Attempt ID.
- Kết quả, report và artifact.
- Nhận xét điều kiện nào làm failure xuất hiện hoặc biến mất.

Đây là cách tránh kết luận sai do nhiều thay đổi cùng lúc.

## 13. Đóng gói evidence để người khác có thể chạy lại

Một evidence bundle có thể tổ chức như sau:
 
```text
failure-<run-id>/
  manifest.yml
  source/
    revision.txt
    working-tree-status.txt
    patch.diff
  execution/
    command.txt
    tool-versions.txt
    runtime.txt
    test-order.txt
    seed.txt
  config/
    resolved-config-redacted.yml
    feature-flags.yml
    secret-references.txt
  data/
    fixture-version.txt
    snapshot-reference.txt
    setup-script.sql
    pre-test-state.txt
  dependencies/
    service-versions.yml
    container-digests.txt
  reports/
    test-report.xml
    console.log
    application.log
  artifacts/
    screenshots/
    traces/
    diagnostics/
  checksums.txt
```

Cấu trúc trên là ví dụ. Không cần lưu mọi loại artifact cho mọi failure; chỉ giữ bằng chứng liên quan và đủ để dựng lại điều kiện. File manifest cần chỉ rõ artifact nào có, artifact nào không thu được và lý do.

### 13.1. Ví dụ manifest

```yaml
failure_id: CI-ORDER-1042
test_run_id: run-20261211-001
attempt_id: attempt-1
source:
  commit: 4f2a8d1
  dirty: false
execution:
  command_file: execution/command.txt
  test_selector: OrderServiceTest.createsOrder
  data_seed: 1042
  order_seed: 8831
  worker_count: 4
runtime:
  java: "21.0.x"
  build_tool: "Maven Wrapper"
data:
  fixture_revision: "order-fixtures-12"
  snapshot_reference: "snapshot-ref-1042"
result:
  status: FAILED
  failure_type: ASSERTION
```

Các giá trị trên chỉ minh họa schema. Manifest thực tế cần phản ánh giá trị được quan sát từ run, không điền phỏng đoán. Nếu một trường không có, ghi unknown hoặc omitted cùng lý do thay vì bịa giá trị.

### 13.2. Kiểm tra tính toàn vẹn của bundle

Tạo checksum cho file evidence để phát hiện thay đổi sau khi thu thập:
 
```bash
sha256sum reports/test-report.xml reports/console.log execution/command.txt
```

Trên Windows có thể dùng:
 
```powershell
Get-FileHash reports/test-report.xml -Algorithm SHA256
Get-FileHash reports/console.log -Algorithm SHA256
```

Lưu checksum trong manifest hoặc checksums file. Không sửa report gốc; nếu cần redaction, giữ bản gốc trong vùng hạn chế và tạo bản chia sẻ đã xử lý riêng.

## 14. Bảo mật dữ liệu khi lưu và chia sẻ

Evidence có thể chứa source nội bộ, đường dẫn, endpoint, dữ liệu khách hàng, token hoặc cấu hình nhạy cảm. Vì vậy:
- Không lưu secret plaintext trong command log, manifest hoặc resolved config.
- Không dùng dữ liệu production thật nếu có thể thay bằng dữ liệu tổng hợp.
- Snapshot database phải được xử lý dữ liệu cá nhân theo chính sách.
- Phân quyền artifact theo nhóm cần điều tra.
- Mã hóa khi truyền/lưu nếu nền tảng hỗ trợ.
- Đặt thời hạn retention và xóa theo quy trình.
- Không commit evidence bundle vào repository.
- Ghi rõ bản gốc và bản đã redaction.
- Không đính kèm dump, trace hoặc request body vào ticket công khai.

Khi cần tái hiện bằng secret, dùng secret reference/version và cấp quyền cho người thực hiện qua secret manager. Không sao chép secret vào manifest để thuận tiện.

## 15. Vai trò của timeout, retry và diagnostic trong tái hiện

Timeout và retry là một phần của execution config, có thể làm thay đổi failure:
- Timeout quá ngắn có thể tạo failure giả khi runner tải cao.
- Timeout quá dài có thể che việc test không tiến triển.
- Retry ở application layer có thể gửi lại request và thay đổi dữ liệu.
- Test runner rerun có thể dùng fixture đã thay đổi.
- Retry ở CI job có thể chạy lại cả setup và suite.
- Diagnostic như thread dump, heap dump hoặc JFR có thể làm process pause hoặc tăng I/O.

Ghi timeout, retry count, retry reason và từng attempt. Nếu cần thu thread dump/heap dump, lưu PID và timestamp, nhưng đừng coi dump là thay thế cho command/data/config cần để tái hiện test. Diagnostic bổ sung bằng chứng về trạng thái process; reproduction bundle cung cấp đầu vào để dựng lại failure.

## 16. Tiêu chí xác nhận đã tái hiện

Có thể đánh giá theo ba mức:
 
| Mức | Tiêu chí | Kết luận |
|---|---|---|
| Mức 1: cùng điều kiện | Revision, command, data, config, dependency và execution mode khớp | Môi trường tái hiện tương đương |
| Mức 2: cùng hành vi | Test fail với cùng assertion/exception hoặc cùng triệu chứng đã mô tả | Failure đã được tái hiện |
| Mức 3: cùng nguyên nhân | Bằng chứng chỉ ra cùng code path, state transition hoặc dependency condition | Root cause có cơ sở xác nhận |

Nếu chỉ đạt mức 1 nhưng test pass, failure chưa tái hiện. Nếu đạt mức 2 nhưng đầu vào khác, đã tái tạo triệu chứng nhưng chưa chứng minh cùng điều kiện. Nếu đạt mức 3, cần ghi bằng chứng và điều kiện phản chứng đã kiểm tra để người khác có thể review.

## 17. Quy trình báo cáo và bàn giao

Một báo cáo reproduction nên có:
 
| Trường | Nội dung |
|---|---|
| Failure ID | Liên kết issue hoặc CI run gốc |
| Original run | Test Run ID và Attempt ID đầu tiên |
| Source | Commit SHA và working tree state |
| Command | Lệnh đầy đủ, working directory và selector |
| Data | Snapshot/fixture revision, namespace và pre-test state |
| Config | Profile, resolved config đã redaction và feature flags |
| Runtime | OS, JDK, build tool và dependency versions |
| Execution | Seed, order, shard, worker count và retry policy |
| Reproduction result | Pass/fail, assertion/exception và attempt |
| Evidence | Report, log, trace, snapshot reference và checksums |
| Conclusion | Reproduced, symptom-only, not reproduced hoặc inconclusive |
| Follow-up | Nguyên nhân, owner, fix và regression coverage |

Ví dụ kết luận:
- **Reproduced:** cùng commit, command, fixture revision, config và concurrency; test fail cùng assertion.
- **Symptom reproduced:** test timeout tương tự nhưng endpoint và dữ liệu khác; cần xác minh root cause.
- **Not reproduced:** đã khôi phục các đầu vào đã biết nhưng test pass; còn thiếu service state từ run gốc.
- **Inconclusive:** report đầu tiên thiếu seed và snapshot, nên chưa thể dựng lại điều kiện đầy đủ.

## 18. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ bấm Retry | Mất điều kiện ban đầu | Lưu evidence của attempt đầu |
| Chỉ ghi commit SHA | Bỏ sót dirty patch hoặc generated source | Lưu working tree status và patch |
| Chỉ lưu test class | Chạy khác module/profile/selector | Lưu command line đầy đủ |
| Chỉ lưu payload | Thiếu database state và quan hệ dữ liệu | Lưu snapshot hoặc fixture revision |
| Lưu file config nhưng bỏ resolved config | Không biết giá trị cuối cùng | Ghi cấu hình đã resolve và nguồn override |
| Không ghi seed/order | Không tái hiện random/order dependency | Lưu data seed và order seed riêng |
| Chạy serial khi failure ban đầu chạy parallel | Che race condition | Tái hiện concurrency trước khi cô lập |
| Rerun trên dữ liệu đã bị test thay đổi | Kết quả khác hoặc tạo side effect trùng | Restore snapshot/namespace mới |
| Secret bị ghi vào artifact | Rò rỉ credential | Dùng secret reference và redaction |
| Chỉ lưu report cuối | Mất failure đầu tiên | Lưu artifact theo từng attempt |
| Thay nhiều biến cùng lúc | Không biết yếu tố quyết định | Thay từng biến và ghi lại |
| Kết luận false positive khi không tái hiện | Đóng issue thiếu căn cứ | Ghi điều kiện còn thiếu và mức bằng chứng |

## 19. Checklist tái hiện test failure

**Source và command**
- [ ] Có commit SHA, branch và trạng thái working tree.
- [ ] Có patch chưa commit nếu source ban đầu dirty.
- [ ] Có command line đầy đủ, working directory và test selector.
- [ ] Có phiên bản JDK, build wrapper, plugin và test provider.
- [ ] Có exit code, timestamp và report của attempt đầu.

**Data và config**
- [ ] Có fixture revision, seed script hoặc snapshot reference.
- [ ] Có trạng thái dữ liệu trước test và namespace riêng.
- [ ] Có database/schema/dependency version.
- [ ] Có profile, resolved config, feature flag và timeout.
- [ ] Secret được tham chiếu qua secret manager, không ghi plaintext.

**Execution và dependency**
- [ ] Có data seed và order seed nếu sử dụng random.
- [ ] Có thứ tự test, shard, worker count và concurrency.
- [ ] Có retry/rerun count và trạng thái từng attempt.
- [ ] Có service endpoint/version, container digest và dependency state.
- [ ] Có timezone, locale và clock context khi liên quan.

**Evidence và kết luận**
- [ ] Artifact của lần fail đầu tiên được giữ nguyên.
- [ ] Mỗi lần tái hiện có Test Run ID/Attempt ID riêng.
- [ ] Có manifest, checksum và liên kết với failure gốc.
- [ ] Có log/report/data state đủ để so sánh.
- [ ] Kết luận phân biệt reproduced, symptom-only, not reproduced và inconclusive.
- [ ] Sau khi sửa, chạy lại đúng reproduction bundle và regression suite.

Tái hiện test failure đòi hỏi bảo toàn chính xác lệnh, dữ liệu và cấu hình đã tạo ra lỗi. Source revision, dependency, seed, thứ tự và concurrency bổ sung ngữ cảnh để giải thích vì sao cùng một test có thể cho kết quả khác nhau. Khi lưu evidence theo từng attempt, dựng lại trạng thái đầu vào và chỉ thay đổi từng biến trong quá trình điều tra, nhóm có thể xác nhận failure bằng bằng chứng, tìm nguyên nhân và biến lần lỗi đó thành regression test có thể chạy lại.
