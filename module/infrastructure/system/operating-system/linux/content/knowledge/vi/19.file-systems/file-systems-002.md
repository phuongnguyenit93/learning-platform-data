# Inode, block, metadata và nguyên nhân hết dung lượng khi đĩa còn trống

## 1. Câu hỏi “đĩa còn trống” cần thêm điều kiện nào?

Một ứng dụng báo “No space left on device”, nhưng màn hình quản trị vẫn cho thấy đĩa còn hàng chục GiB. Hai thông tin đó có thể cùng đúng: ứng dụng không chỉ cần byte dữ liệu, mà còn cần inode, chỗ cho metadata, quyền sử dụng phần dung lượng còn lại và dung lượng tại đúng filesystem mà nó đang ghi.

Trong quản trị Linux trên máy trạm và máy chủ Ubuntu, “dung lượng đĩa” phải được đọc theo nhiều lớp:

~~~text
Thiết bị/volume có dung lượng
        ↓
Filesystem đã sử dụng được phần dung lượng đó
        ↓
Filesystem còn block và tài nguyên metadata phù hợp
        ↓
Tài khoản/dự án chưa chạm quota
        ↓
Đường dẫn của ứng dụng thực sự nằm trên filesystem ấy
        ↓
Thao tác tạo hoặc ghi tệp mới thành công
~~~

Bài này giúp bạn:

- Giải thích vai trò của tên tệp, directory entry, inode, block và metadata.
- Đọc `stat`, `df`, `df -i` và `du` theo đúng đại lượng.
- Phân biệt dung lượng logic của tệp với dung lượng được cấp phát.
- Nhận diện hết inode, hết block, quota, block dự trữ, tệp đã unlink còn mở và sai filesystem.
- Lập trình tự chẩn đoán trước khi xóa dữ liệu hoặc thay đổi cấu hình lưu trữ.

Các lệnh thực hành dành cho Ubuntu có GNU coreutils và Bash. Phần quan sát có thể dùng trên nhiều filesystem, nhưng ví dụ mô hình lấy ext4 làm nền. Lab chỉ tạo một ít tệp trong thư mục riêng của người học, không định dạng đĩa, không sửa filesystem, không tạo vòng lặp cho đến khi đầy và không dùng quyền root để xóa dữ liệu.

## 2. Tên tệp, inode và nội dung liên hệ với nhau thế nào?

### 2.1. Đường dẫn không phải toàn bộ đối tượng tệp

Xét đường dẫn:

~~~text
/srv/reports/thang-12.txt
~~~

Để tìm tệp, hệ thống phân giải từng thành phần thư mục. Một mô hình khái niệm đơn giản là:

~~~text
Thư mục reports
  tên "thang-12.txt" ──→ inode số 42017
                              │
                              ├─ loại: regular file
                              ├─ owner/group, quyền, timestamps
                              ├─ số hard link, kích thước logic
                              └─ mô tả vùng dữ liệu/extent ──→ nội dung tệp
~~~

Directory entry liên kết một tên với một đối tượng. Inode mô tả đối tượng tệp; tên tệp thường được quản lý ở thư mục, không phải một trường “tên duy nhất” bên trong inode.

Hai hệ quả cần nhớ:

1. Một inode có thể có nhiều tên nhờ hard link.
2. Một tệp có thể không còn tên trong cây thư mục nhưng vẫn tồn tại vì đang được mở.

Tài liệu nhân Linux mô tả cách ext4 tách thông tin inode khỏi directory entry và dùng inode để đi tới metadata/dữ liệu. Đây là mô hình ext4, không phải mô tả mọi định dạng lưu trữ. Xem [Index Nodes của ext4](https://www.kernel.org/doc/html/latest/filesystems/ext4/inodes.html).

### 2.2. Inode chứa hoặc gắn với metadata nào?

Các thông tin thường quan sát được gồm:

| Thông tin | Câu hỏi nó trả lời |
|---|---|
| Loại đối tượng | Tệp thường, thư mục, symlink hay loại khác? |
| Mode/quyền | Ai được đọc, ghi, thực thi theo quyền cơ bản? |
| UID/GID | Chủ sở hữu và nhóm của đối tượng là ai? |
| Link count | Có bao nhiêu hard link trỏ tới inode? |
| Kích thước logic | Với tệp thường, EOF đang ở vị trí byte nào? |
| Số block được cấp phát | Đối tượng đang được báo là dùng bao nhiêu đơn vị cấp phát? |
| Timestamps | Lần truy cập, sửa nội dung, thay đổi trạng thái diễn ra khi nào? |
| Thông tin ánh xạ dữ liệu | Các vùng dữ liệu được lưu/định vị ở đâu? |
| Metadata mở rộng | ACL, extended attributes hoặc thông tin khác theo filesystem |

Đừng hiểu inode như “một block chứa toàn bộ tệp”. Inode là cấu trúc mô tả; dữ liệu thường được đặt ở vùng riêng. Một số filesystem có tối ưu lưu dữ liệu nhỏ hoặc symlink ngắn ngay trong cấu trúc metadata. Vì vậy, sơ đồ tách inode và data block là mô hình để suy luận, không phải lời khẳng định mọi byte của mọi tệp đều nằm ngoài inode.

Linux cung cấp metadata thông qua các giao diện như `stat`/`statx`. Số inode chỉ duy nhất trong phạm vi filesystem, không duy nhất cho cả máy. Cần kết hợp định danh filesystem/thiết bị với inode khi đối chiếu. Xem [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html).

### 2.3. Metadata cũng cần nơi lưu trữ

Dữ liệu người dùng không phải thành phần duy nhất chiếm dung lượng:

- Cấu trúc thư mục cần chỗ cho tên và các mục liên kết.
- Inode và các cấu trúc quản lý inode cần được lưu.
- Bitmap hoặc cây quản lý vùng trống cần không gian.
- Extent tree, extended attributes và các cây metadata có thể tăng theo dữ liệu.
- Journal hoặc log nội bộ của filesystem chiếm tài nguyên riêng.
- Snapshot và các cơ chế chia sẻ dữ liệu có quy tắc giữ lại block riêng.

Một tệp rỗng có kích thước logic 0 byte vẫn cần một đối tượng inode và một tên trong thư mục. Nó có thể chưa cần data block riêng cho nội dung, nhưng không phải “miễn phí” về metadata.

Nếu ứng dụng tạo hàng triệu tệp rất nhỏ, khó khăn có thể nằm ở số lượng đối tượng và chi phí metadata trước khi tổng nội dung đạt tới dung lượng byte của volume.

### 2.4. Các dấu thời gian không có cùng ý nghĩa

| Trường thường gặp | Cách hiểu cơ bản |
|---|---|
| `mtime` | Lần thay đổi dữ liệu của tệp |
| `ctime` | Lần thay đổi trạng thái inode, chẳng hạn quyền, owner, link count hoặc dữ liệu |
| `atime` | Lần truy cập dữ liệu, chịu ảnh hưởng chính sách cập nhật của mount |
| Birth time | Thời điểm tạo nếu filesystem/giao diện cung cấp; có thể không có |

`ctime` không phải “creation time”. `atime` cũng không bảo đảm được cập nhật sau mọi lần đọc vì các chính sách như relatime/noatime và cơ chế khác.

Khi chẩn đoán phát sinh tệp, dùng timestamps như chứng cứ kết hợp với log ứng dụng. Không chọn toàn bộ tệp theo một timestamp rồi xóa chỉ vì nghĩ chúng “cũ”.

## 3. Block là gì và vì sao các số kích thước khác nhau?

### 3.1. Không phải mọi “block” đều cùng số byte

Từ block có thể chỉ các đơn vị khác nhau:

| Ngữ cảnh | Ý nghĩa |
|---|---|
| Sector của thiết bị | Đơn vị truy cập ở lớp thiết bị, có thông số logic/vật lý riêng |
| Block/cluster của filesystem | Đơn vị hoặc nhóm đơn vị quản lý cấp phát của filesystem |
| Block hiển thị của `df`/`du` | Đơn vị dùng để trình bày số liệu |
| `st_blocks` hoặc `stat %b` | Đếm block cấp phát theo đơn vị báo cáo, không mặc nhiên là FS block |
| “I/O block” hoặc `stat %o` | Gợi ý kích thước truyền I/O hiệu quả, không phải số byte đang dùng |

Một filesystem có block 4096 byte không có nghĩa mọi lệnh in chữ “Blocks” đều đang đếm theo 4096 byte.

Với GNU `stat`, đọc `%b` cùng `%B`: `%b` là số block được báo cấp phát, `%B` là số byte của mỗi đơn vị đó. Xem bảng định dạng trong [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html). Cách này tránh nhầm đơn vị khi tính dung lượng tệp.

### 3.2. Kích thước logic khác dung lượng được cấp phát

Kích thước logic, thường thấy trong `ls -l` hoặc `stat %s`, mô tả độ dài nội dung nhìn từ ứng dụng. Dung lượng cấp phát mô tả tài nguyên lưu trữ đang được filesystem gán cho đối tượng theo cách báo cáo của nó.

Ví dụ mô hình đơn giản, chưa xét inline data, nén, chia sẻ hoặc metadata bổ sung:

~~~text
Filesystem cấp phát theo block 4096 byte
Tệp có 1 byte nội dung
  → kích thước logic: 1 byte
  → phần dữ liệu có thể cần: 1 block = 4096 byte
  → còn có chi phí metadata khác
~~~

Với tệp 4097 byte và cùng giả định, dữ liệu cần ít nhất hai block, tương đương 8192 byte cấp phát cho phần dữ liệu. Phần chênh do làm tròn ở block cuối được gọi là internal fragmentation.

Đây là bài tính theo giả định, không phải quy tắc để dự đoán chính xác dung lượng mọi tệp thật. Thực tế có cấp phát trễ, preallocation, nén, inline data, reflink và các tối ưu khác.

### 3.3. Tệp thưa: logic lớn nhưng ít block

Sparse file chứa các vùng “hole”: ứng dụng đọc những vùng đó như byte 0, nhưng filesystem không cần lưu từng byte 0 thành một data block riêng.

~~~text
Độ dài logic: 64 MiB
Dữ liệu thực được ghi: vài byte ở một số vị trí
Các khoảng còn lại: hole
~~~

Do đó:

- `ls -l` có thể hiển thị 64 MiB.
- `du` thông thường có thể hiển thị dung lượng nhỏ hơn rất nhiều.
- `du --apparent-size` nhìn theo độ dài logic có thể gần với `ls -l`.

Không dùng số logic của sparse file để kết luận filesystem đã thực sự dành đủ chỗ cho toàn bộ độ dài. Khi ứng dụng ghi vào các hole, cấp phát có thể tăng và vẫn có thể thất bại nếu thiếu tài nguyên.

Sao chép, nén, chuyển qua mạng hoặc công cụ backup có thể bảo toàn hay làm mất tính thưa tùy cách thực hiện. Một tệp logic lớn đang chiếm ít block ở nguồn không bảo đảm sẽ chiếm ít block ở đích.

### 3.4. Preallocation và chia sẻ block

Một tệp cũng có thể được cấp phát nhiều hơn lượng nội dung logic đang có, chẳng hạn do dự trữ vùng cho ghi tiếp. Ngược lại, reflink, deduplication hoặc snapshot có thể khiến nhiều đối tượng tham chiếu vùng dữ liệu chung.

Hard link và reflink khác nhau:

| Đặc điểm | Hard link | Reflink khi filesystem hỗ trợ |
|---|---|---|
| Inode | Cùng một inode | Inode khác nhau |
| Sửa nội dung qua một tên | Thấy thay đổi qua tên còn lại | Có cơ chế copy-on-write cho vùng cần thay đổi |
| Dữ liệu ban đầu | Một đối tượng chung | Có thể chia sẻ extent |
| Ý nghĩa khi xóa một tên | Giảm link count | Bỏ tham chiếu của đối tượng đó; vùng chung có thể còn được giữ |

Vì có chia sẻ và copy-on-write, tổng `du` trên một tập đường dẫn không luôn trả lời “xóa tập này sẽ giải phóng chính xác bao nhiêu byte vật lý”. Cần công cụ và cách tính phù hợp filesystem.

## 4. Inode là một tài nguyên độc lập với block

### 4.1. Có block trống vẫn có thể không tạo được tệp mới

Giả sử một filesystem có:

~~~text
Block còn dùng được: 30 GiB
Inode còn trống:     0
~~~

Ứng dụng muốn tạo một tệp rỗng mới. Dù nội dung là 0 byte, hệ thống vẫn cần một inode cho đối tượng mới. Nếu không thể cấp inode, thao tác tạo có thể thất bại với lỗi hết không gian.

Mô hình hai ngân sách:

~~~text
Ngân sách dữ liệu/block  ███████░░░░░░░░░░░  còn nhiều
Ngân sách inode         ████████████████████  đã hết
~~~

Cách đọc đúng là “filesystem thiếu tài nguyên để tạo đối tượng mới”, không phải “ổ cứng vật lý đã dùng hết tất cả byte”.

Khi thêm dữ liệu vào một tệp đã có, hệ thống có thể chưa cần inode mới, nhưng vẫn cần block và có thể cần metadata bổ sung. Không lấy việc một tệp cũ còn ghi được làm bằng chứng chắc chắn rằng có thể tạo tệp mới.

### 4.2. ext4 và số inode được thiết kế khi tạo filesystem

Ở ext4 thông thường, số inode và mật độ inode liên quan tới cấu hình lúc tạo filesystem. Tham số bytes-per-inode thể hiện tỷ lệ dung lượng cho mỗi inode trong thiết kế. Tỷ lệ lớn hơn thường dẫn tới ít inode hơn trên cùng dung lượng.

Không có thao tác đơn giản “biến block trống thành inode tùy ý” trên một ext4 đang dùng. Việc mở rộng filesystem có thể tăng số inode theo thiết kế; việc chỉ tăng kích thước đĩa nền chưa tự hoàn thành công việc đó. Tài liệu [mke2fs(8)](https://man7.org/linux/man-pages/man8/mke2fs.8.html) nêu giới hạn của tỷ lệ bytes-per-inode và quan hệ với resize.

Bài không chạy công cụ tạo filesystem hoặc thay tỷ lệ. Khi một workload cần nhiều inode hơn thiết kế, hướng dài hạn có thể là giảm số đối tượng, mở rộng đúng lớp hoặc di chuyển dữ liệu sang filesystem được thiết kế phù hợp. Đây là thay đổi có kế hoạch, cần sao lưu và kiểm thử.

### 4.3. Không áp dụng mô hình cố định cho mọi filesystem

Một số filesystem cấp inode động hoặc có cách quản lý metadata khác. Các giới hạn có thể phụ thuộc vùng metadata, chính sách cấp phát, quota hoặc cấu trúc nội bộ. `df -i` có thể hiển thị 0, dấu gạch hoặc các con số không mang cùng ý nghĩa như một ext4 có bảng inode được thiết kế sẵn.

Btrfs cần xem cả data/metadata, profile và không gian cấp phát nội bộ. tmpfs có giới hạn dung lượng và `nr_inodes` riêng. Không tăng đĩa SSD để chữa một tmpfs bị chạm giới hạn inode.

Vì vậy, trước khi chẩn đoán “hết inode”, hãy ghi nhận loại filesystem và hiểu đại lượng mà nó cung cấp.

### 4.4. Workload nào hay tạo áp lực inode?

| Workload | Mẫu phát sinh đối tượng | Hướng cần kiểm tra |
|---|---|---|
| Cache ứng dụng | Một tệp cho mỗi khóa, không có giới hạn số lượng | Chính sách hết hạn và thu gom |
| Phiên đăng nhập | Tệp session không được dọn | Chu kỳ sống và job dọn session |
| Hàng đợi thư/tác vụ | Nhiều đối tượng nhỏ bị tồn đọng | Lý do backlog và retry |
| Build/dependency | Cây package và artifact với rất nhiều tệp | Vòng đời workspace và cache |
| Upload nhỏ | Mỗi bản ghi tạo một tệp riêng | Mô hình lưu trữ và retention |
| Log chia nhỏ quá mức | Nhiều tệp nhỏ theo thời gian/worker | Rotation, số bản giữ lại |
| Snapshot/backup | Nhiều phiên bản hoặc liên kết | Cơ chế chia sẻ và chính sách giữ |

Số lượng tệp tăng là triệu chứng. Dọn một lần mà không xử lý nguồn tạo có thể chỉ trì hoãn sự cố.

## 5. Bốn công cụ, bốn câu hỏi

### 5.1. df nhìn tài nguyên của filesystem

Dùng một đường dẫn đang tồn tại trên nơi bạn cần kiểm tra:

~~~bash
df -hT -- /duong/dan/dang/ton/tai
df -i -- /duong/dan/dang/ton/tai
~~~

Đây là mẫu lệnh; thay đường dẫn bằng thư mục thật. Nếu thao tác tạo tệp thất bại và tệp mới chưa tồn tại, dùng thư mục cha hiện có mà ứng dụng đang tạo vào.

`df -hT` trả về thông tin dung lượng và loại filesystem bao chứa đường dẫn. `df -i` chuyển sang thống kê inode. Nó không kiểm tra ổ cứng nói chung, không cộng tài nguyên của mọi filesystem thành một nơi ghi chung. Ý nghĩa các tùy chọn này được nêu trong [df(1)](https://man7.org/linux/man-pages/man1/df.1.html).

Đầu ra dung lượng thường có:

| Cột | Cách đọc |
|---|---|
| Filesystem | Nguồn filesystem được báo |
| Type | Loại filesystem nếu dùng `-T` |
| Size | Tổng dung lượng theo thống kê filesystem |
| Used | Phần được báo đã dùng |
| Avail | Phần khả dụng theo cách filesystem báo cho mục đích này |
| Use% | Tỷ lệ sử dụng theo công thức của công cụ và các số filesystem cung cấp |
| Mounted on | Điểm gắn liên quan |

Đầu ra inode thường có `Inodes`, `IUsed`, `IFree` và `IUse%`. Đừng đọc `IUse%=100%` thành “block cũng đã hết”.

Để so sánh số byte ít chịu ảnh hưởng làm tròn:

~~~bash
df -B1 --output=source,fstype,size,used,avail,pcent,target -- /duong/dan/dang/ton/tai
~~~

`-h` dùng bội 1024, còn `-H` dùng bội 1000. Khi lập báo cáo định lượng, ghi rõ đơn vị và thời điểm đo.

### 5.2. Free và available có thể khác nhau

Giao diện thống kê filesystem có thể phân biệt tổng số block trống với số block khả dụng cho người dùng không đặc quyền. Chúng không nhất thiết bằng nhau. Các trường `f_bfree` và `f_bavail` trong [statvfs](https://man7.org/linux/man-pages/man2/statvfs.2.html) thể hiện sự phân biệt này.

Ở ext4, một phần block có thể được dành cho tiến trình đặc quyền hoặc định danh được cấu hình. Mục đích có thể gồm chừa khả năng vận hành khi người dùng thường đã bị ngăn ghi. Vì vậy, `Size - Used` không nhất thiết bằng `Avail`.

Ví dụ số học giả định:

~~~text
Tổng theo thống kê:         100 GiB
Đã dùng:                    90 GiB
Phần còn trống:             10 GiB
Phần không khả dụng thường:  5 GiB
Avail được báo:              5 GiB
~~~

Không mặc định mọi ext4 đều dành đúng 5%, và không mặc định mọi filesystem đều có cơ chế tương tự. Muốn biết cấu hình thật, quản trị viên phải xác minh đúng loại và đúng thiết bị.

Không dùng việc “root còn ghi được” làm cách chữa cho ứng dụng đang thất bại. Tăng đặc quyền không xử lý nguồn tăng trưởng, quota hoặc thiết kế capacity. Cũng không giảm phần dự trữ theo một công thức chung khi chưa đánh giá vai trò filesystem. Tài liệu [tune2fs(8)](https://man7.org/linux/man-pages/man8/tune2fs.8.html) giải thích riêng cơ chế reserved blocks của họ ext.

### 5.3. du đi theo các đường dẫn có thể truy cập

Mẫu quan sát một cây thư mục đã chọn:

~~~bash
du -x -h --max-depth=1 -- /srv/thu-muc-da-xac-minh
du -x --inodes --max-depth=1 -- /srv/thu-muc-da-xac-minh
~~~

Lệnh thứ nhất ước tính dung lượng của cây; lệnh thứ hai nhìn theo inode của các đối tượng đi qua. `-x` hạn chế đi sang filesystem khác. Nó không biến một cây thư mục bất kỳ thành ảnh chụp toàn bộ filesystem.

Phân biệt:

~~~bash
du -B1 -- /duong/dan/tep
du -B1 --apparent-size -- /duong/dan/tep
~~~

Dòng đầu nhìn theo sử dụng lưu trữ được báo cho đối tượng; dòng sau theo kích thước biểu kiến. `du -b` của GNU tương đương apparent-size với đơn vị 1 byte, vì vậy không dùng `du -b` như tên khác của “byte vật lý thực cấp phát”.

Các lựa chọn `--inodes`, `--apparent-size`, `--count-links` và `--one-file-system` có ý nghĩa khác nhau; xem [du(1)](https://man7.org/linux/man-pages/man1/du.1.html).

Nếu `du` báo permission denied hoặc I/O error, tổng đó không đầy đủ. Không che stderr bằng `2>/dev/null` rồi coi kết quả là toàn bộ dữ liệu. Việc quét cây lớn cũng có thể tốn I/O; bắt đầu từ phạm vi nhỏ và phù hợp với quyền đang có.

### 5.4. stat nhìn một đối tượng cụ thể

~~~bash
stat -c 'name=%n dev=%d inode=%i links=%h size=%s blocks=%b unit=%B type=%F' -- /duong/dan/tep
~~~

Từ một dòng, bạn có thể đối chiếu:

- `dev` cùng `inode` để nhận diện đối tượng trong phạm vi đang xét.
- `links` để thấy nhiều tên đang trỏ tới cùng một inode hay không.
- `size` với `blocks × unit` để nhận diện chênh lệch logic/cấp phát.
- `type` để tránh coi một symlink hoặc thư mục như tệp dữ liệu thường.

Với GNU `stat`, mặc định xem symlink là chính đối tượng symlink; dùng `-L` nếu muốn xem đối tượng đích. Ghi rõ bạn đang đo cái nào.

Một tệp trên hệ thống đang có ghi có thể đổi giữa hai lần đo. Inode cũng có thể được tái sử dụng sau khi đối tượng cũ đã được giải phóng. Vì vậy, không lấy một số inode ghi từ nhiều ngày trước làm định danh vĩnh viễn của tệp mới.

## 6. Vì sao df và du không khớp?

### 6.1. Chúng không hỏi cùng một điều

`df` hỏi filesystem về các bộ đếm tổng thể. `du` đi qua một tập tên mà nó tìm và truy cập được, rồi cộng cách sử dụng của các đối tượng đó. Hai cách có phạm vi và nguồn số liệu khác nhau.

Một phép so sánh đáng tin cần đồng thời xác định:

1. Cùng filesystem hoặc cùng tập dữ liệu nào?
2. Cùng thời điểm tương đối, hay ứng dụng đang tăng rất nhanh?
3. Cùng đơn vị hiển thị?
4. Cùng quyền đọc và khả năng đi qua cây?
5. Có mount phủ, snapshot, hard link hoặc tệp không còn tên không?
6. Có tính theo dung lượng cấp phát hay apparent size?

Đừng lấy tổng `du` của `/var/log` trừ cho `df` của `/` rồi gọi chênh lệch là “dữ liệu bị mất”. `/var/log` chỉ là một nhánh; `/` có thể chứa nhiều nhánh khác trên cùng filesystem.

### 6.2. Tệp đã xóa tên nhưng còn được mở

Trình tự thường gặp với log:

~~~text
Dịch vụ mở app.log → giữ file descriptor tới inode X
Quản trị viên xóa tên app.log khỏi thư mục
Tên app.log không còn → du theo cây không thấy tên ấy
Dịch vụ vẫn giữ/maybe tiếp tục ghi inode X
df vẫn tính block của đối tượng chưa được giải phóng
~~~

Nếu tên cuối đã được unlink nhưng còn tham chiếu sử dụng, dung lượng chưa nhất thiết được trả ngay. Theo ngữ nghĩa unlink, một tệp không còn hard link nhưng vẫn được mở còn tồn tại cho tới khi việc giữ mở cuối cùng được đóng. Xem [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html).

Có thể kiểm tra bằng:

~~~bash
sudo lsof -nP +L1
~~~

Đây là lệnh quan sát dành cho người quản trị có quyền thích hợp; nó có thể liệt kê thông tin của nhiều tiến trình. `+L1` chọn các tệp mở có link count nhỏ hơn 1. Không chỉ nhìn chuỗi chữ “deleted”; đối chiếu PID, FD, device và inode với filesystem cần điều tra. Tùy chọn được giải thích trong [lsof(8)](https://man7.org/linux/man-pages/man8/lsof.8.html).

Không cộng cột kích thước của mọi dòng một cách máy móc: cùng inode có thể được nhiều FD hoặc tiến trình mở và xuất hiện nhiều lần.

Cách xử lý thật thường là yêu cầu đúng dịch vụ đóng/reopen log theo cơ chế hỗ trợ hoặc lên kế hoạch khởi động lại có kiểm soát. Không kill ngẫu nhiên, không ghi rỗng mọi `/proc/PID/fd/FD` và không reboot chỉ để tránh xác định thủ phạm.

### 6.3. Hard link khiến “một tên” khác “một tệp riêng”

Hai tên hard link chia sẻ cùng inode và nội dung. Xóa một tên chỉ giảm link count; dữ liệu vẫn còn nếu tên khác còn trỏ tới nó.

GNU `du` mặc định tránh tính lặp cùng tệp hard-linked trong một lần chạy. Lần chạy riêng cho từng tên có thể mỗi lần đều báo dung lượng của cùng đối tượng; cộng các kết quả đó lại sẽ tính trùng. `--count-links` chủ ý thay cách đếm nên chỉ dùng khi câu hỏi cần cách tính ấy.

Tạo hard link không sao chép toàn bộ nội dung, nhưng vẫn thêm một directory entry và có thể cần tài nguyên metadata. Nó không phải thủ thuật bảo đảm tạo được tên mới khi filesystem đã thiếu metadata.

Hai hard link không có một tên “gốc” đặc biệt về mặt đối tượng: cả hai là tên của cùng tệp. Điều này được mô tả trong [link(2)](https://man7.org/linux/man-pages/man2/link.2.html).

### 6.4. Dữ liệu bị che bởi mount

Giả sử ứng dụng từng ghi vào `/srv/data` khi đĩa dữ liệu chưa mount. Các tệp ấy nằm trên root. Sau đó một filesystem khác được mount lên `/srv/data`, khiến dữ liệu nền bị che khỏi cách đi theo đường dẫn thông thường.

Filesystem root vẫn bị tính dung lượng, trong khi một phép `du` nhìn `/srv/data` lúc này thấy nội dung của filesystem mới. Tệp nền không tự chuyển sang đĩa mới và không biến mất chỉ vì bị che.

Chẩn đoán cần kiểm tra lịch sử mount, trạng thái dịch vụ và thiết kế điểm gắn. Không unmount một đĩa đang phục vụ ứng dụng chỉ để nhìn bên dưới. Việc xem thư mục nền cần một kế hoạch riêng hoặc môi trường bảo trì phù hợp.

### 6.5. Snapshot, nén và copy-on-write

Trên filesystem hỗ trợ snapshot hoặc chia sẻ extent, xóa một đường dẫn có thể không giải phóng block vì một snapshot/đối tượng khác còn giữ tham chiếu. `du` ở một cây đang chạy cũng có thể không liệt kê mọi snapshot.

Nén làm mối quan hệ giữa độ dài logic và block khác với mô hình làm tròn đơn giản. Metadata copy-on-write còn có nhu cầu cấp phát khi cập nhật trạng thái. Với Btrfs, nên xem thống kê nội bộ thay vì chỉ suy luận từ một cột `df`.

Các lệnh quan sát, chỉ khi đã xác nhận đích là Btrfs và có công cụ phù hợp:

~~~bash
sudo btrfs filesystem usage /diem/gan-btrfs-da-xac-minh
sudo btrfs filesystem df /diem/gan-btrfs-da-xac-minh
~~~

Chúng mô tả allocation theo các lớp data/metadata/system và profile; không phải lệnh dọn dẹp. Xem cách diễn giải trong [btrfs-filesystem](https://btrfs.readthedocs.io/en/latest/btrfs-filesystem.html). Không chạy balance, xóa snapshot hoặc thay profile chỉ vì thấy chênh lệch với `du`.

## 7. Những nguyên nhân khác của “còn chỗ nhưng không ghi được”

### 7.1. Sai filesystem hoặc sai namespace

Đường dẫn `/tmp`, `/var`, `/home` và thư mục dữ liệu ứng dụng có thể thuộc các filesystem khác nhau. Thêm dung lượng cho root không tự tăng dung lượng một `/tmp` riêng.

Trong container, namespace của ứng dụng có thể có mount hoặc writable layer khác với góc nhìn của host. Một màn hình theo dõi đĩa trên host còn trống không đủ để kết luận đường ghi trong container còn trống.

Nếu ứng dụng dùng thư mục tạm để tạo tệp trước khi đổi tên hoặc chuyển kết quả, nơi đầy có thể là thư mục tạm, không phải thư mục kết quả cuối. Thu thập đường dẫn lỗi thực tế thay vì chỉ xem đích người dùng mong muốn.

### 7.2. Quota của user, group hoặc project

Quota giới hạn cách dùng tài nguyên của một phạm vi cụ thể. Filesystem toàn cục còn nhiều block và inode nhưng một user hoặc project đã chạm giới hạn vẫn có thể không tạo hoặc ghi tiếp được.

Đối với quota user, có thể quan sát nếu công cụ và quota đã được cấu hình:

~~~bash
quota -s
~~~

Lệnh này nhìn user đang chạy, không nhất thiết là tài khoản của dịch vụ bị lỗi. Quota nhóm/project cần đúng công cụ và phạm vi tương ứng. “Không có đầu ra quota” không chứng minh mọi loại quota đều không áp dụng. Xem các phạm vi hỗ trợ trong [quota(1)](https://man7.org/linux/man-pages/man1/quota.1.html).

Cần ghi nhận UID thực thi của ứng dụng, loại quota, mức dùng, hard/soft limit và grace period nếu có. Không chạy ứng dụng bằng root hoặc nâng hạn mức tùy ý như một phép kiểm tra.

### 7.3. tmpfs đầy không đồng nghĩa SSD đầy

tmpfs dùng bộ nhớ ảo và có thể sử dụng swap. Nó có giới hạn dung lượng riêng và có thể có giới hạn inode riêng qua tùy chọn `nr_inodes`.

Một tmpfs chạm giới hạn 64 MiB có thể báo không còn chỗ dù SSD còn rất nhiều. Ngược lại, tăng giới hạn tmpfs không tạo thêm RAM/swap thực; vẫn phải xét tài nguyên hệ thống. Các tính chất này được mô tả trong [tmpfs(5)](https://man7.org/linux/man-pages/man5/tmpfs.5.html).

Không ghi dữ liệu thử lớn vào `/run`, `/dev/shm` hoặc một tmpfs dùng chung để tái hiện sự cố.

### 7.4. Metadata hoặc lớp lưu trữ bên dưới thiếu tài nguyên

Một filesystem có cơ chế phân vùng không gian data và metadata có thể cần metadata mới để thực hiện thao tác dù tổng byte có vẻ còn. Thiết bị mỏng, pool snapshot, backing store của VM hoặc writable layer container cũng có thể có giới hạn riêng.

Sơ đồ minh họa:

~~~text
Ứng dụng
  → filesystem của guest
    → volume ảo/thin volume
      → pool trên host
        → thiết bị lưu trữ thật
~~~

Con số ở một lớp không xác nhận mọi lớp bên dưới còn tài nguyên. Sau khi đã kiểm tra filesystem đúng đường ghi, mở rộng chẩn đoán theo topology. Đừng resize nhiều lớp theo phỏng đoán trong lúc chưa xác định nơi cạn.

### 7.5. Không phải mọi lỗi ghi đều là ENOSPC

| Thông báo/nhóm lỗi | Câu hỏi đầu tiên |
|---|---|
| `ENOSPC`, “No space left on device” | Nơi ghi thiếu block, inode hay tài nguyên cấp phát nào? |
| `EDQUOT`, “Disk quota exceeded” | Quota của đúng user/group/project đã chạm chưa? |
| `EACCES`, “Permission denied” | Quyền truy cập đường dẫn và đối tượng có phù hợp không? |
| `EROFS`, “Read-only file system” | Mount đang chỉ đọc do cấu hình hay do lỗi? |
| `EFBIG`, “File too large” | Có giới hạn kích thước tệp hoặc giới hạn tiến trình không? |
| `EIO`, “Input/output error” | Có lỗi thiết bị/filesystem cần bảo toàn và điều tra không? |

Ứng dụng có thể gộp nhiều lỗi thành một thông báo chung. Giữ nguyên thông báo gốc, thao tác lỗi và log liên quan. Giao diện [write(2)](https://man7.org/linux/man-pages/man2/write.2.html) phân biệt các mã lỗi như quota, hết chỗ, giới hạn kích thước và I/O; tăng dung lượng không phải câu trả lời cho tất cả.

Một lần ghi thành công cũng không bảo đảm mọi dữ liệu đã được ghi bền vững xuống lưu trữ. Ứng dụng có thể gặp lỗi ở bước ghi tiếp, flush hoặc hoàn tất thao tác; không coi tệp có tên tồn tại là bằng chứng bản xuất đã hoàn chỉnh.

## 8. Quy trình chẩn đoán khi ứng dụng báo hết chỗ

### 8.1. Ghi đủ dữ kiện trước khi thay đổi

Một phiếu sự cố hữu ích cần:

| Dữ kiện | Ví dụ về câu trả lời cần thu thập |
|---|---|
| Thao tác bị lỗi | Tạo tệp mới, append log, export, giải nén hay rename? |
| Thời điểm | Mốc thời gian cùng múi giờ |
| Đường dẫn thật | Thư mục cha của tệp lỗi; cả thư mục tạm nếu có |
| Tiến trình/tài khoản | Dịch vụ và UID đang thực hiện |
| Góc nhìn | Host, VM, container hay một mount namespace riêng? |
| Thông báo gốc | Nguyên văn lỗi, mã errno nếu ứng dụng ghi lại |
| Tài nguyên | Block available, inode free, quota liên quan |
| Tốc độ tăng | Tăng đều, bùng nổ tệp nhỏ hay một tệp lớn? |
| Thay đổi gần đây | Mount, deploy, log rotation, backup, tăng đĩa? |

Không bắt đầu bằng một lệnh xóa đệ quy trên cả `/tmp`, `/var/log` hoặc cache chung. Các vùng đó có thể chứa socket, dữ liệu phiên, log cần điều tra hoặc tệp đang mở.

### 8.2. Xác định filesystem của đường dẫn lỗi

Sau khi thay đường dẫn minh họa bằng thư mục cha thật đang tồn tại:

~~~bash
affected_dir='/duong/dan/thu-muc-cha-da-xac-minh'
findmnt --target "$affected_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- "$affected_dir"
df -i -- "$affected_dir"
~~~

Với một volume được kỳ vọng mount tại điểm riêng, kiểm tra thêm exact mountpoint:

~~~bash
findmnt --mountpoint /diem/gan-du-kien -o SOURCE,TARGET,FSTYPE,OPTIONS
~~~

`--target` trả lời filesystem đang bao chứa đường dẫn; nó có thể là root nếu volume mong đợi chưa mount. `--mountpoint` kiểm tra đúng điểm gắn. Cần cả “đang ghi vào đâu” lẫn “volume mong đợi có thực sự ở đó không” khi điều tra mất mount.

Nếu đường dẫn nằm trong namespace của dịch vụ/container, các lệnh từ terminal host có thể chưa phản ánh cùng góc nhìn. Dùng cơ chế quan sát được quản lý của nền tảng để kiểm tra tại đúng nơi; bài không hướng dẫn thay namespace hoặc can thiệp container đang chạy.

### 8.3. Chọn nhánh theo dữ liệu

~~~text
Block available gần 0?
  Có → tìm nguồn tiêu thụ block; xem reserve, quota và lớp dưới nếu cần
  Không → inode free gần 0?
             Có → tìm cây có nhiều đối tượng, xác minh cơ chế inode của FS
             Không → quota, metadata, tmpfs/layer, đường ghi và lỗi gốc

df dùng nhiều, du thấp bất thường?
  → kiểm tra cùng phạm vi/quyền/đơn vị/thời điểm
  → deleted-open, mount phủ, snapshot/chia sẻ, metadata

Cả block và inode đều còn?
  → không loại bỏ quota hoặc giới hạn khác
  → phân biệt ENOSPC với EACCES/EROFS/EIO/EFBIG
~~~

“Gần 0” cần hiểu theo tốc độ phát sinh và nhu cầu giao dịch, không chỉ số phần trăm. Một batch có thể cần 20 GiB tạm trong khi còn 10 GiB. Một giao dịch ghi lại metadata cũng có thể cần chỗ mới trước khi bỏ tham chiếu cũ.

### 8.4. Khoanh vùng mà không thay đổi dữ liệu

Trong một cây đã xác minh và có quyền đọc:

~~~bash
du -x -h --max-depth=1 -- "$affected_dir"
du -x --inodes --max-depth=1 -- "$affected_dir"
~~~

Đi dần vào nhánh nổi bật thay vì quét toàn bộ cây máy nhiều lần. Khi inode là vấn đề, nhánh có nhiều GiB chưa chắc là nhánh gây cạn inode; cần thống kê số đối tượng.

Một phép đếm tên tương đối ổn định với ký tự đặc biệt, trên GNU find:

~~~bash
find "$affected_dir" -xdev -type f -printf '.\n' | wc -l
~~~

Lệnh này đếm tên tệp thường đi qua trong phạm vi đã chọn, không phải số inode duy nhất toàn filesystem. Nó không đếm thư mục, không thấy tệp đã unlink còn mở, có thể tính nhiều tên hard link và bị ảnh hưởng bởi lỗi truy cập hoặc dữ liệu đổi trong lúc chạy.

Không dùng một phép `find … | wc -l` làm kết luận duy nhất cho bộ đếm inode của `df`. `du --inodes` cũng phải được đọc trong phạm vi cây và quy tắc tính của nó.

### 8.5. Hành động sau khi xác định nguyên nhân

| Nguyên nhân đã có bằng chứng | Hướng xử lý phù hợp |
|---|---|
| Cache/session hết vòng đời | Dùng cơ chế dọn của ứng dụng, xác định retention và sửa job dọn |
| Log còn mở sau unlink | Yêu cầu dịch vụ reopen/rotate theo tài liệu; nếu cần restart thì có kế hoạch |
| Quota chạm giới hạn | Xác nhận phạm vi và chủ sở hữu dữ liệu; dọn hoặc điều chỉnh hạn mức có chủ đích |
| Dữ liệu tăng vượt capacity | Mở rộng đúng lớp hoặc di chuyển theo kế hoạch đã sao lưu |
| Cấu trúc ext4 thiếu inode cho workload | Xem giảm số tệp, mở rộng phù hợp hoặc di chuyển sang thiết kế khác |
| Volume chưa mount | Kiểm soát dịch vụ ghi, khôi phục mount đúng và xử lý dữ liệu nền có kế hoạch |
| Snapshot giữ dữ liệu | Đánh giá retention và công cụ filesystem trước khi thu hồi |
| Lỗi I/O hoặc nghi hỏng metadata | Giảm ghi, bảo toàn và chuyển sang quy trình phục hồi |

Dọn block lớn không nhất thiết giải phóng nhiều inode. Dọn rất nhiều tệp rỗng có thể giải phóng inode nhưng ít data block. Sau xử lý, đo lại cùng đường dẫn, cùng đơn vị và xác nhận ứng dụng bằng thao tác phù hợp.

Bài không cung cấp lệnh sửa filesystem đang mount, xóa snapshot, thay quota, giảm reserve hoặc resize volume. Các thay đổi đó cần một phạm vi triển khai riêng.

## 9. Thực hành có giới hạn — nhìn tận mắt tên, inode và block

### 9.1. Điều kiện và giới hạn

Dùng một VM Ubuntu hoặc môi trường học tập do bạn kiểm soát, với Bash và một thư mục cha hiện có do tài khoản thường được phép ghi. Để đầu ra dễ đối chiếu, chọn filesystem ext4 cục bộ thông thường.

Nếu nơi thực hành là network filesystem, overlay/container layer, filesystem có chia sẻ/nén đặc biệt hoặc không hỗ trợ hard link, vẫn có thể quan sát; nhưng không ép cho kết quả giống ext4. Có thể làm phần bài tập số liệu thay cho bước không phù hợp.

Lab tạo:

- Một tệp văn bản nhỏ, một hard link và một symlink.
- Một sparse file có độ dài logic 8 MiB.
- Đúng 16 tệp rỗng.
- Một tệp 1 MiB để giữ mở rồi unlink.

Không chạy vòng tạo tệp tới khi lỗi. Không dùng sudo cho lab. Chỉ thao tác trong thư mục ngẫu nhiên mà chính lab tạo.

### 9.2. Chọn thư mục và xem tài nguyên trước khi tạo

Điền đường dẫn thư mục cha thật; không chạy nguyên văn placeholder:

~~~bash
lab_parent='/DUONG_DAN_THU_MUC_HOC_TAP_DA_XAC_MINH'
findmnt --target "$lab_parent" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -B1 -- "$lab_parent"
df -i -- "$lab_parent"
~~~

Chọn nơi còn ít nhất 64 MiB khả dụng và 128 inode trống cho lab nhỏ này. Đây là điều kiện thực hành có khoảng dư, không phải mức dự phòng cho vận hành thật. Nếu tài nguyên ít, filesystem đang lỗi hoặc không xác định được đích, dừng các bước tạo và làm bài tập trên giấy.

Tạo thư mục riêng:

~~~bash
lab_dir=$(mktemp -d -- "$lab_parent/inode-lab.XXXXXX")
printf '%s\n' "$lab_dir"
~~~

Chỉ tiếp tục khi lệnh thành công, biến có đường dẫn và đường dẫn nằm ngay dưới thư mục cha đã chọn. Ghi lại đường dẫn; đừng thay nó bằng thư mục chứa dữ liệu có sẵn.

Quan sát ban đầu:

~~~bash
ls -ld -- "$lab_dir"
findmnt --target "$lab_dir" -o SOURCE,TARGET,FSTYPE
df -B1 -- "$lab_dir"
df -i -- "$lab_dir"
~~~

Vì đang đo cả filesystem, các tiến trình khác có thể làm bộ đếm đổi. Lab không yêu cầu chênh lệch `df` chính xác từng block/inode trên một máy đang hoạt động.

### 9.3. Tạo tệp và đọc metadata

~~~bash
printf 'alpha\n' > "$lab_dir/original.txt"
stat -c 'name=%n dev=%d inode=%i links=%h size=%s blocks=%b unit=%B type=%F' -- "$lab_dir/original.txt"
ls -li -- "$lab_dir/original.txt"
~~~

Với dữ liệu ASCII trên, kích thước logic dự kiến là 6 byte: 5 ký tự và một newline. Số block có thể khác theo filesystem và thời điểm cấp phát, không được giả định từ độ dài 6 byte.

Ghi lại `dev`, `inode`, `links` và `size`. Tính dung lượng báo cấp phát bằng `blocks × unit` từ chính kết quả thu được.

### 9.4. So sánh hard link với symlink

~~~bash
ln -- "$lab_dir/original.txt" "$lab_dir/hard.txt"
ln -s -- original.txt "$lab_dir/symbolic.txt"
ls -li -- "$lab_dir/original.txt" "$lab_dir/hard.txt" "$lab_dir/symbolic.txt"
stat -c 'name=%n dev=%d inode=%i links=%h size=%s type=%F' -- "$lab_dir/original.txt" "$lab_dir/hard.txt" "$lab_dir/symbolic.txt"
stat -Lc 'target-of=%n dev=%d inode=%i links=%h size=%s type=%F' -- "$lab_dir/symbolic.txt"
~~~

Kỳ vọng:

- `original.txt` và `hard.txt` có cùng `dev`/`inode`; link count của đối tượng tệp là 2.
- Symlink có inode riêng khi quan sát chính symlink.
- `stat -L` đi theo symlink và báo đối tượng đích.
- Độ dài symlink liên quan đến chuỗi đường dẫn nó chứa, không phải độ dài nội dung tệp đích.

Thêm dữ liệu qua hard link:

~~~bash
printf 'beta\n' >> "$lab_dir/hard.txt"
cat -- "$lab_dir/original.txt"
stat -c 'name=%n inode=%i links=%h size=%s' -- "$lab_dir/original.txt" "$lab_dir/hard.txt"
~~~

Cả hai tên thấy cùng nội dung. Với chuỗi đã dùng, kích thước logic dự kiến tăng từ 6 lên 11 byte. Không gọi hard link là một bản backup độc lập của nội dung.

### 9.5. Quan sát sparse file

~~~bash
truncate -s 8M -- "$lab_dir/sparse.bin"
stat -c 'name=%n size=%s blocks=%b unit=%B' -- "$lab_dir/sparse.bin"
du -B1 -- "$lab_dir/sparse.bin"
du -B1 --apparent-size -- "$lab_dir/sparse.bin"
~~~

`truncate` ở đây chỉ dùng với tệp mới của lab. Trên GNU coreutils, `8M` tương ứng 8 × 1024 × 1024 = 8.388.608 byte. Phần kéo dài bằng hole đọc như byte 0 theo mô tả của [truncate(1)](https://man7.org/linux/man-pages/man1/truncate.1.html).

Ở ext4 thông thường, dung lượng cấp phát của tệp mới này có thể rất nhỏ so với 8 MiB. Ghi lại số thật; không yêu cầu mọi máy đều in cùng một số.

Không dùng `truncate` lên một tệp thật để “đo thử”: nếu thu ngắn, nội dung phía sau bị mất. Lab cũng không sao chép sparse file sang nơi khác để tránh vô tình làm mất tính thưa.

### 9.6. Một ít tệp rỗng cũng tạo đối tượng

Vòng lặp dưới đây bị giới hạn đúng 16 lần:

~~~bash
for lab_i in {01..16}; do
  : > "$lab_dir/empty-$lab_i"
done
du -x --inodes --max-depth=1 -- "$lab_dir"
find "$lab_dir" -maxdepth 1 -type f -name 'empty-*' -printf '.\n' | wc -l
~~~

Phép đếm tên `empty-*` dự kiến cho 16 trong thư mục lab chưa bị thay đổi. Mỗi tệp thường mới có inode riêng dù logic size bằng 0.

Không lấy tổng `du --inodes` của cả thư mục làm số 16: tổng còn gồm thư mục lab, tệp thường khác, symlink và cách tránh tính lặp hard link. Cũng không kỳ vọng `df -i` chỉ thay đúng 16 trên một filesystem có các tiến trình khác đang tạo/xóa đối tượng.

Mục tiêu là thấy số lượng đối tượng tăng mà nội dung dữ liệu không cần tăng tương ứng. Không tăng vòng lặp lên hàng triệu để gây lỗi thật.

### 9.7. Giữ mở một tệp rồi xóa tên

Thực hiện toàn bộ bước này trong cùng terminal Bash. Tạo đúng một tệp 1 MiB:

~~~bash
dd if=/dev/zero of="$lab_dir/held.bin" bs=1M count=1 status=none
stat -c 'name=%n dev=%d inode=%i links=%h size=%s blocks=%b unit=%B' -- "$lab_dir/held.bin"
~~~

Chỉ tiếp tục nếu lệnh tạo thành công. Nếu lỗi, dừng và ghi nhận, không lặp để cố tạo đầy.

Mở một file descriptor chỉ đọc trong chính Bash đang dùng. Bash tự chọn FD còn trống và lưu số vào `hold_fd`:

~~~bash
exec {hold_fd}<"$lab_dir/held.bin"
printf 'shell_pid=%s fd=%s\n' "$$" "$hold_fd"
stat -Lc 'dev=%d inode=%i links=%h size=%s blocks=%b unit=%B' -- "/proc/$$/fd/$hold_fd"
~~~

Chỉ sau khi xác nhận FD hợp lệ và inode khớp tệp lab, unlink đúng tên đó:

~~~bash
rm -- "$lab_dir/held.bin"
test -e "$lab_dir/held.bin"
readlink -- "/proc/$$/fd/$hold_fd"
stat -Lc 'dev=%d inode=%i links=%h size=%s blocks=%b unit=%B' -- "/proc/$$/fd/$hold_fd"
~~~

`test -e` dự kiến trả mã khác 0 vì tên đã mất. `readlink` thường cho thấy hậu tố `(deleted)`. Metadata qua FD vẫn có thể đọc được và link count dự kiến bằng 0: đối tượng vẫn được shell giữ mở.

Không có tiến trình lạ được tạo để giữ tệp; chính Bash của lab đang giữ FD. `du` đi theo tên trong thư mục không còn thấy `held.bin`, còn tài nguyên của đối tượng có thể vẫn được filesystem giữ.

Nếu đã có `lsof` và môi trường cho phép xem tiến trình của chính mình, có thể quan sát:

~~~bash
lsof -nP -a -p "$$" +L1
~~~

`-a` kết hợp các điều kiện; `-p` giới hạn PID của shell hiện tại. Không cần cài công cụ hoặc nâng quyền chỉ để hoàn thành lab. `/proc` và `stat` đã đủ thể hiện FD còn trỏ tới đối tượng.

Không yêu cầu `df -h` thay đổi nhìn thấy được với chỉ 1 MiB. Làm tròn, cấp phát, các hoạt động khác và thời điểm đo có thể che chênh lệch. Bằng chứng trọng tâm là cùng inode qua FD trong khi tên đã không còn.

### 9.8. Đóng đúng FD của lab

~~~bash
exec {hold_fd}<&-
~~~

Sau đó đường dẫn `/proc/$$/fd/` với số FD cũ không còn trỏ tới tệp đã giữ, nếu chưa được dùng lại cho việc khác. Không mở/đóng descriptor ngẫu nhiên của tiến trình dịch vụ thật.

Trong kịch bản lab chỉ còn shell giữ mở, việc đóng FD cho phép thu hồi đối tượng đã unlink. Không suy rộng thành “mọi tệp deleted đều được thu hồi khi đóng một FD”: tiến trình khác, tham chiếu khác hoặc cơ chế filesystem có thể còn giữ nó trong tình huống thật.

### 9.9. Thu hồi đúng các tệp do lab tạo

Kiểm tra lại `lab_dir` vẫn là đường dẫn ngẫu nhiên đã ghi nhận dưới `lab_parent` và xem danh sách:

~~~bash
printf '%s\n' "$lab_dir"
ls -la -- "$lab_dir"
~~~

Nếu đường dẫn hoặc nội dung khác dự kiến, dừng để xác minh. Chỉ xóa các tên do lab đã tạo:

~~~bash
rm -- "$lab_dir/original.txt" "$lab_dir/hard.txt" "$lab_dir/symbolic.txt" "$lab_dir/sparse.bin"
for lab_i in {01..16}; do
  rm -- "$lab_dir/empty-$lab_i"
done
rmdir -- "$lab_dir"
~~~

`held.bin` đã được unlink ở bước trước và FD phải đã đóng. Nếu bạn bỏ qua bước đó, xử lý đúng trạng thái của mình; không đổi lệnh dọn thành xóa đệ quy.

`rmdir` chỉ thành công khi thư mục rỗng. Nếu còn nội dung, xem đó là tín hiệu cần kiểm tra. Không dùng ký tự đại diện trên thư mục ngoài lab để dọn cho nhanh.

### 9.10. Báo cáo quan sát

| Đối tượng/tình huống | Dữ liệu cần ghi | Nhận xét cần rút ra |
|---|---|---|
| original/hard | dev, inode, link count | Hai tên cho cùng đối tượng |
| symlink | inode của link và inode khi `-L` | Link riêng khác đối tượng đích |
| sparse | logic size và allocated blocks × unit | Logic size không phải chỗ đã cấp phát |
| 16 tệp rỗng | Số tên tạo và quan sát inode | Không có nội dung vẫn cần đối tượng |
| held sau unlink | Tên vắng, FD còn, link count 0 | Xóa tên chưa chắc trả ngay dung lượng |
| Sau cleanup | FD đóng, thư mục lab được rmdir | Chỉ thu hồi tài nguyên của lab |

Khi kết quả khác kỳ vọng, ghi loại filesystem và số liệu thật. Không sửa cấu hình hoặc tạo thêm dữ liệu để ép đầu ra giống mẫu.

## 10. Các ca phân tích số liệu

Các ca dưới đây là tình huống học tập độc lập. Không cộng dữ liệu của các ca và không dùng đường dẫn minh họa làm mục tiêu xóa trên máy thật.

### 10.1. Ca A — inode hết, byte còn nhiều

Một filesystem ext4 dành cho cache có số liệu:

~~~text
Dung lượng theo df:   200 GiB
Avail:               140 GiB
Tổng inode:          4.000.000
Inode đã dùng:       4.000.000
Inode trống:         0
Thao tác lỗi:        tạo một tệp cache mới
Thông báo:           No space left on device
~~~

Chẩn đoán ưu tiên là cạn inode theo thống kê ext4, không phải cạn byte dữ liệu. Chưa cần một tệp mới có nội dung lớn để gây lỗi; chỉ nhu cầu đối tượng mới đã đủ làm lộ vấn đề.

Quan sát tiếp cần xác định cây nào có số lượng đối tượng tăng mạnh, cache nào đã hết vòng đời và job dọn nào thất bại. Không kết luận rằng có thể xóa mọi tệp chỉ vì tên thư mục là cache.

Giả sử sau khi kiểm chứng chính sách, ứng dụng thu hồi 200.000 đối tượng riêng, mỗi đối tượng có một tên cuối cùng và không còn tham chiếu giữ mở; không có thay đổi khác. Khi filesystem hoàn tất thu hồi, số inode trống có thể tăng tương ứng 200.000 theo mô hình ca này. Không suy ra phải giải phóng một số GiB dữ liệu cố định: các đối tượng có thể rỗng hoặc rất nhỏ.

Biện pháp dài hạn phải xử lý tốc độ tạo và retention. Xóa một tệp video lớn có thể trả nhiều block nhưng chỉ trả một inode nếu đó là đối tượng duy nhất được thu hồi, nên không phù hợp làm giải pháp chính cho hàng triệu inode.

### 10.2. Ca B — có block trống nhưng phần khả dụng thường bằng 0

Một filesystem ext4 minh họa có:

~~~text
Tổng dung lượng trong mô hình: 100 GiB
Đã dùng:                       95 GiB
Block còn trống:                5 GiB
Phần còn lại dành theo cấu hình: 5 GiB
Avail cho mục đích thông thường: 0 GiB
Inode còn trống:                nhiều
~~~

Ca này khác Ca A. Vấn đề không nằm ở số inode mà ở dung lượng còn khả dụng theo chính sách cấp phát. Cần xem cấu hình dự trữ thật và nhu cầu vận hành; không lấy “vẫn còn 5 GiB” làm lý do khẳng định ứng dụng thường phải ghi được.

Giảm reserve không tạo thêm byte vật lý; nó thay đổi ai được dùng phần còn lại. Nếu ứng dụng tiếp tục tăng không kiểm soát, việc mở phần dự trữ có thể làm mất khoảng trống cần cho vận hành hệ thống. Giải pháp cần kết hợp quản lý dữ liệu và capacity.

### 10.3. Ca C — một inode xuất hiện qua nhiều descriptor

Một lần điều tra thấy:

~~~text
df của filesystem:  khoảng 60 GiB đã dùng
du của cây cùng FS: khoảng 12 GiB nhìn thấy, không có lỗi truy cập
lsof:               3 dòng deleted-open, cùng dev và inode
Kích thước logic:   48 GiB ở mỗi dòng
Quan sát qua FD:    dung lượng cấp phát được báo khoảng 42 GiB
~~~

Không cộng 48 × 3 thành 144 GiB bị giữ: ba dòng đang nói tới cùng đối tượng. Cũng không thay 48 GiB logic bằng 48 GiB vật lý được giữ nếu tệp có tính thưa hoặc cách cấp phát khác.

Đối tượng này là bằng chứng mạnh cho một phần chênh lệch, nhưng chưa chứng minh toàn bộ `60 - 12` đều do nó. Metadata, dữ liệu đang đổi và cách tính phạm vi còn cần xét. Đóng một FD cũng chưa chắc đủ khi hai FD khác vẫn giữ đối tượng.

Hành động thích hợp là tìm dịch vụ sở hữu và cơ chế đóng/reopen của nó, bảo vệ nhu cầu lưu log rồi xác nhận lại sau xử lý. Không xóa thêm các tên không liên quan để “bù” chênh lệch.

### 10.4. Ca D — quota hết trước filesystem

Một user có:

~~~text
Filesystem còn:        70 GiB khả dụng
Inode filesystem:     còn nhiều
Quota block của user:  hard limit 5 GiB
Mức dùng của user:     5 GiB
Ứng dụng báo:          Disk quota exceeded
~~~

Đây là giới hạn của một phạm vi sử dụng, không phải bằng chứng filesystem toàn cục đã cạn. Cần kiểm tra user thực thi ứng dụng có đúng user được báo quota không và loại quota có liên quan.

Nếu chuyển cùng công việc sang tài khoản khác chỉ để vượt hạn mức, bạn thay đổi chính sách tài nguyên thay vì giải quyết nguyên nhân. Hướng phù hợp là xem dữ liệu thuộc phạm vi đó, retention và yêu cầu hạn mức đã được thống nhất.

### 10.5. Ca E — đĩa dữ liệu còn trống nhưng ứng dụng ghi vào root

Thiết kế dự kiến mount đĩa dữ liệu ở `/srv/data`. Một sự cố boot làm đĩa không mount, nhưng dịch vụ vẫn chạy và tạo tệp ở thư mục nền.

~~~text
Màn hình đĩa dữ liệu: còn 170 GiB
findmnt --target /srv/data: nguồn là filesystem root
findmnt --mountpoint /srv/data: không có exact mount
Filesystem root: gần hết dung lượng khả dụng
~~~

Đĩa dữ liệu còn trống không giúp các tệp đang ghi vào root. Cần kiểm soát dịch vụ trước khi khôi phục mount để tránh tiếp tục tạo thêm dữ liệu nền hoặc che dữ liệu mới phát sinh.

Không chỉ mount đĩa lên rồi tuyên bố xong: dữ liệu nền và dữ liệu trên đĩa có thể là hai bộ khác nhau. Việc hợp nhất cần xác định chủ sở hữu, phiên bản và khoảng thời gian ghi; không tự ghi đè.

## 11. Dự phòng theo cả byte và số đối tượng

### 11.1. Theo dõi hai tốc độ tăng

Một workload có thể tăng chậm về byte nhưng nhanh về số tệp. Dashboard chỉ có `Use%` của block sẽ bỏ sót áp lực inode.

Ví dụ mô hình đơn giản:

~~~text
Dung lượng khả dụng:        100 GiB
Tăng dữ liệu ròng:          0,5 GiB/giờ
Inode còn trống:            600.000
Tăng inode ròng:            2.000 inode/giờ
~~~

Nếu giả sử tốc độ cố định và chưa tính biên an toàn:

~~~text
Thời gian theo byte: 100 / 0,5 = 200 giờ
Thời gian theo inode: 600.000 / 2.000 = 300 giờ
~~~

Trong mô hình này, byte chạm giới hạn trước, sau khoảng 200 giờ. Nếu cùng hệ thống đột ngột tăng 10.000 inode/giờ mà tốc độ byte chưa đổi, giới hạn inode rút xuống 60 giờ và trở thành nút thắt trước.

Đây là dự báo theo giả định, không phải lời hứa hệ thống còn hoạt động chính xác số giờ đó. Metadata, quota, burst, dữ liệu tạm và thay đổi workload có thể làm giới hạn đến sớm hơn. Cần khoảng dự phòng và cảnh báo trước điểm cạn.

### 11.2. Retention phải kiểm soát số lượng lẫn dung lượng

Một chính sách “giữ tối đa 20 GiB cache” có thể vẫn giữ hàng triệu tệp nhỏ. Ngược lại, “giữ tối đa 10.000 tệp” có thể vẫn vượt byte nếu mỗi tệp rất lớn.

Nên xác định rõ:

- Tuổi tối đa hoặc trạng thái hết vòng đời.
- Giới hạn tổng byte và số đối tượng.
- Cách thu gom do ứng dụng hỗ trợ.
- Cơ chế xử lý khi job dọn thất bại.
- Biên tài nguyên cho ghi tạm, rotation, export và phục hồi.
- Cách ngăn tăng trưởng vô hạn hoặc retry tạo thêm đối tượng.

Khi gộp nhiều đối tượng nhỏ vào định dạng/container khác, cần xét truy cập, cập nhật, backup và phục hồi. Không khuyên nén/gộp toàn bộ dữ liệu chỉ để giảm inode khi ứng dụng cần từng tệp riêng.

### 11.3. Báo cáo xử lý cần chứng minh đúng tài nguyên được trả

Một báo cáo phù hợp nêu:

~~~text
Đường dẫn và filesystem bị ảnh hưởng:
Loại tài nguyên cạn:
Bằng chứng block/inode/quota:
Nguồn tăng trưởng:
Phương pháp thu hồi đã dùng:
Số liệu sau thu hồi:
Kiểm tra ứng dụng:
Biện pháp ngăn lặp lại:
~~~

Nếu đã xử lý deleted-open, ghi kết quả FD được dịch vụ đóng và số liệu filesystem sau đó. Nếu xử lý inode, ghi inode free tăng và ứng dụng tạo đối tượng mới được, không chỉ ghi “đã dọn 2 GiB”.

Không tuyên bố xử lý triệt để nếu chỉ dọn dữ liệu mà chưa xác định job tạo hoặc dọn nào gây tái phát.

## 12. Bài tập tự luyện

Làm phần đề trước khi xem hướng dẫn bên dưới. Mọi số liệu là tình huống giả định độc lập.

### Bài 1 — Ghép tên với đối tượng

Trong cùng filesystem, `a.txt` và `b.txt` có cùng inode 9001 và link count 2. `c.txt` là symlink tới `a.txt` và có inode 9002.

1. Có bao nhiêu inode trong ba tên được mô tả, chỉ xét chính các đối tượng này?
2. Sửa dữ liệu qua `b.txt` thì đọc qua `a.txt` thấy gì?
3. Xóa riêng tên `a.txt` có nhất thiết giải phóng nội dung không?
4. Vì sao không thể chỉ so số inode giữa hai filesystem khác nhau để kết luận là cùng tệp?

### Bài 2 — Đọc stat không nhầm đơn vị

Một tệp thường cho kết quả:

~~~text
size=6000 blocks=16 unit=512
~~~

Tính kích thước logic và dung lượng cấp phát được báo. Có đúng không nếu nhân `blocks` với 4096 chỉ vì filesystem thường dùng block 4 KiB?

### Bài 3 — Bài tính block có giả định

Giả sử filesystem cấp phát data theo block 4096 byte, mỗi tệp đều không rỗng, không có inline data, nén, chia sẻ, hole hoặc preallocation; bỏ qua metadata bổ sung.

Có 1000 tệp, mỗi tệp chứa 1 byte. Tính tổng nội dung logic, tổng data block tối thiểu theo giả định và số byte cấp phát tương ứng. Vì sao đây chưa phải tổng dung lượng filesystem thực cần?

### Bài 4 — Sparse file

`ls -l` báo một tệp 8 MiB; `du -B1` báo rất ít dung lượng. Có thể kết luận một trong hai lệnh sai không? Nếu ứng dụng ghi kín toàn bộ tệp, dung lượng cấp phát có thể thay đổi thế nào?

### Bài 5 — Cạn inode

Filesystem ext4 có `Avail=80 GiB`, `IFree=0`. Tạo một tệp rỗng mới lỗi `ENOSPC`.

Nêu chẩn đoán ưu tiên và công cụ khoanh vùng cây có nhiều đối tượng. Xóa một tệp lớn có thể giúp được gì, và vì sao chưa đủ làm chiến lược xử lý chính?

### Bài 6 — df và du khác phạm vi

Một người so `df /` với `du /var/log`, thấy chênh lệch 40 GiB rồi kết luận 40 GiB đều là log đã xóa còn mở.

Chỉ ra lỗi lập luận. Trước khi tìm deleted-open cần đối chiếu những yếu tố nào?

### Bài 7 — Tệp đã unlink

Một tệp 2 GiB chỉ có một tên. Shell mở FD đọc nó; tên bị unlink; không có tham chiếu nào khác.

1. `du` theo thư mục có còn tìm được tên đó không?
2. Vì sao `df` có thể chưa giảm?
3. Theo giả định, sự kiện nào cho phép thu hồi đối tượng?
4. Trong máy chủ thật có nhiều FD, vì sao không thể dừng ở việc đóng một FD?

### Bài 8 — Quota

Filesystem còn nhiều block và inode. Dịch vụ chạy với UID 1500 báo `EDQUOT`. Người điều tra chạy `quota -s` bằng tài khoản cá nhân UID 1000 và không thấy vượt hạn mức.

Đã loại trừ quota được chưa? Cần xác định thêm gì?

### Bài 9 — Mount bị thiếu

Đĩa dự kiến mount ở `/srv/uploads` còn nhiều dung lượng, nhưng `findmnt --target /srv/uploads` trả filesystem root và truy vấn exact mountpoint không có kết quả.

Ứng dụng đang ghi vào đâu? Vì sao mount lại đĩa chưa đủ xử lý những tệp đã được tạo trong thời gian mất mount?

### Bài 10 — Khác loại lỗi

Ghép mỗi thông báo với hướng kiểm tra đầu tiên: quota, quyền, trạng thái read-only, giới hạn kích thước tệp, hoặc tài nguyên cấp phát.

~~~text
Disk quota exceeded
Permission denied
Read-only file system
File too large
No space left on device
~~~

Vì sao không nên xử lý cả năm bằng cách xóa dữ liệu?

### Bài 11 — Tính thời gian theo hai giới hạn

Dữ liệu hiện tại:

~~~text
Avail:               60 GiB
Tăng byte ròng:      1,5 GiB/giờ
IFree:               120.000
Tăng inode ròng:     4.000/giờ
~~~

Theo giả định tốc độ cố định, chưa có thu gom và không có giới hạn khác, tài nguyên nào chạm giới hạn trước, sau bao nhiêu giờ? Vì sao không dùng kết quả làm thời điểm bắt đầu xử lý?

### Bài 12 — Tính trùng deleted-open

`lsof` có bốn dòng cùng device và inode, mỗi dòng hiển thị size 10 GiB. Có được kết luận đang giữ 40 GiB không? Cần phân biệt những đại lượng nào?

### Bài 13 — Cách dùng công cụ

Giải thích ngắn từng lệnh trả lời điều gì và không chứng minh điều gì:

~~~bash
df -i /srv/app
du -x --inodes --max-depth=1 /srv/app
stat -c 'dev=%d inode=%i links=%h' /srv/app/data.bin
~~~

### Bài 14 — Giải pháp dài hạn

Một dịch vụ tạo 500.000 tệp session nhỏ mỗi ngày. Job dọn lỗi trong ba tuần. Sau sự cố, có người đề xuất chỉ tăng đĩa nền của VM và để ứng dụng tiếp tục như cũ.

Nêu ít nhất bốn điều cần xem trước khi coi giải pháp đó là đủ, bao gồm cả lớp filesystem và vòng đời dữ liệu.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Có hai inode theo dữ kiện: một cho đối tượng tệp chung của `a.txt`/`b.txt` và một cho symlink `c.txt`. Hai hard link nhìn cùng nội dung, nên sửa qua `b.txt` được thấy khi đọc qua `a.txt`.

Unlink `a.txt` còn tên `b.txt` trỏ tới đối tượng; nội dung chưa bị thu hồi chỉ từ thao tác đó. Số inode chỉ duy nhất trong filesystem, vì vậy phải xét cùng filesystem/định danh thiết bị và ngữ cảnh quan sát.

### Bài 2

Kích thước logic là 6000 byte. Dung lượng cấp phát được báo là:

~~~text
16 × 512 = 8192 byte
~~~

Không nhân 16 với 4096. Đơn vị đã được cung cấp là 512 byte cho mỗi block báo cáo; đó là đại lượng khác block cấp phát của filesystem.

### Bài 3

Tổng logic là 1000 byte. Theo giả định, mỗi tệp cần tối thiểu một data block, nên cần 1000 block, tương ứng:

~~~text
1000 × 4096 = 4.096.000 byte
~~~

Con số này chưa tính inode, directory entries, journal, cấu trúc quản lý cấp phát và các metadata khác. Nó cũng chỉ đúng cho bài toán đã loại các tối ưu/tình huống đặc biệt.

### Bài 4

Không. Hai lệnh có thể đang đo kích thước logic và dung lượng cấp phát. Sparse file cho phép logic lớn trong khi các hole chưa có data block tương ứng.

Khi ghi dữ liệu vào hole, filesystem có thể phải cấp phát thêm. Tệp logic đã tồn tại không bảo đảm mọi byte tương lai đều có chỗ ghi. Cần xem khả năng của filesystem và quá trình ghi thực tế.

### Bài 5

Chẩn đoán ưu tiên là cạn inode theo bộ đếm của ext4. Có thể dùng `du -x --inodes --max-depth=1` trên phạm vi đã xác minh để tìm nhánh có nhiều đối tượng, đồng thời kiểm tra permission/errors và nguồn tạo dữ liệu.

Thu hồi một tệp lớn riêng lẻ có thể trả nhiều block và một inode khi các tham chiếu đã hết. Nếu workload tồn đọng hàng triệu tệp nhỏ, một inode được trả không giải quyết quy mô và nguồn tái phát. Cần dọn theo vòng đời phù hợp và sửa cơ chế thu gom/tạo đối tượng.

### Bài 6

`/var/log` chỉ là một cây con, không đại diện mọi dữ liệu trên filesystem của `/`. Chênh lệch có thể gồm cây khác, metadata, phạm vi mount và các yếu tố khác.

Cần thống nhất filesystem, phạm vi cây, đơn vị, quyền truy cập, thời điểm, cách tính apparent/allocated và ảnh hưởng hard link/snapshot. Deleted-open là một giả thuyết cần bằng chứng, không phải phần dư số học mặc định.

### Bài 7

`du` đi theo cây thư mục không còn tên để tìm tệp đó. FD của shell vẫn giữ đối tượng nên `df` có thể tiếp tục tính tài nguyên.

Theo giả định chỉ có FD ấy giữ đối tượng và không còn hard link, đóng FD cho phép thu hồi. Trong hệ thống thật phải kiểm tra các FD/tham chiếu khác; cùng một inode có thể được giữ nhiều nơi.

### Bài 8

Chưa. Kết quả của UID 1000 không xác nhận hạn mức của UID 1500. Cần đúng tài khoản dịch vụ, đúng filesystem, đúng loại quota và các quota group/project có thể áp dụng.

Ngoài hard limit còn cần xem soft limit và grace period nếu cơ chế có chúng. Không có đầu ra của một công cụ ở một phạm vi không chứng minh toàn bộ quota đã bị loại trừ.

### Bài 9

Theo dữ kiện, đường dẫn hiện nằm trên filesystem root. Các tệp đã tạo trong thời gian mất mount có thể là dữ liệu nền ở root.

Mount lại đĩa che dữ liệu nền chứ không chuyển chúng vào đĩa. Cần kiểm soát dịch vụ ghi và lập kế hoạch đối chiếu/hợp nhất hai bộ dữ liệu, tránh ghi đè hoặc bỏ sót.

### Bài 10

- Disk quota exceeded → kiểm tra quota của đúng phạm vi.
- Permission denied → kiểm tra quyền và phân giải đường dẫn.
- Read-only file system → kiểm tra trạng thái/mục đích mount chỉ đọc và lỗi liên quan.
- File too large → kiểm tra giới hạn kích thước tệp/tiến trình.
- No space left on device → kiểm tra block, inode và tài nguyên cấp phát của đúng nơi ghi.

Xóa dữ liệu không sửa quyền, không giải thích vì sao filesystem chỉ đọc và không thay đổi giới hạn kích thước tệp. Nó có thể làm mất chứng cứ hoặc dữ liệu mà vẫn không chữa đúng nguyên nhân.

### Bài 11

~~~text
Theo byte: 60 / 1,5 = 40 giờ
Theo inode: 120.000 / 4.000 = 30 giờ
~~~

Inode chạm giới hạn trước theo mô hình, sau 30 giờ. Cần xử lý và cảnh báo sớm hơn vì tốc độ có thể tăng, tác vụ cần tài nguyên tạm, phép đo không phải dự báo chính xác và thời gian triển khai giải pháp cũng cần được dự phòng.

### Bài 12

Không được nhân bốn. Các dòng có thể là nhiều FD/tiến trình giữ cùng một đối tượng. Cần phân biệt số tham chiếu, số inode duy nhất, kích thước logic và dung lượng cấp phát thực được báo.

Nếu có sparse, chia sẻ hoặc cơ chế riêng của filesystem, ngay cả size 10 GiB của một inode cũng chưa tự là 10 GiB có thể giải phóng.

### Bài 13

`df -i` nhìn thống kê inode của filesystem bao chứa `/srv/app`, không chỉ inode bên dưới cây này.

`du --inodes` đi qua cây được chỉ định và thống kê đối tượng theo quy tắc của công cụ, có giới hạn từ quyền và mount boundary; nó không thấy mọi inode của cả filesystem hoặc đối tượng đã unlink không còn tên.

`stat` đối chiếu định danh thiết bị/inode và hard link count của một đối tượng đang có tên. Nó không thống kê toàn bộ capacity, không cho biết quota còn lại và không tự xác nhận các đường dẫn khác có cùng inode.

### Bài 14

Cần xác định ít nhất:

1. Filesystem nào bị ảnh hưởng và byte hay inode/metadata nào đã cạn.
2. Việc tăng đĩa nền đã được phản ánh tới partition/volume/filesystem chưa; không coi các lớp tự tăng cùng nhau.
3. Với filesystem cụ thể, khả năng inode/metadata tăng như thế nào và có phù hợp số đối tượng không.
4. Vì sao job dọn lỗi, session nào đã hết vòng đời và cách dọn được ứng dụng hỗ trợ.
5. Chính sách retention có giới hạn số đối tượng lẫn byte không.
6. Cảnh báo theo tốc độ tăng và thời gian còn lại đã có chưa.
7. Dữ liệu và dịch vụ được bảo vệ, kiểm thử và khôi phục thế nào khi thay đổi capacity.

Ba tuần tạo 500.000 tệp/ngày tương ứng 10.500.000 lần tạo trong mô hình không có dọn và chưa tính thay đổi khác. Số lượng đó cho thấy chỉ tăng byte có thể bỏ qua bản chất của workload.

## 14. Tiêu chí hoàn thành bài học

Bạn đạt mục tiêu khi có thể giải thích một tệp có tên ở thư mục, metadata gắn với inode và dữ liệu được cấp phát theo cơ chế filesystem; đọc được sự khác nhau giữa logic size, block usage và inode usage; đồng thời không quy mọi lỗi ghi về “đĩa vật lý đầy”.

Với một ca sự cố, hãy chỉ ra đúng đường ghi, filesystem, tài khoản, đại lượng cạn và bằng chứng. Với lab, ghi số liệu thật, hiểu giới hạn của phép đo và thu hồi đúng tệp/FD của mình. Hành động quản trị tiếp theo phải xuất phát từ lớp đã xác định, cùng kế hoạch xử lý nguồn tăng trưởng và nhu cầu dữ liệu.

