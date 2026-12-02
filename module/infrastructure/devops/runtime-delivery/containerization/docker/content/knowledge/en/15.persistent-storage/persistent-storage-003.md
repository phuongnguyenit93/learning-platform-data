# Tạo, liệt kê và kiểm tra volume bằng docker volume

## 1. Tại sao Docker cần volume?

Một container có **lớp filesystem ghi được** (*writable layer*) dành cho những thay đổi phát sinh khi chạy. Nếu xóa container, phần dữ liệu chỉ nằm trong lớp ghi này thông thường cũng bị xóa theo. Điều đó không phù hợp với cơ sở dữ liệu, file người dùng tải lên, dữ liệu xử lý cần khôi phục hoặc nội dung cần dùng lại khi nâng cấp phiên bản ứng dụng.

**Docker volume** là cơ chế lưu trữ do Docker Engine quản lý, cho phép gắn một vùng dữ liệu vào filesystem của container. Với **named volume**, dữ liệu có thể tiếp tục tồn tại khi container sử dụng nó bị dừng, xóa và tạo lại, miễn là volume không bị xóa và backend lưu trữ vẫn còn dữ liệu.

Ba lệnh nền tảng của bài:

- `docker volume create`: tạo volume với tên, driver và metadata/tùy chọn cần thiết.
- `docker volume ls`: liệt kê và lọc các volume mà Docker Engine hiện tại quản lý.
- `docker volume inspect`: xem cấu hình và metadata của một hoặc nhiều volume, đặc biệt là `Name`, `Driver`, `Mountpoint`, `Scope`, `Labels` và `Options`.

```mermaid
flowchart LR
    E["Docker Engine"] --> V["Named volume: lab-notes-data"]
    A["Container A: /data"] -->|"Đọc/ghi"| V
    A -->|"docker rm"| R["Container A đã bị xóa"]
    V -->|"Dữ liệu vẫn tồn tại"| B["Container B: /data"]
    E -.->|"docker volume create / ls / inspect"| V
```

**Điểm mấu chốt:** vòng đời của *named volume* độc lập với vòng đời của container sử dụng nó. Tuy nhiên, volume vẫn là dữ liệu có thể mất do thao tác xóa nhầm, hỏng ổ đĩa, lỗi ứng dụng hoặc sự cố host. **Volume không tự động là bản sao lưu (backup)**.

## 2. Phân biệt volume, bind mount và lớp ghi container

Trước khi tạo volume, hãy chọn đúng nơi lưu dữ liệu.

| Kiểu lưu trữ | Ai quản lý vị trí dữ liệu? | Vòng đời | Khi nên dùng |
|---|---|---|---|
| **Writable layer** của container | Docker runtime | Gắn với container; thường mất khi xóa container | File tạm, thay đổi không cần giữ |
| **Named volume** | Docker Engine và volume driver | Tách khỏi vòng đời container | Dữ liệu ứng dụng, dịch vụ stateful, nội dung cần tồn tại khi recreate |
| **Anonymous volume** | Docker Engine; tên được sinh tự động | Có thể còn sau khi xóa container, nhưng khó quản lý và có thể bị xóa bởi cờ dọn dẹp | Tình huống ứng dụng cần mount tạm hoặc image có `VOLUME` |
| **Bind mount** | Đường dẫn cụ thể trên host của Docker daemon | Theo file/thư mục host | Mã nguồn khi phát triển, cấu hình do host quản lý, tích hợp với đường dẫn ngoài Docker |
| **tmpfs mount** (Linux) | Bộ nhớ tạm của môi trường container | Không bền qua vòng đời container | Dữ liệu nhạy cảm/tạm thời không cần ghi xuống disk thông thường |

Ví dụ:

```bash
# Named volume: Docker quản lý nơi lưu.
docker run --rm --mount type=volume,source=lab-notes-data,target=/data alpine:3.20 ls /data

# Bind mount: chỉ dùng khi đường dẫn host phù hợp và đã được kiểm tra.
docker run --rm --mount type=bind,source=/srv/app-data,target=/data alpine:3.20 ls /data
```

Hai câu lệnh có thể đều làm thư mục `/data` xuất hiện trong container, nhưng **nguồn dữ liệu** khác nhau. Với bind mount, đường dẫn `/srv/app-data` thuộc máy chạy **Docker daemon** (có thể là host từ xa hoặc Linux VM của Docker Desktop), không mặc định là đường dẫn trên laptop đang gõ Docker CLI.

> Những lệnh với `lab-notes-data` ở bài này giả định volume đã được tạo ở phần thực hành. Đừng dùng tên volume/directory trùng với dữ liệu thật của tổ chức.

## 3. Cú pháp `docker volume create`

```text
docker volume create [OPTIONS] [VOLUME]
```

Tạo volume có tên:

```bash
docker volume create lab-notes-data
```

Khi thành công, Docker in tên volume. Thường dùng driver `local` nếu không chỉ định driver khác. Lệnh này **chỉ tạo volume**, không tạo container và không tự mount volume vào ứng dụng.

Những tùy chọn quan trọng:

| Tùy chọn | Ý nghĩa | Ví dụ |
|---|---|---|
| `--name` hoặc đối số cuối | Tên muốn quản lý | `docker volume create --name lab-notes-data` |
| `--driver` hoặc `-d` | Chọn volume driver | `docker volume create --driver local lab-notes-data` |
| `--label` | Gắn metadata key/value để quản lý, lọc | `--label project=learning` |
| `--opt` hoặc `-o` | Tùy chọn riêng của driver | `--opt key=value`, chỉ khi hiểu driver |
| `--help` | Xem cú pháp được Docker CLI hiện tại hỗ trợ | `docker volume create --help` |

Ví dụ tạo volume kèm labels trong môi trường lab:

```bash
docker volume create \
  --driver local \
  --label project=docker-learning \
  --label purpose=practice \
  lab-notes-data
```

**Lưu ý về trạng thái:** nếu đã tạo `lab-notes-data` ở lệnh đầu tiên, việc chạy lại `docker volume create` với cùng tên không nên được hiểu là đã cập nhật labels hoặc driver theo mong muốn. Hãy bắt đầu với một volume mới/kiểm tra `docker volume inspect`. Thực hành bên dưới giả định bạn chọn **một trong hai lệnh tạo** và giữ nhất quán tên volume.

### 3.1. Named volume và anonymous volume

Hai ví dụ tạo loại tham chiếu khác nhau:

```bash
# Named volume do bạn chỉ định và dễ nhận diện.
docker volume create lab-notes-data

# Ví dụ tạo anonymous volume khi chạy container:
docker run --rm --mount type=volume,target=/data alpine:3.20 \
  sh -c 'echo "temporary" > /data/example.txt'
```

Lệnh thứ hai không chỉ định `source`; Docker tạo volume với tên ngẫu nhiên. Với `docker run --rm`, những anonymous volume gắn vào container thông thường cũng được dọn khi container kết thúc. Một named volume như `lab-notes-data` **không bị xóa** chỉ vì container dùng nó có `--rm`.

Để lưu trữ cần quản lý dài hạn, đặt tên rõ ràng cho volume; tránh phụ thuộc vào tên sinh tự động hoặc suy đoán rằng anonymous volume sẽ luôn được giữ.

## 4. `docker volume ls`: liệt kê và tìm volume

Lệnh:

```bash
docker volume ls
```

Ví dụ kết quả minh họa (không phải output của máy đang chạy):

```text
DRIVER    VOLUME NAME
local     lab-notes-data
local     app-cache
local     6e7a...id...
```

`DRIVER` cho biết thành phần lưu trữ mà Docker dùng; `VOLUME NAME` là tên quản lý. Một tên dài ngẫu nhiên thường gợi ý anonymous volume, nhưng **không nên kết luận loại/vòng đời chỉ từ độ dài tên**.

### 4.1. Lọc theo driver và label

```bash
docker volume ls --filter driver=local
docker volume ls --filter label=project=docker-learning
docker volume ls --filter label=purpose=practice
```

Lọc theo label hữu ích khi một máy chạy nhiều project, CI job hoặc môi trường thử nghiệm. Label được cung cấp lúc tạo volume giúp người vận hành phân biệt dữ liệu nào thuộc hệ thống nào. Tuy nhiên, label là metadata do người tạo khai báo, **không phải quyền truy cập hay chính sách bảo mật**.

### 4.2. Tìm volume không được container tham chiếu

```bash
docker volume ls --filter dangling=true
docker volume ls --filter dangling=false
```

`dangling=true` dùng để tìm các volume Docker cho là **không được container nào tham chiếu** tại thời điểm kiểm tra. Volume “dangling” **không đồng nghĩa dữ liệu vô giá trị**: có thể là dữ liệu cần phục hồi, backup thủ công hoặc một volume chuẩn bị sử dụng sau. Không chạy xóa hàng loạt chỉ dựa trên bộ lọc này.

### 4.3. Xuất danh sách theo định dạng gọn

```bash
docker volume ls --format '{{.Name}}'
docker volume ls --format 'Volume={{.Name}} Driver={{.Driver}}'
docker volume ls --quiet
```

`--quiet` hay `-q` thường chỉ in tên volume để dùng trong shell/script. Tránh đưa đầu ra của `docker volume ls -q` trực tiếp cho một lệnh xóa hàng loạt nếu chưa có bước rà soát, đặc biệt trên máy dùng chung.

## 5. `docker volume inspect`: hiểu metadata của một volume

Cú pháp:

```text
docker volume inspect [OPTIONS] VOLUME [VOLUME...]
```

Ví dụ:

```bash
docker volume inspect lab-notes-data
```

Kết quả JSON **minh họa**:

```json
[
  {
    "CreatedAt": "2026-01-01T10:00:00Z",
    "Driver": "local",
    "Labels": {
      "project": "docker-learning",
      "purpose": "practice"
    },
    "Mountpoint": "/var/lib/docker/volumes/lab-notes-data/_data",
    "Name": "lab-notes-data",
    "Options": null,
    "Scope": "local"
  }
]
```

Ngày giờ, vị trí mount và cấu trúc hiển thị thực tế có thể khác tùy Docker Engine, driver, hệ điều hành và cấu hình daemon. Không lấy ví dụ trên để suy ra đường dẫn dữ liệu trên máy của bạn.

| Trường | Diễn giải | Lưu ý thực tế |
|---|---|---|
| `Name` | Tên volume trong Docker Engine | Là giá trị dùng trong `--mount source=...` |
| `Driver` | Volume driver quản lý volume | `local` phổ biến; driver khác có thể dùng backend/plugin khác |
| `Mountpoint` | Đường dẫn/vị trí mount mà daemon báo cáo | Có thể nằm trong VM hoặc host từ xa; **không nên tự sửa trực tiếp** |
| `CreatedAt` | Thời điểm volume được tạo theo metadata Docker | Không nói file bên trong mới/cũ đến đâu |
| `Labels` | Metadata quản lý của volume | Có thể là `null` hoặc object rỗng |
| `Options` | Tùy chọn đã truyền cho driver | Driver khác nhau có bộ options khác nhau |
| `Scope` | Phạm vi mà driver khai báo, ví dụ `local` | Không phải cam kết dữ liệu được sao chép sang các host |

### 5.1. Chỉ lấy trường cần quan sát

```bash
docker volume inspect lab-notes-data \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'

docker volume inspect lab-notes-data \
  --format 'Labels={{json .Labels}} Options={{json .Options}}'
```

`--format` dùng Go template. Cách này hữu ích cho báo cáo và automation vì không phải xử lý toàn bộ JSON bằng grep. Khi parsing cho máy, ưu tiên trường/định dạng có cấu trúc và kiểm soát trường có thể thiếu; không dựa vào format hiển thị bằng mắt.

### 5.2. Mountpoint không đồng nghĩa đường dẫn nên thao tác trực tiếp

Trên Docker Engine rootful Linux với driver `local` mặc định, `Mountpoint` thường có dạng đường dẫn nằm dưới vùng quản lý dữ liệu của Docker. Nhưng:

- Docker Desktop có thể đặt dữ liệu trong Linux VM, không lộ một đường dẫn tương đương trên Windows/macOS host.
- Docker daemon rootless, từ xa, hoặc cấu hình data root khác có thể có đường dẫn khác.
- Plugin volume driver có thể dùng backend từ xa, cơ chế mount và quản lý khác.

**Không dùng quyền root để tự chỉnh tệp trong thư mục lưu trữ nội bộ Docker** chỉ vì đã nhìn thấy `Mountpoint`. Để thao tác tệp, ưu tiên một container helper mount volume có kiểm soát. Việc sửa trực tiếp có thể gây lệch quyền, hỏng dữ liệu hoặc xung đột với ứng dụng đang ghi.

## 6. Thực hành: tạo, sử dụng, liệt kê, inspect và chứng minh dữ liệu bền vững

Thực hành chỉ dùng một image `alpine:3.20`, không cần viết Dockerfile. Cần Docker Engine đang chạy; image sẽ được tải nếu chưa có ở local. Các lệnh viết theo POSIX shell (Linux/macOS); khi dùng PowerShell có thể gộp lệnh Docker thành một dòng và điều chỉnh cách quoting.

### 6.1. Bước 1 — Tạo named volume có label

Chọn tên `lab-notes-data` **chỉ dành cho bài thực hành**, tránh trùng với volume thật:

```bash
docker volume create \
  --label project=docker-learning \
  --label purpose=practice \
  lab-notes-data
```

Kiểm tra:

```bash
docker volume ls --filter label=project=docker-learning
docker volume inspect lab-notes-data
```

Dự kiến volume có tên `lab-notes-data` và driver `local`. Lúc này volume đã có trên Docker Engine nhưng **chưa nhất thiết có tệp dữ liệu ứng dụng**.

### 6.2. Bước 2 — Gắn volume vào container ghi tệp

```bash
docker run --name lab-notes-writer \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 \
  sh -c 'printf "Ghi lan dau\n" > /data/notes.txt; cat /data/notes.txt'
```

Phân tích:

1. `--mount type=volume` xác định kiểu mount là Docker volume.
2. `source=lab-notes-data` là tên volume đã tạo.
3. `target=/data` là đường dẫn mount **bên trong container**.
4. Lệnh shell ghi file `/data/notes.txt` lên volume, thay vì chỉ ghi vào writable layer của container.
5. Container dừng sau khi shell hoàn thành, nhưng không bị xóa tự động vì lệnh này **không dùng `--rm`**.

Đọc stdout nếu cần:

```bash
docker logs lab-notes-writer
docker ps -a --filter name=lab-notes-writer
```

Kết quả dự kiến có dòng `Ghi lan dau` và container ở trạng thái đã kết thúc.

### 6.3. Bước 3 — Đối chiếu mount của container với volume

`docker volume inspect` nói về volume; `docker container inspect` cho biết volume được gắn vào **container nào, ở đâu**:

```bash
docker volume inspect lab-notes-data \
  --format 'Volume={{.Name}} Driver={{.Driver}}'

docker inspect lab-notes-writer \
  --format '{{json .Mounts}}'
```

Trong `.Mounts` của container, tìm các trường như:

```json
{
  "Type": "volume",
  "Name": "lab-notes-data",
  "Source": "MOUNTPOINT_DO_DOCKER_QUAN_LY",
  "Destination": "/data",
  "Driver": "local",
  "RW": true
}
```

Đây là một **phần tử mẫu** của mảng `Mounts`, không phải toàn bộ output. `Source` là đường dẫn/backend daemon báo cáo; `Destination` là nơi ứng dụng nhìn thấy dữ liệu trong container. `RW=true` nghĩa là mount cho phép đọc/ghi ở cấp mount, nhưng thao tác thực tế còn phụ thuộc quyền Unix, SELinux/AppArmor và các kiểm soát khác.

### 6.4. Bước 4 — Xóa container, giữ volume

```bash
docker rm lab-notes-writer
docker volume ls --filter name=lab-notes-data
docker volume inspect lab-notes-data --format '{{.Name}}'
```

`docker rm` ở đây xóa **container đã dừng**, không xóa named volume. Điều này chứng minh chúng có vòng đời riêng. Nếu container đang chạy, phải dừng nó trước khi xóa theo cách thông thường; không dùng `docker rm -f` trên ứng dụng có dữ liệu thật chỉ để làm thí nghiệm.

### 6.5. Bước 5 — Container mới đọc lại dữ liệu cũ

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data,readonly \
  alpine:3.20 \
  cat /data/notes.txt
```

Kết quả dự kiến:

```text
Ghi lan dau
```

Container mới đọc được file vì volume vẫn tồn tại sau khi container cũ đã bị xóa. `readonly` giúp tránh thay đổi dữ liệu ngoài ý muốn trong bước kiểm chứng. Container helper dùng `--rm` tự xóa khi kết thúc; named volume vẫn giữ nguyên.

Thử thêm một dòng bằng container khác:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 \
  sh -c 'printf "Ghi lan hai\n" >> /data/notes.txt; cat /data/notes.txt'
```

Nội dung sau đó dự kiến có hai dòng. Đây là **hai lần tạo container khác nhau**, không phải hai lần build image; mọi thao tác đều dùng cùng named volume.

### 6.6. Bước 6 — Dọn đúng dữ liệu thử nghiệm

Khi chắc chắn không còn cần file `notes.txt`:

```bash
docker volume inspect lab-notes-data
docker volume rm lab-notes-data
```

Lệnh `docker volume rm` xóa **volume và dữ liệu do driver quản lý**; đây là hành động có khả năng mất dữ liệu không thể hoàn tác. Chỉ thực hiện với volume thử nghiệm được nhận diện đúng. Nếu Docker báo volume đang được sử dụng, hãy kiểm tra container nào đang tham chiếu tới nó, **kể cả container đã dừng**, thay vì ép xóa.

Nếu muốn giữ kết quả lab để học tiếp, **không chạy lệnh `docker volume rm`** và chỉ đọc metadata qua `inspect`.

## 7. `--mount` và `-v`: hai cách gắn volume vào container

Docker hỗ trợ hai cú pháp thông dụng:

```bash
# Dạng tường minh, dễ đọc và ít nhầm với bind mount.
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 ls -la /data

# Dạng ngắn.
docker run --rm \
  -v lab-notes-data:/data \
  alpine:3.20 ls -la /data
```

Với tên `lab-notes-data`, hai ví dụ cùng gắn named volume vào `/data`. Với `-v`, phần trước dấu `:` là nguồn, sau là đường dẫn trong container; nếu nguồn là một **đường dẫn tuyệt đối trên host** thì đó lại có thể là bind mount. `--mount type=volume` rõ ý định hơn cho hướng dẫn và automation.

### 7.1. Quyền chỉ đọc

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data,readonly \
  alpine:3.20 cat /data/notes.txt
```

Lệnh này giả định volume đã có và chứa file bài thực hành. Có thể viết ngắn với `-v lab-notes-data:/data:ro`. **Read-only mount** chặn ghi qua mount của container đó, nhưng không ngăn một container khác đang có mount ghi, hoặc thao tác từ phía backend volume. Nó không biến volume thành immutable storage.

### 7.2. Tránh nhầm đường dẫn nguồn

```bash
# Đây là VOLUME có tên mydata.
docker run --rm -v mydata:/data alpine:3.20 ls /data

# Đây thường là BIND MOUNT của đường dẫn tuyệt đối trên host Linux.
docker run --rm -v /srv/mydata:/data alpine:3.20 ls /data
```

Với Windows/macOS Docker Desktop hoặc remote daemon, cú pháp và cơ chế chia sẻ đường dẫn host có thể khác. Không suy đoán volume từ một chuỗi `-v` mà không kiểm tra `docker inspect CONTAINER --format '{{json .Mounts}}'`.

## 8. Điều gì xảy ra nếu mount volume lên thư mục đã có dữ liệu trong image?

Đây là một hành vi quan trọng khi vận hành database và ứng dụng có sẵn dữ liệu mặc định.

Giả sử image có file `/app/default.txt`. Khi mount **một volume rỗng** vào `/app`, Docker thường **sao chép nội dung đã tồn tại ở thư mục đích trong image vào volume** trước khi ứng dụng bắt đầu (cơ chế populate/copy-up của Docker volume), trừ khi cấu hình không sao chép.

```mermaid
flowchart TD
    I["Image: /app/default.txt"] --> M["Mount volume rỗng lên /app"]
    V["Volume rỗng"] --> M
    M --> C["Docker copy nội dung có sẵn vào volume"]
    C --> R["Container nhìn thấy /app/default.txt trên volume"]
    N["Volume đã có dữ liệu"] --> H["Mount lên /app"]
    H --> O["Nội dung image ở /app bị che bởi volume"]
```

Lưu ý:

- Nếu volume **đã có dữ liệu**, nội dung trong image ở đường dẫn mount bị che khi container chạy; không nên mong image mới tự cập nhật mọi file trong volume.
- Nếu bạn dùng **bind mount**, dữ liệu trong image ở đích mount cũng bị che, nhưng không có cơ chế tự động sao chép nội dung image vào đường dẫn host giống named volume rỗng.
- Với `--mount type=volume,...,volume-nocopy`, Docker bỏ qua bước sao chép nội dung image vào volume rỗng.

Ví dụ cú pháp:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/app,volume-nocopy \
  alpine:3.20 ls -la /app
```

Hành vi tùy vào trạng thái thực của volume và nội dung đường dẫn đích; ví dụ trên chỉ minh họa option, không phải cách kiểm chứng copy-up với Alpine vì `/app` không nhất thiết có dữ liệu mặc định.

**Sai lầm phổ biến:** nâng image ứng dụng mới nhưng vẫn mount volume chứa phiên bản file cấu hình cũ lên đúng đường dẫn; ứng dụng tiếp tục đọc bản cũ dù Dockerfile đã thay. Cần thiết kế migration/versioning cho dữ liệu bền vững, không trông chờ mount tự thay thế toàn bộ nội dung.

## 9. Volume driver, scope và giới hạn theo host

Driver `local` mặc định quản lý dữ liệu thông qua Docker Engine trên host. Một named volume được tạo trên Engine A **không tự xuất hiện trên Engine B** chỉ vì cùng tên. Docker context khác có thể kết nối đến host khác, nơi `docker volume ls` trả danh sách riêng.

```bash
docker context show
docker info --format 'Name={{.Name}} DockerRootDir={{.DockerRootDir}}'
docker volume inspect lab-notes-data \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

Kiểm tra `DockerRootDir` giúp nhận biết Engine đang dùng vùng lưu trữ nào, nhưng không nên dùng nó như đường dẫn sao lưu mọi volume. Docker Desktop, rootless mode hoặc plugin có thể có cơ chế lưu khác.

Docker còn hỗ trợ **volume plugins/drivers** với backend ngoài host như lưu trữ mạng hoặc storage service do tổ chức quản lý. Khi sử dụng driver này:

- Các tùy chọn `--driver`, `--opt` có ý nghĩa **theo tài liệu và phiên bản driver cụ thể**, không phải bộ tham số chung.
- Quyền truy cập dữ liệu, khả năng chia sẻ giữa host, snapshot, consistency và độ sẵn sàng phụ thuộc backend, không mặc nhiên do Docker đảm bảo.
- Không được suy ra volume có `Scope=global` thì mọi ứng dụng có thể truy cập đồng thời an toàn. Cần hiểu semantics của ứng dụng, filesystem và driver.

**Dữ liệu bền vững không đồng nghĩa dữ liệu dùng chung an toàn:** hai container cùng mount một volume ở chế độ ghi có thể cùng sửa một file và gây race condition hoặc corruption. Database cần cơ chế điều phối/quản lý truy cập dữ liệu phù hợp; không nên tự gắn cùng một data directory cho nhiều instance ghi đồng thời nếu phần mềm không hỗ trợ.

## 10. Dùng named volume trong Docker Compose

Compose cho phép khai báo named volume ở cấp dự án:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do date -u >> /data/heartbeat.log; sleep 30; done"]
    volumes:
      - app_data:/data

volumes:
  app_data:
    labels:
      purpose: "practice"
```

Khi chạy:

```bash
docker compose up -d
docker compose ps
docker volume ls
```

Compose thường đặt tên thực của volume có tiền tố **project name** (ví dụ `tenproject_app_data`), trừ khi bạn cấu hình tên tường minh. Vì vậy khi chạy `docker volume inspect`, phải sử dụng tên thật mà Compose đã tạo, không mặc định là `app_data`.

Một số điểm quan trọng:

- `docker compose down` thông thường dừng/xóa các container/network Compose quản lý nhưng **giữ named volume khai báo** để dữ liệu tiếp tục tồn tại ở lần `up` sau.
- `docker compose down --volumes` hoặc `-v` có thể xóa named volumes được khai báo cùng anonymous volumes liên quan; **không chạy khi chưa có backup và xác định phạm vi**.
- Volume khai báo `external: true` được quản lý ngoài project Compose; thường phải tồn tại trước và Compose không xóa nó như volume project thông thường.
- Không dùng `docker compose down` trên một môi trường production đang phục vụ người dùng chỉ để kiểm chứng lý thuyết.

Ví dụ muốn dùng một volume có tên cố định do vận hành quản lý:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "cat /data/notes.txt"]
    volumes:
      - existing_data:/data:ro

volumes:
  existing_data:
    external: true
    name: lab-notes-data
```

Trong ví dụ thứ hai, `lab-notes-data` phải được tạo sẵn trên Docker Engine và có `notes.txt` nếu ứng dụng muốn đọc file đó. Compose không tự coi `existing_data` là đường dẫn host.

## 11. Dọn dẹp an toàn với `docker volume rm` và `docker volume prune`

Ba thao tác quản lý cần phân biệt:

| Lệnh | Đích | Rủi ro |
|---|---|---|
| `docker volume ls` | Chỉ liệt kê | Không xóa dữ liệu |
| `docker volume rm NAME` | Xóa volume **cụ thể** | Dữ liệu của volume có thể mất |
| `docker volume prune` | Dọn volume Docker đánh giá là không được sử dụng, theo bộ lọc/chính sách phiên bản | Có thể xóa nhiều dữ liệu không còn được container tham chiếu |

Đối với `docker volume prune`, phạm vi mặc định và tùy chọn quản lý named/anonymous volumes có thể khác theo phiên bản Docker. **Luôn đọc `docker volume prune --help` trên Engine/CLI hiện tại**, xem danh sách volume liên quan và xem lại lời nhắc xác nhận trước khi thực hiện. Không coi `dangling=true` là danh sách được phép xóa.

Quy trình an toàn cho một volume đã biết:

```bash
docker volume inspect lab-notes-data
docker ps -a --filter volume=lab-notes-data
docker volume ls --filter name=lab-notes-data

# Chỉ thực hiện khi đã xác nhận đây là volume lab không cần giữ.
docker volume rm lab-notes-data
```

Nếu container đã dừng nhưng vẫn tồn tại và tham chiếu volume, Docker có thể từ chối `volume rm`; hãy xác định vì sao container còn tồn tại rồi xử lý container đúng vòng đời. Tránh tự động xóa dữ liệu chỉ để “giải phóng disk” khi chưa xác định owner, backup và khả năng khôi phục.

Các lệnh như `docker system prune`, `docker volume prune` và `docker compose down --volumes` có thể ảnh hưởng tài nguyên vượt xa một container. **Không sử dụng chúng như bước dọn mặc định của bài lab nếu môi trường đang chứa dữ liệu quan trọng.**

## 12. Sao lưu, khôi phục và tính nhất quán của volume

Volume giúp dữ liệu tồn tại sau khi thay container, nhưng không tự giải quyết mất ổ cứng, lỗi con người hoặc corruption. Với dịch vụ stateful, cần **backup định kỳ và thử khôi phục**.

### 12.1. Sao lưu file thông qua helper container

Ví dụ POSIX shell: tạo một bản tar của volume thử nghiệm vào thư mục `backup-out` trên máy chạy Docker Engine, được mount làm đích ghi. Chỉ dùng trên máy được phép, thư mục backup đã tồn tại và có đủ dung lượng.

```bash
mkdir -p backup-out

docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backup-out",target=/backup \
  alpine:3.20 \
  tar -czf /backup/lab-notes-data.tar.gz -C /source .
```

Đây là ví dụ trên Linux/macOS POSIX shell với Docker Engine cục bộ và đường dẫn được chia sẻ thích hợp. Khi dùng PowerShell, remote Docker context hoặc Docker Desktop, cách cung cấp bind source path có thể khác; cần xác nhận **source là đường dẫn mà daemon có thể truy cập**. Không chạy trực tiếp trên dữ liệu doanh nghiệp nếu chưa kiểm tra quyền và chính sách backup.

### 12.2. Khi nào tar trực tiếp là chưa đủ?

Nếu ứng dụng đang ghi dữ liệu, bản tar có thể chứa nhiều file được đọc ở các thời điểm khác nhau, dẫn đến **snapshot không nhất quán**. Với database nên dùng phương án do database hỗ trợ như backup logic, snapshot có coordination, flush/quiesce hoặc cơ chế replication/snapshot của storage backend.

Đừng dừng/xóa container database trên production khi chưa có kế hoạch bảo trì và phục hồi. Backup cần có kiểm thử restore, retention, mã hóa và quyền truy cập phù hợp. `docker volume inspect` chỉ cung cấp metadata, **không cho biết backup có tồn tại hoặc có khôi phục được hay không**.

## 13. Vận hành: quyền truy cập, tài nguyên và bảo mật

### 13.1. UID/GID và quyền tệp

Container nhìn thấy dữ liệu qua filesystem mount. Với driver `local` trên Linux, tệp có UID/GID và mode ở lớp filesystem. Nếu container chạy dưới user không đủ quyền, có thể gặp `Permission denied` mặc dù volume đã được tạo và mount đúng.

Ví dụ:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  --user 10001:10001 \
  alpine:3.20 \
  sh -c 'id; ls -ld /data; ls -la /data'
```

Lệnh này chỉ đọc metadata. Quyền còn phụ thuộc user namespace/rootless mode, security policy, driver và quyền của các tệp cụ thể. Nếu cần thay ownership, thực hiện có kiểm soát sau khi xác định UID/GID ứng dụng và backup; **không chạy `chmod -R 777` như cách khắc phục mặc định**.

### 13.2. Read-only, cách ly và secret

- Dùng `readonly` khi container chỉ cần đọc dữ liệu, nhưng nhớ rằng đây là **quyền tại mount**, không phải immutable storage.
- Không mount một volume chứa dữ liệu nhạy cảm vào các container không tin cậy; quyền truy cập Docker daemon thường rất nhạy cảm.
- Không coi volume là secret manager. Cần xác định rõ mã hóa, phân quyền, lifecycle và quy trình rotation của secrets.
- Với volume có dữ liệu cá nhân hoặc doanh nghiệp, cân nhắc mã hóa ở tầng ứng dụng/storage, backup mã hóa, audit và chính sách xóa dữ liệu.

### 13.3. Dung lượng và dữ liệu phát triển nhanh

`docker volume ls` không nhất thiết hiển thị dung lượng của từng volume. Có thể dùng:

```bash
docker system df -v
docker volume inspect lab-notes-data
```

Kết quả phụ thuộc driver và phiên bản Docker. Với volume dùng backend/plugin từ xa, dung lượng và quota có thể do storage service cung cấp thay vì được Docker Engine tổng hợp đầy đủ. Thiết lập giám sát, cảnh báo disk/full filesystem và chính sách retention cho workload quan trọng; không dựa vào `volume prune` để kiểm soát dữ liệu ứng dụng.

## 14. Các lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `docker volume inspect NAME` báo không tìm thấy | Sai tên, chưa tạo, khác Docker context/Engine hoặc Compose thêm prefix | `docker context show`, `docker volume ls`, kiểm tra tên thực |
| `docker volume create` thành công nhưng ứng dụng vẫn mất dữ liệu | Ứng dụng ghi **ngoài đường dẫn mount** hoặc dùng volume khác | Kiểm tra `docker inspect CONTAINER --format '{{json .Mounts}}'` và đường dẫn ghi thực tế |
| Dữ liệu còn sau `docker rm` | Đó là named volume được giữ riêng | Đây là hành vi mong đợi; chỉ xóa volume khi chủ động |
| `docker volume rm NAME` báo volume đang được sử dụng | Một container, kể cả đã dừng, vẫn tham chiếu tới volume | `docker ps -a --filter volume=NAME`; xử lý container đúng quy trình |
| `Permission denied` khi ghi | UID/GID, mode, security policy hoặc driver không cho phép | Kiểm tra user, permissions, mount `RW`, SELinux/AppArmor và driver |
| Volume mới trống hoặc thiếu file image | Gắn vào đường dẫn khác; dùng `volume-nocopy`; volume đã có dữ liệu | Kiểm tra target/source và trạng thái copy-up |
| Sửa file image nhưng container vẫn thấy file cũ | Volume đang che nội dung trong image | Kiểm tra `.Mounts`; thiết kế migration/sync dữ liệu |
| Thấy `Mountpoint` nhưng không tìm thấy trên Windows/macOS | Docker Desktop dùng Linux VM hoặc remote daemon | Truy cập qua container helper/driver, không đoán đường dẫn host |
| Hai host cùng tên volume nhưng khác dữ liệu | Driver `local` quản lý volume riêng từng Engine | Cần lưu trữ chung thực sự và cơ chế đồng bộ/replication theo thiết kế |
| Volume lọc `dangling=true` nhưng vẫn quan trọng | Không container nào tham chiếu ở thời điểm kiểm tra | Xác định owner, backup/retention, không xóa tự động |
| Container mới ghi lỗi hoặc corrupt khi chia sẻ volume | Nhiều writer không có coordination | Dùng locking/storage phù hợp hoặc kiến trúc service stateful đúng |
| Dùng `docker compose down --volumes` làm mất dữ liệu | Xóa cả named volumes thuộc project | Phục hồi từ backup nếu có; rà soát lifecycle trước thao tác |
| Volume driver/plugin không khả dụng | Plugin chưa cài, sai options, mạng/backend lỗi | Kiểm tra driver, quyền và hạ tầng lưu trữ bên ngoài |
| `docker system df -v` không phản ánh storage từ xa | Backend không do Docker Engine đo trực tiếp | Dùng metrics của driver/storage provider |

### 14.1. Bộ lệnh chẩn đoán tối thiểu

```bash
# 1. Xác định đúng daemon và danh sách volume.
docker context show
docker volume ls

# 2. Đọc metadata volume, không sửa dữ liệu.
docker volume inspect lab-notes-data

# 3. Tìm container đang tham chiếu tới volume.
docker ps -a --filter volume=lab-notes-data

# 4. Với một container đã biết, kiểm tra source/destination/mode.
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'

# 5. Quan sát tổng quan storage.
docker system df -v
```

Lệnh `docker inspect TEN_CONTAINER` yêu cầu thay placeholder bằng tên/ID container thật. `docker volume inspect` **không tự chỉ ra đầy đủ mọi container sử dụng volume**; phải kết hợp `docker ps -a --filter volume=...` hoặc metadata container. Hãy phân biệt vấn đề *volume không tồn tại*, *container mount sai đường dẫn* và *ứng dụng không có quyền ghi*.

## 15. Câu hỏi tự kiểm tra

1. Vì sao file được ghi trong writable layer của container có thể biến mất khi xóa container, nhưng file trên named volume vẫn tồn tại?
2. `docker volume create lab-notes-data` có tự tạo container hoặc mount volume vào một ứng dụng đang chạy không?
3. Các lệnh `docker volume create`, `docker volume ls` và `docker volume inspect` lần lượt giải quyết nhu cầu gì?
4. `Driver`, `Mountpoint` và `Scope` trong kết quả inspect khác nhau thế nào? Vì sao `Mountpoint` không chắc là đường dẫn truy cập được trên laptop?
5. `docker volume ls --filter dangling=true` có chứng minh mọi volume trong danh sách an toàn để xóa không?
6. Vì sao `docker rm lab-notes-writer` không làm mất dữ liệu của `lab-notes-data` trong bài thực hành?
7. `docker run -v mydata:/data` và `docker run -v /srv/mydata:/data` khác nhau ở nguồn lưu trữ nào?
8. Nếu mount volume rỗng lên một thư mục đã có file trong image, Docker thường xử lý dữ liệu đó thế nào? `volume-nocopy` thay đổi điều gì?
9. Vì sao khi cập nhật image, dữ liệu ở đường dẫn bị volume mount che không tự đổi theo file mới trong image?
10. Trong Compose, `docker compose down` và `docker compose down --volumes` khác nhau thế nào đối với named volume của project?
11. Khi container ghi `Permission denied` vào volume, cần kiểm tra những lớp quyền/cấu hình nào trước?
12. Tại sao hai container cùng ghi vào một named volume có thể làm hỏng dữ liệu dù `docker volume inspect` vẫn báo driver/metadata hợp lệ?
13. Named volume có thay thế được backup định kỳ và kiểm thử khôi phục database không?
14. Cần kiểm tra thông tin nào trước khi thực hiện `docker volume rm` hoặc `docker volume prune` trên máy dùng chung?

### Gợi ý đối chiếu

- **Câu 1–3:** Named volume có vòng đời riêng; create tạo tài nguyên, ls liệt kê, inspect đọc metadata; volume chỉ được dùng khi container mount.
- **Câu 4–5:** Driver là backend; Mountpoint là vị trí daemon báo; Scope là phạm vi driver. Dangling không đồng nghĩa được phép xóa.
- **Câu 6–7:** Xóa container không xóa named volume; `mydata` là tên volume, còn `/srv/mydata` là đường dẫn host của bind mount.
- **Câu 8–9:** Volume rỗng thường được populate từ đích trong image nếu không tắt copy; volume đã có dữ liệu có thể che file mới trong image.
- **Câu 10–11:** `down` mặc định giữ named volume; `down --volumes` có thể xóa. Permission phụ thuộc UID/GID, filesystem, mount mode và security policy.
- **Câu 12–14:** Chia sẻ mount không tự bảo đảm consistency; volume không phải backup. Trước khi xóa phải xác định owner, references, dữ liệu cần giữ và kế hoạch phục hồi.

**Kết luận:** `docker volume create`, `docker volume ls` và `docker volume inspect` là ba công cụ nền tảng để quản lý dữ liệu bền vững trong Docker. Khi kết hợp chúng với `docker run --mount`, `docker inspect CONTAINER` và quy trình sao lưu/dọn dẹp có kiểm soát, người vận hành có thể tạo lại container mà không mất dữ liệu ứng dụng, đồng thời tránh những nhầm lẫn nguy hiểm giữa vòng đời container, volume và backend lưu trữ.
