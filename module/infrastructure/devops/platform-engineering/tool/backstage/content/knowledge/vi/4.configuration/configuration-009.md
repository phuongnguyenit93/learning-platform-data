# Giữ thông tin xác thực ngoài mã nguồn và gói frontend

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Cấu hình  
> **Mục tiêu:** Xây dựng và vận hành portal Backstage với Software Catalog, metadata sở hữu, Software Templates và TechDocs; bảo vệ credential khi phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal.

## 1. Vì sao credential phải được bảo vệ?

Backstage thường kết nối tới nhiều hệ thống có quyền truy cập quan trọng: GitHub/GitLab, hệ thống CI/CD, Kubernetes, cloud provider, PostgreSQL, dịch vụ xác thực và nền tảng quan sát. Những kết nối này có thể cần token, mật khẩu, client secret, private key hoặc thông tin ký request. Nếu credential bị đưa vào mã nguồn hoặc gói frontend, người không có quyền vẫn có thể lấy được và sử dụng nó để đọc dữ liệu, tạo repository, chạy pipeline, thay đổi hạ tầng hoặc truy cập dữ liệu nội bộ.

Một nguyên tắc phải luôn nhớ:

**Bất cứ dữ liệu nào được gửi tới trình duyệt đều phải được xem là công khai đối với người có thể truy cập portal.** Mã JavaScript đã minify, biến môi trường có tiền tố dành cho frontend, chuỗi đã mã hóa Base64 hay giá trị bị đổi tên đều không tạo ra ranh giới bí mật. Người dùng có thể xem DevTools, source map, network response, bộ nhớ trình duyệt hoặc tải các file tĩnh để tìm dữ liệu.

Credential cần được giữ trong môi trường server hoặc secret manager, chỉ được cấp cho thành phần thực sự cần sử dụng, với quyền tối thiểu và thời hạn phù hợp.

### 1.1. Phân biệt cấu hình công khai và bí mật

Không phải mọi giá trị cấu hình đều là secret. Phân loại đúng giúp đưa thông tin đến đúng nơi:

| Loại dữ liệu | Ví dụ | Có thể gửi tới frontend? |
| --- | --- | --- |
| Cấu hình hiển thị | Tên portal, tiêu đề trang, logo, URL tài liệu công khai | Có, nếu tổ chức chủ ý công khai |
| Địa chỉ dịch vụ | Base URL của backend API hoặc URL công khai của hệ thống tài liệu | Có thể, tùy chính sách và mức độ công khai |
| Metadata nghiệp vụ | Tên component, owner, lifecycle, liên kết Catalog | Có thể hiển thị theo quyền truy cập dữ liệu |
| Credential | GitHub token, OAuth client secret, mật khẩu database, signing key | Không |
| Thông tin xác thực máy chủ | Cookie signing key, session secret, private key, token tích hợp CI/CD | Không |
| Dữ liệu nhạy cảm được truy cập bằng credential | Log nội bộ, thông tin triển khai, dữ liệu người dùng | Chỉ trả về phần đã được xác thực và phân quyền |

Một URL nội bộ có thể không phải credential, nhưng vẫn có thể tiết lộ cấu trúc mạng hoặc thông tin vận hành. Hãy áp dụng chính sách phân loại dữ liệu của tổ chức cho cả cấu hình không phải secret.

### 1.2. Các tình huống rò rỉ thường gặp

- Ghi token trực tiếp vào source code, file YAML hoặc file cấu hình mẫu rồi commit.
- Đặt secret trong biến môi trường được frontend bundler đưa vào JavaScript.
- Trả nguyên cấu hình backend về endpoint mà trình duyệt có thể đọc.
- Đưa secret vào query string, URL, thông báo lỗi, log hoặc telemetry.
- Lưu credential trong localStorage/sessionStorage hoặc gửi nó từ UI tới backend theo cách không cần thiết.
- Đính kèm file .env, file cấu hình local hoặc output debug vào pull request, issue hay artifact build.
- Dùng chung một token quyền cao cho local, staging và production.
- Không thu hồi token sau khi nhân sự rời nhóm hoặc khi có dấu hiệu lộ credential.

## 2. Ranh giới tin cậy giữa frontend, backend và secret manager

Trong portal Backstage, frontend chạy trong trình duyệt của người dùng. Backend chạy trong môi trường do tổ chức vận hành và có thể truy cập secret manager, database hoặc các hệ thống nội bộ. Đây là ranh giới bảo mật quan trọng nhất khi thiết kế tích hợp.

~~~mermaid
flowchart LR
  User["Người dùng"] --> Browser["Trình duyệt<br/>React / Frontend"]
  Browser -->|"Request đã xác thực<br/>không mang secret hệ thống"| Backend["Backstage Backend<br/>Plugin / Module"]
  Backend -->|"Đọc secret theo quyền"| Vault["Secret Manager<br/>hoặc runtime secret"]
  Backend -->|"Token chỉ ở server"| Git["Git Provider"]
  Backend --> CI["CI/CD API"]
  Backend --> DB[("PostgreSQL")]
  Bundle["Frontend bundle<br/>JS / CSS / public config"] -. "Không chứa credential" .-> Browser
  Vault -. "Không cấp trực tiếp cho browser" .-> Browser
~~~

Luồng xử lý đúng thường là:

1. Người dùng đăng nhập portal qua cơ chế xác thực đã cấu hình.
2. Frontend gọi API của Backstage với danh tính/phiên của người dùng.
3. Backend xác thực request, kiểm tra quyền và xác định hành động được phép.
4. Backend lấy credential cần thiết từ cấu hình server hoặc secret manager.
5. Backend gọi Git provider, CI/CD hoặc hệ thống nội bộ.
6. Backend chỉ trả về dữ liệu cần thiết cho giao diện; không trả credential hoặc toàn bộ response nhạy cảm.

Frontend có thể biết URL của API mà nó cần gọi, nhưng không cần biết token máy chủ dùng để gọi GitHub hay mật khẩu kết nối PostgreSQL. Việc giữ token ở backend cũng không thay thế authorization: backend vẫn phải kiểm tra người gọi có được phép thực hiện hành động hay không.

### 2.1. Ví dụ: hiển thị trạng thái pipeline

Giả sử một trang entity hiển thị trạng thái pipeline của component payments-api.

**Thiết kế không an toàn:**

- React nhận Git provider token từ biến môi trường frontend.
- Component gọi trực tiếp API Git provider bằng token dùng chung của portal.
- Người dùng có thể trích token từ bundle hoặc network request và dùng ngoài portal.

**Thiết kế an toàn hơn:**

- React gọi API backend của portal, ví dụ endpoint thuộc plugin tích hợp CI.
- Backend xác định entity và repository đã được liên kết.
- Backend kiểm tra danh tính và chính sách truy cập.
- Backend lấy credential của integration từ secret store.
- Backend gọi API bên ngoài, chuẩn hóa kết quả và trả về trạng thái pipeline cần hiển thị.

Nếu người dùng không có quyền xem thông tin của repository, backend phải từ chối request dù credential máy chủ có thể đọc được repository đó. Token của portal không được trở thành cách vượt qua chính sách phân quyền của tổ chức.

## 3. Quản lý cấu hình Backstage theo môi trường

Backstage dùng các file cấu hình như app-config.yaml và có thể kết hợp thêm file cấu hình theo môi trường hoặc cấu hình local. Cấu hình có thể chứa giá trị công khai, endpoint, tùy chọn plugin và tham chiếu tới biến môi trường. File được commit nên chỉ chứa thông tin có thể chia sẻ với người có quyền đọc repository.

Một cách tổ chức phổ biến:

| Nguồn cấu hình | Mục đích | Quy tắc |
| --- | --- | --- |
| app-config.yaml | Giá trị mặc định và cấu hình chung của ứng dụng | Chỉ chứa giá trị không bí mật hoặc placeholder biến môi trường |
| app-config.local.yaml | Override dành cho máy lập trình viên | Không commit; bảo vệ quyền truy cập trên máy |
| app-config.production.yaml | Cấu hình riêng cho môi trường production | Có thể quản lý trong repository nếu không chứa secret; secret được inject lúc chạy |
| Environment variables | Cung cấp giá trị theo tiến trình/môi trường | Được cấp qua shell, CI/CD hoặc orchestrator; không ghi ra log |
| Secret manager | Lưu, phân phối, xoay vòng và thu hồi credential | Phân quyền theo workload/identity, audit và rotation |

Thứ tự nạp và cách override file phải theo lệnh khởi chạy và phiên bản Backstage của repository. Không giả định rằng file có hậu tố production tự động được nạp nếu deployment chưa cấu hình sử dụng nó.

### 3.1. Ví dụ cấu hình an toàn

Ví dụ sau minh họa cấu hình backend dùng PostgreSQL và GitHub integration. Các giá trị credential là placeholder được thay thế trong môi trường chạy:

~~~yaml
backend:
  baseUrl: https://backstage.example.internal
  listen:
    port: 7007
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Trong ví dụ:

- POSTGRES_HOST, POSTGRES_PORT, POSTGRES_USER và POSTGRES_DB là tham số kết nối theo môi trường.
- POSTGRES_PASSWORD là credential; phải được cấp từ secret store hoặc secret injection.
- GITHUB_TOKEN là token tích hợp phía server; không đưa nó vào React component hoặc frontend config.
- backend.baseUrl là địa chỉ backend, không phải mật khẩu. Tuy nhiên, địa chỉ vẫn phải phù hợp với DNS, TLS và mô hình mạng của môi trường.

Cú pháp thay thế biến môi trường trong file cấu hình cho phép repository giữ placeholder trong khi tiến trình nhận giá trị thật từ môi trường. Cần kiểm tra hành vi khi biến bị thiếu theo phiên bản/cấu hình đang dùng; credential bắt buộc không nên có giá trị mặc định giả hoặc fallback yếu khiến ứng dụng khởi động với quyền không mong muốn.

Không ghi giá trị thật vào ví dụ tài liệu, README, ảnh chụp màn hình hoặc file cấu hình dùng trong kiểm thử. File cấu hình đã được thay placeholder thành secret vẫn phải được coi là dữ liệu nhạy cảm.

### 3.2. Cấp biến môi trường khi phát triển local

Trong PowerShell, có thể đặt biến cho phiên terminal hiện tại:

~~~powershell
$env:GITHUB_TOKEN = "<token-local-do-secret-store-cap>"
$env:POSTGRES_PASSWORD = "<mat-khau-local>"
yarn start
~~~

Trong shell kiểu Bash:

~~~bash
export GITHUB_TOKEN="<token-local-do-secret-store-cap>"
export POSTGRES_PASSWORD="<mat-khau-local>"
yarn start
~~~

Đây chỉ là minh họa cách cung cấp biến cho tiến trình. Không thay token thật vào lệnh được lưu trong lịch sử shell dùng chung hoặc ảnh chụp terminal. Khi kết thúc, đóng terminal hoặc xóa biến khỏi phiên nếu môi trường yêu cầu.

Nếu nhóm dùng file .env cho local, phải xác nhận công cụ khởi chạy có nạp file đó. Node.js và Backstage không nên được giả định tự động nạp mọi file .env chỉ vì file tồn tại. Cấu hình loader phải rõ ràng, và .env chứa giá trị thật cần nằm trong .gitignore.

Ví dụ .gitignore:

~~~gitignore
.env
.env.*
!.env.example
app-config.local.yaml
~~~

File .env.example chỉ chứa tên biến và giá trị giả:

~~~dotenv
GITHUB_TOKEN=replace-with-local-token
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=backstage
POSTGRES_PASSWORD=replace-with-local-password
POSTGRES_DB=backstage
~~~

Không dùng token thật trong .env.example. Kiểm tra quy tắc ignore bằng git status --short trước khi commit.

### 3.3. Cấu hình theo môi trường

Development, test, staging và production nên có credential riêng. Ví dụ, token của môi trường development chỉ được phép truy cập repository thử nghiệm; token production chỉ được cấp cho workload production cần dùng. Không sao chép credential từ production về máy lập trình viên.

Có thể tách cấu hình không nhạy cảm theo file:

~~~yaml
# app-config.production.yaml (minh họa cấu hình không bí mật)
backend:
  baseUrl: https://backstage.example.internal
  listen:
    port: 7007
app:
  baseUrl: https://backstage.example.internal
~~~

Secret vẫn được inject riêng tại runtime. Việc tách file giúp cấu hình endpoint rõ ràng, nhưng không làm cho secret trong file trở nên an toàn. Hãy kiểm tra chính xác các file --config được dùng trong lệnh start/build/deploy và tránh nạp nhầm file local vào production.

## 4. Không đưa secret vào frontend config hoặc bundle

Frontend của Backstage cần một số cấu hình để hiển thị giao diện và gọi API, ví dụ tên portal, URL backend hoặc thông tin tích hợp công khai. Plugin cần xác định rõ trường nào được phép hiển thị trên trình duyệt.

### 4.1. Hiểu visibility của cấu hình

Backstage sử dụng config schema để mô tả cấu trúc và phạm vi sử dụng của cấu hình. Với config schema của ứng dụng/plugin, cần phân loại rõ giá trị nào được phép hiển thị ở frontend, giá trị nào chỉ dùng ở backend và giá trị nào là secret. Cách khai báo schema và cơ chế kiểm tra phụ thuộc hệ thống plugin/phiên bản đang dùng; hãy tuân thủ schema của package và kiểm tra cấu hình frontend thực tế mà app cung cấp.

Một số nguyên tắc:

- Chỉ đánh dấu cấu hình là frontend-visible khi trình duyệt thực sự cần nó.
- Credential, private key, database password và token tích hợp phải thuộc phạm vi secret/backend theo schema phù hợp.
- Không dựa vào tên như privateToken, hiddenPassword hoặc việc đặt key dưới backend để thay thế việc xác định visibility đúng.
- Kiểm tra kết quả cấu hình mà frontend nhận được sau build và khi chạy; không chỉ đọc file YAML nguồn.
- Nếu plugin tự tạo endpoint cấu hình hoặc endpoint debug, kiểm tra endpoint đó không trả dữ liệu bí mật.

Ví dụ cấu hình frontend có thể chứa URL công khai:

~~~yaml
app:
  title: Developer Portal
  baseUrl: https://backstage.example.internal

backend:
  baseUrl: https://backstage.example.internal
~~~

Không thêm token vào phần app hoặc một object mà frontend plugin đọc được. Cấu hình dưới đây là ví dụ **không an toàn**:

~~~yaml
app:
  integrations:
    github:
      token: "ghp_DO_NOT_PUT_A_REAL_TOKEN_HERE"
~~~

Không sửa ví dụ thành token thật. Nếu frontend cần hiển thị dữ liệu từ GitHub, hãy gọi backend endpoint có xác thực và phân quyền; để backend dùng integration credential.

### 4.2. Các biến môi trường frontend không phải secret store

Nhiều bundler thay thế biến môi trường tại thời điểm build và đưa giá trị vào JavaScript tĩnh. Những tên biến theo quy ước như REACT_APP_*, VITE_* hoặc các cơ chế expose tương đương thường được thiết kế để cung cấp cấu hình công khai cho client. Đưa token vào biến loại này có thể làm token xuất hiện trong bundle.

Không sử dụng những cách sau để “ẩn” secret:

- Đổi tên biến thành VITE_PRIVATE_TOKEN hoặc REACT_APP_SECRET.
- Base64, đảo chuỗi, chia chuỗi thành nhiều đoạn hoặc mã hóa bằng khóa được nhúng trong cùng bundle.
- Đọc token từ file JSON được phục vụ cùng frontend.
- Lưu token trong localStorage, sessionStorage hoặc cookie có thể đọc bằng JavaScript khi token đó không cần thuộc client.
- Dùng source map private như biện pháp duy nhất để bảo vệ secret.

Nếu một cấu hình phải được gửi tới trình duyệt để React sử dụng, hãy giả định người dùng có thể đọc và sửa nó. Không để quyền truy cập vào hệ thống nội bộ phụ thuộc vào việc frontend “giấu” một giá trị.

## 5. Backend sử dụng credential theo nguyên tắc least privilege

Backend plugin hoặc module là nơi phù hợp để thực hiện lời gọi cần credential máy chủ. Tuy nhiên, chỉ chuyển token từ frontend sang backend là chưa đủ. Cần xác định danh tính người gọi, quyền hành động, phạm vi tài nguyên và giới hạn tần suất.

### 5.1. Ví dụ xử lý token ở server

Ví dụ Node.js tối giản sau chỉ minh họa vị trí đọc credential và gửi request từ backend. Trong dự án Backstage thực tế, ưu tiên các integration/service API chính thức mà phiên bản dự án cung cấp để tái sử dụng cấu hình host, token, logging và xử lý lỗi:

~~~typescript
async function readRepositoryStatus(): Promise<unknown> {
  const token = process.env.GITHUB_TOKEN;

  if (!token) {
    throw new Error('Missing server-side GitHub credential');
  }

  const response = await fetch(
    'https://api.github.com/repos/example-org/payments-api',
    {
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/vnd.github+json',
      },
      signal: AbortSignal.timeout(5000),
    },
  );

  if (!response.ok) {
    throw new Error('Git provider request failed: HTTP ' + response.status);
  }

  return response.json();
}
~~~

Ví dụ chưa phải implementation đầy đủ cho production: endpoint, repository và quyền truy cập phải được lấy từ dữ liệu đã xác thực/được kiểm soát; cần xử lý rate limit, retry phù hợp, schema validation, timeout, cancellation và log an toàn. Không trả object chứa token về frontend.

Một API backend tốt nên:

1. Xác thực request và lấy danh tính người dùng từ cơ chế identity của Backstage.
2. Kiểm tra quyền đọc/thực thi với tài nguyên cụ thể.
3. Xác thực tham số đầu vào; tránh để người gọi tùy ý truyền URL dẫn tới SSRF hoặc truy cập host nội bộ.
4. Chọn credential phù hợp từ integration/secret store ở server.
5. Gọi dịch vụ ngoài với timeout và giới hạn retry.
6. Chỉ trả trường dữ liệu cần thiết.
7. Ghi log có request ID và kết quả tổng quát; loại bỏ authorization header, token, password và nội dung bí mật.

### 5.2. Credential dùng chung và danh tính người dùng

Một số tích hợp dùng service account/token của portal; một số luồng có thể dùng credential đại diện người dùng hoặc token theo người dùng. Cần chọn đúng mô hình:

- **Service credential:** tiện cho tác vụ nền và tích hợp máy chủ, nhưng quyền thường rộng hơn một người dùng đơn lẻ. Backend phải áp dụng authorization riêng.
- **User delegated credential:** hành động được thực hiện trong phạm vi quyền người dùng đã cấp. Cần quản lý consent, token lifetime, refresh token và thu hồi.
- **Workload identity:** workload backend nhận quyền từ nền tảng chạy ứng dụng thay vì lưu một khóa tĩnh lâu dài. Ưu tiên khi hệ sinh thái hạ tầng hỗ trợ.

Không dùng một credential quyền quản trị cho mọi plugin và mọi thao tác. Một plugin chỉ đọc trạng thái pipeline không nên có quyền xóa repository hoặc sửa quyền tổ chức.

## 6. Cấp phát secret trong CI/CD và hạ tầng

Secret phải được đưa tới đúng workload ở thời điểm chạy. Quy trình build và deploy cần tránh ghi credential vào artifact hoặc log.

### 6.1. CI/CD protected variables

Trong pipeline:

- Lưu secret trong cơ chế secret/protected variable của nền tảng CI/CD.
- Giới hạn job, branch, environment và người có quyền đọc secret.
- Không in toàn bộ environment, không bật debug chứa request header, không truyền secret qua command-line argument nếu có lựa chọn an toàn hơn.
- Không đưa secret vào build arg hoặc Docker image layer khi nó không phải dữ liệu build công khai.
- Tách credential cho build, deploy và runtime; mỗi giai đoạn chỉ nhận quyền cần thiết.
- Dùng masking của CI như lớp giảm rủi ro, không xem đó là bảo đảm tuyệt đối.
- Kiểm tra log và artifact sau mỗi lần thay đổi pipeline.

Nếu frontend build là artifact tĩnh, chỉ truyền cấu hình công khai vào bước build. Secret cần cho backend runtime phải được cấp ở môi trường chạy backend sau khi image được triển khai.

### 6.2. Kubernetes Secret

Kubernetes Secret có thể được mount thành file hoặc đưa vào environment variable của container. Ví dụ cấu trúc minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: backstage-runtime
  namespace: backstage
type: Opaque
stringData:
  GITHUB_TOKEN: replace-outside-git
  POSTGRES_PASSWORD: replace-outside-git
~~~

Manifest trên chỉ minh họa cấu trúc; không commit giá trị thật vào repository. Với môi trường thật, secret nên được tạo/cập nhật bởi secret manager, External Secrets Operator, CSI driver hoặc quy trình triển khai được bảo vệ. Nếu dùng manifest mã hóa, phải quản lý khóa giải mã riêng và hạn chế người có thể truy cập.

**Lưu ý:** Kubernetes Secret không tự động đồng nghĩa với dữ liệu được mã hóa an toàn ở mọi nơi. Giá trị biểu diễn Base64 không phải mã hóa. Cần bật encryption at rest cho dữ liệu lưu trong etcd, giới hạn RBAC, bảo vệ backup, kiểm soát quyền đọc secret và audit các thao tác truy cập.

Không mount toàn bộ secret vào mọi container. Chỉ container backend/plugin cần credential mới được cấp. Frontend static server không cần GitHub token hoặc mật khẩu database.

### 6.3. Secret manager và workload identity

Ở quy mô tổ chức, cân nhắc các giải pháp như HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager hoặc hệ thống tương đương. Tên sản phẩm không quyết định mức độ an toàn; cách cấu hình policy và identity mới quan trọng.

Một luồng tốt:

1. Pod hoặc workload được xác thực bằng identity của nền tảng.
2. Secret manager xác định workload được phép đọc secret nào.
3. Workload nhận secret trong thời gian cần thiết.
4. Credential được dùng ở server và không được log.
5. Audit ghi nhận workload/identity và hành động truy cập.
6. Credential được xoay vòng hoặc thu hồi theo lịch/chính sách.

Khi có hỗ trợ, workload identity giúp tránh phải lưu một credential bootstrap dài hạn trong cấu hình. Nếu vẫn cần secret tĩnh, giới hạn phạm vi, đặt thời hạn, theo dõi truy cập và lập kế hoạch rotation.

## 7. Xoay vòng, thu hồi và xử lý sự cố lộ credential

Credential có thể bị lộ do commit nhầm, log, máy lập trình viên bị xâm nhập hoặc quyền truy cập thay đổi. Xóa dòng token khỏi commit mới không làm token cũ mất hiệu lực; token đã xuất hiện trong lịch sử Git hoặc artifact phải được xem là đã lộ.

### 7.1. Quy trình rotation

Một quy trình rotation có kiểm soát thường gồm:

1. Tạo credential mới với scope tối thiểu và thời hạn phù hợp.
2. Cấp credential mới cho secret manager hoặc hệ thống triển khai.
3. Deploy/reload workload theo cách có thể kiểm soát; xác nhận backend sử dụng credential mới.
4. Kiểm tra các luồng tích hợp quan trọng và log lỗi xác thực.
5. Thu hồi credential cũ sau khi xác nhận không còn workload phụ thuộc.
6. Ghi lại thời điểm, owner, phạm vi và kết quả rotation.

Nếu nhà cung cấp hỗ trợ hai credential đồng thời, dùng giai đoạn chuyển tiếp để tránh gián đoạn. Nếu credential bị lộ đang có quyền cao, ưu tiên thu hồi/disable ngay theo quy trình ứng cứu; không trì hoãn chỉ để chờ deploy hoàn hảo.

### 7.2. Khi phát hiện secret trong Git hoặc frontend bundle

- Thu hồi hoặc rotate secret ngay theo mức độ ảnh hưởng.
- Xác định credential cho phép truy cập tài nguyên nào, trong khoảng thời gian nào.
- Kiểm tra audit log của Git provider, CI/CD, cloud và hệ thống bị truy cập.
- Gỡ secret khỏi mã nguồn và lịch sử theo quy trình tổ chức; vẫn coi credential cũ là đã bị lộ.
- Xóa/thu hồi artifact frontend có chứa secret và triển khai bản đã sửa.
- Kiểm tra cache/CDN, source map, log build, image registry và backup có chứa dữ liệu cũ.
- Chạy secret scanning để tìm các bản sao khác.
- Ghi nhận sự cố, nguyên nhân gốc và biện pháp ngăn lặp lại.

Không chỉ xóa secret khỏi file hiện tại rồi kết luận sự cố đã được xử lý. Credential phải được thu hồi; các bản sao đã phát hành phải được đánh giá.

## 8. Kiểm tra cấu hình và phát hiện rò rỉ

Bảo vệ secret cần có kiểm tra ở nhiều thời điểm: trước commit, trong CI, khi build, khi deploy và lúc portal đang chạy.

### 8.1. Trước khi commit

Kiểm tra thay đổi:

~~~bash
git status --short
git diff --check
git diff -- .
~~~

Tìm các file cấu hình local hoặc .env bị stage nhầm:

~~~bash
git status --short
git diff --cached --name-only
~~~

Có thể dùng secret scanner như Gitleaks hoặc công cụ tương đương để quét working tree và lịch sử commit. Scanner có thể báo false positive hoặc bỏ sót định dạng mới, nên cần review phát hiện và kết hợp policy bảo vệ credential của nhà cung cấp.

### 8.2. Kiểm tra frontend artifact

Sau build, kiểm tra các file frontend tĩnh, source map, runtime config endpoint và response mà browser tải về. Tìm các mẫu credential, tên biến nhạy cảm và giá trị test đã biết. Có thể tìm bằng rg trong thư mục build nếu công cụ có sẵn, nhưng kết quả tìm kiếm từ khóa không thay thế việc kiểm tra thủ công và secret scanning.

Một checklist kiểm tra frontend:

- Bundle không chứa token, password, private key hoặc client secret.
- Không có file .env, app-config.local.yaml hoặc config server được copy vào thư mục public.
- Endpoint cấu hình chỉ trả các giá trị frontend được phép xem.
- Source map và artifact debug được phát hành theo chính sách.
- Network request từ browser không gửi service token của backend.
- Error message không phản chiếu secret hoặc response nhạy cảm.

### 8.3. Kiểm tra runtime và log

- Khởi động backend với credential hợp lệ; xác nhận tích hợp hoạt động.
- Khởi động trong môi trường thiếu credential bắt buộc; ứng dụng phải báo lỗi rõ ràng, không âm thầm dùng credential mặc định yếu.
- Dùng credential sai hoặc hết hạn; kiểm tra log không in token.
- Gọi endpoint bằng người dùng không đủ quyền; xác nhận backend trả kết quả từ chối phù hợp.
- Kiểm tra timeout, rate limit và lỗi provider.
- Kiểm tra secret manager audit log và quyền đọc secret của workload.

Với Backstage, chạy lệnh kiểm tra cấu hình/schema và các script kiểm thử do repository cung cấp. Tên lệnh, schema plugin và cách nạp config cần theo phiên bản Backstage đang khóa; đừng bỏ qua cảnh báo cấu hình chỉ vì portal khởi động được.

## 9. Bài thực hành: tích hợp Git provider mà không lộ token

### Mục tiêu

Thêm một khả năng hiển thị thông tin repository của payments-api trên portal. Backend dùng credential Git provider; frontend chỉ nhận trạng thái và metadata cần hiển thị.

### Bước 1 — Chuẩn bị cấu hình

- Tạo một token dành riêng cho lab với quyền chỉ đọc repository thử nghiệm.
- Lưu token trong secret manager hoặc biến môi trường local.
- Đưa placeholder ${GITHUB_TOKEN} vào cấu hình backend.
- Đảm bảo file local chứa secret không được Git track.

### Bước 2 — Xây dựng backend flow

- Tạo hoặc cấu hình endpoint tích hợp phù hợp với kiến trúc Backstage của repository.
- Xác thực request và xác định danh tính người dùng.
- Kiểm tra quyền đọc entity/repository.
- Lấy token phía server.
- Gọi Git provider với timeout.
- Chuẩn hóa response thành các trường cần thiết như repository name, default branch và trạng thái kiểm tra.

Không trả token, authorization header hoặc toàn bộ response không cần thiết cho frontend.

### Bước 3 — Xây dựng frontend

- React gọi API của Backstage backend.
- Hiển thị loading, success, empty và error state.
- Không đọc token từ config frontend hoặc biến môi trường dành cho bundler.
- Dùng thông báo lỗi không tiết lộ credential hoặc chi tiết nội bộ.

### Bước 4 — Kiểm chứng

- Mở DevTools và kiểm tra Network, Sources và response config.
- Tìm token test đã biết trong thư mục bundle.
- Xác nhận request browser chỉ gọi backend endpoint và không mang Git provider token.
- Thử bằng user không có quyền; backend phải từ chối.
- Thử token hết hạn; UI hiển thị lỗi phù hợp, log không chứa token.
- Xóa credential local, cấp lại và chạy lại lab để luyện quy trình rotation.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Secret không được commit | git status, diff và secret scan không phát hiện credential |
| Secret chỉ có ở server | Frontend bundle/config/network không chứa token |
| Backend dùng credential đúng cách | Tích hợp đọc repository hoạt động bằng token scope tối thiểu |
| Authorization được thực thi | User không đủ quyền bị từ chối |
| Lỗi được xử lý an toàn | Timeout/401/403 không làm lộ token trong response hoặc log |
| Có thể rotation | Thay token qua secret source và xác nhận workload sử dụng giá trị mới |

## 10. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Commit token vào app-config.yaml | Credential nằm trong lịch sử Git và có thể lan sang clone/fork | Thay bằng placeholder môi trường; rotate token đã lộ |
| Đưa token vào VITE_* hoặc REACT_APP_* | Token có thể xuất hiện trong frontend bundle | Chuyển lời gọi sang backend |
| Nghĩ Base64 là mã hóa | Ai có dữ liệu đều có thể decode | Dùng secret manager và cơ chế mã hóa/phân quyền phù hợp |
| Chỉ xóa token khỏi commit mới | Lịch sử cũ và artifact vẫn chứa token; token vẫn hoạt động | Thu hồi/rotate và xử lý bản sao bị ảnh hưởng |
| Dùng một token admin cho mọi plugin | Một lỗi có thể gây ảnh hưởng diện rộng | Tách token theo workload, scope và môi trường |
| Trả config server qua API debug | Người dùng có thể đọc secret | Chỉ trả allowlist cấu hình công khai |
| Ghi request header vào log | Token bị sao chép sang hệ thống log | Redact authorization/cookie và secret fields |
| Coi Kubernetes Secret là an toàn mặc định | RBAC, etcd, backup hoặc log vẫn có thể làm lộ dữ liệu | Encryption at rest, RBAC tối thiểu, audit và secret manager |
| Tin rằng frontend ẩn nút là đủ phân quyền | Người dùng có thể gọi backend endpoint trực tiếp | Kiểm tra authorization tại backend |
| Dùng cùng credential cho dev và production | Rò rỉ môi trường thử nghiệm ảnh hưởng production | Tách identity và credential theo môi trường |

## 11. Checklist vận hành

Trước khi đưa một tích hợp Backstage lên môi trường dùng chung, hãy xác nhận:

- [ ] Repository không chứa credential thật trong source, YAML, JSON, tài liệu hoặc file ví dụ.
- [ ] .env và file cấu hình local đã được ignore; .env.example chỉ chứa placeholder.
- [ ] Cấu hình server dùng biến môi trường hoặc secret manager theo môi trường.
- [ ] Config schema phân loại đúng dữ liệu frontend, backend và secret.
- [ ] Frontend bundle, source map, runtime config và network response không có secret.
- [ ] Backend kiểm tra authentication và authorization cho từng thao tác.
- [ ] Token có scope tối thiểu, tách theo môi trường và workload.
- [ ] CI/CD không in secret vào log hoặc đưa secret runtime vào image.
- [ ] Kubernetes RBAC và quyền đọc secret được giới hạn; dữ liệu lưu trữ/backup được bảo vệ.
- [ ] Có timeout, xử lý lỗi và log redaction cho tích hợp ngoài.
- [ ] Có owner, lịch rotation, quy trình thu hồi và hướng dẫn ứng cứu khi lộ credential.
- [ ] Secret scanning và kiểm tra artifact là một phần của quy trình review/release.

## Tài liệu tham khảo

- [Backstage documentation](https://backstage.io/docs/): hướng dẫn cấu hình ứng dụng, backend, frontend system và plugin; luôn chọn tài liệu phù hợp với phiên bản đang dùng.
- [Backstage configuration](https://backstage.io/docs/conf/): hệ thống cấu hình, config schema và cách quản lý giá trị cấu hình.
- [Backstage integrations](https://backstage.io/docs/integrations/): cấu hình tích hợp với Git provider.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): cách cung cấp Secret cho workload và các lưu ý bảo mật.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời, lưu trữ, phân quyền và rotation của secret.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): bảo vệ pipeline và thông tin xác thực trong CI/CD.

> **Lưu ý:** Các ví dụ YAML và code nhằm giải thích nguyên tắc. Cấu trúc config schema, integration API, frontend visibility và lệnh kiểm tra có thể khác giữa các phiên bản Backstage. Trước khi áp dụng, đối chiếu với dependency và tài liệu của phiên bản được repository sử dụng. Không đưa secret thật vào ví dụ, commit, issue hoặc nội dung kiểm thử.
