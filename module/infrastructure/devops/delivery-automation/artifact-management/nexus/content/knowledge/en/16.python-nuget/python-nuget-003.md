# Xuất bản gói Python bằng twine và xác thực phù hợp

## Mục tiêu bài học

Trong chuỗi build và phát hành, một package Python cần đi từ source code thành distribution có thể cài đặt, được kiểm tra, upload tới nơi lưu trữ có kiểm soát và xác minh lại bằng một tài khoản tiêu thụ độc lập. **Twine** là công cụ chuẩn trong hệ sinh thái Python Packaging để upload source distribution và wheel lên package index. Với Sonatype Nexus Repository, đích upload là **PyPI hosted repository**.

Bài thuộc chương **Python và NuGet** của module vận hành Nexus Repository. Trọng tâm là xuất bản Python package bằng Twine, xác thực an toàn và xác minh sau upload.

Sau bài học, bạn có thể:

- Phân biệt source distribution (sdist) với wheel (.whl) và hiểu vì sao thường phát hành cả hai.
- Tạo package bằng pyproject.toml, build vào dist/, kiểm tra metadata/nội dung trước khi upload.
- Phân biệt URL **Twine upload** trên PyPI hosted với URL **pip Simple API** dùng để cài từ Nexus.
- Cấu hình .pypirc, biến môi trường TWINE_*, Nexus user token và CA/TLS phù hợp.
- Upload có chủ đích vào hosted repository bằng quyền publish giới hạn.
- Xác minh artifact đã tồn tại, tải được qua endpoint đọc, metadata/filename/version hợp lệ và package cài được.
- Xử lý 401/403/404/409, version bị trùng, lỗi metadata, TLS và sai endpoint.
- Đưa build, kiểm tra, publish và read-back vào pipeline CI/CD có lưu bằng chứng.

> **Phạm vi:** Python Packaging hiện đại, build, Twine 7.x và Nexus Repository 3.x. URL, tên repository, package và version trong bài là ví dụ giả định. UI, khả năng user token và hỗ trợ PEP phụ thuộc phiên bản Nexus/edition; kiểm tra instance và tài liệu đúng version trước production. SPECIAL_NOTE được truyền rỗng.

## 1. Vai trò của build frontend, distribution và Twine

Một dự án Python thường có source code và metadata build trong pyproject.toml. Build frontend tạo ra một hoặc nhiều **distribution artifact**:

- **Source distribution (sdist)**: thường là file .tar.gz, chứa source và dữ liệu cần để build package.
- **Wheel**: file .whl, định dạng cài đặt để pip cài trực tiếp; wheel có thể phụ thuộc Python version, ABI và platform nếu có binary extension.

Twine nhận artifact đã build và upload lên package index. Twine không thay thế build backend, không tự quyết định version, không kiểm thử logic ứng dụng và cũng không đảm bảo package an toàn. Quy trình nên tách:

1. **Build**: tạo sdist/wheel từ source commit đã pin.
2. **Inspect**: kiểm tra file, metadata, version, dependency và nội dung đóng gói.
3. **Upload**: dùng Twine gửi distribution tới PyPI hosted.
4. **Read-back**: đọc metadata/file từ Nexus qua endpoint phù hợp.
5. **Consume**: cài bằng pip từ Nexus group với identity chỉ đọc.
6. **Record**: lưu version, commit, SHA-256, build ID, role phát hành và kết quả.

~~~mermaid
flowchart LR
    Source["Git source + pyproject.toml"] --> Build["python -m build"]
    Build --> Dist["dist/*.whl + *.tar.gz"]
    Dist --> Check["twine check + review"]
    Check --> Upload["twine upload"]
    Upload --> Hosted["Nexus PyPI hosted"]
    Hosted --> Read["Nexus PyPI group / Simple API"]
    Read --> Consumer["pip install bằng read-only identity"]
    Consumer --> Verify["Import, test, hash, record"]
~~~

**Phân biệt nhiệm vụ:** build backend tạo package; Twine upload distribution; Nexus xác thực, lưu và phân phối; pip tiêu thụ package. Nếu trộn các nhiệm vụ, pipeline khó xác định lỗi nằm ở build, publication hay repository.

## 2. PyPI repository trong Nexus: hosted, proxy và group

Nexus hỗ trợ proxy package công cộng từ PyPI, lưu package nội bộ trong PyPI hosted và kết hợp qua PyPI group. Group cung cấp một URL đọc chung cho pip hoặc công cụ tương thích. (Sonatype: https://help.sonatype.com/en/pypi-repositories.html)

| Loại repository | Mục đích | Hành vi |
|---|---|---|
| **PyPI hosted** | Lưu package do tổ chức publish | Nhận upload từ Twine; là đích release |
| **PyPI proxy** | Cache package từ upstream PyPI | Phục vụ package public đã cache hoặc lấy từ upstream |
| **PyPI group** | Tổng hợp hosted/proxy/group cùng format | Cung cấp một endpoint đọc cho consumer |

~~~mermaid
flowchart TD
    Publisher["Protected CI: Twine"] -->|"Upload URL"| Hosted["pypi-internal (hosted)"]
    Hosted --> Group["pypi-all (group)"]
    Proxy["pypi-org-proxy (proxy)"] -->|"Cache từ"| PyPI["pypi.org"]
    Proxy --> Group
    Pip["Developer / CI consumer"] -->|"Simple API /simple/"| Group
~~~

### 2.1. Tạo PyPI hosted repository

Trên Nexus One UI, đường dẫn thường là:

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn format **PyPI**, type **Hosted**.
4. Đặt tên, ví dụ pypi-internal.
5. Chọn Blob Store đã được quản trị phê duyệt.
6. Thiết lập các trường theo policy/phiên bản và tạo repository.

Trong Classic UI, recipe thường hiển thị là pypi (hosted). Các trường có thể khác giữa bản Nexus. Tài khoản thực hiện bước này cần quyền quản trị repository; developer publisher không nên có nx-all chỉ để upload. (Sonatype: https://help.sonatype.com/en/create-a-pypi-repository.html)

### 2.2. Tạo proxy và group

Proxy PyPI trỏ tới upstream PyPI theo cấu hình chính thức của Nexus. Group có thể chứa pypi-internal và pypi-org-proxy, theo thứ tự member do quản trị chọn.

- Dùng **hosted URL** cho Twine upload.
- Dùng **group URL + /simple** cho pip install/search.
- Không upload package vào group read endpoint.
- Không đưa private hosted vào public group mà ai cũng được đọc.
- Kiểm tra member order, namespace ownership và quyền đọc thực tế để hạn chế package confusion.

### 2.3. Hai URL khác nhau, hai nhiệm vụ khác nhau

Giả sử Nexus có hostname nexus.example.org:

| Công việc | Endpoint minh họa | Công cụ |
|---|---|---|
| Upload package vào hosted | https://nexus.example.org/repository/pypi-internal/ | Twine |
| Cài package từ group | https://nexus.example.org/repository/pypi-all/simple | pip |
| Xem package qua Simple API | https://nexus.example.org/repository/pypi-all/simple/acme-billing/ | Browser/curl/pip |

Đừng thêm /simple vào URL upload Twine chỉ vì pip dùng hậu tố này. Cũng đừng đưa URL hosted upload làm pip index nếu người dùng cần phân giải package public qua proxy. Đối chiếu endpoint với Nexus repository type và tài liệu instance.

## 3. Cấu trúc một Python package có thể phát hành

Một project theo chuẩn hiện đại có thể có:

~~~text
acme-billing/
├── pyproject.toml
├── README.md
├── LICENSE
├── src/
│   └── acme_billing/
│       ├── __init__.py
│       └── invoice.py
└── tests/
    └── test_invoice.py
~~~

Dùng src layout giúp tránh vô tình import package trực tiếp từ thư mục project khi chưa cài distribution. README và LICENSE cần có nội dung phù hợp với metadata/policy.

### 3.1. Ví dụ pyproject.toml

Ví dụ dùng setuptools làm build backend:

~~~toml
[build-system]
requires = ["setuptools>=69", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "acme-billing"
version = "1.2.0"
description = "Shared billing helpers for Acme services"
readme = "README.md"
requires-python = ">=3.10"
license = { file = "LICENSE" }
authors = [
  { name = "Acme Platform Team" }
]
dependencies = [
  "requests>=2.31,<3"
]

[project.optional-dependencies]
test = [
  "pytest>=8"
]

[tool.setuptools.packages.find]
where = ["src"]
~~~

Các điểm cần review:

- name là tên distribution hiển thị trên package index; tên import trong Python có thể khác (acme_billing).
- version phải hợp lệ theo PEP 440.
- requires-python mô tả Python version tối thiểu/tương thích.
- dependencies là dependency runtime, cần được resolve khi consumer cài.
- optional-dependencies tạo extras; không nên đưa công cụ test vào runtime mặc định nếu người dùng không cần.
- build-system khai báo backend và build requirements; phiên bản backend nên được quản lý để build tái lập.
- Trường license/classifier và metadata cần khớp policy của PyPI/Nexus và công ty.

Tên distribution trên package index được normalize theo quy tắc PEP 503: chữ hoa/thường và dấu ., _, - có thể quy về cùng một dạng so sánh. Vì vậy hai tên chỉ khác dấu phân cách có thể xung đột. Chọn namespace thuộc quyền sở hữu tổ chức và kiểm tra tên trước release.

### 3.2. Mã package và test

src/acme_billing/invoice.py:

~~~python
def format_invoice(invoice_id: str, amount: int) -> str:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    return f"{invoice_id}:{amount}"
~~~

src/acme_billing/__init__.py:

~~~python
from .invoice import format_invoice

__all__ = ["format_invoice"]
~~~

tests/test_invoice.py:

~~~python
from acme_billing import format_invoice


def test_format_invoice():
    assert format_invoice("INV-1042", 2500) == "INV-1042:2500"
~~~

Test phải chạy trong môi trường dự án theo quy trình CI trước khi tạo artifact. Không coi twine check là unit test: lệnh này tập trung metadata/README của distribution, không chạy logic package.

## 4. Build source distribution và wheel

### 4.1. Chuẩn bị môi trường build

Dùng Python version được pin theo dự án. Tạo virtual environment:

~~~bash
python -m venv .venv
# Linux/macOS
. .venv/bin/activate

python -m pip install --upgrade pip build twine
~~~

Windows PowerShell:

~~~powershell
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip build twine
~~~

Trong CI nghiêm ngặt, không cài --upgrade không giới hạn mỗi lần chạy. Pin build, Twine và backend version trong constraints hoặc build image đã kiểm chứng. Ví dụ trên mô tả thao tác ban đầu, không phải chính sách pin hoàn chỉnh.

### 4.2. Chạy test và tạo distribution

~~~bash
python -m pytest
python -m build
~~~

Theo mặc định, python -m build thường tạo cả source distribution và wheel vào dist/:

~~~text
dist/
├── acme_billing-1.2.0.tar.gz
└── acme_billing-1.2.0-py3-none-any.whl
~~~

Tên file minh họa. Wheel tag py3-none-any phù hợp với wheel pure Python theo tag đó; package có native extension có thể tạo wheel theo Python ABI/OS/architecture khác. Không đổi tên file thủ công để giả vờ thay compatibility.

### 4.3. Kiểm tra file build

~~~bash
python -m twine check dist/*
python -m zipfile -l dist/acme_billing-1.2.0-py3-none-any.whl
tar -tzf dist/acme_billing-1.2.0.tar.gz
~~~

twine check kiểm tra metadata và long description/rendering theo khả năng Twine. Kiểm tra danh sách file để phát hiện:

- Thiếu package/module cần thiết.
- Lộ .env, private key, file chứa secret hoặc dữ liệu test.
- File build/cache không cần thiết trong distribution.
- README hoặc license bị thiếu.
- Wheel/sdist không khớp version hoặc tên dự kiến.

Không giải nén artifact chưa tin cậy vào thư mục làm việc có file quan trọng.

### 4.4. Kiểm tra metadata thực tế

Có thể đọc metadata từ wheel:

~~~bash
python -m zipfile -e dist/acme_billing-1.2.0-py3-none-any.whl ./wheel-inspect
~~~

Sau đó xem file *.dist-info/METADATA trong thư mục inspect. Đối chiếu Name, Version, Requires-Python, Requires-Dist, extras và license. Với sdist, kiểm tra danh sách file trước khi giải nén.

**Không sửa thủ công METADATA trong wheel sau khi build.** Nếu metadata sai, sửa pyproject.toml/backend config, build lại từ source và chạy lại test/check.

## 5. Cấu hình Twine để upload lên Nexus hosted

### 5.1. Tạo cấu hình .pypirc

Twine đọc cấu hình repository từ .pypirc trong home directory hoặc file chỉ định bởi --config-file. File nên dùng UTF-8. Chuẩn .pypirc khai báo alias trong [distutils] index-servers, rồi khai báo URL và xác thực trong section tương ứng. (PyPA: https://packaging.python.org/en/latest/specifications/pypirc/)

Ví dụ cấu hình:

~~~ini
[distutils]
index-servers =
    nexus-hosted

[nexus-hosted]
repository = https://nexus.example.org/repository/pypi-internal/
username = <NEXUS_UPLOAD_USERNAME>
password = <NEXUS_UPLOAD_TOKEN_OR_PASSWORD>
~~~

Đây là **placeholder**, không phải credential thật. Cơ chế Nexus user token có thể dùng token name code và token passcode; cấu hình phải theo phương thức xác thực của Nexus instance. Không tự áp dụng quy ước PyPI.org API token cho Nexus nếu instance không hỗ trợ.

File .pypirc chứa credential phải được bảo vệ bằng quyền filesystem và không commit vào Git. Trên Unix/macOS:

~~~bash
chmod 600 ~/.pypirc
~~~

Twine hỗ trợ .pypirc; Sonatype mô tả cách cấu hình Twine cho PyPI hosted trong tài liệu chính thức. (https://help.sonatype.com/en/configure-pypi-with-nexus.html)

### 5.2. Không dùng .netrc cho Twine

Một số HTTP client như pip có thể đọc credential từ .netrc; **Twine không hỗ trợ .netrc** theo tài liệu Sonatype. Với Twine, dùng .pypirc, command options hoặc environment variables TWINE_*. Đừng giả định pip cài được private package đồng nghĩa Twine upload được bằng cùng .netrc.

### 5.3. Dùng biến môi trường trong CI

Twine hỗ trợ:

- TWINE_REPOSITORY hoặc TWINE_REPOSITORY_URL
- TWINE_USERNAME
- TWINE_PASSWORD
- TWINE_CERT khi cần CA certificate tùy chỉnh

Ví dụ shell:

~~~bash
export TWINE_REPOSITORY_URL="https://nexus.example.org/repository/pypi-internal/"
export TWINE_USERNAME="$NEXUS_TWINE_USERNAME"
export TWINE_PASSWORD="$NEXUS_TWINE_PASSWORD"

python -m twine upload --non-interactive dist/*
~~~

Trong CI, NEXUS_TWINE_USERNAME và NEXUS_TWINE_PASSWORD phải đến từ secret store; không echo, không ghi vào artifact, không truyền qua command line nếu nền tảng/log có thể lưu argument. Chỉ job publish được cấp các biến TWINE_*.

Nếu dùng --repository nexus-hosted, alias phải có trong .pypirc. Nếu dùng TWINE_REPOSITORY_URL, có thể bỏ alias, nhưng URL phải là **hosted upload endpoint**. Option dòng lệnh có thể ưu tiên hơn env/config; xác nhận target trước release. (Twine docs: https://twine.readthedocs.io/en/stable/)

### 5.4. Tách quyền read và publish

| Identity | Quyền cần thiết | Không nên có |
|---|---|---|
| Developer/PR test | Read package cần để test | Publish release, repository administration |
| Protected release CI | Upload vào PyPI hosted được chỉ định | nx-all, xóa package ngoài nhiệm vụ |
| Consumer CI | Read từ PyPI group/hosted được phê duyệt | Upload hoặc delete |
| Nexus administrator | Quản trị repository/role/blob store | Dùng admin token cho build thông thường |

Publisher chỉ nên ghi vào hosted cần thiết. Nếu có nhiều team, tách account theo team/repository.

## 6. Upload package bằng Twine

### 6.1. Kiểm tra target trước khi gửi

Trước khi chạy, xác nhận:

- TWINE_REPOSITORY_URL trỏ đúng pypi-internal hosted, không phải group/proxy.
- Artifact trong dist/ thuộc đúng project/version dự kiến.
- Build từ source commit/tag được duyệt.
- twine check dist/* đã pass.
- Credential là publisher identity có quyền upload đúng hosted.
- TLS endpoint là HTTPS và certificate được tin cậy.

Một lỗi nguy hiểm là upload nhầm vào PyPI public hoặc hosted khác. Ghi nhận URL target đã che bí mật trong release log.

### 6.2. Upload qua alias trong .pypirc

~~~bash
python -m twine upload --repository nexus-hosted dist/*
~~~

Twine lấy endpoint và credential từ section nexus-hosted của .pypirc.

### 6.3. Upload qua URL trực tiếp

~~~bash
python -m twine upload \
  --repository-url https://nexus.example.org/repository/pypi-internal/ \
  dist/*
~~~

Lệnh chỉ rõ upload endpoint. Authentication vẫn phải đến từ cấu hình/secret được bảo vệ hoặc options Twine theo policy. Không thêm /simple vào URL Twine.

### 6.4. Tránh upload trùng version

Python package index thường coi distribution name/version/file là định danh phát hành. Nexus có thể có hành vi overwrite/redeployment phụ thuộc repository settings và format. Dù instance có cho upload lại, không nên xem overwrite release đã tiêu thụ là quy trình sửa lỗi mặc định.

Nếu version 1.2.0 đã publish nhưng wheel chứa code sai:

1. Chặn promotion/release thông báo nếu chưa phát hành rộng.
2. Xác minh nội dung Nexus và log publish.
3. Sửa source, tăng version theo policy (ví dụ 1.2.1), build/test lại.
4. Publish version mới.
5. Cập nhật consumer lock/constraints.
6. Giữ provenance để biết build nào tạo version lỗi.

Không xóa blob thủ công hoặc thay archive trong storage directory. Dùng chức năng Nexus UI/API được hỗ trợ nếu có quy trình quarantine/delete được duyệt; thông thường phát hành version mới an toàn và truy vết tốt hơn.

## 7. Xác minh package đã được Nexus nhận

### 7.1. Kiểm tra trong hosted

Sau upload, dùng Nexus Browse/Search hoặc API phù hợp để tìm:

- PyPI package name và version.
- Distribution filename .whl và .tar.gz.
- Kích thước, trạng thái ingest và timestamp nếu UI/API hiển thị.
- Repository đúng là pypi-internal.

Browse xác nhận asset tồn tại, nhưng chưa chứng minh consumer có quyền đọc. Tiếp tục kiểm thử qua endpoint đọc bằng identity riêng.

### 7.2. Hiểu endpoint Simple API

pip dùng Python Simple Repository API theo PEP 503. Với Nexus:

~~~text
Upload endpoint:
https://nexus.example.org/repository/pypi-internal/

Install index:
https://nexus.example.org/repository/pypi-all/simple

Project page:
https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

Tên project trong URL Simple API được normalize: lowercase và thay chuỗi ký tự ., _ và - bằng dấu - theo quy tắc canonicalization. Vì vậy Acme_Billing, acme.billing và acme-billing có thể cùng ánh xạ tới acme-billing. Đối chiếu PEP 503 và response Nexus; không đoán path từ tên import Python.

Thử endpoint project:

~~~bash
curl -fsS \
  https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

Nếu repository private, cung cấp read-only credentials theo cách HTTP client được phê duyệt; không nhúng password vào URL hoặc shell history.

### 7.3. Kiểm tra metadata qua Simple API

Nexus hỗ trợ Simple API HTML theo PEP 503. Tùy phiên bản, Nexus hỗ trợ thêm:

- **PEP 658**: metadata distribution riêng được mô tả trong Simple API.
- **PEP 691**: JSON representation của Simple API qua content negotiation.
- **PEP 700**: bổ sung version, file size và upload time trong JSON Simple API ở bản Nexus được hỗ trợ.
- **PEP 714**: cập nhật tên trường core metadata trong Simple API.

Theo tài liệu Sonatype hiện hành, PEP 658/691 có từ Nexus Repository 3.93, PEP 700 có từ 3.94; PEP 714 được nêu trong tài liệu PyPI mới. Xác nhận phiên bản/edition trước khi kỳ vọng các trường mới. (https://help.sonatype.com/en/pypi-repositories.html)

Có thể thử JSON content negotiation trên instance hỗ trợ:

~~~bash
curl -fsS \
  -H "Accept: application/vnd.pypi.simple.v1+json" \
  https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

Nếu server cũ không hỗ trợ JSON Simple API, response có thể là HTML hoặc trạng thái không hỗ trợ; đó không tự động có nghĩa artifact không tồn tại. Dùng HTML PEP 503 và pip client phù hợp để kiểm chứng cơ bản.

### 7.4. Xác minh checksum

Sau build, lưu SHA-256 từng distribution:

~~~bash
python -c "import hashlib,pathlib; [print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in pathlib.Path('dist').glob('*')]"
~~~

Sau khi tải artifact từ Nexus về thư mục kiểm tra:

~~~bash
sha256sum dist/*.whl dist/*.tar.gz
sha256sum downloaded/*
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\dist\*.whl -Algorithm SHA256
Get-FileHash .\downloaded\* -Algorithm SHA256
~~~

Hash có giá trị khi so sánh đúng nguồn. Lưu checksum trước upload cùng commit/build ID, sau đó tính lại từ file tải về bằng read-only identity. Nếu khác, dừng promotion và điều tra endpoint, artifact, proxy, storage hoặc việc build lại.

## 8. Cài thử từ Nexus bằng pip và môi trường consumer độc lập

### 8.1. Tách upload credential khỏi read credential

Publisher dùng credential ghi vào hosted. Consumer dùng account khác, chỉ đọc endpoint group. Đây là cách kiểm chứng quyền thực tế.

Tạo môi trường tiêu thụ mới:

~~~bash
python -m venv .venv-consumer
# Linux/macOS
. .venv-consumer/bin/activate
python -m pip install --upgrade pip
~~~

Windows PowerShell:

~~~powershell
.\.venv-consumer\Scripts\Activate.ps1
python -m pip install --upgrade pip
~~~

### 8.2. Cấu hình pip dùng Nexus group

~~~bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple \
  acme-billing==1.2.0
~~~

Nếu Nexus yêu cầu xác thực, dùng cấu hình pip/secret store hoặc .netrc được bảo vệ theo policy. Không nhúng username/password vào URL vì có thể lộ qua process list, command history và log.

Không cấu hình --extra-index-url https://pypi.org/simple tùy tiện làm fallback. Khi pip tìm package trong nhiều index, tên package có thể tồn tại ở nhiều nguồn, tạo nguy cơ dependency confusion. Ưu tiên Nexus group làm nguồn duy nhất được quản lý và để Nexus proxy xử lý package public.

### 8.3. Xác minh import và chức năng

~~~bash
python -c "from acme_billing import format_invoice; print(format_invoice('INV-1042', 2500))"
~~~

Kết quả kỳ vọng:

~~~text
INV-1042:2500
~~~

Sau đó chạy test của consumer hoặc ứng dụng. Nếu pip install pass nhưng import fail, có thể distribution không chứa module đúng, package name khác import name, wheel/sdist build sai hoặc Python version không tương thích.

### 8.4. Phân biệt hosted read và group read

Kiểm tra cùng project path qua:

- pypi-internal hosted: xác minh package do tổ chức publish.
- pypi-all group: xác minh consumer đọc được.
- pypi-org-proxy proxy: xác minh public package qua upstream.

Nếu hosted trả 200 nhưng group trả 404/403, xem group membership, quyền đọc, selector và endpoint; không kết luận Twine upload thất bại.

## 9. CI/CD: build, kiểm tra, publish, read-back

### 9.1. Pipeline phát hành đề xuất

~~~mermaid
flowchart TD
    Commit["Protected tag / approved commit"] --> Env["Pin Python + build tools"]
    Env --> Test["Unit tests + static checks"]
    Test --> Build["python -m build"]
    Build --> Check["twine check + inspect files"]
    Check --> Hash["SHA-256 + record metadata"]
    Hash --> Gate{"Release gate approved?"}
    Gate -->|No| Stop["Stop; do not publish"]
    Gate -->|Yes| Upload["Twine upload to hosted"]
    Upload --> Browse["Verify hosted metadata/files"]
    Browse --> ReadBack["Consumer read via group"]
    ReadBack --> Install["pip install exact version"]
    Install --> Smoke["Import / smoke test"]
    Smoke --> Report["Store release evidence"]
~~~

### 9.2. Phân quyền job

- PR job: build/test; có thể read dependencies nhưng không có upload secret.
- Main branch job: test và artifact checks; không tự publish nếu chưa qua gate.
- Protected tag/release job: nhận Twine upload credential, upload đúng hosted.
- Consumer smoke job: dùng read-only credential, cài exact version qua group và chạy import/test.
- Admin job: quản trị repository/role theo change management, tách biệt pipeline package.

Không cấp credential publish cho fork PR hoặc code chưa tin cậy; build backend có thể thực thi code trong quá trình build. CI cần cách ly runner và chỉ cấp secret ở bước upload sau khi build/test đạt.

### 9.3. Ví dụ shell script có kiểm soát

~~~bash
set -euo pipefail

python --version
python -m pip --version

python -m pytest
rm -rf dist
python -m build
python -m twine check dist/*

# Ghi checksum trước publish
python -c "import hashlib,pathlib; [print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in pathlib.Path('dist').glob('*')]"

# Các biến TWINE_* do secret store cấp cho protected release job.
test -n "$TWINE_REPOSITORY_URL"
test -n "$TWINE_USERNAME"
test -n "$TWINE_PASSWORD"

python -m twine upload --non-interactive dist/*
~~~

Script minh họa Bash. Windows runner cần cú pháp PowerShell tương ứng. rm -rf dist chỉ dùng trong workspace build tạm được tạo cho release; không chạy tại thư mục chia sẻ/chưa xác minh.

Tách bước read-back thành job/identity riêng sau upload. Không dùng credential publisher để giả lập consumer.

### 9.4. Lưu release evidence

Mỗi bản publish nên lưu:

- Package name/version theo PEP 440 và distribution filenames.
- Source Git commit/tag và build ID.
- Python version, build backend, phiên bản build/Twine.
- Unit test, twine check và security/license scan nếu có.
- SHA-256 của sdist/wheel trước upload.
- Nexus hosted target, thời gian upload, identity/role ID (không lưu token).
- Read-back URL, checksum tải về và kết quả pip install/import smoke test.
- Người phê duyệt, change/release ticket và liên kết log đã che bí mật.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Twine 401 | Username/password/token sai, expired hoặc auth realm không phù hợp | Kiểm tra secret scope, user token và account Nexus |
| Twine 403 | Principal không có quyền upload vào hosted | Kiểm tra repository target và write privilege |
| Twine 404 | URL sai, repository name sai, thêm /simple nhầm vào upload URL | Đối chiếu PyPI hosted endpoint |
| Twine 409/400 | Distribution/version/file đã tồn tại hoặc server từ chối metadata | Kiểm tra version, artifact trùng và response |
| Repository not found | Alias .pypirc không tồn tại hoặc sai index-servers | Kiểm tra alias và --repository |
| Upload thành công nhưng pip không tìm package | Group thiếu hosted, pip dùng sai /simple, quyền read không đủ | Test hosted/group project page và pip config |
| Metadata 200 nhưng tarball lỗi | Link distribution sai, asset thiếu hoặc permission khác | Thử URL file cụ thể bằng read-only identity |
| Invalid distribution | Metadata/filename/RECORD không hợp lệ hoặc build lỗi | Build lại, twine check, inspect wheel/sdist |
| Unknown distribution format | File gửi Twine không phải distribution hợp lệ | Chỉ upload artifact build trong dist/ |
| Unsupported Python version | Requires-Python hoặc wheel tag không phù hợp | Kiểm tra METADATA và wheel tag |
| TLS verify failed | Runner chưa tin CA của Nexus | Cài CA đúng và cấu hình Twine/pip trust |
| Checksum read-back khác | Upload nhầm file, proxy trả bản khác, overwrite hoặc corruption | Dừng release, đối chiếu SHA-256 và logs |
| Package name collision | Tên normalize trùng package đã có | Kiểm tra canonical name và namespace |
| Timeout sau upload | Server có thể đã nhận file nhưng client chưa nhận response | Kiểm tra Browse/API trước khi retry |

### 10.1. 401 và 403 không giống nhau

- **401 Unauthorized** thường cho biết authentication thiếu/sai hoặc không hợp lệ.
- **403 Forbidden** thường cho biết identity đã được xác định nhưng không được phép upload.

Xác minh danh tính, repository target, quyền publish và auth method. Không chuyển sang tài khoản admin chỉ để làm biến mất lỗi.

### 10.2. Version bị trùng

Nếu Twine báo server từ chối upload distribution version đã tồn tại:

1. Xác định lần upload trước có thực sự thành công không.
2. Kiểm tra Nexus Browse và Simple API.
3. So filename/version/hash với release evidence.
4. Nếu bản cũ hợp lệ, không upload ghi đè.
5. Nếu bản cũ sai, theo quy trình incident/quarantine và phát hành version mới.

Không retry mù sau timeout vì server có thể đã nhận artifact nhưng client chưa nhận response.

### 10.3. TLS và CA nội bộ

Dùng HTTPS và certificate chain hợp lệ. Nếu Nexus dùng CA nội bộ, cài CA vào trust store hoặc cấu hình client hỗ trợ CA file theo cách được quản lý. Twine hỗ trợ TWINE_CERT để chỉ định certificate bundle tùy chỉnh; pip có cert/--cert. Không tắt TLS verification trong production.

### 10.4. Sdist/wheel khác nội dung

Nếu sdist cài được nhưng wheel import fail, hoặc ngược lại:

- So file list và metadata của hai distribution.
- Kiểm tra package discovery/config build backend.
- Kiểm tra native extension, build isolation và wheel platform tags.
- Tạo consumer venv mới, cài từng định dạng nếu cần.
- Build lại từ cùng commit, pin backend và so checksum.

Không chỉnh archive trong Nexus; thay source/build config và phát hành version mới.

## 11. Version, tên package và chính sách phát hành

### 11.1. Quy tắc version Python

Python package thường tuân PEP 440:

| Loại phát hành | Ví dụ | Ý nghĩa |
|---|---|---|
| Stable release | 1.2.0 | Bản ổn định |
| Patch release | 1.2.1 | Sửa lỗi |
| Pre-release | 1.3.0rc1 | Candidate |
| Alpha/beta | 1.3.0a1, 1.3.0b2 | Bản thử nghiệm |
| Development release | 1.3.0.dev4 | Bản phát triển |

Không suy quy tắc so sánh version bằng chuỗi. Dùng công cụ PEP 440 như packaging.version.Version nếu cần automation.

Nexus/PyPI index có thể hiển thị nhiều release; pip chọn candidate theo specifier, Requires-Python, pre-release policy và constraints. Consumer production nên pin phiên bản hoặc dùng constraints/lockfile được quản lý.

### 11.2. Không thay đổi nội dung nhưng giữ nguyên version

Một release đã tiêu thụ cần immutable theo policy. Cùng package/version nhưng binary khác sẽ phá tính tái lập, cache và audit. Nếu cần sửa:

- Tăng version theo quy tắc phát hành.
- Build lại từ commit đã review.
- Tạo checksum mới và read-back.
- Cập nhật consumer constraints/lock.
- Giữ liên kết giữa bản lỗi và bản thay thế.

### 11.3. Namespace và quyền sở hữu

Tên package công khai có thể bị chiếm trước; package nội bộ nên dùng namespace/tên riêng có owner. Với package trùng tên ở nhiều index, cấu hình nhiều index/fallback có thể tạo dependency confusion. Dùng Nexus group với member đã duyệt, tách private hosted và quản lý quyền đọc.

## 12. Bài tập thực hành

### Bài 1 — Build và kiểm tra package

Từ dự án acme-billing:

1. Hoàn thiện pyproject.toml với version 1.2.0, requires-python và runtime dependency.
2. Chạy unit test.
3. Tạo cả sdist và wheel.
4. Chạy twine check dist/*.
5. Liệt kê file trong wheel và sdist.
6. Tính SHA-256 và lưu cùng commit/build ID.

**Kết quả kỳ vọng:** Có hai distribution phù hợp, metadata đúng, không chứa secret/file rác và hash được ghi nhận trước upload.

### Bài 2 — Cấu hình .pypirc an toàn

Tạo alias nexus-hosted trỏ https://nexus.example.org/repository/pypi-internal/. Viết .pypirc placeholder, giải thích quyền file, cách dùng --repository, đưa credential vào secret store và vì sao .netrc không cấu hình Twine.

### Bài 3 — Phân biệt upload URL và install URL

Với:

~~~text
Hosted upload: https://nexus.example.org/repository/pypi-internal/
Group read:    https://nexus.example.org/repository/pypi-all/
~~~

Viết lệnh Twine upload và pip install; giải thích /simple dùng phía pip, không thêm vào URL Twine. Sau đó kiểm tra project page canonical path của acme_billing.

### Bài 4 — Xử lý 403 và version trùng

Twine trả 403 khi upload acme-billing==1.2.0. Sau khi cấp đúng quyền, pipeline retry nhưng server báo file/version tồn tại. Nêu cách kiểm tra lần đầu đã upload thành công chưa, cách so checksum và lý do không ghi đè release.

### Bài 5 — CI consumer read-back

Thiết kế job sau publish: tạo virtual environment mới; dùng read-only identity; cấu hình pip qua pypi-all/simple; cài exact version; import và gọi format_invoice; tính hash distribution tải về; lưu log đã che secret.

## 13. Checklist nghiệm thu

- [ ] Package name/version hợp lệ; owner/namespace được xác nhận.
- [ ] pyproject.toml khai báo build backend, requires-python, dependencies và metadata.
- [ ] Unit test chạy trước build.
- [ ] python -m build tạo sdist và wheel mong muốn.
- [ ] twine check dist/* pass; đã inspect file list và metadata.
- [ ] Không có credential, private key hoặc dữ liệu ngoài ý muốn trong distribution.
- [ ] Nexus có PyPI hosted đúng; publisher bị giới hạn vào repository đó.
- [ ] .pypirc/TWINE_* dùng secret store; không commit hoặc log password/token.
- [ ] Twine upload URL là hosted root, không phải group /simple.
- [ ] Upload chạy từ protected release job và source commit/tag được lưu.
- [ ] Nexus Browse/Simple API xác minh đúng package/version/file.
- [ ] SHA-256 tải về khớp artifact trước upload.
- [ ] Consumer dùng read-only identity và pip group /simple.
- [ ] Cài trong virtual environment mới, import/test thành công.
- [ ] Version immutable theo policy; sửa package bằng version mới.
- [ ] CI lưu build ID, commit, tool versions, checksum và read-back.
- [ ] TLS/CA hợp lệ; không tắt SSL verification để bypass lỗi.
- [ ] Có runbook cho 401/403/404/409, timeout và upload state không rõ.

## Tài liệu tham khảo chính thức

- [Sonatype — PyPI Repositories](https://help.sonatype.com/en/pypi-repositories.html): PyPI hosted/proxy/group và Simple Repository API.
- [Sonatype — Create a PyPI Repository](https://help.sonatype.com/en/create-a-pypi-repository.html): tạo PyPI hosted và group.
- [Sonatype — Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html): pip, Poetry, uv, Twine, .pypirc, auth và TLS.
- [Sonatype — PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): upload bằng Twine/Poetry/uv.
- [Python Packaging User Guide — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/): cấu trúc project, build sdist/wheel và upload.
- [Python Packaging User Guide — .pypirc specification](https://packaging.python.org/en/latest/specifications/pypirc/): định dạng file cấu hình package index.
- [Twine documentation](https://twine.readthedocs.io/en/stable/): repository options, authentication, environment variables và upload.
- [PyPA — Python Simple Repository API (PEP 503)](https://peps.python.org/pep-0503/): project names và Simple API.
- [PyPA — PEP 440 Version Identification](https://peps.python.org/pep-0440/): version scheme và ordering.
- [PyPA — Binary Distribution Format (Wheel, PEP 427)](https://peps.python.org/pep-0427/): wheel format.
- [PyPA — Source Distribution Format (PEP 625)](https://peps.python.org/pep-0625/): sdist filename format.
