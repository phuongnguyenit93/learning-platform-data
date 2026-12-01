# Quản lý nhiều môi trường bằng docker context

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Docker context** là gì, liên hệ giữa Docker CLI, Docker Engine và endpoint mà CLI sẽ gửi yêu cầu tới.
- Tạo, xem, chuyển đổi, cập nhật, xuất, nhập và xóa context; phân biệt context đang được lưu mặc định với context chỉ dùng cho một lệnh.
- Kết nối Docker Engine từ xa qua **SSH** hoặc **TCP có TLS**, nhận biết điều kiện cần trên máy chủ và nguyên tắc cấp quyền.
- Dự đoán tác dụng của `DOCKER_CONTEXT`, `DOCKER_HOST`, `docker context use` và tùy chọn `docker --context ...`.
- Dùng đúng context khi chạy Docker Compose, kiểm tra tài nguyên và xử lý lỗi kết nối mà không thao tác nhầm vào môi trường production.

## 1. Vì sao cần quản lý nhiều Docker Engine?

Hãy tưởng tượng một lập trình viên phải quản lý ba môi trường:

| Môi trường | Docker Engine thực tế | Công việc |
| --- | --- | --- |
| **Local** | Docker Engine trên máy Linux hoặc trong Docker Desktop | Thử image, chạy ứng dụng khi phát triển. |
| **Staging** | Docker Engine trên máy Linux thử nghiệm | Kiểm thử cấu hình triển khai gần production. |
| **Production** | Docker Engine trên máy chủ vận hành | Quan sát container, xử lý sự cố và triển khai theo quy trình được phép. |

Không có context, người vận hành dễ phải lặp lại địa chỉ Docker daemon và tham số xác thực ở mọi câu lệnh. Một biến môi trường còn sót lại từ phiên làm việc trước có thể khiến lệnh gửi đến máy chủ không mong muốn.

**Docker context** đặt tên cho một cấu hình kết nối tới Docker daemon. Một context thường có tên, mô tả, endpoint và có thể có thông tin TLS. Docker CLI đọc cấu hình đó để biết **đang điều khiển Docker Engine nào**.

Ví dụ:

~~~mermaid
flowchart LR
    U["Người dùng / CI<br/>Docker CLI"] --> C{"Chọn context"}
    C -->|"local"| L["Docker Engine local<br/>Unix socket / named pipe"]
    C -->|"staging"| S["Docker Engine staging<br/>SSH"]
    C -->|"production"| P["Docker Engine production<br/>SSH hoặc TLS"]
    L --> LC["Container, image,<br/>network, volume local"]
    S --> SC["Tài nguyên staging"]
    P --> PC["Tài nguyên production"]
~~~

Docker CLI là **client**. Docker Engine (daemon, thường là `dockerd`) là **server** quản lý container, image, network và volume ở máy mà daemon đang chạy. **Chuyển context không di chuyển container, image hay volume giữa các daemon**; nó đổi đích nhận yêu cầu của CLI.

> Một lệnh `docker ps` không mặc định có nghĩa “xem container trên laptop”. Nó xem container của daemon được CLI chọn ở thời điểm thực thi.

## 2. Context lưu những gì và không lưu những gì?

Một context có các thành phần chính:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Name** | Tên dễ nhận biết, chẳng hạn `dev-local`, `team-staging`, `team-prod`. |
| **Description** | Mô tả người quản lý, phạm vi hoặc mục đích để dễ chọn đúng. |
| **Endpoint** | Nơi CLI kết nối: `unix://...`, `npipe://...`, `ssh://...` hoặc `tcp://...`. |
| **TLS configuration/material** | Thiết lập CA, chứng chỉ và khóa client khi endpoint sử dụng TLS. |

Context là **cấu hình ở phía Docker CLI**, không phải một container, một Docker daemon mới, hay bản sao của hệ thống production. Cấu hình Docker CLI thường ở `~/.docker/` trên Linux/macOS, tương đương thư mục hồ sơ người dùng trên Windows; các context được lưu bên dưới `~/.docker/contexts/`, còn lựa chọn mặc định được Docker CLI lưu trong cấu hình client.

Các khái niệm không nên đánh đồng:

- **Docker context:** CLI kết nối tới daemon nào.
- **Docker network:** các container trao đổi mạng như thế nào trong một daemon hoặc hệ thống mạng được thiết kế.
- **Docker Compose project:** một nhóm tài nguyên được Compose triển khai **trên daemon đã chọn**.
- **Docker registry:** nơi lưu trữ và phân phối image; dùng chung registry không có nghĩa các daemon có cùng container.
- **Buildx builder:** cấu hình builder riêng, có thể sử dụng backend/endpoint khác tùy driver và builder đang được chọn; cần kiểm tra thêm khi build image.

Context thường được sử dụng để chọn **một Docker endpoint** cho một lệnh. Nó không cung cấp khả năng triển khai đồng thời tới nhiều máy và không phải hệ thống quản lý quyền người dùng tập trung.

## 3. Xem context và xác minh đang kết nối tới daemon nào

Đầu tiên, xác định Docker CLI đã được cài:

~~~bash
docker --version
docker context ls
~~~

Kết quả minh họa:

~~~text
NAME              DESCRIPTION            DOCKER ENDPOINT
default           Local Docker           unix:///var/run/docker.sock
team-staging *    Staging qua SSH         ssh://deploy@staging.example.internal
team-prod         Production qua SSH      ssh://deploy@prod.example.internal
~~~

Dấu `*` đánh dấu context đang được CLI chọn theo cấu hình hiện hành. Các dòng minh họa phía trên **không phải context mặc định xuất hiện sẵn** trên mọi máy. Docker Desktop và hệ điều hành khác nhau có thể có endpoint/tên context khác; ví dụ trên Windows có thể thấy `npipe://...`.

Các lệnh hữu ích:

~~~bash
# Tên context hiện được chọn
docker context show

# Danh sách context; dấu * thể hiện lựa chọn hiện hành
docker context ls

# Xem mô tả endpoint, TLS và vị trí metadata
docker context inspect team-staging

# Xác thực bằng cách truy vấn daemon (chỉ đọc)
docker --context team-staging version
docker --context team-staging info --format 'Engine={{.Name}} Version={{.ServerVersion}}'
docker --context team-staging ps
~~~

`docker context inspect` chỉ xác nhận **cấu hình kết nối đã lưu**. `docker --context team-staging info` mới thực sự liên lạc với daemon và cho biết thông tin server. Nếu daemon không chạy hoặc xác thực lỗi, context vẫn có thể xuất hiện trong danh sách dù lệnh `info` thất bại.

Thực hành quan trọng: **kiểm tra cả tên context và danh tính daemon** trước các lệnh có tác động như `run`, `compose up`, `stop`, `rm`, `volume rm` hoặc `system prune`.

## 4. Tạo context từ xa qua SSH

Kết nối SSH thường là lựa chọn thuận tiện để quản lý Docker Engine Linux từ xa, vì sử dụng cơ chế đăng nhập và xác minh máy chủ SSH hiện có.

Giả sử tổ chức có Docker daemon trên `staging.example.internal`, người dùng SSH là `deploy`. Cần có:

1. Docker Engine đang chạy trên máy staging.
2. Máy client có Docker CLI, ứng dụng SSH và đường truyền tới cổng SSH của máy staging.
3. Người dùng `deploy` xác thực SSH thành công và **được phép truy cập Docker daemon ở phía máy chủ**. Ví dụ cần quyền với socket Docker hoặc một cấu hình Docker rootless thích hợp.
4. Host key của máy SSH được xác minh; khóa đăng nhập được quản lý an toàn.

Tạo context (chạy trên máy của người vận hành):

~~~bash
docker context create team-staging \
  --description "Docker Engine staging qua SSH" \
  --docker "host=ssh://deploy@staging.example.internal"

docker context inspect team-staging
docker --context team-staging info
docker --context team-staging ps
~~~

Địa chỉ `staging.example.internal` chỉ là **ví dụ**. Thay bằng host thật trong hệ thống bạn có quyền quản trị. Lệnh `context create` chủ yếu tạo cấu hình client; lệnh `info` và `ps` sau đó kiểm tra kết nối thực tế.

Đường đi của yêu cầu:

~~~text
docker --context team-staging ps
    -> Docker CLI đọc endpoint ssh://deploy@staging.example.internal
    -> SSH xác thực vào máy staging
    -> Docker API được chuyển tới Docker socket có quyền truy cập trên staging
    -> Docker daemon staging liệt kê container của staging
~~~

Nếu có alias trong cấu hình SSH, có thể dùng:

~~~sshconfig
# ~/.ssh/config trên máy client (minh họa)
Host staging-docker
    HostName staging.example.internal
    User deploy
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
~~~

Khi đó:

~~~bash
docker context create team-staging-alias \
  --docker "host=ssh://staging-docker"

docker --context team-staging-alias info
~~~

Nếu chỉ cần một context, bạn có thể chọn dùng endpoint SSH đầy đủ **hoặc** alias rồi đặt tên rõ ràng; không cần tạo cả hai. SSH key phục vụ xác thực ở tầng SSH. Quyền vào Docker daemon trên máy staging vẫn phải được xem riêng; **cho phép thao tác với Docker daemon thông thường có thể tương đương trao quyền quản trị rất rộng trên host**.

### Khi máy chủ có cổng SSH không mặc định

Cấu hình cổng trong `~/.ssh/config` của máy client là cách dễ quản lý:

~~~sshconfig
Host staging-docker
    HostName staging.example.internal
    User deploy
    Port 2222
    IdentityFile ~/.ssh/id_ed25519
~~~

Sau đó endpoint trong context vẫn là `ssh://staging-docker`. Đảm bảo SSH và Docker trên máy từ xa thực sự hỗ trợ cấu hình này.

## 5. Context sử dụng Docker Engine qua TCP có TLS

Khi hạ tầng yêu cầu kết nối TCP thay vì SSH, Docker daemon có thể được cấu hình TLS với xác minh chứng chỉ. Cổng `2376` thường được dùng cho Docker API qua TLS. Đây là cấu hình cần triển khai đồng bộ ở **daemon** (địa chỉ lắng nghe, chứng chỉ server, CA, firewall) và **client** (CA, cert, key).

Ví dụ tạo context sau khi hạ tầng đã cấp đầy đủ chứng chỉ:

~~~bash
docker context create team-staging-tls \
  --description "Staging Docker API qua TLS" \
  --docker "host=tcp://staging.example.internal:2376,ca=/path/to/ca.pem,cert=/path/to/cert.pem,key=/path/to/key.pem"

docker --context team-staging-tls info
~~~

Các đường dẫn `/path/to/...` là **placeholder**, không chạy nguyên xi. Đây là đường dẫn file trên **máy client** khi tạo context; file có thể chứa vật liệu xác thực nhạy cảm. Phải xác minh chứng chỉ máy chủ và bảo vệ khóa riêng, đồng thời hạn chế các host/client được phép kết nối.

**Không mở Docker API thuần TCP không xác thực ra mạng** (thường liên quan đến cổng `2375`). Ai truy cập được API Docker có thể kiểm soát container và thực hiện thao tác ảnh hưởng lớn đến host. Với môi trường nhỏ, SSH thường giảm công việc quản lý TLS riêng cho Docker API.

| Phương án | Xác thực và mã hóa | Khi phù hợp |
| --- | --- | --- |
| `unix:///var/run/docker.sock` | Quyền truy cập Unix socket trên Linux host | CLI và daemon cùng máy hoặc cùng môi trường Linux. |
| `npipe://...` | Quyền truy cập named pipe trên Windows | Docker Engine/Desktop trên Windows, tùy chế độ chạy. |
| `ssh://user@host` | SSH host key + cơ chế xác thực SSH | Quản trị Docker Engine Linux từ xa theo quyền SSH. |
| `tcp://host:2376` + TLS | Xác minh chứng chỉ CA/server và xác thực client theo cấu hình | Môi trường cần Docker API qua TCP đã được bảo vệ. |

Docker context **không tự bật SSH server, TLS hay mở mạng trên daemon**; cần chuẩn bị kết nối từ phía máy chủ trước.

## 6. Chọn context: tạm thời, theo phiên shell hay mặc định lâu dài?

Có ba cách phổ biến để đổi daemon đích:

### 6.1. Chỉ áp dụng cho một lệnh — nên ưu tiên cho production

~~~bash
docker --context team-prod ps
docker --context team-staging image ls
docker --context default info
~~~

Tùy chọn `--context` là **global option** của Docker CLI, nên đặt trước tên lệnh con: `docker --context team-prod ps`. Nó chỉ tác động tới lệnh được gọi, **không sửa lựa chọn mặc định cho các terminal về sau**.

### 6.2. Chọn cho phiên shell bằng biến môi trường

Bash/Zsh:

~~~bash
export DOCKER_CONTEXT=team-staging
docker context show
docker info

# Hủy lựa chọn theo biến môi trường
unset DOCKER_CONTEXT
~~~

PowerShell:

~~~powershell
$env:DOCKER_CONTEXT = 'team-staging'
docker context show
docker info

# Xóa biến trong phiên PowerShell hiện tại
Remove-Item Env:DOCKER_CONTEXT -ErrorAction SilentlyContinue
~~~

`DOCKER_CONTEXT` ghi đè context mặc định đã chọn bằng `docker context use`. Nó cũng được Docker CLI ưu tiên hơn biến `DOCKER_HOST`.

### 6.3. Đổi context mặc định được ghi vào cấu hình CLI

~~~bash
docker context use team-staging
docker context show
docker ps

# Chuyển lại context local có tên phù hợp
docker context use default
~~~

`docker context use` **lưu lựa chọn vào cấu hình Docker CLI**, vì vậy các terminal dùng chung cấu hình client có thể chịu ảnh hưởng sau đó. Nếu máy bạn dùng Docker Desktop, context local có thể tên khác `default`; hãy chọn tên lấy từ `docker context ls`. Nếu `DOCKER_CONTEXT` vẫn được đặt thì lệnh `docker context use` chưa chắc thay đổi **đích hiệu lực** trong shell cho tới khi biến được bỏ.

### 6.4. Thứ tự ưu tiên và bẫy từ DOCKER_HOST

| Cách chỉ định | Phạm vi | Cách kiểm tra |
| --- | --- | --- |
| `docker --context NAME ...` | Một lần gọi CLI; chỉ rõ context cho lệnh đó. | `docker --context NAME info` |
| `DOCKER_CONTEXT=NAME` | Theo môi trường tiến trình/shell, ghi đè context mặc định và `DOCKER_HOST`. | `docker context show`, `docker info` |
| `DOCKER_HOST=ssh://...` hoặc `tcp://...` | Chọn endpoint trực tiếp nếu không bị chỉ định context ở mức ưu tiên cao hơn ghi đè. | `docker info` |
| `docker context use NAME` | Lựa chọn mặc định được lưu trong Docker CLI config. | `docker context show` |
| Cấu hình mặc định khi không override | Endpoint Docker mặc định của môi trường đang dùng. | `docker context ls`, `docker info` |

Không kết hợp tùy tiện `-H/--host` với `--context` hoặc các biến môi trường mâu thuẫn; tùy phiên bản CLI có thể bị từ chối hoặc chọn endpoint khác dự kiến. Khi nghi ngờ, hãy kiểm tra môi trường shell:

~~~bash
# Bash/Zsh
printf 'DOCKER_CONTEXT=%s\nDOCKER_HOST=%s\n' "$DOCKER_CONTEXT" "$DOCKER_HOST"
docker context show
docker info --format 'Engine={{.Name}}'
~~~

Trong PowerShell:

~~~powershell
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
docker context show
docker info --format 'Engine={{.Name}}'
~~~

Nếu cần chỉ định rõ đích cho một câu lệnh quan trọng, dùng `docker --context tên-môi-trường ...`, đồng thời xác nhận endpoint trong `docker context inspect` và danh tính server qua `docker info`.

## 7. Dùng Docker Compose với nhiều môi trường

Compose là một **lệnh con của Docker CLI** ở dạng `docker compose`. Nó kế thừa cơ chế chọn daemon, bao gồm global flag `--context` và các biến môi trường Docker.

Giả sử có file `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
    restart: unless-stopped
~~~

Quan sát hai môi trường bằng lệnh chỉ đọc:

~~~bash
docker --context team-staging compose -f compose.yaml ps
docker --context team-prod compose -f compose.yaml ps
~~~

Triển khai thử nghiệm trên staging sau khi đã kiểm tra cấu hình:

~~~bash
docker compose -f compose.yaml config
docker --context team-staging compose -f compose.yaml -p demo-staging up -d
docker --context team-staging compose -f compose.yaml -p demo-staging ps
~~~

Tên project `demo-staging` giúp quản lý tài nguyên Compose rõ hơn trên **daemon đã chọn**. Nó không thay thế context và không tự tạo ranh giới mạng với production. Chỉ chạy `up -d` với daemon thử nghiệm mà bạn sở hữu; lệnh đó tạo/cập nhật tài nguyên trên daemon đích.

### Ba điểm cần hiểu khi chạy Compose ở xa

1. **File Compose được đọc từ máy chạy CLI**, nhưng container/network/volume được tạo ở daemon đích. Khi context là staging, Docker Engine staging chạy workload.
2. **Bind mount trỏ tới đường dẫn ở máy chạy daemon**. Ví dụ `/srv/app-data:/data` khi dùng daemon staging cần được hiểu là `/srv/app-data` trên **staging**, không phải thư mục có cùng tên ở laptop; Docker Desktop có những cơ chế chia sẻ file riêng cho môi trường local.
3. **Cổng published nằm ở host chạy daemon**. Với ví dụ `8080:80`, cổng 8080 được xuất bản trên host staging theo địa chỉ bind và firewall thực tế. Việc người dùng có thể mở `localhost:8080` trên laptop còn phụ thuộc vào vị trí daemon và cách tạo kết nối/tunnel; Docker context **không tự làm port forwarding** cho ứng dụng.

Khi build image từ Compose trên daemon từ xa, hãy xác định rõ builder đang được sử dụng và nơi image sẽ xuất hiện. Context lựa chọn endpoint Docker, nhưng Buildx có cấu hình builder riêng; lệnh `docker buildx ls` giúp kiểm tra builder hiện hành trước workflow build/push.

## 8. Quy trình thao tác an toàn với staging và production

Với cùng một máy cá nhân có thể kết nối tới nhiều môi trường, một thói quen quan trọng là **xác minh đích ở đầu mỗi thao tác có tác động**.

Giả sử production được đặt tên `team-prod` và staging là `team-staging`:

~~~bash
# 1. Xem các context có trong client
docker context ls

# 2. Xem endpoint đã cấu hình cho từng context
docker context inspect team-staging
docker context inspect team-prod

# 3. Kiểm tra daemon bằng lệnh chỉ đọc
docker --context team-staging info --format 'Name={{.Name}} Version={{.ServerVersion}}'
docker --context team-prod info --format 'Name={{.Name}} Version={{.ServerVersion}}'

# 4. Quan sát các container của môi trường được chỉ định
docker --context team-staging ps
docker --context team-prod ps
~~~

Sau khi xác minh và có thay đổi cần thiết, có thể chạy lệnh với context được ghi rõ:

~~~bash
# Ví dụ minh họa, chỉ dành cho môi trường staging được phép thao tác
docker --context team-staging compose -f compose.yaml -p demo-staging up -d
~~~

Trong CI/CD, tránh phụ thuộc vào context mặc định của tài khoản chạy job. Hãy cấu hình endpoint và thông tin xác thực theo môi trường, đặt tên rõ ràng, kiểm tra daemon đích rồi gọi Docker/Compose với context cụ thể. Credential nên được cung cấp bằng phương thức quản lý bí mật của nền tảng CI, không nhúng khóa riêng vào repository.

Đặc biệt với production, nên dùng quyền người dùng phù hợp, SSH host key/TLS verification, cơ chế audit và quy trình duyệt thay đổi. Docker context là công cụ **định tuyến lệnh**, không tự xác thực rằng người dùng “được phép deploy production”.

## 9. Cập nhật, sao lưu, chuyển máy và xóa context

### 9.1. Cập nhật mô tả hoặc endpoint

~~~bash
docker context update team-staging \
  --description "Staging Docker Engine - team backend"

docker context update team-staging \
  --docker "host=ssh://deploy@new-staging.example.internal"

docker context inspect team-staging
~~~

Lệnh `docker context update` **đổi cấu hình client**, không di chuyển Docker Engine hay dữ liệu từ máy cũ sang máy mới. Nếu endpoint đổi, cùng một tên context có thể trỏ tới một daemon khác hoàn toàn; vì vậy cần xác minh `docker --context team-staging info` sau khi cập nhật.

### 9.2. Export và import

~~~bash
# Trên máy nguồn
docker context export team-staging team-staging.dockercontext

# Trên máy đích, sau khi chuyển file theo kênh bảo mật
docker context import team-staging team-staging.dockercontext

# Kiểm tra cấu hình và khả năng kết nối
docker context inspect team-staging
docker --context team-staging info
~~~

Export tạo **gói cấu hình context**, không sao lưu image/container/volume của Docker Engine. Tùy cách cấu hình context, gói export có thể chứa **vật liệu TLS nhạy cảm**; hãy kiểm soát quyền đọc, lưu trữ và vận chuyển của file. Context SSH vẫn cần người dùng trên máy đích có cấu hình/khóa SSH và quyền truy cập remote phù hợp; import không biến một máy chưa có quyền thành máy đã được cấp quyền.

Nếu máy đích đã tồn tại context cùng tên, cần quyết định tên mới hoặc xử lý trùng tên một cách chủ động. Không nên tự động ghi đè cấu hình kết nối production.

### 9.3. Xóa context không còn sử dụng

~~~bash
# Đang dùng context local hay context còn hợp lệ khác
docker context use default

# Xóa cấu hình context không còn cần thiết
docker context rm team-staging-alias

docker context ls
~~~

Chỉ thực hiện khi `team-staging-alias` tồn tại và **không phải context đang được dùng**. Thay `default` bằng tên context local chính xác trong máy bạn nếu khác. `docker context rm` chỉ xóa **cấu hình context ở client**, **không xóa container, network, volume hay daemon** trên host từ xa.

## 10. Tình huống chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách xác minh hoặc xử lý |
| --- | --- | --- |
| `docker: context "X" does not exist` | Gõ sai tên, cấu hình chưa được tạo/import hoặc khác `DOCKER_CONFIG`. | `docker context ls`, kiểm tra tên và vị trí cấu hình CLI. |
| `Cannot connect to the Docker daemon` | Daemon dừng, endpoint sai, firewall/cổng, quyền socket hoặc TLS/SSH lỗi. | `docker context inspect`, `docker --context X info`, kiểm tra daemon phía server. |
| SSH báo `Permission denied (publickey)` | Chưa đúng user, khóa SSH, agent hoặc chính sách máy chủ. | Thử `ssh user@host`, kiểm tra `~/.ssh/config`, quyền và host key. |
| SSH đăng nhập được nhưng Docker báo `permission denied` ở socket | Tài khoản SSH không có quyền tới Docker socket hoặc cấu hình rootless khác dự kiến. | Kiểm tra quyền socket và cách daemon đang chạy trên host; cấp quyền theo chính sách tổ chức. |
| TLS báo lỗi `x509` hoặc chứng chỉ | Sai CA, hostname, chứng chỉ hết hạn, thời gian hệ thống lệch. | Kiểm tra server certificate, CA và file cert/key đã gắn vào context. |
| `docker context use staging` rồi vẫn thấy production | `DOCKER_CONTEXT` hoặc endpoint override đang có hiệu lực; nhiều shell dùng chung config. | In các biến Docker, xem `docker context show` rồi truy vấn `docker info`. |
| `docker ps` khác kết quả SSH trực tiếp vào host | Docker CLI đang chọn context/daemon khác, hoặc SSH user trỏ tới rootless daemon khác. | So sánh endpoint, engine name, socket và quyền user. |
| Compose chạy nhưng không thấy ứng dụng ở `localhost:8080` | Cổng publish nằm trên host của daemon từ xa, hoặc firewall/app chưa mở. | Xác minh `docker --context X compose ps`, IP staging, port binding và đường mạng. |
| Compose bind mount không có dữ liệu như mong đợi | Đường dẫn mount được giải quyết ở phía daemon, không phải máy CLI. | Kiểm tra đường dẫn trên host remote và cách Compose khai báo mount. |
| `docker buildx build` dùng builder không mong đợi | Builder được chọn độc lập hoặc có thiết lập trong môi trường làm việc. | `docker buildx ls` và `docker buildx inspect`, xác định builder trước khi build. |

Hướng chẩn đoán theo thứ tự:

1. Xác định **cấu hình**: `docker context ls` và `docker context inspect NAME`.
2. Xác định **override**: `DOCKER_CONTEXT`, `DOCKER_HOST`, global flags, `DOCKER_CONFIG`.
3. Xác định **daemon thực sự**: `docker --context NAME version` và `docker --context NAME info`.
4. Kiểm tra **đường kết nối và quyền**: SSH/TLS/socket, firewall, máy chủ từ xa.
5. Mới kiểm tra **ứng dụng**: image, Compose project, container log, volume và port trên daemon đích.

Phân tách các tầng này giúp tránh sửa file Compose hoặc Dockerfile trong khi lỗi thực tế nằm ở việc CLI kết nối sai Docker Engine.

## 11. Thực hành không cần máy chủ từ xa: tạo context bản sao

Bạn có thể thực hành danh sách và lựa chọn context ngay trên một Docker Engine đang hoạt động, không cần staging thật. Bài thực hành này **không tạo container mới** và không chuyển dữ liệu giữa daemon.

Trên Bash/Zsh:

~~~bash
# Xem context đang hoạt động và đảm bảo daemon kết nối được
docker context show
docker info --format 'Name={{.Name}}'

# Tạo một context mới sao chép endpoint của context đang chọn
docker context create --from "$(docker context show)" practice-local \
  --description "Ban sao context de thuc hanh"

# Xem cấu hình của context vừa tạo
docker context ls
docker context inspect practice-local

# Truy vấn cùng daemon bằng cách chỉ rõ context; không đổi mặc định
docker --context practice-local info --format 'Name={{.Name}}'
docker --context practice-local ps

# Xóa cấu hình thực hành khi hoàn thành
docker context rm practice-local
~~~

Điều kiện: Docker CLI đang kết nối tới một daemon hợp lệ; tên `practice-local` chưa tồn tại; bạn chạy Bash/Zsh hoặc chỉnh lại cú pháp command substitution cho shell đang dùng. Với PowerShell, ở bước tạo context có thể dùng:

~~~powershell
$originalContext = docker context show
docker context create --from $originalContext practice-local --description "Ban sao context de thuc hanh"
docker --context practice-local info
docker context rm practice-local
~~~

Nếu có biến môi trường `DOCKER_HOST`/`DOCKER_CONTEXT` đang ghi đè endpoint, hãy kiểm tra trước khi làm bài để bảo đảm context được sao chép đúng như dự định. Vì bài này chỉ dùng `--context` cho các truy vấn và không gọi `docker context use practice-local`, lựa chọn mặc định được giữ nguyên.

### Câu hỏi tự kiểm tra

**1.** Hai context tên `staging-a` và `staging-b` cùng trỏ đến một Docker Engine. Khi chuyển tên context, image có bị sao chép không?

*Đáp án:* Không. Hai context là hai cấu hình client trỏ đến cùng daemon; tài nguyên không được nhân bản.

**2.** Người vận hành dùng `docker context use team-staging` nhưng đã `export DOCKER_CONTEXT=team-prod` từ trước. `docker ps` sẽ kiểm tra daemon nào?

*Đáp án:* Theo `DOCKER_CONTEXT=team-prod` nếu không có chỉ định khác ở cấp lệnh. `docker context use` chỉ đổi lựa chọn mặc định trong cấu hình CLI.

**3.** Một Compose file có bind mount `/srv/files:/data`, được chạy qua context SSH đến staging. `/srv/files` thuộc máy nào?

*Đáp án:* Đường dẫn được bind trên **host chạy Docker daemon staging**; không tự động trỏ đến đường dẫn trên laptop gọi lệnh.

**4.** Vì sao khi xác nhận kết nối không nên chỉ nhìn dấu `*` từ `docker context ls`?

*Đáp án:* Context lưu metadata mà không chứng minh daemon có thể kết nối. Override môi trường có thể làm thay đổi đích. Dùng `docker --context NAME info` để xác nhận daemon trả lời.

**5.** Xóa một context bằng `docker context rm` có xóa container production không?

*Đáp án:* Không. Nó chỉ xóa cấu hình kết nối trong Docker CLI của máy thực hiện lệnh.

## 12. Ghi nhớ khi vận hành nhiều môi trường

Sử dụng Docker context hiệu quả là kết hợp ba việc:

1. **Đặt tên đúng mục đích**: local, staging, production và thông tin chủ sở hữu/hạ tầng nếu cần.
2. **Chọn đích một cách tường minh**: ưu tiên `docker --context NAME ...` cho lệnh quan trọng, kiểm tra thêm `docker info` trước thay đổi.
3. **Bảo vệ đường kết nối**: SSH/TLS, quyền truy cập Docker daemon, file khóa, chính sách triển khai và xử lý lỗi.

Điểm mấu chốt: Docker context quản lý **cách Docker CLI kết nối tới Docker Engine**. Khi hiểu chính xác đích của từng lệnh, bạn có thể dùng cùng các lệnh Docker, Dockerfile, Compose và công cụ quan sát để làm việc với nhiều môi trường mà vẫn kiểm soát phạm vi tác động.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): khái niệm, cấu trúc, tạo, chọn, xuất và nhập context.
- [Docker CLI — docker context](https://docs.docker.com/reference/cli/docker/context/): cú pháp và các lệnh quản lý context.
- [Docker CLI — docker context use](https://docs.docker.com/reference/cli/docker/context/use/): phạm vi hiệu lực của context mặc định, tùy chọn `--context` và `DOCKER_CONTEXT`.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): kết nối từ xa qua SSH/TLS và nguyên tắc bảo vệ Docker API.
- [Docker Compose — Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): cách Compose sử dụng các biến môi trường của Docker CLI.
