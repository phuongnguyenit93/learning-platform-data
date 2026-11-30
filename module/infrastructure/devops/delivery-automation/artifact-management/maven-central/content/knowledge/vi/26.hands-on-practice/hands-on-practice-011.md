# Bài tập xử lý lỗi: phân tích tình huống token sai, phiên bản trùng hoặc thiếu artifact

## 1. Mục tiêu thực hành

Trong bài lab này, bạn đóng vai trò maintainer phụ trách một thư viện JVM phát hành qua Maven Central. CI đã gặp ba sự cố khác nhau:

1. Token Portal sai hoặc không được Maven/CI nạp đúng.
2. Pipeline cố publish lại một GAV/version đã tồn tại.
3. Deployment bundle thiếu artifact hoặc sidecar bắt buộc.

Nhiệm vụ của bạn là đọc log, xác định bước thất bại, thu thập bằng chứng, chọn cách sửa và đề xuất bước kiểm chứng sau sửa. Mỗi tình huống có dữ liệu mô phỏng để bạn có thể thực hành mà không cần upload hay publish một release thật.

Sau khi hoàn thành, bạn có thể:

- Phân biệt lỗi xác thực token với lỗi quyền namespace và lỗi republish artifact.
- Kiểm tra đúng Portal user token, Maven settings.xml và publishingServerId.
- Xác định version đã tồn tại và xử lý theo nguyên tắc bất biến của Maven Central.
- Đối chiếu deployment bundle với danh sách file cần publish.
- Tạo sources/Javadoc, chữ ký GPG và checksum cho một thư viện JAR.
- Chạy quy trình kiểm tra bundle local trước khi quyết định upload.

~~~mermaid
flowchart TD
    A["Đọc log và xác định checkpoint"] --> B{"Dấu hiệu lỗi?"}
    B -->|401 / Unauthorized| C["Kiểm tra User Token và Maven settings"]
    B -->|403 / Artifact updating| D["Kiểm tra GAV/version đã publish"]
    B -->|Validation missing file| E["Đối chiếu bundle và sidecar"]
    C --> F["Sửa credential hoặc quyền account"]
    D --> G["Chọn version mới, không ghi đè release"]
    E --> H["Tạo artifact/signature/checksum còn thiếu"]
    F --> I["Kiểm tra lại bằng chứng"]
    G --> I
    H --> I
    I --> J["Chỉ tiếp tục release sau review"]
~~~

## 2. Bối cảnh và dữ liệu dùng chung

Bạn đang phát hành thư viện ví dụ:

| Thuộc tính | Giá trị |
| --- | --- |
| groupId | `com.acme.training` |
| artifactId | `slugify-core` |
| version ban đầu | `1.2.0` |
| packaging | `jar` |
| Java package | `io.acme.slug` |
| JDK | 17 |
| Maven | 3.9.x |
| Central Publishing Maven Plugin | 0.12.0 |
| Publishing type | USER_MANAGED |

Tọa độ GAV:

~~~text
com.acme.training:slugify-core:1.2.0
~~~

Tên miền và namespace trong bài chỉ là dữ liệu giả lập. Không dùng chúng để đăng ký namespace hoặc publish artifact thật.

Một release JAR bình thường cần có POM, JAR chính, sources JAR và Javadoc JAR. Mỗi file nội dung cần checksum .md5 và .sha1, cùng chữ ký GPG/PGP .asc. Checksum .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc. Chữ ký và checksum là các file sidecar khác nhau; file .asc không cần checksum, còn file checksum không cần chữ ký.

Central Publishing Maven Plugin tạo checksum cho các file trong bundle theo cấu hình, mặc định là all. Plugin không tự tạo sources/Javadoc JAR, không tự ký GPG và không thay thế metadata bắt buộc trong POM. Các phần đó phải được build project chuẩn bị trước. Với packaging pom như BOM hoặc parent POM, không yêu cầu JAR sources/Javadoc.

Tài liệu chính thức:

- Sonatype — [Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- Sonatype — [Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/)
- Sonatype — [Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 3. Quy tắc an toàn cho bài lab

Bài lab này dùng log và dữ liệu mô phỏng. Không upload bundle lên Portal trong lúc luyện tập.

- Không đưa token thật, mật khẩu, PGP private key hoặc passphrase vào file bài tập, Git, command history hay log.
- Không dùng tài khoản Portal thật để thử credential sai nhiều lần.
- Không bật shell tracing hoặc Maven debug -X khi đang xử lý credential.
- Không thử ghi đè GAV/version đã publish.
- Dùng skipUpload=true để tạo bundle local và kiểm tra nội dung mà không gửi bundle lên Central.
- Nếu thực hành với tài khoản thật trong môi trường công việc, chỉ dùng token được cấp cho publisher và tuân theo quy trình phê duyệt của tổ chức.

## 4. Tình huống 1 — Token sai hoặc Maven không nạp được credential

### 4.1. Bối cảnh

CI chạy lệnh phát hành:

~~~bash
mvn --batch-mode --no-transfer-progress clean deploy
~~~

Job thất bại trước khi tạo được deployment ID. Log mô phỏng:

~~~text
[INFO] --- central-publishing-maven-plugin:0.12.0:publish
[INFO] Using Central baseUrl: https://central.sonatype.com
[INFO] Using credentials from server id central in settings.xml
[INFO] Uploading central-bundle.zip
[ERROR] HTTP 401 Unauthorized
[ERROR] Authentication failed for Central Publisher Portal
[ERROR] BUILD FAILURE
~~~

Trong một lần chạy khác, log cho thấy:

~~~text
[INFO] Using credentials from server id central in settings.xml
[ERROR] Could not authenticate request
[ERROR] No valid user token was accepted
~~~

Đây là log minh họa cho lỗi xác thực. Trong môi trường thật, nội dung và HTTP status có thể khác theo client/API path.

### 4.2. Nhiệm vụ

1. Xác định lỗi xảy ra ở bước build, tạo bundle, upload hay validation.
2. Liệt kê ít nhất bốn nguyên nhân có thể làm token không hợp lệ.
3. Kiểm tra quan hệ giữa publishingServerId trong POM và id trong settings.xml.
4. Phân biệt credential dùng cho Maven plugin với header dùng khi gọi Publisher API.
5. Đề xuất cách thay token an toàn mà không đưa secret vào repository.
6. Viết lại checklist kiểm tra trước khi chạy lại job.

### 4.3. Dữ liệu cấu hình cần kiểm tra

Plugin trong POM:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
  </configuration>
</plugin>
~~~

Maven settings.xml:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
~~~

Các chuỗi PORTAL_TOKEN_USERNAME và PORTAL_TOKEN_PASSWORD là placeholder. Trong môi trường thật, thay bằng username/password được tạo từ **Portal User Token**. Không dùng password đăng nhập Central Portal.

### 4.4. Quy trình điều tra

**Bước 1 — Kiểm tra server ID**

Giá trị publishingServerId phải trùng chính xác với id trong phần servers của file Maven settings đang được job sử dụng.

| POM | settings.xml | Kết quả cần hiểu |
| --- | --- | --- |
| central | central | Khớp |
| central | central-release | Không khớp; Maven có thể không tìm được credential cho server ID |
| central-release | central-release | Khớp nếu POM thực sự dùng central-release |

Nếu CI truyền file settings riêng bằng -s, hãy kiểm tra đúng file đó thay vì chỉ đọc ~/.m2/settings.xml trên máy phát triển.

**Bước 2 — Kiểm tra nguồn credential**

Portal yêu cầu dùng User Token để publish. Kiểm tra token được tạo từ trang User Tokens của Central Publisher Portal:

1. Đăng nhập đúng account publisher.
2. Mở trang User Tokens.
3. Kiểm tra token còn trong thời hạn sử dụng theo cấu hình đã tạo.
4. Nếu token cũ bị mất, hết hạn hoặc bị thu hồi, tạo token mới.
5. Cập nhật đồng thời secret trong CI và cấu hình local cần thiết.

Token chỉ hiển thị khi được tạo; sau khi đóng hộp thoại, Portal không cho xem lại credential cũ. Nếu không lưu được token, hãy tạo token thay thế thay vì đoán lại giá trị.

**Bước 3 — Phân biệt cách dùng trong Maven và API**

Với Maven plugin, cấu hình hai giá trị token riêng trong settings.xml:

- username: token username.
- password: token password.

Với Publisher API, tài liệu Sonatype dùng header:

~~~text
Authorization: Bearer <base64(username:password)>
~~~

Ví dụ lệnh tạo giá trị header từ hai biến môi trường:

~~~bash
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\n')"
~~~

Không in AUTH_B64 hoặc hai biến credential ra log. Không nhầm Base64 với mã hóa bảo mật; đây chỉ là cách biểu diễn credential theo định dạng API yêu cầu.

**Bước 4 — Kiểm tra quyền và namespace nếu credential đã đúng**

Nếu token hợp lệ nhưng Portal từ chối quyền, kiểm tra:

- Account đã đăng nhập có đúng account được cấp namespace không?
- Namespace của groupId đã Verified chưa?
- User có publisher permission trên namespace/organization không?
- CI có đang dùng token của account khác không?

Không sửa GAV để né lỗi xác thực khi nguyên nhân thực tế là account hoặc quyền publisher.

**Bước 5 — Chạy lại có kiểm soát**

Sau khi cập nhật token và server ID:

- Chạy lại một job xác thực/publish đã được phê duyệt.
- Theo dõi log nhưng không bật debug có thể làm lộ thông tin nhạy cảm.
- Nếu upload trước đó có kết quả không xác định, kiểm tra Portal Deployments trước khi gửi upload lại.
- Ghi lại tên secret/version của token đã thay thế, không ghi giá trị token.

### 4.5. Kết luận tình huống 1

**Kết quả mong đợi**

Nguyên nhân thường gặp gồm:

- Dùng password đăng nhập Portal thay cho User Token.
- Token đã hết hạn, bị thu hồi hoặc copy sai.
- POM dùng publishingServerId khác server id trong Maven settings.
- CI nạp nhầm file settings hoặc secret chưa được truyền vào job.
- Token thuộc account không có quyền publisher trên namespace.

Sau khi sửa, job phải dùng đúng User Token và đúng server ID. Nếu credential hợp lệ nhưng quyền namespace không đủ, xử lý quyền account/organization; không tiếp tục thay token ngẫu nhiên.

## 5. Tình huống 2 — Publish lại version đã tồn tại

### 5.1. Bối cảnh

Release com.acme.training:slugify-core:1.2.0 đã được publish thành công. Một maintainer sửa lại JAR nhưng quên tăng version. CI chạy lại với GAV cũ.

Log mô phỏng theo dạng lỗi republish mà Sonatype đã mô tả:

~~~text
[ERROR] 403 - Forbidden
[ERROR] Artifact updating:
RepositoryWritePolicy does not allow updating artifact
/com/acme/training/slugify-core/1.2.0/
slugify-core-1.2.0.jar
[ERROR] BUILD FAILURE
~~~

Một Portal deployment khác có thể báo lỗi validation hoặc thông báo rằng component đã tồn tại. Không phải mọi lỗi HTTP 403 đều có cùng nguyên nhân; cần đọc response body, deployment state và kiểm tra xem GAV/version đã được publish hay chưa.

### 5.2. Nhiệm vụ

1. Xác định GAV/version đang bị publish lại.
2. Tìm bằng chứng version đó đã tồn tại.
3. Giải thích vì sao không thể ghi đè JAR/POM của version đã public.
4. Chọn version mới phù hợp với loại thay đổi.
5. Kiểm tra các module/BOM có cần cập nhật version không.
6. Viết quy trình ngăn CI phát hành trùng version trong lần release tiếp theo.

### 5.3. Dữ liệu cần đối chiếu

Release manifest cũ:

~~~yaml
groupId: com.acme.training
artifactId: slugify-core
version: 1.2.0
releaseTag: v1.2.0
status: PUBLISHED
~~~

POM trong lần chạy mới:

~~~xml
<groupId>com.acme.training</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

Thay đổi source code: sửa lỗi xử lý Unicode, giữ nguyên API công khai.

### 5.4. Quy trình điều tra

**Bước 1 — Xác nhận tọa độ thực tế**

Kiểm tra POM và effective POM:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Với multi-module build, kiểm tra version của từng module. Một module có thể kế thừa version từ parent hoặc property; đừng chỉ đọc POM ở root.

**Bước 2 — Xác nhận version đã public**

Dùng Central Portal và đường dẫn repository theo GAV. Với tọa độ ví dụ:

~~~text
https://repo.maven.apache.org/maven2/com/acme/training/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

Có thể kiểm tra bằng trình duyệt hoặc lệnh HTTP HEAD:

~~~bash
curl --head --fail \
  https://repo.maven.apache.org/maven2/com/acme/training/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

Đường dẫn và phản hồi trong lab là minh họa. Search index có thể cập nhật chậm; nếu chưa tìm thấy trong Search, kiểm tra trực tiếp repository path và lịch sử deployment trước khi kết luận version chưa tồn tại.

**Bước 3 — Phân biệt duplicate version với lỗi token**

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| HTTP 401 hoặc thông báo Unauthorized | Kiểm tra User Token và credential loading |
| HTTP 403 kèm thông báo artifact updating/republish | Kiểm tra GAV/version đã tồn tại |
| HTTP 403 nhưng không có thông báo duplicate | Kiểm tra namespace, account permission và response body |
| Deployment FAILED với errors | Mở Validation Results và đọc lỗi từng component |
| Deployment PUBLISHED | Release đã công khai; không upload lại cùng GAV/version |

Sonatype có tài liệu FAQ về lỗi 403 Forbidden khi cố cập nhật artifact đã tồn tại. Lỗi này không nên được xử lý bằng cách thay token liên tục nếu response chỉ ra nguyên nhân là republish.

**Bước 4 — Chọn version sửa**

Vì thay đổi chỉ sửa bug và giữ tương thích API, version tiếp theo theo Semantic Versioning là:

~~~text
com.acme.training:slugify-core:1.2.1
~~~

POM mới:

~~~xml
<groupId>com.acme.training</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.1</version>
~~~

Nếu thay đổi thêm chức năng tương thích ngược, có thể cân nhắc minor version. Nếu breaking API, cần major version theo versioning policy của dự án.

**Bước 5 — Kiểm tra multi-module và BOM**

Nếu release có:

~~~text
platform-bom: 4.2.0
platform-core: 4.2.0
platform-json: 4.2.0
~~~

và bản sửa cần cập nhật core, BOM mới có thể quản lý:

~~~text
platform-bom: 4.2.1
platform-core: 4.2.1
platform-json: 4.2.0
~~~

Các version minh họa. Không bắt buộc tăng version mọi module nếu module không đổi và release policy cho phép tái sử dụng component đã publish. Tuy nhiên, BOM mới phải tham chiếu chính xác các version thực sự tồn tại.

Nếu Maven reactor chứa nhiều module đã publish trước đó và chỉ một module có version mới, Central Publishing Maven Plugin có tùy chọn ignorePublishedComponents để bỏ qua component đã publish trong bundle. Đây là lựa chọn cho multi-module release có chủ đích; nó không cho phép ghi đè version cũ. Luôn kiểm tra nội dung bundle sau khi bật tùy chọn.

Ví dụ:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <ignorePublishedComponents>true</ignorePublishedComponents>
</configuration>
~~~

### 5.5. Kết luận tình huống 2

**Kết quả mong đợi**

- Xác nhận 1.2.0 đã được publish.
- Không thử sửa hoặc xóa component public.
- Tăng version thành 1.2.1 cho patch tương thích ngược.
- Tạo lại artifact, POM, sources/Javadoc, chữ ký và checksum.
- Cập nhật BOM/consumer nếu có.
- Ghi release notes và thông báo version thay thế.

Nếu deployment chưa publish và ở trạng thái Portal cho phép Drop, có thể Drop deployment đó rồi tạo bundle sửa. Không nhầm thao tác Drop deployment chưa public với việc xóa component đã PUBLISHED.

## 6. Tình huống 3 — Bundle thiếu artifact hoặc sidecar

### 6.1. Bối cảnh

Một pipeline đã build JAR và POM, sau đó tạo bundle. Khi kiểm tra nội dung staging, bạn nhận được danh sách:

~~~text
slugify-core-1.2.1.pom
slugify-core-1.2.1.pom.asc
slugify-core-1.2.1.pom.md5
slugify-core-1.2.1.pom.sha1

slugify-core-1.2.1.jar
slugify-core-1.2.1.jar.asc
slugify-core-1.2.1.jar.md5
slugify-core-1.2.1.jar.sha1

slugify-core-1.2.1-sources.jar
slugify-core-1.2.1-sources.jar.md5
slugify-core-1.2.1-sources.jar.sha1
~~~

Portal báo deployment FAILED. Log mô phỏng:

~~~text
[ERROR] Validation failed for component:
com.acme.training:slugify-core:1.2.1
[ERROR] Missing required artifact:
slugify-core-1.2.1-javadoc.jar
[ERROR] Missing signature for:
slugify-core-1.2.1-sources.jar
[ERROR] Required file validation failed
[ERROR] Deployment state: FAILED
~~~

### 6.2. Nhiệm vụ

1. So sánh danh sách file với ma trận artifact bắt buộc.
2. Liệt kê mọi file bị thiếu.
3. Phân biệt lỗi thiếu Javadoc artifact với lỗi thiếu chữ ký/checksum.
4. Xác định plugin nào tạo sources/Javadoc, plugin nào ký GPG và plugin nào tạo checksum.
5. Tạo lại bundle local, không upload.
6. Chứng minh bundle mới đủ file và chữ ký/checksum khớp.

### 6.3. Ma trận file cần có cho JAR publication

Với slugify-core-1.2.1, file nội dung chính:

~~~text
slugify-core-1.2.1.pom
slugify-core-1.2.1.jar
slugify-core-1.2.1-sources.jar
slugify-core-1.2.1-javadoc.jar
~~~

Mỗi file nội dung cần sidecar:

| File nội dung | Checksum bắt buộc | Chữ ký bắt buộc |
| --- | --- | --- |
| POM | .pom.md5, .pom.sha1 | .pom.asc |
| JAR chính | .jar.md5, .jar.sha1 | .jar.asc |
| Sources JAR | -sources.jar.md5, -sources.jar.sha1 | -sources.jar.asc |
| Javadoc JAR | -javadoc.jar.md5, -javadoc.jar.sha1 | -javadoc.jar.asc |

Tên file đầy đủ của sources và Javadoc phải giữ classifier, ví dụ slugify-core-1.2.1-sources.jar.asc và slugify-core-1.2.1-javadoc.jar.asc.

Trong log tình huống, thiếu hai mục khác nhau:

- slugify-core-1.2.1-javadoc.jar — file Javadoc JAR chưa được tạo hoặc chưa được đưa vào bundle.
- slugify-core-1.2.1-sources.jar.asc — chữ ký của sources JAR; file sources đã có.
- Các file nội dung còn lại trong danh sách mô phỏng có đủ .asc, .md5, .sha1.

Không tạo checksum cho file .asc và không tạo chữ ký cho file checksum.

### 6.4. Kiểm tra plugin build

Central Publishing Maven Plugin không tự tạo toàn bộ prerequisite. Ví dụ cấu hình sources và Javadoc:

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
          <phase>package</phase>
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
          <phase>package</phase>
          <goals>
            <goal>jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Ví dụ GPG Plugin để ký artifact được attach:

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
</plugin>
~~~

Các version plugin là ví dụ; pin phiên bản đã kiểm thử với JDK/Maven của dự án. Cấu hình signing phải chạy trên các artifact được attach, bao gồm POM, JAR chính, sources và Javadoc. Không đặt execution chỉ ở pluginManagement rồi giả định nó tự chạy.

Central Publishing Maven Plugin có thể tạo checksum cho file trong bundle. Ví dụ cấu hình:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
    <skipUpload>true</skipUpload>
  </configuration>
</plugin>
~~~

skipUpload=true tạo bundle local nhưng dừng trước khi upload. Nó phù hợp cho bài lab kiểm tra file và sidecar. skipPublishing=true có ý nghĩa khác: loại artifact của module khỏi bundle.

### 6.5. Tạo và kiểm tra bundle local

Chạy:

~~~bash
mvn --batch-mode --no-transfer-progress \
  clean deploy
~~~

Với cấu hình skipUpload=true, bundle được tạo tại:

~~~text
target/central-publishing/central-bundle.zip
~~~

Liệt kê file trong ZIP:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Trên Windows PowerShell, có thể giải nén ra thư mục tạm:

~~~powershell
Expand-Archive -LiteralPath target/central-publishing/central-bundle.zip -DestinationPath target/central-bundle-inspect -Force

Get-ChildItem target/central-bundle-inspect -Recurse -File |
  Select-Object -ExpandProperty Name
~~~

Đối chiếu từng file trong bundle với manifest. Không chỉ kiểm tra thư mục target của module vì file có thể chưa được stage vào bundle.

### 6.6. Xác minh chữ ký và checksum

Ví dụ xác minh chữ ký của sources JAR:

~~~bash
gpg --verify \
  slugify-core-1.2.1-sources.jar.asc \
  slugify-core-1.2.1-sources.jar
~~~

Ví dụ kiểm tra SHA-1 trên Linux:

~~~bash
EXPECTED="$(tr -d '[:space:]' < slugify-core-1.2.1-sources.jar.sha1)"
ACTUAL="$(sha1sum slugify-core-1.2.1-sources.jar | awk '{print $1}')"

test "$EXPECTED" = "$ACTUAL"
~~~

Nếu checksum hoặc chữ ký không khớp, xác định file có bị thay đổi sau khi ký/tạo checksum không. Sau khi nội dung file đã cố định, tạo lại chữ ký và checksum rồi đóng gói lại.

### 6.7. Ngoại lệ packaging pom

Nếu component là BOM hoặc parent POM có packaging pom, không yêu cầu tạo JAR sources/Javadoc. Tuy nhiên, POM vẫn là file nội dung được publish nên cần checksum và chữ ký tương ứng.

Không áp dụng checklist JAR cho mọi loại publication. Trước khi kết luận thiếu artifact, xác nhận packaging trong POM và loại component thực tế.

### 6.8. Kết luận tình huống 3

**Kết quả mong đợi**

- Xác định Javadoc JAR bị thiếu và sources JAR đã có nhưng thiếu .asc.
- Bổ sung cấu hình Maven Javadoc Plugin để tạo Javadoc JAR.
- Bổ sung/kiểm tra cấu hình GPG để ký sources JAR và Javadoc JAR.
- Xác minh tất cả file nội dung có checksum .md5/.sha1 và chữ ký .asc.
- Dùng Central Publishing Maven Plugin tạo bundle với skipUpload=true.
- Giải nén và đối chiếu bundle mới.
- Chỉ đưa bundle qua bước review/upload sau khi manifest đạt.

## 7. Bài tập tổng hợp — Chẩn đoán theo bằng chứng

Bạn nhận được ba log sau. Hãy phân loại và ghi hành động đầu tiên cho mỗi log.

### Log A

~~~text
Using credentials from server id central in settings.xml
HTTP 401 Unauthorized
No valid user token was accepted
~~~

### Log B

~~~text
403 Forbidden
Artifact updating:
does not allow updating artifact
/com/acme/training/slugify-core/1.2.0/
slugify-core-1.2.0.jar
~~~

### Log C

~~~text
Deployment state: FAILED
Missing signature for slugify-core-1.2.1-sources.jar
~~~

Bảng làm việc:

| Log | Nhóm lỗi | Bằng chứng cần lấy | Hành động sửa | Có được upload lại ngay không? |
| --- | --- | --- | --- | --- |
| A |  |  |  |  |
| B |  |  |  |  |
| C |  |  |  |  |

Gợi ý:

- Log A: kiểm tra User Token, server ID, file settings và account permission.
- Log B: kiểm tra GAV/version đã public, không thay đổi artifact cùng version.
- Log C: kiểm tra sources JAR và sidecar chữ ký, sau đó tạo bundle mới.

## 8. Quy trình nghiệm thu trước khi kết thúc lab

Một tình huống chỉ được xem là xử lý xong khi có bằng chứng kiểm tra, không chỉ khi đã sửa cấu hình.

| Nhóm | Bằng chứng nghiệm thu |
| --- | --- |
| Token | POM server ID khớp settings ID; dùng User Token; secret không xuất hiện trong log/repository |
| Version trùng | GAV/version cũ được xác nhận; version mới được chọn; POM/effective POM thể hiện version mới |
| Thiếu artifact | Bundle có đủ file nội dung; mỗi file nội dung có .asc, .md5, .sha1; chữ ký/checksum verify thành công |
| Bundle | ZIP giải nén được, root path đúng Maven Repository Layout và manifest khớp |
| An toàn | Không có thao tác upload/publish trong lab; không sửa hoặc xóa release đã public |

## 9. Bài kiểm tra cuối lab

Trả lời bằng một hoặc hai câu cho từng câu hỏi:

1. Maven Central yêu cầu dùng loại credential nào để publish?
2. Vì sao publishingServerId phải khớp id trong Maven settings.xml?
3. Khi nào Publisher API cần header Authorization: Bearer?
4. Vì sao Base64 của token không phải một cơ chế mã hóa bí mật?
5. HTTP 403 kèm thông báo artifact updating khác lỗi token 401 ở điểm nào?
6. Nếu GAV/version đã PUBLISHED, có thể thay JAR rồi upload lại không?
7. Với bug fix tương thích ngược từ 1.2.0, version mới thường là gì theo SemVer?
8. Plugin Central Publishing Maven tạo checksum nhưng không tự tạo những file nào?
9. Với một JAR publication, những file nào cần có chữ ký .asc?
10. Sources/Javadoc có bắt buộc cho publication packaging pom không?
11. skipUpload=true khác skipPublishing=true như thế nào?
12. Vì sao cần kiểm tra ZIP sau khi build thay vì chỉ kiểm tra thư mục target?
13. Khi deployment FAILED, cần lưu lại thông tin nào trước khi Drop hoặc tạo deployment mới?
14. Nếu chỉ một module mới trong multi-module project, ignorePublishedComponents giúp gì?
15. Vì sao không nên bật mvn -X trong job đang xử lý token thật?

## 10. Đáp án tham khảo

### Tình huống 1 — Token

- Dùng Portal User Token thay vì password đăng nhập Portal.
- Kiểm tra token username/password có còn hiệu lực.
- Kiểm tra publishingServerId trùng server id trong file settings được CI nạp.
- Nếu gọi API trực tiếp, header dùng Bearer với Base64 của chuỗi username:password.
- Không ghi token hoặc Base64 vào log; nếu token mất/hết hạn, tạo token mới và cập nhật secret store.

### Tình huống 2 — Version trùng

- Kiểm tra GAV trong effective POM và xác nhận version đã public.
- Không sửa, xóa hoặc ghi đè release đã PUBLISHED.
- Với bug fix tương thích ngược từ 1.2.0, phát hành 1.2.1.
- Cập nhật BOM/module/consumer nếu cần.
- ignorePublishedComponents chỉ giúp bỏ qua component đã publish khỏi bundle multi-module; nó không cho phép cập nhật version cũ.

### Tình huống 3 — Thiếu artifact

- Javadoc JAR chưa có; sources JAR đã có nhưng thiếu chữ ký .asc.
- Maven Javadoc Plugin tạo Javadoc JAR; GPG Plugin ký file nội dung được attach; Central Publishing Maven Plugin tạo checksum.
- Tạo bundle mới, kiểm tra file list và xác minh chữ ký/checksum.
- Dùng skipUpload=true để thực hành tạo bundle local mà không gửi lên Central.
- Nếu packaging là pom, không yêu cầu sources/Javadoc JAR.

## 11. Thang đánh giá

| Tiêu chí | Điểm |
| --- | ---: |
| Phân biệt đúng token, server ID và publisher permission | 20 |
| Nhận diện duplicate GAV/version và áp dụng version mới | 20 |
| Phân loại đúng file nội dung, checksum và chữ ký | 25 |
| Đề xuất đúng plugin và bước tạo bundle local | 15 |
| Có bằng chứng nghiệm thu và không lộ secret | 10 |
| Phân biệt deployment chưa publish với component PUBLISHED | 10 |
| **Tổng** | **100** |

Mức hoàn thành đề xuất:

- 90–100: Có thể xử lý độc lập ba nhóm lỗi trong pipeline release.
- 75–89: Nắm quy trình nhưng cần rà lại checklist trước khi release.
- Dưới 75: Làm lại tình huống có điểm thấp và bổ sung bằng chứng kiểm tra.

## 12. Tài liệu tham khảo

- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo User Token, thời hạn và cách lưu credential.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): định dạng Bearer token, upload bundle, deployment ID và trạng thái.
- Sonatype — [Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): Maven settings, server ID, Central Publishing Maven Plugin và ignorePublishedComponents.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksum, chữ ký GPG/PGP và POM metadata.
- Sonatype — [403 Forbidden or does not allow updating artifact error](https://central.sonatype.org/faq/403-error/): nhận diện lỗi republish artifact đã tồn tại.
- Sonatype — [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/): chính sách bất biến và cách phát hành version mới khi có lỗi.
- Apache Maven — [Maven Settings Reference](https://maven.apache.org/settings.html): cấu trúc settings.xml, server ID và cấu hình credential.

