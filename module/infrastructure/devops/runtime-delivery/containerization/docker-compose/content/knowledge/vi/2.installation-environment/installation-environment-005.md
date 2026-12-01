# Xác định Docker context và máy chủ đang nhận lệnh

Khi làm việc với Docker, câu hỏi quan trọng không chỉ là **“Lệnh Docker có chạy được không?”** mà còn là **“Lệnh này sẽ tác động tới Docker Engine nào?”**. Trên cùng một máy tính có thể có Docker Engine cục bộ, Docker Desktop và một hoặc nhiều Docker Engine từ xa. Nếu chọn nhầm đích, lệnh tưởng như vô hại như `docker compose ps` có thể hiển thị nhầm stack; lệnh `docker compose down` có thể dừng ứng dụng ở một máy chủ khác.

Trong chương **Cài đặt và môi trường** của module **DEVOPS_DOCKER_COMPOSE**, bài này hướng dẫn cách nhận diện **Docker context**, tìm endpoint mà Docker CLI/Compose đang dùng, xác minh máy chủ Docker Engine thực sự trả lời, và chuyển context một cách có kiểm soát. Đây là kỹ năng nền tảng để dựng stack Docker Compose nhiều service, network, volume, biến môi trường, healthcheck và kiểm thử tích hợp có thể tái tạo, cũng như chẩn đoán lỗi phụ thuộc, secrets và dữ liệu bền vững.

## 1. Docker context là gì?

**Docker context** là một cấu hình được đặt tên, giúp Docker CLI biết cách kết nối tới một Docker endpoint và các thông tin kết nối liên quan. Với các lệnh Docker thông dụng, endpoint này trỏ tới Docker Engine daemon (`dockerd`) thông qua Unix socket, Windows named pipe, SSH hoặc TCP có bảo mật.

Context không phải là container, image, Compose project hay “môi trường ứng dụng” theo nghĩa biến cấu hình của API. Nó là **cách chọn Docker daemon đích cho câu lệnh**.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Docker **context** | CLI đang nhắm đến endpoint nào? | `default`, `desktop-linux`, `staging`. |
| Docker **endpoint** | Kết nối daemon qua địa chỉ/cơ chế nào? | `unix:///var/run/docker.sock`, `ssh://deploy@stage.example.com`. |
| Docker **Engine** | Daemon nào thực sự tạo/chạy container? | Engine trên laptop hoặc VM staging. |
| Compose **project** | Những service, network và volume nào thuộc cùng ứng dụng? | `docker compose -p demo up -d`. |
| Compose **service** | Kiểu container nào cần chạy trong project? | `api`, `db`, `redis`. |

Ví dụ: cùng một tệp `compose.yaml`, nhưng khi chạy với context `local`, toàn bộ container/network/volume nằm ở Engine cục bộ; khi chạy với context `staging`, các tài nguyên được tạo trên Engine ở staging. Tên service và project có thể giống nhau ở hai Engine, nhưng hai nhóm tài nguyên tồn tại độc lập.

### Mối quan hệ giữa CLI, context và Engine

```mermaid
flowchart TD
    Dev["Người dùng / CI"]
    Cmd["docker ... / docker compose ..."]
    Sel["Chọn endpoint hiệu lực:<br/>--context, DOCKER_CONTEXT,<br/>DOCKER_HOST hoặc context mặc định"]
    CLocal["Context local"]
    CRemote["Context staging"]
    ELocal["Docker Engine cục bộ"]
    ERemote["Docker Engine từ xa"]
    ResourcesA["Containers / networks / volumes<br/>trên máy cục bộ"]
    ResourcesB["Containers / networks / volumes<br/>trên máy staging"]

    Dev --> Cmd --> Sel
    Sel --> CLocal
    Sel --> CRemote
    CLocal --> ELocal --> ResourcesA
    CRemote --> ERemote --> ResourcesB
```

Đây là sơ đồ khái niệm, không có nghĩa một lệnh gửi tới cả hai Engine: **mỗi lần thực thi, CLI chọn một đích hiệu lực** (trừ khi một công cụ tự thực hiện thêm các kết nối ngoài phạm vi câu lệnh đó).

## 2. Vì sao chọn đúng context đặc biệt quan trọng với Docker Compose?

Docker Compose V2 thường được gọi bằng `docker compose` và dùng kết nối tới Docker Engine mà Docker CLI lựa chọn. Compose đọc mô hình dịch vụ từ tệp YAML trên phía máy gọi lệnh, sau đó yêu cầu Engine đích tạo, khởi động, dừng hoặc xóa tài nguyên.

Chẳng hạn:

```bash
docker compose ps
docker compose up -d
docker compose down
```

Các lệnh này tác động đến **Engine được chọn hiện tại**. Trong đó:

- `ps` chỉ thấy container thuộc Compose project trên Engine đích; không thấy service mong đợi chưa chắc là service không tồn tại ở Engine khác.
- `up -d` tạo hoặc cập nhật container, network và volume trên Engine đích.
- `down` dừng/xóa container và network của project trên Engine đích; theo mặc định không xóa named volume, nhưng vẫn có thể gây gián đoạn service nếu dùng sai máy.
- `down -v` còn xóa các volume do Compose quản lý cho project; chỉ nên chạy sau khi đã xác minh rõ đích và dữ liệu được phép xóa.
- `ports` publish cổng trên **máy chủ Engine**, không mặc nhiên là máy tính đang gõ CLI, nhất là với Docker Engine từ xa.
- Bind mount kiểu `./data:/var/lib/app` cần được hiểu theo khả năng và đường dẫn filesystem của runtime/daemon đích. Với Engine từ xa, đường dẫn bind mount không tự động biến thành dữ liệu trên laptop; Compose có thể từ chối mount tương đối hoặc gặp sai đường dẫn. Named volume thường phù hợp hơn khi muốn dữ liệu thuộc về Engine đích.

Bởi vậy, trước khi thao tác với stack, cần trả lời **hai câu độc lập**: (1) CLI đã chọn context/endpoint nào? (2) daemon thực sự trả lời là máy nào?

## 3. Kiểm tra context được cấu hình

### 3.1. Liệt kê các context đã có

```bash
docker context ls
```

Đầu ra minh họa (tên và endpoint thực tế thay đổi theo máy):

```text
NAME            DESCRIPTION                 DOCKER ENDPOINT
default         Current DOCKER_HOST based   unix:///var/run/docker.sock
desktop-linux * Docker Desktop              unix:///home/user/.docker/desktop/docker.sock
staging         Staging via SSH             ssh://deploy@stage.example.com
```

Ký hiệu `*` đánh dấu context hiện được CLI chọn/hiển thị. Ví dụ chỉ minh họa; trên Windows có thể thấy endpoint `npipe:////./pipe/docker_engine`, còn Docker Desktop có thể tạo context `desktop-linux`. Không nên dựa vào một tên context cố định vì tên và endpoint có thể thay đổi theo cách cài đặt hoặc phiên bản.

Lệnh tiếp theo in tên context hiện hành:

```bash
docker context show
```

Ví dụ kết quả:

```text
desktop-linux
```

**Lưu ý:** tên context được in ra hữu ích nhưng chưa đủ để khẳng định daemon thực sự nhận lệnh. Biến môi trường như `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc tùy chọn toàn cục khi gọi Docker có thể thay đổi đích hiệu lực. Phần 4 và 5 hướng dẫn kiểm tra những lớp cấu hình đó.

### 3.2. Xem endpoint trong context

```bash
docker context inspect staging
```

Lệnh này có thể trả về JSON mô tả tên, endpoint, cấu hình TLS và vị trí dữ liệu kết nối. Để chỉ lấy Docker endpoint:

```bash
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
```

Ví dụ:

```text
ssh://deploy@stage.example.com
```

Muốn xem context mặc định/đang chọn, có thể dùng `docker context inspect` mà không truyền tên; nếu lệnh được gọi bằng tùy chọn hoặc biến môi trường chỉ định context thì nên xác minh thêm đích thật bằng `docker info`.

Các endpoint phổ biến:

| Ví dụ endpoint | Ý nghĩa |
|---|---|
| `unix:///var/run/docker.sock` | Unix socket của daemon, thường trên Linux. |
| `npipe:////./pipe/docker_engine` | Windows named pipe để truy cập Docker daemon theo cấu hình máy. |
| `ssh://deploy@stage.example.com` | Kết nối Engine của máy remote thông qua SSH. |
| `tcp://stage.example.com:2376` | TCP endpoint; cần thiết lập TLS/xác thực thích hợp. |

**Tên context không tự chứng minh máy chủ đích là máy nào.** Ví dụ context `staging` hoàn toàn có thể đang trỏ nhầm tới production do cấu hình thủ công. Vì vậy, phải kiểm tra cả endpoint và thông tin do Engine trả về.

## 4. Thứ tự lựa chọn endpoint: context, biến môi trường và tùy chọn lệnh

Docker cho phép lựa chọn đích kết nối theo nhiều cách:

| Cách chọn | Ví dụ | Phạm vi |
|---|---|---|
| Context đã lưu | `docker context use staging` | Đặt lựa chọn mặc định cho các lệnh Docker tiếp theo dùng cùng thư mục cấu hình CLI. |
| Biến `DOCKER_CONTEXT` | `DOCKER_CONTEXT=staging` | Chọn context theo môi trường của tiến trình; có ưu tiên hơn context mặc định đã lưu và `DOCKER_HOST`. |
| Biến `DOCKER_HOST` | `DOCKER_HOST=ssh://deploy@stage.example.com` | Chỉ định daemon endpoint, có thể khiến lệnh không dùng endpoint của context đã lưu. |
| Tùy chọn `--context` | `docker --context staging ps` | Chọn context trực tiếp cho **một lệnh**; ghi đè cấu hình qua các biến môi trường chọn endpoint. |
| Tùy chọn `--host` / `-H` | `docker --host ssh://deploy@stage.example.com ps` | Chỉ định endpoint trực tiếp cho một lệnh. Không nên trộn với `--context` trong cùng lệnh. |

Khi chỉ dùng các cơ chế thông thường, có thể hiểu ngắn gọn:

1. Nếu có `docker --context <tên> ...`, lệnh dùng context được chỉ rõ.
2. Nếu không có tùy chọn chọn đích, `DOCKER_CONTEXT` sẽ chọn context khi được đặt.
3. Nếu không có `DOCKER_CONTEXT`, `DOCKER_HOST` có thể chỉ định endpoint trực tiếp.
4. Nếu không có các giá trị ghi đè đó, CLI dùng context đã chọn bằng `docker context use` hoặc mặc định thích hợp.

Tùy chọn `--host` là một cách chọn endpoint tường minh khác; để tránh nhập nhằng, hãy chọn **một** cơ chế tường minh trong mỗi câu lệnh. CLI và các plugin có thể có các tùy chọn riêng; khi chẩn đoán luôn ghi lại **chính câu lệnh đầy đủ** đang chạy.

### 4.1. Kiểm tra biến môi trường hiện tại

Trên **Linux/macOS (Bash/Zsh)**:

```bash
printf 'DOCKER_CONTEXT=%s\n' "${DOCKER_CONTEXT:-<unset>}"
printf 'DOCKER_HOST=%s\n' "${DOCKER_HOST:-<unset>}"
```

Trên **Windows PowerShell**:

```powershell
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
```

Giá trị rỗng nghĩa là biến chưa đặt hoặc đang rỗng; với PowerShell, nếu cần phân biệt hai trạng thái có thể xem `Get-ChildItem Env:DOCKER_*` và kiểm tra có biến tương ứng hay không. **Không cần in toàn bộ biến môi trường** khi chỉ muốn tìm endpoint, vì chúng có thể chứa thông tin nhạy cảm không liên quan.

Ví dụ, một terminal đang có:

```text
DOCKER_CONTEXT=
DOCKER_HOST=ssh://deploy@stage.example.com
```

Khi đó lệnh Docker không chỉ đơn giản dựa vào context mặc định trong cấu hình; endpoint do `DOCKER_HOST` cung cấp cần được tính đến. Nếu đồng thời đặt `DOCKER_CONTEXT=desktop-linux` thì biến `DOCKER_CONTEXT` có ưu tiên hơn `DOCKER_HOST`.

### 4.2. Kiểm tra đúng nơi lưu context

CLI thường lưu cấu hình trong thư mục `~/.docker` trên Linux/macOS hoặc thư mục cấu hình Docker của người dùng trên Windows. Biến `DOCKER_CONFIG` có thể đổi thư mục cấu hình được dùng. Do đó, **hai terminal, hai tài khoản hệ điều hành hoặc hai phiên CI có thể thấy danh sách context khác nhau** dù dùng cùng máy.

Không nên tự sửa trực tiếp tệp cấu hình của Docker CLI chỉ để đổi endpoint. Hãy dùng các lệnh `docker context ...` và kiểm tra lại trạng thái sau thay đổi.

## 5. Xác minh Docker Engine thật sự đang trả lời

Đây là bước quan trọng nhất trước khi thao tác lên dữ liệu hoặc stack.

### 5.1. Kiểm tra client và server

```bash
docker version
```

Thông thường kết quả có hai phần:

- **Client:** phiên bản Docker CLI trên máy gọi lệnh.
- **Server:** phiên bản Docker Engine mà CLI đang kết nối được.

Nếu chỉ có Client và phần Server báo lỗi kết nối, Docker CLI có thể đã được cài nhưng Engine chưa chạy, endpoint sai, SSH không truy cập được hoặc quyền vào socket không đủ.

Một cách kiểm tra ngắn:

```bash
docker version --format 'Client={{.Client.Version}} | Server={{.Server.Version}}'
```

Khi không kết nối được server, lệnh có thể báo lỗi thay vì hiển thị phiên bản server. Không coi việc có phiên bản **Client** là bằng chứng Engine đích đang hoạt động.

### 5.2. Đọc thông tin mà server thực sự cung cấp

```bash
docker info
```

Trong kết quả, phần thông tin **Server** có các trường như tên host, phiên bản Engine, hệ điều hành, số lượng container/image và cấu hình runtime. Có thể rút gọn:

```bash
docker info --format 'ServerName={{.Name}} | ServerVersion={{.ServerVersion}} | OS={{.OperatingSystem}}'
```

Ví dụ kết quả **giả định**:

```text
ServerName=stage-docker-01 | ServerVersion=27.x | OS=Ubuntu 24.04 LTS
```

**Tên host do Engine tự báo chưa phải bằng chứng nhận dạng tuyệt đối**, vì tên máy có thể trùng hoặc thay đổi. Với máy chủ quan trọng, đối chiếu endpoint SSH/TLS, tên host, môi trường mạng và danh tính hạ tầng do đội vận hành cấp. Không phán đoán chỉ dựa vào chữ `staging` trong tên context.

### 5.3. Luồng kiểm tra tối thiểu trước khi chạy Compose

```bash
docker context ls
docker context show
docker info --format 'ServerName={{.Name}} | OS={{.OperatingSystem}}'
docker compose config --quiet
docker compose ps
```

Ý nghĩa từng bước:

1. `context ls` và `context show` cho biết lựa chọn context CLI đang biểu diễn; mở `context inspect` khi cần biết endpoint.
2. Kiểm tra `DOCKER_CONTEXT`, `DOCKER_HOST` và tùy chọn dòng lệnh nếu có nghi ngờ ghi đè.
3. `docker info` xác minh **daemon thực tế trả lời**.
4. `docker compose config --quiet` kiểm tra cấu hình Compose ở phía máy gọi; **không chứng minh server là máy nào**.
5. `docker compose ps` quan sát tài nguyên Compose project trên **Engine hiệu lực**.

Mỗi khi thay terminal, chạy CI runner khác, đăng nhập người dùng khác hoặc chuyển Docker Desktop, nên lặp lại kiểm tra này.

## 6. Chọn context một cách có kiểm soát

Giả sử có context `staging`. Trước hết xem endpoint và xác minh Engine mà không thay đổi lựa chọn mặc định:

```bash
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
docker --context staging info --format 'ServerName={{.Name}} | OS={{.OperatingSystem}}'
docker --context staging ps
```

Lưu ý cú pháp **tùy chọn toàn cục ở trước lệnh con**: `docker --context staging compose ps`. Cách viết này giúp thể hiện rõ đích ngay tại chỗ chạy Compose.

### 6.1. Chọn context chỉ cho một lệnh

```bash
docker --context staging compose ps
```

Cách này hữu ích trong script hoặc CI: mỗi thao tác có đích tường minh, người đọc câu lệnh không cần dựa vào context của terminal.

Nếu cần triển khai stack lên staging **sau khi đã xác minh endpoint và project**, ví dụ:

```bash
docker --context staging compose -p demo-stack config --quiet
docker --context staging compose -p demo-stack up -d
docker --context staging compose -p demo-stack ps
```

`-p demo-stack` đặt project name; nó **không** chọn Docker Engine. Hai trục cần tách biệt: `--context` chọn Engine, còn `-p` chọn tên project trên Engine đó.

### 6.2. Đổi context mặc định cho các lệnh tiếp theo

```bash
docker context use staging
docker context show
docker info --format 'ServerName={{.Name}}'
```

Sau khi thao tác xong, chuyển về context trước đó đã ghi nhận bằng `docker context show`:

```bash
docker context use default
```

Lệnh chuyển về `default` chỉ là **ví dụ** khi đó thực sự là context ban đầu. Nếu máy đang dùng Docker Desktop với `desktop-linux` hoặc một context khác, phải trả về **đúng tên context ban đầu**, không mặc định rằng `default` luôn tương ứng Engine mong muốn.

**Lưu ý về biến ghi đè:** `docker context use` thay đổi lựa chọn được lưu; nó không nhất thiết thay đổi endpoint hiệu lực của một shell đang đặt `DOCKER_CONTEXT` hoặc `DOCKER_HOST`. Sau mỗi lần chuyển, xác minh lại bằng `docker info` hoặc dùng `--context` tường minh.

### 6.3. Tạo context SSH cho Docker Engine từ xa

Đây là ví dụ quản trị, chỉ dùng với máy chủ mà bạn có quyền truy cập:

```bash
docker context create staging --docker "host=ssh://deploy@stage.example.com"
docker context inspect staging --format '{{.Endpoints.docker.Host}}'
docker --context staging info --format 'ServerName={{.Name}}'
```

Cần có SSH tới máy chủ đó, Docker Engine đang chạy và tài khoản remote có quyền phù hợp đối với Docker daemon. SSH key/agent có thể được sử dụng theo cấu hình SSH hiện hành. Không nên cố giải quyết lỗi quyền bằng cách cấp quyền tùy tiện cho Docker socket: quyền điều khiển Docker daemon thường có mức ảnh hưởng rất cao trên host.

Đối với kết nối TCP trực tiếp, chỉ dùng cấu hình có xác thực và TLS phù hợp. Tránh mở Docker daemon qua TCP không mã hóa/không xác thực (ví dụ cổng 2375) trên mạng có thể bị truy cập ngoài ý muốn.

## 7. Tình huống thực tế với Docker Compose

### Tình huống A: Cùng compose.yaml, kết quả khác nhau

Một dự án có hai service:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "8080:80"

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Provide DB_PASSWORD}"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Với biến `DB_PASSWORD` được cung cấp từ nguồn cấu hình thích hợp, chạy:

```bash
docker --context desktop-linux compose -p training-stack up -d
docker --context desktop-linux compose -p training-stack ps
```

Hai lệnh trên nhắm tới Engine cục bộ (giả sử context `desktop-linux` tồn tại và trỏ đúng máy). Nếu sau đó chạy:

```bash
docker --context staging compose -p training-stack ps
```

kết quả có thể rỗng dù stack đang chạy bình thường ở local. Lý do: `staging` trỏ tới **Engine khác**, còn `-p training-stack` chỉ là tên project trong Engine được chọn.

Nếu người dùng vô tình chạy `docker --context staging compose -p training-stack up -d`, Compose có thể tạo một stack mới ở staging. Khi thay đổi context, phải kiểm tra cả **đích** và **project** trước những lệnh tạo/xóa.

Với service PostgreSQL ở ví dụ, dữ liệu trong named volume `db_data` nằm trên Engine đã nhận lệnh; đây cũng là lý do không nên coi `docker compose down -v` là thao tác “dọn cache” vô hại.

### Tình huống B: Truy cập localhost nhưng không thấy ứng dụng

Bạn dùng context trỏ tới `stage-docker-01` rồi khai báo:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
```

Sau `up -d`, truy cập `http://localhost:8080` trên laptop không thấy ứng dụng. Điều đó có thể hoàn toàn bình thường: `8080` được publish trên **host đang chạy Engine ở staging**, không phải laptop. Cần truy cập host staging bằng địa chỉ mạng phù hợp, hoặc sử dụng SSH tunnel/VPN/reverse proxy được cấp quyền; đồng thời kiểm tra firewall và binding IP của host.

Điều tương tự áp dụng với `127.0.0.1:8080:80`: cổng chỉ bind vào loopback **của host Engine đích**, không phải loopback của máy chạy CLI.

### Tình huống C: Bind mount hoạt động local nhưng lỗi ở remote

Compose local có:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Khi chuyển sang Docker Engine từ xa, thư mục `./site` trên máy developer không tự trở thành thư mục trên server. Tùy cấu hình và nền tảng, Compose có thể báo không hỗ trợ đường dẫn tương đối khi nhắm runtime từ xa hoặc daemon không tìm thấy đúng thư mục. Để triển khai có thể tái tạo, cân nhắc **đóng gói nội dung vào image**, hoặc chuẩn bị volume/dữ liệu trên host đích một cách tường minh.

### Tình huống D: Terminal A chạy local, terminal B chạy staging

Terminal A đã đặt context `desktop-linux`; terminal B lại có `DOCKER_HOST=ssh://deploy@stage.example.com` do script cấu hình. Cả hai cùng chạy `docker compose ps` nhưng thấy kết quả khác nhau. Điều này không chứng tỏ Compose hoạt động bất thường: mỗi terminal có **một tập biến môi trường và endpoint hiệu lực riêng**.

Khi hỗ trợ sự cố, ghi nhận `docker context show`, giá trị `DOCKER_CONTEXT`/`DOCKER_HOST` và thông tin trả về từ `docker info` của **chính terminal đang gặp lỗi**.

## 8. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh / hướng xử lý |
|---|---|---|
| `Cannot connect to the Docker daemon` | Engine chưa chạy, endpoint sai, quyền socket thiếu, SSH/TLS lỗi. | `docker context inspect`; kiểm tra `DOCKER_HOST`/`DOCKER_CONTEXT`; `docker version` và `docker info` để thấy lỗi phía Server. |
| `permission denied` tại `/var/run/docker.sock` | Người dùng không có quyền dùng Unix socket của Docker. | Kiểm tra quyền socket và chính sách cấp quyền Docker của hệ thống; tránh mở quyền bừa bãi. |
| Docker Desktop đã chạy nhưng CLI không thấy Engine | Context chưa đúng, chế độ backend/Engine chưa sẵn sàng hoặc biến môi trường ghi đè. | `docker context ls`; `docker info`; kiểm tra trạng thái Docker Desktop và biến ghi đè. |
| `docker compose ps` không thấy service mong đợi | Sai context, sai project name hoặc stack chưa chạy. | Xác minh `docker info`, `docker compose ls`, `docker compose -p <project> ps` trên đúng Engine. |
| Remote qua SSH báo `Permission denied` / timeout | Sai user, khóa SSH, network hoặc tài khoản remote thiếu quyền Docker. | Kiểm tra truy cập SSH hợp lệ tới máy chủ và quyền Docker phía remote; xem endpoint của context. |
| `docker compose up` thành công nhưng không truy cập được `localhost` | Container và cổng chạy trên host Engine từ xa. | Xem `docker info` và `docker compose ps`; kiểm tra IP/port trên **host đích**. |
| Compose báo lỗi mount không tồn tại / không hỗ trợ đường dẫn | Bind mount trỏ tới filesystem không có trên host remote, hoặc path tương đối không phù hợp. | Kiểm tra đường dẫn ở host Engine; cân nhắc image hoặc volume. |
| Xóa stack ở một nơi nhưng tài nguyên còn ở nơi khác | Đã chạy `down` ở context/project khác. | So sánh Engine qua `docker info` và project name; chỉ thao tác dọn dẹp khi đã xác minh. |

### Quy trình khoanh vùng lỗi theo lớp

```mermaid
flowchart TD
    Start["Lệnh Docker/Compose cho kết quả lạ"]
    S1["Kiểm tra câu lệnh đầy đủ:<br/>--context, --host, -p"]
    S2["Kiểm tra DOCKER_CONTEXT,<br/>DOCKER_HOST và context ls/show"]
    S3["Kiểm tra endpoint bằng context inspect"]
    S4{"docker info truy cập<br/>đúng Engine?"}
    S5["Xử lý kết nối, quyền,<br/>Docker Desktop, SSH/TLS"]
    S6["Xác minh Compose project:<br/>compose ls / compose ps"]
    S7["Kiểm tra service logs,<br/>healthcheck, port, network, volume"]

    Start --> S1 --> S2 --> S3 --> S4
    S4 -->|Không| S5
    S4 -->|Có| S6 --> S7
```

Phân lớp này tránh được việc sửa `compose.yaml` khi nguyên nhân thực ra là đang kết nối sai Docker Engine.

## 9. Checklist trước khi thao tác với môi trường có dữ liệu

Trước các lệnh như `up`, `down`, `rm`, `volume rm` hoặc thao tác ảnh hưởng dữ liệu, hãy tự kiểm tra:

1. **Endpoint:** `docker context inspect <context>` có chỉ đúng host/daemon mong muốn không?
2. **Ghi đè:** `DOCKER_CONTEXT`, `DOCKER_HOST` hoặc `--host` có làm lệch đích thực tế không?
3. **Server:** `docker info` xác nhận đúng máy chủ và Engine đang trả lời?
4. **Compose project:** Thư mục/tệp Compose và `-p`/`COMPOSE_PROJECT_NAME` có khớp dự án dự kiến không?
5. **Dữ liệu:** Volume nào cần giữ? Lệnh dự định chạy có xóa container/network/volume hay không?
6. **Đường dẫn và cổng:** Bind mount và `ports` đang áp dụng cho **host Engine nào**?
7. **Thông tin nhạy cảm:** Các biến môi trường và secrets được cấp đúng cách cho stack; không đưa mật khẩu vào lệnh chụp log, ảnh màn hình hoặc nội dung chia sẻ không cần thiết.

Đối với CI, nên dùng **context tường minh trên mỗi lệnh** hoặc cấu hình endpoint cố định ở job; xác minh host trước các bước triển khai/dọn dẹp. Điều này giảm phụ thuộc vào cấu hình đã lưu trên runner, đặc biệt với job dùng lại máy chạy.

## 10. Bài tập tự kiểm tra

### Bài 1: Phân tích đích của câu lệnh

Một terminal có:

```text
Context đã chọn bằng docker context use: default
DOCKER_HOST=ssh://deploy@stage.example.com
DOCKER_CONTEXT=desktop-linux
```

Hỏi:

1. Nếu chạy `docker ps` mà không thêm tùy chọn, cơ chế nào quyết định đích?
2. Nếu chạy `docker --context staging ps` thì đích nào được yêu cầu?
3. Lệnh nào xác minh Docker Engine thực sự đang trả lời?

**Đáp án:** (1) `DOCKER_CONTEXT=desktop-linux` được ưu tiên hơn `DOCKER_HOST` và context mặc định lưu. (2) Context `staging` được chọn tường minh cho lệnh. (3) `docker info` hoặc `docker --context staging info`, đối chiếu thông tin Server với endpoint đã xác minh.

### Bài 2: Hai project trùng tên

Bạn có cùng project `store-api` trên hai Engine khác nhau. Chạy:

```bash
docker --context staging compose -p store-api ps
```

không thấy container, trong khi truy cập API local vẫn được. Có thể kết luận Compose đã xóa project không?

**Đáp án:** Không. Đầu tiên kiểm tra stack local bằng `docker --context <context-local> compose -p store-api ps`, trong đó `<context-local>` là tên context local thực tế. Compose project name không giúp liệt kê tài nguyên ở Engine khác.

### Bài 3: Lựa chọn hành động an toàn

Bạn dự định chạy `docker compose down -v` để dọn database thử nghiệm nhưng vừa dùng SSH vào một Docker Engine remote. Hãy nêu tối thiểu ba việc cần làm trước khi chạy.

**Đáp án gợi ý:** Xác định context/endpoint bằng `docker context inspect`; xác minh host bằng `docker info`; kiểm tra tên Compose project và volume cần xóa trên đúng Engine; bảo đảm dữ liệu có thể mất hoặc đã được sao lưu. Khi không chắc, không chạy lệnh xóa.

---

**Ghi nhớ:** `docker context ls/show` cho biết cấu hình lựa chọn; `docker context inspect` cho biết endpoint; `DOCKER_CONTEXT`, `DOCKER_HOST` và tùy chọn dòng lệnh có thể thay đổi đích; **`docker info` xác minh Docker Engine thực sự phản hồi**. Với Docker Compose, xác minh đúng Engine trước khi thao tác là bước quan trọng để triển khai stack tái tạo được và bảo vệ dữ liệu.
