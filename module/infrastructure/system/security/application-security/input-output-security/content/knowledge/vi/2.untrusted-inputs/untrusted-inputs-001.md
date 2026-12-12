# Query parameter, path parameter và fragment

Một URL có thể mang dữ liệu do người dùng hoặc hệ thống bên ngoài kiểm soát. Dữ liệu đó thường xuất hiện trong query parameter, path parameter hoặc fragment. Cả ba đều có thể bị sửa trực tiếp trên thanh địa chỉ, trong liên kết được chia sẻ, bằng công cụ phát triển của trình duyệt hoặc qua một HTTP client tự viết. Vì vậy, ứng dụng phải xem chúng là dữ liệu không tin cậy cho đến khi đã phân tích, kiểm tra và áp dụng quyền phù hợp.

Mục tiêu của bài học là nhận diện đúng nơi dữ liệu xuất hiện, hiểu thành phần nào nhận được dữ liệu đó, và chọn cách xử lý an toàn trước khi dùng nó để truy vấn tài nguyên, điều hướng, hiển thị lên giao diện hoặc gọi hệ thống khác.

## 1. Phân biệt ba thành phần trong URL

Xét URL sau:

~~~text
https://shop.example/orders/ORD-2026-004?tab=history&page=2#event-17
~~~

| Thành phần | Vị trí | Ví dụ | Ý nghĩa thường gặp |
|---|---|---|---|
| Path | Sau tên máy chủ và trước dấu ? hoặc # | /orders/ORD-2026-004 | Xác định tuyến hoặc tài nguyên cần truy cập |
| Path parameter | Một đoạn động nằm trong path theo quy ước của tuyến | ORD-2026-004 trong /orders/{orderId} | Chỉ ra mã đơn hàng, mã người dùng hoặc định danh tài nguyên |
| Query parameter | Phần sau ?, gồm các cặp tên và giá trị | tab=history&page=2 | Truyền bộ lọc, phân trang, cách sắp xếp hoặc tùy chọn truy vấn |
| Fragment | Phần sau # | event-17 | Chỉ vị trí trong tài liệu hoặc trạng thái định tuyến phía trình duyệt |

Path parameter là cách gọi phổ biến trong thiết kế route của ứng dụng. Nó không phải một vùng riêng trong cú pháp URL: giá trị vẫn nằm trong path. Ví dụ, route **/orders/{orderId}** có thể ánh xạ đoạn **ORD-2026-004** vào biến **orderId**.

Khi trình duyệt gửi yêu cầu HTTP cho URL trên, request target thường là:

~~~http
GET /orders/ORD-2026-004?tab=history&page=2 HTTP/1.1
Host: shop.example
~~~

Fragment **#event-17** không được gửi trong HTTP request. Trình duyệt giữ fragment để xử lý ở phía client, chẳng hạn cuộn đến phần tử có id tương ứng hoặc cung cấp trạng thái cho bộ định tuyến của ứng dụng đơn trang (SPA). JavaScript trong trang vẫn có thể đọc fragment qua **window.location.hash**.

Khác biệt này quan trọng khi thiết kế bảo mật: backend có thể kiểm tra path và query ngay khi nhận request, còn fragment thường được xử lý bởi mã chạy trong trình duyệt. Nếu SPA lấy fragment rồi gửi giá trị đó lên API, dữ liệu ấy trở thành đầu vào không tin cậy của API như mọi dữ liệu khác.

## 2. Quy tắc nền tảng khi xử lý dữ liệu từ URL

Không thành phần nào trong URL chứng minh danh tính, quyền sở hữu hay quyền truy cập. Một người dùng có thể thay mã đơn hàng trong path, thay **userId** trong query hoặc sửa fragment mà không cần quyền đặc biệt.

Áp dụng các nguyên tắc sau tại ranh giới tin cậy:

1. **Phân tích bằng thư viện hoặc framework chuẩn.** Để framework xử lý cấu trúc URL và quy tắc giải mã đã được tài liệu hóa. Tránh tự tách chuỗi bằng **split**, tự giải mã nhiều lần hoặc tự ghép các phần URL.
2. **Kiểm tra ở phía server.** Kiểm tra phía client hữu ích cho trải nghiệm người dùng, nhưng có thể bị bỏ qua hoàn toàn bằng cách gửi request trực tiếp.
3. **Xác định schema cho từng tham số.** Quy định tên, kiểu, độ dài, miền giá trị, số lần xuất hiện và cách xử lý tham số không được hỗ trợ.
4. **Tách kiểm tra hợp lệ khỏi kiểm tra quyền.** Một mã đơn hàng đúng định dạng vẫn có thể thuộc về người khác. Sau khi tìm được tài nguyên, phải kiểm tra người dùng hiện tại có quyền thực hiện hành động trên tài nguyên đó hay không.
5. **Mã hóa tại nơi xuất dữ liệu.** Một giá trị hợp lệ khi nhận vào vẫn có thể gây XSS, lỗi cú pháp hoặc injection nếu được đưa vào HTML, JavaScript, URL, JSON, câu lệnh SQL hay shell không đúng cách.
6. **Giới hạn và ghi log an toàn.** Giới hạn độ dài và số lượng tham số; không ghi token, mã phiên hoặc dữ liệu nhạy cảm vào URL/log. Dữ liệu log cần có cấu trúc, được giới hạn độ dài và xử lý ký tự xuống dòng để tránh giả mạo bản ghi.

Không nên đặt mật khẩu, access token, mã phiên hoặc dữ liệu nhạy cảm trong query, path hay fragment. Query và path có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, proxy, hệ thống giám sát và URL được chia sẻ. Fragment không gửi lên server theo HTTP thông thường, nhưng vẫn có thể xuất hiện trong lịch sử trình duyệt, liên kết được sao chép và dữ liệu mà JavaScript hoặc công cụ phân tích phía client thu thập.

## 3. Query parameter: dữ liệu lọc và tùy chọn truy vấn

Query parameter thường dùng cho tìm kiếm, bộ lọc, phân trang, sắp xếp và tùy chọn hiển thị. Ví dụ:

~~~text
GET /products?category=books&page=2&sort=price
~~~

Ứng dụng có thể dùng các giá trị này để tạo truy vấn cơ sở dữ liệu hoặc thay đổi nội dung trả về. Vì người dùng kiểm soát query string, không được xem giá trị của nó là câu lệnh hay sự thật đã được xác minh.

### Xác định kiểu, miền giá trị và số lần xuất hiện

Mỗi tham số nên có hợp đồng rõ ràng:

- **page:** số nguyên dương trong một giới hạn hợp lý.
- **sort:** chỉ nhận một trong các giá trị như **name**, **price** hoặc **createdAt**.
- **category:** mã danh mục hợp lệ theo quy tắc của ứng dụng.
- **limit:** số nguyên trong khoảng được cho phép, chẳng hạn từ 1 đến 100.

Một tham số đơn trị cần có chính sách rõ ràng khi xuất hiện nhiều lần. Ví dụ:

~~~text
/products?page=2&page=999
~~~

Các thư viện có thể trả về giá trị đầu tiên, giá trị cuối cùng hoặc toàn bộ danh sách. Nếu proxy, bộ lọc bảo mật và ứng dụng hiểu request theo những cách khác nhau, kẻ tấn công có thể lợi dụng sự bất nhất đó. Với tham số được định nghĩa là đơn trị, nên từ chối request có nhiều hơn một giá trị thay vì âm thầm chọn một giá trị.

Ví dụ kiểm tra query trong JavaScript phía server:

~~~javascript
const url = new URL(request.url);
const pageValues = url.searchParams.getAll("page");

if (pageValues.length > 1) {
  throw new BadRequestError("page must appear once");
}

const rawPage = pageValues[0] ?? "1";

// Chỉ chấp nhận chữ số thập phân, không nhận dấu, số mũ hay chuỗi pha trộn.
if (!/^[1-9][0-9]{0,3}$/.test(rawPage)) {
  throw new BadRequestError("invalid page");
}

const page = Number(rawPage);
~~~

Ví dụ này vừa kiểm tra số lần xuất hiện vừa giới hạn định dạng và độ dài trước khi chuyển thành số. Ứng dụng vẫn cần kiểm tra giới hạn nghiệp vụ sau khi parse, chẳng hạn số trang tối đa hoặc số bản ghi mỗi trang.

Không dùng giá trị query để quyết định quyền. Request như **?userId=42**, **?role=admin** hoặc **?price=1** không chứng minh người gửi là người dùng 42, là quản trị viên hay có quyền mua hàng với giá đó. Hãy lấy danh tính từ phiên hoặc access token đã xác thực, lấy giá và quyền từ nguồn dữ liệu đáng tin cậy, rồi kiểm tra quyền trên từng tài nguyên.

### Tránh injection khi dùng query

Không nối chuỗi query parameter vào SQL, câu lệnh shell hoặc biểu thức truy vấn. Dùng prepared statement hoặc API truy vấn có tham số:

~~~javascript
const rows = await db.query(
  "SELECT id, name FROM products WHERE category_id = ? LIMIT ?",
  [categoryId, pageSize]
);
~~~

Tham số hóa giúp dữ liệu được xử lý như giá trị thay vì cú pháp SQL. Với tên cột hoặc chiều sắp xếp không thể truyền như một giá trị bind, hãy ánh xạ đầu vào vào danh sách cố định:

~~~javascript
const sortColumns = {
  name: "name",
  price: "price",
  createdAt: "created_at"
};

const sortColumn = sortColumns[requestedSort] ?? "created_at";
~~~

Nếu query chứa URL đích như **next**, **returnUrl** hoặc **redirect**, hãy kiểm tra đích đến bằng parser URL và chính sách allowlist. Cách an toàn thường là chỉ cho phép đường dẫn tương đối nội bộ hoặc các host được cấu hình trước. Mã hóa URL không làm cho một URL độc hại trở nên đáng tin cậy. Nếu server dùng tham số URL để tải nội dung từ xa, cần thêm kiểm soát SSRF như giới hạn scheme/host/địa chỉ đích và chặn truy cập mạng nội bộ theo kiến trúc triển khai.

## 4. Path parameter: định danh tài nguyên và rủi ro truy cập

Path parameter thường xác định một tài nguyên cụ thể:

~~~text
GET /accounts/ACCT-1042
GET /orders/ORD-2026-004
~~~

Framework có thể ánh xạ các đoạn path vào biến route, ví dụ **accountId** hoặc **orderId**. Hãy kiểm tra định dạng, độ dài và miền giá trị theo quy tắc định danh của ứng dụng. Nếu mã định danh chỉ gồm chữ hoa, chữ số và dấu gạch nối, hãy từ chối ký tự ngoài tập đó thay vì cố sửa đầu vào thành một mã khác.

Sau khi parse định danh, truy vấn tài nguyên bằng API có tham số và kiểm tra quyền trên chính tài nguyên đã tìm được:

~~~javascript
const orderId = routeParams.orderId;

if (!/^[A-Z0-9-]{1,32}$/.test(orderId)) {
  throw new BadRequestError("invalid order id");
}

const order = await orders.findById(orderId);

if (!order || !canViewOrder(currentUser, order)) {
  throw new NotFoundOrForbiddenError();
}
~~~

Cách trả về **404** hay **403** phụ thuộc chính sách sản phẩm và yêu cầu tránh tiết lộ sự tồn tại của tài nguyên. Dù chọn cách nào, ứng dụng vẫn phải thực hiện kiểm tra quyền. Không dựa vào việc mã định danh khó đoán hoặc không xuất hiện trên giao diện.

### Path traversal và giải mã đường dẫn

Rủi ro tăng cao khi path parameter được dùng để chọn tệp hoặc thư mục. Các chuỗi như **../**, dấu phân cách đã mã hóa (**%2f**, **%5c**), ký tự chấm đã mã hóa hoặc dạng mã hóa nhiều lớp có thể làm đường dẫn thoát khỏi thư mục dự kiến. Cách xử lý dấu phân cách và giải mã có thể khác nhau giữa trình duyệt, reverse proxy, web server và framework.

Nếu chức năng cần truy cập tệp:

- Ưu tiên nhận một mã tệp do server cấp, sau đó tra cứu đường dẫn lưu trữ từ cơ sở dữ liệu.
- Nếu buộc phải nhận tên hoặc đường dẫn, chuẩn hóa theo đúng API của hệ điều hành, phân giải đường dẫn tuyệt đối và xác minh kết quả vẫn nằm bên trong thư mục gốc được phép.
- Không tự giải mã URL lần thứ hai sau khi framework đã giải mã route parameter.
- Không dùng kiểm tra chuỗi đơn giản như “không chứa ../” làm biện pháp duy nhất.
- Dùng allowlist cho loại tệp, giới hạn kích thước và kiểm tra nội dung thực tế khi nhận tệp tải lên; phần mở rộng hoặc MIME type do client khai báo không đủ để xác nhận tệp an toàn.

Ví dụ về nguyên tắc containment: sau khi phân giải đường dẫn ứng viên, so sánh đường dẫn chuẩn với thư mục gốc chuẩn bằng API đường dẫn của nền tảng, có xử lý ranh giới thư mục và khác biệt chữ hoa/chữ thường. Không so sánh bằng phép **startsWith** ngây thơ: thư mục **/data/files-evil** có thể bắt đầu bằng chuỗi **/data/files** nhưng không nằm bên trong thư mục đó.

Cần hiểu rõ hành vi chuẩn hóa của hạ tầng định tuyến. Nếu proxy và ứng dụng diễn giải **%2f**, dấu gạch chéo lặp, dấu chấm hoặc chữ hoa/thường khác nhau, chính sách kiểm soát ở lớp trước có thể không khớp với tài nguyên mà lớp sau xử lý. Hãy thống nhất quy tắc chuẩn hóa, chỉ giải mã ở lớp chịu trách nhiệm và kiểm thử các dạng mã hóa tương đương.

## 5. Fragment: dữ liệu chỉ có ở phía trình duyệt

Fragment bắt đầu sau dấu #, ví dụ:

~~~text
https://app.example/help#reset-password
https://app.example/search#q=books
~~~

Trình duyệt không gửi fragment trong HTTP request thông thường. Vì vậy:

- Backend không thể dùng fragment để xác thực người dùng, kiểm tra quyền hoặc quyết định quyền truy cập trực tiếp.
- Bộ định tuyến SPA có thể đọc fragment để chọn màn hình hoặc trạng thái hiển thị.
- Mã JavaScript phải coi fragment là dữ liệu do người dùng kiểm soát. Người dùng có thể tạo liên kết chứa fragment tùy ý rồi gửi cho nạn nhân mở.

Một lỗi phổ biến là đưa fragment trực tiếp vào HTML:

~~~javascript
const message = window.location.hash.slice(1);
document.querySelector("#message").innerHTML = message;
~~~

Nếu fragment chứa markup hoặc mã sự kiện độc hại, cách gán này có thể dẫn đến DOM-based XSS. Khi chỉ cần hiển thị văn bản, dùng sink an toàn:

~~~javascript
const message = window.location.hash.slice(1);
document.querySelector("#message").textContent = message;
~~~

Nếu fragment biểu diễn tham số có cấu trúc, dùng parser phù hợp và kiểm tra schema:

~~~javascript
const hashParams = new URLSearchParams(window.location.hash.slice(1));
const section = hashParams.get("section") ?? "";

const allowedSections = new Set(["overview", "billing", "history"]);
if (allowedSections.has(section)) {
  showSection(section);
}
~~~

Khi cần hiển thị HTML giàu định dạng do người dùng cung cấp, phải dùng thư viện sanitization HTML đã được duy trì, với allowlist phần tử và thuộc tính phù hợp. Không tự viết bộ lọc bằng regex. Sau sanitization, vẫn cần đặt nội dung vào đúng sink và tuân thủ chính sách bảo mật nội dung (CSP) của ứng dụng.

Không đưa token hoặc bí mật vào fragment chỉ vì fragment không được gửi lên server. JavaScript trên trang có thể đọc nó; XSS, tiện ích mở rộng, mã phân tích phía client hoặc mã bên thứ ba có thể làm lộ giá trị. Với luồng OAuth hiện đại, ưu tiên Authorization Code Flow kèm PKCE và lưu thông tin nhạy cảm theo cơ chế phiên an toàn phù hợp, thay vì dựa vào token trong URL.

## 6. Validation, canonicalization, sanitization và output encoding

Bốn thao tác này giải quyết các vấn đề khác nhau và không thay thế lẫn nhau.

| Kỹ thuật | Mục đích | Ví dụ với dữ liệu URL | Giới hạn cần nhớ |
|---|---|---|---|
| Input validation | Xác định dữ liệu có đúng schema và quy tắc nghiệp vụ không | page là số nguyên dương; orderId khớp định dạng mã đơn | Giá trị hợp lệ vẫn có thể không được phép truy cập |
| Canonicalization | Đưa các biểu diễn tương đương về dạng chuẩn trước khi so sánh hoặc áp dụng chính sách | Giải mã/chuẩn hóa path theo đúng một quy tắc; chuẩn hóa đường dẫn tệp trước khi kiểm tra containment | Giải mã lặp có thể tạo ra ký tự nguy hiểm; phải thống nhất thứ tự xử lý |
| Sanitization | Loại bỏ hoặc biến đổi cấu trúc không được phép khi chủ đích chấp nhận nội dung có định dạng | Làm sạch HTML rich text bằng parser và allowlist | Không phải giải pháp chung cho mọi loại đầu vào; regex không phải HTML sanitizer |
| Output encoding | Biểu diễn dữ liệu an toàn theo ngữ cảnh đích | HTML text/attribute encoding; serialize JSON; encode từng URL component | Phải chọn đúng ngữ cảnh; encode URL không thay thế kiểm tra scheme/host |

Một chuỗi có thể hợp lệ theo schema nhưng vẫn nguy hiểm ở nơi sử dụng. Ví dụ, **search=<img ...>** có thể là chuỗi tìm kiếm hợp lệ về mặt kiểu dữ liệu, nhưng sẽ gây rủi ro nếu được ghép thẳng vào HTML. Tương tự, chuỗi đã encode cho URL không tự động an toàn khi đưa vào JavaScript hoặc shell.

Chọn biện pháp theo đích sử dụng:

- **HTML:** dùng template engine có auto-escaping cho văn bản và thuộc tính. Không tắt escaping hoặc chèn raw HTML từ tham số URL.
- **JavaScript:** tránh ghép dữ liệu không tin cậy vào mã JavaScript nội tuyến. Truyền dữ liệu bằng cơ chế JSON an toàn hoặc đọc từ DOM; không dùng **eval** hay **new Function**.
- **URL:** dùng **URL** và **URLSearchParams** để tạo URL, hoặc encode từng path segment bằng API phù hợp. Đồng thời kiểm tra scheme, host và đích đến trước khi điều hướng hoặc tải tài nguyên. **encodeURIComponent** chỉ mã hóa một thành phần, không xác nhận URL đích an toàn.
- **JSON:** dùng serializer JSON của nền tảng thay vì tự nối chuỗi. Khi JSON được nhúng trong HTML hoặc script, phải tuân thủ thêm quy tắc an toàn của ngữ cảnh bao ngoài.
- **SQL và shell:** dùng tham số truy vấn cho SQL. Khi gọi tiến trình, ưu tiên API nhận executable và danh sách đối số riêng; tránh nối đầu vào vào chuỗi lệnh chạy qua shell.
- **Log:** dùng logger có cấu trúc, giới hạn độ dài, xử lý CR/LF và che dữ liệu bí mật. Không ghi toàn bộ URL nếu query có thể chứa thông tin nhạy cảm.

Canonicalization phải diễn ra trước bước kiểm tra mà nó có ảnh hưởng. Ví dụ, kiểm tra chuỗi path trước khi giải mã nhưng lại dùng chuỗi đã giải mã để mở tệp sẽ tạo ra khoảng trống bảo vệ. Ngược lại, không được giải mã lặp tùy tiện: **%252e%252e** có thể trở thành **%2e%2e** sau lần giải mã đầu và **..** sau lần thứ hai. Hãy quy định rõ lớp nào giải mã, dạng chuẩn nào được kiểm tra và dạng nào được chuyển tiếp.

## 7. Quy trình xử lý an toàn

Một luồng xử lý thực tế có thể đi theo thứ tự sau:

1. **Nhận request và phân tích URL** bằng framework chuẩn; áp dụng giới hạn kích thước request và số lượng tham số.
2. **Chuẩn hóa theo một quy tắc thống nhất** ở lớp được chỉ định. Không giải mã lặp và không để proxy với ứng dụng hiểu cùng một giá trị theo hai cách.
3. **Kiểm tra schema**: tham số có được phép không, có đúng số lần xuất hiện, kiểu, độ dài, định dạng và miền giá trị không.
4. **Tra cứu tài nguyên và kiểm tra quyền** bằng danh tính đã xác thực; không coi ID do client gửi là bằng chứng quyền sở hữu.
5. **Dùng API an toàn cho thao tác tiếp theo**: truy vấn có tham số, truy cập tệp có kiểm tra containment, redirect theo allowlist, gọi tiến trình bằng danh sách đối số.
6. **Encode hoặc sanitize tại sink** theo đúng ngữ cảnh HTML, JavaScript, URL, JSON hoặc nội dung rich text.
7. **Ghi log có chọn lọc** để hỗ trợ điều tra mà không lưu bí mật hoặc cho phép dữ liệu đầu vào giả mạo cấu trúc log.

## 8. Tình huống cần kiểm thử

| Tình huống | Điều cần xác minh |
|---|---|
| Query bị lặp: ?page=1&page=2 | Ứng dụng có từ chối tham số đơn trị bị lặp hoặc áp dụng một chính sách nhất quán không |
| Query sai kiểu: ?page=1e9 hoặc ?page=-1 | Parser có từ chối định dạng ngoài schema và giới hạn miền giá trị không |
| Query chứa returnUrl trỏ đến host ngoài | Điều hướng có bị giới hạn theo allowlist không |
| Thay path /orders/A thành /orders/B | Server có kiểm tra quyền trên đơn hàng B không |
| Path chứa %2e%2e, %2f hoặc mã hóa hai lần | Các lớp proxy, server và ứng dụng có chuẩn hóa nhất quán; thao tác tệp có bị giới hạn trong thư mục cho phép không |
| Fragment chứa thẻ HTML hoặc thuộc tính sự kiện | SPA có hiển thị bằng text sink hoặc sanitizer phù hợp không |
| URL có token hoặc dữ liệu cá nhân | Dữ liệu có bị lộ qua lịch sử, log, telemetry hoặc liên kết chia sẻ không |
| Giá trị URL được đưa vào HTML, JSON, SQL hoặc shell | Mỗi sink có dùng cơ chế encoding/tham số hóa đúng ngữ cảnh không |

Khi kiểm thử, hãy gửi request trực tiếp ngoài giao diện trình duyệt để bảo đảm server tự thực thi validation và authorization. Với fragment, kiểm thử trong trình duyệt vì backend không nhận phần này trong request thông thường. Kiểm tra cả đầu vào đã mã hóa, tham số lặp, giá trị quá dài, ký tự Unicode và trường hợp parser của các lớp hạ tầng có thể diễn giải khác nhau.

## 9. Checklist triển khai

- [ ] Mỗi query/path parameter có schema, giới hạn độ dài và chính sách số lần xuất hiện.
- [ ] Server kiểm tra đầu vào; kiểm tra phía client chỉ phục vụ trải nghiệm.
- [ ] Danh tính và quyền được lấy từ ngữ cảnh xác thực, sau đó kiểm tra trên từng tài nguyên.
- [ ] Dữ liệu URL không được nối trực tiếp vào SQL, shell, HTML hoặc JavaScript.
- [ ] Path dùng để truy cập tệp được chuẩn hóa và kiểm tra nằm trong thư mục gốc cho phép.
- [ ] URL redirect hoặc URL tải từ xa được kiểm tra theo allowlist và chính sách mạng.
- [ ] Fragment được coi là đầu vào không tin cậy trong SPA và không được đưa thẳng vào innerHTML.
- [ ] Output được encode theo đúng ngữ cảnh; rich text được sanitize bằng thư viện chuyên dụng.
- [ ] Bí mật không được đặt trong URL; log và telemetry che dữ liệu nhạy cảm.
- [ ] Kiểm thử bao gồm tham số lặp, mã hóa bất thường, path traversal, truy cập chéo tài nguyên và DOM-based XSS.

Query parameter, path parameter và fragment là ba vị trí khác nhau để truyền trạng thái hoặc định danh, nhưng đều có thể mang dữ liệu do người dùng kiểm soát. Phân tích đúng cấu trúc, chuẩn hóa nhất quán, kiểm tra schema và quyền, rồi xử lý tại đúng sink sẽ giảm nguy cơ injection, XSS, path traversal và rò rỉ dữ liệu.
