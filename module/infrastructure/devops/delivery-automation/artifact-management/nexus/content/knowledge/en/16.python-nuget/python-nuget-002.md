# Cấu hình pip để tải thư viện qua Nexus

> **Chương:** Python và NuGet  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích cách Nexus cung cấp Python Package Index (PyPI) qua hosted, proxy và group repository.
2. Cấu hình `pip` dùng Nexus làm package index cho cài đặt dependency.
3. Phân biệt `index-url`, `extra-index-url`, `find-links` và nguồn package trực tiếp; tránh vô tình mở đường tải từ PyPI công cộng.
4. Thiết lập xác thực, CA/TLS và credential an toàn cho developer, CI runner và môi trường triển khai.
5. Khóa version, constraints và hash để tạo build có thể tái lập.
6. Kiểm thử từ virtual environment và cache pip mới; xử lý lỗi xác thực, TLS, package không tìm thấy, wheel incompatibility và upstream.

## 1. Mô hình PyPI repository trong Nexus

`pip` là package installer của Python. Mặc định, pip truy vấn một Python Package Index theo giao diện Simple Repository API để tìm distribution phù hợp, đọc metadata và tải wheel hoặc source distribution.

Với Sonatype Nexus Repository, các repository PyPI thường được tổ chức như sau:

| Repository ví dụ | Format + type | Vai trò | Client sử dụng |
| --- | --- | --- | --- |
| `pypi-internal` | PyPI + hosted | Lưu package nội bộ do nhóm build/publish | Publish; đọc khi được cấp quyền |
| `pypi-proxy` | PyPI + proxy | Cache package từ upstream PyPI | Đọc |
| `pypi-all` | PyPI + group | Kết hợp hosted và proxy cùng format | Đọc dependency |

Tên repository và endpoint trong bài là ví dụ; thay bằng URL thực tế của Nexus. **Publish package nội bộ vào hosted; pip cài dependency qua group** nếu nhóm muốn một endpoint hợp nhất. Không dùng Maven, npm hoặc Docker repository URL cho pip.

~~~mermaid
flowchart LR
    PIP["pip / CI"] --> G["Nexus pypi-all (group)"]
    G --> H["pypi-internal (hosted)"]
    G --> X["pypi-proxy (proxy)"]
    X --> U["PyPI upstream"]
    PUB["Build publisher"] -->|"twine upload"| H
~~~

Group giúp consumer dùng một index URL. Proxy chỉ lấy nội dung từ upstream theo cấu hình; hosted lưu các package do tổ chức phát hành. Quyền đọc group và quyền publish hosted nên được tách riêng.

## 2. PyPI Simple API và endpoint của Nexus

pip tìm package qua Simple API. Với package `requests`, index client có thể truy vấn một đường dẫn tương tự:

~~~text
https://packages.example.com/repository/pypi-all/simple/requests/
~~~

Endpoint index thường kết thúc bằng `/simple/`. Một số Nexus version hiển thị URL repository có dạng:

~~~text
https://nexus.example.com/repository/pypi-all/simple
~~~

Đây là endpoint mẫu. Hãy mở trang cấu hình repository trong Nexus để lấy **PyPI index URL** chính xác; không tự đoán path từ Maven repository. Nexus version/edition và reverse proxy có thể ảnh hưởng URL công bố.

### 2.1. Vai trò từng loại

- **Hosted:** nơi publish package như `acme-data-tools==1.4.0` hoặc `acme_data_tools-1.4.0-py3-none-any.whl`.
- **Proxy:** lấy package từ PyPI upstream và cache metadata/distribution theo cơ chế Nexus.
- **Group:** endpoint đọc hợp nhất hosted và proxy. Nếu package nội bộ cùng tên với package public, cần chính sách namespace và kiểm soát nguồn package rõ ràng.

Không giả định group tự ưu tiên package nội bộ theo cách an toàn cho mọi tình huống. Kiểm tra thứ tự member, hành vi routing của phiên bản Nexus và khả năng **dependency confusion**. Với package nội bộ, dùng namespace/tên package do tổ chức kiểm soát, tránh tên công khai phổ biến.

## 3. Cấu hình pip bằng index-url

Cách đơn giản nhất để hướng pip tới Nexus group là dùng `--index-url`:

~~~bash
python -m pip install --index-url https://nexus.example.com/repository/pypi-all/simple requests
~~~

`--index-url` thay index chính của pip cho lần chạy đó. Khi chỉ định Nexus group, pip sẽ tìm package trong phạm vi index được cấu hình.

Để áp dụng lặp lại cho dự án, có thể dùng `pip.conf` trên Linux/macOS hoặc `pip.ini` trên Windows. Ví dụ cấu hình project-local:

~~~ini
[global]
index-url = https://nexus.example.com/repository/pypi-all/simple
disable-pip-version-check = true
~~~

Đặt file trong đúng vị trí và phạm vi được pip hỗ trợ; cấu hình có thể đến từ command line, environment variables, config file global/user/site hoặc môi trường ảo. Khi debug, xem cấu hình hiệu lực bằng:

~~~bash
python -m pip config debug
python -m pip config list
~~~

Không đưa token thật vào file config được commit. URL index nên dùng HTTPS và hostname có certificate hợp lệ.

### 3.1. `index-url` và `extra-index-url` khác nhau

| Tùy chọn | Ý nghĩa | Hệ quả cần hiểu |
| --- | --- | --- |
| `--index-url` | Đặt index chính | Có thể dùng Nexus group làm nguồn index duy nhất theo thiết kế |
| `--extra-index-url` | Thêm một index cùng index chính | pip xem nhiều nguồn khi chọn package; có rủi ro dependency confusion nếu tên package trùng |
| `--find-links` | Tìm distribution tại một trang/đường dẫn chứa file | Hữu ích cho wheelhouse hoặc thư mục artifact được quản lý |
| `--no-index` | Không truy vấn package index | Kết hợp `--find-links` để cài offline từ nguồn đã chuẩn bị |

**Khuyến nghị cho hệ thống nội bộ:** cấu hình một Nexus group làm `index-url` chính, chỉ thêm nguồn khác khi có yêu cầu được đánh giá rủi ro. Không cấu hình PyPI công cộng thành `extra-index-url` chỉ để “dự phòng” khi package nội bộ cũng có thể tồn tại trên đó. pip không coi index chính là nguồn tin cậy cao hơn một cách đủ để bảo vệ khỏi mọi package name collision; package cùng tên ở nguồn khác có thể thắng theo version.

Ví dụ không nên dùng một cách tùy tiện:

~~~bash
python -m pip install --index-url https://nexus.example.com/repository/pypi-all/simple --extra-index-url https://pypi.org/simple acme-internal-lib
~~~

Nếu có nguồn bổ sung, phải có quy tắc namespace, allowlist, pin version/hash và kiểm thử nguồn package được chọn. Một lựa chọn an toàn hơn là mirror/proxy package công cộng qua Nexus và publish package nội bộ vào hosted có namespace riêng.

## 4. Cấu hình xác thực cho index riêng tư

Repository riêng tư có thể yêu cầu authentication. Cơ chế được hỗ trợ phụ thuộc cách Nexus được cấu hình và phiên bản pip; thường có thể sử dụng HTTP Basic credentials hoặc credential manager phù hợp.

Ví dụ cú pháp URL với biến môi trường chỉ nhằm minh họa:

~~~text
https://USER:TOKEN@nexus.example.com/repository/pypi-all/simple
~~~

Không đặt user/token trực tiếp vào URL trong file source control, command history hoặc log. Ký tự đặc biệt trong username/password cũng cần URL-encode nếu cơ chế xác thực yêu cầu.

### 4.1. Ưu tiên credential an toàn

Các phương án nên cân nhắc:
- Dùng credential binding/secret manager của CI để cấp thông tin chỉ trong job cần thiết.
- Dùng credential helper hoặc keyring được tổ chức hỗ trợ cho developer workstation.
- Dùng tài khoản/service account riêng có quyền read trên group; publisher dùng credential khác có quyền publish hosted.
- Hạn chế thời hạn và phạm vi token nếu Nexus/IdP hỗ trợ; có quy trình rotate và revoke.

Không chia sẻ một tài khoản admin Nexus cho pip. Cài package chỉ cần quyền đọc; publish package cần quyền ghi tại hosted cụ thể.

### 4.2. Ví dụ CI tạo cấu hình tạm

Ví dụ Bash trên runner Linux, trong đó secret được CI inject dưới dạng biến môi trường:

~~~bash
set -eu
umask 077
: "$PIP_INDEX_USER"
: "$PIP_INDEX_TOKEN"

PIP_CONFIG_DIR="$(mktemp -d)"
trap 'rm -rf "$PIP_CONFIG_DIR"' EXIT
cat > "$PIP_CONFIG_DIR/pip.conf" <<EOF
[global]
index-url = https://${PIP_INDEX_USER}:${PIP_INDEX_TOKEN}@nexus.example.com/repository/pypi-all/simple
disable-pip-version-check = true
EOF

python -m pip install --config-file "$PIP_CONFIG_DIR/pip.conf" -r requirements.txt
~~~

Ví dụ minh họa cách tạo file tạm; cần URL-encode credential nếu có ký tự đặc biệt và xác nhận pip không làm lộ URL có secret trong output/log. Một mô hình tốt hơn là dùng keyring/credential provider hoặc cơ chế secret injection đã được nền tảng CI chuẩn hóa. Giới hạn quyền file và xóa file sau job; không cache hoặc upload file cấu hình.

Đối với nhiều pipeline, tách read-only configuration khỏi publish configuration. Pull request từ nguồn không tin cậy không được nhận publisher secret.

## 5. TLS và CA nội bộ

pip cần tin cậy TLS certificate của Nexus. Nếu Nexus dùng CA nội bộ, cài CA vào trust store được Python/pip sử dụng. Với một CA bundle riêng, pip có thể nhận đường dẫn qua `--cert` hoặc biến cấu hình tương ứng:

~~~bash
python -m pip install --cert /etc/ssl/certs/company-ca-bundle.pem --index-url https://nexus.example.com/repository/pypi-all/simple requests
~~~

Đường dẫn trên là ví dụ; dùng CA bundle được quản trị viên cấp và kiểm tra chain/hostname. Không dùng `--trusted-host` hoặc tắt xác minh TLS như cách sửa mặc định. Các tùy chọn làm giảm xác minh bảo mật chỉ có thể được cân nhắc trong môi trường lab có ràng buộc rõ ràng, không dùng cho production.

Kiểm tra certificate từ đúng runner hoặc workstation. Một laptop tin cậy CA không có nghĩa container build hay Kubernetes node cũng đã cài CA tương ứng.

## 6. Chuẩn hóa môi trường Python và phiên bản pip

Một bản build tái lập cần kiểm soát Python version, pip version, nền tảng và dependency. Bắt đầu bằng virtual environment để không trộn package hệ thống:

~~~bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python --version
python -m pip --version
~~~

Trong CI, pin Python version qua image/runner/toolchain đã chuẩn hóa. Cập nhật pip có kiểm soát và dùng phiên bản đã kiểm thử; không mặc định pip mới nhất tương thích với mọi Python đang vận hành.

## 7. Khóa dependency và kiểm tra hash

`requirements.txt` tối thiểu có thể pin version:

~~~text
requests==2.32.3
urllib3==2.2.3
~~~

Pin version giảm việc pip tự chọn một bản khác, nhưng không một mình bảo đảm nội dung tải xuống giống nhau. Nên tạo lock/requirements được kiểm tra, bao gồm dependency bắc cầu, marker theo nền tảng và hash cho distribution khi quy trình yêu cầu.

Ví dụ cú pháp hash-mode:

~~~text
requests==2.32.3 --hash=sha256:<sha256-cua-wheel-hoac-sdist-da-xac-minh>
urllib3==2.2.3 --hash=sha256:<sha256-cua-distribution-da-xac-minh>
~~~

Đây là placeholder. Thay bằng hash thực được tạo và kiểm tra từ distribution đáng tin cậy. Khi dùng `--require-hashes`, **mọi dependency cần cài** phải được pin và có hash phù hợp; file requirements phải đầy đủ dependency bắc cầu.

~~~bash
python -m pip install --require-hashes -r requirements-hashed.txt
~~~

Hash xác minh nội dung download khớp với giá trị lock đã tin cậy; nó không tự chứng minh tác giả hoặc nguồn gốc hợp pháp của package. Lưu nguồn gốc, approval và provenance theo quy trình supply-chain riêng.

### 7.1. Constraints và requirements khác nhau

- `requirements.txt` liệt kê package cần cài.
- `constraints.txt` đặt giới hạn version khi package được yêu cầu ở nơi khác; nó không tự yêu cầu cài toàn bộ package trong file.
- Lockfile công cụ (ví dụ pip-tools/Poetry/uv theo chuẩn nhóm) có thể ghi dependency graph cụ thể và hash; phải thống nhất một công cụ để tránh nhiều nguồn version truth.

Ví dụ constraint:

~~~text
urllib3<3
requests==2.32.3
~~~

Chạy install có cả hai file:

~~~bash
python -m pip install -r requirements.txt -c constraints.txt
~~~

Không dùng constraint như một lockfile đầy đủ nếu dự án cần tái lập toàn graph.

## 8. Xây dựng package nội bộ và publish lên hosted

Package Python nội bộ có thể build wheel và source distribution, sau đó publish tới PyPI hosted trong Nexus. Ví dụ dùng `build` và `twine`:

~~~bash
python -m pip install build twine
python -m build
~~~

Kết quả thường nằm trong `dist/`. Kiểm tra tên/version, metadata, wheel tag và checksum trước publish.

Cấu hình `.pypirc` minh họa:

~~~ini
[distutils]
index-servers =
    nexus

[nexus]
repository = https://nexus.example.com/repository/pypi-internal/
username = __token__
password = PUBLISH_TOKEN_FROM_SECRET
~~~

Thông tin xác thực là placeholder và phải được cung cấp an toàn. Không commit file có token thật; quyền publish giới hạn ở hosted `pypi-internal`.

Publish:

~~~bash
python -m twine upload --repository nexus dist/*
~~~

URL upload của PyPI hosted có thể khác URL `/simple` dùng để pip cài package. Lấy đúng **upload URL** từ cấu hình/tài liệu Nexus phiên bản thực tế; không suy ra rằng endpoint Simple API dùng được cho Twine upload.

## 9. Cài đặt từ wheelhouse và môi trường offline

Để giảm phụ thuộc network trong một job hoặc môi trường triển khai cách ly, tạo wheelhouse từ requirements đã khóa:

~~~bash
python -m pip download --index-url https://nexus.example.com/repository/pypi-all/simple -r requirements.txt -d wheelhouse/
~~~

Sau khi kiểm tra wheelhouse và chuyển nó qua kênh artifact tin cậy, có thể cài offline:

~~~bash
python -m pip install --no-index --find-links=wheelhouse/ -r requirements.txt
~~~

Wheelhouse phải phù hợp với Python version, OS, architecture và ABI của môi trường đích. Source distribution có thể cần compiler/system dependencies khi build; không phải package nào cũng có wheel tương thích. Lưu checksum cho file wheelhouse và kiểm soát ai được phép tạo/cập nhật nó.

## 10. Kiểm thử từ môi trường sạch

Mục tiêu là chứng minh một runner mới cài được dependency qua Nexus, không dựa trên pip cache hoặc package đã cài trên máy developer.

### 10.1. Chuẩn bị và kiểm tra cấu hình

~~~bash
python --version
python -m pip --version
python -m pip config debug
python -m pip index versions requests --index-url https://nexus.example.com/repository/pypi-all/simple
~~~

`pip index versions` có thể phụ thuộc pip version; nếu lệnh không được hỗ trợ, dùng `pip install --dry-run` trên phiên bản pip hỗ trợ hoặc thực hiện một lần cài trong virtual environment tạm.

### 10.2. Tạo venv và cache pip riêng

~~~bash
python -m venv .venv-clean
source .venv-clean/bin/activate
export PIP_CACHE_DIR="$(mktemp -d)"
python -m pip install --no-cache-dir --index-url https://nexus.example.com/repository/pypi-all/simple -r requirements.txt
python -m pip check
python -m pip freeze
~~~

Đối với Windows PowerShell, kích hoạt `.venv-clean\Scripts\Activate.ps1`; tạo thư mục cache tạm riêng hoặc dùng `--no-cache-dir`. Lệnh `pip check` kiểm tra dependency đã cài có metadata yêu cầu tương thích; `pip freeze` ghi lại trạng thái thực tế nhưng không thay lockfile đã được review.

Quan sát log Nexus/proxy và request URL để xác nhận truy cập qua `pypi-all`. Nếu runner không thể kết nối Internet trực tiếp, network policy có thể giúp chứng minh các request index đi qua Nexus. Kiểm tra không làm lộ credentials.

### 10.3. Xác minh package được chọn

Đối chiếu:
- Version đã pin trong requirements/lockfile.
- Distribution tải được (wheel hoặc sdist) và tag tương thích với môi trường.
- Hash/integrity với lockfile khi bật hash-checking.
- URL/index và log thể hiện Nexus repository mong muốn.
- Kết quả `pip check` và test ứng dụng.

Build sạch thành công chỉ chứng minh dependency của lần build đó có thể được resolve trong điều kiện thử nghiệm. Nó không tự chứng minh mọi package trong tổ chức đã được mirror, hoặc mọi platform/Python version đều có wheel tương thích.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu/sai credentials, token hết hạn hoặc auth URL sai | Kiểm tra quyền đọc, `.netrc`/keyring/config và endpoint |
| `403 Forbidden` | User xác thực được nhưng thiếu privilege | Kiểm tra role/privilege read trên group hoặc proxy |
| `404 Not Found` | Sai `/simple/` URL, package/version không có hoặc group thiếu member | Xác minh endpoint, tên package, hosted/proxy/group |
| `No matching distribution found` | Không có version phù hợp, Python/platform marker không khớp, index sai hoặc package bị lọc | Xem pip `-v`, Python version, wheel tags và index |
| `CERTIFICATE_VERIFY_FAILED` | CA chưa được tin cậy hoặc hostname/chain sai | Kiểm tra CA bundle và certificate từ runner |
| `Read timed out` | Nexus/upstream chậm, proxy/network timeout | Xem log, latency, upstream health và retry có giới hạn |
| Package nội bộ tải từ nguồn public | `extra-index-url`, scope/source config hoặc package name collision | Rà cấu hình index, namespace và nguồn distribution |
| Developer cài được, CI không cài được | Khác pip/Python, config, secret, CA hoặc cache | So sánh `pip config debug`, version và runner |
| Package vừa publish nhưng chưa thấy | Proxy metadata/negative cache, group/member hoặc package index chưa cập nhật | Xác nhận hosted, group, cache và thời điểm publish |
| `HashMismatch` | Nội dung không khớp hash khóa, nguồn bị thay đổi hoặc artifact lỗi | Dừng build, xác minh nguồn và hash; không bỏ qua kiểm tra |
| Wheel không tương thích | Python ABI, OS hoặc architecture không hỗ trợ | Kiểm tra wheel tag, chọn wheel khác hoặc build có kiểm soát |
| Cài source distribution thất bại | Thiếu compiler/build dependency hoặc build backend | Kiểm tra log build, system packages và pyproject metadata |

### 11.1. Thứ tự điều tra

1. Ghi Python/pip version, lệnh, package/version, endpoint và thời điểm.
2. Xem `pip config debug` và environment variables; xác nhận index thực tế là Nexus.
3. Kiểm tra DNS, HTTPS/TLS và credential; phân biệt 401 với 403.
4. Xác minh package tồn tại trong hosted hoặc proxy; group có member đúng và đang online.
5. Kiểm tra tên package, normalization của tên PyPI, version, Python marker và wheel tags.
6. Kiểm tra lockfile/hash và log download; không bỏ hash check để làm build qua tạm thời.
7. Thử trong venv và pip cache mới; đối chiếu access log Nexus.

Không xử lý lỗi TLS bằng cách đặt `trusted-host` rộng cho production, không cấp quyền admin để sửa 403 và không thêm PyPI public vào extra index khi chưa đánh giá dependency confusion.

## 12. Tích hợp pip với CI/CD

Pipeline chuẩn có thể gồm:

~~~mermaid
flowchart TD
    A["Git commit"] --> B["CI runner + Python cố định"]
    B --> C["Tạo venv và pip config read-only"]
    C --> D["Cài dependencies qua Nexus group"]
    D --> E["Test, lint, build wheel"]
    E --> F["Kiểm tra version và metadata"]
    F --> G["Publisher credential riêng"]
    G --> H["Twine upload tới PyPI hosted"]
    H --> I["Kiểm tra package qua group"]
    I --> J["Lưu hash, build ID và provenance"]
~~~

Build job chỉ cần read token; publish stage dùng credential riêng và chỉ chạy sau quality gates. Không cấp publisher token cho job chạy code từ pull request không tin cậy.

### Pipeline kiểm tra gợi ý

| Bước | Điều kiện pass | Nếu fail |
| --- | --- | --- |
| Python toolchain | Python/pip version đúng chuẩn | Dừng trước khi cài |
| pip config | Index URL trỏ Nexus group | Dừng, kiểm tra config source |
| Dependency install | Requirements/lockfile resolve thành công | Ghi package/version và lỗi |
| Integrity | Hash/constraints hợp lệ khi policy yêu cầu | Dừng; điều tra artifact |
| Tests/build | Test và build wheel thành công | Không publish |
| Publish | Hosted endpoint, version mới, publisher token đúng | Dừng và kiểm tra collision/quyền |
| Post-publish | Có thể đọc package qua group, hash khớp | Không promote/release |

## 13. Bài thực hành: chuyển dự án Python sang Nexus

**Bối cảnh:** Dự án `analytics-worker` đang tải dependency trực tiếp từ PyPI. Tổ chức có Nexus PyPI hosted `pypi-internal`, proxy `pypi-proxy` và group `pypi-all`. CI cần cài dependency qua Nexus và publish wheel nội bộ.

### Nhiệm vụ A — cấu hình consumer
1. Lấy URL Simple API của `pypi-all` từ Nexus UI.
2. Tạo virtual environment mới và cấu hình pip dùng `index-url` Nexus.
3. Xác nhận không có `extra-index-url` công cộng ngoài policy.
4. Dùng read-only credential từ secret manager nếu group yêu cầu authentication.
5. Cài requirements và ghi lại package/version/source.

### Nhiệm vụ B — publish package lab
1. Build wheel và sdist từ commit đã chọn.
2. Xác minh metadata package name/version và hash.
3. Cấu hình Twine với upload endpoint của `pypi-internal` (không dùng Simple API URL nếu Nexus cung cấp upload URL riêng).
4. Publish version lab mới bằng service account publisher.
5. Cài lại package qua `pypi-all` từ venv/cache sạch và đối chiếu hash.

### Nhiệm vụ C — thử lỗi có kiểm soát
- Dùng URL sai thiếu `/simple/` để nhận diện lỗi endpoint.
- Dùng read-only account thử publish vào hosted để phân biệt authentication và authorization.
- Tạm bỏ CA nội bộ khỏi runner lab để quan sát TLS failure, sau đó khôi phục trust đúng cách.
- Chọn version package lab chưa tồn tại, yêu cầu resolve trước publish rồi publish; đo ảnh hưởng cache/negative cache nếu có.
- Thử một wheel không tương thích Python/architecture để đọc thông báo pip.

Không thực hiện các ca thử bằng package production, token thật của người dùng hoặc cách tắt xác minh TLS.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository | Hosted/proxy/group và tên |
| Index URL | Simple API endpoint |
| Upload URL | Endpoint Twine của hosted |
| Python/pip | Phiên bản toolchain |
| Auth | Read/publish identity và privilege (không ghi token) |
| TLS | Hostname, CA bundle và kết quả verify |
| Lock | Requirements/constraints/hash hoặc lock tool |
| Tests | Install sạch, pip check, build wheel, publish/readback |
| Evidence | Package/version, checksum, CI run, log đã che bí mật |

### Câu hỏi tự đánh giá
1. Vì sao pip cần URL `/simple/` của PyPI repository?
2. Hosted, proxy và group phục vụ các bước nào?
3. `index-url` khác `extra-index-url` ra sao và vì sao extra index có rủi ro dependency confusion?
4. Vì sao không nên publish package nội bộ vào group?
5. Read token và publisher token cần privilege khác nhau thế nào?
6. Tại sao URL cài package và URL upload Twine có thể khác nhau?
7. Vì sao cài package trên máy developer thành công chưa chứng minh CI sạch cũng cài được?
8. `--require-hashes` kiểm soát điều gì và không chứng minh điều gì?
9. Vì sao `--trusted-host` không nên là giải pháp mặc định cho lỗi CA?
10. Nếu pip báo `No matching distribution found`, cần kiểm tra những yếu tố nào ngoài việc package không tồn tại?
11. Làm thế nào để chứng minh package vừa publish đã đọc lại được qua group?
12. Những dữ liệu nào nên lưu cùng artifact để truy vết và rollback?

## 14. Ghi nhớ

- Cấu hình `pip` dùng **Nexus PyPI group** làm index chính để consumer tải package; publish package nội bộ vào **PyPI hosted** bằng Twine theo upload URL được Nexus cung cấp.
- `index-url` đặt index chính; `extra-index-url` thêm nguồn và có thể tạo rủi ro dependency confusion khi trùng tên package; chỉ dùng khi đã có policy rõ.
- Authentication, repository privilege và TLS là ba lớp khác nhau. Tách read/publish credential, lưu secret an toàn và giữ certificate verification bật.
- Pin version, quản lý dependency bắc cầu và hash để tăng tính tái lập; hash xác minh nội dung so với lock đã tin cậy, không thay thế provenance hay đánh giá nguồn gốc.
- Kiểm tra từ virtual environment, pip cache và runner mới; quan sát đúng index URL, group member, package metadata, wheel compatibility và log Nexus.
- Giữ lockfile, hash, build ID và bằng chứng publish/readback để CI/CD có thể tái tạo, kiểm toán và khôi phục artifact.
