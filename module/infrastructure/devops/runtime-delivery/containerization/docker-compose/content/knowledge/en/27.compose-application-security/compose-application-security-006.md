# Quản lý bí mật ngoài mã nguồn và kiểm soát quyền đọc tệp trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Bảo mật ứng dụng Compose  
> **Bài học:** Quản lý bí mật ngoài mã nguồn và kiểm soát quyền đọc tệp

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện secret như mật khẩu database, API token, private key và chứng chỉ, phân biệt chúng với cấu hình không nhạy cảm.
2. Giữ secret **ngoài mã nguồn, image, Dockerfile, file Compose được commit và build context**, thay vì chỉ che một giá trị bằng tên biến môi trường.
3. Khai báo `secrets` ở cấp Compose project và cấp quyền cho từng service bằng `services.<name>.secrets`; hiểu mount mặc định tại `/run/secrets/<name>`.
4. Phân biệt biến môi trường chứa **giá trị bí mật** với biến môi trường chỉ chứa **đường dẫn tới file**, ví dụ `POSTGRES_PASSWORD_FILE`.
5. Giải thích ảnh hưởng của quyền host directory/file, UID/GID trong container, Docker daemon, SELinux/ACL và cách triển khai file-backed secret của Docker Compose local.
6. Hiểu giới hạn của `uid`, `gid` và `mode` khi nguồn secret là file local: đừng coi long syntax là cam kết mọi runtime sẽ sửa owner/mode thực tế.
7. Thiết kế một stack API + PostgreSQL có secret riêng cho từng service, network, volume, healthcheck, user non-root, root filesystem read-only và các smoke tests được/không được cấp token.
8. Xác minh ai **có quyền đọc file secret** mà không in chính nội dung bí mật; phân biệt quyền đọc file với khả năng gọi endpoint được authentication bảo vệ.
9. Xây quy trình tạo secret local, cấp secret tạm trong CI, xoay vòng/revoke, xử lý secret từng bị commit và dọn dữ liệu an toàn.
10. Biết khi nào cần secret manager chuyên dụng, TLS, phân quyền Docker daemon và các kiểm soát ngoài phạm vi Compose.

## 1. Vì sao secret không nên nằm cùng mã nguồn?

Xem một file Compose sai về bảo mật:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: super-secret-password
~~~

Người đọc repository, artifact hoặc cấu hình có thể thấy mật khẩu. Một số lệnh quan sát container cũng có thể hiển thị môi trường tiến trình. Khi giá trị đã bị commit, xóa khỏi phiên bản hiện tại **không xóa khỏi Git history hoặc các bản sao đã được chia sẻ**.

Vấn đề tương tự xuất hiện khi:

- Đặt token trong `Dockerfile` bằng `ENV API_TOKEN=...` hoặc `ARG` không được kiểm soát.
- Copy `.env`/`secrets/` vào image qua `COPY . .`.
- Ghi secret trong log, traceback, shell history, command-line arguments hoặc test output.
- Đưa secret vào một file Compose override rồi commit.
- Lưu file secret trong thư mục đồng bộ/tải lên CI artifact công khai.
- Cấp cùng secret cho mọi service “cho tiện”, dù chỉ một service thực sự cần nó.

**Nguyên tắc:** Secret phải được cung cấp **tại runtime**, ở một nguồn có quyền truy cập và vòng đời được quản lý, rồi **chỉ cấp cho service cần dùng**. Đưa secret ra khỏi mã nguồn là bước đầu; quyền đọc, cách phân phối, rotation và audit mới hoàn chỉnh chuỗi bảo vệ.

### Một luồng an toàn hơn trong lab

~~~mermaid
flowchart LR
    HOST["Thư mục private ngoài repo<br/>secret files"] -->|"Compose secret source"| API["api<br/>được cấp api_token"]
    HOST -->|"Compose secret source"| DB["db<br/>được cấp db_password"]
    UNTRUST["unauth-smoke<br/>không có secret"] -->|"HTTP không token"| API
    AUTH["auth-smoke<br/>chỉ có api_token"] -->|"HTTP + token"| API
    SQL["db-smoke<br/>chỉ có db_password"] -->|"SQL auth"| DB
    DB --> DATA[("pg_data named volume")]
~~~

Luồng này tách **người giữ nguồn secret trên host**, **service được mount secret** và **quyền dùng secret ở cấp ứng dụng**.

## 2. Phân loại: bí mật nào cần bảo vệ?

| Dữ liệu | Secret? | Cách xử lý cơ bản |
| --- | --- | --- |
| `DB_HOST=db` | Thường không | `environment` bình thường |
| `DB_PORT=5432` | Thường không | `environment` bình thường |
| `LOG_LEVEL=info` | Thường không | `environment` bình thường |
| `POSTGRES_PASSWORD` có giá trị mật khẩu | **Có** | Không hardcode vào YAML; dùng file secret/secret manager |
| API bearer token | **Có** | Mount file, hạn chế service, xác thực ở ứng dụng |
| Private key TLS | **Có** | Secret store, giới hạn quyền, rotation, bảo vệ khỏi log |
| Public certificate | Không nhất thiết bí mật | Có thể dùng `configs` hoặc file mount |
| Client certificate và private key | Private key **có** | Cấp quyền tách biệt, xác thực mTLS |
| DSN chứa cả username/password | **Có** | Không log hoặc đưa vào Build ARG |
| Salt công khai / tên database | Tùy thiết kế | Không đánh đồng mọi cấu hình với secret |

Một secret còn có **phạm vi sử dụng**: DB password dành cho ứng dụng truy cập DB; API token dành cho HTTP auth; registry token dành cho pull image. Không nên dùng lại cùng một giá trị cho ba vai trò.

### 2.1. Mục tiêu bảo vệ

Các mục tiêu khác nhau cần biện pháp khác nhau:

1. **Confidentiality:** chỉ các đối tượng được phép biết giá trị.
2. **Integrity:** file không bị sửa ngoài quy trình.
3. **Availability:** service có thể đọc được secret hợp lệ khi khởi động/rotation.
4. **Auditability:** biết ai cấp, ai đọc qua quyền hệ thống và khi nào rotation.
5. **Revocation:** có thể vô hiệu hóa secret khi hết hạn hoặc bị lộ.

Chỉ `chmod` một file không tự cung cấp tất cả mục tiêu. Ngược lại, dùng `secrets` trong YAML mà file nguồn trên host bị đọc bởi mọi user cũng không phải bảo vệ hoàn chỉnh.

## 3. Đưa secret ra khỏi source tree và build context

### 3.1. Cấu trúc đề xuất

~~~text
workspace/
├── compose-security-lab/                # repository/project
│   ├── compose.yaml
│   ├── .gitignore
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   └── app.py
│   └── docs-or-tests/
└── compose-security-private/            # không thuộc source tree/repository
    ├── db_password.txt
    └── api_token.txt
~~~

Với cách này:

- Project Compose và source code ở `compose-security-lab/`.
- Secret source files nằm **trong thư mục sibling bên ngoài repository**.
- Dockerfile của API chỉ copy đúng code cần thiết; build context không chứa secret.
- File Compose chỉ tham chiếu **đường dẫn file**, không chứa giá trị.
- Trong CI, thư mục private có thể được tạo tạm từ hệ thống quản lý secrets và xóa theo policy của runner.

### 3.2. `.gitignore` không đủ nếu secret đã vào Git

Tệp `.gitignore` của project vẫn nên có:

~~~gitignore
.env
.env.*
secrets/
*.pem
*.key
__pycache__/
*.pyc
~~~

Nhưng cần nhớ:

- `.gitignore` chỉ giúp Git tránh theo dõi những file **chưa được track** và khớp pattern.
- Nếu secret đã được commit, việc thêm `.gitignore` **không xóa lịch sử**.
- Nếu file secret nằm ngoài repository ngay từ đầu, nguy cơ vô tình commit giảm thêm một lớp.
- Không dùng pattern bỏ qua quá rộng đến mức giấu mọi file `.env.example` hữu ích; có thể dùng quy tắc ngoại lệ có chủ đích nếu dự án cần.

Kiểm tra file đã bị Git track không:

~~~bash
git ls-files
~~~

Đây là lệnh minh họa thao tác trên repository của bạn; bài viết này không yêu cầu đọc thêm file nào khác trong module. Nếu phát hiện secret đã bị commit, phải coi giá trị có khả năng bị lộ và **rotate/revoke**, không chỉ xóa dòng.

### 3.3. `.dockerignore` bảo vệ build context ở phạm vi riêng

Với `build.context: ./api`, tệp `api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
*.pem
*.key
__pycache__/
*.pyc
~~~

Điều này giúp giảm nguy cơ gửi file ngoài ý muốn vào builder, nhưng **không thay quy tắc source-code hygiene**:

- Không đưa secret vào `Dockerfile ENV`.
- Không echo token trong `RUN` rồi mong layer sẽ sạch.
- Không dùng `COPY . .` nếu build context đã chứa nhiều thứ không cần.
- Không coi `.dockerignore` là giải pháp đủ cho file bí mật nằm bên ngoài build context nhưng được script build chủ động đọc.

Khi một quá trình **build** thật sự cần token, dùng cơ chế build secret của BuildKit và chính sách của builder, không tái sử dụng bừa runtime `secrets` hoặc `ARG` chứa token.

## 4. Secret trong Compose: khai báo nguồn và cấp cho service

### 4.1. Hai tầng khai báo

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

**Tầng project:**

~~~yaml
secrets:
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

Khai báo nguồn tên `db_password` để Compose biết secret đến từ đâu.

**Tầng service:**

~~~yaml
services:
  db:
    secrets:
      - db_password
~~~

Cho phép **service `db`** nhận mount secret đó. Service không liệt kê secret không mặc nhiên được mount file này.

### 4.2. Mount mặc định

Với cách khai báo ngắn thông thường, secret có mặt **bên trong service container** tại:

~~~text
/run/secrets/db_password
~~~

Một ứng dụng muốn đọc secret cần hỗ trợ đọc **nội dung file**, thường bằng một biến cấu hình trỏ tới đường dẫn.

Ví dụ Docker Official Image PostgreSQL hỗ trợ:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

`POSTGRES_PASSWORD_FILE` chứa **đường dẫn**. Mật khẩu thực sự nằm trong file secret; không phải trong giá trị biến này.

### 4.3. “Có tên secret ở top-level” chưa cấp quyền cho mọi service

~~~yaml
secrets:
  api_token:
    file: ../compose-security-private/api_token.txt
  db_password:
    file: ../compose-security-private/db_password.txt

services:
  api:
    secrets:
      - api_token

  db:
    secrets:
      - db_password

  probe:
    image: python:3.12-alpine
~~~

Ở đây `probe` không được khai báo `secrets` nên **không có mount được Compose cấp từ hai secret**.

Đừng thêm:

~~~yaml
x-all-secrets: &all-secrets
  secrets:
    - api_token
    - db_password
~~~

vào mọi service chỉ để giảm vài dòng YAML. Điều đó phá **least privilege** dù file source vẫn nằm ngoài repo.

### 4.4. Secret file không phải secret manager tự động

File-backed secrets của Docker Compose local có các giới hạn:

- Nội dung file nằm **trên host/runner**, không tự được mã hóa at rest.
- Docker daemon, người có quyền Docker và tiến trình đủ quyền trong container được cấp secret có thể có khả năng truy cập.
- Thay file source **không bảo đảm** ứng dụng đang chạy sẽ reload giá trị ngay.
- Compose local không tự giải quyết secret issuance, expiration, approvals, auditing và rotation như một secret manager chuyên dụng.
- Các platform/Compose implementations có khác biệt về cách mount, owner, permissions và lifecycle.

**Không nói “dùng `secrets` là đã mã hóa và bảo vệ khỏi admin của máy”.** Đây là cơ chế phân phối file cho service, không phải một cơ sở bảo mật tuyệt đối.

## 5. Biến môi trường: giá trị nhạy cảm hay chỉ là đường dẫn?

### 5.1. Mẫu rủi ro

~~~yaml
services:
  api:
    environment:
      API_TOKEN: "demo-secret-value"
~~~

Ngay cả khi giá trị được nội suy:

~~~yaml
environment:
  API_TOKEN: "${API_TOKEN:?API_TOKEN required}"
~~~

thì **giá trị sau nội suy** vẫn trở thành biến môi trường của container, có thể xuất hiện trong metadata/runtime inspection hoặc bị ứng dụng in ra nếu log sai.

Nội suy biến tránh hardcode giá trị trong file Compose nhưng **không biến environment thành nơi lưu secret an toàn**.

### 5.2. Mẫu file path

~~~yaml
services:
  api:
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
~~~

Chỉ đường dẫn không nhạy cảm xuất hiện trong `environment`; app mở file và đọc giá trị lúc cần.

Tuy nhiên, sau khi đọc secret vào RAM, ứng dụng vẫn phải:

- Không đưa giá trị ra log hoặc exception.
- Không serialize vào HTTP response, metrics, debug endpoint.
- Không vô tình chia sẻ secret cho thread/process khác.
- Có cách reload/restart khi rotation.
- Dùng so sánh token an toàn như `hmac.compare_digest` đối với secret token có hình thức phù hợp, và vẫn kiểm soát brute-force/rate limiting.

### 5.3. `.env` và `env_file` không phải secret manager

- `.env`/`--env-file` thường cung cấp giá trị cho **Compose interpolation**.
- `env_file` trong service đưa các biến vào **container environment**.
- Các file này có thể bị commit, được backup, in ra hoặc bị process inspection đọc.
- Tên file bắt đầu bằng dấu chấm **không bảo vệ nội dung**.

Dùng `.env` cho cấu hình không nhạy cảm và các đường dẫn cấu hình khi phù hợp; chọn file-backed secrets/secret manager khi dữ liệu cần bảo mật.

## 6. Quyền host: directory traversal khác file mode

Trên Linux/POSIX, để một user mở:

~~~text
/home/developer/private/db_password.txt
~~~

user đó cần **quyền đi qua các thư mục cha** (`x` trên directory theo DAC) và **quyền đọc file cuối** (`r`), trừ khi có quyền vượt DAC hoặc ACL đặc biệt.

### 6.1. Mode thường gặp

| Mode | Trên file | Rủi ro/ý nghĩa |
| --- | --- | --- |
| `0600` | Owner đọc/ghi, group/others không | Tốt cho file thuộc riêng account cần đọc |
| `0640` | Owner đọc/ghi, group đọc | Dùng khi cần chia sẻ có kiểm soát bằng group |
| `0644` | Owner đọc/ghi, mọi user khác có thể đọc **nếu đi qua path được** | Không lý tưởng khi file lộ ra ngoài private directory |
| `0400` | Owner chỉ đọc | Hạn chế sửa file, nhưng owner vẫn đọc được |
| `0700` *(directory)* | Chỉ owner duyệt/đọc/ghi thư mục | Ngăn user khác đi qua đường dẫn đó theo DAC |
| `0755` *(directory)* | Others có thể traverse và list nếu tên biết | Không phù hợp cho thư mục secret nhạy cảm |
| `0777` | Rộng quyền đọc/ghi/thực thi | **Không dùng** để “sửa” Permission denied của secrets |

### 6.2. Mẫu lab về directory riêng tư

Trong lab, ta dùng:

~~~text
compose-security-private/    mode 0700
  api_token.txt               mode 0644
  db_password.txt             mode 0644
~~~

Đây là **đánh đổi có chủ đích cho lab file-backed Compose**:

- Trên host POSIX, account khác không đi qua `compose-security-private/` nếu directory thực sự chỉ cho owner đi qua.
- File ở chế độ `0644` có thể được non-root user bên trong container đọc sau khi **được mount trực tiếp**.
- Nhưng **bên trong service container được cấp mount**, mode này có thể cho nhiều UID khác nhau đọc secret. Nó không phải mức phân quyền tệp chặt nhất.
- Nếu file bị chuyển ra một thư mục có quyền traverse rộng, `0644` trở thành rủi ro.
- Không lấy công thức này làm chính sách production; hãy đo quyền runtime thật và chọn UID/GID/group/ACL/secret provider phù hợp hơn.

Vì sao lab không mặc định `chmod 0600` cho mọi file? Docker Compose local với **file-backed secret** thường dùng bind mount. Một process non-root bên trong container có thể **không đọc được file 0600 do owner host không trùng UID**. Cứ ép `0600` mà không kiểm tra runtime sẽ làm app không khởi động. An toàn phải xét **cả host lẫn container**, không chỉ một con số mode.

### 6.3. Kiểm tra trên Linux

~~~bash
stat -c '%a %u:%g %n' ../compose-security-private
stat -c '%a %u:%g %n' ../compose-security-private/api_token.txt
stat -c '%a %u:%g %n' ../compose-security-private/db_password.txt
~~~

Kiểm tra chain directory nếu có công cụ:

~~~bash
namei -l ../compose-security-private/api_token.txt
~~~

Trên macOS BSD `stat` dùng cú pháp khác, ví dụ:

~~~bash
stat -f '%Sp %Su:%Sg %N' ../compose-security-private/api_token.txt
~~~

Những lệnh này **chỉ xem metadata**, không in secret.

### 6.4. Windows và Docker Desktop

Trên Windows, quyền nguồn được quản lý bởi **NTFS ACL**, không thể kết luận chỉ từ một `chmod` kiểu Linux trong WSL/PowerShell.

Lệnh kiểm tra thông tin ACL:

~~~powershell
icacls ..\compose-security-private
icacls ..\compose-security-private\api_token.txt
~~~

Đối với Docker Desktop:

- Source path được chia sẻ vào VM/container theo cơ chế của Desktop.
- Mapping UID/GID, file mode, bind mount và quyền đọc có thể khác Linux native.
- Một file đọc được từ Windows host không có nghĩa Linux process non-root luôn đọc được qua mount.
- Không tự đổi ACL toàn bộ thư mục tài khoản hoặc cấp quyền `Everyone:FullControl` để chữa lỗi.
- Cần kiểm tra **thực tế bên trong container**, và nếu không phù hợp, thay cơ chế cấp secret/ownership một cách có kiểm soát.

## 7. UID/GID và `uid`/`gid`/`mode` của Compose secrets

### 7.1. Docker kiểm tra quyền của process thực tế

Một container có thể có:

~~~yaml
services:
  api:
    user: "10001:10001"
~~~

Nghĩa là tiến trình chính chạy với UID và GID số 10001 theo ngữ nghĩa Engine hỗ trợ. Nếu secret mount thuộc user khác và mode `0600`, API có thể nhận `PermissionError`.

Đừng chạy toàn bộ API bằng root chỉ để có quyền đọc một file secret mà không điều tra cơ chế phân quyền. Process root trong container có thêm khả năng truy cập mount và tài nguyên, dù vẫn có boundary của container.

### 7.2. Long syntax trông như cấu hình owner

~~~yaml
services:
  api:
    secrets:
      - source: api_token
        target: api_token
        # uid: "10001"
        # gid: "10001"
        # mode: 0400
~~~

Compose Specification mô tả các thuộc tính `uid`, `gid` và `mode` cho file secret trong container. Tuy nhiên, **Docker Compose local không hỗ trợ đầy đủ việc áp dụng `uid`/`gid`/`mode` khi source là file host**, vì triển khai file-backed secret bằng bind mount.

Vì vậy:

- Một cấu hình `mode: 0400` được parser chấp nhận **không đủ chứng minh** file trong container có mode đó.
- Đừng coi owner/mode mong muốn trong YAML là metadata runtime đã được áp dụng.
- Phải kiểm tra `id`, `ls -l`, `stat`/`test -r` bên trong container ở đúng nền tảng.
- Với secret manager, orchestrator hoặc môi trường triển khai khác, khả năng hỗ trợ có thể khác; phải xác minh từng runtime.

### 7.3. Hướng hardening bằng group hoặc ACL

Trên Linux native, khi một image dùng process UID/GID cụ thể, bạn có thể nghiên cứu:

- Cấp file host cho một group được quản lý và chỉ cho group đó đọc (`0640`).
- Dùng POSIX ACL có scope chính xác nếu filesystem/driver hỗ trợ.
- Có cơ chế khởi tạo tạm ở runtime để cấp secret file đúng owner/mode rồi chạy ứng dụng non-root, khi thực sự cần và đã review rủi ro.
- Chuyển sang secret provider phù hợp để không phải dựa vào mode của file host.

Ví dụ **minh họa cho admin Linux sau khi đã kiểm tra UID/GID thực**:

~~~bash
# Chỉ khi GID 10001 đúng là nhóm dự định cấp quyền:
sudo chown :10001 ../compose-security-private/api_token.txt
chmod 0640 ../compose-security-private/api_token.txt
~~~

Lệnh `sudo chown` có tác động host ownership; **không tự chạy trong lab chung**. Với database image, process UID/GID của `postgres` có thể **khác** API; không áp dụng GID 10001 cho DB secret nếu chưa kiểm tra image thực tế.

### 7.4. Tránh ba lối tắt nguy hiểm

Không dùng:

~~~bash
chmod -R 777 secrets
~~~

Không dùng:

~~~yaml
services:
  api:
    privileged: true
~~~

Không mount Docker socket vào container chỉ để đọc secret:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

Những cách đó mở rộng quyền rất nhiều và không giải quyết vấn đề phân quyền theo nguyên tắc tối thiểu.

## 8. Hạn chế quyền đọc theo service và theo tiến trình

Cơ chế cần được xét theo hai câu hỏi:

1. **Service nào được Compose mount secret?** → `services.<name>.secrets`.
2. **Process nào trong container đó đọc được file?** → owner/mode/ACL/user namespace, root/capabilities và ứng dụng.

Chỉ đáp ứng câu hỏi thứ nhất chưa đủ nếu container chạy nhiều tiến trình hoặc có shell debug.

### 8.1. Chỉ cấp secret nơi thật sự cần

~~~yaml
services:
  api:
    secrets:
      - api_token

  db:
    secrets:
      - db_password

  unauth-smoke:
    image: python:3.12-alpine
    # Không có secrets: ...
~~~

Service `unauth-smoke` không nhận file token. Nếu nó vẫn gọi API `/private` thành công mà không có credential khác, đó là dấu hiệu lỗi **application authorization**, không phải lý do thêm secret cho nó.

### 8.2. Không cấp DB secret cho reverse proxy

Proxy chỉ cần kết nối HTTP tới API. Không tự thêm `db_password` vào Nginx hay load balancer. Một proxy bị xâm nhập sẽ có ít dữ liệu bí mật để đánh cắp hơn nếu secret scopes được hạn chế.

### 8.3. Non-root, filesystem read-only và capabilities

Với service API đơn giản:

~~~yaml
services:
  api:
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

Những lựa chọn này giảm một số khả năng của tiến trình bị khai thác:

- Non-root hạn chế quyền theo UID trong container.
- `read_only: true` làm root filesystem của container read-only theo runtime, không tự biến mọi volume/secret mount thành không thể đọc.
- `cap_drop: [ALL]` bỏ Linux capabilities mặc định ở phạm vi tương ứng.
- `no-new-privileges` ngăn một số cơ chế nâng quyền qua exec.

Chúng không phải bảo đảm chống mọi container escape, và phải kiểm tra tính tương thích app. Một ứng dụng cần ghi file tạm có thể cần `tmpfs` hoặc volume riêng với quyền phù hợp; không nên bỏ `read_only` ngay khi có lỗi mà chưa biết chỗ ghi.

### 8.4. Logging và debug có thể phá secret isolation

Nếu app:

~~~python
print(open("/run/secrets/api_token").read())
~~~

thì secret đi thẳng vào stdout và `docker compose logs`. Một container có quyền mount secret không có nghĩa developer được phép in nó ra log để debug.

Khi gặp lỗi quyền, dùng:

~~~bash
id
ls -l /run/secrets
test -r /run/secrets/api_token && echo READ_OK || echo READ_DENIED
~~~

Không dùng `cat`, `env`/`printenv` toàn bộ, trace shell `set -x` hoặc dump memory để thử secret trên môi trường có dữ liệu thật.

## 9. Lab hoàn chỉnh: API token và DB password ngoài repository

Lab có năm loại service:

| Service | Secret được cấp | Network | Vai trò |
| --- | --- | --- | --- |
| `db` | Chỉ `db_password` | `data_net` | PostgreSQL có named volume và healthcheck |
| `api` | Chỉ `api_token` | `frontend` + `data_net` | HTTP API non-root với `/healthz`, `/ready`, `/private` |
| `unauth-smoke` | **Không có** | `frontend` | Chứng minh file token không được mount; request bị 401 |
| `auth-smoke` | Chỉ `api_token` | `frontend` | Gọi `/private` với header token hợp lệ |
| `db-smoke` | Chỉ `db_password` | `data_net` | Đăng nhập PostgreSQL và kiểm tra SQL |

Đây là môi trường **local học tập**, không phải thiết kế authentication production. API token mẫu là một khóa dùng chung để chứng minh secret scope; ứng dụng thật cần TLS, token issuance, expiry, rate limiting, audit và nhiều user/role phù hợp.

### 9.1. Cấu trúc thư mục

~~~text
workspace/
├── compose-security-lab/
│   ├── compose.yaml
│   ├── .gitignore
│   └── api/
│       ├── Dockerfile
│       ├── .dockerignore
│       └── app.py
└── compose-security-private/
    ├── api_token.txt
    └── db_password.txt
~~~

Các file trong `compose-security-private` nằm **ngoài project/repository**, được tạo bằng local tooling hoặc CI secret provider.

### 9.2. Tạo secret source files trên Bash/Zsh

Bắt đầu từ thư mục `workspace` mong muốn:

~~~bash
umask 077
mkdir -p compose-security-lab/api
mkdir -p compose-security-private
printf '%s' 'lab-api-token-not-for-production' > compose-security-private/api_token.txt
printf '%s' 'lab-db-password-not-for-production' > compose-security-private/db_password.txt

# Bảo vệ đường dẫn host; xem giải thích mode 0644 ở mục 6.
chmod 0700 compose-security-private
chmod 0644 compose-security-private/api_token.txt
chmod 0644 compose-security-private/db_password.txt

cd compose-security-lab
~~~

**Tại sao file là 0644 trong lab?** Vì `api` chạy UID 10001 không phải owner host; trên một số Docker Compose local file-bind mounts, mode 0600 sẽ không đọc được từ container. Directory host `0700` ngăn tài khoản host khác đi qua nguồn theo DAC, còn file mode `0644` giúp process non-root trong container **đã được cấp mount** đọc được.

Đây là **lựa chọn cho bài tập**, không phải chuẩn chung. Ở production, chọn ACL/group/secret manager phù hợp để hạn chế hơn, và kiểm tra trên Engine thật.

### 9.3. PowerShell: tạo thư mục và file không BOM

Từ thư mục `workspace` mong muốn:

~~~powershell
New-Item -ItemType Directory -Force compose-security-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-security-private | Out-Null

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "compose-security-private\api_token.txt"),
  "lab-api-token-not-for-production",
  (New-Object System.Text.UTF8Encoding($false))
)

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "compose-security-private\db_password.txt"),
  "lab-db-password-not-for-production",
  (New-Object System.Text.UTF8Encoding($false))
)

# Kiểm tra và hạn chế ACL host theo chính sách Windows.
icacls compose-security-private
Set-Location compose-security-lab
~~~

Trên Windows, **lệnh trên chỉ tạo file**, không tự bảo đảm ACL riêng tư. Trước khi dùng secret thật, kiểm tra/giới hạn NTFS ACL đúng tài khoản và service. Không sử dụng cẩu thả `Everyone:FullControl`. Với WSL, xem thêm filesystem nơi thư mục đặt (Linux distro hay Windows-mounted path).

### 9.4. `api/Dockerfile` và `api/.dockerignore`

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
*.key
*.pem
__pycache__/
*.pyc
~~~

Dockerfile **không có giá trị token** và không copy bất kỳ file nào từ `compose-security-private`. Khi thay image hoặc build context, phải xem lại xem file secret có vô tình nằm trong context mới không.

### 9.5. `api/app.py`: đọc secret file nhưng không log giá trị

~~~python
import hmac
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TOKEN_FILE = os.environ.get(
    "API_TOKEN_FILE",
    "/run/secrets/api_token",
)
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def read_token():
    text = Path(TOKEN_FILE).read_text(encoding="utf-8")
    token = text.rstrip("\r\n")
    if not token:
        raise RuntimeError("API token file is empty")
    return token


EXPECTED_TOKEN = read_token()


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_json(200, {"live": True})
            return

        if self.path == "/ready":
            ready = database_tcp_ready()
            self.send_json(
                200 if ready else 503,
                {"ready": ready, "dbTcpReachable": ready},
            )
            return

        if self.path == "/private":
            supplied = self.headers.get("X-API-Token", "")
            if not hmac.compare_digest(supplied, EXPECTED_TOKEN):
                self.send_json(401, {"error": "unauthorized"})
                return
            self.send_json(200, {"authorized": True})
            return

        self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    # Không log EXPECTED_TOKEN, request headers hoặc nội dung file.
    print("API initialized; token source file readable", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Điểm học thuật:

- Đọc token từ path **có trong environment**, không lấy token từ environment.
- Giá trị được giữ trong RAM dưới biến `EXPECTED_TOKEN`. Python không hứa xóa sạch secret khỏi bộ nhớ khi process kết thúc.
- `hmac.compare_digest` dùng so sánh token thay vì so sánh chuỗi thông thường; điều đó không thay token entropy/rate limit/authentication design.
- `/private` trả kết quả auth, **không echo token**.
- `/ready` thử TCP tới PostgreSQL; không thực hiện SQL auth/schema test. Test riêng `db-smoke` làm việc đó.
- API bind `0.0.0.0` bên trong container để các test clients cùng network gọi được.

### 9.6. `compose.yaml` đầy đủ

~~~yaml
name: compose_security_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-security-api:dev
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
      DB_HOST: db
      DB_PORT: "5432"
    secrets:
      - api_token
    ports:
      - "127.0.0.1:8088:8000"
    networks:
      - frontend
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  unauth-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    command:
      - python
      - -c
      - |
        import os
        import urllib.error
        import urllib.request

        assert not os.path.exists("/run/secrets/api_token"), \
            "Unexpected api_token mount in unauth-smoke"
        try:
            urllib.request.urlopen(
                "http://api:8000/private", timeout=5
            )
            raise AssertionError("Unauthenticated request was accepted")
        except urllib.error.HTTPError as exc:
            if exc.code != 401:
                raise
        print("PASS secret not mounted; HTTP 401")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  auth-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    user: "10001:10001"
    restart: "no"
    secrets:
      - api_token
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        from pathlib import Path

        token = Path(
            "/run/secrets/api_token"
        ).read_text(encoding="utf-8").rstrip("\r\n")
        assert token, "Empty token"
        req = urllib.request.Request(
            "http://api:8000/private",
            headers={"X-API-Token": token},
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            doc = json.loads(response.read().decode("utf-8"))
            assert response.status == 200
            assert doc == {"authorized": True}
        print("PASS authorized token request; value not printed")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb -c 'SELECT current_database();')"
        test "$$result" = "appdb" || {
          echo "FAIL database SQL assertion" >&2
          exit 1
        }
        echo "PASS authenticated SQL query"
    secrets:
      - db_password
    networks:
      - data_net
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  data_net:
    internal: true

volumes:
  pg_data: {}

secrets:
  api_token:
    file: ../compose-security-private/api_token.txt
  db_password:
    file: ../compose-security-private/db_password.txt
~~~

### 9.7. Đọc cấu hình theo ranh giới bí mật

| Service | Tham chiếu secret | Đường dẫn được đọc | Điều không được suy ra |
| --- | --- | --- | --- |
| `db` | `db_password` | `/run/secrets/db_password` | Không có nghĩa mật khẩu cluster cũ tự đổi |
| `api` | `api_token` | `/run/secrets/api_token` | Không có nghĩa ai cũng được gọi `/private` |
| `unauth-smoke` | Không | Không có secret mount | Không có nghĩa nó không thể gọi endpoint công khai |
| `auth-smoke` | `api_token` | `/run/secrets/api_token` | Không có quyền DB chỉ vì có token HTTP |
| `db-smoke` | `db_password` | `/run/secrets/db_password` | Không có API token |

`api` vẫn có đường TCP tới DB nhờ `data_net` cho mục đích readiness. Nó không có DB password nên lab không thực hiện truy vấn SQL từ API. Trong sản phẩm thật, nếu API thực sự truy vấn DB, cần cấp credential DB **cho API** với role quyền tối thiểu (không nhất thiết dùng superuser mật khẩu khởi tạo của PostgreSQL) và điều chỉnh threat model.

### 9.8. Điểm cần kiểm tra trước khi chạy

- File sibling `../compose-security-private/...` phải tồn tại trên **máy chứa Docker Engine/source path được chia sẻ**, theo cách Compose hỗ trợ.
- Tệp được đọc qua bind-backed secret từ local host phải có quyền đọc phù hợp cho UID process của `api`, `auth-smoke` và `postgres`.
- DB lần đầu có thể cần thời gian initdb.
- `api` được publish **chỉ ở `127.0.0.1:8088`** của host để test local; database không publish 5432.
- API và DB không có mount source code nhạy cảm; API image không chứa secret.
- Profile `test` không được bật khi `docker compose up -d` mặc định.

## 10. Chạy lab, không làm lộ giá trị bí mật

### 10.1. Kiểm tra Compose model

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

`config --quiet` kiểm tra cấu trúc Compose; nó không chứng minh secret source file thực sự đọc được ở runtime hoặc quyền bên trong container đã phù hợp.

`docker compose config` thường hiển thị các path file secret mà không inline nội dung của file-backed secret. Nhưng với cấu hình khác, output có thể chứa **biến môi trường nhạy cảm**. Đừng đăng toàn bộ output lên CI log công khai.

### 10.2. Build API và khởi động core

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

Nếu Compose plugin không có `--wait`, khởi động bằng `up -d` rồi kiểm tra `ps`, health state và readiness theo vòng polling có deadline.

Kỳ vọng:

- `db` và `api` chạy và healthy.
- Các smoke services chưa được chạy vì thuộc profile `test`.
- PostgreSQL có named volume `pg_data` tại data directory phù hợp với PostgreSQL 17.
- API có `read_only: true`, chạy non-root và đọc token file lúc khởi động.
- Không có host port 5432; chỉ API publish loopback 8088.

### 10.3. Gọi endpoint không cần token

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/healthz
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/healthz
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Nếu PostgreSQL reachable, `/ready` trả HTTP 200 và JSON readiness. Đó chưa phải bằng chứng SQL auth thành công.

### 10.4. Gọi `/private` không token: phải bị từ chối

Bash/Zsh:

~~~bash
curl -i http://127.0.0.1:8088/private
~~~

PowerShell:

~~~powershell
try {
    Invoke-WebRequest http://127.0.0.1:8088/private
} catch {
    Write-Output "Expected unauthorized response: $($_.Exception.Message)"
}
~~~

Kỳ vọng HTTP **401**:

~~~json
{"error": "unauthorized"}
~~~

Nếu endpoint trả 200 khi không có token, đó là lỗi **authentication logic** hoặc request đã nhận credential từ nguồn khác; việc dùng Compose secret file không thể tự sửa lỗ hổng ứng dụng.

### 10.5. Chạy smoke test không được cấp secret

~~~bash
docker compose --profile test run --rm --no-deps unauth-smoke
~~~

Kỳ vọng:

~~~text
PASS secret not mounted; HTTP 401
~~~

Test kiểm tra hai điều độc lập:

1. File `/run/secrets/api_token` **không tồn tại** trong container `unauth-smoke`.
2. API không chấp nhận request `/private` không kèm token.

`--no-deps` hợp lý vì core đã được start/wait trước. Không dùng cờ này nếu bạn kỳ vọng Compose tự khởi động API/DB từ trạng thái trống.

### 10.6. Chạy smoke test có secret token

~~~bash
docker compose --profile test run --rm --no-deps auth-smoke
~~~

Kỳ vọng:

~~~text
PASS authorized token request; value not printed
~~~

`auth-smoke` được cấp **chính secret `api_token`** để tạo header HTTP, nhưng test **không log token**. Nó chỉ nhận response xác nhận quyền.

Không dùng `curl -H "X-API-Token: <giá-trị>"` với giá trị thật trong shell history/command-line args trên môi trường có yêu cầu bảo mật. Với production client, dùng secret handling và TLS phù hợp; bài test container là cách minh họa không cần đưa token thẳng lên terminal.

### 10.7. Chạy smoke test DB có password file

~~~bash
docker compose --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng:

~~~text
PASS authenticated SQL query
~~~

Lệnh `db-smoke`:

- Đọc password file theo `/run/secrets/db_password`.
- Không hardcode/password in ra Compose YAML.
- Mở kết nối PostgreSQL qua `db:5432` trong network `data_net`.
- Kiểm tra kết quả SQL `current_database() = appdb` và trả non-zero khi fail.

Đây là kiểm tra **kết nối có xác thực**; `pg_isready` trước đó chỉ là readiness probe mức listener.

### 10.8. Kiểm tra logs mà không in secret

~~~bash
docker compose logs --timestamps --tail=80 db api
docker compose ps -a
~~~

App lab cố ý không log token hay password. Nếu real app in request headers, object repr chứa token hoặc connection string có password, phải sửa logging policy và rotate giá trị đã lộ.

## 11. Xác minh ai có thể đọc file ở runtime

### 11.1. Inspect process identity và metadata

~~~bash
docker compose exec api id
docker compose exec api ls -ld /run/secrets
docker compose exec api ls -l /run/secrets/api_token
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo READ_OK || echo READ_DENIED'
~~~

Kỳ vọng API chạy UID 10001 và báo `READ_OK`. Cách này **không in token**.

Không nên kỳ vọng `uid/gid/mode` hiển thị giống nhau trên mọi platform; so sánh metadata thực tế với quyền process và Docker Compose version.

### 11.2. API không được mount DB password

~~~bash
docker compose exec api sh -c 'test ! -e /run/secrets/db_password && echo DB_SECRET_NOT_MOUNTED'
~~~

Nếu trả `DB_SECRET_NOT_MOUNTED`, đó là một bằng chứng **secret scope** được khai báo như mong muốn. Nếu file xuất hiện, kiểm tra Compose model và mount thực tế trước khi kết luận rò rỉ.

### 11.3. DB không cần API token

Có thể kiểm tra metadata file trên DB, nhưng tránh thực thi shell có khả năng in password. Một phép kiểm tra **sự vắng mặt**:

~~~bash
docker compose exec db sh -c 'test ! -e /run/secrets/api_token && echo API_TOKEN_NOT_MOUNTED'
~~~

Service DB chỉ nên có `db_password`. Trong image PostgreSQL, quyền đọc `db_password` phải phù hợp với UID mà entrypoint/database dùng.

### 11.4. Inspect mounts mà không dump file

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Thay ID vào:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .Mounts}}'
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

Inspect có thể cho thấy source paths và mount metadata; **không gửi nguyên output vào log công khai** nếu nó để lộ chi tiết topology hoặc các path nhạy cảm.

### 11.5. Đọc nội dung là một hành động khác

Một process có quyền trên host/Docker daemon hoặc được cấp shell trong container có thể cố mở secret file. Mục tiêu lab là **kiểm chứng quyền**, không in nội dung.

Trong môi trường thật, việc một service đọc được secret không đồng nghĩa mọi developer có quyền `docker compose exec` vào container đó nên được phép xem giá trị. Quản lý quyền Docker daemon, shell access và audit theo nguyên tắc tối thiểu.

## 12. Khi lab báo Permission denied: tìm đúng tầng

Một lỗi kiểu:

~~~text
PermissionError: [Errno 13] Permission denied: '/run/secrets/api_token'
~~~

không nên được sửa bằng `privileged: true` hoặc `chmod -R 777`.

### Thứ tự chẩn đoán

1. **File source có tồn tại?** `../compose-security-private/api_token.txt` phải đúng path.
2. **Docker context đúng không?** Docker Engine local/remote/VM có thể có source path khác.
3. **Service có liệt kê secret?** Xem `services.api.secrets`, không chỉ top-level.
4. **Container mount đúng file?** `docker container inspect .Mounts`.
5. **Process chạy UID/GID nào?** `docker compose exec api id`.
6. **File mode và owner thực tế?** `ls -l /run/secrets/api_token`.
7. **Host directory/file ACL?** POSIX DAC, SELinux labels, Windows NTFS ACL, Docker Desktop sharing.
8. **App đọc đúng path?** `API_TOKEN_FILE` phải trỏ vào target mount.
9. **Container đã recreate sau khi sửa config không?** Thay secret mount list/paths thường yêu cầu tạo lại container.
10. **Có cơ chế user namespace/rootless Docker không?** UID mapping ảnh hưởng quyền giữa host và container.

### 12.1. Sửa theo nguyên nhân

| Nguyên nhân | Hướng sửa |
| --- | --- |
| Sai file path | Sửa path, dùng `config` và kiểm tra existence, không tạo tệp rỗng để “pass” |
| Thiếu `services.api.secrets` | Cấp đúng secret cho đúng service, recreate |
| Non-root không đọc được mode 0600 | Thiết kế ACL/group/UID mapping hoặc secret provider phù hợp |
| Windows file sharing không cho truy cập | Kiểm tra Desktop sharing và NTFS ACL, không mở toàn hệ thống |
| SELinux deny file bind | Xem audit/label và cơ chế mount phù hợp; tránh disable SELinux toàn bộ |
| File rỗng | Provision lại secret, fail-fast, không dùng default yếu |
| App nhầm `API_TOKEN` và `API_TOKEN_FILE` | Sửa app đọc file, không đưa value vào env |
| DB password file có newline/BOM không mong muốn | Tạo encoding/no-BOM phù hợp; xác minh an toàn, tránh in mật khẩu |
| Docker Engine remote không thấy host file | Provision secret trên đường đi mà Engine/runtime có thể dùng |
| Quyền được sửa trên host nhưng runtime vẫn cũ | Xem mount inode/lifecycle, recreate khi cần |

### 12.2. Vì sao `0644` được dùng trong lab nhưng không mặc định cho production?

Nó giúp non-root process dễ đọc file-backed mount trong môi trường học tập. Nhưng trong service container, **các process khác** cũng có thể đọc khi mode cho phép. Trong production, cân nhắc:

- Chỉ một process/app chạy trong container.
- UID/GID đã cố định và được quản lý.
- Group ownership `0640` hoặc ACL chính xác nếu runtime hỗ trợ.
- Secret manager/orchestrator hỗ trợ cấp mount ownership/mode tốt hơn.
- Container không có debug shell và quyền exec mở rộng nếu không cần.
- Secret riêng cho từng service/tenant, rotation định kỳ/điều kiện.
- Kết hợp Docker daemon access control, filesystem permissions và network/application auth.

Không đánh đổi confidentiality một cách vô thức chỉ để startup “xanh”.

## 13. Secret leakage qua build, process, logs và artifacts

### 13.1. Dockerfile và image layers

Mẫu không nên dùng:

~~~dockerfile
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
RUN echo "$API_TOKEN" > /etc/myapp/token
~~~

Khi build, giá trị có thể bị lưu vào image/config/layers/history/cache/logs tùy cách triển khai; xóa file ở một layer sau **không chắc xóa dữ liệu khỏi các layer trước**.

Nếu build buộc phải tải dependency private, dùng BuildKit build secrets được quản lý riêng, giới hạn thời gian sống và tránh ghi giá trị vào layers/artifacts.

### 13.2. Command-line và shell history

Không chạy:

~~~bash
docker compose run api sh -c 'export TOKEN=real-secret; ...'
~~~

với secret thật nếu lệnh được lưu vào shell history/CI logs hoặc process arguments. Cách tốt hơn là cấp file secret theo cơ chế runtime và có script/app đọc file.

### 13.3. Logs và diagnostic output

Không log:

- Raw HTTP `Authorization`/`X-API-Token` headers.
- Database DSN có password.
- Toàn bộ `os.environ` hoặc `printenv` từ production container.
- Nội dung `/run/secrets` bằng `cat` để debug.
- Tracebacks chứa cấu hình, HTTP request object hoặc secret provider response.

Có thể log an toàn hơn:

~~~text
secret api_token: mounted=true, readable=true, format=nonempty
database SQL auth: success/failure
API /private: status=401/200 (no token payload)
~~~

Đừng dùng fingerprint/hash ngắn của secret làm “log không nhạy cảm” nếu token có entropy thấp; offline guessing vẫn có thể xảy ra. Với yêu cầu audit, dùng event IDs và metadata không tạo đường suy đoán giá trị.

### 13.4. CI artifacts và cache

- Không đưa thư mục private hoặc snapshot container chứa secrets vào artifacts.
- Không cache build workspace khi nó có credentials tạm trừ khi có policy bảo vệ rõ.
- Không upload full `docker inspect` hoặc environment dumps nếu chứa giá trị bí mật.
- Dọn runner workspace theo chính sách nhưng nhớ xóa file **không thu hồi secret đã bị copy vào nơi khác**.
- Rotate/revoke ngay khi có tín hiệu secret bị lộ; cleanup không thay revocation.

## 14. Rotation: thay file không đồng nghĩa mọi service cập nhật ngay

Trong API lab:

~~~python
EXPECTED_TOKEN = read_token()
~~~

Token được đọc **một lần khi process khởi động**. Nếu bạn thay `api_token.txt` trên host, API đang chạy vẫn dùng giá trị cũ trong RAM cho tới khi có cơ chế reload hoặc restart/recreate.

Hơn nữa, file-backed mounts có thể chịu ảnh hưởng của cách file bị **ghi lại tại inode hiện có** hay **được thay bằng rename/atomic replace**. Không dựa vào việc file trên host vừa thay là mount trong container đã tự phản ánh nội dung mới ngay lập tức trên mọi nền tảng.

### 14.1. Lab: vòng đời thay token

Quy trình có kiểm soát trên môi trường demo:

1. Xác nhận đang thao tác với đúng project và nguồn secret riêng của lab.
2. Ghi nhận rằng `auth-smoke` hiện tại pass và `unauth-smoke` bị 401.
3. Tạo token demo mới tại nguồn quản lý an toàn.
4. Cập nhật source file theo cơ chế được kiểm soát.
5. **Recreate API và test client** để các mount và process đọc lại nguồn mới.
6. Chạy lại `auth-smoke` và `unauth-smoke`.
7. Kiểm tra logs không in giá trị token.

Ví dụ lệnh áp dụng lại cấu hình sau khi nguồn đã đổi:

~~~bash
docker compose up -d --force-recreate api
docker compose up -d --wait --wait-timeout 90 api
docker compose --profile test run --rm --no-deps unauth-smoke
docker compose --profile test run --rm --no-deps auth-smoke
~~~

**Không dùng quy trình này như cam kết zero-downtime rotation.** Khi source token mới được áp dụng, client vẫn dùng token cũ có thể bị 401. Muốn chuyển token không gián đoạn, ứng dụng thường phải hỗ trợ giai đoạn overlap/dual-token hoặc token issuance/revocation theo chính sách.

### 14.2. PostgreSQL password khác API token

`POSTGRES_PASSWORD_FILE` của Docker Official Image dùng để đặt password trong cơ chế **first-run initialization** của cluster. Với named volume đã có dữ liệu:

- Thay file secret không mặc nhiên đổi mật khẩu role trong PostgreSQL.
- Recreate DB với cùng volume cũng không tự re-run initdb hoặc reset user/password.
- Nếu thay client secret mà chưa đổi DB role, client có thể bị authentication failed.
- Nếu đổi DB role trước nhưng client chưa cập nhật, client cũng có thể bị khóa truy cập.

Vì vậy rotation password DB cần **quy trình database-specific** như thay password role theo quyền quản trị, cập nhật credential consumers, có cửa sổ chuyển đổi và xác minh SQL. Không đưa password mới trực tiếp vào SQL command-line/CI logs.

### 14.3. Rotation tốt cần gì?

| Giai đoạn | Việc phải làm |
| --- | --- |
| Chuẩn bị | Xác định owner, scope, tất cả consumers, thời gian sống, rollback |
| Cấp mới | Secret manager tạo hoặc tiếp nhận secret mới, bảo vệ nguồn |
| Phân phối | Chỉ cấp cho service/identity được phép |
| Kích hoạt | Reload/recreate/rollout có kiểm soát, DB-specific change nếu cần |
| Xác minh | Auth/API/SQL tests và metrics không lộ secret |
| Thu hồi | Revoke/expire giá trị cũ sau khi consumers chuyển xong |
| Audit | Ghi sự kiện, không ghi giá trị |

Nếu secret đã lộ ra log, repository hoặc artifact, **rotation/revocation là hành động bắt buộc**, không chỉ đổi file permissions.

## 15. Phân phối secret trong CI/CD không cần commit file

### 15.1. Tư duy nguồn secret ở runner

Một CI pipeline nên lấy secret từ **CI secret provider/vault** rồi tạo file tạm trong workspace riêng hoặc secret mount của runner, phù hợp với quyền và lifecycle của job.

Không ghi:

~~~yaml
environment:
  POSTGRES_PASSWORD: "secret-hardcoded-for-ci"
~~~

trong một file Compose được commit, dù runner sẽ xóa container sau test.

### 15.2. Dùng path qua interpolation, không đưa value vào YAML

Một biến thể phù hợp CI:

~~~yaml
secrets:
  api_token:
    file: "${SECRET_DIR:?set SECRET_DIR}/api_token.txt"
  db_password:
    file: "${SECRET_DIR:?set SECRET_DIR}/db_password.txt"
~~~

`SECRET_DIR` chứa **đường dẫn thư mục** do runner provision, không phải giá trị token/password. Compose sẽ dùng file source nằm tại path đó.

Lưu ý:

- `SECRET_DIR` cần có nguồn interpolation đúng theo shell/`--env-file`.
- File phải tồn tại trước khi `up`/`run`.
- Quyền file và khả năng đọc từ Docker Engine/Desktop/remote vẫn phải được kiểm tra.
- Đường dẫn absolute và shell quoting khác nhau giữa Linux/macOS/Windows; không giả định mọi runner chạy cùng filesystem.
- Không bật `set -x` hoặc log process environment khi xử lý secret thật.

### 15.3. Một chuỗi CI hợp lý

~~~text
CI secret provider
      │
      ▼
Runner tạo private directory/file tạm, giới hạn quyền
      │
      ▼
docker compose config --quiet
      │
      ▼
docker compose up --wait --wait-timeout (core services)
      │
      ▼
Smoke auth + SQL từ container được cấp đúng secret
      │
      ▼
Collect logs đã khử dữ liệu nhạy cảm
      │
      ▼
Cleanup đúng Compose project, container/volume test và temp files
      │
      ▼
Revoke token tạm nếu chính sách yêu cầu
~~~

Hãy dùng project name riêng cho mỗi CI job và tránh host port cố định nếu runner dùng chung Engine. `--profile test` và `run --rm` giúp chỉ tạo những test clients cần thiết.

### 15.4. Không dùng một secret chia sẻ quá rộng

Một CI credential có quyền DB superuser hoặc registry admin có thể gây hậu quả lớn nếu job test không đáng tin hoặc pull image từ nguồn không kiểm soát.

Khuyến nghị:

- Cấp riêng credential cho job, scope hẹp, TTL ngắn nếu hệ thống hỗ trợ.
- Tách credential read-only, migration writer và admin.
- Không cấp production secret cho PR từ nguồn không tin cậy.
- Quản lý phê duyệt, protected branches/environments và quyền runner.
- Hạn chế quyền Docker daemon, đặc biệt khi job có thể chạy container tùy ý.
- Không dùng chung Docker socket/volume của production cho test repository không tin cậy.

### 15.5. Dọn đúng project và đúng dữ liệu

~~~bash
docker compose down
~~~

Mặc định thường giữ named volume PostgreSQL. Lệnh:

~~~bash
docker compose down -v
~~~

có thể xóa các named volumes thuộc project và dữ liệu DB. Chỉ dùng khi đó là **CI project ephemeral được sở hữu riêng**, không chứa dữ liệu cần giữ; không sao chép vào máy dev hoặc production.

Dọn file secret trên runner không tự bảo đảm secret đã biến mất khỏi snapshot/disk cache hoặc log. Khi có yêu cầu mạnh hơn, cần runner ephemeral, secret manager và các chính sách lưu trữ/xóa được kiểm chứng.

## 16. Tình huống secret đã bị commit, in log hoặc cấp nhầm

### 16.1. Secret từng nằm trong Git

Một quy trình ứng phó nên gồm:

1. **Coi secret có khả năng đã bị lộ**, không chờ xác minh đã có người đọc hay chưa.
2. Rotate/revoke giá trị trong hệ thống cấp credential.
3. Xóa secret khỏi source tree, cấu hình và artifact tương lai.
4. Kiểm tra Git tracking/history và các forks/mirrors/cache theo chính sách tổ chức.
5. Nếu cần làm sạch lịch sử Git, thực hiện qua quy trình có phối hợp; history rewrite có ảnh hưởng lớn và **không thay thế việc thu hồi secret cũ**.
6. Review quyền truy cập, audit logs và scope của credential.
7. Thêm kiểm tra pre-commit/CI secret scanning để giảm nguy cơ tái diễn.

### 16.2. Secret bị in vào log

- Dừng/khắc phục đường log nhạy cảm.
- Thu hồi/rotate credential.
- Hạn chế truy cập log đã tồn tại; xử lý retention/redaction theo policy.
- Rà soát monitoring, tracing, crash reports, support tickets và CI artifacts vì chúng có thể sao chép log.
- Không đăng log đầy đủ lên kênh khác để “nhờ debug”.

### 16.3. Secret được cấp nhầm cho service

Ví dụ `unauth-smoke` bất ngờ được thêm:

~~~yaml
services:
  unauth-smoke:
    secrets:
      - api_token
~~~

Điều này làm tăng tập process có thể đọc token. Sửa:

1. Bỏ secret không cần khỏi `services.unauth-smoke.secrets`.
2. Recreate container để mount được loại bỏ.
3. Xác minh file không còn trong runtime bằng `test ! -e`.
4. Xem việc secret có khả năng đã bị đọc hay không và rotate khi cần.
5. Review YAML anchors/extends/override files để tránh một mẫu `secrets: [all]` lại cấp quyền rộng.

### 16.4. Secret bị dùng sai mục đích

Một token dùng cho HTTP authentication không nên được dùng lại làm database password. Dù cả hai đều “là chuỗi khó đoán”, scope, lifecycle và audit khác nhau.

Phân biệt secret **của ứng dụng**, **của CI**, **của image registry** và **của database role** để giảm blast radius.

## 17. Những giới hạn bảo mật của Compose cần nói rõ

### 17.1. Docker daemon là ranh giới quyền lực lớn

Người có quyền điều khiển Docker daemon thường có khả năng tạo container/mounts, inspect hoặc truy cập host resources theo mức Engine cho phép. Vì vậy việc cấp quyền Docker gần tương đương một quyền hệ thống nhạy cảm trong nhiều cấu hình.

**Không coi `secrets` là lớp cách ly khỏi một admin Docker đã có đủ quyền trên host.**

### 17.2. Secret mount không tự mã hóa HTTP/TCP traffic

API token trong lab được dùng trên HTTP nội bộ/host loopback. Docker network không tự mã hóa mọi lưu lượng giữa service theo nghĩa TLS end-to-end.

Với traffic nhạy cảm hoặc môi trường nhiều host, cần TLS/mTLS hoặc cơ chế mã hóa xác thực phù hợp, quản lý cert/private key và rotation.

### 17.3. File-backed secrets không mặc nhiên có audit “đã đọc file”

Filesystem DAC thông thường không cung cấp một audit trail cấp ứng dụng cho từng lần đọc secret. Muốn audit chi tiết, cần cơ chế logging/telemetry được thiết kế ở OS, secret manager hoặc ứng dụng, mà **không log giá trị secret**.

### 17.4. Named volume không phải nơi dump secret tự do

Trong lab, `pg_data` lưu database state. Không ghi raw API token vào DB chỉ vì volume bền vững, trừ khi chức năng ứng dụng thực sự cần và có thiết kế bảo vệ.

Backup của database/volume có thể chứa dữ liệu nhạy cảm riêng; cần chính sách mã hóa, quyền đọc, retention và restore. Named volume giúp persistence chứ không phải backup/secret vault.

### 17.5. Profile không phải quyền truy cập

~~~yaml
services:
  admin-tool:
    profiles: ["ops"]
~~~

Chỉ đưa service vào profile `ops` **không ngăn** một người có quyền Docker/Compose gọi trực tiếp service đó. Profiles là cơ chế chọn service theo workflow, không phải RBAC.

### 17.6. Image provenance và supply chain

Một image độc hại đã được cấp secret có thể đọc và gửi nó đi nơi khác theo các network mà container có. Vì vậy cần kiểm soát:

- Nguồn image, version/digest, scanning và cập nhật bảo mật.
- Build context, dependencies và scripts khởi động.
- Egress network policy theo threat model.
- Service identities và phân quyền least privilege.
- Audit đường cấp quyền secret và quy trình triển khai.

Chỉ mount đúng secret vào **image không đáng tin** vẫn có thể làm lộ secret.

## 18. Troubleshooting: lỗi thường gặp và bằng chứng cần thu thập

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý an toàn |
| --- | --- | --- |
| `no such file or directory` ở secret source | Sai đường dẫn tương đối, file chưa provision | Kiểm tra `secrets.<name>.file` và filesystem source |
| API báo Permission denied khi đọc token | UID 10001 không có quyền, mode/ACL/SELinux | `id`, `ls -l`, host ACL, inspect mount; không chmod 777 |
| DB không init dù secret file tồn tại | Owner/mode không cho process postgres đọc, file rỗng hoặc encoding sai | DB logs, metadata, file access kiểm tra không in value |
| Thay `uid/mode` trong YAML không đổi permission | File-backed secret bind mount không hỗ trợ đầy đủ metadata override | Dùng runtime metadata, group/ACL/provider phù hợp |
| API báo token empty | File 0 byte hoặc format newline không mong muốn | Kiểm tra size/encoding metadata, provision lại |
| HTTP `/private` luôn 401 | Client chưa cấp token, token cũ, header sai | So sánh lifecycle/mount và test auth, không log token |
| HTTP `/private` 200 với client không token | Authentication logic sai hoặc request có credential khác | Audit app, tests, route auth; xử lý như sự cố |
| `unauth-smoke` nhìn thấy token file | Cấu hình `secrets` bị cấp nhầm qua override/anchor | `docker compose config`, remove mount/recreate |
| API đọc được token nhưng không đọc được DB | API chưa được cấp DB secret hoặc network/role sai | Xác định yêu cầu nghiệp vụ; cấp scope nhỏ nhất |
| `POSTGRES_PASSWORD_FILE` đổi mà password login không đổi | Cluster trên volume đã init từ trước | DB-specific role rotation/migration |
| Secret file đổi trên host nhưng app dùng giá trị cũ | App cache trong RAM, mount/entrypoint chưa reload | Reload/recreate có kiểm soát, auth test |
| Secret file nằm ngoài repo nhưng CI không thấy | Runner path/Engine context/volume sharing khác | Provision file đúng máy và thời điểm |
| `docker compose config` lộ credential | Giá trị vẫn nằm trong environment/YAML | Chuyển sang file secret, thu hồi output đã phát tán |
| Build image chứa token | `COPY`/`RUN`/`ARG` đưa vào build context/layer | Rotate, sửa Dockerfile, build secrets, scan cache |
| `docker compose logs` có token | App log raw headers/config | Sửa logging, rotate, xử lý log artifacts |
| Windows host ACL khó map sang container UID | Docker Desktop file sharing/NTFS mapping | Inspect real runtime, không cấp Everyone full control |
| SELinux chặn file mount | Host labeling/policy | Xem audit và áp dụng biện pháp hỗ trợ, không tắt policy toàn cục |
| Test pass local nhưng CI fail vì permission | UID/GID/filesystem/runner khác | Kiểm tra ACL/mount trong CI bằng metadata-only probes |
| Container bị nâng quyền quá rộng | Dùng privileged/root/docker.sock để đọc secret | Thu hẹp quyền, đổi phương thức cấp secret |
| Dọn `down -v` làm DB trống | Xóa named volume theo project | Restore backup nếu có, sửa cleanup policy |
| Nhân viên thấy secret qua Docker exec | Quyền Docker daemon/exec quá rộng | Giới hạn truy cập Docker, audit và rotate khi cần |

### 18.1. Quy trình chẩn đoán không in bí mật

~~~text
1. Xác minh đúng Docker context và Compose project
                  │
                  ▼
2. docker compose config --quiet và review tên secret/path
                  │
                  ▼
3. File nguồn trên host/runner có tồn tại, mode/ACL phù hợp?
                  │
                  ▼
4. Service có được gắn secret trong model cuối?
                  │
                  ▼
5. Container runtime có đúng mount path?
                  │
                  ▼
6. id + ls -l + test -r (KHÔNG cat)
                  │
                  ▼
7. App có đọc đúng *_FILE và xử lý format?
                  │
                  ▼
8. Test HTTP/SQL có assertion, chỉ in pass/fail
                  │
                  ▼
9. Sửa scope/permissions/rotation theo nguyên nhân
~~~

Khi điều tra, đừng gửi secret file, `env` đầy đủ hay host paths nhạy cảm cho người không có quyền.

## 19. Checklist review trước khi triển khai Compose

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Secret có còn hardcode trong source/Dockerfile không? | Không |
| Secret source nằm ngoài repo/build context? | Có, hoặc dùng secret manager phù hợp |
| `.gitignore` và `.dockerignore` đã được rà soát? | Có; hiểu giới hạn của mỗi file |
| Secret từng xuất hiện trong Git/history/log không? | Nếu có đã rotate/revoke và xử lý |
| Top-level `secrets` chỉ khai báo nguồn cần thiết? | Có |
| Mỗi service chỉ nhận secret thực sự cần? | Có, kiểm tra ở `services.*.secrets` |
| Environment chỉ chứa file path khi có thể? | `*_FILE` thay vì raw value |
| Service chạy non-root nếu phù hợp? | Có, UID/GID được xác minh |
| Secret có đọc được bởi đúng process? | `id`/`test -r`, không in content |
| Owner/mode/ACL host đã bảo vệ nguồn? | Có, trên đúng platform |
| Long syntax mode/uid/gid có được runtime thực thi? | Đã kiểm chứng, không suy từ YAML |
| Root filesystem có giới hạn ghi phù hợp? | `read_only`, tmpfs/volume đúng mục đích |
| Capabilities/privileges có tối thiểu? | Không privileged/docker.sock tùy tiện |
| DB có giới hạn network/host port? | Không publish DB nếu không cần |
| App authentication có test cả 401 và 200? | Có, không lộ token |
| Database authentication có SQL test? | Có, không chỉ `pg_isready` |
| Healthcheck có đúng và không chứa secret? | Có |
| Logs/tracing/metrics có lọc sensitive data? | Có |
| CI có secret provider và runner ACL? | Có, không log value |
| Project và named volume có ownership rõ? | Có, cleanup không xóa nhầm dữ liệu |
| Rotation/revoke được diễn tập? | Có, xác minh consumers và DB-specific change |
| Docker daemon/exec access được kiểm soát? | Có |
| Có chính sách backup và retention dữ liệu nhạy cảm? | Có |
| Có audit/report khi secret bị lộ? | Có |

Checklist này hỗ trợ mục tiêu của `DEVOPS_DOCKER_COMPOSE`: tạo stack nhiều service có network, volume, biến môi trường, secrets và healthcheck, vận hành được trong dev/test/CI mà vẫn kiểm soát quyền đọc bí mật.

## 20. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Nhận diện secret.** Phân loại `DB_HOST`, `POSTGRES_PASSWORD`, API bearer token, certificate công khai và private key. Vì sao không nên coi tất cả là cùng một loại dữ liệu?

**Bài 2 — Repo và image.** Giải thích tại sao thêm `.gitignore` không xử lý được mật khẩu đã xuất hiện trong Git history. Vì sao `COPY . .` với build context sai cũng có thể làm lộ secret?

**Bài 3 — Compose hai tầng.** So sánh `secrets.db_password.file` ở top-level với `services.db.secrets`. Nếu một service chỉ thấy top-level secret nhưng không liệt kê nó, file có tự xuất hiện trong container không?

**Bài 4 — Environment và file path.** Vì sao `POSTGRES_PASSWORD_FILE: /run/secrets/db_password` khác về mức độ lộ so với `POSTGRES_PASSWORD: "raw-secret"`? Nó đã bảo vệ khỏi người có quyền Docker daemon chưa?

**Bài 5 — Mount path.** Với `secrets: [api_token]`, file mặc định xuất hiện ở đâu? Làm sao kiểm tra quyền đọc mà không dùng `cat`?

**Bài 6 — Quyền thư mục.** Trên Linux, vì sao một file mode 0644 bên trong directory 0700 không dễ bị user host khác đọc qua đường dẫn? Khi bind trực tiếp file vào container, mode 0644 có những rủi ro nào?

**Bài 7 — UID/GID.** API chạy UID 10001, secret file host mode 0600 owner UID khác. Vì sao có thể bị Permission denied? Đề xuất giải pháp least privilege.

**Bài 8 — Long syntax.** `uid`, `gid` và `mode` trong `services.api.secrets` có chắc áp dụng với file-backed Compose secrets local không? Bạn sẽ xác minh như thế nào?

**Bài 9 — Bài lab.** Tạo cấu trúc `compose-security-lab` và thư mục sibling private. Khởi động `db` và `api`, xác minh cả hai healthy và kiểm tra không có host port PostgreSQL.

**Bài 10 — Không cấp secret.** Chạy `unauth-smoke`. Nó phải chứng minh hai điều gì: mount không tồn tại và HTTP 401? Nếu chỉ có HTTP 401 đã đủ chứng minh file không được mount chưa?

**Bài 11 — Có cấp secret.** Chạy `auth-smoke` và kiểm tra HTTP 200 cùng `{"authorized":true}` mà không in token. Service test này có cần DB password không?

**Bài 12 — SQL auth.** Chạy `db-smoke` với password file. Vì sao `pg_isready` healthy không thay thế câu `psql SELECT` xác thực?

**Bài 13 — Inspect an toàn.** Viết các lệnh xem UID, mode và readability trong container API. Vì sao tránh dump toàn bộ `docker inspect` và `printenv` lên CI logs công khai?

**Bài 14 — Non-root.** `user: "10001:10001"`, `read_only: true`, `cap_drop: [ALL]` và `no-new-privileges:true` giảm các loại rủi ro nào? Chúng có ngăn admin Docker đọc secret không?

**Bài 15 — Rotation API.** Nếu ứng dụng đọc token một lần lúc startup, thay file source có tự cập nhật `EXPECTED_TOKEN` không? Thiết kế các bước rotate, recreate/reload, test và revoke token cũ.

**Bài 16 — Rotation PostgreSQL.** Vì sao thay `db_password.txt` sau khi cluster PostgreSQL có dữ liệu không tự đổi password role? Trình bày kế hoạch phối hợp credential providers/consumers.

**Bài 17 — CI.** Mô tả pipeline tạo secret files từ provider ở runner, cấp đúng source paths, start/wait core, chạy auth/SQL tests, thu logs đã lọc và cleanup theo project riêng.

**Bài 18 — Secret bị commit.** Một credential production từng bị commit và sau đó bị xóa khỏi file. Tại sao phải revoke/rotate? Cần kiểm tra thêm những nơi nào ngoài phiên bản Git hiện tại?

**Bài 19 — Quyền Docker.** Vì sao người có quyền Docker daemon/exec có thể vượt khỏi mô hình “chỉ process được cấp file mới đọc được” trong nhiều cấu hình? Hãy đề xuất ranh giới truy cập ở hạ tầng.

**Bài 20 — So sánh cơ chế.** Trong trường hợp nào dùng file-backed Compose secret local là đủ cho dev/CI, và khi nào cần secret manager chuyên dụng có cấp quyền theo identity, audit, TTL và rotation?

**Bài 21 — Điều tra Permission denied.** Lập thứ tự chẩn đoán từ secret source path → mount/service scope → UID/GID → host ACL/SELinux → Docker Desktop mapping → ứng dụng đọc `*_FILE`. Không sử dụng `chmod -R 777`.

**Bài 22 — Nguyên tắc least privilege.** Một đồng đội muốn dùng YAML anchor để đưa `api_token` và `db_password` vào mọi service cho dễ reuse. Hãy giải thích blast radius và đề xuất mapping secret theo từng service.

**Tiêu chí hoàn thành:** Bạn giữ được secret **ngoài mã nguồn/build context**, khai báo cấp quyền theo service, giải thích được mode/UID/GID thực tế ở host và container, chạy hai test HTTP có/không có token cùng SQL auth, không làm lộ giá trị trong logs, và có kế hoạch rotation/cleanup phù hợp.

## Kết luận

Quản lý bí mật trong Docker Compose không chỉ là chuyển một mật khẩu từ `environment` sang `secrets`. Một thiết kế có trách nhiệm bắt đầu bằng **không đưa bí mật vào repository hay image**, tạo nguồn secret với quyền host phù hợp, chỉ mount file tới **service cần dùng**, để ứng dụng nhận **đường dẫn `*_FILE`** và đọc nội dung không log giá trị. Quyền đọc thực tế vẫn phụ thuộc UID/GID, ACL, filesystem, Docker Desktop/Engine và cách Compose triển khai file-backed secrets; đặc biệt **không được giả định `uid`/`gid`/`mode` trong YAML luôn được áp dụng**. Secret mounts không thay Docker daemon access control, TLS, authentication, mã hóa at rest, audit hoặc rotation. Với API, PostgreSQL, network, named volume, healthcheck và test clients có scope khác nhau, bạn có thể kiểm chứng bằng metadata-only probes và HTTP/SQL assertions rằng **đúng process được cấp đúng bí mật**, đồng thời giữ stack dev/CI tái tạo được và hạn chế tác động khi một credential bị lộ.
