# Kiểm tra POM và danh sách phụ thuộc trước khi sử dụng

Tìm thấy một artifact trên Maven Central mới chỉ là bước đầu khi đưa thư viện JVM vào ứng dụng. Trước khi thêm `groupId:artifactId:version` vào dự án, người phát triển cần đọc **POM đã phát hành** để biết thư viện là gì, ai duy trì, giấy phép nào áp dụng và thư viện khai báo những phụ thuộc nào. Sau đó phải xem **cây phụ thuộc đã được giải quyết (resolved dependency graph)** trong chính ứng dụng của mình, vì danh sách trên POM và những JAR thực tế xuất hiện ở compile/runtime classpath có thể khác nhau.

Bài học này thuộc phần **Tra cứu artifact** của quy trình sử dụng và xuất bản thư viện JVM trên Maven Central. Việc kiểm tra POM và dependency giúp chọn đúng GAV, đánh giá nguồn gốc, nhận diện thay đổi API hoặc rủi ro tương thích trước khi tích hợp Maven, Gradle và CI/CD.

Sau bài này, bạn có thể:

- Tìm đúng phiên bản artifact trên Central Search, mở và đọc POM của bản phát hành.
- Phân biệt phụ thuộc trực tiếp, phụ thuộc bắc cầu, `dependencyManagement`, `parent`, BOM, `scope`, `optional` và `exclusions`.
- Dùng Maven hoặc Gradle để xác định những phụ thuộc được chọn thực tế và giải thích nguyên nhân chọn phiên bản.
- Lập quyết định sử dụng thư viện dựa trên tọa độ, giấy phép, dự án nguồn, độ tương thích và cây phụ thuộc đã kiểm tra.

## 1. POM cho biết gì, và điều gì cần kiểm tra thêm?

**POM (Project Object Model)** là tệp XML mô tả một artifact Maven. Đối với thư viện JVM xuất bản trên Central, POM là metadata mà công cụ build dùng để hiểu tọa độ và xử lý dependency.

| Nguồn thông tin | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Trang artifact trên [Central Search](https://central.sonatype.com) | Artifact có tồn tại không, phiên bản nào, tọa độ và liên kết nào được công bố? | Giao diện có thể lược bớt nội dung POM hoặc không phản ánh mọi lựa chọn khi build. |
| Tệp `*.pom` của đúng phiên bản | Nhà phát hành khai báo gì: tọa độ, POM cha, metadata, dependency, scope, optional, exclusions? | Không tự thể hiện đầy đủ inheritance, BOM hay kết quả phân giải ở dự án tiêu thụ. |
| Effective POM của **dự án đang build** | Sau kế thừa, profile và cấu hình quản lý phiên bản, POM của ứng dụng hiệu lực ra sao? | Không thay thế việc kiểm tra riêng POM gốc đã xuất bản của thư viện. |
| Cây phụ thuộc Maven/Gradle của ứng dụng | Artifact và phiên bản nào được thực sự chọn cho từng cấu hình/classpath? | Chưa đủ để kết luận thư viện an toàn hay tương thích ở thời gian chạy. |
| Bằng chứng về phát hành, giấy phép, mã nguồn và kiểm tra bảo mật | Có đủ cơ sở để tin nguồn gốc và chấp nhận rủi ro không? | Metadata tự công bố cần được đối chiếu với nguồn đáng tin cậy. |

Vì vậy, **“POM khai báo X”** và **“ứng dụng thực tế nạp X ở runtime”** là hai kết luận khác nhau, cần hai cách kiểm tra khác nhau.

## 2. Tìm đúng POM của artifact trên Maven Central

Một dependency Maven thường có tọa độ **GAV**:

```text
groupId:artifactId:version
org.slf4j:jul-to-slf4j:2.0.16
```

Đây là một artifact thực tế dùng làm ví dụ trong bài: [`org.slf4j:jul-to-slf4j:2.0.16` trên Central](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16). Ví dụ cố định phiên bản `2.0.16` để thao tác có thể lặp lại; khi chọn dùng trong dự án thật, cần tự đánh giá phiên bản phù hợp.

Thao tác trên Central Search:

1. Mở `https://central.sonatype.com`; tìm `org.slf4j:jul-to-slf4j`.
2. Chọn đúng `groupId`, `artifactId` và **version**; đừng lấy thông tin của một phiên bản khác.
3. Xem phần tổng quan, giấy phép, liên kết đến dự án/SCM và **Maven POM File**.
4. Đối chiếu nội dung POM với file của đúng phiên bản được lưu trong repository.

Theo cách bố trí Maven repository, đường dẫn được tạo bằng cách thay dấu chấm trong `groupId` thành dấu `/`:

```text
Repository:
https://repo.maven.apache.org/maven2/

GAV:
org.slf4j:jul-to-slf4j:2.0.16

POM:
org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom

JAR:
org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.jar
```

Có thể tải file POM bằng dòng lệnh tại một thư mục làm việc riêng:

```bash
curl -fL -o jul-to-slf4j-2.0.16.pom \
  https://repo.maven.apache.org/maven2/org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom
```

Tham số `-f` khiến `curl` báo lỗi khi máy chủ trả HTTP 4xx/5xx; `-L` cho phép theo chuyển hướng. Trên Windows PowerShell, có thể dùng `Invoke-WebRequest -Uri "https://repo.maven.apache.org/maven2/org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom" -OutFile "jul-to-slf4j-2.0.16.pom"`.

**Lưu ý:** tên artifact trong trang tìm kiếm hoặc trên website của bên thứ ba là gợi ý để tra cứu; file POM tương ứng GAV trong repository mà dự án thực sự sử dụng mới là nguồn cần đối chiếu. Nếu công ty dùng repository mirror, cần xác nhận mirror đang cung cấp đúng bản phát hành.

## 3. Cách đọc một POM trước khi quyết định sử dụng

Ví dụ POM sau **được giản lược và dùng tên giả định**, nhằm minh họa các trường quan trọng:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.client</groupId>
    <artifactId>payment-client</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <name>Payment Client</name>
    <description>Client JVM minh họa</description>
    <url>https://example.com/payment-client</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <scm>
        <url>https://example.com/payment-client/source</url>
    </scm>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
            <scope>compile</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Từ đây có thể đưa ra kết luận đúng phạm vi:

- Tọa độ mô phỏng là `com.example.client:payment-client:1.4.0`; `packaging=jar` cho biết loại artifact mặc định.
- POM công bố tên, mô tả, dự án, đường dẫn quản lý mã và giấy phép. **Không suy ra** dự án chắc chắn đáng tin chỉ vì các trường đã được điền.
- `slf4j-api` được khai báo ở scope `compile`; `junit-jupiter` ở scope `test`, dùng cho kiểm thử của chính thư viện và thông thường không lan sang ứng dụng phụ thuộc thư viện đó.
- Trước khi dùng, vẫn phải kiểm tra thư viện thực tế tồn tại, giấy phép trong bản phát hành khớp dự án và cây dependency của ứng dụng không phát sinh xung đột.

Khi đọc một POM, hãy lần lượt kiểm tra:

| Trường / cấu trúc POM | Cần xác minh |
| --- | --- |
| `groupId`, `artifactId`, `version` | Có đúng artifact, phiên bản và namespace dự kiến? Có khác giữa thông tin hiển thị và tọa độ phụ thuộc? |
| `packaging` | `jar`, `pom` hay loại khác? BOM thường có `packaging=pom` và không phải thư viện chứa mã để import. |
| `name`, `description`, `url` | Chức năng và trang chủ có phù hợp nhu cầu? |
| `licenses`, `developers`, `scm` | Điều khoản giấy phép, người duy trì và nguồn mã được công bố ra sao? Có đối chiếu được với repository chính thức? |
| `parent` và `properties` | Có giá trị được kế thừa hoặc thay bằng biến khi dựng effective POM không? |
| `dependencies` | Các dependency trực tiếp được khai báo, phiên bản, loại, scope, classifier, optional và exclusion của từng dependency là gì? |
| `dependencyManagement` | Phiên bản và quy tắc quản lý được định nghĩa, nhưng có thể **chưa tạo ra một dependency thực sự**. |
| `profiles`, `repositories`, `distributionManagement`, `relocation` | Có điều kiện kích hoạt, nguồn repository bổ sung, nơi xuất bản hoặc thông báo chuyển tọa độ không? |

`distributionManagement` mô tả nơi artifact được triển khai; nó **không đồng nghĩa** với một dependency mà ứng dụng sẽ tải. Tương tự, `build/plugins` mô tả công cụ phục vụ quá trình build, không tự động trở thành dependency runtime của ứng dụng tiêu thụ.

## 4. Không đọc thiếu vì POM có parent, property và BOM

Một POM trên Maven Central đôi khi chỉ ghi `artifactId`, còn `groupId` hoặc `version` được kế thừa từ POM cha. Phụ thuộc cũng có thể **không ghi version trực tiếp** vì version nằm trong `dependencyManagement` của parent hoặc được quản lý bởi một BOM.

Ví dụ thực tế: POM của `org.slf4j:jul-to-slf4j:2.0.16` có parent `org.slf4j:slf4j-parent:2.0.16`. Trong danh sách phụ thuộc, `slf4j-api` được khai báo mà không viết phiên bản ngay tại dòng dependency; cần xem cơ chế quản lý phiên bản của POM liên quan trước khi kết luận version cuối cùng. Việc này không có nghĩa dependency bị lỗi hoặc không có phiên bản.

Một BOM (Bill of Materials) có thể được import bằng Maven như sau. Các tọa độ `com.example.platform` bên dưới chỉ có tính minh họa:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>example-bom</artifactId>
            <version>3.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Khi BOM khai báo phiên bản được quản lý cho `com.example:helper`, một dependency của dự án có thể dùng:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>helper</artifactId>
    </dependency>
</dependencies>
```

**Không được hiểu rằng import BOM sẽ tự tải mọi thư viện liệt kê trong BOM.** BOM chủ yếu cung cấp quy tắc quản lý phiên bản; chỉ những dependency được khai báo hoặc được kéo vào qua một chuỗi bắc cầu hợp lệ mới tham gia giải quyết dependency. Trong trường hợp có nhiều parent, BOM, profile và các khai báo ghi đè, phải kiểm tra phiên bản thực tế được chọn.

Với dự án Maven đang làm việc, có thể quan sát POM hiệu lực của **chính dự án đó**:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Lệnh trên không tự động xuất ra “effective POM riêng” cho một thư viện bên thứ ba trên Central. Để kiểm tra việc ứng dụng dùng thư viện ấy, hãy xem thêm cây dependency sau khi Maven phân giải.

## 5. Hiểu scope, optional và exclusion

### 5.1. Các scope Maven phổ biến

| Scope | Tác động chính khi dự án khai báo dependency | Điều cần chú ý khi tiêu thụ thư viện |
| --- | --- | --- |
| `compile` (mặc định) | Sẵn có khi compile, test và chạy; có thể truyền bắc cầu | Có thể đưa thêm thư viện vào ứng dụng. |
| `runtime` | Cần ở runtime và test, thường không cần ở compile | Có thể xuất hiện ở runtime classpath dù không thấy ở compile classpath. |
| `provided` | Có khi compile/test; runtime dự kiến do JDK hoặc môi trường triển khai cung cấp | Thông thường không truyền bắc cầu cho dự án dùng thư viện; cần kiểm tra môi trường thực tế. |
| `test` | Dùng cho compile/test của chính dự án khai báo | Không truyền bắc cầu thành dependency thông thường của ứng dụng tiêu thụ. |
| `system` | Tham chiếu JAR tại đường dẫn cục bộ, không phân giải qua repository | Nên tránh vì khó tái lập build và phụ thuộc máy cụ thể. |
| `import` | Chỉ dùng với `type=pom` trong `dependencyManagement` | Import quy tắc quản lý; không giống dependency ứng dụng. |

Đây là các quy tắc Maven. Gradle có hệ thống **configuration** (`api`, `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation`...) và quy tắc chọn biến thể riêng; không nên áp từng scope Maven một cách máy móc lên mọi build Gradle.

### 5.2. Optional và exclusions

**`optional=true`** có nghĩa dependency được thư viện dùng trực tiếp nhưng theo mô hình Maven, dự án khác phụ thuộc thư viện đó **không tự động nhận dependency optional qua đường bắc cầu**. Nếu dùng tính năng liên quan, ứng dụng có thể phải tự khai báo dependency còn thiếu.

**`exclusions`** loại một dependency bắc cầu trên **một nhánh quan hệ phụ thuộc**. Ví dụ ứng dụng thêm `payment-client` nhưng không muốn nhận `legacy-logger` thông qua nhánh đó:

```xml
<dependency>
    <groupId>com.example.client</groupId>
    <artifactId>payment-client</artifactId>
    <version>1.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example.legacy</groupId>
            <artifactId>legacy-logger</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Exclusion này **không bảo đảm** `legacy-logger` hoàn toàn biến mất: nó có thể vẫn được kéo vào từ một nhánh dependency khác. Trước khi loại dependency, cần kiểm tra thư viện có thực sự cần nó khi chạy tính năng đang dùng không.

## 6. Đọc cây phụ thuộc: trực tiếp và bắc cầu

Giả sử ứng dụng khai báo hai dependency trực tiếp, `service-a` và `service-b`:

```text
app
├── com.example:service-a:1.0
│   └── com.example:codec:2.0
└── com.example:service-b:1.0
    └── com.example:codec:1.5
```

`codec` là **transitive dependency** vì ứng dụng không khai báo trực tiếp nhưng các thư viện khác cần đến nó. Hai nhánh lại yêu cầu **hai phiên bản khác nhau**. Không thể kết luận ứng dụng sẽ nạp cả hai phiên bản chỉ từ danh sách POM.

Trong Maven, quy tắc trung gian quan trọng là **nearest definition**: yêu cầu gần gốc của cây dependency hơn thường thắng; nếu cùng độ sâu, thứ tự khai báo có thể quyết định. Một dependency trực tiếp hoặc `dependencyManagement` ở ứng dụng cũng có thể làm thay đổi phiên bản được chọn. Gradle dùng quy tắc giải quyết xung đột và constraint khác, nên kết quả có thể không giống Maven.

Sơ đồ xử lý từ lúc tìm artifact đến lúc chọn phiên bản:

```mermaid
flowchart TD
    S["Tìm GAV trên Central"] --> P["Mở POM đúng version"]
    P --> D["Đọc dependencies + parent/BOM"]
    D --> A["Khai báo dependency trong ứng dụng"]
    A --> R["Maven/Gradle giải quyết đồ thị"]
    R --> C{"Có xung đột, thiếu artifact hoặc scope bất ngờ?"}
    C -->|Có| I["Tìm nhánh gây ra và điều chỉnh khai báo"]
    I --> R
    C -->|Không| T["Kiểm tra compile, runtime, giấy phép và bảo mật"]
```

**Cây dependency đã giải quyết** là bằng chứng phù hợp khi trả lời “ứng dụng này đang chọn phiên bản nào và do nhánh nào mang đến?”. Một bản POM riêng lẻ chỉ là một phần của câu trả lời.

## 7. Kiểm tra bằng Maven

Từ **thư mục dự án Maven có `pom.xml`**, thêm dependency muốn đánh giá rồi chạy:

```bash
mvn dependency:tree
```

Lệnh in ra hệ thống phụ thuộc được chọn. Kết quả thường hiển thị loại artifact (`jar`, `pom`...), version và scope. Để xem dependency ở runtime hoặc tập trung vào một artifact:

```bash
mvn dependency:tree -Dscope=runtime

mvn dependency:tree -Dincludes=org.slf4j:slf4j-api
```

Cú pháp lọc của `-Dincludes` cho phép xác định `groupId:artifactId` và các thành phần tùy chọn khác. Khi thư viện có phụ thuộc không mong muốn, hãy lần theo nhánh cha từ root đến dependency cần điều tra; đừng chỉ nhìn tên artifact ở cuối.

Ví dụ cây sau **minh họa cách đọc**, không phải kết quả chạy thực tế:

```text
[INFO] com.example:my-app:jar:1.0.0
[INFO] \- com.example.client:payment-client:jar:1.4.0:compile
[INFO]    \- org.slf4j:slf4j-api:jar:2.0.16:compile
```

Cách đọc: `my-app` khai báo `payment-client`; thư viện đó kéo `slf4j-api` vào theo nhánh bắc cầu. Nếu ứng dụng gặp lỗi xung đột với `slf4j-api`, phải kiểm tra tất cả nhánh và phiên bản đã chọn chứ không chỉ sửa một POM bất kỳ.

Muốn lấy dữ liệu để lưu như bằng chứng trong CI, Maven Dependency Plugin hỗ trợ xuất cây ở dạng JSON với các phiên bản plugin có hỗ trợ:

```bash
mvn dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
```

Lưu ý: JSON output yêu cầu phiên bản Maven Dependency Plugin phù hợp; nếu dự án dùng plugin cũ, kiểm tra tài liệu hoặc nâng phiên bản plugin trước khi dựa vào tham số này.

## 8. Kiểm tra bằng Gradle

Trong dự án Gradle có plugin JVM và cấu hình `runtimeClasspath`, dùng Gradle Wrapper:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trên Windows có thể gọi `gradlew.bat` thay cho `./gradlew`.

- `dependencies` cho biết đồ thị phụ thuộc của configuration và các phiên bản được chọn.
- `dependencyInsight` tập trung vào một dependency: phiên bản nào đã được chọn, những nhánh nào yêu cầu nó và nguyên nhân phân giải.
- Khi cần đánh giá API compile, thay `runtimeClasspath` bằng `compileClasspath`; hai kết quả có thể khác nhau.
- Với dự án nhiều module, chọn đúng project, ví dụ `./gradlew :app:dependencies --configuration runtimeClasspath`.

Gradle có thể sử dụng thêm **Gradle Module Metadata** (`.module`) và thông tin variant/constraint của thư viện khi được công bố. Vì thế, việc chỉ đọc POM không bảo đảm dự đoán chính xác dependency mà Gradle chọn. Hãy lấy báo cáo từ configuration thực sự được ứng dụng dùng.

## 9. Checklist quyết định có nên dùng một artifact

| Câu hỏi kiểm tra | Bằng chứng nên có | Nếu phát hiện vấn đề |
| --- | --- | --- |
| Có chọn đúng artifact và version không? | Central Search và URL POM theo GAV | Kiểm tra lại namespace, spelling, repository mirror và version. |
| Metadata có đáng tin cậy không? | POM, SCM, trang dự án, lịch sử phát hành, giấy phép | Đối chiếu nguồn chính thức, không chỉ tin mô tả tự khai báo. |
| Phiên bản phụ thuộc có thể giải thích được không? | POM, parent, BOM, effective POM của ứng dụng | Tìm version được quản lý hoặc kế thừa; tránh đoán khi dependency không ghi version. |
| Có dependency không cần thiết không? | Cây compile/runtime/test, scope, optional, exclusions | Xác nhận nhu cầu tính năng, đề xuất thay thế hoặc điều chỉnh trên nhánh phù hợp. |
| Có xung đột phiên bản hoặc API không? | `dependency:tree` hoặc `dependencyInsight`, biên dịch và chạy thử | Điều chỉnh phiên bản/constraint hợp lý, thử nghiệm tương thích. |
| Có vấn đề giấy phép, lỗ hổng, nguồn gốc không? | License, advisory/CVE, mã nguồn, chữ ký/checksum phù hợp, chính sách tổ chức | Đánh giá mức ảnh hưởng, cập nhật phiên bản hoặc chọn thư viện khác. |
| Có thể tái lập bản build trong CI không? | GAV version cố định, repository, lockfile/BOM khi phù hợp, kết quả build | Tránh version động, kiểm tra chính sách cache và khả năng tải artifact. |

Đọc POM **không phải** là quét lỗ hổng bảo mật. Kiểm tra thêm các advisory và công cụ phân tích thành phần phần mềm (SCA), đánh giá giấy phép, chữ ký hoặc thông tin xuất xứ nếu quy trình yêu cầu. Checksum giúp phát hiện sai khác dữ liệu so với giá trị so sánh; nếu checksum được lấy từ đúng cùng nguồn đang bị giả mạo thì tự nó không xác thực nhà phát hành. Chữ ký cũng cần kiểm tra khóa ký có thuộc bên phát hành đáng tin cậy hay không.

Khi dùng version cố định, ứng dụng dễ tái lập kết quả hơn so với version động như `latest.release` hoặc `1.+`. Tuy nhiên, dùng đúng version đã chọn không đồng nghĩa phiên bản đó không có lỗi: cần quy trình cập nhật và kiểm tra bảo mật định kỳ.

## 10. Các nhầm lẫn thường gặp

**Nhầm 1 — “Danh sách `dependencies` trong POM chính là runtime classpath của ứng dụng.”** Sai vì phạm vi `scope`, `optional`, `exclusions`, parent/BOM và thuật toán giải quyết xung đột có thể thay đổi kết quả. Luôn kiểm tra cây dependency của ứng dụng.

**Nhầm 2 — “Không có `version` ở `<dependency>` nghĩa là POM thiếu thông tin.”** Version có thể được cung cấp qua `dependencyManagement` của chính POM, parent hoặc BOM; hãy truy vết trước khi kết luận lỗi.

**Nhầm 3 — “`dependencyManagement` liệt kê thư viện thì thư viện chắc chắn được tải.”** Đây là cơ chế quản lý, không phải lời yêu cầu tự động thêm tất cả dependency.

**Nhầm 4 — “Artifact có giấy phép hoặc điểm an toàn hiển thị trên trang tìm kiếm thì dùng chắc chắn an toàn.”** Một chỉ báo đơn lẻ không đủ để đánh giá lỗ hổng, điều kiện giấy phép, chủ sở hữu khóa ký và tương thích với hệ thống.

**Nhầm 5 — “Đã loại artifact bằng `exclusions` thì nó không thể xuất hiện ở bất kỳ nhánh nào.”** Exclusion hoạt động trên nhánh được khai báo; phải xem lại dependency tree sau khi chỉnh.

## 11. Bài thực hành tự kiểm tra

Chọn `org.slf4j:jul-to-slf4j:2.0.16` và làm các bước sau:

1. Mở [trang artifact trên Maven Central](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16) và xác nhận ba phần của GAV.
2. Xem phần `Maven POM File`, tìm `parent` và đọc những dependency được khai báo. Quan sát vì sao có dependency không ghi `version`.
3. Tìm dependency có `scope=test`. Giải thích vì sao không nên cho rằng dependency ấy sẽ tự động tham gia runtime classpath của ứng dụng khác.
4. Tạo hoặc mở một ứng dụng Maven/Gradle thử nghiệm, khai báo `jul-to-slf4j:2.0.16` rồi chạy lệnh hiển thị cây runtime.
5. Ghi lại **hai kết quả riêng**: “POM khai báo những gì?” và “Ứng dụng đã giải quyết ra những gì?”. Nếu khác nhau, tìm nguyên nhân ở scope, parent/BOM, dependency conflict hoặc metadata của Gradle.

Gợi ý đối chiếu: POM công bố parent `org.slf4j:slf4j-parent:2.0.16`, dependency `org.slf4j:slf4j-api` và một dependency kiểm thử `org.slf4j:slf4j-reload4j`. Bản POM chỉ là điểm bắt đầu; kết quả cuối cùng cần lấy từ cây dependency của chính ứng dụng thực hành.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Central Search](https://central.sonatype.org/search/): công cụ tra cứu artifact chính thức.
- [Sonatype Central — `jul-to-slf4j:2.0.16`](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16): ví dụ POM công bố có parent, dependencies và scope.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): ý nghĩa các trường và cấu trúc POM.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency bắc cầu, mediation, scope, management và BOM.
- [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): cách xử lý optional và exclusion.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): tham số xem cây phụ thuộc.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): báo cáo `dependencies` và `dependencyInsight`.

