# Kiểm chứng tải phụ thuộc của Python và .NET từ môi trường sạch

## 1. Mục tiêu và tiêu chuẩn kiểm chứng

Sonatype Nexus Repository có thể làm điểm tập trung phân phối dependency cho nhiều hệ sinh thái. Với Python, Nexus thường cung cấp PyPI hosted/proxy/group; với .NET, Nexus có thể cung cấp NuGet hosted/proxy/group. Developer và CI cấu hình pip hoặc NuGet client để tải package qua endpoint được tổ chức phê duyệt.

Một phép thử restore thành công trên máy developer chưa đủ chứng minh Nexus đang phục vụ dependency. Máy đó có thể đã có package trong cache, dùng cấu hình registry khác, hoặc restore trực tiếp từ nguồn công khai. Muốn xác minh đúng luồng, cần tạo **môi trường sạch có kiểm soát** và thu thập bằng chứng về nguồn tải.

Bài học này hướng dẫn:
1. Phân biệt môi trường sạch, cache cục bộ và cache phía Nexus.
2. Chuẩn bị PyPI và NuGet repository phù hợp trong Nexus.
3. Cấu hình pip và NuGet source/feed tường minh.
4. Chạy restore trong venv/container hoặc package cache mới.
5. Xác minh version, source URL, checksum/integrity và dependency graph.
6. Chẩn đoán authentication, TLS, 404, source mapping và cache.
7. Đưa phép thử vào CI để phát hiện sớm việc bỏ qua Nexus.

**Phạm vi:** Ví dụ dùng pip/Python và NuGet/.NET SDK với Nexus Repository 3. Tên repository, endpoint, phiên bản công cụ và cú pháp có thể thay đổi theo cấu hình/phiên bản. Các URL nexus.example.org và package minh họa là giả định; hãy dùng endpoint do quản trị Nexus cung cấp.

## 2. “Môi trường sạch” nghĩa là gì?

Môi trường sạch là môi trường thử nghiệm không mang theo trạng thái dependency có thể che khuất kết quả. Có thể dùng container mới, VM mới, runner ephemeral hoặc thư mục package cache tạm thời. Venv Python mới cô lập package đã cài; thư mục NuGet global packages mới giúp kiểm tra .NET restore từ đầu.

Tuy nhiên, **môi trường sạch ở client không có nghĩa toàn bộ hệ thống chưa từng cache**. Nexus proxy có thể đã cache package từ upstream; DNS, HTTP proxy, CDN và upstream cũng có trạng thái riêng.

| Mục tiêu | Cần cô lập hoặc quan sát |
| --- | --- |
| Kiểm tra client cài package từ đầu | venv mới và pip cache riêng hoặc tắt cache pip |
| Kiểm tra .NET thực sự tải package | NuGet global packages directory riêng và HTTP cache được xử lý |
| Kiểm tra client dùng Nexus | Index/source URL tường minh và log restore |
| Kiểm tra Nexus proxy truy cập upstream | Nexus proxy logs/cache state và bằng chứng request outbound |
| Kiểm tra byte đúng | Version, archive, hash/integrity và lockfile |
| Kiểm tra tính tái lập CI | Runner mới, toolchain cố định và dependency lock/pin |

### 2.1. Ba tầng cache

```mermaid
flowchart TD
    C["pip / NuGet client"] --> LC["Client cache\npip cache / NuGet global packages"]
    C --> N["Nexus group endpoint"]
    N --> H["Hosted repository"]
    N --> P["Proxy repository"]
    P --> NC["Nexus metadata/content cache"]
    P --> U["Upstream registry/feed"]
    U --> UC["Upstream/CDN cache"]
```

- **Client cache:** pip cache, NuGet global packages, NuGet HTTP cache và package đã cài.
- **Nexus cache:** metadata, asset proxy đã lấy từ upstream và trạng thái negative cache theo sản phẩm.
- **Upstream cache:** registry/CDN/mirror của nhà cung cấp.

Package đã nằm trong Nexus proxy cache vẫn có thể được phục vụ qua Nexus trong phép thử client sạch. Điều đó chứng minh client lấy qua endpoint Nexus, nhưng **không chứng minh lần thử phát sinh request mới tới upstream**.

### 2.2. Định nghĩa kết quả thành công

Một phép thử nên trả lời được: client dùng phiên bản Python/pip hoặc .NET SDK/NuGet nào; feed URL hiệu lực là gì; package/version nào được resolve; log có request tới Nexus không; có source nào ngoài dự kiến không; archive/hash có khớp lockfile hoặc baseline được duyệt không; cache nào đã được cô lập.

Không kết luận “đã dùng Nexus” chỉ từ thông báo build/restore thành công.

## 3. Chuẩn bị repository trong Nexus

### 3.1. PyPI

| Repository | Loại | Mục đích |
| --- | --- | --- |
| pypi-hosted | PyPI hosted | Package Python nội bộ do CI publish |
| pypi-proxy | PyPI proxy | Cache package từ upstream PyPI hoặc index được duyệt |
| pypi-all | PyPI group | Endpoint đọc tổng hợp cho developer/CI |

Tên và khả năng cụ thể tùy Nexus version/edition. Kiểm tra repository format PyPI có trong bản triển khai; không nhầm URL UI với Simple Index URL mà pip cần dùng.

URL group minh họa:

```text
https://nexus.example.org/repository/pypi-all/simple/
```

Pip dùng Simple Repository API. Endpoint /simple thường là đường dẫn cần thiết cho index; hãy sao chép chính xác URL từ cấu hình/documentation của instance.

### 3.2. NuGet

| Repository | Loại | Mục đích |
| --- | --- | --- |
| nuget-hosted | NuGet hosted | Package .NET nội bộ |
| nuget.org-proxy | NuGet proxy | Cache package từ nuget.org |
| nuget-all | NuGet group | Endpoint restore tổng hợp |

Ví dụ NuGet v3 service index:

```text
https://nexus.example.org/repository/nuget-all/v3/index.json
```

Đây là URL minh họa; endpoint có thể khác theo repository/connector. Client cần service index phù hợp, không phải trang browse package trên UI.

### 3.3. Tách endpoint đọc và publish

Group thường là endpoint đọc. CI publish package Python hoặc NuGet cần dùng hosted endpoint, service account có quyền ghi và policy riêng.

- pip install / NuGet restore: dùng group hoặc nguồn đọc được duyệt.
- Python package publish: dùng PyPI hosted và cơ chế upload phù hợp.
- NuGet push: dùng NuGet hosted endpoint.
- Không cấp quyền publish vào proxy/group chỉ để sửa lỗi restore.
- Account restore chỉ cần read; account publish có quyền add/push đúng repository.

## 4. Ghi nhận toolchain và cấu hình

### Python

```bash
python --version
python -m pip --version
python -m pip config debug
```

pip config debug cho biết các tệp cấu hình được phát hiện và nguồn thiết lập. Output có thể chứa URL nội bộ hoặc thông tin xác thực; redaction trước khi lưu artifact CI hoặc chia sẻ.

### .NET

```bash
dotnet --info
dotnet --list-sdks
dotnet nuget list source
```

Ghi .NET SDK, runtime, NuGet sources và OS/architecture. Nếu dùng global.json, xác nhận SDK được chọn đúng. NuGet có thể kế thừa cấu hình từ nhiều cấp; restore chịu ảnh hưởng từ cấu hình trong repository, user profile, machine hoặc tham số CLI.

Mẫu test record:

```text
Test ID:
Runner/container image:
OS + architecture:
Python / pip version:
.NET SDK / NuGet version:
Nexus version:
PyPI group URL:
NuGet service index:
Package names and pinned versions:
Client cache paths:
NuGet.Config / pip config source:
Start/end time:
Result and log reference:
```

Không ghi token, password, private key hoặc raw Authorization header.

## 5. Kiểm chứng Python/pip từ venv mới

### 5.1. Tạo virtual environment

Trong checkout sạch hoặc thư mục thử nghiệm:

```bash
python -m venv .venv-nexus-test
```

Kích hoạt trên Linux/macOS:

```bash
. .venv-nexus-test/bin/activate
```

Trên Windows PowerShell:

```powershell
.\.venv-nexus-test\Scripts\Activate.ps1
```

Dùng interpreter trong venv:

```bash
python -m pip --version
python -m pip list
```

Môi trường mới có thể vẫn chứa pip/setuptools/wheel tùy cách tạo venv. pip list giúp xác nhận trạng thái ban đầu.

### 5.2. Dùng Nexus index tường minh

Kiểm tra Simple API:

```bash
python -m pip index versions requests \
  --index-url https://nexus.example.org/repository/pypi-all/simple/
```

Nếu pip version không hỗ trợ pip index hoặc option như ví dụ, dùng lệnh install/download và quan sát log.

Cài package qua Nexus:

```bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  requests==2.32.3
```

Version là ví dụ pin; chọn package/version đã được phê duyệt. --no-cache-dir bỏ qua cache pip cho thao tác này, **không xóa và không bỏ qua Nexus proxy cache**.

Trong CI, URL yêu cầu authentication cần dùng credential mechanism được duyệt. Tránh nhúng username/password vào URL command line.

### 5.3. Kiểm chứng package nội bộ

Một package riêng, ví dụ acme-payment-sdk==1.4.2, nên được kiểm tra qua Nexus group hoặc hosted theo thiết kế. Xác nhận package không vô tình lấy từ public PyPI khi namespace nội bộ bị thiếu.

Với package nội bộ cần có namespace thuộc quyền tổ chức, version pin, hosted source được kiểm soát, hash trong requirements/lockfile khi chính sách yêu cầu, kiểm thử cài đặt trong venv mới và log URL tải qua Nexus.

Không dùng --extra-index-url như cách đơn giản để thêm private index mà không phân tích rủi ro. Pip có thể chọn candidates từ nhiều index theo resolver; package công khai trùng tên private package có thể dẫn tới dependency confusion. Ưu tiên một index tổng hợp được kiểm soát hoặc thiết kế namespace mapping rõ.

### 5.4. Hash và cài đặt có kiểm soát

Ví dụ requirements:

```text
requests==2.32.3 \
    --hash=sha256:REPLACE_WITH_APPROVED_HASH
```

Placeholder không phải hash thật. Thay bằng SHA-256 xác minh từ nguồn tin cậy hoặc lockfile đã duyệt. Với wheel/sdist khác nhau hoặc nhiều platform, requirements cần liệt kê hash của artifact hợp lệ tương ứng.

```bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  --require-hashes \
  -r requirements.txt
```

--require-hashes yêu cầu dependency liên quan được pin/hash theo quy tắc pip; file requirements phải bao gồm dependency bắc cầu. Không tự tính hash từ một file không rõ nguồn rồi coi đó là baseline tin cậy.

Kiểm tra sau cài:

```bash
python -m pip list
python -m pip check
python -m pip freeze
```

pip check phát hiện một số xung đột dependency; pip freeze ghi version thực tế. Chúng không tự chứng minh nguồn tải.

## 6. Quan sát nguồn tải thực tế của pip

### 6.1. Verbose logging

```bash
python -m pip install -vvv \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  requests==2.32.3
```

Log verbose thường hiển thị URL index, candidate và thao tác tải. Kiểm tra URL bắt đầu từ host Nexus dự kiến, không có index ngoài thiết kế, version chọn đúng và không có lỗi TLS/auth dẫn tới nguồn fallback.

Pip có thể request simple page, metadata, redirect và wheel/sdist. Nếu Nexus trả link artifact tới hostname khác, xác minh hostname thuộc kiến trúc được duyệt và là hành vi dự kiến của reverse proxy/object storage.

### 6.2. pip cache và Nexus proxy cache

```bash
python -m pip cache dir
python -m pip cache info
```

--no-cache-dir giúp không dùng pip cache. Dù vậy Nexus proxy vẫn có thể phục vụ từ cache server. Muốn xác minh Nexus lần đầu lấy từ upstream, quan sát Nexus proxy logs/cache state hoặc dùng package/version thử nghiệm chưa cache theo cách kiểm soát. Không xóa proxy cache production chỉ để tạo cold test.

### 6.3. Xác minh cấu hình index

```bash
python -m pip config list
python -m pip config debug
```

Ngoài file config, environment variables như PIP_INDEX_URL, PIP_EXTRA_INDEX_URL, PIP_CONFIG_FILE và CLI flags có thể ảnh hưởng. Xác định giá trị hiệu lực và redaction credential.

## 7. Kiểm chứng .NET/NuGet từ package cache mới

### 7.1. Tạo package directory riêng

NuGet lưu package đã giải nén trong global packages folder. Dùng thư mục riêng:

```powershell
$env:NUGET_PACKAGES = Join-Path $PWD ".nuget-packages-nexus-test"
dotnet nuget locals all --list
```

NUGET_PACKAGES chỉ định global packages directory cho process và child process. NuGet còn có HTTP cache riêng; lệnh locals all --list hiển thị vị trí cache. Không xóa global cache dùng chung của máy hoặc runner khác.

Tạo NuGet.Config thử nghiệm:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
  </packageSources>
</configuration>
```

<clear /> giúp loại nguồn kế thừa trong section packageSources cho cấu hình thử. File NuGet.Config có thể chứa credentials; không commit secrets. Trên CI, tạo file tạm từ template và secret mechanism phù hợp.

### 7.2. Restore với source chỉ định

Trong project có PackageReference hoặc solution:

```bash
dotnet restore ./MySolution.sln \
  --configfile ./NuGet.Nexus.Config \
  --no-cache \
  --verbosity normal
```

Đường dẫn config phải là file test có source Nexus. --configfile dùng file NuGet.Config chỉ định cho restore; cần đưa vào file các source/settings cần thiết. --no-cache yêu cầu NuGet bỏ qua HTTP cache theo semantics của command/client version, nhưng global packages folder vẫn phải được cô lập qua NUGET_PACKAGES.

Kiểm tra option với SDK đang chạy. Nếu dùng PowerShell, viết lệnh một dòng hoặc dùng continuation phù hợp PowerShell thay vì dấu nối dòng Bash.

### 7.3. Quan sát source và dependency graph

```bash
dotnet nuget list source
dotnet list ./MySolution.sln package --include-transitive
```

Lệnh list package cho biết version direct/transitive theo SDK hỗ trợ; nó không chứng minh nguồn tải. Dùng restore log để xác định NuGet truy cập service index/resource nào và host có phải Nexus dự kiến không.

Nếu restore không tạo request Nexus, kiểm tra project đã restore từ assets/cache sẵn chưa, có target nào không restore package không, và các setting bỏ qua source failure có ảnh hưởng không.

## 8. NuGet.Config và Package Source Mapping

### 8.1. Cấu hình nhiều cấp

NuGet có thể đọc NuGet.Config từ các cấp như solution/project directory, user profile và machine-level config. Các giá trị được hợp nhất theo quy tắc NuGet; <clear /> trong section thích hợp giúp loại giá trị kế thừa cho phép thử.

Kiểm tra file trong repository, user-level config của runner, machine-level config, tham số --configfile, environment và credential provider. User profile CI thường khác developer; phải kiểm command restore và log thay vì suy nguồn hiệu lực từ file trong repo.

### 8.2. Package Source Mapping

NuGet Package Source Mapping cho phép chỉ định package ID/pattern nào được resolve từ source nào trong các phiên bản client hỗ trợ. Đây là biện pháp quan trọng khi dùng private feed cùng nuget.org để tránh package nội bộ bị lấy từ public source.

Ví dụ minh họa:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="nexus">
      <package pattern="Acme.*" />
      <package pattern="Contoso.Internal.*" />
    </packageSource>
    <packageSource key="nuget.org">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

Đây là ví dụ để thảo luận, không phải cấu hình sao chép nguyên trạng. Pattern cần được thiết kế để không overlap ngoài ý định. Nếu Nexus group đã proxy nuget.org và policy yêu cầu một nguồn duy nhất, chỉ khai báo Nexus source có thể đơn giản hơn. Nếu buộc dùng nhiều source:
- Package ID nội bộ chỉ resolve từ Nexus private source.
- Package public được gán source cụ thể theo pattern hoặc proxy được duyệt.
- Tránh pattern * mơ hồ trên nhiều source.
- Kiểm tra ID/pattern tương tự và dependency bắc cầu.
- Test internal-present và internal-missing/public-collision trong feed sandbox.

Không thêm nuget.org trực tiếp song song với Nexus chỉ để sửa package missing mà chưa xem policy. Nhiều source có thể tạo lựa chọn sai nguồn.

## 9. Xác minh version, hash và lock state

### 9.1. Python

Project Python có thể khóa dependency bằng requirements pin/hash hoặc lockfile của công cụ được tổ chức chọn như pip-tools, Poetry hay uv. Phải dùng cùng toolchain và lockfile của pipeline chính thức.

Ví dụ:

```text
urllib3==2.2.3 \
    --hash=sha256:REPLACE_WITH_APPROVED_HASH
```

Placeholder hash phải được thay bằng giá trị xác minh. Với nhiều wheel/sdist/platform, lock cần chứa hash artifact hợp lệ tương ứng. Pin version mà không pin hash khóa phiên bản nhưng chưa chứng minh byte.

Sau cài, kiểm version bằng pip freeze/pip show, hash wheel/sdist khi cần, URL trong verbose log, dependency graph và pip check.

### 9.2. .NET

PackageReference và packages.lock.json có thể cố định dependency graph. Khi lock file đã được commit, restore locked mode có thể phát hiện graph thay đổi:

```bash
dotnet restore ./MySolution.sln --locked-mode \
  --configfile ./NuGet.Nexus.Config \
  --no-cache
```

Chỉ dùng --locked-mode khi repository có lock file phù hợp. Nó không thay thế source verification. Ghi package version, source feed và package content hash theo metadata/lockfile khi có.

NuGet global packages có thể chứa nupkg, nupkg.sha512, nuspec và nội dung giải nén. Không sửa cache trực tiếp để ép đúng version; dùng restore sạch và hash từ baseline tin cậy.

## 10. Authentication và TLS từ môi trường sạch

Runner mới thường không có credentials/certificate nội bộ giống máy developer. Điều này giúp phát hiện cấu hình phụ thuộc user profile.

### 10.1. pip credentials

Nếu Nexus PyPI yêu cầu auth, dùng secret manager, masked CI variables, pip config runtime hoặc credential helper được duyệt. Không ghi username/password vào requirements, không commit URL chứa token, không log toàn bộ config chưa redaction, không đưa credential vào image layer.

Xác minh account có read trên group/proxy cần thiết. Read credential không nên có quyền publish/delete.

### 10.2. NuGet credentials

NuGet.Config có thể chứa credentials; khả năng encryption/credential providers khác nhau theo OS/client. Trên CI, ưu tiên credential provider được feed hỗ trợ hoặc secret injection runtime. Không commit password/token plain text.

Source mapping kiểm soát package/source; authentication kiểm soát user có quyền truy cập feed. Hai cơ chế không thay thế nhau.

### 10.3. TLS trust

Nếu pip/NuGet báo certificate verify/SSL error:
1. Xác minh hostname endpoint khớp certificate SAN.
2. Kiểm tra CA chain trong trust store runner/container.
3. Kiểm tra TLS inspection và CA proxy nội bộ.
4. Xác minh runtime dùng trust store nào.
5. Phân biệt TLS client tới Nexus và TLS Nexus proxy tới upstream.

Không dùng --trusted-host, curl -k hoặc tắt SSL verification làm giải pháp thường trực. Không hạ TLS trong CI production.

## 11. Chạy phép thử trong container/runner ephemeral

Container mới giúp chuẩn hóa OS/toolchain nhưng image base và package cache trong layer có thể vẫn gây nhiễu. Pin base image bằng version/digest đã duyệt.

Ví dụ Dockerfile test Python:

```docker
FROM python:3.12-slim
WORKDIR /work
COPY requirements.txt .
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
RUN python -m pip install --no-cache-dir \
    --index-url https://nexus.example.org/repository/pypi-all/simple/ \
    -r requirements.txt
```

Nếu build layer được cache, dùng CI cache policy phù hợp hoặc build no-cache khi cần kiểm chứng từ đầu; việc đó không xóa cache phía Nexus.

Với .NET, dùng SDK container đã pin và set NUGET_PACKAGES sang thư mục mới trước restore. Không mount global NuGet packages từ host nếu mục tiêu là test client clean.

### 11.1. Hai phép thử khác nhau

- **Client-cold, Nexus-warm:** client cache rỗng, Nexus proxy có thể đã cache. Đây là phép thử phổ biến để xác minh runner tải qua endpoint nội bộ.
- **Client-cold, Nexus-cold:** cả client và proxy cache chưa có package/version thử. Chỉ làm trong sandbox; quan sát outbound request. Chọn package thử nghiệm chưa cache ít tác động hơn xóa cache production.

## 12. Ghi log và chứng minh nguồn tải

| Bằng chứng | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| pip -vvv / NuGet diagnostic log | Client request URL/source nào | Phải redaction; redirect có thể đổi host |
| pip index/NuGet service index config | Endpoint được cấu hình | Không chứng minh mọi package dùng endpoint đó |
| Nexus request/access log | Nexus nhận request client | Chi tiết tùy cấu hình |
| Nexus proxy log/metrics | Có thể chỉ outbound/upstream/cache | Không phải edition nào cũng có cùng telemetry |
| Version/dependency graph | Package nào resolve | Không xác minh source một mình |
| Hash/integrity/lock file | Byte/graph phù hợp baseline | Baseline phải đáng tin |
| CI runner/image record | Môi trường thử nghiệm | Không tự chứng minh cache sạch |

Trước khi lưu log, redact token, Basic Auth, credential URL và private feed key; giữ timestamp/request ID/hostname; không dump toàn bộ environment.

Ví dụ kết luận có bằng chứng: “Runner mới, pip cache riêng, cấu hình chỉ có Nexus group; verbose log cho thấy archive tải qua host Nexus; version và SHA-256 khớp file lock đã duyệt.” Câu này rõ hơn “pip install thành công”.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| pip cài được laptop, CI 404 | Laptop có cache hoặc index khác | venv/cache mới, pip config debug, -vvv, Nexus URL |
| pip gọi public PyPI | PIP_INDEX_URL, config hoặc extra index override | Giá trị hiệu lực, environment, config |
| pip 401/403 | Credential/read privilege sai | Secret injection, URL, Nexus role |
| pip TLS error | CA chain/hostname/proxy TLS | Trust store runner, Nexus certificate |
| pip chọn package public trùng tên | Multi-index/dependency confusion | Một index group được kiểm soát, hash/pin, namespace |
| NuGet dùng source ngoài Nexus | NuGet.Config nhiều cấp hoặc source CLI/project | list source, config chỉ định, restore log |
| NuGet restore thành công nhưng không request mạng | Global packages/HTTP cache hoặc assets cũ | NUGET_PACKAGES mới, --no-cache, checkout sạch |
| NuGet source mapping failure | Pattern không khớp hoặc overlap | Package ID, source key và mapping |
| NuGet 401/403 | Feed credential hoặc URL | Credential provider, token và read role |
| NU1301/service index error | URL v3 sai, DNS/TLS/auth/upstream | Service index, HTTP status, proxy logs |
| Package nội bộ thiếu trong group | Group thiếu hosted member hoặc quyền | Membership, hosted path, read privilege |
| Version khác giữa dev/CI | SDK/config/lockfile khác | Pin SDK, commit lock, source config |
| Hash/integrity không khớp | Artifact khác baseline hoặc source bị thay | Dừng build/promote, kiểm source và provenance |
| Restore chậm/timeout | Proxy/upstream/network/package lớn | Nexus health, upstream timeout, cache, runner |
| Publish nhầm group/proxy | Endpoint write sai | Tách read URL và hosted publish URL |

Runbook:
1. Ghi toolchain, runner image, working directory và lệnh restore.
2. Xác minh pip index/NuGet source hiệu lực; loại nguồn ngoài dự kiến.
3. Tạo venv/package cache mới và restore có log.
4. Xác định package/version và URL archive thực.
5. Kiểm Nexus group membership, hosted/proxy role, auth và TLS.
6. Đối chiếu version/hash với lockfile hoặc baseline duyệt.
7. Nếu nghi proxy cache, xem log/policy trước refresh.
8. Refresh/invalidate đúng repository khi có bằng chứng và quyền.
9. Chạy lại từ client cache sạch và xác nhận.
10. Lưu incident record đã redaction.

## 14. Tình huống thực hành

**Tình huống A.** Developer cài requests thành công khi offline, nhưng container mới cài thất bại.

**Đáp án:** Developer có thể đã có package trong venv/cache hoặc wheelhouse. Tạo venv mới, dùng --no-cache-dir, xác minh index và log. Nếu Nexus group trả 404, kiểm proxy/upstream và quyền.

**Tình huống B.** pip verbose log cho thấy index page qua Nexus nhưng tarball tải từ hostname object storage khác.

**Đáp án:** Kiểm tra URL redirect/link artifact do Nexus cung cấp. Xác minh hostname thuộc kiến trúc được duyệt, TLS hợp lệ và log chứng minh luồng. Không kết luận bypass chỉ từ hostname khác.

**Tình huống C.** NuGet restore laptop thành công, CI báo NU1301.

**Đáp án:** So sánh SDK, NuGet.Config hierarchy, service index, credential provider, CA trust và DNS runner. Dùng config có clear, NUGET_PACKAGES mới và --no-cache để khoanh vùng.

**Tình huống D.** CI restore từ Nexus nhưng package nội bộ trùng tên với package public.

**Đáp án:** Kiểm namespace và multi-source. Với pip, tránh nhiều index không có source policy rõ; với NuGet, dùng Package Source Mapping và source group được kiểm soát. Xác minh package/hash nội bộ.

**Tình huống E.** NuGet diagnostic log không có request tải package nhưng restore thành công.

**Đáp án:** Package có thể nằm trong global packages hoặc HTTP cache; assets cũ cũng có thể được dùng. Dùng checkout mới, NUGET_PACKAGES riêng và --no-cache.

**Tình huống F.** Verbose log chứa thông tin nhạy cảm.

**Đáp án:** Không lưu raw output công khai. Redact token, credential URL, Authorization header và private feed details; giữ URL/host/request ID cần cho chẩn đoán.

**Tình huống G.** Nhóm muốn xóa toàn bộ Nexus cache để mọi client tải lại.

**Đáp án:** Không bắt đầu bằng thao tác diện rộng. Xác minh upstream, client và Nexus cache; chọn package thử chưa cache hoặc invalidate đúng repository/phạm vi theo quy trình. Tránh ảnh hưởng pipeline đang dùng proxy.

## 15. Đưa phép thử vào CI và nghiệm thu

Một job định kỳ chạy trên runner ephemeral có thể:
- Checkout source tại commit xác định.
- Khởi tạo venv và thư mục NuGet global packages mới.
- Nạp pip/NuGet config chỉ chứa endpoint Nexus được duyệt.
- Chạy pip install và dotnet restore với log phù hợp.
- Ghi version, dependency graph, package hash/integrity và toolchain.
- Kiểm tra không có source ngoài Nexus nếu policy yêu cầu.
- Xuất báo cáo đã redaction; không xuất token/credential.

Checklist:
- [ ] Runner/container và checkout được xác định; client cache được cô lập.
- [ ] Python/pip và .NET SDK/NuGet version được ghi nhận.
- [ ] PyPI group URL dùng đúng Simple API endpoint.
- [ ] NuGet source dùng đúng service index.
- [ ] pip/NuGet config không có nguồn ngoài dự kiến.
- [ ] Credentials được inject an toàn và chỉ có read trong phép thử.
- [ ] pip dùng venv mới; NuGet restore dùng package directory mới.
- [ ] Log chứng minh request tới Nexus host/endpoint dự kiến.
- [ ] Client-cold được phân biệt với Nexus-cold.
- [ ] Version, dependency graph và hash/integrity khớp baseline duyệt.
- [ ] Package nội bộ không fallback sang public source ngoài policy.
- [ ] TLS được xác minh từ runner thực, không bypass certificate.
- [ ] Log được redaction trước lưu/chia sẻ.
- [ ] Có cách chạy lại trên runner ephemeral và lưu test record.

## 16. Kết luận

Kiểm chứng tải phụ thuộc từ môi trường sạch cần hơn một lệnh restore thành công. Phải cô lập **cache client**, chỉ định rõ **PyPI index hoặc NuGet feed**, quan sát URL request, đối chiếu version/hash và phân biệt cache Nexus proxy với upstream.

Với Python, dùng venv mới, pip index tường minh, --no-cache-dir, verbose log và requirements/lockfile có hash khi phù hợp. Với .NET, dùng NuGet.Config kiểm soát source, thư mục NUGET_PACKAGES mới, dotnet restore --no-cache, lock file và Package Source Mapping khi dùng nhiều feed. Nexus hosted/proxy/group cần đúng vai trò, credentials và quyền tối thiểu. Runner ephemeral giúp chứng minh dependency được tải qua nguồn Nexus được phê duyệt và có thể tái lập trong CI/CD.

