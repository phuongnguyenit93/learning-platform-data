# Nhận diện ảnh hưởng của cache và chế độ offline đến kết quả kiểm chứng

## 1. Vấn đề: build thành công có chứng minh Maven Central đang cung cấp artifact?

Giả sử một ứng dụng JVM dùng Gradle để tải thư viện từ Maven Central:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

Đây là ví dụ `build.gradle.kts` (Kotlin DSL) cho một dự án Java. Tọa độ GAV của thư viện là `org.slf4j:slf4j-api:2.0.16`. Khi Gradle giải quyết dependency lần đầu, nó có thể truy vấn repository, lấy metadata và tải artifact. Các lần chạy sau có thể sử dụng dữ liệu trong **cache cục bộ**.

Vì vậy, cùng một lệnh build thành công có thể phản ánh những tình huống rất khác nhau:

- Artifact vừa được tải từ repository qua mạng.
- Artifact đã được lưu trong **dependency cache** từ một lần chạy trước.
- Các task kiểm thử không được chạy lại vì Gradle đánh giá chúng là `UP-TO-DATE` hoặc lấy đầu ra từ **build cache**.
- Gradle đang chạy `--offline` nên chỉ dùng thông tin và tệp đã có cục bộ.

Những tình huống trên **không cung cấp cùng một bằng chứng**. Một build chạy offline thành công chứng minh môi trường hiện tại có đủ dữ liệu cục bộ để hoàn thành công việc; nó không tự chứng minh artifact vẫn đang có trên Maven Central hay máy khác sẽ tải được.

Trong chương **Sử dụng với Gradle**, bài này tập trung vào việc đọc đúng kết quả kiểm chứng khi tải thư viện JVM. Năng lực này cần thiết khi nhóm xác minh GAV, chuẩn bị POM, chữ ký, phát hành lên Maven Central và kiểm tra release từ CI/CD có thể được tiêu thụ bởi một môi trường độc lập.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dependency cache, build cache, kiểm tra task up-to-date và configuration cache của Gradle.
2. Giải thích cách `--offline`, `--refresh-dependencies`, `--no-build-cache` và `--rerun-tasks` tác động tới kết quả kiểm tra.
3. Nhận diện ảnh hưởng của version động, dependency thay đổi (changing module) và SNAPSHOT tới khả năng tái lập.
4. Thiết kế phép kiểm chứng release Maven Central vừa tránh kết luận sai từ cache vừa ghi nhận nguồn artifact và kết quả build.
5. Xử lý tình huống máy phát triển thành công nhưng CI hoặc một máy khác không resolve được dependency.

## 2. Các loại cache: giống tên, khác dữ liệu và tác dụng

| Cơ chế | Dữ liệu được dùng lại | Ảnh hưởng tới nhận định kiểm chứng |
| --- | --- | --- |
| **Dependency cache** | Metadata và tệp dependency đã resolve, tải từ repository | Có thể hoàn thành resolve mà không cần tải lại POM/JAR qua mạng |
| **Build cache** | Đầu ra của task có thể cache, dựa trên các input phù hợp | Task có thể báo `FROM-CACHE` mà không chạy lại phần tính toán |
| **Task up-to-date checks** | Trạng thái input/output của task trước đó | Task có thể báo `UP-TO-DATE` dù không thực thi hành động |
| **Configuration cache** | Kết quả cấu hình mô hình build của lần chạy trước | Giảm thời gian cấu hình; không chứng minh dependency từ Central vừa được tải |
| **Gradle Wrapper/distribution cache** | Phiên bản Gradle do Wrapper tải hoặc các bản phân phối được cache | Wrapper có thể khởi động sẵn mà không cần mạng; đây là lớp riêng với dependency |

**Dependency cache** thường nằm dưới `~/.gradle/caches/modules-2` trong Gradle User Home, mặc dù đường dẫn thực tế có thể khác nếu thay cấu hình Gradle User Home. Gradle duy trì metadata về repository và bản được resolve, đồng thời lưu artifact đã tải. Không nên dựa vào cấu trúc nội bộ của cache để xây dựng quy trình sản xuất vì cấu trúc có thể thay đổi theo phiên bản Gradle.

**Build cache** lưu đầu ra task; việc tắt nó không đồng nghĩa đã xóa dependency cache. Tương tự, **configuration cache** tập trung vào giai đoạn cấu hình, không phải kho chứa JAR tải từ Maven Central.

Ví dụ log khi chạy build:

~~~text
> Task :compileJava UP-TO-DATE
> Task :test FROM-CACHE
BUILD SUCCESSFUL
~~~

Đây là log giả định. Dù `BUILD SUCCESSFUL`, không thể kết luận trong lần chạy đó Gradle đã biên dịch lại, chạy test thực sự hoặc xác minh việc tải artifact mới từ Central. Cần chọn lệnh và quan sát dữ liệu đúng với **câu hỏi cần kiểm chứng**.

## 3. Cơ chế resolve dependency và vai trò của cache

Khi Gradle cần một tọa độ như `org.slf4j:slf4j-api:2.0.16`, nó xác định tập repository phù hợp, tìm metadata và artifact cần thiết rồi lưu dữ liệu sử dụng lại. Các lần chạy tiếp theo có thể tận dụng cache, tùy trạng thái metadata, loại version và lệnh được dùng.

~~~mermaid
flowchart TD
    A["build.gradle.kts khai báo GAV và repository"] --> B["Gradle dependency resolution"]
    B --> C{"Có metadata/artifact phù hợp trong cache?"}
    C -->|Có và đủ điều kiện dùng| D["Dùng dữ liệu đã cache"]
    C -->|Thiếu hoặc cần kiểm tra cập nhật| E{"Đang chạy --offline?"}
    E -->|Có| F["Dùng dữ liệu đã cache nếu đủ; thiếu thì fail"]
    E -->|Không| G["Truy vấn repository đã cấu hình"]
    G --> H["Đọc metadata, tải artifact nếu cần"]
    H --> I["Lưu cache và resolve dependency"]
    D --> J["Cung cấp dependency cho task build"]
    F --> J
    I --> J
~~~

Sơ đồ là mô hình khái quát. Thực tế Gradle còn áp dụng quy tắc ưu tiên repository, metadata, cache của module thay đổi và cache ở repository manager hoặc CDN. **Một kết quả được lấy từ cache không tự xác nhận trạng thái hiện tại của remote repository.**

### Thư viện release cố định và dependency thay đổi

Với release cố định, ví dụ `org.slf4j:slf4j-api:2.0.16`, kho phát hành như Maven Central được kỳ vọng giữ **bất biến nội dung theo GAV**. Nhờ đó Gradle có thể tận dụng artifact đã tải.

Với version động như `1.+`, Gradle phải chọn một version từ danh sách được repository cung cấp. Kết quả chọn có thể đổi khi có release mới và cache metadata hết hạn.

Với **changing module**, ví dụ một SNAPSHOT trong repository hỗ trợ snapshot, cùng version logic có thể tương ứng với bản build khác sau khi cập nhật. Gradle xử lý cả **cache của version động** và **cache module có nội dung thay đổi**; chúng là hai chính sách khác nhau.

## 4. Version động, SNAPSHOT và thời hạn cache

Ví dụ sau minh họa dependency có version động và dependency đang phát triển:

~~~kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/snapshots")
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation("com.example:stable-api:1.+")
    implementation("com.example:telemetry-core:1.5.0-SNAPSHOT") {
        isChanging = true
    }
}

configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor(10, "minutes")
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
~~~

`https://repo.example.org/snapshots` là **địa chỉ minh họa**, không phải kho được xác nhận đang hoạt động. Các tọa độ `com.example` trong ví dụ cũng chỉ dùng để giải thích cơ chế. Đây là cấu hình cho **thử nghiệm**, không phải khuyến nghị áp dụng version động hoặc SNAPSHOT vào mọi bản build production.

Hai lệnh cấu hình thời hạn có nhiệm vụ riêng:

- `cacheDynamicVersionsFor`: kiểm soát thời gian Gradle giữ kết quả **chọn version** cho một dependency động như `1.+`.
- `cacheChangingModulesFor`: kiểm soát thời gian Gradle giữ dữ liệu cho **module có nội dung thay đổi** dù version logic có thể giữ nguyên, như `1.5.0-SNAPSHOT`.

Gradle thông thường cache các kết quả này trong khoảng **24 giờ theo mặc định** nếu chưa đổi chính sách. Giá trị `10 minutes` ở ví dụ làm thời hạn kiểm tra ngắn hơn trong môi trường thử nghiệm. Tần suất thực tế còn chịu ảnh hưởng của repository manager, trạng thái metadata và những cache nằm ngoài Gradle.

### SNAPSHOT có nằm trên Maven Central không?

Maven Central phân phối **release** công khai. Một SNAPSHOT trong quá trình phát triển cần repository hỗ trợ snapshot, có thể là kho nội bộ. Vì vậy, một build `--offline` từng thành công với `1.5.0-SNAPSHOT` **không chứng minh Maven Central có SNAPSHOT đó**: Gradle có thể đang dùng cache lấy từ snapshot repository khác.

Khi mục tiêu là xác minh bản đã publish lên Maven Central, nên dùng **GAV release cụ thể**, ví dụ `com.example:telemetry-core:1.5.0` (chỉ minh họa) và thử tải ở môi trường độc lập sau khi Portal hoàn tất publish.

## 5. Chế độ offline: nó xác nhận được điều gì?

Chạy Gradle với `--offline` yêu cầu Gradle **không truy cập repository từ xa để giải quyết dependency** trong lần thực thi ấy. Gradle cố dùng metadata và artifact đã cache. Nếu thiếu dữ liệu cần thiết, quá trình resolve có thể thất bại.

~~~bash
./gradlew --offline dependencies --configuration runtimeClasspath
./gradlew --offline test
~~~

Các lệnh trên dành cho dự án có Gradle Wrapper và cấu hình `runtimeClasspath`/`test` phù hợp. Trên Windows có thể dùng `gradlew.bat`. **Wrapper cũng cần sẵn bản phân phối Gradle** để chạy được khi không có mạng; nếu chưa tải Gradle distribution, lỗi có thể xảy ra trước khi đến bước resolve dependency.

| Điều kiện trước khi chạy offline | Kết quả có thể xảy ra | Kết luận hợp lý |
| --- | --- | --- |
| Cache đã đủ metadata, JAR, plugin và các đầu vào cần thiết | Build/resolve thành công | Môi trường hiện có đủ dữ liệu cục bộ để làm việc |
| Chưa từng tải một dependency hoặc plugin cần thiết | Resolve/build thất bại | Cache cục bộ chưa đủ; không tự chứng minh artifact vắng mặt trên Central |
| Repository công khai tạm thời không truy cập được nhưng cache đủ | Build vẫn thành công | Thành công không chứng minh endpoint Central đang truy cập được |
| Artifact mới được phát hành nhưng môi trường offline chưa có | Không dùng được bản mới | Offline không thể cập nhật dữ liệu từ kho |
| Dependency động đã có version cũ trong cache | Có thể tiếp tục dùng dữ liệu đã cache | Không thể khẳng định đó là version mới nhất ở remote |

### Hai kết luận cần tránh

**“Offline pass chứng minh artifact đã phát hành trên Maven Central.”** Không đúng. Artifact có thể từng được tải từ repository nội bộ, snapshot repository hoặc một môi trường đã cache dữ liệu; phép thử không buộc Central trả lời tại thời điểm kiểm chứng.

**“Offline fail chứng minh release không tồn tại.”** Cũng không đúng. Fail có thể do local cache thiếu POM/JAR, plugin, metadata hoặc thậm chí bản phân phối Gradle dùng bởi Wrapper.

Offline phù hợp để kiểm tra **khả năng làm việc với dữ liệu đã chuẩn bị sẵn** (ví dụ build trong môi trường hạn chế mạng). Để kiểm chứng bản release đã sẵn sàng cho người dùng mới, cần một phép thử **online với cache sạch hoặc tách biệt**.

## 6. Các cờ Gradle thường bị hiểu nhầm

| Cờ | Thay đổi hành vi nào? | Điều không thể suy ra |
| --- | --- | --- |
| `--offline` | Không dùng mạng để resolve dependency; cố sử dụng cache | Không chứng minh Central đang có artifact |
| `--refresh-dependencies` | Yêu cầu kiểm tra lại trạng thái dependency/metadata từ các repository khi online | Không bắt buộc tải lại từng JAR nếu Gradle xác nhận nội dung vẫn không đổi |
| `--no-build-cache` | Vô hiệu việc dùng build cache trong lần chạy | Không xóa hoặc bỏ qua dependency cache |
| `--rerun-tasks` | Buộc các task thực thi lại, không dựa vào kết quả up-to-date thông thường | Không tự xóa dependency cache và không buộc Central tải lại |
| `--no-configuration-cache` | Vô hiệu configuration cache cho lần chạy | Không chứng minh dependency vừa tải từ mạng |
| `--info` hoặc `--debug` | Tăng chi tiết log để phân tích cách resolve và thực thi | Log nhiều hơn không đồng nghĩa có kết quả kiểm chứng độc lập |

Ví dụ:

~~~bash
# Kiểm tra metadata/dependency qua remote khi có mạng
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath

# Chạy lại test, không lấy đầu ra task từ build cache
./gradlew --no-build-cache --rerun-tasks test

# Kiểm tra build chỉ với dữ liệu đã có
./gradlew --offline --info test
~~~

`--refresh-dependencies` kiểm tra lại metadata và artifact khi cần, nhưng Gradle có thể sử dụng tệp cục bộ đã lưu nếu nhận thấy nó **khớp với remote**. Vì vậy đây không phải lệnh “xóa sạch toàn bộ dependency cache và tải lại tất cả”.

`--no-build-cache --rerun-tasks` giúp kiểm tra việc task có chạy lại, nhưng dependency vẫn có thể được lấy từ cache. Ngược lại, `--refresh-dependencies` không tự ép các test task chạy lại nếu các input/output của task khiến Gradle đánh giá không cần thực thi.

Không cần kết hợp `--offline` và `--refresh-dependencies` để xác minh Central: mục đích của hai cờ đối nghịch nhau về truy cập metadata từ mạng. Hãy dùng chúng cho **hai phép thử riêng** với kết luận khác nhau.

## 7. Quy trình thực hành: phân biệt kết quả từ cache và từ repository

Thực hiện trên dự án Gradle có Java plugin, `repositories { mavenCentral() }` và một dependency release công khai:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

### Thử nghiệm A — Resolve online trên môi trường hiện tại

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
~~~

Lệnh `dependencies` cho biết cấu trúc dependency sau resolve; `dependencyInsight` giúp giải thích vì sao Gradle chọn version của module cụ thể. Chúng giúp kiểm tra **GAV đã chọn**, nhưng cây dependency không tự chứng minh JAR vừa được tải từ Internet.

### Thử nghiệm B — Yêu cầu kiểm tra cập nhật

~~~bash
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath
~~~

Quan sát log liên quan tới repository, metadata và cache; đối chiếu đường truy cập Maven Central hoặc mirror đang được cấu hình. Khi thấy cache hit sau kiểm tra remote, hãy mô tả kết quả là **đã kiểm tra lại và tái sử dụng tệp hợp lệ**, không mô tả nhầm rằng toàn bộ artifact đã được download lại.

### Thử nghiệm C — Chạy offline sau khi đã chuẩn bị dữ liệu

~~~bash
./gradlew --offline --info dependencies --configuration runtimeClasspath
~~~

Nếu thành công, kết luận rằng **Gradle dùng được dữ liệu đã cache** cho cấu hình đó. Nếu thất bại, đọc thông báo thiếu module/plugin trước khi suy luận tình trạng của remote repository.

### Thử nghiệm D — Thử với Gradle User Home tách biệt

Để giảm khả năng kết quả phụ thuộc vào cache cũ, có thể chỉ định một thư mục Gradle User Home khác cho phép thử. Ví dụ trong một shell Unix:

~~~bash
# Thư mục minh họa, nên chọn vị trí tạm phù hợp trên máy
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew --info dependencies --configuration runtimeClasspath
~~~

Trên Windows PowerShell, ví dụ:

~~~powershell
$env:GRADLE_USER_HOME = "$PWD\.gradle-central-check"
.\gradlew.bat --info dependencies --configuration runtimeClasspath
~~~

Nếu thư mục mới chưa có cache, Gradle có thể cần tải cả **bản phân phối Wrapper**, plugin và thư viện. Vì thế phép thử phải **cho phép mạng** và cần dùng môi trường được cấp quyền truy cập repository. Một Gradle User Home tách biệt có thể vẫn chịu tác động của proxy doanh nghiệp, CDN hoặc cache phía máy chủ; “cache sạch” ở client không đồng nghĩa loại bỏ mọi tầng cache trên đường mạng.

**Không sửa hay xóa cache dùng chung của đồng nghiệp hoặc CI chỉ để thử nghiệm.** Sử dụng Gradle User Home riêng giúp cô lập dữ liệu thử nghiệm mà không làm gián đoạn các build đang chạy.

### Bảng ghi nhận bằng chứng

| Phép thử | Điều kiện | Bằng chứng cần lưu | Kết luận có thể nói |
| --- | --- | --- | --- |
| A | Online, cache hiện có | GAV, cây dependency, log | Dependency đã resolve trong môi trường hiện tại |
| B | Online, `--refresh-dependencies` | Log kiểm tra metadata/repository | Gradle đã yêu cầu kiểm tra trạng thái dependency |
| C | Offline | Kết quả resolve, dữ liệu có/thiếu | Cache hiện tại có/không đủ để tiếp tục |
| D | Online, Gradle User Home tách biệt | GAV, endpoint/mirror, log tải, kết quả build | Môi trường mới có thể lấy dependency qua repository được cấu hình |

**Thứ tự thử nghiệm quan trọng:** chạy A/B có thể làm nóng cache, khiến C pass. Muốn kiểm chứng một máy chưa từng tải dependency, dùng phép thử D thay vì suy luận từ C.

## 8. Ảnh hưởng của cache tới kiểm chứng release Maven Central

Trong quy trình phát hành thư viện JVM, nhóm phát triển thường:

1. Chốt version release (ví dụ `com.example:telemetry-core:1.5.0` — tọa độ minh họa).
2. Build JAR, POM, sources/Javadoc khi áp dụng và ký các artifact cần thiết.
3. Upload deployment qua Central Publisher Portal, xử lý validation và publish.
4. Tạo một **dự án tiêu thụ độc lập** dùng Gradle để tải đúng GAV từ repository được phép.
5. Chạy kiểm thử tích hợp/API và ghi nhận bằng chứng phiên bản thực sự được resolve.

Ở bước 4, một dự án đã từng cài artifact bằng cơ chế local hoặc tải từ repository khác có thể tạo ra **kết quả dương tính giả**: Gradle pass nhờ cache dù bản publish mới chưa sẵn sàng cho người dùng khác.

Để giảm rủi ro đó, nên kết hợp:

- **GAV release cụ thể:** tránh `1.+` và `-SNAPSHOT` trong phép thử xác nhận bản cuối.
- **Môi trường tiêu thụ độc lập:** Gradle User Home sạch/tách biệt và không dùng bản build cục bộ.
- **Repository đúng mục tiêu:** `mavenCentral()` khi kiểm chứng trực tiếp Central; nếu công ty bắt buộc proxy, ghi rõ thử qua proxy và xác nhận chính sách của proxy.
- **Kết nối online:** không dùng `--offline` cho phép thử chứng minh khả năng tải release từ repository từ xa.
- **Kiểm tra tải và tương thích:** xác nhận GAV, cây dependency, checksum/chữ ký theo chính sách và một test sử dụng API thực tế.

### Phân biệt các mức bằng chứng

| Phát hiện | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Central Portal báo “Published” | Deployment đã qua bước publish trên Portal | Một consumer sạch đã resolve thành công |
| Gradle build offline thành công | Cache cục bộ đủ cho build đó | Central hiện đang phục vụ release |
| Gradle với cache hiện có, online và build pass | Build phù hợp với trạng thái môi trường hiện tại | Từng dependency chắc chắn vừa được tải mới |
| Consumer mới, online, đúng repository và GAV resolve được | Artifact có thể được lấy trong đường truy cập repository kiểm thử | API hoàn toàn tương thích hoặc chuỗi cung ứng tuyệt đối an toàn |
| Consumer mới resolve và test API pass, đối chiếu hash/chữ ký | Có bằng chứng mạnh hơn về khả năng tiêu thụ và tệp kiểm chứng | Không thay thế các đánh giá chất lượng/bảo mật khác |

Nếu release vừa publish nhưng Gradle chưa resolve được, cần kiểm tra trạng thái Portal, khả năng phân phối qua endpoint repository, quyền/mạng và cache/proxy; **không vội tăng version** khi chưa xác định nguyên nhân.

## 9. Repository, metadata và nguồn gốc của bản đã cache

Gradle lưu thông tin liên quan đến **repository nguồn** của module đã resolve và áp dụng cơ chế để giữ tính nhất quán nguồn artifact. Vì vậy, nếu thay danh sách hoặc thứ tự repository, không nên mặc định rằng mọi artifact cached sẽ lập tức được lấy lại từ repository mới.

Ví dụ một tổ chức có repository manager đứng trước Maven Central:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/repository/maven-public/")
    }
}
~~~

Một dependency được resolve thành công ở cấu hình trên chứng minh nó có sẵn **qua đường truy cập repository manager**. Nếu mục tiêu là kiểm chứng khả năng tải **trực tiếp** từ Maven Central, phải tổ chức phép thử với repository đúng mục tiêu, trong phạm vi chính sách kết nối mạng của tổ chức.

Các tầng cache có thể gồm:

~~~text
Gradle dependency cache tại máy/runner
    ↓
Proxy hoặc repository manager của tổ chức
    ↓
CDN/cache trên đường phân phối
    ↓
Maven Central
~~~

Không phải hệ thống nào cũng có đủ các tầng này. Một lần kiểm tra “online” vẫn có thể nhận đáp ứng từ proxy/cache ở giữa. Vì vậy báo cáo cần nêu chính xác **đã thử qua endpoint nào**.

### Xác minh tệp, không chỉ xem tên version

Gradle hỗ trợ **dependency verification** để ghi nhận và xác minh checksum, chữ ký theo cấu hình dự án. Khi dùng, metadata thường được lưu dưới `gradle/verification-metadata.xml`. Cơ chế này có thể giúp phát hiện tệp tải về khác với giá trị kỳ vọng.

Lệnh hỗ trợ khởi tạo metadata cho dự án Gradle, cần xem xét kỹ trước khi đưa vào nguồn:

~~~bash
./gradlew --write-verification-metadata sha256 dependencies --configuration runtimeClasspath
~~~

Lệnh là ví dụ để học cơ chế; việc tạo ra checksum từ một lần tải **không tự chứng minh artifact đáng tin cậy**. Cần kiểm tra nguồn và đối chiếu dữ liệu được chấp nhận theo quy trình của tổ chức trước khi coi metadata là chuẩn. Nếu dùng xác minh chữ ký, phải quản lý khóa và chính sách tin cậy phù hợp.

Các kiểm soát như **dependency locking**, xác minh checksum/chữ ký, version plugin và JDK cũng hỗ trợ khả năng tái lập, nhưng không thay thế phép thử online trên consumer độc lập.

## 10. Khi nào cần buộc chạy lại test?

Thấy `BUILD SUCCESSFUL` chưa đủ để kết luận test vừa chạy thực sự. Gradle có thể:

- Bỏ qua task vì input và output không thay đổi (`UP-TO-DATE`).
- Lấy đầu ra từ build cache (`FROM-CACHE`) nếu task hỗ trợ và cache đang bật.
- Chạy lại task vì input mới, sau đó sử dụng dependency JAR đã cache.

Khi cần xác nhận code và thư viện đang dùng vượt qua **một lần thực thi test**, có thể sử dụng:

~~~bash
./gradlew --no-build-cache --rerun-tasks --info test
~~~

Lệnh này hướng tới việc chạy lại task và tránh nhận đầu ra task từ build cache. Nó **không ép Gradle download lại dependency**. Nếu đồng thời cần xác minh có thể tải artifact mới từ repository, thực hiện một phép thử resolve online độc lập với Gradle User Home tách biệt.

Để phân biệt kết quả:

| Log task | Diễn giải thông thường | Lưu ý |
| --- | --- | --- |
| `UP-TO-DATE` | Gradle đánh giá task không cần chạy lại | Không phải lần thực thi test mới |
| `FROM-CACHE` | Khôi phục đầu ra task từ build cache | Không thể lấy đây làm bằng chứng task vừa thực thi |
| `NO-SOURCE` | Task không có source/input phù hợp | Không chứng minh đã kiểm tra hành vi ứng dụng |
| `FAILED` | Task thất bại | Cần xác định do dependency resolve, code, test hay môi trường |
| `SUCCESS` hoặc không có trạng thái skip đặc biệt | Task đã hoàn thành trong lần chạy tương ứng | Xem thêm report test và cấu hình task trước khi kết luận chất lượng |

Kết quả kiểm chứng release nên ghi rõ **đã chạy test nào** và trạng thái task, thay vì chỉ lưu một dòng cuối của build.

## 11. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Lý do có thể | Cách xác minh hợp lý |
| --- | --- | --- |
| Build offline pass nhưng mạng tới Central đang lỗi | Cache đã đủ dữ liệu | Chạy phép thử online với Gradle User Home riêng |
| Build offline fail nhưng trang release có artifact | Cache thiếu metadata/JAR/plugin hoặc Wrapper chưa tải | Thử resolve online, đọc phần lỗi trước khi kết luận |
| Hai CI job lấy version động khác nhau | Cache metadata hết hạn ở thời điểm khác nhau | Dùng version cố định, so dependencyInsight và log |
| Cùng `-SNAPSHOT` nhưng hành vi thay đổi | Snapshot mới được deploy và cache làm mới | Đối chiếu timestamp, checksum và commit nguồn |
| `--refresh-dependencies` không tải lại JAR | Gradle xác định artifact vẫn khớp remote | Kiểm tra log xác minh và nội dung thay vì đếm download |
| `--no-build-cache` mà JAR vẫn đến từ cache | Build cache và dependency cache là hai lớp riêng | Dùng Gradle User Home riêng cho bài thử resolve |
| Test pass quá nhanh, task báo `UP-TO-DATE` | Gradle bỏ qua thực thi do input/output không đổi | Dùng `--rerun-tasks` và xem report test |
| Artifact có trên Central nhưng công ty không resolve được | Proxy nội bộ, credentials, mirror hoặc policy | Kiểm tra endpoint thực tế và chính sách truy cập |
| Cùng GAV nhưng nghi tệp không đúng | Nguồn repo khác, cache, hoặc nội dung không được xác minh | Đối chiếu checksum/chữ ký, repository và metadata |
| Publish Portal đã thành công nhưng consumer dùng release chưa thấy | Đồng bộ/phân phối, cấu hình repository hoặc cache | Kiểm tra publish state, GAV và consumer online mới |

### Tình huống điển hình: “máy tôi chạy được, CI mới thì fail”

Máy cá nhân đã từng build `com.example:telemetry-core:1.5.0`. CI mới không resolve được cùng GAV. Có thể máy cá nhân có artifact trong dependency cache hoặc lấy từ repository nội bộ, còn CI chỉ truy cập Central và phiên bản chưa được publish hoặc chưa sẵn sàng qua endpoint đó.

Cách xử lý:

1. Kiểm tra GAV, repository URL và các bộ lọc repository trên cả hai môi trường.
2. Đối chiếu cache và phiên bản Gradle, chạy `dependencyInsight` để xem version được chọn.
3. Xem trạng thái publish và artifact trong repository mục tiêu; phân biệt Portal “Published” với tiêu thụ thành công.
4. Trên CI hoặc môi trường riêng, chạy online với Gradle User Home tách biệt.
5. Xác minh dependency đã tải bằng API test nhỏ, sau đó ghi nhận checksum/chữ ký và log.

Việc xóa toàn bộ cache của máy chung chỉ để thử nghiệm có thể làm hỏng quy trình build khác; cách cô lập bằng Gradle User Home riêng đủ để đánh giá tác động của cache phía client.

## 12. Bài tập và câu hỏi tự kiểm tra

**Câu 1.** Một ứng dụng chạy `./gradlew --offline test` thành công. Có thể khẳng định dependency vừa được tải từ Maven Central không?

*Trả lời:* Không. Chế độ offline sử dụng cache, nên kết quả chỉ chứng minh dữ liệu hiện có đủ cho phép thử trong môi trường đó.

**Câu 2.** Tại sao chạy `--no-build-cache` vẫn có thể thấy Gradle dùng lại JAR cũ?

*Trả lời:* Cờ này tác động tới cache đầu ra task; JAR dependency có cache riêng.

**Câu 3.** Sau khi publish một release mới, cách kiểm tra nào đáng tin cậy hơn: chạy offline ở máy từng dùng thư viện, hay dùng một consumer mới có Gradle User Home tách biệt?

*Trả lời:* Consumer mới, online, khai báo đúng GAV và repository mục tiêu. Nên kết hợp kiểm tra API, hash và log.

**Câu 4.** `--refresh-dependencies` có luôn tải lại toàn bộ JAR không?

*Trả lời:* Không. Gradle có thể kiểm tra trạng thái và tái sử dụng artifact cached nếu được xác nhận là phù hợp.

**Câu 5.** Bài test có trạng thái `FROM-CACHE`. Điều này có chứng minh test vừa thực thi trong lần chạy không?

*Trả lời:* Không. Kết quả task được phục hồi từ build cache; cần chạy lại nếu mục tiêu yêu cầu lần thực thi mới.

**Câu 6.** Khi cùng khai báo `1.+`, tại sao các máy có thể chọn version khác?

*Trả lời:* Version động được chọn theo metadata hiện có, thời hạn cache, danh sách repository và thời điểm kiểm tra cập nhật.

**Câu 7.** Vì sao không nên dùng `--offline` làm bước kiểm chứng cuối cho một release lên Maven Central?

*Trả lời:* Vì offline không kiểm tra khả năng một người dùng mới truy cập và tải artifact từ repository công khai tại thời điểm hiện tại.

### Bài thực hành tổng hợp

Một nhóm vừa xuất bản thư viện JVM `com.example:telemetry-core:1.5.0` (tọa độ giả định). Hãy thiết kế báo cáo kiểm chứng gồm: GAV, cấu hình `mavenCentral()`, phiên bản Gradle/JDK, trạng thái Portal, log resolve online từ Gradle User Home độc lập, kết quả `dependencyInsight`, checksum/chữ ký (nếu chính sách yêu cầu), một bài test sử dụng API thư viện và kết quả chạy offline tiếp theo. So sánh hai lần chạy, viết rõ điều gì đã được xác minh trực tiếp và điều gì chỉ do cache hỗ trợ.

## 13. Tài liệu tham khảo

- Gradle User Manual — Dependency Caching: https://docs.gradle.org/current/userguide/dependency_caching.html
- Gradle User Manual — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories.html
- Gradle User Manual — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- Gradle User Manual — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
- Gradle User Manual — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
- Gradle User Manual — Build Cache: https://docs.gradle.org/current/userguide/build_cache.html
- Gradle User Manual — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Kết quả cần nắm:** Build Gradle thành công không tự chứng minh Maven Central vừa cung cấp artifact. `--offline` kiểm tra khả năng làm việc với cache, `--refresh-dependencies` kiểm tra lại dữ liệu dependency khi online, còn `--no-build-cache` và `--rerun-tasks` điều khiển hành vi task. Để xác minh một release có thể được người khác sử dụng, hãy dùng GAV cố định, consumer độc lập, repository đúng mục tiêu, kết nối online và bằng chứng kiểm tra artifact cùng API.
