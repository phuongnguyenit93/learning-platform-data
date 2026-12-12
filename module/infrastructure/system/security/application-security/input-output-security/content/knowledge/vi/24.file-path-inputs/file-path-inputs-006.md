# Content-Type client khai báo không đủ tin cậy

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **File và path input**. Nội dung giải thích vì sao trường `Content-Type` do client gửi lên không chứng minh loại nội dung thực tế của file, cách xây dựng quy trình xác định và kiểm tra định dạng độc lập, và cách lưu trữ/phục vụ file sau upload an toàn. Trọng tâm là tách metadata do client khai báo khỏi kết quả kiểm tra do server tự thực hiện.

Khi upload, trình duyệt hoặc công cụ gửi request có thể cung cấp tên file, phần mở rộng và MIME type trong multipart part. Các giá trị này hữu ích cho trải nghiệm và định tuyến sơ bộ, nhưng người gửi có thể sửa chúng. File có thể chứa nội dung khác với MIME type được khai báo, bị hỏng, chứa nhiều định dạng cùng lúc hoặc khai thác parser. Vì vậy, server phải áp dụng allowlist theo nghiệp vụ, kiểm tra byte thực tế, parse/decode bằng thư viện phù hợp, giới hạn tài nguyên và quyết định cách lưu/phục vụ dựa trên kết quả xác minh.

## 1. Content-Type client khai báo là gì?

HTTP `Content-Type` mô tả media type của representation trong message body. Với request upload dùng `multipart/form-data`, request có một Content-Type tổng thể cho multipart boundary; từng part có thể có Content-Type riêng. Ví dụ một part chứa file có thể khai báo `image/png`, `application/pdf` hoặc `text/plain`.

Một form upload có thể gửi metadata như:

~~~http
Content-Disposition: form-data; name="upload"; filename="report.pdf"
Content-Type: application/pdf

[bytes của file]
~~~

Trong ví dụ, `filename` và `Content-Type` đều nằm trong request do client tạo. Người dùng có thể đổi tên file, sửa header part hoặc gửi request thủ công. Không có bảo đảm rằng bytes phía sau thực sự là PDF.

Cần phân biệt ba loại thông tin:

| Thông tin | Nguồn | Mức tin cậy |
|---|---|---|
| Request `Content-Type` | HTTP client | Chỉ dùng để xác định cách đọc request body ở mức giao thức; vẫn phải parse đúng và giới hạn body. |
| Part `Content-Type` | Client khai báo trong multipart upload | Không chứng minh định dạng nội dung của file. |
| File extension/name | Client gửi qua `filename` hoặc metadata | Không chứng minh định dạng; có thể giả mạo hoặc chứa path/Unicode bất thường. |
| Detected media type | Server phân tích bytes bằng bộ nhận diện định dạng | Là tín hiệu kiểm tra do server xác định, nhưng vẫn không thay thế parser validation. |
| Validated format | Server parse/decode thành công theo policy và giới hạn | Cơ sở tốt hơn để quyết định xử lý, lưu và phục vụ file. |

Không nên đánh đồng `Content-Type` request với MIME type của file. Một request có `multipart/form-data` chứa file PDF không phải là một request có body thuần `application/pdf`. Server cần dùng multipart parser để lấy part, sau đó xác minh nội dung file riêng.

## 2. Vì sao MIME type có thể bị giả mạo?

MIME type trong upload là metadata do client khai báo. Trình duyệt có thể suy đoán type dựa trên extension hoặc nguồn file; một số trình duyệt không nhận diện được sẽ gửi giá trị rỗng hoặc `application/octet-stream`. Các client khác có thể đặt bất kỳ giá trị nào.

Các tình huống phổ biến:

- File thực tế là HTML nhưng được gửi với tên `photo.jpg` và `Content-Type: image/jpeg`.
- File thực tế là executable hoặc script nhưng được khai báo là `application/pdf`.
- File PDF được gửi với `text/plain` khiến hệ thống bỏ qua kiểm tra PDF.
- File có extension hợp lệ nhưng nội dung hỏng hoặc chứa cấu trúc bất thường.
- File chứa nhiều định dạng hoặc dữ liệu phụ phía sau (polyglot) có thể được diễn giải khác nhau bởi các parser.
- Client gửi `application/octet-stream` cho file hợp lệ vì không xác định được MIME type.

Do đó, so sánh chuỗi Content-Type với một allowlist chỉ xác minh metadata client đã gửi. Nếu server chỉ làm điều này:

~~~js
const allowed = new Set(["image/png", "image/jpeg", "application/pdf"]);

if (!allowed.has(upload.contentType)) {
  throw new Error("Unsupported file type");
}
~~~

thì người gửi vẫn có thể khai báo một MIME type được phép cho bytes không thuộc định dạng đó. Kiểm tra này có thể dùng như bước sơ bộ để trả lỗi sớm, nhưng không phải kiểm tra định dạng cuối cùng.

## 3. Xây dựng allowlist theo nhu cầu nghiệp vụ

Trước khi xác minh file, xác định chính xác sản phẩm cần nhận định dạng nào và vì sao. Không mở rộng danh sách chỉ vì thư viện có thể đọc thêm nhiều định dạng.

Một policy có thể quy định:

- Các định dạng được chấp nhận, ví dụ JPEG/PNG cho ảnh đại diện và PDF cho tài liệu.
- Dung lượng tối đa cho mỗi loại.
- Kích thước ảnh, số trang PDF hoặc số sheet tài liệu nếu có.
- Có chấp nhận file nén hay không.
- Có chấp nhận SVG, HTML, XML, Office macro-enabled hoặc định dạng có nội dung chủ động hay không.
- File được lưu, preview, chuyển đổi hay cho tải xuống.
- Quy trình quét malware, CDR hoặc phê duyệt trước khi file được công bố.

Ưu tiên allowlist hẹp. Nếu tính năng chỉ cần ảnh raster, thường không cần chấp nhận mọi image MIME type. SVG là định dạng XML có thể chứa nội dung và liên kết chủ động; nếu không có yêu cầu rõ ràng, không nên coi nó tương đương PNG/JPEG.

Ví dụ policy:

| Use case | Định dạng cho phép | Kiểm tra cần có |
|---|---|---|
| Ảnh đại diện | JPEG, PNG, WebP nếu sản phẩm hỗ trợ | Signature hint, decode hoàn chỉnh, giới hạn pixel/dimension, re-encode. |
| Tài liệu tải lên | PDF | Nhận diện định dạng, parse bằng thư viện cập nhật, giới hạn số trang/đối tượng và quét theo policy. |
| Văn bản nhập liệu | UTF-8 plain text | Giới hạn byte/ký tự, decode nghiêm ngặt, không render như HTML. |
| File dữ liệu | CSV theo schema cụ thể | Giới hạn kích thước/dòng/cột, parse đúng encoding và escape khi xuất. |
| File nén | Chỉ khi nghiệp vụ yêu cầu | Giới hạn compressed/decompressed size, entry count, depth, path và thời gian giải nén. |

`accept` trên HTML file input chỉ hỗ trợ giao diện chọn file. Nó không phải security boundary; người dùng có thể bỏ qua bằng cách gửi request khác. Server vẫn phải enforce policy cho mọi request.

## 4. Kiểm tra nhiều tín hiệu, không dựa vào một giá trị

Một quy trình upload tốt kết hợp nhiều tín hiệu độc lập:

1. **Business allowlist:** định dạng có phục vụ chức năng không?
2. **Client metadata:** Content-Type và extension có phù hợp sơ bộ không?
3. **File signature:** bytes đầu file có khớp signature thường gặp không?
4. **Format parser:** parser chuyên dụng có đọc được file theo định dạng dự kiến không?
5. **Semantic validation:** nội dung có thỏa điều kiện nghiệp vụ không?
6. **Security processing:** có cần quét malware, re-encode hoặc CDR không?
7. **Resource policy:** kích thước, số lượng, độ sâu và thời gian có nằm trong giới hạn không?

Client metadata có thể giúp phát hiện sai lệch và cải thiện thông báo lỗi. Nhưng quyết định cuối phải dựa trên nội dung thực tế và chính sách của server.

Ví dụ: nếu part khai báo `image/png`, extension là `.png`, signature gợi ý PNG và image decoder có thể decode đầy đủ thành ảnh với kích thước hợp lệ, các tín hiệu nhất quán hơn. Tuy vậy, server vẫn nên re-encode ảnh sang một file mới nếu chức năng không cần giữ nguyên bytes ban đầu.

Nếu tín hiệu mâu thuẫn, từ chối hoặc chuyển sang quy trình xử lý cách ly theo nghiệp vụ. Không tự động tin một tín hiệu thuận lợi nhất để bỏ qua tín hiệu còn lại.

## 5. File signature (magic bytes) hữu ích nhưng không đủ

Nhiều định dạng có signature ở đầu file. Một bộ nhận diện có thể đọc một số byte đầu để suy đoán loại file. Ví dụ:

- PNG thường bắt đầu bằng signature 8 byte đặc trưng.
- JPEG thường có marker bắt đầu bằng `FF D8 FF`.
- PDF thường có header bắt đầu bằng `%PDF-`.
- ZIP thường dùng các signature như `PK` ở đầu một số cấu trúc ZIP.

Signature là tín hiệu tốt hơn Content-Type do client gửi, nhưng không phải bằng chứng hoàn chỉnh:

- Một file có thể đặt signature đúng rồi chứa nội dung sai hoặc bị hỏng.
- Một định dạng có thể cho phép dữ liệu trước header hoặc có nhiều biến thể.
- Một file polyglot có thể được diễn giải như nhiều định dạng tùy parser.
- Chỉ kiểm tra vài byte đầu không xác nhận toàn bộ cấu trúc.
- Một file hợp lệ vẫn có thể khai thác lỗi trong parser hoặc chứa nội dung độc hại.

Dùng thư viện nhận diện định dạng được duy trì thay vì tự viết danh sách signature sơ sài. Sau nhận diện, dùng parser/decoder của định dạng để xác minh cấu trúc và giới hạn. Nếu parser hỗ trợ strict mode hoặc từ chối trailing data bất thường, cấu hình theo yêu cầu nghiệp vụ.

Không tự gắn nhãn một file là "an toàn" chỉ vì signature khớp. Kết quả signature nên được lưu như detected type, tách khỏi trạng thái validated/scanned.

## 6. Parse hoặc decode thực tế theo từng loại file

Cách xác minh phụ thuộc định dạng. Một bộ kiểm tra chung không thể xác minh mọi file.

### Ảnh raster

Đối với JPEG, PNG hoặc WebP:

- Dùng decoder ảnh cập nhật và cấu hình giới hạn dimension/pixel.
- Xác minh file decode hoàn chỉnh, không chỉ nhận diện header.
- Giới hạn tổng pixel, chiều rộng, chiều cao, số frame và thời gian decode.
- Xem xét từ chối metadata hoặc chunk không cần thiết.
- Re-encode sang định dạng đầu ra do server chọn để tạo file mới với cấu trúc được chuẩn hóa.
- Không dùng tên file hoặc Content-Type ban đầu làm response header sau khi xử lý.

Re-encode giúp loại bỏ nhiều metadata và cấu trúc không cần thiết, nhưng không thay thế cập nhật thư viện, giới hạn tài nguyên và kiểm tra nội dung.

### PDF

PDF là định dạng phức tạp, có thể chứa JavaScript, action, embedded files, form, external references và cấu trúc đối tượng lớn. Việc nhận diện `%PDF-` không chứng minh tài liệu an toàn.

Nếu nghiệp vụ chỉ cần preview, dùng renderer trong môi trường cách ly, không có quyền mạng/file tùy ý và có giới hạn trang, pixel, RAM, CPU, thời gian. Nếu cần tải xuống, vẫn nên quét theo policy và phục vụ dưới dạng attachment từ origin phù hợp. Cân nhắc Content Disarm and Reconstruction (CDR) nếu quy trình tài liệu yêu cầu loại bỏ nội dung chủ động.

### Văn bản và CSV

Đối với text/CSV:

- Decode bằng encoding được hỗ trợ; từ chối byte sequence không hợp lệ nếu hợp đồng yêu cầu UTF-8.
- Giới hạn byte, dòng, cột và độ dài field.
- Parse CSV bằng parser đúng định dạng, không tự split trên dấu phẩy vì quoted field có thể chứa delimiter hoặc newline.
- Kiểm tra schema và kiểu dữ liệu của từng cột.
- Khi xuất CSV để người dùng mở bằng spreadsheet, xử lý nguy cơ formula injection cho các giá trị bắt đầu bằng ký tự có thể bị spreadsheet diễn giải như công thức.

Không render text/CSV thành HTML trực tiếp. Khi hiển thị nội dung, dùng text sink; khi xuất CSV, dùng serializer và policy phù hợp với consumer.

### Office và định dạng có macro

File Office có thể là package ZIP chứa XML và các thành phần khác. Extension `.docx` hoặc MIME type được khai báo không chứng minh cấu trúc package hợp lệ. Định dạng macro-enabled có thể chứa nội dung chủ động. Cần xác định loại file sản phẩm cho phép, kiểm tra package bằng parser phù hợp, giới hạn entry/size và cân nhắc CDR hoặc loại bỏ macro nếu không cần.

## 7. Extension và Content-Type phải được đối chiếu có kiểm soát

Extension có ích cho UX và cách đặt tên, nhưng không xác minh nội dung. Hãy chuẩn hóa extension theo quy tắc rõ ràng:

- Lấy basename từ filename đã parse, bỏ đường dẫn do client cung cấp.
- Chuẩn hóa chữ hoa/thường theo policy.
- Từ chối ký tự điều khiển, separator và tên rỗng.
- Xử lý Unicode normalization nếu tên được dùng để hiển thị hoặc so sánh.
- Kiểm tra extension cuối cùng theo allowlist; không tin phần extension nằm trước dấu chấm cuối.
- So sánh extension với detected/validated format theo mapping của server.

Không dùng extension để quyết định parser duy nhất. Nếu tên file là `photo.jpg.exe`, không nên lấy `.jpg` ở giữa làm định dạng. Nếu file có extension `.jpg` nhưng parser xác nhận PDF, chính sách nên từ chối hoặc yêu cầu người dùng tải lại theo định dạng đúng; không âm thầm phục vụ theo MIME client khai báo.

Có thể đổi tên file lưu trữ thành ID ngẫu nhiên do server sinh và giữ tên gốc đã làm sạch riêng để hiển thị. Không dùng raw filename làm filesystem path, object storage key hoặc header `Content-Disposition`.

## 8. Content-Type của multipart part và request tổng thể

Multipart upload có hai tầng Content-Type cần xử lý riêng:

- Request-level `Content-Type` cho biết body là `multipart/form-data` và cung cấp boundary.
- Part-level `Content-Type` do client gửi để mô tả từng part.

Server phải dùng multipart parser chuẩn để tách part. Không tự parse multipart bằng regex hoặc split chuỗi; boundary, quoting, encoding và dữ liệu binary có thể làm parser tự viết sai.

Một số middleware tự tạo metadata `mimetype` từ part header. Tên field đó không có nghĩa thư viện đã kiểm tra bytes. Hãy đọc tài liệu middleware để biết giá trị nào là client-supplied và bước nào thực hiện detection thật sự.

Nếu request không có Content-Type đúng hoặc boundary sai, từ chối request theo giao thức. Không cố đoán tùy tiện rồi chuyển bytes sang parser file. Nếu client gửi `application/octet-stream`, vẫn có thể xử lý nếu use case hỗ trợ binary upload và server xác minh định dạng độc lập.

## 9. Ví dụ quy trình upload an toàn

Pseudocode sau mô tả thứ tự kiểm tra. Các hàm `detectFormat`, `decodeImage` và `scanFile` đại diện cho thư viện/dịch vụ phù hợp được ứng dụng lựa chọn; chúng không phải API chuẩn có sẵn trong mọi runtime.

~~~js
async function handleUpload(part) {
  const maxBytes = 5 * 1024 * 1024;

  // 1. Giới hạn stream trước khi tích lũy toàn bộ file.
  const bytes = await readBounded(part.stream, maxBytes);

  // 2. Metadata client chỉ là tín hiệu sơ bộ.
  const declaredType = normalizeMediaType(part.contentType);
  const originalName = sanitizeDisplayFilename(part.filename);

  // 3. Server nhận diện nội dung từ bytes.
  const detected = detectFormat(bytes);

  if (!UPLOAD_POLICY.has(detected.format)) {
    throw new Error("UNSUPPORTED_FILE_FORMAT");
  }

  // 4. Đối chiếu metadata và định dạng theo policy.
  if (!isConsistent(declaredType, originalName, detected.format)) {
    throw new Error("FILE_TYPE_MISMATCH");
  }

  // 5. Parser/decoder kiểm tra cấu trúc và resource limits.
  const validated = await parseAndValidate(
    detected.format,
    bytes,
    FILE_LIMITS[detected.format]
  );

  // 6. Xử lý bảo mật bổ sung nếu cần.
  await scanFile(validated.bytes);

  // 7. Tạo tên lưu trữ do server sinh, lưu cách ly.
  const storageKey = createRandomStorageKey();
  await quarantineStore.put(storageKey, validated.safeBytes);

  return {
    storageKey,
    displayName: originalName,
    mediaType: validated.serverMediaType,
    status: "PENDING_REVIEW"
  };
}
~~~

Trong hệ thống thực tế, không nhất thiết mọi file phải đi qua cùng một pipeline. Ví dụ ảnh đại diện có thể được decode và re-encode; PDF có thể được quét và render trong worker cách ly; CSV có thể được parse theo schema. Điều quan trọng là client không quyết định parser hoặc response MIME type chỉ bằng metadata.

Nếu `isConsistent` trả false, không nên chỉ sửa metadata client để ép file qua. Chính sách cần quy định rõ trường hợp mismatch là từ chối, cách ly hoặc yêu cầu tải lại. Đối với định dạng mà client không thể khai báo chính xác, server có thể bỏ qua declared MIME type và dựa vào pipeline riêng, nhưng quyết định phải được thiết kế trước.

## 10. Giới hạn tài nguyên và file đặc biệt

File nhỏ không đồng nghĩa chi phí xử lý nhỏ. Một số định dạng có thể nén, lồng nhau hoặc tạo nhiều object khi parse.

Giới hạn nên bao gồm:

| Giới hạn | Ví dụ kiểm soát |
|---|---|
| Upload bytes | Đếm byte thực nhận từ stream; không chỉ tin `Content-Length`. |
| Decompressed bytes | Đếm output trong lúc giải nén, không giải nén hết rồi mới kiểm tra. |
| Image pixels | Giới hạn width, height, tổng pixel, frame và thời gian decode. |
| PDF complexity | Giới hạn trang, object count, embedded files, render time và memory. |
| Archive entries | Giới hạn số entry, tổng expanded size, nesting depth và compression ratio. |
| Text/CSV | Giới hạn dòng, cột, field length và tổng character count. |
| Parser time | Timeout thực sự có thể hủy worker; giới hạn CPU/RAM. |
| Concurrent jobs | Giới hạn số file được parse, scan hoặc preview đồng thời. |

Đối với ZIP hoặc archive, kiểm tra path entry để ngăn path traversal khi giải nén; từ chối absolute path, `..`, separator bất thường và tên trùng gây ghi đè. Không tin compressed size là kích thước sau giải nén. Nếu chức năng không cần archive, đừng nhận nó.

File parser nên chạy trong worker hoặc container có quyền tối thiểu. Không cho parser đọc secret, source code, metadata service hoặc filesystem rộng của ứng dụng. Tắt network egress nếu không cần; giới hạn thư mục tạm và dọn sạch sau khi job hoàn tất.

## 11. File polyglot và nội dung chủ động

Một file polyglot được tạo sao cho có thể được diễn giải hợp lệ theo hơn một định dạng hoặc parser. Ví dụ, một số file có thể chứa cấu trúc của định dạng ảnh cùng dữ liệu khác ở phần sau. Việc nhận diện signature đầu file có thể không phát hiện được mọi nội dung bổ sung.

Cách xử lý:

- Chỉ chấp nhận định dạng thật sự cần cho nghiệp vụ.
- Dùng parser/decoder hoàn chỉnh và strict mode nếu có.
- Từ chối trailing data hoặc cấu trúc bất thường nếu định dạng và use case không cần.
- Re-encode hoặc CDR để tạo output mới trong trường hợp phù hợp.
- Không phục vụ file upload tùy ý inline từ origin ứng dụng nhạy cảm.
- Cách ly file cho tới khi scan và validation hoàn tất.

Các định dạng có nội dung chủ động như HTML, SVG, XML, PDF hoặc Office cần policy riêng. Không cho rằng MIME type của chúng là `text/*` hay `application/*` quyết định mức rủi ro. Hãy xem parser, browser behavior và cách file được phục vụ.

## 12. Lưu trữ file đã upload

Sau khi xác minh, lưu file với định danh do server tạo. Tránh dùng raw filename làm đường dẫn. Lưu metadata riêng gồm:

- Storage key ngẫu nhiên.
- User/tenant sở hữu và quyền truy cập.
- Original filename đã làm sạch chỉ để hiển thị.
- Declared Content-Type từ client, nếu cần audit, đánh dấu rõ là client-supplied.
- Detected format và validated media type do server xác định.
- Kích thước byte, checksum và thời điểm upload.
- Trạng thái scan/processing/review.
- Phiên bản parser, policy hoặc pipeline đã xử lý.

Lưu file ngoài web root hoặc trong object storage private. Không để server web tự động thực thi file upload. Dùng access control để tải file; đoán được storage key không được phép thay thế authorization. Với multi-tenant, kiểm tra tenant ownership trên server ở mỗi lần đọc.

Nếu file phải chờ scan, lưu vào quarantine area và không cho user khác tải hoặc preview cho tới khi trạng thái được chuyển sang approved. Job xử lý cần idempotent và có cleanup khi thất bại.

## 13. Phục vụ file và response Content-Type

Sau upload, server có thể trả file cho browser. Lúc này response `Content-Type` phải dựa trên định dạng server đã xác minh hoặc output đã được chuyển đổi, không copy nguyên part Content-Type từ client.

Các nguyên tắc:

- Chọn response Content-Type từ mapping server-controlled của validated format.
- Gửi `X-Content-Type-Options: nosniff` để browser không tự suy đoán type trong các trường hợp header được áp dụng.
- Dùng `Content-Disposition: attachment` cho file không cần render inline hoặc loại file có rủi ro.
- Tạo filename cho `Content-Disposition` bằng API/header builder hỗ trợ encoding đúng; không nối raw filename vào header.
- Không phục vụ HTML/SVG hoặc nội dung chủ động tùy ý inline từ origin chứa phiên đăng nhập.
- Cân nhắc phục vụ file từ origin riêng biệt, không chia sẻ cookie với ứng dụng chính.
- Áp dụng authorization, rate limit và audit cho endpoint download.

`nosniff` là lớp bảo vệ phía browser khi nhận response; nó không xác minh file upload và không thay thế Content-Type chính xác. `Content-Disposition: attachment` cũng không biến file độc hại thành an toàn; nó chỉ định hướng browser tải xuống thay vì render inline trong một số trường hợp.

Nếu preview là yêu cầu sản phẩm, hãy tạo bản preview đã chuyển đổi sang định dạng an toàn hơn trong worker cách ly. Không dùng raw file như HTML hoặc SVG chỉ vì trình duyệt có thể hiển thị nó.

## 14. Quét malware và Content Disarm and Reconstruction

MIME detection và parser validation không phát hiện mọi malware. Với tài liệu hoặc file từ nguồn bên ngoài, sản phẩm có thể cần antivirus/malware scanning hoặc CDR.

Quy trình cần xác định:

- Loại file nào phải scan.
- Scan trước hay sau khi giải nén/chuyển đổi.
- Scanner nhận file trong quarantine và có giới hạn tài nguyên không.
- Kết quả scan có version/signature database và timestamp không.
- Khi scanner timeout hoặc không khả dụng, file bị giữ lại hay được chấp nhận.
- CDR giữ lại phần dữ liệu nghiệp vụ nào và loại bỏ nội dung chủ động nào.
- File sau CDR có được parse/validate lại không.
- Ai được quyền release file khỏi quarantine và có audit không.

Không coi kết quả scan là bảo đảm tuyệt đối. Scanner có thể không phát hiện biến thể mới, parser có thể có lỗi hoặc file có thể khai thác ứng dụng sau khi scan. Giảm bề mặt xử lý, cập nhật thư viện và cách ly worker vẫn cần thiết.

## 15. Logging và phản hồi lỗi

Log upload nên ghi đủ để điều tra mà không lưu nội dung nhạy cảm hoặc payload thô.

Nên ghi:

- Request ID, user/tenant ID theo quy tắc giảm định danh.
- Kích thước thực nhận.
- Declared MIME type được đánh dấu rõ là client input.
- Detected/validated format.
- Kết quả parser, scanner và policy.
- Mã lý do từ chối như `FILE_TYPE_MISMATCH`, `UNSUPPORTED_FORMAT`, `FILE_TOO_LARGE` hoặc `PARSER_TIMEOUT`.
- Phiên bản thư viện/policy liên quan.

Không ghi toàn bộ file, raw binary, nội dung tài liệu, cookie hoặc secret vào log. Original filename cũng có thể chứa thông tin cá nhân hoặc ký tự gây log injection; encode/redact trước khi ghi.

Response bên ngoài nên đưa ra lỗi ổn định như "Định dạng file không được hỗ trợ" hoặc "File vượt giới hạn". Không tiết lộ đường dẫn nội bộ, tên parser, stack trace hoặc chi tiết scanner. Tránh phản hồi quá khác nhau giữa các trường hợp nhạy cảm nếu điều đó tạo oracle có thể bị lạm dụng.

## 16. Kiểm thử Content-Type spoofing

Kiểm thử phải gửi request thật qua multipart parser và pipeline upload, không chỉ gọi một hàm validate MIME type trong unit test.

| Test case | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Metadata đúng | PNG hợp lệ, MIME `image/png`, extension `.png` | Parse/decode thành công trong giới hạn; xử lý theo policy. |
| MIME giả | HTML hoặc nội dung khác nhưng khai báo `image/png` | Bị từ chối hoặc cách ly theo policy; không được coi là ảnh. |
| Extension giả | PDF bytes nhưng filename `.jpg` | Mismatch được phát hiện; không phục vụ như JPEG. |
| MIME thiếu | `application/octet-stream` hoặc không có part Content-Type | Chỉ chấp nhận nếu pipeline server xác minh được định dạng và policy cho phép. |
| Signature giả | Bytes đầu giống signature nhưng cấu trúc file không hợp lệ | Parser/decoder từ chối. |
| File hỏng | Header có vẻ hợp lệ nhưng nội dung bị cắt | Parse/decode thất bại an toàn. |
| Polyglot/trailing data | File có cấu trúc bổ sung không được policy cho phép | Strict validation, re-encode hoặc từ chối. |
| Quá lớn | Body/file vượt byte limit | Dừng đọc stream và từ chối trước khi tiêu thụ thêm tài nguyên. |
| Decompression bomb | Archive nén nhỏ, expanded size lớn | Dừng giải nén khi vượt quota. |
| Parser stress | Image dimensions hoặc PDF complexity quá lớn | Worker timeout/quota; không làm cạn dịch vụ. |
| Filename bất thường | Unicode, separator, CR/LF, path segment | Không dùng raw name làm path hoặc header. |
| Download response | File đã xác minh | Content-Type từ server mapping, nosniff và disposition theo policy. |

Bổ sung test cho nhiều part, part trùng tên, request thiếu boundary, upload bị ngắt giữa chừng, nhiều upload đồng thời, scanner timeout và cleanup quarantine. Kiểm tra file không thể truy cập trước khi được duyệt và user/tenant khác không thể tải file ngoài quyền.

## 17. Sai lầm thường gặp

- **Tin `Content-Type` của multipart part:** đây là metadata do client khai báo, không phải kết quả phân tích bytes.
- **Tin `accept` của HTML file input:** thuộc tính này chỉ hỗ trợ chọn file ở UI.
- **Chỉ kiểm tra extension:** tên file có thể giả mạo và không phản ánh nội dung.
- **Chỉ kiểm tra magic bytes:** signature không xác nhận toàn bộ cấu trúc hoặc an toàn.
- **Chỉ so sánh MIME type với allowlist:** attacker có thể gửi MIME hợp lệ cho bytes sai định dạng.
- **Dùng một parser cho mọi loại file:** mỗi định dạng cần parser/decoder và policy riêng.
- **Parse file trong process chính:** parser có thể tiêu thụ CPU/RAM hoặc có lỗi bảo mật.
- **Giải nén rồi mới kiểm tra kích thước:** dữ liệu có thể đã chiếm hết bộ nhớ/đĩa.
- **Dùng filename làm storage path:** có thể gây traversal, overwrite hoặc va chạm tên.
- **Copy client Content-Type vào response:** browser có thể diễn giải file theo type sai.
- **Cho file upload render inline từ origin nhạy cảm:** nội dung chủ động có thể ảnh hưởng phiên ứng dụng.
- **Coi antivirus là bảo đảm:** scanner không thay thế parser limits, isolation và cập nhật dependency.

## 18. Checklist triển khai

- [ ] Xác định rõ request-level Content-Type và part-level Content-Type; parse multipart bằng thư viện chuẩn.
- [ ] Không dùng client Content-Type hoặc filename làm bằng chứng định dạng.
- [ ] Có allowlist định dạng theo nhu cầu nghiệp vụ, bao gồm quyết định rõ với SVG, HTML, XML, PDF, Office và archive.
- [ ] Dùng signature detection như tín hiệu; xác minh tiếp bằng parser/decoder chuyên dụng.
- [ ] Đối chiếu extension với detected/validated format theo policy.
- [ ] Giới hạn byte thực nhận, kích thước sau giải nén, dimension, page, entry, depth và thời gian.
- [ ] Parser chạy trong worker/container có quyền tối thiểu và quota.
- [ ] Re-encode ảnh hoặc CDR tài liệu khi use case yêu cầu.
- [ ] File chưa scan/duyệt được giữ trong quarantine.
- [ ] Storage key do server tạo; file lưu ngoài web root hoặc private object storage.
- [ ] Metadata phân biệt declared type từ client với detected/validated type từ server.
- [ ] Response Content-Type được chọn từ server mapping; không copy client header.
- [ ] Download có authorization, `X-Content-Type-Options: nosniff` và Content-Disposition phù hợp.
- [ ] Nội dung chủ động không được phục vụ inline từ origin ứng dụng nhạy cảm.
- [ ] Log redaction filename/payload và ghi rõ declared MIME là client-supplied.
- [ ] Có integration test cho MIME spoofing, mismatch, malformed file, resource limits, quarantine và download response.

## 19. Kết luận

`Content-Type` và filename trong upload là metadata do client khai báo, không chứng minh bytes thực tế thuộc định dạng đó. Hãy xác định allowlist theo nghiệp vụ, đọc stream có giới hạn, nhận diện signature như một tín hiệu, rồi parse/decode hoàn chỉnh bằng thư viện chuyên dụng và kiểm tra nội dung theo policy. Giới hạn tài nguyên, cách ly parser, scan hoặc re-encode khi cần, lưu file bằng storage key do server tạo và chỉ phục vụ bằng Content-Type server đã xác minh. Bảo vệ upload và response download là hai bước riêng; cả hai đều cần được thực thi ở server.
