# Tải lên component theo định dạng được API hỗ trợ

## 1. Tổng quan

Trong chuỗi build và phát hành, artifact được tạo bởi nhiều công cụ: Maven tạo JAR/POM, npm tạo package tarball, NuGet tạo NUPKG, PyPI tạo wheel hoặc source distribution, Helm đóng gói chart, còn Raw lưu các tệp phát hành tùy ý. Sonatype Nexus Repository cung cấp REST API để tự động hóa nhiều thao tác, trong đó có tải component lên hosted repository.

Điểm cần hiểu trước khi viết script là **không có một schema upload giống nhau cho mọi định dạng**. Endpoint component upload chung có thể nhận nhiều format, nhưng tên multipart field, metadata bắt buộc và số asset cho phép phụ thuộc format. Một số định dạng cần giao thức/client chuyên dụng; không thể thay thế bằng cách POST một file bất kỳ.

Bài học thuộc chương **API và tự động hóa**, trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release. Bài tập trung vào cách tra schema upload từ đúng instance, chọn phương thức upload phù hợp, gửi metadata và file, kiểm tra quyền, xác minh component sau khi upload và xử lý lỗi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Components REST API, HTTP PUT theo repository path và client chuyên dụng của format.
2. Tra cứu format và field upload mà Nexus instance thực tế hỗ trợ.
3. Gửi multipart/form-data với field đúng cho Maven, NuGet, npm, PyPI, Helm, Raw và Composer.
4. Xác định khi nào cần dùng Maven deploy plugin, npm CLI, Docker CLI, Twine hoặc NuGet CLI.
5. Cấp quyền upload tối thiểu trên hosted repository.
6. Kiểm tra HTTP response, component, asset, checksum và khả năng download lại.
7. Xử lý lỗi 400/401/403/404/405/409/413/415 một cách có hệ thống.

> **Phạm vi:** Bài dùng Nexus Repository 3 self-hosted. Các format/field được hỗ trợ có thể thay đổi theo phiên bản và edition. Dùng Swagger/OpenAPI đi kèm instance trước khi đưa script vào production. Ví dụ dùng HTTPS và credential lấy từ secret manager; không dùng admin credential.

## 2. Chọn đúng phương thức upload

Nexus có ba con đường chính để đưa artifact vào repository:

| Phương thức | Cách hoạt động | Dùng khi nào | Ví dụ |
|---|---|---|---|
| Components REST API | POST multipart/form-data vào endpoint component upload; field phụ thuộc format | Format có hỗ trợ upload qua Components API và cần orchestration từ CI | Maven, npm, NuGet, PyPI, Helm, Raw, Composer và các format được công bố |
| HTTP PUT theo repository path | PUT file vào đường dẫn artifact trong hosted repository | Format hỗ trợ upload file trực tiếp theo path | Maven 2, Yum, Raw |
| Format-specific client | Giao thức publish do ecosystem quy định | Format yêu cầu protocol/client riêng hoặc cần metadata/signing/index update | Maven/Gradle, npm, Docker, Twine, NuGet CLI, gem |

Không chọn HTTP method theo thói quen. Maven có thể dùng Maven Deploy Plugin hoặc Components API; Raw có thể dùng Components API hoặc HTTP PUT; npm/NuGet cần registry protocol/client; Docker push dùng Registry HTTP API V2 với manifest và blob upload. Components API không phải Docker image push API.

Sonatype nêu rõ HTTP PUT đơn giản theo repository path phù hợp một số format như Maven 2, Yum và Raw; NuGet, npm và Docker không hỗ trợ kiểu PUT đơn giản này. Sonatype khuyến nghị ưu tiên client chính thức theo format khi upload.

~~~mermaid
flowchart TD
    A["Có artifact cần publish"] --> B["Xác định repository hosted và format"]
    B --> C["Tra OpenAPI / upload-specs của instance"]
    C --> D{"Format hỗ trợ Components API?"}
    D -->|"Có"| E["POST multipart/form-data"]
    D -->|"Không hoặc cần protocol riêng"| F{"Format hỗ trợ path PUT?"}
    F -->|"Có"| G["HTTP PUT đến repository path"]
    F -->|"Không"| H["Dùng client chuẩn của format"]
    E --> I["Kiểm tra response"]
    G --> I
    H --> I
    I --> J["GET component/assets và download verify"]
~~~

## 3. Chuẩn bị trước khi gọi API

### 3.1. Xác định repository đích

Upload component chỉ dành cho **hosted repository**. Proxy repository lấy component từ upstream và group repository tổng hợp member để đọc; chúng không phải đích upload component thông thường.

Ví dụ:

~~~text
Nexus base URL:
https://nexus.example.com

Maven hosted:
https://nexus.example.com/repository/maven-releases/

Components API:
https://nexus.example.com/service/rest/v1/components?repository=maven-releases
~~~

Tên repository trong query parameter là repository ID đã cấu hình trong Nexus. Repository phải tồn tại, đúng format và ở trạng thái cho phép upload.

### 3.2. Dùng danh tính publisher riêng

Tạo một service identity cho pipeline publish. Components upload API hoặc UI upload có thể yêu cầu privilege nx-component-upload; quyền repository content cần giới hạn đúng format, repository và action theo tài liệu của instance. Với HTTP PUT hoặc client-specific protocol, kiểm tra repository-view privilege cần thiết cho thao tác add/edit.

Không dùng nx-admin để thử upload. Với một pipeline chỉ publish vào maven-releases, role không nên có quyền ghi mọi repository hoặc quyền sửa repository configuration.

Ví dụ phạm vi quyền:

~~~text
Identity: ci-payments-publisher
Purpose: Publish Payments release
Target: maven-releases (hosted)
Required: component upload/add privilege in this repository
Not required: nx-admin, repository-admin wildcard, delete
~~~

Tên privilege cụ thể phụ thuộc loại thao tác và phiên bản. Đọc phần upload requirements của Sonatype và kiểm tra API authorization thực tế. Nếu UI upload yêu cầu privilege bổ sung so với endpoint API, không suy ra hai con đường có cùng permission set.

### 3.3. Lưu credential

Dùng HTTPS và lấy username/token/password từ CI secret store:

~~~bash
export NEXUS_URL="https://nexus.example.com"
export NEXUS_USER="$CI_NEXUS_USER"
export NEXUS_TOKEN="$CI_NEXUS_TOKEN"
~~~

Các biến trên chỉ minh họa tên biến. Không commit token vào script, không in biến môi trường, không chạy shell trace quanh lệnh có credential và không lưu file config đã render thành build artifact. Nếu dùng Nexus service account token, kiểm tra format/client hỗ trợ Basic hay Bearer.

## 4. Tra cứu upload schema từ đúng Nexus instance

Tài liệu web và schema OpenAPI có thể khác giữa release. Nexus cung cấp OpenAPI JSON từ chính instance:

~~~text
https://nexus.example.com/service/rest/swagger.json
~~~

Swagger UI thường nằm trong phần API của Settings/System hoặc mục API trên UI mới. API view có thể yêu cầu nx-settings-read; endpoint OpenAPI JSON được công bố không yêu cầu privilege đó theo tài liệu Automation.

### 4.1. Tra upload specs

Nexus REST API hiện có các endpoint đọc field specification cho upload:

~~~http
GET /service/rest/v1/formats/upload-specs
GET /service/rest/v1/formats/{format}/upload-specs
~~~

Ví dụ đọc specs cho Maven:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/formats/maven2/upload-specs"
~~~

Nếu endpoint hoặc response khác trong release của bạn, tra swagger.json và dùng route được công bố tại instance. Không suy luận format key từ tên UI; format API có thể là maven2, npm, nuget, pypi, raw hoặc tên khác theo OpenAPI.

### 4.2. Đọc upload form schema

Mỗi schema cho biết tên multipart field, kiểu dữ liệu (string/boolean/file), trường bắt buộc/tùy chọn, metadata component, số asset trong một component và quy tắc đặt field cho từng asset.

Không đổi tên field theo ý muốn. Ví dụ nuget.asset không giống asset, npm.asset hoặc raw.asset1; maven2.asset1.extension phải khớp file tương ứng.

### 4.3. Giới hạn của Components API

Components API chỉ xử lý các format được endpoint hỗ trợ. Danh sách field trong tài liệu Components API có thể bao gồm Maven, APT, Composer, Helm, npm, NuGet, PyPI, R, Raw, RubyGems và các format khác tùy release. Những format như Docker image thường phải dùng protocol/client riêng.

Không xem “repository format tồn tại trong Nexus” đồng nghĩa “format có upload spec trong Components API”. Cần kiểm tra upload-specs và endpoint operation cụ thể.

## 5. Cấu trúc Components API

Endpoint upload component hiện hành:

~~~http
POST /service/rest/v1/components?repository={repository-name}
Content-Type: multipart/form-data
~~~

Một component có thể chứa một hoặc nhiều asset tùy format. Upload multipart có thể gồm fields mô tả component và file assets.

Ví dụ Maven:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases" \
  --form "maven2.groupId=com.acme.payments" \
  --form "maven2.artifactId=payments-client" \
  --form "maven2.version=2.4.1" \
  --form "maven2.generate-pom=true" \
  --form "maven2.packaging=jar" \
  --form "maven2.asset1=@./target/payments-client-2.4.1.jar" \
  --form "maven2.asset1.extension=jar"
~~~

Nếu upload thành công, Components API thường trả 204 No Content; response rỗng là hành vi thành công được tài liệu hóa. Đừng đòi hỏi JSON response body rồi kết luận upload thất bại. Sau 204, phải tìm component và kiểm tra asset để xác minh.

--fail-with-body yêu cầu curl version có hỗ trợ cờ này. Trên curl cũ, dùng --fail và kiểm tra HTTP status bằng --write-out.

## 6. Upload Maven component

### 6.1. Maven coordinates và assets

Maven component định danh bởi groupId, artifactId và version. Một component có thể chứa nhiều asset, ví dụ JAR, POM và sources JAR. Trong Components API, field có prefix maven2.:

| Field | Bắt buộc? | Ý nghĩa |
|---|---|---|
| maven2.groupId | Có nếu không gửi POM | Group ID |
| maven2.artifactId | Có nếu không gửi POM | Artifact ID |
| maven2.version | Có nếu không gửi POM | Version |
| maven2.generate-pom | Không | Yêu cầu Nexus tạo POM tối thiểu |
| maven2.packaging | Không | Loại packaging |
| maven2.assetN | Ít nhất một | File binary hoặc POM |
| maven2.assetN.extension | Có | Extension của asset tương ứng |
| maven2.assetN.classifier | Không | Classifier như sources/javadoc |

Nếu POM được upload, Nexus có thể parse groupId, artifactId và version từ POM. Không gửi coordinates mâu thuẫn với POM. Một lần gọi có thể tải nhiều asset bằng asset1, asset2... theo schema.

### 6.2. Upload JAR và để Nexus tạo POM

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-third-party" \
  --form "maven2.generate-pom=true" \
  --form "maven2.groupId=com.acme.vendor" \
  --form "maven2.artifactId=legacy-client" \
  --form "maven2.version=1.8.0" \
  --form "maven2.packaging=jar" \
  --form "maven2.asset1=@./dist/legacy-client-1.8.0.jar" \
  --form "maven2.asset1.extension=jar"
~~~

Dùng cách này khi chỉ có file binary và tổ chức tự quyết định coordinates. POM do Nexus tạo là POM tối thiểu dựa trên dữ liệu gửi; nó không thay thế POM đầy đủ nếu package cần dependency metadata, license, SCM hoặc thông tin build.

### 6.3. Upload POM và JAR cùng lúc

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases" \
  --form "maven2.generate-pom=false" \
  --form "maven2.asset1=@./pom.xml" \
  --form "maven2.asset1.extension=pom" \
  --form "maven2.asset2=@./target/payments-client-2.4.1.jar" \
  --form "maven2.asset2.extension=jar"
~~~

Nexus đọc coordinates từ POM và lưu các asset theo Maven layout. Với release pipeline bình thường, Maven Deploy Plugin/Gradle publish thường phù hợp hơn việc tự dựng multipart vì client quản lý metadata, snapshot và deployment semantics.

### 6.4. Dùng Maven Deploy Plugin

~~~bash
mvn deploy:deploy-file \
  -DgroupId=com.acme.payments \
  -DartifactId=payments-client \
  -Dversion=2.4.1 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-releases \
  -Durl="$NEXUS_URL/repository/maven-releases/" \
  -Dfile=./target/payments-client-2.4.1.jar
~~~

repositoryId phải trùng với id trong mục server của Maven settings.xml; đó không phải repository ID của Nexus. url mới là URL hosted repository. Credential nên nằm trong settings.xml tạm được inject bởi CI secret store.

Với SNAPSHOT, dùng Maven deploy mechanism để tạo timestamp/build-number metadata đúng format. Không thay snapshot bằng cách tự PUT file theo timestamp nếu không cập nhật metadata phù hợp.

## 7. Upload npm, NuGet, PyPI, Helm và Composer

### 7.1. npm

Components API nhận một file package qua field npm.asset:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=npm-hosted" \
  --form "npm.asset=@./dist/acme-payments-2.4.1.tgz"
~~~

Package tarball cần chứa package metadata hợp lệ như package.json. Với workflow phát triển thông thường, npm publish là client tự nhiên hơn vì nó hiểu npm registry protocol, metadata và tags:

~~~bash
npm publish ./ \
  --registry="$NEXUS_URL/repository/npm-hosted/"
~~~

Client cần cấu hình authentication theo npm version và policy của Nexus. Không commit .npmrc có token. Trước khi dùng Components API, xác minh phiên bản Nexus/format support và trường metadata cần thiết.

### 7.2. NuGet

Components API nhận NUPKG qua field nuget.asset:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=nuget-hosted" \
  --form "nuget.asset=@./artifacts/Acme.Payments.2.4.1.nupkg"
~~~

NuGet package tự chứa metadata .nuspec, Package ID và Version. Dùng dotnet nuget push hoặc NuGet CLI cho flow publish tiêu chuẩn:

~~~bash
dotnet nuget push ./artifacts/Acme.Payments.2.4.1.nupkg \
  --source "https://nexus.example.com/repository/nuget-hosted/index.json" \
  --api-key "$NUGET_API_KEY"
~~~

Xác thực/API key của Nexus phụ thuộc NuGet API-Key Realm và client; không dùng API key của nuget.org cho Nexus. NuGet CLI và dotnet CLI không hoàn toàn giống nhau về cơ chế set API key. Kiểm tra tài liệu NuGet của Nexus instance.

### 7.3. PyPI

Components API nhận một wheel hoặc source archive qua field pypi.asset:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=pypi-hosted" \
  --form "pypi.asset=@./dist/acme_payments-2.4.1-py3-none-any.whl"
~~~

Với publish tiêu chuẩn, dùng Twine:

~~~bash
python -m build
python -m twine check dist/*
python -m twine upload \
  --repository-url "$NEXUS_URL/repository/pypi-hosted/" \
  dist/*
~~~

Xác minh project name/version theo metadata trong wheel/sdist. Không tự tạo URL file path PyPI như Raw; client và Simple API cần metadata chuẩn.

### 7.4. Helm

Components API nhận chart archive qua field helm.asset:

~~~bash
helm package ./charts/payments

curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=helm-hosted" \
  --form "helm.asset=@./payments-2.4.1.tgz"
~~~

Chart metadata trong Chart.yaml phải có name/version đúng. Nếu dùng provenance, kiểm tra file .prov và khả năng upload kèm theo schema của release. Với OCI Helm, dùng helm registry login và helm push oci://...; OCI chart và traditional Helm chart repository là hai workflow khác nhau.

### 7.5. Composer

Theo tài liệu Sonatype, Components API hỗ trợ Composer upload từ Nexus 3.95.0. Mỗi request nhận một package archive .zip hoặc .tar.gz, với field tên asset và version (nếu composer.json không có version). Không thêm prefix composer. cho hai field này.

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=composer-hosted" \
  --form "asset=@./dist/acme-payments-2.4.1.zip"
~~~

Nếu composer.json không chứa version, bổ sung multipart field version=2.4.1. Nếu request có version và composer.json cũng có version, hai giá trị phải khớp chính xác.

## 8. Upload Raw nhiều asset trong một request

Raw hỗ trợ nhiều file trong một component upload request. Các field:

| Field | Bắt buộc | Ý nghĩa |
|---|---|---|
| raw.directory | Có | Thư mục đích trong repository |
| raw.assetN | Ít nhất một | File cần upload |
| raw.assetN.filename | Có | Tên file đích của asset tương ứng |

Ví dụ:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
  --form "raw.directory=payments/2.4.1" \
  --form "raw.asset1=@./dist/payments-api-linux-amd64.tar.gz" \
  --form "raw.asset1.filename=payments-api-linux-amd64.tar.gz" \
  --form "raw.asset2=@./dist/payments-api.sha256" \
  --form "raw.asset2.filename=payments-api.sha256"
~~~

Raw không có package metadata chuẩn. Path và filename do pipeline quy ước; hãy lưu manifest/checksum bên cạnh file nếu người tải cần xác định version, platform và integrity.

HTTP PUT là lựa chọn khác cho Raw khi biết trước path:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./dist/payments-api-linux-amd64.tar.gz \
  "$NEXUS_URL/repository/raw-releases/payments/2.4.1/payments-api-linux-amd64.tar.gz"
~~~

Không upload cùng đường dẫn nhiều lần nếu policy/versioning của repository không cho overwrite; dùng version mới hoặc path bất biến.

## 9. Các format cần client hoặc protocol riêng

Components API và HTTP PUT không bao phủ tất cả format. Một số ví dụ:

| Format | Client/protocol phù hợp | Vì sao |
|---|---|---|
| Docker | Docker/Podman CLI, Registry HTTP API V2 | Push gồm blob upload, manifest, tag/digest; không phải một file đơn |
| Maven build thông thường | Maven Deploy Plugin hoặc Gradle | Tự quản lý coordinates, metadata, snapshot semantics |
| npm publish thông thường | npm CLI | Registry protocol cập nhật package metadata/tags |
| NuGet publish tiêu chuẩn | NuGet CLI/dotnet CLI | NuGet client xử lý push protocol và xác thực |
| PyPI publish tiêu chuẩn | Twine | Upload theo PyPI upload protocol |
| RubyGems | gem push hoặc Components API nếu schema hỗ trợ | Client biết gem metadata và credential |
| Cargo/Conan/OCI/Git LFS | Client/protocol riêng theo format | Có index, registry API hoặc content transfer đặc thù |

Không tự upload Docker manifest/layer bằng Components API. Với Docker, client gọi registry endpoint theo host/port/path và gửi nhiều request trong quy trình push; sử dụng credential và connector đúng cấu hình Docker của Nexus.

Sonatype Support cũng lưu ý danh sách client theo format không mang tính đầy đủ. Kiểm tra hướng dẫn client chính thức và trang CLI Usage tương ứng trước khi tự viết HTTP upload.

## 10. HTTP PUT theo repository path

Một số format cho phép tải asset trực tiếp bằng HTTP PUT vào:

~~~text
PUT /repository/{repository-id}/{path-of-file}
~~~

Ví dụ Maven:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./target/payments-client-2.4.1.jar \
  "$NEXUS_URL/repository/maven-releases/com/acme/payments/payments-client/2.4.1/payments-client-2.4.1.jar"
~~~

Đường dẫn phải tuân theo Maven repository layout. Upload JAR đơn lẻ không tự bảo đảm POM/dependency metadata đầy đủ; nếu cần component hoàn chỉnh hãy upload POM và các artifact liên quan, hoặc dùng Maven deploy plugin.

PUT Raw:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./release-notes.pdf \
  "$NEXUS_URL/repository/raw-releases/docs/2.4.1/release-notes.pdf"
~~~

PUT cho Yum/RPM cần tôn trọng layout và metadata repository. Sau upload RPM, metadata repodata có thể cần được tạo/cập nhật theo workflow/rebuild task phù hợp; không xem một file RPM được upload là toàn bộ repository metadata đã sẵn sàng.

**Không dùng PUT đơn giản cho NuGet/npm/Docker.** Nếu client/API của format yêu cầu protocol khác, một PUT file thành công ở path tùy ý sẽ không tạo index/package metadata để client ecosystem tìm thấy artifact.

## 11. Kiểm tra kết quả upload

### 11.1. Kiểm tra HTTP status

Components API thành công thường trả 204 No Content. Response file có thể rỗng; không chỉ dựa vào output của curl:

~~~bash
curl --silent --show-error \
  --output ./upload-response.txt \
  --write-out "HTTP %{http_code}\n" \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
  --form "raw.directory=healthcheck" \
  --form "raw.asset1=@./healthcheck.txt" \
  --form "raw.asset1.filename=healthcheck.txt"
~~~

Với CI, thất bại job nếu status không thuộc tập thành công mong đợi. Response file và log không được chứa authorization header.

### 11.2. Tìm component qua REST API

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases"
~~~

API list components có pagination bằng continuation token. Tài liệu Sonatype nêu mặc định 100 item mỗi trang từ Nexus 3.74.0; response có trường continuationToken khi còn trang tiếp theo. Script inventory phải lặp đến khi token không còn, không giả định một GET trả toàn bộ.

Lấy component theo ID:

~~~http
GET /service/rest/v1/components/{id}
~~~

Response có thể cho biết repository, format, group/name/version và asset list. Mỗi asset có path, download URL, checksum, content type, file size và metadata khác tùy format.

### 11.3. Xác minh integrity

Sau khi upload:

1. Tìm component bằng repository và coordinates/package ID/version.
2. Kiểm tra mọi asset kỳ vọng đã xuất hiện.
3. Kiểm tra path, extension/classifier, file size và checksum.
4. Tải asset về bằng download URL hoặc repository URL.
5. So SHA-256 với artifact trước upload.
6. Nếu package có signature/provenance, xác minh chữ ký theo trust policy.

Ví dụ SHA-256:

~~~bash
sha256sum ./dist/payments-api-linux-amd64.tar.gz
sha256sum ./downloaded/payments-api-linux-amd64.tar.gz
~~~

Checksum chỉ có ý nghĩa khi giá trị so sánh đến từ nguồn tin cậy độc lập hoặc artifact build đã được xác minh. Lấy checksum từ cùng một response bị giả mạo không chứng minh publisher.

### 11.4. Kiểm tra qua client ecosystem

Sau khi API báo thành công, dùng Maven resolve coordinates, npm view/install, dotnet restore, pip install, helm search/pull hoặc tải Raw file rồi so checksum. Điều này kiểm tra cả data plane và metadata/index mà client thật sử dụng.

## 12. Lỗi thường gặp và cách xử lý

| HTTP / dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| 400 Bad Request | Thiếu field bắt buộc, sai field name, coordinates không khớp POM, file metadata không hợp lệ | Đọc upload-specs theo format và kiểm tra multipart field |
| 401 Unauthorized | Credential thiếu/sai, token không đúng cách Basic/Bearer | Kiểm tra auth scheme, realm và secret |
| 403 Forbidden | Thiếu component upload/add privilege hoặc repository access bị từ chối | Kiểm tra effective role và target hosted repository |
| 404 Not Found | Sai repository ID, API path, context path hoặc query parameter | Kiểm tra URL và OpenAPI của instance |
| 405 Method Not Allowed | Dùng PUT/POST không được endpoint/format hỗ trợ | Dùng Components API hoặc format-specific client phù hợp |
| 409 Conflict | Component/version đã tồn tại hoặc format không cho trùng | Tăng version hoặc tuân thủ immutable release policy |
| 413 Payload Too Large | Reverse proxy/load balancer giới hạn upload body | Điều chỉnh giới hạn ở đúng lớp và bảo đảm streaming/timeouts |
| 415 Unsupported Media Type | Request không phải multipart/form-data hoặc client gửi content type sai | Để curl/client tạo multipart boundary; không tự đặt header multipart thiếu boundary |
| 422 hoặc lỗi validation | Metadata/extension/version không hợp lệ theo format | Kiểm tra file archive và schema |
| 204 nhưng không thấy component | Đang tra sai repository/filter, component nhiều asset hoặc delay/index | GET component/list, Browse và asset path |
| JAR tải được nhưng Maven không resolve | Thiếu POM/metadata hoặc sai layout | Upload POM/coordinates đúng hoặc dùng Maven client |
| Docker image upload bằng curl một file thất bại | Docker push là Registry API nhiều bước, không phải component upload | Dùng docker/Podman client |
| Upload bị chặn khi reverse proxy | Body size, timeout hoặc request buffering | Kiểm tra proxy limits và upload route |
| HTTP 400 sau upgrade Nexus | URL query không tuân RFC 3986 hoặc request malformed | Dùng query không quote hoặc percent-encode đúng chuẩn |

### 12.1. Chú ý URL parsing trên Nexus 3.81+

Nexus Repository 3.81 dùng Jetty 12 và strict URL parsing hơn các phiên bản trước. Tham số query có dấu quote phải được percent-encode theo RFC 3986; ví dụ tên repository nên truyền dạng repository=maven-releases, không bọc thêm dấu nháy vào giá trị query. Request sai chuẩn có thể nhận 404 dù trước đây được chấp nhận.

### 12.2. Trùng version không nên xử lý bằng overwrite tùy tiện

Release artifact nên bất biến. Nếu component/version đã tồn tại, xác định package có cùng bytes/metadata hay không, kiểm tra deployment policy, tăng version cho bản mới và chỉ cho redeploy nếu policy đã phê duyệt. Không xóa component cũ để né conflict mà chưa biết consumer nào đang phụ thuộc.

## 13. Tích hợp upload API vào CI/CD

### 13.1. Pipeline mẫu

~~~mermaid
flowchart TD
    BUILD["Build artifact"] --> VALIDATE["Validate name/version/file"]
    VALIDATE --> CHECKSUM["Compute checksum"]
    CHECKSUM --> AUTH["Load publisher secret"]
    AUTH --> UPLOAD["POST Components API or format client"]
    UPLOAD --> STATUS["Check HTTP status"]
    STATUS --> QUERY["GET component/assets"]
    QUERY --> DOWNLOAD["Download verification"]
    DOWNLOAD --> COMPARE["Compare SHA-256"]
    COMPARE --> SUCCESS["Publish job success"]
    STATUS -->|"Error"| FAIL["Fail job and retain redacted diagnostics"]
    COMPARE -->|"Mismatch"| FAIL
~~~

### 13.2. PowerShell 7 mẫu cho Raw Components API

PowerShell 7 hỗ trợ multipart qua tham số -Form:

~~~powershell
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($env:NEXUS_URL) -or
    [string]::IsNullOrWhiteSpace($env:NEXUS_USER) -or
    [string]::IsNullOrWhiteSpace($env:NEXUS_TOKEN)) {
    throw "Nexus URL or publisher credentials are missing."
}

$filePath = (Resolve-Path ".\dist\release-notes.pdf").Path
$uri = "$($env:NEXUS_URL.TrimEnd('/'))/service/rest/v1/components?repository=raw-releases"
$pair = "{0}:{1}" -f $env:NEXUS_USER, $env:NEXUS_TOKEN
$bytes = [Text.Encoding]::ASCII.GetBytes($pair)
$basic = [Convert]::ToBase64String($bytes)
$headers = @{ Authorization = "Basic $basic" }
$form = @{
    "raw.directory" = "payments/2.4.1"
    "raw.asset1" = Get-Item $filePath
    "raw.asset1.filename" = "release-notes.pdf"
}

try {
    $response = Invoke-WebRequest -Uri $uri -Method Post -Headers $headers -Form $form
    if ([int]$response.StatusCode -ne 204) {
        throw "Unexpected upload status: $($response.StatusCode)"
    }
}
finally {
    $headers = $null
    $basic = $null
    $pair = $null
    $bytes = $null
}
~~~

Đoạn này dành cho PowerShell 7; Windows PowerShell 5.1 không có cùng tham số -Form. Dùng curl.exe hoặc .NET HttpClient multipart content nếu runner còn ở 5.1. Bảo đảm debug logging không ghi request headers.

### 13.3. Bash/curl mẫu

~~~bash
#!/usr/bin/env bash
set -euo pipefail
set +x

: "${NEXUS_URL:?NEXUS_URL is required}"
: "${NEXUS_USER:?NEXUS_USER is required}"
: "${NEXUS_TOKEN:?NEXUS_TOKEN is required}"

artifact="./dist/release-notes.pdf"
test -f "$artifact"

status="$(
  curl --silent --show-error \
    --output /tmp/nexus-upload-response.txt \
    --write-out '%{http_code}' \
    --user "$NEXUS_USER:$NEXUS_TOKEN" \
    "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
    --form "raw.directory=payments/2.4.1" \
    --form "raw.asset1=@$artifact" \
    --form "raw.asset1.filename=release-notes.pdf"
)"

case "$status" in
  204) printf '%s\n' "Component upload accepted" ;;
  *)   printf 'Nexus upload failed: HTTP %s\n' "$status" >&2; exit 1 ;;
esac
~~~

Trong hệ thống thật, tạo thư mục tạm có quyền chỉ owner đọc, cleanup response file sau khi xử lý và giữ log đã loại bỏ credential. Không log full curl verbose output khi nó có thể chứa authorization header.

### 13.4. Tách build và publish

Build job chỉ tạo và kiểm tra artifact. Publish job nhận token publisher qua protected environment, chỉ chạy sau khi kiểm tra version, approval, signature và test. Không cấp publisher token cho pull request từ fork hoặc workflow chạy code không tin cậy.

## 14. Quản lý version, checksum và metadata

Trước khi upload, xác minh repository đích là hosted và đúng format; package ID/name/group/version đúng convention; extension/classifier khớp nội dung; archive đọc được; version chưa tồn tại hoặc deployment policy cho phép; checksum/signature/provenance có mặt nếu release policy yêu cầu.

Sau khi upload, ghi nhận component ID, asset ID, path, download URL, checksum, uploader, timestamp, file size và repository. Các field cụ thể thay đổi theo format; không giả định mọi component có GAV hoặc một file đơn.

Với Maven, một component có thể có POM, JAR, sources/Javadoc và classifier. Với npm/NuGet/PyPI, metadata package nằm trong archive. Với Raw, path là cấu trúc chính. Với Docker, dùng manifest digest và layer blob; Components API không thay thế Registry API.

### 14.1. Idempotency

POST upload không tự động idempotent cho mọi format. Gửi lại cùng request có thể bị từ chối do component/version đã tồn tại hoặc tương tác với redeploy policy.

1. Định danh artifact bằng package coordinates/version hoặc release ID.
2. Search/GET kiểm tra tồn tại trước khi upload nếu nghiệp vụ cần.
3. So checksum khi version đã tồn tại.
4. Nếu bytes giống nhau, xử lý theo policy (skip/verify).
5. Nếu bytes khác nhau, fail release và điều tra; không overwrite âm thầm.

Đừng coi HTTP retry là an toàn khi upload có thể đã hoàn thành ở server nhưng response bị mất. Trước khi retry, truy vấn component/version và checksum.

## 15. Lab: upload, xác minh và xử lý lỗi

### Điều kiện

- Nexus staging hoặc instance lab được phép.
- Hosted repository đúng format đã tạo.
- Publisher identity giới hạn đúng repository.
- Có một package test/version mới.
- Có curl và client chuẩn tương ứng.

### Bước 1 — Kiểm tra schema

Đọc swagger.json từ Nexus. Tra Components API và upload-specs cho format. Ghi các field bắt buộc, field file, field metadata và endpoint.

### Bước 2 — Kiểm tra quyền

Dùng publisher credential gọi một thao tác read-only phù hợp trước. Xác nhận endpoint upload chỉ vào hosted repository. Dùng reader identity để thử upload trong staging và xác nhận bị từ chối.

### Bước 3 — Upload một component

Chọn một trong các bài lab:
- Maven: upload POM/JAR bằng Components API hoặc deploy-file.
- NuGet: upload NUPKG bằng Components API hoặc dotnet nuget push.
- PyPI: upload wheel bằng Components API hoặc Twine.
- Raw: upload hai file release bundle/checksum trong một request.

Không chạy đồng thời hai cách upload cho cùng package/version.

### Bước 4 — Xác minh component

GET component list theo repository; tìm đúng group/name/version. Kiểm tra asset list, path, kích thước, checksum và uploader. Nếu có continuation token, lặp đến hết trang hoặc dùng cách tìm kiếm phù hợp.

### Bước 5 — Download verify

Tải asset về thư mục sạch. Tính SHA-256 và so với bản local đã upload. Dùng package manager client để resolve/install nếu format có metadata/index.

### Bước 6 — Kiểm thử âm tính

- Reader không upload được.
- Publisher không upload sang hosted repository khác.
- Publish version trùng bị xử lý đúng policy.
- Request sai field/schema thất bại với thông báo có thể điều tra.
- Không có token trong log.

### Mẫu ghi nhận kết quả

| Trường | Giá trị |
|---|---|
| Nexus version/edition | |
| Repository ID/type/format | |
| API method/path | |
| Upload method | Components API / PUT / client |
| Format schema source | swagger.json / upload-specs |
| Component coordinates | |
| Asset names/count | |
| HTTP status | |
| Component ID | |
| SHA-256 local | |
| SHA-256 downloaded | |
| Positive test | |
| Negative permission test | |
| CI secret source | Không ghi giá trị |

## 16. Checklist triển khai

### Thiết kế
- [ ] Chọn đúng hosted repository và format.
- [ ] Kiểm tra Components API có hỗ trợ format/field không.
- [ ] Nếu không hỗ trợ, chọn HTTP PUT hoặc format-specific client.
- [ ] Không dùng Components API để push Docker image.
- [ ] Đọc OpenAPI/upload-specs của đúng Nexus instance/version.

### Quyền và bảo mật
- [ ] Publisher identity riêng, không dùng admin.
- [ ] Quyền giới hạn đúng repository/action.
- [ ] Credential lấy từ secret manager và chỉ inject trong publish job.
- [ ] HTTPS certificate được xác minh.
- [ ] Log không chứa token/Authorization header.
- [ ] Version release bất biến theo policy.

### Nghiệm thu
- [ ] Multipart field names và metadata đúng format.
- [ ] HTTP status được kiểm tra; 204 được hiểu là thành công khi endpoint quy định.
- [ ] Component và toàn bộ assets được tìm thấy.
- [ ] Download lại thành công.
- [ ] SHA-256/digest khớp.
- [ ] Package manager client resolve được artifact.
- [ ] Negative permission tests đạt.
- [ ] Retry xử lý an toàn khi response bị mất hoặc version đã tồn tại.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao cùng POST /service/rest/v1/components nhưng field Maven, npm và NuGet khác nhau?

*Gợi ý:* API dùng schema multipart theo format; Maven cần coordinates và có nhiều asset, npm/NuGet nhận package archive qua field riêng.

**Câu 2.** Thành công 204 No Content có nghĩa gì?

*Gợi ý:* Upload request đã được chấp nhận thành công; response body rỗng là bình thường. Vẫn cần kiểm tra component/assets và download lại.

**Câu 3.** Có thể dùng HTTP PUT file .tgz vào đường dẫn npm hosted thay cho npm publish không?

*Gợi ý:* Không. npm cần registry protocol và package metadata; HTTP PUT đơn giản theo path không thay thế npm publish.

**Câu 4.** Vì sao Docker image không nên upload bằng Components API?

*Gợi ý:* Docker Registry API chia upload thành blob/layer và manifest; dùng Docker/Podman client chuẩn.

**Câu 5.** Pipeline nhận 403 khi upload. Cần kiểm tra gì trước khi gán nx-admin?

*Gợi ý:* Hosted target, format/schema, upload privilege/add privilege, identity và endpoint thực tế.

**Câu 6.** Upload Maven JAR thành công nhưng dependency consumer không resolve được. Cần kiểm tra gì?

*Gợi ý:* POM, coordinates, Maven layout, metadata và việc client resolve qua hosted/group URL.

**Câu 7.** Tại sao phải kiểm tra component trước khi retry sau timeout?

*Gợi ý:* Server có thể đã ghi artifact nhưng response bị mất. Retry mù có thể tạo conflict hoặc vi phạm immutable version policy.

### Ghi nhớ cuối bài

Tải component qua Nexus API cần **đúng repository hosted, đúng method, đúng multipart schema và đúng metadata theo format**. Hãy tra OpenAPI/upload-specs của instance trước khi viết script. Dùng Components API cho format được hỗ trợ, PUT chỉ cho format cho phép path upload, và client chuẩn cho protocol đặc thù như Docker, Maven, npm, NuGet hoặc PyPI. Thành công không kết thúc ở HTTP 204: phải tìm component, kiểm tra assets/checksum, tải lại và xác minh bằng client tiêu thụ artifact. CI chỉ nhận quyền publish hẹp và credential từ secret store.

## 18. Tài liệu tham khảo

1. [Sonatype – Components API](https://help.sonatype.com/en/components-api.html): Components REST API, upload fields theo format và HTTP response.
2. [Sonatype – Automation](https://help.sonatype.com/en/automation.html): OpenAPI, swagger.json, API UI và lưu ý URL parsing.
3. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): API specification cho Nexus Repository.
4. [Sonatype Support – How can I programmatically upload files into Nexus 3?](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): Components API, PUT và client-specific upload.
5. [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): hosted repository requirements, privilege và file type theo format.
6. [Sonatype – Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html): component identity, asset và metadata.
7. [Sonatype – Maven CLI Usage](https://help.sonatype.com/en/maven-cli-usage.html): publish bằng Maven.
8. [Sonatype – npm CLI Usage](https://help.sonatype.com/en/npm-cli-usage.html): publish bằng npm client.
9. [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html): publish bằng NuGet client.
10. [Sonatype – PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): publish bằng Twine/PyPI client.
