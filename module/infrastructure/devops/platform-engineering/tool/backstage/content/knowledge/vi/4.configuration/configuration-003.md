# Truyền giá trị từ biến môi trường hoặc tệp bí mật trong Backstage

## 1. Vì sao phải tách cấu hình và bí mật?

Một Backstage developer portal cần nhiều giá trị thay đổi theo môi trường: địa chỉ portal, URL backend, thông tin database, token truy cập Git provider, cấu hình xác thực và endpoint của các công cụ DevOps. Nếu đặt tất cả giá trị trực tiếp trong mã nguồn hoặc tệp cấu hình được commit, việc chuyển môi trường sẽ khó kiểm soát và credential có thể bị lộ trong Git, log hoặc bản build.

Trong module **DEVOPS_BACKSTAGE**, portal kết hợp **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs**, plugin tích hợp DevOps và quản lý danh tính. Những thành phần này cần cấu hình nhất quán giữa local, CI và production. Đặc biệt, token cho Git provider hoặc credential database cần được cung cấp cho backend theo quyền hạn tối thiểu; chúng không được đóng gói vào JavaScript chạy trên trình duyệt.

Có ba khái niệm cần phân biệt:

- **Cấu hình ứng dụng** mô tả cách ứng dụng hoạt động, ví dụ `app.baseUrl`, `backend.baseUrl`, database client hoặc danh sách tích hợp.
- **Biến môi trường** chuyển giá trị vào tiến trình khi khởi động. Backstage có thể thay thế placeholder `${TEN_BIEN}` trong tệp cấu hình bằng giá trị của biến tương ứng.
- **Secret** là dữ liệu nhạy cảm như mật khẩu, token, private key hoặc client secret. Secret phải được lưu và phân phối bằng cơ chế quản lý bí mật phù hợp; biến môi trường chỉ là một cách đưa giá trị đó tới tiến trình.

Tách cấu hình khỏi mã nguồn giúp cùng một artifact chạy ở nhiều môi trường. Tách secret khỏi cấu hình công khai giúp giới hạn người và tiến trình có thể đọc credential.

## 2. Các nguồn cấu hình của Backstage

Backstage thường sử dụng `app-config.yaml` làm cấu hình cơ sở. Có thể ghép nhiều tệp cấu hình bằng các tham số `--config`; các tệp được nạp sau có thể ghi đè những giá trị tương ứng từ tệp trước. Điều này cho phép giữ giá trị chung trong cấu hình cơ sở và bổ sung giá trị theo môi trường.

Ví dụ:

```bash
yarn backstage-cli config:check --config app-config.yaml
```

Lệnh trên minh họa một cách gọi kiểm tra cấu hình khi phiên bản Backstage CLI của repository hỗ trợ command và tham số đó. Hãy xem script và CLI thực tế trước khi sử dụng trong dự án.

Một lệnh khởi chạy có thể truyền nhiều tệp cấu hình như sau:

```bash
backstage-cli backend:dev \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Đây là ví dụ về ý tưởng nạp cấu hình theo lớp; command khởi chạy thực tế có thể là script khác được khai báo trong `package.json` hoặc pipeline của repository. Thứ tự tệp rất quan trọng: lớp nạp sau được dùng để override lớp trước theo quy tắc merge của Backstage.

| Nguồn | Mục đích | Ví dụ |
| --- | --- | --- |
| `app-config.yaml` | Giá trị cấu hình cơ sở và mặc định không nhạy cảm | Cấu hình Catalog, route, loại database |
| Tệp cấu hình theo môi trường | Giá trị riêng cho local, staging hoặc production | URL production, endpoint tích hợp |
| Biến môi trường | Giá trị do shell, container hoặc pipeline cấp lúc chạy | `APP_BASE_URL`, `POSTGRES_HOST` |
| Secret manager / secret store | Lưu trữ và phân phối credential | Mật khẩu DB, Git token, OAuth client secret |
| Secret file được mount | Cấp secret dưới dạng tệp chỉ tiến trình được phép đọc | `/run/secrets/postgres-password` |

Tệp cấu hình chứa placeholder vẫn có thể được commit vì placeholder không phải credential thực. Tệp cấu hình chứa giá trị bí mật thực không nên được commit vào repository, kể cả khi tệp có tên `app-config.local.yaml`.

## 3. Thay thế biến môi trường trong app-config.yaml

Backstage hỗ trợ cú pháp `${TEN_BIEN}` để lấy giá trị từ môi trường của tiến trình khi đọc cấu hình. Ví dụ:

```yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Đây là cấu hình minh họa cho một backend dùng PostgreSQL và tích hợp GitHub. Repository có thể dùng database hoặc provider khác. `APP_BASE_URL`, `BACKEND_BASE_URL`, các biến `POSTGRES_*` và `GITHUB_TOKEN` phải được cấp trong môi trường trước khi tiến trình Backstage đọc cấu hình.

Một số nguyên tắc khi sử dụng placeholder:

1. Dùng tên biến có ý nghĩa, nhất quán giữa `app-config.yaml`, container manifest và pipeline.
2. Với biến bắt buộc như `POSTGRES_PASSWORD` hoặc `GITHUB_TOKEN`, hãy để tiến trình báo lỗi rõ ràng nếu thiếu; không tạo giá trị giả hoặc mặc định yếu để ứng dụng tiếp tục chạy.
3. Không đặt credential thực vào YAML. Placeholder chỉ xác định tên biến sẽ được cung cấp ở runtime.
4. Đảm bảo giá trị có kiểu phù hợp với schema cấu hình. Ví dụ, cổng database là số; không biến một trường số thành chuỗi tùy tiện khi schema yêu cầu number.
5. Không in giá trị biến ra log để kiểm tra. Chỉ kiểm tra biến đã được cấp hay chưa và kiểm tra kết nối bằng cách không tiết lộ credential.

Việc thay thế `${TEN_BIEN}` là thao tác nạp cấu hình. Nó không tự tạo secret, không tự kết nối secret manager và cũng không đảm bảo biến môi trường đã được cấp đúng. Trách nhiệm cấp giá trị thuộc shell, nền tảng container, hệ thống CI/CD hoặc công cụ quản lý secret.

## 4. Cấp biến môi trường khi phát triển local

Biến môi trường được truyền vào tiến trình con từ shell hoặc công cụ khởi chạy. Cách khai báo phụ thuộc hệ điều hành và shell đang sử dụng.

**PowerShell trên Windows:**

```powershell
$env:APP_BASE_URL = "http://localhost:3000"
$env:BACKEND_BASE_URL = "http://localhost:7007"
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_USER = "backstage"
$env:POSTGRES_DB = "backstage"

# POSTGRES_PASSWORD và GITHUB_TOKEN được cấp qua secret store
# hoặc quy trình nhập bí mật an toàn của môi trường phát triển.

yarn start
```

**Bash hoặc shell tương thích:**

```bash
export APP_BASE_URL="http://localhost:3000"
export BACKEND_BASE_URL="http://localhost:7007"
export POSTGRES_HOST="127.0.0.1"
export POSTGRES_USER="backstage"
export POSTGRES_DB="backstage"

# POSTGRES_PASSWORD và GITHUB_TOKEN được cấp qua secret store.
yarn start
```

Các lệnh `yarn start` ở đây là ví dụ; hãy dùng script thực tế của repository để khởi động app/backend. Biến được khai báo trong một cửa sổ shell thường chỉ có hiệu lực trong shell đó và các tiến trình con được tạo từ nó. Mở một terminal mới có thể cần cấp lại biến.

Không nhập mật khẩu hoặc token thật trực tiếp vào câu lệnh được lưu trong shell history, không commit script chứa credential và không bật chế độ trace như `set -x` khi chạy bước có secret. Có thể dùng công cụ secret manager của tổ chức hoặc quy trình nhập bí mật được kiểm soát để cấp giá trị cho tiến trình.

### Có nên dùng tệp .env?

Tệp `.env` là một quy ước phổ biến trong nhiều ứng dụng Node.js, nhưng **không nên mặc định rằng Backstage tự đọc mọi tệp `.env`**. Biến chỉ có trong tệp đó khi công cụ khởi chạy hoặc thư viện được cấu hình để nạp nó vào môi trường. Nếu repository có script dùng `dotenv` hoặc một công cụ tương đương, hãy kiểm tra chính xác script đó.

Nếu dùng tệp chứa giá trị local:

- Đưa tệp vào `.gitignore` và xác nhận Git không theo dõi nó.
- Giới hạn quyền đọc trên máy phát triển.
- Chỉ dùng secret thử nghiệm có phạm vi và quyền hạn thấp.
- Không chia sẻ tệp qua chat, issue hoặc log CI.
- Xóa hoặc xoay vòng credential nếu tệp bị lộ.

Tốt hơn hết, dùng secret manager hoặc cơ chế cấp credential riêng của môi trường phát triển khi tổ chức đã cung cấp.

## 5. Đưa secret từ tệp được mount vào tiến trình

Một số nền tảng triển khai cấp secret dưới dạng **tệp** thay vì biến môi trường. Ví dụ Kubernetes có thể mount Secret vào một thư mục chỉ đọc trong container:

```yaml
spec:
  containers:
    - name: backstage-backend
      image: example/backstage-backend:stable
      volumeMounts:
        - name: database-secret
          mountPath: /run/secrets/database
          readOnly: true
  volumes:
    - name: database-secret
      secret:
        secretName: backstage-database
```

Đây là một đoạn trích manifest minh họa. Kubernetes tạo tệp key tương ứng trong thư mục mount theo nội dung Secret. Cần cấu hình quyền truy cập, service account và chính sách lưu trữ secret phù hợp với cụm thực tế.

**Điểm quan trọng:** cú pháp `${POSTGRES_PASSWORD}` của Backstage đọc giá trị biến môi trường. Nó không tự hiểu rằng phải mở `/run/secrets/database/password` để đọc nội dung tệp. Nếu secret được mount dưới dạng file, cần một bước khởi chạy có chủ đích để đưa giá trị vào tiến trình, hoặc phần mã backend sở hữu secret phải đọc tệp theo cơ chế được thiết kế.

Ví dụ entrypoint shell cho một secret dạng một dòng:

```sh
#!/bin/sh
set -eu

secret_file="/run/secrets/database/password"

if [ ! -r "$secret_file" ]; then
  echo "Database secret file is missing or unreadable" >&2
  exit 1
fi

POSTGRES_PASSWORD="$(cat "$secret_file")"
export POSTGRES_PASSWORD

exec yarn start
```

Entrypoint chỉ kiểm tra khả năng đọc tệp, lấy giá trị và chuyển cho tiến trình Backstage. Thông báo lỗi không chứa nội dung secret. Thay `yarn start` bằng command production thật của backend image; đảm bảo image có shell và `cat` hoặc dùng entrypoint tương đương phù hợp với image.

Khi dùng cách này:

- Không bật `set -x`, không echo biến và không ghi nội dung tệp ra log.
- Tệp phải được mount read-only, chỉ user chạy backend được đọc nếu nền tảng hỗ trợ.
- Không tạo bản sao secret trong thư mục source hoặc image layer.
- Xác định cách cập nhật secret và khởi động lại workload để ứng dụng nhận giá trị mới.
- Nếu secret nhiều dòng hoặc chứa ký tự đặc biệt, kiểm tra cách đọc, newline và encoding; ví dụ trên dành cho credential một dòng.

Một lựa chọn khác là để nền tảng inject Secret trực tiếp thành environment variable. Với Kubernetes, cấu hình `env[].valueFrom.secretKeyRef` có thể cấp một key Secret cho biến như `POSTGRES_PASSWORD`. Khi đó Backstage đọc `${POSTGRES_PASSWORD}` mà không cần script đọc file. Chọn cơ chế phù hợp với chính sách bảo mật và vận hành của môi trường.

## 6. Dùng secret manager và pipeline CI/CD

Trong production, secret nên được lưu tại nơi chuyên trách như secret store của nền tảng cloud, Vault hoặc hệ thống quản lý credential do tổ chức vận hành. Pipeline lấy secret theo quyền được cấp và chuyển chúng vào container/runtime khi deploy.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Secret manager] -->|Cấp credential theo quyền| B[CI/CD hoặc orchestrator]
    B -->|Environment variable hoặc secret file| C[Backstage backend runtime]
    D[app-config.yaml có placeholder] --> C
    C -->|Đọc cấu hình và khởi tạo| E[Database / Git provider / DevOps APIs]
    F[Frontend browser] -->|Request đã xác thực| C
```

Ví dụ pipeline có thể khai báo một biến secret được bảo vệ trong phần cấu hình của nền tảng CI, sau đó chuyển nó vào môi trường container. Không đặt giá trị bí mật trực tiếp trong YAML pipeline hoặc command line được lưu trong log.

Một số nguyên tắc vận hành:

1. **Least privilege:** token chỉ có scope cần thiết cho chức năng của plugin; không dùng một token quản trị chung cho Catalog, Scaffolder và mọi tích hợp.
2. **Environment separation:** local, test, staging và production dùng credential riêng; secret production không được dùng trong test thông thường.
3. **Rotation:** có lịch xoay vòng và quy trình cập nhật secret. Nếu ứng dụng đọc cấu hình lúc khởi động, cần rollout/restart phù hợp để tiến trình nhận giá trị mới.
4. **Audit:** theo dõi ai hoặc workload nào truy cập secret, thời điểm truy cập và thao tác cấp quyền, nhưng không ghi giá trị secret vào audit log.
5. **Failure handling:** nếu secret thiếu, hết hạn hoặc bị thu hồi, backend cần báo lỗi có kiểm soát và không trả thông tin credential trong HTTP response.

## 7. Phân biệt cấu hình frontend, backend và secret

Backstage có cả mã chạy trên trình duyệt lẫn mã chạy trong Node.js backend. Giá trị cấu hình cần được phân loại theo nơi sử dụng và mức độ nhạy cảm.

| Loại giá trị | Ví dụ | Nơi được phép sử dụng |
| --- | --- | --- |
| Cấu hình công khai | `app.baseUrl`, tên hiển thị portal, public API URL | Frontend và backend khi cần |
| Cấu hình backend | Host nội bộ, tên database, chế độ kết nối | Backend |
| Secret | DB password, Git token, OAuth client secret, private key | Backend hoặc tiến trình chuyên trách được cấp quyền |

Không đưa secret vào biến build-time của frontend, file JavaScript tĩnh, source map, URL query, HTML hoặc response API mà trình duyệt có thể đọc. Một giá trị được đặt trong `app-config.yaml` không tự động trở thành an toàn; cách schema và frontend config được công bố có thể quyết định giá trị nào được gửi xuống browser.

Với config schema của plugin Backstage, cần khai báo **visibility** đúng cho từng trường theo cơ chế schema được phiên bản đó hỗ trợ. `frontend` dành cho giá trị được phép công khai cho frontend, `backend` dành cho backend và `secret` đánh dấu giá trị nhạy cảm chỉ được backend sử dụng. Kiểm tra schema của plugin và cơ chế config validation khi thêm trường mới; không dựa vào tên trường như `password` để mặc định rằng nó đã được che hoặc giữ kín.

Backend plugin nên đọc cấu hình thông qua config/service được Backstage cung cấp và giới hạn nơi sử dụng secret. Không truyền token vào props React hoặc trả token từ endpoint chỉ để frontend gọi trực tiếp Git provider. Frontend nên gọi backend plugin; backend thực hiện request đặc quyền và trả về dữ liệu đã lọc.

## 8. Ví dụ cấu hình một portal theo môi trường

Giả sử portal có hai môi trường: local và production. Cấu hình cơ sở chứa các giá trị dùng chung và placeholder cho những giá trị do runtime cấp:

```yaml
# app-config.yaml
app:
  title: Developer Portal
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  listen:
    port: 7007
  cors:
    origin: ${APP_BASE_URL}
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Giá trị URL trong local có thể trỏ tới `localhost`; production dùng domain portal và backend đã cấu hình DNS/TLS. Cấu hình database và token được cấp riêng ở từng môi trường. Không nên để cùng một Git token hoặc database password dùng cho mọi môi trường.

Tệp production có thể chỉ ghi đè những giá trị không nhạy cảm hoặc khác biệt theo môi trường, chẳng hạn URL công khai hoặc chế độ triển khai. Credential vẫn được đưa vào bằng secret manager/environment thay vì ghi trực tiếp trong tệp override.

Khi ghép nhiều cấu hình, xác minh rằng các giá trị liên quan khớp nhau: `app.baseUrl` phải là địa chỉ frontend thực tế; `backend.baseUrl` phải là địa chỉ backend mà app sử dụng; `backend.cors.origin` phải cho phép đúng origin của frontend. CORS không thay thế authentication hoặc authorization.

## 9. Kiểm tra cấu hình mà không làm lộ secret

Trước khi khởi động production, kiểm tra cấu hình và sự hiện diện của biến bắt buộc. Có thể dùng command kiểm tra config của Backstage CLI nếu repository có hỗ trợ:

```bash
yarn backstage-cli config:check
```

Lệnh và phạm vi validation phụ thuộc phiên bản CLI, package và schema được cài đặt. Ngoài validation, hãy kiểm tra tiến trình có thể kết nối database/provider bằng health check hoặc smoke test không tiết lộ credential.

**Cách kiểm tra an toàn:**

- Kiểm tra một biến bắt buộc có được đặt hay không bằng điều kiện shell, không in giá trị của nó.
- Xác nhận file secret tồn tại và tiến trình có quyền đọc, chỉ log tên file hoặc trạng thái lỗi.
- Kiểm tra lỗi xác thực từ provider bằng status/mã lỗi và correlation ID, không log request header hoặc body chứa token.
- Giữ log cấu hình ở mức đã lọc; không dump toàn bộ `process.env`, `ConfigReader` hoặc đối tượng connection.
- Kiểm tra `git status` và `.gitignore` để tránh vô tình đưa `.env`, tệp secret hoặc file override nhạy cảm vào commit.

Ví dụ kiểm tra sự hiện diện của biến trong Bash:

```bash
if [ -z "${POSTGRES_PASSWORD:-}" ]; then
  echo "POSTGRES_PASSWORD is not configured" >&2
  exit 1
fi
```

Đoạn kiểm tra chỉ đưa ra trạng thái thiếu biến. Không dùng `echo "$POSTGRES_PASSWORD"`, `printenv` hoặc lệnh dump environment trong log CI.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Backstage báo thiếu biến cấu hình | Shell/container chưa cấp biến hoặc tên placeholder sai | So sánh tên biến trong YAML với cấu hình runtime; kiểm tra sự hiện diện mà không in giá trị |
| Secret file tồn tại nhưng config vẫn báo thiếu biến | Backstage không tự đọc file thành biến môi trường | Dùng `secretKeyRef`, entrypoint đọc file hoặc code đọc file có kiểm soát |
| Chạy local được nhưng container lỗi | Biến chỉ tồn tại trong shell local, chưa được truyền vào container | Kiểm tra environment của container và manifest deployment |
| Cấu hình production bị ghi đè ngoài dự kiến | Thứ tự nạp các tệp `--config` không đúng hoặc giá trị bị override | Kiểm tra danh sách và thứ tự config source |
| Database từ chối kết nối | Host/user/password/database sai, network policy hoặc DB chưa sẵn sàng | Kiểm tra kết nối, secret version, firewall và trạng thái DB; không in password |
| Git provider trả `401` hoặc `403` | Token sai, hết hạn hoặc thiếu scope | Xoay vòng/cấp token đúng quyền và xác nhận backend nhận secret mới |
| Secret vừa cập nhật nhưng ứng dụng vẫn dùng giá trị cũ | Tiến trình giữ config đã nạp lúc khởi động hoặc secret mount chưa cập nhật | Thực hiện rollout/restart theo cơ chế triển khai và xác minh version secret |
| Secret xuất hiện trong log | Debug log hoặc script đã in biến/request header | Loại bỏ log, hạn chế truy cập log, xoay vòng credential đã lộ và kiểm tra lịch sử lưu trữ |
| Giá trị secret bị sai khi đọc từ file | Newline, encoding hoặc nội dung nhiều dòng không được xử lý đúng | Xác nhận định dạng file và cách đọc; kiểm thử bằng secret thử nghiệm |
| Frontend có thể đọc token | Secret bị khai báo/đánh dấu sai visibility hoặc được trả qua API | Chuyển xử lý sang backend, sửa config schema và thu hồi token đã lộ |

### Phân tích một tình huống

Backend chạy local kết nối PostgreSQL thành công, nhưng sau khi deploy lên Kubernetes lại báo thiếu `POSTGRES_PASSWORD`. `app-config.yaml` đã chứa `${POSTGRES_PASSWORD}`, còn Secret đã được tạo trong cluster.

Hãy xác minh từng ranh giới:

1. Secret có đúng namespace với workload không?
2. Pod spec đã khai báo `env.valueFrom.secretKeyRef` hoặc mount Secret volume chưa?
3. Nếu mount file, entrypoint có đọc đúng đường dẫn và export biến trước khi chạy Backstage không?
4. Container chạy bằng user nào và user đó có quyền đọc file không?
5. Tên key Secret và tên biến môi trường có khớp với cách ánh xạ không?

Không cần đọc hoặc in giá trị mật khẩu để trả lời những câu hỏi này. Khi biến đã được cấp, kiểm tra kết nối database bằng health check và log lỗi đã loại bỏ thông tin nhạy cảm.

## 11. Bài thực hành

Thực hành trên môi trường local hoặc staging được phép sử dụng, với credential thử nghiệm có quyền hạn tối thiểu:

1. Mở `app-config.yaml` và xác định các giá trị phụ thuộc môi trường như base URL, database host và Git provider token.
2. Thay giá trị nhạy cảm đang ghi trực tiếp (nếu có trong môi trường thử nghiệm) bằng placeholder `${TEN_BIEN}`; không chỉnh sửa credential production.
3. Cấp các biến không nhạy cảm từ shell và cấp credential qua secret manager hoặc cơ chế secret của môi trường.
4. Khởi chạy Backstage bằng script thực tế của repository; xác nhận backend đọc cấu hình và kết nối được dịch vụ cần thiết.
5. Tạo một secret file thử nghiệm, mount read-only vào container hoặc môi trường mô phỏng, rồi kiểm tra cách entrypoint cấp biến cho tiến trình. Không log nội dung file.
6. Xác nhận secret không xuất hiện trong frontend bundle, HTTP response, Git diff hoặc log.
7. Thay đổi một biến môi trường không nhạy cảm để kiểm tra cấu hình theo môi trường và xác nhận tiến trình nhận đúng giá trị.
8. Xoay vòng credential thử nghiệm, thực hiện restart/rollout cần thiết và xác minh tích hợp hoạt động bằng health check.

Ghi nhận kết quả theo bảng:

| Hạng mục | Nguồn cung cấp | Cách xác minh | Kết quả |
| --- | --- | --- | --- |
| Frontend base URL | Biến môi trường | Kiểm tra URL được cấu hình và truy cập đúng | ... |
| Database password | Secret manager hoặc secret file | Kiểm tra kết nối, không hiển thị password | ... |
| Git provider token | Secret manager / environment | Smoke test tích hợp backend | ... |
| Secret visibility | Backend config schema | Kiểm tra frontend bundle và response | ... |
| Secret rotation | Secret store + rollout | Xác minh backend dùng credential mới | ... |

## 12. Checklist và tiêu chí hoàn thành

Trước khi đưa cấu hình Backstage vào production, hãy xác nhận:

- [ ] `app-config.yaml` chỉ chứa cấu hình cơ sở và placeholder, không chứa secret thực.
- [ ] Tên placeholder khớp với biến được cấp trong local, container và pipeline.
- [ ] Các tệp config được nạp theo đúng thứ tự; giá trị theo môi trường đã được xác minh.
- [ ] Secret được lấy từ secret manager hoặc cơ chế lưu trữ phù hợp, với quyền truy cập tối thiểu.
- [ ] Nếu dùng secret file, entrypoint hoặc code sở hữu secret đọc đúng file; không giả định Backstage tự đọc nội dung file qua `${VAR}`.
- [ ] Secret không được công bố xuống frontend, bundle, source map hoặc endpoint công khai.
- [ ] Config schema khai báo visibility phù hợp và backend plugin chỉ sử dụng secret ở nơi cần thiết.
- [ ] Log, CI output và lỗi HTTP không tiết lộ credential.
- [ ] Có quy trình xoay vòng và restart/rollout để tiến trình nhận secret mới.
- [ ] `.env`, tệp secret và cấu hình local nhạy cảm không bị Git theo dõi.

Người học hoàn thành chủ đề **Cấu hình — Truyền giá trị từ biến môi trường hoặc tệp bí mật** khi có thể giải thích cách Backstage thay thế `${TEN_BIEN}`, tự cấu hình được biến theo môi trường, phân biệt biến môi trường với secret file, và chứng minh credential chỉ đến đúng backend runtime. Đây là nền tảng để tích hợp an toàn Software Catalog, Software Templates, TechDocs, Git provider và các công cụ DevOps trong **DEVOPS_BACKSTAGE**.
