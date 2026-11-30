# Kiểm tra công cụ khách, xác thực và metadata riêng của từng định dạng

## 1. Vì sao không thể dùng một cấu hình chung cho mọi định dạng?

Sonatype Nexus Repository là kho quản lý artifact hỗ trợ nhiều hệ sinh thái như Maven, npm, NuGet, PyPI, Docker, Helm, Go, Rust/Cargo, RubyGems, Raw và nhiều định dạng khác. Từng hệ sinh thái có **client, giao thức, endpoint, cách xác thực và cấu trúc metadata** riêng.

Một URL trả HTTP 200 chưa đủ chứng minh client có thể dùng repository đúng cách. Ví dụ:

- PyPI cần Simple API endpoint thường kết thúc bằng /simple; lệnh upload dùng Twine và URL publish riêng.
- Helm client làm việc với chart repository index.yaml, không dùng endpoint Docker OCI nếu repository được tạo theo định dạng Helm repository.
- Docker client dùng Registry HTTP API V2, manifest, blob và token challenge; curl GET root không kiểm tra được toàn bộ luồng pull/push.
- Go module proxy dùng đường dẫn module/version và các file list, info, mod, zip.
- Cargo dùng sparse index hoặc Git index cùng credential provider/config phù hợp.
- Raw repository không có metadata package tiêu chuẩn do Nexus sinh ra; người vận hành phải tự quy ước cấu trúc thư mục và checksum.

Nếu lấy nguyên cấu hình của PyPI áp cho Helm hoặc Docker, triệu chứng có thể là 404, 401, 403, 405, 415 hoặc lỗi phân tích metadata. Nguyên nhân thường nằm ở **protocol/client mismatch**, không phải Nexus bị hỏng.

Bài học thuộc chương **Định dạng mở rộng**, nằm trong module học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact xuyên suốt build và release. Mục tiêu là giúp operator kiểm tra đúng công cụ khách, phương thức xác thực và metadata theo từng format trước khi tích hợp CI/CD.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập ma trận format → repository type → client → endpoint để lựa chọn đường truy cập đúng.
2. Phân biệt Basic và Bearer authentication, đặc biệt khi sử dụng Nexus service account token.
3. Hiểu component identity, asset và metadata khác nhau giữa các format.
4. Xác minh repository bằng chính client chuẩn của hệ sinh thái.
5. Tách credential read khỏi credential publish và giới hạn theo endpoint/role.
6. Chẩn đoán lỗi do endpoint, auth, metadata/index, cache, version hoặc giới hạn của repository format.

> **Phạm vi:** Ví dụ dùng Nexus Repository 3 self-hosted. Endpoint minh họa sử dụng nexus.example.com; thay bằng URL của instance thật. Hỗ trợ format, hosted/proxy/group, authentication, index và tính năng có thể phụ thuộc phiên bản, edition, client hoặc giao thức được bật. Kiểm tra tài liệu của release đang vận hành trước khi áp dụng.

## 2. Mô hình kiểm tra: client → endpoint → authentication → metadata → artifact

Khi tích hợp một format mới, đi theo chuỗi:

~~~mermaid
flowchart TD
    A["Chọn format và repository type"] --> B["Chọn client chuẩn của hệ sinh thái"]
    B --> C["Xác nhận endpoint / protocol"]
    C --> D["Chọn Basic hoặc Bearer auth"]
    D --> E["Kiểm tra index / metadata"]
    E --> F["Tải hoặc publish artifact thử"]
    F --> G["Kiểm tra component, asset, checksum"]
    G --> H["Đưa config vào CI và theo dõi"]
    E -->|"Sai schema / stale metadata"| X["Điều tra index, cache, upstream"]
    D -->|"401/403"| Y["Điều tra token, role và quyền"]
    C -->|"404/405/502"| Z["Điều tra URL, protocol và reverse proxy"]
~~~

### 2.1. Năm câu hỏi trước khi cấu hình

| Lớp | Câu hỏi | Bằng chứng cần có |
|---|---|---|
| Format/repository | Nexus có hỗ trợ format và type mong muốn không? | Tài liệu Formats và repository list |
| Client/protocol | Client chuẩn gọi URL/path/API nào? | Cấu hình chính thức của pip, Twine, Helm, Docker, Go, Cargo... |
| Authentication | Client gửi Basic hay Bearer? | Service-account token compatibility matrix và client config |
| Metadata | Client tìm package/version qua index, manifest hay path nào? | HTTP response, index/schema, package metadata |
| Artifact | Nội dung thực tải/push có đúng không? | Component/asset, digest/checksum và log client |

Không lấy một request thành công làm bằng chứng cho tất cả lớp. Ví dụ GET index thành công mới chứng minh truy cập metadata; lệnh tải archive mới kiểm tra data plane; lệnh publish cần thêm quyền ghi và endpoint upload.

### 2.2. Hosted, proxy và group có ý nghĩa khác nhau theo format

- **Hosted:** giữ package/artifact nội bộ; thông thường là đích publish.
- **Proxy:** đưa client tới upstream và cache các nội dung đã lấy về.
- **Group:** hợp nhất nhiều member thành một endpoint; thường dùng cho restore/install/pull.

Không phải mọi format đều hỗ trợ cả ba loại. Bảng Formats của Sonatype nêu rõ support matrix theo format và type; ví dụ Apt không hỗ trợ group trong ma trận được công bố. Vì vậy không tạo group chỉ vì format khác có group.

Group repository còn có **member order**: Nexus tìm member theo thứ tự. Nếu cùng package/version hoặc cùng path có trong nhiều member, order có thể quyết định nội dung trả về. Quyền trên group được áp dụng qua group endpoint; quyền group không tự cấp direct access vào member.

Nguồn: [Sonatype – Formats](https://help.sonatype.com/en/formats.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 3. Ma trận công cụ khách theo định dạng

Bảng dưới là điểm bắt đầu cho operator. Endpoint được minh họa theo kiểu thường gặp; luôn lấy URL thực tế từ repository UI và trang cấu hình tương ứng.

| Format | Client phổ biến | Endpoint/metadata đặc trưng | Kiểu thao tác |
|---|---|---|---|
| PyPI | pip, uv, Poetry, Twine | Simple API /simple; upload vào PyPI hosted endpoint | Install/search/publish |
| Helm repository | helm CLI | Chart repository index.yaml, chart archive .tgz, tùy cấu hình có provenance .prov | Search/pull/push |
| Docker | docker hoặc Podman CLI | Registry API V2, /v2/, manifest, blob, tag, digest | Pull/push |
| Go | go CLI | Module proxy path: @v/list, @v/version.info, .mod, .zip | Download/cache |
| Rust/Cargo | cargo CLI | Index (sparse hoặc Git), config.json, crate archive | Fetch/publish |
| Raw | curl, wget, build scripts | Đường dẫn file tự đặt, không có package index chuẩn | Upload/download |
| RubyGems | gem, Bundler | Gemspec metadata, .gem package, specs index | Install/push |
| Conan | Conan CLI | Recipe, package revision, package metadata và binary assets | Install/upload |
| Composer | Composer CLI | packages.json/provider metadata, dist archive | Install/publish |
| Terraform | terraform CLI | Registry protocol, module/provider metadata và archive | Init/install/publish |
| Yum/RPM | dnf, yum, rpm | repodata metadata, primary/filelists, RPM package | Install/publish |
| APT | apt, apt-get, dpkg | dists, Packages, Release/InRelease, .deb | Install/publish |

**Lưu ý:** Bảng không có nghĩa mọi phiên bản Nexus đều hỗ trợ cả hosted, proxy và group cho mọi format. Kiểm tra ma trận support trước khi thiết kế repository.

## 4. Authentication: đừng giả định mọi client gửi Bearer token

### 4.1. Basic và Bearer khác nhau

**Basic authentication** gửi user/password hoặc token dưới dạng credential Basic (thường là Base64 của cặp credential trong HTTP Authorization header). Base64 chỉ encoding, không mã hóa; luôn dùng HTTPS và không ghi header vào log.

**Bearer authentication** gửi token dưới dạng Authorization: Bearer. Client không cần gửi username/password truyền thống, nhưng phải hỗ trợ tạo header Bearer cho host/path đó.

Nexus service account token có thể dùng theo cả Basic hoặc Bearer **tùy format và client**. Sonatype công bố bảng tương thích như sau:

| Format | Basic | Bearer |
|---|---:|---:|
| Alpine | Có | Không |
| Ansible Galaxy | Có | Không |
| APT | Có | Không |
| Cargo | Có | Có |
| CocoaPods | Có | Không |
| Composer | Có | Có |
| Conan | Có | Không |
| Conda | Có | Không |
| Docker | Có | Không |
| Git LFS | Có | Có |
| Go | Có | Có |
| Helm | Có | Không |
| Hugging Face | Có | Có |
| Maven | Có | Có |
| npm | Có | Có |
| NuGet | Có | Không |
| OCI | Có | Không |
| p2 | Có | Không |
| Pub | Có | Có |
| PyPI | Có | Không |
| R | Có | Có |
| Raw | Có | Có |
| RubyGems | Có | Không |
| Swift | Có | Có |
| Terraform | Không | Có |
| Yum | Có | Không |

Đây là hỗ trợ của **standard client tooling** với service account token theo hướng dẫn Sonatype. Nếu Bearer = No, đặt token trong Basic credential theo cú pháp client hỗ trợ. Không tự sửa HTTP header theo phỏng đoán nếu client có cơ chế token riêng.

### 4.2. Phân biệt ba loại bí mật

| Credential | Mô tả | Cách quản lý |
|---|---|---|
| Nexus username/password | Đăng nhập user Nexus | Tránh dùng admin; cân nhắc user token |
| Nexus user token | Credential thay thế password, thường có name/pass code | Cấp theo user, giữ trong secret store, rotate/revoke |
| Nexus service account token | Token gắn với service account và scope/permission riêng | Dùng cho automation, cấp quyền tối thiểu và quản lý vòng đời |

Một token có thể xác thực thành công nhưng vẫn bị 403 nếu role không có quyền read/add tương ứng. Authentication trả lời “bạn là ai”; authorization trả lời “bạn được làm gì”.

### 4.3. Kiểm tra credential mà không làm lộ

- Dùng secret manager của CI, không commit token vào file project.
- Không chạy shell trace (set -x) quanh lệnh chứa token.
- Không log toàn bộ environment, npmrc, pypirc, Docker config hoặc NuGet.Config có credential.
- Gắn credential với đúng host/path hoặc source name theo client.
- Không gửi token của Nexus tới upstream public registry.
- Tách service account đọc và publish khi có thể.
- Thu hồi token ở Nexus khi lộ; xóa secret ở CI đơn thuần không làm token server-side mất hiệu lực.

Nguồn: [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html), [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html).

## 5. Metadata và component identity không giống nhau giữa các format

Nexus quản lý dữ liệu bằng khái niệm **component** và **asset**, nhưng cách xác định component phụ thuộc format. Một package có thể là một file đơn, nhiều asset hoặc manifest trỏ tới blob dùng chung.

| Format | Component identity / nội dung thường gặp | Metadata đặc trưng |
|---|---|---|
| Maven | GAV (groupId, artifactId, version), có thể nhiều artifact/classifier | POM, maven-metadata.xml, checksum |
| npm | Package ID + version, thường một .tgz | package.json được trích xuất để index/browse, dist-tags/version metadata |
| NuGet | Package ID + version, một .nupkg | nuspec và package metadata |
| PyPI | Name, version, qualifier tùy chọn, extension; wheel hoặc sdist | Simple API links, project/version metadata, PEP 658/691/700 tùy hỗ trợ |
| Docker | Manifest gắn với tag/digest | Tag trỏ đến manifest; manifest tham chiếu layer blobs |
| Helm | Chart name/version, chart archive | index.yaml và chart metadata trong Chart.yaml |
| Go | Module path + version | @v/list, .info, .mod và .zip |
| Cargo | Crate name/version và registry index entry | Index record, checksum, dependencies/features |
| RubyGems | Gem name/version | Gemspec/specs index |
| Raw | Mỗi file là một component riêng | Không có metadata/package identity chuẩn; path là cấu trúc chính |

Ví dụ quan trọng:

- **Docker:** tag là alias có thể di chuyển tới manifest khác; digest định danh nội dung manifest. Layer blob có thể được chia sẻ giữa image và không phải mỗi layer là một component độc lập.
- **npm:** Nexus trích xuất metadata từ package.json bên trong .tgz cho indexing/browsing mà không nhất thiết lưu metadata đó như một asset riêng.
- **Conan:** một component có thể gồm nhiều asset như tarball, conanmanifest.txt, conaninfo.txt và metadata.json.
- **Raw:** mỗi file được xem như một component riêng, không có GAV/Package ID hoặc index version hóa do format cung cấp.

**Hệ quả:** Không dùng một quy tắc cleanup, kiểm đếm, checksum hoặc browse path chung cho mọi format. Ví dụ xóa Docker tag có thể không giải phóng ngay layer blob nếu còn image khác tham chiếu; dọn Raw file cần dựa vào path; cập nhật Maven metadata khác với thay một tarball.

Nguồn: [Sonatype – How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html).

## 6. Kiểm tra PyPI với pip, uv, Poetry và Twine

### 6.1. Phân biệt endpoint install và upload

PyPI repository trong Nexus thường dùng:

- Simple API cho cài/search package: /repository/pypi-group/simple.
- URL hosted/proxy/group cụ thể phụ thuộc repository name.
- Twine dùng hosted endpoint để upload package, ví dụ /repository/pypi-hosted/.

Không lấy URL /simple cho lệnh upload. URL index và URL upload phục vụ hai API khác nhau.

### 6.2. Kiểm tra bằng pip

~~~bash
python -m pip index versions requests \
  --index-url https://nexus.example.com/repository/pypi-group/simple

python -m pip install \
  --index-url https://nexus.example.com/repository/pypi-group/simple \
  requests
~~~

Nếu repository yêu cầu auth Basic, pip có thể nhận credential trong URL hoặc credential/config store phù hợp. Tránh nhúng password trực tiếp trong URL được lưu vào shell history, process list hoặc log; ưu tiên secret injection và cấu hình pip.conf/pip.ini ngắn hạn.

Lưu ý ranh giới nguồn: tùy phiên bản pip và option, --index-url cùng --extra-index-url có thể tìm package từ nhiều index mà không đảm bảo ưu tiên an toàn theo nguồn. Với package nội bộ, dùng group tập trung và kiểm soát dependency confusion thay vì thêm public index như nguồn phụ mà không có policy.

### 6.3. Kiểm tra với uv

uv có cấu hình index riêng trong pyproject.toml:

~~~toml
[[tool.uv.index]]
name = "nexus"
url = "https://nexus.example.com/repository/pypi-group/simple"
default = true
~~~

Với private index, cấu hình credential qua biến môi trường hoặc cơ chế auth mà uv hỗ trợ. Không commit token. Đối chiếu uv sync/uv pip install với cùng index để xác minh resolver không tự chọn một nguồn khác.

### 6.4. Poetry

Khai báo source:

~~~bash
poetry source add --priority=primary nexus \
  https://nexus.example.com/repository/pypi-group/simple/
~~~

Cấu hình credential:

~~~bash
poetry config http-basic.nexus "$NEXUS_USER" "$NEXUS_TOKEN"
~~~

Trong CI, dùng environment variable theo quy ước Poetry thay vì ghi credential vào project. Source key nexus phải khớp tên dùng trong auth config.

### 6.5. Publish bằng Twine

Tạo source trong .pypirc hoặc sử dụng environment variables/secret injection. Ví dụ .pypirc không chứa token thật:

~~~ini
[distutils]
index-servers =
    nexus

[nexus]
repository = https://nexus.example.com/repository/pypi-hosted/
username = __token__
password = PLACEHOLDER_FROM_SECRET_STORE
~~~

Trong pipeline, thay placeholder từ secret store hoặc dùng Twine CLI arguments/environment theo hướng dẫn của phiên bản đang dùng. Upload:

~~~bash
python -m build
python -m twine check dist/*
python -m twine upload --repository-url \
  https://nexus.example.com/repository/pypi-hosted/ dist/*
~~~

Sau publish, kiểm tra package metadata qua /simple/<normalized-project-name>/, tải wheel/sdist và kiểm tra checksum. Tên project trong PyPI có quy tắc chuẩn hóa; dấu gạch, dấu chấm và underscore có thể được chuẩn hóa khi tra cứu.

Nexus hỗ trợ các chuẩn PyPI như PEP 658 và PEP 691 từ release 3.93, và PEP 700 từ 3.94 theo tài liệu Sonatype. Đây là khác biệt metadata/API; client cần hỗ trợ chuẩn tương ứng để tận dụng thông tin bổ sung. Không kết luận index hỏng chỉ vì client cũ không hiểu metadata mới.

Nguồn: [Sonatype – Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html), [Sonatype – PyPI Repositories](https://help.sonatype.com/en/pypi-repositories.html).

## 7. Kiểm tra Helm repository

### 7.1. Helm repository và OCI registry là hai cách phân phối khác nhau

Helm chart có thể được phân phối qua **Helm chart repository** truyền thống với index.yaml và archive .tgz, hoặc qua **OCI registry**. Client command khác nhau:

- Helm repository: helm repo add, helm repo update, helm search, helm pull.
- OCI: helm registry login, helm pull oci://..., helm push.

Không trộn URL chart repository với OCI path. Việc Nexus hỗ trợ format Helm/OCI và repository type cần được xác minh trên phiên bản triển khai.

### 7.2. Kiểm tra Helm chart repository

~~~bash
helm repo add nexus https://nexus.example.com/repository/helm-hosted/
helm repo update
helm search repo nexus
helm show chart nexus/sample-chart
helm pull nexus/sample-chart --version 1.2.3
~~~

Client cần đọc được index.yaml và chart archive. Metadata Chart.yaml thường chứa name, version, appVersion, dependencies và description. index.yaml ánh xạ chart/version đến archive URL; URL archive phải có thể truy cập và không trỏ nhầm host/path qua reverse proxy.

### 7.3. Kiểm tra publish

~~~bash
helm lint ./sample-chart
helm package ./sample-chart
~~~

Push vào hosted theo cơ chế Nexus/client được hỗ trợ ở release hiện tại. Helm CLI cơ bản không cung cấp một lệnh push phổ quát cho repository HTTP truyền thống như OCI. Với OCI, lệnh push thuộc registry:

~~~bash
helm registry login nexus.example.com
helm push sample-chart-1.2.3.tgz oci://nexus.example.com/helm
~~~

Registry path và tên repository phải khớp connector và cấu hình Nexus. Kiểm tra bằng pull sau push, không chỉ dựa vào response upload.

### 7.4. Provenance và digest

Nếu dùng file .prov, kiểm tra provenance file gắn đúng chart archive và chữ ký xác minh bằng keyring đáng tin cậy. Nếu chỉ dùng SHA256 checksum, nó chứng minh byte consistency khi so với nguồn checksum tin cậy; bản thân checksum tải từ cùng một nguồn bị xâm nhập không chứng minh publisher hợp lệ.

## 8. Docker: Registry API, tag, manifest và layer

### 8.1. Client và endpoint

Docker client nói chuyện với Registry API V2. Nexus Docker repository có thể dùng port connector hoặc reverse proxy/path routing theo cấu hình. Người vận hành phải biết client đang dùng hostname/port nào và mapping tới repository nào.

Kiểm tra registry API:

~~~bash
curl -i https://nexus.example.com/v2/
~~~

Response 200 hoặc 401 challenge có thể là hành vi hợp lệ tùy auth; 404/502 cần xem hostname/connector/path mapping. Không dùng curl /v2/ thay cho kiểm thử pull/push.

### 8.2. Login và pull

~~~bash
docker login nexus.example.com
docker pull nexus.example.com/team-a/base-image:1.4
~~~

Docker client thường gửi Basic credential đến token realm được registry chỉ định; bảng service account token của Sonatype đánh dấu Docker không hỗ trợ Bearer token theo standard client tooling, nên cấu hình service account token bằng Basic auth theo hướng dẫn hiện hành. Registry token challenge của Docker là một lớp giao thức khác; đừng nhầm nó với việc client trực tiếp gửi service account token trong Bearer header.

### 8.3. Push và verify

~~~bash
docker tag my-service:1.0 nexus.example.com/team-a/my-service:1.0
docker push nexus.example.com/team-a/my-service:1.0
docker pull nexus.example.com/team-a/my-service:1.0
docker image inspect nexus.example.com/team-a/my-service:1.0
~~~

Kiểm tra manifest/tag, digest, layer, hosted/proxy/group mà client đi tới. Publisher credential không dùng chung với pull-only account.

Tag có thể được cập nhật để trỏ tới manifest khác nếu policy cho phép. Với deployment production, pin bằng digest giảm mơ hồ về nội dung. Một tag thành công không chứng minh digest bất biến.

Nguồn: [Sonatype – Docker Repositories](https://help.sonatype.com/en/docker-repositories.html), [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

## 9. Go modules và Rust/Cargo

### 9.1. Go module proxy

Go module proxy protocol dùng các path có cấu trúc:

~~~text
<module>/@v/list
<module>/@v/<version>.info
<module>/@v/<version>.mod
<module>/@v/<version>.zip
~~~

Ví dụ repository URL:

~~~text
https://nexus.example.com/repository/go-group/
~~~

Cấu hình client:

~~~bash
export GOPROXY=https://nexus.example.com/repository/go-group/
export GOSUMDB=sum.golang.org
go list -m -versions golang.org/x/text
go mod download
go mod tidy
~~~

GOPROXY xác định nơi tải module; GOSUMDB điều khiển xác minh checksum transparency database. Khi dùng private module, cần cấu hình GOPRIVATE/GONOSUMDB phù hợp để tránh gửi module path nội bộ tới public checksum service hoặc proxy public. Không tắt checksum verification toàn cục chỉ để vượt lỗi xác thực.

Metadata Go là danh sách version, info, go.mod và zip; không phải một JSON index đơn giống NuGet V3. Nếu @v/list đúng nhưng .zip lỗi, điều tra riêng artifact path/cache/upstream.

### 9.2. Cargo registry

Cargo registry có index record cho từng crate, metadata config và crate archive. Client có thể dùng Git index hoặc sparse index; client version và config quyết định cách truy cập.

Ví dụ .cargo/config.toml cho sparse index:

~~~toml
[source.crates-io]
replace-with = "nexus"

[source.nexus]
registry = "sparse+https://nexus.example.com/repository/cargo-group/"
~~~

Nếu server hỗ trợ publish, khai báo registry:

~~~toml
[registries.nexus]
index = "sparse+https://nexus.example.com/repository/cargo-hosted/"
~~~

Token thường được cung cấp qua Cargo credential provider hoặc credential file; không giả định biến môi trường bất kỳ tự động được đọc. Service account token của Nexus có thể hỗ trợ Bearer cho Cargo theo ma trận Sonatype, nhưng vẫn cần đúng cấu hình client để gửi header.

Kiểm tra:

~~~bash
cargo search serde --registry nexus
cargo metadata --format-version 1
cargo fetch
~~~

cargo search phụ thuộc index/search support; cargo fetch chứng minh dependency archive có thể tải. Khi publish, sử dụng account có quyền add và kiểm tra registry index được cập nhật sau upload.

Nguồn: [Sonatype – Go Repositories](https://help.sonatype.com/en/go-repositories.html), [Rust/Cargo Repositories](https://help.sonatype.com/en/rust-cargo-repositories.html).

## 10. Raw: khi không có package metadata chuẩn

Raw phù hợp với file mà Nexus không cần phân tích theo package ecosystem: installer, binary bundle, static site, manifest nội bộ hoặc tài liệu phát hành. Nhưng Raw không tự cung cấp version resolution, dependency graph, package ID/version semantics hay metadata index chuẩn.

Mỗi file là một component riêng; đường dẫn do người vận hành thiết kế. Ví dụ:

~~~text
releases/
  payments-api/
    2.5.0/
      payments-api-2.5.0-linux-amd64.tar.gz
      payments-api-2.5.0.sha256
~~~

Upload bằng curl:

~~~bash
curl --fail --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./payments-api-2.5.0-linux-amd64.tar.gz \
  https://nexus.example.com/repository/raw-hosted/releases/payments-api/2.5.0/payments-api-2.5.0-linux-amd64.tar.gz
~~~

Download và checksum:

~~~bash
curl --fail --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --output ./downloaded.tar.gz \
  https://nexus.example.com/repository/raw-hosted/releases/payments-api/2.5.0/payments-api-2.5.0-linux-amd64.tar.gz

sha256sum ./downloaded.tar.gz
~~~

Upload thành công không tự tạo index.json, manifest package hay dependency metadata. Nếu người dùng cần tra cứu, hãy publish thêm manifest/checksum hoặc xây quy ước đường dẫn có thể dự đoán. Raw cũng không tự xác minh chữ ký số: xác minh GPG/cosign hoặc checksum bằng quy trình phát hành.

## 11. RubyGems, Composer, Conan, Terraform và Yum/APT

### 11.1. RubyGems

Client là gem và Bundler. Repository metadata có specs index; component là gem name/version.

~~~bash
gem sources --add https://nexus.example.com/repository/rubygems-group/
gem install rails
bundle install
~~~

Publish package gem vào hosted cần credential tương thích với gem client; repository URL và API key/token cần cấu hình theo hướng dẫn RubyGems của Nexus. Xác minh bằng gem list --remote, gem fetch hoặc bundle install, không chỉ GET root.

### 11.2. Composer (PHP)

Composer sử dụng repository metadata packages.json/provider metadata hoặc metadata tương ứng; package dist thường là archive. Cấu hình source:

~~~bash
composer config repositories.nexus composer \
  https://nexus.example.com/repository/composer-group/
composer clear-cache
composer install
~~~

Credential thường lưu trong auth.json hoặc Composer environment config; không commit auth.json. Xác định canonical package name vendor/package, version và dist URL trong metadata. Nếu metadata trả đúng nhưng dist URL 404, kiểm tra reverse proxy/hosted archive URL.

### 11.3. Conan

Conan có recipe và package binary; component có thể chứa nhiều asset như tarball, conanmanifest.txt, conaninfo.txt và metadata. Client là Conan CLI; cấu hình remote bằng remote add, login bằng remote login, upload bằng upload theo version Conan 1/2.

~~~bash
conan remote add nexus https://nexus.example.com/repository/conan-hosted/
conan remote login nexus "$NEXUS_USER" -p "$NEXUS_TOKEN"
conan upload "zlib/1.3.1" --remote=nexus --confirm
~~~

Kiểm tra recipe và binary package revision; một recipe tải thành công chưa chứng minh binary cho mọi OS/architecture/compiler profile đã có.

### 11.4. Terraform

Terraform Registry protocol phục vụ module/provider metadata và archive. Endpoint có API path riêng cho module/provider; client cấu hình qua CLI config, provider installation configuration và registry hostname. Service account token của Nexus dùng **Bearer** theo ma trận Sonatype, vì standard Terraform tooling không dùng Basic cho format này.

Ví dụ khai báo module:

~~~hcl
module "network" {
  source  = "nexus.example.com/platform/network/aws"
  version = "2.1.0"
}
~~~

Terraform có cơ chế token riêng trong CLI config/credentials helper. Không chèn Basic username/password chỉ vì curl download Raw hoạt động. Kiểm tra terraform init, module version list và provider download; provider registry và module registry có API path khác nhau.

### 11.5. Yum/RPM và APT/DEB

Yum/DNF dùng repodata metadata như repomd.xml, primary metadata và RPM files; APT dùng dists, Release/InRelease, Packages và DEB assets. Client thường gọi:

~~~bash
dnf makecache
dnf install example-package
apt-get update
apt-get install example-package
~~~

Các client có trust model riêng cho repository signing key và metadata signature. TLS authentication vào Nexus không thay thế GPG verification của package/repository metadata. Không disable gpgcheck hoặc signed-by chỉ để bỏ qua lỗi chữ ký; sửa signing key, metadata hoặc repository configuration.

Với APT, kiểm tra hỗ trợ group trước khi thiết kế vì support matrix của Nexus có thể khác giữa format. Một cấu hình APT hosted/proxy không có nghĩa có APT group.

Nguồn: [Sonatype – RubyGems Repositories](https://help.sonatype.com/en/rubygems-repositories.html), [Composer Repositories](https://help.sonatype.com/en/composer-repositories.html), [Conan Repositories](https://help.sonatype.com/en/conan-repositories.html), [Terraform Repositories](https://help.sonatype.com/en/terraform-repositories.html), [Yum Repositories](https://help.sonatype.com/en/yum-repositories.html), [Apt Repositories](https://help.sonatype.com/en/apt-repositories.html).

## 12. Kiểm tra metadata và component trong Nexus

Sau khi client hoạt động, operator cần xác minh Nexus đã ghi nhận package theo model của format.

### 12.1. Component và asset

- **Component:** đối tượng logic được nhận diện theo quy tắc format như package ID/version, GAV, name/version hoặc manifest.
- **Asset:** file cụ thể được lưu/serve; một component có thể chứa một hoặc nhiều asset.
- **Metadata/index:** thông tin để client tìm version, dependency hoặc URL artifact; có thể là file riêng, được trích xuất từ package hoặc được sinh theo định dạng.

| Format | Điều cần kiểm tra trong Browse/metadata |
|---|---|
| Maven | Group/artifact/version, POM, classifier, checksum, maven-metadata.xml |
| npm | Package name/version, tarball asset, package.json metadata và dist-tags |
| PyPI | Project/version, wheel/sdist, Simple API entry và metadata sidecar nếu hỗ trợ |
| NuGet | Package ID/version, .nupkg và nuspec |
| Docker | Repository, tag, manifest digest, media type và blob layers |
| Helm | Chart name/version, Chart.yaml, index.yaml, chart archive và .prov nếu có |
| Go | Module version list, .info/.mod/.zip |
| Cargo | Crate version, index record, checksum, crate archive |
| Raw | File path, byte size, checksum/manifest do đội phát hành quản lý |

### 12.2. Metadata không nhất thiết là asset độc lập

Ví dụ npm, Nexus có thể trích xuất package.json từ .tgz cho indexing/browsing mà không lưu metadata đó như một asset độc lập. Với Docker, manifest là component và layer là blob được manifest tham chiếu; một layer có thể được chia sẻ giữa nhiều image. Với Conan, component bao gồm nhiều asset. Vì vậy component count và file count không giống nhau.

Nếu UI Browse không hiển thị một file metadata mà client vẫn resolve được, kiểm tra mô hình component/asset trước khi kết luận mất dữ liệu. Ngược lại, thấy component trong Browse không chứng minh tất cả archive assets hoặc mọi platform variant đều có.

### 12.3. Kiểm tra qua REST API

Nexus REST API có endpoint thành phần và endpoint riêng cho format/repository. Trước khi tự động hóa:

1. Mở API Reference/OpenAPI của đúng Nexus instance.
2. Chọn endpoint list repositories/components/assets hoặc endpoint format cần thiết.
3. Xác định pagination, continuation token và các trường filter.
4. Gửi credential có quyền đọc metadata tương ứng.
5. So response với client chuẩn và checksum tải được.

Không giả định mọi format có endpoint upload giống nhau hoặc mọi component có cùng field version, name, path. Một REST API generic không thay thế protocol client chuẩn trong kiểm thử end-to-end.

Nguồn: [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html), [How Components are Defined](https://help.sonatype.com/en/nexus-repository-component-definitions.html).

## 13. Thiết kế authentication và CI theo từng luồng

### 13.1. Tách read và publish

~~~mermaid
flowchart LR
    BUILD["Build / test job"] -->|"read token"| GROUP["Group endpoint"]
    GROUP --> HOST["Hosted member"]
    GROUP --> PROXY["Proxy member"]
    RELEASE["Release job"] -->|"publish token"| TARGET["Hosted endpoint"]
    SECRETS["CI secret manager"] -.-> BUILD
    SECRETS -.-> RELEASE
~~~

Reader chỉ cần read group hoặc repository được duyệt. Publisher chỉ cần add/write vào hosted target. Operator quản trị cấu hình group/member; pipeline không cần repository admin privilege.

### 13.2. Xác định Basic/Bearer bằng ma trận, không đoán

Trước khi thêm service account token:

1. Tìm format trong bảng Service Account Tokens của Sonatype.
2. Nếu Bearer = Yes, xác định client có thể gửi Authorization Bearer tới registry endpoint.
3. Nếu Bearer = No, dùng Basic auth theo hướng dẫn client/format.
4. Thử read bằng account giới hạn quyền.
5. Thử publish vào hosted test nếu luồng cần ghi.
6. Thu hồi token thử và xác nhận token hết hiệu lực.

Một số ví dụ dễ nhầm:

- Docker service-account token: Basic theo standard Docker client tooling; Docker Bearer token challenge vẫn là phần protocol registry riêng.
- NuGet/PyPI/Helm/RubyGems: Basic theo bảng tương thích.
- Terraform: Bearer theo bảng; không áp Basic chỉ vì endpoint là HTTPS.
- Go/Cargo/npm/Maven: có thể hỗ trợ Bearer nếu client và cấu hình thực sự gửi được token.

### 13.3. CI không làm lộ secret

Ví dụ Bash tạo file config tạm:

~~~bash
set +x
umask 077
CONFIG_FILE="$(mktemp)"
trap 'rm -f "$CONFIG_FILE"' EXIT

# Tạo cấu hình client từ biến secret của runner.
# Không echo biến, không in file config vào log.
printf '%s\n' \
  "https://nexus.example.com/repository/example-group/" \
  > "$CONFIG_FILE"

# Gọi client với config đã được kiểm soát.
~~~

Đoạn trên chỉ minh họa quyền file và cleanup; nội dung thực tế phải theo schema riêng của pip, Helm, Docker, Cargo hoặc client khác. Đừng tạo một file generic rồi kỳ vọng mọi client hiểu cùng cú pháp auth.

## 14. Lab tổng hợp: onboard một format mới

### Điều kiện

- Có Nexus staging hoặc repository test được phép sử dụng.
- Có hosted/proxy/group phù hợp với format và ma trận hỗ trợ.
- Có user reader và publisher riêng.
- Có một package/manifest không nhạy cảm, version duy nhất.
- Có client chuẩn và phiên bản được hỗ trợ.
- Có checksum hoặc digest nguồn để xác minh.

### Thực hiện

**Bước 1 — Ghi nhận endpoint**

Ghi URL hosted, proxy, group, protocol version và upstream. Với format có endpoint index riêng, ghi chính xác index URL; không chỉ ghi hostname.

**Bước 2 — Xác minh authentication**

Kiểm tra service-account token support Basic/Bearer. Dùng reader GET index/list/version. Ghi lại principal, quyền và kết quả HTTP; không ghi token.

**Bước 3 — Kiểm tra metadata**

Đọc metadata của package đã biết bằng client hoặc request phù hợp:

- PyPI: /simple/<project>/.
- Helm: index.yaml.
- Docker: manifest/tag/digest qua Registry API.
- Go: /@v/list và version files.
- Cargo: registry index entry/config.
- Raw: path/manifest do tổ chức định nghĩa.

**Bước 4 — Kiểm tra download**

Pull/restore/install package/version cụ thể bằng client chuẩn; so checksum/digest với nguồn chuẩn. Nếu group có nhiều member, kiểm tra member order và nguồn component.

**Bước 5 — Kiểm tra publish**

Publish một version mới lên hosted test với publisher token. Xác minh HTTP/client status, Browse component/assets, metadata được cập nhật và read-back qua group.

**Bước 6 — Kiểm tra âm tính**

- Reader không thể push vào hosted.
- Publisher không thể sửa cấu hình repository/group.
- Token không được gửi tới host khác.
- Package/version không thuộc namespace được phép không được resolve từ nguồn ngoài ý định.

**Bước 7 — Ghi nhận kết quả**

Lưu client name/version, repository name, endpoint, auth mechanism (không lưu credential), metadata sample đã loại bỏ thông tin nhạy cảm, component identity, asset list, checksum/digest và log status.

### Mẫu kết quả kiểm thử

| Trường | Giá trị cần điền |
|---|---|
| Format | PyPI / Helm / Docker / Go / Cargo / Raw / ... |
| Nexus version/edition | Bản đang triển khai |
| Client + version | pip, helm, docker, go, cargo... |
| Repository | hosted/proxy/group và tên |
| Endpoint | URL/index/protocol |
| Authentication | Basic/Bearer/khác theo client |
| Principal | Reader/publisher account name |
| Metadata check | Thành công/thất bại và resource cụ thể |
| Download check | Package/version và HTTP/client result |
| Publish check | Package/version và hosted target |
| Integrity | SHA-256 hoặc digest |
| Findings | Lỗi, giới hạn và hành động |

## 15. Troubleshooting theo dấu hiệu

| Triệu chứng | Lớp có khả năng liên quan | Cách xử lý đầu tiên |
|---|---|---|
| 401 Unauthorized | Authentication/realm/token | Xác định client gửi Basic hay Bearer, URL auth scope và token còn hiệu lực |
| 403 Forbidden | Authorization | Kiểm tra read/add privilege trên endpoint thực tế |
| 404 ở index hoặc archive | URL/protocol/member/cache | Kiểm tra suffix/path, metadata entry, member và upstream |
| 405 Method Not Allowed | Dùng sai HTTP method/client endpoint | Dùng client chuẩn; phân biệt GET index, POST/PUT upload |
| 415 Unsupported Media Type | Client gửi content type/protocol không đúng | Kiểm tra format/API version và client version |
| 429 Too Many Requests | Upstream rate limit | Tăng cache TTL hợp lý, credentials upstream, giảm fan-out |
| 502 Bad Gateway | Protocol mismatch, upstream hoặc reverse proxy | Kiểm tra service index, remote health và path routing |
| Index trả 200 nhưng restore/install lỗi | Metadata hoặc archive URL lỗi | Lấy resource link từ index và thử download riêng |
| Publish trả 200 nhưng client không thấy version | Metadata/index chưa cập nhật, group order/cache | Kiểm tra hosted trực tiếp rồi group; invalidate chỉ khi có bằng chứng |
| Client local chạy, CI thất bại | Config precedence/credential store khác | Xác định tên config/source và version, không in secret |
| Browse có component nhưng thiếu asset | Format multi-asset hoặc package publish thiếu file | Kiểm tra component model và archive contents |
| Digest khác | Tag di chuyển, sai member hoặc artifact khác nguồn | Pin digest, kiểm tra manifest và member order |
| GPG/signature fail | Trust key hoặc metadata/package signature | Kiểm tra signing key và chữ ký; không tắt verification để né lỗi |
| Raw URL tải được nhưng không có version list | Hành vi format Raw | Tự quản lý manifest/path; Raw không sinh package index chuẩn |

### Chẩn đoán theo tầng

1. **Client:** tên và version; câu lệnh chính xác; config file thực tế; source/registry/remote.
2. **Endpoint:** hostname, port, reverse proxy, context path, suffix/index và protocol.
3. **Authentication:** Basic/Bearer, token type, realm và credential scope.
4. **Authorization:** quyền read/add/browse, group privilege và content selector.
5. **Metadata:** schema, version list, manifest, package metadata, checksum entry.
6. **Artifact:** file path, size, digest, media type, archive contents và platform variant.
7. **Upstream/cache:** remote URL, blocked state, TTL, negative cache, rate limit và DNS/TLS.

Không thay token khi nguyên nhân là URL sai; không invalidate cache khi nguyên nhân là format protocol; không xóa blob khi metadata/index chưa được truy xuất đúng.

## 16. Checklist vận hành cho format mới

### Trước tích hợp

- [ ] Xác minh Nexus hỗ trợ format và repository types mong muốn trong release/edition hiện tại.
- [ ] Ghi client chuẩn và version tương thích.
- [ ] Xác định endpoint/protocol, path index và upload URL.
- [ ] Xác định component identity, asset structure và metadata source.
- [ ] Xác định Basic/Bearer capability của service account token theo format.

### Khi cấu hình

- [ ] Hosted/proxy/group được dùng đúng vai trò.
- [ ] Group chỉ chứa member cùng format và member order được phê duyệt.
- [ ] Reader/publisher/operator có role tách biệt.
- [ ] Credential nằm trong CI secret store và được scope theo host/path.
- [ ] TLS certificate, outbound access và upstream auth đúng.
- [ ] Client config không ghi secret vào Git/log/cache/artifact.

### Khi nghiệm thu

- [ ] Index/metadata đọc được bằng đúng client.
- [ ] Package/archive pull thành công.
- [ ] Publish vào hosted test thành công.
- [ ] Read-back qua group đúng version/component.
- [ ] Checksum/digest phù hợp với nguồn tin cậy.
- [ ] Test quyền âm tính và token revoke.
- [ ] Ghi nhận client/version/endpoint/auth/metadata để vận hành sau này.

### Ghi nhớ cuối bài

**Format quyết định client, protocol, authentication và metadata.** Nexus cung cấp điểm quản lý chung nhưng không làm cho pip, Helm, Docker, Go, Cargo hay Raw dùng cùng endpoint hoặc cùng cách gửi token. Hãy kiểm tra format support trước, chọn đúng client, tra Basic/Bearer compatibility, xác minh metadata/index và kiểm tra artifact bằng checksum/digest. Tách read/publish permission và giữ token trong secret store để tích hợp format mới an toàn trong CI/CD.

## 17. Tài liệu tham khảo

1. [Sonatype – Formats](https://help.sonatype.com/en/formats.html): danh sách format và ma trận hosted/proxy/group.
2. [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): Basic/Bearer support theo từng format.
3. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, group, transitive members và member order.
4. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): cấu hình khác nhau theo format/type.
5. [Sonatype – Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html): component/asset identity theo format.
6. [Sonatype – Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html): pip, uv, Poetry, Twine và PyPI metadata standards.
7. [Sonatype – Docker Repositories](https://help.sonatype.com/en/docker-repositories.html): Docker Registry API và repository configuration.
8. [Sonatype – Go Repositories](https://help.sonatype.com/en/go-repositories.html): Go module proxy protocol.
9. [Sonatype – Rust/Cargo Repositories](https://help.sonatype.com/en/rust-cargo-repositories.html): Cargo registry client/configuration.
10. [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html): filter access theo format/path và format-specific attributes.
11. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): REST API và OpenAPI của Nexus.
12. [Sonatype – Repository Import](https://help.sonatype.com/en/repository-import.html): cấu trúc file khi import theo format.
13. [Sonatype Support – Programmatic Upload](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): ưu tiên client chính thức theo format.
