# Sự cố đầy đĩa từ image, build cache, writable layer hoặc log

Host chạy Docker có thể hết dung lượng dù từng container vẫn báo `running`. Dung lượng có thể bị chiếm bởi image và layer dùng chung, build cache, writable layer của container, volume, log hoặc dữ liệu khác nằm trong Docker data-root. Nếu chỉ xóa một vài file trong container, vấn đề có thể không được giải quyết vì dữ liệu thật nằm ở layer khác hoặc filesystem host đã cạn inode.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, layer, runtime, filesystem và vòng đời container. Bài học này hướng dẫn xác định filesystem đang đầy, truy nguồn dung lượng Docker, phân biệt các vùng lưu trữ, dọn dẹp theo mức độ an toàn và thiết lập giới hạn để sự cố không lặp lại.

## 1. Nhận diện triệu chứng và phạm vi sự cố

Các dấu hiệu thường gặp:

- Docker build hoặc pull thất bại với lỗi `no space left on device`.
- Container không ghi được file, log hoặc dữ liệu tạm.
- Ứng dụng báo lỗi ghi database, upload hoặc tạo file.
- Docker daemon không tạo được container mới.
- Log tăng nhanh và filesystem chứa Docker data-root gần đầy.
- Host còn dung lượng theo một công cụ nhưng vẫn không tạo được file do hết inode.
- Docker Desktop báo disk image gần đạt giới hạn dù ổ đĩa host còn chỗ.

Lỗi có thể xuất hiện ở nhiều filesystem khác nhau. Ví dụ:

| Vùng đầy | Hậu quả có thể |
|---|---|
| Filesystem chứa Docker data-root | Pull, build, create container hoặc ghi layer thất bại |
| Filesystem chứa bind mount | Ứng dụng không ghi được dữ liệu mount |
| Filesystem chứa named volume | Database hoặc ứng dụng không ghi được dữ liệu bền vững |
| Filesystem chứa log/journal của host | Logging pipeline và dịch vụ hệ thống gặp lỗi |
| Inode table | Không tạo được file mới dù còn byte trống |
| Docker Desktop virtual disk | Container không ghi được dữ liệu dù ổ đĩa host còn dung lượng |

Không bắt đầu bằng việc xóa image hoặc volume ngay. Trước tiên phải xác định filesystem và loại dữ liệu đang chiếm chỗ.

## 2. Kiểm tra dung lượng filesystem và inode trên host

Trên Linux host:

~~~bash
df -hT
df -i
~~~

- `df -hT` hiển thị dung lượng, phần đã dùng, còn trống và loại filesystem.
- `df -i` hiển thị mức sử dụng inode.

Nếu filesystem có nhiều byte trống nhưng inode đã dùng 100%, ứng dụng vẫn có thể gặp `No space left on device` khi tạo file mới. Trường hợp này thường liên quan đến rất nhiều file nhỏ, cache hoặc file log phân mảnh.

Xem mount point:

~~~bash
findmnt
~~~

Xác định filesystem nào chứa thư mục dữ liệu Docker. Không mặc định Docker luôn lưu ở `/var/lib/docker`; vị trí có thể thay đổi theo `data-root`, rootless mode hoặc cấu hình nền tảng.

Lấy Docker data-root:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

Kiểm tra Docker daemon còn hoạt động và có thể truy vấn hay không. Khi filesystem gần đầy, một số lệnh Docker có thể chậm hoặc lỗi; vẫn có thể dùng `df` và công cụ hệ điều hành để đánh giá host.

## 3. Phân biệt Docker data-root với thư mục dữ liệu ứng dụng

Docker Engine lưu image metadata, container metadata, writable layer, volume và một số dữ liệu runtime trong các vị trí do daemon quản lý. Trên Linux, Docker data-root mặc định thường là `/var/lib/docker`, nhưng không nên dựa vào mặc định này. Một số bản Docker Engine dùng containerd image store và lưu content/snapshot của image dưới root của containerd (thường là `/var/lib/containerd`); khi đó không phải toàn bộ dung lượng image đều nằm dưới Docker data-root.

Ứng dụng cũng có thể ghi dữ liệu ra:

- Writable layer của container.
- Named volume do Docker quản lý.
- Bind mount trỏ tới thư mục host.
- Filesystem hoặc dịch vụ lưu trữ bên ngoài.

Xem mount của một container:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Trường `Source` cho biết đường dẫn nguồn trên host đối với bind mount hoặc volume mount. Nếu thư mục ứng dụng nằm trên bind mount, dung lượng có thể đang tiêu thụ ở filesystem host khác với Docker data-root.

Không kết luận Docker image chiếm hết disk chỉ vì filesystem chứa Docker đang đầy. Phải kiểm tra image, cache, layer, log, volume và dữ liệu host khác.

## 4. Dùng docker system df để xem Docker đang chiếm bao nhiêu

Lệnh tổng quan:

~~~bash
docker system df
~~~

Xem chi tiết:

~~~bash
docker system df -v
~~~

Output thường phân loại:

| Nhóm | Nội dung |
|---|---|
| Images | Image và các layer image |
| Containers | Writable layer của container |
| Local Volumes | Volume do Docker quản lý |
| Build Cache | Cache của quá trình build |

Các cột size và reclaimable là ước lượng theo cách Docker tính toán. Layer image có thể được nhiều image cùng tham chiếu; không cộng từng kích thước riêng như thể mọi layer đều độc lập. Reclaimable cũng không có nghĩa xóa mục đó chắc chắn an toàn với quy trình triển khai của tổ chức.

Nếu cần tìm image đang dùng:

~~~bash
docker image ls
docker ps -a --size
~~~

`docker ps -a --size` giúp xem writable layer size của container và virtual size theo khả năng hiển thị của CLI. Virtual size có thể bao gồm layer image dùng chung, vì vậy không nên cộng trực tiếp mọi dòng để tính dung lượng vật lý.

## 5. Hiểu các nguồn chiếm dung lượng

<table>
<tr><th>Nguồn</th><th>Đặc điểm</th><th>Cách điều tra</th></tr>
<tr><td>Image/layer</td><td>Artifact được pull hoặc build; layer có thể dùng chung</td><td><code>docker system df -v</code>, <code>docker image ls</code></td></tr>
<tr><td>Build cache</td><td>Layer/cache trung gian của BuildKit hoặc builder</td><td><code>docker buildx du</code>, <code>docker system df -v</code></td></tr>
<tr><td>Writable layer</td><td>Thay đổi ghi vào filesystem riêng của container</td><td><code>docker ps -as</code>, <code>docker diff</code></td></tr>
<tr><td>Container logs</td><td>Log stdout/stderr do logging driver lưu hoặc chuyển tiếp</td><td><code>docker inspect</code>, logging driver options</td></tr>
<tr><td>Volume/bind mount</td><td>Dữ liệu bền vững hoặc thư mục host được mount</td><td><code>docker volume ls</code>, <code>docker inspect</code>, <code>du</code></td></tr>
</table>

Một host có thể đầy do nhiều nguồn cùng lúc. Dọn cache nhưng không giới hạn log có thể chỉ giải phóng dung lượng tạm thời.

## 6. Image và layer chiếm dung lượng như thế nào?

Docker image được tạo từ các layer bất biến. Các image có thể dùng chung layer nền, ví dụ nhiều service cùng dựa trên một base image. Docker chỉ cần lưu một bản layer chung trong storage backend khi nội dung và digest trùng nhau.

Các nguyên nhân làm image storage tăng:

- Pull nhiều version hoặc tag khác nhau của cùng ứng dụng.
- Base image lớn hoặc có nhiều package không cần thiết.
- Build tạo nhiều image thử nghiệm và tag cũ.
- Multi-stage build không được dùng đúng, khiến toolchain nằm trong runtime image.
- Image cũ không còn được container nào tham chiếu nhưng chưa được prune.
- CI runner giữ nhiều image giữa các job.

Xem image:

~~~bash
docker image ls
docker system df -v
~~~

Xem lịch sử layer của một image:

~~~bash
docker history --no-trunc payments-api:2.7.0
~~~

`docker history` giúp xem layer và lệnh build liên quan, nhưng kích thước hiển thị không phải lúc nào cũng bằng dung lượng vật lý có thể thu hồi vì layer có thể được chia sẻ.

## 7. Dọn image theo mức độ ảnh hưởng

Xóa image dangling (thường là image không còn tag):

~~~bash
docker image prune
~~~

Xóa mọi image không được container nào tham chiếu:

~~~bash
docker image prune -a
~~~

Trước khi dùng `-a`, kiểm tra:

- Image có được dùng cho rollback hoặc triển khai khẩn cấp không.
- Có pipeline nào đang dựa vào image cache local không.
- Registry có còn lưu đúng digest để pull lại không.
- Host có thể tải lại image khi cần hay đang ở môi trường offline.
- Việc pull lại có làm tăng tải mạng hoặc thời gian phục hồi không.

Không xóa image đang được container sử dụng; Docker thường bảo vệ reference đó. Tuy nhiên, image không được container hiện tại sử dụng vẫn có thể là bản rollback đã được giữ chủ động.

Tag không phải bằng chứng duy nhất cho một release. Ghi nhận digest và release inventory trước khi prune các image cũ.

## 8. Build cache và BuildKit

Build cache giúp Docker/BuildKit tái sử dụng kết quả của các bước build không thay đổi. Cache làm build nhanh hơn nhưng có thể chiếm nhiều dung lượng, nhất là trên builder dùng lâu dài hoặc CI runner chạy nhiều project.

Xem dung lượng cache:

~~~bash
docker system df -v
docker buildx du
~~~

`docker buildx du` xem cache của builder được chọn. Nếu có nhiều builder, kiểm tra đúng builder context trước khi dọn:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Tùy phiên bản Docker/Buildx, lệnh và thông tin hiển thị có thể khác. Dùng `docker buildx du` cho builder Buildx; `docker system df -v` cung cấp góc nhìn tổng hợp từ Docker Engine. Kiểm tra `docker buildx --help` trên môi trường đang dùng.

## 9. Dọn build cache có chọn lọc

Dọn cache không còn được sử dụng:

~~~bash
docker builder prune
~~~

Chỉ dọn cache cũ hơn một khoảng thời gian:

~~~bash
docker builder prune --filter until=168h
~~~

Với Buildx builder cụ thể:

~~~bash
docker buildx prune --filter until=168h
~~~

Các lệnh prune thường yêu cầu xác nhận tương tác. Dùng `--force` chỉ trong automation đã được kiểm soát và có kế hoạch cache rõ ràng.

Xóa cache làm các lần build sau phải thực hiện lại một số bước, tăng thời gian build và tải dependency. Nó không xóa source code hoặc image đang được container sử dụng, nhưng có thể làm pipeline chậm hơn.

Không mặc định dọn toàn bộ cache của mọi builder trên host dùng chung. Kiểm tra builder và phạm vi cache trước khi thực hiện.

## 10. Writable layer của container

Khi container chạy, thay đổi ghi vào filesystem không nằm trên mount thường đi vào writable layer. Ví dụ:

- Ứng dụng ghi file tạm vào `/tmp`.
- Package được cài trực tiếp trong container đang chạy.
- Log được ghi vào `/var/log` bên trong container.
- Ứng dụng tạo cache hoặc file upload vào thư mục không được mount volume.

Writable layer gắn với vòng đời container. Khi container bị xóa, các thay đổi trong layer này cũng bị xóa. Dữ liệu cần giữ lâu dài nên được đặt trên volume hoặc bind mount.

Xem kích thước container:

~~~bash
docker ps -as
~~~

Xem những đường dẫn đã thay đổi so với image:

~~~bash
docker diff api
~~~

`docker diff` hiển thị:

- `A`: path được thêm.
- `C`: path được thay đổi.
- `D`: path bị xóa.

Lệnh này không hiển thị dung lượng từng path. Dùng công cụ filesystem bên trong container hoặc trên mount host để tìm thư mục lớn.

## 11. Tìm file lớn trong writable layer

Nếu image có `du`:

~~~bash
docker exec api sh -c 'du -xhd1 / 2>/dev/null | sort -h'
~~~

Sau đó điều tra thư mục lớn:

~~~bash
docker exec api sh -c 'du -xhd1 /var 2>/dev/null | sort -h'
~~~

Image tối giản có thể không có `sh`, `du` hoặc `sort`. Dùng công cụ chẩn đoán phù hợp với image hoặc container debug riêng; không cài tiện ích vào image production chỉ để điều tra một lần.

Đối chiếu kết quả với:

~~~bash
docker diff api
docker inspect --format '{{json .Mounts}}' api
~~~

Nếu thư mục lớn nằm trên volume hoặc bind mount, xóa container không giải phóng dữ liệu đó. Phải quản lý dữ liệu tại volume hoặc filesystem host tương ứng.

## 12. Không xóa trực tiếp dữ liệu storage nội bộ Docker

Trên Linux, storage driver như overlay2 có thể lưu dữ liệu dưới Docker data-root. Các thư mục như `overlay2`, `containers`, `image` và `buildkit` được Docker Engine quản lý.

Không dùng `rm -rf` để xóa thư mục con trong Docker data-root khi daemon đang hoạt động. Việc xóa trực tiếp có thể:

- Làm hỏng metadata hoặc layer reference.
- Khiến image/container không nhất quán.
- Làm daemon không khởi động hoặc không xóa được resource.
- Xóa nhầm dữ liệu volume hoặc log cần giữ.

Nếu cần tìm writable layer host path, có thể xem metadata:

~~~bash
docker inspect --format '{{json .GraphDriver.Data}}' api
~~~

Đường dẫn trong `GraphDriver.Data` phụ thuộc storage driver. Chỉ dùng để điều tra, không sửa/xóa nội dung trực tiếp. Dùng Docker API/CLI để quản lý vòng đời resource.

## 13. Container logs có thể làm đầy đĩa

Nếu ứng dụng ghi liên tục ra stdout/stderr, logging driver có thể lưu log cục bộ. Với `json-file`, nếu không cấu hình rotation, file log có thể tăng liên tục.

Xem logging driver:

~~~bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

Xem đường dẫn log container nếu driver cung cấp:

~~~bash
docker inspect --format '{{.LogPath}}' api
~~~

Trường `LogPath` có thể rỗng với một số remote logging driver hoặc cấu hình không lưu file cục bộ. Không giả định mọi log đều nằm trong một đường dẫn cố định.

Nếu ứng dụng tự ghi log vào file trong container, `docker logs` không tự quản lý file đó. Xác định file log nằm trong writable layer, volume hay bind mount trước khi xử lý.

## 14. Cấu hình rotation cho json-file

Khi dùng `json-file`, có thể cấu hình giới hạn dung lượng và số file:

~~~bash
docker run -d --name api \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

Ví dụ này giới hạn mỗi file log ở mức 10 MB và giữ tối đa năm file theo cơ chế rotation của driver.

Đặt mặc định daemon trên Linux Engine trong `/etc/docker/daemon.json`:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5"
  }
}
~~~

Các giá trị `log-opts` được khai báo dưới dạng chuỗi. Sau khi cập nhật cấu hình daemon, áp dụng theo quy trình vận hành host. Default mới chỉ áp dụng cho container được tạo sau khi cấu hình có hiệu lực; container cũ cần được recreate để dùng options mới.

Không chỉnh sửa hoặc truncate file log nội bộ Docker trong khi daemon đang quản lý file. Dùng logging driver và quy trình recreate phù hợp để thay đổi cấu hình.

## 15. Driver local và logging từ xa

Docker có driver `local` được thiết kế để lưu log hiệu quả và có rotation mặc định. Có thể đặt options rõ ràng:

~~~bash
docker run -d --name api \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

Remote logging driver như journald, syslog, Fluentd hoặc dịch vụ cloud có thể chuyển log ra ngoài Docker data-root. Tuy nhiên, backend vẫn có thể đầy hoặc ngừng nhận dữ liệu; cần quản lý retention, buffer và retry ở hệ thống đích.

Với một số cấu hình remote driver, Docker có thể duy trì dual logging cache để hỗ trợ `docker logs`. Hành vi này phụ thuộc driver và cấu hình. Không dựa vào cache cục bộ như kho lưu trữ lâu dài.

Nếu log đã được chuyển tới backend, truy vấn và retention cần được quản lý tại backend. Kiểm tra quyền, network, TLS và chi phí lưu trữ.

## 16. Log của journald và host service

Trên Linux host, journald có thể lưu log Docker daemon và container nếu logging driver tương ứng được dùng. Dung lượng journal có thể tăng độc lập với Docker json-file.

Kiểm tra:

~~~bash
journalctl --disk-usage
~~~

Xem cấu hình journal retention và giới hạn dung lượng theo bản phân phối/systemd. Có thể vacuum journal theo tuổi hoặc dung lượng bằng công cụ systemd:

~~~bash
sudo journalctl --vacuum-time=7d
~~~

Hoặc:

~~~bash
sudo journalctl --vacuum-size=1G
~~~

Các lệnh vacuum xóa journal cũ theo tiêu chí đã chọn; xác nhận chính sách retention và yêu cầu audit trước khi chạy. Không xóa file journal thủ công khi journald đang hoạt động.

## 17. Volume và bind mount cũng có thể làm đầy đĩa

Volume thường dùng để lưu dữ liệu cần tồn tại sau khi container bị recreate. Database, file upload và queue persistence có thể tăng dung lượng trong volume.

Liệt kê volume:

~~~bash
docker volume ls
docker system df -v
~~~

Xem mount của container:

~~~bash
docker inspect --format '{{json .Mounts}}' database
~~~

Với volume local driver, inspect volume để tìm mountpoint:

~~~bash
docker volume inspect database-data
~~~

Mountpoint thường nằm trong Docker data-root nhưng vị trí phụ thuộc driver. Với bind mount, dữ liệu nằm ở source path trên host.

Không xóa volume để giải phóng dung lượng trước khi xác định dữ liệu và backup. Volume có thể chứa database duy nhất của hệ thống.

## 18. Vì sao xóa file trong container không luôn giải phóng dung lượng?

Image layer là bất biến. Nếu một file được tạo ở layer image trước, rồi bị xóa trong layer sau, dữ liệu của layer cũ vẫn có thể tồn tại trong image storage. Filesystem hợp nhất chỉ thể hiện file đã bị xóa, nhưng byte ở layer cũ chưa biến mất khỏi artifact.

Ví dụ Dockerfile không tối ưu:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y build-essential
RUN apt-get purge -y build-essential && rm -rf /var/lib/apt/lists/*
~~~

Các layer cũ vẫn có thể chứa package và dữ liệu tải về. Gộp thao tác cài đặt và dọn package cache trong cùng một layer:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*
~~~

Nếu build tool chỉ cần trong giai đoạn compile, dùng multi-stage build để không đưa toolchain vào runtime image:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Ví dụ cần điều chỉnh version/toolchain theo dự án. Mục tiêu là chỉ đưa artifact runtime cần thiết vào final image.

## 19. Xử lý file đã xóa nhưng tiến trình vẫn giữ mở

Trên Linux, nếu process mở file rồi file bị xóa khỏi directory entry, dung lượng có thể chưa được giải phóng cho tới khi process đóng file descriptor cuối cùng.

Tìm file đã xóa nhưng còn được mở:

~~~bash
sudo lsof +L1
~~~

Nếu tìm thấy file log lớn, xác định process/container sở hữu và dùng cơ chế log rotation/reopen hoặc restart có kiểm soát. Không kill process hoặc restart database chỉ để giải phóng disk khi chưa đánh giá tác động.

Hiện tượng này có thể xuất hiện với log rotation sai cách, ứng dụng tiếp tục ghi vào file đã unlink hoặc dịch vụ host giữ file cũ.

## 20. Quy trình dọn dẹp an toàn

Thực hiện theo thứ tự:

1. Xác định filesystem đầy bằng `df -hT` và `df -i`.
2. Xác định Docker data-root bằng `docker info`.
3. Xem tổng quan bằng `docker system df -v`.
4. Xác định nguồn chiếm chỗ: image, build cache, writable layer, log, volume hoặc bind mount.
5. Ghi nhận resource cần giữ cho rollback, offline recovery và dữ liệu ứng dụng.
6. Dọn cache cũ hoặc image dangling trước nếu có thể tái tạo/pull lại.
7. Xử lý log bằng rotation/retention và backend phù hợp.
8. Chỉ dọn container dừng khi chắc chắn không còn cần dữ liệu writable layer.
9. Xác minh dung lượng và inode sau mỗi nhóm thao tác.
10. Đặt cảnh báo và capacity policy để phát hiện sớm lần sau.

Không chạy một lệnh prune rộng khi chưa xem danh sách resource và tác động của nó.

## 21. Các lệnh prune và phạm vi tác động

| Lệnh | Tác động | Lưu ý |
|---|---|---|
| `docker image prune` | Xóa dangling images | Kiểm tra image cần giữ |
| `docker image prune -a` | Xóa image không được container tham chiếu | Có thể phải pull lại image rollback |
| `docker container prune` | Xóa container đã dừng | Writable layer của container bị mất |
| `docker builder prune` | Xóa build cache không còn cần | Build sau có thể chậm hơn |
| `docker buildx prune` | Dọn cache của builder được chọn | Kiểm tra đúng builder |
| `docker network prune` | Xóa network không được container sử dụng | Kiểm tra network automation |
| `docker volume prune` | Xóa volume không được container sử dụng theo semantics phiên bản/flags | Có nguy cơ mất dữ liệu bền vững |
| `docker system prune` | Dọn nhiều nhóm resource không dùng | Xem xác nhận và phạm vi trước khi chạy |

`docker system prune` không phải công cụ sửa chữa mọi loại đầy đĩa. Nó không dọn dữ liệu đang được sử dụng, file trong bind mount, log của host ngoài phạm vi Docker hoặc mọi volume đang được tham chiếu.

Không thêm `--volumes` một cách máy móc. Volume chứa dữ liệu ứng dụng có thể không còn container tham chiếu tạm thời nhưng vẫn cần giữ để phục hồi. Backup và xác nhận chủ sở hữu dữ liệu trước khi xóa volume.

## 22. Giải phóng dung lượng theo từng tình huống

**Build cache lớn**

~~~bash
docker buildx du
docker buildx prune --filter until=168h
~~~

**Image cũ không còn được dùng**

~~~bash
docker image ls
docker image prune -a
~~~

Chạy lệnh prune sau khi xác nhận image có thể tải lại và không cần cho rollback/offline operation.

**Container dừng để lại writable layer lớn**

~~~bash
docker ps -a --size
docker diff <container>
~~~

Kiểm tra dữ liệu trước khi xóa:

~~~bash
docker rm <stopped-container>
~~~

Chỉ xóa container nếu dữ liệu trong writable layer không cần giữ. Nếu cần dữ liệu, copy/export hoặc chuyển sang volume theo quy trình có backup.

**Log Docker tăng nhanh**

Kiểm tra driver/options rồi áp dụng rotation cho container mới hoặc recreate có kiểm soát. Với `json-file`, đặt `max-size` và `max-file`; với journald/remote driver, quản lý retention ở backend tương ứng.

**Volume hoặc bind mount lớn**

Kiểm tra dữ liệu ứng dụng, retention, backup và chủ sở hữu. Dọn theo chính sách của database/object store/ứng dụng; không dùng Docker prune để thay thế quy trình quản lý dữ liệu.

## 23. Docker Compose và logging/resource configuration

Compose cho phép cấu hình logging cho từng service:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"

  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Kiểm tra cấu hình đã resolve:

~~~bash
docker compose config
~~~

Áp dụng logging config mới:

~~~bash
docker compose up -d --force-recreate api worker
~~~

Container cần được recreate để nhận logging options mới. Trước khi recreate, xác nhận ứng dụng shutdown an toàn và dữ liệu cần giữ nằm trong volume/bind mount.

Compose không tự đặt quota cho mọi loại disk usage. Nếu cần kiểm soát dung lượng ứng dụng, thiết kế volume quota hoặc filesystem quota theo nền tảng lưu trữ, đồng thời theo dõi mức sử dụng.

## 24. Docker Desktop và virtual disk

Docker Desktop thường lưu dữ liệu Linux container trong virtual disk do Desktop quản lý. Dung lượng mà Linux guest nhìn thấy và dung lượng file disk image trên Windows/macOS host có thể khác nhau.

Sau khi xóa image/cache trong Linux VM:

- Filesystem bên trong VM có thể có nhiều block trống hơn.
- File virtual disk trên host có thể chưa giảm kích thước ngay.
- Cơ chế reclaim/compact phụ thuộc phiên bản Docker Desktop, backend và loại virtual disk.

Kiểm tra Docker Desktop disk usage trong giao diện/diagnostics của phiên bản đang dùng. Dùng các tính năng disk image management/compact được Docker Desktop hỗ trợ; không tự xóa hoặc sửa file virtual disk khi Docker Desktop đang chạy.

## 25. Inode đầy dù còn dung lượng byte

Nếu `df -h` cho thấy còn dung lượng nhưng thao tác tạo file vẫn thất bại, kiểm tra:

~~~bash
df -i
~~~

Tìm thư mục có nhiều file nhỏ:

~~~bash
sudo du --inodes -x -d 3 /var 2>/dev/null | sort -n
~~~

Tùy phiên bản `du`, tùy chọn có thể khác. Trên filesystem có hàng triệu file, việc quét inode có thể tốn thời gian và I/O; chạy trong khung bảo trì nếu host đang chịu tải.

Các nguồn thường gặp:

- Cache tạo một file cho mỗi object.
- Log spool hoặc queue tạo nhiều segment nhỏ.
- Ứng dụng tạo file tạm nhưng không dọn.
- Build cache hoặc package cache có nhiều metadata.
- Thư mục upload không có retention.

Giải quyết inode cần xóa hoặc gom đúng file theo chính sách dữ liệu. Tăng dung lượng byte không nhất thiết tăng số inode nếu filesystem được tạo với inode table cố định.

## 26. Theo dõi dung lượng và đặt ngưỡng cảnh báo

Nên theo dõi ít nhất:

- Phần trăm sử dụng byte của filesystem chứa Docker data-root.
- Phần trăm inode đã sử dụng.
- Dung lượng image và số lượng image cũ.
- Build cache size theo builder.
- Writable layer size của container.
- Log growth rate và retention.
- Volume/bind mount usage.
- Số lần pull/build thất bại do disk.

Đặt cảnh báo trước khi filesystem đạt 100%. Ngưỡng cụ thể phụ thuộc tốc độ tăng dữ liệu và thời gian cần để mở rộng/dọn dẹp. Một host tăng hàng chục GB mỗi giờ cần ngưỡng cảnh báo sớm hơn host chỉ tăng vài MB mỗi ngày.

Có thể định kỳ ghi nhận:

~~~bash
df -hT
df -i
docker system df -v
docker buildx du
docker ps -as
~~~

Lưu snapshot theo thời gian để nhận ra xu hướng thay vì chỉ xem một lần khi sự cố đã xảy ra.

## 27. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `docker pull` hoặc build báo no space | Docker data-root hoặc build cache đầy | `df -hT`, `docker system df -v`, `docker buildx du` |
| `docker system df` thấp nhưng host disk đầy | Bind mount, host log, journal hoặc dữ liệu ngoài Docker | Kiểm tra filesystem bằng `du`, mount và journal |
| Container size tăng liên tục | Writable layer hoặc ứng dụng ghi file không giới hạn | `docker ps -as`, `docker diff`, `du` |
| Log file lớn bất thường | Thiếu rotation hoặc app log vào file riêng | Inspect logging driver, LogPath và app log path |
| Xóa image nhưng disk không giảm nhiều | Layer được chia sẻ hoặc nguồn chiếm chỗ là cache/log/volume | Xem `docker system df -v` và kiểm tra từng nguồn |
| Xóa file nhưng disk chưa giảm | Process giữ file descriptor mở | `lsof +L1` |
| Còn byte nhưng không tạo file được | Hết inode | `df -i` |
| Prune xong build chậm | Build cache đã bị xóa | Đánh giá lại cache retention và builder |
| Docker Desktop disk image vẫn lớn | Virtual disk chưa compact/reclaim | Kiểm tra công cụ disk management của Desktop |
| Database volume chiếm nhiều dung lượng | Dữ liệu, WAL, backup hoặc retention tăng | Dùng công cụ quản trị database và backup policy |

## 28. Checklist ứng phó sự cố đầy đĩa

- [ ] Xác định filesystem đầy bằng `df -hT` và `df -i`.
- [ ] Xác định Docker data-root thực tế.
- [ ] Đo image, container, volume và build cache bằng `docker system df -v`.
- [ ] Kiểm tra builder cache bằng `docker buildx du`.
- [ ] Kiểm tra writable layer bằng `docker ps -as` và `docker diff`.
- [ ] Xác định log driver, rotation, LogPath và backend retention.
- [ ] Kiểm tra bind mount/volume trên đúng filesystem host.
- [ ] Tìm file đã xóa nhưng còn mở nếu dung lượng chưa được thu hồi.
- [ ] Không xóa trực tiếp thư mục storage nội bộ Docker.
- [ ] Không prune volume khi chưa xác nhận backup và chủ sở hữu dữ liệu.
- [ ] Dọn từng nhóm resource và đo lại sau mỗi bước.
- [ ] Xác minh Docker build/pull/create hoạt động trở lại.
- [ ] Đặt cảnh báo dung lượng, inode và tốc độ tăng log/cache.

## 29. Ghi nhớ

- Lỗi đầy đĩa có thể do byte hoặc inode; luôn kiểm tra cả `df -hT` và `df -i`.
- Docker data-root không nhất thiết nằm ở đường dẫn mặc định; lấy từ `docker info`.
- `docker system df -v` giúp phân loại image, container, volume và build cache.
- Image layer có thể dùng chung; kích thước hiển thị không đồng nghĩa dung lượng vật lý có thể thu hồi.
- Build cache làm build nhanh hơn nhưng cần retention theo builder và CI workload.
- Writable layer gắn với container; dữ liệu cần giữ nên nằm trên volume hoặc bind mount.
- `docker diff` chỉ liệt kê path thay đổi, không đo dung lượng path.
- Docker logs phụ thuộc logging driver; cấu hình rotation và retention cho đúng backend.
- Không xóa thủ công dữ liệu trong Docker data-root khi daemon quản lý.
- Prune image/cache/container có thể ảnh hưởng rollback hoặc build; prune volume có nguy cơ mất dữ liệu.
- File đã unlink nhưng process còn mở có thể tiếp tục chiếm disk.
- Docker Desktop virtual disk có thể không thu nhỏ ngay sau khi prune.
- Theo dõi dung lượng, inode và tốc độ tăng trưởng để xử lý trước khi host chạm 100%.

Sự cố đầy đĩa cần được xử lý theo nguồn dữ liệu thực tế. Khi phân biệt image/layer, build cache, writable layer, log và volume, người vận hành có thể giải phóng đúng vùng, bảo toàn dữ liệu cần thiết và thiết lập rotation/retention để Docker host duy trì khả năng build, pull và chạy container ổn định.
