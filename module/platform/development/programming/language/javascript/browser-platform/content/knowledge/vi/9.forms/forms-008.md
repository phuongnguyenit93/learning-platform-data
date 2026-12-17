# Mã hóa dữ liệu bằng URLSearchParams, JSON và multipart/form-data

> **Trọng tâm bài học:** Chọn biểu diễn body theo hợp đồng dữ liệu, rồi kiểm tra phép đọc lại của URLSearchParams, JSON và multipart/form-data. **Nguyên tắc cốt lõi:** Giữ riêng model, danh sách entry và cặp header–body; chỉ lượt còn sở hữu báo cáo mới được công bố kết quả sau khi chờ.

## Mục tiêu học tập

- Dự đoán cách giữ khóa lặp, dấu cộng và dấu cách khi dựng rồi parse URLSearchParams.
- Phân biệt kiểu number/Boolean của model với các giá trị chuỗi trong entry.
- Tạo body JSON hoặc FormData với Content-Type đúng trách nhiệm của adapter.
- Kiểm chứng model đọc lại, newline và boundary mà không gửi yêu cầu mạng.
- Tổ chức clone và đọc body để mỗi stream được tiêu thụ đúng một lần.
- Chặn kết quả cũ sau khi đổi mẫu, xóa báo cáo hoặc gỡ instance.

Một giao diện chọn kế hoạch học có thể bắt đầu bằng cùng một dữ liệu: mã chủ đề, số phút, các nhãn đã chọn và một ghi chú mẫu. Nhưng API nhận một danh sách trường dạng chuỗi không có cùng hợp đồng với API nhận một object JSON có kiểu. Chọn sai định dạng có thể làm mất nhãn thứ hai, biến false thành một chuỗi vẫn truthy, hoặc khiến phần thân không khớp Content-Type dù giao diện nhìn hoàn toàn đúng.

Bài này đi từ model JavaScript đến biểu diễn của body và phép đọc lại. Phạm vi là JavaScript trong trình duyệt, không dùng thư viện. Ví dụ hoàn chỉnh chỉ dùng dữ liệu hư cấu có sẵn, dựng Request và đọc body **ngay trong bộ nhớ**. Không có fetch, XMLHttpRequest, gửi biểu mẫu, tệp người dùng, lưu trữ hay chuyển dữ liệu ra ngoài. Việc dựng Request không tự thực hiện một yêu cầu mạng.

Bạn cần biết object, array, vòng lặp, Promise/async-await và cách gắn/gỡ listener cơ bản. Nhiệm vụ là giữ đúng ý nghĩa dữ liệu qua ba cách biểu diễn, không phải tìm một định dạng “tốt nhất cho mọi API”.

## 1. Tách model, danh sách trường, body và thao tác gửi

Hãy phân biệt bốn câu hỏi:

| Lớp | Câu hỏi | Ví dụ trong bài |
| --- | --- | --- |
| Model nghiệp vụ | Ứng dụng có ý nghĩa gì? | minutes là số nguyên, tags là mảng mã |
| Ánh xạ trường | Với định dạng này, mỗi giá trị đi vào đâu? | Một entry tag cho mỗi phần tử tags |
| Tuần tự hóa body | Các giá trị được biểu diễn thành gì? | Chuỗi URL encoded, văn bản JSON, các phần multipart |
| Vận chuyển | Ai thực sự gửi, tới đâu, với chính sách nào? | Không thực hiện trong phòng thử |

Một chuỗi có ký tự phần trăm không phải đã được mã hóa để giữ bí mật. JSON có cú pháp gọn không phải đã được xác nhận hợp lệ về nghiệp vụ. Một body multipart có boundary không phải một tệp ZIP. Cả ba định dạng đều cần hợp đồng giữa bên tạo và bên đọc; không định dạng nào thay thế quyền truy cập, kiểm tra dữ liệu hay chính sách bảo vệ thông tin.

Trong bài, dữ liệu chuẩn có hình dạng cố định:

```json
{
  "schemaVersion": 1,
  "topicId": "dom",
  "minutes": 25,
  "includeNotes": false,
  "tags": ["events", "forms"],
  "note": "Tiếng Việt + DOM & CSS\nDòng hai"
}
```

Ở đây:

- schemaVersion là số 1 để người đọc biết quy tắc phiên bản nào đang được áp dụng.
- topicId thuộc một tập mã cho trước, không phải nhãn trình bày.
- minutes là số nguyên từ 5 tới 120, không nhận chuỗi "25" trong model JSON.
- includeNotes là Boolean. false phải khác với việc thiếu trường.
- tags là mảng các mã duy nhất; thứ tự của mảng được giữ trong thí nghiệm.
- note là chuỗi mẫu. Hợp đồng của phòng thử coi CRLF, CR và LF là cùng một kiểu xuống dòng về mặt nội dung và quy về LF **ở bản model dẫn xuất**.

Quy tắc xuống dòng là quyết định cụ thể của ví dụ. Không được tự áp dụng cho một dữ liệu mà byte gốc có ý nghĩa, chẳng hạn nội dung cần kiểm tra chữ ký hoặc định dạng có quy tắc riêng. Việc giải mã “giống ý nghĩa” và giữ nguyên từng byte là hai mức yêu cầu khác nhau.

### Định dạng không tự quyết định schema

Danh sách trường cho hai định dạng thiên về biểu mẫu được quy định như sau:

| Tên entry | Số lượng | Giá trị dạng chuỗi |
| --- | --- | --- |
| schemaVersion | Đúng 1 | "1" |
| topicId | Đúng 1 | Một trong dom, events, forms |
| minutes | Đúng 1 | Chuỗi thập phân chuẩn của số nguyên trong miền |
| includeNotes | Đúng 1 | Chính xác "true" hoặc "false" |
| tag | Từ 0 tới 3 | Mỗi mã là một entry riêng |
| note | Đúng 1 | Chuỗi, cho phép rỗng |

Tên tags trong JSON và tag ở danh sách trường khác nhau có chủ đích: một bên là array, một bên là tên của các entry lặp. Bên đọc cần biết ánh xạ này. Không có quy tắc nền tảng tự biến tag thành tags hoặc tự biến một chuỗi ngăn bằng dấu phẩy thành mảng.

Không có entry tag nghĩa là mảng rỗng theo hợp đồng này. Entry note="" nghĩa là có trường với chuỗi rỗng. Nếu thiếu note hoàn toàn, bộ giải mã coi đó là lỗi cấu trúc, không tự bù dữ liệu rồi báo thành công.

## 2. URLSearchParams: danh sách cặp chuỗi có quy tắc escape

URLSearchParams làm việc với các cặp tên–giá trị. Nó có thể có nhiều cặp cùng tên, và có thể tuần tự hóa thành cú pháp application/x-www-form-urlencoded. Nó không phải một object chứa mọi kiểu JavaScript.

Dùng append cho trường lặp:

```js
const params = new URLSearchParams();
params.append("topicId", "dom");
params.append("tag", "events");
params.append("tag", "forms");
params.append("note", "DOM + CSS & API");

console.log(params.toString());
// topicId=dom&tag=events&tag=forms&note=DOM+%2B+CSS+%26+API

console.log(params.getAll("tag")); // ["events", "forms"]
console.log(params.get("note"));   // "DOM + CSS & API"
```

Dữ liệu đầu vào cho append là giá trị **chưa escape**. Dấu cách được biểu diễn bằng +; dấu cộng thật được escape thành %2B. Khi đọc bằng API, bạn nhận lại giá trị đã giải mã. Không thêm encodeURIComponent trước append, nếu không ký tự % vừa tạo có thể tiếp tục bị mã hóa ở lượt serialize sau. Xem [MDN: quy tắc percent encoding của URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams#percent_encoding).

### Constructor dạng chuỗi là thao tác parse

Khi truyền một chuỗi biểu diễn vào constructor, bạn đang yêu cầu nó giải mã cú pháp, không phải cất nguyên chuỗi làm một giá trị:

```js
const parsed = new URLSearchParams("note=A+B");
console.log(parsed.get("note")); // "A B"

const built = new URLSearchParams();
built.append("note", "A+B");
console.log(built.toString());   // "note=A%2BB"
```

Hai chuỗi A+B trong hai vị trí không có cùng vai trò. Ở dòng đầu, dấu + nằm trong cú pháp đã serialize; ở dòng sau, nó là dữ liệu gốc. Cách tránh nhầm là dùng API thêm từng cặp thay vì ghép thủ công tên và giá trị thành một chuỗi.

Một object record đơn giản có thể tiện cho trường đơn, nhưng không thay cho danh sách entry khi có khóa lặp. Việc đưa một array làm giá trị record không định nghĩa ra giao thức mảng cho API của bạn. Hãy dựng từng entry tag từ mảng; cách làm đó cũng dễ kiểm tra hơn.

### Chuỗi body khác với object body

Trong một Request POST:

- body là object URLSearchParams: nền tảng nhận diện kiểu và có thể thiết lập Content-Type tương ứng nếu bạn chưa đặt.
- body là kết quả params.toString(): đó chỉ là chuỗi. Không còn thông tin kiểu object để suy ra URL encoded; nếu không khai báo phù hợp, loại tự suy ra cho chuỗi là text/plain với UTF-8.

Đó là một lý do không nên tách bước stringify và gắn header ra hai nơi không cùng chịu trách nhiệm. Bảng chọn kiểu body của [Fetch Standard](https://fetch.spec.whatwg.org/#concept-bodyinit-extract) là nguồn chuẩn cho sự khác biệt này.

URLSearchParams không tự đưa dữ liệu lên thanh địa chỉ. Nó chỉ nằm trong URL khi mã của bạn hoặc cơ chế điều hướng đặt nó vào query. Phòng thử dùng nó làm body của Request trong bộ nhớ, không sửa location hay lịch sử trình duyệt. Với ứng dụng thật, chỉ đặt dữ liệu phù hợp vào query; đổi vị trí từ body sang URL là một quyết định khác với đổi cách serialize.

## 3. JSON: giữ cấu trúc và kiểu mà bạn đã thiết kế

JSON phù hợp khi hợp đồng yêu cầu object, array, Boolean và số. Đừng bắt đầu từ FormData rồi giả định mọi thứ sẽ tự có kiểu đúng. Bắt đầu từ model đã giải mã và kiểm tra:

```js
const model = {
  schemaVersion: 1,
  topicId: "dom",
  minutes: 25,
  includeNotes: false,
  tags: ["events", "forms"],
  note: "Bài mẫu"
};

const jsonText = JSON.stringify(model);
const copy = JSON.parse(jsonText);

console.log(copy.minutes === 25);          // true
console.log(copy.includeNotes === false);  // true
console.log(Array.isArray(copy.tags));     // true
```

Chuỗi "25" trong control không tự thành số 25 chỉ vì bạn đặt tên thuộc tính là minutes. Bạn cần chuyển đổi có kiểm tra trước khi stringify. Tương tự, Boolean("false") bằng true vì đây là chuỗi không rỗng; nó không phải bộ giải mã cho giao thức Boolean dạng văn bản.

JSON.stringify không tự đặt Content-Type cho một Request. Kết quả là chuỗi, vì thế ví dụ khai báo application/json cùng lúc tạo Request. Ngược lại, gắn header application/json lên một body URL encoded cũng không biến body đó thành JSON.

### Những giá trị không thuộc hợp đồng JSON mẫu

Giữ model mẫu ở object/array/primitive thông thường, không đưa DOM node, Event hoặc FormData trực tiếp vào JSON.stringify rồi coi kết quả là payload đã thu thập. Kết quả serialize phụ thuộc thuộc tính và quy tắc của giá trị đầu vào, không dựa trên điều bạn nhìn thấy trong giao diện.

Một số khác biệt cần nhận ra khi thiết kế model:

| Giá trị trong JavaScript | Điều cần quyết định trước khi serialize |
| --- | --- |
| undefined trong thuộc tính object | Trường có thể bị bỏ; hợp đồng cần phân biệt thiếu và rỗng |
| undefined trong array | Có thể thành null, không tương đương “không có phần tử” |
| NaN hoặc Infinity | Không phải số JSON hữu hạn; kiểm tra trước thay vì để biến thành null |
| BigInt không có quy tắc chuyển riêng | Không đưa trực tiếp vào payload mẫu |
| Object có tham chiếu vòng | Không phải cây dữ liệu JSON thông thường |
| Date hoặc object có toJSON | Cần hợp đồng biểu diễn rõ, không mặc nhiên giữ nguyên kiểu gốc |

Các giới hạn chuyển đổi được mô tả ở [MDN: JSON.stringify](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify). Bài này không cần xử lý mọi object có thể tồn tại trong JavaScript. Validator hẹp giúp lỗi xuất hiện ở ranh giới model thay vì thành một body “trông có vẻ được” nhưng đã mất ý nghĩa.

JSON cho phép biểu diễn các kiểu; nó không kiểm tra hộ giới hạn 5–120, tập mã chủ đề hay tính duy nhất của nhãn. Ngay cả JSON.parse thành công cũng chỉ xác nhận cú pháp, không chứng minh schema nghiệp vụ đúng.

## 4. FormData và multipart/form-data: object danh sách và body nhiều phần

FormData là API giữ một danh sách entry. Giá trị có thể là chuỗi hoặc dữ liệu kiểu Blob/File; trong bài chỉ có chuỗi mẫu. multipart/form-data là **biểu diễn body** được tạo khi dùng FormData theo đường tương ứng, không phải tên khác của chính object FormData.

```js
const fields = new FormData();
fields.append("topicId", "dom");
fields.append("tag", "events");
fields.append("tag", "forms");
fields.append("includeNotes", "false");

console.log(fields.getAll("tag")); // ["events", "forms"]
console.log(typeof fields.get("includeNotes")); // "string"
```

Dùng append khi cần thêm một giá trị; dùng set khi hợp đồng muốn thay tập giá trị của tên đó bằng một giá trị. Không đổi append thành set cho tag mà vẫn kỳ vọng hai nhãn. Quy tắc API được định nghĩa trong [XMLHttpRequest Standard: FormData](https://xhr.spec.whatwg.org/#interface-formdata).

### Boundary thuộc cùng một lần dựng body

Body multipart gồm các phần được phân cách bằng boundary. Content-Type chứa tham số boundary tương ứng; mỗi phần có thông tin tên trường rồi tới dữ liệu. Trình duyệt tạo hai phía đồng bộ khi bạn truyền FormData đúng cách.

Với đường này, không tự đặt header Content-Type: multipart/form-data chỉ có tên loại mà thiếu boundary. Cũng không sao chép header của một Request multipart cũ sang body FormData mới. Giữ cặp header–body do nền tảng tạo cho chính lần dựng đó. [MDN: sử dụng FormData](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects#warning) nhấn mạnh không đặt Content-Type thủ công trên đường gửi FormData.

Trong thí nghiệm đọc body, boundary có thể khác giữa các Request có cùng danh sách entry. Vì vậy không lấy toàn chuỗi multipart làm ảnh chụp cố định để so sánh với một Request được dựng lại. Hãy kiểm tra header có boundary phù hợp, đọc lại entry và so sánh model theo hợp đồng. Không khẳng định một độ dài body cố định giữa mọi trình duyệt chỉ từ một lần chạy.

### Newline cũng là một phần của quy tắc định dạng

Đường tạo multipart chuẩn có bước chuẩn hóa xuống dòng trong tên/giá trị chuỗi. Đừng suy rằng string entry trong bộ nhớ sẽ có cùng từng ký tự xuống dòng sau khi serialize rồi parse lại. [HTML Standard: multipart encoding](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#multipart/form-data-encoding-algorithm) mô tả bước này.

Phòng thử cho phép quy LF/CRLF/CR về LF khi so sánh model. Báo cáo raw body vẫn giữ phần biểu diễn nhận được để thấy khác biệt. Không xóa xuống dòng tùy tiện để làm một phép thử sai thành PASS.

Ngoài ra, new FormData(form) còn có bước chọn control theo thuật toán HTML và có thể phát formdata. Đó là chủ đề thu thập dữ liệu, khác với mã hóa một model đã có. Ví dụ dưới chủ động tạo new FormData() rồi thêm danh sách allowlist. Nhờ vậy, trường bị thiếu do checkbox chưa chọn hoặc control disabled không làm nhiễu bài so sánh định dạng.

### Luồng biểu diễn và quyền công bố

```mermaid
flowchart TD
    A["Bấm Dựng với ca mẫu cố định"] --> B["Tăng generation và chụp model đã kiểm tra"]
    B --> C["Ánh xạ scalar và tag lặp thành cặp chuỗi"]
    B --> D["JSON.stringify model có kiểu"]
    C --> E["Tạo Request URLSearchParams hoặc FormData"]
    D --> F["Tạo Request JSON với Content-Type rõ"]
    E --> G["Clone từng Request trước khi đọc"]
    F --> G
    G --> H["Đọc text của bản gốc và parse bản clone"]
    H --> I["Giải mã thành model, đối chiếu và kiểm tra boundary"]
    I --> J{"Instance còn sống và ticket hiện hành?"}
    J -->|Có| K["Công bố báo cáo của đúng lượt"]
    J -->|Không| X["Bỏ kết quả, không sửa UI"]
    L["Đổi mẫu, xóa hoặc gỡ demo"] --> M["Tăng generation; gỡ còn đặt disposed"]
    M --> X
```

Các nhánh định dạng gặp nhau ở hợp đồng model, không ở chuỗi body giống hệt nhau. Mũi tên cuối kiểm tra quyền công bố chứ không tuyên bố đã hủy các lần đọc stream đang chạy.

## 5. Ví dụ hoàn chỉnh: kiểm tra ba body mà không gửi mạng

Tạo file `encoding-lab.html` bằng toàn bộ nội dung dưới đây. Mở bằng trình duyệt hiện đại có Request, FormData, URLSearchParams và TextEncoder. Có thể phục vụ từ môi trường phát triển HTTP/HTTPS của bạn; không cần máy chủ nhận biểu mẫu.

Phòng thử không có control nhập tự do. Ba ca mẫu gồm bản cơ bản, bản có dấu cách/dấu cộng/ký tự phân tách/xuống dòng, và bản có mảng nhãn rỗng. Bấm nút dựng để xem cùng một model qua ba biểu diễn. Dữ kiện đầu vào đều ở FIXTURES; không đọc thông tin từ trang khác hay clipboard.

Cần kiểm tra các đầu ra sau:

1. Model JSON giữ số và Boolean thật, trong khi các entry dạng trường là chuỗi.
2. Hai entry tag quay lại thành đúng hai phần tử của mảng, không bị gộp hoặc rơi mất.
3. Dấu +, &, =, chữ tiếng Việt và nội dung xuống dòng giữ đúng ý nghĩa đã thỏa thuận.
4. Request URL encoded và multipart có loại do nền tảng suy ra. Request JSON được đặt application/json rõ ràng.
5. Ba model đọc lại đều khớp; multipart có boundary phù hợp với raw body đang quan sát.
6. Đổi ca mẫu, xóa báo cáo hoặc gỡ demo sẽ thu hồi quyền cập nhật của lượt đọc body cũ.

### Hợp đồng nghiệm thu của ca mẫu

| Đầu vào hoặc thao tác độc lập | Đầu ra cần giữ |
| --- | --- |
| basic với minutes=25, includeNotes=false và hai tags | Ba báo cáo sameModel=true; decoded giữ số, Boolean và hai mã theo thứ tự |
| symbols có dấu cộng, dấu phân tách và LF | Parse lại giữ ý nghĩa; không đồng nhất cú pháp raw của ba định dạng |
| empty với tags=[] và note="" | Không có entry tag nhưng có một note rỗng; không tự bỏ false |
| Multipart của một lượt | boundaryMatches=true cho chính cặp header–body đó, không đoán tên boundary |
| Ca mẫu không nằm trong FIXTURES ở fixture lỗi | Thông báo không kiểm tra được; không công bố báo cáo thành công |
| Đổi ca hoặc gỡ trước khi kết quả tới | Báo cáo cũ không quay lại; gỡ giữ fieldset bị khóa |

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ba định dạng body, không gửi mạng</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      max-width: 68rem; padding: 0 1rem; }
    fieldset { display: grid; gap: .75rem; }
    button, select { font: inherit; padding: .4rem .6rem; }
    .actions { display: flex; flex-wrap: wrap; gap: .5rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f2f4f7; padding: 1rem; }
    :focus-visible { outline: 3px solid #1658b2; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>So sánh body trong bộ nhớ</h1>
  <p>Chỉ dùng câu mẫu. Không có yêu cầu mạng hay dữ liệu cá nhân.</p>
  <section id="encoding-lab" aria-labelledby="lab-title">
    <h2 id="lab-title">Phòng thử mã hóa</h2>
    <fieldset>
      <legend>Chọn dữ kiện hư cấu</legend>
      <label for="fixture">Ca mẫu</label>
      <select id="fixture">
        <option value="basic">Cơ bản</option>
        <option value="symbols">Tiếng Việt, dấu cộng và xuống dòng</option>
        <option value="empty">Không nhãn, ghi chú rỗng</option>
      </select>
      <div class="actions">
        <button id="build" type="button">Dựng và kiểm tra ba định dạng</button>
        <button id="clear" type="button">Xóa báo cáo</button>
        <button id="dispose" type="button">Gỡ demo</button>
      </div>
    </fieldset>
    <p id="state" role="status">Chưa dựng body.</p>
    <h3>Model tại lúc bấm</h3>
    <pre id="model-output">Chưa có snapshot.</pre>
    <h3>Header, kết quả đọc lại và body</h3>
    <pre id="wire-output">Chưa có báo cáo.</pre>
  </section>
  <script>
  (() => {
    "use strict";

    const TOPICS = new Set(["dom", "events", "forms"]);
    const KEYS = [
      "schemaVersion", "topicId", "minutes",
      "includeNotes", "tags", "note"
    ];
    const FIELD_NAMES = new Set([
      "schemaVersion", "topicId", "minutes",
      "includeNotes", "tag", "note"
    ]);
    const ENDPOINT = "https://encoding-demo.invalid/preview";
    const FIXTURES = Object.freeze({
      basic: Object.freeze({
        schemaVersion: 1, topicId: "dom", minutes: 25,
        includeNotes: false, tags: Object.freeze(["events", "forms"]),
        note: "Bài mẫu"
      }),
      symbols: Object.freeze({
        schemaVersion: 1, topicId: "events", minutes: 40,
        includeNotes: true, tags: Object.freeze(["dom", "forms"]),
        note: "Tiếng Việt + DOM & CSS = học\nDòng hai"
      }),
      empty: Object.freeze({
        schemaVersion: 1, topicId: "forms", minutes: 5,
        includeNotes: false, tags: Object.freeze([]), note: ""
      })
    });

    function normalizeLines(text) {
      return text.replace(/\r\n?/g, "\n");
    }

    function validateModel(value) {
      if (value === null || typeof value !== "object" ||
          Array.isArray(value)) {
        throw new TypeError("Model phải là object.");
      }
      const names = Object.keys(value);
      if (names.length !== KEYS.length ||
          KEYS.some(name => !Object.hasOwn(value, name))) {
        throw new TypeError("Thiếu hoặc thừa trường model.");
      }
      if (value.schemaVersion !== 1 || !TOPICS.has(value.topicId)) {
        throw new TypeError("Phiên bản hoặc mã chủ đề không hợp lệ.");
      }
      if (!Number.isSafeInteger(value.minutes) ||
          value.minutes < 5 || value.minutes > 120) {
        throw new TypeError("minutes phải là số nguyên từ 5 tới 120.");
      }
      if (typeof value.includeNotes !== "boolean") {
        throw new TypeError("includeNotes phải là Boolean.");
      }
      if (!Array.isArray(value.tags) || value.tags.length > 3 ||
          [...value.tags].some(tag => !TOPICS.has(tag)) ||
          new Set(value.tags).size !== value.tags.length) {
        throw new TypeError("tags phải chứa các mã duy nhất đã biết.");
      }
      if (typeof value.note !== "string") {
        throw new TypeError("note phải là chuỗi.");
      }
      const note = normalizeLines(value.note);
      if ([...note].length > 120) {
        throw new TypeError("Ghi chú mẫu quá 120 code point.");
      }
      return Object.freeze({
        schemaVersion: 1,
        topicId: value.topicId,
        minutes: value.minutes,
        includeNotes: value.includeNotes,
        tags: Object.freeze([...value.tags]),
        note
      });
    }

    function toPairs(model) {
      return [
        ["schemaVersion", "1"],
        ["topicId", model.topicId],
        ["minutes", String(model.minutes)],
        ["includeNotes", String(model.includeNotes)],
        ...model.tags.map(tag => ["tag", tag]),
        ["note", model.note]
      ];
    }

    function decodeFields(fields) {
      for (const [name, value] of fields.entries()) {
        if (!FIELD_NAMES.has(name) || typeof value !== "string") {
          throw new TypeError("Entry không thuộc schema chuỗi mẫu.");
        }
      }
      function one(name) {
        const values = fields.getAll(name);
        if (values.length !== 1) {
          throw new TypeError("Cần đúng một entry " + name + ".");
        }
        return values[0];
      }
      if (one("schemaVersion") !== "1") {
        throw new TypeError("Không hỗ trợ phiên bản entry.");
      }
      const minuteText = one("minutes");
      if (!/^(0|[1-9][0-9]*)$/.test(minuteText)) {
        throw new TypeError("minutes phải là chuỗi thập phân chuẩn.");
      }
      const flag = one("includeNotes");
      if (flag !== "true" && flag !== "false") {
        throw new TypeError("includeNotes cần true hoặc false dạng chuỗi.");
      }
      return validateModel({
        schemaVersion: 1,
        topicId: one("topicId"),
        minutes: Number(minuteText),
        includeNotes: flag === "true",
        tags: fields.getAll("tag"),
        note: one("note")
      });
    }

    function buildRequests(model) {
      const pairs = toPairs(model);
      const multipart = new FormData();
      for (const [name, value] of pairs) {
        multipart.append(name, value);
      }
      const base = {
        method: "POST",
        credentials: "omit",
        referrerPolicy: "no-referrer"
      };
      return [
        {
          id: "url",
          label: "application/x-www-form-urlencoded",
          request: new Request(ENDPOINT, {
            ...base, body: new URLSearchParams(pairs)
          })
        },
        {
          id: "json",
          label: "application/json",
          request: new Request(ENDPOINT, {
            ...base,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(model)
          })
        },
        {
          id: "multipart",
          label: "multipart/form-data",
          request: new Request(ENDPOINT, {
            ...base, body: multipart
          })
        }
      ];
    }

    async function inspectRequest(item, expected) {
      const request = item.request;
      // Clone trước khi đọc. Cả hai body chỉ được xử lý trong bộ nhớ.
      const copy = request.clone();
      const contentType = request.headers.get("Content-Type");
      const [wireText, parsed] = await Promise.all([
        request.text(),
        item.id === "json" ? copy.json() : copy.formData()
      ]);
      const decoded = item.id === "json"
        ? validateModel(parsed)
        : decodeFields(parsed);
      const sameModel =
        JSON.stringify(decoded) === JSON.stringify(expected);
      if (!sameModel) {
        throw new Error("Model đọc lại không khớp ở " + item.id + ".");
      }
      let boundaryMatches = null;
      if (item.id === "multipart") {
        const match = /boundary=(?:"([^"]+)"|([^;]+))/i.exec(
          contentType || ""
        );
        const boundary = match ? (match[1] || match[2]).trim() : "";
        boundaryMatches =
          boundary.length > 0 &&
          wireText.startsWith("--" + boundary + "\r\n") &&
          wireText.includes("\r\n--" + boundary + "--");
        if (!boundaryMatches) {
          throw new Error("Header và body multipart không khớp.");
        }
      }
      return {
        label: item.label,
        contentType,
        byteLength: new TextEncoder().encode(wireText).byteLength,
        originalBodyUsed: request.bodyUsed,
        boundaryMatches,
        sameModel,
        decoded,
        // Mẫu đều là văn bản nhỏ, không áp dụng cách log này cho tệp.
        wirePreview: wireText.length <= 4096
          ? wireText
          : wireText.slice(0, 4096) + "\n[Đã rút gọn]"
      };
    }

    const root = document.getElementById("encoding-lab");
    const select = root.querySelector("#fixture");
    const fieldset = root.querySelector("fieldset");
    const build = root.querySelector("#build");
    const clear = root.querySelector("#clear");
    const dispose = root.querySelector("#dispose");
    const state = root.querySelector("#state");
    const modelOutput = root.querySelector("#model-output");
    const wireOutput = root.querySelector("#wire-output");
    const controller = new AbortController();
    let generation = 0;
    let disposed = false;

    function resetReport(message) {
      generation += 1;
      modelOutput.textContent = "Chưa có snapshot.";
      wireOutput.textContent = "Chưa có báo cáo.";
      state.textContent = message;
    }

    async function run() {
      if (disposed) return;
      const ticket = ++generation;
      modelOutput.textContent = "Chưa có snapshot.";
      wireOutput.textContent = "Đang đọc body trong bộ nhớ.";
      state.textContent = "Đang dựng ba Request; không gửi mạng.";
      try {
        if (!Object.hasOwn(FIXTURES, select.value)) {
          throw new TypeError("Ca mẫu không tồn tại.");
        }
        const model = validateModel(FIXTURES[select.value]);
        modelOutput.textContent = JSON.stringify(model, null, 2);
        const items = buildRequests(model);
        const reports = await Promise.all(
          items.map(item => inspectRequest(item, model))
        );
        if (disposed || ticket !== generation) return;
        wireOutput.textContent = reports.map(report =>
          JSON.stringify(report, null, 2)
        ).join("\n\n");
        state.textContent =
          "3/3 model khớp; đây là kiểm tra trong bộ nhớ, chưa gửi dữ liệu.";
      } catch (error) {
        if (disposed || ticket !== generation) return;
        wireOutput.textContent = "Không công bố báo cáo thành công.";
        state.textContent = "Không kiểm tra được: " +
          (error instanceof Error ? error.message : String(error));
      }
    }

    function onChange() {
      if (!disposed) resetReport("Đã đổi ca mẫu; bấm Dựng để kiểm tra.");
    }

    function onClear() {
      if (!disposed) resetReport("Đã xóa báo cáo; dữ kiện mẫu vẫn còn.");
    }

    function onDispose() {
      if (disposed) return;
      disposed = true;
      resetReport("Đã gỡ demo; không nhận kết quả của lượt cũ.");
      controller.abort();
      fieldset.disabled = true;
    }

    const options = { signal: controller.signal };
    select.addEventListener("change", onChange, options);
    build.addEventListener("click", run, options);
    clear.addEventListener("click", onClear, options);
    dispose.addEventListener("click", onDispose, options);
  })();
  </script>
</body>
</html>
```

### 5.1. Đọc báo cáo theo thứ tự

Bắt đầu bằng ca Cơ bản. Model snapshot phải có minutes là 25 và includeNotes là false. Trong hai danh sách trường được parse lại, bộ giải mã chủ động chuyển kiểu; kết quả báo cáo đã được đưa trở về model nên vẫn có các kiểu đúng. Điều này không có nghĩa FormData tự lưu Boolean.

Content-Type của Request URL encoded có phần application/x-www-form-urlencoded và charset. Loại JSON là application/json được mã ghi rõ. Loại multipart có tham số boundary do nền tảng tạo. Không viết một phép thử yêu cầu tên boundary cụ thể hoặc thứ tự mọi tham số header giống hệt một trình duyệt khác.

Trường originalBodyUsed là true: Request gốc đã được text() đọc để kiểm tra body. Bản clone tạo trước đó được dùng cho json() hoặc formData(). Đây là lý do không lấy Request đã tiêu thụ trong báo cáo để coi như một đối tượng sẵn sàng cho bước gửi sau này. Phòng thử không có bước gửi.

Tiếp theo, chọn ca Tiếng Việt. Trong raw URL encoded, dấu cách và dấu cộng thật không có cùng biểu diễn. Trong raw JSON, xuống dòng nằm trong cú pháp escape của string JSON; sau JSON.parse, nó là ký tự xuống dòng trong chuỗi. Trong raw multipart, tên các phần và boundary dễ nhận ra qua phần preview đã được JSON.stringify để hiển thị ký tự điều khiển rõ ràng.

Cuối cùng chọn ca Không nhãn. Không có entry tag vẫn giải mã thành [] theo hợp đồng. Các scalar vẫn có đúng một entry, kể cả note là chuỗi rỗng và includeNotes là "false". Nếu chỉ dùng điều kiện if (value) để quyết định trường có tồn tại hay không, bạn có thể bỏ một dữ liệu hợp lệ.

### 5.2. Vì sao validator ở cả hai phía?

validateModel tạo một record mới theo thứ tự cố định và sao chép mảng tags. Model trong lần bấm không bị thay bởi lần chọn mẫu tiếp theo. decodeFields kiểm tra số lượng scalar trước khi chuyển kiểu; tên đã biết nhưng xuất hiện hai lần không được tự lấy giá trị đầu hoặc cuối rồi coi như hợp lệ.

Ở nhánh JSON, validator nhận object đã parse, không ép string thành number/Boolean. Ở nhánh trường, decoder có quy tắc rõ để chuyển từ string. Hai đường có đầu vào khác kiểu, nhưng gặp nhau ở cùng một hợp đồng model. Nhờ đó, phép so sánh cuối không được dùng để che một bộ chuyển kiểu quá dễ dãi.

So sánh bằng JSON.stringify ở đây có phạm vi hẹp: hai model đều do validateModel dựng với cùng thứ tự thuộc tính, các giá trị hữu hạn và mảng có thứ tự. Đừng mang cách này thành hàm deep equality tổng quát cho mọi object. Nếu tags của một sản phẩm là một tập không thứ tự, cần chọn quy tắc chuẩn hóa riêng thay vì âm thầm đổi nghĩa mảng.

### Ba lựa chọn thiết kế cần kiểm chứng

1. **Adapter nhận model đã kiểm tra:** cùng một ý nghĩa được ánh xạ ra danh sách trường hoặc JSON; decoder trường chuyển kiểu có quy tắc, còn validator JSON không ép kiểu ngầm. Nhờ vậy "false" không được trộn với false và tên lặp không bị làm phẳng.
2. **Header và body được tạo cùng nơi:** JSON đặt loại rõ ràng, hai object BodyInit còn lại để nền tảng suy ra. Kiểm tra boundary trên chính Request đang đọc tránh ghép header của lượt này với body của lượt khác.
3. **Quan sát có phạm vi và có chủ sở hữu:** clone chỉ phục vụ hai phép đọc của payload mẫu nhỏ; generation/disposed bảo vệ UI. Hai phần này giải quyết hai vấn đề riêng: tiêu thụ stream và quyền cập nhật, không thay thế nhau.

### 5.3. Hai nhánh biên của giao diện

Đổi ca mẫu trong khi body còn đang được đọc. resetReport tăng generation; lượt cũ không được ghi đè snapshot của ca mới. Vì input chỉ lấy từ FIXTURES, việc đổi select không thay object model đã được chụp cho lượt cũ.

Bấm Gỡ demo ngay sau Dựng. Việc đọc stream trong bộ nhớ có thể đã bắt đầu; abort nhóm listener không tự hoàn tác các Promise đó. Cờ disposed và ticket chặn phần ghi UI đến muộn. Kết quả cần giữ là thông báo gỡ và fieldset bị khóa, không phải một báo cáo PASS xuất hiện sau khi gỡ.

Đây là thu hồi quyền cập nhật, không phải cam kết hủy mọi công việc vật lý. Với mẫu nhỏ, để body read hoàn tất mà bỏ kết quả là chấp nhận được. Không dùng mô hình clone nhiều lần như một giải pháp bộ nhớ cho body lớn.

## 6. Chuyển định dạng: chỗ mất dữ liệu thường nằm trước bước stringify

Cùng một dữ liệu có thể có nhiều biểu diễn hợp lệ, nhưng không phải phép chuyển nào cũng giữ đúng schema.

### Entry lặp không phải thuộc tính trùng tên trong object

```js
const params = new URLSearchParams([
  ["tag", "dom"],
  ["tag", "forms"]
]);

console.log(params.getAll("tag")); // ["dom", "forms"]
console.log(Object.fromEntries(params)); // { tag: "forms" }
```

Object.fromEntries tạo object với một giá trị cho thuộc tính tag; khi cùng tên xuất hiện lại, giá trị sau ghi đè giá trị trước trong object được dựng. Không dùng JSON.stringify(Object.fromEntries(formData)) làm bộ chuyển đổi mặc định cho biểu mẫu có trường nhiều lựa chọn.

Một adapter tốt cần biết trường nào là scalar, trường nào là array. Nếu cần giữ nguyên **toàn danh sách cặp**, có thể biểu diễn nó thành một array các cặp trong JSON. Nhưng đó là một schema JSON khác với object model của bài, không phải thay đổi nội bộ mà bên nhận không cần biết.

### File không tự trở thành văn bản nghiệp vụ

FormData có thể giữ File/Blob nhưng URLSearchParams chỉ có cặp chuỗi. Chuyển thẳng một FormData có tệp sang URLSearchParams không gửi được byte tệp theo nghĩa ban đầu. JSON.stringify cũng không tự biến dữ liệu tệp thành một payload tải tệp đã được định nghĩa.

Bài không đọc tệp. Trong sản phẩm có tệp, cần một hợp đồng riêng về trường nhị phân, giới hạn và sự đồng ý của người dùng; không mở rộng phòng thử để quét tệp hay ghi nội dung riêng vào báo cáo. Xem [MDN: constructor URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/URLSearchParams) về đầu vào iterable và việc File bị chuyển thành dạng chuỗi thay vì nội dung.

### Chuỗi rỗng, null, thiếu và false là bốn quyết định

| Ý nghĩa nghiệp vụ muốn giữ | Object JSON mẫu | Danh sách trường cần thỏa thuận |
| --- | --- | --- |
| Không có nhãn nào | tags: [] | Không có entry tag |
| Ghi chú có nhưng rỗng | note: "" | Một entry note có chuỗi rỗng |
| Người dùng chọn không bao gồm ghi chú | includeNotes: false | Một entry includeNotes là "false" |
| Không biết hoặc không gửi trường | Cần schema riêng | Cần schema riêng, không tự coi như rỗng |

Nếu phía nhận mong Boolean thật, đừng gửi "false" trong JSON rồi trông chờ nó tự sửa. Nếu phía nhận mong entry chuỗi, đừng tự bỏ false khi tạo cặp. Điều quan trọng không phải string hay Boolean “tốt hơn”, mà là cả hai đầu đồng ý cùng ý nghĩa.

## 7. Header, body và stream phải cùng thuộc một thao tác

Khi sử dụng sau này trong một ứng dụng thật, hãy chọn adapter theo hợp đồng API thay vì để mỗi handler tự chọn định dạng. Một adapter nên trả về cặp body–header phù hợp; dữ liệu đầu vào là model đã được kiểm tra, không phải một vùng DOM tùy ý.

Trong phòng thử có ba kiểu tạo:

| Adapter | body | Content-Type do mã tự đặt? |
| --- | --- | --- |
| URL encoded | Object URLSearchParams | Không cần cho đường mẫu; nền tảng suy ra |
| JSON | Chuỗi JSON.stringify(model) | Có, application/json |
| Multipart | Object FormData | Không; để nền tảng tạo boundary |

Đặt enctype trên một form không làm một chuỗi bất kỳ tự đổi cách serialize khi bạn tự dựng Request. enctype tham gia đường gửi biểu mẫu của HTML; Request có quy tắc chọn body riêng. Tương tự, accept của giao diện hoặc một nhãn trên nút không phải loại nội dung của body.

### Đọc body không phải đọc một thuộc tính chuỗi bình thường

text(), json() và formData() là các thao tác đọc body. json() còn parse cú pháp; formData() chọn cách parse theo Content-Type được hỗ trợ. Đừng đọc text() xong rồi gọi json() trên cùng body như hai getter không tác động trạng thái.

Nếu cần hai cách quan sát cùng một body nhỏ, clone trước khi tiêu thụ và đọc từng bản một lần, như ví dụ. [MDN: Request.text](https://developer.mozilla.org/en-US/docs/Web/API/Request/text) và [Request.clone](https://developer.mozilla.org/en-US/docs/Web/API/Request/clone) mô tả hợp đồng đọc và giới hạn khi body đã dùng. Với dữ liệu lớn, cloning và đệm stream có chi phí; hãy thiết kế đường quan sát có giới hạn thay vì log toàn payload.

Độ dài JavaScript string không bằng số byte UTF-8. Với mẫu văn bản hợp lệ, TextEncoder giúp đo body text theo UTF-8; tiếng Việt thường cần nhiều byte hơn số đơn vị mã UTF-16 mà .length trả về. Báo cáo không đưa ra kết luận “định dạng X nhanh hơn” chỉ từ số byte của vài dòng dữ kiện và chi phí boundary.

### Kết quả kiểm tra trong bộ nhớ có giới hạn nào?

3/3 sameModel chứng minh adapter và decoder mẫu đồng thuận với các ca đã thử. Nó không chứng minh:

- Một server thực có cùng schema, cấu hình parser hoặc giới hạn.
- Một request thực được cho phép qua chính sách origin hoặc xác thực.
- Body sẽ được lưu thành công hay nghiệp vụ phía nhận đã hoàn tất.
- Mọi kiểu Unicode, giá trị lớn hoặc browser đều đã được thử.
- Phiên bản API sau này vẫn giữ hợp đồng hiện tại nếu hai phía tự thay đổi.

Đừng sửa header hoặc chế độ gửi chỉ để né một lỗi chính sách trong tương lai. Khi tích hợp thật, kiểm tra đúng hợp đồng, quyền và endpoint của hệ thống đó. Việc gửi dữ liệu thật nằm ngoài bài này.

## 8. Kiểm tra theo ca độc lập và chẩn đoán theo lớp

Mỗi ca dưới bắt đầu từ lần tải mới hoặc dữ kiện mới; không so body multipart của hai lần dựng như cùng một chuỗi.

| Ca | Thao tác hoặc dữ kiện | Đầu ra cần quan sát |
| --- | --- | --- |
| Cơ bản | Chọn ca Cơ bản, bấm Dựng | 3/3 sameModel, minutes là số, tags đủ hai mã |
| Ký tự phân tách | Chọn ca Tiếng Việt | + và dấu cách khác biểu diễn; đọc lại đúng nội dung |
| Mảng rỗng | Chọn ca Không nhãn | tags là [], note là "", includeNotes là false |
| Dựng lại cùng ca | Bấm Dựng hai lần | Ý nghĩa model không đổi; không đòi boundary/byte length cố định |
| Đổi mẫu khi đang đọc | Dựng rồi đổi select | Báo cáo bị xóa theo ca mới, kết quả cũ không quay lại |
| Gỡ ngay sau Dựng | Dựng rồi Gỡ demo | Fieldset khóa, không có thông báo thành công đến muộn |

Các kiểm tra schema sau dành cho một fixture riêng hoặc bản sao hàm, không sửa liên tiếp dữ liệu của cùng ca:

- Thêm entry minutes thứ hai: decoder phải báo lỗi số lượng trước khi công bố model.
- Thay includeNotes bằng "yes": báo lỗi hợp đồng chuỗi, không dùng Boolean("yes") để hợp thức hóa.
- Thiếu note nhưng không thay các trường khác: lỗi thiếu scalar, khác với note="" hợp lệ.
- Thêm nhãn lặp: lỗi tính duy nhất do model quy định, không phải FormData tự loại.
- Giữ note có CRLF: model dẫn xuất chuẩn hóa theo hợp đồng; raw body vẫn có thể khác bản LF.
- Gửi minutes: "25" vào validator JSON: lỗi kiểu. Đưa chuỗi "25" qua decoder trường là một đường hợp lệ khác.

### Tìm lỗi đúng chỗ

Nếu báo cáo mất nhãn, xem bước dựng cặp và có dùng set/Object.fromEntries không trước khi xem header. Nếu dấu + thành dấu cách, phân biệt constructor đang parse chuỗi với append đang nhận dữ liệu.

Nếu multipart không được đọc đúng, đối chiếu Content-Type của **chính Request đó** và cách tạo body. Không lấy boundary cố định từ ví dụ trên Internet. Nếu body đúng cú pháp nhưng model sai, xem schema, kiểu và quy tắc scalar/array.

Nếu snapshot cũ xuất hiện sau khi đổi ca, đó là lỗi quyền công bố kết quả bất đồng bộ, không phải lỗi JSON hoặc multipart. Tách bốn lớp giúp không chữa một lỗi giao diện bằng cách đổi codec không liên quan.

Không log toàn payload thật để “dễ tìm lỗi” theo thói quen. Phòng thử chỉ in dữ liệu mẫu nhỏ; báo cáo sản phẩm nên giới hạn thông tin, che trường nhạy cảm khi cần và có chính sách rõ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Note có + đọc lại thành dấu cách | Ghép dữ liệu thô vào chuỗi mà constructor sẽ parse như cú pháp | Dùng append với giá trị gốc; A+B phải serialize thành A%2BB |
| Raw body chứa %252B thay vì giữ dấu cộng | Encode trước append làm ký tự % bị encode thêm | Chỉ đưa dữ liệu chưa escape vào API; so get("note") với chuỗi gốc |
| Mất tag đầu khi chuyển sang JSON | Object.fromEntries chỉ giữ một thuộc tính cho tên lặp | Đọc getAll("tag") vào mảng hoặc giữ schema array các cặp đã thỏa thuận |
| false biến mất hoặc chuỗi "false" thành true | Dùng if(value) cho sự hiện diện hoặc Boolean(text) để giải mã | Kiểm tra số lượng entry; chấp nhận chính xác "true"/"false" rồi chuyển có chủ đích |
| Body JSON đúng chữ nhưng có loại text/plain | JSON.stringify tạo string, không gắn metadata JSON | Khai báo application/json cùng nơi tạo Request; không đổi nhãn cho body sai định dạng |
| Multipart không parse được hoặc header không khớp | Tự ghi Content-Type thiếu boundary hoặc tái dùng header cũ | Truyền FormData làm body và để nền tảng tạo header cho chính lượt đó |
| Lần đọc thứ hai hoặc clone muộn bị từ chối | Body đã bị tiêu thụ hoặc khóa; các phương thức không phải getter lặp vô hạn | Clone trước khi đọc, dùng từng bản một lần; không retry trên cùng body đã dùng |
| Báo cáo cũ hiện lại sau khi đổi mẫu hoặc gỡ | Promise cũ hoàn tất nhưng code không kiểm tra ticket/vòng đời | Tăng generation khi thu hồi, kiểm tra cả disposed lẫn ticket ở nhánh thành công và lỗi |

Bảng này dùng dữ kiện mẫu, không yêu cầu tạo lưu lượng hoặc thay cấu hình một hệ thống thật. Nếu lỗi nằm ở schema, sửa schema/adapter thay vì ép báo cáo thành công bằng đổi header.

## Bài thực hành

### Bài 1. Giữ hai giá trị cùng tên

Dùng một URLSearchParams mới. Thêm topicId="forms", hai entry tag lần lượt "dom", "events", và note="A+B & C". Viết biểu diễn serialize dự đoán, sau đó đọc lại getAll("tag") và get("note"). Đầu ra cần có đủ hai mã theo thứ tự và chuỗi note gốc; không ghép thủ công chuỗi query.

Giải thích vì sao object tạo bằng Object.fromEntries của danh sách này không giữ cả hai tag. Không sửa dữ kiện để chỉ còn một nhãn.

### Bài 2. Phân biệt kiểu và sự vắng mặt

Với schema của phòng thử, giữ các trường không nêu dưới đây đúng bản basic (schemaVersion=1, topicId="dom", note="Bài mẫu"). Xét ba đầu vào độc lập:

1. JSON có includeNotes=false, minutes=25 và tags=[].
2. JSON có includeNotes="false", minutes="25" và tags=[].
3. Danh sách trường có includeNotes="false", minutes="25", không có tag, đủ các scalar khác.

Ghi đường nào hợp lệ, đường nào bị từ chối và vì sao. Đầu ra phải phân biệt validator của model với decoder trường, không đổi quy tắc giữa chừng.

### Bài 3. Đọc một body hai lần có chủ đích

Trong một fixture riêng, tạo Request JSON nhỏ bằng dữ liệu mẫu, clone trước khi đọc, dùng một bản để text() và một bản để json(). Ghi bodyUsed của từng bản trước/sau. Không gửi Request.

Đầu ra cần là hai cách quan sát của cùng dữ liệu, mỗi body chỉ tiêu thụ một lần. Giải thích cách tổ chức nếu sau kiểm tra còn cần một đối tượng cho bước khác, và vì sao không giữ một Request đã đọc làm “bản dự phòng chưa dùng”.

### Bài 4. Kiểm tra quyền cập nhật sau một lượt cũ

Tách một hàm giả lập đọc báo cáo trả Promise do fixture điều khiển. Bắt đầu lượt A, đổi ca để generation tăng, bắt đầu lượt B. Cho B hoàn tất trước A. Đầu ra cuối chỉ thuộc B. Lặp lại với thao tác Gỡ demo trước khi cả hai hoàn tất; không lượt nào được ghi UI.

Fixture chỉ cần số ticket và chuỗi nhãn mẫu, không cần timer thật hay mạng. Mục tiêu là chứng minh chủ sở hữu của báo cáo, không phải chứng minh Request của trình duyệt có thứ tự hoàn tất cố định.

### Bài 5. So sánh ý nghĩa thay vì boundary

Tạo hai Request multipart độc lập từ cùng model mẫu và đọc lại. Đầu ra phải chứng minh cả hai model khớp schema. Header và body của từng Request phải khớp boundary của chính nó; không đặt yêu cầu boundary giữa hai Request phải giống hoặc phải khác.

Nêu một phép đo được phép kết luận từ lần thử và một điều không được kết luận. Ví dụ, bạn có thể ghi số byte của từng body nhỏ đã đo, nhưng không suy ra mọi upload multipart lớn đều tốn đúng cùng phần chênh lệch.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Thứ tự thêm đã nêu cho ra:

```text
topicId=forms&tag=dom&tag=events&note=A%2BB+%26+C
```

getAll("tag") trả ["dom", "events"]; get("note") trả "A+B & C". Dấu cộng thật dùng %2B, dấu cách dùng +, dấu & trong giá trị dùng %26 nên không bị hiểu thành điểm tách trường. Object.fromEntries cho tag bằng "events", vì thuộc tính tag sau thay giá trị trước; object đó không còn thông tin đủ hai entry để khôi phục mảng.

### Đáp án bài 2

Giữ các trường còn lại đúng bản basic ở mục 5, chỉ thay những trường đề nêu:

| Ca | Kết quả | Lý do |
| --- | --- | --- |
| 1 | Model JSON hợp lệ | false là Boolean, 25 là số nguyên trong miền, [] là array hợp lệ |
| 2 | Validator từ chối | Hai scalar có sai kiểu; JSON đúng cú pháp chưa đủ đúng hợp đồng |
| 3 | Decoder trường chấp nhận | "25" là biểu diễn số chuẩn, "false" được giải mã tường minh, không tag nghĩa [] |

Nếu note bị thiếu hoàn toàn trong ca 3 thì vẫn lỗi dù includeNotes là "false": giao thức mẫu luôn đòi đúng một entry note, kể cả rỗng. Không được dùng ý nghĩa của một cờ để âm thầm đổi số lượng trường.

### Đáp án bài 3

Một fixture độc lập có thể dùng đoạn sau. Nó chỉ đọc trong bộ nhớ:

```js
async function compareJsonViews() {
  const expected = { topicId: "dom", minutes: 25, tags: [] };
  const original = new Request("https://encoding-demo.invalid/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(expected)
  });
  const copy = original.clone();
  const before = [original.bodyUsed, copy.bodyUsed];
  const [text, model] = await Promise.all([
    original.text(),
    copy.json()
  ]);
  return {
    before,
    after: [original.bodyUsed, copy.bodyUsed],
    text,
    model
  };
}
```

before là [false, false], after là [true, true]. Parse text cũng cho dữ liệu tương đương model, nhưng không nên gọi thêm json() trên original. Nếu một bước sau cần body riêng, thiết kế việc dựng Request mới từ model đã kiểm tra hoặc dành một bản chưa tiêu thụ ngay từ trước; cân nhắc chi phí clone. Không gửi lại object đã đọc và không coi clone muộn là thao tác đặt lại body.

### Đáp án bài 4

Dùng Promise điều khiển được để kiểm chứng thứ tự mà không dựa vào thời gian thực:

```js
async function verifyReportOwnership() {
  function deferred() {
    let resolve;
    const promise = new Promise(done => { resolve = done; });
    return { promise, resolve };
  }
  function createView() {
    let generation = 0;
    let disposed = false;
    let output = "";
    return {
      async start(read) {
        if (disposed) return;
        const ticket = ++generation;
        const report = await read();
        if (!disposed && ticket === generation) output = report;
      },
      change() { if (!disposed) { generation += 1; output = ""; } },
      dispose() { disposed = true; generation += 1; output = "Đã gỡ"; },
      readOutput() { return output; }
    };
  }

  const view = createView();
  const a = deferred();
  const b = deferred();
  const oldRun = view.start(() => a.promise);
  view.change();
  const newRun = view.start(() => b.promise);
  b.resolve("B");
  await newRun;
  a.resolve("A");
  await oldRun;
  const latestOnly = view.readOutput() === "B";

  const gone = createView();
  const c = deferred();
  const d = deferred();
  const first = gone.start(() => c.promise);
  gone.change();
  const second = gone.start(() => d.promise);
  gone.dispose();
  d.resolve("D");
  c.resolve("C");
  await Promise.all([first, second]);
  return { latestOnly, disposedKept: gone.readOutput() === "Đã gỡ" };
}
```

Cả hai kết quả phải true: A mất quyền khi generation đổi; C và D đều mất quyền khi disposed. Fixture này chỉ có nhánh resolve do đề điều khiển. Bản ứng dụng có reject phải bảo vệ cả nhánh catch như run của demo; một lỗi đến muộn cũng không được ghi đè trạng thái mới.

### Đáp án bài 5

Trong một bản riêng của script mẫu, sau khi các helper được khai báo, lấy model = validateModel(FIXTURES.symbols), dựng hai mảng mới bằng buildRequests(model), và lấy phần tử có id là "multipart" của mỗi mảng. Gọi inspectRequest cho từng phần tử với cùng model. Cả hai báo cáo phải sameModel=true và boundaryMatches=true. Vì inspectRequest đọc bản gốc và clone trước đó, không gọi lại nó lần hai trên cùng item đã dùng.

Không viết điều kiện so sánh contentType hoặc toàn wirePreview của hai báo cáo bằng nhau; cũng không yêu cầu boundary khác nhau. Giá trị byteLength đo được của từng lượt là dữ kiện của đúng body nhỏ ấy. Nó không chứng minh tốc độ, bộ nhớ hoặc chênh lệch kích thước của mọi payload hay mọi trình duyệt. Newline được so theo model đã chuẩn hóa; nếu yêu cầu byte tuyệt đối thì đó là một hợp đồng khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một URLSearchParams không tự làm dữ liệu xuất hiện trong thanh địa chỉ, và percent encoding không phải giữ bí mật?
2. Khi nào getAll cần thiết hơn get, và tại sao tên tag không tự trở thành thuộc tính tags?
3. Vì sao cùng chuỗi JSON.stringify lại cần Content-Type rõ, trong khi FormData mẫu không tự đặt header multipart?
4. Vì sao parse JSON thành công vẫn có thể bị validator từ chối, còn chuỗi số trong danh sách trường lại có thể hợp lệ?
5. Body raw multipart khác LF trong entry ban đầu có luôn nghĩa là mất ý nghĩa không? Điều kiện nào cho phép nói hai model khớp?
6. Một Promise đọc body xong sau dispose có cần cập nhật báo cáo không, và clone/abort listener có tự giải quyết điều đó không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. URLSearchParams chỉ quản lý cặp chuỗi; URL chỉ đổi khi một thao tác khác dùng nó để tạo query hay điều hướng. Percent encoding là cú pháp có thể giải mã, không phải mã hóa bảo mật.
2. get chỉ lấy một giá trị, getAll giữ đầy đủ các giá trị cùng tên theo danh sách. tag sang tags là quy tắc của adapter trong bài, không phải quy tắc suy tên của nền tảng.
3. Chuỗi không mang danh tính "JSON"; adapter phải khai báo loại ứng dụng mong muốn. FormData cần boundary đi cùng body do nền tảng tạo, nên tự ghi nhãn multipart mẫu là làm mất việc ghép cặp tự động.
4. Parser kiểm tra cú pháp. Validator kiểm tra kiểu, miền và hình dạng model; decoder trường có thêm bước chuyển chuỗi được quy định trước, không phải cho phép JSON ép kiểu tùy tiện.
5. Không luôn. Bài mẫu đã quy định ba kiểu xuống dòng được đưa về LF ở model dẫn xuất; phép so phải qua validator và decoder cùng hợp đồng đó. Điều này không chứng minh raw byte giống nhau hay cho phép sửa dữ liệu có byte mang ý nghĩa riêng.
6. Không. disposed và ticket quyết định quyền ghi UI ở cả đường thành công/lỗi. Clone tách đường tiêu thụ stream; abort nhóm listener ngăn nhận sự kiện tiếp theo, không tự vô hiệu hóa mọi Promise đã khởi động.

</details>

## Checklist trước khi xuất bản

- [ ] Model được kiểm tra đủ khóa, kiểu, miền số và tập mã trước khi dựng body.
- [ ] Scalar có đúng một entry; tag lặp đọc bằng getAll và giữ thứ tự theo schema.
- [ ] Giá trị đưa vào append chưa escape; thử riêng dấu cách, +, &, = và tiếng Việt.
- [ ] Thiếu, chuỗi rỗng, false và mảng rỗng không bị gộp bằng một phép kiểm truthy.
- [ ] JSON đặt application/json tại adapter; không dùng header để che body sai cú pháp.
- [ ] FormData để nền tảng tạo Content-Type và boundary cho cùng một Request.
- [ ] Newline có hợp đồng so sánh rõ; không khẳng định sameModel là raw byte giống nhau.
- [ ] Clone xảy ra trước phép đọc; mỗi body được tiêu thụ một lần và không đọc lại bằng getter giả định.
- [ ] Đổi mẫu hoặc xóa khi lượt cũ đang chờ không cho báo cáo cũ quay lại.
- [ ] Dispose thu hồi quyền của cả thành công/lỗi đến muộn và gỡ đủ bốn listener.
- [ ] Demo chỉ dùng FIXTURES nhỏ, không có fetch, gửi form, đọc tệp hoặc log dữ liệu thật.
- [ ] Kết luận đo đạc giới hạn ở ca đã chạy; không suy hiệu năng tổng quát hay kết quả phía server.

## 9. Điều cần giữ khi đưa kiến thức vào ứng dụng

Chọn một model có kiểu rõ và một hợp đồng scalar/array trước. Từ model đó, tạo cặp chuỗi, chuỗi JSON hoặc FormData theo adapter cụ thể. Tránh để bước thu thập control, chuyển kiểu, serialize và cập nhật kết quả trộn thành một handler khó kiểm tra.

URLSearchParams phù hợp danh sách cặp chuỗi có quy tắc URL encoded; JSON phù hợp cây dữ liệu được định nghĩa; multipart biểu diễn các entry thành nhiều phần với boundary được quản lý cùng body. Không định dạng nào tự sửa mất dữ liệu xảy ra trước nó.

Khi quan sát body, tôn trọng tính tiêu thụ của stream và giới hạn dữ liệu được in. Khi có await, chỉ lượt còn thuộc phiên hiện hành được công bố kết quả. Một báo cáo đúng cần đúng cả nội dung lẫn vòng đời tạo ra nó.

## Tài liệu tham khảo

- [WHATWG URL Standard: application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded): cú pháp và thuật toán parse/serialize danh sách cặp tên–giá trị.
- [MDN: URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): API, khóa lặp, append/set và cách dùng giá trị chưa escape.
- [MDN: constructor URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/URLSearchParams): các dạng đầu vào và giới hạn của iterable có File.
- [WHATWG XMLHttpRequest Standard: FormData](https://xhr.spec.whatwg.org/#interface-formdata): giao diện entry list và hợp đồng các thao tác thêm/thay/lấy nhiều giá trị.
- [WHATWG HTML: constructing the entry list và encoding](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list): tách việc chọn control khỏi việc mã hóa; xem các mục URL encoded và multipart ngay sau đó cho quy tắc xuống dòng.
- [WHATWG Fetch: extracting a body](https://fetch.spec.whatwg.org/#concept-bodyinit-extract): chọn thuật toán và Content-Type theo loại BodyInit.
- [MDN: dùng FormData](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects): không đặt Content-Type thủ công cho đường FormData và xử lý boundary.
- [MDN: JSON.stringify](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify): quy tắc chuyển kiểu, bỏ trường và các giá trị không serialize trực tiếp như một cây JSON thông thường.
- [MDN: Request constructor](https://developer.mozilla.org/en-US/docs/Web/API/Request/Request): tạo object Request và lựa chọn body/headers; không đồng nghĩa với gọi fetch.
- [MDN: Request.text](https://developer.mozilla.org/en-US/docs/Web/API/Request/text) và [Request.clone](https://developer.mozilla.org/en-US/docs/Web/API/Request/clone): đọc body, clone trước khi tiêu thụ và cân nhắc bộ nhớ khi quan sát stream.
