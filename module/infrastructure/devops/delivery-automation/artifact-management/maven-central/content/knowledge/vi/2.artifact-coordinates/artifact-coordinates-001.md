# Tọa độ `groupId`, `artifactId` và `version` trong hệ sinh thái Maven

Khi một ứng dụng JVM khai báo phụ thuộc vào thư viện, Maven hoặc Gradle cần biết **đúng thư viện nào, đúng phiên bản nào** để tải từ kho artifact. Ba thông tin `groupId`, `artifactId` và `version` tạo thành **tọa độ GAV** (*Group – Artifact – Version*). Đây là nền tảng để xây dựng, quản lý phụ thuộc và phát hành thư viện lên Maven Central.

Trong quy trình phân phối thư viện JVM, chọn đúng GAV phải đi trước việc hoàn thiện POM, ký artifact và cấu hình CI/CD: nếu định danh sai, người dùng có thể không tìm được thư viện hoặc không thể nâng cấp theo cách dự kiến.

## 1. Tọa độ GAV định danh điều gì?

Xét một thư viện giả định có tọa độ:

```text
com.example.toolkit:date-kit:1.4.2
└──────┬───────┘ └───┬──┘ └─┬─┘
     groupId     artifactId version
```

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `groupId` | `com.example.toolkit` | Không gian tên của tổ chức hoặc nhóm phát hành, thường đặt theo tên miền đảo ngược. |
| `artifactId` | `date-kit` | Tên **một thư viện hoặc module** cụ thể trong không gian tên đó. |
| `version` | `1.4.2` | Phiên bản của module mà dự án muốn sử dụng hoặc phát hành. |

Ba thành phần kết hợp mới xác định **một phiên bản của một module**. Chẳng hạn:

- `com.example.toolkit:date-kit:1.4.2` và `com.example.toolkit:date-kit:1.5.0` là **hai phiên bản của cùng module**.
- `com.example.toolkit:date-kit:1.4.2` và `com.example.toolkit:time-kit:1.4.2` là **hai module khác nhau**.
- `com.example.toolkit:date-kit:1.4.2` và `org.sample:date-kit:1.4.2` có **hai `groupId` khác nhau** nên không phải cùng tọa độ.

Trong ví dụ này, `com.example.toolkit` chỉ là tên giả định để minh họa; sở hữu tên miền `example.com` không được ngầm giả định.

**Phân biệt các khái niệm:** *project* là dự án xây dựng thư viện; *module* là đơn vị được quản lý phụ thuộc bằng tọa độ; *artifact* là tệp đầu ra như JAR hoặc POM được đưa vào repository. Một module có thể có nhiều tệp artifact liên quan đến cùng phiên bản.

## 2. Chọn `groupId`: không gian tên và quyền xuất bản

Quy ước phổ biến là đảo ngược tên miền của bên phát hành:

| Bối cảnh giả định | `groupId` minh họa |
| --- | --- |
| Nhóm sở hữu tên miền `example.org` | `org.example` hoặc `org.example.libs` |
| Công ty sở hữu tên miền `acme.test` | `test.acme` hoặc `test.acme.platform` |
| Tác giả có namespace được cấp qua danh tính GitHub | Có thể sử dụng dạng `io.github.<tên-tài-khoản>` theo quy định xác minh namespace |

Với Maven Central, **đặt một `groupId` trông hợp lệ không đồng nghĩa với quyền phát hành**. Nhà phát hành phải có namespace đã được xác minh hoặc được cấp quyền tương ứng trong hệ thống quản lý xuất bản của Maven Central. Việc xác minh có thể gắn với quyền kiểm soát tên miền hoặc phương thức chứng minh quyền sở hữu mà dịch vụ hỗ trợ.

Trước lần phát hành đầu tiên cần kiểm tra:

1. Namespace đã được xác minh và tài khoản hoặc quy trình CI được phép xuất bản dưới namespace đó.
2. `groupId` trong POM thực sự nằm trong phạm vi namespace được phép.
3. Tên `groupId` sẽ tiếp tục phù hợp khi dự án có thêm module; tránh phải đổi tọa độ chỉ vì tái cấu trúc nội bộ.

Không nhầm `groupId` với tên package Java/Kotlin. Một thư viện có thể xuất bản dưới `com.example.toolkit` nhưng mã nguồn dùng package `com.example.time`; hai tên **không bắt buộc giống nhau**. Tuy vậy, giữ cách đặt tên nhất quán sẽ giúp người dùng nhận biết nguồn gốc thư viện.

## 3. Chọn `artifactId`: tên module mà người dùng sẽ khai báo

`artifactId` nên ngắn gọn, dễ đoán và ổn định. Với một dự án nhiều module, có thể đặt:

```text
com.example.toolkit:date-kit:1.4.2
com.example.toolkit:date-kit-json:1.4.2
com.example.toolkit:date-kit-testing:1.4.2
```

Các tên trên thể hiện thư viện chính, phần tích hợp JSON và công cụ hỗ trợ kiểm thử. Chúng cùng `groupId` nhưng vẫn là **những artifact riêng biệt**, mỗi artifact có POM và quan hệ phụ thuộc riêng.

Đổi `artifactId` sau khi đã phát hành cũng giống việc đổi địa chỉ nhận diện thư viện: khai báo phụ thuộc cũ không tự chuyển sang tên mới. Khi thật sự cần di chuyển tọa độ, bên phát hành phải có kế hoạch tương thích hoặc hướng dẫn chuyển đổi rõ ràng; Maven có cơ chế POM *relocation* cho một số tình huống di chuyển tọa độ.

## 4. Chọn `version`: nhận diện bản phát hành và khả năng tái lập

`version` thuộc định danh module nên phải được quản lý có chủ đích. Cách đặt tên `MAJOR.MINOR.PATCH`, ví dụ `1.4.2`, rất phổ biến:

- **MAJOR**: thường tăng khi có thay đổi không tương thích theo hợp đồng API.
- **MINOR**: thường tăng khi bổ sung khả năng tương thích ngược.
- **PATCH**: thường tăng cho sửa lỗi tương thích.

Đây là cách áp dụng **Semantic Versioning** khi dự án chủ động cam kết theo quy tắc đó; **Maven không bắt buộc mọi thư viện phải tuân thủ SemVer**. Maven có quy tắc so sánh các chuỗi phiên bản và hậu tố riêng, vì vậy không nên giả định mọi cách viết `alpha`, `rc`, `final` hoặc metadata đều có cùng ý nghĩa trong mọi công cụ.

### Release và SNAPSHOT

| Phiên bản | Mục đích | Đặc điểm sử dụng |
| --- | --- | --- |
| `1.4.2` | Bản phát hành chính thức | Người dùng kỳ vọng nội dung ổn định. Phiên bản đã xuất bản lên Maven Central không được thay thế bằng nội dung khác dưới cùng tọa độ. |
| `1.4.3-SNAPSHOT` | Bản đang phát triển | Nội dung có thể thay đổi khi xây dựng và xuất bản nhiều lần; thường nằm trong repository snapshot riêng, không phải bản release cuối cùng trên Maven Central. |
| `2.0.0-rc1` | Bản ứng viên phát hành | Là một chuỗi phiên bản riêng biệt; quy ước `rc1` do dự án lựa chọn. |

Ví dụ, sau khi `com.example.toolkit:date-kit:1.4.2` đã phát hành, nếu phát hiện lỗi thì sửa mã nguồn và xuất bản `1.4.3` (hoặc phiên bản kế tiếp phù hợp). **Không ghi đè `1.4.2`**: làm vậy khiến hai bản build cùng khai báo một GAV nhưng nhận byte khác nhau, phá vỡ khả năng kiểm chứng và tái lập.

**Với ứng dụng tiêu thụ thư viện, ưu tiên ghim phiên bản xác định** như `1.4.2`. Khoảng phiên bản hoặc phiên bản động có thể làm bản build thay đổi theo thời gian. Ví dụ Maven hỗ trợ cú pháp khoảng như `[1.4,2.0)`, còn Gradle hỗ trợ phiên bản động kiểu `1.+`; đó là hai cú pháp thuộc hai công cụ khác nhau và cần chính sách khóa phụ thuộc phù hợp nếu sử dụng.

## 5. Biểu diễn GAV trong Maven và Gradle

### 5.1. Dự án xuất bản bằng Maven

Các trường GAV nằm trong `pom.xml` ở cấp `project`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.toolkit</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.4.2</version>
    <packaging>jar</packaging>
</project>
```

Đây là POM tối giản để minh họa **tọa độ**, chưa phải POM đầy đủ để phát hành lên Maven Central. Khi xuất bản cần chuẩn bị thêm các metadata yêu cầu, thông tin giấy phép, nhà phát triển, mã nguồn và các artifact liên quan theo chính sách phát hành đang áp dụng.

`<packaging>jar</packaging>` cho biết dạng đóng gói chính; `jar` cũng là giá trị mặc định của nhiều dự án Maven. `packaging` **không phải thành phần thứ tư của GAV**, nhưng giúp công cụ xác định vòng đời build và artifact chính.

Trong Maven, `groupId` và `version` có thể được kế thừa từ POM cha. Nếu dự án con không khai báo trực tiếp hai trường này, cần xem giá trị **đã được Maven xác định cuối cùng** (*effective POM*) trước khi xuất bản. `artifactId` của module vẫn phải được xác định.

### 5.2. Ứng dụng dùng thư viện qua Maven

Ứng dụng tiêu thụ khai báo đúng GAV bên trong phần `dependencies`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.toolkit</groupId>
        <artifactId>date-kit</artifactId>
        <version>1.4.2</version>
    </dependency>
</dependencies>
```

Maven sẽ dùng cấu hình repository cùng với POM của thư viện để truy xuất artifact và giải các phụ thuộc bắc cầu (*transitive dependencies*). Không phải cứ có đúng GAV thì chắc chắn tải được: phiên bản đó phải **thực sự đã được xuất bản** ở repository đang cấu hình.

### 5.3. Ứng dụng dùng thư viện qua Gradle

Với Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.toolkit:date-kit:1.4.2")
}
```

Chuỗi `"group:artifact:version"` tương ứng trực tiếp với GAV trong Maven. Nếu dùng Groovy DSL (`build.gradle`), khai báo phụ thuộc tương đương là:

```groovy
dependencies {
    implementation 'com.example.toolkit:date-kit:1.4.2'
}
```

Để **xuất bản** thư viện từ Gradle, cần phân biệt thuộc tính dự án với tọa độ publication. Ví dụ tối giản trong `build.gradle.kts`:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.toolkit"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }
}
```

`group` và `version` đặt hai thành phần của GAV. Nếu không chỉ định `artifactId` cho `MavenPublication`, Gradle thường lấy tên dự án (`project.name`), nên tên thư mục hoặc tên module khác `date-kit` có thể dẫn đến tọa độ không như mong muốn. Cấu hình trên chỉ thể hiện phần tọa độ và publication; một cấu hình phát hành hoàn chỉnh còn cần metadata POM, signing, credentials và kênh xuất bản tương ứng.

## 6. Tọa độ được ánh xạ thành đường dẫn trong repository như thế nào?

Các repository Maven chuẩn sử dụng bố cục theo GAV: thay dấu chấm của `groupId` bằng dấu gạch chéo, tiếp theo là `artifactId`, `version` và tên tệp. Với ví dụ giả định:

```text
com.example.toolkit:date-kit:1.4.2
                  │
                  ▼
com/example/toolkit/date-kit/1.4.2/
├── date-kit-1.4.2.pom
├── date-kit-1.4.2.jar
├── date-kit-1.4.2-sources.jar
└── date-kit-1.4.2-javadoc.jar
```

Đây là **bố cục minh họa**, không khẳng định các tệp giả định trên đang có thật ở Maven Central. Với một release thực tế, repository có thể chứa thêm chữ ký và checksum. Thư viện chỉ có POM hoặc thuộc kiểu đóng gói khác cũng có bộ tệp không giống ví dụ JAR thông thường.

Phần đường dẫn của POM theo ví dụ là:

```text
com/example/toolkit/date-kit/1.4.2/date-kit-1.4.2.pom
```

Vì vậy, khi kiểm tra thư viện đã phát hành, chỉ cần đối chiếu đường dẫn theo GAV là có thể phát hiện nhiều lỗi gõ sai `groupId`, `artifactId` hoặc `version`. Trang tìm kiếm có thể cập nhật chỉ mục trễ hơn việc artifact đã khả dụng; kiểm tra trực tiếp repository là phép đối chiếu hữu ích.

### Khi nào GAV chưa đủ để chỉ ra chính xác một tệp?

GAV định danh phiên bản module; **loại artifact** (`type`/`extension`) và **classifier** xác định một số tệp biến thể. Ví dụ `date-kit-1.4.2-sources.jar` dùng classifier `sources` nhưng vẫn thuộc module `com.example.toolkit:date-kit:1.4.2`.

Trong Maven có thể yêu cầu artifact chứa mã nguồn bằng:

```xml
<dependency>
    <groupId>com.example.toolkit</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.4.2</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
```

Các thư viện chuẩn thường để dependency ứng dụng trỏ đến artifact chính; tệp `sources` và `javadoc` chủ yếu phục vụ IDE và tài liệu. Không cần thêm `sources` vào dependency runtime.

## 7. Vai trò của GAV đối với dependency và tính tái lập

Giả sử ứng dụng `billing-service` phụ thuộc trực tiếp vào:

```text
com.example.toolkit:date-kit:1.4.2
```

POM của `date-kit` lại phụ thuộc vào `org.sample:calendar-core:2.0.0`. Công cụ build có thể đưa `calendar-core` vào cây phụ thuộc dù ứng dụng không khai báo nó trực tiếp. Nếu nhiều thư viện kéo vào các phiên bản khác nhau của `calendar-core`, Maven và Gradle áp dụng **quy tắc giải quyết xung đột riêng**; việc xuất hiện một phiên bản trong POM không đảm bảo đó là phiên bản cuối cùng trên classpath.

Kiểm tra tập phụ thuộc thực tế bằng:

```bash
# Maven: xem cây dependency của dự án đang mở
mvn dependency:tree

# Gradle: xem phụ thuộc của runtime classpath
./gradlew dependencies --configuration runtimeClasspath
```

Ở Windows, có thể dùng `gradlew.bat` thay cho `./gradlew`. Các lệnh trên phục vụ **dự án tiêu thụ hoặc dự án thư viện** tương ứng; cần chạy tại thư mục có cấu hình build hợp lệ.

Để build có thể tái lập, ngoài việc ghim GAV còn phải kiểm soát nguồn repository, dependency bắc cầu và cấu hình khóa hoặc quản lý phiên bản nếu dự án yêu cầu. Một GAV trùng nhau ở **hai repository khác nhau** không tự bảo đảm hai nơi lưu cùng một nội dung, vì vậy nguồn artifact cũng là một phần quan trọng của chuỗi cung ứng phần mềm.

## 8. Những lỗi thường gặp khi chuẩn bị phát hành Maven Central

| Tình huống | Vấn đề thực tế | Cách xử lý |
| --- | --- | --- |
| Chọn `groupId` nhưng namespace chưa được xác minh | Repository từ chối xuất bản hoặc tài khoản không có quyền | Xác minh namespace và quyền xuất bản trước khi cấu hình CI/CD. |
| `artifactId` trong Gradle khác tên kỳ vọng | Publication xuất hiện dưới tọa độ khác dự kiến | Kiểm tra `project.name` và đặt `artifactId` rõ ràng trong publication. |
| Khai báo `1.4.2` khi mới xuất bản `1.4.3` | Công cụ không tìm thấy phiên bản yêu cầu | Đối chiếu đúng GAV với nội dung đã có trên repository. |
| Dùng `1.4.3-SNAPSHOT` nhưng chỉ cấu hình Maven Central release | Không tải được snapshot | Dùng snapshot repository phù hợp trong quá trình phát triển hoặc phụ thuộc vào một bản release đã xuất bản. |
| Sửa JAR rồi cố tải lại dưới `1.4.2` | Vi phạm tính bất biến của bản phát hành | Tăng version và phát hành GAV mới. |
| Đổi `groupId` hoặc `artifactId` giữa các lần release mà không thông báo | Người dùng tiếp tục tham chiếu địa chỉ cũ | Duy trì tọa độ ổn định hoặc công bố hướng dẫn di chuyển, cân nhắc POM relocation khi phù hợp. |
| Kiểm tra tên file JAR mà bỏ qua POM | Không thấy metadata hoặc dependency sai | Kiểm tra cả POM, artifact chính và thông tin publication trước khi phát hành. |

Lưu ý: `name`, `description` trong POM là thông tin hiển thị cho con người; chúng **không thay thế** `groupId`, `artifactId`, `version`. Tương tự, tọa độ GAV hợp lệ vẫn chưa bảo đảm đủ điều kiện đưa thư viện lên Maven Central: còn có metadata, nguồn mã, giấy phép, chữ ký và bước xác minh bản phát hành.

## 9. Quy trình áp dụng GAV cho một thư viện mới

Một nhóm xây dựng thư viện xử lý ngày giờ cho JVM có thể đi theo thứ tự sau:

1. **Chọn namespace thuộc quyền quản lý của nhóm.** Xác minh namespace phát hành với Maven Central trước khi sử dụng `groupId` tương ứng.
2. **Đặt `artifactId` theo nhiệm vụ module.** Ví dụ `date-kit`, không phụ thuộc vào tên thư mục tạm thời trên máy lập trình viên.
3. **Chọn version theo chính sách release.** Dùng `1.0.0` nếu là bản ổn định đầu tiên theo chính sách của dự án; trong quá trình phát triển có thể dùng `1.0.0-SNAPSHOT` ở repository thích hợp.
4. **Cấu hình cùng một GAV trong build và publication.** Kiểm tra POM được tạo ra, đặc biệt với dự án đa module hoặc có POM cha.
5. **Hoàn thiện bộ artifact phát hành.** Bảo đảm JAR chính (nếu có), POM, mã nguồn, tài liệu, chữ ký và metadata đáp ứng yêu cầu xuất bản hiện hành.
6. **Xác minh release đã được công bố.** Kiểm tra tọa độ, đường dẫn repository và thử khai báo một dependency đúng phiên bản từ một dự án JVM khác; sau đó ghi rõ GAV trong tài liệu sử dụng.

### Bài tập áp dụng

Nhóm giả định sở hữu namespace hợp lệ `org.example.analytics` muốn phát hành module `metrics-core`, phiên bản `0.9.0`.

**Câu hỏi 1.** Viết GAV, khai báo Maven dependency và đường dẫn POM theo bố cục Maven repository.

**Đáp án đối chiếu:**

```text
GAV:
org.example.analytics:metrics-core:0.9.0

POM path:
org/example/analytics/metrics-core/0.9.0/metrics-core-0.9.0.pom
```

```xml
<dependency>
    <groupId>org.example.analytics</groupId>
    <artifactId>metrics-core</artifactId>
    <version>0.9.0</version>
</dependency>
```

**Câu hỏi 2.** Phiên bản `0.9.0` đã phát hành nhưng chứa lỗi. Có được giữ nguyên GAV rồi thay nội dung JAR không?

**Đáp án:** Không. Cần phát hành một **version mới**, chẳng hạn `0.9.1` nếu phù hợp chính sách phiên bản, để mỗi bản release tiếp tục gắn với một nội dung không thay đổi.

**Câu hỏi 3.** Hai thư viện có cùng `artifactId=metrics-core`, `version=0.9.0` nhưng có `groupId` khác nhau có được xem là cùng tọa độ không?

**Đáp án:** Không. `groupId` là một phần bắt buộc của GAV và làm hai module có danh tính khác nhau.

Khi thiết kế thư viện để phát hành, hãy ghi GAV dự kiến ngay từ đầu và dùng nó xuyên suốt tài liệu, POM, cấu hình Gradle/Maven, quy trình CI/CD và bước kiểm tra bản release. Tính nhất quán này cho phép người dùng khai báo dependency chính xác và truy vết nguồn gốc artifact.
