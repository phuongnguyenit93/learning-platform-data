# Quan sát image, container, tiến trình và lớp ghi trên một ví dụ nhỏ

Khi mới học Docker, người học dễ coi **image**, **container** và **process** là cùng một thứ: “build image tức là đã chạy ứng dụng”, “container đã dừng nghĩa là dữ liệu bên trong mất” hoặc “sửa file trong container tức là sửa image”. Ba nhận định ấy đều sai theo những cách khác nhau. Docker image là bộ lớp filesystem và metadata làm **mẫu khởi tạo**; container là **đối tượng runtime riêng** có cấu hình, trạng thái và **lớp ghi riêng**; process chỉ tồn tại khi container được start và chưa dừng.

Bài thuộc chương **Thực hành tổng hợp** của module Docker (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`). Từ một ứng dụng shell nhỏ chạy trên Alpine, chúng ta sẽ tự tay đi qua chuỗi **Dockerfile → build image → tạo container → start process → inspect/logs/exec/top/stats → sửa filesystem → xem docker diff → stop/start → remove/recreate**, rồi đối chiếu với **named volume**. Mục tiêu không phải thuộc thật nhiều lệnh, mà là dự đoán chính xác **đối tượng nào thay đổi, thay đổi tồn tại bao lâu và lệnh nào đưa ra bằng chứng**.

> **An toàn và phạm vi:** Chỉ thực hành trên Docker Engine/VM hoặc máy học tập **được phép dùng**. Ví dụ không mở cổng mạng, không cần token, database hay dữ liệu cá nhân. Các tên `e2e-layer-demo` và `e2e-layer-demo-data` được dành riêng cho lab: **không tạo/xóa nếu đã có đối tượng mang tên đó của người khác**. Không chạy `docker system prune`, `docker container prune`, `docker volume prune`, chỉnh trực tiếp `/var/lib/docker` hay dùng `--privileged` để thử nghiệm.

## 1. Kết quả học tập: bốn đối tượng, bốn loại quan sát

Sau bài học, bạn cần làm được:

1. Giải thích image gồm các lớp read-only và cấu hình mặc định; container có **một writable layer riêng** bên trên.
2. Xác định **image ID**, **container ID**, tên container, cấu hình CMD/USER/WORKDIR và các **image layers** bằng CLI.
3. Phân biệt các trạng thái container `created`, `running`, `exited` với tiến trình đang chạy.
4. Đọc `docker top`, `docker exec ps`, `docker inspect .State.Pid`, `docker logs` và `docker stats` đúng ngữ cảnh.
5. Tạo đủ **ba loại khác biệt** trong lớp ghi: `A` (thêm), `C` (thay đổi), `D` (xóa), rồi xác minh bằng `docker diff`.
6. Chứng minh `docker stop` → `docker start` vẫn dùng lớp ghi cũ, còn `docker rm` → tạo container mới **không mang theo writable layer đã xóa**.
7. Phân biệt dữ liệu trong writable layer với dữ liệu được ghi vào **named volume**, và biết dữ liệu nào không nên đặt trong lớp ghi.
8. Giải thích vì sao `docker ps --size`, `docker inspect --size` và `docker system df -v` không đồng nhất với tổng dung lượng logs/volumes/cache.
9. Thu thập bằng chứng trước khi dọn container hoặc debug image, không đánh mất logs/dữ liệu và không sửa Docker daemon ngoài phạm vi lab.

| Đối tượng | Tồn tại khi nào? | Điều cần quan sát | Lệnh tiêu biểu |
| --- | --- | --- | --- |
| **Image** | Sau `build` hoặc `pull`; không cần container đang chạy | Image ID, layers, history, metadata | `docker image ls/inspect/history` |
| **Container** | Sau `create` hoặc `run`, kể cả khi đã dừng | Container ID, trạng thái, image ID đang tham chiếu, mounts | `docker ps -a`, `docker inspect` |
| **Process** | Khi container ở trạng thái `running`, có tiến trình thực thi | PID namespace, PID 1, các process con, tín hiệu/exit | `docker top`, `docker exec ps` |
| **Writable layer** | Đi cùng **container cụ thể** từ lúc tạo đến khi bị remove | Tệp được tạo/sửa/xóa, disk size, tính tồn tại qua restart | `docker diff`, `docker inspect --size` |
| **Volume** | Là tài nguyên lưu trữ riêng, không đồng nhất vòng đời container | Mount source/target, data persistence/permissions | `docker volume ls/inspect`, `docker inspect .Mounts` |

## 2. Sơ đồ tư duy trước khi gõ lệnh

```mermaid
flowchart TD
    SRC["Dockerfile + seed.txt + worker.sh"] --> BUILD["docker build"]
    BUILD --> IMG["Image: e2e-layer-demo:lab<br/>read-only layers + metadata"]
    IMG --> CREATE1["Container A: e2e-layer-demo<br/>created, chưa có PID chạy"]
    IMG --> CREATE2["Container B: tạo sau<br/>lớp ghi KHÁC"]
    CREATE1 --> START["docker start<br/>process PID 1 chạy"]
    START --> RW1["Writable layer A<br/>counter.txt, note.txt,<br/>policy.txt sửa, seed.txt xóa"]
    CREATE2 --> RW2["Writable layer B độc lập<br/>không có note của A"]
    START --> LOGS["stdout/stderr → logging driver<br/>docker logs"]
    START --> TOP["process list, cgroups<br/>docker top/stats"]
    RW1 --> STOP["docker stop/start<br/>lớp ghi A vẫn còn"]
    STOP --> RM["docker rm container A<br/>xóa lớp ghi A"]
    IMG --> VOL["Named volume: vòng đời riêng<br/>không thuộc writable layer"]
```

Một ví dụ hữu ích là tưởng tượng image như **mẫu tài liệu chỉ đọc**, còn mỗi container như **một bản nháp riêng**. Process là “người đang thao tác trên bản nháp”, trong khi volume là “kho dữ liệu riêng” có thể được nhiều lần tạo container cùng sử dụng. Phép ví này không mô tả mọi chi tiết filesystem driver, nhưng giúp giữ rõ ranh giới vòng đời.

### 2.1. Phân biệt lệnh build, create, start và run

| Lệnh | Có tạo image? | Có tạo container? | Có chạy process ngay? |
| --- | --- | --- | --- |
| `docker build -t TAG .` | **Có** (hoặc tái sử dụng cache/artifact theo build graph) | Không tạo **runtime container** người dùng quản lý như `docker run` | Không chạy ứng dụng runtime; build steps có thể chạy process của builder |
| `docker pull IMAGE` | Tải image metadata/layers từ registry | Không | Không |
| `docker create IMAGE` | Không | **Có** (trạng thái `created`) | **Chưa** |
| `docker start NAME` | Không | Dùng container đã tạo | **Có** |
| `docker run IMAGE` | Không build; có thể **pull** image nếu chưa có | **Có** | **Có** (`create` + `start` theo nghĩa vận hành) |
| `docker exec NAME CMD` | Không | Không tạo container mới | Chạy **process bổ sung trong container đang running** |
| `docker stop NAME` | Không | Không xóa container | Yêu cầu dừng process chính |
| `docker rm NAME` | Không | **Xóa đối tượng container** | Container thường phải dừng trước, trừ khi dùng force |

Đặc biệt, `docker run` **mỗi lần gọi đều tạo một container mới**. Nó không “tìm container cũ cùng image rồi start”. Lệnh để khởi động lại đúng đối tượng đã dừng là `docker start`.

## 3. Preflight: xác nhận đúng Docker Engine và giới hạn lab

Lab dùng Linux containers và terminal có hỗ trợ shell/Bash (Linux, macOS, WSL hoặc terminal tương ứng). Các lệnh Docker CLI chạy trên máy có quyền truy cập một Docker Engine **phục vụ học tập**. Docker Desktop chạy Docker Engine trong VM, nên process PID của daemon host **không phải nhất thiết PID trên Windows/macOS host**.

### 3.1. Kiểm tra chỉ đọc

```bash
docker context show
docker version
docker info --format 'OS={{.OSType}} Architecture={{.Architecture}} Storage={{.Driver}}'
docker image ls
docker container ls -a
```

Nếu Docker context trỏ tới remote/production Engine, **không tạo tài nguyên lab**. Nếu `docker info` trả lỗi permission/daemon not reachable, khắc phục quyền kết nối bằng quy trình được duyệt; không dùng `sudo chmod 666 /var/run/docker.sock` để “sửa nhanh”. Quyền điều khiển Docker daemon thường tương đương quyền cao trên host.

### 3.2. Kiểm tra va chạm tên và ý nghĩa các lựa chọn

Trước khi tạo:

```bash
# Chỉ đọc, có thể trả lỗi "No such object" nếu tên chưa tồn tại.
docker container inspect e2e-layer-demo
docker image inspect e2e-layer-demo:lab
docker volume inspect e2e-layer-demo-data
```

**Dừng nếu tên đã tồn tại mà bạn không chắc mình sở hữu**, kể cả image tag. Bạn có thể tự chọn tiền tố lab khác, nhưng phải thay **nhất quán** mọi ví dụ sau. Đừng xóa tài nguyên có sẵn chỉ để lấy lại tên.

Kiểm tra trước việc shell trên máy dùng cú pháp phù hợp với `$(...)` và dấu nháy đơn. Mẫu lab không cần network khi chạy container; chỉ có bước lấy `alpine:3.21` lần đầu có thể cần truy cập registry. Nếu registry bị chặn, liên hệ người quản trị hoặc dùng image Alpine **đã được cung cấp/kiểm chứng**, không tự chèn image không đáng tin.

## 4. Tạo ba tệp nguồn nhỏ ngay trong thư mục lab

Tạo một thư mục riêng, ví dụ `docker-rw-layer-lab/`. Cấu trúc:

```text
docker-rw-layer-lab/
├── Dockerfile
├── seed.txt
└── worker.sh
```

Các tệp ở đây là **nội dung minh họa để người học tự tạo trong thư mục lab**, không phải những file được agent ghi vào repository bài học. Không đặt Docker context ở gốc home/repository chứa token hoặc `.env` production.

### 4.1. seed.txt — dữ liệu sẽ trở thành một phần image

```text
seed-v1
```

Đây là một file chỉ chứa một dòng. Khi `COPY seed.txt /app/seed.txt` chạy trong Dockerfile, nội dung file được đóng gói vào image. Việc sửa/xóa bản `/app/seed.txt` bên trong **container** sau này không sửa file `seed.txt` trên host.

### 4.2. worker.sh — process chính ghi dữ liệu theo thời gian

```sh
#!/bin/sh
set -eu

# Nhận stop signal và thoát có chủ đích.
trap 'echo "worker: received stop signal"; exit 0' TERM INT

n=0
echo "worker-started pid=$$"

while :; do
    n=$((n + 1))
    printf '%s\n' "$n" > /data/counter.txt
    printf 'tick=%s\n' "$n"
    sleep 3 &
    wait "$!" || true
done
```

Giải thích:

- `#!/bin/sh`: script được chạy bởi shell Alpine; ở đây **shell script là tiến trình chính của container**.
- `trap ... TERM INT`: nhận tín hiệu dừng; `sleep 3 & wait "$!"` giúp shell có cơ hội xử lý tín hiệu trong lúc chờ.
- `n` là **biến trong bộ nhớ của process**; khi container stop/start, process mới khởi động lại và `n` bắt đầu từ 0.
- `/data/counter.txt` là **file trên filesystem** của container; mỗi vòng sẽ ghi đè giá trị số đếm. Khi container còn tồn tại, file thuộc writable layer, nhưng nội dung có thể bị process ghi đè khi restart.
- `echo` ghi stdout để `docker logs` hiển thị; stdout không đồng nghĩa tệp `/var/log/...` trong lớp ghi của container.

Script chỉ tạo log nhỏ theo nhịp ba giây. **Không để lab chạy suốt nhiều giờ/ngày** vì logs vẫn có thể tăng; giới hạn thời gian và dọn container đúng phạm vi khi hoàn tất.

### 4.3. Dockerfile — một image có file gốc và metadata

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

LABEL edu.example.lab="rw-observe"
WORKDIR /app
COPY seed.txt /app/seed.txt
COPY worker.sh /app/worker.sh

RUN mkdir -p /data \
    && printf 'image-default\n' > /data/policy.txt \
    && chmod 0755 /app/worker.sh \
    && chown -R 10001:10001 /app /data

USER 10001:10001
CMD ["/app/worker.sh"]
```

Đây là image minh họa có quyền tối thiểu:

1. `FROM alpine:3.21` chọn base image; tag này dùng cho lab, release thật nên pin digest sau quy trình xác minh nguồn.
2. `COPY` đặt bản `seed.txt` và `worker.sh` vào filesystem image.
3. `RUN` tạo `/data/policy.txt` với nội dung `image-default`, chuẩn bị quyền chạy/ghi cho UID 10001; lệnh này thực thi **lúc build**, không phải mỗi lần container start.
4. `USER 10001:10001` đặt user mặc định của container (không yêu cầu Linux username tương ứng trong `/etc/passwd`).
5. `CMD` chỉ định lệnh chạy khi container được **start** nếu không bị override.

**Lưu ý về `COPY` và `RUN`:** Chúng có thể tạo các filesystem layers khác nhau. Những lệnh metadata như `LABEL`, `USER`, `CMD` chủ yếu thay cấu hình image; không suy “mỗi Dockerfile instruction luôn tạo một layer chứa file”. Kiểm tra `docker image history` và `.RootFS.Layers` sẽ giúp phân biệt.

### 4.4. Dấu hiệu của một lab đúng

Trước build, hãy trả lời trên giấy:

- Khi image vừa build, `/app/seed.txt` có tồn tại không? **Có**.
- `/data/policy.txt` có tồn tại trong image không? **Có**, do `RUN` tạo.
- `/data/counter.txt` có tồn tại trong image không? **Chưa**, vì script ghi nó khi container đang chạy.
- Image mới build có một process liên tục ghi số không? **Không**; process đó chỉ xuất hiện khi start container.

## 5. Build image và quan sát metadata/layers trước khi tạo container

Chạy trong thư mục chứa đúng ba tệp lab:

```bash
docker build --progress=plain -t e2e-layer-demo:lab .
docker image ls e2e-layer-demo
```

Lệnh build gửi build context `.` đến builder. Nếu nguồn trong context đúng, BuildKit thực thi hoặc dùng cache cho các instruction, rồi xuất một **image có tag local**. Lệnh build **không khởi chạy CMD** để tạo worker chạy nền. Nếu build fail, xem bước lỗi; **không sửa bằng `docker system prune`**.

`docker build --no-cache` chỉ yêu cầu bỏ tái sử dụng cache cho các build steps trong lần build đó; nó **không xóa writable layer của những container đã tạo**, không tự recreate container và không phải điều kiện cần của bài lab này. Muốn chứng minh image và writable layer là hai đối tượng khác nhau, hãy so image ID và container ID như các bước sau.

### 5.1. Đọc image ID, WORKDIR, CMD và user

```bash
docker image inspect e2e-layer-demo:lab \
  --format 'id={{.Id}} workdir={{.Config.WorkingDir}} user={{.Config.User}}'

docker image inspect e2e-layer-demo:lab \
  --format 'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}'

docker image inspect e2e-layer-demo:lab \
  --format 'os={{.Os}} arch={{.Architecture}}'
```

Kỳ vọng `workdir=/app`, `user=10001:10001` và `cmd=["/app/worker.sh"]`. `id=sha256:...` là **local image ID** (digest của image configuration), không phải container ID hoặc chắc chắn là registry manifest digest.

### 5.2. Xem cấu trúc layer và lịch sử build

```bash
docker image history e2e-layer-demo:lab
docker image inspect e2e-layer-demo:lab \
  --format '{{json .RootFS.Layers}}'
docker system df -v
```

`docker image history` cho thấy các bước/records lịch sử image. `.RootFS.Layers` liệt kê layer DiffIDs trong image config cho những image định dạng phù hợp. Các DiffIDs, image ID và registry manifest digest là **các hash ở những tầng khác nhau**; đừng so từng chuỗi như thể phải bằng nhau.

Khi image được sử dụng để tạo nhiều containers, chúng thường **chia sẻ những read-only image layers**. Mỗi container được cấp **writable layer riêng**; Docker không phải sao chép toàn bộ image cho mỗi lần chạy theo cơ chế overlay/copy-on-write thông dụng. Chính xác cách lưu layers tùy Docker image store và storage driver/snapshotter.

### 5.3. Kiểm tra file gốc mà không tạo container tồn tại lâu

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'echo "seed:"; cat /app/seed.txt; echo "policy:"; cat /data/policy.txt; if test -e /data/counter.txt; then echo "counter exists"; else echo "counter absent"; fi'
```

Đây vẫn là `docker run`: nó **tạo một container mới, chạy shell rồi xóa container vì `--rm`**. Chúng ta chỉ tránh giữ container lâu dài, chứ không có lệnh nào “chạy bên trong image” mà không tạo môi trường container.

Kết quả minh họa:

```text
seed:
seed-v1
policy:
image-default
counter absent
```

Đoạn trên override entrypoint thành `sh` để đọc image file; worker script mặc định **không được chạy**. Đây là bằng chứng image có hai file gốc và chưa có `counter.txt`.

## 6. Docker create: đã có container nhưng chưa có process chạy

Tạo container có tên riêng:

```bash
docker create \
  --name e2e-layer-demo \
  --label edu.example.lab=rw-observe \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  e2e-layer-demo:lab

docker container ls -a --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'id={{.Id}} status={{.State.Status}} pid={{.State.Pid}}'
```

Kỳ vọng:

- CLI trả về một **container ID mới** khác **image ID** đã xem ở mục 5.
- `STATUS` là `Created` (hoặc JSON `.State.Status` có giá trị `created`).
- `.State.Pid` thông thường bằng `0` vì chưa có tiến trình chính đang chạy.
- Container có metadata, cấu hình network `none` và writable layer riêng, dù ứng dụng chưa chạy.

**Thử suy luận trước khi gõ:** `docker logs e2e-layer-demo` có thể trống, vì worker chưa chạy để ghi stdout. `docker exec e2e-layer-demo ...` sẽ không thể chạy command trong container đang `created`, vì `exec` đòi container đang running.

### 6.1. So image ID và container .Image

```bash
docker image inspect e2e-layer-demo:lab --format 'image_id={{.Id}}'
docker inspect --type container e2e-layer-demo \
  --format 'container={{.Id}} created_from_image={{.Image}}'
```

Hai giá trị `image_id` và `created_from_image` thường **khớp**, còn container ID khác. Nếu sau này tag `e2e-layer-demo:lab` được gán lại cho một image mới, container đang tồn tại **vẫn tham chiếu image ID tại lúc nó được tạo**, không tự chuyển bản.

## 7. Start container: một tiến trình chính và các process con

Chạy:

```bash
docker start e2e-layer-demo
docker container ls --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'status={{.State.Status}} running={{.State.Running}} pid_host={{.State.Pid}}'
```

Kỳ vọng container ở `running`, có process chính thực thi `/app/worker.sh`, đồng thời script có thể tạo process con `sleep`. UID 10001 có quyền ghi `/data` do image đã thiết lập ownership.

### 7.1. Quan sát PID 1 bên trong container

```bash
docker exec e2e-layer-demo sh -c 'echo "--- pid namespace ---"; ps; echo "--- /proc/1 ---"; cat /proc/1/comm'
docker top e2e-layer-demo
```

Bạn thường thấy **shell script** tương ứng PID 1 trong PID namespace của container và một process `sleep` tại thời điểm snapshot. `docker exec ... ps` cũng tạo thêm process `sh` và `ps` tạm thời, nên số hàng có thể khác nhau từng lần.

`docker top` hiển thị tiến trình container theo cách Docker daemon thu thập; các PID có thể là PID theo **daemon host**. `docker exec ... ps` chạy **bên trong PID namespace của container**. Trên Docker Desktop, daemon host thường là Linux VM nên PID `.State.Pid` không phải PID của Windows/macOS host mà bạn nhìn bằng Task Manager/Activity Monitor.

### 7.2. Không đồng nhất container với process

| Tình huống | Container còn không? | Process chính còn không? | Lớp ghi còn không? |
| --- | --- | --- | --- |
| Vừa `docker create` | Có | **Chưa chạy** | Có |
| Đang `running` | Có | **Đang chạy** | Có |
| `docker stop` | Có, trạng thái `exited` | Không | **Có** |
| Process chính tự exit | Có, trừ khi tạo bằng `--rm` | Không | **Có** khi container còn |
| `docker rm` | **Không** | Không | **Bị xóa cùng container** |

Việc `docker exec` chạy thêm process **không biến process đó thành một container mới**. Docker quản lý vòng đời container chủ yếu thông qua **process chính**; khi process chính kết thúc, container thường rời trạng thái running.

## 8. Logs và tài nguyên: quan sát mà không nhầm với writable files

### 8.1. Đọc stdout/stderr từ worker

```bash
docker logs --tail 8 e2e-layer-demo
docker logs --timestamps --tail 8 e2e-layer-demo
docker exec e2e-layer-demo sh -c 'echo "counter-on-disk:"; cat /data/counter.txt'
```

Minh họa output của logs:

```text
worker-started pid=1
tick=1
tick=2
tick=3
```

Nội dung `tick=...` do `echo` ghi stdout và Docker logging driver quản lý. File `/data/counter.txt` là **dữ liệu mà worker ghi vào filesystem container**. Cùng một sự kiện có thể tạo cả stdout và file, nhưng chúng được lưu và quan sát ở hai đường riêng.

**Không suy rằng `docker diff` bắt buộc liệt kê các dòng `docker logs`.** Docker log files của logging driver thường nằm ngoài container writable layer; logging backend/retention có thể khác nhau. Xóa container có thể khiến `docker logs` không còn truy xuất log cũ qua Engine, dù hệ thống log tập trung vẫn lưu dữ liệu theo retention riêng.

### 8.2. Đọc CPU, RAM, process count

```bash
docker stats --no-stream e2e-layer-demo
docker container ls --size --filter name=e2e-layer-demo
```

`docker stats --no-stream` lấy snapshot tài nguyên: CPU%, memory usage/limit, network I/O, block I/O và PIDs. Vì script đang ngủ phần lớn thời gian, CPU% thấp là bình thường. Cột PIDs có thể đếm cả threads; **đừng đồng nhất nó với số dòng `ps`**.

`docker container ls --size` quan sát **disk size của writable layer**, khác với **memory usage** của `docker stats`. File rất nhỏ khiến SIZE có thể chỉ vài KB; số đo bị ảnh hưởng filesystem driver và metadata.

### 8.3. Giới hạn dữ liệu và quyền trong lab

`--network none` tắt kết nối network IP của container; không dùng `--publish` vì script không phục vụ HTTP. `--cap-drop ALL`, `no-new-privileges` và `USER 10001:10001` giảm đặc quyền. `--pids-limit` và `--memory` hạn chế tài nguyên nếu Engine/kernel hỗ trợ.

Tuy nhiên, lab **không dùng `--read-only`** vì chính bài học cần quan sát một writable root filesystem. Trong ứng dụng production, nên tách dữ liệu cần ghi vào volume/tmpfs và cân nhắc read-only rootfs, thay vì mặc định cho phép mọi path ghi được.

## 9. Thao tác thêm, sửa, xóa file và đọc docker diff

Đây là trọng tâm của bài: **không rebuild image**, chỉ dùng `docker exec` thay đổi filesystem của **container đang chạy**.

### 9.1. Quan sát khác biệt ngay trước khi sửa thủ công

```bash
docker diff e2e-layer-demo

docker exec e2e-layer-demo sh -c \
  'echo "--- image inputs ---"; cat /app/seed.txt; cat /data/policy.txt; echo "--- runtime output ---"; cat /data/counter.txt'
```

Kỳ vọng `docker diff` đã báo ít nhất `A /data/counter.txt` do worker tạo, cùng những mục directory/metadata thay đổi tùy storage backend. File `/app/seed.txt` và `/data/policy.txt` vẫn chứa nội dung image ban đầu.

**Lưu ý:** Docker có thể liệt kê thêm những tệp hệ thống, directories và metadata do runtime/container process làm thay đổi. Không yêu cầu output phải giống từng dòng một; quan tâm ba file đích và ký hiệu tương ứng.

### 9.2. Tạo A, C và D một cách có chủ đích

```bash
# CHỈ thay đổi ba tệp nhỏ bên trong container lab do bạn tạo.
docker exec e2e-layer-demo sh -c \
  'printf "container-override\n" > /data/policy.txt; printf "note-created\n" > /data/note.txt; rm /app/seed.txt'

docker exec e2e-layer-demo sh -c \
  'echo "--- policy ---"; cat /data/policy.txt; echo "--- note ---"; cat /data/note.txt; echo "--- seed status ---"; if test -e /app/seed.txt; then echo present; else echo absent; fi'

docker diff e2e-layer-demo
```

Kết quả tiêu biểu (thứ tự và các dòng directory có thể khác):

```text
C /data
C /data/policy.txt
A /data/note.txt
A /data/counter.txt
C /app
D /app/seed.txt
```

| Ký hiệu `docker diff` | Ý nghĩa | Tệp trong lab | Điều gì đã diễn ra? |
| --- | --- | --- | --- |
| `A` | **Added**: file/directory được thêm | `/data/note.txt`, `/data/counter.txt` | File chưa tồn tại trong image ban đầu, container ghi mới |
| `C` | **Changed**: file/directory đã thay đổi | `/data/policy.txt` | File có trong image nhưng bị container ghi nội dung khác |
| `D` | **Deleted**: file/directory bị xóa khỏi góc nhìn container | `/app/seed.txt` | File image được che như đã xóa trong writable layer |

**Dòng `C /data` hoặc `C /app` không có nghĩa toàn bộ thư mục bị ghi đè.** Việc thêm/xóa tệp con có thể khiến metadata thư mục thay đổi. Tập trung xác minh path đích, không tự động xem mọi `C` là lỗi.

### 9.3. Những gì docker diff không cho biết

`docker diff` là công cụ liệt kê **đường dẫn** bị thêm/thay đổi/xóa so với filesystem image khi tạo container. Nó:

- **Không** in nội dung file hoặc bản diff từng dòng như `git diff`.
- **Không** chứng minh tiến trình nào đã sửa file, vào thời điểm nào, hoặc nội dung thay đổi có hợp lệ.
- **Không** là nguồn dữ liệu đầy đủ của named volumes, bind mounts, tmpfs, external database hay Docker logging-driver logs.
- **Không** chứng minh image gốc đã thay đổi; ngược lại nó mô tả thay đổi trong **container cụ thể**.
- **Không** hiển thị memory heap của process hoặc các stdout lines đã gửi tới logging driver.

Ví dụ, nếu `/data/policy.txt` được process ghi nhiều lần, `docker diff` vẫn chỉ báo đường dẫn đã thay đổi, không lưu lịch sử từng giá trị. Muốn hiểu **nội dung hiện tại**, dùng `docker exec ... cat` hoặc `docker cp` sau khi kiểm tra quyền.

### 9.4. Whiteout: xóa file image không sửa image

Khi thực hiện `rm /app/seed.txt` trong container, file gốc từ image không bị ghi đè hoặc bị xóa khỏi registry/layer dùng chung. Trong các storage backend kiểu overlay/union filesystem, một **whiteout/tombstone** trong lớp ghi có thể khiến file read-only phía dưới **không còn hiện ra khi nhìn từ container này**.

```mermaid
flowchart TD
    VIEW["Filesystem mà container A nhìn thấy"] --> U["Writable layer A"]
    VIEW --> L["Read-only image layers (được chia sẻ)"]
    U --> ADD["/data/note.txt = note-created"]
    U --> CHANGE["/data/policy.txt = container-override"]
    U --> DEL["whiteout: /app/seed.txt bị che"]
    L --> ORIG1["/app/seed.txt = seed-v1"]
    L --> ORIG2["/data/policy.txt = image-default"]
    L --> SCRIPT["/app/worker.sh"]
```

Không cần biết file whiteout vật lý được lưu ở path nào mới dùng được `docker diff`. Docker hỗ trợ nhiều storage drivers/snapshotters (overlay2/overlayfs/containerd image store/rootless v.v.); không được giả định host luôn có `/var/lib/docker/overlay2/.../diff` hoặc thao tác trực tiếp vào thư mục nội bộ daemon.

## 10. Chứng minh image không đổi dù container đã thay file

Đây là phép so sánh quan trọng nhất để loại bỏ nhầm lẫn “sửa container là sửa image”.

### 10.1. Đọc ba file từ container A

```bash
docker exec e2e-layer-demo sh -c \
  'cat /data/policy.txt; cat /data/note.txt; if test -e /app/seed.txt; then echo seed-present; else echo seed-deleted; fi'
```

Kỳ vọng:

```text
container-override
note-created
seed-deleted
```

Container A đang nhìn thấy **writable layer riêng** đè lên image.

### 10.2. Đọc lại chính image qua container B tạm thời

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'cat /data/policy.txt; cat /app/seed.txt; if test -e /data/note.txt; then echo unexpected-note; else echo no-note-in-image; fi'
```

Kỳ vọng:

```text
image-default
seed-v1
no-note-in-image
```

Điều này chứng minh **hai container tạo từ cùng image có writable layer riêng**: B thấy policy gốc, seed gốc và không có note chỉ thuộc A. Nếu chạy lại lệnh `docker run --rm`, một container tạm khác cũng nhận trạng thái image gốc, không dùng writable layer của A/B.

**Câu hỏi tự kiểm tra:** Nếu bạn sửa `seed.txt` *trên host* rồi chạy `docker run` từ **image cũ mà không rebuild**, B có thấy file host vừa sửa không? **Không**, vì `COPY` đã lấy snapshot nội dung file ở lần build trước. Phải build image mới nếu muốn thay file trong image.

### 10.3. So image ID trước/sau chỉnh container

```bash
docker image inspect e2e-layer-demo:lab --format 'image_id={{.Id}}'
docker inspect --type container e2e-layer-demo --format 'image_used={{.Image}}'
```

Hai giá trị vẫn tham chiếu cùng image ID, dù writable layer của A thay đổi. Nếu có cache/build mới gán lại **tag** `e2e-layer-demo:lab` cho image khác, image ID đang được container A tham chiếu không tự thay đổi; đừng suy từ tag hiện tại khi debug container cũ.

## 11. Stop và start: process đổi, writable layer vẫn còn

### 11.1. Stop bằng tín hiệu thay vì xóa container

```bash
docker stop -t 10 e2e-layer-demo
docker container ls -a --filter name=e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} pid={{.State.Pid}}'
docker diff e2e-layer-demo
```

Vì `worker.sh` có signal handler, `docker stop` thường khiến script nhận SIGTERM và kết thúc sạch. Nếu process không dừng sau timeout, Docker có thể gửi tín hiệu buộc dừng. **Exit code có thể khác tùy signal/runtime; không dùng một exit code cố định làm tiêu chí duy nhất**.

Trạng thái container thành `exited`; `.State.Pid` thông thường là 0. **Container ID vẫn còn và `docker diff` vẫn quan sát được những thay đổi của writable layer**, kể cả khi không còn process. `docker exec` không chạy được lúc container dừng.

### 11.2. Start lại **cùng container**

```bash
docker start e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'container_id={{.Id}} status={{.State.Status}} pid_host={{.State.Pid}}'

docker exec e2e-layer-demo sh -c \
  'echo "--- persisted policy ---"; cat /data/policy.txt; echo "--- persisted note ---"; cat /data/note.txt; echo "--- seed still absent? ---"; if test -e /app/seed.txt; then echo present; else echo absent; fi'

docker logs --tail 12 e2e-layer-demo
```

Kỳ vọng policy vẫn là `container-override`, `note.txt` vẫn có `note-created` và seed vẫn bị che như đã xóa. **Container ID không đổi**, nhưng process chính được khởi chạy lại và PID host có thể thay đổi.

**Một chi tiết cố ý của lab:** `counter.txt` **không nhất thiết giữ giá trị bộ đếm ngay trước stop**, vì script bắt đầu với `n=0` và **ghi đè** counter từ lần đầu process mới chạy. Đây là hành vi **ứng dụng ghi lại file**, không chứng minh Docker xóa writable layer khi stop.

### 11.3. Phân biệt restarts và recreate

| Thao tác | Container ID | Writable layer | Tiến trình |
| --- | --- | --- | --- |
| `docker stop` | Giữ | Giữ | Dừng |
| `docker start` | Giữ | Giữ | Tạo lần chạy mới của process chính |
| `docker restart` | Giữ | Giữ | Dừng rồi chạy lại, signal/timeout theo cấu hình |
| `docker rm` | Không còn | **Bị xóa** | Container phải dừng (hoặc force) |
| `docker run` từ cùng image | **ID mới** | **Layer mới**, độc lập | Process mới |
| `docker compose up` khi recreate | Có thể đổi | Layer mới cho container mới | Process mới, mount volumes theo config |

Không dùng `docker restart` để kiểm tra tính bền vững của **dữ liệu nghiệp vụ quan trọng** mà không có backup. Nó kiểm tra lớp ghi tồn tại qua restart, nhưng lớp ghi **không phải giải pháp persistence** khi container bị thay thế.

## 12. Remove/recreate: lúc nào dữ liệu lớp ghi thực sự biến mất?

### 12.1. Ghi nhận bằng chứng trước khi xóa

Trước khi remove container A, đảm bảo không còn thông tin cần điều tra trong layer hoặc logs:

```bash
docker diff e2e-layer-demo
docker logs --tail 15 e2e-layer-demo
docker inspect --type container e2e-layer-demo \
  --format 'id={{.Id}} image_id={{.Image}} mounts={{json .Mounts}}'
```

Trong lab, dữ liệu đều giả và không có volumes. Ở môi trường thật, tuyệt đối không xóa container dừng chỉ vì nó không chạy: writable layer có thể giữ crash dump, log file và cấu hình tạm phục vụ incident analysis. Nếu cần giữ, lấy bản sao đúng phạm vi bằng `docker cp` hoặc backup process được phê duyệt trước khi remove.

### 12.2. Xóa đúng container lab

```bash
# Dừng trước, KHÔNG dùng docker rm -f khi không cần.
docker stop -t 10 e2e-layer-demo
docker rm e2e-layer-demo

docker container ls -a --filter name=e2e-layer-demo
docker image inspect e2e-layer-demo:lab --format '{{.Id}}'
```

Sau `docker rm`:

- Đối tượng container A/ID và writable layer tương ứng **không còn**.
- Không thể `docker start e2e-layer-demo` hay `docker diff e2e-layer-demo` vì container đã bị xóa.
- **Image vẫn tồn tại**, vì `docker rm` không tương đương `docker image rm`.
- Một container tạo sau từ image gốc **không có `/data/note.txt`** và **không nhớ deletion của `seed.txt`**.

### 12.3. Tạo container mới với cùng tên: tên trùng, identity khác

```bash
docker run --rm --network none \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'cat /data/policy.txt; cat /app/seed.txt; if test -e /data/note.txt; then echo unexpected; else echo note-absent; fi'
```

Kỳ vọng:

```text
image-default
seed-v1
note-absent
```

Chạy `docker run --rm` tạo một container mới không giữ lại sau khi script kết thúc. Nếu bạn muốn so container IDs, có thể `docker create --name e2e-layer-demo-v2 ...`, inspect ID rồi `docker rm e2e-layer-demo-v2`; không dùng lại tên thuộc người khác.

**Ranh giới quan trọng:** **Xóa container không xóa mọi thứ mà container từng đụng tới**. Named volumes, bind-mounted host files, external databases/queues, container images và registry artifacts có vòng đời riêng. Đây là lý do phần tiếp theo phải kiểm tra volumes trước khi kết luận “data mất”.

## 13. Disk usage: writable layer, image layers, volume và log không cộng đơn giản

### 13.1. Ba lệnh đo có phạm vi khác nhau

Trước khi remove ở mục 12 (hoặc dùng một container lab mới chưa xóa), có thể chạy:

```bash
docker container ls -a --size --filter name=e2e-layer-demo

docker inspect --size --type container e2e-layer-demo \
  --format 'rw_bytes={{.SizeRw}} rootfs_bytes={{.SizeRootFs}}'

docker system df -v
```

| Chỉ số | Ý nghĩa chính | Hạn chế |
| --- | --- | --- |
| `docker ps --size`: `SIZE` | Dung lượng tương đối của **writable layer** container | Không tính đầy đủ volumes/logs/metadata ngoài layer |
| `docker ps --size`: `virtual` | Dung lượng image read-only layers + writable layer về mặt logic | Shared image layers được tính lại ở từng container khi cộng tay |
| `docker inspect --size`: `SizeRw` | Dung lượng files đã tạo/thay đổi so với image | Không phải dung lượng data ở mounted volume |
| `docker inspect --size`: `SizeRootFs` | Tổng dung lượng filesystem container theo cách Docker hạch toán | Không phản ánh trực tiếp tổng disk host thực dùng |
| `docker system df -v` | Phân loại images, containers, local volumes, build cache | Không phải snapshot giao dịch, tùy image store/driver |
| `docker stats --no-stream` | CPU/memory/net/block I/O/PIDs **tại runtime** | Memory usage **không phải disk footprint** |

Lưu ý: sau mục 12, `e2e-layer-demo` không còn; các lệnh `inspect --size` ở trên được trình bày để bạn thử **trước khi xóa** hoặc khi đã tạo lại container lab để quan sát. Không xem một lỗi `No such object` sau remove là lỗi Docker storage.

### 13.2. Vì sao xóa một tệp image không chắc giảm disk usage?

Nếu một file có mặt trong **read-only image layer**, việc `rm` file đó ở writable layer thường tạo metadata che file, không xóa bytes trong base image layer. Trường hợp này **không làm image nhỏ đi**. Muốn image nhỏ hơn, phải thiết kế Dockerfile/build stages loại file không cần **trước khi publish final image**, hoặc xây lại artifact đúng cách.

Tương tự, nếu ứng dụng ghi đè một file lớn đã có trong image, copy-on-write ở storage backend có thể cần copy-up dữ liệu vào layer riêng, làm writable layer lớn hơn dù người dùng chỉ sửa vài bytes. Đây là lý do không dùng container layer như nơi lưu database hoạt động liên tục hoặc các tập dữ liệu có write volume lớn.

### 13.3. Tại sao disk host không bằng tổng virtual sizes?

```text
Image A, size lý thuyết: 20 MB
Container 1 RW:          2 MB
Container 2 RW:          3 MB

Hai containers chia sẻ cùng 20 MB read-only image layers:
Dung lượng liên quan đến layers có thể xấp xỉ 20 + 2 + 3 = 25 MB,
KHÔNG phải (20 + 2) + (20 + 3) = 45 MB.
```

Các con số là **ví dụ khái niệm**, không phải đo trên hệ thống thật. Docker còn lưu logs, metadata, build cache, volume files, copy-on-write filesystem overhead và dữ liệu do logging driver quản lý. Docker Desktop dùng disk image/VM nên thay đổi dung lượng nhìn thấy trên host có thể khác dung lượng daemon báo.

### 13.4. Có cần nhìn thẳng UpperDir trên host?

Một số Docker Engine Linux với storage driver tương ứng trả dữ liệu trong `.GraphDriver.Data` (ví dụ `UpperDir`, `MergedDir`). Lệnh đọc-only có thể dùng để **nhận diện backend**:

```bash
docker info --format 'StorageDriver={{.Driver}}'

# Metadata phụ thuộc driver, có thể không có UpperDir/MergedDir.
docker inspect --type container e2e-layer-demo \
  --format '{{json .GraphDriver}}'
```

**Không giả định chắc có UpperDir.** Docker Desktop, rootless, containerd snapshotter và driver khác có cấu trúc lưu trữ không giống nhau. **Tuyệt đối không dùng `rm`, `mv`, `chmod`, `chown` hoặc chỉnh sửa thủ công vào đường dẫn Docker root/storage driver**, vì có thể gây hỏng toàn bộ image/container metadata hoặc mất dữ liệu. Mục đích bài học là dùng Docker API/CLI, không phá lớp lưu trữ bên dưới.

## 14. Named volume: dữ liệu sống ngoài writable layer

**Bài mở rộng có quyền ghi:** Chỉ thực hiện trên Docker Engine lab, sau khi đã chắc chắn tên `e2e-layer-demo-data` chưa thuộc người khác. Bài này không cần database và không dùng `docker volume prune`.

### 14.1. Tạo một named volume riêng

```bash
docker volume create \
  --label edu.example.lab=rw-observe \
  e2e-layer-demo-data

docker volume inspect e2e-layer-demo-data
```

Khác với writable layer của container, **named volume** có tên/ID và vòng đời riêng; nó không biến mất chỉ vì một container đã từng dùng nó bị xóa. Tại đây volume vẫn rỗng vì chưa attach, trừ khi đó là tài nguyên có trước (trường hợp này **phải dừng và xác minh owner**).

### 14.2. Gắn volume vào /data vốn đã có policy.txt trong image

```bash
# Chỉ trên volume mới riêng của lab. Lần đầu mount, nội dung /data
# từ image có thể được copy vào empty volume theo cơ chế mặc định.
docker run -d \
  --name e2e-layer-volume-lab \
  --network none \
  --mount type=volume,source=e2e-layer-demo-data,target=/data \
  --label edu.example.lab=rw-observe \
  e2e-layer-demo:lab

docker inspect --type container e2e-layer-volume-lab \
  --format '{{json .Mounts}}'

docker exec e2e-layer-volume-lab sh -c \
  'cat /data/policy.txt; printf "volume-note\n" > /data/keep.txt; cat /data/keep.txt'

docker diff e2e-layer-volume-lab
```

Theo Docker Docs, khi một **volume rỗng** được mount vào một thư mục container **đã chứa file**, Docker **mặc định copy những file đó vào volume lúc khởi tạo**. Vì `/data` trong image đã có `policy.txt` với quyền UID 10001, volume mới thông thường được khởi tạo với những file/permissions tương ứng, và user 10001 có thể ghi `keep.txt`. Với volume driver hoặc policy quyền đặc biệt, cần inspect ownership/permissions; **không mở toàn bộ quyền kiểu chmod 777 để vượt lỗi**.

**Điểm quan sát:** `docker diff e2e-layer-volume-lab` **không phải bản liệt kê file đã thay đổi trong volume**. File `/data/keep.txt` đang thuộc volume mount, không thuộc writable layer như `/data/note.txt` ở container A trước đó. Docker có thể hiển thị metadata của mountpoint hoặc thay đổi runtime khác, nhưng không dùng `docker diff` làm backup/listing nội dung volume.

### 14.3. Remove container nhưng vẫn đọc được dữ liệu volume

```bash
docker stop -t 10 e2e-layer-volume-lab
docker rm e2e-layer-volume-lab

# Một container mới khác gắn cùng named volume.
docker run --rm --network none \
  --mount type=volume,source=e2e-layer-demo-data,target=/data \
  --entrypoint sh e2e-layer-demo:lab \
  -c 'echo "persisted:"; cat /data/keep.txt; echo "copied policy:"; cat /data/policy.txt'
```

Kỳ vọng `/data/keep.txt` vẫn chứa `volume-note`, mặc dù container có tên `e2e-layer-volume-lab` đã bị xóa. Container mới dùng **writable layer riêng**, nhưng mount **cùng volume có tên** nên đọc được dữ liệu được tạo trước đó.

**Nếu sau này bạn build image v2 với `/data/policy.txt` khác mà mount chính volume cũ vào /data**, file trong volume có thể **che nội dung image mới** tại đích mount. Điều này là một nguyên nhân phổ biến của hiện tượng “image mới rồi nhưng file runtime vẫn cũ”.

### 14.4. Dọn volume đúng tên sau khi xác nhận dữ liệu không cần

```bash
docker volume inspect e2e-layer-demo-data

# CHỈ nếu đây là volume do bạn vừa tạo trong lab và không còn container tham chiếu:
docker volume rm e2e-layer-demo-data
```

**Không có `--rm` trên container nào tự xóa named volume này.** Việc gỡ named volume là thao tác riêng, có thể mất dữ liệu không phục hồi nếu không backup. Không áp dụng `volume rm` cho bất kỳ volume nào không rõ owner/retention.

### 14.5. Tình huống khác: anonymous volume, bind mount và tmpfs

| Storage | Nguồn dữ liệu | Gắn với vòng đời container như thế nào? | Trong `docker diff`? |
| --- | --- | --- | --- |
| Writable layer | Filesystem riêng trên image layers | Bị remove cùng container | **Có**, ở mức thay đổi path |
| Named volume | Docker-managed volume được đặt tên | Còn sau container remove, trừ khi bị xóa riêng | **Không dùng diff để xem nội dung volume** |
| Anonymous volume | Docker-managed volume có tên ngẫu nhiên | Tồn tại độc lập; `--rm` có thể dọn anonymous volumes gắn với container | Không dùng diff để xem payload |
| Bind mount | Đường dẫn trên **daemon host** | Host files còn sau container remove | Không dùng diff để xem payload |
| tmpfs | Memory-backed mount | Thường mất nội dung khi container ngừng/được gỡ | Không dùng diff để xem payload |

Với volume gắn vào path đã có dữ liệu image, **mount che nội dung image tại destination**. Trường hợp **volume rỗng** có thể được Docker copy file gốc từ image lần đầu; nếu muốn tránh copy-up, `volume-nocopy` là lựa chọn phù hợp khi tạo mount. Hai hiện tượng **che nội dung** và **copy dữ liệu khởi tạo** không mâu thuẫn: chúng xảy ra ở thời điểm/điều kiện khác nhau.

## 15. Thu thập bằng chứng, docker cp và vì sao không dùng commit thay cho Dockerfile

### 15.1. Cần giữ file trước khi xóa container?

Nếu `/data/note.txt` trong container A cần được giữ để điều tra, có thể dùng `docker cp` **trước bước `docker rm` ở mục 12**:

```bash
# Ví dụ CÚ PHÁP: chỉ chạy khi container e2e-layer-demo còn tồn tại
# và /data/note.txt đã được tạo ở mục 9.
docker cp e2e-layer-demo:/data/note.txt ./note-from-container.txt

# Đây là bản sao trong thư mục lab trên host.
cat ./note-from-container.txt
```

`docker cp` không phụ thuộc container đang running; container dừng nhưng chưa bị xóa vẫn có thể cung cấp file. Việc copy file làm thay đổi **thư mục đích trên host**, không đổi image, và không giải quyết bài toán backup database đang ghi liên tục (cần snapshot/backup nhất quán).

Nếu file không còn vì container đã bị remove, **không có cơ chế `docker cp` để khôi phục tự động** từ writable layer đã xóa. Không thử sửa Docker storage directory để lấy file bằng quyền root khi chưa có runbook forensic được duyệt.

### 15.2. docker commit có thể đóng băng thay đổi, nhưng không phải cách build chuẩn

```text
# CHỈ MINH HỌA, không cần chạy trong lab chính.
docker commit e2e-layer-demo e2e-layer-demo:debug-snapshot
```

Nếu gọi trước khi remove container A, `docker commit` có thể tạo một **image mới** dựa trên các thay đổi trong filesystem/config của container; đây là thao tác debug/snapshot có chủ đích. Nhưng:

- Không thay thế được Dockerfile và CI build reproducibility (lịch sử chỉnh tay có thể không được review).
- Có thể vô tình ghi secrets hoặc file debug nhạy cảm vào image mới.
- Theo Docker Docs, **không bao gồm dữ liệu trong mounted volumes**.
- Image tạo từ commit thường thiếu tính minh bạch về source revision, test results, signing/provenance và vulnerability policy.
- Không chuyển memory process/active network sessions thành trạng thái có thể khôi phục.

Muốn image phát hành mới, **sửa `seed.txt`/`worker.sh`/Dockerfile trên host, review, build lại, chạy tests và publish theo digest đã duyệt**. Đừng điều hành production bằng cách SSH vào container, chỉnh file rồi `docker commit` thành “bản mới”.

### 15.3. docker export và docker save khác nhau

| Lệnh | Nó đóng gói | Điều bị bỏ qua hoặc dễ nhầm |
| --- | --- | --- |
| `docker export CONTAINER` | Một snapshot tar của **merged container filesystem** | Không giữ nguyên lịch sử image layers; **không export nội dung volumes** |
| `docker save IMAGE` | Archive image với layers và metadata/tag theo định dạng Docker | Không chứa writable layer của một container cụ thể |
| `docker cp CONTAINER:/path HOST` | Một file/folder chọn lọc giữa container và host | Không phải full backup nhất quán khi app đang ghi |
| `docker commit CONTAINER TAG` | Image mới từ thay đổi của container | Không gồm volumes; khó quản lý reproducibility |
| Backup volume/database chính thức | Dữ liệu persistent theo engine/storage/app | Cần quy trình nhất quán, kiểm tra restore |

**Đừng dùng một bản `docker save` của image để khẳng định đã backup dữ liệu phát sinh trong container.** Tương tự, một bản `docker export` thường không chứa dữ liệu từ mounted volume. Hai khái niệm “image artifact” và “application data backup” phải được quản lý tách biệt.

### 15.4. Lưu evidence theo cách dễ kiểm toán

Khi làm troubleshooting trên hệ thống có giá trị, một phiếu bằng chứng tối thiểu gồm:

| Thông tin | Ví dụ cần ghi |
| --- | --- |
| Docker context/daemon | Máy local, VM, remote Engine, Docker version |
| Container ID/name | ID đầy đủ và nhãn owner/project |
| Image ID/digest | `.Image` của container + image/registry identity |
| Lifecycle | Created/StartedAt/FinishedAt, ExitCode, restart count |
| Processes | `top`, PID namespace, command, container stats |
| Filesystem | `docker diff` với paths A/C/D được phân loại |
| Mounts | `.Mounts` với volumes/binds và owner |
| Logs | Relevant stdout/stderr lines đã lọc secrets |
| Data retention | File nào cần `docker cp` / volume backup / external backup |
| Cleanup approval | Ai xác nhận được phép xóa container/image/volume |

Chỉ lưu những trường đủ cho mục đích điều tra. `docker inspect` toàn bộ có thể chứa env variables và đường dẫn nội bộ; không công khai raw output hoặc credentials.

## 16. Cách tư duy khi debug một image/container trong môi trường thật

### 16.1. Thứ tự quan sát ít tác động

```mermaid
flowchart TD
    A["Có triệu chứng lỗi trong container"] --> B["docker context show<br/>xác nhận đúng daemon"]
    B --> C["docker ps -a / inspect<br/>đúng container ID và image ID"]
    C --> D{"Container đang running?"}
    D -->|"Có"| E["docker logs/top/stats<br/>+ inspect Mounts"]
    D -->|"Không"| F["docker logs + inspect exit<br/>+ docker diff (nếu còn)"]
    E --> G["docker diff và file checks<br/>trong quyền được cấp"]
    F --> G
    G --> H{"Dữ liệu nằm ở đâu?"}
    H -->|"Image"| I["Rebuild đúng Dockerfile<br/>và kiểm tra image ID"]
    H -->|"Writable layer"| J["Backup/retention trước remove"]
    H -->|"Volume/bind"| K["Kiểm tra owner, mounts,<br/>backup và permissions"]
    H -->|"Logs/process"| L["Phân tích exit/signal/logging"]
    I --> M["Chỉ thay đổi sau approval"]
    J --> M
    K --> M
    L --> M
```

Ưu tiên lệnh đọc-only trước: `ps`, `image inspect`, `container inspect`, `logs`, `top`, `stats --no-stream` và `diff`. Chỉ sau khi xác định phạm vi mới dùng `exec` để xem file hoặc thao tác có kiểm soát. **Một lệnh đọc `exec cat` có thể ít tác động, nhưng `exec rm`/redirection có thể ghi phá dữ liệu**, nên phải phân biệt.

### 16.2. Các câu hỏi về process khi container thoát bất ngờ

1. `docker inspect .State.ExitCode` là gì? Container thoát vì app kết thúc bình thường, signal hay lỗi runtime?
2. `.State.OOMKilled` có phản ánh OOM không? Có thay đổi memory limit hoặc workload?
3. `docker logs` cuối vòng đời có gì? Logging driver còn giữ logs không?
4. `CMD` và `ENTRYPOINT` của image thực tế là gì? Có bị `docker run`/Compose override không?
5. Process chính có thoát trong khi process con vẫn chạy theo background? Container thường dừng khi process chính kết thúc.
6. `docker top` chỉ hoạt động với running container; có đủ metrics/logs để phân tích sau khi exit không?
7. Writable layer/logs có chứa bằng chứng cần giữ trước recreate không?

Một container có thể được tạo đúng image nhưng chạy sai process nếu `command`/`entrypoint` bị override. **Image correctness** và **runtime configuration correctness** là hai điều kiện riêng.

### 16.3. Khi nào dùng read-only rootfs, volume và tmpfs?

| Loại dữ liệu của ứng dụng | Lưu ở đâu thường hợp lý? | Lý do |
| --- | --- | --- |
| Binary, mã nguồn runtime, config mặc định không nhạy cảm | Image read-only layers | Phiên bản và provenance có thể kiểm soát |
| Cache tạm không cần giữ qua restart, không nhạy cảm | tmpfs hoặc external cache theo yêu cầu | Không cần commit vào writable layer |
| Database, uploads, user data | Named volume hoặc storage service được backup/HA | Vòng đời tách khỏi container |
| Secrets | Secret manager/secret mount, không `COPY` vào image | Giới hạn phơi bày và hỗ trợ rotation |
| Stdout/stderr | Logging driver/centralized logging có retention | Quan sát và audit tách khỏi container layer |
| Runtime scratch tạm có thể bỏ | Writable layer hoặc tmpfs có giới hạn | Phải chấp nhận mất khi recreate |
| Crash dumps/diagnostics | Storage/evidence path có retention và quyền hạn | Tránh mất khi container bị xóa |

**Hạn chế của `--read-only`:** nếu ứng dụng thực sự cần ghi file, phải khai báo writable mounts ở đúng paths (tmpfs/volume), không bật read-only rồi chữa bằng `--privileged`. Ví dụ lab cố ý để rootfs writable; production có yêu cầu khác.

## 17. Troubleshooting: các kết quả sai thường gặp và cách diễn giải

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| `docker build` thành công, `docker ps` không có app | Build không start container | `docker ps -a`; dùng `create/start` hoặc `run` đúng image |
| `docker exec` báo container not running | Container `created` hoặc `exited` | `docker inspect .State.Status` |
| File có trong image nhưng `docker diff` báo `D` | File bị xóa trong writable layer container | Dùng container mới từ image để đối chiếu |
| `docker diff` báo `C /data` | Metadata thư mục thay đổi do file con | Đọc các path file cụ thể, không suy tất cả data bị thay |
| `docker logs` có tick nhưng `docker diff` không có log file | stdout thuộc logging driver, không phải file ứng dụng trong layer | So `docker logs` với `docker exec cat /data/counter.txt` |
| `docker top` có PID khác `docker exec ps` | Host PID namespace khác container PID namespace | `docker inspect .State.Pid`, chú ý Docker Desktop VM |
| `docker stats` MEM cao, `docker ps --size` thấp | Memory usage khác disk layer size | Đọc hai metric với đơn vị/ý nghĩa riêng |
| `docker stop` rồi `start`, counter trở về 1 | Script đặt biến `n=0` và ghi đè file khi process mới chạy | Kiểm tra note/policy/seed để xác minh layer vẫn còn |
| Container đã `rm` nhưng image vẫn còn | Container lifecycle không xóa image | `docker image inspect` |
| Tạo container mới, note.txt không còn | Writable layer cũ đã bị xóa cùng container A | `docker run --rm` từ image gốc |
| Mount volume vào /data, policy file tưởng đổi | Dữ liệu volume che file image, hoặc copy-up lúc mount đầu | `docker inspect .Mounts`, volume owner/contents |
| `docker diff` không thấy volume-note.txt | Nội dung volume nằm ngoài writable layer | Inspect mounts và đọc file trong volume được cấp quyền |
| `docker volume rm` báo in use | Vẫn có container tham chiếu volume, kể cả container đã dừng | `docker ps -a`, inspect mounts trước khi gỡ |
| `docker run --rm` không giữ container để inspect sau | `--rm` tự xóa container khi exit | Chạy container giữ lại nếu cần forensic/đọc history |
| `docker image inspect` ra ID không bằng registry digest | Image config ID khác manifest/index digest | Kiểm tra đúng cấp hash và platform |
| `docker image history` không có mỗi dòng là một file layer | Metadata instructions/cache/history khác filesystem DiffIDs | So với `.RootFS.Layers` |
| `docker ps --size` cho số lớn bất thường | Writable edits, copy-up, filesystem backend; logs/volumes có số đo riêng | `docker diff`, size inspect, storage assessment |
| User 10001 không xóa/ghi file trong container | Ownership/mode hoặc mount ownership không phù hợp | `docker exec id`, `ls -l`, không chmod 777 |
| Build lỗi `COPY seed.txt` | Sai build context/`.dockerignore` hoặc file chưa tạo | Kiểm tra đường dẫn source, chạy từ thư mục lab |
| Container tắt ngay sau create/start | CMD/script lỗi, thiếu execute bit, process chính exit | `docker ps -a`, `docker logs`, `inspect .State.ExitCode` |
| Lab dùng remote Docker Engine, bind mount host path lỗi | Path mount được resolve trên **daemon host** | `docker context show`, dùng lab không bind nếu không chắc |

### 17.1. Những thao tác dễ phá bằng chứng

- `docker rm -f` ngay khi container crash có thể xóa writable layer và mất khả năng đọc logs qua Engine.
- `docker system prune -a --volumes -f` dọn nhiều resource trên toàn daemon, không chỉ image/container lab đang chọn.
- `docker commit` của container chứa secrets có thể đẩy dữ liệu nhạy cảm vào image mới.
- `docker cp` một directory chứa dữ liệu thật có thể làm lộ bí mật trên workstation của người vận hành.
- `chmod -R 777 /data` để “sửa quyền” làm tăng rủi ro và che root cause.
- Chỉnh trực tiếp file storage backend/UpperDir bằng host root có thể làm hỏng metadata.
- `docker run --privileged -v /:/host` không phải cách học Docker an toàn; hoàn toàn không cần thiết cho mục tiêu bài.

**Nguyên tắc:** thu evidence trước, xác nhận owner, phân loại image/container/volume/process, chọn thao tác nhỏ nhất rồi verify sau thay đổi.

## 18. Phiếu thực hành end-to-end: ghi bằng chứng, không chỉ chạy lệnh

Đây là mẫu để học viên tự điền khi thực hành. Các giá trị minh họa trong dấu ngoặc vuông cần được thay bằng kết quả **máy lab thực tế**:

| Mốc | Lệnh hoặc thao tác | Cần ghi và kết luận |
| --- | --- | --- |
| M0 | `docker context show` | [context], [daemon], xác nhận đúng lab |
| M1 | `docker build` | [image tag], [image ID], [build success] |
| M2 | `docker image history/inspect` | [layers], [CMD], [USER], [WORKDIR] |
| M3 | `docker create` | [container ID], State=created, PID=0/chưa chạy |
| M4 | `docker start` | State=running, PID chính xuất hiện |
| M5 | `docker top`, `docker exec ps` | [host PID], [container PID 1], process con |
| M6 | `docker logs`, `docker stats` | [stdout ticks], [CPU/MEM], giải thích khác disk |
| M7 | `docker diff` trước sửa | Có `A /data/counter.txt` và directory metadata |
| M8 | `docker exec` tạo/sửa/xóa file | `A note.txt`, `C policy.txt`, `D seed.txt` |
| M9 | Container B `docker run --rm` | Vẫn `seed-v1`, `image-default`, không có note của A |
| M10 | `docker stop/start` | Container ID và note/policy vẫn tồn tại; process lại từ đầu |
| M11 | `docker inspect --size` | [SizeRw/SizeRootFs], không cộng nhầm logs/volume |
| M12 | `docker rm` | Container/lớp ghi A mất; image ID còn |
| M13 | Named volume lab | Data trong volume còn sau khi container khác bị xóa |
| M14 | Cleanup đúng tên | Không còn container/volume lab; image chỉ xóa nếu đã xác minh owner |

### 18.1. Phân loại bằng chứng theo tính bền vững

| Câu hỏi | Câu trả lời người học phải chứng minh |
| --- | --- |
| Điều gì được **build một lần**? | Files/config trong image layers |
| Điều gì được **tạo mỗi container**? | Container ID, runtime config, writable layer |
| Điều gì có thể **không tồn tại khi container dừng**? | Process chính và process con |
| Điều gì **vẫn còn sau stop/start**? | Writable layer của chính container nếu không bị app ghi đè |
| Điều gì **mất khi rm**? | Container metadata và writable layer riêng |
| Điều gì **không mất chỉ vì rm container**? | Image và named volume vẫn còn nếu không bị xóa riêng |
| Docker diff thể hiện gì? | Paths A/C/D trong container filesystem, không phải toàn bộ history |
| docker logs thể hiện gì? | Stdout/stderr theo logging driver, không đồng nhất file data trong layer |

### 18.2. Rubric chấm kết quả

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phạm vi an toàn** | Kiểm tra context và tên owner; không động tới host/volumes người khác |
| **Image identity** | Chỉ đúng image ID, cấu hình, layers/history và phân biệt với container ID |
| **Lifecycle** | Giải thích created/running/exited và PID/process chính |
| **Filesystem diff** | Tạo và giải thích chính xác A, C, D trên ba file lab |
| **Isolation** | Chứng minh container B từ cùng image không thấy ghi/xóa của A |
| **Persistence** | Chứng minh writable layer giữ qua stop/start nhưng mất khi rm; volume giữ ngoài vòng đời container |
| **Metrics** | Không nhầm MEM, SizeRw, virtual image size, volume data và logs |
| **Troubleshooting** | Có evidence trước cleanup, hiểu quyền/mount/storage driver |
| **Cleanup** | Xóa đúng tài nguyên lab đã tự tạo, không chạy prune toàn daemon |

Một bài thực hành được xem là hoàn thành khi người học **trả lời bằng bằng chứng và giải thích cơ chế**, không phải khi đã thấy nhiều dòng log hoặc đã xóa được nhiều MB.

## 19. Bài tập nâng cao và câu hỏi tự đánh giá

### 19.1. Bài tập thao tác có kiểm soát

1. Tạo ba file của mục 4; trước khi build, dự đoán `/data/policy.txt`, `/app/seed.txt` và `/data/counter.txt` có tồn tại hay không trong image.
2. Build image; dùng `docker image inspect` giải thích sự khác biệt giữa image ID, tag và `.RootFS.Layers`.
3. Dùng `docker create` rồi đọc trạng thái `created`; giải thích vì sao chưa thấy worker process.
4. `docker start`, quan sát `docker top` và `docker exec ... ps`; giải thích PID 1 so với host PID.
5. Quan sát `docker logs` và `/data/counter.txt`; nêu sự khác nhau giữa stdout logging và ghi file.
6. Dùng `docker diff` trước sửa. Phân tích nguyên nhân của `A /data/counter.txt` và các dòng `C` dành cho thư mục.
7. Trong đúng container lab, sửa `policy.txt`, thêm `note.txt`, xóa `seed.txt`. Ghi ảnh chụp output A/C/D hoặc bản copy đã che thông tin nhạy cảm.
8. Tạo one-off container khác từ cùng image và chứng minh file `seed-v1` vẫn tồn tại, policy vẫn là `image-default`.
9. Stop và start lại A. Kiểm tra container ID, host PID, `note.txt` và counter. Vì sao counter có thể về 1 dù note vẫn còn?
10. Trước remove, so `docker ps --size`, `docker inspect --size` và `docker system df -v`. Vì sao không thể tính tổng disk host bằng tổng virtual sizes?
11. Remove A và kiểm tra image còn. Nếu tạo container mới cùng tên, ID và file state có giống A cũ không?
12. Tạo named volume lab riêng và mount vào `/data`; giải thích default copy-up và sự khác nhau với `volume-nocopy`.
13. Xóa container sử dụng volume, tạo một one-off container khác để chứng minh `keep.txt` vẫn được lưu ở named volume.
14. Dùng `docker inspect .Mounts` để phân biệt bind mount, named volume và dữ liệu lớp ghi.
15. Nếu chạy lại `docker build` sau khi sửa `seed.txt` trên host, dự đoán image ID mới và tác động tới container A **đã được tạo trước đó**.
16. Thiết kế Dockerfile production với read-only rootfs, volume cho dữ liệu bền vững và tmpfs cho file tạm; giải thích vì sao lab không bật `--read-only`.
17. Nêu kịch bản cần `docker cp` file forensic trước `docker rm`, và vì sao `docker commit` không phải cách sao lưu database.
18. Vẽ sơ đồ image shared layers + container A/B independent writable layers + volume để giải thích cho một người mới học Docker.

### 19.2. Câu hỏi suy luận

1. `docker build` có làm process `CMD` của image chạy vĩnh viễn không?
2. `docker run` và `docker start` khác nhau ở việc tạo container ID thế nào?
3. Image ID, container ID và process PID có thể giống nhau không? Vì sao không nên đồng nhất?
4. Vì sao `docker create` có container metadata nhưng chưa có process đang chạy?
5. Một container đã dừng có còn writable layer không?
6. Tại sao `docker logs` có thể chứa dữ liệu mà `docker diff` không ghi nhận?
7. `docker top` khác `docker exec ps` ở góc nhìn namespace nào?
8. `docker stats` memory usage có phải kích thước filesystem của container không?
9. Ba ký hiệu `A`, `C`, `D` trong `docker diff` lần lượt là gì?
10. Tại sao `rm /app/seed.txt` trong container không xóa file khỏi image dùng chung?
11. Một file đã tồn tại ở image bị sửa một byte trong container có thể tăng disk usage nhiều hơn một byte vì sao?
12. Sau `docker stop` rồi `docker start`, tại sao file trong layer giữ nhưng biến `n` của shell không giữ?
13. Vì sao hai containers dùng cùng image vẫn không chia sẻ writable layer?
14. Vì sao `docker rm` làm note file mất nhưng `docker image inspect` vẫn được?
15. `docker container ls -a --size` và `docker system df -v` có đo cùng một loại dung lượng không?
16. Khi mount named volume vào `/data` có `policy.txt` sẵn, điều gì có thể xảy ra lần đầu và những lần tiếp theo?
17. Vì sao `docker diff` không thay thế backup volume và không đủ để xác minh contents?
18. Nếu `docker image ls --digests` báo `<none>` cho image local, điều đó có chứng minh image không hợp lệ không?
19. `docker commit` có đóng gói dữ liệu trong mounted volume không?
20. `docker save` image có chứa các file bạn tạo riêng trong container writable layer không?
21. Docker Desktop dùng Linux VM ảnh hưởng cách diễn giải `.State.Pid` trên host thế nào?
22. Khi cần xử lý sự cố production, vì sao không được chạy `docker system prune -a --volumes -f` để lấy lại disk trước khi kiểm tra?

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Bảng đối chiếu cuối cùng

| Thứ cần nhớ | Lệnh chứng minh | Kết luận đúng |
| --- | --- | --- |
| Image có file gốc, config và read-only layers | `docker image inspect/history` | Build image **không** chạy worker CMD |
| Container là instance riêng của image | `docker create` + `docker inspect` | Container ID **khác** image ID |
| Tiến trình chỉ chạy khi container start | `docker start/top/exec ps` | PID host khác PID namespace bên trong |
| Logs không đồng nhất file trong writable layer | `docker logs` và `docker exec cat` | Docker logging driver và app filesystem riêng |
| File A/C/D theo layer | `docker diff` | Image không bị đổi khi container sửa file |
| Restart giữ writable layer của cùng container | `stop` → `start` | Process bắt đầu lại nhưng note/policy vẫn còn |
| Remove bỏ writable layer | `docker rm` rồi `docker run` mới | Container mới thấy trạng thái image gốc |
| Volume giữ data ngoài container layer | `docker volume inspect` và mount lại | Data vẫn còn khi container cũ bị remove |
| Memory, disk và log là các con số khác nhau | `stats`, `ps --size`, `inspect --size` | Không cộng virtual sizes như dung lượng disk thực |
| Tất cả thao tác phải đúng scope | `docker context show`, owner labels | Không prune/xóa dữ liệu không thuộc lab |

**Kết luận:** Một image Docker là **mẫu có lớp filesystem chỉ đọc và metadata**; mỗi container là **một runtime object độc lập** với process, cấu hình và writable layer riêng. `docker diff` cho biết các paths được thêm/sửa/xóa trên lớp đó; `docker logs` cho thấy stdout/stderr của tiến trình; `docker top` và `docker stats` cho góc nhìn thực thi/tài nguyên. Stop/start **không xóa lớp ghi**, nhưng remove container thì có, còn **named volume** tồn tại theo vòng đời riêng. Hiểu đúng bốn lớp này giúp tránh lỗi “container là image”, “restart là mất data” và “xóa file trong container đã làm image nhỏ lại”.

### 20.2. Tài liệu Docker chính thức

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable container layer và lựa chọn volumes, bind mounts, tmpfs.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): image layers, writable layer, copy-on-write và tính toán size/virtual size.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, vòng đời, copy-up khi mount volume rỗng, che dữ liệu khi mount.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `RUN`, `COPY`, `USER`, `CMD`, `WORKDIR`.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): inspect lịch sử các image layers/build instructions.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image ID, metadata, config và RootFS layers.
- [Docker CLI — docker container create](https://docs.docker.com/reference/cli/docker/container/create/): tạo container chưa start.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): create + start, `--rm`, mounts và giới hạn tài nguyên.
- [Docker CLI — docker container start](https://docs.docker.com/reference/cli/docker/container/start/): start container đã tạo hoặc đã dừng mà giữ state.
- [Docker CLI — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): `ps -a`, trạng thái và `--size`.
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): `State.Pid`, `Mounts`, `--size` và metadata từ Engine.
- [Docker CLI — docker container top](https://docs.docker.com/reference/cli/docker/container/top/): tiến trình của container.
- [Docker CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): chạy một process bổ sung trong container đang hoạt động.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): truy xuất log stdout/stderr của container theo logging backend.
- [Docker CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, I/O và PID counts.
- [Docker CLI — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): liệt kê paths A/C/D đã thêm, sửa, xóa từ khi container tạo.
- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): sao chép file ra/vào một container.
- [Docker CLI — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): snapshot changes vào image, không bao gồm mounted volumes.
- [Docker CLI — docker container export](https://docs.docker.com/reference/cli/docker/container/export/): export merged container filesystem; phân biệt volumes và image history.
- [Docker CLI — docker image save](https://docs.docker.com/reference/cli/docker/image/save/): lưu image layers/metadata, không lưu container writable layer.
- [Docker CLI — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê dung lượng images, containers, volumes và build cache.
