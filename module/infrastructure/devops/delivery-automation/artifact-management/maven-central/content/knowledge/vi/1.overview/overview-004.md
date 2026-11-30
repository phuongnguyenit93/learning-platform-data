# Phân biệt kho công khai, kho nội bộ, bộ nhớ đệm và kho cục bộ

Khi một dự án JVM khai báo phụ thuộc như `org.apache.commons:commons-lang3:3.14.0`, Maven hoặc Gradle phải tìm được tệp JAR, POM và các thông tin liên quan để biên dịch ứng dụng. Những tệp này có thể đi qua nhiều nơi: Maven Central trên Internet, kho do doanh nghiệp quản lý, bộ nhớ đệm và thư mục lưu trữ trên máy lập trình viên. Hiểu vai trò của từng nơi giúp lựa chọn nguồn phụ thuộc an toàn, chẩn đoán lỗi CI và biết một thư viện đã được phát hành cho ai sử dụng.

Trong bài này, **kho công khai** và **kho nội bộ** chủ yếu nói về phạm vi cung cấp artifact; **bộ nhớ đệm** nói về bản sao được giữ lại để tái sử dụng; **kho cục bộ** nói về nơi lưu artifact trên một máy cụ thể. Chúng có thể cùng tồn tại trong một quy trình phân giải phụ thuộc.

## 1. Artifact và tọa độ GAV

Một thư viện JVM thường được nhận diện bằng tọa độ **GAV** (Group ID, Artifact ID, Version):

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| `groupId` | `com.example.internal` | Định danh nhóm/tổ chức phát hành. |
| `artifactId` | `payment-client` | Tên artifact trong nhóm. |
| `version` | `1.4.0` | Phiên bản cụ thể được sử dụng. |

Ví dụ `com.example.internal:payment-client:1.4.0` là một tọa độ **minh họa**, không khẳng định artifact này có thật. Một Maven repository điển hình tổ chức tệp theo đường dẫn:

```text
com/example/internal/payment-client/1.4.0/
  payment-client-1.4.0.pom
  payment-client-1.4.0.jar
```

POM cung cấp metadata, đặc biệt là các phụ thuộc bắc cầu. Tùy artifact còn có `-sources.jar`, `-javadoc.jar`, chữ ký và tệp kiểm tra toàn vẹn. **Có tọa độ GAV không đồng nghĩa với artifact có mặt trên Maven Central**: tọa độ chỉ cho biết cần tìm gì, còn cấu hình repositories và quyền truy cập quyết định tìm ở đâu.

## 2. Bốn khái niệm khác nhau như thế nào?

| Khái niệm | Ví dụ vị trí | Ai quản lý và truy cập? | Mục đích chính | Có phải nơi phát hành chính thức? |
| --- | --- | --- | --- | --- |
| **Kho công khai (public repository)** | Maven Central: `https://repo.maven.apache.org/maven2/` | Dịch vụ công khai; người dùng thường tải artifact mà không cần tài khoản | Phân phối thư viện ra cộng đồng | **Có**, đối với các phiên bản đã phát hành tại đó |
| **Kho nội bộ (private/internal repository)** | Kho hosted của Nexus Repository, Artifactory hoặc dịch vụ tương đương | Tổ chức sở hữu; thường có xác thực, phân quyền và chính sách truy cập | Phân phối thư viện giữa các nhóm và các môi trường nội bộ | **Có**, đối với artifact tổ chức phát hành vào kho đó |
| **Bộ nhớ đệm (cache)** | Proxy cache của repository manager; cache phụ thuộc Gradle | Repository manager hoặc công cụ build tự duy trì | Giảm tải mạng, tăng tốc các lần phân giải lặp lại | **Không**, bản sao không tự trở thành một bản phát hành mới |
| **Kho cục bộ (local repository)** | Maven: `~/.m2/repository` | Người dùng hoặc tiến trình build trên máy đó | Lưu artifact đã tải hoặc cài đặt bằng lệnh local | **Không**, chỉ có hiệu lực trên máy/ môi trường dùng kho ấy |

Dấu `~` thường biểu diễn thư mục home của người dùng. Trên CI, home thường thuộc container hoặc runner; vì thế kho cục bộ của CI có thể trống ở mỗi lần chạy.

Một hệ thống thực tế có thể dùng **kho nội bộ dưới dạng repository manager**, trong đó có kho **hosted** chứa thư viện của doanh nghiệp, kho **proxy** lưu cache từ Maven Central và kho **group/virtual** cung cấp một URL chung cho ứng dụng. Vì vậy, một URL nội bộ không nhất thiết chỉ chứa artifact nội bộ.

## 3. Kho công khai: Maven Central

[Maven Central](https://central.sonatype.com/) là kho công khai phổ biến trong hệ sinh thái JVM. Maven mặc định có cấu hình truy cập Central, còn Gradle dùng Central khi dự án khai báo `mavenCentral()` hoặc có cấu hình tương đương.

Một artifact được phát hành thành công lên Central sẽ có tọa độ và metadata để người khác tìm và khai báo làm dependency. Việc **tải từ Central** khác với việc **xuất bản lên Central**. Phát hành một thư viện lên Central đòi hỏi quy trình riêng, gồm xác minh namespace phù hợp, chuẩn bị POM/metadata và chữ ký theo yêu cầu của dịch vụ xuất bản, cùng bước kiểm chứng bản phát hành.

Kho công khai phù hợp khi thư viện chủ đích được chia sẻ ra ngoài tổ chức. Không đặt mã nguồn hoặc artifact nội bộ nhạy cảm lên một kho công khai chỉ để giải quyết nhanh lỗi “không tìm thấy dependency”.

## 4. Kho nội bộ: nơi doanh nghiệp phân phối thư viện

Kho nội bộ thường được sử dụng cho SDK riêng, plugin build nội bộ, bản thử nghiệm và những artifact chưa công bố ra cộng đồng. Ví dụ công ty có thể quản lý các endpoint sau (URL chỉ minh họa):

- `https://repo.example.org/repository/maven-releases/`: kho **hosted** cho phiên bản release nội bộ.
- `https://repo.example.org/repository/maven-snapshots/`: kho **hosted** cho các bản `-SNAPSHOT` đang phát triển.
- `https://repo.example.org/repository/maven-central-proxy/`: kho **proxy** tới Maven Central, có cache phía máy chủ.
- `https://repo.example.org/repository/maven-public/`: kho **group** kết hợp một số kho trên vào một URL dùng chung.

Tên endpoint và cách cấu hình cụ thể tùy repository manager. Nhóm phát triển thường có quyền **đọc** nhiều artifact, còn quyền **đẩy/publish** được cấp riêng cho tài khoản hoặc pipeline có trách nhiệm. Một kho nội bộ có thể phục vụ các bản release cố định, snapshot thay đổi theo thời gian hoặc cả hai qua các kho con khác nhau.

Khi cần dùng một thư viện chỉ tồn tại trong tổ chức, khai báo đúng repository và quyền truy cập là bắt buộc. Maven Central không thể tự tìm thấy artifact nội bộ chỉ vì artifact có tên và phiên bản hợp lệ.

## 5. Bộ nhớ đệm: bản sao để tăng tốc

Cache có thể xuất hiện ở hai vị trí:

1. **Phía máy khách:** Maven lưu các artifact tải xuống trong kho cục bộ `~/.m2/repository`; Gradle duy trì dependency cache riêng, thường nằm dưới `~/.gradle/caches/modules-2/`. Cách lưu metadata và chính sách làm mới của hai công cụ khác nhau.
2. **Phía máy chủ:** Một repository manager dùng kho proxy, tải artifact từ Central khi cần và lưu bản sao để phục vụ các lần yêu cầu tiếp theo. Nhiều runner hoặc lập trình viên có thể dùng chung cache phía máy chủ.

Sơ đồ dưới đây biểu diễn một cách triển khai thường gặp; mỗi công cụ build có thuật toán và cache riêng:

```mermaid
flowchart LR
    A["Dự án Maven / Gradle"] --> B["Lưu trữ cục bộ / cache phía máy khách"]
    B -->|"thiếu artifact hoặc cần làm mới"| G["Repository manager: URL group"]
    G --> H["Kho hosted nội bộ"]
    G --> P["Kho proxy + cache chung"]
    P -->|"chưa có bản sao"| C["Maven Central công khai"]
```

Nếu Central tạm thời không truy cập được, proxy hoặc cache máy khách **có thể** giúp dùng artifact đã lưu; không có bảo đảm mọi metadata, plugin và phiên bản cần thiết đều sẵn có. Chế độ offline của Maven (`mvn -o ...`) hay Gradle (`./gradlew --offline ...`) cũng chỉ hoạt động nếu các tài nguyên cần thiết đã được lưu và còn phù hợp.

**Cache không phải bằng chứng cho một lần publish thành công.** Một JAR hiện diện trong cache chỉ cho biết nó từng được tải hoặc lưu tại đó. Cache có thể bị xóa, hết hạn hoặc không được chia sẻ giữa các môi trường. Đặc biệt với snapshot và các phiên bản động, công cụ có thể cần làm mới metadata thay vì dùng bản cũ vô thời hạn.

## 6. Kho cục bộ: chú ý khác biệt Maven và Gradle

### Maven: `~/.m2/repository`

Maven dùng kho cục bộ để giữ các dependency/plugin đã phân giải và những artifact được cài đặt bằng lệnh:

```bash
mvn clean install
```

Lệnh này build dự án rồi cài artifact vào kho Maven **trên máy hiện tại**. Với GAV `com.example.internal:payment-client:1.4.0`, kết quả có thể nằm ở:

```text
~/.m2/repository/com/example/internal/payment-client/1.4.0/
```

Một dự án khác trên cùng máy có thể resolve artifact đó. Tuy nhiên, đồng nghiệp hoặc CI không tự nhìn thấy nội dung `~/.m2/repository` của bạn. Để chia sẻ cho CI và đồng nghiệp, hãy publish đến một repository từ xa thích hợp.

### Gradle: cache riêng và `mavenLocal()`

Gradle có dependency cache riêng dưới thư mục Gradle user home (thường là `~/.gradle/caches/`); **đây không phải chính kho `~/.m2/repository` của Maven**. Nếu muốn Gradle xét kho Maven local khi resolve, có thể khai báo:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

Đây là một lựa chọn có chủ đích. Gradle tra cứu các repository được khai báo theo quy tắc resolution của nó; đặt `mavenLocal()` sớm có thể khiến bản thử nghiệm cài trên máy được chọn, trong khi CI sạch lại lấy bản khác hoặc không tìm thấy dependency.

Với dự án dùng plugin `maven-publish` của Gradle, lệnh `./gradlew publishToMavenLocal` publish vào Maven local repository. Lệnh đó cũng **không** upload artifact lên Central hay kho nội bộ.

## 7. Cấu hình tải dependency trong Maven và Gradle

### Maven: khai báo dependency và repository

Ví dụ POM dùng một artifact nội bộ giả định:

```xml
<project>
  <!-- Phần định danh project và cấu hình POM khác được lược bỏ -->
  <repositories>
    <repository>
      <id>company-releases</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
  </repositories>

  <dependencies>
    <dependency>
      <groupId>com.example.internal</groupId>
      <artifactId>payment-client</artifactId>
      <version>1.4.0</version>
    </dependency>
  </dependencies>
</project>
```

Đối với dependency công khai, Maven có thể dùng cấu hình Central mặc định. Trong mạng doanh nghiệp, người quản trị thường chuyển yêu cầu tới Central qua **mirror/proxy** bằng `settings.xml`:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-central-proxy</id>
      <mirrorOf>central</mirrorOf>
      <url>https://repo.example.org/repository/maven-central-proxy/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf=central` chỉ thay thế repository có ID `central`. Nếu dùng `mirrorOf=*`, mirror sẽ thay các repository tương ứng trên toàn cấu hình: endpoint được chọn phải phục vụ được **cả** artifact nội bộ và artifact công khai mà build cần. Thông tin đăng nhập repository thường được khai báo trong `settings.xml` theo ID repository/mirror tương ứng, lấy bí mật từ hệ thống quản lý secret hoặc biến môi trường của CI; không đưa token vào mã nguồn hay POM.

### Gradle: khai báo nguồn phụ thuộc

Ví dụ dùng Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/repository/maven-releases/")
        credentials {
            username = providers.environmentVariable("REPO_USER").orNull
            password = providers.environmentVariable("REPO_TOKEN").orNull
        }
        content {
            includeGroup("com.example.internal")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.internal:payment-client:1.4.0")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Đây là ví dụ cấu hình, yêu cầu endpoint và credential thật của tổ chức mới hoạt động. Bộ lọc `content` giúp giới hạn những nhóm artifact được hỏi tại kho nội bộ; với nhu cầu bắt buộc một nhóm **chỉ** đến từ một nguồn, có thể dùng quy tắc repository content/exclusive content chặt chẽ hơn. Trong dự án nhiều module, repository có thể được cấu hình tập trung trong `settings.gradle.kts` để các module và CI dùng thống nhất.

Trong cả Maven và Gradle, cấu hình **đọc dependency** khác cấu hình **đẩy artifact**. Việc thêm một repository vào nơi resolve không tự thiết lập đích publish.

## 8. Phân biệt thao tác install, deploy và publish

| Thao tác | Kết quả có thể quan sát | Có đưa thư viện lên Maven Central không? |
| --- | --- | --- |
| `mvn install` | Cài GAV đã build vào Maven local repository của máy chạy lệnh | Không |
| `mvn deploy` | Đẩy artifact tới remote repository được cấu hình trong `distributionManagement`/cấu hình deploy tương ứng | Không tự động; phụ thuộc đích và quy trình được thiết lập |
| `./gradlew publishToMavenLocal` | Đưa artifact được cấu hình publish vào Maven local | Không |
| `./gradlew publish` | Publish đến repository được cấu hình cho plugin publishing | Không tự động; phụ thuộc repository và cơ chế xuất bản |
| Quy trình xuất bản Maven Central | Gửi bản phát hành theo yêu cầu Central, sau đó kiểm tra artifact/GAV công khai | Có, nếu hoàn tất thành công |

Ví dụ, khi một nhóm phát triển publish `com.example.internal:payment-client:1.4.0` vào kho hosted nội bộ, các dự án có quyền truy cập có thể tiêu thụ thư viện đó. Điều này **không** biến phiên bản thành artifact công khai trên Maven Central. Ngược lại, một artifact đã phát hành lên Central có thể được repository manager nội bộ proxy/cache, nhưng **nguồn phát hành ban đầu** vẫn là Central.

Đối với thư viện dự kiến phát hành công khai, cần chuẩn bị namespace, POM (tên, mô tả, giấy phép, thông tin dự án/nhà phát triển), artifact cần thiết và chữ ký theo yêu cầu quy trình hiện hành, rồi kiểm tra bản phát hành trên Central Portal và khả năng resolve từ một môi trường sạch.

## 9. Những tình huống dễ nhầm trong thực tế

| Tình huống | Nguyên nhân có thể xảy ra | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Build chạy trên máy A nhưng CI báo không tìm thấy `payment-client` | Artifact chỉ được `mvn install`/publish local trên máy A | Publish lên kho nội bộ, cấu hình URL và quyền truy cập trong CI |
| Dự án có GAV hợp lệ nhưng Central trả 404 | Artifact chưa được phát hành công khai hoặc sai tọa độ/phiên bản | Xác nhận GAV, xem kho nội bộ có chứa artifact không |
| Lần build thứ hai nhanh hơn dù dùng cùng dependencies | Maven/Gradle hoặc proxy đã lưu bản sao | Kiểm tra cache client và repository manager; không suy ra có bản phát hành mới |
| Gradle chạy máy cá nhân nhưng thất bại trên runner sạch | `mavenLocal()` hoặc cache cá nhân che khuất thiếu cấu hình remote | Chạy trên môi trường sạch, bảo đảm dependencies có sẵn ở repository được khai báo |
| Maven báo 401/403 khi truy cập kho nội bộ | Thiếu/sai credential hoặc thiếu quyền đọc | Kiểm tra ID repository/mirror và secret CI, liên hệ quản trị kho nếu thiếu quyền |
| Bật offline nhưng build vẫn lỗi | Thiếu plugin, metadata hoặc dependency trong lưu trữ local | Chạy online qua repository được phép để tải đủ artifact trước khi cần offline |
| Artifact đã nằm trong proxy nội bộ nhưng người ngoài không thấy trên Central | Proxy chỉ cache artifact hoặc kho hosted chỉ dành cho nội bộ | Phân biệt nguồn gốc artifact và thực hiện quy trình publish công khai nếu cần |

Một số lệnh hữu ích:

```bash
# Maven: xem cây dependency thực tế
mvn dependency:tree

# Maven: yêu cầu kiểm tra cập nhật snapshot/metadata theo cơ chế Maven
mvn -U verify

# Gradle: xem dependency của cấu hình runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath

# Gradle: thử build từ cache đã có, không truy cập remote repositories
./gradlew --offline build
```

Khi chẩn đoán, bắt đầu từ **GAV → danh sách repository hiệu lực → quyền truy cập → cache → bản phát hành thực tế**. Chỉ xóa cache khi có chứng cứ rằng cache sai hoặc hỏng; xóa cache vô điều kiện có thể làm chậm build và che đi nguyên nhân gốc.

## 10. Tình huống tự kiểm tra

**Tình huống A.** Bạn chạy `mvn install` cho một thư viện, sau đó ứng dụng trên cùng laptop resolve được GAV. Một runner CI mới báo artifact không tồn tại. Artifact đang ở đâu, và cần làm gì?

**Đáp án:** Artifact đang trong Maven local repository trên laptop. Cần publish đến một kho từ xa mà runner có quyền đọc (thường là kho nội bộ), rồi cấu hình resolution và credentials cho CI.

**Tình huống B.** Công ty cung cấp `https://repo.example.org/repository/maven-public/`, từ đó lấy được cả thư viện nội bộ lẫn `commons-lang3`. URL này là kho công khai hay kho nội bộ?

**Đáp án:** Đây là endpoint nội bộ, có thể là một **group repository** gom kho hosted nội bộ và proxy của Maven Central. `commons-lang3` vẫn là artifact công khai có nguồn từ Central; bản phục vụ qua proxy có thể đã được cache trong hạ tầng công ty.

**Tình huống C.** Một phiên bản có sẵn trong `~/.gradle/caches/` và build offline thành công. Điều đó chứng minh phiên bản đã được phát hành lên Maven Central chưa?

**Đáp án:** Chưa. Cache chỉ chứng minh môi trường có dữ liệu đủ để resolve/build tại thời điểm đó. Muốn chứng minh bản phát hành công khai phải kiểm tra GAV và artifact trên Central từ một môi trường không phụ thuộc vào cache cá nhân.

**Tình huống D.** Nhóm phát triển muốn chia sẻ một bản release với tất cả người dùng JVM ngoài công ty. Dùng `publishToMavenLocal` hoặc upload vào kho hosted nội bộ đã đủ chưa?

**Đáp án:** Chưa. Cần làm quy trình phát hành lên Maven Central với namespace được xác minh, POM/metadata, chữ ký và kiểm chứng bản phát hành. Khi thành công, người tiêu dùng mới có thể resolve artifact qua Central hoặc các proxy của Central.

Khi thiết kế pipeline phân phối thư viện JVM, hãy xác định rõ **nơi phát hành gốc**, **nguồn mà consumer được phép truy cập**, **cache nào chỉ để tăng tốc**, và **trạng thái nào chỉ tồn tại trên máy build**. Phân biệt được bốn vai trò này sẽ tránh tình trạng “chạy ở máy tôi” nhưng không thể tái tạo trên CI hoặc không thể tải bởi người dùng đích.

