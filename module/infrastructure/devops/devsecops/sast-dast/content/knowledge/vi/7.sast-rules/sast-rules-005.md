# Phân biệt kiểm tra hợp lệ, chuẩn hóa, làm sạch và mã hóa đầu ra

Trong một ứng dụng web, dữ liệu có thể đi qua nhiều bước trước khi được lưu, hiển thị hoặc đưa vào truy vấn. Người phát triển thường gọi chung các bước ấy là “sanitize input”, nhưng cách gọi này dễ che giấu khác biệt quan trọng: **kiểm tra hợp lệ** quyết định dữ liệu có thỏa hợp đồng hay không; **chuẩn hóa** đưa dữ liệu về dạng biểu diễn thống nhất; **làm sạch** biến đổi hoặc loại bỏ nội dung không được phép trong một ngữ cảnh; **mã hóa đầu ra** bảo đảm dữ liệu được diễn giải như **dữ liệu**, không phải mã hay cú pháp, khi đưa vào đích hiển thị cụ thể.

Một chuỗi đã qua `trim()`, `normalize()` hay `escapeHtml()` **không mặc nhiên an toàn để đưa vào SQL, HTML, JavaScript, đường dẫn file hoặc lệnh hệ điều hành**. Khi viết hoặc đọc quy tắc SAST, hiểu sai vai trò của từng thao tác có thể khiến công cụ báo **false positive** (cảnh báo sai) hoặc **false negative** (bỏ sót lỗ hổng). Bài thuộc chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**, kết hợp ví dụ mã với cách dùng **Semgrep, CodeQL, ZAP** và tích hợp kiểm tra vào CI/CD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu đúng mục tiêu, vị trí áp dụng và giới hạn của **validation**, **normalization/canonicalization**, **sanitization** và **output encoding**.
2. Giải thích tại sao **dữ liệu không tin cậy** không tự trở thành đáng tin chỉ vì đã qua một hàm có tên `clean`, `safe` hoặc `sanitize`.
3. Chọn cách xử lý phù hợp cho **SQL injection, XSS, path traversal, URL nguy hiểm, command injection** và kiểm tra phân quyền.
4. Phân biệt **tham số hóa truy vấn** với “escape dữ liệu SQL”, và phân biệt **encode theo ngữ cảnh đầu ra** với việc thay đổi dữ liệu gốc khi nhận đầu vào.
5. Thiết kế quy tắc SAST theo **source → propagation → sink**, nhận biết sanitizer/barrier có hiệu lực đúng ngữ cảnh; xác minh finding bằng bằng chứng mã và runtime.
6. Viết bộ test dương tính/âm tính và đưa các phép kiểm tra vào quy trình lập trình viên, pull request và staging được phép.

## 2. Bốn thao tác không đồng nghĩa nhau

| Thao tác | Câu hỏi phải trả lời | Ví dụ đúng mục đích | Điều **không** thể suy ra |
| --- | --- | --- | --- |
| **Kiểm tra hợp lệ** (*input validation*) | Giá trị có đúng **kiểu, hình dạng, miền và quy tắc nghiệp vụ** không? | `quantity` phải là số nguyên từ 1 đến 100 | Một chuỗi qua kiểm tra độ dài là an toàn để nối SQL hoặc chèn HTML |
| **Chuẩn hóa** (*normalization/canonicalization*) | Có thể đưa các cách biểu diễn tương đương về **một dạng đã chọn** không? | Chuẩn hóa Unicode NFC cho tên hiển thị theo yêu cầu sản phẩm | Chuẩn hóa tự động loại bỏ script, truy cập vượt quyền hoặc dữ liệu xấu |
| **Làm sạch** (*sanitization*) | Có thể **loại bỏ/biến đổi thành phần không được phép** cho loại nội dung cụ thể không? | Dùng bộ sanitizer HTML được bảo trì để lọc rich text theo allowlist tag/attribute | HTML đã làm sạch là an toàn cho SQL, shell hoặc mọi phiên bản trình duyệt |
| **Mã hóa đầu ra** (*output encoding/escaping*) | Khi dữ liệu đi vào **ngữ cảnh đầu ra xác định**, ký tự đặc biệt có được diễn giải là dữ liệu không? | Template HTML autoescape khi đặt tên người dùng vào nội dung văn bản HTML | HTML encoding an toàn trong JavaScript inline, CSS, URL hay SQL |

Ngoài bốn bước, còn có các **kiểm soát riêng theo đích**: truy vấn SQL tham số hóa, API gọi tiến trình không qua shell, kiểm tra phân quyền cấp đối tượng, URL allowlist và sử dụng DOM API như `textContent`. Những kiểm soát này có thể **tốt hơn việc cố “làm sạch” chuỗi**. Không nên nhét tất cả chúng vào cùng một nhãn “sanitize input”.

### 2.1. Sơ đồ luồng dữ liệu

```mermaid
flowchart TD
    A[Input từ HTTP / file / message] --> B[Parse và giới hạn tài nguyên]
    B --> C[Chuẩn hóa theo hợp đồng nếu cần]
    C --> D[Kiểm tra hợp lệ và quy tắc nghiệp vụ]
    D -->|Không hợp lệ| R[Từ chối có kiểm soát]
    D -->|Hợp lệ| E[Kiểm tra danh tính và quyền tại server]
    E -->|Không đủ quyền| R
    E -->|Có quyền| F[Giữ dữ liệu có cấu trúc cho xử lý nghiệp vụ]
    F --> G[Đích: SQL / HTML / URL / file / command]
    G --> H[Kiểm soát an toàn riêng theo đích]
    H --> I[Thực thi hoặc trả kết quả]
```

Sơ đồ cho thấy **một hướng triển khai điển hình**, không phải thứ tự bất biến cho mọi ứng dụng. Ví dụ, không phải mật khẩu nào cũng nên được `trim()` hoặc Unicode normalize trước khi xác thực; kiểm tra quyền có thể diễn ra sớm hơn và được lặp lại khi thao tác dữ liệu. Điều quan trọng là biết **mỗi bước bảo vệ thuộc tính gì**, và không bỏ qua biện pháp tại đích.

## 3. Kiểm tra hợp lệ: định nghĩa và thực thi hợp đồng dữ liệu

**Input validation** kiểm tra giá trị đầu vào dựa trên hợp đồng rõ ràng: kiểu dữ liệu, tập giá trị được phép, độ dài, định dạng, quan hệ giữa trường, trạng thái và giới hạn nghiệp vụ. Mục tiêu là **từ chối dữ liệu không hợp lệ**, không phải làm cho mọi loại dữ liệu trở nên an toàn trong mọi ngữ cảnh.

### 3.1. Ưu tiên allowlist theo nghiệp vụ

Nếu API cho phép chọn thứ tự sắp xếp từ hai trường `created_at` và `total`, cách rõ ràng là **danh sách được phép**:

```js
const SORT_FIELDS = new Set(['created_at', 'total']);
const SORT_DIRECTIONS = new Set(['asc', 'desc']);

function parseSort(query) {
  const field = query.sortBy ?? 'created_at';
  const direction = query.direction ?? 'desc';

  if (typeof field !== 'string' || !SORT_FIELDS.has(field)) {
    throw new Error('Invalid sort field');
  }
  if (typeof direction !== 'string' || !SORT_DIRECTIONS.has(direction)) {
    throw new Error('Invalid sort direction');
  }
  return { field, direction };
}
```

Với trường định danh SQL như tên cột, giá trị tham số thông thường **không thay thế được định danh SQL**. Cách an toàn là **ánh xạ từ khóa đã được allowlist sang cấu trúc truy vấn đáng tin**, không nối một tên cột tùy ý do client đưa lên. Allowlist ở đây vừa là validation vừa là biện pháp giúp xây truy vấn với cú pháp có kiểm soát.

Ngược lại, blacklist loại bỏ một vài ký tự “nguy hiểm” dễ bỏ sót cách biểu diễn khác và có thể từ chối dữ liệu hợp lệ. Không nên dùng quy tắc “cấm dấu nháy” làm giải pháp SQL injection, vì tên người như `O'Connor` là dữ liệu hợp lệ và **tham số hóa** mới là cơ chế đúng.

### 3.2. Ví dụ kiểm tra kiểu, khoảng và quan hệ trường

```js
function parseOrderRequest(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw new Error('Request body must be an object');
  }

  const { productId, quantity } = body;
  if (typeof productId !== 'string' || !/^[A-Z0-9-]{3,32}$/.test(productId)) {
    throw new Error('Invalid productId');
  }
  if (!Number.isInteger(quantity) || quantity < 1 || quantity > 100) {
    throw new Error('Quantity must be an integer from 1 to 100');
  }

  return { productId, quantity };
}
```

Hàm trên chỉ nhận đúng các trường cần thiết; khi triển khai thật cần chính sách với **trường thừa**, giới hạn dung lượng request, content type, schema và kiểm tra quyền sản phẩm. Nếu `quantity` là chuỗi số từ form HTML, phải **chuyển kiểu có chủ đích**, rồi kiểm tra phạm vi sau chuyển đổi; không dựa vào phép so sánh ép kiểu ngầm.

Đối với đơn hàng, **giá tiền do client tự gửi không phải nguồn giá đáng tin**: server phải lấy giá hiện hành từ dữ liệu được quản lý và áp dụng quy tắc khuyến mãi. Một request hợp lệ về JSON/schema vẫn có thể yêu cầu thao tác **không được phép** hoặc vi phạm quy tắc nghiệp vụ.

### 3.3. Validation không đồng nghĩa authorization

```text
GET /api/orders/ORD-102
```

Ngay cả khi `ORD-102` đúng định dạng, ứng dụng vẫn phải xác định **đơn hàng thuộc ai, tenant nào, người gọi có quyền đọc hay không**. Kiểm tra ID hợp lệ chỉ nói ID có thể được xử lý; nó không cho phép đọc tài nguyên. Vì thế, một rule SAST nhìn thấy `validateOrderId(req.params.id)` **không thể tự kết luận** route không có lỗi IDOR/BOLA.

### 3.4. Khi nào dùng schema validation?

Với API phức tạp, có thể sử dụng thư viện schema như Zod hoặc JSON Schema/Ajv theo phiên bản được phê duyệt để biểu diễn kiểu, ràng buộc và chính sách đối với field không biết trước. Dù dùng thư viện, cần phân biệt `parse`, **type coercion**, default, transform và validation: một thư viện có thể **biến đổi** đầu vào trước khi kiểm tra. Đặc biệt, kiểm tra giá trị bắt buộc, mảng quá lớn, độ sâu JSON, số âm/NaN, số cực lớn và trạng thái liên quan đến dữ liệu server vẫn là trách nhiệm thiết kế.

## 4. Chuẩn hóa và canonicalization: thống nhất cách biểu diễn

**Normalization** thường là đưa dữ liệu về dạng quy ước, chẳng hạn Unicode NFC, xuống dòng chuẩn hoặc chữ hoa/thường trong **một định danh được định nghĩa là không phân biệt hoa thường**. **Canonicalization** nhấn mạnh việc biểu diễn một đối tượng logic bằng dạng chuẩn để so sánh hoặc áp dụng chính sách nhất quán, ví dụ đường dẫn hay URL đã được giải quyết theo quy tắc rõ ràng.

Hai từ có thể dùng gần nghĩa trong tài liệu bảo mật; điều cần nhớ là **chuẩn hóa nhằm giải quyết sự không thống nhất biểu diễn, không tự xác minh nội dung an toàn**.

### 4.1. Unicode: những chuỗi nhìn giống có thể khác byte

Một ký tự có dấu có thể tồn tại dưới dạng một code point dựng sẵn hoặc một ký tự gốc kết hợp với dấu. Nếu sản phẩm muốn so sánh tên hiển thị theo dạng Unicode nhất quán, có thể dùng:

```js
const normalizedName = String(inputName).normalize('NFC');
```

**NFC** là một dạng chuẩn hóa Unicode thường dùng; **NFKC** là chuẩn hóa tương thích có thể gộp thêm những ký tự có khác biệt mang ý nghĩa đối với hệ thống. Không tùy tiện chọn NFKC cho mã định danh nhạy cảm hoặc tài liệu pháp lý nếu chưa định nghĩa hợp đồng.

Đối với **mật khẩu**, **chữ ký số**, **HMAC**, **token** và giá trị được đối chiếu theo byte, việc tự ý `trim`, đổi chữ hoa/thường hoặc normalize trước/sau khi xác minh có thể thay đổi ngữ nghĩa hoặc khiến hai bên tính chữ ký trên chuỗi khác nhau. Tuân thủ chính sách/giao thức xác thực hiện hành và áp dụng nhất quán ở hai đầu khi quy định yêu cầu.

### 4.2. URL và đường dẫn: cần hiểu bước giải mã

Một URL hoặc đường dẫn có thể chứa percent-encoding, dấu phân cách, đường dẫn tương đối, nhiều dấu chấm và các biểu diễn Unicode. Nếu thành phần A kiểm tra một dạng, nhưng thành phần B **giải mã hoặc canonicalize khác** trước khi truy cập file, chính sách của A có thể không áp dụng cho đúng đối tượng B thực sự sử dụng.

Ví dụ tư duy:

```text
Input của client
    ↓ parser URL hoặc framework giải mã theo hợp đồng
Biểu diễn được ứng dụng sử dụng
    ↓ xác định resource/đường dẫn chuẩn theo thư viện nền tảng
Kiểm tra chính sách phạm vi và quyền với chính resource ấy
    ↓
Truy cập resource đã được xác minh
```

**Không gọi decode lặp đi lặp lại cho đến khi chuỗi “không còn %”**: xử lý sai số lần decode giữa reverse proxy, framework và ứng dụng là nguồn gây nhầm lẫn. Nên xác định rõ **bộ phận nào giải mã**, giải mã một lần theo hợp đồng của giao thức, từ chối input mơ hồ và kiểm tra đối tượng cuối cùng trước khi dùng.

### 4.3. Ví dụ giới hạn file tải xuống

Không nên kiểm soát đường dẫn bằng cách tìm chuỗi `../` đơn thuần, vì cách biểu diễn và chính sách đường dẫn thay đổi theo nền tảng. Nếu API chỉ cho tải những file cố định, **ánh xạ ID hợp lệ sang tên file đã biết** thường an toàn và dễ kiểm thử hơn:

```js
import path from 'node:path';

const DOCUMENTS = new Map([
  ['guide', 'guide.pdf'],
  ['terms', 'terms.pdf'],
]);
const storageDirectory = path.resolve('/srv/app/static-documents');

function documentPath(documentId) {
  if (typeof documentId !== 'string' || !DOCUMENTS.has(documentId)) {
    throw new Error('Unknown document');
  }
  return path.join(storageDirectory, DOCUMENTS.get(documentId));
}
```

Ở đây, tên file không lấy tự do từ request. Nhưng khi triển khai thật vẫn cần bảo đảm **thư mục lưu trữ và các file do thành phần tin cậy quản lý**, không bị thay bằng symbolic link trỏ ra ngoài; phải xác minh **quyền tải tài liệu**, quyền filesystem của tiến trình và cách xử lý lỗi. Nếu ứng dụng cho phép nhập đường dẫn tùy ý, cần biện pháp mạnh hơn: canonicalize đúng theo nền tảng, kiểm tra file đích thực dưới thư mục cho phép, xử lý symlink/TOCTOU và giới hạn quyền hệ điều hành. Không có một phép `path.normalize()` đơn lẻ nào bảo đảm ngăn mọi path traversal.

### 4.4. Thứ tự kiểm tra: thống nhất rồi kiểm tra đúng đối tượng

Khi có biến thể biểu diễn được cho phép, hệ thống cần thiết kế việc normalize/canonicalize **có chủ đích**, rồi kiểm tra validation/policy trên chính dạng **sẽ được sử dụng**. Nếu một tầng xử lý thay đổi dữ liệu *sau khi* kiểm tra, phải đảm bảo thay đổi ấy không làm giá trị rời miền đã được chấp thuận.

Một số kiểm tra nên thực hiện **trước** chuẩn hóa (giới hạn kích thước dữ liệu thô, từ chối encoding sai, số lần lồng ghép vượt quy định), rồi mới kiểm tra dạng chuẩn. Không có công thức “luôn validate trước” hoặc “luôn normalize trước” đúng cho mọi parser: phải xác định pipeline thực tế và tránh kiểm tra một dạng nhưng sử dụng dạng khác.

## 5. Làm sạch dữ liệu: sanitizer chỉ có ý nghĩa trong ngữ cảnh

**Sanitization** là quá trình thay đổi hoặc loại bỏ nội dung không được phép để dữ liệu phù hợp với một định dạng/ngữ cảnh sử dụng cụ thể. Ví dụ thường gặp là lọc **HTML do người dùng nhập** khi sản phẩm muốn cho phép một số thẻ định dạng như `<strong>` hoặc `<em>`, nhưng không cho phép script, event handler hay URL nguy hiểm.

### 5.1. Rich text khác văn bản thuần

Nếu người dùng nhập một bình luận cần hiển thị **dưới dạng chữ**, lựa chọn tốt là dùng cơ chế tự động escape của template hoặc DOM `textContent`:

```js
const container = document.querySelector('#comment');
container.textContent = commentFromApi;
```

`textContent` đưa chuỗi vào **nội dung văn bản** của DOM; trình duyệt không coi chuỗi là markup HTML cần thực thi. Đây là cách tránh cần cho phép HTML người dùng trong trường hợp không cần rich text.

Nếu tính năng **bắt buộc** cho phép rich text, cần thư viện sanitizer HTML được duy trì và cấu hình allowlist tag/attribute/URL protocol theo sản phẩm, ví dụ một thư viện hỗ trợ môi trường trình duyệt phù hợp:

```js
// Ví dụ mang tính minh họa: DOMPurify phải được cài và khởi tạo
// theo môi trường trình duyệt/DOM đang dùng.
const safeHtml = DOMPurify.sanitize(userRichText, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
});
richTextContainer.innerHTML = safeHtml;
```

**Phạm vi của cách làm này chỉ là HTML rich text trong một ngữ cảnh đã đánh giá.** Cần cấu hình và kiểm thử chính sách URL cho thẻ `a`, dùng bản thư viện phù hợp, tránh tiếp tục biến đổi kết quả theo cách đưa cấu trúc nguy hiểm trở lại và xem xét các kiểm soát bổ sung như CSP/Trusted Types khi thích hợp. Không tự viết sanitizer HTML bằng regex thay vài thẻ; ngữ pháp HTML và cách trình duyệt phân tích rất phức tạp.

### 5.2. Hàm tên “sanitize” không phải bằng chứng an toàn

```js
function sanitize(value) {
  return String(value).replaceAll("'", '');
}

const sql = "SELECT * FROM users WHERE name = '" + sanitize(req.query.name) + "'";
db.query(sql);
```

Đoạn mã trên **không phải giải pháp SQL injection đúng**. Việc xóa dấu nháy có thể làm mất dữ liệu hợp lệ và không tạo bảo đảm an toàn chung cho cú pháp SQL, encoding, driver và các trường hợp khác. Khi gặp mã này, rule SAST không nên coi mọi lời gọi tên `sanitize` là **sanitizer/barrier** đối với SQL.

Thực hành tốt hơn là:

```js
const name = req.query.name;
if (typeof name !== 'string' || name.length > 100) {
  throw new Error('Invalid name');
}
await db.query('SELECT * FROM users WHERE name = $1', [name]);
```

Ở đây, **validation** kiểm tra hợp đồng kiểu/độ dài; **tham số hóa của driver PostgreSQL `pg`** tách dữ liệu khỏi cú pháp câu SQL. Đó là hai biện pháp bổ sung, không phải một phép làm sạch ký tự theo cách thủ công.

## 6. Mã hóa đầu ra: encoding đúng vị trí là gì?

**Output encoding** biến các ký tự có ý nghĩa cú pháp đối với **ngữ cảnh đầu ra** thành dạng biểu diễn khiến chúng được xử lý như dữ liệu. Ngữ cảnh quan trọng vì HTML text, HTML attribute, URL, JavaScript, CSS và SQL có **quy tắc giải mã khác nhau**.

### 6.1. Văn bản HTML

Nếu muốn hiển thị chuỗi `<b>Xin chào</b>` đúng như chữ do người dùng gõ, template engine có autoescape hoặc DOM `textContent` sẽ đảm bảo dấu `<`/`>` không bị phân tích thành thẻ HTML. Với template, phải phân biệt cú pháp **escape mặc định** và cú pháp **raw HTML** của thư viện đang dùng; không tự giả định mọi template engine đều tự động encode.

Ví dụ minh họa với EJS khi cấu hình template phù hợp:

```ejs
<p>Tên hiển thị: <%= user.displayName %></p>
```

EJS `<%=` xuất nội dung có HTML escaping; ngược lại, `<%-` xuất nội dung không escape nên chỉ phù hợp cho HTML **đã được kiểm soát đúng chính sách và ngữ cảnh**. Quy tắc SAST có thể cảnh báo chỗ dùng raw output với dữ liệu không tin cậy, nhưng cần xem liệu dữ liệu đã qua một HTML sanitizer được đánh giá hay chưa.

### 6.2. Thuộc tính HTML và URL

Một giá trị đặt trong **thuộc tính được bao dấu nháy** cần encoding tương ứng với HTML attribute. Nếu giá trị thuộc tính là URL, còn phải kiểm tra **giao thức và nguồn đích** phù hợp, vì encode ký tự HTML không loại bỏ một URL có scheme nguy hiểm hoặc một trang đích không được cho phép.

Ví dụ dùng DOM API, tránh dựng markup bằng nối chuỗi:

```js
function createDocumentationLink(rawPath) {
  // Chỉ chấp nhận đường dẫn tương đối nội bộ dạng /docs/... theo hợp đồng.
  if (typeof rawPath !== 'string' || !rawPath.startsWith('/docs/')) {
    throw new Error('Invalid documentation path');
  }

  const base = new URL('https://example.test/');
  const url = new URL(rawPath, base);
  if (url.origin !== base.origin || !url.pathname.startsWith('/docs/')) {
    throw new Error('Outside allowed location');
  }

  const anchor = document.createElement('a');
  anchor.href = url.href;
  anchor.textContent = 'Xem tài liệu';
  return anchor;
}
```

Đây là **ví dụ minh họa policy URL nội bộ**; `example.test` là domain thử nghiệm. Khi áp dụng thật phải định nghĩa chính xác xử lý redirect, path segment, percent encoding, đường dẫn chỉ có `/docs/` và cách phục vụ nội dung, thay vì coi `startsWith()` là đủ cho mọi chính sách truy cập. `encodeURIComponent()` hữu ích khi đưa **một thành phần** vào URL nhưng không tự xác minh rằng URL cuối cùng trỏ tới đích được phép.

### 6.3. Ngữ cảnh JavaScript, CSS và dữ liệu nhúng vào trang

Không đưa chuỗi không tin cậy trực tiếp vào mã JavaScript inline hoặc CSS bằng cách thay một vài ký tự. Trong ứng dụng hiện đại, nên tách **mã cố định** khỏi **dữ liệu** qua API/JSON/DOM:

```js
// Không tạo script bằng cách nối chuỗi do client gửi.
const heading = document.querySelector('#title');
heading.textContent = responseFromApi.title;

// Cũng tránh dùng chuỗi không tin cậy làm HTML:
// heading.innerHTML = responseFromApi.title;
```

Khi phải nhúng dữ liệu JSON vào HTML lúc render server, cần giải pháp **serialization/escaping dành riêng cho ngữ cảnh script trong HTML** của framework; chỉ `JSON.stringify()` rồi nối vào `<script>...</script>` chưa phải bảo đảm an toàn hoàn chỉnh vì còn ranh giới cú pháp HTML. Với CSS, dùng API cung cấp thuộc tính/giá trị đã giới hạn (ví dụ màu trong allowlist), tránh nhận cả đoạn CSS tùy ý. **CSP** và **Trusted Types** có thể giảm tác động của một số lỗi XSS nhưng không thay thế encoding và việc tránh các sink nguy hiểm.

### 6.4. Vì sao “encode tất cả khi nhận input” gây vấn đề?

Giả sử tên khách hàng là `A & B`. Nếu lưu vào DB thành `A &amp; B` vì muốn hiển thị lên HTML, những đầu ra khác như PDF, JSON API, email plain text có thể hiển thị sai, và việc template tiếp tục encode có thể tạo `&amp;amp;`. Tốt hơn là **lưu dữ liệu có cấu trúc và ý nghĩa nghiệp vụ**, áp dụng phép encode thích hợp **tại lúc đi vào đích hiển thị**.

Không nên giải mã HTML một giá trị lấy từ DB rồi đưa thẳng vào `innerHTML` để “sửa lỗi hiển thị”; việc làm đó có thể đưa cú pháp nguy hiểm trở lại. Nếu cần hỗ trợ rich text, định nghĩa rõ **dữ liệu được phép lưu**, **định dạng được phép hiển thị** và vị trí sanitize/encode theo một pipeline nhất quán.

## 7. Chọn biện pháp theo sink, không theo tên hàm

Một câu hỏi quan trọng trong SAST là **dữ liệu đi đến đâu**. Cùng một chuỗi có thể an toàn cho đích này nhưng không an toàn cho đích khác.

| Sink / ngữ cảnh | Kiểm soát ưu tiên | Vai trò bổ sung của validation | Ví dụ không đủ |
| --- | --- | --- | --- |
| **SQL value** | Truy vấn tham số hoặc API ORM có bind parameter thực sự | Kiểu, miền dữ liệu, logic nghiệp vụ | Xóa `'`, HTML escape, nối chuỗi sau `trim()` |
| **SQL identifier** (cột, bảng, hướng sắp xếp) | Chọn từ **allowlist** rồi ánh xạ sang định danh được định nghĩa sẵn | Chỉ những trường/giá trị được phép | Bind parameter cho tên cột hoặc nối tên tùy ý |
| **HTML text** | Autoescape hoặc `textContent` | Độ dài, nội dung sản phẩm cho phép | `innerHTML` với input thô |
| **HTML rich text** | Sanitizer HTML allowlist được đánh giá, tích hợp đúng ngữ cảnh | Chính sách tag/attribute/URL, giới hạn kích thước | Regex xóa `<script>` rồi coi là an toàn |
| **HTML attribute** | Encoding đúng attribute và DOM API an toàn | Hạn chế tên thuộc tính, giá trị cho phép | Chỉ encode dấu `<` hoặc để attribute không có dấu nháy |
| **URL** | Parse URL, kiểm tra scheme/origin/đích; encode thành phần ở đúng vị trí | Allowlist domain, path, redirect và quyền tài nguyên | `encodeURIComponent` một URL bất kỳ rồi coi là an toàn |
| **JavaScript context** | Tránh nhúng input vào code; dùng JSON/API/DOM và serializer đúng bối cảnh | Kiểu dữ liệu/sơ đồ dữ liệu | HTML encoding chung hoặc chỉ `JSON.stringify` rồi nối script |
| **Shell command** | API truyền executable và **mảng tham số**, tránh shell; allowlist tùy chọn | Kiểu và miền giá trị, chặn flag nguy hiểm | `trim`, xóa một ký tự đặc biệt hoặc nối shell string |
| **Filesystem path** | Ánh xạ ID → file được phép; canonicalize rồi kiểm tra scope và quyền phù hợp | Tên file/ID, độ dài, định dạng | Chặn mỗi chuỗi `../` hoặc chỉ `path.normalize()` |
| **Phân quyền API** | Kiểm tra chủ thể, hành động, đối tượng, tenant, trạng thái tại server | Đảm bảo ID và input hợp lệ | UUID khó đoán, tên hàm `sanitize`, `isLoggedIn` |

### 7.1. Command injection: truyền đối số khác với ghép shell

Đoạn Node.js sau minh họa lựa chọn API an toàn hơn khi cần chạy một chương trình nội bộ với đầu vào được phép:

```js
import { execFile } from 'node:child_process';

const REPORT_TYPES = new Set(['daily', 'weekly']);

function exportReport(type, callback) {
  if (!REPORT_TYPES.has(type)) throw new Error('Unsupported report');
  execFile('/opt/app/bin/report-exporter', ['--type', type], {
    shell: false,
    timeout: 10_000,
  }, callback);
}
```

`execFile` với `shell: false` tránh dùng shell để diễn giải một chuỗi lệnh ghép tùy ý; **không bảo đảm mọi chương trình được gọi an toàn**. Bản thân executable có thể hiểu tham số dưới dạng flag hoặc đường dẫn nguy hiểm, nên vẫn cần allowlist, kiểm soát quyền tiến trình, timeout, giới hạn tài nguyên và test hành vi. Tránh kết luận một lệnh an toàn chỉ vì tham số đã qua `escapeHtml`.

### 7.2. SQL: data binding là cấu trúc an toàn, không phải phép “khử độc” giá trị

```js
// Có nguy cơ: giá trị client được nối vào cú pháp câu SQL.
const unsafeSql = "SELECT id FROM products WHERE name = '" + req.query.name + "'";
await db.query(unsafeSql);

// Phù hợp với node-postgres (pg): câu SQL và dữ liệu tách riêng.
await db.query(
  'SELECT id FROM products WHERE name = $1',
  [req.query.name]
);
```

Trong trường hợp thứ hai, dữ liệu người dùng **vẫn không tin cậy về mặt nghiệp vụ**; driver xử lý nó như **giá trị tham số**, không dùng nó để tạo cấu trúc SQL. Vẫn cần validation, giới hạn tài nguyên và phân quyền, nhưng không nên gắn cảnh báo SQL injection vào một đường dữ liệu chỉ vì nó đến `db.query` thông qua mảng `values`.

## 8. Vì sao thứ tự và số lần xử lý quan trọng?

Chuỗi đầu vào thường đi qua nhiều hệ: reverse proxy → web framework → service → DB → template. Mỗi tầng có thể thực hiện parse, decode, normalize, encode khác nhau. Nếu các tầng **không thống nhất biểu diễn**, attacker có thể tận dụng khoảng trống giữa “thứ được kiểm tra” và “thứ thực sự được sử dụng”.

### 8.1. Ví dụ kiểm tra khác dạng được sử dụng

Một tầng lọc có thể kiểm tra một đường dẫn **chưa giải mã**, rồi tầng sau giải mã và truy cập đối tượng khác. Nếu tầng đầu chỉ tìm một mẫu văn bản cụ thể thay vì kiểm tra **đường dẫn cuối cùng** trong phạm vi cho phép, việc kiểm tra không bao phủ hành vi thật.

Hướng phòng vệ:

1. Xác định rõ thành phần chịu trách nhiệm parse/decode/normalize input theo hợp đồng.
2. Từ chối biểu diễn lỗi hoặc mơ hồ trước khi chuyển qua các tầng tiếp theo.
3. Áp dụng validation và kiểm tra quyền trên **dạng mà sink thực sự sử dụng**.
4. Tránh biến đổi hoặc decode lần nữa sau khi đã ra quyết định mà không kiểm tra lại điều kiện liên quan.
5. Test cả biểu diễn chuẩn, biểu diễn khác tương đương và biểu diễn sai để phát hiện lệch hành vi giữa các tầng.

### 8.2. Double encoding và double decoding

Khi HTML text bị escape hai lần, người dùng nhìn thấy entity thay vì ký tự mong muốn. Khi dữ liệu đã được kiểm tra rồi lại **decode** trước khi đưa vào sink nhạy cảm, nội dung có thể thay đổi ý nghĩa mà phép kiểm tra ban đầu không bao phủ. Do đó phải theo dõi **đường dữ liệu, trình tự biến đổi và ngữ cảnh cuối**, không chỉ tìm xem có hàm `encode`/`decode` xuất hiện hay không.

### 8.3. Hậu kiểm dữ liệu đã xử lý

Một phép **chuẩn hóa** có thể làm hai input khác nhau trở thành cùng một ID; việc **cắt ngắn chuỗi** có thể thay đổi giá trị khóa; việc **loại bỏ ký tự** có thể tạo chuỗi rỗng hoặc tên trùng với dữ liệu đã có. Vì thế, khi business logic biến đổi input, cần kiểm tra lại các **bất biến** bị ảnh hưởng: độ dài, miền, tính duy nhất, quyền và ràng buộc dữ liệu.

## 9. SAST nhận diện validation, normalization và sanitizer như thế nào?

Các công cụ SAST thường bắt đầu từ **AST và mẫu cú pháp**, đôi khi xây đồ thị **luồng dữ liệu/taint** để xem input di chuyển qua các hàm. Khi một finding nêu đường từ HTTP input đến HTML `innerHTML`, SQL text hoặc shell command, công cụ cần biết ở giữa có **barrier phù hợp với sink đó** hay không.

### 9.1. Source, sink, propagator và sanitizer/barrier

```mermaid
flowchart LR
    S[Source: req.query.name] --> P[Propagation: gán biến, hàm]
    P --> V[Validation: độ dài và kiểu]
    V --> T{Biện pháp phù hợp với sink?}
    T -->|Không| U[Sink: nội dung HTML không encode]
    T -->|Có| E[Encoding / API DOM an toàn]
    E --> O[Hiển thị dưới dạng dữ liệu]
```

**Validation không mặc định cắt taint.** Ví dụ, `name.length < 80` là điều kiện đầu vào hữu ích nhưng chưa biến `name` thành HTML an toàn. Ngược lại, khi input được đưa qua `textContent`, sink này không diễn giải nó thành HTML. Một rule mô hình `.textContent` như HTML execution sink có thể gây cảnh báo sai.

Tương tự, một sanitizer HTML **không phải** sanitizer cho SQL; một wrapper `db.query(sql, values)` có thể an toàn đối với giá trị tham số nhưng không an toàn nếu SQL text được tạo bằng nối chuỗi. Quy tắc và mô hình cần phân biệt **vị trí đối số** và **hợp đồng API**.

### 9.2. Ví dụ quy tắc Semgrep theo cấu trúc

Quy tắc minh họa tìm lời gán trực tiếp vào `innerHTML` trong JavaScript/TypeScript:

```yaml
rules:
  - id: project.javascript.innerhtml-assignment-review
    languages: [javascript, typescript]
    severity: WARNING
    message: "Rà soát dữ liệu gán vào innerHTML; ưu tiên textContent hoặc sanitizer HTML phù hợp."
    pattern: $ELEMENT.innerHTML = $VALUE
```

Ví dụ đoạn mã để thử:

```js
function unsafeRender(element, data) {
  element.innerHTML = data; // Rule nên đánh dấu cần xem xét.
}

function textOnlyRender(element, data) {
  element.textContent = data; // Không khớp mẫu innerHTML ở trên.
}

function richTextRender(element, htmlFromReviewedSanitizer) {
  element.innerHTML = htmlFromReviewedSanitizer;
  // Có thể vẫn khớp: cần kiểm tra sanitizer và nguồn dữ liệu.
}
```

Đây là **rule cảnh báo theo cấu trúc**, không phải bằng chứng mọi lời gán `innerHTML` đều có XSS. Nó có thể tạo **false positive** nếu dữ liệu là literal đáng tin hoặc đã được sanitizer HTML đúng cách; cũng có thể bỏ sót các cách tạo DOM/HTML nguy hiểm khác hoặc dữ liệu qua wrapper. Rule thật nên có bộ test và phạm vi áp dụng phù hợp framework của dự án.

Ví dụ thao tác local khi đã lưu quy tắc vào `.semgrep/security.yml` trong một repository thử nghiệm:

```bash
semgrep scan --config .semgrep/security.yml src/
```

Lệnh là hướng dẫn minh họa, không phải bước đã chạy trên repository trong bài. Độ chính xác và cú pháp rule cần xác minh bằng Semgrep phiên bản được chọn, cùng các ca thử đã biết.

### 9.3. Khi nào cần Semgrep taint hoặc CodeQL data flow?

Quy tắc cấu trúc chỉ biết có `.innerHTML = ...`, không nhất thiết biết `$VALUE` đến từ HTTP request hay đã qua sanitizer. Với code nhiều tầng:

```js
function prepareTitle(req) {
  return req.query.title.trim();
}

function showTitle(req, target) {
  const title = prepareTitle(req);
  target.innerHTML = title;
}
```

Phân tích liên hàm phải nối `req.query.title` qua giá trị trả về của `prepareTitle` đến sink `innerHTML`. `trim()` **không làm an toàn HTML**, vì vậy không được coi là barrier. Có thể dùng **Semgrep taint mode** với source/sink và phạm vi hỗ trợ phù hợp, hoặc **CodeQL data flow/taint** có mô hình riêng cho JavaScript/TypeScript và API đang dùng.

Trong CodeQL, cơ sở dữ liệu phân tích mã và truy vấn có thể theo đường từ source tới sink qua nhiều hàm. Một mô hình tốt cần nhận ra HTML escaping/sanitizer phù hợp, nhưng đừng đánh dấu các hàm `trim`, `normalize`, `replaceAll` thành sanitizer toàn cục. Phân tích tĩnh có giới hạn: dynamic calls, framework wrappers, dữ liệu ở runtime và cấu hình có thể khiến đường dữ liệu không được mô hình đầy đủ.

### 9.4. Đánh giá sanitizer trong quy tắc SAST

Trước khi khai báo một hàm là sanitizer/barrier, hãy trả lời:

1. Hàm đó **bảo vệ chống loại nguy cơ nào**: SQL injection, HTML XSS, path traversal hay URL protocol?
2. Nó áp dụng ở **ngữ cảnh cụ thể nào**: HTML text, attribute, rich text, SQL text hay SQL value?
3. Kết quả có bị **decode hoặc biến đổi tiếp** sau khi được xử lý không?
4. Có giới hạn **phiên bản thư viện, cấu hình allowlist hoặc môi trường browser/server** nào không?
5. Có test khẳng định với **dữ liệu bình thường**, **dữ liệu biên** và **dữ liệu không được phép** hay chưa?

Nếu chưa trả lời được, nên đánh dấu **needs review** thay vì coi mọi luồng đi qua một hàm tên `sanitize` là an toàn. Điều này giúp tránh một trong những nguồn false negative nguy hiểm nhất: **mô hình sanitizer quá rộng**.

## 10. Đọc cảnh báo SAST và phân loại false positive

Một finding chỉ cung cấp bằng chứng theo **quy tắc và mô hình công cụ đang chạy**. Quy trình xác minh nên tách vấn đề **mã nguồn có đường dữ liệu nguy hiểm hay không** khỏi **đường đó có thể bị khai thác trong hệ thống triển khai hay không**.

| Quan sát | Câu hỏi xác minh | Kết luận nên tránh |
| --- | --- | --- |
| Có `validateInput()` trước `db.query` | Validation kiểm tra gì? SQL text được tạo bằng nối chuỗi hay bind parameter? | “Có validate nên chắc chắn không SQL injection” |
| Có `normalize('NFC')` | Chuẩn hóa vì quy tắc dữ liệu nào? Sink có biện pháp bảo vệ riêng không? | “Unicode đã normalize nên không có XSS” |
| Có hàm `escapeHtml()` | Dùng trong HTML text hay HTML attribute/script/CSS? Có encode trùng hoặc decode sau đó? | “Escape HTML là an toàn cho mọi ngữ cảnh” |
| Có `DOMPurify.sanitize` trước `innerHTML` | Bản thư viện, cấu hình, dữ liệu và bước biến đổi tiếp theo có phù hợp không? | “Bất kỳ lời gọi sanitizer nào cũng là barrier tuyệt đối” |
| Có `encodeURIComponent` trước redirect | URL cuối cùng có kiểm tra scheme/origin/allowlist không? | “Đã URL encode nên không thể open redirect” |
| Đã kiểm tra `orderId` là UUID | Có kiểm tra chủ sở hữu/tenant và quyền hành động không? | “ID hợp lệ nên không có BOLA” |
| ZAP không thấy XSS | ZAP có đến đúng endpoint, trạng thái và phiên không? Có thử đúng ngữ cảnh đầu ra không? | “Không alert tức là quy tắc SAST báo sai” |

### 10.1. Tình huống A: cảnh báo XSS đúng

```js
app.get('/hello', (req, res) => {
  res.send(`<h1>${req.query.name}</h1>`);
});
```

Nếu `req.query.name` được dùng trực tiếp trong HTML response, đây là một đường đầu vào không tin cậy tới HTML output không encode, cần khắc phục. Có thể dùng template autoescape đúng ngữ cảnh hoặc mã hóa HTML text ở thời điểm render; nếu chỉ muốn trả JSON, sử dụng response JSON đúng kiểu và không chuyển tiếp chuỗi thành `innerHTML` ở frontend.

### 10.2. Tình huống B: có validation nhưng vẫn cần output encoding

```js
app.get('/hello', (req, res) => {
  const name = req.query.name;
  if (typeof name !== 'string' || name.length > 80) {
    return res.sendStatus(400);
  }
  res.send(`<h1>${name}</h1>`);
});
```

Kiểm tra **kiểu và độ dài** làm dữ liệu phù hợp hơn với giao diện nhưng **không loại bỏ khả năng các ký tự HTML có ý nghĩa cú pháp**. Nếu một rule SAST coi việc kiểm tra `.length` là sanitizer cho HTML, đó là mô hình không an toàn. Khi sửa, giữ validation và thêm output encoding/render an toàn.

### 10.3. Tình huống C: code dùng cơ chế hiển thị an toàn

```js
const title = responseFromApi.title;
document.querySelector('#title').textContent = title;
```

Ở ngữ cảnh **text node** này, dữ liệu được đặt qua `textContent`, không qua HTML parser. Nếu rule phát cảnh báo XSS chỉ vì dữ liệu không tin cậy được đưa vào DOM, cần xác minh xem công cụ có nhầm sink hay không. Nhưng không suy rộng rằng mọi lời sử dụng `responseFromApi.title` đều an toàn; cùng giá trị có thể đi đến một sink khác như `innerHTML`.

### 10.4. Tình huống D: vừa được tham số hóa vừa thiếu quyền

```js
app.get('/orders/:id', requireAuthenticated, async (req, res) => {
  const result = await db.query(
    'SELECT id, customer_id, total FROM orders WHERE id = $1',
    [req.params.id]
  );
  res.json(result.rows[0] ?? null);
});
```

Đoạn truy vấn sử dụng **tham số**, vì vậy không có dấu hiệu SQL injection do nối ID vào SQL text ở vị trí này. Nhưng route có thể mắc **BOLA/IDOR** vì truy vấn không kiểm tra đơn hàng thuộc người gọi hoặc tenant đúng quyền. Một mô hình SAST chỉ tìm SQL injection không bảo đảm phát hiện lỗi phân quyền; cần kiểm thử với hai danh tính và đối tượng xác định.

## 11. Kiểm chứng runtime với ZAP và kiểm thử API

Semgrep và CodeQL xem mã, luồng dữ liệu và các mẫu nguy hiểm. **DAST bằng OWASP ZAP** kiểm tra ứng dụng đang chạy thông qua HTTP request/response, có thể bổ sung bằng chứng cho một số vấn đề XSS, injection và cấu hình. Nhưng kết quả phụ thuộc vào đường dẫn đã khám phá, phiên đăng nhập, trạng thái, dữ liệu và phạm vi được phép kiểm thử.

Ví dụ: Semgrep phát hiện route đưa `req.query.name` vào HTML response. Để xác minh, thiết lập **lab/staging có dữ liệu giả**, truy cập route được phép, quan sát Content-Type, response thực tế và cách frontend sử dụng nó. Passive scan có thể ghi nhận một số vấn đề từ lưu lượng quan sát; active scan gửi request thử nghiệm và phải được cấu hình **phạm vi, cường độ, tài khoản và quyền chạy** cụ thể.

Khi kiểm tra XSS, không chỉ cần xem server trả chuỗi gì: XSS có thể phát sinh ở frontend khi `textContent` bị thay bằng `innerHTML`, hoặc ở một template khác khi dữ liệu được đưa vào thuộc tính/script. ZAP không cảnh báo **không chứng minh** mọi đường DOM, role và state đã được kiểm tra.

### 11.1. Bộ test an toàn để xác minh hành vi

| Test ID | Giả thuyết | Thao tác trong môi trường được phép | Kết quả mong đợi |
| --- | --- | --- | --- |
| `VAL-01` | API chỉ chấp nhận quantity trong miền | Gửi số nguyên hợp lệ, số âm, số quá lớn, kiểu sai | Chấp nhận đúng miền, từ chối dữ liệu khác có kiểm soát |
| `NORM-01` | ID có quy tắc Unicode/định dạng nhất quán | So sánh những biểu diễn hợp lệ tương đương theo đặc tả | Không tạo đối tượng/định danh mơ hồ hoặc kiểm tra khác nhau giữa các tầng |
| `HTML-01` | Văn bản người dùng không được diễn giải thành HTML | Lưu và hiển thị chuỗi chứa ký tự `<`, `>`, `&`, dấu nháy | Hiển thị đúng như chữ, không tạo thêm DOM ngoài thiết kế |
| `RICH-01` | Rich text chỉ có tag/attribute được duyệt | Gửi nội dung với tag hợp lệ và tag/attribute không được phép | Nội dung hợp lệ giữ đúng định dạng, phần bị cấm được xử lý theo policy |
| `SQL-01` | Giá trị đầu vào không thành cú pháp SQL | Thử input chứa ký tự đặc biệt hợp lệ và kiểm tra dữ liệu | Truy vấn tham số hoạt động, không biến đổi cấu trúc SQL |
| `PATH-01` | Người dùng không đọc file ngoài danh mục | Yêu cầu ID/file không có trong allowlist | Bị từ chối; không tiết lộ đường dẫn/tệp ngoài scope |
| `AUTHZ-01` | Validation ID không thay thế phân quyền | A đọc bản ghi A, B yêu cầu cùng bản ghi | A thành công, B bị từ chối và không thấy dữ liệu A |

Không dùng dữ liệu thật hoặc quét chủ động trên production mà không có phạm vi và quyền. Đối với phép kiểm tra có khả năng thay đổi trạng thái, cần fixture có thể đặt lại và đối chiếu dữ liệu trước/sau. Không nên tạo tải lớn hoặc kích hoạt dịch vụ thanh toán/email thật để chứng minh một giả thuyết bảo mật.

## 12. Đưa quy tắc và kiểm thử vào CI/CD

Khi repository có một quy tắc nội bộ tìm `innerHTML` hoặc nối chuỗi SQL, nên chạy và kiểm thử nó **trên máy lập trình viên**, sau đó lặp lại trong CI trên commit xác định. Bước staging bổ sung kiểm chứng runtime khi cần.

```text
Lập trình viên / pull request
    ├─ Unit tests: validation, normalize/canonicalize, policy
    ├─ Rule tests: mẫu SAST đúng/sai, sanitizer theo ngữ cảnh
    └─ Semgrep: quy tắc cấu trúc và taint phù hợp
                  │
                  ▼
CI trên commit xác định
    ├─ Kiểm tra parser/extractor/ruleset, version và phạm vi mã
    ├─ Semgrep + CodeQL: đường source → sink
    ├─ Phân loại finding mới, kiểm tra regression test
    └─ Build artifact để triển khai staging
                  │
                  ▼
Staging/lab có quyền và dữ liệu giả
    ├─ Kiểm thử API: validation + quyền + trạng thái
    ├─ ZAP: quét HTTP/HTML/đường đi được phép
    └─ Đọc bằng chứng, sửa lỗi và chạy xác nhận
```

### 12.1. Ví dụ bộ test dành cho rule `innerHTML`

Khi chạy một quy tắc Semgrep theo cấu trúc, cần biết ca nào **phải được nhận diện**, ca nào **không thuộc phạm vi**, và ca nào dễ gây cảnh báo sai:

| Ca | Mã minh họa | Kỳ vọng với rule cú pháp ở mục 9 |
| --- | --- | --- |
| Dương tính | `element.innerHTML = req.query.name` | Có finding để điều tra dữ liệu không tin cậy |
| Dương tính cấu trúc | `node.innerHTML = value` | Có finding dù tên biến khác |
| Âm tính | `element.textContent = value` | Không khớp rule `innerHTML` |
| Có thể false positive | `element.innerHTML = '<strong>OK</strong>'` | Rule vẫn có thể báo dù là hằng đáng tin |
| Sanitizer có điều kiện | `element.innerHTML = DOMPurify.sanitize(value)` | Rule cú pháp có thể báo; phân tích ngữ cảnh sanitizer và cấu hình |
| Bỏ sót | Một wrapper bên trong thư viện tự gán `innerHTML` | Không thể đảm bảo rule ứng dụng quét được mã ngoài phạm vi |

Điều này **không phải** bộ test chứng minh trình duyệt có thể bị XSS; nó kiểm tra **mức bao phủ và độ chính xác của quy tắc**. Khi phát hiện và sửa lỗ hổng thật, thêm test ứng dụng xác nhận cách hiển thị hoặc xử lý dữ liệu theo hợp đồng bảo mật.

### 12.2. Mẫu báo cáo finding có thể truy vết

```text
Rule ID: project.javascript.innerhtml-assignment-review
Commit / branch / build: ...
Engine, version và rule set: Semgrep ... / CodeQL ...
Source: dữ liệu đi vào từ đâu, đối tượng nào có thể điều khiển
Transformations: parse, normalize, validate, sanitize/encode ở đâu
Sink/context: HTML text, raw HTML, SQL text, parameter, URL, command...
Evidence: vị trí dòng, đường data flow, test dương/âm liên quan
Current protection: tên API, cấu hình và lý do biện pháp phù hợp
Classification: confirmed | needs review | false positive | not tested
Risk: tài sản, quyền truy cập, tác động và giả định còn thiếu
Fix, owner, retest: commit sửa, người phụ trách, lần quét/xác minh
```

Nếu một cảnh báo đã được xác nhận là false positive, cần lưu **lý do và bằng chứng**, tinh chỉnh rule hoặc suppression **phạm vi hẹp** với người duyệt và lịch rà soát. Nếu một lỗ hổng có thật nhưng chưa sửa được, đó là **rủi ro tồn đọng**, không được gọi là false positive.

### 12.3. Quy định quality gate

Chặn merge hoặc phát hành theo chính sách khi **kiểm soát bảo mật trọng yếu thất bại**, chẳng hạn test phân quyền A/B thất bại, dữ liệu không tin cậy đi thẳng vào SQL text đã xác nhận hoặc đầu ra HTML chưa được bảo vệ đúng ngữ cảnh. Các rule thô như “mọi gán `innerHTML`” nên được tinh chỉnh hoặc dùng để **yêu cầu review**, không mặc định coi mọi warning có mức độ nghiêm trọng ngang nhau.

Nếu công cụ không parse được file, CodeQL trích xuất thiếu module hoặc job tải rule thất bại, trạng thái đúng là **analysis incomplete**. “0 findings” chỉ có nghĩa không có kết quả khớp trong **phạm vi, phiên bản và quy tắc đã chạy**, không chứng minh mọi input/output đều an toàn.

## 13. Bài tập thực hành tổng hợp

**Bối cảnh:** một API cho phép người dùng tạo tên báo cáo, sắp xếp theo trường được chọn, xuất nội dung HTML và tải file báo cáo. Các đoạn mã dưới đây là mô phỏng để thực hành đọc logic kiểm soát.

### Bài 1. Gọi tên đúng thao tác

Hãy phân loại từng dòng theo chức năng chính:

```js
// (A)
if (!Number.isInteger(quantity) || quantity < 1 || quantity > 50) throw new Error();

// (B)
const canonicalName = inputName.normalize('NFC');

// (C)
const cleanRichText = DOMPurify.sanitize(editorHtml);

// (D)
titleElement.textContent = apiResponse.title;

// (E)
await db.query('SELECT id FROM users WHERE email = $1', [email]);
```

**Đáp án tham khảo:** (A) validation; (B) normalization Unicode; (C) sanitization HTML theo cấu hình; (D) dùng DOM API an toàn để hiển thị text, tránh HTML parsing và nhu cầu raw HTML; (E) SQL parameterization, tức **cơ chế riêng của sink**, không nên gọi đơn thuần là validation hay output encoding HTML.

### Bài 2. Có thể bỏ bước nào?

Cho route:

```js
app.get('/reports/:id', requireAuthenticated, async (req, res) => {
  const id = req.params.id.trim();
  if (!/^[A-Z0-9-]{3,32}$/.test(id)) return res.sendStatus(400);
  const result = await db.query('SELECT * FROM reports WHERE id = $1', [id]);
  return res.json(result.rows[0] ?? null);
});
```

**Câu hỏi:** route đã đủ an toàn chưa? Có thể bỏ kiểm tra quyền hay không vì `id` đã trim, validate và truy vấn tham số?

**Đáp án:** chưa thể kết luận. `trim` là biến đổi định dạng, regex kiểm tra hợp lệ ID, query tham số ngăn giá trị ID tạo cú pháp SQL. Nhưng route chưa cho thấy **phân quyền cấp tài nguyên**: phải kiểm tra báo cáo thuộc người dùng/tenant nào và người gọi có quyền đọc hay không. Ngoài ra `req.params.id` cần xác minh kiểu theo framework đang dùng và hợp đồng dữ liệu. Không thể suy ra authorization từ validation.

### Bài 3. Tìm cảnh báo sai do sai ngữ cảnh

Một rule SAST tuyên bố: “Mọi input đi qua `escapeHtml` là an toàn; không cần cảnh báo khi nó đi tới SQL hoặc URL”. Hãy nêu hai lỗi trong thiết kế rule.

**Đáp án:** thứ nhất, `escapeHtml` dành cho ngữ cảnh HTML và không phải SQL parameterization, vì vậy không thể coi là sanitizer cho SQL. Thứ hai, HTML encoding không kiểm tra scheme/origin hoặc chính sách URL; URL còn cần parse và kiểm tra đích, encode thành phần đúng chỗ. Tuyên bố sanitizer toàn cục tạo nguy cơ **false negative** cho ít nhất hai loại sink.

### Bài 4. Thiết kế test cho dữ liệu hiển thị

Một website lưu tên sản phẩm, hiển thị tên ở trang HTML, trong URL liên kết và trong báo cáo CSV. Hãy đề xuất ba kiểm tra khác nhau.

**Đáp án tham khảo:** ở trang HTML, kiểm tra framework autoescape hoặc `textContent` làm ký tự đặc biệt hiển thị như chữ; ở URL, kiểm tra giá trị được encode **theo thành phần**, URL cuối tuân thủ scheme/origin/path policy; ở CSV, kiểm tra cách xuất dữ liệu của ứng dụng tiêu thụ CSV, gồm chính sách xử lý giá trị có thể bị ứng dụng bảng tính diễn giải như công thức. Một encoder HTML duy nhất không giải quyết cả ba ngữ cảnh.

### Bài 5. Lập kế hoạch kiểm thử SAST/DAST

Cho ba thay đổi trong pull request: (1) thêm `innerHTML`, (2) đổi truy vấn DB sang dùng `values` của `pg`, (3) thêm `path.normalize` cho API tải file. Hãy chọn việc cần review trước phát hành.

**Đáp án tham khảo:** (1) dùng Semgrep cảnh báo cấu trúc, rà source→sink và kiểm tra liệu textContent hoặc sanitizer HTML phù hợp hơn; test runtime trên staging khi cần. (2) kiểm tra SQL text cố định, vị trí bind parameter, validation và quyền đọc/ghi; không đánh đồng mọi đường data flow tới `db.query` là injection. (3) kiểm tra file ID/đường dẫn thuộc allowlist, canonicalize và xác minh file đích thực không vượt phạm vi, symlink và quyền hệ thống; không coi `path.normalize` là đủ. Cả ba cần test hồi quy và bằng chứng riêng theo ngữ cảnh.

## 14. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Validation làm input an toàn cho mọi sink.” | Validation xác nhận **hợp đồng dữ liệu**; vẫn cần bảo vệ theo ngữ cảnh dùng dữ liệu. |
| “Normalize là remove nguy hiểm.” | Chuẩn hóa làm **thống nhất biểu diễn**, không tự bảo đảm chống injection. |
| “Sanitizer nào cũng chặn taint.” | Chỉ một sanitizer **đúng mục tiêu và ngữ cảnh** mới có thể được mô hình là barrier tương ứng. |
| “HTML escape xử lý luôn SQL injection.” | SQL cần tham số hóa hoặc phương pháp xây truy vấn được bảo vệ đúng cách. |
| “Đã `encodeURIComponent` thì URL chắc chắn được phép.” | URL còn yêu cầu kiểm tra scheme, origin, path, redirect và quyền tài nguyên. |
| “Đã chặn `../` thì không thể path traversal.” | Cần kiểm tra đối tượng đường dẫn được chuẩn hóa, symlink/TOCTOU và quyền thực tế; ưu tiên allowlist. |
| “Luôn lưu dữ liệu HTML-encoded trong DB.” | Thường nên giữ dữ liệu nghiệp vụ và encode **tại output sink**; rich text có chính sách riêng. |
| “Đã dùng `textContent` thì mọi thao tác với giá trị ấy an toàn.” | Chỉ cách dùng ở **text node đó** là an toàn đối với việc diễn giải HTML; sink khác cần biện pháp khác. |
| “Không có finding SAST là code đã an toàn.” | Cần xác minh scope, ruleset, parser, flow model và kiểm thử runtime/logic nghiệp vụ. |
| “Có đăng nhập là được xem mọi ID hợp lệ.” | **Xác thực khác phân quyền**; quyền phải được thực thi cho chủ thể, hành động và đối tượng. |

## 15. Checklist dành cho người viết quy tắc SAST

- [ ] Đã mô tả **lỗ hổng cần tìm** và ngữ cảnh sink thay vì chỉ tìm tên hàm chứa chữ `sanitize`?
- [ ] Đã xác định **source** không tin cậy và điều kiện để attacker điều khiển dữ liệu chưa?
- [ ] Đã phân biệt **SQL text với SQL value**, HTML text với raw HTML, và URL component với URL hoàn chỉnh?
- [ ] Đã kiểm tra đúng vai trò của validation, normalization, sanitization và encoding trong từng data flow?
- [ ] Đã xác định có parse/decode/normalize **sau phép kiểm tra** khiến dữ liệu đổi ý nghĩa không?
- [ ] Đã xem xét đường dữ liệu qua biến, hàm, wrapper, promise và thư viện mà rule có thể không nhận diện?
- [ ] Nếu khai báo một sanitizer/barrier, đã có bằng chứng nó an toàn **cho sink cụ thể** và trong phiên bản/config thực tế chưa?
- [ ] Đã thử các ca **dương tính, âm tính, dữ liệu biên, cảnh báo sai và tình huống bỏ sót** chưa?
- [ ] Đã phân biệt rủi ro **XSS/SQL injection/path traversal** với **BOLA/IDOR** thay vì sử dụng một phép `validate` chung cho tất cả?
- [ ] Kết quả Semgrep/CodeQL có gắn commit, rule ID, đường mã và trạng thái xác minh không?
- [ ] Các nghi vấn cần kiểm chứng runtime đã có kế hoạch API/DAST bằng ZAP trên **môi trường được phép** chưa?
- [ ] Có kiểm thử hồi quy, người phụ trách và tiêu chí quality gate rõ ràng trước khi chặn merge/phát hành không?

**Điểm cốt lõi:** **kiểm tra hợp lệ** trả lời “dữ liệu có đúng hợp đồng không?”; **chuẩn hóa** trả lời “đang dùng cùng một cách biểu diễn chưa?”; **làm sạch** trả lời “nội dung đã tuân thủ chính sách của định dạng/ngữ cảnh này chưa?”; **mã hóa đầu ra** trả lời “dữ liệu có bị hiểu nhầm thành cú pháp khi đi vào đích hiển thị không?”. Kết hợp chúng với **SQL parameterization, API an toàn, kiểm soát đường dẫn và phân quyền** đúng chỗ mới tạo được bảo vệ hữu ích. Với DevSecOps, hiểu bốn khái niệm giúp viết và đọc quy tắc Semgrep/CodeQL chính xác, xác minh finding bằng ZAP hoặc kiểm thử API phù hợp và giảm cả cảnh báo sai lẫn lỗ hổng bị bỏ sót.
