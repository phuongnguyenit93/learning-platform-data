# Quản lý phiên bản Spring AI bằng BOM

Spring AI gồm nhiều thư viện và starter để kết nối mô hình chat, embedding, vector store và các thành phần liên quan. Các module này cần được dùng theo một bộ phiên bản tương thích. Nếu khai báo phiên bản riêng cho từng dependency, dự án dễ vô tình trộn các bản Spring AI khác nhau hoặc nâng một module mà quên module còn lại.

Spring AI cung cấp Bill of Materials (BOM) để quản lý phiên bản tập trung. Khi import BOM vào Maven hoặc Gradle, các dependency Spring AI được BOM quản lý có thể bỏ phần version tại từng khai báo. Nhờ đó, dự án chỉ cần chọn một phiên bản Spring AI tại một nơi và giữ các module trong cùng bộ phát hành.

Bài học này hướng dẫn cách cấu hình BOM, cách tổ chức dependency trong dự án Spring Boot, cách nâng phiên bản có kiểm soát và cách kiểm tra phiên bản thực tế mà công cụ build đã phân giải.

Sau bài học, bạn có thể:

- Giải thích BOM và vai trò của dependency management.
- Cấu hình Spring AI BOM trong Maven và Gradle.
- Phân biệt trách nhiệm quản lý phiên bản của Spring Boot BOM và Spring AI BOM.
- Kiểm tra dependency graph để tìm xung đột hoặc khai báo ghi đè.
- Nâng phiên bản Spring AI theo một quy trình có thể kiểm chứng.

## 1. BOM là gì?

Bill of Materials (BOM) là một POM có kiểu đóng gói `pom`, chứa các quy tắc quản lý phiên bản của một nhóm dependency. BOM cho biết phiên bản nào nên được dùng cho các thư viện thuộc cùng một bộ phát hành.

Trong Maven, BOM thường được import trong phần `dependencyManagement` với:

- `type` là `pom`.
- `scope` là `import`.

Sau khi import, Maven có thể lấy phiên bản đã quản lý cho các dependency tương ứng khi dự án khai báo chúng mà không ghi version trực tiếp.

Ví dụ, một dự án dùng nhiều thành phần Spring AI có thể cần:

| Thành phần | Mục đích |
|---|---|
| Spring AI model starter | Kết nối một provider chat hoặc embedding. |
| Spring AI core | Các abstraction và API chung của Spring AI. |
| Spring AI vector store integration | Tích hợp kho vector cụ thể. |
| Spring AI observability hoặc module bổ trợ | Hỗ trợ quan sát và các khả năng liên quan, tùy phiên bản. |

Các module có thể phụ thuộc lẫn nhau. BOM giúp giữ những module do Spring AI phát hành trong một bộ phiên bản đã được dự án lựa chọn, giảm nguy cơ lỗi do lệch phiên bản.

BOM không tự thêm tất cả thư viện vào ứng dụng. Nó quản lý phiên bản. Ứng dụng vẫn phải khai báo những dependency mà mã nguồn hoặc cấu hình thực sự sử dụng.

## 2. Phân biệt Spring Boot BOM và Spring AI BOM

Spring Boot và Spring AI có phạm vi quản lý phiên bản riêng:

| BOM | Trách nhiệm chính |
|---|---|
| Spring Boot dependency management | Quản lý phiên bản các dependency thuộc hệ sinh thái Spring Boot và những thư viện mà bản Boot đó quản lý. |
| Spring AI BOM | Quản lý phiên bản các artifact thuộc bộ Spring AI. |

Spring AI chạy trong ứng dụng Spring Boot, vì vậy cần chọn một bản Spring AI tương thích với dòng Spring Boot và Java mà dự án đang sử dụng. Hãy kiểm tra ma trận tương thích và ghi chú phát hành của đúng dòng Spring AI trước khi chọn phiên bản.

Nếu dự án dùng `spring-boot-starter-parent`, parent thường đã cung cấp dependency management cho Spring Boot. Dự án có thể import thêm Spring AI BOM trong `dependencyManagement`. Không nên tự ý đặt phiên bản riêng cho Spring Framework, Spring Boot hoặc các dependency nền tảng chỉ để xử lý một lỗi chưa được xác định.

Trong dự án không dùng Spring Boot parent, nhóm cần quyết định cách quản lý cả Boot BOM và Spring AI BOM. Hãy giữ các quy tắc đó tại một nơi trung tâm và kiểm tra dependency graph sau khi thay đổi, vì các BOM khác nhau có thể cùng quản lý một số dependency bắc cầu.

## 3. Cấu hình Spring AI BOM với Maven

### 3.1. Khai báo phiên bản tập trung

Trong `pom.xml`, đặt phiên bản Spring AI thành một property:

~~~xml
<properties>
    <java.version>YOUR_JAVA_VERSION</java.version>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>
~~~

Các giá trị trên là placeholder. Thay chúng bằng phiên bản Java và phiên bản Spring AI phù hợp với dòng Spring Boot của dự án.

Import BOM trong `dependencyManagement`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau đó khai báo starter mà ứng dụng cần trong `dependencies`. Ví dụ dưới đây minh họa một starter model; hãy dùng đúng artifact name của dòng Spring AI đã chọn:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Dependency không cần ghi version vì Maven tra cứu version đã được quản lý trong BOM. Nếu dự án dùng provider hoặc integration khác, thêm artifact tương ứng nhưng vẫn để BOM quản lý phiên bản.

### 3.2. Đặt BOM trong dự án nhiều module

Với Maven multi-module, có thể đặt property và BOM trong POM cha để các module con cùng kế thừa:

~~~xml
<!-- Parent pom.xml -->
<packaging>pom</packaging>

<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Module con chỉ khai báo dependency cần dùng:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Điều này hoạt động khi module con thực sự kế thừa POM cha có `dependencyManagement`. Chỉ khai báo một POM trong danh sách `<modules>` của aggregator không tự làm cho dependency management được kế thừa nếu quan hệ parent chưa được thiết lập.

### 3.3. Tránh ghi đè phiên bản không cần thiết

Khai báo version trực tiếp trong dependency có thể ghi đè phiên bản được quản lý:

~~~xml
<!-- Không nên làm nếu không có lý do tương thích đã được xác minh -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-core</artifactId>
    <version>ANOTHER_VERSION</version>
</dependency>
~~~

Khi một starter dùng phiên bản do BOM quản lý nhưng một module Spring AI khác bị ghim ở phiên bản khác, dependency graph có thể chứa các module không cùng bộ phát hành. Chỉ override khi release note, hướng dẫn tương thích hoặc kết quả điều tra xác nhận đó là lựa chọn cần thiết. Ghi lại lý do và thêm kiểm thử để phát hiện hồi quy.

## 4. Cấu hình Spring AI BOM với Gradle

Gradle hỗ trợ import Maven BOM bằng dependency platform. Có thể khai báo phiên bản trong `gradle.properties`:

~~~properties
springAiVersion=YOUR_COMPATIBLE_SPRING_AI_VERSION
~~~

Trong `build.gradle` dùng Groovy DSL:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    )

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
~~~

Với Kotlin DSL trong `build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(
        platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")
    )

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

`platform(...)` đưa các dependency constraint từ BOM vào cấu hình Gradle. Các dependency Spring AI được BOM quản lý có thể bỏ version ở khai báo riêng.

Với dự án nhiều module, hãy đưa phiên bản vào một nơi dùng chung, chẳng hạn convention plugin, version catalog hoặc cấu hình build dùng chung. Đảm bảo mỗi module có dùng Spring AI đều nhận cùng platform. Đừng giả định rằng khai báo platform trong một module tự động áp dụng cho mọi module khác.

Gradle cũng có `enforcedPlatform(...)`, nhưng cơ chế này ép các phiên bản trong platform mạnh hơn và có thể ảnh hưởng đến dependency được khai báo bởi thành phần khác. Chỉ dùng khi nhóm hiểu rõ tác động và thực sự cần ép phiên bản. Với cấu hình thông thường, bắt đầu bằng `platform(...)` rồi kiểm tra kết quả phân giải.

## 5. Chọn phiên bản Spring AI phù hợp

Không nên chọn phiên bản chỉ vì đó là số mới nhất nhìn thấy trong một ví dụ. Cần đối chiếu ít nhất các yếu tố:

1. **Spring Boot:** dòng Spring AI được chọn có hỗ trợ phiên bản Boot mà ứng dụng đang dùng không?
2. **Java:** phiên bản Java tối thiểu của bản Spring AI và Boot có phù hợp với toolchain của dự án không?
3. **Provider và integration:** starter hoặc vector store mà ứng dụng cần có tồn tại trong dòng phát hành đó không?
4. **API:** các class, method và tên artifact mà mã nguồn sử dụng có còn tương thích không?
5. **Vận hành:** provider có hỗ trợ tính năng cần thiết, giới hạn token, streaming và structured output theo cấu hình dự kiến không?

Đọc tài liệu phát hành và hướng dẫn migration của phiên bản mục tiêu trước khi thay đổi. Tên starter và cách cấu hình có thể thay đổi giữa các dòng phát hành lớn. Ví dụ, không nên sao chép artifact name từ một hướng dẫn cũ mà không kiểm tra nó có thuộc đúng dòng Spring AI đang dùng hay không.

Giữ một phiên bản ổn định trong môi trường phát triển và CI. Tránh dùng phiên bản động hoặc snapshot trong build phát hành nếu nhóm không có quy trình kiểm soát tính thay đổi của artifact.

## 6. Kiểm tra phiên bản đã được phân giải

Phiên bản trong file build là cấu hình mong muốn. Phiên bản thực tế cần được xác minh qua dependency graph mà Maven hoặc Gradle đã phân giải.

### 6.1. Với Maven

Xem dependency tree của Spring AI:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

Xem POM hiệu lực để kiểm tra `dependencyManagement`, property và cấu hình được kế thừa:

~~~bash
mvn help:effective-pom
~~~

Khi cần tập trung vào dependency tree đầy đủ, bỏ bộ lọc `-Dincludes` hoặc điều chỉnh bộ lọc theo group/artifact cần điều tra.

### 6.2. Với Gradle

Xem dependency tree của runtime:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Tìm lý do một dependency Spring AI được chọn ở phiên bản cụ thể:

~~~bash
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

Trên Windows PowerShell, có thể chạy lệnh Gradle wrapper trên một dòng:

~~~powershell
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

Hãy kiểm tra cả compile và runtime configuration nếu chúng có thể phân giải dependency khác nhau. Đặc biệt chú ý các dòng thể hiện phiên bản được chọn, phiên bản bị loại và nguyên nhân lựa chọn.

## 7. Nâng cấp Spring AI theo quy trình

Nâng phiên bản nên là một thay đổi có phạm vi rõ ràng:

1. Ghi nhận phiên bản Spring Boot, Java và Spring AI hiện tại.
2. Chọn phiên bản mục tiêu sau khi kiểm tra tương thích và release notes.
3. Thay đổi property phiên bản Spring AI tại nơi trung tâm.
4. Xem lại tên artifact, cấu hình provider, API đã deprecated hoặc thay đổi.
5. Đồng bộ và kiểm tra dependency graph để tìm phiên bản bị override hoặc xung đột.
6. Chạy compile, unit test và integration test liên quan.
7. Kiểm tra lời gọi thực tế đến provider: chat, streaming, structured output và các integration ứng dụng đang dùng.
8. Ghi lại phiên bản đã xác minh trong tài liệu triển khai và phát hành.

Nếu nâng phiên bản Spring Boot cùng lúc với Spring AI, hãy cân nhắc tách thành các thay đổi nhỏ khi có thể. Khi có lỗi, thay đổi từng nhóm giúp xác định nguyên nhân dễ hơn. Nếu bắt buộc nâng cùng lúc, phải kiểm tra tương thích của cả bộ phiên bản và lưu lại dependency graph trước/sau.

Trong CI, nên chạy build sạch để phát hiện vấn đề mà cache cục bộ có thể che khuất. Với Gradle, dependency locking có thể giúp giữ phiên bản đã phân giải ổn định giữa các lần build. Với Maven, cần bảo đảm property và POM cha được quản lý trong repository, đồng thời kiểm tra kết quả dependency resolution trong pipeline.

## 8. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Maven không tìm thấy version cho dependency Spring AI | BOM chưa được import đúng vị trí, sai tọa độ hoặc module không kế thừa POM cha. | Xem effective POM; kiểm tra `dependencyManagement`, `type`, `scope` và quan hệ parent. |
| Artifact không tồn tại | Tên starter không thuộc dòng Spring AI đang chọn hoặc tọa độ bị viết sai. | Tra cứu danh sách artifact của đúng release; không thay bằng tên lấy từ hướng dẫn cũ một cách suy đoán. |
| Hai module Spring AI có version khác nhau | Có khai báo version trực tiếp, BOM khác hoặc dependency management ở module con ghi đè. | Xem dependency tree/insight; loại bỏ override không cần thiết và tập trung quản lý version. |
| Lỗi `NoSuchMethodError` hoặc `ClassNotFoundException` | Các thư viện runtime không tương thích hoặc class đã đổi giữa các phiên bản. | Xác định JAR thực tế trong runtime graph; đồng bộ BOM và kiểm tra migration guide. |
| Build thành công nhưng chạy lỗi khi gọi provider | Khác biệt cấu hình, starter hoặc khả năng provider; có thể thiếu biến môi trường hay model không hỗ trợ tính năng. | Kiểm tra cấu hình provider, secret, log đã che dữ liệu và integration test. |
| IDE hiển thị dependency cũ | Project model hoặc cache của IDE chưa được đồng bộ. | Reload Maven/Gradle project, sau đó xác minh bằng lệnh build trong terminal. |

Không xử lý lỗi phiên bản bằng cách thêm nhiều version override cùng lúc. Trước tiên hãy tìm dependency nào đưa phiên bản không mong muốn vào graph, sau đó sửa tại nguồn quản lý phù hợp.

## 9. Các nguyên tắc quản lý phiên bản trong nhóm

- Chỉ định một nguồn quản lý phiên bản Spring AI cho toàn dự án.
- Dùng cùng một BOM cho các module Spring AI trong một ứng dụng, trừ khi có ngoại lệ đã được phân tích và ghi lại.
- Không ghim version riêng cho từng starter nếu BOM đã quản lý dependency đó.
- Không nâng riêng một module Spring AI lên bản khác chỉ để thử sửa lỗi mà chưa kiểm tra tương thích.
- Ghi lại phiên bản Spring Boot, Spring AI, Java và provider trong tài liệu build hoặc release.
- Kiểm tra dependency graph trong CI sau khi thay đổi BOM.
- Đọc release notes và migration guide trước khi nâng dòng phiên bản lớn.
- Dùng secret ngoài file build để quản lý API key; BOM không quản lý cấu hình xác thực của provider.

## 10. Bài tập thực hành

Tạo một ứng dụng Spring Boot nhỏ sử dụng một chat model qua Spring AI:

1. Xác định phiên bản Spring Boot và Java mà dự án đang dùng.
2. Chọn một phiên bản Spring AI tương thích từ tài liệu phát hành.
3. Import `spring-ai-bom` trong Maven hoặc khai báo `platform(...)` trong Gradle.
4. Thêm starter của provider mà ứng dụng sử dụng, không ghi version riêng nếu BOM đã quản lý.
5. Viết một service gọi `ChatClient` để gửi câu hỏi thử nghiệm.
6. Chạy dependency tree hoặc dependency insight và ghi lại phiên bản Spring AI được phân giải.
7. Thử tạm tạo một khai báo version riêng cho một module Spring AI trong nhánh thử nghiệm; quan sát dependency graph thay đổi ra sao, sau đó bỏ override.
8. Nâng property BOM sang một bản tương thích mới trong nhánh thử nghiệm, đọc release notes và chạy lại kiểm thử.

Kết quả cần có là file build dùng BOM tại một nơi, dependency graph đã xác minh, cùng ghi chú ngắn về phiên bản Boot/Java/Spring AI và các bài kiểm tra đã chạy.

## 11. Những điểm cần nhớ

- BOM quản lý phiên bản dependency theo một bộ; nó không tự thêm thư viện vào ứng dụng.
- Spring Boot BOM và Spring AI BOM có phạm vi quản lý khác nhau; cần chọn các phiên bản tương thích.
- Maven import BOM trong `dependencyManagement` với `type=pom` và `scope=import`.
- Gradle có thể dùng `platform("org.springframework.ai:spring-ai-bom:...")` để nhận dependency constraints.
- Tập trung version tại property hoặc cấu hình dùng chung và tránh override không có căn cứ.
- Dependency tree và effective POM/dependency insight cho biết phiên bản build thực sự chọn.
- Sau khi nâng BOM, cần kiểm tra release notes, dependency graph, build và integration với provider.
