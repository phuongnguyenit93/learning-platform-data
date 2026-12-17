# Quản lý cache HTTP và tùy chọn cache của fetch

> **Trọng tâm bài học:** Chọn cache mode bằng cách tách quyền dùng dữ liệu hiện tại, nhu cầu xác thực và quyết định lưu kết quả. **Nguyên tắc cốt lõi:** Đối chiếu đúng lớp cache, đúng biểu diễn và đúng tuổi; cùng một body trả về chưa chứng minh cùng hành trình hay cùng trạng thái sau lượt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách HTTP cache, Cache API và dữ liệu đang giữ trong biến của ứng dụng.
- Chọn giữa sáu giá trị `Request.cache` theo một yêu cầu đọc cụ thể.
- Phân biệt bản khớp, còn tươi, đã cũ và đã được xác thực lại.
- Đọc hành trình có `ETag`/`304` mà không coi `304` là JSON mới.
- Nêu tác động của lựa chọn cache lên cả kết quả hiện tại lẫn lần đọc kế tiếp.
- Ghi đúng giới hạn của một kiểm thử mô hình ngoại tuyến.

## Bối cảnh và kiến thức cần có

Bạn cần biết đối tượng `Request`, `Response`, Promise, hàm thuần và cách đọc JSON có kiểm tra hợp đồng.

Một danh mục khóa học công khai không nhất thiết phải được tải lại toàn bộ mỗi lần người học mở một thẻ. Nhưng “đã có dữ liệu” cũng không có nghĩa là ứng dụng được dùng nó vô thời hạn. Bài này giúp bạn đặt riêng ba quyết định: có một bản khớp hay không, được dùng bản đó lúc này không, và có lưu kết quả vừa nhận hay không.

Ta dùng một danh mục giả chỉ đọc. Mọi dữ kiện, đồng hồ và lần “trao đổi với nguồn” trong thực hành đều là mô phỏng trong bộ nhớ. Không có yêu cầu mạng, tài khoản, cookie, Service Worker hay thao tác sửa bộ nhớ đệm của trình duyệt.

## 1. Trước tiên, gọi đúng bộ nhớ đang nói tới

**HTTP cache** lưu phản hồi và quyết định tái sử dụng theo quy tắc HTTP. Cache riêng thường gắn với một người dùng trình duyệt; cache chia sẻ phục vụ nhiều người dùng. Chính sách phản hồi phải phù hợp đối tượng được phép nhận nội dung. Bài chỉ dùng danh mục công khai, không dùng dữ liệu cá nhân. [MDN: HTTP caching, các loại cache](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching#types_of_caches).

**Cache API** là giao diện `Cache`/`CacheStorage` do mã ứng dụng quản lý. Gọi `caches.match()` không đồng nghĩa với tra HTTP cache. Mục trong Cache API không tự hết hạn theo `Cache-Control`; ứng dụng phải thiết kế cập nhật và dọn dữ liệu. API này cũng không chỉ dành riêng cho Service Worker. [MDN: Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache).

**Biến JavaScript** như `let catalog` chỉ giữ giá trị trong vòng đời mã đang chạy. Giữ object trong biến không tự tạo mục HTTP cache hay Cache API.

| Nơi giữ dữ liệu | Chủ thể quyết định cập nhật trong mô hình học | Bài này có ghi vào đó không? |
| --- | --- | --- |
| HTTP cache thật | Nền tảng theo Fetch/HTTP và chính sách liên quan | Không |
| Cache API thật | Mã ứng dụng thông qua API lưu trữ | Không |
| Bộ dữ kiện JavaScript của demo | Hàm mô phỏng, mỗi lượt bắt đầu từ bản sao mới | Có, chỉ trên bản sao cục bộ |
| Nội dung đang hiển thị | Hàm dựng báo cáo | Có, bằng `textContent` |

Do đó, thấy báo cáo `cacheAction: "write"` trong demo chỉ có nghĩa là hàm trả về một bản ghi giả định sẽ được lưu. Nó không đo hay thay đổi cache thật.

## 2. Một mục khớp chưa chắc là một mục dùng được ngay

### 2.1. Khớp đúng biểu diễn

Cùng đường dẫn nhưng khác query có thể là hai tài nguyên khác nhau. Khi nội dung phụ thuộc header, phản hồi có thể dùng `Vary` để nêu những trường yêu cầu ảnh hưởng tới biểu diễn. Ví dụ, hai ngôn ngữ của danh mục không được coi là một bản chỉ vì URL giống nhau. [MDN: Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary).

Trong demo, chỉ có một URL giả định và hai nhãn ngôn ngữ `vi`/`en`. Hàm so sánh nhãn chính xác để minh họa việc chọn biến thể. Đây không phải bộ phân tích `Vary`, không thực hiện thương lượng ngôn ngữ hay thuật toán khóa cache của trình duyệt. Bộ nhớ mô phỏng chỉ có **một ô**: nhận biến thể khác có thể thay ô đó. Cache thực không bị giới hạn một ô như ví dụ.

### 2.2. Còn tươi là quyền tái sử dụng, không phải lời hứa nội dung mới nhất

RFC 9111 mô tả một phản hồi còn tươi khi tuổi hiện tại nhỏ hơn thời hạn tươi. Đến đúng ranh giới bằng nhau, phép so sánh đó không còn đúng. Tuổi HTTP thực còn xét các thời điểm và dữ kiện trong quá trình nhận, lưu, chuyển tiếp; không chỉ lấy thời điểm bấm nút trừ một dòng `Date`. [RFC 9111, mục 4.2 và 4.2.3](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2).

Để học phép so sánh, demo chủ động bỏ độ trễ và mọi tuổi có sẵn khi nhận. Mọi mốc là **giây mô phỏng**, không phải giờ hệ thống:

```js
function fixtureFreshness(now, receivedAt, maxAge) {
  const age = now - receivedAt;
  return { age, fresh: age < maxAge };
}

console.log(fixtureFreshness(100, 90, 60)); // age 10, fresh true
console.log(fixtureFreshness(100, 40, 60)); // age 60, fresh false
```

Hai kết luận khác nhau cần được giữ riêng:

- “Còn tươi” nghĩa là được phép dùng theo điều kiện tương ứng, không chứng minh nguồn chưa đổi sau lần nhận.
- “Đã cũ” không đồng nghĩa byte bị hỏng. Có thể xác thực rồi tiếp tục dùng cùng body.

Header `Age` là dữ kiện tuổi theo giây, không phải phiên bản nghiệp vụ. Chỉ nhìn `Age` cũng không đủ biết toàn bộ đường đi của phản hồi. [MDN: Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Age).

### 2.3. Chính sách của phản hồi không phải tùy chọn trong JavaScript

Đọc các chỉ thị phổ biến theo vai trò của chúng:

| Chỉ thị phản hồi | Ý nghĩa cần phân biệt |
| --- | --- |
| `max-age=60` | Thời hạn tươi khai báo là 60 giây; không phải mỗi lần đọc lại được cộng thêm 60 giây |
| `no-cache` | Có thể lưu, nhưng không tái sử dụng mà chưa xác thực theo điều kiện của chỉ thị |
| `no-store` | Không lưu phản hồi theo quy tắc của chỉ thị; không phải lệnh xóa mọi dữ liệu đã tồn tại ở mọi lớp |
| `private` | Không để cache chia sẻ lưu; không có nghĩa là đã mã hóa hoặc đã phân quyền |
| `must-revalidate` | Khi đã cũ, yêu cầu xác thực trước khi dùng lại |

Không ghép tùy tiện tất cả chỉ thị vào một chuỗi “cho chắc”. Chọn chính sách trên dịch vụ theo loại dữ liệu. [MDN: Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).

Demo **không** phân tích những chuỗi header này. Nó chỉ nhận các mục đã được chuẩn bị là có thể lưu và không có ràng buộc xác thực thêm; một kịch bản riêng có kết quả nguồn không cho lưu. Không dùng mô hình này để kết luận cách một trình duyệt xử lý mọi tổ hợp chỉ thị.

## 3. Sáu lựa chọn `cache` trả lời những câu hỏi nào?

`Request.cache` là thuộc tính chỉ đọc; khi dựng yêu cầu, truyền lựa chọn trong `RequestInit`. Bảng dưới là bản đồ cho trường hợp cơ bản có mục hợp lệ, không có chính sách bổ sung ngoài dữ kiện đã nêu. “Cập nhật” luôn còn phụ thuộc điều kiện được phép lưu.

| Giá trị | Xem bản có sẵn? | Khi có bản cơ bản khớp | Khi không có bản khớp | Lưu kết quả đủ điều kiện? |
| --- | --- | --- | --- | --- |
| `default` | Có | Dùng bản còn tươi; bản cũ đi qua đường xác thực | Đọc từ nguồn | Có |
| `no-cache` | Có | Xác thực kể cả khi bản còn tươi | Đọc từ nguồn | Có |
| `reload` | Không dùng bản cũ để đáp ứng | Đọc từ nguồn | Đọc từ nguồn | Có |
| `no-store` | Không | Đọc từ nguồn | Đọc từ nguồn | Không cho lượt này |
| `force-cache` | Có | Ưu tiên bản khớp, không dựa vào độ cũ trong trường hợp cơ bản | Đọc từ nguồn | Có |
| `only-if-cached` | Có | Chỉ lấy bản khớp ở cache | Không chuyển sang đọc mạng | Không có kết quả nguồn mới để lưu |

### Sơ đồ quyết định của fixture, không phải toàn bộ HTTP cache

Sơ đồ diễn tả đúng tập dữ kiện nhỏ trong phần thực hành: không có chính sách stale bổ sung và mỗi lượt chỉ có một ô. Nhánh “dùng ngay” gồm force-cache, only-if-cached hoặc default với mục còn tươi; no-cache không đi nhánh này.

```mermaid
flowchart TD
  A["Chọn kịch bản cố định và cache mode"] --> B{"Mode cho tra ô cache?"}
  B -->|Không| H["Chuẩn bị một lần thử nguồn giả"]
  B -->|Có| C{"Có mục khớp biến thể?"}
  C -->|Không| G{"only-if-cached?"}
  G -->|Có| E["MODEL_CACHE_MISS, không thử nguồn"]
  G -->|Không| H
  C -->|Có| D{"Chính sách cho dùng ngay?"}
  D -->|Có| F["Trả body cũ, không đổi mốc nhận"]
  D -->|Không| I{"Có tag trong mục?"}
  I -->|Có| J["Mang tag vào bước xác thực giả"]
  I -->|Không| H
  J --> H
  H --> K{"Nguồn giả khả dụng?"}
  K -->|Không| L["MODEL_SOURCE_UNAVAILABLE, không fallback"]
  K -->|Có| M{"Tag đã mang khớp phiên bản nguồn?"}
  M -->|Có| N["304 giả, giữ body và làm mới metadata"]
  M -->|Không| O["200 giả và body mới"]
  O --> P{"Mode và dữ kiện cho lưu?"}
  P -->|Có| Q["Ghi ô mới"]
  P -->|Không| R["Giữ ô ban đầu"]
  F --> S["Đối chiếu data, after và dấu vết"]
  N --> S
  Q --> S
  R --> S
  E --> S
  L --> S
```

Tra API tại [MDN: Request.cache](https://developer.mozilla.org/en-US/docs/Web/API/Request/cache). Đây là lựa chọn tương tác với **HTTP cache**, không phải cấu hình Cache API, không phải tên chức năng dọn dữ liệu và không phải lệnh tái tải cả trang.

Hai điểm phải tra thêm ở chuẩn:

- `only-if-cached` chỉ kết hợp với `mode: "same-origin"`; constructor từ chối tổ hợp không phù hợp. Chuẩn Fetch hiện hành mô tả cache miss bằng lỗi mạng, không cung cấp một body JSON cho ứng dụng. Không thiết kế nhánh thất bại chỉ dựa vào một mã `504` hay một chuỗi thông báo lỗi cố định.
- `default` có những đường khác khi phản hồi có chính sách như `stale-while-revalidate`; bảng cơ bản không mô phỏng cập nhật nền. [WHATWG Fetch: cache mode](https://fetch.spec.whatwg.org/#concept-request-cache-mode).

Đoạn sau **chỉ dựng mô tả**, tuyệt đối không gửi yêu cầu:

```js
const plan = new Request("https://catalog.example.test/courses", {
  method: "GET",
  mode: "same-origin",
  credentials: "omit",
  cache: "no-cache"
});
console.log(plan.cache, plan.mode, plan.credentials);
// no-cache same-origin omit
// Không truyền plan cho fetch trong bài này.
```

Constructor chạy được không chứng minh tài nguyên tồn tại, có quyền truy cập, cache đang có mục hay nguồn đã được liên hệ. Với `only-if-cached`, cần dựng lại `Request` với lựa chọn đó và `same-origin`, chứ không gán lại thuộc tính `cache` của object cũ.

## 4. Xác thực lại: tiết kiệm body, không xóa chi phí chờ

`ETag` là bộ xác thực do phía nguồn cung cấp cho một biểu diễn. Không tự suy rằng nó luôn là hash, số thứ tự hay thời điểm. Trong quy trình đọc có điều kiện, giá trị đó có thể được dùng trong `If-None-Match`. [MDN: ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag).

Xét hợp đồng hư cấu của bài:

1. Đã lưu danh mục phiên bản 1 cùng tag `"catalog-vi-v1"`.
2. Mục đã cũ, người dùng yêu cầu kiểm tra lại.
3. Nguồn mô phỏng nhận bộ xác thực và vẫn có phiên bản 1.
4. Trao đổi mô phỏng nhận `304`, không có body mới.
5. Bộ điều phối giữ body phiên bản 1, làm mới metadata trong mô hình, trả dữ liệu dùng được cho giao diện.

Nếu nguồn đã chuyển phiên bản 2, bộ điều phối nhận `200` và body mới. Nếu bản cũ không có bộ xác thực được mô hình hỗ trợ, nó thực hiện một lần đọc đầy đủ thay vì tự bịa điều kiện.

`304` gắn với đáp ứng cho yêu cầu có điều kiện và không mang body tài nguyên mới. Vì vậy, đừng gọi `json()` trên một `304` trần rồi mong nhận lại danh mục. [MDN: 304 Not Modified](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/304).

Cần phân biệt **mã của trao đổi xác thực** với **phản hồi hiệu lực sau khi cache xử lý**. Khi Fetch tự xác thực qua HTTP cache, bước phối hợp có thể dùng body đã lưu và trả phản hồi hiệu lực; bảng Network không nhất thiết giống `response.status` mà mã ứng dụng sử dụng. [WHATWG Fetch: HTTP-network-or-cache fetch](https://fetch.spec.whatwg.org/#http-network-or-cache-fetch).

Trong demo, hai trường `wireStatus` và `effectiveStatus` được đặt riêng để học sự phân biệt này. Chúng vẫn chỉ là trường trong plain object, không phải hai Response thực.

## 5. Thiết kế tình huống: cùng danh mục, nhiều đường đi

### 5.1. Dữ liệu và đồng hồ đóng

Ứng dụng giả định chỉ đọc `https://catalog.example.test/courses`. Không mở địa chỉ này. Danh mục tiếng Việt có hai phiên bản:

- Phiên bản 1: khóa DOM, giá mô phỏng 100 đơn vị.
- Phiên bản 2: cùng khóa, giá mô phỏng 110 đơn vị.

Đơn vị chỉ phục vụ đối chiếu, không là chào giá. Mọi mục được tạo trước, không nhận URL, header, body hay cookie do người học nhập. Dữ liệu không được dùng để quyết định giao dịch thực.

Mốc `now = 100`, thời hạn cơ bản 60 giây. Mục nhận ở giây 90 có tuổi 10; nhận ở giây 0 có tuổi 100. Mọi lượt độc lập: chạy một kịch bản không làm thay dữ kiện cho kịch bản sau.

| Mã kịch bản | Mục ban đầu | Nguồn mô phỏng | Câu hỏi chính |
| --- | --- | --- | --- |
| `fresh` | `vi`, nhận lúc 90, phiên bản 1 | Có phiên bản 1 | Có cần liên hệ nguồn? |
| `stale-same` | `vi`, nhận lúc 0, phiên bản 1 | Vẫn phiên bản 1 | Tái dùng body sau xác thực? |
| `stale-changed` | Như trên | Phiên bản 2 | Khi nào thay body? |
| `miss` | Trống | Phiên bản 1 | Đọc mới hay dừng? |
| `boundary` | `vi`, nhận lúc 40 | Phiên bản 1 | Tuổi bằng 60 còn tươi không? |
| `no-validator` | Bản cũ không có tag | Phiên bản 1 | Có thể tự tạo `304` không? |
| `offline-stale` | Bản cũ có tag | Nguồn giả định không liên lạc được | Chính sách nào cần nguồn? |
| `offline-fresh` | Bản còn tươi | Như trên | Có đường không cần nguồn? |
| `variant-miss` | Chỉ có mục `en` | Có dữ liệu `vi` | Khác biến thể có phải hit? |
| `not-storable` | Trống | Phản hồi mới không cho lưu | Đọc được có nghĩa lưu được? |

### 5.2. Phạm vi cố ý nhỏ

Mô hình chỉ có GET, phản hồi hiệu lực 200 và hai phiên bản. Không có redirect, lỗi HTTP 4xx/5xx, Range, nén, Last-Modified, phân vùng cache, eviction, trình phân tích Cache-Control, chính sách stale thêm hay Service Worker. `sourceAvailable: false` là dữ kiện fixture, không phải kết quả đọc `navigator.onLine`.

Hàm không cố bắt chước toàn bộ HTTP. Nó được thiết kế để trả lời một câu hỏi hẹp: với cùng dữ kiện đơn giản, đổi cache mode làm đường quyết định thay thế nào?

## 6. Ví dụ hoàn chỉnh: bàn đối chiếu cache ngoại tuyến

**Kịch bản nghiệm thu đầu-cuối:** với `now = 100`, chọn `stale-same` + `default` rồi Phân tích; báo cáo phải có `wireStatus: 304`, `effectiveStatus: 200`, phiên bản 1 và mốc nhận sau lượt 100. Chuyển sang `miss` + `only-if-cached`: kết quả cũ phải bị thay bằng báo cáo lỗi mô hình, `originAttempts: 0`, `data: null`. Cuối cùng bấm Đặt lại lựa chọn rồi Phân tích: `fresh` + `default` dùng bản tươi, mốc nhận vẫn 90. Hành trình xác nhận nhánh mô hình và khả năng phục hồi báo cáo, không xác nhận cache hay bàn phím trình duyệt.

Lưu toàn bộ khối thành `cache-lab.html`, rồi mở tệp trong trình duyệt. Không cần máy chủ, package hay Internet. Chọn kịch bản, cache mode và bấm **Phân tích**. Nút **Tự kiểm mô hình** chỉ gọi hàm thuần bên trong trang.

Trang không dùng `fetch`, XHR, WebSocket, Cache API, cookie hay lưu trữ bền. Chính sách `connect-src 'none'` thêm một rào chặn kết nối cho trang; nó không thay thế việc đọc mã hay kiểm thử hành vi nền tảng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Bàn đối chiếu cache ngoại tuyến</title>
  <style>
    body { max-width: 72rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #182636; background: #fff; }
    form { display: grid; gap: .8rem; padding: 1rem; background: #eef4f8; }
    select, button { font: inherit; padding: .5rem; max-width: 100%; }
    button { cursor: pointer; }
    :focus-visible { outline: 3px solid #a33d00; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
      border: 1px solid #768b9c; background: #f7f9fb; }
    .actions { display: flex; flex-wrap: wrap; gap: .6rem; }
  </style>
</head>
<body>
  <main>
    <h1>Bàn đối chiếu cache</h1>
    <p>Chỉ là mô hình quyết định trong bộ nhớ. Không kiểm tra HTTP cache thật.</p>
    <form id="lab">
      <label for="scenario">Kịch bản độc lập</label>
      <select id="scenario" name="scenario"></select>
      <label for="mode">Cache mode</label>
      <select id="mode" name="mode"></select>
      <div class="actions">
        <button type="submit">Phân tích</button>
        <button id="checks" type="button">Tự kiểm mô hình</button>
        <button id="reset" type="button">Đặt lại lựa chọn</button>
      </div>
    </form>
    <p id="status" role="status">Sẵn sàng; chưa chạy phân tích.</p>
    <h2>Kết quả mô phỏng</h2>
    <pre id="report">Mọi lượt bắt đầu từ fixture gốc.</pre>
  </main>
  <script>
    "use strict";
    const MODES = Object.freeze([
      "default", "no-cache", "reload", "no-store", "force-cache", "only-if-cached"
    ]);
    const NOW = 100;
    const MAX_AGE = 60;
    const URL_LABEL = "https://catalog.example.test/courses";
    const clone = (value) => JSON.parse(JSON.stringify(value));
    function deepFreeze(value) {
      for (const child of Object.values(value)) {
        if (child && typeof child === "object") deepFreeze(child);
      }
      return Object.freeze(value);
    }
    function dataFor(variant, version) {
      return {
        language: variant,
        version,
        items: [{ id: "dom", title: variant === "vi" ? "DOM cơ bản" : "DOM basics",
          priceUnits: version === 1 ? 100 : 110 }]
      };
    }
    function tagFor(variant, version) {
      return '"catalog-' + variant + '-v' + version + '"';
    }
    function entryAt(receivedAt, variant = "vi", hasTag = true) {
      return { variant, receivedAt, maxAge: MAX_AGE,
        etag: hasTag ? tagFor(variant, 1) : null, data: dataFor(variant, 1) };
    }
    function scenario(label, entry, overrides = {}) {
      return { label, entry, requestVariant: "vi", sourceVersion: 1,
        sourceAvailable: true, sourceStoreAllowed: true, ...overrides };
    }
    const SCENARIOS = deepFreeze({
      fresh: scenario("Còn tươi, nguồn không đổi", entryAt(90)),
      "stale-same": scenario("Đã cũ, nguồn không đổi", entryAt(0)),
      "stale-changed": scenario("Đã cũ, nguồn phiên bản 2", entryAt(0),
        { sourceVersion: 2 }),
      miss: scenario("Chưa có mục", null),
      boundary: scenario("Đúng ranh giới 60 giây", entryAt(40)),
      "no-validator": scenario("Đã cũ, không có tag", entryAt(0, "vi", false)),
      "offline-stale": scenario("Đã cũ, nguồn không liên lạc được", entryAt(0),
        { sourceAvailable: false }),
      "offline-fresh": scenario("Còn tươi, nguồn không liên lạc được", entryAt(90),
        { sourceAvailable: false }),
      "variant-miss": scenario("Chỉ có biến thể tiếng Anh", entryAt(90, "en")),
      "not-storable": scenario("Nguồn trả bản không cho lưu", null,
        { sourceStoreAllowed: false })
    });

    function simulate(scenarioId, cacheMode) {
      if (!Object.hasOwn(SCENARIOS, scenarioId)) throw new TypeError("Sai mã kịch bản");
      if (!MODES.includes(cacheMode)) throw new TypeError("Sai cache mode");
      const s = clone(SCENARIOS[scenarioId]);
      const before = clone(s.entry);
      let after = clone(s.entry);
      const trace = [];
      const readsCache = cacheMode !== "no-store" && cacheMode !== "reload";
      const match = readsCache && s.entry !== null &&
        s.entry.variant === s.requestVariant;
      const age = match ? NOW - s.entry.receivedAt : null;
      const fresh = match ? age < s.entry.maxAge : null;
      let originAttempts = 0;
      let wireStatus = null;
      let cacheAction = "none";
      let validator = null;
      function finish(source, data, error = null) {
        return { model: "offline-single-slot-v1", scenarioId, cacheMode,
          requestMode: "same-origin", credentials: "omit", urlLabel: URL_LABEL,
          lookup: readsCache ? "performed" : "skipped",
          match: readsCache ? Boolean(match) : null, age, fresh,
          source, originAttempts, wireStatus,
          effectiveStatus: error ? null : 200,
          validator, cacheAction, error, data: clone(data),
          before: clone(before), after: clone(after), trace: [...trace] };
      }
      if (!readsCache) {
        trace.push("Không dùng ô cache để đáp ứng lượt này.");
      } else if (!match) {
        trace.push("Không có mục khớp biến thể vi.");
      } else {
        trace.push("Có mục khớp; tuổi " + age + " giây; fresh=" + fresh + ".");
      }
      if (match && (cacheMode === "force-cache" || cacheMode === "only-if-cached" ||
          (cacheMode === "default" && fresh))) {
        trace.push("Dùng body có sẵn; không đổi mốc receivedAt.");
        return finish(fresh ? "cache-fresh" : "cache-stale", s.entry.data);
      }
      if (cacheMode === "only-if-cached") {
        trace.push("Cache miss; không chuyển sang nguồn.");
        return finish("error", null, "MODEL_CACHE_MISS");
      }
      if (match && s.entry.etag !== null) {
        validator = s.entry.etag;
        trace.push("Mang tag cũ tới bước xác thực mô phỏng.");
      }
      originAttempts = 1;
      if (!s.sourceAvailable) {
        trace.push("Lần liên hệ nguồn mô phỏng thất bại; không tự fallback.");
        return finish("error", null, "MODEL_SOURCE_UNAVAILABLE");
      }
      const nextTag = tagFor(s.requestVariant, s.sourceVersion);
      if (validator !== null && validator === nextTag) {
        wireStatus = 304;
        after = { ...clone(s.entry), receivedAt: NOW, maxAge: MAX_AGE };
        cacheAction = "refresh";
        trace.push("Nguồn mô phỏng 304: giữ body, làm mới metadata của ô.");
        return finish("validated-cache", after.data);
      }
      wireStatus = 200;
      const data = dataFor(s.requestVariant, s.sourceVersion);
      trace.push("Nguồn mô phỏng 200: có body danh mục.");
      if (cacheMode !== "no-store" && s.sourceStoreAllowed) {
        after = { variant: s.requestVariant, receivedAt: NOW,
          maxAge: MAX_AGE, etag: nextTag, data: clone(data) };
        cacheAction = "write";
        trace.push("Kết quả đủ điều kiện: ghi vào ô mô phỏng.");
      } else {
        trace.push("Không ghi kết quả lượt này; ô ban đầu không bị xóa.");
      }
      return finish("source-200", data);
    }

    function runModelChecks() {
      let passed = 0;
      function check(ok, label) {
        if (!ok) throw new Error("Không đạt: " + label);
        passed += 1;
      }
      let r = simulate("fresh", "default");
      check(r.source === "cache-fresh", "default dùng bản tươi");
      check(r.originAttempts === 0, "hit tươi không liên hệ nguồn");
      check(r.after.receivedAt === 90, "đọc không tự trẻ hóa mục");
      r = simulate("boundary", "default");
      check(r.fresh === false && r.age === 60, "biên bằng thời hạn là stale");
      check(r.wireStatus === 304, "biên đi qua xác thực");
      r = simulate("fresh", "no-cache");
      check(r.wireStatus === 304 && r.originAttempts === 1, "no-cache xác thực bản tươi");
      check(r.effectiveStatus === 200, "304 không thành body mới");
      r = simulate("stale-same", "default");
      check(r.cacheAction === "refresh", "không đổi dùng lại body");
      check(r.after.receivedAt === NOW, "xác thực đổi metadata");
      r = simulate("stale-changed", "default");
      check(r.wireStatus === 200 && r.data.version === 2, "nguồn đổi thì thay body");
      r = simulate("no-validator", "default");
      check(r.validator === null && r.wireStatus === 200, "không bịa validator");
      r = simulate("stale-same", "reload");
      check(r.lookup === "skipped" && r.validator === null, "reload không dùng bản cũ");
      check(r.cacheAction === "write", "reload có thể cập nhật");
      r = simulate("stale-changed", "no-store");
      check(r.data.version === 2, "no-store vẫn có kết quả lượt này");
      check(r.after.data.version === 1 && r.after.receivedAt === 0,
        "no-store không thay ô đã có");
      r = simulate("offline-stale", "default");
      check(r.error === "MODEL_SOURCE_UNAVAILABLE", "default stale không có nguồn");
      r = simulate("offline-stale", "force-cache");
      check(r.source === "cache-stale" && r.originAttempts === 0, "force-cache trong fixture");
      r = simulate("miss", "force-cache");
      check(r.originAttempts === 1, "force-cache miss vẫn cần nguồn");
      r = simulate("miss", "only-if-cached");
      check(r.error === "MODEL_CACHE_MISS" && r.originAttempts === 0,
        "only-if-cached miss không thử nguồn");
      check(r.effectiveStatus === null, "lỗi mô hình không bịa HTTP status");
      r = simulate("variant-miss", "only-if-cached");
      check(r.match === false, "không dùng nhầm biến thể");
      r = simulate("not-storable", "reload");
      check(r.data.version === 1 && r.after === null && r.cacheAction === "none",
        "đọc được không có nghĩa được lưu");
      for (const scenarioId of Object.keys(SCENARIOS)) {
        for (const mode of MODES) {
          const a = simulate(scenarioId, mode);
          const b = simulate(scenarioId, mode);
          check(JSON.stringify(a) === JSON.stringify(b), "lượt độc lập xác định");
          check(a.originAttempts <= 1 && a.trace.length <= 5, "công việc hữu hạn");
          if (mode === "no-store") {
            check(JSON.stringify(a.before) === JSON.stringify(a.after),
              "no-store giữ ô fixture");
          }
          if (mode === "only-if-cached") {
            check(a.originAttempts === 0, "không có fallback ẩn");
          }
        }
      }
      const snapshot = JSON.stringify(SCENARIOS);
      const mutable = simulate("fresh", "default");
      mutable.data.items[0].title = "Chỉ đổi bản trả về";
      mutable.after.data.items[0].title = "Không đổi fixture";
      check(JSON.stringify(SCENARIOS) === snapshot, "không rò tham chiếu fixture");
      return { passed, scope: "pure offline model, not native HTTP cache" };
    }

    const form = document.getElementById("lab");
    const scenarioSelect = document.getElementById("scenario");
    const modeSelect = document.getElementById("mode");
    const status = document.getElementById("status");
    const report = document.getElementById("report");
    function addOption(select, value, label) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.append(option);
    }
    for (const [id, s] of Object.entries(SCENARIOS)) addOption(scenarioSelect, id, s.label);
    for (const mode of MODES) addOption(modeSelect, mode, mode);
    function clearReport(message) {
      status.textContent = message;
      report.textContent = "Chưa có kết quả cho lựa chọn hiện tại.";
    }
    form.addEventListener("change", () => clearReport("Lựa chọn đã đổi; bấm Phân tích."));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      try {
        const result = simulate(scenarioSelect.value, modeSelect.value);
        report.textContent = JSON.stringify(result, null, 2);
        status.textContent = result.error
          ? "Mô hình dừng ở " + result.error + "; không phải HTTP error đo được."
          : "Đã phân tích: " + result.source + "; không có yêu cầu mạng thật.";
      } catch (error) {
        clearReport("Không phân tích được: " + error.message);
      }
    });
    document.getElementById("checks").addEventListener("click", () => {
      try {
        const result = runModelChecks();
        report.textContent = JSON.stringify(result, null, 2);
        status.textContent = "Đạt " + result.passed + " kiểm tra mô hình; chưa kiểm tra cache thật.";
      } catch (error) {
        clearReport("Tự kiểm thất bại: " + error.message);
      }
    });
    document.getElementById("reset").addEventListener("click", () => {
      scenarioSelect.value = "fresh";
      modeSelect.value = "default";
      clearReport("Đã đặt lại lựa chọn, không xóa bộ nhớ trình duyệt.");
    });
  </script>
</body>
</html>
```

### 6.1. Đọc báo cáo mà không nhầm tầng

Bắt đầu với `stale-same` và `default`:

- `lookup: performed`, `age: 100`, `fresh: false` mô tả ô trước quyết định.
- `originAttempts: 1` là một lần gọi nhánh nguồn giả, không phải một gói mạng.
- `wireStatus: 304` mô tả kết quả nguồn giả của nhánh xác thực.
- `effectiveStatus: 200` và `data.version: 1` mô tả kết quả kết hợp trong mô hình.
- `cacheAction: refresh`, `after.receivedAt: 100` cho thấy làm mới metadata.

Đổi sang `stale-changed` mà giữ `default`: tag không còn khớp phiên bản nguồn giả, nên `wireStatus` là 200, `data.version` là 2 và hành động là `write`.

Đổi sang `fresh` + `no-store`: `lookup` bị bỏ qua, `match` là `null`, không phải `false`. Mô hình không thực hiện tra cứu cho quyết định; phần `before` vẫn được đưa ra để học viên đối chiếu fixture. Không suy rằng ứng dụng thực có một API tương tự để liệt kê HTTP cache.

### 6.2. Bốn quyết định thiết kế quan trọng

**Không để một lượt tạo dữ kiện cho lượt sau.** Tất cả đầu vào fixture được đóng băng; hàm sao chép trước khi xử lý và trước khi trả kết quả. Bạn có thể so sánh hai mode mà không cần nhớ nút nào đã bấm trước đó. Đây là chủ đích sư phạm, không phải mô tả cache thật luôn bị đặt lại.

**Đo riêng kết quả và thay đổi trạng thái.** Hai mode có thể cùng cho danh mục phiên bản 1 nhưng khác số lần cần nguồn, khác metadata hoặc khác quyết định lưu. Vì vậy, chỉ kiểm tra nội dung hiển thị là chưa đủ cho bài cache.

**Không dựng Response giả với mã trạng thái “lỗi cache”.** `MODEL_CACHE_MISS` và `MODEL_SOURCE_UNAVAILABLE` là tên nhánh của mô hình. Không gán chúng thành status 0 hay 504, không đọc `error.message` của trình duyệt để đoán một mã nghiệp vụ.

**Không có fallback ngầm.** Khi nhánh đang cần nguồn mà fixture báo không liên lạc được, mô hình trả lỗi. Nó không tự chọn dữ liệu cũ theo chính sách khác. Nếu sản phẩm muốn hiển thị dữ liệu cũ, phải đặt một chính sách riêng, nhãn tuổi dữ liệu và điều kiện cho phép rõ ràng; demo cơ bản không triển khai chính sách đó.

### 6.3. Cách đọc tên `source-200`

Tên này không có nghĩa là đã đi Internet hoặc đã tới origin thực. Nó chỉ là một giá trị enum trong fixture. Tương tự, `urlLabel` là nhãn cố định được in ra; hàm không dùng nó làm đích kết nối.

Mỗi lần nhánh nguồn được phép chạy, tối đa một lần thử mô phỏng. Không có timer, vòng lặp retry, yêu cầu nền hay xử lý đang chạy sau khi người dùng đổi lựa chọn. Hàm đồng bộ và đầu vào hữu hạn giúp tập trung vào quyết định cache trước khi học điều phối bất đồng bộ phức tạp hơn.

## 7. Các hành trình cần tự đối chiếu

Mở trang mới hoặc dùng cùng trang: kết quả vẫn độc lập theo từng lượt.

| Lựa chọn | Kết quả phải giải thích được trong mô hình |
| --- | --- |
| `fresh` + `default` | Không cần nguồn; vẫn nhận lúc 90, không được trẻ hóa chỉ vì đọc |
| `fresh` + `no-cache` | Có xác thực; nguồn giả 304; body cũ tiếp tục dùng |
| `stale-same` + `reload` | Không dùng tag từ ô cũ, nhận 200 đầy đủ và ghi lại |
| `stale-changed` + `no-store` | Lượt hiện tại thấy phiên bản 2; ô giả sau lượt vẫn phiên bản 1 |
| `miss` + `force-cache` | Vẫn phải cần nguồn, không phải chế độ đảm bảo ngoại tuyến |
| `miss` + `only-if-cached` | Lỗi mô hình, không có lần liên hệ nguồn |
| `offline-stale` + `default` | Lỗi nguồn mô phỏng, không tự đổi chính sách |
| `offline-stale` + `force-cache` | Dùng bản cũ trong phạm vi fixture không có ràng buộc bổ sung |
| `offline-fresh` + `default` | Dùng bản tươi, không thử nhánh nguồn |
| `variant-miss` + `only-if-cached` | Mục tiếng Anh không đáp ứng yêu cầu tiếng Việt |
| `not-storable` + `reload` | Có dữ liệu hiện tại, `after` vẫn trống |

Bấm **Tự kiểm mô hình**. Hàm dừng ngay ở điều kiện sai đầu tiên và chỉ trả tổng số điều kiện đã qua nếu hoàn tất. Các phép so sánh trong đó kiểm tra chính chương trình được công bố, không kiểm tra tính tuân thủ của engine đối với HTTP caching.

## 8. Áp dụng vào quyết định giao diện

Giả sử nhóm sản phẩm có hai nhu cầu đọc danh mục:

- Mở trang thông thường: cân bằng tốc độ và độ tươi theo chính sách HTTP đã được thiết kế.
- Người dùng bấm “Kiểm tra cập nhật”: cần một đường xác thực, và giao diện phải nói rõ nếu chưa kiểm tra được.

Bài không áp đặt một lựa chọn cho mọi sản phẩm. Hãy mô tả hợp đồng trước: dữ liệu cũ tối đa bao lâu được chấp nhận, kết quả có quyết định hành động quan trọng không, và khi không có nguồn thì hiện gì. Trong fixture, có thể dùng `default` để thảo luận lượt mở thường, `no-cache` để thảo luận xác thực và `only-if-cached` để thảo luận việc cấm liên hệ nguồn. Đó là **liên hệ thiết kế**, không phải cam kết các mode đủ thay toàn bộ chính sách sản phẩm.

Đừng đặt nhãn “Mới nhất” chỉ vì hàm đọc đã resolve. Một cache hit được phép có thể vẫn chứa phiên bản trước của danh mục nguồn. Đừng đặt nhãn “Đã tải lại từ máy chủ” từ thời gian chạy ngắn hay dài. Với ứng dụng thực, hãy chỉ dùng thông tin bạn quan sát được và cách đo đã xác nhận.

Lưu riêng **thời điểm kiểm tra thành công của ứng dụng** nếu hợp đồng cần, thay vì giả vờ đó là tuổi HTTP chuẩn. Hai loại thời gian có mục đích khác nhau. Khi chưa kiểm tra được, giữ nguyên nhãn hoặc báo chưa thể kiểm tra, không âm thầm đổi dấu thời gian thành hiện tại.

## Lỗi thường gặp và cách sửa

| Cách hiểu sai | Vấn đề trong tình huống của bài | Cách sửa |
| --- | --- | --- |
| `no-cache` nghĩa là không lưu | Không giải thích được body được tái sử dụng sau xác thực | Tách “có lưu” khỏi “có dùng ngay” |
| `reload` và `no-store` hoàn toàn giống nhau | Bỏ mất trạng thái ô sau lượt | So sánh `cacheAction`/`after`, không chỉ `data` |
| Mỗi cache hit kéo dài tuổi tươi | `fresh` bị biến thành tươi mãi | Không đổi `receivedAt` khi chỉ đọc body |
| Tuổi bằng `max-age` vẫn còn tươi | Sai kịch bản `boundary` | Dùng so sánh nhỏ hơn trong fixture |
| Có `ETag` là không cần liên hệ nguồn | Nhầm validator với kết quả xác thực | Xem tag là dữ kiện cho một lần kiểm tra |
| `304` phải chứa JSON danh mục | Đường đọc body không có cơ sở | Phân biệt trao đổi xác thực với kết quả kết hợp |
| `force-cache` luôn dùng được khi mất mạng | Cache miss không có dữ liệu để trả | Kiểm tra cả `miss`, không chỉ stale hit |
| `only-if-cached` sẽ tự đọc mạng nếu thiếu | Vi phạm ý định không liên hệ nguồn | Có nhánh thiếu riêng, không fallback ngầm |
| Đổi cache mode sẽ dọn Cache API | Chạm nhầm lớp lưu dữ liệu | Xác định cơ chế và chủ thể quản lý trước |
| Một ô tiếng Anh là hit cho tiếng Việt | Dựng nhầm biểu diễn | Nêu rõ khóa/biến thể trong hợp đồng |
| Đã mô phỏng 304 là đã thử trình duyệt | Bằng chứng vượt phạm vi | Ghi rõ lớp kiểm thử và để phần chưa chạy là chưa thử |

## Bài thực hành

Không thay địa chỉ nhãn thành dịch vụ thật. Mỗi bài làm từ mã HTML gốc, không cộng dồn sửa đổi từ bài trước.

### Bài 1. Đọc kết quả hiện tại và ô sau lượt

Chạy `stale-changed` lần lượt với `default`, `reload`, `no-store` và `force-cache`. Với mỗi lượt, ghi: phiên bản dữ liệu trả về, `originAttempts`, `wireStatus`, hành động cache và phiên bản trong ô sau lượt. Chỉ nhìn phiên bản trả về có phân biệt được mọi lựa chọn không?

### Bài 2. Chứng minh không trẻ hóa khi chỉ đọc

Với `fresh` + `default`, dự đoán `after.receivedAt`. Gọi lại 5 lần và đối chiếu. Sau đó, trên giấy, xét cùng mục ban đầu ở `now=149` và `now=150`, vẫn nhận lúc 90, `maxAge=60`. Phép so sánh cho kết quả nào? Không đổi mã đồng hồ chung cho các bài khác.

### Bài 3. Thêm một báo cáo chênh lệch nhỏ

Viết hàm `summarize(result)` trả object chỉ có `servedVersion`, `storedVersion`, `contactedSource`, `cacheAction`, `error`. Với lỗi hoặc ô trống, phiên bản tương ứng phải là `null`, không truy cập trường của `null`. Thử với `miss` + `only-if-cached`, `not-storable` + `reload` và `stale-changed` + `no-store`.

### Bài 4. Làm bộ lọc ca kiểm chứng hữu hạn

Viết hàm `casesNeedingSource()` duyệt đúng tập scenario/mode đã công bố và trả danh sách cặp có `originAttempts === 1`. Không thêm cơ chế thử lại, timeout hay kết nối. Kiểm tra không có cặp `only-if-cached`, có `miss` + `force-cache` và có `fresh` + `no-cache`.

### Bài 5. Phản biện bằng chứng

Một báo cáo viết: “Demo chạy khi tắt Wi-Fi, vì vậy HTTP cache hỗ trợ `only-if-cached` trên mọi trình duyệt, luôn trả 504 khi miss và đã xác nhận keyboard/AT.” Chỉ ra tối thiểu bốn kết luận không được phép rút ra từ demo. Viết lại thành một báo cáo đúng hai lớp: điều đã kiểm tra và điều chưa kiểm tra.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Mode | Phiên bản trả về | Lần thử nguồn giả | Mã trao đổi giả | Hành động | Phiên bản ô sau lượt |
| --- | --- | --- | --- | --- | --- |
| `default` | 2 | 1 | 200 | `write` | 2 |
| `reload` | 2 | 1 | 200 | `write` | 2 |
| `no-store` | 2 | 1 | 200 | `none` | 1 |
| `force-cache` | 1 | 0 | `null` | `none` | 1 |

`default` và `reload` có cùng kết quả trong ca nguồn đã đổi này, nhưng không đồng nghĩa mọi đường đi của chúng giống nhau. Ca `stale-same` làm lộ khác biệt xác thực so với đọc đầy đủ.

### Bài 2

Kết quả vẫn là 90 sau mỗi lần chạy độc lập. Với phép tính trên giấy, `149 - 90 = 59 < 60` nên còn tươi; `150 - 90 = 60` không nhỏ hơn 60 nên đã cũ. Không có quy tắc “mỗi lần đọc được thưởng thêm một phút”. Đây là phép tính fixture, không phải toàn bộ cách tính tuổi HTTP.

### Bài 3

Đặt hàm trong cùng `script`, sau các hàm mô hình:

```js
function summarize(result) {
  return {
    servedVersion: result.data === null ? null : result.data.version,
    storedVersion: result.after === null ? null : result.after.data.version,
    contactedSource: result.originAttempts === 1,
    cacheAction: result.cacheAction,
    error: result.error
  };
}
console.log(summarize(simulate("miss", "only-if-cached")));
console.log(summarize(simulate("not-storable", "reload")));
console.log(summarize(simulate("stale-changed", "no-store")));
```

Ba báo cáo lần lượt có cặp phiên bản `(null, null)`, `(1, null)` và `(2, 1)`. `contactedSource` lần lượt là false, true, true. Đừng dùng `data?.version || 0`: số 0 không phải giá trị biểu diễn “không có danh mục” trong hợp đồng bài.

### Bài 4

Hàm chỉ đọc từng kết quả mô phỏng; không dùng từ “đã liên hệ nguồn thật” trong tên giao diện:

```js
function casesNeedingSource() {
  const pairs = [];
  for (const scenarioId of Object.keys(SCENARIOS)) {
    for (const mode of MODES) {
      if (simulate(scenarioId, mode).originAttempts === 1) {
        pairs.push({ scenarioId, mode });
      }
    }
  }
  return pairs;
}
const pairs = casesNeedingSource();
console.assert(pairs.every((pair) => pair.mode !== "only-if-cached"));
console.assert(pairs.some((pair) => pair.scenarioId === "miss" && pair.mode === "force-cache"));
console.assert(pairs.some((pair) => pair.scenarioId === "fresh" && pair.mode === "no-cache"));
```

Với fixture nguyên bản, hàm trả **41 cặp** trong tổng số 60 cặp. Vòng lặp chỉ có 10 × 6 ca, không kéo thêm dữ liệu. Một lần thử nguồn thất bại vẫn được tính là `originAttempts: 1`; nó không có `wireStatus`.

### Bài 5

Demo không gọi mạng nên tắt Wi-Fi không kiểm tra cache HTTP. Nó không đo ma trận hỗ trợ trình duyệt. Tên lỗi mô hình không chứng minh mã HTTP khi miss. Đọc mã có label và status cũng không kiểm chứng bàn phím hay công nghệ hỗ trợ.

Báo cáo đúng có thể viết: “Đã kiểm tra các nhánh quyết định của fixture ngoại tuyến và tính độc lập giữa lượt. Chưa kiểm tra HTTP cache thật, hỗ trợ `only-if-cached` ở các engine, lỗi transport, hiển thị/bàn phím hay công nghệ hỗ trợ.”

</details>

## Câu hỏi tự kiểm tra

1. Đổi `Request.cache` có tự thay chính sách hết hạn của một mục trong Cache API không? Vì sao?
2. `Request.cache: no-cache` và header phản hồi `Cache-Control: no-cache` thuộc về hai phía nào? Tên giống nhau có đủ để coi chúng là cùng một cấu hình không?
3. Một mục còn tươi có chứng minh nguồn chưa đổi dữ liệu không? `ETag` tự nó có cho câu trả lời đó không?
4. Vì sao `wireStatus: 304` đi cùng `effectiveStatus: 200` không là mâu thuẫn trong fixture? Ứng dụng có nên phân tích 304 trần như JSON danh mục không?
5. Trong `fresh` + `no-store`, vì sao `match` là `null` thay vì `false`? Phân biệt “không tra” với “tra nhưng không khớp” giúp đọc báo cáo thế nào?
6. Vì sao dựng được một `Request` với cache mode hợp lệ không chứng minh đã đọc được cache? Nếu cần thay lựa chọn, có nên gán lại `request.cache` không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. **Không.** Cache API là kho do mã ứng dụng quản lý, tách khỏi HTTP cache. Tùy chọn của Request không thay quy trình cập nhật và dọn mục do ứng dụng đặt ra.
2. Một bên là lựa chọn của lần yêu cầu JavaScript, một bên là chỉ thị trong phản hồi của nguồn. Phải đọc đúng vai trò; trong phạm vi cơ bản cả hai liên quan xác thực trước tái sử dụng, nhưng không thể thay cấu hình phía này bằng cách viết tên ở phía kia.
3. **Không.** Độ tươi là điều kiện cho phép tái sử dụng, không phải phép quan sát nội dung đang ở nguồn. Tag là bộ xác thực để đối chiếu trong một trao đổi phù hợp, không tự thực hiện trao đổi đó.
4. Mã 304 thuộc bước xác thực giả, còn kết quả hiệu lực dùng body đã lưu với trạng thái 200. Không đọc 304 trần như JSON mới vì nó không mang body danh mục; fixture cố ý tách hai lớp báo cáo.
5. `no-store` bỏ tra ô để đáp ứng lượt này nên mô hình không có kết luận match. `false` dùng khi đã xét mà không có mục đúng, chẳng hạn biến thể tiếng Anh không khớp tiếng Việt. Phân biệt này tránh bịa một cache miss khi chưa tra.
6. Constructor chỉ kiểm tra và tạo mô tả; nó chưa gửi hay tra cache. `cache` là thuộc tính chỉ đọc: tạo Request mới với lựa chọn cần dùng thay vì coi phép gán là cập nhật cấu hình. Trong bài vẫn không truyền Request tới mạng.

</details>

## Giới hạn kiểm thử và cách mở rộng có trách nhiệm

Bài cho phép kiểm chứng trực tiếp: đầu vào nằm trong tập đóng; chuyển mode tạo kết quả dự đoán được; cache hit không đổi mốc nhận; no-store không sửa ô; cache miss-only không gọi nhánh nguồn; biến thể không bị dùng lẫn; các lượt không rò trạng thái qua fixture.

Nó **không** chứng minh:

- Cách một engine đang lưu, gộp hay loại bỏ phản hồi HTTP thật.
- Header được gửi ra, phản hồi 304 thực hay hành vi của trung gian.
- Cache partition, Service Worker, Cache API, bfcache hay chính sách doanh nghiệp.
- Hành vi khi origin có nhiều chỉ thị, phản hồi lỗi hay chính sách stale bổ sung.
- Trải nghiệm hiển thị, focus, bàn phím và công nghệ hỗ trợ thực.

Nếu một dự án cần kiểm thử native, nhóm phải thiết kế bài kiểm tra riêng trên tài nguyên thử do mình quản lý, với header và các lớp trung gian được ghi nhận. Không chuyển nhãn `example.test` của fixture thành đích ngẫu nhiên. Trong tài liệu hiện tại, những phần chưa chạy phải giữ nhãn **chưa kiểm thử**; không suy ra kết quả từ kiểm thử Node, plain object hay DOM giả.

## Checklist trước khi xuất bản

- [ ] Chỉ ra rõ HTTP cache, Cache API và biến JavaScript là ba lớp khác nhau; demo chỉ sửa bản sao fixture.
- [ ] Biến thể `en` không được báo hit cho yêu cầu `vi`; URL của fixture vẫn là nhãn cố định.
- [ ] Tính đúng biên tuổi 59 và 60 với thời hạn 60, không dùng phép so sánh nhỏ hơn hoặc bằng.
- [ ] Cache hit đơn thuần giữ mốc nhận; không dùng số lần đọc để kéo dài tuổi tươi.
- [ ] `fresh` + `no-cache` có bước xác thực giả, không bị gộp với `fresh` + `default`.
- [ ] So sánh `reload` và `no-store` ở cả dữ liệu trả về lẫn ô sau lượt; no-store không xóa ô sẵn có.
- [ ] Tách mã trao đổi 304 khỏi kết quả hiệu lực và không phân tích body JSON từ một 304 trần.
- [ ] Nhánh không cho lưu vẫn trả dữ liệu lượt hiện tại nhưng không tạo mục mới.
- [ ] `only-if-cached` miss không thử nguồn; Request constructor đi với mode same-origin, không hứa một mã HTTP lỗi cố định.
- [ ] Thử cả fresh/stale/miss và nguồn giả không khả dụng; không thêm fallback ẩn ngoài hợp đồng.
- [ ] Giữ lượt độc lập, đầu vào đóng, không gọi mạng/Cache API hay dùng dữ liệu cá nhân; báo cáo hiển thị bằng text.
- [ ] Ghi riêng điều đã kiểm tra bằng mô hình và phần HTTP cache, engine, bố cục, bàn phím/AT chưa kiểm thử.

## Kết luận

Khi chọn cache mode, hãy trả lời lần lượt: đang nói lớp lưu nào, có đúng biểu diễn không, có thể dùng ngay không, cần xác thực không, và kết quả mới có được lưu không. Kết quả nhìn giống nhau chưa chắc có cùng chi phí hay cùng trạng thái sau lượt.

Thực hành tốt nhất của bài không phải “luôn chọn một mode”. Đó là thói quen làm rõ hợp đồng, quan sát đúng tầng và giữ bằng chứng trong phạm vi đã kiểm chứng.

## Tài liệu tham khảo

- [WHATWG Fetch: cache mode](https://fetch.spec.whatwg.org/#concept-request-cache-mode) và [HTTP-network-or-cache fetch](https://fetch.spec.whatwg.org/#http-network-or-cache-fetch): thuật toán nền và ràng buộc lựa chọn; ưu tiên chuẩn khi tài liệu tóm tắt khác cách diễn đạt.
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): điều kiện lưu, độ tươi, xác thực và khóa cache. Fixture bài này không triển khai đầy đủ RFC.
- [MDN: Request.cache](https://developer.mozilla.org/en-US/docs/Web/API/Request/cache): tham chiếu API dễ tra; không lấy một ví dụ lỗi đơn lẻ làm hợp đồng đa trình duyệt.
- [MDN: HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching) và [Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): vai trò các lớp cache và chính sách phản hồi.
- [MDN: ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag), [304](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/304), [Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary), [Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Age): các dữ kiện cần đọc tách biệt.
- [MDN: Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache): phân biệt API lưu trữ do ứng dụng quản lý với HTTP cache.
- [W3C Service Workers: Understanding Cache Lifetimes](https://w3c.github.io/ServiceWorker/#cache-lifetimes): tra sự tách biệt Cache API với HTTP cache và trách nhiệm cập nhật, quản lý mục của mã ứng dụng; đây là bản thảo đang phát triển, không phải bằng chứng hỗ trợ engine.
