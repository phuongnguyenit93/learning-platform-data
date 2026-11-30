# Phân biệt Apache Maven, Maven Central và Central Publisher Portal

## 1. Vì sao ba tên gọi này dễ bị nhầm lẫn?

Khi phát triển một thư viện Java hoặc Kotlin, ta thường nghe những câu như “build bằng Maven”, “thư viện có trên Maven Central” và “đẩy bản phát hành qua Central Portal”. Ba câu này nói về **ba thành phần ở các vị trí khác nhau trong chuỗi phân phối thư viện JVM**:

- **Apache Maven** là công cụ chạy trên máy phát triển hoặc máy CI để quản lý dự án, giải quyết dependency và thực hiện các bước build.
- **Maven Central** (Central Repository) là kho lưu trữ công khai để người dùng tải các phiên bản thư viện đã phát hành cùng metadata của chúng.
- **Central Publisher Portal** là hệ thống dành cho **người phát hành**: đăng ký và xác minh quyền sở hữu namespace, tiếp nhận gói phát hành, kiểm tra yêu cầu và đưa phiên bản hợp lệ lên Maven Central.

Điểm mấu chốt: **công cụ tạo artifact, kho chứa artifact và cổng tiếp nhận phát hành là ba vai trò riêng**. Một dự án sử dụng Gradle vẫn có thể tải dependency từ Maven Central và xuất bản thư viện lên đó thông qua quy trình của Central Publisher Portal.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chỉ ra ai sử dụng từng thành phần, dùng để làm gì và dữ liệu nào đi qua thành phần đó.
2. Giải thích tọa độ GAV giúp build tool tìm đúng thư viện trong Maven Central.
3. Mô tả hành trình từ một bản build cục bộ đến phiên bản công khai được tải qua Maven hoặc Gradle.
4. Phân biệt thao tác **build**, **install**, **upload**, **validate** và **publish** để chẩn đoán lỗi phát hành đúng chỗ.

## 2. Đối chiếu nhanh ba thành phần

| Tiêu chí | Apache Maven | Maven Central | Central Publisher Portal |
| --- | --- | --- | --- |
| Bản chất | Công cụ build và quản lý dự án | Kho artifact/metadata công khai | Cổng và dịch vụ quản lý quy trình phát hành |
| Đối tượng chính | Lập trình viên, máy CI | Người tiêu thụ thư viện; build tool | Chủ sở hữu thư viện, người vận hành CI/CD phát hành |
| Đầu vào thường gặp | Mã nguồn, tệp POM, dependency, plugin | Artifact đã được xuất bản và yêu cầu tải dependency | Thông tin namespace, thông tin xác thực, bộ artifact và chữ ký |
| Kết quả | JAR, báo cáo test, metadata, hoặc một yêu cầu triển khai nếu được cấu hình | Phân phối JAR/POM và các tệp liên quan theo phiên bản | Deployment được kiểm tra, được duyệt và xuất bản sang Central |
| Nơi sử dụng | Lệnh Maven CLI, ví dụ: mvn package | Địa chỉ repository như https://repo.maven.apache.org/maven2/ | Website https://central.sonatype.com/ cùng API/plugin xuất bản |
| Có bắt buộc dùng Maven để tham gia không? | Không: có thể build bằng Gradle | Không: Maven, Gradle và các công cụ khác đều dùng được | Không: có thể kết nối bằng Maven plugin, API, upload bundle hoặc giải pháp tương thích |

Tên gọi **Maven Central** phản ánh hệ sinh thái và định dạng repository, không có nghĩa phải cài Apache Maven để dùng kho này. Tương tự, **Central Publisher Portal** không phải nơi build source code thay cho Maven/Gradle.

## 3. Apache Maven: tạo bản build và giải quyết dependency

Apache Maven tổ chức dự án theo **Project Object Model (POM)**, thường là tệp **pom.xml** ở thư mục gốc. POM khai báo tọa độ dự án, dependency, plugin, cấu hình build và metadata. Maven sử dụng **lifecycle** cùng các plugin để chạy các tác vụ tương ứng.

Ví dụ, một thư viện giả định có tọa độ:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>
</project>
~~~

Ở đây, **com.example:telemetry-core:1.2.0** là tọa độ **GAV** (*groupId:artifactId:version*). Các tên và domain chỉ mang tính minh họa; dùng để phát hành thật phải có namespace được cấp quyền.

Một số lệnh giúp phân biệt từng trạng thái:

~~~bash
mvn clean package
mvn verify
mvn install
mvn deploy
~~~

- **package**: biên dịch, chạy các bước lifecycle liên quan và đóng gói đầu ra, chẳng hạn tạo tệp JAR trong thư mục target.
- **verify**: chạy thêm các bước kiểm tra trong lifecycle, nếu dự án có cấu hình plugin tương ứng.
- **install**: đưa artifact vừa build vào **local Maven repository** của máy, thường nằm ở thư mục ~/.m2/repository, để những dự án cục bộ khác có thể sử dụng.
- **deploy**: giai đoạn Maven dành cho việc đưa artifact tới hệ thống nhận phát hành được cấu hình; **lệnh này tự nó không bảo đảm đã xuất hiện trên Maven Central**. Với quy trình Central Portal, cần tích hợp đúng plugin/cơ chế xuất bản và chờ các bước kiểm tra, công bố.

Khi một dự án dùng dependency bên ngoài, Maven thường lấy artifact từ local cache trước; nếu chưa có, công cụ sẽ truy vấn repository từ xa phù hợp, thường bao gồm Maven Central. Vì vậy Maven có thể vừa **tiêu thụ** thư viện, vừa tham gia **chuẩn bị và gửi** thư viện để phát hành.

## 4. Maven Central: kho phân phối cho người tiêu thụ

Maven Central là một **repository** chứa thư viện mã nguồn mở cho hệ sinh thái JVM, đi kèm POM và các tệp liên quan. Nó lưu các **release** công khai; bản phát hành có cùng tọa độ GAV được giữ bất biến, không thể tùy ý ghi đè bằng nội dung mới.

### GAV xác định đường dẫn và danh tính artifact

Ví dụ minh họa, với tọa độ **com.example:telemetry-core:1.2.0**, một Maven repository thông thường tổ chức tệp như sau:

~~~text
com/example/telemetry-core/1.2.0/
├── telemetry-core-1.2.0.pom
├── telemetry-core-1.2.0.jar
├── telemetry-core-1.2.0-sources.jar
├── telemetry-core-1.2.0-javadoc.jar
└── ... các tệp chữ ký và checksum tương ứng
~~~

Phần **groupId** thay dấu chấm bằng dấu gạch chéo trong đường dẫn. **artifactId** xác định thành phần của dự án và **version** xác định bản phát hành. Thư mục trên là ví dụ về cấu trúc, **không có nghĩa artifact giả định này đã được xuất bản**.

Ở phía người dùng, Maven tải dependency bằng cách thêm vào POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
~~~

Nếu dùng Gradle (Kotlin DSL), cú pháp tương đương về mặt ý nghĩa:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:telemetry-core:1.2.0")
}
~~~

Hai cấu hình trên mô tả **phía tiêu thụ** thư viện. Chúng không cung cấp quyền upload và không tự tạo một release trên Maven Central.

### Những gì người dùng thực sự tải

Người dùng không chỉ cần JAR. Maven/Gradle còn đọc **POM và metadata dependency** để xác định các thư viện phụ thuộc gián tiếp (*transitive dependencies*). Những tệp như sources JAR hoặc Javadoc JAR hỗ trợ đọc mã và tài liệu trong IDE. Các chữ ký và checksum được dùng để kiểm chứng nguồn gốc hoặc tính toàn vẹn của tệp ở những bước tương ứng.

Việc tìm thấy một phiên bản trên trang tìm kiếm chưa đủ để khẳng định toàn bộ quá trình tiêu thụ đã đúng: cần thử resolve **đúng GAV** từ repository công khai và kiểm tra artifact cùng metadata.

## 5. Central Publisher Portal: xác minh người phát hành và đưa release lên Central

**Central Publisher Portal** là luồng xuất bản do Sonatype cung cấp. Người phát hành sử dụng Central Portal để quản lý **namespace**, chứng thực quyền xuất bản, gửi bundle artifact, xem kết quả kiểm tra và điều khiển việc phát hành. Central Portal còn có các chức năng tra cứu/quản lý khác; ở đây ta tập trung vào phần dành cho **publisher**.

### Bước 1: Có namespace được xác minh

Ví dụ muốn phát hành dưới **com.example**, người phát hành phải chứng minh quyền kiểm soát domain **example.com**, thông thường bằng bản ghi DNS TXT do Portal yêu cầu. Với namespace dựa trên tài khoản lưu trữ mã, chẳng hạn **io.github.<ten-tai-khoan>**, quy trình xác minh tùy vào nhà cung cấp và hình thức đăng nhập.

**Namespace quyết định phạm vi groupId bạn được phép xuất bản**, chứ không phải cứ điền một groupId bất kỳ vào POM là có quyền dùng nó. Bước này giúp tránh việc một nhóm phát hành thư viện dưới định danh của tổ chức khác.

### Bước 2: Chuẩn bị đầy đủ bộ artifact

Một release thư viện JAR thông thường cần:

- **POM** chứa GAV, tên, mô tả, URL dự án, giấy phép, nhà phát triển, thông tin hệ thống quản lý mã nguồn (SCM) và dependency phù hợp.
- **JAR chính**, **sources JAR** và **Javadoc JAR** theo yêu cầu dành cho các thành phần đóng gói dạng JAR.
- **Chữ ký GPG/PGP** cho các tệp phải ký, có đuôi **.asc**, và các checksum hợp lệ. Plugin xuất bản có thể tạo checksum, nhưng cần cấu hình riêng những phần như sources, Javadoc và ký artifact.

Một POM chỉ có ba trường GAV có thể đủ để minh họa cách Maven định danh dự án, nhưng **chưa đủ metadata để phát hành lên Central**.

### Bước 3: Gửi deployment bằng công cụ phù hợp

Publisher có thể dùng **central-publishing-maven-plugin** trong Maven, upload một bundle qua giao diện, gọi **Portal Publisher API**, hoặc sử dụng tích hợp Gradle phù hợp. Nếu dùng CI/CD, token của Portal cần được lưu trong cơ chế quản lý secret của CI, không chèn trực tiếp vào repository chứa mã nguồn.

Ví dụ cấu hình plugin Maven sau chỉ minh họa vai trò kết nối tới Portal; còn phải chuẩn bị POM, nguồn, tài liệu, chữ ký và credentials theo tài liệu hướng dẫn:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Với cấu hình trên, **central** là ID thông tin xác thực tương ứng trong cấu hình Maven, **không phải địa chỉ kho download**. Phiên bản plugin là ví dụ từ tài liệu tham khảo; khi cấu hình dự án thực tế phải kiểm tra phiên bản đang được hỗ trợ.

### Bước 4: Validate rồi Publish

Sau khi nhận bundle, Portal tạo một **deployment** và kiểm tra các yêu cầu như namespace, cấu trúc, metadata, chữ ký và các tệp bắt buộc. Một deployment có thể **đã upload thành công** nhưng vẫn **validation failed**; trường hợp này cần sửa ở build và tạo deployment mới.

Nếu validation đạt, người phát hành có thể duyệt **Publish** thủ công hoặc cấu hình xuất bản tự động khi phù hợp. Chỉ sau khi release được công bố và đồng bộ sang repository công khai thì người tiêu thụ mới tải được nó qua Maven Central. **Upload thành công ≠ publish thành công ≠ đã kiểm chứng tải thành công**.

### Ghi chú về các hướng dẫn OSSRH cũ

**OSSRH (OSS Repository Hosting) đã ngừng hoạt động từ ngày 30/06/2025.** Các hướng dẫn yêu cầu upload trực tiếp lên OSSRH/Nexus staging cũ có thể không áp dụng cho một dự án mới. Sonatype cung cấp cơ chế tương thích **OSSRH Staging API** cho một số quy trình chuyển đổi, nhưng đó là lớp tương thích với Portal, không phải hệ thống OSSRH cũ vẫn đang vận hành. Khi thiết kế pipeline mới, nên bắt đầu từ tài liệu Central Publisher Portal hiện hành.

## 6. Sơ đồ hai chiều: người phát hành và người sử dụng

~~~mermaid
flowchart TD
    A["Mã nguồn + POM / cấu hình Gradle"] --> B["Maven hoặc Gradle: build và test"]
    B --> C["JAR + POM + sources + Javadoc + chữ ký"]
    C --> D["Plugin / API / bundle upload"]
    N["Publisher: namespace đã xác minh + token"] --> D
    D --> E["Central Publisher Portal"]
    E --> F{"Validation đạt?"}
    F -->|Không| G["Đọc lỗi, sửa build và gửi lại"]
    G --> B
    F -->|Có| H["Publish thủ công hoặc tự động"]
    H --> I["Maven Central: release công khai"]
    I --> J["Maven / Gradle của người dùng"]
    J --> K["Resolve GAV, tải JAR/POM, dùng dependency"]
~~~

Sơ đồ cho thấy **đường phát hành** đi từ mã nguồn qua công cụ build đến Portal và kho công khai, còn **đường tiêu thụ** bắt đầu khi Maven/Gradle của ứng dụng truy vấn Maven Central. Tài khoản publisher và user token là dữ liệu dành cho bên phát hành; ứng dụng chỉ tải release công khai thường không cần những quyền này.

## 7. Một tình huống thực tế: phát hành telemetry-core 1.2.0

Giả sử nhóm phát triển thư viện **telemetry-core** muốn những ứng dụng Java bên ngoài có thể khai báo dependency **com.example:telemetry-core:1.2.0**. Hãy theo dõi nơi từng thao tác diễn ra:

| Việc cần làm | Thành phần chịu trách nhiệm | Dấu hiệu hoàn thành |
| --- | --- | --- |
| Biên dịch và chạy test | Apache Maven hoặc Gradle | Build qua, sinh JAR từ mã nguồn đã kiểm tra |
| Đóng gói metadata, sources/Javadoc, ký tệp | Build tool và các plugin cấu hình trong dự án | Có bộ tệp hợp lệ để upload |
| Chứng minh quyền dùng com.example | Central Publisher Portal | Namespace hiển thị đã xác minh và tài khoản có quyền phát hành |
| Gửi bộ release | Plugin/API/bundle upload kết nối Portal | Portal nhận deployment |
| Kiểm tra POM, chữ ký, cấu trúc | Central Publisher Portal | Deployment đạt validation |
| Công bố 1.2.0 | Central Publisher Portal | Deployment được publish và đồng bộ sang Maven Central |
| Tích hợp vào ứng dụng khác | Maven/Gradle của người dùng + Maven Central | Resolve được đúng GAV và tải artifact công khai |

Nếu tác giả chạy **mvn install** thành công nhưng đồng nghiệp không tải được 1.2.0, đó là hành vi bình thường: artifact mới chỉ có trong local Maven repository trên máy tác giả. Nếu Portal báo deployment đã nhận nhưng chưa publish, người dùng cũng chưa thể coi phiên bản là release có sẵn trên Central.

Một pipeline CI/CD cho thư viện thường có chuỗi:

~~~text
Kiểm tra mã nguồn
  -> test và build
  -> tạo POM / sources / Javadoc
  -> ký và chuẩn bị checksums
  -> upload tới Central Publisher Portal
  -> kiểm tra validation
  -> publish
  -> kiểm chứng tải được từ Maven Central bằng một dự án tiêu thụ độc lập
~~~

Trong những quy trình yêu cầu duyệt phát hành, có thể giữ bước **Publish** làm hành động thủ công sau validation. Trong quy trình tự động, chỉ bật **autoPublish** sau khi quyền truy cập, metadata và bước kiểm tra trước phát hành đã ổn định.

## 8. Phân biệt lỗi thường gặp

| Hiện tượng | Nên kiểm tra ở đâu? | Nguyên nhân điển hình |
| --- | --- | --- |
| Lệnh build lỗi hoặc không tạo JAR | Apache Maven/Gradle, POM, plugin, source/test | Code không compile, test fail, cấu hình đóng gói chưa đúng |
| Dependency chưa resolve được | Khai báo GAV, cấu hình repository, mạng, local cache | Sai version, artifact chưa được publish hoặc dùng repository không phù hợp |
| Portal từ chối namespace | Central Publisher Portal | Chưa xác minh hoặc tài khoản không có quyền đối với groupId |
| Upload nhận lỗi xác thực | Cấu hình token và plugin/API publisher | Token sai, hết hiệu lực hoặc dùng nhầm credential cũ |
| Upload xong nhưng validation fail | Báo cáo lỗi của deployment trên Portal | Thiếu trường POM, sources/Javadoc, chữ ký hoặc cấu trúc bundle |
| Validation đạt nhưng chưa tải được | Trạng thái Publish/sync và endpoint tiêu thụ | Chưa thực hiện Publish hoặc release chưa sẵn sàng ở repository công khai |
| Muốn sửa lại JAR của cùng một GAV đã công bố | Quy trình quản lý phiên bản | Release Central bất biến; phải phát hành **version mới** |

Một nguyên tắc hữu ích khi chẩn đoán: **build thành công chỉ chứng minh rằng đã tạo được đầu ra cục bộ**. Khi báo “đã phát hành”, cần chỉ ra được một tọa độ GAV thực tế, trạng thái publish và khả năng người khác resolve phiên bản đó từ kho công khai.

## 9. Câu hỏi tự kiểm tra

**1. Một dự án Gradle có thể phụ thuộc vào thư viện trên Maven Central không?** Có. Maven Central là repository độc lập với công cụ build; Gradle hỗ trợ cấu hình mavenCentral().

**2. Khai báo dependency trong pom.xml có tạo thư viện mới trên Central không?** Không. Nó yêu cầu Maven tìm và tải một thư viện đã có; quá trình phát hành là luồng riêng dành cho publisher.

**3. Chạy mvn install có đưa artifact lên Maven Central không?** Không. Install ghi vào local repository của máy đang chạy lệnh.

**4. Vì sao cần xác minh namespace trước khi publish?** Vì quyền xuất bản theo groupId phải thuộc về đúng cá nhân hoặc tổ chức, tránh chiếm dụng định danh.

**5. Nếu Portal báo upload thành công, có thể thông báo bản phát hành đã công khai ngay không?** Chưa. Phải qua validation, publish và kiểm tra phiên bản đã được phân phối qua Maven Central.

**6. Tại sao cần sources JAR, Javadoc JAR và POM đầy đủ?** Chúng giúp người dùng hiểu thư viện, IDE hỗ trợ tốt hơn và công cụ tiêu thụ có metadata để quản lý dependency; đây cũng là các yêu cầu của quy trình xuất bản lên Central.

## 10. Tài liệu chính thức để tra cứu

- Apache Maven – Introduction: https://maven.apache.org/what-is-maven.html
- Sonatype – About the Central Repository: https://central.sonatype.org/pages/about/
- Sonatype – Register a Namespace: https://central.sonatype.org/register/namespace/
- Sonatype – Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype – Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype – Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype – Publishing by Using a Gradle Plugin: https://central.sonatype.org/publish/publish-portal-gradle/
- Sonatype – OSSRH Sunset: https://central.sonatype.org/publish/publish-maven/

**Kết quả cần nắm:** Apache Maven giúp **build** và quản lý dependency; Maven Central giúp **phân phối/tiêu thụ** artifact công khai; Central Publisher Portal giúp người sở hữu namespace **kiểm tra và công bố** release. Ba thành phần phối hợp nhưng mỗi thành phần có nhiệm vụ, quyền truy cập và cách kiểm chứng riêng.
