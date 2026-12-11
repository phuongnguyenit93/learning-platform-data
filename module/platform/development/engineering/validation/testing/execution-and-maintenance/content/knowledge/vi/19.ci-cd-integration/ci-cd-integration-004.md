# Chuẩn bị JDK, dependency, môi trường và dữ liệu trên runner

Runner là máy hoặc môi trường thực thi một job CI. Nó checkout mã nguồn, cài hoặc chọn JDK, tải dependency, khởi động dịch vụ cần thiết, chuẩn bị dữ liệu, chạy test và lưu bằng chứng. Nếu các bước này không được mô tả rõ, cùng một commit có thể pass trên máy lập trình viên nhưng fail trên CI vì khác JDK, dependency, timezone, quyền filesystem, service version hoặc dữ liệu nền.

Một runner đáng tin cậy cần dựng được môi trường theo cấu hình có thể kiểm tra và lặp lại. JDK phải đúng phiên bản và đúng vai trò; dependency cần được ghim và xác minh; biến môi trường và secret phải được cấp có kiểm soát; database, broker và dịch vụ phụ thuộc phải sẵn sàng trước khi test bắt đầu; fixture phải xác định và được cô lập giữa các job. Cuối cùng, runner cần thu thập log và báo cáo đủ để giải thích kết quả.

Bài học này tập trung vào khâu chuẩn bị trước khi thực thi test trong CI/CD. Phạm vi bao gồm runner hosted và self-hosted, job chạy trực tiếp hoặc trong container, JDK, dependency, cấu hình môi trường, service, test data, workspace và artifact. Các ví dụ dùng Java và Gradle vì JDK là một phần trọng tâm của bài; nguyên tắc tương tự áp dụng cho Maven và các hệ thống CI khác.

## Kết quả học tập

Sau bài học, người học có thể:

- Mô tả các bước chuẩn bị runner trước khi chạy test.
- Phân biệt runner hosted, self-hosted và job container.
- Chọn JDK đúng phiên bản, vendor, kiến trúc và toolchain.
- Xác minh JVM chạy build và JDK dùng để compile/test.
- Quản lý dependency, repository, version, lockfile và cache.
- Cấp biến môi trường và secret theo nguyên tắc quyền tối thiểu.
- Khởi động database, broker và service container với health check.
- Tạo fixture xác định, dữ liệu riêng cho từng job và cleanup an toàn.
- Chuẩn hóa locale, timezone, encoding, filesystem và network.
- Lưu log, report và artifact để truy vết lỗi.
- Điều tra khác biệt giữa máy phát triển và runner CI.

## 1. Runner là một phần của môi trường kiểm thử

Runner không chỉ là nơi chạy lệnh test. Nó cung cấp hệ điều hành, CPU, bộ nhớ, filesystem, network, runtime, công cụ build và quyền truy cập dịch vụ. Bất kỳ yếu tố nào trong số này cũng có thể ảnh hưởng đến kết quả.

Một pipeline nên mô tả rõ các thành phần cần có:

| Thành phần | Cần xác định |
|---|---|
| Runner image | Hệ điều hành, phiên bản image, kiến trúc CPU |
| JDK | Phiên bản, vendor/distribution, kiến trúc, đường dẫn |
| Build tool | Gradle/Maven version và wrapper |
| Dependency | Repository, version, lock/verification, credentials |
| Environment | Profile, locale, timezone, encoding, endpoint |
| Services | Database, broker, cache, mock server và version |
| Test data | Fixture, seed, namespace, migration và cleanup |
| Workspace | Đường dẫn, quyền ghi, dung lượng và chính sách cleanup |
| Evidence | Log, test report, screenshot, trace và artifact |

### 1.1. Hosted runner và self-hosted runner

Hosted runner thường được nhà cung cấp CI cấp cho job và thu hồi sau khi job kết thúc. Ưu điểm là môi trường tương đối sạch, dễ mở rộng và không cần nhóm tự bảo trì máy. Tuy nhiên, image có thể được cập nhật theo lịch của nhà cung cấp; nhãn như latest có thể trỏ tới image mới theo thời gian.

Self-hosted runner do tổ chức quản lý. Nó hữu ích khi cần phần cứng đặc thù, quyền truy cập mạng nội bộ, license hoặc thiết bị chuyên dụng. Nhóm phải tự chịu trách nhiệm cập nhật OS/JDK, vá bảo mật, dung lượng đĩa, cleanup workspace, quản lý secret và ngăn dữ liệu job trước rò rỉ sang job sau.

| Tiêu chí | Hosted runner | Self-hosted runner |
|---|---|---|
| Vòng đời | Thường ngắn và được cấp theo job | Có thể tồn tại lâu dài |
| Bảo trì OS/JDK | Nhà cung cấp quản lý phần lớn image | Nhóm vận hành quản lý |
| Trạng thái còn sót | Ít hơn nếu runner thực sự ephemeral | Có nguy cơ cache, file và process cũ |
| Mạng nội bộ | Phụ thuộc cấu hình dịch vụ | Có thể truy cập mạng riêng |
| Quyền kiểm soát | Bị giới hạn bởi nền tảng | Linh hoạt hơn nhưng trách nhiệm cao hơn |
| Rủi ro chính | Image thay đổi và quota | Drift, dữ liệu tồn dư và bảo mật host |

### 1.2. Runner ephemeral và runner persistent

Runner ephemeral được tạo cho một job hoặc một lượt thực thi rồi bị loại bỏ. Đây là mô hình thuận lợi cho tính tái lập vì job mới bắt đầu với trạng thái sạch hơn.

Runner persistent được tái sử dụng. Nó có thể giữ lại process nền, file tạm, workspace, credential helper, Docker container, cache hoặc cấu hình hệ thống từ job trước. Nếu dùng loại runner này, cần quy trình reset rõ ràng:

- Dọn workspace theo đúng thư mục của job.
- Dừng process và container do job tạo.
- Xóa dữ liệu test có namespace của run đã kết thúc.
- Xóa credential tạm và file secret.
- Kiểm tra dung lượng đĩa và log cũ.
- Cập nhật OS/JDK theo lịch được kiểm soát.
- Không để job không tin cậy chạy với quyền truy cập dữ liệu job khác.

Không nên giả định runner persistent có trạng thái giống một máy mới chỉ vì CI đã checkout commit mới.

### 1.3. Pin môi trường runner

Nếu pipeline dùng image hoặc nhãn runner tự cập nhật, cùng workflow có thể chạy trên image khác nhau theo thời gian. Khi cần khả năng tái lập cao, pin image theo phiên bản cụ thể, chẳng hạn một nhãn OS có version thay vì latest. Với container, có thể pin image bằng tag cụ thể hoặc digest nếu quy trình cập nhật image hỗ trợ.

Pin image giúp giảm thay đổi ngoài ý muốn nhưng không loại bỏ nhu cầu cập nhật bảo mật. Nên có lịch nâng cấp image, chạy test xác nhận và cập nhật version có chủ đích.

## 2. Chuẩn bị và xác minh JDK

JDK là một phần quan trọng của hợp đồng môi trường Java. Cùng một source code có thể biên dịch, chạy test hoặc xử lý Unicode/timezone khác nhau theo JDK version, vendor, kiến trúc và tùy chọn JVM.

### 2.1. Chọn phiên bản JDK

Bắt đầu từ yêu cầu của dự án:

- Phiên bản Java tối thiểu mà source code sử dụng.
- Phiên bản JDK được CI và môi trường production hỗ trợ.
- Phiên bản dùng để compile, test và chạy build tool.
- Phiên bản mà thư viện hoặc plugin yêu cầu.
- Có cần chạy ma trận kiểm thử trên nhiều JDK hay không.

Nếu ứng dụng hỗ trợ nhiều phiên bản Java, có thể chạy test trên một ma trận JDK. Tuy nhiên, cần chỉ định một phiên bản chuẩn cho build chính và phân biệt rõ các job tương thích bổ sung.

### 2.2. Phân biệt JAVA_HOME, PATH và toolchain

JAVA_HOME thường chỉ tới JDK được chọn cho process hoặc công cụ build. PATH quyết định lệnh java nào được tìm thấy đầu tiên. Hai giá trị này có thể không trỏ tới cùng một JDK.

Gradle cũng có thể chạy bằng một JVM nhưng dùng Java toolchain khác để compile hoặc test. Vì vậy, chỉ chạy java -version chưa đủ để chứng minh test đang dùng đúng JDK.

Các lệnh kiểm tra hữu ích:

~~~bash
java -version
javac -version
echo "$JAVA_HOME"
./gradlew --version
~~~

Trên Windows PowerShell, có thể dùng:

~~~powershell
java -version
javac -version
$env:JAVA_HOME
.\gradlew.bat --version
~~~

Kết quả Gradle version cho biết JVM đang chạy Gradle. Để xác nhận compiler/test JVM, kiểm tra cấu hình toolchain và log task tương ứng.

### 2.3. Khai báo Java toolchain trong Gradle

Khai báo toolchain giúp build yêu cầu một phiên bản Java cụ thể thay vì phụ thuộc JDK mặc định của runner:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Nếu cần cố định vendor hoặc implementation, cấu hình thêm theo nhu cầu và phiên bản Gradle. Runner phải có JDK phù hợp hoặc được cấu hình cơ chế provisioning tin cậy. Không giả định toolchain tự tải JDK nếu dự án chưa cấu hình resolver và quyền network phù hợp.

Toolchain có thể được dùng cho compile và test. Hãy kiểm tra task cụ thể nếu dự án override launcher hoặc cấu hình riêng cho integration test.

### 2.4. Cố định JVM chạy Gradle

Gradle Wrapper xác định phiên bản Gradle, nhưng JVM chạy Gradle còn phụ thuộc môi trường và cấu hình. Có thể kiểm soát bằng JAVA_HOME, cấu hình runner hoặc org.gradle.java.home khi thật sự cần.

Không nên ghi đường dẫn JDK tuyệt đối của máy cá nhân vào file dự án. Trên CI, thiết lập JAVA_HOME theo bước cài JDK hoặc dùng toolchain có thể chạy trên nhiều runner.

### 2.5. Vendor, kiến trúc và tùy chọn JVM

Các bản phân phối JDK thường tuân thủ đặc tả Java nhưng có thể khác về cập nhật bảo mật, chứng chỉ CA, crypto provider, font hoặc hỗ trợ nền tảng. Nếu sản phẩm phụ thuộc vào một vendor cụ thể, cần kiểm thử đúng vendor đó.

Kiểm tra kiến trúc JVM và hệ điều hành khi có native library:

~~~java
System.out.println(System.getProperty("os.name"));
System.out.println(System.getProperty("os.arch"));
System.out.println(System.getProperty("java.vendor"));
System.out.println(System.getProperty("java.version"));
~~~

Không để JAVA_TOOL_OPTIONS, _JAVA_OPTIONS hoặc GRADLE_OPTS tồn tại ngoài ý muốn trên self-hosted runner. Các biến này có thể thêm JVM argument mà pipeline không thể hiện trực tiếp. Khi cần, ghi lại các option không nhạy cảm để chẩn đoán và tránh in secret.

## 3. Chuẩn bị build tool và dependency

Build cần dùng cùng phiên bản công cụ và dependency đã được xác định. Nếu dependency có thể thay đổi theo thời gian, cùng commit có thể tải phiên bản khác và cho kết quả khác.

### 3.1. Dùng Gradle Wrapper hoặc Maven Wrapper

Gradle Wrapper:

~~~bash
./gradlew --version
./gradlew clean test
~~~

Maven Wrapper:

~~~bash
./mvnw --version
./mvnw -B verify
~~~

Wrapper giúp dự án kiểm soát phiên bản build tool. CI nên gọi wrapper được commit cùng source thay vì dùng một Gradle hoặc Maven cài sẵn không được pin trên runner.

Trên Windows, dùng gradlew.bat hoặc mvnw.cmd. Đảm bảo wrapper script có quyền thực thi trên runner Unix và file wrapper jar/properties cần thiết đã được commit, kiểm tra integrity theo chính sách dự án.

### 3.2. Ghim phiên bản dependency

Tránh khai báo dependency bằng version động như latest hoặc dải version quá rộng trong build kiểm thử quan trọng. Dùng version cụ thể hoặc cơ chế quản lý phiên bản tập trung.

Với Gradle, có thể dùng:

- Version catalog để quản lý version ở một nơi.
- Dependency locking để ghi nhận phiên bản được resolve.
- Dependency verification để kiểm tra checksum hoặc chữ ký theo cấu hình.
- Repository allowlist hoặc content filter để kiểm soát nguồn tải.

Với Maven, dùng version cụ thể, dependencyManagement, pluginManagement và Maven Wrapper. Maven không cung cấp cơ chế dependency lock tương đương Gradle trong core theo cùng cách; nếu cần reproducible dependency resolution, phải quản lý version, repository, plugin và checksum theo chính sách của dự án.

### 3.3. Repository và credentials

Runner có thể cần truy cập Maven Central, Gradle Plugin Portal hoặc repository nội bộ. Chuẩn bị:

- URL repository đúng môi trường.
- Proxy hoặc mirror nếu mạng tổ chức yêu cầu.
- Credential chỉ có quyền đọc artifact cần thiết.
- Chứng chỉ CA và truststore nếu repository dùng TLS nội bộ.
- Chính sách timeout/retry cho tải dependency.

Không ghi token hoặc mật khẩu trực tiếp vào build.gradle, pom.xml, command line được lưu log hoặc file được commit. Dùng secret store của CI và biến môi trường hoặc credential provider được hỗ trợ.

### 3.4. Cache dependency

Cache giúp giảm thời gian tải dependency nhưng không được trở thành nguồn sự thật duy nhất. Cache key nên phản ánh những yếu tố làm thay đổi dependency hoặc tính tương thích, chẳng hạn:

- Hệ điều hành và kiến trúc.
- JDK hoặc toolchain liên quan.
- Phiên bản Gradle/Maven wrapper.
- Lockfile, version catalog hoặc file build.
- Các file cấu hình repository/verification.

Không dùng chung cache writable giữa các job không tin cậy nếu có thể ghi đè hoặc đưa artifact độc hại vào cache. Tránh cache output build, report, test database hoặc dữ liệu runtime như thể chúng là dependency bất biến.

Một pipeline phải có thể build từ cache rỗng. Thỉnh thoảng chạy job cold-cache giúp phát hiện dependency bị thiếu, repository không truy cập được hoặc build đang dựa vào trạng thái máy cũ.

### 3.5. Offline build và dependency mirror

Không nên mặc định bật offline mode trên runner nếu dependency chưa được chuẩn bị đầy đủ. Nếu tổ chức cần build trong mạng hạn chế, hãy duy trì mirror hoặc repository proxy có kiểm soát và xác minh tất cả dependency/plugin đã có.

Cache và mirror có vai trò khác nhau: cache tăng tốc job; mirror cung cấp nguồn artifact có quản trị. Cần biết dependency được lấy từ đâu và version/checksum nào đã được sử dụng.

## 4. Biến môi trường và cấu hình runtime

Test thường đọc cấu hình từ environment variables, system properties hoặc file cấu hình. Runner cần cấp đúng giá trị trước khi process build khởi động.

### 4.1. Tách cấu hình theo môi trường

Các giá trị thường cần cấu hình:

| Nhóm | Ví dụ |
|---|---|
| Profile | test, ci, integration |
| Database | JDBC URL, schema, username |
| Messaging | Broker URL, topic/queue |
| Service endpoint | Base URL của API hoặc mock server |
| Locale/timezone | vi-VN, UTC |
| Encoding | UTF-8 |
| Feature flag | Bật/tắt chức năng trong test |
| Timeout | Connect timeout, read timeout, test deadline |
| Namespace | Run ID, worker ID, shard ID |

Không dùng cấu hình production để chạy test thông thường. Profile CI nên xác định rõ service test, dữ liệu và feature flag cần thiết.

### 4.2. Chuẩn hóa locale, timezone và encoding

Khác biệt locale có thể làm thay đổi định dạng số, ngày, dấu thập phân và sort chuỗi. Timezone mặc định có thể làm lệch ngày hoặc timestamp. Encoding mặc định khác nhau có thể làm file tiếng Việt bị lỗi.

Một cấu hình thường dùng:

~~~bash
export TZ=UTC
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Duser.timezone=UTC"
~~~

Không phải mọi image Linux đều cài locale C.UTF-8 theo cùng cách; kiểm tra locale thực tế trên runner. Trên Windows, cách thiết lập environment và locale khác Linux. Ứng dụng nên truyền timezone/locale tường minh khi đó là một phần của nghiệp vụ, thay vì phụ thuộc mặc định của host.

### 4.3. Profile và cấu hình test

Đặt profile rõ ràng, ví dụ SPRING_PROFILES_ACTIVE=ci hoặc APP_ENV=ci, theo framework dự án. Không để ứng dụng tự suy luận môi trường từ tên host hoặc một file còn sót trên runner.

Kiểm tra config đã được nạp bằng một bước smoke test không in credential. Nếu thiếu biến bắt buộc, fail sớm với tên biến hoặc cấu hình bị thiếu; tránh chờ đến khi test nghiệp vụ thất bại khó hiểu.

### 4.4. Secrets và quyền tối thiểu

Secret có thể là password database, token repository, API key sandbox hoặc credential ký artifact. Áp dụng:

- Lấy secret từ kho bí mật của CI, không commit vào repository.
- Chỉ cấp secret cho job cần dùng.
- Dùng credential ngắn hạn hoặc OIDC khi dịch vụ hỗ trợ.
- Không truyền secret qua argument có thể xuất hiện trong process list.
- Không echo environment hoặc dump toàn bộ config vào log.
- Che/redact secret trong exception và report.
- Xoay vòng credential và thu hồi sau khi không còn cần.
- Không cấp secret production cho job chạy mã không tin cậy.

Pull request từ fork hoặc mã nguồn chưa được tin cậy cần chạy trong chế độ không có secret nhạy cảm. Nếu cần kiểm thử tích hợp có credential, dùng quy trình phê duyệt hoặc môi trường sandbox với quyền giới hạn.

### 4.5. Không để biến môi trường ngầm chi phối test

Các biến như HOME, PATH, JAVA_HOME, HTTP_PROXY, HTTPS_PROXY, NO_PROXY, GRADLE_USER_HOME và TMPDIR có thể ảnh hưởng build. Trên Windows có các biến và quy tắc đường dẫn khác.

Khi điều tra lỗi, ghi lại những giá trị không nhạy cảm có ảnh hưởng. Không in tất cả environment variables vì có thể chứa token, password hoặc thông tin nội bộ.

## 5. Khởi động service phụ thuộc

Integration test có thể cần database, Redis, Kafka, RabbitMQ, Elasticsearch, mock server hoặc một service nội bộ. Chỉ khởi động container chưa đủ; test phải chờ service thực sự sẵn sàng nhận kết nối.

### 5.1. Pin image và cấu hình service

Khai báo version cụ thể cho service image, ví dụ PostgreSQL 16.x hoặc Redis 7.x theo version dự án đã kiểm thử. Tránh dùng tag latest trong pipeline cần tái lập vì image có thể thay đổi nội dung.

Chuẩn bị:

- Image và version.
- Port và network alias.
- Environment variables khởi tạo.
- Volume nếu cần dữ liệu.
- Health check hoặc readiness probe.
- Giới hạn CPU/memory.
- Chính sách cleanup sau job.

Nếu test chạy trong job container, hostname truy cập service container có thể là service alias thay vì localhost. Nếu test chạy trực tiếp trên runner host, port publish có thể cho phép truy cập qua localhost. Kiểm tra network mode của nền tảng CI.

### 5.2. Readiness thay vì sleep cố định

Không dùng sleep 10 giây như cách duy nhất để chờ database. Máy nhanh sẽ chờ thừa; máy chậm vẫn có thể chưa sẵn sàng.

Dùng health check hoặc lệnh kiểm tra giao thức:

~~~bash
until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER"; do
  sleep 1
done
~~~

Lệnh trên chờ PostgreSQL chấp nhận kết nối. Sau đó vẫn cần xác minh database/schema, credentials và migration đã sẵn sàng.

Health check nên có timeout tổng thể. Nếu quá hạn, job fail và lưu log service để biết nguyên nhân.

### 5.3. Migration và schema

Database service có thể đã nhận kết nối nhưng schema chưa được tạo. Pipeline nên:

1. Khởi động database.
2. Chờ readiness.
3. Tạo database/schema hoặc namespace riêng.
4. Chạy migration bằng đúng version của ứng dụng.
5. Nạp fixture cần thiết.
6. Chạy test.
7. Thu thập bằng chứng.
8. Cleanup namespace hoặc loại bỏ container.

Nếu test xác minh chính migration, không chạy migration trước theo cách làm mất khả năng kiểm tra trạng thái ban đầu. Hãy tạo database trống riêng cho migration test.

### 5.4. Service container và Testcontainers

Có thể dùng service container do nền tảng CI cung cấp hoặc khởi tạo phụ thuộc bằng Testcontainers. Service container phù hợp khi pipeline quản lý rõ vòng đời và network. Testcontainers hữu ích khi test tự mô tả version/image và vòng đời service gần với test suite.

Nếu dùng Testcontainers, runner cần Docker daemon hoặc runtime tương thích, quyền truy cập socket và network phù hợp. Self-hosted runner phải cleanup container/volume sau job và tránh chia sẻ Docker daemon không an toàn giữa job không tin cậy.

Không khởi tạo hai database dùng chung một tên hoặc một port cố định khi test chạy song song. Dùng port động, container riêng hoặc namespace riêng.

### 5.5. Dịch vụ ngoài container

Nếu test gọi sandbox hoặc dịch vụ staging, kiểm tra endpoint, DNS, firewall, certificate, rate limit và quota trước khi chạy. Dịch vụ ngoài có thể bị gián đoạn hoặc dữ liệu thay đổi ngoài quyền kiểm soát của runner.

Test cần phân biệt lỗi sản phẩm với lỗi phụ thuộc môi trường. Ghi nhận endpoint logic, request ID và lỗi kết nối nhưng không log secret hoặc payload nhạy cảm.

## 6. Chuẩn bị test data

Dữ liệu test quyết định test đang xác minh tình huống nào. Một runner sạch nhưng dùng dữ liệu ngẫu nhiên, dùng chung hoặc phụ thuộc dữ liệu còn sót vẫn có thể tạo kết quả không ổn định.

### 6.1. Fixture xác định

Fixture nên:

- Có cấu trúc và ý nghĩa nghiệp vụ rõ.
- Dùng giá trị cố định cho các trường ảnh hưởng assertion.
- Có ID hoặc namespace riêng.
- Khai báo quan hệ và constraint cần thiết.
- Được version cùng test hoặc tạo bằng script có version.
- Có thể nạp lặp lại theo quy trình idempotent hoặc reset được.

Tránh lấy ngẫu nhiên bản ghi đầu tiên trong database dùng chung hoặc dựa vào dữ liệu đã được một test khác tạo. Test phải tự tạo hoặc nạp đúng dữ liệu nó cần.

### 6.2. Seed và dữ liệu ngẫu nhiên

Ngẫu nhiên hữu ích để mở rộng coverage, nhưng phải có khả năng tái hiện. Ghi lại seed cho mỗi run và đưa seed vào log/report. Khi lỗi xảy ra, có thể chạy lại với cùng seed.

Không dùng thời gian hiện tại làm dữ liệu chuẩn nếu assertion phụ thuộc timestamp. Inject Clock hoặc cố định timestamp. Nếu cần ID ngẫu nhiên, lưu ID đó trong bằng chứng và đảm bảo không xung đột.

### 6.3. Namespace theo run, worker và shard

Khi nhiều job hoặc shard dùng chung database, đặt namespace theo run ID và worker/shard ID:

~~~text
ci_<run-id>_<shard-id>
~~~

Namespace có thể là database, schema, tenant, prefix key, queue hoặc thư mục. Đảm bảo tên đáp ứng giới hạn ký tự của dịch vụ và không chứa dữ liệu nhạy cảm.

Mỗi test nên dùng ID riêng trong namespace của mình. Tránh cleanup toàn bộ bảng hoặc xóa mọi record có status=test nếu môi trường được nhiều job dùng chung.

### 6.4. Nạp dữ liệu theo đúng thứ tự

Fixture cần tuân thủ foreign key và quan hệ domain. Thường tạo dữ liệu cha trước con; khi cleanup thì xóa con trước cha hoặc dùng transaction/cascade theo chính sách.

Nếu dữ liệu cần được sắp xếp, khai báo thứ tự trong fixture hoặc truy vấn. Không dựa vào thứ tự insert hoặc thứ tự database trả về.

### 6.5. Dữ liệu nhạy cảm

Không sao chép dữ liệu production có thông tin cá nhân hoặc bí mật vào runner chỉ để làm test thuận tiện. Dùng dữ liệu tổng hợp, đã ẩn danh hoặc được biến đổi theo chính sách tổ chức. Kiểm tra artifact và log không vô tình chứa dữ liệu nhạy cảm.

Nếu cần kiểm thử dữ liệu lớn, tạo dataset tổng hợp có quy mô và phân phối phù hợp. Ghi lại version hoặc seed để tái lập.

### 6.6. Cleanup và dữ liệu tồn dư

Cleanup phải giới hạn vào tài nguyên thuộc run hiện tại. Dùng namespace và owner tag để tránh xóa nhầm dữ liệu của job khác. Với self-hosted runner, cần tác vụ dọn dữ liệu hết hạn ngay cả khi job bị hủy đột ngột.

Không dựa duy nhất vào teardown của test vì process có thể bị kill trước khi teardown chạy. Có thể dùng TTL, scheduled cleanup hoặc job thu gom orphan resource.

## 7. Workspace, filesystem và quyền truy cập

Build và test ghi file vào workspace, thư mục tạm, Gradle cache, Maven local repository, report và artifact staging. Khác biệt filesystem có thể làm test pass ở máy này nhưng fail ở máy khác.

Kiểm tra:

- Runner có đủ dung lượng đĩa và inode không?
- User chạy job có quyền đọc/ghi đúng thư mục không?
- Path có khoảng trắng hoặc ký tự Unicode không?
- Có giả định phân biệt chữ hoa/thường không?
- Script có giả định dấu phân cách Windows hay Unix không?
- File có line ending CRLF hay LF?
- Symlink có được hỗ trợ và có theo đúng chính sách không?
- Temp directory có được tạo riêng cho job không?

Không hard-code đường dẫn máy cá nhân. Dùng workspace path, temp directory và biến CI được nền tảng cung cấp.

### 7.1. Quyền file và script

Trên Linux/macOS, script có thể cần executable bit. Trên Windows, lệnh và quoting có quy tắc khác. Pipeline nên gọi wrapper hoặc script phù hợp với shell đang chạy.

Không giả định lệnh shell Unix chạy được trong PowerShell. Nếu dự án hỗ trợ nhiều OS, tách script theo nền tảng hoặc dùng công cụ cross-platform.

### 7.2. Workspace sạch

Với runner persistent, checkout sạch không nhất thiết xóa file ngoài repository. Nên tạo workspace riêng cho job hoặc xóa đúng thư mục build/temp thuộc job trước khi chạy. Không xóa path chung khi job khác có thể đang dùng.

Không xóa toàn bộ Gradle/Maven cache để làm sạch mỗi job nếu không cần; cache dependency có thể được giữ theo chính sách. Phân biệt cache tải dependency với output build và dữ liệu runtime.

## 8. Network, proxy và chứng chỉ

Runner có thể cần truy cập repository, registry container, database, API sandbox hoặc service nội bộ. Lỗi DNS, proxy, TLS và firewall thường bị nhầm thành lỗi test.

Trước khi chạy suite:

- Kiểm tra DNS resolve cho host cần thiết.
- Kiểm tra route và firewall từ đúng network namespace của job.
- Cấu hình HTTP_PROXY/HTTPS_PROXY/NO_PROXY theo môi trường.
- Cài CA certificate nội bộ theo chính sách.
- Xác minh thời gian hệ thống để TLS certificate validation hoạt động.
- Kiểm tra rate limit và quota của repository/API.
- Đặt timeout rõ ràng cho kết nối và response.

Không tắt TLS verification để làm pipeline pass. Nếu truststore thiếu CA, hãy cài CA hợp lệ hoặc cấu hình truststore riêng cho job.

Nếu service container chỉ truy cập được trong network của job, không kiểm tra endpoint từ host khác rồi kết luận test runner có thể kết nối.

## 9. Chạy smoke check trước test suite

Một số kiểm tra ngắn giúp fail sớm nếu runner thiếu điều kiện:

1. In version OS, architecture và JDK không nhạy cảm.
2. Xác nhận wrapper và build tool chạy được.
3. Resolve dependency hoặc chạy compile task.
4. Xác minh environment profile đã được nạp.
5. Chờ service health check.
6. Thử kết nối database và xác nhận schema.
7. Tạo rồi xóa một file trong workspace/temp.
8. Kiểm tra test data namespace có quyền truy cập.

Ví dụ lệnh cho Java/Gradle:

~~~bash
java -version
./gradlew --version
./gradlew clean testClasses
~~~

Smoke check nên đủ nhanh và không tạo side effect khó cleanup. Nếu kiểm tra database, dùng namespace tạm và xóa đúng namespace đó.

## 10. Ví dụ pipeline CI cho Java và Gradle

Ví dụ sau minh họa một job GitHub Actions dùng Ubuntu, JDK 21, Gradle Wrapper và PostgreSQL service container. Đây là mẫu tham khảo; tên secret, biến, test task và version cần điều chỉnh theo dự án. Không nên sao chép nguyên mẫu nếu dự án dùng runner, database hoặc JDK khác.

~~~yaml
name: Java tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-24.04
    timeout-minutes: 25

    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: app_test
          POSTGRES_USER: test_user
          POSTGRES_PASSWORD: test_password
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U test_user -d app_test"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 12

    env:
      SPRING_PROFILES_ACTIVE: ci
      DB_HOST: localhost
      DB_PORT: 5432
      DB_NAME: app_test
      DB_USER: test_user
      DB_PASSWORD: test_password
      TZ: UTC
      LANG: C.UTF-8

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Verify toolchain
        run: |
          java -version
          ./gradlew --version

      - name: Compile test sources
        run: ./gradlew clean testClasses

      - name: Run tests
        run: ./gradlew test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
          if-no-files-found: warn
~~~

Trong ví dụ, credential PostgreSQL chỉ dùng cho service test tạm thời. Với môi trường dùng chung hoặc có dữ liệu quan trọng, hãy dùng secret store và quyền tối thiểu. Pin action theo commit SHA nếu chính sách supply chain của tổ chức yêu cầu. Cần kiểm tra tương thích version action và runner image khi nâng cấp.

### 10.1. Job chạy trong container

Nếu job chạy trong container, service container thường được truy cập bằng hostname alias do nền tảng cung cấp thay vì localhost. JDK, CA certificate, locale, shell và công cụ build phải có trong image của job.

Nên build một runner image có version rõ ràng, cập nhật có kiểm soát và được kiểm thử trước khi sử dụng. Tránh cài một loạt package latest trong mỗi job nếu version đó ảnh hưởng kết quả.

### 10.2. Ma trận JDK

Nếu dự án hỗ trợ nhiều JDK, có thể dùng matrix để chạy cùng bộ test trên các version mục tiêu. Phân biệt job chính dùng version chuẩn với compatibility job. Đảm bảo dependency, Gradle/Maven và plugin tương thích toàn bộ ma trận.

## 11. Thu thập report và artifact

Runner nên lưu bằng chứng đủ để nhóm hiểu test đã chạy với cấu hình nào và thất bại ở đâu.

Artifact thường gồm:

- JUnit XML hoặc report tương đương.
- Log build và log test.
- Screenshot, video hoặc browser trace cho UI test.
- Container/service logs khi health check hoặc integration test thất bại.
- Danh sách version JDK, build tool và service.
- Test seed, run ID, shard ID và namespace.
- SQL migration version hoặc schema version nếu liên quan.
- Manifest fixture hoặc danh sách file đầu vào.

Chỉ upload artifact cần thiết. Áp dụng retention phù hợp và loại bỏ secret, token, password, dữ liệu cá nhân hoặc payload nhạy cảm trước khi lưu.

### 11.1. Upload ngay cả khi test fail

Nếu bước upload chỉ chạy khi job thành công, bằng chứng của lần fail quan trọng nhất có thể bị mất. Cấu hình upload theo điều kiện always hoặc tương đương của nền tảng, nhưng chỉ upload file thực sự được tạo và kiểm tra nội dung nhạy cảm.

### 11.2. Phân biệt cache và artifact

Cache dùng để tăng tốc lần chạy sau, thường dành cho dependency hoặc dữ liệu có thể tái tạo. Artifact là đầu ra của một run, chẳng hạn report, log, screenshot hoặc binary cần xem lại/chuyển sang job khác.

Không dùng cache làm nơi lưu bằng chứng kiểm thử. Cache có thể bị ghi đè, hết hạn hoặc không gắn rõ với run cụ thể.

## 12. Kiểm soát khác biệt giữa local và CI

Khi test pass local nhưng fail CI, so sánh môi trường theo từng lớp thay vì thay đổi nhiều cấu hình cùng lúc.

| Lớp | Kiểm tra |
|---|---|
| Source | Commit, submodule, generated source và line ending |
| Runner | OS image, architecture, user, shell |
| JDK | Version, vendor, JAVA_HOME, toolchain và JVM options |
| Build | Wrapper version, plugin version, task graph |
| Dependency | Resolved version, repository, checksum và cache |
| Environment | Profile, locale, timezone, encoding, env vars |
| Services | Image/version, readiness, network, credentials |
| Data | Fixture version, seed, namespace, migration |
| Concurrency | Parallelism, fork count, shared resource |
| Filesystem | Path, permission, case sensitivity, temp dir |

Thu thập dữ liệu so sánh từ cả hai môi trường. Tránh chỉ tăng timeout hoặc tắt parallelism ngay lập tức nếu chưa biết nguyên nhân; các thay đổi đó có thể giúp khoanh vùng nhưng không nên trở thành cách sửa cuối cùng nếu lỗi gốc vẫn tồn tại.

## 13. Những sai lầm thường gặp

- **Dùng JDK mặc định trên runner:** version có thể đổi khi image được cập nhật.
- **Chỉ kiểm tra java -version:** JVM chạy Gradle có thể khác toolchain dùng để compile/test.
- **Không dùng wrapper:** build phụ thuộc version công cụ cài sẵn trên host.
- **Dùng dependency version động:** cùng commit có thể resolve dependency khác theo thời gian.
- **Coi cache là nguồn sự thật:** build không chạy được từ cache rỗng.
- **Đưa credential vào file build hoặc log:** secret có thể bị lộ qua repository hoặc artifact.
- **Khởi động service rồi sleep cố định:** service có thể chưa sẵn sàng hoặc job chờ thừa.
- **Dùng tag image latest:** service version thay đổi ngoài kiểm soát.
- **Dùng chung database/schema giữa job:** cleanup hoặc fixture của job này ảnh hưởng job khác.
- **Nạp dữ liệu production không kiểm soát:** có thể lộ dữ liệu cá nhân và tạo rủi ro bảo mật.
- **Dựa vào dữ liệu còn sót trên self-hosted runner:** kết quả phụ thuộc job trước.
- **Không cô lập namespace theo run/shard:** test chạy song song ghi đè dữ liệu.
- **Cleanup toàn bộ tài nguyên chung:** một job có thể xóa dữ liệu job khác.
- **Tắt TLS verification:** che lỗi chứng chỉ và làm yếu bảo mật.
- **Upload artifact chỉ khi pass:** mất bằng chứng của lần chạy thất bại.
- **In toàn bộ environment:** log có thể chứa secret.
- **Không pin runner image hoặc không có lịch cập nhật:** môi trường drift hoặc chậm vá bảo mật.
- **Chỉ thử warm cache:** không phát hiện dependency bị thiếu khi dựng môi trường mới.

## Checklist chuẩn bị runner

- [ ] Runner OS, image, architecture và loại hosted/self-hosted được xác định.
- [ ] Runner có vòng đời và quy trình cleanup phù hợp.
- [ ] JDK version/vendor/architecture được chọn theo yêu cầu dự án.
- [ ] JAVA_HOME, PATH và Gradle/Maven JVM được xác minh.
- [ ] Java toolchain cho compile/test được khai báo và kiểm tra.
- [ ] Gradle Wrapper hoặc Maven Wrapper được dùng.
- [ ] Dependency và plugin dùng version có thể tái lập.
- [ ] Locking/verification hoặc chính sách version Maven được áp dụng phù hợp.
- [ ] Repository, proxy, CA certificate và credentials được cấu hình.
- [ ] Cache key phản ánh OS, JDK, wrapper và dependency definition.
- [ ] Build có thể chạy từ cache rỗng.
- [ ] Profile, locale, timezone và encoding được đặt rõ.
- [ ] Secret lấy từ kho CI, quyền tối thiểu và không xuất hiện trong log.
- [ ] Service image được pin và có readiness/health check.
- [ ] Database schema và migration được tạo theo từng run/worker.
- [ ] Fixture xác định, seed và namespace được ghi nhận.
- [ ] Test data không dùng chung ngoài phạm vi cho phép.
- [ ] Cleanup chỉ xóa tài nguyên của run hiện tại và có xử lý orphan.
- [ ] Workspace, temp path, permission và dung lượng đĩa được kiểm tra.
- [ ] Network, DNS, proxy, TLS và quota được xác minh.
- [ ] Smoke check chạy trước test suite.
- [ ] Test report, log và artifact được upload kể cả khi fail.
- [ ] Artifact được lọc secret/dữ liệu nhạy cảm và có retention phù hợp.
- [ ] CI ghi nhận version môi trường đủ để truy vết.

## Kết luận

Chuẩn bị runner là một phần của thiết kế kiểm thử có thể tái lập. Cố định JDK và build tool, quản lý dependency có kiểm chứng, cấp cấu hình và secret đúng phạm vi, khởi động service bằng readiness check, tạo fixture riêng và kiểm soát workspace giúp cùng một commit chạy nhất quán trên các runner. Với self-hosted runner, cần đặc biệt chú ý trạng thái tồn dư và cleanup; với runner container, phải xác minh JDK, network và service hostname trong đúng namespace. Cuối cùng, lưu version môi trường, seed, report và log đã lọc dữ liệu nhạy cảm để mỗi kết quả CI có thể giải thích và truy vết.
