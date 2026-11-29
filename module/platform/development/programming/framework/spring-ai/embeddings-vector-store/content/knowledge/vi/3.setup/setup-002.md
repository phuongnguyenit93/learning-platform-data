# Quản lý phụ thuộc bằng Spring AI BOM trong Maven hoặc Gradle

Một ứng dụng Spring AI thường cần nhiều thư viện phối hợp: starter cho mô hình tạo embedding, starter cho vector store, thư viện tích hợp với Spring Boot và driver của hệ quản trị cơ sở dữ liệu. Các module Spring AI cần được chọn theo những phiên bản tương thích. Nếu khai báo phiên bản riêng cho từng module, dự án dễ gặp tình trạng lệch phiên bản, thiếu lớp, lỗi auto-configuration hoặc xung đột dependency khi chạy.

**Spring AI BOM (Bill of Materials)** giúp quản lý tập trung phiên bản các module Spring AI. Dự án khai báo BOM một lần trong Maven hoặc Gradle, sau đó thêm các starter cần dùng mà không phải lặp lại phiên bản ở từng dependency. Cách làm này hữu ích khi ứng dụng kết hợp EmbeddingModel với VectorStore, chẳng hạn lưu embedding vào PostgreSQL thông qua PGvector.

Bài viết trình bày cách import BOM, khai báo starter, chọn phiên bản tương thích, kiểm tra dependency tree và xử lý xung đột trong cả Maven lẫn Gradle. Phiên bản 1.0.0 trong các đoạn cấu hình chỉ là giá trị minh họa cú pháp; khi áp dụng, hãy chọn một bản Spring AI phù hợp với phiên bản Spring Boot và Java của dự án.

## 1. Vì sao cần quản lý phiên bản phụ thuộc?

Giả sử ứng dụng cần các chức năng:

- Tạo embedding từ văn bản thông qua EmbeddingModel.
- Lưu vector, nội dung và metadata bằng VectorStore.
- Kết nối PostgreSQL và sử dụng PGvector để tìm kiếm tương đồng.
- Dùng Spring Boot auto-configuration để tạo và kết nối các bean cần thiết.

Mỗi chức năng có thể được cung cấp bởi một starter hoặc module riêng. Nếu khai báo từng thư viện với phiên bản độc lập, dự án có thể vô tình kết hợp các module được phát hành ở những thời điểm khác nhau.

Ví dụ, module model được nâng cấp nhưng module vector store vẫn ở phiên bản cũ. Khi biên dịch, dự án có thể gặp lỗi do API không còn tương thích. Trong một số trường hợp, ứng dụng vẫn biên dịch được nhưng lỗi xuất hiện khi khởi động vì các lớp hoặc phương thức mà auto-configuration cần không có trong classpath.

BOM giải quyết bài toán quản lý phiên bản ở cấp nhóm thư viện. Nó công bố các phiên bản được đề xuất cho một tập dependency có liên quan. Khi dự án import BOM, hệ thống build có thể áp dụng các phiên bản đó cho những dependency tương ứng.

BOM giúp:

- Giữ các module Spring AI trong một release train tương thích.
- Tránh lặp lại phiên bản ở nhiều dependency.
- Giảm lỗi do nâng cấp một module riêng lẻ.
- Giúp việc nâng cấp Spring AI tập trung vào một điểm cấu hình.
- Làm dependency declaration ngắn và dễ rà soát hơn.

BOM không tự thêm thư viện vào ứng dụng. Nó chỉ cung cấp quy tắc phiên bản. Dự án vẫn phải khai báo các starter hoặc module mà mã nguồn thực sự sử dụng.

## 2. BOM hoạt động như thế nào?

BOM là một POM có packaging là pom, chứa thông tin quản lý dependency. Khi một BOM được import, Maven hoặc Gradle có thể sử dụng các version constraint mà BOM công bố.

Có thể hình dung:

~~~text
              Spring AI BOM
                   |
          Quản lý phiên bản chung
                   |
       +-----------+-----------+
       |           |           |
       v           v           v
  Model starter  VectorStore  Các module
                 starter      Spring AI khác
       |           |
       v           v
  EmbeddingModel  PGvector
       |           |
       +-----+-----+
             |
             v
       Ứng dụng Spring Boot
~~~

Trong ứng dụng sử dụng Spring AI, BOM thường quản lý các dependency thuộc nhóm org.springframework.ai. Những thư viện ngoài nhóm này như PostgreSQL JDBC driver, logging hoặc một thư viện của nhà cung cấp khác có thể được quản lý bởi Spring Boot BOM hoặc BOM riêng của thư viện đó.

Điều này dẫn đến một nguyên tắc quan trọng: Spring AI BOM và Spring Boot BOM có phạm vi quản lý khác nhau. Một dự án Spring Boot có thể cần cả hai.

### 2.1. Phân biệt BOM với starter

| Thành phần | Vai trò |
|---|---|
| Spring AI BOM | Quản lý phiên bản các module Spring AI |
| Model starter | Đưa tích hợp một embedding/chat model vào classpath và kích hoạt auto-configuration tương ứng |
| Vector store starter | Đưa tích hợp một vector database vào classpath và cấu hình VectorStore |
| JDBC driver | Cung cấp kết nối đến hệ quản trị cơ sở dữ liệu |
| Spring Boot BOM | Quản lý phiên bản các thư viện trong hệ sinh thái Spring Boot |

Ví dụ, import Spring AI BOM không có nghĩa là ứng dụng đã có EmbeddingModel hoặc VectorStore. Ứng dụng vẫn phải khai báo model starter và vector store starter phù hợp.

### 2.2. BOM không quản lý mọi dependency trong dự án

Spring AI BOM chủ yếu quản lý các artifact do Spring AI phát hành. Nó không thay thế toàn bộ cơ chế quản lý dependency của Spring Boot và cũng không tự quản lý mọi plugin build.

Cần phân biệt:

- Dependency là thư viện được đưa vào classpath khi biên dịch hoặc chạy ứng dụng.
- Plugin Maven hoặc Gradle là thành phần mở rộng quá trình build.
- BOM quản lý phiên bản dependency thông qua dependency management hoặc dependency constraints.

Vì vậy, phiên bản Maven Compiler Plugin, Spring Boot Gradle Plugin hoặc plugin kiểm tra chất lượng mã nguồn cần được quản lý theo cơ chế plugin tương ứng.

## 3. Chọn phiên bản Spring AI phù hợp

Trước khi import BOM, cần xác định phiên bản Spring Boot, Java và Spring AI dự kiến sử dụng. Các release train của Spring AI được xây dựng để tương thích với một dải phiên bản nền tảng nhất định. Chỉ chọn phiên bản Spring AI mới nhất mà không kiểm tra yêu cầu nền tảng có thể dẫn đến lỗi build hoặc runtime.

Nên thực hiện theo thứ tự:

1. Xác định phiên bản Java mà dự án đang sử dụng.
2. Xác định phiên bản Spring Boot từ parent POM hoặc plugin cấu hình của Gradle.
3. Tra cứu tài liệu phát hành Spring AI để chọn release tương thích với phiên bản Spring Boot đó.
4. Kiểm tra yêu cầu của model provider và vector store mà ứng dụng định tích hợp.
5. Chọn một phiên bản Spring AI thống nhất cho toàn bộ module Spring AI.
6. Chạy build và kiểm tra dependency tree sau khi import BOM.

Không nên trộn các module Spring AI từ nhiều release train. Ví dụ, không nên cố định một phiên bản cho starter model rồi tự đặt một phiên bản khác cho starter PGvector nếu BOM đã quản lý cả hai.

Nếu dự án đang dùng một parent POM nội bộ, nên đặt phiên bản BOM ở cấu hình dùng chung để các module con có thể kế thừa. Với dự án Gradle nhiều module, có thể khai báo version catalog hoặc convention plugin để tập trung quản lý phiên bản.

## 4. Import Spring AI BOM trong Maven

### 4.1. Khai báo BOM trong dependencyManagement

Trong Maven, BOM được import bên trong phần dependencyManagement. Dependency đại diện cho BOM phải có:

- groupId là org.springframework.ai.
- artifactId là spring-ai-bom.
- type là pom.
- scope là import.
- version là phiên bản Spring AI đã chọn.

Ví dụ POM tối giản:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedding-search</artifactId>
    <version>1.0.0</version>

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
        <!-- Khai báo các starter cần dùng ở đây -->
    </dependencies>
</project>
~~~

Đoạn trên minh họa cấu trúc import BOM. Trong dự án thật, nên dùng một giá trị phiên bản duy nhất cho BOM, chẳng hạn đặt ở property rồi tham chiếu từ phần version. Nếu đã có property spring-ai.version trong parent POM, hãy tái sử dụng property đó để việc nâng cấp chỉ cần thay đổi một nơi.

Phần dependencyManagement không đưa các dependency vào classpath. Nó chỉ cung cấp phiên bản mặc định khi dependency tương ứng được khai báo trong phần dependencies.

### 4.2. Khai báo model starter và PGvector starter

Sau khi import BOM, có thể khai báo các starter Spring AI mà ứng dụng sử dụng mà không ghi version riêng:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Trong ví dụ:

- Model starter cung cấp tích hợp model để ứng dụng có thể sử dụng EmbeddingModel tương ứng.
- PGvector starter cung cấp tích hợp VectorStore với PostgreSQL/PGvector.
- PostgreSQL JDBC driver cho phép ứng dụng kết nối đến PostgreSQL. Phiên bản của driver thường được Spring Boot dependency management quản lý nếu dự án sử dụng Spring Boot BOM.

Tên artifact có thể thay đổi giữa các thế hệ phát hành. Hãy sử dụng đúng tên starter trong tài liệu của release Spring AI đã chọn, tránh trộn tên starter của thế hệ cũ với cấu hình BOM của thế hệ mới.

### 4.3. Kết hợp Spring Boot BOM và Spring AI BOM

Trong nhiều dự án, Spring Boot parent POM đã cung cấp dependency management cho thư viện thuộc hệ sinh thái Spring Boot. Spring AI BOM bổ sung quản lý cho các module Spring AI.

Ví dụ khi dùng Spring Boot parent:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>
~~~

Sau đó import Spring AI BOM trong dependencyManagement của dự án. Giá trị 3.x.y chỉ biểu thị vị trí cần điền phiên bản Spring Boot thực tế; phải chọn phiên bản tương thích với release Spring AI đang dùng.

Nếu dự án không kế thừa spring-boot-starter-parent mà import spring-boot-dependencies trực tiếp, có thể giữ BOM Spring Boot và bổ sung Spring AI BOM trong cùng dependencyManagement. Cần xem xét thứ tự và các override có chủ đích nếu nhiều BOM cùng quản lý một artifact.

Không nên xóa Spring Boot BOM chỉ vì đã import Spring AI BOM. Hai BOM giải quyết các phạm vi dependency khác nhau.

### 4.4. Dùng property để nâng cấp tập trung

Có thể định nghĩa phiên bản Spring AI trong properties:

~~~xml
<properties>
    <spring-ai.version>1.0.0</spring-ai.version>
</properties>
~~~

Sau đó tham chiếu property ở dependency BOM:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-bom</artifactId>
    <version>${spring-ai.version}</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

Khi nâng cấp, chỉ cần điều chỉnh spring-ai.version sau khi xác nhận release mới tương thích. Không cần sửa từng starter nếu chúng vẫn được BOM quản lý.

## 5. Import Spring AI BOM trong Gradle

Gradle hỗ trợ Maven BOM thông qua cơ chế platform. Đây là cách khai báo trực tiếp, không bắt buộc phải cài thêm plugin dependency management.

### 5.1. Gradle Groovy DSL

Trong file build.gradle:

~~~groovy
ext {
    springAiVersion = '1.0.0'
}

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:$springAiVersion")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'

    runtimeOnly 'org.postgresql:postgresql'
}
~~~

Dòng platform đưa các dependency constraints từ Spring AI BOM vào cấu hình dependency của Gradle. Các starter Spring AI sau đó không cần khai báo version riêng.

Nếu ứng dụng dùng nhiều module Gradle, có thể đặt springAiVersion ở root build.gradle hoặc trong một convention plugin để tất cả module sử dụng cùng một giá trị.

### 5.2. Gradle Kotlin DSL

Với file build.gradle.kts, cách khai báo tương đương:

~~~kotlin
val springAiVersion = "1.0.0"

dependencies {
    implementation(
        platform("org.springframework.ai:spring-ai-bom:$springAiVersion")
    )

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")

    runtimeOnly("org.postgresql:postgresql")
}
~~~

Điểm khác biệt chủ yếu là cú pháp Kotlin DSL. Nguyên tắc quản lý phiên bản không thay đổi: import BOM bằng platform rồi khai báo các starter mà ứng dụng cần.

### 5.3. Sử dụng dependency management plugin

Một số dự án Gradle đang dùng plugin io.spring.dependency-management để quản lý BOM theo cách gần với Maven. Khi plugin này đã được áp dụng, có thể import BOM như sau:

~~~groovy
dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:1.0.0"
    }
}
~~~

Sau đó khai báo dependency trong dependencies mà không ghi version.

Đây là một cách cấu hình khác. Trong dự án mới, Gradle native platform thường là lựa chọn đơn giản vì Gradle đã hỗ trợ BOM trực tiếp. Nếu dự án hiện tại đã chuẩn hóa theo dependency management plugin, có thể tiếp tục sử dụng quy ước đó để tránh tạo hai cơ chế quản lý phiên bản song song.

Không nên vừa import cùng một BOM bằng platform vừa import bằng plugin nếu không có lý do rõ ràng. Cấu hình trùng lặp làm việc giải quyết phiên bản khó đọc và khó chẩn đoán hơn.

## 6. BOM tham gia vào luồng xây dựng ứng dụng Spring AI như thế nào?

Khi ứng dụng được build, Maven hoặc Gradle đọc cấu hình dependency, áp dụng quy tắc phiên bản từ BOM, giải quyết các dependency bắc cầu và tạo classpath tương ứng.

Với ứng dụng tạo embedding và lưu vector, luồng tổng quát như sau:

~~~text
                 build.gradle / pom.xml
                           |
                           v
                    Import Spring AI BOM
                           |
                           v
                 Resolve dependency versions
                           |
             +-------------+-------------+
             |                           |
             v                           v
      Model starter              Vector store starter
             |                           |
             v                           v
       EmbeddingModel                 VectorStore
             |                           |
             +-------------+-------------+
                           |
                           v
                  Spring Boot application
                           |
                           v
                 Build classpath and run
~~~

BOM giúp các module Spring AI được chọn theo một bộ phiên bản thống nhất. Starter chịu trách nhiệm đưa tích hợp cần thiết vào classpath và kích hoạt auto-configuration theo điều kiện của Spring Boot.

Ví dụ, khi có model starter phù hợp và cấu hình thông tin truy cập nhà cung cấp, Spring AI có thể tạo bean EmbeddingModel. Khi có PGvector starter cùng cấu hình kết nối cơ sở dữ liệu phù hợp, ứng dụng có thể sử dụng VectorStore để thêm và truy vấn tài liệu.

BOM không tự cấu hình API key, endpoint, database URL, extension PGvector, số chiều vector hoặc metric tìm kiếm. Các cấu hình runtime này vẫn phải được cung cấp riêng.

## 7. Kiểm tra dependency sau khi import BOM

Sau khi khai báo BOM và starter, cần kiểm tra phiên bản mà công cụ build thực sự chọn. Việc này giúp phát hiện dependency bị override bởi parent POM, platform khác hoặc khai báo version trực tiếp.

### 7.1. Kiểm tra với Maven

Để xem dependency tree:

~~~bash
mvn dependency:tree
~~~

Có thể lọc kết quả theo nhóm Spring AI:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

Để xem các dependency đã được quản lý và phiên bản hiệu lực, có thể tạo effective POM:

~~~bash
mvn help:effective-pom
~~~

Khi kiểm tra, cần chú ý:

- Các artifact Spring AI có cùng release train như dự kiến.
- Không có starter cũ và starter mới cùng xuất hiện ngoài ý muốn.
- Không có version override không cần thiết.
- Các dependency provider và database được resolve đúng.
- Không có cảnh báo hoặc lỗi do dependency convergence.

Nếu một dependency có version không như mong đợi, hãy xem dependency path và kiểm tra parent POM, profile Maven hoặc dependencyManagement ở module cha.

### 7.2. Kiểm tra với Gradle

Để xem dependency tree của configuration runtime:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Trên Windows có thể chạy:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

Để kiểm tra một dependency cụ thể, sử dụng dependencyInsight:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-ai \
  --configuration runtimeClasspath
~~~

Lệnh dependencyInsight cho biết vì sao một phiên bản được chọn, constraint nào tác động và dependency nào đưa thư viện vào classpath.

Khi có nhiều BOM hoặc constraint, Gradle có thể chọn phiên bản theo quy tắc giải quyết xung đột. Vì vậy, không nên chỉ nhìn vào file build.gradle rồi kết luận phiên bản runtime đã đúng; hãy kiểm tra kết quả resolve thực tế.

### 7.3. Build và khởi động ứng dụng

Sau khi dependency tree phù hợp, chạy build:

~~~bash
mvn clean verify
~~~

Hoặc:

~~~bash
./gradlew clean build
~~~

Sau đó khởi động ứng dụng và kiểm tra các bean cần thiết có được tạo hay không. Một dependency tree đúng chưa đảm bảo cấu hình runtime đúng, vì API key, quyền truy cập model, database, extension PGvector và cấu hình vector store vẫn có thể thiếu.

## 8. Quản lý BOM trong dự án nhiều module

Một dự án có thể chia thành các module như API, ingestion, retrieval và persistence. Nếu từng module tự khai báo Spring AI BOM với các phiên bản khác nhau, việc nâng cấp sẽ khó kiểm soát.

Nên tập trung quản lý phiên bản ở cấp dự án.

### 8.1. Maven multi-module

Có thể import BOM ở parent POM để các module con kế thừa dependency management:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedding-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>ingestion</module>
        <module>retrieval</module>
        <module>api</module>
    </modules>

    <properties>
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
</project>
~~~

Các module con chỉ cần khai báo dependency mà chúng sử dụng. Ví dụ, ingestion có thể cần model starter để tạo embedding; retrieval có thể cần model starter và vector store starter. Phiên bản Spring AI vẫn được quản lý từ parent.

Lưu ý, dependencyManagement được kế thừa qua quan hệ parent POM. Chỉ khai báo BOM ở một POM aggregator không có quan hệ parent với các module con thì không tự động bảo đảm các module con kế thừa cấu hình đó.

### 8.2. Gradle multi-project

Với Gradle, có thể tập trung phiên bản ở root build script hoặc version catalog. Ví dụ dùng biến ở root:

~~~groovy
ext {
    springAiVersion = '1.0.0'
}

subprojects {
    dependencies {
        implementation platform(
            "org.springframework.ai:spring-ai-bom:$rootProject.springAiVersion"
        )
    }
}
~~~

Đoạn trên minh họa cách chia sẻ BOM cho các subproject có áp dụng Java plugin và configuration implementation. Nếu có module không phải ứng dụng Java hoặc không cần Spring AI, nên áp dụng platform tại các module cần thiết thay vì đưa dependency constraints vào mọi project.

Với dự án lớn, version catalog hoặc convention plugin giúp định nghĩa quy tắc rõ ràng hơn. Dù dùng cách nào, mục tiêu vẫn là có một nguồn quản lý phiên bản thống nhất và dễ kiểm tra.

## 9. Xử lý xung đột và lỗi thường gặp

### 9.1. Quên import BOM nhưng bỏ version ở starter

Nếu khai báo starter Spring AI mà không có version trực tiếp và cũng không có BOM quản lý, Maven thường báo thiếu version. Gradle có thể không resolve được dependency nếu không có constraint hoặc version khác cung cấp.

Cách xử lý:

- Xác nhận BOM đã được import đúng vị trí.
- Kiểm tra groupId và artifactId của BOM.
- Kiểm tra BOM có được kế thừa trong module đang build hay không.
- Kiểm tra version của BOM có tồn tại trong repository đang sử dụng.

### 9.2. Khai báo version riêng cho từng starter

Nếu BOM đã quản lý phiên bản nhưng một starter vẫn có version trực tiếp, khai báo trực tiếp có thể override lựa chọn từ BOM hoặc tạo ra một cấu hình khó dự đoán.

Nên bỏ version riêng khi không có yêu cầu đặc biệt. Nếu cần override để xử lý một bản vá, phải xác định rõ module bị override có tương thích với các module còn lại hay không và ghi nhận lý do trong dự án.

### 9.3. Trộn release train

Việc dùng starter model thuộc một release train và vector store starter thuộc release train khác có thể gây lỗi tương thích API hoặc auto-configuration.

Cách xử lý là để một Spring AI BOM quản lý toàn bộ module Spring AI. Nếu dependency tree cho thấy nhiều phiên bản Spring AI, hãy tìm dependency path hoặc khai báo override đã tạo ra sự khác biệt.

### 9.4. Nhầm Spring AI BOM với Spring Boot BOM

Spring AI BOM không thay thế Spring Boot BOM. Nếu dự án dùng Spring Boot, vẫn cần cơ chế quản lý dependency Spring Boot tương ứng.

Hãy kiểm tra compatibility matrix hoặc release notes của Spring AI để chọn đúng cặp phiên bản. Không nên nâng riêng Spring Boot hoặc Spring AI mà không kiểm tra yêu cầu của release còn lại.

### 9.5. Gradle chọn phiên bản khác dự kiến

Gradle có thể nhận constraint từ nhiều platform hoặc dependency khác nhau. Nếu có xung đột, phiên bản cuối cùng có thể khác với một giá trị mà người phát triển nhìn thấy trong file cấu hình.

Dùng dependencyInsight để xem lý do phiên bản được chọn. Tránh chuyển ngay sang enforcedPlatform để ép tất cả dependency, vì cách này có thể ép cả dependency bắc cầu và che khuất xung đột cần giải quyết.

### 9.6. Dependency đã resolve nhưng ứng dụng không tạo được bean

BOM chỉ giải quyết phiên bản. Nó không bảo đảm mọi điều kiện auto-configuration đều thỏa mãn.

Nếu không có EmbeddingModel hoặc VectorStore, hãy kiểm tra:

- Starter tương ứng đã được khai báo chưa.
- Dependency có nằm trong runtime classpath không.
- Provider có đủ API key và endpoint không.
- Cấu hình database có đúng không.
- PostgreSQL đã cài extension PGvector và tài khoản có quyền cần thiết chưa.
- Cấu hình số chiều và metric có tương thích với embedding model không.
- Có cấu hình loại trừ auto-configuration hoặc bean tùy chỉnh nào đang tác động không.

### 9.7. Tên artifact khác giữa các phiên bản tài liệu

Spring AI đã có những thay đổi về cách đặt tên starter qua các thế hệ phát hành. Khi nâng cấp từ một phiên bản cũ, không nên sao chép tên artifact từ hướng dẫn của release khác mà không kiểm tra.

Hãy đối chiếu tên dependency với tài liệu của đúng phiên bản Spring AI đang dùng. Sau khi đổi artifact, kiểm tra dependency tree để bảo đảm không còn module cũ được kéo vào ngoài ý muốn.

## 10. Quy trình nâng cấp Spring AI BOM

Khi cần nâng cấp Spring AI, có thể áp dụng quy trình sau:

1. Xác định phiên bản Spring Boot và Java hiện tại.
2. Đọc release notes và yêu cầu tương thích của Spring AI phiên bản đích.
3. Thay đổi phiên bản Spring AI BOM tại một điểm quản lý tập trung.
4. Kiểm tra tên artifact hoặc thay đổi API nếu release mới có điều chỉnh.
5. Chạy dependency tree hoặc dependencyInsight để xác nhận toàn bộ module Spring AI được resolve đúng.
6. Chạy build và các kiểm thử tích hợp liên quan đến EmbeddingModel, VectorStore và PGvector.
7. Kiểm tra lại cấu hình runtime, đặc biệt là model provider, kết nối PostgreSQL, số chiều vector và metric tìm kiếm.
8. Đánh giá chất lượng truy xuất nếu thay đổi model hoặc cách tạo embedding.

Nếu chỉ nâng phiên bản thư viện tích hợp mà không thay model embedding, vector hiện có có thể vẫn dùng được, tùy thay đổi của release. Nếu thay embedding model hoặc cấu hình làm thay đổi không gian vector, cần có kế hoạch tạo lại embedding và cập nhật chỉ mục để tránh so sánh vector không tương thích.

Đối với hệ thống có nhiều dữ liệu, nên đánh giá thời gian và chi phí re-embedding trước khi triển khai nâng cấp. Có thể cần tạo chỉ mục mới, kiểm thử song song rồi chuyển luồng truy vấn sang chỉ mục mới sau khi xác nhận kết quả.

## 11. Checklist cấu hình

Trước khi hoàn tất cấu hình dependency cho một ứng dụng Spring AI, hãy kiểm tra:

- [ ] Đã xác định phiên bản Java và Spring Boot.
- [ ] Đã chọn release Spring AI tương thích.
- [ ] Đã import đúng artifact spring-ai-bom.
- [ ] BOM được khai báo trong dependencyManagement của Maven hoặc platform của Gradle.
- [ ] Các starter Spring AI không khai báo version riêng khi BOM đã quản lý.
- [ ] Đã thêm model starter phù hợp với nhà cung cấp embedding.
- [ ] Đã thêm vector store starter phù hợp, ví dụ PGvector.
- [ ] Đã có driver database và cấu hình kết nối cần thiết.
- [ ] Dependency tree không chứa các phiên bản Spring AI ngoài dự kiến.
- [ ] Ứng dụng build và khởi động được với cấu hình runtime thực tế.
- [ ] EmbeddingModel và VectorStore được tạo đúng như thiết kế.
- [ ] Khi nâng cấp model hoặc kích thước embedding, đã đánh giá khả năng tương thích của dữ liệu vector hiện có.

## 12. Ghi nhớ

- Spring AI BOM quản lý tập trung phiên bản các module Spring AI để giảm nguy cơ lệch phiên bản.
- BOM cung cấp dependency constraints; nó không tự thêm starter hoặc cấu hình bean runtime.
- Maven import BOM bằng dependencyManagement với type pom và scope import.
- Gradle có thể sử dụng platform để áp dụng Spring AI BOM; dependency management plugin là một lựa chọn khác trong các dự án đã dùng plugin này.
- Spring AI BOM bổ sung cho Spring Boot BOM. Cần chọn cặp phiên bản tương thích với nhau.
- Starter model cung cấp tích hợp EmbeddingModel; starter vector store cung cấp tích hợp lưu trữ và truy xuất vector như PGvector.
- Kiểm tra dependency tree hoặc dependencyInsight sau khi cấu hình để biết phiên bản thực sự được resolve.
- Khi thay embedding model hoặc cấu hình số chiều, cần đánh giá việc tạo lại embedding và lập chỉ mục dữ liệu.

