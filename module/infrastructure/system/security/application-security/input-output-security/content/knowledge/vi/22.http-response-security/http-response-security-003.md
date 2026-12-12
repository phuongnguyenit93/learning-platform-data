# Content-Disposition an toàn khi tải file

Khi ứng dụng trả một tệp qua HTTP, header Content-Disposition giúp trình duyệt biết nội dung nên được hiển thị trực tiếp hay được đề xuất tải xuống, đồng thời có thể cung cấp tên file gợi ý cho người dùng. Header này thường xuất hiện trong chức năng xuất báo cáo, tải hóa đơn, tải tài liệu, tải tệp đính kèm và tải nội dung do người dùng tạo.

Tên file thường đến từ metadata, tên gốc của tệp tải lên hoặc dữ liệu nghiệp vụ. Nếu đưa nguyên văn tên đó vào header, ứng dụng có thể gặp header injection qua ký tự CR/LF, tên đường dẫn chứa dấu phân cách, tên gây nhầm lẫn khi hiển thị hoặc khác biệt xử lý giữa trình duyệt và hệ điều hành. Một file có phần mở rộng gây hiểu nhầm cũng có thể khiến người dùng mở nhầm loại nội dung.

Bài học này thuộc phạm vi bảo vệ HTTP response trong kiểm soát dữ liệu đầu vào và đầu ra. Mục tiêu là tạo Content-Disposition theo chuẩn, xử lý tên file an toàn, xác định đúng loại nội dung và kiểm thử hành vi tải xuống trong các trình duyệt được hỗ trợ.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt attachment và inline theo mục đích phản hồi.
- Hiểu vai trò của filename và filename* trong Content-Disposition.
- Tạo tên file gợi ý mà không đưa dữ liệu tùy ý vào header.
- Ngăn CR/LF injection, path disclosure và tên file gây nhầm lẫn.
- Xử lý tên file Unicode và tên dự phòng tương thích.
- Giữ phần mở rộng phù hợp với loại nội dung đã xác minh.
- Kết hợp Content-Disposition với Content-Type, X-Content-Type-Options và cache policy.
- Không coi attachment là biện pháp thay thế kiểm tra nội dung tệp.
- Kiểm thử header, browser behavior, proxy và các trường hợp tên file bất thường.

## 1. Content-Disposition có vai trò gì?

Content-Disposition là HTTP response header mô tả cách nội dung được trình bày. Trong luồng tải tệp, hai disposition type thường gặp là:

| Giá trị | Mục đích | Hành vi mong đợi |
|---|---|---|
| attachment | Đề xuất trình duyệt tải nội dung xuống | Trình duyệt thường mở hộp thoại lưu hoặc tải về |
| inline | Đề xuất hiển thị nội dung ngay trong trình duyệt nếu có thể | Trình duyệt có thể render theo Content-Type và chính sách của nó |

Ví dụ tải file:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

Ví dụ hiển thị PDF trong trình duyệt:

~~~http
Content-Type: application/pdf
Content-Disposition: inline; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

Disposition là chỉ dẫn cho user agent, không phải cam kết tuyệt đối. Người dùng có thể cấu hình trình duyệt, mở file sau khi tải hoặc dùng ứng dụng khác. Một số loại nội dung được browser hỗ trợ có thể được hiển thị ngay cả khi ứng dụng mong muốn hành vi khác. Vì vậy, không dùng Content-Disposition làm ranh giới duy nhất để bảo vệ nội dung nguy hiểm.

### 1.1 Khi nào dùng attachment?

Dùng attachment cho nội dung mà sản phẩm muốn người dùng tải xuống, ví dụ:

- Báo cáo PDF hoặc CSV đã được tạo từ dữ liệu nghiệp vụ.
- Bản xuất dữ liệu theo quyền của người dùng.
- Tài liệu hoặc tệp đính kèm do người dùng tải lên.
- Gói dữ liệu hoặc bản sao lưu mà người dùng được phép nhận.
- File định dạng cần mở bằng ứng dụng bên ngoài.

Trước khi gửi, server vẫn phải xác thực người dùng, kiểm tra quyền truy cập vào đúng tài nguyên và xác định loại nội dung. Không để người dùng đoán hoặc sửa ID trong URL để tải tệp của tài khoản khác.

### 1.2 Khi nào dùng inline?

Dùng inline khi sản phẩm chủ động muốn trình duyệt hiển thị nội dung, ví dụ PDF preview hoặc ảnh. Chỉ cho phép với loại nội dung đã được kiểm tra và có chính sách phục vụ phù hợp.

Cần đặc biệt cẩn thận với HTML, SVG, XML và các định dạng có thể chứa nội dung chủ động hoặc tham chiếu tài nguyên khác. Nếu phải hiển thị nội dung không tin cậy, cân nhắc sanitize, chuyển đổi sang định dạng an toàn hoặc phục vụ từ origin riêng biệt không mang cookie/credential của ứng dụng chính.

Không dùng inline chỉ vì file có phần mở rộng trông quen thuộc. Phần mở rộng do người dùng đặt không xác minh được nội dung thực tế.

## 2. filename và filename*

Content-Disposition có thể chứa tham số filename để cung cấp tên file. Với tên có ký tự ngoài ASCII, RFC 6266 mô tả cách dùng filename* theo cơ chế extended parameter; RFC 8187 quy định cách mã hóa giá trị mở rộng trong HTTP header.

Một header có thể cung cấp cả tên ASCII dự phòng và tên Unicode:

~~~http
Content-Disposition: attachment; filename="report-2026.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%202026.pdf
~~~

Trong ví dụ:

- filename là tên dự phòng tương thích với user agent không xử lý filename*.
- filename* chỉ rõ charset UTF-8 và chứa tên được percent-encode theo quy tắc extended parameter.
- User agent hỗ trợ filename* nên ưu tiên tên mở rộng khi cả hai tham số cùng xuất hiện theo RFC 6266.

Không tự tạo header bằng cách nối chuỗi tùy ý. Dùng API hoặc thư viện HTTP hiểu Content-Disposition và hỗ trợ filename/filename* đúng chuẩn.

### 2.1 Vì sao không chỉ dùng filename?

filename dạng quoted-string có giới hạn biểu diễn và tương thích đối với một số ký tự. Tên tiếng Việt, tiếng Trung, tiếng Nhật hoặc các ký tự Unicode khác có thể bị thay thế, hiển thị sai hoặc bị xử lý khác nhau giữa các client cũ.

filename* cho phép biểu diễn tên Unicode bằng UTF-8 và percent encoding. Khi cần hỗ trợ nhiều trình duyệt, nên dùng thư viện tạo đồng thời filename dự phòng và filename*.

### 2.2 Không tự percent-encode cả header

Percent encoding của filename* áp dụng cho giá trị mở rộng theo quy tắc HTTP. Không percent-encode toàn bộ header hoặc tự encode một chuỗi đã được encode. Việc encode sai có thể làm tên file hiển thị thành chuỗi phần trăm hoặc phá cú pháp.

Không dùng encodeURIComponent rồi giả định kết quả luôn là giá trị filename* hợp lệ. Quy tắc extended parameter có tập attr-char và cách biểu diễn riêng. Hãy dùng thư viện chuẩn đã được kiểm thử cho Content-Disposition.

## 3. Tên file là dữ liệu không tin cậy

Tên file có thể đến từ:

- Tên file gốc trong multipart upload.
- Tên do người dùng nhập trong biểu mẫu.
- Tên được lưu trong database.
- Metadata từ hệ thống tích hợp.
- Tên được tạo từ nội dung báo cáo hoặc dữ liệu nghiệp vụ.
- Tên được lấy từ một URL hoặc header của dịch vụ bên ngoài.

Ngay cả khi tên đã được lưu trong database, nó vẫn có thể chứa dữ liệu không tin cậy. Không dùng trực tiếp tên gốc làm giá trị header.

### 3.1 Tách tên hiển thị khỏi đường dẫn lưu trữ

Tên file trong Content-Disposition chỉ là tên gợi ý cho phía client. Nó không phải đường dẫn filesystem và không được dùng để xác định vị trí file trên server.

Thiết kế nên tách biệt:

- **Storage key:** ID nội bộ hoặc tên ngẫu nhiên dùng để tìm nội dung trong storage.
- **Display filename:** tên đã được kiểm tra để hiển thị hoặc gợi ý tải xuống.
- **Detected media type:** loại nội dung được xác định theo pipeline upload hoặc nội dung file.
- **Approved extension:** phần mở rộng do server chọn theo media type được chấp nhận.

Không ghép display filename vào đường dẫn server. Không cho tên file từ request quyết định thư mục hoặc object key trong storage.

### 3.2 Loại bỏ path component

Tên file có thể chứa đường dẫn như:

~~~text
../../private/report.pdf
C:\Users\Public\report.pdf
folder/subfolder/report.pdf
~~~

Server nên lấy tên cuối cùng theo chính sách nền tảng hoặc xử lý cả dấu phân cách slash và backslash trước khi tạo tên hiển thị. Không đưa path component vào header và không để lộ đường dẫn nội bộ.

Dù filename chỉ là tên gợi ý, client cũng có thể xử lý dấu phân cách khác nhau. RFC 6266 khuyến nghị recipient coi filename là advisory và không cho phép path segment chỉ định nơi lưu file. Server vẫn cần tạo tên sạch để giảm rủi ro tương thích và nhầm lẫn.

### 3.3 Chặn CR/LF và ký tự điều khiển

CR (carriage return) và LF (line feed) là ký tự xuống dòng trong HTTP header. Nếu ứng dụng nối tên file thô vào header, kẻ tấn công có thể cố chèn header mới hoặc phá cấu trúc response.

Ví dụ dữ liệu cần từ chối hoặc loại bỏ theo policy:

- CR và LF.
- NUL và các control character khác.
- Tab hoặc ký tự phân cách không được phép.
- Ký tự điều khiển Unicode.
- Dấu phân cách path.
- Tên rỗng hoặc chỉ gồm dấu chấm/khoảng trắng.

Các framework HTTP hiện đại thường từ chối giá trị header chứa CR/LF. Đây là lớp bảo vệ hữu ích nhưng không thay thế việc tạo tên file an toàn. Hãy xác thực trước khi gọi API header và xử lý lỗi rõ ràng; không bắt exception rồi âm thầm gửi header chưa kiểm soát.

### 3.4 Giới hạn độ dài

Tên file rất dài có thể làm header lớn, gây lỗi ở proxy, server hoặc client và tạo tải xử lý không cần thiết.

Đặt giới hạn theo byte UTF-8 của tên cuối cùng, không chỉ theo số ký tự trong runtime. Có thể giới hạn thêm grapheme cluster để tên hiển thị dễ đọc. Khi cắt ngắn, giữ phần mở rộng do server xác định và tránh cắt giữa một ký tự Unicode hoặc chuỗi kết hợp.

Nếu tên không hợp lệ hoặc rỗng, dùng tên dự phòng do server tạo, ví dụ download-<id>.pdf.

## 4. Unicode, ký tự vô hình và tên gây nhầm lẫn

Tên file quốc tế hóa cần hỗ trợ Unicode, nhưng không phải mọi code point đều phù hợp cho tên hiển thị.

Các vấn đề thường gặp:

- Dạng Unicode tương đương có thể có nhiều biểu diễn code point.
- Ký tự zero-width làm tên nhìn giống nhau nhưng so sánh khác nhau.
- Ký tự bidi có thể đảo thứ tự hiển thị một phần tên hoặc phần mở rộng.
- Ký tự đồng dạng từ hệ chữ khác có thể làm tên giả mạo một file đáng tin.
- Dấu kết hợp hoặc ký tự điều khiển có thể gây khó đọc trong hộp thoại lưu file.

### 4.1 Chuẩn hóa Unicode có chính sách

Có thể chuẩn hóa tên hiển thị về NFC để các biểu diễn canonical equivalent nhất quán hơn. Tuy nhiên:

- Không dùng NFKC đại trà nếu có thể làm mất khác biệt compatibility mà người dùng cần giữ.
- Không xóa mọi ký tự zero-width một cách máy móc nếu sản phẩm hỗ trợ ngôn ngữ cần chúng.
- Định nghĩa rõ ký tự điều khiển hoặc bidi control nào bị cấm trong tên file.
- Giữ tên gốc ở metadata riêng nếu cần kiểm toán, với quyền truy cập và retention phù hợp.
- Dùng tên đã chuẩn hóa và kiểm tra làm tên gợi ý cho response.

Normalization không phát hiện mọi ký tự đồng dạng. Cần thêm policy cho ký tự vô hình, bidi và tên gây nhầm lẫn.

### 4.2 Bidi control và phần mở rộng

Một tên có thể hiển thị phần mở rộng ở vị trí khác với thứ tự code point do điều khiển hướng văn bản. Điều này có thể khiến người dùng nhầm file thực thi với tài liệu hoặc ngược lại.

Với tên file tải xuống:

- Không cho phép bidi control nếu use case không cần.
- Đảm bảo extension do server gắn ở cuối theo dạng chuẩn.
- Hiển thị loại file và kích thước ở UI trước khi tải nếu phù hợp.
- Không dùng tên hiển thị làm bằng chứng xác định loại file.
- Không tin phần mở rộng do người upload cung cấp.

Nếu cần giữ tên quốc tế, áp dụng policy có hiểu biết về Unicode thay vì chỉ xóa dấu hoặc giới hạn ASCII.

## 5. Phần mở rộng phải phù hợp với nội dung thực tế

Tên file gợi ý nên phản ánh loại nội dung mà server thực sự gửi. Không giữ nguyên extension do người dùng chọn nếu nội dung đã được chuyển đổi hoặc xác định thành loại khác.

Ví dụ:

- Báo cáo PDF do server tạo → tên kết thúc bằng .pdf và Content-Type application/pdf.
- CSV do server tạo → tên kết thúc bằng .csv và Content-Type text/csv; charset cần được quy định nếu có.
- Ảnh JPEG đã kiểm tra → tên kết thúc bằng .jpg và Content-Type image/jpeg.
- Tệp tải lên không được xác định loại → không gắn extension tin cậy chỉ dựa vào tên gốc.

Dùng pipeline xác định loại nội dung từ dữ liệu, magic bytes hoặc bộ phân tích định dạng phù hợp. MIME sniffing không phải lúc nào cũng chính xác; với loại file rủi ro cao, cần allowlist định dạng và xác thực cấu trúc.

Không đổi đuôi file thành .pdf chỉ để ép trình duyệt hoặc người dùng coi file là PDF. Phần mở rộng, Content-Type và byte nội dung phải nhất quán.

### 5.1 Content-Disposition không phải kiểm tra malware

attachment không biến file độc hại thành an toàn. Người dùng vẫn có thể mở file đã tải xuống. Với tệp người dùng tải lên, cần pipeline riêng tùy loại nội dung:

- Kiểm tra kích thước và giới hạn giải nén.
- Xác minh định dạng thực tế.
- Quét malware theo yêu cầu sản phẩm.
- Cách ly file trước khi cho phép tải xuống.
- Chuyển đổi hoặc loại bỏ active content nếu cần.
- Áp dụng quyền truy cập cho từng file.
- Ghi audit event phù hợp mà không log nội dung nhạy cảm.

Content-Disposition chỉ điều khiển cách phản hồi đề xuất được xử lý; nó không thay thế kiểm tra nội dung.

## 6. Tạo header bằng thư viện chuẩn

Không tự ghép header:

~~~ts
// Không an toàn: filename có thể chứa quote, CR/LF hoặc dấu phân cách.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + originalFilename + '"'
);
~~~

Dùng thư viện hoặc API framework hiểu RFC 6266/8187 và xử lý quoting, fallback, filename*:

~~~ts
import contentDisposition from "content-disposition";

function sendDownload(
  res: Response,
  fileBytes: Buffer,
  safeFilename: string,
  verifiedContentType: string
): void {
  const headerValue = contentDisposition(safeFilename, {
    type: "attachment"
  });

  res.setHeader("Content-Disposition", headerValue);
  res.setHeader("Content-Type", verifiedContentType);
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");

  res.status(200).send(fileBytes);
}
~~~

Ví dụ dùng thư viện Node.js content-disposition để tạo header. safeFilename vẫn phải được tạo theo policy của ứng dụng trước khi truyền vào thư viện. verifiedContentType phải đến từ metadata đã xác minh hoặc loại file do server tạo, không phải header Content-Type do client upload.

Nếu framework cung cấp builder cho Content-Disposition, ưu tiên API đó. Không tự viết parser hoặc encoder header nếu thư viện chuẩn đã có sẵn.

### 6.1 Tạo tên an toàn trước khi gọi header builder

Một helper tên file nên có trách nhiệm rõ:

1. Nhận tên gốc như dữ liệu không tin cậy.
2. Loại path component và ký tự điều khiển.
3. Chuẩn hóa Unicode theo policy.
4. Từ chối tên rỗng, dấu chấm hoặc tên đặc biệt theo hệ điều hành được hỗ trợ.
5. Giới hạn độ dài UTF-8.
6. Chọn extension dựa trên media type đã xác minh.
7. Tạo fallback nếu tên không thể sử dụng.
8. Trả về tên hiển thị, không phải raw header string.

Ví dụ pseudocode:

~~~ts
type DownloadMetadata = {
  originalName: string;
  detectedType: "application/pdf" | "text/csv" | "image/jpeg";
};

function createDownloadFilename(file: DownloadMetadata): string {
  const extensionByType = {
    "application/pdf": ".pdf",
    "text/csv": ".csv",
    "image/jpeg": ".jpg"
  } as const;

  const extension = extensionByType[file.detectedType];

  let base = takeFinalPathComponent(file.originalName);
  base = normalizeToNfc(base);
  base = removeControlAndBidiCharacters(base);
  base = removePathSeparators(base);
  base = removeExistingUntrustedExtension(base);
  base = trimUnsafeTrailingDotsAndSpaces(base);
  base = limitUtf8Length(base, 120);

  if (!base || isReservedFilename(base)) {
    base = "download";
  }

  return base + extension;
}
~~~

Các hàm trong ví dụ là mô tả trách nhiệm, không phải API chuẩn có sẵn. Triển khai thực tế phải dùng thư viện path và Unicode phù hợp, kiểm thử trên hệ điều hành mục tiêu, đồng thời giữ extension do server xác định.

Không chỉ dùng basename() rồi coi tên đã an toàn. Cần kiểm tra control characters, Unicode, độ dài, tên thiết bị dành riêng và phần mở rộng.

## 7. Các header nên đi cùng phản hồi tải file

Content-Disposition cần được phối hợp với các header khác theo loại nội dung và độ nhạy của file.

| Header | Vai trò | Lưu ý |
|---|---|---|
| Content-Type | Khai báo media type | Dựa trên loại nội dung đã xác minh |
| X-Content-Type-Options: nosniff | Hạn chế browser MIME sniffing trong các trường hợp áp dụng | Không thay thế kiểm tra định dạng |
| Cache-Control | Kiểm soát cache | File cá nhân thường cần private hoặc no-store |
| Content-Length | Kích thước response nếu biết trước | Phải khớp số byte thực tế |
| Content-Disposition | Đề xuất inline hoặc attachment và tên file | Tạo bằng header builder |
| Referrer-Policy | Hạn chế referrer khi có trang điều hướng liên quan | Chính sách tổng thể của ứng dụng |

Ví dụ response cho file cá nhân:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-2026.pdf"; filename*=UTF-8''hoa-don-2026.pdf
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Content-Length: 184320
~~~

Ví dụ trên chỉ minh họa cấu trúc. Nếu dùng filename*, giá trị phải được mã hóa đúng extended parameter; trong production hãy để thư viện tạo nó. Content-Length chỉ gửi khi server biết chính xác kích thước byte.

### 7.1 Cache policy

File tải xuống có thể chứa dữ liệu cá nhân hoặc bí mật. Không để shared cache lưu response theo user nếu cache key không phân tách danh tính và quyền.

- Dùng private để giới hạn cache ở phía client khi phù hợp.
- Dùng no-store khi nội dung nhạy cảm cần tránh lưu cache.
- Không mặc định public chỉ vì file được trả qua CDN.
- Nếu dùng signed URL, giới hạn thời gian, phạm vi file và quyền; không đặt token không cần thiết trong log.
- Kiểm thử cache behavior qua CDN, reverse proxy và browser.

Cache-Control cần phù hợp với yêu cầu bảo mật và hiệu năng. Tên file hoặc Content-Disposition không kiểm soát cache.

## 8. Range request và tải file lớn

Trình duyệt hoặc download manager có thể gửi Range request để tải một phần nội dung hoặc tiếp tục tải. Server có thể trả 206 Partial Content và Content-Range khi hỗ trợ.

Khi dùng Range:

- Content-Disposition phải nhất quán giữa response 200 và 206.
- Content-Type phải đúng với nội dung của representation.
- Content-Length phải phản ánh số byte của phần response hiện tại.
- Không để range vượt quá kích thước file.
- Kiểm tra quyền truy cập ở mỗi request, kể cả request tiếp tục tải.
- Không để URL tải tiếp tục hoạt động sau khi quyền bị thu hồi nếu policy yêu cầu.
- Giới hạn số range hoặc từ chối range phức tạp nếu không cần.

Không giả định người dùng chỉ gọi endpoint tải một lần. Range request có thể tạo nhiều request cho cùng một file.

## 9. Xử lý lỗi và tên file dự phòng

Nếu tên file không hợp lệ, server nên dùng tên dự phòng do mình tạo, không phản chiếu raw input trong lỗi hoặc header.

Ví dụ:

- download.pdf
- export-2026-12-12.csv
- attachment-<opaque-id>.bin

Tên dự phòng không nên chứa email, số tài khoản, tenant secret hoặc dữ liệu cá nhân. Nếu muốn đưa tên người dùng vào, hãy kiểm tra và giới hạn trước.

Khi lỗi:

- Không gửi một phần header đã bị tạo dở.
- Không ghi raw filename có CR/LF vào log.
- Không trả filesystem path hoặc storage key nội bộ.
- Dùng mã lỗi ổn định cho client.
- Không tiết lộ file có tồn tại hay không nếu chính sách chống enumeration yêu cầu phản hồi thống nhất.
- Đảm bảo stream được đóng hoặc hủy đúng cách nếu phát hiện lỗi giữa lúc tải.

## 10. Phục vụ tệp không tin cậy từ origin riêng

Nếu ứng dụng cho phép người dùng upload HTML, SVG, PDF hoặc các định dạng có khả năng chứa nội dung chủ động, việc phục vụ chúng từ cùng origin với ứng dụng chính có thể làm tăng tác động khi browser render nội dung.

Cân nhắc:

- Phục vụ nội dung upload từ domain riêng không chia sẻ cookie với ứng dụng chính.
- Dùng attachment cho loại file không cần preview.
- Dùng inline chỉ khi định dạng và nội dung được chấp nhận cho preview.
- Sanitize hoặc chuyển đổi nội dung có active content.
- Dùng Content-Type chính xác và nosniff.
- Giới hạn CSP hoặc sandbox cho trang preview nếu kiến trúc hỗ trợ.
- Không dùng file upload làm trang HTML trong origin chứa phiên đăng nhập.

Một subdomain khác nhưng vẫn chia sẻ cookie domain rộng có thể chưa đủ cách ly. Xem xét cookie scope, origin policy, CORS, storage và các đường dẫn callback.

## 11. Kiểm thử Content-Disposition

Kiểm thử cần xác nhận cả cú pháp header lẫn cách trình duyệt xử lý file.

### 11.1 Nhóm tên file cần thử

- Tên ASCII đơn giản.
- Tên tiếng Việt có dấu.
- Tên chứa dấu nháy đơn và dấu nháy kép.
- Tên chứa dấu chấm phẩy và backslash.
- Tên có CR/LF hoặc NUL.
- Tên có slash và backslash như đường dẫn.
- Tên rỗng, chỉ có dấu chấm hoặc khoảng trắng.
- Tên rất dài.
- Tên Unicode có combining marks.
- Tên chứa zero-width hoặc bidi controls.
- Tên thiết bị dành riêng trên Windows.
- Tên có extension khác với media type thực tế.

### 11.2 Nhóm response cần thử

- attachment và inline.
- filename và filename* cùng xuất hiện.
- Browser không hỗ trợ filename* hoặc xử lý fallback.
- Content-Type đúng và sai.
- X-Content-Type-Options: nosniff.
- Cache-Control với file cá nhân.
- Range request 206.
- Proxy/CDN có thay đổi hoặc gộp header không.
- Response lỗi trước và trong khi stream.
- File không tồn tại và file caller không có quyền tải.

### 11.3 Điều cần xác nhận

- Không thể chèn header mới bằng CR/LF.
- Header parse được theo chuẩn và không có tham số trùng mơ hồ.
- Tên file không chứa path component.
- Tên Unicode hiển thị đúng trên browser và hệ điều hành được hỗ trợ.
- Extension khớp media type đã xác minh.
- File cá nhân không bị cache ở shared cache.
- Request tải file luôn kiểm tra quyền.
- Nội dung không tin cậy không được render inline ngoài policy.
- Không có raw filename hoặc storage path trong log công khai.
- Không có request tải file nào trả nhầm HTML hoặc response của người dùng khác.

Có thể kiểm thử header ở integration test bằng cách đọc response header và parse bằng thư viện tương thích RFC. Cần thêm browser test để kiểm tra tên file thực tế được đề xuất; chỉ so sánh chuỗi header không phát hiện hết khác biệt giữa user agent.

## 12. Các lỗi triển khai thường gặp

- **Nối raw filename vào header:** có thể gây CR/LF injection hoặc sai quoting.
- **Chỉ dùng filename cho Unicode:** một số client có thể hiển thị sai.
- **Tự tạo filename* bằng encodeURIComponent:** có thể sai quy tắc extended parameter.
- **Đưa đường dẫn filesystem vào filename:** làm lộ cấu trúc nội bộ và gây tên lưu trữ khó đoán.
- **Giữ nguyên extension do người dùng gửi:** tên file có thể không khớp nội dung.
- **Chỉ loại bỏ dấu slash:** bỏ sót backslash, control character và Unicode.
- **Chỉ dựa vào header API từ chối CR/LF:** chưa xử lý tên gây nhầm lẫn hoặc tương thích.
- **Coi attachment là malware protection:** người dùng vẫn có thể mở file nguy hiểm.
- **Dùng inline cho HTML/SVG upload:** có thể tạo rủi ro nội dung chủ động cùng origin.
- **Không kiểm tra quyền trên Range request:** tải tiếp có thể vượt qua thay đổi quyền.
- **Cache file cá nhân như asset công khai:** có thể lộ dữ liệu qua shared cache.
- **Tin Content-Type do client gửi:** MIME type có thể giả mạo.
- **Không test trên browser thật:** fallback filename và cách hiển thị có thể khác nhau.

## 13. Checklist trước khi phát hành

- [ ] Mỗi endpoint tải file kiểm tra authentication và authorization.
- [ ] Storage key tách biệt với display filename.
- [ ] Tên file được xử lý như dữ liệu không tin cậy.
- [ ] Path component, slash, backslash và control characters được loại bỏ hoặc từ chối.
- [ ] CR/LF không thể đi vào header value.
- [ ] Unicode được chuẩn hóa theo policy; bidi và ký tự vô hình được xử lý có chủ đích.
- [ ] Tên file có giới hạn độ dài theo byte và fallback khi rỗng.
- [ ] Extension do server chọn theo media type đã xác minh.
- [ ] Content-Disposition được tạo bằng framework API hoặc thư viện hỗ trợ RFC 6266/8187.
- [ ] filename và filename* được tạo đúng, có fallback tương thích.
- [ ] Không tự ghép header hoặc tự viết encoder nếu có thư viện chuẩn.
- [ ] Content-Type dựa trên nội dung đã xác minh.
- [ ] X-Content-Type-Options: nosniff được đặt theo policy.
- [ ] Cache-Control phù hợp với dữ liệu cá nhân và CDN.
- [ ] Inline chỉ dùng cho định dạng và nội dung được phép preview.
- [ ] Tệp upload có pipeline xác minh, cách ly hoặc quét phù hợp.
- [ ] Range request kiểm tra quyền và response metadata nhất quán.
- [ ] Có test CR/LF, path, Unicode, extension, fallback và browser behavior.
- [ ] Log không chứa raw filename nhạy cảm hoặc đường dẫn nội bộ.

## Kết luận

Content-Disposition giúp trình duyệt hiểu phản hồi nên được đề xuất tải xuống hay hiển thị và cung cấp tên file gợi ý. Hãy dùng attachment cho tải file, inline chỉ cho nội dung được phép preview, và tạo filename/filename* bằng thư viện hiểu chuẩn thay vì nối chuỗi. Xử lý tên gốc như dữ liệu không tin cậy: bỏ path component, chặn CR/LF và control character, áp dụng policy Unicode, giới hạn độ dài và chọn extension theo loại nội dung đã xác minh. Kết hợp Content-Type, nosniff, cache policy, authorization và kiểm tra nội dung tệp. Kiểm thử header cùng hành vi browser, proxy và Range request để tránh injection, lộ metadata và tải nhầm nội dung.
