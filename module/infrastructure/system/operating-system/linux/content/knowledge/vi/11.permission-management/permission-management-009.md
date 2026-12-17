# Chẩn đoán lỗi Permission denied trên toàn bộ đường dẫn

Một tệp có mode `0644` vẫn có thể không đọc được nếu một thư mục phía trước chặn quyền tìm kiếm. Một dịch vụ có thể thất bại dù người quản trị mở cùng đường dẫn thành công. Một ứng dụng có thể đọc tệp nhưng không lưu được vì quá trình lưu cần tạo tệp tạm trong thư mục cha.

Vì vậy, `Permission denied` cần được chẩn đoán theo **danh tính tiến trình, thao tác và toàn bộ đường dẫn**, thay vì chỉ đổi quyền của tệp cuối.

Bài học dùng Ubuntu làm môi trường minh họa. Các đường dẫn dịch vụ và tài khoản trong ví dụ là dữ liệu giả định. Phần thực hành tạo một cây thư mục mới trong home của bạn để tái hiện lỗi, không yêu cầu sửa quyền trên dữ liệu thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định chính thao tác và tiến trình bị từ chối.
- Kiểm tra quyền đi qua từng thành phần của đường dẫn.
- Phân biệt quyền tệp, quyền thư mục, ACL và đích symlink.
- Nhận ra khác biệt giữa môi trường của terminal và của dịch vụ.
- Tìm bằng chứng từ mount, thuộc tính tệp, AppArmor và system call khi cần.
- Chọn thay đổi nhỏ đúng nguyên nhân và kiểm chứng lại bằng ngữ cảnh ban đầu.

## 1. Giữ bằng chứng trước khi đổi quyền

Trước hết, ghi lại một ca thất bại cụ thể:

| Thông tin | Ví dụ giả định |
|---|---|
| Hành động | Dịch vụ mở báo cáo để đọc |
| Đường dẫn ứng dụng dùng | `/srv/catalog/exports/daily.csv` |
| Chương trình và PID | `catalog-worker`, PID tại thời điểm lỗi |
| Danh tính chạy | Tài khoản `catalog-worker`, UID/GID thực tế |
| Thời điểm | Có ngày, giờ và múi giờ để đối chiếu log |
| Thông báo nguyên văn | Chứa đường dẫn, thao tác và mã lỗi nếu ứng dụng cung cấp |
| Ngữ cảnh | Chạy trong system unit, container hay shell |
| Thay đổi gần nhất | Nhóm, bản triển khai, đường symlink, ACL hoặc policy |

Giữ nguyên thông báo lỗi. Đừng thay mọi trường hợp thất bại thành cùng một nhãn “thiếu quyền”.

| Mã thường gặp | Hướng kiểm tra ban đầu |
|---|---|
| `EACCES`, thường hiện `Permission denied` | Quyền đường dẫn, quyền thao tác và chính sách truy cập |
| `EPERM`, thường hiện `Operation not permitted` | Hạn chế của thao tác, thuộc tính hoặc cơ chế bảo vệ liên quan |
| `EROFS`, `Read-only file system` | Trạng thái chỉ đọc của hệ thống tệp hoặc môi trường mount |
| `ENOENT`, `No such file or directory` | Tên, đích symlink, thư mục làm việc hoặc góc nhìn hệ thống tệp |
| `ENOTDIR` | Một thành phần được dùng như thư mục thực ra không phải thư mục |
| `ELOOP` | Chuỗi hoặc vòng liên kết tượng trưng |

Các lỗi này là đầu mối, không phải chẩn đoán hoàn chỉnh. Một ứng dụng có thể che thông tin của lỗi gốc bằng thông báo riêng.

Chưa chạy `chmod -R`, `chown -R` hoặc mở mọi nơi thành `777`. Những thay đổi đó làm mất trạng thái cần điều tra và có thể mở rộng quyền ngoài nhu cầu mà vẫn không sửa đúng lớp đang chặn.

## 2. Xác định thao tác cần được cho phép

Đọc, ghi, tạo mới, xóa và thực thi không kiểm tra cùng những quyền.

Bảng dưới xét quyền cơ bản của người dùng thông thường, chưa có ACL mở rộng hoặc giới hạn bổ sung:

| Thao tác | Tệp cuối | Thư mục liên quan |
|---|---|---|
| Đọc nội dung tệp đã có | Cần `r` | Cần `x` để đi qua và tìm tên |
| Ghi trực tiếp vào tệp đã có | Cần `w` | Cần `x` để tìm tên |
| Tạo một tên tệp mới | Chưa có mode của tệp trước khi tạo | Cần `w+x` trên thư mục cha |
| Liệt kê tên trong thư mục | Không cần đọc nội dung mọi tệp con | Cần `r` của thư mục; lấy metadata hoặc mở mục con còn cần `x` |
| Xóa hoặc đổi tên một tệp | Không suy từ `w` của nội dung tệp | Cần quyền thay đổi entry trong thư mục, cùng các điều kiện thao tác |
| Thực thi trực tiếp | Cần `x` và các điều kiện thực thi | Cần `x` trên đường dẫn đến chương trình |

Với thư mục, `x` là **search permission**, quyền tra cứu tên và đi qua. Thiếu search tại một thư mục có thể chặn việc truy cập phần còn lại của đường dẫn. [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

### Tệp cuối không phải nơi duy nhất cần kiểm tra

Ví dụ:

```text
/home/lan/private/report.csv
```

Có quyền đọc `report.csv` chưa đủ nếu tiến trình không đi qua được `/home/lan` hoặc `private`. Ngược lại, cho phép tìm tên trong thư mục không tự cấp quyền đọc nội dung tệp con.

Một lệnh xem metadata có thể thành công mà đọc nội dung thất bại. Việc lấy thông tin `stat` không cần quyền đọc nội dung chính tệp, nhưng vẫn cần search trên đường dẫn. [stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html)

### Lưu tệp có thể gồm nhiều thao tác

Một trình soạn thảo có thể:

```text
Đọc tệp cũ
    |
    v
Tạo tệp tạm bên cạnh
    |
    v
Ghi nội dung mới vào tệp tạm
    |
    v
Đổi tên để thay tệp cũ
```

Với quy trình này, chỉ cho phép ghi nội dung tệp cũ chưa bảo đảm lưu được. Khi chẩn đoán “không lưu được”, cần biết bước nào thất bại và đường dẫn của tệp tạm hoặc tệp khóa.

Tương tự, xóa tên là thay đổi entry trong thư mục cha. Tệp chỉ đọc vẫn có thể bị xóa tên nếu quyền thư mục và những điều kiện khác cho phép. `unlink` liệt kê các trường hợp bị chặn do quyền thư mục, sticky bit, thuộc tính và hệ thống tệp chỉ đọc. [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)

## 3. Xác nhận đúng danh tính đang gặp lỗi

### Đối với lệnh trong terminal

Chạy ngay trong phiên đó:

```bash
id
id -u
id -g
id -G
```

Không truyền tên người dùng cho `id` thì lệnh xem danh tính của tiến trình đang chạy lệnh. Khi truyền tên, chẳng hạn `id lan`, lệnh tra thông tin tài khoản được chỉ định. Hai phép hỏi không tương đương trong mọi thời điểm. [id(1)](https://man7.org/linux/man-pages/man1/id.1.html)

Một quản trị viên vừa thêm Lan vào nhóm không làm mọi terminal cũ tự nhận nhóm đó. So sánh:

```bash
id
id lan
```

Nếu dòng sau có nhóm mới mà dòng đầu không có, hãy giữ sự khác biệt đó làm bằng chứng. Một phiên mới được thiết lập đúng có thể nhận nhóm mới; chỉ mở shell con trong phiên cũ có thể tiếp tục kế thừa danh tính cũ.

### Đối với dịch vụ

Đừng lấy `id` của người vận hành để đại diện cho dịch vụ. Xác định unit và PID:

```bash
systemctl show catalog-worker.service \
    -p User -p Group -p SupplementaryGroups \
    -p MainPID -p ActiveState -p SubState
```

Tài khoản, unit và đường dẫn ví dụ phải được thay bằng đối tượng có thật đã xác định. Nếu `MainPID=0`, chưa có một PID dịch vụ đang chạy để dùng trực tiếp ở bước sau. Nếu tiến trình đã restart, PID cũ không còn là bằng chứng cho lần chạy mới.

Sau khi xác nhận PID đúng, ví dụ giả định là `4312`:

```bash
sed -n \
    -e '/^Name:/p' \
    -e '/^Uid:/p' \
    -e '/^Gid:/p' \
    -e '/^Groups:/p' \
    -e '/^CapEff:/p' \
    -e '/^NoNewPrivs:/p' \
    /proc/4312/status
```

Các dòng `Uid` và `Gid` có các giá trị real, effective, saved và filesystem theo thứ tự; `Groups` là nhóm bổ sung. [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

Linux dùng filesystem UID/GID cùng nhóm bổ sung khi kiểm tra quyền tệp; filesystem ID thông thường bằng effective ID. Các ID và nhóm là trạng thái của tiến trình, có thể khác dữ liệu tài khoản vừa thay đổi. [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html)

Quyền đọc procfs phụ thuộc môi trường. Không đọc được metadata tiến trình cũng cần được ghi nhận, thay vì đổi chính sách hệ thống theo phản xạ.

### Một phép thử dưới cùng tên người dùng chưa phải cùng môi trường

Với quyền quản trị phù hợp, một phép thử như:

```bash
sudo -u catalog-worker -- id
```

giúp xem danh tính mà công cụ thiết lập cho lần chạy thử đó. Nó không tự tái tạo mount namespace, root riêng, AppArmor profile, mọi capability hoặc sandbox của dịch vụ gốc.

Đọc thành công trong shell thử giúp thu hẹp giả thuyết, nhưng chưa chứng minh dịch vụ có cùng điều kiện truy cập.

## 4. Xác nhận đường dẫn ứng dụng thật sự dùng

### Đường dẫn tương đối phụ thuộc nơi bắt đầu

`data/report.csv` không chỉ ra một vị trí tuyệt đối cho mọi tiến trình. Trong shell, nó thường được xét từ thư mục làm việc hiện tại; một số giao diện như `openat` còn có thể xét từ directory file descriptor được truyền vào.

Với phiên tương tác:

```bash
pwd -P
printf 'target=%q\n' "$target_path"
```

`target_path` trong ví dụ là biến bạn đã gán đường dẫn đang điều tra. Dạng `%q` của Bash giúp nhận ra khoảng trắng hoặc ký tự khó thấy. Nếu chưa gán biến, dùng trực tiếp đường dẫn đúng thay vì kiểm tra một giá trị rỗng.

Với dịch vụ, xem cấu hình `WorkingDirectory` và đối chiếu tiến trình thật. Home của tài khoản không phải bằng chứng rằng mọi chương trình luôn bắt đầu tại home đó.

Có thể quan sát thư mục làm việc của PID đã biết khi được phép:

```bash
readlink /proc/4312/cwd
```

### Trích dẫn đúng đối số

Trong Bash:

```bash
namei -l -- "$target_path"
```

giữ đường dẫn chứa khoảng trắng thành một đối số. Thiếu dấu ngoặc kép có thể làm công cụ nhận một tập đường dẫn khác với dự định.

Dấu `~` cũng do shell xử lý trong những vị trí phù hợp; một ứng dụng đọc chuỗi `~/data` từ tệp cấu hình chưa chắc tự mở rộng giống Bash. Cần đối chiếu đường dẫn trong lỗi hoặc system call, không chỉ cách bạn tưởng ứng dụng diễn giải cấu hình.

## 5. Dùng `namei` để kiểm tra toàn bộ chuỗi

Lệnh chính:

```bash
namei -l /srv/catalog/exports/daily.csv
```

`namei` lần theo các thành phần và đích symlink; `-l` hiển thị mode, chủ sở hữu và nhóm. Công cụ giúp định vị bước cần kiểm tra, nhưng không tự tính đầy đủ mọi ACL hoặc policy của dịch vụ. [namei(1)](https://man7.org/linux/man-pages/man1/namei.1.html)

Ví dụ đầu ra minh họa:

```text
f: /srv/catalog/exports/daily.csv
drwxr-xr-x root    root    /
drwxr-xr-x root    root    srv
drwxr-x--- root    reports catalog
drwxr-x--- root    reports exports
-rw-r----- analyst reports daily.csv
```

Giả sử tiến trình:

- UID `998`, không phải UID của root hoặc analyst.
- Có nhóm `reports`.
- Không có ACL mở rộng hoặc lớp hạn chế khác.

Cách đọc:

| Thành phần | Lớp áp dụng | Điều cần có | Kết quả |
|---|---|---|---|
| `/` | Others | `x` | Có |
| `/srv` | Others | `x` | Có |
| `catalog` | Group | `x` | Có |
| `exports` | Group | `x` | Có |
| `daily.csv` | Group | `r` để đọc | Có |

Nếu bỏ `reports` khỏi nhóm của tiến trình, nó dùng others ở `catalog` và bị chặn tại đó. Mode của `daily.csv` không thay thế được quyền đi qua bước này.

Trong mô hình bit cơ bản, chọn owner nếu UID khớp; nếu không, chọn group khi nhóm khớp; còn lại chọn others. Không lấy quyền từ ba bộ cộng lại. Một owner thiếu `x` không tự mượn `x` từ others.

### Khi công cụ bị chặn giữa đường

Chạy `namei` bằng đúng người dùng bị lỗi có thể chỉ nhìn được đến điểm chặn. Đó là kết quả hữu ích.

Người quản trị có thể cần quyền cao hơn để xem metadata phía sau điểm chặn. Phải ghi rõ:

- Phép thử truy cập thực hiện dưới danh tính nào.
- Phép thu thập metadata thực hiện dưới danh tính nào.

Không dùng việc `sudo namei` nhìn thấy mọi thành phần làm bằng chứng rằng người dùng ban đầu đi qua được chúng.

### Đối chiếu UID/GID số

Nếu tên gây nhầm hoặc dữ liệu vừa được di chuyển:

```bash
ls -ldn / /srv /srv/catalog /srv/catalog/exports
stat -c 'mode=%a uid=%u gid=%g path=%n' \
    /srv/catalog/exports/daily.csv
```

`stat` hiển thị mode và ID số theo định dạng bạn chọn. [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html)

Tệp mang UID/GID từ một hệ thống khác có thể phân giải thành tên khác ở máy hiện tại. So sánh số với danh tính tiến trình trước khi kết luận “đúng tên nên đúng chủ”.

## 6. Symlink có thể đưa lỗi sang một cây khác

Ví dụ:

```text
/srv/catalog/current -> /home/lan/build
```

Ứng dụng mở:

```text
/srv/catalog/current/report.csv
```

Tệp đích thực tế nằm dưới `/home/lan/build`. Nếu `/home/lan` chỉ cho Lan truy cập, dịch vụ có thể bị chặn dù `/srv/catalog` rất mở.

Các phép đọc hữu ích:

```bash
ls -ld /srv/catalog/current
readlink /srv/catalog/current
namei -l /srv/catalog/current/report.csv
```

Với một đường dẫn mà các thành phần phải tồn tại, có thể đối chiếu:

```bash
readlink -e /srv/catalog/current/report.csv
```

`readlink -e` yêu cầu các thành phần tồn tại khi chuẩn hóa; thất bại có thể do vấn đề tra cứu đường dẫn, không đủ để phân biệt một mình rằng đích thiếu hay bạn không đi qua được. [readlink(1)](https://man7.org/linux/man-pages/man1/readlink.1.html)

Trên Linux, mode thông thường của symlink không phải quyền được dùng để cấp truy cập lên tệp đích. Nhìn thấy `lrwxrwxrwx` không chứng minh ai cũng đọc được nội dung phía sau. [symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html)

Khi ứng dụng thay symlink giữa các bản phát hành, ghi lại thời điểm và đích tương ứng. Lỗi ở bản trước có thể không còn khớp cây đường dẫn bạn đang xem sau lần triển khai mới.

## 7. Đọc ACL của đúng thành phần bị nghi ngờ

Nếu mode ngắn chưa giải thích được, xem ACL của thư mục và tệp liên quan:

```bash
getfacl -p -n -e /srv/catalog
getfacl -p -n -e /srv/catalog/exports
getfacl -p -n -e /srv/catalog/exports/daily.csv
```

`-p` giữ tên tuyệt đối, `-n` dùng ID số, `-e` in rõ quyền hiệu lực. ACL mask giới hạn named users và các mục group liên quan, không giới hạn owner hoặc others theo cùng cách. [getfacl(1)](https://man7.org/linux/man-pages/man1/getfacl.1.html)

Ví dụ giả định ACL access trên một thư mục:

```text
# owner: 0
# group: 2400
user::rwx
user:998:r-x
group::r--
mask::r--
other::---
```

UID `998` có mục `r-x`, nhưng giao với mask `r--` chỉ còn `r--`. Nó thiếu search, nên không thể tra các tên con qua thư mục đó dù nhìn thấy chữ `x` trên dòng named user.

Với ACL mở rộng, bộ bit group trong mode ngắn tương ứng với mask khi có mask, không phải toàn bộ chi tiết quyền của riêng nhóm sở hữu. Muốn kết luận, cần đọc thuật toán và các mục ACL áp dụng. [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html)

### Access ACL khác default ACL

- Access ACL kiểm soát đối tượng hiện tại.
- Default ACL trên thư mục tham gia khởi tạo ACL của đối tượng mới bên trong.

Một dòng `default:user:998:r-x` chưa chứng minh UID đó có search trên chính thư mục đang xét. Tương tự, sửa default ACL không tự sửa mọi ACL đã có ở tệp con.

Không mở rộng mask một cách máy móc để làm một dòng named user hoạt động: việc tăng mask có thể làm tăng quyền hiệu lực của những mục khác. Hãy xác định tập quyền mong muốn rồi kiểm tra lại toàn ACL.

## 8. Xác định tiến trình nào thật sự mở tệp

Một lệnh gồm nhiều thành phần có thể thực hiện kiểm tra quyền ở những tiến trình khác nhau.

### Chuyển hướng là thao tác của shell

Ví dụ phân tích, không phải lệnh cần thử trên tệp hệ thống:

```bash
sudo printf '%s\n' 'value' > /etc/example.conf
```

Shell hiện tại xử lý `>` để mở đích. Quyền chạy `printf` qua `sudo` không tự làm shell mở tệp bằng quyền đó. Nếu shell không được ghi đường dẫn, nó có thể báo lỗi trước khi chương trình dự định chạy.

Khi điều tra, hỏi “ai mở đầu ra?” trước khi cho rằng `sudo` không hoạt động. Nếu mục tiêu là sửa cấu hình bằng quyền quản trị, dùng cơ chế chỉnh sửa hoặc ghi tệp đã được ủy quyền cho mục tiêu đó; không mở rộng quyền của `/etc` để làm chuyển hướng thành công. Thứ tự xử lý chuyển hướng được mô tả trong [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

Một pipeline cũng có thể có chương trình tạo đầu ra và chương trình ghi đích riêng. Cần xác định phía nào thất bại.

### Thực thi chương trình và đọc script là hai đường thao tác

Với:

```bash
./export.sh
```

lỗi có thể ở quyền search trên đường dẫn, quyền execute của script, trình thông dịch hoặc mount `noexec`. Với:

```bash
bash export.sh
```

Bash đọc script như đầu vào, nên điều kiện về đọc script khác đường thực thi trực tiếp. Chạy được theo cách thứ hai chưa chứng minh quyền execute hoặc mount cho cách thứ nhất đã đúng. Các điều kiện từ chối thực thi được mô tả trong [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html).

Không dùng cách gọi trình thông dịch để che khuất một sai lệch chính sách chưa được hiểu. Ghi rõ cách ứng dụng thật sự được khởi chạy và kiểm tra đúng cách đó.

### Khi chưa biết ứng dụng chạm đường dẫn nào: dùng trace có giới hạn

`strace` có thể hiển thị system call, tham số đường dẫn, cờ mở tệp và mã lỗi trả về. [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html)

Ví dụ chỉ đọc trong một ca thử do bạn quản lý:

```bash
strace -f -e trace=%file \
    cat -- /duong-dan/tep-thu > /dev/null
```

Đường dẫn trong lệnh là chỗ cần thay bằng đối tượng thử đã xác định. `cat` vẫn được chạy thật, nên không thay nó bằng chương trình có tác dụng ghi hoặc xóa chỉ để thu trace mà chưa xác định phạm vi.

Một dòng minh họa:

```text
openat(AT_FDCWD, "/srv/catalog/exports/daily.csv", O_RDONLY) = -1 EACCES (Permission denied)
```

Nó xác nhận chương trình cố mở đường dẫn đó để đọc và nhận `EACCES`. Dòng này chưa chỉ ra thư mục nào chặn; kết hợp nó với `namei`, danh tính và ACL.

Nếu thấy tên tệp tạm hoặc một đường dẫn log khác, đó có thể là đối tượng cần điều tra thay vì tệp mà người dùng nghĩ ứng dụng đang sửa.

Trace có thể lộ tên đường dẫn, đối số hoặc thông tin nội bộ. Giới hạn bộ lọc và giữ bằng chứng phù hợp. Việc trace một chương trình setuid hoặc có file capabilities có thể làm cơ chế cấp đặc quyền khi exec thay đổi; không dùng kết quả đó như phép tái hiện nguyên vẹn mọi chương trình đặc quyền.

## 9. Kiểm tra mount và thuộc tính tệp

### Đúng hệ thống tệp của đường dẫn

Trên máy hoặc ngữ cảnh đang điều tra:

```bash
findmnt -T /srv/catalog/exports -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`findmnt -T` tìm hệ thống tệp liên quan đến đường dẫn. Công cụ cũng có lựa chọn `-N` để đọc bảng mount của một task khác khi cần và được phép. [findmnt(8), Ubuntu](https://manpages.ubuntu.com/manpages/resolute/man8/findmnt.8.html)

Những dấu hiệu cần đối chiếu với thao tác:

| Dấu hiệu | Liên quan |
|---|---|
| `ro` | Có thể chặn ghi dù mode có `w` |
| `noexec` | Có thể chặn thực thi trực tiếp dù mode có `x` |
| NFS/CIFS hoặc lưu trữ mạng | Có thể cần xem ánh xạ danh tính và chính sách máy chủ |
| Mount riêng hoặc bind mount | Cùng chuỗi đường dẫn có thể có góc nhìn khác giữa các tiến trình |

Nếu tệp chưa được tạo, kiểm tra thư mục cha tồn tại. Không dùng một kết quả từ mount namespace của terminal để kết luận chắc chắn về namespace riêng của dịch vụ.

### Thuộc tính ngoài mode

Trên hệ thống tệp hỗ trợ những thuộc tính tương ứng:

```bash
lsattr -d /srv/catalog/exports
lsattr /srv/catalog/exports/daily.csv
```

`lsattr` hiển thị các thuộc tính được hệ thống tệp hỗ trợ. [lsattr(1)](https://man7.org/linux/man-pages/man1/lsattr.1.html)

Ví dụ, immutable có thể chặn sửa hoặc xóa; append-only hạn chế kiểu ghi được phép. Ý nghĩa từng cờ được mô tả trong [chattr(1)](https://man7.org/linux/man-pages/man1/chattr.1.html).

Lệnh báo không hỗ trợ thuộc tính không đồng nghĩa tệp không chịu mọi hạn chế khác. Đồng thời, không bỏ cờ bảo vệ chỉ vì muốn lệnh thành công: trước hết xác định ai đặt cờ và mục tiêu dữ liệu cần giữ.

Umask cũng cần được hiểu đúng: nó tham gia quyền lúc tạo đối tượng mới trong ngữ cảnh áp dụng, không tự cấp search trên thư mục cha và không sửa quyền của một tệp cũ đang bị từ chối.

## 10. Khi shell đọc được nhưng dịch vụ bị từ chối

Đến đây cần đối chiếu hai môi trường, thay vì mở quyền rộng hơn trên máy chủ.

Với systemd, thu thập cấu hình chọn lọc:

```bash
systemctl show catalog-worker.service \
    -p User -p Group -p SupplementaryGroups \
    -p WorkingDirectory -p RootDirectory -p RootImage \
    -p ProtectHome -p ProtectSystem \
    -p ReadOnlyPaths -p ReadWritePaths -p InaccessiblePaths \
    -p PrivateTmp -p MainPID \
    -p FragmentPath -p DropInPaths
```

Các chỉ thị như root riêng, `ProtectHome`, những đường chỉ đọc hoặc không truy cập được có thể thay đổi góc nhìn và khả năng truy cập của tiến trình. `ReadWritePaths` không tự cấp quyền DAC mà UID/GID chưa có và không làm một hệ thống tệp nền chỉ đọc trở thành ghi được. [systemd.exec(5)](https://man7.org/linux/man-pages/man5/systemd.exec.5.html)

Cần xem cả unit và drop-in thật, vì một tệp trên đĩa chưa chắc là toàn bộ cấu hình manager đang áp dụng.

### Các câu hỏi phân biệt môi trường

- Đường dẫn tuyệt đối đang được hiểu dưới root nào?
- Dịch vụ có nhìn thấy đúng bản mount và đích symlink không?
- Dữ liệu nằm trong home nhưng `ProtectHome` đang hạn chế nó không?
- Dịch vụ có được ghi đúng vùng trạng thái dự kiến không?
- Dữ liệu trong `/tmp` có bị tách khỏi `/tmp` mà terminal đang nhìn không?
- UID/GID và các nhóm của tiến trình hiện tại có trùng dự kiến sau thay đổi không?

Một kết quả `sudo -u catalog-worker cat ...` thành công ngoài sandbox chỉ chứng minh một lần đọc trong môi trường đó. Nó không phủ nhận khả năng dịch vụ bị chặn bởi namespace hoặc policy riêng.

Phương án sửa có thể là đặt dữ liệu vào vị trí được thiết kế cho dịch vụ, điều chỉnh đường cấu hình hoặc thêm quyền tại đúng lớp đã xác minh. Không mặc định tắt toàn bộ sandbox để đồng nhất dịch vụ với terminal.

## 11. Kiểm tra AppArmor trên Ubuntu khi có bằng chứng phù hợp

AppArmor có thể hạn chế một chương trình theo profile ngay cả khi quyền sở hữu, mode và ACL cho phép.

Quan sát trạng thái và log trong thời gian liên quan bằng tài khoản có quyền đọc:

```bash
sudo aa-status
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Tìm bản ghi từ chối gắn với đúng chương trình, PID, đường dẫn và thời điểm. Những trường như `profile`, `operation`, `name`, `requested_mask` và `denied_mask` giúp xác định chính sách và thao tác liên quan. Không có bản ghi không đủ để loại AppArmor trong mọi trường hợp; cách log và các deny tường minh có thể ảnh hưởng bằng chứng. [Ubuntu: AppArmor](https://ubuntu.com/server/docs/how-to/security/apparmor/)

Một dòng dữ liệu minh họa:

```text
apparmor="DENIED" operation="open" profile="catalog-worker"
name="/srv/catalog/exports/daily.csv" requested_mask="r" denied_mask="r"
```

Nếu có bản ghi khớp, hướng điều tra là profile và nhu cầu truy cập đó. Đổi tệp thành `0777` không cấp quyền vượt qua một deny của profile.

Xác nhận truy cập có nằm trong thiết kế dịch vụ không, rồi điều chỉnh cấu hình hoặc policy hẹp phù hợp với cách quản lý của hệ thống. Không tắt AppArmor toàn máy như bước sửa mặc định.

Với ứng dụng đóng gói có cơ chế confinement riêng, cần xem đường dẫn và cơ chế cấp quyền của gói. Chỉ vì người dùng trên host mở được tệp không có nghĩa ứng dụng bị giới hạn cũng được mở.

## 12. Quy trình chẩn đoán từ đầu đến cuối

Có thể dùng trình tự sau cho một ca cụ thể:

```text
Ghi thao tác, lỗi và thời điểm
          |
          v
Xác nhận tiến trình và UID/GID/nhóm đang sống
          |
          v
Xác nhận đường dẫn, nơi bắt đầu và symlink
          |
          v
Đi từng thư mục: cần search ở đâu?
          |
          v
Xét quyền trên đối tượng cuối hoặc thư mục chứa tên
          |
          v
Đọc ACL và mask ở những thành phần liên quan
          |
          v
Nếu chưa giải thích được:
mount, thuộc tính, namespace, policy và trace
          |
          v
Sửa đúng lớp đã chứng minh rồi thử lại ca ban đầu
```

Khi đã xác định một điểm chặn, ghi rõ đó là **một điểm chặn đã chứng minh**. Có thể còn điểm chặn phía sau mà lần truy cập chưa tới được. Sau mỗi thay đổi, thử lại và kiểm tra phần còn lại của chuỗi.

### Chọn thay đổi theo nhu cầu

| Nguyên nhân đã xác minh | Hướng sửa có thể phù hợp |
|---|---|
| Thiếu nhóm trong tiến trình cũ | Thiết lập phiên hoặc vòng đời tiến trình nhận đúng nhóm |
| Thư mục cha thiếu search cho danh tính cần dùng | Cấp quyền đi qua đúng nhóm hoặc ACL theo chính sách |
| Sai UID/GID sở hữu sau di chuyển | Đối chiếu nguồn/đích rồi sửa chủ đúng phạm vi |
| ACL mask làm mất quyền cần thiết | Thiết kế lại tập ACL và mask, xem ảnh hưởng đến các mục khác |
| Symlink trỏ vào home riêng | Đặt dữ liệu vào đường dịch vụ phù hợp hoặc sửa đích triển khai |
| Ứng dụng cần tạo tệp tạm | Cấp đúng thư mục làm việc/đầu ra, không chỉ mode tệp cũ |
| Mount hoặc sandbox chủ ý chỉ đọc | Sửa nơi ứng dụng ghi hoặc chính sách vùng ghi đã xác định |
| AppArmor chặn một truy cập hợp lệ | Điều chỉnh cấu hình/profile cụ thể theo thiết kế |

Đây là các hướng suy luận, không phải yêu cầu cấp mọi quyền trong bảng. Thay đổi cần khớp quyền đã được cho phép trong môi trường thật.

### Kiểm chứng kết quả

Một ca chỉ được coi đã xử lý khi:

1. Đúng thao tác ban đầu thành công dưới danh tính dự kiến.
2. Đường dẫn và môi trường thử khớp ứng dụng đang sử dụng.
3. Không còn dựa vào quyền root hoặc một phiên khác để che kết quả.
4. Quyền mở thêm không vượt nhu cầu.
5. Những bước phụ của ứng dụng như lưu tạm, rename hoặc ghi log cũng hoạt động nếu thuộc ca.
6. Cấu hình lâu dài tương ứng đã được cập nhật nếu cần, để bản triển khai hoặc restart sau không dựng lại lỗi.

Đừng sửa một lớp cục bộ bằng tay rồi bỏ qua hệ thống quản lý cấu hình có thể thay lại giá trị sau đó.

## 13. Thực hành: tệp cho đọc nhưng đường dẫn bị chặn

Phần này chỉ thay quyền trong một thư mục mới dưới home. Dùng tài khoản Ubuntu thông thường, không chạy bằng root và không dùng `sudo` cho phép thử.

### Bước 1: tạo cây thử

```bash
id
id -u
```

Nếu UID là `0`, chuyển sang phiên người dùng thông thường trước khi học theo kết quả dự kiến.

Trong một phiên Bash:

```bash
lab_root=$(umask 077; mktemp -d "$HOME/path-permission.XXXXXX")
printf 'lab_root=%s\n' "$lab_root"
```

Chỉ tiếp tục khi lệnh thành công và in đúng một thư mục mới dưới home của bạn. Giữ nguyên biến `lab_root` trong phiên này.

Tạo dữ liệu:

```bash
mkdir -p -- "$lab_root/gate/data"
printf '%s\n' 'sample report' > "$lab_root/gate/data/report.txt"
chmod u=rwx,go= -- "$lab_root" "$lab_root/gate" "$lab_root/gate/data"
chmod u=rw,go=r -- "$lab_root/gate/data/report.txt"
```

Các lệnh đặt mode rõ ràng cho đúng đối tượng mới. Nếu vùng thử có ACL mở rộng, giữ lại dữ kiện và đối chiếu trước khi áp dụng mô hình thuần bit.

### Bước 2: ghi nhận trạng thái hoạt động

```bash
id
namei -l -- "$lab_root/gate/data/report.txt"
cat -- "$lab_root/gate/data/report.txt"
```

Dự kiến đọc được `sample report`. Trước khi tạo lỗi, bạn đã có một trạng thái đối chiếu hoạt động.

### Bước 3: bỏ search ở một thư mục giữa đường

```bash
chmod u=rw,go= -- "$lab_root/gate"
cat -- "$lab_root/gate/data/report.txt"
```

Dự kiến `cat` báo thiếu quyền. Tệp cuối không bị đổi mode; điểm thay đổi là `gate` mất owner-search.

Xem chuỗi:

```bash
namei -l -- "$lab_root/gate/data/report.txt"
ls -ld -- "$lab_root/gate"
```

Công cụ có thể dừng hoặc báo lỗi khi đi sâu qua `gate`. Đừng tăng quyền của `report.txt` để giải quyết vì lần truy cập hiện chưa đi qua được thư mục giữa đường.

### Bước 4: kết luận trước khi sửa

Hoàn thành câu:

```text
Tiến trình của tôi khớp lớp owner tại gate.
Gate có rw- nhưng thiếu x.
Thao tác mở report.txt bị chặn khi tìm tên phía dưới gate.
Mode của tệp cuối không phải nguyên nhân đã chứng minh trong bước này.
```

Đây là cách diễn đạt nguyên nhân theo danh tính, đối tượng, quyền thiếu và thao tác.

### Bước 5: sửa đúng một bit

```bash
chmod u+x -- "$lab_root/gate"
namei -l -- "$lab_root/gate/data/report.txt"
cat -- "$lab_root/gate/data/report.txt"
```

Dự kiến đọc được lại. Không cần mở group hoặc others ở `gate` vì ca này chỉ phục vụ owner đang thao tác.

### Bước 6: dọn các đối tượng đã tạo

Sau khi xong và chưa đưa dữ liệu riêng khác vào cây thử:

```bash
rm -- "$lab_root/gate/data/report.txt"
rmdir -- "$lab_root/gate/data"
rmdir -- "$lab_root/gate"
rmdir -- "$lab_root"
unset lab_root
```

Nếu một thư mục còn nội dung, kiểm tra chính thư mục thử trước. Không đổi sang lệnh xóa đệ quy để bỏ qua nguyên nhân chưa rõ.

## 14. Bài tập: tìm điểm chặn trên đường dẫn

### Dữ kiện

Một tiến trình có filesystem UID `998`, filesystem GID `998` và nhóm bổ sung `2400`. GID `2400` là `reports`.

Cây quyền:

| Đường dẫn | UID sở hữu | GID sở hữu | Mode |
|---|---|---|---|
| `/` | `0` | `0` | `0755` |
| `/srv` | `0` | `0` | `0755` |
| `/srv/catalog` | `0` | `2400` | `0750` |
| `/srv/catalog/exports` | `0` | `2400` | `0740` |
| `/srv/catalog/exports/daily.csv` | `1001` | `2400` | `0640` |

Giả sử không có symlink, ACL mở rộng, capability hoặc lớp hạn chế khác. Hệ thống tệp đọc ghi bình thường. Tiến trình yêu cầu mở `daily.csv` để đọc.

### Câu hỏi

1. Tiến trình áp dụng lớp quyền nào tại `catalog` và `exports`?
2. Điểm chặn đã xác định nằm ở đâu, thiếu quyền nào?
3. Chỉ đổi `daily.csv` thành `0644` có sửa được ca này không?
4. Nếu chính sách cho phép nhóm `reports` đi qua `exports`, thay đổi nhỏ nào phù hợp?
5. Sau sửa đó, tiến trình có được ghi nội dung `daily.csv` không?

### Tự đối chiếu

1. Group, vì UID không khớp owner và tiến trình thuộc GID `2400`.
2. `exports` có group `r--`, thiếu `x` để tìm tên phía dưới.
3. Không. Tiến trình vẫn bị chặn tại thư mục cha.
4. Cấp group-search trên đúng `exports`, chẳng hạn thay từ `0740` thành `0750` theo chính sách đã cho.
5. Không. Group của tệp vẫn là `r--`; việc đi qua thư mục không tự cấp file-write.

## 15. Bài tập: tên người dùng đúng nhưng nhóm tiến trình cũ

### Dữ kiện

Tài khoản `lan` có UID `1001`. Quản trị viên vừa thêm Lan vào nhóm `reports`, GID `2400`.

Thông tin hiện tại từ cơ sở dữ liệu:

```text
id lan
uid=1001(lan) gid=1001(lan) groups=1001(lan),2400(reports)
```

Terminal được mở từ trước:

```text
id
uid=1001(lan) gid=1001(lan) groups=1001(lan)
```

Đường dẫn `/srv/reports/a.csv` có:

- `/` và `/srv`: `0755`, root sở hữu.
- `/srv/reports`: `0750`, root:reports.
- `a.csv`: `0640`, UID `998` và GID `2400`.
- Không có ACL hoặc lớp hạn chế khác.

### Câu hỏi

1. Terminal cũ có đọc được tệp không?
2. Vì sao `id lan` chưa chứng minh mọi tiến trình của Lan đã có GID `2400`?
3. Có cần mở others-read/search để sửa dữ liệu quyền trong ca này không?
4. Cần kiểm chứng lại ở đâu sau khi thiết lập một phiên mới phù hợp?

### Tự đối chiếu

1. Không. Tiến trình cũ không có GID `2400`, nên dùng others tại `/srv/reports` và thiếu search.
2. Một lệnh tra dữ liệu tài khoản; lệnh còn lại quan sát trạng thái của tiến trình hiện tại.
3. Không theo nhu cầu đã nêu. Vấn đề được chứng minh là danh tính phiên cũ chưa nhận nhóm mới, không phải mọi người đều cần quyền trên thư mục.
4. Xem `id` ngay trong phiên mới, rồi đọc lại đúng đường dẫn bằng phiên đó.

## 16. Bài tập: cùng đường dẫn nhưng khác sandbox

### Dữ kiện

Một dịch vụ giả định chạy bằng tài khoản `catalog-worker`, UID `998`:

- Đường ứng dụng cần đọc là `/home/linh/catalog/input.csv`.
- Trên host, mọi thư mục dẫn đến tệp đều cho UID `998` search và tệp cho UID đó read qua quyền phù hợp.
- Phép đọc thử ngoài unit bằng danh tính `catalog-worker` thành công.
- Tiến trình trong unit vẫn bị từ chối khi đọc.
- Unit đang dùng `ProtectHome=yes`; không có ngoại lệ cấp vùng dữ liệu đó.
- Các nguồn chặn khác không có trong ca.

### Câu hỏi

1. Đổi mode tệp thành `0777` có giải quyết đúng lớp đã cho không?
2. Phép thử ngoài unit đã bỏ sót dữ kiện nào?
3. Nếu đây là dữ liệu dịch vụ hợp lệ, hướng sửa nào nên được xem xét?
4. Cần kiểm chứng lại dưới ngữ cảnh nào?

### Tự đối chiếu

1. Không. Dữ kiện đã chứng minh quyền truy cập ngoài sandbox cho phép; lớp cần xét là giới hạn home của unit.
2. Góc nhìn và policy khởi chạy của dịch vụ, dù tên tài khoản giống nhau.
3. Đặt dữ liệu vào vị trí được thiết kế cho dịch vụ và cấp quyền thích hợp, hoặc điều chỉnh policy hẹp sau khi xác nhận nhu cầu. Không cần mở toàn bộ home cho dịch vụ chỉ để né phân tích.
4. Trong lần chạy dịch vụ đã áp dụng cấu hình tương ứng, với đúng đường dẫn ứng dụng thật sự dùng.

## 17. Mẫu ghi nhận kết luận chẩn đoán

Một ghi nhận ngắn có thể dùng mẫu:

```text
Thao tác và thời điểm:
Chương trình/PID hoặc phiên:
UID/GID và nhóm đang sống:
Đường dẫn đầu vào, nơi bắt đầu, đích symlink:
Thành phần bị chặn đã chứng minh:
Quyền hoặc policy liên quan:
Bằng chứng quan sát:
Thay đổi đã áp dụng:
Kết quả thử lại dưới ngữ cảnh gốc:
Phần chưa kiểm chứng:
```

Ví dụ kết luận tốt:

> Tiến trình UID 998 thuộc nhóm reports mở báo cáo để đọc. Nó đi qua được /srv/catalog nhưng thiếu group-search tại exports, có mode 0740. Sau khi cấp đúng group-search theo chính sách, lần đọc bằng cùng danh tính thành công; quyền ghi tệp vẫn không được cấp.

Kết luận “đã chmod và hết lỗi” chưa cho người khác biết nguyên nhân, phạm vi mở quyền và khả năng lỗi quay lại.

Chẩn đoán trên toàn đường dẫn giúp tìm đúng chỗ kiểm tra: danh tính nào đang đi qua thư mục nào, ứng dụng muốn làm gì và lớp chính sách nào quyết định kết quả. Từ đó có thể sửa hẹp và giữ được bằng chứng cho lần vận hành sau.
