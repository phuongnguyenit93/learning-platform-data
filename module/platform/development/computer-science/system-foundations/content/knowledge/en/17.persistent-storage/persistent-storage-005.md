# Tính nguyên tử, thứ tự ghi và độ bền sau sự cố

## 1. Vì sao dữ liệu đã ghi vẫn có thể biến mất?

Một chương trình có thể gọi `write`, nhận kết quả thành công rồi tắt máy ngay sau đó. Khi máy khởi động lại, dữ liệu vừa ghi có thể không xuất hiện, chỉ xuất hiện một phần hoặc xuất hiện cùng với metadata không nhất quán. Nguyên nhân là lời gọi ghi thường đi qua nhiều lớp đệm trước khi dữ liệu thực sự nằm trên phương tiện lưu trữ không mất dữ liệu khi mất điện.

Trong hệ thống máy tính, **lưu trữ bền vững** (persistent storage) là khả năng giữ dữ liệu qua việc tiến trình kết thúc, hệ điều hành khởi động lại hoặc mất nguồn điện, trong phạm vi bảo đảm của thiết bị và phần mềm. Để đạt được điều đó, hệ thống phải phối hợp ứng dụng, hệ điều hành, hệ thống tệp, bộ điều khiển lưu trữ và thiết bị.

Ba thuộc tính cần phân biệt:

- **Tính nguyên tử (atomicity)**: một thao tác hoặc giao dịch được quan sát như đã hoàn tất toàn bộ hoặc chưa hoàn tất, không để lộ trạng thái trung gian không hợp lệ.
- **Thứ tự ghi (write ordering)**: các thao tác ghi được đưa xuống lưu trữ theo thứ tự mà giao thức yêu cầu, để dữ liệu phụ thuộc không xuất hiện trước dữ liệu nền tảng của nó.
- **Độ bền (durability)**: sau khi hệ thống xác nhận một thao tác đã bền vững, dữ liệu vẫn tồn tại sau sự cố thuộc phạm vi cam kết.

Ba thuộc tính liên quan nhưng không thay thế nhau. Một lần ghi có thể nguyên tử nhưng chưa bền vững; dữ liệu có thể bền vững nhưng thứ tự ghi sai khiến cấu trúc không nhất quán; các block có thể được ghi đúng thứ tự nhưng một block bị ghi dở dang.

Chủ đề này thuộc chương Lưu trữ bền vững của Computer Science System Foundations. Nó kết nối bộ nhớ, hệ điều hành, hệ thống tệp, cơ sở dữ liệu và độ tin cậy để giải thích vì sao hệ thống cần flush, barrier, journal, write-ahead log và quy trình phục hồi sau crash.

## 2. Ba thuộc tính cốt lõi

### 2.1. Atomicity: không để lộ trạng thái nửa chừng

Giả sử một chương trình thay nội dung tệp cấu hình từ phiên bản A sang phiên bản B. Nếu máy mất điện giữa lúc ghi đè, tệp có thể chỉ chứa nửa đầu của B và nửa còn lại của A. Một lần đọc sau khởi động lại sẽ thấy dữ liệu pha trộn.

Một thao tác thay thế nguyên tử cần bảo đảm người đọc quan sát được phiên bản A hoặc phiên bản B, không thấy phiên bản dở dang. Một cách phổ biến là ghi B vào tệp tạm, đồng bộ tệp tạm xuống lưu trữ, rồi đổi tên tệp tạm thành tệp chính bằng thao tác rename nguyên tử trong cùng hệ thống tệp.

Atomicity là thuộc tính về trạng thái có thể quan sát. Nó không tự bảo đảm dữ liệu mới đã nằm trên phương tiện bền vững khi rename trả về; độ bền cần được xử lý riêng.

### 2.2. Write ordering: ghi dữ liệu nền trước phần tham chiếu đến nó

Giả sử một hệ thống tệp cần ghi nội dung block X rồi cập nhật metadata để trỏ đến X. Nếu metadata được lưu trước nội dung X, sau crash metadata có thể trỏ tới một block chưa được ghi đầy đủ.

Giao thức cần yêu cầu:

1. Ghi nội dung X.
2. Bảo đảm việc ghi X đã hoàn tất theo mức bền vững cần thiết.
3. Sau đó mới ghi metadata tham chiếu X.

Đây là một ràng buộc thứ tự. Nếu thiết bị hoặc hệ điều hành đổi thứ tự ghi, thứ tự trong mã nguồn không đủ để bảo đảm thứ tự trên phương tiện.

### 2.3. Durability: xác nhận chỉ sau khi dữ liệu được bảo vệ

Một chương trình có thể ghi dữ liệu vào page cache của hệ điều hành. `write()` trả về thành công chỉ thường cho biết dữ liệu đã được chấp nhận vào đường I/O, không nhất thiết đã xuống thiết bị lưu trữ không mất điện.

Khi cần cam kết bền vững, ứng dụng thường phải gọi `fsync`, `fdatasync`, API tương đương hoặc cơ chế giao dịch của cơ sở dữ liệu. Các API này yêu cầu hệ thống đẩy dữ liệu và metadata cần thiết qua các lớp đệm theo hợp đồng của nền tảng.

Nếu thiết bị báo hoàn tất trước khi dữ liệu thực sự bền vững, hoặc thiết bị có write cache dễ mất dữ liệu mà không hỗ trợ flush đúng, cam kết của phần mềm có thể bị phá vỡ. Độ bền cuối cùng phụ thuộc toàn bộ đường lưu trữ.

## 3. Đường đi của một lần ghi

Một lần ghi từ ứng dụng thường đi qua nhiều lớp:

~~~mermaid
flowchart TD
    A["Ứng dụng: write / transaction"] --> B["Thư viện và runtime"]
    B --> C["Kernel: page cache"]
    C --> D["Filesystem: metadata và journal"]
    D --> E["Block layer và driver"]
    E --> F["Controller / thiết bị"]
    F --> G["Write cache của thiết bị"]
    G --> H["Phương tiện lưu trữ không mất dữ liệu"]
~~~

Mỗi lớp có thể đệm, gom nhóm hoặc sắp xếp lại yêu cầu ghi để tăng hiệu năng. Ví dụ:

- Runtime có thể giữ dữ liệu trong buffer của tiến trình.
- Kernel có thể giữ dữ liệu trong page cache và ghi xuống sau.
- Filesystem có thể gom nhiều thay đổi metadata thành một transaction.
- Block layer có thể hợp nhất hoặc sắp xếp request để giảm seek.
- Controller hoặc SSD có thể giữ dữ liệu trong cache trước khi lập trình vào NAND.

Vì vậy, “đã ghi” có nhiều nghĩa khác nhau. Khi đọc tài liệu API hoặc thiết kế giao thức, cần xác định chính xác điểm hoàn tất: đã chép vào buffer ứng dụng, đã được kernel nhận, đã gửi đến controller, đã vào cache có bảo vệ nguồn hay đã nằm trên phương tiện bền vững.

## 4. Các loại sự cố và mô hình crash

### 4.1. Process crash

Tiến trình bị dừng do lỗi, bị kill hoặc gặp exception. Kernel và thiết bị vẫn hoạt động. Dữ liệu đã được đồng bộ xuống lưu trữ thường vẫn còn, nhưng dữ liệu chỉ nằm trong buffer của tiến trình có thể mất.

### 4.2. Kernel crash hoặc reset

Hệ điều hành dừng bất ngờ hoặc máy bị reset. Dữ liệu chỉ nằm trong page cache của kernel có thể mất. Những ghi đã được thiết bị xác nhận bền vững cần còn nguyên theo cam kết của thiết bị.

### 4.3. Power loss

Máy mất điện đột ngột. Dữ liệu trong RAM, cache volatile của controller hoặc cache volatile của ổ đĩa có thể mất. Thiết bị có power-loss protection (PLP) có thể dùng năng lượng dự phòng để hoàn tất các thao tác đang chờ hoặc bảo vệ metadata nội bộ.

### 4.4. Torn write

**Torn write** là tình huống một đơn vị ghi bị cập nhật một phần khi sự cố xảy ra. Ví dụ, một block 4 KiB có thể chỉ có một số sector mới, phần còn lại vẫn chứa dữ liệu cũ hoặc bị hỏng.

Không nên mặc định một lời gọi ghi 4 KiB luôn nguyên tử chỉ vì kích thước block logic là 4 KiB. Cần biết thiết bị, giao thức và filesystem có bảo đảm atomic write ở kích thước và điều kiện cụ thể hay không.

### 4.5. Reordering và write loss

- **Reordering**: thiết bị hoặc lớp I/O thay đổi thứ tự hoàn tất các request ghi.
- **Write loss**: thiết bị đã báo hoàn tất nhưng dữ liệu vẫn chỉ nằm trong cache volatile và mất khi mất điện.
- **Partial metadata update**: một cấu trúc metadata gồm nhiều block chỉ được cập nhật một phần.
- **Bit rot hoặc media error**: dữ liệu bị hỏng sau khi đã ghi, do lỗi phương tiện hoặc đường truyền.

Crash consistency thường tập trung vào crash và power loss trong lúc cập nhật. Các lỗi bit rot, lỗi đọc hoặc thiết bị hỏng cần thêm checksum, replication, scrubbing và cơ chế sửa chữa.

## 5. Bộ đệm ghi và cache volatile

### 5.1. Page cache của hệ điều hành

Khi ứng dụng ghi vào tệp thông thường, kernel thường sao chép dữ liệu vào page cache rồi đánh dấu các trang là dirty. Kernel có thể ghi các trang dirty xuống thiết bị sau đó theo chính sách writeback.

Điều này giúp:

- Nhiều lần ghi nhỏ được gom thành I/O lớn.
- `read()` tiếp theo có thể lấy dữ liệu từ RAM.
- Ứng dụng không phải chờ thiết bị cho mọi lần ghi.

Nhưng page cache nằm trong RAM volatile. Nếu máy mất điện trước khi dữ liệu được flush, thay đổi chưa bền vững có thể biến mất.

### 5.2. Write cache của thiết bị

Ổ đĩa và controller có thể có write cache để tăng thông lượng. Cache có thể là:

- **Volatile cache**: mất nội dung khi mất nguồn.
- **Non-volatile cache**: dùng bộ nhớ bền vững hoặc nguồn dự phòng để giữ dữ liệu qua mất điện.

Thiết bị có PLP thường có tụ điện hoặc nguồn dự phòng để hoàn tất việc ghi dữ liệu và metadata nội bộ khi nguồn chính bị mất. Không nên suy luận rằng mọi SSD enterprise hay consumer đều có PLP; cần kiểm tra thông số và cấu hình cụ thể.

### 5.3. Vì sao flush cần thiết?

Nếu ứng dụng cần biết dữ liệu đã bền vững, hệ thống phải có cách yêu cầu các lớp đệm đẩy dữ liệu xuống thiết bị và chờ thiết bị xác nhận. Nếu bỏ qua flush hoặc thiết bị không thực thi đúng hợp đồng, một lần ghi có thể biến mất sau power loss dù API cấp cao đã trả về.

## 6. Flush, FUA và write barrier

### 6.1. Flush

**Flush** là yêu cầu thiết bị đẩy các ghi trước đó trong phạm vi xác định từ cache volatile xuống phương tiện không mất dữ liệu. Ví dụ, giao thức SATA có lệnh cache flush; NVMe có lệnh Flush.

Một flush thành công chỉ có ý nghĩa nếu thiết bị và firmware thực hiện đúng đặc tả. Hệ thống cũng phải gửi flush đúng phạm vi và chờ kết quả trước khi dựa vào độ bền đó.

### 6.2. Force Unit Access (FUA)

**FUA** là cờ hoặc cơ chế yêu cầu một lệnh ghi cụ thể không được xem là hoàn tất cho đến khi dữ liệu đạt mức bền vững mà giao thức quy định, thay vì chỉ nằm trong write cache volatile. FUA và flush có ngữ nghĩa khác nhau, tùy giao thức và thiết bị hỗ trợ.

Có thể hình dung:

- Flush: yêu cầu đẩy các ghi đã xếp trước đó xuống lưu trữ bền vững.
- FUA: gắn yêu cầu bền vững với một lệnh ghi cụ thể.

Không phải mọi đường I/O hoặc thiết bị đều hỗ trợ FUA như nhau. Filesystem và block layer chọn cách phù hợp với khả năng thiết bị.

### 6.3. Write barrier và ordering constraint

**Write barrier** (rào cản ghi) là cơ chế bảo đảm các ghi trước một ranh giới được hoàn tất theo mức yêu cầu trước khi các ghi sau được phép vượt qua ranh giới đó. Trong một số hệ thống, barrier được triển khai bằng flush, FUA hoặc các cơ chế ordering của block layer.

Ví dụ, một filesystem cần ghi dữ liệu block trước rồi mới ghi metadata trỏ đến block. Barrier bảo đảm dữ liệu được đẩy xuống trước khi metadata phụ thuộc được commit.

Barrier không nhất thiết làm mọi ghi trên toàn thiết bị tuần tự hóa. Nó tạo thứ tự tại các điểm cần thiết; các ghi độc lập vẫn có thể được thực hiện song song.

### 6.4. Vì sao thứ tự trong mã nguồn chưa đủ?

CPU, compiler, kernel và thiết bị có thể sắp xếp lại các thao tác ở những lớp khác nhau. Mutex hoặc memory barrier trong RAM kiểm soát thứ tự quan sát giữa các luồng, nhưng không tự bảo đảm dữ liệu đã xuống thiết bị lưu trữ.

Để có write ordering bền vững, cần dùng API lưu trữ phù hợp, chẳng hạn ghi dữ liệu, gọi `fsync`, sau đó ghi metadata hoặc commit marker và đồng bộ tiếp. Ranh giới chính xác phụ thuộc filesystem, hệ điều hành và giao thức thiết bị.

## 7. Atomic write và giới hạn của tính nguyên tử

### 7.1. Kích thước ghi logic và vật lý

Thiết bị lưu trữ có thể trình bày logical block size 512 byte hoặc 4 KiB; physical sector có thể khác logical block. SSD có cách lập trình NAND và quản lý flash translation layer (FTL) riêng. Một lần ghi lớn có thể được chia thành nhiều đơn vị thấp hơn.

Một thiết bị có thể bảo đảm atomicity cho một số kích thước hoặc điều kiện ghi nhất định, nhưng không nên suy ra từ kích thước sector rằng mọi ghi ở kích thước đó đều atomic trong mọi tình huống. Cần xem tài liệu thiết bị, chuẩn giao thức và filesystem.

### 7.2. Atomicity của syscall

`write()` là lời gọi hệ thống để chuyển dữ liệu vào tệp hoặc thiết bị. Nó có thể trả về số byte nhỏ hơn yêu cầu, vì vậy ứng dụng phải xử lý partial write. Ngay cả khi một lần `write()` trả đủ byte, điều đó cũng không có nghĩa cả vùng dữ liệu được ghi nguyên tử hoặc bền vững sau power loss.

Atomicity của thao tác ghi đồng thời giữa nhiều tiến trình (ví dụ giới hạn atomicity của một số thao tác append) là một vấn đề khác với crash atomicity. Không được dùng bảo đảm về xen kẽ giữa các writer để suy ra bảo đảm sau sự cố.

### 7.3. Atomic rename

Trên nhiều filesystem, rename một tệp sang tên khác trong cùng filesystem là thao tác nguyên tử đối với namespace: tiến trình quan sát tên sẽ thấy trạng thái trước hoặc sau rename, không thấy một tên trỏ đến nửa nội dung.

Điều này không tự bảo đảm nội dung tệp mới đã bền vững, cũng không bảo đảm mục thư mục mới đã được lưu bền vững sau power loss. Cần đồng bộ nội dung tệp trước, thực hiện rename, rồi đồng bộ thư mục chứa tên mới nếu cần cam kết độ bền của namespace.

Rename giữa hai filesystem thường không có cùng bảo đảm nguyên tử; thao tác có thể thất bại với lỗi cross-device hoặc được thư viện mô phỏng bằng copy rồi delete. Quy trình an toàn phải biết rõ rename diễn ra trong cùng filesystem.

## 8. fsync, fdatasync và các API đồng bộ dữ liệu

### 8.1. fsync

Trên các hệ thống kiểu POSIX, `fsync(fd)` yêu cầu đồng bộ dữ liệu của tệp đã mở cùng metadata cần thiết của tệp xuống thiết bị lưu trữ theo hợp đồng của hệ điều hành và filesystem. Lời gọi thường chờ cho đến khi hệ thống báo hoàn tất hoặc trả lỗi.

`fsync` là ranh giới quan trọng giữa ghi bất đồng bộ vào page cache và yêu cầu độ bền. Tuy nhiên:

- Nó chỉ áp dụng cho file descriptor được truyền vào, không tự đồng bộ mọi tệp liên quan.
- Nó không tự bảo đảm mục thư mục chứa tên tệp đã bền vững.
- Nó không thể khắc phục thiết bị hoặc firmware báo hoàn tất sai.
- Nó có thể trả lỗi như `EIO`, `ENOSPC` hoặc lỗi thiết bị; ứng dụng phải kiểm tra kết quả.

Chi tiết chính xác khác nhau theo hệ điều hành, filesystem, mount option và loại thiết bị. Cần dùng đúng tài liệu nền tảng mục tiêu.

### 8.2. fdatasync

`fdatasync(fd)` tập trung đồng bộ dữ liệu tệp và metadata cần thiết để truy xuất dữ liệu đó, ví dụ kích thước tệp nếu thay đổi kích thước. Metadata không cần thiết cho việc đọc dữ liệu có thể không cần đồng bộ ngay.

Nó có thể giảm I/O so với `fsync` trong một số trường hợp, nhưng không phải cách bỏ qua mọi metadata. Nếu ứng dụng cần độ bền của quyền, timestamp hoặc metadata khác, cần xác định API nào đáp ứng yêu cầu.

### 8.3. O_SYNC và O_DSYNC

Một số hệ thống cung cấp cờ mở tệp như `O_SYNC` hoặc `O_DSYNC`:

- `O_SYNC`: yêu cầu các lần ghi hoàn tất với dữ liệu và metadata theo ngữ nghĩa đồng bộ của API.
- `O_DSYNC`: yêu cầu dữ liệu và metadata cần thiết để đọc lại dữ liệu được đồng bộ.

Các cờ này ảnh hưởng đến hành vi của từng lần ghi và có thể tăng độ trễ. Cần xem tài liệu nền tảng vì tên gọi, chi tiết và mức hỗ trợ không hoàn toàn giống nhau giữa các hệ thống.

### 8.4. Đồng bộ thư mục

Một thao tác tạo, xóa hoặc đổi tên tệp làm thay đổi nội dung thư mục. Nếu cần bảo đảm tên mới còn tồn tại sau power loss, ứng dụng có thể phải mở thư mục và gọi `fsync` trên file descriptor của thư mục sau khi cập nhật namespace.

Đây là điểm dễ bị bỏ sót: đồng bộ nội dung file và đồng bộ mục thư mục là hai việc khác nhau. Một file có thể chứa dữ liệu bền vững nhưng tên mới trỏ đến file đó chưa chắc đã bền vững nếu directory entry chưa được đồng bộ.

## 9. Quy trình thay thế tệp an toàn

Một mẫu phổ biến trên filesystem hỗ trợ atomic rename trong cùng filesystem:

~~~text
1. Tạo file tạm trong cùng thư mục với file đích.
2. Ghi toàn bộ nội dung mới vào file tạm.
3. Kiểm tra đã ghi đủ byte và xử lý mọi lỗi.
4. fsync(file_tam).
5. rename(file_tam, file_dich).
6. fsync(thư_mục_chứa_file_dich).
7. Chỉ sau khi các bước cần thiết thành công mới xác nhận thay thế bền vững.
~~~

Ví dụ mã giả:

~~~c
int fd = open(temp_path, O_WRONLY | O_CREAT | O_EXCL, 0600);
if (fd < 0) fail();

write_all(fd, new_data, new_length);  // xử lý partial write
if (fsync(fd) < 0) fail();
if (close(fd) < 0) fail();

if (rename(temp_path, target_path) < 0) fail();

int dirfd = open(parent_dir, O_RDONLY);
if (dirfd < 0) fail();
if (fsync(dirfd) < 0) fail();
close(dirfd);
~~~

Đây là mẫu khái niệm; mã thực tế phải xử lý cleanup file tạm, quyền truy cập, symlink, tên tệp, lỗi khi close và các chi tiết đặc thù của hệ điều hành. Với một số API, `close` có thể báo lỗi ghi trễ nên không nên bỏ qua kết quả. Nếu file tạm và file đích không ở cùng filesystem, rename có thể không có tính nguyên tử mong muốn.

### 9.1. Trạng thái sau crash

| Thời điểm crash | Trạng thái có thể quan sát sau khởi động lại |
|---|---|
| Trước khi tạo file tạm | File đích cũ vẫn còn |
| Trong khi ghi file tạm | File đích cũ vẫn còn; file tạm có thể thiếu hoặc hỏng |
| Sau fsync file tạm, trước rename | File đích cũ còn; file tạm mới đã bền vững |
| Sau rename, trước fsync thư mục | Namespace sau crash phụ thuộc bảo đảm filesystem; không nên giả định tên mới đã bền vững |
| Sau fsync thư mục thành công | File đích mới và tên mới được bảo đảm theo hợp đồng của filesystem/thiết bị |

Mục tiêu là bảo đảm file đích luôn có một phiên bản hợp lệ và ứng dụng chỉ xác nhận thành công sau ranh giới độ bền cần thiết.

## 10. Filesystem journaling

Filesystem phải duy trì nhiều cấu trúc metadata: inode, block allocation bitmap, directory entry, extent tree và các chỉ mục khác. Một thao tác tạo tệp có thể thay đổi nhiều block metadata. Nếu crash xảy ra giữa chừng, filesystem cần cách phục hồi cấu trúc.

**Journaling filesystem** ghi trước một tập thay đổi vào journal (nhật ký), rồi mới áp dụng chúng vào vị trí chính thức. Journal giúp filesystem xác định transaction nào đã commit khi khởi động lại.

### 10.1. Journal transaction

Một mô hình đơn giản:

1. Ghi các bản ghi mô tả thay đổi metadata vào journal.
2. Ghi commit record đánh dấu transaction hoàn tất.
3. Đảm bảo journal và commit record bền vững.
4. Áp dụng thay đổi vào vị trí metadata chính thức.
5. Khi an toàn, đánh dấu journal space có thể tái sử dụng.

Nếu crash trước commit record bền vững, recovery bỏ qua transaction chưa hoàn tất. Nếu crash sau commit record bền vững nhưng trước khi cập nhật metadata chính thức hoàn tất, recovery có thể replay journal.

~~~mermaid
sequenceDiagram
    participant FS as Filesystem
    participant J as Journal
    participant D as Metadata chính
    FS->>J: Ghi transaction records
    FS->>J: Ghi commit record
    Note over J: Commit được đồng bộ bền vững
    FS->>D: Áp dụng metadata
    FS->>J: Đánh dấu transaction đã checkpoint
~~~

### 10.2. Các chế độ journaling

Filesystem có thể chọn mức độ journal khác nhau:

- **Metadata journaling**: journal metadata, còn nội dung file được ghi theo đường riêng. Điều này giúp bảo vệ cấu trúc filesystem nhưng không nhất thiết bảo vệ nội dung file khỏi trạng thái ghi dở.
- **Ordered mode**: yêu cầu dữ liệu liên quan được ghi trước khi metadata commit trỏ đến dữ liệu đó. Nó giảm nguy cơ metadata trỏ đến block cũ hoặc chưa được ghi, nhưng không có nghĩa mọi nội dung file đều được journal.
- **Data journaling**: journal cả dữ liệu và metadata, tăng mức bảo vệ nhưng tốn I/O và dung lượng journal hơn.
- **Writeback mode**: metadata có thể được commit mà không chờ dữ liệu tương ứng được ghi trước; hiệu năng có thể tốt hơn nhưng sau crash có thể thấy nội dung cũ hoặc không như mong đợi.

Tên chế độ và chi tiết triển khai phụ thuộc filesystem. Không nên suy rộng hành vi của một filesystem sang mọi filesystem khác.

### 10.3. Journal bảo vệ điều gì?

Journal thường hướng đến **filesystem consistency**: cấu trúc metadata có thể được phục hồi về trạng thái hợp lệ. Nó không tự bảo đảm ứng dụng đã ghi đủ nội dung file, không thay thế `fsync` và không bảo đảm transaction nghiệp vụ gồm nhiều file hoặc nhiều dịch vụ là nguyên tử.

Ví dụ, sau crash, filesystem có thể phục hồi được inode và block bitmap nhưng nội dung một file vừa ghi vẫn cũ hoặc bị thiếu nếu ứng dụng chưa yêu cầu đồng bộ dữ liệu.

## 11. Write-ahead logging trong cơ sở dữ liệu

**Write-ahead log (WAL)** là nhật ký ghi trước, thường dùng trong cơ sở dữ liệu để bảo đảm atomicity và durability của transaction. Nguyên tắc chính:

> Log mô tả thay đổi phải được lưu bền vững trước khi page dữ liệu chứa thay đổi đó được ghi xuống vị trí chính thức.

### 11.1. Quy trình commit bằng WAL

Một transaction có thể thực hiện:

1. Tạo log record mô tả thay đổi.
2. Ghi log record vào WAL buffer.
3. Khi commit, ghi commit record.
4. Flush WAL đến vị trí commit xuống lưu trữ bền vững.
5. Sau khi flush thành công, trả xác nhận commit cho client.
6. Các data page được ghi xuống sau đó theo checkpoint hoặc chính sách buffer pool.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DB as Database
    participant L as WAL
    participant P as Data Pages
    C->>DB: BEGIN / UPDATE
    DB->>L: Append change records
    C->>DB: COMMIT
    DB->>L: Append commit record
    DB->>L: Flush through commit LSN
    L-->>DB: Durable
    DB-->>C: Commit success
    DB->>P: Write dirty pages later
~~~

**LSN (Log Sequence Number)** là vị trí hoặc số thứ tự của log record. WAL protocol thường yêu cầu log liên quan đến một page phải bền vững đến LSN cần thiết trước khi page đó được ghi ra data file. Điều này cho phép recovery biết những thay đổi nào cần redo.

### 11.2. Phục hồi redo và undo

Sau crash, database đọc log để xác định transaction:

- **Committed transaction**: có commit record bền vững; thay đổi có thể cần redo nếu data page chưa được ghi xuống.
- **Incomplete transaction**: không có commit record bền vững; thay đổi không được xem là đã commit và có thể cần undo nếu đã xuất hiện trong data page.

Một số database dùng WAL với cả redo và undo; một số dùng biến thể dựa trên shadow paging hoặc cơ chế khác. Chi tiết recovery phụ thuộc engine, nhưng ranh giới commit bền vững phải được xác định rõ.

### 11.3. Group commit

Nếu mỗi transaction đều flush WAL riêng, chi phí độ trễ có thể cao. **Group commit** gom commit record của nhiều transaction vào một lần flush. Khi flush hoàn tất, database có thể xác nhận tất cả transaction có commit record nằm trước điểm bền vững đó.

Group commit cải thiện throughput mà vẫn giữ cam kết durability nếu database chỉ trả thành công cho transaction sau khi log tương ứng đã được đồng bộ.

### 11.4. Checkpoint

**Checkpoint** là quá trình ghi các page bẩn và trạng thái recovery cần thiết xuống lưu trữ để giới hạn lượng log phải đọc sau crash. Checkpoint không có nghĩa mọi transaction đang chạy đã commit. WAL vẫn cần được giữ cho đến khi các page và metadata phụ thuộc đã an toàn theo quy tắc của engine.

## 12. Torn page và các kỹ thuật bảo vệ database

WAL bảo vệ khả năng phục hồi transaction, nhưng một data page có thể bị ghi dở khi mất điện. Nếu page 8 KiB bị ghi một nửa, một phần cũ và một phần mới có thể trộn lẫn. Database cần phát hiện hoặc sửa tình huống này trước khi áp dụng log.

### 12.1. Page checksum

Database có thể lưu checksum cùng page. Khi đọc page, engine tính lại checksum và so sánh với giá trị đã lưu. Nếu không khớp, page có thể đã bị torn hoặc hỏng.

Checksum giúp phát hiện lỗi, không tự khôi phục nội dung đúng. Để sửa, hệ thống cần bản sao, backup, full-page image trong log hoặc một cơ chế phục hồi khác.

### 12.2. Full-page image

Một số WAL ghi **full-page image** (ảnh toàn trang) của page ở lần sửa đầu tiên sau checkpoint. Nếu page bị torn, recovery có thể phục hồi toàn bộ page từ image rồi replay các log record tiếp theo.

Full-page image tăng lượng log nhưng giảm rủi ro khi một page bị ghi không nguyên tử. Engine có thể tối ưu bằng cách chỉ ghi ảnh ở những thời điểm cần thiết.

### 12.3. Doublewrite buffer

Một kỹ thuật khác là **doublewrite buffer**. Database ghi bản page đầy đủ vào một vùng staging được thiết kế để ghi an toàn, đồng bộ vùng đó, rồi mới ghi page vào vị trí cuối. Sau crash, nếu page chính bị torn, database có thể dùng bản staging còn nguyên để khôi phục.

Tên gọi và cách triển khai khác nhau giữa các engine. Doublewrite bổ sung bảo vệ cho data page; nó không thay thế WAL và không có nghĩa mỗi transaction được ghi hai lần theo cùng một cách trên mọi database.

## 13. Copy-on-write và cập nhật bằng gốc mới

**Copy-on-write (COW)** tránh ghi đè trực tiếp block đang được dùng. Thay vào đó, hệ thống ghi dữ liệu mới vào block mới, sau đó cập nhật một con trỏ hoặc root metadata để chuyển sang phiên bản mới.

Ví dụ một cấu trúc cây:

1. Cây cũ có root R0 và các node cũ.
2. Muốn thay một node, hệ thống ghi node mới và các node cha mới trên đường từ node đó đến root.
3. Đồng bộ các block mới xuống lưu trữ.
4. Cập nhật root pointer sang R1 bằng một thao tác commit có thể phục hồi.
5. Sau commit, cây mới trở thành phiên bản hiện hành; block cũ có thể được thu hồi khi không còn snapshot hoặc reader tham chiếu.

~~~mermaid
flowchart TD
    subgraph Old["Phiên bản cũ"]
        R0["Root R0"] --> A0["Node A"]
        R0 --> B0["Node B"]
    end
    subgraph New["Phiên bản mới"]
        R1["Root R1"] --> A1["Node A mới"]
        R1 --> B0
    end
    R0 -. "sau commit" .-> R1
~~~

COW được dùng trong một số filesystem, storage engine và cấu trúc dữ liệu persistent. Nó giúp người đọc nhìn thấy một root cũ hoặc root mới thay vì cấu trúc bị cập nhật nửa chừng.

Tuy nhiên, root pointer vẫn là điểm commit quan trọng. Hệ thống phải bảo đảm mọi block mới được ghi bền vững trước khi root mới trở thành root hiện hành. Nếu không, root có thể trỏ đến block chưa tồn tại hoặc bị torn. Việc cập nhật root thường cần checksum, bản sao, journal hoặc một cơ chế atomic commit phù hợp.

### 13.1. Journaling và COW

| Đặc điểm | Journaling | Copy-on-write |
|---|---|---|
| Cách cập nhật | Ghi thay đổi vào journal rồi áp dụng vào vị trí chính | Ghi phiên bản mới ở vị trí khác rồi chuyển root/pointer |
| Phục hồi | Replay hoặc bỏ transaction theo commit record | Chọn root/metadata commit hợp lệ |
| Ghi đè block cũ | Có thể ghi đè sau khi journal an toàn | Thường tránh ghi đè block đang được tham chiếu |
| Lợi ích | Phục hồi metadata hoặc transaction theo log | Snapshot và cập nhật theo phiên bản thuận tiện |
| Chi phí | Journal I/O và checkpoint | Ghi thêm node/block, thu hồi block cũ và quản lý fragmentation |

Hai kỹ thuật không loại trừ nhau. Một filesystem hoặc database có thể kết hợp journaling, COW, checksum và replication.

## 14. Tính nguyên tử của transaction và ACID

Trong cơ sở dữ liệu quan hệ, **ACID** mô tả bốn thuộc tính thường mong muốn của transaction:

- **Atomicity**: mọi thay đổi trong transaction cùng được commit hoặc bị rollback.
- **Consistency**: transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo các ràng buộc được khai báo.
- **Isolation**: các transaction đồng thời không nhìn thấy những trạng thái trung gian trái với mức cô lập được chọn.
- **Durability**: sau khi commit được xác nhận, thay đổi vẫn còn sau crash theo cam kết của database.

Atomicity và durability khác nhau. Một transaction có thể được phục hồi về trạng thái “chưa commit” sau crash, nhờ đó atomicity được giữ, nhưng nếu database đã trả commit success rồi mà dữ liệu mất thì durability đã bị vi phạm.

### 14.1. Commit record là ranh giới

Trong WAL, commit record bền vững là ranh giới để recovery phân biệt transaction đã commit. Nếu crash xảy ra trước khi commit record bền vững, transaction không được xem là đã commit, dù một số page có thể đã được ghi. Nếu crash xảy ra sau commit record bền vững, recovery phải bảo đảm thay đổi của transaction xuất hiện sau khi khởi động lại.

Vì vậy, database không nên trả thành công cho client chỉ vì commit record đã nằm trong RAM hoặc page cache. Nó phải chờ log đạt mức bền vững mà cấu hình durability cam kết.

### 14.2. Durability có thể cấu hình

Một số database cung cấp chế độ giảm đồng bộ log để tăng tốc. Ví dụ, commit có thể được xác nhận trước khi WAL được flush, hoặc dữ liệu có thể được đồng bộ theo chu kỳ. Chế độ này có thể chấp nhận mất các transaction gần nhất khi crash.

Đó là một đánh đổi rõ ràng giữa độ trễ và độ bền. Hệ thống cần chọn cấu hình theo yêu cầu nghiệp vụ: một số dữ liệu có thể tái tạo, còn giao dịch thanh toán hoặc sổ cái thường cần cam kết bền vững nghiêm ngặt hơn.

## 15. Ví dụ về thứ tự ghi và crash consistency

Giả sử một ứng dụng lưu một bản ghi mới và cập nhật chỉ mục để trỏ đến bản ghi đó. Có hai dữ liệu:

- `record`: nội dung bản ghi.
- `index`: con trỏ từ khóa đến vị trí của bản ghi.

Nếu `index` được ghi bền vững trước `record`, crash có thể để lại chỉ mục trỏ đến dữ liệu chưa được ghi. Một trình đọc sẽ tìm thấy vị trí nhưng đọc nội dung cũ hoặc không hợp lệ.

Thứ tự an toàn có thể là:

~~~text
write(record)
fsync(record_file)
write(index_update)
fsync(index_file)
acknowledge_success()
~~~

Đây là mô hình đơn giản. Nếu record và index nằm trong cùng database, WAL hoặc transaction của engine có thể bảo đảm thứ tự và atomicity hiệu quả hơn. Nếu hai tệp độc lập, cần xác định cách phục hồi khi chỉ một lần fsync thành công.

### 15.1. Bảng phân tích trạng thái

| Điểm crash | Dữ liệu có thể tồn tại | Cách phục hồi |
|---|---|---|
| Trước khi ghi record | Không có record mới | Không cập nhật index |
| Sau write record nhưng trước fsync | Record có thể mất hoặc ghi một phần | Không xem thao tác là bền vững |
| Sau fsync record, trước index | Record mới tồn tại nhưng chưa được tìm thấy qua index | Có thể tiếp tục cập nhật index hoặc dọn record mồ côi |
| Sau write index nhưng trước fsync index | Index có thể mất hoặc ở trạng thái cũ/mới tùy filesystem | Phục hồi từ log hoặc kiểm tra tính nhất quán |
| Sau fsync index | Record và index được xác nhận theo thứ tự đã chọn | Có thể xác nhận thành công theo hợp đồng |

Một giao thức tốt xác định rõ những trạng thái trung gian có thể xuất hiện và cách phục hồi từng trạng thái.

## 16. Append-only log và phát hiện bản ghi dở

Một số hệ thống lưu dữ liệu dưới dạng log chỉ nối thêm. Thay vì cập nhật record tại chỗ, chúng ghi record mới ở cuối tệp rồi dùng offset hoặc index để tìm bản ghi mới nhất.

Một record log có thể gồm:

~~~text
+----------------+----------------+----------------+------------------+
| Magic / Version| Length         | Sequence / ID  | Payload          |
+----------------+----------------+----------------+------------------+
| Checksum       | Commit marker hoặc trailer                    |
+---------------------------------------------------------------+
~~~

Khi khởi động lại, recovery quét log:

1. Kiểm tra magic, version và length.
2. Kiểm tra record có đủ byte hay không.
3. Kiểm tra checksum.
4. Xác định record có commit marker hoặc trạng thái hợp lệ theo định dạng không.
5. Dừng tại phần đuôi không hoàn chỉnh và cắt bỏ hoặc bỏ qua theo quy tắc của log.

Checksum giúp phát hiện record hỏng; length giúp nhận diện record thiếu byte. Commit marker hoặc transaction ID giúp phân biệt record đã được commit. Định dạng phải được thiết kế sao cho recovery không nhầm phần đuôi dở dang thành record hợp lệ.

`append` hoặc ghi ở cuối tệp không tự bảo đảm toàn bộ record là atomic hay durable. Ứng dụng vẫn cần xử lý partial write, đồng bộ đúng thời điểm và có quy trình scan/recovery.

## 17. Durability qua replication và giới hạn của xác nhận

Độ bền có thể được tăng bằng cách lưu bản sao trên nhiều thiết bị hoặc node. Tuy nhiên, “đã có nhiều bản sao” và “đã commit bền vững” là hai khái niệm cần gắn với giao thức.

Ví dụ, hệ thống replicated log có thể xác nhận ghi sau khi:

- Leader đã append entry vào log cục bộ.
- Một số follower đã nhận và lưu entry.
- Entry đã được commit theo quy tắc quorum hoặc consensus của hệ thống.

Một số hệ thống chỉ chờ follower nhận vào RAM, một số yêu cầu follower flush xuống storage. Mức bảo đảm khác nhau. Nếu một node báo ack trước khi ghi bền vững, mất điện đồng thời ở nhiều node có thể làm mất dữ liệu dù trước đó đã có nhiều replica nhận message.

Replication cũng không thay thế backup. Xóa nhầm, mã hóa dữ liệu độc hại hoặc lỗi logic có thể được nhân bản sang mọi replica. Backup độc lập và kiểm thử khôi phục giải quyết một lớp rủi ro khác.

## 18. Kiểm thử crash consistency

Crash consistency khó kiểm thử bằng cách chỉ chạy ứng dụng nhiều lần rồi xem kết quả cuối. Cần chủ động tạo sự cố tại các ranh giới ghi và kiểm tra trạng thái sau phục hồi.

### 18.1. Liệt kê các điểm crash

Với một giao thức cập nhật gồm nhiều bước, hãy đánh dấu điểm có thể crash:

- Trước lần ghi đầu tiên.
- Sau khi dữ liệu được ghi vào page cache.
- Sau mỗi lần flush hoặc `fsync`.
- Sau khi ghi commit marker.
- Sau khi rename hoặc cập nhật root pointer.
- Sau khi thiết bị báo hoàn tất nhưng trước khi ứng dụng nhận response.

Mỗi điểm phải có trạng thái được phép sau recovery. Ví dụ, transaction chưa commit có thể bị bỏ; transaction đã xác nhận commit phải xuất hiện đầy đủ.

### 18.2. Fault injection

Có thể dùng fault injection để:

- Dừng tiến trình tại các điểm xác định.
- Gây lỗi I/O hoặc trả partial write.
- Mô phỏng thiết bị chậm, mất kết nối hoặc trả lỗi flush.
- Cắt nguồn máy thử nghiệm hoặc reset máy ảo ở thời điểm có ghi.
- Khởi động lại filesystem/database và kiểm tra recovery.

Kill tiến trình chỉ kiểm tra một phần mô hình lỗi. Nó không mô phỏng đầy đủ power loss vì kernel và thiết bị vẫn có thể tiếp tục flush dữ liệu sau khi tiến trình chết. Muốn kiểm tra power-loss behavior cần môi trường thử nghiệm phù hợp và thiết bị có thể kiểm soát nguồn hoặc fault model.

### 18.3. Kiểm tra bất biến

Sau mỗi lần phục hồi, không chỉ kiểm tra “file có tồn tại” mà cần kiểm tra bất biến:

- Không có index trỏ đến record không tồn tại.
- Không có hai bản ghi cùng định danh nếu giao thức yêu cầu duy nhất.
- Mỗi transaction đã xác nhận commit có đầy đủ hiệu ứng.
- Transaction chưa commit không để lại hiệu ứng nghiệp vụ nhìn thấy.
- Checksum và cấu trúc page/log hợp lệ.
- Filesystem có thể mount và metadata không bị hỏng.

Nên chạy nhiều lần với các vị trí crash khác nhau, vì một lịch ghi cụ thể có thể che giấu lỗi ordering.

## 19. Xử lý lỗi đồng bộ và xác nhận commit

Một lỗi quan trọng là bỏ qua kết quả của `fsync`, `fdatasync`, `close` hoặc thao tác flush. Một lần ghi trước đó có thể đã được chấp nhận nhưng lỗi chỉ được báo khi hệ thống thực hiện writeback.

Quy tắc thực hành:

1. Kiểm tra số byte trả về từ mọi lần ghi; lặp lại khi chỉ ghi được một phần và xử lý lỗi.
2. Kiểm tra kết quả đồng bộ dữ liệu.
3. Nếu đồng bộ trả lỗi, không xác nhận thao tác đã bền vững.
4. Giữ đủ thông tin để báo lỗi và phục hồi; không âm thầm coi transaction đã thành công.
5. Xem xét rằng sau một lỗi I/O, trạng thái lưu trữ có thể không rõ ràng; cần recovery hoặc kiểm tra trước khi tiếp tục ghi.

Một số hệ thống có thể trả lỗi trễ ở lần đồng bộ hoặc đóng file descriptor, do đó chỉ kiểm tra `write()` là chưa đủ. Cách xử lý cụ thể phụ thuộc API và hệ điều hành.

## 20. Mức độ bền vững và đánh đổi hiệu năng

Độ bền vững không phải lúc nào cũng là lựa chọn nhị phân. Hệ thống có thể cung cấp các mức cam kết khác nhau:

| Mức | Ví dụ | Rủi ro còn lại |
|---|---|---|
| Chỉ nhận vào buffer ứng dụng | Ghi vào buffer của runtime | Mất khi tiến trình crash |
| Kernel đã nhận dữ liệu | Ghi vào page cache | Mất khi kernel crash hoặc power loss trước writeback |
| Thiết bị đã nhận ghi vào cache volatile | Controller xác nhận ghi nhưng cache không có PLP | Có thể mất khi mất nguồn |
| Thiết bị xác nhận bền vững | Flush/FUA thành công theo hợp đồng | Vẫn có thể mất do lỗi phần cứng vượt mô hình hoặc firmware sai |
| Nhiều replica đã commit | Consensus/quorum theo cấu hình | Phụ thuộc số replica, nơi flush và failure domain |
| Có backup độc lập | Backup ở hệ thống hoặc vùng lỗi khác | Phụ thuộc thời điểm backup và khả năng restore |

Đồng bộ quá thường xuyên có thể làm giảm throughput vì mỗi flush tạo ranh giới chờ. Các kỹ thuật như group commit, batching, write combining và checkpoint giúp giảm chi phí mà vẫn giữ hợp đồng độ bền.

Khi thiết kế, hãy xác định dữ liệu nào cần bền vững trước khi phản hồi người dùng, dữ liệu nào có thể ghi trễ, và khoảng mất dữ liệu tối đa mà nghiệp vụ chấp nhận. Không nên giảm durability mặc định mà không hiểu hệ quả.

## 21. Những lỗi thiết kế thường gặp

| Cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi `write()` thành công là dữ liệu đã bền vững | Dữ liệu còn trong page cache và mất khi crash | Dùng `fsync` hoặc cơ chế commit phù hợp |
| Giả định sector hoặc page write luôn atomic | Torn write làm hỏng dữ liệu hoặc metadata | Dựa vào bảo đảm atomic write thực tế; dùng checksum/WAL/COW |
| Ghi metadata trỏ đến block trước khi block bền vững | Metadata trỏ đến nội dung cũ hoặc chưa có | Thiết lập write ordering và barrier |
| Chỉ fsync file sau atomic rename | Directory entry có thể chưa bền vững | Đồng bộ file trước rename và thư mục sau rename |
| Nghĩ journal bảo vệ toàn bộ nội dung file | Metadata hợp lệ nhưng dữ liệu ứng dụng có thể cũ/thiếu | Hiểu chế độ journaling và đồng bộ dữ liệu cần thiết |
| Trả commit success trước khi WAL bền vững | Transaction đã xác nhận có thể mất sau crash | Flush log đến commit record trước khi ack |
| Bỏ qua lỗi fsync/close | Không phát hiện writeback hoặc thiết bị lỗi | Kiểm tra và xử lý mọi kết quả I/O |
| Dùng mutex/memory barrier để thay storage flush | Thứ tự RAM đúng nhưng dữ liệu chưa bền vững | Dùng primitive lưu trữ cho ordering và durability |
| Xem replication là backup | Lỗi logic hoặc xóa nhầm lan sang replica | Duy trì backup độc lập và kiểm thử restore |
| Chỉ thử process kill để chứng minh power-loss safety | Không kiểm tra cache thiết bị và mất nguồn | Dùng fault model và thử nghiệm power-loss phù hợp |

## 22. Quy trình thiết kế cập nhật bền vững

Khi xây dựng một thao tác lưu trữ quan trọng, hãy trả lời lần lượt:

1. Trạng thái hợp lệ trước và sau thao tác là gì?
2. Nếu crash sau từng bước, trạng thái nào có thể xuất hiện?
3. Đâu là điểm commit hoặc marker xác định thao tác đã hoàn tất?
4. Các dữ liệu nào phải được ghi trước dữ liệu nào?
5. Đơn vị ghi nào có thể bị torn và làm sao phát hiện?
6. API nào đồng bộ dữ liệu, metadata và directory entry?
7. Thiết bị có write cache volatile, flush/FUA và PLP ra sao?
8. Recovery sẽ redo, undo, replay journal hay chọn root nào?
9. Ứng dụng chỉ xác nhận thành công sau ranh giới durability nào?
10. Có thể kiểm thử crash ở các ranh giới đó và kiểm tra bất biến nào?

Hãy viết rõ hợp đồng trong tài liệu API. Ví dụ, “thành công” có thể có nghĩa dữ liệu đã được ghi vào buffer, đã được broker nhận, đã commit trên một node hoặc đã được flush trên quorum. Các mức này không tương đương.

## 23. Tự kiểm tra

1. Atomicity, write ordering và durability khác nhau thế nào?
2. Vì sao `write()` trả về đủ byte vẫn chưa chứng minh dữ liệu đã bền vững?
3. Page cache và device write cache có vai trò gì?
4. Torn write là gì và vì sao kích thước logical sector không đủ để chứng minh atomicity?
5. Flush và FUA khác nhau ở điểm nào?
6. Vì sao memory barrier không thay thế write barrier hoặc `fsync`?
7. Vì sao thay thế tệp an toàn cần đồng bộ cả file và thư mục?
8. Journaling filesystem bảo vệ điều gì và không bảo vệ điều gì?
9. WAL cần ghi log trước data page vì lý do nào?
10. Commit record bền vững có ý nghĩa gì đối với recovery?
11. Full-page image và doublewrite buffer giúp xử lý torn page như thế nào?
12. Copy-on-write cần bảo vệ root pointer ra sao?
13. Vì sao replication không thay thế backup?
14. Vì sao kill tiến trình không mô phỏng đầy đủ power loss?

**Gợi ý trả lời:** Atomicity ngăn trạng thái nửa chừng; ordering giữ thứ tự phụ thuộc; durability giữ dữ liệu sau sự cố; `write()` có thể chỉ cập nhật page cache; page cache nằm trong RAM còn device cache nằm ở controller/thiết bị; torn write cập nhật một phần đơn vị ghi; flush đẩy ghi trước đó khỏi cache volatile còn FUA gắn yêu cầu bền vững với một lệnh ghi; memory barrier điều khiển thứ tự bộ nhớ chứ không lưu trữ; file fsync bảo vệ nội dung còn directory fsync bảo vệ namespace; journaling chủ yếu phục hồi cấu trúc metadata theo chế độ; WAL phải bền vững trước data page để recovery có log redo/undo; commit record phân định transaction đã commit; full-page image/doublewrite có thể khôi phục page nguyên vẹn; COW phải ghi block mới trước khi chuyển root; replication có thể nhân bản lỗi logic; process kill vẫn để kernel và thiết bị hoạt động.

## 24. Kết luận

Lưu trữ bền vững đòi hỏi hệ thống phân biệt rõ tính nguyên tử, thứ tự ghi và độ bền sau sự cố. Một lần `write()` thành công có thể chỉ mới đưa dữ liệu vào page cache; flush, FUA, barrier và các API như `fsync` tạo ranh giới đồng bộ theo hợp đồng của hệ điều hành và thiết bị. Filesystem journaling giúp phục hồi metadata, còn database WAL bảo đảm log commit bền vững trước khi data page được ghi; copy-on-write tạo phiên bản mới rồi chuyển root sau khi dữ liệu mới an toàn. Để hệ thống phục hồi đúng, cần xác định điểm commit, xử lý torn write, kiểm tra lỗi I/O và kiểm thử crash tại từng ranh giới. Độ bền là cam kết xuyên suốt từ ứng dụng đến phần cứng, không chỉ là thuộc tính của một lời gọi ghi đơn lẻ.
