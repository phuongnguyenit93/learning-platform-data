# Chọn phiên bản Spring AI và kiểm tra tương thích Java, Spring Boot

> **Chương:** Thiết lập  
> **Phạm vi:** Spring AI Memory Advisors — `ChatMemory`, `ChatMemoryRepository`, các Advisor gắn với `ChatClient` và bộ nhớ ngữ nghĩa từ `VectorStore`.  
> **Mốc đối chiếu phiên bản:** 28/11/2026. Khi thực hành ở thời điểm khác, hãy kiểm tra bản vá và tài liệu chính thức trước khi nâng cấp.

## 1. Mục tiêu và bối cảnh

Kết thúc bài học, bạn có thể:

- Chọn nhánh **Spring AI** tương thích với **Spring Boot** và **Java**.
- Phân biệt cách quản lý dependency của Spring Boot với **Spring AI BOM**.
- Tạo cấu hình Maven hoặc Gradle có thể tái lập; kiểm tra runtime JDK và dependency thực tế.
- Nhận biết các thay đổi trong API **chat memory** để chọn phiên bản phù hợp với nội dung đang học.

Trong module này, `ChatMemory` quyết định những thông điệp được giữ để đưa lại vào prompt; `ChatMemoryRepository` đảm nhận việc lưu/truy xuất thông điệp theo mã hội thoại; `MessageChatMemoryAdvisor` kết nối memory với `ChatClient`. `VectorStoreChatMemoryAdvisor` có thể truy hồi ký ức liên quan theo ngữ nghĩa từ `VectorStore`. Nếu sử dụng tài liệu hoặc dependency sai nhánh, lập trình viên dễ gặp lỗi thiếu class, thay đổi phương thức hoặc khác biệt hành vi.

## 2. Bảng tương thích Spring AI — Spring Boot — Java

Theo tài liệu và thông báo phát hành chính thức tại ngày 28/11/2026:

| Nhánh Spring AI | Spring Boot tương thích | Java tối thiểu | Ý nghĩa với bài học Memory Advisors |
| --- | --- | --- | --- |
| **1.1.x** | **3.5.x** | 17 | Phù hợp nếu dự án đang ở Spring Boot 3.5 |
| **2.0.x** | **4.0.x hoặc 4.1.x** | 17 | **Khuyến nghị cho các ví dụ `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor`** |
| **2.1.x** | **4.2.x** | 17 | `ChatMemory`, repository liên quan và `MessageChatMemoryAdvisor` đã **deprecated** từ 2.1.0; ứng dụng mới nên xem xét Session Memory |

Spring công bố **Spring AI 2.1.0 GA** cùng **2.0.3 GA** vào ngày 20/11/2026. Phiên bản 2.1.0 được xây dựng trên Spring Boot 4.2. Trong 2.1.0, các API `ChatMemory` cũ vẫn chạy nhưng đã được thông báo sẽ loại bỏ ở **3.0.0**; `VectorStoreChatMemoryAdvisor` không bị deprecated. Vì mục tiêu của module là thực hành trực tiếp `ChatMemory` và `ChatMemoryRepository`, **bài này chọn nhánh 2.0.x**.

### Bộ phiên bản cụ thể để thực hành

| Thành phần | Phiên bản đề xuất | Giải thích |
| --- | --- | --- |
| **JDK** | **21** | Java LTS, đáp ứng mức Java 17+ của framework |
| **Spring Boot** | **4.1.3** | Bản vá của nhánh 4.1.x tương thích với Spring AI 2.0.x |
| **Spring AI** | **2.0.3** | Bản phát hành GA của nhánh 2.0.x, phù hợp với API memory trong bài |
| **Maven** | **3.6.3+** | Mức tối thiểu do Spring Boot 4.1 công bố |
| **Gradle** | **8.14+ thuộc 8.x, hoặc 9.x** | Các dòng Gradle Spring Boot 4.1 hỗ trợ |

> Java **21** là lựa chọn thực hành, **không phải yêu cầu tối thiểu**: Spring Boot 4.1.3 hỗ trợ từ Java 17. Trong dự án thực tế, còn phải kiểm tra JDK được hỗ trợ bởi driver, plugin build, SDK của model và môi trường triển khai.

### Chọn nhánh phù hợp trong ba tình huống

1. **Ứng dụng Spring Boot 3.5 đã hoạt động:** giữ Spring AI 1.1.x tương thích, lập kế hoạch nâng cấp riêng nếu cần.
2. **Đang học `ChatMemory`, `MessageWindowChatMemory` và các advisor:** sử dụng **Spring Boot 4.1.x + Spring AI 2.0.x** để ví dụ tập trung đúng API.
3. **Khởi tạo ứng dụng mới trên Spring Boot 4.2:** dùng **Spring AI 2.1.x** và nghiên cứu `SessionService`, `SessionRepository`, `SessionAdvisors`. Spring AI 2.1.x vẫn có thể chạy mã `ChatMemory` cũ, nhưng mã đó đã deprecated.

Những giá trị `-SNAPSHOT`, `-M*`, `-RC*` biểu thị phiên bản phát triển hoặc trước GA. Với bài thực hành cần kết quả tái lập, dùng **bản GA được ghim chính xác** và chỉ thử preview khi có mục tiêu nghiên cứu cụ thể.

## 3. Kiểm tra JDK và build tool

Tại terminal của dự án, chạy:

```bash
java -version
javac -version
```

Cả hai nên báo **21** nếu làm theo bộ phiên bản đề xuất. `java` cho biết phiên bản chạy chương trình, `javac` là trình biên dịch. Kiểm tra thêm công cụ build đang chạy trên JDK nào:

```bash
# Dự án Maven
./mvnw -version

# Hoặc dự án Gradle
./gradlew --version
```

Trong **Windows PowerShell**, thay tương ứng bằng `.\mvnw.cmd -version` hoặc `.\gradlew.bat --version`. Nếu chưa có wrapper, có thể dùng `mvn -version` hoặc `gradle --version` đã cài. Chỉ dùng **một** công cụ build phù hợp với dự án.

Nếu `java -version` báo 21 nhưng Maven/Gradle lại báo 17 hoặc một JDK khác, kiểm tra `JAVA_HOME`, cấu hình IDE, Gradle JVM và Maven runner. Việc terminal có đúng JDK chưa bảo đảm tiến trình build đang dùng đúng JDK.

## 4. Thêm dependency theo đúng nhánh

Có thể tạo project tại [Spring Initializr](https://start.spring.io/), chọn **Java, Spring Boot 4.1.x, Java 21, Spring Web** và Maven hoặc Gradle. Spring AI cần một **model starter** để cung cấp `ChatModel`/`ChatClient.Builder`. Bài này dùng OpenAI làm ví dụ artifact; có thể thay bằng model starter phù hợp khác.

### 4.1. Maven: Spring Boot parent và Spring AI BOM

Ví dụ `pom.xml` tối thiểu:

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
        <version>4.1.3</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>memory-advisors-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>2.0.3</version>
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
    </dependencies>
</project>
```

**Giải thích:**

- `spring-boot-starter-parent` quản lý phiên bản thư viện Spring Boot/Spring Framework và cấu hình Maven mặc định.
- `spring-ai-bom` quản lý các module do **Spring AI** phát hành. Nhờ vậy dependency `spring-ai-starter-model-openai` không phải tự khai báo version.
- **Spring AI BOM không tự thiết lập Spring Boot**; hai version vẫn phải được chọn theo bảng tương thích.
- Với bản **GA**, Maven Central là repository cần thiết và thường đã được Maven cấu hình mặc định. Không cần thêm kho snapshot.

### 4.2. Gradle Groovy DSL: import hai BOM bằng `platform`

Nếu project dùng `build.gradle`, có thể dùng cấu hình:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.1.3'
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
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.1.3')
    implementation platform('org.springframework.ai:spring-ai-bom:2.0.3')

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Ở đây `platform('org.springframework.boot:spring-boot-dependencies:4.1.3')` quản lý version cho Spring Boot, còn `platform('org.springframework.ai:spring-ai-bom:2.0.3')` quản lý version cho Spring AI. Với Gradle, nếu project đã áp dụng plugin `io.spring.dependency-management` do Initializr tạo, hãy duy trì cách quản lý dependency nhất quán thay vì thêm các override trùng lặp.

> **Không đưa API key vào `pom.xml`, `build.gradle` hoặc Git.** Khi cần gọi OpenAI thật, cấp `OPENAI_API_KEY` qua môi trường/cơ chế quản lý secret theo hướng dẫn nhà cung cấp. Chạy lệnh phân giải dependency và biên dịch **không cần phát sinh request tính phí** tới mô hình.

## 5. Kiểm tra đúng API Memory Advisors

Trong Spring AI 2.0.x, `MessageWindowChatMemory` giữ một cửa sổ thông điệp gần đây. `ChatMemoryRepository` đảm nhiệm lưu trữ, còn `MessageChatMemoryAdvisor` làm cầu nối đưa memory vào `ChatClient`. Ví dụ cấu hình Java:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Khi ứng dụng dùng model starter và chưa định nghĩa repository khác, Spring AI có thể tự cấu hình `InMemoryChatMemoryRepository` cho `ChatMemoryRepository`. `maxMessages(10)` giới hạn **số thông điệp**, không phải 10 lượt hỏi đáp hay 10 token. Đây là bộ nhớ ngữ cảnh phục vụ prompt, **không thay thế một kho lịch sử chat đầy đủ để audit**.

Ví dụ một lời gọi `ChatClient` có conversation ID:

```java
String conversationId = "demo-conversation-001";

String reply = chatClient.prompt()
        .user("Tôi đang học Spring AI Memory Advisors.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Lần gọi kế tiếp với **cùng conversation ID** có thể lấy lại ngữ cảnh đó. Dùng ID khác sẽ đọc memory của cuộc hội thoại khác. Đối với các memory advisor của Spring AI 2.0.x, **conversation ID là tham số bắt buộc**; thiếu tham số có thể phát sinh `IllegalArgumentException`.

### Chọn repository khi cần lưu dữ liệu lâu dài

| Repository | Đặc điểm | Phù hợp |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Lưu trong RAM của tiến trình, mất khi ứng dụng dừng | Demo, phát triển cục bộ |
| `JdbcChatMemoryRepository` | Lưu trong cơ sở dữ liệu quan hệ; cần DataSource và schema | Ứng dụng có yêu cầu lưu memory qua restart |
| Vector store + `VectorStoreChatMemoryAdvisor` | Tra cứu theo độ tương đồng ngữ nghĩa, cần embedding model | Truy hồi thông điệp cũ liên quan chủ đề |

Nếu thực hành JDBC trên nhánh 2.0.x, bổ sung dependency sau vào **Maven `<dependencies>`** hoặc thay bằng khai báo tương đương trong Gradle:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

Dependency JDBC cũng cần driver, DataSource và kế hoạch migration schema phù hợp; chỉ thêm starter không làm ứng dụng tự có cơ sở dữ liệu. `VectorStoreChatMemoryAdvisor` cần module advisor vector store và một `VectorStore` hoạt động; không nên nhầm với repository lưu danh sách thông điệp.

## 6. Kiểm tra dependency thực tế và biên dịch

### Maven

```bash
./mvnw -version
./mvnw dependency:tree -Dincludes=org.springframework.ai
./mvnw -DskipTests package
```

### Gradle

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew compileJava
```

Trên Windows, thay `./mvnw` bằng `.\mvnw.cmd` và `./gradlew` bằng `.\gradlew.bat`. Chạy đúng công cụ của project, không cần cả Maven lẫn Gradle.

Một cấu hình đạt yêu cầu phải cho thấy:

1. Maven/Gradle đang chạy trên JDK hợp lệ, không chỉ shell báo đúng Java.
2. Các module Spring AI được chọn từ **một nhánh 2.0.3**, không lẫn `1.1.x`, `2.1.x` hay `-SNAPSHOT` ngoài ý muốn.
3. Các module Spring Boot/Spring Framework theo bộ dependency do **Spring Boot 4.1.x** quản lý, không bị ép các version khác.
4. Class cấu hình memory dùng `ChatMemory` và `MessageChatMemoryAdvisor` biên dịch thành công.

**BUILD SUCCESS** chỉ xác nhận build/dependency. Để xác nhận thực sự có memory, cần chạy thêm thử nghiệm với model provider đã cấu hình và kiểm tra kết quả/lưu trữ; các request gọi mô hình có thể phát sinh chi phí.

## 7. Sơ đồ quan hệ các thành phần

```mermaid
flowchart TD
    JDK["JDK 21 (Java >= 17)"] --> BOOT["Spring Boot 4.1.x"]
    BOOT --> AI["Spring AI 2.0.x / spring-ai-bom"]
    AI --> CLIENT["ChatClient + ChatModel"]
    AI --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory"]
    MEMORY --> REPO["ChatMemoryRepository"]
    REPO --> INMEMORY["InMemory: demo"]
    REPO --> JDBC["JDBC: lưu qua restart"]
    AI -.-> SEMANTIC["VectorStoreChatMemoryAdvisor"]
    SEMANTIC --> STORE["VectorStore + EmbeddingModel"]
```

Trong luồng truyền thống, **advisor** đọc/ghi memory theo conversation ID, **memory** áp dụng chính sách cửa sổ, còn **repository** lưu thông điệp. Nhánh `VectorStore` là cách truy hồi ngữ nghĩa riêng, phải được cấu hình rõ ràng.

## 8. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `UnsupportedClassVersionError` / `invalid target release` | JDK chạy ứng dụng hoặc build thấp hơn mức yêu cầu | Kiểm tra `java`, `javac`, `mvnw/gradlew`, `JAVA_HOME`, IDE và Gradle JVM |
| Không tìm thấy artifact của Spring AI | Thiếu BOM, sai tên starter hoặc dùng repository không phù hợp | Import BOM, tra artifact của **đúng nhánh**, dùng Maven Central cho GA |
| `NoSuchMethodError` / `ClassNotFoundException` | Nhiều nhánh thư viện không tương thích cùng nằm trên classpath | Đọc dependency tree/insight, bỏ version override gây xung đột và xem Upgrade Notes |
| `MessageChatMemoryAdvisor` bị deprecated | Dự án đã nâng lên **Spring AI 2.1.x** | Với bài học API cũ, chọn 2.0.x; với hệ thống mới, tìm hiểu `SessionAdvisors` |
| Thiếu `ChatClient.Builder` / `ChatModel` bean | Thiếu model starter hoặc auto-configuration chưa thỏa | Kiểm tra starter và thiết lập provider |
| Lỗi thiếu conversation ID | Không truyền `ChatMemory.CONVERSATION_ID` cho request | Truyền conversation ID hợp lệ, có phạm vi người dùng/cuộc hội thoại |
| Hội thoại mất khi restart | Dùng repository in-memory | Dùng repository lưu bền vững, định nghĩa schema, migration và chính sách dữ liệu |
| Không đọc lại đủ tool-call trung gian | Một số repository/advisor truyền thống không ghi toàn bộ vòng tool-call | Kiểm tra giới hạn của đúng phiên bản; dùng Session Memory khi cần lưu/replay đầy đủ |

### Những điều phải thiết kế trước khi triển khai memory thực tế

- **Quyền riêng tư:** xác thực quyền sở hữu conversation ID ở backend; không để người dùng tự đọc lại hội thoại của người khác bằng cách đổi ID. Cần có chính sách xóa, TTL, phân quyền và mã hóa.
- **Giới hạn ngữ cảnh và chi phí:** `maxMessages` là giới hạn số message, không phải token; theo dõi độ dài prompt và chi phí gọi mô hình. Với vector store, cần thêm giới hạn kết quả truy hồi và chi phí embedding.
- **Tính nhất quán:** kho memory trong RAM của từng instance không cung cấp lịch sử chung cho ứng dụng chạy nhiều instance. Chọn kho lưu trữ chia sẻ và cân nhắc thứ tự/đồng thời ghi thông điệp.
- **Dữ liệu nhạy cảm:** tránh in toàn bộ prompt hoặc memory vào log; chính sách bảo vệ phải áp dụng cả với bản ghi vector hóa và metadata.

## 9. Bài thực hành

**Tình huống:** Tạo trợ lý học tập dùng Spring Boot **4.1.3**, Spring AI **2.0.3**, JDK **21**, lưu tối đa **10 message** gần nhất.

1. Tạo project bằng Maven hoặc Gradle, import đúng các BOM và model starter; chạy lệnh kiểm tra JDK và dependency.
2. Định nghĩa `MessageWindowChatMemory` với `maxMessages(10)` và gắn `MessageChatMemoryAdvisor` vào `ChatClient`.
3. Gửi câu hỏi “Tôi học Spring AI Memory Advisors” với ID `student-a-thread-1`; gửi tiếp câu “Tôi đang học gì?” với **cùng ID** rồi quan sát ngữ cảnh được tái sử dụng.
4. Gửi câu hỏi với ID `student-b-thread-1` và xác minh memory giữa hai ID không bị trộn. Với môi trường nhiều người dùng, ID phải được gắn với người dùng đã xác thực.
5. Khởi động lại ứng dụng dùng memory in-memory: giải thích vì sao lịch sử biến mất. Nêu thay đổi cần thiết khi chuyển sang JDBC và khi chuyển từ Spring AI 2.0.x lên 2.1.x.

**Tiêu chí hoàn thành:** giải thích được quan hệ **Java → Spring Boot → Spring AI**, quản lý đúng phiên bản bằng BOM, biên dịch được cấu hình memory, phân biệt memory in-memory/JDBC/vector và chỉ ra rủi ro conversation ID cùng chi phí context.

## 10. Nguồn tài liệu chính thức

- [Spring AI — Getting Started (BOM và Spring Boot compatibility)](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI 2.1.0 GA và 2.0.3 GA — thông báo 20/11/2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring Boot 4.1 — System Requirements](https://docs.spring.io/spring-boot/4.1/system-requirements.html)
- [Spring AI — GitHub Releases](https://github.com/spring-projects/spring-ai/releases)
