# Đăng nhập, đăng xuất và bảo vệ thông tin xác thực

Docker Registry là nơi lưu trữ và phân phối image. Bạn có thể kéo một image công khai mà không cần đăng nhập, nhưng việc truy cập **repository riêng tư**, đẩy image từ CI hoặc đọc artifact được bảo vệ thường yêu cầu xác thực. Lệnh `docker login` giúp Docker CLI lưu thông tin xác thực cho một registry; lệnh `docker logout` gỡ thông tin đăng nhập cục bộ. Điều quan trọng hơn bản thân hai lệnh là **bí mật được cấp từ đâu, lưu ở đâu, được phép làm gì và bị thu hồi như thế nào**.

Bài thuộc chương **Registry** của mô-đun Docker. Kiến thức sẽ được dùng khi `docker pull`, `docker push`, `docker buildx build --push`, `docker compose pull` và triển khai image cho môi trường phát triển, CI/CD hoặc production. Phạm vi bao gồm Docker Hub và registry tự quản/nhà cung cấp khác; cách quản lý token, credential helper hay quyền của từng dịch vụ có thể khác nhau.

Sau bài học, bạn có thể đăng nhập và đăng xuất đúng registry, sử dụng `--password-stdin` thay vì để secret trên command line, kiểm tra `config.json` và credential helper một cách an toàn, phân biệt **authentication** với **authorization**, áp dụng nguyên tắc quyền tối thiểu trong CI và xử lý các sự cố `unauthorized`/`denied` mà không làm lộ token.

## 1. Registry, repository và image reference: xác định đúng nơi cần đăng nhập

Một image reference thường có dạng:

```text
[registry-host[:port]/]namespace/repository[:tag]
[registry-host[:port]/]namespace/repository@sha256:<digest>
```

Ví dụ:

| Image reference | Registry | Repository và ý nghĩa |
| --- | --- | --- |
| `alpine:3.23` | Docker Hub theo quy tắc tên mặc định | Image `library/alpine`, tag `3.23` |
| `myteam/api:1.0` | Docker Hub theo quy tắc tên mặc định | Repository `myteam/api` |
| `registry.example.com/team/api:1.0` | `registry.example.com` | Repository `team/api` |
| `registry.example.com:5000/team/api@sha256:<digest>` | `registry.example.com:5000` | Repository `team/api`, tham chiếu theo digest |

**Lệnh login nhận địa chỉ registry, không nhận repository hay image tag**:

```bash
# Đăng nhập Docker Hub:
docker login

# Đăng nhập registry khác:
docker login registry.example.com
docker login registry.example.com:5000
```

Không dùng `docker login registry.example.com/team/api`. Với registry thông thường, địa chỉ đăng nhập là **hostname và cổng nếu có**, không kèm đường dẫn repository; Docker Hub là trường hợp có địa chỉ lịch sử đặc biệt trong một số cấu hình credential.

Một lần đăng nhập thường tạo credential liên quan đến **registry endpoint**, sau đó các lệnh truy cập repository tương ứng có thể dùng credential ấy. Điều đó **không có nghĩa** tài khoản đã có quyền truy cập mọi repository trên registry.

## 2. Tách authentication khỏi authorization

Hai câu hỏi khác nhau thường bị gộp thành “Docker đã login hay chưa?”:

1. **Authentication (xác thực):** Registry/identity service nhận diện bạn là ai, thông qua phiên trình duyệt, token hoặc thông tin đăng nhập hợp lệ.
2. **Authorization (phân quyền):** Tài khoản hoặc token có được phép **pull**, **push**, xóa artifact hay truy cập repository cụ thể không?

```mermaid
sequenceDiagram
    participant C as Docker CLI / daemon
    participant R as Registry
    participant A as Dịch vụ xác thực
    C->>R: Yêu cầu pull/push image
    R-->>C: 401 + WWW-Authenticate (nếu cần token)
    C->>A: Xác thực và yêu cầu scope tương ứng
    A-->>C: Token có quyền được cấp
    C->>R: Thực hiện yêu cầu kèm token
    R-->>C: Cho phép hoặc từ chối theo quyền
```

Trong cơ chế Registry HTTP API v2, registry có thể trả `401 Unauthorized` cùng header `WWW-Authenticate` để client lấy Bearer token theo phạm vi, ví dụ quyền `pull` hoặc `push` cho một repository. Quy trình cụ thể của từng nhà cung cấp có thể có thêm bước xác thực, liên kết danh tính hoặc chính sách tổ chức.

| Trạng thái | Ý nghĩa có thể xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| `docker login` thành công nhưng `docker push` bị từ chối | Đã xác thực nhưng thiếu quyền ghi repository | Quyền token, owner/namespace, repository policy |
| Có thể kéo public image nhưng không kéo private image | Public pull cho phép anonymous; private yêu cầu xác thực và quyền đọc | Registry, repo, quyền pull, credential hiện tại |
| Đăng nhập registry A thành công nhưng pull registry B lỗi | Hai registry dùng endpoint/credential khác nhau | Tên host/cổng, cấu hình `credHelpers` |
| Registry trả `401` hoặc `403` | Credential không hợp lệ, hết hạn, thiếu scope hoặc chính sách deny | Kiểm tra log/thông báo, quyền và trạng thái token |

**Không dùng kết quả “Login Succeeded” làm bằng chứng duy nhất cho phép push vào mọi repository.** Sau đăng nhập, thao tác thử phải đúng **registry**, **repository** và **quyền** mà bạn được cấp.

## 3. `docker login`: các hình thức đăng nhập

Lệnh cơ bản:

```bash
docker login [SERVER]
```

Các tùy chọn thường dùng:

| Tùy chọn | Tác dụng | Khi dùng |
| --- | --- | --- |
| `--username` / `-u` | Chỉ rõ tên người dùng/định danh theo yêu cầu registry | Đăng nhập không dùng luồng trình duyệt |
| `--password-stdin` | Đọc password hoặc access token từ **stdin** | Tự động hóa, tránh đưa secret lên command line |
| `--password` / `-p` | Truyền secret qua đối số lệnh | **Không khuyến nghị** vì nguy cơ lộ trong shell history/process list/log |

### 3.1. Docker Hub: đăng nhập qua trình duyệt

Với Docker Hub, `docker login` trên CLI hiện đại **mặc định sử dụng device-code flow nếu không đưa `--username`**:

```bash
docker login
```

CLI có thể hiển thị một URL xác thực và mã dùng một lần. Bạn mở URL chính thức được CLI cung cấp, đăng nhập tài khoản Docker của mình rồi phê duyệt mã. **Không nhập mã xác thực vào website lạ, không chia sẻ mã với người yêu cầu qua chat hoặc email.**

Khi dùng `docker login -u TEN_TAI_KHOAN`, CLI chuyển sang phương thức hỏi secret trên terminal; tài khoản có thể dùng **Personal Access Token (PAT)** thay cho mật khẩu. Chính sách 2FA/SSO có thể yêu cầu token đối với kiểu đăng nhập này.

### 3.2. Đăng nhập bằng username và token tương tác

```bash
# Đăng nhập Docker Hub, CLI hỏi secret tương tác:
docker login --username YOUR_DOCKER_ID

# Đăng nhập registry riêng, CLI hỏi secret:
docker login registry.example.com --username YOUR_REGISTRY_USER
```

Khi CLI hiện lời nhắc `Password:`, bạn nhập **token hoặc mật khẩu được nhà cung cấp chấp nhận**. Với Docker Hub, nên dùng PAT thích hợp thay cho mật khẩu tài khoản cho những tác vụ cần CLI credentials.

**Không chép token vào file Dockerfile, commit trong Git hoặc paste nguyên token vào ví dụ trong tài liệu.** Một secret dùng để đăng nhập có giá trị như mật khẩu trong phạm vi quyền mà nó được cấp.

### 3.3. Registry riêng với cổng không mặc định

```bash
docker login registry.internal.example:5000
```

Địa chỉ `registry.internal.example:5000` là một registry endpoint khác với `registry.internal.example` theo cách phân giải credential. Khi pull/push image, reference cũng cần dùng đúng host/cổng:

```bash
# Ví dụ hình thức, chỉ chạy khi registry/repository thật sự tồn tại:
docker pull registry.internal.example:5000/team/api:1.0
```

Docker ưu tiên truyền dữ liệu qua **HTTPS/TLS** với registry được cấu hình phù hợp. Nếu registry dùng CA nội bộ, cần cài CA tin cậy theo tài liệu nền tảng thay vì vô hiệu hóa kiểm tra TLS chỉ để login thành công.

## 4. Cách cung cấp secret an toàn với `--password-stdin`

Đối với CI, máy không có giao diện trình duyệt hoặc script cần xác thực không tương tác, Docker hỗ trợ `--password-stdin`:

```bash
# REGISTRY_USER và REGISTRY_TOKEN phải được cấp sẵn qua
# secret manager/CI secrets; không hardcode token vào script.
test -n "$REGISTRY_USER"
test -n "$REGISTRY_TOKEN"

printf '%s' "$REGISTRY_TOKEN" \
  | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin
```

Ở đây:

- `printf` chuyển giá trị token qua **stdin**, không đưa token thành đối số của `docker login`.
- `--username` cho biết danh tính được registry chấp nhận (có thể là username Docker Hub, tên robot/service account hoặc định danh do nhà cung cấp quy định).
- Thông tin bí mật vẫn tồn tại tại nơi CI lưu trữ/tiêm biến và trong bộ nhớ của process; **stdin không thay thế việc quản lý secret gốc**.
- Không thêm `set -x`/shell tracing hoặc log toàn bộ environment khi thực thi bước này.

**Không dùng lệnh kiểu sau:**

```bash
# KHÔNG KHUYẾN NGHỊ: token có thể lộ trong history/process args/log.
docker login registry.example.com \
  --username YOUR_USER \
  --password YOUR_SECRET
```

Trong ví dụ phản diện, `YOUR_SECRET` là **placeholder**, không phải chuỗi nên sử dụng. Trên các hệ thống hỗ trợ, có thể thay một phần bước lấy token bằng secret store hoặc short-lived credential chuyên biệt của registry.

### Vì sao “echo token” chưa phải lựa chọn tốt nhất?

`echo` có khác biệt xử lý escape/newline giữa shell và môi trường. `printf '%s'` diễn đạt rõ việc truyền đúng chuỗi bí mật không thêm newline. Điều quan trọng hơn là **không đặt token trực tiếp trong mã shell**. Một lệnh `printf 'token-thật' | docker login ...` vẫn có thể bị lưu trong shell history.

### Terminal Windows và PowerShell

Với PowerShell, cách đơn giản và ít rủi ro nhất khi sử dụng tương tác là:

```powershell
docker login --username YOUR_DOCKER_ID
docker login registry.example.com --username YOUR_REGISTRY_USER
```

CLI sẽ hỏi credential; bạn nhập token trong lời nhắc, không ghi token vào lệnh. Khi tự động hóa trong PowerShell, cần tính đến cách pipeline chuyển chuỗi, encoding và secret handling của runner. Ưu tiên hành động đăng nhập được CI hỗ trợ hoặc cơ chế truyền token qua stdin đã kiểm thử trên phiên bản PowerShell và Docker CLI đang dùng; tránh in token ra terminal hay chuyển qua đối số `-p`.

## 5. Docker lưu thông tin đăng nhập ở đâu?

Docker CLI giữ cấu hình trong một thư mục người dùng, phổ biến:

| Môi trường CLI | Vị trí cấu hình thường gặp |
| --- | --- |
| Linux | `$HOME/.docker/config.json` |
| macOS | `$HOME/.docker/config.json` |
| Windows | `%USERPROFILE%\.docker\config.json` |
| Có `DOCKER_CONFIG` hoặc `docker --config PATH` | `config.json` trong thư mục được chỉ định |

**Docker CLI configuration** và **Docker daemon configuration** không phải một. `~/.docker/config.json` là cấu hình phía client, khác `/etc/docker/daemon.json` hoặc cấu hình Docker Engine. Khi debug, đừng nhầm nơi giữ credential của CLI với cấu hình registry mirror, TLS hoặc daemon.

### 5.1. Trường `auths`

Nếu **không sử dụng credential store/helper thích hợp**, Docker có thể ghi credential vào `auths` trong `config.json` dưới dạng **Base64**:

```json
{
  "auths": {
    "registry.example.com": {
      "auth": "<base64-cua-username-colon-secret>"
    }
  }
}
```

Đây là **mẫu cấu trúc minh họa, không phải giá trị credential hợp lệ**. Base64 là **mã hóa biểu diễn**, không phải mã hóa bảo mật: người có file cấu hình có thể giải mã và thu lại dữ liệu đăng nhập. Do đó:

- Không commit `config.json` vào Git, kể cả repository private.
- Không gửi nguyên file `config.json` lên issue, chat, hệ thống ticket hoặc log CI.
- Không lưu bản backup `config.json` ở nơi không có biện pháp bảo vệ phù hợp.
- Không cấp quyền đọc thư mục cấu hình cho người dùng không cần thiết.

Nếu sử dụng credential helper, phần `auths` có thể chỉ còn khóa registry hoặc dữ liệu không có secret. **Không được suy rằng “không có auth trong JSON” đồng nghĩa đã logout.**

### 5.2. `credsStore`: kho credential mặc định

Docker CLI có thể lưu secret trong **credential store bên ngoài**, thường là keychain của hệ điều hành hoặc chương trình tương ứng. Docker Desktop thường đã tích hợp cơ chế này.

Ví dụ cấu hình:

```json
{
  "credsStore": "osxkeychain"
}
```

Với giá trị `osxkeychain`, CLI tìm helper tên `docker-credential-osxkeychain` trên `PATH`. Một số helper được Docker hỗ trợ phổ biến gồm:

| Nền tảng | Helper thường gặp | Phụ thuộc |
| --- | --- | --- |
| macOS | `osxkeychain` | macOS Keychain và helper tương ứng |
| Windows | `wincred` | Windows Credential Manager và helper |
| Linux | `pass` | Password Store/`pass` được cấu hình |
| Linux | `secretservice` | D-Bus Secret Service và helper |

Tên helper chỉ là **suffix của executable**; không phải tên registry hay chuỗi mật khẩu. Một cấu hình `credsStore` chỉ hoạt động khi helper thực sự tồn tại, có thể thực thi và kho bí mật được khởi tạo phù hợp. Trên Linux không có helper khả dụng, Docker CLI có thể quay về lưu credential bằng Base64 trong `config.json`.

**Không ghi đè cấu hình `credsStore` của Docker Desktop theo một ví dụ tùy tiện.** Xem cấu hình hiện tại, kiểm tra helper có sẵn và tuân theo hướng dẫn cài đặt nền tảng.

### 5.3. `credHelpers`: helper riêng cho từng registry

Một nhóm làm việc có thể dùng keychain hệ điều hành cho Docker Hub và một credential helper riêng cho registry doanh nghiệp:

```json
{
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.com": "pass",
    "registry.internal.example:5000": "secretservice"
  }
}
```

Trong ví dụ:

- `credsStore` là **mặc định** cho những registry không được chỉ định riêng.
- `credHelpers` ánh xạ **registry host[/port] → helper suffix**.
- Với registry có `credHelpers`, helper được chỉ định **ưu tiên** so với store mặc định và dữ liệu `auths` tương ứng.

Đây là mô hình cấu hình, **không phải file nên sao chép nguyên xi**. Trên một máy macOS có thể không cài `pass` hoặc `secretservice`; ví dụ cần được điều chỉnh theo hệ điều hành và helper thật sự có sẵn.

## 6. Credential helper có phải chỉ là một file mã hóa không?

Không. Credential helper là **chương trình** giao tiếp với Docker CLI theo một giao thức đơn giản. Docker gọi chương trình `docker-credential-<suffix>` để lưu, lấy hoặc xóa secret:

| Thao tác helper | Ý nghĩa |
| --- | --- |
| `store` | Lưu credential cho một registry |
| `get` | Lấy credential khi CLI cần xác thực |
| `erase` | Xóa credential đã lưu cho registry |

Helper nhận/trả dữ liệu qua stdin/stdout theo quy ước của giao thức. Một helper có thể dùng keychain, kho bí mật doanh nghiệp hoặc cơ chế riêng. Vì thế:

1. **Không viết helper giả** chỉ để làm Docker đăng nhập thành công; helper có quyền xử lý token thật.
2. Chỉ cài helper từ nguồn đáng tin cậy và xem xét chính sách cập nhật.
3. Không in kết quả `get` ra console hoặc đưa vào log để kiểm tra “token có tồn tại không”.
4. Nếu helper bị thiếu, lỗi có thể xuất hiện khi `login`, `pull` hoặc `logout`, tùy lúc CLI cần truy cập helper.

Credential helper chỉ giải quyết **lưu trữ và truy xuất secret cục bộ**. Nó **không quyết định quyền repository** và không biến một token đã bị thu hồi thành token hợp lệ.

## 7. `docker logout`: xóa đăng nhập cục bộ, không thu hồi token

Cú pháp:

```bash
# Đăng xuất registry được chỉ định:
docker logout registry.example.com
docker logout registry.example.com:5000

# Đăng xuất registry mặc định theo cấu hình CLI/daemon:
docker logout
```

`docker logout` yêu cầu Docker CLI **gỡ credential liên quan tới registry** khỏi cơ chế lưu trữ mà CLI đang dùng, ví dụ `auths` hoặc credential helper. Với `credsStore`/`credHelpers`, nó có thể gọi helper để xóa entry phù hợp.

Những việc **`docker logout` không tự thực hiện**:

- Không đổi mật khẩu tài khoản Docker Hub.
- Không thu hồi hay xóa **Personal Access Token/Organization Access Token** tại phía nhà cung cấp.
- Không xóa image đã `pull` về local hoặc image đã `push` lên registry.
- Không hủy các session/token đã bị copy sang máy khác.
- Không bảo đảm xóa secret khỏi log, shell history, bản backup hoặc hệ thống CI khác.

Ví dụ, nếu token bị lộ trên repository công khai, **chạy `docker logout` trên laptop là không đủ**. Bạn phải thu hồi hoặc vô hiệu hóa token tại identity provider/registry, đánh giá mức độ truy cập trái phép và cấp credential mới khi cần.

### Đăng nhập và đăng xuất phải cùng registry và cấu hình

Nếu đã login `registry.example.com:5000`, việc chạy `docker logout registry.example.com` không nhất thiết xóa entry của **cổng `5000`**. Tương tự, nếu dùng nhiều thư mục `DOCKER_CONFIG` hoặc nhiều helper, phải xem client đang sử dụng **đúng profile và đúng registry** hay không.

Không nên chạy một vòng lặp `docker logout` hàng loạt trên máy dùng chung chỉ vì một bài lab; có thể làm gián đoạn phiên làm việc khác. Trong CI, dùng **profile riêng cho job** và chỉ xóa credential do job đó tạo.

## 8. Lab 1 — Đăng nhập tương tác với cấu hình tạm

Lab dùng Docker Hub hoặc một registry thực sự bạn **có quyền truy cập**. Không cần push image hay sửa repository. Người học cần Docker CLI, Internet và tài khoản/credential hợp lệ để làm phần login; nếu không có tài khoản thì có thể đọc thao tác và kiểm tra cấu trúc mà không nhập secret.

### Bước 1. Xem Docker CLI context

```bash
docker context show
docker version
```

Context giúp xác định Docker daemon mà CLI đang kết nối. **Credential của registry thuộc cấu hình phía client**, không phải gắn trực tiếp với một container. Một Docker daemon khác vẫn có thể cần cùng registry credential nếu client gửi thao tác pull/push thông qua context đó. Khi tạo thư mục `--config` mới ở bước tiếp theo, cấu hình **context mặc định có thể thay đổi**; cần kiểm tra lại context trong profile mới nếu bạn dùng remote daemon.

### Bước 2. Tạo thư mục cấu hình riêng cho lab

Trong Bash:

```bash
LAB_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$LAB_DOCKER_CONFIG"
echo "Đã tạo profile Docker CLI riêng cho lab"
```

**Không in nội dung file config, không in credential.** Thư mục `LAB_DOCKER_CONFIG` chỉ tách **file cấu hình CLI** của bài lab. Nếu Docker vẫn dùng helper/keychain hệ điều hành mặc định, credential có thể được lưu trong **kho chung của người dùng**, không hoàn toàn cô lập chỉ vì có thư mục config riêng.

### Bước 3. Login bằng profile đó

```bash
docker --config "$LAB_DOCKER_CONFIG" login

# Kiểm tra context mà profile CLI này sẽ sử dụng:
docker --config "$LAB_DOCKER_CONFIG" context show
```

Làm theo quy trình xác thực mà CLI yêu cầu. Với Docker Hub, có thể là **device-code flow**. Nếu thành công, CLI báo thông điệp tương tự `Login Succeeded`.

**Chỉ thực hiện lab này trên tài khoản hoặc môi trường được phép.** Nếu dùng máy làm việc đang giữ credential quan trọng trong keychain, không tiếp tục bước logout cho cùng registry cho đến khi bạn hiểu việc helper dùng chung.

### Bước 4. Thử pull một image

```bash
docker --config "$LAB_DOCKER_CONFIG" pull alpine:3.23
```

Image `alpine:3.23` là **công khai**, nên việc kéo thành công **không chứng minh credential của bạn có quyền đọc private repository**; anonymous pull cũng có thể thành công. Nếu muốn xác minh quyền thực sự, chọn **private repository thử nghiệm do bạn sở hữu** và chạy pull có kiểm soát, không đưa tên hay secret nội bộ vào tài liệu hoặc log công khai.

### Bước 5. Logout có kiểm soát

```bash
# Chỉ chạy nếu profile/credential dùng trong lab
# không ảnh hưởng tới đăng nhập quan trọng đang dùng chung.
docker --config "$LAB_DOCKER_CONFIG" logout
```

Sau đó, khi không cần profile nữa, xóa **chính file cấu hình và thư mục tạm của lab**. Với Bash, sau khi xác nhận biến `LAB_DOCKER_CONFIG` vẫn trỏ đến thư mục tạo bằng `mktemp`:

```bash
# Chỉ chạy nếu đường dẫn là thư mục tạm bạn vừa tạo.
test -n "$LAB_DOCKER_CONFIG"
printf 'Lab config dir: %s\n' "$LAB_DOCKER_CONFIG"
rm -f -- "$LAB_DOCKER_CONFIG/config.json"
rmdir -- "$LAB_DOCKER_CONFIG"
unset LAB_DOCKER_CONFIG
```

`rmdir` chỉ xóa thư mục **trống**; nếu helper hoặc CLI tạo thêm file khác, lệnh sẽ báo lỗi thay vì xóa đệ quy. Khi đó, xem lại nội dung/thẩm quyền truy cập trong môi trường riêng trước khi dọn theo quy trình. Không dùng `rm -rf` đối với đường dẫn chưa được xác minh hoặc đang được tiến trình khác sử dụng.

## 9. Lab 2 — Đăng nhập CI bằng token, profile tạm và cleanup

Trong CI, thường không có người mở trình duyệt và các runner có thể được tạo lại liên tục. Mục tiêu là **không lưu token trong source code, image, shell history hoặc log**, và không để lại credential sau khi job kết thúc.

Một cấu trúc Bash điển hình:

```bash
#!/usr/bin/env bash
set -euo pipefail

# CI phải cấp sẵn hai biến từ secret manager bảo vệ.
# Không ghi giá trị thật trong repository.
test -n "$REGISTRY_USER"
test -n "$REGISTRY_TOKEN"

JOB_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$JOB_DOCKER_CONFIG"

cleanup() {
  # Logout chỉ đối với registry và profile của job.
  DOCKER_CONFIG="$JOB_DOCKER_CONFIG" \
    docker logout registry.example.com >/dev/null 2>&1 || true

  # Chỉ xóa khi đúng thư mục tạm đã khởi tạo, tránh biến rỗng.
  if test -n "$JOB_DOCKER_CONFIG" && test -d "$JOB_DOCKER_CONFIG"; then
    rm -rf -- "$JOB_DOCKER_CONFIG"
  fi
}
trap cleanup EXIT

export DOCKER_CONFIG="$JOB_DOCKER_CONFIG"
printf '%s' "$REGISTRY_TOKEN" \
  | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin

# Chỉ đọc image đã có quyền, ví dụ:
docker pull registry.example.com/team/api:1.0
```

**Đây là mẫu lab, không phải script production sao chép nguyên xi.** Khi áp dụng thật:

- Dùng **runner cô lập**, secret manager do CI quản lý và token có scope tối thiểu.
- Có thể cần credential helper phù hợp; `DOCKER_CONFIG` riêng **không đảm bảo** credential không được lưu trong OS keychain chung nếu helper tự động được dùng.
- Nếu có thể, ưu tiên **short-lived identity token/OIDC** hoặc cơ chế đăng nhập registry được nền tảng CI hỗ trợ thay vì token lâu hạn.
- Bước cleanup phải chạy cả khi job lỗi; nếu runner container/VM bị kill đột ngột, phải dựa thêm vào cơ chế hủy môi trường tạm.
- Không dùng `set -x`, không in toàn bộ environment, và không upload thư mục config làm CI artifact.
- Chỉ kiểm tra pull hoặc push trên namespace thử nghiệm được cấp quyền; `push` thay đổi dữ liệu registry và cần chính sách phát hành riêng.

### Hạn chế lưu token trong environment

Environment variables trong CI tiện dùng nhưng không phải “kho bí mật tuyệt đối”: process cùng quyền, crash dump, debugger hoặc tính năng log sai cấu hình có thể làm lộ. Ưu tiên secret file descriptor/CI integration hoặc token ngắn hạn khi khả dụng; bảo vệ runner và quy trình cấp quyền truy cập.

## 10. Docker Hub PAT, OAT và danh tính cho automation

Với Docker Hub, những cách xác thực khác nhau phục vụ những nhu cầu khác nhau:

| Hình thức | Thuộc về ai? | Thường phù hợp | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Device-code/browser sign-in** | Phiên người dùng | Máy phát triển có người thao tác | Không phù hợp cho job không tương tác |
| **Personal Access Token (PAT)** | Tài khoản cá nhân | CLI hoặc automation chạy thay mặt người đó | Có quyền trong phạm vi tài khoản; cần quản lý vòng đời cá nhân |
| **Organization Access Token (OAT)** | Tổ chức | Automation do tổ chức sở hữu | Phụ thuộc tính năng, gói và scopes được hỗ trợ |
| **OIDC/federated identity** | Workload/CI identity | Pipeline hỗ trợ trao đổi token ngắn hạn | Phụ thuộc tích hợp và chính sách tổ chức/nhà cung cấp |
| **Robot/service account của registry khác** | Dịch vụ/đơn vị | CI hoặc hệ thống triển khai | Cách cấp quyền và định dạng username tùy nhà cung cấp |

PAT và OAT của Docker Hub có thể được tạo, thay đổi, vô hiệu hóa hoặc thu hồi thông qua cơ chế quản lý token của Docker Hub. Tùy phạm vi của registry và gói dịch vụ, **OAT có thể giới hạn tới repository/scopes cụ thể** và phục vụ job độc lập với việc một nhân viên nghỉ việc. OAT không dùng thay PAT cho mọi tính năng Docker Desktop.

Không nên ghi câu “mọi Docker Hub PAT đều giới hạn một repository” vì chính sách scope hiện hành của từng loại token có thể khác. Cần xem **quyền hiệu lực của token cụ thể**, thay vì đoán từ tên gọi.

### Nguyên tắc chọn token

1. **Dev laptop:** dùng device-code flow/credential helper phù hợp khi có thể; dùng PAT nếu chính sách CLI yêu cầu.
2. **CI chỉ pull:** token chỉ có quyền **đọc** đúng các repository cần thiết.
3. **CI push:** tách credential push khỏi credential pull của production; cấp quyền ghi chỉ nơi cần.
4. **Deploy production:** ưu tiên identity dành cho workload/deploy, scope tối thiểu, thời hạn phù hợp và cơ chế xoay vòng.
5. **Tổ chức:** ưu tiên credential thuộc tổ chức hoặc federated workload identity khi được hỗ trợ; tránh phụ thuộc PAT của một cá nhân cho job sống nhiều năm.

Token nên có **mô tả mục đích, chủ sở hữu, ngày hết hạn hoặc lịch review, scope và quy trình thu hồi**. Một PAT có thời hạn vô hạn và quyền ghi rộng là một điểm rủi ro cần đánh giá, ngay cả khi Docker login thành công.

## 11. Credentials khi build, push và deploy

### 11.1. `docker pull` và `docker push`

```bash
docker login registry.example.com

# Pull image có sẵn (cần quyền đọc với private repo):
docker pull registry.example.com/team/api:1.0

# Push chỉ khi có quyền ghi và artifact/tag đúng chủ đích:
docker push registry.example.com/team/api:1.0
```

`push` chỉ hoạt động nếu local image đã được tạo/tag tương ứng và tài khoản có quyền. **Không chạy lệnh push mẫu** trên repository sản xuất trừ khi đó là thao tác phát hành đã được phép. Đăng nhập thành công không kiểm tra tính bảo mật hay nguồn gốc của image được đẩy lên.

### 11.2. Buildx và registry

```bash
# Dạng lệnh cho pipeline phát hành có quyền push:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
```

Buildx dùng thông tin registry authentication phù hợp với client/builder và môi trường của nó. Với remote builder hoặc hệ thống CI phức tạp, **cần xác minh credential được chuyển và sử dụng ở đúng nơi**, đồng thời tránh đưa token vào Dockerfile.

**Registry login không phải build secret**. Nếu Dockerfile cần token để cài dependency private từ npm/PyPI/Git, dùng BuildKit `RUN --mount=type=secret` hoặc `type=ssh` phù hợp. Không sử dụng `ARG TOKEN=...` để đưa secret trực tiếp vào Dockerfile layer/history.

### 11.3. Compose

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

Với registry private, lệnh:

```bash
docker compose pull
docker compose up -d
```

cần có phương thức xác thực phù hợp để lấy image, tùy client/daemon và môi trường chạy. Compose **không tự tạo quyền truy cập private registry**; lệnh `docker login` hoặc integration của nền tảng cần được thiết lập trước.

### 11.4. Kubernetes

Kubernetes không tự đọc credential trong `~/.docker/config.json` trên máy phát triển của bạn. Trong môi trường Kubernetes thường cần **imagePullSecrets**, identity của node/workload hoặc tích hợp credential provider phù hợp.

**Không sao chép toàn bộ `config.json` cá nhân**, nhất là file chứa token cho nhiều registry, vào Secret của cluster nếu không cần. Cấp quyền đúng namespace và repository, dùng cơ chế secrets quản lý tập trung, rotation và audit theo chính sách của nền tảng.

## 12. Quy trình phòng ngừa rò rỉ thông tin xác thực

| Rủi ro | Sai lầm thường gặp | Thực hành phù hợp |
| --- | --- | --- |
| Token lộ qua command history | `docker login -p SECRET` | Dùng lời nhắc tương tác hoặc `--password-stdin` |
| Token nằm trong Git | Commit `config.json`, `.env` hoặc `.npmrc` | Ignore secret, scan repository, xử lý lịch sử rò rỉ |
| Token bị lưu yếu ở local | `auths` có Base64 trong `config.json` | Dùng OS keychain/credential helper |
| Dữ liệu từ Docker config lọt vào CI artifact | Archive toàn bộ home directory | Tách `DOCKER_CONFIG`, không upload credential |
| CI giữ quyền quá lớn | PAT cá nhân có quyền push nhiều repo | Credential riêng, scope tối thiểu, rotation |
| Token nằm trong image | `COPY`/`ARG`/`ENV` đưa secret vào build | BuildKit secrets hoặc runtime secret manager |
| Registry dùng TLS không đáng tin | Vội bật insecure registry để vượt x509 | Cấu hình CA hợp lệ, xác minh hostname/certificate |
| Token bị lộ nhưng vẫn hợp lệ | Chỉ chạy `docker logout` | Thu hồi token tại nhà cung cấp, cấp mới, rà soát truy cập |
| Credentials dùng chung giữa nhiều job | Runner persistent, một profile Docker CLI | Runner cô lập, profile riêng, quản lý helper và cleanup |
| Nhầm host/cổng registry | Login `registry:443`, pull `registry:5000` | Chuẩn hóa image reference và registry endpoint |

### Quy tắc với Git và log

Với repository chứa ứng dụng Docker, nên có ignore rules phù hợp cho các file secret **thật sự được sử dụng trong dự án**. Nhưng `.gitignore` và `.dockerignore` chỉ giảm nguy cơ; chúng **không bảo vệ** những secret đã từng được commit hoặc nằm trong image layer trước đó.

Nếu phát hiện credential trong log hoặc Git:

1. **Thu hồi/vô hiệu hóa token tại registry/identity provider** ngay khi được phép theo quy trình sự cố.
2. Tạo credential mới, thay ở CI/vault và kiểm tra quyền tối thiểu.
3. Đánh giá nơi token đã xuất hiện: Git history, CI logs, artifact, Docker image/layer, file backup.
4. Rà soát audit/access logs, image tags/digests và khả năng bị push artifact trái phép.
5. Làm sạch nơi lộ theo chính sách, nhưng **đừng coi việc xóa file khỏi commit mới là đủ** khi token đã bị công khai.

**Không in token hoặc credential store data để “chứng minh đã bị lộ”.** Sử dụng metadata, token ID/mô tả và sự kiện audit nếu hệ thống hỗ trợ.

## 13. Chẩn đoán `unauthorized`, `denied` và lỗi helper

Khi đăng nhập hoặc pull/push không thành công, tránh thử mọi mật khẩu/tokens nhiều lần theo cách thủ công. Kiểm tra có hệ thống:

1. **Xác định endpoint:** host, port, có đang dùng Docker Hub hay registry khác, image reference có đúng không?
2. **Xác định cách CLI chọn credential:** `DOCKER_CONFIG`, `--config`, `credsStore`, `credHelpers`, helper trên `PATH`.
3. **Xác định danh tính và token:** còn hiệu lực, đúng username, đúng loại token, có bị thu hồi/expired?
4. **Xác định quyền:** repository có tồn tại, token có `pull`/`push` đúng scope không?
5. **Kiểm tra TLS/proxy/SSO:** có lỗi CA, proxy, hostname, chính sách tổ chức?
6. **Kiểm tra môi trường build/deploy:** dùng cùng Docker context/profile/runner không, Buildx/Kubernetes có integration credential riêng không?

| Thông báo/triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `unauthorized: incorrect username or password` | Username/token sai, token hết hạn hoặc loại token không phù hợp | Xác minh danh tính và tạo token mới khi cần; không log secret |
| `denied: requested access to the resource is denied` | Đã xác thực nhưng thiếu quyền repository hoặc tên repo sai | Kiểm tra namespace, owner, permission/scopes và chính sách |
| Login được nhưng push bị `denied` | Credential chỉ có quyền đọc | Cấp quyền ghi đúng repository cho job được phép push |
| `error getting credentials` | Credential helper thiếu, lỗi hoặc kho bí mật chưa hoạt động | Kiểm tra `credsStore`/`credHelpers`, helper trên `PATH` và cấu hình keychain |
| `exec: "docker-credential-xxx": executable file not found` | Cấu hình suffix helper có nhưng binary chưa cài hoặc không nằm trên `PATH` | Cài/configure helper phù hợp; không sửa bừa file có secret |
| `x509: certificate signed by unknown authority` | CA của registry/proxy không được tin cậy | Cài chain/CA hợp lệ cho client/daemon theo hướng dẫn |
| `server gave HTTP response to HTTPS client` | Registry/TLS hoặc proxy endpoint không khớp | Sửa cấu hình TLS/endpoint; không vội bật insecure |
| `no basic auth credentials` | Client/builder không lấy được credential cần thiết | Kiểm tra profile CLI, helper và credential forwarding |
| Anonymous pull thành công nhưng private pull lỗi | Public repo không cần xác thực | Thử private repo test có quyền và kiểm tra scope |
| Logout thành công nhưng token vẫn dùng được ở nơi khác | Logout chỉ xóa bản sao credential cục bộ | Revoke token từ phía nhà cung cấp nếu cần ngăn truy cập |
| CI local chạy được nhưng runner lỗi | Secret chưa inject, sai registry, helper không có, profile khác | Xem cấu hình CI/runner và metadata, không in token |
| Docker Hub login yêu cầu browser trên CI | Device-code flow không phù hợp automation | Dùng token/short-lived identity phù hợp và `--password-stdin` |

### Kiểm tra cấu hình mà không in bí mật

Có thể xác định thư mục config CLI đang dùng bằng cách kiểm tra biến môi trường/`--config` trong môi trường thích hợp. Khi cần kiểm tra file, **chỉ xem tên khóa cấu hình** trong một môi trường đáng tin cậy; không dùng `cat ~/.docker/config.json` rồi dán nguyên output vào ticket.

Nếu có `jq` và có quyền truy cập file config:

```bash
# Chỉ hiển thị các tên khóa cấp cao, không in giá trị auth/token:
jq -r 'keys[]' "$HOME/.docker/config.json"
```

Đây là ví dụ chỉ cho CLI dùng file mặc định trên Linux/macOS; nếu `DOCKER_CONFIG` được thay đổi, cần chọn đúng file. Nếu không có `jq`, dùng trình đọc JSON phù hợp với quy định bảo mật của môi trường.

**Không dùng các lệnh credential helper `get` để in secret phục vụ debugging**. Sự tồn tại và khả năng gọi helper nên được kiểm tra bằng cấu hình/đường dẫn executable/telemetry phù hợp, không lấy secret ra ngoài kho bí mật.

## 14. Câu hỏi và tình huống tự kiểm tra

**Câu 1.** Tại sao `docker login` nhận tên registry mà không nhận toàn bộ `registry.example.com/team/api:1.0`?

**Câu 2.** Đăng nhập Docker Hub bằng `docker login` và `docker login -u alice` có thể khác nhau như thế nào?

**Câu 3.** Vì sao lệnh `docker login -u alice -p MY_SECRET` là một cách làm rủi ro?

**Câu 4.** `--password-stdin` giải quyết nguy cơ nào? Nó có bảo vệ secret khỏi mọi loại rò rỉ không?

**Câu 5.** Nếu `auths` có trường `auth` được Base64-encoded, có thể coi đó là dữ liệu được mã hóa bảo mật không?

**Câu 6.** `credsStore` và `credHelpers` khác nhau ra sao? Khi cùng tồn tại, helper nào được chọn cho registry có mục `credHelpers` riêng?

**Câu 7.** Một job đã `docker login` thành công nhưng `docker push` bị `denied`. Hãy chỉ ra ít nhất ba điều cần kiểm tra.

**Câu 8.** `docker logout` có làm token đã lộ trong Git history hết hiệu lực không? Phải làm gì?

**Câu 9.** CI có secret riêng cho registry. Vì sao không nên ghi token vào `ARG` của Dockerfile để build nhanh?

**Câu 10.** Dockerfile dùng image private trong `FROM`. Token cần được cấp cho bên nào? Nó khác token mà `RUN npm ci` có thể cần thế nào?

**Câu 11.** Vì sao `docker pull alpine:3.23` thành công không đủ chứng minh bạn có quyền với private repository?

**Câu 12.** Một registry nội bộ dùng chứng chỉ do CA doanh nghiệp cấp. Docker báo `x509: certificate signed by unknown authority`. Hướng xử lý hợp lý là gì?

**Câu 13.** Vì sao dùng `DOCKER_CONFIG` riêng cho một CI job vẫn chưa chắc cô lập hoàn toàn secret nếu helper mặc định dùng chung OS keychain?

**Câu 14.** Hãy nêu cấu hình danh tính thích hợp cho ba trường hợp: laptop developer, CI push image và production chỉ pull image.

### Gợi ý đáp án

1. Login xác thực tới **registry endpoint**; repository/tag được dùng khi pull/push và phân quyền repository.
2. Không có `-u`, Docker Hub thường dùng **device-code/browser flow**; có `-u` thì CLI dùng username và hỏi secret/token.
3. Secret là đối số lệnh nên có thể lộ qua shell history, process listing hoặc log.
4. Giúp truyền secret qua stdin thay cho command-line argument; vẫn cần bảo vệ biến, secret manager, runtime và logs.
5. **Không.** Base64 có thể giải mã dễ dàng; dùng credential store/helper và kiểm soát quyền file.
6. `credsStore` là helper mặc định; `credHelpers` chỉ định helper theo registry và **được ưu tiên** cho registry đó.
7. Tên repository/namespace, quyền `push` của token, trạng thái token, hostname/cổng registry, user/CI profile thực sự đang dùng.
8. Không. Phải **revoke/vô hiệu hóa token tại nhà cung cấp**, cấp mới, rà soát log và xử lý nơi lộ.
9. Build args hoặc layer/history có thể làm lộ secret; dùng registry auth riêng cho pull/push và BuildKit secret mount cho package private trong `RUN`.
10. Credential để truy cập **registry image** cần có sẵn ở client/builder khi resolve/pull `FROM`. Token npm trong `RUN` là **bí mật của package registry**, nên cấp bằng BuildKit `type=secret`/`ssh` phù hợp.
11. Vì public image có thể được pull **ẩn danh**; cần kiểm tra private repo được phép hoặc xem policy/authorization thực tế.
12. Cài/trust CA đúng cho Docker daemon/client và xác minh hostname/chain TLS; không tùy tiện tắt bảo vệ HTTPS.
13. Config tạm cô lập file CLI, nhưng credential helper dùng **kho hệ điều hành chung** có thể chia sẻ entry giữa nhiều profile; cần kiểm tra helper và runner isolation.
14. Laptop: browser login/PAT + keychain. CI push: credential tổ chức/workload có quyền push tối thiểu hoặc OIDC. Production pull: identity chỉ đọc đúng repository, rotate được.

## Tài liệu tham khảo chính thức

- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): device-code flow, `--username`, `--password-stdin`, credential stores và helpers.
- [Docker CLI — docker logout](https://docs.docker.com/reference/cli/docker/logout/): đăng xuất khỏi registry.
- [Docker CLI configuration](https://docs.docker.com/reference/cli/docker/): `config.json`, `DOCKER_CONFIG`, `credsStore` và `credHelpers`.
- [Docker Hub — Access tokens](https://docs.docker.com/security/access-tokens/): PAT, OAT, OIDC và cách chọn loại token theo workload.
- [Docker Hub — Personal access tokens](https://docs.docker.com/security/access-tokens/personal-access-tokens/): tạo, thay đổi, vô hiệu hóa và thu hồi PAT.
- [Docker Hub — Organization access tokens](https://docs.docker.com/security/access-tokens/organization-access-tokens/): nguyên tắc cấp quyền và vòng đời OAT.
- [Docker Registry authentication](https://docs.docker.com/reference/api/registry/auth/): cơ chế `401`, `WWW-Authenticate`, Bearer token và scopes.
- [Docker Build — Secrets](https://docs.docker.com/build/building/secrets/): cách cấp bí mật vào lệnh build mà không nhúng chúng vào image.
- [Docker Engine — Verify repository client certificate](https://docs.docker.com/engine/security/certificates/): cơ chế trust CA và certificates cho private registry.

**Điểm cần ghi nhớ:** `docker login` tạo khả năng xác thực registry, **không tự cấp quyền repository**. Khi thao tác tương tác, ưu tiên browser flow/PAT và credential helper; trong automation, dùng token có scope tối thiểu hoặc identity ngắn hạn và truyền secret qua `--password-stdin`. `docker logout` chỉ gỡ credential **ở phía client**; khi bị lộ phải **thu hồi token tại nhà cung cấp**, đánh giá truy cập và xoay vòng thông tin xác thực.
