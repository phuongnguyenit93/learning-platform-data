# Docker context và cách xác định daemon đang nhận lệnh

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, bài học này hướng dẫn cách Docker CLI chọn Docker daemon đích và cách xác minh daemon nào thực sự đang xử lý lệnh. Khi làm việc trên máy cá nhân, máy chủ kiểm thử, máy chủ sản xuất hoặc Docker Desktop, cùng một lệnh `docker ps` có thể truy vấn những môi trường hoàn toàn khác nhau. Docker context giúp lưu và chuyển đổi cấu hình kết nối; các biến môi trường và tùy chọn dòng lệnh có thể ghi đè context mặc định.

Đây là kỹ năng vận hành quan trọng trong module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`. Người học cần hiểu container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời biết build, phân phối và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai. Trước khi thực hiện những thao tác này, cần chắc chắn CLI đang kết nối đúng daemon để tránh thay đổi nhầm môi trường.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Docker context lưu thông tin kết nối đến Docker daemon như thế nào.
- Phân biệt context mặc định, context đang được chọn, `DOCKER_HOST`, `DOCKER_CONTEXT` và tùy chọn `--context`.
- Tạo, xem, kiểm tra, chuyển đổi và xóa Docker context.
- Xác định endpoint và danh tính daemon đang nhận lệnh bằng `docker context inspect`, `docker version` và `docker info`.
- Kết nối daemon từ xa qua SSH hoặc TCP có TLS và nhận diện rủi ro khi mở Docker API không bảo vệ.
- Kiểm tra các tác động của daemon từ xa đối với port, volume, bind mount và dữ liệu.

## 1. Docker CLI gửi lệnh đến một daemon cụ thể

Docker CLI là chương trình người dùng gọi trong terminal. Với các lệnh cần thao tác trên container engine, CLI gửi yêu cầu qua Docker Engine API đến một Docker daemon (`dockerd`). Daemon tiếp nhận yêu cầu và quản lý container, image, network, volume cùng các tài nguyên liên quan trên máy chủ mà nó đang chạy.

Endpoint kết nối xác định daemon đích. Tùy hệ điều hành và cách cài đặt, endpoint có thể là:

| Loại endpoint | Ví dụ | Ý nghĩa |
|---|---|---|
| Unix socket | `unix:///var/run/docker.sock` | Socket cục bộ phổ biến trên Linux |
| Unix socket rootless | `unix:///run/user/1000/docker.sock` | Socket của daemon rootless, đường dẫn thay đổi theo user và cấu hình |
| Windows named pipe | `npipe:////./pipe/docker_engine` | Kênh giao tiếp cục bộ phổ biến trên Windows |
| TCP không mã hóa | `tcp://server.example.com:2375` | API qua TCP; không nên phơi ra mạng không tin cậy |
| TCP có TLS | `tcp://server.example.com:2376` | API qua TCP được bảo vệ bằng TLS khi cấu hình xác thực đúng |
| SSH | `ssh://deploy@server.example.com` | Docker CLI dùng SSH để truy cập daemon trên máy từ xa |

Khi dùng Docker Desktop trên macOS hoặc Windows, daemon Linux thường chạy trong môi trường Linux do Desktop quản lý. CLI trên máy người dùng kết nối đến môi trường đó thông qua context do Docker Desktop thiết lập. Vì vậy, việc terminal nằm trên máy Windows không có nghĩa container Linux chạy trực tiếp trên kernel Windows.

Nếu CLI trỏ nhầm endpoint, những lệnh quen thuộc vẫn có thể chạy thành công nhưng tác động lên một máy chủ khác. Chẳng hạn `docker rm`, `docker volume rm` hoặc `docker system prune` có thể xóa tài nguyên ở môi trường từ xa. Xác minh đích kết nối là bước đầu tiên trước thao tác thay đổi dữ liệu hoặc vòng đời container.

## 2. Docker context là gì?

Docker context là một cấu hình kết nối có tên, mô tả cách Docker CLI liên lạc với một Docker endpoint. Một context thường chứa endpoint của Docker daemon và thông tin TLS cần thiết nếu kết nối yêu cầu TLS. Docker CLI lưu các context trong vùng cấu hình của người dùng để có thể tái sử dụng.

Context không phải container, image, network hay môi trường ảo. Nó cũng không tạo daemon mới. Context chỉ cho CLI biết cần gửi yêu cầu đến endpoint nào và dùng thông tin kết nối nào.

Docker thường có context `default`. Endpoint của context này phụ thuộc hệ điều hành và cách cài đặt. Trên Linux, nó thường trỏ đến Unix socket cục bộ; trên Windows có thể dùng named pipe. Docker Desktop có thể tạo thêm context như `desktop-linux` tùy phiên bản và nền tảng.

Một context có thể đại diện cho:

- Docker daemon cục bộ trên máy phát triển.
- Docker daemon rootless thuộc tài khoản người dùng.
- Docker daemon trên máy chủ staging hoặc production.
- Docker daemon của Docker Desktop.

Ví dụ, một nhóm có thể đặt tên context là `dev-local`, `staging` và `prod-asia`. Tên chỉ là nhãn do người vận hành chọn; endpoint bên trong mới xác định máy chủ đích.

## 3. Cách Docker CLI chọn context và endpoint

Docker CLI có nhiều nguồn cấu hình kết nối. Cần kiểm tra tất cả nguồn có thể ghi đè vì context được chọn trong cấu hình không nhất thiết là endpoint cuối cùng mà lệnh đang dùng.

Các nguồn quan trọng gồm:

| Nguồn cấu hình | Vai trò |
|---|---|
| Tùy chọn `docker --context NAME ...` | Chỉ định context tường minh cho lệnh đó; ghi đè context mặc định và `DOCKER_HOST` |
| Biến `DOCKER_CONTEXT` | Chọn context qua môi trường; ghi đè `DOCKER_HOST` và context được đặt bằng `docker context use` |
| Biến `DOCKER_HOST` | Chỉ định trực tiếp Docker daemon endpoint, chẳng hạn socket hoặc SSH/TCP endpoint |
| Context được chọn bằng `docker context use` | Lựa chọn mặc định được lưu trong cấu hình Docker CLI khi không có cấu hình ưu tiên cao hơn |
| Context `default` | Context mặc định ban đầu khi chưa chọn context khác hoặc chưa có override |

Có thể ghi nhớ thứ tự ưu tiên thực tế theo hướng: tùy chọn `--context` tường minh, `DOCKER_CONTEXT`, `DOCKER_HOST`, rồi context mặc định đã lưu. Nếu sử dụng tùy chọn `--host` (`-H`) trực tiếp, hãy kiểm tra quy tắc của phiên bản CLI và tránh kết hợp các cơ chế chọn endpoint khiến cấu hình khó đọc.

Ví dụ, nếu đã chạy `docker context use staging` nhưng terminal hiện tại có `DOCKER_HOST` trỏ đến một daemon khác, lệnh có thể đi đến endpoint từ biến môi trường. Nếu `DOCKER_CONTEXT` được đặt, context đó có thể ghi đè `DOCKER_HOST`. Tương tự, `docker --context prod-asia ps` chỉ định đích tường minh cho lần gọi đó.

`docker context use` thay đổi context mặc định được lưu trong cấu hình Docker CLI. Nó không nhất thiết xóa hoặc vô hiệu hóa biến môi trường đang tồn tại trong terminal. Vì thế, khi thấy `docker context show` hiển thị một tên context nhưng kết quả lệnh có vẻ thuộc máy chủ khác, hãy kiểm tra các biến `DOCKER_*` và endpoint thực tế.

## 4. Liệt kê, xem và kiểm tra context

Các lệnh cơ bản:

```bash
# Liệt kê context và context đang được chọn
docker context ls

# Hiển thị tên context hiện tại
docker context show

# Xem cấu hình chi tiết của một context
docker context inspect default

# Kiểm tra endpoint của context staging
docker context inspect staging
```

Trong kết quả `docker context ls`, dấu `*` thường đánh dấu context đang được chọn trong cấu hình CLI. Đây là tín hiệu hữu ích, nhưng không đủ để kết luận endpoint hiệu lực nếu terminal đang đặt `DOCKER_CONTEXT` hoặc `DOCKER_HOST`.

`docker context inspect NAME` hiển thị metadata và endpoint. Với context Docker, hãy chú ý trường `Endpoints.Docker.Host`; giá trị có thể là Unix socket, named pipe, SSH hoặc TCP. Nếu endpoint dùng TLS, thông tin liên quan có thể được thể hiện qua các trường TLS và đường dẫn material của context.

Để xem context hiện tại và endpoint của nó trong một lần kiểm tra trên Bash hoặc PowerShell, có thể chạy lần lượt:

```bash
docker context show
docker context inspect "$(docker context show)"
```

Ví dụ trên dùng cú pháp command substitution của Bash. Trong PowerShell, có thể dùng:

```powershell
$contextName = docker context show
docker context inspect $contextName
```

Nếu đang dùng `DOCKER_HOST` để trỏ thẳng đến endpoint, kết quả inspect của context đã lưu có thể không phản ánh endpoint do biến môi trường chọn. Hãy kiểm tra biến môi trường và xác minh daemon ở bước tiếp theo.

## 5. Xác định daemon thực sự đang nhận lệnh

Không nên dựa vào duy nhất tên context. Hãy kết hợp cấu hình phía client với thông tin do daemon trả về.

### Bước 1: kiểm tra các biến môi trường Docker

Trên Bash hoặc shell tương tự:

```bash
env | grep '^DOCKER_'
```

Trên PowerShell:

```powershell
Get-ChildItem Env:DOCKER_*
```

Chú ý các biến thường gặp:

- `DOCKER_CONTEXT`: context được chọn qua môi trường.
- `DOCKER_HOST`: endpoint được chỉ định trực tiếp.
- `DOCKER_TLS_VERIFY`: bật xác minh TLS trong các cấu hình Docker CLI có sử dụng biến này.
- `DOCKER_CERT_PATH`: vị trí chứng chỉ client trong cấu hình TLS truyền thống.
- `DOCKER_CONFIG`: thư mục cấu hình Docker CLI thay cho thư mục mặc định.

`DOCKER_CONFIG` có thể làm CLI đọc một tập context và credential khác với tài khoản hoặc terminal khác. Khi so sánh kết quả giữa hai cửa sổ terminal, cần kiểm tra biến này cùng các biến endpoint.

### Bước 2: xem context mà CLI báo đang sử dụng

```bash
docker context show
docker context ls
```

Lệnh này giúp nhận biết lựa chọn context đã lưu và context được CLI hiển thị. Tiếp tục kiểm tra endpoint vì biến môi trường có thể thay đổi đích kết nối.

### Bước 3: xem endpoint cấu hình

Nếu context đang chọn là `staging`, chạy:

```bash
docker context inspect staging
```

Tìm `Endpoints.Docker.Host`. Nếu có `DOCKER_HOST`, đối chiếu giá trị biến đó với endpoint vừa xem. Nếu có `DOCKER_CONTEXT`, xác định context mà biến này chỉ định. Khi cần chắc chắn tuyệt đối, dùng `--context NAME` tường minh trong các lệnh kiểm tra để loại bỏ sự mơ hồ từ context mặc định.

### Bước 4: hỏi daemon về danh tính và phiên bản

```bash
# Hiển thị cả thông tin client và server
docker version

# Hiển thị thông tin daemon đang trả lời
docker info

# Lấy một số trường nhận diện ngắn gọn
docker info --format '{{.Name}} | {{.ServerVersion}} | {{.DockerRootDir}}'
```

`docker version` có phần Client và Server. Nếu CLI kết nối thành công, phần Server phản ánh phiên bản engine đang trả lời yêu cầu. `docker info` cung cấp các dữ kiện như tên máy, hệ điều hành, kernel, storage driver, thư mục dữ liệu Docker, số container và image. Kết hợp các trường này với endpoint giúp xác nhận daemon đích.

Khi kiểm tra một context cụ thể, dùng:

```bash
docker --context staging version
docker --context staging info
```

Để xác minh bằng một thao tác chỉ đọc:

```bash
docker --context staging ps
```

Nếu daemon không truy cập được, lệnh có thể báo lỗi kết nối hoặc lỗi xác thực. Lỗi này là tín hiệu về đường truyền, quyền truy cập hoặc trạng thái daemon; nó không chứng minh rằng context đã được cấu hình đúng.

### Bước 5: đối chiếu với thông tin quản trị của môi trường

Trong hệ thống có nhiều máy chủ, `Name` hoặc `Operating System` đôi khi không đủ duy nhất. Hãy đối chiếu endpoint, hostname, Docker Root Dir, Server Version và thông tin inventory hoặc cấu hình đã được nhóm quản trị xác nhận. Có thể tạo quy ước tên context dễ nhận diện, ví dụ `prod-sg-01`, thay vì tên chung như `remote`.

Trước thao tác phá hủy hoặc thay đổi dữ liệu, hãy xác minh lại ngay trong cùng terminal và cùng lệnh sẽ được chạy. Một context có thể bị thay đổi bởi biến môi trường, script khởi tạo shell hoặc công cụ wrapper giữa hai lần thao tác.

## 6. Tạo và chuyển đổi Docker context

### Tạo context cho daemon từ xa qua SSH

SSH là lựa chọn thuận tiện để truy cập daemon từ xa mà không cần phơi Docker API trực tiếp ra TCP. Ví dụ:

```bash
docker context create staging \
  --description "Docker daemon tren staging" \
  --docker "host=ssh://deploy@staging.example.com"
```

Lệnh tạo context tên `staging` trỏ đến Docker daemon trên máy `staging.example.com` qua SSH bằng tài khoản `deploy`. Người dùng SSH từ máy client cần xác thực được với máy từ xa; tài khoản từ xa cũng phải có quyền truy cập Docker socket. Trên nhiều hệ thống, quyền truy cập Docker socket hoặc membership trong nhóm `docker` tương đương quyền quản trị cao trên host, vì vậy cần cấp quyền có kiểm soát.

Sau khi tạo:

```bash
docker context ls
docker context inspect staging
docker --context staging info
```

### Chuyển context mặc định

```bash
docker context use staging
docker context show
docker ps
```

Từ thời điểm đó, những lệnh Docker không có override khác sẽ dùng context mặc định `staging`. Để quay về context `default`:

```bash
docker context use default
```

### Chỉ định context cho một lệnh

Khi chỉ cần chạy một lệnh trên daemon cụ thể, dùng `--context`:

```bash
docker --context staging ps
docker --context prod-asia info
docker --context dev-local images
```

Cách này làm đích kết nối hiển thị ngay trong câu lệnh và hữu ích trong script có nhiều môi trường. Trong pipeline tự động, nên chỉ định context hoặc endpoint rõ ràng, tránh phụ thuộc context mặc định của tài khoản chạy pipeline.

### Xóa context

```bash
docker context rm staging
```

Lệnh này xóa cấu hình context ở phía Docker CLI. Nó không xóa daemon, container, image hoặc volume trên máy chủ mà context từng trỏ đến. Không thể xóa context đang được chọn; hãy chuyển sang context khác trước. Cũng cần lưu ý các script hoặc người dùng khác có thể đang phụ thuộc vào context đó trong thư mục cấu hình dùng chung.

## 7. Kết nối từ xa: SSH và TCP có TLS

### Kết nối qua SSH

Với SSH context, Docker CLI dùng SSH để thực hiện yêu cầu đến daemon trên host từ xa. Cách này tận dụng cơ chế xác thực và mã hóa của SSH. Người vận hành nên dùng SSH key hoặc phương thức xác thực theo chính sách tổ chức, xác minh host key và giới hạn tài khoản từ xa ở mức cần thiết.

SSH không loại bỏ yêu cầu phân quyền Docker ở máy chủ. Nếu tài khoản có thể điều khiển Docker daemon rootful, tài khoản đó thường có khả năng rất cao trên host. Hãy xem quyền truy cập socket là quyền nhạy cảm.

### Kết nối qua TCP có TLS

Một số môi trường cần Docker daemon lắng nghe trên TCP. Khi đó cần cấu hình TLS với xác thực client, chứng chỉ và CA phù hợp. Context có thể lưu endpoint TCP và thông tin TLS để CLI sử dụng.

Không mở Docker API không xác thực hoặc không mã hóa ra mạng công cộng hay mạng dùng chung. Một endpoint TCP không bảo vệ có thể cho phép người có thể kết nối điều khiển daemon, tạo container đặc quyền, mount filesystem host và chiếm quyền máy chủ. Chỉ bật listener khi có nhu cầu rõ ràng, giới hạn địa chỉ mạng, firewall, TLS mutual authentication và giám sát truy cập.

## 8. Context ảnh hưởng đến tài nguyên nào?

Khi context trỏ đến daemon từ xa, các thao tác quản lý Docker được thực hiện trên máy chủ từ xa. Điều này ảnh hưởng đến cách hiểu về filesystem, port và tài nguyên:

| Thao tác | Điều cần nhớ khi daemon ở xa |
|---|---|
| `docker ps`, `docker images` | Hiển thị container và image của daemon đích |
| `docker pull` | Image được tải vào kho image của daemon đích |
| `docker run -p 8080:80` | Cổng được công bố trên host chạy daemon; cần truy cập host đó hoặc đường mạng tương ứng |
| `docker run -v /data:/data` | Đường dẫn bind mount được diễn giải trên host chạy daemon, không mặc nhiên là máy đang mở terminal |
| `docker volume create` | Volume được tạo trong phạm vi storage của daemon đích |
| `docker system prune` | Dọn tài nguyên của daemon đích và có thể gây mất dữ liệu nếu chọn sai môi trường |
| `docker build` | Build được thực hiện bởi builder gắn với endpoint; build context từ client được gửi theo cơ chế của builder, còn cache và image đầu ra thuộc môi trường builder/daemon tương ứng |

Ví dụ, nếu terminal trên laptop kết nối đến daemon `staging`, lệnh `docker run -v /home/user/data:/data ...` sẽ tìm `/home/user/data` trên host staging. Nó không tự động mount thư mục cùng tên trên laptop. Với bind mount từ máy client, hãy kiểm tra đường dẫn và khả năng truy cập trên daemon host trước khi chạy.

Tương tự, nếu công bố `-p 8080:80`, dịch vụ lắng nghe trên host từ xa. Người dùng cần truy cập địa chỉ mạng của host đó, và firewall/security group phải cho phép lưu lượng phù hợp.

## 9. Docker context khác Kubernetes context

Tên gọi “context” cũng xuất hiện trong Kubernetes, nhưng hai khái niệm thuộc hai công cụ và hai lớp quản lý khác nhau.

| Khái niệm | Công cụ | Xác định đích nào? |
|---|---|---|
| Docker context | Docker CLI | Docker daemon endpoint để quản lý container, image, network và volume |
| Kubernetes context | `kubectl` và kubeconfig | Cluster, user và namespace mặc định cho lệnh Kubernetes |

`docker context show` không cho biết `kubectl` đang thao tác với cluster nào. Ngược lại, `kubectl config current-context` không xác định Docker daemon mà `docker run` sử dụng. Khi làm việc với cả hai hệ sinh thái, hãy kiểm tra riêng context của từng công cụ trước thao tác.

## 10. Cấu hình context được lưu ở đâu?

Docker CLI lưu cấu hình người dùng trong thư mục cấu hình Docker. Mặc định trên Linux và macOS thường là `~/.docker`; trên Windows là thư mục `.docker` trong profile người dùng. Nếu `DOCKER_CONFIG` được đặt, CLI sử dụng thư mục được chỉ định thay cho vị trí mặc định.

Metadata context thường được lưu dưới thư mục `contexts` trong Docker config, cùng thông tin endpoint và TLS material cần thiết. Người dùng thường không cần sửa trực tiếp các tệp này; hãy dùng các lệnh `docker context` để tạo và quản lý context nhằm tránh làm sai cấu trúc hoặc quyền truy cập.

Có thể xuất và nhập context bằng các lệnh:

```bash
docker context export staging --output staging.dockercontext
docker context import staging-copy staging.dockercontext
```

Tệp export có thể chứa cấu hình nhạy cảm hoặc material kết nối tùy context. Hãy bảo vệ file, giới hạn người nhận, không commit credential vào repository và tuân thủ quy trình phân phối secret của tổ chức.

## 11. Quy trình kiểm tra an toàn trước khi thao tác

Trước khi chạy lệnh có thể thay đổi trạng thái, thực hiện một quy trình ngắn:

1. Xem biến môi trường `DOCKER_CONTEXT`, `DOCKER_HOST` và `DOCKER_CONFIG`.
2. Chạy `docker context show` để xem lựa chọn context mà CLI báo.
3. Kiểm tra endpoint bằng `docker context inspect NAME` và đối chiếu các override.
4. Chạy `docker version` và `docker info` để nhận diện daemon đang phản hồi.
5. Dùng `docker --context NAME ps` nếu muốn ghim rõ daemon cho lệnh kiểm tra hoặc thao tác.
6. Chỉ tiếp tục khi hostname, endpoint và môi trường khớp với mục tiêu công việc.

Nếu đang xử lý sự cố, hãy ghi lại tên context, endpoint, Server Version và thông tin host liên quan cùng thời điểm kiểm tra. Những dữ kiện này giúp nhóm tái hiện đường kết nối và phát hiện trường hợp hai terminal đang dùng cấu hình khác nhau.

## 12. Những nhầm lẫn thường gặp

### Context đang có dấu `*` chắc chắn là daemon được dùng

Dấu `*` thể hiện context được chọn trong danh sách, nhưng biến `DOCKER_CONTEXT`, `DOCKER_HOST` hoặc tùy chọn `--context` có thể làm thay đổi đích hiệu lực. Cần kiểm tra cả biến môi trường và thông tin daemon.

### `docker context use` thay đổi daemon hoặc di chuyển container

Lệnh này chỉ đổi cấu hình kết nối mặc định của CLI. Nó không di chuyển container, image, volume hoặc dữ liệu giữa các host. Mỗi daemon tiếp tục quản lý tài nguyên của chính nó.

### Docker context là một container hoặc namespace cô lập

Context là cấu hình phía client để chọn endpoint. Cơ chế cô lập container vẫn do kernel, runtime và cấu hình daemon thực hiện.

### Dùng context từ xa thì bind mount vẫn lấy file từ laptop

Bind mount được thực hiện trên host chạy daemon. Đường dẫn nguồn phải tồn tại và có quyền phù hợp trên host đó. Cần phân biệt bind mount với build context được gửi từ client đến builder.

### Docker context và Kubernetes context là một

Hai khái niệm chọn đích cho hai CLI khác nhau. Docker context chọn daemon; Kubernetes context chọn cluster, user và namespace trong kubeconfig.

### Mở cổng TCP Docker là cách kết nối từ xa đơn giản và an toàn

Docker API có quyền điều khiển host rất lớn. Listener TCP cần TLS client authentication, giới hạn mạng và kiểm soát quyền. Không để daemon API không xác thực lộ ra mạng.

## Tự kiểm tra

1. Một terminal đã chạy `docker context use staging`, nhưng `DOCKER_HOST` đang trỏ đến endpoint khác. Cần kiểm tra những gì để biết lệnh sẽ đến daemon nào?
2. Sự khác nhau giữa `docker context show`, `docker context inspect` và `docker info` là gì?
3. Vì sao `docker run -v /data:/data` có thể thất bại khi CLI kết nối đến daemon từ xa dù thư mục `/data` tồn tại trên laptop?
4. Khi nào nên dùng `docker --context staging ps` thay cho đổi context mặc định bằng `docker context use staging`?
5. Vì sao Docker API qua TCP cần TLS và kiểm soát quyền truy cập nghiêm ngặt?
6. Docker context và Kubernetes context chọn những đích quản lý nào?

Khi có thể xác định nguồn cấu hình kết nối, kiểm tra endpoint và đối chiếu thông tin daemon, người học sẽ biết lệnh Docker đang tác động đến máy chủ nào. Đây là bước nền tảng để quản lý image, container, network, volume và vòng đời triển khai một cách có chủ đích.
