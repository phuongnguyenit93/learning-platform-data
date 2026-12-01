# Vì sao dữ liệu trong lớp ghi có thể mất khi xóa container

Một ứng dụng ghi thành công `/app/data/orders.db` trong container, sau đó Docker báo tiến trình chạy bình thường. Nhưng khi đội vận hành xóa container cũ và tạo container mới từ cùng image, database lại trống. Đây không nhất thiết là lỗi của Docker hay của ứng dụng: **dữ liệu được ghi vào lớp filesystem riêng của container có vòng đời gắn với chính container đó**. Khi container bị xóa, lớp ghi của nó thường bị xóa theo. Image không tự trở thành nơi lưu dữ liệu bền vững chỉ vì tiến trình đã ghi file thành công.

Bài học thuộc chương **Dữ liệu bền vững** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu vòng đời filesystem giúp sử dụng đúng Docker Engine, image/layer, Dockerfile, BuildKit và Compose; đồng thời thiết kế lưu trữ, kiểm soát tài nguyên, bảo mật dữ liệu, sao lưu và khắc phục lỗi triển khai. Trọng tâm là trả lời chính xác **file được ghi vào đâu, sống cùng đối tượng nào và còn tồn tại sau thao tác nào**, trước khi chọn volume, bind mount hoặc dịch vụ lưu trữ bên ngoài.

## 1. Ba thành phần thường bị nhầm: image, container và dữ liệu

Docker image là một artifact được tạo từ Dockerfile hoặc nguồn build khác. Trong mô hình image thông dụng, filesystem của image được biểu diễn bằng các **lớp nội dung bất biến**. Khi Docker Engine tạo một container, nó cung cấp cho tiến trình một **góc nhìn filesystem hợp nhất**: các lớp image dùng để đọc, cùng với một vùng thay đổi có thể ghi dành riêng cho container.

```mermaid
flowchart TB
    IMG["Image: các filesystem layer bất biến"] --> A["Container A"]
    IMG --> B["Container B"]
    A --> WA["Lớp ghi riêng của A"]
    B --> WB["Lớp ghi riêng của B"]
    VA["Named volume: dữ liệu có vòng đời riêng"] -. "Gắn tại /data" .-> A
    VA -. "Có thể gắn khi tạo B" .-> B
```

Hai container tạo từ cùng một image **không dùng chung lớp ghi**. Nếu container A tạo file `/tmp/a.txt` trong lớp ghi của A, container B không tự nhìn thấy file đó. Ngược lại, nếu hai container được gắn vào **cùng một volume** tại đường dẫn phù hợp, chúng có thể nhìn thấy dữ liệu của volume theo quyền truy cập và cơ chế đồng bộ của ứng dụng.

### Cấu trúc đơn giản khi container chạy

```text
Filesystem image ban đầu (read-only)
├── Layer nền: thư viện, chương trình
├── Layer ứng dụng: binary, source, assets
└── Layer cấu hình filesystem
           │
           ▼
Container writable layer (riêng cho một container)
├── File mới do tiến trình tạo
├── Phiên bản mới của file bị sửa
└── Dấu hiệu xóa/ẩn file ở layer dưới
           │
           ▼
Góc nhìn filesystem hợp nhất của container
     + named volume / bind mount / tmpfs nếu có
```

Tên lớp và cách lưu vật lý phụ thuộc storage driver/snapshotter và nền tảng. Trên Linux, overlayfs là một cơ chế phổ biến, nhưng không nên coi sơ đồ này là mô tả chính xác mọi triển khai. **Nguyên tắc vòng đời** vẫn quan trọng hơn tên driver: vùng ghi mặc định thuộc container, không phải nơi bảo đảm lưu trữ độc lập với container.

## 2. Dữ liệu ghi vào lớp ghi được tạo và lưu như thế nào?

Giả sử image có file `/app/config.json`. Khi container chạy:

- Đọc file thường sử dụng góc nhìn filesystem hợp nhất, có thể lấy nội dung từ một lớp image.
- Sửa file sẵn có có thể khiến hệ thống copy-on-write tạo bản sao ở lớp ghi, rồi các lần đọc sau nhìn thấy bản mới.
- Tạo `/app/data/new.txt` thường ghi một file mới vào lớp ghi nếu `/app/data` không bị mount đè bằng một nguồn lưu trữ khác.
- Xóa một file thuộc image có thể tạo thông tin che/xóa (ví dụ whiteout) trong lớp ghi; dữ liệu gốc trong image không bị chỉnh sửa trực tiếp.

Ví dụ logic:

```text
Image:
  /app/config.json = {"mode":"default"}

Container A sau khi sửa:
  /app/config.json = {"mode":"production"}
  /app/data/orders.db = <dữ liệu mới>

Container B tạo từ cùng image:
  /app/config.json = {"mode":"default"}
  /app/data/orders.db = không tồn tại, nếu image không chứa file này
```

Cách nhìn này lý giải hai quan sát quan trọng.

**Một:** `docker stop` không có nghĩa lớp ghi bị xóa. Nếu container vẫn tồn tại, dữ liệu của lớp ghi thường còn để `docker start` sử dụng lại.

**Hai:** khi `docker rm` xóa container A, lớp ghi riêng của A không còn được giữ như một đối tượng có thể khởi động lại. Tạo một container khác từ cùng image tạo **một vùng ghi mới**, chứ không tìm lại filesystem của A theo tên hoặc tag.

### “Đã ghi xuống đĩa” không đồng nghĩa “sẽ tồn tại mãi”

Một ứng dụng có thể gọi `write`, `flush` hoặc `fsync` thành công. Điều đó liên quan tới việc ghi và độ bền tại tầng filesystem/storage đang sử dụng, **không thay đổi chính sách vòng đời đối tượng Docker**. Nếu lớp ghi được xóa cùng container, file vẫn có thể mất sau `docker rm` dù ứng dụng trước đó đã ghi thành công.

Ngoài ra, khả năng chống mất dữ liệu khi host hỏng, mất điện hoặc storage bị lỗi phụ thuộc filesystem, thiết bị lưu trữ, backup và cơ chế nhất quán của ứng dụng. **Volume cũng không tự bảo đảm an toàn trước mọi dạng mất dữ liệu**.

## 3. Phân biệt stop, start, restart, remove và recreate

Đây là điểm dễ gây nhầm nhất trong triển khai.

| Thao tác | Container cũ còn tồn tại? | Lớp ghi mặc định của nó ra sao? | Hệ quả đối với dữ liệu chưa mount ra ngoài |
| --- | --- | --- | --- |
| `docker stop NAME` | Có, ở trạng thái stopped | Thường còn nguyên | File thường vẫn còn |
| `docker start NAME` | Có, chạy lại đối tượng cũ | Dùng lại lớp ghi của đối tượng cũ | File cũ thường xuất hiện |
| `docker restart NAME` | Có | Không tạo lớp ghi mới chỉ vì restart | File cũ thường còn |
| `docker rm NAME` sau khi stop | Không | Lớp ghi thuộc container bị xóa | File chỉ nằm trong lớp ghi sẽ mất |
| `docker rm -f NAME` | Không, buộc dừng/xóa | Lớp ghi bị xóa | Có nguy cơ mất dữ liệu và gián đoạn tác vụ |
| `docker run --rm ...` | Container tự bị xóa khi kết thúc | Lớp ghi được dọn theo | File chỉ ở lớp ghi không được giữ |
| `docker run IMAGE` lần nữa | Tạo container mới | Có vùng ghi riêng mới | Không tự lấy dữ liệu từ container trước |
| `docker container prune` | Xóa các container đã dừng được chọn | Lớp ghi của chúng bị xóa | Dữ liệu chỉ có trong chúng có thể mất |
| Compose `down`, hoặc recreate container | Container cũ bị xóa/thay mới theo thao tác | Vùng ghi cũ không được dùng như nơi lưu bền vững | Phải dựa vào volume hoặc nguồn lưu trữ ngoài |

**Điều kiện quan trọng:** bảng nói về file nằm **trong lớp ghi mặc định**, không phải file nằm ở named volume, bind mount hoặc tmpfs. Muốn biết đường dẫn cụ thể dùng nguồn nào, phải xem các **mount** của container.

### Container name không phải định danh của dữ liệu

Bạn có thể chạy:

```bash
docker run --name api ...
```

rồi sau khi xóa lại tạo container mới cũng tên `api`. Cùng tên **không có nghĩa cùng container ID**, cùng lớp ghi hoặc cùng dữ liệu.

Tương tự, image tag `api:1.2` không tự lưu trạng thái của mọi container tạo từ nó. Dockerfile mô tả filesystem ban đầu và cấu hình mặc định; Docker không tự đưa các file phát sinh trong runtime ngược vào image.

## 4. Khi nào file thực sự nằm ngoài lớp ghi?

Một đường dẫn bên trong container có thể được cấp từ nhiều loại nguồn lưu trữ:

| Nguồn | Ví dụ mount | Vòng đời dữ liệu điển hình | Phù hợp |
| --- | --- | --- | --- |
| **Container writable layer** | Không có mount tại đường dẫn ghi | Gắn với container, bị dọn khi xóa container | Dữ liệu tạm có thể tạo lại |
| **Named volume** | `my-data:/data` | Có đối tượng volume riêng; có thể dùng lại sau khi container bị xóa | Dữ liệu ứng dụng cần tồn tại qua recreate |
| **Anonymous volume** | `-v /data` | Có volume riêng nhưng không có tên ổn định do người dùng đặt; dễ thất lạc tham chiếu | Một số dữ liệu được Docker quản lý nhưng cần theo dõi danh tính |
| **Bind mount** | `/host/path:/data` | Dữ liệu ở đường dẫn của host chạy Engine | Phát triển, chia sẻ file, cấu hình, tích hợp host |
| **tmpfs** | `--tmpfs /tmp` | Lưu trong bộ nhớ/tầng tạm; không thiết kế để tồn tại qua container lifecycle | Dữ liệu tạm cần giảm lưu trên disk |
| **Dịch vụ bên ngoài** | Database hoặc object storage qua network | Theo dịch vụ và chính sách của hệ thống đó | Lưu trữ chia sẻ, backup, HA hoặc quy mô lớn |

Một Docker volume không phải là filesystem layer của image. Khi mount volume tại `/data`, các thao tác đọc/ghi dưới `/data` thường đi tới volume, không đi vào lớp ghi mặc định tại cùng đường dẫn.

```mermaid
flowchart LR
    APP["Ứng dụng trong container"] --> DIR{"Đường dẫn được ghi"}
    DIR -->|"/app/log.tmp: không mount"| RW["Container writable layer"]
    DIR -->|"/var/lib/app: volume"| VOL["Named volume"]
    DIR -->|"/config: bind mount"| HOST["Filesystem của Docker host"]
    DIR -->|"/tmp: tmpfs"| MEM["Bộ nhớ tạm"]
    RW --> RM["Xóa container: mất dữ liệu của layer"]
    VOL --> KEEP["Có thể gắn lại vào container mới"]
    HOST --> KEEP
    MEM --> DROP["Dữ liệu tạm bị mất"]
```

**Không suy luận vị trí lưu trữ chỉ từ đường dẫn.** File `/var/lib/postgresql/data/...` có thể ở volume nếu được mount đúng, hoặc ở lớp ghi nếu container được tạo thiếu mount. Cùng một đường dẫn trên hai container không nói lên chúng dùng cùng một storage.

## 5. Thực hành A: chứng minh dữ liệu trong lớp ghi mất sau `docker rm`

Bài tập này dùng Alpine, không cần project hay ứng dụng riêng. Thực hiện trên một Docker Engine thử nghiệm; **không dùng tên `writable-lab` nếu đã có container cùng tên phục vụ công việc khác**.

**Điều kiện:** Docker Engine/Docker Desktop chạy Linux containers, Docker CLI có quyền tạo/xóa container và được phép pull `alpine:3.21`. Ví dụ lệnh dùng cú pháp Bash/sh, nhưng các lệnh Docker độc lập phần lớn cũng dùng được trong terminal khác.

### Bước 1. Tạo container không gắn volume

```bash
docker run -d \
  --name writable-lab \
  alpine:3.21 \
  sleep 3600
```

Docker tạo container mới với filesystem dựa trên image và một vùng ghi riêng. Lệnh `sleep` giữ tiến trình chạy để có thể dùng `docker exec`.

### Bước 2. Ghi file ở runtime

```bash
docker exec writable-lab sh -c \
  'mkdir -p /work && printf "created in writable layer\n" > /work/state.txt'

docker exec writable-lab cat /work/state.txt
```

Kết quả mong đợi:

```text
created in writable layer
```

Không có mount tại `/work` trong ví dụ, nên file được tạo là thay đổi filesystem của **container `writable-lab`**, không phải một phần của image `alpine:3.21`.

Kiểm tra các thay đổi nhìn thấy qua Docker:

```bash
docker container diff writable-lab
```

Thông thường kết quả có ký hiệu `A` (added), `C` (changed) hoặc `D` (deleted), ví dụ:

```text
A /work
A /work/state.txt
```

Output cụ thể có thể khác theo image/storage driver. `docker diff` cho biết thay đổi trong filesystem của container; **không phải công cụ bảo đảm backup** và không nên dùng để kết luận tất cả dữ liệu trên mount/volume đều đã được liệt kê.

### Bước 3. Stop và start lại **cùng container**

```bash
docker stop writable-lab
docker start writable-lab
docker exec writable-lab cat /work/state.txt
```

Nếu lệnh `sleep 3600` vẫn chạy sau khi start, file được in lại:

```text
created in writable layer
```

Điều này minh họa: **stop/start không tự xóa writable layer**, vì container ID vẫn là đối tượng đã tạo ở bước 1. Có thể xem:

```bash
docker container inspect --format \
  'id={{.Id}} status={{.State.Status}}' \
  writable-lab
```

### Bước 4. Xóa container cũ

```bash
docker stop writable-lab
docker rm writable-lab
```

`docker rm` xóa đối tượng container đã dừng. **Không có named volume hoặc bind mount** chứa `/work/state.txt` để mang dữ liệu này sang container khác.

### Bước 5. Tạo một container mới cùng tên, cùng image

```bash
docker run -d \
  --name writable-lab \
  alpine:3.21 \
  sleep 3600

docker exec writable-lab sh -c \
  'if [ -e /work/state.txt ]; then echo "UNEXPECTED: file exists"; else echo "EXPECTED: file is missing"; fi'
```

Kết quả dự kiến:

```text
EXPECTED: file is missing
```

File không mất vì image `alpine:3.21` tự xóa dữ liệu; file mất vì **container cũ và vùng ghi của nó đã bị xóa**. Tên `writable-lab` là tên được tái sử dụng cho một container ID mới.

### Bước 6. Dọn dẹp đúng tài nguyên bài tập

```bash
docker stop writable-lab
docker rm writable-lab
```

Đừng dùng `docker rm -f` trên container đang phục vụ người dùng hoặc `docker container prune` trên host dùng chung chỉ để làm sạch bài tập.

## 6. Thực hành B: dùng named volume để giữ dữ liệu qua hai container

Named volume có **định danh và vòng đời độc lập** với container. Bài này đối chiếu trực tiếp với thí nghiệm trước.

### Bước 1. Tạo volume có tên

```bash
docker volume create storage-lab-data
docker volume inspect storage-lab-data
```

Volume `storage-lab-data` do Docker Engine quản lý. Với local volume driver, dữ liệu thường gắn với host hiện tại; **đừng mặc định volume được nhân bản sang host khác**.

### Bước 2. Gắn volume rồi ghi file

```bash
docker run -d \
  --name storage-lab-1 \
  --mount type=volume,src=storage-lab-data,dst=/data \
  alpine:3.21 \
  sleep 3600

docker exec storage-lab-1 sh -c \
  'printf "persisted in a named volume\n" > /data/state.txt'

docker exec storage-lab-1 cat /data/state.txt
```

Xác minh mount:

```bash
docker container inspect --format \
  '{{json .Mounts}}' \
  storage-lab-1
```

Kết quả nên có mount kiểu `volume`, tên volume `storage-lab-data`, destination `/data`. Nếu không thấy mount đúng, **không tiếp tục bài kiểm thử persistence** vì file có thể đã được ghi vào lớp ghi thay vì volume.

### Bước 3. Xóa container nhưng **không xóa volume**

```bash
docker stop storage-lab-1
docker rm storage-lab-1

docker volume inspect storage-lab-data
```

Container ID của `storage-lab-1` không còn, nhưng volume `storage-lab-data` vẫn tồn tại vì ta không ra lệnh xóa volume.

### Bước 4. Tạo container mới và gắn **đúng volume cũ**

```bash
docker run -d \
  --name storage-lab-2 \
  --mount type=volume,src=storage-lab-data,dst=/data \
  alpine:3.21 \
  sleep 3600

docker exec storage-lab-2 cat /data/state.txt
```

Kết quả dự kiến:

```text
persisted in a named volume
```

Cơ chế ở đây là **container mới mount volume đã tồn tại**, không phải Docker tự chuyển file từ writable layer cũ sang container mới.

### Bước 5. Dọn tài nguyên có kiểm soát

```bash
docker stop storage-lab-2
docker rm storage-lab-2
```

Lúc này volume **vẫn còn**. Chỉ khi chắc chắn đây là volume của bài tập và không còn cần dữ liệu:

```bash
docker volume rm storage-lab-data
```

Lệnh `docker volume rm` là **thao tác xóa dữ liệu lưu trong volume**, không phải điều cần làm mỗi lần deploy. Nếu volume đang được một container sử dụng, Docker có thể từ chối xóa. Không dùng `docker volume prune` hoặc `docker system prune --volumes` trên môi trường chia sẻ khi chưa đánh giá toàn bộ dữ liệu có thể bị dọn.

## 7. Named volume, anonymous volume và bind mount khác nhau như thế nào?

### 7.1. Named volume: định danh có thể dùng lại

Cú pháp ngắn tương đương để gắn named volume:

```bash
docker run --rm \
  -v storage-example:/data \
  alpine:3.21 \
  sh -c 'echo hello > /data/message.txt'
```

`-v storage-example:/data` tạo **named volume** `storage-example` nếu chưa có và mount tại `/data`. Container tự bị xóa vì `--rm`, **nhưng named volume không tự bị xóa chỉ vì container chạy với `--rm`**.

Có thể kiểm tra bằng một container mới:

```bash
docker run --rm \
  -v storage-example:/data \
  alpine:3.21 \
  cat /data/message.txt
```

Để dọn dẹp sau khi hoàn thành bài thử riêng này:

```bash
docker volume rm storage-example
```

Không sử dụng tên volume chung với hệ thống đang chạy.

### 7.2. Anonymous volume: có vòng đời riêng nhưng khó tìm lại

Ví dụ:

```bash
docker run -d \
  --name anonymous-lab \
  -v /data \
  alpine:3.21 \
  sleep 3600
```

`-v /data` **không chỉ định tên volume nguồn**, nên Docker tạo anonymous volume có tên/ID do hệ thống sinh. Kiểm tra:

```bash
docker container inspect --format \
  '{{json .Mounts}}' \
  anonymous-lab
```

Dữ liệu trong volume này không đơn giản là writable layer. Tuy nhiên nếu container bị xóa, **container mới không tự biết volume ẩn danh cũ cần gắn lại**. Nếu không ghi nhận tên/ID volume, dữ liệu trở nên khó tìm và có thể bị bỏ quên.

Các quy tắc dọn dẹp cần nhớ:

- `docker rm CONTAINER` thông thường **không tự xóa tất cả volume** chỉ vì container bị xóa.
- `docker rm -v CONTAINER` có thể xóa **anonymous volumes** gắn với container, nhưng **không xóa named volumes** theo cùng quy tắc.
- `docker run --rm` tự dọn các **anonymous volumes** được tạo cho container đó khi container kết thúc; named volumes không bị xóa theo cơ chế này.
- Trong Compose, anonymous volumes có thể được giữ/tái sử dụng theo một số luồng recreate, nhưng **không có tên ổn định do người dùng đặt** để bảo đảm quản trị như named volume. Cờ `--renew-anon-volumes` có thể khiến Compose cấp anonymous volume mới khi recreate.

Để dọn bài thực hành này mà không vô tình xóa volume khi chưa quan sát, sau khi inspect:

```bash
docker stop anonymous-lab
docker rm anonymous-lab
```

Nếu muốn dọn anonymous volume còn lại, phải xác định **đúng tên volume từ output inspect** và kiểm tra không có dữ liệu cần giữ trước khi dùng `docker volume rm TEN_VOLUME_THUC_TE`. Không xóa hàng loạt các volume không rõ nguồn gốc.

### 7.3. Bind mount: dữ liệu đặt ở một đường dẫn của host

Ví dụ trên host Linux/macOS dùng Bash:

```bash
mkdir -p ./host-data

docker run --rm \
  --mount "type=bind,src=$(pwd)/host-data,dst=/data" \
  alpine:3.21 \
  sh -c 'printf "data on Docker host\n" > /data/note.txt'

cat ./host-data/note.txt
```

Với Engine cục bộ và quyền filesystem phù hợp, file nằm trong `./host-data` **ở host**, vẫn còn sau khi container `--rm` kết thúc.

Cần hiểu giới hạn:

- Bind mount dùng đường dẫn thuộc **máy chạy Docker Engine**, không đơn giản luôn là máy chạy CLI. Nếu Docker context trỏ tới Engine từ xa, đường dẫn ở laptop có thể không có trên host đó.
- Docker Desktop có cơ chế chia sẻ thư mục host qua VM; cách triển khai không đồng nhất với mọi Linux Engine.
- Cú pháp `$(pwd)` ở đây thuộc Bash/sh; PowerShell và Windows host có cách biểu diễn đường dẫn khác.
- `--mount type=bind` thường yêu cầu đường dẫn nguồn tồn tại; dạng `-v` có thể tự tạo thư mục nguồn trong một số trường hợp, dẫn đến việc “mount thành công nhưng thư mục trống”.
- Bind mount có thể tạo quyền ghi vào file host; cần giới hạn đường dẫn và dùng `readonly` khi chỉ cần đọc.

Không mặc định bind mount tốt hơn named volume cho database production. Bind mount gắn chặt với layout/quyền của host và cần quy trình backup, migration, bảo mật tương ứng.

## 8. Mount có thể che khuất dữ liệu đã nằm trong image

Có một tình huống khác thường bị chẩn đoán nhầm thành mất dữ liệu: **file vẫn nằm trong image nhưng bị mount che khỏi góc nhìn tại đường dẫn đó**.

Giả sử Dockerfile:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /data \
    && printf "seed-data\n" > /data/default.txt
CMD ["sh"]
```

Nếu một container **bind mount một thư mục host rỗng** lên `/data`, đường dẫn `/data` trong container thường hiển thị nội dung của thư mục host; file `/data/default.txt` thuộc image bị **che khuất**, không nhất thiết bị xóa khỏi image.

Với một **named volume mới, rỗng** được gắn vào thư mục image đã có dữ liệu, Docker thường có hành vi **sao chép dữ liệu sẵn có từ image vào volume** trong lần mount đầu, trừ khi dùng lựa chọn như `volume-nocopy`. Đây không phải quy tắc cho mọi loại mount và không nên dựa vào nó để cập nhật dữ liệu ứng dụng sau này.

| Tình huống | Điều thường thấy ở `/data` |
| --- | --- |
| Không mount | Nội dung từ image + thay đổi ở writable layer |
| Bind mount thư mục host rỗng | Thư mục host rỗng che dữ liệu image |
| Named volume mới rỗng | Có thể được populate từ dữ liệu image tại target lần đầu |
| Named volume đã có dữ liệu | Nội dung volume hiện có; không tự nhận bản cập nhật từ image mới |
| tmpfs mount | Dữ liệu tạm trong tmpfs, che nội dung tại target |

Điều này giải thích vì sao **rebuild image có file cấu hình mới** nhưng container vẫn đọc bản cũ từ volume. Khi đã mount vào `/data`, ứng dụng đang dùng dữ liệu được quản lý bởi volume chứ không còn đơn thuần dùng file mới nằm trong layer image.

## 9. Dockerfile `VOLUME` không phải phương án backup hoàn chỉnh

Dockerfile có thể khai báo:

```dockerfile
FROM alpine:3.21
VOLUME ["/data"]
```

Chỉ thị `VOLUME` đánh dấu `/data` là điểm dự kiến có volume khi tạo container. Nếu người dùng không chỉ định named volume/bind mount tương ứng, Docker có thể tạo **anonymous volume** theo cấu hình container.

**Đừng hiểu `VOLUME` là “đã được backup”.** Nó không quy định tên volume ổn định cho từng bản phát hành, không thiết lập replication, encryption, retention, snapshot hay quyền truy cập. Với dịch vụ cần lưu dữ liệu, nên khai báo rõ volume trong lệnh run/Compose hoặc dùng hệ lưu trữ đã được thiết kế.

Phân biệt:

```dockerfile
# Tạo dữ liệu ở thời điểm build; trở thành nội dung image
RUN mkdir -p /app \
    && echo "default" > /app/default.txt
```

với:

```bash
# Tạo dữ liệu ở thời điểm runtime; cần kiểm tra có mount hay không
docker exec CONTAINER sh -c \
  'echo "runtime state" > /app/state.txt'
```

Và không dùng `docker commit` như chiến lược persistence:

```bash
docker commit CONTAINER temp-image:snapshot
```

Lệnh `docker commit` có thể tạo image từ những thay đổi filesystem thuộc container, nhưng **không bao gồm dữ liệu nằm trong mounted volumes**. Nó không thay thế backup nhất quán của database, không phải quy trình lưu trữ bền vững và có thể làm phát sinh artifact khó tái lập, không tương ứng Dockerfile/source đã duyệt.

## 10. Dữ liệu khi dùng Docker Compose và recreate

Compose thường tạo lại container khi image hoặc cấu hình service thay đổi. Vì thế, nếu database ghi vào writable layer mặc định, thao tác cập nhật service có thể khiến dữ liệu mất.

Một cấu hình thử nghiệm dùng **named volume**:

```yaml
services:
  demo:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - demo-data:/data

volumes:
  demo-data:
```

Chạy trong một thư mục **chỉ dành cho bài lab** có file Compose tương ứng:

```bash
docker compose up -d

docker compose exec demo sh -c \
  'printf "persist across recreate\n" > /data/notes.txt'

docker compose exec demo cat /data/notes.txt
```

Xóa các container/network của project, nhưng **giữ named volume theo thao tác `down` thông thường**:

```bash
docker compose down
docker compose up -d
docker compose exec demo cat /data/notes.txt
```

Kết quả mong đợi vẫn là:

```text
persist across recreate
```

Với cùng Compose project/volume name, Compose gắn lại named volume đã tồn tại. Lưu ý tên volume thực có thể được Compose đặt kèm tiền tố project, ví dụ `myproject_demo-data`, nếu không khai báo tên cụ thể/external.

### Phân biệt `down` và `down -v`

| Thao tác | Ảnh hưởng quan trọng đến volume |
| --- | --- |
| `docker compose stop` | Dừng container, không xóa named volume |
| `docker compose start` | Khởi động lại container đã tạo |
| `docker compose up -d` | Tạo hoặc cập nhật/recreate service tùy thay đổi; named volumes được gắn theo cấu hình |
| `docker compose down` | Xóa container/network của project; thường **giữ** named volumes |
| `docker compose down -v` | Xóa named volumes khai báo trong project và anonymous volumes gắn với các container được dọn; **có nguy cơ mất dữ liệu** |
| `docker compose up -d --renew-anon-volumes` | Khi recreate, có thể cấp anonymous volumes mới thay vì tái sử dụng bản cũ |

`docker compose down -v` có thể xóa dữ liệu thật của project. Không chạy câu lệnh đó để “dọn sạch” một hệ thống quan trọng nếu chưa backup và phê duyệt. External volumes được Compose quản lý dưới dạng `external: true` không bị Compose tự xóa bởi `down`, nhưng vẫn phải có chính sách bảo vệ và backup độc lập.

### Cẩn thận với container cũ sau khi build lại image

```bash
docker compose build demo
docker compose restart demo
```

`restart` không tự thay container thành instance dùng image mới hoặc cập nhật toàn bộ cấu hình. Muốn áp dụng thay đổi image/config, dùng quy trình `docker compose up -d`/recreate phù hợp rồi **xác nhận mount, image ID và kết quả chạy**. Dữ liệu cần giữ phải được lưu ngoài writable layer trước khi recreate.

## 11. Vì sao volume vẫn cần backup, restore và quản lý vòng đời?

**Persistent across container deletion** không có nghĩa **durable trước mọi sự cố**. Named volume thường giúp dữ liệu không bị xóa chỉ vì `docker rm`, nhưng vẫn có thể mất nếu:

- Volume bị xóa thủ công (`docker volume rm`) hoặc bởi thao tác dọn có chọn volume.
- Host/đĩa chứa volume hỏng hoặc bị mất.
- Dữ liệu bị ứng dụng ghi đè, xóa nhầm, ransomware hoặc lỗi logic.
- Một container mới gắn nhầm volume **khác tên**, khiến ứng dụng thấy tập dữ liệu rỗng.
- Môi trường chuyển sang một host khác nhưng dùng `local` volume driver không được migration/replicate.
- Database bị crash giữa giao dịch; có bản sao file nhưng thiếu trạng thái nhất quán cần khôi phục.

### Các lớp bảo vệ dữ liệu

| Mục tiêu | Cơ chế phù hợp |
| --- | --- |
| Sống qua `docker rm`/recreate | Named volume, bind mount hoặc dịch vụ lưu trữ ngoài |
| Khôi phục khi người dùng xóa nhầm | Backup có retention và thử restore |
| Khôi phục khi host hỏng | Backup/replication ở vị trí khác với host |
| Nhất quán transaction | Cơ chế backup/snapshot được database hỗ trợ |
| Bảo vệ khỏi đọc/ghi trái phép | Quyền truy cập, encryption khi cần, secrets và audit |
| Di chuyển dịch vụ sang máy khác | Export/migrate dữ liệu kèm metadata và quyền |
| Giảm downtime | Replication, failover và chiến lược HA đã kiểm thử |

### Sao lưu volume: không chỉ copy lúc database đang ghi

Với file tĩnh và khi ứng dụng đã dừng ghi, có thể dùng một helper container đọc volume rồi tạo archive. Ví dụ minh họa trên Linux/macOS với Bash, **chỉ áp dụng cho volume lab và dữ liệu đã quiesce**:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=storage-lab-data,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/storage-lab-data.tgz -C /source .
```

**Không chạy nguyên ví dụ nếu volume bài lab đã được xóa**, và không coi lệnh `tar` này là phương án backup database production khi đang có transaction. Đối với PostgreSQL, MySQL và database tương tự, phải dùng cơ chế backup nhất quán do database hỗ trợ (ví dụ snapshot phù hợp, logical/physical backup, WAL/binlog theo quy trình), quản lý khóa mã hóa và thử restore thực tế.

Một backup chỉ có giá trị khi có thể **restore vào môi trường thử nghiệm** và xác minh dữ liệu/chất lượng phục hồi. Volume tồn tại không thay thế backup; backup cũng không thay thế việc kiểm soát người/tiến trình có quyền xóa volume.

## 12. Quyền truy cập, hiệu năng và bảo mật khi lưu dữ liệu ngoài lớp ghi

### UID/GID và lỗi permission

Trong image, `USER 10001:10001` có thể là người chạy ứng dụng. Named volume hoặc bind mount có các owner/quyền riêng; nếu user không được phép ghi, ứng dụng báo `Permission denied`.

Kiểm tra user và mount:

```bash
docker container inspect --format \
  'user={{.Config.User}} mounts={{json .Mounts}}' \
  CONTAINER
```

Với image có công cụ hỗ trợ:

```bash
docker exec CONTAINER id
docker exec CONTAINER ls -ld /data
```

Không sửa bằng cách chạy container root hoặc `chmod -R 777 /data` theo phản xạ. Cần thiết kế ownership/GID, ACL hoặc init step theo chính sách, nhất là khi chuyển volume giữa host hoặc chạy rootless Docker.

### Đừng dùng mount read-write rộng hơn cần thiết

- Volume chứa database cần quyền ghi cho đúng process.
- Thư mục cấu hình nên dùng mount `readonly` khi service chỉ cần đọc.
- Docker socket hoặc thư mục nhạy cảm của host **không** nên bind mount bừa bãi vào container.
- Với Linux áp dụng SELinux/AppArmor, context/label và chính sách bảo mật có thể ảnh hưởng quyền đọc/ghi của bind mount.
- Volume driver và dữ liệu mã hóa cần được đánh giá; **named volume không tự động mã hóa mọi dữ liệu theo mặc định**.
- Nếu nhiều container cùng ghi vào một volume, ứng dụng phải có cơ chế đồng bộ/phối hợp thích hợp; không mặc định có thể chạy hai database server cùng ghi một data directory an toàn.

### Hiệu năng và tài nguyên

Filesystem copy-on-write có thể phát sinh overhead, đặc biệt khi phải copy-up file lớn rồi sửa. Volume có thể giúp tách I/O dữ liệu thay đổi liên tục khỏi writable layer. Nhưng **volume không bảo đảm nhanh hơn trong mọi workload**, vì performance còn tùy storage driver, host filesystem, remote volume driver, Docker Desktop/VM và pattern I/O.

Để đánh giá cần đo trên môi trường thực tế: throughput, latency, fsync, dung lượng, IOPS, CPU/RAM và hiệu năng backup. Lệnh `docker system df -v` giúp quan sát một số mức sử dụng storage do Docker quản lý, nhưng không phản ánh đầy đủ backup, filesystem host hay chi phí remote storage.

## 13. Chẩn đoán khi “dữ liệu biến mất” sau khi deploy

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Restart container thì file còn, recreate thì mất | File chỉ nằm trong writable layer | Inspect `.Mounts`, xác định đường dẫn ghi |
| `docker run --rm` kết thúc thì file mất | Container tự bị xóa và lớp ghi được dọn | Dùng named volume/bind mount cho dữ liệu cần giữ |
| Đổi image tag, tạo container mới thấy database trống | Container mới không gắn volume cũ | So sánh volume `Name`, `Destination` trong inspect |
| Dùng Compose `down -v` rồi mất database | Named/anonymous volumes của project bị xóa | Xem backup và lịch sử thao tác; ngừng ghi thêm |
| Dùng Compose `down` rồi `up` thấy dữ liệu rỗng | Project name/volume name thay đổi, gắn nhầm mount | `docker compose config`, `docker volume ls`, inspect mount |
| File trong image “biến mất” khi mount `/data` | Mount che dữ liệu đã có trong image | Kiểm tra mount type, source và thư mục image |
| Container dùng anonymous volume khó tìm lại | Không ghi nhận tên/ID volume | Inspect container trước khi xóa, quản lý volume bằng tên |
| `docker exec` ghi file đúng nhưng app vẫn báo không có | App ghi đường dẫn khác, volume mount sai hoặc quyền | Đối chiếu cấu hình path, cwd, env và mount |
| Host khác không thấy named volume | Local volume phụ thuộc host, không tự replicate | Kiểm tra Docker context và volume driver |
| Ứng dụng không ghi được vào `/data` | UID/GID, ACL, SELinux hoặc read-only mount | Inspect user/mount, log permission |
| Docker image lớn lên sau runtime? | Có thể đang xem writable container size, log hoặc volume theo công cụ khác | Phân biệt image, container layer, logs và volume |
| Xóa image nhưng volume vẫn còn | Image và volume là đối tượng khác nhau | `docker volume ls`, không xóa volume nếu đang cần |
| File tồn tại nhưng dữ liệu hỏng sau crash | Chưa có transaction-safe fsync/snapshot/backup | Dùng công cụ recovery/backup của ứng dụng |
| Đang chạy nhiều container cùng một volume và dữ liệu lỗi | Ứng dụng không hỗ trợ concurrent writers | Kiểm tra mô hình đồng bộ, ownership và giao dịch |

### Quy trình điều tra an toàn

1. **Xác định đúng container và Engine:** `docker context show`, `docker ps -a`, container ID, image ID và thời điểm recreate.
2. **Xác định đường dẫn ứng dụng ghi:** biến môi trường, Dockerfile, cấu hình service, file log và stack trace.
3. **Đọc mount thực tế:** `docker container inspect --format '{{json .Mounts}}' CONTAINER`.
4. **Phân biệt nguồn dữ liệu:** writable layer, volume có tên, anonymous volume, bind mount hay tmpfs.
5. **Kiểm tra lịch sử vận hành:** có `docker rm`, `--rm`, `docker compose down -v`, prune hoặc đổi Compose project name không?
6. **Không ghi đè thêm nếu nghi mất dữ liệu:** tạo snapshot/backup theo quy trình trước khi thử sửa, vì một bước khởi tạo database có thể làm trạng thái cũ khó phục hồi.
7. **Khôi phục và kiểm chứng:** chọn đúng volume, phục hồi từ backup nhất quán khi cần, kiểm tra chức năng ứng dụng.
8. **Phòng tái diễn:** định danh volume rõ ràng, kiểm tra mount khi deploy, backup/restore rehearsal và cảnh báo thao tác nguy hiểm.

Nếu container đã bị `docker rm` mà file **chỉ tồn tại trong writable layer** và không có backup/snapshot, Docker không cung cấp cách thông thường để lấy lại dữ liệu đó. Không hứa phục hồi bằng `docker start` hoặc `docker commit` sau khi container đã bị xóa.

## 14. Thiết kế đường dẫn lưu dữ liệu ngay từ Dockerfile và Compose

Một cách phân chia hợp lý:

```text
/app/bin/                  -> binary bất biến, nằm trong image
/app/static/               -> assets đóng gói trong image
/etc/myapp/config.yaml     -> config được cấp qua image hoặc read-only mount
/var/lib/myapp/            -> dữ liệu bền vững, named volume hoặc dịch vụ ngoài
/tmp/                      -> dữ liệu tạm, có thể tmpfs
stdout/stderr              -> logs, thu thập qua logging driver/observability
```

Ví dụ cấu hình Compose cho ứng dụng giả định có thư mục dữ liệu `/var/lib/myapp`:

```yaml
services:
  app:
    image: example/myapp:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - app-data:/var/lib/myapp
    environment:
      APP_DATA_DIR: /var/lib/myapp

volumes:
  app-data:
```

Đây là **mẫu thiết kế**, không phải một image public chắc chắn tồn tại. Ứng dụng phải thực sự hỗ trợ `APP_DATA_DIR`, ghi dữ liệu vào đúng đường dẫn và hoạt động với root filesystem read-only; nếu không, cần điều chỉnh cấu hình.

Chú ý:

- `read_only: true` làm root filesystem mặc định read-only; một volume mount read-write vẫn có thể cho phép ứng dụng ghi vào đường dẫn mount theo quyền của nó.
- Không tự giả định log ghi trực tiếp vào `/var/log` là bền vững. Với container, thường xuất application logs tới stdout/stderr và cấu hình thu thập tập trung; các log Docker ghi qua logging driver có vòng đời riêng, cũng cần retention.
- Volume được tạo bằng default local driver thường thuộc một Docker host. Nếu ứng dụng cần chạy nhiều replica hoặc chuyển host, phải có storage topology, volume driver hoặc database/service phù hợp.
- Đặt quota/alert dung lượng, ownership và quy trình backup cho thư mục dữ liệu; mount đúng đường dẫn chưa đủ để vận hành an toàn.

## 15. Checklist trước khi recreate hoặc nâng cấp container có dữ liệu

| Câu hỏi | Điều kiện an toàn cần xác minh |
| --- | --- |
| Dữ liệu nghiệp vụ được ghi vào đâu? | Đường dẫn thực và mount đã được xác nhận qua inspect |
| Có file quan trọng nằm trong writable layer không? | Đã chuyển/migrate hoặc backup trước khi xóa container |
| Sử dụng named volume hay anonymous volume? | Định danh volume đủ rõ để gắn lại |
| Compose project name có ổn định? | Không vô tình tạo volume mới do đổi project |
| Có lệnh `down -v`, `rm -v`, prune không? | Đánh giá đầy đủ đối tượng bị xóa, không thực hiện tùy tiện |
| Container mới có quyền đọc/ghi volume? | UID/GID, ACL, SELinux, rootless và mount options phù hợp |
| Schema/database có cần migration? | Có kế hoạch nâng version, rollback, backup nhất quán |
| Có backup phục hồi được? | Đã thử restore và có retention theo yêu cầu |
| Có đổi host/cluster không? | Volume driver/replication/migration được thiết kế |
| Có đủ dung lượng và IOPS? | Theo dõi disk usage, performance và alarm |
| Secrets và dữ liệu nhạy cảm được bảo vệ? | Quyền tối thiểu, encryption khi cần và không ghi vào image |
| Sau deploy có xác minh dữ liệu cũ? | Healthcheck, query/functional test và đối chiếu record phù hợp |

**Quy tắc vận hành:** trước khi chạy thao tác có thể xóa container, hãy biết chắc **những byte quan trọng nằm ngoài container writable layer và có thể được khôi phục**. Với hệ thống có state, việc thay container phải là thao tác được thiết kế, không phải một lần thử nghiệm ngẫu nhiên.

## 16. Câu hỏi tự kiểm tra

1. Image filesystem layers và container writable layer khác nhau ở điểm nào?
2. Hai container tạo từ cùng image có mặc nhiên dùng chung file do runtime tạo không?
3. Vì sao `docker stop` và `docker start` thường giữ file trong lớp ghi?
4. Vì sao `docker rm` làm mất file chỉ có trong writable layer dù ứng dụng đã flush dữ liệu?
5. Container được tạo lại cùng tên và image có lấy lại writable layer của container cũ không?
6. `docker run --rm` ảnh hưởng thế nào tới lớp ghi khi tiến trình kết thúc?
7. Named volume khác anonymous volume về khả năng gắn lại và quản lý ra sao?
8. Tại sao named volume thường tồn tại sau `docker rm`, còn `docker rm -v` có thể xóa anonymous volume?
9. `docker compose down` và `docker compose down -v` khác nhau về dữ liệu ra sao?
10. Khi Compose project name thay đổi, vì sao cùng tên service có thể gắn một volume khác?
11. Bind mount nằm trên máy chạy CLI hay máy chạy Docker Engine?
12. Khi bind mount một thư mục host rỗng lên đường dẫn có file trong image, file đó có thật sự bị xóa khỏi image không?
13. Khi gắn named volume mới vào thư mục image đã có dữ liệu, hành vi populate lần đầu cần chú ý điều gì?
14. Dockerfile `VOLUME ["/data"]` có tự bảo đảm backup và replication dữ liệu không?
15. Dữ liệu trong volume có được `docker commit` lưu vào image mới không?
16. Tại sao named volume giúp sống qua container deletion nhưng chưa chống được mất ổ đĩa hoặc lỗi ghi dữ liệu?
17. Khi ứng dụng chạy bằng non-root user, cần kiểm tra những quyền nào trên mount?
18. Vì sao nhiều container cùng ghi vào một database directory không mặc định an toàn?
19. Những lệnh nào giúp xác định container đang gắn volume nào và file đã thay đổi ở writable layer?
20. Nếu dữ liệu đã mất do xóa container mà không có backup, vì sao không thể chỉ `docker start` để phục hồi?

**Ghi nhớ:** **Writable layer là vùng thay đổi thuộc một container cụ thể.** Nó thường còn khi bạn **stop/start/restart cùng container**, nhưng bị dọn khi container **bị xóa**; tạo container mới từ cùng image không tái tạo dữ liệu runtime cũ. **Named volume, bind mount hoặc storage bên ngoài** cho phép tách vòng đời dữ liệu khỏi container, với điều kiện **gắn đúng nguồn và đường dẫn**. Dữ liệu bền vững thực sự còn cần quyền truy cập hợp lý, backup nhất quán, kiểm thử restore, chính sách cập nhật và khả năng phục hồi khi host/storage gặp sự cố.
