# Chọn tổ hợp Java, Spring Boot và Spring AI tương thích

Để bắt đầu xây dựng ứng dụng **SPRING_AI_RAG**, cần chọn một bộ công cụ có phiên bản tương thích trước khi thêm model, document reader và vector store. Spring AI cung cấp API cho chat model, embedding, truy xuất và RAG; Spring Boot quản lý vòng đời ứng dụng và tự cấu hình các tích hợp; JDK cung cấp môi trường biên dịch và chạy. Nếu ba thành phần này lệch release train, dự án có thể gặp lỗi phân giải dependency, lỗi biên dịch hoặc lỗi khởi động dù mã nguồn có vẻ đúng.

Tại ngày 28/11/2026, lựa chọn ổn định cho một dự án mới là **JDK 21, Spring Boot 4.2.x và Spring AI 2.1.x**. Spring AI 2.1.0 là bản stable hiện hành trong nhánh này; tài liệu yêu cầu Java 17 trở lên và Spring Boot 4.2.x. Java 17 là mức tối thiểu, còn Java 21 là lựa chọn thực tế cho nhóm phát triển muốn dùng một bản LTS phổ biến. Nếu tổ chức đã chuẩn hóa JDK 25 và kiểm thử đầy đủ các thư viện liên quan, có thể dùng JDK 25 vì Spring Boot 4.2.0 hỗ trợ các phiên bản Java từ 17 đến 27.

## 1. Hiểu vai trò của từng phiên bản

Ba số phiên bản cần quản lý có ý nghĩa khác nhau:

- **Java/JDK** quyết định phiên bản ngôn ngữ, bytecode và runtime mà ứng dụng sử dụng. Hãy cài JDK đầy đủ thay vì chỉ có JRE, vì quá trình build cần `javac` và các công cụ phát triển.
- **Spring Boot** quyết định nền tảng Spring, auto-configuration, starter, plugin build và các dependency nền tảng. Boot cũng đặt ra phiên bản Java tối thiểu và phiên bản build tool được hỗ trợ.
- **Spring AI** cung cấp các module tích hợp model, embedding, vector store, document reader và RAG. Phiên bản Spring AI cần đi cùng nhánh Spring Boot mà dự án hỗ trợ.

Không thể suy ra hai framework tương thích chỉ vì số major của chúng giống nhau. Hãy tra bảng tương thích của Spring AI trước khi chọn Spring Boot, sau đó kiểm tra yêu cầu JDK và build tool của Spring Boot tương ứng.

## 2. Ma trận tương thích cần biết

Bảng dưới đây tóm tắt các release train được công bố trong tài liệu Spring AI tại thời điểm biên soạn:

| Spring AI | Spring Boot tương thích | Java tối thiểu | Khi nên chọn |
| --- | --- | --- | --- |
| 2.1.x | 4.2.x | 17 | Dự án mới dùng release train hiện hành |
| 2.0.x | 4.0.x hoặc 4.1.x | 17 | Dự án đang ở Spring Boot 4.0 hoặc 4.1 |
| 1.1.x | 3.5.x | 17 | Dự án hiện hữu cần tiếp tục trên Spring Boot 3.5 |

Với một dự án mới tại thời điểm bài học, có thể chọn bộ sau:

| Thành phần | Phiên bản gợi ý | Lý do |
| --- | --- | --- |
| JDK | 21 LTS | Cao hơn mức tối thiểu, phù hợp để biên dịch và chạy ứng dụng |
| Spring Boot | 4.2.0 hoặc bản vá 4.2.x stable mới nhất | Cùng release train với Spring AI 2.1.x |
| Spring AI | 2.1.0 hoặc bản vá 2.1.x stable mới nhất | Có BOM và starter đồng bộ trong cùng nhánh |
| Maven | 3.6.3 trở lên | Đáp ứng mức hỗ trợ của Spring Boot 4.2 |
| Gradle | 8.14 trở lên trong nhánh 8.x, hoặc 9.x | Đáp ứng mức hỗ trợ của Spring Boot 4.2 |

Các số phiên bản cụ thể thay đổi theo thời gian. Khi bắt đầu dự án mới, hãy kiểm tra lại trang Project Setup của Spring AI và System Requirements của Spring Boot để chọn bản vá stable mới nhất trong đúng nhánh. Không lấy bản `SNAPSHOT`, `M` (milestone) hoặc `RC` làm mặc định cho môi trường production; đó là các bản phát triển hoặc tiền phát hành.

### Vì sao cần giữ đúng release train?

Spring AI 2.1.x được xây dựng cho Spring Boot 4.2.x. Nếu thêm Spring AI 2.1.x vào dự án vẫn chạy Spring Boot 3.5.x, Maven có thể phân giải được một số artifact nhưng các API hoặc dependency nền tảng không còn đồng bộ. Kết quả có thể là `NoSuchMethodError`, `ClassNotFoundException`, lỗi auto-configuration hoặc lỗi biên dịch.

Khi duy trì một hệ thống cũ, không nên nâng riêng Spring AI lên nhánh mới nhất. Hãy chọn một trong hai hướng có kiểm soát: giữ Spring Boot hiện tại và dùng nhánh Spring AI tương thích, hoặc lập kế hoạch nâng đồng thời Spring Boot, JDK, plugin build và các thư viện tích hợp. Việc nâng cấp cần chạy lại test và kiểm tra các thay đổi API của ứng dụng.

Spring Boot quản lý phiên bản Spring Framework và nhiều thư viện nền tảng thông qua dependency management. Tránh ghi đè tùy tiện phiên bản Spring Framework, Jackson, Reactor hoặc các thư viện nền tảng khác để chữa một lỗi dependency; trước tiên hãy xác định module nào kéo phiên bản không tương thích.

## 3. Chuẩn bị JDK và build tool

### Cài JDK

Cài một bản JDK 21 từ nhà cung cấp phù hợp với chính sách của nhóm, chẳng hạn Eclipse Temurin, Amazon Corretto, Azul Zulu hoặc Oracle JDK. Điều quan trọng là bản phân phối phải phù hợp hệ điều hành, kiến trúc CPU và chính sách cập nhật bảo mật của tổ chức.

Sau khi cài đặt, kiểm tra cả Java runtime lẫn compiler:

```bash
java -version
javac -version
```

Hai lệnh cần hiển thị cùng major version mà dự án dự định sử dụng. Nếu `java` chạy một phiên bản nhưng `javac` lại thuộc phiên bản khác, hãy kiểm tra `PATH` và `JAVA_HOME`.

Trên Windows PowerShell, có thể xem đường dẫn executable và giá trị `JAVA_HOME`:

```powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
```

Trên macOS hoặc Linux:

```bash
which java
which javac
echo "$JAVA_HOME"
```

`JAVA_HOME` nên trỏ đến thư mục gốc của JDK, không phải thư mục `bin`. IDE, Maven hoặc Gradle, terminal và pipeline CI cần sử dụng cùng một JDK major để tránh tình trạng máy cá nhân build được nhưng CI thất bại.

### Chọn Maven hoặc Gradle

Spring Boot hỗ trợ cả Maven và Gradle. Chọn công cụ mà nhóm đã quen vận hành; với bài học và ví dụ Maven, có thể bắt đầu bằng Maven Wrapper do Spring Initializr tạo ra. Wrapper lưu phiên bản Maven của dự án, giúp các thành viên và CI dùng cùng một build tool mà không phụ thuộc phiên bản cài toàn hệ thống.

| Công cụ | Mức hỗ trợ của Spring Boot 4.2 | Lệnh kiểm tra |
| --- | --- | --- |
| Maven | 3.6.3 trở lên | `./mvnw -version` hoặc `mvnw.cmd -version` |
| Gradle | 8.14 trở lên trong nhánh 8.x, hoặc 9.x | `./gradlew --version` hoặc `gradlew.bat --version` |

Luôn ưu tiên `mvnw`/`mvnw.cmd` hoặc `gradlew`/`gradlew.bat` có trong repository. Không tự nâng phiên bản wrapper trên máy cá nhân mà không cập nhật và review thay đổi trong repository.

### Cấu hình IDE

Trong IntelliJ IDEA, Eclipse hoặc VS Code, đặt project SDK/JDK về cùng major version với build. Kiểm tra thêm Maven runner JRE hoặc Gradle JVM; một số IDE dùng JDK riêng cho quá trình import và build. Nếu dự án đặt Java toolchain, hãy để IDE nhận cấu hình đó thay vì chọn một JDK khác thủ công.

## 4. Tạo dự án bằng Spring Initializr

Spring Initializr tại [start.spring.io](https://start.spring.io/) tạo skeleton dự án với các phiên bản và dependency được chọn. Với bộ công cụ khuyến nghị, chọn:

| Trường | Giá trị |
| --- | --- |
| Project | Maven hoặc Gradle theo chuẩn nhóm |
| Language | Java |
| Spring Boot | 4.2.x stable |
| Group | Ví dụ `com.example` |
| Artifact | Ví dụ `rag-service` |
| Packaging | Jar |
| Java | 21 |
| Dependencies | Spring Web và starter model của nhà cung cấp dự kiến dùng |

Với RAG, có thể thêm vector store tương ứng khi đã quyết định dùng PostgreSQL/PGVector, Redis, Qdrant, Elasticsearch hoặc một hệ thống khác. Chỉ thêm document reader khi đã xác định định dạng nguồn dữ liệu, ví dụ PDF, HTML hoặc Markdown. Việc thêm mọi starter ngay từ đầu làm classpath lớn hơn và có thể tạo các cấu hình tự động không cần thiết.

Sau khi tải project, giải nén vào thư mục làm việc, mở đúng thư mục gốc trong IDE và kiểm tra `pom.xml` hoặc `build.gradle`. Đừng chỉ nhìn lựa chọn trên trang Initializr; build file mới là cấu hình thực tế được Maven hoặc Gradle sử dụng.

## 5. Quản lý dependency bằng Spring AI BOM

Spring AI phát hành Bill of Materials (BOM) tên `spring-ai-bom`. BOM quản lý phiên bản đồng bộ cho các module và starter của Spring AI. Spring AI BOM không quản lý phiên bản Spring Boot; phần đó do Spring Boot parent POM hoặc `spring-boot-dependencies` BOM đảm nhiệm.

Quy tắc quan trọng:

1. Dùng Spring Boot parent/BOM để quản lý các dependency của Spring Boot.
2. Import Spring AI BOM đúng nhánh tương thích với Spring Boot.
3. Khai báo starter cần dùng mà không ghi phiên bản riêng nếu BOM đã quản lý.
4. Không trộn module Spring AI từ nhiều nhánh hoặc thêm dependency cũ chỉ vì một bài hướng dẫn trước đây sử dụng tên artifact khác.

### Ví dụ Maven

Ví dụ dưới đây dùng Spring Boot 4.2.0, Spring AI 2.1.0 và JDK 21. Ứng dụng dùng Spring MVC và OpenAI làm model provider. Khi đã chọn vector store, thêm starter tương ứng vào cùng danh sách dependency.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rag-service</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>2.1.0</spring-ai.version>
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
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

`spring-boot-starter-webmvc` là starter Spring MVC được khuyến nghị cho ứng dụng web servlet mới trên Spring Boot 4. Starter `spring-boot-starter-web` cũ vẫn có thể xuất hiện trong các dự án nâng cấp nhưng đã được đánh dấu deprecated để chuyển sang `spring-boot-starter-webmvc`.

Nếu chọn PGVector, thêm dependency sau và cấu hình PostgreSQL/DataSource theo tài liệu tích hợp PGVector:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
```

Nếu chọn Ollama làm model provider chạy cục bộ, thay starter OpenAI bằng `spring-ai-starter-model-ollama` và cấu hình tên model đã tải trên máy. Chỉ khai báo một starter chat model mặc định nếu ứng dụng cần một `ChatModel` tự cấu hình; khi dùng nhiều model, cần cấu hình bean và lựa chọn model rõ ràng.

### Ví dụ Gradle Groovy DSL

Với Gradle, có thể import cả Spring Boot BOM và Spring AI BOM bằng `platform`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Không cần khai báo version cho từng starter đã được BOM quản lý. Nếu dùng Kotlin DSL (`build.gradle.kts`), cú pháp tương đương dùng `implementation(platform("group:artifact:version"))`.

## 6. Chọn model provider và vector store phù hợp

Phiên bản framework chỉ là một phần của môi trường. Một ứng dụng RAG còn cần model để sinh câu trả lời, model để tạo embedding và nơi lưu vector cùng metadata. Một nhà cung cấp có thể hỗ trợ cả chat và embedding; cũng có thể dùng hai nhà cung cấp riêng nếu có lý do về chất lượng, chi phí hoặc yêu cầu dữ liệu.

| Lựa chọn | Phù hợp khi | Điều cần xác nhận trước |
| --- | --- | --- |
| Model API trên cloud | Muốn bắt đầu nhanh, không tự vận hành GPU | API key, quota, vùng dữ liệu, giá token, giới hạn tốc độ và model embedding |
| Ollama hoặc model local | Cần thử nghiệm cục bộ hoặc kiểm soát dữ liệu tại môi trường riêng | RAM/VRAM, model đã tải, tốc độ suy luận, endpoint và khả năng embedding |
| PostgreSQL + PGVector | Đã dùng PostgreSQL và muốn lưu dữ liệu nghiệp vụ cùng vector | Extension, phiên bản PostgreSQL, dimension của embedding, index và backup |
| Redis, Qdrant, Elasticsearch hoặc vector store khác | Đã có nền tảng phù hợp hoặc cần đặc tính tìm kiếm riêng | Starter, metadata filter, hybrid search, khả năng mở rộng và vận hành |

Đối với RAG, cần kiểm tra ít nhất ba điểm tương thích dữ liệu:

- **Embedding model** phải được hỗ trợ bởi Spring AI starter/module tương ứng và phải có endpoint hoạt động trong môi trường chạy ứng dụng.
- **Vector dimension** của index phải khớp với số chiều vector do embedding model tạo ra. Khi đổi embedding model hoặc dimension, có thể cần tạo lại index và embedding cho tài liệu cũ.
- **Embedding lúc ingest và query** phải dùng cùng model hoặc các model được thiết kế tương thích. Thay model mà vẫn truy vấn index cũ có thể làm giảm chất lượng tìm kiếm.

Hãy quyết định vector store theo khả năng lọc metadata và quyền truy cập, backup/restore, latency, quy mô dữ liệu, chi phí vận hành và kỹ năng của nhóm. Đừng chọn chỉ vì một starter dễ thêm vào `pom.xml`; RAG thường cần truy xuất có filter theo tenant, phiên bản và trạng thái tài liệu.

## 7. Cấu hình thông tin kết nối an toàn

Không ghi API key trực tiếp vào source code, `application.yaml` đã commit hoặc file build. Hãy lấy bí mật từ biến môi trường, secret manager hoặc cơ chế cấp phát bí mật của nền tảng triển khai.

Ví dụ `src/main/resources/application.yaml` cho OpenAI:

```yaml
spring:
  application:
    name: rag-service
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Trên Windows PowerShell, đặt biến cho terminal hiện tại rồi chạy ứng dụng:

```powershell
$env:OPENAI_API_KEY = "<api-key-cua-ban>"
.\mvnw.cmd spring-boot:run
```

Trên macOS hoặc Linux:

```bash
export OPENAI_API_KEY="<api-key-cua-ban>"
./mvnw spring-boot:run
```

Tên biến và property phụ thuộc model provider. Với Ollama, ví dụ cấu hình model chat có thể là:

```yaml
spring:
  ai:
    ollama:
      chat:
        model: llama3.2
```

Tên `llama3.2` chỉ là ví dụ; cần tải model tương ứng và kiểm tra endpoint Ollama đang chạy. Các model embedding có cấu hình riêng theo provider và phải được khai báo khi xây dựng pipeline lập chỉ mục/truy vấn.

Đối với môi trường production, ưu tiên secret manager hoặc cơ chế secrets của nền tảng container/CI. Giới hạn quyền của API key, luân chuyển key định kỳ và không in giá trị bí mật vào log. Nếu key chưa được cấp, vẫn có thể biên dịch dự án và chạy các test không gọi model; kiểm thử tích hợp với provider cần credential hợp lệ và kết nối mạng.

## 8. Kiểm tra môi trường sau khi tạo dự án

Sau khi cấu hình build file, chạy kiểm tra theo thứ tự:

```bash
java -version
javac -version
./mvnw -version
./mvnw clean test
```

Trên Windows dùng `mvnw.cmd` thay cho `./mvnw`. Nếu dùng Gradle:

```bash
./gradlew --version
./gradlew test
```

Kiểm tra build đã resolve đúng dependency:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.ai
```

Hoặc với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Kết quả cần cho thấy các module Spring AI thuộc cùng nhánh đã chọn và các dependency Spring Boot thuộc đúng release train. Nếu thấy cùng một thư viện xuất hiện với nhiều version, xem dependency tree để xác định dependency trực tiếp hoặc dependency bắc cầu đang kéo phiên bản ngoài dự kiến.

Khi có API key và model provider đã sẵn sàng, chạy ứng dụng bằng `./mvnw spring-boot:run` hoặc `./gradlew bootRun`, rồi thực hiện một yêu cầu chat thử nghiệm. Với RAG, bước smoke test tiếp theo cần xác nhận embedding model hoạt động, tài liệu được ghi vào vector store và truy vấn trả về được `Document` có metadata nguồn. Chỉ kiểm tra endpoint chat thành công là chưa đủ để kết luận pipeline RAG đã hoạt động.

## 9. Ví dụ smoke test cho ChatClient

Starter model tự cấu hình `ChatClient.Builder` khi các dependency và property hợp lệ. Một endpoint cục bộ đơn giản có thể xác nhận ứng dụng gọi được model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AiSmokeController {

    private final ChatClient chatClient;

    AiSmokeController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping("/internal/ai-smoke")
    String ask(@RequestParam(defaultValue = "RAG là gì?") String question) {
        return this.chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Chạy ứng dụng trong môi trường local rồi gọi:

```bash
curl "http://localhost:8080/internal/ai-smoke"
```

Endpoint này chỉ dùng để kiểm tra cục bộ. Trước khi triển khai, cần giới hạn truy cập, kiểm soát quota và tránh để endpoint thử nghiệm công khai. Với bài toán RAG, hãy bổ sung test cho embedding, vector store, filter quyền truy cập, truy xuất tài liệu và ánh xạ trích dẫn.

## 10. Lỗi môi trường thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `invalid target release` hoặc `release version ... not supported` | JDK Maven/Gradle đang dùng thấp hơn Java target | Kiểm tra `java -version`, `javac -version`, `mvnw -version` và IDE build JDK |
| `UnsupportedClassVersionError` | Runtime Java thấp hơn phiên bản bytecode đã biên dịch | Đồng bộ JDK runtime với Java target của dự án |
| Không resolve được Spring AI artifact | Thiếu Maven Central, sai artifactId hoặc dùng version không tồn tại | Kiểm tra BOM, tên starter và repository theo tài liệu đúng release |
| `NoSuchMethodError` hoặc `ClassNotFoundException` khi khởi động | Các nhánh Spring AI, Spring Boot hoặc thư viện nền tảng bị trộn | Kiểm tra dependency tree; dùng đúng release train và loại bỏ override không cần thiết |
| Không có `ChatModel` hoặc có nhiều bean model | Chưa thêm starter, cấu hình provider sai hoặc nhiều provider cùng auto-configure | Kiểm tra dependency, API key, property và lựa chọn bean mặc định |
| Lỗi xác thực khi gọi model | API key sai, hết hạn, thiếu quota hoặc biến môi trường chưa được truyền vào process | Kiểm tra tên biến, quyền key và trạng thái tài khoản; không in key ra log |
| Chat hoạt động nhưng RAG không tìm được tài liệu | Embedding chưa cấu hình, vector store chưa sẵn sàng hoặc filter sai | Kiểm tra embedding model, dimension, index, metadata và truy vấn trực tiếp |
| Máy cá nhân chạy nhưng CI thất bại | JDK, wrapper, biến môi trường hoặc profile khác nhau | Chuẩn hóa JDK/toolchain, commit wrapper và cấu hình secrets trong CI |

## 11. Checklist trước khi bắt đầu phát triển RAG

- [ ] Đã chọn đúng JDK major và `JAVA_HOME` trỏ đến JDK.
- [ ] IDE, Maven/Gradle và CI dùng cùng Java toolchain.
- [ ] Spring Boot và Spring AI thuộc cặp release train được tài liệu hỗ trợ.
- [ ] Đã dùng Maven/Gradle Wrapper với phiên bản build tool được Spring Boot hỗ trợ.
- [ ] Đã import Spring AI BOM và không gán version rời rạc cho từng starter.
- [ ] Đã chọn model provider có chat model và embedding model phù hợp.
- [ ] Đã chọn vector store và xác nhận metadata filter, dimension, backup và cách vận hành.
- [ ] API key được cấp qua biến môi trường hoặc secret manager, không commit vào Git.
- [ ] `clean test` chạy thành công và dependency tree không có version ngoài dự kiến.
- [ ] Đã kiểm tra chat, embedding và truy xuất vector bằng smoke test tương ứng.

## Tài liệu tham khảo

- [Spring AI — Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html): yêu cầu Java, Spring Boot, BOM và cách thêm dependency cho Maven/Gradle.
- [Spring AI — Quickstart](https://docs.spring.io/spring-ai/reference/get-started/quickstart.html): tạo project, thêm OpenAI starter, cấu hình API key và gọi `ChatClient`.
- [Spring AI — Modules and Starters](https://docs.spring.io/spring-ai/reference/reference/modules.html): danh sách model starter, vector store starter và các module tích hợp.
- [Spring AI — GitHub README](https://github.com/spring-projects/spring-ai): bảng tương thích các nhánh Spring AI và Spring Boot.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java tối thiểu và các phiên bản Maven/Gradle được hỗ trợ.
- [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html): starter và cấu hình build.
