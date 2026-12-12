# Dữ liệu đi ra được thông dịch trong ngữ cảnh nào

Khi một ứng dụng đưa dữ liệu ra trình duyệt, API, hệ điều hành, tệp hoặc hệ thống ghi log, thành phần nhận sẽ phân tích dữ liệu theo một cú pháp cụ thể. Cùng một chuỗi có thể chỉ là văn bản trong một vị trí nhưng lại trở thành mã HTML, JavaScript, URL hoặc tham số lệnh ở vị trí khác. Vì vậy, an toàn đầu ra phụ thuộc vào **ngữ cảnh tại điểm sử dụng dữ liệu**.

Trong phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, bài học này giải thích cách nhận diện ngữ cảnh đầu ra và chọn biện pháp tương ứng. Mục tiêu là giữ ranh giới giữa dữ liệu và mã lệnh, ngăn injection và XSS, đồng thời tránh làm lộ dữ liệu nhạy cảm qua API, tệp xuất, shell và log.

## 1. Ngữ cảnh đầu ra là gì?

Ngữ cảnh đầu ra là vị trí cú pháp mà dữ liệu được chèn vào và bộ phân tích nào sẽ diễn giải vị trí đó. Ví dụ:

- Trong nội dung một phần tử HTML, trình duyệt phân tích chuỗi theo quy tắc văn bản HTML.
- Trong giá trị thuộc tính HTML, trình duyệt phân tích theo quy tắc thuộc tính; nếu thuộc tính là `href`, giá trị còn được hiểu như một URL.
- Trong một đoạn `<script>`, dữ liệu có thể bị JavaScript phân tích thành biểu thức hoặc câu lệnh.
- Trong tham số truy vấn URL, dữ liệu phải tuân theo quy tắc mã hóa của thành phần URL.
- Trong phản hồi API JSON, dữ liệu phải được tuần tự hóa thành JSON hợp lệ.
- Trong lệnh hệ điều hành, dữ liệu có thể bị shell hoặc chính chương trình được gọi diễn giải thành cú pháp, tùy cách tạo tiến trình.

Do đó, không có một thao tác escape duy nhất an toàn cho mọi nơi. HTML encoding không thay thế JavaScript encoding; URL encoding không xác nhận một URL có giao thức an toàn; JSON serialization không làm cho chuỗi trở nên an toàn nếu sau đó chuỗi được chèn vào HTML hoặc JavaScript theo cách không phù hợp.

Một luồng xử lý thường có dạng:

```mermaid
flowchart LR
    A["Nguồn không tin cậy<br/>request, API, tệp, DB"] --> B["Canonicalization<br/>chuẩn hóa biểu diễn"]
    B --> C["Validation<br/>kiểm tra ý nghĩa và chính sách"]
    C --> D["Xử lý nghiệp vụ<br/>lưu trữ dữ liệu gốc phù hợp"]
    D --> E{"Điểm xuất dữ liệu"}
    E --> H["HTML / DOM"]
    E --> J["JavaScript / JSON"]
    E --> U["URL / CSS"]
    E --> S["Shell / tệp / log"]
    H --> X["Mã hóa hoặc API an toàn theo ngữ cảnh"]
    J --> X
    U --> X
    S --> X
```

Canonicalization và validation thường được thực hiện tại ranh giới tiếp nhận dữ liệu. Output encoding được thực hiện ở sát điểm xuất, sau khi ứng dụng đã biết dữ liệu sẽ đi vào ngữ cảnh nào. Một giá trị được dùng ở nhiều điểm xuất phải được xử lý riêng cho từng điểm.

## 2. Phân biệt bốn biện pháp thường bị nhầm lẫn

| Biện pháp | Câu hỏi cần trả lời | Vai trò | Ví dụ |
|---|---|---|---|
| Canonicalization (chuẩn hóa) | Những biểu diễn khác nhau này có cùng ý nghĩa không? | Chuyển dữ liệu về dạng chuẩn để các bước sau đánh giá nhất quán. | Giải mã URL đúng một lần, chuẩn hóa Unicode, chuẩn hóa đường dẫn. |
| Input validation (kiểm tra đầu vào) | Giá trị này có được phép theo nghiệp vụ không? | Chấp nhận hoặc từ chối dựa trên kiểu, miền giá trị, cấu trúc và chính sách. | ID phải là số nguyên dương; tên tệp chỉ chứa phần mở rộng được hỗ trợ. |
| Sanitization (làm sạch) | Có cần giữ một phần nội dung có cấu trúc nhưng loại bỏ phần nguy hiểm không? | Biến đầu vào có cấu trúc thành một tập con được cho phép. | Cho phép một số thẻ HTML định dạng sau khi xử lý bằng thư viện sanitizer có allowlist. |
| Output encoding (mã hóa đầu ra) | Làm sao để bộ phân tích đích xem giá trị này là dữ liệu? | Mã hóa ký tự đặc biệt theo đúng cú pháp tại điểm xuất. | HTML-encode văn bản trước khi hiển thị trong HTML; dùng JSON serializer cho phản hồi JSON. |

Các biện pháp này bổ trợ nhau, không thay thế nhau. Validation không đảm bảo một chuỗi hợp lệ cho HTML, JavaScript hay shell. Sanitization phù hợp khi sản phẩm thật sự cần nhận nội dung có cấu trúc như HTML; không cần sanitizer cho một tên hiển thị dạng văn bản thuần. Output encoding bảo vệ ranh giới cú pháp nhưng không thay thế kiểm tra quyền truy cập hoặc chính sách nghiệp vụ.

Nên chuẩn hóa trước khi validation để kiểm tra đúng dạng mà hệ thống sẽ sử dụng. Không giải mã hoặc chuẩn hóa lại tùy tiện ở các tầng sau, vì một tầng có thể nhìn thấy giá trị khác với tầng đã kiểm tra. Sau khi xử lý nghiệp vụ, hãy mã hóa tại điểm xuất theo ngữ cảnh thực tế. Không lưu một giá trị đã HTML-encode để tái sử dụng ở mọi nơi: cách làm đó dễ gây double encoding và vẫn không bảo vệ các ngữ cảnh khác.

## 3. Các ngữ cảnh thường gặp

| Điểm xuất | Bộ phân tích / ngữ cảnh | Cách xử lý phù hợp | Lỗi cần tránh |
|---|---|---|---|
| Nội dung văn bản HTML | HTML text node | Dùng `textContent` hoặc template tự động escape. | Ghép chuỗi rồi gán vào `innerHTML`. |
| Thuộc tính HTML | HTML attribute; có thể chứa ngữ cảnh lồng như URL | Dùng template auto-escape, giữ tên thuộc tính cố định; kiểm tra URL riêng nếu là `href` hoặc `src`. | Đưa dữ liệu vào `on*`, `style` hoặc thuộc tính URL mà không kiểm tra. |
| JavaScript | Cú pháp JavaScript, thường nằm bên trong HTML | Tránh chèn dữ liệu trực tiếp vào script; truyền qua API JSON hoặc cơ chế dữ liệu an toàn. | Nội suy chuỗi người dùng vào mã JavaScript inline. |
| URL | Scheme, host, path, query và fragment | Dùng API xây dựng URL và encode từng thành phần; allowlist scheme/host theo nghiệp vụ. | Chỉ encode rồi tin rằng URL không thể là `javascript:` hoặc URL chuyển hướng độc hại. |
| CSS | Cú pháp CSS, có thể chứa URL | Tránh tạo CSS từ dữ liệu; đặt thuộc tính qua API với giá trị được kiểm tra. | Ghép dữ liệu vào stylesheet, selector hoặc `url()` tùy ý. |
| JSON / API | Cú pháp JSON và hợp đồng API | Dùng serializer của framework, đúng `Content-Type`, kiểm soát trường được phép trả về. | Tự ghép JSON bằng chuỗi hoặc trả thừa dữ liệu nhạy cảm. |
| Shell / chương trình hệ điều hành | Shell grammar hoặc quy tắc tham số của chương trình | Gọi executable cố định với danh sách đối số riêng, tắt shell; allowlist đối số. | Nối dữ liệu vào chuỗi lệnh rồi gọi shell. |
| Log / tệp xuất | Định dạng log, CSV, spreadsheet hoặc định dạng tệp cụ thể | Ghi log có cấu trúc, loại bỏ ký tự điều khiển theo chính sách; xuất đúng định dạng. | Cho phép giả mạo dòng log hoặc tạo ô spreadsheet chứa công thức ngoài ý muốn. |

### 3.1. HTML: phân biệt text node và attribute

Trong HTML text node, dữ liệu cần được hiển thị như văn bản. API DOM `textContent` thực hiện đúng mục đích này:

```js
const message = document.createElement("p");
message.textContent = profile.displayName;
container.append(message);
```

Tránh đưa dữ liệu không tin cậy vào `innerHTML`, `outerHTML` hoặc `document.write`:

```js
// Không an toàn: chuỗi được phân tích như markup HTML.
container.innerHTML = `<p>${profile.displayName}</p>`;
```

Nếu dùng template engine, hãy ưu tiên cú pháp tự động escape. Chỉ dùng chế độ xuất HTML thô sau khi nội dung đã được sanitizer phù hợp xử lý và sản phẩm thực sự cần cho phép markup. Sanitizer phải dùng allowlist thẻ, thuộc tính và giao thức; cần được cập nhật và cấu hình theo chính sách sản phẩm. Regex hoặc thao tác xóa vài chuỗi đáng ngờ không phải HTML sanitizer đáng tin cậy.

Thuộc tính HTML là một ngữ cảnh khác. Tên thuộc tính nên là hằng số do ứng dụng kiểm soát. Không đưa dữ liệu vào thuộc tính sự kiện như `onclick`, `onerror`, hoặc thuộc tính `style`. Với `href` và `src`, HTML escaping chỉ bảo vệ cú pháp thuộc tính; nó không quyết định URL có được phép hay không. Cần phân tích URL, kiểm tra scheme và host theo chính sách, rồi mới gán giá trị. Ví dụ:

```js
const allowedHosts = new Set(["docs.example.com"]);
const target = new URL(profile.documentationUrl);

if (target.protocol !== "https:" || !allowedHosts.has(target.hostname)) {
  throw new Error("Địa chỉ liên kết không được phép");
}

const link = document.createElement("a");
link.href = target.href;
link.textContent = "Tài liệu";
container.append(link);
```

Đoạn mã trên minh họa việc kiểm tra một URL tuyệt đối theo allowlist. Nếu nghiệp vụ cho phép URL tương đối hoặc nhiều host, hãy quy định rõ base URL và allowlist tương ứng. Không dùng phép kiểm tra chuỗi đơn giản như `startsWith("https://trusted.example")`, vì hostname có thể chứa phần mở rộng gây nhầm lẫn.

### 3.2. JavaScript: giữ dữ liệu bên ngoài mã thực thi

JavaScript inline nằm trong tài liệu HTML tạo ra ngữ cảnh lồng nhau: bộ phân tích HTML xử lý thẻ `<script>` trước, sau đó bộ phân tích JavaScript xử lý nội dung script. Vì vậy, chỉ escape theo cú pháp JavaScript chưa chắc đã an toàn trước bộ phân tích HTML. Ví dụ, chuỗi đóng thẻ script có thể kết thúc phần tử script ngay cả khi nó xuất hiện bên trong một literal JavaScript.

Thiết kế an toàn hơn là tải dữ liệu qua API JSON rồi đưa vào DOM bằng API phù hợp:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.name;
```

Ở phía máy chủ, dùng serializer của framework thay vì tự ghép chuỗi JSON:

```js
// Ví dụ với framework có phương thức json().
res.status(200).json({
  name: user.displayName
});
```

Nếu một hệ thống bắt buộc nhúng JSON vào HTML, phải dùng cơ chế serialize được thiết kế cho đúng ngữ cảnh HTML script data và bảo đảm các ký tự có thể mở đầu thẻ HTML, đặc biệt `<`, được biểu diễn an toàn. Không coi `JSON.stringify()` đơn lẻ là đủ cho mọi cách nhúng. Phương án tải JSON qua endpoint riêng thường dễ kiểm soát hơn.

### 3.3. URL: mã hóa thành phần và kiểm tra đích đến

URL gồm nhiều thành phần có quy tắc khác nhau. Khi đặt dữ liệu vào query parameter, dùng `URLSearchParams` thay vì tự nối `?`, `&` và chuỗi. Khi đặt một giá trị vào một path segment, encode riêng segment đó; không encode toàn bộ URL vì dấu phân cách cấu trúc cũng sẽ bị biến đổi.

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);
window.location.assign(url.href);
```

Encoding giúp dữ liệu không phá vỡ cấu trúc thành phần URL, nhưng không thay thế validation. Với URL do người dùng cung cấp hoặc URL dùng để chuyển hướng, hãy parse bằng API URL và áp dụng allowlist scheme, host, cổng hoặc đường dẫn theo nghiệp vụ. Thông thường chỉ nên cho phép `https:`; nếu cho phép URL tương đối, cần ràng buộc chúng vào origin dự kiến. Kiểm tra cả URL sau khi parse để tránh khác biệt giữa cách kiểm tra của ứng dụng và cách trình duyệt diễn giải.

Với đường dẫn tệp, canonicalization phải tính đến giải mã, dấu phân cách và các đoạn `.` / `..`. Sau khi chuẩn hóa, xác minh đường dẫn thực vẫn nằm trong thư mục gốc được phép. Không dựa vào việc thay chuỗi `../` hoặc encode ký tự dấu chấm để chống path traversal.

### 3.4. CSS: hạn chế dữ liệu có thể tạo cú pháp

CSS có cú pháp riêng và có thể tải tài nguyên thông qua `url()`. Không ghép dữ liệu không tin cậy vào stylesheet, selector, tên thuộc tính hoặc biểu thức CSS. Nếu cần điều chỉnh giao diện theo dữ liệu, dùng API đặt thuộc tính cụ thể và kiểm tra giá trị theo miền cho phép, chẳng hạn chỉ chấp nhận một số màu, kích thước hoặc kiểu căn lề đã định nghĩa. Tránh cho phép người dùng điều khiển tùy ý giá trị có thể chứa URL hoặc cú pháp CSS phức tạp.

### 3.5. JSON và API: serialize đúng, trả đúng dữ liệu

Phản hồi API phải được tạo bằng JSON serializer của framework hoặc thư viện chuẩn. Đặt `Content-Type: application/json` phù hợp; với nội dung có thể được trình duyệt tải xuống hoặc diễn giải, cân nhắc `X-Content-Type-Options: nosniff` theo chính sách triển khai. Không tự ghép JSON bằng cách nối dấu ngoặc kép và dấu phẩy, vì dấu ngoặc kép, dấu gạch chéo ngược và ký tự điều khiển có thể làm hỏng cấu trúc.

JSON serialization chỉ bảo đảm cấu trúc JSON hợp lệ. Nó không quyết định người gọi có quyền xem trường dữ liệu hay không. API vẫn phải kiểm tra authorization, chỉ chọn các trường cần thiết để trả về và loại bỏ token, mật khẩu, khóa bí mật hoặc dữ liệu cá nhân không có mục đích sử dụng. Khi client nhận JSON, dữ liệu tiếp tục là không tin cậy và phải được xử lý an toàn tại điểm hiển thị hoặc thực thi tiếp theo.

## 4. Các điểm xuất ngoài trình duyệt

### 4.1. Shell và chương trình hệ điều hành

Lỗi command injection thường xuất hiện khi ứng dụng ghép dữ liệu vào một chuỗi lệnh rồi giao chuỗi đó cho shell phân tích. Cách ưu tiên là gọi executable đã xác định với danh sách đối số riêng và tắt shell:

```js
import { spawn } from "node:child_process";

// REPORT_TOOL là đường dẫn executable cố định trong cấu hình tin cậy.
// reportId đã được kiểm tra theo định dạng ID của nghiệp vụ.
const child = spawn(REPORT_TOOL, [reportId], {
  shell: false,
  stdio: "ignore"
});
```

Không nhận tên executable, tùy chọn hoặc đoạn lệnh tùy ý từ người dùng. Danh sách đối số tách biệt giúp tránh việc shell diễn giải dấu chấm phẩy, pipe hoặc ký tự điều khiển thành cú pháp shell, nhưng chương trình đích vẫn có quy tắc phân tích tham số riêng. Vì vậy, vẫn cần allowlist giá trị, giới hạn quyền của tiến trình và dùng dấu kết thúc tùy chọn như `--` khi chương trình hỗ trợ và khi cần ngăn một giá trị bắt đầu bằng dấu gạch ngang bị hiểu là option. Nếu buộc phải dùng shell, việc quoting phải theo đúng shell và hệ điều hành cụ thể; không có hàm escape tổng quát dùng an toàn cho mọi môi trường.

Với SQL, nguyên tắc tương tự là giữ dữ liệu tách khỏi cú pháp truy vấn bằng prepared statement hoặc parameterized query. Không dùng HTML/URL encoding để chống SQL injection. Tên bảng, tên cột hoặc hướng sắp xếp thường không thể bind như giá trị thông thường; nếu cần chọn động, ánh xạ lựa chọn người dùng sang danh sách identifier cố định do ứng dụng định nghĩa.

### 4.2. Log và hệ thống quan sát

Log thường được xem là đầu ra nội bộ nhưng vẫn có thể chứa dữ liệu không tin cậy. Nếu dữ liệu chứa CR/LF hoặc ký tự điều khiển, kẻ tấn công có thể tạo dòng giả, làm sai lệch điều tra hoặc phá vỡ parser của hệ thống thu thập log. Hãy ưu tiên logger có cấu trúc, ghi mỗi sự kiện dưới dạng trường dữ liệu riêng và dùng định dạng serializer của logger. Với hệ thống log dạng dòng, xử lý ký tự điều khiển theo chính sách để một giá trị không thể giả mạo bản ghi khác.

Không ghi mật khẩu, session token, access token, khóa bí mật hoặc toàn bộ nội dung request nhạy cảm. Áp dụng redaction tại logger hoặc lớp ghi log, giới hạn quyền đọc và thời gian lưu. Nếu log được hiển thị trong dashboard web, dashboard vẫn phải escape dữ liệu theo ngữ cảnh HTML; dữ liệu đã đi qua log không tự động trở nên đáng tin cậy.

### 4.3. Tệp tải xuống và dữ liệu xuất

Khi trả tệp cho trình duyệt, xác định loại nội dung dựa trên định dạng thực tế và chính sách máy chủ, không tin phần mở rộng hoặc MIME type do client gửi. Dùng `Content-Type` phù hợp, cân nhắc `Content-Disposition: attachment` cho nội dung cần tải xuống và `X-Content-Type-Options: nosniff` để giảm việc trình duyệt tự suy đoán kiểu nội dung. Tên tệp trong header phải được tạo hoặc encode bằng API chuyên dụng; loại bỏ CR/LF và không ghép trực tiếp chuỗi tùy ý vào header.

Tệp HTML, SVG hoặc định dạng có thể chứa nội dung chủ động cần được xử lý thận trọng nếu được phục vụ từ cùng origin với ứng dụng. Với upload, giới hạn kích thước, kiểm tra định dạng bằng nội dung thực, dùng parser an toàn, quét mã độc khi phù hợp và lưu ngoài web root hoặc trên vùng lưu trữ tách biệt. Tạo tên lưu trữ do máy chủ kiểm soát; không dùng nguyên tên tệp client cung cấp làm đường dẫn đích.

Khi xuất CSV để mở bằng spreadsheet, cần chú ý CSV formula injection. Một ô bắt đầu bằng ký tự như `=`, `+`, `-` hoặc `@` có thể bị một số ứng dụng bảng tính diễn giải thành công thức. Chỉ quote trường theo chuẩn CSV là chưa đủ để ngăn công thức. Hãy áp dụng chính sách xuất an toàn cho spreadsheet, chẳng hạn xuất ô dưới dạng text trong định dạng bảng tính phù hợp hoặc trung hòa các giá trị có thể bị diễn giải thành công thức theo quy tắc của ứng dụng đích. Kiểm thử file bằng chính các spreadsheet mà người dùng mục tiêu sử dụng.

## 5. Ngữ cảnh lồng nhau và lỗi double encoding

Một giá trị có thể đi qua nhiều bộ phân tích. Ví dụ, một URL được đặt trong thuộc tính `href` phải hợp lệ theo quy tắc URL, sau đó toàn bộ giá trị thuộc tính vẫn phải được HTML-encode khi render bằng template. Trình tự xử lý là:

1. Parse và kiểm tra URL theo chính sách của ứng dụng.
2. Tạo URL bằng API phù hợp, encode các thành phần cần thiết.
3. Đưa URL vào thuộc tính HTML bằng template engine tự động escape hoặc encoder HTML attribute phù hợp.

Tương tự, dữ liệu JSON được nhúng vào HTML phải đáp ứng cả quy tắc serialization JSON và quy tắc của ngữ cảnh HTML bao quanh. Luôn xác định tất cả lớp cú pháp mà dữ liệu đi qua; xử lý lớp bên trong theo API tương ứng rồi xử lý lớp bên ngoài tại điểm xuất.

Double encoding xảy ra khi một giá trị đã được encode lại bị encode lần nữa, làm nội dung hiển thị sai hoặc tạo ra khác biệt giữa các tầng. Ngược lại, bỏ encoding vì cho rằng dữ liệu đã được escape ở một tầng trước cũng nguy hiểm: cùng dữ liệu có thể được tái sử dụng trong ngữ cảnh khác. Một thiết kế dễ bảo trì là giữ dữ liệu nghiệp vụ ở dạng chuẩn, biểu diễn rõ loại dữ liệu trong ứng dụng và encode sát điểm xuất.

## 6. Những nguyên tắc thiết kế cần duy trì

- **Xác định sink trước khi chọn encoder.** Hỏi dữ liệu sẽ được phân tích bởi HTML, JavaScript, URL, CSS, JSON, shell, SQL, logger hay định dạng tệp nào.
- **Ưu tiên API giữ ranh giới dữ liệu và mã.** Dùng `textContent`, template auto-escape, JSON serializer, URL API, parameterized query và lời gọi tiến trình với đối số tách biệt.
- **Dùng allowlist cho giá trị có miền hữu hạn.** Ví dụ scheme URL, host được phép, tên executable, loại tệp, định dạng báo cáo hoặc lựa chọn sắp xếp.
- **Không nhầm encoding với authorization.** Một phản hồi JSON được serialize hoàn hảo vẫn có thể làm lộ dữ liệu nếu trả trường mà người gọi không được phép xem.
- **Không tin dữ liệu chỉ vì nó đến từ database hoặc dịch vụ nội bộ.** Dữ liệu có thể bắt nguồn từ người dùng, bị thay đổi bởi quy trình khác hoặc được nhập từ hệ thống bên ngoài.
- **Không tạo một hàm `escape()` dùng chung cho mọi đầu ra.** Chọn encoder hoặc API theo đúng ngữ cảnh và thư viện đang sử dụng.
- **Giữ phiên bản thư viện sanitizer và template engine được cập nhật.** Cấu hình allowlist, kiểm tra thay đổi và kiểm thử lại khi nâng cấp.
- **Giới hạn tác động khi xử lý thất bại.** Tiến trình chạy với quyền tối thiểu; tệp được lưu ở vùng riêng; log và API chỉ chứa dữ liệu cần thiết.

## 7. Kiểm thử an toàn đầu ra

Kiểm thử phải xác minh cách dữ liệu được diễn giải ở điểm nhận, không chỉ kiểm tra chuỗi đầu vào có vượt qua validation hay không. Với mỗi sink, chuẩn bị dữ liệu thử có ký tự đặc biệt, dấu phân cách, ký tự Unicode, chuỗi điều khiển và giá trị biên phù hợp. Sau đó kiểm tra kết quả trong đúng bộ phân tích hoặc ứng dụng đích.

| Khu vực | Nội dung cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| HTML text và attribute | Dấu `<`, `>`, `&`, dấu nháy đơn/kép và chuỗi giống markup. | Nội dung được hiển thị như dữ liệu; không tạo phần tử hoặc thuộc tính mới. |
| URL | Scheme không được phép, hostname gần giống host hợp lệ, query chứa `&` và `=`. | URL bị từ chối nếu sai chính sách; query được giữ đúng thành phần. |
| JavaScript / JSON | Dấu nháy, dấu gạch chéo ngược, ký tự xuống dòng và chuỗi có thể kết thúc thẻ script. | Dữ liệu được parse đúng; không thay đổi cấu trúc chương trình hoặc tài liệu HTML. |
| Shell | Dấu cách, dấu nháy, dấu phân cách lệnh, giá trị bắt đầu bằng `-`. | Chương trình nhận đúng một đối số theo hợp đồng; không phát sinh lệnh hoặc option ngoài ý muốn. |
| Log | CR/LF, tab, ký tự điều khiển và giá trị rất dài. | Bản ghi không thể giả mạo sự kiện khác; dữ liệu nhạy cảm được che. |
| Tệp / CSV | Tên tệp bất thường, nội dung sai định dạng, giá trị CSV có tiền tố công thức. | Đường dẫn nằm trong vùng cho phép; loại nội dung được xử lý đúng; spreadsheet không thực thi dữ liệu như công thức ngoài ý muốn. |

Nên bổ sung kiểm thử hồi quy cho các luồng có nhiều tầng chuyển đổi, ví dụ dữ liệu từ API ngoài đi vào database rồi hiển thị trên dashboard, hoặc tên tệp upload được ghi log và sau đó dùng trong tác vụ xử lý. Kiểm thử cần xác nhận cả trường hợp hợp lệ được giữ nguyên và trường hợp không hợp lệ bị từ chối hoặc hiển thị như văn bản.

## 8. Checklist khi review một điểm xuất dữ liệu

1. Nguồn dữ liệu là gì và có thể bị người dùng hoặc hệ thống bên ngoài kiểm soát không?
2. Bộ phân tích nào sẽ nhận dữ liệu, và dữ liệu nằm ở vị trí cú pháp nào?
3. Có ngữ cảnh lồng nhau như URL trong thuộc tính HTML hoặc JSON trong HTML không?
4. Giá trị đã được canonicalize và validate theo quy tắc nghiệp vụ chưa?
5. Có API hoặc serializer chuyên dụng để giữ ranh giới dữ liệu và mã không?
6. Nếu cần nội dung HTML có cấu trúc, sanitizer có allowlist rõ ràng và được cập nhật không?
7. API có trả đúng trường được phép không; log có che bí mật và chống giả mạo dòng không?
8. Tệp, CSV và tiến trình hệ điều hành có giới hạn quyền, đường dẫn, kiểu dữ liệu và đối số không?
9. Có kiểm thử tại đúng điểm nhận để chứng minh dữ liệu không bị diễn giải thành cú pháp ngoài ý muốn không?

Khi review, hãy lần theo dữ liệu từ nguồn đến sink cụ thể. Xác định đúng ngữ cảnh đầu ra là bước quyết định để chọn biện pháp: validation quyết định giá trị có được phép hay không, canonicalization làm cho biểu diễn nhất quán, sanitization giới hạn nội dung có cấu trúc, còn output encoding hoặc API an toàn giữ dữ liệu ở đúng vai trò dữ liệu khi bộ phân tích đích tiếp nhận.
