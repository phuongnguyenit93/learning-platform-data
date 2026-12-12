# Allowlist tên file và extension theo nghiệp vụ

## Mục tiêu

Tên file và phần mở rộng (extension) thường được dùng để quyết định loại tài liệu được phép tải lên, cách lưu trữ và cách phục vụ file cho người dùng. Nếu ứng dụng chỉ kiểm tra tên do client gửi hoặc dùng một danh sách cấm ngắn, người dùng có thể gửi file với extension giả, tên có nhiều dấu chấm, ký tự Unicode gây nhầm lẫn hoặc đường dẫn ngoài thư mục dự kiến. File được chấp nhận cũng có thể chứa nội dung không phù hợp với chức năng nghiệp vụ.

Allowlist theo nghiệp vụ xác định rõ loại file mà từng chức năng cần nhận. Ví dụ, avatar có thể chỉ nhận JPEG, PNG hoặc WebP; chức năng nhập bảng tính có thể chỉ nhận một số định dạng spreadsheet; chức năng đính kèm hợp đồng có thể cho phép PDF và một số định dạng văn phòng đã được kiểm soát. Mỗi loại file cần có quy trình xác minh nội dung và lưu trữ phù hợp.

Sau bài học này, bạn có thể:

- Thiết kế allowlist extension riêng cho từng chức năng và mục đích sử dụng.
- Phân tích tên file theo một quy tắc nhất quán trước khi kiểm tra.
- Phát hiện tên nhiều extension, dotfile, Unicode và các dạng path bất thường.
- Kết hợp extension với MIME type, file signature và parser phù hợp.
- Lưu file bằng tên do server tạo trong vùng lưu trữ không thực thi.
- Kiểm thử các trường hợp bypass và kiểm soát file trong suốt vòng đời upload/download.

## 1. Vì sao cần allowlist theo nghiệp vụ

Extension chỉ là một phần của tên file do người gửi cung cấp. Nó không chứng minh nội dung thực tế bên trong file. Ví dụ, file tên `photo.jpg` có thể không phải ảnh JPEG; file tên `report.pdf` có thể chứa dữ liệu không hợp lệ hoặc nội dung chủ động; file tên `document.docx` có thể là archive ZIP với cấu trúc không đúng định dạng Office.

Một danh sách cấm như “chặn `.exe`, `.bat` và `.php`” thường không đủ vì:

- Có rất nhiều loại file thực thi hoặc có thể được diễn giải chủ động.
- Server, framework hoặc hệ điều hành có thể xử lý extension theo quy tắc khác nhau.
- Extension có thể viết hoa, lặp, được mã hóa hoặc kết hợp với tên gây nhầm lẫn.
- Một file có thể được phục vụ từ nơi khác hoặc được mở bởi ứng dụng phía client.
- File không nằm trong danh sách cấm vẫn có thể gây hại cho parser hoặc người mở file.

Allowlist trả lời câu hỏi cụ thể: **chức năng này cần nhận chính xác những định dạng nào?** Nếu một chức năng chỉ cần ảnh raster, không có lý do để chấp nhận mọi loại file rồi cố loại trừ một số extension nguy hiểm.

| Chức năng | Allowlist minh họa | Lý do |
| --- | --- | --- |
| Avatar | `.jpg`, `.jpeg`, `.png`, `.webp` | Chỉ cần ảnh raster đã xác minh và có thể tái mã hóa |
| Import dữ liệu | `.csv` hoặc `.xlsx` theo yêu cầu | Chỉ nhận định dạng mà bộ import hỗ trợ |
| Tài liệu đính kèm | `.pdf` | Quy trình xem/tải PDF được kiểm soát riêng |
| Âm thanh | `.mp3`, `.wav` hoặc định dạng sản phẩm hỗ trợ | Bộ giải mã và giới hạn dung lượng được xác định |
| Gói cấu hình | Không nhận archive tùy ý nếu không cần | Archive cần kiểm soát cấu trúc và giải nén riêng |

Đây là ví dụ, không phải danh sách cho mọi hệ thống. Quyết định cho phép phải dựa trên nhu cầu nghiệp vụ, thư viện xử lý, khả năng quét và cách file sẽ được lưu hoặc hiển thị.

## 2. Xác định policy trước khi viết validator

Mỗi chức năng upload nên có một policy riêng, thay vì một danh sách extension dùng chung toàn ứng dụng. Policy cần trả lời:

1. Người dùng được tải lên loại nội dung nào và để làm gì?
2. Những extension nào được phép? Có extension kép như `.tar.gz` hay không?
3. MIME type dự kiến và file signature nào phải khớp?
4. File có được xem trực tiếp trong browser hay chỉ được tải xuống?
5. Có cần giải mã, chuyển đổi, quét malware hoặc sandbox parser không?
6. Kích thước, số lượng file và thời gian xử lý tối đa là bao nhiêu?
7. Ai có quyền xem, tải, thay thế hoặc xóa file?
8. File sẽ được lưu ở đâu và được phục vụ qua origin nào?

Ví dụ, chức năng avatar có thể yêu cầu JPEG/PNG/WebP, giới hạn kích thước, giải mã ảnh rồi tái mã hóa sang định dạng raster chuẩn. Chức năng nhập bảng tính có thể cho phép `.xlsx`, nhưng cần kiểm tra cấu trúc package, giới hạn số sheet/row/cell và xử lý trong môi trường có giới hạn tài nguyên.

Không mở rộng allowlist chỉ vì người dùng yêu cầu một định dạng mới. Trước khi thêm extension, cần xác định parser, cách xác minh nội dung, rủi ro active content, cách phục vụ và test tương ứng.

## 3. Phân tích tên file trước khi kiểm tra extension

### 3.1. Chỉ nhận tên, không nhận đường dẫn lưu trữ từ client

Trình duyệt có thể gửi tên file gốc trong multipart request. Tên này chỉ nên được xem là metadata không tin cậy. Không dùng đường dẫn đầy đủ do client gửi làm đường dẫn ghi file trên server.

Ví dụ, client có thể gửi một giá trị trông như:

```text
../../private/config.yml
```

Nếu ứng dụng nối trực tiếp giá trị đó vào thư mục upload, nó có thể ghi ra ngoài thư mục dự kiến. Với tên file upload, hãy loại bỏ mọi thành phần path theo API/framework phù hợp, kiểm tra separator theo môi trường được hỗ trợ và tốt nhất chỉ lưu file bằng một định danh do server tạo.

Không giả định rằng browser luôn gửi basename. Client tự tạo request có thể gửi chuỗi tùy ý trong trường filename.

### 3.2. Chuẩn hóa có chủ đích

Trước khi lấy extension, hãy áp dụng một quy trình chuẩn hóa được định nghĩa rõ:

- Giới hạn độ dài tên theo số byte và/hoặc số ký tự phù hợp với hệ thống lưu trữ.
- Từ chối ký tự NUL, ký tự điều khiển và các separator không được phép trong tên hiển thị.
- Xác định Unicode normalization policy, thường là NFC nếu cần tên Unicode ổn định.
- Xử lý khoảng trắng đầu/cuối và dấu chấm cuối theo quy tắc của nền tảng lưu trữ.
- Từ chối tên rỗng, `.` hoặc `..` và các tên đặc biệt của hệ điều hành đích.
- Không decode percent-encoding nhiều lần hoặc tự sửa chuỗi theo nhiều quy tắc khác nhau ở các tầng.

Canonicalization phải nhất quán giữa validator, storage layer, antivirus pipeline và download handler. Nếu một tầng kiểm tra tên sau NFC nhưng tầng khác lưu tên trước normalization, có thể phát sinh va chạm hoặc kiểm tra sai.

### 3.3. Ký tự Unicode và tên gây nhầm lẫn

Tên file có thể chứa ký tự đồng dạng (confusable), ký tự kết hợp hoặc ký tự điều khiển hướng văn bản. Ví dụ, dấu chấm nhìn thấy trong tên có thể không phải dấu chấm ASCII U+002E; một số ký tự có thể làm extension hiển thị khác với cách parser xử lý.

Đối với extension, nên giới hạn cú pháp vào tập ký tự ASCII nhỏ đã định nghĩa, ví dụ dấu chấm ASCII và chữ cái ASCII không phân biệt hoa/thường. Tên hiển thị có thể hỗ trợ Unicode theo policy riêng, nhưng không dùng ký tự Unicode trông giống dấu chấm để xác định extension. Có thể lưu tên gốc để hiển thị sau khi encode đúng context, trong khi extension và storage key được tạo theo quy tắc chuẩn hóa riêng.

Không dùng font hoặc phép thay thế ký tự để suy đoán extension. Hãy parse tên theo quy tắc rõ ràng và kiểm tra phần mở rộng ASCII được xác định từ basename đã xử lý.

## 4. Lấy và kiểm tra extension đúng cách

### 4.1. Extension cuối và extension kép

Một tên như `report.final.pdf` có extension cuối là `.pdf`. Một tên như `archive.tar.gz` có thể dùng extension kép `.tar.gz` nếu sản phẩm hỗ trợ định dạng này. Hãy định nghĩa rõ các extension kép được phép và so khớp theo danh sách cố định; không tự động coi mọi chuỗi sau dấu chấm đầu tiên là extension.

Một số ví dụ cần policy rõ:

| Tên | Cách xem xét |
| --- | --- |
| `photo.jpg` | Extension cuối `.jpg` |
| `report.final.pdf` | Extension cuối `.pdf`; các dấu chấm trong basename được phép nếu policy cho phép |
| `archive.tar.gz` | Chỉ nhận `.tar.gz` nếu định dạng kép được khai báo rõ |
| `invoice.pdf.exe` | Extension cuối `.exe`; không được chấp nhận như PDF |
| `photo.jpg.php` | Extension cuối không nằm trong allowlist ảnh; từ chối |
| `.env` | Dotfile; không có extension theo cách tách thông thường, cần policy riêng |
| `report.` | Tên kết thúc bằng dấu chấm; nên từ chối hoặc xử lý theo quy tắc rõ ràng |

Không chỉ tìm xem tên có chứa `.pdf` hoặc `.jpg` ở bất kỳ vị trí nào. `invoice.pdf.exe` không phải file PDF hợp lệ chỉ vì chuỗi có `.pdf`.

### 4.2. So sánh không phân biệt hoa/thường

Hệ thống lưu trữ hoặc server có thể xử lý extension khác nhau về chữ hoa/thường. Để tránh khác biệt, hãy chuẩn hóa extension theo một quy tắc thống nhất, ví dụ chuyển phần extension ASCII sang chữ thường rồi so sánh với allowlist:

```text
allowedExtensions = { ".jpg", ".jpeg", ".png", ".webp" }

basename = extractBasename(untrustedFilename)
extension = extractFinalAsciiExtension(basename)
normalizedExtension = asciiLowercase(extension)

if normalizedExtension not in allowedExtensions:
    reject("unsupported_file_extension")
```

Đây là pseudocode. Hàm `extractBasename` và `extractFinalAsciiExtension` phải tuân theo policy về separator, Unicode và extension kép; không dùng một phép cắt chuỗi đơn giản cho mọi nền tảng.

### 4.3. Dotfile và tên dành riêng

Tên bắt đầu bằng dấu chấm như `.env` hoặc `.config` có thể là file cấu hình, không phải extension thông thường. Nếu nghiệp vụ không cần dotfile, hãy từ chối chúng. Trên Windows, các tên thiết bị như `CON`, `PRN`, `AUX`, `NUL`, `COM1` hoặc `LPT1` có quy tắc đặc biệt; dấu chấm hoặc khoảng trắng cuối tên cũng có thể bị xử lý khác nhau. Trên một số filesystem, dấu hai chấm có thể mở đường cho alternate data stream.

Nếu ứng dụng hỗ trợ nhiều hệ điều hành, hãy dùng storage key do server tạo để tránh phụ thuộc tên người dùng trên filesystem. Nếu cần giữ original filename, lưu như metadata và kiểm tra theo policy trước khi hiển thị hoặc đưa vào header download.

## 5. Allowlist extension không đủ để xác minh loại file

Extension là tín hiệu đầu tiên, không phải bằng chứng nội dung. Kẻ gửi có thể đổi tên executable thành `.jpg`, gửi MIME type giả hoặc tạo file có cấu trúc khác với extension.

Hãy kết hợp nhiều lớp:

1. **Extension allowlist:** tên có phần mở rộng được chức năng cho phép không?
2. **MIME type:** request khai báo loại nội dung nào? Đây chỉ là thông tin do client cung cấp, không đáng tin độc lập.
3. **File signature/magic bytes:** byte đầu hoặc cấu trúc đặc trưng có khớp định dạng mong đợi không?
4. **Parser/decoder:** thư viện xử lý có thể parse file thành công và xác nhận cấu trúc không?
5. **Quét và chuyển đổi:** có cần malware scanning, content disarm/reconstruction hoặc tái mã hóa không?

Ví dụ, với avatar, ứng dụng có thể kiểm tra extension `.jpg`, MIME type hợp lý, giải mã bằng thư viện ảnh và tái mã hóa thành JPEG/WebP mới. Tệp được tạo lại sẽ không giữ nguyên mọi metadata hoặc cấu trúc tùy ý của file gốc.

Không tin `Content-Type` trong multipart request vì client có thể tự đặt giá trị. Không chỉ dựa vào magic bytes vì file polyglot hoặc file có header hợp lệ nhưng phần còn lại độc hại vẫn có thể tồn tại. Parser phải chạy trong giới hạn tài nguyên và được cập nhật.

## 6. Ví dụ policy upload theo nghiệp vụ

Một policy cho avatar có thể mô tả:

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| Extension | `.jpg`, `.jpeg`, `.png`, `.webp` |
| MIME type được kỳ vọng | `image/jpeg`, `image/png`, `image/webp` |
| Xác minh nội dung | Magic bytes và giải mã bằng thư viện ảnh |
| Xử lý | Decode, kiểm tra kích thước pixel, tái mã hóa raster |
| Kích thước | Ví dụ tối đa 5 MiB và giới hạn chiều rộng/chiều cao |
| Lưu trữ | Storage key ngẫu nhiên do server tạo, ngoài webroot |
| Phục vụ | Image endpoint có authorization và content type do server xác định |

Một policy cho tài liệu PDF có thể khác:

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| Extension | Chỉ `.pdf` |
| MIME type | `application/pdf` là tín hiệu tham khảo |
| Xác minh nội dung | Parser PDF được duy trì, kiểm tra cấu trúc và giới hạn đối tượng |
| Quét | Malware scanning hoặc CDR theo mức độ rủi ro |
| Lưu trữ | Tên do server tạo, không thực thi và không nằm trong webroot |
| Phục vụ | Ưu tiên tải xuống với `Content-Disposition: attachment`; chỉ inline nếu viewer và policy đã được đánh giá |

Các giá trị kích thước là ví dụ, cần dựa trên nhu cầu và khả năng hệ thống. Không dùng cùng policy cho avatar và tài liệu hợp đồng chỉ vì cả hai đều là file upload.

## 7. Tên lưu trữ nên do server tạo

Sau khi file được chấp nhận, không cần dùng tên gốc của người dùng làm tên vật lý trên filesystem hoặc object storage. Tạo storage key ngẫu nhiên hoặc định danh bất biến, ví dụ UUID, và lưu original filename riêng nếu nghiệp vụ cần hiển thị:

```text
storage key: uploads/2026/12/8f2d...c91a
original name: Bao-cao-thang-12.pdf
validated extension: .pdf
detected media type: application/pdf
owner: tenant-42 / user-108
```

Lợi ích:

- Không để tên người dùng quyết định đường dẫn ghi file.
- Tránh path traversal và va chạm tên.
- Giảm nguy cơ server thực thi file do extension của tên gốc.
- Có thể thay đổi tên hiển thị mà không di chuyển file vật lý.
- Dễ áp dụng authorization theo file ID và owner.

Storage key phải được tạo bằng bộ sinh ngẫu nhiên an toàn hoặc ID không thể đoán phù hợp với thiết kế. Không dùng tên gốc để tạo thư mục hoặc nối vào đường dẫn. Khi đọc file, lấy storage key từ bản ghi đã được phân quyền, sau đó resolve bên trong storage root đã cấu hình.

## 8. Lưu trữ và phục vụ file an toàn

### 8.1. Lưu ngoài webroot

Lưu file upload ngoài thư mục webroot hoặc trong object storage không có quyền thực thi. Không để web server tự động chạy script hoặc diễn giải nội dung upload. Nếu buộc phải lưu trong vùng có thể truy cập web, cấu hình riêng để tắt thực thi và không cho phép directory listing.

### 8.2. Content-Type và Content-Disposition

Khi phục vụ file, server nên xác định content type từ loại file đã xác minh, không tin metadata do client gửi. Với file có thể chứa nội dung chủ động hoặc định dạng phức tạp, cân nhắc:

```http
Content-Disposition: attachment; filename="download.pdf"
X-Content-Type-Options: nosniff
```

`Content-Disposition: attachment` yêu cầu browser xử lý như tải xuống trong các trường hợp hỗ trợ. `nosniff` giảm nguy cơ trình duyệt tự suy đoán MIME type trong một số ngữ cảnh. Cả hai không thay thế kiểm tra nội dung và quyền truy cập.

Nếu cần hỗ trợ tên Unicode trong `Content-Disposition`, dùng thư viện/framework tạo header theo chuẩn, gồm `filename` fallback và `filename*` khi phù hợp. Không nối trực tiếp tên người dùng vào header vì CR/LF hoặc ký tự đặc biệt có thể gây header injection hoặc lỗi parser. Tên hiển thị cũng phải được encode đúng khi render HTML.

### 8.3. Phục vụ từ origin riêng

Với nội dung người dùng tải lên có thể chứa HTML, SVG hoặc định dạng chủ động, cân nhắc phục vụ từ một origin riêng không chia sẻ cookie hoặc quyền với ứng dụng chính. Điều này giúp giảm tác động nếu browser diễn giải file như nội dung web. Dùng CSP và header phù hợp cho origin phục vụ file, đồng thời giới hạn khả năng truy cập dữ liệu ứng dụng.

## 9. Archive và định dạng phức tạp

Nếu nghiệp vụ cho phép ZIP, TAR hoặc định dạng archive khác, extension allowlist chưa đủ. Khi giải nén, phải kiểm tra từng entry:

- Từ chối đường dẫn tuyệt đối và path có `..` vượt khỏi extraction root.
- Chuẩn hóa separator theo nền tảng và xác minh đường dẫn cuối vẫn nằm trong thư mục đích.
- Từ chối symlink hoặc hard link nếu không có use case và policy rõ ràng.
- Giới hạn số entry, tổng dung lượng sau giải nén, kích thước từng entry và tỷ lệ nén.
- Tránh ghi đè file đã có hoặc tạo tên trùng sau canonicalization.
- Không thực thi script hoặc chương trình từ archive.

Đây là nhóm rủi ro thường được gọi là path traversal trong archive extraction hoặc Zip Slip. Hãy dùng thư viện archive được duy trì và kiểm tra từng entry trước khi ghi. Không tin đường dẫn bên trong archive chỉ vì file ngoài đã qua extension allowlist.

## 10. Luồng xử lý upload tham khảo

```text
Nhận request upload
        |
        v
Xác thực người dùng và quyền của chức năng
        |
        v
Giới hạn request bytes, số file và thời gian
        |
        v
Lấy basename, kiểm tra tên và chuẩn hóa theo policy
        |
        v
Kiểm tra extension bằng allowlist của chức năng
        |
        v
Đối chiếu MIME type và file signature
        |
        v
Parse / decode trong giới hạn tài nguyên
        |
        v
Quét malware hoặc tái tạo nội dung nếu cần
        |
        v
Tạo storage key do server sinh và lưu ngoài webroot
        |
        v
Lưu metadata, owner, loại đã xác minh và trạng thái xử lý
        |
        v
Chỉ phục vụ file sau khi hoàn tất kiểm tra và authorization
```

Nếu bước xác minh hoặc quét thất bại, file phải ở trạng thái quarantine hoặc bị xóa theo policy; không phục vụ file chưa được duyệt. Cần tránh race condition trong đó file có thể được tải xuống trước khi pipeline quét hoàn tất.

## 11. Ví dụ pseudocode kiểm tra extension

```text
function validateUploadName(originalName, policy):
    if not isString(originalName) or byteLength(originalName) > policy.maxNameBytes:
        reject("invalid_filename")

    if containsNulOrControlCharacters(originalName):
        reject("invalid_filename")

    basename = extractBasenameUsingSupportedPathRules(originalName)
    normalizedName = normalizeUnicodeNFC(basename)

    if normalizedName is empty or normalizedName is "." or normalizedName is "..":
        reject("invalid_filename")

    if hasTrailingDotOrDisallowedWhitespace(normalizedName):
        reject("invalid_filename")

    extension = extractAllowedAsciiExtension(normalizedName, policy.compoundExtensions)
    if asciiLowercase(extension) not in policy.allowedExtensions:
        reject("unsupported_file_extension")

    return normalizedName, asciiLowercase(extension)
```

Sau bước này, ứng dụng vẫn phải xác minh MIME type, signature và cấu trúc nội dung. Hàm trên chỉ kiểm tra tên theo policy; nó không chứng minh file là định dạng được khai báo. Trong triển khai thực tế, dùng API path và Unicode của nền tảng, kiểm thử trên các hệ điều hành được hỗ trợ và không dùng kết quả `basename` để tạo đường dẫn lưu trữ.

## 12. Kiểm thử allowlist tên file và extension

Kiểm thử cần bao gồm tên hợp lệ, tên mơ hồ và nội dung không khớp extension:

| Nhóm | Tên hoặc nội dung thử | Kết quả mong đợi |
| --- | --- | --- |
| Extension hợp lệ | `avatar.PNG` trong chức năng ảnh | Chấp nhận extension sau chuẩn hóa chữ hoa/thường và tiếp tục xác minh nội dung |
| Extension không hỗ trợ | `payload.exe` trong chức năng ảnh | Từ chối |
| Double extension | `photo.jpg.exe`, `invoice.pdf.js` | Xác định extension cuối và từ chối nếu không nằm trong allowlist |
| Compound extension | `backup.tar.gz` | Chỉ chấp nhận nếu `.tar.gz` được khai báo rõ |
| Dotfile | `.env`, `.config` | Từ chối nếu policy không hỗ trợ dotfile |
| Trailing dot/space | `photo.jpg.`, `photo.jpg ` | Từ chối hoặc xử lý theo policy nền tảng thống nhất |
| Path traversal | `../../outside/file.jpg`, đường dẫn có `\\` | Không dùng path client để ghi; storage key do server tạo |
| Unicode lookalike | Tên có dấu chấm hoặc chữ extension đồng dạng Unicode | Không nhận ký tự thay thế ASCII trong extension |
| Control/NUL | Tên chứa NUL, CR, LF hoặc ký tự điều khiển | Từ chối |
| Reserved name | `CON`, `NUL`, tên thiết bị Windows hoặc ADS | Từ chối/đổi tên theo policy; storage key không phụ thuộc tên gốc |
| MIME mismatch | Tên `.jpg` nhưng khai báo `application/pdf` | Từ chối hoặc đưa vào quy trình kiểm tra phù hợp |
| Signature mismatch | Tên `.png` nhưng byte đầu không phải PNG | Từ chối |
| Malformed file | Header ảnh đúng nhưng file không decode được | Từ chối hoặc quarantine |
| Polyglot/active content | Nội dung có nhiều cách diễn giải | Dùng parser, chuyển đổi hoặc quarantine theo risk policy |
| Archive traversal | Entry có `../` hoặc đường dẫn tuyệt đối | Từ chối entry; không ghi ra ngoài extraction root |
| Concurrent upload | Hai file cùng tên được tải đồng thời | Không ghi đè hoặc va chạm vì storage key do server tạo |

Kiểm thử cả endpoint upload, pipeline xử lý nền, storage layer và download handler. Xác nhận file chưa quét không thể truy cập, quyền owner/tenant được kiểm tra khi tải xuống và response header được tạo từ metadata đã xác minh.

## 13. Danh sách rà soát khi triển khai

- Mỗi chức năng có allowlist extension riêng theo nhu cầu nghiệp vụ không?
- Allowlist có được định nghĩa theo extension ASCII chuẩn hóa và extension kép được khai báo rõ không?
- Tên file có được xem là metadata không tin cậy, không dùng làm đường dẫn lưu trữ không?
- Có kiểm tra dotfile, double extension, trailing dot/space, Unicode và ký tự điều khiển không?
- MIME type do client gửi có được xem là tín hiệu không đáng tin độc lập không?
- Có xác minh file signature và parse/decode bằng thư viện được duy trì không?
- Có giới hạn kích thước, số file, số pixel, số entry và thời gian xử lý không?
- File có được quét, chuyển đổi hoặc quarantine theo loại nội dung không?
- Storage key có do server tạo và file có được lưu ngoài webroot không?
- Download handler có authorization, Content-Type và Content-Disposition an toàn không?
- Archive có kiểm tra path traversal, symlink và tổng dung lượng sau giải nén không?
- Bộ kiểm thử có tên mơ hồ, nội dung giả extension, polyglot và upload đồng thời không?

Allowlist tên file và extension theo nghiệp vụ giúp ứng dụng chỉ tiếp nhận những định dạng thực sự cần thiết. Khi kết hợp chuẩn hóa tên, xác minh MIME/signature, parser an toàn, storage key do server tạo và kiểm soát download, extension trở thành một phần của policy nhiều lớp thay vì được xem như bằng chứng duy nhất về độ an toàn của file.
