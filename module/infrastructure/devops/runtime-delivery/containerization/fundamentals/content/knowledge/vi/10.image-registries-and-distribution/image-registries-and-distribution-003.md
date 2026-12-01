# Đăng nhập registry và quản lý credential bằng credential store

Để pull image riêng tư hoặc push image lên registry, Docker CLI cần thông tin xác thực phù hợp với registry đó. Lệnh **docker login** thiết lập phiên xác thực và lưu thông tin đăng nhập theo cấu hình của Docker CLI. Credential store hoặc credential helper giúp lưu token trong kho bí mật của hệ điều hành thay vì để thông tin nhạy cảm trong file cấu hình Docker. Quản lý credential đúng cách giúp tránh lộ mật khẩu, phân quyền theo nhu cầu và duy trì quy trình build, pull, push an toàn.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào đăng nhập registry, cách Docker lưu credential, cấu hình credential store/helper, xử lý nhiều registry và áp dụng quy trình xác thực an toàn trong máy phát triển lẫn CI/CD.

## 1. Registry authentication dùng để làm gì?

Container registry là dịch vụ lưu trữ và phân phối image. Registry có thể công khai hoặc yêu cầu xác thực. Khi truy cập repository riêng tư, client phải chứng minh danh tính và có quyền phù hợp với hành động cần thực hiện.

Các thao tác thường cần credential:

- **Pull:** tải manifest và layer của image từ registry.
- **Push:** tải manifest và layer mới lên repository.
- **Tra cứu repository riêng tư:** đọc metadata hoặc manifest theo quyền được cấp.
- **Build từ image nền riêng tư:** builder cần xác thực để lấy base image.
- **Build và push image:** quy trình build cần quyền đọc image đầu vào và quyền ghi image đầu ra.

Đăng nhập registry không đồng nghĩa đăng nhập vào Docker Engine, máy chủ host hoặc ứng dụng đang chạy trong container. Credential được dùng cho các yêu cầu registry tương ứng của Docker CLI và các công cụ tích hợp với cấu hình xác thực đó.

Quyền xác thực thường được giới hạn theo registry, repository và hành động. Một token chỉ có quyền pull không nhất thiết có thể push. Đăng nhập thành công chứng minh credential được chấp nhận ở thời điểm đó; nó không đảm bảo tài khoản có đủ quyền với mọi repository.

## 2. Đăng nhập registry bằng docker login

Cú pháp cơ bản:

~~~bash
docker login [OPTIONS] [SERVER]
~~~

Đăng nhập Docker Hub:

~~~bash
docker login
~~~

Đăng nhập một registry riêng:

~~~bash
docker login registry.example.com
~~~

Nếu registry chạy trên cổng riêng, ghi cả hostname và port:

~~~bash
docker login registry.example.com:5000
~~~

Đối số SERVER là địa chỉ registry, không phải đường dẫn repository hoặc URL đầy đủ có /v2/. Ví dụ **registry.example.com:5000** là địa chỉ hợp lệ; **registry.example.com/team/app** là tên repository/image, không phải server để truyền cho docker login.

Sau khi xác thực thành công, Docker lưu credential hoặc token theo cơ chế cấu hình. Các lệnh pull và push sau đó có thể sử dụng credential đã lưu:

~~~bash
docker pull registry.example.com/team/api:1.2
docker push registry.example.com/team/api:1.2
~~~

Tài khoản cần có quyền tương ứng với repository **team/api**. Registry có thể áp dụng quyền ở cấp project, namespace hoặc repository.

## 3. Dùng access token và --password-stdin

Trong môi trường tự động, nên dùng access token hoặc personal access token (PAT) có phạm vi quyền tối thiểu thay vì mật khẩu tài khoản chính. Với registry hỗ trợ token, tạo token riêng cho mục đích pull hoặc push, đặt thời hạn và thu hồi khi không còn cần.

Docker hỗ trợ **--password-stdin** để nhận password/token từ standard input:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

Ví dụ này giả định **REGISTRY_TOKEN** và **REGISTRY_USER** được cung cấp an toàn bởi môi trường chạy. Không ghi giá trị token trực tiếp vào Dockerfile, script được commit, tham số dòng lệnh hoặc log CI.

Không nên truyền bí mật bằng tùy chọn dòng lệnh:

~~~bash
docker login registry.example.com \
  --username my-user \
  --password my-secret-token
~~~

Truyền bí mật bằng tham số có thể khiến nó xuất hiện trong lịch sử shell, danh sách tiến trình hoặc log công cụ. **--password-stdin** giảm nguy cơ lộ qua command line và tránh tương tác prompt trong pipeline.

Với Docker Hub, một số luồng đăng nhập có thể dùng username và token, hoặc cơ chế xác thực qua trình duyệt tùy phiên bản CLI và cấu hình. Hãy dùng token theo hướng dẫn của nhà cung cấp registry.

## 4. Docker lưu credential ở đâu?

Docker CLI sử dụng thư mục cấu hình của người dùng. Trên các hệ điều hành phổ biến, file cấu hình mặc định thường nằm tại:

| Hệ điều hành | Đường dẫn thường gặp |
|---|---|
| Linux | **~/.docker/config.json** |
| macOS | **~/.docker/config.json** |
| Windows | **%USERPROFILE%\\.docker\\config.json** |

Có thể thay đổi thư mục cấu hình bằng biến môi trường **DOCKER_CONFIG** hoặc tùy chọn **--config** của Docker CLI. Khi dùng tài khoản hệ điều hành khác, thư mục cấu hình cũng có thể khác.

Ví dụ kiểm tra vị trí thư mục cấu hình trên Linux/macOS:

~~~bash
if [ -n "$DOCKER_CONFIG" ]; then
  printf '%s\n' "$DOCKER_CONFIG"
else
  printf '%s\n' "$HOME/.docker"
fi
~~~

Trên Windows PowerShell:

~~~powershell
if ($env:DOCKER_CONFIG) {
    $env:DOCKER_CONFIG
} else {
    Join-Path $env:USERPROFILE ".docker"
}
~~~

Credential thuộc cấu hình của người dùng chạy Docker CLI. Nếu đăng nhập bằng tài khoản thường rồi chạy một lệnh khác qua **sudo**, CLI có thể đọc cấu hình của root thay vì cấu hình người dùng. Vì vậy, tình huống **docker login** thành công nhưng **sudo docker pull** báo chưa xác thực có thể do hai lệnh sử dụng hai bộ cấu hình khác nhau.

Không chia sẻ nguyên file config.json cho người khác nếu chưa kiểm tra nội dung và cơ chế lưu credential đang dùng.

## 5. Cấu trúc auths trong config.json

Nếu không có credential helper phù hợp, Docker có thể lưu dữ liệu xác thực trong phần **auths** của config.json. Ví dụ minh họa cấu trúc:

~~~json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-encoded-credential>"
    }
  }
}
~~~

Giá trị **auth** thường là chuỗi username và password/token được mã hóa Base64. Base64 chỉ là cách biểu diễn dữ liệu, không phải mã hóa bảo mật. Người có quyền đọc file có thể giải mã giá trị đó để lấy credential.

Vì vậy:

- Hạn chế quyền đọc file config.json.
- Không commit file này vào source control.
- Không đưa file vào build context hoặc image.
- Không đính kèm file vào ticket/log nếu chưa loại bỏ dữ liệu nhạy cảm.
- Ưu tiên credential store/helper của hệ điều hành khi có thể.

Không nên tự sửa trường auth bằng tay. Dùng **docker login** và **docker logout** để Docker quản lý trạng thái xác thực theo đúng định dạng.

## 6. Credential store và credential helper

Docker hỗ trợ hai cơ chế lưu credential:

- **Credential store mặc định:** một helper được cấu hình làm nơi lưu credential cho các registry nói chung.
- **Credential helper theo registry:** chọn helper riêng cho từng registry.

Credential helper là chương trình bên ngoài Docker CLI. Docker gọi chương trình có tên theo mẫu **docker-credential-<suffix>** để lưu, lấy, liệt kê hoặc xóa credential. Helper thường tích hợp với kho bí mật của hệ điều hành.

Một số helper phổ biến:

| Helper suffix | Nơi lưu thường dùng |
|---|---|
| **osxkeychain** | macOS Keychain |
| **wincred** | Windows Credential Manager |
| **pass** | Linux pass password store |
| **secretservice** | Secret Service API trên môi trường desktop Linux |

Helper cần được cài đặt và có thể thực thi trong PATH của người dùng chạy Docker CLI. Tên suffix trong config không bao gồm tiền tố **docker-credential-**.

Khi helper hoạt động, Docker CLI có thể lưu credential trong kho bảo mật của hệ điều hành và chỉ giữ tham chiếu cấu hình trong config.json. Điều này giúp tránh ghi trực tiếp secret vào file cấu hình.

## 7. Cấu hình credsStore mặc định

Trường **credsStore** trong config.json chọn credential helper mặc định:

~~~json
{
  "credsStore": "osxkeychain"
}
~~~

Với cấu hình này, Docker tìm chương trình **docker-credential-osxkeychain** trong PATH và dùng helper đó cho credential của registry, trừ khi registry có cấu hình helper riêng.

Ví dụ cấu hình cho Windows:

~~~json
{
  "credsStore": "wincred"
}
~~~

Ví dụ cho Linux có cài pass helper:

~~~json
{
  "credsStore": "pass"
}
~~~

Chỉ cấu hình helper mà không cài chương trình tương ứng có thể khiến thao tác login/pull/push lỗi vì Docker không tìm thấy executable. Trên Linux, helper **pass** có thể cần password store đã được khởi tạo và môi trường khóa GPG phù hợp; helper **secretservice** cần dịch vụ Secret Service hoạt động trong session.

Docker Desktop thường tích hợp cơ chế lưu credential của hệ điều hành tương ứng. Khi dùng Docker Engine thuần trên Linux, người vận hành có thể cần cài helper riêng và chuẩn bị backend bảo mật.

## 8. Cấu hình credHelpers riêng cho từng registry

Nếu cần dùng các helper khác nhau cho từng registry, cấu hình **credHelpers**:

~~~json
{
  "credsStore": "pass",
  "credHelpers": {
    "registry.example.com": "secretservice",
    "registry.corp.example:5000": "pass"
  }
}
~~~

Trong ví dụ, Docker dùng helper được chỉ định riêng cho registry khớp với khóa trong **credHelpers**. Các registry không có cấu hình riêng sẽ dùng helper mặc định trong **credsStore**.

Khóa registry cần khớp với địa chỉ server được dùng khi đăng nhập, bao gồm port nếu registry sử dụng port riêng. Cấu hình helper theo registry chỉ chọn nơi lưu credential; nó không tự cấp quyền hoặc thay đổi token.

Không cấu hình helper theo tên repository đầy đủ. Helper được chọn theo registry server, còn quyền truy cập repository được registry xác định dựa trên credential.

## 9. Helper thực hiện những thao tác nào?

Docker Credential Helper Protocol dùng các thao tác cơ bản:

| Lệnh helper | Vai trò |
|---|---|
| **store** | Lưu credential |
| **get** | Lấy credential cho server |
| **erase** | Xóa credential |
| **list** | Liệt kê server có credential |

Docker CLI gọi helper theo giao thức này. Người dùng thường không cần gọi trực tiếp các thao tác đó; dùng **docker login**, **docker logout** và các lệnh pull/push để Docker quản lý.

Có thể kiểm tra helper executable có trong PATH hay không:

~~~bash
command -v docker-credential-pass
~~~

Trên Windows PowerShell:

~~~powershell
Get-Command docker-credential-wincred
~~~

Lệnh kiểm tra chỉ xác nhận executable có thể được tìm thấy. Nó không chứng minh backend đã khởi tạo hoặc credential đã lưu hợp lệ.

Tránh chạy thao tác helper **get** để in credential ra terminal hoặc log. Khi điều tra, chỉ cần xác nhận helper hiện diện, cấu hình được đọc và thử login/pull bằng một repository được phép.

## 10. Đăng nhập, sử dụng và đăng xuất

Một quy trình cơ bản với registry riêng:

~~~bash
# Đăng nhập
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

# Pull image được cấp quyền đọc
docker pull registry.example.com/team/base:1.0

# Đăng xuất khỏi registry
docker logout registry.example.com
~~~

**docker logout** xóa credential của registry tương ứng khỏi cơ chế lưu trữ mà Docker đang dùng. Nếu helper được cấu hình, Docker yêu cầu helper xóa credential; nếu không, Docker cập nhật config.json.

Đăng xuất khỏi một registry không tự đăng xuất khỏi tất cả registry khác. Với registry có port riêng, cần dùng đúng server address đã đăng nhập:

~~~bash
docker logout registry.corp.example:5000
~~~

Sau logout, các lệnh pull/push tới repository riêng của registry đó sẽ cần xác thực lại. Image đã tải về local image store không bị xóa khi logout.

## 11. Quản lý nhiều registry và tài khoản

Một máy phát triển hoặc pipeline có thể làm việc với nhiều registry:

~~~bash
docker login registry.example.com
docker login registry.corp.example:5000
docker login ghcr.io
~~~

Docker lưu credential theo server address. Các registry độc lập có thể dùng username, token và helper khác nhau.

Khi làm việc với nhiều tài khoản trên cùng một registry, Docker CLI thường chỉ giữ một bộ credential đang được chọn cho registry đó trong cấu hình hiện hành. Để chuyển tài khoản:

1. Đăng xuất khỏi registry.
2. Đăng nhập lại bằng tài khoản hoặc token khác.
3. Kiểm tra quyền pull/push bằng repository thử nghiệm phù hợp.

Nếu cần tách biệt hoàn toàn credential giữa hai dự án hoặc hai tài khoản, dùng hai thư mục cấu hình Docker riêng qua **DOCKER_CONFIG** hoặc **--config**. Mỗi cấu hình có thể có config.json và helper mapping riêng.

Ví dụ:

~~~bash
DOCKER_CONFIG="$HOME/.docker-project-a" docker login registry.example.com
DOCKER_CONFIG="$HOME/.docker-project-a" docker pull registry.example.com/team-a/app:1.0
~~~

Tạo thư mục cấu hình riêng trước khi sử dụng và bảo vệ quyền truy cập như với thư mục cấu hình mặc định.

## 12. Dùng credential an toàn trong CI/CD

CI/CD cần xác thực registry không tương tác. Quy trình nên lấy token từ secret manager hoặc kho bí mật của nền tảng CI, sau đó truyền qua standard input:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login "$REGISTRY_HOST" \
  --username "$REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --tag "$REGISTRY_HOST/team/app:$IMAGE_TAG" \
  --push \
  .

docker logout "$REGISTRY_HOST"
~~~

Các biến môi trường trong ví dụ phải được cấp bởi secret manager của CI và không được in ra log. Nên áp dụng:

- Token riêng cho pipeline, không dùng mật khẩu cá nhân lâu dài.
- Scope tối thiểu: chỉ đọc repository khi chỉ pull; chỉ ghi repository cần push.
- Thời hạn token ngắn và quy trình rotate/revoke rõ ràng.
- Runner dùng một tài khoản hoặc workspace chuyên biệt, có quyền tối thiểu.
- Log masking cho biến nhạy cảm và tránh bật debug shell có thể in command chứa secret.
- Thư mục DOCKER_CONFIG riêng cho job nếu runner được tái sử dụng.
- Logout và dọn workspace credential sau khi hoàn tất.
- Không lưu config.json chứa auth vào artifact, cache build hoặc source repository.

Nếu runner bị hủy đột ngột trước bước logout, credential có thể còn trong workspace. Với runner dùng một lần, hệ thống nên hủy workspace sau job; với runner dùng lại, cần cơ chế cleanup khi job kết thúc và quyền filesystem phù hợp.

## 13. Credential registry khi dùng Buildx và BuildKit

Khi Buildx cần pull image nền riêng tư hoặc push image đầu ra, Docker CLI sử dụng thông tin xác thực trong cấu hình Docker và chuyển thông tin cần thiết tới builder qua cơ chế phiên xác thực của BuildKit.

Ví dụ:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --progress=plain \
  --tag registry.example.com/team/app:1.0 \
  --push \
  .
~~~

Credential registry dùng để lấy image hoặc push artifact. Nó khác với **BuildKit secret mount**:

- Registry credential cho phép client/builder truy cập registry.
- Secret mount cung cấp một secret cụ thể cho một bước RUN trong Dockerfile.
- Không nên đưa token registry vào ARG, ENV hoặc COPY chỉ để lệnh build có thể truy cập.
- Nếu bước build cần truy cập repository/package server riêng, dùng secret mount hoặc SSH mount với phạm vi và thời gian tồn tại phù hợp.

Builder từ xa có thể có cấu hình và cache riêng, nhưng Buildx hỗ trợ chuyển tiếp thông tin xác thực cần thiết cho các thao tác registry qua phiên build. Không nhúng credential vào image để giải quyết vấn đề xác thực của builder.

## 14. TLS và registry riêng

Docker registry thường được truy cập qua HTTPS. Khi đăng nhập registry nội bộ, cần đảm bảo hostname, DNS và chứng chỉ TLS hợp lệ.

Nếu gặp lỗi chứng chỉ:

~~~text
x509: certificate signed by unknown authority
~~~

Hãy cài CA certificate của tổ chức vào trust store phù hợp trên máy chạy Docker/registry client theo hướng dẫn của nền tảng, rồi thử lại. Với Docker Engine, cấu hình CA cho registry thường được đặt theo registry host và port trong thư mục chứng chỉ mà daemon quản lý. Đường dẫn và cách cấu hình cần theo hệ điều hành, phiên bản Docker và mô hình triển khai.

Không nên chuyển registry production sang HTTP hoặc đánh dấu insecure chỉ để bỏ qua lỗi chứng chỉ. Cấu hình insecure registry chỉ nên giới hạn trong môi trường lab được kiểm soát, vì nó làm giảm bảo vệ cho credential và nội dung truyền tải.

Khi đăng nhập, đối số registry cần dùng đúng hostname và port. Nếu certificate được cấp cho **registry.corp.example**, truy cập qua IP hoặc alias khác có thể gây lỗi hostname mismatch dù CA đã được tin cậy.

## 15. Các lỗi xác thực thường gặp

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| **unauthorized: authentication required** | Chưa login, token sai/hết hạn hoặc registry yêu cầu xác thực khác | Login lại và kiểm tra token |
| **denied: requested access to the resource is denied** | Credential hợp lệ nhưng thiếu quyền repository/action | Kiểm tra scope pull/push và quyền project |
| **no basic auth credentials** | CLI không tìm thấy credential cho server address | Kiểm tra login, DOCKER_CONFIG và địa chỉ registry |
| **Cannot connect to the Docker daemon** | CLI không kết nối được Docker Engine | Kiểm tra daemon/context; đây không phải lỗi credential registry |
| **error getting credentials** | Helper thiếu, không chạy được hoặc backend chưa sẵn sàng | Kiểm tra PATH, helper executable và kho bí mật của OS |
| **docker-credential helper not found** | config.json trỏ đến helper chưa cài hoặc không nằm trong PATH | Cài helper tương ứng hoặc sửa cấu hình helper |
| **x509: certificate signed by unknown authority** | CA chưa được tin cậy hoặc certificate chain sai | Cài CA đúng cách và kiểm tra certificate |
| **server gave HTTP response to HTTPS client** | Registry chỉ phục vụ HTTP nhưng client đang dùng HTTPS | Cấu hình TLS cho registry; chỉ dùng insecure trong lab cô lập |
| Pull được nhưng push bị denied | Token chỉ có quyền đọc hoặc repository không cho ghi | Cấp scope push tối thiểu và kiểm tra repository |
| Login thành công nhưng lệnh qua sudo thất bại | Hai user dùng hai Docker config khác nhau | Dùng cùng user/config hoặc đăng nhập trong đúng ngữ cảnh |

Khi kiểm tra, xác định chính xác registry server address, repository path và hành động đang thất bại. Đừng gửi token hoặc toàn bộ config.json lên kênh hỗ trợ công khai.

## 16. Xoay vòng và thu hồi credential

Credential cần được quản lý theo vòng đời:

1. Tạo token hoặc robot/service account dành riêng cho ứng dụng/pipeline.
2. Chỉ cấp quyền cần thiết với repository và hành động cụ thể.
3. Lưu trong credential store hoặc secret manager.
4. Thiết lập thời hạn, lịch rotate và người chịu trách nhiệm.
5. Cập nhật pipeline hoặc máy triển khai bằng token mới.
6. Xác minh pull/push thành công bằng token mới.
7. Thu hồi token cũ và logout khỏi môi trường không còn sử dụng.
8. Kiểm tra log và audit event nếu nghi ngờ credential bị lộ.

Nếu token bị lộ, thu hồi token ở phía nhà cung cấp registry trước. Chỉ xóa bản sao cục bộ không làm token đã lộ mất hiệu lực. Sau khi revoke, cập nhật các pipeline và máy phát triển hợp lệ bằng token mới.

Credential store bảo vệ nơi lưu trữ trên máy, nhưng không thay thế quản trị quyền, thời hạn token, audit hoặc quy trình ứng phó khi bí mật bị lộ.

## 17. Checklist cấu hình credential store

Khi thiết lập môi trường Docker, hãy xác nhận:

- Registry server address được ghi đúng hostname và port.
- Đăng nhập bằng access token/PAT hoặc tài khoản chuyên dụng phù hợp.
- Token chỉ có scope cần thiết cho pull hoặc push.
- Đã dùng **--password-stdin** cho script và CI.
- config.json không chứa credential dạng Base64 nếu có thể dùng helper.
- **credsStore** trỏ đến helper mặc định đã cài và có thể chạy.
- **credHelpers** chỉ định đúng helper theo registry khi cần.
- Tài khoản hệ điều hành đang chạy Docker CLI có đúng cấu hình.
- Thử pull/push trong phạm vi quyền được cấp.
- Logout và cleanup credential trong môi trường tạm.
- TLS certificate của registry được tin cậy.
- Token có thời hạn và kế hoạch rotate/revoke.
- Không đưa credential vào Dockerfile, image layer, build argument hoặc log.

## Kết luận

**docker login** thiết lập xác thực với registry để pull hoặc push image. Dùng **--password-stdin** và token có quyền tối thiểu để tránh lộ bí mật qua command line. Docker có thể lưu credential trong config.json hoặc chuyển chúng cho credential helper thông qua **credsStore** và **credHelpers**. Helper như osxkeychain, wincred, pass và secretservice tích hợp với kho bí mật của hệ điều hành. Trong CI/CD, lấy token từ secret manager, dùng cấu hình Docker riêng, hạn chế log và logout sau job. Khi gặp lỗi, kiểm tra server address, quyền repository, helper, cấu hình người dùng và TLS; khi token bị lộ, revoke ở registry rồi mới cấp token thay thế.
