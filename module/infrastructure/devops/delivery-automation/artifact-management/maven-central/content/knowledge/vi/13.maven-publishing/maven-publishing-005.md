# Hiểu plugin tạo checksum và những yêu cầu vẫn phải tự chuẩn bị

## 1. Plugin xuất bản Maven giải quyết phần nào?

Khi phát hành thư viện JVM lên Maven Central, nhóm cần tạo ra một bộ tệp có thể được nhận diện, kiểm tra và tải về. Ví dụ một bản phát hành:

~~~text
com.example.libs:slugify-core:1.2.0

slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Mỗi tệp nội dung còn cần chữ ký GPG/PGP tương ứng và checksum theo yêu cầu của Central. Người phát hành cũng phải chuẩn bị POM có metadata đúng, xác minh namespace, cấp quyền cho tài khoản publish và cấu hình credential an toàn.

**Central Publishing Maven Plugin** của Sonatype tự động hóa phần đóng gói và gửi deployment lên Central Publisher Portal. Một trong những phần plugin tự làm là tạo checksum cho các tệp trong bundle. Tuy nhiên, plugin **không tự tạo toàn bộ điều kiện để bundle hợp lệ**: nó không tạo thay JAR mã nguồn/Javadoc, không tự ký artifact bằng GPG và không đảm bảo POM có đầy đủ metadata bắt buộc.

Cần phân biệt hai nhóm công việc:

- **Plugin tự động hóa:** gom các artifact Maven đã được build/attach, tạo checksum theo cấu hình, tạo bundle ZIP, xác thực upload và chờ trạng thái deployment được chọn.
- **Dự án phải chuẩn bị/cấu hình:** tọa độ GAV và namespace hợp lệ, nội dung JAR, sources/Javadoc JAR, POM metadata, chữ ký GPG, Portal user token, quyền publish và quy trình kiểm tra release.

~~~mermaid
flowchart TD
    SRC["Mã nguồn và POM"] --> BUILD["Maven compile / test / package"]
    BUILD --> JAR["JAR chính"]
    BUILD --> SRCJAR["Sources JAR"]
    BUILD --> DOCJAR["Javadoc JAR"]
    POM["Metadata POM đầy đủ"] --> STAGE["Bộ artifact sẵn sàng"]
    JAR --> STAGE
    SRCJAR --> STAGE
    DOCJAR --> STAGE
    KEY["GPG private key"] --> SIGN["Maven GPG Plugin ký các tệp"]
    STAGE --> SIGN
    SIGN --> CHECK["Central Publishing Plugin<br/>tạo checksums"]
    CHECK --> ZIP["Bundle ZIP"]
    TOKEN["Portal user token"] --> UPLOAD["Upload Central Portal"]
    ZIP --> UPLOAD
    UPLOAD --> VALIDATE["Validation / publish"]
~~~

Sơ đồ cho thấy checksum là một công đoạn của plugin publish sau khi dự án đã tạo ra các artifact và chữ ký cần thiết. Nếu đầu vào thiếu JAR hoặc POM không đủ thông tin, việc plugin tạo checksum thành công cũng không làm cho bản phát hành tự động đạt yêu cầu.

## 2. Checksum là gì và vì sao Maven Central yêu cầu?

**Checksum** là giá trị hash tính từ bytes của một tệp. Người tải có thể tính lại hash trên file nhận được rồi so sánh với giá trị được công bố để phát hiện nội dung bị thay đổi hoặc hỏng trong quá trình truyền/tải.

Ví dụ một thư mục artifact có thể chứa:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0.jar.md5
slugify-core-1.2.0.jar.sha1
slugify-core-1.2.0.jar.sha256
slugify-core-1.2.0.jar.sha512
~~~

Các file checksum chứa giá trị hex của thuật toán tương ứng. Chúng là file phụ trợ cạnh artifact; không phải một phiên bản khác của thư viện.

Theo yêu cầu hiện hành của Sonatype:

- **MD5 và SHA-1 là checksum bắt buộc** cho các tệp được deploy.
- **SHA-256 và SHA-512 được hỗ trợ nhưng không bắt buộc**.
- Chữ ký GPG/PGP là một cơ chế khác, được phân phối dưới file .asc.
- File chữ ký .asc không cần checksum; file checksum không cần chữ ký .asc.

Checksum giúp phát hiện sai khác nội dung. Chữ ký số liên kết nội dung với khóa ký. Nếu attacker thay cả artifact lẫn checksum trên cùng một kênh, chỉ checksum không chứng minh được nguồn gốc. Muốn xác minh publisher, người dùng cần kiểm tra chữ ký và fingerprint của public key qua kênh tin cậy.

MD5 và SHA-1 vẫn được Central yêu cầu vì tính tương thích với hệ sinh thái repository lâu đời, nhưng không nên xem chúng là bằng chứng chống giả mạo mạnh. Chế độ all bổ sung SHA-256 và SHA-512; chữ ký GPG/PGP cùng fingerprint được xác minh vẫn là lớp kiểm tra nguồn ký riêng.

Quy tắc với file phụ cần nhớ: file nội dung được deploy cần checksum theo yêu cầu; file chữ ký .asc không bắt buộc có checksum và file checksum không cần chữ ký .asc. Không tạo chữ ký lồng cho checksum hoặc .asc.asc.

## 3. Central Publishing Maven Plugin tạo checksum như thế nào?

### 3.1. Hành vi mặc định

Tài liệu Sonatype hiện ghi phiên bản plugin là **0.12.0**. Khi cấu hình plugin và chạy Maven deploy, plugin:

1. Thu thập artifact được Maven build hoặc attach vào project.
2. Stage các tệp theo tọa độ Maven Repository Layout.
3. Tạo checksum cho các tệp thuộc bundle theo cấu hình.
4. Đóng nội dung staging thành file ZIP, mặc định là central-bundle.zip.
5. Upload bundle lên Central Publisher Portal bằng user token.
6. Chờ trạng thái xử lý theo cấu hình.

Giá trị mặc định của tùy chọn **checksums** là **all**. Nghĩa là plugin yêu cầu tạo đủ bốn loại checksum: MD5, SHA-1, SHA-256 và SHA-512. Vì vậy, với cấu hình mặc định, nhóm không phải tự viết script hash cho từng artifact.

### 3.2. Ba chế độ checksum

| Giá trị checksums | Plugin tạo | Khi nào dùng |
| --- | --- | --- |
| all | MD5, SHA-1, SHA-256, SHA-512 | Mặc định; cung cấp cả checksum bắt buộc và các thuật toán mạnh hơn |
| required | MD5 và SHA-1 | Khi muốn tạo đúng hai loại checksum tối thiểu theo yêu cầu Central |
| none | Không tạo checksum | Chỉ khi công cụ khác đã tạo và đưa đầy đủ checksum hợp lệ vào bundle |

Ví dụ cấu hình tường minh:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
  </configuration>
</plugin>
~~~

Nên giữ all trong hầu hết trường hợp. Nếu đặt required, bundle vẫn đáp ứng hai checksum tối thiểu MD5/SHA-1 nhưng không có SHA-256/SHA-512 do plugin tạo. Nếu đặt none, phải chứng minh công cụ khác đã tạo checksum cho các file cần thiết; tài liệu Sonatype cảnh báo validation có thể thất bại khi bundle không có checksum.

**Không tự tạo checksum lần thứ hai cho cùng một file** khi plugin đã tạo chúng. Tránh đặt nhiều công cụ cùng ghi một file checksum hoặc tạo ra các giá trị không khớp với bytes cuối cùng của artifact.

### 3.3. Plugin tạo checksum từ nội dung nào?

Checksum phải được tính từ đúng bytes cuối cùng của file sẽ publish. Do đó, plugin tạo checksum sau khi các artifact đã được stage. Nếu nhóm sửa JAR hoặc POM sau khi checksum được tạo, giá trị checksum cũ không còn phản ánh nội dung mới.

Trình tự đúng:

1. Build JAR.
2. Tạo POM đã hoàn chỉnh.
3. Attach sources/Javadoc JAR.
4. Ký các tệp nội dung.
5. Để Central Publishing Plugin stage bundle và tạo checksum.
6. Kiểm tra bundle và upload.

Trong quy trình bình thường, plugin điều phối staging/checksum/bundle ở bước publish. Không cần tự viết thêm task hash chỉ để đáp ứng yêu cầu checksum của Central.

## 4. Plugin không tạo những gì?

Đây là phần quan trọng nhất khi chuẩn bị một release. Plugin đóng gói và gửi những tệp Maven cung cấp; nó không tự sản xuất mọi tệp và metadata còn thiếu.

| Yêu cầu | Central Publishing Maven Plugin tự tạo? | Phần dự án cần làm |
| --- | --- | --- |
| Checksum MD5/SHA-1 | Có, mặc định cùng các loại khác | Chọn chế độ checksum phù hợp; không tắt nếu không có công cụ thay thế |
| Checksum SHA-256/SHA-512 | Có ở chế độ all mặc định | Giữ mặc định nếu muốn phân phối thêm checksum mạnh hơn |
| JAR chính | Không | Maven package/build tạo từ mã nguồn |
| POM | Không tự viết metadata thay dự án | Cấu hình tọa độ và các trường POM bắt buộc |
| Sources JAR | Không | Cấu hình Maven Source Plugin |
| Javadoc JAR | Không | Cấu hình Maven Javadoc Plugin |
| Chữ ký GPG/PGP .asc | Không | Cấu hình Maven GPG Plugin hoặc công cụ ký tương đương |
| Namespace đã xác minh | Không | Đăng ký/xác minh namespace trên Central Portal |
| User token và quyền publish | Không | Tạo token, cấp quyền namespace, lưu trong Maven settings.xml/secret store |
| License và nội dung tài liệu dự án | Không | Cung cấp license thật, README, release notes và thông tin dự án |
| Kiểm tra API/runtime compatibility | Không | Chạy test và kiểm chứng consumer |

**Checksum không thay chữ ký.** Nếu bundle có checksum đầy đủ nhưng thiếu .asc, Central vẫn có thể từ chối vì yêu cầu chữ ký. Tương tự, nếu POM thiếu developer hoặc SCM, plugin vẫn có thể tạo checksum cho POM đó; checksum không làm metadata thiếu trở thành hợp lệ.

## 5. Chuẩn bị POM metadata trước khi chạy publish

### 5.1. Những trường Sonatype yêu cầu

POM được publish phải mô tả chính xác artifact. Các trường quan trọng:

| Trường POM | Vai trò |
| --- | --- |
| groupId | Namespace Maven cấp cao của project |
| artifactId | Tên thành phần |
| version | Phiên bản release; không kết thúc bằng -SNAPSHOT |
| packaging | Loại artifact; mặc định jar, cần khai báo nếu khác |
| name | Tên dễ đọc của project |
| description | Mô tả chức năng |
| url | Trang dự án hoặc tài liệu |
| licenses | License dùng để phân phối component |
| developers | Thông tin người phát triển/tổ chức |
| scm | Thông tin hệ quản lý mã nguồn, gồm connection và URL |

Sonatype yêu cầu tọa độ GAV đúng, tên/mô tả/URL, license, developer và SCM. POM còn nên khai báo chính xác dependencies để Maven/Gradle giải quyết dependency bắc cầu cho consumer.

### 5.2. POM minh họa

Các tên miền, email và tọa độ dưới đây chỉ là ví dụ. Dự án thật phải thay bằng thông tin đã xác minh:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Java library for creating URL-friendly slugs.</description>
  <url>https://example.com/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>

  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
      <email>maintainers@example.com</email>
      <organization>Example</organization>
      <organizationUrl>https://example.com</organizationUrl>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
    <tag>v1.2.0</tag>
  </scm>
</project>
~~~

Ví dụ này không thay thế cấu hình dependency thực tế. Nếu thư viện dùng dependency cần có ở compile/runtime của consumer, hãy khai báo đúng trong dependencies và chọn scope phù hợp. Đừng để dependency test hoặc repository chỉ truy cập được qua VPN lọt vào metadata công khai.

### 5.3. Plugin publish không tự kiểm tra đầy đủ POM

Tài liệu Sonatype nói rõ Central Publishing Maven Plugin không thực thi toàn bộ yêu cầu metadata POM. Vì vậy, một POM có thể được plugin stage và tạo checksum nhưng vẫn thiếu trường mà Portal yêu cầu.

Cần kiểm tra POM đã đóng gói trong thư mục staging hoặc bundle ZIP, không chỉ đọc pom.xml trong source tree. Parent POM, profile và property có thể làm nội dung POM được publish khác với đoạn cấu hình bạn đang xem.

## 6. Tạo Sources JAR và Javadoc JAR

Với project có packaging khác pom, Sonatype yêu cầu mỗi JAR chính có JAR chứa mã nguồn và JAR chứa Javadoc tương ứng.

Ví dụ:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Maven không tự đảm bảo hai JAR phụ này sẽ xuất hiện nếu dự án chưa cấu hình plugin tương ứng. Có thể dùng Maven Source Plugin và Maven Javadoc Plugin:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.4.0</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <goals>
            <goal>jar-no-fork</goal>
          </goals>
        </execution>
      </executions>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
      <executions>
        <execution>
          <id>attach-javadocs</id>
          <goals>
            <goal>jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Các version ở ví dụ được pin để build tái lập; kiểm tra release notes và yêu cầu Maven/JDK của plugin trước khi dùng trong dự án thực tế.

Sau khi build, kiểm tra:

~~~bash
mvn -B -ntp clean package
jar tf target/slugify-core-1.2.0-sources.jar
jar tf target/slugify-core-1.2.0-javadoc.jar
~~~

Sources JAR cần chứa source tương ứng với JAR chính; Javadoc JAR cần có tài liệu API hữu ích. Đừng chỉ tạo file rỗng để vượt validation. Nếu thực sự không thể cung cấp source hoặc tài liệu, Sonatype có nêu ngoại lệ placeholder JAR với README chỉ dẫn người dùng đến thông tin dự án, nhưng đó không phải cách chuẩn cho một thư viện thông thường.

## 7. Tạo chữ ký GPG/PGP cho các file

Central Publishing Maven Plugin không ký artifact. Tất cả file nội dung được deploy cần chữ ký .asc tương ứng theo yêu cầu Sonatype.

Với một thư viện JAR, bộ file có thể gồm:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar

slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Có thể dùng Maven GPG Plugin để ký project artifact, POM và các artifact đã attach:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <bestPractices>true</bestPractices>
    <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
  </configuration>
</plugin>
~~~

Plugin ký bằng GnuPG/key đã được cấu hình trong môi trường chạy. Private key và passphrase phải được quản lý riêng; không commit vào POM, settings.xml hoặc Git. bestPractices bật kiểm soát cách xử lý secret; passphrase trong batch/CI được cấp qua environment variable hoặc GPG agent.

Sau bước ký, kiểm tra từng file .asc tương ứng và xác minh bằng public key đã tin cậy. Nếu sửa POM/JAR sau khi ký, phải ký lại file đã thay đổi. Checksum được Central Publishing Plugin tạo sau đó; nó không thay thế chữ ký.

## 8. Namespace và Portal user token vẫn cần chuẩn bị

Plugin cần credential để upload nhưng không thể tự tạo danh tính publisher hoặc quyền phát hành.

Trước khi publish, cần có:

- Central Portal account có thể đăng nhập.
- Namespace tương ứng với groupId đã được xác minh.
- Publisher account/organization được cấp quyền vào namespace.
- User token được tạo từ Central Portal.
- Maven server ID trong settings.xml khớp publishingServerId trong plugin.

Ví dụ settings.xml:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Tên biến môi trường là ví dụ. CI cần cung cấp chúng từ secret manager hoặc protected variables. Không ghi user token trực tiếp trong POM, Git hoặc log.

Cấu hình publishingServerId phải khớp ID central ở trên:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
</configuration>
~~~

Nếu token hợp lệ nhưng account chưa được cấp quyền namespace, upload vẫn có thể bị từ chối. Nếu namespace chưa Verified, plugin không thể khắc phục điều đó bằng cách tạo checksum hay gửi lại bundle.

## 9. Cấu hình Central Publishing Maven Plugin hoàn chỉnh

Ví dụ dưới đây kết hợp checksum tự động với credential ID đã khai báo trong settings.xml:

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
        <deploymentName>com.example.libs:slugify-core:1.2.0</deploymentName>
        <checksums>all</checksums>
        <autoPublish>false</autoPublish>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Ở đây:

- extensions=true cài đặt tích hợp plugin vào Maven build.
- publishingServerId chọn server credential trong settings.xml.
- deploymentName giúp nhận diện deployment trong Portal.
- checksums=all yêu cầu plugin tạo MD5, SHA-1, SHA-256 và SHA-512.
- autoPublish=false giữ bước publish thủ công sau validation. Đây cũng là mặc định.

Khi đã cấu hình các plugin tạo sources/Javadoc, ký GPG và Central Publishing, có thể chạy:

~~~bash
mvn -B -ntp clean deploy
~~~

Maven chạy các phase trước deploy, bao gồm package và verify. Sources/Javadoc được attach, GPG plugin ký các artifact, rồi Central Publishing Plugin stage chúng, tạo checksum, đóng bundle và upload lên Portal.

**Build SUCCESS chưa chắc đã có nghĩa artifact đã public.** Với autoPublish=false, plugin mặc định chờ deployment được validate; người phát hành còn phải vào Central Portal và bấm Publish. Nếu muốn CI tự publish sau validation, bật autoPublish=true và có thể đặt waitUntil=published để lệnh chỉ hoàn tất khi Portal xác nhận published.

Ví dụ cấu hình CI tự publish:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <checksums>all</checksums>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
~~~

Chỉ bật tự động publish khi tag/release workflow đã có kiểm thử và phê duyệt phù hợp. waitUntil=published cần đi cùng autoPublish=true; nếu không, plugin không thể chờ một thao tác publish thủ công chưa được thực hiện.

## 10. Quan sát bundle và kiểm tra file trước upload

Central Publishing Maven Plugin mặc định tạo bundle ZIP trong thư mục target/central-publishing/, với tên central-bundle.zip. Thư mục staging mặc định là target/central-staging/.

Sau khi chạy Maven, có thể kiểm tra cấu trúc staging:

~~~text
target/
├── slugify-core-1.2.0.jar
├── slugify-core-1.2.0.pom
├── slugify-core-1.2.0-sources.jar
├── slugify-core-1.2.0-javadoc.jar
├── slugify-core-1.2.0.jar.asc
├── slugify-core-1.2.0.pom.asc
├── slugify-core-1.2.0-sources.jar.asc
├── slugify-core-1.2.0-javadoc.jar.asc
├── central-staging/
│   └── com/example/libs/slugify-core/1.2.0/
│       ├── slugify-core-1.2.0.jar
│       ├── slugify-core-1.2.0.pom
│       ├── ...
│       └── checksum files
└── central-publishing/
    └── central-bundle.zip
~~~

Tên và vị trí file thực tế phụ thuộc cấu hình Maven/plugin. Có thể liệt kê nội dung ZIP bằng công cụ archive có sẵn, ví dụ:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Hãy kiểm tra:

1. Mỗi GAV có đúng artifact và POM.
2. JAR chính, sources và Javadoc có đúng tên/classifier.
3. Mỗi file nội dung được deploy có chữ ký .asc.
4. Checksum MD5 và SHA-1 có mặt và hợp lệ.
5. Nếu dùng checksums=all, các checksum SHA-256/SHA-512 cũng có mặt.
6. Không có file build tạm, Maven metadata nội bộ, credential hoặc artifact không dự định publish.
7. POM trong bundle có đúng metadata sau khi Maven đã kế thừa parent/profile.

Nếu cần tạo bundle để xem trước hoặc upload thủ công, có thể dùng skipUpload=true. Plugin vẫn stage và tạo bundle nhưng dừng trước khi upload. Đừng nhầm với skipPublishing=true: tùy chọn này loại artifact của module khỏi bundle thay vì tạo bundle rồi bỏ qua upload.

## 11. Luồng xử lý deployment và ý nghĩa trạng thái

Central Publishing Plugin có thể upload bundle, chờ validation hoặc chờ publish. Những trạng thái quan trọng:

| Trạng thái/điểm chờ | Ý nghĩa |
| --- | --- |
| uploaded | Bundle đã được upload; validation có thể chưa hoàn tất |
| validated | Portal đã kiểm tra bundle và chấp nhận về mặt validation |
| publishing | Portal đang thực hiện publish |
| published | Artifact đã được công bố lên Maven Central |
| failed | Upload, validation hoặc publish thất bại; cần đọc lỗi cụ thể |

Theo mặc định, plugin autoPublish=false và waitUntil=validated. Do đó, một log kết thúc bằng BUILD SUCCESS sau validation có thể chỉ có nghĩa deployment đã được kiểm tra thành công và đang chờ thao tác publish thủ công.

Để đợi đến khi public, bật:

~~~xml
<autoPublish>true</autoPublish>
<waitUntil>published</waitUntil>
~~~

Không báo cho người dùng rằng release đã có thể tải chỉ dựa trên thông báo upload thành công. Sau khi publish, kiểm tra URL POM/JAR trên Maven Central và thử resolve GAV từ một consumer độc lập.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Portal báo thiếu checksum | Đặt checksums=none, hoặc bundle được tạo bởi công cụ khác thiếu file | Kiểm tra checksums và file .md5/.sha1 trong ZIP |
| Có checksum nhưng validation vẫn fail | Checksum không khớp bytes cuối cùng hoặc bị tạo trước khi artifact thay đổi | Tính lại trên đúng file, không sửa sau khi tạo bundle |
| Bundle thiếu sources/Javadoc | Chưa cấu hình source/javadoc plugin hoặc execution không chạy | Kiểm tra attached artifacts trong staging |
| Bundle thiếu .asc | Chưa cấu hình GPG plugin hoặc chỉ ký JAR chính | Kiểm tra POM, JAR và mọi attached artifacts |
| POM bị từ chối dù checksum có đủ | Thiếu name, description, URL, license, developer, SCM hoặc sai GAV | Mở POM trong bundle và đối chiếu yêu cầu Sonatype |
| Unauthorized khi upload | Sai token, server ID không khớp hoặc token không còn hiệu lực | Kiểm tra settings.xml, publishingServerId và secret CI |
| Namespace không được phép | Namespace chưa Verified hoặc publisher chưa được cấp quyền | Kiểm tra Central Portal account/organization |
| mvn deploy xanh nhưng chưa thấy artifact | Deployment mới ở validated và chưa được publish | Kiểm tra autoPublish, waitUntil và Deployments page |
| Publish thất bại vì version đã tồn tại | Release version trên Central là bất biến | Tạo version mới và build lại |
| CI ký được nhưng Portal từ chối chữ ký | Signature thiếu, sai file hoặc key không đáp ứng quy trình xác minh | Verify từng .asc và kiểm tra public key/fingerprint |
| Bundle chứa file dư | Module/plugin attach artifact ngoài ý muốn | Kiểm tra staging, excludeArtifacts và cấu hình module |
| Maven 4.x không publish được | Tài liệu plugin hiện ghi nhận vấn đề tương thích Maven 4.x | Dùng Maven version được hỗ trợ và kiểm tra release notes mới nhất |

## 13. Checklist trước khi chạy mvn deploy

### Những việc dự án phải chuẩn bị

- [ ] GAV đúng, version là release chứ không kết thúc bằng -SNAPSHOT.
- [ ] Namespace đã xác minh và account có quyền publish.
- [ ] POM có name, description, URL, license, developers và SCM.
- [ ] Dependencies và scope được khai báo đúng cho consumer.
- [ ] JAR chính được build từ commit/tag đã kiểm thử.
- [ ] Sources JAR và Javadoc JAR được tạo và attach.
- [ ] GPG plugin ký POM, JAR và mọi artifact đính kèm.
- [ ] User token được lưu trong Maven settings.xml hoặc secret store CI.
- [ ] Release pipeline không để lộ token, passphrase hay private key.

### Những việc Central Publishing Plugin tự động làm

- [ ] Stage các artifact Maven được chọn để publish.
- [ ] Tạo checksum theo cấu hình (all mặc định).
- [ ] Đóng gói bundle ZIP.
- [ ] Upload bundle bằng user token từ server ID.
- [ ] Chờ trạng thái validated hoặc published theo cấu hình.

### Những việc phải kiểm tra sau deploy

- [ ] Bundle không thiếu POM/JAR/sources/Javadoc/signature.
- [ ] Checksum bắt buộc có mặt và đúng nội dung.
- [ ] Portal validation thành công.
- [ ] Deployment đã được publish, không chỉ upload/validated.
- [ ] POM/JAR có thể tải từ Maven Central và consumer test resolve thành công.

## 14. Bài tập thực hành

1. Cấu hình Central Publishing Maven Plugin với checksums=all. Chạy mvn deploy trên một project thử nghiệm và xác định các file checksum mà plugin tạo.
2. Đổi checksums sang required. So sánh bundle và giải thích vì sao chỉ còn MD5/SHA-1.
3. Tạm đặt checksums=none trong môi trường thử nghiệm. Quan sát validation và giải thích tại sao không nên dùng chế độ này khi chưa có công cụ tạo checksum thay thế.
4. Xóa cấu hình Maven Source Plugin hoặc Javadoc Plugin trong một project test. Xem bundle còn những gì và vì sao checksum plugin không thể tự tạo sources/Javadoc.
5. Tạm bỏ GPG plugin trong một release candidate. Xác định những file .asc nào thiếu và phân biệt lỗi đó với việc checksum đã có đủ.
6. Tạo POM thiếu một trường metadata bắt buộc, rồi đối chiếu POM trong bundle với danh sách yêu cầu Sonatype. Giải thích vì sao plugin vẫn có thể tạo checksum nhưng Portal validation không chấp nhận.
7. Cấu hình autoPublish=false, quan sát trạng thái sau deploy; sau đó mô tả cách hoàn tất publish thủ công. Giải thích khác biệt khi dùng autoPublish=true và waitUntil=published.

## 15. Câu hỏi tự đánh giá

1. central-publishing-maven-plugin mặc định tạo những thuật toán checksum nào?
2. Khác biệt giữa checksums=all, required và none là gì?
3. Vì sao checksum không thay thế được chữ ký GPG/PGP?
4. Plugin có tự tạo sources JAR và Javadoc JAR không? Cần cấu hình những Maven plugin nào?
5. Những trường POM nào Sonatype yêu cầu mà Central Publishing Plugin không tự bổ sung?
6. Vì sao cần kiểm tra GAV/namespace và Portal user token trước khi chạy deploy?
7. Khi mvn deploy kết thúc bằng BUILD SUCCESS, làm sao biết artifact đã public hay mới chỉ được validate?
8. Nếu đã có checksum nhưng thiếu chữ ký .asc, bundle có đáp ứng yêu cầu publish không?

## Tài liệu tham khảo

- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình plugin, upload bundle, checksum, autoPublish, waitUntil.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): Javadoc/sources, checksum, GPG signature và POM metadata bắt buộc.
- Sonatype — [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo khóa và ký artifact.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token cho Maven/CI.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): xác minh quyền publish của groupId.
- Apache Maven — [Maven Source Plugin](https://maven.apache.org/plugins/maven-source-plugin/): tạo và attach sources JAR.
- Apache Maven — [Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/): tạo và attach Javadoc JAR.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): ký POM và attached artifacts.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): cấu trúc metadata và dependency của POM.

