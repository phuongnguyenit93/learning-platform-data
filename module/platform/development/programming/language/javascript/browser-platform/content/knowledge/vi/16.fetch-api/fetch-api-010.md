# Theo dõi redirect và các loại phản hồi bị giới hạn truy cập

> **Trọng tâm bài học:** Chọn chính sách redirect trước khi xử lý và phân biệt metadata quan sát được với dữ liệu đã bị lọc. **Nguyên tắc cốt lõi:** Chỉ hiển thị danh mục khi bề mặt phản hồi, URL cuối và hợp đồng dữ liệu đều cho phép; không dùng cờ quan sát sau thực hiện để hứa rằng đã ngăn chuyển hướng.

## Mục tiêu học tập

- Chọn và giải thích `follow`, `error`, `manual` cho một hợp đồng đọc danh mục cố định.
- Phân loại `basic`, `cors`, `opaque`, `opaqueredirect` và đối tượng lỗi trước khi diễn giải HTTP.
- Đối chiếu `redirected`, URL cuối và header đọc được mà không suy ra chuỗi redirect hay dữ liệu bị che.
- Thiết kế consumer dừng trước body khi type, URL, HTTP hoặc media type không đáp ứng hợp đồng.
- Kiểm chứng ma trận fixture ngoại tuyến và tách kết quả mô hình khỏi kiểm thử trình duyệt, mạng và khả năng tiếp cận.
- Viết thông báo khác nhau cho danh mục rỗng hợp lệ, kết quả bị giới hạn và Promise bị reject.

Một trang danh mục cần biết dữ liệu có dùng được hay không, chứ không chỉ biết Promise đã hoàn tất. Nếu địa chỉ danh mục được chuyển sang phiên bản mới, ứng dụng có thể nhận phản hồi cuối cùng thay vì phản hồi chuyển hướng ban đầu. Nếu phản hồi bị lọc, ứng dụng lại không có quyền đọc những trường cần cho quyết định đó.

Bài này tách ba câu hỏi:

1. Yêu cầu cho phép trình duyệt xử lý redirect theo chính sách nào?
2. JavaScript thực sự quan sát được gì trong phản hồi?
3. Dữ liệu quan sát được có đáp ứng hợp đồng hiển thị danh mục không?

Ví dụ thực hành là một tệp HTML tự chứa, dùng danh mục giả trong bộ nhớ. Không có yêu cầu mạng, cookie, tài khoản, tải tệp hay lưu trữ bền vững. Các địa chỉ `example.test` chỉ là chuỗi để dựng và so sánh đối tượng. Không thay fixture bằng dịch vụ thật.

## 1. Mô hình cần nắm trước khi viết mã

Bạn cần biết cách dùng `async/await`, `try/catch`, `Request`, `Response`, `Headers` và cách đọc JSON một lần. Sau bài này, bạn nên giải thích được vì sao cùng `status === 0` chưa đủ để gọi tên một lỗi, vì sao `redirected` không phải nút chặn chuyển hướng, và vì sao `manual` không phải công cụ lấy toàn bộ chuỗi URL.

Có ba lớp khác nhau trong ví dụ:

| Lớp | Câu hỏi | Công cụ của bài |
| --- | --- | --- |
| Chính sách yêu cầu | Nếu gặp redirect thì xử lý thế nào? | Giá trị `redirect` trong `Request` |
| Bề mặt quan sát | Trạng thái, header, body nào được lộ cho JavaScript? | `type` và metadata của phản hồi |
| Hợp đồng ứng dụng | Có được dựng danh mục từ kết quả này không? | Kiểm tra địa chỉ cuối, HTTP, media type và schema |

Lớp thứ ba là thiết kế riêng của ứng dụng học tập. Nó không thay thế các quy tắc của trình duyệt, cũng không mở rộng quyền đọc dữ liệu.

Một kết quả bị giới hạn không nên được biến thành danh sách rỗng để giao diện trông như thành công. “Không có mặt hàng” và “không đọc được phản hồi để xác định mặt hàng” là hai trạng thái khác nhau.

## 2. Chọn chính sách redirect trước khi thực hiện yêu cầu

`Request.redirect` có ba giá trị: `follow`, `error` và `manual`; nếu không chỉ định, giá trị mặc định là `follow`. Đây là thuộc tính của yêu cầu, không phải thuộc tính để sửa trên phản hồi đã nhận. [MDN: Request.redirect](https://developer.mozilla.org/en-US/docs/Web/API/Request/redirect)

| Chính sách | Khi gặp chuyển hướng HTTP trong Fetch của trình duyệt | Ý nghĩa đối với ứng dụng |
| --- | --- | --- |
| `follow` | Tiếp tục theo redirect, trong các giới hạn của Fetch | Thường xử lý phản hồi cuối, không nhận từng phản hồi trung gian |
| `error` | Chuyển trường hợp gặp redirect thành lỗi fetch | Dùng khi hợp đồng không cho phép redirect |
| `manual` | Với fetch thông thường của trang, trả phản hồi lọc `opaqueredirect` | Nhận biết kết quả bị giới hạn, không có bộ header 3xx để tự lần theo |

Bảng này mô tả ý nghĩa chính sách, không hứa mọi yêu cầu đều thành công. Các bước khác vẫn có thể làm fetch thất bại. Đặt `manual` cũng không khiến phản hồi không có redirect trở thành `opaqueredirect`. [MDN: RequestInit.redirect](https://developer.mozilla.org/en-US/docs/Web/API/RequestInit#redirect)

Trong bài, chỉ dựng yêu cầu, không gửi:

```js
const plannedRequest = new Request(
  "https://catalog.example.test/api/catalog",
  {
    method: "GET",
    credentials: "omit",
    redirect: "error",
    headers: { Accept: "application/json" }
  }
);

console.log(plannedRequest.redirect); // "error"
// Không có lời gọi fetch(plannedRequest).
```

Đối với ứng dụng thật, quyết định “không chấp nhận redirect” phải được thể hiện khi gọi API mạng, không đợi nhận phản hồi mới ném lỗi. Đọc `response.redirected` sau đó chỉ cho biết việc đã xảy ra, không thu hồi được các bước trước đó. [MDN: Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected)

Bài tập không cần gửi yêu cầu để chứng minh lựa chọn này. Fixture ở phần sau dùng cùng `Request` để kiểm tra nhánh điều khiển của ứng dụng.

### Không suy diễn từ một mã 3xx

Fetch nhận diện các redirect status gồm 301, 302, 303, 307 và 308. Không phải mọi mã 3xx đều mang nghĩa “tự chuyển sang một URL mới”; chẳng hạn 304 không phải redirect status trong thuật toán này. Cách xử lý còn phụ thuộc header và trạng thái yêu cầu, không chỉ phép so sánh hàng trăm của status. [WHATWG Fetch: statuses](https://fetch.spec.whatwg.org/#statuses)

Giữ ý nghĩa phương thức cũng quan trọng trong thiết kế API: 301/302 có quy tắc chuyển POST sang GET; 303 chuyển phương thức khác GET/HEAD sang GET; 307/308 không áp dụng phép đổi đó. Bài chỉ dùng GET, không có gửi lại body hay thao tác thay đổi dữ liệu. [WHATWG Fetch: HTTP-redirect fetch](https://fetch.spec.whatwg.org/#http-redirect-fetch)

## 3. Đọc kết quả: type, redirected và url không thay thế nhau

### 3.1. Type nói về bề mặt phản hồi

| `response.type` | Cách hiểu trong phạm vi bài |
| --- | --- |
| `basic` | Phản hồi cơ bản, điển hình từ yêu cầu cùng origin; header phản hồi vẫn có những tên bị cấm đọc |
| `cors` | Phản hồi được xử lý theo CORS; không phải mọi header đều được lộ |
| `opaque` | Phản hồi bị lọc của trường hợp cross-origin no-cors; status 0, header trống, body null |
| `opaqueredirect` | Phản hồi bị lọc khi gặp redirect với manual; status 0, header trống, body null |
| `error` | Đối tượng lỗi tạo được bằng Response.error(); không phải kết quả fulfilled bình thường của fetch khi mạng lỗi |

Fetch thông thường reject Promise khi gặp lỗi mạng, thay vì resolve một `Response` có `type: "error"`. Vì vậy, cần có cả nhánh `catch` lẫn nhánh xử lý phản hồi. [MDN: Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type)

`default` còn xuất hiện ở phản hồi do chương trình tự tạo bằng constructor. Đừng dùng một `new Response(...)` để kết luận trình duyệt sẽ trả cùng type khi đi qua mạng.

Đối với `cors`, sự vắng mặt của một header trong JavaScript không đủ chứng minh dịch vụ không có header đó. Nó có thể không thuộc phần được phép lộ. Bài không tìm cách đọc phần đã bị lọc.

### 3.2. Redirected là cờ quan sát, không phải số bước

`response.redirected` là boolean. Nó không cung cấp số lần chuyển hướng, mã của từng bước hay danh sách URL trung gian. Nếu mục tiêu là cấm chuyển hướng, kiểm tra cờ này sau khi nhận dữ liệu là quá muộn. [MDN: Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected)

Trong trường hợp phản hồi đọc được sau `follow`, `response.url` cho biết URL cuối. Địa chỉ đó có thể khác URL mà mã ban đầu yêu cầu. [MDN: Response.url](https://developer.mozilla.org/en-US/docs/Web/API/Response/url)

Ứng dụng có thể dùng URL cuối để quyết định dữ liệu có thuộc hợp đồng hiển thị hay không. Nhưng đó vẫn là kiểm tra kết quả sau thực hiện, không phải bảo đảm rằng chưa có liên lạc tới địa chỉ khác. Ví dụ của bài không tạo bất kỳ liên lạc nào.

### 3.3. Manual không lộ Location cho mã trang

Khi nhận `opaqueredirect`, đừng kỳ vọng đọc `Location` để tự lần theo. Header và body quan sát được đều bị giới hạn. URL nhìn thấy ở phản hồi manual không phải lời hứa về đích redirect; trong tình huống một bước của bài, nó là URL yêu cầu ban đầu. `opaque` còn có danh sách URL rỗng. [WHATWG Fetch: filtered responses](https://fetch.spec.whatwg.org/#concept-filtered-response)

Đây là ranh giới nền tảng. Đổi sang một chế độ khác chỉ để cố đọc dữ liệu bị chặn không phải hướng sửa của bài. Nếu một API cần cho ứng dụng biết trạng thái chuyển chỗ, hãy thống nhất hợp đồng dữ liệu rõ ràng với chủ hệ thống thay vì dựa vào chi tiết không được cung cấp.

### 3.4. Status 0 không phải mã HTTP do dịch vụ gửi

Trong hai loại phản hồi bị giới hạn trên, số 0 không có nghĩa dịch vụ trả HTTP “0”, cũng không cho biết dịch vụ thành công hay thất bại. `ok` là false ở đây, nhưng thông báo “HTTP 0” vẫn là một kết luận sai lớp. [MDN: Using Fetch, kiểm tra phản hồi](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch#checking_the_response_type)

Ứng dụng danh mục sẽ hiện trạng thái “không dùng được làm dữ liệu danh mục” và giữ phần mặt hàng trống. Nó không suy đoán nội dung bên trong, không retry và không thử một transport khác.

## 4. Phân biệt tạo đối tượng với thực hiện redirect

Đoạn sau an toàn để chạy độc lập vì chỉ tạo đối tượng:

```js
const madeHere = Response.redirect(
  "https://catalog.example.test/api/catalog-v2",
  302
);

console.log(madeHere.status); // 302
console.log(madeHere.headers.get("location"));
// "https://catalog.example.test/api/catalog-v2"

console.log(madeHere.type);       // "default"
console.log(madeHere.redirected); // false
console.log(madeHere.url);        // ""
```

`Response.redirect()` tạo một phản hồi redirect, mặc định dùng 302 nếu không đưa status; chỉ nhận các redirect status hợp lệ. Tự gọi nó trong mã trang không đồng nghĩa trình duyệt đã gửi yêu cầu hay đã theo đích. Một hệ thống khác sử dụng phản hồi đó mới có thể tạo hiệu ứng tiếp theo. Bài không đăng ký service worker hoặc đưa đối tượng này vào một đường truyền. [MDN: Response.redirect()](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirect_static)

Tương tự:

```js
const madeError = Response.error();

console.log(madeError.type);   // "error"
console.log(madeError.status); // 0
console.log(madeError.body);   // null
```

Đây là đối tượng tạo chủ động để quan sát. Nó không chứng minh một lời gọi `fetch` đã fulfilled với phản hồi lỗi mạng. [MDN: Response.error()](https://developer.mozilla.org/en-US/docs/Web/API/Response/error_static)

Một test dùng đối tượng tự tạo có thể xác minh rằng mã ứng dụng không nhầm trạng thái, nhưng không xác minh cơ chế redirect/CORS gốc của trình duyệt.

## 5. Hợp đồng thực hành: bộ quan sát danh mục ngoại tuyến

Tệp HTML ở phần tiếp theo có hai lựa chọn: ca dữ liệu và chính sách redirect. Mỗi lần chạy độc lập, không tích lũy thay đổi.

**Dữ liệu danh mục hợp lệ:**

```json
{
  "items": [
    { "id": "p1", "name": "Bút bi" },
    { "id": "p2", "name": "Vở ô ly" }
  ]
}
```

Ứng dụng chỉ chấp nhận 0–3 mục, mỗi mục có `id` khớp mẫu `p` cộng chữ số và `name` dài 1–40 code unit. Đây là giới hạn fixture, không phải chuẩn Fetch.

| Ca | Bản chất fixture | Kết quả ứng dụng với follow |
| --- | --- | --- |
| `direct` | Phản hồi basic hợp lệ, không chuyển hướng | `OK`, hai mặt hàng |
| `moved` | Mô hình một redirect sang phiên bản danh mục đã biết | `OK`, cờ redirected true |
| `cors` | Mô hình phản hồi cors được lộ Content-Type | `OK`, hai mặt hàng |
| `opaque` | Giao diện quan sát opaque | `LIMITED_OPAQUE`, không đọc body |
| `rejected` | Promise transport giả reject | `REJECTED`, không khẳng định nguyên nhân mạng |
| `http404` | Phản hồi đọc được với status 404 | `HTTP` |
| `badJson` | HTTP và media type đúng, JSON không hợp lệ | `JSON` |
| `wrongMedia` | HTTP thành công nhưng media type không theo hợp đồng | `MEDIA` |
| `badShape` | JSON đọc được nhưng items không phải mảng | `SCHEMA` |
| `wrongFinal` | Phản hồi đọc được có địa chỉ cuối ngoài tập chấp nhận của ứng dụng | `FINAL_URL` |

Riêng `moved`:

- `follow` trả dữ liệu từ địa chỉ phiên bản hai đã biết.
- `error` làm Promise fixture reject.
- `manual` trả giao diện mô phỏng `opaqueredirect`, không trả Location.

Các ca khác không mô hình redirect; chính sách `manual` không tự tạo `opaqueredirect`. Riêng `opaque` được định nghĩa là trường hợp **khác origin giả định với mode no-cors**: fixture chỉ cho `follow`; `error` và `manual` trả `REJECTED` trước khi cung cấp bề mặt opaque. Trong main fetch, nhánh no-cors khác origin không chấp nhận redirect mode khác follow, dù chưa gặp một redirect cụ thể. Đây là giới hạn cấu hình, không phải cách đọc dữ liệu bị lọc. [WHATWG Fetch: main fetch](https://fetch.spec.whatwg.org/#main-fetch)

Ma trận của bài vì vậy có hai nguyên nhân reject xác định trong mô hình: `moved/error` do fixture gặp redirect bị từ chối và `opaque/error`, `opaque/manual` do cấu hình no-cors của ca cố định. Nhãn REJECTED ngoài mô hình không tự phân biệt các nguyên nhân đó.

### Ranh giới của mô hình

`fixtureTransport` **không phải fetch**, không gọi fetch và không cài đặt lại Fetch Standard. Nó trả giao diện nhỏ mà hàm xử lý cần dùng. Với basic/cors, một `Response` tự tạo được đặt sau một facade mô phỏng metadata; native type của đối tượng bên trong vẫn là default. Với opaque/opaqueredirect, fixture chỉ cung cấp các thuộc tính tối thiểu đã định, không giả lập toàn bộ Body mixin.

Hai origin trong fixture là bối cảnh giả để phân tích, không phải origin thực của tệp HTML đang mở. Các header mô phỏng được chọn cố định, không trải qua kiểm tra CORS của trình duyệt. Không dùng kết quả của bài để tuyên bố đã kiểm thử mạng, cookies, redirect HTTP, header exposure hay chính sách origin gốc.

## 6. Ví dụ hoàn chỉnh: quan sát trước, đọc dữ liệu sau

**Kịch bản đầu-cuối:** Người học mở một bản HTML, chọn `moved/follow` rồi bấm Chạy một ca. Đầu vào là yêu cầu GET tới danh mục gốc cố định, credentials omit; đầu ra là hai mục p1 “Bút bi”, p2 “Vở ô ly”, metadata basic/200, redirected true và nhãn “danh mục phiên bản hai”. Giữ moved nhưng đổi manual: danh sách cũ bị xóa, kết quả LIMITED_REDIRECT, status 0, không đọc Location/body. Đổi error: kết quả REJECTED, metadata null. Ba lượt chỉ xử lý dữ liệu nhúng, không có chuyển trang hoặc transport mạng.

**Tiêu chí biên:** `direct/manual` vẫn OK vì không gặp redirect. `opaque/follow` bị giới hạn nhưng `opaque/manual` bị reject theo cấu hình của ca. `wrongFinal` không được dùng dù có JSON hợp lệ; `http404` và `wrongMedia` dừng trước khi đọc body. Năm phân tích thiết kế ở mục 6.1–6.5 giải thích thứ tự kiểm tra, tập đích, nhãn metadata, phân lớp lỗi và quyền sở hữu giao diện.

Lưu toàn bộ đoạn dưới thành một tệp HTML rồi mở. Trang không tải tài nguyên ngoài. Thao tác chọn ca, chạy lại và tự kiểm chỉ dùng dữ liệu nhúng. Nút tự kiểm chạy các nhánh logic, không tự chuyển trang hay mở URL.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="connect-src 'none'; object-src 'none'; base-uri 'none'">
  <title>Quan sát redirect: mô hình ngoại tuyến</title>
  <style>
    body { font: 1rem/1.5 system-ui,sans-serif; max-width: 58rem;
           margin: 2rem auto; padding: 0 1rem; }
    label { display: block; margin-top: 1rem; }
    select, button { font: inherit; padding: .5rem; max-width: 100%; }
    button { margin-top: 1rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          background: #eef2f6; color: #111; padding: 1rem; }
    :focus-visible { outline: 3px solid #2852c4; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Redirect và phản hồi bị giới hạn: ngoại tuyến</h1>
  <p>Chỉ mô hình ứng dụng. Không gửi yêu cầu mạng hoặc dùng cookie.</p>
  <form id="demo">
    <label for="scenario">Ca dữ liệu</label>
    <select id="scenario" name="scenario"></select>
    <label for="policy">Chính sách redirect</label>
    <select id="policy" name="policy">
      <option value="follow">follow</option>
      <option value="error">error</option>
      <option value="manual">manual</option>
    </select>
    <div>
      <button id="run" type="submit">Chạy một ca</button>
      <button id="check" type="button">Tự kiểm logic mô hình</button>
    </div>
  </form>
  <p id="status" role="status">Chưa chạy.</p>
  <h2>Metadata quan sát được</h2>
  <pre id="metadata">Chưa có kết quả.</pre>
  <h2>Mặt hàng</h2>
  <ul id="items"></ul>
  <h2>Kết quả tự kiểm</h2>
  <pre id="checks">Chưa chạy tự kiểm.</pre>
<script>
"use strict";

const ROOT = "https://catalog.example.test";
const PUBLIC = "https://public-catalog.example.test";
const INPUT = ROOT + "/api/catalog";
const V2 = ROOT + "/api/catalog-v2";
const PUBLIC_INPUT = PUBLIC + "/api/catalog";
const ARCHIVE = ROOT + "/api/archive";
const OUTPUTS = new Set([INPUT, V2, PUBLIC_INPUT]);
const POLICIES = Object.freeze(["follow", "error", "manual"]);
const GOOD_BODY = JSON.stringify({
  items: [
    { id: "p1", name: "Bút bi" },
    { id: "p2", name: "Vở ô ly" }
  ]
});

const CASES = Object.freeze({
  direct: Object.freeze({ label: "basic hợp lệ", input: INPUT }),
  moved: Object.freeze({ label: "một redirect trong mô hình", input: INPUT }),
  cors: Object.freeze({ label: "cors đọc được", input: PUBLIC_INPUT }),
  opaque: Object.freeze({ label: "opaque bị giới hạn", input: PUBLIC_INPUT }),
  rejected: Object.freeze({ label: "transport giả reject", input: INPUT }),
  http404: Object.freeze({ label: "HTTP 404", input: INPUT }),
  badJson: Object.freeze({ label: "JSON sai cú pháp", input: INPUT }),
  wrongMedia: Object.freeze({ label: "media type không đúng", input: INPUT }),
  badShape: Object.freeze({ label: "JSON sai hình dạng", input: INPUT }),
  wrongFinal: Object.freeze({ label: "URL cuối ngoài hợp đồng", input: INPUT })
});

function getCase(id) {
  if (!Object.hasOwn(CASES, id)) {
    throw new TypeError("Mã ca không thuộc danh sách cố định.");
  }
  return CASES[id];
}

function buildRequest(id, policy) {
  const scenario = getCase(id);
  if (!POLICIES.includes(policy)) {
    throw new TypeError("Chính sách không hợp lệ.");
  }
  return new Request(scenario.input, {
    method: "GET",
    mode: id === "opaque" ? "no-cors" : "cors",
    credentials: "omit",
    redirect: policy,
    headers: { Accept: "application/json" }
  });
}

function readableView({
  type = "basic",
  status = 200,
  url = INPUT,
  redirected = false,
  body = GOOD_BODY,
  media = "application/json; charset=utf-8"
} = {}) {
  const native = new Response(body, {
    status,
    headers: type === "cors"
      ? { "Content-Type": media }
      : { "Content-Type": media, "X-Catalog-Version": "2" }
  });
  // Facade mô phỏng type/url; không phải filtered Response gốc.
  return Object.freeze({
    type, url, redirected,
    status: native.status,
    ok: native.ok,
    headers: Object.freeze({
      get(name) { return native.headers.get(name); }
    }),
    get body() { return native.body; },
    get bodyUsed() { return native.bodyUsed; },
    json() { return native.json(); }
  });
}

function limitedView(type, url = "") {
  // Giao diện nhỏ, không mô phỏng toàn bộ Body mixin.
  return Object.freeze({
    type, url, redirected: false,
    status: 0, ok: false, body: null,
    headers: Object.freeze({ get() { return null; } })
  });
}

async function fixtureTransport(id, request) {
  const scenario = getCase(id);
  if (!(request instanceof Request) ||
      request.url !== scenario.input ||
      request.method !== "GET" ||
      request.credentials !== "omit" ||
      request.body !== null ||
      !POLICIES.includes(request.redirect)) {
    throw new TypeError("Yêu cầu ngoài hợp đồng fixture.");
  }

  // Không có fetch, XHR, beacon, WebSocket hay điều hướng.
  // Ca opaque được định nghĩa là no-cors khác origin trong mô hình.
  if (id === "opaque" && request.redirect !== "follow") {
    throw new TypeError("Fixture cố định: no-cors chỉ dùng follow.");
  }
  if (id === "rejected") {
    throw new TypeError("Fixture cố định: không nhận được Response.");
  }
  if (id === "moved") {
    if (request.redirect === "error") {
      throw new TypeError("Fixture cố định: redirect bị từ chối.");
    }
    if (request.redirect === "manual") {
      return limitedView("opaqueredirect", INPUT);
    }
    return readableView({ url: V2, redirected: true });
  }
  if (id === "opaque") return limitedView("opaque");
  if (id === "cors") {
    return readableView({ type: "cors", url: PUBLIC_INPUT });
  }
  if (id === "http404") {
    return readableView({ status: 404, body: '{"message":"Không có mục"}' });
  }
  if (id === "badJson") return readableView({ body: '{"items":' });
  if (id === "wrongMedia") {
    return readableView({ body: "Trang thông tin", media: "text/plain" });
  }
  if (id === "badShape") {
    return readableView({ body: '{"items":"không phải mảng"}' });
  }
  if (id === "wrongFinal") return readableView({ url: ARCHIVE });
  return readableView();
}

function urlAlias(url) {
  if (url === "") return "không có URL quan sát được";
  if (url === INPUT) return "danh mục gốc";
  if (url === V2) return "danh mục phiên bản hai";
  if (url === PUBLIC_INPUT) return "danh mục công khai giả";
  return "ngoài tập địa chỉ chấp nhận";
}

function metadataOf(response) {
  return {
    type: response.type,
    status: response.status,
    ok: response.ok,
    redirected: response.redirected,
    url: urlAlias(response.url),
    versionHeaderVisible:
      response.headers.get("X-Catalog-Version") !== null
  };
}

function validateItems(value) {
  if (value === null || typeof value !== "object" ||
      !Array.isArray(value.items) || value.items.length > 3) {
    throw new TypeError("Danh mục phải có mảng items tối đa ba mục.");
  }
  const seen = new Set();
  return value.items.map(item => {
    if (item === null || typeof item !== "object" ||
        typeof item.id !== "string" || !/^p[0-9]+$/.test(item.id) ||
        typeof item.name !== "string" ||
        item.name.length < 1 || item.name.length > 40 ||
        seen.has(item.id)) {
      throw new TypeError("Mặt hàng không đúng hợp đồng.");
    }
    seen.add(item.id);
    return { id: item.id, name: item.name };
  });
}

async function consumeCatalog(response) {
  const meta = metadataOf(response);
  const result = (kind, note, items = []) => ({ kind, note, meta, items });

  if (response.type === "opaque") {
    return result("LIMITED_OPAQUE", "Không có dữ liệu danh mục đọc được.");
  }
  if (response.type === "opaqueredirect") {
    return result("LIMITED_REDIRECT",
      "Manual gặp redirect; không đọc Location hoặc body.");
  }
  if (response.type === "error") {
    return result("ERROR_OBJECT", "Đối tượng lỗi tạo chủ động, không phải HTTP.");
  }
  if (!["basic", "cors"].includes(response.type)) {
    return result("TYPE", "Bề mặt phản hồi ngoài hợp đồng transport của demo.");
  }
  if (!OUTPUTS.has(response.url)) {
    return result("FINAL_URL", "Không dùng dữ liệu từ địa chỉ cuối ngoài hợp đồng.");
  }
  if (!response.ok) {
    return result("HTTP", "Đã quan sát được HTTP " + response.status + ".");
  }

  const media = (response.headers.get("Content-Type") || "")
    .split(";")[0].trim().toLowerCase();
  if (media !== "application/json") {
    return result("MEDIA", "Hợp đồng yêu cầu application/json.");
  }

  let value;
  try {
    value = await response.json();
  } catch (error) {
    return result(error instanceof SyntaxError ? "JSON" : "BODY",
      "Không lấy được JSON hợp lệ; chưa có danh mục để hiển thị.");
  }
  try {
    return result("OK", "Danh mục đã qua hợp đồng hiển thị.",
      validateItems(value));
  } catch {
    return result("SCHEMA", "JSON đọc được nhưng sai hợp đồng danh mục.");
  }
}

async function loadCase(id, policy) {
  const request = buildRequest(id, policy);
  let response;
  try {
    response = await fixtureTransport(id, request);
  } catch {
    return {
      kind: "REJECTED",
      note: "Promise fixture reject. Không suy ra nguyên nhân mạng thật.",
      meta: null,
      items: []
    };
  }
  return consumeCatalog(response);
}

async function runModelChecks() {
  let passed = 0;
  function expect(condition, label) {
    if (!condition) throw new Error("FAIL: " + label);
    passed += 1;
  }
  const expected = {
    direct: "OK", moved: "OK", cors: "OK", opaque: "LIMITED_OPAQUE",
    rejected: "REJECTED", http404: "HTTP", badJson: "JSON",
    wrongMedia: "MEDIA", badShape: "SCHEMA", wrongFinal: "FINAL_URL"
  };
  for (const id of Object.keys(CASES)) {
    for (const policy of POLICIES) {
      const request = buildRequest(id, policy);
      expect(request.credentials === "omit", id + ": không credentials");
      expect(request.redirect === policy, id + ": giữ chính sách");
      const out = await loadCase(id, policy);
      let wanted = expected[id];
      if (id === "moved" && policy === "error") wanted = "REJECTED";
      if (id === "moved" && policy === "manual") wanted = "LIMITED_REDIRECT";
      if (id === "opaque" && policy !== "follow") wanted = "REJECTED";
      expect(out.kind === wanted, id + "/" + policy + ": trạng thái");
      expect(out.items.length === (wanted === "OK" ? 2 : 0),
        id + "/" + policy + ": số mục");
    }
  }
  const hidden = await fixtureTransport("opaque",
    buildRequest("opaque", "follow"));
  expect(hidden.status === 0 && hidden.body === null && !hidden.ok,
    "opaque không cung cấp HTTP/body");
  expect(hidden.headers.get("Location") === null,
    "opaque không cung cấp header");
  const manual = await fixtureTransport("moved",
    buildRequest("moved", "manual"));
  expect(manual.type === "opaqueredirect" && !manual.redirected,
    "manual không mô hình hóa đã theo redirect");
  expect(manual.url === INPUT && manual.headers.get("Location") === null,
    "URL của manual không phải Location");
  const followed = await fixtureTransport("moved",
    buildRequest("moved", "follow"));
  expect(followed.url === V2 && followed.redirected,
    "follow có metadata cuối trong fixture");
  const badHTTP = await fixtureTransport("http404",
    buildRequest("http404", "follow"));
  await consumeCatalog(badHTTP);
  expect(!badHTTP.bodyUsed, "HTTP bị từ chối trước khi đọc body");

  const made = Response.redirect(V2, 302);
  expect(made.type === "default" && !made.redirected && made.url === "",
    "tạo Response không phải thực hiện redirect");
  expect(made.status === 302 && made.headers.get("Location") === V2,
    "Response.redirect tạo status/header");
  const errorObject = Response.error();
  expect(errorObject.type === "error" && errorObject.status === 0,
    "Response.error là đối tượng lỗi chủ động");
  expect((await consumeCatalog(errorObject)).kind === "ERROR_OBJECT",
    "không gọi lỗi chủ động là HTTP 0");

  let refused = false;
  try { buildRequest("direct", "khác"); } catch { refused = true; }
  expect(refused, "chặn policy không hợp lệ");
  refused = false;
  try { buildRequest("không-tồn-tại", "follow"); } catch { refused = true; }
  expect(refused, "chặn ca không thuộc danh sách");
  return { passed, evidence: "logic fixture và constructor, không phải mạng" };
}

const form = document.querySelector("#demo");
const select = document.querySelector("#scenario");
const policySelect = document.querySelector("#policy");
const runButton = document.querySelector("#run");
const checkButton = document.querySelector("#check");
const statusLine = document.querySelector("#status");
const metadataBox = document.querySelector("#metadata");
const list = document.querySelector("#items");
const checksBox = document.querySelector("#checks");

for (const [id, scenario] of Object.entries(CASES)) {
  const option = document.createElement("option");
  option.value = id;
  option.textContent = id + ": " + scenario.label;
  select.append(option);
}

let running = false;
function setBusy(value) {
  running = value;
  for (const control of [select, policySelect, runButton, checkButton]) {
    control.disabled = value;
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (running) return;
  setBusy(true);
  list.replaceChildren();
  metadataBox.textContent = "Đang tính kết quả fixture.";
  statusLine.textContent = "Đang xử lý ngoại tuyến.";
  try {
    const out = await loadCase(select.value, policySelect.value);
    metadataBox.textContent = JSON.stringify(out.meta, null, 2);
    for (const item of out.items) {
      const li = document.createElement("li");
      li.textContent = item.id + ": " + item.name;
      list.append(li);
    }
    statusLine.textContent = out.kind + ": " + out.note;
  } catch {
    statusLine.textContent = "INPUT: lựa chọn không hợp lệ hoặc lỗi ứng dụng.";
    metadataBox.textContent = "Không có kết quả được chấp nhận.";
  } finally {
    setBusy(false);
  }
});

checkButton.addEventListener("click", async () => {
  if (running) return;
  setBusy(true);
  checksBox.textContent = "Đang kiểm tra các nhánh logic ngoại tuyến.";
  try {
    checksBox.textContent = JSON.stringify(await runModelChecks(), null, 2);
  } catch (error) {
    checksBox.textContent = "Tự kiểm thất bại: " + error.message;
  } finally {
    setBusy(false);
  }
});
</script>
</body>
</html>
```

### 6.1. Vì sao phân loại type trước HTTP?

Hai nhánh bị giới hạn không có HTTP status thực để ứng dụng sử dụng. Nếu kiểm tra `!response.ok` trước rồi hiển thị “lỗi HTTP 0”, người dùng sẽ nhận thông tin không đúng với điều quan sát được.

Hàm `consumeCatalog` dừng ở `LIMITED_OPAQUE` hoặc `LIMITED_REDIRECT` trước khi đọc body. Fixture giới hạn không có phương thức `json`; chạy được các ca đó còn cho thấy ứng dụng không vô tình đi vào đường đọc dữ liệu không có trong giao diện được cấp.

Tuy nhiên, việc fixture không có `json` là thiết kế test, không phải khẳng định rằng `Response` opaque thật không có các phương thức Body. Không dùng hình dạng object giả để mô tả toàn bộ API chuẩn.

### 6.2. Vì sao giữ tập URL đầu vào và đầu ra riêng?

`getCase` chọn đầu vào từ mười ca cố định. `OUTPUTS` lại là hợp đồng chấp nhận kết quả. Ca `wrongFinal` cho thấy một phản hồi có thể đọc được, HTTP thành công và mang JSON hợp lệ nhưng vẫn không được dùng để dựng danh mục hiện hành.

Trong demo, không có destination nào được mở hoặc được gửi dữ liệu tới. So sánh URL cuối chỉ phục vụ quyết định hiển thị. Ở hệ thống có mạng, không được gọi phép so sánh sau thực hiện là biện pháp ngăn mọi redirect.

### 6.3. Vì sao không trả nguyên URL vào log?

Metadata dùng nhãn đã định như “danh mục gốc”, không in toàn URL, query, body hay header tùy ý. Người đọc vẫn phân biệt được nguồn kết quả mà không tạo thói quen ghi mọi dữ liệu yêu cầu vào nhật ký.

`versionHeaderVisible` chỉ có nghĩa “fixture cho đọc được header này”. Khi là false, nhãn không nói header chắc chắn không tồn tại ở phía dịch vụ. Thử so sánh ca `direct` với `cors` để thấy kiểu thông báo này.

### 6.4. Vì sao tách lỗi transport khỏi lỗi nội dung?

`loadCase` chỉ bắt lỗi lúc gọi transport ở nhánh đầu. Phần đọc JSON và kiểm tra schema có kết quả riêng. Nếu bắt tất cả ở một chỗ rồi đặt tên “mất mạng”, ca `badShape` cũng sẽ bị báo sai dù JSON đã đọc xong.

Thông báo `REJECTED` không lấy message fixture để khẳng định nguyên nhân thật. Message giả được kiểm soát hoàn toàn bởi bài; message của một lỗi mạng không phải hợp đồng phân loại nguyên nhân cho ứng dụng.

### 6.5. Vì sao cờ busy vẫn cần trong trang không có mạng?

Hàm `json` trả Promise; bộ tự kiểm cũng đi qua nhiều lượt chờ. Cờ `running` giúp không để hai lượt xử lý cùng ghi một giao diện. `finally` mở lại điều khiển cả khi có lỗi.

Đây là tuần tự hóa thao tác trong một trang, không phải thuật toán mới nhất thắng, không bảo đảm hoạt động nhiều tab và không liên quan đến chặn redirect. Các ca đều không thay đổi dữ liệu nên không có thao tác hoàn tác.


### Sơ đồ quyết định của consumer và fixture

Sơ đồ mô tả mô hình đóng của bài, không thay thuật toán Fetch. Các nhánh dừng đều không hiển thị lại danh mục thành công cũ.

```mermaid
flowchart TD
    A["Chọn ca và chính sách redirect"] --> B["Dựng Request GET cố định, credentials omit"]
    B --> C{"Fixture từ chối theo cấu hình hoặc chính sách?"}
    C -->|Có| D["REJECTED, metadata null"]
    C -->|Không| E["Nhận bề mặt phản hồi mô phỏng"]
    E --> F{"Type bị giới hạn?"}
    F -->|opaque hoặc opaqueredirect| G["LIMITED, không đọc body"]
    F -->|Không| H{"Type basic hoặc cors?"}
    H -->|Không| I["ERROR_OBJECT hoặc TYPE"]
    H -->|Có| J{"URL cuối thuộc OUTPUTS?"}
    J -->|Không| K["FINAL_URL"]
    J -->|Có| L{"HTTP và media type đúng hợp đồng?"}
    L -->|Không| M["HTTP hoặc MEDIA, chưa đọc body"]
    L -->|Có| N["Đọc JSON đúng một lần"]
    N --> O{"Đọc, parse và schema đều đạt?"}
    O -->|Không| P["BODY, JSON hoặc SCHEMA"]
    O -->|Có| Q["OK, dựng mặt hàng từ dữ liệu đã kiểm tra"]
```

## 7. Chạy thử theo hành trình cụ thể

Mỗi lượt sau bắt đầu từ cùng trang, không cần tải tài nguyên khác.

1. Chọn `direct / follow` rồi chạy. Danh sách có p1, p2; metadata basic, 200, redirected false.
2. Chuyển sang `moved / follow`. Hai mục vẫn có mặt; metadata đánh dấu đã chuyển và nhãn URL phiên bản hai.
3. Giữ `moved`, đổi `error`. Kết quả REJECTED, danh sách rỗng và metadata null. Đây là lỗi fixture chủ động theo chính sách.
4. Giữ `moved`, đổi `manual`. Kết quả LIMITED_REDIRECT, status 0; không hiển thị “HTTP 0” và không có danh mục.
5. Chọn `direct / manual`. Kết quả vẫn OK. Manual không tự tạo redirect.
6. Chọn `opaque / follow`. Kết quả LIMITED_OPAQUE, không có mặt hàng; URL hiện nhãn không quan sát được. Đổi sang error hoặc manual: REJECTED, metadata null; đó là nhánh cấu hình no-cors khác origin của fixture, không phải đã đọc được một phản hồi HTTP.
7. Chọn `cors / follow`. Hai mục đọc được; versionHeaderVisible false. Không suy ra đây là kiểm thử CORS gốc.
8. Lần lượt chọn `http404`, `badJson`, `wrongMedia`, `badShape`. Các nhãn lỗi phải khác nhau.
9. Chọn `wrongFinal`. Metadata đọc được nhưng không có mặt hàng; thông báo FINAL_URL.
10. Bấm tự kiểm. Kết quả trả số điều kiện đã qua cùng nhãn bằng chứng, không phải báo cáo kiểm thử trình duyệt.

**Đối chiếu giao diện:** Sau một lượt thành công rồi một lượt lỗi, hai mặt hàng cũ phải biến mất. Lượt lỗi không được để mặt hàng cũ nằm cạnh thông báo mới khiến người dùng hiểu nhầm chúng vừa được xác nhận.

**Đối chiếu nhập liệu:** Hai select chỉ cho chọn giá trị cố định. Nếu gọi hàm trực tiếp với mã ca không tồn tại, `buildRequest` từ chối thay vì ghép mã đó vào URL. Đây là chặn đầu vào ngoài fixture, không phải một cơ chế mạng.

**Đối chiếu khả năng tiếp cận:** Kiểm tra bằng bàn phím xem có đi tới hai select và hai nút, đọc được tên điều khiển, thấy focus và nhận được trạng thái sau lượt chạy hay không. Chỉ nhìn HTML hoặc dùng DOM giả chưa đủ xác nhận trải nghiệm công nghệ hỗ trợ.

## 8. Những kết luận không được rút ra từ demo

| Quan sát trong bài | Kết luận được phép | Kết luận vượt bằng chứng |
| --- | --- | --- |
| Các test fixture đều qua | Các nhánh ứng dụng cho dữ kiện cố định trả kết quả dự kiến | Trình duyệt đã tuân thủ toàn bộ Fetch Standard |
| Ca manual không lộ Location | Mã ứng dụng biết dừng với giao diện mô phỏng bị giới hạn | Đã kiểm thử redirect HTTP thật |
| Request có credentials omit | Đối tượng dựng yêu cầu mang đúng cấu hình | Cookie thực đã được kiểm thử trên mạng |
| Response.redirect có status 302 | Constructor tạo đối tượng theo tham số | Đã có chuyển trang hoặc một request tới URL mới |
| CORS fixture đọc được JSON | Consumer xử lý được type và header giả đã cấp | Dịch vụ bất kỳ đã cấu hình CORS đúng |
| Cờ redirected false | Bề mặt quan sát đang cung cấp false | Không hề có bất kỳ chuyển hướng nào ở mọi lớp hệ thống |
| Ca rejected vào catch | Promise transport giả bị reject | Đã xác định được DNS, TLS hoặc nguyên nhân chính sách thật |

Muốn đánh giá tích hợp thật trong dự án được phép, cần một kế hoạch kiểm thử riêng với hạ tầng do dự án kiểm soát và dữ liệu không nhạy cảm. Phần đó không được thực hiện bởi bài này. Đừng biến bảng tình huống ngoại tuyến thành lời hứa về hành vi của một dịch vụ đang vận hành.

**Ranh giới bằng chứng:** Bộ tự kiểm công bố gồm 132 điều kiện cho các nhánh fixture và constructor; hai trường hợp no-cors khác origin đi với policy khác follow phải nhận REJECTED. Việc kiểm tra cú pháp, chạy logic hoặc dùng DOM shim chỉ xác minh mã ứng dụng trên dữ kiện mô phỏng. DOM shim không phải trình duyệt; các mục mạng, redirect/CORS gốc, bàn phím, focus và công nghệ hỗ trợ phải được ghi là chưa kiểm thử nếu chưa thực hiện. Sơ đồ Mermaid cần được kiểm tra với renderer của nơi xuất bản; đọc cú pháp không chứng minh đã render thành công.

**Kiểm tra bản đã lưu:** 12 đơn vị JavaScript/script được kiểm tra cú pháp, một khối JSON parse được; bộ tự kiểm gốc trả 132, bản đáp án empty hoàn chỉnh trả 146 và 89 điều kiện bổ sung cho model/body/schema/đáp án/DOM shim có kiểm soát đều đạt trên Node v24.24.0, không gọi fetch. Đây không phải kiểm thử native browser, redirect/CORS HTTP, bàn phím, focus hoặc AT; Mermaid mới được kiểm tra tĩnh.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao sai trong bài | Hướng sửa |
| --- | --- | --- |
| Chỉ kiểm tra ok rồi báo HTTP 0 | Gộp phản hồi bị giới hạn với HTTP đọc được | Phân nhánh type trước HTTP |
| Dùng redirected để chặn trước | Cờ được đọc sau kết quả | Định nghĩa chính sách redirect trước thực hiện |
| Coi manual là cách đọc Location | Bề mặt bị lọc không cung cấp header đó | Chấp nhận trạng thái giới hạn và dừng |
| Cho rằng manual luôn trả opaqueredirect | Bỏ qua ca không có redirect | So sánh direct/manual với moved/manual |
| Coi Response.redirect là tự gửi request | Nhầm tạo đối tượng với cơ chế vận chuyển | Kiểm tra status/header ở đối tượng, không diễn giải thành giao tiếp mạng |
| Dùng Response.error làm bằng chứng fetch resolve lỗi mạng | Nhầm factory với kết quả của fetch | Giữ nhánh catch cho Promise reject |
| Coi URL cuối là chuỗi mọi bước | Một giá trị không phải lịch sử | Chỉ báo nhãn đích quan sát được và giới hạn bằng chứng |
| Đổi chế độ để cố lấy dữ liệu bị lọc | Không sửa hợp đồng dữ liệu | Giữ giới hạn, làm rõ hợp đồng API |
| Dùng dữ liệu cũ sau một lượt lỗi | Người đọc hiểu nhầm kết quả cũ là mới | Xóa phần hiển thị đầu lượt rồi dựng lại khi OK |
| Cho type cors nghĩa là mọi header đều đọc được | Nhầm quyền đọc body với toàn bộ metadata | Chỉ dựa vào header thực sự quan sát được |
| Gắn nhãn “CORS lỗi” cho mọi TypeError | Không có bằng chứng đủ để gọi nguyên nhân | Ghi nhận thao tác thất bại ở lớp nào |
| Clone phản hồi để mở phần bị lọc | Sao chép không cấp thêm quyền quan sát | Không dùng clone như công cụ mở giới hạn |
| Dự đoán opaque cho mọi policy của ca no-cors khác origin | Bỏ qua điều kiện cấu hình của main fetch; mô hình sai có thể che lỗi ứng dụng | Trong fixture, chỉ opaque/follow bị giới hạn; opaque/error và opaque/manual phải REJECTED |

## Bài thực hành

Làm mỗi bài từ một bản sao gốc của HTML, từ đọc ma trận tới bổ sung hành vi và tổng hợp bằng chứng. Không cộng dồn thay đổi và không thay fixture bằng transport mạng. Các đoạn đáp án cần tên nội bộ phải được đặt trong cùng script/scope với demo hoặc trong harness của bản sao, không phải gõ vào một scope khác rồi giả định truy cập được.

### Bài 1. Lập bảng dự đoán

Với hai ca `direct` và `moved`, dự đoán cho cả ba chính sách:

- Mã kết quả ứng dụng.
- Có metadata hay không.
- Số mặt hàng.
- Cờ redirected nếu có metadata.

Chạy từng ca rồi đối chiếu. Giải thích vì sao `direct/manual` không bị giới hạn.

### Bài 2. Bổ sung nhãn đọc được

Thêm thuộc tính `readableForCatalog` vào metadata đầu ra của ứng dụng, không sửa facade và không đọc body để tính nhãn. Giá trị true chỉ khi type là basic/cors và URL cuối thuộc OUTPUTS. Nhãn này chỉ nói có thể tiếp tục các bước kiểm tra danh mục, chưa khẳng định HTTP, JSON hay schema đã đúng.

Đầu vào kiểm thử: direct, opaque, wrongFinal và http404 với follow. Dự đoán true, false, false, true theo thứ tự. Nếu http404 cho true, vì sao vẫn không hiển thị mặt hàng?

### Bài 3. Kiểm tra body không bị đọc sớm

Viết một hàm tự kiểm riêng: dựng facade bằng `fixtureTransport` cho ba ca `http404`, `wrongMedia`, `wrongFinal`; gọi `consumeCatalog` rồi kiểm tra `bodyUsed` vẫn false. Tiếp theo, dựng direct mới, tiêu thụ thành công và kiểm tra bodyUsed true.

Không tái dùng một direct đã đọc rồi để làm đối chứng. Mỗi phép đo dùng một phản hồi mới.

### Bài 4. Chấp nhận danh mục rỗng có chủ đích

Thêm một ca `empty` chỉ đọc, body là `{"items":[]}`, status 200 và media type JSON đúng. Giữ nguyên mọi giới hạn khác. Ca mới phải trả OK, danh sách rỗng và thông báo rõ “Danh mục hợp lệ, chưa có mặt hàng” thay vì LIMITED_OPAQUE hay SCHEMA.

Nêu sự khác biệt giữa ca empty và opaque dù cả hai đều không hiển thị phần tử li.

### Bài 5. Báo cáo không vượt bằng chứng

Một báo cáo viết: “132 điều kiện qua nên manual đã chặn mọi redirect; status 0 chứng minh dịch vụ lỗi; thử cors thành công chứng minh đọc được mọi header.”

Viết lại thành ba câu chính xác hơn. Mỗi câu phải ghi rõ phạm vi mô hình và điều chưa được kiểm thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Ca/chính sách | Kết quả | Metadata | Mặt hàng | redirected |
| --- | --- | --- | --- | --- |
| direct/follow | OK | Có | 2 | false |
| direct/error | OK | Có | 2 | false |
| direct/manual | OK | Có | 2 | false |
| moved/follow | OK | Có | 2 | true |
| moved/error | REJECTED | null | 0 | Không có phản hồi |
| moved/manual | LIMITED_REDIRECT | Có | 0 | false trong fixture một bước |

Direct không mô hình redirect nên chính sách manual không tự tạo phản hồi lọc. Với moved/manual, fixture không theo đích; cờ false không đồng nghĩa không gặp redirect.

### Bài 2

Thêm vào object được trả từ `metadataOf`, sau `versionHeaderVisible`; thêm dấu phẩy sau property cũ để object hợp lệ:

```js
readableForCatalog:
  ["basic", "cors"].includes(response.type) && OUTPUTS.has(response.url)
```

Đây là một property trong object, không phải đoạn chạy độc lập. http404 vẫn có bề mặt đọc được và địa chỉ đúng; bước HTTP sau đó từ chối dùng body. Đặt nhãn này là `success` sẽ gây hiểu nhầm.

### Bài 3

Đặt hàm sau cùng scope với các hàm demo rồi gọi trong harness của bạn:

```js
async function checkEarlyExitBodies() {
  const results = [];
  for (const id of ["http404", "wrongMedia", "wrongFinal", "direct"]) {
    const response = await fixtureTransport(id, buildRequest(id, "follow"));
    const out = await consumeCatalog(response);
    const wanted = id === "direct";
    if (response.bodyUsed !== wanted) {
      throw new Error("Sai quyền sở hữu body ở ca " + id);
    }
    results.push({ id, kind: out.kind, bodyUsed: response.bodyUsed });
  }
  return results;
}
```

Ba ca đầu false; direct true. Kiểm tra này chứng minh đường đi của consumer với facade đã dựng, không chứng minh lúc trình duyệt tải xong toàn bộ body trên mạng.

### Bài 4

Thực hiện đủ các thay đổi dưới trên một bản sao gốc; không thêm URL hoặc nhánh gửi mạng. Body danh mục rỗng hợp lệ vẫn là JSON object chứa mảng rỗng, không phải body null hoặc chuỗi byte rỗng.

**a. Trong object literal CASES**, thêm property dưới ngay sau dòng `const CASES = Object.freeze({`, trước các property cũ; không sửa object sau khi nó đã freeze. Vòng dựng option vốn dùng Object.entries(CASES), nên lựa chọn mới tự xuất hiện:

```js
empty: Object.freeze({ label: "danh mục hợp lệ rỗng", input: INPUT }),
```

**b. Trong fixtureTransport**, thêm nhánh này trước dòng cuối `return readableView();`:

```js
if (id === "empty") {
  return readableView({ body: '{"items":[]}' });
}
```

**c. Trong try kiểm tra schema của consumeCatalog**, thay toàn bộ return thành công bằng:

```js
const items = validateItems(value);
return result(
  "OK",
  items.length === 0
    ? "Danh mục hợp lệ, chưa có mặt hàng."
    : "Danh mục đã qua hợp đồng hiển thị.",
  items
);
```

**d. Trong runModelChecks**, thay object expected bằng bản đầy đủ có empty:

```js
const expected = {
  direct: "OK", moved: "OK", cors: "OK", opaque: "LIMITED_OPAQUE",
  rejected: "REJECTED", http404: "HTTP", badJson: "JSON",
  wrongMedia: "MEDIA", badShape: "SCHEMA", wrongFinal: "FINAL_URL",
  empty: "OK"
};
```

Giữ nguyên các ngoại lệ moved/error, moved/manual và opaque với policy khác follow. Thay phép kiểm số mục trong vòng lặp bằng:

```js
expect(out.items.length === (wanted === "OK" && id !== "empty" ? 2 : 0),
  id + "/" + policy + ": số mục");
```

Cuối cùng, trong runModelChecks, trước return, thêm kiểm tra thông báo không bị lẫn với trạng thái bị giới hạn:

```js
const emptyOut = await loadCase("empty", "follow");
expect(emptyOut.kind === "OK" && emptyOut.items.length === 0,
  "danh mục rỗng vẫn qua hợp đồng");
expect(emptyOut.note === "Danh mục hợp lệ, chưa có mặt hàng.",
  "thông báo danh mục rỗng rõ ràng");
```

Mở lại bản sao, chọn empty cho cả ba policy: đều OK và 0 mặt hàng. Bộ tự kiểm mở rộng có 146 điều kiện: 132 gốc, 12 cho ba lượt của ca mới và 2 kiểm tra bổ sung. Direct vẫn có hai mặt hàng; opaque/follow vẫn LIMITED_OPAQUE. Empty đã đọc, parse và kiểm tra hợp đồng thành công; opaque chưa cung cấp dữ liệu để làm các việc đó. Số đếm chỉ nói về test mô hình, không phải độ phủ Fetch Standard.

### Bài 5

Một cách viết đúng:

- Bộ tự kiểm đã qua các nhánh fixture; chưa kiểm thử redirect HTTP hoặc hành vi manual gốc của trình duyệt.
- Trong fixture bị giới hạn, status 0 không đại diện một HTTP status mà dịch vụ đã trả.
- Consumer đọc được header do fixture cors cấp; chưa có kiểm thử CORS gốc và không có bằng chứng rằng mọi header đều được lộ.

</details>

## Câu hỏi tự kiểm tra

1. Thuộc tính redirect của Request và thuộc tính redirected của Response trả lời hai câu hỏi khác nhau nào?
2. Vì sao status 0 của opaqueredirect không cho phép báo “dịch vụ đã trả lỗi HTTP 0”?
3. Khi cors không cho đọc X-Catalog-Version, có thể kết luận header đó không tồn tại ở dịch vụ không?
4. Response.redirect tạo ra Location đọc được trong đối tượng tự tạo có chứng minh mã trang nhận được Location của manual fetch thật không?
5. Nếu consumer từ chối URL cuối sau khi nhận phản hồi, điều đó có chứng minh chưa có liên lạc tới đích khác không?
6. Vì sao dùng phản hồi mới khi kiểm bodyUsed, và vì sao kết quả test đó không xác nhận toàn bộ quá trình tải body trên mạng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Request.redirect là lựa chọn chính sách trước thực hiện. Response.redirected là cờ quan sát trên phản hồi, không phải một cơ chế chặn trước hoặc số lần chuyển hướng; trong demo, cờ cũng chỉ là metadata fixture.
2. Opaqueredirect không lộ HTTP status bên trong. Số 0 là một giá trị của bề mặt đã lọc, nên ứng dụng phải báo giới hạn quan sát thay vì gán nó cho một mã HTTP thực.
3. Không. JavaScript chỉ biết header không nằm trong tập mình quan sát được. Fixture cors cấp một tập cố định; điều đó không chứng minh header gốc tồn tại hay vắng mặt và cũng không kiểm thử CORS gốc.
4. Không. Factory tạo đối tượng ở phía chương trình; manual của fetch trang nhận bề mặt lọc khi gặp redirect. Hai nguồn đối tượng có quyền quan sát khác nhau, và việc tạo factory không thực hiện mạng.
5. Không. Đó là kiểm tra kết quả để quyết định dùng dữ liệu sau thực hiện. Trong demo không có mạng; trong ứng dụng có mạng, không được mô tả phép so sánh đó là bảo đảm ngăn mọi liên lạc trước đó.
6. Phản hồi đã đọc có trạng thái riêng, tái dùng nó sẽ làm phép đo chịu ảnh hưởng lượt trước. BodyUsed trong test cho biết đường đọc của consumer trên body đã dựng; nó không đo thời điểm hay các quy tắc vận chuyển của trình duyệt.

</details>

## Checklist trước khi xuất bản

- [ ] Yêu cầu của demo chỉ được tạo từ mã ca và chính sách cố định; không có ô URL hoặc transport mạng.
- [ ] Request luôn GET, body null và credentials omit; không có cookie, tài khoản hay lưu trữ bền vững.
- [ ] Moved/follow, moved/error và moved/manual lần lượt trả OK, REJECTED và LIMITED_REDIRECT trong fixture.
- [ ] Direct/manual vẫn OK; opaque/error và opaque/manual trả REJECTED theo phạm vi no-cors khác origin giả định.
- [ ] Consumer xét type bị giới hạn trước HTTP; không có nhãn “HTTP 0” hoặc lời hứa đọc Location/body bị lọc.
- [ ] URL cuối được đối chiếu OUTPUTS, nhưng kết quả đó không được mô tả là bảo đảm chặn mọi liên lạc mạng.
- [ ] Http404, wrongMedia và wrongFinal dừng trước đọc body; direct chỉ đọc JSON một lần rồi xác nhận schema.
- [ ] Các lượt lỗi hoặc bị giới hạn xóa danh sách cũ; finally mở lại điều khiển và cờ running ngăn lượt ghi chồng.
- [ ] Response.redirect và Response.error được phân biệt rõ với kết quả thật của một lần fetch.
- [ ] Mỗi bài thực hành có đầu vào/đầu ra và lời giải khớp; bản empty mở rộng cập nhật đủ lựa chọn, fixture, consumer và self-test.
- [ ] Kết quả logic/DOM shim ghi riêng; native browser, redirect/CORS, bàn phím/focus và AT giữ NOT_TESTED nếu chưa thử.
- [ ] Fences, bảng, details, link và sơ đồ được rà soát; chỉ ghi đã render Mermaid hoặc đạt khả năng tiếp cận khi có kiểm chứng thật.

## Ghi nhớ

Chính sách yêu cầu được quyết định trước; metadata là bằng chứng quan sát sau; hợp đồng ứng dụng quyết định có hiển thị dữ liệu hay không. Giữ ba bước tách biệt giúp không gọi phản hồi bị lọc là HTTP lỗi, không coi một factory là thao tác mạng và không hứa nhìn thấy những gì nền tảng không cấp.

## Tài liệu tham khảo

Các nguồn dưới để tra ngữ nghĩa API; mô hình danh mục, nhãn kết quả và tập URL là thiết kế của bài, không phải thuật toán đầy đủ của nền tảng.

- [WHATWG Fetch: request redirect mode](https://fetch.spec.whatwg.org/#concept-request-redirect-mode): ba chính sách.
- [WHATWG Fetch: filtered responses](https://fetch.spec.whatwg.org/#concept-filtered-response): phần bề mặt bị lọc và URL list.
- [WHATWG Fetch: HTTP-redirect fetch](https://fetch.spec.whatwg.org/#http-redirect-fetch): xử lý chuyển hướng.
- [MDN: Request.redirect](https://developer.mozilla.org/en-US/docs/Web/API/Request/redirect): cấu hình yêu cầu.
- [MDN: Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type): phân biệt các loại phản hồi.
- [MDN: Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected) và [Response.url](https://developer.mozilla.org/en-US/docs/Web/API/Response/url): ý nghĩa metadata.
- [MDN: Response.redirect()](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirect_static) và [Response.error()](https://developer.mozilla.org/en-US/docs/Web/API/Response/error_static): tạo đối tượng để quan sát, không tự thực hiện mạng.

Đặc tả và tài liệu API không thay thế kiểm thử tích hợp. Bài đã cung cấp bộ tự kiểm logic có thể chạy; người học phải ghi riêng kết quả chạy thực tế và để các mục trình duyệt, mạng, bàn phím, công nghệ hỗ trợ là chưa kiểm thử nếu chưa thực hiện.
