# Giới hạn request body và field length

Một request nhỏ có thể chứa một trường cực dài, một request lớn có thể làm ứng dụng giữ nhiều bản sao trong bộ nhớ, còn một tệp nén nhỏ có thể bung ra thành dữ liệu khổng lồ. Vì vậy, bảo vệ API cần giới hạn cả kích thước toàn bộ request body lẫn kích thước và số lượng từng thành phần bên trong.

Request body và field length là một phần của kiểm soát dữ liệu không tin cậy khi vào ứng dụng. Mục tiêu là đặt giới hạn có chủ đích trước khi dữ liệu chiếm tài nguyên đắt đỏ, sau đó xác thực cấu trúc và quy tắc nghiệp vụ trước khi xử lý. Các giới hạn phải thống nhất giữa reverse proxy, web server, parser, ứng dụng, kho lưu trữ và cơ sở dữ liệu.

## 1. Vì sao cần giới hạn ở nhiều cấp?

Nếu chỉ giới hạn tổng body, một request vẫn có thể chứa hàng chục nghìn field nhỏ, một mảng có quá nhiều phần tử hoặc một cấu trúc lồng sâu làm parser tốn CPU. Nếu chỉ giới hạn từng field, kẻ gửi có thể gửi rất nhiều field hoặc file. Nếu chỉ kiểm tra sau khi framework đã đọc toàn bộ body vào RAM, giới hạn đến quá muộn để ngăn cạn bộ nhớ.

Các giới hạn bảo vệ những tài nguyên khác nhau:

| Loại giới hạn | Đơn vị cần xác định | Rủi ro được kiểm soát |
|---|---|---|
| Tổng request body | Byte trước và sau giải nén khi có nén | Bộ nhớ, băng thông, thời gian đọc và parse |
| Field value | Byte, code point hoặc grapheme tùy hợp đồng | Chuỗi quá lớn, lỗi lưu trữ, xử lý tốn tài nguyên |
| Field name | Byte hoặc giới hạn parser hỗ trợ | Tên khóa dài và chi phí parse/lookup |
| Số field và số part | Số lượng | Hash/array phình to, parser tốn CPU và bộ nhớ |
| Số phần tử mảng | Số phần tử | Truy vấn hàng loạt, vòng lặp và fan-out không kiểm soát |
| Độ sâu cấu trúc | Số cấp lồng nhau | Parser, validator hoặc serializer đệ quy quá sâu |
| File upload | Byte mỗi file, số file và tổng byte | Lưu trữ, quét malware, giải mã và xử lý file |
| Thời gian và tốc độ nhận | Giây, byte/giây | Slow request, giữ kết nối và worker quá lâu |
| Tài nguyên sau giải nén/chuyển đổi | Byte, số entry, pixel, trang hoặc thời gian CPU | Zip bomb, ảnh khổng lồ, tài liệu gây cạn tài nguyên |

Một giới hạn chỉ có tác dụng với đúng tầng và đúng đơn vị mà nó đo. Ví dụ, giới hạn 1 MB cho HTTP body không có nghĩa mọi field trong body đều được phép dài 1 MB.

## 2. Giới hạn tổng request body trước khi parse

### Đo theo byte

HTTP body là một chuỗi byte. `Content-Length`, khi có, biểu thị số byte của message body theo giao thức; nó không phải số ký tự nhìn thấy trên màn hình. Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Với request dùng streaming hoặc `Transfer-Encoding: chunked`, có thể không có `Content-Length` để dựa vào.

Do đó, không được chỉ tin `Content-Length` do client gửi. Server hoặc middleware phải đếm số byte thực tế nhận được và dừng đọc khi vượt giới hạn. Với body có nén, cần kiểm soát cả kích thước dữ liệu nén và kích thước sau giải nén; một payload nhỏ có thể mở rộng rất lớn.

Đặt giới hạn ở reverse proxy hoặc API gateway giúp từ chối request lớn trước khi chuyển sâu vào hệ thống. Ứng dụng vẫn cần giới hạn riêng vì có thể được gọi qua đường nội bộ, proxy khác hoặc cấu hình gateway thay đổi. Các tầng nên có giá trị tương thích; nếu gateway cho phép lớn hơn parser của ứng dụng, lỗi 413 hoặc lỗi parse có thể xuất hiện không nhất quán.

### Áp dụng trước khi giữ toàn bộ body trong bộ nhớ

Một pattern rủi ro là đọc toàn bộ request, ghép thành một buffer lớn rồi mới kiểm tra kích thước. Khi đó, ứng dụng đã trả chi phí RAM trước lúc từ chối.

Với upload hoặc body lớn, xử lý theo luồng (stream): đếm byte của từng chunk, kiểm tra giới hạn trước khi ghi hoặc chuyển chunk cho bước tiếp theo, và hủy/đóng luồng khi vượt ngưỡng. Nếu dùng framework, chọn parser hoặc middleware có giới hạn body được áp dụng trong lúc đọc, thay vì chỉ kiểm tra object đã parse.

Giới hạn kích thước cần đi kèm timeout đọc, giới hạn thời gian không hoạt động và giới hạn tốc độ tối thiểu hợp lý. Nếu chỉ có giới hạn byte, một client có thể gửi rất chậm để giữ kết nối và tài nguyên worker trong thời gian dài.

### Xử lý khi vượt giới hạn

HTTP `413 Content Too Large` (trước đây thường gọi là `Payload Too Large`) phù hợp khi tổng body vượt ngưỡng. Với field sai kiểu hoặc vượt giới hạn nghiệp vụ sau khi parse, trả lỗi validation theo hợp đồng API, thường là `400 Bad Request` hoặc `422 Unprocessable Content`. Không phản hồi lại toàn bộ body vi phạm và không đưa dữ liệu nhạy cảm vào thông báo lỗi.

Nếu parser phát hiện body quá lớn, cần bảo đảm luồng được dừng hoặc drain theo cách an toàn của server để tránh giữ tài nguyên. Không tiếp tục parse một body đã bị từ chối chỉ để tạo thông báo lỗi chi tiết.

## 3. Field length: định nghĩa chính xác giới hạn chuỗi

Từ “độ dài” có nhiều nghĩa. Trước khi đặt một con số, hãy xác định ứng dụng muốn giới hạn điều gì:

| Đơn vị | Ý nghĩa | Khi phù hợp |
|---|---|---|
| Byte UTF-8 | Số byte cần truyền hoặc lưu theo UTF-8 | Giới hạn request, cột lưu theo byte, message queue |
| Code unit | Đơn vị nội bộ của một số runtime; JavaScript `.length` đếm UTF-16 code unit | Khi cần khớp giới hạn API/thư viện được định nghĩa theo code unit |
| Unicode code point | Số điểm mã Unicode | Quy tắc độ dài kỹ thuật theo code point |
| Grapheme cluster | Đơn vị ký tự người dùng cảm nhận, có thể gồm nhiều code point | Giới hạn tên hoặc nội dung theo số ký tự hiển thị |

Ví dụ, emoji ngoài Basic Multilingual Plane có thể được JavaScript tính là hai UTF-16 code unit nhưng là một code point. Một ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc nhiều code point kết hợp. Vì vậy, `value.length` không nhất thiết bằng số ký tự người dùng nhìn thấy.

Đối với field văn bản, hợp đồng nên nêu rõ giới hạn theo code point, grapheme cluster hoặc byte. Với trường tên hiển thị, giới hạn grapheme có thể gần với kỳ vọng người dùng hơn. Với dữ liệu lưu trữ hoặc truyền tải, vẫn cần giới hạn byte để kiểm soát tài nguyên và tránh vượt giới hạn của database hoặc message broker.

Ví dụ trong JavaScript:

~~~js
function codePointLength(value) {
  return Array.from(value).length;
}

function utf8ByteLength(value) {
  return Buffer.byteLength(value, 'utf8');
}

const normalized = input.normalize('NFC');

if (codePointLength(normalized) > 80) {
  throw new Error('displayName is too long');
}

if (utf8ByteLength(normalized) > 320) {
  throw new Error('displayName exceeds storage byte limit');
}
~~~

`Array.from` đếm code point, không đếm grapheme cluster. Nếu yêu cầu là số ký tự người dùng cảm nhận, dùng bộ phân đoạn Unicode grapheme như `Intl.Segmenter` và kiểm thử trên môi trường runtime được hỗ trợ. Việc chuẩn hóa NFC trong ví dụ là một quyết định miền dữ liệu; chỉ áp dụng khi quy tắc lưu, tìm kiếm và so sánh của hệ thống nhất quán với chuẩn hóa đó.

Đừng chỉ kiểm tra độ dài trước khi chuẩn hóa nếu chuẩn hóa có thể thay đổi số code point hoặc số byte. Hãy xác định biểu diễn chuẩn mà ứng dụng sẽ lưu và dùng nó khi áp dụng giới hạn. Đồng thời kiểm tra giới hạn của database: một cột giới hạn theo byte có thể từ chối giá trị dù số ký tự vẫn nằm trong giới hạn giao diện.

## 4. Giới hạn cấu trúc bên trong body

### JSON

Giới hạn tổng byte của JSON body trước khi parse, sau đó xác thực schema của object. Schema nên quy định:

- Các field bắt buộc và field tùy chọn.
- Kiểu dữ liệu và miền giá trị của từng field.
- Độ dài chuỗi tối thiểu/tối đa theo đơn vị đã chọn.
- Số phần tử tối đa của mảng.
- Số thuộc tính tối đa và độ sâu object/array nếu parser hoặc ứng dụng hỗ trợ kiểm soát.
- Có từ chối field không được khai báo hay không.

Một JSON body có kích thước nhỏ vẫn có thể chứa cấu trúc lồng sâu hoặc rất nhiều phần tử nhỏ. Điều đó có thể làm validator, mapper hoặc logic nghiệp vụ tốn CPU và bộ nhớ. Giới hạn body là lớp đầu tiên; giới hạn schema và độ phức tạp là lớp tiếp theo.

Không dùng `eval` để đọc JSON. Dùng parser JSON chuẩn, bắt lỗi cú pháp, rồi validate object đã parse. Nếu cần giới hạn độ sâu ngay trong lúc parse vì parser hiện tại không cung cấp kiểm soát phù hợp, cân nhắc parser có giới hạn rõ ràng hoặc định dạng/schema đơn giản hơn.

### Form URL-encoded

Một form có thể gửi nhiều cặp key/value, key lặp lại hoặc cấu trúc lồng nhau tùy parser. Cần giới hạn tổng body, số parameter, độ dài tên field, độ dài value và độ sâu cấu trúc nếu hỗ trợ nested object. Xác định rõ cách xử lý key trùng: từ chối, lấy giá trị đầu/cuối hay chuyển thành mảng; không để proxy, framework và nghiệp vụ diễn giải khác nhau.

### Multipart và file upload

Multipart chứa nhiều part; mỗi part có header, tên field và nội dung riêng. Giới hạn cần bao gồm tổng body, số part, số field văn bản, kích thước từng field, số file, kích thước mỗi file và tổng dung lượng upload. Giới hạn riêng cho tên field và header part cũng giúp tránh metadata quá lớn.

Không tin `Content-Type` hoặc tên file do client cung cấp như bằng chứng định dạng. Giới hạn kích thước không thay thế allowlist loại file, kiểm tra chữ ký, parse an toàn, lưu trữ cách ly và kiểm soát quyền tải xuống. Nếu file được giải nén hoặc chuyển đổi, phải áp dụng thêm giới hạn cho kích thước và số lượng đầu ra.

## 5. Đặt giới hạn ở từng tầng

Một thiết kế nhiều lớp có thể được tổ chức như sau:

| Tầng | Kiểm soát nên có | Mục đích |
|---|---|---|
| CDN / WAF / API gateway | Tổng body bytes, timeout, rate limit, giới hạn kết nối | Chặn sớm request quá lớn hoặc quá chậm |
| Reverse proxy / web server | Body limit, header limit, thời gian đọc và số kết nối | Bảo vệ server trước khi chuyển request vào ứng dụng |
| HTTP framework / parser | Byte limit khi đọc, giới hạn field/parameter/part, parser timeout | Ngăn buffering và parsing vượt ngưỡng |
| Schema validation | Field length, kiểu, array count, nesting, field allowlist | Bảo đảm request đúng hợp đồng API |
| Business logic | Hạn mức theo user/tenant, số thao tác, tổng file, quota | Ngăn lạm dụng hợp lệ về cú pháp nhưng vượt năng lực dịch vụ |
| Database / object storage | Kích thước cột/object, quota, giới hạn transaction | Bảo vệ nơi lưu cuối và tránh lỗi ghi |

Không chỉ đặt một giới hạn toàn cục. Endpoint upload tài liệu, endpoint cập nhật tên hồ sơ và endpoint tìm kiếm có nhu cầu khác nhau. Hãy chọn ngưỡng theo chức năng, kích thước dữ liệu hợp lệ, thiết bị/client thực tế, chi phí xử lý và dung lượng lưu trữ.

Nếu có nhiều tầng, ghi rõ tầng nào là nguồn sự thật cho từng giới hạn. Cấu hình nên được quản lý tập trung hoặc kiểm tra khi triển khai để tránh gateway cho phép 20 MB trong khi ứng dụng chỉ cho phép 2 MB mà không có lý do.

## 6. Ví dụ cấu hình và validation

Ví dụ dưới đây dùng Express để minh họa giới hạn parser JSON và form URL-encoded. Các con số là ngưỡng mẫu; cần điều chỉnh theo hợp đồng từng API.

~~~js
import express from 'express';

const app = express();

app.use(express.json({
  limit: '1mb'
}));

app.use(express.urlencoded({
  extended: false,
  limit: '64kb',
  parameterLimit: 100
}));
~~~

Parser giới hạn body trong lúc đọc. `parameterLimit` hạn chế số parameter của URL-encoded parser; nó không thay thế giới hạn tổng body hoặc validation độ dài từng field. Nếu ứng dụng hỗ trợ multipart, cần middleware upload riêng có giới hạn số field, số file, số part, kích thước field và kích thước file.

Ví dụ cấu hình Multer cho một endpoint upload:

~~~js
const upload = multer({
  storage: multer.diskStorage({
    destination: '/srv/app/quarantine',
    filename: (_req, _file, callback) => {
      callback(null, crypto.randomUUID());
    }
  }),
  limits: {
    fileSize: 10 * 1024 * 1024,
    files: 5,
    fields: 20,
    parts: 25,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});
~~~

Thư mục quarantine phải được cấu hình quyền truy cập và vòng đời phù hợp; ví dụ chỉ minh họa nơi lưu tạm cách ly. Tên lưu trữ do server sinh giúp tránh dùng trực tiếp tên file từ client làm đường dẫn. Sau upload vẫn cần kiểm tra nội dung, loại file, quyền sở hữu, quét hoặc xử lý theo chính sách và chuyển vào kho chính thức khi đạt yêu cầu.

Ví dụ kiểm tra field ở tầng nghiệp vụ:

~~~js
function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new ValidationError('displayName must be a string');
  }

  const normalized = value.normalize('NFC').trim();
  const points = Array.from(normalized).length;
  const bytes = Buffer.byteLength(normalized, 'utf8');

  if (points < 1 || points > 80 || bytes > 320) {
    throw new ValidationError('displayName is outside allowed limits');
  }

  return normalized;
}
~~~

Ví dụ này giả định ứng dụng đã có `ValidationError` và muốn đếm code point. Với một API thực tế, hãy thống nhất việc trim và normalize với quy tắc lưu trữ; không âm thầm thay đổi dữ liệu nếu khoảng trắng hoặc cách biểu diễn có ý nghĩa nghiệp vụ.

## 7. Streaming và xử lý dữ liệu lớn

Không phải mọi body đều cần nạp toàn bộ vào RAM. Với file upload, import dữ liệu hoặc nội dung lớn, xử lý theo stream và ghi vào vùng tạm có quota. Một pipeline an toàn thường có các bước:

1. Kiểm tra quyền và quota của người gửi trước khi nhận dữ liệu lớn.
2. Kiểm tra `Content-Length` nếu có như một tín hiệu sớm, nhưng vẫn đếm byte thực tế trong stream.
3. Áp dụng giới hạn tổng byte và timeout trong khi đọc.
4. Ghi vào vùng cách ly với tên do server sinh; dừng ghi khi vượt ngưỡng.
5. Sau khi nhận đủ, xác minh định dạng và nội dung bằng parser an toàn.
6. Áp dụng giới hạn xử lý sau upload như số trang, kích thước ảnh, số entry archive và thời gian CPU.
7. Chỉ chuyển dữ liệu sang kho chính sau khi xác thực và kiểm tra quyền hoàn tất.

Khi vượt ngưỡng, hủy pipeline và dọn tệp tạm theo cách an toàn. Không để request bị từ chối nhưng file tạm vẫn tồn tại vô thời hạn. Dọn dẹp cần xử lý cả trường hợp client ngắt kết nối, worker crash và tiến trình khởi động lại.

Nếu dữ liệu được nén, theo dõi cả byte nén, byte sau giải nén, số entry và thời gian giải nén. Không chỉ kiểm tra phần mở rộng `.zip` hoặc header `Content-Encoding`. Với archive, xác minh từng đường dẫn entry sau chuẩn hóa vẫn nằm trong thư mục đích; giới hạn tổng kích thước bung ra và số lượng file.

## 8. Ngăn cạn tài nguyên ngoài kích thước body

Kích thước chỉ là một phần của chi phí xử lý. Một request nhỏ vẫn có thể tốn tài nguyên nếu gây regex backtracking, truy vấn database không giới hạn, gọi nhiều dịch vụ hoặc yêu cầu chuyển đổi tài liệu phức tạp.

Kết hợp các biện pháp:

- **Rate limit:** giới hạn request theo IP, user, API key hoặc tenant, có cân nhắc NAT và người dùng hợp lệ.
- **Concurrency limit:** giới hạn số upload, parse hoặc tác vụ tốn CPU chạy đồng thời.
- **Timeout:** đặt thời gian đọc body, thời gian parse và thời gian xử lý nghiệp vụ.
- **Quota:** giới hạn dung lượng lưu, số file, số record import và tổng tài nguyên theo tenant.
- **Giới hạn fan-out:** giới hạn số phần tử khiến ứng dụng gọi downstream hoặc tạo job.
- **Giới hạn truy vấn:** phân trang, giới hạn kết quả và tránh tạo truy vấn không có upper bound.
- **Giới hạn bộ giải mã:** giới hạn pixel ảnh, số trang PDF, độ sâu XML, số entry và kích thước archive sau giải nén.
- **Giới hạn parser/regex:** tránh biểu thức chính quy có catastrophic backtracking và parser không có giới hạn độ sâu hoặc thời gian.

Giới hạn phải tính đến tác động của retry. Nếu client tự động retry request lớn hoặc request lỗi mà không có backoff, tải có thể tăng đột biến. API nên trả lỗi nhất quán, hỗ trợ idempotency khi phù hợp và hướng dẫn retry an toàn.

## 9. Lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra `Content-Length` | Header có thể thiếu hoặc không phản ánh byte thực tế trong stream | Đếm byte thực tế trong lúc đọc; dùng Content-Length như kiểm tra sớm |
| Đọc toàn bộ body rồi mới kiểm tra | RAM đã bị tiêu thụ trước khi từ chối | Giới hạn trong parser hoặc stream trước khi buffer toàn bộ |
| Chỉ giới hạn tổng body | Nhiều field nhỏ, mảng lớn hoặc nesting sâu vẫn gây quá tải | Giới hạn field, field count, array count, depth và parts |
| Dùng JavaScript `.length` như số ký tự người dùng | Đếm UTF-16 code unit, không phải grapheme cluster | Chọn rõ byte/code point/grapheme và kiểm thử Unicode |
| Chỉ giới hạn kích thước file nén | Nội dung bung ra có thể lớn hơn nhiều | Giới hạn cả compressed bytes, decompressed bytes, entry count và thời gian |
| Dùng một ngưỡng cho mọi endpoint | Endpoint nhỏ bị nới quá mức hoặc endpoint hợp lệ bị từ chối | Đặt ngưỡng theo chức năng và hợp đồng API |
| Chỉ validate ở client | Có thể bỏ qua bằng request tự tạo | Thực thi giới hạn và validation ở server; client chỉ hỗ trợ UX |
| Trả lại nguyên body trong lỗi | Tạo thêm chi phí, log rò rỉ hoặc phản chiếu dữ liệu nhạy cảm | Trả mã lỗi và tên field cần sửa ở mức tối thiểu |

## 10. Quan sát, lỗi và vận hành

Ghi nhận loại giới hạn bị vi phạm, endpoint, kích thước đo được, tầng từ chối và mã tương quan. Không ghi toàn bộ request body hoặc file vào log để điều tra. Tránh log giá trị field có thể chứa token, thông tin cá nhân hoặc nội dung nhạy cảm.

Theo dõi các chỉ số như tỷ lệ 413, lỗi schema, kích thước body theo percentile, thời gian parse, RAM, số kết nối đang đọc body, số upload đồng thời, dung lượng quarantine và số request bị timeout. Các chỉ số này giúp nhận ra giới hạn quá thấp làm hỏng trải nghiệm hoặc giới hạn quá cao làm tăng rủi ro.

Khi thay đổi giới hạn, kiểm tra đồng bộ ở gateway, proxy, framework và database. Triển khai theo dõi trước, cập nhật tài liệu API và thông báo cho client khi thay đổi có thể ảnh hưởng đến request hợp lệ. Không nới giới hạn toàn hệ thống chỉ để xử lý một trường hợp ngoại lệ; cân nhắc endpoint riêng, upload theo phiên hoặc direct-to-object-storage với policy và quota.

## 11. Checklist thiết kế

- [ ] Mỗi endpoint có giới hạn tổng body theo byte phù hợp với chức năng.
- [ ] Giới hạn được áp dụng trong lúc nhận/parse, trước khi buffer toàn bộ dữ liệu.
- [ ] Không chỉ tin `Content-Length`; có đếm byte thực tế cho body streaming hoặc chunked.
- [ ] Có timeout đọc, giới hạn tốc độ và giới hạn kết nối phù hợp.
- [ ] Với body nén, có giới hạn dữ liệu nén và sau giải nén.
- [ ] Mỗi field có kiểu, đơn vị độ dài, giá trị tối thiểu/tối đa và quy tắc chuẩn hóa rõ ràng.
- [ ] Có giới hạn số field, số part, số file, số phần tử mảng và độ sâu cấu trúc.
- [ ] Multipart có giới hạn riêng cho file, field text, tên field và tổng dung lượng.
- [ ] File được lưu cách ly, tên do server sinh, kiểm tra nội dung và quyền truy cập trước khi sử dụng.
- [ ] Có quota theo user/tenant, concurrency limit và giới hạn xử lý downstream.
- [ ] Lỗi vượt giới hạn được trả nhất quán, không phản chiếu toàn bộ payload.
- [ ] Log và metrics ghi nhận sự kiện giới hạn mà không làm lộ dữ liệu nhạy cảm.
- [ ] Kiểm thử boundary: đúng ngưỡng, vượt một byte, field rỗng, Unicode, nhiều field, nesting sâu, chunked body, client ngắt kết nối và archive bung lớn.

Thiết kế tốt bắt đầu bằng việc xác định tài nguyên nào có thể bị tiêu thụ và ở tầng nào. Giới hạn body bảo vệ đường nhận dữ liệu; giới hạn field và cấu trúc bảo vệ parser cùng logic nghiệp vụ; quota, timeout và concurrency bảo vệ hệ thống trong lúc xử lý. Khi các giới hạn được định nghĩa rõ đơn vị, áp dụng sớm và nhất quán từ gateway đến nơi lưu trữ, ứng dụng có thể từ chối dữ liệu quá mức trước khi nó trở thành sự cố tài nguyên.
