# Chọn phiên bản Java, Spring Boot và Spring AI tương thích

## 1. Vì sao cần chọn một bộ phiên bản tương thích?

Khi xây dựng ứng dụng **Spring AI MCP**, việc chọn phiên bản không chỉ là quyết định dùng JDK nào mới nhất. Ứng dụng cần đồng thời tương thích ở nhiều lớp:

- **Java/JDK**: quyết định phiên bản bytecode, khả năng biên dịch và môi trường chạy.
- **Spring Boot và Spring Framework**: cung cấp vòng đời ứng dụng, dependency management, auto-configuration, HTTP stack và tích hợp Spring Security.
- **Spring AI**: cung cấp `ChatClient`, các thành phần tích hợp mô hình, cơ chế tool calling và những starter MCP.
- **MCP Java SDK và transport**: được Spring AI tích hợp để ứng dụng đóng vai trò MCP Server hoặc MCP Client, công bố/tiêu thụ tools, resources và prompts.
- **Maven hoặc Gradle**: cần đủ mới để làm việc với JDK và phiên bản plugin Spring Boot được chọn.

Một dự án có thể **biên dịch được nhưng vẫn không kết nối được MCP Server**, chẳng hạn hai phía dùng transport hoặc endpoint không khớp. Ngược lại, một ứng dụng MCP Client cấu hình đúng vẫn có thể lỗi khi khởi động nếu Spring AI và Spring Boot kéo vào các phiên bản thư viện không tương thích. Vì thế phải kiểm tra cả **tương thích phụ thuộc lúc build** lẫn **tương thích giao thức lúc chạy**.

Trong chương *Chuẩn bị môi trường và cấu hình dự án*, mục tiêu bài học là xây dựng một quy trình chọn, khóa và xác minh bộ phiên bản trước khi thực hành tạo MCP Server, MCP Client và tích hợp `ChatClient`.

Sau bài học, bạn có thể:

1. Phân biệt yêu cầu tối thiểu của JDK với phiên bản JDK được khuyến nghị cho dự án.
2. Chọn nhánh Spring Boot dựa trên ma trận hỗ trợ của bản Spring AI định dùng.
3. Khóa các phiên bản phụ thuộc qua BOM để tránh sai lệch giữa các starter MCP.
4. Cấu hình Maven hoặc Gradle nhất quán cho server và client.
5. Nhận diện lỗi do JDK, dependency, auto-configuration và transport MCP.

## 2. Năm lớp cần kiểm tra trước khi chọn phiên bản

```mermaid
flowchart TD
    A[Yêu cầu ứng dụng MCP] --> B[Chọn JDK được hỗ trợ]
    B --> C[Chọn Spring Boot theo nhánh tương thích]
    C --> D[Chọn bản Spring AI GA và import BOM]
    D --> E[Chọn MCP starter và transport]
    E --> F[Kiểm tra build và khởi động]
    F --> G[Kiểm tra kết nối, công bố tool và gọi tool]
    G --> H{Có lỗi tương thích?}
    H -->|Có| C
    H -->|Không| I[Khóa phiên bản và ghi lại cấu hình]
```

### 2.1. Java: kiểm tra cả JDK để build và runtime

**Java 17** là mức nền tảng quan trọng của Spring Boot 3.x. **Java 21** là một lựa chọn LTS phổ biến cho ứng dụng mới nếu hệ sinh thái triển khai đã hỗ trợ. Các JDK LTS mới hơn, như **Java 25**, chỉ nên chọn khi nhánh Spring Boot, plugin build, thư viện phụ thuộc và môi trường vận hành của dự án đã được xác nhận tương thích.

| Tiêu chí | Java 17 | Java 21 | Java LTS mới hơn |
|---|---|---|---|
| Mục tiêu thường gặp | Duy trì khả năng tương thích rộng với dự án Spring Boot 3.x | Dự án mới có hạ tầng chuẩn hóa trên JDK 21 | Dự án muốn áp dụng runtime mới sau khi đã xác minh hệ sinh thái |
| Điểm cần kiểm tra | Runtime và build đều dùng 17 hoặc bản cao hơn có hỗ trợ | Maven/Gradle, IDE, image container và thư viện phải hỗ trợ 21 | Xem yêu cầu chính thức của Boot, Gradle/Maven plugin và mọi dependency |
| Lưu ý | Không đồng nghĩa Spring AI nào cũng chạy với mọi bản Boot 3.x | Không nên tự tăng mức bytecode nếu nơi triển khai chỉ chạy Java 17 | Không suy ra tương thích từ việc ứng dụng đơn giản đã chạy được |

**Ba phiên bản Java cần phân biệt:**

1. JDK chạy Maven/Gradle: có thể xem bằng `mvn -version` hoặc `./gradlew -version`.
2. Mức biên dịch của dự án (`java.version`, `maven.compiler.release`, Gradle toolchain): quyết định API Java và bytecode đầu ra.
3. JVM thực thi ứng dụng: nằm trên máy chủ, Docker image hoặc nền tảng cloud.

Ví dụ, biên dịch thành bytecode Java 21 nhưng chạy trên runtime Java 17 có thể dẫn đến `UnsupportedClassVersionError`. Đặt JDK trong IDE không có nghĩa cấu hình CI và container cũng đã thay đổi.

### 2.2. Spring Boot: chọn theo nhánh mà Spring AI hỗ trợ

Spring AI là một dự án tích hợp sâu vào Spring Boot. Auto-configuration, starter, Spring Framework và nhiều thư viện transitively phụ thuộc vào nhánh Boot. Không nên tự suy luận rằng bản Spring AI mới nhất sẽ chạy với mọi phiên bản Boot đang có.

Khi chọn Boot:

- Kiểm tra **System Requirements** và **Getting Started** của chính phiên bản Spring AI định dùng.
- Đọc release notes của Spring AI, nhất là các ghi chú về Boot 3.x/4.x, đổi tên starter hoặc thay đổi module.
- Chọn một **bản vá (patch) được duy trì** trong nhánh Boot được Spring AI hỗ trợ, đồng thời áp dụng quy định cập nhật bảo mật của tổ chức.
- Tránh trộn các module Spring Boot hoặc Spring Framework từ nhiều nhánh chính. Không nâng riêng `spring-context` hay `spring-web` để “vá” lỗi dependency nếu chưa hiểu dependency management của Boot.

Từ Spring Boot 3, phần lớn API Java EE chuyển sang namespace **Jakarta (`jakarta.*`)**. Mã hoặc dependency cũ còn sử dụng `javax.*` có thể cần nâng cấp; thay đổi JDK một mình không giải quyết được khác biệt này.

### 2.3. Spring AI: quản lý theo release train và BOM

Spring AI có vòng đời phiên bản riêng với Spring Boot. Một phiên bản Spring AI có thể hỗ trợ một hoặc một số nhánh Boot xác định, đồng thời quản lý nhiều module như ChatClient, model starter, tool callback, MCP Server và MCP Client.

**BOM (Bill of Materials)** `org.springframework.ai:spring-ai-bom` là nơi khóa tập phiên bản nhất quán của các module Spring AI. Sử dụng một BOM chung cho các module thay vì đặt số phiên bản độc lập cho từng `spring-ai-*` starter.

**Bản phát hành cần phân biệt:**

| Loại | Ý nghĩa | Quy tắc sử dụng |
|---|---|---|
| GA / Stable, ví dụ `1.0.0` | Bản phát hành ổn định của dòng đó | Ưu tiên cho môi trường yêu cầu tái lập build và bảo trì |
| Milestone / RC | Bản tiền phát hành nhằm thử tính năng | Chỉ dùng khi cần tính năng cụ thể, hiểu rõ rủi ro và repository tương ứng |
| SNAPSHOT | Bản phát triển có thể thay đổi | Tránh dùng làm nền tảng mặc định cho ứng dụng production |

**BOM không thay thế ma trận tương thích:** BOM giúp đồng bộ các module Spring AI, còn Spring Boot parent/BOM quản lý phần lớn dependency của hệ sinh thái Boot. Cả hai phải thuộc các nhánh đã được nhà phát hành xác nhận hỗ trợ lẫn nhau.

### 2.4. MCP starter: đúng vai trò và HTTP stack

| Vai trò | Starter thường gặp trong dòng Spring AI 1.x | Mục đích |
|---|---|---|
| MCP Server chạy với Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Công bố khả năng MCP qua HTTP trên ứng dụng Spring MVC |
| MCP Server dùng WebFlux | `spring-ai-starter-mcp-server-webflux` | Công bố khả năng MCP trên stack reactive |
| MCP Client | `spring-ai-starter-mcp-client` | Kết nối và tiêu thụ MCP Server |
| ChatClient gọi mô hình | Starter model tương ứng với provider | Cung cấp mô hình AI để hội thoại và chọn tool |

Tên artifact có thể thay đổi giữa các nhánh lớn của Spring AI; luôn tra **tài liệu và danh sách artifact của phiên bản bạn đã khóa**. Không kết hợp cả hai server HTTP starter MVC và WebFlux theo thói quen nếu dự án chỉ cần một web stack. Khi triển khai MCP Server bằng `stdio`, chọn loại starter/server phù hợp với transport đó thay vì mặc định dùng bản WebMVC.

### 2.5. MCP protocol và transport: tương thích ở runtime

Spring AI sử dụng các thành phần SDK MCP để thực hiện giao tiếp. Tương thích của Java, Boot và Spring AI **không đảm bảo** client kết nối được với mọi server MCP bất kỳ.

- **stdio** thích hợp khi MCP Server chạy như tiến trình con ở cùng môi trường với host; kiểm tra cách khởi chạy process và phân luồng stdin/stdout.
- **Streamable HTTP** thích hợp cho server triển khai từ xa; cả hai phía cần hỗ trợ cùng kiểu transport và endpoint tương ứng.
- **HTTP + SSE đời trước** có thể xuất hiện ở tài liệu, dự án cũ; không mặc nhiên thay thế được cho Streamable HTTP.
- Client/server còn cần thống nhất phiên bản giao thức được SDK thương lượng, cách khởi tạo phiên và những capability được công bố.

Vì thế, kết luận “tương thích” chỉ hoàn chỉnh sau khi MCP Client có thể khởi tạo kết nối, liệt kê công cụ và gọi thành công một tool thật.

## 3. Chọn bộ phiên bản theo quy trình có thể kiểm chứng

### 3.1. Bắt đầu từ tài liệu phiên bản chính thức

Trước khi tạo project, thực hiện theo thứ tự:

1. Chọn phiên bản **Spring AI GA** có chức năng MCP Server/Client và transport dự án cần.
2. Mở tài liệu **đúng phiên bản Spring AI** đó, xác định nhánh Spring Boot được hỗ trợ.
3. Chọn một bản patch Spring Boot thuộc nhánh hỗ trợ, rồi kiểm tra yêu cầu JDK và build tool của Boot.
4. Chọn JDK LTS phù hợp với yêu cầu tối thiểu và hạ tầng chạy thật.
5. Import Spring AI BOM tương ứng; sử dụng dependency/starter đúng tên trong cùng nhánh Spring AI.
6. Kiểm tra kết nối thực tế giữa MCP Client và MCP Server, ghi lại cấu hình đã xác nhận.

Các nguồn tra cứu cần đối chiếu tại thời điểm tạo dự án:

- [Spring AI Reference](https://docs.spring.io/spring-ai/reference/) — trang tài liệu, phần Getting Started, MCP và mục version-specific.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases) — release notes, breaking changes và migration guide.
- [Spring Boot System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — phiên bản Java và yêu cầu môi trường cho dòng Boot đang xem.
- [Spring Initializr](https://start.spring.io/) — cách tạo project Boot mới với plugin và cấu hình build phù hợp.

Không lấy một dòng ví dụ cũ trên blog làm ma trận tương thích cho ngày hiện tại: ví dụ có thể hợp lệ tại thời điểm viết nhưng không còn là nhánh đang được duy trì.

### 3.2. Ví dụ chọn bộ phiên bản để học

Một **cấu hình minh họa có phiên bản cố định** cho việc tìm hiểu nhánh Spring AI 1.0 là:

| Thành phần | Phiên bản ví dụ | Lý do chọn cho bài thực hành |
|---|---|---|
| Java | `17` | Mức nền tảng phổ biến của Spring Boot 3.x; không đòi hỏi hạ tầng JDK mới |
| Spring Boot | `3.4.5` | Một bản patch cụ thể thuộc nhánh Boot 3.4 |
| Spring AI | `1.0.0` | Bản GA của dòng Spring AI 1.0, có các starter MCP |
| Maven | Bản đáp ứng yêu cầu của Spring Boot 3.4 | Dùng Spring Boot parent và Spring AI BOM để quản lý dependency |
| MCP transport | Streamable HTTP nếu hai phía hỗ trợ | Thuận tiện minh họa hai ứng dụng Spring chạy tách biệt |

Đây là **ví dụ lịch sử để đọc cấu trúc cấu hình**, không phải danh sách phiên bản mới nhất hoặc khuyến nghị bảo mật cho môi trường production năm 2026. Khi triển khai thật, phải đối chiếu lại ma trận hỗ trợ, bản vá còn được duy trì và tính khả dụng của transport trong **đúng bản SDK/starter** đã chọn. Nếu tài liệu phiên bản yêu cầu một bộ khác, ưu tiên bộ đã được công bố và thử nghiệm đó.

### 3.3. Những tổ hợp không được tự coi là tương thích

| Tổ hợp | Cách đánh giá |
|---|---|
| JDK 17 + Boot 3.x + Spring AI thuộc nhánh đã xác nhận hỗ trợ Boot đó | Ứng viên hợp lý; xác minh starter, bản patch và build thực tế |
| JDK 21 + Boot 3.x + Spring AI thuộc nhánh hỗ trợ Boot đó | Ứng viên hợp lý khi runtime, Maven/Gradle và thư viện cùng hỗ trợ 21 |
| Boot 4.x + Spring AI 1.x | Không giả định tương thích chỉ vì là các bản Spring; phải có công bố hỗ trợ cụ thể |
| Boot 3.x + Spring AI 2.x | Không giả định tương thích; xem yêu cầu của dòng Spring AI 2.x tương ứng |
| Trộn nhiều phiên bản starter Spring AI khác nhau | Tránh; dùng cùng một BOM và kiểm tra dependency tree |
| Bản GA của client + server dùng MCP transport không tương thích | Build có thể thành công nhưng kết nối hoặc handshake vẫn thất bại |

Mỗi dự án nên lưu một **bộ phiên bản đã xác nhận**, thay vì một công thức mơ hồ kiểu “Java 17 trở lên, Spring Boot mới nhất, Spring AI mới nhất”.

## 4. Cấu hình Maven nhất quán cho dự án Spring AI MCP

### 4.1. Mẫu `pom.xml` của một MCP Server dùng Spring MVC

Ví dụ sau thể hiện cách khóa **Spring Boot parent**, **Java release** và **Spring AI BOM**. Đây là mẫu thực hành với bộ phiên bản ở mục 3.2; hãy đổi cả bộ theo ma trận hỗ trợ nếu dự án chọn nhánh khác.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.5</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>orders-mcp-server</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.0.0</spring-ai.version>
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

    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Các thành phần đáng chú ý:

- `spring-boot-starter-parent` quản lý nhiều phiên bản Spring, plugin và mặc định build theo nhánh Boot đã chọn.
- `<java.version>` quy định phiên bản Java mục tiêu theo quy ước của Spring Boot parent; cần bảo đảm JDK thực thi build có thể tạo bytecode tương ứng.
- `spring-ai-bom` khóa các phiên bản module Spring AI, nên không gắn `<version>` riêng vào `spring-ai-starter-mcp-server-webmvc`.
- Dùng starter MCP Server MVC cho ví dụ HTTP; nếu chạy trên WebFlux hoặc stdio, kiểm tra và chọn starter đúng loại.

### 4.2. Mẫu dependency cho MCP Client và `ChatClient`

Ở ứng dụng `support-assistant`, giữ **cùng chính sách phiên bản** như server. Thay dependency MCP Server bằng starter MCP Client; nếu cần gọi mô hình AI, thêm model starter đúng với provider mà dự án sử dụng.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>

    <!-- Chọn thêm đúng model starter đã được hỗ trợ trong BOM,
         ví dụ starter cho OpenAI nếu ứng dụng thực sự dùng OpenAI. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Đoạn trên là **phần `<dependencies>`** để đặt trong `pom.xml` của client, dùng cùng cấu trúc parent/properties/BOM như server. Không đưa tên artifact tùy ý vào cấu hình; kiểm tra tên chính xác trong tài liệu nhánh Spring AI đã chọn và chỉ thêm starter model phù hợp với hệ thống của bạn.

Đối với project nhiều module, đặt `java.version`, phiên bản Boot và `spring-ai.version` ở một **parent chung** hoặc cấu hình build tập trung. Không để `orders-mcp-server` dùng Spring AI 1.x trong khi `support-assistant` vô tình nhận một SDK/transport khác mà chưa thử tương thích.

### 4.3. Kiểm tra Maven đang dùng phiên bản nào

```bash
java -version
mvn -version
mvn help:effective-pom
mvn dependency:tree
mvn -DskipTests package
```

- `mvn -version` cho biết Java mà Maven dùng, có thể khác với terminal hoặc IDE.
- `help:effective-pom` giúp thấy các phiên bản được kế thừa từ parent và dependency management.
- `dependency:tree` giúp phát hiện nhiều phiên bản của Spring, Spring AI hoặc MCP SDK trên classpath.
- `package` xác nhận các dependency được phân giải và mã ứng dụng biên dịch; sau bước này vẫn phải kiểm tra runtime MCP.

Nếu doanh nghiệp dùng Maven Wrapper (`./mvnw` trên Unix hoặc `mvnw.cmd` trên Windows), ưu tiên wrapper để CI và máy phát triển dùng cùng bản Maven đã được dự án xác định. Các lệnh này là **gợi ý để người học tự chạy** trong dự án thực tế.

## 5. Cấu hình Gradle theo cùng nguyên tắc

Với Gradle Groovy DSL, một bản minh họa cho ứng dụng MCP Server MVC có thể như sau:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.5'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'dev.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

ext {
    springAiVersion = '1.0.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    }
}

dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-mcp-server-webmvc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

`io.spring.dependency-management` ở đây dùng để import BOM vào cơ chế quản lý dependency của Gradle. Khi dùng Gradle Kotlin DSL hoặc cơ chế Gradle platform/BOM khác, cú pháp sẽ khác, nhưng nguyên tắc không đổi: **một nguồn quản lý phiên bản Spring AI, một plugin Boot tương thích và toolchain Java rõ ràng**.

Thực hành kiểm tra:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew build
```

Trên Windows PowerShell có thể dùng `./gradlew.bat` thay `./gradlew`. Trước khi dùng phiên bản Gradle Wrapper cụ thể, đối chiếu tài liệu yêu cầu Gradle của plugin Spring Boot và khả năng chạy trên JDK mà CI sử dụng; Gradle toolchain cho Java biên dịch không tự giải quyết mọi vấn đề nếu bản Gradle chạy trên JDK không được hỗ trợ.

## 6. Xác minh runtime MCP sau khi build thành công

### 6.1. Một kịch bản kiểm tra hai ứng dụng

Giả sử có `orders-mcp-server` và `support-assistant`:

1. **Server:** công bố tool chỉ đọc `getOrderStatus(orderId)` từ một Spring service với dữ liệu giả lập.
2. **Client:** cấu hình cùng loại transport với server, kết nối tới endpoint thật và khởi tạo MCP Client.
3. **Discovery:** kiểm tra client nhìn thấy tên tool, mô tả và schema của `orderId`.
4. **Invocation:** gọi tool với `orderId` hợp lệ; xác nhận kết quả từ server đúng với dữ liệu mẫu.
5. **ChatClient:** nếu client đã gắn tool callback và có model starter, hỏi mô hình “Đơn A123 đang ở trạng thái nào?” và quan sát đường đi qua tool.
6. **Negative test:** dừng server hoặc đổi endpoint, xác minh ứng dụng báo lỗi thay vì tự tạo câu trả lời giả về trạng thái đơn hàng.

```mermaid
sequenceDiagram
    participant A as Support Assistant
    participant C as MCP Client
    participant S as MCP Server
    participant O as OrderService
    A->>C: Khởi tạo kết nối và khám phá tool
    C->>S: Initialize / list tools
    S-->>C: Capabilities / getOrderStatus
    A->>C: Gọi getOrderStatus(A123)
    C->>S: Tool call
    S->>O: Tra cứu và kiểm tra quyền
    O-->>S: Trạng thái đơn
    S-->>C: Tool result
    C-->>A: Kết quả cho ChatClient
```

Nếu bài thực hành dùng MCP qua HTTP, hãy kiểm tra **URL gốc, đường dẫn MCP, cổng, transport và thiết lập xác thực** theo tài liệu của starter phiên bản đã khóa. URL cấu hình không phải lúc nào cũng trùng với endpoint mặc định khi đổi starter hoặc transport. Nếu hai ứng dụng không thể bắt tay giao thức, không nên vội kết luận rằng phiên bản Java là nguyên nhân.

### 6.2. Bộ tiêu chí quyết định “tương thích”

| Mức kiểm tra | Câu hỏi xác minh | Bằng chứng mong đợi |
|---|---|---|
| Môi trường | JDK build và JDK runtime có hỗ trợ ứng dụng? | `java -version`, `mvn -version`/Gradle, image runtime |
| Dependency | Spring Boot, Spring AI, starter được quản lý thống nhất? | Effective POM hoặc dependency graph có phiên bản được kiểm soát |
| Khởi động | Spring context có tạo đúng bean cần thiết? | Server/client khởi động và bean được cấu hình đúng |
| Giao thức | Client có bắt tay được với server? | Initialize thành công, capability phù hợp |
| Khả năng MCP | Có discover và gọi được tool? | Tool hiện đúng tên/schema; kết quả hợp lệ |
| Tích hợp AI | ChatClient có sử dụng dữ liệu tool? | Câu trả lời dựa vào kết quả thực và xử lý lỗi rõ ràng |
| Bảo mật | Quyền đọc dữ liệu và thao tác có được kiểm tra? | Người dùng không có quyền bị từ chối bởi backend |

## 7. Lỗi thường gặp khi chọn sai phiên bản

| Triệu chứng | Khả năng cần điều tra | Hướng kiểm tra |
|---|---|---|
| `UnsupportedClassVersionError` | Bytecode build cao hơn JVM runtime | So sánh Java target, JDK của Maven/Gradle, image/container và JVM lúc chạy |
| `NoSuchMethodError` hoặc `ClassNotFoundException` | Dependency bị trộn nhánh, API đã thay đổi hoặc artifact không phù hợp | Xem dependency tree, effective POM và release notes; bỏ override phiên bản tùy tiện |
| Không tìm thấy artifact Spring AI | Tên starter khác ở nhánh được chọn; bản chưa phát hành trên repo đang dùng | Xác minh tọa độ artifact, BOM, Maven Central và repository của loại bản phát hành |
| Lỗi liên quan `javax.*` và `jakarta.*` | Mã cũ hoặc thư viện cũ không tương thích Spring Boot 3+ | Nâng API/thư viện theo Boot migration guide |
| Thiếu bean `ChatClient.Builder` hoặc model | Chưa thêm/cấu hình model starter hoặc auto-configuration không áp dụng | Xem starter model, điều kiện tạo bean, log startup và cấu hình credential |
| MCP Client không thấy tools | Sai starter, thiếu đăng ký tool, sai cấu hình client, capability không khớp | Xem danh sách tool phía server và log discover phía client |
| HTTP 404, handshake thất bại | Sai cổng/endpoint/transport, proxy hoặc phiên bản giao thức không tương thích | Đối chiếu URL thực tế và transport hỗ trợ ở cả hai phía |
| Server chạy nhưng gọi tool lỗi | Lỗi logic nghiệp vụ, phân quyền, schema, timeout hoặc API phía sau | Xem log backend và kiểm thử tool độc lập với LLM |

**Cách xử lý có thứ tự:** bắt đầu từ JDK và dependency graph → xác nhận ứng dụng khởi động → xác nhận endpoint/transport → thử MCP discovery → thử tool call → mới kiểm tra hành vi `ChatClient`. Trình tự này giúp tránh sửa nhầm prompt, quyền hoặc mô hình cho một lỗi thực chất nằm ở classpath.

### Tình huống phân tích

Một nhóm nâng Spring Boot từ 3.x lên 4.x nhưng giữ nguyên Spring AI 1.x vì Maven vẫn tải được các artifact. Sau nâng cấp, ứng dụng báo lỗi tạo bean trong quá trình startup. **Không nên** đoán rằng API key của mô hình đã sai. Bước đầu tiên là kiểm tra release notes của Spring AI 1.x có hỗ trợ Boot 4.x hay không, đối chiếu thư viện transitively và xây dựng một tổ hợp được công bố tương thích. Build thành công ở bước tải artifact không phải bằng chứng về khả năng tương thích runtime.

Một nhóm khác dùng Java 21 để build nhưng image production chỉ có Java 17. Khi triển khai, ứng dụng báo `UnsupportedClassVersionError`. Khắc phục bằng cách thống nhất Java target với runtime hoặc nâng image runtime có hỗ trợ, rồi kiểm tra lại toàn bộ dependency. Thay phiên bản Spring AI không giải quyết đúng nguyên nhân.

## 8. Quy trình nâng cấp mà không làm đứt tích hợp MCP

Khi cần cập nhật phiên bản vì bảo mật hoặc một tính năng MCP mới, nên áp dụng các bước sau:

1. **Ghi bộ phiên bản hiện tại:** Java, Boot, AI BOM, Maven/Gradle Wrapper, HTTP stack, transport và các starter cụ thể.
2. **Xác định đích nâng cấp:** phiên bản Spring AI GA và nhánh Boot được hỗ trợ, đi kèm ghi chú migration và thay đổi API/tool callback.
3. **Đổi nhất quán:** cập nhật parent/plugin Boot và BOM Spring AI theo bộ đã chọn; tránh nâng một starter Spring AI độc lập.
4. **Kiểm tra dependency:** bảo đảm không còn bản jar cũ trôi nổi hoặc phiên bản SDK MCP bị override thủ công.
5. **Kiểm tra hợp đồng MCP:** giữ ổn định tên tool, schema đầu vào/đầu ra, cấu hình endpoint và cách xác thực, trừ khi chủ động thay đổi hợp đồng.
6. **Chạy kiểm thử tích hợp:** startup, discovery, tool call thành công, timeout, lỗi quyền, kết nối bị ngắt và tương tác thực tế với `ChatClient`.
7. **Triển khai có quan sát:** theo dõi lỗi khởi tạo kết nối, tỷ lệ gọi tool thất bại và thời gian phản hồi; sẵn sàng quay lại bộ phiên bản cũ đã ghi nhận nếu cần.

Hai bên MCP Server và Client có thể nâng cấp ở thời điểm khác nhau, nhưng phải kiểm thử **tương thích giao thức và transport thực tế** giữa phiên bản cũ và mới. Không suy ra rằng cả hai đều là MCP nên mọi thay đổi SDK đều tương thích ngược.

## 9. Thực hành: lập phiếu chọn phiên bản cho dự án

Tạo một bản ghi cấu hình phiên bản trong README của **dự án thực hành** (không cần tạo tệp khác cho bài học này) theo bảng sau:

| Thành phần | Giá trị cần điền | Cách chứng minh |
|---|---|---|
| JDK build | Phiên bản Java đã khóa | `mvn -version` hoặc Gradle/JDK toolchain |
| JDK runtime | Phiên bản JVM của máy/ảnh container | `java -version` trong môi trường chạy |
| Spring Boot | Nhánh và patch cụ thể | Parent hoặc plugin Boot |
| Spring AI | Phiên bản BOM cụ thể | `spring-ai-bom` và dependency tree |
| MCP Server | Starter và transport | Dependency và cấu hình server |
| MCP Client | Starter và transport | Dependency và cấu hình client |
| Model starter | Provider được chọn hoặc “không cần” | Artifact và điều kiện cấu hình ChatClient |
| Kết quả xác minh | Build, khởi động, discovery, tool call | Log/screenshot/đầu ra kiểm thử |

**Yêu cầu thực hành:**

1. Chọn bộ phiên bản phù hợp với môi trường hiện có, trình bày ngắn gọn nguồn ma trận hỗ trợ của nhánh Spring AI đó.
2. Tạo `orders-mcp-server` và `support-assistant` bằng Maven hoặc Gradle, với một BOM Spring AI thống nhất.
3. Biên dịch cả hai dự án, chạy MCP Server, kiểm tra discovery và gọi một tool chỉ đọc từ MCP Client.
4. Chủ động gây lỗi một lần: sai endpoint, server không chạy hoặc sai tham số tool. Ghi rõ lỗi này thuộc tầng nào và hướng xử lý.
5. Nếu sử dụng `ChatClient`, kiểm tra câu trả lời khi tool thành công và khi tool lỗi; không cho mô hình tự khẳng định dữ liệu không được xác minh.

**Tiêu chí đạt:** bộ phiên bản có căn cứ, có thể tái lập bằng dependency management; build và runtime cùng dùng JDK phù hợp; MCP Client/Server bắt tay đúng transport; công cụ được khám phá và gọi đúng; lỗi được phân loại theo đúng tầng thay vì xử lý mò.

### Ghi nhớ

Một bộ công nghệ “tương thích” cho Spring AI MCP là **JDK được hỗ trợ + Spring Boot trong nhánh Spring AI đã xác nhận + một Spring AI BOM thống nhất + starter/transport phù hợp + kiểm thử giao thức thành công**. Nên chọn phiên bản từ tài liệu chính thức, khóa chúng trong dự án và nâng cấp đồng bộ, thay vì tự phối các bản mới nhất của từng thành phần.
