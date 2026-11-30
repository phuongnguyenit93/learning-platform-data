# Vai trò của packaging, phần mở rộng và classifier

Trong hệ sinh thái Maven, một thư viện JVM được nhận diện trước hết bằng bộ tọa độ **GAV**: `groupId`, `artifactId`, `version`. Tuy nhiên, một phiên bản thư viện có thể được xuất bản dưới nhiều tệp: JAR thực thi/chứa mã, JAR mã nguồn, JAR Javadoc, POM, hoặc tệp dành cho một nền tảng cụ thể. Để đọc đúng các tệp trong kho Maven và tránh lỗi khi tích hợp Maven, Gradle và CI/CD, cần phân biệt **`packaging`**, **phần mở rộng tệp (extension)** và **`classifier`**.

Bài học này thuộc chương **Định danh artifact** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, tập trung vào phân phối thư viện JVM lên Maven Central với tọa độ rõ ràng, POM phù hợp, các tệp đi kèm, chữ ký và khả năng kiểm chứng sau phát hành.

## 1. Từ tọa độ GAV đến một tệp artifact cụ thể

Giả sử một thư viện minh họa sử dụng:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `groupId` | `org.acme.libs` | Nhóm/namespace sở hữu thư viện |
| `artifactId` | `vector-core` | Tên module/thư viện trong nhóm |
| `version` | `1.2.0` | Phiên bản được xuất bản |

GAV là `org.acme.libs:vector-core:1.2.0`. Với kho tương thích bố cục Maven 2, các tệp của phiên bản này được đặt theo mẫu:

~~~text
<repository-root>/
  org/acme/libs/vector-core/1.2.0/
    vector-core-1.2.0.pom
    vector-core-1.2.0.jar
    vector-core-1.2.0-sources.jar
    vector-core-1.2.0-javadoc.jar
~~~

Ở đây, `groupId` được chuyển từ dấu chấm thành các thư mục; `artifactId` và `version` tạo phần còn lại của đường dẫn. Đây là ví dụ minh họa: khi xuất bản thực tế lên Maven Central, namespace phải thuộc quyền quản lý đã được xác minh của nhà phát hành.

**GAV xác định module và phiên bản; classifier cùng extension giúp xác định đúng tệp thuộc phiên bản đó.** Những tệp `-sources.jar` và `-javadoc.jar` vẫn thuộc cùng GAV, không phải hai phiên bản hoặc hai `artifactId` khác.

## 2. `packaging`: loại dự án và quy trình đóng gói

`packaging` là thuộc tính của **dự án Maven**, khai báo qua thẻ `<packaging>` trong `pom.xml`. Maven dùng nó để lựa chọn các bước mặc định của lifecycle và kiểu artifact chính được tạo ra. Nếu không khai báo, Maven mặc định dùng `jar`.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>
</project>
~~~

Một số dạng packaging phổ biến:

| `packaging` | Artifact chính thường thấy | Tình huống sử dụng |
| --- | --- | --- |
| `jar` | `.jar` | Thư viện Java/Kotlin thông thường; giá trị mặc định của Maven |
| `pom` | Tệp `.pom` | POM cha, dự án tổng hợp nhiều module, hoặc BOM quản lý phiên bản |
| `war` | `.war` | Ứng dụng web đóng gói theo WAR |
| `maven-plugin` | `.jar` | Plugin chạy trong Maven; chứa metadata/descriptor của plugin |
| `ear` | `.ear` | Gói triển khai ứng dụng Jakarta/Java EE |

Ví dụ `maven-plugin` cho thấy **không thể suy phần mở rộng tệp chỉ bằng cách nối dấu chấm với giá trị packaging**: một dự án `maven-plugin` thường xuất bản artifact chính dạng JAR. Các loại packaging do plugin bổ sung (chẳng hạn `bundle`) cũng có thể tạo tệp `.jar`.

Với `packaging=pom`, không nên chờ một JAR chứa class của module. Một BOM Maven thường có packaging `pom` và cung cấp phiên bản phụ thuộc qua `<dependencyManagement>`; để nhập BOM, dự án sử dụng khai báo phụ thuộc có `<type>pom</type>` và `<scope>import</scope>`.

**Lưu ý:** Mỗi module phát hành JAR thông thường vẫn cần tệp POM mô tả metadata cho người tiêu thụ. Tệp `.pom` đi kèm JAR không có nghĩa là dự án dùng `packaging=pom`.

## 3. Extension: định dạng tệp thực tế trong repository

**Extension** là phần mở rộng ở cuối tên tệp, chẳng hạn `.jar`, `.pom`, `.war`, `.aar` hoặc `.zip`. Công cụ phân giải phụ thuộc dựa vào thông tin tệp cần lấy để tìm đúng URL trong repository.

Ví dụ:

- `vector-core-1.2.0.jar`: artifact chính có extension `jar`.
- `vector-core-1.2.0-sources.jar`: artifact phụ có extension `jar`.
- `vector-core-1.2.0.pom`: metadata POM có extension `pom`.
- `vector-core-1.2.0-docs.zip`: artifact phụ giả định có extension `zip`.

Trong Maven, phần tử `<type>` của một **dependency** không đồng nghĩa với thẻ `<packaging>` của **project**. `type` mô tả kiểu artifact mà dependency muốn lấy; Maven ánh xạ nó sang extension và, với một số kiểu, classifier mặc định. Ví dụ, `<type>test-jar</type>` ánh xạ tới extension `jar` và classifier `tests`.

Khi `<type>` bị lược bỏ, một dependency Maven thông thường lấy kiểu `jar`. Vì vậy, để tiêu thụ một tệp ZIP phụ, cần chỉ rõ kiểu và classifier phù hợp nếu artifact đó có tồn tại:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <classifier>docs</classifier>
  <type>zip</type>
</dependency>
~~~

Khai báo này tìm `vector-core-1.2.0-docs.zip`; nó **không** tự tạo tệp ZIP và sẽ thất bại nếu nhà phát hành chưa xuất bản tệp tương ứng.

## 4. Classifier: phân biệt các biến thể cùng GAV

**Classifier** là chuỗi bổ sung vào tên tệp của một artifact để phân biệt nó với artifact chính ở cùng `groupId`, `artifactId`, `version`. Quy ước tên tệp thông dụng:

~~~text
Artifact chính:  artifactId-version.extension
Artifact phụ:    artifactId-version-classifier.extension
~~~

Classifier nằm **trước extension**, ngăn bằng dấu gạch nối. Nếu không có classifier, công cụ thường chọn artifact chính khi khai báo dependency JAR mặc định.

| Tên tệp | Classifier | Extension | Vai trò |
| --- | --- | --- | --- |
| `vector-core-1.2.0.jar` | Không có | `jar` | Binary chính cho người dùng thư viện |
| `vector-core-1.2.0-sources.jar` | `sources` | `jar` | Mã nguồn để đọc/gỡ lỗi trong IDE |
| `vector-core-1.2.0-javadoc.jar` | `javadoc` | `jar` | Tài liệu API |
| `vector-core-1.2.0-tests.jar` | `tests` | `jar` | Class/test helper đã được đóng gói, nếu dự án có xuất bản |
| `vector-core-1.2.0-linux-x86_64.jar` | `linux-x86_64` | `jar` | Biến thể theo nền tảng, nếu có |

Classifier là **quy ước định danh artifact phụ**, không tự động chứng minh tính tương thích của biến thể. Ví dụ `linux-x86_64` chỉ là một nhãn; tác giả vẫn phải bảo đảm nội dung thật sự phù hợp hệ điều hành và kiến trúc đó.

Một cặp `classifier + extension` cần xác định duy nhất tệp tại một GAV trong một bản phát hành. Hai tệp cùng GAV, cùng classifier và cùng extension sẽ đụng tên trong layout Maven, dù nội dung khác nhau.

### 4.1. Tiêu thụ artifact chính

Dependency Maven thông thường:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Maven tìm POM để đọc metadata và giải quyết dependency bắc cầu, sau đó lấy binary chính `vector-core-1.2.0.jar` (giả sử module công bố binary JAR tương ứng).

### 4.2. Tiêu thụ artifact có classifier

Để chọn artifact `-tests.jar` nếu nhà phát hành thực sự cung cấp nó:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
~~~

Với kiểu artifact Maven tiêu chuẩn `test-jar`, Maven dùng classifier `tests` và extension `jar`. Có thể diễn đạt yêu cầu lấy đúng tệp bằng `<classifier>tests</classifier>` với `<type>jar</type>`, nhưng cần hiểu rằng `type=test-jar` đã mang ánh xạ này. Sự tồn tại của `-tests.jar` không khiến Maven tự động thêm nó vào classpath của mọi dependency thông thường.

Các JAR `sources` và `javadoc` chủ yếu dành cho công cụ phát triển/IDE. Người dùng thư viện không cần khai báo chúng như dependency runtime để biên dịch và chạy ứng dụng.

## 5. Ví dụ tạo artifact bằng Maven

Với dự án Maven đóng gói `jar`, lệnh `mvn package` tạo JAR chính (giả sử mã nguồn và cấu hình hợp lệ). Để đóng gói thêm mã nguồn và Javadoc, có thể gắn plugin vào lifecycle:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <goals><goal>jar-no-fork</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.11.2</version>
      <executions>
        <execution>
          <id>attach-javadocs</id>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Đoạn trên được đặt trong `<project>` của `pom.xml`. Khi các plugin chạy thành công, ba JAR có vai trò khác nhau được tạo/đính kèm vào project: JAR chính, `-sources.jar`, `-javadoc.jar`. Các phiên bản plugin là ví dụ cấu hình cụ thể, nên kiểm tra tương thích với JDK và cấu hình build của dự án.

Muốn xuất bản test JAR, Maven có goal `maven-jar-plugin:test-jar`; việc cấu hình goal đó là một quyết định riêng vì nó phơi bày thêm mã test hoặc helper cho người dùng. Đừng coi `tests` là một artifact bắt buộc của Maven Central.

**Phân biệt các bước:** `package` tạo tệp; `install` đưa artifact vào kho local của máy; còn `deploy` gửi các artifact đã đính kèm tới repository được cấu hình. Một pipeline phát hành lên Maven Central còn phải xử lý quyền namespace, metadata POM, chữ ký và quy trình nộp/phê duyệt bản phát hành.

## 6. Ví dụ tạo artifact bằng Gradle

Trong Gradle, khi dùng `java-library` cùng `maven-publish`, **publication** quyết định artifact và metadata xuất bản. Dự án không cần một thuộc tính Maven `<packaging>` trong build script để tạo JAR thông thường. Ví dụ `build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "org.acme.libs"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"
        }
    }
}
~~~

Publication `mavenJava` lấy thành phần Java và có thể xuất bản JAR chính, sources JAR, Javadoc JAR, cùng POM đã sinh. Thông thường `withSourcesJar()` và `withJavadocJar()` tạo các artifact được gắn classifier `sources` và `javadoc` tương ứng.

Plugin `signing` mới chỉ được áp dụng trong ví dụ; để ký bản phát hành thật, cần cấu hình khóa và chọn publication cần ký, ví dụ qua `signing { sign(publishing.publications["mavenJava"]) }` cùng phương thức cấp khóa được bảo vệ phù hợp CI. Ví dụ này nhằm minh họa mối quan hệ artifact, extension và classifier, chưa phải cấu hình phát hành Maven Central hoàn chỉnh.

Nếu gắn thêm artifact ZIP riêng vào publication, người dùng cần biết chính xác classifier và extension để truy xuất. Việc publish thêm tệp mà không có tài liệu tiêu thụ rõ ràng dễ gây nhầm lẫn và lỗi resolution.

## 7. Tác động khi xuất bản và xác minh trên Maven Central

Maven Central lưu nhiều artifact của cùng một GAV; điều cần kiểm tra là sự nhất quán của **POM và từng tệp thực tế**. Chẳng hạn, sau khi phát hành thành công phiên bản minh họa, một người có thể kiểm tra:

1. **Tọa độ và đường dẫn:** `org.acme.libs:vector-core:1.2.0` ánh xạ đúng tới `org/acme/libs/vector-core/1.2.0/`. Namespace đã được chủ sở hữu xác minh.
2. **Artifact chính:** `vector-core-1.2.0.jar` mở được, chứa class dự kiến, và dependency Maven/Gradle thông thường resolve thành công.
3. **Các artifact phụ:** `-sources.jar` chứa mã nguồn phù hợp với cùng phiên bản; `-javadoc.jar` chứa tài liệu API; tên classifier chính xác.
4. **POM:** `vector-core-1.2.0.pom` mô tả đúng GAV, dependencies, thông tin dự án, license, nhà phát triển và SCM theo yêu cầu áp dụng của Maven Central.
5. **Chữ ký và tính toàn vẹn:** các tệp được yêu cầu ký có chữ ký `.asc` hợp lệ; có thể đối chiếu checksum nếu được cung cấp. Đuôi `.asc` biểu thị tệp chữ ký cho artifact, **không phải classifier**.
6. **Phân giải từ kho công khai:** thử tải đúng GAV với Maven/Gradle từ Maven Central; kiểm tra thêm các biến thể classifier cần thiết trước khi thông báo release.

Ví dụ với các tệp trên, những tên sau có ý nghĩa khác nhau:

~~~text
vector-core-1.2.0.jar             <- binary chính
vector-core-1.2.0.jar.asc         <- chữ ký của binary chính
vector-core-1.2.0-sources.jar     <- artifact classifier=sources
vector-core-1.2.0-sources.jar.asc <- chữ ký của sources JAR
vector-core-1.2.0.pom             <- metadata của module
~~~

Đừng xem `.asc` là một loại packaging hoặc `sources.jar.asc` là extension Maven được khai báo cho dependency. Chữ ký gắn với tệp cần xác minh; dependency resolver vẫn lấy `.jar`, `.pom`, v.v. tùy tọa độ yêu cầu.

Một lỗi CI/CD hay gặp là chỉ upload `vector-core-1.2.0.jar` rồi cho rằng việc phát hành đã hoàn tất. Maven Central cần bộ metadata và các tệp phát hành phù hợp với loại dự án; với thư viện Java thông thường, sources/Javadoc và chữ ký thường là phần quan trọng của bộ artifact xuất bản. Yêu cầu cụ thể phải được đối chiếu với quy định Maven Central tại thời điểm phát hành.

## 8. Các nhầm lẫn thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Khai báo `<packaging>jar</packaging>` nhưng không tìm thấy `-sources.jar` | Packaging không tự tạo sources JAR | Kiểm tra source plugin hoặc `withSourcesJar()`, và danh sách tệp đã xuất bản |
| Phụ thuộc có `<classifier>sources</classifier>` nhưng chạy ứng dụng lỗi | Sources JAR chứa mã nguồn, không phải binary thông thường | Trỏ dependency runtime về artifact chính, để IDE tải sources riêng |
| Dự án dùng `<packaging>pom</packaging>` mà không có JAR | POM packaging chủ yếu xuất bản metadata | Kiểm tra đây là BOM/parent/aggregator hay module chứa code |
| Dùng `<type>test-jar</type>` nhưng nhận lỗi artifact không tồn tại | Test JAR chưa được xuất bản | Kiểm tra `-tests.jar` có thật và goal tạo test JAR đã chạy |
| Cần ZIP nhưng khai báo dependency mặc định | Resolver mặc định tìm JAR | Khai báo `<type>zip</type>` cùng classifier nếu ZIP được publish |
| Đổi classifier hoặc extension sau release | Đường dẫn vật lý của artifact thay đổi | Xem đây là thay đổi giao diện phân phối; điều chỉnh công cụ tiêu thụ và quy trình version |

### Quy tắc ghi nhớ

- **`packaging`**: loại dự án Maven và quy trình tạo artifact chính.
- **Extension**: định dạng/đuôi thực tế của tệp được lưu và tải.
- **Classifier**: nhãn phân biệt các artifact phụ cùng GAV, đứng trước extension trong tên tệp.
- **`type` trong dependency**: yêu cầu kiểu artifact được lấy; Maven có thể ánh xạ `type` sang extension và classifier.

## 9. Tự kiểm tra

**Câu 1.** Trong `vector-core-1.2.0-javadoc.jar`, GAV, classifier và extension là gì?

**Đáp án:** `org.acme.libs:vector-core:1.2.0` (theo GAV của ví dụ), classifier `javadoc`, extension `jar`.

**Câu 2.** Dự án `maven-plugin` tạo `.jar`. Đây có phải lỗi cấu hình packaging?

**Đáp án:** Không. `maven-plugin` quyết định loại dự án và các bước build; artifact chính của Maven plugin thường có extension `.jar`.

**Câu 3.** Nếu repository chỉ có `vector-core-1.2.0.jar` và `vector-core-1.2.0.pom`, một dependency có `<type>test-jar</type>` có hoạt động không?

**Đáp án:** Không, trừ khi nhà phát hành bổ sung đúng tệp `vector-core-1.2.0-tests.jar` vào phiên bản đó. `type=test-jar` chỉ yêu cầu tệp tương ứng, không tạo nó.

**Câu 4.** Vì sao `vector-core-1.2.0.jar.asc` không được xem là artifact có classifier `asc`?

**Đáp án:** Vì `.asc` là phần mở rộng của tệp chữ ký cho `vector-core-1.2.0.jar`; quy tắc đặt tên classifier của artifact phụ dùng mẫu `artifactId-version-classifier.extension`. Chữ ký là bằng chứng kiểm chứng tệp phát hành, không phải biến thể thư viện để khai báo dependency.

