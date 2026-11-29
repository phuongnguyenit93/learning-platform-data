# Quản lý phiên bản bằng Spring AI BOM trong Maven hoặc Gradle

Khi xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, một ứng dụng thường sử dụng nhiều thư viện cùng hệ sinh thái: model provider, embedding, vector store, document reader và các thành phần Spring Boot. Nếu mỗi dependency tự khai báo một phiên bản, dự án dễ rơi vào tình trạng các module Spring AI không cùng release, hoặc một dependency kéo theo phiên bản thư viện không tương thích.

Spring AI cung cấp **Bill of Materials (BOM)** để quản lý phiên bản các artifact thuộc cùng một release train. Ta khai báo BOM một lần, sau đó thêm các dependency Spring AI mà không cần lặp lại phiên bản trên từng dòng. Maven và Gradle đều hỗ trợ cách quản lý này.

Bài học thuộc chương **Chuẩn bị môi trường** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, gồm nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất, bổ sung ngữ cảnh, đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Giải thích BOM quản lý dependency version như thế nào và vì sao Spring AI nên được quản lý theo một release train.
- Cấu hình Spring AI BOM trong Maven và Gradle.
- Phân biệt vai trò của Spring AI BOM với Spring Boot parent hoặc Spring Boot BOM.
- Kiểm tra phiên bản thực tế được Maven hoặc Gradle phân giải và xử lý xung đột thường gặp.
- Nâng cấp Spring AI có kiểm soát trong dự án một module hoặc nhiều module.

## 1. Vì sao cần quản lý phiên bản tập trung?

Một ứng dụng RAG có thể sử dụng nhiều thành phần Spring AI. Ví dụ, ứng dụng dùng model OpenAI để sinh câu trả lời, một embedding model để biểu diễn nội dung, và PostgreSQL với pgvector để lưu vector. Các thành phần này cần tương thích với nhau và với nền tảng Spring Boot mà dự án đang sử dụng.

Nếu khai báo phiên bản riêng cho từng dependency, cấu hình có thể trông như sau:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
        <version>1.0.1</version>
    </dependency>
</dependencies>
```

Ví dụ trên cố ý minh họa tình huống hai starter dùng hai phiên bản khác nhau. Khi các artifact được phát hành và kiểm thử theo một release train, việc trộn phiên bản có thể dẫn đến lỗi biên dịch, lỗi lúc chạy hoặc hành vi không nhất quán. Ngay cả khi các dependency đang dùng cùng phiên bản, việc lặp lại version ở nhiều nơi vẫn làm tăng công sức bảo trì.

BOM giải quyết việc này bằng cách tập trung các quy tắc phiên bản vào một nơi. Dự án chọn một phiên bản Spring AI BOM phù hợp, rồi để Maven hoặc Gradle áp dụng các version được BOM quản lý cho dependency tương ứng.

## 2. BOM là gì?

BOM là viết tắt của **Bill of Materials**. Trong Maven, BOM thường là một artifact có packaging `pom`, chứa các khai báo trong `dependencyManagement`. Nó mô tả phiên bản được khuyến nghị cho một tập dependency liên quan.

Spring AI BOM có tọa độ Maven:

```text
groupId:    org.springframework.ai
artifactId: spring-ai-bom
version:    phiên bản Spring AI release train mà dự án lựa chọn
```

Khi import BOM, ứng dụng có thể khai báo dependency Spring AI mà không ghi version ở từng dependency. Công cụ build sẽ tra version được quản lý từ BOM.

Ví dụ về ý tưởng:

```text
Spring AI BOM:  <một phiên bản release>
    ├── Spring AI model starter
    ├── Spring AI embedding integration
    ├── Spring AI vector store integration
    └── Các artifact Spring AI liên quan
```

BOM có một số đặc điểm quan trọng:

- BOM quản lý phiên bản; bản thân việc import BOM **không tự thêm tất cả dependency** vào ứng dụng.
- Ứng dụng vẫn phải khai báo những starter hoặc thư viện mà mã nguồn thực sự sử dụng.
- Dependency không có version sẽ nhận version do BOM quản lý nếu artifact đó nằm trong BOM.
- Dependency khai báo version riêng có thể ghi đè lựa chọn được quản lý. Vì vậy, không nên thêm version tùy tiện vào từng dependency Spring AI.
- BOM không thay thế việc chọn phiên bản Java, Spring Boot, plugin Maven hoặc Gradle. Các thành phần đó có quy tắc quản lý riêng.

## 3. Chọn phiên bản tương thích trước khi cấu hình

Trước khi thêm BOM, cần xác định release Spring AI phù hợp với phiên bản Spring Boot và Java của dự án. Không nên chọn phiên bản Spring AI chỉ vì đó là số mới nhất xuất hiện trong một ví dụ trên Internet.

Thực hiện theo thứ tự:

1. Xác định phiên bản Java mà môi trường build và môi trường chạy hỗ trợ.
2. Xác định phiên bản Spring Boot hiện tại hoặc phiên bản dự án dự định sử dụng.
3. Tra tài liệu phát hành và ma trận tương thích của Spring AI cho release train tương ứng.
4. Chọn một phiên bản Spring AI ổn định phù hợp, sau đó dùng chính phiên bản đó cho BOM.
5. Chỉ thêm repository milestone hoặc snapshot nếu chủ động sử dụng bản phát hành thử nghiệm và tài liệu của release đó yêu cầu.

Trong các ví dụ tiếp theo, `SPRING_AI_VERSION` hoặc `springAiVersion` là chỗ giữ phiên bản đã chọn. Các chuỗi `1.x.y` trong ví dụ chỉ là ký hiệu thay thế; hãy điền số phiên bản phát hành thực tế tương thích với dự án, không sao chép nguyên ký hiệu này vào file build.

Spring Boot và Spring AI BOM có phạm vi quản lý liên quan nhưng khác nhau:

| Thành phần | Vai trò |
|---|---|
| Spring Boot parent hoặc Spring Boot BOM | Quản lý dependency và cấu hình build thuộc hệ sinh thái Spring Boot, bao gồm các thư viện nền tảng tương ứng với release Boot |
| Spring AI BOM | Quản lý phiên bản các artifact Spring AI thuộc release train được chọn |
| Maven hoặc Gradle plugin | Cung cấp tác vụ build, đóng gói, kiểm thử và các chức năng của công cụ build |
| Java toolchain hoặc cấu hình compiler | Xác định JDK và mức ngôn ngữ dùng để biên dịch |

Khi dự án dùng Spring Boot parent, có thể tiếp tục dùng parent đó và import thêm Spring AI BOM. Không thay phiên bản Spring Boot bằng phiên bản Spring AI; hai giá trị thuộc hai hệ phát hành khác nhau.

## 4. Cấu hình Spring AI BOM trong Maven

Trong Maven, import BOM bên trong `dependencyManagement`, với `type` là `pom` và `scope` là `import`. Sau đó, khai báo các dependency Spring AI trong `dependencies` mà không cần ghi version nếu BOM quản lý chúng.

### 4.1. Dự án dùng Spring Boot parent

Đây là cách thường gặp ở một ứng dụng Spring Boot. Spring Boot parent tiếp tục quản lý cấu hình và dependency của Spring Boot; Spring AI BOM quản lý các artifact Spring AI.

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.x.y</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rag-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.x.y</spring-ai.version>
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
</project>
```

Trong dự án thực tế, thay `3.x.y` bằng phiên bản Spring Boot đã chọn. Maven không phân giải property được khai báo trong chính POM con để xác định version của parent, vì vậy version parent được ghi trực tiếp trong phần `<parent>`. `3.x.y` và `1.x.y` trong ví dụ là chỗ giữ chỗ, không phải giá trị hợp lệ để build.

Phần quyết định để dùng Spring AI BOM là:

```xml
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
```

Và dependency Spring AI được khai báo mà không có thẻ `<version>`:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

### 4.2. Dự án không dùng Spring Boot parent

Một dự án có thể kế thừa parent POM nội bộ hoặc cần tự quản lý dependency management. Khi đó, có thể import Spring Boot BOM và Spring AI BOM trong `dependencyManagement`, theo hướng dẫn tương thích của hai release đã chọn.

Ví dụ cấu trúc rút gọn:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Khi import nhiều BOM, cần xem xét các dependency được quản lý trùng nhau và quy tắc ưu tiên của Maven. Không tự thêm một version riêng để che xung đột mà chưa kiểm tra effective POM và ma trận tương thích. Nếu dự án đã có một parent POM quản lý Spring Boot, hãy xác định rõ parent đó đang cung cấp những dependency management nào trước khi import thêm BOM.

### 4.3. Khai báo property dùng chung

Nên đặt version Spring AI tại một property duy nhất:

```xml
<properties>
    <spring-ai.version>1.x.y</spring-ai.version>
</properties>
```

Khi nâng cấp release train, thay đổi property này và kiểm tra lại các dependency được phân giải. Cách làm này giúp tránh tình trạng mỗi starter dùng một số phiên bản riêng.

## 5. Cấu hình Spring AI BOM trong Gradle

Gradle hỗ trợ Maven BOM thông qua dependency notation `platform(...)`. Khai báo BOM trong khối `dependencies`, sau đó khai báo dependency Spring AI mà không ghi version.

Nên đặt phiên bản tại `gradle.properties` để các module có thể sử dụng chung:

```properties
springAiVersion=1.x.y
```

### 5.1. Gradle Groovy DSL

Trong `build.gradle`:

```groovy
def springAiVersion = providers.gradleProperty('springAiVersion').get()

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'
}
```

`platform(...)` đưa các dependency constraint được khai báo trong BOM vào quá trình phân giải dependency của configuration. Khi starter thuộc BOM được khai báo mà không có version, Gradle sử dụng constraint tương ứng để chọn phiên bản.

### 5.2. Gradle Kotlin DSL

Trong `build.gradle.kts`:

```kotlin
val springAiVersion: String by project

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
}
```

Kotlin DSL đọc property `springAiVersion` từ `gradle.properties` thông qua delegated property. Tên property phải trùng khớp chính xác.

### 5.3. `platform` và `enforcedPlatform`

Gradle có hai cách thường được nhắc đến khi nhập BOM:

| Cách khai báo | Hành vi | Khi nên dùng |
|---|---|---|
| `platform(...)` | Áp dụng dependency constraints từ BOM; quá trình phân giải vẫn xét các yêu cầu phiên bản khác theo quy tắc của Gradle | Lựa chọn mặc định cho phần lớn ứng dụng |
| `enforcedPlatform(...)` | Ép các phiên bản do platform chỉ định và có thể truyền ảnh hưởng ép phiên bản đến các dependency tiêu thụ nó | Chỉ dùng khi có chủ đích kiểm soát chặt phiên bản và hiểu tác động lan truyền |

Ví dụ:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
}
```

Không nên chuyển sang `enforcedPlatform` chỉ để làm cho một lỗi xung đột biến mất. Trước tiên hãy tìm dependency nào đang yêu cầu phiên bản khác, xác định nguyên nhân và kiểm tra tính tương thích. Ép phiên bản có thể khiến build thành công nhưng tạo ra lỗi lúc chạy nếu một thư viện thực sự cần API của phiên bản khác.

## 6. Chọn starter và thư viện Spring AI cần thiết

BOM chỉ quản lý version. Ứng dụng phải khai báo đúng các artifact cho chức năng cần sử dụng. Một ứng dụng RAG cơ bản có thể cần các nhóm sau:

| Nhu cầu | Ví dụ thành phần |
|---|---|
| Gọi mô hình sinh câu trả lời | Starter cho model provider mà ứng dụng chọn |
| Tạo embedding | Starter hoặc integration cho embedding model tương ứng; có thể dùng chung provider nếu được hỗ trợ |
| Lưu và truy xuất vector | Starter cho vector store như pgvector, nếu chọn PostgreSQL |
| Đọc tài liệu | Document reader hoặc thư viện tích hợp phù hợp với định dạng nguồn |
| Tích hợp Spring Boot | Các starter Spring Boot và cấu hình ứng dụng cần thiết |

Ví dụ trong bài sử dụng `spring-ai-starter-model-openai` và `spring-ai-starter-vector-store-pgvector` để minh họa cách khai báo. Tên artifact có thể thay đổi giữa các thế hệ Spring AI; hãy đối chiếu tài liệu của release train đang sử dụng trước khi thêm dependency.

Chỉ thêm starter cần thiết. Nếu ứng dụng không sử dụng pgvector thì không cần đưa starter pgvector vào chỉ vì ví dụ có nó. Nếu đổi model provider hoặc vector store, hãy thay artifact tương ứng và kiểm tra cấu hình kết nối, credential, embedding dimension cùng các yêu cầu của hạ tầng.

## 7. Quản lý BOM trong dự án nhiều module

Một dự án RAG có thể chia thành các module như `rag-api`, `rag-ingestion`, `rag-retrieval` và `rag-storage`. Nếu mỗi module tự khai báo version Spring AI, chúng có thể lệch nhau sau một vài lần nâng cấp.

### 7.1. Maven multi-module

Đặt Spring AI BOM trong `dependencyManagement` của parent POM chung. Các module con kế thừa parent sẽ dùng được version management đó khi khai báo dependency Spring AI.

```text
rag-parent (packaging: pom)
├── dependencyManagement
│   └── Spring AI BOM: spring-ai.version
├── rag-api
├── rag-ingestion
├── rag-retrieval
└── rag-storage
```

Parent POM quản lý phiên bản tập trung; mỗi module con chỉ khai báo những starter hoặc thư viện mà module đó thực sự cần. Nếu module con không kế thừa parent POM này, nó không tự động nhận dependency management chỉ vì cùng nằm trong một thư mục hoặc cùng thuộc một repository.

### 7.2. Gradle multi-project

Với Gradle, có thể đặt `springAiVersion` trong `gradle.properties` ở root project. Mỗi module sử dụng Spring AI thêm cùng BOM vào configuration của module đó, hoặc dự án có thể đóng gói quy tắc chung trong convention plugin.

Ví dụ ở một module:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Việc khai báo property tại root giúp các module dùng chung một số phiên bản, nhưng không tự động thêm BOM vào tất cả configuration của mọi module. Hãy bảo đảm mỗi module cần Spring AI đều áp dụng quy tắc dependency management tương ứng.

## 8. Repository và nguồn tải dependency

Với bản phát hành ổn định được công bố trên Maven Central, dự án Maven hoặc Gradle thông thường có thể dùng cấu hình repository mặc định của hệ sinh thái Spring Boot hoặc cấu hình Maven Central hiện có.

Chỉ cấu hình repository bổ sung khi phiên bản đã chọn yêu cầu, ví dụ khi thử milestone hoặc snapshot. Trong trường hợp đó:

- Dùng đúng repository được tài liệu của release đó hướng dẫn.
- Không trộn snapshot và release ổn định trong môi trường production nếu chưa có quy trình kiểm soát.
- Ghi rõ lý do dùng bản thử nghiệm và kế hoạch chuyển về bản ổn định.
- Kiểm tra cache và metadata repository khi gặp lỗi không tìm thấy artifact; không vội đổi version để né lỗi tải xuống.

Một lỗi `Could not find artifact` có thể do sai tọa độ artifact, sai version, repository chưa được cấu hình hoặc repository chưa đồng bộ. Hãy xác định nguyên nhân trước khi sửa cấu hình.

## 9. Kiểm tra phiên bản Maven thực sự sử dụng

Khai báo BOM đúng chưa đủ; cần kiểm tra dependency tree và effective POM để biết Maven đã áp dụng quy tắc quản lý nào.

Các lệnh hữu ích:

```bash
# Xem dependency tree, gồm cả dependency bắc cầu
mvn dependency:tree

# Lọc các dependency Spring AI nếu môi trường hỗ trợ cú pháp lọc
mvn dependency:tree -Dincludes=org.springframework.ai

# Xem POM sau khi kế thừa parent và import BOM
mvn help:effective-pom
```

Khi đọc kết quả, chú ý:

- Các artifact Spring AI có cùng release version như dự kiến hay không.
- Có dependency nào khai báo version trực tiếp và ghi đè version quản lý không.
- Có nhiều phiên bản của cùng một thư viện xuất hiện trong cây dependency không.
- Một dependency bắc cầu có yêu cầu phiên bản khác với BOM hay không.
- Parent POM hoặc BOM khác có quản lý cùng artifact và tạo ra kết quả ngoài dự kiến không.

`dependency:tree` cho biết đường đi dependency và phiên bản được phân giải. `effective-pom` giúp xem kết quả kết hợp từ parent, property, profile và dependency management. Dùng cả hai khi cần truy tìm nguồn của một version.

## 10. Kiểm tra phiên bản Gradle thực sự sử dụng

Gradle cung cấp báo cáo dependency theo configuration và lệnh `dependencyInsight` để giải thích vì sao một phiên bản được chọn.

```bash
# Xem dependency của runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# Tìm nguyên nhân chọn phiên bản cho một dependency Spring AI
./gradlew dependencyInsight \
    --dependency spring-ai-starter-model-openai \
    --configuration runtimeClasspath
```

Trên Windows có thể chạy `gradlew.bat` thay cho `./gradlew`.

Trong báo cáo, chú ý các thông tin:

- Dependency được yêu cầu trực tiếp hay được kéo vào gián tiếp.
- Constraint từ Spring AI BOM có tham gia phân giải hay không.
- Có dependency nào yêu cầu phiên bản khác và khiến Gradle chọn phiên bản khác không.
- Có quy tắc resolution strategy hoặc platform khác tác động đến kết quả không.

Nếu dùng `enforcedPlatform`, hãy kiểm tra cả tác động đến dependency bắc cầu và các module tiêu thụ thư viện. Không đánh giá kết quả chỉ dựa trên việc lệnh build kết thúc thành công.

## 11. Nâng cấp Spring AI BOM có kiểm soát

Nâng cấp BOM có thể kéo theo thay đổi API, cấu hình, starter hoặc hành vi tích hợp. Vì vậy, nên xem việc nâng cấp là một thay đổi có phạm vi rõ ràng.

Quy trình gợi ý:

1. Ghi nhận version Spring AI hiện tại, version Spring Boot, Java và danh sách integration đang sử dụng.
2. Đọc release notes và hướng dẫn migration của phiên bản đích; xác nhận tương thích với Spring Boot và Java.
3. Thay đổi duy nhất property hoặc khai báo BOM đang quản lý Spring AI.
4. Kiểm tra dependency tree hoặc dependency insight để phát hiện version ngoài dự kiến.
5. Build và chạy các kiểm thử liên quan đến khởi động ứng dụng, model provider, embedding, vector store, nạp tài liệu và truy xuất.
6. Kiểm tra cấu hình kết nối và kết quả truy xuất trên một bộ dữ liệu thử nghiệm đại diện.
7. Ghi nhận version mới và lý do nâng cấp trong lịch sử thay đổi của dự án.

Không nên đồng thời nâng cấp nhiều thành phần nền tảng không liên quan nếu chưa có kế hoạch kiểm tra tương ứng. Khi có lỗi sau nâng cấp, dependency tree giúp xác định lỗi đến từ version resolution, còn release notes và migration guide giúp xác định thay đổi API hoặc cấu hình.

## 12. BOM và tính tái lập của build

BOM tạo ra một bộ quy tắc quản lý phiên bản nhất quán, nhưng không đồng nghĩa với việc toàn bộ kết quả phân giải dependency đã được khóa bất biến trong mọi tình huống.

Với Gradle, dự án có thể bật dependency locking để ghi nhận các phiên bản thực tế đã phân giải và dùng chúng cho các lần build tiếp theo. Với Maven, có thể tăng khả năng kiểm soát bằng cách quản lý dependency tập trung, kiểm tra dependency convergence và giữ cấu hình build trong source control. Dù dùng công cụ nào, cần cập nhật lock hoặc cấu hình kiểm soát một cách có chủ đích khi nâng cấp.

Phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| BOM | Khai báo các version được khuyến nghị hoặc quản lý cho một nhóm dependency |
| Dependency resolution | Công cụ build chọn phiên bản cuối cùng dựa trên BOM, yêu cầu của dependency khác và quy tắc phân giải |
| Dependency locking | Ghi nhận phiên bản đã phân giải để các lần build sau có thể tái sử dụng cùng lựa chọn |

Một build có thể import đúng BOM nhưng vẫn chọn phiên bản khác nếu có version override hoặc quy tắc phân giải khác. Do đó, hãy kiểm tra kết quả thực tế và lưu lại những thay đổi dependency quan trọng.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Maven báo thiếu version cho dependency | BOM chưa được import đúng hoặc artifact không được BOM quản lý | Kiểm tra `dependencyManagement`, tọa độ BOM, version và `effective-pom` |
| Maven không tìm thấy Spring AI BOM | Sai version, tọa độ hoặc repository | Kiểm tra groupId, artifactId, version và nguồn repository của release |
| Gradle báo không tìm thấy version phù hợp | BOM không nằm trong configuration đang dùng hoặc artifact/version không đúng | Kiểm tra `dependencies` và `dependencyInsight` trên đúng configuration |
| Các module Spring AI có version khác nhau | Khai báo version trực tiếp hoặc có platform khác tham gia | Tìm dependency yêu cầu version khác; bỏ override không cần thiết và kiểm tra lại |
| Build thành công nhưng lỗi `NoSuchMethodError` lúc chạy | Các thư viện không tương thích hoặc version bắc cầu bị thay đổi | Kiểm tra runtime dependency tree, release notes và version resolution |
| Không tải được milestone hoặc snapshot | Thiếu repository thử nghiệm hoặc cache metadata cũ | Dùng repository chính thức cho đúng release; chỉ làm mới cache khi có căn cứ |
| Nâng BOM làm ứng dụng không khởi động | Có thay đổi API, auto-configuration hoặc điều kiện tương thích | Đối chiếu migration guide, kiểm tra stack trace và thử các integration riêng biệt |
| Có nhiều version do cấu hình `enforcedPlatform` | Nhiều platform ép version hoặc cấu hình không đồng nhất | Kiểm tra tất cả platform và phạm vi áp dụng; chỉ giữ ép version khi có lý do kỹ thuật rõ ràng |

Một số nguyên tắc xử lý lỗi:

- Kiểm tra tọa độ artifact trước khi thay đổi version.
- Kiểm tra version đã được phân giải thay vì chỉ nhìn file build.
- Không thêm version riêng cho từng dependency để che một lỗi BOM.
- Không xóa dependency hoặc repository tùy tiện khi chưa hiểu nguồn phát sinh.
- Sau khi sửa, chạy lại kiểm tra dependency và build trên đúng module, đúng configuration.

## 14. Ví dụ thực tế: cấu hình dependency cho ứng dụng RAG

Giả sử một ứng dụng Spring Boot có các chức năng:

- Dùng một model provider để sinh câu trả lời.
- Tạo embedding cho các đoạn tài liệu.
- Lưu vector trong PostgreSQL với pgvector.
- Truy xuất các đoạn liên quan trước khi gọi LLM.

Nhóm phát triển thống nhất một phiên bản Spring AI tương thích với Spring Boot và Java của dự án. Phiên bản được lưu ở một property, sau đó import BOM.

Trong Maven, nhóm khai báo Spring AI BOM ở `dependencyManagement`, rồi thêm các starter cần thiết mà không lặp lại version. Trong Gradle, nhóm khai báo `springAiVersion` ở `gradle.properties`, thêm `platform(...)` và các starter tương ứng. Cả hai công cụ đều dùng cùng một release train cho các module Spring AI.

Sau khi cấu hình, nhóm kiểm tra dependency tree hoặc dependency insight để xác nhận các artifact Spring AI được phân giải đúng phiên bản. Tiếp đó, nhóm build ứng dụng và chạy kiểm thử tích hợp: kết nối model provider, tạo embedding, lưu và truy xuất vector. Nếu một module có version khác dự kiến, nhóm truy ngược dependency yêu cầu version đó trước khi tiếp tục.

## 15. Checklist trước khi hoàn tất cấu hình

- [ ] Đã xác định phiên bản Java và Spring Boot của dự án.
- [ ] Đã kiểm tra ma trận tương thích và release notes của Spring AI.
- [ ] Đã chọn một phiên bản Spring AI BOM ổn định phù hợp.
- [ ] Maven import BOM trong `dependencyManagement`, hoặc Gradle áp dụng `platform(...)` cho configuration cần thiết.
- [ ] Dependency Spring AI không khai báo version riêng nếu BOM đã quản lý artifact đó.
- [ ] Mỗi module khai báo đúng starter hoặc integration mà nó thực sự sử dụng.
- [ ] Chỉ cấu hình repository bổ sung khi phiên bản đã chọn yêu cầu.
- [ ] Đã kiểm tra dependency tree hoặc dependency insight.
- [ ] Đã build và kiểm thử các integration quan trọng của ứng dụng RAG.
- [ ] Đã ghi nhận thay đổi dependency để có thể xem xét và tái lập.

Quản lý phiên bản bằng Spring AI BOM giúp các artifact Spring AI trong dự án tuân theo một release train và giảm việc khai báo version lặp lại. Maven import BOM trong `dependencyManagement`; Gradle áp dụng BOM bằng `platform(...)`. Chất lượng cấu hình vẫn phụ thuộc vào việc chọn đúng release tương thích, kiểm tra phiên bản thực tế được phân giải và nâng cấp có kiểm soát.
