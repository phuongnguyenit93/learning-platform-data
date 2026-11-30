# Loại trừ ảnh hưởng của mavenLocal và cache cũ khi thử nghiệm

Một release có thể đã được công bố lên Maven Central nhưng bài kiểm thử consumer vẫn chạy thành công vì máy developer đã cài cùng GAV vào Maven local repository từ trước. Trường hợp khác, consumer dùng một JAR cũ trong Gradle dependency cache, nên kết quả không phản ánh đúng artifact vừa phát hành.

Ví dụ, nhóm công bố `com.example:order-client:2.1.0` nhưng trước đó đã chạy `mvn install` cho cùng tọa độ trên máy. Khi thử consumer, Maven tìm thấy file trong `~/.m2/repository` và build thành công ngay cả khi Central chưa có artifact hoặc POM trên Central còn sai. Với Gradle, khai báo `mavenLocal()` có thể khiến build lấy file từ local Maven repository.

Để xác nhận một release thực sự dùng được với consumer, cần tạo phép thử độc lập: **consumer project nằm ngoài reactor publisher, chỉ khai báo repository dự định sử dụng, dùng local repository/cache mới và tải GAV từ nguồn public**. Bài này giải thích cách cô lập Maven local, Gradle dependency cache và các cache build để kết quả kiểm chứng có ý nghĩa.

## 1. Vì sao thử nghiệm trên máy developer có thể cho kết quả sai?

Khi build thư viện, developer thường cài artifact vào máy để thử dự án khác:

- Maven dùng `mvn install` để ghi JAR, POM và attached artifacts vào local Maven repository.
- Gradle dùng `publishToMavenLocal` để ghi publication vào local Maven repository.
- Gradle lưu metadata và artifact dependency đã resolve trong Gradle User Home.
- CI có thể khôi phục cache từ lần chạy trước.
- Build tool có thể dùng mirror hoặc repository nội bộ thay cho Maven Central.

Những cơ chế này tăng tốc build và hỗ trợ phát triển nhiều module, nhưng có thể che giấu lỗi phát hành nếu dùng chúng để kiểm tra public release.

### 1.1. Bốn nguồn dữ liệu cần phân biệt

| Nguồn | Vị trí mặc định / ví dụ | Nội dung |
|---|---|---|
| Maven local repository | `~/.m2/repository` | Artifact Maven đã tải hoặc được `install`/`publishToMavenLocal` cài vào |
| Gradle dependency cache | `~/.gradle/caches/modules-2` | Artifact, POM/Ivy metadata và kết quả dependency resolution |
| Gradle build cache | `~/.gradle/caches/build-cache-1` hoặc remote cache | Output task được cache để tránh chạy lại |
| Project build output | `target/` hoặc `build/` | Output của lần build trong workspace hiện tại |

Đây là các vùng lưu trữ khác nhau. Xóa `target/` hoặc chạy `mvn clean` không xóa Maven local repository. Chạy `gradlew clean` không xóa Gradle dependency cache. Tắt build cache cũng không xóa dependency đã tải.

### 1.2. Hai câu hỏi phải trả lời khi kiểm chứng release

1. **Artifact được lấy từ đâu?** Local Maven, Gradle cache, mirror công ty hay Maven Central?
2. **Build có thực sự cần tải lại dữ liệu không?** Hay build chỉ tái sử dụng artifact và metadata đã có?

Nếu không trả lời được hai câu hỏi này, kết quả BUILD SUCCESS chưa đủ chứng minh release public đã hoạt động.

## 2. Maven local repository chứa cả cache và artifact cài thủ công

Maven local repository mặc định là:

~~~text
~/.m2/repository
~~~

Trên Windows, vị trí mặc định thường là:

~~~text
C:\Users\<user>\.m2\repository
~~~

Đường dẫn có thể được thay đổi trong settings.xml qua phần localRepository. Local repository chứa cả dependency tải từ remote lẫn artifact được cài bằng `mvn install` hoặc `mvn install:install-file`.

Ví dụ sau khi chạy trong project publisher:

~~~bash
mvn clean install
~~~

Maven ghi artifact của project vào local repository. Một consumer chạy trên cùng máy có thể resolve GAV đó mà không cần artifact đã có trên Central.

### 2.1. `mvn clean` không làm sạch Maven local repository

`mvn clean` gọi Clean Plugin để xóa output build của project, thường là `target/`. Nó không xóa những artifact trong `~/.m2/repository`.

Tương tự, lệnh:

~~~bash
mvn -U clean verify
~~~

yêu cầu Maven kiểm tra các bản release/snapshot được cập nhật trên remote repository theo chính sách của Maven, nhưng không phải lệnh xóa local repository và không bảo đảm bỏ qua một release đã được cài tại chỗ.

Nếu cần xác minh release từ Central, hãy dùng local repository mới và không chạy `mvn install` publisher trước consumer test.

### 2.2. Kiểm tra local repository thực tế

Có thể xem cấu hình Maven hiệu lực:

~~~bash
mvn help:effective-settings
~~~

Tìm phần localRepository để biết vị trí local repo và xem các mirror/profile đang hoạt động. Không chia sẻ nguyên output công khai nếu settings có thông tin nhạy cảm.

Maven có thể lấy cấu hình từ user settings và global settings. Một mirror có `mirrorOf=*` có thể chuyển request Maven Central qua repository manager nội bộ. Điều đó phù hợp với build doanh nghiệp, nhưng nếu mục tiêu là chứng minh artifact đã truy cập được từ Central public, cần kiểm tra endpoint cuối cùng mà consumer thực sự sử dụng.

## 3. Gradle mavenLocal có thể làm lộ kết quả từ máy local

Trong Gradle, khai báo:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

cho phép Gradle tìm dependency trong local Maven repository. Nếu cùng GAV đã được cài bằng Maven hoặc `publishToMavenLocal`, consumer có thể resolve bản local.

Gradle xét các repository theo cấu hình và lưu nguồn repository đã resolve cho module. Vì vậy, repository order có thể ảnh hưởng đến nơi Gradle lấy metadata/artifact. Không nên dựa vào việc “đã khai báo mavenCentral ở dưới” để khẳng định consumer đã tải từ Central.

### 3.1. Vì sao Gradle khuyến nghị hạn chế mavenLocal?

Local Maven repository có thể bị thay đổi trực tiếp bởi nhiều build và người dùng. Nó có thể chứa:

- JAR mới nhưng POM cũ hoặc ngược lại;
- artifact thiếu sources/Javadoc;
- version release được cài thủ công;
- artifact chưa từng được công bố;
- file khác nội dung so với GAV cùng tên ở remote.

Gradle cũng lưu ý rằng local Maven repository không có độ tin cậy và khả năng tái lập như một repository remote được quản lý. Nếu cần chia sẻ artifact giữa các project, nên ưu tiên repository nội bộ hoặc composite build; chỉ dùng `mavenLocal()` cho workflow phát triển local có giới hạn.

### 3.2. Gradle có thể tái sử dụng file trong Maven local ngay cả khi không khai báo mavenLocal

Một chi tiết dễ bỏ qua: Gradle có thể tái sử dụng artifact đã được Maven tải vào local repository như một nguồn cache nếu nội dung khớp checksum mà remote repository cung cấp. Vì vậy, bỏ `mavenLocal()` khỏi repositories là bước quan trọng, nhưng consumer test cuối cùng vẫn nên dùng môi trường/cache cô lập.

Gradle xác định vị trí Maven local theo thứ tự ưu tiên gồm system property `maven.repo.local`, localRepository trong Maven settings và đường dẫn mặc định. Có thể trỏ thuộc tính này tới một thư mục riêng trong phép thử để tránh tham chiếu local repository quen dùng của developer.

## 4. Tạo consumer Maven với local repository mới

Consumer verification phải nằm trong một project Maven độc lập, không nằm trong reactor của thư viện publisher. POM consumer chỉ khai báo GAV cần thử và không khai báo file repository hoặc đường dẫn local tới artifact publisher.

Ví dụ dependency:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Trong một consumer test public đơn giản, Maven Central là repository mặc định; không cần khai báo thêm repository riêng nếu không có yêu cầu khác.

### 4.1. Dùng local repository tạm thời

Trên Linux/macOS:

~~~bash
mvn -Dmaven.repo.local=/tmp/m2-central-check clean verify
~~~

Trên Windows PowerShell:

~~~powershell
mvn "-Dmaven.repo.local=$env:TEMP\m2-central-check" clean verify
~~~

Đường dẫn phải là thư mục mới hoặc rỗng. Nếu thư mục đã tồn tại từ lần test trước, dùng một đường dẫn mới hoặc xóa đúng thư mục thử nghiệm trước khi chạy lại.

Có thể thêm `-U` để Maven kiểm tra cập nhật trên remote repository:

~~~bash
mvn -U -Dmaven.repo.local=/tmp/m2-central-check clean verify
~~~

Tác dụng chính đến từ local repository rỗng. `-U` không thay thế việc cô lập cache và không phải cách xóa artifact đã cài ở local repo cũ.

### 4.2. Không dùng offline mode để xác nhận Central

`mvn -o` yêu cầu Maven chạy offline và chỉ dùng dữ liệu local có sẵn. Build offline có thể hữu ích khi không có mạng hoặc kiểm tra khả năng dùng cache, nhưng không thể chứng minh GAV đã được công bố và tải được từ Maven Central.

Consumer verification public cần kết nối mạng và một local repository sạch.

### 4.3. Kiểm tra mirror và profile của Maven

Nếu local repo rỗng nhưng consumer vẫn resolve từ một nguồn không mong muốn, kiểm tra:

- settings.xml ở user home và Maven installation;
- mirrors và mirrorOf;
- profile bổ sung repository;
- repository khai báo trong POM cha hoặc POM consumer;
- proxy hoặc repository manager của môi trường CI.

Khi cần kiểm tra Central trực tiếp, dùng runner/môi trường thử nghiệm không tự động thay Central bằng mirror nội bộ. Nếu tổ chức bắt buộc đi qua proxy, ghi nhận rõ đây là kiểm chứng qua mirror và xác minh mirror đồng bộ đúng nội dung Central.

## 5. Tạo consumer Gradle không phụ thuộc Maven local

Consumer Gradle public nên chỉ khai báo Maven Central:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

Không thêm `mavenLocal()`, flatDir, thư mục libs hoặc repository local chứa artifact publisher trong bài kiểm chứng public.

Dependency:

~~~kotlin
dependencies {
    implementation("com.example:order-client:2.1.0")
}
~~~

Nếu dự án dùng dependencyResolutionManagement trong settings.gradle.kts, kiểm tra repositories tại đó nữa. Một init script trong Gradle User Home cũng có thể bổ sung hoặc thay đổi repository; môi trường Gradle cô lập giúp phát hiện cấu hình ẩn này.

### 5.1. Dùng Gradle User Home mới

Trên Linux/macOS:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew --no-daemon --refresh-dependencies clean check
~~~

Trên Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$env:TEMP\gradle-central-check"
.\gradlew.bat --no-daemon --refresh-dependencies clean check
~~~

Gradle User Home mới tạo cache dependency và cấu hình người dùng độc lập. Wrapper distribution cũng có thể phải tải lại. Nếu môi trường doanh nghiệp cần proxy hoặc chứng thư CA, cấu hình chúng trong runner thử nghiệm mà không thêm repository thay thế ngoài ý muốn.

### 5.2. Cô lập cả Maven local nếu build còn có mavenLocal

Phép thử public nên bỏ `mavenLocal()`. Nếu cần chạy một test có khai báo mavenLocal để kiểm tra hành vi local, hãy trỏ nó tới thư mục Maven local tạm thời:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew -Dmaven.repo.local=/tmp/m2-gradle-check --no-daemon --refresh-dependencies clean check
~~~

Trên PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$env:TEMP\gradle-central-check"
.\gradlew.bat "-Dmaven.repo.local=$env:TEMP\m2-gradle-check" --no-daemon --refresh-dependencies clean check
~~~

Đây là biện pháp cô lập bổ sung. Nếu consumer project vẫn khai báo `mavenLocal()`, Gradle sẽ tìm trong local repository tạm đó; vì vậy hãy xác nhận nó rỗng và không chạy `publishToMavenLocal` vào đó trước consumer test.

## 6. Hiểu đúng các lệnh refresh và clean cache

Các lệnh thường được dùng để “làm mới” có tác dụng khác nhau:

| Lệnh/cơ chế | Tác dụng | Không bảo đảm |
|---|---|---|
| `mvn clean` | Xóa output build của project | Không xóa Maven local repository |
| `mvn -U` | Buộc Maven kiểm tra bản cập nhật trên remote theo chính sách | Không xóa artifact release đã cài trong local repo |
| `-Dmaven.repo.local=...` | Chuyển Maven local repository sang đường dẫn khác | Không tự bỏ qua mirror/repository cấu hình |
| `./gradlew clean` | Xóa output build của project | Không xóa Gradle dependency cache |
| `--refresh-dependencies` | Buộc Gradle resolve lại dependency metadata/artifact | Không có nghĩa luôn tải lại mọi file |
| `--no-build-cache` | Không dùng Gradle task output build cache cho lần chạy đó | Không xóa dependency cache |
| `--rerun-tasks` | Buộc task chạy lại thay vì up-to-date | Không làm mới dependency repository |
| `--offline` | Chỉ dùng dependency đã cache | Không kiểm chứng remote release |

### 6.1. `--refresh-dependencies` không đồng nghĩa tải lại mọi JAR

Khi dùng `--refresh-dependencies`, Gradle bỏ qua trạng thái cache resolution cũ và kiểm tra repository lại. Nếu checksum remote cho thấy artifact không thay đổi, Gradle có thể giữ lại file đã tải thay vì tải lại toàn bộ.

Đây là tối ưu có chủ đích. Vì thế, nếu mục tiêu là loại bỏ mọi ảnh hưởng của Gradle User Home cũ, hãy dùng `GRADLE_USER_HOME` mới. `--refresh-dependencies` hữu ích như một lớp bổ sung, không phải phương án thay thế cache sạch.

### 6.2. Build cache không phải dependency cache

Gradle build cache lưu output task để tái sử dụng. Dependency cache lưu artifact và metadata đã resolve. Tắt build cache không làm mới các dependency đã tải; xóa dependency cache không nhất thiết xóa output task ở nơi khác.

Khi cần một consumer test đáng tin cậy, dùng workspace riêng, Gradle User Home riêng và local Maven repository riêng. Không cần xóa cache mặc định của developer.

## 7. Kiểm tra repository thực sự được dùng

Trước khi chạy build, đọc repository declarations từ:

- pom.xml và POM cha;
- Maven settings.xml, mirror và active profiles;
- settings.gradle(.kts) và build.gradle(.kts);
- convention plugins và init scripts;
- cấu hình repository manager hoặc proxy trong CI.

Với Gradle, lệnh sau giúp xem dependency tree:

~~~bash
./gradlew dependencies
~~~

Để xem vì sao một dependency cụ thể được chọn:

~~~bash
./gradlew dependencyInsight --dependency order-client --configuration runtimeClasspath
~~~

Với Maven:

~~~bash
mvn dependency:tree
~~~

Những lệnh này cho biết dependency graph và version được chọn. Chúng không tự chứng minh artifact đến từ Central; cần kết hợp với repository configuration và cache isolation.

### 7.1. Kiểm tra trực tiếp đường dẫn artifact trên Central

GAV com.example:order-client:2.1.0 có đường dẫn Maven layout:

~~~text
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.jar
~~~

Có thể kiểm tra HTTP response bằng:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom
curl -fI https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.jar
~~~

Đổi com.example, artifactId và version theo GAV thật. HTTP thành công chỉ xác nhận endpoint trả file; consumer build vẫn cần kiểm tra POM, dependency bắc cầu và khả năng sử dụng artifact.

## 8. Xác minh nội dung artifact đã tải

Sau khi consumer tải được release, xác nhận nội dung đúng với bản đã duyệt.

### 8.1. Kiểm tra POM và dependency graph

- groupId, artifactId, version khớp GAV công bố.
- Dependency runtime/compile đúng và không trỏ tới repository nội bộ ngoài dự kiến.
- Parent POM và BOM có thể resolve từ repository public.
- Không còn SNAPSHOT, systemPath, file: repository hoặc placeholder chưa thay.
- Scope, optional và exclusion phản ánh đúng contract của thư viện.

Với Maven, xem POM đã resolve và dependency tree. Với Gradle, xem dependencyInsight để biết version được chọn và đường đi dependency.

### 8.2. Kiểm tra JAR, sources và Javadoc

Consumer test nên xác nhận:

- Artifact chính có class/resource mong đợi.
- Sources JAR có source cùng revision với bytecode.
- Javadoc JAR có trang API hữu ích.
- Classifier và extension đúng với publication.
- Không có file cấu hình local, log hoặc secret.

Nếu kiểm tra trực tiếp, có thể tải file từ Central rồi dùng `jar tf` để liệt kê nội dung archive.

### 8.3. Kiểm tra checksum và chữ ký

Nếu release cung cấp checksum, tính lại checksum từ file đã tải và đối chiếu giá trị công bố. Nếu release có chữ ký detached .asc, xác minh chữ ký bằng public key có fingerprint được lấy từ nguồn tin cậy.

Ví dụ:

~~~bash
gpg --verify order-client-2.1.0.jar.asc order-client-2.1.0.jar
gpg --verify order-client-2.1.0.pom.asc order-client-2.1.0.pom
~~~

Không chỉ kiểm tra lệnh GPG trả về thành công; cần xác minh fingerprint và danh tính khóa theo quy trình tổ chức. Checksum xác nhận byte khớp giá trị tham chiếu; chữ ký giúp xác nhận file được ký bởi khóa tương ứng.

## 9. Thiết kế consumer verification trong CI

Một release pipeline nên có một job kiểm chứng public release tách khỏi job build/publish:

~~~mermaid
flowchart TD
    A["Publish job"] --> B["Central xác nhận PUBLISHED"]
    B --> C["Consumer verification job"]
    C --> D["Workspace mới"]
    D --> E["Maven repo mới / Gradle User Home mới"]
    E --> F["Chỉ dùng Maven Central"]
    F --> G["Resolve GAV + dependency tree"]
    G --> H["Build và test consumer"]
    H --> I["Lưu kết quả release verification"]
~~~

Job này không cần token upload Central. Nó chỉ cần quyền đọc public artifact và kết nối repository public.

### 9.1. Các điều kiện nên có trong job

- Chạy trên runner mới hoặc workspace không có local artifacts từ publisher.
- Dùng local Maven repository và Gradle User Home riêng.
- Không khôi phục cache dependency cho bước kiểm chứng cuối.
- Không chạy `mvn install` hoặc `publishToMavenLocal` publisher trước consumer test.
- Không khai báo `mavenLocal()` hoặc local file repository.
- Xác nhận GAV đã được Portal công bố và có thể truy cập qua Central.
- Chạy `dependency:tree` hoặc `dependencies` để kiểm tra dependency bắc cầu.
- Chạy compile/test consumer trên Java baseline đã công bố.
- Lưu log, commit/tag, GAV, checksum và thời điểm kiểm tra.

Để tối ưu thời gian, các job CI thông thường vẫn có thể cache dependency. Chỉ job xác nhận release cuối cần môi trường độc lập để tránh cache làm sai lệch kết quả.

### 9.2. Không dùng cache publisher làm bằng chứng consumer

Nếu cùng một job vừa build thư viện vừa test consumer, artifact có thể đã tồn tại trong target, build, Maven local hoặc Gradle cache. Tách job consumer và tải source revision/consumer project độc lập giúp chứng minh artifact public thực sự có thể được dùng.

## 10. Chẩn đoán khi local test thành công nhưng public consumer thất bại

| Hiện tượng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Developer build được, runner sạch báo artifact not found | Artifact chỉ tồn tại trong mavenLocal hoặc chưa PUBLISHED | Kiểm tra Portal và URL Central theo GAV |
| Maven consumer resolve version cũ | Local repository có artifact cùng tọa độ | Dùng maven.repo.local mới |
| Gradle resolve nhầm JAR local | Có mavenLocal() hoặc repository local trong build | Loại bỏ repository local và cô lập Maven local |
| Gradle vẫn dùng dữ liệu cũ | Gradle User Home/cache cũ được restore | Dùng GRADLE_USER_HOME mới và kiểm tra cache CI |
| --refresh-dependencies vẫn không tải lại JAR | Remote checksum cho thấy file không đổi; Gradle tái sử dụng nội dung | Dùng cache mới nếu cần phép thử độc lập |
| Maven không truy cập Central trực tiếp | Mirror hoặc profile trong settings | Kiểm tra effective settings và repository endpoint |
| JAR tải được nhưng dependency bắc cầu thất bại | POM thiếu dependency hoặc phụ thuộc repository private | Kiểm tra POM public và dependency tree |
| Sources/Javadoc không tải được | Classifier chưa được publish hoặc publication thiếu attachment | Kiểm tra file classifier trên Central |
| Chữ ký không xác minh được | File tải khác file đã ký hoặc fingerprint sai | Tải lại signature/artifact và xác minh khóa tin cậy |
| Consumer test chạy offline thành công | Cache đủ dependency từ lần trước | Chạy online với local repo/cache mới |

Đừng kết luận Central bị lỗi chỉ từ một lần resolve thất bại. Trước hết kiểm tra GAV, trạng thái Portal, repository URL, network/proxy, cache và POM. Lỗi do đồng bộ sau publish có thể khác với lỗi do bundle không chứa artifact.

## 11. Những sai lầm cần tránh

- Dùng `mvn clean` rồi kết luận Maven local repository đã sạch.
- Dùng `mvn -U` như thể nó xóa artifact đã cài.
- Giữ `mavenLocal()` trong consumer test public.
- Dùng `publishToMavenLocal` ngay trước khi kiểm tra cùng GAV từ Central.
- Chỉ dùng `--refresh-dependencies` nhưng vẫn khôi phục Gradle User Home cũ.
- Nghĩ `--no-build-cache` sẽ xóa dependency cache.
- Chạy `--offline` để chứng minh release public.
- Dùng cùng một cache cho publisher build và consumer verification.
- Không kiểm tra mirror hoặc init script đang thêm repository.
- Chỉ kiểm tra HTTP 200 mà không chạy consumer build.
- Xóa toàn bộ cache mặc định của developer thay vì dùng thư mục thử nghiệm riêng.

## 12. Bài tập thực hành

Một nhóm vừa phát hành `com.example:order-client:2.1.0`. Trên máy developer, consumer Maven và Gradle đều build thành công. Trên runner mới, Maven báo không tìm thấy artifact; Gradle cũng resolve một JAR cũ.

Môi trường hiện tại có các đặc điểm:

- Developer đã chạy `mvn install` cho order-client:2.1.0.
- Consumer Gradle khai báo `mavenLocal()` trước `mavenCentral()`.
- CI khôi phục `GRADLE_USER_HOME` từ cache của build trước.
- Consumer test chạy `mvn clean verify` và `./gradlew clean check`.
- Portal đã nhận bundle nhưng nhóm chưa xác nhận trạng thái PUBLISHED.

Hãy xác định:

1. Vì sao kết quả trên máy developer không chứng minh Central đã có release?
2. Cần thay đổi lệnh Maven thế nào để dùng local repository rỗng?
3. Cần sửa repository declaration của Gradle ra sao?
4. Vì sao clean không giải quyết được hai nguồn cache?
5. `--refresh-dependencies` có luôn tải lại mọi artifact không?
6. Job consumer verification nên tách và chạy với cấu hình nào?
7. Cần kiểm tra gì sau khi Central báo PUBLISHED?

**Gợi ý:** Chờ xác nhận PUBLISHED; tạo consumer project độc lập; dùng `-Dmaven.repo.local` trỏ tới thư mục mới; chỉ khai báo `mavenCentral()`; chạy Gradle với `GRADLE_USER_HOME` mới và không restore cache cũ; kiểm tra GAV/POM/dependency/signature/checksum; chạy consumer build online trên Java baseline.

Một release chỉ được kiểm chứng khi consumer độc lập có thể resolve và sử dụng đúng GAV từ repository public. **Local Maven repository, Gradle dependency cache và build cache phục vụ các mục tiêu khác nhau; hãy cô lập từng vùng lưu trữ phù hợp, loại bỏ `mavenLocal()` khỏi public consumer và xác nhận trạng thái PUBLISHED trước khi kết luận release đã sẵn sàng.**

## Tài liệu tham khảo chính thức

- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — dependency cache, `--refresh-dependencies`, offline mode và tái sử dụng artifact.
- [Gradle — Supported Repository Types: Local Maven Repository](https://docs.gradle.org/current/userguide/supported_repository_types.html) — hành vi và giới hạn của `mavenLocal()`.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html) — Gradle User Home và các cache.
- [Gradle API — RepositoryHandler.mavenLocal](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/dsl/RepositoryHandler.html) — thứ tự xác định vị trí Maven local.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `localRepository`, mirrors, profiles và settings.
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html) — cấu hình local repository và settings.
- [Apache Maven Install Plugin](https://maven.apache.org/components/plugins/maven-install-plugin/) — cách `install` ghi artifact vào local repository.
