# Lưu lệnh tái hiện chính xác cho lần chạy thất bại

Khi một test thất bại trong CI hoặc trên máy của một thành viên, bước điều tra đầu tiên thường là chạy lại test. Tuy nhiên, lệnh chạy lại chỉ hữu ích khi nó tái tạo đúng điều kiện đã tạo ra lỗi ban đầu. Chạy cùng một class test nhưng khác module, JDK, profile, biến môi trường, feature flag, dữ liệu hoặc working directory có thể tạo ra kết quả khác và dẫn tới kết luận sai.

Với Maven và Gradle, lệnh chạy test chịu ảnh hưởng của nhiều yếu tố: wrapper và phiên bản build tool, goal hoặc task, module được chọn, bộ lọc test, profile, project property, JVM argument, biến môi trường và cách shell diễn giải dấu nháy. Vì vậy, nhóm cần lưu **toàn bộ lệnh thực thi cùng ngữ cảnh của lần chạy**, chứ không chỉ lưu tên test hoặc ảnh chụp dòng lệnh.

Một bản ghi tái hiện tốt cho phép người khác biết chạy ở thư mục nào, dùng build nào, bằng công cụ nào, với tham số gì, cần những điều kiện nào và kết quả ban đầu được lưu ở đâu. Bài học này hướng dẫn cách thu thập và lưu lệnh tái hiện chính xác cho lần chạy thất bại, chọn đúng test bằng Maven/Gradle, bảo toàn bằng chứng và phân biệt một lần tái hiện có giá trị với một lần chạy lại trong điều kiện khác.

Sau bài học, người học có thể:

- Giải thích vì sao tên test đơn lẻ không đủ để tái hiện một lần chạy.
- Thu thập command, working directory, wrapper, JDK, module và cấu hình liên quan.
- Chạy lại một test hoặc một nhóm test bằng Maven Surefire/Failsafe.
- Chạy lại một test hoặc một task cụ thể bằng Gradle.
- Ghi lại profile, property, JVM argument và biến môi trường theo cách an toàn.
- Bảo toàn log, report, build, commit và dữ liệu của lần thất bại đầu tiên.
- Xử lý khác biệt giữa PowerShell, Command Prompt, Bash và CI shell.
- Tạo run manifest để người khác tái hiện và truy vết kết quả.
- Phân biệt retry, rerun và clean build khi điều tra lỗi.

## 1. Vì sao phải lưu lệnh tái hiện chính xác?

### 1.1. Một test có nhiều điều kiện thực thi

Tên class hoặc method chỉ nhận diện một phần của lần chạy. Ví dụ, cùng test **OrderServiceTest.rejectsExpiredCoupon** có thể chạy khác nhau tùy:

- JDK và phiên bản JVM.
- Maven/Gradle wrapper và plugin.
- Module hoặc project được chọn trong multi-module build.
- Test engine và phiên bản thư viện test.
- Profile, property và JVM argument.
- Biến môi trường và secret reference.
- Feature flag và tập cấu hình hiệu lực.
- Dữ liệu ban đầu, fixture và thứ tự thực thi.
- Working directory và shell.
- Có dùng cache, task up-to-date hay build output cũ hay không.

Nếu một test fail trên JDK 21 với profile test-staging, chạy lại bằng JDK 17 và profile local không phải là tái hiện cùng điều kiện. Kết quả pass ở lần chạy sau chưa chứng minh lỗi ban đầu đã biến mất.

### 1.2. Phân biệt lệnh, cấu hình và bằng chứng

Một gói tái hiện cần ít nhất ba nhóm thông tin:

| Nhóm | Nội dung | Câu hỏi được trả lời |
|---|---|---|
| Lệnh thực thi | Executable, arguments, task/goal, test selector | Đã chạy chính xác lệnh nào? |
| Ngữ cảnh | Working directory, commit, JDK, wrapper, env, config, dữ liệu | Lệnh được chạy trong điều kiện nào? |
| Bằng chứng | Console log, test report, stack trace, artifact, run ID | Kết quả và lỗi ban đầu được lưu ở đâu? |

Lệnh không thay thế ngữ cảnh. Ví dụ, lệnh Gradle chạy test không cho biết JDK nào được dùng hoặc property nào được truyền. Ngữ cảnh cũng không thay thế bằng chứng: một manifest đầy đủ nhưng không có report hoặc log sẽ khó chỉ ra lỗi xảy ra ở đâu.

### 1.3. Mục tiêu của lần chạy tái hiện

Trước khi chạy lại, xác định mục tiêu:

- **Exact reproduction:** cố gắng tái tạo cùng điều kiện để xác nhận lỗi.
- **Isolation:** giảm phạm vi xuống một test hoặc một nhóm nhỏ để tìm yếu tố gây lỗi.
- **Diagnostic variation:** thay đổi có chủ đích một điều kiện như JDK, profile hoặc dữ liệu để kiểm tra giả thuyết.
- **Regression verification:** chạy lại sau khi đã sửa lỗi để xác nhận hành vi mới.

Ghi rõ mục tiêu của mỗi lần chạy. Một lần diagnostic variation không nên được ghi là exact reproduction vì điều kiện đã thay đổi.

## 2. Thu thập thông tin ngay khi test thất bại

Bằng chứng tốt nhất được thu thập tại thời điểm CI hoặc runner phát hiện lỗi. Không nên chờ tới khi môi trường đã thay đổi mới tìm lại thông tin.

### 2.1. Thông tin nhận diện lần chạy

Ghi lại:

- Run ID của CI hoặc mã lần chạy local.
- Thời điểm bắt đầu/kết thúc và timezone.
- Repository, branch, commit SHA và trạng thái working tree.
- Build number hoặc release candidate.
- Module/project và test class/method.
- Test engine và phiên bản JUnit/TestNG nếu có.
- Runner/agent, hệ điều hành và kiến trúc.
- Attempt number nếu có retry.
- Link tới job, test report và artifact.

Commit SHA quan trọng hơn tên branch vì branch có thể tiếp tục thay đổi sau lần chạy. Nếu working tree có thay đổi chưa commit, cần ghi nhận patch hoặc danh sách thay đổi liên quan theo chính sách nội bộ; không đưa secret vào artifact.

### 2.2. Thông tin công cụ và runtime

Với Maven, lưu:

~~~bash
./mvnw --version
java -version
~~~

Với Gradle, lưu:

~~~bash
./gradlew --version
java -version
~~~

Trên Windows PowerShell:

~~~powershell
.\mvnw.cmd --version
java -version

.\gradlew.bat --version
java -version
~~~

Ghi rõ wrapper có tồn tại và đã được dùng hay lệnh gọi Maven/Gradle cài toàn cục. Wrapper thường là lựa chọn tái lập tốt hơn vì nó ghim phiên bản build tool trong repository. Tuy nhiên, JDK vẫn cần được ghi riêng; wrapper không tự động bảo đảm mọi máy dùng cùng JDK.

### 2.3. Working directory

Lưu thư mục hiện tại khi chạy lệnh. Đường dẫn tương đối, file cấu hình, script và test data có thể được phân giải dựa trên working directory.

Ví dụ PowerShell:

~~~powershell
Get-Location
~~~

Ví dụ Bash:

~~~bash
pwd
~~~

Trong multi-module build, cần ghi thư mục gốc của repository và module/project được chọn. Không chỉ ghi tên file build vì cùng một tên có thể xuất hiện ở nhiều thư mục.

### 2.4. Thu thập ngữ cảnh trước khi log bị mất

Một pipeline có thể xóa workspace sau khi job hoàn tất hoặc giữ artifact trong thời hạn ngắn. Hãy lưu report, console log và metadata ngay trong job. Nếu cần tái hiện sau nhiều ngày, phải biết commit, phiên bản dữ liệu và cấu hình nào còn có thể khôi phục.

## 3. Xác định đúng Maven wrapper, goal và module

### 3.1. Ưu tiên Maven Wrapper

Trong repository có Maven Wrapper, dùng script được quản lý cùng mã nguồn:

- Linux/macOS: **./mvnw**
- Windows: **mvnw.cmd** hoặc **.\mvnw.cmd** trong PowerShell.

Wrapper đọc cấu hình phiên bản Maven từ repository và tải đúng distribution nếu chưa có. Lệnh dùng **mvn** toàn cục có thể chạy phiên bản khác với CI.

Kiểm tra wrapper:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

Không chỉnh wrapper hoặc phiên bản Maven chỉ để chạy lại một lỗi nếu mục tiêu là exact reproduction. Nếu nghi ngờ wrapper là nguyên nhân, tạo một lần diagnostic run riêng và ghi rõ thay đổi.

### 3.2. Chọn đúng Maven goal

Một số goal thường dùng:

| Goal | Mục đích |
|---|---|
| test | Chạy unit test trong Maven test phase |
| integration-test | Thực thi các bước integration-test phase, thường qua Failsafe |
| verify | Chạy các bước kiểm tra tới verify, bao gồm kiểm tra kết quả integration test |
| package | Tạo artifact và chạy các phase trước đó |
| clean | Xóa output build trước đó |

Đối với integration test được cấu hình qua Maven Failsafe, thường cần chạy **verify** để thực hiện cả kiểm tra kết quả sau integration test. Chạy riêng **integration-test** có thể bỏ qua bước verify kết quả của Failsafe.

Hãy xem lifecycle và plugin thực tế của project. Không giả định mọi repository đều dùng cùng cấu hình Surefire/Failsafe.

### 3.3. Chọn module trong multi-module Maven

Nếu lỗi xảy ra trong một module, dùng **-pl** để chọn project. Có thể dùng **-am** để build các module phụ thuộc cần thiết.

~~~bash
./mvnw -pl :orders-service -am test
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd -pl :orders-service -am test
~~~

**-pl** nhận project selector, thường là artifactId với tiền tố **:** hoặc đường dẫn module. **-am** yêu cầu Maven build cả các project cần thiết. Nếu CI chỉ chạy một module mà không build dependency, thêm **-am** có thể thay đổi phạm vi và không còn là exact reproduction. Hãy sao chép đúng lựa chọn từ job ban đầu.

### 3.4. Ghi profile và property

Maven dùng **-P** để kích hoạt profile:

~~~bash
./mvnw -Ptest-staging test
~~~

Dùng **-D** để đặt user property:

~~~bash
./mvnw -Dtest.profile=staging -Dfeature.checkoutV2=false test
~~~

Các property chỉ ảnh hưởng tới test nếu POM, plugin hoặc ứng dụng thực sự đọc và truyền chúng tới đúng nơi. Không giả định mọi **-Dname=value** đều tự động trở thành system property của forked test JVM trong mọi cấu hình Surefire. Hãy kiểm tra cấu hình plugin như **systemPropertyVariables**, **systemProperties** hoặc cơ chế cấu hình riêng của project.

### 3.5. Lưu test selector của Surefire

Với Maven Surefire, **-Dtest** thường dùng để lọc class hoặc method:

~~~bash
./mvnw -pl :orders-service -Dtest=OrderServiceTest test
~~~

Có thể chọn method trong các cấu hình/provider hỗ trợ method filtering:

~~~bash
./mvnw -pl :orders-service -Dtest=OrderServiceTest#rejectsExpiredCoupon test
~~~

Khả năng lọc method phụ thuộc phiên bản Surefire và test provider. Với JUnit Jupiter, cần xác nhận phiên bản plugin/provider đang dùng hỗ trợ selector đó. Nếu selector không được nhận, đừng âm thầm bỏ filter rồi chạy toàn bộ suite và ghi kết quả như thể chỉ một method đã chạy.

Lưu lại số test thực tế được phát hiện và chạy để xác nhận selector khớp mục tiêu.

### 3.6. Maven Failsafe cho integration test

Failsafe thường dùng **-Dit.test** để chọn integration test:

~~~bash
./mvnw -pl :orders-service -Dit.test=OrderApiIT verify
~~~

Nếu cần chọn method, cú pháp và khả năng hỗ trợ cũng phụ thuộc phiên bản Failsafe/provider. Kiểm tra report và test count thay vì giả định selector đã áp dụng.

Không dùng **-Dtest** thay cho **-Dit.test** nếu integration test được cấu hình qua Failsafe. Chọn sai plugin có thể khiến lệnh chạy không có test nào hoặc chạy nhầm tập unit test.

## 4. Xác định đúng Gradle wrapper, task và project

### 4.1. Ưu tiên Gradle Wrapper

Trong repository có Gradle Wrapper, dùng:

- Linux/macOS: **./gradlew**
- Windows: **gradlew.bat** hoặc **.\gradlew.bat** trong PowerShell.

Kiểm tra phiên bản:

~~~bash
./gradlew --version
~~~

~~~powershell
.\gradlew.bat --version
~~~

Wrapper ghim phiên bản Gradle qua **gradle/wrapper/gradle-wrapper.properties**. Ghi cả Gradle version và JVM được wrapper sử dụng.

### 4.2. Xác định task đúng

Các task phổ biến:

| Task | Mục đích |
|---|---|
| test | Chạy unit test của project |
| integrationTest | Task integration test nếu project đã khai báo |
| check | Chạy các kiểm tra được gắn vào verification lifecycle |
| build | Build và chạy các kiểm tra gắn với build |
| clean | Xóa output build |
| tasks | Liệt kê task có thể chạy |

Task **integrationTest** không phải task mặc định có ở mọi project. Nó thường được tạo qua plugin hoặc build script. Hãy kiểm tra task thật trong repository và lệnh CI ban đầu.

### 4.3. Chọn project trong multi-project Gradle

Gradle dùng project path để chỉ rõ project:

~~~bash
./gradlew :orders-service:test
~~~

Trên Windows:

~~~powershell
.\gradlew.bat :orders-service:test
~~~

Project path bắt đầu bằng dấu **:** và có thể lồng nhiều cấp, ví dụ **:services:orders:test**. Không thay bằng **test** ở root nếu CI chỉ chạy một project con.

### 4.4. Lọc test bằng --tests

Gradle Test task hỗ trợ lọc theo class hoặc method:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest'
~~~

Chọn một method:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon'
~~~

Có thể dùng wildcard theo quy tắc filter của Gradle:

~~~bash
./gradlew :orders-service:test --tests '*OrderServiceTest*'
~~~

Đặt selector trong dấu nháy để shell không diễn giải ký tự đặc biệt. Sau khi chạy, kiểm tra test report để chắc chắn đúng test đã được chọn. Nếu không có test nào khớp, cần xử lý rõ ràng thay vì coi task không có test là PASS.

### 4.5. Property và JVM argument trong Gradle

Gradle có nhiều loại tham số:

| Cú pháp | Mục đích |
|---|---|
| -Pname=value | Project property, có thể được build script đọc |
| -Dname=value | System property của Gradle process |
| --tests ... | Bộ lọc test cho Test task |
| --args ... | Tham số cho application run task, không phải test selector chung |
| -Dorg.gradle.jvmargs=... | Cấu hình JVM của Gradle daemon qua property tương ứng |

Một system property của Gradle daemon không mặc nhiên được chuyển sang JVM fork chạy test. Nếu test cần system property, build script phải cấu hình **Test.systemProperty(...)** hoặc **systemProperties** tương ứng. Hãy ghi rõ property được truyền cho Gradle, cho test JVM hay cho ứng dụng được test.

Ví dụ dùng project property:

~~~bash
./gradlew :orders-service:test -PtestProfile=staging
~~~

Chỉ dùng lệnh này nếu build script hoặc plugin của project đọc **testProfile** và áp dụng đúng vào test.

## 5. Ghi lại lệnh hoàn chỉnh, không chỉ test selector

Một lệnh tái hiện phải giữ mọi thành phần có thể ảnh hưởng kết quả:

1. Executable hoặc wrapper.
2. Các option của build tool.
3. Project/module selector.
4. Profile và property.
5. Test task/goal và test selector.
6. JVM arguments nếu có.
7. Biến môi trường cần thiết.
8. Working directory.
9. Shell và cách quoting.

### 5.1. Ví dụ lệnh Maven đầy đủ

~~~bash
./mvnw \
  -pl :orders-service \
  -Ptest-staging \
  -Dtest.profile=staging \
  -Dtest=OrderServiceTest#rejectsExpiredCoupon \
  -e \
  test
~~~

Đây là ví dụ minh họa. Tên module, profile và property phải lấy từ lần chạy thất bại thực tế. **-e** yêu cầu Maven hiển thị lỗi đầy đủ hơn. Không thêm **-X** mặc định vì debug output rất lớn và có thể chứa thông tin nhạy cảm từ cấu hình plugin hoặc môi trường.

### 5.2. Ví dụ lệnh Gradle đầy đủ

~~~bash
./gradlew \
  :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  -PtestProfile=staging \
  --stacktrace \
  --info
~~~

**--stacktrace** giúp hiển thị stack trace và **--info** tăng mức log. Log chi tiết có thể chứa đường dẫn nội bộ, tên tài khoản hoặc giá trị cấu hình; cần rà soát và lọc trước khi chia sẻ.

### 5.3. Giữ thứ tự và dấu nháy

Shell có thể diễn giải dấu nháy, khoảng trắng, wildcard và ký tự đặc biệt. Cùng một chuỗi lệnh có thể được xử lý khác giữa PowerShell, Command Prompt và Bash.

Ví dụ PowerShell:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace
~~~

Ví dụ Bash:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace
~~~

Ghi rõ shell và phiên bản nếu command phụ thuộc cách quoting. Với lệnh nhiều dòng, lưu cả dạng thực thi hoặc script dùng trong CI; không tự ghép lại từ ảnh chụp console vì có thể bỏ sót dấu nháy hoặc tham số.

### 5.4. Lưu command dưới dạng script khi phù hợp

Nếu lệnh dài hoặc cần nhiều biến môi trường, lưu script tái hiện trong artifact điều tra hoặc thư mục được phê duyệt. Script cần:

- Có working directory rõ.
- Kiểm tra wrapper tồn tại.
- Kiểm tra biến môi trường bắt buộc mà không in secret.
- Giữ nguyên thứ tự arguments.
- Ghi phiên bản runtime.
- Chuyển tiếp exit code của build tool.
- Không chứa credential hoặc token dạng literal.

Không sửa script gốc của repository chỉ để điều tra một lỗi nếu chưa có review. Có thể lưu script điều tra riêng trong artifact của run.

## 6. Thu thập môi trường và cấu hình liên quan

### 6.1. Biến môi trường

Ghi tên biến môi trường cần thiết và giá trị không nhạy cảm. Với secret, chỉ ghi rằng biến đã được cấp, nguồn tham chiếu hoặc version ID được phép chia sẻ; không ghi giá trị.

Ví dụ manifest:

~~~yaml
environment:
  APP_PROFILE: test-staging
  FEATURE_CHECKOUT_V2: "false"
  PAYMENT_SANDBOX_URL: "<configured; value omitted>"
  PAYMENT_API_TOKEN: "<provided by secret manager; value omitted>"
~~~

Đừng copy toàn bộ output **env**, **set** hoặc **Get-ChildItem Env:** vào artifact mà không lọc. Những lệnh này có thể xuất token, mật khẩu, cookie, key hoặc dữ liệu nhạy cảm khác.

### 6.2. JVM và test runtime

Ghi:

- Java vendor và version.
- JVM arguments như heap size, encoding, timezone và system properties.
- Maven/Gradle daemon JVM nếu khác test JVM.
- Fork count, parallelism và worker settings.
- Test engine và dependency versions.
- Locale, timezone và encoding nếu test phụ thuộc.

Ví dụ, một test phụ thuộc timezone có thể pass trên máy dùng UTC nhưng fail ở timezone khác. Chỉ ghi nhận **java -version** là chưa đủ nếu test JVM được cấu hình riêng trong Surefire hoặc Gradle Test task.

### 6.3. Cấu hình ứng dụng và feature flag

Lưu phiên bản config set, profile, flag snapshot và giá trị hiệu lực đã được lọc. Nếu cấu hình động thay đổi trong lúc chạy, ghi thời điểm và sự kiện thay đổi.

Không giả định property trên command line là giá trị cuối cùng ứng dụng sử dụng. Hãy xác minh nguồn override và cấu hình hiệu lực nếu chúng ảnh hưởng tới lỗi.

### 6.4. Dữ liệu và fixture

Ghi mã bộ dữ liệu, phiên bản fixture, seed hoặc ID tài nguyên đã được làm sạch. Không đưa dữ liệu production hoặc thông tin cá nhân vào run manifest.

Nếu test phụ thuộc trạng thái database, cần ghi migration/schema version, cách seed dữ liệu và điều kiện ban đầu. Một lệnh giống nhau với database khác trạng thái không phải một lần tái hiện hoàn toàn tương đương.

## 7. Lưu log, report và exit code

### 7.1. Maven reports

Các thư mục thường gặp:

- Surefire: **target/surefire-reports/**
- Failsafe: **target/failsafe-reports/**

Tên và vị trí có thể được thay đổi trong POM. Lưu XML report, text report và console output liên quan. XML thường giúp CI phân tích trạng thái test; console log cung cấp ngữ cảnh build.

### 7.2. Gradle reports

Các thư mục mặc định thường gặp:

- Test result: **build/test-results/test/**
- HTML report: **build/reports/tests/test/**

Với project con, report nằm trong thư mục build của project đó. Task custom có thể dùng output location khác. Lưu XML và HTML report cùng log để người khác có thể kiểm tra trạng thái từng test.

### 7.3. Exit code không thay thế test report

Exit code khác 0 thường báo build/task thất bại, nhưng không cho biết chính xác test nào fail hoặc có bao nhiêu test aborted/skipped. Ngược lại, task có thể trả exit code 0 khi không có test nào được chọn, tùy cấu hình.

Luôn kiểm tra:

- Exit code của lệnh.
- Test count thực tế.
- Test report có được tạo và đầy đủ không.
- Có test nào không chạy do filter hoặc điều kiện không?
- Build có dừng trước khi tới test task không?
- Report upload có thất bại sau khi test hoàn tất không?

### 7.4. Lưu log trên PowerShell

Có thể lưu output của lệnh vào file trong vùng artifact được phê duyệt:

~~~powershell
.\mvnw.cmd -pl :orders-service -Dtest=OrderServiceTest#rejectsExpiredCoupon test 2>&1 |
    Tee-Object -FilePath .\reproduction-maven.log
$buildExitCode = $LASTEXITCODE
"BUILD_EXIT_CODE=$buildExitCode"
~~~

Với Gradle:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' --stacktrace 2>&1 |
    Tee-Object -FilePath .\reproduction-gradle.log
$buildExitCode = $LASTEXITCODE
"BUILD_EXIT_CODE=$buildExitCode"
~~~

Trong PowerShell, **$LASTEXITCODE** giữ exit code của chương trình native gần nhất. Hãy lưu nó ngay sau pipeline chạy build tool và xác nhận hành vi pipeline trong phiên bản PowerShell đang dùng. Không dùng một lệnh khác trước khi lấy giá trị vì có thể làm mất ngữ cảnh exit code.

## 8. Phân biệt rerun, retry và clean build

Các thao tác này có mục đích khác nhau. Ghi nhận rõ thao tác nào được dùng vì chúng có thể làm thay đổi điều kiện tái hiện.

### 8.1. Rerun một test

Rerun là chạy lại test hoặc task với cùng điều kiện để xem lỗi có tái xuất hiện hay không. Đây thường là bước đầu tiên sau khi đã lưu bằng chứng của lần fail.

Chọn đúng selector và xác nhận test count. Không thêm **clean**, đổi JDK hoặc sửa property trong lần exact reproduction đầu tiên nếu các yếu tố đó không thuộc lệnh ban đầu.

### 8.2. Retry tự động

Retry chạy lại test sau khi thất bại theo chính sách của plugin hoặc test framework. Retry có thể giúp nhận diện flaky test, nhưng không được ghi đè kết quả lần đầu.

Với Maven Surefire, một số phiên bản hỗ trợ cấu hình rerun test thất bại, ví dụ **rerunFailingTestsCount**. Tên property và hành vi phụ thuộc phiên bản Surefire; cần xác minh cấu hình plugin đang dùng. Với Gradle, retry thường được cung cấp qua plugin hoặc logic riêng của build, không nên giả định mọi phiên bản Gradle đều có retry tích hợp mặc định.

Khi bật retry để chẩn đoán, lưu từng attempt và kết quả cuối. Nếu attempt đầu fail và attempt sau pass, báo cáo cần thể hiện đó là pass-after-retry hoặc flaky candidate theo quy ước của nhóm.

### 8.3. Clean build

**clean** xóa output build trước đó. Nó hữu ích khi nghi ngờ artifact cũ hoặc generated source làm ảnh hưởng kết quả, nhưng có thể xóa dữ liệu giúp tái hiện lỗi.

Quy trình hợp lý:

1. Lưu log, report, build output và metadata của lần fail.
2. Thử exact reproduction không clean.
3. Nếu kết quả khác thường hoặc có giả thuyết về output cũ, tạo một diagnostic run riêng có clean.
4. Ghi rõ clean đã được thêm và so sánh kết quả.

Không dùng kết quả sau clean để thay thế bằng chứng lần đầu.

### 8.4. Gradle cache và task up-to-date

Gradle có thể bỏ qua task nếu task được đánh giá UP-TO-DATE hoặc dùng output từ build cache. Điều này có thể khiến người điều tra nghĩ test đã chạy lại trong khi task không thực thi.

Các option có thể hữu ích trong diagnostic run:

- **--rerun-tasks:** buộc các task được chọn thực thi lại.
- **--no-build-cache:** không lấy output task từ build cache.
- **--no-configuration-cache:** tắt configuration cache khi điều tra vấn đề liên quan cache cấu hình.

Không thêm các option này một cách mặc định vào exact reproduction. Chúng thay đổi cách build hoạt động và cần được ghi như một biến thể chẩn đoán.

### 8.5. Maven incremental và clean

Maven cũng có thể phụ thuộc vào output được tạo từ các phase trước hoặc file trong **target**. Nếu nghi ngờ output cũ, chạy một lần có **clean** sau khi đã lưu bằng chứng ban đầu. Ghi rõ goal, profile và module vì **clean test** ở root multi-module có thể tác động phạm vi rộng hơn dự kiến.

## 9. Tái hiện một test Maven từ đầu đến cuối

Giả sử CI báo test **OrderServiceTest.rejectsExpiredCoupon** fail trong module **orders-service**.

### 9.1. Thu thập dữ liệu của run ban đầu

Manifest ghi nhận:

~~~yaml
run_id: CI-ORDERS-1842
repository: learning-platform
commit: 7f3a2c1
branch: release/2026.12
working_directory: repository-root
build_tool: Maven Wrapper
maven_version: 3.9.x
java_version: 21
module: :orders-service
goal: test
profile: test-staging
test_selector: OrderServiceTest#rejectsExpiredCoupon
environment: staging-test
config_set: orders-staging-v4
attempt: 1
result: FAILED
report: orders-service/target/surefire-reports/
~~~

Các version trong ví dụ chỉ minh họa định dạng; run thực tế cần ghi giá trị cụ thể lấy từ log và wrapper.

### 9.2. Lệnh tái hiện

Từ repository root:

~~~powershell
.\mvnw.cmd -pl :orders-service -Ptest-staging -Dtest=OrderServiceTest#rejectsExpiredCoupon -e test
~~~

Nếu CI dùng **-am**, property hoặc tham số khác, phải giữ nguyên. Không tự thêm profile chỉ vì tên profile có vẻ phù hợp.

### 9.3. Xác minh phạm vi

Sau khi chạy, kiểm tra Surefire report để xác nhận đúng class/method được chọn. Nếu report không có test hoặc có nhiều test hơn dự kiến, xem lại selector, plugin và provider.

Lưu console log, XML report, exit code và thời gian. Ghi kết quả tái hiện là:

- **Reproduced:** cùng lỗi xuất hiện với điều kiện tương đương.
- **Not reproduced:** test chạy nhưng lỗi không xuất hiện.
- **Inconclusive:** không chạy được đúng test hoặc điều kiện không đầy đủ.
- **Environment blocked:** dependency hoặc môi trường ngăn test thực thi.

### 9.4. Chẩn đoán biến thể

Nếu exact reproduction không tái hiện, có thể chạy các biến thể có kiểm soát:

- So sánh JDK theo CI và local.
- So sánh profile và effective property.
- Xác minh fixture/data version.
- Chạy method nhiều lần để đánh giá tính ổn định.
- Thử clean build sau khi lưu bằng chứng.
- Kiểm tra khác biệt về parallelism hoặc test order.

Mỗi biến thể cần một run ID hoặc attempt mới và ghi chính xác yếu tố đã thay đổi.

## 10. Tái hiện một test Gradle từ đầu đến cuối

Giả sử CI báo test **com.example.orders.OrderServiceTest.rejectsExpiredCoupon** fail trong project **orders-service**.

### 10.1. Thu thập dữ liệu của run ban đầu

~~~yaml
run_id: CI-ORDERS-1843
repository: learning-platform
commit: 7f3a2c1
working_directory: repository-root
build_tool: Gradle Wrapper
gradle_version: 8.x
java_version: 21
project_path: :orders-service
task: test
test_selector: com.example.orders.OrderServiceTest.rejectsExpiredCoupon
project_property:
  testProfile: staging
environment: staging-test
config_set: orders-staging-v4
attempt: 1
result: FAILED
report: orders-service/build/reports/tests/test/
~~~

Giá trị version và property trong ví dụ chỉ minh họa. Cần ghi đúng dữ liệu của lần chạy thật.

### 10.2. Lệnh tái hiện

PowerShell:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' -PtestProfile=staging --stacktrace
~~~

Bash:

~~~bash
./gradlew :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  -PtestProfile=staging \
  --stacktrace
~~~

### 10.3. Xác minh phạm vi và report

Kiểm tra task **:orders-service:test** đã thực sự chạy và test report chứa đúng method. Nếu task là UP-TO-DATE hoặc không có test khớp, lần chạy chưa đáp ứng mục tiêu exact reproduction.

Lưu XML test result, HTML report, console log và exit code. Ghi lại các task phụ thuộc đã chạy và liệu build cache có được sử dụng.

### 10.4. Chẩn đoán cache hoặc task state

Nếu Gradle không thực thi test vì task UP-TO-DATE, có thể tạo diagnostic run:

~~~bash
./gradlew :orders-service:test \
  --tests 'com.example.orders.OrderServiceTest.rejectsExpiredCoupon' \
  --rerun-tasks \
  --no-build-cache \
  --stacktrace
~~~

Ghi rõ đây là diagnostic run có ép thực thi task. Không thay thế kết quả exact reproduction bằng kết quả này vì trạng thái build đã khác.

## 11. Lưu command và metadata thành run manifest

Một manifest là bản ghi có cấu trúc về lệnh và điều kiện thực thi. Nó nên được lưu cùng log và report hoặc được liên kết bằng artifact reference.

### 11.1. Trường thông tin đề xuất

| Nhóm | Trường |
|---|---|
| Nhận diện | run_id, attempt, timestamp, CI job |
| Source | repository, branch, commit, working tree state |
| Toolchain | Maven/Gradle version, wrapper, JDK vendor/version |
| Execution | executable, arguments, working directory, shell |
| Selection | module/project, goal/task, test selector, test count |
| Configuration | profiles, properties, JVM args, config set, feature flags |
| Environment | OS, architecture, environment variables đã lọc |
| Data | dataset/fixture version, seed reference, resource IDs đã lọc |
| Result | exit code, test statuses, duration |
| Evidence | console log, XML/HTML report, stack trace, artifact links |
| Reproduction | exact command, result reproduced/not reproduced, deviations |

### 11.2. Ví dụ manifest tổng quát

~~~yaml
run_id: CI-ORDERS-1842
attempt: 1
started_at: "2026-12-11T10:12:30+07:00"
source:
  repository: learning-platform
  commit: 7f3a2c1
  working_tree: clean
toolchain:
  build_tool: maven-wrapper
  build_tool_version: "3.9.x"
  java_vendor: "Temurin"
  java_version: "21"
execution:
  working_directory: repository-root
  shell: PowerShell
  command: >
    .\mvnw.cmd -pl :orders-service -Ptest-staging
    -Dtest=OrderServiceTest#rejectsExpiredCoupon -e test
  module: :orders-service
  goal: test
  test_selector: OrderServiceTest#rejectsExpiredCoupon
configuration:
  profile: test-staging
  config_set: orders-staging-v4
  feature_flags:
    checkout_v2: false
  secrets:
    payment_token: "<provided by secret manager; value omitted>"
result:
  status: FAILED
  exit_code: 1
  report: target/surefire-reports/
evidence:
  console_log: reproduction.log
  test_report: TEST-OrderServiceTest.xml
~~~

Đây là ví dụ cấu trúc. Manifest thực tế cần ghi phiên bản cụ thể, không để **3.9.x** hoặc **8.x**. Nếu command chứa secret hoặc giá trị nhạy cảm, hãy thay bằng tên biến hoặc tham chiếu an toàn; lưu bản thực thi đầy đủ trong hệ thống bí mật có phân quyền nếu quy trình thực sự yêu cầu.

### 11.3. Lưu command nguyên dạng và dạng có cấu trúc

Nên giữ cả:

- **Raw command:** đúng chuỗi được shell thực thi, bao gồm dấu nháy và xuống dòng nếu có.
- **Parsed metadata:** executable, arguments, project, task, selector, profile và property.

Raw command giúp tái hiện. Parsed metadata giúp tìm kiếm, so sánh và tạo dashboard. Nếu chỉ lưu một chuỗi command đã được định dạng lại, việc tái dựng shell invocation có thể sai.

## 12. An toàn khi lưu lệnh và log

Lệnh build và log có thể chứa thông tin nhạy cảm qua property, URL, header, system property hoặc debug output.

Các nguyên tắc:

- Không ghi mật khẩu, token, private key hoặc cookie trực tiếp trong command.
- Dùng secret manager hoặc biến môi trường được cấp theo quyền.
- Manifest chỉ ghi tên biến, trạng thái được cấp hoặc secret version reference.
- Rà soát log trước khi đính kèm vào ticket hoặc chia sẻ bên ngoài nhóm.
- Không bật debug mode rộng nếu chưa đánh giá khả năng lộ dữ liệu.
- Hạn chế quyền đọc artifact và đặt retention phù hợp.
- Dùng dữ liệu test đã tổng hợp hoặc ẩn danh.
- Khi cần command có secret để tái hiện, lưu ở hệ thống có kiểm soát truy cập, không đặt trong Markdown, chat hoặc issue công khai.

Không nên dùng **-Dpassword=...** hoặc đưa credential vào URL. Các giá trị này có thể xuất hiện trong process list, shell history, log hoặc build report.

## 13. Các nguyên nhân khiến lệnh tái hiện không chính xác

| Sai sót | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng Maven/Gradle toàn cục thay wrapper | Chạy phiên bản build tool khác | Dùng wrapper và ghi version |
| Chạy từ sai thư mục | File tương đối hoặc module resolution khác | Ghi và khôi phục working directory |
| Chọn nhầm module/project | Test không chạy hoặc chạy quá rộng | Giữ -pl hoặc Gradle project path |
| Dùng sai goal/task | Chạy unit test thay integration test | Đối chiếu Surefire/Failsafe hoặc Gradle task |
| Bỏ profile/property | Ứng dụng dùng cấu hình khác | Ghi và truyền đúng profile/property |
| Filter không khớp | Không có test nào được thực thi | Kiểm tra report và test count |
| Shell xử lý sai dấu nháy | Selector hoặc argument bị tách sai | Lưu shell và raw command |
| Khác JDK | Thay đổi runtime hoặc compiler behavior | Ghi JDK của build và test JVM |
| Cache/task up-to-date | Test không thực sự chạy lại | Xác minh task outcome; dùng diagnostic option có ghi nhận |
| Thêm clean tùy tiện | Mất trạng thái cần tái hiện | Lưu bằng chứng trước, clean trong run riêng |
| Retry ghi đè lần đầu | Mất dấu hiệu flaky hoặc lỗi ban đầu | Lưu mọi attempt và trạng thái riêng |
| Log chứa secret | Rò rỉ thông tin xác thực | Lọc log và dùng secret reference |

## 14. Quy trình tái hiện thất bại

Có thể áp dụng quy trình sau cho cả Maven và Gradle:

1. **Giữ bằng chứng ban đầu:** tải console log, report, stack trace, artifact và metadata trước khi workspace bị dọn.
2. **Ghi nhận nguồn:** repository, commit, branch, working tree và build.
3. **Thu thập toolchain:** wrapper version, JDK, OS, shell và test engine.
4. **Ghi command:** executable, arguments, goal/task, module/project, selector, profile và property.
5. **Ghi điều kiện:** working directory, environment, config set, feature flag, fixture và data version.
6. **Kiểm tra an toàn:** loại secret và dữ liệu nhạy cảm khỏi manifest/log chia sẻ.
7. **Chạy exact reproduction:** giữ nguyên các điều kiện có thể khôi phục, không thêm biến thể tùy tiện.
8. **Xác minh test thực sự chạy:** kiểm tra test count, report, exit code và trạng thái task.
9. **So sánh kết quả:** reproduced, not reproduced, inconclusive hoặc environment blocked.
10. **Chẩn đoán có kiểm soát:** thay đổi từng yếu tố trong run riêng, lưu deviation và attempt.
11. **Liên kết defect:** ghi run ID, command reference, report và điều kiện tái hiện vào defect.
12. **Lưu và bàn giao:** bảo đảm người khác có quyền truy cập manifest, script và artifact cần thiết.

## 15. Checklist review bản ghi tái hiện

### Lệnh và phạm vi

- [ ] Đã lưu raw command chính xác.
- [ ] Đã ghi working directory và shell.
- [ ] Đã dùng đúng wrapper hoặc ghi rõ build tool cài toàn cục.
- [ ] Đã ghi module/project, goal/task và test selector.
- [ ] Đã xác minh selector thực sự chạy đúng test.
- [ ] Đã ghi profile, property và JVM argument.
- [ ] Đã phân biệt property của build process và test JVM.

### Môi trường và dữ liệu

- [ ] Đã ghi JDK vendor/version và OS.
- [ ] Đã ghi build/commit và trạng thái working tree.
- [ ] Đã ghi config set, feature flag và environment context.
- [ ] Đã ghi fixture/dataset version và điều kiện dữ liệu ban đầu.
- [ ] Secret chỉ được tham chiếu, không ghi giá trị.
- [ ] Log và artifact đã được rà soát dữ liệu nhạy cảm.

### Kết quả và bằng chứng

- [ ] Đã lưu exit code và console log.
- [ ] Đã lưu Surefire/Failsafe hoặc Gradle test report.
- [ ] Đã ghi test count và task outcome.
- [ ] Đã giữ trạng thái của từng attempt.
- [ ] Đã ghi rõ exact reproduction hay diagnostic variation.
- [ ] Đã liên kết run ID, defect và bằng chứng.
- [ ] Người khác có thể xác định cách chạy lại mà không phải đoán tham số.

## 16. Chỉ số vận hành khả năng tái hiện

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Reproduction success rate | Tỷ lệ lỗi có thể tái hiện với điều kiện tương đương | Đánh giá chất lượng thông tin và độ ổn định môi trường |
| Time to reproduce | Thời gian từ khi nhận defect đến khi tái hiện | Tìm thiếu hụt trong command, data hoặc environment |
| Manifest completeness | Tỷ lệ run có đủ command, toolchain và context | Cải thiện thu thập metadata trong CI |
| Missing report rate | Tỷ lệ run thiếu test report hoặc log | Sửa pipeline artifact retention |
| No-test selection rate | Tỷ lệ command filter nhưng không chạy test | Kiểm tra selector và plugin version |
| Retry rate | Tỷ lệ test cần retry | Theo dõi flaky test và điều kiện runtime |
| Environment mismatch rate | Tỷ lệ lần tái hiện khác môi trường ban đầu | Cải thiện chuẩn hóa runner và toolchain |
| Defect with reproduction command | Tỷ lệ defect có command và context đủ dùng | Cải thiện chất lượng bàn giao |

Không nên xem reproduction success rate là thước đo duy nhất. Một lỗi phụ thuộc timing hoặc trạng thái phân tán có thể khó tái hiện dù manifest đầy đủ. Ngược lại, một test pass khi chạy lại không chứng minh lỗi ban đầu không tồn tại. Hãy đọc chỉ số cùng bằng chứng và khác biệt giữa các lần chạy.

## 17. Nguyên tắc vận hành cần ghi nhớ

- Lưu raw command cùng working directory, shell và ngữ cảnh thực thi.
- Dùng Maven/Gradle Wrapper để giảm khác biệt phiên bản build tool.
- Ghi JDK, module/project, goal/task và test selector.
- Giữ profile, property, JVM argument, biến môi trường và cấu hình hiệu lực.
- Xác minh test thực sự chạy bằng report và test count.
- Lưu log, exit code, report và mọi attempt của retry.
- Không thêm clean, cache bypass hoặc retry vào exact reproduction nếu chúng không có trong lần chạy gốc.
- Dùng diagnostic run riêng khi thay đổi một điều kiện để kiểm tra giả thuyết.
- Bảo vệ secret và dữ liệu nhạy cảm trong command, manifest và log.
- Liên kết command, run ID, build, fixture, defect và bằng chứng.
- Ghi rõ kết quả reproduced, not reproduced, inconclusive hoặc environment blocked.

Một lệnh tái hiện chính xác là bản ghi có thể thực thi và có đủ ngữ cảnh để giải thích kết quả. Khi Maven/Gradle command, toolchain, cấu hình, dữ liệu và bằng chứng được lưu cùng nhau, nhóm có thể điều tra lỗi có hệ thống, phân biệt lỗi sản phẩm với sai khác môi trường và chuyển giao defect cho người khác mà không phải dựng lại lần chạy từ trí nhớ.
