# Phân biệt lỗi xác minh namespace với lỗi metadata của artifact

## 1. Hai nhóm lỗi thuộc hai lớp khác nhau

Khi phát hành thư viện JVM lên Maven Central, có hai loại điều kiện thường bị nhầm lẫn:

- **Xác minh namespace:** Sonatype cần xác nhận publisher có quyền sử dụng namespace tương ứng với groupId. Việc này dựa trên quyền kiểm soát domain DNS hoặc tài khoản trên dịch vụ lưu trữ mã nguồn, cùng quyền truy cập của user/organization trong Central Publisher Portal.
- **Metadata của artifact:** từng deployment phải chứa tọa độ GAV, POM, artifact, sources/Javadoc, checksum và chữ ký đúng yêu cầu. Portal kiểm tra nội dung bundle sau khi nhận upload.

Namespace trả lời câu hỏi **ai được phép phát hành dưới groupId này?** Metadata trả lời câu hỏi **bundle đang phát hành có đúng cấu trúc và đủ thông tin để consumer sử dụng không?**

Sửa TXT record DNS không thể bổ sung trường developers vào POM. Ngược lại, thêm licenses hay tạo lại chữ ký không thể cấp quyền cho tài khoản chưa được phép publish namespace.

~~~mermaid
flowchart TD
    A["Chuẩn bị release"] --> B{"Namespace đã Verified<br/>và user có quyền?"}
    B -->|Không| C["Điều tra namespace / domain / account"]
    C --> D["Sửa DNS TXT hoặc repository proof<br/>hoặc quyền organization"]
    D --> B
    B -->|Có| E["Upload deployment bundle"]
    E --> F["Central validation"]
    F --> G{"Artifact metadata hợp lệ?"}
    G -->|Không| H["Đọc Validation Results"]
    H --> I["Sửa GAV / POM / files / sidecars"]
    I --> E
    G -->|Có| J["VALIDATED"]
    J --> K["Publish theo publishingType"]
    K --> L["PUBLISHED"]
~~~

Bài này tập trung vào cách nhận diện hai nhóm lỗi và chọn đúng nơi cần kiểm tra. Namespace verification là kiểm soát quyền ở cấp publisher; artifact validation là kiểm soát chất lượng ở cấp deployment/component.

## 2. Nhận diện nhanh qua dấu hiệu lỗi

| Dấu hiệu quan sát | Nhóm cần kiểm tra trước | Vì sao |
| --- | --- | --- |
| Namespace card hiển thị Unverified hoặc Verification Pending | Namespace verification | Bằng chứng sở hữu domain/repository chưa được xác nhận hoặc đang chờ |
| Không thấy namespace trong tài khoản Portal | Account/organization/namespace access | Có thể đăng nhập nhầm tài khoản, namespace chưa được cấp hoặc quyền chưa được gán |
| Portal không cho bắt đầu publish dưới groupId dự kiến | Namespace authorization | User có thể chưa có quyền với namespace hoặc groupId nằm ngoài namespace đã xác minh |
| DNS TXT key không xuất hiện khi tra cứu domain | Namespace verification | TXT record chưa được tạo đúng tên/giá trị hoặc DNS chưa cập nhật |
| Upload đã tạo deployment nhưng trạng thái chuyển FAILED | Artifact validation hoặc publishing | Cần đọc Validation Results hoặc trường errors |
| Validation báo thiếu name, description, url, licenses, developers hoặc scm | POM metadata | Các trường bắt buộc chưa có trong POM được deploy |
| Validation báo thiếu sources/Javadoc, checksum hoặc chữ ký | Artifact files/sidecars | Bundle thiếu file bắt buộc hoặc file phụ trợ không hợp lệ |
| GAV trong POM khác đường dẫn archive | Coordinates/Maven Repository Layout | POM và vị trí file không mô tả cùng một component |
| Namespace đã Verified nhưng deployment bị từ chối vì groupId không thuộc namespace | Namespace/GAV authorization | Namespace đã xác minh không đồng nghĩa được publish mọi groupId |
| POM hợp lệ nhưng Portal vẫn báo không có quyền publish | Account/organization permission | Cần xác minh user đang đăng nhập có quyền publisher trên namespace |

**Quy tắc phân loại:** xem trạng thái ở trang Namespaces trước, sau đó xem deployment card và Validation Results. Trạng thái namespace và trạng thái deployment là hai luồng độc lập; đừng dùng trạng thái của luồng này để kết luận luồng kia đã đạt.

## 3. Xác minh namespace hoạt động như thế nào?

### 3.1. Namespace và groupId liên quan nhưng không hoàn toàn giống nhau

groupId là thành phần đầu tiên trong tọa độ Maven groupId:artifactId:version. Namespace là phạm vi quản lý quyền publish cho publisher trong Central.

Với domain example.com, namespace DNS tương ứng là com.example. Publisher có thể dùng các groupId con bắt đầu bằng prefix này, ví dụ:

~~~text
Namespace đã xác minh: com.example

GroupId hợp lệ trong namespace:
com.example
com.example.libs
com.example.platform.tools

GroupId ngoài namespace:
org.example
com.acme
com.example-other
~~~

Ví dụ GAV:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

Một namespace đã Verified không cấp quyền cho org.example:slugify-core:1.2.0. Tọa độ vẫn phải thuộc namespace mà user/organization được phép quản lý.

Với namespace cá nhân theo dịch vụ lưu trữ mã nguồn, Sonatype hiện hỗ trợ các dạng như io.github.username, io.gitlab.username, io.gitee.username và io.bitbucket.username. GitHub login có thể được cấp namespace io.github.<username> tự động trong các trường hợp được hỗ trợ; namespace của GitHub organization không tự động được cấp theo cùng quy tắc này.

### 3.2. Xác minh bằng DNS TXT

Đối với namespace dựa trên domain:

1. Đăng nhập Central Publisher Portal.
2. Mở menu tài khoản và chọn **View Namespaces**.
3. Thêm namespace dựa trên domain mà tổ chức sở hữu.
4. Sao chép **Verification Key** do Portal cấp cho request đó.
5. Tạo DNS TXT record trên domain chính xác mà Sonatype kiểm tra.
6. Tra cứu TXT record từ terminal để xác nhận giá trị đã public.
7. Quay lại Portal và bấm **Verify Namespace** sau khi record đã có thể tra cứu.
8. Refresh trang Namespaces và kiểm tra trạng thái Verified.

Ví dụ: với namespace com.example, Sonatype kiểm tra TXT record trên domain example.com. Hệ thống không kiểm tra com.example.com, maven-central.example.com hoặc một biến thể tự chọn khác.

Không bấm xác nhận verification trước khi TXT record đã được cấu hình và tra cứu thành công. Nếu gửi request khi DNS trả về NXDOMAIN, kết quả âm có thể được cache và làm chậm lần kiểm tra tiếp theo.

### 3.3. Kiểm tra TXT record trên Windows

PowerShell:

~~~powershell
Resolve-DnsName example.com -Type TXT
~~~

Command Prompt:

~~~cmd
nslookup -type=TXT example.com
~~~

Đối chiếu giá trị được trả về với Verification Key trong Portal. Một record TXT khác của SPF, DKIM hoặc dịch vụ khác không thay thế Verification Key của namespace request.

### 3.4. Kiểm tra TXT record trên Linux/macOS

~~~bash
dig -t txt example.com
~~~

Hoặc:

~~~bash
host -t txt example.com
~~~

Nếu kết quả chưa có key:

- Kiểm tra record được tạo trong đúng DNS zone.
- Kiểm tra hostname/name field của nhà cung cấp DNS; một số giao diện tự nối domain suffix.
- Kiểm tra giá trị TXT có bị thiếu, thừa ký tự hoặc dùng nhầm Verification Key của request cũ không.
- Chờ DNS cập nhật rồi truy vấn lại từ resolver khác nếu cần.
- Chỉ bấm Verify khi record đã xuất hiện chính xác.

### 3.5. Xác minh bằng dịch vụ lưu trữ mã nguồn

Với namespace cá nhân dựa trên code hosting service, Portal yêu cầu chứng minh quyền kiểm soát tài khoản bằng một repository **public tạm thời** có tên đúng bằng Verification Key đã cấp.

Ví dụ minh họa cho user myusername:

~~~text
Namespace: io.gitlab.myusername
Repository cần tạo:
gitlab.com/myusername/<verification-key>
~~~

Tương tự, với các dịch vụ được hỗ trợ, repository nằm dưới tài khoản tương ứng. Tên repository phải khớp Verification Key. Sau khi namespace được xác minh và đăng ký hoàn tất, repository trống tạm thời có thể được xóa.

Không dùng private repository cho bước kiểm chứng nếu hướng dẫn Portal yêu cầu repository public. Không thay tên key bằng slug tự đặt hoặc thêm tiền tố/hậu tố.

### 3.6. Đọc trạng thái và lịch sử verification

Trong trang Namespaces, kiểm tra:

| Trạng thái | Ý nghĩa vận hành | Việc cần làm |
| --- | --- | --- |
| Unverified | Request đã tạo nhưng chưa xác minh | Kiểm tra phương thức xác minh và Verification Key |
| Verification Pending | Portal đã nhận yêu cầu kiểm tra | Chờ, refresh và xem Verification History |
| Verified | Namespace đã được xác minh | Kiểm tra tiếp quyền user/organization và GAV |

Menu của namespace verification card có **View ID** để xem Verification Key và **View History** để xem lịch sử request cùng lỗi xác minh. Nếu record đúng nhưng trạng thái không thay đổi sau vài phút, kiểm tra View History. Sonatype khuyến nghị liên hệ Central Support nếu verification mất hơn vài giờ hoặc trả lỗi.

## 4. Namespace đã Verified nhưng user vẫn không publish được

Không phải mọi lỗi quyền đều là lỗi DNS. Khi namespace hiển thị Verified mà user vẫn không publish được, hãy kiểm tra danh tính tài khoản và quyền organization.

### 4.1. Kiểm tra tài khoản đang đăng nhập

Đăng xuất và đăng nhập lại bằng đúng tài khoản đã đăng ký hoặc đã được cấp quyền publisher. Với namespace được chuyển từ OSSRH:

- Dùng username/password account đã dùng cho OSSRH để kiểm tra namespace cũ.
- Đăng nhập bằng GitHub/Google social login có thể đưa bạn vào một account khác và không hiển thị namespace OSSRH.
- Account Portal mới không tự động nhận quyền từ account OSSRH cũ.
- Nếu namespace không hiển thị dù đã dùng đúng account, liên hệ Central Support để đối chiếu lịch sử quyền.

### 4.2. Kiểm tra organization và publisher permission

Một namespace có thể được gắn với Organization. Kiểm tra:

- User có thuộc đúng organization không?
- Namespace có được organization claim/quản lý không?
- User có quyền publisher trên namespace đang phát hành không?
- Tài khoản đang thao tác có đúng email/identity được mời không?
- Namespace đã Verified nhưng quyền của user chưa được cấp hoặc chưa được khôi phục sau migration không?

Nếu tổ chức không hiển thị tab Organizations hoặc quyền quản lý organization chưa có, dùng Central Support để yêu cầu trợ giúp. Không tạo thêm namespace trùng để né lỗi quyền.

### 4.3. Namespace cũ từ OSSRH

OSSRH đã kết thúc hoạt động vào ngày 30-06-2025 và namespace OSSRH được chuyển sang Central Publisher Portal. Nếu một namespace cũ không xuất hiện:

1. Đăng nhập bằng username/password account đã dùng với OSSRH.
2. Kiểm tra khu vực OSSRH Namespaces trong trang Namespaces.
3. Xác nhận namespace có thuộc account khác của tổ chức hay không.
4. Liên hệ Central Support nếu namespace đáng lẽ thuộc account của bạn nhưng chưa hiển thị.

Không đăng ký một namespace khác có cùng ý nghĩa để thay thế trước khi xác định quyền sở hữu namespace cũ. Namespace cũ có thể đang gắn với lịch sử publication và chính sách bất biến artifact.

## 5. Lỗi metadata của artifact xuất hiện ở đâu?

Sau khi namespace và quyền publish đã sẵn sàng, publisher gửi deployment bundle. Portal tạo deployment rồi chạy validation trên các file được upload.

Trong trang **Publishing Settings → Deployments**:

1. Tìm deployment theo tên hoặc thời điểm upload.
2. Bấm **Refresh** để xem trạng thái mới.
3. Nếu deployment là FAILED, mở **Validation Results**.
4. Đọc lỗi gắn với component/file cụ thể.
5. Sửa build hoặc bundle ở local.
6. Tạo deployment mới với bundle đã sửa.

Các trạng thái deployment phổ biến:

| Trạng thái | Ý nghĩa |
| --- | --- |
| PENDING | Đã upload, đang chờ validation service |
| VALIDATING | Validation service đang xử lý |
| VALIDATED | Bundle đã qua validation; với USER_MANAGED còn chờ thao tác Publish |
| PUBLISHING | Đang đồng bộ lên Maven Central |
| PUBLISHED | Đã publish thành công |
| FAILED | Validation hoặc publishing gặp lỗi; API có thể trả trường errors |

Nếu không có deployment ID và Portal chưa tạo deployment, điều tra upload/authentication/namespace access trước. Nếu deployment đã có và Validation Results chỉ rõ file/POM sai, điều tra artifact metadata.

## 6. Các lỗi metadata thường gặp

### 6.1. GAV không hợp lệ hoặc không khớp namespace

Mỗi component cần GAV chính xác:

- groupId: thuộc namespace đã xác minh và user được cấp quyền.
- artifactId: tên duy nhất của component.
- version: version phát hành, không kết thúc bằng -SNAPSHOT.

Ví dụ:

~~~xml
<groupId>com.example.libs</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

Phân biệt hai trường hợp:

| Tình huống | Nhóm lỗi |
| --- | --- |
| groupId là org.other trong khi publisher chỉ có namespace com.example | Namespace/authorization |
| POM ghi com.example.libs:slugify-core:1.2.0 nhưng archive đặt file dưới com/example/libs/slugify-core/1.1.0/ | Coordinates/Maven Repository Layout |
| Version kết thúc bằng -SNAPSHOT | Release coordinate/version |
| POM ghi artifactId khác tên file được deploy | Artifact metadata/layout |

GroupId có thể đúng về cú pháp Maven nhưng vẫn nằm ngoài phạm vi namespace được cấp quyền. Ngược lại, groupId nằm trong namespace đúng nhưng file được đặt sai đường dẫn trong archive vẫn là lỗi bundle.

### 6.2. Thiếu metadata bắt buộc trong POM

POM được publish phải có:

| Trường | Yêu cầu |
| --- | --- |
| groupId, artifactId, version | Đúng tọa độ GAV |
| packaging | Cần khai báo nếu khác mặc định jar |
| name | Tên dự án/component dễ đọc |
| description | Mô tả component |
| url | URL dự án hoặc trang thông tin |
| licenses | License dùng để phân phối |
| developers | Thông tin developer |
| scm | connection, developerConnection và url |

Ví dụ POM rút gọn:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Library for generating URL-friendly slugs.</description>
  <url>https://example.com/projects/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>

  <developers>
    <developer>
      <name>Example Engineering</name>
      <organization>Example</organization>
      <organizationUrl>https://example.com</organizationUrl>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
  </scm>
</project>
~~~

Đây là ví dụ cấu trúc, hãy thay bằng thông tin dự án và license thực tế. Không khai báo license hoặc developer giả chỉ để vượt validation. Nếu build dùng parent POM, hãy kiểm tra POM thực tế được đóng gói và dữ liệu metadata mà Central nhận được; không chỉ nhìn POM gốc trong workspace.

Ngoài các trường bắt buộc, Sonatype khuyến nghị khai báo dependencies chính xác để consumer resolve dependency bắc cầu đúng.

### 6.3. Thiếu Sources hoặc Javadoc

Với publication có packaging khác pom, mỗi JAR chính cần JAR sources và Javadoc tương ứng:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Nếu module là BOM hoặc parent POM với packaging pom, không cần tạo JAR sources/Javadoc chỉ để làm giống thư viện JAR. Nếu module phát hành JAR, kiểm tra cả classifier và version có khớp không.

Central Publishing Maven Plugin không tự tạo tất cả prerequisite cho bundle. Cần cấu hình plugin/task tạo sources và Javadoc phù hợp với build tool.

### 6.4. Thiếu checksum hoặc checksum sai

Mọi file nội dung được deploy phải có checksum hợp lệ:

- .md5 và .sha1 là bắt buộc.
- .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc.

Checksum phải được tính trên đúng bytes cuối cùng của file. Nếu POM hoặc JAR đã thay đổi sau khi tạo checksum, cần tạo lại checksum.

### 6.5. Thiếu chữ ký hoặc chữ ký không hợp lệ

Mọi file nội dung được deploy phải có chữ ký GPG/PGP .asc tương ứng:

~~~text
slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Kiểm tra:

- Chữ ký có được tạo từ đúng file cuối cùng không?
- Public key tương ứng đã được publish tới keyserver theo hướng dẫn Sonatype chưa?
- Fingerprint được đối chiếu qua kênh tin cậy chưa?
- File .asc có khớp với tên file nội dung không?

File .asc không cần checksum; file checksum không cần chữ ký .asc. Checksum không thay thế chữ ký.

### 6.6. Sai Maven Repository Layout

Với GAV:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

Đường dẫn trong archive phải là:

~~~text
com/example/libs/slugify-core/1.2.0/
~~~

Bên trong cần có POM, JAR và các sidecar cần thiết. Không thêm một thư mục bao ngoài sai khiến archive giải nén thành:

~~~text
bundle-root/com/example/libs/slugify-core/1.2.0/
~~~

khi Portal đang mong root archive bắt đầu trực tiếp bằng com/.

## 7. Bảng phân loại lỗi và hành động sửa

| Thông báo/dấu hiệu | Phân loại | Kiểm tra đầu tiên | Hành động |
| --- | --- | --- | --- |
| Namespace is not verified | Namespace verification | Trang Namespaces và Verification History | Hoàn tất DNS TXT hoặc code-host proof |
| Unverified sau khi tạo namespace | Namespace verification | Verification Key, domain/repository proof | Tạo proof chính xác rồi Verify |
| DNS query không thấy TXT key | Namespace verification | DNS zone và hostname record | Sửa record ở domain Sonatype kiểm tra |
| Verification Pending quá lâu | Namespace verification | View History, DNS propagation, cached NXDOMAIN | Kiểm tra record; nếu kéo dài vài giờ, liên hệ Support |
| Namespace không xuất hiện trong Portal | Account/permission | Account đăng nhập, organization, OSSRH account cũ | Đăng nhập đúng account hoặc nhờ Support khôi phục quyền |
| groupId nằm ngoài namespace đã Verified | Namespace authorization | Prefix groupId và publisher permission | Dùng groupId thuộc namespace được cấp hoặc yêu cầu quyền hợp lệ |
| Missing name/description/url | POM metadata | POM thực tế trong bundle | Bổ sung trường POM |
| Missing licenses/developers/scm | POM metadata | Các phần tử POM tương ứng | Bổ sung metadata đúng thực tế |
| Invalid coordinates | GAV/metadata | POM và tên/path file | Đồng bộ groupId, artifactId, version và Maven layout |
| -SNAPSHOT version | Release coordinate | Version trong POM/file name | Chọn release version |
| Missing sources/javadoc | Artifact files | Classifier sources/Javadoc | Cấu hình build tạo và attach JAR |
| Missing checksum hoặc checksum mismatch | Artifact sidecar | .md5, .sha1 và bytes gốc | Tạo lại checksum |
| Missing signature hoặc signature invalid | GPG/PGP | .asc, keyring, fingerprint | Ký lại từng file và verify |
| ZIP không tạo deployment | Upload/bundle | Kích thước và khả năng giải nén | Kiểm tra archive, Maven layout và giới hạn upload |
| Deployment FAILED với lỗi validation | Artifact validation | Validation Results | Sửa bundle local và tạo deployment mới |
| Deployment PUBLISHED nhưng Search chưa thấy | Search indexing | Repository URL trực tiếp | Kiểm tra artifact trực tiếp và chờ index |

## 8. Quy trình chẩn đoán theo thứ tự

### Bước 1 — Xác định lỗi xảy ra trước hay sau upload

- Chưa tạo được deployment hoặc không thể chọn namespace: bắt đầu từ Namespace, account và permission.
- Có deployment ID: mở deployment card và xem trạng thái.
- FAILED: đọc Validation Results hoặc errors; phân loại từng lỗi theo file/component.
- VALIDATED hoặc PUBLISHED: namespace và artifact validation của deployment đó đã qua các bước tương ứng; nếu consumer không resolve được, kiểm tra repository path, version và cache.

### Bước 2 — Xác minh namespace và quyền

- Mở trang Namespaces.
- Xác nhận namespace là Verified.
- Xác nhận groupId của release bắt đầu bằng namespace được cấp.
- Nếu namespace dựa trên DNS, tra cứu TXT record ở đúng domain.
- Nếu dựa trên code hosting, kiểm tra public repository proof có tên đúng Verification Key.
- Xác nhận đang đăng nhập bằng đúng account và có publisher permission.

### Bước 3 — Kiểm tra POM và GAV

- Đọc POM thực tế trong bundle.
- So sánh GAV trong POM với tên file và đường dẫn Maven Repository Layout.
- Xác nhận version không phải -SNAPSHOT.
- Kiểm tra name, description, url, licenses, developers, scm.
- Kiểm tra dependencies và scope để consumer resolve đúng.

### Bước 4 — Kiểm tra file và sidecar

- Với JAR packaging: có JAR chính, sources và Javadoc.
- Với mọi file nội dung: có checksum .md5 và .sha1.
- Với mọi file nội dung: có chữ ký .asc.
- Verify chữ ký và fingerprint.
- Giải nén thử archive và kiểm tra root Maven layout.

### Bước 5 — Tạo deployment mới và theo dõi lại

Sau khi sửa artifact metadata:

1. Build lại artifact/POM liên quan.
2. Tạo lại sources/Javadoc nếu cần.
3. Ký lại file đã thay đổi.
4. Tạo lại checksum.
5. Đóng gói bundle mới.
6. Upload để tạo deployment mới.
7. Refresh và đọc Validation Results.
8. Chỉ Publish khi deployment đạt VALIDATED và đã được review.

Không chỉnh sửa file trong deployment đã upload rồi kỳ vọng Portal tự nhận nội dung mới. Một lần upload bundle mới tạo deployment mới.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Namespace là một trường trong POM | Namespace là phạm vi quyền publisher; groupId trong POM phải thuộc phạm vi đó |
| POM có groupId hợp lệ về cú pháp là đủ | groupId còn phải thuộc namespace mà publisher được phép sử dụng |
| DNS TXT record đặt ở com.example.com vì groupId là com.example | Với namespace com.example, Sonatype kiểm tra domain example.com |
| TXT record tồn tại nghĩa là namespace đã Verified | Portal vẫn cần chạy verification và cập nhật trạng thái |
| Namespace Verified nghĩa là mọi user đều được publish | User vẫn cần đúng account và publisher permission |
| Deployment FAILED nghĩa là namespace bị lỗi | Phải đọc Validation Results; FAILED có thể do POM, files, signatures hoặc publish |
| Plugin Maven tự tạo mọi file bắt buộc | Plugin không thay thế cấu hình tạo sources/Javadoc, GPG và metadata POM |
| Có checksum là không cần chữ ký | Checksum và chữ ký phục vụ mục đích khác nhau; Central yêu cầu cả hai |
| POM metadata sai có thể sửa bằng cách tạo TXT record | TXT record chỉ chứng minh quyền domain |
| Namespace sai có thể sửa bằng cách thêm developers | Metadata POM không cấp quyền publish namespace |
| Central Search chưa thấy artifact nghĩa là validation lỗi | Search index có thể trễ; kiểm tra trạng thái deployment và repository path trực tiếp |

## 10. Checklist kiểm tra trước khi liên hệ Support

### Namespace và account

- [ ] Đăng nhập đúng Central Publisher Portal account.
- [ ] Namespace đúng với domain hoặc code-host account đang sở hữu.
- [ ] Namespace card đã Verified.
- [ ] DNS TXT key được đặt ở đúng domain và tra cứu được.
- [ ] Với code hosting, repository proof public có tên đúng Verification Key.
- [ ] GroupId của artifact nằm dưới namespace đã xác minh.
- [ ] Organization/user có publisher permission.
- [ ] Nếu namespace cũ từ OSSRH, đã kiểm tra đúng account cũ.

### Artifact metadata và bundle

- [ ] POM có đúng groupId, artifactId, version và packaging.
- [ ] Version không kết thúc bằng -SNAPSHOT.
- [ ] POM có name, description, URL, licenses, developers và SCM.
- [ ] Dependency metadata phản ánh đúng dependencies cần cho consumer.
- [ ] JAR có sources/Javadoc tương ứng nếu packaging yêu cầu.
- [ ] Mỗi file nội dung có .md5 và .sha1.
- [ ] Mỗi file nội dung có chữ ký .asc.
- [ ] Checksum/chữ ký được tạo sau khi file đã cố định.
- [ ] Archive giải nén được và root đúng Maven Repository Layout.

### Bằng chứng gửi Support

- [ ] Namespace và account email/username liên quan.
- [ ] Verification History hoặc screenshot trạng thái namespace.
- [ ] Domain/repository proof đã dùng, không cần gửi secret không liên quan.
- [ ] Deployment ID và Deployment Name nếu đã upload.
- [ ] Validation Results hoặc JSON errors.
- [ ] GAV, POM, danh sách file và log upload.
- [ ] Các bước đã thử và thời điểm tái hiện.

Liên hệ Central Support khi namespace verification vẫn lỗi sau khi đã xác nhận proof chính xác, khi namespace cũ không hiển thị dù dùng đúng account, hoặc khi deployment lỗi không giải thích được bằng Validation Results. Gửi đủ thông tin tái hiện để support phân biệt quyền namespace với lỗi bundle.

## 11. Bài tập thực hành

1. Giả sử bạn kiểm soát domain example.com. Xác định namespace và ba groupId con hợp lệ.
2. Tạo một namespace request trong môi trường phù hợp, sao chép Verification Key và xác định domain chính xác cần đặt TXT record.
3. Tra cứu TXT record bằng Resolve-DnsName hoặc dig. Ghi lại kết quả trước và sau khi DNS được cập nhật.
4. Tạo ví dụ namespace code-hosting io.gitlab.myusername và xác định repository public tạm thời cần tạo.
5. Quan sát trang Namespaces ở trạng thái Unverified, Verification Pending và Verified; ghi lại điểm khác nhau.
6. Tạo một POM thiếu developers và scm, rồi xác định đây là lỗi namespace hay artifact metadata.
7. Dùng groupId nằm ngoài namespace đã xác minh trong một bundle thử nghiệm. Phân loại lỗi và giải thích vì sao bổ sung POM metadata không giải quyết được.
8. Tạo bundle có POM đúng nhưng thiếu .asc cho sources JAR. Đọc Validation Results và xác định file cần tạo lại.
9. Tạo một bundle có POM GAV đúng nhưng đặt sai đường dẫn Maven Repository Layout. Giải thích khác biệt với lỗi groupId ngoài namespace.
10. Viết runbook một trang phân biệt namespace verification, account permission và artifact metadata validation dựa trên dấu hiệu Portal.

## 12. Câu hỏi tự đánh giá

1. Namespace và groupId khác nhau ở mục đích nào?
2. Vì sao com.example phải chứng minh quyền sở hữu example.com?
3. Với namespace com.example, Sonatype kiểm tra TXT record trên domain nào?
4. Vì sao không nên bấm Verify trước khi DNS TXT record tra cứu được?
5. Khi namespace đã Verified nhưng user không thấy namespace, cần kiểm tra account và organization ra sao?
6. Dấu hiệu nào cho biết lỗi nằm ở namespace verification thay vì artifact metadata?
7. Các trường POM nào là bắt buộc theo yêu cầu Central?
8. Version -SNAPSHOT có thể dùng làm release trên Central không?
9. Sources/Javadoc, checksum và chữ ký áp dụng cho những file nào?
10. Làm thế nào phân biệt groupId ngoài namespace với POM GAV không khớp Maven Repository Layout?
11. Vì sao deployment FAILED phải được chẩn đoán qua Validation Results?
12. Sau khi sửa POM hoặc sidecar, vì sao cần tạo deployment mới?

## Tài liệu tham khảo

- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): chọn namespace, xác minh DNS/code-host, trạng thái verification và namespace cũ từ OSSRH.
- Sonatype — [How do I set the TXT record needed to prove ownership of my Web Domain?](https://central.sonatype.org/faq/how-to-set-txt-record/): domain chính xác được kiểm tra và lệnh tra cứu TXT trên Windows/Linux/macOS.
- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): phân biệt tọa độ Maven với quyền namespace.
- Sonatype — [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/): mục tiêu xác minh quyền sở hữu dự án.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc, checksum và chữ ký GPG/PGP.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results và Publish.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): deployment ID, status và trường errors.
- Sonatype — [Central Support](https://central.sonatype.org/pages/support/): trạng thái dịch vụ và cách liên hệ hỗ trợ.

