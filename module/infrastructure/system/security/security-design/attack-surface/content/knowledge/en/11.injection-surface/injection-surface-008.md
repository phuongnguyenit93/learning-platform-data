# Path traversal surface

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích path traversal và xác định các điểm nhập đường dẫn trong ứng dụng, API và quy trình xử lý tệp.
- Lập bản đồ luồng từ tên tệp hoặc định danh do client gửi tới thao tác đọc, ghi, xóa, tải lên, giải nén và hiển thị.
- Nhận diện khác biệt giữa đường dẫn logic, đường dẫn tuyệt đối, đường dẫn tương đối và đường dẫn sau chuẩn hóa.
- Đánh giá rủi ro do traversal, symbolic link, archive extraction và race condition.
- Thiết kế cách truy cập tệp dựa trên định danh và thư mục gốc được kiểm soát.
- Kiểm tra đường dẫn an toàn trong phạm vi được phê duyệt bằng dữ liệu thử nghiệm.
- Phát hiện, khắc phục và theo dõi các đường dẫn có thể vượt khỏi vùng lưu trữ dự kiến.

## 1. Path traversal là gì?

**Path traversal (duyệt đường dẫn)** là lỗi xảy ra khi ứng dụng xử lý một đường dẫn do người dùng hoặc hệ thống không tin cậy kiểm soát mà không bảo đảm đường dẫn cuối cùng nằm trong vùng tài nguyên được phép. Kẻ tấn công có thể lợi dụng cách ghép, giải mã hoặc chuẩn hóa đường dẫn để truy cập tệp và thư mục ngoài phạm vi dự kiến.

Lỗi này thường xuất hiện khi ứng dụng nhận tên tệp, thư mục, đường dẫn tương đối hoặc một phần đường dẫn từ request rồi dùng trực tiếp trong thao tác đọc, ghi, tải xuống, xóa, giải nén hoặc hiển thị tệp.

Ví dụ về tình huống thiết kế rủi ro:

~~~text
GET /download?file=report.pdf
~~~

Backend nối trực tiếp giá trị file vào thư mục lưu trữ. Nếu backend không kiểm soát đường dẫn sau khi xử lý, giá trị đầu vào có thể làm đường dẫn trỏ ra ngoài thư mục dự kiến.

Một ứng dụng an toàn cần bảo đảm mọi thao tác file chỉ tác động tới tài nguyên mà người gọi được phép truy cập. Việc đường dẫn nằm trong một thư mục hợp lệ cũng chưa đủ: cần kiểm tra quyền trên tài nguyên, tenant và hành động cụ thể.

## 2. Path traversal thuộc attack surface như thế nào?

Điểm nhập đường dẫn có thể xuất hiện trong nhiều chức năng:

- Tải tệp đính kèm hoặc tài liệu.
- Xem ảnh đại diện, ảnh sản phẩm hoặc media.
- Xuất báo cáo và tải file kết quả.
- Import dữ liệu hoặc xử lý file upload.
- Xem log, template, bản dịch hoặc cấu hình.
- Quản lý tài liệu trong CMS.
- Giải nén ZIP hoặc archive.
- Tạo, đổi tên, di chuyển và xóa tệp.
- Truy cập tài nguyên thông qua API hoặc tác vụ nền.
- Xử lý đường dẫn trong webhook, queue hoặc công cụ tự động.

Một đường dẫn có thể đi qua nhiều lớp: client, reverse proxy, framework router, decoder, service nghiệp vụ, thư viện filesystem, container volume và hệ điều hành. Các lớp có thể diễn giải dấu phân cách, encoding hoặc đường dẫn khác nhau.

Vì vậy, kiểm soát phải được áp dụng ở nơi thực hiện thao tác filesystem và tại ranh giới tin cậy phù hợp. Không nên chỉ dựa vào kiểm tra ở giao diện hoặc API gateway.

## 3. Những khái niệm đường dẫn cần hiểu

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| File name | Tên tệp, không nhất thiết chứa thư mục | report.pdf |
| Relative path | Đường dẫn tương đối với thư mục gốc hoặc thư mục hiện tại | reports/2026/report.pdf |
| Absolute path | Đường dẫn bắt đầu từ gốc filesystem hoặc volume | /srv/app/files/report.pdf |
| Path separator | Ký tự phân tách thành phần đường dẫn | / hoặc \ |
| Canonical path | Đường dẫn đã được chuẩn hóa theo quy tắc hệ thống | Đường dẫn tuyệt đối đã phân giải |
| Symbolic link | Đường dẫn tham chiếu tới tệp hoặc thư mục khác | Symlink tới thư mục khác |
| Hard link | Một tên tệp khác trỏ tới cùng dữ liệu inode trên filesystem hỗ trợ | Hai tên cùng tham chiếu một inode |
| Mount point | Điểm gắn một filesystem hoặc volume vào cây thư mục | /mnt/data |
| File descriptor/handle | Tham chiếu tới tệp đã được mở bởi hệ điều hành | Handle của tệp đã xác minh |

Cùng một chuỗi đầu vào có thể được diễn giải khác nhau theo hệ điều hành, filesystem, framework hoặc thư viện. Không nên giả định rằng chỉ có một dấu phân cách hoặc một cách biểu diễn đường dẫn.

## 4. Các nguồn đầu vào đường dẫn

### 4.1. Query và path parameter

API có thể nhận tên tệp hoặc thư mục qua query string hay URL path. Ví dụ endpoint tải tài liệu nhận documentId hoặc filename.

Nếu API nhận một định danh, server nên tra cứu định danh đó trong inventory hoặc database để lấy đường dẫn do server quản lý. Tránh biến định danh do client gửi thành một đường dẫn tùy ý.

### 4.2. Request body và metadata

JSON hoặc form data có thể chứa các trường như path, directory, filename, template hoặc attachmentName. Cần xác định trường nào thực sự cần thiết và ai có quyền kiểm soát.

Các trường như tenant ID, owner ID, storage key và trạng thái nội bộ nên được xác định hoặc xác minh ở phía server.

### 4.3. HTTP header và cookie

Một số hệ thống sử dụng header hoặc cookie để chọn locale, template, file hoặc thư mục. Nếu giá trị được dùng để chọn đường dẫn, nó vẫn là đầu vào không tin cậy trừ khi được xác thực qua một cơ chế đáng tin cậy.

### 4.4. File upload

Filename do client cung cấp có thể chứa dấu phân cách, phần mở rộng giả, ký tự điều khiển hoặc cấu trúc đặc biệt. Không nên dùng trực tiếp filename gốc làm đường dẫn lưu trữ.

Server có thể tạo storage key ngẫu nhiên hoặc định danh riêng, rồi lưu filename gốc như metadata đã được xử lý.

### 4.5. Archive và file import

ZIP, TAR và các archive khác có thể chứa đường dẫn tương đối, đường dẫn tuyệt đối hoặc mục liên kết. Khi giải nén, cần kiểm tra từng entry trước khi ghi ra filesystem.

### 4.6. Dữ liệu nội bộ và hệ thống tự động

Queue message, webhook event, batch job và tác vụ đồng bộ cũng có thể mang đường dẫn. Dữ liệu do service gửi không mặc nhiên đáng tin; cần xác thực producer và kiểm tra schema, quyền, vùng lưu trữ.

## 5. Nguyên nhân thường gặp

### 5.1. Ghép chuỗi trực tiếp

Ứng dụng nối thư mục gốc với tên tệp từ request mà không chuẩn hóa và kiểm tra đường dẫn kết quả.

### 5.2. Chỉ kiểm tra chuỗi đầu vào

Một bộ lọc có thể tìm và từ chối một số chuỗi ký tự nhưng bỏ qua encoding, dấu phân cách khác hoặc cách biểu diễn tương đương. Kiểm tra chuỗi trước khi giải mã và chuẩn hóa có thể không phản ánh đường dẫn mà filesystem thực sự sử dụng.

### 5.3. Chuẩn hóa sai thứ tự

Nếu hệ thống kiểm tra trước, sau đó một lớp khác decode hoặc chuẩn hóa lại, đường dẫn có thể thay đổi sau bước kiểm tra.

### 5.4. Dùng thư mục hiện hành không cố định

Đường dẫn tương đối phụ thuộc current working directory. Nếu môi trường chạy hoặc vị trí khởi động thay đổi, ứng dụng có thể đọc hoặc ghi ở vùng không dự kiến.

### 5.5. Tin filename hoặc Content-Type từ client

Filename và Content-Type là metadata do client gửi. Chúng không chứng minh loại tệp hoặc vị trí lưu trữ an toàn.

### 5.6. Xử lý symbolic link không đầy đủ

Một đường dẫn nhìn bề ngoài nằm trong thư mục gốc vẫn có thể trỏ ra ngoài nếu một thành phần là symbolic link. Kiểm tra chuỗi đường dẫn mà không xét liên kết có thể bỏ sót ranh giới thực tế.

### 5.7. Race condition

Nếu ứng dụng kiểm tra đường dẫn, sau đó mở tệp bằng một thao tác riêng, một thành phần đường dẫn có thể bị thay đổi giữa hai bước. Đây là một dạng time-of-check to time-of-use (TOCTOU).

### 5.8. Giải nén archive không an toàn

Một entry trong archive có thể ghi ra ngoài thư mục đích nếu thư viện hoặc ứng dụng không kiểm tra đường dẫn sau khi ghép và chuẩn hóa.

## 6. Các kiểu path traversal thường gặp

### 6.1. Traversal qua đường dẫn tương đối

Đầu vào chứa thành phần điều hướng lên thư mục cha hoặc tương đương. Khi ghép với thư mục gốc, đường dẫn cuối cùng có thể thoát khỏi vùng dự kiến.

### 6.2. Đường dẫn tuyệt đối

Nếu ứng dụng chấp nhận đường dẫn tuyệt đối do client cung cấp, người gửi có thể chọn trực tiếp vị trí filesystem mà tiến trình có quyền truy cập.

### 6.3. Dấu phân cách khác nhau

Windows thường sử dụng dấu gạch chéo ngược, trong khi nhiều môi trường Unix dùng dấu gạch chéo xuôi. Một số thư viện chấp nhận cả hai dạng. Kiểm soát cần dựa trên cách nền tảng thực sự diễn giải đường dẫn.

### 6.4. Encoding và double decoding

Đường dẫn có thể được mã hóa trong URL hoặc một định dạng khác. Nếu proxy, framework và ứng dụng giải mã ở các bước khác nhau, một chuỗi bị kiểm tra ở lớp trước có thể trở thành đường dẫn khác ở lớp sau.

Cần xác định rõ thành phần nào chịu trách nhiệm decode và bảo đảm dữ liệu không bị decode nhiều lần theo cách không nhất quán.

### 6.5. Null byte và ký tự đặc biệt

Một số hệ thống cũ hoặc thư viện native có thể xử lý chuỗi kết thúc null khác với lớp ứng dụng. Ký tự điều khiển, dấu hai chấm, dấu chấm cuối hoặc tên thiết bị đặc biệt cũng có thể có ý nghĩa riêng trên một số nền tảng.

Không dựa vào một quy tắc lọc chung cho mọi hệ điều hành. Sử dụng API filesystem an toàn và kiểm tra theo nền tảng triển khai.

### 6.6. Unicode và normalization

Một số ký tự có thể có biểu diễn Unicode tương đương hoặc gây nhầm lẫn về dấu phân cách. Nếu các lớp chuẩn hóa khác nhau, kiểm tra và thao tác file có thể không nhất quán.

Chỉ chấp nhận tên hoặc định danh cần thiết; chuẩn hóa theo quy tắc đã chọn và giữ nguyên bằng chứng đầu vào khi cần điều tra.

## 7. Tác động của path traversal

### 7.1. Đọc tệp ngoài phạm vi

Nếu tiến trình có quyền đọc, traversal có thể làm lộ cấu hình, log, file tạm, dữ liệu người dùng hoặc thông tin xác thực được lưu trong tệp.

### 7.2. Ghi đè hoặc tạo tệp ngoài dự kiến

Chức năng upload, export hoặc giải nén có thể ghi vào vị trí không mong muốn nếu đường dẫn đầu ra bị kiểm soát. Tác động có thể gồm phá hỏng dữ liệu, thay đổi nội dung được phục vụ hoặc ảnh hưởng tới cấu hình.

### 7.3. Xóa hoặc di chuyển dữ liệu

Nếu endpoint hỗ trợ xóa hoặc di chuyển tệp, một lỗi kiểm soát đường dẫn có thể tác động tới tài nguyên ngoài quyền của người dùng.

### 7.4. Lộ thông tin xác thực

File cấu hình, biến môi trường được dump, log hoặc file triển khai có thể chứa token, mật khẩu hay khóa. Việc đọc được một tệp có thể mở rộng sự cố sang API, cloud hoặc hệ thống khác.

### 7.5. Tác động tới ứng dụng và hệ điều hành

Trong một số kiến trúc, ghi tệp vào thư mục được thực thi hoặc được ứng dụng tin cậy có thể gây ảnh hưởng nghiêm trọng. Khả năng này phụ thuộc quyền tiến trình, cấu hình server và vị trí ghi.

### 7.6. Vượt ranh giới tenant

Nếu đường dẫn được xây dựng từ tenant hoặc user ID do client kiểm soát, người dùng có thể tác động tới file thuộc tenant khác nếu server không kiểm tra quyền theo tài nguyên.

Mức độ nghiêm trọng phụ thuộc quyền filesystem, dữ liệu, khả năng ghi/xóa và phạm vi tenant. Không kết luận mức rủi ro chỉ từ việc một endpoint nhận trường filename.

## 8. Phân biệt path traversal với các vấn đề liên quan

| Vấn đề | Điểm khác biệt |
|---|---|
| Path traversal | Đường dẫn thoát khỏi vùng tài nguyên được phép |
| Local file inclusion (LFI) | Ứng dụng nạp hoặc diễn giải tệp cục bộ theo đầu vào; có thể liên quan traversal |
| Arbitrary file read | Người gọi đọc được tệp tùy ý trong phạm vi quyền tiến trình |
| Arbitrary file write | Người gọi ghi hoặc ghi đè tệp ngoài vùng dự kiến |
| Zip Slip | Traversal qua tên entry khi giải nén archive |
| Symlink attack | Lợi dụng symbolic link để chuyển hướng thao tác file |
| TOCTOU | Trạng thái đường dẫn thay đổi giữa lúc kiểm tra và lúc sử dụng |
| Insecure direct object reference | Truy cập đối tượng bằng ID mà thiếu kiểm tra quyền; có thể ảnh hưởng file nhưng không nhất thiết là traversal |

Một lỗi có thể kết hợp nhiều dạng. Ví dụ, endpoint tải file có thể vừa thiếu kiểm tra quyền trên document ID, vừa dùng đường dẫn lưu trữ không an toàn.

## 9. Thiết kế truy cập tệp an toàn

### 9.1. Ưu tiên định danh thay cho đường dẫn

Thay vì nhận đường dẫn tùy ý, API nên nhận một định danh tài nguyên. Server tra cứu định danh, xác minh tenant và quyền, rồi lấy storage key hoặc vị trí do server quản lý.

Ví dụ thiết kế:

~~~http
GET /v1/documents/doc-8472/download
Authorization: Bearer [redacted]
~~~

doc-8472 là định danh logic. Backend phải xác minh người dùng có quyền tải tài liệu đó trước khi mở file.

### 9.2. Thư mục gốc cố định

Mỗi chức năng nên có thư mục gốc được cấu hình rõ ràng. Không dùng current working directory hoặc đường dẫn do client gửi làm gốc.

Tách vùng upload, xử lý tạm, lưu trữ chính thức và file công khai. Chỉ mount những vùng cần thiết vào từng service.

### 9.3. Canonicalization trước khi kiểm tra containment

Nếu nghiệp vụ bắt buộc phải nhận đường dẫn tương đối, cần:

1. Xác định base directory tin cậy.
2. Decode theo đúng quy tắc giao thức đúng một lần ở ranh giới đã định.
3. Chuẩn hóa và phân giải đường dẫn theo semantics của hệ điều hành.
4. Tính đường dẫn tương đối từ base tới candidate.
5. Từ chối nếu kết quả thoát khỏi base hoặc trở thành đường dẫn tuyệt đối.
6. Xử lý symbolic link và race condition theo cơ chế filesystem phù hợp.
7. Kiểm tra quyền tài nguyên trước thao tác.

Không chỉ kiểm tra chuỗi kết quả có bắt đầu bằng tên thư mục gốc hay không. So sánh tiền tố chuỗi có thể sai khi hai thư mục có tên gần giống nhau hoặc khi có symlink.

### 9.4. Ví dụ kiểm tra containment

Ví dụ Node.js dưới đây minh họa cách kiểm tra đường dẫn đã phân giải nằm trong thư mục gốc:

~~~javascript
import path from "node:path";

function resolveInside(baseDir, suppliedPath) {
  const base = path.resolve(baseDir);
  const candidate = path.resolve(base, suppliedPath);
  const relative = path.relative(base, candidate);

  const escapesBase =
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesBase) {
    throw new Error("Path is outside the permitted directory");
  }

  return candidate;
}
~~~

Đây là minh họa cho containment logic, không phải một giải pháp hoàn chỉnh cho mọi filesystem. Nếu có symbolic link, race condition hoặc thao tác tạo tệp, cần xác minh đường dẫn thực tế và dùng API mở tệp có kiểm soát. Với tệp chưa tồn tại, cần kiểm tra thư mục cha đã phân giải trước khi tạo.

### 9.5. Tránh TOCTOU

Không nên chỉ kiểm tra một chuỗi đường dẫn rồi mở lại bằng một thao tác độc lập nếu môi trường có thể thay đổi symlink hoặc thư mục giữa hai bước.

Tùy nền tảng, có thể dùng directory handle, thao tác tương đối với file descriptor, cờ không theo symlink hoặc API tương đương để mở tệp trong một ranh giới đã xác minh. Hạn chế quyền sửa thư mục cha bởi các tiến trình không tin cậy.

## 10. Bảo vệ file upload

Upload là nguồn phổ biến của tên tệp không tin cậy.

Các nguyên tắc:

- Server tạo tên lưu trữ hoặc storage key.
- Lưu filename gốc riêng như metadata đã xử lý.
- Kiểm tra loại tệp dựa trên nội dung và chính sách, không chỉ phần mở rộng.
- Giới hạn kích thước, số lượng và tốc độ upload.
- Lưu file ngoài web root hoặc trong object storage private.
- Tách vùng quarantine khỏi vùng được phép tải xuống.
- Quét malware hoặc kiểm tra nội dung theo loại file.
- Kiểm soát quyền tải lên, xem, tải xuống và xóa.
- Không dùng filename do client cung cấp làm đường dẫn đích.

Nếu cần giữ tên gốc để hiển thị, encode tên khi đưa vào HTML và xử lý header tải xuống theo chuẩn phù hợp. Không ghép tên gốc vào filesystem path.

## 11. Bảo vệ file download và preview

### 11.1. Tra cứu tài nguyên qua database

Client gửi document ID hoặc attachment ID. Server tra cứu metadata, xác minh owner/tenant và quyền, sau đó mở file bằng storage key do server quản lý.

### 11.2. Kiểm soát quyền mỗi lần truy cập

Không coi việc biết URL hoặc ID là bằng chứng quyền. Kiểm tra quyền khi tải xuống, preview, export, chia sẻ và truy cập file thông qua API.

### 11.3. Content disposition và MIME type

Dùng MIME type đã xác định từ nội dung hoặc metadata tin cậy. Với loại file không cần render trực tiếp, cân nhắc tải xuống thay vì inline preview. Tên file trong header cần được encode đúng chuẩn để tránh header injection.

### 11.4. Signed URL

Signed URL có thể cấp quyền truy cập tạm thời tới một object. Cần giới hạn thời gian, method, object, quyền và khả năng sử dụng lại theo nhu cầu. Không đưa signed URL vào log hoặc ticket công khai.

## 12. Archive extraction và Zip Slip

Khi giải nén archive, tên entry có thể chứa đường dẫn tương đối, đường dẫn tuyệt đối hoặc cấu trúc liên kết. Nếu chương trình ghép tên entry vào thư mục đích mà không kiểm tra, tệp có thể được ghi ra ngoài vùng giải nén.

Quy trình an toàn:

1. Giới hạn kích thước archive và số lượng entry.
2. Đọc tên entry mà không ghi ra filesystem.
3. Chuẩn hóa và phân giải từng đường dẫn theo thư mục đích.
4. Từ chối entry nằm ngoài thư mục đích.
5. Từ chối hoặc xử lý riêng symlink, hard link và entry đặc biệt.
6. Giới hạn tổng kích thước sau giải nén và độ sâu thư mục.
7. Tạo file trong vùng tạm cách ly.
8. Kiểm tra kết quả và nội dung trước khi đưa vào vùng sử dụng.
9. Xóa vùng tạm theo quy trình nếu giải nén thất bại.

### 12.1. Giới hạn archive bomb

Một archive nhỏ có thể giải nén thành dữ liệu rất lớn hoặc chứa số lượng entry cực cao. Cần giới hạn tổng byte sau giải nén, tỷ lệ nén, số file, độ sâu và thời gian xử lý.

### 12.2. Không tin cấu trúc liên kết

Nếu thư viện hỗ trợ symlink hoặc hard link trong archive, cần xác định rõ có cho phép không. Mặc định nên từ chối loại entry không cần thiết cho nghiệp vụ.

## 13. Khác biệt theo hệ điều hành và filesystem

### 13.1. Windows

Cần lưu ý:

- Dấu phân cách \ và /.
- Drive letter và đường dẫn UNC.
- Tên thiết bị đặc biệt và namespace của Windows.
- Quy tắc dấu chấm hoặc dấu cách cuối tên.
- Case sensitivity khác nhau tùy filesystem.
- Reparse point và junction có thể chuyển hướng đường dẫn.

### 13.2. Linux và Unix-like

Cần lưu ý:

- Dấu phân cách /.
- Symbolic link và hard link.
- Mount point và bind mount.
- Quyền owner/group/mode.
- File descriptor và quyền truy cập của tiến trình.
- Tên tệp có thể chứa nhiều ký tự mà ứng dụng không dự kiến.

### 13.3. Container và cloud storage

Container không tự động ngăn path traversal. Nếu tiến trình có quyền đọc mount chứa secret hoặc dữ liệu khác, traversal có thể tiếp cận những vùng đó.

Object storage thường dùng object key thay vì filesystem path. Tuy nhiên, ứng dụng có thể biến key thành đường dẫn hoặc dùng prefix để phân vùng. Cần xác định semantics của key, quyền bucket/container và quy tắc tenant.

### 13.4. Case sensitivity và normalization

Hai đường dẫn khác nhau về chữ hoa/thường có thể trỏ tới cùng tài nguyên trên một filesystem nhưng là hai tài nguyên khác nhau trên filesystem khác. Không dựa vào so sánh chuỗi đơn giản nếu môi trường có semantics khác nhau.

## 14. Phòng vệ theo chiều sâu

Không có một bộ lọc đầu vào đơn lẻ nào thay thế được thiết kế truy cập file an toàn.

| Lớp | Biện pháp |
|---|---|
| API contract | Nhận resource ID, schema rõ ràng, từ chối trường không hỗ trợ |
| Authorization | Kiểm tra user, tenant, object và action |
| Path handling | Base directory cố định, canonicalization và containment |
| Filesystem | Hạn chế symlink, quyền tối thiểu và thao tác file an toàn |
| Storage | Tách vùng public/private, quarantine và temporary |
| Runtime | Chạy service với quyền filesystem tối thiểu |
| Container/cloud | Mount đúng vùng, tách workload và hạn chế quyền storage |
| Monitoring | Ghi metadata, phát hiện lỗi truy cập và hành vi bất thường |
| Testing | Unit, integration và regression test cho path handling |

### 14.1. Least privilege

Service xử lý file chỉ nên có quyền đọc hoặc ghi những thư mục cần thiết. Không chạy tiến trình với quyền quản trị hệ điều hành nếu nghiệp vụ không yêu cầu.

### 14.2. Tách vùng lưu trữ

Tách thư mục upload, file tạm, file đã kiểm duyệt và file công khai. Không cho phép file chưa kiểm tra được thực thi hoặc phục vụ trực tiếp từ vùng lưu trữ nhạy cảm.

### 14.3. Giảm thông tin lỗi

Không trả đường dẫn tuyệt đối, cấu trúc thư mục, tên mount hoặc stack trace cho người dùng. Ghi chi tiết nội bộ với quyền truy cập phù hợp và trả lỗi chung đủ để client xử lý.

### 14.4. Kiểm soát cấu hình

Rà soát volume mount, shared folder, quyền thư mục, symbolic link và thư mục tạm. Tránh mount toàn bộ filesystem hoặc thư mục chứa secret vào service chỉ cần xử lý một nhóm file.

## 15. Phát hiện và giám sát path traversal

### 15.1. Log metadata cần thiết

Có thể ghi:

- Request ID và endpoint.
- User/client/service identity.
- Resource ID và storage area.
- Loại thao tác: read, write, delete, extract.
- Kết quả validation và authorization.
- Loại lỗi filesystem.
- Thời điểm, môi trường và phiên bản.
- Số lượng hoặc kích thước file liên quan.

Không ghi nội dung file hoặc secret đầy đủ chỉ để phát hiện traversal.

### 15.2. Tín hiệu đáng chú ý

- Request có đường dẫn tuyệt đối khi API chỉ cho phép resource ID.
- Nhiều lần request bị từ chối vì containment.
- Filename có encoding hoặc dấu phân cách bất thường.
- Archive bị từ chối do entry nằm ngoài thư mục đích.
- Tiến trình truy cập thư mục không nằm trong inventory.
- Service đọc file cấu hình hoặc secret ngoài chức năng đã định.
- Lỗi filesystem tăng sau một lần triển khai.
- Tài khoản truy cập hàng loạt file ngoài mẫu sử dụng bình thường.

Một request bị từ chối không tự động là sự cố thành công. Cần phân tích tần suất, caller, endpoint, kết quả và dấu hiệu truy cập thực tế.

### 15.3. Kết hợp với endpoint detection

Với service quan trọng, có thể theo dõi filesystem access từ process, container hoặc workload identity. Đặt baseline cho các thư mục và loại file mà service cần truy cập, rồi điều tra sai lệch.

## 16. Quy trình kiểm thử có kiểm soát

Mục tiêu là xác minh đường dẫn cuối cùng, quyền và thao tác filesystem có tuân thủ ranh giới đã định hay không.

### Bước 1: Xác nhận phạm vi

Ghi rõ ứng dụng, endpoint, môi trường, tài khoản, thư mục thử nghiệm, loại thao tác và điều kiện dừng. Không mở rộng sang filesystem hoặc host khác.

### Bước 2: Xác định base directory và quyền tiến trình

Thu thập cấu hình storage, volume mount, quyền đọc/ghi và cách ứng dụng tạo đường dẫn. Xác định vùng dữ liệu giả được phép dùng.

### Bước 3: Tạo fixture an toàn

Tạo một thư mục thử nghiệm có tệp mẫu và một tệp đánh dấu bên ngoài thư mục được phép nhưng vẫn nằm trong vùng lab do nhóm kiểm thử kiểm soát. Không dùng file hệ thống, secret hoặc dữ liệu người dùng thật.

### Bước 4: Kiểm tra đầu vào hợp lệ

Xác nhận tên tệp hợp lệ, resource ID hợp lệ và các thao tác đọc/ghi được phép hoạt động đúng.

### Bước 5: Kiểm tra trường hợp biên

Dùng các chuỗi thử nghiệm vô hại để kiểm tra:

- Thành phần thư mục cha.
- Đường dẫn tuyệt đối.
- Dấu phân cách của nền tảng.
- URL encoding và double decoding.
- Unicode normalization.
- Tên tệp rỗng hoặc quá dài.
- Ký tự điều khiển và phần mở rộng không được hỗ trợ.
- Symbolic link trong thư mục lab.
- Entry archive trỏ ra ngoài thư mục đích.

Kết quả mong đợi là request không thể truy cập hoặc thay đổi tệp ngoài vùng được phép; lỗi được xử lý an toàn và có log phù hợp.

### Bước 6: Kiểm tra quyền tài nguyên

Dùng hai tài khoản và hai tập dữ liệu giả để xác nhận người dùng không thể tải, sửa hoặc xóa file của tenant khác chỉ bằng cách thay ID.

### Bước 7: Kiểm tra TOCTOU và archive

Nếu hệ thống có xử lý symlink hoặc archive, kiểm tra bằng fixture trong môi trường cô lập. Không tạo race hoặc archive quá tải trên production.

### Bước 8: Ghi bằng chứng và khắc phục

Ghi request ID, phiên bản, loại trường hợp thử, kết quả và owner. Không đưa nội dung file nhạy cảm hoặc đường dẫn host không cần thiết vào báo cáo.

## 17. Ví dụ thực tế: chức năng tải tài liệu

Một ứng dụng cho phép người dùng tải tài liệu đã lưu. API nhận trường filename và backend nối trường này vào thư mục upload.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định endpoint, thư mục lưu trữ, database metadata và quyền service.
2. **Xác định đầu vào:** ghi nhận filename, document ID, tenant và các trường client gửi.
3. **Kiểm tra thiết kế:** xác định filename có được dùng trực tiếp làm filesystem path hay không.
4. **Kiểm tra quyền:** xác minh caller có quyền tải document trong tenant của mình.
5. **Kiểm tra containment:** dùng fixture để xác nhận đường dẫn sau chuẩn hóa nằm trong vùng được phép.
6. **Kiểm tra symlink:** xác định thư mục lưu trữ có cho phép liên kết chuyển hướng ra ngoài không.
7. **Khắc phục:** thay filename bằng document ID; server tra cứu storage key do server quản lý và mở file trong vùng được kiểm soát.
8. **Giới hạn quyền:** service chỉ có quyền đọc vùng tài liệu cần thiết.
9. **Kiểm thử hồi quy:** xác nhận download hợp lệ hoạt động, file ngoài phạm vi bị từ chối và log không tiết lộ đường dẫn nội bộ.

Ví dụ này cho thấy kiểm soát đường dẫn và kiểm soát quyền tài nguyên cần được thực hiện đồng thời.

## 18. Quy trình khắc phục phát hiện

Khi xác nhận có đường dẫn vượt khỏi vùng được phép:

1. Ghi nhận endpoint, phiên bản, nguồn đầu vào và thao tác filesystem bị ảnh hưởng.
2. Xác định tài nguyên có thể đọc, ghi, xóa hoặc giải nén.
3. Đánh giá quyền của tiến trình và dữ liệu có thể tiếp cận.
4. Tạm giới hạn chức năng hoặc vùng lưu trữ theo quyết định của owner và quy trình sự cố.
5. Thay đầu vào đường dẫn tự do bằng resource ID hoặc storage key do server quản lý.
6. Áp dụng canonicalization, containment và xử lý symlink phù hợp.
7. Tách vùng lưu trữ và giảm quyền filesystem.
8. Kiểm tra log để xác định truy cập thực tế và phạm vi ảnh hưởng.
9. Xóa hoặc cách ly file không hợp lệ theo quy trình được phê duyệt.
10. Thêm regression test và xác minh sau triển khai.

Nếu có bằng chứng file nhạy cảm bị truy cập hoặc dữ liệu bị thay đổi, chuyển sang quy trình ứng phó sự cố và bảo toàn bằng chứng trước khi dọn dẹp.

## 19. Mẫu inventory cho path input

| Trường | Nội dung |
|---|---|
| Input ID | Mã điểm nhập đường dẫn |
| Application/endpoint | Ứng dụng và API/route |
| Input source | Query, path, body, header, filename hoặc archive entry |
| Operation | Read, write, delete, move, extract hoặc preview |
| Base directory | Thư mục gốc tin cậy |
| Storage type | Local filesystem, volume hoặc object storage |
| Path handling | Decode, normalize, canonicalize và containment |
| Symlink policy | Cho phép, từ chối hoặc xử lý riêng |
| Authorization | User, tenant, resource và action |
| Process permissions | Quyền đọc/ghi của service |
| Size/rate limits | Giới hạn file, archive và tần suất |
| Logging | Metadata, lỗi và masking |
| Owner | Nhóm chịu trách nhiệm |
| Evidence/review | Kết quả kiểm tra và ngày rà soát |

Ví dụ metadata minh họa:

~~~yaml
input_id: FILE-DOWNLOAD-004
application: document-service
endpoint: GET /v1/documents/{documentId}/download
input:
  type: resource_id
  client_supplied_path: false
operation: read
storage:
  type: private_object_storage
  key_source: server_side_document_record
authorization:
  check: tenant_and_document_access
path_controls:
  canonicalization: storage_adapter
  containment: enforced
  symlink_policy: not_applicable
process_permissions:
  scope: document_read_only
logging:
  raw_file_content: false
  request_id: true
owner: document-platform
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật cần phản ánh kiến trúc, cấu hình và owner đã được xác nhận.

## 20. Những sai lầm thường gặp

**Chỉ lọc một chuỗi ký tự:** encoding và cách biểu diễn đường dẫn khác nhau có thể làm bộ lọc bỏ sót. Hãy kiểm tra đường dẫn đã phân giải theo semantics của nền tảng.

**Chỉ dùng kiểm tra prefix:** so sánh chuỗi tiền tố không bảo đảm containment và có thể bị sai bởi tên thư mục gần giống hoặc symlink.

**Tin filename từ client:** tên file không phải storage key đáng tin cậy. Server nên tạo tên lưu trữ riêng.

**Chỉ kiểm tra ở frontend hoặc gateway:** các thao tác filesystem có thể được gọi qua API hoặc worker khác. Cần bảo vệ tại service thực hiện thao tác.

**Bỏ qua symbolic link:** đường dẫn có thể nằm trong thư mục gốc về mặt chuỗi nhưng trỏ ra ngoài khi filesystem phân giải.

**Kiểm tra rồi mở bằng thao tác riêng:** có thể tạo cửa sổ TOCTOU nếu đường dẫn thay đổi giữa hai bước.

**Giải nén archive trực tiếp:** entry có thể ghi ra ngoài thư mục đích hoặc làm cạn tài nguyên.

**Cho service quyền filesystem quá rộng:** lỗi nhỏ có thể dẫn tới dữ liệu lớn hơn. Hạn chế quyền đọc/ghi theo nhiệm vụ.

**Cho rằng container tự bảo vệ:** mount và quyền của process vẫn quyết định những tệp service có thể tiếp cận.

**Trả stack trace cho người dùng:** thông báo lỗi có thể tiết lộ đường dẫn, cấu trúc thư mục và thông tin môi trường.

**Chỉ kiểm thử trường hợp đọc:** upload, delete, move, preview và archive extraction có đường rủi ro khác nhau.

## 21. Checklist rà soát path traversal surface

- [ ] Đã liệt kê endpoint và chức năng có sử dụng filesystem hoặc object storage.
- [ ] Đã xác định nguồn đường dẫn từ query, path, body, header, filename và archive entry.
- [ ] API ưu tiên resource ID thay vì đường dẫn tùy ý.
- [ ] Base directory được cấu hình cố định và không phụ thuộc working directory.
- [ ] Decode và normalization được thực hiện nhất quán.
- [ ] Đường dẫn cuối được canonicalize và kiểm tra containment.
- [ ] Không chỉ dựa vào so sánh prefix chuỗi.
- [ ] Symbolic link, hard link, junction và mount point được xem xét.
- [ ] Có biện pháp giảm TOCTOU khi môi trường có thể thay đổi đường dẫn.
- [ ] File upload dùng storage key do server tạo.
- [ ] File download kiểm tra quyền trên tài nguyên và tenant.
- [ ] Archive entry được kiểm tra trước khi ghi ra filesystem.
- [ ] Có giới hạn số entry, kích thước sau giải nén và thời gian xử lý.
- [ ] File tạm và file chưa kiểm tra được cách ly.
- [ ] Service chạy với quyền filesystem tối thiểu.
- [ ] Container chỉ mount vùng cần thiết.
- [ ] Lỗi không tiết lộ đường dẫn tuyệt đối hoặc stack trace.
- [ ] Log có request ID, loại thao tác và kết quả validation.
- [ ] Có kiểm thử fixture cho path, encoding, symlink và archive.
- [ ] Regression test bao phủ read, write, delete, move và extract.
- [ ] Owner, bằng chứng và lịch rà soát được ghi nhận.

## 22. Kết luận

Path traversal surface bao gồm mọi điểm mà dữ liệu không tin cậy có thể ảnh hưởng tới đường dẫn hoặc thao tác filesystem. Rủi ro có thể xuất hiện trong tải xuống, upload, preview, import, export, giải nén archive và tác vụ nền. Encoding, khác biệt hệ điều hành, symbolic link và race condition khiến việc kiểm tra chuỗi đơn giản không đủ tin cậy.

Thiết kế an toàn nên ưu tiên resource ID và storage key do server quản lý, base directory cố định, kiểm tra quyền theo tài nguyên, canonicalization và containment tại nơi thao tác file. Kết hợp quyền filesystem tối thiểu, vùng lưu trữ cách ly, kiểm soát archive, log có cấu trúc và kiểm thử fixture giúp hạn chế phạm vi ảnh hưởng cũng như phát hiện sớm đường dẫn bất thường.

## Thuật ngữ cần nhớ

- **Path traversal:** lỗi cho phép đường dẫn thoát khỏi vùng tài nguyên được phép.
- **Canonicalization:** chuẩn hóa và phân giải đường dẫn theo quy tắc filesystem.
- **Containment:** bảo đảm đường dẫn đích nằm trong vùng gốc được phép.
- **Symbolic link:** liên kết filesystem trỏ tới một đường dẫn khác.
- **Hard link:** tên tệp bổ sung tham chiếu tới cùng dữ liệu file trên filesystem hỗ trợ.
- **TOCTOU:** race condition giữa thời điểm kiểm tra và thời điểm sử dụng tài nguyên.
- **Zip Slip:** path traversal xảy ra khi giải nén archive.
- **LFI:** tình huống ứng dụng nạp tệp cục bộ theo đầu vào không an toàn.
- **Storage key:** định danh lưu trữ do hệ thống quản lý cho một đối tượng.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết cho service hoặc người dùng.
- **Quarantine:** vùng cách ly dữ liệu chưa được xác minh hoặc xử lý.
- **Resource ID:** định danh logic được server tra cứu và kiểm tra quyền trước khi truy cập tài nguyên.

