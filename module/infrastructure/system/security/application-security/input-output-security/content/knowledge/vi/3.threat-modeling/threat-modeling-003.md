# Input thoát khỏi context và trở thành code

Một lỗ hổng injection xuất hiện khi dữ liệu mà ứng dụng định xử lý như giá trị lại được bộ phân tích cú pháp hiểu thành một phần của cú pháp điều khiển. Khi đó, input đã thoát khỏi vị trí dữ liệu dự kiến và có thể thay đổi cấu trúc hoặc hành vi của câu lệnh, trang web, template, URL hay tiến trình hệ điều hành.

Trong thiết kế bảo mật ứng dụng, cần lần theo toàn bộ hành trình của dữ liệu không tin cậy: nguồn nhận, các bước giải mã và biến đổi, ranh giới tin cậy, rồi đến điểm sử dụng cuối cùng. Một giá trị được kiểm tra ở đầu vào vẫn có thể trở thành code ở một sink về sau nếu nó được ghép vào sai context, giải mã thêm lần nữa hoặc chuyển qua một bộ phân tích cú pháp khác.

Bài học này thuộc phạm vi thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Trọng tâm là nhận diện lúc input rời khỏi context dữ liệu để trở thành cú pháp thực thi, từ đó mô hình hóa đường tấn công và đặt biện pháp phòng vệ tại đúng ranh giới.

## 1. Context là gì?

Context là vị trí và trạng thái cú pháp mà một bộ phân tích đang xử lý. Cùng một chuỗi ký tự có thể chỉ là văn bản trong một vị trí, nhưng lại có ý nghĩa đặc biệt ở vị trí khác. Ví dụ, dấu nháy có thể kết thúc một giá trị thuộc tính HTML, dấu nháy đơn có thể kết thúc chuỗi SQL, còn dấu chấm phẩy hoặc pipe có thể mang nghĩa điều khiển trong shell.

Một số context phổ biến:

| Context | Bộ phân tích diễn giải | Ranh giới dễ bị vượt qua |
|---|---|---|
| Văn bản HTML | Nội dung hiển thị giữa các phần tử | Ký tự mở thẻ như `<` làm bắt đầu markup |
| Thuộc tính HTML | Giá trị của một thuộc tính trong thẻ | Dấu nháy kết thúc giá trị; thuộc tính sự kiện có thể chạy mã |
| JavaScript | Biểu thức, chuỗi, literal hoặc mã trong script | Dấu nháy, dấu ngoặc hoặc dấu phân cách làm đổi cấu trúc biểu thức |
| URL | Scheme, hostname, path, query và fragment | Scheme hoặc thành phần URL có ngữ nghĩa điều hướng hay thực thi |
| SQL | Từ khóa, định danh, toán tử và literal | Dấu nháy, comment hoặc toán tử thay đổi cấu trúc truy vấn |
| Shell và CLI | Tên chương trình, đối số, toán tử và tùy chọn | Metacharacter của shell hoặc đối số được chương trình hiểu là option |
| Template | Biến, biểu thức và chỉ thị của template engine | Dấu phân cách biểu thức khiến dữ liệu được đánh giá như template |
| HTTP header và log | Trường header hoặc bản ghi | CR/LF và ký tự điều khiển tạo trường hoặc dòng mới |

Context có thể lồng nhau. Một giá trị trong thuộc tính `href` vừa nằm trong context thuộc tính HTML vừa chứa một URL. Một chuỗi JSON được nhúng trong thẻ `script` vừa chịu quy tắc JSON vừa chịu quy tắc phân tích HTML. Khi một giá trị đi qua nhiều lớp, phải bảo vệ từng lớp theo thứ tự và theo đúng parser thực tế.

Cần phân biệt hai dạng vấn đề:

- **Syntax injection:** dữ liệu chứa ký tự làm thay đổi cấu trúc của ngôn ngữ đích, ví dụ đóng chuỗi SQL rồi thêm điều kiện hoặc kết thúc thuộc tính HTML để tạo markup mới.
- **Kích hoạt ngữ nghĩa nguy hiểm:** chuỗi vẫn có thể là một giá trị hợp lệ về cú pháp nhưng mang ý nghĩa chủ động, ví dụ URL dùng scheme `javascript:` hoặc một đối số CLI bị hiểu là tùy chọn nguy hiểm.

Không phải mọi sự cố đều cần một ký tự thoát chuỗi. Điều quan trọng là xác định bộ phân tích hoặc thành phần tiếp theo sẽ diễn giải giá trị đó như thế nào.

## 2. Đường đi từ input đến code

Hãy mô hình hóa một luồng dữ liệu theo chuỗi sau:

~~~text
Nguồn không tin cậy
      |
      v
Parse / decode / normalize
      |
      v
Validation và kiểm tra quyền
      |
      v
Biến đổi / lưu trữ / truyền qua dịch vụ
      |
      v
Sink và context cuối cùng
      |
      v
Parser diễn giải dữ liệu hay cú pháp?
~~~

Nguồn có thể là request HTTP, form, query parameter, header, cookie, webhook, message queue, tệp tải lên, dữ liệu nhập từ đối tác hoặc bản ghi cũ trong cơ sở dữ liệu. Dữ liệu đã lưu vẫn có thể không đáng tin cậy: nó có thể được tạo bởi một phiên bản ứng dụng trước, người dùng khác hoặc một tiến trình nhập dữ liệu.

Sink là nơi dữ liệu được sử dụng theo một ngữ nghĩa cụ thể. Ví dụ: `innerHTML`, câu truy vấn SQL, hàm chạy tiến trình, template engine, thuộc tính `href`, HTTP header, log formatter, bộ giải nén hoặc trình xem tệp. Tìm sink thường hữu ích hơn việc chỉ tìm các trường request vì cùng một trường có thể đi đến nhiều sink khác nhau.

Một đường tấn công thường hình thành khi có một hoặc nhiều điều kiện:

1. Ứng dụng ghép input vào chuỗi cú pháp thay vì truyền nó như một giá trị riêng.
2. Dữ liệu được encode cho context A nhưng sau đó lại dùng trong context B.
3. Một lớp giải mã hoặc chuẩn hóa khác với lớp đã kiểm tra, khiến kiểm tra không còn áp dụng cho giá trị thực tế.
4. Dữ liệu được lưu rồi hiển thị hoặc thực thi ở một thời điểm khác mà không kiểm soát lại sink.
5. Parser, framework, proxy hoặc thành phần đích hiểu cùng một chuỗi theo các quy tắc khác nhau.
6. Một giá trị hợp lệ về cú pháp nhưng có ngữ nghĩa chủ động, như scheme URL, tùy chọn chương trình hoặc template expression.

## 3. Threat modeling cho lỗi context transition

Threat modeling bắt đầu từ luồng dữ liệu và tài sản cần bảo vệ. Với mỗi luồng, hãy xác định ai có thể kiểm soát nguồn, họ kiểm soát được thành phần nào, ứng dụng biến đổi dữ liệu ra sao và thành phần nào sẽ diễn giải kết quả.

### Xác định nguồn, biến đổi và sink

| Thành phần cần ghi nhận | Câu hỏi rà soát | Ví dụ |
|---|---|---|
| Source | Ai có thể cung cấp hoặc sửa dữ liệu? | Người dùng chưa đăng nhập, tenant khác, webhook đối tác |
| Transform | Dữ liệu bị parse, decode, nối chuỗi, serialize hay template hóa ở đâu? | URL decode tại proxy rồi decode thêm trong ứng dụng |
| Trust boundary | Dữ liệu đi qua ranh giới quyền hoặc hệ thống nào? | Browser sang server, API gateway sang service, worker sang shell |
| Sink | Parser hoặc thành phần nào sử dụng dữ liệu? | HTML renderer, database driver, shell, log collector |
| Asset | Điều gì có thể bị tác động? | Phiên người dùng, dữ liệu tenant, máy chủ, bí mật, tính toàn vẹn log |
| Control | Kiểm soát nào giữ dữ liệu ở vai trò dữ liệu? | DOM API an toàn, prepared statement, argument array, allowlist |

### Viết kịch bản đe dọa

Một kịch bản nên mô tả được điều kiện và hậu quả, thay vì chỉ ghi tên lỗ hổng. Có thể dùng mẫu:

> Nếu [tác nhân] kiểm soát [nguồn dữ liệu], họ có thể đưa [giá trị hoặc cấu trúc] qua [các bước biến đổi] đến [sink]. Vì sink diễn giải giá trị trong [context], dữ liệu có thể trở thành [hành vi ngoài dự kiến], dẫn đến [tác động lên tài sản].

Ví dụ: nếu người dùng có thể sửa tên hiển thị được lưu trong cơ sở dữ liệu, họ có thể đưa chuỗi có markup vào hồ sơ. Khi trang quản trị dựng hồ sơ bằng `innerHTML`, trình duyệt diễn giải nội dung đã lưu như HTML. Điều này có thể dẫn đến stored XSS trong phiên của nhân viên quản trị.

### Đánh giá rủi ro

Đánh giá ít nhất bốn yếu tố: khả năng kiểm soát nguồn, mức độ tiếp cận sink, quyền của thành phần thực thi và phạm vi tác động. Cùng một lỗi dựng HTML có thể có mức độ khác nhau tùy trang công khai hay trang quản trị; cùng một lỗi shell có thể nguy hiểm hơn nếu tiến trình chạy với quyền ghi vào hệ thống hoặc đọc được bí mật.

Cũng cần xem xét khả năng khai thác gián tiếp. Người tấn công có thể không gọi trực tiếp sink mà lưu dữ liệu để một nhân viên, tác vụ nền hoặc người dùng khác kích hoạt sau đó. Đừng bỏ qua các luồng bất đồng bộ, dữ liệu cache, báo cáo xuất file và công cụ nội bộ.

## 4. Các kiểu context transition thường gặp

### 4.1. HTML và DOM: dữ liệu trở thành markup hoặc script

XSS xảy ra khi dữ liệu không tin cậy được trình duyệt diễn giải thành nội dung chủ động. Có ba luồng thường gặp:

- **Reflected XSS:** dữ liệu từ request được phản chiếu ngay trong response, ví dụ trang lỗi hoặc trang kết quả tìm kiếm.
- **Stored XSS:** dữ liệu được lưu lại rồi hiển thị cho người dùng khác, ví dụ bình luận, tên hồ sơ hoặc nội dung ticket.
- **DOM-based XSS:** mã phía client lấy dữ liệu từ URL, fragment, storage hoặc message rồi đưa vào một DOM sink không an toàn.

Ví dụ dựng HTML không an toàn:

~~~js
const card = '<p>' + displayName + '</p>';
container.innerHTML = card;
~~~

Nếu `displayName` chứa cú pháp HTML, trình duyệt sẽ phân tích nó như markup. Cách an toàn hơn là tạo phần tử và đặt dữ liệu vào text node:

~~~js
const paragraph = document.createElement('p');
paragraph.textContent = displayName;
container.replaceChildren(paragraph);
~~~

Các sink cần rà soát gồm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, thuộc tính sự kiện, một số API URL và các thư viện DOM thao tác HTML. Ưu tiên API đặt văn bản hoặc template engine có auto-escaping. Nếu sản phẩm cần cho phép HTML giàu định dạng, phải dùng sanitizer HTML theo allowlist và chỉ đưa kết quả vào đúng vị trí HTML fragment đã thiết kế.

CSP (Content Security Policy), Trusted Types và sandbox có thể giảm tác động của một số lỗi DOM XSS. Đây là lớp phòng vệ bổ sung; chúng không thay thế việc kiểm soát sink và dữ liệu.

### 4.2. Template injection: dữ liệu trở thành template source

Template engine thường phân biệt template do ứng dụng kiểm soát với dữ liệu truyền vào template. Nếu ứng dụng ghép input vào template source rồi yêu cầu engine biên dịch hoặc đánh giá, input có thể trở thành biểu thức template.

Ví dụ thiết kế rủi ro ở dạng giả mã:

~~~text
templateSource = 'Xin chào ' + userInput
render(compile(templateSource))
~~~

Thiết kế an toàn là dùng template cố định do ứng dụng quản lý, rồi truyền input vào như biến dữ liệu:

~~~text
render('profile-template', { displayName: userInput })
~~~

Auto-escaping của template engine thường bảo vệ đầu ra HTML trong các vị trí được hỗ trợ, nhưng không bảo vệ trường hợp người dùng kiểm soát chính template source, expression, helper hoặc tên template. Cần giới hạn quyền chọn template, không biên dịch template tùy ý từ người dùng và không cung cấp helper có khả năng đọc file, gọi mạng hoặc thực thi lệnh cho template không đáng tin cậy.

### 4.3. SQL: dữ liệu thay đổi cấu trúc truy vấn

SQL injection xuất hiện khi input được nối vào câu SQL và database parser hiểu một phần input như từ khóa, toán tử hoặc biểu thức. Ví dụ rủi ro:

~~~js
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
const rows = await db.query(sql);
~~~

Dùng prepared statement hoặc parameterized query để database nhận câu lệnh và giá trị qua hai kênh riêng:

~~~js
const rows = await db.query(
  'SELECT id FROM users WHERE email = ?',
  [email]
);
~~~

Placeholder cụ thể phụ thuộc driver. Tham số hóa bảo vệ giá trị dữ liệu, nhưng thường không áp dụng trực tiếp cho tên bảng, tên cột hoặc từ khóa sắp xếp. Với phần cú pháp động, ánh xạ lựa chọn đầu vào qua allowlist định danh cố định. Không nối chuỗi tùy ý chỉ vì input đã qua validation hoặc HTML encoding.

### 4.4. Shell và CLI: dữ liệu trở thành toán tử hoặc tùy chọn

Nếu ứng dụng tạo lệnh shell bằng cách nối chuỗi, các ký tự điều khiển của shell có thể làm thay đổi chuỗi lệnh. Tránh gọi shell với command line được dựng từ dữ liệu không tin cậy.

Trong Node.js, có thể gọi executable cố định và truyền đối số riêng:

~~~js
import { spawn } from 'node:child_process';

const child = spawn('report-tool', ['--format', 'csv', validatedReportId], {
  shell: false
});
~~~

Cách này tránh để shell phân tích các metacharacter trong đối số. Tuy vậy, chương trình `report-tool` vẫn tự phân tích đối số của nó. Một giá trị có thể bị hiểu là option nếu nó xuất hiện ở vị trí tùy chọn. Vì thế phải xác thực đối số theo hợp đồng của chương trình, cố định executable và đường dẫn, giới hạn môi trường/quyền của tiến trình, và dùng dấu phân cách kết thúc option như `--` khi chương trình hỗ trợ và khi vị trí đối số phù hợp.

Không coi `shell: false` là bảo vệ toàn diện. Nó ngăn một lớp diễn giải của shell; nó không ngăn chương trình con có hành vi nguy hiểm, truy cập tệp ngoài phạm vi hoặc hiểu đối số theo cách không mong muốn.

### 4.5. URL và thuộc tính điều hướng: giá trị hợp lệ nhưng có ngữ nghĩa chủ động

Một URL có thể đúng cú pháp nhưng vẫn không an toàn cho chức năng. Nếu ứng dụng nhận URL đích từ người dùng rồi gán thẳng vào `href`, `src` hoặc redirect, cần kiểm tra scheme và đích đến theo chính sách. HTML attribute encoding chỉ bảo vệ ranh giới cú pháp thuộc tính; nó không biến scheme nguy hiểm thành scheme an toàn.

Ví dụ kiểm tra URL khi chỉ cho phép HTTPS đến các host được duyệt:

~~~js
const allowedHosts = new Set(['docs.example.com', 'support.example.com']);
const destination = new URL(userSuppliedUrl, window.location.origin);

if (destination.protocol !== 'https:' || !allowedHosts.has(destination.hostname)) {
  throw new Error('Destination is not allowed');
}

link.href = destination.href;
~~~

Danh sách host trong ví dụ là cấu hình cố định do ứng dụng kiểm soát. Trong hệ thống thực tế, cân nhắc port, subdomain, IDN, redirect chain và chính sách URL tương đối. Không dùng kiểm tra chuỗi con kiểu `hostname.includes('example.com')`, vì nó có thể chấp nhận host giả mạo.

Với query parameter hoặc path segment, dùng API URL để encode từng thành phần. Không encode cả URL như một chuỗi duy nhất và không nhầm encoding với kiểm tra đích đến.

### 4.6. HTTP header và log: dữ liệu tạo thêm trường hoặc bản ghi

Nếu input chứa CR/LF và được ghép vào header hoặc log dạng văn bản, nó có thể tạo dòng hoặc trường mới, làm giả mạo nội dung quan sát hoặc thay đổi response. Dùng API header của framework, từ chối ký tự điều khiển theo hợp đồng và không ghép raw input vào chuỗi header.

Với log, ưu tiên structured logging: truyền dữ liệu thành field riêng để thư viện serialize thay vì tự nối chuỗi. Che token, cookie, mật khẩu, khóa và dữ liệu cá nhân trước khi ghi. Log cần giới hạn quyền đọc, thời gian lưu và quyền export; một log được encode đúng vẫn có thể gây rò rỉ nếu chứa bí mật.

### 4.7. JSON và object: dữ liệu bị chuyển sang bộ diễn giải khác

JSON được parse bằng `JSON.parse` là dữ liệu có cấu trúc, không tự động là JavaScript được thực thi. Rủi ro xuất hiện khi ứng dụng dùng `eval` hoặc cơ chế thực thi mã để xử lý JSON, hoặc nhúng chuỗi JSON vào một context HTML/JavaScript khác mà không bảo vệ context đó.

Dùng serializer JSON chuẩn để tạo response và parser JSON chuẩn để đọc. Sau khi parse, vẫn cần kiểm tra schema, kích thước, kiểu, trường cho phép và quyền truy cập. Tránh deep-merge object không tin cậy vào cấu hình hoặc object nhạy cảm nếu thư viện có thể xử lý các key đặc biệt như `__proto__`, `constructor` hoặc `prototype`. Ưu tiên schema rõ ràng, object có cấu trúc kiểm soát và thư viện merge an toàn.

### 4.8. Tệp và bộ giải nén: nội dung trở thành chỉ thị cho trình xử lý

Tệp tải lên không chỉ là một blob lưu trữ. Khi được trình duyệt, trình xem tài liệu, image decoder, parser XML hoặc bộ giải nén mở ra, nội dung sẽ được diễn giải theo định dạng riêng. Tên tệp, phần mở rộng và MIME type do client gửi đều có thể giả mạo.

Một số context transition cần mô hình hóa:

- Tệp HTML hoặc SVG được phục vụ từ origin ứng dụng có thể được trình duyệt diễn giải như nội dung chủ động.
- Tệp nén có thể chứa đường dẫn thoát khỏi thư mục đích khi giải nén nếu ứng dụng chỉ nối tên entry vào destination.
- Tệp đa định dạng hoặc nội dung sai cấu trúc có thể làm parser xử lý khác với kỳ vọng của ứng dụng.
- Tệp quá lớn, quá sâu hoặc có tỷ lệ giải nén bất thường có thể làm cạn tài nguyên.

Chỉ nhận loại tệp cần thiết; kiểm tra chữ ký và parse bằng thư viện phù hợp; giới hạn kích thước, số lượng, thời gian và tài nguyên giải nén. Lưu bằng tên do máy chủ sinh, ngoài web root hoặc trong vùng cách ly. Khi phục vụ nội dung có thể chủ động, dùng origin riêng hoặc tải xuống dạng attachment với `Content-Disposition` và `X-Content-Type-Options: nosniff` theo chính sách phù hợp. Khi giải nén, chuẩn hóa đường dẫn entry và xác minh đường dẫn đích vẫn nằm trong thư mục gốc cho phép.

## 5. Context lồng nhau: vì sao một lần encode có thể chưa đủ?

Một giá trị có thể đi qua nhiều parser theo thứ tự. Hãy xác định context ngoài cùng trước, rồi các context lồng bên trong. Ví dụ:

| Vị trí sử dụng | Context ngoài | Context bên trong | Kiểm soát cần có |
|---|---|---|---|
| `href` trong HTML | HTML attribute | URL | Encode attribute khi dựng HTML; parse và allowlist URL scheme/host; encode query/path component |
| Dữ liệu trong script của HTML | HTML document | JavaScript hoặc JSON | Tránh inline script động; dùng endpoint JSON hoặc helper nhúng an toàn của framework |
| Nội dung HTML do người dùng soạn | HTML fragment | URL trong `href`, thuộc tính, markup | Sanitizer HTML theo allowlist, kiểm soát URL và chỉ dùng ở sink HTML fragment được phép |
| Giá trị trong truy vấn được dựng từ template | Template source | SQL | Template cố định; SQL parameterization; không để input điều khiển template hoặc cú pháp truy vấn |
| Thông tin người dùng đi vào lệnh | API/worker | CLI argument | Executable cố định, argument array, shell tắt, validation theo CLI và quyền tối thiểu |

Không áp dụng encoding theo thứ tự tùy tiện. Ví dụ, encode HTML trước rồi đưa chuỗi vào SQL không bảo vệ SQL. Encode URL parameter rồi ghép nó vào JavaScript cũng không bảo vệ JavaScript. Cần giữ dữ liệu ở dạng giá trị càng lâu càng tốt, dùng API cấu trúc để chuyển context và chỉ encode tại sink cần biểu diễn văn bản.

Double encoding cũng là vấn đề: nếu dữ liệu đã được encode nhưng lại encode lần nữa, người dùng có thể thấy ký tự escape hiển thị sai. Ngược lại, nếu một tầng decode thêm sau khi kiểm tra, ký tự đã bị che có thể trở thành cú pháp. Hãy thống nhất nơi parse/decode và không giải mã lặp.

## 6. Biện pháp phòng vệ theo thứ tự ưu tiên

### Loại bỏ việc tự dựng cú pháp bằng chuỗi

Ưu tiên API nhận dữ liệu tách biệt khỏi cú pháp:

- DOM API đặt text thay vì `innerHTML` khi chỉ cần văn bản.
- Prepared statement thay vì ghép giá trị vào SQL.
- API tạo tiến trình nhận executable và danh sách đối số riêng thay vì command string.
- Template cố định nhận object dữ liệu thay vì biên dịch template do người dùng kiểm soát.
- URL API nhận query parameter và path segment riêng thay vì nối chuỗi.
- Structured logging và header API thay vì tự dựng dòng văn bản.

Đây là lớp phòng vệ mạnh vì parser nhận cấu trúc và giá trị qua các kênh riêng. Khi framework không có API cấu trúc phù hợp, phải dùng encoder chuyên dụng cho đúng context và kiểm thử với parser thực tế.

### Xác thực và chuẩn hóa theo ngữ nghĩa

Validation xác nhận dữ liệu phù hợp với hợp đồng trường: kiểu, cấu trúc, giới hạn, allowlist và quy tắc nghiệp vụ. Canonicalization thống nhất biểu diễn trước khi kiểm tra hoặc sử dụng, ví dụ URL, Unicode hoặc đường dẫn. Hai bước này không tự bảo vệ mọi sink, nhưng giúp giảm đầu vào mơ hồ và bảo đảm các lớp cùng đánh giá một giá trị.

Kiểm tra quyền độc lập với định dạng. Một ID đúng UUID vẫn có thể trỏ đến tài nguyên của tenant khác. Một URL đúng cú pháp vẫn có thể dẫn đến host không được phép. Một tệp có chữ ký đúng vẫn có thể chứa nội dung không được phép cho nghiệp vụ.

### Encode hoặc sanitize theo context cuối

Nếu phải đưa dữ liệu vào văn bản của một ngôn ngữ, dùng encoder phù hợp với vị trí cụ thể. HTML text, HTML attribute, JavaScript, CSS, URL component và JSON có quy tắc khác nhau. Sanitization dành cho trường hợp sản phẩm cần cho phép một tập con nội dung chủ động, như HTML giàu định dạng; dùng thư viện parser-based và allowlist.

Không encode dữ liệu một lần khi nhận rồi lưu kết quả đã escape cho mọi mục đích. Nên lưu giá trị theo ngữ nghĩa nghiệp vụ và áp dụng encoding tại điểm xuất, vì cùng một giá trị có thể đi đến nhiều context.

### Giảm tác động nếu một sink vẫn bị khai thác

Chạy service và tiến trình con với quyền tối thiểu; tách origin cho nội dung người dùng; giới hạn quyền đọc/ghi; kiểm soát egress mạng; đặt timeout và giới hạn tài nguyên; bảo vệ secret; dùng CSP và Trusted Types khi phù hợp; giám sát log mà không ghi bí mật. Các lớp này làm giảm phạm vi tác động nhưng không thay thế sửa lỗi context transition.

## 7. Kiểm thử để phát hiện input thoát context

Kiểm thử nên dựa trên từng source-to-sink path đã lập trong threat model. Với mỗi đường đi, xác nhận input được giữ là dữ liệu và không thay đổi cấu trúc của context đích.

Các nhóm ca kiểm thử hữu ích:

- **Ký tự phân cách:** dấu nháy đơn/kép, dấu ngoặc nhọn, dấu ngoặc vuông, dấu gạch chéo, dấu chấm phẩy và ký tự điều khiển.
- **Biến thể encoding:** percent-encoding, HTML entity, Unicode tổ hợp, ký tự tương tự và trường hợp decode nhiều lần.
- **Ranh giới lồng nhau:** URL trong HTML attribute, JSON trong HTML document, dữ liệu trong template, dữ liệu qua proxy rồi tới service.
- **Dữ liệu lưu trữ:** tạo dữ liệu ở một phiên rồi kiểm tra các màn hình, email, báo cáo và trang quản trị hiển thị lại.
- **CLI và file:** đối số bắt đầu bằng dấu gạch ngang, đường dẫn tương đối, symbolic link, entry archive có đường dẫn bất thường và loại tệp không khớp metadata.
- **Quyền và tenant:** ID hợp lệ nhưng thuộc tài nguyên khác, URL hợp lệ nhưng host ngoài allowlist, log hoặc response có trường nhạy cảm.

Không chỉ kiểm tra response có chứa chuỗi đầu vào hay không. Hãy kiểm tra hành vi parser: DOM có tạo phần tử ngoài dự kiến không, truy vấn có đổi cấu trúc không, chương trình con có nhận đúng đối số không, redirect có đi đúng host không, header có phát sinh dòng mới không và tệp có thoát khỏi vùng lưu trữ không.

Nên có kiểm thử hồi quy cho các đường đi nguy hiểm đã tìm thấy. Khi đổi framework, template engine, parser, proxy hoặc thư viện serialize, rà soát lại vì thay đổi cách parse có thể làm thay đổi context boundary.

## 8. Ví dụ rà soát một luồng end-to-end

Giả sử một hệ thống nhận `displayName` qua API, lưu vào cơ sở dữ liệu, sau đó dùng trong trang quản trị và trong lệnh tạo báo cáo.

Threat model của luồng này có hai sink độc lập:

1. Trang quản trị: dữ liệu từ database được đưa vào DOM. Nếu render bằng `innerHTML`, input đã lưu có thể trở thành HTML hoặc script khi nhân viên mở trang.
2. Tác vụ báo cáo: dữ liệu được đưa vào command line. Nếu worker nối chuỗi lệnh, input có thể thay đổi cú pháp shell hoặc bị chương trình con hiểu là tùy chọn.

Các kiểm soát tương ứng:

- Ở API: xác thực kiểu và giới hạn tên theo quy tắc nghiệp vụ; kiểm tra quyền ghi vào hồ sơ.
- Ở database: dùng tham số hóa để lưu giá trị.
- Ở giao diện: hiển thị bằng `textContent` hoặc template auto-escaping; không dùng dữ liệu đã lưu như HTML source.
- Ở worker: executable cố định, đối số tách riêng, shell tắt, kiểm tra định dạng theo CLI và chạy với quyền tối thiểu.
- Ở log: ghi mã định danh tác vụ và trạng thái, redaction dữ liệu nhạy cảm; không ghi toàn bộ command chứa bí mật.

Điểm quan trọng là một lần validation ở API không thể bảo đảm an toàn cho cả hai sink. Mỗi nơi sử dụng có context và parser riêng, vì vậy cần kiểm soát tại từng điểm chuyển context.

## 9. Checklist threat modeling và review

- [ ] Liệt kê nguồn dữ liệu có thể bị người dùng, tenant, đối tác hoặc hệ thống ngoài kiểm soát.
- [ ] Tìm mọi sink và API có thể diễn giải dữ liệu như HTML, JavaScript, SQL, shell, template, URL, header, log hoặc định dạng tệp.
- [ ] Vẽ đường đi qua parse, decode, normalize, validate, lưu trữ, serialize và truyền giữa các service.
- [ ] Ghi nhận context ngoài và mọi context lồng nhau tại từng sink.
- [ ] Xác định nơi dữ liệu có thể được giải mã hoặc diễn giải lần nữa sau bước kiểm tra.
- [ ] Kiểm tra việc ghép chuỗi vào cú pháp; thay bằng API cấu trúc hoặc tham số hóa.
- [ ] Áp dụng allowlist cho định danh động, URL scheme/host, loại tệp, template và tùy chọn CLI.
- [ ] Đặt output encoding hoặc sanitizer đúng context cuối, ngay tại sink.
- [ ] Kiểm tra phân quyền và giới hạn tài nguyên độc lập với validation cú pháp.
- [ ] Xem xét dữ liệu lưu trữ, tác vụ nền, trang quản trị, báo cáo và các luồng gián tiếp.
- [ ] Kiểm thử delimiter, encoding lồng nhau, double-decoding, parser differential và dữ liệu được phát lại.
- [ ] Giảm tác động bằng quyền tối thiểu, origin cách ly, CSP/Trusted Types, giới hạn tài nguyên và log có redaction.

Một luồng dữ liệu an toàn giữ được ranh giới giữa giá trị và cú pháp từ lúc tiếp nhận đến lúc sử dụng. Khi review, hãy hỏi: ai kiểm soát dữ liệu, nó đi qua parser nào, context thay đổi ở đâu, và sink cuối có thể hiểu input thành chỉ thị gì? Nếu trả lời rõ các câu hỏi này cho từng source-to-sink path, nhóm phát triển có thể tìm đúng điểm input thoát context và ngăn nó trở thành code ngoài dự kiến.
