# Chọn người dùng và nhóm chạy tiến trình bằng --user

Khi tạo container, Docker cần biết **tiến trình bên trong chạy với danh tính nào**. Nếu image không đặt người dùng mặc định, tiến trình của Linux container thông thường chạy với UID `0` (`root`). Điều đó thuận tiện cho thao tác quản trị nhưng thường không cần thiết đối với một API, worker hay tác vụ xử lý dữ liệu. Tùy chọn `--user` của `docker run` cho phép chọn UID và GID trước khi khởi động tiến trình.

Chọn người dùng phù hợp là một phần của cấu hình runtime và bảo mật Docker: ứng dụng cần đủ quyền đọc mã, cấu hình và ghi đúng thư mục dữ liệu, trong khi hạn chế quyền thay đổi những thành phần khác. Kỹ thuật này liên quan trực tiếp tới Dockerfile, image, volume, bind mount, Compose, BuildKit và quá trình vận hành. Cần hiểu cả **quyền Linux**, **quyền truy cập filesystem** lẫn **ranh giới của container** để tránh lỗi `Permission denied` hoặc lạm dụng quyền `root`.

Sau bài này, bạn có thể:

- Giải thích UID, GID, nhóm bổ sung và tác dụng của `docker run --user` hoặc `-u`.
- Chọn người dùng theo tên hoặc UID/GID số, kiểm tra danh tính thực tế của tiến trình.
- Đặt mặc định bằng `USER` trong Dockerfile và ghi đè có chủ đích ở runtime.
- Dùng `user:` trong Docker Compose và `docker exec --user` khi chẩn đoán.
- Xử lý quyền ghi với bind mount, named volume, filesystem chỉ đọc và user namespace.
- Áp dụng nguyên tắc quyền tối thiểu mà không nhầm `--user` với rootless Docker hay cơ chế cách ly toàn diện.

## 1. UID, GID và quyền file trong Linux container

Trên Linux, kernel kiểm tra quyền chủ yếu theo **mã người dùng (UID)**, **mã nhóm (GID)** và các quyền khác được cấp cho tiến trình. Tên như `appuser` hoặc `appgroup` là cách biểu diễn thân thiện, thường được ánh xạ sang ID trong `/etc/passwd` và `/etc/group` của image.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| UID | Định danh người dùng của tiến trình | `0` (root), `10001` (người dùng ứng dụng) |
| Primary GID | Nhóm chính của tiến trình | `10001` |
| Supplementary GIDs | Các nhóm bổ sung có thể được cấp quyền truy cập | `20000` cho thư mục chia sẻ |
| File owner và group | Chủ sở hữu và nhóm của một file/thư mục | `10001:10001` |
| Mode bits | Quyền đọc, ghi, thực thi đối với owner/group/others | `750`, `640` |

Ví dụ một thư mục sở hữu bởi UID `10001`, GID `10001` với quyền `750` cho phép chủ sở hữu đọc/ghi/truy cập thư mục, thành viên cùng nhóm đọc/truy cập, còn người dùng khác không truy cập được. Với thư mục, bit **execute** cho phép đi qua đường dẫn; chỉ có quyền write mà không có execute thường chưa đủ để tạo file bên trong.

Tên hiển thị không quyết định quyền truy cập: hai tiến trình dùng **cùng UID số** có thể được coi là cùng chủ sở hữu theo cơ chế quyền Unix, dù tên người dùng trong các image khác nhau. Tương tự, một UID không có mục tương ứng trong `/etc/passwd` vẫn có thể được kernel chấp nhận; tuy nhiên các chương trình yêu cầu tra cứu tên hoặc home directory có thể gặp lỗi.

~~~mermaid
flowchart LR
    A["docker run --user 10001:10001"] --> B["Tiến trình trong container"]
    B --> C["UID thực thi: 10001"]
    B --> D["GID chính: 10001"]
    C --> E["Kernel kiểm tra quyền"]
    D --> E
    F["Owner/GID + mode/ACL của file"] --> E
    E --> G{"Đủ quyền?"}
    G -->|Có| H["Đọc, ghi, thực thi"]
    G -->|Không| I["Permission denied"]
~~~

Linux container có thể dùng user namespace, capabilities và các cơ chế cách ly khác. Vì thế UID bên trong container **không nhất thiết** tương ứng cùng số UID trên máy host; điều này đặc biệt quan trọng khi Docker Engine bật user namespace remapping, rootless mode hoặc chạy bên trong máy ảo Docker Desktop.

## 2. Cú pháp `docker run --user`

Hai cách viết có cùng ý nghĩa:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 id
docker run --rm -u 10001:10001 alpine:3.21 id
~~~

Tổng quát:

~~~text
docker run [OPTIONS] --user USER[:GROUP] IMAGE [COMMAND] [ARG...]
docker run [OPTIONS] -u USER[:GROUP] IMAGE [COMMAND] [ARG...]
~~~

Trong đó `USER` có thể là **UID số** hoặc **tên người dùng có trong image**, còn `GROUP` có thể là **GID số** hoặc **tên nhóm có trong image**. Ví dụ:

| Cách khai báo | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| `--user 10001:10001` | UID 10001 và primary GID 10001 | Không bắt buộc image phải có tên tương ứng |
| `--user 10001` | Chọn UID 10001; GID mặc định phụ thuộc cách Docker/image xác định danh tính | Nên khai báo GID rõ khi quyền nhóm quan trọng |
| `--user appuser:appgroup` | Tra tên người dùng và nhóm trong image | Hai tên phải tồn tại trong dữ liệu tài khoản/nhóm của image |
| `--user appuser` | Tra người dùng theo tên và dùng nhóm chính theo cấu hình tương ứng | Người dùng cần được khai báo trong image |
| `--user 0:0` | Yêu cầu chạy với UID/GID root trong container | Chỉ dùng khi có lý do quản trị hợp lệ |

Trong những ứng dụng có volume hoặc bind mount, dùng dạng **`UID:GID` rõ ràng** thường giúp việc cấp quyền và chẩn đoán nhất quán hơn. Không nên giả định mọi hệ thống luôn sử dụng UID `1000` hoặc mọi image đều có tên `app`.

### 2.1. Quan sát danh tính tiến trình

Lệnh `id` chạy bên trong container cho biết UID/GID của chính tiến trình đó:

~~~bash
docker run --rm alpine:3.21 id
docker run --rm --user 10001:10001 alpine:3.21 id
docker run --rm --user 10001:10001 alpine:3.21 sh -c 'id -u; id -g; id -G'
~~~

Với image Alpine mặc định chạy root, lệnh thứ nhất thường cho kết quả có `uid=0(root)`. Với hai lệnh sau, bạn sẽ thấy UID/GID `10001`. Mã số có thể được hiển thị mà không có tên; điều này **không đồng nghĩa** lệnh `--user` thất bại.

Để kiểm tra user mà Docker đã lưu trong cấu hình của container:

~~~bash
docker run --name demo-user-check --user 10001:10001 alpine:3.21 id
docker inspect --format '{{.Config.User}}' demo-user-check
docker rm demo-user-check
~~~

Kết quả `inspect` cho biết giá trị user được cấu hình lúc tạo container. Muốn biết danh tính **thực tế của một tiến trình** và các nhóm bổ sung, kiểm tra bằng `id` bên trong tiến trình phù hợp. Cấu hình container không nói lên việc một lệnh `docker exec --user` sau này có chạy bằng UID khác hay không.

### 2.2. Tiến trình không phải root vẫn có thể ghi vào thư mục được phép

Chạy một chương trình với UID khác root không đồng nghĩa nó không thể ghi file:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'id; echo "hello" > /tmp/user-demo.txt; cat /tmp/user-demo.txt'
~~~

Thư mục `/tmp` trong image thông dụng thường cho phép tạo file tạm. Bây giờ thử ghi vào thư mục cấu hình hệ thống:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'echo "test" > /etc/user-demo.conf'
~~~

Lệnh thứ hai **dự kiến thất bại** với thông báo tương tự `Permission denied` và mã thoát khác `0`, vì UID này không có quyền ghi vào `/etc`. Đây là hành vi mong muốn của cơ chế phân quyền.

Các ví dụ dùng `--rm` để tự xóa container sau khi tiến trình kết thúc. File vừa tạo trong lớp ghi tạm của container cũng biến mất theo container; cần volume hoặc hệ thống lưu trữ ngoài nếu dữ liệu phải tồn tại lâu.

## 3. Mặc định của image: `USER` trong Dockerfile

Trong quy trình phát triển và triển khai, cấu hình người dùng mặc định nên là một phần của image khi có thể. Chỉ thị `USER` trong Dockerfile đặt người dùng cho các lệnh `RUN` tiếp theo trong quá trình build và cho tiến trình mặc định khi container chạy, trừ khi runtime ghi đè.

Ví dụ dự án:

~~~text
demo-user/
├── Dockerfile
└── script.sh
~~~

`script.sh`:

~~~sh
#!/bin/sh
set -eu
printf 'Running with UID=%s GID=%s\n' "$(id -u)" "$(id -g)"
printf '%s\n' 'written by application' > /srv/app/data/result.txt
cat /srv/app/data/result.txt
~~~

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Tạo tài khoản khi vẫn còn quyền quản trị trong giai đoạn build.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /srv/app/data \
    && chown 10001:10001 /srv/app/data

WORKDIR /srv/app
COPY --chown=10001:10001 script.sh /srv/app/script.sh

# Không cần quyền root để thực thi ứng dụng.
USER 10001:10001
CMD ["sh", "/srv/app/script.sh"]
~~~

Build và chạy từ thư mục chứa hai file:

~~~bash
docker build -t demo-user:1 .
docker image inspect --format '{{.Config.User}}' demo-user:1
docker run --rm demo-user:1
~~~

Kết quả dự kiến: `docker image inspect` hiển thị `10001:10001`; khi chạy, script in UID/GID `10001` và tạo được `/srv/app/data/result.txt` do thư mục đã được cấp quyền phù hợp. Sau khi container kết thúc, file này không bền nếu không được mount ra volume.

Lưu ý các lựa chọn trong Dockerfile:

- `addgroup` và `adduser` tạo mục tên nhóm/người dùng; câu lệnh là cú pháp của **Alpine**, không mặc nhiên dùng nguyên xi cho Debian/Ubuntu.
- `COPY --chown=10001:10001` đặt quyền sở hữu cho file được copy vào image. Nếu ứng dụng có hàng nghìn file, nên bố trí layer và thứ tự COPY phù hợp để BuildKit tận dụng cache.
- `RUN` tạo thư mục và cấp quyền trước khi chuyển sang `USER`, vì sau đó các bước cần quyền root có thể thất bại.
- Chọn UID/GID không đặc quyền ổn định trong image giúp kiểm thử và triển khai dễ dự đoán. Việc chọn `10001` chỉ là ví dụ, cần tránh xung đột chính sách ID của môi trường thực tế.
- Khi build đa giai đoạn, mỗi stage có phạm vi riêng. Cần xác nhận stage runtime cuối cùng cũng khai báo `USER` phù hợp; chỉ đặt `USER` trong stage build không tự bảo đảm runtime chạy không phải root.

### 3.1. Runtime có thể ghi đè `USER`

Lệnh sau ghi đè người dùng mặc định của image **cho một lần tạo container**:

~~~bash
docker run --rm --user 0:0 demo-user:1
~~~

Trong ví dụ, tiến trình chạy với UID/GID `0`. Đây là thao tác quan sát để hiểu thứ tự ưu tiên, **không phải** cách sửa lỗi quyền nên áp dụng lâu dài.

Thử một UID khác chưa được cấp quyền đối với thư mục dữ liệu:

~~~bash
docker run --rm --user 20002:20002 demo-user:1
~~~

Lệnh dự kiến không ghi được vào `/srv/app/data/result.txt`. Image vẫn hợp lệ; vấn đề là tiến trình đang chạy bằng UID/GID khác với chủ sở hữu thư mục.

**Thứ tự thực tế:** Dockerfile `USER` cho một giá trị mặc định; `docker run --user` hoặc cấu hình runtime tương đương chọn lại user cho container cụ thể. Chỉ thị `USER` không khóa danh tính đối với mọi người có quyền điều khiển Docker Engine.

## 4. Người dùng theo tên và theo số: đánh đổi thực tế

| Tiêu chí | Theo tên, ví dụ `appuser:appgroup` | Theo số, ví dụ `10001:10001` |
| --- | --- | --- |
| Khả năng đọc cấu hình | Dễ hiểu vai trò | Dễ đối chiếu với quyền file/host |
| Điều kiện trong image | Cần tên tồn tại trong cơ sở dữ liệu user/group | UID/GID số có thể được dùng dù không có tên |
| Công cụ cần `getpwuid`, home directory | Thường thuận lợi hơn nếu tài khoản được tạo đủ metadata | Có thể lỗi nếu UID không có mục `/etc/passwd` |
| Phân quyền mount trên Linux | Cuối cùng vẫn dùng UID/GID số | Rõ ID cần cấp trên host |
| Tính ổn định qua image | Tên có thể được ánh xạ tới UID khác giữa các image | ID số xác định rõ danh tính được yêu cầu |

Với ứng dụng yêu cầu home directory, shell hoặc thao tác tra cứu user, nên **tạo tài khoản trong image** và đặt `HOME` cùng quyền thư mục nhất quán. Với image tối giản hoặc ứng dụng chỉ cần thực thi một binary, UID/GID số có thể đủ.

Không nhầm `USER` của Dockerfile với biến môi trường `USER` hoặc `HOME`. Đặt `ENV USER=appuser` chỉ thay đổi biến môi trường, không đổi UID/GID mà kernel dùng để kiểm tra quyền. Ngược lại, `--user 10001:10001` cũng không tự tạo thư mục home hay sửa biến môi trường của ứng dụng.

## 5. Primary group và nhóm bổ sung bằng `--group-add`

Primary GID thường đủ cho ứng dụng đơn giản. Khi một thư mục hoặc tài nguyên được cấp quyền cho **nhóm khác**, Docker hỗ trợ thêm supplementary group bằng `--group-add`.

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 20000 \
  alpine:3.21 id
~~~

Kết quả mong đợi cho thấy UID `10001`, primary GID `10001` và một nhóm bổ sung có GID `20000`. Việc thêm nhóm **không tự cấp** quyền truy cập tới mọi file: file/thư mục vẫn cần có group owner, mode bits hoặc ACL tương ứng cho GID đó.

Nếu ứng dụng có nhiều nhóm bổ sung, có thể khai báo nhiều lần `--group-add`. Trong Docker Compose, trường tương ứng là `group_add:`.

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "10001:10001"
    group_add:
      - "20000"
    command: ["id"]
~~~

**GID không phải quyền root.** Thành viên nhóm có thể truy cập các đường dẫn được cấp cho nhóm đó; nên chọn nhóm phục vụ mục đích cụ thể. Đặc biệt tránh thêm ứng dụng thông thường vào nhóm có quyền điều khiển Docker socket, vì quyền gọi Docker Engine có thể tương đương quyền quản trị rộng trên host.

## 6. Tương tác với bind mount, named volume và filesystem chỉ đọc

Đây là nơi người học thường gặp lỗi dù đã đặt `--user` đúng cú pháp. Kernel kiểm tra quyền của đường dẫn **sau khi mount**; quyền mà bạn thiết lập cho một thư mục trong image có thể bị che bởi dữ liệu được mount vào chính đường dẫn đó.

### 6.1. Bind mount: quyền trên host có thể quyết định kết quả

Giả sử máy Linux host có thư mục dự án `./data` do UID `1000` sở hữu với mode `700`. Container chạy `--user 10001:10001` thường không ghi vào thư mục bind mount này được, dù thư mục `/data` trong image đã được `chown` cho UID `10001`.

~~~mermaid
flowchart LR
    A["Thư mục host ./data\nowner 1000, mode 700"] -->|"bind mount"| B["/data trong container"]
    C["PID 1, --user 10001:10001"] --> D["Ghi /data/output.txt"]
    D --> E{"Kiểm tra UID/GID,\nmode/ACL trên mount"}
    B --> E
    E -->|Không đủ quyền| F["Permission denied"]
~~~

Trên Linux Engine thông thường, cần thiết kế quyền tương thích bằng một trong các cách: cấp owner/group đúng, dùng nhóm chia sẻ có quyền ghi, hoặc thiết kế vị trí lưu dữ liệu theo chính sách. **Không dùng `chmod 777`** như cách sửa mặc định vì làm rộng quyền truy cập không cần thiết.

Docker Desktop trên Windows và macOS dùng lớp chia sẻ file với máy ảo Linux; cơ chế ánh xạ UID/GID và quyền host có thể khác Linux native. Vì vậy cùng một lệnh bind mount có thể có hành vi quyền file khác giữa laptop Windows/macOS và runner CI Linux. Khi kiểm thử production, nên xác minh trên môi trường có mô hình quyền tương đương.

Để kiểm tra trong container:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 \
  sh -c 'id; ls -ld /tmp /etc; ls -ln /tmp'
~~~

Với thư mục thực tế đã mount, đổi đường dẫn trong lệnh kiểm tra thành đường dẫn đang gặp lỗi. `ls -ln` giúp xem UID/GID **dạng số**, hữu ích khi tên người dùng giữa host và image khác nhau.

### 6.2. Named volume: dữ liệu tồn tại ngoài vòng đời container

Một named volume được Docker quản lý và có thể tồn tại sau khi container bị xóa. Nhưng điều đó không có nghĩa mọi UID đều có quyền ghi lên volume. Thư mục gốc của volume và nội dung bên trong cần có owner, group và mode bits phù hợp với tiến trình.

Khi mount volume rỗng vào một đường dẫn đã có trong image, Docker có cơ chế khởi tạo/copy dữ liệu trong một số trường hợp; không nên dựa vào cơ chế này để suy luận rằng volume đã được cấp quyền chính xác cho mọi image. Với volume đã có dữ liệu, việc đổi UID/GID của phiên bản ứng dụng có thể gây lỗi vì file còn thuộc danh tính cũ.

Hướng xử lý an toàn là thiết kế **bước khởi tạo dữ liệu và quyền** có kiểm soát: ví dụ tạo volume và cấp quyền trước khi chuyển workload sang UID ứng dụng, hoặc dùng một init job được cấp quyền phù hợp. Chỉ chạy `chown` trên đúng đường dẫn được sở hữu và đã có backup khi cần; tránh đệ quy trên thư mục dữ liệu lớn hoặc chia sẻ với workload khác một cách tùy tiện.

### 6.3. Kết hợp `--user` với filesystem chỉ đọc

`--read-only` đặt lớp filesystem của container thành chế độ chỉ đọc; `--user` giới hạn danh tính tiến trình. Đây là **hai cơ chế độc lập** và có thể bổ sung cho nhau. Ứng dụng cần chỗ ghi tạm thì phải cấp thư mục ghi riêng như `tmpfs` hoặc mount phù hợp.

Ví dụ chạy một container chỉ có quyền ghi vào `/tmp`:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,size=16m,uid=10001,gid=10001 \
  alpine:3.21 \
  sh -c 'echo "temporary" > /tmp/result.txt; cat /tmp/result.txt'
~~~

Không áp dụng `--read-only` một cách máy móc: nhiều ứng dụng cần thư mục cache, PID file hoặc socket. Cần liệt kê các đường dẫn phải ghi, cấp mount đúng vị trí và thử nghiệm thực tế. `tmpfs` lưu dữ liệu trong bộ nhớ và mất khi container dừng.

## 7. Dùng `user:` trong Docker Compose

Docker Compose có thuộc tính `user:` ở cấp service để chỉ định UID/GID cho tiến trình. Cách này tương đương mục đích của `docker run --user` và **ghi đè** người dùng mặc định khai báo bằng Dockerfile `USER` cho service đó.

Ví dụ `compose.yaml` dùng image vừa tạo ở phần 3:

~~~yaml
services:
  app:
    image: demo-user:1
    user: "10001:10001"
    restart: "no"
~~~

Chạy:

~~~bash
docker compose run --rm app
docker compose config
~~~

Các dấu ngoặc kép quanh `10001:10001` giúp thể hiện rõ đây là chuỗi `UID:GID`. Trong Compose, `user:` điều khiển danh tính của service runtime; nó không tự động `chown` bind mount, không cài tài khoản Linux vào image và không cấp quyền gọi Docker Engine.

Một số dự án muốn đưa UID/GID của lập trình viên vào Compose để tránh file do container tạo trên bind mount bị sở hữu bởi người dùng khác. Đây là quyết định **phụ thuộc nền tảng và chính sách nhóm**, cần có fallback rõ ràng; không mặc định biến môi trường `UID`/`GID` tồn tại trong PowerShell, macOS, shell CI và mọi bản Docker Desktop.

Nếu service có volume, thêm các mount vào Compose sau khi thiết kế quyền tương ứng. Không suy diễn rằng chỉ chuyển `user: "10001:10001"` là đủ để một database có dữ liệu cũ khởi động lại bình thường.

### 7.1. Khi nào đặt trong Dockerfile, Compose hay `docker run`?

| Vị trí | Ảnh hưởng | Lựa chọn hợp lý |
| --- | --- | --- |
| `USER` trong Dockerfile | Mặc định của image và các bước build sau chỉ thị | Đặt danh tính an toàn, phù hợp ứng dụng |
| `docker run --user` | Một container được tạo từ CLI | Thử nghiệm, job cụ thể, runtime đặc biệt |
| `user:` trong Compose | Các container của service đó | Cấu hình service theo môi trường |
| `docker exec --user` | Chỉ tiến trình mới được chạy qua `exec` | Chẩn đoán có kiểm soát, không đổi PID 1 |

Ưu tiên thiết kế image chạy an toàn theo mặc định; runtime chỉ ghi đè khi có nhu cầu rõ ràng. Với nhiều môi trường dev/test/production, tài liệu triển khai nên mô tả cả UID/GID, các đường dẫn cần ghi và cách cấp quyền tương ứng.

## 8. `docker exec --user` không thay danh tính tiến trình chính

`docker exec` mở một tiến trình **mới** trong container đang chạy. Bạn có thể chọn UID/GID chỉ cho lệnh này bằng `--user`.

Chạy một container giữ tiến trình chính hoạt động:

~~~bash
docker run -d --name user-exec-demo \
  --user 10001:10001 alpine:3.21 sleep 300
docker exec user-exec-demo id
docker exec --user 20002:20002 user-exec-demo id
docker inspect --format '{{.Config.User}}' user-exec-demo
docker stop user-exec-demo
docker rm user-exec-demo
~~~

Ở lệnh `exec` thứ nhất, `id` dùng người dùng mặc định của container; ở lệnh thứ hai, `id` cho UID/GID `20002`. Giá trị `Config.User` của container vẫn là `10001:10001`. Tiến trình `sleep` đang là PID 1 cũng không bị thay user do lệnh `exec`.

Nếu image có shell và bạn cần chẩn đoán trực tiếp, có thể chạy `docker exec -it --user 10001:10001 NAME sh`. Cờ `-it` cấp STDIN/TTY cho shell; còn `--user` quy định danh tính chạy shell. Image distroless hoặc scratch có thể **không chứa shell**, nên không giả định thao tác `exec sh` luôn thành công.

Quyền điều khiển Docker daemon có thể cho phép khởi chạy tiến trình khác quyền trong container; vì vậy **không xem Dockerfile `USER` như cơ chế ngăn người quản trị Engine nâng quyền tuyệt đối**. Cần bảo vệ API/socket, registry và host theo chính sách thực tế.

## 9. Bảo mật: `--user` giải quyết gì và không giải quyết gì?

Chạy ứng dụng bằng người dùng không phải root là một lớp **giảm quyền**. Ví dụ nếu ứng dụng bị khai thác lỗi ghi file, UID `10001` thông thường không thể tự ý sửa `/etc` của container. Tuy nhiên tính an toàn cuối cùng còn phụ thuộc mount, Linux capabilities, user namespace, đặc quyền container và thiết kế host.

| Cơ chế | Phạm vi |
| --- | --- |
| `--user 10001:10001` | Chọn UID/GID cho tiến trình trong container |
| `USER 10001:10001` | Đặt mặc định người dùng trong image |
| `--group-add` | Thêm supplementary group cho tiến trình |
| `--read-only` | Giới hạn việc ghi vào filesystem lớp container |
| `--cap-drop`, `--security-opt` | Giảm các quyền hoặc áp dụng ràng buộc bảo mật khác |
| User namespace remapping | Ánh xạ danh tính bên trong container sang dải UID/GID khác ở host khi cấu hình |
| Rootless Docker | Chạy Docker daemon và container trong chế độ không cần daemon root, với các giới hạn/tính năng riêng |

**Ba điểm cần phân biệt:**

1. `--user` **không** làm Docker daemon trở thành rootless. Tiến trình Docker Engine vẫn chạy với mô hình quyền của chính daemon.
2. UID `0` bên trong container không đồng nghĩa có mọi quyền trên host trong mọi cấu hình, nhưng có thể dẫn đến hậu quả nghiêm trọng khi mount đường dẫn nhạy cảm, cấp capabilities rộng, dùng `--privileged` hoặc cung cấp Docker socket.
3. Chạy non-root không tự cắt quyền truy cập network, không hạn chế CPU/RAM, không bảo vệ secret và không thay thế việc quét image hay kiểm soát supply chain.

Với triển khai thực tế, nên kết hợp: image được thẩm định, USER không phải root, đường dẫn ghi được giới hạn, capability phù hợp, không expose Docker socket, secret được quản lý ngoài image và cấu hình tài nguyên phù hợp. Trên Docker Desktop, backend Linux chạy trong VM; khi chuyển sang Docker Engine trên Linux server, phải kiểm tra lại mapping quyền và mount thay vì mặc định hai môi trường giống nhau tuyệt đối.

## 10. Chẩn đoán lỗi liên quan người dùng và nhóm

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| `Permission denied` khi ghi vào `/app/data` | Thư mục image hoặc mount không cấp quyền cho UID/GID | Kiểm tra `id`, `ls -ldn`, owner/group/mode, ACL và đường dẫn mount; cấp quyền cho đúng danh tính |
| `unable to find user appuser` | Image không khai báo tên `appuser` | Xem `/etc/passwd` của image hoặc dùng UID số đã biết |
| `unable to find group appgroup` | Nhóm không tồn tại trong image | Xem `/etc/group`, tạo nhóm trong Dockerfile hoặc dùng GID số |
| `whoami` lỗi dù `id` ra đúng UID | UID số không có mục `/etc/passwd` | Tạo tài khoản đúng UID trong image hoặc cấu hình công cụ không cần tra cứu tên |
| Ứng dụng báo thiếu HOME hoặc không ghi cache | `--user` không tự tạo home directory | Đặt `HOME` phù hợp, tạo thư mục và cấp quyền trước khi chuyển `USER` |
| Chạy local được, lên CI bị lỗi ghi bind mount | UID/GID host khác; user namespaces hoặc backend khác | So sánh `id` trong container và owner/mode bên host; sửa layout/mount hoặc nhóm |
| Dockerfile có `chown` nhưng bind mount vẫn lỗi | Mount che nội dung/quyền của thư mục trong image | Kiểm tra quyền thực tế của source mount; không kỳ vọng `COPY --chown` sửa host |
| Đổi sang non-root thì app không bind được cổng | Cơ chế quyền cổng, capabilities hoặc chính sách runtime | Kiểm tra cổng yêu cầu, cấu hình môi trường; ưu tiên app nghe cổng cao như 8080 khi phù hợp |
| `docker exec` báo container không chạy | Tiến trình chính đã thoát | `docker ps -a`, `docker logs`, `docker inspect`; xử lý nguyên nhân thoát |
| Cấp `--user 0:0` thì ứng dụng chạy lại | Đã dùng quyền root để vượt lỗi permission | Quay lại tìm đúng file/mount cần ghi và cấp quyền tối thiểu; không giữ root như giải pháp mặc định |
| Group bổ sung không giúp đọc file | Group owner, ACL hoặc mode bits không khớp; chưa có quyền truy cập thư mục cha | Xem `id -G`, `ls -ldn` từng thành phần đường dẫn và quyền thực tế |
| Ứng dụng chạy non-root nhưng vẫn có quyền host nguy hiểm | Mount Docker socket hoặc cấp quyền/capability quá rộng | Kiểm tra thiết kế runtime, bỏ quyền/mount không cần và bảo vệ daemon |

Các lệnh quan sát hữu ích:

~~~bash
docker ps -a
docker image inspect --format '{{.Config.User}}' demo-user:1
docker inspect --format '{{.Config.User}}' user-exec-demo
docker exec user-exec-demo id
docker exec user-exec-demo ls -ldn /tmp
docker logs user-exec-demo
~~~

Hai lệnh có tên `user-exec-demo` chỉ chạy được khi container đó **còn tồn tại**; `docker exec` chỉ chạy khi nó ở trạng thái `Running`. Thay tên ví dụ bằng container cần chẩn đoán. Với image không có `id`, `ls` hay shell, có thể cần công cụ quan sát/debug được tổ chức cho phép, không nên thay đổi image production một cách tùy tiện.

Nếu ứng dụng cần ghi dữ liệu bền, hãy kiểm tra cả quyền **trên volume và backup/restore**. Việc đổi UID khi cập nhật image phải được xem như một thay đổi tương thích dữ liệu, vì file do phiên bản cũ tạo có thể thuộc UID/GID khác.

## 11. Bài thực hành và tiêu chí hoàn thành

### Bài A: Quan sát UID/GID

1. Chạy `docker run --rm alpine:3.21 id` và ghi lại UID/GID mặc định.
2. Chạy `docker run --rm --user 10001:10001 alpine:3.21 id`. Giải thích vì sao ID thay đổi mà không cần sửa image.
3. Thử ghi vào `/tmp` rồi thử ghi vào `/etc` bằng UID `10001`. Ghi lại lệnh thành công và lệnh bị từ chối.
4. Chạy lại với `--group-add 20000`, quan sát `id -G` và giải thích nhóm bổ sung chỉ có tác dụng khi filesystem cấp quyền tương ứng.

### Bài B: Tạo image chạy non-root mặc định

1. Tạo `script.sh` và `Dockerfile` như phần 3; build image `demo-user:1`.
2. Kiểm tra cấu hình bằng `docker image inspect --format '{{.Config.User}}' demo-user:1`.
3. Chạy mặc định và xác minh script ghi được `/srv/app/data/result.txt`.
4. Ghi đè bằng `--user 20002:20002`; giải thích lỗi permission xảy ra ở đâu.
5. Chạy với `--user 0:0` chỉ để quan sát thứ tự ưu tiên, rồi xác nhận cách triển khai mặc định vẫn sử dụng UID/GID `10001`.

### Bài C: Áp dụng Compose và chẩn đoán tiến trình

1. Tạo `compose.yaml` với `user: "10001:10001"` và thử `docker compose run --rm app`.
2. Chạy ví dụ `user-exec-demo` ở phần 8; so sánh `docker exec ... id` với `docker exec --user 20002:20002 ... id`.
3. Kiểm tra `docker inspect --format '{{.Config.User}}' user-exec-demo` để xác nhận việc `exec` không thay cấu hình PID 1.
4. Giải thích vì sao bind mount có thể gây lỗi quyền dù image dùng `COPY --chown` và thư mục được `chown` ở bước build.
5. Nêu ít nhất ba biện pháp kết hợp với `--user` để bảo vệ workload: giới hạn mount, quyền ghi, capabilities, secret hoặc Docker socket.

**Tiêu chí đạt:** bạn chọn được UID/GID chạy tiến trình bằng `--user`, phân biệt giá trị mặc định `USER` và ghi đè runtime, mô tả được quyền group, xử lý `Permission denied` dựa trên chủ sở hữu/mount thực tế và hiểu giới hạn bảo mật của non-root container. Kỹ năng này là nền tảng để xây dựng image có quyền tối thiểu, triển khai Compose nhất quán và xử lý sự cố container an toàn.

### Tài liệu tham khảo

- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Dockerfile: USER](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Compose: services.user và group_add](https://docs.docker.com/reference/compose-file/services/)
- [Docker CLI: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Docker Engine: user namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Engine: rootless mode](https://docs.docker.com/engine/security/rootless/)
