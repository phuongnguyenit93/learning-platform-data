# Sao chép tệp kiểm tra bằng docker cp

Khi xử lý sự cố Docker, kỹ sư thường cần **lấy một file kết quả kiểm tra, file cấu hình hoặc log của ứng dụng từ container ra máy đang chạy Docker CLI** để xem, đối chiếu và gửi cho người phụ trách. Đôi khi ta cũng cần đưa một file kiểm thử nhỏ vào container để xác minh cách ứng dụng đọc cấu hình. Lệnh `docker cp` đáp ứng nhu cầu này mà không đòi hỏi phải cài thêm `scp` hay `ssh` vào image và có thể làm việc cả với **container đang chạy hoặc đã dừng**.

Bài này thuộc chương **Kiểm tra và nhật ký** của module Docker, nơi người học kết hợp Docker Engine, container, filesystem, volume, mạng và quy trình vận hành để tìm nguyên nhân lỗi bằng bằng chứng thực tế. Trọng tâm là sử dụng `docker cp` đúng hướng, đọc hiểu hành vi với tệp/thư mục, kiểm tra quyền truy cập và lựa chọn cách thu thập bằng chứng phù hợp.

> **Phạm vi:** Các bài thực hành dùng Linux container `busybox:1.36`. Đa số lệnh Docker CLI dùng được trên Linux, macOS hoặc Windows có Docker Desktop; các lệnh thao tác thư mục ở host như `mkdir -p`, `tar` và `sha256sum` bên dưới là cú pháp Bash/Linux/WSL. Dùng đường dẫn phù hợp khi chạy PowerShell hoặc CMD.

## 1. Docker cp làm được gì?

`docker cp` (*copy*) sao chép **file hoặc thư mục** theo hai chiều:

1. **Container → máy chạy Docker CLI:** lấy log, report, file cấu hình hoặc artifact kiểm thử.
2. **Máy chạy Docker CLI → container:** đưa file cấu hình mẫu, script hỗ trợ chẩn đoán hoặc dữ liệu test vào filesystem của một container đã tồn tại.

```mermaid
flowchart LR
    L["Máy chạy Docker CLI<br/>./results/check.txt"] <-->|"docker cp"| D["Docker Engine API"]
    D <-->|"truy cập filesystem container"| C["Container<br/>/work/check.txt"]
    D -. "Docker context có thể kết nối từ xa" .-> R["Engine tại máy khác hoặc Docker Desktop VM"]
```

**Lưu ý:** Đường dẫn file *local* là đường dẫn tại nơi **Docker CLI được gọi**. Khi context trỏ tới một Docker daemon trên máy khác, `docker cp` vẫn sao chép giữa **máy có CLI** và container trên Engine đích thông qua Docker API. Không mặc định hiểu đường dẫn `./results` là thư mục trên server remote.

So sánh nhanh với những thao tác thường đi cùng:

| Lệnh/cơ chế | Vai trò | Khi nên dùng |
| --- | --- | --- |
| `docker cp` | Sao chép tệp/thư mục giữa local CLI và container hiện có | Thu thập bằng chứng, thử file cấu hình, lấy report nhỏ |
| `docker exec` | Chạy lệnh **trong container đang chạy** | Đọc file bằng `cat`, tính checksum, kiểm tra tiến trình |
| `docker logs` | Đọc stdout/stderr do logging driver ghi nhận | Xem log ứng dụng ghi ra console |
| `docker inspect` | Đọc metadata và cấu hình container | Xác minh đường dẫn mount, trạng thái, image, logging driver |
| `COPY` trong Dockerfile | Thêm file vào **image trong lúc build** | Đóng gói chương trình và tài nguyên cố định của image |
| Bind mount / Docker volume | Gắn storage cho container sử dụng và lưu bền vững | File cần cập nhật thường xuyên, dữ liệu cần tồn tại sau recreate |

`docker cp` thao tác với **filesystem của một container cụ thể**; nó không tự thay đổi image gốc hoặc Dockerfile. Nếu container bị xóa và tạo lại từ image cũ, những thay đổi chỉ nằm trong writable layer của container cũ sẽ không đi theo container mới.

## 2. Cú pháp và cách nhận biết đường dẫn

### 2.1. Sao chép hai chiều

```bash
# Từ container ra máy có CLI
docker cp CONTAINER:/duong/dan/trong/container ./duong-dan-tren-host

# Từ máy có CLI vào container
docker cp ./tep-tren-host CONTAINER:/duong/dan/trong/container
```

Có thể dùng tên container hoặc ID container; `docker container cp` là cách viết đầy đủ của `docker cp`.

```text
docker cp [OPTIONS] CONTAINER:SRC_PATH DEST_PATH
docker cp [OPTIONS] SRC_PATH CONTAINER:DEST_PATH
```

Các quy tắc:

- **`CONTAINER:PATH`** biểu thị path ở trong container; dấu hai chấm `:` phân định tên container và đường dẫn.
- Path của container được tính từ root filesystem `/`. Có thể viết `demo:/tmp/result.txt` hoặc `demo:tmp/result.txt`; trong thực hành nên luôn viết dấu `/` để dễ hiểu.
- Path local có thể là đường dẫn tuyệt đối hoặc tương đối với thư mục hiện tại của terminal chạy Docker CLI.
- Khi tên file local chứa dấu `:`, viết đường dẫn tường minh bằng `./` hoặc path tuyệt đối để tránh bị phân tích thành `CONTAINER:PATH`.
- Với đường dẫn Windows dạng `C:\...`, hãy dùng đường dẫn theo terminal và Docker context đang sử dụng; đừng ghép cú pháp đường dẫn Linux và Windows tùy ý.
- **Container có thể đang chạy hoặc đã dừng**. Điều kiện quan trọng là đối tượng container vẫn còn tồn tại; `docker rm` đã xóa nó thì không thể lấy file từ container đó nữa.

### 2.2. Những trường hợp thường gặp

| Mục đích | Lệnh mẫu | Kết quả |
| --- | --- | --- |
| Lấy một report | `docker cp app:/work/report.txt ./report.txt` | File `report.txt` ở local |
| Lấy file vào thư mục đã có | `docker cp app:/work/report.txt ./reports/` | `./reports/report.txt` |
| Đưa config vào container | `docker cp ./test.json app:/work/test.json` | File tại `/work/test.json` của container |
| Sao chép toàn bộ thư mục | `docker cp app:/work/reports ./backup/` | Nếu `./backup/` có sẵn, nhận `./backup/reports` |
| Sao chép **nội dung** thư mục | `docker cp app:/work/reports/. ./backup/` | Đặt các mục nằm trong `reports` trực tiếp vào `./backup` |

Trước khi chạy các ví dụ có đích kết thúc bằng `/`, phải bảo đảm thư mục đích thực sự đã tồn tại. `docker cp` **không tự tạo mọi thư mục cha**.

## 3. Thực hành đầy đủ: từ container ra host rồi sao chép lại

Bài thực hành dưới đây chỉ tạo một container BusyBox riêng và các file kiểm thử giả lập. Không chạm vào dữ liệu production.

### Bước 1 — Tạo container đang chạy và một file báo cáo

```bash
docker run -d --name docker-cp-lab busybox:1.36 sleep 3600
docker exec docker-cp-lab mkdir -p /work/reports
docker exec docker-cp-lab sh -c 'echo result=ok > /work/reports/check.txt'
docker exec docker-cp-lab cat /work/reports/check.txt
```

Dòng cuối kỳ vọng in:

```text
result=ok
```

Lệnh `docker exec` chỉ để **tạo nguồn dữ liệu có thể kiểm chứng**. `docker cp` không đòi hỏi container phải cài `cat`, `tar` hoặc bất kỳ công cụ sao chép riêng nào.

### Bước 2 — Chép file kiểm tra ra host

```bash
docker cp docker-cp-lab:/work/reports/check.txt ./check-from-container.txt
```

Đây là chiều **container → local**. Sau lệnh, terminal đang đứng trong thư mục nào thì file `check-from-container.txt` được tạo ở thư mục đó (nếu có quyền ghi). Kiểm tra nội dung:

```bash
cat ./check-from-container.txt
```

Với PowerShell, có thể dùng `Get-Content .\check-from-container.txt` để xem nội dung thay cho `cat` trên Bash.

### Bước 3 — Chép một file local ngược vào container

```bash
docker cp ./check-from-container.txt docker-cp-lab:/work/reports/roundtrip.txt
docker exec docker-cp-lab cat /work/reports/roundtrip.txt
```

Đây là chiều **local → container**. Đích `/work/reports` đã tồn tại từ bước 1, nên Docker có thể tạo file `roundtrip.txt`. Nội dung kỳ vọng vẫn là `result=ok`.

Muốn chắc chắn byte không bị thay đổi khi sao chép, có thể đối chiếu SHA-256:

```bash
sha256sum ./check-from-container.txt
docker exec docker-cp-lab sha256sum /work/reports/roundtrip.txt
```

Hai mã hash phải giống nhau nếu nội dung giống hệt. Các hệ Windows có thể kiểm tra file host bằng `Get-FileHash -Algorithm SHA256 .\check-from-container.txt`. Việc kiểm tra hash đặc biệt hữu ích với file nhị phân, report lớn hoặc artifact cần lưu làm bằng chứng.

### Bước 4 — Thử chép từ container đã dừng

```bash
docker stop docker-cp-lab
docker ps -a --filter name=docker-cp-lab
docker cp docker-cp-lab:/work/reports/check.txt ./check-from-stopped.txt
```

Container đã `exited` nhưng chưa bị xóa; `docker cp` vẫn có thể sao chép file nằm trong filesystem của nó. Đây là công cụ rất hữu ích khi ứng dụng crash: `docker exec` không chạy được trong container đã dừng, còn `docker cp` vẫn có thể lấy log file, cấu hình hoặc crash artifact nếu file đó còn tồn tại và có thể truy cập.

Sau khi lưu đủ bằng chứng, dọn container demo:

```bash
docker rm docker-cp-lab
```

Giữ hoặc xóa các file host `check-from-container.txt` và `check-from-stopped.txt` theo nhu cầu bài tập; Docker không tự xóa file đã được sao chép ra ngoài.

## 4. Quy tắc sao chép file và thư mục: dễ nhầm nhất

Sự tồn tại của đường dẫn đích, loại đối tượng nguồn và hậu tố `/.` ở cuối đường dẫn thư mục nguồn quyết định Docker đặt dữ liệu vào đâu. Thay vì đoán, hãy kiểm tra cây thư mục đích trước khi sao chép.

### 4.1. Nguồn là file

Giả sử nguồn `docker-cp-lab:/work/reports/check.txt` là file:

| Đích local | Hành vi |
| --- | --- |
| `./result.txt` chưa tồn tại, thư mục cha đã có | Tạo file mới `result.txt` |
| `./result.txt` đã là file | **Ghi đè** nội dung file đích |
| `./backup/` đã là thư mục | Đặt file vào `./backup/check.txt` |
| `./missing/` chưa tồn tại, kết thúc bằng `/` | **Lỗi**, vì yêu cầu đích là thư mục có sẵn |
| `./missing/sub/result.txt` và `./missing` chưa có | **Lỗi**, vì Docker không tạo các thư mục cha còn thiếu |

**Không sao chép file kiểm thử vào đường dẫn chứa dữ liệu quan trọng mà không kiểm tra trước:** `docker cp` có thể ghi đè file cùng tên ở đích. Cần tạo một thư mục riêng cho bằng chứng.

### 4.2. Nguồn là thư mục

Giả sử trong container có:

```text
/work/reports/
└── check.txt
```

Khi đích là **thư mục đã tồn tại**, hai lệnh khác nhau:

```bash
# Chép cả thư mục reports vào trong thư mục backup có sẵn
docker cp docker-cp-lab:/work/reports ./backup/

# Chép các mục BÊN TRONG reports vào backup
docker cp docker-cp-lab:/work/reports/. ./backup/
```

Kết quả:

```text
# Lệnh 1:
./backup/reports/check.txt

# Lệnh 2:
./backup/check.txt
```

Các lệnh này minh họa quy tắc đường dẫn, **không cần chạy sau khi đã xóa `docker-cp-lab` ở mục 3**. Nếu muốn thử, hãy tạo lại container và thư mục chứa file như bước 1, đồng thời tạo sẵn thư mục local `backup`.

Với nguồn là thư mục và đích **chưa có** nhưng thư mục cha đã có, Docker tạo thư mục đích và chép **nội dung** nguồn vào đó. Nếu đích đã là file thì không thể sao chép cả thư mục vào file, nên lệnh báo lỗi.

> **Quy tắc cần nhớ:** `/.` ở **cuối đường dẫn nguồn là thư mục** có nghĩa “chỉ chép nội dung bên trong”. Dấu `/` cuối đường dẫn một mình không thể thay cho `/.`.

## 5. Quyền sở hữu, quyền truy cập và symbolic link

### 5.1. UID, GID và mode của file

Mặc định, `docker cp` sao chép đệ quy đối với thư mục và cố gắng bảo toàn permissions, nhưng **quyền sở hữu được gán theo phía đích**:

- **Local → container:** file mới thường mang UID/GID của `root` ở phía container.
- **Container → local:** file mới thường mang UID/GID của người chạy `docker cp` tại local.
- Cờ `-a`/`--archive` cố gắng **giữ UID/GID theo nguồn** thay vì mặc định theo đích; kết quả có thể còn phụ thuộc quyền, user namespace, rootless Docker và filesystem.

Ví dụ:

```bash
docker cp -a docker-cp-lab:/work/reports/check.txt ./check-preserve-owner.txt
docker cp -a ./check-from-container.txt docker-cp-lab:/work/reports/preserved.txt
```

**Cẩn trọng:** Những lệnh trên đòi hỏi container demo còn tồn tại. Đặt quyền sở hữu theo UID/GID nguồn có thể khiến ứng dụng chạy user không phải root không đọc/ghi được file; giữ nguyên owner không phải lúc nào cũng đúng với mục tiêu vận hành. Kiểm tra bằng `ls -ln` hoặc `stat` trên Linux; với Docker Desktop và host Windows/macOS, quyền sở hữu hiển thị có thể chịu ảnh hưởng của lớp filesystem và cơ chế chia sẻ file.

### 5.2. Symbolic link và -L

Mặc định, nếu `SRC_PATH` là symbolic link, Docker sao chép **liên kết**, không tự sao chép nội dung file mà liên kết trỏ tới. Khi muốn **theo liên kết ở đường dẫn nguồn**, dùng:

```bash
docker cp -L docker-cp-lab:/work/current-report.txt ./actual-report.txt
```

Ví dụ giả định `/work/current-report.txt` là symlink dẫn tới file thật. Trước khi dùng `-L`, kiểm tra liên kết trỏ đến đâu để tránh vô tình đọc dữ liệu ngoài phạm vi mong muốn. Việc sao chép một thư mục chứa symlink cũng cần phân biệt **file liên kết** với **file đích của liên kết** khi kiểm tra kết quả.

## 6. Sao chép bằng luồng tar qua stdin/stdout

Ngoài đường dẫn thông thường, `docker cp` hỗ trợ ký hiệu `-` để làm việc với **luồng tar archive**:

- `docker cp CONTAINER:SOURCE -`: ghi archive tar ra **stdout**.
- `docker cp - CONTAINER:DEST_DIR`: đọc archive tar từ **stdin** và giải nén vào thư mục đích trong container.

Trên Bash/Linux/WSL, có thể liệt kê thành phần archive mà không ghi ra đĩa:

```bash
docker cp docker-cp-lab:/work/reports - | tar -tf -
```

Để đưa nhiều file local trong thư mục `./samples` vào `/work/reports` đã tồn tại:

```bash
tar -cf - -C ./samples . | docker cp - docker-cp-lab:/work/reports
```

Những lệnh này cần tạo container và các thư mục trước, cùng công cụ `tar` trên máy local. **Đường dẫn đích trong container phải là thư mục** khi Docker đọc tar từ stdin.

Một ví dụ lấy một file để lọc nội dung:

```bash
docker cp docker-cp-lab:/work/reports/check.txt - | tar -xOf -
```

`docker cp ... -` **không xuất ra text thô của file**. Nó xuất archive tar; vì thế không nối trực tiếp vào `grep` hoặc lưu ra `.txt` mà quên giải nén. Khi ghi tar ra file trên Windows PowerShell phiên bản cũ, thao tác redirection binary có thể làm sai byte; nên dùng terminal hỗ trợ luồng binary an toàn hoặc công cụ tar thích hợp.

**Bảo mật khi giải nén:** Archive lấy từ một container chưa đáng tin cậy có thể chứa tên file, quyền và symlink không mong muốn. Xem danh sách với `tar -tf -`, chỉ giải nén vào thư mục cách ly và kiểm tra đường dẫn để tránh ghi đè hoặc tạo file sai vị trí.

## 7. Khi nào docker cp phù hợp và khi nào nên dùng cơ chế khác?

### 7.1. Thu thập log hoặc file kiểm tra sau lỗi

Giả sử ứng dụng viết log ở `/var/log/myapp/diagnostic.log` bên trong filesystem container. Nếu container đã dừng:

```bash
docker ps -a
docker cp failed-app:/var/log/myapp/diagnostic.log ./diagnostic.log
```

Lệnh chỉ có tác dụng nếu container `failed-app` vẫn còn và file thực sự tồn tại ở đường dẫn đó. Khi ứng dụng ghi log ra **stdout/stderr**, `docker logs failed-app` thường phù hợp hơn. Không nên đoán mọi log của Docker đều nằm trong `/var/log` của container: logging driver có thể lưu và chuyển log ở tầng Docker Engine.

### 7.2. Đọc file khi không có shell trong image

Một image tối giản hoặc distroless có thể không có `sh`, `cat` hay `tar`, nên `docker exec CONTAINER sh` thất bại. Nếu biết đúng đường dẫn, `docker cp` có thể lấy file ra để đọc bằng công cụ **ở host**, miễn container và file còn truy cập được.

Trường hợp này rất hữu ích khi kiểm tra cấu hình không nhạy cảm hoặc report do ứng dụng xuất ra. Đừng thêm shell/debug tools vào image production chỉ để thực hiện một lần sao chép file.

### 7.3. Sao chép file không thay thế volume hoặc bind mount

`docker cp` là thao tác **một lần**: sau khi copy, việc sửa file phía host không tự thay đổi bản đã chép vào container, và ngược lại. Với dữ liệu cần dùng lâu dài:

| Nhu cầu | Cơ chế phù hợp hơn |
| --- | --- |
| Đưa code và file tĩnh cố định vào image | Dockerfile `COPY` + build image |
| Chia sẻ thư mục host với container trong phát triển | Bind mount |
| Dữ liệu ứng dụng tồn tại sau khi xóa/recreate container | Named volume hoặc storage bền vững phù hợp |
| Cấp file chứa secret trong hệ triển khai hỗ trợ | Secret/config management với quyền phù hợp |
| Sao lưu một volume | Quy trình backup volume có tính nhất quán và kiểm tra restore |
| Lấy một file lỗi cụ thể để điều tra | `docker cp` |

Nếu container có mount ở `/data`, nên xem `docker inspect` trường `Mounts` để biết dữ liệu nằm trên volume hay bind mount. `docker cp` **không phải công cụ sao lưu dữ liệu volume đáng tin cậy**: Docker có những giới hạn khi sao chép từ một số mount do người dùng tạo, đường dẫn đặc biệt hoặc pseudo filesystem như `/proc`, `/sys`, `/dev` và `tmpfs`. Với dữ liệu cần sao lưu nhất quán, hãy dùng phương án backup dành cho volume và cơ sở dữ liệu tương ứng.

### 7.4. Docker Compose

Nếu đang quản lý ứng dụng nhiều service bằng Compose, có lệnh tương đương nhận **tên service**:

```bash
docker compose cp api:/app/reports/check.txt ./check.txt
docker compose cp ./test-config.json api:/app/config/test-config.json
```

Ví dụ giả định service `api` và các đường dẫn đã tồn tại phù hợp. Khi một service có nhiều replica, tùy chọn `--index` giúp chọn instance cần sao chép. `docker cp` thông thường nhận **tên hoặc ID container cụ thể**, nên cần phân biệt tên service Compose với tên container thực tế.

## 8. Xử lý lỗi và giới hạn thường gặp

| Hiện tượng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `No such container` | Sai tên/ID; container đã bị xóa; đang dùng Docker context khác | `docker ps -a`, `docker context show` |
| `Could not find the file ... in container` | Đường dẫn bên trong container sai hoặc file không tồn tại | Kiểm tra path, image, biến cấu hình và nơi ứng dụng thực sự ghi |
| `No such file or directory` ở host | File nguồn local không tồn tại, thư mục cha của đích chưa có | Kiểm tra thư mục terminal, chuẩn bị thư mục đích |
| `destination directory must exist` | Đích có dấu `/` nhưng chưa phải thư mục hiện hữu | Tạo thư mục đích trước khi copy |
| File vào nhầm `backup/reports` thay vì `backup` | Chép thư mục nguồn không có hậu tố `/.` | Dùng đúng cấu trúc đường dẫn; kiểm tra cây file trước/sau |
| File bị ghi đè | File cùng tên đã có ở đích | Chọn tên file khác, tạo thư mục riêng, sao lưu đích trước |
| `permission denied` | Quyền của local/Engine hoặc đích; filesystem chỉ đọc; user namespace | Kiểm tra `docker info`, quyền, UID/GID, mount và loại filesystem |
| File trong container có owner `root` | Mặc định copy vào container đặt owner theo phía đích | Kiểm tra user chạy ứng dụng, điều chỉnh owner bằng quy trình phù hợp hoặc `-a` khi có chủ đích |
| Symlink được chép thay vì nội dung đích | Mặc định không follow symlink ở nguồn | Kiểm tra `readlink`, cân nhắc `-L` |
| File host có nội dung tar khó đọc | Dùng `docker cp ... -` và xem stdout như text | Pipe qua `tar` để đọc/extract archive |
| Copy ở Docker context remote không thấy file mong đợi | Hiểu nhầm path local là path trên server Engine | Xác nhận file nằm tại máy chạy CLI và context đúng |
| Không lấy được `/proc` hoặc mount đặc biệt | Một số pseudo filesystem, tmpfs, user mounts bị giới hạn | Dùng cách kiểm tra thích hợp, chẳng hạn `docker exec` + công cụ đọc/tar khi hỗ trợ |

Để định vị lỗi, nên đi theo thứ tự: **đúng Docker context → đúng container → đúng path nguồn → đúng loại đích (file/thư mục) → đủ quyền → kiểm tra nội dung sau copy**. Cách này giúp tránh can thiệp vào image hoặc Dockerfile khi vấn đề thực ra chỉ là đường dẫn.

## 9. Bảo vệ bằng chứng và dữ liệu nhạy cảm

Một file được đưa ra khỏi container có thể chứa **token, password, dữ liệu khách hàng, thông tin nội bộ, địa chỉ dịch vụ và đường dẫn hệ thống**. Trước khi lưu hoặc gửi file:

1. Xác định đây là file nào, nguồn ở container/Engine nào và thời điểm thu thập.
2. Ưu tiên sao chép **đúng file cần điều tra**; tránh copy toàn bộ filesystem hoặc thư mục chứa secret.
3. Chọn thư mục host có quyền truy cập phù hợp; không để báo cáo nhạy cảm trong repository hoặc thư mục chia sẻ công khai.
4. Nếu cần xác minh tính toàn vẹn, ghi lại checksum SHA-256, kích thước file và ngữ cảnh thu thập; không tự chỉnh sửa bản gốc dùng làm bằng chứng.
5. Với file nhị phân hoặc archive, dùng công cụ đọc phù hợp; tránh xem stream tar là văn bản hoặc giải nén dữ liệu không tin cậy vào thư mục có tài liệu quan trọng.

`docker cp` cần quyền truy cập Docker Engine, mà trên nhiều cài đặt quyền đó có thể tương đương đặc quyền rất cao ở host. Không mở quyền Docker socket cho mọi người chỉ để sao chép file và không sử dụng container production để thử ghi đè cấu hình khi chưa có quy trình triển khai.

## 10. Câu hỏi tự kiểm tra và bài tập

### Bài tập thực hành

Trên một Docker Engine được phép sử dụng:

1. Tạo container `docker-cp-lab` và file `/work/reports/check.txt` theo mục 3. Xác minh nội dung bằng `docker exec`.
2. Sao chép file ra host, ghi lại nội dung và SHA-256. Sao chép bản đó vào container dưới một tên mới rồi so sánh checksum.
3. Tạo thư mục local `backup`. Dự đoán đường dẫn kết quả khi dùng `docker cp docker-cp-lab:/work/reports ./backup/` và `docker cp docker-cp-lab:/work/reports/. ./backup/`. Kiểm tra sự khác nhau.
4. Dừng container, thử sao chép lại file khi container ở trạng thái `exited` và giải thích vì sao vẫn thực hiện được.
5. Thử `docker cp docker-cp-lab:/work/reports/check.txt - | tar -tf -` trên Bash/Linux/WSL để quan sát `-` biểu thị archive tar, không phải text thuần.
6. Dọn container `docker-cp-lab`; giữ file bằng chứng cần thiết ở host, tránh để lại file/thư mục dùng thử không cần thiết.

### Câu hỏi suy luận

1. `docker cp` khác `docker exec` và Dockerfile `COPY` ở giai đoạn nào trong vòng đời container?
2. Vì sao `docker cp` vẫn có thể lấy file từ container đã `exited`, trong khi `docker exec` không thể thực thi lệnh trong container đã dừng?
3. Nêu sự khác nhau giữa `/reports` và `/reports/.` khi nguồn là thư mục và đích đã tồn tại.
4. Nếu một file được copy vào container có owner `root` nhưng ứng dụng chạy UID 10001, bạn cần kiểm tra điều gì trước khi sửa?
5. Khi sao chép một symlink, tại sao kết quả mặc định có thể không giống file thật mà nó trỏ tới? `-L` tác động thế nào?
6. Vì sao `docker cp CONTAINER:/file -` không thể trực tiếp coi là dòng văn bản thuần?
7. Lý do gì khiến `docker cp` không nên là chiến lược duy nhất để sao lưu database volume hoặc cấp cấu hình cho service production?
8. Khi dùng Docker context từ xa, file `./backup/check.txt` được lưu tại máy có CLI hay máy chạy Engine?

## Tài liệu tham khảo

- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): cú pháp, trạng thái container, copy file/thư mục, quyền sở hữu, symbolic link, stream tar và các trường hợp đặc biệt.
- [Docker CLI — docker compose cp](https://docs.docker.com/reference/cli/docker/compose/cp/): sao chép theo tên service và chọn replica.
- [Docker CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): chạy lệnh trong container đang hoạt động.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): xem log stdout/stderr của ứng dụng.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): metadata container, mount và trạng thái.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): dữ liệu bền vững và phương án sao lưu volume.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): chia sẻ dữ liệu giữa host và container.
