# Cơ chế lan truyền mount và các tình huống cần kiểm tra

Bạn bind mount một thư mục của máy chủ vào container. Khi tạo một file mới trên host, file xuất hiện ngay bên trong container. Nhưng sau đó host gắn thêm một filesystem vào **thư mục con** của đường dẫn đã bind, và container vẫn nhìn thấy nội dung cũ. Một người khác thay `:rw` bằng `:rshared` rồi thấy hành vi thay đổi, dù file permissions vẫn giữ nguyên.

Đây là sự khác biệt giữa **chia sẻ dữ liệu qua một mount** và **lan truyền sự kiện gắn/tháo mount** (*mount propagation*). Với Docker, bind mount mặc định sử dụng `rprivate`; các cơ chế `rshared` và `rslave` có thể cần khi chạy phần mềm quản lý mount con, nhưng phải hiểu đúng quan hệ giữa Linux mount namespace, nguồn mount trên host và quyền bảo mật.

Bài thuộc chương **Bind mount và tmpfs** của module Docker, tập trung vào việc nhận diện lúc nào mount propagation thật sự cần thiết, kiểm chứng nó bằng bằng chứng từ hệ thống và tránh mở rộng quyền mount hoặc sửa trạng thái host một cách không cần thiết. Nội dung liên hệ đến Docker Engine, quản lý container, storage, Compose, bảo mật và chẩn đoán sự cố vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thao tác thay đổi file** với **thao tác tạo, thay đổi hoặc tháo một mount con**.
2. Giải thích `private`, `shared`, `slave` và các biến thể recursive `rprivate`, `rshared`, `rslave`.
3. Xác định hướng lan truyền sự kiện mount giữa host và container trong những cấu hình phù hợp.
4. Biết vì sao đặt `bind-propagation=rshared` ở container **không đủ** nếu nguồn mount trên host chưa có quan hệ shared phù hợp.
5. Dùng `docker inspect`, `findmnt` và `/proc/self/mountinfo` để quan sát trạng thái thay vì suy đoán từ việc file có xuất hiện hay không.
6. Phân biệt **đưa submount đã tồn tại vào bind mount** với **lan truyền submount được tạo sau đó**; hiểu tùy chọn `bind-recursive`.
7. Nhận ra mount propagation không phải một chế độ lưu dữ liệu của Docker `tmpfs`, named volume hoặc lớp ghi container.
8. Đánh giá những tình huống cần `rslave` hoặc `rshared`, rủi ro bảo mật của mount từ container và giới hạn của Docker Desktop, rootless hoặc host không hỗ trợ.

## 1. Bind mount, tmpfs và mount namespace: đặt đúng đối tượng

Trong Linux, một *mount* gắn một filesystem hoặc một phần cây filesystem vào một điểm trong cây thư mục đang quan sát. Một **mount namespace** quyết định tiến trình nhìn thấy những mount nào và quan hệ gắn kết của chúng.

Docker thường đưa mỗi container vào môi trường có mount namespace riêng. Khi bạn cấu hình:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share \
  alpine:3.21 ls /mnt/share
```

Docker thiết lập một bind mount để tiến trình container truy cập cây dữ liệu tương ứng từ host Docker daemon. Cây dữ liệu hiển thị không phải bản sao riêng được đồng bộ theo chu kỳ.

**Tmpfs** là filesystem lưu dữ liệu tạm trong bộ nhớ/được kernel quản lý, có thể được gắn vào container:

```bash
docker run --rm \
  --mount type=tmpfs,destination=/run/scratch \
  alpine:3.21 sh -c 'echo temporary > /run/scratch/msg; cat /run/scratch/msg'
```

Tmpfs trên chỉ tồn tại trong vòng đời mount tương ứng, **không phải một named volume bền vững**. Việc nó là một mount không có nghĩa Docker cho phép đặt `bind-propagation` trên `type=tmpfs`. Tùy chọn propagation của Docker được áp dụng cho **bind mount**, không phải một cách tạo persistence cho tmpfs.

### Góc nhìn tổng thể

```mermaid
flowchart TB
    H["Linux host: mount namespace A"] --> D["Docker Engine thiết lập bind mount"]
    D --> C["Container: mount namespace B"]
    H --> S["/srv/share: nội dung file dùng chung"]
    S --> C
    M["Sự kiện mount/unmount tại thư mục con"] -. "Chỉ lan truyền khi quan hệ mount cho phép" .-> C
    T["Docker tmpfs mount /run/scratch"] --> C
```

Mục tiêu của sơ đồ là phân biệt **dữ liệu chung** và **topology các mount**. Thay đổi bytes trong file và sự kiện mount/unmount là hai cơ chế khác nhau.

## 2. Thay đổi file không phải mount propagation

Giả sử bind mount `/srv/share` thành `/mnt/share` trong container. Host ghi:

```bash
printf 'hello\n' > /srv/share/example.txt
```

Tiến trình trong container có thể đọc:

```bash
cat /mnt/share/example.txt
```

Đây là hành vi chia sẻ **filesystem đã được gắn vào cả hai nơi**. Nó xảy ra kể cả khi bind mount dùng propagation mặc định `rprivate`, miễn là quyền đọc, mount và hệ thống lưu trữ cho phép.

Ngược lại, host thực hiện:

```bash
mount -t tmpfs tmpfs /srv/share/child
```

Đây là một **sự kiện tạo mount mới** tại điểm `child` bên trong cây đã bind. Câu hỏi mới không phải “một file đã đổi chưa?” mà là:

> *Mount con mới gắn trong namespace của host có được trình bày tương ứng ở namespace của container hay không?*

Mount propagation kiểm soát **lan truyền các sự kiện mount và unmount**, không phải đồng bộ file thông thường, không phải truyền tín hiệu container và không phải tự động chia sẻ dữ liệu giữa hai volume khác nhau.

| Hiện tượng | Có phụ thuộc vào mount propagation không? | Vì sao? |
| --- | --- | --- |
| Host sửa nội dung `/srv/share/a.txt` và container đọc bản mới | **Không trực tiếp** | Cả hai đang dùng cùng vùng dữ liệu của bind mount |
| Container tạo file mới trong bind mount có quyền ghi; host thấy file | **Không trực tiếp** | Đây là thao tác filesystem bình thường |
| Host mount một tmpfs mới tại `/srv/share/child` sau khi container khởi chạy | **Có thể có** | Đây là sự kiện mount con cần lan truyền |
| Container tạo một mount con trong `/mnt/share/child` | **Có thể có** | Sự kiện có được phản ánh trở lại host phụ thuộc quan hệ propagation |
| Dữ liệu trong Docker tmpfs mất sau khi container bị xóa | **Không** | Do vòng đời filesystem tạm, không phải propagation |
| Named volume vẫn giữ file sau `docker rm` | **Không** | Do vòng đời storage độc lập với container |

**Quy tắc chẩn đoán đầu tiên:** nếu vấn đề là quyền đọc/ghi hoặc file không được cập nhật, hãy kiểm tra đúng nguồn mount, đường dẫn và quyền trước; đừng vội chuyển `rprivate` thành `rshared`.

## 3. Ba chế độ cơ bản: private, shared và slave

Linux cung cấp quan hệ lan truyền giữa các mount. Đối với Docker bind mount, người vận hành thường gặp ba nhóm:

- **Private:** sự kiện mount/unmount bên trong mount này **không truyền đi và không nhận từ mount khác** theo quan hệ propagation.
- **Shared:** các mount thuộc cùng *peer group* có thể lan truyền sự kiện mount/unmount **hai chiều** giữa các thành viên phù hợp.
- **Slave:** mount có thể **nhận** sự kiện từ master/upstream nhưng **không gửi ngược** các sự kiện do nó tạo về master. Một slave cũng có thể là nguồn cho downstream slave khác theo topology Linux.

Docker thường sử dụng các dạng có tiền tố `r`:

| Tùy chọn Docker | Hướng host → container (nếu nguồn có topology hỗ trợ) | Hướng container → host (nếu được phép tạo mount) | Ý nghĩa |
| --- | --- | --- | --- |
| `private` | Không đối với mount đó | Không | Mount hiện tại private; không áp dụng thay đổi recursively cho mọi submount |
| `rprivate` | **Không** | **Không** | Đặt quan hệ private **đệ quy** trên cây mount |
| `shared` | Có | Có | Shared đối với mount, không nhất thiết áp dụng đệ quy cho toàn bộ cây |
| `rshared` | **Có** | **Có** | Shared đệ quy, hướng hai chiều trên topology phù hợp |
| `slave` | Có từ master | **Không** truyền ngược master | Một chiều host/upstream → container/downstream |
| `rslave` | **Có** từ master | **Không** truyền ngược master | Slave đệ quy cho cây mount liên quan |

Bảng là **mô hình thông thường khi host có shared source mount và container có quyền thích hợp**. Hướng lan truyền thực tế còn phụ thuộc cấu trúc mount tree, peer group, namespace và quyền tạo mount. Chỉ gõ tên một chế độ không tự biến toàn bộ các đường dẫn của host thành chung với container.

### Ý nghĩa của ký tự `r`

Chữ `r` là viết tắt của *recursive*: áp dụng trạng thái propagation cho mount và những mount con liên quan trong cây hiện có. `rshared` khác `shared` khi một cây đã chứa nhiều submount với quan hệ propagation riêng.

Không nhầm:

- `r` trong `rshared` = **recursive propagation**.
- `ro` = **read-only**, một điều kiện truy cập dữ liệu.
- `rw` = **read-write**.
- `bind-recursive` = chính sách **đưa các submount đã có** vào bind mount, không phải tên khác của `rshared`.

### Nhìn theo hướng lan truyền

```mermaid
flowchart LR
    subgraph "rshared"
      H1["Host mount"] <-->|"Mount/unmount events"| C1["Container mount"]
    end
    subgraph "rslave"
      H2["Host mount"] -->|"Mount/unmount events"| C2["Container mount"]
    end
    subgraph "rprivate"
      H3["Host mount"] --- X["Không lan truyền mount events"]
      X --- C3["Container mount"]
    end
```

Nếu ứng dụng chỉ cần **đọc các thiết bị hoặc filesystem mà host gắn bổ sung trong tương lai**, `rslave` thường là ứng viên ít mở quyền hơn `rshared`. Nếu thật sự cần mount do container tạo xuất hiện ngược trên host, `rshared` có thể cần thiết, nhưng phải đánh giá bảo mật và quyền mount kỹ càng.

## 4. Docker mặc định `rprivate` cho bind mount

Một bind mount thông thường:

```bash
docker run -d --name mount-default-lab \
  --mount type=bind,source=/srv/share,target=/mnt/share \
  alpine:3.21 sleep 600
```

Nếu đường dẫn nguồn tồn tại và hệ thống hỗ trợ, Docker thiết lập propagation mặc định **`rprivate`**. Điều đó không làm bind mount trở thành read-only; mặc định nó vẫn có thể **`rw`** nếu không khai báo `readonly` và quyền filesystem cho phép.

Chỉ rõ chế độ khi cần:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share,bind-propagation=rslave \
  alpine:3.21 ls /mnt/share
```

Cú pháp dạng ngắn tương đương về mục đích:

```bash
docker run --rm \
  -v /srv/share:/mnt/share:rslave \
  alpine:3.21 ls /mnt/share
```

**Đừng dùng ví dụ trên với `/srv/share` khi đường dẫn đó chưa được chuẩn bị.** `--mount type=bind` thường yêu cầu source đã tồn tại và báo lỗi nếu không có; cú pháp `-v` có thể tự tạo source directory trên host, dẫn tới che giấu lỗi gõ sai đường dẫn.

### Các điểm phải kiểm tra trước khi yêu cầu `rshared`/`rslave`

1. Source bind mount có nằm trên một mount hỗ trợ shared propagation không?
2. Các submount cần quan sát **đã tồn tại từ trước** hay sẽ được tạo **sau khi** container chạy?
3. Bạn cần sự kiện **host → container** hay **cả hai hướng**?
4. Các mount namespace và các node/daemon có thật sự là nơi tạo sự kiện không?
5. Host có hỗ trợ Linux mount propagation trực tiếp hay đang ở Docker Desktop/remote daemon?
6. Quyền process có cho phép thao tác mount bên trong container không, và có cần cho phép không?
7. Có dữ liệu nhạy cảm, thiết bị hoặc mount do một bên thứ ba có thể đưa vào cây nguồn không?

Việc bỏ qua những câu hỏi này dễ dẫn tới cấu hình quá rộng hoặc kiểm tra nhầm hiện tượng.

## 5. Nguồn host phải có topology mount phù hợp

**Một điều kiện quan trọng:** nếu muốn các sự kiện mount từ host được lan truyền sang container qua `rslave` hoặc `rshared`, nguồn trên host phải tham gia quan hệ **shared mount** phù hợp. Không đủ khi chỉ ghi tham số trên `docker run` nhưng host source là một cây private không có sự kiện upstream để nhận.

Trên Linux, kiểm tra tại **máy chạy Docker daemon** (không nhất thiết là laptop đang chạy CLI):

```bash
findmnt -T /srv/share -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

Lệnh này tìm mount chứa đường dẫn `/srv/share` rồi in thuộc tính propagation của nó. Nếu đường dẫn chỉ là thư mục bình thường bên trong mount gốc, kết quả có thể là mount cha chứ không có entry riêng mang tên `/srv/share`.

Đối với cây cần điều khiển propagation riêng, một quản trị viên có thể tạo **bind mount dành riêng cho thư mục đó** rồi thay trạng thái của chính mount mới, thay vì thay trạng thái toàn bộ `/` hoặc `/var`. Ví dụ về thao tác này nằm trong **bài lab nâng cao ở mục 8**, chỉ dành cho Linux VM dùng thử.

### Các từ thường thấy trong `findmnt`

- `shared`: mount thuộc một peer group, các sự kiện có thể truyền giữa peers.
- `slave`: mount nhận từ master, không truyền ngược upstream.
- `private`: không chia sẻ sự kiện.
- `unbindable`: một chế độ Linux đặc biệt khiến mount không được bind theo cách thông thường; Docker không dùng nó như giá trị propagation phổ biến của bind mount.

Một mount có thể xuất hiện ở dạng biểu diễn phức tạp nếu vừa tham gia nhóm shared riêng và vừa có master. Vì vậy cần xem topology thực tế, không chỉ khớp một từ khóa trong output.

### Không chuyển mount gốc của host sang rshared chỉ để thử

Các lệnh như:

```bash
# KHÔNG chạy tùy tiện trên máy production:
sudo mount --make-rshared /
```

có thể thay đổi quan hệ propagation của cả cây filesystem và ảnh hưởng các dịch vụ khác. **Không sử dụng chúng như cách chữa lỗi Docker chung.** Khi cần thí nghiệm, phải dùng một mount lab độc lập trên Linux VM tách biệt và dọn sạch theo thứ tự an toàn.

## 6. Quan sát bằng `docker inspect` và `/proc/self/mountinfo`

Docker có thể cho biết cách một bind mount được cấu hình:

```bash
docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Trong danh sách mount, chú ý:

| Thuộc tính | Câu hỏi |
| --- | --- |
| `Type` | Đây là `bind`, `volume` hay `tmpfs`? |
| `Source` | Nguồn thực tế trên máy chạy daemon hoặc volume là gì? |
| `Destination` | Đường dẫn nào trong container đang bị mount đè? |
| `RW` | Mount được cấu hình read-write hay read-only? |
| `Propagation` | Chế độ `rprivate`/`rshared`/`rslave` của bind mount là gì? |

Có thể lọc để in gọn:

```bash
docker inspect CONTAINER \
  --format '{{range .Mounts}}{{printf "%s %s -> %s rw=%t propagation=%s\n" .Type .Source .Destination .RW .Propagation}}{{end}}'
```

Các trường có thể khác nhau theo loại mount và phiên bản Engine. **`Propagation=rslave` cho biết cấu hình bind mount ở cấp Docker, chưa phải bằng chứng host source đã có shared subtree phù hợp** hay sự kiện mount đã xảy ra đúng chiều.

### Kiểm tra từ bên trong mount namespace

Trên Linux, kernel công bố thông tin mount namespace qua:

```bash
cat /proc/self/mountinfo
```

Trong container có shell:

```bash
docker exec CONTAINER sh -c \
  'grep " /mnt/share " /proc/self/mountinfo'
```

Những trường tùy chọn trong `mountinfo` có thể có:

- `shared:N`: mount thuộc peer group N.
- `master:N`: mount nhận propagation từ master group N.
- `propagate_from:N`: quan hệ propagation theo cách kernel biểu diễn trong một số tình huống phức tạp.

Không lấy giá trị số N làm ID cố định giữa các host hoặc sau recreate; nó là chi tiết của trạng thái mount hiện tại. Để phân tích chính xác, cần biết đang đọc `mountinfo` của **process/namespace nào**. `/proc/self/mountinfo` trên host và trong container không phải cùng một góc nhìn.

### Nguồn và namespace quan trọng hơn tên đường dẫn

Một đường dẫn `/mnt/share` trong container không có nghĩa đường dẫn đó nằm trên cùng mount ID với `/mnt/share` của host. Docker Desktop có thể đặt daemon trong Linux VM. Docker remote context điều khiển host khác. Khi so sánh, ghi lại cả **Docker context, host tạo mount event và container đang inspect**.

## 7. Bài thực hành an toàn: quan sát mặc định rprivate, không cần quyền mount

Bài lab này **không thực hiện mount mới trên host** và không cần `sudo`. Nó minh họa vì sao đồng bộ file bình thường không chứng minh propagation.

Điều kiện: Docker Engine/Docker Desktop chạy Linux container, có thể kéo `alpine:3.21`; thực hiện từ Bash/WSL trên môi trường mà Docker daemon truy cập được thư mục làm việc. Trên Windows PowerShell, cần điều chỉnh cú pháp path và dấu nháy.

### Bước 1 – Chuẩn bị thư mục thử nghiệm

Trong một thư mục làm việc riêng, tạo cây:

```bash
mkdir -p ./prop-safe-lab/source
printf 'host-before\n' > ./prop-safe-lab/source/message.txt
```

**Lưu ý:** nếu đang dùng Docker daemon từ xa, `"$PWD/prop-safe-lab/source"` là đường dẫn trên máy chạy CLI, nhưng bind mount chỉ lấy được đường dẫn **trên máy chạy daemon**. Với Docker Desktop, cơ chế chia sẻ host files cũng có những khác biệt. Hãy bảo đảm nguồn phù hợp trước khi tiếp tục.

### Bước 2 – Chạy container với propagation mặc định

```bash
docker run -d --name prop-safe-demo \
  --mount "type=bind,source=$PWD/prop-safe-lab/source,target=/mnt/data" \
  alpine:3.21 sleep 600
```

Không có `bind-propagation` nên Docker mặc định dùng `rprivate` cho bind mount.

Kiểm tra cấu hình:

```bash
docker inspect prop-safe-demo \
  --format '{{range .Mounts}}{{printf "%s: %s -> %s (%s)\n" .Type .Source .Destination .Propagation}}{{end}}'
```

Kết quả mong đợi có `rprivate`. Đây là **dữ kiện cấu hình**, không cần thực hiện privileged mount nào để quan sát.

### Bước 3 – Tạo và sửa file từ host

```bash
printf 'host-after\n' > ./prop-safe-lab/source/message.txt
docker exec prop-safe-demo cat /mnt/data/message.txt
```

Container thấy `host-after`. Lúc này propagation **vẫn là rprivate**: hai phía chỉ đang truy cập chung nội dung qua bind mount.

Nếu bind mount có quyền ghi:

```bash
docker exec prop-safe-demo sh -c \
  'printf "from-container\n" > /mnt/data/created.txt'

cat ./prop-safe-lab/source/created.txt
```

Host thấy file do container tạo, cũng **không chứng minh** rằng đã có mount event nào truyền giữa namespace.

### Bước 4 – Dọn đúng tài nguyên lab

```bash
docker rm -f prop-safe-demo
```

Sau khi xác nhận các file trong `./prop-safe-lab` chỉ thuộc về bài thực hành, xóa chúng bằng công cụ quản lý file của host nếu không cần giữ. Không dùng `docker system prune` hoặc `chmod 777` để dọn/sửa lỗi của bài lab.

**Kết luận thực nghiệm:** file sharing hoạt động với `rprivate`. Chỉ khi gắn **một mount con mới** và quan sát mount event thì mới kiểm tra trực tiếp được tính lan truyền.

## 8. Lab nâng cao trên Linux VM: host tạo mount con sau khi container chạy

Bài này thực sự tạo và tháo mount trên host, vì vậy **chỉ dùng trên Linux VM thử nghiệm riêng**, có quyền quản trị đã được cấp, không phải máy production, host chứa dữ liệu quan trọng hoặc Docker Desktop. Không thực hiện nếu mount/namespace của host không phải môi trường bạn toàn quyền kiểm soát.

**Mục tiêu:** so sánh hai container cùng bind source:

- `prop-private`: `rprivate`, không nhận mount con mới từ host.
- `prop-slave`: `rslave`, có thể nhận mount con mới từ host khi source được cấu hình shared đúng.

### Bước 1 – Tạo một mount nguồn riêng cho lab

Trong thư mục dành riêng và trống:

```bash
mkdir -p ./prop-advanced-lab/source/child

# Tạo một mount riêng trên chính thư mục source (self-bind).
sudo mount --bind "$PWD/prop-advanced-lab/source" \
                  "$PWD/prop-advanced-lab/source"

# Chỉ thay propagation cho cây mount lab vừa tạo.
sudo mount --make-rshared "$PWD/prop-advanced-lab/source"

findmnt -T "$PWD/prop-advanced-lab/source" \
  -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

Vì self-bind tạo một mount point riêng ở `source`, ta không cần chuyển nguyên mount gốc của host sang shared. Lệnh `findmnt` giúp xác nhận source hiện tham gia shared propagation. Nếu hệ thống từ chối lệnh hoặc bạn không chắc topology, **dừng lab**, không thử sửa `/` hoặc các mount hệ thống.

### Bước 2 – Tạo hai container với hai kiểu propagation

```bash
docker run -d --name prop-private \
  --mount "type=bind,source=$PWD/prop-advanced-lab/source,target=/mnt/data,bind-propagation=rprivate" \
  alpine:3.21 sleep 600

docker run -d --name prop-slave \
  --mount "type=bind,source=$PWD/prop-advanced-lab/source,target=/mnt/data,bind-propagation=rslave" \
  alpine:3.21 sleep 600
```

Kiểm tra:

```bash
docker inspect prop-private prop-slave \
  --format '{{.Name}}: {{range .Mounts}}{{.Destination}}={{.Propagation}} {{end}}'
```

Dự kiến `/mnt/data` của hai container có chế độ khác nhau. **Đến đây chưa có sự kiện mount con mới**, nên nhìn nội dung file chưa thể phân biệt hai chế độ.

### Bước 3 – Host gắn tmpfs vào một thư mục con

Trong khi hai container vẫn đang chạy, thực hiện tại Linux VM:

```bash
sudo mount -t tmpfs -o size=4m tmpfs \
  "$PWD/prop-advanced-lab/source/child"

printf 'mounted-on-host\n' > ./prop-advanced-lab/source/child/marker.txt

findmnt -T "$PWD/prop-advanced-lab/source/child" \
  -o TARGET,SOURCE,FSTYPE,PROPAGATION
```

Đây là thao tác tạo **mount event** sau khi container đã được bind với thư mục cha. Nội dung `marker.txt` nằm trong tmpfs mới trên host.

### Bước 4 – So sánh kết quả trong hai container

```bash
docker exec prop-slave sh -c \
  'cat /mnt/data/child/marker.txt'

docker exec prop-private sh -c \
  'if [ -e /mnt/data/child/marker.txt ]; then echo "unexpected"; else echo "not propagated"; fi'
```

Trong topology Linux hỗ trợ đúng:

- Container `prop-slave` **nhận mount mới** ở `/mnt/data/child` và thấy `mounted-on-host`.
- Container `prop-private` vẫn dùng góc nhìn mount tree riêng đã thiết lập trước đó, nên **không nhận mount event mới** và thường không thấy `marker.txt`.

Muốn có bằng chứng rõ hơn, xem `/proc/self/mountinfo` của từng container, thay vì chỉ so nội dung file:

```bash
docker exec prop-slave sh -c \
  'grep " /mnt/data/child " /proc/self/mountinfo || true'

docker exec prop-private sh -c \
  'grep " /mnt/data/child " /proc/self/mountinfo || true'
```

Nếu cả hai không thấy sự kiện, kiểm tra lại host source propagation, Docker context, driver, kernel và việc thao tác mount có thực sự xảy ra trong đúng namespace host hay không.

### Bước 5 – Dừng và tháo mount theo đúng thứ tự

Sau khi kết thúc và bảo đảm không tiến trình nào khác sử dụng cây lab:

```bash
docker rm -f prop-private prop-slave

sudo umount "$PWD/prop-advanced-lab/source/child"
sudo umount "$PWD/prop-advanced-lab/source"
```

Lệnh `umount` có thể từ chối nếu mount đang bận; **không ép hoặc lazy-unmount một cách tùy tiện**. Hãy kiểm tra tiến trình giữ handle và dọn đúng thứ tự từ mount con đến mount cha. Sau đó chỉ xóa thư mục lab nếu đã chắc chắn các mount của nó được tháo và không chứa dữ liệu cần giữ.

> **Phạm vi kết luận:** thí nghiệm sử dụng một mount tmpfs được tạo **trên host** để kích hoạt propagation của **bind mount** vào container. Nó **không** có nghĩa Docker `type=tmpfs` có tùy chọn `bind-propagation`, cũng không có nghĩa mọi host và storage driver đều hỗ trợ cùng topology.

## 9. Submount đã tồn tại khác submount phát sinh sau đó

Giả sử host đã có:

```text
/srv/share/
  ├── config.txt
  └── data/       <- ĐÃ có một mount riêng ở đây
```

Nếu Docker tạo bind mount cho `/srv/share`, những **submount đã tồn tại** thường được đưa vào góc nhìn container nhờ **recursive bind** mặc định. Điều đó không cần có `rshared`; một container dùng `rprivate` vẫn có thể thấy dữ liệu trong submount đã tồn tại **ở thời điểm Docker thiết lập bind mount**.

Ngược lại, nếu host tạo mount `/srv/share/new-data` **sau khi** container đã chạy, việc container có nhận mount mới hay không mới phụ thuộc propagation.

| Tình huống | Cơ chế liên quan |
| --- | --- |
| Submount đã có lúc Docker tạo bind mount | **Recursive bind inclusion** |
| Host gắn submount mới sau đó | **Mount propagation** |
| Host thay nội dung file trong submount đang được hai phía cùng thấy | **Filesystem data sharing** |
| Container thay file trên bind mount `rw` | **Quyền filesystem**, không phải propagation |
| Container mount thêm filesystem của chính nó vào một điểm bên dưới | Quyền mount + **propagation** nếu muốn sự kiện tới namespace khác |

### `bind-recursive` dùng để làm gì?

Docker cung cấp tùy chọn `bind-recursive` cho `--mount type=bind` trong những môi trường hỗ trợ:

```bash
docker run --rm \
  --mount type=bind,source=/srv/share,target=/mnt/share,bind-recursive=disabled \
  alpine:3.21 ls /mnt/share
```

Một số giá trị được hỗ trợ gồm `enabled` (mặc định), `disabled`, `writable` và `readonly` tùy nền tảng/kernel. `disabled` giúp **không đưa các submount hiện có** vào bind mount khi tạo. Đây là vấn đề khác `bind-propagation`.

Với bind mount read-only và các submount đã tồn tại, **khả năng áp dụng read-only đệ quy** phụ thuộc phiên bản kernel, Docker và tùy chọn `bind-recursive`. Trên các kernel Linux hỗ trợ cơ chế recursive read-only (ví dụ từ dòng 5.12 với điều kiện phù hợp), Docker có thể đặt các submount read-only; hệ thống cũ có thể để submount ghi được hoặc báo lỗi khi yêu cầu `bind-recursive=readonly`.

Vì vậy **`readonly`/`ro`, `bind-recursive` và `bind-propagation` là ba chiều cấu hình khác nhau**. Khi cần bảo mật dữ liệu host, phải xác minh thực tế những mount con nào còn có quyền ghi, không chỉ kiểm tra một cờ `RW=false`.

## 10. Tmpfs có liên quan gì đến mount propagation?

Docker `tmpfs` tạo một filesystem tạm riêng tại đường dẫn container:

```bash
docker run --rm \
  --mount type=tmpfs,destination=/run/scratch,tmpfs-size=1048576 \
  alpine:3.21 sh -c \
  'printf "temporary\n" > /run/scratch/note.txt; cat /run/scratch/note.txt'
```

`tmpfs-size=1048576` là giới hạn kích thước khoảng 1 MiB cho mount trong ví dụ, **không phải bảo đảm dữ liệu được lưu mãi trong RAM** và không phải phân bổ bộ nhớ trước. Dữ liệu tmpfs có thể chịu các cơ chế quản lý bộ nhớ của hệ điều hành; tmpfs không phải lựa chọn lưu trữ bền vững và không mặc nhiên là kho bí mật an toàn tuyệt đối khi host có swap/dump/log phù hợp.

Khởi chạy một container mới với một tmpfs tại `/run/scratch` sẽ không tự có file `note.txt` của container cũ. Khi container/mount bị tháo, dữ liệu không được duy trì như named volume.

### Ba tình huống tmpfs dễ bị nhầm

1. **Docker tạo `type=tmpfs` trong container:** đây là storage tạm cho ứng dụng. Bạn không cấu hình `bind-propagation` cho mount này.
2. **Host mount một tmpfs làm submount bên dưới bind source:** đây là **mount event từ host**. Container có thể nhìn thấy tmpfs mới nếu propagation của bind mount cho phép, giống lab nâng cao.
3. **Ứng dụng trong container tự mount tmpfs:** việc này đòi quyền và namespace phù hợp. Nếu mount đó nằm dưới một bind mount `rshared`, sự kiện có thể đi ra namespace khác; với `rslave`, sự kiện không truyền ngược master. Đây là lý do cần đánh giá bảo mật trước khi cấp quyền mount.

**Mount propagation không quyết định dữ liệu tmpfs có “persist” hay không**. Persistency do loại filesystem, vị trí lưu trữ và vòng đời mount quyết định.

### Tmpfs cho dữ liệu tạm khi root filesystem read-only

Một mẫu hardening:

```bash
docker run --rm \
  --read-only \
  --mount type=tmpfs,destination=/tmp,tmpfs-size=8388608 \
  alpine:3.21 sh -c 'echo transient > /tmp/file; cat /tmp/file'
```

Ứng dụng không ghi tùy ý vào root filesystem nhưng có một đường dẫn tạm được cấp riêng. Đừng gắn cùng một dữ liệu cần giữ lâu dài vào tmpfs; với database, dữ liệu người dùng hoặc cần backup hãy chọn volume/storage thích hợp.

## 11. Docker Compose: cấu hình propagation đúng chỗ

Compose cho phép khai báo bind mount bằng long syntax và đặt `bind.propagation` khi backend hỗ trợ:

```yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./prop-safe-lab/source
        target: /mnt/source
        bind:
          propagation: rprivate
      - type: tmpfs
        target: /run/scratch
        tmpfs:
          size: 1048576
```

Đây là mẫu để **quan sát cấu hình**, không yêu cầu thao tác privileged mount. Đường dẫn relative bind source phải tồn tại theo quy tắc Compose và daemon phù hợp; tốt nhất tạo nó trước và xác nhận Docker context.

Chạy trong thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Lấy tên container thực tế từ `docker compose ps`, sau đó:

```bash
docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Dùng `docker compose down` để dừng/xóa tài nguyên container lab theo project, không tự thêm `-v` trừ khi có chủ đích xóa volume. Thay `propagation: rprivate` thành `rslave` trên một máy **không có shared source phù hợp** sẽ không tự làm xuất hiện các mount events mong muốn.

**Giới hạn môi trường:** Docker Desktop không cung cấp mount propagation cho bind mount theo cách Linux host native. Compose có thể chấp nhận cấu hình YAML nhưng điều đó không đảm bảo backend file-sharing của Desktop có thể truyền mount event.

### Volume và tmpfs không nhận tùy chọn bind propagation

- Named volume của Docker sử dụng cơ chế propagation do Docker quản lý; bạn không tùy chỉnh nó bằng `bind.propagation` như bind mount.
- `type=tmpfs` trong Compose có các tùy chọn riêng như kích thước và mode tùy phiên bản, không phải `bind.propagation`.
- Dùng `type: bind` khi thật sự cần quan sát mount topology của host, thay vì dùng volume chỉ vì tên “mount”.

## 12. Khi nào thật sự cần rslave hoặc rshared?

Phần lớn ứng dụng web, API server, worker, database hoặc container frontend **không cần thay đổi propagation mặc định `rprivate`**. Chúng đọc/ghi dữ liệu đã gắn trong volume hoặc bind mount; sự kiện mount con không phải yêu cầu vận hành của chúng.

Những trường hợp đặc thù:

| Tình huống | Hướng lan truyền cần quan tâm | Điểm kiểm tra |
| --- | --- | --- |
| Host gắn thêm filesystem vào các thư mục con mà container phải nhìn thấy | **Host → container**; cân nhắc `rslave` | Source host shared, submount được tạo sau container, namespace đúng |
| Dịch vụ mount/volume agent chạy trong container cần tạo mount mà host phải thấy | **Container → host**; có thể cần `rshared` | Quyền mount, rủi ro host, topology mount, trust boundary |
| Container chỉ chỉnh file cấu hình trong bind mount | **Không cần propagation** | `rw`, UID/GID, ACL, đường dẫn |
| Container chỉ đọc log ở thư mục host đã được gắn sẵn | Thường **không cần** | `readonly`, recursive submount đã có |
| Ứng dụng cần vùng làm việc tạm `/tmp` | **Tmpfs riêng**, không phải propagation | Bộ nhớ, quyền, kích thước, vòng đời |
| Container-in-container hay hệ thống điều phối cần nhận submount từ host | Có thể `rslave` hoặc `rshared` tùy topology | Mount namespace, driver, container security, node |
| Nhiều container chia sẻ dữ liệu file qua named volume | **Không cần** | Quyền, tính nhất quán ứng dụng, volume driver |

### Ví dụ: host automount thiết bị/disk

Giả sử host tạo một mount mới dưới `/srv/devices/disk-1` sau khi container agent đã chạy. Nếu agent chỉ cần nhìn thấy nội dung ổ đĩa, cấu hình `rslave` trên bind mount bao quanh thư mục cha thường là hướng xem xét trước `rshared`. Nhưng cần bảo đảm host source đã shared, quyền đọc có sẵn và agent được giới hạn không thể ghi hoặc tự tạo mount không cần thiết.

### Ví dụ: container quản lý mount cho host

Một số thành phần storage/CSI hoặc hệ thống điều phối cần tạo mount trong container để thành phần host nhìn thấy. Mẫu `rshared` có thể liên quan, nhưng làm tăng mức tin cậy dành cho container đó. Đây là một yêu cầu kiến trúc chuyên biệt, **không phải cấu hình nên áp dụng cho mọi container có volume**.

## 13. Bảo mật: rshared không phải cách sửa Permission denied

Một container có khả năng tạo mount mới có thể ảnh hưởng những namespace khác nếu được gắn kết theo `rshared`. Rủi ro bao gồm:

- **Đưa mount không mong muốn vào cây host**, làm thay đổi file nào được quan sát ở một đường dẫn.
- **Che nội dung đã có** bằng một mount con, khiến dịch vụ khác đọc nhầm filesystem hoặc mất khả năng truy cập tệp gốc.
- **Tăng khả năng tác động lên host** nếu container đồng thời được cấp `CAP_SYS_ADMIN`, `--privileged` hoặc truy cập Docker socket.
- **Lộ dữ liệu ngoài phạm vi dự kiến** nếu host tự mount thêm filesystem nhạy cảm dưới cây được chia sẻ sang container.
- **Tạo phụ thuộc vận hành khó chẩn đoán**: mount/unmount bên này ảnh hưởng tiến trình bên kia, cleanup và backup trở nên phức tạp.

Vì vậy:

1. Giữ `rprivate` mặc định nếu không có nhu cầu mount event thật sự.
2. Nếu chỉ cần nhận submount từ host, xem xét `rslave` trước `rshared`.
3. Giới hạn chính xác nguồn mount, chỉ cho read-only nếu ứng dụng không cần ghi.
4. Không cấp `--privileged` hoặc `CAP_SYS_ADMIN` chỉ để “thử xem có chạy không”; nếu thật sự cần, phải đánh giá quyền và cô lập môi trường.
5. Dùng mount topology và quy trình cleanup được tài liệu hóa, không thay shared/private của toàn bộ cây host.
6. Kiểm tra SELinux/AppArmor, user namespace, quyền UID/GID và filesystem riêng biệt; **propagation không thay thế những cơ chế này**.

Một bind mount `rshared,readonly` không đồng nghĩa container không thể gây hậu quả bất lợi ở mọi tình huống: cần hiểu cả khả năng tạo mount, recursive read-only, submount và quyền thực tế theo kernel.

## 14. Giới hạn nền tảng và các tình huống cần kiểm tra

### Docker Desktop trên macOS/Windows

Docker Desktop dùng Linux VM và cơ chế chia sẻ filesystem riêng giữa host và daemon. **Mount propagation không hoạt động giống Docker Engine trên Linux native và không được hỗ trợ cho bind mounts theo cách của Docker trên Linux host.**

Vì vậy bài lab nâng cao có `mount --make-rshared` không phải phép thử nên chạy trực tiếp trên macOS hoặc Windows host. Kể cả cấu hình `bind-propagation=rshared` được nhận, đừng kết luận chức năng truyền mount event có sẵn; thử trên Linux VM/host được phép nếu ứng dụng yêu cầu tính năng đó.

### Docker daemon từ xa

`source=/srv/share` được giải quyết **trên máy chạy Docker daemon**, không phải laptop gửi lệnh Docker CLI. Hãy kiểm tra:

```bash
docker context show
docker context ls
```

Nếu mount event được tạo trên laptop trong khi daemon ở server khác, container trên server sẽ không thể nhận nó qua bind mount của server chỉ nhờ propagation. Cần thiết kế storage/network hoặc chuyển việc mount sang đúng host.

### Rootless Docker và user namespaces

Rootless/userns giới hạn khả năng tạo/chỉnh mount trong namespace và ánh xạ quyền UID/GID. Một lệnh mount chạy với root trong container không chắc có quyền thao tác host; `CAP_SYS_ADMIN` bên trong namespace cũng không tương đương toàn quyền trên host.

Nếu ứng dụng cần topology mount đặc biệt, phải kiểm tra quyền, kernel và backend được phép. Không tắt rootless/user namespace chỉ để vượt qua lỗi mà không có đánh giá bảo mật.

### SELinux, AppArmor và quyền trên file

`:z`/`:Z` trong cú pháp bind mount trên một số host liên quan tới **SELinux relabeling**, không phải recursive/shared propagation dù cùng xuất hiện dưới dạng option trong `-v`. Chúng có thể làm thay đổi nhãn của đường dẫn host và không nên thử trên thư mục hệ thống.

Nếu file có trong container nhưng thao tác đọc/ghi bị từ chối, hãy kiểm tra permission/label/ACL, không chỉ propagation.

## 15. Quy trình chẩn đoán khi submount “không xuất hiện”

```mermaid
flowchart TD
    A["Submount không xuất hiện trong container"] --> B{"Host đã tạo mount con thật chưa?"}
    B -->|"Chưa, chỉ sửa file"| C["Không phải lỗi propagation: kiểm tra source/path/quyền"]
    B -->|"Có"| D["Xác nhận đúng host Docker daemon và thời điểm tạo mount"]
    D --> E["findmnt source trên host"]
    E --> F{"Source thuộc shared topology phù hợp?"}
    F -->|"Không"| G["Thiết kế mount source riêng trên Linux VM/host phù hợp"]
    F -->|"Có"| H["docker inspect: Propagation và Type"]
    H --> I{"Bind mount rslave/rshared?"}
    I -->|"Không"| J["Xác định cần nhận một chiều hay hai chiều"]
    I -->|"Có"| K["Kiểm tra mountinfo trong từng namespace"]
    K --> L{"Có sự kiện nhưng file vẫn không thấy?"}
    L -->|"Có"| M["Kiểm tra submount path, recursive bind, ro, ACL, SELinux"]
    L -->|"Không"| N["Xem kernel/driver/Desktop/rootless và logs"]
```

Bảng xử lý nhanh:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Host sửa file nhưng container không thấy | Sai bind source, đang mount đường dẫn khác, cache/file-sharing hoặc quyền | `docker inspect .Mounts`, kiểm tra đúng path và backend |
| Docker inspect báo `rprivate` | Mặc định của bind mount, chưa yêu cầu propagation khác | Không đổi nếu chỉ cần file sharing; nếu cần mount event, thiết kế yêu cầu |
| Docker inspect báo `rslave` nhưng submount mới không xuất hiện | Host source không shared, mount event tạo sai namespace/host hoặc nền tảng không hỗ trợ | `findmnt` trên đúng daemon host, `mountinfo` hai phía |
| Submount có sẵn trước container thì thấy, submount gắn sau thì không | Recursive bind lấy mount có sẵn; propagation không nhận mount mới | Phân biệt `bind-recursive` và `bind-propagation` |
| Docker báo bind source không tồn tại | `--mount` cần đường dẫn có sẵn | Tạo đúng source được phép, kiểm tra tên/path/daemon |
| `Permission denied` khi đọc file | UID/GID, ACL, LSM, quyền parent hoặc mount restrictions | `id`, `ls -ln`, `stat`, SELinux/audit; không đổi propagation |
| `Read-only file system` khi ghi | `readonly`/`ro` hoặc submount read-only | `.Mounts[].RW`, mountinfo, recursive read-only |
| Container không mount được tmpfs con | Thiếu quyền mount/capability, seccomp hoặc giới hạn namespace | Đánh giá yêu cầu thật; không tự động cấp privileged |
| `rshared` không hoạt động trên Docker Desktop | Nền tảng không hỗ trợ mount propagation như Linux host native | Chuyển lab sang Linux VM/host hỗ trợ |
| Container thấy mount mới nhưng host không thấy mount từ container | Có thể đang dùng `rslave`, hành vi một chiều đúng thiết kế | Kiểm tra hướng mong muốn; chỉ dùng `rshared` nếu thực sự cần |
| `findmnt` thấy private tại source | Source chưa có shared peer group để phát event upstream | Provision mount source riêng theo quyền quản trị |
| Mount con biến mất sau cleanup | Unmount event đã lan truyền hoặc mount đã được tháo | Ghi log thời điểm/namespace, kiểm tra topology và quyền thao tác |

### Bộ lệnh thu thập bằng chứng

```bash
# Các lệnh đọc trạng thái trên Docker client.
docker context show
docker ps -a
docker inspect CONTAINER --format '{{json .Mounts}}'

# Trên Linux host chạy daemon.
findmnt -T /PATH/ON/HOST -o TARGET,SOURCE,FSTYPE,PROPAGATION

# Trong container nếu còn chạy và có shell.
docker exec CONTAINER sh -c 'cat /proc/self/mountinfo'
```

Trước khi thu thập log công khai, kiểm tra output có tiết lộ đường dẫn nội bộ, tài nguyên gắn mount hoặc dữ liệu nhạy cảm hay không. Khi cần đối chiếu hai container, ghi lại cùng thời điểm, Docker context, mount source và stage của thao tác mount.

## 16. Bài tập và câu hỏi tự kiểm tra

**Bài 1 – File hay mount event?** Host có thư mục `/srv/share` bind vào container `/data` với chế độ `rprivate`. Host sửa `/srv/share/readme.txt`, container thấy nội dung mới. Điều này có mâu thuẫn với `rprivate` không? Vì sao?

**Bài 2 – Chọn chiều truyền.** Một container agent chỉ cần đọc các filesystem mà host gắn thêm vào `/srv/devices/*` sau khi agent chạy. Nên cân nhắc `rslave` hay `rshared` trước? Những điều kiện nào phải có trên host?

**Bài 3 – Mount từ container.** Một phần mềm trong container cần tạo mount dưới bind source và muốn host nhìn thấy mount mới đó. `rslave` có bảo đảm không? Ngoài propagation, phải đánh giá những quyền và rủi ro nào?

**Bài 4 – Submount trước và sau.** Host đã gắn tmpfs vào `/srv/share/a` **trước** khi container được tạo. Container `rprivate` vẫn thấy dữ liệu tmpfs. Sau khi container chạy, host gắn tmpfs khác vào `/srv/share/b` và container không thấy. Hãy giải thích vai trò của recursive bind và propagation.

**Bài 5 – Sai nơi kiểm tra.** Docker CLI chạy trên laptop Windows, daemon nằm trong Linux VM trên máy từ xa. Bạn mount một ổ đĩa vào laptop rồi yêu cầu bind source của daemon là `/mnt/disk`. Tại sao container không tự nhìn thấy ổ laptop đó?

**Bài 6 – Tmpfs.** Một ứng dụng cần `/run/cache` tạm, không giữ sau khi container bị thay thế. Bạn chọn Docker `type=tmpfs` hay bind mount `rshared`? Vì sao?

**Bài 7 – Quyền đọc.** Một bind mount đã `rshared` nhưng app vẫn bị `Permission denied` khi mở file. Những cơ chế nào cần kiểm tra trước khi thay propagation hoặc cấp `--privileged`?

**Bài 8 – Linux VM lab.** Trong thí nghiệm `prop-private`/`prop-slave`, vì sao phải tạo mount trên host **sau** khi hai container đã chạy? Nếu chỉ tạo file mới ở source, bài lab còn phân biệt được hai chế độ không?

**Bài 9 – Read-only submount.** Một bind mount được gắn `readonly` và có submount đã tồn tại. Vì sao phải quan sát cả submount và kernel support thay vì kết luận mọi đường dẫn bên dưới đều không ghi được?

### Đáp án định hướng

1. Không. File sharing là truy cập cùng filesystem, `rprivate` chỉ ngăn propagation của mount/unmount events.
2. `rslave` thường phù hợp hơn vì chỉ cần host → container. Source host phải thuộc shared topology thích hợp, Docker/host hỗ trợ và quyền đọc nội dung đủ dùng.
3. `rslave` không gửi ngược sự kiện từ slave tới master. `rshared` có thể cần, nhưng phải đánh giá quyền tạo mount, khả năng tác động host và bảo mật.
4. Submount có sẵn được recursive bind đưa vào; submount mới cần propagation. Đây là hai cơ chế độc lập.
5. Bind source thuộc filesystem **host của daemon**; mount của laptop không tự được truyền qua network/context tới daemon từ xa.
6. Dùng `type=tmpfs`: đây là nơi lưu dữ liệu tạm, còn `rshared` là chế độ truyền sự kiện mount và không tạo persistence.
7. UID/GID, mode, ACL, mount `ro`, SELinux/AppArmor, userns và filesystem backend.
8. Để thực sự quan sát mount event phát sinh sau khi bind; tạo file mới chỉ là file sharing nên cả `rprivate` lẫn `rslave` đều có thể thấy.
9. Recursive read-only cho submount có điều kiện kernel/driver; cần kiểm tra mountinfo, cấu hình `bind-recursive` và quyền ghi thực tế.

## Ghi nhớ

**Mount propagation là quy tắc truyền sự kiện gắn/tháo mount giữa các mount namespace, không phải cơ chế đồng bộ file.** Với Docker bind mount, `rprivate` là mặc định và đủ cho phần lớn ứng dụng đọc/ghi file trên host. `rslave` dùng khi một container phải **nhận submount mới từ host**; `rshared` có thể dùng khi cần **truyền sự kiện cả hai chiều**, nhưng rủi ro và yêu cầu vận hành lớn hơn.

Một cấu hình đúng đòi hỏi **source host có topology mount phù hợp**, đúng Docker daemon/context, hỗ trợ nền tảng và quyền bảo mật. Kiểm chứng bằng `docker inspect`, `findmnt`, `/proc/self/mountinfo` và một mount event thực tế có kiểm soát, không suy luận từ việc nhìn thấy file mới. Phân biệt thêm `bind-recursive`, `readonly` và Docker `tmpfs` để tránh nhầm giữa topology mount, quyền truy cập và vòng đời dữ liệu.

Khi triển khai Docker/Compose cho production, chỉ thay propagation mặc định nếu có yêu cầu rõ ràng và đã kiểm thử trên nền tảng đích. Đối với lưu trữ ứng dụng thông thường, hãy chọn named volume, bind mount hoặc tmpfs theo nhu cầu dữ liệu; giải quyết quyền UID/GID, kiểm soát resource và backup riêng, thay vì dùng `rshared` như một cấu hình “sửa mọi lỗi mount”.
