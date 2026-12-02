# Tên tệp, metadata, inode và cách phân giải đường dẫn

Khi một chương trình mở `/home/linh/report.txt`, hệ điều hành phải biến chuỗi đường dẫn thành đối tượng tệp cụ thể. Nó lần lượt tìm từng thành phần tên trong các thư mục, kiểm tra quyền truy cập, xử lý liên kết và điểm gắn hệ thống tệp, rồi trả về một file descriptor để chương trình đọc hoặc ghi. Nội dung tệp, tên tệp và metadata là những phần thông tin liên quan nhưng được quản lý theo cách khác nhau.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối hệ thống tệp với lưu trữ, bộ nhớ, tiến trình và cơ chế bảo vệ của hệ điều hành. Hiểu tên tệp, inode và path resolution giúp giải thích vì sao hai tên có thể trỏ đến cùng một đối tượng, vì sao đổi tên không nhất thiết thay đổi inode, vì sao một tệp đã bị xóa vẫn có thể được tiến trình đang mở sử dụng, và vì sao quyền truy cập có thể thất bại ở một thư mục cha dù tệp đích cho phép đọc.

## 1. Ba lớp thông tin: tên, đối tượng và nội dung

Một cách nhìn hữu ích về hệ thống tệp kiểu Unix là tách ba khái niệm:

1. **Tên (name):** thành phần tên xuất hiện trong một thư mục, chẳng hạn `report.txt`.
2. **Đối tượng tệp (file object):** đối tượng được nhận diện trong hệ thống tệp, thường được mô tả bằng inode.
3. **Nội dung (data):** byte mà chương trình đọc hoặc ghi, được hệ thống tệp quản lý trong các block hoặc extent.

Tên thường được lưu trong thư mục dưới dạng một directory entry ánh xạ tên sang số inode. Inode giữ metadata và thông tin để tìm dữ liệu. Nội dung thực tế nằm trong các vùng dữ liệu do hệ thống tệp quản lý. Cấu trúc trên là mô hình khái niệm phổ biến của Unix; chi tiết lưu trữ vật lý phụ thuộc hệ thống tệp như ext4, XFS, Btrfs hoặc hệ thống tệp khác.

```mermaid
flowchart TD
    P["Đường dẫn /home/linh/report.txt"] --> D1["Thư mục /"]
    D1 -->|"home"| D2["Thư mục /home"]
    D2 -->|"linh"| D3["Thư mục /home/linh"]
    D3 -->|"report.txt"| E["Directory entry: tên → inode"]
    E --> I["Inode: metadata và tham chiếu dữ liệu"]
    I --> B["Các block/extent chứa byte của tệp"]
```

Điều quan trọng là tên `report.txt` không phải bản thân inode, và inode cũng không phải nội dung tệp. Một đối tượng có thể có nhiều tên; một tên có thể bị xóa trong khi đối tượng vẫn còn được sử dụng thông qua một file descriptor đang mở.

## 2. Tên tệp và thành phần đường dẫn

Tên tệp là nhãn dùng để tìm một directory entry. Trên hệ thống tệp kiểu Unix, thành phần tên thông thường có thể chứa nhiều byte, ngoại trừ byte NUL và dấu `/` vì NUL kết thúc chuỗi còn `/` phân cách các thành phần đường dẫn. Tên `.` và `..` có ý nghĩa đặc biệt trong việc duyệt thư mục.

Một số điểm cần nhớ:

- Phần mở rộng như `.txt`, `.jpg` hoặc `.c` thường chỉ là quy ước đặt tên. Kernel không dựa vào phần mở rộng để xác định nội dung hay loại tệp.
- Tên bắt đầu bằng dấu chấm, ví dụ `.config`, thường được công cụ Unix xem là tên ẩn theo quy ước hiển thị; đó không phải một loại inode riêng.
- Trên nhiều hệ thống tệp Linux, tên phân biệt chữ hoa và chữ thường, nên `Report.txt` và `report.txt` là hai tên khác nhau. Một số hệ thống tệp hoặc cấu hình có chế độ không phân biệt hoa thường.
- Linux thường xử lý tên như chuỗi byte; ứng dụng và môi trường người dùng thường thống nhất dùng UTF-8. Chuẩn hóa Unicode và cách so sánh tên có thể khác giữa các hệ thống tệp hoặc nền tảng.
- Giới hạn độ dài một thành phần tên thường được thể hiện qua `NAME_MAX`; giới hạn độ dài đường dẫn có thể phụ thuộc hệ thống, API và cách ứng dụng xây dựng đường dẫn. Không nên giả định một con số cố định áp dụng cho mọi hệ thống.

Đường dẫn là chuỗi gồm nhiều thành phần được phân cách bằng `/`. Ví dụ:

```text
/home/linh/projects/app/config.json
```

Các thành phần trong ví dụ lần lượt là `home`, `linh`, `projects`, `app` và `config.json`. Mỗi bước tra cứu thư mục dẫn đến đối tượng thư mục tiếp theo, cho đến khi thành phần cuối cùng được tìm thấy.

## 3. Đường dẫn tuyệt đối và tương đối

Đường dẫn **tuyệt đối** bắt đầu bằng `/`, được phân giải từ thư mục gốc của tiến trình. Đường dẫn **tương đối** không bắt đầu bằng `/`, được phân giải từ thư mục làm việc hiện tại (current working directory, CWD) của tiến trình, hoặc từ một thư mục được chỉ định bởi API như `openat`.

| Đường dẫn | Cách bắt đầu phân giải | Ý nghĩa |
|---|---|---|
| `/var/log/app.log` | Từ `/` | Đường dẫn tuyệt đối |
| `reports/annual.txt` | Từ CWD | Tìm `reports` bên trong thư mục hiện tại |
| `../shared/data.csv` | Từ CWD, đi lên một cấp qua `..` | Tìm `shared/data.csv` ở thư mục cha |
| `./run.sh` | Từ CWD qua `.` | Tệp `run.sh` trong thư mục hiện tại |

Hai thành phần đặc biệt thường gặp:

- `.` biểu thị thư mục hiện tại trong quá trình phân giải.
- `..` biểu thị thư mục cha theo cấu trúc thư mục được hệ thống tệp trình bày. Ở thư mục gốc `/`, việc đi lên bằng `..` vẫn ở `/`.

Thư mục làm việc hiện tại thuộc trạng thái của tiến trình. Hai tiến trình có thể có CWD khác nhau nên cùng một đường dẫn tương đối có thể trỏ đến hai đối tượng khác nhau. Lệnh `pwd` cho biết CWD của shell hiện tại; `pwd -P` yêu cầu hiển thị đường dẫn vật lý sau khi xử lý liên kết tượng trưng theo cách của công cụ.

```bash
pwd
pwd -P
cd /var/log
ls -la
```

Đường dẫn tuyệt đối cũng được phân giải trong ngữ cảnh root của tiến trình. Root này thường là `/`, nhưng có thể bị thay đổi bởi cơ chế như `chroot` hoặc mount namespace. Vì vậy, cùng chuỗi `/etc/config` có thể nhìn thấy nội dung khác nhau trong hai môi trường container hoặc namespace khác nhau.

## 4. Thư mục và directory entry

Thư mục là một loại đối tượng tệp đặc biệt, có nhiệm vụ tổ chức các tên con. Trong mô hình Unix, dữ liệu của thư mục chứa các directory entry, mỗi entry liên kết một tên với inode tương ứng. Ví dụ, thư mục `/home/linh` có thể có các entry như:

| Tên trong thư mục | Inode được tham chiếu | Loại đối tượng thường gặp |
|---|---:|---|
| `report.txt` | 41025 | Tệp thường |
| `projects` | 41080 | Thư mục |
| `latest` | 41102 | Liên kết tượng trưng |

Số inode trong bảng chỉ minh họa; số thật do hệ thống tệp cấp phát. Thư mục cũng có inode của chính nó. Khi tìm `/home/linh/report.txt`, hệ thống lần lượt tra entry `home` trong `/`, `linh` trong `/home`, rồi `report.txt` trong `/home/linh`.

Các thư mục `.` và `..` thường được thể hiện như những liên kết tới chính thư mục và thư mục cha. Một số hệ thống tệp hiện đại có thể tối ưu cách lưu trữ hoặc không biểu diễn chúng như hai entry vật lý theo cách cũ, nhưng ngữ nghĩa khi phân giải vẫn được duy trì.

Có thể liệt kê tên và inode trên Linux:

```bash
ls -li /home/linh
```

Tùy chọn `-i` hiển thị số inode. `ls -l` hiển thị metadata ở dạng dễ đọc hơn. Khi liệt kê thư mục, công cụ cần quyền đọc thư mục để lấy danh sách tên; việc truy cập một đường dẫn cụ thể còn cần quyền tìm kiếm trên các thư mục trong đường dẫn.

## 5. Inode và metadata của tệp

Inode (index node) là cấu trúc dữ liệu đại diện cho một đối tượng trong nhiều hệ thống tệp kiểu Unix. Inode thường chứa metadata và thông tin định vị dữ liệu; tên tệp thường nằm trong directory entry chứ không nằm trong inode.

Metadata thường bao gồm:

| Trường metadata | Ý nghĩa |
|---|---|
| File type và mode | Loại đối tượng và quyền truy cập, ví dụ tệp thường, thư mục, symlink, quyền đọc/ghi/thực thi |
| UID, GID | Chủ sở hữu người dùng và nhóm |
| Size | Kích thước logic của nội dung, tính bằng byte |
| Link count | Số hard link đang trỏ đến inode |
| Timestamps | Thời điểm truy cập, sửa nội dung, thay đổi metadata; một số hệ thống còn lưu thời điểm tạo |
| Block count | Thông tin về dung lượng lưu trữ đã cấp phát, thường tính theo đơn vị block của hệ thống |
| Data pointers/extents | Thông tin giúp hệ thống tệp tìm các vùng dữ liệu của đối tượng |
| Extended attributes | Các thuộc tính bổ sung như nhãn bảo mật hoặc dữ liệu ứng dụng |

Không phải mọi hệ thống tệp đều lưu đúng cùng tập trường hoặc cùng cấu trúc vật lý. POSIX quy định giao diện metadata quan sát được qua các API như `stat`, còn cách tổ chức inode bên dưới phụ thuộc triển khai.

### Các mốc thời gian quan trọng

Trên Linux/POSIX, các timestamp thường gặp gồm:

- **atime (access time):** thời điểm nội dung tệp được truy cập lần gần nhất theo quy tắc cập nhật của hệ thống. Tùy mount option như `noatime`, `relatime` hoặc chính sách hệ thống, atime có thể không được cập nhật ở mọi lần đọc.
- **mtime (modification time):** thời điểm nội dung tệp thay đổi lần gần nhất. Ghi byte vào tệp thường cập nhật mtime.
- **ctime (status change time):** thời điểm metadata của inode thay đổi gần nhất, ví dụ đổi quyền, chủ sở hữu, link count hoặc nội dung. `ctime` không phải creation time.
- **birth time / btime:** thời điểm tạo, nếu hệ thống tệp và API hỗ trợ. Trường này không có sẵn hoặc không được cung cấp đồng nhất trên mọi hệ thống.

Ví dụ: sửa nội dung thường làm thay đổi mtime và ctime; đổi quyền bằng `chmod` làm thay đổi ctime nhưng không nhất thiết đổi mtime; đọc tệp có thể cập nhật atime theo chính sách mount.

### Xem metadata bằng `stat`

```bash
stat report.txt
stat -c 'inode=%i links=%h mode=%A owner=%U:%G size=%s' report.txt
```

`stat` hiển thị metadata của đối tượng được phân giải qua đường dẫn. Các trường định dạng trong lệnh thứ hai lần lượt in inode, link count, quyền dạng ký hiệu, chủ sở hữu và kích thước. Trên GNU/Linux, `stat` mặc định mô tả chính symlink; thêm `-L` để theo link và mô tả đối tượng đích. Lệnh `stat` của GNU có các tùy chọn riêng; trên BSD/macOS cú pháp có thể khác.

Trên Linux, có thể xem thông tin hệ thống tệp chứa một đường dẫn:

```bash
df -T report.txt
findmnt -T report.txt
```

`df -T` hiển thị loại hệ thống tệp và dung lượng; `findmnt -T` xác định mount chứa đường dẫn. Hai tệp có cùng số inode nhưng nằm trên hai filesystem khác nhau không nhất thiết là cùng một đối tượng; khi so sánh định danh, cần xem cả thiết bị/filesystem (`st_dev`) và inode (`st_ino`).

## 6. Loại tệp và quyền truy cập

Trên hệ thống kiểu Unix, trường mode chứa loại đối tượng cùng các bit quyền. Những loại phổ biến gồm:

| Ký tự đầu trong `ls -l` | Loại đối tượng |
|---|---|
| `-` | Tệp thường (regular file) |
| `d` | Thư mục (directory) |
| `l` | Liên kết tượng trưng (symbolic link) |
| `c` | Thiết bị ký tự (character device) |
| `b` | Thiết bị khối (block device) |
| `p` | FIFO / named pipe |
| `s` | Unix domain socket |

Ba nhóm quyền cơ bản áp dụng cho owner, group và others:

- `r` (read): đọc nội dung tệp; với thư mục, cho phép liệt kê tên trong thư mục.
- `w` (write): sửa nội dung tệp; với thư mục, cho phép thay đổi các entry như tạo, xóa hoặc đổi tên, khi kết hợp với quyền tìm kiếm phù hợp.
- `x` (execute/search): thực thi tệp nếu đó là chương trình phù hợp; với thư mục, cho phép đi qua/tìm kiếm tên bên trong thư mục.

Quyền trên thư mục thường gây nhầm lẫn. Để mở `/a/b/file.txt`, tiến trình cần quyền tìm kiếm (`x`) trên các thư mục `/`, `/a` và `/a/b`, cùng quyền phù hợp trên tệp. Để liệt kê tên trong `/a/b`, thường cần `r` và `x` trên thư mục đó. Có quyền đọc tệp không có nghĩa là có thể tìm đến tệp nếu một thư mục cha thiếu quyền `x`.

Ví dụ:

```bash
ls -l report.txt
chmod 640 report.txt
chmod u+x run.sh
chown linh:developers report.txt
```

`640` tương ứng owner có `rw-`, group có `r--`, others không có quyền. `chmod` thay đổi mode; `chown` thay đổi chủ sở hữu và nhóm, thường cần quyền quản trị phù hợp.

Ngoài mode truyền thống, hệ thống có thể dùng ACL để cấp quyền chi tiết cho người dùng/nhóm bổ sung, extended attributes, SELinux hoặc AppArmor để bổ sung kiểm soát truy cập. Kết quả cuối cùng còn phụ thuộc credential của tiến trình, ACL, chính sách bảo mật và mount option.

Thư mục có sticky bit, thường thấy ở `/tmp`, hạn chế việc xóa hoặc đổi tên entry: trong thư mục sticky, chỉ chủ sở hữu tệp, chủ sở hữu thư mục hoặc tiến trình có đặc quyền phù hợp mới có thể xóa/đổi tên entry. Vì vậy, quyền ghi và tìm kiếm trên `/tmp` không đồng nghĩa mọi người có thể xóa tệp của nhau.

## 7. Hard link: nhiều tên cho cùng một inode

Hard link là một directory entry mới trỏ đến cùng inode với một tên khác. Hai tên hard link là hai đường dẫn khác nhau nhưng cùng nhận diện một đối tượng tệp. Chúng chia sẻ nội dung và metadata vì cùng trỏ đến một inode.

Tạo và kiểm tra hard link:

```bash
printf 'shared data\n' > original.txt
ln original.txt alias.txt
ls -li original.txt alias.txt
stat original.txt
stat alias.txt
```

Hai đường dẫn thường có cùng số inode và link count tăng lên. Sửa nội dung qua `alias.txt` sẽ thấy thay đổi khi đọc `original.txt`, vì cả hai tên cùng dẫn đến một đối tượng.

Xóa một tên hard link:

```bash
rm alias.txt
cat original.txt
```

Lệnh `rm` xóa directory entry `alias.txt` và giảm link count. Dữ liệu vẫn còn vì `original.txt` vẫn trỏ đến inode. Khi link count về 0, dữ liệu có thể được thu hồi sau khi không còn tiến trình nào giữ đối tượng đang mở và hệ thống tệp hoàn tất các tham chiếu cần thiết.

Hard link thông thường không vượt qua ranh giới filesystem, vì inode được định danh trong phạm vi filesystem. Người dùng thường không được tạo hard link tới thư mục để tránh tạo chu trình trong cây thư mục; thao tác này bị hạn chế bởi công cụ và kernel.

## 8. Symbolic link: một tệp chứa đường dẫn đích

Symbolic link (symlink) là một đối tượng tệp riêng có nội dung lưu chuỗi đường dẫn đích. Khi path resolution gặp symlink và cần đi theo nó, hệ thống thay thế thành phần symlink bằng đường dẫn đích rồi tiếp tục phân giải.

Tạo symlink:

```bash
ln -s original.txt shortcut.txt
ls -li original.txt shortcut.txt
readlink shortcut.txt
stat shortcut.txt
stat -L shortcut.txt
```

Symlink có inode riêng; số inode của `shortcut.txt` thường khác `original.txt`. `readlink` in chuỗi đích mà symlink lưu. `stat` không theo symlink trên GNU/Linux sẽ mô tả chính symlink; `stat -L` theo link và mô tả đối tượng đích.

Đường dẫn đích có thể là tuyệt đối hoặc tương đối:

- Nếu đích bắt đầu bằng `/`, quá trình phân giải bắt đầu từ root của tiến trình.
- Nếu đích là đường dẫn tương đối, nó được hiểu tương đối với thư mục chứa symlink, không phải CWD của tiến trình.

Symlink có thể trỏ đến tên chưa tồn tại (dangling symlink). Khi đó, chính symlink vẫn tồn tại nhưng thao tác theo link thường thất bại vì không tìm thấy đích. Symlink cũng có thể tạo vòng lặp; kernel giới hạn số lần đi theo symlink trong một lần phân giải và trả lỗi khi phát hiện hoặc vượt giới hạn.

Hard link và symlink khác nhau ở bản chất:

| Đặc điểm | Hard link | Symbolic link |
|---|---|---|
| Đối tượng được lưu trong directory entry | Inode của đối tượng đích | Inode riêng của symlink |
| Nội dung link | Không có chuỗi đích riêng; cùng đối tượng | Chuỗi đường dẫn tới đích |
| Qua filesystem | Thông thường không | Có thể |
| Đích bị xóa | Các hard link còn lại vẫn truy cập nội dung | Link trở thành dangling nếu đường dẫn đích không còn hợp lệ |
| Liên kết thư mục | Bị hạn chế nghiêm ngặt | Có thể trỏ tới thư mục |

## 9. Quá trình phân giải đường dẫn

Khi ứng dụng gọi `open`, `stat`, `unlink` hoặc một system call liên quan, kernel phân giải đường dẫn theo ngữ cảnh của tiến trình và mount namespace. Mô hình khái quát:

1. Xác định điểm bắt đầu: root đối với đường dẫn tuyệt đối, CWD hoặc directory file descriptor được chỉ định đối với đường dẫn tương đối.
2. Tách đường dẫn thành các thành phần theo dấu `/`; xử lý thành phần rỗng, `.` và `..` theo quy tắc.
3. Với mỗi thư mục hiện tại, kiểm tra quyền tìm kiếm và tra tên thành phần trong thư mục.
4. Nếu entry là symlink và thao tác yêu cầu đi theo link, đọc chuỗi đích, ghép với phần đường dẫn còn lại và tiếp tục phân giải.
5. Khi đi qua mount point, tiếp tục tra cứu trong filesystem được gắn tại điểm đó.
6. Khi đến thành phần cuối, áp dụng quy tắc riêng của system call, chẳng hạn có theo symlink cuối hay không, có tạo mới nếu chưa tồn tại hay không.

Trong Linux, VFS (Virtual Filesystem) cung cấp lớp giao diện chung cho nhiều loại filesystem. Các cấu trúc như dentry cache giúp ghi nhớ quan hệ giữa tên và đối tượng trong quá trình tra cứu; inode trong VFS đại diện đối tượng tệp theo giao diện chung; filesystem cụ thể cung cấp cách tìm và lưu dữ liệu riêng. Đây là chi tiết triển khai Linux, còn mô hình tên–đối tượng–nội dung có thể dùng để hiểu rộng hơn.

### Ví dụ lần theo một đường dẫn

Giả sử CWD là `/home/linh`, và người dùng chạy:

```bash
cat projects/app/current/config.json
```

Hệ thống bắt đầu từ `/home/linh`, tìm `projects`, sau đó `app`, rồi `current`. Nếu `current` là symlink trỏ đến `releases/v3`, đường dẫn đích tương đối được hiểu từ thư mục `/home/linh/projects/app`, vì đó là thư mục chứa symlink. Quá trình phân giải tiếp tục qua `releases`, `v3`, rồi `config.json`.

```mermaid
flowchart TD
    A["CWD: /home/linh"] --> B["projects"]
    B --> C["app"]
    C --> D["current là symlink"]
    D -->|"releases/v3"| E["app/releases/v3"]
    E --> F["config.json"]
    F --> G["Inode của tệp đích"]
```

Nếu `current` là symlink tuyệt đối trỏ đến `/srv/app/releases/v3`, bước tiếp theo bắt đầu từ root thay vì thư mục chứa symlink. Đây là lý do cùng một symlink tương đối có thể hoạt động khi cây thư mục được di chuyển cùng nhau, trong khi symlink tuyệt đối thường phụ thuộc vị trí cố định trong cây.

### Quy tắc với thành phần cuối

Không phải system call nào cũng xử lý symlink cuối giống nhau. `open()` thường theo symlink cuối để mở đối tượng đích; `lstat()` lấy metadata của chính symlink; `unlink()` xóa directory entry của symlink chứ không xóa đối tượng đích. Một số API có cờ như `O_NOFOLLOW` để yêu cầu không đi theo symlink cuối trong trường hợp được hỗ trợ.

Các công cụ sau giúp quan sát chuỗi phân giải:

```bash
namei -l /var/log
readlink -f /path/to/link
realpath /path/to/file
```

`namei -l` hiển thị từng thành phần và quyền của đường dẫn trên Linux. `readlink -f` và `realpath` cố gắng tạo đường dẫn tuyệt đối đã phân giải; cách xử lý đường dẫn không tồn tại hoặc symlink lỗi phụ thuộc tùy chọn và phiên bản công cụ.

## 10. Mount point và nhiều filesystem

Một cây thư mục có thể kết hợp nhiều filesystem. Mount point là thư mục trong cây nơi một filesystem khác được gắn vào. Khi phân giải đường dẫn đi đến mount point, kernel tiếp tục tra cứu trong filesystem được mount tại đó.

Ví dụ, một máy Linux có thể có:

```text
/                 filesystem gốc
/home             filesystem riêng cho dữ liệu người dùng
/boot             filesystem chứa tệp khởi động
/mnt/backup       ổ lưu trữ được gắn khi cần
```

Đối với tiến trình, các mount point xuất hiện như những thư mục trong một cây thống nhất. Lệnh `findmnt` giúp quan sát cấu trúc mount:

```bash
findmnt
findmnt -T /home/linh/report.txt
mount
df -hT
```

Mount namespace cho phép các tiến trình hoặc nhóm tiến trình nhìn thấy những cây mount khác nhau. Container thường dùng namespace để có một góc nhìn filesystem riêng, dù kernel và một số filesystem bên dưới vẫn được chia sẻ với host. Do đó, đường dẫn tuyệt đối giống nhau trong hai container không nhất thiết chỉ đến cùng đối tượng.

Hard link không thể liên kết giữa hai filesystem khác nhau vì inode được quản lý trong phạm vi một filesystem. Symlink có thể chứa đường dẫn đi qua mount point khác, nên có thể trỏ qua filesystem nếu đường dẫn đích hợp lệ trong namespace của tiến trình.

## 11. Từ đường dẫn đến file descriptor

Khi chương trình gọi `open()` thành công, kernel trả về một file descriptor (FD), thường là số nguyên nhỏ như `3`, `4` hoặc `5`. FD là chỉ số trong bảng file descriptor của tiến trình, không phải inode và cũng không phải địa chỉ bộ nhớ.

Mô hình khái quát:

```mermaid
flowchart LR
    A["FD 3 trong tiến trình"] --> B["Open file description"]
    B --> C["Đối tượng tệp / inode"]
    C --> D["Dữ liệu trên filesystem"]
```

Open file description (trên Linux gắn với cấu trúc file trong kernel) giữ trạng thái của lần mở, chẳng hạn offset hiện tại và một số trạng thái/cờ của việc mở. Nhiều FD được tạo bằng `dup()` hoặc được thừa kế qua `fork()` có thể cùng tham chiếu một open file description, nên chia sẻ offset. Hai lần gọi `open()` riêng thường tạo hai open file description riêng, dù cùng mở một inode.

Ví dụ C:

```c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("report.txt", O_RDONLY);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    char buffer[128];
    ssize_t count = read(fd, buffer, sizeof buffer);
    if (count == -1) {
        perror("read");
        close(fd);
        return 1;
    }

    (void)write(STDOUT_FILENO, buffer, (size_t)count);
    close(fd);
    return 0;
}
```

`open()` thực hiện phân giải đường dẫn và trả FD; `read()` dùng FD để lấy byte; `write()` ghi byte ra stdout; `close()` giải phóng tham chiếu FD trong tiến trình. Các lời gọi hệ thống có thể thất bại vì quyền, đường dẫn, giới hạn tài nguyên hoặc lỗi thiết bị lưu trữ.

### Vì sao tệp đã xóa vẫn có thể được đọc?

Giả sử tiến trình A mở `report.txt`, nhận FD 3. Một tiến trình B thực hiện `rm report.txt`. `rm` xóa directory entry (hard link) khỏi thư mục. Nếu không còn tên nào trỏ đến inode, link count có thể về 0, nhưng FD của A vẫn giữ tham chiếu đến đối tượng đang mở. A tiếp tục đọc/ghi qua FD theo quyền và mode lúc mở. Dữ liệu chỉ được thu hồi khi không còn hard link và không còn tham chiếu đang mở hoặc tham chiếu nội bộ cần thiết khác.

Đây cũng là lý do `df` có thể cho thấy dung lượng vẫn bị chiếm sau khi một tệp lớn đã bị xóa: một tiến trình vẫn đang giữ FD mở. Trên Linux có thể tìm các tệp đã xóa nhưng còn mở bằng công cụ như `lsof +L1` (nếu được cài và có quyền quan sát).

Đổi tên một tệp trong cùng filesystem thường cập nhật directory entry, không cần sao chép toàn bộ nội dung và không nhất thiết thay đổi inode. Các FD đã mở vẫn tham chiếu cùng đối tượng qua thao tác đổi tên. Di chuyển giữa hai filesystem thường phải thực hiện theo cơ chế sao chép rồi xóa, vì `rename()` không thể chuyển một inode trực tiếp qua ranh giới filesystem.

## 12. Các API an toàn hơn khi làm việc với đường dẫn

Chương trình không nên giả định CWD luôn cố định hoặc ghép đường dẫn từ chuỗi tùy ý mà không kiểm tra. Những API dựa trên directory FD giúp thao tác tương đối với một thư mục đã mở:

- `openat(dirfd, path, flags, ...)` phân giải đường dẫn tương đối từ `dirfd` khi `path` không tuyệt đối.
- `fstat(fd, ...)` lấy metadata của đối tượng đang mở, tránh phải phân giải lại một đường dẫn có thể đã thay đổi.
- `fstatat(dirfd, path, ..., flags)` lấy metadata tương đối từ một directory FD, với cờ điều khiển việc theo symlink.
- `readlinkat(dirfd, path, ...)` đọc chuỗi đích của symlink tương đối với directory FD.

Các API này hữu ích cho phần mềm quản lý tệp, daemon và chương trình xử lý thư mục do người dùng cung cấp. Chúng giúp giảm phụ thuộc vào CWD và cho phép giới hạn thao tác trong một cây thư mục theo thiết kế. Tuy vậy, cần chọn cờ và kiểm tra symlink cẩn thận; chỉ ghép chuỗi đường dẫn rồi kiểm tra trước không tự động loại bỏ mọi race condition giữa kiểm tra và sử dụng.

Trên Linux, các API mới hơn như `openat2()` có thể áp dụng ràng buộc phân giải, chẳng hạn không đi ra ngoài một thư mục gốc đã chỉ định hoặc không theo symlink. Đây là giao diện đặc thù Linux, không phải API POSIX phổ quát.

## 13. Thực hành quan sát tên, inode và đường dẫn

Thực hiện trong một thư mục thử nghiệm riêng để tránh thay đổi dữ liệu thật:

```bash
mkdir -p fs-lab/subdir
cd fs-lab
printf 'first version\n' > note.txt
ln note.txt note-hard.txt
ln -s note.txt note-soft.txt
```

Quan sát tên và inode:

```bash
ls -li
stat note.txt note-hard.txt note-soft.txt
readlink note-soft.txt
```

Kết quả cần nhận ra:

- `note.txt` và `note-hard.txt` có cùng inode và link count phản ánh hai tên hard link.
- `note-soft.txt` có inode riêng; nội dung symlink là chuỗi `note.txt`.
- `stat note-soft.txt` mô tả symlink trên GNU/Linux, còn `stat -L note-soft.txt` mô tả đối tượng đích.

Thử sửa qua một hard link và đọc qua tên còn lại:

```bash
printf 'second version\n' >> note-hard.txt
cat note.txt
```

Tiếp theo, đổi tên và theo dõi inode:

```bash
mv note.txt renamed.txt
ls -li
cat note-soft.txt
```

Symlink `note-soft.txt` lưu đích tương đối `note.txt`; sau khi đổi tên đích, symlink có thể trở thành dangling. Hard link `note-hard.txt` vẫn trỏ đến cùng inode nên nội dung vẫn truy cập được. Đây là khác biệt quan trọng giữa liên kết theo đối tượng và liên kết theo tên đường dẫn.

Kiểm tra đường dẫn và mount:

```bash
namei -l "$PWD/note-hard.txt"
findmnt -T "$PWD/note-hard.txt"
df -hT "$PWD/note-hard.txt"
```

Cuối cùng, xóa thư mục thử nghiệm khi không còn cần dữ liệu:

```bash
cd ..
rm -rf fs-lab
```

## 14. Những lỗi thường gặp và cách phân tích

| Thông báo hoặc triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `No such file or directory` | Thiếu thành phần đường dẫn, sai CWD, symlink đích không tồn tại hoặc thành phần cha không tồn tại | `pwd`, `namei -l`, `readlink` |
| `Not a directory` | Một thành phần trung gian là tệp thường thay vì thư mục | Kiểm tra từng thành phần bằng `namei -l` và `stat` |
| `Permission denied` | Thiếu quyền tìm kiếm trên thư mục cha, quyền đọc/ghi trên tệp, ACL hoặc chính sách bảo mật | `namei -l`, `stat`, `getfacl` và kiểm tra credential |
| `Too many levels of symbolic links` | Symlink tạo vòng lặp hoặc chuỗi link quá dài | `readlink`, `namei -l` và kiểm tra các link liên quan |
| `Invalid cross-device link` | Thử tạo hard link hoặc rename trực tiếp qua hai filesystem | `findmnt -T` cho hai đường dẫn |
| Tên hiển thị giống nhau nhưng không tìm được | Khác chữ hoa/thường, byte UTF-8 hoặc dạng chuẩn hóa Unicode | Dùng `ls -lb`, `printf '%q\n'` hoặc công cụ hiển thị byte |
| Tệp đã xóa nhưng dung lượng chưa giảm | Một tiến trình vẫn giữ file descriptor mở | `lsof +L1`, kiểm tra FD trong `/proc/<PID>/fd` |

Một lỗi path resolution có thể xảy ra trước khi hệ thống kiểm tra quyền của tệp cuối. Ví dụ, nếu `/home/linh` không có quyền search cho tiến trình, thì dù `report.txt` có mode cho phép đọc, đường dẫn vẫn không thể được phân giải tới tệp. Khi chẩn đoán, hãy kiểm tra từ root hoặc CWD qua từng thành phần, không chỉ nhìn `ls -l` của tệp cuối.

## 15. Kết nối với lưu trữ, bộ nhớ và hệ điều hành

Tên tệp là lớp định danh mà người dùng và ứng dụng thao tác. Directory entry ánh xạ tên đến inode; inode cung cấp metadata và tham chiếu dữ liệu; filesystem quyết định cách tổ chức byte trên thiết bị lưu trữ. Khi ứng dụng mở đường dẫn, VFS và filesystem phân giải từng thành phần rồi tạo tham chiếu mở mà tiến trình sử dụng thông qua file descriptor.

Sự tách biệt này giải thích nhiều hành vi quan trọng:

- Một inode có thể có nhiều hard link, nên nhiều đường dẫn cùng truy cập một đối tượng.
- Symlink là đối tượng riêng lưu đường dẫn, nên đích có thể thay đổi hoặc biến mất mà symlink vẫn còn.
- Rename và unlink chủ yếu thay đổi quan hệ tên trong thư mục; vòng đời dữ liệu còn phụ thuộc link count và tham chiếu đang mở.
- Quyền tìm kiếm trên thư mục kiểm soát khả năng đi qua cây đường dẫn; quyền trên tệp kiểm soát thao tác với nội dung.
- Mount namespace và CWD khiến cách phân giải một chuỗi đường dẫn phụ thuộc ngữ cảnh tiến trình.

Khi làm việc với tệp, hãy phân biệt ba câu hỏi: **tên nào đang được tra cứu**, **tên đó dẫn đến inode/đối tượng nào**, và **tiến trình đang giữ tham chiếu mở nào tới đối tượng đó**. Các công cụ `namei`, `stat`, `ls -i`, `readlink`, `findmnt`, `/proc/<PID>/fd` và `lsof` cung cấp bằng chứng ở những lớp khác nhau để trả lời các câu hỏi này.
