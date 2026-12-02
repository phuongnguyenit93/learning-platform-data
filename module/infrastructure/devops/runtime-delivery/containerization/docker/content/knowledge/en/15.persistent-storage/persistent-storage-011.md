# Giới hạn của volume cục bộ khi chuyển sang máy chủ khác

## 1. Một volume bền vững có đi theo container sang host khác không?

**Không, nếu chỉ dùng Docker volume với driver `local` thông thường.** Named volume giúp dữ liệu tồn tại khi container bị dừng, xóa và tạo lại **trên Docker Engine đang quản lý volume đó**. Tính bền vững này không đồng nghĩa dữ liệu được sao chép, đồng bộ hay tự khôi phục khi chuyển workload sang một máy chủ khác.

Ví dụ, server A chạy PostgreSQL và gắn volume tên `orders-data` vào `/var/lib/postgresql/data`. Khi triển khai cùng image và cùng cấu hình trên server B, Docker Engine ở B có thể tạo một volume mới cũng mang tên `orders-data`. Nhưng đó là **một đối tượng lưu trữ khác**, thường rỗng hoặc được khởi tạo từ image, không chứa dữ liệu giao dịch của A.

```mermaid
flowchart LR
    subgraph A["Host A — Docker Engine A"]
      CA["Container app A"] --> VA["local volume: orders-data\nDữ liệu thật"]
    end
    subgraph B["Host B — Docker Engine B"]
      CB["Container app B"] --> VB["local volume: orders-data\nVolume khác, chưa có dữ liệu A"]
    end
    CA -. "Chuyển image/Compose" .-> CB
    VA -. "Không tự đồng bộ" .-> VB
```

Đây là khác biệt giữa **bền vững theo vòng đời container** và **di động/khả dụng giữa các máy chủ**:

- *Persistent*: xóa container không làm mất named volume nếu volume còn được giữ trên backend.
- *Portable*: dữ liệu có thể được chuyển sang hạ tầng khác thông qua cơ chế sao chép, backup/restore hoặc storage độc lập với host.
- *Highly available*: dịch vụ và dữ liệu có thể tiếp tục phục vụ khi node hỏng, dựa trên thiết kế failover, replication và consistency; **chỉ tạo volume không đáp ứng điều này**.

Bài học tập trung vào cách nhận diện giới hạn của volume cục bộ, chọn cách di chuyển an toàn, kiểm chứng dữ liệu sau chuyển và tránh những nhầm lẫn thường gây mất dữ liệu khi đổi server, dùng Docker Compose hoặc mở rộng nhiều node.

## 2. Driver `local` lưu trữ ở đâu và tồn tại trong phạm vi nào?

Docker Engine quản lý các volume thông qua **volume driver**. Trên một Linux host thông thường, driver mặc định là `local`, lưu dữ liệu trên filesystem mà Docker daemon sử dụng.

Tạo và kiểm tra volume:

```bash
docker volume create transfer-lab
docker volume inspect transfer-lab
```

Output minh họa:

```json
[
  {
    "CreatedAt": "2026-01-01T00:00:00Z",
    "Driver": "local",
    "Labels": null,
    "Mountpoint": "/var/lib/docker/volumes/transfer-lab/_data",
    "Name": "transfer-lab",
    "Options": null,
    "Scope": "local"
  }
]
```

Giá trị thời gian và `Mountpoint` chỉ để minh họa. Đường dẫn thực phụ thuộc Docker Engine, data root, rootless mode, hệ điều hành và backend. Với Docker Desktop, dữ liệu có thể nằm trong Linux VM, không phải một đường dẫn tương đương trên Windows/macOS. Với Docker context từ xa, `Mountpoint` thuộc **host của daemon từ xa**, không phải máy đang chạy terminal.

| Trường `docker volume inspect` | Ý nghĩa | Điều **không** nên suy ra |
|---|---|---|
| `Name` | Tên volume trong phạm vi Docker Engine | Tên giống nhau trên hai host là cùng dữ liệu |
| `Driver` | Driver quản lý volume, thường là `local` | Mọi volume có tên này đều dùng chung backend |
| `Mountpoint` | Vị trí daemon/driver báo cho volume | Có thể truy cập trực tiếp và an toàn từ laptop |
| `Scope` | Phạm vi do driver khai báo, thường `local` | Tự có backup, đồng bộ hoặc failover |
| `Options` | Tùy chọn dành riêng cho driver | Không có options tức dữ liệu an toàn trước mất ổ đĩa |
| `Labels` | Metadata quản lý | Metadata tạo phân quyền hoặc chính sách lưu trữ |

### 2.1. Ba loại “độc lập” cần phân biệt

1. **Độc lập với container:** volume không biến mất chỉ vì xóa container thông thường.
2. **Không độc lập với backend:** nếu ổ đĩa/VM/host lưu volume bị mất hoặc bị xóa, dữ liệu volume có thể mất.
3. **Không độc lập với Docker Engine:** volume được liệt kê và quản lý trong phạm vi daemon/driver; cùng một tên ở hai Engine không có nghĩa chúng tham chiếu cùng dataset.

Lệnh đọc giúp xác định đúng Engine trước khi thao tác:

```bash
docker context show
docker info --format 'Name={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect transfer-lab --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

Một trường hợp đặc biệt: driver `local` có thể được cấu hình mount một filesystem mạng thông qua các `--opt` thích hợp. Khi đó dữ liệu thực tế **có thể nằm trên backend dùng chung**. Tuy nhiên, việc dùng chữ `local` hoặc `Scope=local` không đủ để kết luận về vị trí dữ liệu: phải đọc options, cấu hình hạ tầng và khả năng mount lại từ node khác. Bài này mặc định là **local volume thông thường không cấu hình storage chia sẻ**.

## 3. Điều gì được chuyển cùng image, và điều gì không?

Giả sử trên A bạn build image rồi push lên registry:

```bash
docker build -t registry.example.com/team/app:1 .
docker push registry.example.com/team/app:1
```

Trên B, bạn pull cùng tham chiếu rồi tạo container:

```bash
docker pull registry.example.com/team/app:1
docker run --name app-b -v orders-data:/data registry.example.com/team/app:1
```

Đây là **ví dụ cú pháp**, không có registry/ứng dụng thực được cung cấp. Kể cả nếu A và B dùng chính xác một image digest, Docker Engine trên B vẫn không lấy dữ liệu từ volume cục bộ của A.

| Thành phần | Khi chuyển image hoặc dùng lại Compose trên B | Cách bảo toàn đúng |
|---|---|---|
| Dockerfile, source được đưa vào image | Có thể được tái tạo/phân phối qua quy trình build và registry | Ghim source, base image và build artifact |
| Filesystem layers của image | Được pull theo image manifest/digest | Registry, image archive, kiểm chứng digest |
| Metadata `CMD`, `ENTRYPOINT`, `ENV` trong image | Đi cùng image config | Kiểm tra `docker image inspect` |
| Lớp ghi của container đang chạy trên A | Không nằm trong image gốc | Chuyển state cần giữ vào volume/backup hoặc dịch vụ ngoài |
| Named volume `orders-data` trên A | **Không tự chuyển** sang Engine B | Backup/restore, replication hoặc storage dùng chung |
| Bind mount trên A như `/srv/orders` | Là đường dẫn host A, không tự xuất hiện trên B | Di chuyển thư mục và quyền, cấu hình lại đường dẫn |
| Docker network cục bộ | Được tạo/quản lý riêng trên từng Engine | Tạo lại từ hạ tầng/Compose/automation |
| Secrets, runtime env, quyền, port mappings | Không tự đầy đủ chỉ nhờ image | Provision riêng qua cấu hình và secret manager |

**Đặc biệt:** `docker save`/`docker load` di chuyển **image**, không phải dữ liệu named volume đã mount cho container. `docker commit` cũng không biến nội dung của volume mount thành một phần của image mới. Không dùng hai thao tác này để thay thế backup dữ liệu ứng dụng.

## 4. Cùng tên volume nhưng không phải cùng dữ liệu

Trên host A:

```bash
docker volume create app-data
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.20 sh -c 'echo host-A > /data/identity.txt'
```

Trên **host B độc lập**:

```bash
docker volume create app-data
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.20 sh -c 'echo host-B > /data/identity.txt'
```

Hai volume cùng tên `app-data` có thể mang nội dung khác nhau vì do hai Engine khác nhau quản lý. Khi quay lại A đọc `/data/identity.txt`, bạn sẽ thấy `host-A`; trên B là `host-B`, với giả định mỗi host dùng storage cục bộ riêng và không có quá trình sao chép nào.

**Không chạy hai nhóm lệnh trên cùng Docker Engine** nếu muốn chứng minh khác biệt liên host: làm vậy sẽ dùng chung volume. Hãy kiểm tra `docker context show` và `docker info` trên từng terminal trước khi kết luận.

```mermaid
flowchart TB
    A["Engine A: volume app-data"] --> DA["identity.txt = host-A"]
    B["Engine B: volume app-data"] --> DB["identity.txt = host-B"]
    A -. "Tên giống nhau ≠ storage dùng chung" .-> B
```

Thậm chí `docker volume inspect` của A và B đều có thể cho `Driver=local` và `Scope=local`. **Tên, driver và scope giống nhau không phải bằng chứng đồng nhất dữ liệu**.

## 5. Hậu quả khi di chuyển hoặc thay thế máy chủ

### 5.1. Nâng cấp dịch vụ sang host mới

Một ứng dụng đang ghi dữ liệu vào volume `customer-data` ở A. Người vận hành triển khai trên B bằng cùng Dockerfile/Compose nhưng không chuyển volume. Ứng dụng có thể khởi động thành công và thậm chí tự tạo schema rỗng, khiến người dùng tưởng dữ liệu đã biến mất. Dữ liệu có thể vẫn còn trên A, nhưng B không thấy.

Trong trường hợp này, **đừng cho B nhận lưu lượng ghi** trước khi xác minh đã có dữ liệu đúng và quy trình chuyển đổi hoàn tất.

### 5.2. Host hỏng hoặc ổ đĩa lỗi

Nếu volume `local` nằm trên ổ đĩa bị hỏng và không có bản sao bên ngoài, việc chạy container mới ở B không khôi phục dữ liệu. Cần backup, snapshot có thể khôi phục, replication hoặc kiến trúc stateful được thiết kế độc lập host.

### 5.3. Chuyển Docker context

`docker context use server-b` có thể khiến `docker volume ls` hiển thị danh sách khác; volume không bị “mất” do đổi context, mà bạn đang hỏi **daemon khác**. Khi đổi trở về A, volume cũ có thể vẫn tồn tại. Đọc kỹ context trước mọi lệnh `volume rm`/`prune`.

### 5.4. Deploy bằng Docker Compose trên server B

Compose có thể tạo named volume mới theo cấu hình, nhưng **không sao chép dataset từ Compose project trên server A**. Ngay cả khi dùng `volumes: ... name: app-data` để giữ tên ổn định, name chỉ giúp trỏ tới volume mang tên đó **trên Engine đang chạy Compose**.

## 6. Chiến lược di chuyển dữ liệu: chọn theo loại workload

Có ba nhóm phương án thường gặp:

| Phương án | Phù hợp với | Điểm cần kiểm soát |
|---|---|---|
| **Backup và restore** | App đơn giản, file uploads, migration có cửa sổ dừng ghi | Thời điểm chốt dữ liệu, checksum, quyền file, thử restore |
| **Replication / database-native migration** | Database, workload cần giảm downtime | Log sequence, trạng thái replica, cutover, tránh split-brain |
| **Shared/remote storage** | Workload được thiết kế sử dụng backend chung, host có thể thay thế | Kết nối storage, access mode, locking, latency, consistency, network, backup |

Với dữ liệu file bất biến hoặc có thể dừng ghi, backup/restore qua tar là cách dễ hiểu. Với **PostgreSQL, MySQL, Redis có persistence, message broker hoặc ứng dụng đang cập nhật nhiều file liên quan**, một bản sao tar trực tiếp trong khi dịch vụ đang hoạt động có thể **không nhất quán**. Khi đó ưu tiên cơ chế backup/replication/snapshot do ứng dụng và backend hỗ trợ.

Chọn phương án theo mục tiêu:

- **RPO (Recovery Point Objective):** có thể mất tối đa bao nhiêu dữ liệu khi chuyển hoặc khôi phục?
- **RTO (Recovery Time Objective):** có thể gián đoạn dịch vụ trong bao lâu?
- **Consistency:** bản sao có phản ánh một trạng thái giao dịch hợp lệ không?
- **Ownership & security:** UID/GID, quyền, ACL/xattrs, SELinux labels, khóa mã hóa và secret runtime có đúng không?
- **Validation & rollback:** kiểm chứng dữ liệu bằng gì, và quay về A bằng cách nào nếu B thất bại?

## 7. Thực hành: chuyển named volume từ host A sang host B

Thực hành này minh họa **sao lưu và khôi phục dữ liệu file đơn giản**, không phải quy trình backup nóng cho database. Chỉ dùng volume mới tên `transfer-lab` để tránh tác động dữ liệu thật.

Điều kiện:

- Có hai Docker Engine khác nhau (A và B), hoặc hai máy lab riêng biệt.
- Docker CLI truy cập đúng Engine; image `alpine:3.20` có thể pull nếu chưa có.
- Có cách **sao chép tệp sao lưu một cách an toàn** từ A sang B, chẳng hạn SCP/kho artifact nội bộ có checksum.
- Các lệnh minh họa dùng POSIX shell (Linux/macOS) với **Docker Engine cục bộ** và bind mount trỏ tới thư mục mà daemon truy cập được. Với Docker Desktop, Windows PowerShell hoặc daemon remote, phải điều chỉnh cách cung cấp đường dẫn.
- Không thao tác trên volume production; không chạy đồng thời hai ứng dụng cùng ghi vào dữ liệu thật.

### 7.1. Bước A1 — Tạo volume và dữ liệu mẫu trên host A

Tại terminal đang kết nối **Engine A**:

```bash
docker context show
docker info --format 'Engine={{.Name}} Architecture={{.Architecture}}'

docker volume create --label lab=volume-migration transfer-lab

docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data \
  alpine:3.20 \
  sh -c 'printf "record-001\nrecord-002\n" > /data/records.txt; cat /data/records.txt'
```

Kết quả dự kiến:

```text
record-001
record-002
```

Xác nhận từ A:

```bash
docker volume inspect transfer-lab \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 cat /data/records.txt
```

`--rm` xóa container helper sau khi kết thúc nhưng **không xóa named volume**.

### 7.2. Bước A2 — Chốt dữ liệu và tạo tệp backup

Với bài lab, bước ghi file đã kết thúc; không còn writer đang cập nhật volume. Trong production, cần chủ động **quiesce writes**, dùng backup ứng dụng hoặc tạo snapshot nhất quán trước khi sao lưu.

Tại host A, tạo thư mục backup riêng:

```bash
mkdir -p backup-out
```

Dùng container helper chỉ đọc nguồn volume và ghi archive vào bind mount:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/from,readonly \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup" \
  alpine:3.20 \
  tar -cf /backup/transfer-lab.tar -C /from .
```

Lệnh tạo `backup-out/transfer-lab.tar` trong thư mục host mà Docker daemon truy cập được. `tar -C /from .` ghi các tệp dưới volume; đây là **tar dữ liệu**, không phải Docker image archive. Đường dẫn bind source phải được kiểm tra trên hệ điều hành và Docker context thực tế.

Kiểm tra danh sách file và checksum **ở host A**:

```bash
tar -tf backup-out/transfer-lab.tar
sha256sum backup-out/transfer-lab.tar
```

Ghi lại SHA-256 bằng kênh đáng tin cậy. `sha256sum` phổ biến trên Linux; ở macOS có thể dùng `shasum -a 256`; PowerShell dùng `Get-FileHash`. Dữ liệu trong tar có thể nhạy cảm: áp dụng mã hóa, quyền đọc và chính sách retention tương ứng.

> Chỉ dùng tar với dữ liệu kiểm thử không có writer trong ví dụ. Một tar được tạo khi database đang ghi **không mặc nhiên có thể khôi phục nhất quán**.

### 7.3. Bước A3 → B1 — Chuyển bản sao, không chuyển tên volume

Chuyển **tệp** `transfer-lab.tar` từ A sang host B qua phương thức bảo mật đã được tổ chức cho phép, ví dụ SCP hoặc artifact store. Không chuyển một đường dẫn `/var/lib/docker/volumes/...` bằng thao tác copy thô trên daemon đang hoạt động.

Đặt bản sao ở `backup-out/transfer-lab.tar` trên B. Trước khi restore:

```bash
# Chạy trên host B sau khi đã nhận file.
tar -tf backup-out/transfer-lab.tar
sha256sum backup-out/transfer-lab.tar
docker context show
docker volume ls --filter name=transfer-lab
```

Hash trên B phải khớp hash đã ghi trên A. **Nếu B đã có volume cùng tên**, xác định owner và nội dung trước; không ghi đè hoặc xóa dữ liệu chỉ để hoàn thành bài lab. Chỉ tiếp tục khi đã chắc chắn volume chưa tồn tại và tên được phép dùng.

### 7.4. Bước B2 — Tạo volume mới trên B

Trên **Engine B**:

```bash
docker volume create --label lab=volume-migration transfer-lab
docker volume inspect transfer-lab \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'
```

Volume có tên giống A, nhưng hiện là **volume cục bộ mới của B**. Nó chưa có `records.txt`. Đây là thời điểm có thể chứng minh việc tên giống nhau **không có nghĩa đã chuyển dữ liệu**.

### 7.5. Bước B3 — Khôi phục dữ liệu vào volume B

Trên host B, giả định archive đã kiểm tra và volume trống:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/to \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup,readonly" \
  alpine:3.20 \
  tar -xf /backup/transfer-lab.tar -C /to
```

Container helper đọc archive và giải nén **vào named volume của Engine B**. Không cần tự chọc vào Docker data root; chỉ tương tác qua mount chính thức. Lệnh này ghi dữ liệu nên **chỉ dùng archive do mình tạo/tin cậy**, trên volume đã xác nhận được phép khôi phục và không chứa dữ liệu cần giữ.

Kiểm chứng:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'cat /data/records.txt; test "$(wc -l < /data/records.txt)" -eq 2'
```

Kết quả dự kiến:

```text
record-001
record-002
```

Phép kiểm tra số dòng xác nhận ví dụ lab. Với dữ liệu thực, phải kiểm tra **số lượng bản ghi, checksum, schema, trạng thái giao dịch, quyền và khả năng khởi động ứng dụng**, không chỉ xem file có tồn tại.

### 7.6. Bước B4 — Khởi động ứng dụng và kiểm chứng trước cutover

Sau khi restore, cần kiểm tra ứng dụng trên B khi chưa nhận lưu lượng ghi thực:

1. Gắn đúng volume vào **đường dẫn ứng dụng thật sự đọc/ghi**.
2. Chọn đúng image digest, phiên bản DB/schema, biến môi trường, secrets và chính sách mạng.
3. Chạy smoke test; kiểm tra log/healthcheck và dữ liệu kiểm thử.
4. Xác minh số lượng bản ghi/quyền tệp, backup có thể khôi phục và trạng thái đồng bộ cuối.
5. Chỉ chuyển DNS/load balancer/traffic sau khi xác nhận không còn writer trên A hoặc có cơ chế replication/cutover hợp lệ.

**Không bật cùng lúc hai bản ứng dụng cùng tiếp nhận ghi độc lập** lên hai bản copy dữ liệu nếu không có thiết kế đồng bộ/replication. Điều này có thể tạo *split-brain*: cả A và B đều có những bản ghi không có trong máy kia.

### 7.7. Dọn bài thực hành

Sau khi không còn cần lab và đã xác nhận nguồn/đích:

```bash
# Thực hiện RIÊNG trên từng Engine đã dùng cho lab.
docker volume inspect transfer-lab
docker ps -a --filter volume=transfer-lab

# Xóa CHỈ nếu chắc chắn dữ liệu lab không còn giá trị.
docker volume rm transfer-lab
```

Đừng xóa archive backup nếu còn cần dùng để kiểm chứng hoặc phục hồi. Lệnh `docker volume rm` **xóa dữ liệu** trong volume và không được đưa vào script dọn dẹp tự động trên môi trường có workload thực.

## 8. Rủi ro khi copy trực tiếp thư mục Mountpoint

Nhiều người thấy kết quả:

```bash
docker volume inspect transfer-lab --format '{{.Mountpoint}}'
```

rồi muốn chạy `cp -a` hoặc `rsync` trực tiếp từ `/var/lib/docker/volumes/.../_data` sang máy B. Cách này có những giới hạn:

- Đường dẫn chỉ thuộc Docker Engine/driver đó; Docker Desktop hoặc remote daemon có thể không cho host terminal truy cập.
- Thao tác trực tiếp vào vùng lưu trữ nội bộ Docker có thể xung đột với daemon, plugin hoặc container đang ghi.
- Copy khi application/database vẫn ghi dữ liệu không đảm bảo snapshot nhất quán.
- File ownership, ACL, xattrs, sparse files, symlinks, hard links, labels và filesystem semantics có thể khác nhau giữa hai host.
- Một volume với driver backend ngoài host có thể không thực sự lưu dữ liệu tại đường dẫn mà bạn nghĩ.

Nếu cần chuyển dữ liệu ở mức filesystem, ưu tiên **backup/restore thông qua mount chính thức**, snapshot backend có coordination hoặc công cụ hỗ trợ bởi storage provider. Với database, dùng cơ chế dump/backup/restore chuyên dụng hoặc replication được hỗ trợ.

Trong migration thực tế, tar của ví dụ **không bảo đảm giữ mọi loại metadata đặc biệt**. Hãy xác định rõ dữ liệu yêu cầu ACL/xattr/SELinux/ownership và dùng công cụ backup phù hợp. Nếu cần khôi phục trên host có user namespace mapping khác, phải chuẩn hóa UID/GID bằng quy trình được kiểm duyệt.

## 9. Docker Compose và giới hạn khi đổi host

Ví dụ Compose:

```yaml
services:
  notes:
    image: alpine:3.20
    command: ["sh", "-c", "ls -la /data; sleep 3600"]
    volumes:
      - notes_data:/data

volumes:
  notes_data:
    driver: local
```

Giả sử chạy `docker compose up -d` trên A và B với cùng một cấu hình. Compose thường tạo volume có tiền tố project name, chẳng hạn `tenproject_notes_data`, trong phạm vi **mỗi Engine**. Hai volume này không phải một dataset chung.

| Thao tác Compose | Hành vi liên quan volume |
|---|---|
| `docker compose up -d` trên A | Tạo/sử dụng volume của project trên Engine A |
| `docker compose down` trên A | Thông thường giữ named volume khai báo để dữ liệu tồn tại |
| `docker compose up -d` trên B | Tạo/sử dụng volume tương ứng **trên Engine B**, không tự chuyển dữ liệu A |
| `docker compose down --volumes` | Có thể xóa named volume do project quản lý; **nguy cơ mất dữ liệu** |
| `external: true` | Chỉ dùng volume tồn tại bên ngoài phạm vi tạo của Compose trên **Engine đang kết nối** |

Thậm chí cấu hình tên cố định:

```yaml
volumes:
  notes_data:
    name: production-notes-data
```

vẫn **không đồng bộ dữ liệu giữa host A và B**. `name:` chỉ đặt tên đối tượng volume cho Engine đích.

Với volume ngoài Compose:

```yaml
volumes:
  notes_data:
    external: true
    name: production-notes-data
```

Compose yêu cầu volume tên `production-notes-data` có sẵn trên Engine đang chọn; nó không tự kết nối tới volume mang tên tương tự trên server A. Muốn B thấy cùng dữ liệu, phải restore hoặc cấu hình một storage backend dùng chung thực sự.

## 10. Docker Swarm và hệ quả khi service được schedule lại

Trong môi trường nhiều Docker node, service có thể được chuyển/schedule sang node khác. Với driver `local` mặc định và không có storage backend chia sẻ, volume cùng tên ở node mới **không mang nội dung từ node cũ**.

```mermaid
flowchart TD
    S["Swarm service: app với volume orders-data"] --> N1["Task trên Node A"]
    N1 --> V1["local volume orders-data của A"]
    S -->|"Reschedule do node lỗi"| N2["Task trên Node B"]
    N2 --> V2["local volume orders-data của B"]
    V1 -. "Không tự replicate" .-> V2
```

Vì vậy không thể thiết kế high availability cho database bằng cách gắn volume `local` rồi kỳ vọng scheduler sẽ chuyển dữ liệu theo task. Những lựa chọn thường cần cân nhắc là:

- **Placement constraints:** giữ workload stateful ở node phù hợp, nhưng không giải quyết node failure hoặc backup.
- **Remote/shared volume driver:** cung cấp backend lưu trữ có thể mount lại trên node khác, kèm kiểm soát quyền và locking.
- **Database replication:** dữ liệu được ứng dụng/database sao chép giữa các node, có chính sách leader, quorum, failover.
- **Backup/restore:** đủ dùng với mục tiêu RPO/RTO cho phép có thời gian chuyển đổi.

Tính năng schedule container thuộc orchestrator; **tính nhất quán dữ liệu và khả năng chia sẻ storage thuộc tầng ứng dụng/storage**. Hai trách nhiệm này không được đánh đồng.

## 11. Khi nào cần volume driver hoặc storage dùng chung?

Một số bài toán cần tách dữ liệu khỏi host chạy container. Các hướng phổ biến:

| Giải pháp | Ví dụ nhu cầu | Điều phải xác minh |
|---|---|---|
| Volume plugin với backend mạng | Di chuyển workload giữa node nhưng dùng cùng vùng lưu | Driver tương thích, authentication, mount/unmount, access mode |
| NFS hoặc filesystem chia sẻ được cấu hình phù hợp | File phục vụ chung, dữ liệu ít writer hoặc có locking rõ ràng | Network, NFS locking, UID mapping, latency, lỗi khi mất kết nối |
| Block storage attach/detach | Một service stateful gắn disk sang node thay thế | Chế độ attach một/nhiều node, fencing, thời gian detach, filesystem integrity |
| Object storage (qua SDK/API) | File uploads, static assets, backup | Ứng dụng tương thích API/object semantics; không coi như POSIX volume |
| Database/service được quản lý | Dữ liệu giao dịch cần backup, replication, failover | SLA, consistency, replication lag, chi phí, bảo mật |

**Không có giải pháp nào được bảo đảm chỉ bằng việc đổi `--driver`.** Một số volume driver cần plugin, quyền truy cập mạng, cấu hình host và cơ chế quản trị riêng. Trong Docker, driver `local` cũng có thể được dùng cùng tùy chọn mount NFS; khi ấy việc chuyển node phụ thuộc cấu hình NFS của **mỗi node**, không phải phép đồng bộ tự động của Docker.

Hai host cùng mount một filesystem chia sẻ không đồng nghĩa **hai application instances được phép ghi đồng thời**. Hãy phân biệt:

- **Single-writer:** chỉ một node ứng dụng được ghi, có fencing/failover rõ ràng.
- **Multi-writer:** backend và ứng dụng cùng hỗ trợ concurrency, locking và consistency.
- **Read-only replicas:** nhiều container có thể đọc dữ liệu bất biến hoặc snapshot đã công bố.

Với database, việc dùng NFS chung cho hai instance ghi cùng một data directory thường không an toàn nếu database không hỗ trợ mô hình này. Nên sử dụng cơ chế replication của DB hoặc storage có semantics được vendor chứng nhận.

## 12. Tính nhất quán của database khi chuyển host

Di chuyển database không chỉ là “copy mọi file khi ứng dụng đang chạy”. Database có thể có dữ liệu trong memory, write-ahead log, checkpoint và nhiều file phải phản ánh **một thời điểm logic hợp lệ**.

Ví dụ các lựa chọn (phụ thuộc hệ quản trị và vận hành):

1. **Backup logic:** sử dụng công cụ dump/export có khả năng tạo bản sao nhất quán theo DB, restore vào B rồi kiểm chứng schema/record.
2. **Physical backup được DB hỗ trợ:** cơ chế backup vật lý với xử lý WAL/binlog/redo và recovery hợp lệ.
3. **Snapshot phối hợp:** quiesce/flush hoặc snapshot nhất quán theo tài liệu DB và storage backend.
4. **Replication và cutover:** cho B đồng bộ từ A, kiểm tra replication lag, tạm dừng ghi, chuyển leader và traffic khi điều kiện đạt.

Không có một lệnh `tar` hoặc `docker cp` chung nào đảm bảo backup nóng an toàn cho mọi database. Trước khi chuyển, hãy định nghĩa thời gian downtime tối đa, RPO/RTO, kế hoạch DNS/service endpoint, bí mật kết nối và rollback. Khả năng **khôi phục** quan trọng hơn một file backup tồn tại nhưng chưa từng restore thử.

## 13. Bảo mật, quyền và tính toàn vẹn khi migration

### 13.1. UID/GID và quyền truy cập

Dữ liệu có thể được tạo bởi UID/GID trên host A khác với user ứng dụng trên B. Ví dụ file trong volume thuộc UID 1001, còn container mới chạy với `USER 10001:10001`; ứng dụng có thể không ghi được dữ liệu.

Các lệnh kiểm tra an toàn:

```bash
docker run --rm \
  --mount type=volume,source=transfer-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'id; ls -ldn /data; ls -lan /data'
```

Đối chiếu `USER` trong image/Compose, user namespaces/rootless mode, permissions, SELinux labels và filesystem/backend. Khi cần điều chỉnh ownership, thực hiện với bản sao/backup và phạm vi chính xác; **không dùng `chmod -R 777`** hoặc thay quyền toàn volume một cách tùy tiện.

### 13.2. Bảo mật tệp sao lưu

- Archive có thể chứa mật khẩu, token hoặc thông tin cá nhân; bảo vệ theo mức nhạy cảm của dữ liệu gốc.
- Kiểm tra checksum để phát hiện lỗi truyền; nếu có nguy cơ attacker thay cả tệp và checksum, cần cơ chế **ký/xác thực nguồn** hoặc kho artifact đáng tin cậy.
- Không giải nén archive không đáng tin cậy vào volume quan trọng. Một archive độc hại có thể chứa đường dẫn hoặc metadata nguy hiểm; việc restore phải được giới hạn vào vùng đích và công cụ đáng tin.
- Hạn chế quyền người dùng, lưu vết thao tác, dùng truyền tải mã hóa và loại bỏ backup tạm theo retention policy.
- Đừng đưa dữ liệu volume vào image layer để “phát hành cho tiện”: điều này có thể làm lộ bí mật và tạo image chứa state cũ.

### 13.3. Hai hệ thống đồng thời và split-brain

Ngay sau khi restore B, A vẫn có thể nhận request mới. Nếu chuyển traffic không có cơ chế chốt ghi, hai tập dữ liệu sẽ lệch ngay. Quy trình thông thường cần một bước kiểm soát single-writer, drain traffic, chuyển kết nối hoặc database failover.

Nếu cutover thất bại sau khi B đã nhận các request ghi, **không đơn giản bật lại A** và giả định dữ liệu đầy đủ. Cần chiến lược đồng bộ ngược, xử lý giao dịch phát sinh và kiểm soát rollback theo ứng dụng.

## 14. Runbook chuyển host có thể kiểm toán

Một mẫu runbook ngắn gọn:

| Pha | Hành động | Bằng chứng cần lưu |
|---|---|---|
| **Khảo sát** | Xác định Docker Engine, volume names, driver/options, container mounts | `docker context show`, `docker volume inspect`, `docker inspect .Mounts` |
| **Định nghĩa mục tiêu** | RPO/RTO, nguồn sự thật, nơi chuyển, owner của dữ liệu | Kế hoạch cutover/rollback được review |
| **Chuẩn bị B** | Quyền storage, dung lượng, image digest, runtime config, network/secret | Kiểm tra capacity, IAM, readiness |
| **Chốt bản sao** | Dừng ghi hoặc dùng backup/replication nhất quán | Backup timestamp, LSN/log sequence nếu có, checksum |
| **Chuyển dữ liệu** | Truyền qua kênh an toàn, xác minh toàn vẹn | Hash, chữ ký/provenance nếu áp dụng |
| **Restore** | Gắn đúng volume vào đúng đường dẫn, phục hồi ownership/metadata cần thiết | File count, schema, permissions, log restore |
| **Kiểm thử B** | Test dữ liệu, health, đọc/ghi trong môi trường kiểm soát | Smoke test, integration test, số bản ghi và kiểm tra nghiệp vụ |
| **Cutover** | Dừng writer A, đồng bộ lần cuối, chuyển endpoint/traffic | Thời gian chuyển, trạng thái active writer |
| **Quan sát & rollback** | Theo dõi log, error rate, storage usage, backup và khả năng quay lại | Dashboard, sự kiện lỗi, kế hoạch phục hồi |

### 14.1. Một bộ lệnh đọc để lập bản kê trước migration

```bash
# Chạy trên từng Engine, ghi rõ host/context.
docker context show
docker info --format 'Name={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect transfer-lab
docker ps -a --filter volume=transfer-lab

# Khi đã biết container nào sử dụng volume:
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker image inspect TEN_IMAGE --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

Hai tên `TEN_CONTAINER` và `TEN_IMAGE` là placeholder cần thay bằng đối tượng thật. Không dùng lệnh `docker system prune` hay `docker volume prune` làm bước chuẩn bị migration: thao tác dọn tự động có thể xóa volume quan trọng chưa được container nào tham chiếu.

### 14.2. Tiêu chí hoàn tất migration

Chỉ coi việc chuyển host đã hoàn tất khi:

- Dữ liệu trên B tương ứng **mốc chốt cuối** đã thống nhất, không chỉ có một vài file mẫu.
- Ứng dụng trên B chạy đúng image/config/platform và thực hiện thao tác nghiệp vụ quan trọng.
- Quyền filesystem, secret, network, backup và lịch bảo trì đã được kiểm tra.
- Có cơ chế xác nhận **chỉ một hệ thống nhận ghi** theo thiết kế.
- Có điểm phục hồi và phương án xử lý khi lỗi phát sinh sau cutover.
- Đã xác nhận thời điểm được phép tắt A và thời điểm được phép xóa volume cũ theo retention policy.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Cùng Compose trên B nhưng database trống | Compose tạo volume local mới | Kiểm tra Docker Engine và volume thực; restore dữ liệu hoặc cấu hình backend dùng chung |
| `docker volume inspect` ở B không thấy volume A | Volume A thuộc Engine khác | Xem `docker context show`, `docker volume ls` của từng Engine |
| Hai volume có cùng tên nhưng chứa dữ liệu khác | Local volume theo từng host | Kiểm tra backend/options/identity, không suy ra theo tên |
| Đã `docker save`/`docker load` nhưng thiếu file dữ liệu | Save/load chỉ chuyển image, không chuyển mounted volume | Dùng backup/restore volume độc lập |
| Dữ liệu restore có file nhưng ứng dụng lỗi | Sai target mount, quyền, schema, dependency hoặc file không nhất quán | Kiểm tra `.Mounts`, UID/GID, logs và restore DB đúng cách |
| File biến mất sau khi tạo container mới | Ứng dụng ghi ngoài mount; dùng anonymous volume khác | Kiểm tra đường dẫn thực trong container và `docker inspect .Mounts` |
| Không thấy `/var/lib/docker/volumes` trên laptop | Docker Desktop/remote daemon lưu dữ liệu ở nơi khác | Thao tác qua mount helper hoặc API/storage backend |
| Backup tar vẫn tạo được nhưng DB không khởi động sau restore | Sao chép khi DB đang ghi, thiếu WAL/consistency | Sử dụng công cụ backup/recovery của DB; thử khôi phục định kỳ |
| Restore thành công nhưng `Permission denied` | UID/GID, ACL/xattr, security context hoặc filesystem khác | Kiểm tra quyền và mapping, sửa bằng quy trình có backup |
| Swarm reschedule service nhưng mất state | Task mới chạy trên node có volume local khác | Dùng storage/replication phù hợp, placement và failover có thiết kế |
| Hai host cùng ghi rồi dữ liệu khác nhau | Split-brain, không có replication/leader | Dừng writer thừa, đối soát dữ liệu và khôi phục theo quy trình DB |
| Volume `Scope=local` nhưng dữ liệu thực trên NFS | Driver local có tùy chọn mount backend mạng | Kiểm tra `Options` và cấu hình NFS của từng node |
| Container B không thấy file mới từ image | Volume mount che thư mục trong image, copy-up không cập nhật data cũ | Kiểm tra target, volume contents, migration file và versioning |
| Xóa volume trên A sau cutover, cần rollback | Xóa dữ liệu nguồn/backup quá sớm | Áp dụng retention, snapshot/backup và kiểm tra B trước khi giải phóng |
| Truyền archive xong nhưng checksum khác | File bị thay đổi/hỏng trong quá trình truyền | Không restore; chuyển lại qua kênh tin cậy và xác minh |

## 16. Bài tập tự kiểm tra

1. Vì sao named volume vẫn còn sau khi `docker rm` trên cùng host nhưng không tự xuất hiện trên host mới?
2. Hai Docker Engine cùng có volume `orders-data` và `Driver=local`. Chúng có chắc chứa cùng dữ liệu không?
3. `docker save` một image có giúp lưu nội dung database nằm trong mounted volume không?
4. Với Docker Desktop hoặc Docker context từ xa, vì sao không nên tự đọc/sửa `Mountpoint` bằng đường dẫn trên laptop?
5. `docker compose up -d` trên host B sẽ làm gì nếu project cần named volume chưa có ở B?
6. Khác biệt giữa `name: orders-data` và cấu hình backend shared storage thực sự là gì?
7. Khi nào dùng tar file backup là đủ, và khi nào cần backup/replication chuyên dụng của database?
8. Tại sao checksum của tar trên A/B khớp vẫn chưa chứng minh ứng dụng khôi phục đúng nghiệp vụ?
9. Nếu restore B xong nhưng A vẫn nhận request ghi, rủi ro quan trọng nhất là gì?
10. Swarm chuyển task stateful từ node A sang node B có tự sao chép volume local không?
11. Volume driver `local` có luôn lưu file trên ổ đĩa riêng của host không? Cần kiểm tra gì?
12. Nếu volume sau restore gặp `Permission denied`, cần kiểm tra những tầng quyền nào?
13. Vì sao không nên chạy `docker volume prune` trước khi migration dù volume được báo không dùng?
14. Một kế hoạch migration tốt cần ghi RPO/RTO, checksum, test, rollback và thời điểm dừng writer như thế nào?

### Gợi ý đối chiếu

- **Câu 1–3:** Named volume tách vòng đời container nhưng thuộc backend/Engine; cùng tên không tự đồng bộ; save/load chỉ xử lý image.
- **Câu 4–6:** Mountpoint thuộc daemon; Compose tạo volume cục bộ của B; name chỉ là tên, không tạo storage chia sẻ.
- **Câu 7–8:** Tar đủ cho file ổn định/đã chốt ghi; database cần consistency-aware backup. Hash chỉ xác minh bytes archive, chưa xác minh logic ứng dụng.
- **Câu 9–11:** Split-brain xảy ra khi hai writer độc lập; Swarm không replicate local volume; driver local có thể dùng backend mạng nếu cấu hình.
- **Câu 12–14:** Kiểm tra UID/GID, filesystem và security policy; không prune dữ liệu chưa phân loại; runbook cần mục tiêu phục hồi và bằng chứng restore/cutover.

**Kết luận:** Docker named volume với driver `local` là cơ chế **giữ dữ liệu qua vòng đời container trên một Docker Engine**, không phải một hệ thống lưu trữ phân tán. Khi chuyển sang host khác, phải chủ động sao lưu/khôi phục, dùng replication của ứng dụng hoặc kết nối tới backend lưu trữ phù hợp. Chỉ khi dữ liệu, quyền truy cập, tính nhất quán, phương án failover và rollback đều được kiểm chứng, việc chuyển container mới thực sự là một migration an toàn.
