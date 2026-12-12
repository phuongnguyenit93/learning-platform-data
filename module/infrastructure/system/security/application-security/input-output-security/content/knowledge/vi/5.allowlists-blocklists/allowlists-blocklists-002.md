# Blocklist dễ bỏ sót biến thể và encoding khác

Blocklist (danh sách chặn) thường mô tả các chuỗi hoặc mẫu mà ứng dụng cho là nguy hiểm. Cách làm này có vẻ đơn giản: tìm một từ khóa, ký tự hoặc đoạn mã bị cấm rồi từ chối request. Tuy nhiên, dữ liệu có thể được biểu diễn theo nhiều cách khác nhau, được giải mã ở nhiều tầng hoặc được parser diễn giải theo quy tắc riêng. Một blocklist hữu hạn khó bao quát hết các biến thể đó.

Ví dụ, một bộ lọc có thể tìm một chuỗi ở dạng văn bản thường nhưng thành phần phía sau nhận giá trị đã percent-decode, HTML entity decode hoặc chuẩn hóa Unicode. Bộ lọc và thành phần sử dụng khi đó không nhìn thấy cùng một giá trị. Kẻ tấn công có thể lợi dụng khoảng cách này để đưa dữ liệu qua kiểm tra rồi kích hoạt hành vi ngoài dự kiến.

Trong thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, blocklist chỉ nên là lớp phụ trợ cho các quy tắc rõ ràng. Phòng vệ chính cần dựa trên parsing đúng định dạng, canonicalization nhất quán, validation theo allowlist và API tách dữ liệu khỏi cú pháp. Đầu ra vẫn phải được encode theo context sử dụng.

## 1. Vì sao blocklist khó bao phủ đầy đủ?

Blocklist trả lời câu hỏi: “Có thấy một mẫu bị cấm trong chuỗi này không?”. Nhưng câu hỏi bảo mật thực tế thường là: “Thành phần tiếp theo sẽ diễn giải giá trị này thành gì, và giá trị đó có được phép trong chức năng này không?”. Hai câu hỏi không tương đương.

Có nhiều nguyên nhân khiến cùng một ý nghĩa có thể có nhiều biểu diễn:

- **Khác chữ hoa và chữ thường:** một thành phần so sánh không phân biệt hoa thường, trong khi blocklist chỉ lưu một kiểu chữ.
- **Encoding khác nhau:** ký tự có thể được biểu diễn bằng percent-encoding trong URL, HTML entity trong HTML hoặc escape sequence trong JSON và ngôn ngữ lập trình.
- **Nhiều lớp encoding:** proxy, framework và mã nghiệp vụ có thể giải mã ở các thời điểm khác nhau. Một bộ lọc kiểm tra trước khi giải mã sẽ thấy dữ liệu khác với sink.
- **Unicode:** một ký tự có thể có dạng dựng sẵn hoặc dạng ký tự cơ sở cộng dấu kết hợp; một số ký tự nhìn giống nhau nhưng có code point khác.
- **Khác quy tắc phân cách:** hệ điều hành, thư viện đường dẫn hoặc parser có thể hiểu dấu gạch chéo, dấu gạch chéo ngược, dấu chấm và khoảng trắng khác nhau.
- **Ngữ nghĩa parser:** một chuỗi không chứa từ khóa bị chặn vẫn có thể được hiểu là scheme URL, tùy chọn CLI, tên thuộc tính hoặc cấu trúc điều khiển.
- **Khác biệt giữa các tầng:** reverse proxy, web server, framework và ứng dụng có thể parse cùng request theo cách không giống nhau.

Không thể giải quyết vấn đề bằng cách thêm vô hạn mẫu vào blocklist. Mỗi quy tắc mới có thể bỏ sót một biến thể khác hoặc vô tình chặn dữ liệu hợp lệ.

## 2. Các nhóm biến thể thường bị bỏ sót

### 2.1. Khác chữ hoa và chữ thường

Một số định danh hoặc từ khóa được so sánh không phân biệt hoa thường. Nếu blocklist chỉ kiểm tra một cách viết, các cách viết khác có thể không khớp. Tuy nhiên, không phải mọi dữ liệu đều nên chuyển về chữ thường: mật khẩu, token, dữ liệu nhị phân và một số định danh có phân biệt hoa thường.

Hãy xác định quy tắc so sánh của chính thành phần đích. Với enum hoặc mã định danh được quy định không phân biệt hoa thường, chuẩn hóa theo quy tắc ASCII hoặc Unicode được xác định rõ rồi so sánh với allowlist. Không tự ý đổi chữ của toàn bộ input.

### 2.2. Percent-encoding và giải mã nhiều lần

URL cho phép biểu diễn một số ký tự bằng percent-encoding. Một request có thể được decode ở proxy, web server, framework hoặc ứng dụng. Nếu blocklist chạy trước khi decode nhưng sink sử dụng giá trị sau decode, hai tầng đang kiểm tra hai biểu diễn khác nhau.

Một lỗi thiết kế khác là decode lặp. Dữ liệu đã được decode một lần có thể vẫn chứa chuỗi trông giống một escape sequence; tầng sau decode tiếp và tạo ra ký tự mà tầng kiểm tra trước chưa nhìn thấy. Hãy xác định một thành phần chịu trách nhiệm parse/decode theo giao thức, dùng kết quả đó xuyên suốt và từ chối biểu diễn lỗi hoặc mơ hồ.

Không tự gọi hàm URL decode nhiều lần để “chắc chắn đã sạch”. Decode lặp có thể thay đổi ngữ nghĩa và mở ra chênh lệch giữa proxy với ứng dụng. Nếu hợp đồng giao thức không cho phép một dạng mã hóa cụ thể, hãy từ chối dạng đó theo quy tắc parse rõ ràng.

### 2.3. HTML entity, JSON escape và escape của ngôn ngữ

Một ký tự có thể được viết bằng HTML entity trong tài liệu HTML, bằng escape trong JSON hoặc bằng escape của ngôn ngữ lập trình. Blocklist chỉ quét văn bản thô có thể không thấy ký tự sau khi parser giải mã.

Ví dụ về nguyên tắc: bộ lọc văn bản kiểm tra nội dung trước khi HTML parser xử lý entity không nhất thiết kiểm tra được cây DOM cuối cùng. Tương tự, chuỗi JSON sau khi parse có giá trị khác với chuỗi ký tự JSON trên wire. Kiểm soát phải đặt ở đúng lớp: parse định dạng bằng parser chuẩn, validation giá trị đã parse và encode khi đưa vào context đầu ra.

### 2.4. Unicode và ký tự tương tự

Unicode cho phép biểu diễn một số văn bản theo nhiều chuỗi code point tương đương về mặt hiển thị. Ngoài ra còn có ký tự tương tự về hình dạng nhưng khác code point, ký tự độ rộng bằng không, dấu điều khiển hướng văn bản và ký tự khoảng trắng đặc biệt.

Điều này ảnh hưởng đến tên tài khoản, tên miền, đường dẫn, khóa định danh và các quy tắc so sánh. Một blocklist chỉ tìm ký tự ASCII có thể không phát hiện dạng Unicode tương tự; nhưng xóa tất cả ký tự ngoài ASCII cũng làm hỏng tên quốc tế và không phải biện pháp tổng quát.

Chọn chính sách Unicode theo trường dữ liệu. Với định danh cần so sánh tương đương, có thể chuẩn hóa NFC hoặc dùng quy tắc case folding đã xác định. NFKC có thể hữu ích cho một số loại identifier nhưng có thể làm mất khác biệt có ý nghĩa; không áp dụng đại trà cho nội dung hiển thị hoặc dữ liệu tự do. Với tên miền quốc tế, dùng thư viện IDNA phù hợp thay vì tự viết bộ chuyển đổi.

### 2.5. Dấu phân cách và đường dẫn

Đường dẫn có thể chứa thành phần tương đối, dấu phân cách khác nhau theo hệ điều hành, ký tự mã hóa hoặc symbolic link. Chặn một chuỗi như `..` trong raw input không chứng minh đường dẫn cuối cùng nằm trong thư mục được phép.

Thay vì tìm một mẫu nguy hiểm, hãy dùng API đường dẫn của nền tảng để tạo đường dẫn chuẩn, xác định đường dẫn thực tế và xác minh nó vẫn nằm bên trong thư mục gốc được phép. Cần tính đến symbolic link, mount point và thay đổi giữa thời điểm kiểm tra với thời điểm mở tệp. Ưu tiên mở tệp bằng API có thể ràng buộc với thư mục gốc hoặc handle đã kiểm tra khi nền tảng hỗ trợ.

### 2.6. Ngữ nghĩa URL và CLI

Một URL có thể không chứa chuỗi bị chặn nhưng vẫn có scheme hoặc hostname không được phép. Một giá trị cũng có thể được truyền an toàn như một đối số tiến trình nhưng bị chương trình con hiểu là tùy chọn điều khiển.

Với URL, parse bằng thư viện chuẩn rồi allowlist scheme, hostname, port và các thành phần cần thiết. Với CLI, cố định executable, truyền đối số riêng thay vì command string và xác thực từng đối số theo hợp đồng của chương trình. Khi chương trình hỗ trợ, dùng dấu phân cách kết thúc option để giá trị tiếp theo không bị hiểu nhầm là cờ.

## 3. Ví dụ: blocklist và parser nhìn thấy dữ liệu khác nhau

Giả sử một ứng dụng muốn cấm một số đường dẫn nội bộ. Một cách làm yếu là tìm chuỗi `admin` trong raw query rồi cho phép request nếu không tìm thấy. Cách này có nhiều vấn đề:

- Giá trị có thể được percent-decode sau khi blocklist chạy.
- Chữ hoa/thường có thể được xử lý không nhất quán.
- Một URL có thể được parser diễn giải thành hostname, path hoặc thành phần khác với cách kiểm tra chuỗi đơn giản.
- Một route có thể được ánh xạ sau bước chuẩn hóa, rewrite hoặc routing ở proxy.

Cách thiết kế tốt hơn là không quyết định quyền truy cập dựa trên việc chuỗi có chứa từ khóa hay không. Hãy parse request thành route và tài nguyên có cấu trúc, ánh xạ route vào quyền cụ thể, sau đó kiểm tra người gọi có quyền truy cập tài nguyên đó không. Nếu chức năng chỉ cho phép một tập route, khai báo allowlist route hoặc handler được phép.

Ví dụ minh họa allowlist route:

~~~ts
const routes = new Map([
  ['/profile', 'profile.read'],
  ['/reports', 'reports.read'],
]);

function requiredPermission(pathname: string): string {
  const permission = routes.get(pathname);
  if (!permission) {
    throw new Error('Route is not allowed');
  }
  return permission;
}
~~~

Trong ứng dụng thực tế, `pathname` phải đến từ router hoặc URL parser đã cấu hình nhất quán với web server; không tự lấy raw request string rồi giả định nó đã được canonicalize. Kiểm tra quyền trên tài nguyên sau khi route được xác định.

## 4. Blocklist có thể hữu ích ở đâu?

Blocklist không phải lúc nào cũng vô dụng. Nó có thể là một lớp bổ sung trong các trường hợp có phạm vi hẹp và quy tắc rõ ràng:

- Từ chối ký tự điều khiển trong một trường không cho phép chúng, chẳng hạn CR/LF trong một giá trị header.
- Chặn một số loại tệp đã biết là không được chấp nhận trong một chức năng upload, song song với kiểm tra định dạng thực tế.
- Phát hiện mẫu tấn công phổ biến để ghi nhận, cảnh báo hoặc áp dụng rate limit.
- Ngăn một số giá trị đặc biệt trong một trường nghiệp vụ có hợp đồng chặt chẽ.
- Áp dụng chính sách bảo vệ bổ sung ở WAF hoặc gateway, nơi blocklist được dùng để phát hiện chứ không phải làm ranh giới tin cậy duy nhất.

Để blocklist hữu ích, cần xác định rõ dữ liệu nào được kiểm tra, ở biểu diễn nào, parser nào sẽ dùng nó và hậu quả khi mẫu bị phát hiện. Với trường có miền giá trị nhỏ, allowlist thường đơn giản và đáng tin cậy hơn. Với nội dung tự do, không nên giả định có thể liệt kê mọi chuỗi nguy hiểm.

Blocklist cũng cần tránh false positive. Một chuỗi có từ khóa nhạy cảm có thể là dữ liệu hợp lệ trong tên sản phẩm, bài viết, mã nguồn hoặc trao đổi hỗ trợ. Hãy áp dụng chính sách theo trường và chức năng thay vì cấm từ khóa toàn cục.

## 5. Quy trình phòng vệ: parse, canonicalize, validate, use

Một quy trình vững chắc cần làm cho bước kiểm tra và bước sử dụng cùng nhìn thấy một giá trị có ý nghĩa giống nhau.

### Bước 1: Parse theo đúng định dạng

Dùng parser chuẩn của giao thức hoặc framework để phân tích URL, JSON, multipart, đường dẫn hay định dạng tệp. Đặt giới hạn kích thước, độ sâu, số phần tử và thời gian xử lý. Từ chối dữ liệu sai cú pháp hoặc có biểu diễn mơ hồ mà hợp đồng không cho phép.

Không dùng regex thay cho parser của HTML, URL, JSON, XML, SQL hoặc định dạng nhị phân. Regex có thể hữu ích để kiểm tra một trường đơn giản sau khi parse, nhưng không nên được dùng để tái tạo ngữ nghĩa của một ngôn ngữ phức tạp.

### Bước 2: Canonicalize một cách có chủ đích

Chọn biểu diễn chuẩn theo loại dữ liệu:

- URL: dùng URL parser; thống nhất cách xử lý hostname, scheme, port và path.
- Unicode: chọn normalization/case policy phù hợp với loại identifier.
- Đường dẫn: dùng path API của hệ điều hành và kiểm tra đường dẫn thực tế.
- Tên tệp: chuẩn hóa và tạo tên lưu trữ riêng do máy chủ sinh.
- Mã enum: chuẩn hóa theo quy tắc chính thức trước khi tra cứu allowlist.

Chỉ decode theo giao thức ở đúng tầng và đúng số lần. Nếu proxy và ứng dụng có thể cùng decode hoặc rewrite, cấu hình và kiểm thử để hai bên thống nhất. Tránh lưu nhiều biến thể biểu diễn của cùng một định danh nếu điều đó làm phát sinh khác biệt khi so sánh hoặc phân quyền.

### Bước 3: Validate theo allowlist và ngữ nghĩa

Sau khi parse và canonicalize, xác nhận giá trị phù hợp với hợp đồng của trường: kiểu, miền giá trị, cấu trúc, giới hạn, danh sách route, scheme, host, loại tệp hoặc tập tùy chọn được phép.

Ví dụ kiểm tra enum bằng allowlist:

~~~ts
const allowedModes = new Set(['summary', 'detail', 'export']);

function parseMode(value: unknown): string {
  if (typeof value !== 'string') {
    throw new Error('mode must be a string');
  }

  const normalized = value.toLowerCase();
  if (!allowedModes.has(normalized)) {
    throw new Error('unsupported mode');
  }
  return normalized;
}
~~~

Ví dụ này chỉ phù hợp nếu hợp đồng của `mode` quy định không phân biệt hoa thường theo quy tắc ASCII. Không áp dụng `.toLowerCase()` cho mọi trường hoặc mọi ngôn ngữ. Với identifier Unicode, cần quy định normalization và case folding rõ ràng.

Validation cú pháp không thay thế phân quyền. Một đường dẫn có dạng hợp lệ vẫn có thể trỏ đến tài nguyên mà người gọi không được phép truy cập. Một hostname nằm trong allowlist vẫn có thể dẫn tới nội dung không phù hợp nếu hệ thống cho phép redirect sang đích khác.

### Bước 4: Dùng API tách dữ liệu khỏi cú pháp

Ngay cả sau khi validation, vẫn giữ dữ liệu ở dạng giá trị khi sử dụng:

- SQL: prepared statement và placeholder cho giá trị; allowlist cho định danh động.
- Shell: executable cố định, argument array và `shell: false` khi phù hợp; kiểm tra ngữ nghĩa của chương trình con.
- HTML: DOM API đặt text hoặc template auto-escaping; sanitizer parser-based nếu cần cho phép HTML.
- URL: URL API và từng query/path component; kiểm tra scheme và đích đến.
- JSON: serializer/parser chuẩn; kiểm tra schema và loại bỏ trường nhạy cảm.
- Log: structured logging, xử lý ký tự điều khiển và redaction.

### Bước 5: Encode tại điểm xuất

Nếu dữ liệu được biểu diễn trong đầu ra, encode theo context cuối cùng. HTML text, HTML attribute, JavaScript, URL component và các định dạng khác có quy tắc riêng. Đừng lưu một bản đã HTML-encode rồi dùng nó cho SQL, JSON hoặc shell. Dữ liệu nên được lưu theo ý nghĩa nghiệp vụ; encoding diễn ra tại sink.

## 6. Canonicalization không phải là “biến mọi thứ thành chữ thường”

Chuẩn hóa cần gắn với ngữ nghĩa. Nếu chuẩn hóa quá rộng, ứng dụng có thể thay đổi dữ liệu hợp lệ hoặc tạo ra va chạm định danh.

Một số lưu ý:

- Không chuyển mật khẩu, token, chữ ký hoặc dữ liệu nhị phân sang chữ thường.
- Không xóa dấu tiếng Việt hoặc ép tên người dùng sang ASCII chỉ để đơn giản hóa blocklist.
- Không áp dụng NFKC cho mọi nội dung tự do; chỉ dùng khi chính sách identifier cho phép các tương đương đó.
- Không tự decode percent-encoding trong mọi chuỗi; chỉ parse theo giao thức đang xử lý.
- Không dùng một hàm normalize cho cả URL, đường dẫn hệ điều hành, tên hiển thị và mã định danh.
- Không kiểm tra một đường dẫn đã normalize rồi mở lại bằng một chuỗi có thể bị thay đổi hoặc chịu symbolic link khác.

Mục tiêu là tạo một biểu diễn chuẩn phù hợp với loại dữ liệu và bảo đảm các bước validation, authorization và sử dụng đều dựa trên biểu diễn đó.

## 7. Các ví dụ theo từng bề mặt tấn công

### URL và redirect

Không dùng blocklist để tìm một vài scheme nguy hiểm trong raw URL. Parse URL rồi chỉ chấp nhận scheme và host cần thiết. Với redirect nội bộ, ưu tiên route tương đối do ứng dụng kiểm soát hoặc ánh xạ mã đích sang URL cố định. Không cho phép chuỗi con hostname quyết định quyền.

### Đường dẫn và upload

Không chỉ chặn `..` hoặc dấu gạch chéo trong tên tệp. Tạo tên lưu trữ do máy chủ sinh, dùng API đường dẫn, kiểm tra đường dẫn thực tế nằm trong thư mục gốc, kiểm tra loại tệp bằng nội dung và parser, giới hạn tài nguyên, lưu cách ly và kiểm tra quyền mỗi lần tải xuống.

### HTML và XSS

Không cố liệt kê mọi thẻ, thuộc tính hoặc chuỗi script nguy hiểm bằng blocklist. Nếu chỉ cần văn bản, hiển thị bằng `textContent` hoặc template auto-escaping. Nếu cần HTML do người dùng tạo, dùng sanitizer dựa trên parser với allowlist thẻ, thuộc tính và scheme URL.

### SQL và shell

Không chặn một số ký tự dấu nháy hoặc dấu chấm phẩy rồi ghép chuỗi vào câu lệnh. Dùng prepared statement cho SQL và API tạo tiến trình có đối số tách riêng cho shell. Allowlist các thành phần cú pháp động và xác thực theo hợp đồng của chương trình.

### Log và API

Không chỉ xóa chuỗi xuống dòng bằng một phép thay thế tùy tiện. Dùng structured logging và API header của framework, từ chối ký tự điều khiển không được phép và redaction dữ liệu nhạy cảm. Với API, serialize đúng định dạng, kiểm tra schema và chỉ trả các trường caller được phép xem.

## 8. Lỗi thiết kế thường gặp

| Cách làm | Vấn đề | Cách xử lý tốt hơn |
|---|---|---|
| Chặn một vài từ khóa hoặc ký tự | Biến thể encoding, hoa/thường và Unicode có thể không khớp | Parse đúng định dạng, canonicalize và validate theo allowlist |
| Chạy blocklist trước khi decode nhưng dùng giá trị sau decode | Bộ lọc và sink đánh giá hai biểu diễn khác nhau | Một tầng parse/decode rõ ràng; dùng cùng kết quả đã parse |
| Decode nhiều lần để tìm mẫu bị che | Có thể tạo ra ngữ nghĩa khác với parser hoặc mở đường cho double-decoding | Decode đúng một lần theo giao thức; từ chối biểu diễn sai hoặc mơ hồ |
| Chuyển mọi chuỗi sang chữ thường hoặc ASCII | Làm sai dữ liệu hợp lệ, gây va chạm hoặc không khớp quy tắc parser | Chính sách normalization riêng cho từng trường |
| Dùng regex để lọc HTML, URL hoặc đường dẫn | Regex không thay thế được parser và quy tắc nền tảng | Parser chuẩn, DOM API, URL API và path API |
| Coi blocklist WAF là kiểm soát duy nhất | Có thể bỏ sót đường đi nội bộ, dữ liệu lưu trữ hoặc parser khác | Kiểm soát ở server và sink; WAF chỉ là lớp bổ sung |
| Validation xong rồi ghép chuỗi vào lệnh | Dữ liệu hợp lệ vẫn có thể thay đổi cú pháp context khác | Prepared statement, argument array, serializer hoặc API cấu trúc |

## 9. Checklist review

- [ ] Xác định parser và biểu diễn dữ liệu ở từng ranh giới: proxy, web server, framework, ứng dụng và sink.
- [ ] Kiểm tra hoa/thường, percent-encoding, HTML entity, JSON escape, Unicode và trường hợp decode lặp.
- [ ] Từ chối dữ liệu sai định dạng hoặc mơ hồ theo hợp đồng giao thức.
- [ ] Chỉ canonicalize theo quy tắc của loại dữ liệu; không áp dụng một phép biến đổi toàn cục.
- [ ] Dùng allowlist cho enum, route, scheme/host, định danh SQL, loại tệp và tùy chọn CLI.
- [ ] Kiểm tra quyền truy cập trên tài nguyên đã được parse/canonicalize.
- [ ] Dùng API cấu trúc để giữ dữ liệu tách khỏi cú pháp ở SQL, shell, DOM, URL, JSON và log.
- [ ] Encode hoặc sanitize theo context cuối tại sink.
- [ ] Kiểm tra path traversal, symbolic link, archive entry và điều kiện TOCTOU khi xử lý tệp.
- [ ] Đảm bảo WAF/blocklist chỉ là lớp bổ sung; kiểm soát cốt lõi nằm trong ứng dụng.
- [ ] Kiểm thử các biến thể hợp lệ, sai định dạng, encoding lồng nhau và dữ liệu được lưu rồi phát lại.
- [ ] Theo dõi false positive và cập nhật chính sách mà không mở rộng blocklist một cách tùy tiện.

Blocklist có thể giúp phát hiện một số mẫu đã biết, nhưng không thể định nghĩa đầy đủ tập dữ liệu nguy hiểm trong mọi parser và mọi cách biểu diễn. Thiết kế an toàn bắt đầu bằng việc hiểu định dạng, chuẩn hóa đúng ngữ nghĩa, chỉ chấp nhận giá trị được phép và giữ dữ liệu tách khỏi cú pháp tại sink. Khi cần blocklist, hãy xem nó là một quy tắc phụ có phạm vi rõ ràng và không đặt toàn bộ niềm tin bảo mật vào việc tìm thấy mọi biến thể của một chuỗi.
