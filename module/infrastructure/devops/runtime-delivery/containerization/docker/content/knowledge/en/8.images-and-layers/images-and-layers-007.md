# Copy-on-write và ảnh hưởng khi sửa tệp thuộc lớp chỉ đọc

## Mục tiêu và bối cảnh

Trong chương **Image và layer** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta cần hiểu Docker Engine tổ chức image và filesystem của container như thế nào. Kiến thức này giải thích vì sao nhiều container dùng chung một image mà vẫn sửa được file riêng, vì sao thay một file nhỏ đôi khi làm dung lượng lớp ghi tăng đáng kể, và vì sao việc xóa file trong container không nhất thiết làm image nhỏ đi.

Module hướng tới năng lực vận hành Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit và Compose, đồng thời tối ưu bản dựng, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý lỗi triển khai. Cơ chế **copy-on-write (CoW)** liên kết tất cả những mục tiêu đó: nó ảnh hưởng trực tiếp tới hiệu năng ghi, quản lý dữ liệu, vòng đời container và độ an toàn của artifact khi phát hành.

Sau bài học, người học có thể:

1. Phân biệt lớp chỉ đọc của image với lớp ghi riêng của từng container.
2. Giải thích cách filesystem hợp nhất (union filesystem) xử lý đọc, sửa, tạo và xóa tệp, đặc biệt là thao tác *copy-up* và dấu *whiteout*.
3. Dự đoán trạng thái tệp sau `docker restart`, sau khi container bị xóa/tạo lại và giữa hai container cùng image.
4. Phân biệt file nằm trong writable layer với file nằm trong named volume, bind mount hoặc `tmpfs`.
5. Hiểu tác động của copy-on-write lên dung lượng, I/O, Dockerfile layers, build cache và khả năng gỡ bỏ dữ liệu nhạy cảm.
6. Kiểm chứng các kết luận bằng `docker diff`, `docker image history`, `docker ps --size` và những lệnh Docker liên quan.

> **Ý chính:** “Image layer chỉ đọc” nghĩa là **lớp gốc không bị sửa trực tiếp**. Khi ứng dụng ghi vào một tệp vốn nằm ở lớp chỉ đọc, storage driver có thể sao chép tệp đó lên vùng ghi của container rồi sửa bản sao; container nhìn thấy kết quả mới, còn image gốc và những container khác vẫn thấy dữ liệu cũ.

## 1. Từ image layer tới filesystem nhìn thấy trong container

Một Docker image thường gồm nhiều lớp nội dung filesystem và metadata cấu hình. Các lớp filesystem của image là bất biến theo nội dung của artifact: khi muốn thay mã hoặc package của image, ta tạo một bản build mới thay vì sửa dữ liệu trong lớp image cũ. Nhiều container có thể tham chiếu chung những lớp image đã được giải nén trên host mà không phải sao chép toàn bộ image mỗi lần tạo container.

Khi tạo container từ image, Docker Engine và snapshotter/storage driver cung cấp một vùng **writable layer** dành cho container đó. Tiến trình bên trong thấy một cây thư mục hợp nhất: thư mục và file từ các layer chỉ đọc vẫn xuất hiện như thể chúng thuộc một filesystem thông thường, còn thay đổi của container được ghi ở vùng riêng.

```mermaid
flowchart TB
    I["Image myapp:1.0"] --> L1["Lower layer 1<br/>hệ điều hành, thư viện"]
    I --> L2["Lower layer 2<br/>mã ứng dụng, config mặc định"]
    L1 --> A["Góc nhìn filesystem của A"]
    L2 --> A
    L1 --> B["Góc nhìn filesystem của B"]
    L2 --> B
    UA["Writable layer A"] --> A
    UB["Writable layer B"] --> B
    A --> PA["Tiến trình container A"]
    B --> PB["Tiến trình container B"]
```

Hai container cùng image có thể chạy đồng thời: A sửa `/app/config.yml` thì B không tự nhận thay đổi đó. Docker không tạo một bản image mới sau mỗi thao tác ghi.

### 1.1. Các thuật ngữ phải phân biệt

| Thuật ngữ | Ý nghĩa | Điều không nên suy ra |
| --- | --- | --- |
| **Image layer** | Nội dung filesystem có thể được dùng chung giữa image/container | Mỗi layer luôn là một thư mục mà người dùng phải tự quản lý |
| **Read-only lower layers** | Các lớp image được dùng làm nguồn đọc của container | Ứng dụng hoàn toàn không thể sửa file đang nhìn thấy |
| **Writable layer / upper layer** | Vùng chứa thay đổi riêng của container | Là nơi thích hợp để giữ database lâu dài |
| **Merged view** | Cây filesystem mà tiến trình trong container nhìn thấy | Một bản sao vật lý độc lập của mọi file lower |
| **Copy-up** | Đưa một đối tượng từ lớp dưới lên lớp ghi khi cần thay đổi | Lúc nào cũng sao chép toàn bộ image |
| **Whiteout** | Dấu cho biết một entry lớp dưới phải bị che trong góc nhìn hợp nhất | Dữ liệu của entry đó đã bị xóa vật lý khỏi image |
| **Volume/bind mount** | Storage gắn vào đường dẫn bên trong container | Mọi ghi ở đường dẫn đó đều đi vào writable layer |

Trên Linux, Docker có thể dùng các cơ chế dựa trên OverlayFS như storage driver `overlay2` hoặc snapshotter `overlayfs` của containerd. Tên và vị trí lưu trữ cụ thể phụ thuộc phiên bản Engine, image store, filesystem host và cấu hình. Những ví dụ về `lowerdir`, `upperdir` và `merged` dưới đây giải thích **mô hình OverlayFS**, không áp dụng nguyên xi cho mọi storage driver hay Docker Desktop.

### 1.2. Mô hình OverlayFS: `lowerdir`, `upperdir`, `workdir`, `merged`

Trong một cách bố trí OverlayFS điển hình:

- **`lowerdir`** chứa các lớp image được dùng làm nguồn đọc, có thể gồm nhiều lớp xếp thứ tự.
- **`upperdir`** chứa file mới, file đã copy-up và các dấu xóa được tạo trong quá trình container chạy.
- **`workdir`** là vùng làm việc nội bộ mà OverlayFS yêu cầu; không phải nơi ứng dụng lưu dữ liệu.
- **`merged`** là góc nhìn hợp nhất mà container sử dụng.

```mermaid
flowchart LR
    L["lowerdir<br/>/etc/app.ini = version 1"] --> M["merged<br/>/etc/app.ini"]
    U["upperdir<br/>ban đầu chưa có app.ini"] --> M
    W["Process ghi app.ini"] --> M
    M --> C["copy-up khi cần"]
    C --> U2["upperdir<br/>/etc/app.ini = version 2"]
    U2 --> R["merged đọc version 2"]
    L -. "Vẫn giữ version 1" .-> R
```

**Không chỉnh trực tiếp thư mục nội bộ** của storage driver như `/var/lib/docker/overlay2` hoặc đường dẫn snapshotter của containerd. Docker Engine quản lý chúng, và việc thay đổi bằng công cụ ngoài có thể gây mất nhất quán, lỗi image/container hoặc hỏng dữ liệu.

## 2. Cơ chế copy-on-write xảy ra khi nào?

### 2.1. Đọc một tệp thuộc image: thường không phải sao chép

Khi tiến trình gọi `open()` để đọc `/app/config.yml` và tệp chỉ tồn tại ở lower layer, OverlayFS có thể phục vụ nội dung đó trực tiếp từ lớp dưới. Tạo một container mới hay đọc file không có nghĩa Docker phải copy-up toàn bộ file vào writable layer.

Nếu nhiều container cùng đọc một thư viện trong base image, các lớp image vẫn có thể được dùng chung. Hệ điều hành có thể tận dụng page cache, nhưng việc chia sẻ cache phụ thuộc filesystem và cơ chế kernel; không nên đồng nhất page cache với cơ chế copy-on-write của Docker.

### 2.2. Ghi lần đầu lên file lower: copy-up

Khi ứng dụng ghi hoặc mở để thay đổi một file chỉ có ở lower layer, OverlayFS **thường copy-up toàn bộ file đó** lên upper layer trước khi thay đổi. Những lần ghi tiếp theo trên file đã nằm ở upper layer không cần copy-up từ lower lần nữa.

Ví dụ image chứa tệp `/app/report.db` dung lượng 700 MiB. Nếu ứng dụng sửa vài byte ở giữa tệp đó trong writable layer, lần ghi đầu có thể khiến OverlayFS sao chép một file lớn vào upper layer. Điều này có thể tạo chi phí I/O và dung lượng không tương xứng với số byte ứng dụng thay đổi.

**Ngoại lệ cần hiểu:** Một số tính năng tối ưu của OverlayFS, chẳng hạn `metacopy`, có thể hoãn sao chép dữ liệu khi chỉ đổi metadata; reflink hoặc phương thức snapshotter khác có thể có hành vi khác. Vì thế nói “mọi thao tác chạm file đều copy toàn bộ nội dung” là quá tuyệt đối. Với Docker trên OverlayFS thông thường, mô hình copy-up của file khi ghi là nền tảng tốt để dự đoán chi phí.

### 2.3. Tạo file mới: ghi thẳng vào lớp ghi

Nếu file `/tmp/new.log` chưa tồn tại ở các lower layer và vị trí đó không được mount riêng, nó được tạo trong writable layer của container. Không có file lower tương ứng để copy-up. Lưu lượng ghi và dữ liệu mới vẫn chiếm tài nguyên đĩa/host, dù chúng không thay đổi image.

### 2.4. Xóa tệp lower: tạo whiteout để che khuất

Giả sử image có `/app/default.conf`, ứng dụng chạy `rm /app/default.conf`. Docker không thể sửa trực tiếp lớp image chỉ đọc, nên union filesystem ghi nhận một **whiteout** trong vùng ghi. Trong cây `merged`, file trông như đã biến mất, nhưng bytes của file trong lower layer vẫn tồn tại để các container khác dùng.

Nếu upper layer bị xóa cùng container, whiteout cũng biến mất. Container mới từ image ban đầu sẽ nhìn thấy `/app/default.conf` trở lại. Với OverlayFS, một thư mục bị che hoặc thay thế có thể cần dấu opaque/whiteout phù hợp; chi tiết cấu trúc đặc biệt phụ thuộc triển khai.

### 2.5. `chmod`, `chown`, rename và sửa metadata

Thao tác đổi quyền hoặc ownership có thể kích hoạt copy-up dù nội dung file không đổi, tùy khả năng tối ưu metadata của storage driver. Rename/move một file từ lower layer cũng có thể cần thao tác lên lớp ghi và các dấu che tương ứng; rename cả thư mục lower có những hạn chế riêng của OverlayFS. Không dựa vào giả định rằng “không sửa bytes thì không dùng thêm dung lượng”.

| Thao tác lên đường dẫn nằm trong image | Góc nhìn bên trong container | Hệ quả thường gặp ở upper layer |
| --- | --- | --- |
| `cat /app/a.txt` | Đọc nội dung cũ | Không cần copy-up để chỉ đọc |
| `printf ... > /app/a.txt` | File hiển thị nội dung mới | Copy-up nếu file chỉ có ở lower rồi ghi |
| `touch /app/new.txt` | Xuất hiện file mới | Tạo entry mới trong upper |
| `rm /app/a.txt` | File biến mất | Whiteout che entry lower |
| `chmod 600 /app/a.txt` | Quyền thay đổi trong container | Có thể copy-up metadata/file |
| `docker restart <container>` | Thay đổi vẫn tồn tại | Dùng lại writable layer cũ |
| Xóa container rồi tạo lại từ image | Trở về nội dung từ image | Upper layer/whiteout cũ bị bỏ |

Các mô tả trên áp dụng khi đường dẫn thuộc union filesystem. **Một đường dẫn đã mount volume, bind mount hoặc `tmpfs` có vòng đời và cơ chế ghi riêng**, phải kiểm tra trước khi kết luận.

## 3. Bài thực hành: chứng minh copy-up, whiteout và tính độc lập của image

**Môi trường:** Docker Engine trên máy Linux dùng để học, quyền chạy Docker CLI, kết nối registry để tải `alpine:3.22` nếu chưa có. Ví dụ dùng các tên `cow07-*` và image `local/cow07-lab:1.0`; chỉ chạy khi không trùng tài nguyên có sẵn. Không thao tác trực tiếp với thư mục storage driver.

### 3.1. Tạo image có hai file thuộc lớp chỉ đọc

Tạo một thư mục thử nghiệm `cow07-lab/` và file `Dockerfile`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /lab \
    && printf 'version=image\n' > /lab/state.txt \
    && printf 'from-lower-layer\n' > /lab/keep.txt
CMD ["sleep", "3600"]
```

Thực hiện trong thư mục chứa `cow07-lab/`:

```bash
docker build -t local/cow07-lab:1.0 ./cow07-lab
docker image inspect local/cow07-lab:1.0 \
  --format '{{.Id}}'
docker image history local/cow07-lab:1.0
```

Các file `/lab/state.txt` và `/lab/keep.txt` được tạo trong bước build, trở thành nội dung của image. `CMD` chỉ chọn tiến trình mặc định khi chạy image, không tự thêm một bản copy của các file.

### 3.2. Chạy hai container cùng image

```bash
docker run -d --name cow07-a local/cow07-lab:1.0
docker run -d --name cow07-b local/cow07-lab:1.0

docker exec cow07-a cat /lab/state.txt
docker exec cow07-b cat /lab/state.txt
```

Kỳ vọng cả hai cùng in `version=image`. Mỗi container có writable layer riêng mặc dù image được dùng chung.

### 3.3. Sửa file cũ, tạo file mới, xóa file cũ

```bash
# Sửa một file có sẵn trong image: copy-up nếu dùng OverlayFS.
docker exec cow07-a sh -c \
  'printf "version=container-a\n" > /lab/state.txt'

# Tạo file không có trong image.
docker exec cow07-a sh -c \
  'printf "created-at-runtime\n" > /lab/new.txt'

# Xóa file đến từ image trong góc nhìn của container A.
docker exec cow07-a rm /lab/keep.txt

# Quan sát thay đổi trong writable layer.
docker diff cow07-a

# B vẫn đọc thấy dữ liệu gốc.
docker exec cow07-b cat /lab/state.txt
docker exec cow07-b cat /lab/keep.txt
```

Đầu ra `docker diff cow07-a` có thể chứa những entry như sau:

```text
C /lab
C /lab/state.txt
A /lab/new.txt
D /lab/keep.txt
```

Chữ `C` = changed, `A` = added, `D` = deleted. Thứ tự và các dòng khác có thể phụ thuộc runtime/image. `D` ở đây mô tả entry không còn trong **merged view** của container A; nó không chứng minh file bị xóa vật lý khỏi image hay registry.

### 3.4. Restart khác recreate

```bash
# Restart đúng container A: upper layer còn đó.
docker restart cow07-a
docker exec cow07-a cat /lab/state.txt
docker exec cow07-a sh -c 'test ! -e /lab/keep.txt && echo hidden'

# Xóa A và tạo container mới bằng image cũ.
docker stop cow07-a
docker rm cow07-a
docker run -d --name cow07-a local/cow07-lab:1.0
docker exec cow07-a cat /lab/state.txt
docker exec cow07-a cat /lab/keep.txt

# Dọn đúng hai container demo, chưa xóa image nếu còn dùng cho bài.
docker stop cow07-a cow07-b
docker rm cow07-a cow07-b
```

Kỳ vọng sau `docker restart`, A vẫn in `version=container-a` và `keep.txt` vẫn bị che. Sau `docker rm` và tạo mới, A trở lại `version=image`, thấy lại `keep.txt`; B không bao giờ nhận sửa đổi riêng của A.

**Vì sao?** `restart` giữ nguyên đối tượng container với lớp ghi của nó; `rm` hủy đối tượng và writable layer. Đây là khác biệt cốt lõi khi dùng `docker compose up` có recreate hoặc khi hệ thống triển khai thay instance trên một host khác.

### 3.5. Kiểm tra dung lượng nhưng không suy diễn quá mức

```bash
docker ps --size
docker system df
docker system df -v
docker image history local/cow07-lab:1.0
```

`docker ps --size` có thể hiển thị dung lượng writable layer và virtual size của container. `docker system df -v` giúp quan sát cách Docker tính mức chia sẻ image/build cache. Những số liệu này **không thay thế** phép đo số byte thực ghi khi copy-up, vì nén image, filesystem metadata, cache, deduplication, sparse files và storage driver có thể làm các thước đo khác nhau.

Để minh họa chi phí copy-up của một file lớn, có thể tạo image lab khác chứa file dữ liệu vài chục MiB rồi đo chênh lệch trước/sau ghi. Không cần thực hiện thí nghiệm đó trên production; không dùng writable layer làm nơi thường xuyên cập nhật một file dữ liệu lớn chỉ vì thao tác này có vẻ đơn giản.

## 4. Nếu đường dẫn được mount, copy-on-write của image không quyết định việc ghi

Một nhầm lẫn phổ biến là “mọi file trong container đều nằm trong writable layer”. Thực tế, khi Docker mount một volume hoặc thư mục host vào một đường dẫn, các thao tác tại đường dẫn đó đi tới **nguồn mount**. Chúng không đơn giản là sửa một bản copy-up của file trong image.

| Vị trí ghi | Khi ghi có copy-up từ image không? | Sau khi xóa container |
| --- | --- | --- |
| File lower layer thuộc root filesystem của container | Thường có khi sửa lần đầu trên OverlayFS | Thay đổi ở upper layer bị xóa |
| File được tạo mới trong writable layer | Không cần sao chép file cũ | File mới bị xóa theo container |
| **Named volume** | Đường ghi dùng volume, không phải upper layer | Volume thường vẫn tồn tại |
| **Bind mount** | Ghi trực tiếp vào dữ liệu host theo quyền/mount | File trên host vẫn tồn tại |
| **`tmpfs`** | Ghi vào filesystem trong bộ nhớ | Dữ liệu mất khi mount bị dỡ/container dừng |

Vòng đời volume có những tùy chọn xóa riêng: `docker rm -v` có thể xóa anonymous volumes liên quan, nhưng không tự xóa named volumes; `docker compose down -v` có thể xóa named volumes khai báo trong dự án. Vì vậy phải xem cụ thể lệnh và kiểu volume, không kết luận từ cụm “xóa container” chung chung.

### 4.1. Kiểm chứng named volume độc lập với upper layer

Ví dụ tiếp tục dùng image `local/cow07-lab:1.0` đã build ở mục 3:

```bash
docker volume create cow07-data

# Container tồn tại ngắn; file được ghi vào named volume.
docker run --rm \
  --mount type=volume,source=cow07-data,target=/data \
  local/cow07-lab:1.0 \
  sh -c 'printf "stored-in-volume\n" > /data/value.txt'

# Container mới vẫn đọc được file.
docker run --rm \
  --mount type=volume,source=cow07-data,target=/data,readonly \
  local/cow07-lab:1.0 cat /data/value.txt

docker volume inspect cow07-data
```

Kỳ vọng là `stored-in-volume`. Việc sử dụng `--rm` tự xóa **container chạy ngắn**, không xóa named volume. Sau khi xác nhận không cần dữ liệu demo nữa:

```bash
docker volume rm cow07-data
```

Lệnh cuối xóa volume demo, cùng dữ liệu bên trong; không chạy với tên volume đã có trước bài tập hoặc volume của dự án thật.

Nếu một volume được mount lên đường dẫn có file trong image, dữ liệu image tại đường dẫn đó có thể bị **che khuất** trong lúc mount. Với named volume mới, Docker có thể sao chép dữ liệu có sẵn từ container vào volume lúc khởi tạo theo quy tắc mount. Không coi hành vi này là cơ chế backup hay migration có kiểm soát.

### 4.2. Bind mount gắn với host

Trên shell Bash của host Linux:

```bash
mkdir -p ./cow07-host-output

docker run --rm \
  --mount "type=bind,source=$(pwd)/cow07-host-output,target=/output" \
  local/cow07-lab:1.0 \
  sh -c 'printf "file-on-host\n" > /output/report.txt'

cat ./cow07-host-output/report.txt
```

File `report.txt` vẫn còn trên host sau khi container `--rm` được dọn. File tạo ra có thể mang UID/GID của tiến trình trong container và chịu các chính sách user namespace/host filesystem; kiểm tra quyền trước khi sử dụng thư mục này chung với ứng dụng khác.

Nếu mount cùng một đường dẫn dưới dạng `readonly`, ứng dụng không thể ghi qua mount đó theo quyền đã áp dụng. Tuy nhiên, mount read-only không đồng nghĩa dữ liệu đã được mã hóa, backup hoặc kiểm soát ai được đọc.

### 4.3. `tmpfs` và dữ liệu tạm

```bash
docker run --rm \
  --tmpfs /tmp:rw,nosuid,size=16m \
  local/cow07-lab:1.0 \
  sh -c 'echo temporary > /tmp/demo.txt && cat /tmp/demo.txt'
```

Ở đây file không được lưu vào writable layer của image; nó thuộc `tmpfs` được cấp tại `/tmp`. Khi container kết thúc và `tmpfs` bị dỡ, dữ liệu tạm biến mất. `tmpfs` sử dụng tài nguyên bộ nhớ (và có thể chịu ảnh hưởng của swap theo nền tảng), nên cần giới hạn dung lượng và cân nhắc rủi ro thiếu bộ nhớ.

### 4.4. Cách xác định một file đang nằm ở đâu

```bash
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker volume ls
docker volume inspect <volume-name>
```

Nếu một đường dẫn có mount riêng, kiểm tra **nguồn mount, kiểu mount và chế độ đọc/ghi**; `docker diff` không phản ánh toàn bộ nội dung đã thay đổi trong volume hoặc bind mount. Khi điều tra file “biến mất”, hãy kiểm tra đường dẫn có bị che bởi mount không trước khi kết luận Docker đã xóa dữ liệu.

## 5. Image layers trong Dockerfile khác writable layer ở runtime

Lúc build, Dockerfile thường tạo snapshot/layer nội dung mới khi một bước thay đổi filesystem. BuildKit có cơ chế cache và tối ưu riêng, nên **không phải mọi chỉ thị Dockerfile đều tạo thêm một filesystem layer theo quan hệ một-một**; ví dụ chỉ thị metadata có thể thay đổi cấu hình image mà không thêm dữ liệu filesystem.

Mỗi layer được tạo từ một bước build không thay đổi nội dung layer thấp hơn. Nếu một bước phía sau **thay thế hoặc xóa** file từ bước trước, image cuối có thể không còn nhìn thấy file đó, nhưng dữ liệu ở layer phía dưới vẫn có thể tồn tại trong artifact.

### 5.1. Vì sao `RUN rm` ở layer sau không làm image tự nhỏ đi?

Ví dụ Dockerfile minh họa cách làm không tối ưu:

```dockerfile
FROM alpine:3.22
COPY large-package.tar /tmp/large-package.tar
RUN rm /tmp/large-package.tar
CMD ["sh"]
```

Giả sử `large-package.tar` thực sự có trong build context. Bước `COPY` tạo nội dung chứa file ở một layer. Bước `RUN rm` sau đó ghi nhận việc xóa ở layer mới, nhưng **không sửa lại layer `COPY`**. Vì vậy image cuối không nhìn thấy file ở `/tmp`, trong khi archive vẫn có thể góp phần vào dung lượng image và tồn tại trong những layer cũ.

Đây là phiên bản minh họa tốt hơn khi chỉ cần **nội dung đã xử lý**, không cần đưa archive vào image cuối:

```dockerfile
# Ví dụ đa giai đoạn: builder xử lý archive.
FROM alpine:3.22 AS builder
WORKDIR /work
COPY large-package.tar .
RUN mkdir -p /result \
    && tar -xf large-package.tar -C /result

# Chỉ lấy artifact thực sự cần từ builder.
FROM alpine:3.22
COPY --from=builder /result/ /opt/app/
CMD ["sh"]
```

Dockerfile này mang tính mô phỏng; không giải nén archive không tin cậy trong pipeline production khi chưa kiểm tra nội dung, quyền file và đường dẫn. Multi-stage build giúp **image cuối** chỉ giữ những thứ được copy từ stage builder, nhưng build cache hoặc builder stage có thể còn trên máy build theo chính sách dọn cache riêng.

### 5.2. `RUN` trong một layer để tránh lưu file tạm không cần thiết

Với package manager, có thể kết hợp thao tác tạo và dọn dữ liệu tạm **trong cùng một lệnh `RUN`**:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Nhờ đó metadata APT vừa tải không còn trong filesystem snapshot cuối của chính bước `RUN`. Cần phân biệt xóa file tạm trong cùng một layer với xóa file đã được đóng gói ở layer trước: chỉ trường hợp sau mới tạo dấu che mà không giải phóng bytes của lower layer đã phát hành.

### 5.3. Build cache và thứ tự layer

BuildKit có thể tái sử dụng kết quả của bước build không thay đổi để giảm thời gian build. Nếu Dockerfile chép mã nguồn thường xuyên thay đổi **trước** bước cài dependency, cache dependency có thể bị mất hiệu quả:

```dockerfile
# Minh họa cho ứng dụng Node.js.
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Các file dự án tương ứng phải tồn tại; ví dụ tập trung vào thứ tự chỉ thị. Copy manifest/lockfile trước và mã ứng dụng sau giúp giữ cache dependency khi chỉ sửa code. `.dockerignore` cần loại trừ thư mục không cần vào build context như `node_modules`, log, dữ liệu local và bí mật.

**Đừng đánh đồng build cache với copy-up runtime:** cache giúp tái sử dụng kết quả build; copy-up là cách filesystem xử lý khi một container **đang chạy** sửa file vốn đến từ lower image layers. Hai cơ chế liên quan cách dùng layer nhưng có thời điểm và mục đích khác nhau.

## 6. Tác động tới hiệu năng và dung lượng

Các lớp dùng chung làm việc khởi tạo nhiều container từ một image nhanh và tiết kiệm dung lượng hơn so với sao chép toàn bộ hệ thống tệp cho từng instance. Tuy nhiên, thao tác ghi lên dữ liệu nằm ở lower layer có thể phát sinh chi phí copy-up, đặc biệt với file lớn.

| Mẫu truy cập | Tác động thường gặp | Lựa chọn thiết kế |
| --- | --- | --- |
| Nhiều replica chỉ đọc binary/config | Tận dụng shared image layers và cache | Giữ artifact bất biến; build một lần, chạy nhiều nơi |
| Một lần sửa vài byte trong file lower rất lớn | Có thể copy-up cả file, tăng I/O và upper size | Đưa state thường ghi vào volume/storage thích hợp |
| Ghi log liên tục vào root filesystem | Writable layer/log storage phát triển, phụ thuộc vòng đời container | Xuất stdout/stderr, giới hạn log, tập trung log |
| Thay file cấu hình bằng `docker exec` | Tạo drift riêng cho một instance | Sửa nguồn cấu hình và recreate/reload có kiểm soát |
| Xóa file ở layer Dockerfile sau | Che file nhưng lower bytes có thể còn | Multi-stage hoặc tránh thêm file tạm vào image cuối |
| Tạo/xóa rất nhiều file nhỏ | Tốn metadata/inode và có thể tăng độ trễ I/O | Thiết kế cache/tmpfs/volume, đo filesystem metrics |

Nếu image có một tệp mô hình ML hoặc database lớn phải cập nhật thường xuyên, nên quyết định **storage và vòng đời dữ liệu** rõ ràng, thay vì mặc định sửa tệp đã đóng trong image. Đối với dữ liệu nghiệp vụ, named volume hoặc dịch vụ storage ngoài container giúp tách dữ liệu khỏi việc recreate; nhưng chúng vẫn cần backup, kiểm soát quyền, kế hoạch khôi phục và chính sách đồng thời khi nhiều container truy cập.

### 6.1. Đo đúng loại dung lượng

```bash
docker image ls
docker image history <image:tag>
docker ps --size
docker system df
docker system df -v

# Kiểm tra filesystem và inode trên host Linux:
df -h
df -i
```

Không có một con số nào trong những lệnh trên biểu thị **đầy đủ** image layers, writable layer, build cache, log, named volumes và mọi loại storage bên ngoài theo cùng một định nghĩa. `docker ps --size` và `docker system df` có những quy ước về dung lượng chia sẻ/riêng và có thể không bao phủ mounted volumes, data trên remote storage hoặc các chi phí filesystem khác. Khi cần quyết định cấp phát, hãy đối chiếu metric của host và storage backend.

### 6.2. Copy-on-write không tự giới hạn tài nguyên

CoW chỉ thay đổi cách tổ chức dữ liệu; nó không đặt trần đĩa, CPU hoặc RAM. Một ứng dụng có thể ghi vào upper layer cho tới khi đĩa hoặc inode của host cạn. `--memory` và `--cpus` giới hạn những nguồn lực khác, không mặc nhiên đặt quota dung lượng writable layer trên mọi host/storage driver. Tính năng giới hạn storage của Docker phụ thuộc driver và filesystem; cần kiểm tra khả năng hỗ trợ thay vì đưa ra cấu hình quota không được nền tảng bảo đảm.

## 7. Copy-on-write liên quan gì đến bảo mật?

### 7.1. Image layer bất biến không đồng nghĩa container chống sửa đổi

Nếu một container chạy với root filesystem có thể ghi, tiến trình có quyền phù hợp vẫn có thể sửa file cấu hình hoặc binary trong **góc nhìn của container**. CoW bảo vệ tính bất biến của **lower layer**, không tự ngăn tiến trình bị xâm nhập làm thay đổi file ở upper layer, volume hoặc bind mount.

Các lớp bảo vệ thường được kết hợp:

- Chạy process bằng user không đặc quyền, giảm Linux capabilities và tránh `privileged`.
- Dùng root filesystem chỉ đọc khi ứng dụng tương thích, chỉ cấp vùng ghi cụ thể.
- Giới hạn quyền và phạm vi của volume/bind mount, tách dữ liệu nhạy cảm khỏi container không đáng tin.
- Cập nhật image, theo dõi CVE, kiểm soát nguồn registry, ghi nhận digest, ký/kiểm chứng artifact khi cần.
- Bảo vệ Docker socket; người được phép điều khiển daemon rootful có quyền rất nhạy cảm với host.

### 7.2. Xóa secret trong layer mới không xóa secret khỏi layer cũ

**Anti-pattern cần tránh:**

```dockerfile
# KHÔNG làm như thế này với dữ liệu bí mật thực.
FROM alpine:3.22
COPY credentials.env /tmp/credentials.env
RUN rm /tmp/credentials.env
```

`credentials.env` được đưa vào một layer rồi bị che ở layer sau; nó có thể vẫn được khôi phục từ nội dung các layer của image. Tương tự, secret truyền qua `ARG`/`ENV` hoặc xuất ra build log có thể bị lộ qua metadata, lịch sử hoặc hệ thống CI. Không coi thao tác `rm` trong Dockerfile hay trong container là phương pháp xóa bảo mật khỏi artifact đã phát hành.

Với thông tin bí mật trong quá trình build, BuildKit hỗ trợ secret mount theo **thời gian chạy của một bước build**:

```dockerfile
# syntax=docker/dockerfile:1
# Đoạn minh họa trong build stage đã có package client tương ứng.
RUN --mount=type=secret,id=repo_auth,required=true \
    some-package-client --auth-file /run/secrets/repo_auth fetch
```

`some-package-client` là placeholder, cần thay bằng công cụ thật. Secret mount giúp tránh đưa secret vào Dockerfile layer theo cơ chế cấp mount, nhưng script build độc hại vẫn có thể chủ động ghi bí mật vào output/log. Kết hợp kiểm soát quyền truy cập CI, `.dockerignore`, review Dockerfile và giám sát artifact.

### 7.3. `docker commit` không phải phương án phát hành được kiểm toán

`docker commit` có thể tạo một image từ thay đổi filesystem của container, nhưng **không bao gồm dữ liệu trong mounted volumes**. Nó không tạo Dockerfile và lịch sử build rõ ràng cho những thay đổi đã được sửa thủ công. Artifact có thể giữ lại binary không được kiểm tra hoặc bí mật vô tình ghi trong writable layer.

Trong vận hành thật, hãy sửa Dockerfile/source, build qua pipeline, kiểm thử và ghi nhận provenance. Chỉ dùng `docker commit` theo quy trình điều tra/snapshot có kiểm soát khi thực sự cần, không dùng nó thay cho quản lý phiên bản của ứng dụng.

## 8. Chạy với root filesystem chỉ đọc: hạn chế viết lên upper layer

Docker có tùy chọn `--read-only` để chạy container với **root filesystem chỉ đọc**. Điều này chặn ghi trực tiếp vào những đường dẫn chỉ thuộc root filesystem hợp nhất, kể cả khi Docker có writable layer vật lý ở tầng quản lý container. Tuy nhiên các mount được cấp riêng vẫn tuân theo quyền đọc/ghi của **chính mount đó**.

Thử với image ở mục 3:

```bash
# Dự kiến thất bại: không thể ghi vào /lab/state.txt.
docker run --rm --read-only \
  local/cow07-lab:1.0 \
  sh -c 'printf "attempt\n" > /lab/state.txt'
```

Khi thực thi shell redirection, có thể nhận lỗi tương tự `Read-only file system` và mã thoát khác 0. Không cần kết luận file trong image đã bị hỏng; cơ chế này cố ý từ chối ghi.

Muốn cho phép ứng dụng ghi file tạm nhưng vẫn hạn chế sửa root filesystem:

```bash
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,size=16m \
  local/cow07-lab:1.0 \
  sh -c 'echo runtime > /tmp/session.txt && cat /tmp/session.txt'
```

Ứng dụng có dữ liệu bền vững nên sử dụng volume hoặc storage khác được cấp rõ ràng, chứ không tắt `--read-only` chỉ để ghi database vào upper layer.

### 8.1. Khai báo trong Docker Compose

Ví dụ `compose.yaml` cho một service demo không cần ghi ngoài `/tmp` và `/data`:

```yaml
services:
  lab:
    image: local/cow07-lab:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=16m
    volumes:
      - labdata:/data
    command: ["sh", "-c", "echo initialized > /tmp/start.txt; sleep 3600"]

volumes:
  labdata: {}
```

`read_only: true` bảo vệ root filesystem hợp nhất khỏi thao tác ghi thông thường, nhưng named volume `labdata` có thể vẫn ghi được vì là mount riêng. Khi ứng dụng không cần ghi volume, có thể khai báo mount `:ro` hoặc `read_only: true` tương ứng cho từng mount.

Đây là cấu hình để hiểu ranh giới quyền ghi, **chưa phải một dịch vụ production**: cần thiết kế user non-root, healthcheck, kiểm soát tài nguyên, logging, secret và backup theo yêu cầu thực tế. Một số image cần ghi vào `/run`, `/var/cache` hoặc đường khác khi khởi động; phải đo và cấp đúng vùng ghi nếu muốn áp dụng root filesystem chỉ đọc.

### 8.2. Root filesystem chỉ đọc chưa bảo đảm container an toàn

`--read-only` không làm Docker daemon rootful mất đặc quyền, không tự giới hạn network và không khóa quyền ghi vào bind mount/volume được cấp. Nó cũng không tự mã hóa dữ liệu. Nếu một tiến trình có quyền cao hoặc được cấp Docker socket, những quyền đó vẫn phải được quản lý độc lập.

Khi gặp lỗi ghi file, phân biệt ba trường hợp:

| Thông báo hoặc hành vi | Khả năng cần xem | Cách kiểm chứng |
| --- | --- | --- |
| `Read-only file system` | Root filesystem `--read-only` hoặc mount `ro` | `docker inspect` cấu hình `ReadonlyRootfs` và `.Mounts` |
| `Permission denied` | UID/GID, mode bits, ACL, policy bảo mật | User runtime, quyền file và mount |
| `No space left on device` | Hết đĩa, inode, quota hoặc dung lượng `tmpfs` | `df -h`, `df -i`, metrics volume/host |

Không sửa các lỗi trên bằng cách chạy `chmod 777` hoặc cấp `--privileged` một cách mặc định; trước hết cần xác định đường dẫn dữ liệu, chủ sở hữu, khả năng ghi được thiết kế và quyền tối thiểu.

## 9. Phân biệt copy-on-write của runtime với những cơ chế dễ nhầm

Từ “copy-on-write” xuất hiện ở nhiều tầng hệ thống; chúng có quan hệ ý tưởng nhưng không đồng nghĩa:

| Cơ chế | Bối cảnh | Điều được chia sẻ/ghi |
| --- | --- | --- |
| **OverlayFS copy-up** | Container sửa filesystem hợp nhất | File/metadata từ lower lên upper |
| **BuildKit build cache** | Build Dockerfile | Kết quả bước build, layer/snapshot và cache |
| **Filesystem reflink/snapshot CoW** | Btrfs, ZFS hoặc filesystem hỗ trợ | Extents/blocks hoặc snapshot ở mức filesystem |
| **Memory copy-on-write** | `fork()` và quản lý trang nhớ của kernel | Trang bộ nhớ được chia sẻ cho tới lúc ghi |
| **Database MVCC** | Cơ chế đồng thời của database | Phiên bản logic của hàng/dữ liệu giao dịch |

Không áp dụng trực tiếp phát biểu “copy-up cả file” của OverlayFS cho Btrfs, ZFS hay trang nhớ của `fork()`: cơ chế và đơn vị sao chép khác nhau. Khi cần tối ưu hiệu năng, xác định chính xác **storage driver/snapshotter, loại filesystem và kiểu workload** đang chạy.

Có thể xem thông tin tổng quan:

```bash
docker info --format '{{.Driver}}'
docker info
docker version
```

Trong một số phiên bản/cấu hình Engine mới, containerd image store và snapshotter có thể thay cách tổ chức nội bộ; vì vậy không dựa vào việc thư mục host phải có tên `overlay2` để kết luận Docker vận hành đúng.

## 10. Tình huống thường gặp và cách chẩn đoán

| Hiện tượng | Giải thích có thể có | Hướng kiểm tra |
| --- | --- | --- |
| Sửa `config.yml` bằng `docker exec` rồi restart vẫn còn | Restart cùng container giữ upper layer | Kiểm tra container ID, `docker diff` và mounts |
| Sau deploy/recreate file trở về bản cũ | Upper layer cũ bị xóa; image vẫn chứa bản gốc | Xác minh image ID/digest, `docker inspect`, Compose config |
| `rm` một file lớn nhưng image không giảm dung lượng | Whiteout che lower layer, bytes cũ chưa biến mất khỏi artifact | `docker image history`, build stages và image size |
| `docker diff` không cho thấy file mới ghi | Đường dẫn nằm trên volume/bind mount | Xem `docker inspect ... .Mounts` |
| Mount volume làm file sẵn có “biến mất” | Mount che nội dung image tại mount target | Kiểm tra vị trí mount và nội dung source |
| Image giống nhau nhưng hai container có file khác nhau | Mỗi container có upper layer riêng; có thể khác mounts/env | So sánh ID/digest, `docker diff` và mounts |
| Lần ghi đầu lên file lớn gây I/O cao | OverlayFS copy-up file từ lower lên upper | Đo disk I/O, ghi thường xuyên vào volume phù hợp |
| Không ghi được vào `/tmp` | Root filesystem chỉ đọc hoặc quyền không phù hợp | `ReadonlyRootfs`, mount `tmpfs`, UID/GID |
| Lỗi `Permission denied` dù file từ image | Quyền file/tiến trình, user namespace hoặc security policy | `id`, file mode, Docker user, SELinux/AppArmor |
| Xóa container rồi đĩa chưa hết đầy | Images, volumes, build cache hoặc log/storage khác còn tồn tại | `docker system df -v`, `df -h`, `df -i` |
| Tệp chứa bí mật đã xóa nhưng vẫn bị tìm thấy trong image | Secret vẫn nằm ở layer build trước | Kiểm tra nguồn build, thay token, rebuild và thu hồi artifact rò rỉ |
| Build lại nhưng container vẫn dùng mã cũ | Container chưa recreate hoặc đang dùng image/tag cũ | Kiểm tra `docker compose up --build`, container image ID |

### 10.1. Quy trình xử lý khi “tệp đã sửa biến mất”

```mermaid
flowchart TD
    A["Tệp sửa trong container<br/>không còn như dự kiến"] --> B{"Container ID<br/>có thay đổi?"}
    B -- "Có" --> C["Khả năng recreate:<br/>upper layer cũ không được mang sang"]
    B -- "Không" --> D{"Đường dẫn có mount?"}
    C --> E["Kiểm tra image digest,<br/>Dockerfile, Compose và nguồn config"]
    D -- "Có" --> F["Kiểm tra volume/bind mount,<br/>đường dẫn và quyền"]
    D -- "Không" --> G["Kiểm tra docker diff,<br/>ứng dụng ghi đè file hay không"]
    E --> H["Đưa thay đổi vào<br/>nguồn được quản lý"]
    F --> H
    G --> H
```

Một tiến trình khởi động cũng có thể tự ghi đè file config từ template lúc chạy, vì vậy không mặc định mọi trường hợp “file đổi trở lại” đều do CoW. Cần đối chiếu log khởi động, script entrypoint, mount và thời điểm sửa.

### 10.2. Khi một image có kích thước lớn bất thường

Kiểm tra các chỉ thị `COPY`, `ADD`, `RUN` và stage build:

```bash
docker image history --no-trunc <image:tag>
docker image inspect <image:tag>
docker system df -v
```

Các chỉ thị thay thế/xóa ở layer sau có thể che nội dung nhưng không giảm bytes của layer trước. Dùng multi-stage, `.dockerignore`, cấu trúc cache hợp lý và kiểm soát artifact. `docker image history` không phải công cụ kiểm toán toàn bộ thành phần hoặc bí mật; nên bổ sung SBOM/image scanning theo quy trình.

### 10.3. Khi storage đầy trên host

Đầu tiên xác định chính xác nơi tăng dung lượng: writable layer, images không dùng, build cache, container log, volume hoặc dữ liệu ngoài Docker. Các lệnh như `docker system prune -a --volumes` có phạm vi rộng và có thể xóa artifact/dữ liệu mà ứng dụng còn cần. Không dùng lệnh dọn toàn host như “cách chữa chung” trước khi kiểm kê và có kế hoạch khôi phục.

Với hệ thống có dữ liệu nghiệp vụ, cần báo động khi disk usage/inodes vượt ngưỡng, giới hạn log và quản lý backup. Copy-on-write không thay thế năng lực quan sát đĩa hoặc capacity planning.

## 11. Bài tập vận dụng và tiêu chí kiểm chứng

### Bài tập A — Dự đoán trước khi chạy

Giả sử image có file `/lab/state.txt` là `version=image`. Container X được tạo từ image đó và sửa thành `version=x`. Container Y được tạo sau X từ **cùng image ID**. Hãy trả lời:

1. X đọc được giá trị nào ngay sau khi sửa?
2. Y đọc được giá trị nào?
3. Sau `docker restart X`, X đọc được giá trị nào?
4. Nếu `docker rm X`, rồi tạo một container X mới từ cùng image, giá trị là gì?
5. Nếu thay file bằng một named volume ở `/lab`, câu trả lời có thể khác ở điểm nào?

**Đối chiếu:** X thấy giá trị mới ở upper layer, Y thấy bản từ image, restart giữ upper layer, recreate từ image phục hồi bản gốc. Khi mount volume ở `/lab`, nội dung có thể đến từ volume và được quản lý theo vòng đời của volume; cần kiểm tra dữ liệu thực tế, không dự đoán từ image alone.

### Bài tập B — Giải thích `docker diff`

Sau khi sửa, thêm và xóa file như mục 3, `docker diff` hiển thị:

```text
C /lab/state.txt
A /lab/new.txt
D /lab/keep.txt
```

Hãy mô tả thao tác tương ứng và giải thích vì sao kết quả không có nghĩa image bị thay đổi. Sau đó mount một named volume vào `/data`, tạo file `/data/test.txt` và quan sát vì sao `docker diff` có thể không hiển thị file trong volume đó.

### Bài tập C — Sửa Dockerfile để giảm kích thước image

Một dự án đang thực hiện:

```dockerfile
FROM alpine:3.22
COPY build-cache.tar /tmp/build-cache.tar
RUN tar -xf /tmp/build-cache.tar -C /opt/app
RUN rm /tmp/build-cache.tar
```

Hãy giải thích vì sao file archive vẫn có thể chiếm dung lượng trong image layers, rồi đề xuất dùng multi-stage build hoặc tổ chức thao tác sinh/xóa file tạm trong cùng build stage/layer để chỉ đưa artifact runtime cần thiết sang image cuối. Kiểm tra độ đúng của nội dung, không chỉ so sánh kích thước.

### Bài tập D — Thiết kế chạy ít quyền và có dữ liệu bền vững

Một API cần đọc binary và cấu hình cố định, ghi file tạm vào `/tmp`, ghi upload vào `/data/uploads`. Hãy đề xuất:

- Image chứa những gì và cần pin theo release như thế nào?
- Có thể bật `read_only: true` không? Những đường dẫn cần được cấp `tmpfs`/volume nào?
- Named volume hoặc storage nào chứa upload; ai backup và thử restore?
- Nếu operator sửa file trong writable layer, điều gì xảy ra khi Compose recreate service?
- Bằng chứng gì chứng minh cấu hình mới có thể tạo lại trên một host khác mà không cần hotfix tay?

### Bảng tự đánh giá

| Tiêu chí | Bằng chứng mong đợi |
| --- | --- |
| Hiểu layer hợp nhất | Phân biệt lower/upper/merged và read path |
| Hiểu copy-up | Giải thích vì sao sửa file lower không đổi image |
| Hiểu whiteout | Giải thích vì sao xóa trong container không loại bytes ở lower |
| Phân biệt restart/recreate | Thí nghiệm cho kết quả đúng với từng vòng đời |
| Phân biệt mount | Đọc được named volume qua một container khác |
| Tối ưu image | Sửa Dockerfile tránh giữ file tạm ở lower layer image cuối |
| An toàn dữ liệu | Biết chọn volume/backup và không dựa vào writable layer |
| Bảo mật artifact | Không đưa secret vào layer rồi kỳ vọng `RUN rm` làm sạch |

## 12. Nguyên tắc cần ghi nhớ

Copy-on-write là cơ chế nền tảng giúp container dùng chung các lớp image mà vẫn có không gian thay đổi riêng. Ở cấu hình dựa trên OverlayFS, đọc file từ lower thường không cần sao chép; ghi lần đầu có thể copy-up; xóa một file lower thường tạo whiteout. Những hành vi này giải thích sự khác nhau giữa **filesystem đang nhìn thấy trong container** và **nội dung thực tế của image**.

Trong vận hành, hãy dựa vào các ranh giới: image cho artifact cần phát hành bất biến, writable layer cho thay đổi có thể bỏ khi container được tạo lại, volume/storage cho dữ liệu bền vững, và BuildKit/Dockerfile/Compose cho triển khai có thể tái tạo. Khi bảo mật chuỗi cung ứng, kiểm tra cả layer trước và sau: file đã “biến mất” khỏi image cuối không nhất thiết đã biến mất khỏi artifact.

## Tài liệu tham khảo

- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): cơ chế CoW và các đặc tính storage.
- [Docker Docs — OverlayFS storage driver](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/): mô hình lowerdir/upperdir/merged, copy-up và whiteout.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layer và phân biệt các cách lưu dữ liệu.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) và [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): vòng đời storage và mount riêng.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) và [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tổ chức layer và artifact runtime.
- [Docker Docs — Build cache optimization](https://docs.docker.com/build/cache/optimize/) và [Build secrets](https://docs.docker.com/build/building/secrets/): tái sử dụng build steps và bảo vệ secret.
- [Docker Docs — `docker container diff`](https://docs.docker.com/reference/cli/docker/container/diff/), [`docker image history`](https://docs.docker.com/reference/cli/docker/image/history/), [`docker system df`](https://docs.docker.com/reference/cli/docker/system/df/): công cụ kiểm tra thay đổi và dung lượng.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): các tùy chọn `--read-only`, `--mount`, `--tmpfs` khi tạo container.
