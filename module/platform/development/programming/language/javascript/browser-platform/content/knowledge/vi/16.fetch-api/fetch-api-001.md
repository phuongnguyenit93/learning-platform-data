# Mô hình Request, Response, Headers và Promise của fetch

> **Trọng tâm bài học:** phân biệt Request mô tả yêu cầu, Headers chứa metadata, Response chứa phản hồi và hai Promise đánh dấu lúc có phản hồi rồi lúc đọc xong body. **Nguyên tắc cốt lõi:** chỉ dựng danh mục sau khi trạng thái HTTP, kiểu nội dung, JSON và hợp đồng dữ liệu đều qua kiểm tra; Promise fulfilled ở một tầng không bảo đảm tầng kế tiếp thành công.

Một màn hình danh mục chỉ đọc có vẻ đơn giản: nhập tên, lấy dữ liệu rồi hiển thị. Tuy nhiên, “đã nhận phản hồi” không đồng nghĩa với “đã có JSON hợp lệ”, càng không đồng nghĩa với “dữ liệu phù hợp để dựng giao diện”. Bài này xây dựng mô hình tư duy để phân biệt các mốc đó bằng các đối tượng của Fetch API.

Bối cảnh là ứng dụng JavaScript chạy trong trình duyệt thuộc module `JAVASCRIPT_BROWSER_PLATFORM`: dữ liệu đi qua lớp giao tiếp, được kiểm tra rồi cập nhật DOM và trạng thái biểu mẫu. Bài tập dùng danh mục đồ dùng học tập giả lập trong bộ nhớ. Không có máy chủ, tài khoản, dữ liệu cá nhân, thao tác ghi nghiệp vụ hay yêu cầu mạng thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chỉ ra đâu là mô tả yêu cầu, đâu là phản hồi và đâu là dữ liệu đã giải mã.
- Đọc, tạo và sao chép `Headers`, `Request`, `Response` với đúng vai trò.
- Phân biệt Promise trả về bởi `fetch` với Promise đọc body.
- Tách lỗi không có phản hồi, lỗi trạng thái HTTP, lỗi đọc body, lỗi JSON và lỗi hợp đồng dữ liệu.
- Giải thích tại sao danh mục rỗng không phải lỗi và tại sao HTTP 200 chưa đủ để báo thành công.
- Viết luồng DOM có trạng thái chờ và phục hồi sau lỗi, không bỏ quên Promise.
- Mô tả giới hạn bằng chứng của một fixture ngoại tuyến so với hành vi Fetch trong trình duyệt thật.

Bạn cần biết object, array, hàm, `try/catch`, Promise cơ bản, `async/await`, sự kiện `submit` và các phương thức DOM như `createElement`, `textContent`, `replaceChildren`. Chưa cần Service Worker, lưu trữ cục bộ hay thư viện giao diện.

## Bốn thành phần, không phải bốn cách gọi cùng một dữ liệu

WHATWG Fetch định nghĩa các lớp `Request`, `Response`, `Headers`, body và phương thức `fetch`. Các chữ ký quan trọng là `new Request(input, init)`, `new Response(body, init)` và `fetch(input, init)` trả `Promise<Response>`. Đây là nền tảng của mô hình trong bài. [WHATWG Fetch, phần Fetch API](https://fetch.spec.whatwg.org/#fetch-api).

| Thành phần | Câu hỏi nó giúp trả lời | Không nên hiểu thành |
| --- | --- | --- |
| `Request` | Muốn đọc tài nguyên nào, theo phương thức và tùy chọn nào? | Yêu cầu đã được gửi thành công |
| `Response` | Phản hồi có trạng thái và metadata nào, body ở đâu? | Object JSON của nghiệp vụ |
| `Headers` | Các trường metadata có tên và giá trị nào? | Object JavaScript tự do có thể sửa mọi header |
| `Promise` | Kết quả bất đồng bộ cuối cùng là giá trị hay lý do thất bại? | Bản thân kết quả ngay tại dòng gọi |

Một sơ đồ đọc hữu ích:

```text
chuỗi tìm kiếm
    ↓ kiểm tra đầu vào
Request { url, method, headers, ... }
    ↓ lớp giao tiếp → Promise A
Response { status, ok, headers, body, ... }
    ↓ kiểm tra trạng thái / kiểu nội dung
response.json() → Promise B
    ↓ JSON được giải mã
giá trị JavaScript chưa đáng tin về hình dạng
    ↓ kiểm tra hợp đồng danh mục
mảng bản ghi đã kiểm tra
    ↓ dựng DOM bằng textContent
trạng thái thành công hoặc không có kết quả
```

Promise A và Promise B là hai đối tượng có trách nhiệm khác nhau. Nếu A đã fulfilled, B vẫn có thể rejected. Hợp đồng dữ liệu còn là bước kiểm tra do ứng dụng tự bổ sung sau B.

### Sơ đồ các cổng kiểm tra

Sơ đồ dưới là luồng của `loadCatalog` với fixture danh mục, không phải toàn bộ thuật toán Fetch của trình duyệt. Các nhánh lỗi quay về cùng nơi phục hồi UI, nhưng vẫn giữ nhãn lỗi riêng để chẩn đoán.

```mermaid
flowchart TD
    A["Nhập từ khóa và chọn fixture"] --> B{"Chuỗi hợp lệ, tối đa 40 code unit?"}
    B -->|Không| EI["Lỗi input"]
    B -->|Có| C["Tạo Request GET và Accept"]
    C --> D["Chờ Promise A của catalogFixture"]
    D -->|Rejected| ET["Lỗi transport"]
    D -->|Fulfilled| E{"Có Response cùng realm?"}
    E -->|Không| EA["Lỗi adapter"]
    E -->|Có| F{"Trạng thái ok?"}
    F -->|Không| EH["Lỗi http"]
    F -->|Có| G{"Trạng thái là 204?"}
    G -->|Có| EE["Lỗi empty-body"]
    G -->|Không| H{"Media type là application/json?"}
    H -->|Không| EM["Lỗi media"]
    H -->|Có| I["Chờ Promise B của response.json"]
    I -->|SyntaxError| EJ["Lỗi json"]
    I -->|Lỗi đọc khác| EB["Lỗi body"]
    I -->|Fulfilled| J{"Hợp đồng items hợp lệ?"}
    J -->|Không| ES["Lỗi shape"]
    J -->|Có| K["Dựng text hoặc trạng thái không kết quả"]
    EI --> Z["Hiển thị kết quả hoặc lỗi; finally mở điều khiển"]
    ET --> Z
    EA --> Z
    EH --> Z
    EE --> Z
    EM --> Z
    EJ --> Z
    EB --> Z
    ES --> Z
    K --> Z
```

## Request: mô tả một lần đọc, chưa phải vận chuyển

Đoạn dưới chỉ tạo object. Nó không gọi `fetch` và không gửi yêu cầu tới địa chỉ minh họa:

```js
const url = new URL("https://example.invalid/catalog");
url.searchParams.set("q", "sổ");

const wanted = new Request(url, {
  method: "GET",
  headers: new Headers({ Accept: "application/json" }),
  credentials: "omit"
});

console.log(wanted.method);                // GET
console.log(new URL(wanted.url).pathname);  // /catalog
console.log(wanted.headers.get("accept")); // application/json
console.log(wanted.body === null);         // true
```

`example.invalid` chỉ là nhãn địa chỉ cho bài tập; không cần mở nó. Dùng `URL` và `searchParams` tránh tự ghép ký tự tìm kiếm vào query string. Một query có dấu cách hay dấu tiếng Việt vẫn là một giá trị, không phải một đoạn cú pháp URL do bạn tự lắp.

Một `Request` mới có thể lấy yêu cầu cũ làm đầu vào rồi thay một số tùy chọn. Các thuộc tính như `url`, `method` không phải chỗ để gán trực tiếp; muốn đổi mô tả thì tạo yêu cầu mới. Riêng `headers` là một object có phương thức riêng, chịu các giới hạn của ngữ cảnh. [MDN, Request constructor](https://developer.mozilla.org/en-US/docs/Web/API/Request/Request).

```js
const original = new Request("https://example.invalid/catalog", {
  headers: { Accept: "application/json" }
});
const changed = new Request(original, {
  headers: { Accept: "text/plain" }
});

console.log(original.headers.get("accept")); // application/json
console.log(changed.headers.get("accept"));  // text/plain
```

Trong danh mục chỉ đọc, `GET` không có body. Không đưa body vào constructor của yêu cầu `GET` hoặc `HEAD`; nếu muốn mô tả bộ lọc cho bài này thì dùng query. Đó là lựa chọn đơn giản cho hợp đồng đang học, không phải lời khuyên đưa mọi dữ liệu nhạy cảm vào URL. Bài này chỉ chứa từ khóa giả, không có thông tin bí mật.

Hai chi tiết cần phân biệt:

- `credentials: "omit"` là một tùy chọn của Request. Đặt nó không có nghĩa là có một lượt mạng đã xảy ra, và cũng không thay thế việc phân quyền ở máy chủ.
- Một Request hợp lệ về cấu trúc không đảm bảo tài nguyên tồn tại, phản hồi phù hợp, hay trình duyệt được phép đọc nó.

## Headers: metadata có quy tắc, không phải bản đồ tùy ý

Với các header thông thường dùng trong bài, tên được tra cứu không phân biệt hoa thường. `get` lấy giá trị hoặc `null` khi thiếu; `has` kiểm tra sự hiện diện; `set` thay giá trị; `append` bổ sung; `delete` bỏ trường; có thể duyệt các cặp tên–giá trị. [MDN, Headers](https://developer.mozilla.org/en-US/docs/Web/API/Headers).

```js
const meta = new Headers();
meta.set("Accept", "application/json");
meta.append("X-Lesson-Label", "catalog");
meta.append("X-Lesson-Label", "offline");

console.log(meta.get("ACCEPT"));            // application/json
console.log(meta.get("x-lesson-label"));    // catalog, offline
console.log(meta.get("x-not-present"));     // null

meta.set("X-Lesson-Label", "single");
console.log(meta.get("x-lesson-label"));    // single
meta.delete("X-Lesson-Label");
console.log(meta.has("x-lesson-label"));    // false

for (const [name, value] of meta) {
  console.log(name, value);
}
```

Các header `X-Lesson-Label` ở đây chỉ là nhãn tự tạo trong object, không gửi tới đâu. Không suy rộng ví dụ ghép giá trị bằng dấu phẩy thành quy tắc xử lý mọi header HTTP; từng trường có ngữ nghĩa riêng.

### Accept và Content-Type nằm ở hai phía khác nhau

Trong bài tập:

- `Accept: application/json` trên Request diễn đạt kiểu phản hồi ứng dụng mong nhận.
- `Content-Type: application/json` trên Response mô tả nội dung body mà fixture trả.
- `Accept` không biến văn bản sai thành JSON; `Content-Type` cũng không bảo đảm body đúng JSON.
- `response.json()` là thao tác đọc/giải mã, không phải phép kiểm tra tất cả điều kiện của hợp đồng.

Ứng dụng sẽ tự kiểm tra `Content-Type` để báo sai hợp đồng sớm. Nó chỉ chấp nhận media type `application/json`, cho phép tham số như `; charset=utf-8`. Đây là hợp đồng hẹp có chủ đích của danh mục, không phải bộ phân tích MIME tổng quát và không tự nhận mọi kiểu có hậu tố `+json`.

### Không dùng fixture để kết luận về header trên mạng

Headers có cơ chế giới hạn thao tác tùy ngữ cảnh; phản hồi do `fetch` trả có headers bất biến. Các header request bị cấm hoặc header response không được lộ ra không trở nên khả dụng chỉ vì bạn có thể tạo `new Headers()` trong bộ nhớ. [WHATWG Fetch, Headers class](https://fetch.spec.whatwg.org/#headers-class).

Vì vậy, thử sửa headers của `new Response(...)` không chứng minh bạn sửa được headers của phản hồi mạng. Bài này không đặt header do trình duyệt quản lý, không thử đọc cookie, không sửa CORS và không thực hiện thí nghiệm vượt rào truy cập.

## Response: có metadata, còn body cần được đọc

Một response tự tạo đủ để tách hai giai đoạn quan sát:

```js
async function inspectSyntheticResponse() {
  const response = new Response('{"items":[]}', {
    status: 200,
    headers: { "Content-Type": "application/json" }
  });

  console.log(response.status);   // 200
  console.log(response.ok);       // true
  console.log(response.bodyUsed); // false

  const data = await response.json();
  console.log(data.items.length); // 0
  console.log(response.bodyUsed); // true
}

inspectSyntheticResponse().catch(console.error);
```

`ok` phản ánh khoảng trạng thái 200–299, không kiểm tra JSON hay nghiệp vụ. `json()` trả Promise và có thể giải mã ra object, array, chuỗi, số hoặc giá trị JSON khác; tên phương thức không hứa rằng kết quả có trường `items`. Lỗi cú pháp JSON và lỗi không đọc được body là hai nhóm cần nghĩ riêng. [MDN, Response.json](https://developer.mozilla.org/en-US/docs/Web/API/Response/json).

Trong response synthetic vừa tạo, `type` là `"default"`, `url` là chuỗi rỗng và không có lịch sử chuyển hướng. Bạn biết địa chỉ yêu cầu từ `Request`, không được gán rằng `response.url` của fixture đã chứng minh địa chỉ cuối cùng trên mạng. Các giá trị như `"basic"`, `"cors"`, `"opaque"` có ngữ cảnh khác; ví dụ này không tái tạo chúng.

### Body không phải một chuỗi có thể đọc lại tùy ý

Đối với body có dữ liệu, hãy chọn một đường đọc và lưu kết quả đã đọc nếu cần dùng nhiều lần:

```js
async function consumeOnce() {
  const response = new Response('{"items":[]}');
  const data = await response.json();
  console.log(JSON.stringify(data)); // dùng lại data, không đọc lại response

  try {
    await response.text();
  } catch (error) {
    console.log(error.name); // TypeError: body đã được dùng
  }
}

consumeOnce().catch(console.error);
```

Nếu thực sự cần hai người đọc một body nhỏ, tạo `clone()` trước khi bắt đầu tiêu thụ:

```js
async function twoReaders() {
  const response = new Response('{"items":[]}');
  const forText = response.clone();
  const [data, text] = await Promise.all([
    response.json(),
    forText.text()
  ]);
  console.log(data.items.length, text); // 0 và chuỗi JSON
}

twoReaders().catch(console.error);
```

Clone không gửi lại yêu cầu. Nó cũng không miễn phí: hai nhánh đọc lệch tốc độ có thể làm tăng phần dữ liệu được giữ trong bộ nhớ. Không thêm clone vào mọi lần đọc chỉ để ghi log; với dữ liệu nghiệp vụ đã giải mã, thường nên log một bản tóm tắt thay vì toàn bộ body. [MDN, Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone).

`bodyUsed === false` cũng không phải giấy bảo đảm mọi thao tác đọc đều khả dụng: stream có thể đang bị khóa bởi reader dù chưa được đọc. Bài tập chính dùng một người đọc duy nhất và không lấy reader trực tiếp, nên tránh được sự cạnh tranh đó. [WHATWG Fetch, Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

## Promise của fetch: thành công ở tầng nào?

Khi dùng API trình duyệt thật, `fetch(input, init)` trả Promise cho Response; một phản hồi HTTP như 404 không tự khiến Promise đó rejected. Lỗi mạng khiến luồng fetch thất bại; thao tác hủy cũng có đường lỗi riêng. Bài này không gọi native `fetch`, nhưng luồng ứng dụng được thiết kế để không đồng nhất HTTP lỗi với Promise rejected. [MDN, Window.fetch](https://developer.mozilla.org/en-US/docs/Web/API/Window/fetch).

| Mốc | Ví dụ | Bước kế tiếp của ứng dụng |
| --- | --- | --- |
| Tạo mô tả | Từ khóa quá dài | Báo lỗi đầu vào, chưa gọi transport |
| Chờ Response | Transport fixture chủ động reject | Báo chưa nhận được Response từ fixture |
| Có Response | HTTP 404, `ok === false` | Tạo lỗi HTTP của ứng dụng |
| Có Response thành công | HTTP 200 nhưng `text/plain` | Báo sai kiểu nội dung theo hợp đồng |
| Đọc body | Stream fixture bị lỗi | Báo lỗi đọc body |
| Giải mã | Body chứa JSON bị thiếu dấu đóng | Báo lỗi JSON |
| Kiểm tra dữ liệu | JSON hợp lệ nhưng `items` là chuỗi | Báo sai hình dạng |
| Dựng giao diện | `items: []` hợp lệ | Hiện “không có kết quả”, không báo lỗi |

`pending`, `fulfilled`, `rejected` là trạng thái của một Promise. Sau khi settled, Promise không chuyển lại sang pending để phục vụ lần tìm kiếm kế tiếp. Mỗi lần tải có Promise riêng. `.then()` tạo một Promise tiếp theo; `return` giá trị hoặc Promise bên trong callback quyết định chuỗi sẽ chờ gì. [ECMAScript, Promise Objects](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-objects).

Hai cách dưới cùng thể hiện ý tưởng “chờ response rồi chờ body”; `transport` là hàm được truyền vào, không phải tên khác của API mạng:

```js
function readWithThen(transport, request) {
  return transport(request).then((response) => {
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json(); // phải return để nối Promise đọc body
  });
}

async function readWithAwait(transport, request) {
  const response = await transport(request);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return await response.json();
}
```

Hai hàm rút gọn này chưa kiểm tra kiểu nội dung và hình dạng dữ liệu; không dùng thay hàm đầy đủ bên dưới. Nếu bỏ `return` trong callback thứ nhất, callback tiếp theo có thể nhận `undefined`, còn lỗi đọc body có thể bị tách khỏi chuỗi bạn đang bắt. `await` không biến bước đọc body thành đồng bộ và cũng không chặn toàn bộ trình duyệt như một vòng lặp tính toán dài.

Một `catch` ở cuối có thể nhận lỗi tự `throw` ở bước kiểm tra HTTP; việc đó không chứng minh native fetch đã reject vì mã 404. Khi chẩn đoán, ghi rõ vị trí tạo lỗi thay vì chỉ đọc tên `TypeError` rồi đoán chắc đó là mất mạng.

## Ví dụ hoàn chỉnh: danh mục chỉ đọc, hoàn toàn ngoại tuyến

### Hợp đồng và giới hạn

Lưu khối HTML dưới thành một file thử nghiệm trên máy của bạn rồi mở bằng trình duyệt có `Request`, `Response`, `Headers`, `ReadableStream`. Không cần chạy máy chủ, cài package hay bật kết nối Internet. Đây là chỉ dẫn để người học tự tạo trang thực hành, không phải đường dẫn tới một tài nguyên mạng.

Các nút trong trang chỉ gửi sự kiện cho JavaScript nội bộ. `catalogFixture` là hàm `async` tự viết, nhận Request và trả Response synthetic. Nó **không gọi `fetch`**, không gọi XMLHttpRequest, không dùng socket, không mở tab, không thay location và không ghi storage. Mỗi lần gọi tạo Response mới để không chia sẻ body đã tiêu thụ giữa hai lượt.

Dữ liệu cố định:

| id | name | quantity |
| --- | --- | --- |
| `notebook` | Sổ kẻ ngang | 12 |
| `pencil` | Bút chì | 24 |
| `ruler` | Thước kẻ | 8 |

Hợp đồng thành công: phản hồi `ok` (200–299), không phải 204; kiểu `application/json`; object chứa `items`, là array tối đa 10 phần tử. Các fixture thành công trong trang dùng HTTP 200. Mỗi phần tử có `id` duy nhất đúng dạng slug chữ thường, `name` không rỗng và dài tối đa 70 code unit, `quantity` là số nguyên an toàn không âm. Từ khóa tối đa 40 code unit sau trim. Các giới hạn độ dài dùng `.length`, không giả định bằng số ký tự người dùng cảm nhận.

Chính sách riêng: HTTP 204 không phù hợp endpoint này vì màn hình mong JSON có `items`; không cố parse body rỗng. Đây không phải kết luận rằng 204 là HTTP thất bại. Lỗi HTTP có ưu tiên trước lỗi kiểu nội dung; ứng dụng không đọc body lỗi HTTP để hiển thị.

### Trang HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh mục ngoại tuyến — Request và Response</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      max-width: 48rem; padding: 0 1rem; color: #192630; }
    fieldset { display: grid; gap: .8rem; border: 1px solid #9ca9b3; }
    label { display: grid; gap: .25rem; }
    input, select, button { font: inherit; padding: .5rem; }
    button { width: fit-content; }
    :focus-visible { outline: 3px solid #175fcc; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #edf2f6; padding: 1rem; }
  </style>
</head>
<body>
  <main>
    <h1>Danh mục đồ dùng học tập</h1>
    <p>Fixture ngoại tuyến. Không gửi yêu cầu mạng.</p>
    <form id="catalog-form">
      <fieldset id="controls">
        <legend>Chọn một lần đọc giả lập</legend>
        <label for="query">Từ khóa (tối đa 40 code unit sau trim)
          <input id="query" name="q" type="text" maxlength="80"
            autocomplete="off">
        </label>
        <label for="scenario">Kịch bản fixture
          <select id="scenario" name="scenario">
            <option value="success">200 — danh mục hợp lệ</option>
            <option value="empty">200 — mảng rỗng</option>
            <option value="http404">404 — phản hồi HTTP lỗi</option>
            <option value="wrong-type">200 — sai Content-Type</option>
            <option value="bad-json">200 — JSON sai cú pháp</option>
            <option value="bad-shape">200 — JSON sai hình dạng</option>
            <option value="no-content">204 — không có body</option>
            <option value="reject">Fixture reject trước Response</option>
            <option value="body-error">200 — stream body bị lỗi</option>
          </select>
        </label>
        <button type="submit">Đọc fixture</button>
      </fieldset>
    </form>
    <p id="status" role="status" aria-live="polite" aria-atomic="true">
      Chưa đọc fixture.
    </p>
    <ul id="items" aria-label="Kết quả danh mục"></ul>
    <h2>Nhật ký của lượt hiện tại</h2>
    <pre id="trace">Chưa có nhật ký.</pre>
  </main>
  <script>
    "use strict";

    const CATALOG_URL = "https://example.invalid/catalog";
    const GOODS = [
      { id: "notebook", name: "Sổ kẻ ngang", quantity: 12 },
      { id: "pencil", name: "Bút chì", quantity: 24 },
      { id: "ruler", name: "Thước kẻ", quantity: 8 }
    ];
    const SCENARIOS = new Set([
      "success", "empty", "http404", "wrong-type", "bad-json",
      "bad-shape", "no-content", "reject", "body-error"
    ]);

    class CatalogFailure extends Error {
      constructor(kind, message, status = null) {
        super(message);
        this.name = "CatalogFailure";
        this.kind = kind;
        this.status = status;
      }
    }

    function buildRequest(rawQuery) {
      if (typeof rawQuery !== "string") {
        throw new CatalogFailure("input", "Từ khóa phải là chuỗi.");
      }
      const query = rawQuery.trim();
      if (query.length > 40) {
        throw new CatalogFailure("input", "Từ khóa dài quá 40 code unit.");
      }
      const url = new URL(CATALOG_URL);
      url.searchParams.set("q", query);
      return new Request(url, {
        method: "GET",
        headers: new Headers({ Accept: "application/json" }),
        credentials: "omit"
      });
    }

    function makeJSONResponse(value, status = 200) {
      return new Response(JSON.stringify(value), {
        status,
        headers: {
          "Content-Type": "application/json; charset=utf-8",
          "X-Catalog-Fixture": "offline"
        }
      });
    }

    async function catalogFixture(request, scenario) {
      // Hàm do bài học tự viết; không phải native fetch.
      if (!(request instanceof Request)) {
        throw new TypeError("Fixture cần Request cùng realm.");
      }
      const url = new URL(request.url);
      const expected = new URL(CATALOG_URL);
      if (request.method !== "GET" || request.body !== null ||
          url.origin !== expected.origin || url.pathname !== expected.pathname) {
        throw new TypeError("Fixture chỉ nhận GET danh mục đã định.");
      }
      if (!SCENARIOS.has(scenario)) {
        throw new TypeError("Kịch bản fixture không hợp lệ.");
      }
      // Nhường về hàng đợi Promise; đây không phải độ trễ mạng.
      await Promise.resolve();

      switch (scenario) {
        case "reject":
          throw new TypeError("Fixture chủ động reject trước Response.");
        case "http404":
          return makeJSONResponse({ message: "Không có danh mục giả." }, 404);
        case "wrong-type":
          return new Response('{"items":[]}', {
            status: 200,
            headers: { "Content-Type": "text/plain" }
          });
        case "bad-json":
          return new Response('{"items":[', {
            status: 200,
            headers: { "Content-Type": "application/json" }
          });
        case "bad-shape":
          return makeJSONResponse({ items: "không phải array" });
        case "no-content":
          return new Response(null, { status: 204 });
        case "body-error": {
          const brokenBody = new ReadableStream({
            start(controller) {
              controller.error(new TypeError("Lỗi stream fixture."));
            }
          });
          return new Response(brokenBody, {
            status: 200,
            headers: { "Content-Type": "application/json" }
          });
        }
        case "empty":
          return makeJSONResponse({ items: [] });
        default: {
          const query = (url.searchParams.get("q") || "")
            .toLocaleLowerCase("vi");
          const items = GOODS.filter((item) =>
            item.name.toLocaleLowerCase("vi").includes(query)
          );
          return makeJSONResponse({ items });
        }
      }
    }

    function validateCatalog(value) {
      const fail = () => {
        throw new CatalogFailure("shape", "Dữ liệu không đúng hợp đồng danh mục.");
      };
      if (value === null || typeof value !== "object" ||
          Array.isArray(value) || !Array.isArray(value.items) ||
          value.items.length > 10) {
        fail();
      }
      const ids = new Set();
      return value.items.map((item) => {
        if (item === null || typeof item !== "object" || Array.isArray(item) ||
            typeof item.id !== "string" || !/^[a-z][a-z0-9-]{0,19}$/.test(item.id) ||
            ids.has(item.id) || typeof item.name !== "string" ||
            item.name.trim().length === 0 || item.name.length > 70 ||
            !Number.isSafeInteger(item.quantity) || item.quantity < 0) {
          fail();
        }
        ids.add(item.id);
        return { id: item.id, name: item.name, quantity: item.quantity };
      });
    }

    async function loadCatalog(rawQuery, { transport, scenario, trace }) {
      const request = buildRequest(rawQuery);
      trace(`Request: ${request.method} ${request.url}`);
      trace(`Accept: ${request.headers.get("accept")}`);
      trace("Chờ Promise A của transport fixture...");

      let response;
      try {
        response = await transport(request, scenario);
      } catch {
        throw new CatalogFailure("transport", "Fixture chưa trả được Response.");
      }
      if (!(response instanceof Response)) {
        throw new CatalogFailure("adapter", "Transport không trả Response cùng realm.");
      }
      trace(`Promise A fulfilled: status=${response.status}, ok=${response.ok}`);
      trace(`Synthetic: type=${response.type}, url=${JSON.stringify(response.url)}`);
      trace(`Trước đọc: bodyUsed=${response.bodyUsed}`);

      if (!response.ok) {
        throw new CatalogFailure("http", `HTTP ${response.status} từ fixture.`,
          response.status);
      }
      if (response.status === 204) {
        throw new CatalogFailure("empty-body", "Endpoint này cần JSON, không nhận 204.",
          response.status);
      }
      const contentType = response.headers.get("content-type") || "";
      const mediaType = contentType.split(";", 1)[0].trim().toLowerCase();
      if (mediaType !== "application/json") {
        throw new CatalogFailure("media", "Phản hồi không có kiểu application/json.");
      }
      trace("Chờ Promise B của response.json()...");

      let value;
      try {
        value = await response.json();
      } catch (error) {
        if (error instanceof SyntaxError) {
          throw new CatalogFailure("json", "Body không phải JSON hợp lệ.");
        }
        throw new CatalogFailure("body", "Không đọc được body của fixture.");
      }
      trace(`Promise B fulfilled; sau đọc: bodyUsed=${response.bodyUsed}`);
      const items = validateCatalog(value);
      trace(`Hợp đồng dữ liệu hợp lệ: ${items.length} mục.`);
      return items;
    }

    const form = document.querySelector("#catalog-form");
    const controls = document.querySelector("#controls");
    const queryInput = document.querySelector("#query");
    const scenarioInput = document.querySelector("#scenario");
    const statusNode = document.querySelector("#status");
    const list = document.querySelector("#items");
    const traceNode = document.querySelector("#trace");
    let running = false;

    function renderItems(items) {
      const fragment = document.createDocumentFragment();
      for (const item of items) {
        const li = document.createElement("li");
        li.textContent = `${item.name} — số lượng: ${item.quantity}`;
        fragment.append(li);
      }
      list.replaceChildren(fragment);
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (running) return;
      running = true;
      const rawQuery = queryInput.value;
      const scenario = scenarioInput.value;
      controls.disabled = true;
      list.replaceChildren();
      statusNode.textContent = "Đang đọc fixture ngoại tuyến...";
      traceNode.textContent = "";
      const lines = [];
      const trace = (line) => {
        lines.push(line);
        traceNode.textContent = lines.join("\n");
      };
      try {
        const items = await loadCatalog(rawQuery, {
          transport: catalogFixture,
          scenario,
          trace
        });
        renderItems(items);
        statusNode.textContent = items.length === 0
          ? "Danh mục hợp lệ, không có kết quả."
          : `Đã đọc ${items.length} mục từ fixture ngoại tuyến.`;
      } catch (error) {
        if (error instanceof CatalogFailure) {
          statusNode.textContent = `[${error.kind}] ${error.message}`;
          trace(`Dừng ở nhóm lỗi: ${error.kind}`);
        } else {
          statusNode.textContent = "Lỗi ngoài dự kiến trong trang thực hành.";
          trace("Dừng: lỗi ngoài dự kiến; kiểm tra Console khi phát triển.");
          console.error(error);
        }
      } finally {
        controls.disabled = false;
        running = false;
      }
    });
  </script>
</body>
</html>
```

### Đọc thiết kế trước khi bấm thử

`buildRequest` không biết DOM. Nó trả một Request cho địa chỉ cố định, không cho nhập URL tùy ý. Điều này giúp fixture có phạm vi rõ ràng. `catalogFixture` kiểm tra đúng tuyến danh mục và phương thức GET trước khi chọn kịch bản. Từ khóa chỉ lọc mảng có sẵn, không mở đường gọi mạng.

`makeJSONResponse` không phải `response.json()`: hàm đầu tạo Response chứa chuỗi JSON; phương thức sau tiêu thụ body của Response để trả giá trị JavaScript. Đặt hai tên ở hai phía của mũi tên sẽ tránh nhầm mã hóa với giải mã.

`loadCatalog` nhận `transport` qua tham số để kiểm tra lớp ứng dụng mà không thay thế `window.fetch` toàn cục. Mỗi hàm có ranh giới trách nhiệm riêng: tạo mô tả, cung cấp fixture, kiểm tra phản hồi, kiểm tra dữ liệu, rồi hiển thị. Trong bài này chỉ truyền `catalogFixture`, không đổi sang transport thật.

Nhóm `transport` nghĩa là lời gọi fixture không cho Response; nhóm `body` nghĩa là đã có Response nhưng bước đọc không hoàn tất. `body-error` dựng stream lỗi trong bộ nhớ nhằm quan sát khác biệt đó. Nó không mô phỏng chính xác kết nối mạng bị đứt, nén HTTP, thời điểm abort hay bộ đệm trình duyệt.

Kiểm tra `instanceof` trong trang là hợp đồng cùng realm, thuận tiện vì các object được tạo ngay trong cùng trang. Không sao chép kiểm tra này làm bộ phát hiện Response tổng quát giữa iframe/realm. Bộ phân loại `SyntaxError` cũng dựa vào cùng môi trường trong ví dụ; đây không phải công cụ suy ra nguyên nhân mọi sự cố trên Internet.

Khi người học gửi form, UI chụp từ khóa và kịch bản, khóa fieldset, xóa kết quả cũ, rồi chờ lượt hiện tại. Cờ `running` còn chặn sự kiện submit được gửi lại bằng mã trong lúc chờ. Ví dụ **tuần tự hóa** các lượt; nó không dạy thuật toán “kết quả mới nhất thắng” cho nhiều lượt đồng thời. `finally` mở lại điều khiển cả khi thành công lẫn lỗi. Không gọi lại tự động, không retry và không có thao tác ngoài trang cần hoàn tác.

`textContent` bảo đảm tên danh mục được dùng làm văn bản, không được ghép thành markup. Không đặt body lỗi, stack trace, URL tùy ý hay nội dung máy chủ trực tiếp vào `innerHTML`. `role="status"` cung cấp vùng thông báo, nhưng vẫn cần kiểm tra bằng bàn phím và công nghệ hỗ trợ thật; đọc code hay test DOM giả không chứng minh trải nghiệm đọc màn hình.

Tìm kiếm ở đây không bỏ dấu: `sổ` có thể khớp `Sổ kẻ ngang`, còn `so` không được hứa sẽ khớp. Đó là phạm vi phép lọc trong fixture, không liên quan Fetch API.

## Kế hoạch kiểm tra có thể lặp lại

Chạy từng ca riêng. Nhật ký chỉ phản ánh lượt hiện tại, không giữ dữ liệu giữa lần tải lại trang. Đặt DevTools Console cạnh trang để xem lỗi ngoài dự kiến, không dùng việc Console im lặng làm bằng chứng duy nhất.

| Ca | Thao tác | Kết quả mong đợi | Bằng chứng phải đọc |
| --- | --- | --- | --- |
| 1 | success, từ khóa rỗng | 3 mục với số lượng 12, 24, 8 | A fulfilled, B fulfilled, bodyUsed false → true |
| 2 | success, nhập `SỔ` | 1 mục Sổ kẻ ngang | URL chứa q, hợp đồng 1 mục |
| 3 | success, nhập `không có` | Không có kết quả, không có nhãn lỗi | Hợp đồng 0 mục, không phải catch |
| 4 | empty | Mảng rỗng hợp lệ | HTTP 200 và cả hai Promise fulfilled |
| 5 | http404 | `[http]` | Có A fulfilled; không có “Chờ Promise B” |
| 6 | wrong-type | `[media]` | Có Response 200 nhưng không gọi json |
| 7 | bad-json | `[json]` | Có “Chờ Promise B”, không có B fulfilled |
| 8 | bad-shape | `[shape]` | B đã fulfilled rồi mới lỗi dữ liệu |
| 9 | no-content | `[empty-body]` | 204, ok true, không đọc JSON |
| 10 | reject | `[transport]` | Không có dòng A fulfilled |
| 11 | body-error | `[body]` | A fulfilled; B không fulfilled |
| 12 | success, nhập 41 chữ `a` | `[input]` | Không có dòng Request/transport |
| 13 | Sau bất kỳ lỗi nào, chọn success rồi gửi lại | Đọc bình thường | Fieldset được mở lại, log mới không lẫn lượt trước |
| 14 | Bàn phím: Tab đến các trường, gửi bằng Enter | Cùng luồng submit | Không reload trang, focus nhìn thấy được |

Ca 12: input có `maxlength="80"` để bạn vẫn nhập được 41 code unit và quan sát kiểm tra JavaScript. Khi chỉ nhập khoảng trắng, `trim()` đưa về truy vấn rỗng nên nhận toàn bộ danh mục, không báo lỗi bắt buộc nhập.

Ở ca 5, không tìm một lỗi network tự nhiên: 404 là response cố ý tạo trong bộ nhớ. Ở ca 10, không cần tắt Wi-Fi: fixture reject vì nhánh code được chọn. Ở ca 11, không thử phá một kết nối: stream lỗi được tạo nội bộ.

Một lượt hoàn chỉnh của ca 1 có dạng:

```text
Request: GET https://example.invalid/catalog?q=
Accept: application/json
Chờ Promise A của transport fixture...
Promise A fulfilled: status=200, ok=true
Synthetic: type=default, url=""
Trước đọc: bodyUsed=false
Chờ Promise B của response.json()...
Promise B fulfilled; sau đọc: bodyUsed=true
Hợp đồng dữ liệu hợp lệ: 3 mục.
```

Dòng đầu là `Request.url`, không phải `Response.url`. Từ khóa khác có thể được mã hóa trong URL; không yêu cầu chuỗi hiển thị giống nguyên văn từ khóa.

### Những gì kiểm tra được và chưa được

| Loại bằng chứng | Có thể chứng minh | Không chứng minh |
| --- | --- | --- |
| Đọc nguồn và kiểm tra cú pháp | Mã có cấu trúc hợp lệ, không có lời gọi mạng trong lab | Trình duyệt đã chạy UI đúng |
| Test bằng các API native của Node | Hành vi constructor/body và kết quả hàm với implementation Node đang chạy | Native fetch trong Chrome/Firefox/Safari, CORS hay network |
| Gọi hàm với transport fixture | Các nhánh kiểm tra và lỗi do ứng dụng tự thiết kế | DNS, TLS, HTTP thật, cache, header thực tế |
| Mock DOM trong test | Lệnh dựng text, xóa danh sách, mở/khóa cờ theo mô hình mock | Layout, focus thật, điều hướng form và thông báo của screen reader |
| Người học mở trang thật | Tương tác và hiển thị trong trình duyệt vừa dùng | Trình duyệt khác, kết nối thật, mọi tổ hợp thiết bị/AT |

Không ghi “Fetch đã được kiểm chứng end-to-end” sau khi chỉ gọi `catalogFixture`. Tên kiểm thử tốt hơn là “loadCatalog phân loại fixture 404 thành lỗi http mà không đọc body”. Khẳng định càng hẹp, bằng chứng càng có ích.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Cứ A fulfilled là dựng danh mục | A chỉ cho Response; B và validator còn có thể lỗi. Ca `bad-shape` có cả A và B fulfilled nhưng dữ liệu vẫn sai. | Chỉ gọi `renderItems` sau `validateCatalog`; đọc log xem đã qua A, B hay hợp đồng. |
| Chỉ đặt `catch` để bắt 404 | HTTP 404 không tự làm Promise fetch rejected; thiếu cổng trạng thái có thể dùng body lỗi như thành công. | Giữ `if (!response.ok)` tại `loadCatalog` để tự tạo `CatalogFailure("http", ...)`, không lặp kiểm tra trong renderer. |
| Tin `Content-Type` JSON bảo đảm nội dung đúng | `bad-json` có đúng header nhưng cú pháp hỏng; `wrong-type` trông như JSON nhưng trái hợp đồng media type. | Kiểm tra header trước; vẫn bắt lỗi `json()` và kiểm tra hình dạng sau đó. Không suy ra dữ liệu đúng chỉ từ header. |
| Đọc `text()` để log rồi đọc `json()` trên cùng body | Với body có dữ liệu, lần đọc sau có thể bị từ chối. Trả `[]` từ catch sẽ biến lỗi lập trình thành danh mục trống giả. | Đọc một lần rồi dùng lại giá trị; chỉ clone trước khi đọc khi thật sự cần hai người đọc và đã cân nhắc bộ nhớ. |
| Gọi `json()` cho 204 giống 200 | 204 là thành công HTTP nhưng không phù hợp endpoint yêu cầu JSON `items`; parser sẽ làm nhãn lỗi trở nên khó hiểu. | Cổng `status === 204` tạo `empty-body` trước parser. Endpoint khác có thể quy định 204 hợp lệ, không áp chính sách này cho mọi API. |
| Mong `new Response` status 404 tự throw, hoặc gán body chuỗi rỗng cho 204 | 404 tạo Response có `ok === false`; constructor chỉ từ chối đầu vào không hợp lệ riêng, trong đó có body khác null cho trạng thái cấm body. | Tạo `new Response(null, { status: 204 })`; phân biệt lỗi constructor với lỗi do ứng dụng tạo từ status. |
| Báo fixture chạy là ứng dụng triển khai đã hoạt động offline | Dữ liệu có sẵn trong script, không có Service Worker hay cache. Test này không chứng minh trang thật tải được khi mất mạng. | Gọi đúng tên “test fixture danh mục”; tách cache, hủy, retry, streaming lớn, xác thực và chính sách origin thành phép thử/chủ đề riêng. |
| Bỏ `return response.json()` trong `then` | Chuỗi ngoài có thể nhận `undefined` trước khi body xong; lỗi body bị tách khỏi catch mong đợi. | Trả Promise đọc body từ callback; giữ catch transport trước các cổng HTTP/body để không đổi mọi lỗi thành `transport`. |

## Bài thực hành

Thực hiện từng bài trong bản sao trang ngoại tuyến; không đổi `transport` sang native fetch. Các đoạn đáp án dùng lại hàm và biến của trang HTML; đặt chúng trong cùng `script` sau phần khai báo, hoặc trong một harness cùng scope. Không gửi dữ liệu hay yêu cầu tới `example.invalid`.

### Bài 1. Chụp hai tầng kết quả

Đầu vào là chuỗi `" SỔ "` và Response synthetic chứa `{"items":[]}` với status 200, Content-Type JSON. Viết hàm async `inspectOne` dùng `buildRequest`, `makeJSONResponse`, trả object có `query` sau trim, `method`, `accept`, `status`, `ok`, `before` và `after` của `bodyUsed`, `count` sau giải mã. Đầu ra phải phân biệt truy vấn `SỔ` với URL đã mã hóa, số mục 0 với lỗi và Request với Response; không cần DOM.

### Bài 2. Mở rộng độ phủ hợp đồng và render text

Dùng bản ghi gốc `{ id: "pencil", name: "Bút chì", quantity: 24 }`. Tạo ba payload độc lập: hai bản ghi cùng ID; số lượng `-1`; số lượng chuỗi `"12"`. Chạy validator và thu ba nhãn lỗi, không tự chuyển kiểu. Tạo payload thứ tư hợp lệ có tên `Nhãn <b>minh họa</b>` rồi render bằng hàm của trang. Nộp object gồm ba nhãn `shape`, text hiển thị đầy đủ và số phần tử `b` bên trong danh sách bằng 0. Khi chạy qua UI trong bản sao fixture, mỗi lỗi còn phải xóa kết quả cũ và mở điều khiển lại.

### Bài 3. Khóa stream khác với đã tiêu thụ body

Tạo `new Response('{"items":[]}')`. Giữ reader bằng `response.body.getReader()` nhưng chưa gọi `read`; ghi `locked` và `bodyUsed` rồi thử `json()`. Sau khi bắt lỗi, `releaseLock()`, đọc JSON một lần và thử `text()` thêm lần nữa. Viết hàm async `inspectLockedBody` trả trạng thái và tên hai lỗi. Giải thích vì sao lần đầu lỗi không cho phép kết luận body đã được đọc, còn lần đọc thêm sau JSON lại sai.

### Bài 4. Chuỗi then/catch có cùng cổng kiểm tra

Viết `loadCatalogWithThen` không dùng `async/await`. Giữ nguyên đầu vào, các dòng trace, thứ tự cổng kiểm tra và nhóm lỗi của `loadCatalog`, bao gồm đầu vào sai và transport trả object không phải Response. Bắt riêng transport; trả Promise của `response.json()` vào chuỗi; không nuốt lỗi thành mảng rỗng. Chạy cả chín scenario, ba truy vấn thành công trong bảng kiểm tra, đầu vào 41 chữ `a` và một transport trả `{}`. Đầu ra của hai phiên bản phải cùng mảng hoặc cùng `kind/status` và cùng trace theo từng ca; không yêu cầu số microtask giống nhau.

### Bài 5. Báo cáo bằng chứng và kế hoạch phục hồi UI

Với `http404`, `bad-json` và `body-error`, viết ba câu báo cáo độc lập, mỗi câu có lớp đang thử, fixture đầu vào, trạng thái A/B và kết quả quan sát. Sau đó lập ba ca nghiệm thu UI: thành công → lỗi → thành công; hai submit cùng lượt chờ; hai lượt thành công nối tiếp. Mỗi ca phải có thao tác và điều kiện đạt về kết quả cũ, `running`/fieldset, trace hoặc Response mới. Phân biệt phần chạy được bằng mock DOM với bàn phím/AT cần trình duyệt thật; không suy ra máy chủ, mạng chậm hay CORS từ fixture.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

```js
async function inspectOne() {
  const request = buildRequest(" SỔ ");
  const response = makeJSONResponse({ items: [] });
  const before = response.bodyUsed;
  const value = await response.json();
  return {
    query: new URL(request.url).searchParams.get("q"),
    method: request.method,
    accept: request.headers.get("ACCEPT"),
    status: response.status,
    ok: response.ok,
    before,
    after: response.bodyUsed,
    count: validateCatalog(value).length
  };
}
```

Kết quả là `{ query: "SỔ", method: "GET", accept: "application/json", status: 200, ok: true, before: false, after: true, count: 0 }`. `URLSearchParams.get` trả lại giá trị truy vấn đã giải mã, không so chuỗi URL với từ khóa thô. Mảng rỗng vẫn qua validator; thay vì báo lỗi, UI sẽ chọn thông báo không kết quả.

### Đáp án bài 2

```js
function inspectContractCases() {
  const base = { id: "pencil", name: "Bút chì", quantity: 24 };
  const cases = [
    { items: [base, { ...base }] },
    { items: [{ ...base, quantity: -1 }] },
    { items: [{ ...base, quantity: "12" }] }
  ];
  const kinds = cases.map((value) => {
    try {
      validateCatalog(value);
      return "accepted";
    } catch (error) {
      if (!(error instanceof CatalogFailure)) throw error;
      return error.kind;
    }
  });
  const literal = {
    items: [{ ...base, name: "Nhãn <b>minh họa</b>" }]
  };
  renderItems(validateCatalog(literal));
  return {
    kinds,
    text: list.firstElementChild.textContent,
    boldElements: list.querySelectorAll("b").length
  };
}
```

Đầu ra: `kinds` là `["shape", "shape", "shape"]`, `text` là `"Nhãn <b>minh họa</b> — số lượng: 24"` và `boldElements` là 0. Validator kiểm tra ID duy nhất, số nguyên an toàn không âm, không ép kiểu. Renderer đưa chuỗi vào text node; đây chỉ là kiểm tra hiển thị văn bản thông thường, không phải bài khai thác. Test hàm này chưa chứng minh phục hồi form: muốn kiểm tra phần đó, đưa từng payload vào nhánh fixture trong bản sao, gửi sau một lượt success rồi đối chiếu ca UI ở bài 5.

### Đáp án bài 3

```js
async function inspectLockedBody() {
  const response = new Response('{"items":[]}');
  const reader = response.body.getReader();
  const locked = response.body.locked;
  const before = response.bodyUsed;
  let lockedError = null;
  try {
    await response.json();
  } catch (error) {
    lockedError = error.name;
  } finally {
    reader.releaseLock();
  }
  const afterLockedAttempt = response.bodyUsed;
  const value = await response.json();
  let secondReadError = null;
  try {
    await response.text();
  } catch (error) {
    secondReadError = error.name;
  }
  return {
    locked, before, lockedError, afterLockedAttempt,
    count: value.items.length,
    afterRead: response.bodyUsed,
    secondReadError
  };
}
```

Kết quả lần lượt là `locked: true`, `before: false`, `lockedError: "TypeError"`, `afterLockedAttempt: false`, `count: 0`, `afterRead: true` và `secondReadError: "TypeError"`. Reader chưa đọc chỉ khóa stream; thuật toán tiêu thụ từ chối ngay khi stream bị khóa. Giải phóng khóa chưa tiêu thụ body nên lần JSON kế tiếp còn đọc được; sau đó chỉ dùng lại `value`, không đọc lại body.

### Đáp án bài 4

```js
function loadCatalogWithThen(rawQuery, { transport, scenario, trace }) {
  return Promise.resolve().then(() => {
    const request = buildRequest(rawQuery);
    trace("Request: " + request.method + " " + request.url);
    trace("Accept: " + request.headers.get("accept"));
    trace("Chờ Promise A của transport fixture...");
    return Promise.resolve()
      .then(() => transport(request, scenario))
      .catch(() => {
        throw new CatalogFailure("transport", "Fixture chưa trả được Response.");
      });
  }).then((response) => {
    if (!(response instanceof Response)) {
      throw new CatalogFailure("adapter", "Transport không trả Response cùng realm.");
    }
    trace("Promise A fulfilled: status=" + response.status + ", ok=" + response.ok);
    trace("Synthetic: type=" + response.type + ", url=" + JSON.stringify(response.url));
    trace("Trước đọc: bodyUsed=" + response.bodyUsed);
    if (!response.ok) {
      throw new CatalogFailure("http", "HTTP " + response.status + " từ fixture.",
        response.status);
    }
    if (response.status === 204) {
      throw new CatalogFailure("empty-body", "Endpoint này cần JSON, không nhận 204.",
        response.status);
    }
    const contentType = response.headers.get("content-type") || "";
    const mediaType = contentType.split(";", 1)[0].trim().toLowerCase();
    if (mediaType !== "application/json") {
      throw new CatalogFailure("media", "Phản hồi không có kiểu application/json.");
    }
    trace("Chờ Promise B của response.json()...");
    return response.json().catch((error) => {
      if (error instanceof SyntaxError) {
        throw new CatalogFailure("json", "Body không phải JSON hợp lệ.");
      }
      throw new CatalogFailure("body", "Không đọc được body của fixture.");
    }).then((value) => {
      trace("Promise B fulfilled; sau đọc: bodyUsed=" + response.bodyUsed);
      const items = validateCatalog(value);
      trace("Hợp đồng dữ liệu hợp lệ: " + items.length + " mục.");
      return items;
    });
  });
}
```

`Promise.resolve().then` ở ngoài đưa lỗi đồng bộ của `buildRequest` vào Promise, giống giao diện async ban đầu. Catch transport chỉ ôm lời gọi transport; lỗi HTTP/media/body/shape ở nhánh sau không bị đổi thành `transport`. Catch body đặt trước validator nên lỗi `shape` không bị đổi thành `body`. Callback trả Promise body để người gọi chờ cả luồng.

Kết quả đối chiếu bắt buộc: `success`/truy vấn rỗng có 3 mục, `SỔ` có 1 mục, `không có` có 0 mục; `empty` có 0 mục; các nhánh `http404, wrong-type, bad-json, bad-shape, no-content, reject, body-error` lần lượt cho `http, media, json, shape, empty-body, transport, body`. Đầu vào quá dài cho `input` trước dòng Request; transport trả `{}` cho `adapter` trước dòng A fulfilled. Status của lỗi `http404` là 404, `no-content` là 204, các nhóm khác giữ `null`. Mỗi lần so sánh phải gọi fixture mới để không chia sẻ body; số lần nhường microtask không phải hợp đồng so sánh.

### Đáp án bài 5

Ba câu báo cáo đủ phạm vi:

1. “Trong test `loadCatalog` với fixture `http404`, Promise A fulfilled với Response synthetic 404, B không được gọi, ứng dụng tạo lỗi `http` trước bước đọc body.”
2. “Trong test `loadCatalog` với fixture `bad-json`, A fulfilled với status 200, Promise B rejected, ứng dụng phân loại lỗi giải mã thành `json`; test không gọi mạng.”
3. “Trong test `loadCatalog` với fixture `body-error`, A fulfilled với status 200, B rejected vì stream nội bộ đã lỗi, ứng dụng trả nhóm `body`; chưa có bằng chứng về đường truyền thật.”

| Ca nghiệm thu | Thao tác cụ thể | Điều kiện đạt và ranh giới bằng chứng |
| --- | --- | --- |
| Thành công → lỗi → thành công | Gửi `success` rỗng; chờ xong, gửi lần lượt từng fixture lỗi trong ba báo cáo; sau mỗi lỗi gửi `success` rỗng. | Success có 3 mục; lượt lỗi xóa cả 3 mục, báo đúng kind; mỗi lượt kết thúc `running === false` và fieldset mở; success sau lỗi lại có 3 mục. Trace của lượt sau không giữ dòng của lượt trước. Mock có thể kiểm tra lệnh/biến; chưa chứng minh thông báo AT. |
| Hai submit trong cùng lượt chờ | Gửi success với `SỔ`; khi lượt đầu còn chờ đổi ô nhập bằng mã sang `Bút` và gửi submit thứ hai ngay, trước khi Promise đầu hoàn tất. | Chỉ một lượt được xử lý, log giữ truy vấn `SỔ` đã chụp, kết quả là Sổ kẻ ngang; lần thứ hai bị cờ `running` bỏ qua. Sau khi xong có thể gửi `Bút` để nhận Bút chì. Đây là tuần tự hóa, không phải kết quả mới nhất thắng. |
| Hai success nối tiếp | Gửi success rỗng, chờ xong rồi gửi lại. Trong harness cùng scope ghi nhận object Response từ mỗi lần gọi fixture. | Hai Response khác identity, mỗi body ban đầu chưa dùng và chỉ được đọc một lần; cả hai lượt đều có 3 mục, trace không tích lũy. Không tái dùng response đã đọc. |

Lượt “đổi bằng mã” là phép thử logic có chủ đích vì fieldset đang khóa; không mô tả đó là thao tác bàn phím người dùng thực hiện được lúc khóa. Một harness mock DOM có thể giữ Promise của callback submit để chờ kết thúc chính xác; nếu chỉ dispatch Event thật, `dispatchEvent` không trả Promise của listener. Bàn phím Tab/Enter, focus nhìn thấy và vùng `role="status"` phải kiểm tra riêng trong trình duyệt thật cùng AT; bảng này là kế hoạch nghiệm thu, không phải tuyên bố đã chạy các phép thử đó.

</details>

## Câu hỏi tự kiểm tra

1. Với `http404`, A fulfilled hay rejected, B có được gọi không và ai tạo lỗi tới catch cuối?
2. Với `bad-shape`, dòng log nào cho biết JSON đã giải mã xong mà danh mục vẫn bị từ chối?
3. Với `no-content`, tại sao `ok` là true nhưng ứng dụng không dựng danh mục?
4. Với `reject`, vì sao đổi thông báo thành “mất Internet” là kết luận thiếu căn cứ?
5. Hai lượt success liên tiếp có nên dùng cùng object Response không? Body gây vấn đề gì nếu tái dùng?
6. Sửa thành công `new Headers()` trong bộ nhớ có chứng minh sửa được headers của Response do native fetch trả về không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. A fulfilled với Response 404; B chưa được gọi. `loadCatalog` tự throw `CatalogFailure` nhóm `http` sau kiểm tra `ok`, không phải fixture/native fetch tự reject vì 404.
2. Dòng `Promise B fulfilled; sau đọc: bodyUsed=true` xuất hiện trước lỗi `shape`. Parser chỉ bảo đảm JSON hợp lệ; validator mới kiểm tra `items`.
3. `ok` chỉ xét status 200–299. Endpoint này yêu cầu JSON có `items` và chọn từ chối 204 trước parser; đó là chính sách ứng dụng, không phải đổi nghĩa thành công HTTP.
4. Fixture chủ động throw trong nhánh đã chọn, không đo kết nối thiết bị. Chỉ có thể báo chưa nhận được Response từ fixture; không suy ra nguyên nhân Internet.
5. Không. Mỗi lượt fixture tạo Response mới; tái dùng response có body đã đọc làm lượt đọc sau có thể lỗi. Promise của từng lượt cũng riêng, không reset Promise đã settled về pending.
6. Không. Headers có guard tùy ngữ cảnh; headers của phản hồi do fetch trả về bất biến, còn object tự tạo không có cùng ràng buộc. Test constructor không thử vận chuyển trình duyệt và không chứng minh quyền truy cập header mạng.

</details>

## Checklist trước khi xuất bản

- [ ] Giải thích được Request là mô tả và trong lab không có lời gọi native fetch/transport mạng.
- [ ] Đường dẫn fixture cố định, chỉ GET không body; truy vấn đi qua URLSearchParams, tối đa 40 code unit sau trim.
- [ ] Request có Accept JSON; kiểm tra Content-Type phản hồi độc lập theo hợp đồng hẹp đã công bố.
- [ ] Có Response mới mỗi lượt; không dùng lại body đã tiêu thụ, không thêm clone vô cớ.
- [ ] Fixture 404 vào nhóm http trước parser; 204 vào empty-body dù ok true.
- [ ] Phân biệt reject trước Response, lỗi đọc stream và JSON sai cú pháp bằng đúng trace A/B.
- [ ] Validator từ chối ID trùng, số lượng âm/chuỗi và hình dạng sai; mảng rỗng là thành công hợp lệ.
- [ ] Renderer dùng textContent, không biến tên danh mục thành markup và không hiện body lỗi HTTP.
- [ ] Sau mọi nhánh lỗi, danh sách cũ được xóa, running/fieldset được phục hồi và lượt sau vẫn chạy.
- [ ] Chuỗi then trả Promise đọc body; bản then và async có cùng kết quả/nhãn lỗi/trace trên các ca đã chỉ định.
- [ ] Báo cáo tách test constructor/body native của Node, fixture và mock DOM khỏi native browser transport; không suy diễn CORS/offline cache.
- [ ] Ghi riêng kết quả kiểm tra bàn phím, focus và AT thật nếu đã chạy; nếu chưa, đánh dấu chưa kiểm tra thay vì báo đạt.

## Điểm chốt để mang sang các bài Fetch tiếp theo

Hãy giữ riêng ba cột trong suy nghĩ: **đối tượng giao tiếp**, **trạng thái bất đồng bộ**, **dữ liệu nghiệp vụ**. Request mô tả việc đọc; Response mang metadata và body; Headers là lớp truy cập metadata; Promise cho biết khi nào mỗi kết quả sẵn sàng hoặc thất bại. Sau đó chính ứng dụng quyết định response nào phù hợp, dữ liệu nào hợp lệ và giao diện nào nên hiển thị.

Đường thành công không chỉ là một `await`: đó là một chuỗi cổng kiểm tra có thể giải thích được. Đường lỗi cũng không chỉ là một `catch`: cần biết lỗi xuất hiện trước Response, trong trạng thái HTTP, trong body hay sau JSON. Bài thực hành đã tạo đủ những ranh giới đó bằng fixture nhỏ, chỉ đọc, không cần tác động tới bất kỳ dịch vụ thật nào.

## Tài liệu tham khảo

- [WHATWG Fetch — Fetch API](https://fetch.spec.whatwg.org/#fetch-api): tra lớp Request/Response/Headers, Body mixin và thuật toán fetch; dùng làm chuẩn phân biệt constructor với vận chuyển.
- [ECMAScript — Promise Objects](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-objects): tra trạng thái Promise và chuỗi then, không suy diễn Promise settled là dữ liệu nghiệp vụ hợp lệ.
- [MDN — Request constructor](https://developer.mozilla.org/en-US/docs/Web/API/Request/Request): tra tham số input/init, tạo yêu cầu từ Request khác và các đầu vào constructor không hợp lệ.
- [MDN — Headers](https://developer.mozilla.org/en-US/docs/Web/API/Headers): tra set/append/get/delete, tên không phân biệt hoa thường và giới hạn sửa header theo ngữ cảnh.
- [MDN — Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json): tra Promise giải mã JSON, kiểu giá trị trả về và lỗi khi không đọc/giải mã được body.
- [MDN — Response.clone()](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone): tra điều kiện clone trước khi tiêu thụ và lưu ý bộ nhớ khi hai nhánh đọc lệch tốc độ.
