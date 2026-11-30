# Rà soát tệp công khai để phát hiện bí mật hoặc dữ liệu nội bộ

Một thư viện JVM được phát hành lên Maven Central sẽ trở thành nội dung công khai mà consumer có thể tải xuống, lưu cache và phân tích độc lập. Vì vậy, kiểm tra bảo mật phải bao phủ **đúng tập file sẽ được publish**, gồm JAR chính, sources JAR, Javadoc JAR, POM, Gradle Module Metadata nếu có, các classifier bổ sung và toàn bộ deployment bundle.

Quét source repository là cần thiết nhưng chưa đủ. Build có thể đưa secret hoặc dữ liệu nội bộ vào resource đã filter, file cấu hình được generate, Javadoc, manifest hoặc archive đóng gói. Ngược lại, một secret scanner có thể bỏ qua chuỗi nằm trong binary hoặc không nhận ra dữ liệu nội bộ chỉ có ý nghĩa với tổ chức. Cần kết hợp scanner tự động, rà soát cấu trúc archive và review thủ công metadata cùng các file sẽ công khai.

Bài học thuộc chương **An toàn chuỗi cung ứng** trong quy trình phân phối thư viện JVM lên Maven Central. Mục tiêu là phát hiện và loại bỏ credentials, private key, endpoint nội bộ, dữ liệu khách hàng, thông tin vận hành và dấu vết build trước khi tạo release. Bài cũng hướng dẫn cách chặn lỗi trong CI/CD và xử lý sự cố khi thông tin nhạy cảm đã được phát hành.

Sau bài học, bạn có thể:

- Xác định toàn bộ file và metadata có thể được consumer tải từ một deployment.
- Nhận diện secret, dữ liệu cá nhân, thông tin khách hàng và dấu vết hạ tầng nội bộ.
- Kiểm tra riêng POM, JAR, sources, Javadoc, manifest, resource và classifier bổ sung.
- Quét source repository, Git history, thư mục staging và archive cuối cùng.
- Dùng Gitleaks hoặc secret scanner được tổ chức phê duyệt, kết hợp quy tắc riêng cho dữ liệu nội bộ.
- Thiết lập release gate và lưu bằng chứng kiểm tra mà không làm lộ giá trị secret trong log.
- Xử lý false positive, loại bỏ dữ liệu nhạy cảm và ứng phó khi secret đã lọt vào artifact công khai.

## 1. Xác định ranh giới dữ liệu sắp công khai

Trước khi quét, cần biết chính xác Publisher sẽ upload những file nào. Maven Central không chỉ nhận JAR. Một release thông thường có thể chứa:

~~~text
com/acme/codec/codec-core/1.4.0/
├── codec-core-1.4.0.pom
├── codec-core-1.4.0.jar
├── codec-core-1.4.0-sources.jar
├── codec-core-1.4.0-javadoc.jar
├── codec-core-1.4.0.pom.asc
├── codec-core-1.4.0.jar.asc
├── codec-core-1.4.0-sources.jar.asc
├── codec-core-1.4.0-javadoc.jar.asc
├── codec-core-1.4.0.pom.sha1
├── codec-core-1.4.0.jar.sha1
└── ...
~~~

Tùy build tool và cấu hình, bundle có thể còn có Gradle Module Metadata (`.module`), SBOM, artifact có classifier, file checksum bổ sung hoặc metadata khác. Không giả định danh sách file chỉ gồm bốn file chính.

Sonatype yêu cầu POM, metadata mô tả dự án, sources/Javadoc cho project có packaging khác `pom`, checksum và chữ ký GPG/PGP theo yêu cầu hiện hành. Các file được yêu cầu để phân phối không đồng nghĩa nội dung bên trong đã được kiểm tra về secret hoặc dữ liệu nội bộ. Sonatype cũng nói rõ họ không đánh giá nội dung source code hay Javadoc trong quá trình validation. Vì vậy, publisher phải tự rà soát nội dung trước khi upload.

Nguồn: [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/).

### Tạo danh sách file thực tế

Với Maven Central Publishing Plugin, có thể cấu hình tạo bundle nhưng bỏ qua bước upload để review trước. Tùy công cụ, hãy tìm thư mục staging và file ZIP đầu ra của build.

Ví dụ kiểm tra archive:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Với Gradle hoặc pipeline tự đóng gói, liệt kê đúng thư mục output của publication và bundle tương ứng:

~~~bash
find build/publications build/staging -type f -print
unzip -l build/central-bundle.zip
~~~

Các đường dẫn trên là ví dụ; dùng đúng output directory của dự án. Danh sách file cần được review sau bước build cuối cùng, bởi plugin có thể tạo thêm artifact, classifier hoặc metadata mà source tree không hiển thị trực tiếp.

Một release chỉ được chuyển sang bước upload khi đã xác định được tập file cuối cùng và có người chịu trách nhiệm duyệt danh sách đó.

## 2. Phân loại dữ liệu trước khi tìm kiếm

Không phải mọi thông tin trong artifact đều là bí mật. Một số metadata được yêu cầu để consumer nhận diện và sử dụng thư viện. Cần phân biệt nội dung công khai có chủ đích với dữ liệu nội bộ không được phát hành.

| Nhóm | Ví dụ | Cách xử lý trước publish |
| --- | --- | --- |
| Credentials và secret | Password, API token, cloud access key, database URL có password, OAuth client secret | Loại bỏ; nếu là secret thật đã từng được dùng thì thu hồi/rotate |
| Khóa riêng | SSH private key, TLS private key, GPG/PGP private key, signing keystore | Tuyệt đối không đưa vào source JAR, resource hoặc bundle |
| Endpoint nội bộ | Hostname nội bộ, private service URL, admin endpoint, internal repository URL | Thay bằng endpoint public được phê duyệt hoặc loại bỏ nếu không cần |
| Dữ liệu khách hàng | Email, số điện thoại, tenant ID, account ID, request/response production | Loại bỏ hoặc thay bằng dữ liệu tổng hợp/ẩn danh đã được phê duyệt |
| Dữ liệu vận hành | Log, stack trace, heap dump, thread dump, database dump, crash report | Không phát hành nếu không phải deliverable đã được duyệt |
| Dấu vết môi trường build | Absolute path, username runner, tên máy, CI URL, tên cluster, internal IP | Loại bỏ nếu tiết lộ hạ tầng hoặc danh tính nội bộ |
| Metadata dự án được phép công khai | GAV, tên, mô tả, license, URL dự án, SCM URL, developer contact đã duyệt | Giữ theo chính sách công bố của dự án |

Một chuỗi giống email hoặc hostname chưa chắc là dữ liệu nhạy cảm. Ví dụ, email liên hệ của maintainer có thể được chủ động công khai trong POM; URL GitHub của dự án có thể là metadata cần thiết. Ngược lại, một địa chỉ email nội bộ, URL có credential hoặc link tới hệ thống quản trị private có thể tiết lộ thông tin tổ chức.

Hãy phân loại theo chính sách công bố của tổ chức và chủ sở hữu dữ liệu, không dựa vào việc scanner có cảnh báo hay không.

## 3. Rà soát từng loại file sẽ được phát hành

### POM và metadata Maven

POM thường công khai:

- `groupId`, `artifactId`, `version` và `packaging`.
- `name`, `description` và `url`.
- `licenses`, `developers` và `scm`.
- Dependency và dependency management.
- Các metadata phục vụ consumer phân giải component.

Kiểm tra kỹ các phần sau:

| Phần POM | Rủi ro thường gặp |
| --- | --- |
| `scm.connection` | URL Git nội bộ, hostname private, đường dẫn repository không được phép công bố |
| `scm.developerConnection` | SSH URL chứa username nội bộ hoặc trỏ tới server chỉ dùng trong công ty |
| `developers.email` | Địa chỉ cá nhân hoặc email nội bộ chưa được phép công bố |
| `repositories` và `pluginRepositories` | Internal Nexus/Artifactory, URL có username/password hoặc token |
| `distributionManagement` | Endpoint deploy private, URL có credential hoặc thông tin topology |
| `properties` | Token được truyền nhầm, đường dẫn workspace, tên cluster hoặc cấu hình môi trường |
| `dependencies` | Tọa độ module nội bộ, version hoặc repository không được consumer public truy cập |

Sonatype yêu cầu thông tin developer và SCM trong POM. Tài liệu cũng nêu SCM URL không nhất thiết phải truy cập công khai; publisher có thể dùng giá trị phù hợp với chính sách dự án. Vì thế, đừng đưa private URL hoặc credentials vào POM chỉ để điền đủ metadata. Dùng giá trị đã được duyệt, hoặc mô tả rằng SCM không công khai theo hướng dẫn của tổ chức.

Ví dụ POM cần được xem xét:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme/codec.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/codec.git</developerConnection>
    <url>https://github.com/acme/codec</url>
</scm>

<repositories>
    <repository>
        <id>company-internal</id>
        <url>https://maven.internal.example/repository/releases</url>
    </repository>
</repositories>
~~~

Trong ví dụ, URL repository nội bộ là dữ liệu minh họa cần xem xét. Nếu consumer public không cần repository này, không đưa nó vào POM đã publish. Đặc biệt, không để URL theo dạng `https://user:password@host/...` hoặc token nằm trong query string.

### JAR chính và resource

JAR chứa bytecode và resource đã đóng gói. Hãy kiểm tra:

- `application.yml`, `application.properties`, `*.conf`, `*.json`, `*.xml`.
- File mẫu cấu hình, logging config và service descriptor.
- `META-INF/MANIFEST.MF` và các file build-info.
- File license, notice và tài liệu được copy vào resource.
- Class chứa constant string, endpoint hoặc cấu hình mặc định.
- File `.env`, keystore, certificate, database, dump hoặc file debug bị đóng gói nhầm.

Các tình huống thường gặp:

- Resource filtering đã thay placeholder bằng secret của môi trường CI.
- Resource profile production được copy vào JAR thay vì cấu hình mẫu.
- Test resource hoặc fixture chứa dữ liệu production bị đưa vào main source set.
- Manifest chứa absolute path hoặc thông tin runner.
- Một file cấu hình có hostname nội bộ được dùng làm default endpoint.

Không đưa cấu hình production hoặc secret vào resource của thư viện. Nếu consumer cần cấu hình, cung cấp ví dụ với placeholder rõ ràng như `YOUR_API_TOKEN` và giải thích cách truyền secret qua runtime configuration hoặc secret manager.

### Sources JAR

Sources JAR thường chứa source code của main source set. Rà soát:

- Comment và TODO có chứa password, token hoặc URL nội bộ.
- Ví dụ trong README, sample code và JavaDoc comment.
- Test fixture hoặc file mẫu bị đóng gói nhầm.
- Đường dẫn tuyệt đối, tên user, email nội bộ hoặc tên môi trường.
- Các file source được generate từ template có giá trị môi trường đã được thay thế.

Một source file không chứa secret trong repository vẫn có thể chứa secret sau khi code generation hoặc resource filtering. Vì vậy, quét source JAR sau khi build là bước bắt buộc.

### Javadoc JAR

Javadoc có thể công khai nhiều thông tin hơn dự kiến:

- Ví dụ request/response có token hoặc dữ liệu khách hàng.
- Link tới wiki, dashboard, issue tracker hoặc tài liệu nội bộ.
- `@author`, email và đường dẫn source nội bộ.
- Snippet cấu hình production.
- Thông báo exception hoặc stack trace được copy từ môi trường thật.
- Generated HTML chứa comment, metadata hoặc đường dẫn build.

Rà soát HTML sau khi generate, không chỉ kiểm tra Javadoc comment trong source. Link tới tài liệu nội bộ nên được thay bằng trang public phù hợp hoặc loại bỏ.

### Classifier và artifact bổ sung

Các file có classifier như `tests`, `test-fixtures`, `all`, `sources`, `javadoc`, `debug` hoặc artifact native có thể mang dữ liệu không dự kiến.

Trước publish, hỏi rõ:

- Consumer public có cần file này không?
- File có chứa test data, log, fixture hoặc file cấu hình không?
- Có chứa binary hoặc debug symbol tiết lộ thông tin nội bộ không?
- Nội dung có quyền được phân phối công khai không?

Không giữ classifier chỉ vì build plugin tự tạo ra. Mọi file được thêm vào bundle cần có mục đích phân phối và owner review.

### Chữ ký và checksum

File chữ ký `.asc` công khai chứa chữ ký GPG/PGP của file phát hành; đây là chữ ký để consumer xác minh tính toàn vẹn và danh tính khóa ký. Nó không phải private key.

Phân biệt rõ:

- `codec-core-1.4.0.jar.asc`: chữ ký công khai của JAR, thường cần có trong deployment.
- File chứa `BEGIN PGP PRIVATE KEY BLOCK`: khóa riêng, không được đưa vào bundle.
- Checksum `.md5`, `.sha1`, `.sha256`, `.sha512`: giá trị kiểm tra nội dung, không thay thế việc scan nội dung file.

Sonatype yêu cầu chữ ký `.asc` cho các file được deploy và không yêu cầu checksum cho file `.asc`. Không xóa chữ ký công khai chỉ vì thấy phần mở rộng `.asc`; hãy kiểm tra chính xác đó là chữ ký hay private key.

## 4. Quét source repository và lịch sử Git

Secret có thể bị xóa khỏi working tree nhưng vẫn tồn tại trong commit history. Quét hai phạm vi khác nhau:

1. **Current files:** phát hiện secret còn trong source và file hiện tại.
2. **Git history:** phát hiện secret từng được commit, kể cả đã xóa ở commit sau.

GitHub Secret Scanning và Push Protection có thể ngăn một số loại secret được hỗ trợ đi vào repository. Push Protection chặn push chứa credential được nhận diện, nhưng không thay thế việc kiểm tra artifact được build ra, và không bao phủ mọi loại dữ liệu nội bộ.

Ví dụ quét Git history bằng Gitleaks:

~~~bash
gitleaks git --redact \
  --report-format sarif \
  --report-path security/gitleaks-history.sarif \
  .
~~~

Quét file hiện tại:

~~~bash
gitleaks dir --redact \
  --report-format sarif \
  --report-path security/gitleaks-working-tree.sarif \
  .
~~~

Tùy phiên bản Gitleaks, các lệnh và cờ có thể thay đổi; pin phiên bản scanner trong CI và kiểm tra `gitleaks --help` trước khi áp dụng. Gitleaks hỗ trợ chế độ `git`, `dir` và `stdin`, đồng thời hỗ trợ custom rules. Report có thể xuất ra JSON, CSV, JUnit hoặc SARIF. Dùng chế độ redact để tránh in giá trị secret vào log hoặc report không được bảo vệ.

Một lưu ý vận hành: README hiện tại của Gitleaks mô tả dự án là feature complete và chỉ nhận thay đổi bảo mật trong tương lai. Tổ chức cần đánh giá vòng đời và chính sách cập nhật scanner, đồng thời có thể chọn công cụ khác đã được phê duyệt. Không coi tên công cụ là bằng chứng rằng mọi dạng secret đều được phát hiện.

Nguồn: [Gitleaks — README and CLI usage](https://github.com/gitleaks/gitleaks).

## 5. Quét chính deployment bundle sau khi build

Đây là bước quan trọng nhất trước upload. Quét source tree không phát hiện được mọi dữ liệu được build plugin, annotation processor, resource filtering hoặc packaging task đưa vào archive.

Nếu Gitleaks được dùng để quét archive, bật archive traversal rõ ràng. Mặc định `--max-archive-depth` bằng 0, nghĩa là không duyệt archive bên trong. Ví dụ:

~~~bash
gitleaks dir --redact \
  --max-archive-depth 3 \
  --report-format sarif \
  --report-path security/gitleaks-bundle.sarif \
  target/central-publishing
~~~

Đường dẫn cuối cùng phải là thư mục staging hoặc bundle được tạo bởi release build. `--max-archive-depth` cho phép scanner mở archive lồng nhau như ZIP/TAR; điều này hữu ích khi bundle ZIP chứa JAR, còn JAR cũng là một archive.

Nếu công cụ hoặc định dạng binary không được scanner phân tích đầy đủ, hãy bổ sung bước giải nén và kiểm tra riêng. Đặc biệt, `.class` là bytecode nhị phân; một text scanner không thể được xem là bằng chứng tuyệt đối rằng constant string trong mọi class đều sạch. Với class hoặc native library đáng ngờ, kiểm tra constant pool/strings hoặc dùng công cụ phân tích binary phù hợp.

Gitleaks mô tả archive scanning và giới hạn độ sâu trong [Archive Scanning](https://github.com/gitleaks/gitleaks#archive-scanning).

### Kiểm tra danh sách file và cấu trúc archive

Trước khi scan nội dung, liệt kê file:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Sau đó, kiểm tra riêng các archive chính:

~~~bash
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.jar
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-sources.jar
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-javadoc.jar
~~~

Đường dẫn trên là ví dụ Maven Repository Layout. Kiểm tra các file có tên bất thường, file cấu hình, database, log, dump, keystore hoặc file không thuộc release manifest.

Có thể trích xuất archive vào thư mục staging tạm thời và chạy scanner trên nội dung đã giải nén. Giữ thư mục này trong vùng làm việc riêng của CI, xóa theo chính sách sau khi review và không đưa report scan vào publication bundle.

## 6. Tìm endpoint nội bộ và dữ liệu tổ chức

Secret scanner thường nhận diện password/token theo pattern hoặc entropy. Nó có thể không biết hostname nào là nội bộ, email nào thuộc công ty hoặc tenant ID nào là dữ liệu khách hàng. Cần có bộ quy tắc bổ sung từ tổ chức.

Những loại thông tin nên tìm:

- Domain nội bộ như `*.corp.example`, `*.internal.example` hoặc suffix riêng của tổ chức.
- Private service URL, registry, artifact repository, admin console và dashboard.
- Dải IP private hoặc hostname chỉ phân giải trong VPN.
- Absolute path của developer workstation, CI runner hoặc workspace.
- Tên cluster, namespace, account, tenant, project nội bộ.
- Email, số điện thoại, tên khách hàng và mã định danh trong dữ liệu mẫu.
- Log, stack trace, request ID, session ID hoặc dữ liệu production.
- Link tới issue tracker, wiki, source browser hoặc ticket nội bộ.

Ví dụ, tổ chức có thể đặt các mẫu tìm kiếm riêng trong pipeline. Mẫu sau chỉ là minh họa; thay bằng domain, IP range và identifier policy thực tế của tổ chức:

~~~bash
rg -l -i --hidden \
  '(https?://[^[:space:]]*(corp|internal)\.example|@corp\.example|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY)' \
  extracted-publication/
~~~

Mẫu trên chỉ trả về đường dẫn file. Mở file có finding trong workspace hạn chế quyền để kiểm tra tại chỗ; không in toàn bộ dòng chứa giá trị nhạy cảm vào log CI hoặc report chia sẻ.

Pattern regex không thể thay thế danh mục domain/IP nội bộ đã được quản lý. Một địa chỉ IP private có thể xuất hiện trong tài liệu ví dụ hợp lệ, còn một hostname không có chữ `internal` vẫn có thể là hệ thống private. Hãy review kết quả theo context và owner.

### Rà soát metadata có thể công khai hợp lệ

Không phải mọi URL hoặc email đều phải xóa. POM cần metadata dự án, developer và SCM. Cần phân biệt:

| Giá trị | Có thể công khai khi | Không nên công khai khi |
| --- | --- | --- |
| Project URL | Trang dự án public đã được duyệt | URL dẫn tới dashboard/private portal |
| SCM connection | URL clone được tổ chức cho phép công bố | Chứa credential hoặc hostname private không được phép |
| Developer email | Maintainer đã đồng ý công bố địa chỉ liên hệ | Là địa chỉ cá nhân/nội bộ chưa được phê duyệt |
| Dependency coordinates | Component public có thể resolve | Tọa độ internal-only khiến consumer public không build được |
| Build commit SHA | Chính sách provenance cho phép công bố | Gắn với repository/commit không được phép tiết lộ |

Sonatype yêu cầu các trường POM như GAV, name, description, URL, license, developer và SCM. Tài liệu của họ cũng nói SCM URL không nhất thiết phải public. Hãy cung cấp metadata đúng nhưng đã được duyệt, thay vì đưa nguyên cấu hình từ môi trường nội bộ vào POM.

## 7. Kiểm tra dữ liệu mẫu, test fixture và tài liệu

Một thư viện thường chứa ví dụ và test fixture để consumer hiểu cách sử dụng. Đây cũng là nơi dễ lọt dữ liệu thật.

Không dùng dữ liệu production trong:

- JSON/XML/YAML request hoặc response mẫu.
- CSV/SQL fixture và database snapshot.
- Log hoặc stack trace dùng trong unit test.
- Screenshot, PDF, file đính kèm và tài liệu hướng dẫn.
- Sample configuration hoặc demo project.
- Javadoc code snippet và README.

Nếu cần dữ liệu minh họa, tạo dữ liệu tổng hợp không liên hệ với khách hàng thật. Không chỉ thay tên mà giữ nguyên email, số điện thoại, địa chỉ, access token hoặc identifier thật.

Kiểm tra nguồn đóng gói của resource. Với Maven, xem `resources` và profile/filter configuration. Với Gradle, kiểm tra `sourceSets`, `processResources`, custom `Copy`/`Jar` task và generated resources. Đặc biệt chú ý các task thay placeholder bằng environment variable trong CI.

## 8. Secret scanner không thay thế review quyền phân phối

Một artifact không có password vẫn có thể chứa dữ liệu không được phép công bố:

- Source code thuộc repository private nhưng chưa được phép open source.
- File third-party có license hoặc điều khoản phân phối không phù hợp.
- Dữ liệu khách hàng đã được ẩn một phần nhưng vẫn có thể tái nhận dạng.
- Nội dung từ vendor, tài liệu nội bộ hoặc mã nguồn của một nhóm khác.
- Endpoint và package name tiết lộ kiến trúc hoặc sản phẩm chưa công bố.

Vì vậy, review trước publish cần cả security owner và người chịu trách nhiệm source/license/data. Secret scanner chỉ hỗ trợ phát hiện pattern; nó không xác định quyền sở hữu trí tuệ hay quyền công bố dữ liệu.

## 9. Đặt release gate trong CI/CD

Release pipeline nên kiểm tra ở nhiều thời điểm. Mỗi bước bắt một lớp rủi ro khác nhau:

~~~mermaid
flowchart TD
    A["Checkout release source"] --> B["Scan Git history và working tree"]
    B --> C{"Có secret hoặc dữ liệu bị cấm?"}
    C -->|Có| X["Fail, xử lý finding"]
    C -->|Không| D["Build Maven/Gradle"]
    D --> E["Tạo JAR, sources, Javadoc và POM"]
    E --> F["Assemble Central bundle"]
    F --> G["Liệt kê và scan staging/bundle"]
    G --> H{"Artifact sạch và đúng manifest?"}
    H -->|Không| X
    H -->|Có| I["Review metadata và nội dung thủ công"]
    I --> J{"Owner phê duyệt?"}
    J -->|Không| X
    J -->|Có| K["Ký, checksum và upload"]
~~~

Một số nguyên tắc khi đưa scan vào pipeline:

- Scan source và Git history trước build.
- Scan thư mục staging sau khi mọi artifact được tạo.
- Scan archive cuối cùng với archive traversal được bật.
- Thêm custom rules cho domain, IP, email và identifier nội bộ.
- Fail pipeline khi có finding chưa được xử lý hoặc chưa được chấp nhận theo quy trình.
- Giữ report trong vùng CI có quyền truy cập hạn chế và bật redaction.
- Không upload report scan, log CI hoặc file tạm vào Maven Central.
- Chỉ cấp publishing token và signing key cho job release sau khi các bước kiểm tra đạt.
- Không cho pull request từ fork truy cập publishing secret.

GitHub Push Protection có thể chặn các loại credential được hỗ trợ trước khi push tới repository. OWASP khuyến nghị giới hạn quyền đọc secret trong CI/CD, tránh cấp credential dài hạn có phạm vi rộng, kiểm soát fork và dùng credential ngắn hạn hoặc secrets manager khi phù hợp. Các biện pháp này giảm rủi ro nhưng không thay thế scan final bundle.

Nguồn: [GitHub — Push Protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) và [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## 10. Xử lý finding và false positive

Khi scanner báo finding, không bỏ qua chỉ vì build đang gấp. Phân loại từng kết quả:

1. **Confirmed secret:** credential thật, có khả năng dùng được hoặc đã từng được dùng.
2. **Potential secret:** pattern đáng ngờ nhưng chưa xác định giá trị có quyền truy cập hay không.
3. **False positive:** chuỗi không phải credential, có bằng chứng rõ ràng.
4. **Approved public metadata:** email/URL/identifier đã được owner chấp thuận công khai.
5. **Internal data exposure:** không phải secret nhưng vẫn vi phạm chính sách công bố.

Với false positive, ghi nhận rule ID, file, lý do và người review. Nếu scanner hỗ trợ allowlist, chỉ cho phép finding cụ thể và có owner; không tắt rule rộng hoặc thêm một thư mục lớn vào ignore để pipeline xanh.

Không copy giá trị nghi là secret vào ticket, chat, log hoặc report công khai. Dùng file path, rule ID, fingerprint và vị trí để trao đổi. Report có thể chứa giá trị đã phát hiện, nên lưu trong vùng hạn chế quyền và dùng redaction.

### Nếu tìm thấy secret thật

- Dừng release và xác định secret có thật, thuộc hệ thống nào và ai quản lý.
- Nếu secret đã từng được commit hoặc đưa vào artifact chia sẻ, xem như có khả năng đã lộ.
- Thu hồi hoặc rotate credential theo quy trình của hệ thống sở hữu.
- Xóa secret khỏi source/config và chuyển sang secret manager hoặc runtime injection.
- Tạo lại build từ source sạch.
- Quét lại Git history, staging và final bundle.
- Lưu bằng chứng remediation mà không ghi giá trị secret vào report.

Chỉ xóa dòng chứa secret khỏi commit mới không làm credential cũ mất hiệu lực, cũng không xóa giá trị khỏi Git history hoặc artifact đã phát hành. OWASP khuyến nghị revoke/rotate secret đã lộ và xử lý bản sao trong hệ thống bị ảnh hưởng.

## 11. Nếu dữ liệu nhạy cảm đã được publish

Maven Central áp dụng mô hình artifact bất biến: component đã public không thể được publisher tự sửa hoặc xóa theo quy trình thông thường. Vì vậy, review trước upload là hàng rào đặc biệt quan trọng.

Nếu phát hiện secret trong artifact đã public:

1. Báo ngay cho security/incident response owner của tổ chức.
2. Thu hồi hoặc rotate secret bị lộ; ưu tiên chặn quyền truy cập đang còn hiệu lực.
3. Xác định GAV, version, file và thời điểm publish bị ảnh hưởng.
4. Đánh giá phạm vi dữ liệu và hệ thống có thể bị truy cập.
5. Thông báo các bên liên quan theo quy trình incident, privacy và legal của tổ chức.
6. Phát hành version mới đã loại bỏ dữ liệu nhạy cảm nếu cần tiếp tục phân phối component.
7. Liên hệ Sonatype Support để báo sự cố và hỏi quy trình phù hợp; không giả định rằng artifact public có thể bị xóa hoặc ghi đè.

Một version mới giúp consumer chuyển sang artifact sạch, nhưng không làm secret cũ mất hiệu lực. Phải rotate/revoke credential ở hệ thống nguồn. Với dữ liệu cá nhân hoặc dữ liệu khách hàng, thực hiện thêm quy trình xử lý sự cố và thông báo theo chính sách/pháp luật áp dụng.

Sonatype giải thích rõ component public không bị sửa hoặc xóa vì tính bất biến của Central. Hướng xử lý thông thường cho lỗi phát hành là tạo version mới; chính sách này nhằm bảo đảm mọi consumer tải cùng version nhận được cùng nội dung.

Nguồn: [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) và [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/).

## 12. Bài thực hành: rà soát một release bundle

Bài tập dùng project mẫu và dữ liệu giả lập. Không đưa token thật, customer data hoặc private key vào fixture.

Tạo một bundle thử nghiệm gồm:

~~~text
release-bundle/
├── com/acme/codec/codec-core/1.4.0/
│   ├── codec-core-1.4.0.pom
│   ├── codec-core-1.4.0.jar
│   ├── codec-core-1.4.0-sources.jar
│   └── codec-core-1.4.0-javadoc.jar
└── README-release.txt
~~~

Thực hiện:

1. Liệt kê tất cả file trong bundle và đối chiếu với release manifest.
2. Mở POM, kiểm tra GAV, developer, SCM, repository URL và properties.
3. Liệt kê nội dung JAR chính bằng `jar tf`.
4. Kiểm tra resource trong JAR, đặc biệt file YAML/Properties/XML/JSON và manifest.
5. Kiểm tra sources JAR để tìm comment, sample config, fixture và endpoint nội bộ.
6. Kiểm tra Javadoc JAR để tìm snippet, email, link và đường dẫn nội bộ.
7. Chạy Gitleaks trên Git history và working tree.
8. Chạy Gitleaks trên thư mục bundle với `--max-archive-depth` lớn hơn 0.
9. Chạy custom pattern scan cho internal domain, email, IP và identifier giả định.
10. Review các finding, ghi lại false positive có lý do và owner.
11. Sửa dữ liệu không được phép công bố, tạo lại artifact và scan lại.
12. Chỉ đánh dấu release sẵn sàng khi toàn bộ finding được xử lý và người có thẩm quyền duyệt.

### Câu hỏi tự kiểm tra

1. Vì sao quét source repository không đủ để chứng minh publication bundle sạch?
2. Sources JAR và Javadoc JAR có thể làm lộ những loại thông tin nào?
3. Vì sao cần kiểm tra cả POM và `scm.developerConnection`?
4. File `.asc` nào là chữ ký công khai và file nào là private key?
5. Vì sao checksum không thay thế secret scanning?
6. Gitleaks cần bật tùy chọn nào để quét archive lồng nhau?
7. Vì sao secret scanner có thể không phát hiện endpoint nội bộ hoặc dữ liệu khách hàng?
8. Push Protection có thay thế scan final JAR/bundle không?
9. Khi phát hiện token thật trong artifact, vì sao phải revoke/rotate thay vì chỉ xóa file?
10. Vì sao không thể giả định Maven Central sẽ xóa hoặc ghi đè version đã public?

## 13. Checklist trước khi upload Central Publisher Portal

### Phạm vi publication

- [ ] Có manifest liệt kê toàn bộ file sẽ được upload.
- [ ] Đã liệt kê nội dung Central bundle và các archive lồng nhau.
- [ ] JAR chính, sources, Javadoc và classifier bổ sung đã được kiểm tra.
- [ ] Không có file log, dump, database, keystore hoặc file tạm không thuộc release.
- [ ] Report scan không nằm trong publication bundle.

### Secret và dữ liệu nội bộ

- [ ] Source repository và Git history đã được quét.
- [ ] Final staging directory/bundle đã được quét sau build.
- [ ] Archive scanning được bật với độ sâu phù hợp.
- [ ] POM, resource, manifest, sources và Javadoc đã được review.
- [ ] Không có password, token, API key hoặc private key.
- [ ] Không có endpoint, IP, hostname hoặc repository nội bộ chưa được phép công bố.
- [ ] Không có customer data, production log, tenant identifier hoặc dữ liệu cá nhân chưa được duyệt.
- [ ] Custom rules cho domain/email/identifier nội bộ đã được áp dụng.
- [ ] False positive có bằng chứng, owner và phạm vi allowlist cụ thể.

### Quy trình và bằng chứng

- [ ] Scanner version được pin và cập nhật theo chính sách.
- [ ] Report đã redact secret và được lưu trong vùng hạn chế truy cập.
- [ ] Finding chưa xử lý làm release gate thất bại.
- [ ] Publishing token và signing key chỉ được cấp sau khi scan đạt.
- [ ] Có người chịu trách nhiệm review nội dung public.
- [ ] Release record lưu GAV, commit, danh sách file và kết quả scan.
- [ ] Đã có phương án rotate/revoke credential nếu phát hiện secret sau publish.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): file POM, metadata, sources/Javadoc, checksum và chữ ký GPG/PGP.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): review artifact được build tool tạo trước khi publish.
- [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): chính sách không sửa/xóa component đã public.
- [Sonatype Central — Can I change a component?](https://central.sonatype.org/faq/can-i-change-a-component/): xử lý version đã phát hành có lỗi.
- [GitHub — Push Protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection): ngăn credential được hỗ trợ đi vào repository.
- [Gitleaks — README](https://github.com/gitleaks/gitleaks): quét Git, thư mục, archive, custom rules và report.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý secret trong CI/CD, least privilege, rotation và remediation.

