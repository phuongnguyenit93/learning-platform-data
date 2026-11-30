# Kiểm tra metadata và nguy cơ nhầm nguồn gói Python trong Nexus Repository

## 1. Bối cảnh: cùng tên package, nguồn khác nhau

Một nhóm phát triển Python có thư viện nội bộ:

~~~text
company-auth-client==2.4.0
~~~

Nhóm publish wheel lên Sonatype Nexus Repository. Ứng dụng cài package qua Nexus để lấy thư viện nội bộ cùng các dependency công khai. Sau khi thay đổi cấu hình pip, CI bắt đầu cài một package khác với bản đã được phê duyệt dù tên và version trong requirements không đổi.

Nguyên nhân có thể nằm ở metadata của package index, cấu hình nguồn package của pip, nhiều index cùng được truy vấn hoặc cùng tên project xuất hiện ở nhiều registry. Nếu package nội bộ không được tìm tại nguồn dự kiến, một index công khai khác có thể cung cấp project cùng tên. Đây là một dạng **dependency confusion**: build lấy package từ nguồn không có thẩm quyền đối với namespace nội bộ.

Nexus có thể quản lý package Python bằng repository hosted, proxy và group. Để sử dụng an toàn, người vận hành cần hiểu metadata mà pip đọc, cách Nexus proxy/cache Simple API và cách phân biệt **nguồn metadata** với **nguồn wheel/sdist được tải**.

Bài thuộc chương **Python và NuGet** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact qua chuỗi build/phát hành. Chủ đề trực tiếp là **kiểm tra metadata và nguy cơ nhầm nguồn gói Python**. Trọng tâm là Python package index và pip; nguyên tắc source of truth, hash, phân quyền và group cũng hữu ích khi vận hành NuGet.

Sau bài học, bạn có thể:

1. Phân biệt package index, project metadata, distribution metadata và file wheel/sdist.
2. Giải thích Python Simple Repository API và vai trò của PEP 503/PEP 691.
3. Thiết kế Nexus PyPI hosted/proxy/group và chọn endpoint publish/resolve phù hợp.
4. Đọc metadata để kiểm tra tên, version, filename, URL, hash và trạng thái yanked.
5. Nhận diện rủi ro khi kết hợp pip index-url với extra-index-url.
6. Sử dụng pip configuration, constraints/lockfile và hash verification để tăng khả năng tái lập.
7. Điều tra package bị lấy từ nguồn không mong muốn bằng pip verbose output, cache, Nexus log và checksum.
8. Đề xuất kiểm soát namespace, phân quyền và quy trình publish giúp tránh dependency confusion.

> Hostname, tên repository, package và version trong bài là ví dụ. Endpoint Simple API, cách tạo PyPI repository, các trường UI và tính năng hỗ trợ có thể khác theo phiên bản Nexus Repository. Kiểm tra định dạng và endpoint thực tế trước khi áp dụng. Ví dụ pip giả định phiên bản hiện đại; hãy xác nhận hành vi với phiên bản được khóa trong môi trường build.

## 2. Metadata Python nằm ở những lớp nào?

### 2.1. Package index và project page

Python installer thường tìm distribution thông qua một **package index**. Với Simple Repository API, index có trang gốc và trang riêng cho từng project.

Ví dụ endpoint group:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/
~~~

Trang project sau khi chuẩn hóa tên:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/
~~~

Trang project trả về danh sách distribution links mà pip có thể chọn. Link thường dẫn tới wheel hoặc source distribution (sdist), kèm thông tin như filename, hash hoặc thuộc tính metadata tùy chuẩn và server.

### 2.2. Bốn lớp dữ liệu cần tách biệt

| Lớp | Ví dụ | Mục đích |
| --- | --- | --- |
| Index configuration | URL của Nexus pypi-group | Chỉ định nơi pip tìm package |
| Project index metadata | Link wheel/sdist trong Simple API | Liệt kê distribution có thể tải |
| Distribution metadata | Name, version, Requires-Python, dependencies trong wheel/sdist | Mô tả package đã build |
| File content | .whl hoặc .tar.gz | Nội dung thực sự được cài |

Một trang index có thể liệt kê file sai hoặc trỏ URL không mong muốn; metadata bên trong wheel có thể không khớp kỳ vọng; file tarball có thể chứa code độc hại dù tên/version hợp lệ. Kiểm tra metadata và kiểm tra nội dung artifact là hai bước riêng.

### 2.3. Tọa độ Python khác Maven

Python package thường được nhận diện theo project name và version:

~~~text
company-auth-client==2.4.0
requests==2.32.3
~~~

Không có cấu trúc groupId/artifactId tương đương Maven làm namespace tin cậy mặc định. PyPI project name là một không gian tên phẳng; normalize tên khiến một số cách viết khác nhau trở thành cùng project name. Tên package nội bộ cần được kiểm soát, tránh coi tiền tố tên là ranh giới bảo mật tự động.

## 3. Python Simple Repository API và cách đọc project page

### 3.1. PEP 503: Simple Repository API

PEP 503 định nghĩa giao diện đơn giản để package installer tìm distribution. Một index cung cấp trang project với các liên kết tới file phân phối. Tên project được normalize: chữ thường và chuỗi gồm dấu chấm, gạch dưới hoặc gạch ngang được chuẩn hóa theo quy tắc của chuẩn.

Ví dụ:

~~~text
Company_Auth.Client
company-auth-client
company.auth_client
~~~

Những cách viết trên có thể cùng normalize thành:

~~~text
company-auth-client
~~~

Vì vậy không nên dùng khác biệt dấu chấm/gạch dưới/gạch ngang để tạo namespace tin cậy giả. Quản trị quyền và ownership phải xét tên project sau normalize.

### 3.2. PEP 691: JSON Simple API

Ngoài HTML, Simple API có thể được phục vụ dưới dạng JSON theo PEP 691 khi client/server hỗ trợ và thương lượng content type. JSON có thể biểu diễn danh sách file và thông tin như filename, URL, hashes, Requires-Python và yanked.

Pip có thể dùng HTML hoặc JSON dựa trên khả năng server/client và content negotiation. Khi kiểm tra bằng tay, xem response header Content-Type; đừng giả định một trang HTML trong trình duyệt là toàn bộ metadata mà pip nhận được.

### 3.3. Ví dụ trang project minh họa

Một trang HTML Simple API có thể có dạng:

~~~html
<!DOCTYPE html>
<html>
  <body>
    <a href="../../files/company_auth_client-2.4.0-py3-none-any.whl#sha256=abc...">
      company_auth_client-2.4.0-py3-none-any.whl
    </a>
    <a href="../../files/company_auth_client-2.4.0.tar.gz#sha256=def...">
      company_auth_client-2.4.0.tar.gz
    </a>
  </body>
</html>
~~~

Các hash trên là placeholder, không phải checksum hợp lệ. Điểm cần chú ý:

- Filename thường chứa tên, version và tag tương thích.
- URL có thể đi tới path khác trên cùng server hoặc host khác.
- Hash fragment có thể cung cấp hash theo Simple API.
- Server có thể bổ sung Requires-Python hoặc yanked.
- pip chọn candidate phù hợp với interpreter, platform, version specifier và resolver policy.

Không chỉ đọc text của anchor; phải kiểm tra URL thực, host, filename và hash.

## 4. Tên project, filename và metadata bên trong distribution

### 4.1. Wheel filename

Tên wheel tuân theo cấu trúc tổng quát:

~~~text
{distribution}-{version}(-{build tag})?-{python tag}-{abi tag}-{platform tag}.whl
~~~

Ví dụ:

~~~text
company_auth_client-2.4.0-py3-none-any.whl
cryptography-44.0.0-cp39-abi3-manylinux_2_28_x86_64.whl
~~~

Tên file giúp pip chọn distribution phù hợp với Python version, ABI và platform. Filename không phải bằng chứng mật mã về danh tính publisher. Một bên có thể tạo file có tên hợp lệ nhưng nội dung khác.

### 4.2. Metadata bên trong wheel

Wheel là ZIP archive. Thư mục .dist-info chứa metadata, thường gồm:

~~~text
company_auth_client-2.4.0.dist-info/
  METADATA
  WHEEL
  RECORD
  entry_points.txt
  licenses/
~~~

Các trường quan trọng trong METADATA:

~~~text
Metadata-Version: 2.3
Name: company-auth-client
Version: 2.4.0
Requires-Python: >=3.9
Requires-Dist: requests>=2.31
Requires-Dist: cryptography>=42
~~~

Đây là ví dụ minh họa. Metadata version và trường tùy thuộc công cụ build. Kiểm tra:

- Name và Version có khớp package được phê duyệt không?
- Requires-Python có phù hợp runtime không?
- Requires-Dist có kéo dependency ngoài dự kiến không?
- License, author và project URLs có hợp lý không?
- Entry points có tạo command hoặc plugin không?
- RECORD liệt kê file và hash nội bộ theo định dạng wheel như thế nào?

Pip có thể dùng Requires-Dist để tạo dependency graph. Một package cùng version nhưng METADATA khác có thể cài thêm dependency hoặc thay đổi hành vi build, ngay cả trước khi xem source code.

### 4.3. Source distribution (sdist)

Sdist thường là file .tar.gz. Metadata có thể hiện trong PKG-INFO và build system có thể lấy build requirements trong pyproject.toml. Khi pip cài sdist, nó có thể tạo wheel trong môi trường build theo backend được khai báo.

Sự khác biệt giữa wheel đã build và sdist có thể làm kết quả cài đặt khác nhau nếu build backend, build dependency hoặc môi trường không được kiểm soát. Khi cần tái lập, ghi nhận loại distribution đã chọn, hash file, phiên bản Python, pip, build backend và build requirements.

### 4.4. So sánh index metadata với distribution metadata

| Trường cần xác minh | Simple API | Wheel/sdist |
| --- | --- | --- |
| Project name | Tên project page/filename | Name trong METADATA hoặc PKG-INFO |
| Version | Filename và attributes liên quan | Version trong metadata bên trong |
| Python compatibility | Requires-Python nếu index công bố | Requires-Python trong metadata |
| Dependency | Không phải nguồn đầy đủ của dependency list | Requires-Dist hoặc metadata tương đương |
| File hash | Hash trong link/API nếu có | Hash tính trực tiếp trên file |
| File identity | URL/filename | Nội dung file, RECORD và checksum |
| Publisher/provenance | Không tự chứng minh publisher | Cũng không tự chứng minh publisher; cần provenance/chữ ký ngoài |

Index metadata giúp tìm và chọn file. Metadata bên trong mô tả distribution. Hash xác nhận byte; provenance/signature và quy trình publish giúp xác định nguồn gốc artifact.

## 5. Thiết kế PyPI repositories trong Nexus

### 5.1. Hosted, proxy và group

Một cấu hình ví dụ:

| Nexus repository | Type | Mục đích |
| --- | --- | --- |
| pypi-hosted | PyPI / hosted | Package nội bộ do CI publish |
| pypi-proxy | PyPI / proxy | Cache package từ PyPI upstream được duyệt |
| pypi-group | PyPI / group | Endpoint đọc tổng hợp hosted và proxy |

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"twine upload"| H["pypi-hosted"]
  Dev["pip install / CI consumer"] -->|"Simple API"| G["pypi-group"]
  G --> H
  G --> P["pypi-proxy"]
  P --> U["PyPI upstream"]
~~~

Hosted là đích upload; proxy truy xuất/cache từ remote; group là điểm đọc. Tên repository và cách cấu hình PyPI format phải được kiểm tra trong phiên bản Nexus cụ thể.

### 5.2. Endpoint tiêu biểu

~~~text
Publish:
https://nexus.example.internal/repository/pypi-hosted/

Resolve (Simple API):
https://nexus.example.internal/repository/pypi-group/simple/
~~~

Đường dẫn /simple/ là phần quan trọng đối với Python Simple API trong cấu hình client. Một số phiên bản/cấu hình có thể công bố endpoint hoặc path khác; hãy xem URL của repository và hướng dẫn Nexus hiện tại, không sao chép máy móc.

Không dùng endpoint group để upload package. Công cụ publish như Twine cần URL upload của hosted; pip cần index URL phục vụ Simple API.

### 5.3. Group members quyết định phạm vi nguồn

Nếu group chứa pypi-hosted và pypi-proxy, consumer có thể lấy package nội bộ và công khai qua một endpoint. Nhưng nếu proxy upstream có project cùng tên với package nội bộ, group có nguy cơ làm lẫn hai nguồn.

Các biện pháp giảm rủi ro:

- Dùng group nội bộ chỉ chứa hosted được phê duyệt cho namespace nội bộ.
- Dùng group bên ngoài riêng cho proxy upstream.
- Hạn chế package name nội bộ theo quy ước và ownership.
- Không đưa upstream không tin cậy vào group chứa package private nếu chưa có source policy.
- Dùng pip index URL duy nhất cho từng trust domain khi có thể.
- Theo dõi thay đổi membership và kiểm tra name collisions.

Không giả định thứ tự group member luôn giải quyết xung đột metadata cho mọi request hoặc mọi phiên bản Nexus. Hãy so project page, distribution URL, hash và kết quả pip trên endpoint thật.

## 6. Kiểm tra metadata được Nexus proxy phục vụ

### 6.1. Xác định project page URL

Giả sử project tên company-auth-client. URL Simple API qua group:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/
~~~

Dùng GET trong môi trường được phép:

~~~bash
curl --fail --location --silent --show-error \
  --dump-header project.headers \
  --output project.html \
  "https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/"
~~~

Nếu repository private, sử dụng credential theo cách an toàn; không đặt token trực tiếp vào URL hoặc command history. Lưu response header để biết Content-Type, status và caching headers.

Đọc project.html để kiểm tra link distribution. Với JSON API, client cần gửi Accept phù hợp và server phải hỗ trợ; response Content-Type giúp xác định định dạng.

### 6.2. Những trường cần xem

| Kiểm tra | Câu hỏi |
| --- | --- |
| Status và Content-Type | Đây có phải Simple API response hợp lệ? |
| Project URL | Có đúng project name đã normalize không? |
| Filename | Version và platform tag có đúng không? |
| Href host/path | File có được tải từ Nexus hay trỏ tới host ngoài? |
| Hash | Link có hash đáng tin để kiểm tra không? |
| Requires-Python | Candidate có phù hợp Python runtime không? |
| Yanked | Phiên bản có bị đánh dấu không nên dùng không? |
| Metadata bên trong | Name/version/dependencies có khớp chính sách không? |
| Cache headers | Response có thể đang được cache theo policy nào? |

Nếu index trả link tarball tới hostname bên ngoài Nexus, cần tìm hiểu lý do và chính sách tổ chức. Có thể server đang công bố upstream URL hoặc redirect; không giả định mọi tarball download đều đi qua proxy cache chỉ vì metadata page được đọc từ Nexus.

### 6.3. Kiểm tra distribution URL riêng

Sau khi lấy link từ project page, tải đúng wheel/sdist vào thư mục thử:

~~~bash
python -m pip download --no-deps --dest ./downloads \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Lệnh minh họa chỉ định một index duy nhất và không resolve dependencies. Nếu package private, cung cấp credential bằng pip configuration/secret store tương ứng, không ghi secret vào command line.

Sau khi tải, xem tên file, dung lượng và checksum; không chạy hoặc cài file chưa được xác minh.

## 7. Đọc metadata wheel và kiểm tra hash

### 7.1. Tính SHA-256

Trên Linux:

~~~bash
sha256sum downloads/company_auth_client-2.4.0-py3-none-any.whl
~~~

Trên PowerShell:

~~~powershell
Get-FileHash .\downloads\company_auth_client-2.4.0-py3-none-any.whl -Algorithm SHA256
~~~

So kết quả với hash từ index, lockfile hoặc artifact build đã được ký/ghi nhận. Hash trong index giúp phát hiện file tải về không khớp metadata, nhưng nếu metadata và file cùng bị thay bởi một nguồn không đáng tin, hash đơn lẻ không chứng minh publisher.

### 7.2. Xem wheel metadata mà không cài package

Python có thể đọc metadata trong wheel bằng thư viện chuẩn:

~~~python
from email.parser import BytesParser
from email.policy import default
from zipfile import ZipFile
from pathlib import Path

wheel_path = Path("downloads/company_auth_client-2.4.0-py3-none-any.whl")

with ZipFile(wheel_path) as archive:
    metadata_paths = [
        name for name in archive.namelist()
        if name.endswith(".dist-info/METADATA")
    ]
    if len(metadata_paths) != 1:
        raise ValueError(f"Expected one METADATA file, found {metadata_paths}")

    metadata_bytes = archive.read(metadata_paths[0])
    metadata = BytesParser(policy=default).parsebytes(metadata_bytes)

print("Name:", metadata.get("Name"))
print("Version:", metadata.get("Version"))
print("Requires-Python:", metadata.get("Requires-Python"))
print("Requires-Dist:")
for requirement in metadata.get_all("Requires-Dist", []):
    print(" -", requirement)
~~~

Đoạn code chỉ đọc METADATA, không import hay cài package. Với package không tin cậy, tiếp tục xử lý trong môi trường cách ly và không thực thi setup/build backend nếu chưa review. Wheel ZIP cũng cần được kiểm tra file path/record theo chuẩn và bằng công cụ phù hợp khi audit sâu.

### 7.3. So metadata với artifact CI đã build

Một pipeline publish an toàn nên lưu dữ liệu tham chiếu:

~~~text
Project: company-auth-client
Version: 2.4.0
Commit: <commit-id>
Pipeline: <pipeline-run-id>
Distribution: company_auth_client-2.4.0-py3-none-any.whl
SHA-256: <sha256>
Python build version: <version>
Build backend: <backend-and-version>
Requires-Python: >=3.9
~~~

Các chuỗi trong dấu ngoặc nhọn là placeholder. Sau publish, tải lại artifact qua endpoint Nexus và so hash với file build trước upload. Nếu khác byte, dừng phát hành/triển khai và điều tra.

## 8. pip chọn index thế nào và vì sao extra-index-url nguy hiểm?

### 8.1. index-url chỉ định index chính

Một cấu hình đơn giản:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Đây là lựa chọn dễ kiểm soát khi Nexus group đã được thiết kế để chứa mọi nguồn được duyệt cho workload. Client truy vấn một index chính; Nexus chịu trách nhiệm proxy và grouping phía server.

### 8.2. extra-index-url không phải fallback tin cậy theo thứ tự

Một cấu hình dễ gây hiểu nhầm:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  company-auth-client
~~~

Nhiều người nghĩ pip sẽ ưu tiên index nội bộ rồi chỉ dùng PyPI khi nội bộ không có package. Cách hiểu này không an toàn. pip có thể xét các candidate từ tất cả index được cấu hình và chọn candidate phù hợp theo version, không coi index chính là nguồn có thẩm quyền tuyệt đối. Một project cùng tên trên public index với version cao hơn có thể được chọn.

Đây là tình huống dependency confusion. Tài liệu pip cảnh báo rằng sử dụng extra-index-url cho package private có thể tạo lỗ hổng do package công khai cùng tên. Không dùng việc đặt index nội bộ trước làm bảo đảm namespace.

### 8.3. Thiết kế an toàn hơn

Ưu tiên:

1. Dùng một Nexus group có membership/upstream đã được duyệt cho workload.
2. Nếu cần tách trust domain, dùng index URL riêng và cấu hình scope/workload rõ; không thêm public index làm extra chỉ để dự phòng.
3. Chỉ publish tên package nội bộ dưới namespace đã đăng ký và có ownership.
4. Pin version và xác minh hash/lockfile.
5. Kiểm tra log để xác định nguồn thực sự được hỏi và file thực sự được tải.

Với pip, không có cơ chế scope theo tên giống npm scope áp dụng mặc định cho mọi project name. Vì vậy, tách endpoint theo environment/project trust domain và dùng index duy nhất thường dễ kiểm soát hơn.

### 8.4. Không lẫn index-url với find-links

pip còn hỗ trợ find-links để đọc wheel/sdist từ directory hoặc trang HTML liệt kê file. Đây là một nguồn candidate khác, không phải Nexus package index theo cùng cách. Nếu cấu hình đồng thời, nó cũng có thể ảnh hưởng candidate được chọn. Audit cả pip config, environment variables, requirements file và command line, không chỉ nhìn pip.conf.

## 9. Cấu hình pip: ưu tiên một endpoint Nexus đã được duyệt

### 9.1. Cấu hình theo project/CI

Một requirements file không nên chứa secret. URL đọc có thể được cấu hình trong môi trường CI hoặc file pip config phù hợp.

Ví dụ lệnh:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  -r requirements.txt
~~~

Trong file requirements, pin dependency:

~~~text
company-auth-client==2.4.0
requests==2.32.3
~~~

Đây là version minh họa. Version được chọn phải được xác minh trong repository, tương thích runtime và review theo policy cập nhật.

### 9.2. pip config

Có thể xem cấu hình hiệu lực:

~~~bash
python -m pip config debug
python -m pip config list
~~~

Các nguồn cấu hình pip có thể gồm global, user, site/virtual environment, environment variables và command line; mức ưu tiên của từng nguồn cần đối chiếu tài liệu pip cho phiên bản sử dụng. Vì vậy, một URL trong file config không nhất thiết là giá trị cuối cùng.

Khi audit, ghi nhận đã lọc secret:

- PIP_INDEX_URL
- PIP_EXTRA_INDEX_URL
- PIP_FIND_LINKS
- Các file pip.conf hoặc pip.ini
- Các dòng index trong requirements file
- Script wrapper, action hoặc Dockerfile có thêm option pip

Nếu URL chứa credential, không xuất nguyên giá trị ra log/báo cáo. Hãy loại userinfo/token trước khi chia sẻ.

### 9.3. Cấu hình xác thực cho private Nexus

Nexus có thể yêu cầu authentication để đọc PyPI group. Cơ chế xác thực pip phụ thuộc cấu hình Nexus, reverse proxy và cách pip xử lý credentials. Một số triển khai dùng HTTP Basic credentials trong URL, keyring hoặc cơ chế token được hỗ trợ.

Không hardcode password trong requirements.txt, Dockerfile hoặc Git. Ưu tiên credential store/keyring hoặc secret injection của CI. Nếu phải sử dụng URL chứa userinfo theo cơ chế được hỗ trợ, tạo nó khi chạy từ secret store, hạn chế log/process visibility và không ghi vào build artifact.

Tách identity:

| Identity | Quyền |
| --- | --- |
| pip consumer | Read group được duyệt |
| Twine publisher | Upload đúng PyPI hosted |
| Nexus operator | Quản trị repository, connector và quyền |
| Nexus proxy upstream | Read remote package index khi upstream yêu cầu auth |

## 10. Publish package bằng Twine vào hosted

### 10.1. Build distribution

Project Python có thể dùng build frontend:

~~~bash
python -m build
~~~

Kết quả thường nằm trong thư mục dist:

~~~text
dist/
  company_auth_client-2.4.0-py3-none-any.whl
  company_auth_client-2.4.0.tar.gz
~~~

Kiểm tra trước upload:

~~~bash
python -m twine check dist/*
~~~

Lệnh kiểm tra metadata/rendering cơ bản của distribution; nó không audit code hoặc xác minh publisher. Hãy kiểm tra metadata, file list, hash và test trước khi publish.

### 10.2. Cấu hình Twine repository

Có thể cấu hình repository trong file .pypirc được quản lý an toàn hoặc dùng CLI argument/secret injection phù hợp:

~~~ini
[distutils]
index-servers =
    nexus

[nexus]
repository = https://nexus.example.internal/repository/pypi-hosted/
username = __token__
password = <secret-injected-at-runtime>
~~~

Đây là khung cấu hình minh họa. Username/token format và hỗ trợ token phụ thuộc Nexus authentication setup. Không commit password thật vào .pypirc; file có secret phải được bảo vệ và đặt ngoài source control.

Publish:

~~~bash
python -m twine upload --repository nexus dist/*
~~~

Twine upload cần endpoint upload PyPI hosted, không phải /simple/ endpoint đọc và không phải group. URL upload chính xác phải lấy từ cấu hình PyPI repository của bản Nexus đang dùng.

### 10.3. Xác minh sau publish

Sau upload:

1. Mở hosted repository trong Nexus và xác nhận project/version/assets.
2. GET project page qua hosted Simple API nếu được hỗ trợ.
3. GET project page qua group consumer.
4. Tải lại wheel/sdist qua group.
5. Tính SHA-256 và so với file trong dist trước publish.
6. Đọc METADATA trong wheel, xác nhận Name, Version, Requires-Python, Requires-Dist.
7. Chạy cài đặt trong virtual environment dùng index URL Nexus.
8. Ghi commit, pipeline ID, checksum và repository owner.

Một lệnh đọc thử:

~~~bash
python -m pip index versions company-auth-client \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/
~~~

pip index là lệnh inspect index có ở phiên bản pip tương ứng; nếu phiên bản pip của tổ chức không có subcommand/option này, dùng GET Simple API hoặc lệnh download/install có kiểm soát. Không coi output version list là bằng chứng file tarball đã được xác minh.

## 11. Locking, hashes và reproducible installation

### 11.1. Pin version chưa đủ đảm bảo byte

Requirements:

~~~text
company-auth-client==2.4.0
~~~

khóa version nhưng chưa tự chứng minh cùng một byte sẽ được cài từ mọi nguồn. Nếu cùng project/version bị thay nội dung hoặc được phân phối từ index khác, pin version một mình không phát hiện nguồn sai.

### 11.2. pip hash-checking mode

Requirements có hash:

~~~text
company-auth-client==2.4.0 \
    --hash=sha256:<approved-wheel-sha256>
~~~

Chạy:

~~~bash
python -m pip install --require-hashes \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  -r requirements.txt
~~~

Giá trị hash trên là placeholder, cần thay bằng SHA-256 thật đã phê duyệt. Với hash-checking mode, tất cả requirement liên quan phải được pin và có hash theo quy tắc pip. Nếu có nhiều file hợp lệ cho platform/Python, cần liệt kê các hash được duyệt tương ứng.

Hash xác nhận byte tải về khớp danh sách đã commit. Nó không xác nhận ai tạo file; hash phải được lấy từ artifact/provenance đáng tin cậy và review độc lập, không lấy từ một index đang bị nghi ngờ rồi coi đó là root of trust.

### 11.3. Lockfile và công cụ quản lý môi trường

Các công cụ như pip-tools, Poetry, uv hoặc PDM có mô hình lockfile và index config riêng. Hãy chọn một cơ chế thống nhất và review:

- Nguồn/index URL được khai báo.
- Tên/version của package.
- Hash artifact.
- Marker/platform/Python constraints.
- Transitive dependencies.
- Tác động khi đổi registry URL hoặc mirror.

Không giả định mọi lockfile Python có thể được thay URL bằng thao tác search/replace đơn giản. Một số lockfile ghi source/index identity hoặc file URL; cập nhật bằng workflow của công cụ tương ứng rồi xác minh trong clean environment.

## 12. Dependency confusion: cách tấn công và điều kiện phát sinh

### 12.1. Kịch bản minh họa

Một công ty dùng package nội bộ:

~~~text
acme-identity-sdk==3.2.0
~~~

CI trước đây lấy package từ Nexus internal. Sau đó build được thay đổi để dùng:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  acme-identity-sdk
~~~

Một bên ngoài có thể đăng ký tên project giống hoặc phù hợp với normalize name trên public index, rồi phát hành version cao hơn. pip xét các candidate từ nhiều nguồn và có thể chọn bản không được tổ chức sở hữu.

Điều kiện làm rủi ro tăng:

- Tên package nội bộ không được đăng ký/giữ chỗ trên public index.
- pip tìm đồng thời index nội bộ và public.
- Không pin version hoặc không khóa hash.
- Consumer chạy với quyền cao hoặc build có secret.
- Metadata package công khai kéo dependency hoặc code có hành vi ngoài mong muốn.
- Không có source policy, provenance và review.

### 12.2. Dấu hiệu nhận biết

- Candidate version cao bất ngờ xuất hiện.
- Simple API link trỏ host không phải Nexus.
- pip -vv cho thấy truy vấn nhiều index hoặc tải từ host ngoài.
- METADATA Name/version/dependency khác với package đã phê duyệt.
- Hash không trùng artifact build nội bộ.
- CI install package mới sau khi thêm extra-index-url.
- Một project name bị viết khác cách nhưng normalize thành tên nội bộ.

### 12.3. Phương án giảm thiểu

1. Không dùng public extra-index-url như fallback cho package private.
2. Dùng Nexus group hoặc index URL đã được thiết kế để chứa nguồn đã duyệt.
3. Quản trị namespace/project ownership và package name normalization.
4. Pin dependency version và sử dụng hash-checking mode/lockfile.
5. Kiểm tra Simple API links, tarball host và metadata trong CI.
6. Giới hạn quyền runner và không cấp secret production cho bước cài dependency không tin cậy.
7. Lưu log nguồn download, artifact hash và build provenance.
8. Giám sát việc thêm/chỉnh PIP_EXTRA_INDEX_URL, --extra-index-url và --find-links.

Một proxy nội bộ vẫn có thể phục vụ package độc hại nếu upstream được chọn sai hoặc đã bị xâm nhập. Nexus là lớp kiểm soát phân phối, không thay thế việc phê duyệt nguồn và kiểm tra artifact.

## 13. Troubleshooting metadata và nguồn package

| Triệu chứng | Nguyên nhân cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| pip báo No matching distribution found | Project page thiếu file tương thích, sai index URL hoặc Requires-Python | Simple API response, pip version, interpreter tags |
| Project page có nhưng tải wheel 404 | Link URL sai, cache/asset thiếu, redirect lỗi | href, GET file và Nexus log |
| pip chọn version lạ | Nhiều index, version cao hơn, extra-index-url | pip -vv, config debug và project pages |
| Cùng version nhưng hash khác | Collision, redeploy, source khác hoặc cache cũ | SHA-256 từ hosted/proxy/group/client |
| Wheel Name/Version không khớp filename | Distribution metadata sai hoặc package build lỗi | METADATA và filename |
| Requires-Python không phù hợp | Package index có candidate nhưng runtime bị loại | Requires-Python và Python version |
| Dependency graph thay đổi | Requires-Dist khác hoặc candidate metadata khác | METADATA, pip dependency tree và lockfile |
| Nexus proxy không thấy package mới | Remote cache/negative cache hoặc metadata stale | Proxy status/cache policy và upstream response |
| Simple API hoạt động nhưng install thất bại | Tarball URL, TLS, auth, platform wheel hoặc build backend | GET tarball, logs, tags và build dependencies |
| 401 | Nexus read credentials hoặc upstream credentials | Phân biệt client→Nexus và Nexus→upstream |
| 403 | RBAC/ACL hoặc policy từ chối | Account, privilege, repository |
| 404 cho package nội bộ | Group thiếu hosted member, tên normalize sai hoặc version không tồn tại | Browse hosted/group project page |
| Download đi ra public host | Link metadata/extra index/config hoặc redirect | pip -vv và URL file |
| Cache hit cài được, cache miss thất bại | Proxy upstream, auth, DNS/TLS/rate limit | Thử file chưa cache và log outbound |
| --require-hashes báo mismatch | File khác hash đã duyệt hoặc sai candidate | Hash, URL, lockfile/requirements |

### 13.1. Thu thập pip resolver log

Trong môi trường test:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Verbose output giúp nhìn candidate, URL và quyết định resolver. Nó có thể chứa hostname, username hoặc thông tin nhạy cảm tùy cấu hình. Trước khi chia sẻ log, loại bỏ token, password, userinfo URL và dữ liệu nội bộ cần bảo vệ.

Kết hợp Nexus request/access logs ở cùng thời điểm để xác định:

- Client hỏi group hay trực tiếp hosted/proxy?
- Group gọi member nào?
- Có proxy cache miss và request upstream không?
- Tarball được tải từ Nexus hay host khác?
- Response là 200, 401, 403, 404, 429 hay 5xx?
- Có redirect từ metadata URL sang domain khác không?

### 13.2. Không dùng pip cache để kết luận nguồn

pip có HTTP cache và wheel cache. Một install chạy nhanh hoặc không có request Nexus mới có thể là kết quả cache client. Để xác minh routing, dùng virtual environment và cache directory riêng trong lab hoặc runner sạch; ghi rõ trạng thái cache.

~~~bash
python -m pip install \
  --cache-dir ./.pip-cache-lab \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Không xóa cache của runner dùng chung hoặc máy developer đang có công việc khác chỉ để thử. Cache mới giúp quan sát request, nhưng vẫn cần phân biệt cache của Nexus proxy.

## 14. CI/CD: kiểm tra nguồn trước khi chạy code package

Cài package có thể thực hiện build backend hoặc tạo entry point. Không nên cài dependency từ nguồn không được duyệt trong job có quyền cao.

~~~mermaid
flowchart TD
  A["Checkout code đã review"] --> B["Load pip/Nexus config và secret read-only"]
  B --> C["Kiểm tra index URL và pip configuration"]
  C --> D["Resolve từ Nexus group được duyệt"]
  D --> E["Verify lockfile và hashes"]
  E --> F["Download/build/install trong isolated environment"]
  F --> G["Test, scan và kiểm tra metadata"]
  G --> H{"Quality gate đạt?"}
  H -->|"Không"| X["Dừng; lưu log đã lọc secret"]
  H -->|"Có"| I["Build distribution"]
  I --> J["Twine upload vào PyPI hosted"]
  J --> K["Tải lại qua Nexus và so SHA-256"]
  K --> L["Ghi provenance, version và pipeline ID"]
~~~

### 14.1. Các kiểm tra trước khi install

- index-url là endpoint Nexus đã duyệt.
- extra-index-url và find-links không thêm nguồn chưa phê duyệt.
- Package private không có fallback công khai.
- Lockfile/requirements pin version và hash phù hợp.
- pip version và Python version được kiểm soát.
- CI token chỉ read group trong bước install.
- Build/test chạy trong environment cô lập và không nạp secret production cho source không tin cậy.

### 14.2. Publisher và consumer dùng credential khác nhau

| Pipeline | Endpoint | Credential |
| --- | --- | --- |
| Consumer install | pypi-group Simple API | Read-only |
| Publisher upload | pypi-hosted upload endpoint | Publish-only |
| Nexus proxy | PyPI upstream | Remote read credential nếu upstream yêu cầu |

Không cấp token publish cho job chạy pull request từ fork hoặc code chưa review. Không để .pypirc, pip config hoặc environment dump làm lộ secret.

### 14.3. Kiểm tra sau publish

Sau Twine upload:

1. Kiểm tra project page tại hosted và group.
2. Download distribution qua group trong môi trường test.
3. So SHA-256 với file trước upload.
4. Đọc metadata wheel và xác nhận Name/Version/Requires-Python/Requires-Dist.
5. Chạy hash-checked install.
6. Lưu repository, URL, version, hash, commit và pipeline run.

Nếu hash khác, dừng rollout. Không tiếp tục chỉ vì pip vẫn cài được.

## 15. Bài thực hành: phát hiện nhầm nguồn package Python

### 15.1. Bối cảnh lab

Nexus lab có:

~~~text
pypi-hosted  : PyPI / hosted
pypi-proxy   : PyPI / proxy
pypi-group   : PyPI / group gồm hosted và proxy
~~~

Đã có package nội bộ được publish:

~~~text
company-auth-client==2.4.0
~~~

Người hướng dẫn chuẩn bị artifact test khác nội dung cùng project name trong một registry lab riêng hoặc project giả lập trên index thử nghiệm. Không tạo package giả mạo trên PyPI công khai và không sử dụng credentials production.

### 15.2. Phần A — Kiểm tra cấu hình index

1. Chạy python -m pip config debug và ghi các file cấu hình được đọc.
2. Kiểm tra environment PIP_INDEX_URL, PIP_EXTRA_INDEX_URL, PIP_FIND_LINKS.
3. Ghi URL Simple API chính xác mà project sử dụng.
4. Tìm các --index-url và --extra-index-url trong requirements, Dockerfile, script CI và command wrapper.
5. Xác nhận pip version và Python interpreter của runner.

### 15.3. Phần B — Đọc metadata trực tiếp

1. GET project page company-auth-client qua pypi-hosted.
2. GET cùng project page qua pypi-proxy nếu có quyền và package tồn tại upstream.
3. GET qua pypi-group.
4. Ghi Content-Type, filename, URL, hash, Requires-Python và yanked attribute nếu có.
5. Download wheel/sdist đại diện từ từng nguồn.
6. Tính SHA-256 và đọc METADATA bên trong wheel.
7. So sánh metadata index với distribution metadata.

### 15.4. Phần C — Mô phỏng rủi ro extra index

Trong registry lab riêng, tạo tình huống hai index cung cấp project cùng normalize name với version/candidate khác nhau. Thử:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://packages.lab.example/simple/ \
  company-auth-client
~~~

Quan sát tất cả candidate và URL file. Không suy luận rằng pip ưu tiên index đầu tiên. Sau đó thử chỉ một index Nexus đã duyệt:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  company-auth-client==2.4.0
~~~

Ghi khác biệt version/file được chọn và giải thích tại sao dùng extra index không phải ranh giới tin cậy.

### 15.5. Phần D — Hash-checking

1. Lấy wheel được phê duyệt từ build artifact đã biết nguồn.
2. Tính SHA-256 độc lập.
3. Tạo requirements có version và hash cụ thể.
4. Chạy pip install --require-hashes qua Nexus endpoint.
5. Thử một file lab khác byte để chứng minh mismatch bị phát hiện.
6. Lưu log đã xóa secret và checksum.

### 15.6. Phiếu bằng chứng

| Trường | Giá trị cần ghi |
| --- | --- |
| Python/pip version | Phiên bản từ runner |
| Nexus repository | Hosted/proxy/group |
| Simple index URL | URL thực tế đã dùng |
| Project normalized name | Tên sau normalize |
| Project/version | Tọa độ package |
| Distribution filename | Wheel/sdist |
| Metadata URL host | Nexus hay upstream khác |
| Requires-Python | Giá trị từ index và distribution |
| Requires-Dist | Dependencies trong METADATA |
| Index hash | Hash được Simple API công bố |
| Download SHA-256 | Hash tự tính |
| Lock/requirements hash | Hash được phê duyệt |
| pip resolver log | Candidate và source (đã lọc secret) |
| Nexus log | Member/cache/upstream evidence |
| Result | Source đúng hay có collision |
| Remediation | Tách index/group, pin version/hash, sửa config |

### 15.7. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Phân biệt hosted/proxy/group | Endpoint publish và Simple API được ghi rõ |
| Đọc Simple API | Xem được project page HTML/JSON phù hợp |
| Normalize tên | Nhận diện các cách viết cùng project name |
| Kiểm tra file metadata | Filename, URL, hash, Requires-Python/yanked |
| Kiểm tra wheel metadata | Name, Version, Requires-Dist |
| Xác minh byte | SHA-256 từ artifact và file tải khớp |
| Tránh extra-index confusion | Chỉ dùng endpoint/index đã được duyệt cho package private |
| pip config được audit | File, env, command line và find-links |
| Credential đúng quyền | Consumer read-only, publisher upload-only |
| CI an toàn | Không cấp secret production cho code không tin cậy |
| Sau publish có đối chiếu | Tải lại qua Nexus và so checksum |
| Có quy trình xử lý collision | Owner, source of truth, version mới và rollout |

## 16. Câu hỏi tự đánh giá

1. Simple Repository API cung cấp thông tin gì để pip tìm distribution?
2. PEP 503 normalize tên project theo mục đích gì và vì sao điều này ảnh hưởng package ownership?
3. PEP 691 khác HTML Simple API ở điểm nào?
4. Filename wheel có chứng minh publisher hoặc nội dung đáng tin không?
5. Vì sao cần kiểm tra cả Simple API metadata và METADATA bên trong wheel?
6. Requires-Python ảnh hưởng candidate selection thế nào?
7. Tại sao extra-index-url có thể gây dependency confusion khi package private trùng tên với package public?
8. Đặt Nexus ở index-url đầu tiên có đảm bảo pip luôn chọn candidate từ Nexus không?
9. Hash-checking mode chứng minh điều gì và không chứng minh điều gì?
10. Vì sao pip config debug cần rà soát cả environment variables, requirements và find-links?
11. Nếu project page được phục vụ từ Nexus nhưng href tarball trỏ ra host ngoài, cần kiểm tra gì?
12. Sau khi publish wheel vào hosted, cần đối chiếu những gì qua group trước khi phát hành ứng dụng?

**Tiêu chí hoàn thành:** người học đọc và giải thích được Simple API metadata, kiểm tra filename và metadata wheel/sdist, xác định nguồn phân phối và checksum, cấu hình pip chỉ dùng index được duyệt, nhận diện rủi ro extra-index-url/dependency confusion và chứng minh bằng log cùng hash rằng CI đã cài đúng package từ Nexus.
