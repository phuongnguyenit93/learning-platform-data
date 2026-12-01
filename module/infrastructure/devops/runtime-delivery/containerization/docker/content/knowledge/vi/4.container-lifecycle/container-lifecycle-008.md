# Xóa container và hiểu điều kiện sử dụng `--rm`

## Mục tiêu và bối cảnh

Trong chương **Vòng đời container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, sau khi biết tạo, chạy, dừng và khởi động lại container, người học cần quyết định **khi nào nên giữ container đã dừng, khi nào xóa thủ công và khi nào cho Docker tự xóa**. Quyết định này ảnh hưởng trực tiếp đến khả năng xem log, điều tra lỗi, sử dụng dung lượng lưu trữ và bảo toàn dữ liệu.

Docker Engine cho phép quản lý tiến trình container, image, network và volume riêng biệt. Dockerfile, BuildKit và Compose giúp đóng gói và triển khai ứng dụng; tuy nhiên, tự động dọn container chỉ giải quyết một phần vòng đời vận hành. Các yêu cầu về lưu trữ bền vững, bảo mật, tài nguyên và quan sát sự cố vẫn phải được thiết kế riêng.

Sau bài này, người học có thể:

1. Phân biệt **dừng** (`docker stop`), **xóa** (`docker rm`), **ép xóa** (`docker rm -f`) và **tự xóa khi kết thúc** (`docker run --rm`).
2. Giải thích tác động của mỗi thao tác tới writable layer, metadata, log, image, named volume, anonymous volume và bind mount.
3. Chọn dùng hoặc không dùng `--rm` cho lệnh chạy một lần, bài thử, job CI, ứng dụng lâu dài và container cần điều tra lỗi.
4. Phân biệt `docker container prune`, `docker compose rm`, `docker compose run --rm` và `docker compose down`.
5. Thực hành xóa container có kiểm soát và xác minh dữ liệu nào còn tồn tại bằng Docker CLI.

> **Ý chính:** `--rm` trên `docker run` nghĩa là “tự xóa container sau khi container kết thúc”, **không phải** “chạy container rồi xóa ngay”, “xóa image”, “xóa mọi volume” hoặc “xóa dữ liệu đã ghi vào bind mount”.

## 1. Container dừng và container bị xóa khác nhau thế nào?

Một Docker image là khuôn mẫu chỉ đọc để tạo container. Mỗi container có danh tính (ID/name), cấu hình, trạng thái tiến trình, một lớp ghi riêng (**writable layer**) và các mount đã khai báo. Khi tiến trình chính (PID 1) kết thúc, container chuyển từ `running` sang `exited` nếu không có cơ chế khởi động lại và không được cấu hình tự xóa.

Container đã dừng vẫn có thể giữ:

- ID, tên, thông tin cấu hình và exit code;
- writable layer chứa những thay đổi ghi trực tiếp vào filesystem của container;
- log có thể đọc qua `docker logs` nếu logging driver/hệ thống lưu log hỗ trợ;
- tham chiếu đến image, network/volume và các metadata liên quan.

Khi Docker xóa container, Docker gỡ đối tượng container và writable layer của nó. Các lệnh `docker start`, `docker logs`, `docker inspect` theo ID cũ sẽ không còn truy cập được đối tượng đó. **Image gốc không bị xóa chỉ vì container bị xóa.**

```mermaid
flowchart LR
    A["Image"] -->|"docker create / docker run"| B["Container: created"]
    B -->|"docker start"| C["Container: running"]
    C -->|"PID 1 kết thúc / docker stop"| D["Container: exited"]
    D -->|"docker start"| C
    D -->|"docker rm"| E["Đã xóa container"]
    C -->|"docker rm -f"| E
    C -->|"chạy với --rm rồi kết thúc"| E
    D -. "Writable layer, metadata còn" .-> D
    E -. "Image và named volume tồn tại riêng" .-> A
```

Sơ đồ minh họa những chuyển đổi chính; trạng thái thực tế còn có `paused`, `restarting`, `dead` và các trường hợp lỗi. Việc xóa container không phải thao tác xóa image, registry, backup hoặc volume có tên.

| Thao tác | Tác động đến tiến trình | Container sau đó | Dùng khi nào |
| --- | --- | --- | --- |
| `docker stop NAME` | Gửi tín hiệu dừng mềm; có thể ép dừng sau timeout | Thường là `exited`, vẫn có thể `start` | Bảo trì, dừng có kiểm soát |
| `docker kill NAME` | Mặc định gửi `SIGKILL` | Thường là `exited`, trừ khi restart policy khởi động lại | Tiến trình không phản hồi hoặc cần thử lỗi |
| `docker rm NAME` | Không dùng để dừng container đang chạy theo mặc định | Xóa một container đã dừng | Dọn đối tượng không cần giữ |
| `docker rm -f NAME` | Buộc dừng container đang chạy bằng `SIGKILL` rồi xóa | Đã xóa | Trường hợp cần ép xóa có cân nhắc tác động |
| `docker run --rm IMAGE ...` | Chạy như bình thường | **Tự xóa** khi tiến trình kết thúc | Lệnh chạy một lần, phiên thử nghiệm |
| `docker container prune` | Không dừng các container đang chạy | Xóa **tất cả** container đã dừng khớp bộ lọc | Dọn dẹp sau khi đã kiểm kê |

`docker stop` mặc định gửi tín hiệu được cấu hình trong image/container (`SIGTERM` nếu không được chỉ định) và chờ một khoảng trước khi gửi `SIGKILL`. Điều này tạo cơ hội cho ứng dụng đóng kết nối, flush buffer và dừng đúng cách. `docker rm -f` không cho tiến trình cơ hội xử lý dừng mềm theo cách đó.

## 2. Xem trạng thái trước khi quyết định xóa

Để thấy mọi container, kể cả container đã dừng:

```bash
docker ps
docker ps -a
docker ps -a --filter status=exited
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Image}}'
```

`docker ps` chỉ liệt kê container đang chạy theo mặc định; vì vậy container đã thoát có thể “biến mất” khỏi `docker ps` nhưng vẫn có trong `docker ps -a`.

Để xem một đối tượng cụ thể trước khi xóa:

```bash
docker inspect --format '{{.State.Status}}' <container-id>
docker inspect --format '{{.State.ExitCode}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker logs --tail 100 <container-id>
docker diff <container-id>
```

- `.State.Status` cho biết trạng thái Docker đang quản lý.
- `.State.ExitCode` giúp phân biệt kết thúc thành công (`0`) và thất bại (thường khác `0`); exit code tự nó không giải thích nguyên nhân lỗi.
- `.Mounts` cho biết tên hoặc nguồn mount và đích trong container; cần phân biệt volume với bind mount.
- `docker logs` đọc stdout/stderr đã được logging driver ghi nhận, không tự thu thập mọi file log nội bộ.
- `docker diff` cho biết thay đổi trong writable layer, không đại diện toàn bộ thay đổi bên trong mounted volumes.

Thói quen tốt là **kiểm tra daemon đích** trước khi dọn:

```bash
docker context show
docker context ls
docker info --format '{{.Name}}'
```

Với Docker context hoặc `DOCKER_HOST` trỏ tới máy khác, lệnh xóa có thể tác động lên host từ xa. Trên máy nhiều người dùng, cần kiểm tra chính xác container thuộc dự án nào. Quyền gọi Docker daemon rootful là quyền nhạy cảm, gần tương đương quản trị host trong nhiều kịch bản.

## 3. Xóa container thủ công bằng `docker rm`

### 3.1. Luồng an toàn: chạy → dừng → xem → xóa

Ví dụ dùng image `alpine:3.22`. Chỉ thực hiện trong môi trường thử nghiệm có Docker Engine và quyền pull image; các tên `cl08-*` được dành riêng cho bài, hãy xác nhận chúng chưa được dùng cho ứng dụng khác.

```bash
# Tạo container chạy nền trong 5 phút.
docker run -d --name cl08-manual alpine:3.22 sleep 300

# Kiểm tra container đang chạy.
docker ps --filter name=cl08-manual

# Dừng có kiểm soát; container vẫn còn.
docker stop cl08-manual
docker ps -a --filter name=cl08-manual

# Xem metadata và trạng thái cuối cùng.
docker inspect --format '{{.State.Status}}: {{.State.ExitCode}}' cl08-manual

# Xóa container đã dừng.
docker rm cl08-manual
docker ps -a --filter name=cl08-manual
```

Sau `docker stop`, có thể khởi chạy lại **cùng đối tượng** bằng `docker start cl08-manual`, nếu chưa xóa. Sau `docker rm`, tên `cl08-manual` được giải phóng và ID cũ không còn dùng với `docker start`/`inspect`; muốn chạy lại phải tạo container mới từ image.

`docker rm` không yêu cầu image được xóa. Image `alpine:3.22` vẫn có thể thấy trong `docker image ls`.

### 3.2. Thử xóa container còn chạy

```bash
docker run -d --name cl08-running alpine:3.22 sleep 300

# Thường trả lỗi: container đang chạy.
docker rm cl08-running

# Cách nên ưu tiên.
docker stop cl08-running
docker rm cl08-running
```

Docker từ chối xóa một container còn chạy nếu không có tùy chọn buộc xóa. Thông báo này là cơ chế bảo vệ: một tiến trình có thể đang xử lý yêu cầu, ghi dữ liệu hoặc hoàn thành giao dịch.

### 3.3. Khi nào cần `docker rm -f`?

```bash
# Ví dụ minh họa, chỉ dành cho container thử nghiệm không có dữ liệu quan trọng.
docker run -d --name cl08-force alpine:3.22 sleep 300
docker rm -f cl08-force
```

`-f` (hay `--force`) cho phép xóa cả container còn chạy bằng cách gửi `SIGKILL` cho tiến trình chính. Điều này khác `docker stop` ở khả năng dừng mềm. Nếu ứng dụng đang ghi database/file, việc buộc dừng có thể làm gián đoạn thao tác, mất dữ liệu chưa flush hoặc buộc hệ thống phải phục hồi trạng thái khi khởi động lại.

`-f` không có nghĩa là “xóa image”, “xóa mọi dữ liệu” hay “bỏ qua mọi lỗi filesystem”; nó chỉ đổi hành vi của lệnh **xóa container**. Không đặt `-f` trong script dọn dẹp như một lựa chọn mặc định chỉ để tránh lỗi “container is running”.

### 3.4. Xóa nhiều container đã dừng

```bash
docker ps -a --filter status=exited

# Chỉ liệt kê tên và ID để chọn lọc.
docker ps -a --filter status=exited \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'

# Chỉ xóa các container cụ thể đã xác minh.
docker rm <container-id-1> <container-id-2>
```

Lệnh cuối dùng placeholder để giải thích cách truyền nhiều ID; cần thay bằng ID thực. Khi đang học, nên xóa theo ID/name rõ ràng thay vì gọi một lệnh xóa hàng loạt lên toàn bộ host.

## 4. `docker run --rm`: Docker tự dọn container khi kết thúc

Đây là tùy chọn của **lệnh tạo/chạy container**:

```bash
docker run --rm alpine:3.22 echo "hello from temporary container"
```

Docker tạo container, chạy lệnh `echo`, rồi tự xóa container khi tiến trình kết thúc. Vì lệnh chỉ chạy một lần, sẽ không còn container để `docker start` hoặc `docker inspect` sau đó.

```bash
docker run --rm --name cl08-once alpine:3.22 \
  sh -c 'echo "step completed"'

# Không tìm thấy container vì lệnh đã chạy xong và Docker đã xóa nó.
docker ps -a --filter name=cl08-once
```

**Điều kiện thực sự kích hoạt tự xóa:** tiến trình container **kết thúc** (thành công, lỗi hoặc bị dừng); không phụ thuộc việc người dùng có đóng terminal hay không. Với ứng dụng đang chạy lâu, container vẫn tồn tại và vẫn có thể thấy trong `docker ps`.

### 4.1. `--rm` dùng được với container chạy nền `-d`

```bash
docker run -d --rm --name cl08-temporary-bg \
  alpine:3.22 sleep 300

docker ps --filter name=cl08-temporary-bg
docker stop cl08-temporary-bg
docker ps -a --filter name=cl08-temporary-bg
```

Khi container đang chạy nền, cờ `--rm` **chưa xóa** nó. Sau `docker stop`, container kết thúc và được xóa tự động; không cần gọi thêm `docker rm`. Nếu tiến trình tự thoát trước khi bạn chạy `docker stop`, lệnh stop có thể báo `No such container`: hãy kiểm tra `docker ps -a` và log tập trung nếu cần.

Trong một số tình huống Docker daemon dừng/khởi động lại, container có cờ tự xóa cũng có thể bị dọn theo hành vi của Engine. Không dùng container `--rm` làm nơi lưu trạng thái cần giữ sau sự cố daemon/host.

### 4.2. Khi nào không nên dùng `--rm`?

Nếu cần xem log, exit code, file tạm hoặc metadata **sau khi lệnh kết thúc**, hãy tạo container không có `--rm`, điều tra và chỉ xóa sau khi đã thu thập bằng chứng:

```bash
docker run --name cl08-debug alpine:3.22 \
  sh -c 'echo "before failure"; exit 7'

docker ps -a --filter name=cl08-debug
docker logs cl08-debug
docker inspect --format '{{.State.ExitCode}}' cl08-debug

# Chỉ xóa sau khi đã ghi nhận lỗi và các bằng chứng cần thiết.
docker rm cl08-debug
```

`docker run --rm` vẫn đưa stdout/stderr lên terminal khi chạy foreground và có thể truyền exit status của tiến trình qua CLI, nhưng **không giữ container để điều tra về sau**. Trong CI, có thể dùng `--rm` khi pipeline đã lưu log, artifact và mã thoát; với lỗi khó tái hiện, nên giữ container trong môi trường debug hoặc thu thập bằng chứng trước khi dọn.

Trên shell Linux (Bash), `echo $?` ngay sau `docker run --rm ...` có thể dùng để xem mã thoát của Docker CLI:

```bash
docker run --rm alpine:3.22 sh -c 'exit 7'
echo $?
```

Ở tình huống thông thường, lệnh sẽ trả `7`. Cần phân biệt với các mã lỗi do chính Docker CLI tạo khi không thể tạo/chạy container; đừng mặc định mọi mã khác `0` đều do mã ứng dụng bên trong.

### 4.3. `--rm` và restart policy

```bash
# Không hợp lệ: hai cơ chế vòng đời xung đột nhau.
docker run --rm --restart unless-stopped alpine:3.22 sleep 300
```

`docker run --rm` không được kết hợp với `--restart` khác `no`. `--rm` muốn xóa container sau khi dừng, trong khi restart policy muốn giữ đối tượng để chạy lại. Với worker một lần hoặc job CI, ưu tiên `--rm` và cơ chế retry của job scheduler/pipeline; với dịch vụ lâu dài, chọn restart policy và hệ thống quản lý vòng đời phù hợp, sau đó xóa bằng quy trình triển khai/teardown riêng.

`--rm` là tùy chọn **tại thời điểm tạo container**; nó không phải cú pháp của `docker rm` và không thể dùng để biến một container đã tồn tại thành container tự xóa thông qua `docker start`.

## 5. Xóa container ảnh hưởng gì đến dữ liệu?

Docker phân biệt ít nhất ba nơi chứa dữ liệu:

1. **Writable layer của container:** gắn với container cụ thể; bị xóa khi container bị xóa.
2. **Volume do Docker quản lý:** được mount từ vùng lưu trữ riêng. Volume có tên (named volume) thường được giữ lại; anonymous volume có quy tắc dọn khác.
3. **Bind mount:** tham chiếu trực tiếp một đường dẫn trên host; xóa container không xóa thư mục/file host được mount.

Ngoài ra, `tmpfs` chứa dữ liệu tạm trong bộ nhớ, mất khi mount/container bị dỡ và không dành cho lưu trữ bền vững.

| Loại dữ liệu | `docker stop` | `docker rm` | `docker rm -v` | `docker run --rm` khi kết thúc |
| --- | --- | --- | --- | --- |
| Writable layer | Giữ | Xóa cùng container | Xóa cùng container | Xóa cùng container |
| Metadata/`docker logs` gắn với container | Thường còn | Không tra bằng ID cũ | Không tra bằng ID cũ | Không tra bằng ID cũ |
| Docker image gốc | Giữ | Giữ | Giữ | Giữ |
| Named volume | Giữ | Giữ | Giữ | Giữ |
| Anonymous volume gắn với container | Giữ | Thông thường giữ | **Xóa** volume gắn với container theo phạm vi `-v` | **Tự xóa** anonymous volume liên quan |
| File/thư mục bind mount trên host | Giữ | Giữ | Giữ | Giữ |

Trong bảng này, “xóa anonymous volume” áp dụng cho volume mà Docker có thể dọn theo quy tắc mount và tham chiếu của container đó; không nên diễn giải thành bảo đảm sẽ xóa mọi dữ liệu lưu ở thiết bị, plugin hay hệ thống lưu trữ ngoài.

**Lưu ý:** Named volume được giữ không có nghĩa là đã có backup, replication hoặc khả năng chống hỏng đĩa. Ngược lại, việc xóa writable layer của một container có database không mount volume có thể làm mất dữ liệu duy nhất của database.

### 5.1. Thí nghiệm: writable layer mất sau khi xóa

```bash
docker run --name cl08-layer alpine:3.22 \
  sh -c 'echo "local only" > /tmp/marker.txt'

docker start -a cl08-layer
docker diff cl08-layer
docker rm cl08-layer

# Một container mới từ image không có /tmp/marker.txt do container cũ tạo.
docker run --rm alpine:3.22 \
  sh -c 'test -e /tmp/marker.txt && echo found || echo absent'
```

`docker start -a` ở ví dụ sẽ chạy lại lệnh `sh` của chính container `cl08-layer` trước khi xóa; nó minh họa rằng container có thể khởi chạy lại trong khi chưa bị xóa. `docker diff` thường liệt kê thay đổi trong writable layer của container, chẳng hạn file ở `/tmp`. Container mới từ image sạch không kế thừa các file chỉ được ghi vào writable layer của container cũ.

### 5.2. Thí nghiệm: named volume vẫn còn sau `--rm`

```bash
# Bảo đảm tên volume này chưa tồn tại trên máy thử nghiệm.
docker volume create cl08-persistent-data

docker run --rm \
  --mount type=volume,source=cl08-persistent-data,target=/work \
  alpine:3.22 sh -c 'echo saved > /work/state.txt'

# Container ở trên đã bị xóa; volume vẫn tồn tại.
docker volume inspect cl08-persistent-data

# Container mới nhìn thấy dữ liệu từ cùng named volume.
docker run --rm \
  --mount type=volume,source=cl08-persistent-data,target=/work,readonly \
  alpine:3.22 cat /work/state.txt
```

Kết quả mong đợi là dòng `saved`. Trong hệ thống thật, cần đánh giá loại storage driver, chủ sở hữu file và khả năng concurrent access; volume không phải hệ thống giao dịch hoặc cơ chế sao lưu tự động.

Chỉ khi hoàn tất bài và chắc chắn không cần dữ liệu thử mới xóa riêng volume này:

```bash
docker volume rm cl08-persistent-data
```

Lệnh cuối **xóa dữ liệu của volume demo**, vì vậy không chạy với tên volume production hoặc tên đã tồn tại trước khi thực hành.

### 5.3. Thí nghiệm: anonymous volume và `docker rm -v`

Nếu `-v` chỉ có **đường dẫn đích** mà không có tên volume/source, Docker tạo anonymous volume:

```bash
docker run --name cl08-anonymous \
  -v /work \
  alpine:3.22 sh -c 'echo temporary > /work/state.txt'

# Xem volume vừa được gắn; lưu lại giá trị .Name để đối chiếu.
docker inspect --format '{{json .Mounts}}' cl08-anonymous

# -v khi xóa container sẽ đồng thời xóa anonymous volume liên quan.
docker rm -v cl08-anonymous
```

Khác với `docker rm -v`, nếu dùng `docker rm cl08-anonymous` **không có `-v`**, anonymous volume có thể vẫn còn trên host dưới một ID khó nhận biết và cần quản lý riêng. Dùng `docker volume ls`/`docker system df -v` để kiểm tra thay vì mặc định cho rằng volume đã mất.

Với:

```bash
docker run --rm -v /work \
  alpine:3.22 sh -c 'echo temporary > /work/state.txt'
```

Docker tự xóa cả container **và anonymous volume liên quan** sau khi lệnh thoát. Điều này cũng quan trọng với image khai báo `VOLUME` trong Dockerfile: nếu không cấp named volume/bind mount thay thế, Docker có thể tạo anonymous volume và `--rm` sẽ dọn nó.

### 5.4. Thí nghiệm: bind mount không bị xóa

Một mount từ host được Docker sử dụng trực tiếp, vì vậy `--rm` không xóa đường dẫn trên host:

```bash
mkdir -p ./cl08-output

docker run --rm \
  --mount "type=bind,source=$(pwd)/cl08-output,target=/out" \
  alpine:3.22 sh -c 'echo keep-on-host > /out/report.txt'

cat ./cl08-output/report.txt
```

Ví dụ này dành cho shell Linux/Bash ở thư mục thực hành. File `report.txt` vẫn có trên host sau khi container biến mất. Quyền của file trên host có thể mang UID/GID của tiến trình ghi từ container; cần kiểm tra trước khi chia sẻ thư mục với các tài khoản khác.

Tương tự, xóa container **không phải hành động xóa an toàn bí mật**: token có thể còn trong bind mount, named volume, output của CI, log tập trung, registry hoặc image layer. Cần có quy trình thu hồi và xóa dữ liệu phù hợp.

## 6. So sánh `--rm` với các cơ chế dọn dẹp khác

### 6.1. `docker container prune`: xóa container đã dừng trên host

```bash
# Xem đối tượng trước khi dọn.
docker ps -a --filter status=exited
docker system df

# Lệnh dọn hàng loạt - cần xác nhận khi được Docker hỏi.
docker container prune
```

`docker container prune` xóa **tất cả container đã dừng** theo phạm vi mà daemon quản lý, không chỉ container của bài học hoặc repository hiện tại. Nó không tự loại toàn bộ image và volume, nhưng xóa metadata/writable layer của các container bị dọn, có thể làm mất bằng chứng cần để phân tích sự cố.

Khi có quy ước nhãn, có thể giới hạn phạm vi:

```bash
# Chỉ minh họa: nên kiểm tra trước khi chạy prune.
docker ps -a --filter "label=learning.lab=cl08"

# Chỉ container đã dừng, có nhãn này và được TẠO hơn 24 giờ trước.
docker container prune \
  --filter "label=learning.lab=cl08" \
  --filter "until=24h"
```

`until=24h` xét **thời điểm tạo container**, không phải thời điểm gần nhất container chuyển sang `exited`. Docker chỉ áp dụng bộ lọc `prune` cho các đối tượng thuộc phạm vi được lệnh hỗ trợ. Dùng `-f` với `prune` chỉ bỏ yêu cầu xác nhận, **khác ý nghĩa** với `-f` của `docker rm`.

Để tạo một container có nhãn phục vụ kiểm kê:

```bash
docker run --label learning.lab=cl08 --name cl08-labeled \
  alpine:3.22 echo "finished"

docker ps -a --filter "label=learning.lab=cl08"
docker rm cl08-labeled
```

Không nên thiết lập cron dọn container của cả host khi chưa có quy tắc giữ log/bằng chứng, chính sách backup và phương án đối chiếu nhãn với chủ sở hữu.

### 6.2. `docker system prune` tác động rộng hơn

```bash
# Xem thống kê trước khi dọn.
docker system df -v

# Chỉ chạy nếu thực sự có chính sách dọn rác Docker toàn host.
docker system prune
```

`docker system prune` có thể dọn container đã dừng, network không sử dụng, image không còn được tham chiếu theo quy tắc lệnh và build cache. `--all` mở rộng phạm vi image; `--volumes` có thể dọn anonymous volumes không còn được sử dụng. Lệnh này **không phải cách tương đương với `docker rm <id>`**. Đặc biệt, không dùng `docker system prune -a --volumes` như một “lệnh sửa lỗi chung” trên máy production.

### 6.3. Các lệnh có ý nghĩa khác nhau trong Docker Compose

Khi dùng Compose, container thuộc một **project** và **service**, nên cần nghĩ tới cả mạng, volume, dependency và khả năng recreate. Bảng dưới đây nói về Compose V2 thông thường:

| Lệnh | Container/service bị ảnh hưởng | Dữ liệu, network |
| --- | --- | --- |
| `docker compose stop` | Dừng service containers nhưng giữ đối tượng | Giữ networks/volumes, có thể start lại |
| `docker compose start` | Khởi chạy lại service containers đã tồn tại | Tận dụng cấu hình/container cũ |
| `docker compose rm` | Xóa service containers **đã dừng** | Mặc định không xóa anonymous volumes; `-v` thêm dọn anonymous volumes |
| `docker compose run --rm SERVICE COMMAND` | Tạo container **one-off** chạy lệnh rồi xóa khi kết thúc | Không thay service dài hạn; dữ liệu mount có vòng đời riêng |
| `docker compose down` | Dừng, xóa service containers và networks do project quản lý theo quy tắc Compose | Mặc định giữ named volumes và anonymous volumes |
| `docker compose down -v` | Như `down`, đồng thời xóa named volumes khai báo trong `volumes:` và anonymous volumes gắn với containers | **Có thể xóa dữ liệu ứng dụng/database** |

Network và volume `external: true` không bị `docker compose down` xóa; cần quản lý vòng đời các tài nguyên external riêng. Anonymous volumes giữ lại sau `down` không có tên ổn định để Compose tự gắn lại trong lần `up` sau, vì vậy dữ liệu quan trọng nên dùng **named volume** hoặc storage được quản lý.

Ví dụ Compose dành cho job chạy một lần:

```yaml
# compose.yaml trong thư mục thử nghiệm
services:
  cleanup-demo:
    image: alpine:3.22
    command: ["sh", "-c", "echo job-finished"]
```

```bash
docker compose run --rm cleanup-demo
docker compose ps -a
```

`docker compose run --rm` tạo **one-off container** cho lần chạy đó và dọn nó khi hoàn tất, ngay cả khi service có restart policy trong cấu hình Compose. Lệnh này không có nghĩa `docker compose down`: các service/container khác của project và các volume liên quan không được mặc nhiên xóa.

Nếu đã chạy `docker compose up -d`, dùng `docker compose down` để teardown project khi phù hợp. Không thêm `-v` chỉ vì muốn giải phóng tên container; với database đang sử dụng named volume, `down -v` có thể xóa dữ liệu của nó.

## 7. Cách chọn dùng `--rm` trong các kịch bản thực tế

| Kịch bản | Khuyến nghị | Vì sao |
| --- | --- | --- |
| Thử nhanh một CLI trong image (`alpine echo`, `python --version`) | `docker run --rm` | Lệnh ngắn, có thể tạo lại, không cần giữ container |
| Chạy test trong CI, artifact/log được xuất khỏi container | Thường dùng `--rm` | Giảm container rác; pipeline lưu bằng chứng |
| Migration database một lần | Có thể dùng `docker compose run --rm` **sau khi có kiểm soát thay đổi/backup** | Container job có thể dọn nhưng tác động lên DB vẫn tồn tại |
| Điều tra lỗi không tái hiện được | Tạm **không dùng `--rm`** | Cần giữ log, exit code, writable layer và metadata |
| API/web server chạy lâu dài | Thường dùng lifecycle của Compose/orchestrator, không dựa vào `docker run --rm` đơn lẻ | Cần restart, healthcheck, quản lý release và quan sát |
| Database ghi vào writable layer | Không nên triển khai như vậy | Xóa container có thể xóa dữ liệu duy nhất |
| Container với named volume cần tồn tại lâu dài | Dùng named volume, backup và chính sách teardown riêng | `--rm` chỉ dọn container; không bảo đảm dữ liệu an toàn |
| Job xử lý dữ liệu một lần, output vào bind mount | Có thể dùng `--rm` sau khi kiểm tra quyền và đường dẫn | Output tồn tại trên host; tránh ghi nhầm thư mục nhạy cảm |

Trong CI/CD, hai lỗi đối lập đều có thể xuất hiện:

1. **Không dọn job ngắn:** sau hàng nghìn lần chạy, container đã thoát và writable layer/log chiếm dung lượng host.
2. **Dọn trước khi thu bằng chứng:** pipeline báo thất bại, nhưng log hoặc file debug nằm trong container `--rm` đã biến mất.

Quy trình hợp lý là thu stdout/stderr, báo cáo test và artifact ra nơi lưu độc lập, kiểm tra exit code, rồi dọn container. Nếu test cần state phục vụ điều tra lỗi, thiết kế bước giữ container có kiểm soát hoặc xuất dữ liệu trước khi thoát.

## 8. Xử lý lỗi và hiện tượng dễ nhầm

### 8.1. “Container đã biến mất” sau khi chạy lệnh

Đầu tiên kiểm tra lệnh đã tạo container có `--rm` không; nếu có thì đây thường là hành vi mong đợi. Kiểm tra:

```bash
docker ps -a
docker context show
docker events --since 15m
```

`docker events` có thể cung cấp dấu vết sự kiện gần đây khi daemon còn giữ đủ lịch sử sự kiện tương ứng; không thay thế hệ thống audit/log tập trung. Nếu sử dụng `--rm`, muốn giữ stdout/stderr hãy thu trực tiếp từ terminal hoặc từ logging/CI system trước khi container thoát.

### 8.2. “Conflict. The container name is already in use”

Một container có thể đã `exited` nhưng vẫn giữ tên:

```bash
docker ps -a --filter name=cl08-manual
docker inspect cl08-manual
```

Hãy kiểm tra container đó có dữ liệu/log cần giữ không, rồi mới chọn `docker start`, `docker rename` hoặc `docker rm`. Không xóa theo tên khi chưa chắc đó là container của đúng dự án.

### 8.3. Không thể xóa vì container đang chạy

```bash
docker ps --filter name=<ten-container>
docker stop <ten-container>
docker rm <ten-container>
```

Nếu `stop` không hoàn thành, xem `docker logs`, `docker inspect` và trạng thái tiến trình; cân nhắc `docker rm -f` sau khi đánh giá rủi ro dữ liệu. Không tăng quyền hoặc ép xóa bừa bãi khi container do Compose/orchestrator đang giám sát vì công cụ quản lý có thể tạo nó lại.

### 8.4. “No such container” khi `docker logs`/`docker inspect`

Nguyên nhân thường là đã `docker rm`, đã dùng `--rm`, hoặc CLI đang trỏ tới daemon khác. `docker ps -a` không thấy container là bằng chứng mạnh rằng nó không còn trên **daemon hiện tại**. Log đã chuyển ra hệ thống logging bên ngoài (nếu có) vẫn có thể được truy vấn theo metadata lưu trước đó.

### 8.5. Đã xóa container nhưng đĩa vẫn đầy

Xóa container không dọn mọi thành phần trên host:

```bash
docker system df
docker system df -v
docker image ls
docker volume ls
```

Kiểm tra image layers dùng chung, build cache, named/anonymous volumes còn lại, log được lưu bên ngoài Docker, filesystem/inodes và quy tắc quay vòng log. Không xóa volume khi chưa xác định dịch vụ sở hữu và khả năng phục hồi. Nếu cần sửa cấu hình, đặt giới hạn log (chẳng hạn logging driver `local` hoặc rotation options phù hợp) cho container được tạo mới trong những lần triển khai sau.

### 8.6. Nhầm “container đã xóa” với “ứng dụng đã được gỡ”

Container có thể đã bị xóa nhưng image vẫn còn, network và volume có thể tồn tại, registry vẫn chứa image, hệ thống giám sát hoặc orchestrator có thể tự tạo container thay thế. Với service Compose, cần xem `docker compose ps` và lifecycle của cả project. Trong Kubernetes, xóa một container cụ thể không đồng nghĩa xóa Deployment/Pod controller; bộ điều phối có thể tái tạo workload theo trạng thái mong muốn.

## 9. Quy trình thực hành tổng hợp có kiểm chứng

**Môi trường:** Docker Engine trên máy thử nghiệm, shell Linux, có thể pull `alpine:3.22`. Không chạy toàn bộ bài thực hành trên daemon production. Trước mỗi ví dụ, kiểm tra container/volume có tên `cl08-*` để tránh trùng với tài nguyên hiện có.

### Phần A — Giữ container để xem lỗi

```bash
docker run --name cl08-inspect alpine:3.22 \
  sh -c 'echo "error for inspection"; exit 12'

docker ps -a --filter name=cl08-inspect
docker logs cl08-inspect
docker inspect --format '{{.State.ExitCode}}' cl08-inspect
docker rm cl08-inspect
```

**Kỳ vọng:** container ở trạng thái `exited`, exit code `12`, vẫn có log trước khi xóa. Sau `rm`, không còn đối tượng để xem.

### Phần B — Tự xóa mà vẫn nhận kết quả lệnh

```bash
docker run --rm --name cl08-short alpine:3.22 \
  sh -c 'echo "short job"; exit 0'

echo $?
docker ps -a --filter name=cl08-short
```

**Kỳ vọng:** shell nhận exit code `0`, nhưng container `cl08-short` không còn sau khi lệnh hoàn thành. Nếu một công cụ lập lịch cần báo cáo test, nó phải giữ output/exit status bên ngoài container.

### Phần C — Kiểm tra named volume độc lập với container

```bash
docker volume create cl08-final-volume

docker run --rm \
  --mount type=volume,source=cl08-final-volume,target=/data \
  alpine:3.22 sh -c 'echo order-123 > /data/order.txt'

docker run --rm \
  --mount type=volume,source=cl08-final-volume,target=/data,readonly \
  alpine:3.22 cat /data/order.txt
```

**Kỳ vọng:** in `order-123`. Chỉ khi chắc chắn không cần dữ liệu thử:

```bash
docker volume rm cl08-final-volume
```

### Bảng tự đánh giá kết quả

| Câu hỏi xác minh | Đáp án cần giải thích bằng bằng chứng |
| --- | --- |
| Sau `docker stop`, container có còn trong `docker ps -a`? | Có, nếu chưa bị xóa/tự xóa; có thể đọc trạng thái cuối |
| `docker rm` có xóa image `alpine:3.22` không? | Không; xem lại bằng `docker image ls` |
| `docker run --rm` có luôn xóa container ngay khi tạo không? | Không; chỉ xóa khi container kết thúc |
| Khi `--rm` và named volume cùng sử dụng, dữ liệu có còn không? | Volume còn; kiểm tra bằng một container mới |
| Điều gì khác giữa `rm -f` và `stop` rồi `rm`? | `rm -f` ép dừng bằng `SIGKILL`, không cho shutdown mềm |
| Vì sao `prune` nguy hiểm hơn `rm <id>`? | Phạm vi rộng: nhiều container đã dừng có thể bị dọn cùng lúc |
| Vì sao `compose down -v` cần được xem kỹ? | Có thể xóa named volumes của project và dữ liệu bên trong |

## 10. Ghi nhớ khi vận hành thật

Trước khi xóa, luôn xác định **đúng daemon, đúng container, đúng trạng thái và đúng vị trí dữ liệu**. Với job ngắn dễ tái tạo, `docker run --rm` giúp giữ host gọn gàng. Với lỗi cần điều tra, giữ container hoặc xuất log/artifact trước. Với dịch vụ lâu dài, dùng quy trình triển khai có stop/teardown, monitoring và chính sách lưu trữ riêng.

Một container chỉ là một đối tượng vòng đời trong Docker Engine. Image được quản lý riêng, volume được quản lý riêng, network được quản lý riêng và dữ liệu trong bind mount thuộc filesystem của host. Hiểu ranh giới đó là điều kiện để dùng Dockerfile, BuildKit, Compose, quản lý tài nguyên và bảo mật chuỗi cung ứng mà không vô tình xóa mất bằng chứng hay dữ liệu quan trọng.

## Tài liệu tham khảo

- [Docker Docs — `docker container rm`](https://docs.docker.com/reference/cli/docker/container/rm/): xóa thủ công, `-f`, `-v` và hành vi với anonymous volume.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): `--rm`, sự kết hợp với detached mode, restart policy và volumes.
- [Docker Docs — `docker container stop`](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, thời gian chờ trước khi ép dừng.
- [Docker Docs — `docker container ls`](https://docs.docker.com/reference/cli/docker/container/ls/): `docker ps -a`, các bộ lọc trạng thái và thông tin dung lượng.
- [Docker Docs — `docker container prune`](https://docs.docker.com/reference/cli/docker/container/prune/): xóa hàng loạt và bộ lọc theo label, thời điểm tạo.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): phạm vi container, image, volume, network và cache.
- [Docker Docs — `docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/), [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/), [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): quản lý container theo project/service và tác động của `-v`/`--rm`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): dữ liệu nằm ngoài vòng đời của container và các loại mount.
