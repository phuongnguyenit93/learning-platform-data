# Kiểm tra sau canonicalization nhưng encode theo context cuối

Dữ liệu không tin cậy có thể có nhiều cách biểu diễn cho cùng một ý nghĩa. Một đường dẫn có thể chứa dấu phân cách được percent-encode; một chuỗi Unicode có thể dùng các dạng tổ hợp ký tự khác nhau; một URL có thể chứa query, fragment và scheme; một tên tệp có thể chứa dấu chấm hoặc dấu phân cách được mã hóa. Nếu ứng dụng kiểm tra một biểu diễn rồi sử dụng một biểu diễn khác sau khi giải mã hoặc chuẩn hóa, kiểm tra có thể bị vượt qua.

Nguyên tắc an toàn là **chuẩn hóa về dạng mà ứng dụng sẽ thực sự sử dụng, kiểm tra chính dạng chuẩn đó, sau đó mã hóa dữ liệu theo ngữ cảnh cuối cùng tại điểm xuất**. Canonicalization giúp các tầng hiểu nhất quán một giá trị; validation quyết định giá trị có được phép theo chính sách; output encoding giữ dữ liệu ở vai trò dữ liệu khi bộ phân tích đích tiếp nhận. Ba việc này có mục đích khác nhau và không thay thế nhau.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Canonicalization** và tập trung vào thứ tự xử lý dữ liệu không tin cậy từ đầu vào đến điểm xuất. Nội dung giúp giảm nguy cơ path traversal, injection, XSS, bypass validation do giải mã không nhất quán và lỗi khi tái sử dụng một giá trị ở nhiều ngữ cảnh HTML, JavaScript, URL, JSON, shell hoặc log.

## 1. Ba thao tác, ba câu hỏi khác nhau

| Thao tác | Câu hỏi | Mục đích | Ví dụ |
|---|---|---|---|
| Canonicalization (chuẩn hóa) | Các biểu diễn này có cùng ý nghĩa không? | Chuyển giá trị về một dạng chuẩn theo quy tắc được định nghĩa. | Giải mã một thành phần URL đúng một lần, chuẩn hóa Unicode, phân giải đường dẫn. |
| Input validation (kiểm tra đầu vào) | Giá trị chuẩn có được phép trong nghiệp vụ không? | Chấp nhận hoặc từ chối theo kiểu, miền, cấu trúc, allowlist và chính sách. | Chỉ chấp nhận tên tệp trong thư mục được phép; chỉ cho phép scheme HTTPS. |
| Output encoding (mã hóa đầu ra) | Làm sao để bộ phân tích cuối xem giá trị là dữ liệu? | Mã hóa ký tự theo cú pháp của sink ngay trước khi xuất. | HTML-encode văn bản; encode query parameter; dùng JSON serializer. |

Ví dụ, chuỗi %2e%2e%2f có thể biểu diễn ../private sau percent-decoding. Nếu validation chỉ tìm ../ trong chuỗi thô, giá trị có thể vượt qua. Canonicalization giải mã thành dạng ứng dụng sẽ sử dụng; validation kiểm tra đường dẫn sau chuẩn hóa có nằm trong vùng cho phép không. Khi tên hoặc đường dẫn được hiển thị trên trang HTML, ứng dụng vẫn phải encode theo ngữ cảnh HTML.

Tương tự, chuỗi có dạng một thẻ script có thể hợp lệ như tên hiển thị hoặc ghi chú. Validation nghiệp vụ có thể cho phép chuỗi đó nếu độ dài và nội dung phù hợp. Khi hiển thị trong HTML text node, phải dùng textContent hoặc encoder HTML phù hợp để nó được hiển thị như văn bản. Không cần xóa chuỗi chỉ vì nó chứa ký tự đặc biệt nếu nghiệp vụ cho phép; việc giữ ranh giới dữ liệu và mã thuộc về output handling.

## 2. Thứ tự xử lý an toàn

Một luồng xử lý điển hình:

~~~mermaid
flowchart TD
    A["Dữ liệu thô từ nguồn không tin cậy"] --> B["Giới hạn byte và parse giao thức"]
    B --> C["Canonicalization theo quy tắc đã định"]
    C --> D{"Biểu diễn chuẩn hợp lệ?"}
    D -- "Không" --> R["Từ chối"]
    D -- "Có" --> E["Validation kiểu, miền và chính sách"]
    E --> F{"Được phép?"}
    F -- "Không" --> R
    F -- "Có" --> G["Xử lý nghiệp vụ với giá trị chuẩn"]
    G --> H{"Chọn sink cuối"}
    H --> I["Encoder / API an toàn đúng context"]
    I --> J["HTML, URL, JSON, shell, log..."]
~~~

Thứ tự cần được hiểu chính xác:

1. **Giới hạn và parse đầu vào:** giới hạn kích thước, chọn parser đúng định dạng và từ chối cú pháp không hợp lệ. Đây là kiểm tra cấu trúc cần thiết trước khi có giá trị để chuẩn hóa.
2. **Canonicalize:** áp dụng đúng quy tắc giải mã, Unicode, đường dẫn, hostname, đơn vị hoặc biểu diễn mà ứng dụng sẽ dùng. Không tự ý chuẩn hóa mọi loại dữ liệu theo một cách chung.
3. **Validate sau canonicalization:** kiểm tra giá trị chuẩn theo allowlist, miền giá trị, quyền và chính sách nghiệp vụ. Kiểm tra các đặc tính bảo mật trên đúng dạng mà tầng sử dụng sẽ nhìn thấy.
4. **Xử lý và lưu dữ liệu chuẩn:** giữ giá trị nghiệp vụ ở dạng chuẩn đã xác định, không lưu sẵn HTML-encoded hoặc URL-encoded để tái sử dụng cho mọi nơi.
5. **Encode ở điểm xuất:** xác định sink thực tế rồi dùng API hoặc encoder dành riêng cho context đó. Nếu cùng dữ liệu đi đến nhiều sink, mỗi lần xuất cần cách xử lý riêng.

Không phải mọi validation đều phải đợi đến sau canonicalization. Ví dụ, cần giới hạn byte và từ chối JSON sai cú pháp trước khi parse; có thể kiểm tra kiểu trường hoặc giới hạn số phần tử ở bước parse/schema. Quy tắc quan trọng là những kiểm tra phụ thuộc ý nghĩa của giá trị phải áp dụng trên biểu diễn chuẩn, sau các bước giải mã hoặc biến đổi có ảnh hưởng đến ý nghĩa đó.

## 3. Canonicalization phải nhất quán và có giới hạn

### 3.1. Xác định chính xác dạng chuẩn

Mỗi loại dữ liệu cần một quy tắc canonicalization riêng. Ví dụ:

- **URL:** parse thành các thành phần scheme, host, port, path, query và fragment; encode hoặc decode đúng thành phần theo chuẩn URL.
- **Unicode:** chọn dạng chuẩn hóa phù hợp, chẳng hạn NFC cho trường định danh nếu nghiệp vụ yêu cầu so sánh tương đương Unicode.
- **Đường dẫn:** chuẩn hóa dấu phân cách, phân giải . và .., xác định đường dẫn tuyệt đối theo thư mục gốc dự kiến.
- **Tên đăng nhập hoặc khóa nghiệp vụ:** quy định rõ có phân biệt hoa thường, khoảng trắng, dấu Unicode hoặc ký tự tương đương không.
- **Số và thời gian:** parse theo định dạng invariant, đơn vị và timezone đã công bố; không suy đoán locale.

Không áp dụng một phép biến đổi chung như lowercase, trim, URL-decode hoặc Unicode normalization cho mọi trường. Một số dữ liệu phân biệt hoa thường; một số định danh có thể xem hai dạng Unicode là tương đương; một số giá trị phải giữ nguyên byte vì được ký số hoặc dùng làm checksum. Canonicalization phải dựa trên semantics của trường và hợp đồng giao tiếp.

### 3.2. Tránh giải mã nhiều lần

Giải mã lặp lại là nguyên nhân phổ biến của validation bypass. Ví dụ:

1. Dữ liệu thô chứa %252e%252e%252f.
2. Tầng đầu giải mã thành %2e%2e%2f.
3. Tầng sau giải mã lần nữa thành ../.
4. Tầng kiểm tra và tầng sử dụng nhìn thấy hai giá trị khác nhau.

Ứng dụng nên quy định một tầng chịu trách nhiệm decode mỗi lớp encoding, ghi rõ giá trị đã decode, và không decode lại ở tầng sau. Nếu giao thức có nhiều lớp mã hóa hợp lệ, xử lý theo cấu trúc giao thức và từ chối dạng không đúng hợp đồng. Không cố giải mã lặp đến khi chuỗi không còn thay đổi.

### 3.3. Kiểm tra sau mọi biến đổi có ảnh hưởng đến ý nghĩa

Nếu ứng dụng tiếp tục biến đổi dữ liệu sau lần validation đầu tiên, cần kiểm tra lại các thuộc tính bị ảnh hưởng. Ví dụ, nếu URL được decode, resolve relative path hoặc chuyển hostname về dạng chuẩn sau khi kiểm tra, phải đánh giá lại chính sách trên kết quả cuối. Tốt nhất là thực hiện canonicalization trước validation nghiệp vụ và dùng cùng một giá trị chuẩn cho thao tác tiếp theo.

### 3.4. Không dùng encoder để canonicalize

URL encoding, HTML encoding và JavaScript escaping không phải canonicalization. Chúng thay đổi cách biểu diễn để bảo vệ một ngữ cảnh đầu ra. Nếu dùng HTML encoding để “làm sạch” dữ liệu trước khi lưu, ứng dụng sẽ lưu một biểu diễn phụ thuộc sink và dễ gặp double encoding hoặc dữ liệu hiển thị sai. Tương tự, URL-encode toàn bộ đường dẫn trước khi kiểm tra có thể che khuất các dấu phân cách mà chính sách cần đánh giá.

## 4. Validate trên giá trị chuẩn

Sau canonicalization, validation phải trả lời các câu hỏi cụ thể:

- Giá trị có đúng kiểu và định dạng mà use case chấp nhận không?
- Giá trị có nằm trong miền cho phép, bao gồm độ dài và giới hạn tài nguyên không?
- Giá trị có thuộc allowlist scheme, host, tên trường, loại tệp hoặc enum không?
- Đường dẫn hoặc identifier có nằm trong phạm vi tài nguyên mà actor được phép truy cập không?
- Giá trị có phù hợp quy tắc nghiệp vụ và trạng thái hiện tại không?
- Việc chuẩn hóa có làm hai định danh khác nhau trở thành một hoặc gây nhập nhằng không?

Validation không chỉ là tìm ký tự nguy hiểm. Một URL không chứa ký tự đặc biệt vẫn có thể dùng scheme không được phép; một đường dẫn không chứa chuỗi ../ vẫn có thể thoát khỏi thư mục gốc qua symlink; một chuỗi được HTML-encode vẫn có thể là URL chuyển hướng không an toàn. Hãy kiểm tra semantics, quyền và miền giá trị.

### 4.1. Ví dụ: kiểm tra URL sau parse

Không nên kiểm tra URL bằng so sánh chuỗi sơ sài. Dùng URL parser để tách thành phần, rồi allowlist scheme và host:

~~~js
function validateExternalLink(rawValue) {
  const url = new URL(rawValue);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:") {
    throw new Error("Chỉ cho phép HTTPS");
  }
  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Host không được phép");
  }
  if (url.username !== "" || url.password !== "") {
    throw new Error("Không cho phép thông tin đăng nhập trong URL");
  }

  return url;
}
~~~

Ví dụ giả định chỉ chấp nhận URL tuyệt đối từ một allowlist host cố định. Nếu nghiệp vụ cho phép URL tương đối, phải quy định base URL và origin đích trước khi kiểm tra. Cần cân nhắc port, IDN, dấu chấm cuối hostname và các quy tắc host mà URL parser áp dụng. Không dùng startsWith("https://trusted.example"), vì chuỗi như https://trusted.example.attacker.invalid có thể vượt qua kiểm tra sai.

### 4.2. Ví dụ: đường dẫn tệp sau canonicalization

Với tên tệp do người dùng cung cấp, không ghép trực tiếp vào đường dẫn filesystem. Hãy xác định thư mục gốc tin cậy, chuẩn hóa/resolve đường dẫn và xác minh kết quả nằm trong thư mục đó. Ví dụ Node.js minh họa kiểm tra lexical path:

~~~js
import path from "node:path";

function resolveUploadTarget(uploadRoot, suppliedName) {
  if (typeof suppliedName !== "string" || suppliedName.length === 0) {
    throw new Error("Tên tệp không hợp lệ");
  }

  const root = path.resolve(uploadRoot);
  const target = path.resolve(root, suppliedName);
  const relative = path.relative(root, target);

  if (
    relative === "" ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Đường dẫn nằm ngoài vùng lưu trữ");
  }

  return target;
}
~~~

Đây là minh họa kiểm tra đường dẫn sau resolve, không giải quyết mọi rủi ro filesystem. Nếu attacker có thể tạo symlink trong vùng lưu trữ hoặc thay đổi filesystem giữa lúc kiểm tra và mở file, kiểm tra lexical path chưa đủ. Thiết kế an toàn nên dùng tên lưu trữ do server tạo, thư mục không cho người dùng tạo symlink, quyền filesystem tối thiểu và API mở file an toàn; nếu cần bảo đảm theo real path, kiểm tra đường dẫn thực sau khi resolve symlink và tránh TOCTOU giữa check và use.

## 5. Encode theo context cuối cùng

Sau khi giá trị đã được canonicalize và validate, ứng dụng cần xác định nơi dữ liệu sẽ được diễn giải. Encoder phải khớp với sink cuối. Một chuỗi không có “trạng thái đã escape an toàn cho mọi nơi”.

| Context cuối | Cách xử lý | Điều cần nhớ |
|---|---|---|
| HTML text node | Dùng textContent hoặc template auto-escape. | Dữ liệu hiển thị như văn bản. |
| HTML attribute | Dùng template auto-escape hoặc API DOM đặt attribute phù hợp. | Tên attribute cố định; kiểm tra riêng semantics của href, src. |
| JavaScript | Tránh nội suy dữ liệu vào script; truyền qua JSON/API hoặc cơ chế dữ liệu an toàn. | Script inline có thể tạo context lồng HTML và JavaScript. |
| URL query/path component | Dùng URL API và encode từng component. | Encoding không cho biết scheme/host có được phép không. |
| JSON response | Dùng serializer JSON chuẩn. | JSON serialization không phải HTML encoding hoặc authorization. |
| CSS | Tránh ghép dữ liệu vào CSS; đặt thuộc tính qua API và allowlist giá trị. | CSS có cú pháp và URL riêng. |
| SQL | Dùng prepared statement/parameterized query. | Không dùng HTML hoặc URL encoding để chống SQL injection. |
| Shell | Gọi executable cố định với danh sách đối số tách biệt, tắt shell. | Escape chuỗi lệnh không phải giải pháp dùng chung cho mọi shell. |
| Log | Dùng logger có cấu trúc, xử lý ký tự điều khiển và che dữ liệu nhạy cảm. | Log viewer cũng phải encode khi hiển thị HTML. |

### 5.1. HTML text và attribute

Đối với nội dung văn bản, ưu tiên DOM API:

~~~js
const label = document.createElement("span");
label.textContent = canonicalDisplayName;
container.append(label);
~~~

textContent giữ chuỗi ở vai trò văn bản. Tránh ghép dữ liệu không tin cậy vào innerHTML. Nếu dùng template engine, ưu tiên auto-escaping và chỉ xuất HTML thô khi nội dung rich text đã được sanitizer phù hợp xử lý.

Với attribute, tên thuộc tính phải do ứng dụng kiểm soát. Không đưa dữ liệu vào onclick, onerror, style hoặc các event handler inline. Nếu attribute là href hoặc src, cần validate URL theo allowlist trước; HTML attribute encoding chỉ bảo vệ cú pháp attribute, không làm cho một scheme nguy hiểm trở nên an toàn.

### 5.2. JavaScript và JSON nhúng trong HTML

Không nối chuỗi người dùng vào JavaScript inline. Ngữ cảnh script có nhiều lớp phân tích: HTML parser nhận diện phần tử script, sau đó JavaScript parser xử lý nội dung. Một chuỗi có thể làm đóng thẻ script trước khi JavaScript xử lý nó. Ưu tiên lấy dữ liệu qua endpoint JSON rồi gán vào DOM bằng API an toàn.

Nếu phải nhúng dữ liệu vào HTML, dùng cơ chế serialize được thiết kế riêng cho vị trí nhúng đó, có xử lý các ký tự có thể kết thúc hoặc phá vỡ phần tử script. JSON.stringify đơn lẻ không nên được xem là encoder an toàn cho mọi ngữ cảnh HTML. JSON response thông thường nên được serialize bằng framework và gửi với content type chính xác; client vẫn phải xử lý dữ liệu theo context khi hiển thị.

### 5.3. URL trong HTML

Khi một URL nằm trong href, có hai lớp cần xử lý:

1. Parse và validate URL theo chính sách scheme, host, port và đường dẫn.
2. Đưa URL đã được tạo vào attribute HTML bằng API DOM hoặc template auto-escape.

Nếu dữ liệu người dùng được đặt trong query parameter, encode giá trị như một query component bằng URLSearchParams hoặc API URL tương đương. Không encode toàn bộ URL như một chuỗi duy nhất vì dấu phân cách cấu trúc cũng bị biến đổi.

~~~js
const searchUrl = new URL("/search", window.location.origin);
searchUrl.searchParams.set("q", canonicalSearchTerm);

const link = document.createElement("a");
link.href = searchUrl.href;
link.textContent = "Kết quả tìm kiếm";
container.append(link);
~~~

Trong ví dụ, URL được tạo từ origin hiện tại và query parameter được encode riêng. Nếu URL đích đến từ input bên ngoài, vẫn phải áp dụng validation URL trước khi dùng.

## 6. Ngữ cảnh lồng nhau: xử lý từng lớp đúng thứ tự

Một giá trị có thể đi qua nhiều parser. Ví dụ, một URL được đặt trong HTML href phải hợp lệ theo URL policy, đồng thời giá trị attribute phải được HTML-encode. Một JSON document được nhúng trong HTML phải hợp lệ theo JSON và an toàn với context HTML bao quanh.

Nguyên tắc:

- Xác định tất cả lớp cú pháp mà dữ liệu sẽ đi qua.
- Dùng API đúng cho lớp bên trong, chẳng hạn URL builder hoặc JSON serializer.
- Đưa kết quả vào lớp bên ngoài bằng API hoặc encoder đúng context, chẳng hạn DOM API hoặc template auto-escape.
- Không tái sử dụng một chuỗi đã encode cho context khác.

Ví dụ một đường dẫn URL được render trong attribute:

1. Parse URL và kiểm tra scheme/host.
2. Tạo URL bằng URL API; encode query/path component theo quy tắc tương ứng.
3. Gán link.href = url.href hoặc render trong attribute với template auto-escape.

Không HTML-encode URL rồi truyền chuỗi đó vào một hàm URL parser; không URL-encode cả đoạn HTML; không JavaScript-escape rồi cho rằng chuỗi an toàn trong HTML. Thứ tự phụ thuộc vào cấu trúc thực tế, nhưng mỗi lớp phải dùng đúng bộ xử lý của nó.

## 7. Dữ liệu chuẩn nên được lưu ở dạng nào?

Thông thường, nên lưu dữ liệu nghiệp vụ ở dạng canonical đã được parse và validate, không lưu sẵn output-encoded. Ví dụ:

- Lưu tên hiển thị dưới dạng chuỗi Unicode chuẩn theo chính sách trường.
- Lưu URL theo dạng đã parse/chuẩn hóa nếu nghiệp vụ cần một URL chuẩn, kèm chính sách đích đến.
- Lưu số tiền theo decimal hoặc minor units với currency rõ ràng.
- Lưu nội dung rich text theo mô hình đã sanitizer và có version/chính sách sanitizer nếu cần.

Khi dữ liệu được đọc để hiển thị, encode theo context tại điểm xuất. Cùng một tên có thể xuất hiện trong HTML text, JSON API, email HTML và log; mỗi sink cần cách xử lý riêng. Lưu HTML-encoded một lần rồi dùng ở mọi nơi có thể gây double encoding trong một sink và XSS trong sink khác.

Một ngoại lệ có thể là hệ thống cần lưu cả bản gốc để phục vụ audit hoặc chữ ký số. Khi đó phải phân biệt rõ raw representation, canonical value và rendered output; giới hạn quyền truy cập bản gốc, ghi rõ mục đích và không dùng raw value cho quyết định bảo mật khi chưa xử lý.

## 8. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Validate trước rồi decode sau | Tầng sử dụng nhìn thấy giá trị khác tầng kiểm tra. | Canonicalize trước các kiểm tra ý nghĩa; không decode lần hai. |
| Decode lặp đến khi chuỗi ổn định | Kẻ tấn công có thể giấu dấu phân cách qua nhiều lớp encoding. | Quy định số lớp decode và parser chịu trách nhiệm; từ chối biểu diễn sai hợp đồng. |
| Dùng HTML encoding như sanitizer chung | Chỉ phù hợp một số vị trí HTML; không xử lý URL, JavaScript, shell hoặc nghiệp vụ. | Dùng sanitizer cho nội dung HTML có cấu trúc; encoder riêng theo sink. |
| Lưu dữ liệu đã HTML-encode | Gây double encoding và không phù hợp các context khác. | Lưu canonical business value; encode tại điểm xuất. |
| URL-encode cả URL | Làm thay đổi dấu phân cách và cấu trúc URL. | Encode từng component bằng URL API. |
| Chỉ kiểm tra HTTPS bằng prefix string | Có thể bỏ sót hostname, port hoặc URL nhập nhằng. | Parse URL và allowlist thành phần cần thiết. |
| Chỉ kiểm tra đường dẫn bằng cách tìm ../ | Bỏ sót encoding, dấu phân cách khác hoặc symlink. | Resolve đường dẫn và xác minh containment bằng filesystem policy. |
| Tin dữ liệu đã validate là an toàn cho mọi sink | Validation không bảo vệ cú pháp của context đầu ra. | Encode theo context cuối cùng mỗi lần xuất. |
| Dùng một hàm escape dùng chung cho mọi nơi | Quy tắc của các parser khác nhau. | Chọn API chuyên dụng cho HTML, URL, JSON, SQL, shell và log. |

## 9. Kiểm thử canonicalization và output encoding

Kiểm thử phải xác minh cả giá trị chuẩn được dùng trong nghiệp vụ và cách sink cuối diễn giải nó. Một test chỉ kiểm tra hàm validate trả true chưa đủ.

| Khu vực | Dữ liệu kiểm thử | Kết quả mong đợi |
|---|---|---|
| Percent encoding | Dấu phân cách được encode một lần và hai lần. | Chỉ decode theo hợp đồng; không có tầng decode lại ngoài dự kiến. |
| Unicode | Ký tự có dạng composed/decomposed, ký tự tương tự và khoảng trắng đặc biệt. | So sánh theo chính sách chuẩn hóa; không gộp định danh trái phép. |
| Path | . / .., dấu phân cách encode, đường dẫn tuyệt đối, symlink. | Đường dẫn cuối nằm trong vùng được phép; không có TOCTOU theo thiết kế. |
| URL | Scheme lạ, host gần giống, userinfo, port và redirect. | URL bị từ chối nếu không thuộc allowlist. |
| HTML | Dấu nháy, <, >, &, chuỗi giống markup hoặc event handler. | Hiển thị như dữ liệu; không tạo node hay attribute thực thi. |
| JavaScript | Dấu nháy, newline và chuỗi có thể đóng thẻ script. | Dữ liệu không thay đổi cấu trúc script/document. |
| JSON | Backslash, dấu nháy, ký tự điều khiển và Unicode. | Serializer tạo JSON hợp lệ; client nhận đúng giá trị. |
| Nhiều sink | Cùng một giá trị hiển thị trong HTML, JSON, URL và log. | Mỗi sink dùng xử lý riêng; không double encode hoặc injection. |
| Round trip | Canonicalize, lưu, đọc và render lại. | Giá trị nghiệp vụ không bị biến đổi ngoài chính sách; output vẫn an toàn. |

Nên kiểm thử tích hợp trên framework/template engine và parser thực tế. Với URL và filesystem, kiểm tra hành vi của runtime, reverse proxy, operating system và storage layer được triển khai. Khi nâng cấp thư viện parser, sanitizer hoặc encoder, chạy lại các ca hồi quy liên quan.

## 10. Checklist review

1. Đã xác định định dạng thô, parser và giới hạn byte trước khi canonicalization chưa?
2. Quy tắc canonicalization có cụ thể cho từng loại trường và nhất quán giữa các tầng không?
3. Có giải mã lặp hoặc một tầng kiểm tra raw value trong khi tầng khác sử dụng decoded value không?
4. Validation về ý nghĩa có chạy trên giá trị chuẩn mà ứng dụng thực sự dùng không?
5. URL, path, Unicode, số và thời gian có allowlist/miền giá trị phù hợp không?
6. Dữ liệu nghiệp vụ có được giữ ở dạng canonical thay vì output-encoded không?
7. Đã xác định sink cuối cùng và tất cả lớp context lồng nhau chưa?
8. Encoder hoặc API có đúng cho HTML text, attribute, JavaScript, URL, JSON, CSS, SQL, shell và log không?
9. Có dùng DOM API, template auto-escape, URL builder, JSON serializer, parameterized query hoặc argument array phù hợp không?
10. Kiểm thử có xác minh cả canonical value, validation result, output rendering và các tầng trung gian không?

Hãy chuẩn hóa theo đúng semantics trước khi kiểm tra, dùng cùng giá trị chuẩn cho các quyết định nghiệp vụ, rồi mã hóa sát điểm xuất theo context thực tế. Cách phân chia này ngăn một tầng kiểm tra một biểu diễn trong khi tầng khác sử dụng biểu diễn khác, đồng thời giữ dữ liệu ở dạng có thể tái sử dụng an toàn mà không phụ thuộc vào nơi nó sẽ được hiển thị hoặc thực thi.
