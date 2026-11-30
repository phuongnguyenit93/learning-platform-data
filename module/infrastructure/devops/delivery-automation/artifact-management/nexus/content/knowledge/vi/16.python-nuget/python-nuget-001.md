# Tạo PyPI hosted, proxy và group theo khả năng hỗ trợ trong Nexus Repository

## 1. Mục tiêu và phạm vi

**Sonatype Nexus Repository** quản lý package Python theo định dạng **PyPI**. Đội DevOps dùng **Hosted** để lưu package nội bộ, **Proxy** để truy cập và cache package từ PyPI hoặc index tương thích, và **Group** để cung cấp endpoint cài đặt thống nhất cho developer/CI.

Bài học thuộc chương **Python và NuGet**, tập trung tạo PyPI Hosted, Proxy và Group theo khả năng hỗ trợ, sau đó cấu hình client để publish và install package. Nội dung gồm kiến trúc, repository setup, Simple Repository API, PEP/version compatibility, authentication, TLS, CI/CD, cache, kiểm thử và xử lý sự cố. Cuối bài phân biệt NuGet để tránh nhầm hai package format.

Sau bài học, bạn có thể chọn đúng type; tạo Proxy trỏ tới PyPI public hoặc index tương thích; tạo Hosted lưu wheel/sdist; tạo Group với member order có chủ đích; kiểm tra PEP 503/658/691/700/714; cấu hình pip, uv, Poetry và Twine; xác minh metadata, package, checksum và quyền truy cập.

> **Mốc tài liệu:** 30/11/2026. Nội dung dựa trên tài liệu Sonatype PyPI/NuGet và standards PyPA được đối chiếu ngày này. UI Nexus One và Classic UI có tên menu khác nhau; version, edition, deployment và feature availability phải được kiểm tra trên instance thật.

## 2. Vai trò của ba loại PyPI repository

| Loại | Vai trò | Dữ liệu đi vào | Cách dùng |
|---|---|---|---|
| **PyPI Hosted** | Lưu package do tổ chức build/publish | Developer hoặc CI upload wheel/sdist | Consumer nội bộ tải package riêng |
| **PyPI Proxy** | Cache nội dung từ PyPI public/index tương thích | Nexus fetch từ remote khi có request | Consumer tải package public qua Nexus |
| **PyPI Group** | Kết hợp Hosted, Proxy và Group member thành endpoint đọc | Group truy vấn member theo cấu hình | pip/uv/Poetry dùng một index |

~~~mermaid
flowchart LR
    CI["CI build + Twine/Poetry"] --> H["PyPI Hosted"]
    DEV["Developer / CI install"] --> G["PyPI Group"]
    G --> H
    G --> P["PyPI Proxy"]
    P --> U["PyPI.org / index upstream"]
~~~

**Publish vào Hosted; install qua Group.** Proxy phục vụ package bên ngoài và cache chúng. Group không phải đích upload wheel theo workflow thông thường; việc Group chứa Hosted không tự cấp quyền ghi. Nếu package private có cùng tên với package public, member order và policy quyết định kết quả; cần quản lý namespace để tránh dependency confusion.

Ví dụ kiến trúc:

| Repository | Format/type | Remote/member | Mục đích |
|---|---|---|---|
| pypi-internal | PyPI / Hosted | Không có upstream | Package nội bộ |
| pypi-proxy | PyPI / Proxy | https://pypi.org/ | Cache package public |
| pypi-all | PyPI / Group | pypi-internal, pypi-proxy | Endpoint pip/uv/Poetry dùng chung |

## 3. Simple Repository API và version compatibility

PyPI client dùng **Simple Repository API**, không dùng Maven GAV layout. Endpoint thường có dạng:

~~~text
https://nexus.example.internal/repository/pypi-all/simple/
https://nexus.example.internal/repository/pypi-all/simple/requests/
~~~

### 3.1. PEP 503 — HTML Simple API

Nexus hỗ trợ đầy đủ PEP 503: index HTML tiêu chuẩn cho danh sách project và package files. Tên project được chuẩn hóa: chữ hoa/chữ thường và dấu chấm, gạch dưới, gạch ngang được xử lý tương đương. Ví dụ My_Package có thể được tra như my-package. Khi chẩn đoán 404, kiểm tra URL có hậu tố /simple/, tên project chuẩn hóa, repository member và quyền read.

### 3.2. PEP 658 — distribution metadata

Từ **Nexus 3.93**, PEP 658 cho phép Simple API cung cấp core distribution metadata riêng qua thuộc tính HTML **data-dist-info-metadata**. Resolver có thể đọc metadata mà chưa cần tải cả wheel/sdist.

### 3.3. PEP 691 — JSON Simple API

Từ **3.93 trên self-hosted deployment**, Nexus hỗ trợ JSON representation của Simple API qua content negotiation. Client gửi Accept header **application/vnd.pypi.simple.v1+json**; server có thể trả JSON khi hỗ trợ. Client cũ tiếp tục dùng HTML PEP 503.

### 3.4. PEP 700 — JSON metadata bổ sung

Từ **Nexus 3.94**, PEP 700 bổ sung dữ liệu trong JSON Simple API:

- **versions**: các version của package, sắp xếp theo PEP 440 khi được phát ra.
- **files[].size**: kích thước distribution theo byte.
- **files[].upload-time**: thời điểm upload ISO 8601 UTC khi có dữ liệu.
- **meta.api-version**: có thể là v1.1 khi response đáp ứng yêu cầu PEP 700.

Với Proxy, upload time thể hiện thời điểm package được upload lên upstream; với Hosted, thể hiện thời điểm ingest tại Nexus. Không xem hai giá trị là cùng một nguồn thời gian.

### 3.5. PEP 714 — tên trường metadata

Nexus hỗ trợ tên trường cập nhật theo PEP 714:

| API representation | Tên trường |
|---|---|
| HTML Simple API | data-core-metadata |
| JSON Simple API | core-metadata |

Tooling tự viết cần hiểu tên trường mới, không hardcode tên cũ dist-info-metadata. Ưu tiên parser/client packaging hiện đại.

### 3.6. Repair khi nâng cấp 3.95

Khi nâng cấp lên **Nexus 3.95.0**, Nexus tự repair Content-Type của các PyPI cached .whl.metadata trước đây. Repair áp dụng cho **Hosted và Proxy**; Group không lưu local asset nên không bị ảnh hưởng. Với HA rolling upgrade, repair hoàn tất sau khi toàn bộ node được nâng; nếu timeout thì được retry khi node khởi động tiếp. Không cần admin chạy repair thủ công cho trường hợp upgrade này.

### 3.7. Client compatibility

Tài liệu Sonatype nêu các client hỗ trợ PEP 658/691:

| Client | Version |
|---|---|
| pip | 23.1 trở lên |
| uv | 0.1.0 trở lên |
| Poetry | 1.8 trở lên |

Với PEP 700 upload-time/audit workflows, dùng **Poetry 2.x** để khai thác metadata này. Client cũ không hỗ trợ PEP 658/691 có thể nhận legacy behavior, bao gồm response 503 trong tình huống không tương thích được mô tả. Sau upgrade Nexus, kiểm tra cả server lẫn client.

## 4. Tạo PyPI Proxy repository

PyPI Proxy cache package từ index bên ngoài. Trước khi tạo, xác định upstream, remote authentication, CA/TLS, outbound firewall, endpoint consumer và cache policy.

### 4.1. Tạo qua Nexus One UI

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Trong **Select Format**, chọn **PyPI**.
4. Trong **Select Type**, chọn **Proxy**.
5. Đặt Name, ví dụ pypi-proxy.
6. Nhập Remote Storage URL, ví dụ https://pypi.org/.
7. Chọn Blob Store.
8. Hoàn tất tùy chọn cần thiết rồi chọn **Create repository**.

Trong Classic UI, vào **Settings → Repository → Repositories → Create repository**, chọn recipe **pypi (proxy)**, nhập repository name, remote storage và blob store.

### 4.2. Remote URL: root hay /simple?

Tài liệu Sonatype hiện hành nói PyPI Proxy hỗ trợ remote URL phục vụ package qua **/simple endpoint hoặc root index**. Điều này hữu ích với index như pypi.nvidia.com vốn không nhất thiết theo convention /simple. UI/API khi tạo Proxy cung cấp lựa chọn liên quan để chỉ định semantics upstream URL.

| Upstream | Remote URL minh họa | Lưu ý |
|---|---|---|
| PyPI chính | https://pypi.org/ | Index public phổ biến |
| Index vendor | https://pypi.nvidia.com/ | Theo hướng dẫn endpoint root của vendor |
| Index khác | Root hoặc Simple endpoint | Cấu hình theo docs nhà cung cấp |

Không tự thêm /pypi vào remote URL vì một hướng dẫn cũ hoặc đường download có đoạn /pypi. Sai remote path có thể khiến package list rỗng hoặc link tải không hợp lệ. Nexus rewrite response body của Simple index khi proxy PyPI content; ETag hiển thị trong Browse/client có thể khác ETag Nexus gửi upstream trong conditional GET. Khi debug cache, so request upstream và response Nexus, không yêu cầu hai ETag giống nhau.

### 4.3. Blob store và cache policy

- Chọn blob store đủ capacity và theo dõi storage growth.
- Xác nhận Nexus có outbound DNS/TLS/network tới upstream.
- Cấu hình remote auth nếu upstream private.
- Chọn Maximum Component Age, Metadata Age, Negative Cache TTL phù hợp tần suất package update.
- Theo dõi proxy request, 404 cache, upstream rate limit và cleanup policy.

Không dọn blob trực tiếp để refresh index; dùng repository action được hỗ trợ.

## 5. Tạo PyPI Hosted repository

Hosted dùng để publish package do tổ chức sở hữu hoặc được phép phân phối nội bộ.

### 5.1. Tạo qua Nexus One UI

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn format **PyPI**.
4. Chọn type **Hosted**.
5. Đặt tên, ví dụ pypi-internal.
6. Chọn **Blob Store**.
7. Kiểm tra deployment policy và cấu hình bổ sung rồi tạo repository.

Trong Classic UI, chọn recipe **pypi (hosted)**. Các trường bổ sung có thể khác theo Nexus version/edition.

### 5.2. Chính sách Hosted

Hosted lưu distribution do CI upload. Nên:

- Chỉ cấp quyền upload cho pipeline/team sở hữu package.
- Tách account publish khỏi account read.
- Chọn deployment policy kiểm soát ghi đè cùng version.
- Bảo vệ release đã phát hành; dùng version mới khi thay đổi nội dung.
- Giữ metadata, wheel, sdist, checksum và provenance theo chính sách.
- Gắn cleanup/retention với loại package và thời gian sử dụng.

Một package Python có thể có wheel cho nhiều Python version/ABI/platform và sdist source. Không đồng nhất một version với một file; kiểm kê toàn bộ distribution thuộc release.

### 5.3. Package artifact cần upload

Ví dụ project build ra:

~~~text
dist/
  acme_client-1.2.0-py3-none-any.whl
  acme_client-1.2.0.tar.gz
~~~

Wheel là distribution đã build; sdist là source distribution. Nếu tổ chức chỉ cho phép một loại, ghi rõ policy. Với package native extension, cần test wheel tags, Python ABI và OS/architecture của consumer.

## 6. Tạo PyPI Group repository

Group cung cấp endpoint duy nhất kết hợp PyPI Hosted/Proxy hoặc Group khác.

### 6.1. Tạo qua Nexus One UI

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn format **PyPI**.
4. Chọn type **Group**.
5. Đặt tên, ví dụ pypi-all.
6. Chọn Blob Store nếu UI yêu cầu.
7. Thêm member repositories theo thứ tự mong muốn.
8. Tạo repository và kiểm tra endpoint.

Trong Classic UI, chọn recipe **pypi (group)**; nhập repository name, blob store và member repositories theo thứ tự.

### 6.2. Member order và namespace

~~~text
pypi-all
  1. pypi-internal
  2. pypi-proxy
~~~

Thứ tự trên đặt package nội bộ trước public proxy trong thiết kế minh họa. Kiểm tra hành vi merge/duplicate của PyPI Group trên build thực tế; không dựa vào một thứ tự tưởng tượng để bảo đảm security. Tránh package nội bộ trùng tên project public. Nếu consumer dùng tên package không namespace và PyPI public có cùng tên, nguy cơ dependency confusion xuất hiện nếu pipeline resolve từ nguồn ngoài dự kiến.

**Group là endpoint read cho consumer.** CI upload bằng Twine/Poetry vào Hosted cụ thể, không dùng Group URL làm upload target.

### 6.3. Xác minh Group

1. Kiểm tra Group online và đúng format PyPI.
2. Mở URL Simple API của Group.
3. Xác nhận package từ Hosted hiện diện.
4. Xác nhận package public từ Proxy có thể resolve.
5. Kiểm tra role read trên Group.
6. Dùng pip/uv/Poetry với cache sạch để install.

## 7. Cấu hình pip để install qua Group

pip thường dùng pip.conf (Unix/macOS) hoặc pip.ini (Windows):

~~~ini
[global]
index-url = https://nexus.example.internal/repository/pypi-all/simple
timeout = 30
~~~

Hoặc dùng biến môi trường:

~~~bash
export PIP_INDEX_URL="https://nexus.example.internal/repository/pypi-all/simple"
~~~

Chỉ định rõ endpoint Group giúp dependency public và private đi qua cùng chính sách. Nếu repository yêu cầu auth, dùng .netrc được bảo vệ hoặc cơ chế credential được phê duyệt; tránh nhúng password vào URL vì có thể lộ qua log/process list.

Kiểm tra:

~~~bash
pip config list -v
pip index versions requests
pip install requests
~~~

Lệnh kiểm tra version phụ thuộc pip version; khi cần có thể install một package canary. Dùng HTTPS với CA hợp lệ. Với private CA, cài CA vào trust store hoặc cấu hình certificate bundle. Không tắt TLS verification trong production.

## 8. Cấu hình uv

uv có thể dùng index trong pyproject.toml:

~~~toml
[[tool.uv.index]]
name = "nexus"
url = "https://nexus.example.internal/repository/pypi-all/simple"
default = true
~~~

Hoặc dùng biến môi trường:

~~~bash
export UV_INDEX_URL="https://nexus.example.internal/repository/pypi-all/simple"
uv pip install requests
~~~

Khi dùng nhiều index, khai báo tên rõ ràng và chính sách ưu tiên phù hợp. Không cấu hình public PyPI song song ngoài ý muốn nếu mục tiêu là buộc mọi traffic qua Nexus. Với uv authentication, dùng credential provider/secret manager hoặc cơ chế client hỗ trợ; không commit URL gắn username/password.

## 9. Cấu hình Poetry

Khai báo source:

~~~bash
poetry source add --priority=primary nexus \
  https://nexus.example.internal/repository/pypi-all/simple
~~~

Credential qua Poetry config:

~~~bash
poetry config http-basic.nexus <USERNAME> <TOKEN>
~~~

Trong automation, cấp secret từ CI secret store và bảo đảm không echo lệnh đã mở rộng token. Với Poetry 2.x, kiểm tra source priority và lockfile theo cách project đang quản lý. Package nội bộ nên có source policy rõ ràng, không dựa vào thứ tự index ngẫu nhiên.

## 10. Publish package bằng Twine hoặc Poetry

**Upload chỉ tới PyPI Hosted**, ví dụ pypi-internal. Đặt alias trong .pypirc:

~~~ini
[distutils]
index-servers =
    nexus-hosted

[nexus-hosted]
repository = https://nexus.example.internal/repository/pypi-internal/
username = <NEXUS_PUBLISH_USER>
password = <NEXUS_PUBLISH_TOKEN>
~~~

File chứa credential cần lưu ngoài Git và hạn chế ACL; trong CI có thể tạo tạm trong workspace rồi xóa sau job. Không dùng password admin.

Build và publish:

~~~bash
python -m build
twine check dist/*
twine upload -r nexus-hosted dist/*
~~~

Với Poetry:

~~~bash
poetry build
poetry publish -r nexus-hosted
~~~

Sau upload, kiểm tra package qua Nexus UI hoặc client read-only từ Group. Thành công của riêng lệnh Twine chưa chứng minh consumer đã cài được package; cần test GET/download qua Group và xác nhận metadata đúng.

### 10.1. Twine với URL trực tiếp

Có thể truyền repository URL thay alias:

~~~bash
twine upload --repository-url \
  https://nexus.example.internal/repository/pypi-internal/ \
  dist/*
~~~

Credentials vẫn phải được cấp an toàn theo Twine/.pypirc/CI. Không đặt token trực tiếp trong command line. Twine dùng endpoint upload của Hosted; hậu tố /simple là cho install/search, không phải upload URL.

## 11. Authentication và bảo vệ secret

| Client | Install/read | Publish |
|---|---|---|
| pip | pip.conf/pip.ini, environment, .netrc qua HTTP stack | Không dùng pip để upload |
| uv | pyproject.toml, environment và auth provider theo client | Có thể phối hợp Twine hoặc publish flow tương ứng |
| Poetry | Source trong pyproject và Poetry config | poetry publish tới Hosted |
| Twine | Không phải client install | .pypirc hoặc credential flags; không hỗ trợ .netrc theo Sonatype |

### 11.1. .netrc

pip đọc .netrc qua HTTP library:

~~~text
machine nexus.example.internal
login <USERNAME>
password <TOKEN>
~~~

Trên Linux/macOS, khóa quyền file:

~~~bash
chmod 600 ~/.netrc
~~~

Windows dùng %HOME%\\_netrc. Host trong .netrc phải khớp chính xác host repository URL. Twine **không hỗ trợ .netrc**; dùng .pypirc hoặc credential method Twine hỗ trợ.

### 11.2. TLS và CA

Sonatype khuyến nghị phục vụ Nexus qua HTTPS. Với CA nội bộ, xác minh certificate:

~~~bash
openssl verify nexus-ca.pem
~~~

pip có thể dùng certificate bundle trong pip.conf:

~~~ini
[global]
index-url = https://nexus.example.internal/repository/pypi-all/simple
cert = /etc/ssl/certs/company-ca.pem
~~~

uv hỗ trợ SSL_CERT_FILE theo môi trường; Poetry có cấu hình certificates theo source. Không dùng HTTP cleartext hoặc trusted-host để né lỗi chứng chỉ khi production có thể được cấu hình HTTPS chuẩn.

### 11.3. Tách read và publish

- Developer/CI read: quyền read/browse trên Group.
- CI publisher: quyền upload trong Hosted đúng team.
- Auditor: quyền đọc metadata/package.
- Nexus admin: chỉ quản trị, không dùng cho build job thường xuyên.

Dùng user token riêng, xoay vòng, thu hồi khi runner/nhân sự không còn quyền. Không đưa password vào URL, shell history, log, build artifact hoặc source control.

## 12. Kiểm tra PEP 658/691/700 qua HTTP

Thử HTML và JSON Simple API:

~~~bash
curl --fail --silent --show-error \
  https://nexus.example.internal/repository/pypi-all/simple/requests/

curl --fail --silent --show-error \
  -H "Accept: application/vnd.pypi.simple.v1+json" \
  https://nexus.example.internal/repository/pypi-all/simple/requests/
~~~

Trong HTML response, từ Nexus 3.93 có thể thấy data-dist-info-metadata theo PEP 658. JSON response PEP 691 được chọn qua Accept header. Từ Nexus 3.94, PEP 700 có thể đưa API version v1.1, version list, file size và upload-time vào JSON package detail.

Với Hosted package cũ, tài liệu Sonatype đề cập tác vụ **Repair - Rebuild PyPI Repository Metadata** để bổ sung PEP 700 fields cho package hiện có. Đây là repair metadata có chủ đích; không nhầm với xóa binary hoặc invalidate proxy cache.

## 13. NuGet khác PyPI như thế nào?

Chương này đặt PyPI làm trọng tâm. NuGet là ecosystem .NET với repository protocol riêng, không dùng Simple API hay pip:

| Khía cạnh | PyPI | NuGet |
|---|---|---|
| Package manager | pip, uv, Poetry, Twine | dotnet CLI, NuGet CLI, Visual Studio |
| Package file | wheel, sdist (.tar.gz/.zip) | .nupkg, symbol .snupkg |
| Index/feed API | PyPI Simple API (PEP 503/691) | NuGet v2/v3 endpoints |
| Upload | Twine/Poetry tới PyPI Hosted | dotnet nuget push/NuGet API key tới NuGet Hosted |
| Resolve | Simple index + package links/metadata | NuGet feed service/index/resource endpoints |
| Repository types | Hosted/Proxy/Group | Hosted/Proxy/Group |

Sonatype công bố Nexus hỗ trợ NuGet v2/v3, Hosted/Proxy/Group, Community và Pro self-hosted cùng Cloud theo tài liệu NuGet. Từ **3.95.0**, Nexus bổ sung:

- **Chocolatey** registry qua NuGet repositories, có thể proxy/host và expose qua Group.
- **.snupkg** symbol package và Microsoft Symbol Server Protocol (SymSrv/SSQP) cho phân phối portable PDB theo yêu cầu debugger.

Các mốc NuGet này không liên quan trực tiếp tới khả năng PyPI. Không áp dụng NuGet v3 URL hoặc API key flow cho pip/Twine.

## 14. Bài thực hành: xây dựng PyPI nội bộ cho team Python

**Bối cảnh:** tổ chức có package private acme-forecast và muốn tải package public qua một index duy nhất. Nexus instance hỗ trợ PyPI format. Đội DevOps có quyền quản trị repository; CI có publisher account; developer chỉ có quyền đọc.

### Nhiệm vụ A — tạo ba repository

1. Tạo PyPI Proxy tên pypi-proxy, remote URL https://pypi.org/, blob store phù hợp.
2. Tạo PyPI Hosted tên pypi-internal, đặt deployment policy theo quy định.
3. Tạo PyPI Group tên pypi-all, member order pypi-internal trước pypi-proxy theo thiết kế.
4. Ghi URL Simple API của Group và Hosted upload URL.
5. Kiểm tra trạng thái online và quyền read/write.

### Nhiệm vụ B — build và publish

1. Tạo project Python tối thiểu có pyproject.toml, metadata name/version và module.
2. Build wheel và sdist bằng python -m build.
3. Chạy twine check dist/*.
4. Cấu hình alias trong .pypirc dùng Nexus Hosted.
5. Upload bằng Twine; không sử dụng Group làm upload destination.
6. Kiểm tra package và distribution files trong Hosted.

### Nhiệm vụ C — install qua Group

1. Cấu hình pip index-url trỏ pypi-all/simple.
2. Cài acme-forecast từ Group.
3. Cài package public như requests qua cùng Group.
4. Xác nhận Proxy fetch/cache package public, Hosted phục vụ package private.
5. Dùng user read thử upload; thao tác phải bị từ chối.
6. Dùng cache sạch hoặc package version canary để pip local cache không che request tới Nexus.

### Nhiệm vụ D — kiểm tra standards

1. Request HTML Simple API và kiểm tra PEP 503.
2. Nếu server từ 3.93, request PEP 658 metadata và JSON PEP 691.
3. Nếu server từ 3.94, kiểm tra PEP 700 fields.
4. Nếu upgrade lên 3.95, xác minh repair Content-Type cho cached .whl.metadata theo tài liệu.
5. Ghi pip/uv/Poetry version và phản hồi thực tế; phân biệt feature server với khả năng client.

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Publish vào pypi-internal | Thành công bằng publisher account |
| Install từ pypi-all | Thành công bằng read account |
| Public package | Proxy fetch/cache |
| Private package | Hosted phục vụ qua Group |
| User chỉ đọc upload | Bị từ chối |
| PEP 658/691 | Chỉ xác nhận nếu Nexus/client version hỗ trợ |
| PEP 700 | Xác nhận trên Nexus 3.94+ và JSON response phù hợp |

## 15. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| pip báo không tìm thấy version | URL thiếu /simple, tên project sai, Group/member sai | pip config list -v; kiểm tra Simple API |
| Danh sách project rỗng | Proxy remote URL sai hoặc upstream index sai path | So remote URL và upstream trực tiếp |
| Download link trỏ sai host | Reverse proxy/public base URL hoặc upstream rewrite | Xem Simple HTML/JSON |
| 401 | Chưa xác thực, token sai, host không khớp .netrc | Kiểm tra credential và URL host |
| 403 | Thiếu read/browse hoặc policy/selector chặn | Kiểm tra role và repository |
| Upload Twine thất bại | Dùng Group thay Hosted, endpoint/credential sai | Kiểm tra .pypirc, user add/edit |
| Twine không lấy .netrc | Twine không hỗ trợ .netrc theo Sonatype | Dùng .pypirc hoặc credential method của Twine |
| Hosted có nhưng Group không thấy | Member thiếu, Group metadata hoặc permission | Kiểm tra Group member list/order và URL |
| Version mới chưa xuất hiện | Proxy metadata/negative cache/remote index | Kiểm tra upstream, TTL, invalidate đúng repository |
| PEP 658/691 không thấy | Nexus trước 3.93 hoặc client/header không phù hợp | Kiểm tra build, Accept header, client |
| PEP 700 không có fields | Nexus trước 3.94 hoặc metadata cũ chưa rebuild | Kiểm tra Simple API v1.1 và Repair task nếu phù hợp |
| Cached .whl.metadata Content-Type cũ | Instance chưa qua repair 3.95 | Kiểm tra upgrade/HA repair |
| SSL verify failed | Client không tin CA hoặc hostname mismatch | Kiểm tra CA bundle/SAN; không tắt TLS |
| Install sai package cùng tên public/private | Namespace collision, source priority/member order | Xác minh package path, version, policy và lockfile |
| Wheel không tương thích | Wheel tag/ABI/platform không phù hợp | Kiểm tra wheel tags và build matrix |

Khi điều tra, ghi Nexus version, repository name/type, upstream URL đã che secrets, package/version, client version, HTTP status, timestamp và request log. Không ghi password, user token, .pypirc, .netrc hoặc header Authorization vào ticket.

## 16. CI/CD và release gate

~~~mermaid
flowchart TD
    A["Commit / tag"] --> B["Build wheel + sdist"]
    B --> C["Unit tests + twine check"]
    C --> D["Publish vào PyPI Hosted"]
    D --> E["Verify metadata + files + checksum"]
    E --> F["Install consumer qua PyPI Group"]
    F --> G{"Tất cả gate PASS?"}
    G -->|Có| H["Cho phép release/promote"]
    G -->|Không| I["Dừng, xử lý và lưu evidence"]
~~~

Gate tối thiểu:

- Package name/version khớp metadata và release plan.
- Wheel/sdist đủ loại theo policy.
- Twine validation thành công.
- Upload vào Hosted đúng repository; release version không bị ghi đè.
- Group consumer tải được package bằng account read-only.
- SHA-256 và build ID được lưu trong manifest.
- Dependency resolution không đi vòng ra PyPI public ngoài ý muốn.
- Secrets chỉ cấp cho job tương ứng; không cấp publisher token cho pull request không tin cậy.

Với package công khai, thêm review license, metadata, provenance và nội dung được phép phát hành. Nexus Hosted private không tự động biến package thành public PyPI release.

## 17. Checklist vận hành production

- [ ] Đã xác định PyPI upstream, remote URL root hay /simple.
- [ ] PyPI Proxy online, TLS/auth/outbound networking được kiểm chứng.
- [ ] PyPI Hosted có blob store và deployment policy phù hợp.
- [ ] PyPI Group chứa đúng member, order được phê duyệt.
- [ ] Consumer pip/uv/Poetry chỉ dùng endpoint dự định.
- [ ] Publisher upload vào Hosted, không upload qua Group.
- [ ] Read và publish account tách biệt; secrets không nằm trong Git/log.
- [ ] HTTPS và CA được client tin cậy; không dùng trusted-host để né TLS trong production.
- [ ] PEP 503/658/691/700/714 được kiểm thử theo Nexus/client version.
- [ ] Với upgrade 3.95, đã xem automatic repair .whl.metadata.
- [ ] Wheel tags, sdist, metadata, checksum và consumer install được xác minh.
- [ ] Cache/negative TTL, cleanup, retention, backup và monitoring được thiết lập.
- [ ] Có regression/rollback plan và bằng chứng build ID/version.

## 18. Nguồn tham khảo chính thức

### Sonatype Nexus Repository

1. [PyPI Repositories](https://help.sonatype.com/en/pypi-repositories.html): Hosted/Proxy/Group, PEP 503/658/691/700/714 và client support.
2. [Create a PyPI Repository](https://help.sonatype.com/en/create-a-pypi-repository.html): tạo Proxy, Hosted và Group; remote URL root/Simple và member order.
3. [Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html): pip, uv, Poetry, Twine, .netrc, TLS và PEP testing.
4. [PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): pip install, Twine/Poetry publish và client commands.
5. [NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html): NuGet v2/v3, Hosted/Proxy/Group, Chocolatey và symbol server từ 3.95.

### Python Packaging Authority

6. [PEP 503 — Simple Repository API](https://peps.python.org/pep-0503/): HTML index và project name normalization.
7. [PEP 658 — Core Metadata in Simple API](https://peps.python.org/pep-0658/): metadata tách khỏi distribution file.
8. [PEP 691 — JSON-based Simple API](https://peps.python.org/pep-0691/): content negotiation và JSON representation.
9. [PEP 700 — Additional JSON Simple API Data](https://peps.python.org/pep-0700/): version, size và upload-time.
10. [PEP 714 — Rename dist-info metadata](https://peps.python.org/pep-0714/): field name cập nhật trong Simple API.
11. [Python Packaging User Guide](https://packaging.python.org/): build, publish, wheel và source distribution.

**Ghi nhớ:** PyPI **Hosted** nhận package nội bộ; PyPI **Proxy** cache index bên ngoài; PyPI **Group** tạo endpoint đọc thống nhất. Publish vào Hosted, install qua Group. Xác định Nexus/client version để kiểm tra PEP 658/691 từ **3.93**, PEP 700 từ **3.94**, và repair cached .whl.metadata khi nâng cấp **3.95**. Tách credential read/publish, dùng HTTPS, xác minh distribution và consumer thực tế; không nhầm PyPI Simple API với NuGet v2/v3.
