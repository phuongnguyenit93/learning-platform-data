# Lỗi thiếu dung lượng, mất tệp và thay đổi tệp trong khi sử dụng

## 1. Vì sao thao tác tệp có thể thất bại giữa chừng?

Một thao tác ghi tệp không phải lúc nào cũng là một bước đơn giản từ đầu đến cuối. Dung lượng có thể cạn sau khi chương trình đã ghi một phần dữ liệu; quota của người dùng có thể bị vượt; tệp có thể bị xóa hoặc đổi tên trong lúc đang mở; một tiến trình khác có thể sửa nội dung cùng lúc; máy có thể mất điện trước khi dữ liệu được ghi bền vững.

Ba nhóm vấn đề thường gặp:

- **Thiếu tài nguyên lưu trữ:** không còn block, inode, quota hoặc tài nguyên cần thiết để hoàn thành thao tác.
- **Mất hoặc thay thế tệp:** tên tệp bị xóa, đổi tên, di chuyển, thay thế hoặc đối tượng lưu trữ không còn truy cập được.
- **Thay đổi đồng thời:** một tiến trình khác ghi, truncate, rename hoặc thay thế tệp trong khi chương trình đang đọc/ghi.

Những sự cố này có thể tạo ra dữ liệu một phần, trạng thái không nhất quán hoặc kết quả khác với điều chương trình dự kiến. Việc mở tệp thành công không bảo đảm mọi thao tác tiếp theo sẽ thành công; việc write trả về thành công cũng không luôn đồng nghĩa dữ liệu đã bền vững qua sự cố nguồn điện.

Bài thuộc chương **Hệ thống tệp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho ứng dụng, tiến trình hệ điều hành, runtime, dịch vụ, container và hệ thống lưu trữ; chi tiết lỗi và API phụ thuộc filesystem, hệ điều hành, thiết bị và cấu hình.

Sau bài này, người học có thể:

- Phân biệt hết dung lượng, hết inode và vượt quota.
- Nhận diện lỗi ghi một phần và xử lý short write.
- Phân biệt dữ liệu trong page cache với dữ liệu đã bền vững.
- Thiết kế cập nhật tệp an toàn bằng temporary file và atomic rename khi phù hợp.
- Hiểu khác biệt giữa xóa tên tệp và đóng handle đang mở.
- Phân tích race khi tệp bị sửa, truncate, rename hoặc thay thế trong lúc sử dụng.
- Chọn locking, snapshot, versioning hoặc kiểm tra metadata phù hợp.
- Xử lý lỗi, phục hồi dữ liệu và chẩn đoán sự cố lưu trữ.

## 2. Không gian lưu trữ không chỉ là số byte còn trống

Khi một ứng dụng báo “disk full”, nguyên nhân không nhất thiết là toàn bộ thiết bị đã hết byte. Filesystem và hệ thống lưu trữ quản lý nhiều loại tài nguyên:

- **Data blocks/extents:** vùng lưu nội dung tệp.
- **Inodes hoặc file records:** metadata mô tả tệp, thư mục và quyền sở hữu trên một số filesystem.
- **Quota:** giới hạn dung lượng hoặc số lượng đối tượng theo user, group, project hay tenant.
- **Metadata space:** vùng dành cho journal, cây chỉ mục, allocation metadata hoặc cấu trúc filesystem.
- **Reserved space:** dung lượng được giữ lại cho quản trị hoặc hoạt động hệ thống.
- **Open handles và giới hạn hệ thống:** không phải dung lượng đĩa, nhưng có thể làm thao tác tạo/mở tệp thất bại.

Do đó, dung lượng hiển thị còn trống không chứng minh một thao tác cụ thể chắc chắn thành công. Một user có thể vượt quota dù volume còn nhiều chỗ; một filesystem có thể hết inode dù còn block; một thư mục có thể không tạo được tệp do quyền hoặc giới hạn số file.

## 3. Hết block, hết inode và vượt quota

| Tình trạng | Ý nghĩa | Dấu hiệu thường gặp |
| --- | --- | --- |
| **Block exhaustion** | Không còn vùng dữ liệu phù hợp để cấp phát. | Ghi thêm dữ liệu hoặc tạo tệp lớn thất bại. |
| **Inode exhaustion** | Không còn metadata record để tạo thêm tệp/thư mục trên filesystem dùng inode. | Không tạo được tệp mới dù còn byte trống. |
| **Quota exceeded** | User/group/project vượt giới hạn được cấp. | Một người dùng không ghi được dù người khác vẫn ghi được. |
| **Metadata exhaustion** | Không còn tài nguyên metadata cần thiết. | Rename, tạo thư mục hoặc cập nhật metadata thất bại. |
| **File/handle limit** | Chạm giới hạn số handle hoặc đối tượng mở. | Mở tệp mới thất bại dù dung lượng lưu trữ còn. |

Mã lỗi cụ thể khác nhau theo hệ điều hành và API. Trên hệ thống POSIX, ENOSPC thường biểu thị không còn chỗ trên thiết bị/filesystem; EDQUOT có thể biểu thị vượt quota; EMFILE/ENFILE liên quan giới hạn file descriptor. Trên nền tảng khác, lỗi có thể được biểu diễn bằng mã hoặc exception khác.

### 3.1. Tạo tệp nhỏ vẫn có thể thất bại

Một ứng dụng ghi nhiều tệp nhỏ có thể cạn inode hoặc metadata trước khi dùng hết dung lượng byte. Ví dụ, cache tạo hàng triệu file vài byte có thể gặp lỗi tạo tệp dù báo cáo dung lượng còn trống đáng kể.

Khi chẩn đoán, cần xem cả số lượng file, inode, quota và giới hạn handle, không chỉ xem phần trăm disk usage.

## 4. Ghi tệp không phải lúc nào cũng ghi hết số byte yêu cầu

Một lời gọi write có thể ghi ít byte hơn số byte được yêu cầu. Hiện tượng này gọi là **short write**. Nó có thể xảy ra do signal, giới hạn API, filesystem, thiết bị, socket hoặc điều kiện tài nguyên.

Ví dụ, chương trình muốn ghi 10.000 byte nhưng API chỉ báo đã ghi 4.096 byte. Phần còn lại chưa được ghi; chương trình phải tiếp tục từ offset phù hợp hoặc xử lý lỗi.

~~~text
offset = 0
while offset < buffer.length:
    n = write(handle, buffer[offset:])

    nếu n là lỗi:
        xử lý lỗi
        dừng hoặc retry theo loại lỗi

    nếu n == 0:
        xử lý tình huống không tiến triển

    offset += n
~~~

Đây là mã giả. API thực tế có thể trả số byte, trạng thái, exception hoặc yêu cầu xử lý riêng cho interrupted operation.

### 4.1. Không được giả định một write luôn hoàn tất

Nếu chương trình chỉ gọi write một lần rồi đánh dấu tệp hoàn chỉnh, dữ liệu có thể bị thiếu mà không được phát hiện. Cần kiểm tra số byte thực tế, xử lý lỗi và chỉ công bố tệp hoàn chỉnh sau khi toàn bộ nội dung đã được ghi theo hợp đồng.

### 4.2. Ghi một phần trước khi lỗi

Khi hết dung lượng giữa chừng, một phần nội dung có thể đã được ghi. Tệp đích có thể tồn tại nhưng bị cắt cụt hoặc chứa nội dung không đầy đủ. Không nên coi việc tệp tồn tại là bằng chứng dữ liệu hợp lệ.

## 5. Lỗi có thể xuất hiện ở write, flush hoặc close

Đường đi dữ liệu thường có nhiều tầng:

1. Ứng dụng gửi dữ liệu tới thư viện/runtime.
2. Dữ liệu có thể được giữ trong buffer của ứng dụng hoặc thư viện.
3. Hệ điều hành nhận dữ liệu và có thể giữ trong page cache.
4. Filesystem phân bổ block/metadata và lập lịch ghi.
5. Thiết bị lưu trữ thực hiện ghi theo cơ chế riêng.

Vì buffering và delayed allocation, lỗi thiếu dung lượng hoặc lỗi thiết bị có thể chỉ được báo ở một thao tác flush, fsync hoặc close sau đó, tùy API/filesystem.

~~~mermaid
flowchart TD
    A["Ứng dụng"]
    B["Buffer của thư viện/runtime"]
    C["Kernel / page cache"]
    D["Filesystem / metadata"]
    E["Thiết bị lưu trữ"]
    A --> B --> C --> D --> E
    E -.->|"lỗi ghi có thể được báo muộn"| C
~~~

Không nên bỏ qua lỗi khi flush hoặc close nếu dữ liệu cần được lưu đầy đủ. Một số API báo lỗi ở write; một số lỗi chỉ xuất hiện khi buffer được đẩy xuống tầng thấp hơn.

## 6. Flush, fsync và durability

Các từ flush và sync được dùng cho nhiều lớp khác nhau:

- **Flush buffer ứng dụng:** đẩy dữ liệu khỏi buffer do thư viện/runtime quản lý xuống API hệ điều hành.
- **fsync hoặc API tương đương:** yêu cầu hệ điều hành đồng bộ dữ liệu và metadata cần thiết của tệp xuống tầng lưu trữ theo hợp đồng nền tảng.
- **Directory sync:** trên một số hệ thống, cần đồng bộ thư mục để tăng độ bền vững của thao tác tạo, rename hoặc xóa tên tệp.
- **Device cache flush/barrier:** có thể cần để bảo đảm thiết bị hoàn tất ghi qua cache nội bộ theo khả năng và semantics của phần cứng.

Flush buffer ứng dụng không tự bảo đảm dữ liệu đã xuống thiết bị. Ngược lại, fsync không nhất thiết bảo đảm mọi metadata của thư mục hoặc mọi tầng cache phần cứng đều đã bền vững nếu thiếu bước/phần cứng hỗ trợ cần thiết.

**Durability** là khả năng dữ liệu vẫn tồn tại sau khi tiến trình, hệ điều hành hoặc nguồn điện gặp sự cố, theo mức bảo đảm của toàn bộ stack lưu trữ. Cần xác định rõ mức durability mà ứng dụng yêu cầu.

### 6.1. Write thành công chưa đồng nghĩa durable

Write có thể chỉ có nghĩa kernel đã chấp nhận dữ liệu. Nếu máy mất điện trước khi dữ liệu được ghi bền vững, phần cập nhật có thể mất. Với dữ liệu quan trọng, cần dùng API đồng bộ phù hợp và kiểm tra lỗi ở mọi bước.

### 6.2. fsync không phải lời hứa tuyệt đối cho mọi thiết bị

Mức bảo đảm còn phụ thuộc filesystem, mount option, driver, thiết bị, controller và cache có được bảo vệ nguồn hay không. Với hệ thống phân tán hoặc network filesystem, semantics còn phụ thuộc giao thức và server. Ứng dụng cần hiểu hợp đồng lưu trữ cụ thể thay vì xem một lời gọi sync là bảo đảm phổ quát.

## 7. Cập nhật tệp an toàn bằng temporary file

Nếu ghi trực tiếp vào tệp cấu hình hoặc dữ liệu quan trọng, người đọc có thể thấy nội dung mới chỉ được ghi một phần khi tiến trình gặp lỗi. Một mẫu phổ biến là ghi vào tệp tạm rồi thay thế tệp đích sau khi nội dung đã hoàn chỉnh.

Quy trình khái quát:

1. Tạo temporary file trong cùng filesystem/volume với tệp đích.
2. Ghi toàn bộ nội dung mới, xử lý short write.
3. Flush buffer và đồng bộ dữ liệu theo yêu cầu durability.
4. Đóng hoặc hoàn tất handle theo API.
5. Rename/replace temporary file thành tên đích bằng thao tác thay thế nguyên tử nếu nền tảng hỗ trợ.
6. Đồng bộ thư mục nếu cần bảo đảm durability của thay đổi tên.

~~~mermaid
flowchart TD
    A["Tạo temporary file"]
    B["Ghi toàn bộ nội dung"]
    C["Flush / sync dữ liệu"]
    D{"Ghi hoàn tất?"}
    E["Giữ tệp đích cũ"]
    F["Atomic rename / replace"]
    G["Đồng bộ metadata thư mục nếu cần"]
    H["Cập nhật hoàn tất"]
    A --> B --> C --> D
    D -->|"Không"| E
    D -->|"Có"| F --> G --> H
~~~

Nếu ghi thất bại trước bước replace, tệp đích cũ có thể vẫn còn nguyên. Temporary file cần được dọn dẹp theo chính sách, nhưng cleanup cũng phải xử lý trường hợp tiến trình bị crash.

### 7.1. Vì sao temporary file nên ở cùng filesystem?

Rename thường chỉ có thể nguyên tử trong cùng filesystem/volume theo semantics của nền tảng. Nếu tệp tạm ở filesystem khác, thao tác move có thể trở thành copy rồi delete, không còn là thay thế nguyên tử. Khi cần atomic replace, hãy tạo temporary file trong cùng thư mục hoặc ít nhất cùng filesystem với đích.

### 7.2. Atomic visibility và durability là hai thuộc tính khác nhau

Atomic rename giúp người đọc nhìn thấy tên đích trỏ tới phiên bản cũ hoặc phiên bản mới theo semantics hệ thống, thay vì nhìn thấy quá trình copy dở dang. Nhưng atomic visibility không tự đảm bảo nội dung và thay đổi thư mục đã bền vững qua mất điện. Durability có thể cần sync dữ liệu trước và sync thư mục sau rename.

## 8. Xóa tên tệp và handle đang mở

Một tệp có thể được mở bởi tiến trình rồi tên của nó bị xóa hoặc đổi tên. Kết quả phụ thuộc hệ điều hành và filesystem.

Trên nhiều hệ thống POSIX, unlink xóa một tên directory entry. Nếu vẫn còn file descriptor đang mở hoặc hard link khác, đối tượng và dữ liệu có thể tiếp tục tồn tại cho tới khi các tham chiếu cuối cùng được đóng/xóa. Tiến trình đang giữ descriptor có thể tiếp tục đọc/ghi đối tượng đã mở dù tên ban đầu không còn.

Trên Windows, việc xóa hoặc thay thế tệp có thể bị hạn chế bởi sharing mode và handle đang mở. Kết quả phụ thuộc cách mở handle và cờ chia sẻ/xóa; thao tác xóa có thể thất bại hoặc được trì hoãn theo semantics hệ thống.

### 8.1. Path và handle là hai thứ khác nhau

Path là tên được phân giải tại một thời điểm. Handle/file descriptor đại diện cho đối tượng đã mở. Nếu tên bị thay thế sau khi mở, handle hiện có thường tiếp tục gắn với đối tượng cũ, trong khi một lần open mới bằng cùng path có thể nhận đối tượng mới.

Vì vậy, hai luồng cùng dùng chuỗi /data/current.db nhưng mở ở hai thời điểm khác nhau có thể đang làm việc trên hai đối tượng khác nhau nếu tệp đã được replace giữa hai lần mở.

## 9. Tệp bị xóa hoặc rename khi đang sử dụng

Các tình huống có thể xảy ra:

- Một tiến trình xóa tên tệp trong khi tiến trình khác đang mở.
- Một tiến trình rename tệp sang tên khác.
- Một tiến trình tạo tệp mới cùng tên sau khi tên cũ bị xóa.
- Một tiến trình thay thế tệp bằng rename/replace.
- Thư mục cha bị rename hoặc mount thay đổi.

Không nên suy luận trạng thái của handle từ việc path còn tồn tại hay không. Nếu cần biết mình đang làm việc với phiên bản nào, hãy lưu metadata nhận dạng hoặc version trong nội dung/handle theo khả năng nền tảng.

### 9.1. Mất tên không nhất thiết mất dữ liệu ngay

Trên hệ thống hỗ trợ unlink khi đang mở, dữ liệu có thể vẫn được truy cập qua descriptor. Nhưng sau khi handle cuối cùng đóng, dữ liệu có thể được thu hồi và không thể mở lại bằng tên cũ. Ứng dụng không nên dựa vào hành vi này như cơ chế lưu trữ lâu dài.

### 9.2. Rename và replace có thể thay đổi đối tượng đang được mở

Nếu writer tạo file mới rồi rename lên tên đích, reader đang giữ handle cũ có thể tiếp tục đọc phiên bản cũ; reader mở sau replace có thể nhận phiên bản mới. Đây có thể là hành vi mong muốn cho cấu hình immutable theo phiên bản, nhưng cần hiểu rõ khi ứng dụng cần cập nhật nóng.

## 10. Tệp bị truncate hoặc ghi đè trong lúc đọc

Một tiến trình có thể truncate tệp về độ dài 0 hoặc ghi đè nội dung trong khi tiến trình khác đang đọc. Reader có thể:

- Đọc phần đầu trước khi truncate rồi gặp EOF sớm.
- Đọc dữ liệu thuộc phiên bản cũ ở một phần và phiên bản mới ở phần khác.
- Nhìn thấy kích thước thay đổi giữa hai lần stat.
- Nhận lỗi I/O nếu filesystem hoặc thiết bị gặp sự cố.

Không có bảo đảm chung rằng một chuỗi nhiều lần read sẽ tạo thành snapshot nhất quán nếu writer có thể thay đổi tệp đồng thời.

### 10.1. EOF sớm không luôn có nghĩa tệp ban đầu đã kết thúc

Nếu tệp bị truncate sau khi reader mở, lần read tiếp theo có thể trả EOF ở vị trí sớm hơn kích thước mà reader đã quan sát trước đó. Nếu ứng dụng cần toàn bộ nội dung của một phiên bản, cần cơ chế snapshot, lock hoặc version validation.

## 11. Ghi đè tại chỗ và đọc nội dung pha trộn

Giả sử writer cập nhật một tệp lớn trực tiếp từ đầu tới cuối trong khi reader đọc. Reader có thể nhận phần đầu từ phiên bản mới và phần cuối từ phiên bản cũ, hoặc ngược lại, tùy thời điểm và buffering. Kết quả đó không nhất thiết tương ứng với bất kỳ phiên bản hoàn chỉnh nào.

Đối với định dạng có header, index hoặc checksum, dữ liệu pha trộn có thể khiến parser đọc sai kích thước, offset hoặc cấu trúc.

Một giải pháp là dùng immutable version: writer tạo file mới hoàn chỉnh rồi thay tên đích. Một giải pháp khác là dùng lock/snapshot hoặc lưu dữ liệu theo transaction có version.

## 12. File locking: advisory và mandatory

Locking có thể phối hợp nhiều tiến trình truy cập cùng tệp:

- **Advisory lock:** các tiến trình phải tự nguyện tuân thủ giao thức khóa. Tiến trình bỏ qua lock vẫn có thể đọc/ghi nếu quyền hệ thống cho phép.
- **Mandatory lock:** hệ thống có thể cưỡng chế một số truy cập bị chặn khi lock tồn tại, nếu filesystem/OS hỗ trợ và cấu hình áp dụng.

Semantics của file lock rất khác giữa nền tảng. Có loại khóa theo file descriptor, theo process, theo open-file description hoặc theo vùng byte. Có khóa chia sẻ/độc quyền, khóa blocking/non-blocking và quy tắc tự nhả khi handle/process kết thúc.

### 12.1. Locking chỉ hiệu quả khi mọi bên cùng tuân thủ

Nếu một tiến trình dùng advisory lock nhưng tiến trình khác ghi trực tiếp không lấy lock, dữ liệu vẫn có thể bị thay đổi giữa lúc đọc. Vì vậy, file locking chỉ bảo vệ được giao thức có sự tham gia của tất cả writer/reader liên quan.

### 12.2. Khóa toàn tệp và khóa theo vùng

Khóa toàn tệp đơn giản hơn nhưng có thể giảm concurrency. Khóa theo vùng byte cho phép nhiều tiến trình làm việc trên vùng độc lập, nhưng cần quản lý offset, overlap, thứ tự và deadlock phức tạp hơn.

## 13. Snapshot và immutable file

Nếu reader cần một phiên bản nhất quán trong suốt thời gian xử lý, có thể dùng snapshot hoặc immutable file:

- Writer ghi phiên bản mới vào tên riêng.
- Writer hoàn tất dữ liệu và metadata.
- Writer công bố version mới qua rename hoặc manifest/pointer.
- Reader mở một phiên bản cụ thể và tiếp tục dùng handle đó.
- Phiên bản cũ chỉ được dọn khi không còn reader cần nó.

~~~text
data-v17.bin  <- reader A đang sử dụng
data-v18.tmp  <- writer đang tạo

writer hoàn tất và công bố:
data-v18.bin  <- phiên bản mới
current       -> data-v18.bin

reader A vẫn dùng handle của v17
reader B mở current và dùng v18
~~~

Mô hình này giảm nhu cầu ghi đè tại chỗ. Nó thường hữu ích cho cấu hình, index, asset và dữ liệu cần cập nhật nóng. Cần có chính sách dọn phiên bản cũ, xử lý crash giữa các bước và bảo đảm manifest không trỏ tới file chưa hoàn chỉnh.

## 14. Versioning và kiểm tra thay đổi

Nếu không thể khóa trong toàn bộ thời gian xử lý, ứng dụng có thể dùng version number, generation, ETag, checksum hoặc metadata khác để phát hiện nội dung đã thay đổi.

Mẫu optimistic validation:

1. Đọc version hoặc metadata ban đầu.
2. Đọc/xử lý nội dung.
3. Kiểm tra version/metadata lần nữa.
4. Nếu thay đổi, bỏ kết quả và thử lại hoặc báo conflict.

Tuy nhiên, so sánh kích thước và modification time không luôn phát hiện mọi thay đổi: độ phân giải timestamp có thể thấp, metadata có thể được giữ nguyên hoặc thay đổi có thể xảy ra giữa bước kiểm tra. Checksum nội dung mạnh hơn nhưng tốn I/O/CPU; version token do writer quản lý có thể hiệu quả hơn nếu giao thức được tuân thủ.

### 14.1. Compare-and-swap ở cấp file

Một hệ thống có thể dùng version hiện tại làm điều kiện cập nhật: chỉ công bố phiên bản mới nếu version vẫn là giá trị mà writer đã đọc. Nếu có writer khác cập nhật trước, thao tác thất bại với conflict thay vì ghi đè mất dữ liệu.

Filesystem thông thường không phải lúc nào cũng cung cấp compare-and-swap cho nội dung tệp. Ứng dụng có thể cần lock, atomic rename có điều kiện, database, manifest được đồng bộ hoặc dịch vụ lưu trữ hỗ trợ conditional write.

## 15. File watcher và sự kiện thay đổi

Một số nền tảng cung cấp file watcher để thông báo khi tệp hoặc thư mục thay đổi. Watcher hữu ích cho reload cấu hình, build system và đồng bộ dữ liệu, nhưng không nên xem mỗi event là bản ghi đầy đủ của mọi thay đổi.

Watcher có thể:

- Gộp nhiều thay đổi thành một event.
- Báo rename thành một hoặc nhiều sự kiện.
- Bỏ lỡ event khi queue tràn hoặc watcher bị gián đoạn.
- Báo thay đổi thư mục mà không mô tả đầy đủ nội dung.
- Hoạt động khác nhau giữa local filesystem và network filesystem.

### 15.1. Event là tín hiệu để kiểm tra lại

Một cách thiết kế vững chắc:

1. Nhận event.
2. Debounce/coalesce nếu nhiều event gần nhau.
3. Đọc lại metadata và nội dung từ filesystem.
4. Xác thực phiên bản/checksum.
5. Cập nhật trạng thái ứng dụng một cách nguyên tử.
6. Định kỳ rescan nếu watcher báo overflow hoặc mất đồng bộ.

Không nên dựa vào event để tái dựng toàn bộ lịch sử thay đổi nếu API không cam kết điều đó.

## 16. Memory-mapped file và thay đổi đồng thời

Memory-mapped file ánh xạ nội dung tệp vào không gian địa chỉ tiến trình. Việc đọc/ghi qua mapping có thể thuận tiện và hiệu quả, nhưng không tự tạo snapshot hoặc synchronization với tiến trình khác.

Nếu một tiến trình truncate tệp trong khi tiến trình khác đang truy cập vùng mapping, hành vi có thể khác theo hệ điều hành và filesystem; trên một số hệ thống, truy cập vùng đã bị loại bỏ có thể gây signal hoặc exception. Nếu writer sửa nội dung, reader có thể thấy dữ liệu thay đổi theo quy tắc mapping/cache.

### 16.1. Đồng bộ mapping

API như msync hoặc cơ chế tương đương có thể yêu cầu đồng bộ thay đổi của mapping với backing file theo semantics nền tảng. Điều này không thay thế lock/versioning giữa các tiến trình. Nếu nhiều bên ghi cùng vùng, vẫn cần giao thức tránh ghi đè và bảo vệ invariant.

Không được giả định mọi lần ghi qua mapping đã durable ngay lập tức. Cần xét page cache, flush API, filesystem và thiết bị.

## 17. Network filesystem và lưu trữ từ xa

Với NFS, SMB, object gateway hoặc filesystem phân tán, thao tác tệp đi qua mạng hoặc server. Các yếu tố bổ sung:

- Network partition hoặc timeout.
- Server restart hoặc failover.
- Cache metadata/content ở client.
- Consistency model và lease.
- Lock lease hết hạn hoặc mất kết nối.
- Retry sau khi server đã thực hiện thao tác nhưng response bị mất.

Một lời gọi ghi timeout không cho biết chắc server đã ghi hay chưa. Retry có thể tạo nội dung lặp hoặc ghi đè nếu operation không idempotent. Cần dùng operation ID, version, conditional write hoặc giao thức lưu trữ có semantics phù hợp.

### 17.1. Lock từ xa có thể mất hiệu lực

Một distributed lock dựa trên lease có thể hết hạn khi client bị pause hoặc mất mạng. Client cũ có thể tiếp tục ghi sau khi lease đã được cấp cho client mới. Hệ thống cần fencing token hoặc version tăng đơn điệu để storage từ chối thao tác từ owner cũ nếu yêu cầu nhất quán cao.

Không nên xem việc “đã lấy được distributed lock” là đủ nếu thao tác lưu trữ không kiểm tra quyền sở hữu hiện tại theo giao thức.

## 18. Crash consistency và nhật ký

Khi tiến trình hoặc máy bị crash giữa lúc cập nhật, filesystem có thể cần phục hồi metadata. Journal hoặc copy-on-write có thể giúp duy trì cấu trúc filesystem, nhưng không tự bảo đảm logic ứng dụng luôn ở trạng thái hoàn chỉnh.

Ví dụ, ứng dụng cập nhật hai tệp A và B:

1. Ghi phiên bản mới của A.
2. Crash trước khi ghi B.
3. Sau restart, A mới nhưng B cũ.

Filesystem có thể vẫn mount bình thường; tuy nhiên invariant giữa A và B của ứng dụng đã bị phá vỡ. Cần transaction, manifest/version hoặc giao thức commit để cập nhật nhiều tệp nhất quán.

### 18.1. Manifest hoặc commit marker

Một cách là ghi tất cả dữ liệu vào phiên bản mới, sync theo yêu cầu, rồi cập nhật một manifest nhỏ để công bố phiên bản. Reader chỉ dùng phiên bản được manifest xác nhận. Nếu crash trước commit marker, dữ liệu mới chưa được xem là active và có thể dọn sau.

Thiết kế phải bảo đảm manifest không được công bố trước khi các file mà nó tham chiếu đã hoàn tất theo mức durability cần thiết.

## 19. Phục hồi sau lỗi thiếu dung lượng

Khi write gặp ENOSPC, quota exceeded hoặc lỗi tương tự:

1. Dừng ghi phần mới nếu không thể tiến triển.
2. Ghi nhận số byte đã ghi và trạng thái file.
3. Không công bố tệp tạm như phiên bản hoàn chỉnh.
4. Đóng/flush handle theo khả năng và xử lý lỗi phát sinh.
5. Giữ hoặc xóa partial file theo chính sách rõ ràng.
6. Giải phóng cache/temp data không cần thiết nếu an toàn.
7. Kiểm tra block, inode, quota, metadata và giới hạn handle.
8. Chỉ retry khi nguyên nhân có khả năng đã được giải quyết.

Không nên xóa dữ liệu người dùng tùy tiện để lấy chỗ trống. Nếu cần dọn cache hoặc tệp tạm, phải xác minh ownership và lifetime để tránh xóa tệp đang được sử dụng.

### 19.1. Không retry vô hạn

Nếu filesystem vẫn đầy, retry liên tục chỉ tiêu tốn CPU và tạo log. Có thể dùng backoff, giới hạn số lần và trạng thái lỗi rõ ràng. Với quota, cần chờ thay đổi quota hoặc chuyển sang vùng lưu trữ được phép; tăng thời gian chờ không tự giải quyết giới hạn.

## 20. Thiết kế thao tác ghi có khả năng phục hồi

Một quy trình cập nhật tệp quan trọng nên xác định:

- Tệp đích cũ có cần giữ lại cho tới khi phiên bản mới hoàn tất không?
- Temporary file đặt ở đâu và ai sở hữu?
- Short write và lỗi sync được xử lý thế nào?
- Khi crash, cách nhận diện và dọn tệp tạm ra sao?
- Replace có nguyên tử trong filesystem đó không?
- Có cần sync thư mục hoặc manifest không?
- Reader đang mở phiên bản cũ sẽ tiếp tục ra sao?
- Có nhiều writer cùng cập nhật không; ai thắng khi conflict?
- Có checksum/version để xác minh nội dung không?

~~~text
write_new_version():
    temp = create_temp_in_target_filesystem()
    try:
        write_all(temp, content)
        flush_application_buffers(temp)
        sync_file_if_required(temp)
        close_or_finalize(temp)
        atomic_replace_if_supported(temp, destination)
        sync_parent_directory_if_required(destination)
    on_error:
        preserve_old_destination()
        cleanup_temp_if_safe()
        report_failure()
~~~

Đây là khung logic, không phải mã portable có thể gọi giống nhau trên mọi OS. Phải kiểm tra semantics của API replace, file sharing, sync và directory handle trên nền tảng triển khai.

## 21. Chẩn đoán lỗi tệp

Khi tệp bị thiếu, ghi dở hoặc thay đổi ngoài dự kiến, cần thu thập:

| Thông tin | Câu hỏi cần trả lời |
| --- | --- |
| Path và namespace | Đang truy cập đúng volume, mount hoặc container không? |
| File identity/handle | Các tiến trình đang dùng cùng đối tượng hay hai phiên bản khác nhau? |
| File size và offset | Bao nhiêu byte đã ghi/đọc? Có truncate hoặc short write không? |
| Error code | ENOSPC, quota, permission, I/O error hay handle limit? |
| Free blocks/inodes/quota | Tài nguyên nào thực sự cạn? |
| Open handles | Có tiến trình nào đang giữ tệp hoặc ngăn replace/delete không? |
| Timestamps/version/checksum | Nội dung đã thay đổi giữa các lần đọc không? |
| Lock owner/wait | Có writer khác hoặc lock bị giữ lâu không? |
| Flush/sync result | Dữ liệu đã được đồng bộ theo hợp đồng chưa? |
| Filesystem/device health | Có lỗi thiết bị, network hoặc filesystem không? |

### 21.1. Triệu chứng và hướng điều tra

- **Ghi tệp nhỏ thất bại dù còn byte trống:** kiểm tra inode, quota file count và metadata.
- **Write thành công nhưng close/flush báo lỗi:** kiểm tra delayed allocation, page cache và lỗi thiết bị.
- **Tệp đích có kích thước nhỏ hơn dự kiến:** kiểm tra short write, truncate, lỗi giữa chừng và cleanup.
- **Một tiến trình đọc phiên bản cũ:** kiểm tra handle đã mở trước atomic replace.
- **Reader nhận nội dung pha trộn:** kiểm tra writer ghi đè tại chỗ và thiếu snapshot/lock.
- **Xóa tệp báo đang được sử dụng:** kiểm tra handle và sharing mode trên nền tảng.
- **Watcher không báo đủ thay đổi:** kiểm tra queue overflow, network filesystem và rescan.
- **Dữ liệu mất sau crash:** kiểm tra sync ordering, directory durability và commit protocol.
- **Retry tạo dữ liệu trùng:** kiểm tra timeout không rõ kết quả và thiếu idempotency/version check.

## 22. Những nhầm lẫn thường gặp

**“Disk còn trống thì chắc chắn tạo được tệp.”** Không. Có thể hết inode, quota, metadata hoặc handle.

**“Write một lần luôn ghi đủ buffer.”** Không. API có thể short write hoặc báo lỗi sau khi đã ghi một phần.

**“Write trả về thành công nghĩa là dữ liệu đã bền vững.”** Không. Dữ liệu có thể còn trong buffer hoặc page cache.

**“Close không thể báo lỗi vì dữ liệu đã write.”** Không. Một số lỗi ghi trễ có thể chỉ được báo khi flush/close hoặc sync.

**“Tệp bị unlink thì mọi handle lập tức mất hiệu lực.”** Không. Trên nhiều hệ thống POSIX, descriptor đang mở vẫn có thể tham chiếu đối tượng; Windows có semantics chia sẻ/xóa khác.

**“Rename nguyên tử nghĩa là dữ liệu chắc chắn sống sót sau mất điện.”** Không. Atomic visibility và durability là hai thuộc tính riêng.

**“Reader mở một lần thì luôn thấy nội dung không đổi.”** Không. Writer có thể truncate hoặc sửa nội dung của đối tượng đang mở.

**“File watcher là nhật ký đầy đủ mọi thay đổi.”** Không. Event có thể bị gộp, bỏ lỡ hoặc báo không đầy đủ.

**“File lock bảo vệ cả những tiến trình không dùng lock.”** Không. Advisory lock cần mọi bên tuân thủ.

**“Timeout ghi tệp trên network filesystem nghĩa là server chưa ghi.”** Không. Server có thể đã thực hiện thao tác nhưng response bị mất.

## 23. Tình huống tự kiểm tra

**Tình huống A — Hết inode.** Filesystem còn nhiều GB trống nhưng không tạo được file mới. Cần kiểm tra gì? **Inode, quota số lượng file và metadata**, không chỉ dung lượng byte.

**Tình huống B — Short write.** Ứng dụng yêu cầu ghi 8 KB nhưng API báo đã ghi 3 KB. Có thể đánh dấu tệp hoàn chỉnh không? **Không.** Phải tiếp tục ghi phần còn lại hoặc xử lý lỗi và giữ trạng thái partial.

**Tình huống C — Lỗi khi close.** Write không báo lỗi nhưng flush/close thất bại. Có thể báo lưu thành công không? **Không.** Cần xử lý lỗi ghi trễ và xác minh mức durability yêu cầu.

**Tình huống D — Atomic replace.** Writer tạo temp file rồi rename lên tên đích. Reader đang giữ handle cũ có nhất thiết chuyển sang nội dung mới không? **Không.** Handle cũ thường tiếp tục tham chiếu đối tượng cũ; lần open mới có thể nhận phiên bản mới.

**Tình huống E — Unlink.** Một tiến trình POSIX đã mở tệp; tiến trình khác unlink tên tệp. Dữ liệu có thể vẫn đọc qua descriptor không? **Có**, trong khi descriptor còn giữ đối tượng theo semantics hệ thống.

**Tình huống F — Concurrent truncate.** Reader đã stat tệp là 10 MB; writer truncate còn 1 MB. Reader có thể gặp EOF sớm không? **Có.** Metadata đã quan sát trước đó không tạo snapshot nội dung.

**Tình huống G — Atomic và durable.** Rename thay thế thành công nhưng máy mất điện ngay sau đó. Có thể mặc định tên mới và nội dung mới chắc chắn bền vững không? **Không.** Cần xét sync dữ liệu và thư mục theo filesystem/device.

**Tình huống H — Advisory lock.** Process A lấy advisory lock, process B bỏ qua và ghi trực tiếp. Dữ liệu có được bảo vệ không? **Không.** Advisory lock chỉ phối hợp các bên tuân thủ giao thức.

**Tình huống I — Network timeout.** Client ghi lên server nhưng timeout trước khi nhận response. Có thể kết luận server chưa ghi không? **Không.** Cần operation ID, version hoặc conditional/idempotent write để xác định kết quả.

**Tình huống J — File watcher.** Ứng dụng chỉ reload cấu hình khi nhận event. Queue watcher bị overflow. Cần làm gì? **Rescan filesystem và xác minh version/nội dung**, không giả định event stream vẫn đầy đủ.

## 24. Ghi nhớ

Lỗi lưu trữ có thể đến từ hết block, inode, quota, metadata hoặc giới hạn handle. Write có thể chỉ ghi một phần; lỗi có thể xuất hiện muộn ở flush, close hoặc sync. Vì vậy, phải kiểm tra số byte thực tế, xử lý lỗi ở mọi tầng và phân biệt dữ liệu đã được kernel chấp nhận với dữ liệu đã durable.

Tên path và handle đang mở có lifetime khác nhau. Tệp có thể bị unlink, rename, replace, truncate hoặc ghi đè trong lúc một tiến trình sử dụng. Nếu cần phiên bản nhất quán, hãy dùng lock có giao thức, snapshot, immutable version hoặc kiểm tra version/checksum. Với cập nhật quan trọng, temporary file cùng filesystem, sync theo yêu cầu rồi atomic replace có thể giữ tệp cũ khi ghi mới thất bại; atomic visibility vẫn cần được phân biệt với durability. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
