# Hệ thống tệp nhiều lớp và lớp ghi riêng của container

Khi chạy một container, Docker không tạo một bản sao đầy đủ của tất cả tệp trong image. Thay vào đó, hệ thống thường **tái sử dụng các lớp filesystem chỉ đọc của image** và gắn thêm **một lớp có thể ghi riêng cho từng container**. Container nhìn thấy một cây thư mục hợp nhất như một filesystem bình thường, dù dữ liệu thực tế có thể nằm ở nhiều lớp khác nhau.

Đây là nguyên lý quan trọng trong phần **Kiến trúc Docker** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu cơ chế này giúp lý giải vì sao nhiều container dùng chung một image mà vẫn có trạng thái tệp riêng, vì sao dữ liệu có thể mất khi xóa container, và vì sao Docker volume, BuildKit, tối ưu image và bảo mật khi đóng gói có quan hệ chặt chẽ với nhau.

## 1. Từ image nhiều lớp đến filesystem của container

### 1.1. Image chứa các lớp bất biến

Docker image cung cấp hai nhóm thông tin:

- **Filesystem layers**: các thay đổi filesystem được tích lũy từ base image và quá trình build, như thêm thư viện, đặt file ứng dụng, cập nhật executable.
- **Metadata/config**: thông tin như lệnh khởi chạy mặc định (`CMD`, `ENTRYPOINT`), biến môi trường, thư mục làm việc, người dùng mặc định và các cổng khai báo.

Các lớp filesystem của image có tính **bất biến**: khi một image đã được tạo, chạy container từ image không trực tiếp sửa nội dung các lớp đó. Một phiên bản image mới có thể tái sử dụng lớp cũ và bổ sung hoặc thay thế những lớp cần thiết.

Ví dụ, một Dockerfile có dạng:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app && echo "ready" > /app/ready.txt
COPY server.sh /app/server.sh
ENV APP_ENV=production
CMD ["sh", "/app/server.sh"]
```

Có thể hình dung image kết quả là các lớp của Alpine, sau đó là thay đổi tạo thư mục/tệp và thay đổi sao chép `server.sh`. Các chỉ thị cấu hình như `ENV` hoặc `CMD` không nhất thiết tạo lớp filesystem mới. **Không nên đồng nhất mỗi dòng Dockerfile với một layer**: builder tối ưu cách tạo layer, một số chỉ thị chỉ cập nhật metadata và multi-stage build còn tạo ra các stage trung gian.

### 1.2. Container bổ sung lớp ghi riêng

Khi tạo container từ image, runtime cung cấp cho container một filesystem hợp nhất gồm:

1. Các lớp image làm **nền chỉ đọc** (read-only image layers).
2. Một **lớp ghi của riêng container** (writable container layer), được đặt phía trên các lớp image.
3. Một **góc nhìn hợp nhất** (merged filesystem) mà tiến trình trong container truy cập qua các đường dẫn thông thường, chẳng hạn `/app/server.sh`.

```mermaid
flowchart TB
    IMG["Image chung<br/>Các lớp chỉ đọc L0 → L1 → L2"]
    UA["Lớp ghi riêng A"]
    UB["Lớp ghi riêng B"]
    MA["Filesystem hợp nhất A"]
    MB["Filesystem hợp nhất B"]
    CA["Tiến trình container A"]
    CB["Tiến trình container B"]
    IMG --> MA
    IMG --> MB
    UA --> MA
    UB --> MB
    MA --> CA
    MB --> CB
```

Nếu hai container được tạo từ cùng một image, chúng có thể **chia sẻ dữ liệu lớp nền trên đĩa** nhưng **không chia sẻ lớp ghi riêng**. Lệnh sửa tệp trong container A không tự sửa tệp trong container B, trừ khi cả hai chủ động dùng chung một đường dẫn được mount hoặc cùng ghi vào dịch vụ lưu trữ bên ngoài.

Một image có thể sinh nhiều container cùng lúc mà không phải sao chép lại toàn bộ filesystem nền. Điều này góp phần giúp việc tạo container nhanh và giảm dung lượng lưu trữ trùng lặp.

## 2. Cơ chế hợp nhất layer: đọc, tạo, sửa và xóa tệp

Các lớp image được chồng theo thứ tự, lớp phía trên có thể ghi đè hoặc che nội dung của lớp phía dưới. Trong nhiều môi trường Docker trên Linux, cơ chế tương ứng được hiện thực bằng **OverlayFS**; chi tiết storage driver/snapshotter có thể thay đổi theo phiên bản và cấu hình Docker.

### 2.1. Đọc tệp

Khi ứng dụng đọc `/app/config.json`:

- Hệ thống tìm nội dung hiển thị từ lớp trên xuống các lớp dưới.
- Nếu tệp không bị che, phiên bản ở lớp gần phía trên nhất được dùng.
- Đối với tệp chỉ có trong image, một thao tác đọc thông thường **không yêu cầu sao chép tệp vào lớp ghi**.

Vì vậy, nhiều container có thể đọc cùng dữ liệu image mà không cần nhiều bản sao vật lý cho từng container.

### 2.2. Tạo tệp mới

Giả sử tiến trình thực thi:

```sh
echo "hello" > /tmp/new.txt
```

Nếu `/tmp` thuộc root filesystem hợp nhất thông thường và không có volume, bind mount hoặc tmpfs đè lên, tệp mới sẽ được tạo trong **lớp ghi của container**. Image gốc và container khác không xuất hiện tệp đó.

### 2.3. Sửa một tệp đã nằm trong image

Giả sử image có `/app/config.json`. Khi container sửa tệp đó, một triển khai copy-on-write thường:

1. Tìm tệp đang hiển thị trong lớp image chỉ đọc.
2. **Copy-up** tệp sang lớp ghi riêng của container khi cần ghi lần đầu.
3. Sửa bản ở lớp ghi; phiên bản nền vẫn nguyên vẹn.
4. Từ thời điểm đó, khi container đọc đường dẫn này, nó thấy nội dung mới ở lớp trên.

Đây là ý nghĩa thực hành của **copy-on-write (CoW)**: không sao chép tất cả tệp ngay khi tạo container; chỉ sao chép đối tượng cần ghi. Với tệp lớn, copy-up có thể tốn I/O và dung lượng ngay cả khi ứng dụng chỉ sửa một phần nhỏ. Các workload ghi dữ liệu thường xuyên nên cân nhắc volume hoặc loại lưu trữ thích hợp.

### 2.4. Xóa một tệp chỉ có ở lớp dưới

Một lớp image là bất biến, nên việc `rm` một tệp vốn ở lớp chỉ đọc **không thực sự xóa byte dữ liệu khỏi lớp nền**. Với storage driver kiểu OverlayFS, lớp trên có thể ghi một dấu đặc biệt gọi là **whiteout** để *che* tệp tương ứng ở lớp dưới. Tiến trình trong container thấy tệp đã biến mất, nhưng dữ liệu gốc vẫn còn trong image.

Ví dụ hình dung:

| Lớp | Trạng thái của `/app/settings.ini` | Container nhìn thấy |
| --- | --- | --- |
| Image lớp thấp | `mode=dev` | Chưa xác định nếu có lớp trên |
| Image lớp cao hơn | `mode=prod` | `mode=prod` nếu lớp trên cùng không che |
| Lớp ghi container A | Sửa thành `mode=test` | `mode=test` |
| Lớp ghi container B | Whiteout (đánh dấu đã xóa) | Không tìm thấy tệp |
| Container C chưa sửa | Không có bản ghi riêng | `mode=prod` |

Ngoài whiteout cho tệp, các triển khai union filesystem có thể dùng cơ chế để che nội dung thư mục cấp dưới. Ý chính cần nhớ là **góc nhìn sau khi hợp nhất** có thể khác dữ liệu nằm trong từng layer.

### 2.5. Các đường dẫn kỹ thuật của OverlayFS

Trong ví dụ đơn giản trên Linux, OverlayFS sử dụng các khái niệm sau:

| Thành phần | Ý nghĩa |
| --- | --- |
| `lowerdir` | Các lớp filesystem nền chỉ đọc, có thể gồm nhiều directory xếp chồng |
| `upperdir` | Nơi nhận các thay đổi có thể ghi của lớp phía trên |
| `workdir` | Thư mục làm việc nội bộ mà OverlayFS cần để thực hiện một số thao tác |
| `merged` | Đường dẫn cung cấp cây filesystem hợp nhất để sử dụng |

Các tên này giải thích **cơ chế của OverlayFS**, không phải giao diện lưu trữ ổn định để ứng dụng sửa trực tiếp. Docker có thể dùng `overlay2`, một kiểu snapshotter dựa trên OverlayFS hoặc cơ chế khác tùy nền tảng. Với Docker Desktop, Docker Engine chạy trong môi trường Linux VM nên đường dẫn nội bộ không nhất thiết nằm trực tiếp trên hệ điều hành host. Windows containers cũng có cơ chế lưu trữ khác. **Không dựa vào đường dẫn `/var/lib/docker/...` để chỉnh tay layer**; thao tác qua Docker CLI/API và mount được hỗ trợ.

## 3. Vòng đời của lớp ghi riêng

Lớp ghi được gắn với **danh tính container**, không gắn với tag của image.

| Hành động | Điều gì xảy ra với lớp ghi container? | Điều gì xảy ra với image? |
| --- | --- | --- |
| `docker stop` | Container dừng; lớp ghi vẫn còn nếu container còn tồn tại | Không đổi |
| `docker start` cùng container | Dùng lại trạng thái đã ghi trước đó | Không đổi |
| `docker restart` | Khởi động lại tiến trình, giữ lớp ghi của container đó | Không đổi |
| `docker rm` | Lớp ghi của container bị loại bỏ cùng container | Image vẫn tồn tại nếu không có thao tác xóa image |
| `docker run` một container mới từ cùng image | Tạo lớp ghi mới, bắt đầu từ filesystem image | Không đổi |
| Build lại image với cùng một tag | Tạo kết quả image mới nếu đầu vào thay đổi; tag có thể trỏ tới image mới | Container cũ không tự đổi root filesystem |
| `docker commit` | Có thể tạo image mới từ thay đổi filesystem của container | Không tự đưa dữ liệu trong mounted volume vào image |

**Dừng rồi khởi động lại** khác với **xóa rồi tạo mới**. Một tệp ghi trong lớp riêng có thể sống qua `stop/start`, nhưng mất khi `rm`. Điều này giải thích nhiều tình huống “đã lưu file rồi mà deploy lại mất dữ liệu”.

Nếu chạy container với `--rm`, Docker tự xóa container sau khi nó dừng, nên lớp ghi của container đó cũng bị xóa. Các named volume được mount có vòng đời riêng và thường không bị xóa cùng container; riêng anonymous volume gắn với `--rm` có quy tắc dọn dẹp cần phân biệt.

## 4. Thực hành: quan sát lớp ghi của một container

Ví dụ dưới đây dùng Docker Engine đang hoạt động, một terminal có lệnh `docker`, và khả năng lấy image `alpine:3.21` khi máy chưa cache. Các lệnh chỉ chạy trong container thực hành; không cần dùng registry riêng.

### Bước 1. Tạo image thử nghiệm

Tạo thư mục mới, lưu tệp `Dockerfile` với nội dung:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /demo \
    && printf 'gia tri tu image\n' > /demo/state.txt
CMD ["sh", "-c", "sleep 3600"]
```

Từ thư mục chứa Dockerfile:

```bash
docker build -t layer-demo:1.0 .
docker image history layer-demo:1.0
```

Image `layer-demo:1.0` chứa `/demo/state.txt` với dòng `gia tri tu image`. `docker image history` cho thấy lịch sử các bước tạo image, nhưng không nên suy rằng mỗi dòng lịch sử tương ứng một filesystem layer độc lập.

### Bước 2. Tạo container và sửa tệp

```bash
docker run -d --name layer-one layer-demo:1.0
docker exec layer-one cat /demo/state.txt
docker exec layer-one sh -c "printf 'gia tri do container them\n' >> /demo/state.txt"
docker exec layer-one sh -c "printf 'tep moi\n' > /tmp/created.txt"
docker exec layer-one cat /demo/state.txt
docker diff layer-one
```

Dự kiến `cat /demo/state.txt` trước khi sửa in ra:

```text
gia tri tu image
```

Sau khi sửa:

```text
gia tri tu image
gia tri do container them
```

Trong `docker diff layer-one`, bạn thường thấy các mục như:

```text
C /demo/state.txt
A /tmp/created.txt
```

Trong đó `A` là thêm mới, `C` là thay đổi, `D` là bị xóa. Kết quả thực tế có thể bao gồm thêm các đường dẫn khác do tiến trình hoặc runtime tạo ra. `docker diff` so sánh thay đổi filesystem của container với image nền; nó không phải công cụ liệt kê mọi thay đổi trong dữ liệu volume được mount.

### Bước 3. Dừng và khởi động lại đúng container

```bash
docker stop layer-one
docker start layer-one
docker exec layer-one cat /tmp/created.txt
```

Tệp `/tmp/created.txt` vẫn tồn tại do container chưa bị xóa. `/tmp` ở đây nằm trong lớp ghi thông thường vì ví dụ không mount tmpfs hoặc volume lên đường dẫn đó.

### Bước 4. Xóa container cũ và tạo container mới

```bash
docker rm -f layer-one
docker run -d --name layer-two layer-demo:1.0
docker exec layer-two cat /demo/state.txt
docker exec layer-two sh -c "test ! -e /tmp/created.txt && echo 'Tep cua container cu khong ton tai'"
```

Container `layer-two` thấy lại dòng gốc từ image, không có dòng đã thêm ở `layer-one`. Nó cũng không có `/tmp/created.txt`. Lý do không phải Docker tự “reset image”, mà vì container mới có **lớp ghi mới**, trong khi image nền không bị sửa.

Dọn dẹp:

```bash
docker rm -f layer-two
docker image rm layer-demo:1.0
```

Nếu lệnh xóa image báo image còn được tham chiếu bởi container khác, cần kiểm tra container liên quan trước khi xóa. Không cần xóa base image Alpine vì Docker có thể tái sử dụng nó trong những lần build khác.

## 5. Volume, bind mount và tmpfs khác lớp ghi như thế nào?

Lớp ghi container phù hợp cho thay đổi ngắn hạn của tiến trình. Với dữ liệu nghiệp vụ cần tồn tại sau lần thay container, Docker hỗ trợ các kiểu mount. **Mount cung cấp vị trí lưu trữ khác với lớp ghi mặc định**.

| Kiểu lưu trữ | Dữ liệu ở đâu? | Vòng đời và tình huống phù hợp |
| --- | --- | --- |
| **Writable container layer** | Phần có thể ghi trên filesystem hợp nhất của container | Đi theo container; hợp với dữ liệu tạm, thay đổi nhỏ |
| **Named volume** | Vùng lưu trữ do Docker quản lý | Có thể tồn tại sau khi container bị xóa; hợp với dữ liệu ứng dụng cần giữ |
| **Bind mount** | Một đường dẫn được chỉ định từ filesystem host (hoặc được Docker Desktop chia sẻ với VM) | Hợp với source khi phát triển, tệp cấu hình host hoặc dữ liệu có chủ sở hữu ngoài Docker |
| **tmpfs mount** | Lưu trữ tạm trong bộ nhớ theo cơ chế OS/runtime | Dữ liệu không tồn tại sau khi container dừng; hữu ích cho dữ liệu tạm nhạy cảm hoặc cần I/O nhanh |

Khi mount một volume hoặc bind mount lên `/data`, thao tác đọc/ghi trong `/data` thường đi tới nơi đã mount **thay vì** lớp ghi root filesystem. Nếu trước đó image có tệp trong `/data`, nội dung nền có thể bị mount che khuất trong container. Với **named volume mới và rỗng**, Docker mặc định có thể sao chép các tệp đã tồn tại ở đích mount trong image vào volume khi khởi tạo, trừ khi cấu hình tránh sao chép; bind mount không tự thực hiện bước này.

### Ví dụ: dữ liệu sống qua việc thay container

```bash
docker volume create demo-store

docker run --rm -v demo-store:/data alpine:3.21 sh -c "echo du_lieu_can_giu > /data/note.txt"

docker run --rm -v demo-store:/data alpine:3.21 cat /data/note.txt

docker volume rm demo-store
```

Lệnh đọc ở container thứ hai sẽ in `du_lieu_can_giu`, vì hai container dùng chung **named volume** `demo-store`. Cả hai container thực hành đều bị xóa nhờ `--rm`, nhưng volume vẫn tồn tại cho tới khi bị xóa ở lệnh cuối.

Đối với database, message broker hoặc ứng dụng lưu file upload, nên lưu dữ liệu lâu dài bằng volume hoặc dịch vụ lưu trữ phù hợp. Đưa database vào lớp ghi thường tạo khó khăn về hiệu năng, backup, phục hồi và nâng cấp. Volume tự nó **không phải bản sao lưu**: vẫn cần chính sách backup, restore và quyền truy cập.

## 6. Vì sao layer ảnh hưởng đến kích thước image và hiệu năng?

### 6.1. Tái sử dụng lớp chung và cache build

Hai image có thể chia sẻ những lớp giống nhau, chẳng hạn cùng base image và bộ dependency. Docker/BuildKit có thể tận dụng cache để không phải thực hiện lại mọi bước build. Khi push/pull qua registry, dữ liệu layer đã có cũng có thể được tái sử dụng.

Ví dụ một ứng dụng có dependency ít thay đổi và source đổi thường xuyên:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Việc sao chép `package*.json` rồi cài dependency trước khi sao chép toàn bộ source giúp builder tái sử dụng kết quả cài dependency nếu manifest/lockfile và các yếu tố ảnh hưởng tới cache không đổi. Trong dự án thực tế cần có lockfile phù hợp, đồng thời kiểm tra cách cài package, phiên bản Node và quyền chạy ứng dụng. BuildKit còn hỗ trợ cache mounts để tăng tốc tải dependency; **cache mount lúc build không tự trở thành một layer của image cuối**.

### 6.2. Xóa ở layer sau không hoàn nguyên layer trước

Xem Dockerfile minh họa:

```dockerfile
FROM alpine:3.21
COPY temporary.zip /tmp/temporary.zip
RUN rm /tmp/temporary.zip
```

Ở filesystem hợp nhất của image cuối, `temporary.zip` có thể không còn hiện ra. Nhưng nội dung của nó **đã được đưa vào layer ở bước `COPY`** và không tự bị loại bỏ khỏi các blob của layer cũ. Vì vậy:

- Xóa một tệp ở bước build sau **không đảm bảo giảm kích thước image**.
- Xóa mật khẩu, token hoặc khóa riêng ở layer sau **không loại bỏ rủi ro lộ thông tin** từ layer cũ.
- Muốn tránh tệp xuất hiện trong image cuối, nên không đưa tệp vào image ngay từ đầu, dùng multi-stage build, `.dockerignore`, và cơ chế secret của BuildKit khi cần dùng secret trong lúc build.

Với các tệp tạm tạo và xóa trong **cùng một chỉ thị `RUN`**, layer kết quả thường không chứa chúng; tuy nhiên đây không phải phương thức thích hợp để xử lý secret. Secret phục vụ build cần được đưa qua `RUN --mount=type=secret` hoặc phương pháp an toàn tương đương, tránh để lộ trong image, log hay cache.

### 6.3. Copy-up có chi phí và lớp ghi không thích hợp cho mọi workload

Khi ứng dụng sửa một tệp lớn đã có từ image, thao tác copy-up có thể khiến hệ thống phải sao chép nhiều dữ liệu trước khi thay đổi. Nếu container liên tục ghi log, cache hoặc dữ liệu nghiệp vụ trong lớp ghi:

- Dung lượng lớp ghi có thể tăng nhanh, gây đầy vùng lưu trữ Docker.
- Hiệu năng có thể không phù hợp với workload nhiều cập nhật nhỏ hoặc đồng thời.
- Khi container bị thay thế, dữ liệu chưa được chuyển ra nơi lưu trữ lâu dài có thể mất.

Thực hành tốt là **ghi log ứng dụng ra stdout/stderr** để logging driver hoặc hệ thống giám sát thu thập; dùng volume/bind mount cho dữ liệu cần giữ; và giới hạn, giám sát sử dụng đĩa tùy môi trường. Log được Docker thu thập từ stdout/stderr thường có cơ chế lưu trữ riêng với writable root filesystem của container, nên không được đánh đồng mọi tệp log với lớp ghi image.

Một số lệnh kiểm tra hữu ích:

```bash
docker image ls
docker image history layer-demo:1.0
docker system df -v
docker ps --size
docker diff <container-name>
docker inspect <container-name>
```

`docker system df -v` cung cấp góc nhìn dung lượng image/container/volume mà Docker quản lý. `docker ps --size` phản ánh thống kê dung lượng filesystem container nhưng có các giới hạn và không thay thế quan sát toàn bộ lưu trữ, volume, log hoặc chi phí metadata. `docker diff` giúp xem đường dẫn được thêm/sửa/xóa trong lớp ghi của container; `docker inspect` cung cấp cấu hình mount và storage metadata tùy nền tảng.

## 7. Lớp ghi riêng tác động đến bảo mật và vận hành

**Lớp ghi của container không phải ranh giới bảo mật tuyệt đối**, cũng không phải cơ chế mã hóa dữ liệu. Container còn phụ thuộc vào cách Docker Engine, kernel, namespace, cgroup, seccomp, Linux capabilities, user namespace và mount được cấu hình.

Một số vấn đề thực tế cần phân biệt:

- **Tính bất biến của image** không đồng nghĩa container đang chạy là bất biến: tiến trình vẫn có thể sửa filesystem trong phạm vi được phép.
- **Mount từ host** có thể cung cấp quyền đọc/ghi dữ liệu host; giới hạn quyền user, đường dẫn và chế độ read-only khi phù hợp.
- **Secret trong image layer** vẫn có thể được khôi phục từ artifact hoặc cache dù bị che bởi layer mới; không dùng image layer để lưu bí mật.
- **Ứng dụng ghi tạm** có thể chạy tốt với root filesystem read-only nếu được cấp các đường dẫn ghi cần thiết qua tmpfs/volume, nhưng phải kiểm tra các thư mục cần ghi như `/tmp`, cache và PID file.
- **Container bị xóa và tạo lại** thường mất dữ liệu ở writable layer; pipeline triển khai/Compose cần mô tả volume và chính sách backup rõ ràng.

Có thể thử một container với root filesystem chỉ đọc:

```bash
docker run --rm --read-only --tmpfs /tmp alpine:3.21 sh -c "echo ok > /tmp/test.txt && cat /tmp/test.txt"
```

Lệnh này hoạt động vì `/tmp` được mount bằng tmpfs và vẫn ghi được, còn root filesystem mặc định bị giới hạn ở chế độ read-only. Các mount khác vẫn phụ thuộc quyền và chế độ cấu hình riêng. `tmpfs` không dành cho lưu dữ liệu lâu dài.

Đối với vận hành production, hình dung image là artifact có thể tái sử dụng, container là instance có thể thay thế, còn dữ liệu có giá trị phải có nơi lưu và cách phục hồi riêng. Đây là cơ sở để thiết kế các service bằng Docker Compose, triển khai qua CI/CD, kiểm soát tài nguyên và xử lý sự cố ổn định.

## 8. Chẩn đoán các hiện tượng dễ nhầm

| Hiện tượng | Nguyên nhân có khả năng liên quan đến layer | Hướng kiểm tra |
| --- | --- | --- |
| “Sửa tệp trong container A, container B vẫn thấy bản cũ” | Hai container có writable layer riêng | `docker diff` từng container; kiểm tra mount bằng `docker inspect` |
| “Restart còn file, recreate thì mất” | `restart` giữ layer; `rm` xóa writable layer | Kiểm tra ID container trước/sau, `docker volume ls` |
| “Đã `rm` file trong Dockerfile nhưng image vẫn lớn” | File ở layer trước vẫn còn trong image | Xem Dockerfile và `docker image history` |
| “Sao chép file vào image rồi chạy lại thấy nội dung khác” | Lớp ghi hoặc mount che bản trong image | `docker diff`, `docker inspect` mục `Mounts` |
| “Ghi dữ liệu vào `/data` nhưng `docker diff` không liệt kê” | `/data` có thể là volume/bind mount, ghi ra ngoài writable layer | `docker inspect` mục `Mounts` |
| “Ghi vào file lớn trong container làm tăng dung lượng đột ngột” | CoW có thể copy-up một tệp từ lower layer sang upper layer | Kiểm tra đường dẫn ghi và cân nhắc dùng volume |
| “Build mới xong nhưng container đang chạy vẫn là mã cũ” | Container hiện tại vẫn gắn với filesystem tạo từ image lúc khởi tạo | Kiểm tra image ID, digest và quy trình tái tạo container |
| “Không tìm thấy `upperdir` trên máy Windows/macOS” | Docker Desktop quản lý dữ liệu trong Linux VM hoặc dùng backend khác | Dùng Docker CLI/API thay vì tìm trực tiếp thư mục nội bộ |

### Câu hỏi tự kiểm tra

1. **Tại sao khởi chạy mười container từ một image thường không đòi hỏi mười bản sao image?** Vì các lớp filesystem nền có thể được tái sử dụng; mỗi container chỉ có lớp ghi và tài nguyên runtime riêng.
2. **Xóa file gốc trong container có xóa file khỏi image không?** Không. Container thường chỉ che file bằng metadata/lớp trên, còn image nền bất biến.
3. **Sửa file trong container rồi `docker stop`/`docker start` có mất sửa đổi không?** Thông thường không, nếu vẫn là chính container đó và file nằm trong lớp ghi bền theo vòng đời container.
4. **Xóa container nhưng muốn dữ liệu database còn tồn tại thì nên lưu ở đâu?** Một volume, bind mount hoặc dịch vụ lưu trữ bền vững có chính sách backup/restore; không dựa vào lớp ghi container.
5. **Vì sao `COPY secret.txt` rồi `RUN rm secret.txt` vẫn nguy hiểm?** Secret có thể còn trong layer chứa lần `COPY`, dù filesystem hợp nhất ở image cuối không còn thấy tệp.
6. **Lệnh nào cho thấy tệp đã được thêm/sửa/xóa trong writable layer?** `docker diff <container>`. Các thay đổi trong mounted volume không được trình bày như thay đổi lớp ghi này.

**Ghi nhớ mối quan hệ:** **Image** gồm các lớp filesystem **chỉ đọc** và metadata; khi **Docker Engine** tạo container, nó cung cấp **lớp ghi riêng** và **filesystem hợp nhất**. **Copy-on-write** giải thích việc sửa tệp mà không làm thay đổi image; **whiteout** giải thích việc xóa tệp nhìn thấy nhưng dữ liệu layer cũ vẫn còn. **Volume/bind mount/tmpfs** quyết định đường đi khác cho dữ liệu ghi, từ đó ảnh hưởng trực tiếp tới hiệu năng, bảo mật và khả năng duy trì trạng thái khi triển khai.
