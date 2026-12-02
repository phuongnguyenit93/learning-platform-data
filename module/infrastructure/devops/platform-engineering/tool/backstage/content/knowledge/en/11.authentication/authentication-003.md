# Thiết lập callback URL và môi trường xác thực

## 1. Mục tiêu bài học

Khi lập trình viên đăng nhập vào Backstage, trình duyệt được chuyển tới nhà cung cấp danh tính (Identity Provider — IdP) như GitHub, Google hoặc Microsoft. Sau khi xác thực, IdP chuyển trình duyệt trở lại một endpoint của Backstage để backend hoàn tất luồng đăng nhập. Địa chỉ quay trở lại này là **callback URL**, thường còn được gọi là redirect URI.

Nếu callback URL không khớp với cấu hình của IdP, người dùng có thể gặp lỗi `redirect_uri_mismatch`, `callback URL is invalid`, quay vòng đăng nhập hoặc không hoàn tất được cửa sổ đăng nhập. Khi triển khai qua reverse proxy, Ingress hoặc nhiều domain, lỗi thường xuất phát từ việc nhầm URL frontend, URL backend công khai và cổng backend nội bộ.

Bài học thuộc chương **Xác thực** của module **DEVOPS_BACKSTAGE**. Sau bài này, bạn có thể:

- Phân biệt `app.baseUrl`, `backend.baseUrl` và `backend.listen`.
- Giải thích callback URL và vai trò của nó trong OAuth/OIDC.
- Xác định callback URL cho môi trường local, staging và production.
- Cấu hình provider theo `auth.environment` và quản lý client credentials bằng biến môi trường.
- Thiết kế routing qua reverse proxy/Ingress để callback đến đúng backend.
- Phân biệt đăng nhập Backstage, ánh xạ User entity và quyền gọi API của hệ thống ngoài.
- Chẩn đoán lỗi callback, CORS, HTTPS, state và redirect.

## 2. Phân biệt URL frontend, backend và callback

### 2.1. Frontend URL — `app.baseUrl`

`app.baseUrl` là địa chỉ người dùng mở giao diện Backstage. Ví dụ:

```text
http://localhost:3000
https://portal.example.com
```

Đây là URL của frontend mà trình duyệt nhìn thấy. Trong môi trường phát triển, frontend thường chạy ở port `3000`; trong production, người dùng có thể truy cập qua HTTPS trên port mặc định `443`.

### 2.2. Backend URL — `backend.baseUrl`

`backend.baseUrl` là địa chỉ công khai mà frontend/client dùng để gọi Backstage backend. Các endpoint plugin, trong đó có authentication API, thường nằm dưới prefix `/api`.

Ví dụ:

```text
http://localhost:7007
https://portal.example.com
https://api.portal.example.com
```

Không thêm `/api` vào cuối `backend.baseUrl`; route cụ thể như `/api/auth/github/...` được ghép ở phía client/provider.

Điểm quan trọng đối với callback: **IdP phải gọi được backend qua URL công khai**. Callback thường đi tới `backend.baseUrl`, không phải `app.baseUrl` một cách mặc định. Nếu frontend và backend cùng được công bố dưới một domain, hai giá trị có thể giống nhau; nếu tách domain, callback phải đi đến domain backend.

### 2.3. Backend listen port — `backend.listen`

`backend.listen.port` là cổng process Node.js lắng nghe bên trong máy/container. Giá trị thường dùng khi phát triển là `7007`.

Ví dụ backend ở production có thể lắng nghe:

```yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
```

Trong khi người dùng truy cập qua HTTPS port `443` tại Ingress. Reverse proxy nhận request công khai và chuyển tiếp đến backend port `7007`. Vì vậy, callback URL không nhất thiết phải chứa port nội bộ `7007`.

### 2.4. Bảng phân biệt

| Cấu hình | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `app.baseUrl` | URL frontend người dùng mở | `https://portal.example.com` |
| `backend.baseUrl` | URL backend mà browser/IdP có thể gọi | `https://portal.example.com` |
| `backend.listen.port` | Cổng process backend | `7007` |
| `backend.cors.origin` | Origin frontend được phép gọi backend cross-origin | `https://portal.example.com` |
| `auth.environment` | Tên môi trường dùng để chọn cấu hình provider | `production` |

```mermaid
flowchart TB
    B["Trình duyệt<br/>app.baseUrl"]
    I["Identity Provider"]
    P["Reverse proxy / Ingress<br/>HTTPS :443"]
    BE["Backstage backend<br/>listen :7007"]
    B -->|"Bắt đầu đăng nhập"| P
    P -->|"Chuyển tiếp /api/auth/*"| BE
    BE -->|"Redirect tới IdP"| I
    I -->|"Callback tới backend URL"| P
    P -->|"Forward callback"| BE
    BE -->|"Kết quả xác thực"| B
```

Sơ đồ mô tả luồng logic. Frontend và backend có thể cùng một origin hoặc khác origin; callback vẫn cần đến đúng route authentication của backend.

## 3. Callback URL trong OAuth/OIDC

### 3.1. Vai trò của callback

Callback URL là endpoint mà Identity Provider chuyển trình duyệt trở lại sau khi người dùng hoàn tất hoặc từ chối xác thực. Trong OAuth 2.0/OIDC, URL này thường được gọi là `redirect_uri`.

Một luồng phổ biến:

1. Người dùng nhấn **Sign in** trong Backstage.
2. Frontend khởi động luồng đăng nhập qua auth API của backend.
3. Backend tạo yêu cầu authorization và chuyển trình duyệt tới IdP.
4. Người dùng đăng nhập và đồng ý các quyền được yêu cầu (nếu có).
5. IdP chuyển trình duyệt về callback URL đã đăng ký.
6. Backend nhận authorization response, xác minh state và thực hiện bước trao đổi code/token theo provider.
7. Backstage hoàn tất việc xác thực, tạo thông tin danh tính/token nội bộ theo cấu hình và trả kết quả cho frontend.
8. Frontend sử dụng thông tin xác thực để gọi các API Backstage được phép.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant FE as Backstage frontend
    participant BE as Backstage auth backend
    participant IdP as Identity Provider

    User->>FE: Nhấn Sign in
    FE->>BE: Bắt đầu auth provider
    BE-->>FE: Authorization URL
    FE->>IdP: Redirect / mở popup
    User->>IdP: Đăng nhập và đồng ý
    IdP->>BE: Redirect tới callback URL
    BE->>BE: Kiểm tra state và xử lý code
    BE-->>FE: Kết quả xác thực
    FE-->>User: Hoàn tất đăng nhập
```

Các chi tiết response và cách frontend nhận kết quả phụ thuộc provider, flow và phiên bản Backstage. Sơ đồ thể hiện nguyên tắc: backend phải có endpoint callback đúng địa chỉ mà IdP gửi tới.

### 3.2. Callback URL thường có dạng nào?

Với nhiều auth provider của Backstage, callback cho flow popup có dạng:

```text
<backend.baseUrl>/api/auth/<provider>/handler/frame
```

Ví dụ với GitHub ở local:

```text
http://localhost:7007/api/auth/github/handler/frame
```

Ví dụ production:

```text
https://portal.example.com/api/auth/github/handler/frame
```

Một số provider hoặc flow dùng handler/route khác, chẳng hạn flow redirect thay vì popup. Hãy dùng **callback path được tài liệu của provider Backstage đang cấu hình chỉ định** và đăng ký đúng URL thực tế trong trang quản trị IdP. Không suy đoán rằng mọi provider đều dùng cùng một suffix.

### 3.3. Callback khác endpoint bắt đầu đăng nhập

| Endpoint | Ai gọi? | Mục đích |
| --- | --- | --- |
| Auth start endpoint | Frontend gọi backend | Khởi động luồng đăng nhập |
| IdP authorization endpoint | Trình duyệt truy cập IdP | Đăng nhập/đồng ý quyền |
| Callback handler | IdP chuyển trình duyệt về backend | Nhận kết quả authorization |
| Backstage API sau đăng nhập | Frontend gọi backend | Truy cập Catalog, Scaffolder và plugin |

Không đăng ký URL start endpoint làm callback trong OAuth application. Callback là địa chỉ mà IdP gọi về sau khi authorization hoàn tất.

## 4. Cấu hình xác thực cho môi trường local

### 4.1. Chọn URL local

Một cấu hình phát triển phổ biến:

| Thành phần | Giá trị |
| --- | --- |
| Frontend | `http://localhost:3000` |
| Backend public URL | `http://localhost:7007` |
| Backend listen | `0.0.0.0:7007` hoặc host phù hợp môi trường |
| Callback GitHub popup | `http://localhost:7007/api/auth/github/handler/frame` |
| Frontend origin | `http://localhost:3000` |

Nếu frontend và backend chạy trên cùng máy, trình duyệt có thể gọi cả hai port. Khi chạy trong Docker, cần bảo đảm port backend được publish tới host nếu callback được IdP trả về `localhost:7007`.

### 4.2. Ví dụ `app-config.local.yaml`

```yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

Đây là ví dụ minh họa cho GitHub provider. Biến môi trường chứa client ID/secret phải được cấp cho process backend khi khởi chạy. Không ghi giá trị bí mật thật vào file cấu hình được commit lên Git.

### 4.3. Đăng ký callback trong OAuth application

Trong trang quản trị OAuth application của provider:

1. Tạo hoặc chọn OAuth application dành cho môi trường development.
2. Đặt homepage/application URL theo frontend local nếu provider yêu cầu.
3. Đặt authorization callback URL theo callback handler của Backstage, ví dụ `http://localhost:7007/api/auth/github/handler/frame` cho flow tương ứng.
4. Lưu client ID và client secret vào biến môi trường `AUTH_GITHUB_CLIENT_ID` và `AUTH_GITHUB_CLIENT_SECRET`.
5. Khởi động backend với `auth.environment: development`.
6. Thử đăng nhập và kiểm tra URL callback trong lỗi/Network nếu provider từ chối.

Một số provider có chính sách riêng về localhost, callback path hoặc số lượng redirect URI được đăng ký. Tuân theo yêu cầu của provider đang dùng.

## 5. Cấu hình production qua reverse proxy

### 5.1. Một domain cho portal và API

Mô hình thường gặp là cùng một domain công khai phục vụ frontend và backend API:

```text
https://portal.example.com/
https://portal.example.com/api/*
```

Ví dụ cấu hình:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

Callback GitHub popup khi đó thường là:

```text
https://portal.example.com/api/auth/github/handler/frame
```

Trong cấu hình Ingress/reverse proxy:

- Request tới `/` và các static assets được chuyển tới nơi phục vụ frontend.
- Request tới `/api/*`, đặc biệt `/api/auth/*`, được chuyển tới Backstage backend.
- Proxy giữ nguyên path callback hoặc rewrite theo cấu hình có chủ đích.
- TLS được kết thúc ở Ingress/proxy hoặc backend theo kiến trúc triển khai.
- Backend nhận forwarded host/protocol đúng để tạo redirect URL phù hợp.

Backend vẫn có thể lắng nghe port `7007` trong container. Người dùng và IdP truy cập qua HTTPS `443`; proxy chuyển tiếp tới port nội bộ.

### 5.2. Tách domain frontend và backend

Một số tổ chức triển khai:

```text
Frontend: https://portal.example.com
Backend:  https://api.portal.example.com
```

Cấu hình:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Callback lúc này đi đến backend domain:

```text
https://api.portal.example.com/api/auth/github/handler/frame
```

Vì frontend và backend khác origin, cần cấu hình CORS chính xác. Origin phải khớp scheme, host và port của frontend. Trình duyệt không cho phép frontend HTTPS gọi backend HTTP dưới dạng mixed content; cả hai URL công khai nên dùng HTTPS trong production.

Không cấu hình `backend.baseUrl` thành hostname nội bộ như `http://backstage-backend:7007` nếu callback được IdP gửi từ Internet. Hostname nội bộ chỉ dùng trong mạng giữa proxy và service, không phải địa chỉ callback công khai.

### 5.3. Bản đồ URL và port

| Góc nhìn | Local | Production cùng domain |
| --- | --- | --- |
| Người dùng mở frontend | `http://localhost:3000` | `https://portal.example.com` |
| Backend public URL | `http://localhost:7007` | `https://portal.example.com` |
| Backend listen | `7007` | `7007` nội bộ |
| Cổng công khai | `3000`, `7007` | `443` |
| Callback GitHub popup | `http://localhost:7007/api/auth/github/handler/frame` | `https://portal.example.com/api/auth/github/handler/frame` |
| CORS origin | `http://localhost:3000` | Cùng origin, theo cấu hình |

Các domain và port là ví dụ; thay bằng địa chỉ DNS, TLS và routing thật của tổ chức.

## 6. Chọn môi trường xác thực với `auth.environment`

### 6.1. Vì sao cần môi trường?

Một Backstage deployment có thể cần provider config khác nhau cho development, staging và production. Ví dụ:

- Development dùng OAuth application riêng, callback localhost và tài khoản thử nghiệm.
- Staging dùng domain staging, IdP client riêng và dữ liệu kiểm thử.
- Production dùng domain chính thức, secret được quản lý bởi nền tảng và chính sách đăng nhập chính thức.

`auth.environment` xác định cấu hình môi trường mà Backstage sử dụng trong nhóm provider. Ví dụ:

```yaml
auth:
  environment: staging
  providers:
    github:
      staging:
        clientId: ${AUTH_GITHUB_STAGING_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_STAGING_CLIENT_SECRET}
```

Khi đổi sang `production`, cần có cấu hình provider tương ứng với key `production`. Nếu environment không khớp với block cấu hình đã khai báo, provider có thể không khởi tạo được hoặc báo thiếu cấu hình.

### 6.2. Tổ chức cấu hình theo môi trường

| Môi trường | auth.environment | OAuth application | Callback |
| --- | --- | --- | --- |
| Development | development | Client development | URL localhost |
| Staging | staging | Client staging | Domain staging |
| Production | production | Client production | Domain portal/API production |

Nên dùng client riêng cho từng môi trường nếu provider và chính sách tổ chức cho phép. Việc này giúp tách callback, secret, scope và khả năng thu hồi credential. Nếu provider hỗ trợ nhiều redirect URI, vẫn cần đăng ký từng URL chính xác theo yêu cầu.

### 6.3. Tách cấu hình khỏi secret

Ví dụ cấu hình có thể dùng biến môi trường:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Cấp biến môi trường cho backend từ secret manager của nền tảng triển khai. Không đưa client secret vào frontend bundle, repository, log, ảnh chụp màn hình hoặc ví dụ tài liệu có giá trị thật.

## 7. Provider callback, Sign-in resolver và User entity

### 7.1. Provider xác thực danh tính bên ngoài

Auth provider kết nối Backstage với IdP. Provider thực hiện luồng authorization, nhận callback và lấy thông tin profile/token theo khả năng của provider. Cấu hình client ID/secret và callback URL giúp backend tin cậy đúng OAuth application.

Ví dụ provider GitHub:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Tên provider và cấu hình cụ thể phụ thuộc package backend auth provider được cài trong dự án.

### 7.2. Sign-in resolver ánh xạ tới Catalog User

Xác thực thành công với GitHub chưa tự động xác định người dùng tương ứng với entity nào trong Software Catalog. Backstage cần resolver để ánh xạ thông tin danh tính từ provider sang User entity.

Ví dụ resolver:

```yaml
auth:
  providers:
    github:
      production:
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

Resolver `usernameMatchingUserEntityName` tìm User entity theo username phù hợp với entity name. Resolver khác có thể dựa vào email hoặc claim tùy provider và chính sách tổ chức. Hãy chọn resolver có tính duy nhất và phù hợp dữ liệu Catalog; không dùng email chưa được xác minh làm căn cứ tin cậy nếu provider không bảo đảm thuộc tính đó.

User entity phải được đưa vào Catalog với entity reference nhất quán. Nếu sign-in resolver không tìm được User phù hợp, người dùng có thể xác thực thành công ở IdP nhưng không hoàn tất được bước sign-in vào Backstage.

### 7.3. Authentication không đồng nghĩa authorization

Cần phân biệt:

- **Authentication:** xác định người dùng là ai.
- **Identity resolution:** liên kết danh tính provider với User entity của Backstage.
- **Authorization:** quyết định người dùng được phép làm gì.
- **Ownership:** metadata cho biết entity do User/Group nào chịu trách nhiệm.

Ví dụ, User `linh` đăng nhập qua GitHub và được ánh xạ tới `user:default/linh`. User này có thể là thành viên Group `payments`; điều đó không tự động cấp quyền deploy production hoặc đọc secret. Quyền thao tác cần được cấu hình bằng permission policy và quyền của hệ thống đích.

## 8. Callback URL và tích hợp hệ thống ngoài

### 8.1. Backstage auth khác SCM integration

Cấu hình auth provider phục vụ đăng nhập người dùng. Cấu hình SCM integration phục vụ các hoạt động như đọc repository, đăng ký Catalog location hoặc tạo repository từ Scaffolder. Hai chức năng có thể cùng sử dụng GitHub nhưng có credential và mục đích khác nhau.

| Chức năng | Credential thường dùng | Mục đích |
| --- | --- | --- |
| GitHub sign-in | OAuth client ID/secret | Đăng nhập và nhận thông tin danh tính |
| GitHub integration | Token/app credential phía backend | Đọc repository, discovery và tích hợp SCM |
| Delegated user auth | Access token theo flow/provider hỗ trợ | Gọi API ngoài thay mặt người dùng |

Không lấy OAuth client secret làm GitHub API token và không đưa token backend vào frontend. Cấp scope tối thiểu theo tác vụ.

### 8.2. Callback URL cho nhiều provider

Mỗi provider có thể có quy tắc callback, flow và endpoint riêng. Khi cấu hình thêm Google, Microsoft hoặc provider khác:

1. Cài backend auth provider package tương ứng.
2. Xác định environment config mà deployment sẽ sử dụng.
3. Đọc callback route được provider integration yêu cầu.
4. Đăng ký đúng URL ở IdP application.
5. Cấp client credentials qua secret manager.
6. Kiểm tra redirect URI, scope, state và profile/resolver.
7. Thử đăng nhập ở đúng domain và môi trường.

Không sao chép callback của GitHub sang provider khác nếu tài liệu provider yêu cầu route hoặc flow khác.

## 9. Bảo mật callback và môi trường xác thực

### 9.1. Đăng ký callback chính xác

Callback URL phải khớp các thành phần mà provider kiểm tra:

- Scheme: `http` trong một số môi trường local, `https` trong production.
- Hostname: `localhost`, domain staging hoặc domain production.
- Port: ghi rõ khi không dùng port mặc định.
- Path: đúng callback handler của provider và flow.
- Trailing slash: tuân theo chính xác URI được provider yêu cầu.

`http://portal.example.com/...` khác `https://portal.example.com/...`; `localhost` khác `127.0.0.1`; `/handler/frame` khác `/handler/redirect`. Không dùng wildcard callback rộng nếu provider cho phép đăng ký URL chính xác.

### 9.2. Bảo vệ OAuth state và luồng redirect

OAuth flow dùng tham số state để liên kết authorization response với yêu cầu bắt đầu đăng nhập, giảm nguy cơ request giả mạo. Không bỏ qua hoặc vô hiệu hóa việc kiểm tra state để khắc phục lỗi callback. Nếu provider/flow hỗ trợ PKCE, hãy sử dụng theo cấu hình và khuyến nghị của provider.

Kiểm tra redirect destination để tránh chuyển người dùng tới URL ngoài ý muốn. Chỉ dùng callback đã đăng ký, HTTPS production và cấu hình reverse proxy đáng tin cậy.

### 9.3. Quản lý client secret và token

- Lưu client secret trong secret manager hoặc môi trường runtime của backend.
- Luân chuyển secret khi nghi ngờ bị lộ hoặc theo chính sách tổ chức.
- Không log authorization code, access token, refresh token hoặc client secret.
- Không đưa credential backend vào frontend config hoặc bundle.
- Hạn chế scope theo đúng nhu cầu của provider.
- Tách OAuth client theo môi trường khi phù hợp.
- Bảo vệ endpoint auth qua TLS và các lớp kiểm soát truy cập của backend.

### 9.4. Reverse proxy và forwarded headers

Nếu TLS kết thúc ở Ingress/proxy, backend có thể nhận kết nối HTTP nội bộ. Proxy cần chuyển tiếp thông tin host/protocol gốc một cách chính xác để backend tạo redirect phù hợp. Chỉ tin forwarded headers từ proxy đáng tin cậy theo kiến trúc triển khai; không cho client bên ngoài tự giả mạo header để thay đổi URL redirect.

Đảm bảo proxy chuyển tiếp nguyên vẹn `/api/auth/*`, hỗ trợ phương thức/response cần thiết và không làm mất query parameters của OAuth callback.

## 10. Troubleshooting callback URL

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `redirect_uri_mismatch` | Callback trong request khác callback đăng ký tại IdP | So sánh scheme, host, port và path; cập nhật IdP hoặc Backstage |
| `Callback URL is invalid` | URL chưa được whitelist hoặc sai định dạng theo provider | Kiểm tra cài đặt OAuth application và route callback |
| Browser báo `ERR_CONNECTION_REFUSED` | Callback host/port không truy cập được | Kiểm tra DNS, port mapping, backend process và proxy |
| Callback trả `404` | Proxy không route `/api/auth/*` hoặc sai provider handler | Kiểm tra plugin registration và path forwarding |
| Callback trả `502` | Proxy không kết nối được backend upstream | Kiểm tra Service, targetPort, pod readiness và backend listen |
| Login quay lại portal nhưng không có User | Sign-in resolver không tìm được Catalog User | Kiểm tra resolver, username/email claim và User entity |
| CORS error | Frontend và backend khác origin nhưng CORS sai | So sánh origin scheme/host/port và cấu hình backend CORS |
| Mixed content | Frontend HTTPS gọi backend HTTP | Dùng backend URL HTTPS công khai |
| Hoạt động local nhưng lỗi production | OAuth app vẫn đăng ký callback localhost hoặc environment sai | Kiểm tra `auth.environment`, domain production và OAuth client |
| Login được nhưng gọi GitHub API bị từ chối | Nhầm sign-in credential với SCM/delegated token | Kiểm tra integration credential, delegated auth và scope |
| Callback bị redirect sai host/protocol | Proxy forwarded headers hoặc baseUrl sai | Kiểm tra `backend.baseUrl`, proxy host/proto và routing |

### 10.1. Checklist điều tra

1. Đọc `app.baseUrl` và `backend.baseUrl` của môi trường đang chạy.
2. Xác định callback route thực tế mà provider đang sử dụng.
3. So sánh callback trong OAuth application với URL xuất hiện trong request.
4. Kiểm tra `auth.environment` có khớp block provider config không.
5. Xác nhận backend auth provider đã được đăng ký và lắng nghe.
6. Kiểm tra DNS, TLS, Ingress và route `/api/auth/*`.
7. Xem log backend để phân biệt lỗi state, code exchange, resolver và network.
8. Kiểm tra User entity và sign-in resolver sau khi OAuth hoàn tất.

Không chia sẻ authorization code, token hoặc client secret khi gửi log hỗ trợ. Hãy che các giá trị nhạy cảm trước khi đính kèm log.

## 11. Bài thực hành: cấu hình GitHub sign-in cho local và production

### Bối cảnh

Một nhóm platform muốn lập trình viên đăng nhập Backstage bằng GitHub. Local dùng frontend port `3000`, backend port `7007`; production truy cập tại `https://portal.example.com` qua Ingress.

### Các bước thực hiện

1. Xác nhận backend auth provider GitHub đã được cài và đăng ký trong backend.
2. Tạo OAuth application cho development và đăng ký callback local theo flow đang dùng, ví dụ `http://localhost:7007/api/auth/github/handler/frame`.
3. Cấp client ID/secret qua biến môi trường; không ghi secret vào repository.
4. Cấu hình `app.baseUrl`, `backend.baseUrl`, `backend.listen` và `auth.environment: development`.
5. Cấu hình GitHub sign-in resolver để ánh xạ username sang User entity trong Catalog.
6. Đảm bảo User entity có tên tương ứng và được Catalog ingest.
7. Khởi động Backstage, thử sign-in và quan sát Network/log khi callback.
8. Tạo OAuth application riêng cho production nếu chính sách provider phù hợp; đăng ký callback theo domain công khai.
9. Đặt `app.baseUrl` và `backend.baseUrl` theo topology production; giữ backend listen port nội bộ.
10. Cấu hình Ingress chuyển tiếp `/api/auth/*` đến backend và bảo đảm HTTPS.
11. Cấp production secret qua secret manager; đặt `auth.environment: production`.
12. Đăng nhập trên domain production; xác minh User identity, Catalog API và các tính năng được bảo vệ.

### Tiêu chí hoàn thành

- Frontend và backend URL được xác định đúng theo từng môi trường.
- Callback URL đăng ký tại IdP khớp callback thực tế.
- Backend lắng nghe đúng port và proxy route đúng endpoint.
- Secret không nằm trong repository hoặc frontend bundle.
- OAuth flow hoàn tất và sign-in resolver ánh xạ tới User entity hợp lệ.
- Không nhầm Authentication, Identity resolution, Authorization và SCM integration.
- Có thể giải thích cách chẩn đoán `redirect_uri_mismatch`, CORS, 404 và 502.

### Câu hỏi tự kiểm tra

1. Vì sao callback URL thường dựa trên `backend.baseUrl`?
2. `app.baseUrl` và `backend.listen.port` khác nhau như thế nào?
3. Vì sao callback URL local không dùng được cho production?
4. `auth.environment` chọn cấu hình provider ra sao?
5. Sign-in resolver có vai trò gì sau khi IdP xác thực người dùng?
6. Vì sao OAuth client secret không được đặt trong frontend?
7. Vì sao đăng nhập thành công không đồng nghĩa có quyền deploy?

## 12. Nguyên tắc thiết lập callback URL

- Chọn frontend URL và backend URL đúng theo topology thực tế.
- Đăng ký callback theo đúng scheme, host, port, path và provider flow.
- Dùng HTTPS cho domain production; giữ port backend nội bộ sau reverse proxy.
- Cấu hình `auth.environment` nhất quán với provider environment block.
- Cấp client ID/secret cho backend qua secret manager hoặc biến môi trường.
- Kiểm tra sign-in resolver và User entity sau khi callback thành công.
- Cấu hình CORS khi frontend/backend khác origin.
- Bảo vệ state, redirect, secret và token; không tắt kiểm tra bảo mật để né lỗi.
- Phân biệt đăng nhập Backstage với SCM integration, delegated auth và authorization.

## Tài liệu tham khảo

- [Backstage — Authentication](https://backstage.io/docs/auth/): tổng quan hệ thống xác thực.
- [Backstage — Sign-in Identity Resolution](https://backstage.io/docs/auth/identity-resolver/): lựa chọn resolver và liên kết User entity.
- [Backstage — Configuration](https://backstage.io/docs/conf/): cấu hình môi trường và biến môi trường.
- [Backstage — Deployment](https://backstage.io/docs/deployment/): triển khai backend và frontend qua hạ tầng production.
