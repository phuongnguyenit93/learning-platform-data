# Path input

Ứng dụng thường phải đọc, ghi, tải lên, tải xuống hoặc giải nén tệp. Những thao tác này cần một đường dẫn để xác định vị trí dữ liệu trên hệ thống tệp hoặc kho lưu trữ. Đường dẫn có thể đến từ URL, tham số API, tên tệp do người dùng gửi, cấu hình, dữ liệu trong cơ sở dữ liệu hoặc metadata của một archive.

**Path input (đầu vào đường dẫn)** là mọi giá trị có thể ảnh hưởng đến đường dẫn mà ứng dụng hoặc tiến trình sử dụng để truy cập tài nguyên. Giá trị đó có thể là đường dẫn đầy đủ, đường dẫn tương đối, tên tệp, thư mục, tên object hoặc một phần của đường dẫn được ghép từ nhiều thành phần. Khi một phần dữ liệu do bên ngoài kiểm soát được dùng để chọn vị trí tệp, nó phải được xem là dữ liệu không đáng tin cậy.

Path input là một phần quan trọng của input attack surface vì lỗi xử lý đường dẫn có thể khiến ứng dụng đọc, ghi, ghi đè hoặc xóa tài nguyên ngoài phạm vi dự kiến. Rủi ro không chỉ xuất hiện ở endpoint tải tệp. Nó còn có thể nằm trong chức năng xem trước, import/export, giải nén, tạo báo cáo, phục vụ nội dung tĩnh, xử lý template, backup và tác vụ nền.

## 1. Đường dẫn và cách ứng dụng sử dụng chúng

Đường dẫn là chuỗi hoặc cấu trúc định danh vị trí của tệp hay thư mục. Một đường dẫn có thể được biểu diễn theo dạng tuyệt đối hoặc tương đối.

- **Đường dẫn tuyệt đối:** mô tả vị trí từ gốc của hệ thống tệp hoặc từ một gốc được xác định rõ, ví dụ /srv/app/data/report.pdf trên hệ Unix hoặc đường dẫn bắt đầu bằng ký hiệu ổ đĩa trên Windows.
- **Đường dẫn tương đối:** được diễn giải dựa trên thư mục làm việc hoặc thư mục gốc đã chọn, ví dụ reports/2026/report.pdf.
- **Tên tệp:** một thành phần cuối của đường dẫn, ví dụ report.pdf.
- **Đường dẫn phân cấp:** gồm nhiều thành phần thư mục và tên tệp.
- **Đường dẫn logic:** tên hoặc ID do ứng dụng định nghĩa, sau đó được ánh xạ sang vị trí lưu trữ thực tế.

Một ứng dụng an toàn nên ưu tiên đường dẫn logic hoặc định danh tài nguyên do máy chủ quản lý. Client có thể gửi file ID; máy chủ tra cứu metadata và lấy storage key nội bộ. Cách này giảm việc phải tin một đường dẫn tùy ý từ client.

### 1.1. Path input xuất hiện ở đâu?

Các nguồn phổ biến:

| Nguồn | Ví dụ | Vì sao cần kiểm soát |
|---|---|---|
| URL hoặc API | Route download có filename | Client có thể thay đổi segment hoặc encoding |
| Form upload | Tên tệp gốc trong multipart request | Tên tệp có thể chứa ký tự đặc biệt hoặc trùng tên |
| Request body | Trường path, folder hoặc destination | Dữ liệu có thể chọn vị trí đọc/ghi |
| Archive | Tên entry trong ZIP hoặc TAR | Entry có thể chứa đường dẫn tương đối hoặc tuyệt đối |
| Cấu hình | Thư mục export hoặc template path | Cấu hình có thể bị sửa hoặc kế thừa từ nguồn không tin cậy |
| Cơ sở dữ liệu | Storage key hoặc tên tệp đã lưu | Dữ liệu cũ có thể được tạo từ phiên bản có lỗi |
| Tác vụ nền | Đường dẫn trong hàng đợi hoặc message | Producer khác có thể gửi giá trị ngoài dự kiến |
| Tích hợp bên ngoài | Tên tệp từ SaaS hoặc hệ thống đối tác | Quy tắc đường dẫn có thể khác nền tảng nội bộ |

Không nên cho rằng dữ liệu đã nằm trong database hoặc message queue là đáng tin. Nguồn gốc và quy trình ghi dữ liệu vẫn cần được xem xét.

### 1.2. Những chức năng thường tiêu thụ path input

- Đọc hoặc tải tệp.
- Ghi, đổi tên, di chuyển hoặc xóa tệp.
- Upload và lưu tệp đính kèm.
- Giải nén archive.
- Import dữ liệu từ thư mục hoặc gói nén.
- Export báo cáo và backup.
- Tạo file tạm hoặc cache.
- Phục vụ static file.
- Nạp template, plugin hoặc cấu hình.
- Xử lý ảnh, video, tài liệu và font.
- Ghi log hoặc lưu kết quả xử lý.

Khi lập inventory, cần tìm cả thao tác đọc và ghi. Đọc nhầm tệp có thể làm lộ bí mật; ghi nhầm tệp có thể ghi đè dữ liệu, thay đổi cấu hình hoặc ảnh hưởng đến hoạt động của dịch vụ.

## 2. Path input tạo ra rủi ro như thế nào?

Một giá trị đường dẫn có thể đi qua nhiều bước trước khi được hệ điều hành sử dụng:

~~~mermaid
flowchart LR
  client["Client / file / archive"] --> input["Path input"]
  input --> decode["Decode và parse"]
  decode --> normalize["Normalize / resolve"]
  normalize --> check["Validation và authorization"]
  check --> operation["Read / write / extract / delete"]
  operation --> fs["Filesystem hoặc object storage"]
~~~

Rủi ro có thể xuất hiện nếu:

- Giá trị được giải mã hoặc chuẩn hóa khác nhau ở các lớp.
- Ứng dụng ghép chuỗi mà không kiểm tra kết quả cuối.
- Kiểm tra chỉ dựa trên chuỗi ban đầu.
- Đường dẫn trỏ qua symlink hoặc reparse point.
- Quyền của tiến trình quá rộng.
- Tài nguyên được kiểm tra rồi bị thay đổi trước khi thao tác.
- Archive chứa entry có đường dẫn thoát khỏi thư mục giải nén.
- Tên tệp được dùng lại ở nhiều tenant hoặc thư mục mà không có phân tách.

Một kiểm tra đầu vào đơn lẻ không đủ bảo vệ toàn bộ thao tác. Cần kết hợp xác thực dữ liệu, xác minh quyền, containment của đường dẫn, API filesystem an toàn và quyền hệ điều hành tối thiểu.

## 3. Path traversal

**Path traversal** là lỗi cho phép dữ liệu đường dẫn làm ứng dụng truy cập ra ngoài thư mục hoặc vùng tài nguyên đã định. Lỗi thường xuất hiện khi ứng dụng nối trực tiếp dữ liệu client vào đường dẫn hoặc chỉ lọc một số chuỗi đặc biệt.

Ví dụ một endpoint có ý định chỉ tải tệp trong thư mục public-files:

~~~text
GET /download/{filename}
~~~

Nếu ứng dụng ghép filename vào thư mục gốc mà không xác minh đường dẫn sau khi phân giải, một giá trị có thành phần thư mục cha như ../ có thể khiến kết quả nằm ngoài thư mục dự kiến.

Ví dụ minh họa đường dẫn:

~~~text
Root được phép: /srv/app/public-files
Đường dẫn tương đối: reports/summary.pdf
Đường dẫn không hợp lệ: ../../outside/config.yml
~~~

Mục tiêu của kiểm soát là bảo đảm đối tượng cuối cùng được mở vẫn nằm trong vùng được phép và người dùng có quyền truy cập đối tượng đó.

### 3.1. Vì sao lọc ../ không đủ?

Chỉ tìm và xóa một chuỗi như ../ là biện pháp yếu vì:

- Hệ điều hành có thể dùng dấu phân cách khác.
- URL có thể chứa percent-encoding.
- Một thành phần có thể giải mã trước, thành phần khác giải mã sau.
- Có thể có nhiều dạng biểu diễn tương đương.
- Đường dẫn có thể chứa segment hiện tại hoặc thư mục cha theo cách parser hiểu.
- Symlink có thể đưa đường dẫn ra ngoài vùng gốc dù chuỗi không có ../.
- Kiểm tra chuỗi trước khi ghép không chứng minh đường dẫn cuối an toàn.

Thay vì blacklist một số chuỗi, hãy giới hạn dữ liệu theo định dạng nghiệp vụ, chuẩn hóa bằng API phù hợp và xác minh đường dẫn đã phân giải nằm trong thư mục gốc được phép.

### 3.2. Đường dẫn tuyệt đối và đường dẫn tương đối

Nếu chức năng chỉ cần một tên tệp hoặc một đường dẫn tương đối bên trong vùng cố định, không nên chấp nhận đường dẫn tuyệt đối do client cung cấp. Đường dẫn tuyệt đối có thể chọn một vị trí bất kỳ mà tiến trình có quyền truy cập.

Đối với đường dẫn tương đối, cần xác định rõ thư mục gốc, phân giải đường dẫn dựa trên gốc đó và kiểm tra kết quả cuối. Không dựa vào current working directory vì thư mục làm việc có thể thay đổi theo môi trường chạy, service manager hoặc cách triển khai.

## 4. Mã hóa, chuẩn hóa và khác biệt nền tảng

Path input có thể được biểu diễn theo nhiều cách. Proxy, framework, thư viện và hệ điều hành không phải lúc nào cũng diễn giải chúng giống nhau.

### 4.1. Percent-encoding và giải mã nhiều lần

URL có thể mã hóa ký tự bằng percent-encoding. Nếu một lớp kiểm tra chuỗi đã mã hóa nhưng lớp sau giải mã, kết quả thực tế có thể khác với dữ liệu được kiểm tra.

Cần xác định:

- Lớp nào giải mã URL.
- Có giải mã hơn một lần không.
- Dạng dữ liệu nào được chuyển đến router và handler.
- Kiểm tra được thực hiện trước hay sau chuẩn hóa.
- Giá trị đã chuẩn hóa có được dùng nhất quán cho kiểm tra và thao tác không.

Tránh giải mã lặp lại. Nếu đầu vào còn chứa encoding không hợp lệ hoặc không thể diễn giải theo một quy tắc duy nhất, nên từ chối thay vì cố đoán.

### 4.2. Dấu phân cách và quy tắc hệ điều hành

Unix thường dùng dấu / làm dấu phân cách thư mục. Windows hỗ trợ dấu gạch chéo ngược, dấu / trong một số ngữ cảnh, ký hiệu ổ đĩa và đường dẫn mạng. Một chuỗi được xem là tên tệp bình thường ở nền tảng này có thể có ý nghĩa đặc biệt ở nền tảng khác.

Các trường hợp cần xem xét:

- Dấu / và dấu gạch chéo ngược.
- Đường dẫn có ký hiệu ổ đĩa.
- UNC path và đường dẫn mạng.
- Dấu phân cách lặp hoặc dấu / cuối.
- Tên thiết bị hoặc tên dành riêng trên Windows.
- Alternate Data Streams trên NTFS nếu ứng dụng chạy trên Windows.
- Ký tự null hoặc ký tự điều khiển trong thư viện cũ.

Không nên tự viết bộ chuẩn hóa đường dẫn đa nền tảng bằng cách thay thế ký tự thủ công. Dùng API path của nền tảng, xác định rõ nền tảng triển khai và kiểm thử trên filesystem thực tế.

### 4.3. Unicode và tên tương đương

Unicode cho phép một ký tự được biểu diễn bằng nhiều chuỗi code point tương đương về mặt hiển thị. Quy tắc chuẩn hóa, so sánh và phân biệt chữ hoa/chữ thường có thể khác giữa filesystem.

Điều này có thể dẫn đến:

- Hai tên nhìn giống nhau nhưng được xem là khác nhau.
- Hai tên khác dạng byte nhưng được filesystem xem là cùng một tên.
- Ghi đè tệp ngoài dự kiến.
- Bỏ qua kiểm tra allowlist hoặc kiểm tra trùng tên.

Nếu nghiệp vụ cần tên tệp do người dùng chọn, hãy áp dụng quy tắc chuẩn hóa thống nhất, giới hạn ký tự và kiểm tra xung đột tên sau chuẩn hóa. Có thể tạo tên lưu trữ nội bộ riêng thay vì dùng nguyên tên gốc.

### 4.4. Null byte và ký tự điều khiển

Một số thư viện hoặc API cũ từng xử lý chuỗi kết thúc tại null byte, trong khi lớp kiểm tra phía trên có thể nhìn thấy phần còn lại. Ký tự điều khiển cũng có thể gây lỗi log hoặc parser.

Ứng dụng nên từ chối ký tự không hợp lệ theo kiểu dữ liệu và dùng API hiện đại có hợp đồng rõ ràng. Không dựa vào việc một thành phần sẽ tự cắt chuỗi hoặc bỏ ký tự.

## 5. Symlink, reparse point và TOCTOU

### 5.1. Symbolic link

Symlink là một mục trong filesystem trỏ tới một tệp hoặc thư mục khác. Một đường dẫn có thể nằm bên trong thư mục gốc theo cách nhìn chuỗi, nhưng khi hệ điều hành đi theo symlink, đích thực tế có thể nằm ngoài thư mục đó.

Ví dụ:

~~~text
/srv/app/uploads/shared -> /srv/app/private
~~~

Nếu ứng dụng cho phép người dùng tạo hoặc thay đổi nội dung trong uploads, việc chỉ kiểm tra tiền tố chuỗi /srv/app/uploads/ có thể không đủ để bảo đảm file được mở nằm trong vùng đó.

Cần xác định chính sách với symlink:

- Không cho phép symlink trong vùng do người dùng kiểm soát nếu không cần.
- Nếu cho phép, phải xác minh đích sau khi phân giải và kiểm tra containment.
- Với thao tác nhạy cảm, ưu tiên API mở tệp tương đối từ directory handle đã tin cậy và không đi theo symlink ngoài ý muốn.
- Xét cả junction và reparse point trên Windows.
- Giới hạn quyền tạo symlink hoặc thay đổi thư mục ở user và process không tin cậy.

### 5.2. TOCTOU (Time-of-check to time-of-use)

TOCTOU là tình huống tài nguyên thay đổi giữa lúc ứng dụng kiểm tra và lúc thực hiện thao tác. Ví dụ, ứng dụng xác minh một đường dẫn không phải symlink, nhưng trước khi mở tệp, một tiến trình khác thay mục đó thành symlink trỏ ra ngoài.

Biện pháp:

- Giảm khoảng thời gian giữa kiểm tra và sử dụng.
- Dùng thao tác filesystem dựa trên handle hoặc file descriptor đã mở.
- Tránh kiểm tra một chuỗi rồi mở lại bằng chuỗi đó ở bước sau.
- Hạn chế quyền ghi vào thư mục cha đối với tiến trình không tin cậy.
- Dùng chế độ mở an toàn để không đi theo symlink khi nghiệp vụ không cần.
- Kiểm tra loại đối tượng thực tế sau khi mở nếu API hỗ trợ.

Chỉ gọi realpath hoặc GetFullPath rồi sau đó mở lại đường dẫn bằng một thao tác riêng có thể vẫn để lại cửa sổ TOCTOU. API chuẩn hóa đường dẫn giúp giải quyết biểu diễn, nhưng không tự loại bỏ mọi thay đổi đồng thời của filesystem.

### 5.3. Hard link

Hard link là một tên thư mục khác trỏ tới cùng một đối tượng tệp. Tùy filesystem và quyền, việc kiểm tra theo tên có thể không phản ánh đầy đủ quan hệ giữa các tên. Với vùng lưu trữ có nhiều chủ sở hữu hoặc quyền ghi phức tạp, cần hạn chế tạo hard link và đánh giá đối tượng thực tế khi xử lý dữ liệu nhạy cảm.

## 6. Archive extraction và Zip Slip

Khi giải nén ZIP, TAR hoặc định dạng tương tự, ứng dụng thường lấy tên entry từ archive rồi nối với thư mục đích. Nếu entry chứa đường dẫn thoát khỏi thư mục đích, thao tác giải nén có thể ghi tệp ra vị trí không mong muốn. Lỗi này thường được gọi là Zip Slip hoặc archive path traversal.

Ví dụ:

~~~text
Thư mục đích: /srv/app/imports/job-123
Entry hợp lệ: documents/report.pdf
Entry không hợp lệ: ../../outside/config.yml
~~~

Một archive có thể đến từ người dùng, đối tác hoặc hệ thống tự động. Không nên coi tên entry là đáng tin chỉ vì archive đã được tải lên hoặc chữ ký của gói đã được xác minh.

### 6.1. Quy trình giải nén an toàn

1. Chọn một thư mục đích riêng, mới tạo và có quyền hạn chế cho mỗi lần giải nén.
2. Đọc metadata entry và từ chối đường dẫn tuyệt đối, đường dẫn có volume hoặc các dạng không phù hợp với định dạng.
3. Chuẩn hóa từng entry theo quy tắc filesystem đích.
4. Ghép với thư mục đích và xác minh đường dẫn cuối vẫn nằm bên trong thư mục đó.
5. Từ chối symlink, hard link hoặc loại entry đặc biệt nếu nghiệp vụ không cần.
6. Giới hạn số lượng entry, tổng dung lượng sau giải nén, kích thước từng tệp và độ sâu thư mục.
7. Không ghi đè tệp đã tồn tại nếu chưa có chính sách rõ ràng.
8. Tạo tệp bằng API an toàn và xử lý lỗi theo cách không để lại trạng thái dở dang.
9. Quét hoặc xác minh nội dung trước khi đưa vào luồng nghiệp vụ.
10. Dọn thư mục tạm theo chính sách và lưu bằng chứng xử lý.

### 6.2. Rủi ro ngoài path traversal

Archive còn có thể gây tiêu hao tài nguyên qua số lượng entry lớn, tỷ lệ nén bất thường, đệ quy sâu hoặc tệp kích thước lớn. Cần giới hạn dung lượng giải nén thực tế, không chỉ kích thước archive đầu vào.

## 7. Kiểm soát đường dẫn an toàn

Một thiết kế tốt giảm tối đa số trường hợp phải xử lý đường dẫn tùy ý.

### 7.1. Ưu tiên ID thay vì đường dẫn do client gửi

Mô hình khuyến nghị:

1. Client gửi một ID tài nguyên.
2. Backend xác thực người dùng và kiểm tra quyền trên tài nguyên.
3. Backend tra metadata trong kho dữ liệu.
4. Backend lấy storage key hoặc đường dẫn nội bộ từ bản ghi đã kiểm soát.
5. Storage layer chỉ truy cập vùng được cấu hình.

Ví dụ, API nhận file ID thay vì path. Tên tệp gốc có thể được giữ làm metadata hiển thị, trong khi tên lưu trữ được tạo riêng và không mang ý nghĩa đường dẫn do người dùng chọn.

### 7.2. Dùng thư mục gốc cố định

Nếu ứng dụng cần nhận đường dẫn tương đối:

- Chọn một root directory cố định theo cấu hình tin cậy.
- Không lấy root từ request hoặc biến môi trường có thể bị người dùng sửa.
- Phân giải đường dẫn dựa trên root đó.
- Xác minh đường dẫn sau chuẩn hóa nằm trong root.
- Xử lý symlink và reparse point theo chính sách.
- Dùng quyền filesystem để giới hạn tác động nếu kiểm tra ứng dụng có lỗi.

Không kiểm tra containment bằng so sánh tiền tố chuỗi đơn giản. Ví dụ, root /srv/app/data và path /srv/app/data-backup/secret có chung tiền tố ký tự nhưng path thứ hai không nằm trong thư mục thứ nhất. Cần so sánh theo thành phần đường dẫn hoặc dùng API containment phù hợp.

### 7.3. Allowlist theo nghiệp vụ

Nếu ứng dụng chỉ cần một tập tên cố định, hãy dùng allowlist. Ví dụ, loại báo cáo có thể là daily, monthly hoặc audit; backend ánh xạ từng giá trị sang template nội bộ đã biết.

Nếu người dùng cần tên tệp, chỉ chấp nhận tập ký tự và định dạng phù hợp với nghiệp vụ, giới hạn độ dài và loại bỏ khả năng chọn thư mục. Allowlist giúp giảm đầu vào bất thường nhưng vẫn cần containment và authorization ở lớp filesystem.

### 7.4. Tạo tên lưu trữ nội bộ

Khi upload, có thể tạo tên ngẫu nhiên hoặc ID nội bộ làm storage key. Tên gốc được lưu riêng để hiển thị hoặc tải xuống theo chính sách. Cách này tránh việc tên do client chọn điều khiển vị trí lưu.

Không dùng tên gốc làm tên lưu trữ nếu không cần. Cần xử lý trùng tên, ký tự Unicode, tên dành riêng của hệ điều hành và quyền ghi đè.

### 7.5. Kiểm tra containment sau khi resolve

Quy trình logic:

~~~text
root = trusted_root_directory
candidate = resolve(root, user_relative_path)

if candidate is not inside root:
    reject

if path violates symlink policy:
    reject

open candidate using a safe filesystem operation
~~~

Đây là pseudocode mô tả nguyên tắc. Hàm resolve và phép kiểm tra containment phải dùng API đúng nền tảng, đúng filesystem và được đánh giá cùng symlink, race condition, case sensitivity và quy tắc đường dẫn. Chỉ chuẩn hóa chuỗi không đủ bảo đảm thao tác mở tệp an toàn.

## 8. Phân quyền filesystem và cô lập tiến trình

Validation ở ứng dụng có thể có lỗi. Quyền hệ điều hành là lớp bảo vệ bổ sung giúp giới hạn hậu quả.

Nên:

- Chạy ứng dụng bằng tài khoản không có quyền quản trị.
- Chỉ cấp quyền đọc/ghi cho các thư mục nghiệp vụ cần thiết.
- Tách thư mục upload, temporary, executable và configuration.
- Không cho nội dung upload thực thi trực tiếp.
- Không lưu secret cùng vùng mà người dùng có thể ghi.
- Dùng container hoặc sandbox với mount tối thiểu khi phù hợp.
- Giới hạn quyền truy cập mạng của tiến trình xử lý tệp.
- Đặt quota cho dung lượng và số lượng tệp.
- Tách worker xử lý archive hoặc tài liệu không tin cậy khỏi dịch vụ chính.

Nếu ứng dụng chỉ cần ghi vào /srv/app/uploads, không nên cấp quyền ghi toàn bộ /srv/app hoặc quyền đọc các thư mục cấu hình và secret.

### 8.1. Tách vùng lưu trữ

Một bố cục minh họa:

~~~text
/srv/app/
  config/       # Chỉ tài khoản quản trị có quyền ghi
  public/       # Nội dung tĩnh đã được phê duyệt
  uploads/      # Dữ liệu người dùng, không thực thi
  temp/         # Tệp tạm, có thời hạn dọn dẹp
  exports/      # Kết quả do backend tạo
~~~

Quyền của tiến trình cần được thiết kế riêng cho từng vùng. Không dùng cùng một quyền ghi rộng cho mọi thư mục chỉ để đơn giản hóa triển khai.

## 9. Các trường hợp sử dụng cần rà soát

### 9.1. Download và preview

Client nên gửi file ID. Backend xác minh quyền đọc, trạng thái file và tenant trước khi truy xuất storage. Không để client chỉ định đường dẫn tuyệt đối hoặc thư mục nội bộ.

### 9.2. Upload

Tên tệp gốc chỉ nên được xem là metadata. Backend tạo storage key riêng, kiểm tra kích thước và loại nội dung, áp dụng quota, chống ghi đè và lưu vào vùng không thực thi.

### 9.3. Import và export

Đường dẫn nguồn và đích nên được cấu hình phía server hoặc ánh xạ từ ID. Kiểm tra quyền của người yêu cầu, giới hạn dung lượng, xử lý lỗi một cách nguyên tử và tránh ghi vào thư mục cấu hình hoặc thư mục hệ thống.

### 9.4. Static file serving

Chỉ phục vụ nội dung từ root được công bố. Không ghép path tùy ý từ URL rồi mở tệp. Cần xử lý symlink, file ẩn, file tạm, quyền truy cập và cache.

### 9.5. Template và plugin

Không cho dữ liệu người dùng quyết định đường dẫn template, module hoặc plugin có thể thực thi. Dùng danh sách template đã đăng ký hoặc ID được ánh xạ sang tệp nội bộ. Tách nội dung template không tin cậy khỏi cơ chế thực thi.

### 9.6. Tác vụ nền

Message queue và job scheduler có thể chứa path input. Worker cần xác minh lại dữ liệu khi xử lý, vì message có thể được tạo bởi nhiều producer và có thể tồn tại lâu sau khi quyền hoặc tài nguyên thay đổi.

## 10. Inventory cho path input

Để quản lý attack surface, hãy lập danh sách nơi dữ liệu đường dẫn đi vào, nơi nó được biến đổi và nơi nó được dùng.

Các trường nên ghi nhận:

| Trường | Mục đích |
|---|---|
| Input ID | Định danh nguồn path input |
| Entry point | Endpoint, form, job, message hoặc cấu hình |
| Source / trust level | Client, đối tác, user nội bộ hoặc nguồn hệ thống |
| Parameter name | Tên trường hoặc giá trị đường dẫn |
| Data type | File ID, filename, relative path, archive entry |
| Consumer | Hàm, service hoặc worker sử dụng path |
| Operation | Read, write, delete, extract, rename hoặc execute |
| Trusted root | Thư mục hoặc vùng storage được phép |
| Normalization | Quy tắc decode, canonicalization và case handling |
| Symlink policy | Cho phép, từ chối hoặc xử lý có kiểm soát |
| Authorization | Quyền trên file, folder, tenant và hành động |
| Filesystem permissions | Quyền của process và thư mục |
| Owner | Nhóm chịu trách nhiệm |
| Evidence | Kiểm thử, cấu hình và ngày xác minh |

Ví dụ:

| Entry point | Input | Consumer | Root / boundary | Kiểm soát chính |
|---|---|---|---|---|
| GET /files/{id} | File ID | Download service | Object storage theo tenant | Object authorization và storage key nội bộ |
| Upload form | Tên tệp gốc | Upload worker | Thư mục upload | Tạo tên lưu trữ riêng, quota và kiểm tra nội dung |
| Import ZIP | Archive entry | Extraction worker | Thư mục job riêng | Resolve containment, chặn link và giới hạn dung lượng |
| Report job | Report type | Export service | Thư mục exports | Allowlist loại báo cáo và tên do server tạo |
| Static route | Relative asset path | Static server | Public root | Resolve containment và quyền chỉ đọc |

Inventory cần bao gồm cả luồng ít được sử dụng và tác vụ chạy nền. Một đường dẫn không xuất hiện trực tiếp trong API vẫn có thể đến từ message hoặc cấu hình do người dùng có quyền sửa.

## 11. Kiểm thử path input có kiểm soát

Kiểm thử phải dùng môi trường, tài khoản và dữ liệu thử nghiệm được phê duyệt. Mục tiêu là xác nhận ứng dụng chỉ truy cập đúng vùng và đúng tài nguyên.

### 11.1. Ma trận kiểm thử

| Nhóm | Tình huống | Kết quả mong đợi |
|---|---|---|
| Định dạng | Path rỗng, quá dài hoặc chứa ký tự không hợp lệ | Từ chối theo schema |
| Traversal | Relative path có segment thư mục cha | Không truy cập ngoài root |
| Absolute path | Client gửi đường dẫn tuyệt đối | Từ chối nếu hợp đồng chỉ nhận relative path hoặc ID |
| Encoding | Giá trị percent-encoded hoặc mã hóa không hợp lệ | Parser nhất quán; từ chối dữ liệu mơ hồ |
| Separator | Dùng dấu phân cách khác nền tảng | Không vượt boundary |
| Unicode | Tên tương đương sau normalization | Không ghi đè hoặc bỏ qua kiểm tra |
| Symlink | Entry hoặc thư mục trung gian là symlink | Hành vi đúng policy; không thoát root |
| Race | Thư mục hoặc link thay đổi trong lúc xử lý | Thao tác vẫn bị giới hạn bằng API an toàn |
| Archive | Entry trỏ ra ngoài thư mục giải nén | Từ chối entry |
| Overwrite | Tên đích đã tồn tại | Không ghi đè ngoài chính sách |
| Permission | Process cố đọc/ghi vùng không được cấp | Hệ điều hành từ chối |
| Tenant | File ID thuộc tenant khác | Không truy cập dữ liệu |
| Quota | Archive hoặc upload vượt giới hạn | Dừng xử lý có kiểm soát |
| Error handling | File không tồn tại hoặc permission denied | Không lộ đường dẫn nội bộ hoặc secret |

### 11.2. Kiểm thử containment

Tạo một thư mục gốc thử nghiệm và một tệp đánh dấu nằm ngoài thư mục đó. Kiểm tra mọi chức năng đọc, ghi, xóa và giải nén đều không thể tác động tới tệp đánh dấu. Dùng dữ liệu giả, không thử với tệp hệ thống hoặc dữ liệu thật.

### 11.3. Kiểm thử archive

Tạo archive thử nghiệm có entry hợp lệ, entry đường dẫn không hợp lệ, tên trùng, entry liên kết và tổng dung lượng giải nén vượt quota. Xác minh ứng dụng từ chối đúng entry, không ghi ra ngoài đích và dọn trạng thái tạm khi có lỗi.

### 11.4. Kiểm thử quyền và đa tenant

Tạo hai tenant thử nghiệm với file riêng. Kiểm tra user tenant A không thể dùng ID, tên tệp hoặc folder của tenant B để đọc, ghi, xóa hoặc export. Kiểm tra worker nền cũng thực thi cùng quy tắc quyền và boundary.

## 12. Logging và giám sát

Log nên giúp điều tra mà không tạo thêm nơi rò rỉ thông tin.

Nên ghi:

- Entry point và loại thao tác.
- Actor, tenant và correlation ID.
- File ID hoặc storage key đã được che theo chính sách.
- Trạng thái validation và authorization.
- Kết quả resolve và lý do từ chối ở dạng an toàn.
- Loại archive, số entry và dung lượng xử lý.
- Process hoặc worker thực hiện thao tác.
- Thời điểm và kết quả xử lý.

Tránh ghi toàn bộ đường dẫn chứa tên người dùng, thông tin khách hàng, cấu trúc nội bộ hoặc secret nếu không cần. Nếu cần điều tra, dùng định danh tham chiếu và lưu chi tiết trong hệ thống có quyền truy cập hạn chế.

Các tín hiệu cần theo dõi:

- Nhiều request bị từ chối do traversal hoặc path không hợp lệ.
- Một user liên tục thử tên tệp hoặc ID không thuộc quyền.
- Worker ghi tệp ra ngoài vùng dự kiến.
- Số lượng symlink hoặc archive entry bất thường.
- Tăng đột biến lỗi permission hoặc file not found.
- Upload hoặc archive tiêu thụ dung lượng vượt hành vi thông thường.
- Tiến trình web truy cập thư mục cấu hình, secret hoặc vùng không thuộc chức năng.

## 13. Xử lý phát hiện và khắc phục

Khi phát hiện path input không an toàn:

1. Xác định entry point, consumer và thao tác filesystem bị ảnh hưởng.
2. Xác định dữ liệu có thể điều khiển đường dẫn và mức tin cậy của nguồn.
3. Xác định root directory, storage boundary và quyền process.
4. Kiểm tra cách decode, normalize, resolve và xử lý symlink.
5. Xác định khả năng đọc, ghi, xóa hoặc thực thi ngoài phạm vi.
6. Ưu tiên thay path tùy ý bằng ID tài nguyên và storage key do server quản lý.
7. Thêm kiểm tra containment và authorization ở đúng lớp.
8. Giảm quyền filesystem và cô lập worker nếu cần.
9. Bổ sung kiểm thử hồi quy cho encoding, symlink, archive và race condition.
10. Rà soát log để xác định có truy cập trái phép trước đó không.
11. Cập nhật inventory, owner, bằng chứng và ngày review.

Nếu phát hiện có dấu hiệu đã đọc hoặc ghi tệp ngoài phạm vi, cần phối hợp quy trình ứng phó sự cố để xác định dữ liệu bị ảnh hưởng, bảo toàn bằng chứng và thu hồi quyền liên quan.

## 14. Những sai lầm thường gặp

- **Chỉ xóa chuỗi ../:** bỏ sót encoding, dấu phân cách khác và symlink.
- **So sánh tiền tố chuỗi:** nhầm thư mục có tên bắt đầu giống root với thư mục con thực sự.
- **Tin đường dẫn đã chuẩn hóa:** bỏ qua symlink, reparse point và TOCTOU.
- **Dùng current working directory:** kết quả thay đổi theo môi trường chạy.
- **Cho client chọn đường dẫn tuyệt đối:** mở rộng phạm vi đọc/ghi của ứng dụng.
- **Dùng tên upload làm storage path:** cho phép tên tệp điều khiển vị trí hoặc ghi đè.
- **Không kiểm tra archive entry:** archive có thể ghi tệp ra ngoài thư mục đích.
- **Chỉ kiểm tra quyền ứng dụng:** process vẫn có thể có quyền filesystem quá rộng.
- **Không xác minh tenant:** file ID hoặc folder ID có thể bị dùng chéo tenant.
- **Log toàn bộ path:** tạo thêm rò rỉ thông tin nội bộ và dữ liệu cá nhân.
- **Kiểm tra rồi mở bằng chuỗi riêng:** để lại cửa sổ TOCTOU giữa validation và thao tác.
- **Không giới hạn archive:** cho phép số lượng hoặc dung lượng giải nén gây cạn tài nguyên.

## 15. Checklist thiết kế và vận hành

Trước khi đưa chức năng đọc/ghi tệp vào production, hãy kiểm tra:

- [ ] Đã xác định tất cả nguồn path input và consumer.
- [ ] Ưu tiên file ID hoặc storage key do server quản lý.
- [ ] Nếu nhận relative path, root directory được xác định từ cấu hình tin cậy.
- [ ] Đường dẫn được parse và normalize bằng API phù hợp nền tảng.
- [ ] Kiểm tra containment theo thành phần đường dẫn, không dùng tiền tố chuỗi đơn giản.
- [ ] Symlink, hard link và reparse point có chính sách rõ ràng.
- [ ] Thiết kế giảm TOCTOU và dùng thao tác filesystem dựa trên handle khi phù hợp.
- [ ] Không cho client chọn absolute path, volume hoặc UNC path nếu không cần.
- [ ] Upload dùng storage key riêng và vùng lưu trữ không thực thi.
- [ ] Archive extraction kiểm tra từng entry và giới hạn dung lượng sau giải nén.
- [ ] Quyền process chỉ đủ cho các thư mục nghiệp vụ cần thiết.
- [ ] Authorization được kiểm tra theo file, folder, tenant và hành động.
- [ ] Có quota, timeout và giới hạn số lượng tệp.
- [ ] Log không chứa path nhạy cảm hoặc secret không cần thiết.
- [ ] Có kiểm thử traversal, encoding, Unicode, symlink, archive và race condition.
- [ ] Inventory có owner, boundary, bằng chứng và ngày rà soát.

## 16. Ví dụ thực hành: xây dựng chức năng tải tệp an toàn

Giả sử ứng dụng cần cho người dùng tải xuống tệp đính kèm của một hồ sơ.

Thiết kế:

1. Client gọi GET /api/files/{file_id}.
2. Backend xác thực user và lấy tenant context từ session hoặc token đã xác minh.
3. Backend truy vấn metadata theo file_id và tenant hiện tại.
4. Backend kiểm tra user có quyền đọc tệp và hồ sơ cha.
5. Backend lấy storage key nội bộ từ metadata.
6. Storage service mở tệp trong bucket hoặc root được cấu hình.
7. Backend trả nội dung với Content-Type và Content-Disposition phù hợp.
8. Log lưu file ID, actor, tenant, kết quả và correlation ID; không lưu token hoặc đường dẫn nội bộ đầy đủ.

Kiểm thử:

- File ID không tồn tại phải trả lỗi nhất quán.
- File ID của tenant khác phải bị từ chối.
- User không có quyền trên hồ sơ không thể tải tệp.
- Tên tệp gốc chứa ký tự đặc biệt không làm thay đổi storage key.
- Tệp bị xóa hoặc chuyển trạng thái không thể tải qua metadata cũ.
- Storage service không có quyền đọc thư mục cấu hình hoặc secret.

Thiết kế này giảm việc client điều khiển filesystem path và gắn quyết định truy cập với tài nguyên đã được xác minh.

## 17. Tự kiểm tra

1. Path input gồm những nguồn nào ngoài tham số URL?
2. Vì sao blacklist chuỗi ../ không đủ để ngăn path traversal?
3. Symlink có thể làm kiểm tra containment theo chuỗi thất bại như thế nào?
4. TOCTOU xảy ra ở khoảng thời gian nào giữa kiểm tra và sử dụng?
5. Vì sao archive extraction cần kiểm tra từng entry?
6. Tại sao file ID và storage key do server quản lý an toàn hơn đường dẫn tùy ý từ client?
7. Quyền filesystem tối thiểu giúp giảm tác động khi validation có lỗi ra sao?

Path input cần được quản lý như một luồng dữ liệu đi qua nhiều lớp từ nguồn đến thao tác filesystem. Khi ứng dụng giới hạn nguồn đầu vào, ưu tiên ID tài nguyên, chuẩn hóa đúng nền tảng, xác minh containment, xử lý symlink và race condition, đồng thời giới hạn quyền của process, tổ chức có thể giảm nguy cơ đọc, ghi hoặc xóa tài nguyên ngoài phạm vi dự kiến.
