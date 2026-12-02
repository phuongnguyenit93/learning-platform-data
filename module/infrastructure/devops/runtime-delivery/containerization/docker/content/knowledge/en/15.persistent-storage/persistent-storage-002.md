# Phân biệt named volume, anonymous volume, bind mount và tmpfs

Khi tạo container từ cùng một Docker image, ứng dụng có thể cần lưu database, đọc source code trên máy lập trình viên, ghi file tạm hoặc giữ dữ liệu sau khi container bị xóa rồi tạo lại. Những nhu cầu đó **không nên được giải quyết bằng cách ghi hết vào writable layer của container**: lớp ghi này gắn với vòng đời container và biến mất khi container bị xóa.

Docker cung cấp nhiều cơ chế mount, trong đó bốn kiểu rất dễ nhầm là **named volume**, **anonymous volume**, **bind mount** và **tmpfs**. Chúng đều có thể xuất hiện như một thư mục bình thường ở trong container, nhưng khác nhau về **nguồn dữ liệu**, **ai quản lý**, **khả năng tái sử dụng**, **thời điểm dữ liệu mất** và **rủi ro bảo mật**.

Bài thuộc chương **Dữ liệu bền vững** của module Docker. Mục tiêu là giúp người học lựa chọn cơ chế lưu trữ đúng khi dùng Docker Engine, Dockerfile, Compose và triển khai ứng dụng, đồng thời tránh lỗi mất dữ liệu khi recreate container hoặc dọn tài nguyên.

> **Môi trường bài tập:** Các ví dụ chính dùng Linux container `busybox:1.36` và Docker Engine hoặc Docker Desktop. Lệnh chuẩn bị file ở host viết cho Bash/Linux/macOS/WSL; người dùng PowerShell cần chuyển cách viết `$(pwd)`, `printf` và biến shell. Các bài thực hành chỉ tạo tên bắt đầu bằng `storage-lab-`.

## 1. Vì sao cần storage mount ngoài writable layer?

Image chứa các layer nội dung ban đầu. Mỗi container thường có **writable layer riêng** để ghi những thay đổi filesystem trong suốt vòng đời container. Dữ liệu chỉ nằm trong writable layer vẫn tồn tại khi **restart cùng container**, nhưng không còn khi container đó bị **xóa**. Một container mới tạo từ image cũ không tự thừa hưởng file của writable layer đã bị xóa.

Mount được gắn vào một đường dẫn bên trong container để ứng dụng sử dụng dữ liệu ở một nơi khác:

```mermaid
flowchart LR
    IMG["Image layers<br/>read-only"] --> CTR["Container filesystem"]
    WR["Writable layer<br/>theo vòng đời container"] --> CTR
    NV["Named volume<br/>Docker quản lý, có tên"] -->|"mount /data"| CTR
    AV["Anonymous volume<br/>Docker quản lý, tên ngẫu nhiên"] -->|"mount /scratch"| CTR
    BM["Bind mount<br/>đường dẫn trên Docker host"] -->|"mount /workspace"| CTR
    TMP["tmpfs<br/>bộ nhớ của host"] -->|"mount /run/cache"| CTR
```

**Cần phân biệt hai khái niệm:** *Persistence* là dữ liệu còn sau một sự kiện như stop/remove/recreate. *Backup và durability ở cấp hệ thống* là bảo vệ dữ liệu trước mất ổ đĩa, hỏng host, thao tác xóa nhầm, lỗi ứng dụng hoặc cần khôi phục tại thời điểm xác định. Một named volume có tính persistent **không tự động là backup, replication hay high availability**.

## 2. Bảng so sánh bốn loại mount

| Tiêu chí | Named volume | Anonymous volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| **Nguồn dữ liệu** | Volume do Docker quản lý, có tên được chọn | Volume do Docker quản lý, tên ngẫu nhiên | File hoặc thư mục cụ thể trên Docker daemon host | Filesystem tạm trên bộ nhớ của host |
| **Cách chỉ định** | `-v mydata:/data` | `-v /data` | `-v /host/path:/data` | `--tmpfs /run/cache` |
| **Có tên để tái sử dụng?** | Có, tên ổn định | Có tên ngẫu nhiên để tra cứu, **không tự gắn lại** | Dùng đường dẫn host | Không có volume name |
| **Qua stop/start cùng container** | Còn dữ liệu | Còn dữ liệu | Còn nếu dữ liệu host vẫn có | **Mất dữ liệu tmpfs sau stop** |
| **Qua xóa container** | Thường còn; có thể bị xóa bởi lệnh quản lý volume | Thường còn nếu không dùng cơ chế xóa anonymous volume | Còn trên host nếu không bị xóa riêng | **Mất** |
| **Qua recreate** | Dễ gắn lại theo cùng tên | Không tự nhận lại nếu không chỉ rõ ID/tên ngẫu nhiên | Gắn lại cùng đường dẫn host | Mỗi container nhận một tmpfs mới |
| **Thích hợp chia sẻ giữa container** | Có thể gắn cùng volume; phải kiểm soát truy cập/ghi đồng thời | Có thể nếu biết tên ngẫu nhiên, nhưng ít thuận tiện | Có thể nếu cùng host/path | Không dùng để chia sẻ tmpfs trực tiếp giữa các container |
| **Truy cập trực tiếp từ host** | Không phải giao diện quản lý khuyến nghị; dùng Docker/container hỗ trợ | Tương tự named volume | Thuận tiện vì host giữ nguồn | Không phải một đường dẫn dữ liệu persistent trên host |
| **Tình huống phù hợp** | Database, uploads, dữ liệu cần tái sử dụng | Dữ liệu tách writable layer nhưng không cần tên quản lý sẵn | Source code dev, config, artifact host | Cache tạm, file trung gian, dữ liệu không cần giữ |

**Một câu ghi nhớ:**

- **Named volume:** “Docker giữ dữ liệu và tôi biết tên để dùng lại”.
- **Anonymous volume:** “Docker giữ dữ liệu nhưng tự đặt tên; tôi phải chủ động tìm và quản lý nếu muốn dùng lại”.
- **Bind mount:** “Tôi chỉ thẳng đường dẫn có thật trên host cho container”.
- **tmpfs:** “Tôi muốn thư mục tạm trong bộ nhớ; dừng container là mất”.

## 3. Đọc cú pháp -v và --mount không bị nhầm

Hai kiểu CLI thông dụng là `-v` (viết tắt của `--volume`) và `--mount`. `--mount` thường dễ đọc hơn khi có nhiều tùy chọn vì nêu rõ `type`, `source` và `target`.

### 3.1. Ví dụ tương đương

```bash
# Named volume (Docker quản lý)
docker run --rm -v storage-lab-data:/data busybox:1.36 ls /data
docker run --rm --mount type=volume,source=storage-lab-data,target=/data \
  busybox:1.36 ls /data

# Anonymous volume (không chỉ định source)
docker run --rm -v /scratch busybox:1.36 ls /scratch
docker run --rm --mount type=volume,target=/scratch busybox:1.36 ls /scratch

# Bind mount (ví dụ với đường dẫn host có sẵn)
docker run --rm -v "$(pwd)/storage-lab-bind:/workspace" busybox:1.36 ls /workspace
docker run --rm --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace" \
  busybox:1.36 ls /workspace

# tmpfs (không có source)
docker run --rm --tmpfs /run/work:size=16m busybox:1.36 ls /run/work
docker run --rm --mount type=tmpfs,target=/run/work,tmpfs-size=16777216 \
  busybox:1.36 ls /run/work
```

**Các lệnh bind mount trên giả định** `./storage-lab-bind` đã tồn tại tại máy có Docker daemon phù hợp. Hãy tạo nó trước bằng `mkdir -p ./storage-lab-bind` trong Bash. Dấu hai chấm ở `-v` có thể ngăn cách **source : target : options**; nhưng `-v /scratch` chỉ có target nên tạo **anonymous volume**, không có nghĩa bind đường dẫn host `/scratch`.

### 3.2. So sánh cú pháp nhanh

| Kiểu | `-v` | `--mount` |
| --- | --- | --- |
| Named | `-v appdata:/var/lib/app` | `--mount type=volume,src=appdata,dst=/var/lib/app` |
| Anonymous | `-v /var/lib/app` | `--mount type=volume,dst=/var/lib/app` |
| Bind read-only | `-v /srv/config:/config:ro` | `--mount type=bind,src=/srv/config,dst=/config,readonly` |
| tmpfs | **Không phải volume bằng `-v`** | `--mount type=tmpfs,dst=/run/temp` hoặc `--tmpfs /run/temp` |

Chỗ dễ gây mất thời gian: `-v /srv/missing:/config` ở trường hợp bind thường **tự tạo thư mục source bị thiếu** trên Docker host (chứ không tự tạo một file cấu hình). Trong khi đó, `--mount type=bind,source=/srv/missing,target=/config` mặc định **báo lỗi nếu source không tồn tại**, trừ khi có tùy chọn tạo source như `bind-create-src` ở phiên bản hỗ trợ. Với file cấu hình, nên **tạo/kiểm tra đúng file trước** và ưu tiên cú pháp có kiểm tra nguồn, tránh vô tình mount một thư mục trống đè lên file cần đọc.

## 4. Named volume: dữ liệu có tên, dễ sử dụng lại

Named volume được quản lý thông qua Docker Engine và một tên ổn định do người sử dụng chọn. Docker có thể dùng driver `local` mặc định hoặc driver/plugin khác theo cấu hình. Mặc dù dữ liệu nằm trên storage của host/driver, cách tương tác được khuyến nghị là qua Docker CLI và container được cấp mount, **không sửa trực tiếp thư mục nội bộ của Docker**.

### 4.1. Thực hành: tạo, ghi, xóa container rồi đọc lại

```bash
# Tạo volume có tên thuộc phạm vi bài lab.
docker volume create storage-lab-named

# Container thứ nhất ghi file rồi tự xóa khi thoát.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data \
  busybox:1.36 sh -c 'printf "named-survives\n" > /data/proof.txt'

# Container thứ hai gắn LẠI chính volume đó và đọc file.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data \
  busybox:1.36 cat /data/proof.txt
```

Kết quả kỳ vọng:

```text
named-survives
```

Đây là bằng chứng quan trọng: container tạo file đã bị xóa nhờ `--rm`, nhưng **named volume không bị xóa bởi --rm**. Một container khác vẫn đọc được file vì đã gắn **cùng volume name**.

Xem metadata:

```bash
docker volume ls
docker volume inspect storage-lab-named
```

`docker volume inspect` thường cho biết `Name`, `Driver`, `Scope` và `Mountpoint`. Trên Docker Desktop, mountpoint có thể nằm trong Linux VM; trong Docker context từ xa, đây là dữ liệu do daemon/builder quản lý, không nhất thiết là thư mục trực tiếp truy cập được trên máy đang chạy CLI.

### 4.2. Trường hợp sử dụng

- Dữ liệu cơ sở dữ liệu hoặc hàng đợi có yêu cầu lưu giữa những lần recreate container.
- Dữ liệu người dùng tải lên, trạng thái ứng dụng hoặc artifact cần tiếp tục dùng sau deployment.
- Dữ liệu được một service khác truy cập theo chủ đích; cần cơ chế đồng bộ và quản lý quyền nếu có nhiều tiến trình cùng ghi.
- Quy trình backup/restore hoặc migration đã định nghĩa tên volume rõ ràng.

**Named volume không tự đồng bộ sang host khác.** Nếu chuyển container từ Docker host A sang Docker host B, cùng tên `storage-lab-named` không đảm bảo nó chứa cùng dữ liệu. Cần backup/restore, volume driver/storage dùng chung hoặc cơ chế sao chép phù hợp với kiến trúc triển khai.

## 5. Anonymous volume: có volume thật, nhưng tên do Docker sinh

Anonymous volume vẫn là một **Docker-managed volume**, không phải folder tạm nằm trong writable layer. Khác biệt là **người tạo không đặt source name**. Docker sinh một tên/ID ngẫu nhiên; volume vẫn có thể tồn tại sau khi container bị xóa nếu không sử dụng tùy chọn xóa volume tương ứng.

### 5.1. Thực hành: lưu tên ngẫu nhiên, xóa container và gắn lại

Chạy các lệnh dưới đây **trong cùng terminal Bash**, vì biến `ANON_NAME` được lưu trong shell hiện tại:

```bash
# Không dùng --rm ở container này: ta muốn quan sát volume sau khi xóa.
docker run -d --name storage-lab-anon \
  -v /scratch \
  busybox:1.36 sleep 3600

docker exec storage-lab-anon sh -c \
  'printf "anonymous-survives\n" > /scratch/proof.txt'

# Tìm tên volume đang gắn vào đúng target /scratch.
ANON_NAME="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  storage-lab-anon)"
printf 'Anonymous volume name: %s\n' "$ANON_NAME"

# Xóa container NHƯNG không dùng -v.
docker rm -f storage-lab-anon

# Chỉ định tường minh ID/tên volume cũ để gắn lại.
docker run --rm \
  --mount "type=volume,source=$ANON_NAME,target=/scratch" \
  busybox:1.36 cat /scratch/proof.txt
```

Kết quả kỳ vọng: `anonymous-survives`. Volume được quản lý bởi Docker vẫn tồn tại sau `docker rm -f` không có `-v`. Vì ta đã lưu tên ngẫu nhiên, có thể gắn lại nó theo tên như một volume thông thường.

Dọn riêng anonymous volume đã xác minh của bài lab:

```bash
docker volume rm "$ANON_NAME"
```

**Cảnh báo:** Không chạy `docker volume rm "$ANON_NAME"` khi biến rỗng hoặc chưa chắc đang chỉ đúng volume của bài lab. Xem `docker volume inspect "$ANON_NAME"` trước khi xóa trong môi trường dùng chung. Nếu anonymous volume đang được container khác sử dụng, Docker có thể từ chối xóa.

### 5.2. Sự khác biệt giữa --rm, docker rm và docker rm -v

| Hành động | Tác động lên anonymous volume |
| --- | --- |
| `docker stop CONTAINER` | Không xóa volume |
| `docker start CONTAINER` | Container cũ dùng tiếp volume đã gắn |
| `docker rm CONTAINER` | Mặc định không xóa anonymous volume |
| `docker rm -v CONTAINER` | Yêu cầu xóa anonymous volumes gắn với container khi có thể; không xóa named volumes chỉ vì dùng `-v` |
| `docker run --rm -v /scratch ...` | Khi container kết thúc và được tự xóa, anonymous volume **do container tạo** thường được xóa cùng |
| `docker volume rm VOLUME_NAME` | Xóa volume được chỉ định, khi không còn container sử dụng |

Vì mỗi lần `docker run -v /scratch` mới có thể tạo **một volume mới**, anonymous volume không thuận tiện cho dữ liệu bắt buộc phải nối tiếp qua các lần recreate. Nó có thể tích tụ thành volume không còn được sử dụng nếu thiếu quy trình dọn dẹp.

### 5.3. Dockerfile VOLUME và anonymous volume

Dockerfile có thể khai báo:

```dockerfile
FROM busybox:1.36
VOLUME ["/var/lib/app"]
CMD ["sleep", "3600"]
```

`VOLUME` là metadata về đường dẫn volume của image. Khi container được tạo và không có mount phù hợp ghi đè ở đường dẫn đó, Docker thường tạo **anonymous volume** cho đường dẫn `/var/lib/app`. **VOLUME không đặt tên volume theo tên ứng dụng** và cũng không thay thế khai báo named volume cụ thể khi triển khai.

Trong Compose hoặc `docker run`, nên gắn named volume được quản lý rõ nếu dữ liệu đó phải được dùng lại sau recreate. Với image của bên thứ ba, cần xem các đường dẫn VOLUME được khai báo để tránh anonymous volumes không ngờ tới.

## 6. Bind mount: dùng file/thư mục từ Docker host

Bind mount gắn **một đường dẫn host cụ thể** vào container. Nó thường phù hợp khi phát triển phần mềm (sửa code ở host và nhìn thấy trong container), đọc cấu hình do host quản lý, hoặc xuất file kết quả ra thư mục đã chọn.

**Khác với volume:** Docker không quản lý toàn bộ vòng đời của source path. Thư mục/file nằm trên host và còn sau khi container bị xóa **nếu bản thân file host không bị xóa**. Nếu di chuyển service sang máy khác, cần bảo đảm host mới có đường dẫn và dữ liệu tương ứng.

### 6.1. Thực hành: thay đổi qua lại host ↔ container

Trên Bash/Linux/macOS/WSL, chuẩn bị nguồn **chỉ trong thư mục lab**:

```bash
mkdir -p ./storage-lab-bind
printf 'written-by-host\n' > ./storage-lab-bind/proof.txt

# Container xem file host và tạo thêm file trên host qua bind mount.
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace" \
  busybox:1.36 sh -c \
  'cat /workspace/proof.txt; printf "written-by-container\n" > /workspace/from-container.txt'

# Kiểm tra từ host sau khi container đã bị xóa.
cat ./storage-lab-bind/from-container.txt
```

Kết quả kỳ vọng:

```text
written-by-host
written-by-container
```

Hai file nằm trong thư mục host `./storage-lab-bind`, nên không biến mất khi container demo bị xóa. Đây là **cùng dữ liệu được chia sẻ**, không phải bản copy một lần như `docker cp`.

### 6.2. Đọc file host ở chế độ read-only

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-bind,target=/workspace,readonly" \
  busybox:1.36 cat /workspace/proof.txt
```

Sử dụng `readonly`/`ro` khi ứng dụng không cần sửa cấu hình hoặc source. Chú ý `readonly` chỉ áp dụng cho mount trong container; người dùng/process khác trên host vẫn có thể sửa file theo quyền của họ.

### 6.3. Vấn đề remote daemon và Docker Desktop

**Bind mount được tạo trên máy chạy Docker daemon**, không phải một cơ chế tự upload file từ máy có CLI đến server remote. Khi Docker context trỏ tới Engine ở máy khác, đường dẫn `/srv/app` trong `--mount type=bind,source=/srv/app` nói về filesystem **của host chạy daemon**.

Docker Desktop có cơ chế chia sẻ filesystem giữa máy người dùng và Linux VM của daemon, giúp các đường dẫn host thường dùng hoạt động. Tuy nhiên, quyền chia sẻ, hiệu năng I/O và cú pháp path của Windows/PowerShell khác Bash; cần kiểm tra đúng đường dẫn ở môi trường đang sử dụng.

### 6.4. Rủi ro quyền và bảo mật

Bind mount mặc định có thể ghi. Nếu mount `/`, thư mục hệ thống, credential hoặc Docker socket từ host một cách bất cẩn, tiến trình trong container có thể đọc/sửa tài nguyên nhạy cảm theo các quyền được cấp. **Không mount nguyên cây filesystem host chỉ để xem một file**.

Khi ứng dụng cần đọc file cấu hình, ưu tiên mount đúng file hoặc thư mục ở chế độ read-only. Với Linux dùng SELinux, có thể cần thiết lập nhãn mount tương ứng như `:z`/`:Z` khi được phép và phù hợp với chính sách; không vô hiệu hóa cơ chế bảo vệ của host một cách tùy tiện.

## 7. tmpfs: dữ liệu tồn tại trong lúc container chạy

`tmpfs` là filesystem tạm dựa trên bộ nhớ được kernel Linux cung cấp. Docker gắn tmpfs vào một đường dẫn trong container, phù hợp dữ liệu **không cần tồn tại sau khi container dừng** như cache tạm, file trung gian hoặc một số secret tạm thời khi được cấp bởi cơ chế phù hợp.

Khác với named/anonymous volumes hay bind mount, tmpfs **không dùng một thư mục persistent trên host** để tiếp tục dùng qua vòng đời container; dữ liệu bị mất khi container stop. Với Docker, tmpfs được hỗ trợ cho Linux container và không phải một volume dùng chung giữa nhiều container.

### 7.1. Thực hành: dữ liệu mất sau stop/start

```bash
# Container chỉ chạy sleep, KHÔNG tự tạo lại file khi startup.
docker run -d --name storage-lab-tmpfs \
  --mount type=tmpfs,target=/run/work,tmpfs-size=16777216 \
  busybox:1.36 sleep 3600

docker exec storage-lab-tmpfs sh -c \
  'printf "temporary-data\n" > /run/work/proof.txt'
docker exec storage-lab-tmpfs cat /run/work/proof.txt

# Stop làm mất nội dung tmpfs.
docker stop storage-lab-tmpfs
docker start storage-lab-tmpfs

# Lúc này mount tmpfs mới không còn file trước đó.
docker exec storage-lab-tmpfs sh -c \
  'test ! -e /run/work/proof.txt && echo "tmpfs-cleared-after-stop"'

docker rm -f storage-lab-tmpfs
```

Kết quả mong đợi: trước stop có `temporary-data`, sau start có `tmpfs-cleared-after-stop`. Bài lab cố ý để chương trình chính chỉ chạy `sleep` và dùng `docker exec` ghi file, tránh tình huống lệnh startup tự tạo lại file khiến bạn tưởng dữ liệu tmpfs đã tồn tại.

### 7.2. tmpfs không có nghĩa “miễn phí bộ nhớ” hay “không bao giờ chạm đĩa”

- Bộ nhớ dùng bởi tmpfs được tính vào tài nguyên memory/cgroup của container trên Linux. Nếu đầy tmpfs hoặc vượt memory limit, ứng dụng có thể ghi thất bại, bị OOM hoặc ảnh hưởng workload khác.
- `tmpfs-size` đặt giới hạn dung lượng mount; nó **không cấp thêm RAM** ngoài giới hạn memory đã cấu hình.
- Kernel có thể ghi một phần dữ liệu tmpfs ra **swap** nếu cấu hình host cho phép. Vì thế đừng tuyên bố mọi byte của tmpfs chắc chắn không bao giờ xuất hiện trên storage vật lý.
- Dữ liệu tmpfs mất khi container stop, nhưng **không phải cơ chế xóa bí mật có chứng thực**. Với secret, cần giải pháp quản lý và cấp phát secret phù hợp, policy swap/memory và quyền truy cập.
- Tmpfs không được thiết kế để chia sẻ cùng một mount giữa nhiều container như named volume.

Nếu ứng dụng muốn file tạm chỉ tồn tại khi chạy, chọn tmpfs có giới hạn kích thước hợp lý. Với dữ liệu audit, database hoặc upload cần bảo toàn, **không dùng tmpfs làm nơi lưu duy nhất**.

## 8. Mount che dữ liệu sẵn có và cơ chế copy-up

Đây là một trong những nguyên nhân làm người học tưởng file “biến mất”.

Giả sử image đã có `/app/config/default.json`. Nếu gắn **bind mount hoặc volume đã có dữ liệu** lên `/app/config`, nội dung thư mục từ image thường **bị che** bởi mount. Nó không tự bị xóa khỏi image, nhưng tiến trình trong container nhìn thấy dữ liệu ở nguồn mount tại đường dẫn đó.

```mermaid
flowchart TD
    I["Image có /app/config/default.json"] --> M{"Mount vào /app/config"}
    M -->|"Bind mount / volume đã có nội dung"| H["File từ source mount che nội dung image"]
    M -->|"Empty volume, copy-up mặc định"| V["Docker copy dữ liệu image ở target vào volume mới"]
    M -->|"Empty volume với volume-nocopy"| E["Không copy, target nhìn như volume rỗng"]
    M -->|"tmpfs"| T["Target dùng filesystem tạm, che nội dung image"]
```

### 8.1. Named/anonymous volume mới có thể được khởi tạo từ image

Khi **volume rỗng** được mount vào một đường dẫn **đã có file trong image**, Docker mặc định có thể **copy các file đó từ image vào volume** để khởi tạo. Điều này áp dụng cho cả named và anonymous volume. Khi volume **không rỗng**, dữ liệu hiện có trong volume chiếm quyền hiển thị tại target.

Nếu không muốn hành vi copy-up, dùng `volume-nocopy`:

```bash
# Ví dụ cú pháp: không copy file sẵn có ở /etc trong image vào volume mới.
docker volume create storage-lab-nocopy
docker run --rm \
  --mount type=volume,source=storage-lab-nocopy,target=/etc,volume-nocopy \
  busybox:1.36 true
docker volume rm storage-lab-nocopy
```

**Lưu ý:** Ví dụ chỉ để minh họa tùy chọn; mount đè lên `/etc` có thể làm thiếu file cấu hình hệ thống đối với ứng dụng phức tạp. Trong thực tế, nên dùng target dữ liệu ứng dụng như `/var/lib/app` và kiểm soát nội dung từ image hoặc initializer.

Bind mount **không tự copy** file sẵn có trong image vào thư mục host. Vì vậy nếu bạn bind một thư mục host rỗng vào `/app/config` mà ứng dụng mong chờ `default.json` trong image, ứng dụng có thể báo “file not found”. Giải pháp đúng là cung cấp file ở host hoặc thiết kế đường dẫn mount phù hợp, không phải giả định Docker đã xóa dữ liệu image.

## 9. Vòng đời dữ liệu: restart, remove, recreate, prune

| Hành động | Writable layer | Named volume | Anonymous volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- | --- |
| `docker restart` cùng container | Còn | Còn | Còn | File host còn | **Mất dữ liệu tmpfs** vì có stop |
| `docker stop` rồi `start` | Còn | Còn | Còn | File host còn | **Mất** |
| `docker rm` mặc định | **Mất** | Còn | Thường còn | File host còn | Mất |
| Recreate từ image, gắn cùng source | Layer mới, không thừa hưởng layer cũ | **Còn** nếu mount lại đúng tên | Không tự nối volume cũ nếu không chỉ ID | **Còn** nếu host path vẫn giữ | Tmpfs mới rỗng |
| Xóa volume / xóa file host / dọn theo chính sách | Không liên quan | **Có thể mất** | **Có thể mất** | **Có thể mất** | Không có dữ liệu persistent |
| Mất Docker host/disk mà không có bản sao | Có nguy cơ mất | **Có nguy cơ mất** | **Có nguy cơ mất** | **Có nguy cơ mất** | Mất |

Đây là bảng theo **hành vi mặc định** của một Docker Engine thông thường, với cùng storage còn khỏe mạnh và không có ứng dụng chủ động xóa dữ liệu. Một container hoặc tiến trình có quyền ghi vẫn có thể xóa dữ liệu trong named volume và bind mount. Vì vậy “persistent” không đồng nghĩa “immutable”.

### 9.1. Các lệnh dọn dẹp có thể phá hủy dữ liệu

- `docker volume rm NAME` xóa volume được chỉ định nếu không còn bị sử dụng. Chỉ dùng khi đã xác nhận dữ liệu không cần.
- `docker rm -v CONTAINER` yêu cầu xóa các anonymous volumes gắn với container. Named volumes không bị xóa chỉ vì có tham số này.
- `docker volume prune` (và các tùy chọn theo phiên bản Docker) xóa những volume không còn được sử dụng theo phạm vi lệnh/filter; trên host chung phải **kiểm tra chính xác đối tượng sẽ bị ảnh hưởng**.
- `docker compose down` mặc định xóa container và mạng trong project, **không tự xóa named volumes** do project định nghĩa.
- `docker compose down -v` xóa **named volumes khai báo trong Compose** và anonymous volumes gắn với container project; external volumes không bị xóa theo cơ chế này.
- Xóa thư mục bind mount trên host hoặc xóa/định dạng ổ đĩa chứa nó là **thao tác host**, Docker không thể tự cứu dữ liệu.

**Trong production:** Không chạy lệnh `prune` hoặc `down -v` như bước “dọn dẹp thông thường” khi chưa đánh giá tên volume, backup, retention, rollback và chủ sở hữu dữ liệu.

## 10. Docker Compose: biểu diễn cả bốn kiểu

Giả sử dự án có `compose.yaml` và thư mục `./storage-lab-config` đã được tạo trước:

```yaml
services:
  demo:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      # Named volume: tồn tại và dùng lại qua tên (Compose quản lý).
      - app-data:/var/lib/app

      # Anonymous volume: Docker sinh tên khi container được tạo.
      - /scratch

      # Bind mount: thư mục host, chỉ đọc trong container.
      - ./storage-lab-config:/config:ro

    # tmpfs: dữ liệu tạm, mất khi service dừng.
    tmpfs:
      - /run/cache:size=16m

volumes:
  app-data:
```

Chuẩn bị và kiểm tra:

```bash
mkdir -p ./storage-lab-config
printf 'mode=demo\n' > ./storage-lab-config/app.conf

docker compose config
docker compose up -d
docker compose exec demo sh -c 'echo persisted > /var/lib/app/value.txt'
docker compose exec demo sh -c 'cat /config/app.conf; cat /var/lib/app/value.txt'

# Xem nguồn mount thực tế của service.
docker compose ps -q demo
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q demo)"
```

**Hành vi quan trọng:**

- `app-data` là **tên logic** trong Compose; tên volume thực tế thường có tiền tố tên project, ví dụ `myproject_app-data`. Xem `docker volume ls` / `docker volume inspect` để xác nhận.
- `- /scratch` là **anonymous volume**; sau `docker compose down` thường không bị xóa ngay, nhưng lần `up` kế tiếp **không tự gắn lại volume cũ** vì không có tên ổn định trong cấu hình.
- `./storage-lab-config` là **bind mount**; file ở host còn và chỉ đọc khi nhìn từ container.
- `/run/cache` là **tmpfs**, không phải thư mục lưu dữ liệu bền vững.

Kết thúc bài tập Compose bằng `docker compose down` trong đúng thư mục lab. **Không dùng `docker compose down -v` chỉ để dọn bình thường** khi còn cần dữ liệu. Đối với lab riêng có thể xóa named volume sau khi xác nhận tên thực tế và dữ liệu không còn cần; anonymous volumes cũng phải được thu dọn có chủ đích theo tên đã kiểm tra.

### 10.1. External named volume trong Compose

Khi nhiều Compose projects cần cùng một volume đã tạo từ trước, có thể khai báo:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - shared-data:/data

volumes:
  shared-data:
    external: true
    name: approved-shared-data
```

Đây là **ví dụ mẫu**, yêu cầu volume `approved-shared-data` tồn tại trước; Compose không tự tạo một external volume không tồn tại. Tên volume này không có tiền tố project như volume tự quản lý thông thường. Khi `docker compose down -v`, external volume vẫn được bảo vệ khỏi việc xóa bởi chính lệnh down của project, nhưng **không có nghĩa không ai có thể xóa nó** bằng các thao tác quản trị trực tiếp.

## 11. Backup và restore: volume không thay thế chính sách dữ liệu

Named volume thường phù hợp với dữ liệu bền vững, nhưng không tự chống xóa nhầm, lỗi phần cứng, corrupt filesystem, ransomware hoặc lỗi logic của ứng dụng. Cần xác định **RPO/RTO**, tần suất backup, vị trí lưu độc lập và bài kiểm tra restore.

Ví dụ backup **một volume test có file văn bản**, chỉ dùng để minh họa cơ chế; không dùng `tar` trực tiếp thay thế cơ chế backup nhất quán của cơ sở dữ liệu đang ghi:

```bash
mkdir -p ./storage-lab-backup

# Đọc named volume ở chế độ readonly và ghi archive ra thư mục host lab.
docker run --rm \
  --mount type=volume,source=storage-lab-named,target=/data,readonly \
  --mount "type=bind,source=$(pwd)/storage-lab-backup,target=/backup" \
  busybox:1.36 tar -czf /backup/named-backup.tar.gz -C /data .
```

Thử restore vào **một volume riêng** (không ghi đè dữ liệu gốc):

```bash
docker volume create storage-lab-restore
docker run --rm \
  --mount type=volume,source=storage-lab-restore,target=/data \
  --mount "type=bind,source=$(pwd)/storage-lab-backup,target=/backup,readonly" \
  busybox:1.36 tar -xzf /backup/named-backup.tar.gz -C /data

docker run --rm \
  --mount type=volume,source=storage-lab-restore,target=/data \
  busybox:1.36 cat /data/proof.txt
```

File `/data/proof.txt` từ bước named volume phải còn nguyên nội dung nếu bạn đã thực hiện mục 4 và chưa xóa volume nguồn. Nếu là PostgreSQL, MySQL hoặc hệ thống có nhiều tiến trình ghi, phải dùng backup logic/physical snapshot, lock/quiesce hoặc chiến lược được phần mềm hỗ trợ để bảo đảm **application-consistent backup**. Archive của một volume đang ghi liên tục có thể không thể khôi phục chính xác.

Sau khi xác nhận restore bài lab:

```bash
docker volume rm storage-lab-restore
docker volume rm storage-lab-named
```

Giữ file backup ở host để tự kiểm tra hoặc xóa **đúng thư mục `./storage-lab-backup` của bài tập** khi không còn cần; không xóa dữ liệu ngoài thư mục lab.

## 12. Bảo mật, quyền truy cập và giới hạn tài nguyên

### 12.1. Quyền UID/GID và filesystem

- Khi mount volume hoặc bind mount, quyền đọc/ghi phụ thuộc **UID/GID, mode/ACL, user namespace, SELinux/AppArmor và quyền ở filesystem nguồn**. Không thể suy rằng chạy `USER 10001` sẽ tự sở hữu mọi volume.
- Với named volume mới, việc khởi tạo dữ liệu từ image có thể ảnh hưởng owner/mode. Khi chạy bằng user không phải root, kiểm tra quyền trên target và dùng cơ chế init/chown thích hợp **trước khi vận hành**.
- Bind mount có thể ghi file ra host với UID/GID không trùng tài khoản người dùng; đây là nguyên nhân phổ biến gây `permission denied` trong local development.
- Đặt `readonly` cho mount chỉ cần đọc; không cấp đặc quyền root hoặc mount Docker socket chỉ để sửa một lỗi permission chưa được chẩn đoán.

### 12.2. Bảo vệ host và dữ liệu nhạy cảm

- Tránh bind các đường dẫn chứa SSH key, token, database file production hoặc thư mục cấu hình quan trọng nếu không thật sự cần.
- Với secret, ưu tiên hệ quản lý secret/Compose secrets phù hợp; chỉ dùng tmpfs khi yêu cầu lưu tạm đã được đánh giá, không coi nó là giải pháp tự động mã hóa hay không thể bị truy xuất.
- Khi nhiều container cùng mount một named volume ở chế độ ghi, **Docker không tự đồng bộ transaction**; cơ sở dữ liệu hoặc ứng dụng phải hỗ trợ cơ chế chia sẻ dữ liệu tương ứng.
- Dùng backup, phân quyền, mã hóa lưu trữ và chính sách retention ở cấp host/driver/storage khi dữ liệu có giá trị hoặc thuộc phạm vi tuân thủ.
- Với tmpfs, giới hạn dung lượng mount và memory container. Dữ liệu tmpfs có thể góp phần gây OOM nếu ứng dụng ghi vượt khả năng chịu tải.

### 12.3. Quan sát mount thực tế

```bash
docker inspect --format '{{json .Mounts}}' storage-lab-tmpfs
docker volume ls
docker volume inspect storage-lab-named
```

Những lệnh này là **mẫu xem thông tin**; chỉ có ý nghĩa khi container/volume ví dụ còn tồn tại. Trong `.Mounts`, xem `Type`, `Source`, `Destination`, `RW` và `Name` (với volume) để phân biệt mount thật, thay vì chỉ đọc đường dẫn ở trong container.

## 13. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| File có lúc chạy rồi mất sau khi `docker rm` | File chỉ nằm ở writable layer | Kiểm tra `docker inspect .Mounts`, dùng volume/bind nếu cần persist |
| Dữ liệu tmpfs mất sau restart | Hành vi đúng của tmpfs: mất khi stop | Dùng named volume/bind nếu cần lưu |
| Anonymous volume vẫn chiếm ổ đĩa sau xóa container | `docker rm` không mặc định xóa volume | Xác định volume không sử dụng rồi xóa có kiểm soát |
| Container mới không thấy dữ liệu anonymous cũ | Lần create mới gắn volume ngẫu nhiên khác | Lưu tên cũ hoặc chuyển sang named volume |
| `--mount type=bind` báo source path không tồn tại | File/thư mục source trên Docker daemon host chưa có | Tạo/kiểm tra đường dẫn thật ở host đúng, không nhầm với host của CLI |
| `-v /srv/config/app.conf:/app/config.json` làm đích thành thư mục | Source file `/srv/config/app.conf` chưa có và `-v` tự tạo directory trên host | Tạo file cấu hình thật trước, dùng `--mount type=bind` để fail sớm |
| Mount làm file sẵn có trong image “biến mất” | Mount che dữ liệu image ở target | Kiểm tra mount source; với empty volume xem copy-up/volume-nocopy |
| Named volume rỗng trên host khác | Cùng tên volume không đồng nghĩa cùng dữ liệu giữa host | Dùng backup/restore hoặc storage backend có chia sẻ/replication |
| `permission denied` ở mounted path | UID/GID/ACL/SELinux, mount read-only | Xem `docker inspect .Mounts`, owner, mode, security policy |
| Không ghi được tmpfs, container OOM | Vượt size hoặc memory limit | Giới hạn dung lượng, đo memory/cgroup, tránh lưu file quá lớn |
| `docker compose down -v` làm mất database | Lệnh được dùng với tùy chọn xóa volumes | Chỉ dùng khi được phép và backup đã kiểm tra; kiểm tra chính xác project |
| Backup tar đọc được nhưng database không restore được | Snapshot không nhất quán lúc DB đang ghi | Dùng công cụ backup của DB, transaction/checkpoint/quiesce phù hợp |
| Bind mount chạy trên máy A nhưng lỗi trên máy B | Host path/permission khác hoặc Docker context trỏ đến daemon khác | Kiểm tra source trên host chạy daemon, mapping và quyền |

## 14. Sơ đồ lựa chọn và câu hỏi tự đánh giá

```mermaid
flowchart TD
    Q["Bạn muốn lưu loại dữ liệu nào?"] --> A{"Có cần giữ sau khi container bị xóa?"}
    A -->|"Không"| B{"Dữ liệu cần nằm trên filesystem bộ nhớ tạm?"}
    B -->|"Có"| T["tmpfs<br/>giới hạn memory/size"]
    B -->|"Không"| W["Writable layer hoặc anonymous volume<br/>đánh giá vòng đời/dọn dẹp"]
    A -->|"Có"| C{"Host cần trực tiếp xem/sửa file theo path?"}
    C -->|"Có"| H["Bind mount<br/>kiểm soát path và quyền"]
    C -->|"Không"| V["Named volume<br/>gắn lại theo tên, có backup/restore"]
    V --> D["Xác minh backup, host failure và quyền truy cập"]
    H --> D
```

### Bài tập vận dụng

1. Tạo named volume `storage-lab-named`, ghi file bằng container A, xóa A, rồi đọc lại bằng container B. Giải thích vì sao dữ liệu còn.
2. Tạo anonymous volume bằng `-v /scratch`, xem tên thực qua `docker inspect`, xóa container **không có -v** và gắn lại theo ID/tên đã lưu.
3. Dùng bind mount chia sẻ thư mục `./storage-lab-bind`, xác nhận file tạo trong container hiện diện ở host; thử thêm tùy chọn `readonly`.
4. Dùng tmpfs ở `/run/work`, ghi file bằng `docker exec`, stop/start **cùng container** và xác minh file không còn.
5. Khai báo bốn loại trong một Compose project thử nghiệm; giải thích sự khác nhau giữa `docker compose down` và `docker compose down -v` đối với named/anonymous volumes.
6. Thử backup và restore **named volume test** sang volume mới; ghi chú vì sao cách tar đơn giản không tương đương backup nhất quán cho database đang hoạt động.

### Câu hỏi suy luận

1. Named volume và anonymous volume khác nhau chủ yếu ở dữ liệu lưu ở đâu, hay ở **cách đặt tên và sử dụng lại**?
2. Vì sao `-v /data` không phải bind mount của host path `/data`?
3. `docker run --rm` tác động ra sao đến anonymous volume mới và named volume đã chỉ định?
4. Vì sao ghi file vào writable layer rồi restart cùng container vẫn thấy file, nhưng recreate container mới lại mất?
5. Khi chạy Docker context remote, đường dẫn host của bind mount được tính từ máy nào?
6. Vì sao gắn bind mount rỗng vào thư mục có file trong image có thể làm ứng dụng báo thiếu config, còn empty volume có thể được Docker copy-up?
7. Named volume có cần backup không? Nếu host bị hỏng hoặc volume bị xóa nhầm, Docker có tự phục hồi dữ liệu không?
8. Vì sao không nên dùng tmpfs để lưu file upload hoặc transaction logs cần khôi phục?
9. `docker compose down -v` khác `docker compose down` như thế nào? External volumes có bị xóa bởi Compose down không?
10. Khi một container dùng `USER 10001` không ghi được volume, bạn cần kiểm tra những gì trước khi chuyển container sang root?

## Tài liệu tham khảo

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layer, volumes, bind mounts và tmpfs.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, copy-up, volume-nocopy, vòng đời và quản lý.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): path trên Docker daemon host, read-only, quyền và sự khác nhau giữa `-v` và `--mount`.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): dữ liệu tạm, memory limit, swap và tùy chọn size/mode.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `--volume`, `--tmpfs`, `--rm`.
- [Docker CLI — docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): xóa container và xử lý anonymous volumes bằng `-v`.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/): top-level named/external volumes và chia sẻ qua services.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `volumes`, `tmpfs` và mount configuration.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): mặc định giữ volume và tác động của `-v`.
