# Temporary file

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện file tạm và vùng lưu trữ tạm trong ứng dụng, hệ điều hành, container và dịch vụ cloud; đánh giá rủi ro từ tên file dễ đoán, quyền truy cập yếu, symlink và race condition; đồng thời thiết kế cách tạo, sử dụng, chia sẻ và dọn dẹp file tạm an toàn. Bạn cũng sẽ biết cách bảo vệ dữ liệu nhạy cảm trong luồng upload, giải nén, chuyển đổi và xử lý nền, quản lý vòng đời file theo môi trường triển khai và kiểm thử trong phạm vi được phê duyệt.

## 1. Temporary file là gì?

**Temporary file** (file tạm) là tệp được tạo để hỗ trợ một thao tác trung gian và thường chỉ cần tồn tại trong một khoảng thời gian giới hạn. Ứng dụng có thể tạo file tạm khi nhận upload, giải nén archive, chuyển đổi tài liệu, tạo báo cáo, xử lý ảnh, ghép dữ liệu, tạo bản xem trước, ghi log trung gian hoặc trao đổi dữ liệu giữa các tiến trình.

File tạm có thể nằm ở nhiều nơi:

- Thư mục tạm của hệ điều hành, chẳng hạn `/tmp` hoặc `/var/tmp` trên Unix-like và thư mục được chỉ định bởi `%TEMP%`/`%TMP%` trên Windows.
- Thư mục tạm riêng của ứng dụng hoặc từng worker.
- Vùng lưu trữ staging cho upload, download hoặc xử lý file.
- Thư mục cache, spool, scratch space hoặc thư mục làm việc của thư viện.
- Volume tạm trong container, Kubernetes `emptyDir` hoặc ổ đĩa ephemeral của máy ảo.
- Thư mục tạm của function/serverless runtime.
- Vùng lưu trữ trung gian do dịch vụ chuyển đổi, antivirus hoặc hệ thống xử lý media tạo ra.

File tạm vẫn là một tài sản cần bảo vệ. Nó có thể chứa dữ liệu cá nhân, báo cáo nội bộ, nội dung upload, token, dữ liệu đã giải mã hoặc kết quả xử lý. Từ “temporary” chỉ mô tả mục đích và thời gian dự kiến; nó không bảo đảm file sẽ tự biến mất, không thể truy cập hoặc không để lại bản sao.

## 2. Vì sao file tạm thuộc attack surface?

File tạm thường được tạo tự động và nằm ngoài luồng quản lý dữ liệu chính. Một ứng dụng có thể bảo vệ database và object storage tốt nhưng vẫn để lộ bản sao trong thư mục tạm, thư mục cache, thư mục làm việc của worker hoặc ổ đĩa của container.

Các rủi ro thường gặp:

- **Tên file dễ đoán:** tiến trình khác có thể dự đoán tên và truy cập hoặc can thiệp vào file.
- **Quyền truy cập quá rộng:** file hoặc thư mục tạm cho phép user/process khác đọc, ghi hoặc thay thế nội dung.
- **Symlink và TOCTOU:** attacker thay đổi đường dẫn giữa bước kiểm tra và bước mở/ghi file.
- **Dữ liệu nhạy cảm tồn tại lâu:** file không được xóa sau khi job thất bại hoặc tiến trình bị dừng.
- **Rò rỉ qua shared storage:** nhiều tenant hoặc worker dùng chung vùng tạm mà không cách ly.
- **Path traversal:** tên file hoặc đường dẫn do client cung cấp thoát khỏi thư mục dự kiến.
- **Archive extraction:** archive chứa đường dẫn bất thường hoặc liên kết có thể ghi ra ngoài thư mục đích.
- **Lộ qua log và crash dump:** nội dung, tên file, token hoặc đường dẫn chứa thông tin nhạy cảm.
- **Tài nguyên bị tiêu thụ:** file lớn, số lượng file nhiều hoặc tiến trình tạo file liên tục làm đầy disk/inode.
- **Bản sao ngoài dự kiến:** antivirus, preview, converter, backup hoặc snapshot giữ lại nội dung trung gian.

Đánh giá file tạm cần xem ai có thể tạo, đọc, sửa, đổi tên, xóa và quan sát file; file tồn tại bao lâu; dữ liệu thuộc tenant nào; và tiến trình nào có quyền xử lý nó.

## 3. Vòng đời file tạm

Một vòng đời điển hình gồm tạo file, ghi dữ liệu, xử lý, chuyển kết quả đến nơi lưu chính thức và dọn dẹp. Mỗi bước cần có owner và điều kiện thất bại rõ ràng.

```mermaid
flowchart TD
    A[Nhận yêu cầu / upload] --> B[Kiểm tra scope và kích thước]
    B --> C[Tạo file tạm an toàn]
    C --> D[Ghi dữ liệu với quyền hạn chế]
    D --> E[Quét / parse / chuyển đổi]
    E --> F{Kết quả hợp lệ?}
    F -->|Có| G[Chuyển kết quả sang storage chính]
    F -->|Không| H[Đánh dấu lỗi và cách ly nếu cần]
    G --> I[Đóng file descriptor]
    H --> I
    I --> J[Dọn dẹp file và metadata tạm]
    J --> K[Audit và xác nhận hoàn tất]
```

Ở mỗi bước, cần xác định:

- File được tạo bởi tiến trình hoặc service account nào?
- Thư mục cha thuộc quyền sở hữu của ai và có bị tiến trình khác ghi không?
- Tên file được sinh như thế nào?
- Quyền đọc/ghi có giới hạn cho đúng owner không?
- Dữ liệu có được mã hóa khi lưu nếu cần không?
- File có thể bị mở đồng thời bởi worker khác không?
- Khi exception, timeout, process crash hoặc node restart thì ai dọn dẹp?
- Bản sao nào được tạo bởi scanner, converter, backup hoặc cache?

Không nên chỉ đặt một lệnh xóa ở cuối luồng thành công. Dọn dẹp cần được thực hiện cả khi có lỗi, timeout, hủy job hoặc tiến trình kết thúc bất thường.

## 4. Tạo file tạm an toàn

### 4.1. Dùng API tạo file tạm của nền tảng

Ưu tiên thư viện hoặc API chuẩn đã xử lý việc tạo tên duy nhất và mở file một cách an toàn. Ví dụ trong Python, module `tempfile` cung cấp `TemporaryFile`, `NamedTemporaryFile`, `TemporaryDirectory` và `SpooledTemporaryFile`.

Ví dụ dùng thư mục tạm riêng và tự động dọn dẹp:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="report-job-") as temp_dir:
    work_dir = Path(temp_dir)
    input_path = work_dir / "input.bin"
    output_path = work_dir / "output.pdf"

    input_path.write_bytes(upload_bytes)
    convert_document(input_path, output_path)
    validate_output(output_path)
    publish_result(output_path)
```

`TemporaryDirectory` giúp giới hạn file trung gian trong một thư mục có vòng đời rõ ràng và dọn dẹp khi thoát context. Trong ứng dụng thực tế, vẫn cần xử lý tiến trình bị kill, host crash, quyền của thư mục cha và dữ liệu còn nằm trong snapshot hoặc backup.

Nếu cần một file tạm có tên để tiến trình khác mở lại, dùng API như `NamedTemporaryFile` hoặc cơ chế tương đương của nền tảng. Hành vi mở lại và xóa file khác nhau giữa hệ điều hành; cần kiểm tra tài liệu thư viện cho Windows và Unix-like thay vì tự tạo tên rồi mở bằng thao tác riêng.

### 4.2. Tạo và mở file theo thao tác nguyên tử

Không dùng quy trình “kiểm tra tên chưa tồn tại, sau đó mới tạo file” bằng hai thao tác tách rời. Một tiến trình khác có thể tạo hoặc thay thế đường dẫn giữa hai bước.

Ưu tiên API tạo file độc quyền và nguyên tử (exclusive create), hoặc API temp file chuyên dụng thực hiện cả sinh tên lẫn mở file trong một thao tác an toàn. Trên các nền tảng hỗ trợ, file descriptor và thư mục cha đã được mở an toàn giúp giảm phụ thuộc vào việc tra cứu lại đường dẫn.

Không tự ghép timestamp, username, số thứ tự hoặc giá trị ngẫu nhiên yếu vào tên rồi giả định rằng tên đó không thể bị đoán. Tính duy nhất và tính khó đoán là hai thuộc tính khác nhau; API chuẩn giúp xử lý việc tạo độc quyền và tránh va chạm.

### 4.3. Quyền file và thư mục

File tạm cần quyền tối thiểu. Trên Unix-like, file nhạy cảm thường cần quyền chỉ owner đọc/ghi, ví dụ mode `0600`, và thư mục riêng thường cần quyền chỉ owner truy cập, ví dụ `0700`, tùy mô hình user/group và yêu cầu chia sẻ. Cần xem xét `umask` và quyền mặc định của thư viện.

Trên Windows, cần dùng ACL phù hợp để chỉ tài khoản dịch vụ và principal cần thiết có quyền truy cập. Không nên giả định mode POSIX được áp dụng giống hệt trên mọi filesystem hoặc runtime Windows.

Các nguyên tắc:

- Tạo thư mục làm việc riêng cho từng ứng dụng, job hoặc tenant khi phù hợp.
- Không đặt file nhạy cảm vào thư mục có quyền ghi cho mọi người dùng nếu không cần.
- Kiểm tra quyền kế thừa từ thư mục cha.
- Không chạy worker với quyền quản trị chỉ để xử lý file tạm.
- Tách quyền đọc, ghi, thực thi và xóa khi kiến trúc cho phép.
- Tránh dùng file tạm có bit thực thi hoặc chạy nội dung upload như chương trình.

## 5. Tên file và đường dẫn

Tên file do client cung cấp không nên được dùng trực tiếp làm tên file trên filesystem. Tên có thể chứa dấu phân cách đường dẫn, ký tự điều khiển, ký tự Unicode gây nhầm lẫn, phần mở rộng giả hoặc tên đặc biệt trên hệ điều hành.

Nguyên tắc:

- Sinh tên nội bộ ngẫu nhiên hoặc dùng identifier do server cấp.
- Lưu tên gốc của người dùng dưới dạng metadata riêng nếu cần hiển thị.
- Không nối trực tiếp input vào đường dẫn filesystem.
- Chuẩn hóa và xác minh path theo thư mục gốc được phép.
- Kiểm tra symlink/reparse point và đường dẫn thực tế theo API của nền tảng.
- Không dùng phần mở rộng file làm bằng chứng duy nhất về loại nội dung.
- Không cho client kiểm soát thư mục cha hoặc tên file nội bộ.

Ví dụ, file upload `../../config/app.yml` có thể chứa path traversal nếu server nối tên này vào thư mục upload. Dùng tên nội bộ do server tạo và lưu tên gốc trong metadata sẽ giảm rủi ro path traversal và va chạm.

### 5.1. Path traversal

Path traversal xảy ra khi dữ liệu đường dẫn làm ứng dụng truy cập ra ngoài thư mục được phép. Chỉ loại bỏ chuỗi `../` không đủ vì có thể tồn tại path separator khác, encoding, Unicode, symlink hoặc khác biệt chuẩn hóa giữa nền tảng.

Hãy dùng API path của hệ điều hành, xác định root directory, chuẩn hóa đường dẫn và kiểm tra kết quả vẫn nằm trong root đã cho phép. Với thao tác nhạy cảm, ưu tiên API làm việc tương đối với directory handle đã mở và không đi theo symlink ngoài ý muốn. Không dùng kiểm tra chuỗi đơn giản thay cho kiểm soát filesystem.

### 5.2. Phần mở rộng và content type

Phần mở rộng `.pdf`, `.png` hoặc `.csv` không chứng minh nội dung thực sự có định dạng đó. File có thể chứa nội dung khác, polyglot hoặc dữ liệu gây lỗi cho parser. Hãy kiểm tra định dạng bằng parser hoặc content inspection phù hợp, giới hạn kích thước và xử lý trong môi trường có quyền hạn thấp.

Không dùng tên file do client gửi để quyết định executable, interpreter hoặc chương trình chuyển đổi sẽ chạy. Chọn processor từ allowlist theo loại nội dung đã xác minh.

## 6. Symlink, hard link và TOCTOU

### 6.1. Symlink attack

Symlink là đường dẫn tham chiếu đến một file hoặc thư mục khác. Nếu ứng dụng tạo file tạm bằng tên dễ đoán trong thư mục mà user khác có thể ghi, kẻ tấn công có thể tạo symlink trước để ứng dụng vô tình ghi vào file khác mà service account có quyền truy cập.

Biện pháp giảm thiểu:

- Không tự tạo tên file tạm dễ đoán.
- Dùng API tạo file độc quyền và an toàn của nền tảng.
- Tạo file trong thư mục riêng có quyền truy cập hạn chế.
- Không đi theo symlink khi thao tác cần bảo đảm file nằm trong thư mục dự kiến.
- Dùng file descriptor hoặc directory handle để giữ tham chiếu đến đối tượng đã mở.
- Trên hệ điều hành hỗ trợ, cân nhắc các cờ/API chống follow symlink như `O_NOFOLLOW` hoặc thao tác tương đương; không tự mô phỏng bằng kiểm tra trước rồi mở sau.

### 6.2. TOCTOU race condition

TOCTOU (time-of-check to time-of-use) xảy ra khi ứng dụng kiểm tra một điều kiện tại thời điểm T1 nhưng đối tượng thay đổi trước khi sử dụng ở T2. Ví dụ, ứng dụng kiểm tra file chưa tồn tại rồi mở đường dẫn; giữa hai bước, một tiến trình khác tạo symlink cùng tên.

Giải pháp là kết hợp kiểm tra và sử dụng trong một thao tác nguyên tử hoặc làm việc qua handle đã mở. Không dựa vào `exists()` rồi mới `open()` cho file nhạy cảm. Nếu cần kiểm tra thuộc tính, hãy kiểm tra trên file descriptor/handle đang sử dụng thay vì tra cứu lại tên đường dẫn.

### 6.3. Hard link và quyền thư mục

Hard link có thể khiến nhiều đường dẫn cùng trỏ đến một inode trên filesystem hỗ trợ. Xóa một tên không nhất thiết xóa dữ liệu nếu còn hard link khác. Quyền ghi thư mục, sticky bit, ownership và chính sách filesystem ảnh hưởng đến việc user khác có thể tạo hoặc thay thế entry hay không.

Sticky bit trên thư mục dùng chung như `/tmp` giúp hạn chế việc user xóa hoặc đổi tên file của user khác trong một số điều kiện; nó không thay thế thư mục riêng, quyền file chặt chẽ hoặc API tạo file an toàn. Không nên dựa vào sticky bit để bảo vệ nội dung file nhạy cảm.

## 7. File tạm trong upload và download

Luồng upload thường ghi nội dung vào file tạm trước khi quét, xác minh, chuyển đổi hoặc đưa vào object storage. Đây là giai đoạn mà dữ liệu chưa đáng tin và có thể chứa nội dung độc hại.

Kiểm soát cần có:

- Giới hạn kích thước file, số lượng file, tổng dung lượng và thời gian upload.
- Sinh tên file nội bộ; không dùng đường dẫn hoặc tên gốc từ client làm path.
- Đặt file trong staging directory riêng, không phục vụ trực tiếp qua web server.
- Xác minh loại nội dung bằng parser hoặc signature phù hợp; không chỉ tin MIME type do client gửi.
- Quét malware hoặc dùng sandbox theo yêu cầu nghiệp vụ.
- Chuyển đổi bằng worker quyền hạn thấp, có timeout và giới hạn CPU/memory/disk.
- Không cho phép file upload được thực thi như chương trình hoặc plugin.
- Chỉ publish sang storage chính sau khi kiểm tra thành công.
- Dọn dẹp file staging khi hoàn tất hoặc thất bại.

Đối với download, file tạm được tạo khi backend tạo báo cáo, export hoặc package. Cần xác minh người yêu cầu có quyền trên dữ liệu, giới hạn kích thước, không để file export ở đường dẫn công khai có thể đoán và áp dụng thời hạn truy cập phù hợp. Nếu dùng URL ký, cần giới hạn tài nguyên, thời hạn và khả năng thu hồi theo thiết kế.

## 8. Archive extraction và file trung gian

Giải nén ZIP, TAR hoặc định dạng archive khác có thể tạo nhiều file tạm. Archive có thể chứa đường dẫn tuyệt đối, `../`, tên file đặc biệt, symlink, hard link hoặc số lượng entry rất lớn.

Các rủi ro gồm:

- **Zip Slip/path traversal:** entry ghi ra ngoài thư mục giải nén.
- **Symlink/hard-link abuse:** entry tạo liên kết đến file hoặc vị trí ngoài dự kiến.
- **Zip bomb:** kích thước sau giải nén lớn hơn nhiều so với kích thước archive.
- **File count exhaustion:** số lượng entry lớn làm cạn inode hoặc thời gian xử lý.
- **Nested archive:** archive lồng nhiều tầng làm tăng chi phí đệ quy.
- **Overwrite:** entry ghi đè file đã tồn tại hoặc file cấu hình.

Biện pháp:

- Dùng thư viện archive được duy trì và kiểm tra đường dẫn entry trước khi ghi.
- Chỉ giải nén vào thư mục riêng mới tạo, có quyền hạn chế.
- Từ chối path tuyệt đối, traversal, entry không hợp lệ và link ngoài phạm vi nếu không có nhu cầu rõ ràng.
- Giới hạn tổng kích thước sau giải nén, số entry, độ sâu archive và thời gian xử lý.
- Không ghi đè file đã tồn tại nếu không có chính sách rõ ràng.
- Chạy parser/worker trong sandbox hoặc container với quyền và tài nguyên giới hạn.
- Chỉ chuyển nội dung hợp lệ sang storage chính sau khi xác minh.

## 9. Dữ liệu nhạy cảm trong file tạm

File tạm có thể chứa dữ liệu đã giải mã hoặc dữ liệu ở dạng dễ đọc hơn bản lưu chính. Ví dụ, ứng dụng giải mã một archive, tạo PDF từ hồ sơ khách hàng hoặc ghi CSV export trước khi tải xuống. Bản tạm có thể có cùng mức nhạy cảm hoặc nhạy cảm hơn dữ liệu gốc.

Hãy phân loại nội dung trước khi ghi file. Nếu dữ liệu nhạy cảm, cần xem xét:

- Quyền file và thư mục chỉ cho tiến trình cần thiết.
- Mã hóa ở lớp storage hoặc filesystem khi phù hợp.
- Mã hóa nội dung file bằng khóa có vòng đời riêng nếu threat model yêu cầu.
- Không lưu dữ liệu nhạy cảm lâu hơn thời gian xử lý cần thiết.
- Không ghi nội dung file vào log, trace, crash report hoặc telemetry.
- Không tạo bản sao trong thư mục cache hoặc backup ngoài dự kiến.
- Giới hạn quyền truy cập vào snapshot, volume và bản backup.
- Dọn dẹp khi job hoàn tất, bị hủy hoặc hết thời hạn.

Mã hóa ổ đĩa không bảo vệ khỏi mọi tiến trình đang có quyền đọc file khi volume đã được mount. Nếu attacker có quyền của service account hoặc host, họ có thể đọc dữ liệu đang sử dụng. Vì vậy, cần kết hợp phân quyền, cách ly tiến trình, thời gian lưu giữ và quản lý khóa.

## 10. Cleanup, retention và giới hạn của secure deletion

### 10.1. Dọn dẹp bình thường

Ưu tiên context manager, `finally`, RAII hoặc cơ chế lifecycle tương đương để đóng file handle và dọn thư mục tạm ngay cả khi có exception. File descriptor cần được đóng đúng cách; việc đóng handle không tự xóa file nếu API không quy định như vậy.

Với job bất đồng bộ hoặc tiến trình có thể bị kill, cần thêm cơ chế cleanup độc lập:

- TTL hoặc expiration metadata cho từng file/job.
- Sweeper định kỳ chỉ xóa file thuộc owner và namespace được quản lý.
- Job lease hoặc trạng thái để không xóa file đang được worker sử dụng.
- Giới hạn dung lượng và quota để tránh disk exhaustion.
- Cảnh báo file quá hạn hoặc thư mục tăng trưởng bất thường.
- Quy trình cleanup khi deployment, pod hoặc worker kết thúc.

Sweeper không nên xóa file chỉ dựa trên tên hoặc tuổi nếu có thể nhầm với file khác. Cần xác minh thư mục gốc, owner, metadata job và trạng thái xử lý trước khi xóa.

### 10.2. Xóa file không đồng nghĩa dữ liệu biến mất hoàn toàn

Trên nhiều filesystem, thao tác xóa thường loại bỏ directory entry hoặc tham chiếu; dữ liệu có thể còn trong block chưa ghi đè. SSD, copy-on-write filesystem, journaling, snapshot, backup, cache và replication có thể giữ bản sao ngoài vị trí ban đầu. Vì vậy, ghi đè file nhiều lần không phải bảo đảm phổ quát rằng dữ liệu đã bị xóa an toàn.

Nếu dữ liệu có yêu cầu xóa nghiêm ngặt, hãy thiết kế từ đầu:

- Giảm tối đa dữ liệu được ghi ra file tạm.
- Dùng storage và retention policy phù hợp với mức phân loại.
- Mã hóa dữ liệu bằng khóa riêng theo job hoặc đối tượng khi cần.
- Quản lý vòng đời khóa và khả năng hủy khóa theo quy trình được phê duyệt.
- Kiểm soát snapshot, backup, replica và log liên quan.
- Dùng cơ chế sanitization/crypto-erasure được hỗ trợ và xác minh bởi nền tảng lưu trữ.

Không tuyên bố dữ liệu đã bị xóa vĩnh viễn chỉ vì ứng dụng gọi `unlink`, `remove` hoặc ghi đè file. Mức bảo đảm phụ thuộc filesystem, thiết bị, snapshot và chính sách lưu trữ.

## 11. Thư mục tạm dùng chung và cách ly tenant

Trong môi trường multi-user hoặc multi-tenant, nhiều tiến trình có thể cùng dùng thư mục tạm. Nếu không cách ly, một tenant có thể quan sát tên file, đọc dữ liệu, ghi đè hoặc gây cạn tài nguyên ảnh hưởng tenant khác.

Các nguyên tắc:

- Dùng thư mục riêng theo ứng dụng, worker hoặc tenant khi phù hợp.
- Dùng quyền owner/group/ACL rõ ràng và không cho user khác đọc file.
- Không dùng tên file chứa tenant ID hoặc user ID nếu nó tiết lộ thông tin không cần thiết.
- Không tin metadata tenant từ tên file; xác định tenant từ job record và danh tính đã xác thực.
- Giới hạn quota theo tenant và theo loại tác vụ.
- Dọn dẹp chỉ trong namespace do service sở hữu.
- Không để worker của tenant A xử lý file của tenant B do path hoặc queue reference bị sửa.
- Kiểm tra quyền khi tải file kết quả, kể cả khi biết file reference.

Nếu cần chia sẻ file giữa các worker, dùng cơ chế handoff có xác thực và metadata job rõ ràng. Chia sẻ qua một thư mục world-readable hoặc bằng cách đoán tên file không phải cơ chế phối hợp an toàn.

## 12. Container, Kubernetes và serverless

### 12.1. Container

Container có thể có filesystem layer ghi được, thư mục `/tmp` hoặc volume mount. File tạm có thể tồn tại trong writable layer cho đến khi container bị xóa, hoặc được giữ lại trong volume. Cần xác định mount nào ephemeral, mount nào persistent, quyền truy cập và cách thu hồi khi container kết thúc.

Chạy ứng dụng bằng user không đặc quyền, giới hạn writable paths, dùng read-only root filesystem nếu phù hợp và mount một vùng tạm riêng với quota. Không giả định xóa container sẽ xử lý mọi bản sao nếu dữ liệu đã được ghi vào volume, log hoặc storage ngoài.

### 12.2. Kubernetes

`emptyDir` thường có vòng đời gắn với Pod và có thể dùng storage node hoặc memory-backed volume tùy cấu hình. Cần xem xét quota, `sizeLimit`, `securityContext`, quyền volume, node-level access và hành vi khi Pod được thay thế. Memory-backed volume vẫn cần đánh giá tài nguyên và giới hạn; không tự động bảo đảm dữ liệu không thể bị quan sát bởi thành phần có quyền trên node.

Tránh mount cùng một vùng tạm ghi được vào nhiều container nếu không cần. Nếu sidecar scanner cần đọc file, xác định rõ quyền và giao thức handoff; không chia sẻ rộng hơn mức cần thiết.

### 12.3. Serverless và function runtime

Một số serverless runtime cung cấp vùng `/tmp` hoặc scratch storage có thể tồn tại qua nhiều lần gọi trong cùng một execution environment ấm. Không giả định vùng này được tạo mới cho từng request hoặc được xóa ngay sau khi handler trả về.

Ứng dụng cần tự dọn file theo job, tránh dùng tên có thể va chạm giữa invocation, không để dữ liệu của request trước được trả cho request sau và áp dụng quota. Khi dùng nhiều invocation đồng thời hoặc nhiều instance, cần xác định phạm vi chia sẻ thực tế của filesystem.

## 13. File tạm và các tiến trình phụ thuộc

File tạm thường được chuyển qua nhiều thành phần: antivirus, OCR, image converter, office document renderer, archive extractor, report generator hoặc worker queue. Mỗi thành phần có thể tạo thêm file trung gian hoặc bản sao.

Hãy lập bản đồ:

- Thành phần tạo file và vị trí tạo.
- Thành phần đọc/ghi tiếp theo và quyền cần thiết.
- Loại dữ liệu đi qua từng bước.
- File nào được giữ lại khi lỗi hoặc retry.
- Thư viện nào tự tạo cache/temp file ở nơi khác.
- Process nào có quyền thực thi hoặc mở file.
- Thành phần nào tạo log, thumbnail, preview hoặc crash dump.
- Điều kiện xóa và thời hạn retention cho từng bản sao.

Không giả định thư viện chỉ ghi vào thư mục mà ứng dụng truyền vào. Kiểm tra tài liệu và cấu hình của thư viện; nhiều công cụ có thể dùng thư mục temp mặc định của hệ điều hành. Nếu cần kiểm soát, cấu hình temp directory riêng cho tiến trình hoặc thư viện và xác minh bằng quan sát trong môi trường thử nghiệm.

## 14. Giới hạn tài nguyên và chống DoS

File tạm có thể bị lạm dụng để làm đầy disk, inode, memory hoặc worker pool. Những tác vụ như nén/giải nén, chuyển đổi PDF, xử lý ảnh và export dữ liệu thường có mức tiêu thụ không dễ dự đoán.

Kiểm soát cần có:

- Giới hạn kích thước input và output.
- Giới hạn số file, số entry archive và độ sâu lồng nhau.
- Giới hạn CPU, memory, disk, inode, thời gian và concurrency.
- Dùng streaming hoặc spooled file để tránh giữ toàn bộ nội dung lớn trong memory.
- Đặt quota theo user, tenant, job và service.
- Theo dõi dung lượng còn lại và ngưỡng cảnh báo.
- Hủy job và dọn file khi vượt giới hạn.
- Áp dụng backpressure và hàng đợi có giới hạn.
- Tách workload xử lý file nặng khỏi dịch vụ request chính.

Không chỉ kiểm tra kích thước upload. Một file nhỏ có thể giải nén hoặc chuyển đổi thành dữ liệu lớn hơn nhiều; cần giới hạn cả kích thước sau xử lý và chi phí tài nguyên.

## 15. Kiểm kê temporary file surface

Mỗi luồng tạo file tạm nên được ghi nhận như một tài sản trong file/resource attack surface inventory.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Temp flow ID | Định danh ổn định của luồng xử lý |
| Application/service | Thành phần tạo hoặc sử dụng file |
| Trigger | Upload, export, conversion, archive, cache hoặc job |
| Location | Temp directory, volume, bucket hoặc runtime scratch area |
| Owner/process identity | User, service account hoặc worker tạo file |
| Naming strategy | API tạo temp, random opaque name hoặc identifier nội bộ |
| Permissions/ACL | Quyền đọc, ghi, thực thi và xóa |
| Data classification | Loại dữ liệu và mức nhạy cảm |
| Tenant isolation | Cách phân vùng và kiểm tra quyền |
| Dependencies | Scanner, converter, archive tool, queue hoặc sidecar |
| Retention/cleanup | TTL, điều kiện xóa và cleanup owner |
| Resource limits | Size, count, CPU, memory, disk và concurrency |
| Encryption/key reference | Cơ chế bảo vệ dữ liệu và khóa nếu có |
| Monitoring | Quota, orphan files, access và cleanup failures |
| Owner/last verified | Nhóm chịu trách nhiệm và ngày xác minh |

Ví dụ bản ghi minh họa:

```yaml
temp_flow_id: DOC-CONVERT-STAGING-01
service: document-worker
trigger: user_document_conversion
location: isolated_job_temp_directory
owner_process: document-worker
naming: platform_temp_api
permissions: owner_only
data_classification: confidential
tenant_isolation: per_job_namespace
dependencies:
  - malware-scanner
  - document-converter
cleanup:
  on_success: immediate_after_publish
  on_failure: finally_and_ttl_sweeper
resource_limits:
  max_input_size: policy_defined
  max_output_size: policy_defined
  timeout: policy_defined
owner_team: document-platform-team
last_verified: 2026-11-20
```

Đây là ví dụ cấu trúc, không phải cấu hình production bắt buộc. Không ghi tên file thực chứa dữ liệu cá nhân, nội dung upload hoặc credential vào inventory nếu không cần.

## 16. Kiểm thử temporary file có kiểm soát

Kiểm thử cần xác định rõ ứng dụng, môi trường, worker, thư mục tạm, tài khoản thử nghiệm, loại dữ liệu và giới hạn dung lượng. Không tạo symlink hoặc race condition trên thư mục hệ thống hay môi trường production dùng chung nếu chưa có phê duyệt cụ thể.

Quy trình tham khảo:

1. **Xác nhận scope:** xác định service, job, temp directory/volume, owner và quyền được cấp.
2. **Quan sát tạo file:** dùng test fixture để ghi nhận nơi file được tạo, tên, quyền và process owner.
3. **Kiểm tra tính duy nhất:** xác minh ứng dụng dùng API temp an toàn, không dựa trên tên dễ đoán hoặc check-then-open.
4. **Kiểm tra permission:** xác minh user/process không liên quan không thể đọc, ghi hoặc xóa file.
5. **Kiểm tra path handling:** dùng tên file thử nghiệm có ký tự đặc biệt và đường dẫn giả để xác minh server dùng tên nội bộ và giữ file trong root.
6. **Kiểm tra symlink/race:** review code và dùng test harness cô lập để xác minh thao tác mở file nguyên tử hoặc dùng handle an toàn.
7. **Kiểm tra cleanup:** xác minh file được dọn khi thành công, lỗi, timeout, cancel và retry; kiểm tra TTL sweeper không xóa file đang dùng.
8. **Kiểm tra dữ liệu:** xác minh file tạm không chứa secret ngoài nhu cầu và không bị ghi vào log/crash report.
9. **Kiểm tra quota:** dùng file giả có kích thước và số lượng tăng dần trong giới hạn được phê duyệt.
10. **Kiểm tra multi-tenant:** xác minh worker/tenant khác không đọc hoặc sửa file ngoài namespace.
11. **Retest:** xác minh quyền, cleanup, quota và monitoring sau khắc phục.

Ưu tiên code review, permission inspection, test fixture và môi trường staging. Không cần thử ghi đè file hệ thống hoặc đọc file của user khác để chứng minh thiếu kiểm soát; có thể xác minh bằng cấu hình, quyền thư mục và test harness an toàn.

## 17. Giám sát và ứng phó sự cố

Các sự kiện cần theo dõi:

- Dung lượng temp directory tăng đột biến hoặc vượt quota.
- Số file tạm hoặc inode tăng bất thường.
- File vượt TTL hoặc orphan file không có job owner.
- Lỗi cleanup, permission denied hoặc file bị giữ mở quá lâu.
- Tiến trình không thuộc service truy cập thư mục tạm nhạy cảm.
- File được tạo với quyền rộng hoặc vị trí ngoài baseline.
- Upload/archive có kích thước sau giải nén bất thường.
- Nhiều lần thất bại khi parse/convert cùng một loại file.
- File chứa secret hoặc dữ liệu nhạy cảm xuất hiện trong log/crash dump.
- Volume, snapshot hoặc backup giữ dữ liệu sau thời hạn dự kiến.

Khi phát hiện:

1. Xác định service, host/container, job, owner và vùng lưu trữ liên quan.
2. Giới hạn hoặc tạm dừng luồng tạo file nếu có nguy cơ disk exhaustion hoặc truy cập trái phép.
3. Cô lập file nghi ngờ theo quy trình, không mở bằng công cụ không an toàn trên máy xử lý chính.
4. Bảo toàn metadata và log cần thiết mà không sao chép credential hoặc nội dung nhạy cảm không cần thiết.
5. Thu hồi quyền hoặc credential nếu có dấu hiệu truy cập trái phép.
6. Xác định bản sao trong cache, volume, snapshot, backup và converter workspace.
7. Dọn dẹp hoặc xử lý retention theo quy trình dữ liệu và incident response.
8. Sửa nguyên nhân gốc: quyền, naming, symlink, parser, quota hoặc cleanup.
9. Kiểm tra lại các worker, node và region liên quan.

Log nên ghi job ID, file reference nội bộ, kích thước, loại xử lý, kết quả, thời điểm và owner. Không ghi nội dung file hoặc secret nguyên dạng. Với file nhạy cảm, chỉ lưu hash hoặc metadata đủ để đối chiếu theo chính sách.

## 18. Ví dụ: xử lý upload tài liệu

Giả sử ứng dụng SaaS nhận PDF từ khách hàng, quét malware, tạo preview ảnh và lưu tài liệu hợp lệ vào object storage.

Luồng an toàn có thể gồm:

1. API xác thực user và kiểm tra quyền upload trong tenant.
2. Server giới hạn kích thước, số lượng và loại file được phép.
3. Server sinh tên nội bộ ngẫu nhiên và tạo file trong thư mục staging riêng của job với quyền hạn chế.
4. Upload stream được ghi vào file tạm; tên gốc chỉ lưu trong metadata đã chuẩn hóa.
5. Worker quyền hạn thấp quét và parse file trong môi trường có CPU, memory, disk và timeout giới hạn.
6. Preview được tạo trong thư mục job riêng; không cho phép converter ghi ra ngoài workspace.
7. Kết quả được xác minh rồi chuyển sang object storage theo tenant namespace và policy truy cập.
8. File staging và preview tạm được dọn ngay khi job hoàn tất; TTL sweeper xử lý trường hợp worker crash.
9. Log ghi job reference, kích thước, kết quả scan và thời gian; không ghi nội dung hoặc token.

Trong review, nhóm dùng PDF giả và tài khoản thuộc hai tenant thử nghiệm. Họ xác minh file có quyền owner-only, tên client không điều khiển path, archive/path traversal không thoát staging directory, worker không đọc file của tenant khác và cleanup hoạt động khi converter lỗi. Sau đó nhóm kiểm tra quota, orphan-file alert và trạng thái volume sau khi job kết thúc.

## 19. Những hiểu lầm thường gặp

- **“File tạm sẽ tự biến mất.”** File có thể tồn tại sau lỗi, restart hoặc trong volume/cache/snapshot.
- **“Đặt tên ngẫu nhiên là đủ.”** Cần API tạo độc quyền, quyền thư mục và thao tác chống race; tên khó đoán không thay thế ACL.
- **“Thư mục `/tmp` luôn an toàn.”** Shared temp directory có thể chứa file của nhiều user; cần quyền file và API an toàn.
- **“Sticky bit bảo vệ nội dung file.”** Nó chỉ hạn chế một số thao tác directory entry; không thay thế quyền đọc/ghi file.
- **“Xóa file là dữ liệu đã biến mất.”** Filesystem, SSD, snapshot và backup có thể giữ bản sao.
- **“File upload đã kiểm tra extension thì an toàn.”** Extension và MIME do client gửi không chứng minh nội dung.
- **“Kiểm tra path trước khi mở là đủ.”** Symlink hoặc race có thể thay đổi đối tượng giữa hai thao tác.
- **“Container xóa là hết dữ liệu.”** Volume, log, snapshot và storage ngoài có thể tồn tại lâu hơn container.
- **“Serverless `/tmp` là riêng cho từng request.”** Runtime có thể tái sử dụng execution environment qua nhiều invocation.
- **“Chỉ file upload mới cần bảo vệ.”** Export, report, converter, cache và thư viện cũng tạo file tạm.

## 20. Checklist temporary file review

- [ ] Đã liệt kê file tạm từ upload, download, export, archive, conversion, cache và thư viện chưa?
- [ ] Mỗi luồng có owner, vị trí, process identity, data classification và retention chưa?
- [ ] File được tạo bằng API an toàn, duy nhất và nguyên tử chưa?
- [ ] Tên file client có được tách khỏi tên/path nội bộ không?
- [ ] Quyền file và thư mục có giới hạn theo owner/service/tenant không?
- [ ] Có kiểm soát symlink, hard link, TOCTOU và path traversal không?
- [ ] File tạm có nằm ngoài web root và không thể thực thi như chương trình không?
- [ ] Upload/archive có giới hạn kích thước, số entry, độ sâu và thời gian xử lý không?
- [ ] Worker/converter có sandbox, quyền tối thiểu và giới hạn tài nguyên không?
- [ ] Dữ liệu nhạy cảm có được giảm thiểu, bảo vệ và không ghi vào log/crash dump không?
- [ ] Cleanup hoạt động khi thành công, lỗi, timeout, cancel và process crash không?
- [ ] TTL sweeper có xác minh owner/job và tránh xóa file đang sử dụng không?
- [ ] Shared temp area có cách ly tenant và quota không?
- [ ] Container/Kubernetes/serverless volume có vòng đời và quyền rõ ràng không?
- [ ] Snapshot, backup, cache và bản sao do thư viện tạo có được kiểm kê không?
- [ ] Có cảnh báo disk/inode, orphan file, cleanup failure và access bất thường không?
- [ ] Kiểm thử dùng file giả, test account và môi trường được phê duyệt chưa?
- [ ] Sau khắc phục đã retest quyền, cleanup, quota và trạng thái lưu trữ chưa?

## Kết luận

File tạm hỗ trợ nhiều luồng xử lý nhưng vẫn có thể chứa dữ liệu nhạy cảm và tạo đường truy cập vào filesystem. Khi tạo file bằng API an toàn, giới hạn quyền và đường dẫn, phòng chống symlink/TOCTOU, cách ly upload và worker, đặt quota, dọn dẹp theo vòng đời và theo dõi bản sao trong volume/cache/snapshot, đội ngũ có thể giảm nguy cơ rò rỉ dữ liệu, ghi đè file, leo thang quyền và cạn tài nguyên từ temporary file surface.
