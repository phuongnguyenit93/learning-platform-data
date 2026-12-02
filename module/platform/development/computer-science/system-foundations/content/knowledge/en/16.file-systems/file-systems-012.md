# Hạn ngạch, hết dung lượng, hết inode và lỗi tệp vẫn mở sau khi xóa

Một hệ thống tệp có thể báo hết chỗ dù người dùng vẫn thấy nhiều tệp nhỏ, hoặc báo người dùng đã vượt hạn ngạch trong khi lệnh kiểm tra dung lượng cho thấy ổ đĩa còn trống. Một tình huống khác thường gây nhầm lẫn là đã xóa tệp log rất lớn nhưng dung lượng trống không tăng. Những hiện tượng này liên quan đến các loại tài nguyên khác nhau mà hệ thống tệp quản lý: khối dữ liệu, inode, metadata, hạn ngạch và các tham chiếu còn tồn tại đến tệp.

Trong phạm vi nền tảng hệ thống máy tính, hiểu các hiện tượng này giúp người vận hành giải thích lỗi I/O, quản lý lưu trữ và chẩn đoán vấn đề hiệu năng, độ tin cậy. Người phát triển cũng cần biết cách ứng dụng phản ứng khi thao tác ghi thất bại, cách dịch vụ giữ tệp mở và cách thiết kế log, cache, dữ liệu tạm để tránh làm đầy hệ thống.

## 1. Một hệ thống tệp quản lý nhiều loại tài nguyên

Dung lượng lưu trữ không chỉ là tổng số byte mà người dùng nhìn thấy trong các tệp. Hệ thống tệp còn cần không gian để lưu metadata, ánh xạ tên tệp đến đối tượng lưu trữ và quản lý quyền truy cập.

### 1.1. Khối dữ liệu

Khối dữ liệu (data block) là đơn vị cấp phát dung lượng cho nội dung tệp trên nhiều hệ thống tệp. Kích thước khối và cách cấp phát tùy hệ thống tệp. Một tệp có kích thước logic nhỏ vẫn có thể chiếm ít nhất một phần đơn vị cấp phát; thư mục và metadata cũng cần dung lượng.

Khi các khối dữ liệu khả dụng cạn kiệt, thao tác tạo hoặc mở rộng tệp có thể thất bại với lỗi ENOSPC (No space left on device). Lỗi có thể xảy ra khi ghi dữ liệu, tạo tệp mới, mở rộng tệp hoặc cập nhật metadata.

### 1.2. Inode và metadata

Trên nhiều hệ thống tệp Unix-like, inode là cấu trúc lưu thông tin về một đối tượng tệp, ví dụ loại đối tượng, quyền, chủ sở hữu, kích thước, thời điểm và tham chiếu đến các khối dữ liệu. Tên tệp được lưu trong thư mục và liên kết đến inode. Tên không phải là bản thân inode.

Một inode có thể đại diện cho tệp thường, thư mục, symbolic link hoặc một số loại đối tượng hệ thống tệp khác. Vì vậy, tạo rất nhiều tệp nhỏ có thể làm cạn inode dù tổng dung lượng nội dung vẫn còn.

Khái niệm inode phổ biến trên ext4 và nhiều hệ thống tệp Unix-like, nhưng không phải mọi hệ thống tệp đều quản lý hoặc công bố inode theo cùng cách. XFS có cách cấp phát inode động; trên Windows, người quản trị thường không theo dõi inode theo mô hình Unix mà quan sát các cấu trúc metadata riêng của hệ thống tệp.

### 1.3. Metadata và dung lượng dành riêng

Hệ thống tệp cần dung lượng cho bảng phân bổ, journal, cây metadata, thư mục, bản đồ không gian trống và các cấu trúc nội bộ khác. Các hệ thống tệp có thể dành một phần dung lượng cho tài khoản đặc quyền hoặc cho mục đích phục hồi.

Ví dụ, ext4 có thể cấu hình một tỷ lệ khối dành riêng cho tiến trình đặc quyền. Người dùng thông thường có thể thấy dung lượng khả dụng thấp hơn phần dung lượng chưa cấp phát mà quản trị viên có thể sử dụng. Dung lượng dành riêng không nên được xem như khoảng trống có thể dùng tùy ý cho mọi ứng dụng.

Một số hệ thống tệp dùng copy-on-write, snapshot, nén hoặc chia sẻ khối. Trong các trường hợp đó, dung lượng thực tế còn phụ thuộc các tham chiếu đến khối dữ liệu và metadata của snapshot. Xóa một tên tệp không nhất thiết làm giải phóng ngay mọi khối mà tệp từng sử dụng.

## 2. Hạn ngạch hệ thống tệp (quota)

Quota là cơ chế giới hạn lượng tài nguyên lưu trữ mà một người dùng, nhóm hoặc dự án được phép sử dụng trên một hệ thống tệp. Quota giúp nhiều người hoặc nhiều dịch vụ dùng chung một vùng lưu trữ mà một chủ thể không thể chiếm hết tài nguyên của những chủ thể khác.

### 2.1. Những loại hạn ngạch thường gặp

Quota thường giới hạn một hoặc nhiều đại lượng:

- **Block quota:** giới hạn lượng dung lượng dữ liệu được cấp phát.
- **Inode quota:** giới hạn số lượng đối tượng tệp mà chủ thể được tạo hoặc sở hữu.
- **User quota:** áp dụng theo người dùng.
- **Group quota:** áp dụng theo nhóm.
- **Project hoặc directory quota:** giới hạn dung lượng hoặc số inode của một cây thư mục hay dự án. Cách triển khai phụ thuộc hệ thống tệp và hệ điều hành.

Ví dụ, một tài khoản có thể được cấp tối đa 10 GiB và 100.000 inode. Tài khoản đó có thể bị từ chối tạo tệp mới khi đã dùng hết inode dù vẫn còn nhiều GiB trống. Ngược lại, một tệp lớn có thể làm vượt block quota dù số lượng tệp còn rất ít.

### 2.2. Soft limit, hard limit và thời gian ân hạn

Một số hệ thống quota hỗ trợ hai ngưỡng:

- **Soft limit:** ngưỡng thông thường. Khi vượt ngưỡng, người dùng có thể tiếp tục sử dụng tài nguyên trong một khoảng thời gian ân hạn (grace period).
- **Hard limit:** giới hạn cứng. Không thể cấp phát vượt ngưỡng này, trừ khi chính sách hoặc quyền đặc biệt cho phép.

Nếu soft limit bị vượt quá thời gian ân hạn, hệ thống có thể từ chối các lần cấp phát tiếp theo cho đến khi mức sử dụng giảm xuống dưới ngưỡng. Cách thể hiện và cấu hình thời gian ân hạn khác nhau theo nền tảng.

Quota là chính sách riêng của hệ thống tệp hoặc lớp lưu trữ. Nó không đồng nghĩa với tổng dung lượng của phân vùng. Vì vậy, một filesystem có thể còn nhiều chỗ trống nhưng một người dùng vẫn gặp lỗi EDQUOT (Disk quota exceeded).

### 2.3. Quota khác với dung lượng toàn hệ thống tệp

Có thể hình dung hai giới hạn hoạt động đồng thời:

1. Hệ thống tệp phải còn tài nguyên để cấp phát.
2. Chủ thể yêu cầu cấp phát phải còn quota.

Một thao tác ghi chỉ thành công khi các điều kiện liên quan đều được đáp ứng. Nếu filesystem hết khối, nhiều người dùng có thể cùng gặp ENOSPC. Nếu chỉ một người dùng vượt quota, người dùng đó có thể gặp EDQUOT trong khi những người khác vẫn ghi được.

Quota cũng có thể được áp dụng ở lớp lưu trữ khác, chẳng hạn giới hạn dung lượng volume, container hoặc dịch vụ lưu trữ mạng. Khi chẩn đoán cần xác định chính xác giới hạn nằm ở lớp nào.

## 3. Phân biệt hết block, hết inode và vượt quota

Các lệnh kiểm tra dung lượng và inode cung cấp những góc nhìn khác nhau. Trên Linux, có thể bắt đầu bằng:

~~~sh
df -hT /duong/dan
df -i /duong/dan
~~~

- **df -hT** hiển thị dung lượng filesystem theo đơn vị dễ đọc và loại filesystem.
- **df -i** hiển thị số inode đã dùng, còn trống và tỷ lệ sử dụng inode trên các filesystem có báo cáo thông tin này.

Nếu cột dung lượng đã gần 100% nhưng inode còn nhiều, cần tìm nguyên nhân sử dụng block. Nếu inode đã gần 100% nhưng dung lượng vẫn còn, hãy kiểm tra số lượng tệp và thư mục. Nếu cả hai còn chỗ mà một tài khoản vẫn không ghi được, cần kiểm tra quota, quyền truy cập và các giới hạn ở lớp lưu trữ khác.

Lệnh du thường được dùng để tìm thư mục đang chiếm nhiều dung lượng:

~~~sh
du -xhd1 /duong/dan
~~~

Đây là cú pháp GNU du trên Linux. Tùy chọn -x giới hạn việc đi qua các filesystem khác; -d 1 giới hạn độ sâu hiển thị. Trên macOS hoặc BSD, tùy chọn tương đương có thể khác.

Kết quả df và du không nhất thiết bằng nhau. df quan sát mức sử dụng ở cấp filesystem, còn du duyệt những đường dẫn có thể truy cập trong cây thư mục. Chênh lệch có thể đến từ:

- Tệp đã bị xóa khỏi thư mục nhưng vẫn đang được tiến trình mở.
- Metadata và cấu trúc nội bộ của filesystem.
- Snapshot giữ lại các khối cũ.
- Tệp sparse, nén, deduplicate hoặc chia sẻ khối.
- Quyền truy cập khiến du không thể đọc hết cây thư mục.
- Các mount lồng nhau, container hoặc mount namespace khác nhau.
- Dữ liệu đang được cấp phát hoặc thu hồi theo cơ chế riêng của filesystem.

Không nên kết luận rằng dữ liệu bị mất chỉ vì df lớn hơn tổng du. Trước tiên cần xác định filesystem, mount point, quyền truy cập và các tham chiếu còn tồn tại.

## 4. Hết inode dù vẫn còn dung lượng

Hết inode thường xảy ra khi một ứng dụng tạo số lượng rất lớn tệp nhỏ. Ví dụ: cache tạo một tệp cho mỗi khóa, hàng đợi tạo một tệp cho mỗi công việc, hoặc ứng dụng ghi log theo từng yêu cầu mà không dọn tệp cũ.

Các dấu hiệu thường gặp:

- Có thể ghi thêm vào một số tệp hiện có nhưng không tạo được tệp mới.
- Ứng dụng báo ENOSPC dù df -h cho thấy vẫn còn nhiều dung lượng.
- df -i hiển thị inode đã dùng gần 100%.
- Các thư mục cache, session, thư mục tạm hoặc hàng đợi chứa rất nhiều mục nhỏ.

### 4.1. Cách tìm nơi tiêu thụ inode

Trên Linux, có thể đếm số tệp trong một cây thư mục bằng find:

~~~sh
find /duong/dan -xdev -type f | wc -l
~~~

Lệnh này chỉ đếm tệp thường trong filesystem được chỉ định; nó không bao gồm tất cả loại đối tượng như thư mục, symbolic link, socket hay FIFO. Đây là phép đo định hướng, không thay thế số liệu inode của filesystem.

Có thể tìm các thư mục chứa nhiều mục bằng cách thống kê theo từng nhánh hoặc dùng công cụ kiểm kê inode chuyên dụng. Cần bảo đảm lệnh không quét qua các mount khác ngoài phạm vi điều tra, đặc biệt trên máy chủ có nhiều volume.

### 4.2. Cách khắc phục

- Xác định ứng dụng hoặc tác vụ tạo quá nhiều tệp.
- Dọn các tệp cache, tệp tạm hoặc dữ liệu hết hạn theo chính sách của ứng dụng.
- Xóa theo lô có kiểm soát để tránh tạo tải I/O đột biến.
- Điều chỉnh cách lưu trữ, chẳng hạn gom nhiều bản ghi nhỏ vào cơ sở dữ liệu hoặc tệp phân đoạn khi phù hợp.
- Nếu nhu cầu hợp lệ tăng lâu dài, mở rộng filesystem hoặc chuyển dữ liệu sang filesystem có mô hình cấp phát inode phù hợp hơn.

Không xóa hàng loạt tệp chỉ dựa trên tên hoặc tuổi tệp nếu chưa hiểu ứng dụng sở hữu chúng. Xóa nhầm session, queue hoặc metadata có thể gây mất dữ liệu nghiệp vụ.

## 5. Tệp đã xóa nhưng vẫn chiếm dung lượng

Trên hệ thống Unix-like, tên tệp và đối tượng tệp là hai khái niệm khác nhau. Lệnh unlink() xóa một liên kết tên trong thư mục. Nếu đó là liên kết cuối cùng, số liên kết (link count) của inode giảm về 0. Tuy nhiên, nếu một tiến trình vẫn đang giữ file descriptor mở, đối tượng tệp và các khối dữ liệu của nó vẫn tồn tại.

Nhân hệ điều hành chỉ có thể giải phóng dữ liệu khi không còn tên liên kết và không còn tham chiếu đang sử dụng đối tượng đó. Các tham chiếu còn lại có thể là:

- File descriptor đang mở trong một tiến trình.
- Một bản sao descriptor được tạo qua dup() hoặc được kế thừa qua fork().
- Một vùng nhớ vẫn ánh xạ tệp (memory mapping).
- Các tham chiếu nội bộ khác do hệ điều hành quản lý.

Điều này giải thích hiện tượng xóa tệp log vài gigabyte nhưng dung lượng filesystem không tăng. Tiến trình ghi log vẫn đang giữ descriptor trỏ đến inode cũ, dù tên tệp đã biến mất khỏi thư mục.

~~~mermaid
flowchart TD
    A["Tên tệp trong thư mục"] --> B["Inode và dữ liệu"]
    C["File descriptor của tiến trình"] --> B
    A -->|"unlink: bỏ tên cuối cùng"| D["Không còn tên trong thư mục"]
    D --> E{"Còn descriptor hoặc mapping?"}
    E -->|"Có"| F["Dữ liệu vẫn được giữ"]
    E -->|"Không"| G["Filesystem có thể thu hồi inode và block"]
    F -->|"Đóng descriptor và bỏ mapping cuối cùng"| G
~~~

### 5.1. Vì sao df thấy dung lượng đã dùng nhưng du không thấy tệp?

Sau khi tên tệp cuối cùng bị xóa:

- du không thể tìm tệp bằng cách duyệt cây thư mục thông thường.
- df vẫn tính các block mà filesystem chưa thu hồi.
- Tiến trình đang giữ descriptor có thể tiếp tục đọc hoặc ghi đối tượng đó.
- Khi tham chiếu cuối cùng được đóng hoặc bỏ, filesystem mới có thể thu hồi dung lượng, nếu không còn snapshot hay cơ chế lưu giữ khác.

Nếu tệp có nhiều hard link, xóa một tên chỉ làm giảm link count. Dữ liệu vẫn có thể được tìm thấy qua tên khác. Hiện tượng “đã xóa nhưng vẫn mở” chỉ giải thích trường hợp tên liên kết cuối cùng đã bị xóa mà tham chiếu đang mở vẫn còn.

### 5.2. Nhận diện tệp đã unlink nhưng vẫn mở trên Linux

Công cụ lsof có thể liệt kê các tệp đang mở nhưng không còn liên kết tên. Trên Linux, quản trị viên có thể dùng:

~~~sh
sudo lsof -nP +L1
~~~

+L1 lọc các tệp có link count nhỏ hơn 1. Kết quả thường cho biết tiến trình, PID, descriptor, kích thước và đường dẫn cũ. Đường dẫn có thể được đánh dấu là deleted.

Nếu cần kiểm tra một descriptor cụ thể trên Linux, có thể xem liên kết trong procfs:

~~~sh
readlink /proc/PID/fd/FD
~~~

Thay PID và FD bằng giá trị tìm được từ lsof. Đường dẫn procfs này là đặc thù Linux; hệ BSD và macOS có công cụ, giao diện quan sát khác. Không phải mọi hệ điều hành đều cung cấp procfs hoặc cùng định dạng đầu ra.

### 5.3. Giải phóng dung lượng an toàn

Cách xử lý ưu tiên là yêu cầu ứng dụng đóng tệp cũ và mở lại tệp log hiện tại. Tùy dịch vụ, có thể dùng cơ chế reload log, gửi tín hiệu được tài liệu dịch vụ hỗ trợ hoặc khởi động lại dịch vụ một cách có kiểm soát.

Trước khi hành động, cần xác minh:

1. PID và descriptor thuộc đúng tiến trình.
2. Tệp cũ thực sự là tệp log hoặc dữ liệu có thể tái tạo.
3. Ứng dụng có hỗ trợ reopen hoặc reload tệp.
4. Không có tiến trình con hay luồng khác vẫn giữ descriptor.
5. Việc đóng tệp không làm mất dữ liệu đang chờ ghi.

Không nên tùy tiện kết thúc tiến trình hoặc ghi đè descriptor qua procfs. Truncate một tệp đang được ứng dụng ghi có thể làm mất dữ liệu, thay đổi nội dung mà ứng dụng đang kỳ vọng hoặc gây hành vi khó dự đoán. Nếu cần can thiệp ở mức descriptor, hãy theo quy trình vận hành đã được kiểm thử của dịch vụ.

### 5.4. Liên hệ với log rotation

Một quy trình log rotation thường đổi tên hoặc tạo tệp log mới rồi yêu cầu ứng dụng mở lại log. Nếu ứng dụng không đóng descriptor cũ, nó có thể tiếp tục ghi vào tệp đã đổi tên hoặc đã bị xóa.

Hai cách xử lý phổ biến có trade-off:

- **Rename/create rồi yêu cầu reopen:** thường giữ được ranh giới tệp rõ ràng, nhưng cần ứng dụng hỗ trợ mở lại log hoặc có cơ chế gửi tín hiệu phù hợp.
- **Copytruncate:** sao chép nội dung log rồi cắt ngắn tệp gốc. Cách này có thể làm mất một phần bản ghi nếu ứng dụng ghi đồng thời trong khoảng sao chép và truncate.

Nên ưu tiên cơ chế log rotation được ứng dụng hỗ trợ và kiểm thử dưới tải. Không nên xem thao tác xóa log là đủ để giải phóng dung lượng.

## 6. Những lỗi thường gặp khi tài nguyên lưu trữ cạn

Các lỗi sau có nguyên nhân khác nhau và cần được phân biệt:

| Mã lỗi | Ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| ENOSPC | Filesystem hoặc lớp lưu trữ không còn tài nguyên để cấp phát | Kiểm tra block, inode, metadata, snapshot và dung lượng volume |
| EDQUOT | Người dùng, nhóm hoặc dự án đã vượt quota | Kiểm tra quota block và inode của chủ thể |
| EFBIG | Thao tác làm tệp vượt giới hạn kích thước được phép | Kiểm tra giới hạn tệp, quota hoặc chính sách ứng dụng |
| EROFS | Filesystem chỉ đọc | Kiểm tra trạng thái mount, lỗi filesystem và chính sách bảo vệ |
| EACCES hoặc EPERM | Không đủ quyền thực hiện thao tác | Kiểm tra quyền, ACL, chủ sở hữu và chính sách bảo mật |
| EMFILE | Tiến trình đã dùng hết file descriptor được phép | Kiểm tra descriptor leak và giới hạn tiến trình |
| ENFILE | Bảng file mở toàn hệ thống đã cạn | Kiểm tra số lượng tệp đang mở toàn máy và các dịch vụ liên quan |
| EIO | Lỗi I/O ở thiết bị hoặc lớp lưu trữ | Kiểm tra kernel log, thiết bị, filesystem và hạ tầng lưu trữ |

ENOSPC không chỉ xuất hiện khi ghi nội dung tệp. Tạo thư mục, tạo tệp mới, cập nhật metadata hoặc cấp phát block cho một thao tác khác cũng có thể thất bại. EDQUOT cũng có thể xuất hiện khi một thao tác tạo inode hoặc mở rộng tệp vượt hạn ngạch tương ứng.

Với một số filesystem, việc cấp phát block có thể bị trì hoãn. Lệnh write() có thể đã chấp nhận dữ liệu vào bộ đệm nhưng lỗi chỉ xuất hiện khi flush hoặc đồng bộ dữ liệu. Vì vậy, chương trình cần xử lý lỗi từ write(), fsync() và close() theo hợp đồng của hệ điều hành và thư viện đang dùng; không nên mặc định rằng write() thành công đồng nghĩa dữ liệu đã được lưu bền vững.

## 7. Quy trình chẩn đoán theo thứ tự

Khi ứng dụng báo không thể ghi tệp, hãy xác định đúng filesystem và phân loại giới hạn trước khi xóa dữ liệu.

### Bước 1: Xác định đường dẫn và mount chứa dữ liệu

~~~sh
df -hT /duong/dan/ung-dung
findmnt -T /duong/dan/ung-dung
~~~

Trên Linux, findmnt -T giúp xác định mount chứa đường dẫn. Trong môi trường container, cần kiểm tra cả góc nhìn bên trong container và filesystem/volume trên host. Một đường dẫn trong container có thể nằm trên overlay filesystem hoặc volume riêng.

### Bước 2: Kiểm tra block và inode

~~~sh
df -hT /duong/dan/ung-dung
df -i /duong/dan/ung-dung
~~~

Ghi nhận dung lượng còn khả dụng, số inode còn lại và tỷ lệ sử dụng. Kiểm tra đúng mount point thay vì chỉ xem filesystem gốc.

### Bước 3: Kiểm tra quota

Với hệ Linux có cài quota tools, người dùng có thể thử:

~~~sh
quota -s
~~~

Quản trị viên có thể kiểm tra báo cáo quota toàn filesystem bằng công cụ phù hợp, ví dụ:

~~~sh
sudo repquota -a
~~~

Trên XFS, công cụ xfs_quota cung cấp báo cáo quota theo kiểu filesystem:

~~~sh
sudo xfs_quota -x -c 'report -h' /mount
~~~

Các lệnh và tùy chọn này phụ thuộc hệ điều hành, filesystem, cách bật quota và quyền quản trị. Nếu quota được áp dụng ở storage backend, container hoặc dịch vụ mạng, phải kiểm tra tại đúng lớp đó.

### Bước 4: Tìm dữ liệu chiếm block hoặc inode

Dùng du để tìm thư mục lớn, giới hạn trong filesystem đang điều tra:

~~~sh
sudo du -xhd1 /mount
~~~

Nếu nghi hết inode, kiểm tra các thư mục có rất nhiều mục nhỏ. Không xóa tệp chỉ vì một thư mục có số lượng lớn; trước hết xác định ứng dụng sở hữu dữ liệu và chính sách lưu giữ.

### Bước 5: Tìm tệp đã xóa nhưng còn mở

~~~sh
sudo lsof -nP +L1
~~~

Đối chiếu kích thước, PID, descriptor và đường dẫn cũ. Xác nhận tiến trình có thể đóng hoặc mở lại tệp trước khi thực hiện hành động.

### Bước 6: Kiểm tra log và lớp lưu trữ

Trên Linux, xem kernel log và log dịch vụ để tìm lỗi thiết bị, lỗi filesystem, remount read-only hoặc thông báo từ volume backend. Nếu filesystem có snapshot, thin provisioning, quota dự án hoặc cơ chế copy-on-write, hãy kiểm tra dung lượng ở lớp tương ứng.

Không nên chạy công cụ sửa chữa filesystem trên một filesystem đang được sử dụng nếu chưa tuân thủ quy trình của hệ điều hành và nhà cung cấp lưu trữ. Chẩn đoán, sao lưu và xác định đúng thiết bị phải đi trước thao tác sửa chữa.

## 8. Tình huống minh họa

Một dịch vụ ghi log vào /var/log/service/app.log. Sau một sự cố, tệp log tăng lên 8 GiB. Quản trị viên xóa tệp để lấy lại dung lượng, nhưng lệnh df vẫn báo filesystem gần đầy.

Có thể điều tra như sau:

1. df cho thấy filesystem vẫn đang sử dụng nhiều block.
2. du không còn liệt kê tệp log cũ vì tên tệp đã bị xóa.
3. lsof +L1 cho thấy tiến trình dịch vụ vẫn giữ descriptor đến tệp cũ có kích thước lớn.
4. Dịch vụ tiếp tục ghi vào inode đó dù đường dẫn app.log đã biến mất.
5. Sau khi xác nhận đúng tiến trình, quản trị viên yêu cầu dịch vụ reopen log theo cơ chế được hỗ trợ.
6. Khi descriptor cũ được đóng và không còn mapping hay tham chiếu khác, filesystem có thể thu hồi các block và df phản ánh dung lượng trống tăng lên.

Nếu lsof không tìm thấy tệp deleted nhưng df vẫn chênh lệch lớn so với du, cần xem xét metadata, snapshot, mount lồng nhau, dữ liệu bị che bởi mount point, quota hoặc dung lượng được giữ ở lớp lưu trữ khác. Không nên giả định mọi chênh lệch đều do tệp đang mở.

## 9. Phòng ngừa sự cố

### 9.1. Theo dõi nhiều chỉ số

Giám sát lưu trữ nên theo dõi ít nhất:

- Dung lượng block đã dùng và còn trống.
- Tỷ lệ inode đã dùng và còn trống.
- Mức sử dụng quota theo người dùng, nhóm hoặc dự án.
- Số lượng tệp và tốc độ tạo tệp.
- Dung lượng log, cache, thư mục tạm và hàng đợi.
- Số file descriptor đang mở của tiến trình quan trọng.
- Dung lượng snapshot, volume và storage pool nếu có.

Cảnh báo nên được kích hoạt trước khi chạm ngưỡng cạn. Ngưỡng phù hợp phụ thuộc tốc độ tăng dữ liệu và thời gian cần để mở rộng hoặc dọn dẹp.

### 9.2. Quản lý log và dữ liệu tạm

- Thiết lập log rotation theo kích thước hoặc thời gian.
- Cấu hình ứng dụng reopen log đúng cách sau khi rotate.
- Giới hạn thời gian lưu cache, session và tệp tạm.
- Dọn dữ liệu theo chính sách của ứng dụng, không chỉ theo tên tệp.
- Tránh tạo một tệp nhỏ cho mỗi sự kiện nếu số lượng có thể tăng không giới hạn.
- Theo dõi cả dung lượng và số lượng đối tượng được tạo.

### 9.3. Thiết kế ứng dụng xử lý lỗi I/O

Ứng dụng cần coi lỗi lưu trữ là tình huống có thể xảy ra trong vận hành:

- Kiểm tra giá trị trả về của open(), write(), fsync(), rename() và các thao tác liên quan.
- Phân biệt ENOSPC, EDQUOT, EIO và lỗi quyền để ghi nhận nguyên nhân đúng.
- Xử lý ghi một phần và gián đoạn theo đúng hợp đồng của API.
- Không xóa dữ liệu gốc trước khi dữ liệu thay thế được ghi thành công.
- Khi dùng tệp tạm để cập nhật nguyên tử, bảo đảm tệp tạm nằm trên filesystem phù hợp và xử lý lỗi khi đổi tên.
- Đặt giới hạn cho cache, queue và dữ liệu sinh ra tự động.
- Đóng descriptor khi không còn dùng; bảo đảm tiến trình con không giữ descriptor ngoài ý muốn.

Với thao tác cần độ bền dữ liệu, chương trình phải hiểu rõ thứ tự ghi, fsync tệp và đồng bộ thư mục khi cần thiết theo yêu cầu của filesystem và nền tảng. Việc ghi dữ liệu vào bộ đệm không đồng nghĩa dữ liệu đã được lưu bền vững trên thiết bị.

### 9.4. Lập kế hoạch quota và mở rộng

Quota nên phản ánh nhu cầu thực tế và có khoảng dự phòng. Đặt hard limit quá thấp có thể làm dịch vụ dừng đột ngột; không có giới hạn có thể để một dịch vụ chiếm hết tài nguyên dùng chung. Cần theo dõi tốc độ tăng trưởng, xác định người chịu trách nhiệm và có quy trình nâng hạn ngạch.

Khi cần mở rộng, phải xác định giới hạn nằm ở filesystem, phân vùng, logical volume, storage pool, volume container hay backend mạng. Tăng dung lượng ở một lớp không tự động làm tăng giới hạn ở tất cả lớp còn lại.

## 10. Những nhầm lẫn cần tránh

- **Filesystem còn trống nghĩa là mọi người dùng đều ghi được:** sai khi quota của người dùng hoặc dự án đã cạn.
- **Còn block nghĩa là còn tạo được tệp:** sai khi inode đã hết hoặc quota inode đã đạt giới hạn.
- **Xóa tệp lớn là dung lượng sẽ tăng ngay:** sai nếu descriptor, mapping, hard link hoặc snapshot vẫn giữ dữ liệu.
- **du và df phải có kết quả giống nhau:** sai vì chúng đo ở hai lớp khác nhau và có thể nhìn thấy tập đối tượng khác nhau.
- **ENOSPC luôn là do đĩa vật lý đầy:** sai vì lỗi có thể đến từ inode, metadata, volume, quota hoặc storage backend.
- **Khởi động lại bất kỳ tiến trình nào cũng an toàn:** sai vì tiến trình có thể đang xử lý giao dịch hoặc giữ dữ liệu chưa được ghi bền vững.
- **Tăng quota giải quyết mọi lỗi ghi:** sai nếu nguyên nhân là filesystem đầy, thiết bị lỗi, mount read-only hoặc descriptor cạn.

## 11. Checklist vận hành

Khi gặp lỗi ghi tệp, hãy xác nhận lần lượt:

- [ ] Đã xác định đúng đường dẫn, mount point và lớp lưu trữ chứa dữ liệu.
- [ ] Đã kiểm tra dung lượng block bằng df -hT.
- [ ] Đã kiểm tra inode bằng df -i.
- [ ] Đã kiểm tra quota block và inode của người dùng, nhóm hoặc dự án.
- [ ] Đã so sánh df với du và hiểu nguyên nhân chênh lệch.
- [ ] Đã kiểm tra tệp đã xóa nhưng còn mở bằng công cụ phù hợp.
- [ ] Đã xem xét snapshot, mount lồng nhau, container và storage backend.
- [ ] Đã xác định tiến trình sở hữu dữ liệu trước khi dọn hoặc restart.
- [ ] Đã kiểm tra lỗi I/O, trạng thái read-only và log hệ thống.
- [ ] Đã thiết lập giám sát block, inode, quota, log và tốc độ tăng dữ liệu.

## 12. Kết luận

Dung lượng filesystem, inode và quota là những giới hạn khác nhau. Một hệ thống có thể còn block nhưng hết inode, còn dung lượng tổng nhưng một người dùng đã vượt quota, hoặc báo đã xóa tệp nhưng các block vẫn được giữ bởi tiến trình đang mở tệp hay snapshot.

Chẩn đoán chính xác cần kết hợp số liệu ở cấp filesystem, quota, cây thư mục, tiến trình và storage backend. Khi hiểu vòng đời của tên tệp, inode, file descriptor và các tham chiếu dữ liệu, người vận hành có thể giải phóng dung lượng an toàn; người phát triển có thể thiết kế ứng dụng xử lý lỗi I/O, quản lý log và dữ liệu tạm đáng tin cậy hơn.
