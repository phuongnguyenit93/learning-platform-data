# Input validation và output encoding giải quyết vấn đề khác nhau

Input validation và output encoding đều là kiểm soát bảo mật dữ liệu, nhưng chúng xử lý hai câu hỏi khác nhau. Validation xác định dữ liệu đầu vào có đúng kiểu, đúng cấu trúc và được phép theo quy tắc nghiệp vụ hay không. Output encoding chuyển dữ liệu thành dạng an toàn khi đặt vào một ngữ cảnh đầu ra cụ thể, để trình duyệt, bộ phân tích cú pháp hoặc hệ điều hành không hiểu nhầm dữ liệu đó thành mã lệnh.

Một giá trị có thể hợp lệ về nghiệp vụ nhưng vẫn nguy hiểm khi hiển thị. Ví dụ, tên hiển thị `Minh <script>...</script>` có thể là chuỗi hợp lệ theo giới hạn độ dài, nhưng nếu đưa thẳng vào HTML thì trình duyệt có thể diễn giải thẻ script. Ngược lại, một chuỗi đã được HTML-encode vẫn có thể sai nghiệp vụ, quá dài, chứa mã định danh không tồn tại hoặc không được phép truy cập. Vì vậy, ứng dụng cần nhiều lớp kiểm soát đúng vị trí.

Bài học này thuộc phạm vi thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng: phân biệt validation, canonicalization, sanitization và encoding theo ngữ cảnh HTML, JavaScript, URL, JSON, log, API và shell; từ đó giảm injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu.

## 1. Theo dõi dữ liệu qua ranh giới tin cậy

Coi dữ liệu đến từ trình duyệt, ứng dụng di động, API đối tác, tệp tải lên, hàng đợi, webhook, biến môi trường và hệ thống bên ngoài là không tin cậy cho đến khi ứng dụng kiểm tra nó. Dữ liệu lấy từ cơ sở dữ liệu cũng không mặc nhiên an toàn: nó có thể được ghi bởi phiên bản ứng dụng cũ, người dùng có quyền khác, tác vụ nhập dữ liệu hoặc một nguồn đã bị xâm nhập.

Một luồng xử lý thường có các điểm kiểm soát sau:

1. **Tiếp nhận và phân tích cú pháp (parse):** xác định định dạng, giới hạn kích thước và giải mã theo giao thức đúng một lần.
2. **Canonicalization:** đưa biểu diễn về dạng chuẩn để các lớp tiếp theo hiểu cùng một giá trị.
3. **Input validation:** kiểm tra kiểu, cấu trúc, miền giá trị, giới hạn và quy tắc nghiệp vụ.
4. **Xử lý theo ngữ nghĩa:** phân quyền, truy vấn cơ sở dữ liệu bằng tham số, gọi dịch vụ bằng API an toàn.
5. **Kiểm soát trước khi xuất:** loại bỏ trường nhạy cảm, chọn đúng định dạng và encode hoặc serialize theo đích nhận.

Không phải dữ liệu nào cũng cần đủ bốn kỹ thuật. Hãy chọn theo loại dữ liệu và nơi dữ liệu sẽ được dùng. Một trường tên người dùng cần validation theo quy tắc tên và encoding khi hiển thị HTML. Một đoạn nội dung HTML do người dùng soạn có thể cần sanitizer theo chính sách HTML được phép. Một đường dẫn tệp cần canonicalization và kiểm tra nó vẫn nằm trong thư mục được phép.

## 2. Bốn kỹ thuật có mục tiêu khác nhau

| Kỹ thuật | Câu hỏi cần trả lời | Thời điểm thường dùng | Không thay thế được |
|---|---|---|---|
| Input validation | Giá trị có đúng kiểu, cấu trúc, giới hạn và quy tắc nghiệp vụ không? | Tại ranh giới nhận dữ liệu và trước thao tác nhạy cảm | Encoding theo ngữ cảnh, truy vấn tham số hóa, phân quyền |
| Canonicalization | Các biểu diễn khác nhau có đang chỉ cùng một giá trị không? | Trước validation, so sánh, phân quyền hoặc kiểm tra đường dẫn | Validation và encoding |
| Sanitization | Nếu chấp nhận nội dung chủ động, có thể loại bỏ cấu trúc nguy hiểm theo một chính sách cho phép không? | Khi sản phẩm cần giữ một tập con nội dung như HTML giàu định dạng | Encoding phổ quát, validation nghiệp vụ, bảo vệ SQL/shell |
| Output encoding | Làm sao để giá trị được hiểu là dữ liệu trong đúng ngữ cảnh đích? | Ngay tại điểm đưa dữ liệu vào HTML, JavaScript, URL, JSON hoặc đầu ra khác | Validation, sanitizer HTML, truy vấn tham số hóa |

Hãy giữ riêng các mục tiêu này trong thiết kế. Validation có thể từ chối một chuỗi không hợp lệ, nhưng không làm cho mọi chuỗi hợp lệ trở nên an toàn trong HTML. Sanitization có thể giữ lại một số thẻ HTML, nhưng không biến kết quả thành an toàn để ghép vào JavaScript hoặc câu lệnh shell. HTML encoding cũng không bảo vệ một truy vấn SQL.

## 3. Input validation: xác nhận dữ liệu được phép

Validation là kiểm tra dữ liệu có phù hợp với hợp đồng đầu vào của chức năng hay không. Hợp đồng nên được định nghĩa rõ theo kiểu dữ liệu, cấu trúc, độ dài, miền giá trị, định dạng và quy tắc nghiệp vụ.

Ưu tiên **allowlist**: xác định chính xác những giá trị hoặc cấu trúc được phép. Ví dụ:

- `pageSize` là số nguyên trong khoảng 1–100.
- `sortOrder` chỉ nhận `asc` hoặc `desc`.
- `countryCode` thuộc danh sách mã quốc gia mà sản phẩm hỗ trợ.
- `email` phải qua bộ phân tích và quy tắc xác thực phù hợp với chức năng; không dựa duy nhất vào một regex quá đơn giản.
- `displayName` có giới hạn độ dài, quy tắc ký tự và xử lý Unicode phù hợp với sản phẩm.
- `amount` phải là số hữu hạn, có độ chính xác và giới hạn phù hợp; kiểm tra cả quy tắc nghiệp vụ như số dư hoặc hạn mức.

Ví dụ kiểm tra một tham số phân trang trong TypeScript:

~~~ts
function parsePageSize(value: unknown): number {
  if (typeof value !== 'number' || !Number.isInteger(value)) {
    throw new Error('pageSize must be an integer');
  }
  if (value < 1 || value > 100) {
    throw new Error('pageSize is out of range');
  }
  return value;
}
~~~

Đây là ví dụ về hợp đồng kiểu và miền giá trị, không phải bộ lọc chống injection tổng quát. Đừng cố loại bỏ mọi ký tự như dấu nháy, dấu gạch chéo hoặc dấu ngoặc khỏi mọi đầu vào. Những ký tự đó có thể hợp lệ trong tên, nội dung, địa chỉ hoặc dữ liệu quốc tế. Quy tắc phải dựa trên ngữ nghĩa của trường.

Validation phía trình duyệt giúp người dùng nhận lỗi sớm, nhưng không tạo ranh giới tin cậy. Máy khách có thể bị sửa đổi hoặc bỏ qua. Máy chủ phải xác thực lại mọi dữ liệu có ảnh hưởng đến trạng thái, quyền truy cập hoặc tài nguyên.

Validation cũng không phải cơ chế phân quyền. Một `accountId` có định dạng UUID hợp lệ vẫn có thể thuộc về người khác. Sau khi xác nhận định dạng, ứng dụng vẫn phải kiểm tra người gọi có quyền thực hiện thao tác trên đúng tài khoản đó hay không.

Với dữ liệu động dùng để chọn tên cột, tên bảng, toán tử hoặc thứ tự sắp xếp, tham số SQL thường không thể thay thế định danh SQL. Hãy ánh xạ giá trị đầu vào qua allowlist định danh cố định:

~~~ts
const sortColumns = new Map([
  ['created', 'created_at'],
  ['name', 'display_name'],
]);

if (typeof input.sortBy !== 'string') throw new Error('Unsupported sort field');
const column = sortColumns.get(input.sortBy);
if (!column) throw new Error('Unsupported sort field');

if (input.direction !== 'asc' && input.direction !== 'desc') {
  throw new Error('Unsupported sort direction');
}
const direction = input.direction === 'desc' ? 'DESC' : 'ASC';
const sql = `SELECT id, display_name FROM users ORDER BY ${column} ${direction}`;
~~~

Trong ví dụ, tên cột và hướng sắp xếp đến từ hai tập giá trị cố định đã được kiểm tra. Các giá trị dữ liệu thông thường trong điều kiện truy vấn vẫn phải truyền qua placeholder hoặc prepared statement. Không ghép chuỗi đầu vào tùy ý vào câu SQL.

## 4. Canonicalization: thống nhất cách diễn giải

Một giá trị có thể có nhiều cách biểu diễn. Nếu bộ kiểm tra và thành phần sử dụng diễn giải khác nhau, kẻ tấn công có thể vượt qua kiểm soát ở lớp trước rồi khai thác lớp sau. Canonicalization chuyển dữ liệu sang một biểu diễn chuẩn trước khi so sánh hoặc áp dụng chính sách.

Ví dụ thường gặp:

- Đường dẫn có `.` hoặc `..`, dấu phân cách khác nhau, ký tự percent-encoded hoặc dấu phân cách Unicode tương tự.
- URL có phần trăm mã hóa, hostname viết hoa/thường, hoặc dạng biểu diễn địa chỉ IP khác nhau.
- Văn bản Unicode có thể dùng chuỗi ký tự dựng sẵn hoặc ký tự tổ hợp để hiển thị tương tự nhau.
- Giá trị có thể bị giải mã nhiều lần ở proxy, framework và mã nghiệp vụ.

Quy trình an toàn là xác định rõ lớp nào chịu trách nhiệm giải mã theo giao thức, chuẩn hóa một lần theo quy tắc của miền dữ liệu, rồi validation và dùng cùng biểu diễn chuẩn ở các bước tiếp theo. Tránh giải mã lặp lại ở nhiều lớp. Nếu một tầng kiểm tra `%2e%2e` còn tầng khác tiếp tục giải mã thành `..`, kiểm tra ban đầu không còn phản ánh giá trị được sử dụng.

Với Unicode, chọn chuẩn hóa phù hợp như NFC khi yêu cầu nghiệp vụ cần so sánh các dạng tương đương. Không tự ý xóa dấu hoặc chuyển mọi chuỗi sang ASCII; điều đó có thể làm thay đổi ý nghĩa tên và dữ liệu đa ngôn ngữ. Quy tắc chuẩn hóa phải nhất quán với cách lưu, tìm kiếm và so sánh.

Với đường dẫn tệp, không chỉ kiểm tra chuỗi có chứa `..` hay không. Hãy chuẩn hóa đường dẫn bằng API của hệ điều hành, giải quyết đường dẫn thực tế, rồi xác minh nó vẫn nằm bên trong thư mục gốc được phép. Dùng API thao tác tệp an toàn và tránh ghép đường dẫn từ chuỗi tùy ý. Cũng cần cân nhắc symbolic link và thay đổi đường dẫn giữa lúc kiểm tra và lúc mở tệp.

Canonicalization không chứng minh dữ liệu hợp lệ. Nó chỉ làm cho các bước kiểm tra và sử dụng nhìn thấy cùng một biểu diễn. Sau khi chuẩn hóa, ứng dụng vẫn phải kiểm tra kiểu, giới hạn, quyền và quy tắc nghiệp vụ.

## 5. Sanitization: giữ nội dung có chủ đích theo chính sách

Sanitization là biến đổi nội dung để loại bỏ hoặc vô hiệu hóa cấu trúc không được phép trong một định dạng cụ thể. Nó hữu ích khi sản phẩm chủ động cho phép người dùng gửi nội dung có định dạng, chẳng hạn bài viết có liên kết, danh sách hoặc nhấn mạnh.

Nếu cần chấp nhận HTML do người dùng cung cấp, hãy dùng thư viện sanitizer HTML được duy trì, dựa trên parser HTML và chính sách allowlist. Chính sách cần quy định rõ:

- Thẻ nào được phép, ví dụ `p`, `strong`, `em`, `ul`, `li`.
- Thuộc tính nào được phép trên từng thẻ; tránh thuộc tính sự kiện như `onerror` hoặc `onclick`.
- URL nào được phép trong `href` hoặc `src`; kiểm tra scheme và chính sách hostname khi cần.
- Có cho phép ảnh, nhúng nội dung, CSS hoặc SVG hay không; mỗi loại làm tăng đáng kể bề mặt tấn công.
- Cách xử lý nội dung sai cấu trúc, ký tự điều khiển và các trường hợp parser sửa lại cây HTML.

Không dùng regex đơn giản để xóa thẻ hoặc chuỗi đáng ngờ. HTML có quy tắc phân tích cú pháp phức tạp; một mẫu lọc văn bản không thể mô phỏng đầy đủ cách trình duyệt diễn giải markup.

Sanitization phải gắn với định dạng và chính sách cụ thể. HTML đã được sanitizer có thể được dùng như HTML fragment tại vị trí được thiết kế cho nội dung HTML, nhưng không vì thế mà an toàn khi đặt vào thuộc tính HTML, JavaScript, URL hoặc shell. Khi chính sách sanitizer thay đổi, cân nhắc xử lý lại nội dung đã lưu và kiểm tra tương thích.

Nếu chức năng chỉ cần văn bản thuần, không nhận HTML chủ động. Lưu văn bản và hiển thị bằng API đặt text; đó thường là lựa chọn đơn giản và ít rủi ro hơn.

## 6. Output encoding: bảo vệ đúng ngữ cảnh tại điểm sử dụng

Output encoding biến đổi ký tự đặc biệt để bộ phân tích cú pháp ở đích nhận xem chúng là dữ liệu. Phải chọn encoder theo ngữ cảnh chính xác và thực hiện ngay tại sink, tức điểm dữ liệu được đưa vào đầu ra. Không có một hàm escape dùng chung cho mọi ngữ cảnh.

### HTML text và HTML attribute

Khi đưa dữ liệu vào nội dung văn bản HTML, các ký tự có ý nghĩa markup như `&` và `<` phải được mã hóa theo quy tắc HTML. Khi đưa dữ liệu vào thuộc tính, cần dùng encoder cho thuộc tính có dấu nháy và luôn đặt giá trị trong dấu nháy. Tránh đưa dữ liệu vào thuộc tính sự kiện, thuộc tính `style` hoặc các vị trí có ngữ nghĩa thực thi.

Ví dụ với DOM API:

~~~js
const message = document.querySelector('#message');
message.textContent = userInput;
~~~

`textContent` đặt chuỗi làm văn bản. `innerHTML` yêu cầu trình duyệt phân tích chuỗi thành markup và có thể tạo XSS nếu chuỗi chứa nội dung không an toàn. Chỉ dùng sink HTML khi thật sự cần markup và nội dung đã được xử lý bằng sanitizer phù hợp.

Trong template engine, bật auto-escaping và giữ mặc định đó. Không tắt escape chỉ để làm cho ký tự hiển thị như mong muốn. Nếu một template cho phép đánh dấu giá trị là HTML an toàn, chỉ dùng cho kết quả sanitizer có nguồn gốc và chính sách rõ ràng.

### JavaScript

Tránh ghép dữ liệu không tin cậy trực tiếp vào mã JavaScript nội tuyến, chuỗi script, biểu thức hoặc thuộc tính sự kiện HTML. Cách an toàn thường là đặt dữ liệu trong phần tử DOM bằng API phù hợp hoặc tải dữ liệu từ endpoint JSON rồi xử lý như dữ liệu.

Nếu bắt buộc truyền dữ liệu vào JavaScript, dùng serializer dành cho định dạng đó và cơ chế nhúng an toàn của framework. `JSON.stringify` tạo chuỗi JSON hợp lệ, nhưng tự nó không đảm bảo an toàn khi kết quả được nhúng trực tiếp vào tài liệu HTML bên trong thẻ `script`; bộ phân tích HTML vẫn có quy tắc riêng, chẳng hạn chuỗi kết thúc thẻ script. Ưu tiên endpoint JSON riêng hoặc helper nhúng dữ liệu đã được framework kiểm chứng.

### URL

URL cần hai bước riêng. Trước hết, kiểm tra URL theo chính sách ứng dụng: scheme được phép, hostname hoặc origin được phép, cổng và đường dẫn hợp lệ. Việc encode không ngăn được một URL nguy hiểm như `javascript:` nếu ứng dụng chấp nhận scheme đó. Sau đó, encode từng thành phần như path segment hoặc query parameter bằng API URL chuyên dụng.

Ví dụ tạo query parameter:

~~~js
const target = new URL('/search', window.location.origin);
target.searchParams.set('q', userQuery);
link.href = target.href;
~~~

Đoạn mã trên đặt giá trị vào query parameter thay vì nối chuỗi tùy ý. Nếu người dùng được phép cung cấp URL đích hoàn chỉnh, hãy parse URL và áp dụng allowlist scheme/host trước khi gán vào `href` hoặc chuyển hướng. Không encode toàn bộ URL như thể nó là một thành phần duy nhất.

### JSON

Khi trả JSON từ API, dùng serializer của framework hoặc thư viện JSON chuẩn; không tự nối chuỗi để tạo JSON. Đặt đúng `Content-Type: application/json` và giới hạn trường được trả về theo hợp đồng API. Serializer bảo đảm cấu trúc JSON hợp lệ, nhưng không thay thế việc loại bỏ dữ liệu nhạy cảm hoặc kiểm tra quyền truy cập.

Nếu một chuỗi JSON sau đó được chèn vào HTML, nó đi qua thêm một ngữ cảnh HTML. JSON serialization không tự biến chuỗi thành an toàn cho mọi sink HTML. Hãy giữ ranh giới định dạng rõ ràng và dùng cơ chế nhúng dữ liệu an toàn của framework khi thực sự cần.

### SQL, shell và các ngôn ngữ có cú pháp lệnh

SQL và shell cho thấy vì sao không thể dùng một encoder chung. Với SQL, dùng prepared statement hoặc truy vấn tham số hóa để dữ liệu không thể thay đổi cấu trúc câu lệnh. Không dùng HTML encoding cho SQL. Với tên bảng, cột hoặc toán tử động, dùng allowlist định danh cố định.

Với shell, tránh tạo một chuỗi lệnh từ dữ liệu người dùng. Gọi chương trình bằng API tạo tiến trình với executable và từng đối số riêng, tắt chế độ shell nếu API hỗ trợ, đồng thời allowlist chương trình và kiểm tra đối số theo ngữ nghĩa của lệnh.

~~~js
import { spawn } from 'node:child_process';

// revision phải được kiểm tra theo định dạng commit mà ứng dụng cho phép.
const child = spawn('git', ['show', validatedRevision], { shell: false });
~~~

Tách đối số giúp shell không diễn giải dấu chấm phẩy, pipe hoặc ký tự thay thế như cú pháp lệnh. Tuy nhiên, chương trình được gọi vẫn có thể hiểu một đối số bắt đầu bằng dấu gạch ngang là một tùy chọn. Vì vậy vẫn cần validation theo lệnh cụ thể, allowlist và dấu phân cách tùy chọn như `--` nếu chương trình hỗ trợ.

## 7. Các điểm xuất dữ liệu thường bị bỏ sót

### Log và hệ thống quan sát

Dữ liệu không tin cậy ghi vào log có thể giả mạo dòng log hoặc làm sai cấu trúc bản ghi. Dùng structured logging để trường dữ liệu được serialize riêng, và để thư viện xử lý ký tự điều khiển hoặc xuống dòng. Không nối trực tiếp input vào định dạng log nhiều dòng.

Log cũng là một kênh rò rỉ dữ liệu. Không ghi mật khẩu, token truy cập, cookie phiên, khóa bí mật hoặc toàn bộ payload cá nhân nếu không có nhu cầu và cơ chế bảo vệ rõ ràng. Che hoặc loại bỏ trường nhạy cảm trước khi ghi; giới hạn quyền đọc, thời gian lưu và khả năng xuất log sang hệ thống khác.

### API và thông báo lỗi

Kiểm tra schema của request ở máy chủ, giới hạn kích thước body, kiểu nội dung và số lượng phần tử. Khi trả response, serialize đúng định dạng và chỉ đưa ra các trường caller được phép xem. Không trả nguyên object nội bộ hoặc object ORM một cách tùy tiện vì chúng có thể chứa token, cờ nội bộ, thông tin cá nhân hoặc quan hệ chưa được phép tiết lộ.

Thông báo lỗi cho client nên đủ để xử lý nhưng không tiết lộ stack trace, câu truy vấn, đường dẫn nội bộ, cấu hình, khóa hoặc dữ liệu của người khác. Ghi chi tiết chẩn đoán vào log được bảo vệ, kèm mã tương quan để tra cứu. Khi phản chiếu dữ liệu người dùng trong response HTML, vẫn phải encode theo ngữ cảnh HTML.

Header HTTP cũng là đầu ra có cấu trúc. Không cho dữ liệu không tin cậy tự do tạo tên hoặc giá trị header. Dùng API của framework và từ chối ký tự xuống dòng CR/LF trong giá trị có thể đi vào header để tránh response splitting.

### Tệp tải lên và tải xuống

Tên tệp, phần mở rộng, MIME type và nội dung tệp đều có thể bị giả mạo. Với upload, kết hợp nhiều kiểm tra:

- Allowlist loại tệp mà chức năng thực sự cần; kiểm tra phần mở rộng sau khi chuẩn hóa tên.
- Không tin MIME type do trình duyệt gửi; kiểm tra chữ ký định dạng hoặc parse bằng thư viện phù hợp.
- Giới hạn kích thước, số lượng, thời gian xử lý, kích thước sau giải nén và độ sâu lồng nhau để giảm rủi ro tệp nén bất thường.
- Đổi tên lưu trữ thành định danh do máy chủ sinh; giữ tên gốc như metadata đã được kiểm soát.
- Lưu ngoài web root hoặc trong kho cách ly; không thực thi và không cho phép tải trực tiếp như nội dung chủ động.
- Quét malware hoặc dùng bộ xử lý cách ly khi mức độ rủi ro và loại tệp yêu cầu.
- Kiểm tra quyền sở hữu và quyền truy cập mỗi lần tải xuống; không dựa vào việc người dùng biết URL.

Khi trả tệp, chọn `Content-Type` phù hợp, cân nhắc `Content-Disposition: attachment` cho loại tệp cần tải về, đặt `X-Content-Type-Options: nosniff` và không để tên tệp tạo header tùy ý. Nội dung HTML, SVG hoặc định dạng có thể chứa script cần được xử lý theo chính sách riêng, có thể phục vụ từ origin cách ly.

## 8. Một luồng xử lý mẫu

Giả sử API nhận tên hiển thị và lưu vào cơ sở dữ liệu. Ở máy chủ, kiểm tra kiểu và giới hạn theo hợp đồng, truy vấn bằng tham số, sau đó trả JSON qua serializer:

~~~ts
const input = request.body?.displayName;

if (typeof input !== 'string') {
  return response.status(400).json({ error: 'Invalid displayName' });
}

const displayName = input.normalize('NFC').trim();
if (displayName.length < 1 || displayName.length > 80) {
  return response.status(400).json({ error: 'Invalid displayName' });
}

await database.execute(
  'INSERT INTO profiles (user_id, display_name) VALUES (?, ?)',
  [authenticatedUser.id, displayName]
);

return response.status(201).json({ displayName });
~~~

Đây là khung minh họa; quy tắc ký tự, chuẩn hóa, độ dài và kiểu trả về phải phù hợp với framework, driver và miền nghiệp vụ thực tế. Giá trị đã qua validation vẫn phải được xem là dữ liệu không tin cậy khi đưa vào HTML. Ở giao diện, hiển thị bằng `textContent` hoặc template auto-escaping. Nếu API trả JSON, serializer xử lý cú pháp JSON; nếu cùng giá trị được dùng trong URL, phải kiểm tra URL và encode thành phần URL tương ứng.

Ví dụ cho thấy mỗi lớp có trách nhiệm riêng: chuẩn hóa để có biểu diễn nhất quán, validation để đáp ứng hợp đồng, truy vấn tham số hóa để giữ dữ liệu tách khỏi cú pháp SQL, serializer để tạo JSON và encoding HTML tại giao diện để ngăn dữ liệu trở thành markup.

## 9. Lỗi thiết kế thường gặp

| Cách làm sai | Vì sao không đủ an toàn | Cách xử lý phù hợp |
|---|---|---|
| Chỉ validation rồi đưa chuỗi vào HTML | Chuỗi hợp lệ vẫn có thể chứa markup hoặc ký tự có ý nghĩa trong HTML | Encode HTML tại sink hoặc dùng DOM API đặt text |
| HTML-encode dữ liệu ngay khi nhận | Dữ liệu bị trộn với một ngữ cảnh đầu ra chưa biết; có thể double-encode hoặc làm hỏng tìm kiếm và nghiệp vụ | Lưu dữ liệu theo ngữ nghĩa; encode tại từng sink |
| Dùng một hàm escape cho HTML, JavaScript, URL và SQL | Mỗi parser có cú pháp và quy tắc riêng | Dùng encoder/serializer hoặc API an toàn đúng ngữ cảnh |
| Xóa ký tự nguy hiểm bằng regex | Có thể bỏ sót biến thể cú pháp và làm hỏng dữ liệu hợp lệ | Allowlist theo trường; dùng parser/sanitizer chuyên dụng khi cần |
| Tin MIME type hoặc tên tệp từ client | Metadata có thể giả mạo và nội dung có thể khác phần mở rộng | Kết hợp allowlist, kiểm tra chữ ký, giới hạn và kho lưu trữ an toàn |
| Escape chuỗi lệnh shell rồi ghép thành command | Quy tắc quoting phụ thuộc shell và có thể phát sinh lỗi ở lớp khác | Gọi executable với danh sách đối số riêng, `shell: false`, allowlist và validation |
| Serialize JSON rồi nhúng thẳng vào HTML script | JSON hợp lệ chưa chắc an toàn trong bộ phân tích HTML | Dùng endpoint JSON hoặc helper nhúng an toàn của framework |
| Ghi toàn bộ request và token vào log | Log trở thành nơi lưu bí mật và dữ liệu cá nhân | Structured logging, redaction, giới hạn quyền và thời gian lưu |

## 10. Checklist thiết kế và rà soát

- [ ] Xác định nguồn dữ liệu, ranh giới tin cậy và mọi sink mà dữ liệu có thể đi tới.
- [ ] Parse theo đúng giao thức, giới hạn kích thước và tránh giải mã lặp.
- [ ] Canonicalize trước khi validation, so sánh, phân quyền hoặc kiểm tra đường dẫn khi miền dữ liệu yêu cầu.
- [ ] Validation phía máy chủ theo kiểu, cấu trúc, allowlist, miền giá trị và quy tắc nghiệp vụ.
- [ ] Kiểm tra quyền truy cập độc lập với validation định dạng.
- [ ] Dùng prepared statement cho giá trị SQL và API tạo tiến trình an toàn cho lệnh hệ điều hành.
- [ ] Chỉ sanitize khi cần giữ nội dung chủ động; dùng thư viện parser-based với chính sách allowlist.
- [ ] Encode tại điểm xuất theo đúng ngữ cảnh HTML text, attribute, JavaScript, URL hoặc JSON.
- [ ] Serialize API bằng thư viện chuẩn; giới hạn trường trả về và loại bỏ dữ liệu nhạy cảm.
- [ ] Bảo vệ log khỏi ký tự điều khiển, giả mạo bản ghi và rò rỉ bí mật.
- [ ] Xử lý upload bằng kiểm tra nhiều lớp, lưu trữ cách ly và kiểm soát quyền tải xuống.
- [ ] Kiểm thử dữ liệu có ký tự đặc biệt, Unicode tương đương, percent-encoding, double-decoding, payload XSS, đường dẫn thoát thư mục và đối số bắt đầu bằng dấu gạch ngang.

Khi rà soát một luồng dữ liệu, hãy hỏi lần lượt: dữ liệu được diễn giải thành giá trị nào, nó có hợp lệ cho nghiệp vụ không, thao tác tiếp theo có tách dữ liệu khỏi cú pháp lệnh không, và sink cuối cùng sẽ diễn giải nó theo ngữ cảnh nào. Trả lời được bốn câu hỏi này giúp đặt đúng kiểm soát tại đúng ranh giới, thay vì kỳ vọng một bộ lọc đầu vào có thể bảo vệ mọi cách sử dụng về sau.
