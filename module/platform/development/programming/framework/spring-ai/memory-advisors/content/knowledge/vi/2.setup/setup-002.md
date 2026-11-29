# Quản lý phụ thuộc bằng Spring AI BOM trong Maven và Gradle

## 1. Vì sao cần quản lý phiên bản trong ứng dụng có bộ nhớ hội thoại?

Giả sử bạn đang phát triển một trợ lý chăm sóc khách hàng bằng Spring Boot. Ứng dụng dùng `ChatClient` để gọi mô hình ngôn ngữ, dùng `ChatMemory` để đưa các lượt trao đổi trước vào ngữ cảnh, lưu thông điệp qua `ChatMemoryRepository` và có thể tra cứu ký ức liên quan bằng `VectorStoreChatMemoryAdvisor` kết hợp với Vector Store.

Các khả năng này nằm ở nhiều module Spring AI khác nhau. Nếu tự gán phiên bản cho từng thư viện, ta có thể vô tình kết hợp một Chat Model ở phiên bản này với một thư viện memory ở phiên bản khác. Hậu quả có thể là lỗi biên dịch, lỗi thiếu lớp hoặc phương thức lúc khởi động, hay hành vi khó dự đoán.

**Spring AI BOM (Bill of Materials)** giúp khai báo *một phiên bản phát hành chung* và để công cụ build quản lý các phiên bản module Spring AI tương ứng. Bài học này tập trung vào cách cấu hình cơ chế đó trong **Maven** và **Gradle**, đồng thời chọn đúng các dependency cần thiết cho chủ đề Memory Advisors.

Sau bài học, bạn có thể:

- Giải thích vì sao BOM quản lý phiên bản nhưng không tự thêm thư viện vào ứng dụng.
- Import `org.springframework.ai:spring-ai-bom` trong `pom.xml`, `build.gradle.kts` và `build.gradle`.
- Chọn các starter cho Chat Model, lưu bộ nhớ qua JDBC và bộ nhớ ngữ nghĩa qua Vector Store.
- Kiểm tra phiên bản dependency thực sự được phân giải và xử lý một số lỗi cấu hình thường gặp.

## 2. BOM là gì và quản lý đến đâu?

BOM là một POM đặc biệt khai báo tập hợp phiên bản khuyến nghị cho các thành phần của cùng một hệ sinh thái. Với Spring AI, tọa độ BOM là:

```text
groupId    = org.springframework.ai
artifactId = spring-ai-bom
version    = 2.1.0
```

Trong các ví dụ dưới đây, **Spring AI `2.1.0`** là bản phát hành ổn định ngày 20/11/2026; ví dụ sử dụng **Spring Boot `4.2.0`**, cùng nhánh tương thích được Spring AI 2.1 sử dụng. Khi áp dụng vào dự án khác, hãy đối chiếu bảng tương thích và ghi chú nâng cấp của đúng nhánh Spring AI / Spring Boot đang dùng; đừng chỉ đổi số phiên bản rồi giả định các API đều giữ nguyên.

| Thành phần | Vai trò | Có phải dependency ứng dụng không? |
| --- | --- | --- |
| `spring-ai-bom` | Khai báo các phiên bản được quản lý cho hệ sinh thái Spring AI | Không cung cấp trực tiếp Chat Model hay Advisor |
| `spring-ai-starter-model-openai` | Kéo các thành phần và auto-configuration cần thiết để kết nối mô hình OpenAI | Có, khi chọn OpenAI |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | Cấu hình repository lưu `ChatMemory` bằng JDBC | Có, nếu dùng hướng `ChatMemoryRepository` cũ |
| `spring-ai-starter-model-session-jdbc` | Cấu hình Session Memory với JDBC | Có, nếu dùng hướng Session Memory mới |
| `spring-ai-starter-vector-store-pgvector` | Tích hợp Vector Store dựa trên PostgreSQL/pgvector | Có, nếu chọn PGvector |

Điểm cần phân biệt:

1. **Import BOM** tạo quy tắc về *phiên bản*. Không có nghĩa chương trình đã có OpenAI, JDBC, PostgreSQL hay Vector Store.
2. **Khai báo dependency** chọn thành phần cần dùng; nếu phiên bản được BOM quản lý thì thường không cần viết `<version>` (Maven) hay `:version` (Gradle).
3. **Spring Boot và Spring AI có phạm vi quản lý riêng**. Spring Boot parent/BOM quản lý những dependency của Spring Boot; Spring AI BOM quản lý các artifact của Spring AI. Spring AI BOM không thay cho Spring Boot parent, không tự chọn phiên bản Spring Boot và không cấu hình plugin build.
4. **BOM không đảm bảo mọi thư viện bên thứ ba tương thích tuyệt đối**. Một phiên bản khai báo trực tiếp, một constraint khác hoặc một dependency bắc cầu có thể ảnh hưởng đến kết quả phân giải; cần kiểm tra dependency tree khi có xung đột.

Sơ đồ quan hệ:

```mermaid
flowchart TD
    A["Ứng dụng Spring Boot"] --> B["Spring Boot parent/BOM"]
    A --> C["Spring AI BOM 2.1.0"]
    A --> D["Các dependency thực sự sử dụng"]
    C -. "Quản lý phiên bản" .-> D
    D --> E["Chat Model starter"]
    D --> F["Memory / Session starter"]
    D --> G["Vector Store starter (tùy chọn)"]
    B -. "Quản lý phiên bản hệ sinh thái Boot" .-> D
```

## 3. Cấu hình Maven với `spring-ai-bom`

Đối với Maven, import BOM trong `<dependencyManagement>` bằng `<type>pom</type>` và `<scope>import</scope>`. Sau đó khai báo các starter trong `<dependencies>` và **không lặp lại phiên bản Spring AI ở từng starter**.

Ví dụ `pom.xml` cho ứng dụng học tập sử dụng OpenAI và lưu bộ nhớ hội thoại bằng JDBC/H2:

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
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>memory-advisors-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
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
            <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
        </dependency>
        <!-- Cơ sở dữ liệu nhúng phục vụ thử nghiệm tại máy cá nhân. -->
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>runtime</scope>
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

Các điểm quan trọng:

- `spring-ai.version` là một property của dự án, giúp nâng cấp cả nhóm Spring AI tại một vị trí. **BOM là artifact duy nhất trong ví dụ cần ghi phiên bản Spring AI.**
- `spring-ai-bom` đặt trong `dependencyManagement`, không đặt trực tiếp như một dependency runtime.
- Hai starter Spring AI không ghi `<version>` vì Maven lấy thông tin từ BOM.
- `com.h2database:h2` là dependency của cơ sở dữ liệu thử nghiệm; phiên bản của nó được quản lý bởi Spring Boot parent trong ví dụ này, không phải Spring AI BOM.
- Mã ứng dụng vẫn cần `ChatClient`/Advisor, thuộc tính kết nối và API key phù hợp. BOM chỉ giải quyết phần khai báo phụ thuộc.

**Nếu không kế thừa `spring-boot-starter-parent`:** một dự án Maven có thể import `org.springframework.boot:spring-boot-dependencies` trong `dependencyManagement` để quản lý dependency của Boot, rồi import Spring AI BOM. Khi đó cần tự quản lý plugin build và kiểm tra các quy tắc ưu tiên nếu nhiều BOM cùng khai báo một artifact.

## 4. Cấu hình Gradle Kotlin DSL (`build.gradle.kts`)

Gradle hỗ trợ import Maven BOM bằng `platform(...)`. Trong ví dụ Kotlin DSL, import cả Spring Boot BOM và Spring AI BOM để các dependency thuộc hai hệ sinh thái được quản lý rõ ràng.

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.2.0"))
    implementation(platform("org.springframework.ai:spring-ai-bom:2.1.0"))

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
    runtimeOnly("com.h2database:h2")
}
```

Ở đây:

- `platform("org.springframework.ai:spring-ai-bom:2.1.0")` đưa những version constraint của BOM vào quá trình Gradle phân giải dependency.
- `implementation("org.springframework.ai:...")` chọn starter cần thiết mà không gắn phiên bản riêng.
- `mavenCentral()` đủ để tải các bản phát hành ổn định như `2.1.0`; repository snapshot/milestone chỉ cần khi cố ý dùng bản preview tương ứng.
- `platform` là cơ chế khuyến nghị/điều phối phiên bản của Gradle; nó **không giống** khóa cưỡng bức tất cả dependency. Chỉ dùng `enforcedPlatform` khi đã hiểu tác động của việc ép phiên bản lên toàn bộ dependency graph, nhất là khi phát triển thư viện cho dự án khác sử dụng.

## 5. Cấu hình Gradle Groovy DSL (`build.gradle`)

Nếu dự án sử dụng cú pháp Groovy, ý tưởng vẫn giống Kotlin DSL; chỉ khác cú pháp:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'com.h2database:h2'
}
```

**Đừng dùng đồng thời hai file `build.gradle` và `build.gradle.kts` cho cùng một dự án để thử hai cú pháp**: hãy chọn DSL mà dự án đang sử dụng.

## 6. Chọn đúng dependency cho Memory Advisors

BOM quản lý phiên bản, còn lựa chọn thư viện phụ thuộc vào kiến trúc lưu và đưa bộ nhớ vào prompt:

| Nhu cầu | Dependency Spring AI cần cân nhắc | Điều cần chuẩn bị |
| --- | --- | --- |
| Gọi Chat Model OpenAI thông qua `ChatClient` | `spring-ai-starter-model-openai` | API key và cấu hình model |
| Thử `ChatMemory`/`MessageChatMemoryAdvisor` với repository mặc định | Starter Chat Model phù hợp cùng API memory trên classpath | Chọn conversation ID cho từng hội thoại; dữ liệu bộ nhớ mặc định ở RAM |
| Lưu `ChatMemoryRepository` trong cơ sở dữ liệu quan hệ | `spring-ai-starter-model-chat-memory-repository-jdbc` | JDBC `DataSource`, cấu trúc bảng và chính sách khởi tạo schema |
| Dùng Session Memory mới có lưu trữ JDBC | `spring-ai-starter-model-session-jdbc` | `DataSource`, session ID, `SessionService` và Session Advisors |
| Dùng bộ nhớ ngữ nghĩa với PGvector | `spring-ai-starter-vector-store-pgvector` | PostgreSQL có pgvector, Embedding Model, cấu hình Vector Store và schema |

Ví dụ: khi chuyển từ lưu bộ nhớ trong RAM sang JDBC, **giữ nguyên một phiên bản BOM** và thêm đúng starter JDBC; không cần đi tìm một phiên bản riêng cho starter JDBC:

```xml
<!-- Chỉ thêm dependency này vào phần <dependencies> của pom.xml. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

Tương đương trong Gradle:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
```

Với bộ nhớ ngữ nghĩa, có thể thêm PGvector starter (cùng BOM) và một Embedding Model phù hợp. **Vector Store không tự có dữ liệu ký ức chỉ vì được khai báo dependency**: bạn vẫn phải cấu hình kết nối, cơ chế ghi/truy xuất embedding và cách Advisor sử dụng dữ liệu.

### Lưu ý về thay đổi API kể từ Spring AI 2.1

**Trong Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các auto-configuration/repository tương ứng đã được đánh dấu deprecated, dự kiến loại bỏ ở 3.0.0.** Các API này vẫn hoạt động trong 2.1, nên phù hợp để đọc hiểu hoặc bảo trì ứng dụng hiện hữu, nhưng với ứng dụng mới nên tìm hiểu **Session Memory** và `SessionMemoryAdvisor`/`SessionTurnAdvisor`. `VectorStoreChatMemoryAdvisor` không nằm trong danh sách deprecated này.

Vì thế, các ví dụ dùng JDBC `ChatMemoryRepository` ở phần trên có mục tiêu **minh họa quản lý dependency cho mạch học ChatMemory/Advisors**. Nếu thiết kế ứng dụng mới theo 2.1, hãy cân nhắc **thay** starter JDBC chat memory bằng:

```xml
<!-- Cách chọn Session Memory mới trong Spring AI 2.1 -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

hoặc với Gradle:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-session-jdbc")
```

Thao tác này còn đòi hỏi chuyển code quản lý hội thoại sang Session API và các Advisor tương ứng; **đổi dependency một mình chưa phải là quá trình migrate hoàn chỉnh**. Bản 1.x và 2.x cũng có một số tên artifact khác nhau, nên luôn xem hướng dẫn nâng cấp nếu học theo ví dụ cũ.

## 7. Kiểm tra kết quả quản lý phụ thuộc

Việc chỉ nhìn vào `pom.xml` hoặc `build.gradle` chưa cho biết chắc chắn phiên bản cuối cùng: cần kiểm tra dependency graph mà công cụ build đã phân giải.

**Maven** (chạy tại thư mục chứa `pom.xml`):

```bash
# Xem phần dependency management và cấu hình có hiệu lực.
mvn help:effective-pom

# Liệt kê cây các dependency Spring AI thực sự tham gia build.
mvn dependency:tree -Dincludes=org.springframework.ai
```

**Gradle** (chạy từ thư mục dự án có Gradle Wrapper):

```bash
# macOS/Linux:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-ai-starter-model-openai

# Windows PowerShell:
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency spring-ai-starter-model-openai
```

Đối chiếu kết quả với những điều sau:

1. BOM đã được import đúng tọa độ và phiên bản dự kiến.
2. Các starter Spring AI khai báo trực tiếp được phân giải theo cùng nhánh phiên bản dự kiến, chẳng hạn `2.1.0` trong ví dụ.
3. Không có dependency nào bị gán phiên bản khác ngoài ý muốn qua khai báo trực tiếp, constraint hoặc thư viện bắc cầu.
4. Môi trường chạy có đủ `DataSource`/driver khi dùng repository JDBC; dependency graph chỉ kiểm tra thư viện, không thay thế kiểm thử kết nối hay cấu hình runtime.

### Các lỗi thường gặp

| Biểu hiện | Nguyên nhân nên kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Maven báo `'dependencies.dependency.version' is missing` cho starter Spring AI | Chưa import BOM, import sai vị trí hoặc viết sai `groupId`/`artifactId` | Đảm bảo BOM ở `<dependencyManagement>` và starter ở `<dependencies>` |
| Gradle báo `Could not find org.springframework.ai:...` | Sai phiên bản/artifact hoặc chưa có Maven Central | Đối chiếu tên starter trong tài liệu đúng phiên bản; thêm `mavenCentral()` |
| Có `NoClassDefFoundError`/`NoSuchMethodError` | Phiên bản module bị pha trộn hoặc API đã đổi khi nâng cấp | Xem dependency tree/`dependencyInsight` và upgrade notes |
| Hai module Spring AI được phân giải ở các phiên bản không mong muốn | Khai báo `version` trực tiếp, constraint khác hoặc transitive dependency chi phối | Gỡ override không cần thiết, thống nhất BOM, kiểm tra nguyên nhân resolution |
| Có starter JDBC nhưng không tạo được bảng hoặc không kết nối DB | Chưa cấu hình `DataSource`, driver hay khởi tạo schema | Kiểm tra cấu hình runtime và chiến lược migration/schema, không sửa BOM một cách mù quáng |

Không cần thêm repository cho bản Spring AI **GA trên Maven Central**. Với milestone/snapshot, chỉ khai báo kho phát hành phù hợp khi thực sự dùng phiên bản preview; tránh đưa snapshot vào dự án chỉ vì thấy một ví dụ cũ có dòng cấu hình repository.

## 8. Quy ước thực tế khi nâng cấp và vận hành

Một nhóm làm việc nên tập trung phiên bản Spring AI tại một nơi dễ thấy: `spring-ai.version` trong Maven hoặc biến/convention quản lý phiên bản ở Gradle. Khi nâng cấp, đổi một phiên bản BOM có chủ đích, đọc release/upgrade notes và chạy lại kiểm tra dependency, compile và các luồng hội thoại quan trọng.

Riêng ứng dụng dùng Memory Advisors, cần tách rõ ba nhóm quyết định:

- **Phiên bản thư viện:** BOM đảm bảo quản lý phiên bản các module Spring AI được chọn.
- **Hành vi bộ nhớ:** `ChatMemory`/Session Memory, giới hạn cửa sổ thông điệp, thứ tự Advisors và cách truy xuất Vector Store quyết định ngữ cảnh đưa vào prompt, từ đó ảnh hưởng chi phí token và chất lượng câu trả lời.
- **Vận hành và quyền riêng tư:** quản lý conversation/session ID theo người dùng, thời hạn giữ dữ liệu, quyền truy cập, mã hóa và bí mật API key là trách nhiệm thiết kế ứng dụng. Import BOM không tự thực hiện các chính sách đó.

Không đưa API key trực tiếp vào `pom.xml`, `build.gradle` hay mã nguồn commit lên repository. Dùng biến môi trường hoặc hệ thống quản lý secrets. Khi mở rộng sang JDBC hay Vector Store, cân nhắc migration cơ sở dữ liệu, quyền truy cập theo tenant và vòng đời xóa dữ liệu hội thoại ngay từ đầu.

## 9. Thực hành

**Bài tập 1 — Maven:** Tạo một ứng dụng Spring Boot `4.2.0`, import `spring-ai-bom:2.1.0` vào `dependencyManagement`, thêm `spring-ai-starter-model-openai` và chạy `mvn dependency:tree -Dincludes=org.springframework.ai`. Xác nhận không phải ghi phiên bản Spring AI ở dependency starter.

**Bài tập 2 — Gradle:** Tạo cấu hình tương đương bằng Kotlin hoặc Groovy DSL; import cả Spring Boot BOM và Spring AI BOM, rồi chạy `dependencyInsight`. Giải thích BOM nào quản lý các dependency Spring AI và BOM nào quản lý H2.

**Bài tập 3 — Mở rộng bộ nhớ:** Chọn một trong hai hướng: thêm JDBC chat memory starter để nghiên cứu `ChatMemoryRepository` trong hệ thống hiện hữu, hoặc thêm Session JDBC starter để xây dựng theo API mới. Ghi lại lý do chọn, dependency nào thay đổi và vì sao việc import BOM không đồng nghĩa đã có cơ chế lưu/truy xuất hội thoại hoàn chỉnh.

**Tự kiểm tra:** Nếu bạn đã import `spring-ai-bom` nhưng không thể inject một `ChatModel`, nguyên nhân đầu tiên cần kiểm tra là gì? — Hãy xem đã khai báo **starter của nhà cung cấp mô hình** và các thông số kết nối hay chưa; BOM chỉ quản lý phiên bản.

## Tài liệu tham khảo

- [Spring AI — Getting Started và Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI 2.1.0 GA — thông báo phát hành](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring AI — Chat Memory và thông báo deprecated](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Gradle User Manual — Platforms và Importing a BOM](https://docs.gradle.org/current/userguide/platforms.html)

> **Ghi nhớ:** BOM thống nhất **phiên bản** cho các module Spring AI được sử dụng; dependency chọn **tính năng**, còn cấu hình và mã ứng dụng xác định **hành vi bộ nhớ hội thoại**. Cả ba phần phải phối hợp đúng để một ứng dụng dùng Memory Advisors hoạt động ổn định.
