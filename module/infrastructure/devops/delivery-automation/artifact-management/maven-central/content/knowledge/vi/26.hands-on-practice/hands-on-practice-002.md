# Bài tập Maven: dùng thư viện và giải thích cây phụ thuộc

Trong bài thực hành này, bạn sẽ tạo một ứng dụng Maven nhỏ dùng Jackson để chuyển đổi dữ liệu đơn hàng giữa Java object và JSON. Sau khi chạy ứng dụng, bạn sẽ đọc dependency tree để phân biệt dependency trực tiếp, dependency bắc cầu, version được quản lý bởi BOM và version Maven thực sự chọn.

Bài tập mô phỏng cách một consumer sử dụng thư viện đã được công bố trên Maven Central. Bạn chỉ khai báo dependency mà ứng dụng trực tiếp sử dụng; Maven đọc POM của thư viện đó và tự resolve các dependency cần thiết. Kết quả cần đạt không chỉ là ứng dụng chạy được, mà còn là giải thích được vì sao từng artifact xuất hiện trong cây phụ thuộc.

## 1. Mục tiêu và sản phẩm cần hoàn thành

Sau bài tập, bạn có thể:

1. Đọc GAV của một thư viện trên Maven Central.
2. Khai báo dependency và BOM trong `pom.xml`.
3. Dùng một thư viện bên ngoài trong mã Java.
4. Chạy ứng dụng bằng Maven.
5. Dùng `dependency:tree` để phân biệt dependency trực tiếp và bắc cầu.
6. Giải thích scope, version mediation và vai trò của `dependencyManagement`.
7. Kiểm tra dependency bằng `dependency:analyze`.
8. Xác minh project có thể resolve dependency từ một local repository Maven mới.

**Sản phẩm cần có:** một project Maven chạy được, file `pom.xml`, lớp Java dùng Jackson, bản ghi dependency tree và câu trả lời cho phần phân tích cuối bài.

## 2. Chuẩn bị môi trường

Cần có:

- JDK 17 trở lên.
- Apache Maven 3.9.x trở lên hoặc Maven Wrapper.
- Kết nối tới Maven Central trong lần resolve dependency đầu tiên.
- Một editor hoặc IDE có hỗ trợ Java và Maven.

Kiểm tra môi trường:

~~~bash
java -version
mvn -version
~~~

Nếu dự án đã có Maven Wrapper, dùng `./mvnw` trên Linux/macOS hoặc `mvnw.cmd` trên Windows thay cho `mvn`. Wrapper giúp nhóm thống nhất phiên bản Maven giữa máy developer và CI.

Bài dùng các version cố định để kết quả có thể lặp lại:

| Thành phần | Tọa độ hoặc version |
|---|---|
| Java | 17 |
| Jackson BOM | `com.fasterxml.jackson:jackson-bom:pom:2.17.0` |
| Jackson Databind | `com.fasterxml.jackson.core:jackson-databind:2.17.0` |
| Maven Compiler Plugin | `3.13.0` |
| Exec Maven Plugin | `3.3.0` |
| Maven Dependency Plugin | `3.11.0` |

Các version trên là bộ version dùng cho phòng thực hành, không phải khuyến nghị nâng cấp cho mọi dự án. Khi áp dụng vào sản phẩm thật, hãy kiểm tra phiên bản còn được hỗ trợ, security advisory, compatibility và chính sách dependency của tổ chức.

## 3. Đọc GAV và hiểu thư viện sẽ sử dụng

Thư viện chính trong bài là Jackson Databind.

| Trường | Giá trị |
|---|---|
| `groupId` | `com.fasterxml.jackson.core` |
| `artifactId` | `jackson-databind` |
| `version` | `2.17.0` |
| `packaging/type` | `jar` |
| GAV | `com.fasterxml.jackson.core:jackson-databind:2.17.0` |

Jackson Databind cung cấp `ObjectMapper` để chuyển đổi giữa Java object và JSON. POM của thư viện còn khai báo các dependency khác, trong đó có Jackson Core và Jackson Annotations. Khi Maven resolve dependency, các dependency này sẽ xuất hiện trong cây phụ thuộc dù bạn không khai báo từng thư viện trong project consumer.

Có thể mở POM public của artifact để xem metadata và dependency mà publisher đã công bố:

~~~text
https://repo.maven.apache.org/maven2/com/fasterxml/jackson/core/jackson-databind/2.17.0/jackson-databind-2.17.0.pom
~~~

Maven Central là repository mặc định của Maven. Với project cơ bản này, bạn không cần thêm một khối `<repositories>` trỏ tới Central trong POM.

### 3.1. Phân biệt thư viện chính và BOM

Bài sử dụng hai loại artifact:

- `jackson-databind` là dependency mà mã ứng dụng trực tiếp sử dụng.
- `jackson-bom` là POM quản lý version của các module Jackson.

BOM được import trong `dependencyManagement`. Nó giúp các module Jackson dùng một bộ version tương thích. BOM không tự đưa tất cả module Jackson vào classpath; project vẫn phải khai báo dependency thực sự cần dùng trong `<dependencies>`.

## 4. Tạo cấu trúc project

Tạo thư mục `maven-central-consumer-lab` với cấu trúc:

~~~text
maven-central-consumer-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

Project có GAV riêng để Maven nhận diện project consumer:

- `groupId`: `org.example.training`
- `artifactId`: `maven-central-consumer-lab`
- `version`: `1.0.0`

Đây là tọa độ của ứng dụng thực hành, khác với tọa độ Jackson mà ứng dụng sử dụng.

## 5. Khai báo dependency và BOM trong pom.xml

Tạo file `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>maven-central-consumer-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Maven Central Consumer Lab</name>
    <description>Practice resolving and using a library from Maven Central.</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <jackson.version>2.17.0</jackson.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>${jackson.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
                <configuration>
                    <mainClass>org.example.App</mainClass>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Chú ý ba vị trí:

- `jackson.version` giữ version của BOM tại một nơi.
- `dependencyManagement` import BOM để quản lý version.
- `dependencies` khai báo `jackson-databind` vì source code trực tiếp dùng `ObjectMapper`.

Bạn không cần thêm riêng `jackson-core` và `jackson-annotations` ở bước đầu. Chúng được resolve từ POM của Jackson Databind.

### 5.1. Vì sao dependency Jackson không có thẻ version?

Khi Maven xử lý dependency `jackson-databind`, nó tìm thông tin quản lý tương ứng trong `dependencyManagement`. BOM đã cung cấp version `2.17.0`, nên dependency có thể bỏ thẻ `<version>`.

Nếu bỏ import BOM nhưng vẫn bỏ version ở dependency, Maven sẽ báo thiếu version. BOM chỉ quản lý version; nó không tự khai báo Jackson Databind là dependency của project.

## 6. Viết mã Java sử dụng thư viện

Tạo file `src/main/java/org/example/App.java`:

~~~java
package org.example;

import com.fasterxml.jackson.databind.ObjectMapper;

public class App {

    public record Order(String id, String status, long amount) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Order order = new Order("ORD-2026-001", "CREATED", 125000L);

        String json = mapper.writeValueAsString(order);
        System.out.println("JSON: " + json);

        Order restored = mapper.readValue(json, Order.class);
        System.out.printf(
            "Restored: id=%s, status=%s, amount=%d%n",
            restored.id(),
            restored.status(),
            restored.amount()
        );
    }
}
~~~

Đoạn code này dùng `ObjectMapper` từ `jackson-databind` để:

1. Chuyển một Java record thành JSON.
2. Đọc JSON trở lại thành Java record.
3. In kết quả để xác nhận dữ liệu sau khi deserialize.

Vì `ObjectMapper` xuất hiện trực tiếp trong source code, `jackson-databind` là dependency trực tiếp của project. Không nên dựa vào việc một dependency khác tình cờ kéo Jackson vào cây phụ thuộc.

## 7. Build và chạy ứng dụng

Mở terminal tại thư mục `maven-central-consumer-lab` và chạy:

~~~bash
mvn clean compile exec:java
~~~

Lần đầu, Maven sẽ tải các plugin và artifact chưa có trong local repository. Những lần sau, Maven có thể sử dụng cache trong `~/.m2/repository`.

Kết quả chính dự kiến:

~~~text
JSON: {"id":"ORD-2026-001","status":"CREATED","amount":125000}
Restored: id=ORD-2026-001, status=CREATED, amount=125000
~~~

Thứ tự hoặc cách Maven trình bày log có thể khác theo hệ điều hành và phiên bản Maven. Hai dòng kết quả ứng dụng cần thể hiện JSON được tạo và object được khôi phục.

Nếu build thất bại:

- Kiểm tra JDK bằng `mvn -version`.
- Kiểm tra file POM có đúng tên và nằm ở thư mục hiện tại.
- Kiểm tra kết nối Maven Central hoặc mirror trong Maven settings.
- Kiểm tra log xem lỗi nằm ở compile, resolve dependency hay resolve plugin.
- Không thêm dependency ngẫu nhiên để che một lỗi resolve chưa được chẩn đoán.

## 8. In cây phụ thuộc bằng dependency:tree

Chạy lệnh:

~~~bash
mvn dependency:tree
~~~

Với cấu hình trong bài, phần cây Jackson dự kiến có dạng:

~~~text
org.example.training:maven-central-consumer-lab:jar:1.0.0
\- com.fasterxml.jackson.core:jackson-databind:jar:2.17.0:compile
   +- com.fasterxml.jackson.core:jackson-annotations:jar:2.17.0:compile
   \- com.fasterxml.jackson.core:jackson-core:jar:2.17.0:compile
~~~

Cách đọc:

- Dòng đầu là project consumer đang được build.
- `jackson-databind` là dependency trực tiếp do POM của consumer khai báo.
- `jackson-annotations` và `jackson-core` là dependency bắc cầu được kéo vào từ POM của Jackson Databind.
- `compile` là scope hiệu lực trong cây phụ thuộc.

Dấu `+-` và `\-` thể hiện các nhánh con. Mức thụt lề cho biết quan hệ cha-con. Nếu cây có thêm dependency của plugin hoặc log khác, hãy phân biệt chúng với dependency của project: `dependency:tree` hiển thị dependency graph của project, không phải toàn bộ dependency nội bộ của Maven plugin.

### 8.1. Chỉ lọc các artifact Jackson

Chạy:

~~~bash
mvn dependency:tree "-Dincludes=com.fasterxml.jackson.core:*"
~~~

Bộ lọc này giúp tập trung vào các artifact thuộc group `com.fasterxml.jackson.core`. Khi project có hàng chục dependency, lọc theo groupId hoặc GAV giúp đọc cây dễ hơn.

### 8.2. Hiển thị các node bị loại do version conflict

Chạy:

~~~bash
mvn dependency:tree -Dverbose
~~~

Mặc định, tree chủ yếu thể hiện các dependency được chọn. Với `-Dverbose`, Maven hiển thị thêm các node bị loại trong quá trình mediation, giúp giải thích tại sao một version không được sử dụng.

Khi đọc output, tìm các thông tin như:

- Version được yêu cầu bởi từng nhánh.
- Version thực tế được chọn.
- Node bị bỏ vì version khác đã được chọn.
- Scope của dependency sau khi Maven tính toán.

### 8.3. Lưu tree để đưa vào báo cáo

Chạy:

~~~bash
mvn dependency:tree -DoutputFile=target/dependency-tree.txt
~~~

Hoặc xuất JSON bằng Maven Dependency Plugin 3.7.0 trở lên:

~~~bash
mvn dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
~~~

JSON hữu ích khi cần đưa dependency graph vào công cụ phân tích hoặc lưu lại làm bằng chứng cho release review. Trong bài này plugin đã được pin ở version `3.11.0`, hỗ trợ định dạng JSON.

## 9. Giải thích vai trò của BOM trong dependency tree

BOM `jackson-bom` được import trong `dependencyManagement`, nhưng không xuất hiện như một thư viện runtime bên dưới project. Nó là một POM quản lý version.

Cần phân biệt:

| Khai báo | Tác dụng |
|---|---|
| `<dependencyManagement>` | Quản lý version/scope cho dependency khi được khai báo |
| `<dependencies>` | Thêm dependency thực sự vào project |
| BOM import | Đưa các quy tắc quản lý version từ POM BOM vào project |
| Dependency bắc cầu | Dependency được khai báo trong POM của dependency khác và được Maven resolve tiếp |

Ví dụ, BOM quản lý version của `jackson-core`, nhưng nếu không có dependency nào yêu cầu `jackson-core`, BOM không tự tải artifact đó vào classpath.

Đây là lý do cây phụ thuộc cho thấy `jackson-databind`, `jackson-annotations` và `jackson-core`, nhưng không có một node `jackson-bom` như dependency runtime.

### 9.1. Kiểm tra effective POM

Chạy:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Mở file `target/effective-pom.xml`, tìm `jackson-databind` và `jackson-bom`. Bạn có thể xem version được quản lý sau khi Maven hợp nhất POM và dependency management.

Effective POM giúp giải thích cấu hình Maven cuối cùng. Dependency tree cho biết graph được resolve thực tế. Hai kết quả bổ sung cho nhau, không thay thế nhau.

## 10. Thực hành version mediation có kiểm soát

Bây giờ tạo một xung đột version để quan sát Maven chọn dependency như thế nào.

Trong `<dependencies>`, thêm tạm dependency trực tiếp sau `jackson-databind`:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-core</artifactId>
    <version>2.16.1</version>
</dependency>
~~~

Sau đó chạy:

~~~bash
mvn dependency:tree -Dverbose "-Dincludes=com.fasterxml.jackson.core:jackson-core"
~~~

Quan sát version trực tiếp được khai báo và version `jackson-core` mà `jackson-databind` yêu cầu. Dependency trực tiếp nằm gần project consumer hơn dependency bắc cầu; version được khai báo trực tiếp có thể thắng version ở nhánh sâu hơn.

Điều này có thể làm các module Jackson không còn cùng version, vì vậy đây là thí nghiệm để hiểu mediation, không phải cấu hình khuyến nghị.

**Khôi phục POM:** xóa dependency `jackson-core:2.16.1` vừa thêm, giữ BOM quản lý các module Jackson cùng version. Chạy lại `mvn dependency:tree -Dverbose` để xác nhận cây trở về trạng thái ban đầu.

Câu hỏi cần trả lời: tại sao thêm một dependency trực tiếp có thể thay đổi version Maven chọn dù BOM đã được import?

## 11. Phân tích dependency được khai báo và được sử dụng

Chạy:

~~~bash
mvn dependency:analyze
~~~

Goal này phân tích bytecode để tìm:

- Dependency được khai báo và được sử dụng.
- Dependency được sử dụng nhưng chưa khai báo trực tiếp.
- Dependency được khai báo nhưng không được sử dụng trực tiếp.

Trong bài, `jackson-databind` phải được nhận diện là dependency được khai báo và được sử dụng vì source code gọi `ObjectMapper`.

Kết quả phân tích không phải kết luận tuyệt đối. Bytecode analyzer có thể không nhận diện chính xác dependency được nạp qua reflection, service loader, annotation processing, generated code hoặc tên class được tạo động. Review cảnh báo trước khi xóa dependency.

Nếu code của project trực tiếp sử dụng class từ một dependency bắc cầu, hãy khai báo dependency đó trực tiếp. Điều này giúp POM thể hiện đúng nhu cầu của project và tránh build bị hỏng khi dependency phía dưới thay đổi POM trong bản phát hành sau.

## 12. Kiểm tra dependency bằng local repository mới

Một build có thể thành công nhờ artifact đã có sẵn trong `~/.m2/repository`. Để kiểm tra Maven có thể tải dependency từ repository công khai, dùng một local repository tạm.

Chạy từ thư mục project:

~~~bash
mvn -Dmaven.repo.local=target/clean-m2-repository clean compile exec:java
~~~

Maven sẽ resolve plugin và dependency vào `target/clean-m2-repository`. Lần chạy này có thể lâu hơn vì cache trống.

Nếu lệnh thành công, bạn đã kiểm tra được project không phụ thuộc vào artifact Jackson được cài thủ công trong local repository mặc định.

Không chạy `mvn install:install-file` để cài riêng JAR vào repository mới trước phép thử này. Làm vậy sẽ che giấu lỗi POM hoặc dependency bắc cầu.

### 12.1. Phân biệt lỗi resolve dependency và lỗi resolve plugin

- Nếu lỗi xuất hiện khi tải `jackson-databind`, `jackson-core` hoặc `jackson-annotations`, hãy kiểm tra GAV, repository, mirror và network.
- Nếu lỗi xuất hiện khi tải `maven-compiler-plugin` hoặc `exec-maven-plugin`, đó là lỗi resolve build plugin.
- Nếu lỗi ở `maven-dependency-plugin`, lệnh phân tích dependency chưa chạy được vì plugin chưa được resolve.
- Nếu compile thành công nhưng ứng dụng lỗi `ClassNotFoundException`, kiểm tra runtime classpath và scope.

Build plugin và project dependency đều được Maven tải từ repository, nhưng chúng thuộc hai nhóm khác nhau trong cấu hình và chẩn đoán.

## 13. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `dependencies.dependency.version is missing` | Dependency không có version và không được BOM/parent quản lý | Kiểm tra dependencyManagement và GAV |
| `package ... does not exist` | Dependency compile bị thiếu hoặc scope không phù hợp | Kiểm tra POM và compile tree |
| `ClassNotFoundException` | Dependency runtime không có trên classpath | Xem runtime tree và cách chạy ứng dụng |
| `NoSuchMethodError` | Version được chọn không tương thích với bytecode đang chạy | Chạy `dependency:tree -Dverbose` |
| Maven không tải được artifact | Network, mirror hoặc tọa độ sai | Kiểm tra URL POM public và Maven settings |
| Tree không có node BOM | BOM chỉ quản lý version, không phải dependency runtime | Xem `dependencyManagement` và `effective-pom` |
| Tree có nhiều version | Các nhánh yêu cầu version khác nhau | Dùng `-Dverbose`, xem nearest definition |
| `dependency:analyze` báo undeclared dependency | Source dùng class từ dependency bắc cầu nhưng POM không khai báo trực tiếp | Xác nhận import và thêm dependency trực tiếp nếu cần |
| Máy developer build được nhưng local repo sạch thất bại | Build phụ thuộc vào cache hoặc artifact cài thủ công | Chạy với `-Dmaven.repo.local` mới |
| `BUILD SUCCESS` nhưng ứng dụng không chạy | Thiếu runtime dependency hoặc classpath khi chạy không đúng | Kiểm tra runtime tree và lệnh thực thi |

## 14. Bài nộp và tiêu chí đánh giá

Nộp các kết quả sau:

1. `pom.xml` đã cấu hình BOM và dependency Jackson.
2. `src/main/java/org/example/App.java`.
3. Output của `mvn clean compile exec:java`.
4. File `target/dependency-tree.txt`.
5. Giải thích dependency trực tiếp và hai dependency bắc cầu của Jackson Databind.
6. Output của `mvn dependency:tree -Dverbose` khi làm thí nghiệm version conflict.
7. Kết quả chạy với local repository mới.
8. Câu trả lời cho các câu hỏi phân tích.

Bảng đánh giá:

| Tiêu chí | Điểm |
|---|---:|
| Khai báo đúng GAV, BOM và dependency | 20 |
| Ứng dụng serialize/deserialize chạy thành công | 20 |
| Đọc đúng dependency trực tiếp và bắc cầu | 20 |
| Giải thích được BOM, scope và version mediation | 20 |
| Chạy dependency analysis và kiểm chứng local repository mới | 20 |
| **Tổng** | **100** |

## 15. Câu hỏi tự kiểm tra

1. GAV của Jackson Databind trong bài là gì?
2. Vì sao project khai báo `jackson-databind` nhưng không cần khai báo riêng `jackson-core` ở bước đầu?
3. `jackson-bom` xuất hiện ở phần nào của POM và có vai trò gì?
4. Vì sao import BOM không tự thêm mọi artifact Jackson vào classpath?
5. Trong dependency tree, dấu thụt lề biểu thị điều gì?
6. `compile` khác `runtime` ở điểm nào?
7. `-Dverbose` giúp tìm thông tin gì về version conflict?
8. Khi nào cần khai báo trực tiếp một dependency vốn đã xuất hiện bắc cầu?
9. Vì sao `dependency:analyze` có thể đưa ra cảnh báo cần review thủ công?
10. Phép thử với `-Dmaven.repo.local` mới giúp phát hiện loại vấn đề nào?

**Yêu cầu giải thích:** không chỉ chép output của Maven. Với mỗi dependency trong tree, hãy nói rõ nó được khai báo trực tiếp hay được kéo vào bắc cầu, version đến từ đâu và scope ảnh hưởng thế nào tới classpath.

## Tài liệu tham khảo chính thức

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency bắc cầu, scope, BOM, dependency management và mediation.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — hiển thị cây phụ thuộc, lọc và xuất JSON.
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html) — dependency:analyze, dependency:tree và các goal liên quan.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — pin version của build plugin để tăng tính tái lập.
- [Jackson BOM](https://github.com/FasterXML/jackson-bom) — BOM quản lý version cho các module Jackson.
- [Jackson Databind 2.17.0 POM](https://repo.maven.apache.org/maven2/com/fasterxml/jackson/core/jackson-databind/2.17.0/jackson-databind-2.17.0.pom) — POM public và dependency được công bố của artifact thực hành.
