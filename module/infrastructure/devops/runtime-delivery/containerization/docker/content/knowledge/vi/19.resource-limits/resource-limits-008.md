# Ảnh hưởng của lớp ghi, volume và logging đến sử dụng đĩa

Một container chạy vài tuần rồi máy báo `No space left on device`. Người vận hành kiểm tra image: chỉ vài trăm MiB. Họ xóa container và tạo lại, dung lượng đĩa giảm tạm thời nhưng chẳng bao lâu lại đầy. Lần khác, xóa container không giúp gì vì dữ liệu đang nằm trong **named volume**; hoặc `docker ps --size` hiển thị lớp ghi nhỏ nhưng file log `json-file` đã tăng lên nhiều GiB.

Đó là lý do **giới hạn tài nguyên đĩa của Docker phải được phân tích theo từng vùng lưu trữ**. Image layers, writable container layer, named volume, bind mount, log driver và BuildKit cache có vòng đời, công cụ đo và cách giải phóng dung lượng khác nhau. Không có một con số “kích thước container” nào đại diện chính xác cho tất cả những thứ này.

Bài thuộc chương **Giới hạn tài nguyên** của module Docker. Nội dung kết nối kiến thức về image/layer, persistent storage, logging, BuildKit/Buildx và vận hành Docker Engine để giúp bạn **phân loại, đo, đặt giới hạn và xử lý rủi ro hết đĩa mà không xóa nhầm dữ liệu cần giữ**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu của **image layers**, **writable layer**, **named/anonymous volume**, **bind mount**, **tmpfs**, **container logs** và **build cache**.
2. Giải thích cơ chế **copy-on-write (CoW)**, `copy-up`, `whiteout` và lý do sửa/xóa file ở lớp ghi có thể gây tốn dung lượng bất ngờ.
3. Hiểu vì sao ghi vào volume hoặc bind mount không được tính như ghi vào writable layer, dù cả hai đều là thao tác filesystem từ bên trong container.
4. Nhận biết khác biệt giữa log ra `stdout/stderr` được logging driver quản lý và log file do ứng dụng tự ghi vào filesystem.
5. Dùng `docker ps --size`, `docker inspect --size`, `docker system df -v`, `docker volume inspect`, `docker logs` và `docker buildx du` đúng mục đích.
6. Cấu hình giới hạn/rotation của logging driver, hiểu phạm vi của quota writable layer và những giới hạn trên volume.
7. Thực hành tạo dữ liệu ở ba nơi khác nhau, đo đạc và quan sát vòng đời của chúng sau khi xóa container.
8. Chẩn đoán `ENOSPC`, hết inode hoặc đĩa ảo Docker Desktop đầy mà không tùy tiện chạy lệnh prune phá dữ liệu.

## 1. Một container có nhiều nơi tiêu thụ tài nguyên đĩa

Khi nhìn từ trong container, ứng dụng chỉ thấy những đường dẫn như `/app`, `/data` hoặc `/var/log`. Nhưng ở phía Docker Engine, dữ liệu có thể thuộc những hệ thống khác nhau:

```mermaid
flowchart TD
    H["Docker host / Docker Desktop VM"] --> I["Image layers: dùng chung, chỉ đọc"]
    H --> W["Container writable layer"]
    H --> V["Named/anonymous volumes"]
    H --> B["Bind mounts: đường dẫn host"]
    H --> L["Logging driver / log storage"]
    H --> C["BuildKit / Buildx cache"]
    H --> T["Tmpfs: dữ liệu tạm trong bộ nhớ"]
    I --> R["Root filesystem của container"]
    W --> R
    V --> M["Mount tại /data"]
    B --> M2["Mount tại /workspace"]
    T --> M3["Mount tại /run/tmp"]
```

| Loại dữ liệu | Sinh ra từ đâu? | Còn lại sau khi xóa container? | Cách quan sát chính |
| --- | --- | --- | --- |
| **Image layers** | `docker pull`, `docker build`, base image và các layer build | Thường còn nếu image còn được lưu/tham chiếu | `docker image ls`, `docker system df -v` |
| **Writable layer** của container | Ghi/sửa/xóa file tại đường dẫn không được mount đè | **Không**; bị loại khi xóa container | `docker ps --size`, `docker inspect --size` |
| **Named volume** | Gắn volume để lưu dữ liệu độc lập | **Có** cho đến khi xóa volume | `docker volume ls/inspect`, `docker system df -v` khi driver hỗ trợ |
| **Anonymous volume** | Volume không đặt tên ổn định, có thể do image `VOLUME` hoặc runtime | Tùy cách xóa container và chính sách; dễ thành dữ liệu mồ côi | `docker volume ls` và `docker inspect .Mounts` |
| **Bind mount** | File/thư mục trên **host chạy daemon** | **Có**, vì dữ liệu nằm ngoài container | `docker inspect .Mounts`, công cụ dung lượng trên host |
| **Container stdout/stderr logs** | Logging driver thu thập output của tiến trình | Thường gắn với vòng đời container đối với file-based logging; tùy driver/backend | `docker logs`, `docker inspect .LogPath` và cấu hình driver |
| **Log file do app tự ghi** | `/var/log/app.log`, `/data/logs`... | Tùy file nằm ở writable layer, volume hay bind mount | Xác định đường dẫn mount, `du` và policy app |
| **Build cache** | BuildKit, Buildx, layer/cache record | Có vòng đời riêng với container runtime | `docker buildx du`, `docker system df` |
| **Tmpfs** | Docker `--tmpfs` hoặc `--mount type=tmpfs` | **Không bền vững** | Mounts, memory metrics; không coi là lưu trữ đĩa thông thường |

Chú ý ký tự dấu mềm có thể xuất hiện trong từ “writable” trên một số bộ hiển thị; thuật ngữ kỹ thuật vẫn là **writable container layer**.

**Ba hiểu nhầm thường dẫn tới xóa nhầm dữ liệu:**

- Xóa **container** có thể giải phóng writable layer và dữ liệu log file gắn với nó, nhưng **không xóa named volume**.
- Xóa **image** không tự xóa những file nghiệp vụ trong volume.
- Dọn **build cache** có thể giải phóng dung lượng build, nhưng không làm một file log runtime đang tăng trưởng ngừng ghi.

## 2. Image layer và writable layer: dữ liệu nhìn thấy không phải dữ liệu sở hữu riêng

Image Docker thường được lưu theo cơ chế layer bất biến, có thể chia sẻ giữa nhiều image và container. Khi container bắt đầu chạy với storage driver hỗ trợ mô hình phân lớp (ví dụ OverlayFS/`overlay2` trên Linux), Docker cung cấp một góc nhìn root filesystem hợp nhất:

```text
Image base layer       ┐
Image dependency layer │  Các lớp dưới: chỉ đọc
Image application      ┘
Container upper layer     Lớp trên: ghi riêng của container
                       ↓
Merged filesystem mà process trong container nhìn thấy
```

Khi ứng dụng đọc file `/app/config.json` vốn có trong image, thao tác đọc **không cần tạo bản sao file đó trong writable layer**.

Khi ứng dụng tạo file mới `/tmp/output.txt` ở đường dẫn không bị volume/bind/tmpfs che, file mới sẽ được ghi vào writable layer.

### Copy-on-write và copy-up

Giả sử image có một file `/app/data.bin` dung lượng 200 MiB ở lớp chỉ đọc. Container sửa vài byte trong file đó. Với OverlayFS thông thường, việc ghi vào file ở lower layer có thể khiến filesystem thực hiện **copy-up file sang upper layer trước khi sửa**.

Hệ quả: **sửa một phần nhỏ có thể làm writable layer tăng đáng kể** so với số byte thực tế mà ứng dụng thay đổi.

```mermaid
flowchart LR
    F["Image layer: /app/data.bin (200 MiB)"] -->|"Đọc"| R["Không cần copy"]
    F -->|"Ghi vào file lower layer"| U["Copy-up sang upper layer"]
    U --> M["Chỉnh nội dung"]
    M --> S["Writable layer tăng dung lượng"]
```

Mức tăng thực tế phụ thuộc storage driver, filesystem, kỹ thuật tối ưu và chế độ ghi. Không dùng ví dụ trên làm công thức cứng “mọi lần ghi đều nhân đôi 200 MiB”; nhưng nó giải thích vì sao **cập nhật database/file lớn ở writable layer thường không phải cách lưu dữ liệu dài hạn tốt**.

### Whiteout: xóa file không đồng nghĩa xóa bytes ở image layer

Nếu file `/app/old-artifact.tar` đã nằm trong image layer, bạn chạy:

```bash
rm /app/old-artifact.tar
```

từ container, lớp ghi có thể lưu **whiteout** để che file ở lớp thấp hơn. File biến mất khỏi góc nhìn container, nhưng bytes ở image layer bất biến không được tự xóa.

Tương tự trong Dockerfile:

```dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/big.bin bs=1M count=100
RUN rm /big.bin
```

Lớp chứa `/big.bin` đã được tạo trước đó vẫn có thể làm image lớn, dù lớp sau xóa file khỏi filesystem cuối. Để giảm image size, cần tránh thêm dữ liệu không cần ngay từ đầu, dọn file tạm **trong cùng một `RUN`** khi phù hợp, hoặc dùng **multi-stage build** để chỉ copy artifact cần thiết.

**Lưu ý:** các ví dụ này mô tả mô hình layered filesystems nói chung; chi tiết lưu trữ, metadata, số lớp và cách tính có thể khác giữa driver, BuildKit và Docker Engine image store.

## 3. Writable layer phình to bởi những loại ghi nào?

Các kiểu dữ liệu dễ làm writable layer tăng:

1. File upload được lưu trong `/app/uploads` nhưng không mount volume.
2. Database hoặc message queue lưu state vào thư mục mặc định trong container.
3. Log ứng dụng ghi trực tiếp vào `/var/log/app.log` thay vì `stdout/stderr` hoặc volume được quản lý.
4. Cache của package manager, compiler, thumbnail, model inference, temporary extraction.
5. File được image cung cấp nhưng ứng dụng thường xuyên sửa, kích hoạt copy-up.
6. File bị xóa sau khi đã được tạo và đang còn được một tiến trình mở; blocks có thể chưa được giải phóng cho tới khi file descriptor đóng.
7. Lượng lớn file nhỏ làm **hết inode** dù tổng số GiB chưa cao.

### Writable layer không phù hợp cho mọi dữ liệu

Writable layer rất hữu ích cho một số file tạm của container nhưng:

- Thường có vòng đời ngắn gắn với container.
- Hiệu năng ghi có thể chịu ảnh hưởng của union filesystem/copy-up.
- Dễ tăng không kiểm soát nếu ghi dữ liệu nghiệp vụ mà không có rotation/retention.
- Dữ liệu biến mất khi container bị xóa và tạo mới, trừ khi được sao lưu bên ngoài.

Dữ liệu cần bền vững thường nên nằm ở **named volume, bind mount hoặc dịch vụ lưu trữ chuyên dụng** theo kiến trúc hệ thống. Dữ liệu thuần tạm có thể phù hợp với `tmpfs` nếu có giới hạn bộ nhớ và tính chất nhạy cảm phù hợp.

### Xóa container khác với dừng container

`docker stop CONTAINER` dừng tiến trình nhưng giữ container cùng writable layer. `docker rm CONTAINER` xóa container và writable layer tương ứng. Nếu container được tạo với `--rm`, Docker tự xóa nó khi tiến trình kết thúc theo cơ chế runtime.

Không giả định `docker restart` hoặc rebuild image tự xóa lớp ghi: một container vẫn là container cũ cho tới khi bị recreate/xóa.

## 4. Named volume: dữ liệu ở ngoài writable layer nhưng vẫn chiếm đĩa

Một named volume:

```bash
docker volume create app-data
docker run -d --name app \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sleep 3600
```

được Docker quản lý độc lập với root filesystem layer ghi của container. Khi ứng dụng ghi `/data/report.bin`, dữ liệu đó nằm ở **volume** (theo volume driver) chứ không phải writable layer của container.

Điều này giúp:

- Giữ dữ liệu khi thay thế/recreate container.
- Tách vòng đời ứng dụng và vòng đời dữ liệu.
- Tránh một số đặc tính copy-up của ghi file trong image layer khi dùng volume phù hợp.
- Có thể dùng volume cho nhiều container khi application-level consistency và quyền cho phép.

**Nhưng volume không hề miễn phí**: file DB, index, WAL, backup, cache và log nằm trong volume vẫn dùng dung lượng của storage backend.

### Một volume cũ không được reset khi nâng cấp image

Nếu container cũ ghi 20 GiB vào volume và bạn xóa container rồi chạy image mới với cùng volume, 20 GiB đó vẫn tồn tại. Nó có thể còn được ứng dụng sử dụng, hoặc là file lỗi thời cần retention/migration riêng.

Với volume trống gắn lên một thư mục image đã có file, Docker có thể copy nội dung image vào volume trong lần khởi tạo theo hành vi mặc định. Volume đã có dữ liệu sẽ che nội dung bên dưới đường dẫn mount. Vì vậy một quá trình nâng cấp image không tự dọn file cũ trong volume.

### Named và anonymous volume

- **Named volume:** tên rõ ràng, ví dụ `app-data`, dễ tham chiếu khi tạo lại container.
- **Anonymous volume:** Docker tạo tên/ID ngẫu nhiên; có thể còn sót lại sau khi container bị xóa nếu không được xóa cùng container hoặc bởi công cụ điều phối.

Dùng `docker inspect CONTAINER --format '{{json .Mounts}}'` để biết thực tế đang mount loại gì. Trong Compose, việc dùng `docker compose down -v` có thể xóa volumes được khai báo và dữ liệu đi cùng. Không dùng `-v` trong thao tác dọn nếu mục tiêu là giữ database.

### Volume có được Docker đặt giới hạn dung lượng mặc định không?

Một local named volume thông thường **không tự có quota theo MiB/GiB chỉ vì đặt tên**. Nó dùng không gian lưu trữ của hệ thống và có thể làm đầy filesystem nơi Docker hoặc volume driver lưu dữ liệu.

Muốn giới hạn, bạn có thể cần:

- Quota từ filesystem/storage backend hoặc volume plugin hỗ trợ.
- Chính sách ứng dụng (giới hạn upload, retention, WAL/log cleanup, database capacity planning).
- Tách volume sang filesystem riêng và giám sát.
- Quy hoạch dung lượng/backup theo nhu cầu triển khai.

`docker run --memory` là giới hạn **bộ nhớ**, không phải quota kích thước volume.

## 5. Bind mount: dữ liệu ở host, có thể không được cộng vào Docker disk usage

Bind mount trỏ tới thư mục/file trên **host chạy Docker daemon**:

```bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/data \
  alpine:3.21 ls /data
```

Đường dẫn `/srv/app-data` phải tồn tại trên Linux daemon host của ví dụ; không mặc định laptop CLI có cùng filesystem nếu đang dùng remote Docker context hoặc Docker Desktop VM.

Một file 5 GiB được tạo tại `/data/big.bin` trong container có thể thực chất là file 5 GiB của `/srv/app-data` trên host. Các con số `docker ps --size` hay `docker system df` **không nhất thiết tính nó vào writable layer hoặc local volume managed by Docker**.

### Những trường hợp dễ nhầm

| Tình huống | Dữ liệu tính vào đâu? |
| --- | --- |
| Container tạo `/data/a.txt`, `/data` là bind mount | Filesystem chứa đường dẫn source trên Docker daemon host |
| Container tạo `/data/a.txt`, `/data` là named volume | Storage backend của volume |
| Container tạo `/data/a.txt`, không có mount tại `/data` | Writable layer của container, trừ trường hợp mount khác |
| Container ghi `/run/cache.tmp`, `/run` là tmpfs | Tmpfs, chủ yếu tài nguyên bộ nhớ; dữ liệu không bền |
| Container ghi log tới `/data/logs/app.log`, `/data` là volume | Volume; không phải file container log do driver quản lý |
| Container in log ra `stdout` | Logging driver quản lý theo cấu hình Engine/container |

Một volume/bind mount có thể nằm trên **ổ đĩa vật lý khác** với Docker Root Dir. Vì thế cần kiểm tra filesystem thực tế bằng các công cụ trên host và backend storage tương ứng.

### Docker Desktop và đĩa ảo

Với Docker Desktop, nhiều dữ liệu images/containers/cache/volumes nằm trong **disk image của Linux VM**. Dung lượng file đĩa ảo nhìn từ macOS/Windows không nhất thiết bằng tổng “kích thước logic” mà Docker CLI hiển thị. Xóa image hoặc container có thể giải phóng không gian **trong filesystem VM** nhưng việc host thu hồi dung lượng đĩa ảo còn phụ thuộc cơ chế reclaim/compaction của phiên bản Desktop.

Không truy cập và xóa thủ công file trong vùng dữ liệu VM để “ép” lấy lại dung lượng; dùng công cụ quản trị được Docker Desktop hỗ trợ và xác nhận dữ liệu quan trọng đã được backup.

## 6. Docker logs: stdout/stderr có vòng đời khác log file của ứng dụng

Docker thu thập output của tiến trình container qua **logging driver** được cấu hình. Ứng dụng ghi:

```sh
echo "request completed"
echo "warning: retry" >&2
```

đến `stdout/stderr` có thể được Docker thu thập, lưu cục bộ hoặc gửi đến backend khác tùy driver. `docker logs` thường dùng để đọc các log mà logging driver hỗ trợ.

Ngược lại, nếu ứng dụng tự ghi:

```sh
echo "request completed" >> /var/log/my-app.log
```

thì đây là **file trong filesystem**. Vị trí lưu thuộc writable layer, volume hoặc bind mount tùy nơi `/var/log/my-app.log` thực sự trỏ tới. Docker không tự áp dụng các `--log-opt` của logging driver lên file tùy ý này.

### Bốn trường hợp cần phân biệt

| App ghi log ở đâu? | Ai quyết định retention? | Dùng đĩa ở đâu? |
| --- | --- | --- |
| `stdout/stderr` + `json-file` | Docker logging driver và cấu hình rotation | File log thuộc Docker daemon storage |
| `stdout/stderr` + `local` | Docker local logging driver (có rotation mặc định) và tùy chọn | Docker daemon storage |
| `stdout/stderr` + `journald` hoặc external driver | Journald/collector/backend và cơ chế cache của Engine nếu có | Tùy backend; có thể ngoài Docker Root Dir |
| File `/data/logs/app.log` | Ứng dụng/sidecar/logrotate hoặc chính sách storage | Writable layer hoặc volume/bind mount theo đường dẫn |

**Quan trọng:** logging driver có thể gửi log ra syslog, journald, fluentd hoặc dịch vụ ngoài. Dùng `docker logs` trên một số driver có điều kiện hoặc tính năng đọc lại/dual logging cache; không nên khẳng định một lệnh đọc luôn có đầy đủ toàn bộ lịch sử log.

### Driver `json-file` và nguy cơ tăng không giới hạn

Ở nhiều cấu hình Docker Engine, driver mặc định là `json-file` nhằm hỗ trợ các công cụ Docker và khả năng tương thích. Theo mặc định, `json-file` có thể **không giới hạn kích thước log bằng rotation** nếu người vận hành chưa cấu hình `max-size`/`max-file` phù hợp.

Ví dụ một service in 100 KiB/s liên tục ra stdout tạo xấp xỉ 8,64 GiB dữ liệu log thô trong một ngày, chưa tính metadata và overhead. Đó là **tốc độ ghi minh họa**, không phải quy tắc kích thước thật của mọi logging driver.

`docker ps --size` hiển thị dữ liệu liên quan writable layer, nhưng **không nên dựa vào nó để kết luận file log do Docker quản lý nhỏ**. Các chỉ số và cách phân bổ log khác nhau theo driver, Engine và backend.

## 7. Cấu hình rotation để logging không làm đầy đĩa

Khi dùng logging driver `json-file`, có thể giới hạn kích thước file log và số lượng file được giữ:

```bash
docker run --rm \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'echo "hello from stdout"'
```

Ý nghĩa:

- `max-size=10m`: ngưỡng kích thước cho một file log theo cơ chế driver.
- `max-file=3`: số file log được giữ theo rotation policy của driver khi `max-size` được thiết lập.
- Log cũ có thể bị loại theo chính sách; đây là **retention dựa vào kích thước**, không phải hệ thống archive bất biến.

Để chọn driver `local`, vốn được thiết kế để lưu log cục bộ hiệu quả và có rotation theo mặc định:

```bash
docker run --rm \
  --log-driver local \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'echo "hello from local logger"'
```

Dùng driver nào còn phụ thuộc yêu cầu truy xuất, khả năng đọc bởi `docker logs`, chính sách tập trung log và các công cụ của tổ chức.

### Cấu hình daemon mặc định

Một ví dụ `daemon.json` về mặt nội dung:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Đây chỉ là **đoạn cấu hình mẫu**, không phải hướng dẫn ghi đè file cấu hình Engine. Trong vận hành thực tế, quản trị viên cần hợp nhất với cấu hình daemon hiện có, kiểm tra khả năng driver, áp dụng restart/reload đúng cách và lên kế hoạch tránh gián đoạn.

**Các giá trị của `log-opts` trong JSON phải là string.** Khi thay đổi default logging driver/options của daemon, các container **đã tồn tại không tự nhận lại cấu hình mới**; thường cần tạo lại container với cấu hình log mong muốn.

### Kiểm tra cấu hình hiện tại

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect CONTAINER \
  --format '{{json .HostConfig.LogConfig}}'

docker inspect CONTAINER \
  --format '{{.LogPath}}'
```

`LogPath` phù hợp nhất để chẩn đoán file-based drivers khi Engine cung cấp đường dẫn tương ứng; nó có thể rỗng hoặc không đại diện toàn bộ log với driver khác. Với Docker Desktop, đường dẫn có thể nằm trong Linux VM, không phải path trực tiếp trong macOS/Windows.

**Không tự sửa/xóa/truncate log file đang được Docker logging driver sử dụng.** Driver quản lý file và rotation; can thiệp thủ công có thể gây mất log, sai trạng thái file descriptor hoặc lỗi vận hành. Hãy chỉnh rotation/retention và recreate container có kiểm soát.

## 8. Thực hành tự chứa: một container, ba nơi ghi dữ liệu

Thí nghiệm sử dụng **Alpine**, một named volume và một container tạm có log rotation riêng. Dữ liệu được tạo rất nhỏ: khoảng **64 KiB** ở writable layer, **128 KiB** trong volume và 20 dòng stdout.

Yêu cầu: Docker Engine/Desktop chạy Linux containers, quyền tải `alpine:3.21` nếu chưa có. Kiểm tra tên `disk-lab` và `disk-lab-data` **chưa được dự án khác sử dụng**. Nếu đã có, đổi tên trong toàn bộ lệnh, không xóa tài nguyên không thuộc lab.

### 8.1. Kiểm tra bối cảnh trước khi chạy

```bash
docker context show
docker info --format 'root={{.DockerRootDir}} logging={{.LoggingDriver}}'

docker ps -a --filter name=disk-lab
docker volume ls --filter name=disk-lab-data
```

Ghi nhận trạng thái đĩa hiện tại:

```bash
docker system df
docker system df -v
```

Đây là các phép quan sát. Chúng không làm sạch dữ liệu và không thay đổi Docker objects.

### 8.2. Tạo named volume và container lab

```bash
docker volume create disk-lab-data

docker run -d --name disk-lab \
  --mount type=volume,source=disk-lab-data,target=/data \
  --log-driver json-file \
  --log-opt max-size=1m \
  --log-opt max-file=2 \
  alpine:3.21 sh -c '
    mkdir -p /work
    dd if=/dev/zero of=/work/writable.bin bs=1024 count=64 2>/dev/null
    dd if=/dev/zero of=/data/persistent.bin bs=1024 count=128 2>/dev/null
    n=1
    while [ "$n" -le 20 ]; do
      echo "log-line=$n"
      n=$((n+1))
    done
    sleep 600
  '
```

Ba thao tác có ý nghĩa khác nhau:

- `/work/writable.bin` thuộc **writable layer** vì không có mount ở `/work`.
- `/data/persistent.bin` thuộc **named volume** `disk-lab-data`.
- `echo "log-line=..."` ghi ra **stdout** và được Docker `json-file` logging driver quản lý.

Giá trị `--log-opt` chỉ định rotation cho chính container lab, tránh phải sửa daemon config. 20 dòng log có thể chưa chạm ngưỡng 1 MiB, nên **đừng kỳ vọng thấy file rotation ngay trong thí nghiệm này**.

### 8.3. Kiểm chứng file bên trong container

```bash
docker exec disk-lab sh -c '
  ls -lh /work/writable.bin /data/persistent.bin
  du -sh /work /data
'

docker logs --tail 25 disk-lab
```

Bạn sẽ thấy hai file có kích thước logic gần 64 KiB và 128 KiB, cùng những dòng `log-line=...`.

Lệnh `du` bên trong container đo block usage của **đường dẫn trong filesystem đang nhìn thấy**, không cho biết một mình nó là writable layer, volume hay bind mount; bạn phải kết hợp **mount metadata** để phân loại.

Kết quả dung lượng physical trên ổ đĩa có thể khác số KiB logic do filesystem block size, metadata, CoW, nén hoặc cách cấp phát của backend.

### 8.4. Đo theo lớp trên Docker Engine

```bash
docker ps --size --filter name=disk-lab

docker inspect --size disk-lab \
  --format 'rw_bytes={{.SizeRw}} rootfs_virtual_bytes={{.SizeRootFs}}'

docker inspect disk-lab \
  --format '{{json .Mounts}}'

docker inspect disk-lab \
  --format '{{json .HostConfig.LogConfig}}'

docker inspect disk-lab \
  --format 'log_path={{.LogPath}}'

docker system df -v
```

Kỳ vọng ở mức khái niệm:

- Kích thước writable layer chủ yếu phản ánh file `/work/writable.bin` và những thay đổi khác trong lớp ghi, **không cộng toàn bộ volume 128 KiB**.
- Volume `disk-lab-data` là một đối tượng khác, có thể được liệt kê ở phần local volumes của `docker system df -v`.
- Logs do `json-file` quản lý được xem qua `docker logs`/`LogConfig`/`LogPath`, **không nên xem là một phần mặc nhiên được tính đầy đủ vào `SizeRw`**.
- `SizeRootFs` hoặc “virtual size” có thể chứa kích thước image layers cùng lớp ghi; **không cộng nó như dung lượng tăng thêm cho mỗi container**, vì các lower layers được chia sẻ.

### 8.5. Xóa container, kiểm tra volume vẫn còn

```bash
docker rm -f disk-lab

docker volume ls --filter name=disk-lab-data
docker volume inspect disk-lab-data
```

Lúc này writable layer và log file gắn với container được Docker quản lý theo vòng đời container đã bị loại, nhưng volume vẫn tồn tại.

Kiểm tra dữ liệu còn nguyên bằng container mới:

```bash
docker run --rm \
  --mount type=volume,source=disk-lab-data,target=/data \
  alpine:3.21 sh -c '
    ls -lh /data/persistent.bin
    test -s /data/persistent.bin && echo VOLUME_DATA_PERSISTED
  '
```

Kết quả mong đợi: `VOLUME_DATA_PERSISTED`. File `/work/writable.bin` của container cũ không tự xuất hiện trong container mới.

### 8.6. Dọn volume lab khi đã kiểm chứng

**Chỉ chạy nếu đã xác nhận volume `disk-lab-data` thuộc bài lab và không có dữ liệu cần giữ:**

```bash
docker volume rm disk-lab-data
```

Đây là thao tác **xóa dữ liệu** của volume, khác hoàn toàn với `docker rm`. Không dùng `docker volume prune` hoặc `docker system prune --volumes` chỉ để kết thúc bài học.

## 9. Đo dung lượng: chọn đúng công cụ cho đúng nguồn

Không có một lệnh Docker nào luôn thống kê đầy đủ mọi byte của image, logs, bind mounts, volume drivers và external logging systems trên mọi cấu hình.

| Công cụ | Nó cho biết gì? | Nó không đảm bảo gì? |
| --- | --- | --- |
| `docker system df` | Thống kê dung lượng Docker objects như image, container, local volume, build cache ở mức Engine | Không đo tất cả bind mounts, external logs và mọi backend |
| `docker system df -v` | Thống kê chi tiết hơn về images/containers/volumes/cache | Không thay `du`/`df` trên host |
| `docker ps --size` | Size writable layer và virtual size theo cách Engine báo cáo | Không bao trọn dữ liệu volume, bind, logs |
| `docker inspect --size` | `SizeRw` và `SizeRootFs` khi Engine hỗ trợ | Không phải báo cáo dung lượng vật lý toàn host |
| `docker volume inspect NAME` | Driver, mountpoint/metadata của volume | Không luôn trả ra dung lượng data đã ghi |
| `docker inspect CONTAINER .Mounts` | Mount loại nào, source/destination/RW | Không trực tiếp đo dung lượng file trong mount |
| `docker inspect CONTAINER .LogPath` | Đường dẫn log khi driver cung cấp | Không phải lúc nào có file log local |
| `docker logs --tail 100` | Nội dung log gần đây có thể đọc được | `--tail` **không giới hạn dung lượng log đang lưu** |
| `docker buildx du` | Sử dụng cache của builder đang chọn | Không đo lượng dữ liệu runtime trong volumes |
| `df -h` trên Linux host | Dung lượng và free space của filesystem | Không chỉ ra ngay đối tượng Docker gây đầy |
| `df -i` trên Linux host | Dung lượng inode còn lại | Không thay byte usage; inode có thể cạn trước bytes |
| `du -sh PATH` trên host | Block usage của một cây đường dẫn | Có thể bị quyền hạn, mount chồng, hardlink/sparse file ảnh hưởng |

### Ví dụ kiểm tra trên Linux daemon host

```bash
docker info --format '{{.DockerRootDir}}'

docker system df -v

df -h
df -i
```

Sau khi xác định chính xác Docker Root Dir, bạn có thể đo dung lượng **trên host mà daemon chạy** bằng công cụ quản trị hệ thống, nhưng **không tự xóa hoặc sửa trực tiếp** các file trong vùng lưu trữ Docker Engine.

Docker Engine hiện đại có thể sử dụng các hình thức image store khác nhau (Docker-managed và containerd-based); đường dẫn cụ thể phụ thuộc phiên bản/config. Trên Desktop, filesystem daemon thường nằm trong Linux VM nên lệnh host macOS/Windows không truy cập trực tiếp cùng đường dẫn.

### Tại sao kích thước “virtual” không thể cộng thẳng?

Giả sử ba container cùng dùng image 800 MiB và mỗi container có 20 MiB writable layer. Một danh sách có thể cho “virtual size” xấp xỉ 820 MiB **trên mỗi container**, nhưng không có nghĩa ba bản image riêng tiêu thụ `3 × 800 MiB` trên đĩa.

Image layers bất biến có thể được **chia sẻ**. Để tìm chỗ có thể thu hồi, dùng thông tin **shared/unique/reclaimable** khi Engine cung cấp và xét reference còn giữ image/cache nào.

## 10. Build cache và image không sử dụng: dung lượng tồn ngoài runtime container

Dockerfile build nhiều lần có thể tạo ra:

- Image layers mới.
- Các stage trung gian và build cache records.
- Cache mount của BuildKit như npm cache, Go build cache.
- Artifact export, OCI tar, image trong registry.
- Build contexts không bị `.dockerignore` loại trừ, có thể làm bước `COPY` và cache lớn hơn.

Kiểm tra:

```bash
docker system df -v

docker buildx ls
docker buildx du
```

`docker buildx du` phản ánh **cache của builder được chọn**. Một builder `docker-container` riêng có thể có cache khác với builder mặc định, và CI runner mới có thể giữ cache riêng. Dọn build cache có thể tăng không gian trống nhưng làm các build tiếp theo chậm hơn.

### Tối ưu image không phải giải pháp cho volume đang lớn

Giả sử PostgreSQL lưu 50 GiB vào named volume. Việc giảm image runtime từ 800 MiB xuống 300 MiB **không làm 50 GiB database tự biến mất**. Bạn phải có chính sách data retention, vacuum/compaction hoặc lưu trữ chuyên dụng phù hợp với database, và phải bảo đảm tính nhất quán dữ liệu.

Ngược lại, nếu dung lượng chủ yếu là BuildKit cache không còn cần dùng, bạn có thể đánh giá chính sách prune cache **đúng builder**, không cần can thiệp vào volume database.

## 11. Đặt giới hạn tài nguyên: điều gì thật sự giới hạn đĩa?

Một số cờ Docker dễ bị hiểu nhầm:

| Cơ chế/cờ | Nó giới hạn gì? | Không phải giới hạn gì? |
| --- | --- | --- |
| `--memory=512m` | Giới hạn memory của container theo cgroup khi được hỗ trợ | **Không** phải giới hạn 512 MiB volume/log |
| `--cpus=2` | Hạn mức sử dụng CPU | Không giới hạn tốc độ tăng đĩa |
| `--pids-limit` | Số tiến trình/tasks theo cgroup khi hỗ trợ | Không phải quota file hay inode |
| `--device-read-bps`/`--device-write-bps` | Tốc độ I/O thiết bị ở môi trường hỗ trợ | Không đặt trần tổng số GiB lưu trên filesystem |
| `--log-opt max-size` + `max-file` | Retention/rotation theo driver tương ứng | Không giới hạn file log tự ghi vào volume |
| `--storage-opt size=...` | Có thể giới hạn writable container layer **chỉ với storage driver/backing filesystem hỗ trợ** | Không tự giới hạn named volume/bind mount/log backend |
| Filesystem quota/volume driver quota | Giới hạn một dataset/filesystem/volume theo backend | Không mặc định do `docker run` cung cấp phổ quát |
| Tmpfs size | Giới hạn kích thước mount tmpfs tương ứng | Không biến tmpfs thành persistent disk |

### `--storage-opt size` không phổ quát

Docker có tùy chọn hạn mức storage của container trong một số môi trường, chẳng hạn:

```bash
docker run --storage-opt size=2G IMAGE ...
```

**Không nên áp dụng nguyên lệnh trên trên mọi host.** Khả năng hỗ trợ phụ thuộc storage driver, backing filesystem và cấu hình quota. Ví dụ với `overlay2`, một số chế độ giới hạn kích thước yêu cầu XFS có project quotas (`pquota`/`prjquota`). Trên Docker Desktop, rootless hoặc driver khác, tùy chọn có thể không khả dụng hoặc có cách thực hiện khác.

Dù hoạt động, hạn mức này nhằm vào **writable layer**, không kiểm soát dung lượng của named volume, bind mount hoặc external logging driver.

**Quy tắc:** muốn hạn chế file upload trong `/data` thuộc volume, phải quản lý riêng volume/backend và chính sách ứng dụng; không chỉ đặt `--storage-opt`.

## 12. Docker Compose: volume bền vững và log rotation

Ví dụ Compose dưới đây tách data path và cấu hình log driver:

```yaml
services:
  app:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        mkdir -p /data
        echo "service started" >> /data/events.log
        echo "application ready"
        sleep 3600
    volumes:
      - app-data:/data
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  app-data:
```

Phân tích:

- `/data/events.log` là **file trong volume**, **không** chịu giới hạn `max-size/max-file` của driver logging.
- `echo "application ready"` in ra stdout, được driver `local` thu thập và rotate theo cấu hình.
- Named volume `app-data` được giữ khi container được recreate, trừ khi bị xóa.
- `logging.options` là chuỗi YAML trong ví dụ; hãy kiểm tra `docker compose config` trước khi chạy.

Lệnh kiểm chứng trong môi trường lab:

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose logs --tail 20
docker compose exec app ls -lh /data/events.log
```

Sau khi dừng:

```bash
docker compose down
```

`down` thông thường không xóa named volume. **`docker compose down -v` có thể xóa cả named volume được khai báo cùng dữ liệu; không dùng trong production chỉ để giải phóng container/log.**

### Không nhầm `logging` với cấu hình ứng dụng

Nếu ứng dụng có một cơ chế viết logfile riêng, hãy cấu hình rotation/retention của **ứng dụng hoặc log collector**. Docker Compose `logging` không tự chuyển file `/data/events.log` thành stdout, cũng không tự dọn thư mục log trong volume.

Trong hệ thống nhiều service, cần hoạch định log volume, upload retention, database logs và Docker logging backend như những nguồn dung lượng tách biệt.

## 13. Khi đĩa đầy: quy trình điều tra không xóa nhầm dữ liệu

Khi host phát sinh `No space left on device`, hãy phân loại rủi ro **trước khi chạy lệnh dọn**. Một lệnh prune có thể xóa image dùng để rollback, build cache cần cho CI hoặc dữ liệu volume chưa được backup.

```mermaid
flowchart TD
    A["ENOSPC / disk usage cao"] --> B["Kiểm tra df -h và df -i trên daemon host"]
    B --> C["docker system df -v và docker ps --size"]
    C --> D{"Nguồn chiếm chỗ lớn nhất?"}
    D -->|"Logs"| E["Inspect LogConfig/LogPath, rotation, collector"]
    D -->|"Volume / bind"| F["Xác định dữ liệu nghiệp vụ, backup, retention"]
    D -->|"Writable layer"| G["Xác định app ghi sai path hoặc copy-up"]
    D -->|"Image / build cache"| H["Đánh giá image/cache không còn sử dụng"]
    E --> I["Đặt giới hạn và kế hoạch giảm dữ liệu"]
    F --> I
    G --> I
    H --> I
    I --> J["Dọn có chọn lọc, theo dõi free bytes/inodes"]
```

### Bước 1 – Xác định filesystem hoặc inode nào cạn

Trên Linux daemon host:

```bash
df -h
df -i
```

Nếu disk còn trống nhưng inode bằng 0, có thể có rất nhiều file nhỏ. Việc tăng giới hạn log theo dung lượng không giải quyết trực tiếp một tập file nhỏ sinh ra vô hạn trong volume.

Trên Docker Desktop, cũng kiểm tra **giới hạn/dung lượng đĩa ảo của Desktop** và không gian trống của host OS. Docker daemon chạy trong VM có thể báo đầy riêng ngay cả khi host vẫn còn dung lượng.

### Bước 2 – Phân loại nguồn Docker

```bash
docker system df -v
docker ps --size
docker volume ls
docker buildx du
```

Các con số không nhất thiết cộng lại thành toàn bộ `df -h` vì filesystem chứa nhiều dữ liệu ngoài Docker, còn bind mounts/log backends/đĩa ảo có cơ chế đo riêng.

### Bước 3 – Tìm container có log hoặc dữ liệu ghi bất thường

```bash
docker ps -a

docker inspect CONTAINER \
  --format 'log={{json .HostConfig.LogConfig}} path={{.LogPath}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Với container đang chạy và có công cụ:

```bash
docker exec CONTAINER sh -c '
  du -sh /tmp /var/log /data 2>/dev/null || true
'
```

**Không tự diễn giải `du -sh /data` là writable layer.** Nếu `/data` là volume, dữ liệu đó thuộc volume. Hãy nhìn mount metadata trước.

### Bước 4 – Quyết định hành động ít rủi ro nhất

| Đã xác định nguyên nhân | Hành động hợp lý | Cần tránh |
| --- | --- | --- |
| `json-file` logs tăng quá nhanh | Cấu hình rotation, giảm log không cần thiết, recreate container khi được phép | Tự truncate log file đang được daemon quản lý |
| App ghi log vào writable layer | Chuyển log sang stdout/collector hoặc policy file log phù hợp | Chỉ restart rồi coi như đã giải quyết |
| Database/volume tăng | Áp dụng retention/backup/compaction theo ứng dụng và capacity planning | Xóa volume hoặc file DB thủ công |
| Bind mount chứa upload cũ | Xác định chủ dữ liệu và retention, backup rồi dọn có chọn lọc | Xóa cả thư mục mount vì `docker system df` không tính |
| Build cache không còn cần | Dọn đúng builder theo chính sách, chấp nhận cold build sau đó | Prune toàn bộ không kiểm tra job CI |
| Image cũ không còn tham chiếu | Đối chiếu khả năng rollback, xóa đúng image không dùng | Xóa tất cả images trên host đang vận hành |
| Writable layer tăng vì app ghi sai path | Sửa mount/path và migrate dữ liệu trước recreate | `docker rm -f` trước khi backup dữ liệu cần giữ |
| Disk Desktop VM phình lớn | Dùng quản lý disk/reclaim được Desktop hỗ trợ | Can thiệp file disk image trong khi Docker đang hoạt động |

**Bước 5 – Kiểm chứng kết quả:** đo lại `df -h`, `df -i`, `docker system df -v` và những log/volume đã xử lý; quan sát tốc độ tăng sau sửa đổi. Đừng dừng ở việc đĩa vừa giảm vài GiB, vì một tiến trình vẫn ghi không kiểm soát sẽ làm đầy trở lại.

## 14. Các lệnh dọn tài nguyên: phân biệt phạm vi tác động

| Lệnh | Đối tượng nhắm tới | Rủi ro |
| --- | --- | --- |
| `docker rm CONTAINER` | Container đã dừng và writable layer/log gắn với container | Mất dữ liệu chưa được lưu bên ngoài container |
| `docker rm -f CONTAINER` | Buộc dừng và xóa container | Gián đoạn ứng dụng, nguy cơ mất dữ liệu chưa flush |
| `docker container prune` | Containers đã dừng theo phạm vi lệnh | Xóa lớp ghi của container đã dừng, có thể còn cần điều tra |
| `docker image prune` | Images không còn được dùng theo tiêu chí lệnh | Có thể mất image local cần để rollback |
| `docker builder prune` | Build cache của builder backend phù hợp | Build kế tiếp chậm, có thể mất cache phục vụ CI |
| `docker buildx prune --builder NAME` | Cache của builder Buildx chỉ định | Cần biết đúng builder và retention |
| `docker volume rm NAME` | Một volume đã xác định | **Mất dữ liệu volume** |
| `docker volume prune` | Những volume không được dùng theo tiêu chí lệnh | Có thể xóa dữ liệu không gắn container nhưng cần giữ |
| `docker compose down` | Dừng/xóa containers và networks thuộc project theo chính sách Compose | Gián đoạn dịch vụ; volumes thường còn |
| `docker compose down -v` | Thêm volumes được Compose quản lý/anonymous volumes tương ứng | **Có thể mất dữ liệu nghiệp vụ** |
| `docker system prune --volumes` | Nhiều loại tài nguyên không được dùng theo phạm vi lệnh, gồm volumes phù hợp | Phạm vi rộng, dễ xóa dữ liệu quan trọng |

Đặc biệt, **“không có container đang gắn” không có nghĩa một volume không còn cần dùng**. Volume có thể là backup, dữ liệu cho service đã tắt tạm hoặc khối dữ liệu chờ migration.

Trong production, luôn xác minh bằng inventory, owner, release policy, backup và kế hoạch rollback trước khi dùng các lệnh xóa. Tốt nhất dọn có chọn lọc theo tên/ID cụ thể.

## 15. Bảo mật và chuỗi cung ứng liên quan dung lượng đĩa

Dung lượng đĩa không chỉ là chỉ số hiệu năng; nó liên quan đến **sẵn sàng hệ thống, bảo mật dữ liệu và khả năng điều tra**.

- **Log chứa secret:** output stdout/stderr hoặc file log trong volume có thể chứa token, URL nội bộ, thông tin cá nhân. Rotation giảm dung lượng nhưng không thay redaction, phân quyền, mã hóa và retention theo chính sách.
- **Volume có dữ liệu quan trọng:** không nên bị xóa bởi một script dọn disk tự động không phân biệt data ownership.
- **Image và build cache:** có thể chứa artifact của nhiều stage, kể cả thông tin nhạy cảm bị ghi nhầm trong build. Chỉ import/export cache từ nguồn được kiểm soát và không ghi secret vào layer.
- **Disk exhaustion là rủi ro sẵn sàng:** file upload hoặc log spam có thể làm đầy disk, khiến DB không ghi được hoặc service không thể khởi động. Cần quotas, rate limits, alerts và kiểm soát nguồn tạo dữ liệu.
- **Tách vùng lưu trữ quan trọng:** cân nhắc filesystem/volume riêng cho DB, logs và build cache để một nguồn không làm cạn toàn bộ tài nguyên host.
- **Backup và restore định kỳ:** image có thể rebuild, nhưng dữ liệu nghiệp vụ trong volume cần chính sách khôi phục và kiểm tra tính nhất quán.
- **Đảm bảo log phục vụ điều tra:** chỉ giữ 2 file log nhỏ có thể không đáp ứng yêu cầu audit. Cần gửi log ra hệ thống tập trung được kiểm soát thay vì chỉ tăng max-file vô hạn.
- **Container không đặc quyền:** hạn chế đường dẫn mà ứng dụng có thể ghi; nếu chỉ cần dữ liệu ở `/data`, cân nhắc root filesystem read-only và mount data/tmpfs có chủ đích.

### Read-only root filesystem và các đường dẫn được phép ghi

Ví dụ:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c '
    echo temporary > /tmp/note
    echo persistent >> /data/event.log
  '
```

Thiết kế này giúp ứng dụng tránh ghi tùy ý vào writable rootfs nhưng **không tự giới hạn** dung lượng volume `app-data`. Nó cũng không ngăn process lạm dụng tmpfs đến giới hạn bộ nhớ nếu thiếu chính sách tài nguyên phù hợp.

## 16. Những hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Image 200 MiB thì container không thể dùng quá 200 MiB trên đĩa.” | **Sai** | Writable layer, volumes, logs và cache có thể lớn hơn image |
| “Ghi vào named volume sẽ tăng `SizeRw` tương ứng.” | **Sai** | Dữ liệu thuộc volume, không phải writable layer |
| “`docker ps --size` hiển thị toàn bộ file log và bind mount.” | **Sai** | Không phải báo cáo dung lượng đĩa toàn diện |
| “Xóa file image bằng `rm` trong container sẽ giảm size của image.” | **Sai** | Lower image layers bất biến, whiteout có thể che file |
| “Sửa một byte trong file ở image layer chỉ dùng thêm một byte upper layer.” | **Sai trong nhiều cấu hình** | Copy-up có thể sao chép file lớn vào writable layer |
| “`docker stop` dọn writable layer.” | **Sai** | Container vẫn tồn tại; xóa container mới loại lớp ghi |
| “Xóa container cũng xóa named volume.” | **Sai** | Named volume có vòng đời riêng |
| “`--memory 512m` đặt giới hạn 512 MiB cho volume.” | **Sai** | Giới hạn memory không phải disk quota |
| “`--storage-opt size` luôn hoạt động với mọi driver.” | **Sai** | Phụ thuộc storage driver/backing filesystem/quota support |
| “`docker logs --tail 100` làm log chỉ chiếm 100 dòng.” | **Sai** | Nó chỉ giới hạn **số dòng được hiển thị** |
| “Docker logging driver tự rotate file app ghi ở `/data/app.log`.” | **Sai** | Driver chỉ quản lý streams mà nó thu thập |
| “`log-opts` thay đổi trong daemon.json tự áp dụng cho container cũ.” | **Sai** | Container cũ thường cần recreate |
| “Tmpfs là giải pháp lưu dữ liệu bền vững trên disk.” | **Sai** | Đây là filesystem tạm, tính vào tài nguyên bộ nhớ phù hợp |
| “`docker volume prune` an toàn vì volume không có container gắn.” | **Sai** | Volume có thể vẫn chứa dữ liệu cần giữ |
| “`docker system df` bằng đúng `df -h` trên Docker host.” | **Sai** | Phạm vi đo khác nhau và còn dữ liệu ngoài Docker |
| “Docker Desktop xóa image thì file disk VM luôn thu nhỏ ngay.” | **Sai** | Cơ chế thu hồi/compact phụ thuộc môi trường |

## 17. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Ba nơi ghi.** Container có một file 100 MiB ở `/tmp/cache.bin`, một file 2 GiB ở `/data/db.bin` với `/data` là named volume và 1 GiB stdout log do `json-file` quản lý. `docker ps --size` có thể hiển thị tổng 3,1 GiB không? Vì sao?

**Bài 2 – Copy-up.** Image có file `/opt/model.bin` 500 MiB. Một process trong container sửa phần đầu file đó. Vì sao writable layer có thể tăng đáng kể? Điều gì xảy ra nếu container xóa file đó?

**Bài 3 – Xóa container.** Container `db` lưu dữ liệu chính ở named volume `db-data` nhưng có file cache riêng trong writable layer. Sau `docker rm -f db`, những dữ liệu nào dự kiến còn lại? Cần làm gì nếu muốn giữ cả cache?

**Bài 4 – Log rotation.** Một ứng dụng in 10 KiB/s liên tục ra stdout trên daemon dùng `json-file` không đặt `max-size`. Sau vài ngày host gần hết disk. Hãy đề xuất logging config, chính sách retention và cơ chế giám sát phù hợp.

**Bài 5 – File log của ứng dụng.** Compose đã đặt `logging.driver=local`, `max-size=10m`, nhưng `/data/logs/app.log` trong named volume tăng lên 20 GiB. Vì sao `max-size` không có tác dụng với file này? Bạn sẽ thay đổi phần nào?

**Bài 6 – Sai số đo.** `docker system df -v` báo container nhỏ nhưng Linux host filesystem gần đầy. Nêu ít nhất năm nguồn cần kiểm tra thêm ngoài writable layer.

**Bài 7 – Quota.** Tại sao `docker run --memory 256m` không đủ để giới hạn một database volume ở 5 GiB? `--storage-opt size=5G` có giới hạn volume đó không?

**Bài 8 – Compose down.** So sánh `docker compose down` và `docker compose down -v` khi project có database dùng named volume. Khi nào một lệnh có thể phá dữ liệu không thể tái tạo?

**Bài 9 – Đĩa đầy nhưng vẫn còn GiB.** `df -h` báo còn 20 GiB, nhưng ứng dụng không tạo file mới và `df -i` báo inode cạn. Loại workload nào có thể gây ra và hướng điều tra là gì?

**Bài 10 – Disk Desktop.** Docker CLI sau khi prune báo nhiều dung lượng reclaimable đã giảm, nhưng file disk image của Docker Desktop trên máy host không thu nhỏ tương ứng. Vì sao chưa chắc prune thất bại?

**Bài 11 – Bảo mật.** Một team muốn tắt toàn bộ log để giảm disk, đồng thời dùng `docker volume prune` mỗi đêm. Hãy chỉ ra các rủi ro vận hành và đề xuất phương án an toàn hơn.

### Đáp án định hướng

1. Không nên kỳ vọng. `SizeRw` phản ánh lớp ghi (khoảng 100 MiB cộng overhead/metadata), không cộng named volume và log driver như một tổng toàn diện.
2. Overlay-style CoW có thể copy-up file lower layer; xóa file ở góc nhìn container thường tạo whiteout, không xóa bytes image layer.
3. Named volume `db-data` vẫn còn; cache trong writable layer bị mất nếu không sao lưu trước. Tốt nhất phân loại dữ liệu nào cần bền vững và mount riêng từ đầu.
4. Dùng `local` hoặc `json-file` có `max-size/max-file`, recreate container theo kế hoạch, central logging và cảnh báo disk/retention; không tự truncate file đang được driver quản lý.
5. `logging` chỉ điều khiển stdout/stderr streams của driver; cần cấu hình app log rotation, collector hoặc chuyển log sang stdout theo yêu cầu.
6. Named volumes, bind mounts, Docker logging driver, BuildKit cache, images, containerd store, file host ngoài Docker, inode và filesystem của Docker Desktop VM.
7. `--memory` giới hạn RAM, `--storage-opt` nếu hỗ trợ chỉ nhắm writable layer; volume cần quota/backend/chính sách ứng dụng riêng.
8. `down` thường giữ named volumes; `down -v` có thể xóa volume và dữ liệu. Chỉ xóa khi đã có xác nhận, backup và kế hoạch đúng.
9. Tập file nhỏ/log shards/cache entries với số lượng rất lớn; kiểm tra inode theo filesystem và đường dẫn trước khi xóa có chọn lọc.
10. Dung lượng được giải phóng logic trong VM khác với việc thu hồi disk-image blocks trên host; phải xét cơ chế compaction/reclaim của Desktop.
11. Tắt log gây mất khả năng điều tra, prune volume có thể phá database/backup. Dùng retention/rotation, central logging, quota, monitoring và dọn theo danh sách đối tượng được phê duyệt.

## Tài liệu tham khảo

- [Docker Docs – Storage overview](https://docs.docker.com/engine/storage/): image layers, writable layer và lựa chọn volume/bind/tmpfs.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời và quản lý dữ liệu bền vững.
- [Docker Docs – Configure logging drivers](https://docs.docker.com/engine/logging/configure/): driver mặc định, `local`, `json-file` và log options.
- [Docker Docs – JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): `max-size`, `max-file` và rotation.
- [Docker CLI – docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê Docker disk usage.
- [Docker CLI – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): quan sát mount, log và các giá trị size khi được hỗ trợ.

## Kết luận

**Container không có một “kích thước đĩa” duy nhất.** Image layers được chia sẻ; writable layer ghi thay đổi riêng của container; volume/bind mount giữ dữ liệu ngoài lớp ghi; stdout/stderr logs do driver xử lý; BuildKit cache có vòng đời riêng. Một thay đổi nhỏ vào file image có thể gây copy-up, trong khi một database volume hoặc log file có thể làm đầy ổ mà `docker ps --size` vẫn hiển thị container nhỏ.

Để quản lý đúng, trước tiên **xác định đường dẫn ứng dụng đang ghi thực sự thuộc loại storage nào**, rồi chọn công cụ đo phù hợp: `docker inspect`, `docker system df -v`, `docker ps --size`, `docker volume inspect`, `docker logs` và `df/du` trên host tương ứng. Đặt rotation cho Docker logs, retention/quota cho dữ liệu nghiệp vụ, tránh ghi dữ liệu cần giữ vào writable layer và theo dõi cả dung lượng lẫn inode.

Khi giải phóng tài nguyên, hãy dọn đúng đối tượng đã được xác minh và giữ bản sao dữ liệu cần thiết. Sự tách bạch giữa **vòng đời container, dữ liệu và logging** là nền tảng cho một Docker host hoạt động ổn định, dễ tối ưu và an toàn khi triển khai/vận hành lâu dài.
