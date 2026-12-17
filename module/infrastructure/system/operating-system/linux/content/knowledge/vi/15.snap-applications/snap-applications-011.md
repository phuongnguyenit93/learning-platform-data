# Chẩn đoán lỗi khởi chạy, phân quyền và dung lượng của Snap

## 1. Mục tiêu và môi trường

Trong chương Ứng dụng Snap của module OPERATING_SYSTEM_LINUX, bài này đưa ra một quy trình chẩn đoán cho Ubuntu: xác định thao tác lỗi, thu bằng chứng ở đúng lớp, thay đổi có mục tiêu rồi kiểm tra lại chức năng. Mục tiêu là giải thích được nguyên nhân, không chỉ làm thông báo lỗi biến mất.

Sau bài học, bạn có thể:

- Phân biệt không tìm thấy command, lỗi launcher, lỗi daemon và lỗi của chính ứng dụng.
- Đối chiếu UID, đường dẫn, confinement, interface và log khi truy cập bị từ chối.
- Tách filesystem ảnh snap chỉ đọc khỏi filesystem chứa archive và dữ liệu ghi được.
- Đọc dung lượng, inode, revision giữ lại, snapshot và dữ liệu ứng dụng.
- Chọn biện pháp xử lý trong phạm vi đã hiểu, bảo toàn dữ liệu và khả năng phục hồi.
- Viết báo cáo ngắn với nguyên nhân, bằng chứng và kết quả kiểm tra.

Thực hành trên VM Ubuntu có systemd, snapd hoạt động, Bash và tài khoản thường có sudo. Phòng thực hành có nhánh cài mới hello-world và tạo marker không bí mật. Nếu snap này đã được dùng trước, bỏ nhánh cài/gỡ hoặc dùng VM khác.

Không cố ý làm đầy filesystem, tạo hàng triệu file, dừng snapd, phá mount hoặc đổi profile bảo mật để tạo sự cố. Các lệnh là hướng dẫn để người học tự chạy; việc biên soạn bài không đồng nghĩa đã thực thi chúng trên một máy Ubuntu cụ thể.

## 2. Bắt đầu bằng một mô tả lỗi có thể kiểm tra

“Snap không chạy” có thể là nhiều vấn đề khác nhau:

| Mô tả cụ thể | Nhánh điều tra đầu tiên |
| --- | --- |
| Shell báo command not found | Tên command, alias, PATH và trạng thái cài |
| Lệnh snap không liên lạc được daemon | Socket/service cục bộ và log snapd |
| snap run tạo lỗi trước khi ứng dụng xuất hiện | Launcher, mount, runtime/base và confinement |
| GUI hiện rồi thoát | Log ứng dụng, phiên đồ họa, cấu hình hoặc crash |
| Chương trình chạy nhưng không mở được một file | Path, quyền Unix, interface, portal và mode |
| Install/refresh/remove báo thiếu chỗ | Filesystem chứa dữ liệu thao tác, dung lượng và inode |
| Ứng dụng ghi database lỗi dù list vẫn có snap | Dữ liệu ghi được, quyền, quota, filesystem và logic ứng dụng |

Ghi tối thiểu: tên snap, command, thao tác, tài khoản chạy, đường dẫn liên quan, thời điểm, lỗi nguyên văn và lần cuối từng hoạt động.

Đừng quy ngay cho refresh chỉ vì lỗi xuất hiện cùng ngày cập nhật. Mạng, phiên desktop, dữ liệu hoặc quyền cũng có thể đã thay đổi.

### 2.1. Cây quyết định ngắn

```text
Có gọi đúng chương trình không?
  ├─ Chưa → tên, PATH, alias, snap list/info
  └─ Có
      ├─ Lỗi quản lý/cài/refresh → daemon, change/tasks, mạng, chỗ trống
      └─ Lỗi lúc chạy
          ├─ Chưa vào ứng dụng → launcher, runtime, mount, policy
          ├─ Vào rồi bị từ chối truy cập → UID/path/DAC/interface/log
          └─ Ghi dữ liệu thất bại → filesystem đích, inode/quota, read-only
```

Cây giúp chọn bước đọc tiếp, không thay thế bằng chứng thực. Một ứng dụng có thể gặp đồng thời hai vấn đề; xử lý chúng thành các giả thuyết riêng.

## 3. Ghi trạng thái nền trước khi sửa

Với tên snap đã xác minh:

```text
snap version
snap debug confinement
snap list --all ten-snap
snap info --verbose ten-snap
snap connections ten-snap
snap services ten-snap
snap changes
```

ten-snap là chỗ giữ chỗ. Không chạy lệnh thay đổi theo một tên chưa xác nhận.

| Bằng chứng | Giúp biết |
| --- | --- |
| snap version | Client, daemon và nền tảng mà hệ thống báo |
| debug confinement | Mức hỗ trợ confinement của môi trường |
| list --all | Revision hiện hành và revision còn giữ |
| info --verbose | Metadata, command, tracking và thông tin liên quan |
| connections | Plug/slot thực sự đang nối |
| services | Snap có daemon nào và trạng thái nào |
| changes/tasks | Thao tác quản lý đã đi qua các bước gì |

Trường hợp CLI không kết nối được daemon, một phần lệnh trên có thể thất bại. Ghi lỗi đó rồi chuyển sang kiểm tra service; không lặp cả danh sách liên tục.

Đọc theo timestamp và revision. Output từ Store có thể nói về bản đang được công bố, trong khi lỗi xảy ra ở artifact cục bộ khác. Không trộn dữ liệu của hai thời điểm thành một trạng thái tưởng tượng.

## 4. Nhánh khởi chạy: tên, PATH và command

### 4.1. Cùng tên ứng dụng chưa chắc cùng bản cài

Một máy có thể có executable từ APT, Snap hoặc tệp tự chép cùng tên. Hỏi shell đang chọn gì:

```text
type -a ten-command
command -v ten-command
snap aliases ten-snap
snap info ten-snap
```

Đọc phần commands trong info. Command phụ thường có dạng ten-snap.ten-app; alias có thể ngắn hơn. Không đoán rằng tên package luôn chính là mọi command nó cung cấp.

Nếu command có trong Snap nhưng shell không thấy nó, có thể PATH chưa có /snap/bin trong phiên hiện tại hoặc alias không như dự tính.

### 4.2. Dùng snap run để tách một giả thuyết

```text
snap run ten-snap.ten-app
```

Nếu snap run đúng command chạy được nhưng lệnh ngắn bị command not found, hướng điều tra là tên/alias/PATH, chưa có lý do cài lại hoặc đổi confinement.

Không chép executable từ /snap sang /usr/local/bin để chữa PATH. Việc đó có thể bỏ qua wrapper, chọn nhầm revision và tạo một bản ngoài quản lý.

Không chạy trực tiếp binary sâu dưới /snap để so với snap run như thể hai môi trường tương đương.

### 4.3. Installed không có nghĩa mọi tên con tồn tại

snap list có tên ứng dụng chỉ xác nhận trạng thái quản lý ở mức snap. Nó không chứng minh một command bạn tự gõ tồn tại trong revision hiện tại.

Một command bị đổi tên hoặc không còn trong revision cần được đối chiếu với metadata/tài liệu. Cài lại nguyên artifact không tự tạo một tên command sai.

## 5. Nhánh khởi chạy: daemon, change và môi trường

### 5.1. Phân biệt socket cục bộ với Store từ xa

```bash
systemctl status snapd.socket snapd.service --no-pager
journalctl -u snapd.service --since '-10 min' --no-pager
```

Lỗi Cannot communicate with server hoặc connection refused từ CLI có thể liên quan socket/daemon trên chính máy. Nó không tự có nghĩa Store đang ngừng hoạt động.

Đọc service lẫn socket vì cơ chế kích hoạt và trạng thái tại thời điểm quan sát có thể khác. Nếu quyền đọc journal không đủ, dùng sudo cho truy vấn cần thiết theo quyền quản trị máy.

Tài liệu [Fix common issues](https://snapcraft.io/docs/how-to-guides/manage-snaps/fix-common-issues/) phân biệt vấn đề daemon và truy cập mạng. Chỉ restart khi có căn cứ, biết change nào đang chạy và chấp nhận tác động; không bắt đầu bằng reboot hoặc restart toàn hệ thống.

### 5.2. Đọc task của đúng thao tác

```bash
snap changes
```

Lấy ID từ dòng liên quan tới thao tác lỗi rồi dùng:

```text
snap tasks ID-da-xac-dinh
```

Task tải artifact, chuẩn bị prerequisite, mount, hook hoặc cấu hình có thể cho biết lỗi sớm hơn thông báo cuối. Một change có trạng thái Doing chưa chắc treo; cần thời gian, tiến độ và task cụ thể.

Không abort một change chỉ vì muốn chạy lệnh khác ngay. Abort là yêu cầu thay đổi trạng thái có giới hạn riêng, không bảo đảm mọi tác động được đảo ngược.

Không xóa state, lock hoặc thư mục task để giải “change in progress”.

### 5.3. Tách lỗi launcher khỏi ứng dụng

Với command nhỏ, có thể chạy một lần cùng tài khoản trong terminal và giữ stdout/stderr. Không tự động chạy lại một thao tác nghiệp vụ có thể gửi giao dịch hoặc sửa dữ liệu.

Các công cụ đọc thêm:

```text
snap run --debug-log ten-snap.ten-app
snap run --trace-exec ten-snap.ten-app
snap run --shell ten-snap.ten-app
```

--debug-log hỗ trợ giai đoạn khởi chạy sớm; --trace-exec quan sát thời gian exec; --shell vào môi trường command để kiểm tra. Chúng không tự sửa lỗi và cũng thực sự khởi tạo môi trường/thực thi theo cách tương ứng.

Đọc help của bản cài trước khi dùng. Không áp các tùy chọn trace hàng loạt lên một ứng dụng đang có nhiều dữ liệu. Cú pháp run được mô tả trong [snap(8)](https://manpages.debian.org/bookworm/snapd/snap.8.en.html).

### 5.4. GUI, phiên và dịch vụ cần bằng chứng khác

Một snap GUI có thể cần phiên Wayland/X11, portal hoặc runtime đồ họa. Chạy GUI bằng sudo từ SSH không phải phép thử tương đương với chạy trong desktop của người dùng.

Với service:

```text
snap services ten-snap
sudo snap logs -n=100 ten-snap.ten-service
```

Dùng tên service thực từ bảng. snap logs phục vụ dịch vụ Snap; đừng đòi một command CLI ngắn phải có log ở đó.

Nếu ứng dụng crash, đọc log ứng dụng và dữ liệu crash có sẵn theo cấu hình host. Cài thành công chỉ xác nhận một lớp, không chứng minh readiness nghiệp vụ.

## 6. Nhánh phân quyền: bắt đầu từ cùng UID và đường dẫn

### 6.1. Lớp quyền Unix

Với tài nguyên đã xác minh:

```text
id
stat /duong/dan/da-xac-minh
namei -l /duong/dan/da-xac-minh
findmnt -T /duong/dan/da-xac-minh
```

Đọc quyền đi qua các thư mục cha, mode/owner, ACL nếu có và mount options. Một file mode 0644 vẫn có thể không truy cập được nếu thư mục cha không cho phép.

Cùng một tên đường dẫn trong môi trường host và snap có thể được nhìn qua mount namespace khác. Dùng đúng path tuyệt đối và phân biệt direct path với đường portal.

### 6.2. Lớp confinement/interface

```text
snap info --verbose ten-snap
snap list ten-snap
snap connections ten-snap
```

Đọc mode hiện hành, không chỉ nhãn mà package dự định. Strict trên một môi trường confinement partial không được coi là cùng điều kiện với Ubuntu VM hỗ trợ đầy đủ.

Một plug được khai báo nhưng Slot=- chưa được kết nối. Một Slot cụ thể cùng Notes=- vẫn có thể là connection hoạt động; Notes không phải cột duy nhất để đọc trạng thái.

Interface không tự đổi owner, mount ổ, cấp root hoặc tạo thiết bị. Ngược lại, chmod file không mở một đường truy cập mà profile không cho phép.

### 6.3. File ẩn, ổ ngoài và payload là ba ca khác nhau

| Tài nguyên | Cần xét |
| --- | --- |
| Tệp không ẩn trong home | home interface, quyền Unix và đường dẫn |
| Tệp cấu hình ẩn | Quyền đường dẫn cụ thể như personal-files hoặc portal nếu ứng dụng hỗ trợ |
| File trên /media hoặc /mnt | Phạm vi removable-media, mount và quyền filesystem |
| Payload dưới /snap | Ảnh chỉ đọc; không phải nơi ghi dữ liệu |
| SNAP_USER_DATA/COMMON | Vùng dữ liệu người dùng riêng, vẫn cần đúng ngữ cảnh và đủ tài nguyên |

Không nối mọi interface chỉ vì lỗi chung Permission denied. Xác định chức năng tối thiểu cần đạt và cơ chế phù hợp.

Sudo không tự tắt strict confinement; classic không tự biến tài khoản thường thành root. Không dùng --classic hoặc --devmode như một bản sửa mặc định.

## 7. Đọc denial mà không kết luận quá dữ kiện

Ghi mốc trước một lần thử có giới hạn, sau đó đọc log:

```text
sudo journalctl -k --since "MOC-THOI-GIAN" --no-pager
```

Lọc theo profile, tên snap và đường dẫn sau khi đã xem dữ kiện liên quan. Một AppArmor event thường có profile, operation, name, pid, requested_mask và denied_mask.

Bằng chứng tốt là: cùng thời điểm, đúng command/profile, đúng tài nguyên và đúng loại thao tác đang lỗi. Một dòng DENIED của snap khác không giải thích ca hiện tại.

Không có dòng khớp có thể do lỗi ở lớp khác, khoảng thời gian, quyền đọc, audit/log hoặc rate limit. Nó không tự chứng minh “chắc chắn không có giới hạn”.

Seccomp liên quan syscall; không giải một seccomp violation bằng chmod file. Các phương pháp và kiểu log được mô tả trong [Debug snaps](https://snapcraft.io/docs/how-to-guides/snap-development/debug-snaps/).

Chỉ thu log cần thiết, tránh dump env, token, nội dung tài liệu hoặc báo cáo toàn máy lên nơi công khai. Log debug có thể chứa đường dẫn và tham số riêng.

## 8. Nhánh dung lượng: hỏi đúng filesystem

### 8.1. Ba phép đo khác nhau

| Công cụ | Câu hỏi chính |
| --- | --- |
| df theo một đường dẫn | Filesystem chứa đường dẫn còn bao nhiêu block/dung lượng? |
| df -i | Filesystem đó còn inode không? |
| du theo một cây thư mục | Những file/cây đã chọn đang chiếm bao nhiêu theo cách đo của du? |
| findmnt -T | Đường dẫn thực thuộc mount nào và có options gì? |
| snap list --all / saved | Những revision/snapshot nào được công cụ quản lý biết tới? |

Với Ubuntu đã có các thư mục chuẩn:

```bash
df -hT /var/lib/snapd /var/snap "$HOME"
df -i /var/lib/snapd /var/snap "$HOME"
findmnt -T /var/lib/snapd
findmnt -T /var/snap
findmnt -T "$HOME"
```

Nếu đường dẫn chưa tồn tại, ghi nhận bố trí máy thay vì tự tạo nó cho lệnh đọc. /home và /var có thể ở các filesystem khác nhau; nhiều dòng df cũng có thể cùng chỉ một filesystem.

Còn 5 GiB ở home không giúp một /var riêng đã hết chỗ. Ngược lại, /var còn chỗ nhưng quota của tài khoản/home hết vẫn có thể làm ứng dụng không ghi được.

### 8.2. Đừng cộng mount ảnh vào dung lượng host

Ảnh .snap được giữ dưới /var/lib/snapd/snaps và được mount chỉ đọc dưới /snap trên Ubuntu thông thường. df có thể báo ảnh SquashFS sử dụng 100% vì nó là ảnh đã tạo đủ nội dung, không phải volume ghi cần chỗ trống.

Điều đó không tự chứng minh ổ chứa /var hết chỗ. Phải đo filesystem lưu archive hoặc dữ liệu đang ghi.

Đừng cộng kích thước .snap, toàn bộ cây /snap và giá trị mount ảnh rồi gọi đó là tổng dung lượng thật mà snapd chiếm. Cách đo khác nhau có thể đếm lại cùng nội dung hoặc tính kích thước logic khác số block nén.

### 8.3. Những nhóm chiếm chỗ cần tách

| Nhóm | Vị trí điển hình | Cách điều tra |
| --- | --- | --- |
| Archive revision | /var/lib/snapd/snaps | list --all, kích thước archive và chính sách giữ |
| Cache tải | /var/lib/snapd/cache | Đọc dung lượng, không mặc định tất cả có thể xóa tay |
| Snapshot dữ liệu | /var/lib/snapd/snapshots | snap saved, set/snap cụ thể và mục đích giữ |
| Dữ liệu hệ thống ứng dụng | /var/snap | du theo ứng dụng; phân biệt database, cache, log |
| Dữ liệu người dùng | ~/snap | Đo đúng người dùng và ứng dụng |
| Dữ liệu khác của host | Journal, APT, ứng dụng ngoài Snap | Không đổ mọi mức dùng /var cho Snap |

Các vị trí được mô tả trong [Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

### 8.4. Inode, quota và read-only

No space left on device có thể liên quan block hoặc inode; Disk quota exceeded là dữ kiện về hạn mức cần kiểm tra theo filesystem/cấu hình tài khoản.

Read-only file system khác thiếu chỗ. Có thể ứng dụng ghi nhầm payload, hoặc filesystem ghi được của host đã chuyển read-only sau lỗi. Cần đọc mount và log I/O, không remount rw như phản xạ.

Nếu có dấu hiệu filesystem/I/O hỏng, ưu tiên bảo toàn dữ liệu và quy trình storage phù hợp. Dọn cache không sửa lỗi thiết bị.

## 9. Vì sao dung lượng download chưa là ngân sách thao tác?

Install/refresh có thể cần archive ứng dụng, base/content chưa có, chỗ cho dữ liệu được chuẩn bị và giữ revision trước. Remove mặc định còn có thể cần chỗ để tạo snapshot dữ liệu.

Ví dụ gói tải 200 MiB không đồng nghĩa 200 MiB trống luôn đủ. Tập prerequisite và dữ liệu ứng dụng mới là các dữ kiện quyết định.

snapd có tính năng kiểm tra chỗ trống trước một số thao tác, tùy phiên bản/cấu hình; tài liệu [Disk space awareness](https://snapcraft.io/docs/how-to-guides/manage-snaps/disk-space-awareness/) còn mô tả các flag thực nghiệm liên quan. Không mặc định mọi máy đã bật hoặc nó bao phủ mọi filesystem/quota và mọi lần ghi của ứng dụng.

Bài không bật/tắt các flag. Việc được phép bắt đầu giao dịch không thay giám sát tài nguyên trong suốt thao tác.

## 10. Chọn xử lý sau khi biết nhóm chiếm chỗ

### 10.1. Revision không hiện hành

snap list --all cho biết revision disabled còn giữ. Đây có thể là đường revert, không phải rác tự động.

Nếu đã quyết định bỏ một revision cụ thể sau khi kiểm dữ liệu và nhu cầu phục hồi, cú pháp quản lý là:

```text
sudo snap remove ten-snap --revision=REVISION_DA_XAC_MINH
```

Mẫu này là một quyết định có thể mất khả năng quay lại, không phải lệnh thực hành bắt buộc. Không dùng loop xóa mọi dòng disabled hoặc wildcard tên base.

### 10.2. Snapshot

snap saved giúp biết set ID, snap, revision và kích thước snapshot. Chỉ xóa snapshot đã xác định không còn cần, sau khi xét backup/retention.

snap forget là thao tác xóa snapshot không đảo ngược; có thể chọn một snap trong set theo cú pháp bản cài. Xóa cả set có thể ảnh hưởng nhiều ứng dụng. Xem [Snapshot management](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Remove --purge bỏ tạo snapshot khi gỡ, không phải cách chung để giải thiếu chỗ mà vẫn bảo toàn dữ liệu. Muốn dùng phải có quyết định dữ liệu riêng.

### 10.3. Dữ liệu ứng dụng và cache

Một database lớn dưới common không nên bị xóa vì có chữ cache ở một vị trí khác trong cây. Dùng tài liệu ứng dụng để phân biệt dữ liệu nghiệp vụ, log và cache có thể tái tạo.

Không xóa tay /var/lib/snapd/state.json, archive đang quản lý, mount hoặc thư mục revision. Việc đó có thể làm trạng thái daemon không còn khớp đĩa.

Nếu không có dữ liệu nào được phép bỏ, phương án có thể là mở rộng filesystem/volume theo quy trình storage hoặc chuyển tải có kế hoạch. Không bắt buộc “dọn cho đủ” bằng một lệnh xóa.

### 10.4. Kiểm tra sau xử lý

Đo lại đúng filesystem và nhóm thư mục, rồi thực hiện lại một phép thử nhỏ. Khôi phục dung lượng không tự chứng minh dữ liệu và ứng dụng không bị ảnh hưởng.

Ghi đã giải phóng bao nhiêu, từ đối tượng nào và mất đường phục hồi nào. Tránh báo “dọn Snap xong” khi thực tế chỉ xử lý một snapshot.


## 11. Thực hành phần đọc: khảo sát tài nguyên và trạng thái

### 11.1. Phạm vi quan sát

Phần này chỉ đọc, không thay cấu hình, không restart service và không dọn dữ liệu. Có thể làm độc lập với nhánh hello-world phía sau.

Dùng VM Ubuntu phù hợp, mở terminal và ghi thời điểm:

```bash
date --iso-8601=seconds
cat /etc/os-release
snap version
snap debug confinement
snap changes
```

Nếu snapd không phản hồi, ghi lỗi và xem service/log. Không đi tiếp coi những bảng rỗng là “không có snap nào cần quan tâm”.

### 11.2. Đo filesystem chứa dữ liệu

```bash
for path in /var/lib/snapd /var/snap "$HOME"; do
    if [ -d "$path" ]; then
        printf '\nPATH=%s\n' "$path"
        findmnt -T "$path" -o TARGET,SOURCE,FSTYPE,OPTIONS
        df -hT "$path"
        df -i "$path"
    fi
done
```

Đọc từng path thuộc filesystem nào. Nếu cùng mount, không cộng cột Avail của các dòng lặp thành nhiều phần dung lượng.

Ghi riêng block trống và inode trống. Nếu filesystem không có khái niệm inode/quota giống ví dụ, giải thích theo loại thực tế thay vì áp một ngưỡng cố định.

### 11.3. Đo các nhóm quản lý Snap

```bash
sudo du -x -h --max-depth=1 /var/lib/snapd
```

Lệnh có thể cần thời gian tùy số file. Không chạy lại liên tục khi chưa có dữ kiện mới. -x giới hạn traversal trong cùng filesystem của cây đo; nếu có mount riêng bên trong, cần nhận diện nó bằng findmnt và đo riêng.

Chỉ đo các cây tồn tại:

```bash
if [ -d /var/snap ]; then
    sudo du -x -h --max-depth=1 /var/snap
fi

if [ -d "$HOME/snap" ]; then
    du -x -h --max-depth=1 "$HOME/snap"
fi

snap list --all
snap saved
```

Các output trả lời những câu khác nhau. du nói về file đã chọn; list/saved nói về đối tượng được snapd quản lý. Kết hợp để xác định nhóm, không dùng một con số duy nhất làm lệnh xóa.

Quyền đọc, file đang đổi, sparse file, hardlink hoặc mount riêng có thể làm số đo khác nhau. Ghi giới hạn nếu gặp lỗi, không mặc định phần đọc thiếu là dung lượng bằng 0.

### 11.4. Nhận diện ảnh chỉ đọc

Nếu đã có snap và mount dưới /snap, lấy một đường dẫn revision có thật từ môi trường:

```text
findmnt -T /snap/TEN_SNAP/REVISION -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT /snap/TEN_SNAP/REVISION
```

Thay các phần giữ chỗ trước khi chạy. Không yêu cầu tạo một mount mới cho bài.

Đọc FSTYPE/OPTIONS, đối chiếu archive và filesystem host chứa nó. Một ảnh chỉ đọc 100% không phải đối tượng để “mở rộng ổ đĩa” hoặc unmount nhằm sửa thiếu chỗ ghi.

## 12. Nhánh thực hành: lỗi có giới hạn với hello-world

### 12.1. Mục tiêu

Nhánh này tạo bằng chứng để phân biệt:

- Command được Snap quản lý và cách gọi qua snap run.
- Một file host có quyền Unix phù hợp nhưng không tự thuộc quyền direct access của snap.
- Vùng dữ liệu riêng ghi được và payload chỉ đọc.
- Dữ liệu chẩn đoán cần thiết trước khi thay quyền.

Không tạo ENOSPC thật. Tình huống thiếu dung lượng/inode được phân tích bằng bảng dữ kiện ở phần sau.

### 12.2. Preflight

Chỉ cài hello-world nếu chưa có và không còn đường dẫn cùng tên cần bảo toàn:

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường cho ca thử.\n' >&2
    exit 1
fi

if ! command -v snap >/dev/null ||
   ! snap list >/dev/null; then
    printf 'STOP: chưa xác nhận được snap CLI/daemon hoạt động.\n' >&2
    exit 1
fi

if snap list hello-world >/dev/null 2>&1; then
    printf 'STOP: hello-world đã có, dùng VM khác cho chu trình bài.\n' >&2
    exit 1
fi

for path in \
    "$HOME/snap/hello-world" \
    /var/snap/hello-world \
    /snap/hello-world
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: còn đường dẫn cũ cần xác minh: %s\n' "$path" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS và snap debug confinement phù hợp với nền strict của bài. Không xóa dữ liệu cũ để vượt kiểm tra.

Đọc snap changes trước để không trộn một change đang lỗi/chạy vào ca mới. Đối chiếu snap info --verbose hello-world với [listing mẫu](https://snapcraft.io/hello-world), kiểm publisher, channel và mode trước cài.

Nếu bản hiện tại yêu cầu mode hoặc prerequisite ngoài giả định, dừng để xác minh. Không thêm classic/devmode/dangerous.

### 12.3. Tạo marker và thư mục ghi chép riêng

```bash
lab_triage_dir=$(mktemp -d "$HOME/.lab-snap-triage.XXXXXX")
```

Xác nhận lệnh thành công, biến không rỗng và là đường dẫn mới trong home. Sau đó:

```bash
chmod 0700 "$lab_triage_dir"

printf '%s\n' 'Marker giả của bài chẩn đoán Snap.' \
    > "$lab_triage_dir/host-marker.txt"

chmod 0600 "$lab_triage_dir/host-marker.txt"

id -u
stat -c 'uid=%u mode=%a path=%n' \
    "$lab_triage_dir" "$lab_triage_dir/host-marker.txt"
cat "$lab_triage_dir/host-marker.txt"

snap list --all > "$lab_triage_dir/snaps.before.txt"
snap saved > "$lab_triage_dir/snapshots.before.txt"
snap version > "$lab_triage_dir/snap-version.txt"

printf 'Ghi chép tại: %s\n' "$lab_triage_dir"
```

Marker không có nội dung thật. Thư mục bắt đầu bằng dấu chấm giúp tạo một ca direct access ngoài dữ liệu riêng của hello-world, không phải một nơi để thử credential.

### 12.4. Cài đúng snap mẫu

```bash
sudo snap install hello-world --channel=latest/stable

snap list hello-world
snap info --verbose hello-world
snap connections hello-world
snap changes
```

Cài có thể tải thêm base/prerequisite. Ghi những thay đổi thật, không mặc định mọi revision khác thay trong cùng khoảng thời gian đều do yêu cầu này.

Nếu install lỗi, dừng để đọc task trước khi thử run. Không lấy sự tồn tại của một thư mục làm bằng chứng package đã sẵn sàng.

## 13. Ca khởi chạy: phân biệt command và launcher

### 13.1. Quan sát đường chọn command

```bash
type -a hello-world
command -v hello-world
snap aliases hello-world
snap info hello-world
```

Đọc command mà metadata thực sự cung cấp. type hoặc command -v không tìm được có thể là dữ kiện về phiên/PATH, không phải bằng chứng Store chưa tải artifact.

Chạy một tác vụ nhỏ:

```bash
snap run hello-world > "$lab_triage_dir/run.stdout.txt" \
    2> "$lab_triage_dir/run.stderr.txt"

lab_triage_run_code=$?
printf 'snap run exit=%s\n' "$lab_triage_run_code"

cat "$lab_triage_dir/run.stdout.txt"
cat "$lab_triage_dir/run.stderr.txt"
```

Ghi mã trả về ngay sau lệnh, trước khi một lệnh khác ghi đè $?. Dùng stdout/stderr riêng để tránh mất lỗi.

Nếu snap run chạy được nhưng cách gọi ngắn không hoạt động, kết luận bước đầu là khác biệt tên/alias/PATH cần được xử lý. Chưa có bằng chứng cần gỡ/cài lại ứng dụng.

Nếu snap run lỗi, dùng chính stderr để chọn nhánh launcher, daemon/runtime hay ứng dụng. Không biến mỗi lỗi thành yêu cầu refresh toàn máy.

### 13.2. Đọc debug khởi chạy có giới hạn

Vì hello-world chỉ in một thông điệp rồi thoát, có thể chạy thêm một lần:

```bash
snap run --debug-log hello-world \
    > "$lab_triage_dir/debug.stdout.txt" \
    2> "$lab_triage_dir/debug.stderr.txt"

lab_triage_debug_code=$?
printf 'debug run exit=%s\n' "$lab_triage_debug_code"
```

Đọc file và tìm bước phát sinh lỗi nếu có. Một số môi trường không sinh nhiều dòng khi mọi thứ bình thường; đừng tạo lỗi hệ thống chỉ để có log dài.

Với ứng dụng thực có tác dụng nghiệp vụ, không sao chép thói quen chạy lại nhiều lần. Cần tác vụ tái hiện an toàn và giới hạn.

## 14. Ca phân quyền: cùng UID, hai ngữ cảnh

### 14.1. Vào môi trường của đúng command

Ở host:

```bash
lab_triage_since=$(date --iso-8601=seconds)

printf 'Path marker cần nhập trong snap shell: %s\n' \
    "$lab_triage_dir/host-marker.txt"

cd -- "$HOME"
snap run --shell hello-world
```

Trong shell snap, các biến shell host không được mặc định tồn tại. Chỉ in dữ kiện cần thiết:

```bash
id -u
printf 'snap=%s revision=%s\n' "$SNAP_NAME" "$SNAP_REVISION"
printf 'payload=%s\n' "$SNAP"
printf 'user-data=%s\n' "$SNAP_USER_DATA"
printf 'user-common=%s\n' "$SNAP_USER_COMMON"

cat /proc/self/attr/current
```

Đọc profile nếu nền cung cấp thông tin đó. Không dump toàn bộ env, không chạy ứng dụng bằng root để thay điều kiện của bài.

### 14.2. Thử dữ liệu riêng có kích thước nhỏ

Vẫn ở shell snap:

```bash
if [ -z "${SNAP_USER_COMMON:-}" ]; then
    printf 'STOP: không có biến dữ liệu như giả định.\n' >&2
else
    mkdir -p "$SNAP_USER_COMMON"
    lab_own_marker="$SNAP_USER_COMMON/lab-triage-marker.txt"

    if [ -e "$lab_own_marker" ] || [ -L "$lab_own_marker" ]; then
        printf 'STOP: marker đã tồn tại, không ghi đè.\n' >&2
    else
        printf '%s\n' 'Marker nhỏ trong dữ liệu riêng.' \
            > "$lab_own_marker" &&
        cat "$lab_own_marker"
    fi
fi
```

Bài chỉ tạo một file vài chục byte. Nếu không ghi được, ghi nguyên lỗi và phân loại theo đường dẫn, permission, filesystem, quota hoặc trạng thái môi trường.

Không dùng dd, fallocate hoặc vòng lặp tạo file để làm đầy filesystem nhằm “thử dung lượng”.

### 14.3. Thử direct read marker host

```bash
printf 'Nhập đúng path tuyệt đối host-marker.txt của bài: '
IFS= read -r lab_host_marker

cat "$lab_host_marker"
lab_read_code=$?

printf 'direct read exit=%s\n' "$lab_read_code"
```

Nhập đúng path đã in, không thêm dấu nháy, không dùng ~/$HOME. Chỉ dùng marker giả của bài.

Trên nền strict đã xác nhận, marker mới trong thư mục ẩn ngoài dữ liệu riêng không có quyền direct access phù hợp thường bị từ chối. Nếu vậy, giữ nguyên mode và connections để bảo toàn bằng chứng.

Nếu đọc thành công hoặc lỗi khác, ghi đúng quan sát. Kiểm nền, mode, command/profile, đường dẫn và quyền khác trước khi kết luận có lỗi bảo mật hoặc “strict không hoạt động”.

Thoát shell:

```bash
exit
```

### 14.4. Đối chiếu ở host và log

```bash
id -u
cat "$lab_triage_dir/host-marker.txt"
namei -l "$lab_triage_dir/host-marker.txt"

sudo journalctl -k --since "$lab_triage_since" --no-pager |
    grep -F 'apparmor="DENIED"' |
    grep -F 'profile="snap.hello-world.'
```

Khi host cùng UID đọc được nhưng snap bị denial đúng path/profile/time, có bằng chứng về sự khác biệt ngữ cảnh truy cập.

Nếu file không tồn tại trong view hoặc path nhập sai, chưa được gọi đó là AppArmor từ chối đọc. Nếu log không có dòng, ghi giới hạn quan sát thay vì tự tạo một kết luận.

Không connect thêm interface để biến kết quả thành xanh: mục tiêu ca này là chẩn đoán một truy cập chưa được cấp.

## 15. Ca dung lượng: đo riêng payload và dữ liệu

### 15.1. Payload mount của snap mẫu

Sau khi hello-world đã cài và chạy:

```bash
lab_triage_mount=$(readlink -f -- /snap/hello-world/current)
printf 'Payload path: %s\n' "$lab_triage_mount"
```

Chỉ dùng path khi trỏ đúng revision của snap mẫu. Nếu bố trí môi trường khác, xác định lại thay vì tạo symlink để khớp bài.

```bash
findmnt -T "$lab_triage_mount" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT "$lab_triage_mount"
```

Đối chiếu ảnh read-only với filesystem chứa archive:

```bash
findmnt -T /var/lib/snapd/snaps
df -hT /var/lib/snapd/snaps
df -i /var/lib/snapd/snaps
```

Cột 100% của ảnh và Avail của host là các quan sát khác nhau. Không unmount loop device để sửa mức dùng ảnh.

### 15.2. Vùng dữ liệu ghi được

Đọc path đã in trong shell, đối chiếu cây dữ liệu của đúng người dùng:

```bash
if [ -d "$HOME/snap/hello-world" ]; then
    du -x -h --max-depth=2 "$HOME/snap/hello-world"
    df -hT "$HOME/snap/hello-world"
    df -i "$HOME/snap/hello-world"
fi

if [ -d /var/snap/hello-world ]; then
    sudo du -x -h --max-depth=2 /var/snap/hello-world
    df -hT /var/snap/hello-world
    df -i /var/snap/hello-world
fi

snap saved
```

Không bắt buộc mọi thư mục phải có dữ liệu lớn hoặc tồn tại trước lần chạy. Một tiện ích nhỏ có thể gần như không dùng system data.

Bài không xóa snapshot hoặc revision. Chỉ xác định những nhóm nào có thể cần điều tra thêm ở một sự cố thực.

### 15.3. Ghi một kết luận có phạm vi

Ví dụ mẫu kết luận, cần thay dữ liệu thật:

```text
Payload hello-world là ảnh chỉ đọc ở revision R.
Filesystem chứa archive có A dung lượng trống và I inode trống.
Marker ghi được vào dữ liệu riêng của tài khoản U.
Không có dữ kiện cho thấy ảnh 100% làm host hết chỗ.
Phần đo chưa kiểm quota hoặc filesystem khác ngoài các path đã ghi.
```

Không dùng “ổ đĩa ổn” như kết luận toàn máy từ một dòng df. Ghi path và lớp tài nguyên đã thực sự kiểm tra.

## 16. Kết thúc nhánh cài thử

Bảo đảm đã thoát shell và mọi command mẫu kết thúc. Vì hello-world được bài cài mới:

```bash
sudo snap remove hello-world

snap list hello-world
snap changes
snap saved
```

Remove thông thường có thể tạo snapshot dữ liệu. Không dùng --purge, không forget snapshot cũ và không xóa thư mục quản trị bằng tay.

list báo không còn cài có thể trả khác 0, đó là kết quả dự kiến. Kiểm change remove đã hoàn tất.

Giữ thư mục ghi chép/marker ở home để xem lại. Base/prerequisite mới có thể còn; không tự gỡ vì không thấy command người dùng.

Muốn về đúng nền ban đầu dùng snapshot VM đã chuẩn bị. Gỡ một snap không phải rollback toàn bộ metadata, dependency và cache của máy.

## 17. Các tình huống dung lượng để phân tích

Mọi ca dưới đây độc lập. Không cộng dung lượng hoặc điều kiện của chúng thành một máy giả định.

### 17.1. Ảnh 100%, host còn đủ chỗ

Dữ kiện:

```text
/snap/sample/120: squashfs, ro, Used 100%.
Filesystem chứa /var/lib/snapd: còn 12 GiB.
Inode của filesystem đó còn nhiều.
Ứng dụng vẫn ghi được vào vùng dữ liệu riêng.
```

Kết luận phù hợp: 100% của ảnh không chứng minh thiếu không gian ghi. Nếu vẫn có lỗi, đọc lỗi và path đích, không xóa archive hoặc remount payload.

### 17.2. Home còn chỗ, /var hết

Dữ kiện:

```text
/home ở filesystem riêng, còn 30 GiB.
/var ở filesystem khác, còn rất ít block trống.
Refresh cần thêm archive và giữ revision trước.
```

Cần tập trung filesystem chứa dữ liệu refresh. Dọn một tệp lớn ở home không tự tăng Avail của /var.

Xác định nhóm dùng /var, retention và dữ liệu được phép bỏ; hoặc có kế hoạch mở rộng storage. Không chọn xóa base chỉ vì tên nó trông không phải ứng dụng.

### 17.3. Còn block nhưng hết inode

Dữ kiện:

```text
Filesystem có 8 GiB trống.
df -i báo gần hết inode.
Ứng dụng báo không tạo được file mới.
```

Dung lượng byte chưa đủ kết luận. Cần tìm nhóm có nhiều file nhỏ theo phạm vi phù hợp, xác định chủ sở hữu và retention. Không chạy xóa đệ quy trên /var/snap chỉ để giảm số file.

### 17.4. Remove không đủ chỗ tạo snapshot

Dữ kiện: lệnh remove báo cần thêm chỗ cho snapshot mặc định.

Cần xác định dữ liệu cần giữ và đường backup. Có thể giải phóng chỗ từ đối tượng khác đã được phép bỏ, mở rộng storage hoặc dùng một quy trình gỡ có quyết định dữ liệu rõ.

Không tự chọn --purge chỉ vì được gợi ý trong lỗi. Nó bỏ tạo snapshot cho lần gỡ, nên thay đổi điều kiện phục hồi.

### 17.5. App báo read-only khi ghi payload

Dữ kiện: lỗi trỏ vào /snap/sample/120/config.txt; filesystem host vẫn còn chỗ.

Đó là đường ghi không phù hợp cho payload read-only, chưa phải ENOSPC. Xem cấu hình hoặc thiết kế ứng dụng để dùng vùng ghi được. Không tăng dung lượng hoặc chmod để giải sai lớp.

### 17.6. Quota tài khoản

Dữ kiện: filesystem còn chỗ nhưng một tài khoản báo quota exceeded khi ghi trong home.

Kiểm hạn mức theo công cụ/cấu hình filesystem đó. df toàn filesystem không thay phép kiểm quota. Không cấp quyền root để ứng dụng vượt hạn mức như bản sửa tạm không được quản lý.

## 18. Báo cáo sự cố có thể tái hiện

Một báo cáo ngắn nên gồm:

| Phần | Nội dung |
| --- | --- |
| Hiện tượng | Lệnh/thao tác, lỗi nguyên văn, phạm vi người dùng |
| Môi trường | Ubuntu, kernel, snap version và confinement support |
| Đối tượng | Snap, revision/version, tracking, command/service |
| Tái hiện | Các bước nhỏ với dữ liệu giả hoặc dữ liệu đã được phép dùng |
| Bằng chứng | State, change/task, log đúng thời gian, path/quyền hoặc tài nguyên |
| Nhận định | Giả thuyết được dữ kiện ủng hộ, phần chưa xác nhận |
| Thay đổi | Đã sửa gì và lý do |
| Xác minh | Chức năng, dữ liệu và tài nguyên sau sửa |

Không gửi credential, token, private key, nội dung tài liệu hoặc dump môi trường. Báo cáo chẩn đoán toàn máy có thể thu nhiều thông tin hơn cần thiết; xem trước và chỉ chia sẻ phạm vi phù hợp.

Phân biệt kiểm tra “không tái hiện trên hello-world” với kết luận về snap đang lỗi. Ứng dụng khác có runtime, interface và dữ liệu khác.

Không tự gửi báo cáo ra forum/ticket trong khi chưa có mục tiêu và nội dung đã được người chịu trách nhiệm cho phép. Bài dạy chuẩn bị bằng chứng; không yêu cầu xuất bản log.

## 19. Các phản xạ cần thay bằng điều tra

| Phản xạ | Bước có căn cứ hơn |
| --- | --- |
| Reinstall ngay | Ghi revision/error, tách tên/launcher/app/data |
| Thêm sudo | Xác định UID cần và lớp đang từ chối |
| Thêm --classic/--devmode | Kiểm mode, interface và mục tiêu quyền |
| Chmod 777 cả cây | Đọc owner, thư mục cha, ACL và confinement |
| Xóa mọi revision disabled | Đánh giá đích revert và chọn đối tượng cụ thể |
| Forget mọi snapshot | Kiểm set/snap, retention và backup |
| Xóa cache/state bằng tay | Dùng cơ chế quản lý, hiểu nhóm chiếm chỗ |
| Restart snapd hoặc reboot | Đọc change/task, service/log và tác động trước |
| Đổ mọi lỗi sau refresh cho bản mới | Kiểm timeline và một phép tái hiện kiểm soát |
| Tạo file lớn để ép ENOSPC | Dùng số đo/ca giả định, không phá nền thực hành |

Một thay đổi rộng làm lỗi biến mất chưa đủ chứng minh nguyên nhân nếu nó thay nhiều điều cùng lúc. Giữ mỗi lần sửa có phạm vi giúp kết quả có thể kiểm tra và hoàn tác.

## 20. Bài tập tự kiểm tra

### 20.1. Câu hỏi

1. snap list có ứng dụng, shell báo command not found. Vì sao chưa nên reinstall ngay?
2. CLI không liên lạc được socket cục bộ có đủ chứng minh Store từ xa bị lỗi không?
3. snap run --debug-log có phải lệnh chỉ đọc không thực thi command không?
4. Vì sao cần đọc task của đúng change thay vì chỉ dòng lỗi cuối?
5. Cùng UID ở host đọc được file có bảo đảm strict snap đọc trực tiếp được không?
6. Permission denied có tự khẳng định nguyên nhân là AppArmor không?
7. Không thấy denial trong một truy vấn log có đủ kết luận không có giới hạn nào tác động không?
8. Mount SquashFS 100% có tự chứng minh /var hết chỗ không?
9. Còn 10 GiB trống nhưng hết inode có thể làm tạo file lỗi không?
10. Vì sao remove cũng có thể cần thêm chỗ?
11. Revision disabled và snapshot có phải cùng đối tượng không?
12. Xóa revision cũ có thể làm mất khả năng nào?
13. --purge có luôn là lựa chọn đúng khi remove báo thiếu chỗ tạo snapshot không?
14. Sau dọn được dung lượng, cần kiểm tra thêm gì?

### 20.2. Gợi ý đối chiếu

1. Có thể tên command, alias hoặc PATH khác; đọc metadata rồi thử snap run đúng tên.
2. Không. Hai lớp kết nối khác nhau; xem daemon/socket trước.
3. Không. Nó hỗ trợ log giai đoạn khởi chạy và vẫn chạy command.
4. Task cho biết bước và lỗi sớm, giúp không sửa sai lớp.
5. Không. Confinement, interface và view filesystem còn có ý nghĩa.
6. Không. Cần path, UID/quyền, mode, policy và log phù hợp.
7. Không. Còn thời gian, quyền đọc, kênh/rate log và lớp lỗi khác.
8. Không. Ảnh chỉ đọc khác filesystem chứa archive/dữ liệu.
9. Có. Byte trống không thay số inode còn cho file mới.
10. Snapshot dữ liệu tự động có thể cần chỗ trước khi hoàn tất gỡ.
11. Không. Revision là artifact/trạng thái package; snapshot lưu dữ liệu/cấu hình theo phạm vi.
12. Khả năng revert tới bản còn được giữ cùng trạng thái liên quan.
13. Không. Nó đổi điều kiện bảo toàn dữ liệu; cần quyết định có căn cứ.
14. Đo đúng tài nguyên, xác nhận dữ liệu và thử lại chức năng ban đầu.

### 20.3. Bài tập chọn nhánh điều tra

Các ca độc lập:

| Ca | Dữ kiện | Nhánh đầu tiên |
| --- | --- | --- |
| A | Lệnh ngắn không thấy, snap run đúng command chạy được | Tên/alias/PATH |
| B | App đọc file host lỗi; denial đúng profile/path/time | Quyền direct access/confinement |
| C | Refresh lỗi; /var gần hết chỗ, home còn nhiều | Filesystem chứa dữ liệu thao tác |
| D | App ghi /snap/... lỗi read-only, host còn chỗ | Vị trí ghi dữ liệu |
| E | Command mở GUI từ SSH không có display, chạy trong desktop được | Môi trường phiên/GUI |
| F | list ổn nhưng service có lỗi cấu hình trong snap logs | Cấu hình/runtime dịch vụ |

Với mỗi ca, nêu một bằng chứng cần thêm và một thay đổi chưa có căn cứ. Không trả lời cả sáu bằng “reinstall”, “sudo” hoặc “dọn cache”.

Tự đối chiếu: A xem aliases/PATH thay vì cài lại; B đối chiếu connections và phạm vi dữ liệu thay vì chmod rộng; C kiểm nhóm chiếm chỗ/inode thay vì dọn home khác filesystem; D dùng data path đúng thay vì remount; E xác nhận phiên/biến cần thiết thay vì root GUI; F đọc lỗi ứng dụng và cấu hình thay vì đổ cho Store.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành khi mô tả được lỗi cụ thể và chọn đúng lớp bằng chứng cho khởi chạy, phân quyền hoặc tài nguyên.

Trong thực hành, cần phân biệt ảnh chỉ đọc với filesystem ghi, đọc cả block/inode và nhận diện các nhóm dữ liệu. Nhánh hello-world phải có lỗi/kết quả được thu rõ, marker giả cùng UID/path và giới hạn của log được nêu đúng.

Kết thúc chỉ gỡ snap do bài cài mới, giữ ghi chép và không phá nền bằng tạo đầy đĩa, xóa state hay nới bảo vệ. Một lần xử lý đạt mục tiêu cần có chức năng hoạt động lại và dữ liệu/tài nguyên được kiểm tra, không chỉ một thông báo lỗi đã biến mất.
