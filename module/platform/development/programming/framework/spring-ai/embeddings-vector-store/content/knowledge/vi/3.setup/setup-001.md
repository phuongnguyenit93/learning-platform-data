# Xác định phiên bản Spring AI, Spring Boot và JDK tương thích

Trước khi thêm `EmbeddingModel` và `VectorStore` vào ứng dụng, cần chọn một bộ phiên bản Spring AI, Spring Boot và JDK tương thích. Ba thành phần này có quan hệ ràng buộc: Spring AI được phát hành theo từng nhánh tương ứng với một dòng Spring Boot; mỗi dòng Spring Boot lại quy định JDK tối thiểu, phạm vi JDK được hỗ trợ và phiên bản công cụ build.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, lựa chọn phiên bản ảnh hưởng trực tiếp đến dependency của embedding model, adapter của vector store như PGvector, cấu hình tự động và API mà các ví dụ Java có thể sử dụng. Vì vậy, cần chốt bộ phiên bản trước khi tạo project và giữ chúng nhất quán trong suốt quá trình học.

## 1. Hiểu ba lớp phiên bản cần kiểm tra

### Spring Boot

Spring Boot quản lý nền tảng ứng dụng: Spring Framework, auto-configuration, starter, logging, web, JDBC, cấu hình và nhiều dependency nền tảng khác. Phiên bản Spring Boot quyết định nền tảng Spring mà các thư viện tích hợp phải tương thích.

### Spring AI

Spring AI cung cấp các abstraction như `EmbeddingModel`, `VectorStore`, `Document`, `SearchRequest` và các starter để tích hợp model provider hoặc vector database. Spring AI phát hành theo các nhánh tương ứng với những dòng Spring Boot cụ thể. Không thể chọn một phiên bản Spring AI bất kỳ chỉ vì phiên bản đó mới nhất trên Maven Central.

### JDK

JDK là bộ công cụ Java dùng để biên dịch và chạy ứng dụng. Phiên bản JDK phải đáp ứng mức tối thiểu của Spring Boot và mọi thư viện liên quan. Cần phân biệt JDK đang chạy Maven/Gradle với phiên bản Java mà project đặt làm mục tiêu biên dịch. Hai cấu hình này có thể khác nhau và đều phải được kiểm tra.

Quan hệ lựa chọn có thể mô tả như sau:

```mermaid
flowchart TD
    A[Chọn nhánh Spring AI] --> B[Xác định dòng Spring Boot tương thích]
    B --> C[Kiểm tra yêu cầu JDK của Spring AI và Spring Boot]
    C --> D[Kiểm tra Maven hoặc Gradle]
    D --> E[Chọn starter và adapter đúng dòng phiên bản]
    E --> F[Build, chạy thử và xác nhận dependency]
```

## 2. Compatibility matrix của Spring AI và Spring Boot

Tại ngày 28/11/2026, bảng tương thích được công bố trong README chính thức của dự án Spring AI có các dòng chính sau:

| Nhánh Spring AI | Dòng Spring Boot tương thích | JDK tối thiểu | Khi nào nên chọn |
|---|---|---:|---|
| Spring AI 2.1.x | Spring Boot 4.2.x | 17 | Dự án mới có thể sử dụng Spring Boot 4.2 |
| Spring AI 2.0.x | Spring Boot 4.1.x | 17 | Dự án đang chuẩn hóa trên Spring Boot 4.1 |
| Spring AI 1.1.x | Spring Boot 3.5.x | 17 | Ứng dụng hiện hữu đang dùng Spring Boot 3.5 |
| Spring AI 1.0.x | Spring Boot 3.4.x hoặc 3.5.x theo tài liệu dòng 1.0 | 17 | Dự án cũ cần duy trì tương thích với dòng Spring AI 1.0 |

Các phiên bản phát hành ổn định tiêu biểu đang có tại thời điểm kiểm tra gồm Spring AI 2.1.0, 2.0.3, 1.1.8 và 1.0.9. Spring AI 2.1.0 được công bố GA ngày 20/11/2026 và được xây dựng trên Spring Boot 4.2.0. Spring Boot 4.2.0 được phát hành ngày 19/11/2026.

**Lưu ý về tài liệu của nhánh 1.1:** một số trang Getting Started được đánh phiên bản 1.1 vẫn ghi Spring Boot 3.4.x và 3.5.x. Bảng tương thích theo nhánh trong README dự án và trao đổi xác nhận của maintainer chỉ ra Spring AI 1.1.x tương ứng Spring Boot 3.5.x. Khi chọn patch mới của nhánh 1.1, hãy ưu tiên compatibility matrix của nhánh phát hành thay vì dựa riêng vào ghi chú tổng quát có thể chưa được cập nhật.

Không suy ra tương thích chỉ từ số major. Ví dụ, Spring AI 2.1.x đi cùng Spring Boot 4.2.x; việc cả hai đều mang số `2` và `4` không phải quy tắc ghép phiên bản. Hãy đối chiếu đúng nhánh phát hành trước khi khai báo dependency.

## 3. Xác định JDK tối thiểu và phiên bản nên dùng

Spring AI hiện yêu cầu Java 17 trở lên. Các dòng Spring Boot tương ứng trong bảng trên cũng có mức tối thiểu là Java 17. Điều này có nghĩa JDK 17 là mức nền tảng để bắt đầu, nhưng không có nghĩa mọi phiên bản Java mới hơn đều tự động tương thích với mọi thư viện bổ sung.

Với dự án học tập hoặc dự án mới, JDK 21 là lựa chọn thực tế tốt: đáp ứng mức tối thiểu 17, là bản LTS và nằm trong phạm vi hỗ trợ của các dòng Spring Boot đang xét. Nếu hệ thống tổ chức đã chuẩn hóa JDK 17, vẫn có thể sử dụng JDK 17 miễn là các adapter, SDK của nhà cung cấp model, driver cơ sở dữ liệu và công cụ build đều hỗ trợ cấu hình đó.

Phạm vi Java tối đa được Spring Boot hỗ trợ thay đổi theo từng phiên bản phát hành. Ví dụ, tài liệu Spring Boot 3.5.16 công bố phạm vi Java 17 đến Java 25; Spring Boot 4.2.0 công bố phạm vi Java 17 đến Java 27. Đây là phạm vi của từng phiên bản Spring Boot cụ thể, không phải cam kết rằng tất cả thư viện bên thứ ba đều đã kiểm thử trên mọi JDK trong phạm vi đó.

### Kiểm tra JDK trên máy phát triển

Chạy các lệnh sau trong terminal:

```bash
java -version
javac -version
```

Hai lệnh này giúp xác nhận runtime Java và compiler JDK đang được tìm thấy qua `PATH`. Tiếp theo, kiểm tra JDK mà build tool thực sự sử dụng.

Với Maven:

```bash
mvn -version
# Nếu project có Maven Wrapper:
./mvnw -version
```

Với Gradle:

```bash
./gradlew --version
```

Trên Windows, dùng `mvnw.cmd -version` và `gradlew.bat --version` nếu project có wrapper. Phần output của Maven/Gradle hiển thị JVM đang chạy build. Nếu `java -version` cho kết quả JDK 21 nhưng Maven báo đang chạy JDK 17, cần kiểm tra `JAVA_HOME`, cấu hình IDE hoặc cấu hình môi trường của terminal.

### Phân biệt JDK chạy build và Java target

Trong Maven, thuộc tính `java.version` thường được Spring Boot parent sử dụng để cấu hình mức Java biên dịch. Trong Gradle, có thể khai báo Java toolchain. Ví dụ:

```xml
<properties>
    <java.version>21</java.version>
</properties>
```

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Đặt target Java 21 không tự cài JDK 21 vào máy và cũng không bảo đảm tiến trình Maven/Gradle đang chạy bằng JDK 21. Cần xác nhận cả cấu hình project, JDK của IDE, JDK của CI và JDK trong image/container triển khai.

## 4. Kiểm tra phiên bản Maven hoặc Gradle

Phiên bản Java phù hợp vẫn chưa đủ nếu công cụ build thấp hơn yêu cầu của Spring Boot.

| Dòng Spring Boot | Maven tối thiểu | Gradle được hỗ trợ theo tài liệu |
|---|---|---|
| 4.2.0 | 3.6.3 trở lên | Gradle 8.14 trở lên trong dòng 8.x, hoặc Gradle 9.x |
| 3.5.16 | 3.6.3 trở lên | Gradle 7.6.4 trở lên trong dòng 7.x, hoặc Gradle 8.4 trở lên trong dòng 8.x |

Các mức trên là yêu cầu của những phiên bản Spring Boot được nêu cụ thể. Với một patch Spring Boot khác, hãy kiểm tra lại trang System Requirements của chính patch đó. Nên commit Maven Wrapper hoặc Gradle Wrapper để các máy phát triển và CI sử dụng cùng phiên bản build tool.

## 5. Chọn bộ phiên bản cho dự án Spring AI Embeddings và VectorStore

Nếu bắt đầu một dự án mới vào thời điểm bài học được cập nhật, có thể chọn bộ phiên bản sau:

| Thành phần | Phiên bản tham khảo |
|---|---|
| JDK | 21 |
| Spring Boot | 4.2.0 |
| Spring AI | 2.1.0 |
| Maven | 3.9.x hoặc phiên bản mới hơn đáp ứng yêu cầu của Boot |
| Vector store | PGvector với phiên bản PostgreSQL/pgvector được adapter hỗ trợ |

Đây là bộ phiên bản tham khảo để học và thử nghiệm, không phải yêu cầu mọi ứng dụng phải nâng cấp ngay lên major mới. Nếu ứng dụng hiện tại đang chạy Spring Boot 3.5.x, hãy dùng nhánh Spring AI 1.1.x phù hợp thay vì ghép Spring AI 2.1.x vào nền tảng Boot 3.5. Nếu đang dùng Spring Boot 4.1.x, chọn Spring AI 2.0.x.

Trước khi chốt, kiểm tra thêm các điều kiện sau:

- Embedding provider có starter và model tương thích với phiên bản Spring AI đã chọn.
- Vector store adapter, ví dụ PGvector, được phát hành cho cùng nhánh Spring AI.
- Phiên bản PostgreSQL, extension `vector`, JDBC driver và các extension phụ thuộc đáp ứng yêu cầu của adapter.
- Số chiều vector (`dimensions`) trong cấu hình kho dữ liệu khớp với embedding model đang dùng.
- Các thư viện đọc tài liệu như PDF, Office hoặc HTML và SDK của nhà cung cấp không nâng mức JDK tối thiểu cao hơn.
- Môi trường CI, container và IDE dùng đúng JDK và build tool đã thống nhất.

## 6. Quản lý dependency bằng Spring AI BOM

Spring AI cung cấp Bill of Materials (BOM) tên `spring-ai-bom`. BOM quản lý các phiên bản dependency thuộc Spring AI, ví dụ starter của model provider và vector store. BOM này không quản lý phiên bản Spring Boot; Spring Boot parent hoặc `spring-boot-dependencies` đảm nhiệm phần dependency nền tảng của Boot.

Nên import một phiên bản Spring AI BOM duy nhất cho cả ứng dụng. Không khai báo mỗi starter Spring AI bằng một phiên bản riêng, vì điều đó có thể kéo theo các module Spring AI không đồng bộ.

### Ví dụ Maven với Spring AI 2.1.0

Ví dụ dưới đây dùng Spring Boot 4.2.0, JDK 21, OpenAI làm embedding provider và PGvector làm vector store. Dự án đã có PostgreSQL/PGvector và cấu hình kết nối cơ sở dữ liệu ở bước tiếp theo.

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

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
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-parent` quản lý phiên bản Spring Boot và các dependency thuộc hệ sinh thái Boot. `spring-ai-bom` quản lý các artifact Spring AI. Hai cơ chế dependency management này bổ sung cho nhau.

### Ví dụ Gradle

Nếu project đã dùng Spring Boot Gradle plugin 4.2.0 và Java toolchain 21, khai báo các dependency Spring AI như sau:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
}
```

Khi đổi sang Spring AI 2.0.x hoặc 1.1.x, hãy thay đồng bộ phiên bản BOM và Spring Boot theo compatibility matrix. Không giữ BOM 2.1.0 rồi chỉ hạ phiên bản Spring Boot xuống 3.5.x.

## 7. Những điểm cần chú ý khi chuyển giữa các dòng phiên bản

### Spring AI 1.x sang Spring AI 2.x

Đây là thay đổi major và thường đi cùng việc nâng Spring Boot từ 3.x lên 4.x. Không nên xem việc đổi một con số trong `spring-ai-bom` là hoàn tất nâng cấp. Hãy đọc upgrade notes của Spring AI và migration guide của Spring Boot, sau đó kiểm tra các thay đổi ở:

- Tên artifact và starter. Các starter mới có dạng như `spring-ai-starter-model-openai` hoặc `spring-ai-starter-vector-store-pgvector`.
- Auto-configuration và tên property cấu hình.
- API của model provider, vector store adapter và các lớp Spring Framework.
- Dependency bên thứ ba, đặc biệt là SDK của nhà cung cấp AI, Spring Data, JDBC và thư viện xử lý tài liệu.
- Test, cấu hình quan sát hệ thống, Docker image và pipeline CI/CD.

### Thay phiên bản embedding model

Thay phiên bản Spring AI không nhất thiết đồng nghĩa phải thay embedding model, nhưng khi thay model hoặc cấu hình embedding, cần xác minh số chiều và cách biểu diễn vector. Nếu vector cũ và vector mới không thuộc cùng không gian biểu diễn, cần lập chỉ mục lại dữ liệu bằng model mới. Không nên truy vấn một index bằng vector từ model khác chỉ vì cả hai đều có cùng số chiều.

### Không trộn phiên bản module Spring AI

Tránh khai báo trực tiếp nhiều phiên bản khác nhau cho `spring-ai-core`, `spring-ai-pgvector-store`, `spring-ai-openai` hoặc các starter tương ứng. Nếu cần override dependency do lỗi hoặc yêu cầu đặc thù, phải xác định rõ lý do và kiểm thử toàn bộ luồng khởi động, tạo embedding, ghi vector và truy xuất.

## 8. Quy trình xác nhận bộ phiên bản trước khi bắt đầu

Thực hiện theo thứ tự sau để tránh mất thời gian xử lý lỗi dependency:

1. Ghi nhận phiên bản Spring Boot hiện tại từ `pom.xml`, `build.gradle` hoặc Spring Initializr.
2. Tra compatibility matrix của Spring AI và chọn đúng nhánh tương ứng với dòng Boot.
3. Kiểm tra JDK tối thiểu, phạm vi JDK hỗ trợ và phiên bản Maven/Gradle của đúng patch Spring Boot.
4. Cấu hình Java toolchain hoặc `java.version`, đồng thời xác nhận JVM mà IDE và build tool thực sự sử dụng.
5. Import Spring AI BOM cùng nhánh và thêm đúng starter của embedding provider và vector store.
6. Chạy build để phát hiện lỗi resolve dependency, class version hoặc API không tương thích.
7. Khởi động ứng dụng, xác nhận auto-configuration tạo được `EmbeddingModel` và `VectorStore`, sau đó thử ghi và tìm kiếm một `Document` nhỏ.
8. Ghi lại bộ phiên bản đã xác nhận trong repository và giữ wrapper cho build tool.

Các lệnh kiểm tra thường dùng:

```bash
# Xem Java runtime và compiler
java -version
javac -version

# Xem JVM và phiên bản Maven
./mvnw -version

# Kiểm tra cây dependency Maven
./mvnw dependency:tree

# Xác nhận build và test
./mvnw clean verify
```

Với Gradle, dùng `./gradlew --version`, `./gradlew dependencies` và `./gradlew clean test`. Nếu build thành công nhưng ứng dụng không khởi động được, kiểm tra log auto-configuration, điều kiện bean, cấu hình kết nối vector database và biến môi trường API key.

## 9. Nguồn tham khảo và cách cập nhật thông tin

Compatibility matrix và phiên bản phát hành thay đổi theo thời gian. Khi đọc lại bài học ở thời điểm khác, hãy kiểm tra tài liệu chính thức thay vì coi bảng trong bài là danh sách cập nhật tự động.

- [Spring AI — README và bảng Spring Boot version compatibility](https://github.com/spring-projects/spring-ai#spring-boot-version-compatibility)
- [Spring AI — Getting Started và Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — PGvector starter và cấu hình VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Trao đổi của maintainer về Spring AI 1.1.x và Spring Boot 3.5.x](https://github.com/spring-projects/spring-ai/issues/5620)
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring AI 2.1.0 GA — thông báo phát hành ngày 20/11/2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring Boot 4.2.0 — thông báo phát hành ngày 19/11/2026](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/)

Khi xác định được đúng nhánh Spring AI, dòng Spring Boot, JDK và build tool, nhóm phát triển có thể tạo môi trường ổn định để tiếp tục cấu hình embedding provider, PGvector, chunking và metadata filter. Bộ phiên bản cần được kiểm chứng cùng các adapter thực tế mà ứng dụng sử dụng, vì yêu cầu của thư viện bên thứ ba có thể cao hơn yêu cầu nền tảng của Spring AI.
