# Xem thay đổi lớp ghi bằng `docker diff`

Khi một container đã chạy trong vài giờ, ứng dụng có thể tạo file log, cache, sửa file cấu hình hoặc xóa một file vốn có trong image. Những thay đổi ấy thường nằm trong **lớp ghi riêng của container** (*container writable layer*), khác với các lớp chỉ đọc của image. Lệnh **`docker diff`** giúp nhận diện nhanh những **đường dẫn** đã được thêm, thay đổi hoặc xóa so với trạng thái filesystem của image lúc tạo container.

Bài thuộc chương **Kiểm tra và nhật ký** của mô-đun Docker. Bạn sẽ tìm hiểu `A`, `C`, `D` trong kết quả `docker diff`, làm một bài lab có thể lặp lại, phân biệt thay đổi trong writable layer với dữ liệu ở volume/bind mount/tmpfs, và kết hợp `docker ps`, `docker inspect`, `docker logs` để tìm nguyên nhân sai lệch khi vận hành. Ví dụ sử dụng Docker Engine chạy **Linux container**.

## 1. Docker ghi dữ liệu ở đâu khi container hoạt động?

Image Docker thường có nhiều layer chỉ đọc. Khi tạo container, Docker cung cấp thêm một **lớp ghi** riêng để lưu những thay đổi filesystem không được chuyển sang mount khác. Các tiến trình bên trong container nhìn thấy một cây thư mục thống nhất, trong khi cơ chế lưu trữ phía dưới phân biệt các lớp.

```mermaid
flowchart TB
    I["Image: các layer chỉ đọc"] --> V["Filesystem mà tiến trình container nhìn thấy"]
    W["Writable layer riêng của container"] --> V
    V --> P["Ứng dụng: đọc, tạo, sửa, xóa file"]
    M["Volume / bind mount / tmpfs"] --> V
    D["docker diff"] -.->|Liệt kê thay đổi lớp ghi| W
```

Ví dụ, image có sẵn `/app/config.yml` với nội dung `mode: basic`. Sau khi container chạy, tiến trình sửa file này thành `mode: advanced`. Với driver dùng cơ chế **copy-on-write**, phần cần sửa được đưa vào lớp ghi của container; các layer của image vẫn không đổi. Một container khác được tạo từ cùng image không tự nhận thay đổi của container thứ nhất.

Nếu ứng dụng tạo file `/app/cache.json` và vị trí `/app` không được gắn mount riêng, file mới thường nằm trong writable layer. Nhưng nếu `/data` là Docker volume, dữ liệu ghi vào `/data` nằm **trên volume**, không phải lớp ghi của container.

| Vị trí ghi | Dữ liệu thuộc về | Khi xóa container | `docker diff` có liệt kê nội dung đã thay đổi? |
| --- | --- | --- | --- |
| `/app/cache.json`, không có mount | Writable layer riêng của container | Bị xóa cùng container | **Có**, nếu đường dẫn tạo ra thay đổi trong lớp ghi |
| `/data/result.db` trên named volume | Volume do Docker quản lý | Thường vẫn tồn tại cho đến khi xóa volume | **Không** hiển thị các file thay đổi chỉ nằm trên volume |
| `/workspace/main.go` trên bind mount | Filesystem của host | Phụ thuộc file host, độc lập với việc xóa container | **Không** hiển thị các file thay đổi chỉ nằm trên bind mount |
| `/tmp/session.tmp` trên tmpfs | Vùng lưu trữ tạm được mount | Không còn sau khi tmpfs bị tháo | **Không** hiển thị các file thay đổi chỉ nằm trên tmpfs |

Đây là ranh giới quan trọng nhất khi sử dụng `docker diff`: **lệnh phản ánh thay đổi filesystem của container được quản lý bởi lớp ghi**, không phải nhật ký đầy đủ của mọi thao tác trên tất cả nơi lưu dữ liệu mà tiến trình có thể truy cập.

## 2. Cú pháp và ý nghĩa ba ký hiệu `A`, `C`, `D`

Cú pháp:

```bash
docker diff CONTAINER

# Dạng lệnh đầy đủ tương đương:
docker container diff CONTAINER
```

`CONTAINER` có thể là **tên**, **ID đầy đủ** hoặc **tiền tố ID đủ để phân biệt duy nhất**. Docker CLI gửi yêu cầu tới Docker daemon của context hiện tại; vì thế lệnh chỉ kiểm tra container thuộc daemon đang được chọn.

Kết quả gồm các dòng có dạng:

```text
A /path/to/new-file
C /path/to/changed-file
D /path/to/removed-file
```

| Ký hiệu | Từ gốc | Ý nghĩa trong `docker diff` | Ví dụ |
| --- | --- | --- | --- |
| **`A`** | Added | File hoặc thư mục được thêm vào filesystem của container | `A /app/generated.json` |
| **`C`** | Changed | File hoặc thư mục có thay đổi so với trạng thái gốc được ghi nhận | `C /app/config.yml` |
| **`D`** | Deleted | File hoặc thư mục có trong image đã bị xóa khỏi góc nhìn của container | `D /app/old.cfg` |

**`C` không có nghĩa nội dung văn bản chắc chắn khác.** Thay đổi metadata như quyền truy cập hoặc sở hữu file có thể làm filesystem ghi nhận thay đổi. Ngược lại, `docker diff` không hiển thị các dòng nội dung cũ/mới như `git diff`.

Một kết quả thực tế có thể chứa các thư mục cha, chẳng hạn:

```text
C /app
A /app/output.txt
```

`C /app` không khẳng định bản thân file ở `/app` đã đổi (vì `/app` là thư mục): nó có thể phản ánh thay đổi trạng thái hoặc các entry của thư mục. Khi đọc danh sách, ưu tiên xem **đường dẫn cụ thể và ngữ cảnh**.

### `docker diff` kiểm tra container đang chạy hay đã dừng?

Có thể dùng với container còn tồn tại trong daemon, kể cả **container đã thoát**:

```bash
docker ps -a
docker diff my-container
```

Đây là lợi thế khi chẩn đoán container gặp lỗi và dừng bất thường. Tuy nhiên, nếu container đã được **xóa** (ví dụ chạy với `--rm` rồi tiến trình kết thúc), Docker không còn đối tượng để `docker diff` kiểm tra. Writable layer tương ứng thông thường cũng đã bị xóa.

## 3. Lab 1 — Tạo đủ ba kiểu thay đổi: thêm, sửa, xóa

Lab này tạo một image có ba file ban đầu, sau đó dùng một container để thay đổi đúng các đường dẫn cần quan sát. Các tên `diff-lab` và `diff-lab:1.0` chỉ dành cho thực hành; tránh dùng nếu chúng đã thuộc một ứng dụng khác trong Docker daemon.

### Bước 1. Tạo Dockerfile

Trong một thư mục thực hành mới, tạo file `Dockerfile`:

```dockerfile
FROM alpine:3.23

RUN mkdir -p /lesson \
    && printf 'before\n' > /lesson/modify.txt \
    && printf 'remove-me\n' > /lesson/delete.txt \
    && printf 'keep-me\n' > /lesson/keep.txt

CMD ["sleep", "3600"]
```

Image chứa sẵn:

```text
/lesson/
├── modify.txt    # nội dung ban đầu: before
├── delete.txt    # nội dung ban đầu: remove-me
└── keep.txt      # nội dung ban đầu: keep-me
```

Build image:

```bash
docker build -t diff-lab:1.0 .
```

### Bước 2. Tạo container và quan sát trạng thái ban đầu

```bash
docker run -d \
  --name diff-lab \
  --label exercise=docker-diff \
  diff-lab:1.0

docker ps --filter 'name=diff-lab'
docker diff diff-lab
```

Ở thời điểm mới tạo, `docker diff diff-lab` có thể có ít hoặc không có dòng liên quan đến `/lesson`. Một số thành phần hoặc tiến trình runtime có thể tạo thay đổi ở đường dẫn khác; do đó không nên yêu cầu **toàn bộ kết quả phải rỗng** để xem lab là thành công.

### Bước 3. Thêm, sửa và xóa

```bash
docker exec diff-lab sh -c \
  'printf "after\n" > /lesson/modify.txt; \
   printf "new\n" > /lesson/new.txt; \
   rm /lesson/delete.txt'
```

Ba thao tác:

1. Ghi đè `/lesson/modify.txt` vốn đã có trong image.
2. Tạo mới `/lesson/new.txt`.
3. Xóa `/lesson/delete.txt` vốn đã có trong image.

### Bước 4. Đọc danh sách thay đổi

```bash
docker diff diff-lab
```

Những dòng quan trọng được kỳ vọng:

```text
C /lesson
C /lesson/modify.txt
A /lesson/new.txt
D /lesson/delete.txt
```

Thứ tự xuất hiện và các entry bổ sung có thể khác theo runtime, hệ điều hành và storage backend. Điều cần kiểm tra là **ba file mục tiêu** có trạng thái `C`, `A`, `D` tương ứng; không dùng thứ tự dòng làm tiêu chí kiểm thử.

Nếu muốn thu hẹp phần hiển thị trong shell Linux, có thể lọc theo đường dẫn:

```bash
docker diff diff-lab | grep '/lesson'
```

Trên PowerShell, câu lệnh tương đương để lọc kết quả hiển thị:

```powershell
docker diff diff-lab | Select-String '/lesson'
```

Đây là thao tác **lọc văn bản sau khi lệnh chạy**, vì `docker diff` không phải công cụ truy vấn regex và không cung cấp tùy chọn `--format` giống `docker ps`.

### Bước 5. Đối chiếu nội dung file

`docker diff` chỉ nêu **đường dẫn và loại thay đổi**. Để thấy nội dung file, cần công cụ bổ sung.

```bash
# Nội dung hiện tại trong container:
docker exec diff-lab cat /lesson/modify.txt

# Nội dung ban đầu trong image (tạo một container khác):
docker run --rm diff-lab:1.0 cat /lesson/modify.txt
```

Lệnh đầu in `after`; lệnh thứ hai in `before`. Cần phân biệt hai đối tượng: container mới tạo từ image có filesystem gốc, còn container `diff-lab` có writable layer riêng. Không có thao tác nào trong lab sửa image `diff-lab:1.0`.

Kiểm tra file không bị thay đổi:

```bash
docker exec diff-lab cat /lesson/keep.txt
```

File `keep.txt` còn nguyên trong container và thường **không xuất hiện** trong danh sách diff. Đây là cách xác minh `docker diff` không liệt kê toàn bộ filesystem, mà tập trung vào các đường dẫn được đánh dấu có thay đổi.

### Bước 6. Dừng container nhưng giữ lại để điều tra

```bash
docker stop diff-lab
docker ps -a --filter 'name=^/diff-lab$'
docker diff diff-lab
```

Sau `docker stop`, container chuyển sang trạng thái `exited` nhưng **chưa bị xóa**, nên vẫn có thể kiểm tra danh sách thay đổi. Chỉ sau khi hoàn tất các bài lab liên quan mới dùng `docker rm diff-lab` để xóa đối tượng.

## 4. Đọc kết quả đúng: `docker diff` không phải lịch sử thao tác

Lệnh `docker diff` trả về một **ảnh chụp trạng thái các đường dẫn khác biệt**, không phải chuỗi sự kiện theo thời gian.

| Hành động xảy ra trong container | Điều có thể thấy trong kết quả | Điều không thể suy ra |
| --- | --- | --- |
| Tạo file mới và file vẫn còn | `A /path/file` | Thời điểm, người tạo, nội dung file |
| Sửa file có sẵn từ image | `C /path/file` | Những dòng nào đổi, nguyên nhân đổi |
| Xóa file có sẵn từ image | `D /path/file` | Ai xóa hoặc lệnh nào xóa |
| Tạo file mới rồi xóa ngay | Có thể **không còn** entry khác biệt của file | Không thể kết luận file chưa từng tồn tại |
| Đổi tên file thuộc image | Có thể hiện qua các thay đổi kiểu xóa/thêm hoặc metadata | Không có ký hiệu riêng `R` để khẳng định thao tác rename |
| Sửa quyền sở hữu/quyền truy cập | Có thể có `C`, ngay cả khi nội dung không đổi | Không thể suy ra file đã đổi nội dung |
| Ghi đè file rồi khôi phục nội dung | Tùy cơ chế lưu trữ, vẫn có thể xuất hiện `C` | Không thể kết luận nội dung cuối cùng còn khác chỉ từ `C` |
| Ghi vào named volume | Không liệt kê các file chỉ thay đổi trên volume | Không có nghĩa volume không nhận dữ liệu |

`docker diff` không gắn timestamp cho từng thay đổi, không cung cấp danh tính tiến trình gây ra, không lưu lịch sử và không cho biết có bao nhiêu lần một file đã bị sửa. Nếu ứng dụng ghi file nhiều lần, bạn chỉ thấy trạng thái khác biệt hiện tại.

### Thay đổi file trong image không xóa image gốc

Khi xóa `/lesson/delete.txt` trong container, filesystem có thể dùng kỹ thuật **whiteout** để che file thuộc layer thấp hơn. Điều đó khiến container không còn nhìn thấy file, nhưng image và container mới tạo từ image **vẫn có file gốc**.

```bash
# File đã bị xóa trong diff-lab: lệnh dưới cần chạy khi container còn hoạt động.
# Nếu container vừa được stop ở Lab 1, khởi động lại trước:
docker start diff-lab
docker exec diff-lab sh -c 'test ! -e /lesson/delete.txt && echo "absent in container"'

# File vẫn tồn tại trong image ban đầu:
docker run --rm diff-lab:1.0 cat /lesson/delete.txt
```

Không dùng `docker diff` để “khôi phục nội dung” vì lệnh không thực hiện rollback. Khi cần trạng thái sạch, thông thường **tạo container mới từ image chuẩn** và gắn lại dữ liệu bền vững đúng vị trí.

### Thay đổi ở thư mục cha

Nếu file mới `/lesson/new.txt` được tạo, Docker có thể báo cả `C /lesson`. Thư mục có thay đổi entry hoặc metadata không đồng nghĩa mọi file con đều đổi. Nếu cần lập báo cáo, nên ưu tiên loại và đường dẫn của **entry cuối cùng** cùng kết quả kiểm tra thực tế.

## 5. Lab 2 — Vì sao thay đổi trên volume và tmpfs không xuất hiện?

Volume/bind mount/tmpfs được Docker trình bày **bên trong** cây thư mục của container nhưng có cơ chế lưu dữ liệu độc lập với writable layer. Vì vậy có thể thấy file bằng `docker exec cat` mà `docker diff` không liệt kê file đó.

### Bước 1. Tạo named volume và container có hai mount

```bash
docker volume create diff-lab-data

docker run -d \
  --name diff-mounted \
  --mount type=volume,src=diff-lab-data,dst=/data \
  --tmpfs /scratch:rw,size=8m \
  diff-lab:1.0
```

Ở đây:

- `/data` gắn named volume `diff-lab-data` để giữ dữ liệu khi container bị xóa.
- `/scratch` là vùng tmpfs tạm, dùng làm chỗ lưu dữ liệu trong vòng đời container.
- `/lesson` vẫn thuộc filesystem của container vì không bị gắn mount.

### Bước 2. Ghi cùng một kiểu file vào ba vị trí

```bash
docker exec diff-mounted sh -c \
  'printf "volume\n" > /data/mounted.txt; \
   printf "tmpfs\n" > /scratch/temp.txt; \
   printf "layer\n" > /lesson/from-container.txt'

docker exec diff-mounted sh -c \
  'cat /data/mounted.txt /scratch/temp.txt /lesson/from-container.txt'
```

Ba file đều có thể được đọc bên trong container. Nhưng khi chạy:

```bash
docker diff diff-mounted
```

Bạn sẽ thấy thay đổi của `/lesson/from-container.txt`, chẳng hạn `A /lesson/from-container.txt`; **không có các entry `A /data/mounted.txt` và `A /scratch/temp.txt` từ việc ghi dữ liệu lên các mount**. Một số mục thư mục do Docker/runtime chuẩn bị có thể xuất hiện tùy backend; hãy phân biệt **đường dẫn dữ liệu nằm trên mount** với thay đổi của lớp ghi.

### Bước 3. Đối chiếu cấu hình mount

```bash
docker inspect --format '{{json .Mounts}}' diff-mounted
docker inspect --format '{{json .HostConfig.Tmpfs}}' diff-mounted
docker volume inspect diff-lab-data
```

Trong `.Mounts`, kiểm tra `Type`, `Source`, `Destination`, `RW` của các mount được liệt kê. Tmpfs còn có thể được mô tả qua `HostConfig.Tmpfs`. Không nên kết luận filesystem không đổi chỉ vì `docker diff` rỗng; cần xem **nơi ứng dụng thực sự ghi**.

### Bước 4. Xóa container, kiểm tra vòng đời volume

```bash
docker rm -f diff-mounted

# Tạo container khác gắn lại volume cũ:
docker run --rm \
  --mount type=volume,src=diff-lab-data,dst=/data,readonly \
  alpine:3.23 cat /data/mounted.txt
```

Lệnh cuối vẫn in `volume` dù `diff-mounted` đã bị xóa. File `/scratch/temp.txt` không còn vì tmpfs đã bị tháo, còn `/lesson/from-container.txt` bị xóa cùng writable layer của container cũ. **Volume là tài nguyên có vòng đời riêng**, nên cần chính sách backup, quyền truy cập và dọn dẹp của nó.

### Bind mount cũng nằm ngoài phạm vi nội dung của diff

Giả sử host có thư mục `/home/me/config` được mount vào `/config` trong container:

```bash
# Ví dụ Linux host; chỉ chạy nếu đường dẫn nguồn thực sự tồn tại.
docker run --rm \
  --mount type=bind,src=/home/me/config,dst=/config \
  alpine:3.23 sh -c 'ls -la /config'
```

File được sửa qua `/config` đi vào filesystem của host, không nằm trong writable layer. Nếu mount **đọc/ghi**, container có thể sửa dữ liệu host; `docker diff` không phải công cụ để kiểm toán các thao tác đó. Nếu chỉ cần đọc cấu hình, gắn `readonly` hoặc `ro` trên bind mount.

## 6. Lab 3 — Kết hợp `--read-only` với vùng ghi hợp lệ

Một cách giảm thay đổi không mong muốn trong container là bật **root filesystem chỉ đọc**. Khi đó các thao tác tạo/sửa file ở phần root thông thường sẽ thất bại, nhưng các mount được cấu hình ghi vẫn có thể nhận dữ liệu.

Giữ volume `diff-lab-data` từ Lab 2, rồi chạy:

```bash
docker run -d \
  --name diff-readonly \
  --read-only \
  --mount type=volume,src=diff-lab-data,dst=/data \
  --tmpfs /tmp:rw,size=8m \
  diff-lab:1.0
```

Thử ghi vào thư mục `/lesson` thuộc root filesystem:

```bash
docker exec diff-readonly sh -c 'echo blocked > /lesson/blocked.txt'
```

Lệnh **được kỳ vọng thất bại** với lỗi tương tự `Read-only file system`. Cùng container đó, hai mount vẫn có thể ghi:

```bash
docker exec diff-readonly sh -c \
  'echo temporary > /tmp/runtime.txt; echo durable > /data/runtime.txt'

docker diff diff-readonly
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' diff-readonly
```

`HostConfig.ReadonlyRootfs` được kỳ vọng là `true`. Các file vừa ghi trong `/tmp` và `/data` sẽ **không xuất hiện như file A trong lớp ghi**. Kết quả `docker diff` vẫn có thể chứa một số entry do cách runtime chuẩn bị container; không nên coi kết quả rỗng tuyệt đối là tiêu chí an toàn duy nhất.

Ví dụ này chứng minh:

1. `--read-only` và `docker diff` liên quan đến **root filesystem/writable layer**.
2. Mount có quy tắc quyền ghi riêng; `--read-only` không tự chuyển volume thành `ro`.
3. Nếu ứng dụng cần file tạm và dữ liệu lâu dài, nên gắn **tmpfs cho dữ liệu tạm** và **volume cho dữ liệu bền vững** thay vì ghi tùy tiện vào root.

Sau khi đã kiểm tra, có thể dọn ba đối tượng phòng lab:

```bash
docker rm -f diff-readonly
docker rm -f diff-lab
docker volume rm diff-lab-data
```

**Chỉ chạy phần dọn dẹp nếu chính bạn đã tạo các đối tượng trên và không cần dữ liệu lab nữa.** `docker volume rm` xóa dữ liệu trong volume; việc dọn lab này không yêu cầu chạy các lệnh dọn toàn hệ thống như `docker system prune --volumes`.

## 7. Phân biệt `docker diff` với các lệnh quan sát khác

Khi điều tra sự cố, mỗi lệnh trả lời một câu hỏi khác nhau. Không nên ép `docker diff` trở thành công cụ kiểm tra log, CPU/RAM hoặc nội dung file.

| Câu hỏi | Lệnh phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Container nào còn tồn tại, trạng thái ra sao? | `docker ps -a` | Không liệt kê đường dẫn filesystem đã đổi |
| Đường dẫn nào được thêm, thay đổi, xóa sau khi container được tạo? | `docker diff CONTAINER` | Không trả nội dung/timestamp/tiến trình thực hiện |
| Image, CWD, mount, env và cấu hình container là gì? | `docker inspect CONTAINER` | Metadata không thay thế việc đọc dữ liệu thực tế |
| Ứng dụng ghi gì ra stdout/stderr? | `docker logs CONTAINER` | Tùy logging driver/cấu hình; không nhất thiết có log của file ứng dụng |
| CPU/RAM, I/O đang dùng bao nhiêu? | `docker stats CONTAINER` | Không cho biết file nào đã đổi |
| File hiện có nội dung gì? | `docker exec ... cat FILE` hoặc `docker cp` | Cần quyền đọc và công cụ phù hợp; `docker exec` yêu cầu container đang chạy |
| Image được build từ những layer/lệnh nào? | `docker image history IMAGE` | Mô tả lịch sử image, không phải thao tác runtime trong container |
| Layer ghi ước tính chiếm bao nhiêu dung lượng? | `docker ps -s` | Kích thước không thay thế danh sách đường dẫn đã đổi |

Ví dụ một quy trình đọc nhanh:

```bash
docker ps -a --filter 'name=my-service'
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  my-service
docker inspect --format '{{json .Mounts}}' my-service
docker diff my-service
docker logs --tail 100 my-service
```

Đọc theo thứ tự này giúp xác định **đúng đối tượng**, hiểu mount/cấu hình, rồi mới diễn giải thay đổi filesystem và log.

### `docker diff` khác `git diff`

`git diff` đối chiếu nội dung và metadata trong ngữ cảnh repository Git. `docker diff` chỉ liệt kê **loại và đường dẫn thay đổi** trong filesystem của **một container**. Không có patch dòng thêm/dòng xóa, commit, branch, author hoặc lịch sử thay đổi.

Nếu thật sự cần so sánh nội dung của một file, phải lấy dữ liệu từ container và từ một bản tham chiếu đáng tin cậy (image, artifact build hoặc snapshot/backup), rồi dùng công cụ so sánh riêng. Không tự giả định file được báo `C` chắc chắn bị chỉnh bằng tay.

### `docker diff` khác `docker commit`

`docker commit` tạo **image mới từ các thay đổi của container** tại thời điểm commit. Nó không phải chức năng của `docker diff` và không thay thế cách phát hành có thể lặp lại bằng Dockerfile/BuildKit. Khi commit container, nội dung nhạy cảm trong writable layer có nguy cơ được đưa vào image mới; dữ liệu bên trong volume không được đưa vào theo cách commit thông thường.

Trong quy trình build và phát hành chuẩn, hãy sửa **Dockerfile, cấu hình ứng dụng hoặc pipeline**, build image mới và triển khai lại. Chỉ dùng commit có chủ đích cho tình huống nghiên cứu, lưu bản chẩn đoán hoặc quy trình đã kiểm soát.

## 8. Kết hợp với Docker Compose

Compose quản lý nhiều service/container, nhưng `docker diff` vẫn hoạt động trên **từng container cụ thể**, không phải trực tiếp trên toàn bộ Compose project bằng một lệnh tổng hợp.

Ví dụ file `compose.yaml` trong thư mục Dockerfile của Lab 1:

```yaml
services:
  worker:
    build: .
    image: diff-lab:1.0
    volumes:
      - worker-data:/data

volumes:
  worker-data:
```

Chạy:

```bash
docker compose up -d --build
docker compose ps
docker compose ps -q worker
```

Lệnh `docker compose ps -q worker` trả về ID của container thuộc service `worker`. Nếu service có nhiều replica, lệnh có thể trả về **nhiều ID**. Chọn **một ID thực tế** để kiểm tra với `docker diff`.

Ví dụ tạo hai thay đổi trong container của service:

```bash
docker compose exec -T worker sh -c \
  'echo compose-layer > /lesson/compose.txt; \
   echo compose-volume > /data/compose.txt'

# Thay CONTAINER_ID bằng một ID từ docker compose ps -q worker:
docker diff CONTAINER_ID
```

Kết quả sẽ thể hiện file được thêm trong `/lesson`, nhưng không liệt kê file mới chỉ nằm trên volume `/data`. Để xem mount:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Một vài điểm vận hành:

- `docker compose up --force-recreate` có thể tạo **container mới với writable layer mới**. `docker diff` của container cũ không thể được xem sau khi container cũ bị xóa.
- `docker compose run --rm worker ...` xóa container sau khi chạy xong; nếu cần điều tra bằng `docker diff`, tránh xóa đối tượng trước khi thu thập thông tin.
- Dữ liệu trong `worker-data` có vòng đời riêng. Lệnh `docker compose down` thông thường giữ named volume; `docker compose down -v` có thể xóa volume đó và dữ liệu bên trong.

Khi kết thúc **bài lab Compose riêng biệt** và xác nhận không cần dữ liệu, có thể dùng:

```bash
docker compose down -v
```

Trong môi trường thật, không chạy `down -v` chỉ để xóa container; hãy quản lý dữ liệu bền vững theo quy trình backup và dọn volume rõ ràng.

## 9. Quy trình điều tra container có thay đổi bất thường

Giả sử một container chạy API đột nhiên đọc cấu hình khác với bản phát hành. Nhóm vận hành nghi ngờ có file bị sửa trong container. Một quy trình có chứng cứ:

### Bước 1. Xác nhận đúng Docker daemon và container

```bash
docker context show
docker ps -a --filter 'name=api'
docker inspect --format '{{.Name}} {{.Id}} {{.Image}} {{.State.Status}}' CONTAINER
```

Đừng suy ra container có tên giống nhau trên các máy hay các lần triển khai là cùng một đối tượng. Khi container bị xóa/tạo lại, **ID và writable layer thay đổi**.

### Bước 2. Xác định image gốc và vị trí mount

```bash
docker inspect --format '{{.Image}}' CONTAINER
docker inspect --format '{{json .Mounts}}' CONTAINER
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' CONTAINER
```

Nếu đường dẫn nghi vấn nằm trên mount, cần kiểm tra **volume, bind mount hoặc kho dữ liệu bên ngoài**. `docker diff` không cho biết dữ liệu trên mount đã đổi ra sao.

### Bước 3. Lấy danh sách khác biệt

```bash
docker diff CONTAINER
```

Phân nhóm theo mục đích:

| Loại đường dẫn | Ví dụ | Cách diễn giải ban đầu |
| --- | --- | --- |
| Cấu hình | `C /etc/myapp/config.yml` | Có thay đổi cấu hình trong layer; cần đối chiếu nội dung và nguồn cấu hình |
| File runtime | `A /run/myapp.pid` | Có thể là file PID sinh ra khi khởi động, chưa chắc bất thường |
| Cache | `A /var/cache/app/index` | Ứng dụng có thể tạo cache hợp lệ; cần đánh giá vòng đời và dung lượng |
| File dữ liệu | `A /var/lib/app/data.db` | Cần xem ứng dụng có đang ghi dữ liệu bền vào writable layer không |
| File hệ thống | `C /usr/bin/tool` | Có khả năng runtime sửa binary; cần đối chiếu artifact và quy trình cập nhật |
| File bị xóa | `D /app/default.cfg` | Có thể là cleanup hợp lệ hoặc cấu hình bị xóa không mong muốn |

**Không gán nhãn “bị tấn công” chỉ vì thấy `C` hoặc `A`.** Nhiều ứng dụng có hành vi ghi file hợp lệ. Cần dựa trên baseline triển khai, nội dung file, lịch sử phát hành, log, events và hoạt động của ứng dụng.

### Bước 4. Đối chiếu nội dung hoặc metadata để tìm nguyên nhân

Với container đang chạy:

```bash
docker exec CONTAINER sh -c 'ls -l /app/config.yml; cat /app/config.yml'
```

Nếu container đã dừng, `docker exec` không hoạt động. Có thể dùng `docker cp` để **sao chép file hiện có** từ container sang host phục vụ điều tra:

```bash
# Lấy file từ container đã dừng hoặc đang chạy nếu file tồn tại:
docker cp CONTAINER:/app/config.yml ./config-from-container.yml
```

Tên và đường dẫn trên chỉ là ví dụ; điều chỉnh theo trường hợp thực tế. `docker cp` cần quyền truy cập Docker daemon và vị trí đích ghi được trên host. File cấu hình có thể chứa bí mật, vì vậy phải quản lý file trích xuất theo quy định bảo vệ dữ liệu. Nếu file đã bị xóa, không thể `docker cp` trực tiếp nội dung đã xóa chỉ dựa vào `docker diff`.

### Bước 5. Kiểm tra tác động, sửa nguồn phát hành

```bash
docker logs --tail 200 CONTAINER
docker ps -s --filter 'name=api'
```

Nếu ứng dụng liên tục ghi database/cache/log lớn vào writable layer, cần sửa cấu hình đường dẫn ghi, thêm volume đúng mục đích hoặc chuyển log sang stdout/stderr. Nếu chương trình tự sửa code/config ở runtime, cần xác định lý do và chuyển thay đổi có chủ đích vào Dockerfile hoặc cấu hình triển khai để bảo đảm có thể tái tạo.

Đừng biến `docker diff` thành một bước “đồng bộ file ngược về image” tự động. Với hệ thống quan trọng, thay đổi phải đi qua source control, review, build và phát hành có kiểm soát.

## 10. Các lỗi và hiểu nhầm thường gặp

| Hiện tượng | Giải thích khả dĩ | Bước xác minh |
| --- | --- | --- |
| `docker diff` báo không tìm thấy container | Sai daemon/context, sai tên/ID hoặc đối tượng đã bị xóa | `docker context show`; `docker ps -a` |
| `docker diff` rỗng nhưng ứng dụng có ghi dữ liệu | Dữ liệu nằm trên volume, bind mount hoặc tmpfs | `docker inspect --format '{{json .Mounts}}' CONTAINER` và kiểm tra nơi ghi |
| Có `C /etc` và nhiều mục khác khi mới chạy | Tiến trình/runtime có thể tự tạo hoặc cập nhật file lúc khởi động | Đối chiếu baseline của image và hành vi ứng dụng |
| `C` nhưng so sánh nội dung không thấy đổi | Có thể thay đổi metadata hoặc filesystem đã copy-up file | Kiểm tra metadata và driver; không suy diễn `C` luôn là diff nội dung |
| Có `A /app/log.txt` nhưng `docker logs` rỗng | Ứng dụng ghi file thay vì stdout/stderr | Kiểm tra cấu hình logging và nội dung file |
| `D /app/file` nhưng image khác vẫn có file | Xóa trong container không xóa layer gốc của image | Tạo container mới từ image và kiểm tra |
| Dừng container rồi vẫn xem được `docker diff` | Container còn tồn tại ở trạng thái `exited` | `docker ps -a`; chỉ mất khi container bị xóa |
| Chạy với `--rm` xong không xem được diff | Container đã tự xóa sau khi kết thúc | Chạy lại không dùng `--rm` khi cần giữ chứng cứ |
| Sau deploy mới không thấy file từng được báo `A` | Container mới có writable layer mới | Kiểm tra ID triển khai, volume và chính sách lưu dữ liệu |
| `docker diff` báo nhiều file nhưng `docker ps -s` rất nhỏ hoặc ngược lại | Danh sách entry không phản ánh kích thước; mức chiếm chỗ phụ thuộc nội dung/driver | Kiểm tra dung lượng, mounts và loại file thực tế |
| Dữ liệu biến mất sau `docker rm` | File chỉ nằm trong writable layer, chưa đưa vào volume/storage bền vững | Xem Dockerfile/mount/backup; sửa kiến trúc lưu trữ |

### Vì sao `docker diff` không hiển thị nội dung thay đổi?

Đầu ra của lệnh là **danh sách entry và mã trạng thái**, không phải patch. Ví dụ `C /etc/app.conf` không cho biết thay đổi từ `port=8080` sang `port=9090`. Cần đọc file đang tồn tại, đối chiếu bản gốc từ image hoặc artifact, rồi dùng công cụ so sánh nội dung.

### Vì sao không nên xem kết quả `docker diff` là nhật ký kiểm toán?

Một tác nhân có quyền thay đổi file có thể tạo và xóa file trước khi bạn kiểm tra, hoặc ghi dữ liệu vào volume thay vì writable layer. `docker diff` không lưu **ai thực hiện**, **lúc nào**, **lệnh gì** và **mục đích gì**. Để có chứng cứ theo thời gian, cần log ứng dụng, log truy cập/điều phối, audit ở host và hệ thống giám sát phù hợp với mô hình bảo mật.

## 11. Thực hành tốt về vận hành và bảo mật

### 11.1. Xem writable layer là dữ liệu tạm

Writable layer tiện cho file phát sinh khi chạy nhưng **không phải kho dữ liệu bền vững**. Các file quan trọng như database, upload, file cần backup phải được thiết kế lưu trữ thích hợp; khi container bị xóa, writable layer thường cũng bị xóa.

### 11.2. Hạn chế khả năng sửa file hệ thống

Nếu ứng dụng chỉ cần đọc mã nguồn và cấu hình, có thể bật `--read-only` và cấp các vùng ghi được kiểm soát bằng tmpfs/volume. Kết hợp chạy user không đặc quyền, hạn chế capabilities, thiết lập quyền volume phù hợp và không chạy privileged nếu không cần thiết. **Không có một lệnh `docker diff` nào thay cho cơ chế ngăn ngừa thay đổi.**

### 11.3. Giữ image có thể tái tạo

Sửa code/config trong container rồi dùng `docker commit` tạo image mới có thể giúp thí nghiệm nhanh, nhưng khó tái hiện và dễ mang theo file nhạy cảm. Với Dockerfile/BuildKit, nên xây lại artifact từ source/lockfile và kiểm tra dependency, image digest/SBOM theo yêu cầu chuỗi cung ứng.

### 11.4. Thu thập chứng cứ trước khi xóa container lỗi

Khi sự cố xảy ra, nếu quy trình cho phép, thu thập ID, image ID, cấu hình mount, `docker diff`, log, exit code và những file cần điều tra **trước khi xóa hoặc tái tạo container**. Việc restart cùng container có thể phát sinh thêm thay đổi; việc recreate có thể làm mất layer cũ.

### 11.5. Hiểu giới hạn của điểm quan sát

Khi chạy `docker diff` trên container còn hoạt động, ứng dụng vẫn có thể tiếp tục ghi file trong lúc kiểm tra. Kết quả phản ánh tình trạng được daemon quan sát ở thời điểm thực hiện, **không phải snapshot bất biến nhất quán cho mục đích pháp chứng**. Khi cần chứng cứ chính xác, thiết kế quy trình snapshot/backup và audit theo khả năng nền tảng.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** `docker diff` dùng để làm gì? Ký hiệu `A`, `C`, `D` có nghĩa gì?

**Câu 2.** Image có file `/app/settings.yml`. Trong container, ứng dụng sửa nội dung file. Docker diff có khả năng hiển thị ký hiệu nào? Có cho biết chính xác dòng YAML nào thay đổi không?

**Câu 3.** Container tạo rồi xóa `/tmp/test.txt` trong vòng vài giây. Sau đó `docker diff` không có dòng cho file này. Có thể kết luận file chưa từng tồn tại không?

**Câu 4.** Ứng dụng tạo `/data/orders.db` trên named volume. Vì sao `docker diff` có thể không có dòng nào liên quan đến database dù dữ liệu được ghi liên tục?

**Câu 5.** Khi đã `docker stop` container, có thể dùng `docker diff` nữa không? Nếu trước đó chạy container bằng `--rm` thì điều gì có thể xảy ra?

**Câu 6.** Một container có `C /etc/myapp.conf`. Có thể xác định ai đã sửa file và lúc nào chỉ bằng `docker diff` không? Nêu hai nguồn thông tin cần kết hợp thêm.

**Câu 7.** Vì sao `docker ps -s` và `docker diff` không thay thế nhau? Khi điều tra writable layer ngày càng lớn nên phối hợp hai lệnh thế nào?

**Câu 8.** Bạn muốn đặt root filesystem chỉ đọc nhưng ứng dụng vẫn phải ghi file tạm và database. Hãy đề xuất các mount và giải thích kết quả `docker diff` sẽ phản ánh những gì.

**Câu 9.** Trong Compose, service `worker` có ba bản sao. Vì sao phải lấy ID của từng container trước khi dùng `docker diff`?

**Câu 10.** Nếu phát hiện thay đổi hợp lệ trong `/app/config.yml` ở production, cách phát hành thay đổi bền vững hơn là gì?

### Gợi ý đáp án

1. Liệt kê đường dẫn được **thêm (`A`), thay đổi (`C`), xóa (`D`)** trong filesystem của container so với image.
2. Thường là `C /app/settings.yml`; không có phần nội dung dòng cũ/mới. Phải đọc/so sánh file bằng công cụ khác.
3. **Không.** `docker diff` là danh sách trạng thái hiện tại, không lưu lịch sử các thao tác đã xảy ra.
4. Dữ liệu của volume được lưu ngoài writable layer của container; cần kiểm tra volume hoặc hệ thống lưu trữ tương ứng.
5. **Có**, nếu container vẫn tồn tại. Với `--rm`, container có thể tự bị xóa sau khi dừng nên không còn đối tượng để diff.
6. Không. Kết hợp log ứng dụng, audit ở host, log triển khai/sự kiện hệ thống và đối chiếu artifact.
7. `docker ps -s` giúp ước lượng dung lượng writable layer; `docker diff` cho biết **đường dẫn và loại thay đổi**. Kết hợp để định vị file tạo dung lượng lớn.
8. Bật `--read-only`; tmpfs cho dữ liệu tạm, volume hoặc storage phù hợp cho database. `docker diff` không liệt kê nội dung chỉ thay đổi trên các mount đó.
9. Mỗi bản sao có **ID và writable layer riêng**, có thể khác nhau dù cùng image. `docker diff` nhận một container cho mỗi lần gọi.
10. Đưa cấu hình vào source/config quản lý có phiên bản, review, build/triển khai artifact mới và dùng mount/secret management nếu là dữ liệu cấu hình runtime.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): cú pháp và ba loại thay đổi `A`, `D`, `C`.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): quan hệ giữa writable layer và các loại mount.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): image layers, writable layer và cơ chế copy-on-write.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời volume và dữ liệu nằm ngoài layer.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mount và tác động tới dữ liệu trên host.
- [Docker Docs — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): lưu trữ tạm thời cho Linux container.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc cấu hình và mount của container.
- [Docker Docs — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): tạo image từ thay đổi của container và phạm vi dữ liệu.

**Điểm cần nhớ:** `docker diff` là phép quan sát nhanh **các đường dẫn khác biệt trong lớp ghi của một container**; nó không cho biết nội dung đã đổi, lịch sử thao tác hay dữ liệu thay đổi trong volume/bind mount/tmpfs. Hãy đọc kết quả cùng cấu hình mount, image gốc, log và mục tiêu lưu trữ của ứng dụng để xác định thay đổi nào là hợp lệ và thay đổi nào cần xử lý.
