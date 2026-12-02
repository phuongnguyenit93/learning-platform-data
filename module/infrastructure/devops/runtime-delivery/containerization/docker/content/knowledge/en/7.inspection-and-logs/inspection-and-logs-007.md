# Đọc metadata và lọc trường bằng docker inspect --format

Khi một container khởi động thất bại, không truy cập được qua cổng đã publish hoặc không ghi được vào volume, điều đầu tiên cần xác định là **Docker Engine thực sự đang chạy container với cấu hình nào**. Lệnh `docker inspect` trả về metadata của các đối tượng Docker, còn `docker inspect --format` giúp lấy đúng một trường hoặc biến kết quả thành thông tin dễ đọc bằng **Go template**. Nhờ đó, bạn có thể xác minh trạng thái tiến trình, mã thoát, network, mount, image, user, giới hạn tài nguyên và nhiều thuộc tính khác mà không phải tìm thủ công trong một khối JSON lớn.

Bài học thuộc phần **Kiểm tra và nhật ký** của Docker. Kỹ năng đọc metadata liên kết trực tiếp với Docker Engine, image/container, network, volume, Dockerfile, BuildKit, Compose và việc vận hành, bảo mật ứng dụng. Trong thực tế, kết hợp `docker inspect` với `docker logs` và các số liệu tài nguyên giúp tìm nguyên nhân sự cố nhanh và có bằng chứng.

Sau bài này, bạn có thể:

- Phân biệt metadata hiện tại của Docker Engine với log do ứng dụng tạo ra.
- Đọc cấu trúc JSON từ `docker inspect` và chọn trường bằng cú pháp `--format`/`-f`.
- Sử dụng các thành phần Go template như `if`, `with`, `range`, `index`, `printf` và hàm `json`.
- Truy vấn trạng thái, exit code, health check, image, labels, cổng, network, mount và cấu hình runtime.
- Phân biệt cấu trúc inspect của container với image, volume và network; tránh truy vấn nhầm loại đối tượng.
- Xây dựng chuỗi lệnh kiểm tra có thể lặp lại khi xử lý sự cố và không vô tình làm lộ dữ liệu nhạy cảm.

## 1. docker inspect giải quyết vấn đề gì?

`docker inspect` yêu cầu Docker Engine cung cấp thông tin chi tiết về một hoặc nhiều **đối tượng Docker**. Theo mặc định, thông tin được biểu diễn dưới dạng **mảng JSON**; mỗi phần tử là một đối tượng được yêu cầu.

Ví dụ:

~~~bash
docker inspect my-container
~~~

Một phần kết quả container có thể có dạng minh họa sau, được lược bớt để dễ nhìn:

~~~json
[
  {
    "Id": "abc123...",
    "Name": "/my-container",
    "State": {
      "Status": "running",
      "Running": true,
      "ExitCode": 0,
      "OOMKilled": false
    },
    "Config": {
      "Image": "nginx:alpine",
      "User": "",
      "Labels": {}
    },
    "HostConfig": {
      "NetworkMode": "default"
    },
    "NetworkSettings": {},
    "Mounts": []
  }
]
~~~

Các giá trị phía trên **chỉ minh họa cấu trúc**; ID, network mode, thời gian và những trường khác tùy phiên bản Engine và cách tạo container. Không dùng JSON rút gọn này làm dữ liệu để khởi tạo đối tượng Docker.

| Công cụ | Câu hỏi trả lời tốt nhất |
| --- | --- |
| `docker ps`, `docker ps -a` | Có những container nào, đang chạy hay đã dừng? |
| `docker inspect` | Engine lưu cấu hình và trạng thái cụ thể của đối tượng thế nào? |
| `docker inspect --format` | Tôi cần chính xác trường metadata nào để kiểm tra hoặc dùng trong script? |
| `docker logs` | Tiến trình chính đã ghi gì ra STDOUT/STDERR mà logging driver thu thập? |
| `docker stats` | Container đang dùng bao nhiêu CPU, RAM, I/O tại thời điểm quan sát? |
| `docker events` | Những sự kiện vòng đời nào đang xảy ra hoặc vừa được Engine ghi nhận? |

**Lưu ý phạm vi:** inspect là ảnh chụp metadata **ở thời điểm gọi lệnh**. Nó không phải chuỗi log lịch sử, hệ thống giám sát metric dài hạn hay bằng chứng chắc chắn rằng ứng dụng xử lý request đúng. Ví dụ, trạng thái `running` chỉ cho biết tiến trình chính còn chạy; endpoint HTTP vẫn có thể lỗi.

## 2. Chuẩn bị container minh họa có đủ metadata

Bài thực hành dùng image Nginx để tạo một container có tên, label, cổng publish và named volume. Các ví dụ sau phù hợp với terminal Bash/zsh trên Linux/macOS hoặc PowerShell có Docker Desktop; nên nhập lệnh **trên một dòng** để tránh khác biệt ký hiệu nối dòng giữa các shell.

Kiểm tra kết nối Engine:

~~~bash
docker version
docker info
docker pull nginx:alpine
~~~

Nếu `docker version` chỉ hiển thị Client mà không có Server, hãy kiểm tra daemon, Docker Desktop và context trước. Tạo container:

~~~bash
docker run -d --name inspect-demo --label org.example.component=web -p 127.0.0.1:8086:80 --mount type=volume,src=inspect-lesson-data,dst=/var/cache/nginx nginx:alpine
~~~

Các thành phần đáng quan sát:

- `-d` chạy Nginx ở chế độ nền; container sẽ tiếp tục ở trạng thái `running` khi tiến trình chính còn hoạt động.
- `--name inspect-demo` đặt tên cố định để dùng trong các truy vấn.
- `--label org.example.component=web` gắn metadata dạng key/value.
- `-p 127.0.0.1:8086:80` publish cổng 80 của container qua cổng 8086 trên loopback của host.
- `--mount type=volume,src=inspect-lesson-data,dst=/var/cache/nginx` tạo/sử dụng named volume trong Docker và mount vào thư mục cache của Nginx.

Quan sát:

~~~bash
docker ps --filter name=inspect-demo
docker logs --tail 20 inspect-demo
docker inspect inspect-demo
~~~

Nếu tên `inspect-demo` hoặc cổng `8086` đã được sử dụng, hãy kiểm tra đối tượng hiện có trước khi đổi tên/cổng. Trong các lệnh tiếp theo, thay tên/cổng tương ứng nếu đã điều chỉnh; không xóa container đang phục vụ dữ liệu quan trọng.

## 3. Cú pháp --format và đường dẫn trường

Cú pháp cơ bản:

~~~text
docker inspect [--type TYPE] [--format TEMPLATE] OBJECT [OBJECT...]
docker inspect -f TEMPLATE OBJECT
~~~

Ví dụ lấy ID, trạng thái và tên:

~~~bash
docker inspect --format '{{.Id}}' inspect-demo
docker inspect --format '{{.Name}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

`{{...}}` là dấu phân cách biểu thức trong **Go template**. Dấu chấm đầu tiên (`.`) đại diện cho đối tượng metadata hiện tại; ` .State.Status ` biểu diễn lấy thuộc tính `Status` nằm trong `State`. Lưu ý cú pháp thực tế là `{{.State.Status}}`, không có khoảng trắng tùy tiện trong tên trường.

`--format` và `-f` là hai cách viết của cùng một tùy chọn:

~~~bash
docker inspect -f '{{.State.Status}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

Kết quả dự kiến khi Nginx đang chạy:

~~~text
running
~~~

### 3.1. Vì sao dùng dấu nháy đơn?

Trong các ví dụ, dấu nháy đơn `'...'` bọc nguyên template để Bash/zsh hoặc PowerShell không diễn giải các ký tự đặc biệt bên trong. Đặc biệt, template có thể chứa dấu nháy kép, khoảng trắng, dấu ngoặc và ký tự `$` khi khai báo biến.

Ví dụ chạy trực tiếp trong **PowerShell** hoặc **Bash/zsh**:

~~~bash
docker inspect --format '{{index .Config.Labels "org.example.component"}}' inspect-demo
~~~

Ở Windows **cmd.exe**, quy tắc trích dẫn khác PowerShell: dấu nháy đơn không có cùng tác dụng và template chứa dấu nháy kép có thể phải escape theo cú pháp của cmd. Để theo đúng ví dụ, dùng PowerShell, Windows Terminal cấu hình PowerShell hoặc Bash/WSL. Nếu truyền template qua CI, hãy xác định rõ shell đang thực thi trước khi áp dụng quy tắc escape.

### 3.2. Khác biệt giữa JSON nguyên bản và kết quả template

~~~bash
docker inspect inspect-demo
docker inspect --format '{{json .}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

Lệnh đầu trả về **mảng JSON** chứa một phần tử. Lệnh thứ hai dùng hàm `json` của Docker formatter để xuất **đối tượng JSON** của một kết quả; khi truy vấn nhiều đối tượng, mỗi đối tượng được render theo template. Lệnh thứ ba chỉ in một giá trị ngắn. Nếu công cụ tiêu thụ cần mảng JSON chuẩn hoặc phân tích phức tạp, hãy chọn định dạng phù hợp thay vì mặc định rằng nhiều dòng `{{json .}}` tạo thành một mảng.

## 4. Đọc trạng thái và thời điểm vòng đời container

Metadata trạng thái được nhóm dưới `State`:

~~~bash
docker inspect -f '{{.State.Status}}' inspect-demo
docker inspect -f '{{.State.Running}}' inspect-demo
docker inspect -f '{{.State.Pid}}' inspect-demo
docker inspect -f '{{.State.StartedAt}}' inspect-demo
docker inspect -f '{{.State.FinishedAt}}' inspect-demo
docker inspect -f '{{.State.ExitCode}}' inspect-demo
docker inspect -f '{{.State.OOMKilled}}' inspect-demo
~~~

| Trường | Ý nghĩa khi chẩn đoán | Cần tránh suy luận |
| --- | --- | --- |
| `State.Status` | Trạng thái như `created`, `running`, `exited`, `restarting` | `running` chưa bảo đảm ứng dụng sẵn sàng |
| `State.Running` | Giá trị boolean tiến trình chính có chạy không | Không chứng minh yêu cầu HTTP thành công |
| `State.Pid` | PID của tiến trình chính nhìn từ host của Engine | Trên Docker Desktop PID này thuộc backend Linux, không nhất thiết là PID của Windows/macOS |
| `State.StartedAt` | Thời điểm tiến trình bắt đầu | Không phải thời điểm image được build |
| `State.FinishedAt` | Thời điểm kết thúc gần nhất nếu có | Container đang chạy có thể có giá trị zero-time ở trường này |
| `State.ExitCode` | Mã thoát của lần kết thúc tiến trình chính | Không đánh giá thành công khi container còn đang chạy |
| `State.OOMKilled` | Engine ghi nhận container bị OOM kill hay không | Mã thoát `137` không tự chứng minh OOM |

Bạn có thể in nhiều giá trị trên một dòng:

~~~bash
docker inspect --format 'name={{.Name}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' inspect-demo
~~~

Ví dụ kết quả:

~~~text
name=/inspect-demo state=running exit=0 oom=false
~~~

### 4.1. Kiểm tra exit code sau khi dừng

~~~bash
docker stop inspect-demo
docker inspect -f '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}' inspect-demo
docker logs --tail 30 inspect-demo
~~~

Lúc này `State.Status` thường là `exited`. Image Nginx được cấu hình để xử lý tín hiệu dừng; kết quả exit code còn phụ thuộc cách tiến trình thoát và tín hiệu nhận được. Khi cần tìm nguyên nhân, đọc **cả** exit code, `OOMKilled`, log và lịch sử thao tác triển khai. Không kết luận rằng exit code khác `0` chắc chắn do ứng dụng có lỗi lập trình.

Khởi động lại để làm tiếp các phần sau:

~~~bash
docker start inspect-demo
docker inspect -f '{{.State.Status}}' inspect-demo
~~~

### 4.2. Health check có thể không tồn tại

Không phải image/container nào cũng khai báo `HEALTHCHECK`. Truy cập thẳng `{{.State.Health.Status}}` khi `State.Health` không tồn tại có thể làm formatter báo lỗi. Mẫu an toàn hơn:

~~~bash
docker inspect --format '{{with .State.Health}}{{.Status}}{{else}}no healthcheck{{end}}' inspect-demo
~~~

Nếu có health check, trường `Status` có thể trả về `starting`, `healthy` hoặc `unhealthy`; nếu không có, template in `no healthcheck`. Cũng có thể xem toàn bộ phần trạng thái:

~~~bash
docker inspect --format '{{json .State.Health}}' inspect-demo
~~~

Với container không có health check, giá trị JSON có thể là `null`. Health check phản ánh phép thử được khai báo trong image/container; không thay thế việc gọi API thật hoặc quan sát dependency.

## 5. Đọc cấu hình image, tiến trình và runtime

Container inspect thường có các nhóm quan trọng:

| Nhóm / trường | Chứa thông tin |
| --- | --- |
| `Config` | Cấu hình trong image đã được áp dụng/ghi đè cho container: image reference, env, command, entrypoint, user, labels |
| `HostConfig` | Lựa chọn runtime liên quan host: mạng, mount, cổng, memory, CPU, restart policy, logging |
| `State` | Trạng thái và kết quả tiến trình |
| `NetworkSettings` | Kết quả kết nối mạng thực tế, địa chỉ và ánh xạ cổng |
| `Mounts` | Những mount thực sự gắn vào container |
| `Image` | Image ID đã dùng để tạo container |

Xem những trường cấu hình cụ thể:

~~~bash
docker inspect -f '{{.Config.Image}}' inspect-demo
docker inspect -f '{{.Image}}' inspect-demo
docker inspect -f '{{.Config.User}}' inspect-demo
docker inspect -f '{{json .Config.Entrypoint}}' inspect-demo
docker inspect -f '{{json .Config.Cmd}}' inspect-demo
docker inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-demo
docker inspect -f '{{.HostConfig.Memory}}' inspect-demo
docker inspect -f '{{.HostConfig.NanoCpus}}' inspect-demo
~~~

**Phân biệt image reference và image ID:** `Config.Image` thường chứa tên/tag lúc tạo (ví dụ `nginx:alpine`); `Image` là image ID/digest nội bộ của image mà container tham chiếu. Tag có thể được trỏ lại sang phiên bản image mới sau này, trong khi container đã tạo không tự thay image chỉ vì tag đổi.

`Config.User` có thể là chuỗi rỗng nếu người dùng không được chỉ định rõ trong cấu hình image/container; trong nhiều Linux image điều này dẫn đến root, nhưng entrypoint cũng có thể tự chuyển user. Để xác minh danh tính một tiến trình đang chạy, có thể kết hợp `docker exec inspect-demo id` nếu image có công cụ `id`. Trên image tối giản có thể không có shell hoặc công cụ này.

`HostConfig.Memory` thường thể hiện giới hạn memory theo **byte**; giá trị `0` thường nghĩa là không đặt giới hạn memory riêng qua trường này. `NanoCpus` thể hiện giới hạn CPU ở đơn vị nano-CPU khi áp dụng; với những cấu hình khác (quota, period, cpuset), cần đọc các trường liên quan. Không lấy một trường riêng lẻ để kết luận container có hoặc không có mọi hạn chế tài nguyên.

### 5.1. Labels: khóa chứa dấu chấm phải dùng index

Label đã gắn bằng `--label org.example.component=web` nằm trong map `Config.Labels`. Xem toàn bộ:

~~~bash
docker inspect --format '{{json .Config.Labels}}' inspect-demo
~~~

Chỉ lấy label cần:

~~~bash
docker inspect --format '{{index .Config.Labels "org.example.component"}}' inspect-demo
~~~

Kết quả:

~~~text
web
~~~

Không viết `{{.Config.Labels.org.example.component}}`: dấu chấm trong **tên khóa** sẽ bị hiểu thành phân cấp trường. Hàm template `index MAP "KEY"` truy cập map theo **toàn bộ khóa**. Quy tắc này cũng quan trọng với network name, khóa port có dấu `/` hoặc label chứa dấu gạch ngang.

**Bảo mật:** `Config.Env`, command, mount paths và đôi khi label có thể chứa thông tin bí mật. Ví dụ `docker inspect --format '{{json .Config.Env}}'` có thể phơi bày token nếu ứng dụng truyền token qua biến môi trường. Chỉ truy vấn trường cần thiết, hạn chế quyền truy cập Docker Engine và không đăng nguyên JSON inspect lên ticket/chat công khai.

## 6. Đọc mạng và cổng publish bằng map/index/range

Container có thể kết nối đến một hoặc nhiều Docker network. `NetworkSettings.Networks` là **map**, trong đó khóa là tên network. Để xem toàn bộ dưới dạng JSON:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' inspect-demo
~~~

Ở ví dụ dùng `docker run` mặc định, container thường nằm trên network `bridge`. Nếu dùng Compose, tên network có thể được tạo theo tên project; không nên hard-code `bridge` cho tất cả môi trường.

### 6.1. Lọc địa chỉ IP của từng network

Go template có cấu trúc lặp `range`, hỗ trợ cả khóa và giá trị:

~~~bash
docker inspect --format '{{range $name, $net := .NetworkSettings.Networks}}{{printf "%s = %s\n" $name $net.IPAddress}}{{end}}' inspect-demo
~~~

Kết quả minh họa:

~~~text
bridge = 172.17.0.2
~~~

IP thực tế tùy mạng và thời điểm; có thể khác hoặc rỗng khi container không kết nối. Đây là địa chỉ **bên trong Docker network**, không phải lúc nào host Windows/macOS cũng truy cập trực tiếp được. Với Docker Desktop, hướng host → container nên kiểm tra qua **published port**.

Nếu chỉ muốn xem network có tên `bridge`:

~~~bash
docker inspect --format '{{with index .NetworkSettings.Networks "bridge"}}{{.IPAddress}}{{else}}not attached to bridge{{end}}' inspect-demo
~~~

`with` chuyển dấu chấm ` . ` sang giá trị tìm thấy khi có dữ liệu; nhánh `else` giúp hiển thị thông báo nếu container không có entry tương ứng. Trong Compose hoặc mạng tùy chỉnh, nên thay `bridge` bằng tên network thực tế hoặc dùng `range` để không giả định trước tên.

### 6.2. Lọc port binding có khóa chứa dấu /

Chạy:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' inspect-demo
docker inspect --format '{{json (index .NetworkSettings.Ports "80/tcp")}}' inspect-demo
docker inspect --format '{{json .HostConfig.PortBindings}}' inspect-demo
~~~

Kết quả minh họa cho `80/tcp`:

~~~json
[
  {
    "HostIp": "127.0.0.1",
    "HostPort": "8086"
  }
]
~~~

`NetworkSettings.Ports` thể hiện ánh xạ cổng; `HostConfig.PortBindings` là phần cấu hình yêu cầu publish. Key `80/tcp` cần dùng `index` vì chứa dấu `/`. Trường `Config.ExposedPorts` chỉ cho biết cổng container được khai báo là exposed; **EXPOSE không tự publish cổng ra host**.

Bạn có thể so sánh:

~~~bash
docker inspect --format '{{json .Config.ExposedPorts}}' inspect-demo
docker inspect --format '{{json .NetworkSettings.Ports}}' inspect-demo
~~~

Nếu request tới `http://127.0.0.1:8086` thất bại, trước tiên xác nhận `HostIp`, `HostPort`, trạng thái `running` và log ứng dụng. Trường inspect cho thấy cấu hình/binding mà Engine ghi nhận; nó không bảo đảm firewall, proxy, dịch vụ trong container hay toàn bộ mạng đều hoạt động tốt.

## 7. Đọc mount: bind mount hay named volume?

`Mounts` là **mảng** gồm các entry mount đang áp dụng cho container. Xem dưới dạng JSON:

~~~bash
docker inspect --format '{{json .Mounts}}' inspect-demo
~~~

Các thuộc tính thường quan tâm:

| Thuộc tính | Dùng để xác định |
| --- | --- |
| `Type` | `volume`, `bind` hoặc loại mount khác |
| `Name` | Tên named volume nếu áp dụng |
| `Source` | Đường dẫn nguồn trên host/backend Linux hoặc mountpoint |
| `Destination` | Đường dẫn đích trong filesystem container |
| `RW` | `true` nếu mount được cấu hình đọc/ghi, `false` nếu chỉ đọc |
| `Propagation` | Chính sách lan truyền mount trong các trường hợp liên quan |

Lọc ra dòng ngắn bằng `range` và `printf`:

~~~bash
docker inspect --format '{{range .Mounts}}{{printf "type=%s name=%s dest=%s rw=%t\n" .Type .Name .Destination .RW}}{{else}}no mounts{{end}}' inspect-demo
~~~

Với ví dụ Nginx, sẽ có một entry named volume có `Name` là `inspect-lesson-data`, `Destination` là `/var/cache/nginx`, `Type` là `volume` và `RW` là `true`. Một số image có mount khác do runtime hoặc cấu hình, nên luôn kiểm tra kết quả thực tế.

**Phân biệt:** `RW=true` chỉ nói mount được cấu hình đọc/ghi; chương trình vẫn có thể gặp `Permission denied` do UID/GID, ACL, user namespace hoặc cơ chế bảo mật khác. Với bind mount trên Docker Desktop, `Source` có thể là đường dẫn Linux thuộc backend/máy ảo; không suy luận rằng nó luôn là một đường dẫn có thể truy cập trực tiếp từ PowerShell hoặc Finder.

## 8. Template nâng cao: if, with, range, printf, json và len

Go template dùng trong Docker là **ngôn ngữ định dạng dữ liệu**, không phải shell script và cũng không phải JavaScript. Các cấu trúc sau hữu ích khi cần lọc metadata ổn định:

| Cú pháp | Tác dụng | Ví dụ |
| --- | --- | --- |
| `{{.Field}}` | Đọc một thuộc tính | `{{.State.Status}}` |
| `{{index .Map "key"}}` | Đọc map theo khóa nguyên vẹn | `{{index .Config.Labels "org.example.component"}}` |
| `{{if .State.Running}}...{{else}}...{{end}}` | Rẽ nhánh theo điều kiện | Dùng khi phân loại trạng thái |
| `{{with .State.Health}}...{{else}}...{{end}}` | Dùng một object nếu tồn tại | Tránh lỗi khi không có health check |
| `{{range .Mounts}}...{{else}}...{{end}}` | Lặp qua mảng/map, có nhánh khi rỗng | In từng mount |
| `{{printf "%s" .Name}}` | Định dạng chuỗi hoặc số | Tạo một dòng báo cáo |
| `{{json .Mounts}}` | Serialize object thành JSON | Dành cho công cụ xử lý dữ liệu |
| `{{len .Mounts}}` | Đếm phần tử của mảng/map | Xác định số mount |

Ví dụ báo cáo ngắn cho một container:

~~~bash
docker inspect --format 'name={{.Name}} state={{.State.Status}} mounts={{len .Mounts}} image={{.Config.Image}}' inspect-demo
~~~

Ví dụ phân loại trạng thái:

~~~bash
docker inspect --format '{{if .State.Running}}RUNNING{{else}}NOT RUNNING{{end}}' inspect-demo
~~~

Ví dụ với trường tùy chọn:

~~~bash
docker inspect --format '{{with .State.Health}}health={{.Status}}{{else}}health=not-configured{{end}}' inspect-demo
~~~

Ví dụ lặp nhiều mount, mỗi mount một dòng:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Destination}}{{end}}' inspect-demo
~~~

Một số hàm định dạng bổ sung như `lower`, `upper` và `join` có trong formatter của Docker CLI; khả năng cụ thể nên đối chiếu phiên bản Docker đang sử dụng. Không thể gọi hàm bất kỳ của hệ điều hành từ template; nếu cần logic phức tạp, hãy lấy JSON rồi phân tích bằng công cụ chuyên dụng trong pipeline.

### 8.1. Truy vấn nhiều container

`docker inspect` nhận nhiều tên/ID:

~~~bash
docker inspect --format '{{.Name}} {{.State.Status}}' inspect-demo
~~~

Nếu đang có thêm một container tên `other-demo` do bạn quản lý, có thể truyền cả hai:

~~~text
docker inspect --format '{{.Name}} {{.State.Status}}' inspect-demo other-demo
~~~

Template được áp dụng cho **từng đối tượng**, nên kết quả thường là một dòng trên mỗi đối tượng khi template không tự tạo thêm dòng. Không cần ghép các object thành chuỗi JSON giả. Trong script, hãy xem mỗi kết quả là một record; nếu cần phân biệt các dòng, in kèm `Id` hoặc `Name`. Tên/ID phải tồn tại, nếu không Docker sẽ báo lỗi tra cứu.

### 8.2. --format không tự quyết định trạng thái thành công

`--format` chỉ thay đổi **cách hiển thị** metadata, không tự biến kiểm tra thành một health check. Ví dụ `docker inspect -f '{{.State.ExitCode}}'` có thể in `0` khi container đang chạy và chưa kết thúc, nên dùng thêm `State.Status`. Tương tự, `State.OOMKilled=false` không đủ để kết luận mọi lỗi memory đều không xảy ra trong toàn hệ thống.

Lệnh có thể thất bại nếu template viết sai, trường không tồn tại, đối tượng không tìm thấy hoặc Docker Engine không truy cập được. Khi xây script CI, hãy kiểm tra **exit code của docker inspect** và ghi log lỗi bên cạnh giá trị field, thay vì chỉ dựa trên output không rỗng.

## 9. Không phải đối tượng nào cũng có cùng cấu trúc

Docker có image, container, network và volume; mỗi loại có metadata khác nhau. Ví dụ `State.Status` là trường có ý nghĩa với container, không phải trường bắt buộc của image/volume/network.

| Đối tượng | Lệnh rõ loại | Trường nên kiểm tra |
| --- | --- | --- |
| Container | `docker container inspect inspect-demo` | `State`, `Config`, `HostConfig`, `NetworkSettings`, `Mounts` |
| Image | `docker image inspect nginx:alpine` | `Id`, `RepoTags`, `RepoDigests`, `Architecture`, `Config`, `RootFS` |
| Volume | `docker volume inspect inspect-lesson-data` | `Name`, `Driver`, `Mountpoint`, `Scope` |
| Network | `docker network inspect bridge` | `Name`, `Driver`, `IPAM`, `Containers` |

Ví dụ truy vấn từng loại:

~~~bash
docker image inspect --format '{{.Id}}' nginx:alpine
docker image inspect --format '{{json .RepoDigests}}' nginx:alpine
docker volume inspect --format '{{.Name}} {{.Driver}} {{.Mountpoint}}' inspect-lesson-data
docker network inspect --format '{{.Name}} {{.Driver}}' bridge
~~~

`docker image inspect` có thể cho biết nền tảng bằng `{{.Architecture}}`; nếu image hỗ trợ nhiều kiến trúc, kết quả phản ánh image/variant đã lấy về hoặc được chọn theo nền tảng. Với Docker Desktop, `Mountpoint` của volume thường nằm trong backend Linux, không phải thư mục có thể trực tiếp chỉnh sửa trên Windows/macOS. Nên dùng Docker CLI và cơ chế backup phù hợp để thao tác dữ liệu.

Để tránh nhầm một tên có thể trùng giữa các loại đối tượng, dùng lệnh **inspect chuyên biệt theo loại**, hoặc thêm `--type=container` khi dùng lệnh chung:

~~~bash
docker inspect --type=container --format '{{.State.Status}}' inspect-demo
~~~

Không dùng một template container cho image hoặc volume rồi coi thông báo “không có trường” là dữ liệu lỗi của image. Trước tiên hãy xác định **loại đối tượng** cần kiểm tra.

## 10. Dùng inspect để chẩn đoán sự cố

Giả sử ứng dụng không thể truy cập qua `localhost:8086`. Cần đi từ **trạng thái** tới **cấu hình chạy**, rồi tới **log/metric**:

~~~mermaid
flowchart TD
    A["Không truy cập được ứng dụng"] --> B["docker ps -a"]
    B --> C{"Container còn running?"}
    C -->|Không| D["inspect State + ExitCode + OOMKilled"]
    D --> E["logs để tìm lỗi khởi động / tín hiệu"]
    C -->|Có| F["inspect Ports + Networks"]
    F --> G{"Cổng publish đúng?"}
    G -->|Không| H["Sửa -p / ports, tạo lại container"]
    G -->|Có| I["Kiểm tra ứng dụng listen, firewall, proxy"]
    E --> J["Xác định nguyên nhân và kiểm thử lại"]
    I --> J
~~~

Ví dụ quy trình đọc chỉ những trường cần thiết:

~~~bash
docker ps -a --filter name=inspect-demo
docker inspect -f '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' inspect-demo
docker inspect -f '{{json .NetworkSettings.Ports}}' inspect-demo
docker inspect -f '{{json .Mounts}}' inspect-demo
docker inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-demo
docker logs --timestamps --tail 50 inspect-demo
docker stats --no-stream inspect-demo
~~~

Lệnh `docker stats` hiển thị sử dụng tài nguyên hiện tại khi container chạy; với container đã dừng, không thể suy ra mọi hoạt động trước đó chỉ từ một mẫu thời điểm. `docker logs` giúp đọc dữ liệu stdout/stderr do logging mechanism lưu lại, nhưng không thay thế việc kiểm tra network, volume hoặc health check.

| Dấu hiệu | Trường inspect có ích | Kiểm tra tiếp theo |
| --- | --- | --- |
| Container vừa khởi động rồi thoát | `State.Status`, `State.ExitCode`, `State.FinishedAt` | `docker logs`, command/entrypoint, dependency và tín hiệu |
| Exit code 137 | `State.OOMKilled`, `HostConfig.Memory` | Memory metric, log host và sự kiện stop/kill |
| Chạy nhưng HTTP timeout | `NetworkSettings.Ports`, `NetworkSettings.Networks` | App listen trên cổng nào, DNS, firewall, route |
| Ứng dụng không đọc/ghi file | `Mounts`, `Config.User` | UID/GID thực, permission, đường dẫn mount |
| Restart lặp lại | `RestartCount`, `HostConfig.RestartPolicy`, `State` | Log, dependency, health check và cấu hình restart |
| Tưởng image đã cập nhật nhưng ứng dụng vẫn cũ | `Config.Image`, `Image` | So image ID đang chạy với image mới tại registry |
| Không tìm thấy health status | `State.Health` có thể vắng | Kiểm tra `Config.Healthcheck`, readiness endpoint |
| Image chạy khác kiến trúc | Metadata image `Architecture`/`Os` | Nền tảng host, manifest và quá trình build đa kiến trúc |

### 10.1. Giới hạn của một lần inspect

Metadata có thể thay đổi rất nhanh khi container restart, attach network hoặc bị xóa. Việc gọi `inspect` hai lần liên tiếp không tạo ra ảnh chụp nguyên tử của cả hệ thống. Với sự cố có tính thời điểm, nên ghi lại timestamp của kết quả, cùng sự kiện và log liên quan; dùng hệ thống metric/observability khi phải phân tích lịch sử.

Đặc biệt, không dùng `inspect` để tự suy luận quan hệ nhân quả: `OOMKilled=false` không chứng minh một tiến trình con không bị thiếu bộ nhớ, `Mounts.RW=true` không bảo đảm permission cho UID ứng dụng, và `running` không có nghĩa health đã `healthy`.

## 11. Bảo mật và sử dụng inspect trong CI/CD

Quyền gọi Docker Engine thường là quyền mạnh: người có quyền kiểm tra container có thể nhìn thấy cấu hình môi trường, đường dẫn mount, labels và các trường liên quan. Trong môi trường chung:

1. Cấp quyền truy cập Docker daemon theo vai trò; không mở Docker API không mã hóa ra Internet chỉ để tiện lấy metadata.
2. Không in toàn bộ `Config.Env` hoặc JSON inspect vào log CI nếu có nguy cơ chứa mật khẩu, token hoặc đường dẫn nhạy cảm.
3. Khi thu thập dữ liệu cho ticket, chỉ xuất các field cần thiết như `State.Status`, `ExitCode`, cấu hình cổng và mount đã loại bỏ thông tin riêng tư.
4. Phân biệt cấu hình **mong muốn** trong Compose/Dockerfile với cấu hình **đang thực thi** lấy từ inspect. Nếu khác nhau, xác minh container có được tạo lại sau khi thay cấu hình hay không.
5. Với artifact triển khai, ghi lại image ID/digest thực tế của container đang chạy để có thể so sánh với bản đã kiểm thử và phục vụ rollback.

Trong pipeline, chỉ dùng `docker inspect -f` khi đã biết đối tượng tồn tại và loại metadata đúng. Nếu cần lọc nhiều đối tượng, tổng hợp hoặc so sánh định lượng, việc trích xuất JSON và xử lý bằng công cụ chuẩn của CI thường rõ ràng hơn một template quá dài. Template ngắn giúp kiểm tra thủ công tốt; JSON có cấu trúc giúp công cụ tự động dễ kiểm thử và bảo trì.

## 12. Bài thực hành tổng hợp

### Bài A: Đọc State, Config và labels

1. Tạo `inspect-demo` từ Nginx như phần 2; xác minh `docker ps` cho thấy container đang chạy.
2. Dùng `docker inspect -f` lấy `Name`, `State.Status`, `Config.Image` và `Image`.
3. Lấy riêng label `org.example.component` bằng `index`; giải thích vì sao truy cập với chuỗi dấu chấm thông thường không đúng.
4. Dừng container, kiểm tra `State.Status`, `State.ExitCode` và `State.FinishedAt`, sau đó khởi động lại để tiếp tục.

### Bài B: Lọc network, port và volume

1. In `NetworkSettings.Networks` bằng `json` rồi dùng `range` lấy tên và IP của từng network.
2. Lấy `80/tcp` qua `index .NetworkSettings.Ports`; xác nhận HostIp và HostPort tương ứng với lệnh `-p`.
3. Lọc `Mounts` bằng `range` để in `Type`, `Name`, `Destination` và `RW`; xác nhận named volume `inspect-lesson-data`.
4. Dùng `docker volume inspect` đọc `Driver` và `Mountpoint`, giải thích vì sao đường dẫn trong backend Docker Desktop không phải mặc nhiên là thư mục host.

### Bài C: Mô phỏng một ca chẩn đoán

1. Đóng vai người vận hành nhận thông báo “dịch vụ không phản hồi”. Ghi lại kết quả của `docker ps -a`, `State`, `NetworkSettings.Ports` và `docker logs`.
2. Giả sử container đã thoát: dùng `ExitCode` và `OOMKilled` để đưa ra **giả thuyết**, nêu thêm dữ liệu cần có trước khi kết luận nguyên nhân.
3. Giả sử container vẫn chạy: so sánh cổng host/container với địa chỉ ứng dụng listen, sau đó kiểm tra network/firewall.
4. Viết một template in **một dòng** gồm tên, trạng thái, image và số mount của container.

Khi thực hành xong, dừng và xóa đúng container của bài:

~~~bash
docker stop inspect-demo
docker rm inspect-demo
~~~

Named volume **không tự bị xóa** bởi hai lệnh trên. Nếu volume `inspect-lesson-data` chỉ dùng cho bài thực hành và bạn chắc chắn không cần dữ liệu đó:

~~~bash
docker volume rm inspect-lesson-data
~~~

Không chạy các lệnh dọn diện rộng như `docker system prune --volumes` chỉ để kết thúc bài học vì chúng có thể ảnh hưởng dữ liệu ngoài phạm vi thực hành.

**Tiêu chí hoàn thành:** bạn biết cách tìm metadata của đúng đối tượng, dùng `--format` để lọc trường lồng nhau hoặc khóa map, đọc trạng thái/cổng/mount, xử lý trường tùy chọn và kết hợp kết quả với log để suy luận nguyên nhân. Đây là nền tảng để vận hành container có thể quan sát, kiểm soát tài nguyên và bảo mật chuỗi triển khai bằng những bằng chứng có thể kiểm tra lại.

### Tài liệu tham khảo

- [Docker CLI: docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker CLI: formatting output](https://docs.docker.com/engine/cli/formatting/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker CLI: docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker CLI: docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
