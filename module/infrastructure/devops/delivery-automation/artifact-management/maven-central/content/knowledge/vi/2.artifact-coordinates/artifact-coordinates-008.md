# Chọn tọa độ ổn định và tránh giả định có thể đổi tên một bản phát hành

Khi chuẩn bị đưa một thư viện JVM lên Maven Central, nhóm phát triển cần quyết định **tọa độ artifact** trước khi phát hành lần đầu. Quyết định này ảnh hưởng trực tiếp đến cách hàng trăm hoặc hàng nghìn dự án khác khai báo dependency, cập nhật phiên bản, truy vết sự cố và đánh giá nguồn gốc thư viện.

Chẳng hạn, sau khi xuất bản `io.github.sampleteam:currency-parser:1.0.0`, nhóm đổi tên dự án Git từ `currency-parser` thành `money-tools`. **Việc đổi tên repository, tên hiển thị hoặc tên file JAR không làm thay đổi tọa độ của bản phát hành trên Maven Central.** Nếu muốn công bố `io.github.sampleteam:money-tools:1.1.0`, nhóm đang tạo một artifact có định danh khác; các ứng dụng đang dùng tọa độ cũ không tự động chuyển sang artifact mới.

Bài học thuộc chương **Định danh artifact**, tập trung vào cách chọn `groupId` và `artifactId` có khả năng sống lâu, quản lý `version` nhất quán và thực hiện đổi định danh có kiểm soát trong hệ sinh thái Maven, Gradle và CI/CD.

## 1. Vì sao tọa độ là một phần của giao diện công khai?

Maven và Gradle không tìm thư viện bằng tên dự án trên Git hay tên công ty hiển thị trên website. Chúng phân giải dependency dựa trên **tọa độ module**, thường diễn đạt dưới dạng **GAV**:

~~~text
groupId:artifactId:version

io.github.sampleteam:currency-parser:1.0.0
└────── groupId ──────┘ └ artifactId ┘ └ version ┘
~~~

| Thành phần | Ví dụ | Vai trò | Khi thay đổi |
|---|---|---|---|
| `groupId` | `io.github.sampleteam` | Không gian tên cho một nhóm artifact, gắn với quyền công bố | Consumer phải chuyển sang định danh module mới nếu group thay đổi |
| `artifactId` | `currency-parser` | Tên một artifact/module trong group | Consumer phải đổi khai báo dependency nếu tên thay đổi |
| `version` | `1.0.0` | Xác định bản phát hành cụ thể của cùng `groupId:artifactId` | Consumer chọn bản phát hành mới của module hiện tại |
| `classifier` | `sources`, `javadoc` | Chỉ một biến thể/tệp đi kèm của cùng phiên bản | Thường không mang ý nghĩa đổi module |
| `extension` / kiểu đóng gói | `jar`, `pom` | Xác định dạng tệp cần lấy | Phụ thuộc cấu trúc và cách phát hành artifact |

Phần định danh module là cặp **GA** (`groupId:artifactId`). Khi thêm `version`, ta có GAV. Tệp cụ thể trong repository có thể còn được nhận dạng bằng classifier và extension; những thành phần đó không biến một module thành module khác.

Với module ví dụ, repository Maven thường ánh xạ GAV thành đường dẫn như sau:

~~~text
io/github/sampleteam/currency-parser/1.0.0/
  currency-parser-1.0.0.pom
  currency-parser-1.0.0.jar
  currency-parser-1.0.0-sources.jar
  currency-parser-1.0.0-javadoc.jar
  ... chữ ký và tệp kiểm chứng liên quan
~~~

Các đường dẫn này có ý nghĩa đối với công cụ phân giải dependency. Nếu chỉ đổi `artifactId` thành `money-tools`, đường dẫn module và metadata tương ứng cũng thay đổi. Thư viện mới **không tự xuất hiện dưới đường dẫn cũ**.

> Các tên `io.github.sampleteam`, `currency-parser` và `money-tools` trong bài chỉ để minh họa. Chúng không khẳng định namespace hoặc artifact thực tế đã được đăng ký trên Maven Central.

### GAV không phải tên file, tên package hay URL Git

Một thư viện có thể có:

- Repository Git: `github.com/sampleteam/currency-parser`.
- Tên sản phẩm: **Currency Parser SDK**.
- Java package: `dev.sampleteam.currency`.
- Tọa độ Maven: `io.github.sampleteam:currency-parser:1.0.0`.
- Tệp artifact chính: `currency-parser-1.0.0.jar`.

Các giá trị này thường được đặt giống nhau để dễ hiểu nhưng **không bắt buộc phải đồng nhất**. Thay đổi URL repository, nhãn sản phẩm hoặc Java package là những thay đổi cần quản lý theo nhu cầu riêng; không có thay đổi nào tự động cập nhật dependency GAV đã phát hành.

Ngược lại, thay đổi package Java có thể phá vỡ mã nguồn của consumer ngay cả khi giữ nguyên GAV. Vì vậy, **ổn định tọa độ** và **tương thích API** là hai trách nhiệm liên quan nhưng cần kiểm tra độc lập.

## 2. Chọn `groupId` có khả năng tồn tại lâu

`groupId` biểu thị một không gian tên. Khi phát hành công khai trên Maven Central, việc sở hữu hoặc xác minh quyền sử dụng namespace là một phần của quy trình quản lý và xuất bản artifact.

### 2.1. Ưu tiên namespace có quyền kiểm soát rõ ràng

Một nhóm có thể cân nhắc hai dạng phổ biến:

- Namespace dựa trên tên miền được tổ chức quản lý, chẳng hạn `com.example.platform`, với điều kiện có thể xác minh quyền tương ứng.
- Namespace được Maven Central hỗ trợ theo danh tính nhà phát triển hoặc tổ chức trên dịch vụ lưu trữ mã, chẳng hạn dạng `io.github.<account>`, tùy cơ chế xác minh hiện hành.

Không thể suy ra quyền publish chỉ vì có thể gõ `groupId` trong `pom.xml`. Nhóm phải xác nhận namespace phù hợp và hoàn thành bước xác minh quyền sở hữu theo yêu cầu của Central Publishing Portal trước khi đưa bản phát hành vào pipeline.

Khi lựa chọn, cần hỏi:

1. **Ai sở hữu namespace?** Cá nhân, tài khoản tổ chức hay công ty? Quyền xuất bản có thể được bàn giao khi nhân sự thay đổi không?
2. **Namespace có gắn quá chặt với thương hiệu ngắn hạn không?** Một sản phẩm có thể đổi tên, nhưng một định danh public nên được duy trì ổn định nếu có thể.
3. **Tổ chức có thể duy trì quyền truy cập lâu dài không?** Tên miền có thể hết hạn; tài khoản người dùng có thể bị đổi tên hoặc mất quyền.
4. **Các module dự kiến có cùng chủ sở hữu và cùng chiến lược phát hành không?** Nếu có, một namespace nhóm nhất quán giúp quản trị dễ hơn.

Ví dụ, nếu công ty kiểm soát tên miền phù hợp và dự kiến sở hữu thư viện nhiều năm, namespace gắn với tổ chức thường tránh được sự phụ thuộc vào tài khoản cá nhân. Không có quy tắc tuyệt đối rằng nhóm phải chọn một dạng cụ thể; **quyền sở hữu, khả năng xác minh và khả năng duy trì** mới là các điều kiện cốt lõi.

### 2.2. Một `groupId` không thay thế việc xác định artifact

`groupId` có thể chứa nhiều module:

~~~text
com.example.platform:client-core:2.1.0
com.example.platform:client-http:2.1.0
com.example.platform:client-testkit:2.1.0
~~~

Ba dòng là ba module khác nhau ngay cả khi dùng chung group và version. Việc giữ `groupId` nhất quán giúp consumer nhận ra họ đang sử dụng thư viện thuộc cùng hệ sinh thái, nhưng không khiến Maven/Gradle coi những artifactId khác nhau là cùng một dependency.

## 3. Chọn `artifactId` theo vai trò kỹ thuật ổn định

`artifactId` là tên mà consumer ghi trong build script. Nó nên phản ánh **mục đích sử dụng dài hạn của module**, thay vì một chi tiết tổ chức dễ thay đổi.

Một số nguyên tắc hữu ích:

| Cân nhắc | Thiết kế dễ gây rủi ro | Phương án ổn định hơn |
|---|---|---|
| Theo chiến dịch/đợt phát triển | `payment-v2-launch` | `payment-client` |
| Theo tên đội ngũ nội bộ | `team-blue-utils` | `json-validation` nếu thật sự là chức năng đó |
| Theo phiên bản trong tên | `sdk-v3` rồi đổi thành `sdk-v4` cho mỗi major | `sdk-core`, nâng version theo chính sách |
| Quá chung chung | `utils`, `common` | `http-retry` hoặc `schema-validator` |
| Gắn với kiến trúc chưa chắc chắn | `monolith-adapter` | `service-client` nếu vai trò chính ổn định |

Những tên trên là ví dụ định hướng, không phải quy tắc bắt buộc. Nếu `artifactId` là một phần của giao diện công khai, một quyết định đặt tên ban đầu không tốt sẽ đòi hỏi truyền thông, chuyển dependency và kiểm thử trên mọi consumer mỗi khi sửa.

**Đừng tự động đổi `artifactId` chỉ vì repository được đổi tên.** Có thể giữ tên dependency cũ và cập nhật phần hiển thị, tài liệu, SCM URL để bảo toàn khả năng sử dụng. Ngược lại, nếu tên cũ gây hiểu sai nghiêm trọng hoặc module đã thay đổi trách nhiệm, một GAV mới có thể hợp lý; lúc đó cần một kế hoạch di trú.

### Cấu trúc nhiều module

Với một thư viện JVM chia module, tên có hậu tố nhất quán giúp phân biệt vai trò:

~~~text
com.example.tools:parser-core:1.4.0
com.example.tools:parser-json:1.4.0
com.example.tools:parser-cli:1.4.0
~~~

Trước khi công bố, quyết định xem các module có dùng cùng version hay version riêng. Đây là chính sách sản phẩm/build; Maven Central không tự bảo đảm các module cùng group luôn tương thích với nhau.

## 4. Quản lý `version` mà không nhầm với đổi tên module

Trong GAV, `version` trả lời **“bản phát hành nào của cùng module?”**. `groupId` và `artifactId` trả lời **“module nào?”**.

Ví dụ:

~~~text
com.example.tools:parser-core:1.0.0   # Cùng module, bản 1.0.0
com.example.tools:parser-core:1.1.0   # Cùng module, bản 1.1.0
com.example.tools:parser-core:2.0.0   # Cùng module, bản 2.0.0

com.example.tools:parser-engine:2.0.0 # Module khác
~~~

Việc thay `artifactId` không tương đương tăng major version. Consumer khai báo `parser-core` không tự chuyển sang `parser-engine` chỉ vì cả hai cùng mang version `2.0.0`.

### 4.1. Đặt chính sách phiên bản rõ ràng

Một dự án có thể theo [Semantic Versioning](https://semver.org/) cho thư viện public:

- **MAJOR** khi thay đổi API không tương thích theo cam kết SemVer.
- **MINOR** khi bổ sung chức năng tương thích ngược.
- **PATCH** khi sửa lỗi tương thích ngược.

Đây là một **quy ước do nhóm lựa chọn**, không phải cam kết tự động của Maven Central. Nếu dùng SemVer, cần xác định rõ ranh giới API công khai và cách kiểm tra tương thích ABI/API cho JVM. Trước `1.0.0`, chính sách thay đổi có thể khác tùy dự án.

Trong hệ thống build, không nên để consumer vô tình phụ thuộc vào phiên bản chưa được kiểm chứng qua dynamic selectors như `1.+` hoặc “lấy mới nhất”. Pin phiên bản cụ thể hoặc áp dụng cơ chế khóa và quản lý dependency được kiểm soát để tái lập build.

### 4.2. Phân biệt release với `SNAPSHOT`

`1.1.0-SNAPSHOT` thường biểu thị một bản phát triển có thể thay đổi trên repository hỗ trợ snapshot. Một bản release công khai trên Maven Central nên được xem là **bất biến**: cùng GAV phải tham chiếu đến cùng bản phát hành đã công bố.

Nếu cần sửa lỗi ở `1.1.0`, tạo `1.1.1` hoặc phiên bản mới theo chính sách, rồi hướng dẫn consumer nâng cấp. **Không lập kế hoạch ghi đè nội dung bản release cũ.** Việc xóa/hạ một release trong những tình huống đặc biệt, nếu có quy trình hỗ trợ, cũng không phải thao tác đổi tên artifact.

## 5. Điều gì thực sự xảy ra nếu đổi tên một bản phát hành?

Giả sử đã xuất bản thành công:

~~~text
com.example.legacy:parser-core:1.8.0
~~~

Sau khi đổi thương hiệu, nhóm muốn người dùng gọi:

~~~text
com.example.platform:parser-engine:2.0.0
~~~

Đây là **hai module có tọa độ khác nhau**. Maven Central không cung cấp thao tác tổng quát “rename release” để tự chuyển toàn bộ GAV đã phát hành và sửa tất cả build script của consumer.

~~~mermaid
flowchart LR
    A["Release cũ<br/>com.example.legacy:parser-core:1.8.0"]
    B["Consumer đang dùng GA cũ"]
    C["Release mới<br/>com.example.platform:parser-engine:2.0.0"]
    D["Consumer đã chuyển dependency"]

    A --> B
    C --> D
    B -. "Cần cập nhật khai báo và kiểm thử" .-> D
~~~

Cần phân biệt bốn loại đổi tên:

| Hành động | Có tạo GAV mới không? | Consumer cũ tự cập nhật không? |
|---|---|---|
| Đổi tên repository Git | Không, nếu vẫn publish cùng `groupId:artifactId` | Không cần đổi GAV, nhưng URL tài liệu/SCM có thể cần cập nhật |
| Đổi `name` hoặc `description` trong POM của **phiên bản phát hành sau** | Không, nếu giữ `groupId:artifactId` | Consumer vẫn có thể dùng cùng GA |
| Tăng `version` trong cùng GA | Tạo một phiên bản GAV mới của module cũ | Không mặc nhiên; phải chọn version mới hoặc có chính sách cập nhật |
| Đổi `groupId` hoặc `artifactId` | Có, đó là một GA khác | Không mặc nhiên; phải thực hiện di trú |

Đặc biệt, **POM của một release đã xuất bản cũng thuộc nội dung release**. Nhóm không thể dựa vào việc sửa tên hiển thị, sửa POM hoặc đổi đường dẫn repository của release cũ để làm GAV đó biến thành tọa độ mới.

### 5.1. Tại sao “cứ đổi rồi đẩy lại” là sai?

Một GAV đã công bố có thể đã nằm trong cache của Maven/Gradle, bản sao repository của tổ chức hoặc build của khách hàng. Nếu nội dung cùng tọa độ thay đổi tùy thời điểm tải, hai build “giống nhau” có thể nhận hai kết quả khác nhau. Điều này làm suy yếu khả năng tái lập, kiểm chứng checksum/chữ ký và điều tra sự cố.

Tính bất biến của release chính là một phần của hợp đồng giữa publisher và consumer. Vì thế, **đổi định danh phải được xử lý như phát hành module mới và chuyển người dùng**, không phải thao tác sửa một file sẵn có.

## 6. Quy trình di trú khi buộc phải đổi `groupId` hoặc `artifactId`

Việc đổi GA đôi khi không thể tránh, chẳng hạn tổ chức mất quyền kiểm soát namespace cũ, thư viện tách thành các module mới hoặc tên cũ gây hiểu sai nghiêm trọng. Khi đó có thể triển khai một kế hoạch theo các bước sau.

### Bước 1. Chốt tọa độ mới và xác minh quyền namespace

Trước tiên kiểm tra `groupId` mới có thuộc namespace mà tổ chức thực sự được phép publish trên Maven Central hay không. Đặt `artifactId` theo trách nhiệm kỹ thuật sẽ được duy trì lâu dài. Kiểm tra xung đột tên và các tọa độ gần giống để tránh nhầm lẫn cho consumer.

### Bước 2. Công bố phiên bản mới như một release độc lập

Tạo bản build từ commit xác định, chuẩn bị POM đầy đủ, artifact chính, sources/Javadoc và chữ ký theo yêu cầu của quy trình Central hiện hành; công bố và kiểm chứng GAV mới. Có thể giữ package/API Java giống phiên bản cũ nếu chủ đích là giúp chuyển đổi dễ hơn, nhưng phải kiểm tra kỹ hậu quả khi cả hai artifact cùng xuất hiện trên classpath.

Ví dụ tình huống:

~~~text
Cũ: com.example.legacy:parser-core:1.8.0
Mới: com.example.platform:parser-engine:2.0.0
~~~

Version mới trong ví dụ chỉ minh họa cách lập kế hoạch; con số thực tế phải theo chính sách tương thích của thư viện.

### Bước 3. Hướng dẫn consumer sửa khai báo dependency

Với Maven, consumer chuyển:

~~~xml
<!-- Trước: module cũ -->
<dependency>
    <groupId>com.example.legacy</groupId>
    <artifactId>parser-core</artifactId>
    <version>1.8.0</version>
</dependency>
~~~

thành:

~~~xml
<!-- Sau: module mới -->
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>parser-engine</artifactId>
    <version>2.0.0</version>
</dependency>
~~~

Với Gradle Kotlin DSL:

~~~kotlin
dependencies {
    // Trước:
    // implementation("com.example.legacy:parser-core:1.8.0")

    // Sau:
    implementation("com.example.platform:parser-engine:2.0.0")
}
~~~

Tiếp đó phải build lại, chạy test và quan sát dependency graph. Các dependency bắc cầu có thể vẫn kéo module cũ về, khiến cả hai xuất hiện cùng lúc. Nếu API, package hoặc class trùng nhau, cần cân nhắc nguy cơ xung đột và duplicate classes, không chỉ kiểm tra build script đã sửa.

### Bước 4. Đánh dấu tọa độ cũ là deprecated và công bố hướng dẫn

Cập nhật README, trang phát hành, tài liệu nâng cấp, ví dụ code và danh mục dependency/BOM nếu dự án có sử dụng. Cần nói rõ:

- Tọa độ cũ và mới.
- Bản release mới được khuyến nghị.
- Lý do đổi và tác động đến source/binary compatibility.
- Hướng dẫn thay dependency, kiểm tra dependency graph và rollback khi cần.
- Thời hạn hỗ trợ nhánh cũ hoặc lộ trình ngừng bảo trì, nếu đã có quyết định.

**Không được giả định artifact cũ “biến mất” ngay khi ngừng phát triển.** Nhiều ứng dụng sẽ tiếp tục dùng bản phát hành cũ trong một thời gian dài, kể cả khi nhóm không phát hành bản mới dưới tọa độ đó nữa.

### Bước 5. Cân nhắc metadata relocation một cách thận trọng

Hệ sinh thái Maven có cơ chế **POM relocation**, qua đó một POM ở tọa độ cũ có thể khai báo vị trí module mới. Đây là một cơ chế hỗ trợ di trú trong những trường hợp phù hợp, nhưng có các giới hạn quan trọng:

- Không thể thêm hoặc sửa POM relocation bằng cách ghi đè một release cũ đã công bố trên Maven Central.
- Muốn công bố POM relocation tại tọa độ cũ, nhóm phải còn quyền xuất bản namespace đó và chọn **một GAV mới chưa phát hành**, theo cách repository cho phép.
- Công cụ consumer khác nhau có thể xử lý relocation và thông báo nâng cấp khác nhau; cần kiểm tra riêng Maven, Gradle và các hệ thống mirror/proxy đang dùng.
- Relocation không sửa mã nguồn, không bảo đảm API tương thích và không tự nâng cấp các build script cố định ở phiên bản cũ.

Đừng đặt toàn bộ kế hoạch di trú lên giả định rằng POM relocation tự chuyển tất cả consumer. Hướng dẫn cập nhật khai báo dependency một cách tường minh vẫn là phương án dễ kiểm tra và kiểm soát nhất.

### Bước 6. Kiểm thử và giám sát trong CI/CD

Một quy trình chuyển đổi an toàn cần chứng minh:

1. GAV mới được phân giải từ Maven Central theo đúng repository đã cấu hình, không dựa vào artifact cài tạm trong `~/.m2`.
2. POM và các dependency bắc cầu có thể giải được trên môi trường build sạch.
3. Chữ ký/checksum và metadata phát hành được kiểm chứng theo chính sách dự án.
4. Consumer Maven và Gradle mẫu build, chạy test, và không kéo cả module cũ lẫn mới ngoài ý muốn.
5. Nếu ứng dụng được triển khai, bản build sử dụng GAV mới được theo dõi riêng khi đưa lên staging/production.

## 7. Cấu hình publisher: xem GAV trước khi upload

GAV cần được khai báo rõ trong cấu hình phát hành. Việc đổi tên thư mục làm việc hoặc Git repository không thay thế bước rà soát metadata này.

### 7.1. Maven

Ví dụ phần định danh trong `pom.xml` của dự án thư viện:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>parser-core</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <name>Parser Core</name>
    <description>Core parsing utilities for JVM applications</description>
</project>
~~~

Đây chỉ là **trích đoạn để minh họa định danh**; cấu hình đủ điều kiện phát hành Maven Central còn cần thông tin dự án, license, SCM, developers, ký artifact và cấu hình plugin/quy trình publishing phù hợp.

Kiểm tra giá trị cuối cùng sau kế thừa từ parent POM và profile:

~~~bash
mvn help:effective-pom
~~~

Khi thấy tên repo đổi nhưng `groupId` và `artifactId` vẫn giữ nguyên trong POM hiệu lực, hãy quyết định có chủ đích việc giữ tọa độ cũ hay mở quy trình di trú. Không nên đổi GAV vô tình chỉ để các tên trông đồng nhất.

### 7.2. Gradle Kotlin DSL

Ví dụ trong `build.gradle.kts` dành cho dự án thư viện Java:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.platform"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "parser-core"
        }
    }
}
~~~

Với Gradle, `group` và `version` thường góp phần xác định group/version của publication; `artifactId` có thể được đặt riêng trong `MavenPublication`. Trường hợp project được đổi tên nhưng publication vẫn ghi `artifactId = "parser-core"` là hoàn toàn có thể xảy ra.

Cấu hình trên chỉ thể hiện định danh và publication mẫu; để xuất bản lên Maven Central thực tế vẫn cần cấu hình metadata, ký và plugin/phương thức upload phù hợp. Trước khi công bố, cần kiểm tra POM và tệp artifact được tạo để xác nhận GAV thực tế đúng như dự kiến.

### 7.3. Kiểm tra GAV trong pipeline phát hành

Pipeline nên lưu lại những giá trị sau trong log và release record:

| Thuộc tính | Ví dụ | Công dụng |
|---|---|---|
| Commit/tag nguồn | `a1b2c3d`, `v1.4.0` | Truy vết mã nguồn của lần build |
| GAV công bố | `com.example.platform:parser-core:1.4.0` | Định danh dependency công khai |
| Namespace publisher | `com.example.platform` | Kiểm tra quyền sở hữu khi publish |
| Artifact và metadata | `.jar`, `.pom`, sources, Javadoc | Kiểm tra bộ tệp của release |
| Chữ ký/checksum | Theo chính sách công bố | Kiểm tra tính toàn vẹn và nguồn gốc ký |
| Trạng thái Central | Đã được chấp nhận/công bố và phân giải được | Phân biệt build thành công với publish thành công |

Có thể thiết lập kiểm tra trước publish: từ chối upload nếu GAV không khớp cấu hình release, phiên bản chưa được phê duyệt, thiếu quyền namespace hoặc release trùng với phiên bản đã tồn tại. Điều này ngăn một refactor trong Git vô tình trở thành thay đổi định danh trên Maven Central.

## 8. Tình huống minh họa và quyết định phù hợp

**Tình huống A — Đổi tên thương hiệu, API giữ nguyên.** Repository `json-tools` được đổi thành `data-kit`. GAV `com.example:json-tools:2.2.0` đã có nhiều consumer. Nhóm muốn phát hành bản vá tiếp theo.

Quyết định hợp lý có thể là giữ `com.example:json-tools` và phát hành `2.2.1`; chỉ cập nhật tên hiển thị, mô tả và URL SCM của **phiên bản mới**. Điều đó giảm thiểu chi phí chuyển đổi cho consumer. Chỉ đổi artifactId nếu nhóm thực sự cần thay đổi định danh public.

**Tình huống B — Tách module.** Một thư viện `com.example:client-sdk` có thêm module HTTP và module JSON. Nhóm tạo `client-http` và `client-json` dưới cùng group, đồng thời quyết định `client-sdk` có tiếp tục là wrapper/aggregator hoặc ngừng phát triển không. Mỗi module mới cần GAV và thông báo rõ ràng; không thể giả định consumer cũ tự tìm được các module mới.

**Tình huống C — Chuyển namespace vì thay đổi quyền sở hữu.** Một maintainer cá nhân bàn giao thư viện cho tổ chức và muốn chuyển từ namespace cũ sang namespace công ty. Tổ chức phải xác minh namespace mới, phát hành tọa độ mới, đưa ra hướng dẫn nâng cấp và cân nhắc cách hỗ trợ tọa độ cũ phù hợp với quyền publish hiện còn.

**Tình huống D — Phát hiện lỗi ngay sau publish.** Bản `com.example:parser-core:1.4.0` có lỗi xử lý Unicode. Cách làm là sửa mã, kiểm thử, phát hành `1.4.1` (hoặc version mới phù hợp) dưới **cùng GA**, thông báo consumer nâng cấp; không ghi đè JAR và POM của `1.4.0`.

## 9. Bài thực hành: đánh giá một phương án đặt tên

Giả sử nhóm chuẩn bị công bố thư viện kết nối API có tên nội bộ **Phoenix 2026**, repository Git hiện là `phoenix-sdk-2026` và tên công ty có thể đổi trong năm tới. Nhóm đề xuất:

~~~text
com.currentbrand.phoenix:phoenix-sdk-2026:1.0.0
~~~

Trước khi xác nhận, hãy giải thích:

1. Ai có quyền xác minh namespace `com.currentbrand.phoenix`, và nhóm có thể duy trì quyền đó sau khi thương hiệu thay đổi không?
2. `phoenix-sdk-2026` có mô tả vai trò dài hạn của thư viện hay chỉ là tên chiến dịch?
3. Consumer phải sửa gì nếu sau sáu tháng đổi thành `client-core`? Những bản phát hành cũ sẽ được xử lý thế nào?
4. Nếu chỉ đổi tên Git repository, có lý do kỹ thuật bắt buộc nào phải đổi `groupId` hoặc `artifactId` không?
5. Pipeline cần kiểm tra những thông tin nào để chắc chắn tọa độ công bố trùng với tọa độ đã duyệt?

**Gợi ý:** Một phương án ít gắn với thời điểm hoặc tên chiến dịch, chẳng hạn `<namespace-được-sở-hữu>:api-client:1.0.0`, có thể giảm khả năng phải đổi GA trong tương lai. Tuy nhiên chỉ có thể chốt namespace sau khi xác nhận quyền sử dụng và xác minh theo quy trình Maven Central.

Đối với một thư viện JVM public, hãy coi `groupId:artifactId` như **địa chỉ mà consumer đã ghi vào hệ thống build của họ**. Phiên bản mới của cùng module được phân phối bằng một `version` mới; thay đổi địa chỉ cần quy trình di trú rõ ràng. Khi chọn GAV sớm, có chủ đích và giữ release bất biến, nhóm có thể phát hành bằng Maven, Gradle và CI/CD mà vẫn bảo đảm truy vết nguồn gốc và khả năng nâng cấp của consumer.
