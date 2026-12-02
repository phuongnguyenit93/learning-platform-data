# Hard link, symbolic link và liên kết bị đứt

Trong hệ thống tệp, một đường dẫn như `/home/linh/report.txt` là cách tìm tới một đối tượng được lưu trữ. Tên tệp không nhất thiết là nơi chứa dữ liệu: thư mục lưu các mục tên, còn metadata và nội dung tệp được quản lý bởi hệ thống tệp. Vì vậy, một đối tượng có thể có nhiều tên cùng trỏ tới nó, hoặc một tên có thể lưu đường dẫn để dẫn tới một đối tượng khác.

Hai cơ chế phổ biến là **hard link** và **symbolic link (symlink)**. Hard link tạo thêm một tên cho cùng đối tượng tệp. Symlink là một đối tượng riêng chứa đường dẫn đích; khi truy cập, hệ thống phân giải đường dẫn đó để tìm đối tượng được trỏ tới. Nếu đường dẫn đích không còn tồn tại hoặc không thể phân giải, symlink trở thành **dangling link** (liên kết bị đứt).

## 1. Tên tệp, directory entry và inode

Trên các hệ thống tệp kiểu Unix như ext4, XFS hoặc UFS, có thể hình dung một thư mục là tập hợp các **directory entry**. Mỗi entry liên kết một tên trong thư mục với một inode hoặc định danh đối tượng tương ứng. Inode lưu metadata của tệp như loại tệp, quyền truy cập, chủ sở hữu, kích thước, thời gian và các tham chiếu tới những block dữ liệu.

Tên `report.txt` nằm trong directory entry. Nội dung của tệp không được nhân bản chỉ vì ta tạo thêm một tên khác cho cùng inode.

```mermaid
flowchart TD
    D[Thư mục /docs]
    D --> E1[Directory entry: report.txt]
    D --> E2[Directory entry: report-hard.txt]
    D --> E3[Directory entry: report-link.txt]
    E1 --> I[Inode 420<br/>metadata và dữ liệu của tệp]
    E2 --> I
    E3 --> S[Inode 815<br/>đối tượng symbolic link]
    S -->|Nội dung lưu: report.txt| I
```

Sơ đồ cho thấy `report.txt` và `report-hard.txt` là hai tên cùng tham chiếu inode 420. `report-link.txt` tham chiếu inode 815 của chính symlink; inode này lưu chuỗi đường dẫn `report.txt`. Khi hệ thống theo symlink, nó tiếp tục phân giải chuỗi đó để tìm tệp đích.

Inode là cách tổ chức phổ biến trong các hệ thống tệp Unix, không phải mô hình bắt buộc của mọi hệ thống tệp. Khi học hard link và symlink, mô hình inode giúp giải thích rõ sự khác biệt giữa tên, đối tượng tệp và đường dẫn.

## 2. Hard link: nhiều tên cho cùng một đối tượng

**Hard link** là một directory entry mới tham chiếu tới cùng đối tượng tệp với một tên hiện có. Hai tên hard link không có quan hệ bản gốc và bản sao: chúng bình đẳng vì cùng trỏ tới một inode.

Ví dụ trên Linux hoặc hệ thống Unix có lệnh `ln`:

```bash
printf 'Noi dung ban dau\n' > report.txt
ln report.txt report-hard.txt
```

Sau lệnh trên, `report.txt` và `report-hard.txt` là hai tên của cùng một tệp. Ghi nội dung qua một tên sẽ được nhìn thấy khi đọc qua tên còn lại, vì cả hai cùng tham chiếu dữ liệu của một inode.

Có thể kiểm tra inode và số hard link bằng:

```bash
ls -li report.txt report-hard.txt
stat -c '%n inode=%i links=%h' report.txt report-hard.txt
```

Trên GNU/Linux, hai đường dẫn sẽ hiển thị cùng số inode và link count. Cú pháp `stat -c` là phần mở rộng của GNU coreutils; trên hệ Unix khác, dùng tùy chọn tương ứng của `stat` hoặc `ls -i`.

### Link count

Metadata của một tệp thông thường có trường link count, thường được gọi là `st_nlink`. Trường này đếm số directory entry hard link đang tham chiếu tới inode. Khi tạo thêm hard link, link count tăng; khi xóa một tên bằng `unlink()` hoặc lệnh `rm`, link count giảm.

Nếu link count vẫn lớn hơn 0, đối tượng còn ít nhất một tên trong hệ thống tệp. Nếu link count về 0 nhưng tiến trình vẫn đang mở tệp, dữ liệu vẫn có thể được truy cập qua file descriptor đang mở. Hệ thống chỉ thu hồi dữ liệu khi không còn tên liên kết và không còn tham chiếu đang sử dụng đối tượng, theo cơ chế quản lý của hệ điều hành.

### Xóa hoặc đổi tên một hard link

Giả sử `report.txt` và `report-hard.txt` cùng trỏ tới inode 420. Khi xóa `report.txt`, hệ thống chỉ xóa directory entry mang tên đó. `report-hard.txt` vẫn tham chiếu inode 420 nên dữ liệu còn nguyên.

```bash
rm report.txt
cat report-hard.txt
```

Lệnh `mv` trong cùng hệ thống tệp thường đổi tên directory entry; nó không tạo bản sao dữ liệu. Nếu một hard link khác còn tồn tại, đối tượng vẫn có thể được truy cập qua tên đó.

### Giới hạn của hard link

- Hard link thông thường chỉ được tạo trong cùng một hệ thống tệp. Không thể tạo hard link từ một filesystem sang filesystem khác; thao tác thường thất bại với lỗi `EXDEV` hoặc thông báo `Invalid cross-device link`.
- Người dùng thông thường không được tạo hard link tới thư mục. Hạn chế này tránh tạo chu trình trong cấu trúc thư mục và giữ các quy tắc duyệt cây thư mục nhất quán. Một số hệ thống có liên kết thư mục nội bộ do hệ thống quản lý, nhưng không phải thao tác hard link tệp thông thường.
- Hard link không tạo một bản sao độc lập. Nội dung, quyền, chủ sở hữu và metadata gắn với cùng inode nên thay đổi qua một tên ảnh hưởng tới các tên còn lại.

## 3. Symbolic link: một đối tượng lưu đường dẫn đích

**Symbolic link** (symlink, liên kết tượng trưng) là một đối tượng tệp riêng. Nội dung của nó lưu chuỗi đường dẫn tới đích, có thể là đường dẫn tương đối hoặc tuyệt đối.

Tạo symlink bằng `ln -s`:

```bash
ln -s report.txt report-link.txt
```

`report-link.txt` có inode riêng của symlink và lưu nội dung `report.txt`. Khi chạy `cat report-link.txt`, hệ thống phân giải symlink rồi mở tệp `report.txt`.

Có thể xem chuỗi đích mà symlink lưu bằng:

```bash
readlink report-link.txt
ls -l report-link.txt
```

`readlink` đọc nội dung đường dẫn của symlink; nó không cần mở tệp đích. `ls -l` thường hiển thị mũi tên `->` cùng chuỗi đích để người dùng dễ quan sát.

### Symlink có thể trỏ tới nhiều loại đích

Symlink có thể trỏ tới tệp hoặc thư mục, tới một đường dẫn trên filesystem khác, hoặc tới một đường dẫn chưa tồn tại. Hệ thống không cần tạo sẵn đối tượng đích khi tạo symlink.

Ví dụ:

```bash
ln -s /srv/releases/app-v3 current-app
ln -s ../shared/config.yaml config-link.yaml
```

Symlink đầu tiên lưu đường dẫn tuyệt đối. Symlink thứ hai lưu đường dẫn tương đối. Cả hai đều là chuỗi đường dẫn; hệ thống chỉ kiểm tra việc phân giải đích khi ứng dụng truy cập qua liên kết.

## 4. Đường dẫn tương đối và tuyệt đối trong symlink

Đường dẫn tuyệt đối bắt đầu từ thư mục gốc `/`. Đường dẫn tương đối được diễn giải dựa trên **thư mục chứa symlink**, không phải thư mục làm việc hiện tại của tiến trình đang truy cập liên kết.

Ví dụ cấu trúc:

```text
/srv/app/
├── releases/
│   └── v3/
│       └── config.yaml
└── current/
    └── config-link -> ../releases/v3/config.yaml
```

Vì `config-link` nằm trong `/srv/app/current`, đích `../releases/v3/config.yaml` được phân giải từ thư mục `/srv/app/current`, đi lên một cấp rồi vào `releases/v3/config.yaml`. Nó không được tính từ thư mục mà người dùng đang đứng trong terminal.

Đường dẫn tương đối thường giúp di chuyển cả cây thư mục mà liên kết vẫn hoạt động, miễn là quan hệ tương đối giữa symlink và đích được giữ nguyên. Đường dẫn tuyệt đối dễ hiểu khi đích có vị trí cố định, nhưng có thể bị đứt nếu cây thư mục được chuyển sang máy hoặc vị trí khác.

## 5. Dangling link: symlink không phân giải được đích

Một **dangling symlink** là symlink mà đường dẫn đích hiện không phân giải được thành đối tượng tồn tại. Symlink vẫn tồn tại như một đối tượng riêng, nhưng thao tác mở hoặc truy cập theo đường dẫn thường thất bại.

Ví dụ:

```bash
ln -s missing.txt broken-link.txt
readlink broken-link.txt
cat broken-link.txt
```

`readlink` vẫn có thể in `missing.txt`, vì chuỗi đích được lưu trong symlink. Nhưng `cat` báo không tìm thấy tệp vì đường dẫn đích chưa tồn tại.

Dangling link có thể xuất hiện khi:

- Tệp hoặc thư mục đích bị xóa.
- Đích được đổi tên hoặc di chuyển.
- Một filesystem hoặc volume chứa đích chưa được mount.
- Đường dẫn tương đối bị mất hiệu lực sau khi di chuyển cây thư mục.
- Symlink được tạo trước để chờ một phiên bản phần mềm hoặc tệp cấu hình sẽ được triển khai sau.

Dangling link không nhất thiết là dấu hiệu dữ liệu bị mất. Trong một số quy trình triển khai, symlink có thể được tạo trước hoặc tạm thời trỏ tới phiên bản chưa sẵn sàng. Tuy nhiên, nếu một ứng dụng mong đợi đích luôn tồn tại, dangling link là lỗi cần điều tra.

### Đích xuất hiện trở lại

Symlink lưu đường dẫn chứ không lưu inode đích. Nếu đường dẫn đó được tạo lại, symlink có thể hoạt động trở lại và trỏ tới đối tượng mới ở cùng đường dẫn.

Ví dụ, `broken-link.txt` lưu `missing.txt`. Nếu sau đó tạo `missing.txt`, việc truy cập qua symlink sẽ mở tệp vừa tạo. Đây là khác biệt quan trọng so với hard link: hard link tiếp tục tham chiếu inode ban đầu miễn là inode còn tồn tại, còn symlink phân giải lại pathname mỗi lần truy cập.

## 6. Hard link và symlink khác nhau như thế nào?

| Khía cạnh | Hard link | Symbolic link |
| --- | --- | --- |
| Bản chất | Directory entry khác trỏ tới cùng đối tượng/inode | Đối tượng riêng lưu chuỗi đường dẫn đích |
| Inode | Dùng chung inode với tên còn lại | Có inode riêng cho symlink |
| Dữ liệu tệp | Không sao chép dữ liệu; cùng một nội dung | Symlink chỉ lưu đường dẫn, dữ liệu nằm ở đích |
| Khi xóa một tên | Các hard link còn lại vẫn truy cập đối tượng | Xóa đích có thể làm symlink bị đứt |
| Khi đổi tên đích | Hard link khác vẫn truy cập cùng inode | Symlink có thể hỏng vì pathname cũ không còn tồn tại |
| Khác filesystem | Không thể tạo hard link thông thường qua filesystem | Có thể trỏ sang filesystem khác nếu đường dẫn phân giải được |
| Trỏ tới thư mục | Thông thường bị cấm với người dùng | Được hỗ trợ trên các hệ thống phổ biến |
| Đích chưa tồn tại | Không thể tạo hard link tới đối tượng chưa có | Có thể tạo symlink tới đường dẫn chưa tồn tại |
| Cách phân giải | Tìm directory entry và tham chiếu inode | Đọc pathname rồi tiếp tục phân giải đường dẫn |

Điểm phân biệt quan trọng nhất: hard link là một tên khác của cùng đối tượng; symlink là một đối tượng riêng hướng việc phân giải đường dẫn sang một pathname khác.

## 7. Điều gì xảy ra khi tệp đích bị xóa hoặc đổi tên?

Giả sử có ba tên:

```text
report.txt        -> inode 420
report-hard.txt   -> inode 420
report-link.txt   -> nội dung "report.txt", inode 815
```

Nếu đổi tên `report.txt` thành `report-v2.txt`:

- `report-v2.txt` vẫn trỏ tới inode 420.
- `report-hard.txt` vẫn trỏ tới inode 420.
- `report-link.txt` vẫn lưu chuỗi `report.txt`, nên trở thành dangling link nếu không còn đường dẫn đó.

Nếu sau đó tạo một tệp mới có tên `report.txt`, symlink có thể trỏ tới tệp mới. Nó không tự quay lại inode 420.

Với hard link, nếu xóa `report-v2.txt` nhưng `report-hard.txt` vẫn tồn tại, inode 420 vẫn còn một tên. Khi xóa cả hai tên, link count về 0; nếu không còn file descriptor đang mở hoặc tham chiếu khác, hệ thống có thể thu hồi inode và các block dữ liệu.

## 8. Xóa symlink không giống xóa đích

Khi chạy:

```bash
rm report-link.txt
```

thao tác xóa loại bỏ chính directory entry của symlink và đối tượng symlink. Tệp `report.txt` ở đích không bị xóa.

Đây là quy tắc cần nhớ khi quản trị hệ thống: xóa một symbolic link thông thường không xóa tệp mà nó trỏ tới. Tương tự, `unlink("report-link.txt")` trong chương trình POSIX loại bỏ tên symlink, không theo liên kết để xóa đích.

Ngược lại, khi dùng `cat`, `open()` hoặc nhiều thao tác thông thường với đường dẫn kết thúc bằng symlink, hệ thống sẽ theo symlink để truy cập đích. Hành vi cụ thể phụ thuộc API và cờ được sử dụng; các công cụ xóa thường được thiết kế để xóa liên kết được chỉ định.

## 9. Các lệnh và API thường dùng

### Lệnh shell

| Lệnh | Ý nghĩa |
| --- | --- |
| `ln source hard-name` | Tạo hard link mới tới cùng đối tượng với `source`. |
| `ln -s target link-name` | Tạo symlink lưu đường dẫn `target`. |
| `readlink link-name` | Đọc chuỗi đích của symlink. |
| `ls -li path` | Liệt kê inode và thông tin liên kết trên các hệ Unix phổ biến. |
| `stat path` | Xem metadata của đối tượng; cần chú ý có theo symlink hay không. |
| `rm link-name` | Xóa tên được chỉ định; nếu đó là symlink, xóa symlink. |

Ví dụ tạo và kiểm tra cả hai loại liên kết trong một thư mục thử nghiệm:

```bash
mkdir link-demo
cd link-demo

printf 'hello filesystem\n' > original.txt
ln original.txt hard.txt
ln -s original.txt soft.txt

ls -li original.txt hard.txt soft.txt
readlink soft.txt
cat hard.txt
cat soft.txt
```

`original.txt` và `hard.txt` có cùng inode. `soft.txt` có inode riêng và lưu chuỗi `original.txt`. Khi đọc `soft.txt`, hệ thống theo liên kết để mở `original.txt`.

### API POSIX

| API | Chức năng |
| --- | --- |
| `link(oldpath, newpath)` | Tạo hard link mới tới đối tượng được chỉ định bởi `oldpath`, theo quy tắc của hệ thống. |
| `symlink(target, linkpath)` | Tạo symlink tại `linkpath` và lưu chuỗi `target`. |
| `unlink(path)` | Xóa một directory entry; nếu `path` là symlink cuối đường dẫn, xóa chính symlink đó. |
| `stat(path, &st)` | Lấy metadata sau khi theo symlink ở thành phần cuối đường dẫn. |
| `lstat(path, &st)` | Lấy metadata của chính symlink ở thành phần cuối, không theo nó. |
| `readlink(path, buf, size)` | Đọc chuỗi đích của symlink; dữ liệu trả về không được tự động thêm ký tự kết thúc chuỗi `\0`. |

Khác biệt giữa `stat()` và `lstat()` rất hữu ích khi viết công cụ quản lý tệp. Nếu cần xác định một đường dẫn có phải symlink hay không, hãy dùng `lstat()` rồi kiểm tra macro `S_ISLNK(st.st_mode)`. `stat()` thường trả metadata của đối tượng đích nên không cho biết thành phần cuối có phải symlink hay không.

Một số API có biến thể `*at()` như `linkat()`, `fstatat()` hoặc `unlinkat()` cho phép thao tác tương đối với file descriptor của thư mục. Chúng hữu ích khi xây dựng chương trình xử lý đường dẫn an toàn và giảm phụ thuộc vào thư mục làm việc hiện tại.

## 10. Chuỗi symlink, vòng lặp và lỗi phân giải

Một symlink có thể trỏ tới một symlink khác. Hệ thống tiếp tục phân giải từng đường dẫn cho tới khi tìm thấy đối tượng cuối cùng hoặc gặp lỗi.

Ví dụ:

```text
latest -> current
current -> releases/v3
releases/v3 -> app-v3
app-v3 -> (thư mục thật)
```

Đường dẫn `latest` được phân giải qua nhiều liên kết trước khi tới thư mục thật. Chuỗi symlink có thể hữu ích cho cấu trúc triển khai phiên bản, nhưng quá nhiều lớp liên kết làm việc chẩn đoán khó hơn.

Nếu các symlink tạo thành vòng lặp, chẳng hạn `a -> b` và `b -> a`, hệ thống không thể tìm được đích cuối cùng. Trên Linux, thao tác phân giải thường thất bại với lỗi `ELOOP` khi vượt giới hạn số lần theo symlink.

Một đường dẫn cũng có thể thất bại dù symlink tồn tại vì thiếu quyền tìm kiếm (search permission) trên một thư mục trong đường dẫn, filesystem chưa được mount, thành phần đường dẫn không phải thư mục hoặc tên đích không tồn tại. Do đó, không phải mọi lỗi mở symlink đều là dangling link.

## 11. Tác động của hard link khi chỉnh sửa tệp

Vì hard link chia sẻ cùng inode, cách chương trình cập nhật nội dung ảnh hưởng đến tất cả tên liên kết.

Nếu chương trình mở tệp và ghi đè trực tiếp nội dung của inode, mọi hard link đều nhìn thấy nội dung mới. Nhưng một số trình soạn thảo hoặc công cụ triển khai cập nhật tệp bằng cách tạo tệp tạm rồi rename tệp tạm đè lên tên cũ. Khi đó, tên được thay thế có thể trỏ tới inode mới, trong khi hard link còn lại vẫn trỏ tới inode cũ.

Ví dụ ban đầu:

```text
config.txt       -> inode 100
config-backup    -> inode 100
```

Một công cụ tạo tệp tạm `config.tmp` với inode 200 rồi rename thành `config.txt`:

```text
config.txt       -> inode 200
config-backup    -> inode 100
```

Sau thao tác, hai tên không còn là hard link của cùng inode. Đây là lý do không nên xem hard link như một bản backup độc lập hoặc giả định mọi cách lưu tệp đều cập nhật tất cả tên liên kết.

## 12. Lưu ý về quyền truy cập và an toàn đường dẫn

Hard link chia sẻ metadata của inode. Thay đổi quyền, chủ sở hữu hoặc nội dung qua một tên ảnh hưởng tới cùng đối tượng được truy cập qua các tên hard link khác. Tạo thêm hard link không tạo một bộ quyền riêng.

Với symlink, quyền truy cập tới dữ liệu thường được kiểm tra trên đối tượng đích và các thư mục trong đường dẫn. Quyền trên chính symlink thường không được dùng theo cách giống quyền của tệp đích trên nhiều hệ thống Unix; quy tắc chi tiết tùy hệ thống tệp và hệ điều hành.

Chương trình đặc quyền cần cẩn thận khi thao tác qua symlink. Nếu chương trình kiểm tra một pathname rồi mở lại pathname đó, một tiến trình khác có thể thay symlink giữa hai thao tác. Đây là dạng lỗi **TOCTOU (time-of-check to time-of-use)**. Với thao tác nhạy cảm, có thể dùng API dựa trên directory file descriptor, cờ không theo symlink như `O_NOFOLLOW` khi phù hợp, và kiểm tra đối tượng thực sự đã mở bằng `fstat()`.

Không nên chỉ kiểm tra chuỗi đường dẫn để kết luận đối tượng nằm trong một thư mục an toàn. Symlink có thể dẫn ra ngoài cây thư mục dự kiến. Hệ thống xử lý tệp cần xác định rõ có cho phép theo symlink hay không và áp dụng quy tắc phân giải đường dẫn phù hợp.

## 13. Quy trình chẩn đoán một liên kết bị đứt

Khi ứng dụng báo không tìm thấy tệp qua một đường dẫn nghi là symlink, có thể kiểm tra theo trình tự:

1. **Xác nhận đối tượng cuối là symlink:** dùng `ls -l` hoặc `lstat()`.
2. **Đọc chuỗi đích:** dùng `readlink` để biết chính xác pathname mà symlink lưu.
3. **Xác định cách diễn giải:** nếu là đường dẫn tương đối, tính từ thư mục chứa symlink.
4. **Kiểm tra đích:** xác nhận tệp/thư mục đích tồn tại với đúng chữ hoa/thường và tên thành phần.
5. **Kiểm tra mount và quyền:** bảo đảm filesystem đã được mount và tiến trình có quyền đi qua mọi thư mục trong đường dẫn.
6. **Kiểm tra chuỗi liên kết:** phát hiện symlink trung gian bị đứt hoặc vòng lặp.
7. **Kiểm tra thay đổi gần đây:** xem đích có bị đổi tên, xóa hoặc thay thế trong lúc triển khai hay không.

Ví dụ trên Linux:

```bash
ls -l config-link
readlink config-link
namei -l config-link
```

`namei -l` hiển thị từng thành phần trên đường dẫn và quyền tương ứng, giúp phát hiện thành phần thư mục nào gây lỗi. Đây là công cụ thường có trên Linux; hệ điều hành khác có thể dùng công cụ tương đương.

## Ghi nhớ

- Directory entry liên kết tên trong thư mục với một đối tượng của hệ thống tệp; trên hệ thống kiểu Unix, inode chứa metadata và tham chiếu dữ liệu.
- Hard link tạo thêm tên cho cùng inode. Xóa một tên chỉ giảm link count; đối tượng còn tồn tại nếu vẫn có hard link hoặc tham chiếu đang mở.
- Symbolic link là đối tượng riêng lưu pathname. Nó có thể trỏ tới tệp, thư mục, filesystem khác hoặc đường dẫn chưa tồn tại.
- Đường dẫn tương đối trong symlink được diễn giải từ thư mục chứa symlink; đường dẫn tuyệt đối bắt đầu từ `/`.
- Dangling symlink vẫn tồn tại nhưng đích không phân giải được; nếu pathname đích được tạo lại, liên kết có thể hoạt động trở lại.
- Hard link không thể tạo qua filesystem và thông thường không được dùng cho thư mục; symlink linh hoạt hơn nhưng phụ thuộc vào pathname.
- `stat()` theo symlink cuối, `lstat()` xem chính symlink, còn `readlink()` đọc chuỗi đích.
- Xóa symlink loại bỏ liên kết, không xóa tệp đích. Khi xử lý đường dẫn nhạy cảm, cần chú ý symlink, quyền thư mục và lỗi TOCTOU.
