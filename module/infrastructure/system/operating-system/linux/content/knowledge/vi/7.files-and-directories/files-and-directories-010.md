# Kiểm tra dung lượng bằng du, df và phát hiện tệp chiếm chỗ

## Mục tiêu và phạm vi

Khi Ubuntu báo không ghi được dữ liệu, câu hỏi đầu tiên không phải “xóa tệp nào” mà là “vùng lưu trữ nào đang gặp giới hạn và loại tài nguyên nào đã cạn”. Một thư mục lớn có thể nằm trên volume khác với nơi đang đầy. Một tệp có kích thước logic rất lớn cũng có thể chỉ được cấp phát ít block.

Sau bài học, bạn có thể:

- Dùng `df` xác định dung lượng và inode của hệ thống tệp chứa một đường dẫn.
- Dùng `du` thu hẹp từ thư mục lớn xuống nhánh cần điều tra.
- Phân biệt độ dài logic của tệp với dung lượng được hệ thống tệp ghi nhận là đã cấp phát.
- Tìm tệp lớn có giới hạn phạm vi mà chưa xóa hoặc thay đổi chúng.
- Giải thích một số trường hợp `df` và `du` không cho các số có thể đối chiếu trực tiếp.
- Lập đề xuất xử lý dựa trên loại dữ liệu, ứng dụng sở hữu và kết quả kiểm tra lại.

Bài thực hành dùng Bash và công cụ GNU trên Ubuntu, chỉ tạo một lượng dữ liệu mẫu nhỏ trong thư mục riêng. Không cần lấp đầy ổ đĩa, xóa log thật, sửa phân vùng hoặc dừng dịch vụ để hoàn thành bài.

## 1. Ba câu hỏi, ba kiểu số liệu

| Câu hỏi | Công cụ phù hợp | Đang đo hoặc mô tả gì? |
|---|---|---|
| Hệ thống tệp còn bao nhiêu chỗ? | `df` | Thông tin tổng thể do hệ thống tệp báo |
| Nhánh thư mục nào đang chiếm nhiều? | `du` | Ước tính dung lượng của các đối tượng có thể duyệt trong cây |
| Một tệp dài bao nhiêu byte? | `ls -l`, `stat`, `du --apparent-size` | Kích thước logic, không luôn là lượng block cấp phát |

Ví dụ một image thưa, tức sparse file, có thể có độ dài logic 16 GiB nhưng phần lớn vị trí chưa được cấp phát dữ liệu. Ngược lại, hàng nghìn tệp rất nhỏ có thể cần nhiều block và metadata hơn tổng byte nội dung của chúng.

Đừng dùng cột kích thước của một thư mục trong `ls -l` để kết luận tổng nội dung bên trong. Cột đó nói về đối tượng thư mục, không phải phép cộng đệ quy các tệp con.

Các phép đo cũng phải cùng phạm vi, đơn vị và thời điểm thì mới đối chiếu có ý nghĩa. Một dịch vụ đang ghi dữ liệu có thể làm số liệu thay đổi ngay trong lúc bạn khảo sát.

## 2. df: bắt đầu từ đúng hệ thống tệp

### 2.1. Hỏi theo đường dẫn đang gặp vấn đề

```bash
df -hT -- /var
```

Lệnh hiển thị thông tin hệ thống tệp chứa `/var`, không phải kích thước riêng của thư mục `/var`. Nếu ứng dụng ghi dưới `/srv/data`, hãy hỏi theo đường dẫn đó thay vì mặc định ổ gốc đang đầy.

Các tùy chọn và cách xác định hệ thống tệp từ đối số có tại [GNU df manual page](https://manpages.debian.org/bookworm/coreutils/df.1.en.html).

Những cột thường gặp:

| Cột | Cách đọc |
|---|---|
| Filesystem | Nguồn hệ thống tệp được báo |
| Type | Loại hệ thống tệp khi có `-T` |
| Size | Dung lượng tổng thể được báo |
| Used | Dung lượng đã sử dụng theo cách tính hệ thống tệp |
| Avail | Dung lượng khả dụng được báo cho ngữ cảnh thông thường |
| Use% | Tỷ lệ sử dụng được công cụ trình bày |
| Mounted on | Điểm gắn tương ứng |

`-h` dùng cách hiển thị dễ đọc theo lũy thừa 1024; `-H` dùng lũy thừa 1000. Các giá trị được làm tròn nên không dùng chúng để cộng trừ byte chính xác.

Ví dụ minh họa, không phải trạng thái máy của bạn:

```text
Filesystem  Type  Size  Used  Avail  Use%  Mounted on
/dev/vda2   ext4   40G   36G     2G   95%  /
```

Nếu đây là kết quả hỏi theo `/var`, bạn đã biết `/var` đang nằm trong hệ thống tệp được gắn ở `/`, trừ những chi tiết mount cần điều tra thêm. Bạn chưa biết nhánh nào dùng phần lớn 36G đó.

### 2.2. Đừng cộng những dòng lặp cùng nguồn

```bash
df -hT -- / /var /usr "$HOME"
```

Nhiều đối số có thể thuộc cùng một hệ thống tệp và cho số liệu lặp. Không cộng chúng như những ổ riêng.

Để xác nhận điểm gắn bao phủ một đường dẫn, nếu có `findmnt`:

```bash
findmnt -T /var -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt -T "$HOME" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Nếu `/home` nằm trên volume riêng, xóa tệp tải xuống trong đó thường không giải phóng dung lượng ở volume gốc chứa `/var`. Vị trí trong cây và vùng dung lượng thực tế phải được xem cùng nhau.

### 2.3. Available không phải lúc nào cũng bằng Size trừ Used

Hệ thống tệp có metadata, cơ chế dự trữ và cách báo dung lượng riêng. Một số loại có thể dành block cho mục đích quản trị. Không kết luận công cụ bị lỗi chỉ vì phép trừ các số đã làm tròn không khớp.

`df` cũng không tự trình bày mọi giới hạn của tài khoản, container, quota hoặc tầng lưu trữ bên dưới. Khi số khả dụng còn nhiều nhưng ứng dụng vẫn không ghi được, cần kiểm tra tiếp điều kiện cụ thể.

## 3. Kiểm tra inode khi còn byte mà không tạo được tệp

Trên những hệ thống tệp có lượng inode hữu hạn, nhiều tệp nhỏ có thể dùng hết inode dù vẫn còn block dữ liệu. Inode lưu thông tin về đối tượng tệp; tạo nhiều đối tượng cần tài nguyên metadata tương ứng.

```bash
df -i -- /var
```

Các cột thường gồm tổng inode, inode đã dùng, còn lại và tỷ lệ sử dụng. Nếu `IUse%` gần 100% trong khi dung lượng byte còn nhiều, điều tra số lượng tệp là hướng hợp lý.

Không phải mọi hệ thống tệp đều tổ chức inode theo cùng mô hình cố định hoặc cung cấp số liệu có cùng ý nghĩa. Nếu thấy giá trị không áp dụng hoặc không có dữ liệu, đọc theo loại hệ thống tệp đang dùng.

Để xem nhánh nào có nhiều inode, GNU `du` hỗ trợ:

```bash
du --inodes -x --max-depth=1 -- /var
```

Lệnh vẫn có thể tốn thời gian và gặp giới hạn quyền. Không tạo hàng triệu tệp trên máy thật để chứng minh tình huống cạn inode. Bài lab chỉ tạo một nhóm nhỏ để quan sát sự khác nhau giữa số đối tượng và dung lượng nội dung.

## 4. du: thu hẹp từ cây thư mục xuống nhánh lớn

### 4.1. Xem tổng một thư mục

```bash
du -sh -- "$HOME"
```

`-s` yêu cầu một dòng tổng cho đối số; `-h` hiển thị dễ đọc. `du` phải duyệt nội dung để ước tính, nên thư mục nhiều tệp có thể mất thời gian ngay cả khi số byte không lớn.

Các tùy chọn đo lường và giới hạn phạm vi có tại [GNU du manual page](https://manpages.debian.org/bookworm/coreutils/du.1.en.html).

Khi truyền trực tiếp thư mục, `du` duyệt cả những mục ẩn trong cây theo quyền và quy tắc duyệt của nó. Điều này khác với việc để shell chọn đối số bằng `$HOME/*`, vốn có thể bỏ tệp ẩn theo cấu hình glob.

### 4.2. Xem từng nhánh cấp đầu

```bash
du -x -h --max-depth=1 -- /var
```

Bạn có thể nhận các dòng cho `/var/log`, `/var/lib`, `/var/cache` và tổng `/var`. Đối chiếu để chọn một nhánh điều tra tiếp, chẳng hạn:

```bash
du -x -h --max-depth=1 -- /var/log
```

`--max-depth=1` giới hạn độ sâu của các dòng được in, không có nghĩa chỉ đọc metadata một cấp rồi bỏ qua toàn bộ hậu duệ. Để tính tổng thư mục con, công cụ vẫn cần duyệt dữ liệu liên quan bên dưới.

`-x` tránh đi xuống các thư mục nằm trên hệ thống tệp khác theo thông tin thiết bị. Nó hữu ích để không trộn volume khác vào phép khảo sát một volume, nhưng không phải rào chắn tuyệt đối với mọi kiểu mount; bind mount cùng thiết bị cần được xem riêng.

### 4.3. Sắp xếp để thấy nhánh lớn trước

```bash
du -x -h --max-depth=1 -- /var | sort -hr
```

GNU `sort -h` hiểu các hậu tố kích thước dễ đọc, còn `-r` đảo thứ tự. Tham khảo [GNU sort manual page](https://manpages.debian.org/bookworm/coreutils/sort.1.en.html).

Dòng tổng `/var` thường lớn nhất vì đã bao gồm các nhánh con. Không cộng lại dòng tổng với các dòng con rồi gọi đó là dung lượng sử dụng: như vậy sẽ đếm trùng.

Đầu ra này để quan sát, không phải danh sách tệp an toàn để tách theo khoảng trắng rồi xóa. Tên có ký tự xuống dòng hoặc ký tự đặc biệt có thể làm đầu ra trình bày khó đọc.

### 4.4. Giới hạn quyền làm kết quả không đầy đủ

Nếu `du` báo `Permission denied`, các nhánh không duyệt được có thể làm tổng thấp hơn thực tế. Đừng chuyển stderr vào `/dev/null` rồi coi kết quả là đo đầy đủ.

Bắt đầu bằng phạm vi bạn được quyền khảo sát. Nếu cần dữ liệu hệ thống và đã được quyền quản trị, có thể chạy một phép đo có giới hạn bằng quyền phù hợp. Không quét toàn bộ `/` bằng quyền cao chỉ để tránh phải đọc một thông báo lỗi.

Với pipeline, mã `$?` mặc định thường là trạng thái lệnh cuối, không tự phản ánh đầy đủ mọi thành phần. Để đánh giá lỗi phép đo, đọc thông báo của `du` và có thể chạy riêng nó khi cần.

## 5. Kích thước logic và dung lượng cấp phát

### 5.1. So sánh ba cách nhìn một tệp

```bash
ls -lh -- "$file_path"
du -h -- "$file_path"
du -h --apparent-size -- "$file_path"
```

- `ls -l` cho biết kích thước logic của tệp thường.
- `du` mặc định dựa trên dung lượng được hệ thống tệp báo đã cấp phát cho đối tượng.
- `du --apparent-size` chuyển sang kích thước logic.

Có thể kiểm tra thêm bằng `stat`:

```bash
stat -c 'size=%s bytes; blocks=%b; block_unit=%B bytes; links=%h' -- "$file_path"
```

`%s` là kích thước byte; `%b` là số block được báo cấp phát; `%B` là số byte cho một block trong trường `%b`; `%h` là số hard link. Xem các trường tại [GNU stat manual page](https://manpages.debian.org/bookworm/coreutils/stat.1.en.html).

Phải dùng đúng đơn vị block do công cụ chỉ ra, không tự lấy kích thước block của một thông số khác để nhân. Ngay cả số cấp phát này cũng không nhất thiết là cách tính dung lượng độc quyền hoàn chỉnh trên hệ có nén, deduplication hoặc copy-on-write.

### 5.2. Sparse file

Một sparse file có thể chứa các vùng logic chưa cần cấp phát block dữ liệu. Đọc các vùng lỗ thường cho dữ liệu zero theo ngữ nghĩa hệ thống tệp, nhưng không có nghĩa tất cả byte zero đã được ghi thành block thật.

Ví dụ, một image logic 16 MiB có thể dùng ít block hơn nhiều. `find -size`, `ls -l` và `du --apparent-size` vẫn có thể xem nó là tệp lớn theo độ dài logic.

Nếu sao chép bằng công cụ không giữ đặc tính sparse, lượng cấp phát ở đích có thể tăng. Vì vậy, khi lập kế hoạch di chuyển image hoặc backup, cần biết cả kích thước logic và phương pháp sao chép.

### 5.3. Tệp nhỏ và hard link

Một tệp chỉ vài byte có thể cần một đơn vị cấp phát lớn hơn byte nội dung cùng metadata liên quan. Nhiều tệp rỗng có thể tốn inode dù gần như không có nội dung.

Nhiều tên hard link có thể cùng chỉ một inode. Trong một lần duyệt, `du` thông thường tránh đếm lại dữ liệu hard link đã gặp; các lần gọi riêng hoặc tùy chọn đếm link có thể cho cách phân bổ tổng khác. Đừng suy ra số bản dữ liệu vật lý chỉ từ số đường dẫn hiển thị.

## 6. Phát hiện tệp lớn trong phạm vi đã chọn

Sau khi dùng `du` thu hẹp, đặt biến gốc quét thành một đường dẫn tuyệt đối thật. Ví dụ dưới đây chỉ tìm ứng viên, không xóa:

```bash
scan_root='/var/log'
find "$scan_root" -xdev -type f -size +100M -exec ls -lh -- {} +
```

Ý nghĩa:

| Thành phần | Vai trò |
|---|---|
| `"$scan_root"` | Cây thư mục đã xác định để tìm |
| `-xdev` | Không đi xuống thư mục ở thiết bị khác theo quy tắc của find |
| `-type f` | Chọn tệp thường |
| `-size +100M` | Chọn tệp vượt ngưỡng 100 MiB theo kích thước logic |
| `-exec ... {} +` | Truyền tên tìm được thành từng đối số cho công cụ quan sát |

Trong GNU `find`, `M` là đơn vị MiB, tức 1.048.576 byte; phép so sánh kích thước có quy tắc làm tròn đơn vị. Nếu cần biểu đạt ngưỡng byte cụ thể, dùng hậu tố `c`, chẳng hạn `-size +104857600c`. Tham khảo [GNU find manual page](https://manpages.debian.org/bookworm/findutils/find.1.en.html).

`-exec` giữ ranh giới đối số, phù hợp hơn việc đưa đầu ra có tên tệp qua `xargs` mặc định hoặc `for f in $(...)`. Dấu `--` của `ls` bảo vệ tên giống tùy chọn. Đường dẫn tuyệt đối ở gốc quét cũng tránh mơ hồ với cú pháp biểu thức của `find`.

### Giới hạn của danh sách ứng viên

Lệnh trên không xếp hạng toàn bộ tệp theo dung lượng cấp phát và không chứng minh tệp nào được phép xóa. Tệp sparse có thể được chọn dù dùng ít block; một tập hàng triệu tệp nhỏ có thể chiếm nhiều tổng dung lượng nhưng không tệp nào vượt ngưỡng.

Muốn xem cả các tệp trong một nhánh nhỏ bằng `du`, có thể dùng:

```bash
du -a -x -h -- "$scan_root" | sort -hr | head -n 20
```

Đầu ra gồm cả tệp lẫn tổng thư mục và là danh sách trình bày để đọc. Không cộng các dòng cha–con và không dùng nó như tập lệnh dọn tự động. Với cây quá lớn, việc duyệt và sắp xếp còn cần I/O, bộ nhớ hoặc vùng tạm; hãy thu hẹp trước.

## 7. Vì sao df đầy nhưng du nhìn thấy ít hơn?

`df` và `du` không đo cùng một thứ. Khi chênh lệch lớn, xem từng giả thuyết thay vì xóa thêm dữ liệu ngẫu nhiên.

| Khả năng | Cách điều tra phù hợp |
|---|---|
| Đang so hai phạm vi khác nhau | Đối chiếu mount và dùng cùng đường dẫn/hệ thống tệp |
| `du` thiếu quyền hoặc có lỗi duyệt | Đọc stderr, xác định nhánh chưa được tính |
| Dữ liệu đang được ghi hoặc thay đổi | Ghi thời điểm và đo lại theo phạm vi giới hạn |
| Tệp bị xóa tên nhưng còn mở | Kiểm tra tiến trình đang giữ tệp |
| Dữ liệu nằm dưới một điểm gắn đang che khuất | Đối chiếu cấu trúc mount; không tự unmount dịch vụ đang dùng |
| Snapshot hoặc block chia sẻ | Dùng công cụ và cách tính của hệ thống tệp tương ứng |
| Metadata hoặc phần dự trữ | Xem loại hệ thống tệp và cách báo dung lượng |
| Khác đơn vị, apparent size hoặc cách đếm link | Chuẩn hóa cách đo và đọc tùy chọn đã dùng |

### Tệp bị xóa nhưng vẫn được tiến trình mở

Xóa một tên khỏi cây thư mục không luôn giải phóng ngay dung lượng của đối tượng. Khi không còn hard link nhưng vẫn có tiến trình giữ tệp mở, dữ liệu có thể tiếp tục tồn tại cho đến khi tham chiếu đó được đóng. `du` không còn tìm được tên cũ trong cây, còn `df` vẫn có thể báo dung lượng đang được dùng.

Nếu công cụ `lsof` đã có và bạn được quyền khảo sát hệ thống:

```bash
sudo lsof -nP +L1
```

`+L1` chọn các tệp mở có số link nhỏ hơn 1, tức các tệp đã unlink trong phạm vi công cụ nhìn thấy. Lựa chọn này được mô tả trong [lsof manual page](https://manpages.debian.org/bookworm/lsof/lsof.8.en.html).

Đọc PID, chương trình, thiết bị và thông tin tệp rồi đối chiếu hệ thống tệp đang thiếu chỗ. Không cộng tùy tiện mọi dòng `SIZE/OFF`: nhiều descriptor có thể cùng chỉ một tệp và trường đó còn phụ thuộc loại đối tượng.

Nếu công cụ chưa có hoặc bị giới hạn quyền/namespace, ghi rõ giới hạn. Danh sách rỗng chưa đủ bác bỏ mọi giả thuyết. Bước xử lý có thể là yêu cầu ứng dụng mở lại log hoặc khởi động lại dịch vụ theo quy trình bảo trì được phép, sau khi hiểu tác động. Không tự kết thúc hàng loạt tiến trình hay ghi vào descriptor trong `/proc` để cưỡng ép giải phóng.

## 8. Từ kết quả đo đến đề xuất xử lý

Dung lượng lớn là dấu hiệu để điều tra, không phải tiêu chí duy nhất để xóa.

| Nhóm dữ liệu | Điều cần biết trước khi xử lý |
|---|---|
| Log | Nguồn ghi, tốc độ tăng, thời gian lưu và cơ chế luân chuyển |
| Cache | Công cụ sở hữu và lệnh dọn được hỗ trợ |
| Database, trạng thái dịch vụ | Yêu cầu giữ dữ liệu, sao lưu nhất quán và quy trình bảo trì |
| Gói hoặc image đã cài | Cơ chế quản lý, phụ thuộc và cách gỡ đúng công cụ |
| Tài liệu người dùng | Chủ sở hữu, nhu cầu giữ và bản sao có thể khôi phục |
| Snapshot, dữ liệu CoW | Quan hệ giữ block và công cụ quản lý tương ứng |

Một quy trình chẩn đoán có thể là:

1. Xác định đường dẫn ứng dụng không ghi được, thời điểm và thông báo cụ thể.
2. Kiểm tra `df` theo đường dẫn; kiểm tra inode nếu phù hợp.
3. Xác nhận mount, quyền và những giới hạn khác như quota khi cần.
4. Dùng `du` theo cùng phạm vi, đi từ nhánh lớn đến nhỏ.
5. Tìm tệp hoặc tập đối tượng gây tăng; kiểm tra ứng dụng sở hữu.
6. Chọn hành động có căn cứ và được phép theo loại dữ liệu.
7. Đo lại cùng hệ thống tệp, kiểm tra ứng dụng và theo dõi tốc độ tăng sau xử lý.

Chỉ biết “còn 2G” chưa đủ để kết luận ổn nếu dịch vụ đang ghi 1G mỗi phút. Ngược lại, một tỷ lệ sử dụng cao trên volume lớn cần được đọc cùng dung lượng khả dụng, tốc độ tăng và yêu cầu vận hành.

## 9. Thực hành với dữ liệu nhỏ trong thư mục riêng

### 9.1. Tạo môi trường và kiểm tra chỗ trống

Trong Bash, tạo thư mục lab:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-space.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi lệnh thành công và biến trỏ đúng thư mục mới. Nếu biến rỗng hoặc có lỗi, dừng; không thay bằng thư mục dữ liệu có sẵn.

```bash
df -hT -- "$lab_root"
df -i -- "$lab_root"
```

Bài tạo khoảng 4 MiB dữ liệu ghi thông thường và một tệp sparse có độ dài logic 16 MiB, cộng metadata nhỏ. Chọn môi trường có dư dung lượng phù hợp, chẳng hạn ít nhất 32 MiB, và không thực hành trên vùng đang sát giới hạn. Nếu thư mục tạm là `tmpfs`, tài nguyên liên quan có thể là bộ nhớ, không phải một ổ đĩa vật lý riêng.

### 9.2. Tạo các nhánh mẫu

```bash
mkdir -p -- "$lab_root/logs" "$lab_root/data" "$lab_root/.cache-demo"
mkdir -p -- "$lab_root/small-files"

dd if=/dev/zero of="$lab_root/logs/current.log" bs=1M count=1 status=none
dd if=/dev/zero of="$lab_root/data/big.bin" bs=1M count=2 status=none
dd if=/dev/zero of="$lab_root/.cache-demo/hidden.bin" bs=1M count=1 status=none
truncate -s 16M -- "$lab_root/data/sparse.img"

for ((item_no=1; item_no<=20; item_no++)); do
    : > "$lab_root/small-files/item-$item_no.txt"
done
```

Các tên `.log` hoặc `.bin` ở đây chỉ phục vụ bố trí mẫu. Tệp `current.log` chứa byte zero do `dd` tạo, không phải log văn bản để dùng `cat` đọc. Mọi thao tác ghi chỉ nhắm vào cây lab mới đã xác nhận.

Nếu một lệnh tạo thất bại, ghi lỗi và xử lý điều kiện trước khi đối chiếu kết quả. Không tăng kích thước để “làm rõ hơn” trên vùng lưu trữ đang thiếu chỗ.

### 9.3. So sánh df với du

```bash
df -hT -- "$lab_root"
du -sh -- "$lab_root"
du -x -h --max-depth=1 -- "$lab_root" | sort -hr
```

Trả lời trước khi xem gợi ý:

- `df` có báo đúng dung lượng riêng của lab không?
- Dòng tổng của `du` có nên cộng thêm một lần vào các dòng con không?
- `.cache-demo` có được tính dù tên bắt đầu bằng dấu chấm không?
- Có thể yêu cầu mọi hệ thống tệp phải báo chính xác cùng số block cho cây này không?

### 9.4. Quan sát sparse file

```bash
ls -lh -- "$lab_root/data/sparse.img"
du -h -- "$lab_root/data/sparse.img"
du -h --apparent-size -- "$lab_root/data/sparse.img"
stat -c 'size=%s bytes; blocks=%b; block_unit=%B bytes' -- "$lab_root/data/sparse.img"
```

Độ dài logic mong đợi là 16.777.216 byte nếu `truncate` thành công. Dung lượng cấp phát cụ thể phụ thuộc hệ thống tệp; trên một hệ hỗ trợ sparse theo cách thông thường, nó có thể thấp hơn nhiều so với 16 MiB.

So sánh với `big.bin`:

```bash
ls -lh -- "$lab_root/data/big.bin"
du -h -- "$lab_root/data/big.bin"
```

Đừng coi một chênh lệch giữa logical và allocated là lỗi chỉ vì hai số không giống nhau.

### 9.5. Tìm theo kích thước logic

```bash
find "$lab_root" -xdev -type f -size +1M -exec ls -lh -- {} +
```

Dự đoán những tên sẽ xuất hiện với dữ kiện lab ban đầu. Tệp sparse có được chọn không? Điều đó có chứng minh nó là đối tượng được cấp phát nhiều nhất không?

Tiếp tục xem số inode theo nhánh:

```bash
du --inodes -x --max-depth=1 -- "$lab_root"
```

Thư mục `small-files` có 20 tệp rỗng vừa tạo. Quan sát vì sao số đối tượng có thể đáng chú ý dù tổng byte nội dung của chúng bằng 0.

### 9.6. Lập báo cáo

Ghi:

1. Hệ thống tệp chứa lab và dung lượng khả dụng tại thời điểm đo.
2. Tổng dung lượng lab theo `du`, cùng giới hạn đo nếu có.
3. Kích thước logic và số block báo cho `sparse.img`.
4. Những ứng viên vượt ngưỡng 1 MiB theo `find`.
5. Một câu giải thích vì sao kết quả tìm tệp lớn không tự là danh sách được phép xóa.

Bài không yêu cầu xóa đệ quy thư mục lab hoặc thử tạo tệp đã unlink còn mở. Có thể giữ dữ liệu mẫu để xem lại; thư mục tạm không phải nơi lưu bền vững tài liệu quan trọng.

## 10. Bài tập tự giải

### Câu 1 — Chọn công cụ và phạm vi

Ứng dụng báo không ghi được `/var/lib/demo/data.db`. Bạn muốn biết vùng lưu trữ chứa đường dẫn này còn dung lượng không. Chọn lệnh mở đầu phù hợp. Vì sao chỉ chạy `du -sh "$HOME"` chưa trả lời được câu hỏi?

### Câu 2 — Không cộng trùng

Một phép đo cho kết quả minh họa:

```text
6G   /var/log
12G  /var/lib
2G   /var/cache
20G  /var
```

Giả định đây là các nhánh được nêu trong cùng phạm vi, các số đã giản lược cho bài tập. Có thể cộng cả bốn dòng thành 40G để kết luận `/var` chiếm 40G không? Giải thích.

### Câu 3 — Inode cạn

`df -h` còn nhiều dung lượng, nhưng `df -i` cho thấy inode của hệ thống tệp liên quan đã dùng hết. Có nên chỉ tìm các tệp vượt 1 GiB không? Nhánh điều tra nào phù hợp hơn?

### Câu 4 — Xóa log chưa giảm Used

Một log lớn bị xóa tên nhưng ứng dụng vẫn đang mở nó. Vì sao `du` có thể không thấy còn `df` vẫn báo nhiều dung lượng sử dụng? Công cụ nào có thể hỗ trợ tìm tiến trình giữ đối tượng và bạn phải tránh hành động tự động nào?

### Câu 5 — Tệp có độ dài lớn

`ls -lh` cho biết một tệp dài 16 GiB, còn `du -h` chỉ báo 8 MiB. Có đủ căn cứ kết luận một trong hai công cụ sai không? Những thuộc tính nào cần xem thêm?

### Câu 6 — Dọn sai volume

`/home` là volume riêng còn nhiều chỗ. `/var` thuộc volume gốc gần đầy. Một người xóa 5 GiB tệp tải xuống trong `/home`, rồi thất vọng vì `df /var` không đổi đáng kể. Giải thích kết quả theo mount.

### Câu 7 — Kết quả thiếu quyền

Một lệnh `du` in nhiều lỗi `Permission denied`. Người học giấu stderr rồi báo tổng đó là dung lượng đầy đủ của máy. Báo cáo có vấn đề gì? Cần ghi giới hạn hoặc thu thập tiếp thế nào?

## 11. Hướng dẫn tự đối chiếu

### Kết quả chính của lab

| Phép khảo sát | Cách diễn giải cần đạt |
|---|---|
| `df` theo lab | Báo toàn bộ hệ thống tệp chứa lab, không chỉ riêng cây lab |
| `du -sh` theo lab | Tổng ước tính từ cây được duyệt, gồm dữ liệu và cấp phát liên quan được báo |
| `du --max-depth=1` | Có các nhánh cấp đầu và dòng tổng; không cộng trùng cha–con |
| Nhánh `.cache-demo` | Được duyệt khi truyền thư mục lab trực tiếp, dù là tên ẩn |
| `sparse.img` | Kích thước logic 16 MiB, cấp phát có thể thấp hơn nhiều |
| `big.bin` | Độ dài logic 2 MiB theo lần ghi mẫu thành công |
| `find -size +1M` | Theo cây ban đầu, chọn `big.bin` và `sparse.img` |
| Nhánh `small-files` | Có nhiều inode cho các tệp rỗng, không thể chỉ đánh giá bằng byte nội dung |

Không yêu cầu con số `du` phải giống nhau tuyệt đối trên ext4, tmpfs, hệ có nén hoặc cấu trúc khác. Điều cần chứng minh là hiểu công cụ đang đo gì và báo cáo theo kết quả thực tế.

### Gợi ý bài tập

**Câu 1.** Bắt đầu bằng `df -hT -- /var/lib/demo` nếu thư mục tồn tại, hoặc một đường dẫn cha phù hợp đã xác định. Kiểm tra inode khi cần. Đo thư mục nhà chưa cho biết hệ thống tệp chứa dữ liệu ứng dụng và cũng chưa cho biết dung lượng khả dụng của nó.

**Câu 2.** Không. 20G là tổng đã gồm các nhánh được đo bên dưới trong giả định bài tập. Cộng cả tổng lẫn các thành phần sẽ đếm lại dữ liệu. Cần đọc cấu trúc cây và phạm vi lệnh, không chỉ cộng mọi con số in ra.

**Câu 3.** Chỉ tìm tệp lớn có thể bỏ sót nguyên nhân là rất nhiều đối tượng nhỏ. Xác định nhánh có nhiều inode/tệp, ứng dụng tạo chúng và chính sách giữ dữ liệu. Không xóa hàng loạt chỉ để giảm số lượng mà chưa phân loại.

**Câu 4.** Tên đã bị loại khỏi cây nên `du` không duyệt được qua tên đó, nhưng tệp mở còn giữ tài nguyên. `lsof +L1` trong phạm vi và quyền thích hợp giúp điều tra. Không tự kill tiến trình hoặc cưỡng ép truncate descriptor; xử lý theo ứng dụng, quyền và kế hoạch vận hành.

**Câu 5.** Chưa đủ. Sparse file hoặc cơ chế lưu trữ khác có thể làm độ dài logic lớn hơn cấp phát. So sánh `du --apparent-size`, thông tin `stat`, loại hệ thống tệp và công cụ sao chép nếu đang lập kế hoạch di chuyển. Không lấy 16 GiB logical làm bằng chứng chắc chắn về 16 GiB block độc quyền đang dùng.

**Câu 6.** Dữ liệu bị xóa nằm ở volume `/home`, còn thiếu dung lượng ở volume gốc. Dung lượng khả dụng của hai vùng được quản lý riêng. Phải tìm nguyên nhân theo đúng hệ thống tệp chứa `/var` và giữ quy trình xử lý dữ liệu phù hợp.

**Câu 7.** Phép duyệt không đầy đủ; giấu thông báo không làm dữ liệu được đo đủ hơn. Nêu rõ nhánh chưa đọc được, giới hạn quyền và thời điểm đo. Nếu đã có quyền khảo sát quản trị, thực hiện phép đo có giới hạn phù hợp; nếu chưa, chuyển dữ kiện để người có vai trò thu thập tiếp.

Một kết luận về dung lượng có căn cứ cần chỉ rõ hệ thống tệp, phạm vi cây đã đo, loại tài nguyên đang bị giới hạn và những dữ liệu chưa được quan sát. Chỉ sau đó mới lựa chọn hành động giải phóng hoặc mở rộng tài nguyên.