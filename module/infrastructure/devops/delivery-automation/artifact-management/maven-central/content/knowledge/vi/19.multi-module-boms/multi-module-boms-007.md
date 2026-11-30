# Kiểm tra chữ ký, metadata và gói đi kèm cho từng loại publication

## 1. Vì sao phải kiểm tra theo từng loại publication?

Một dự án Maven nhiều module có thể phát hành nhiều loại component: thư viện JAR, BOM, parent POM hoặc một POM chỉ dùng để gom các module trong reactor. Các loại này không tạo ra cùng một bộ file. Nếu áp dụng một checklist duy nhất cho tất cả module, nhóm dễ bỏ sót chữ ký của POM-only publication hoặc cố tạo sources/Javadoc cho module không có mã nguồn.

**Mỗi module có GAV và POM riêng.** Khi module được publish, Central đánh giá các file được deploy của module đó. Vì vậy cần lập danh sách publication theo từng GAV, xác định loại packaging, rồi kiểm tra metadata, artifact chính, artifact đính kèm, checksum và chữ ký tương ứng.

Bài này dùng ví dụ một thư viện gồm nhiều module:

~~~text
platform-build/                 # POM aggregator để chạy reactor
platform-parent/                 # Parent POM dùng chung
platform-bom/                    # BOM cho consumer
platform-core/                   # Thư viện JAR
platform-json/                   # Module JAR phụ thuộc platform-core
~~~

Ví dụ tọa độ:

| Module | GAV | Packaging | Vai trò |
| --- | --- | --- | --- |
| platform-build | com.acme.platform:platform-build:4.2.0 | pom | Gom các module để build |
| platform-parent | com.acme.platform:platform-parent:4.2.0 | pom | Cung cấp cấu hình và metadata dùng chung |
| platform-bom | com.acme.platform:platform-bom:4.2.0 | pom | Quản lý version dependency cho consumer |
| platform-core | com.acme.platform:platform-core:4.2.0 | jar | Thư viện nền |
| platform-json | com.acme.platform:platform-json:4.2.0 | jar | Adapter JSON |

Đây là mô hình minh họa. Trong dự án thật, chỉ publish các tọa độ mà consumer cần dùng hoặc cần tham chiếu. POM aggregator phục vụ nội bộ có thể không cần phát hành; parent POM và BOM thường cần phát hành nếu POM consumer tham chiếu chúng.

~~~mermaid
flowchart TD
    A["platform-build<br/>Aggregator POM"] --> B["Maven Reactor"]
    B --> P["platform-parent<br/>Parent POM"]
    B --> C["platform-core<br/>JAR"]
    B --> D["platform-json<br/>JAR"]
    B --> E["platform-bom<br/>BOM POM"]
    P -. "kế thừa cấu hình" .-> C
    P -. "kế thừa cấu hình" .-> D
    E -. "quản lý version" .-> C
    E -. "quản lý version" .-> D
    C --> F["Consumer project"]
    D --> F
    E --> F
~~~

## 2. Phân biệt aggregator, parent POM và BOM

Ba vai trò này thường cùng xuất hiện trong một repository, nhưng chúng giải quyết những nhu cầu khác nhau.

| Vai trò | Cách liên kết | Tác dụng với consumer | Có cần publish? |
| --- | --- | --- | --- |
| Aggregator POM | Khai báo phần tử modules | Tự nó không làm consumer kế thừa cấu hình hay thêm dependency | Chỉ khi consumer cần tham chiếu chính POM đó; nếu chỉ dùng nội bộ để build thì có thể không publish |
| Parent POM | Child khai báo parent trỏ đến GAV của parent | Cung cấp cấu hình, properties, dependencyManagement, pluginManagement và metadata được kế thừa | Cần publish nếu POM của module đã publish dựa vào parent đó |
| BOM POM | Consumer import trong dependencyManagement bằng type=pom và scope=import | Quản lý version và một số thuộc tính dependency; không tự thêm thư viện vào classpath | Cần publish nếu consumer cần import BOM |

### 2.1. Aggregator POM

Aggregator là POM có packaging=pom và danh sách modules:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-build</artifactId>
  <version>4.2.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>../platform-parent</module>
    <module>../platform-core</module>
    <module>../platform-json</module>
    <module>../platform-bom</module>
  </modules>
</project>
~~~

Aggregator cho phép chạy Maven trên nhiều project như một reactor. Chỉ khai báo module không làm child tự động kế thừa mọi cấu hình từ aggregator. Kế thừa chỉ xảy ra khi POM con khai báo phần tử parent tương ứng.

Nếu platform-build chỉ là entry point để CI chạy build, và không có POM consumer nào dùng nó làm parent hay import nó như BOM, có thể giữ nó trong repository nội bộ. Không đưa nó vào deployment bundle chỉ vì nó đứng ở thư mục gốc.

Nếu quyết định publish aggregator, nó trở thành một POM publication bình thường: cần POM hợp lệ, checksum và chữ ký cho POM; không cần JAR sources/Javadoc vì packaging là pom.

### 2.2. Parent POM

Parent POM được child tham chiếu bằng tọa độ:

~~~xml
<parent>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-parent</artifactId>
  <version>4.2.0</version>
</parent>
~~~

Parent có thể chứa:

- Properties dùng chung, ví dụ Java release hoặc version plugin.
- dependencyManagement để thống nhất dependency versions.
- pluginManagement và cấu hình build dùng chung.
- Thông tin license, developer, SCM và URL được kế thừa.

Nếu child POM đã publish phụ thuộc vào parent POM, consumer cần resolve được parent theo GAV. Vì vậy, parent phải được publish lên repository hoặc có sẵn ở repository mà consumer được cấu hình. Chỉ giữ parent trong source repository không đủ cho consumer bên ngoài.

### 2.3. BOM POM

BOM là POM tập trung danh sách dependency được quản lý version. Ví dụ:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-bom</artifactId>
  <version>4.2.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-core</artifactId>
        <version>4.2.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-json</artifactId>
        <version>4.2.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
~~~

Consumer import BOM:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>4.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-core</artifactId>
  </dependency>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-json</artifactId>
  </dependency>
</dependencies>
~~~

dependencyManagement không tự thêm platform-core hoặc platform-json vào classpath. Consumer vẫn phải khai báo dependency cần dùng trong dependencies. BOM chỉ cung cấp version đã quản lý cho những dependency đó.

BOM và parent POM có thể cùng chứa dependencyManagement, nhưng cách consumer sử dụng khác nhau: parent được kế thừa qua parent, còn BOM được import trong dependencyManagement. Một BOM không tự thay thế parent POM và cũng không cung cấp toàn bộ cấu hình build như parent.

## 3. Ma trận file cần có theo từng loại publication

Sonatype yêu cầu mọi file nội dung được deploy có checksum hợp lệ và chữ ký GPG/PGP riêng. Với project có packaging khác pom, yêu cầu Central còn bao gồm JAR chứa sources và Javadoc tương ứng. Vì vậy, ma trận file thay đổi theo packaging.

| Loại publication | File nội dung chính | Sources/Javadoc | Checksum | Chữ ký |
| --- | --- | --- | --- | --- |
| Thư viện jar | POM + JAR chính | Có cả sources JAR và Javadoc JAR | Mỗi file nội dung có .md5, .sha1; có thể thêm .sha256, .sha512 | Mỗi file nội dung có .asc |
| BOM pom | POM BOM | Không yêu cầu JAR sources/Javadoc | POM có .md5, .sha1; có thể thêm SHA-256/SHA-512 | POM có .asc |
| Parent POM pom | POM parent | Không yêu cầu JAR sources/Javadoc | POM có .md5, .sha1; có thể thêm SHA-256/SHA-512 | POM có .asc |
| Aggregator POM pom được publish | POM aggregator | Không yêu cầu JAR sources/Javadoc | POM có .md5, .sha1; có thể thêm SHA-256/SHA-512 | POM có .asc |
| Artifact classifier bổ sung | Mỗi file classifier được deploy | Theo loại component và yêu cầu Central | Mỗi file có checksum | Mỗi file có .asc |

### 3.1. Thư viện JAR

Với platform-core:4.2.0, bộ file cơ bản:

~~~text
platform-core-4.2.0.pom
platform-core-4.2.0.pom.asc
platform-core-4.2.0.pom.md5
platform-core-4.2.0.pom.sha1

platform-core-4.2.0.jar
platform-core-4.2.0.jar.asc
platform-core-4.2.0.jar.md5
platform-core-4.2.0.jar.sha1

platform-core-4.2.0-sources.jar
platform-core-4.2.0-sources.jar.asc
platform-core-4.2.0-sources.jar.md5
platform-core-4.2.0-sources.jar.sha1

platform-core-4.2.0-javadoc.jar
platform-core-4.2.0-javadoc.jar.asc
platform-core-4.2.0-javadoc.jar.md5
platform-core-4.2.0-javadoc.jar.sha1
~~~

Mỗi JAR chính cần cặp sources/Javadoc đúng artifactId và version. Không dùng sources của một module để đáp ứng yêu cầu cho module khác. Kiểm tra nội dung archive để bảo đảm sources khớp đúng bytecode và API của release đó.

### 3.2. BOM, parent và aggregator POM

Với platform-bom:4.2.0, POM là artifact được publish:

~~~text
platform-bom-4.2.0.pom
platform-bom-4.2.0.pom.asc
platform-bom-4.2.0.pom.md5
platform-bom-4.2.0.pom.sha1
~~~

Không tạo file giả platform-bom-4.2.0.jar hoặc sources/Javadoc JAR chỉ để làm bộ file giống thư viện thông thường. Packaging pom không có JAR chính.

Quy tắc tương tự áp dụng cho parent POM và aggregator POM nếu chúng được publish. Dù chỉ có một file POM, file đó vẫn cần checksum và chữ ký.

### 3.3. Classifier và metadata bổ sung

Một module có thể deploy thêm file như:

~~~text
platform-core-4.2.0-tests.jar
platform-core-4.2.0-all.jar
platform-core-4.2.0-linux-x86_64.jar
platform-core-4.2.0.module
~~~

Chỉ publish file bổ sung khi consumer thực sự cần hoặc quy trình phân phối có chủ đích. Nếu một classifier hoặc Gradle Module Metadata được đưa vào deployment, đó là file nội dung riêng và phải có checksum cùng chữ ký tương ứng.

Không áp dụng quy tắc ký lồng cho file phụ trợ:

- File nội dung .jar, .pom, .module hoặc classifier: cần checksum và .asc.
- File chữ ký .asc: không cần checksum và không cần một chữ ký .asc khác.
- File checksum .md5, .sha1, .sha256, .sha512: không cần chữ ký .asc.

## 4. Metadata POM phải được kiểm tra cho từng module

Mỗi publication cần một POM mô tả đúng component. Sonatype yêu cầu các thông tin sau trong POM được publish:

| Trường | Cách kiểm tra |
| --- | --- |
| groupId | Thuộc namespace publisher đã xác minh |
| artifactId | Duy nhất và đúng tên module |
| version | Đúng release version, không kết thúc bằng -SNAPSHOT |
| packaging | Khai báo khi khác mặc định jar; BOM/parent/aggregator dùng pom |
| name | Tên component dễ hiểu |
| description | Mô tả đúng chức năng module |
| url | Trang dự án hoặc tài liệu liên quan |
| licenses | License thực tế dùng để phân phối |
| developers | Thông tin người/tổ chức phát triển |
| scm | Connection, developerConnection và URL của source control |

Không chỉ kiểm tra POM gốc ở thư mục aggregator. Hãy kiểm tra POM hiệu lực và POM thực tế được đóng gói của từng module được publish. Nếu module kế thừa metadata từ parent, bảo đảm parent POM được publish và consumer có thể resolve nó; không giả định quan hệ modules của aggregator đồng nghĩa với kế thừa POM. Đừng mặc định rằng mọi validator đều xử lý metadata kế thừa giống nhau: đối chiếu POM trong bundle với yêu cầu Central và đọc kết quả validation; nếu cần, khai báo rõ metadata bắt buộc trong POM module.

### 4.1. Metadata của BOM

Ngoài các trường bắt buộc chung, BOM cần được kiểm tra kỹ các mục trong dependencyManagement:

- Mỗi dependency được quản lý có đúng groupId, artifactId, type, classifier nếu cần và version.
- Version/property đã được resolve thành giá trị release mong đợi trong POM thực tế được publish.
- Những module thuộc cùng release có version khớp với version được BOM quản lý.
- Không đưa dependency test hoặc dependency nội bộ không được phép công bố vào BOM.
- BOM import khác được khai báo với type=pom và scope=import.
- Không nhầm managed dependency với dependency thực sự được thêm vào classpath.

Nếu import nhiều BOM có cùng dependency, thứ tự và quy tắc precedence có thể làm version được quản lý khác mong đợi. Dùng effective POM và dependency tree của consumer để xác nhận version cuối cùng.

### 4.2. Metadata của parent POM

Parent POM cần có GAV ổn định vì mọi child tham chiếu nó bằng tọa độ. Kiểm tra:

- Tọa độ trong phần parent của mỗi child khớp parent đã publish.
- Parent chứa properties, dependency management và plugin management đúng version.
- URL, license, developer và SCM phản ánh dự án thực tế.
- Không để child release phụ thuộc vào parent -SNAPSHOT.
- POM parent trong repository có thể được consumer tải độc lập.

Nếu parent và aggregator là hai POM riêng, đừng lấy GAV của aggregator thay cho parent trong child POM.

### 4.3. Metadata của module JAR

Mỗi module JAR cần metadata riêng. Việc module kế thừa cùng một license hoặc SCM từ parent không làm cho tọa độ của các module trở thành một. Kiểm tra POM hiệu lực và POM thực tế trong bundle cho từng module, đặc biệt là:

- GAV và packaging.
- Dependencies và scope.
- Optional/exclusions.
- Sources/Javadoc classifier.
- Parent coordinates.
- Module-specific description và URL nếu khác parent.

POM publish là dữ liệu Maven consumer dùng để resolve dependency bắc cầu. Nếu metadata sai, JAR có thể tải được nhưng consumer vẫn không build hoặc chạy đúng.

## 5. Kiểm tra cấu trúc đa mô-đun và GAV

### 5.1. Mỗi module là một publication riêng

Một reactor nhiều module không tạo ra một GAV duy nhất đại diện cho tất cả thư viện. Mỗi module được publish có tọa độ riêng và thư mục repository riêng.

Ví dụ:

~~~text
com/acme/platform/platform-parent/4.2.0/
com/acme/platform/platform-bom/4.2.0/
com/acme/platform/platform-core/4.2.0/
com/acme/platform/platform-json/4.2.0/
~~~

Trước khi build release, lập manifest:

| Module | GAV | Publish? | Loại file cần có |
| --- | --- | --- | --- |
| platform-build | com.acme.platform:platform-build:4.2.0 | Không, nếu chỉ là aggregator nội bộ | Không đưa vào bundle |
| platform-parent | com.acme.platform:platform-parent:4.2.0 | Có, vì child dùng làm parent | POM + .asc + checksum |
| platform-bom | com.acme.platform:platform-bom:4.2.0 | Có, vì consumer import BOM | POM + .asc + checksum |
| platform-core | com.acme.platform:platform-core:4.2.0 | Có | POM, JAR, sources, Javadoc và sidecar |
| platform-json | com.acme.platform:platform-json:4.2.0 | Có | POM, JAR, sources, Javadoc và sidecar |

Manifest là căn cứ đối chiếu với deployment bundle. Không suy luận danh sách publication chỉ từ thư mục có pom.xml.

### 5.2. Reactor build order không phải dependency release order

Maven Reactor thu thập module, sắp xếp theo các quan hệ project dependency, plugin dependency, parent và thứ tự khai báo module khi không có quy tắc khác. Tuy nhiên, các mục trong dependencyManagement và pluginManagement không tự tạo quan hệ để reactor sắp xếp build.

Điều đó có nghĩa BOM có thể quản lý version của platform-core nhưng điều đó không tự buộc BOM phải được build sau platform-core. Nếu cần bảo đảm các component trong release khớp nhau, dùng manifest version và kiểm tra bundle thay vì dựa vào thứ tự module trong POM.

Chạy reactor từ thư mục aggregator:

~~~bash
mvn --batch-mode --no-transfer-progress clean verify
~~~

Xem thứ tự và kết quả module trong Reactor Summary. Nếu chỉ kiểm tra một module và các dependency nội bộ cần build cùng:

~~~bash
mvn --batch-mode --no-transfer-progress \
  --projects :platform-json \
  --also-make \
  clean verify
~~~

Khi phát hành toàn bộ bộ thư viện, chạy release pipeline từ aggregator sau khi đã kiểm tra tất cả module trong manifest.

## 6. Ký và tạo checksum cho từng publication

### 6.1. Nguyên tắc ký

Central yêu cầu mọi file nội dung được deploy phải có chữ ký GPG/PGP .asc riêng. Quy tắc này áp dụng cho:

- POM của từng module JAR.
- JAR chính.
- Sources JAR và Javadoc JAR.
- POM của BOM.
- POM của parent/aggregator nếu được publish.
- Classifier và file metadata riêng nếu chúng được deploy.

Không được chỉ ký JAR chính rồi xem cả module là đã ký. Đối chiếu từng file nội dung trong manifest với file chữ ký có cùng tên cộng .asc.

### 6.2. Ví dụ cấu hình Maven GPG Plugin

Có thể cấu hình Maven GPG Plugin trong parent build để các module publish dùng chung một signing policy. Ví dụ:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-release-artifacts</id>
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

Đặt plugin trong phần build/plugins của parent nếu muốn execution được kế thừa; nếu chỉ đặt trong pluginManagement, cấu hình được quản lý nhưng không tự kích hoạt goal. Kiểm tra effective POM của từng module để xác nhận execution ký thật sự được áp dụng.

Mỗi module có lifecycle và artifact riêng. Sau verify, kiểm tra thư mục target của từng module để thấy POM/artifact cùng các file .asc. Với module packaging pom, mục tiêu là POM signature; không chờ một JAR không tồn tại.

Private key và passphrase phải được cấp qua GPG agent hoặc secret store của CI. Không đưa secret vào POM, source control hoặc log.

### 6.3. Xác minh chữ ký

Sau khi public key đúng đã có trong keyring, xác minh từng cặp file:

~~~bash
gpg --verify platform-core-4.2.0.pom.asc platform-core-4.2.0.pom
gpg --verify platform-core-4.2.0.jar.asc platform-core-4.2.0.jar
gpg --verify platform-core-4.2.0-sources.jar.asc platform-core-4.2.0-sources.jar
gpg --verify platform-core-4.2.0-javadoc.jar.asc platform-core-4.2.0-javadoc.jar

gpg --verify platform-bom-4.2.0.pom.asc platform-bom-4.2.0.pom
gpg --verify platform-parent-4.2.0.pom.asc platform-parent-4.2.0.pom
~~~

Đối chiếu fingerprint của public key qua kênh tin cậy. Thông báo Good signature xác nhận chữ ký khớp với public key được dùng để verify; nó không tự chứng minh khóa đó thuộc publisher mà consumer mong đợi.

### 6.4. Checksum

Sonatype yêu cầu .md5 và .sha1 cho mọi file nội dung được deploy; .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc. Central Publishing Maven Plugin tạo checksum cho các file trong bundle theo cấu hình; mặc định là all.

Checksum phải phản ánh đúng bytes cuối cùng. Nếu artifact, POM hoặc classifier thay đổi sau khi ký, phải ký lại file đã thay đổi và tạo lại checksum trước khi đóng bundle. Không tạo checksum cho .asc và không ký file checksum.

## 7. Kiểm tra gói đi kèm theo từng module

### 7.1. Kiểm tra JAR, sources và Javadoc

Với từng module packaging jar, xác nhận:

- JAR chính tồn tại và chứa class/resource dự kiến.
- Sources JAR chứa source đúng module và version.
- Javadoc JAR chứa tài liệu API phù hợp.
- Classifier đúng tên, không nhầm module.
- Sidecar .asc, .md5, .sha1 tồn tại cho mỗi file nội dung.

Trong từng module JAR, có thể cấu hình Maven Source Plugin và Maven Javadoc Plugin để attach hai archive tương ứng. Ví dụ phần plugin cần đặt trong build của module JAR (hoặc profile chỉ áp dụng cho các module JAR), không bật vô điều kiện cho BOM/parent POM:

~~~xml
<plugins>
  <plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.4.0</version>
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
    <version>3.12.0</version>
    <executions>
      <execution>
        <id>attach-javadocs</id>
        <goals><goal>jar</goal></goals>
      </execution>
    </executions>
  </plugin>
</plugins>
~~~

Pin phiên bản plugin đã được kiểm thử với JDK/Maven của dự án. Nếu đặt cấu hình ở parent dùng chung, bảo đảm POM-only modules không chạy execution tạo archive không phù hợp.

Có thể xem nội dung JAR:

~~~bash
jar tf platform-core/target/platform-core-4.2.0.jar
jar tf platform-core/target/platform-core-4.2.0-sources.jar
jar tf platform-core/target/platform-core-4.2.0-javadoc.jar
~~~

Lặp lại cho platform-json và các module JAR khác. Không lấy file từ target của module trước để ghép vào release module sau.

### 7.2. Kiểm tra BOM và parent POM

Với POM-only publication, kiểm tra nội dung POM và sidecar:

~~~text
platform-bom/target/
  platform-bom-4.2.0.pom
  platform-bom-4.2.0.pom.asc

platform-parent/target/
  platform-parent-4.2.0.pom
  platform-parent-4.2.0.pom.asc
~~~

Các checksum có thể được plugin tạo trong staging bundle. Không cần sources/Javadoc JAR cho các POM này. Hãy mở POM để kiểm tra GAV, metadata và các quan hệ parent/import.

### 7.3. Kiểm tra file phụ và classifier

Nếu module tạo file phụ như tests.jar, all.jar hoặc .module, hãy quyết định rõ có publish chúng không. Với file được publish:

1. Đảm bảo file thuộc đúng GAV và classifier.
2. Xác nhận nội dung phù hợp với mục đích consumer.
3. Tạo .asc và checksum tương ứng.
4. Thêm file vào manifest.
5. Kiểm tra file xuất hiện trong bundle cuối.

Không publish file build tạm, file debug, archive duplicate hoặc classifier không có tài liệu sử dụng.

## 8. Kiểm tra bundle cuối trước khi upload

Một deployment đa module có thể chứa nhiều GAV. Hãy tạo manifest tệp dự kiến rồi so sánh với nội dung bundle đã stage.

Ví dụ manifest rút gọn:

~~~text
platform-parent: 1 POM
platform-bom: 1 POM
platform-core: POM + JAR + sources + Javadoc
platform-json: POM + JAR + sources + Javadoc
~~~

Với mỗi GAV, kiểm tra:

- POM có metadata đầy đủ và tọa độ đúng.
- Parent POM mà child tham chiếu có mặt trong release set hoặc đã tồn tại trên repository.
- BOM quản lý đúng version của các module.
- Mỗi JAR module có sources và Javadoc tương ứng.
- Mỗi file nội dung có .asc, .md5, .sha1.
- Classifier/metadata bổ sung đã được duyệt và có sidecar.
- Không có file từ version khác hoặc module không nằm trong manifest.

Central Publishing Maven Plugin có thể tự tạo checksum cho file trong bundle, nhưng không tạo thay sources/Javadoc, chữ ký GPG hay metadata POM bắt buộc. Vì vậy, không dùng việc checksum xuất hiện làm bằng chứng rằng module đã đủ điều kiện publish.

## 9. Kiểm thử BOM và parent từ consumer độc lập

Validation Portal không thay thế kiểm thử cách consumer dùng POM. Tạo một project Maven mới ở thư mục riêng, không nằm trong reactor của thư viện.

### 9.1. Consumer import BOM

Khai báo BOM như ví dụ ở mục 2.3, rồi chỉ khai báo dependency cần dùng mà không lặp version. Chạy:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Dmaven.repo.local=.m2-bom-consumer \
  clean verify
~~~

Kiểm tra effective POM:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Xác nhận version được quản lý là version mong đợi. Kiểm tra dependency tree:

~~~bash
mvn dependency:tree
~~~

Nếu consumer vẫn yêu cầu version cho module, kiểm tra BOM có đúng GAV/version, được import với type=pom và scope=import, và dependency được khai báo trong dependencyManagement.

### 9.2. Consumer kế thừa parent

Tạo consumer POM khai báo parent với tọa độ platform-parent:4.2.0. Chạy bằng local repository sạch để xác nhận Maven tải được parent POM từ repository.

Kiểm tra effective POM để xem các properties, dependencyManagement và pluginManagement được kế thừa đúng. Nếu parent chỉ tồn tại trong workspace của nhà phát hành, consumer độc lập sẽ thất bại khi không tìm thấy parent.

### 9.3. Consumer sử dụng từng module

Khai báo platform-core và platform-json bằng GAV đã publish. Không chạy mvn install cho source reactor trước consumer test; không dùng systemPath hoặc mavenLocal() để thay artifact Central.

Test consumer nên compile, chạy API smoke test và resolve dependency bắc cầu. Cách này phát hiện POM sai, classifier thiếu, dependency version không được BOM quản lý và parent không truy cập được.

## 10. Các lỗi thường gặp trong publication đa module

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Module JAR thiếu .asc | Chỉ ký artifact chính hoặc execution không được kế thừa | Kiểm tra effective POM và ký POM, JAR, sources, Javadoc, classifier |
| BOM bị báo thiếu sources/Javadoc | Nhầm BOM POM với thư viện JAR | Xác nhận packaging là pom; không tạo JAR giả |
| BOM import được nhưng dependency vẫn cần version | BOM thiếu dependency trong dependencyManagement hoặc consumer import sai | Kiểm tra type=pom, scope=import, GAV và effective POM |
| Consumer không resolve parent | Parent POM không được publish hoặc GAV child tham chiếu sai | Publish đúng parent và kiểm tra tọa độ parent |
| Aggregator không có artifact nhưng Portal vẫn mong đợi file | Đã đưa aggregator vào manifest dù không cần publish | Quyết định rõ aggregator có phải publication không |
| Reactor build sai thứ tự kỳ vọng | Nghĩ rằng dependencyManagement tự tạo dependency edge | Kiểm tra dependency thực tế, parent relation và reactor summary |
| BOM quản lý version cũ | Property hoặc version trong BOM không khớp release | Kiểm tra POM thực tế được publish và consumer effective POM |
| POM có metadata ở parent nhưng validation module fail | Metadata hiệu lực/parent reference không được đóng gói hoặc resolve như dự kiến | Kiểm tra POM từng module và parent có thể tải từ repository |
| Sources/Javadoc lấy nhầm module | Copy file thủ công giữa các thư mục target | Build/attach từ chính module và đối chiếu classifier/GAV |
| Có checksum nhưng chữ ký fail | File bị thay sau khi ký hoặc ký nhầm file | Đóng băng artifact, ký lại và verify bằng public key tin cậy |
| Consumer resolve được JAR nhưng lỗi runtime | Thiếu dependency bắc cầu hoặc scope sai | Kiểm tra POM, dependency:tree và runtime smoke test |
| Bundle có file dư | Plugin tạo classifier/archive không cần thiết | So sánh bundle với manifest và loại file không chủ đích |

## 11. Checklist phát hành cho multi-module và BOM

### Danh sách publication

- [ ] Có manifest liệt kê từng GAV và packaging.
- [ ] Đã phân biệt aggregator, parent POM, BOM và library modules.
- [ ] Aggregator nội bộ không bị đưa vào bundle ngoài ý muốn.
- [ ] Parent POM cần cho consumer đã được đưa vào release set hoặc đã có trên repository.
- [ ] BOM quản lý đúng version của các module được phát hành.

### POM metadata

- [ ] Mỗi module có POM với GAV và packaging chính xác.
- [ ] Có name, description, URL, license, developers và SCM.
- [ ] POM hiệu lực không còn property version chưa resolve.
- [ ] Parent coordinates của từng child trỏ đúng parent release.
- [ ] BOM import/managed dependency dùng đúng GAV, type và version.
- [ ] Dependency scope, optional và exclusions đúng mục đích.

### Gói đi kèm

- [ ] Mỗi module packaging jar có JAR chính.
- [ ] Mỗi JAR chính có sources và Javadoc tương ứng.
- [ ] BOM/parent/aggregator packaging pom chỉ có POM và sidecar cần thiết.
- [ ] Classifier và .module metadata được rà soát riêng.
- [ ] Không có artifact từ module/version khác.

### Checksum và chữ ký

- [ ] Mỗi file nội dung được deploy có .md5 và .sha1.
- [ ] Mỗi file nội dung được deploy có .asc tương ứng.
- [ ] .sha256/.sha512 được thêm nếu chính sách yêu cầu.
- [ ] Chữ ký verify thành công bằng public key đã xác minh fingerprint.
- [ ] Checksum được tạo sau khi nội dung file đã cố định.
- [ ] Không tạo checksum cho .asc hoặc chữ ký cho file checksum.

### Consumer verification

- [ ] Consumer project độc lập import được BOM.
- [ ] Consumer resolve được parent POM từ repository.
- [ ] Consumer khai báo dependency module mà không cần lặp version do BOM quản lý.
- [ ] API compile/runtime test đạt.
- [ ] Dependency tree khớp POM và BOM đã phát hành.

## 12. Bài tập thực hành

1. Thiết kế reactor gồm một aggregator, một parent POM, một BOM và hai module JAR. Ghi GAV và packaging của từng module.
2. Tạo manifest file cho một module JAR và một BOM. Đánh dấu từng file cần checksum và chữ ký.
3. Bỏ file .asc của sources JAR trong candidate bundle. Xác định vì sao module vẫn chưa đủ điều kiện dù JAR chính đã ký.
4. Thay packaging BOM từ pom sang jar trong project thử nghiệm. So sánh bộ file cần publish và giải thích vì sao kiểu publication thay đổi.
5. Import BOM trong consumer project và khai báo hai dependency không có version. Dùng effective POM xác nhận version được quản lý.
6. Thử dùng parent POM chưa publish trong một consumer project độc lập. Quan sát lỗi resolve parent rồi phát hành parent đúng GAV trong môi trường thử nghiệm.
7. Tạo hai BOM cùng quản lý một dependency nhưng dùng version khác nhau. Quan sát effective POM và giải thích thứ tự import/override.
8. Thêm một classifier bổ sung vào module JAR. Cập nhật manifest và kiểm tra chữ ký/checksum của file đó.
9. Chạy Maven reactor và ghi lại build order. Giải thích vì sao entry trong dependencyManagement không tự quyết định thứ tự reactor.
10. Viết release audit record gồm GAV, packaging, POM metadata, artifact list, signature result, checksum result và consumer test.

## 13. Câu hỏi tự đánh giá

1. Aggregator POM khác parent POM ở quan hệ nào?
2. Khi nào aggregator POM cần publish lên Maven Central?
3. BOM import qua dependencyManagement có tự thêm dependency vào classpath không?
4. Vì sao BOM packaging pom không cần sources/Javadoc JAR nhưng vẫn cần chữ ký và checksum?
5. Với một module JAR, cần ký những file nào ngoài JAR chính?
6. Vì sao phải kiểm tra POM của từng module thay vì chỉ kiểm tra root POM?
7. Nếu child POM tham chiếu một parent chưa được publish, consumer bên ngoài sẽ gặp vấn đề gì?
8. Vì sao dependencyManagement không tự quyết định Maven reactor build order?
9. Khi thêm classifier hoặc Gradle Module Metadata vào publication, cần bổ sung những kiểm tra sidecar nào?
10. Làm thế nào chứng minh BOM và parent POM thực sự hoạt động từ góc nhìn consumer?

## Tài liệu tham khảo

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksum, chữ ký GPG/PGP và POM metadata.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, checksum tự động và các điều kiện dự án vẫn phải chuẩn bị.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): packaging, inheritance, aggregation và cấu trúc POM.
- Apache Maven — [Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven Reactor, thứ tự build và các quan hệ được dùng để sắp xếp module.
- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency scopes, dependencyManagement, import scope và BOM POM.
- Apache Maven — [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): phân biệt project inheritance và project aggregation.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): ký POM và các artifact được attach.

