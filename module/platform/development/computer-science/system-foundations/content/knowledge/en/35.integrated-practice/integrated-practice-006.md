# Kiểm chứng ghi tệp an toàn khi tiến trình dừng giữa chừng

Một dịch vụ có thể cần cập nhật tệp cấu hình, lưu trạng thái phiên, ghi checkpoint hoặc thay thế một chỉ mục. Nếu tiến trình bị dừng đúng lúc đang ghi, tệp có thể bị rỗng, chỉ chứa một phần nội dung hoặc chứa dữ liệu mới nhưng metadata chưa được lưu bền vững. Sau khi khởi động lại, ứng dụng có thể đọc một trạng thái không hợp lệ dù lần ghi trước đó đã trả về thành công.

Đây là bài toán giao nhau giữa nhiều thành phần của hệ thống máy tính:

- Ứng dụng tạo nội dung và gọi các system call như `write`, `fsync`, `rename`.
- Tiến trình có thể bị kết thúc giữa hai lệnh hoặc giữa một lần ghi.
- Kernel quản lý page cache, buffer và thứ tự gửi yêu cầu xuống thiết bị.
- Filesystem quản lý dữ liệu, metadata và mục từ thư mục.
- Thiết bị lưu trữ có cache riêng và các giới hạn về độ bền.
- Tiến trình khác có thể đồng thời đọc hoặc cập nhật cùng tệp.

Một giải pháp đúng cần phân biệt **atomicity (tính nguyên tử)** với **durability (tính bền vững)**. Atomic replacement giúp người đọc nhìn thấy phiên bản cũ hoặc phiên bản mới hoàn chỉnh. Durability yêu cầu dữ liệu và thay đổi tên tệp đã được đẩy qua các lớp cache cần thiết trước khi ứng dụng tuyên bố thành công. Hai thuộc tính này liên quan nhưng không thay thế nhau.

## 1. Tình huống thực tế và mục tiêu

Giả sử dịch vụ `config-agent` cần thay tệp `service.json` sau khi nhận cấu hình mới. Phiên bản hiện tại hợp lệ, phiên bản mới cũng đã được kiểm tra cú pháp. Tiến trình bắt đầu ghi tệp mới nhưng bị dừng giữa chừng.

Nếu chương trình mở trực tiếp tệp đích ở chế độ truncate rồi ghi nội dung mới, các tình huống có thể xảy ra:

- Tệp cũ bị cắt về độ dài 0 trước khi nội dung mới được ghi.
- Chỉ một phần dữ liệu mới được ghi trước khi tiến trình dừng.
- Một tiến trình đọc khác mở tệp đúng lúc đang ghi và thấy nội dung dở dang.
- `write()` trả về sau khi dữ liệu được chép vào kernel cache, nhưng dữ liệu chưa được lưu bền vững trên thiết bị.
- Dữ liệu tệp đã được flush nhưng mục từ thư mục thể hiện tên mới chưa được bảo đảm bền vững sau sự cố mất điện.

Mục tiêu của bài thực hành là bảo đảm:

1. Người đọc chỉ thấy một phiên bản đã hoàn tất.
2. Phiên bản cũ còn nguyên nếu việc tạo phiên bản mới thất bại trước khi công bố.
3. Khi hàm cập nhật báo thành công, dữ liệu và thay đổi tên tệp đã được đồng bộ theo hợp đồng durability đã chọn.
4. Sau sự cố, ứng dụng có thể nhận biết và xử lý tệp tạm còn sót.
5. Hai tiến trình ghi đồng thời không âm thầm ghi đè cập nhật của nhau.

Không có một lệnh đơn lẻ nào tự động đáp ứng tất cả các mục tiêu này.

## 2. Phân biệt các loại sự cố

Trước khi thiết kế, cần xác định hệ thống phải chịu được loại dừng nào.

### Tiến trình bị kết thúc

Ví dụ: ứng dụng lỗi, bị `SIGKILL`, bị supervisor dừng hoặc gọi `TerminateProcess`. Kernel và filesystem vẫn hoạt động. Các dữ liệu đã nằm trong page cache có thể tiếp tục được ghi xuống thiết bị sau khi tiến trình kết thúc.

Điều này có nghĩa kiểm thử bằng cách kill tiến trình không mô phỏng đầy đủ sự cố mất điện. Một tệp có thể sống sót sau `SIGKILL` nhưng vẫn mất dữ liệu khi kernel hoặc máy bị tắt đột ngột.

### Kernel crash hoặc hệ thống khởi động lại đột ngột

Kernel không còn cơ hội hoàn tất các yêu cầu ghi đang chờ. Nội dung chỉ nằm trong bộ nhớ volatile có thể mất. Filesystem phải phục hồi metadata và trạng thái giao dịch nội bộ theo cơ chế journal hoặc copy-on-write mà nó sử dụng.

### Mất điện hoặc thiết bị lưu trữ lỗi

Thiết bị có thể có write cache, controller cache hoặc firmware riêng. Nếu thiết bị báo hoàn tất trước khi dữ liệu thực sự bền vững, một số dữ liệu vẫn có thể mất khi nguồn điện bị ngắt. Mức bảo đảm phụ thuộc thiết bị, driver, giao thức flush/FUA, filesystem và cấu hình.

### Bảng phạm vi sự cố

| Sự cố | Kernel còn chạy? | Dữ liệu trong page cache có thể tiếp tục được ghi? | Cần kiểm thử riêng? |
|---|---|---|---|
| Tiến trình bị crash | Có | Có | Có, bằng failpoint hoặc kill tiến trình. |
| Tiến trình bị `SIGKILL` | Có | Có | Có, để kiểm tra cleanup và recovery. |
| Kernel panic | Không | Không có tiến trình ghi tiếp | Cần môi trường kiểm thử crash/reboot. |
| Mất điện | Không | Không | Cần thiết bị hoặc môi trường fault-injection phù hợp. |
| Thiết bị báo lỗi ghi | Có thể | Không chắc | Cần mô phỏng `ENOSPC`, `EIO` hoặc lỗi I/O. |

Một bài kiểm thử chỉ dùng `kill -9` chứng minh được một phần hành vi khi tiến trình dừng. Nó không đủ để tuyên bố hệ thống chịu được mất điện.

## 3. Các thuộc tính cần kiểm chứng

### Atomicity – tính nguyên tử về khả năng quan sát

Với một tệp được thay thế nguyên tử, một reader mở tệp sẽ nhận nội dung của phiên bản cũ hoặc phiên bản mới. Reader không nhìn thấy trạng thái mà một nửa tệp thuộc phiên bản cũ và nửa còn lại thuộc phiên bản mới.

Atomicity ở đây nói về việc công bố một tên tệp bằng thao tác rename/replace trên cùng filesystem. Nó không tự làm cho dữ liệu đã được ghi bền vững.

Reader đã mở file descriptor đến phiên bản cũ trước khi replace có thể tiếp tục đọc inode cũ. Các lần mở tên tệp sau khi replace sẽ thấy phiên bản mới. Vì vậy, replace nguyên tử không làm thay đổi nội dung của một file descriptor đang mở.

### Durability – tính bền vững

Durability yêu cầu dữ liệu vẫn tồn tại sau loại sự cố nằm trong hợp đồng của hệ thống. Để tăng bảo đảm trên POSIX/Linux, ứng dụng thường:

1. Ghi hết nội dung vào tệp tạm.
2. Gọi `fsync()` trên tệp tạm.
3. Đóng tệp.
4. Đổi tên tệp tạm thành tên đích bằng thao tác rename nguyên tử.
5. Gọi `fsync()` trên thư mục cha để đồng bộ thay đổi directory entry.

Chi tiết bảo đảm vẫn phụ thuộc filesystem và thiết bị. `fsync()` là yêu cầu đồng bộ tới hệ thống lưu trữ; nó không thể sửa một thiết bị nói dối về flush hoặc một phần cứng không tuân thủ hợp đồng.

### Consistency – tính hợp lệ của nội dung

Một tệp có thể được ghi đầy đủ nhưng nội dung vẫn sai. Ví dụ JSON hợp lệ về cú pháp nhưng thiếu trường bắt buộc, generation lùi về số cũ hoặc checksum không khớp.

Trước khi công bố, ứng dụng nên kiểm tra schema, version, kích thước, checksum và các bất biến nghiệp vụ cần thiết.

### Isolation – cô lập các writer

Atomic rename bảo vệ reader khỏi nhìn thấy một tệp đang ghi dở, nhưng không tự giải quyết hai writer cùng cập nhật:

1. Writer A đọc generation 10.
2. Writer B cũng đọc generation 10.
3. A tạo generation 11 và thay tệp.
4. B tạo một bản khác từ generation 10 rồi thay tệp.

Kết quả cuối cùng có thể là bản của B; cập nhật của A bị mất. Đây là lost update. Cần khóa, version check hoặc giao thức compare-and-swap ở tầng ứng dụng.

### Recoverability – khả năng phục hồi

Sau sự cố, ứng dụng cần biết:

- Tệp đích nào là phiên bản đã công bố?
- Tệp tạm nào còn sót?
- Nội dung nào hợp lệ và checksum nào khớp?
- Có thể tiếp tục thao tác hay cần rollback về phiên bản trước?

Tệp tạm không nên được tự động coi là phiên bản mới chỉ vì nó tồn tại.

## 4. Vì sao ghi trực tiếp vào tệp đích không an toàn?

Ví dụ đơn giản:

~~~python
with open("service.json", "w", encoding="utf-8") as f:
    f.write(new_config)
~~~

Chế độ `w` thường truncate tệp ngay khi mở. Nếu tiến trình bị dừng sau khi truncate hoặc giữa lúc ghi, tệp đích có thể rỗng hoặc chứa một phần nội dung.

Ngay cả khi `write()` trả về, điều đó thường chỉ cho biết dữ liệu đã được chấp nhận vào buffer của runtime hoặc kernel, không đồng nghĩa nó đã bền vững trên thiết bị. Với buffered I/O, `flush()` đẩy buffer của runtime xuống kernel nhưng vẫn không thay thế `fsync()` để yêu cầu đồng bộ xuống storage.

### Một lần write có thể ghi ít hơn số byte yêu cầu

System call `write(fd, buffer, length)` có thể trả về số byte nhỏ hơn `length`. Ứng dụng phải tiếp tục ghi phần còn lại. Nó cũng có thể bị gián đoạn bởi signal hoặc thất bại do hết dung lượng, lỗi thiết bị hay descriptor không hợp lệ.

Không được giả định một lần `write()` luôn ghi trọn buffer.

### close không thay thế fsync

Đóng file descriptor là bước giải phóng tài nguyên. Một số lỗi ghi trễ có thể xuất hiện khi đóng tệp, vì vậy cần kiểm tra lỗi trả về. Tuy nhiên, chỉ gọi `close()` không tạo ra cam kết durability tương đương `fsync()`.

### flush không thay thế fsync

Trong Python, `file.flush()` đẩy dữ liệu từ buffer của đối tượng file xuống hệ điều hành. `os.fsync(file.fileno())` yêu cầu hệ điều hành đồng bộ dữ liệu và metadata của file descriptor xuống storage theo hợp đồng nền tảng. Hai thao tác ở hai lớp khác nhau.

## 5. Mẫu ghi an toàn: temporary file, fsync và atomic replace

Một quy trình phổ biến trên POSIX/Linux:

1. Tạo tên tệp tạm duy nhất trong cùng thư mục với tệp đích.
2. Ghi toàn bộ dữ liệu vào tệp tạm, xử lý partial write và lỗi.
3. Đồng bộ tệp tạm bằng `fsync()`.
4. Đóng file descriptor và kiểm tra lỗi.
5. Dùng `rename()` hoặc `os.replace()` để thay tên đích.
6. Đồng bộ thư mục cha bằng `fsync()` để lưu thay đổi directory entry.
7. Chỉ sau khi các bước cần thiết hoàn tất mới báo thao tác thành công.

~~~mermaid
flowchart TD
    A["Tạo temp file cùng thư mục"] --> B["Ghi toàn bộ dữ liệu"]
    B --> C["fsync(temp file)"]
    C --> D["Đóng temp file"]
    D --> E["Atomic replace tên đích"]
    E --> F["fsync(parent directory)"]
    F --> G["Báo thành công"]
    B -->|Lỗi| H["Giữ nguyên file đích; dọn temp"]
    C -->|Lỗi| H
    D -->|Lỗi| H
    E -->|Lỗi| H
~~~

### Vì sao tệp tạm phải cùng filesystem?

Trên POSIX, rename trong cùng filesystem có thể thay đổi directory entry nguyên tử. Nếu tệp tạm nằm trên filesystem khác, rename có thể thất bại với lỗi `EXDEV` hoặc phải dùng copy rồi xóa, vốn không còn nguyên tử.

Đặt tệp tạm trong cùng thư mục với tệp đích là cách đơn giản để bảo đảm chúng cùng filesystem và giúp đồng bộ đúng thư mục chứa tên đích.

### Vì sao phải fsync tệp trước khi rename?

Nếu rename tên tệp trước khi dữ liệu mới được đồng bộ, tên đích có thể trỏ đến một inode có nội dung chưa bền vững. Khi mất điện, directory entry có thể tồn tại nhưng dữ liệu mới có thể thiếu hoặc không hợp lệ tùy filesystem và thiết bị.

Đồng bộ tệp trước khi công bố giúp dữ liệu mới được lưu trước khi tên đích chuyển sang phiên bản mới.

### Vì sao phải fsync thư mục sau rename?

Rename thay đổi metadata thư mục: tên tệp đích được tạo hoặc trỏ sang inode mới, còn tên tạm bị loại. `fsync()` trên file đồng bộ nội dung và metadata của file descriptor, nhưng không nhất thiết làm thay đổi directory entry trở nên bền vững. Đồng bộ thư mục cha giúp yêu cầu lưu thay đổi tên tệp.

Trên một số filesystem hoặc nền tảng, khả năng `fsync()` thư mục có thể khác nhau. Ứng dụng cần xác định hợp đồng lưu trữ thực tế và xử lý lỗi thay vì âm thầm bỏ qua.

## 6. Ví dụ Python trên POSIX

Ví dụ sau minh họa một hàm thay thế tệp đơn. Nó tạo tệp tạm trong cùng thư mục, xử lý partial write, đồng bộ file trước khi replace và đồng bộ thư mục sau replace.

~~~python
import os
import tempfile


def write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        try:
            written = os.write(fd, view)
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError("write returned no progress")
        view = view[written:]


def atomic_replace(path: str, data: bytes, mode: int = 0o600) -> None:
    path = os.path.abspath(path)
    parent = os.path.dirname(path)
    name = os.path.basename(path)

    fd, temp_path = tempfile.mkstemp(
        prefix=f".{name}.",
        suffix=".tmp",
        dir=parent,
    )

    try:
        os.fchmod(fd, mode)
        write_all(fd, data)
        os.fsync(fd)

        fd_to_close = fd
        fd = -1
        os.close(fd_to_close)

        os.replace(temp_path, path)
        temp_path = None

        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        dir_fd = os.open(parent, flags)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if fd >= 0:
            os.close(fd)
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
~~~

Ví dụ này có chủ đích giới hạn ở môi trường POSIX/Linux và thư mục do ứng dụng kiểm soát. Khi triển khai thực tế, cần bổ sung:

- Chính sách giữ mode, owner, ACL, extended attributes và security label của tệp cũ nếu cần.
- Kiểm tra lỗi của `close()`; lỗi ghi trễ có thể xuất hiện ở bước đóng.
- Nếu `os.replace()` thành công nhưng `fsync()` thư mục thất bại, phiên bản mới có thể đã nhìn thấy được nhưng durability của tên tệp chưa được xác nhận. Ứng dụng nên tra cứu generation/transaction ID trước khi retry; không giả định rollback đã xảy ra và không retry mù quáng một thao tác có tác dụng phụ.
- Xử lý đường dẫn, symlink, quyền thư mục và nguy cơ thay đổi thư mục bởi tiến trình không tin cậy.
- Quy tắc khóa nếu có nhiều writer.
- Giới hạn kích thước dữ liệu và kiểm tra nội dung trước khi công bố.

`os.replace()` bảo đảm thay thế tên tệp theo semantics của hệ điều hành khi thao tác rename diễn ra trên cùng filesystem. Nó không tự đồng bộ nội dung xuống thiết bị và không tạo transaction cho nhiều tệp.

## 7. Phân tích các điểm dừng

Ta có thể chia quy trình thành các mốc và dự đoán trạng thái sau khi sự cố xảy ra.

| Điểm dừng | Trạng thái có thể thấy sau khi tiến trình dừng | Điều cần làm khi phục hồi |
|---|---|---|
| Trước khi tạo temp | Tệp đích cũ còn nguyên | Tiếp tục bình thường. |
| Sau khi tạo temp, trước khi ghi | Tệp đích cũ; temp rỗng có thể còn | Nhận diện và dọn temp mồ côi. |
| Giữa lúc ghi temp | Tệp đích cũ; temp có thể thiếu nội dung | Không công bố temp; kiểm tra rồi dọn. |
| Sau khi ghi, trước `fsync(temp)` | Tệp đích cũ; temp có thể chỉ nằm trong cache | Không coi temp là durable. |
| Sau `fsync(temp)`, trước rename | Tệp đích cũ; nội dung temp đã được đồng bộ, nhưng tên temp chưa nhất thiết bền vững nếu thư mục chưa được fsync | Không công bố temp; có thể dọn hoặc tiếp tục chỉ khi có metadata giao dịch đủ tin cậy. |
| Sau rename, trước `fsync(parent)` | Tên đích mới đã hiển thị; sau power loss trạng thái directory entry chưa được xác nhận bền vững | Kiểm tra lại trạng thái sau reboot; không giả định chắc chắn cũ hoặc mới. |
| Sau `fsync(parent)` thành công | Tệp mới và tên đích đã được đồng bộ theo hợp đồng nền tảng | Có thể báo thành công, trong giới hạn phần cứng/filesystem. |

### Tiến trình chết khác với mất điện

Nếu tiến trình bị `SIGKILL` sau khi `write()` nhưng trước `fsync()`, kernel vẫn có thể tiếp tục ghi dữ liệu trong page cache. Tệp mới có thể xuất hiện đầy đủ dù ứng dụng chưa từng gọi `fsync()`. Điều này không chứng minh quy trình an toàn trước mất điện.

Ngược lại, nếu tiến trình đã gọi `fsync()` thành công nhưng thiết bị lưu trữ không thực thi đúng flush semantics, dữ liệu vẫn có thể mất khi nguồn điện bị ngắt. Cần xem `fsync()` như một hợp đồng giữa ứng dụng, kernel, filesystem, driver và thiết bị.

## 8. Recovery và xử lý tệp tạm còn sót

Sau crash, thư mục có thể chứa các tệp dạng:

~~~text
service.json
.service.json.4m8x2.tmp
.service.json.91ab3.tmp
~~~

Không nên chọn tệp tạm mới nhất theo thời gian rồi tự động thay vào đích. Timestamp có thể không phản ánh thứ tự commit, đồng hồ có thể thay đổi và tệp tạm có thể chưa hoàn chỉnh.

Một chiến lược recovery an toàn:

1. Đọc tệp đích hiện tại.
2. Kiểm tra schema, version và checksum.
3. Đọc metadata giao dịch hoặc manifest nếu ứng dụng có sử dụng.
4. Xác định tệp tạm thuộc giao dịch nào và giao dịch đã qua mốc commit nào.
5. Chỉ tiếp tục hoặc công bố temp nếu giao thức lưu trạng thái chứng minh nó hợp lệ và đủ bền vững.
6. Nếu không có bằng chứng, giữ tệp đích hợp lệ và dọn temp mồ côi theo chính sách.

### Đặt tên temp có định danh

Tên tệp tạm có thể chứa transaction ID hoặc generation:

~~~text
.service.json.txn-8f32.tmp
.service.json.txn-8f33.tmp
~~~

Định danh giúp log và recovery liên hệ tệp với thao tác cập nhật. Nó không tự chứng minh nội dung đã commit. Cần có metadata hoặc manifest ghi trạng thái giao dịch.

### Dọn temp an toàn

Nếu nhiều writer có thể đang chạy, tiến trình recovery không được xóa mọi tệp `.tmp` một cách mù quáng. Một temp đang được writer hoạt động có thể bị xóa giữa lúc ghi. Dọn temp cần khóa, lease, tuổi tối thiểu hoặc trạng thái giao dịch được lưu bền vững.

## 9. Checksum, generation và manifest

Atomic replace giúp tránh nội dung ghi dở được công bố, còn checksum giúp phát hiện dữ liệu sai hoặc hỏng.

Một bản ghi có thể chứa:

~~~json
{
  "format_version": 1,
  "generation": 42,
  "payload": {
    "endpoint": "https://service.example",
    "timeout_ms": 1500
  },
  "sha256": "checksum-of-canonical-payload"
}
~~~

Đây là cấu trúc minh họa. Khi tính checksum, cần định nghĩa chính xác byte sequence được băm, ví dụ JSON canonical hoặc payload đã serialize. Nếu hai lần serialize cùng dữ liệu có thứ tự key khác nhau, checksum trên toàn văn bản có thể khác dù dữ liệu logic giống nhau.

### Checksum bảo vệ điều gì?

- Phát hiện nội dung bị thay đổi hoặc hỏng ngoài dự kiến.
- Phát hiện tệp bị cắt nếu checksum được tính trên toàn bộ payload.
- Hỗ trợ xác minh bản sao sau khi chuyển dữ liệu.

Checksum không tự khôi phục dữ liệu. Nếu checksum sai, ứng dụng cần bản sao dự phòng, log hoặc nguồn dữ liệu khác để phục hồi.

Checksum không xác thực người tạo dữ liệu. Nếu cần chống sửa đổi có chủ đích, dùng HMAC hoặc chữ ký số với khóa được quản lý an toàn; hash không khóa chỉ phát hiện thay đổi khi giá trị tham chiếu cũng được bảo vệ.

### Generation ngăn lùi phiên bản

Generation tăng đơn điệu giúp nhận diện phiên bản mới hơn. Khi recovery thấy generation 41 và 42, nó có thể dùng quy tắc ứng dụng để xác định thứ tự. Tuy nhiên, hai writer cùng cấp generation 42 vẫn cần khóa hoặc cơ chế cấp số duy nhất.

### Cập nhật nhiều tệp bằng manifest

Nếu một cấu hình gồm nhiều tệp, rename nguyên tử từng tệp không tạo transaction cho toàn bộ nhóm. Reader có thể thấy một tệp mới và một tệp cũ.

Một mẫu thiết kế là tạo một thư mục generation bất biến:

1. Tạo thư mục `generation-42/`.
2. Đồng bộ thư mục cha để bảo đảm tên generation directory được lưu bền vững.
3. Ghi tất cả tệp thành phần.
4. `fsync()` từng tệp.
5. Đồng bộ các thư mục có entry mới theo thứ tự từ thư mục con lên thư mục generation.
6. Tạo manifest mô tả generation và checksum của từng tệp.
7. Đồng bộ manifest.
8. Đồng bộ lại thư mục generation để lưu tên manifest mới.
9. Atomic replace một tệp `CURRENT` hoặc manifest pointer để công bố generation mới.
10. Đồng bộ thư mục cha chứa pointer.

Reader đọc pointer một lần, sau đó chỉ đọc các tệp trong generation được chỉ định. Generation cũ được giữ lại cho đến khi không còn reader nào cần nó hoặc đến khi chính sách retention cho phép xóa.

Mẫu này biến một lần đổi pointer thành điểm công bố. Nó vẫn cần thiết kế kỹ cho directory creation, cleanup, nhiều writer và filesystem cụ thể. Nếu cần cập nhật nhiều bản ghi có ràng buộc phức tạp, cơ sở dữ liệu hoặc WAL thường phù hợp hơn.

## 10. Nhiều writer và lost update

Atomic replacement bảo vệ tính toàn vẹn quan sát của một lần thay tệp, nhưng không bảo đảm hai cập nhật đồng thời được hợp nhất.

### Khóa độc quyền

Một cách là dùng advisory lock hoặc lock do ứng dụng quản lý:

1. Writer lấy khóa.
2. Đọc generation hiện tại.
3. Tạo nội dung mới từ phiên bản hiện tại.
4. Ghi temp, fsync, replace và fsync thư mục.
5. Nhả khóa.

Advisory lock chỉ hiệu quả nếu mọi writer cùng tuân thủ. Khóa trên network filesystem hoặc giữa nhiều máy có thể có semantics khác với khóa local; cần kiểm tra môi trường triển khai.

### Optimistic concurrency

Writer có thể đọc generation N và yêu cầu cập nhật chỉ thành công nếu generation vẫn là N. Nếu một writer khác đã công bố N+1, writer hiện tại phải đọc lại, hợp nhất hoặc thử lại.

Tuy nhiên, kiểm tra generation rồi rename không tự động là compare-and-swap nguyên tử. Hai writer có thể cùng đọc N và cùng vượt qua kiểm tra trước khi một writer thay tệp. Cần khóa, primitive CAS phù hợp, hoặc một coordinator/transaction store để bảo đảm chỉ một writer thắng.

### Last writer wins

Một số hệ thống chấp nhận quy tắc writer hoàn tất sau cùng sẽ thay thế phiên bản trước. Đây là một chính sách nhất quán có chủ ý, không phải đảm bảo không mất cập nhật. Cần ghi rõ trong hợp đồng dữ liệu và log generation bị thay thế.

## 11. Khi nào cần write-ahead log hoặc database?

Atomic replace phù hợp cho một tệp snapshot hoặc cấu hình đơn giản. Nó không đủ cho các thao tác cần cập nhật nhiều record có ràng buộc hoặc cần transaction đồng thời.

Write-ahead logging (WAL) dùng nguyên tắc: ghi thông tin phục hồi vào log bền vững trước khi cập nhật dữ liệu chính.

Một chu trình khái quát:

1. Tạo record mô tả thay đổi trong WAL.
2. Ghi checksum, sequence number và thông tin commit cần thiết.
3. Đồng bộ WAL theo chính sách durability.
4. Áp dụng thay đổi vào data page hoặc file chính.
5. Checkpoint để giới hạn lượng log cần replay.
6. Chỉ truncate/rotate log sau khi dữ liệu tương ứng đã được bảo đảm.

Nếu crash sau khi WAL đã bền vững nhưng trước khi data page được ghi, recovery có thể replay log. Nếu crash trước khi commit record được ghi bền vững, transaction có thể bị rollback theo quy tắc của database.

Database cung cấp thêm locking/MVCC, isolation, recovery và quản lý nhiều record. Tự xây WAL cần xử lý record bị cắt, checksum, thứ tự ghi, checkpoint, log rotation và nhiều trường hợp crash; không nên coi đây là một bài tập vài lệnh `write()`.

## 12. Hành vi trên các nền tảng

### POSIX/Linux

Các primitive thường gặp:

- `write()` ghi byte vào file descriptor và có thể ghi ít hơn yêu cầu.
- `fdatasync()` yêu cầu đồng bộ dữ liệu và metadata cần để truy xuất dữ liệu.
- `fsync()` yêu cầu đồng bộ dữ liệu và metadata của file descriptor.
- `rename()` thay đổi tên tệp trong namespace; rename cùng filesystem có semantics nguyên tử cho quan sát tên.
- `fsync()` thư mục giúp đồng bộ thay đổi directory entry trên các filesystem hỗ trợ.

Không phải mọi filesystem, network filesystem hoặc thiết bị đều có cùng mức bảo đảm. Cần kiểm tra tài liệu và thử nghiệm trên filesystem thực tế.

### Windows

Trên Windows, các API liên quan có thể gồm `FlushFileBuffers`, `ReplaceFile` và `MoveFileEx` với các cờ phù hợp. Semantics thay thế, chia sẻ file handle, quyền truy cập và độ bền directory metadata khác với POSIX. Không nên chuyển nguyên ví dụ `os.replace()`/directory `fsync()` sang Windows rồi giả định có cùng bảo đảm.

Ứng dụng đa nền tảng nên đóng gói thao tác atomic replace và durable flush thành lớp abstraction riêng, có kiểm thử và tài liệu cho từng hệ điều hành/filesystem hỗ trợ.

## 13. Kiểm thử bằng fault injection

Không thể chứng minh độ an toàn chỉ bằng một lần ghi thành công. Cần cố ý dừng tiến trình tại từng mốc và kiểm tra trạng thái sau khi khởi động lại.

### Các failpoint nên có

- Sau khi tạo temp.
- Sau một phần dữ liệu được ghi.
- Sau khi ghi hết nhưng trước `fsync(temp)`.
- Sau `fsync(temp)`.
- Sau khi đóng temp.
- Ngay sau rename.
- Sau `fsync(parent directory)`.

Có thể chèn failpoint trong bản build kiểm thử:

~~~python
def failpoint(name: str, stop_at: str | None) -> None:
    if name == stop_at:
        raise RuntimeError(f"injected failure at {name}")
~~~

Trong kiểm thử subprocess, có thể dùng `os._exit()` hoặc kill tiến trình để mô phỏng process termination mà không chạy cleanup handler. Chỉ dùng trong môi trường test; không đưa cơ chế này vào luồng production.

### Ma trận kiểm thử

| Kịch bản | Cách tạo lỗi | Kỳ vọng |
|---|---|---|
| Dừng trước khi tạo temp | Failpoint đầu hàm | Tệp cũ nguyên vẹn. |
| Dừng giữa lúc ghi | Dừng sau một phần payload | Tệp đích cũ; temp dở dang không được công bố. |
| Hết dung lượng | Giới hạn filesystem hoặc giả lập `ENOSPC` | Hàm báo lỗi; tệp đích cũ vẫn hợp lệ. |
| Lỗi đồng bộ temp | Giả lập `fsync()` trả `EIO` | Không replace tệp đích. |
| Dừng sau temp fsync | Kill trước rename | Tệp cũ còn; temp có thể tồn tại nhưng chưa được công bố. |
| Dừng sau rename | Kill trước fsync thư mục | Tệp mới có thể nhìn thấy khi kernel còn chạy; không tuyên bố durability sau power loss. |
| Dừng sau fsync thư mục | Kill tiến trình | Phiên bản mới đã qua các bước đồng bộ theo hợp đồng nền tảng. |
| Hai writer cùng cập nhật | Chạy song song hai writer | Kết quả tuân theo khóa/version policy; không âm thầm mất cập nhật. |
| Reader đọc trong lúc replace | Lặp open/read đồng thời | Mỗi lần mở thấy bản cũ hoặc bản mới hoàn chỉnh. |

### Điều kiện xác minh sau mỗi lần chạy

1. Tệp đích phải parse được và qua schema validation.
2. Generation phải là phiên bản được chấp nhận theo giao thức.
3. Checksum phải khớp.
4. Tệp đích không được chứa một prefix của phiên bản mới ghép với suffix của phiên bản cũ.
5. Temp mồ côi phải được nhận diện mà không xóa nhầm temp của writer đang chạy.
6. Log phải chỉ rõ thao tác đã dừng ở giai đoạn nào.

Kill tiến trình kiểm tra đường đi process crash. Muốn kiểm tra kernel crash hoặc power loss cần môi trường riêng như VM snapshot/fault injection, thiết bị thử nghiệm hoặc harness có khả năng ngắt nguồn. Không được diễn giải kết quả kill tiến trình thành bằng chứng power-loss safety.

## 14. Quan sát và xử lý lỗi vận hành

Ứng dụng nên ghi log theo transaction ID hoặc generation, bao gồm:

- Tên tệp logic và đường dẫn đã chuẩn hóa.
- Generation cũ và mới.
- Kích thước payload và checksum.
- Thời điểm tạo temp, ghi xong, fsync, replace và fsync thư mục.
- Kết quả và errno của từng system call.
- Process ID hoặc worker ID thực hiện thao tác.
- Kết quả recovery và số temp mồ côi được phát hiện.

Metric hữu ích:

- Số lần atomic replace thành công/thất bại.
- Thời gian ghi và fsync.
- Số lỗi `ENOSPC`, `EIO`, `EINTR` và lỗi permission.
- Số temp file tồn đọng và tuổi của temp cũ nhất.
- Số lần checksum/schema validation thất bại.
- Số conflict generation hoặc lost update bị phát hiện.
- Thời gian recovery sau restart.

Không ghi payload nhạy cảm hoặc secret vào log. Checksum có thể dùng để đối chiếu nhưng không thay thế quyền kiểm soát truy cập.

## 15. Bài thực hành: thay thế một tệp cấu hình

### Chuẩn bị

Tạo tệp `service.json` có generation 1 và nội dung hợp lệ. Viết một chương trình gọi hàm `atomic_replace()` để thay bằng generation 2.

Nội dung ví dụ:

~~~json
{
  "generation": 1,
  "endpoint": "https://old.example",
  "timeout_ms": 1000
}
~~~

Phiên bản mới:

~~~json
{
  "generation": 2,
  "endpoint": "https://new.example",
  "timeout_ms": 1500
}
~~~

### Tiến hành

1. Chạy chương trình bình thường và xác minh tệp đích có generation 2.
2. Thêm failpoint sau khi tạo temp rồi dừng tiến trình; xác minh tệp đích vẫn là generation 1.
3. Thêm failpoint giữa lúc ghi temp; xác minh tệp đích vẫn là generation 1 và temp dở dang không được công bố.
4. Thêm failpoint sau `fsync(temp)` nhưng trước replace; xác minh tệp đích vẫn là generation 1.
5. Thêm failpoint sau replace; xác minh reader mới nhìn thấy generation 2 khi kernel còn chạy.
6. Chạy nhiều reader lặp lại trong khi writer thay thế tệp; xác minh mỗi lần đọc đều parse được generation 1 hoặc 2.
7. Chạy hai writer với generation đầu vào giống nhau; quan sát lost update khi không có khóa, sau đó bổ sung khóa hoặc version check có tính nguyên tử.
8. Ghi lại kết quả, loại sự cố đã mô phỏng và giới hạn kết luận.

### Câu hỏi phân tích

- Vì sao tệp đích không bị truncate khi writer chỉ ghi vào temp?
- Nếu tiến trình chết sau `fsync(temp)` nhưng trước rename, phiên bản nào được công bố?
- Vì sao `fsync(temp)` chưa đủ để bảo đảm tên đích mới bền vững?
- Nếu `os.replace()` thành công nhưng `fsync(parent)` thất bại, ứng dụng nên báo trạng thái nào?
- Vì sao checksum không thể thay thế WAL hoặc backup?
- Vì sao atomic replace không giải quyết lost update giữa hai writer?
- Thí nghiệm nào cần thiết để đánh giá power-loss safety?

## 16. Checklist thiết kế

Trước khi dùng kỹ thuật atomic file replacement trong production, kiểm tra:

- [ ] Nội dung mới được validate trước khi công bố.
- [ ] Tệp tạm có tên duy nhất và nằm cùng filesystem với tệp đích.
- [ ] Vòng lặp write xử lý partial write và interruption.
- [ ] Lỗi ghi, lỗi `fsync`, lỗi `close`, lỗi rename đều được xử lý.
- [ ] Tệp tạm được đồng bộ trước khi replace.
- [ ] Directory entry được đồng bộ sau replace nếu nền tảng hỗ trợ và yêu cầu durability.
- [ ] Quyền, owner, ACL và metadata cần thiết được giữ đúng.
- [ ] Recovery nhận diện temp mồ côi mà không xóa nhầm temp đang hoạt động.
- [ ] Nhiều writer có khóa hoặc version/CAS protocol đúng nghĩa.
- [ ] Multi-file update dùng manifest/generation hoặc transaction store phù hợp.
- [ ] Kiểm thử phân biệt process crash với kernel crash và power loss.
- [ ] Hợp đồng filesystem, network storage và thiết bị lưu trữ đã được xác minh.

## 17. Tự kiểm tra mức độ hiểu

1. Phân biệt atomicity và durability trong cập nhật tệp.
2. Vì sao `open(path, "w")` có thể làm mất phiên bản cũ trước khi nội dung mới hoàn tất?
3. `write()` có thể trả về ít byte hơn yêu cầu trong trường hợp nào?
4. `flush()` khác `fsync()` như thế nào?
5. Vì sao cần ghi temp cùng filesystem với tệp đích?
6. `rename()`/`os.replace()` bảo đảm điều gì đối với reader?
7. Vì sao cần `fsync()` tệp trước rename?
8. Vì sao cần đồng bộ thư mục cha sau rename?
9. Nếu tiến trình bị `SIGKILL`, dữ liệu trong page cache có thể tiếp tục được ghi không?
10. Vì sao kill tiến trình không mô phỏng đầy đủ mất điện?
11. Sau crash ở từng mốc, tệp đích và temp có thể ở trạng thái nào?
12. Checksum giúp phát hiện vấn đề gì và không giải quyết được vấn đề gì?
13. Vì sao atomic replace một tệp không tạo transaction cho nhiều tệp?
14. Hai writer cùng đọc một generation có thể gây lost update như thế nào?
15. Khi nào nên dùng WAL hoặc database thay cho atomic file replacement?
16. Những điều kiện nào cần kiểm tra khi triển khai trên Windows hoặc network filesystem?

Nếu có thể giải thích thứ tự ghi temp, fsync file, atomic replace và fsync thư mục; dự đoán trạng thái ở từng điểm crash; và thiết kế được recovery cùng kiểm thử fault injection, bạn đã nắm được cách xây dựng một thao tác cập nhật tệp có thể kiểm chứng.

## Kết luận

Ghi tệp an toàn khi tiến trình có thể dừng giữa chừng đòi hỏi nhiều lớp bảo đảm. Ghi trực tiếp vào tệp đích có thể làm mất nội dung cũ hoặc để lộ dữ liệu dở dang. Mẫu temp file, ghi hết, fsync, atomic replace và fsync thư mục tách việc chuẩn bị dữ liệu khỏi thời điểm công bố phiên bản mới. Atomic replace bảo vệ khả năng quan sát; fsync và hợp đồng của filesystem/thiết bị mới quyết định mức durability.

Recovery phải nhận diện temp mồ côi, xác minh checksum và generation, đồng thời tránh xóa nhầm dữ liệu của writer đang hoạt động. Nhiều writer cần khóa hoặc giao thức version/CAS; cập nhật nhiều tệp hoặc nhiều record thường cần manifest, WAL hoặc database. Kiểm thử phải dừng tiến trình tại từng mốc và phân biệt rõ process crash với kernel crash và mất điện. Chỉ khi các giả định, giới hạn và kết quả kiểm thử được ghi rõ, hệ thống mới có thể đưa ra cam kết an toàn ghi tệp phù hợp.
