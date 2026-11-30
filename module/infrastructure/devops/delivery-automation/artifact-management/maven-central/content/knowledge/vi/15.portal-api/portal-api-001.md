# Xuất bản bằng cách tải deployment bundle qua giao diện Portal

## 1. Khi nào nên tải bundle trực tiếp qua Central Publisher Portal?

Central Publisher Portal cho phép người phát hành tải lên một archive đã được chuẩn bị sẵn, chứa các component và tệp đi kèm cần thiết để publish lên Maven Central. Cách này phù hợp khi nhóm:

- Muốn tự chuẩn bị artifact bằng Maven, Gradle hoặc script nội bộ rồi tải bundle thủ công.
- Cần xem lại deployment và validation result trên giao diện trước khi quyết định publish.
- Muốn phát hành một hoặc nhiều component trong cùng một lần upload.
- Đang thử nghiệm quy trình release hoặc chưa tích hợp upload tự động vào CI/CD.

Luồng thao tác có hai giai đoạn khác nhau:

1. **Upload và validation:** chọn archive, tạo deployment trên Portal và chờ hệ thống kiểm tra.
2. **Publish:** khi deployment đã được xác thực thành công, người có quyền quyết định bấm Publish để đồng bộ artifact lên Maven Central.

Nút **Publish Component** trong hộp thoại upload khởi động việc upload. Sau khi validation hoàn tất, nút **Publish** trên deployment đã validated mới là thao tác phát hành cuối cùng.

~~~mermaid
flowchart TD
    A["Chuẩn bị GAV và artifact"] --> B["Tạo Maven Repository Layout"]
    B --> C["Thêm POM, sources/Javadoc,<br/>checksum và chữ ký"]
    C --> D["Đóng archive ZIP hoặc tar.gz"]
    D --> E["Đăng nhập Central Publisher Portal"]
    E --> F["Publish Component / Upload File"]
    F --> G["Tạo deployment"]
    G --> H["Portal validation"]
    H --> I{"Validation đạt?"}
    I -->|Không| J["Đọc Validation Results,<br/>sửa bundle ở máy local"]
    J --> D
    I -->|Có| K["Review deployment"]
    K --> L["Publish"]
    L --> M["PUBLISHED trên Maven Central"]
    M --> N["Tải lại và kiểm thử consumer"]
~~~

Điểm quan trọng là Portal nhận **deployment bundle theo cấu trúc Maven Repository Layout**, không phải một file JAR rời. Người phát hành cần chuẩn bị nội dung archive trước khi mở giao diện upload.

## 2. Điều kiện cần có trước khi upload

### 2.1. Tài khoản và namespace

Trước khi tải bundle:

- Có Central Publisher Portal account và đăng nhập được.
- Namespace dùng trong `groupId` đã được xác minh (Verified).
- Account/organization hiện tại có quyền publish vào namespace đó.
- Các tọa độ GAV trong bundle thuộc namespace được phép phát hành.
- Đã chốt release version; không dùng version kết thúc bằng `-SNAPSHOT` cho release Maven Central.

Ví dụ namespace `com.example` có thể chứa groupId con `com.example.libs`:

~~~text
Namespace:  com.example
groupId:    com.example.libs
artifactId: slugify-core
version:    1.2.0
GAV:        com.example.libs:slugify-core:1.2.0
~~~

Việc đăng nhập Portal thành công không tự cấp quyền với mọi namespace. Nếu không thấy namespace hoặc deployment bị từ chối do quyền, kiểm tra account, organization và namespace permission trước khi tạo lại bundle.

### 2.2. Chuẩn bị đầy đủ artifact và metadata

Với thư viện Java có packaging `jar`, bộ file thường gồm:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

POM cần có GAV chính xác và metadata dự án theo yêu cầu Sonatype:

- `name`, `description`, `url`.
- `licenses`.
- `developers`.
- `scm` (connection, developerConnection và URL).
- `packaging` nếu không phải mặc định `jar`.
- Dependencies và scope đúng để consumer resolve dependency bắc cầu.

Với project có packaging khác `pom`, Sonatype yêu cầu JAR nguồn và Javadoc tương ứng cho mỗi JAR chính. Một BOM có packaging `pom` không cần tạo JAR nguồn/Javadoc như thư viện JAR thông thường, nhưng POM của BOM vẫn phải được ký và có checksum.

### 2.3. Checksum và chữ ký

Mỗi file nội dung được deploy cần checksum và chữ ký tương ứng:

| File nội dung | File checksum bắt buộc | File chữ ký |
| --- | --- | --- |
| `slugify-core-1.2.0.pom` | `.pom.md5`, `.pom.sha1` | `.pom.asc` |
| `slugify-core-1.2.0.jar` | `.jar.md5`, `.jar.sha1` | `.jar.asc` |
| `slugify-core-1.2.0-sources.jar` | `.sources.jar.md5`, `.sources.jar.sha1` | `.sources.jar.asc` |
| `slugify-core-1.2.0-javadoc.jar` | `.javadoc.jar.md5`, `.javadoc.jar.sha1` | `.javadoc.jar.asc` |

Tên file thực tế là tên artifact đầy đủ cộng suffix. Ví dụ:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0.jar.md5
slugify-core-1.2.0.jar.sha1
slugify-core-1.2.0.jar.sha256
slugify-core-1.2.0.jar.sha512
slugify-core-1.2.0.jar.asc
~~~

Sonatype yêu cầu `.md5` và `.sha1`; `.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc. Tất cả file nội dung được deploy phải có chữ ký GPG/PGP `.asc` tương ứng. File `.asc` không cần checksum, và file checksum không cần chữ ký `.asc`.

Checksum không thay chữ ký: checksum giúp phát hiện bytes khác với giá trị hash; chữ ký cho phép kiểm tra dữ liệu bằng public key của publisher. Fingerprint của public key cần được xác minh qua kênh tin cậy độc lập.

## 3. Tổ chức deployment bundle theo Maven Repository Layout

### 3.1. Chuyển GAV thành đường dẫn thư mục

Maven Repository Layout dùng groupId với dấu chấm đổi thành dấu `/`, tiếp theo là artifactId và version.

Ví dụ:

~~~text
GAV:
com.example.libs:slugify-core:1.2.0

Đường dẫn:
com/example/libs/slugify-core/1.2.0/
~~~

Một bundle ZIP tối thiểu cho ví dụ này có thể giải nén thành:

~~~text
bundle-root/
└── com/
    └── example/
        └── libs/
            └── slugify-core/
                └── 1.2.0/
                    ├── slugify-core-1.2.0.pom
                    ├── slugify-core-1.2.0.pom.asc
                    ├── slugify-core-1.2.0.pom.md5
                    ├── slugify-core-1.2.0.pom.sha1
                    ├── slugify-core-1.2.0.jar
                    ├── slugify-core-1.2.0.jar.asc
                    ├── slugify-core-1.2.0.jar.md5
                    ├── slugify-core-1.2.0.jar.sha1
                    ├── slugify-core-1.2.0-sources.jar
                    ├── slugify-core-1.2.0-sources.jar.asc
                    ├── slugify-core-1.2.0-sources.jar.md5
                    ├── slugify-core-1.2.0-sources.jar.sha1
                    ├── slugify-core-1.2.0-javadoc.jar
                    ├── slugify-core-1.2.0-javadoc.jar.asc
                    ├── slugify-core-1.2.0-javadoc.jar.md5
                    └── slugify-core-1.2.0-javadoc.jar.sha1
~~~

Cấu trúc trong ZIP phải bắt đầu từ thư mục `com/` theo ví dụ, không được bọc thêm một thư mục ngoài như `bundle-root/com/...` nếu điều đó làm sai root Maven layout. Khi mở archive, Portal phải nhìn thấy trực tiếp cây groupId/artifactId/version.

### 3.2. Một bundle có thể chứa nhiều component

Archive có thể chứa nhiều component hoặc nhiều version, mỗi tọa độ có đường dẫn riêng. Ví dụ:

~~~text
com/example/libs/slugify-core/1.2.0/...
com/example/libs/slugify-json/1.2.0/...
com/example/platform/logging-api/3.1.0/...
~~~

Mỗi component vẫn phải có đầy đủ POM, artifact, checksum và chữ ký theo yêu cầu. Không gom các file từ nhiều tọa độ vào cùng một thư mục version.

### 3.3. Định dạng và giới hạn archive

Theo hướng dẫn upload hiện tại của Sonatype:

- Portal hỗ trợ các định dạng archive phổ biến, ví dụ `.zip` và `.tar.gz`.
- Mỗi publishing request chỉ tải lên **một archive**.
- Một archive có thể chứa nhiều component.
- Kích thước archive tối đa là **1 GB**.

Nếu upload thất bại hoặc không tạo deployment, kiểm tra archive nhỏ hơn giới hạn và giải nén được bằng công cụ local. Nếu file hợp lệ, nhỏ hơn 1 GB nhưng vẫn không upload được, lưu screenshot/log/các bước tái hiện và liên hệ Central Support.

## 4. Đóng gói archive trên máy local

### 4.1. Kiểm tra cây thư mục trước khi nén

Giả sử thư mục staging là `bundle-root`, bên trong có thư mục `com/` ở ngay cấp đầu tiên. Kiểm tra cấu trúc:

~~~powershell
Get-ChildItem -Recurse .\bundle-root
~~~

Xác nhận các file trong từng thư mục version:

- Có POM và tọa độ đúng.
- Có JAR chính, sources và Javadoc nếu packaging yêu cầu.
- Có `.md5` và `.sha1` cho từng file nội dung.
- Có `.asc` cho từng file nội dung.
- Không có private key, passphrase, Portal token, file tạm hoặc artifact không dự định publish.

### 4.2. Tạo ZIP trên Windows PowerShell

Từ thư mục chứa `bundle-root`, tạo ZIP với nội dung bên trong `bundle-root` làm root:

~~~powershell
Compress-Archive -Path .\bundle-root\* -DestinationPath .\central-bundle.zip -Force
~~~

Sau khi tạo, xem danh sách file:

~~~powershell
tar -tf .\central-bundle.zip
~~~

Nếu đầu ra bắt đầu bằng `com/example/...`, cấu trúc root phù hợp với ví dụ. Nếu đầu ra bắt đầu bằng `bundle-root/com/example/...`, hãy tạo lại ZIP từ nội dung bên trong `bundle-root`.

### 4.3. Tạo ZIP trên Linux/macOS

Có thể dùng:

~~~bash
cd bundle-root
zip -r ../central-bundle.zip .
cd ..
unzip -l central-bundle.zip
~~~

Không nén thư mục cha thay vì nội dung bên trong. Hãy giải nén thử ZIP vào một thư mục trống rồi xác nhận đường dẫn bắt đầu từ groupId.

### 4.4. Kiểm tra tính toàn vẹn cục bộ

Trước khi upload:

1. Giải nén ZIP sang thư mục mới.
2. So sánh cây file sau giải nén với cây staging.
3. Chạy kiểm tra checksum trên các artifact.
4. Dùng GPG verify cho từng cặp artifact và `.asc`.
5. Mở POM đã đóng gói để xác nhận metadata sau khi build.
6. Ghi nhận tên archive, kích thước, commit/tag và version release.

Không sửa artifact sau khi đã ký và tạo checksum. Nếu thay đổi bytes, phải tạo lại checksum và chữ ký cho file đó trước khi nén lại.

## 5. Tải bundle qua giao diện Central Publisher Portal

### 5.1. Mở chức năng Publish Component

Đăng nhập tại [Central Publisher Portal](https://central.sonatype.com/).

Có thể mở hộp thoại upload từ một trong các vị trí:

- Trong tab **Namespaces**, chọn namespace đã Verified rồi bấm **Publish Component**.
- Chọn liên kết **Publish** ở góc trên bên phải.
- Mở **Publishing Settings → Deployments**, sau đó bấm **Publish Component**.

Portal cần có ít nhất một namespace đã Verified để bắt đầu publish từ trang Namespaces. Nếu chưa có namespace, hoàn tất đăng ký và xác minh namespace trước.

### 5.2. Nhập thông tin deployment

Trong hộp thoại **Publish Component**:

1. Nhập **Deployment Name** để nhận diện lần upload.
2. Có thể đặt tên theo GAV, ví dụ `com.example.libs:slugify-core:1.2.0`.
3. Có thể nhập **Description** dài hơn để ghi release note ngắn, commit/tag hoặc mục đích deployment.
4. Kéo xuống cuối hộp thoại để tìm nút **Upload File**.

Deployment Name giúp phân biệt các lần upload trong trang Deployments. Nó không thay thế GAV nằm trong POM và Maven Repository Layout.

### 5.3. Chọn archive và bắt đầu upload

1. Bấm **Upload File**.
2. Chọn `central-bundle.zip` hoặc archive đã chuẩn bị trên máy.
3. Xác nhận file được chọn đúng, có kích thước dưới 1 GB.
4. Bấm **Publish Component** trong hộp thoại để bắt đầu upload.
5. Chờ Portal nhận file và tạo deployment.

Một lần upload nhận một archive. Nếu cần phát hành nhiều component cùng đợt, đặt các tọa độ của chúng trong cùng archive theo Maven Repository Layout.

~~~mermaid
sequenceDiagram
    participant U as Publisher
    participant UI as Central Portal UI
    participant V as Validation Service
    participant C as Maven Central
    U->>UI: Mở Publish Component
    U->>UI: Nhập Deployment Name / Description
    U->>UI: Upload ZIP hoặc tar.gz
    UI->>V: Tạo deployment
    V-->>UI: Deployment ID và trạng thái
    UI-->>U: Hiển thị deployment card
    U->>UI: Refresh / xem Validation Results
    V-->>UI: VALIDATED hoặc FAILED
    alt Validation thành công
        U->>UI: Chọn Publish
        UI->>C: Đồng bộ component
        C-->>UI: PUBLISHED
    else Validation thất bại
        U->>UI: Đọc lỗi, sửa bundle local
        U->>UI: Tạo deployment mới
    end
~~~

## 6. Theo dõi validation trên trang Deployments

### 6.1. Deployment card và nút Refresh

Sau khi upload được chấp nhận, Portal tạo deployment và bắt đầu validation. Trên trang **Deployments**, tìm deployment vừa tạo bằng tên hoặc thời điểm upload.

- Bấm **Refresh** để tải trạng thái mới nhất.
- Quan sát trạng thái deployment.
- Mở cột **Validation Results** ở phía bên phải của deployment card nếu có lỗi.
- Chờ validation hoàn tất trước khi quyết định publish.

Theo hướng dẫn Portal, validation thường mất không quá vài phút, nhưng thời gian thực tế phụ thuộc vào kích thước bundle và tình trạng dịch vụ. Không coi việc trình duyệt báo upload hoàn tất là bằng chứng validation đã thành công.

### 6.2. Hiểu trạng thái deployment

Các trạng thái trong tài liệu Portal Publisher có ý nghĩa:

| Trạng thái | Ý nghĩa | Việc tiếp theo |
| --- | --- | --- |
| `PENDING` | Bundle đã upload và đang chờ validation xử lý | Chờ và refresh |
| `VALIDATING` | Validation service đang kiểm tra component | Chờ kết quả |
| `VALIDATED` | Bundle đạt validation, chờ người dùng publish thủ công | Review rồi bấm Publish |
| `PUBLISHING` | Portal đang đồng bộ artifact lên Maven Central | Chờ hoàn tất |
| `PUBLISHED` | Artifact đã được publish thành công | Kiểm tra repository và consumer |
| `FAILED` | Upload/validation/publish gặp lỗi | Xem chi tiết lỗi và xử lý |

Giao diện có thể trình bày trạng thái bằng nhãn hoặc thông báo khác nhau theo phiên bản Portal. Ý nghĩa của trạng thái là điều cần theo dõi; nếu không chắc, mở chi tiết deployment hoặc tài liệu trạng thái hiện hành.

### 6.3. Đọc Validation Results

Nếu trạng thái là `FAILED`, mở **Validation Results** và phân loại lỗi:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Layout | Thiếu thư mục groupId hoặc sai artifactId/version path | Sửa cây thư mục Maven Repository Layout |
| POM | Thiếu name, description, URL, license, developer hoặc SCM | Sửa POM nguồn và build lại |
| Sources/Javadoc | Thiếu sources/Javadoc JAR cho packaging `jar` | Cấu hình plugin tạo và attach hai JAR |
| Checksum | Thiếu `.md5`/`.sha1` hoặc hash không khớp | Tạo checksum từ đúng bytes cuối cùng |
| Signature | Thiếu `.asc` hoặc chữ ký không hợp lệ | Ký lại từng file nội dung và verify |
| Namespace/coordinates | groupId không thuộc namespace được xác minh | Kiểm tra namespace và GAV |
| Archive | ZIP hỏng, sai root hoặc vượt giới hạn | Tạo archive mới và giải nén thử local |

Sau khi sửa, build lại các file liên quan, tạo checksum/chữ ký mới và nén thành archive mới. Trên Portal, bấm **Publish Component** để tạo deployment mới và upload bundle đã sửa. Không kỳ vọng deployment FAILED tự thay thế nội dung bằng lần upload khác.

## 7. Publish deployment đã validated

### 7.1. Review trước khi bấm Publish

Khi deployment chuyển sang `VALIDATED` và không còn lỗi:

- Xác nhận Deployment Name và mô tả đúng release.
- Xem lại GAV và danh sách component thuộc deployment.
- Kiểm tra version là release dự kiến, không nhầm candidate hoặc bản thử.
- Xác nhận người phê duyệt release đã xem kết quả validation.
- Đảm bảo đây là deployment muốn phát hành công khai.

Nếu deployment không đúng hoặc không muốn tiếp tục, dùng thao tác **Drop** nếu Portal hiển thị cho deployment chưa publish. Thao tác này loại deployment đang chờ; nó không phải cơ chế xóa một version đã phát hành công khai.

### 7.2. Bấm Publish

Trong deployment card đã validated:

1. Bấm **Publish**.
2. Xác nhận nếu Portal hiển thị hộp thoại yêu cầu xác nhận.
3. Theo dõi trạng thái `PUBLISHING`.
4. Chờ chuyển sang `PUBLISHED`.

Thao tác Publish đồng bộ component lên Maven Central. Nếu trạng thái chuyển sang FAILED, đọc thông báo lỗi thay vì upload lại cùng archive một cách mù quáng.

**Sau khi published, component trên Maven Central là bất biến:** không thể thay bytes, sửa metadata hoặc xóa version đã phát hành theo quy trình thông thường. Nếu có lỗi trong release, tạo version mới, ví dụ `1.2.1`, rồi hướng dẫn consumer nâng cấp.

## 8. Kiểm chứng sau publish

### 8.1. Tải artifact từ repository

Sau khi Portal báo `PUBLISHED`, kiểm tra POM/JAR theo đường dẫn Maven Repository Layout.

Với GAV `com.example.libs:slugify-core:1.2.0`, đường dẫn repository tương ứng:

~~~text
https://repo1.maven.org/maven2/com/example/libs/slugify-core/1.2.0/
~~~

Có thể kiểm tra POM bằng trình duyệt hoặc lệnh:

~~~bash
curl -fI https://repo1.maven.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

GAV ví dụ ở đây chỉ minh họa. Thay bằng tọa độ đã publish thật.

### 8.2. Thử consumer độc lập

Tạo project Maven hoặc Gradle nhỏ ở thư mục khác, khai báo GAV release và chạy build từ cache sạch hoặc môi trường CI mới.

Maven:

~~~xml
<dependency>
  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Gradle:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

Consumer test cần compile và gọi được API công khai ở runtime. Với thư viện có dependency bắc cầu, kiểm tra chúng cũng được resolve từ repository công khai.

### 8.3. Phân biệt publish thành công và search đã index

Portal báo `PUBLISHED` là bằng chứng deployment đã được đồng bộ lên Central. Kết quả tìm kiếm trên Central Search có thể xuất hiện chậm hơn do chỉ mục cập nhật riêng.

Nếu chưa tìm thấy ngay trên giao diện Search:

- Kiểm tra POM/JAR trực tiếp theo repository path.
- Thử resolve dependency bằng Maven/Gradle.
- Chờ chỉ mục cập nhật rồi tìm lại.
- Nếu repository path cũng không truy cập được sau khoảng thời gian hợp lý, lưu deployment ID và liên hệ Central Support.

Không kết luận release thất bại chỉ vì kết quả Search chưa xuất hiện tức thời.

## 9. Lỗi thường gặp khi upload bằng Portal UI

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không thấy Publish Component | Chưa có namespace Verified hoặc đang ở sai khu vực Portal | Kiểm tra Namespaces, quyền account và tab Deployments |
| Upload xong nhưng không có deployment | Archive hỏng, quá 1 GB hoặc lỗi upload | Giải nén thử local, kiểm tra kích thước, lưu log/screenshot |
| Portal báo sai Maven layout | ZIP có thêm thư mục bao ngoài hoặc groupId path sai | Mở ZIP và kiểm tra root phải bắt đầu từ groupId |
| Một component trong bundle fail | Một tọa độ có POM/artifact/checksum/signature không hợp lệ | Xem Validation Results theo component và version |
| Thiếu checksum | Không có `.md5` hoặc `.sha1` cho file nội dung | Tạo checksum đúng từ bytes cuối cùng |
| Thiếu chữ ký | Không có `.asc` cho POM/JAR/attached artifact | Ký từng file và đóng bundle mới |
| POM bị từ chối | Metadata bắt buộc thiếu hoặc sai GAV | Sửa POM nguồn, không sửa file đã ký trong ZIP |
| Namespace không hợp lệ | groupId ngoài namespace hoặc account thiếu quyền | Xác minh namespace/organization permission |
| Deployment vẫn VALIDATING | Validation chưa hoàn tất hoặc dịch vụ đang xử lý | Bấm Refresh, chờ thêm và kiểm tra Central Status nếu kéo dài |
| Deployment FAILED | Validation phát hiện lỗi | Đọc Validation Results, sửa ở local và upload deployment mới |
| Không có nút Publish | Deployment chưa VALIDATED, đã FAILED hoặc đã PUBLISHED | Kiểm tra trạng thái và chi tiết deployment |
| Portal báo PUBLISHED nhưng Search chưa thấy | Chỉ mục tìm kiếm chưa cập nhật | Kiểm tra trực tiếp repository path và thử consumer |
| Upload lại nhưng vẫn thấy lỗi cũ | Đang xem deployment cũ hoặc upload nhầm archive | So sánh Deployment Name, thời gian và tạo deployment mới |
| Release đã public nhưng phát hiện lỗi | Artifact công khai bất biến | Phát hành version mới và cung cấp hướng dẫn nâng cấp |

## 10. Checklist trước khi tải bundle

### Chuẩn bị release

- [ ] Namespace đã Verified và account có quyền publish.
- [ ] GAV chính xác, version không kết thúc bằng `-SNAPSHOT`.
- [ ] POM có đầy đủ metadata bắt buộc và dependencies đúng.
- [ ] JAR chính được build từ commit/tag đã kiểm thử.
- [ ] Sources/Javadoc JAR có mặt nếu packaging yêu cầu.
- [ ] Mỗi file nội dung có `.md5` và `.sha1` hợp lệ.
- [ ] Mỗi file nội dung có chữ ký `.asc` tương ứng.
- [ ] Checksum và chữ ký được tạo sau khi nội dung artifact đã cố định.

### Bundle

- [ ] ZIP/tar.gz giải nén được.
- [ ] Root archive theo Maven Repository Layout, không có thư mục bao ngoài sai.
- [ ] Mỗi component có thư mục groupId/artifactId/version riêng.
- [ ] Không có secret, token, private key hoặc file build tạm.
- [ ] Archive dưới 1 GB.
- [ ] Đã giải nén thử và so sánh với staging.

### Portal và publish

- [ ] Deployment Name mô tả đúng GAV/release.
- [ ] Upload đúng archive đã kiểm tra.
- [ ] Đã theo dõi validation bằng Refresh.
- [ ] Validation Results không có lỗi.
- [ ] Đã review deployment trước khi bấm Publish.
- [ ] Trạng thái cuối là `PUBLISHED`.
- [ ] Đã kiểm tra POM/JAR trên repository và thử consumer Maven/Gradle.

## 11. Bài tập thực hành

1. Tạo bundle ZIP cho một component có GAV giả định `com.example.libs:demo-api:1.0.0`. Chuyển groupId thành đường dẫn thư mục Maven Repository Layout.
2. Liệt kê các file cần có trong thư mục version: POM, JAR, sources, Javadoc, checksum và chữ ký. Đánh dấu file nào cần `.asc`, file nào cần `.md5` và `.sha1`.
3. Tạo một ZIP có thư mục bao ngoài sai, mở danh sách archive và giải thích vì sao Portal có thể không tìm được Maven layout.
4. Thực hiện upload bundle thử nghiệm trên Central Publisher Portal. Ghi lại Deployment Name, thời điểm upload và deployment state.
5. Tạo một candidate thiếu sources hoặc chữ ký trong môi trường thử nghiệm, quan sát Validation Results và giải thích cách sửa bundle.
6. Với deployment đã `VALIDATED`, mô tả các bước review trước khi bấm Publish.
7. Sau khi publish một component thử nghiệm, tạo consumer Maven và Gradle để kiểm tra dependency resolve, compile và runtime.
8. Giải thích vì sao một deployment `PUBLISHED` nhưng chưa xuất hiện ngay trong Central Search vẫn có thể đã được đồng bộ thành công.

## 12. Câu hỏi tự đánh giá

1. Central Publisher Portal nhận loại file nào khi publish bằng giao diện? Vì sao không nên upload riêng JAR?
2. Với GAV `org.example:sample:2.0.0`, đường dẫn Maven Repository Layout được tạo như thế nào?
3. Một archive có thể chứa nhiều component không? Mỗi publishing request được tải lên bao nhiêu archive và giới hạn kích thước là bao nhiêu?
4. Những thành phần nào cần được chuẩn bị trước khi upload: POM, sources/Javadoc, checksum hay chữ ký?
5. Nút Publish Component trong hộp thoại upload khác nút Publish trên deployment đã validated như thế nào?
6. Validation Results cung cấp thông tin gì khi deployment FAILED?
7. Vì sao cần tạo deployment mới sau khi sửa bundle?
8. `PUBLISHED` khác `VALIDATED` như thế nào?
9. Nếu release đã public nhưng có lỗi, tại sao phải phát hành version mới?
10. Làm thế nào để kiểm tra artifact đã tải được ngay cả khi Central Search chưa cập nhật?

## Tài liệu tham khảo

- Sonatype — [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): giao diện Publish Component, Deployment Name, Upload File, định dạng archive, Maven Repository Layout và giới hạn 1 GB.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results, Publish/Drop và luồng phát hành.
- Sonatype — [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): định nghĩa trạng thái deployment như PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED và FAILED.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksum, GPG/PGP signature và POM metadata.
- Sonatype — [Maven Central Publishing Limits](https://central.sonatype.org/publish/publishing-limits/): giới hạn publishing hiện hành.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo token cho quy trình upload tự động nếu sau này tích hợp CI.
- Apache Maven — [Maven Repository Layout](https://maven.apache.org/repositories/layout.html): quy tắc chuyển tọa độ GAV thành cấu trúc thư mục repository.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): chính sách bất biến của artifact đã publish.

