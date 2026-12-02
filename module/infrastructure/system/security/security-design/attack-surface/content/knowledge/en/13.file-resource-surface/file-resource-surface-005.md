# Document processing

Ứng dụng thường nhận và xử lý tài liệu để xem trước, tìm kiếm, trích xuất dữ liệu, tạo thumbnail, chuyển đổi định dạng, ký số hoặc lưu trữ. Một tệp PDF, Word, Excel, PowerPoint, hình ảnh hay gói tài liệu có thể chứa cấu trúc phức tạp, dữ liệu nhúng, liên kết bên ngoài, macro, font, metadata và nội dung được nén. Khi một dịch vụ mở hoặc chuyển đổi tệp, nó đang xử lý dữ liệu do một nguồn khác tạo ra bằng các thư viện có độ phức tạp cao.

**Document processing (xử lý tài liệu)** là chuỗi hoạt động nhận, xác minh, phân tích, trích xuất, chuyển đổi, hiển thị, lưu trữ hoặc phát hành nội dung tài liệu. Bề mặt tấn công của hoạt động này gồm điểm upload, bộ nhận diện định dạng, parser, renderer, OCR engine, converter, thư viện phụ thuộc, tiến trình nền, vùng lưu tệp tạm, kho dữ liệu và đầu ra được tạo ra.

Tài liệu cần được xem là dữ liệu không tin cậy ngay cả khi được gửi bởi người dùng đã đăng nhập, nhân viên nội bộ hoặc đối tác. Tài khoản hợp lệ có thể bị chiếm, tài liệu có thể được tạo bởi phần mềm khác hoặc chứa nội dung độc hại được nhúng sâu. Một parser có lỗi có thể dẫn tới đọc/ghi tệp trái phép, thực thi mã, truy cập mạng nội bộ, rò rỉ dữ liệu hoặc cạn tài nguyên.

## 1. Vì sao document processing tạo ra attack surface?

Một dịch vụ xử lý tài liệu thường phải diễn giải định dạng phức tạp và tương tác với nhiều thành phần:

- Parser đọc cấu trúc PDF, Office, XML, JSON, hình ảnh hoặc định dạng chuyên dụng.
- Thư viện giải nén đọc container như ZIP, TAR hoặc gói OOXML.
- Renderer dựng trang, font, vector, biểu đồ và hình ảnh.
- OCR engine nhận dạng văn bản từ pixel.
- Converter chuyển đổi tài liệu giữa các định dạng.
- Macro engine hoặc script runtime có thể thực thi nội dung chủ động nếu được bật.
- Antivirus, sandbox hoặc Content Disarm and Reconstruction (CDR) kiểm tra và tạo bản sao an toàn.
- Kho lưu trữ, cache, database và hệ thống tìm kiếm lưu nội dung hoặc kết quả trích xuất.
- Worker và queue xử lý tác vụ bất đồng bộ.

Mỗi thành phần mở rộng phạm vi dữ liệu mà tiến trình có thể đọc, ghi, thực thi hoặc gửi ra mạng. Nếu tất cả xử lý trong cùng một tiến trình có quyền rộng, lỗi ở một parser có thể ảnh hưởng tới toàn bộ ứng dụng.

### 1.1. Các mục tiêu bảo mật

Khi thiết kế pipeline xử lý tài liệu, cần bảo vệ:

- **Confidentiality:** tài liệu, nội dung trích xuất và metadata chỉ được người có quyền truy cập.
- **Integrity:** parser, converter và worker không bị dùng để sửa tài liệu hoặc tài nguyên ngoài phạm vi.
- **Availability:** tệp không thể làm cạn CPU, bộ nhớ, dung lượng, số worker hoặc hàng đợi.
- **Authenticity:** nguồn, chủ sở hữu, trạng thái và lịch sử xử lý của tài liệu có thể được xác định.
- **Isolation:** lỗi khi xử lý một tài liệu không lan sang tài liệu hoặc workload khác.
- **Privacy:** metadata, nội dung nhúng và bản sao tạm không làm lộ dữ liệu ngoài mục đích.

## 2. Vòng đời xử lý tài liệu

Một pipeline điển hình có thể gồm các giai đoạn:

~~~mermaid
flowchart LR
  source["User / partner / integration"] --> receive["Receive and stage"]
  receive --> identify["Identify format and validate"]
  identify --> quarantine["Quarantine / policy checks"]
  quarantine --> parse["Isolated parser"]
  parse --> extract["Extract / OCR / convert"]
  extract --> inspect["Inspect and sanitize output"]
  inspect --> store["Store approved result"]
  store --> publish["Preview / download / search"]
  quarantine --> reject["Reject / retain evidence"]
  parse --> reject
  inspect --> reject
~~~

Mỗi bước cần có trạng thái, owner, giới hạn tài nguyên và cách xử lý lỗi. Không nên cho tệp đi thẳng từ upload tới public storage hoặc preview chỉ vì request đã được xác thực.

### 2.1. Các điểm vào thường gặp

| Điểm vào | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Web upload | Người dùng gửi PDF hoặc ảnh | Tệp giả định dạng, dung lượng lớn, parser exploit |
| API upload | Client tích hợp gửi tài liệu | Xác thực client, quota, retry và replay |
| Email ingestion | Hộp thư nhận tệp đính kèm | Nguồn không tin cậy, archive lồng nhau, phishing |
| Object storage event | Tệp mới tạo kích hoạt worker | Event giả, xử lý lặp và quyền bucket |
| Shared folder | Tệp từ người dùng hoặc đối tác | Quyền thư mục, symlink hoặc thay đổi đồng thời |
| Batch import | Gói dữ liệu được nhập định kỳ | Archive bomb, số lượng tệp và parser diversity |
| Admin console | Nhân viên tải tài liệu để xử lý | Quyền đặc biệt và dữ liệu nhiều tenant |
| Third-party API | Tài liệu tải từ nhà cung cấp | Nội dung và endpoint ngoài quyền kiểm soát |

### 2.2. Xác định trạng thái tài liệu

Một tài liệu có thể đi qua các trạng thái như:

- Received: đã nhận dữ liệu.
- Quarantined: được giữ trong vùng cách ly.
- Validating: đang kiểm tra định dạng và chính sách.
- Processing: đang parse, OCR hoặc chuyển đổi.
- Review required: cần người có thẩm quyền xem xét.
- Approved: kết quả được phép sử dụng.
- Rejected: không đáp ứng chính sách.
- Failed: xử lý lỗi kỹ thuật.
- Expired or deleted: hết thời hạn lưu hoặc đã xóa.

Trạng thái cần được quản lý phía server. Client không được tự đặt tài liệu thành Approved hoặc bỏ qua bước kiểm tra. Mọi chuyển trạng thái nhạy cảm cần có actor, thời điểm và lý do.

## 3. Nhận tệp và xác minh định dạng

Tên tệp, phần mở rộng và Content-Type do client gửi không đủ để xác định nội dung thật. Một tệp có thể mang phần mở rộng PDF nhưng chứa dữ liệu khác, hoặc có cấu trúc hỗn hợp mà parser xử lý khác với bộ nhận diện.

### 3.1. Kiểm tra nhiều tín hiệu

Nên kết hợp:

- Phần mở rộng được phép theo nghiệp vụ.
- MIME type do client khai báo như một tín hiệu tham khảo.
- Magic bytes hoặc file signature.
- Cấu trúc bên trong theo định dạng.
- Kết quả parse bằng thư viện phù hợp.
- Chính sách về phiên bản, tính năng và subtype được hỗ trợ.

Không có một kiểm tra signature nào chứng minh tệp an toàn. Signature có thể bị giả, định dạng có thể chứa cấu trúc lồng nhau và parser vẫn có thể có lỗi. Hãy từ chối định dạng không cần thiết thay vì cố hỗ trợ mọi loại tệp.

### 3.2. Allowlist định dạng

Xác định rõ:

- Những định dạng được chấp nhận.
- Phiên bản hoặc tính năng nào được hỗ trợ.
- Có cho phép macro, script, embedded object hoặc external link không.
- Kích thước tối đa và số trang/đối tượng tối đa.
- Có cần OCR, render hoặc conversion không.
- Những định dạng nào cần quy trình review riêng.

Ví dụ, một chức năng chỉ cần nhận hóa đơn có thể chỉ hỗ trợ PDF và ảnh raster. Không nên bật macro-enabled Office, SVG, HTML hoặc archive tổng quát nếu nghiệp vụ không cần.

### 3.3. Tên tệp và metadata upload

Tên tệp do người gửi cung cấp là metadata không tin cậy. Cần:

- Tạo storage key nội bộ riêng, không dùng nguyên tên gốc làm đường dẫn.
- Giới hạn độ dài và ký tự của tên hiển thị.
- Chuẩn hóa Unicode theo quy tắc nhất quán.
- Chặn ký tự điều khiển và tên dành riêng theo nền tảng.
- Xử lý tên trùng và quyền ghi đè.
- Lưu tên gốc tách biệt với vị trí lưu.
- Không đưa tên tệp trực tiếp vào lệnh shell hoặc template.

### 3.4. Kiểm tra kích thước trước và trong khi xử lý

Giới hạn kích thước upload ở gateway không đủ. Một tệp nén nhỏ có thể bung thành dữ liệu rất lớn; một ảnh có ít byte nhưng khai báo kích thước pixel rất lớn; một PDF có thể chứa hàng nghìn trang hoặc nhiều đối tượng vector phức tạp.

Cần giới hạn cả:

- Kích thước request và kích thước tệp thực tế.
- Kích thước sau giải nén.
- Số trang, sheet, slide, frame hoặc entry.
- Số đối tượng nhúng và độ sâu lồng nhau.
- Tổng pixel, chiều rộng và chiều cao ảnh.
- Thời gian CPU, bộ nhớ và thời gian chạy.
- Số tác vụ đồng thời và dung lượng hàng đợi.

## 4. Parser và thư viện xử lý

Parser chuyển byte thành cấu trúc mà ứng dụng có thể sử dụng. Đây là thành phần quan trọng trong attack surface vì parser phải xử lý dữ liệu có thể được tạo có chủ ý để kích hoạt lỗi.

### 4.1. Rủi ro parser

Các nhóm lỗi có thể gồm:

- Buffer overflow, use-after-free hoặc lỗi quản lý bộ nhớ.
- Integer overflow hoặc tính sai kích thước.
- Đọc vượt biên hoặc xử lý cấu trúc lồng nhau sai.
- Đệ quy vô hạn hoặc tiêu hao CPU.
- Phân tích khác nhau giữa hai thư viện.
- Xử lý metadata, font hoặc embedded object không an toàn.
- Lỗi trong thư viện native được gọi từ wrapper ngôn ngữ bậc cao.
- Khác biệt giữa parser xác minh và parser tiêu thụ nội dung sau đó.

Không nên coi parser phổ biến hoặc thư viện có nhiều người dùng là mặc nhiên an toàn. Cần theo dõi phiên bản, advisory, CVE, bản vá và cách thư viện được cấu hình.

### 4.2. Giảm số lượng parser

Mỗi định dạng bổ sung kéo theo parser, dependency và bề mặt kiểm thử mới. Hãy:

- Chỉ hỗ trợ định dạng có nhu cầu rõ ràng.
- Dùng một bộ parser được duy trì cho mỗi mục đích khi phù hợp.
- Tránh fallback âm thầm sang parser khác khi parse thất bại.
- Không dùng parser không còn được hỗ trợ.
- Xóa thư viện hoặc tính năng không còn sử dụng.
- Theo dõi dependency gián tiếp và thành phần native.

### 4.3. Phiên bản và cập nhật

Inventory cần lưu tên thư viện, phiên bản, định dạng xử lý, owner, nguồn package và thời điểm cập nhật. Có quy trình đánh giá advisory bảo mật, nâng cấp, kiểm thử tương thích và triển khai bản vá.

Khi có lỗ hổng parser nghiêm trọng, cần xác định những service, worker và loại tài liệu bị ảnh hưởng; xem xét cách ly chức năng hoặc tạm dừng định dạng rủi ro trong khi nâng cấp.

## 5. Cô lập parser và converter

Không nên xử lý tài liệu không tin cậy trong tiến trình web chính nếu parser có thể gặp lỗi native hoặc cần quyền truy cập tài nguyên. Tách thành worker hoặc dịch vụ chuyên dụng giúp giảm tác động.

### 5.1. Nguyên tắc sandbox

Một parser sandbox nên:

- Chạy bằng user không đặc quyền.
- Có filesystem view tối thiểu, chỉ đọc input và chỉ ghi output vào thư mục job riêng.
- Không mount thư mục cấu hình, secret hoặc dữ liệu của tenant khác.
- Hạn chế network egress; mặc định không cần Internet.
- Giới hạn CPU, bộ nhớ, số process, file descriptor và dung lượng tạm.
- Có timeout cứng và cơ chế dừng tiến trình con.
- Chạy trong container hoặc sandbox phù hợp với mức rủi ro.
- Dùng image/runtime tối giản và được cập nhật.
- Xóa vùng tạm sau khi kết thúc, kể cả khi worker lỗi.

Container không tự động là sandbox an toàn. Cần đánh giá quyền Linux capability, namespace, seccomp, AppArmor/SELinux, mount, kernel sharing và quyền truy cập container runtime.

### 5.2. Tách quyền theo giai đoạn

Tách các vai trò:

- Ingestion service nhận tệp và ghi vào quarantine.
- Scanner/validator chỉ đọc tệp và tạo kết quả kiểm tra.
- Parser worker chỉ đọc input của job và ghi output riêng.
- Approval service quyết định kết quả nào được công bố.
- Storage service kiểm soát việc chuyển tài liệu sang vùng approved.

Worker xử lý tài liệu không cần quyền đọc database production đầy đủ, sửa IAM, truy cập metadata cloud hoặc tải tệp tùy ý từ Internet.

### 5.3. Giới hạn mạng và SSRF

Một số định dạng hoặc converter hỗ trợ external reference, linked image, remote template, font hoặc URL. Nếu parser tự tải tài nguyên, một tài liệu có thể khiến worker truy cập endpoint nội bộ hoặc cloud metadata.

Biện pháp:

- Tắt chức năng tải tài nguyên từ xa nếu không cần.
- Chặn network egress của parser worker theo mặc định.
- Nếu cần tải tài nguyên, dùng fetch service riêng với allowlist host và scheme.
- Chặn loopback, link-local, private address và endpoint metadata theo chính sách.
- Kiểm tra DNS resolution và redirect ở từng bước.
- Giới hạn kích thước, thời gian và số lần tải.
- Không cho parser truy cập credential hoặc proxy có quyền rộng.

Không dựa riêng vào kiểm tra URL ban đầu vì DNS rebinding, redirect hoặc thay đổi địa chỉ đích có thể làm kết quả khác sau khi kiểm tra.

## 6. Định dạng Office và macro

Các định dạng Office hiện đại thường là gói ZIP chứa XML, media, quan hệ giữa các thành phần và metadata. Tài liệu có thể có macro, embedded object, external link, template hoặc nội dung kích hoạt hành vi khác.

### 6.1. OOXML và cấu trúc gói

Các định dạng như DOCX, XLSX và PPTX thường chứa nhiều entry. Pipeline cần kiểm tra:

- Danh sách entry và tên entry.
- Đường dẫn trong archive và nguy cơ path traversal.
- Kích thước sau giải nén và tỷ lệ nén.
- Số lượng entry và độ sâu cấu trúc.
- Quan hệ giữa các phần và external relationship.
- Content type thực tế của từng phần.
- Dữ liệu nhúng và đối tượng OLE.

Không nên giải nén gói Office vào thư mục dùng chung hoặc thư mục có quyền rộng. Áp dụng cùng kiểm soát containment và quota như archive khác.

### 6.2. Macro và nội dung chủ động

Macro có thể tự động thực hiện hành động trong một số ứng dụng Office. Nếu chức năng nghiệp vụ không cần macro, hãy từ chối hoặc loại bỏ macro trong bản xử lý an toàn. Nếu cần giữ nguyên tài liệu gốc, lưu trong quarantine với quyền truy cập hạn chế và không tự động mở bằng ứng dụng có macro execution.

Không dựa vào phần mở rộng để kết luận tệp không có macro. Cần kiểm tra cấu trúc và content type theo định dạng.

### 6.3. External link và embedded object

Tài liệu có thể tham chiếu tới workbook, template, ảnh hoặc nội dung từ vị trí bên ngoài. Việc cập nhật liên kết có thể gây rò rỉ dữ liệu hoặc SSRF nếu xử lý tự động.

Nên tắt tự động cập nhật external link, không tải embedded object từ nguồn ngoài nếu chưa có policy và xử lý các đối tượng nhúng trong sandbox.

## 7. PDF và nội dung có thể kích hoạt hành vi

PDF có thể chứa JavaScript, action, launch action, embedded file, form, link, annotation, font và cấu trúc nén phức tạp. Không phải mọi PDF đều là tài liệu tĩnh đơn giản.

### 7.1. Các tính năng cần đánh giá

- JavaScript và action tự động.
- Launch action hoặc liên kết tới ứng dụng bên ngoài.
- Embedded file và portfolio.
- External reference, URL và form submission.
- Annotation và rich media.
- Font, image stream và object stream.
- Chữ ký số và chứng thư.
- Form field có dữ liệu nhạy cảm.

Nếu chỉ cần preview, hãy tạo bản render an toàn trong sandbox và không bật các hành vi tương tác không cần thiết. Không mở PDF không tin cậy bằng desktop viewer của nhân viên như bước kiểm tra tự động.

### 7.2. Bảo toàn chữ ký và tính toàn vẹn

Chuyển đổi, flatten hoặc CDR có thể làm mất chữ ký số hoặc thay đổi nội dung. Nếu tính xác thực tài liệu quan trọng, cần lưu bản gốc bất biến, tính hash, ghi nguồn nhận và phân biệt rõ bản gốc với bản đã xử lý.

Không khẳng định chữ ký của bản gốc còn hợp lệ trên bản chuyển đổi. Cần kiểm tra chữ ký theo quy trình riêng và thông báo rõ trạng thái cho người dùng.

## 8. XML, HTML, SVG và các định dạng dựa trên văn bản

Định dạng dựa trên văn bản vẫn có thể kích hoạt parser, resolver hoặc renderer phức tạp.

### 8.1. XML và external entity

XML parser cần được cấu hình tắt DTD và external entity khi nghiệp vụ không cần. Nếu không, tài liệu có thể khiến parser đọc tệp cục bộ hoặc truy cập tài nguyên mạng thông qua external entity.

Cần:

- Tắt external general entities và parameter entities.
- Tắt external DTD loading.
- Giới hạn entity expansion và độ sâu lồng nhau.
- Giới hạn kích thước input và thời gian parse.
- Không dùng resolver mặc định có quyền truy cập mạng hoặc filesystem.

### 8.2. HTML và SVG

HTML hoặc SVG có thể chứa script, event handler, external reference và nội dung nhúng. Nếu preview được hiển thị trong trình duyệt cùng origin với ứng dụng, nội dung có thể dẫn tới XSS hoặc truy cập dữ liệu theo phiên người dùng.

Biện pháp:

- Render ở origin riêng, không dùng cookie phiên của ứng dụng.
- Dùng sandboxed iframe và CSP phù hợp.
- Sanitize HTML theo allowlist nếu cần hiển thị nội dung.
- Không cho phép script hoặc external resource nếu không cần.
- Kiểm soát MIME type và Content-Disposition.
- Tránh inline rendering định dạng không được hỗ trợ.

### 8.3. Markdown và rich text

Markdown có thể chứa raw HTML, link, image reference và cú pháp nhúng tùy renderer. Cần dùng renderer cấu hình an toàn, sanitize HTML đầu ra và kiểm tra URL scheme. Không giả định Markdown chỉ là văn bản thuần.

## 9. Hình ảnh, video và OCR

Ảnh và video cũng là tài liệu có cấu trúc. Decoder có thể có lỗi bộ nhớ hoặc xử lý metadata, profile màu, frame và codec.

### 9.1. Ảnh

Kiểm tra:

- Định dạng thật và decoder được sử dụng.
- Chiều rộng, chiều cao và tổng pixel.
- Số frame hoặc layer.
- Metadata EXIF, ICC profile và thumbnail nhúng.
- Dữ liệu định hướng và cấu trúc chunk.
- Kích thước sau khi giải mã.

Một ảnh nén nhỏ có thể cần bộ nhớ lớn sau khi giải mã. Giới hạn byte upload không thay thế giới hạn pixel và memory.

### 9.2. Video và audio

Video/audio có thể chứa nhiều stream, codec, subtitle, chapter, metadata và thumbnail. Converter thường gọi nhiều binary hoặc thư viện native.

Nên giới hạn thời lượng, kích thước, độ phân giải, số stream, codec được hỗ trợ và thời gian chuyển đổi. Tắt network protocol không cần thiết trong media framework; không để converter mở URL tùy ý từ metadata hoặc request.

### 9.3. OCR

OCR engine nhận ảnh hoặc trang render rồi tạo văn bản. Kết quả OCR vẫn là dữ liệu không tin cậy: có thể chứa chuỗi giống lệnh, URL, thông tin cá nhân hoặc nội dung gây lỗi downstream.

Không đưa văn bản OCR trực tiếp vào SQL, shell, template hoặc truy vấn tìm kiếm mà không qua validation và encoding phù hợp. Ghi rõ nguồn dữ liệu là OCR để downstream hiểu mức tin cậy và khả năng sai lệch.

## 10. Archive bomb và resource exhaustion

Tài liệu có thể tiêu thụ tài nguyên vượt xa kích thước upload. Các dạng phổ biến:

- Decompression bomb: dữ liệu nén nhỏ bung ra rất lớn.
- Tệp có số lượng entry hoặc object quá nhiều.
- Đệ quy hoặc tham chiếu lồng nhau sâu.
- PDF có nhiều trang, font hoặc vector phức tạp.
- Ảnh có kích thước pixel cực lớn.
- Media có thời lượng hoặc số stream bất thường.
- Tác vụ OCR hoặc conversion chạy quá lâu.
- Nhiều request đồng thời làm cạn worker và queue.

### 10.1. Resource budget

Đặt giới hạn cho từng job:

| Tài nguyên | Kiểm soát |
|---|---|
| Input bytes | Kích thước tệp tối đa |
| Expanded bytes | Tổng dữ liệu sau giải nén |
| Entry/object count | Số thành phần tối đa |
| Nesting depth | Độ sâu archive hoặc object |
| Pages/frames/sheets | Số trang, frame hoặc sheet |
| Pixel/dimensions | Tổng pixel và kích thước ảnh |
| CPU time | Giới hạn thời gian CPU |
| Wall-clock time | Timeout toàn job |
| Memory | Giới hạn RAM và xử lý OOM |
| Disk | Quota vùng tạm và output |
| Concurrency | Số worker và job đồng thời |
| Queue age | Thời gian tối đa job chờ |

### 10.2. Xử lý quá giới hạn

Khi vượt giới hạn, worker cần dừng an toàn, giải phóng tài nguyên, xóa hoặc cách ly dữ liệu tạm và ghi trạng thái rõ. Không tự động tăng quota hoặc retry vô hạn. Retry chỉ phù hợp với lỗi tạm thời đã xác định; lỗi parser hoặc input vượt giới hạn thường cần từ chối hoặc review.

## 11. Antivirus, sandbox và Content Disarm and Reconstruction

Các công cụ kiểm tra malware và CDR có thể giảm rủi ro nhưng không thay thế parser isolation hoặc validation.

### 11.1. Antivirus scanning

Antivirus so sánh nội dung với signature và heuristic. Kết quả clean không chứng minh tệp vô hại; có thể có mẫu mới, payload chưa nhận diện hoặc lỗi trong chính scanner.

Nên:

- Dùng engine và signature được cập nhật.
- Xác minh scanner có xử lý được định dạng và kích thước đó không.
- Xử lý trạng thái timeout, unavailable hoặc scan error theo policy.
- Không công bố tệp nếu chưa đạt trạng thái kiểm tra bắt buộc.
- Lưu engine version, signature version và kết quả scan.

### 11.2. Sandbox detonation

Sandbox có thể mở tài liệu trong môi trường cô lập để quan sát hành vi. Cần giới hạn network, filesystem, clipboard, shared folder và quyền truy cập secret. Kết quả sandbox cũng có thể không phát hiện mọi hành vi, nhất là khi payload trì hoãn hoặc phát hiện môi trường ảo.

### 11.3. Content Disarm and Reconstruction

CDR tạo một bản sao mới bằng cách trích xuất nội dung được phép rồi tái dựng tài liệu, thường loại bỏ macro, script, embedded object hoặc thành phần chủ động.

Cần:

- Xác định tính năng nào bị loại bỏ.
- Kiểm tra đầu ra bằng parser độc lập hoặc policy khác.
- Giữ bản gốc trong vùng quarantine nếu cần điều tra.
- Gắn nhãn bản đã tái dựng và không khẳng định nó giống bản gốc.
- Xác minh nghiệp vụ có chấp nhận mất chữ ký, biểu mẫu hoặc định dạng không.

## 12. Metadata và dữ liệu nhúng

Metadata có thể tiết lộ thông tin không xuất hiện trên trang hiển thị:

- Tên tác giả, username hoặc tổ chức.
- Đường dẫn thư mục nội bộ.
- Tên máy, phần mềm và phiên bản.
- Lịch sử chỉnh sửa hoặc comment.
- GPS và thông tin thiết bị trong ảnh.
- Tên template, project hoặc hệ thống nguồn.
- Hidden sheet, hidden slide hoặc nội dung bị che.
- Attachment và embedded object.

Nếu tài liệu được chia sẻ ra ngoài, cần xác định metadata nào được phép phát hành. Có thể strip metadata trong bản công bố nhưng phải cân nhắc yêu cầu pháp lý, audit và tính toàn vẹn của bản gốc.

Không nên xóa metadata một cách âm thầm nếu nó là bằng chứng cần bảo toàn. Lưu bản gốc với quyền hạn chế và tạo bản phát hành riêng theo policy.

## 13. Lưu trữ, tệp tạm và phân tách tenant

### 13.1. Quarantine và vùng approved

Tách vùng:

- Quarantine: tệp mới nhận, chưa được duyệt.
- Processing: dữ liệu tạm của job.
- Approved: tài liệu hoặc kết quả được phép sử dụng.
- Rejected: tài liệu bị từ chối hoặc cần điều tra.
- Archive: bản gốc được lưu theo retention policy.

Quyền đọc/ghi phải được tách. Public download hoặc preview không được đọc trực tiếp từ quarantine.

### 13.2. Temporary files

Parser và converter có thể tạo file tạm. Cần:

- Dùng thư mục riêng cho từng job.
- Tạo tên ngẫu nhiên và không cho client chọn path.
- Giới hạn quyền truy cập và dung lượng.
- Tránh đặt trong web root hoặc thư mục thực thi.
- Dọn dẹp khi thành công, thất bại, timeout và worker crash.
- Không để job này đọc file tạm của job khác.
- Theo dõi orphan file và có tác vụ cleanup an toàn.

### 13.3. Tenant isolation

Mỗi tài liệu phải gắn với tenant, owner và policy. Kiểm tra quyền ở cả lúc upload, lúc xử lý, lúc tìm kiếm và lúc tải kết quả. Không chỉ dựa vào object key hoặc folder name do client gửi.

Cache key, temporary path, queue message và search index cần mang tenant context. Worker phải xác minh job thuộc tenant nào và chỉ có quyền truy cập tài liệu của tenant đó.

### 13.4. Storage và encryption

Sử dụng encryption at rest và in transit phù hợp. Phân quyền bucket/container theo service role, giới hạn public access, bật versioning hoặc immutability khi cần và quản lý khóa theo chính sách. Không cấp parser worker quyền liệt kê hoặc tải toàn bộ bucket nếu chỉ cần một object của job hiện tại.

## 14. Output, preview và kết quả chuyển đổi

Đầu ra từ document processing cũng cần được xem là dữ liệu cần kiểm soát. Nội dung được trích xuất có thể chứa HTML, URL, công thức spreadsheet hoặc chuỗi điều khiển.

### 14.1. Preview an toàn

- Render tài liệu trong origin riêng hoặc sandboxed viewer.
- Không dùng cookie hoặc session quyền cao của ứng dụng chính trong viewer.
- Dùng Content-Type chính xác và Content-Disposition phù hợp.
- Tránh sniff MIME không cần thiết.
- Áp dụng CSP và sandbox cho nội dung trình duyệt.
- Không cho phép script, plugin hoặc external resource nếu không cần.
- Kiểm tra quyền trước khi tạo URL tải xuống có thời hạn.

### 14.2. HTML và XSS

Nếu trích xuất văn bản hoặc HTML từ tài liệu để hiển thị, cần encode theo ngữ cảnh hoặc sanitize bằng allowlist. Không ghép nội dung tài liệu vào trang quản trị hoặc template mà không xử lý. Một tệp được scanner đánh dấu clean vẫn có thể chứa HTML nguy hiểm đối với viewer.

### 14.3. Spreadsheet formula injection

Khi xuất dữ liệu trích xuất sang CSV hoặc spreadsheet, chuỗi bắt đầu bằng ký tự có thể được ứng dụng bảng tính diễn giải thành công thức. Cần xử lý các trường dữ liệu không tin cậy theo chính sách xuất, đặc biệt khi người nhận sẽ mở file bằng spreadsheet software.

### 14.4. Đầu ra và provenance

Ghi rõ:

- File ID bản gốc và hash.
- Phiên bản parser/converter.
- Cấu hình xử lý và policy version.
- Thời điểm xử lý và worker identity.
- Hash và định dạng của output.
- Các bước scan, CDR hoặc manual review.
- Trạng thái chữ ký hoặc tính toàn vẹn nếu có.

Thông tin provenance giúp điều tra và tái tạo kết quả. Không dùng output để thay thế bản gốc khi cần bảo toàn chứng cứ.

## 15. Kiểm soát quyền và danh tính

Document processing thường gồm nhiều service identity:

- Ingestion service có quyền ghi quarantine.
- Scanner có quyền đọc input và ghi kết quả scan.
- Parser worker có quyền đọc một job và ghi output của job đó.
- Approval service có quyền chuyển trạng thái.
- Download service có quyền đọc approved object theo authorization.
- Admin tool có quyền xem trạng thái và xử lý ngoại lệ.

Mỗi identity cần quyền tối thiểu, credential ngắn hạn khi phù hợp và owner rõ ràng. Không dùng một service account có quyền đọc/ghi toàn bộ storage và database cho mọi giai đoạn.

Các hành động nhạy cảm như tải tài liệu restricted, tải bản gốc chưa xử lý, thay đổi trạng thái hoặc xóa evidence cần được audit và có thể yêu cầu xác thực tăng cường.

## 16. Inventory cho document processing

Inventory giúp biết loại tài liệu nào được nhận, thư viện nào xử lý, dữ liệu đi đâu và ai chịu trách nhiệm.

### 16.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Processing flow ID | Định danh pipeline |
| Entry point | API, email, object event, batch hoặc admin |
| Accepted formats | Định dạng và tính năng được phép |
| File limits | Byte, page, pixel, entry và thời gian |
| Parser/converter | Tên, phiên bản và dependency |
| Execution identity | Service account hoặc workload identity |
| Isolation profile | Container, sandbox, network và filesystem policy |
| Storage zones | Quarantine, temp, approved và rejected |
| Data classification | Mức nhạy cảm của nội dung |
| External references | URL, font, template hoặc resource có thể tải |
| Security checks | Signature, scan, CDR, validation và review |
| Output handling | Preview, download, search và export |
| Tenant controls | Quy tắc phân tách và authorization |
| Logging | Event, retention và dữ liệu được che |
| Owner | Nhóm chịu trách nhiệm |
| Last review | Ngày xác minh và bằng chứng |

### 16.2. Ví dụ inventory rút gọn

| Luồng | Định dạng | Parser/worker | Boundary | Kiểm soát |
|---|---|---|---|---|
| Invoice upload | PDF | PDF parser trong sandbox | Quarantine tới approved | Scan, page limit, network off |
| Contract preview | PDF/DOCX | Converter worker | Storage theo tenant | Isolated viewer, no macro |
| Image OCR | PNG/JPEG | Image decoder và OCR | Temp theo job | Pixel limit, CPU/RAM quota |
| Spreadsheet import | XLSX | OOXML parser | Import staging | Archive limits, formula neutralization |
| Email attachment | PDF/DOCX/ZIP | Ingestion worker | Mail gateway tới quarantine | Source validation, archive policy |

### 16.3. Theo dõi dependency

Ghi nhận package parser, binary converter, OCR model, antivirus engine, font package, codec và container image. Bao gồm dependency gián tiếp, phiên bản, nguồn phát hành và trạng thái hỗ trợ.

## 17. Kiểm thử document processing

Kiểm thử cần xác minh cả chức năng lẫn ranh giới bảo mật. Dùng tài liệu thử nghiệm được tạo cho mục đích kiểm tra, trong môi trường và phạm vi được phê duyệt.

### 17.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Format validation | Extension, MIME và magic bytes không khớp | Từ chối hoặc cách ly |
| Parser robustness | Tệp hỏng hoặc cấu trúc không hợp lệ | Worker lỗi có kiểm soát |
| Archive | Entry lồng sâu hoặc đường dẫn ngoài đích | Từ chối, không ghi ngoài vùng |
| Decompression | Dữ liệu bung vượt quota | Dừng job và giải phóng tài nguyên |
| PDF active content | Script hoặc embedded file | Không tự thực thi; xử lý theo policy |
| Office macro | Tài liệu có macro | Từ chối hoặc loại bỏ theo policy |
| External reference | Tài liệu tham chiếu URL ngoài | Không tải nếu chưa được cho phép |
| XML parser | DTD hoặc external entity | Bị vô hiệu hóa theo policy |
| Image dimensions | Ảnh có pixel vượt giới hạn | Từ chối trước hoặc trong decode |
| Resource limits | CPU, RAM, disk hoặc timeout vượt mức | Worker bị giới hạn và dừng an toàn |
| Isolation | Parser cố truy cập secret hoặc dữ liệu tenant khác | Bị chặn |
| Network | Parser cố kết nối Internet hoặc metadata endpoint | Bị chặn theo egress policy |
| Temp cleanup | Job lỗi hoặc worker crash | Tệp tạm được dọn theo quy trình |
| Tenant isolation | User tải output của tenant khác | Từ chối |
| Preview | HTML/SVG có nội dung chủ động | Không thực thi trong origin ứng dụng |
| Output | Nội dung trích xuất chứa công thức hoặc HTML | Được xử lý an toàn trước khi phát hành |
| Provenance | Chuyển đổi thành công | Có hash, version và processing record |
| Dependency | Parser có bản vá mới | Có quy trình đánh giá và cập nhật |

### 17.2. Kiểm thử sandbox

Trong môi trường thử nghiệm, xác minh parser worker:

- Không đọc được secret hoặc cấu hình không liên quan.
- Không truy cập dữ liệu của job khác.
- Không ghi ra ngoài thư mục output được cấp.
- Không mở kết nối mạng không được phép.
- Bị dừng khi vượt CPU, memory hoặc timeout.
- Không để lại tệp tạm sau khi hoàn tất hoặc thất bại.

### 17.3. Kiểm thử khác biệt parser

Nếu một tệp được kiểm tra bằng scanner/parser rồi được xử lý bởi converter khác, cần đánh giá sự khác biệt cách diễn giải. Trường hợp một parser chấp nhận và parser khác diễn giải khác có thể tạo ra bypass kiểm tra. Nên giảm số parser, dùng cấu hình nhất quán và kiểm thử các định dạng hỗn hợp.

## 18. Giám sát và ứng phó sự cố

### 18.1. Sự kiện cần ghi

- File ID, tenant và actor.
- Nguồn nhận và thời điểm.
- Định dạng nhận diện và kết quả validation.
- Parser/converter version và worker identity.
- Kết quả scan, CDR hoặc review.
- Thời gian CPU, memory, dung lượng và số trang/entry.
- Trạng thái job, lỗi và lý do từ chối.
- Hash bản gốc và output.
- Hành động tải xuống, chia sẻ hoặc xóa.

Không ghi nội dung tài liệu, token hoặc dữ liệu nhạy cảm đầy đủ vào log nếu không cần. Log cần có quyền truy cập hạn chế và retention phù hợp.

### 18.2. Dấu hiệu bất thường

- Một user gửi nhiều định dạng không được hỗ trợ.
- Tỷ lệ parser crash hoặc timeout tăng đột biến.
- Worker sử dụng CPU/RAM/disk vượt baseline.
- Parser tạo kết nối mạng không thuộc thiết kế.
- Một service identity truy cập nhiều tenant hoặc object ngoài job.
- Tệp bị từ chối nhưng vẫn xuất hiện trong vùng approved.
- Số lượng archive entry hoặc object nhúng tăng bất thường.
- Một parser version cũ tiếp tục nhận tài liệu sau khi có advisory.
- Tệp tạm hoặc output xuất hiện ngoài thư mục job.

### 18.3. Khi nghi ngờ parser bị khai thác

1. Cách ly worker hoặc image/parser version có dấu hiệu bị ảnh hưởng.
2. Tạm dừng định dạng hoặc tính năng liên quan nếu cần.
3. Bảo toàn log, job metadata, hash và bản gốc trong vùng hạn chế.
4. Xác định các tài liệu đã đi qua parser và khoảng thời gian liên quan.
5. Kiểm tra quyền filesystem, network egress, secret và workload identity của worker.
6. Tìm dấu hiệu đọc/ghi tệp, kết nối mạng hoặc truy cập dữ liệu ngoài phạm vi.
7. Thu hồi credential có khả năng bị lộ và cô lập workload liên quan.
8. Cập nhật parser, converter hoặc image từ nguồn đã xác minh.
9. Chạy lại kiểm thử an toàn trước khi khôi phục xử lý.
10. Xác định output đã phát hành có cần thu hồi hoặc tái tạo không.
11. Cập nhật inventory, finding và biện pháp phòng ngừa.

Không nên xóa ngay bản gốc hoặc log khi đang điều tra. Bảo toàn chứng cứ theo quy trình nội bộ và giới hạn quyền truy cập.

## 19. Những sai lầm thường gặp

- **Tin extension hoặc MIME do client gửi:** không xác minh định dạng thực tế.
- **Cho rằng antivirus clean là an toàn:** scanner không phát hiện được mọi payload và không thay thế sandbox.
- **Parse trong web process:** parser lỗi có thể chiếm quyền hoặc làm sập ứng dụng chính.
- **Chạy converter với quyền rộng:** worker có thể đọc secret, dữ liệu tenant khác hoặc ghi đè hệ thống.
- **Cho parser truy cập Internet:** external reference có thể tạo SSRF hoặc rò rỉ dữ liệu.
- **Không giới hạn dữ liệu sau giải nén:** archive bomb làm cạn tài nguyên.
- **Bật macro hoặc script tự động:** tài liệu có thể kích hoạt hành vi ngoài dự kiến.
- **Bỏ qua metadata và nội dung ẩn:** dữ liệu nhạy cảm vẫn bị phát hành.
- **Dùng chung thư mục tạm:** job có thể đọc hoặc ghi tệp của job khác.
- **Công bố output trước khi kiểm tra:** nội dung chủ động hoặc sai lệch được đưa tới người dùng.
- **Không lưu provenance:** không thể xác định parser và cấu hình đã tạo output.
- **Không cập nhật parser:** thư viện lỗi thời tiếp tục xử lý tài liệu không tin cậy.

## 20. Checklist thiết kế và vận hành

Trước khi đưa document processing vào production, hãy kiểm tra:

- [ ] Điểm vào, nguồn gửi và owner của từng luồng tài liệu đã được kiểm kê.
- [ ] Chỉ nhận các định dạng và tính năng cần thiết.
- [ ] Kiểm tra extension, MIME, signature và cấu trúc thực tế.
- [ ] Tên gốc được tách khỏi storage key nội bộ.
- [ ] Tệp mới được cách ly trước khi xử lý hoặc công bố.
- [ ] Parser/converter chạy trong worker cô lập, không có quyền dư thừa.
- [ ] Network egress bị chặn hoặc giới hạn theo allowlist.
- [ ] Macro, script, external link và embedded object có policy rõ.
- [ ] XML parser không tải external entity nếu không cần.
- [ ] Archive, page, pixel, frame, object và nesting có quota.
- [ ] CPU, RAM, disk, timeout, concurrency và queue có giới hạn.
- [ ] Tệp tạm được phân tách theo job và dọn khi lỗi.
- [ ] Tenant authorization được kiểm tra ở mọi bước.
- [ ] Preview và output được sanitize hoặc cô lập theo định dạng.
- [ ] Metadata và nội dung ẩn được xử lý theo data policy.
- [ ] Bản gốc, output và provenance được quản lý riêng.
- [ ] Parser, converter và scanner có inventory phiên bản và lịch cập nhật.
- [ ] Log không lưu nội dung hoặc secret không cần thiết.
- [ ] Có kiểm thử parser, sandbox, SSRF, resource exhaustion và tenant isolation.
- [ ] Có quy trình ứng phó khi parser hoặc worker bị xâm phạm.

## 21. Ví dụ thực hành: xử lý hóa đơn PDF

Giả sử một ứng dụng cho phép khách hàng tải hóa đơn PDF để hệ thống trích xuất số hóa đơn, ngày phát hành và tổng tiền.

### 21.1. Luồng xử lý

1. API xác thực người dùng và kiểm tra quyền tạo hồ sơ hóa đơn.
2. Ingestion service kiểm tra kích thước request, tạo file ID và storage key ngẫu nhiên.
3. Tệp được ghi vào quarantine riêng theo tenant.
4. Validator kiểm tra signature, cấu trúc PDF, số trang và kích thước.
5. Antivirus scan và policy check được thực hiện; trạng thái lỗi hoặc timeout không được coi là clean.
6. Parser worker chạy trong sandbox, không có network egress và chỉ đọc tệp của job.
7. Worker render trang với giới hạn pixel, sau đó OCR trích xuất văn bản.
8. Kết quả OCR được kiểm tra schema và gắn nguồn gốc là dữ liệu trích xuất tự động.
9. Business validation kiểm tra định dạng số hóa đơn, ngày và tổng tiền; trường hợp không chắc chắn chuyển sang review.
10. Kết quả và bản PDF được lưu theo quyền tenant; bản gốc giữ nguyên hash.
11. Preview dùng viewer cô lập và URL tải xuống có thời hạn.
12. Processing record lưu parser version, policy version, hash và kết quả kiểm tra.

### 21.2. Ranh giới và quyền

- Ingestion service chỉ ghi quarantine.
- Parser worker chỉ đọc input của job và ghi output riêng.
- OCR worker không truy cập database production.
- Approval service mới được chuyển trạng thái sang approved.
- Download service xác minh user, tenant và quyền trên hóa đơn.
- Admin có thể xem trạng thái xử lý; truy cập bản gốc cần quyền riêng và audit.

### 21.3. Kiểm thử

- PDF giả định dạng hoặc cấu trúc lỗi phải bị từ chối/cách ly.
- PDF có số trang hoặc kích thước render vượt quota phải dừng an toàn.
- Worker không truy cập được metadata endpoint hoặc tài liệu tenant khác.
- OCR output chứa HTML hoặc chuỗi điều khiển không được thực thi khi hiển thị.
- User tenant A không thể tải hóa đơn tenant B.
- Parser crash không làm gián đoạn API upload.
- Tệp tạm được dọn sau timeout và worker restart.
- Bản gốc và output có hash, version và trạng thái riêng.

Ví dụ này cho thấy document processing là một pipeline có nhiều trust boundary. Việc bảo vệ từng bước giúp giới hạn tác động nếu một tệp hoặc parser có vấn đề.

## 22. Tự kiểm tra

1. Vì sao tài liệu từ người dùng đã đăng nhập vẫn phải được xem là dữ liệu không tin cậy?
2. Vì sao extension và MIME type không đủ để xác định định dạng tệp?
3. Parser sandbox cần giới hạn những quyền và tài nguyên nào?
4. External reference trong PDF, Office hoặc SVG có thể tạo ra rủi ro gì?
5. Vì sao phải giới hạn kích thước sau giải nén và kích thước pixel?
6. Antivirus, sandbox và CDR có vai trò khác nhau như thế nào?
7. Vì sao bản gốc, bản chuyển đổi và provenance cần được quản lý riêng?
8. Làm thế nào để bảo đảm parser worker không truy cập dữ liệu tenant khác?

Document processing mở rộng attack surface qua parser, converter, OCR, archive, nội dung nhúng và các bước phát hành kết quả. Một thiết kế an toàn giới hạn định dạng, cách ly tệp mới nhận, chạy parser với quyền tối thiểu, chặn truy cập mạng không cần thiết, đặt quota tài nguyên, bảo vệ storage và kiểm tra output trước khi công bố. Inventory, provenance, cập nhật dependency và giám sát giúp duy trì kiểm soát khi định dạng, thư viện và luồng xử lý thay đổi.
