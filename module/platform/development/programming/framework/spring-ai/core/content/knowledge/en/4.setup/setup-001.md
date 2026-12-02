# Thiết lập

## Chọn tổ hợp Java, Spring Boot và Spring AI tương thích

Một dự án Spring AI chỉ có thể build và chạy ổn định khi phiên bản Java, Spring Boot, Spring AI và starter của provider nằm trong các dải tương thích với nhau. Chọn phiên bản mới nhất của từng thành phần một cách độc lập có thể tạo ra dependency graph không hợp lệ, lỗi biên dịch hoặc lỗi khởi động ứng dụng.

Nguyên tắc an toàn là chọn một release train Spring AI trước, tra tài liệu tương thích của đúng release đó, sau đó chọn phiên bản Spring Boot và Java được hỗ trợ. Tiếp theo, dùng BOM để quản lý phiên bản các artifact Spring AI thống nhất và xác minh dependency graph bằng chính build của dự án.

```mermaid
flowchart TD
    A[Xác định JDK trên máy phát triển và môi trường chạy] --> B[Chọn release train Spring AI]
    B --> C[Tra yêu cầu Spring Boot và Java của release đó]
    C --> D{Các phiên bản có giao nhau?}
    D -->|Không| B
    D -->|Có| E[Chọn starter và provider được hỗ trợ]
    E --> F[Quản lý phiên bản bằng BOM]
    F --> G[Build và kiểm tra dependency graph]
    G --> H{Biên dịch và khởi động thành công?}
    H -->|Không| I[Đọc lỗi và đối chiếu lại phiên bản]
    I --> C
    H -->|Có| J[Ghi nhận bộ phiên bản đã xác minh]
```

### 1. Hiểu vai trò của từng phiên bản

| Thành phần | Quyết định điều gì? | Cần kiểm tra |
| --- | --- | --- |
| Java JDK | Ngôn ngữ, bytecode, API JDK và JVM dùng để biên dịch/chạy | Phiên bản tối thiểu của Spring Boot, Spring AI và thư viện provider; JDK thật trên môi trường triển khai |
| Spring Boot | Nền tảng quản lý cấu hình, auto-configuration, dependency và vòng đời ứng dụng | Phiên bản Spring Framework, Spring Security, Spring Web và các thư viện được quản lý cùng release |
| Spring AI | Các abstraction như `ChatModel`, `ChatClient`, `Prompt`, `ChatResponse`, embedding và tích hợp provider | Ma trận tương thích với Spring Boot, Java và tên starter trong đúng release train |
| Provider starter | Kết nối với nhà cung cấp mô hình cụ thể | Artifact có trong release đã chọn, Java SDK, khả năng của model và cấu hình cần thiết |
| Build tool | Cách resolve dependency và thực thi build | Phiên bản Maven/Gradle wrapper tương thích với JDK và plugin đang dùng |

JDK cài trên máy không nhất thiết là JDK mà build thực sự sử dụng. Maven có thể chạy bằng `JAVA_HOME`, còn Gradle có thể dùng JVM của Gradle daemon hoặc toolchain được cấu hình riêng. Môi trường CI, container và máy chủ triển khai cũng cần được kiểm tra độc lập.

### 2. Chọn release train Spring AI làm điểm bắt đầu

Spring AI phát hành các artifact theo một dòng phiên bản (release train). Các module cùng release train được thiết kế để phối hợp với nhau. Vì vậy, khi chọn `spring-ai-core`, starter cho provider, module vector store hoặc module khác, nên giữ chúng trong cùng một release train và để BOM quản lý phiên bản.

Thứ tự chọn phiên bản nên là:

1. Xác định yêu cầu chức năng và provider cần dùng, ví dụ chat, embedding, image input hoặc tool calling.
2. Chọn release Spring AI có các tích hợp cần thiết.
3. Mở tài liệu chính thức của đúng release để kiểm tra phiên bản Spring Boot và Java được hỗ trợ.
4. Chọn một phiên bản Spring Boot nằm trong dải được release đó hỗ trợ.
5. Chọn JDK đáp ứng yêu cầu của cả Spring Boot, Spring AI, provider starter và môi trường triển khai.
6. Xác nhận phiên bản Maven hoặc Gradle wrapper có thể chạy với JDK đã chọn.

Không suy ra tương thích chỉ từ việc hai artifact có thể được tải xuống từ Maven Central. Việc resolve thành công không chứng minh chúng được kiểm thử cùng nhau hoặc có thể khởi động ổn định.

**Nguồn để xác minh phiên bản:** tài liệu yêu cầu hệ thống và hướng dẫn cài đặt của đúng release Spring AI; ghi chú phát hành Spring AI và Spring Boot; tài liệu của provider starter; metadata artifact và dependency management chính thức. Nếu tài liệu không công bố một tổ hợp cụ thể, hãy ghi nhận là chưa xác minh thay vì tự suy đoán.

### 3. Đọc ma trận tương thích đúng cách

Khi tra tài liệu, cần xác định chính xác trang đó áp dụng cho nhánh phiên bản nào. Hướng dẫn của nhánh snapshot, milestone hoặc release mới có thể khác với bản ổn định mà dự án đang dùng.

| Thông tin cần tìm | Câu hỏi cần trả lời |
| --- | --- |
| Phiên bản Spring AI | Tài liệu đang nói về release ổn định, milestone hay snapshot? |
| Spring Boot | Release train hỗ trợ những nhánh Boot nào? Có yêu cầu phiên bản tối thiểu hoặc tối đa không? |
| Java | JDK tối thiểu là bao nhiêu? Phiên bản JDK dự định triển khai có nằm trong phạm vi hỗ trợ không? |
| Provider | Starter cần dùng có tồn tại trong release đó không? Có yêu cầu SDK hoặc cấu hình riêng không? |
| Module bổ sung | Vector store, observability, MCP hoặc module khác có cùng release train và yêu cầu tương thích riêng không? |
| Build tool | Maven/Gradle và plugin có hỗ trợ JDK đã chọn không? |

Một bộ phiên bản phù hợp phải thỏa mãn đồng thời tất cả các điều kiện. Nếu ứng dụng đang bị ràng buộc bởi một phiên bản Spring Boot cũ, hãy tìm release Spring AI hỗ trợ phiên bản đó. Nếu không có release phù hợp với yêu cầu chức năng, cần cân nhắc nâng Spring Boot hoặc điều chỉnh phạm vi tích hợp.

### 4. Quản lý dependency Spring AI bằng BOM

BOM (Bill of Materials) khai báo tập phiên bản dependency đã được căn chỉnh. Spring AI cung cấp BOM để các artifact thuộc cùng release train sử dụng phiên bản nhất quán. Khi đã import BOM, thường không cần khai báo version riêng cho từng starter Spring AI.

Ví dụ phần dependency management của Maven:

```xml
<properties>
    <!-- Chọn giá trị từ release train đã xác minh. -->
    <spring-ai.version>SPRING_AI_RELEASE_VERSION</spring-ai.version>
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
    <!-- Ví dụ starter; xác nhận tên artifact trong tài liệu release đã chọn. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

`SPRING_AI_RELEASE_VERSION` là chỗ giữ chỗ trong ví dụ; thay bằng số phiên bản ổn định đã chọn trước khi build. Phiên bản Spring Boot được khai báo riêng trong `spring-boot-starter-parent` hoặc qua Spring Boot BOM theo cách quản lý dependency của dự án. Chọn phiên bản Boot theo ma trận tương thích của release Spring AI đang dùng.

Với Gradle Kotlin DSL, có thể import BOM bằng platform:

```kotlin
val springAiVersion = "SPRING_AI_RELEASE_VERSION"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Thay `SPRING_AI_RELEASE_VERSION` bằng phiên bản thực tế. Tên starter trong ví dụ chỉ minh họa cho một provider; hãy dùng đúng artifact được tài liệu của release đó công bố. Nếu dự án dùng provider khác, chỉ thêm starter tương ứng và tránh đưa nhiều provider không cần thiết vào classpath.

Không nên trộn các module Spring AI có version rời rạc, ví dụ `spring-ai-core` ở một release nhưng provider starter ở release khác. Cũng không nên ghi đè thủ công phiên bản Spring Framework hoặc thư viện nền do Spring Boot quản lý nếu chưa có lý do và kiểm tra tương thích cụ thể.

### 5. Chọn JDK cho phát triển, build và triển khai

Phân biệt ba môi trường:

- **Máy phát triển:** JDK mà IDE, terminal và build tool sử dụng.
- **CI/build:** JDK dùng để biên dịch, chạy test và đóng gói ứng dụng.
- **Runtime:** JRE/JDK trong container hoặc máy chủ chạy ứng dụng.

Các môi trường này cần nhất quán về mức Java mà ứng dụng nhắm tới. Nếu compile bằng JDK mới nhưng triển khai trên runtime cũ hơn, ứng dụng có thể lỗi do bytecode hoặc API không được hỗ trợ.

Với Maven, cấu hình `maven.compiler.release` hoặc thuộc tính `java.version` theo phiên bản Java mà bộ Spring Boot/Spring AI đã chọn hỗ trợ. Với Gradle, dùng Java toolchain để chỉ định compiler và kiểm tra JVM chạy Gradle daemon. Không chỉ dựa vào cấu hình IDE vì CI và runtime có thể dùng JDK khác.

Ví dụ Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        // Thay bằng mức Java được bộ phiên bản đã chọn hỗ trợ.
        languageVersion = JavaLanguageVersion.of(JAVA_VERSION)
    }
}
```

`JAVA_VERSION` trong ví dụ là chỗ giữ chỗ, cần thay bằng số nguyên phiên bản Java thực tế. Sau đó xác nhận `java -version`, `./mvnw -version` hoặc `./gradlew -version` và cấu hình image runtime cho cùng mức tương thích.

### 6. Chọn đúng starter và tránh phụ thuộc thừa

Spring AI có nhiều nhóm tích hợp. Tùy release, tên artifact và cách tổ chức starter có thể thay đổi; vì vậy hãy tra danh mục dependency của chính phiên bản đã chọn.

| Nhu cầu | Nhóm dependency cần tìm |
| --- | --- |
| Gọi mô hình chat | Chat model starter của provider |
| Tạo embedding | Embedding model starter phù hợp |
| Lưu và truy vấn vector | Vector store integration tương ứng hệ quản trị dữ liệu |
| Truy xuất dữ liệu | Các abstraction hoặc module hỗ trợ retrieval cần thiết cho kiến trúc ứng dụng |
| Quan sát lời gọi AI | Tích hợp metrics, tracing và observability được release hỗ trợ |

Không phải provider nào cũng hỗ trợ mọi tính năng giống nhau. Trước khi chọn starter, kiểm tra model dự kiến có hỗ trợ modality, streaming, structured output, tool calling và giới hạn context cần dùng hay không. Tính năng có thể phụ thuộc đồng thời vào phiên bản Spring AI, provider API và model cụ thể.

Chỉ thêm dependency cho khả năng ứng dụng thực sự sử dụng. Classpath nhỏ hơn giúp giảm xung đột dependency, thời gian build và bề mặt cấu hình. Nếu cần nhiều provider để fallback hoặc so sánh, hãy thiết kế rõ bean, qualifier và cấu hình riêng thay vì để auto-configuration tạo ra các bean không xác định.

### 7. Kiểm tra dependency graph sau khi cấu hình

Sau khi cập nhật BOM và starter, chạy build từ wrapper của dự án để kiểm tra đúng phiên bản build tool mà nhóm đã khóa.

Với Maven:

```bash
./mvnw -version
./mvnw help:effective-pom
./mvnw dependency:tree
./mvnw clean verify
```

Trên Windows có thể dùng `mvnw.cmd` thay cho `./mvnw`.

Với Gradle:

```bash
./gradlew -version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew clean test
```

Trên Windows có thể dùng `gradlew.bat` thay cho `./gradlew`.

Khi đọc kết quả, kiểm tra:

- Tất cả artifact Spring AI được resolve về release train dự định.
- Chỉ có starter/provider cần thiết xuất hiện trong runtime classpath.
- Không có phiên bản Spring Framework, Reactor, Jackson hoặc thư viện nền bị kéo lệch khỏi bộ dependency management ngoài dự kiến.
- Không có dependency bị ép phiên bản bởi constraint, exclusion hoặc khai báo version trực tiếp mà nhóm không chủ ý.
- Build và test chạy bằng đúng JDK mục tiêu.

Nếu build thành công nhưng ứng dụng lỗi khi khởi động, kiểm tra log auto-configuration, bean bị thiếu hoặc trùng, cấu hình provider và biến môi trường. Nếu build thất bại khi resolve dependency, xem lại tọa độ artifact, repository, BOM và phiên bản release; không sửa bằng cách thêm version ngẫu nhiên vào từng dependency.

### 8. Khóa phiên bản để tái lập build

Khi đã chọn được tổ hợp tương thích, ghi lại ít nhất:

| Thành phần | Giá trị cần lưu |
| --- | --- |
| JDK | Nhà phân phối và phiên bản JDK dùng trong CI/runtime |
| Spring Boot | Phiên bản parent hoặc BOM |
| Spring AI | Release train/BOM version |
| Provider | Starter, model và phiên bản API nếu có cấu hình |
| Build tool | Maven/Gradle wrapper và phiên bản plugin liên quan |
| Runtime image | Image nền và tag đã khóa |

Commit Maven Wrapper hoặc Gradle Wrapper cùng cấu hình build để các máy dùng cùng phiên bản build tool. Trong CI, khai báo JDK cụ thể và dùng wrapper. Với container, tránh tag image quá chung chung nếu cần build có thể tái lập; cập nhật image cần đi cùng kiểm thử.

Không dùng `SNAPSHOT`, milestone hoặc phiên bản thử nghiệm trong môi trường phát hành nếu chưa có chủ đích rõ ràng. Nếu cần thử bản preview để đánh giá tính năng, hãy tách khỏi cấu hình ổn định và ghi lại chính xác repository cùng version được sử dụng.

### 9. Quy trình nâng cấp khi cần đổi phiên bản

Khi nâng Spring Boot hoặc Spring AI, không thay hàng loạt version mà không kiểm soát. Thực hiện theo trình tự:

1. Đọc release notes và hướng dẫn nâng cấp của phiên bản đích.
2. Kiểm tra lại ma trận Java, Boot, Spring AI và provider starter.
3. Nâng BOM hoặc parent theo cặp phiên bản đã xác minh.
4. Kiểm tra thay đổi tên artifact, package, cấu hình và API đã deprecated hoặc bị loại bỏ.
5. Xem dependency tree để tìm phiên bản xung đột hoặc thư viện bị kéo vào ngoài dự kiến.
6. Chạy compile, test, kiểm thử khởi động context và một lần gọi provider ở môi trường kiểm thử.
7. Ghi lại bộ phiên bản mới cùng kết quả xác minh để nhóm có thể tái lập.

Khi có lỗi, xác định lớp gây lỗi trước: Java compiler/runtime, Spring Boot auto-configuration, Spring AI API, provider SDK hay cấu hình kết nối. Điều này giúp khoanh vùng thay đổi cần thiết và tránh xử lý triệu chứng bằng cách ép phiên bản tùy tiện.

### 10. Checklist trước khi bắt đầu phát triển

- [ ] Đã chọn release train Spring AI có các tính năng cần dùng.
- [ ] Đã đối chiếu tài liệu đúng release để xác nhận phiên bản Spring Boot hỗ trợ.
- [ ] JDK trên máy phát triển, CI và runtime đáp ứng yêu cầu.
- [ ] Maven/Gradle wrapper tương thích với JDK.
- [ ] Spring AI BOM quản lý các artifact Spring AI cùng release train.
- [ ] Tên provider starter được xác nhận trong tài liệu phiên bản đã chọn.
- [ ] Không khai báo version riêng gây lệch BOM ngoài chủ ý.
- [ ] Dependency tree không có xung đột ngoài dự kiến.
- [ ] Build, test và khởi động ứng dụng thành công trong môi trường kiểm thử.
- [ ] Bộ phiên bản đã xác minh được ghi nhận trong repository hoặc tài liệu dự án.

### Tóm tắt

Chọn tổ hợp Java, Spring Boot và Spring AI bằng cách bắt đầu từ release train Spring AI, tra ma trận tương thích chính thức rồi chọn Boot và JDK trong phạm vi hỗ trợ. Dùng BOM để căn chỉnh các artifact Spring AI, chọn đúng provider starter và xác minh dependency graph bằng Maven hoặc Gradle wrapper. Khi đã build và khởi động thành công, khóa lại phiên bản JDK, Boot, Spring AI, provider và build tool để mọi môi trường có thể tái lập cùng một cấu hình.
