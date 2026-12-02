# Image bất biến khác với lớp ghi của container

Bạn tạo hai container từ cùng một Docker image. Trong container thứ nhất, bạn sửa tệp cấu hình và tạo một tệp mới. Khi mở container thứ hai, những thay đổi đó không xuất hiện. Sau đó, bạn dừng và khởi động lại container thứ nhất: các thay đổi vẫn còn. Nhưng nếu xóa container thứ nhất rồi tạo một container khác từ image cũ, những thay đổi ấy biến mất.

Đây là hành vi cốt lõi của Docker: **các lớp nội dung của image là bất biến**, trong khi mỗi container thông thường có một **lớp ghi riêng** (*writable container layer*) nằm phía trên các lớp image. Docker trình bày chúng như một filesystem thống nhất cho tiến trình bên trong container. Việc phân biệt những lớp này giúp giải thích cách Docker tiết kiệm dung lượng, dùng lại image, build bằng Dockerfile/BuildKit và bảo quản dữ liệu với volume khi triển khai ứng dụng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **image**, **image layer**, **container**, **writable layer** và **volume** theo chức năng và vòng đời.
- Mô tả cách một filesystem hợp nhất hiển thị các file từ lớp chỉ đọc và lớp có thể ghi, cũng như nguyên tắc *copy-on-write*.
- Giải thích vì sao sửa hoặc xóa file bên trong một container không làm thay đổi image gốc và không ảnh hưởng trực tiếp đến container khác.
- Dự đoán dữ liệu nào được giữ sau `docker stop`, `docker start`, `docker restart`, `docker rm` và việc tái tạo container bằng Compose.
- Kiểm chứng thay đổi bằng `docker diff`, `docker image history`, `docker inspect` và các lệnh thử nghiệm đơn giản.
- Chọn writable layer, named volume hoặc bind mount đúng mục đích; nhận biết ảnh hưởng về hiệu năng, kích thước image và bảo mật.

## 1. Docker image chứa các lớp nội dung bất biến

**Image** là hiện vật được dùng để tạo container. Ngoài cấu hình như lệnh khởi chạy, biến môi trường mặc định và thư mục làm việc, image thường tham chiếu đến nhiều **filesystem layer** chứa những thay đổi được tạo ra trong quá trình build.

Ví dụ:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY app.sh /usr/local/bin/app.sh
CMD ["/bin/sh", "/usr/local/bin/app.sh"]
```

Diễn giải ở mức khái niệm:

1. `FROM` chọn các lớp filesystem của base image Alpine.
2. `RUN apk add ...` tạo thay đổi filesystem chứa gói được cài.
3. `COPY app.sh ...` bổ sung nội dung ứng dụng.
4. `CMD` ghi metadata lệnh mặc định; **không phải mọi dòng Dockerfile đều tạo một filesystem layer mới**.

Khi một image đã được build, **các lớp nội dung của image không bị sửa tại chỗ** bởi việc chạy container. Một lần build mới có thể dùng lại các lớp có nội dung không đổi và tạo những lớp mới cho phần đã thay đổi. Image mới có thể chia sẻ nhiều lớp với image trước đó.

Cấu trúc có thể hình dung như sau:

```text
                 Image: app:1.0
       +-----------------------------+
       | Layer C: /usr/local/bin/app |
       +-----------------------------+
       | Layer B: thư viện / package |
       +-----------------------------+
       | Layer A: base image Alpine  |
       +-----------------------------+
          Các lớp image chỉ đọc
```

Mỗi lớp biểu diễn một tập thay đổi filesystem, không nhất thiết là một bản sao đầy đủ của toàn bộ filesystem bên dưới. Các lớp được định danh và kiểm chứng theo nội dung trong định dạng phân phối image. Docker có thể chia sẻ dữ liệu lớp giữa nhiều image/container sử dụng cùng nội dung thay vì nhân bản toàn bộ image cho từng lần chạy.

### “Bất biến” cần hiểu chính xác

- Nội dung của **một layer cụ thể** được xác định theo dữ liệu của nó; tạo container không sửa layer đó.
- Một **image đã xác định bằng digest** đại diện cho nội dung hiện vật tương ứng. Có thể dùng digest để triển khai đúng hiện vật đã phát hành.
- Một **tag** như `app:latest` hoặc `app:1.0` chỉ là tên tham chiếu và **có thể được gán lại** sang image khác. Tag thay đổi không có nghĩa lớp cũ bị chỉnh sửa tại chỗ.
- Cấu hình mặc định của image có thể bị ghi đè bằng tham số chạy container mà không làm thay đổi image.

Vì vậy câu “image bất biến” nói về **nội dung image/layer đã tạo**, chứ không nói rằng một tên tag luôn trỏ đến đúng nội dung ấy mãi mãi.

## 2. Mỗi container có một lớp ghi riêng nằm trên image

Khi tạo một Linux container từ image, Docker sử dụng hệ thống lưu trữ phù hợp để đưa các lớp image chỉ đọc cùng một lớp ghi riêng vào một **góc nhìn filesystem hợp nhất**. Tiến trình ứng dụng nhìn thấy một thư mục gốc `/` có thể đọc các file từ image và, theo mặc định, có thể tạo/sửa/xóa file trong những vị trí được phép.

```mermaid
flowchart TB
    I["Image bất biến: các lớp A → B → C"]
    I --> X["Container X"]
    I --> Y["Container Y"]
    X --> WX["Writable layer X"]
    Y --> WY["Writable layer Y"]
    WX --> VX["Filesystem mà tiến trình X nhìn thấy"]
    WY --> VY["Filesystem mà tiến trình Y nhìn thấy"]
```

Hai container **cùng đọc** các lớp image gốc nhưng có vùng ghi riêng:

| Thao tác | Container X | Container Y | Image gốc |
| --- | --- | --- | --- |
| Đọc file có sẵn từ image | Thấy nội dung gốc nếu chưa ghi đè | Thấy nội dung gốc nếu chưa ghi đè | Không đổi |
| Tạo `/tmp/x.txt` | File mới xuất hiện trong lớp ghi X | Không tự xuất hiện | Không đổi |
| Sửa `/etc/example.conf` có sẵn | X thấy phiên bản đã sửa | Y vẫn thấy phiên bản gốc | Không đổi |
| Xóa file có sẵn từ image | X không còn nhìn thấy file | Y vẫn thấy file | File vẫn có trong image |
| Xóa container X | Lớp ghi X bị xóa theo container | Không ảnh hưởng Y | Không đổi |

**Điểm quan trọng:** “lớp ghi” là lớp của **một container cụ thể**, không phải một layer mới tự động gắn vào image gốc. Container có thể tạo nhiều file thay đổi trong lớp ghi nhưng image mà nó khởi chạy vẫn giữ nguyên.

### Một tiến trình có được phép ghi vào mọi vị trí không?

Không. Root filesystem của container thông thường được ghép với lớp ghi, nhưng quyền Unix, tài khoản đang chạy, thuộc tính filesystem, mount chỉ đọc và chính sách bảo mật vẫn quyết định thao tác có thành công không.

Chẳng hạn `USER 10001` trong Dockerfile không tự có quyền sửa `/etc` hoặc các thư mục do root sở hữu. Việc container có lớp ghi **không đồng nghĩa** mọi đường dẫn đều có quyền ghi đối với mọi user.

## 3. Copy-on-write: chỉ ghi phần cần thay đổi

Với nhiều môi trường Linux sử dụng cơ chế lưu trữ dựa trên **OverlayFS/overlay2**, các lớp image là những *lower layers* chỉ đọc, còn phần ghi của container là *upper layer*. Hệ thống hiển thị một *merged view* cho tiến trình trong container.

```text
             Tiến trình trong container
                       |
                       v
           +-------------------------+
           | Merged filesystem /     |  <- Góc nhìn thống nhất
           +-------------------------+
           | Upper: writable layer   |  <- Thay đổi riêng container
           +-------------------------+
           | Lower C: app files      |
           | Lower B: dependencies   |  <- Các lớp image chỉ đọc
           | Lower A: base image     |
           +-------------------------+
```

Khi đọc file chưa thay đổi, hệ thống có thể lấy nội dung trực tiếp từ lower layers. Khi cần sửa một file vốn chỉ nằm trong lower layer, hệ thống có thể **copy-up** file đó vào upper layer trước khi áp dụng thay đổi. Sau đó container nhìn thấy bản trong upper layer; các container khác tiếp tục dùng bản của image.

Cơ chế này thường được gọi là **copy-on-write (CoW)**: chia sẻ nội dung sẵn có cho đến khi có ghi, rồi lưu khác biệt ở nơi được phép ghi.

### Tạo file mới

Ứng dụng chạy:

```bash
echo "request completed" > /var/tmp/result.txt
```

File mới được lưu trong lớp ghi container (trừ khi đường dẫn thuộc một mount khác). Image và các container cùng image không có file mới này.

### Sửa file đã có trong image

Giả sử image chứa `/app/config.txt` với nội dung `mode=default`. Container chạy:

```bash
printf 'mode=debug\n' > /app/config.txt
```

Nếu file thuộc lower layer, lần sửa có thể kích hoạt copy-up vào writable layer; phiên bản mới che phiên bản cũ trong góc nhìn của container. Image vẫn chứa bản `mode=default`.

Tùy storage driver, chi phí thao tác có thể lớn hơn lượng byte thực sự sửa: **lần copy-up đầu có thể sao chép cả file**. Vì vậy cơ sở dữ liệu ghi lại các file lớn thường không nên đặt dữ liệu trên writable layer nếu cần hiệu năng và độ bền dữ liệu ổn định.

### Xóa file đã có trong image

Giả sử có file `/app/old.txt` bên dưới. Container chạy:

```bash
rm /app/old.txt
```

Với OverlayFS, thao tác có thể được biểu diễn bằng *whiteout* trong upper layer để **ẩn** file ở lower layer. File đó biến mất khỏi góc nhìn container nhưng **byte thuộc image layer cũ chưa bị thu hồi**.

Đây là lý do một Dockerfile có các bước như:

```dockerfile
RUN curl -o /tmp/big-package.tar.gz https://example.invalid/big-package.tar.gz
RUN rm /tmp/big-package.tar.gz
```

vẫn có thể tạo image lớn: file được thêm ở layer trước rồi bị ẩn ở layer sau. Hai dòng này chỉ dùng để minh họa, URL không phải endpoint có thể tải. Khi thực sự xây dựng image, hãy tải/xử lý/xóa tệp tạm trong **cùng một bước `RUN`** (khi phù hợp) hoặc dùng multi-stage build để chỉ đưa kết quả cần thiết sang image cuối.

> **Giới hạn của mô hình:** các khái niệm lower/upper/whiteout nêu trên mô tả cách hoạt động quen thuộc của OverlayFS trên Linux. Docker còn có các storage driver và snapshotter khác; đường dẫn nội bộ và cơ chế thực thi có thể khác. Nguyên lý người học cần nắm là **các lớp image chia sẻ được và thay đổi runtime thuộc về container hoặc mount dữ liệu của nó**.

## 4. Vòng đời dữ liệu: dừng, khởi động lại, xóa và tạo lại

Có một khác biệt quan trọng giữa **restart chính container đã có** và **xóa rồi tạo container mới từ image**.

| Hành động | Writable layer của container | Image gốc |
| --- | --- | --- |
| `docker stop demo` | Vẫn còn, vì container chưa bị xóa | Không đổi |
| `docker start demo` | Được dùng lại; file đã ghi có thể còn | Không đổi |
| `docker restart demo` | Dừng rồi khởi động lại **cùng container**; lớp ghi được giữ | Không đổi |
| `docker rm demo` | Bị loại bỏ cùng container | Không đổi |
| `docker run --rm ...` | Được xóa tự động khi container kết thúc | Không đổi |
| `docker run IMAGE` lần nữa | Container mới nhận writable layer mới | Vẫn cùng image nếu tham chiếu không đổi |
| `docker compose up --force-recreate` | Thay container bằng container mới; lớp ghi cũ không còn | Image không nhất thiết đổi |
| `docker compose down` | Xóa container của dự án; lớp ghi của chúng mất | Image vẫn tồn tại |

Docker có thể giữ container đã dừng cùng dữ liệu trong writable layer. Tuy nhiên, **đây không phải cơ chế lưu trữ bền vững có thể dựa vào cho production**: một thao tác recreate, xóa container hoặc thay instance trong hạ tầng có thể làm mất dữ liệu đó.

Điều này giải thích câu hỏi: “Tôi đã ghi dữ liệu vào `/app/data` khi chạy thử, sao deploy lại mất?”. Nếu `/app/data` chỉ nằm trên lớp ghi của container cũ thì việc tạo container mới từ image không tự mang theo dữ liệu đã ghi.

## 5. Thực hành: hai container chung image nhưng khác dữ liệu ghi

Phần này dùng Linux container và các lệnh Docker chuẩn. Cần Docker Engine hoặc Docker Desktop hoạt động, có thể tải image `alpine:3.21` lần đầu. Các lệnh minh họa dùng cú pháp Bash/WSL; trong PowerShell có thể nhập lệnh một dòng.

### Bước 1. Tạo image có một file mặc định

Tạo một thư mục thí nghiệm và file `Dockerfile`:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /work && printf 'mode=default\n' > /work/config.txt
CMD ["sleep", "3600"]
```

Build image:

```bash
docker build -t layer-lab:1.0 .
docker image history layer-lab:1.0
```

`docker image history` hiển thị các mục lịch sử build kèm kích thước ước lượng, hữu ích để xem dòng nào tạo nội dung. Lưu ý lịch sử không phải danh sách từng file trong image và một số mục có thể thuộc metadata.

### Bước 2. Tạo hai container từ cùng image

```bash
docker run -d --name layer-a layer-lab:1.0
docker run -d --name layer-b layer-lab:1.0

docker exec layer-a cat /work/config.txt
docker exec layer-b cat /work/config.txt
```

Ban đầu cả hai container đều in:

```text
mode=default
```

Chúng dùng cùng các lớp image nhưng Docker đã tạo hai writable layer tách biệt.

### Bước 3. Sửa file và tạo file mới trong một container

```bash
docker exec layer-a sh -c \
  "printf 'mode=custom-a\n' > /work/config.txt; printf 'only-a\n' > /work/extra.txt"

docker exec layer-a cat /work/config.txt
docker exec layer-a cat /work/extra.txt
docker exec layer-b cat /work/config.txt
```

Kết quả kỳ vọng:

- `layer-a` đọc `mode=custom-a` và có thêm `/work/extra.txt`.
- `layer-b` vẫn đọc `mode=default` và không có `/work/extra.txt`.
- Image `layer-lab:1.0` vẫn chứa `mode=default`.

Đọc lại trực tiếp từ một container mới để kiểm chứng:

```bash
docker run --rm layer-lab:1.0 cat /work/config.txt
```

Lệnh vẫn trả `mode=default`. Đây là bằng chứng trực tiếp rằng thay đổi tại runtime không sửa image.

### Bước 4. Xem chênh lệch filesystem bằng `docker diff`

```bash
docker diff layer-a
docker diff layer-b
```

`docker diff` liệt kê những đường dẫn filesystem đã **A** (added), **C** (changed) hoặc **D** (deleted) so với filesystem gốc của container theo khả năng của storage driver. Với `layer-a` bạn có thể thấy các dòng kiểu:

```text
C /work
C /work/config.txt
A /work/extra.txt
```

Đầu ra thực tế có thể khác về thứ tự hoặc chi tiết. Nếu `layer-b` chưa có thay đổi ở lớp ghi, kết quả có thể trống.

`docker diff` **không thay thế** các công cụ kiểm tra volume và bind mount; thay đổi bên trong vùng được mount có thể thuộc về nguồn dữ liệu bên ngoài writable layer và không được biểu diễn như thay đổi của container layer.

### Bước 5. Stop/start vẫn giữ writable layer

```bash
docker stop layer-a
docker start layer-a
docker exec layer-a cat /work/config.txt
```

Kết quả vẫn là `mode=custom-a`: bạn đã khởi động lại **cùng container**, nên lớp ghi của nó vẫn tồn tại.

### Bước 6. Xóa container rồi tạo mới

Sau khi ghi nhận kết quả, dọn đúng hai container của lab:

```bash
docker rm -f layer-a layer-b
docker run --rm layer-lab:1.0 cat /work/config.txt
```

Container mới lại in `mode=default`. Lớp ghi cũ của `layer-a` và `layer-b` đã bị xóa cùng container; image gốc không đổi.

Nếu muốn quan sát việc *xóa file không xóa file khỏi image*, có thể chạy thử riêng:

```bash
docker run -d --name layer-delete layer-lab:1.0
docker exec layer-delete rm /work/config.txt
docker diff layer-delete
docker rm -f layer-delete
docker run --rm layer-lab:1.0 cat /work/config.txt
```

`docker diff` có thể hiển thị `D /work/config.txt` cho container đã xóa file, nhưng container mới vẫn thấy nội dung mặc định.

> **Giới hạn thực hành:** những lệnh trên tạo, xóa và build image/container trong môi trường Docker hiện tại. Chỉ chạy trên môi trường thực hành và dùng đúng tên `layer-a`, `layer-b`, `layer-delete` để tránh thao tác lên container cần giữ.

## 6. Volume và bind mount: dữ liệu nằm ngoài lớp ghi container

Writable layer phù hợp cho trạng thái tạm của container, chẳng hạn tệp được tạo trong quá trình xử lý có thể mất khi container bị thay thế. Dữ liệu cần giữ qua lần triển khai, như database, file người dùng hoặc dữ liệu stateful khác, thường cần được đặt ở **volume hoặc nguồn lưu trữ bên ngoài**.

Ba cách lưu dữ liệu phổ biến:

| Cách lưu | Dữ liệu nằm ở đâu? | Còn sau `docker rm`? | Trường hợp phù hợp |
| --- | --- | --- | --- |
| Writable layer | Storage của một container cụ thể | **Không** | File tạm, thay đổi runtime không cần lưu |
| Named volume | Vùng dữ liệu do Docker quản lý, tách khỏi container | **Thường có**, cho đến khi xóa volume | Database files, state cần sống qua recreate |
| Bind mount | Một đường dẫn trên máy chạy daemon được gắn vào container | **Có**, dữ liệu theo đường dẫn host | Mã nguồn khi phát triển, file cấu hình/dữ liệu do host quản lý |
| tmpfs mount | Bộ nhớ của môi trường chạy, không lưu trên image layer | **Không**, mất khi unmount/dừng container | Dữ liệu tạm nhạy cảm hoặc có vòng đời ngắn |

Với Docker Desktop, đường dẫn bind mount có thể được chia sẻ/chuyển tiếp từ host vào Linux VM. Với daemon từ xa, đường dẫn bind mount thuộc máy **chạy daemon**, không tự thuộc laptop đang gõ Docker CLI.

### Một bài thử volume độc lập

Tạo volume mới, ghi dữ liệu bằng container đầu tiên rồi đọc lại từ container thứ hai:

```bash
docker volume create lab-persist

docker run --rm -v lab-persist:/persist alpine:3.21 \
  sh -c 'printf "saved-in-volume\n" > /persist/note.txt'

docker run --rm -v lab-persist:/persist alpine:3.21 \
  cat /persist/note.txt
```

Dù cả hai container dùng `--rm` và đều đã bị xóa, lần đọc thứ hai vẫn thấy `saved-in-volume` vì dữ liệu nằm trong **named volume**, không nằm trong writable layer của container đầu tiên.

Xem volume:

```bash
docker volume inspect lab-persist
```

Dọn volume thí nghiệm khi đã chắc chắn không cần nội dung:

```bash
docker volume rm lab-persist
```

Lưu ý rằng `docker rm` không đồng nghĩa `docker volume rm`. Named volume thường được quản lý riêng; khi thao tác với Compose, `docker compose down -v` có thể xóa các volume được dự án khai báo và làm mất dữ liệu. **Chỉ sử dụng `-v` khi có chủ đích xóa dữ liệu tương ứng.**

### Mount có thể che nội dung sẵn trong image

Khi gắn một bind mount vào `/app/data`, filesystem được mount sẽ được nhìn thấy tại đường dẫn đó; các file có sẵn trong image phía dưới có thể bị **che khuất** chừng nào mount còn hiện diện. Với named volume rỗng, Docker có cơ chế sao chép nội dung sẵn từ đường dẫn image sang volume khi tạo mount trong những trường hợp mặc định; hành vi phụ thuộc loại mount và cấu hình.

Do đó, “container không thấy file có trong image” đôi khi là vấn đề **mount che đường dẫn**, không phải image đã bị thay đổi hay mất layer.

## 7. Các lệnh quan sát image và writable layer

Docker có các công cụ ở nhiều mức quan sát:

| Lệnh | Bạn nhìn thấy gì? | Giới hạn |
| --- | --- | --- |
| `docker image ls` | Các image tham chiếu bằng repository/tag, image ID và kích thước tổng quan | Không cho biết dữ liệu riêng từng container |
| `docker image inspect IMAGE` | Metadata image, cấu hình, ID và một số thông tin lớp | Không phải bản liệt kê toàn bộ file |
| `docker image history IMAGE` | Lịch sử chỉ dẫn build và kích thước ước lượng | Không luôn tương ứng một-một với filesystem layer |
| `docker container inspect CONTAINER` | Metadata container, image gốc, mount, storage driver và cấu hình | Đường dẫn nội bộ khác theo nền tảng |
| `docker diff CONTAINER` | Các đường dẫn được thêm/sửa/xóa trong container filesystem | Không phải bản sao nội dung file; không theo dõi thay đổi trong mounts như lớp ghi |
| `docker ps --size` | Kích thước writable layer (SIZE) và kích thước ảo nếu được báo cáo | Không bằng mức sử dụng đĩa vật lý tuyệt đối |
| `docker system df -v` | Dung lượng Docker đang dùng cho image, container, local volumes và build cache | Dữ liệu có thể được chia sẻ; số cộng dồn đơn giản dễ đếm lặp |

Ví dụ quan sát trong lúc `layer-a` còn tồn tại:

```bash
docker image inspect --format '{{.Id}}' layer-lab:1.0
docker inspect --format '{{.Image}}' layer-a
docker inspect --format '{{.GraphDriver.Name}}' layer-a
docker ps --size
docker system df -v
```

`.GraphDriver.Name` có thể cho thấy `overlay2` trên một host Linux tương ứng, nhưng một hệ thống khác có thể dùng storage driver/snapshotter khác. Không nên lấy các đường dẫn nội bộ được trả về từ `docker inspect` làm API ổn định để ứng dụng tự thao tác.

Ngoài ra, Docker có thể lưu image layers dưới dạng dữ liệu dùng chung giữa nhiều container. Vì thế, kích thước image hiển thị trong `docker image ls` hoặc cột `virtual size` không có nghĩa từng container đã chiếm thêm từng ấy byte trên đĩa.

## 8. Vì sao lớp ghi không nên là nơi lưu dữ liệu production?

Có bốn nhóm rủi ro chính:

**Vòng đời:** writable layer phụ thuộc container; việc xóa, recreate hoặc thay container trong deploy xóa phần dữ liệu đó. Với mô hình tự động scale, replace instance hay rolling update, không thể dựa vào việc một container mãi tồn tại.

**Hiệu năng:** tùy storage driver và kiểu workload, copy-up, nhiều lần ghi và thao tác metadata có thể gây overhead. Một database ghi nhiều vào file lớn hoặc có tần suất I/O cao thường phù hợp volume hoặc dịch vụ lưu trữ chuyên dụng hơn.

**Khả năng phục hồi:** backup lớp ghi container không phải quy trình dữ liệu được khuyến nghị. Volume hoặc hệ thống lưu trữ ngoài có thể được quản trị với chính sách backup, snapshot, restore, phân quyền và di chuyển rõ ràng.

**Khả năng chia sẻ:** hai container không tự nhìn thấy thay đổi trong writable layer của nhau. Nếu cần dùng chung dữ liệu, phải thiết kế volume/network/service phù hợp và quản lý đồng thời truy cập dữ liệu, thay vì trông chờ image tự đồng bộ.

Một ví dụ trong Compose:

```yaml
services:
  database:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: change-me-in-lab
    volumes:
      - pg-data:/var/lib/postgresql/data

volumes:
  pg-data:
```

Đây là cấu hình **minh họa cho môi trường học**, không dùng mật khẩu ví dụ trên cho production; hãy truyền secret qua cơ chế phù hợp. Dữ liệu database được ghi vào volume `pg-data`, tách khỏi writable layer. Khi container được thay thế, volume có thể được gắn lại để dùng dữ liệu cũ, với điều kiện định dạng dữ liệu và phiên bản database tương thích.

## 9. Image bất biến liên quan gì đến BuildKit, cache và bảo mật?

### 9.1. Cache layer giúp build nhanh hơn

BuildKit và cơ chế build image sử dụng lại kết quả bước build khi các đầu vào tương ứng không đổi. Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Sao chép manifest trước rồi mới đến mã nguồn giúp bước cài dependency có thể được cache khi chỉ sửa mã ứng dụng. Thay đổi ở một bước có thể làm những bước phụ thuộc phía sau phải build lại.

**Cache build và writable layer runtime là hai khái niệm khác nhau:** cache giúp tạo image; writable layer chứa thay đổi của container sau khi đã được tạo. `docker build` không đi tìm thay đổi trong các container đang chạy để cập nhật image gốc.

### 9.2. “Xóa secret ở layer sau” không làm secret biến mất khỏi image

Ví dụ không an toàn:

```dockerfile
FROM alpine:3.21
COPY secret.txt /tmp/secret.txt
RUN rm /tmp/secret.txt
```

File bị xóa khỏi filesystem cuối cùng được container nhìn thấy, nhưng **nội dung có thể vẫn nằm trong layer trước của image** và có thể được khôi phục từ image. Vì vậy, không đưa secret vào Docker build context/image, kể cả khi dự định xóa ngay sau đó.

Nên dùng `.dockerignore` để loại tệp nhạy cảm khỏi build context khi phù hợp, và dùng cơ chế **BuildKit secret mount** khi một lệnh build thực sự cần truy cập secret. Secret runtime nên được cấp qua cơ chế quản lý secret và quyền truy cập phù hợp, không hardcode trong Dockerfile.

### 9.3. Bản dựng mới không sửa image cũ

Khi cập nhật base image hoặc mã ứng dụng rồi build lại, bạn thu được image có nội dung mới. Trong quy trình phát hành, nên ghi nhận image digest đã kiểm thử và triển khai cùng digest trên staging/production, bởi tag có thể bị gắn lại.

Sự bất biến này hỗ trợ truy vết và rollback **mã ứng dụng**. Tuy nhiên, rollback image **không tự rollback dữ liệu** đã ghi trong volume hoặc database. Schema migration và dữ liệu cần chiến lược tương thích/khôi phục riêng.

### 9.4. `docker commit` có “thay đổi image” không?

`docker commit` tạo **image mới** từ trạng thái thay đổi của filesystem container cùng metadata phù hợp; lệnh này **không sửa layer gốc** và thông thường không đưa dữ liệu trong các volume được mount vào image mới.

Đây có thể là công cụ hữu ích để lưu trạng thái phục vụ điều tra hoặc thí nghiệm. Với quy trình production, Dockerfile cùng dependency được khóa và bản dựng CI/BuildKit kiểm soát được thường dễ tái lập, kiểm tra và audit hơn so với thay đổi container thủ công rồi `commit`.

## 10. Có thể vô hiệu hóa lớp ghi root filesystem không?

Docker hỗ trợ chạy root filesystem của container ở chế độ **read-only**. Điều này làm giảm khả năng một tiến trình vô tình sửa file hệ thống hoặc ghi dữ liệu ngoài ý muốn vào container layer.

Ví dụ với image đã build trong phần thực hành:

```bash
docker run --rm --read-only layer-lab:1.0 cat /work/config.txt
```

Lệnh đọc file vẫn hoạt động. Ngược lại, lệnh dưới đây được kỳ vọng **thất bại** vì cố tạo file trong root filesystem chỉ đọc:

```bash
docker run --rm --read-only layer-lab:1.0 \
  sh -c 'echo new > /work/new.txt'
```

Nếu ứng dụng cần một thư mục tạm có thể ghi, bạn có thể cấp `tmpfs` riêng:

```bash
docker run --rm --read-only --tmpfs /tmp layer-lab:1.0 \
  sh -c 'echo temporary > /tmp/note.txt; cat /tmp/note.txt'
```

Khi dừng container, dữ liệu tmpfs không được giữ như dữ liệu volume. Với Compose có thể khai báo:

```yaml
services:
  app:
    image: layer-lab:1.0
    read_only: true
    tmpfs:
      - /tmp
```

Đây là một lớp hardening hữu ích, nhưng **không đồng nghĩa container hoàn toàn bất biến hoặc không thể thay đổi dữ liệu**: writable volume/bind mount vẫn có thể tồn tại, và ứng dụng còn có thể thay đổi dữ liệu qua network. Cần kết hợp quyền user tối thiểu, kiểm soát mount, capabilities, network và secret.

## 11. Các hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Container ghi file thì image bị sửa.” | **Sai** | Mặc định thay đổi thuộc writable layer của container hoặc một mount |
| “Hai container cùng image luôn có cùng dữ liệu runtime.” | **Sai** | Mỗi container có writable layer riêng; chỉ cùng trạng thái image ban đầu |
| “Dừng rồi khởi động lại cùng container sẽ xóa mọi file vừa tạo.” | **Sai** | Writable layer thường được giữ qua `stop/start` của cùng container |
| “Xóa rồi tạo lại container từ image sẽ giữ file trong writable layer cũ.” | **Sai** | Container mới có writable layer mới |
| “Xóa một file ở layer sau làm image nhỏ lại đúng bằng kích thước file.” | **Sai** | File ở lower layer có thể chỉ bị ẩn; byte của layer cũ vẫn tồn tại |
| “Volume chính là một lớp của image.” | **Sai** | Volume là vùng lưu trữ riêng được mount vào container |
| “Chạy với `--read-only` thì không thể ghi dữ liệu ở đâu cả.” | **Sai** | Vẫn có thể ghi vào volume hoặc tmpfs có quyền phù hợp |
| “Tag `latest` xác định mãi cùng một image.” | **Sai** | Tag có thể đổi đích; digest giúp xác định đúng hiện vật |
| “`docker commit` sửa image gốc.” | **Sai** | Nó tạo image mới từ thay đổi filesystem container |
| “Container đã bị xóa nhưng log/file vẫn chắc chắn khôi phục từ image.” | **Sai** | Image không chứa dữ liệu runtime của container đã xóa |

## 12. Bài tập tự kiểm tra và tình huống vận hành

**Tình huống A.** Hai container `api-a` và `api-b` được tạo từ cùng image digest. `api-a` ghi file `/app/cache.json`, `api-b` không thấy file. Bạn sẽ giải thích điều này bằng writable layer như thế nào? Nếu cần cache chia sẻ, nên thiết kế lại theo hướng nào?

**Tình huống B.** Một container được `docker restart` và file `/work/user.txt` còn nguyên. Sau khi `docker compose up --force-recreate`, file mất. Hãy xác định điểm khác nhau về vòng đời container và nơi dữ liệu được lưu.

**Tình huống C.** Dockerfile tải một gói 200 MB ở bước `RUN` đầu, rồi xóa gói đó bằng `RUN rm` ở bước kế tiếp. Vì sao image vẫn có thể lớn? Có thể tổ chức lại build hoặc dùng multi-stage build như thế nào?

**Tình huống D.** Một nhóm muốn đưa mật khẩu vào Dockerfile, sử dụng trong `RUN` rồi xóa ở dòng `RUN` sau. Vấn đề nằm ở đâu? Hãy nêu giải pháp sử dụng BuildKit secret mount và kiểm soát build context.

**Tình huống E.** Một ứng dụng được cập nhật từ image A sang image B. Hệ thống cần giữ dữ liệu database trong khi cho phép rollback ứng dụng. Bạn sẽ phân biệt việc quản lý image digest với việc quản lý schema và volume thế nào?

### Đáp án định hướng

1. **A:** File runtime của `api-a` nằm trong writable layer riêng; để chia sẻ dữ liệu, cần volume dùng đúng cách hoặc dịch vụ cache lưu trữ được thiết kế cho nhiều client.
2. **B:** `restart` giữ cùng container và lớp ghi; `force-recreate` thay instance nên lớp ghi cũ không được mang theo. Dữ liệu cần bền vững phải đặt ngoài lớp ghi.
3. **C:** Xóa ở layer sau chỉ ẩn file ở layer trước; nên gom các thao tác tạm trong cùng một bước hoặc chỉ copy artifact cuối từ build stage.
4. **D:** Secret có thể tồn tại trong layer trước, cache hoặc metadata/log build; tránh đưa vào image, dùng BuildKit secrets và chính sách quản lý credential.
5. **E:** Image digest xác định phiên bản mã và phụ thuộc; volume/database có vòng đời dữ liệu riêng và phải được backup, migration, kiểm tra tương thích trước khi rollback.

## Ghi nhớ

**Image là nền tảng nội dung bất biến để tạo nhiều container; writable layer là phần thay đổi riêng của từng container trong lúc chạy.** Copy-on-write cho phép chia sẻ dữ liệu image mà không cần nhân bản toàn bộ filesystem ở mỗi container. Stop/start giữ lại lớp ghi của **cùng container**, trong khi xóa/recreate container làm mất các thay đổi chỉ nằm trong lớp đó.

Khi build và vận hành ứng dụng, hãy dùng Dockerfile/BuildKit để tạo image có thể tái lập, dùng digest để xác định hiện vật phát hành, đặt dữ liệu cần giữ vào volume hoặc hệ thống lưu trữ phù hợp, và kiểm tra hệ quả của mỗi mount. Những nguyên tắc này giúp tối ưu dung lượng, nâng tính an toàn chuỗi cung ứng và tránh mất dữ liệu khi triển khai hoặc khắc phục sự cố.
