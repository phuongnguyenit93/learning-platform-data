# Nhiều đơn vị cùng truy cập tệp và giới hạn của khóa tệp

Một tệp có thể được nhiều luồng, tiến trình hoặc dịch vụ đọc và ghi cùng lúc. Nếu các bên không phối hợp, một bên có thể đọc dữ liệu đang được cập nhật, hai bên có thể ghi đè thay đổi của nhau, hoặc một lần kiểm tra trạng thái có thể trở nên lỗi thời trước khi thao tác tiếp theo diễn ra. Những vấn đề này giống tranh chấp dữ liệu trong bộ nhớ, nhưng có thêm các yếu tố như file handle, vị trí đọc/ghi, cache của hệ thống tệp, quyền truy cập và độ bền dữ liệu.

**Khóa tệp (file lock)** là một cơ chế phối hợp để các bên cùng tuân theo quy tắc truy cập. Khóa có thể bảo vệ toàn bộ tệp hoặc một vùng byte; có thể cho phép nhiều reader hoặc chỉ một writer; và có thể do hệ điều hành hay thư viện quản lý. Tuy nhiên, khóa chỉ có hiệu lực trong phạm vi mà nền tảng định nghĩa và thường chỉ phối hợp được với những bên cũng tuân thủ giao thức khóa.

Bài học thuộc chương **Hệ thống tệp** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ áp dụng cho nhiều luồng trong một tiến trình, nhiều tiến trình trên cùng máy và các dịch vụ cùng truy cập dữ liệu qua filesystem; hành vi cụ thể phụ thuộc hệ điều hành, filesystem, giao thức mạng và API.

## 1. Nhiều bên cùng truy cập một tệp

Một tệp có thể được mở bởi nhiều đơn vị thực thi:

- Nhiều luồng trong cùng tiến trình cùng dùng một file handle.
- Nhiều luồng mở các handle riêng tới cùng một đường dẫn.
- Nhiều tiến trình độc lập cùng mở một tệp.
- Một tiến trình ghi trong khi tiến trình khác đọc.
- Nhiều worker hoặc dịch vụ trên các máy khác nhau cùng truy cập filesystem mạng.

Các bên có thể cùng đọc mà không gây xung đột nội dung nếu dữ liệu ổn định. Nhưng khi có ghi, các vấn đề xuất hiện:

- Hai writer cập nhật cùng một vùng và ghi đè thay đổi.
- Reader nhìn thấy một phần nội dung cũ và một phần nội dung mới.
- Một writer truncate tệp trong khi reader đang đọc.
- Hai bên cùng thay đổi file offset nếu dùng chung open handle có vị trí đọc/ghi.
- Một bên kiểm tra tệp rồi bên khác thay thế hoặc xóa tệp trước khi thao tác tiếp.
- Một tiến trình thấy dữ liệu trong cache trước khi dữ liệu được flush hoặc đồng bộ theo yêu cầu.

## 2. File handle, file descriptor và đối tượng tệp

Để hiểu khóa tệp, cần phân biệt đường dẫn, handle và đối tượng mà filesystem quản lý.

- **Path:** tên dùng để tìm tệp trong namespace của filesystem, ví dụ `/data/orders.bin`.
- **File handle/file descriptor:** tham chiếu do hệ điều hành cấp khi mở tệp; chương trình dùng nó để đọc, ghi, khóa hoặc truy vấn trạng thái.
- **Open file description/open instance:** trạng thái gắn với một lần mở, có thể bao gồm file offset và cờ trạng thái.
- **File object/inode hoặc đối tượng tương đương:** đối tượng filesystem đại diện cho tệp và metadata của nó.

Hai đường dẫn khác nhau có thể trỏ tới cùng một đối tượng tệp qua hard link hoặc cơ chế tương tự. Ngược lại, một đường dẫn có thể được thay thế bằng một đối tượng tệp mới sau thao tác rename/replace.

### 2.1. File offset có thể được chia sẻ

Nếu nhiều luồng dùng chung một open handle, chúng có thể cùng tác động lên vị trí đọc/ghi hiện tại tùy API. Một luồng đọc có thể làm thay đổi offset mà luồng kia đang dựa vào.

Ví dụ:

```text
File có nội dung: ABCDEFGHIJ
Offset ban đầu: 0

Luồng A đọc 3 byte -> nhận ABC, offset thành 3
Luồng B đọc 3 byte -> có thể nhận DEF, offset thành 6
```

Nếu mỗi luồng mong muốn đọc từ offset riêng, dùng positional I/O hoặc handle độc lập có ngữ nghĩa phù hợp có thể tránh chia sẻ file offset. Tuy vậy, handle riêng không ngăn hai writer sửa cùng vùng nội dung.

### 2.2. Handle riêng không có nghĩa nội dung riêng

Hai tiến trình mở cùng một file object thường vẫn truy cập cùng nội dung lưu trữ. Mở hai handle không tạo hai bản sao độc lập. Nếu một bên ghi, bên kia có thể nhìn thấy cập nhật theo quy tắc cache/visibility của filesystem và API.

## 3. Những lỗi khi truy cập tệp đồng thời

### 3.1. Lost update

Hai writer cùng đọc một giá trị, sửa riêng rồi ghi lại:

```text
Nội dung ban đầu: counter = 10

Writer A đọc 10
Writer B đọc 10
Writer A ghi 11
Writer B ghi 11

Kết quả: 11
Mong đợi nếu cả hai lần tăng được áp dụng: 12
```

Đây là lost update. Mỗi lần đọc/ghi riêng lẻ có thể thành công, nhưng chuỗi read-modify-write không được bảo vệ như một đơn vị.

### 3.2. Đọc dữ liệu đang cập nhật

Writer có thể cập nhật một cấu trúc nhiều phần:

```text
Header: version = 8
Body:   dữ liệu phiên bản 8
Footer: checksum của phiên bản 8
```

Nếu reader đọc giữa lúc writer đang ghi, nó có thể lấy header mới nhưng body cũ, hoặc body mới nhưng checksum chưa cập nhật. Snapshot đó không hợp lệ dù từng thao tác I/O đều trả thành công.

### 3.3. Truncate hoặc thay thế trong lúc đang dùng

Một tiến trình có thể mở tệp, trong khi tiến trình khác truncate hoặc thay thế nội dung. Reader có thể gặp EOF sớm hơn dự kiến hoặc tiếp tục đọc đối tượng tệp cũ tùy cách thay thế và nền tảng.

### 3.4. Check-then-act

Chương trình kiểm tra tệp tồn tại, quyền truy cập hoặc kích thước; nhưng trước khi mở hoặc ghi, một bên khác có thể thay đổi tệp. Đây là một dạng TOCTOU (time-of-check to time-of-use).

## 4. File locking là gì?

File lock là cơ chế đồng bộ để nhiều bên phối hợp truy cập một tệp hoặc một vùng của tệp. Các loại thường gặp:

- **Shared/read lock:** cho phép nhiều bên cùng giữ khóa đọc; writer cần quyền độc quyền.
- **Exclusive/write lock:** chỉ một bên được giữ khóa trên phạm vi đó.
- **Whole-file lock:** khóa toàn bộ đối tượng tệp theo ngữ nghĩa API.
- **Byte-range/record lock:** khóa một vùng offset và length cụ thể.

Mô hình trực quan:

```text
Shared lock:
Reader A ----+Reader B -----+---- cùng đọc
Reader C ----/
Writer       ---- phải đợi

Exclusive lock:
Writer       ---- một bên được ghi
Reader khác  ---- phải đợi hoặc thất bại
Writer khác  ---- phải đợi hoặc thất bại
```

Khóa giúp các bên tuân theo một giao thức loại trừ hoặc chia sẻ. Nó không tự biến nhiều lần read/write thành một transaction, cũng không tự bảo đảm dữ liệu đã được ghi bền vững xuống thiết bị.

## 5. Advisory lock và mandatory lock

### 5.1. Advisory locking

**Advisory lock** là khóa mang tính phối hợp. Hệ điều hành hoặc filesystem cung cấp trạng thái khóa, nhưng các chương trình khác thường phải chủ động yêu cầu khóa và tuân thủ quy tắc đó.

Nếu một chương trình bỏ qua khóa và ghi trực tiếp, nó có thể vẫn sửa tệp. Vì vậy, advisory lock chỉ bảo vệ dữ liệu khi mọi bên có quyền ghi đều tham gia cùng giao thức.

Đây là mô hình phổ biến trên nhiều hệ thống Unix-like, nhưng chi tiết API và phạm vi khóa khác nhau.

### 5.2. Mandatory locking

**Mandatory lock** là cơ chế mà hệ điều hành/filesystem có thể chặn hoặc từ chối một số thao tác I/O xung đột ngay cả khi caller không tự kiểm tra khóa.

Mandatory locking không phổ biến hoặc không được hỗ trợ giống nhau trên mọi nền tảng. Nó có thể có giới hạn theo loại filesystem, mount option, quyền hoặc API. Không nên giả định một file lock trên hệ thống này sẽ bắt buộc mọi chương trình khác tuân thủ trên hệ thống khác.

### 5.3. Điều cần nhớ

| Loại khóa | Bên không lấy khóa có thể ghi không? | Đặc điểm |
| --- | --- | --- |
| Advisory | Thường có thể, nếu cố tình bỏ qua giao thức | Các bên hợp tác phải cùng kiểm tra và tuân thủ |
| Mandatory | Có thể bị hệ thống chặn theo chính sách hỗ trợ | Phụ thuộc OS/filesystem và cấu hình |

Khi thiết kế ứng dụng đa nền tảng, hãy coi khóa là giao thức phối hợp và xác minh semantics trên môi trường triển khai thực tế.

## 6. Phạm vi và vòng đời của khóa

Một chi tiết quan trọng là khóa được gắn với đối tượng nào:

- Process.
- File descriptor hoặc handle.
- Open file description.
- File object/inode.
- Một vùng byte trong file.
- Một đối tượng khóa do dịch vụ/daemon quản lý.

Các API khác nhau có thể dùng quy tắc khác nhau. Ví dụ, một số kiểu record lock truyền thống có ngữ nghĩa gắn với process; một số khóa khác gắn với open file description hoặc handle. Đóng một handle có thể ảnh hưởng tới khóa theo cách không trực quan trên một số nền tảng.

### 6.1. Khóa không nhất thiết gắn với chuỗi path

Khóa có thể áp dụng cho file object được mở, không phải tên đường dẫn như chuỗi ký tự. Nếu một tiến trình khóa tệp hiện tại rồi tiến trình khác thay thế đường dẫn bằng một file object mới, bên thứ hai có thể mở và thao tác trên đối tượng mới không chịu cùng khóa.

Đây là lý do các giao thức dùng lock file thường giữ một đường dẫn khóa ổn định, không xóa/tạo lại file khóa tùy tiện khi các tiến trình đang phối hợp.

### 6.2. Khóa tồn tại bao lâu?

Tùy primitive:

- Có khóa được giữ tới khi unlock tường minh.
- Có khóa được giải phóng khi handle/file descriptor đóng.
- Có khóa được giải phóng khi process kết thúc.
- Có khóa phụ thuộc lease/timeout và trạng thái server trong filesystem mạng.

Không nên suy đoán vòng đời khóa từ tên hàm. Cần đọc tài liệu API và kiểm tra hành vi khi process crash, handle đóng và kết nối mạng mất.

## 7. Whole-file lock và byte-range lock

### 7.1. Whole-file lock

Whole-file lock đơn giản hóa giao thức: writer lấy khóa độc quyền trước khi đọc/sửa/ghi toàn bộ tệp; reader lấy khóa chia sẻ nếu cần snapshot ổn định.

Ưu điểm:

- Dễ giải thích và review.
- Giảm số trường hợp hai writer sửa cùng tệp.
- Phù hợp với tệp cấu hình nhỏ hoặc metadata được cập nhật theo lô.

Đánh đổi:

- Reader/writer độc lập vẫn phải chờ nhau dù chỉ truy cập vùng khác nhau.
- Một thao tác dài có thể chặn mọi bên.
- Throughput thấp khi nhiều vùng có thể được cập nhật độc lập.

### 7.2. Byte-range lock

Byte-range lock khóa một vùng xác định bằng offset và length. Nó hữu ích khi nhiều worker cập nhật các record hoặc vùng độc lập trong cùng một tệp.

Ví dụ:

```text
File:
+----------------+----------------+----------------+
| Record 0       | Record 1       | Record 2       |
+----------------+----------------+----------------+

Worker A khóa vùng Record 0
Worker B khóa vùng Record 1
Worker C đọc Record 2 nếu giao thức cho phép
```

Byte-range lock tăng khả năng song song nhưng làm giao thức phức tạp hơn:

- Cần tính offset/length chính xác.
- Các vùng có thể chồng lấn.
- Cần quy định thứ tự lấy nhiều vùng.
- Reader cần biết vùng nào đang được cập nhật.
- Thay đổi kích thước hoặc dịch chuyển record có thể làm offset cũ mất hiệu lực.

### 7.3. Lock granularity

Khóa càng rộng thì càng dễ bảo vệ invariant nhưng càng giảm song song. Khóa càng hẹp thì càng có thể tăng throughput nhưng cần nhiều metadata và dễ tạo deadlock hoặc lỗi bỏ sót vùng cần khóa.

Chọn granularity theo đơn vị nhất quán mà ứng dụng cần bảo vệ, không chỉ theo kích thước nhỏ nhất mà API cho phép.

## 8. Giao thức đọc/ghi an toàn với khóa

Với một tệp chứa trạng thái cần read-modify-write, một giao thức cơ bản:

1. Mở đúng file object.
2. Lấy exclusive lock trên phạm vi cần sửa.
3. Đọc trạng thái hiện tại.
4. Validate version/invariant.
5. Tạo nội dung mới.
6. Ghi đầy đủ dữ liệu và xử lý partial write/error.
7. Flush/sync nếu yêu cầu durability.
8. Nhả khóa sau khi trạng thái đã ở mốc được giao thức quy định.

Pseudocode:

```text
handle = open(state_file)
lock_exclusive(handle)
try:
    current = read_and_validate(handle)
    updated = apply_change(current, request)
    write_all(handle, updated)
    flush_if_required(handle)
finally:
    unlock(handle)
    close(handle)
```

Mọi reader muốn snapshot nhất quán phải dùng khóa tương thích hoặc một giao thức snapshot khác. Nếu reader bỏ qua advisory lock, nó vẫn có thể đọc trong lúc writer đang cập nhật.

### 8.1. Không giữ khóa lâu hơn cần thiết

Trong lúc giữ khóa, tránh:

- Gọi dịch vụ mạng chậm.
- Chờ người dùng.
- Chạy tác vụ CPU dài không liên quan.
- Chờ một khóa khác theo thứ tự không nhất quán.
- Đợi một worker khác cần chính khóa đó.

Nếu cần tính toán lâu, có thể đọc snapshot dưới khóa, nhả khóa, tính kết quả rồi lấy khóa lại và xác minh version trước khi commit. Nếu version đã thay đổi, cần tính lại hoặc xử lý conflict.

## 9. Khóa tệp không phải transaction

File lock chỉ giúp điều phối quyền truy cập theo phạm vi và semantics của nó. Nó không tự cung cấp đầy đủ các thuộc tính transaction:

- Không tự rollback một phần dữ liệu đã ghi.
- Không tự bảo đảm một nhóm nhiều file được cập nhật nguyên tử.
- Không tự bảo đảm dữ liệu đã bền vững sau mất điện.
- Không tự phát hiện writer không hợp tác.
- Không tự giải quyết retry sau khi caller mất kết nối.

Nếu ứng dụng cần transaction, cần thêm journal, write-ahead log, manifest/version, atomic replace hoặc một transaction manager phù hợp.

### 9.1. Khóa và durability là hai vấn đề riêng

Một writer có thể giữ exclusive lock, ghi dữ liệu rồi nhả khóa. Điều đó chỉ nói các bên hợp tác không ghi đồng thời trong phạm vi khóa. Dữ liệu có thể vẫn nằm trong page cache hoặc write buffer.

Nếu cần durability, phải dùng thao tác flush/sync phù hợp và kiểm tra lỗi. Trên một số hệ thống, cập nhật an toàn còn cần đồng bộ metadata của thư mục sau rename. Chi tiết phụ thuộc filesystem và yêu cầu phục hồi.

## 10. Atomic rename và cập nhật bằng file tạm

Một kỹ thuật phổ biến để tránh reader nhìn thấy file bị ghi dở là tạo file mới rồi thay thế tên file đích bằng rename/replace:

1. Tạo file tạm trong cùng filesystem với file đích.
2. Ghi toàn bộ nội dung mới vào file tạm.
3. Flush/sync file tạm nếu cần durability.
4. Đóng hoặc hoàn tất handle ghi theo hợp đồng.
5. Rename/replace file tạm thành file đích.
6. Nếu yêu cầu crash durability, đồng bộ metadata thư mục theo quy tắc nền tảng.

Mô hình:

```mermaid
flowchart TD
    A["File đích chứa phiên bản cũ"] --> B["Tạo file tạm cùng filesystem"]
    B --> C["Ghi toàn bộ phiên bản mới"]
    C --> D["Flush/sync file tạm nếu cần"]
    D --> E["Atomic rename/replace"]
    E --> F["Tên file đích trỏ tới phiên bản mới"]
    F --> G["Cleanup file tạm nếu còn"]
```

Trên filesystem hỗ trợ atomic rename trong cùng filesystem, reader thường thấy tên file trỏ tới phiên bản cũ hoặc mới thay vì một nội dung bị ghi đè từng phần qua tên đích. Nhưng:

- Atomicity của rename không đồng nghĩa durability sau mất điện.
- Rename giữa hai filesystem có thể không atomic hoặc không được hỗ trợ.
- Reader đã mở file cũ có thể tiếp tục đọc đối tượng cũ trên một số hệ thống.
- Quy tắc replace file đang mở khác nhau giữa nền tảng.
- Cần xử lý quyền, metadata, owner và cleanup file tạm.

Atomic rename là kỹ thuật công bố phiên bản mới; nó không thay thế mọi khóa nếu có nhiều writer cùng tạo phiên bản dựa trên cùng trạng thái cũ. Hai writer vẫn cần coordination hoặc version check để tránh lost update.

## 11. Append mode và giới hạn của ghi nối thêm

Append mode thường yêu cầu hệ thống đặt vị trí ghi ở cuối tệp cho mỗi thao tác ghi theo semantics của API. Nó hữu ích cho log hoặc journal append-only.

Tuy nhiên, không nên suy ra rằng một bản ghi logic bất kỳ luôn được ghi nguyên tử:

- Một record có thể cần nhiều lần write do short write.
- Hai writer có thể xen kẽ nếu record bị chia thành nhiều thao tác.
- Filesystem mạng có thể có semantics khác.
- Một lần write thành công không bảo đảm dữ liệu đã bền vững.
- Reader có thể quan sát record chưa hoàn chỉnh nếu không có framing/commit marker.

### 11.1. Thiết kế log append-only

Một record log nên có framing rõ ràng, chẳng hạn:

```text
[length][sequence][payload][checksum]
```

Reader có thể kiểm tra record cuối đã đầy đủ hay chưa. Khi crash xảy ra giữa lúc ghi, record cuối có thể bị cắt cụt; recovery có thể bỏ record không hoàn chỉnh hoặc dùng journal/commit marker theo giao thức.

Nếu nhiều writer cùng append, cần xác định record có được ghi bằng một thao tác duy nhất với atomicity được bảo đảm hay phải dùng lock/queue writer tập trung. Không được dựa vào giả định chung rằng mọi write đều nguyên tử ở mọi kích thước và filesystem.

## 12. Lock file: dùng đúng cách và tránh stale marker

Một số ứng dụng tạo một file riêng để làm điểm phối hợp, ví dụ `service.lock`. Cần phân biệt:

- **OS-managed lock trên lock file:** ứng dụng mở file ổn định rồi yêu cầu khóa bằng API hệ điều hành.
- **Existence-based lock file:** sự tồn tại của file được xem như dấu hiệu đang giữ khóa.

Hai cách có failure mode khác nhau.

### 12.1. OS-managed lock

Nếu process crash, hệ điều hành thường giải phóng lock gắn với handle/process theo semantics của primitive. File lock có thể vẫn tồn tại trên filesystem nhưng không còn khóa đang hoạt động.

Nên giữ đường dẫn lock ổn định và tránh xóa/tạo lại file trong lúc nhiều process đang mở nó. Nếu một process xóa lock file rồi tạo file mới, các process cũ và mới có thể đang khóa hai file object khác nhau dù path giống nhau.

### 12.2. Existence-based lock file

Nếu chỉ dựa vào việc file tồn tại, process crash có thể để lại file marker. Các process khác không biết marker còn đại diện cho owner sống hay không.

Muốn dùng marker cần có protocol bổ sung:

- Owner ID/process ID hoặc instance ID.
- Thời điểm tạo và lease/expiry nếu phù hợp.
- Cơ chế atomic create để giành quyền.
- Quy trình xác minh owner đã chết trước khi reclaim.
- Xử lý clock skew nếu nhiều máy tham gia.

Không nên xóa một lock marker chỉ vì nó “có vẻ cũ”; owner có thể vẫn đang chạy hoặc đồng hồ có thể sai.

## 13. Deadlock và starvation khi khóa tệp

### 13.1. Deadlock

Deadlock có thể xảy ra khi các tiến trình lấy nhiều khóa theo thứ tự khác nhau:

```text
Process A: giữ lock file X -> chờ lock file Y
Process B: giữ lock file Y -> chờ lock file X

Không bên nào tiếp tục được.
```

Biện pháp:

- Quy định thứ tự khóa toàn cục.
- Tránh nested lock nếu không cần.
- Dùng timeout hoặc try-lock và rollback thứ tự acquire.
- Giữ critical section ngắn.
- Ghi log owner, file object, vùng byte và thời gian giữ khóa.

### 13.2. Starvation

Một reader hoặc writer có thể chờ lâu nếu primitive không bảo đảm fairness hoặc tải liên tục ưu tiên bên khác. Shared lock kéo dài có thể làm writer phải đợi; writer liên tục cũng có thể làm reader bị trì hoãn tùy chính sách.

Nếu fairness quan trọng, cần kiểm tra semantics của OS/filesystem hoặc tự điều phối bằng queue/lock manager.

## 14. Khóa tệp trên filesystem mạng

Khi file nằm trên NFS, SMB hoặc filesystem mạng khác, việc khóa có thêm thành phần server, client cache, lease và lỗi kết nối.

Những điều cần kiểm tra:

- Lock có được quản lý tập trung ở server hay mô phỏng phía client?
- Lock state có được phục hồi sau server/client restart không?
- Mất kết nối có làm lease hết hạn không?
- Client cũ có thể tiếp tục ghi sau khi quyền đã được cấp cho client khác không?
- Cache attribute/data có làm reader thấy trạng thái trễ không?
- Rename, append, flush và locking có cùng semantics như filesystem local không?

Không nên mặc định lock hoạt động giống nhau trên local disk và network filesystem. Cần kiểm thử trên đúng giao thức, phiên bản server/client và cấu hình mount/share.

### 14.1. Lease và fencing

Một số hệ thống dùng lease có thời hạn. Khi lease hết hạn, server có thể cấp quyền cho owner khác. Nhưng client cũ có thể chưa biết lease đã hết và vẫn cố ghi.

Với tài nguyên quan trọng, **fencing token** tăng đơn điệu có thể giúp phía nhận từ chối thao tác từ owner cũ. Lease giúp quản lý thời hạn; fencing bảo vệ tài nguyên trước thao tác đến muộn. Cả hai cần hỗ trợ từ giao thức hoặc tầng lưu trữ.

## 15. Khóa tệp không ngăn mọi thay đổi

Các giới hạn thường gặp:

- Advisory lock không ngăn chương trình cố tình bỏ qua khóa.
- Một công cụ quản trị hoặc tiến trình khác có thể sửa file qua đường truy cập không tuân thủ giao thức.
- Khóa có thể áp dụng cho file object cũ trong khi path đã được thay thế.
- Một số filesystem hoặc mount mode không hỗ trợ đầy đủ loại khóa cần dùng.
- Lock semantics có thể khác giữa process, thread, handle và open instance.
- Một số thao tác metadata hoặc rename có thể không nằm trong phạm vi byte-range lock.
- Khóa không tự bảo vệ dữ liệu được cache trong bộ nhớ ứng dụng.
- Khóa không tự bảo đảm transaction, checksum, atomicity nhiều file hoặc durability.

Do đó, file lock là một thành phần của giao thức truy cập. Cần kết hợp versioning, validation, atomic replace, journal hoặc transaction nếu yêu cầu nhất quán cao hơn.

## 16. Phối hợp nhiều writer bằng version check

Một cách phát hiện cập nhật dựa trên snapshot cũ:

1. Reader/writer đọc nội dung cùng version V.
2. Tạo phiên bản mới ở vùng riêng.
3. Trước khi commit, lấy lock.
4. Đọc lại version hiện tại.
5. Nếu version vẫn là V, công bố phiên bản mới với version V+1.
6. Nếu version đã thay đổi, phát hiện conflict và tính lại hoặc merge.

Pseudocode:

```text
snapshot = read_current_state()
candidate = apply_change(snapshot.data)

lock_exclusive(lock_handle)
try:
    current = read_current_state()
    if current.version != snapshot.version:
        return CONFLICT

    write_new_version(candidate, snapshot.version + 1)
    flush_if_required()
finally:
    unlock(lock_handle)
```

Version check giúp phát hiện writer khác đã commit trước. Tuy nhiên, việc kiểm tra version và công bố phiên bản mới phải nằm trong cùng vùng đồng bộ hoặc một thao tác compare-and-swap/transaction có bảo đảm. Nếu nhả khóa giữa hai bước, race condition vẫn còn.

## 17. Ví dụ: nhiều tiến trình cập nhật tệp cấu hình

Giả sử nhiều worker cùng đọc và cập nhật tệp cấu hình có các trường:

```text
Config:
    version
    endpoint
    timeout
    feature_flags
```

Nếu writer sửa trực tiếp file đích từng trường, reader có thể thấy cấu hình nửa cũ nửa mới. Hai writer cũng có thể ghi đè thay đổi của nhau.

Một giao thức có thể dùng:

1. Mỗi writer tạo bản candidate riêng.
2. Writer lấy exclusive lock trên lock file ổn định.
3. Writer đọc version hiện tại và kiểm tra conflict.
4. Writer ghi candidate vào file tạm cùng filesystem.
5. Writer flush/sync nếu cần.
6. Writer atomic replace file cấu hình.
7. Writer đồng bộ directory metadata nếu yêu cầu durability.
8. Writer nhả lock.

Reader có thể:

- Dùng shared lock trong lúc mở/đọc snapshot; hoặc
- Mở file theo giao thức atomic replace và đọc một phiên bản bất biến.

Nếu reader giữ handle tới file cũ trong lúc replace, nó có thể tiếp tục đọc phiên bản cũ trên một số hệ thống. Điều này có thể chấp nhận được nếu mỗi snapshot hoàn chỉnh và version được ghi nhận.

## 18. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Lock acquisition latency | Thời gian chờ lấy khóa |
| Lock hold duration | Thời gian một bên giữ khóa |
| Contention count | Số lần yêu cầu khóa bị tranh chấp |
| Lock timeout count | Số lần không lấy được khóa trong deadline |
| Reader/writer waiters | Số reader và writer đang chờ |
| File operation latency | Độ trễ read/write/flush/rename |
| Partial read/write count | Số lần I/O chuyển ít hơn yêu cầu |
| Version conflict count | Số lần phát hiện writer khác đã cập nhật |
| Stale lock marker count | Số lock marker cần xác minh/reclaim |
| Recovery/rollback count | Số lần phục hồi sau lỗi hoặc crash |
| Sync/fsync latency | Thời gian chờ durability |

### 18.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Writer chờ khóa lâu | Critical section dài hoặc reader giữ shared lock lâu | Đo hold duration, lock owner và waiters |
| Hai writer ghi đè nhau | Không dùng chung lock hoặc lock scope sai | Kiểm tra file object, lock type và protocol |
| Reader thấy file không hợp lệ | Ghi trực tiếp khi reader không khóa hoặc commit nhiều bước | Dùng snapshot, atomic replace hoặc read lock |
| Process mới không nhận lock dù owner đã chết | Existence-based stale marker hoặc lock semantics chưa hiểu đúng | Phân biệt OS lock với file marker |
| Lock không chặn một chương trình khác | Advisory lock bị bỏ qua hoặc hai bên khóa file object khác nhau | Kiểm tra đối tượng tệp và sự tuân thủ |
| Nhiều máy ghi đè nhau | Network lock/lease hoặc cache semantics | Kiểm tra NFS/SMB server-client và fencing |
| Dữ liệu mất sau crash dù write thành công | Thiếu flush/sync hoặc directory sync | Kiểm tra durability protocol |
| Deadlock khi cập nhật nhiều file | Thứ tự acquire khóa khác nhau | Kiểm tra lock ordering và timeout |
| Append log có record bị cắt | Partial write hoặc crash giữa record | Framing, checksum, commit marker và recovery |

### 18.2. Quy trình điều tra

1. Xác định tất cả process/thread/service có thể mở và sửa tệp.
2. Xác định file object thực tế, path, hard link, handle và cách mở.
3. Xác định loại khóa, phạm vi khóa và owner/lifetime theo API.
4. Kiểm tra mọi writer có tuân thủ cùng giao thức không.
5. Ghi nhận lock wait/hold duration, file offset và byte range.
6. Kiểm tra partial I/O, flush/sync, rename và version.
7. Thử process crash, restart, handle close và network disconnect.
8. Xác minh hành vi trên filesystem/mount thực tế.

## 19. Các nguyên tắc thiết kế an toàn

- **Xác định mọi writer:** một writer bỏ qua advisory lock có thể phá vỡ giao thức.
- **Khóa đúng đối tượng:** hiểu lock gắn với process, handle, open instance hay file object.
- **Chọn phạm vi đủ bảo vệ invariant:** whole-file hoặc byte-range theo đơn vị nhất quán.
- **Giữ critical section ngắn:** tránh I/O mạng hoặc xử lý lâu trong khi giữ khóa nếu không cần.
- **Quy định lock ordering:** giảm deadlock khi phải khóa nhiều file/vùng.
- **Phân biệt lock với transaction:** thêm journal, version hoặc atomic replace khi cần.
- **Phân biệt atomicity với durability:** flush/sync theo yêu cầu và kiểm tra lỗi.
- **Không xóa lock file tùy tiện:** path mới có thể trỏ tới file object khác.
- **Xử lý crash và stale owner:** hiểu OS lock, marker, lease và recovery.
- **Kiểm thử trên filesystem thật:** local, network, container volume và mount option có thể khác nhau.
- **Có version và validation:** phát hiện cập nhật dựa trên snapshot cũ hoặc dữ liệu không hoàn chỉnh.

## 20. Những nhầm lẫn thường gặp

**“Có file lock thì mọi chương trình khác không thể ghi.”** Không đúng với advisory lock; chương trình bỏ qua giao thức vẫn có thể sửa file.

**“Khóa theo path nên rename file không ảnh hưởng.”** Không nhất thiết. Lock thường gắn với file object/handle theo API; path có thể được thay thế bằng đối tượng khác.

**“Hai handle riêng nghĩa là hai bản sao riêng.”** Không đúng. Chúng có thể cùng tham chiếu một file object.

**“File lock làm một chuỗi read-modify-write thành transaction.”** Không đầy đủ. Nó chỉ điều phối bên tuân thủ khóa; vẫn cần xử lý lỗi, rollback, version và durability.

**“Append luôn ghi nguyên một record.”** Không bảo đảm nếu record bị chia thành nhiều lần write hoặc filesystem/API không cung cấp atomicity cần thiết.

**“Write thành công nghĩa là dữ liệu đã nằm bền vững trên thiết bị.”** Không nhất thiết. Có thể cần flush/sync và đồng bộ metadata.

**“Process crash sẽ luôn để lại khóa vĩnh viễn.”** Không đúng với nhiều OS-managed lock gắn với process/handle, nhưng existence-based lock marker có thể bị stale; network lease có quy tắc riêng.

**“Filesystem mạng có semantics giống ổ đĩa local.”** Không nên giả định như vậy. Locking, caching, rename và durability phụ thuộc giao thức/server/client.

## 21. Tự kiểm tra

**Câu 1.** Hai writer cùng đọc counter 10 rồi ghi 11. Vấn đề là gì?

**Trả lời:** Lost update. Cần bảo vệ toàn bộ read-modify-write bằng khóa hoặc giao thức version/transaction phù hợp.

**Câu 2.** Advisory lock có ngăn một chương trình không gọi lock API ghi vào tệp không?

**Trả lời:** Thông thường không. Advisory lock yêu cầu các bên hợp tác và tuân thủ giao thức.

**Câu 3.** Vì sao hai file handle riêng vẫn có thể gây tranh chấp nội dung?

**Trả lời:** Chúng có thể cùng tham chiếu một file object. Handle riêng không tạo bản sao dữ liệu độc lập.

**Câu 4.** Byte-range lock có ưu điểm và đánh đổi gì so với whole-file lock?

**Trả lời:** Nó cho phép các bên làm việc trên vùng độc lập song song hơn, nhưng cần quản lý offset, overlap, thứ tự khóa và invariant phức tạp hơn.

**Câu 5.** Atomic rename có bảo đảm dữ liệu mới sống sót sau mất điện không?

**Trả lời:** Không tự động. Atomic visibility và crash durability là hai thuộc tính khác nhau; có thể cần sync file và directory theo nền tảng.

**Câu 6.** Vì sao không nên xóa rồi tạo lại lock file khi nhiều process đang dùng?

**Trả lời:** Các process cũ có thể vẫn khóa file object cũ, trong khi process mới mở file object mới tại cùng path; khi đó hai nhóm không còn phối hợp trên cùng khóa.

**Câu 7.** Append mode có bảo đảm một record nhiều phần không bị xen kẽ với writer khác không?

**Trả lời:** Không thể giả định. Nếu record được chia thành nhiều write, dữ liệu có thể xen kẽ; cần một writer duy nhất, lock hoặc giao thức record/commit phù hợp.

**Câu 8.** Vì sao file lock không thay thế flush/sync?

**Trả lời:** Lock điều phối truy cập giữa các bên; flush/sync giải quyết việc đẩy dữ liệu/metadata theo yêu cầu durability. Hai cơ chế bảo vệ hai thuộc tính khác nhau.

**Ghi nhớ:** Nhiều luồng hoặc tiến trình có thể cùng mở một tệp nhưng vẫn chia sẻ nội dung và có thể tranh chấp file offset, dữ liệu hoặc metadata. File lock giúp phối hợp theo phạm vi và semantics của API; advisory lock chỉ có hiệu lực với các bên tuân thủ, còn mandatory lock phụ thuộc nền tảng. Khóa không tự cung cấp transaction hay durability. Muốn cập nhật an toàn, cần khóa đúng đối tượng/phạm vi, xử lý partial I/O, kiểm tra version, dùng atomic replace hoặc journal khi phù hợp, và flush/sync nếu cần bền vững. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
