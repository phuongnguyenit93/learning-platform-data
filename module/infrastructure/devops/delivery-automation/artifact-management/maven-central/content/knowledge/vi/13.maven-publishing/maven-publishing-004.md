# Kết hợp bước tạo sources, Javadoc và ký với bước xuất bản

## 1. Bộ artifact của một release Maven

Khi phát hành thư viện JVM lên Maven Central, consumer thường cần nhiều hơn JAR chứa bytecode. Họ cần source code để đọc và debug, Javadoc để hiểu API, POM để biết tọa độ và dependency, cùng chữ ký để kiểm tra tính toàn vẹn và nguồn ký của các tệp được công bố.

Với artifact giả định com.example:report-core:1.4.0, bộ tệp release thường có dạng:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Với thư viện Java thông thường, publisher cần chuẩn bị JAR chính, POM, Sources JAR, Javadoc JAR và chữ ký tương ứng. Maven Central có thể từ chối bundle nếu thiếu thành phần hoặc chữ ký bắt buộc.

Bài này kết hợp bốn nhóm plugin:

- Maven Source Plugin đóng gói source code và attach Sources JAR vào publication.
- Maven Javadoc Plugin sinh tài liệu API và attach Javadoc JAR.
- Maven GPG Plugin ký các tệp đã được tạo, thường ở pha verify.
- Central Publishing Maven Plugin đóng gói và gửi release tới Central Publisher Portal trong pha deploy, sau đó thực hiện validation và publish theo cấu hình.

Thứ tự của lifecycle rất quan trọng: **tạo đủ artifact trước, ký sau khi nội dung đã hoàn chỉnh, rồi mới upload**. Nếu chỉnh sửa bất kỳ tệp nào sau khi ký, chữ ký cũ không còn khớp với nội dung mới.

## 2. Maven lifecycle quyết định thứ tự thực hiện

| Pha | Công việc liên quan |
| --- | --- |
| validate | Kiểm tra cấu hình và thông tin dự án |
| compile | Biên dịch mã nguồn chính |
| test | Chạy unit test |
| package | Tạo JAR chính, Sources JAR và Javadoc JAR |
| verify | Chạy các kiểm tra cuối và ký artifact |
| install | Cài artifact vào local Maven repository |
| deploy | Gửi artifact tới remote publication endpoint hoặc Central Publisher Portal qua plugin tương ứng |

Một lệnh mvn clean deploy chạy các pha theo thứ tự từ đầu lifecycle đến deploy. Nếu các execution được gắn đúng phase, Maven có thể tự động:

1. Compile và test source.
2. Tạo JAR chính.
3. Tạo và attach Sources JAR.
4. Sinh Javadoc và attach Javadoc JAR.
5. Ký POM và các artifact đã attach.
6. Gửi bundle đã ký lên Central Publisher Portal.

```mermaid
flowchart LR
    A["compile / test"] --> B["package"]
    B --> C["JAR chính"]
    B --> D["Sources JAR"]
    B --> E["Javadoc JAR"]
    C --> F["verify: GPG ký các tệp"]
    D --> F
    E --> F
    F --> G["deploy: Central Publishing Plugin"]
    G --> H["Portal validation"]
    H --> I["Publish"]
```

Sơ đồ thể hiện luồng khái niệm. Plugin và execution cụ thể có thể thêm bước khác; cần kiểm tra effective POM và log lifecycle của dự án thực tế.

Trong giai đoạn chuẩn bị, chạy mvn clean verify để build, tạo các JAR đính kèm và ký mà chưa gọi pha deploy. Khi kết quả đạt yêu cầu và đã sẵn sàng phát hành, pipeline mới chạy mvn clean deploy.

## 3. Khai báo metadata của dự án

POM được phát hành là hợp đồng metadata mà Maven consumer đọc. Trước khi cấu hình plugin, dự án cần có GAV và thông tin dự án chính xác:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
<name>Report Core</name>
<description>Thư viện JVM hỗ trợ tạo báo cáo</description>
<url>https://example.com/report-core</url>
<licenses>
  <license>
    <name>Apache License, Version 2.0</name>
    <url>https://www.apache.org/licenses/LICENSE-2.0</url>
  </license>
</licenses>
<developers>
  <developer>
    <id>example-team</id>
    <name>Example Team</name>
  </developer>
</developers>
<scm>
  <url>https://example.com/report-core/source</url>
  <connection>scm:git:https://example.com/report-core.git</connection>
</scm>
```

Các giá trị com.example và example.com là dữ liệu giả định. Khi phát hành thật, groupId phải nằm trong namespace publisher đã xác minh; URL, license, developer và SCM phải phản ánh dự án thật. Không sao chép metadata ví dụ vào release mà chưa thay thế.

Ngoài metadata trên, POM còn khai báo dependency và cấu hình build. Hãy kiểm tra dependency scope mô tả đúng nhu cầu compile/runtime của consumer.

## 4. Tạo Sources JAR bằng Maven Source Plugin

Sources JAR cho phép consumer xem source code gắn với đúng phiên bản binary. Nó hữu ích khi debug qua IDE, đọc implementation và kiểm tra hành vi của thư viện.

Maven Source Plugin có goal jar-no-fork để tạo source JAR mà không chạy lại một lifecycle build riêng. Cấu hình thường được đặt trong build/plugins:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-source-plugin</artifactId>
  <version>3.3.1</version>
  <executions>
    <execution>
      <id>attach-sources</id>
      <phase>package</phase>
      <goals>
        <goal>jar-no-fork</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

Khi lifecycle tới package, plugin tạo tệp tương tự:

```text
target/report-core-1.4.0-sources.jar
```

Tệp được attach vào Maven project như một artifact có classifier sources, để bước deploy và signing xử lý cùng publication.

Hãy xác minh Sources JAR chứa đúng source thuộc phiên bản release, bao gồm các source set mà dự án muốn công bố. Không đưa test source, file chứa secret, tệp cấu hình máy cá nhân hoặc mã không được phép phân phối vào archive.

Phiên bản plugin trong ví dụ là phiên bản minh họa đã được pin. Khi triển khai, kiểm tra phiên bản Maven Source Plugin được dự án hỗ trợ và cập nhật có kiểm soát.

## 5. Tạo Javadoc JAR bằng Maven Javadoc Plugin

Javadoc JAR cung cấp tài liệu API được sinh từ source và Javadoc comment. Consumer có thể mở tài liệu trong IDE hoặc trình duyệt mà không cần checkout repository mã nguồn.

Một cấu hình thường dùng:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-javadoc-plugin</artifactId>
  <version>3.11.2</version>
  <executions>
    <execution>
      <id>attach-javadocs</id>
      <phase>package</phase>
      <goals>
        <goal>jar</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

Plugin sinh Javadoc và attach archive có classifier javadoc, thường là:

```text
target/report-core-1.4.0-javadoc.jar
```

Javadoc phải phản ánh API công khai mà publisher hỗ trợ. Trước release, hãy kiểm tra:

- Các public class, constructor và method quan trọng có mô tả rõ mục đích.
- Tham số, giá trị trả về, exception và điều kiện sử dụng được giải thích.
- Link tới kiểu bên ngoài có thể resolve khi sinh tài liệu.
- Không để thông tin nội bộ, đường dẫn máy developer hoặc thông tin nhạy cảm trong comment.
- Javadoc build không có lỗi hoặc warning nghiêm trọng bị che giấu.

Nếu Javadoc thất bại vì lỗi source/doc comment, hãy sửa nguyên nhân. Không tắt kiểm tra tài liệu một cách rộng rãi chỉ để tạo được archive. Một số dự án cần cấu hình doclint hoặc JDK/toolchain tương ứng; cấu hình phải phù hợp với mức Java mà thư viện hỗ trợ.

## 6. Ký các tệp bằng Maven GPG Plugin

### 6.1. Ký sau khi artifact đã được tạo

Maven GPG Plugin dùng GnuPG để tạo chữ ký detached .asc. Goal sign thường được gắn vào phase verify:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.7</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

Khi Maven tới verify, các artifact đã được tạo ở package sẽ sẵn sàng để ký. GPG Plugin ký các artifact của project và tạo chữ ký tương ứng; tập tệp cụ thể cần đối chiếu với yêu cầu Central và output build.

Một bộ output kỳ vọng có thể gồm:

```text
target/report-core-1.4.0.jar
target/report-core-1.4.0.jar.asc
target/report-core-1.4.0.pom
target/report-core-1.4.0.pom.asc
target/report-core-1.4.0-sources.jar
target/report-core-1.4.0-sources.jar.asc
target/report-core-1.4.0-javadoc.jar
target/report-core-1.4.0-javadoc.jar.asc
```

Đây là minh họa các tệp release chính. Hãy kiểm tra artifact phụ, checksum và chữ ký thực tế được tạo bởi plugin/phiên bản đang sử dụng.

### 6.2. Cấp khóa cho GPG trong CI

GPG cần truy cập private signing key và cơ chế mở khóa phù hợp. Trong CI:

1. Lưu private key và passphrase trong secret manager.
2. Chỉ protected release job được nhận các secret này.
3. Import private key vào GPG home tạm hoặc dùng signing service được tổ chức phê duyệt.
4. Cấu hình GPG agent/pinentry hoặc cơ chế passphrase được plugin hỗ trợ.
5. Kiểm tra fingerprint khóa được chọn trước khi ký.
6. Xóa keyring và file tạm trong cleanup kể cả khi job thất bại.

Không ghi private key, passphrase hoặc token vào POM, settings.xml được commit, log hay artifact CI. Cách truyền passphrase cụ thể phụ thuộc Maven GPG Plugin, GnuPG và runner; hãy dùng cơ chế secret injection đã được kiểm chứng trong môi trường của tổ chức.

### 6.3. Xác minh chữ ký trước khi upload

Sau khi ký, kiểm tra chữ ký trên các tệp thực tế:

```bash
gpg --verify target/report-core-1.4.0.jar.asc target/report-core-1.4.0.jar
gpg --verify target/report-core-1.4.0.pom.asc target/report-core-1.4.0.pom
gpg --verify target/report-core-1.4.0-sources.jar.asc target/report-core-1.4.0-sources.jar
gpg --verify target/report-core-1.4.0-javadoc.jar.asc target/report-core-1.4.0-javadoc.jar
```

Chữ ký phải tương ứng với đúng tệp và nội dung không thay đổi sau khi ký. Ngoài thông báo chữ ký hợp lệ, publisher phải kiểm tra fingerprint khóa và đối chiếu với fingerprint chính thức đã công bố. Thông báo Good signature không tự chứng minh danh tính nếu public key không được xác thực qua kênh tin cậy.

## 7. Kết hợp với Central Publishing Maven Plugin

### 7.1. Vai trò của plugin xuất bản

Central Publishing Maven Plugin tích hợp với Maven lifecycle để tạo bundle và gửi lên Central Publisher Portal. Plugin này đảm nhiệm bước xuất bản; nó không thay thế Source Plugin, Javadoc Plugin hoặc GPG Plugin.

Ví dụ cấu hình:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.9.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
  </configuration>
</plugin>
```

publishingServerId liên kết tới server id trong Maven settings.xml. autoPublish được đặt false trong ví dụ để giữ deployment ở trạng thái chờ xem xét sau validation; nhóm có thể chọn tự động publish nếu quy trình release và phê duyệt cho phép.

Plugin version trong ví dụ là giá trị minh họa. Trước khi sử dụng, hãy kiểm tra phiên bản được Sonatype hỗ trợ và các tham số cấu hình hiện hành.

### 7.2. Cấu hình token trong settings.xml

Tạo settings.xml ngoài source repository, với server id trùng publishingServerId:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Các chuỗi PORTAL_TOKEN_USERNAME và PORTAL_TOKEN_PASSWORD là chỗ giữ chỗ. Thay bằng Central Portal user token được cấp và lưu trong secret manager của CI. Không dùng mật khẩu đăng nhập Central Portal hoặc token OSSRH cũ thay cho user token của Central Publisher Portal.

Token xác thực yêu cầu upload; private key GPG ký các tệp. Server credential và signing key phải được cấp, lưu và luân chuyển độc lập.

### 7.3. POM build tổng hợp

Đặt các plugin vào cùng phần build/plugins của POM dự án. Đoạn sau minh họa cách kết hợp các execution:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <phase>package</phase>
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
          <phase>package</phase>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.7</version>
      <executions>
        <execution>
          <id>sign-artifacts</id>
          <phase>verify</phase>
          <goals><goal>sign</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.9.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Đây là ví dụ tích hợp để học thứ tự, không phải POM hoàn chỉnh có thể publish ngay. Cần thay GAV/metadata dự án, xác minh namespace, chọn phiên bản plugin tương thích, cấu hình token và GPG key trong môi trường an toàn, đồng thời tuân thủ mọi yêu cầu Central hiện hành.

## 8. Chạy và kiểm tra release theo từng giai đoạn

### 8.1. Build và ký mà chưa upload

Chạy:

```bash
mvn clean verify
```

Sau lệnh này, kiểm tra:

- JAR chính trong target có nội dung đúng.
- Sources JAR và Javadoc JAR đã được tạo và attach.
- POM được sinh có GAV, metadata và dependency đúng.
- Các chữ ký .asc tương ứng đã xuất hiện.
- GPG verify thành công và fingerprint đúng.
- Không có test hoặc Javadoc failure bị bỏ qua.

Nếu verify thất bại, sửa nguyên nhân và build lại. Không upload bundle thiếu artifact hoặc chữ ký.

### 8.2. Upload qua Central Publisher Portal

Khi release candidate đã được duyệt, chạy:

```bash
mvn clean deploy
```

Với Central Publishing Maven Plugin đã cấu hình, pha deploy tạo bundle và gửi deployment tới Portal. Sau đó:

1. Mở Central Publisher Portal và tìm deployment tương ứng.
2. Đọc validation result; xử lý mọi lỗi về POM, artifact, chữ ký hoặc metadata.
3. Nếu autoPublish là false, xem xét deployment và thực hiện publish qua Portal khi đã sẵn sàng.
4. Nếu autoPublish là true, plugin/Portal có thể tự publish sau validation theo cấu hình; pipeline cần chờ và ghi nhận trạng thái cuối.
5. Sau publish, xác nhận artifact truy cập được từ Maven Central và consumer có thể resolve đúng GAV.

mvn deploy thành công ở phía Maven chỉ cho biết bước gửi deployment đã chạy thành công theo kết quả của plugin. Hãy kiểm tra trạng thái Portal để biết deployment đang chờ, đã publish hay thất bại.

### 8.3. Kiểm tra từ phía consumer

Tạo một dự án consumer độc lập, chỉ khai báo dependency:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Thử resolve:

```bash
mvn dependency:get -Dartifact=com.example:report-core:1.4.0
mvn dependency:tree
```

Các tọa độ trên là ví dụ giả định; thay bằng GAV thật sau khi phát hành. Kiểm tra POM, JAR, Sources JAR và Javadoc JAR trên repository, sau đó xác minh chữ ký bằng public key publisher đã công bố.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Sources JAR không xuất hiện | Source Plugin chưa được bind đúng phase hoặc source set không được cấu hình | Kiểm tra execution jar-no-fork, phase package và output target |
| Javadoc JAR không được tạo | Javadoc lỗi, JDK không phù hợp hoặc plugin không chạy | Đọc log Javadoc, sửa source/doc comment và kiểm tra toolchain |
| JAR được tạo nhưng thiếu .asc | GPG Plugin chưa chạy, không có key hoặc signing bị lỗi | Kiểm tra execution phase verify, GPG home, key ID và passphrase |
| Chữ ký không hợp lệ sau upload | Artifact bị sửa sau khi ký hoặc bundle ghép nhầm tệp | Build lại, ký sau cùng, xác minh từng cặp chữ ký và tệp |
| Portal trả 401 | Token sai, hết hạn hoặc server id không khớp | Tạo/kiểm tra Central Portal user token và publishingServerId/settings.xml |
| Portal validation từ chối bundle | Thiếu POM metadata, artifact hoặc chữ ký | Đọc validation result và sửa nguyên nhân trước khi gửi lại |
| mvn deploy thành công nhưng artifact chưa public | Deployment đang chờ publish hoặc chưa qua bước publish thủ công | Kiểm tra trạng thái deployment và thao tác publish trong Portal nếu cần |
| Consumer không tải được GAV vừa phát hành | Publish chưa hoàn tất, sai tọa độ hoặc repository/cache chưa cập nhật | Kiểm tra trạng thái Portal, URL GAV và thử resolve lại sau khi xác nhận publish |

## 10. Checklist trước khi publish

- [ ] GAV thuộc namespace đã xác minh và version là release dự kiến.
- [ ] POM có metadata dự án, license, developer, SCM và dependency đúng.
- [ ] JAR chính được tạo từ source đã review và test pass.
- [ ] Sources JAR được tạo, chứa source đúng phiên bản.
- [ ] Javadoc JAR được tạo và tài liệu API có thể sử dụng.
- [ ] GPG ký POM và các artifact bắt buộc sau khi nội dung đã hoàn chỉnh.
- [ ] Chữ ký .asc được kiểm tra bằng public key/fingerprint đã xác minh.
- [ ] Publishing token được inject từ secret manager và server id khớp cấu hình plugin.
- [ ] Không có private key, passphrase hoặc token trong POM, Git, log hay build artifact.
- [ ] mvn clean verify hoàn tất trước khi upload.
- [ ] Central Publisher Portal validation đạt yêu cầu.
- [ ] Trạng thái publish cuối được xác nhận.
- [ ] Consumer độc lập resolve được GAV và xác minh được chữ ký.

## 11. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — gắn plugin vào đúng phase

Với một project Maven library, hãy cấu hình Source Plugin tạo Sources JAR ở package, Javadoc Plugin tạo Javadoc JAR ở package, GPG Plugin ký ở verify và Central Publishing Maven Plugin xử lý deploy. Vẽ thứ tự thực hiện và giải thích vì sao ký phải xảy ra sau khi các artifact đính kèm được tạo.

### Bài 2 — kiểm tra bundle trước khi upload

Chạy mvn clean verify trong project thử nghiệm. Liệt kê các tệp JAR, POM và ASC trong target. Dùng GPG verify kiểm tra từng cặp; ghi nhận fingerprint và giải thích vì sao thay đổi POM sau khi ký làm chữ ký không còn hợp lệ.

### Bài 3 — xử lý deployment chưa public

Một pipeline báo mvn deploy thành công nhưng consumer không resolve được GAV. Hãy xác định deployment đang ở trạng thái nào trong Central Publisher Portal, kiểm tra validation và autoPublish, rồi mô tả bước cần hoàn thành để artifact được phân phối công khai.

### Câu hỏi tự đánh giá

1. Source Plugin và Javadoc Plugin tạo ra hai artifact nào?
2. Vì sao Sources JAR và Javadoc JAR cần được tạo trước bước GPG signing?
3. GPG Plugin thường được gắn vào phase nào trong lifecycle?
4. Central Publishing Maven Plugin xử lý công việc gì ở phase deploy?
5. Publishing token khác private signing key ra sao?
6. Vì sao mvn clean verify hữu ích trước khi chạy mvn clean deploy?
7. Điều gì cần kiểm tra nếu deployment đã được upload nhưng chưa public?
8. Làm thế nào để consumer xác minh chữ ký và fingerprint của publisher?

Kết hợp đúng Sources JAR, Javadoc JAR, chữ ký và Central Publishing Plugin giúp release có đầy đủ nội dung để sử dụng, tài liệu để tra cứu, và bằng chứng mật mã để kiểm chứng. Đây là một bước quan trọng trong quy trình phân phối thư viện JVM qua Maven Central.
