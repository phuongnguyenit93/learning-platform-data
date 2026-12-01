# Tạo và chạy container bằng docker create, docker start, docker run

## 1. Từ image đến một container thực sự chạy

Một **image** là khuôn mẫu gồm filesystem và metadata cần thiết để tạo container. **Container** là một đối tượng do Docker Engine quản lý, có cấu hình riêng, lớp ghi riêng và trạng thái vòng đời. Một container có thể **được tạo nhưng chưa chạy**; chỉ khi được khởi động, tiến trình chính bên trong container mới bắt đầu thực thi.

Đây là điểm cốt lõi của ba lệnh:

- `docker create`: tạo đối tượng container từ một image và lưu cấu hình, **không khởi chạy tiến trình chính**.
- `docker start`: khởi chạy một container **đã tồn tại**, dùng lại cấu hình và filesystem của chính container đó.
- `docker run`: cung cấp thao tác thuận tiện **tạo rồi khởi chạy** container mới trong một lệnh; tùy tham số, CLI có thể chờ và hiển thị output hoặc trả về ngay.

Bài học thuộc chương **Vòng đời container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu ba thao tác này giúp người học nắm cách Docker Engine chuyển image thành tiến trình, vận hành dịch vụ bằng Compose, quản lý tài nguyên, phân biệt lỗi tạo với lỗi khởi chạy, và bảo vệ dữ liệu khi thay thế container.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa `create`, `start` và `run`, gồm hành vi với container cũ và image.
2. Theo dõi trạng thái `created`, `running`, `exited` và liên hệ chúng với tiến trình chính (PID 1).
3. Tạo một web container theo từng bước, rồi so sánh với lệnh `docker run` tương đương.
4. Chọn đúng tham số tên, cổng, môi trường, mount, giới hạn tài nguyên, chế độ nền và tương tác.
5. Kiểm tra kết quả bằng `docker ps -a`, `docker inspect`, `docker logs` và xử lý lỗi thường gặp.

> Các lệnh minh họa dùng Docker Engine chạy **Linux containers** và Docker CLI kết nối được với daemon. Có thể dùng máy Linux hoặc Docker Desktop cấu hình Linux containers. Bài thực hành giả định bạn được phép tạo, khởi chạy và xóa những container thử nghiệm được đặt tên trong bài.

## 2. Docker CLI, Docker daemon và hai giai đoạn trong vòng đời

Người dùng gõ lệnh ở **Docker CLI**. CLI gửi yêu cầu qua Docker Engine API đến **Docker daemon (`dockerd`)**. Daemon quản lý trạng thái container và phối hợp với `containerd`/OCI runtime để khởi động tiến trình khi cần.

Một thao tác `docker run` không phải một loại container khác: nó là lối tắt của nhiều bước trong quy trình tạo và chạy. Về mặt khái niệm, luồng chính tương ứng với lời gọi API tạo container rồi lời gọi API start:

```mermaid
flowchart TD
    Image["Image: nginx:alpine"] --> Create["docker create: cấp định danh và lưu cấu hình"]
    Create --> Created["Container ở trạng thái created"]
    Created --> Start["docker start: yêu cầu bắt đầu tiến trình chính"]
    Start --> Running["Container ở trạng thái running"]
    Running --> Exit["Tiến trình chính kết thúc / docker stop"]
    Exit --> Exited["Container ở trạng thái exited"]
    Exited --> StartAgain["docker start: khởi chạy lại cùng container"]
    StartAgain --> Running
    Created --> RemoveA["docker rm"]
    Exited --> RemoveB["docker rm"]
```

Một số chi tiết quan trọng:

- Bước **create** xác lập container ID, tên, image được chọn, cấu hình `Cmd`/`Entrypoint`, environment, network, mount, tài nguyên và lớp filesystem có thể ghi. Một số tài nguyên phụ trợ có thể được chuẩn bị ngay lúc tạo.
- Bước **start** yêu cầu Docker chạy tiến trình chính trong không gian cách ly đã cấu hình. Lúc này ứng dụng có thể bắt đầu lắng nghe cổng, ghi log, tạo file hoặc thất bại ngay.
- **Container đang ở trạng thái running** không bảo đảm ứng dụng đã sẵn sàng phục vụ request. Có thể cần kiểm tra `healthcheck` hoặc endpoint readiness riêng của ứng dụng.
- Khi tiến trình chính kết thúc, container thường chuyển sang **exited**; object và log vẫn có thể còn để kiểm tra nếu chưa bị xóa.
- `docker start` dùng **container hiện có**. Nó không tạo container từ image mới và không tự thay thế filesystem/config bằng nội dung của tag image mới kéo về.

Docker còn hỗ trợ các trạng thái như `paused`, `restarting` hoặc `dead` trong những tình huống khác. Ở bài này, ta tập trung vào tuyến phổ biến: `created → running → exited → running` hoặc `removed`.

## 3. Cú pháp và sự khác biệt của ba lệnh

### 3.1. `docker create`: tạo nhưng chưa chạy

Cú pháp tổng quát:

```bash
docker create [OPTIONS] IMAGE [COMMAND] [ARG...]
```

Ví dụ:

```bash
docker create --name web-created \
  --publish 127.0.0.1:8080:80 \
  nginx:alpine
```

Docker tạo một container tên `web-created`, trả về container ID và lưu cổng cần publish. Tiến trình Nginx **chưa chạy**. Cổng `8080` chưa phải cổng web phục vụ từ container này, vì dịch vụ chưa được khởi động.

Có thể kiểm tra trạng thái:

```bash
docker ps -a --filter name=web-created

docker inspect --format '{{.State.Status}}' web-created
```

Nếu tạo thành công và chưa start, `docker inspect` thông thường trả về `created`. Mặc định `docker ps` **chỉ hiển thị container đang chạy**; muốn thấy đối tượng vừa tạo phải dùng `docker ps -a` hoặc `docker container ls -a`.

**Vì sao cần create riêng?** Đôi khi bạn muốn chuẩn bị nhiều container trước, kiểm tra cấu hình, chỉ định tên/mount/cổng từ đầu hoặc điều khiển chính xác thời điểm khởi chạy. Công cụ quản trị cũng có thể gọi Engine API theo hai pha create/start. Tạo container không có nghĩa ứng dụng đã hoàn thành giai đoạn khởi động.

### 3.2. `docker start`: chạy container đã có

Cú pháp:

```bash
docker start [OPTIONS] CONTAINER [CONTAINER...]
```

Tiếp tục ví dụ:

```bash
docker start web-created

docker ps --filter name=web-created

curl -I http://127.0.0.1:8080/
```

Nếu container khởi động bình thường, `docker ps` hiển thị trạng thái `Up ...`, và `curl` nhận được HTTP response từ Nginx. Lệnh start thông thường trả lại tên/ID container và không tự theo dõi log trong terminal.

Về cơ chế, `docker start` sử dụng **định danh hoặc tên container**, không dùng tên image như đối số bắt buộc. Nếu container đã xóa, lệnh start không thể tái tạo nó. Nếu muốn chạy image khác hoặc phần lớn thay đổi cấu hình lúc tạo, bạn thường phải tạo container mới.

Các lựa chọn attach đáng biết:

```bash
# Tạo một job ngắn để minh họa attach mà không giữ terminal vô thời hạn.
docker create --name output-attach \
  alpine:3.21 sh -c 'echo started; echo done'

# Khởi chạy job và gắn vào luồng đầu ra của nó.
docker start --attach output-attach
docker rm output-attach

# Có thể dùng -i cùng -a khi cần nối stdin của container.
# Thường hữu ích cho container chạy shell tương tác.
# docker start --attach --interactive ten-container
```

Với dịch vụ chạy lâu dài như Nginx, `--attach` khiến terminal tiếp tục theo dõi luồng output cho đến khi bị ngắt hoặc detach. Không cần `--attach` khi chỉ muốn container chạy nền. Để xem log sau khi start, dùng `docker logs` hoặc `docker logs -f`.

Để thực hiện lại bài thực hành đầy đủ ở mục 4 với cùng tên và cổng, hãy dọn container minh họa của mục này trước:

```bash
docker stop web-created
docker rm web-created
```

### 3.3. `docker run`: tạo container mới rồi start

Cú pháp:

```bash
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
```

Ví dụ tương đương về ý nghĩa tạo và chạy:

```bash
docker run -d \
  --name web-run \
  --publish 127.0.0.1:8081:80 \
  nginx:alpine
```

`docker run` tạo **container mới** tên `web-run`, start tiến trình chính Nginx và do có `-d` (detached) nên trả về container ID mà không giữ terminal để hiển thị output. Ví dụ dùng cổng `8081` để không xung đột với `web-created` chạy trên `8080`.

Cần nhớ:

- `docker run nginx:alpine` chạy **container mới mỗi lần**; nó không tìm container cũ để tự sử dụng lại.
- `docker run --name web-run ...` sẽ báo xung đột tên nếu đã có container tên `web-run`, kể cả container cũ đã dừng.
- `docker run -d ...` không đồng nghĩa với việc ứng dụng đã sẵn sàng. Đọc `docker ps`, log và healthcheck/endpoint kiểm tra.
- Nếu image chưa có sẵn cục bộ, Docker có thể tải image phù hợp từ registry theo chính sách pull của lệnh/cấu hình. Nếu không tìm được image hoặc quyền truy cập registry không hợp lệ, việc tạo/chạy có thể thất bại trước lúc tiến trình xuất hiện.

### 3.4. Bảng so sánh hành vi

| Tiêu chí | `docker create` | `docker start` | `docker run` |
| --- | --- | --- | --- |
| Đối tượng nhận vào | Image + cấu hình | ID/tên container hiện có | Image + cấu hình |
| Tạo container mới | Có | Không | Có |
| Bắt đầu tiến trình chính | Không | Có | Có |
| Trạng thái điển hình sau khi lệnh thành công | `created` | `running` hoặc `exited` nếu tiến trình kết thúc nhanh | `running` hoặc `exited` nếu tiến trình kết thúc nhanh |
| Có thể chỉ định tên/cổng/mount tại bước này | Có | Hầu hết cấu hình tạo container đã được xác lập | Có |
| Phù hợp khi | Chuẩn bị/kiểm tra trước khi khởi động | Chạy hoặc chạy lại một container | Khởi chạy nhanh một workload mới |
| Có thể attach vào output | Không có tiến trình để attach khi chưa chạy | Có, với `-a`/`-i` | Có, ở foreground hoặc dùng `-a`/`-i` thích hợp |

`docker run` về mặt khái niệm kết hợp create và start, nhưng **không nên coi mọi tham số và hành vi output của nó giống phép ghép hai dòng lệnh shell**: CLI còn xử lý tương tác với terminal, chế độ chờ, kéo image và một số chi tiết khi lỗi. Khi cần phân tích vấn đề, nên xem trạng thái và log thật của container.

## 4. Thực hành đầy đủ: create → inspect → start → stop → start → remove

Thực hành dùng Nginx để quan sát một container có tiến trình dài hạn.

### 4.1. Bước 0: xác định Docker Engine đang truy cập

```bash
docker version
docker context ls
docker info --format '{{.ServerVersion}}'
```

Kết quả `docker version` cần có thông tin **Client** và **Server**. Nếu không có Server, hãy xử lý quyền/socket/context hoặc daemon trước khi tiếp tục. Nếu máy có nhiều context, xác nhận đích của lệnh; đừng chạy thử trên host production ngoài ý muốn.

### 4.2. Bước 1: tạo container và kiểm tra trạng thái

```bash
docker create \
  --name web-created \
  --publish 127.0.0.1:8080:80 \
  --memory 256m \
  --cpus 1 \
  nginx:alpine

docker ps -a --filter name=web-created

docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}}' \
  web-created
```

Kết quả dự kiến:

```text
status=created running=false
```

Lệnh `docker create` đã thiết lập tên, ánh xạ cổng và giới hạn tài nguyên. Container vẫn chưa có tiến trình Nginx phục vụ HTTP. Một lệnh `docker logs web-created` lúc này thường không có log từ ứng dụng vì nó chưa khởi động.

### 4.3. Bước 2: start và quan sát container đang chạy

```bash
docker start web-created

docker ps --filter name=web-created
docker inspect --format '{{.State.Status}}' web-created

curl -I http://127.0.0.1:8080/
docker logs --tail 20 web-created
```

Sau khi start, trạng thái thường là `running`. Phản hồi `curl` từ Nginx cho biết web server có thể phục vụ request ở cổng đã publish. Nếu ứng dụng khởi động thất bại, `docker start` có thể trả lỗi hoặc container chuyển nhanh sang `exited`. Vì vậy, ngoài thông báo start, hãy kiểm tra thực tế bằng `docker ps -a` và `docker logs`.

### 4.4. Bước 3: dừng container mà không xóa

```bash
docker stop --time 10 web-created

docker ps -a --filter name=web-created
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  web-created
```

`docker stop` yêu cầu tiến trình chính dừng theo trình tự tín hiệu phù hợp với nền tảng. Trên Linux, Docker thường gửi tín hiệu dừng đến PID 1, chờ đến giới hạn được chỉ định bằng `--time` rồi buộc kết thúc nếu tiến trình chưa thoát. Trong ví dụ Nginx có thể thoát bình thường với exit code `0`.

Container vẫn còn object, tên và cấu hình. Lệnh `docker ps` mặc định không thấy nó vì đã dừng; `docker ps -a` mới liệt kê.

### 4.5. Bước 4: chạy lại chính container đó

```bash
docker start web-created

docker inspect --format \
  'name={{.Name}} status={{.State.Status}}' \
  web-created

curl -I http://127.0.0.1:8080/
```

Đây là **cùng container** đã tạo, với tên `web-created` và container ID không đổi. Tiến trình chính được chạy lại, trong khi cấu hình ban đầu của container vẫn giữ nguyên. Lệnh start không dựng lại image và không tự chuyển từ tag `nginx:alpine` sang image mới được publish trên registry.

### 4.6. Bước 5: dọn tài nguyên thực hành

```bash
docker stop web-created
docker rm web-created

# Nếu đã tạo web-run từ ví dụ trước, có thể dọn riêng:
docker stop web-run
docker rm web-run
```

Nếu một trong hai container không tồn tại vì bạn bỏ qua ví dụ, lệnh dọn cho container đó sẽ báo không tìm thấy; đây không phải lỗi Docker Engine. `docker rm` bình thường chỉ xóa container không đang chạy. Có thể dùng `docker rm -f` để cưỡng bức xóa container đang chạy, nhưng nên dùng trên môi trường thử nghiệm có chủ đích và dừng ứng dụng sạch khi có dữ liệu cần bảo toàn.

> **Lưu ý dữ liệu:** xóa container có thể làm mất dữ liệu nằm trong writable layer của container. Named volume được quản lý riêng và thông thường không bị xóa theo `docker rm` nếu không yêu cầu xóa volume. Khi có database hoặc file cần lưu lâu dài, phải chuẩn bị volume và backup phù hợp trước khi xóa container.

## 5. Container với tiến trình ngắn: vì sao vừa chạy đã Exited?

Không phải container nào cũng có nhiệm vụ chạy mãi. Một container dùng để thực thi lệnh, migrate database hoặc xử lý file có thể hoàn thành công việc rồi dừng với exit code 0.

Ví dụ tạo một container chạy lệnh shell ngắn:

```bash
docker create --name job-once \
  alpine:3.21 \
  sh -c 'echo "job begin"; date; echo "job done"'

docker inspect --format '{{.State.Status}}' job-once

# Start và đồng thời gắn luồng đầu ra để thấy kết quả.
docker start -a job-once

# Sau khi lệnh hoàn thành, trạng thái là exited.
docker ps -a --filter name=job-once
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  job-once

# Start lại chạy lại lệnh trong cùng container.
docker start -a job-once

docker rm job-once
```

Điểm cần phân biệt: **exit code 0** thường báo tiến trình kết thúc thành công, không nhất thiết là container lỗi. Ngược lại, một container web vừa chạy đã `exited` có thể là do cấu hình sai, tiến trình chính crash hoặc đã hoàn thành một lệnh ngoài dự kiến.

Với lệnh trên, có thể thay create/start bằng một `docker run`:

```bash
docker run --rm alpine:3.21 \
  sh -c 'echo "job begin"; date; echo "job done"'
```

`--rm` yêu cầu Docker tự xóa container khi nó kết thúc. Tùy chọn này phù hợp cho job thử nghiệm không cần giữ container để xem lại trạng thái hoặc restart. Nếu muốn phân tích lỗi sau khi chạy, **không dùng `--rm`** cho lần đầu, để có thể `docker inspect` và `docker logs`.

### 5.1. Phân biệt image, command và vòng đời container

Cú pháp `IMAGE [COMMAND] [ARG...]` có nghĩa là lệnh phía sau tên image có thể thay thế `CMD` mặc định được khai báo trong image, trong khi `ENTRYPOINT` vẫn có thể chi phối cách command/argument được sử dụng.

Ví dụ:

```bash
docker run --rm alpine:3.21 echo "hello Docker"
```

Ở đây container chạy chương trình `echo` rồi kết thúc. Nếu chỉ gõ `docker run alpine:3.21`, hành vi phụ thuộc `CMD`/`ENTRYPOINT` mà image quy định. Với image chỉ chạy shell không có stdin tương tác, tiến trình có thể thoát ngay. Không nên coi trạng thái `Exited` là bằng chứng đủ để kết luận Docker bị lỗi.

## 6. Chế độ foreground, detached và terminal tương tác

Docker CLI có thể chạy cùng image nhưng hiển thị output rất khác nhau tùy các cờ.

### 6.1. Foreground: theo dõi output trong terminal

```bash
docker run --name log-foreground \
  alpine:3.21 \
  sh -c 'echo "starting"; sleep 2; echo "finished"'
```

CLI chờ tiến trình kết thúc và chuyển log/output về terminal. Sau đó container vẫn được giữ lại vì không dùng `--rm`.

```bash
docker ps -a --filter name=log-foreground
docker logs log-foreground
docker rm log-foreground
```

Phù hợp với script, job ngắn hoặc khi bạn muốn nhìn trực tiếp exit code và output.

### 6.2. Detached: tiến trình chạy độc lập với terminal

```bash
docker run -d \
  --name web-detached \
  --publish 127.0.0.1:8082:80 \
  nginx:alpine

docker ps --filter name=web-detached
docker logs -f --tail 10 web-detached
```

Cờ `-d` trả quyền điều khiển terminal sau khi daemon nhận lệnh chạy. `docker logs -f` tiếp tục theo dõi log; thoát khỏi chế độ theo dõi log không đồng nghĩa với dừng container. Dọn lab:

```bash
docker stop web-detached
docker rm web-detached
```

### 6.3. Interactive + TTY: làm việc trong shell của container

```bash
docker run -it --name shell-lab alpine:3.21 sh
```

Trong shell container, thử:

```sh
echo "inside container"
pwd
exit
```

`-i` giữ stdin mở; `-t` cấp pseudo-TTY. Gõ `exit` để kết thúc shell sẽ làm tiến trình chính của container thoát và trạng thái thường chuyển sang `exited`. Vì không dùng `--rm`, có thể mở lại **cùng container**:

```bash
docker start -ai shell-lab

# Sau khi thoát shell lần nữa:
docker rm shell-lab
```

Nếu chạy `docker run --rm -it alpine:3.21 sh`, container sẽ bị xóa khi shell kết thúc và không thể `docker start` lại object đó.

Để mở thêm shell **bên trong một container đang running**, thao tác khác là `docker exec -it CONTAINER sh`. `docker exec` không thay thế `docker start`: exec yêu cầu container đang chạy, trong khi start khởi động tiến trình chính của container đã dừng hoặc chưa chạy.

## 7. Chọn cấu hình vào thời điểm tạo container

Một trong những khác biệt thực tế quan trọng nhất: **đa số lựa chọn về cấu hình container được thiết lập tại create/run**. Start không nhận lại đầy đủ các lựa chọn đó.

| Mục tiêu | Cờ khi `docker create` hoặc `docker run` | Ý nghĩa thực tế |
| --- | --- | --- |
| Đặt tên dễ nhận diện | `--name app-demo` | Dùng tên khi start, inspect, logs; tên cần không xung đột |
| Chạy nền | `-d` (dùng với `docker run`) | CLI trả ngay sau khi container được start |
| Truyền biến môi trường | `-e APP_ENV=dev` | Thiết lập env cho tiến trình trong container |
| Đọc biến từ tệp | `--env-file path/to/file` | Truyền nhiều biến môi trường theo tệp cấu hình |
| Publish cổng | `-p 127.0.0.1:8080:80` | Gắn cổng 8080 localhost của host với cổng 80 container |
| Gắn named volume | `--mount type=volume,src=demo-data,dst=/data` | Dữ liệu `/data` đặt tại volume quản lý bởi Docker |
| Gắn đường dẫn host | `--mount type=bind,src=...,dst=...` | Chia sẻ file giữa host và container |
| Giới hạn RAM | `--memory 512m` | Đặt giới hạn bộ nhớ của container |
| Giới hạn CPU | `--cpus 1.5` | Giới hạn mức CPU container được sử dụng |
| Chọn network | `--network ten-network` | Kết nối theo network chỉ định |
| Restart policy | `--restart unless-stopped` | Điều khiển việc daemon khởi động lại container theo điều kiện |
| Tự xóa khi dừng | `--rm` (phù hợp với `docker run`) | Container bị xóa sau khi thoát; không phù hợp khi cần restart/inspect sau đó |

Cần đọc đúng ngữ cảnh từng cờ. Ví dụ `-d` là cách `docker run` chạy detached; `docker create` vốn không start nên không cần cờ đó. Ngoài ra, không phải mọi lệnh hoặc chế độ đều kết hợp mọi cờ tùy ý được, và Docker có thể kiểm tra những ràng buộc của chúng.

### 7.1. Publish port: cổng host khác cổng container

Ví dụ:

```bash
docker run -d \
  --name port-demo \
  -p 127.0.0.1:8083:80 \
  nginx:alpine

docker port port-demo
curl -I http://127.0.0.1:8083/

docker stop port-demo
docker rm port-demo
```

Phần `127.0.0.1:8083` chỉ địa chỉ và cổng ở phía **host**; `80` là cổng trong namespace mạng của container. Chọn bind `127.0.0.1` cho lab giúp chỉ định truy cập qua loopback của host thay vì cố ý publish lên mọi interface. Truy cập giữa host và container còn tùy lớp mạng của Docker Desktop, VM, firewall và phiên bản Docker trong môi trường thực tế.

Nếu cổng host đã bị chiếm, container có thể không start được. Khi đó kiểm tra cổng host hoặc đổi cổng publish; `docker start` không có tùy chọn thay đổi ánh xạ cổng đã thiết lập ở lúc tạo. Một cách phổ biến là xóa container thử nghiệm và tạo container mới với cổng khác.

### 7.2. Biến môi trường và command khi create/run

```bash
docker create \
  --name env-lab \
  --env APP_ENV=development \
  alpine:3.21 \
  sh -c 'echo "APP_ENV=$APP_ENV"'

docker start -a env-lab

docker inspect --format '{{json .Config.Env}}' env-lab
docker rm env-lab
```

Dấu nháy đơn trong ví dụ Bash bảo đảm `$APP_ENV` được gửi nguyên vẹn cho shell **trong container**, rồi shell đó mới mở rộng biến môi trường. Khi dùng PowerShell hoặc trình bao khác, cách truyền trích dẫn và biến có thể khác; hãy kiểm tra command sau khi gửi.

**Bảo mật:** env thông thường có thể hiện trong metadata container khi inspect hoặc ở các công cụ có quyền truy cập daemon. Không đưa password, API key hoặc token nhạy cảm trực tiếp vào tham số dòng lệnh trong lịch sử shell hoặc ví dụ đã commit. Môi trường thật cần cơ chế quản lý secret phù hợp với nền tảng triển khai.

### 7.3. Volume giữ dữ liệu qua việc thay container

Tạo một container nhỏ ghi file vào named volume:

```bash
docker run --rm \
  --mount type=volume,src=lifecycle-data,dst=/data \
  alpine:3.21 \
  sh -c 'echo "persisted" > /data/message.txt'

docker run --rm \
  --mount type=volume,src=lifecycle-data,dst=/data \
  alpine:3.21 \
  cat /data/message.txt
```

Hai lệnh tạo hai container khác nhau và đều tự xóa sau khi chạy, nhưng file vẫn tồn tại trên **named volume** `lifecycle-data`. Kiểm tra rồi dọn khi không còn cần:

```bash
docker volume ls --filter name=lifecycle-data

# CHỈ thực hiện khi chắc chắn đây là volume lab không chứa dữ liệu cần giữ.
docker volume rm lifecycle-data
```

Điều này minh họa vòng đời **container** và vòng đời **volume** khác nhau. Nếu ứng dụng có state quan trọng, cần lưu ở volume/dịch vụ dữ liệu và có backup riêng thay vì phụ thuộc writable layer của container.

### 7.4. Cấu hình nào có thể thay đổi sau khi tạo?

Một số thuộc tính container có thể điều chỉnh bằng lệnh quản lý chuyên biệt (chẳng hạn `docker update` với một số giới hạn tài nguyên hoặc restart policy, hay kết nối network bổ sung). Tuy nhiên, thay đổi image, command/entrypoint, cấu hình mount và nhiều thông số tạo container thường cần **tạo container khác**.

Ví dụ: sau khi tạo `web-created` với cổng 8080, không thể giải quyết việc cần cổng 9090 bằng lệnh `docker start web-created -p 9090:80`. Đối số `-p` không thuộc cú pháp `docker start`. Thay vào đó, tạo container mới với `-p 9090:80` (và di chuyển cấu hình/dữ liệu cần thiết nếu là môi trường thật).

## 8. Trạng thái, tiến trình chính và exit code

Docker quan sát vòng đời container chủ yếu thông qua **tiến trình chính**. Khi tiến trình này kết thúc, container thường dừng, ngay cả khi trước đó nó đã sinh ra các tác vụ phụ. Với Linux containers, tiến trình chính vận hành trong PID namespace của container và thường có PID 1 trong namespace đó.

```mermaid
stateDiagram-v2
    [*] --> Created: docker create
    [*] --> Running: docker run (create + start)
    Created --> Running: docker start
    Running --> Exited: PID 1 kết thúc / docker stop
    Exited --> Running: docker start
    Running --> Paused: docker pause
    Paused --> Running: docker unpause
    Created --> Removed: docker rm
    Exited --> Removed: docker rm
    Running --> Removed: docker rm -f
    Removed --> [*]
```

Các trạng thái thông dụng:

| Trạng thái | Ý nghĩa | Có thể làm gì tiếp? |
| --- | --- | --- |
| `created` | Có object container, chưa bắt đầu tiến trình chính | `docker start`, `docker inspect`, `docker rm` |
| `running` | Tiến trình chính còn chạy | `docker logs`, `docker exec`, `docker stop`, `docker inspect` |
| `exited` | Tiến trình chính đã kết thúc; object còn tồn tại | Kiểm tra exit code/log; `docker start` chạy lại hoặc `docker rm` |
| `paused` | Các tiến trình trong container bị tạm dừng | `docker unpause` để tiếp tục |
| `restarting` | Docker đang thử start lại theo restart policy | Kiểm tra `docker logs`, `docker inspect` và chính sách restart |

Để xem trạng thái và mã thoát:

```bash
docker ps -a

docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}}' \
  CONTAINER_NAME

docker logs --tail 100 CONTAINER_NAME
```

`CONTAINER_NAME` là chỗ giữ chỗ, thay bằng tên/ID thật. Một số exit code thường gặp:

- `0`: tiến trình kết thúc thành công theo quy ước Unix.
- `1` hoặc mã khác do chương trình trả về: lỗi ứng dụng hoặc tình huống do chương trình tự định nghĩa.
- `137`: thường liên quan tiến trình bị SIGKILL (128 + 9), có thể do OOM kill, `docker kill` hoặc dừng buộc; cần kiểm tra thêm `.State.OOMKilled` và log trước khi kết luận.
- `143`: thường liên quan SIGTERM (128 + 15), có thể xuất hiện khi tiến trình nhận yêu cầu dừng.

Các mã trên là **gợi ý**, không phải chẩn đoán đầy đủ. Một ứng dụng có thể tự sử dụng mã thoát riêng; kiểm tra log, thời gian start/finish và ngữ cảnh daemon để hiểu nguyên nhân.

```bash
docker inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  CONTAINER_NAME
```

`docker start` thành công chỉ chứng tỏ yêu cầu khởi động được daemon xử lý ở mức thích hợp. Với ứng dụng web hoặc database, còn phải kiểm tra kết nối dịch vụ và readiness.

## 9. Gỡ lỗi theo đúng giai đoạn: create, start hay tiến trình?

Tách lỗi thành ba bước giúp tránh xử lý sai nguyên nhân:

1. **Client → daemon:** CLI có kết nối được Docker Engine không?
2. **Tạo container:** image, tên, tham số mount, network, chính sách và tài nguyên hợp lệ không?
3. **Khởi chạy và thực thi:** daemon/runtime có start được không; PID 1 có tiếp tục chạy và ứng dụng có phục vụ được không?

### 9.1. Bảng triệu chứng thường gặp

| Triệu chứng | Vị trí nghi ngờ | Cách kiểm tra |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Client/context/socket/daemon | `docker version`, `docker context ls`, trạng thái daemon trên host |
| Không tìm thấy image hoặc pull bị từ chối | Trước hoặc trong quá trình tạo | Tag/platform, registry, thông tin đăng nhập, DNS/proxy |
| `Conflict. The container name ... is already in use` | Tạo container | `docker ps -a` để tìm container giữ tên; start lại hoặc tạo tên mới |
| `invalid reference format` | Cú pháp tên image/tag/command | Kiểm tra vị trí image, dấu nháy và cú pháp shell |
| `port is already allocated` hoặc bind thất bại | Cấp cổng khi khởi động | Kiểm tra cổng host và mapping tạo container; chọn cổng khác |
| Start xong container chuyển ngay sang `Exited` | Tiến trình chính kết thúc | `docker ps -a`, `docker logs`, `docker inspect` exit code |
| `No such container` khi dùng `docker start` | Container không còn tồn tại/nhầm daemon | `docker ps -a` và Docker context |
| Container `Up` nhưng web không truy cập được | Ứng dụng, port, firewall, readiness | `docker port`, log, endpoint health/readiness |
| `permission denied` với mount hoặc thực thi | Quyền filesystem/SELinux, user trong container hoặc command | `docker logs`, `docker inspect`, quyền đường dẫn host |
| Container liên tục restart | Restart policy hoặc ứng dụng crash | `docker inspect` trạng thái, `docker logs --tail 100` |

### 9.2. Quy trình kiểm tra có thứ tự

```bash
# 1. Xác nhận client-server và nơi lệnh đang chạy.
docker version
docker context ls

# 2. Xem cả container đã dừng/được tạo.
docker ps -a

# 3. Đọc trạng thái và lý do kết thúc.
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME

# 4. Đọc log ứng dụng.
docker logs --tail 100 CONTAINER_NAME

# 5. Kiểm tra cổng nếu cần.
docker port CONTAINER_NAME
```

Nếu lỗi xảy ra **ngay từ create** và container chưa tồn tại, có thể chưa có log ứng dụng để xem. Hãy đọc thông báo từ CLI/daemon và xác minh tham số. Nếu create thành công nhưng start lỗi, kiểm tra network/mount/runtime và log daemon. Nếu container start rồi thoát, ưu tiên log và exit code của tiến trình.

### 9.3. Một tình huống dễ nhầm: “start không cập nhật image”

Giả sử bạn chạy:

```bash
docker create --name api-old my-api:latest
docker start api-old
```

Sau đó pipeline build/push một image mới vẫn mang tag `my-api:latest`. Chạy:

```bash
docker stop api-old
docker start api-old
```

**không biến `api-old` thành container dùng image mới.** Container gắn với image và cấu hình đã xác định lúc tạo. Nếu mục đích là triển khai bản build mới, cần pull/build image mới và **tạo container mới**, chuyển cấu hình và volume cần thiết, kiểm tra hoạt động rồi thay thế container cũ bằng quy trình triển khai phù hợp. Với nhiều dịch vụ, Compose hoặc công cụ điều phối có thể thực hiện việc tái tạo này theo cấu hình khai báo.

Tag như `latest` chỉ là tên tham chiếu có thể di chuyển, không bảo đảm tính bất biến. Trong môi trường triển khai cần khả năng truy vết, ưu tiên version tag có quản lý và/hoặc image digest.

## 10. An toàn khi thao tác vòng đời container

Ba lệnh create/start/run có thể chạy code, gắn ổ host và sử dụng tài nguyên host. Một số nguyên tắc thiết thực:

- **Xác nhận Docker context trước khi tạo/xóa.** Lệnh chạy từ laptop có thể đang điều khiển daemon từ xa qua SSH/TLS.
- **Không dùng `--privileged` hoặc mount Docker socket nếu không có lý do và kiểm soát rõ ràng.** Những lựa chọn đó mở rộng quyền truy cập host.
- **Publish cổng có chủ đích.** Khi chỉ thử nghiệm cục bộ, dùng địa chỉ loopback phù hợp; đừng công bố cổng database hay API quản trị lên mạng công cộng.
- **Giới hạn tài nguyên và quan sát workload.** Có thể dùng `--memory`, `--cpus` và kiểm tra `docker stats`; giới hạn quá thấp có thể khiến ứng dụng OOM, quá cao có thể gây cạnh tranh tài nguyên.
- **Đừng mặc định dữ liệu trong writable layer tồn tại mãi.** Lập kế hoạch volume, backup và quy trình dừng trước khi xóa container.
- **Tránh truyền secret trong CLI và log.** Thông tin nhạy cảm có thể nằm trong lịch sử shell, biến môi trường container hoặc output.
- **Tách cấu hình dev và production.** Ví dụ bài học có thể dùng image tag tiện lợi; môi trường vận hành nên kiểm soát nguồn image, scan và pin phiên bản/digest theo chính sách.

`docker rm -f` chỉ nên dùng khi chủ động chấp nhận việc buộc dừng/xóa container đang chạy. Lệnh không tự giải quyết yêu cầu backup hoặc tính toàn vẹn của dữ liệu ứng dụng.

## 11. Bài thực hành tổng hợp: lựa chọn create/start hay run

### Bài A: Quan sát ba thời điểm

Hãy dùng một container Nginx mới (đổi tên/cổng nếu trùng):

```bash
docker create --name learn-a -p 127.0.0.1:8090:80 nginx:alpine

docker inspect --format '{{.State.Status}}' learn-a
docker start learn-a
docker inspect --format '{{.State.Status}}' learn-a

docker stop learn-a
docker inspect --format '{{.State.Status}}' learn-a

docker rm learn-a
```

Ghi lại trạng thái lần lượt sau create, start, stop và giải thích vì sao không có lệnh tạo image nào trong chuỗi này.

### Bài B: So sánh two-step và one-step

```bash
# Cách 1: tạo và chạy theo hai bước.
docker create --name learn-b1 alpine:3.21 \
  sh -c 'echo b1; sleep 1'
docker start -a learn-b1

# Cách 2: tạo và chạy bằng một lệnh.
docker run --name learn-b2 alpine:3.21 \
  sh -c 'echo b2; sleep 1'

docker ps -a --filter name=learn-b
docker rm learn-b1 learn-b2
```

So sánh: mỗi cách tạo bao nhiêu container? Container có còn sau khi process kết thúc không? Có thể dùng `docker start -a` để chạy lại cả hai không? Điều gì thay đổi nếu thêm `--rm` vào `docker run`?

### Bài C: Container đã dừng và dữ liệu

Dùng một named volume làm dữ liệu thử nghiệm:

```bash
docker create --name learn-c \
  --mount type=volume,src=learn-c-data,dst=/data \
  alpine:3.21 \
  sh -c 'echo first > /data/output.txt; cat /data/output.txt'

docker start -a learn-c
docker start -a learn-c

docker run --rm \
  --mount type=volume,src=learn-c-data,dst=/data \
  alpine:3.21 \
  cat /data/output.txt

docker rm learn-c
```

Giải thích vì sao sau lần `docker start -a` thứ hai, file `/data/output.txt` vẫn tồn tại nhưng nội dung có thể được lệnh shell ghi lại. Chỉ xóa volume lab sau khi xác minh không còn cần dữ liệu:

```bash
docker volume rm learn-c-data
```

### Tự kiểm tra kiến thức

1. `docker create` thành công nhưng `docker ps` không thấy container: nguyên nhân hợp lý nhất là gì? Lệnh nào dùng để xác minh?
2. Nếu muốn khởi chạy lại một container đã dừng và giữ nguyên tên/cấu hình, nên dùng `docker run` hay `docker start`?
3. Vì sao một lệnh `docker run -d` trả container ID vẫn chưa khẳng định ứng dụng HTTP đã sẵn sàng?
4. Điểm khác biệt giữa `docker start -a` và `docker logs -f` là gì?
5. Vì sao `docker run --rm` thuận tiện cho job ngắn, nhưng bất lợi khi cần điều tra trạng thái sau khi job thất bại?
6. Nếu đã tạo container publish cổng 8080 và muốn đổi sang 9090, vì sao `docker start -p ...` không phải giải pháp?
7. Làm thế nào phân biệt exit code `0` của job hoàn thành với một web service thoát không mong đợi?
8. Vì sao kéo image mới cùng tag không thay image của container đã được tạo trước đó?
9. Dữ liệu nằm trong writable layer và dữ liệu nằm trong named volume khác nhau thế nào khi `docker rm`?
10. Trong một hệ CI/CD, tại sao phải kiểm tra Docker context trước lệnh tạo hoặc thay thế container?

**Ghi nhớ:** `docker create` sinh đối tượng container ở trạng thái `created`; `docker start` khởi chạy đối tượng đã có; `docker run` tạo một đối tượng mới rồi khởi chạy nó. Việc container có **đang chạy**, **đã chạy xong** hay **đang phục vụ ứng dụng thành công** là những nhận định khác nhau, cần được xác nhận bằng trạng thái, log và phép kiểm tra ứng dụng.
