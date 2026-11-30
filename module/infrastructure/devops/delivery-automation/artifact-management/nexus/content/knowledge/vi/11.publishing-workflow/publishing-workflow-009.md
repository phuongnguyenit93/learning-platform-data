# Tránh đồng nhất kho Nexus nội bộ với quy trình xuất bản Maven Central

## 1. Mục tiêu bài học

**Sonatype Nexus Repository** là phần mềm repository manager thường được doanh nghiệp tự vận hành để lưu, phân phối, cache và kiểm soát artifact Maven, npm, Docker cùng nhiều định dạng khác. **Maven Central** là kho công khai cho hệ sinh thái Maven; quy trình **đưa một thư viện mới lên Maven Central** có quy định và hạ tầng publisher riêng. Việc cả hai hệ thống đều liên quan đến tên **Sonatype** và có thể phục vụ các tệp `.jar`/`.pom` không có nghĩa chúng là cùng một endpoint, cơ sở dữ liệu hoặc workflow.

Bài học thuộc chương **Quy trình xuất bản**, tập trung tránh lỗi kiến trúc sau: “CI đã chạy `mvn deploy` thành công lên `maven-releases` của Nexus nội bộ, nên người dùng bên ngoài chắc chắn tìm thấy thư viện ở Maven Central”. Kết luận đó **sai** trừ khi tổ chức có một **luồng xuất bản Central độc lập**, được cấu hình và xác minh thành công.

Sau bài học, người học có thể:

1. Phân biệt **Nexus Hosted/Proxy/Group** của tổ chức với **Maven Central Publisher Portal**.
2. Chỉ ra các yêu cầu **namespace ownership, POM metadata, sources/Javadoc, GPG signatures, checksum và quyền publisher** đối với bản phát hành công khai.
3. Tách quy trình **publish nội bộ** và **publish công khai**, sử dụng đúng tài khoản, URL và release gate.
4. Hiểu vai trò của `central-publishing-maven-plugin`, trạng thái `VALIDATED` và `PUBLISHED`, và lý do `BUILD SUCCESS` chưa luôn đồng nghĩa đã công khai.
5. Thiết kế workflow CI/CD, kiểm soát phiên bản bất biến, kiểm thử consumer, backup/retention và cách xử lý lỗi khi Central từ chối bundle.

> **Mốc phiên bản:** Bài sử dụng tài liệu Sonatype Central Portal hiện hành được đối chiếu ngày **30/11/2026**. **OSSRH (dịch vụ xuất bản legacy) đã ngừng hoạt động từ 30/06/2025**. Không dùng nguyên hướng dẫn cũ trỏ vào OSSRH/Nexus 2 Staging API mà không kiểm tra dịch vụ tương thích của Central Portal. Tham khảo [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/).

## 2. Ba hệ thống thường bị nhầm lẫn

| Khái niệm | Vai trò thực tế | Ai vận hành/quản lý | Ai được publish? | Có tự xuất hiện trên Central? |
|---|---|---|---|---|
| **Nexus Repository self-hosted** | Quản lý artifact của tổ chức; Maven Hosted/Proxy/Group; npm/Docker registry; RBAC, retention, backup | Đội DevOps của tổ chức | Tài khoản có `add/edit` trên Hosted tương ứng | **Không** |
| **Maven Central Repository** | Nơi **consumer công khai** tải thư viện Java/JVM đã xuất bản | Hạ tầng Maven Central | Publisher thông qua cổng/dịch vụ được hỗ trợ, không ghi tùy ý vào URL download | Không áp dụng: chính là kho công khai |
| **Maven Central Publisher Portal** | Đăng ký publisher/namespace, upload bundle, validation, publish/tra cứu deployment | Sonatype Central | Tài khoản thuộc tổ chức, có namespace và quyền; dùng Portal user token | Có, **sau khi publish thành công** |

**Sonatype Nexus Repository không phải là Maven Central Portal.** Việc bật plugin, tạo một repository tên `central` hoặc proxy Maven Central trong Nexus cũng không tự cấp quyền publish lên Central. Ngược lại, một artifact đã public ở Maven Central có thể **được Nexus Proxy cache lại**, nhưng đó là luồng **tải về**, không phải xuất bản.

### Hai hướng dữ liệu phải tách biệt

```mermaid
flowchart TB
    BUILD["CI: build, test, tạo POM/JAR"]
    BUILD --> INTERNAL["Nexus Hosted nội bộ"]
    INTERNAL --> GROUP["Nexus Group: consumer nội bộ"]
    CENTRAL_GATE["Public release gate: namespace, metadata, ký số, duyệt"] --> PORTAL["Maven Central Publisher Portal"]
    BUILD --> CENTRAL_GATE
    PORTAL --> VALID["Validate bundle"]
    VALID --> PUB["Publish thành công"]
    PUB --> CENTRAL["Maven Central public"]
    CENTRAL --> PROXY["Nexus Proxy cache Maven Central"]
    PROXY --> GROUP
```

Đường nội bộ và đường công khai có thể cùng bắt đầu từ **một commit/tag, một bản build và cùng artifact checksum**, nhưng không bắt buộc có cùng credential, chính sách hoặc thời điểm phát hành. Để công khai, phải có **lệnh publish/Portal upload riêng** và chứng cứ trạng thái thành công.

## 3. So sánh yêu cầu của hai quy trình

| Tiêu chí | Publish Nexus nội bộ | Publish Maven Central |
|---|---|---|
| Mục đích | Chia sẻ artifact theo chính sách công ty | Phân phối artifact cho cộng đồng/consumer công khai |
| Đích ghi | Maven **Hosted**, ví dụ `/repository/maven-releases/` | Central **Publisher Portal**, plugin hoặc Publisher API/bundle |
| Xác thực | Nexus local/LDAP/token với quyền theo repository | **Central Portal user token** và quyền namespace thuộc organization |
| Group ID | Namespace nội bộ do tổ chức quản lý | Namespace **đã xác minh quyền sở hữu** trên Central |
| Metadata POM | Theo yêu cầu Maven và governance tổ chức | Có các trường **name, description, url, licenses, developers, scm** cùng tọa độ phù hợp |
| Sources/Javadoc | Theo hợp đồng phát hành nội bộ | Thường **yêu cầu sources và Javadoc JAR** cho packaging không phải `pom` |
| Chữ ký | Do tổ chức quy định | Cần **GPG/PGP detached signatures `.asc`** cho tệp publish |
| Checksums | Theo chính sách và công cụ Nexus/Maven | Bundle phải có checksums; Central Publishing Maven Plugin có thể tự sinh |
| Staging và duyệt | Do pipeline/Hosted/release process nội bộ thiết kế | Portal upload → validation → **manual publish hoặc autoPublish** |
| Cập nhật cùng version | Hosted có thể cấu hình cho/không cho redeploy | **Release đã public là bất biến**, không thể tùy ý sửa/xóa |
| SNAPSHOT | Thường dùng Hosted snapshots và cleanup nội bộ | Có **cơ chế snapshot riêng của Portal**, không đồng nhất release public |
| Retention/backup | Đội vận hành quản lý database/blob store/backup | Publisher không điều khiển blob store/cleanup của Central |
| Kiểm tra sau publish | Browse/Search/GET Hosted và resolve qua Group | Xác nhận `PUBLISHED` và resolve bằng **public Central URL** |

**Không nhầm quy tắc nghiệp vụ với khả năng kỹ thuật:** Nexus Hosted có thể được cấu hình chặn redeploy để tạo release bất biến giống Central; tuy nhiên điều đó **không biến Hosted thành Central**, và không tự hoàn thành namespace/validation yêu cầu của Central.

## 4. Ví dụ sai: nhầm Maven Deploy Plugin với Central publishing

Một POM có `distributionManagement` như sau:

```xml
<distributionManagement>
  <repository>
    <id>nexus-internal-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-internal-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Với credentials của **Nexus nội bộ** trong Maven settings và Maven Deploy Plugin, chạy:

```bash
mvn -B clean deploy
```

thường gửi artifact tới Hosted được chọn theo version. Nếu `com.acme.internal:payment-sdk:2.4.0` đã được ghi lên `maven-releases`, developer công ty có thể tải qua `maven-public` **nếu** Group chứa Hosted và role read đúng.

**Những việc lệnh trên không làm:**

- Không đăng ký và xác minh namespace `com.acme.internal` trên Central Portal.
- Không tự tạo **Central user token** hay quyền publisher.
- Không tự thêm license/SCM/developer metadata được Central yêu cầu.
- Không mặc nhiên tạo sources, Javadoc, chữ ký GPG hoặc bundle được Central chấp nhận.
- Không upload deployment lên Central Portal; không có bước `VALIDATED`/`PUBLISHED`.

**Maven Central** cũng có thư viện dùng GAV và Maven repository layout, nhưng **GAV trùng nhau không làm hai kho đồng bộ dữ liệu**. `mavenCentral()` trong Gradle hoặc mặc định Maven Central không thể tìm một artifact chỉ có trong Nexus Hosted riêng tư.

## 5. Khi nào chọn Nexus nội bộ, khi nào chọn Central?

| Nhu cầu | Đích đúng | Lý do |
|---|---|---|
| Thư viện private chứa API hoặc hợp đồng riêng của công ty | **Nexus Hosted nội bộ** | Giữ quyền truy cập và dữ liệu trong phạm vi đã duyệt |
| Snapshot build nhiều lần mỗi ngày cho các service cùng công ty | **Nexus Hosted snapshots** | Cho phép luồng phát triển/cleanup linh hoạt |
| Cache Maven Central nhằm tăng tốc và kiểm soát dependency | **Nexus Proxy** trỏ tới Central, đọc qua Group | Cache upstream, **không phải publish** |
| SDK công khai được phép phân phối bên ngoài | **Maven Central Portal** sau review pháp lý/bảo mật | Có thể cho cộng đồng resolve GAV mà không cần VPN/credential Nexus |
| Bản thử nghiệm của SDK chưa được duyệt public | Nexus staging hoặc cơ chế test deployment phù hợp | Không vô tình public artifact chưa qua phê duyệt |
| Docker image hoặc npm package | Repository format tương ứng hoặc registry công khai tương ứng | Maven Central **không phải** npm registry hay Docker registry |

Quyết định nên ghi trong **release policy** của sản phẩm. Một SDK mã nguồn mở có thể dùng **cả hai**: publish nội bộ cho QA trước, rồi phát hành công khai bằng Portal; những tệp đã được tổ chức chấp thuận mới đi vào bước Central.

## 6. Điều kiện trước khi publish Maven Central

### 6.1. Tài khoản, organization và namespace

Publisher cần tạo hoặc tham gia organization trên [Central Portal](https://central.sonatype.com/), có quyền trên namespace và **xác minh quyền sử dụng namespace đó**. Trong Maven, namespace gắn với `groupId` hoặc phạm vi nhóm tương ứng, ví dụ `com.acme.sdk`. Portal có các cách xác minh phù hợp loại namespace, như kiểm tra **DNS** hoặc quyền sở hữu nguồn mã/hosting theo tài liệu.

> Việc đã tạo Maven repository `com.acme.sdk` trong Nexus nội bộ **không chứng minh** tổ chức sở hữu `com.acme.sdk` trên Central. Cũng không được tự chọn tên miền/namespace của người khác để public artifact.

Các bước quản trị:

1. Xác định sản phẩm và **GAV** sẽ publish công khai.
2. Xác nhận organization và chủ sở hữu namespace trên Portal.
3. Thực hiện quy trình [Register a Namespace](https://central.sonatype.org/register/namespace/) và lưu bằng chứng trạng thái verified.
4. Cấp đúng người/robot account quyền publish namespace cần thiết.
5. Tạo **Portal user token** cho automation và lưu an toàn trong CI secret store.
6. Kiểm tra **điều khoản/publisher tier/quota hiện hành** trước khi chạy release có volume lớn hoặc mục đích thương mại.

**Cập nhật chính sách 2026:** tài liệu [Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/) công bố giới hạn theo mức sử dụng và yêu cầu Publisher Pro trong một số trường hợp hoạt động thương mại kể từ **01/10/2026**, bên cạnh các quy định quota. Không suy rằng tài khoản công ty nào cũng đủ điều kiện free; cần xem tình trạng organization, miễn trừ/điều chỉnh đã được duyệt và điều khoản hiện hành. Đây là **điều kiện phát hành Central**, không phải yêu cầu trả phí để vận hành Nexus Hosted riêng.

### 6.2. Tọa độ, version và POM metadata

Một **release** có tọa độ:

```text
groupId:    com.acme.sdk
artifactId: payment-client
version:    1.0.0
```

Không dùng `1.0.0-SNAPSHOT` như một **release final** trên Central: snapshot có cơ chế riêng. POM public cần thông tin truy vết tối thiểu như:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.sdk</groupId>
  <artifactId>payment-client</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <name>Payment Client SDK</name>
  <description>SDK ví dụ dành cho tích hợp dịch vụ thanh toán.</description>
  <url>https://github.com/example-org/payment-client</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>
  <developers>
    <developer>
      <name>Example SDK Team</name>
      <organization>Example Organization</organization>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://github.com/example-org/payment-client.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example-org/payment-client.git</developerConnection>
    <url>https://github.com/example-org/payment-client</url>
  </scm>
</project>
```

**Tất cả tên/URL/giấy phép trong ví dụ đều giả định**, không phải chứng nhận pháp lý cho bất kỳ dự án nào. Chỉ khai báo giấy phép phân phối mà tổ chức **thực sự có quyền cấp**; public POM không được nhúng link repository nội bộ bị lộ bí mật hay tài khoản cá nhân không được phép công bố. Kiểm tra parent POM/BOM và dependency graph để người tiêu thụ bên ngoài có thể resolve mà không cần VPN.

Theo [Central Publishing Requirements](https://central.sonatype.org/publish/requirements/), ngoài GAV còn cần `name`, `description`, `url`, `licenses`, `developers` và `scm`; việc một bản publish nội bộ chỉ có ba trường GAV và JAR đã được Nexus chấp nhận **chưa bảo đảm vượt qua validation của Central**.

### 6.3. Tệp đính kèm bắt buộc

Với thư viện `packaging=jar`, tập tin điển hình là:

```text
payment-client-1.0.0.pom
payment-client-1.0.0.jar
payment-client-1.0.0-sources.jar
payment-client-1.0.0-javadoc.jar
payment-client-1.0.0.pom.asc
payment-client-1.0.0.jar.asc
payment-client-1.0.0-sources.jar.asc
payment-client-1.0.0-javadoc.jar.asc
<các checksum bắt buộc cho từng file theo quy định>
```

Central yêu cầu **sources và Javadoc JAR cho project có packaging khác `pom`**. Tài liệu Central cho phép *placeholder JAR* trong một số trường hợp không thể cung cấp mã nguồn/Javadoc, nhưng đây là ngoại lệ để đáp ứng validation, **không phải** thực hành tốt nếu SDK công khai có thể tạo tài liệu thực. Chỉ dùng nếu phù hợp chính sách, lý do rõ ràng và nội dung không đánh lừa consumer.

Central cũng yêu cầu **detached GPG/PGP signatures `.asc`** cho tệp publish và checksum. Tài liệu Requirements nêu `.md5`/`.sha1` là checksum bắt buộc, `.sha256`/`.sha512` được hỗ trợ; **Central Publishing Maven Plugin có thể tự sinh checksums**. Lưu ý SHA-1/MD5 trong yêu cầu tương thích repository **không có nghĩa nên dùng chúng làm cơ sở bảo mật duy nhất**; CI vẫn nên lưu SHA-256 và thông tin provenance riêng.

**Ký số không tự phát sinh vì upload vào Nexus Hosted.** Key GPG, passphrase, owner và hoạt động ký phải được quản lý theo quy trình phát hành public; không commit private key hay passphrase vào POM/Git. Tham khảo [GPG for Central](https://central.sonatype.org/publish/requirements/gpg/).

## 7. Quy trình xuất bản qua Central Publisher Portal

Một quy trình hiện đại có các giai đoạn riêng biệt:

```mermaid
flowchart TD
    A["Publisher sở hữu verified namespace"] --> B["Build, test, tạo POM/JAR/sources/Javadoc"]
    B --> C["Ký GPG và kiểm tra metadata"]
    C --> D["Tạo bundle đúng Maven repository layout"]
    D --> E["Upload qua Central Portal/Plugin/API"]
    E --> F["Portal validate deployment"]
    F --> G{"Validation đạt?"}
    G -->|Không| H["FAILED: sửa bundle và upload deployment mới"]
    G -->|Có| I["VALIDATED"]
    I --> J{"autoPublish?"}
    J -->|Không| K["Người có quyền chọn Publish"]
    J -->|Có| L["Portal bắt đầu publishing"]
    K --> L
    L --> M["PUBLISHED trên Maven Central"]
    M --> N["Consumer kiểm thử tải public"]
```

Central Portal cung cấp các cách upload như **Central Publishing Maven Plugin**, **Publisher API** hoặc **bundle được tạo riêng**. Đây là các cách khác nhau để gửi nội dung cho **cùng một quy trình validation/publish**, không phải lời mời tùy ý PUT JAR vào URL download `repo1.maven.org`.

### 7.1. Các trạng thái cần phân biệt

| Trạng thái Portal | Ý nghĩa | CI có được xem là phát hành công khai hoàn tất? |
|---|---|---|
| `PENDING` | Bundle đã được nhận, chờ xử lý | **Không** |
| `VALIDATING` | Đang chạy các quy tắc kiểm tra | **Không** |
| `FAILED` | Bundle không đạt validation hoặc publishing lỗi | **Không**; đọc lỗi rồi sửa và upload lại |
| `VALIDATED` | Đã đạt kiểm tra, **chưa chắc đã public** | **Không**, nếu dùng manual publish |
| `PUBLISHING` | Portal đang đưa nội dung sang Central | **Chưa**; tiếp tục theo dõi |
| `PUBLISHED` | Portal xác nhận đã xuất bản tới Maven Central | Đạt bước phía publisher; vẫn nên smoke test tải public |

Đây là các trạng thái trong [Publisher API](https://central.sonatype.org/publish/publish-portal-api/) của Central Portal. **Không đánh đồng `mvn deploy` ra `BUILD SUCCESS` với `PUBLISHED`**. Với cấu hình upload/validate rồi chờ người duyệt, lệnh Maven có thể thành công trong khi artifact vẫn chưa phát hành công khai.

### 7.2. Manual publish và autoPublish

**Manual publish** phù hợp dự án phải có bước phê duyệt release note/pháp lý, kiểm thử bundle hoặc xem kết quả validation trước khi công khai. **Auto publish** phù hợp pipeline đã tự động hóa các gate bắt buộc; khi validation đạt, Portal tự thực hiện publish.

| Cấu hình | Khi validation đạt | Hành động tiếp theo |
|---|---|---|
| `autoPublish=false` (mặc định của plugin hiện hành) | Deployment dừng ở `VALIDATED` | Người có quyền chọn **Publish** trên Portal hoặc gọi API phù hợp |
| `autoPublish=true` | Portal tiếp tục publish | CI nên đợi `PUBLISHED` và kiểm thử public resolution |
| `autoPublish=true` và `waitUntil=published` | Maven plugin có thể chờ đến khi Portal xác nhận trạng thái published | Kiểm tra exit code, deployment ID và public URL |

`waitUntil=validated` là mặc định trong tài liệu plugin hiện hành. Nếu chỉ chờ validated, phần **manual approval** vẫn còn, hoặc nếu bật autoPublish, quá trình publish có thể chưa kết thúc khi lệnh trở về. Không tự coi timeout poll, lỗi mạng và validation failure là cùng một nguyên nhân.

## 8. Ví dụ cấu hình Maven Central Publishing Plugin

Tài liệu chính thức [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) hướng dẫn plugin **`org.sonatype.central:central-publishing-maven-plugin`**.

Ví dụ cấu hình đặt trong POM **của luồng xuất bản Central**:

```xml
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
        <waitUntil>validated</waitUntil>
      </configuration>
    </plugin>
  </plugins>
</build>
```

**`0.12.0`** là phiên bản công bố ngày **13/10/2026** trong release notes của plugin tại thời điểm biên soạn. Đây là cấu hình minh họa, không phải chỉ định nâng cấp mù quáng. Trước khi dùng, kiểm tra Maven version, plugin compatibility, chính sách artifact trust và tài liệu mới nhất. Plugin hiện công bố vấn đề tương thích riêng với Maven 4; không giả định mọi thế hệ Maven được hỗ trợ.

`<extensions>true</extensions>` cho phép plugin tích hợp vào vòng đời Maven `deploy` và chuẩn bị bundle cho Central. **Plugin không tự tạo đầy đủ mọi điều kiện bắt buộc**; source JAR, Javadoc JAR, POM metadata và chữ ký GPG vẫn phải được build/configure. Checksums có thể được plugin sinh tự động khi bundling.

### 8.1. Token Central trong Maven settings

Central Portal tạo một **user token** gồm token username và token password. Cấu hình server ID **`central`** khớp `publishingServerId`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USER}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Đây là **cú pháp đọc biến môi trường của Maven**, không phải chỗ đặt thông tin thật trong Git. Tổ chức nên cấp hai biến từ vault/CI secrets, giới hạn quyền đọc ở release job, đảm bảo password không xuất hiện trong `set -x`, command line, build logs, artifacts hoặc public build scan. Token Central **khác** username/password của Nexus Hosted nội bộ; không nên dùng chung hoặc sao chép token cho hai hệ thống.

Trong CI đã được duyệt, một lệnh như:

```bash
mvn -B -s ./ci-settings.xml clean deploy
```

có thể tạo bundle và upload qua plugin đã cấu hình. Đừng chạy lệnh thật khi chưa phê duyệt đích public; với `autoPublish=false`, ghi nhận **deployment ID** và tiếp tục bước review/Publish. Nếu dùng bản plugin mới có tùy chọn `skipUpload=true`, có thể **chỉ tạo bundle** để kiểm tra trước mà chưa upload, nhưng vẫn phải xem semantics tùy chọn của phiên bản được dùng.

### 8.2. Build và attach sources/Javadoc trước upload

Ví dụ cấu hình Maven plugin trong producer:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-source-plugin</artifactId>
  <version>3.4.0</version>
  <executions>
    <execution>
      <id>attach-sources</id>
      <phase>verify</phase>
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
      <id>attach-javadoc</id>
      <phase>verify</phase>
      <goals><goal>jar</goal></goals>
    </execution>
  </executions>
</plugin>
```

Hai đoạn `<plugin>` trên là **fragment để đặt trong `build/plugins`**, không phải POM độc lập. Đội ngũ cần thêm cấu hình **GPG signing** hợp lệ (ví dụ Maven GPG Plugin được tổ chức phê duyệt, gắn vào phase thích hợp), rồi xác minh tất cả file `.asc`. Không giả định Central Publishing Plugin tạo chữ ký thay cho nhà phát hành.

Ví dụ kiểm kê sau build:

```text
payment-client-1.0.0.pom
payment-client-1.0.0.jar
payment-client-1.0.0-sources.jar
payment-client-1.0.0-javadoc.jar
payment-client-1.0.0.pom.asc
payment-client-1.0.0.jar.asc
payment-client-1.0.0-sources.jar.asc
payment-client-1.0.0-javadoc.jar.asc
```

**Không hardcode passphrase/key** vào pom.xml. Sử dụng CI secret integration và key management được duyệt; giới hạn log, tăng cường quyền trên runner và xoay khóa khi xảy ra sự cố. Kiểm tra chữ ký trên **bytes của file thực tế** chứ không chỉ đếm extension `.asc`.

## 9. Bundle upload và Publisher API: không phải Nexus REST API

Với Maven Central, bundle có thể chứa các tệp đúng **Maven Repository Layout** trong ZIP:

```text
central-bundle.zip
└── com/
    └── acme/
        └── sdk/
            └── payment-client/
                └── 1.0.0/
                    ├── payment-client-1.0.0.pom
                    ├── payment-client-1.0.0.jar
                    ├── payment-client-1.0.0-sources.jar
                    ├── payment-client-1.0.0-javadoc.jar
                    ├── payment-client-1.0.0.pom.asc
                    ├── payment-client-1.0.0.jar.asc
                    ├── payment-client-1.0.0-sources.jar.asc
                    ├── payment-client-1.0.0-javadoc.jar.asc
                    └── ... checksum files ...
```

Nguồn tham khảo: [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/). **ZIP phải chứa cấu trúc bên trong chuẩn**; zip một thư mục `target/` với tên tệp ngẫu nhiên mà không theo Maven layout sẽ không tự biến thành release hợp lệ.

Các thành phần thường có trong Publisher API:

| Hành động | Ý nghĩa | Khác biệt với Nexus self-hosted |
|---|---|---|
| `upload` | Nhận bundle và tạo một deployment | Không phải PUT JAR qua `/repository/maven-releases/...` |
| `status` | Truy vấn trạng thái theo deployment ID | Không phải Search API liệt kê component trong Nexus |
| `publish` | Phát hành deployment đã `VALIDATED` | Không phải chuyển Group member hay bật Hosted |
| `drop` | Bỏ deployment chưa public theo quy trình hỗ trợ | Không phải xóa một phiên bản đã công khai trên Maven Central |

Tham khảo [Publisher API](https://central.sonatype.org/publish/publish-portal-api/) để lấy **HTTP method, URL, trường query và header token chính xác**. Không dùng endpoint `/service/rest/v1/components` hoặc `/service/rest/v1/search/assets` của Nexus nội bộ làm API public Central: chúng là API quản lý của **sản phẩm khác**.

Với API upload, thường cần truyền **Portal user token** dưới dạng header auth được quy định. Khi tự động hóa, dùng thư viện/secret management để tạo header mà không in giá trị trong log. Tránh ví dụ đặt Basic/Bearer token nguyên văn trong câu lệnh, nơi process list hay tracing có thể làm lộ nó.

### 9.1. Vì sao không cấu hình "Nexus Proxy → Maven Central" để publish ngược?

Maven Proxy của Nexus dùng để **fetch/cache từ upstream**, không phải kênh ghi ngược lên Maven Central. Maven Group tập hợp URL đọc. Cả hai loại kho này không giải quyết namespace verification, GPG signing hay Portal validation. Muốn publish công khai, phải kích hoạt **nhánh release Central** một cách rõ ràng.

### 9.2. OSSRH compatibility service và Gradle

**OSSRH đã ngừng hoạt động ngày 30/06/2025.** Central có một **OSSRH Staging API compatibility service** để hỗ trợ migration của một số công cụ cũ, nhưng đó là một **điểm đến/cơ chế tương thích của Portal**, không phải OSSRH cũ và không phải Nexus Hosted của tổ chức.

Đối với **Gradle**, tài liệu [Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) tại thời điểm biên soạn cho biết **chưa có plugin Gradle chính thức do Sonatype cung cấp cho Central Portal**. Có các lựa chọn cộng đồng, **JReleaser**, OSSRH compatibility service hoặc tự tạo/upload bundle; mỗi lựa chọn có cấu hình/giới hạn khác nhau, cần review kỹ. **Gradle `maven-publish` trỏ vào Nexus Hosted nội bộ không tự trở thành một Central publisher.**

Lưu ý khi chuyển từ hệ thống cũ: plugin `nexus-staging-maven-plugin` và hướng dẫn gọi `nexus-staging:release` được viết cho OSSRH/Nexus 2 legacy có thể không tương thích nguyên trạng với Portal. Phải dùng tài liệu migration hiện hành, user token mới và endpoint mới.

## 10. Phân biệt release với SNAPSHOT ở Central và Nexus

| Mục | Nexus Hosted riêng | Central Portal / Maven Central |
|---|---|---|
| `1.0.0` release | Có thể áp chính sách no-redeploy và retention riêng | Bản đã `PUBLISHED` được **coi là bất biến**, không tự sửa/xóa |
| `1.1.0-SNAPSHOT` | Có thể publish nhiều lần vào Hosted snapshots | Có dịch vụ snapshots riêng, **không cùng điều kiện release public** |
| Metadata | Nexus tạo/phục vụ metadata Maven tùy Hosted/Proxy | Snapshot metadata theo luồng snapshot của Portal |
| Cleanup | Do đội vận hành quyết định | Snapshot có retention riêng do Central quản lý |
| Kiểm thử trước public release | Hosted staging nội bộ, kiểm thử consumer | Portal có khả năng thử các validated deployment trước khi publish |

Trong [Central Portal SNAPSHOTs](https://central.sonatype.org/publish/publish-portal-snapshots/), phiên bản `-SNAPSHOT` không đi qua validation release tương tự bản final và có chính sách dọn sau thời gian nhất định (tài liệu hiện ghi **90 ngày**). Tính năng publish snapshot cần được **bật cho namespace**. Central Publishing Maven Plugin từ **0.7.0** có hỗ trợ snapshots, và có thể tôn trọng cấu hình `distributionManagement` cho snapshot riêng. **Đừng nhầm một snapshot nằm trong Nexus Hosted với snapshot đã được upload lên Central.**

**Nguyên tắc release version:** `1.0.0` đã public phải được xem là bất biến. Nếu sửa bug, tạo `1.0.1` hoặc phiên bản tiếp theo theo quy tắc version. Không xóa/tải lại `1.0.0` chỉ vì pipeline phát hiện thiếu file sau phát hành; xử lý qua cơ chế remediation được Central hỗ trợ nếu thuộc tình huống đặc biệt.

## 11. Tách hai pipeline ngay cả khi dùng chung codebase

Một mô hình CI/CD an toàn:

| Stage | Nội bộ | Công khai |
|---|---|---|
| Build/test | Build từ commit/tag đã xác minh; unit/integration tests | Tái sử dụng build artifact có kiểm soát hoặc rebuild tái lập |
| Chuẩn bị artifact | POM/JAR và tệp theo policy doanh nghiệp | POM public metadata, sources, Javadoc, signatures và checksums theo Central |
| Kiểm tra bảo mật/pháp lý | SAST/SCA, dependency license và secrets theo dữ liệu nội bộ | **Kiểm tra được phép công khai** source/Javadoc, license, dependency, API |
| Đích upload | Nexus Maven Hosted nội bộ | Central Portal qua Maven plugin/API/bundle |
| Credentials | Nexus service account chỉ có quyền Hosted | Portal token đúng namespace, phạm vi release |
| Quy trình duyệt | Change approval và release gate của tổ chức | Central validation và manual/auto publish theo policy |
| Xác minh | Search/Get Hosted + Maven consumer qua Group | `PUBLISHED` và Maven consumer tải từ public Central URL |
| Giữ dữ liệu | Cleanup/retention/backup của Nexus | Chính sách lưu trữ công khai và bất biến của Central |

**Tách bí mật:** hạn chế Central token và GPG private key cho job release công khai với branch/tag protection, manual approval khi cần, runner cô lập và quyền tài khoản thấp nhất có thể. Không cấp Central token cho job của mọi pull request hay đặt cùng secret với Nexus service account.

### 11.1. Luồng đề xuất cho một SDK có cả internal và public release

1. **Build candidate:** tạo binary từ commit/tag, ghi SHA-256 và build provenance; chạy test.
2. **Internal publish:** đưa candidate vào Nexus Hosted staging/internal; consumer và QA tải qua Group.
3. **Public readiness review:** kiểm tra namespace verified, metadata public, license, sources/Javadoc và chữ ký; rà soát không lộ API/secret.
4. **Central bundle:** xây bundle bằng công cụ được hỗ trợ và upload với Portal token.
5. **Validation:** xử lý `FAILED` nếu có; chỉ công khai khi đạt `VALIDATED` và được phê duyệt.
6. **Publish:** manual/auto publish; ghi **deployment ID** và trạng thái cuối.
7. **Public verification:** kiểm tra URL ở Maven Central bằng client không dùng secret Nexus.
8. **Bàn giao:** lưu GAV, SHA-256, CI build ID, release note, version phát hành, approvals.

**Cân nhắc nhất quán byte:** nếu quy trình Central build lại từ source thay vì dùng chính artifact đã QA trên Nexus, checksum có thể khác do build không reproducible. Nên dùng một **artifact manifest có checksum**, xác định chính xác những binary nào đã qua kiểm thử và binary nào đi vào Central bundle. Không gắn cùng version công khai cho hai binary khác nội dung mà chưa có quyết định rõ ràng về nguồn chân lý.

### 11.2. Rủi ro khi dùng chung tên GAV trên hai kho

Giả sử `com.acme.sdk:payment-client:1.0.0` tồn tại ở Nexus Hosted và Maven Central nhưng checksum JAR khác nhau. Một consumer dùng Group có Hosted và Proxy Central có thể tải phiên bản không giống consumer trực tiếp Central, tùy Group member order/cache. Đây là lỗi **provenance và khả năng tái lập**, không phải lỗi do thiếu dependency.

Nếu cùng GAV phải hiện diện ở hai nơi, tốt nhất **giữ cùng bytes và kiểm tra checksum**; nếu không có thể cần đổi version/namespace hoặc kiến trúc nguồn đọc. Thiết lập Group member order, quyền publish và release immutability; theo dõi rủi ro **dependency confusion** trong cấu hình proxy và nội bộ.

## 12. Xác nhận release thực sự có trên Maven Central

Sau khi Portal báo `PUBLISHED`, kiểm tra bằng **đường công khai**:

```text
https://repo.maven.apache.org/maven2/com/acme/sdk/payment-client/1.0.0/payment-client-1.0.0.pom
```

Đường trên là **ví dụ**; chỉ trả `200` khi release tương ứng đã được phát hành. Không kiểm tra qua Nexus Group trước trong bước chứng minh public, vì Group có thể trả bản nội bộ trước cả khi Central publish.

Với URL thực tế đã biết, có thể chạy:

```bash
CENTRAL_POM='https://repo.maven.apache.org/maven2/com/acme/sdk/payment-client/1.0.0/payment-client-1.0.0.pom'
curl --fail --location --silent --show-error \
  --output payment-client-1.0.0.pom \
  --write-out 'HTTP=%{http_code}\n' \
  "$CENTRAL_POM"
```

Nếu bản release được công bố, thử consumer Maven **với local repository mới** và cấu hình nguồn Central công khai, không vô tình dùng Nexus internal mirror. Khi cache/CDN/index chưa cập nhật tức thì, cần phân biệt độ trễ lan truyền với validation failure bằng cách đối chiếu **Portal status** và URL trực tiếp. Không phỏng đoán mốc thời gian tuyệt đối khi chưa có bằng chứng.

**Kiểm thử tốt hơn `curl -I`:** thực hiện GET file `.pom`, `.jar`, `-sources.jar` và `-javadoc.jar`, đối chiếu checksum với manifest đã duyệt. Kiểm tra dependency graph nếu public POM tham chiếu parent/dependency private không truy cập được.

## 13. Những sai lầm điển hình và cách chẩn đoán

| Hiện tượng | Suy luận sai | Cách kiểm tra hoặc khắc phục |
|---|---|---|
| `mvn deploy` tới `maven-releases` thành công | “Đã lên Maven Central” | Xem `distributionManagement`, URL Hosted và **Portal deployment ID/status** |
| Có `com.acme.sdk` trong Nexus Hosted | “Đã sở hữu namespace Central” | Kiểm tra `verified namespace` trong Central Portal |
| Maven Central trả `404` | “Nexus Proxy chưa đồng bộ” | Kiểm tra có **Central release PUBLISHED** không, GAV/path đúng không; đừng dùng Group làm bằng chứng |
| Portal báo `VALIDATED` | “Library đã công khai” | Cần manual Publish nếu `autoPublish=false`; theo dõi đến `PUBLISHED` |
| Central validation thiếu metadata | “JAR build sai” | Xem POM `name/description/url/licenses/developers/scm` và namespace |
| Central báo thiếu `sources.jar` hoặc `javadoc.jar` | “Nexus đã xóa attached artifact” | Kiểm tra Maven Source/Javadoc Plugin **trước** Portal upload, và bundle nội dung |
| Central báo chữ ký thiếu/sai | “Thêm checksum là được” | Kiểm tra GPG `.asc` trên đúng bytes, key và signing phase |
| Bundle upload thành công nhưng `FAILED` | “Network ổn là release xong” | Đọc **validation results**, sửa bundle, upload deployment mới |
| Central từ chối version đã publish | “Có thể bật redeploy như Nexus” | Release Central **bất biến**; tăng version hoặc đi theo quy trình remediation |
| Plugin `nexus-staging` cũ không chạy | “OSSRH lỗi tạm thời” | OSSRH đã sunset; chuyển Central Publishing Maven Plugin/Portal/compatibility service đúng docs |
| Gradle `maven-publish` đã gửi Nexus Hosted | “Tương đương Central Portal” | Thiết kế publish Central riêng (bundle/API/JReleaser/compatibility) |
| Source/Javadoc bundle chứa API private | “Có ký GPG thì công khai an toàn” | Signature bảo vệ integrity, **không** là review nội dung/pháp lý |
| Consumer nội bộ thấy đúng GAV, consumer ngoài thấy bản khác | “Central cache chưa kịp” | Đối chiếu SHA-256 Hosted vs Central và Group member order |
| Public POM truy cập được nhưng Maven resolve lỗi | “Central lưu sai JAR” | Kiểm tra parent/BOM/dependency public accessibility và tọa độ |
| Central publisher dùng token Nexus nội bộ | “Cùng Sonatype nên dùng được” | Hai hệ thống auth khác nhau; cấp Portal user token riêng |
| Release bị giới hạn/quota | “Publish bị hỏng plugin” | Kiểm tra **Usage Center**, publisher tier, quota và policy hiện hành |

### Phân loại lỗi theo bước của workflow

**Trước upload:** thiếu namespace/role, POM metadata, source/Javadoc, chữ ký hoặc điều khoản phát hành. **Trong upload:** credential/HTTP/network/bundle size/layout sai. **Trong validation:** bundle không đạt yêu cầu Central. **Trong publish:** chưa có manual approval, quota hoặc trạng thái `PUBLISHING` chưa xong. **Sau publish:** trễ lan truyền, URL/GAV sai, public POM dependency không thể resolve.

Ghi log chứa **release tag, CI job ID, GAV, namespace, deployment ID, trạng thái Portal, validation result, thời điểm và SHA-256**, không chứa token, GPG private key/passphrase hoặc header `Authorization`. Với Maven Central public, deployment ID thuộc Portal; với Nexus nội bộ, tên repository và component ID là dữ liệu quản trị khác.

## 14. Chọn một nguồn chân lý và xây release gate

Trước khi publish công khai, nên định nghĩa rõ **nguồn chân lý của release candidate**:

- **Nguồn mã:** Git commit/tag được duyệt và không thay đổi trong quá trình phát hành.
- **Artifact:** bundle/binary được tạo bởi CI tin cậy, có checksum SHA-256 lưu trước upload.
- **Metadata:** GAV, packaging, dependencies, license/SCM và mô tả public đã được review.
- **Quyền:** ai có quyền publish Nexus nội bộ và ai có quyền submit/Publish Portal, không dùng cùng token.
- **Trạng thái:** Nexus Hosted `uploaded` và Central Portal `PUBLISHED` là **hai kết quả độc lập**.

### Ma trận gate

| Gate | Trước internal publish | Trước Central upload | Trước Central Publish | Sau public release |
|---|:---:|:---:|:---:|:---:|
| Build/test thành công | ✓ | ✓ | Kiểm tra cùng candidate | Consumer smoke test |
| GAV và checksum nhất quán | ✓ | ✓ | ✓ | Đối chiếu Central |
| Quyền Nexus Hosted | ✓ | Không quyết định | Không quyết định | Không quyết định |
| Namespace Central verified | Không bắt buộc | **✓** | ✓ | Theo dõi quyền dài hạn |
| License/SCM/developers public | Theo policy nội bộ | **✓** | ✓ | Kiểm tra POM public |
| Sources/Javadoc và signatures | Theo policy nội bộ | **✓** | ✓ | Kiểm tra asset public |
| CI token/GPG key được bảo vệ | ✓ | **✓** | ✓ | Audit/rotation |
| Đã đạt Central validation | Chưa áp dụng | Sau upload | **✓** | Lưu record |
| Legal/security release approval | Theo tổ chức | ✓ | **✓** | Lưu bằng chứng |
| Status `PUBLISHED` | Chưa áp dụng | Chưa áp dụng | Sau Publish | **✓** |

**Manual publish** không làm pipeline kém tự động; nó là một cổng quyết định chủ ý. Dự án có thể bật `autoPublish` sau khi tất cả kiểm soát nội bộ, signing và review được tự động hóa. Với thư viện được sử dụng rộng rãi, xác nhận **PUBLISHED** là tiêu chí kết thúc tốt hơn **BUILD SUCCESS** của riêng bước upload.

## 15. Thực hành tình huống: thư viện đã ở Nexus nhưng chưa xuất hiện trên Central

**Bối cảnh:** tổ chức có SDK `com.acme.sdk:payment-client:1.0.0`. Jenkins đã chạy `mvn deploy` thành công và nhân viên công ty tải được thư viện qua:

```text
https://nexus.example.internal/repository/maven-public/
```

Nhưng consumer bên ngoài dùng Maven Central mặc định không tải được:

```text
com.acme.sdk:payment-client:1.0.0
```

Trong Jenkins, `distributionManagement` trỏ tới `maven-releases` nội bộ; artifact có POM và JAR, nhưng chưa phát hành sources/Javadoc hay chữ ký. Đội phát triển kết luận: “Chỉ cần mở quyền anonymous trên Nexus hoặc thêm Maven Central Proxy vào Group là người ngoài sẽ tải được”.

### Nhiệm vụ A — bác bỏ hiểu lầm

1. Giải thích vì sao mở anonymous trên Nexus **không biến artifact thành Maven Central release**.
2. Giải thích tại sao thêm Proxy Central vào Group chỉ hỗ trợ **đọc từ Central**, không publish ngược.
3. Tách hai luồng **`internal publish`** và **`public Central publish`**, ghi rõ endpoint, credential và điều kiện thành công.
4. Xác định những bằng chứng chứng minh thư viện có tồn tại trong Nexus nhưng **chưa chắc** nằm ở Maven Central.

### Nhiệm vụ B — lập danh sách điều kiện public release

Hoàn thành bảng kiểm:

| Điều kiện | Dữ liệu cần xác minh | Trạng thái ví dụ |
|---|---|---|
| Tổ chức đã quyết định SDK được công bố | Release approval, license và phân loại thông tin | Chưa xác minh |
| Namespace `com.acme.sdk` | Đã registered và verified trên Portal | Chưa xác minh |
| Portal publisher access | Có quyền và user token an toàn | Chưa cấu hình |
| POM public | GAV, name, description, URL, license, developers, SCM | Thiếu thông tin |
| Sources/Javadoc | Được producer tạo và attach | Thiếu |
| Chữ ký GPG | `.asc` cho file cần publish | Thiếu |
| Bundle/layout và checksum | Đúng Maven layout, hợp lệ | Chưa tạo |
| Validation | `VALIDATED`, không còn lỗi | Chưa thực hiện |
| Publish | `PUBLISHED` | Chưa thực hiện |
| Public smoke test | Maven resolve từ Central, SHA-256 đúng | Chưa thực hiện |

### Nhiệm vụ C — thiết kế hai pipeline

**Pipeline nội bộ:** compile/test → package → publish Maven Hosted → kiểm tra checksum/role → consumer qua Nexus Group → retention/backup.

**Pipeline công khai:** kiểm tra tag/approval → namespace/token/publisher tier → metadata + sources/Javadoc + signatures → tạo/upload Central bundle → validation → Publish → xác minh URL Central.

Hãy mô tả cách **khóa release tag** và **lưu checksum** để đảm bảo hai pipeline không vô tình phát hành hai binary khác nhau dưới cùng GAV.

### Nhiệm vụ D — diễn giải trạng thái

Giả sử sau `mvn deploy` plugin Central ghi:

```text
Uploaded bundle successfully.
Deployment validated.
Manual publishing required.
BUILD SUCCESS
```

1. Trạng thái cuối cùng nhiều khả năng là gì? (**`VALIDATED`**)
2. Đã xem là public release chưa? (**Chưa**)
3. Ai/phương thức nào có thể tiếp tục? (Publisher được ủy quyền **Publish** trên Portal/API)
4. Bằng chứng cần có trước khi đóng ticket release? (`PUBLISHED`, GAV, deployment ID, public download test)

### Gợi ý đáp án

- Nexus Hosted và Maven Central không tự đồng bộ. Nếu chỉ có internal deploy, consumer ngoài không thể tải bằng URL Central.
- Cần **quyền namespace**, **public metadata**, **sources/Javadoc**, **GPG signatures** và **validation/publish** phù hợp.
- Internal Nexus token không thể thay Portal token; phải tách người chịu trách nhiệm và secret.
- `BUILD SUCCESS` ở bước upload/validate chưa đủ, nhất là khi `autoPublish=false`.
- Khi release đã công khai, không ghi đè `1.0.0`; sửa lỗi bằng bản version mới hoặc quy trình remediation được phê duyệt.

**Tiêu chí đạt:** nhóm xác định chính xác **đang thiếu bước nào**, không mở anonymous rộng để “sửa” vấn đề public release, đồng thời đề xuất workflow có gate, xác thực và bằng chứng hoàn tất.

## 16. Mẫu biên bản quyết định publish

| Trường | Giá trị cần ghi |
|---|---|
| Product/đối tượng phát hành | SDK hoặc library được tổ chức cho phép công bố |
| GAV/packaging | `com.acme.sdk:payment-client:1.0.0` / `jar` |
| CI build/tag/commit | Build ID, tag đã bảo vệ, Git SHA |
| Quyết định target | Internal only / Central public / Both |
| Nexus Hosted | Tên repo, quyền publish, URL kiểm thử nội bộ |
| Nexus Group | Endpoint consumer nội bộ, members và role |
| Central organization/namespace | Tên organization, namespace đã verified |
| Central publisher token | Secret reference ID, người quản lý; **không ghi token** |
| Publisher tier/quota | Đã kiểm tra Usage Center và điều khoản áp dụng |
| POM public review | License, URL, developers, SCM, dependencies |
| Attached assets/signing | JAR, POM, sources, Javadoc, signatures và checksums |
| Build artifact hashes | SHA-256 của artifact đã QA và bundle đi Central |
| Portal deployment ID | ID trả về sau upload |
| Portal trạng thái | VALIDATED / PUBLISHING / PUBLISHED / FAILED |
| Phê duyệt manual | Người phê duyệt, thời điểm, ticket |
| Public smoke test | URL Central trực tiếp, mã HTTP, checksum/consumer |
| Kết luận | PASS / BLOCKED / NEEDS_VERIFICATION |

### Checklist trước khi công bố Maven Central

- [ ] Xác nhận sản phẩm được phép phân phối công khai; không public artifact private chỉ để giải quyết lỗi dependency.
- [ ] Hiểu Nexus Hosted nội bộ, Nexus Proxy/Group và Central Portal là các vai trò khác nhau.
- [ ] Có namespace đã verified và publisher có quyền; GAV đúng namespace.
- [ ] Đã xem điều khoản, tier/quota, yêu cầu thương mại hiện hành với organization.
- [ ] POM chứa đầy đủ metadata, license, developers, SCM, URL và dependency graph có thể truy cập từ bên ngoài.
- [ ] Có POM/JAR và sources/Javadoc theo yêu cầu packaging; không lộ tài liệu nhạy cảm.
- [ ] Có GPG/PGP chữ ký phù hợp, checksum và lưu release manifest độc lập.
- [ ] Chỉ sử dụng Portal user token trong public release job; Nexus credentials để riêng.
- [ ] Dùng Central Publishing Maven Plugin/Portal Publisher API/bundle được hỗ trợ, không upload vào URL download.
- [ ] Đã hiểu `VALIDATED` khác `PUBLISHED` và chính sách manual/auto publish.
- [ ] Đã giữ build provenance, GAV/version bất biến và checksum đúng candidate.
- [ ] Sau publish, tải bằng URL Central **trực tiếp**, không dùng Nexus Group làm bằng chứng public.
- [ ] Đã lưu deployment ID, status, public test, approval và release notes.
- [ ] Có phương án phát hành version sửa lỗi thay vì cố ghi đè một release public.

## 17. Tài liệu chính thức để theo dõi thay đổi

Nguồn về Maven Central và Publisher Portal:

1. [Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/): tài khoản, organization và yêu cầu đăng ký.
2. [Register a Namespace](https://central.sonatype.org/register/namespace/): lựa chọn và xác minh namespace; khác việc tạo kho Maven nội bộ.
3. [Central Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, GPG signatures và checksum.
4. [Publishing with Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `central-publishing-maven-plugin`, user token, `autoPublish`, `waitUntil` và release notes.
5. [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, manual publish, trạng thái và quá trình đồng bộ.
6. [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, publish/drop và các endpoint được hỗ trợ.
7. [Upload a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven repository layout bên trong bundle và yêu cầu archive.
8. [Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): các lựa chọn tích hợp Gradle/JReleaser/compatibility service.
9. [Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): snapshot riêng của Portal và retention.
10. [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/): ngày ngừng OSSRH và đường migration.
11. [Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/): publisher tier, hạn mức và điều khoản thương mại hiện hành.

Nguồn về quản trị Nexus và Maven:

12. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group và vai trò trong doanh nghiệp.
13. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/release/snapshot và cách quản lý.
14. [Apache Maven — Distribution Management](https://maven.apache.org/pom.html#distribution-management): `distributionManagement` và khác biệt của repository/snapshotRepository.

**Ghi nhớ:** **Publish thành công vào Nexus Maven Hosted nội bộ không đồng nghĩa đã publish lên Maven Central.** Maven Central yêu cầu publisher/namespace riêng, bundle đạt metadata và signing requirements, upload qua Central Portal và trạng thái cuối **`PUBLISHED`**. Tách rõ hai pipeline, hai bộ credential, các gate bảo mật/pháp lý và bằng chứng kiểm tra public URL sẽ giúp tổ chức phân phối artifact đúng đối tượng, tránh rò rỉ mã nội bộ và duy trì khả năng truy vết khi phát hành.
