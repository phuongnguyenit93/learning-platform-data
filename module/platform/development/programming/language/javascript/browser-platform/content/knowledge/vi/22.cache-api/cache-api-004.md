# Tra cứu phản hồi với match và quy tắc so khớp yêu cầu

> **Trọng tâm bài học:** Tìm đúng cặp yêu cầu–phản hồi đã lưu, rồi diễn giải kết quả theo đúng tầng trách nhiệm. **Nguyên tắc cốt lõi:** Có một phản hồi khớp không đồng nghĩa nội dung còn mới, HTTP thành công hay giao diện hiện tại còn muốn nhận kết quả đó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Promise đang chờ, phản hồi tìm được, không tìm thấy và lỗi tra cứu.
2. Giải thích vai trò của URL, method và các header do `Vary` chỉ định trong việc chọn mục.
3. Đọc các tùy chọn `ignoreSearch`, `ignoreMethod`, `ignoreVary` như thay đổi hợp đồng so khớp, không như nút sửa lỗi chung.
4. Phân biệt `Cache.match()` với `CacheStorage.match()` và chọn phạm vi tra cứu có chủ đích.
5. Tiêu thụ body của một kết quả mà không làm hỏng lần tra cứu tiếp theo, đồng thời tách lỗi đọc body khỏi cache miss.
6. Xây dựng view có nhãn trung thực, dữ liệu snapshot và cơ chế bỏ kết quả của lượt đã bị thay thế.

## 1. Bài toán: nút “Đọc bản đã có” cần trả lời điều gì?

Giả sử một trang học có một bản bài DOM tiếng Việt và một bản tiếng Anh. Màn hình hiện tại muốn đọc bản tiếng Anh, ấn bản 1. Nếu chương trình chỉ kiểm tra “tên đường dẫn có chữ dom”, nó chưa có đủ căn cứ để chọn bản nào.

Ngay cả khi chọn đúng phản hồi, còn ba câu hỏi khác:

- Phản hồi đó mang trạng thái HTTP gì?
- Body có đọc được và phù hợp với view không?
- Trong lúc chờ, người học đã chuyển sang bài khác chưa?

Trong bài, sản phẩm cần đạt là một **phòng thí nghiệm tra cứu hoàn toàn ngoại tuyến**. Nó chứa sáu mục dữ liệu tổng hợp trong RAM, không dùng kho trình duyệt, không tải URL và không đăng ký Service Worker. Các địa chỉ `.invalid` chỉ là chuỗi cho `URL` và `Request` phân tích. `new Request(...)` hoặc `new Response(...)` ở đây không gửi mạng.

Đầu ra không phải một nhãn xanh chung chung. Giao diện hiển thị mã kết quả, status nếu có, ID của dữ liệu mẫu, phần văn bản nhỏ và dòng nhắc rằng độ mới chưa được kiểm tra. Khi không có mục phù hợp, kết quả là `MISS`; khi cổng tra cứu từ chối, kết quả là `LOOKUP_FAILED`. Hai kết quả này không được thay thế cho nhau.

Tình huống chỉ dùng tài nguyên công khai giả định: tiêu đề bài, bố cục danh sách và một huy hiệu chữ. Không có tài khoản, cookie, định danh theo dõi, nội dung cá nhân hay token. Không thay fixture bằng một trang đang chứa dữ liệu thật để thực hành.

### 1.1. Kiến thức đầu vào

Bạn nên đọc được `async`/`await`, `try`/`catch`, `undefined`, object và mảng; biết `Request` mô tả yêu cầu, `Response` mô tả phản hồi. Nếu chưa quen body stream, chỉ cần giữ quy tắc làm việc của bài: một lần đọc body là một hành động có thể thất bại, không phải phép truy cập field thuần túy.

Bài tập trung vào **đường đọc**. Việc thêm mục bằng `put`, tải rồi thêm bằng `add`/`addAll`, quản lý dung lượng và chiến lược cập nhật là các vấn đề khác. Một hàm `match` tốt không tự quyết định ghi đè, xóa dữ liệu hay chuyển sang mạng khi thiếu kết quả.

## 2. Bản đồ API thật, trước khi viết mô hình

Phần tóm tắt chuẩn sau là nền để đọc demo: `Cache.match` trả Promise cho phản hồi khớp đầu tiên hoặc `undefined`; nó dựa trên cơ chế truy vấn của Cache. Mặc định ba cờ bỏ qua đều `false`; truy vấn `Request` không phải `GET` không có kết quả khi chưa bỏ kiểm method. URL được so mà không xét fragment. `Vary` của phản hồi đã lưu quyết định các field request cần đối chiếu. `CacheStorage.match` có thể tìm qua nhiều cache; `cacheName` là lựa chọn ở cấp đó, không phải lựa chọn của một `Cache`. [Service Workers: Cache và CacheStorage](https://w3c.github.io/ServiceWorker/#cache-interface).

Đừng ghi nhớ bản đồ này bằng cách biến nó thành “URL giống nhau là đủ”. Hãy nhìn ba đối tượng:

| Đối tượng | Vai trò trong một lần tìm |
| --- | --- |
| Request của người gọi | Điều màn hình đang hỏi lúc này |
| Request đã đi cùng mục lưu | Bối cảnh lựa chọn của mục đã có |
| Response đã đi cùng mục lưu | Kết quả ứng viên và metadata như `Vary` |

Trong fixture DOM, hai mục có cùng URL, nhưng request khi lưu mang `Accept-Language` khác nhau và phản hồi có `Vary: Accept-Language`. Ngôn ngữ không được lấy từ văn bản body để đoán sau khi đã chọn nhầm.

### 2.1. Bốn kết cục, không phải hai

Đặt tên biến theo thời điểm:

- `pending`: đã bắt đầu nhưng chưa có kết cục.
- `response === undefined`: tra cứu hoàn tất mà không chọn được mục.
- Có `response`: tra cứu có ứng viên; còn phải phân loại status và đọc body.
- Promise reject hoặc code chuẩn bị input ném lỗi: có lỗi, không phải một sự vắng mặt bình thường.

Một HTTP 404 có thể là **một phản hồi đã tìm được**. Nó không biến thành miss chỉ vì `response.ok` là `false`. Ngược lại, không có response thì không thể đọc `.status` để suy ra 404. `undefined` không phải một gói HTTP.

Trong adapter của bài, mã `HIT_HTTP_ERROR` giữ lại bằng chứng “đã tìm thấy” nhưng không trình bày nó như nội dung HTTP thành công. Mã này là chính sách đặt tên của ứng dụng mẫu, không phải enum do Cache API cung cấp.

### 2.2. Phạm vi cụ thể trước, tiện lợi sau

Một biến `cache` đã đại diện cho một kho cụ thể thì `cache.match(query)` chỉ hỏi trong phạm vi đó. Nếu một ứng dụng có cache phiên bản cũ và mới, gọi phương thức ở cấp `CacheStorage` mà không chọn tên có thể làm người đọc mã không biết câu trả lời đến từ đâu.

Điều nên quyết định trong thiết kế là: “Tính năng này được phép đọc tập dữ liệu nào?”. Không nên quyết định ngược: “Tìm ở mọi nơi trước, có gì hiện nấy”. Demo chỉ có một tập RAM tên `lesson-read-demo`; tên này là metadata để giải thích phạm vi, không được truyền như một cờ `cacheName` cho mock `Cache`.

Với nền tảng thật, access vào kho còn chịu môi trường, origin và chính sách lưu trữ. Demo không khẳng định đã kiểm thử bất kỳ điều nào trong số đó. Nó cũng không dùng `open()` để tạo kho chỉ nhằm hỏi một câu đọc.

## 3. Đọc quy tắc so khớp qua những câu hỏi nhỏ

### 3.1. URL là định danh đã phân tích, không phải substring

Dùng bộ phân tích URL để tạo biểu diễn nhất quán. Trong fixture, host viết hoa và cổng HTTPS mặc định được chuẩn hóa; chữ hoa trong path không tự biến thành chữ thường. `/list` không khớp `/List` chỉ vì người đọc thấy chúng gần giống nhau.

Fragment như `#part-2` mô tả vị trí trong một tài liệu, không là phần phân biệt của phép so khớp Cache trong bản đồ chuẩn trên. Query thì khác: `?edition=1` và `?edition=2` được bài coi là hai ấn bản khác nhau. Bỏ query không phải một thao tác “dọn URL” vô hại.

`URLSearchParams` có thể giúp thao tác query trong code ứng dụng, nhưng việc tự sắp xếp, bỏ hoặc đổi tham số phải có hợp đồng dữ liệu. Mô hình này không tự sắp xếp query. Nó so chuỗi URL đã được `URL` phân tích và đã bỏ fragment, với một nhánh tùy chọn có chủ đích để bỏ search.

Ví dụ về chuẩn hóa cơ bản, chỉ thao tác chuỗi:

```js
const a = new URL("https://CACHE-LAB.invalid:443/list?view=wide&sort=title#top");
const b = new URL("https://cache-lab.invalid/list?view=wide&sort=title#bottom");
a.hash = "";
b.hash = "";
console.assert(a.href === b.href);
```

Không có thao tác tải trang trong khối trên. Việc `URL` chấp nhận một chuỗi không có nghĩa bạn có quyền đọc dữ liệu ở địa chỉ đó; trong bài không có cổng nào thực hiện việc đọc như vậy. [URL Standard: URL equivalence](https://url.spec.whatwg.org/#concept-url-equals).

### 3.2. Method không phải nhãn trang trí

Một query `HEAD` không được demo tự chuyển thành `GET`. Nó đi qua nhánh miss của mock khi dùng mặc định. Đây là phép kiểm soát đầu vào tra cứu; nó không gửi một yêu cầu HEAD thật.

`ignoreMethod` đổi phép kiểm method khi tìm, không biến một thao tác ghi thành thao tác đọc và không tạo một response có ngữ nghĩa mới. Không bật nó chỉ vì URL hiện ra giống nhau. UI của bài không cho bật cờ này; phần core chỉ giữ tham số để người học hiểu hình dạng hợp đồng và kiểm tra kiểu.

### 3.3. Header không phải tất cả đều thành khóa

Không có `Vary` thì mock không lấy mọi header query làm khóa riêng. Ví dụ `Accept: text/plain` thêm vào query danh sách không làm nó mất khớp vì phản hồi danh sách không khai báo biến thể.

Có `Vary: Accept-Language` thì mô hình đọc field tương ứng trên request đã lưu và query. Thiếu field không tự động mang nghĩa `vi`. Bài không mô phỏng thuật toán chọn ngôn ngữ của máy chủ, không phân tích trọng số `q=`, và không tự coi mọi cách viết ngôn ngữ là tương đương. Fixture chỉ dùng các giá trị ngắn `vi` và `en`.

`Vary` thuộc metadata phản hồi, còn giá trị để đối chiếu nằm ở hai request. Đây là lý do một Map chỉ có `pathname → text` chưa đủ mô tả trường hợp có biến thể. Bài sau có thể đi sâu vào thiết kế biến thể; ở đây yêu cầu là không làm mất chiều dữ liệu đang có. [HTTP Semantics: Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5).

### 3.4. Các cờ bỏ qua là thay đổi câu hỏi

| Tùy chọn | Điều nó thay đổi | Quyết định của bài mẫu |
| --- | --- | --- |
| `ignoreSearch` | Có xét phần query khi tìm không | UI luôn giữ `false`; chỉ thử `true` với huy hiệu có query trang trí được khai báo tương đương |
| `ignoreMethod` | Có giữ phép kiểm method mặc định không | UI không thay đổi method để làm một miss thành hit |
| `ignoreVary` | Có giữ đối chiếu các field biến thể không | UI giữ `false`; không dùng để chữa việc thiếu ngôn ngữ |

Ở bài thực hành, nếu cần hợp nhất hai URL, trước hết phải viết được lý do chúng đại diện cho cùng một nội dung trong phạm vi công khai đã chọn. Không mở rộng nguyên tắc đó sang nội dung cá nhân, đăng nhập hay dữ liệu có phân quyền. Bài không chứa ví dụ tấn công hoặc kỹ thuật thay đổi chính sách bảo vệ.

Core kiểm kiểu cờ **nghiêm hơn Web IDL**: chỉ nhận boolean cho ba tên đã biết và từ chối field lạ. Đây là validation của lab, không phải bản sao quy tắc chuyển đổi dictionary của browser. Nhờ vậy `"false"` không vô tình được hiểu như giá trị truthy trong code riêng. Không dùng bộ kiểm này để kết luận API native sẽ ném cùng lỗi. [Web IDL: Dictionaries](https://webidl.spec.whatwg.org/#idl-dictionaries).

## 4. Hợp đồng của sản phẩm mẫu

### 4.1. Dữ kiện cố định

Tập RAM có sáu mục, theo thứ tự công bố:

| ID | Đường dẫn và query | Request lúc lưu | Status | Body ngắn |
| --- | --- | --- | --- | --- |
| `dom-vi` | `/lessons/dom?edition=1` | `Accept-Language: vi` | 200 | Bài DOM mẫu tiếng Việt |
| `dom-en` | `/lessons/dom?edition=1` | `Accept-Language: en` | 200 | Sample DOM lesson |
| `list-compact` | `/list?view=compact&sort=title` | Không header biến thể | 200 | Danh sách gọn |
| `list-wide` | `/list?view=wide&sort=title` | Không header biến thể | 200 | Danh sách rộng |
| `notice` | `/notice` | Không header biến thể | 404 | Chưa có bài mẫu |
| `badge` | `/badge?decor=dot` | Không header biến thể | 200 | Cache lab |

Hai phản hồi DOM có `Vary: Accept-Language`. Huy hiệu có metadata tự đặt `X-Lab-Age: old`; metadata này cố ý không được matcher dùng như hạn sử dụng. Trong hợp đồng riêng của huy hiệu công khai, `decor=dot` và `decor=line` không đổi body. Không có giả định tương đương tương tự cho `view` hoặc `edition`.

Không có mục `Vary: *` trong tập đã lưu. Lab không triển khai đường ghi và không giả vờ đã lưu được mọi loại phản hồi mà native `put()` có thể từ chối. Hàm quyết định vẫn bảo thủ khi gặp `*`, nhưng test đó chỉ là kiểm hàm logic với DTO tổng hợp, không là quy trình ghi Cache thật.

### 4.2. Bất biến cần bảo vệ

1. Không đọc kho native hoặc gọi mạng trên bất kỳ đường chạy nào.
2. Mỗi lần match có input snapshot trước khi chờ.
3. Kết quả miss là `undefined` ở cổng cache; adapter không đổi nó thành phản hồi HTTP.
4. Mỗi lần hit tạo một `Response` mới từ dữ liệu RAM; đọc body lần này không tiêu thụ bản mẫu của lần sau.
5. UI chỉ nhận kết quả của generation hiện tại.
6. Không có nhánh đọc nào tự ghi, xóa hay cập nhật freshness.

Giới hạn mọi chuỗi của catalog nằm sẵn trong mã; query UI được chọn từ danh sách cố định. Core từ chối URL dài hơn 240 code unit và header quá 80 code unit. Những con số này là rào của fixture, không phải giới hạn Cache API hoặc HTTP.

```mermaid
flowchart TD
  A[Chọn một ca cố định] --> B[Chụp Request query]
  B --> C{Input hợp lệ trong lab?}
  C -->|Không| D[BAD_INPUT]
  C -->|Có| E[Tra trong tập RAM đã chọn]
  E --> F{Cổng tra cứu lỗi?}
  F -->|Có| G[LOOKUP_FAILED]
  F -->|Không| H{Có phản hồi?}
  H -->|Không| I[MISS]
  H -->|Có| J[Phân loại status và đọc body]
  J --> K{Đọc và kiểm body thành công?}
  K -->|Không| L[BODY_FAILED hoặc BAD_RESPONSE]
  K -->|Có| M[HIT hoặc HIT_HTTP_ERROR]
  D --> N{Generation còn hiện tại?}
  G --> N
  I --> N
  L --> N
  M --> N
  N -->|Có| O[Cập nhật view bằng snapshot]
  N -->|Không| P[Bỏ kết quả cũ]
```

### 4.3. Mã kết quả là hợp đồng ứng dụng

| Mã | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| `HIT` | Tìm được response, HTTP `ok`, body phù hợp giới hạn của lab | Nội dung mới nhất, còn tồn tại sau reload, browser đã được kiểm thử |
| `HIT_HTTP_ERROR` | Tìm được response có status không `ok` | Không có dữ liệu trong cache, hay máy chủ vừa trả lỗi lúc này |
| `MISS` | Không có mục được chọn trong tập và query hiện tại | Hệ thống mất mạng, mọi cache khác đều không có |
| `LOOKUP_FAILED` | Cổng tra cứu không hoàn tất bình thường | Tập RAM trống hoặc URL chắc chắn không có |
| `BODY_FAILED` | Có response nhưng đọc body thất bại | Không tìm thấy response |
| `BAD_INPUT` | Không dựng được query theo hợp đồng lab | Native Cache API nhất thiết có cùng validation |
| `BAD_RESPONSE` | Cổng trả dữ liệu không phù hợp hợp đồng view | Cần xóa cache hoặc thử rộng hơn |

## 5. Ví dụ hoàn chỉnh: phòng thí nghiệm chỉ đọc trong RAM

Lưu **nguyên khối** HTML sau thành một trang thử riêng. Không có file phụ, tài nguyên ngoài, service worker, tải mạng hay đọc dữ liệu đang lưu trên trang khác. Trang chỉ tạo `Request`, `Headers` và `Response` với dữ liệu nhỏ do chính nó dựng.

Chọn **Đúng bản tiếng Việt**, bấm **Tra cứu**. Sau đó thử **HEAD không đổi method** và **Có phản hồi HTTP 404** để đối chiếu `MISS` với `HIT_HTTP_ERROR`. Với ca **Giữ kết quả để giao muộn**, bấm Tra cứu, đổi sang tiếng Anh và bấm Tra cứu lần nữa; cuối cùng bấm **Giao kết quả đang giữ**. Kết quả tiếng Anh phải được giữ nguyên.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tra cứu Cache bằng mô hình RAM</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; max-width: 62rem;
    margin: 2rem auto; padding: 0 1rem; color: #163047; }
  h1 { line-height: 1.2; }
  label { display: block; margin: 1rem 0 .3rem; }
  select, button { font: inherit; padding: .5rem; margin: .2rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #7a2f96; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #edf3f8;
    padding: 1rem; border: 1px solid #b7c8d7; }
  .note { border-left: .3rem solid #466c8b; padding: .6rem 1rem; }
</style>
<h1>Tra cứu phản hồi: phòng thí nghiệm RAM</h1>
<p class="note">Chỉ dữ liệu tổng hợp. Không đọc CacheStorage, không gọi mạng.
  HIT không chứng minh độ mới. Kết quả cũ không được ghi đè view mới.</p>
<label for="case">Ca mô phỏng</label>
<select id="case"></select>
<div>
  <button id="read" type="button">Tra cứu</button>
  <button id="release" type="button" disabled>Giao kết quả đang giữ</button>
  <button id="reset" type="button">Đặt lại view</button>
  <button id="test" type="button">Chạy bộ kiểm thử</button>
</div>
<p id="status" role="status" aria-live="polite">Chưa tra cứu.</p>
<pre id="view">Chưa có kết quả.</pre>
<pre id="tests">Chưa chạy kiểm thử.</pre>
<script>
(() => {
  "use strict";
  const g = globalThis;
  const supported = ["URL", "Request", "Response", "Headers"]
    .every(name => typeof g[name] === "function");
  const BASE = "https://cache-lab.invalid/";
  const optionNames = ["ignoreSearch", "ignoreMethod", "ignoreVary"];
  const frozen = value => Object.freeze(value);
  function optionsOf(value = {}) {
    if (!value || Object.getPrototypeOf(value) !== Object.prototype) {
      throw new TypeError("BAD_OPTIONS_LAB");
    }
    for (const key of Object.keys(value)) {
      if (!optionNames.includes(key) || typeof value[key] !== "boolean") {
        throw new TypeError("BAD_OPTIONS_LAB");
      }
    }
    return frozen(Object.fromEntries(optionNames.map(key =>
      [key, value[key] ?? false])));
  }
  function requestOf(input) {
    let request;
    if (input instanceof Request) request = new Request(input);
    else if (typeof input === "string" && input.length <= 240) {
      request = new Request(new URL(input, BASE));
    } else throw new TypeError("BAD_QUERY_LAB");
    const url = new URL(request.url);
    if (request.url.length > 240 || url.origin !== new URL(BASE).origin ||
        url.username || url.password || !["GET", "HEAD"].includes(request.method)) {
      throw new TypeError("OUTSIDE_FIXTURE_LAB");
    }
    for (const [key, value] of request.headers) {
      if (key.length > 80 || value.length > 80) throw new TypeError("HEADER_LIMIT_LAB");
    }
    return request;
  }
  function urlKey(url, ignoreSearch) {
    const copy = new URL(url);
    copy.hash = "";
    if (ignoreSearch) copy.search = "";
    return copy.href;
  }
  function seed() {
    const item = (id, path, language, body, status = 200, extra = {}) => ({
      id, url: new URL(path, BASE).href,
      requestHeaders: language ? { "accept-language": language } : {},
      responseHeaders: { "content-type": "text/plain;charset=utf-8",
        "x-lab-id": id, ...(language ? { vary: "Accept-Language" } : {}), ...extra },
      body, status
    });
    return [
      item("dom-vi", "lessons/dom?edition=1", "vi", "Bài DOM mẫu tiếng Việt"),
      item("dom-en", "lessons/dom?edition=1", "en", "Sample DOM lesson"),
      item("list-compact", "list?view=compact&sort=title", "", "Danh sách gọn"),
      item("list-wide", "list?view=wide&sort=title", "", "Danh sách rộng"),
      item("notice", "notice", "", "Chưa có bài mẫu", 404),
      item("badge", "badge?decor=dot", "", "Cache lab", 200, { "x-lab-age": "old" })
    ];
  }
  function decision(row, query, flags) {
    if (!flags.ignoreMethod && query.method !== "GET") return "METHOD";
    if (urlKey(row.url, flags.ignoreSearch) !== urlKey(query.url, flags.ignoreSearch)) {
      return "URL";
    }
    if (!flags.ignoreVary) {
      const vary = new Headers(row.responseHeaders).get("vary");
      if (vary !== null) {
        const stored = new Headers(row.requestHeaders);
        for (const field of vary.split(",").map(value => value.trim().toLowerCase())) {
          if (field === "*" || !field || stored.get(field) !== query.headers.get(field)) {
            return "VARY";
          }
        }
      }
    }
    return "MATCH";
  }
  function createCache({ failLookup = false, failBody = false,
    beforeMatch = async () => {} } = {}) {
    const rows = seed();
    const explain = (input, options = {}) => {
      const query = requestOf(input);
      const flags = optionsOf(options);
      return rows.map(row => ({ id: row.id, reason: decision(row, query, flags) }));
    };
    return frozen({
      name: "lesson-read-demo",
      explain,
      async match(input, options = {}) {
        const query = requestOf(input);
        const flags = optionsOf(options);
        await beforeMatch();
        if (failLookup) throw new Error("LOOKUP_FAILURE_FIXTURE");
        const row = rows.find(entry => decision(entry, query, flags) === "MATCH");
        if (!row) return undefined;
        if (failBody) {
          return frozen({ status: row.status, ok: row.status >= 200 && row.status < 300,
            headers: new Headers(row.responseHeaders),
            async text() { throw new Error("BODY_FAILURE_FIXTURE"); } });
        }
        return new Response(row.body, { status: row.status, headers: row.responseHeaders });
      }
    });
  }
  const result = (code, fields = {}) => frozen({ code, id: null, status: null,
    text: null, freshness: "NOT_CHECKED", ...fields });
  async function lookup(cache, input) {
    let query;
    try { query = requestOf(input); }
    catch { return result("BAD_INPUT"); }
    let response;
    try { response = await cache.match(query); }
    catch { return result("LOOKUP_FAILED"); }
    if (response === undefined) return result("MISS");
    if (!response || typeof response.text !== "function" ||
        typeof response.ok !== "boolean" || !Number.isInteger(response.status) ||
        !response.headers || typeof response.headers.get !== "function") {
      return result("BAD_RESPONSE");
    }
    const id = response.headers.get("x-lab-id");
    if (!seed().some(row => row.id === id)) return result("BAD_RESPONSE");
    let text;
    try { text = await response.text(); }
    catch { return result("BODY_FAILED", { id, status: response.status }); }
    if (typeof text !== "string" || text.length > 128) return result("BAD_RESPONSE");
    return result(response.ok ? "HIT" : "HIT_HTTP_ERROR",
      { id, status: response.status, text });
  }
  function gate() {
    let release;
    const promise = new Promise(resolve => { release = resolve; });
    let opened = false;
    return frozen({ promise, open() {
      if (opened) return false;
      opened = true; release(); return true;
    } });
  }
  function controller(render) {
    let epoch = 0;
    let disposed = false;
    let state = frozen({ phase: "idle", result: null });
    let renderErrors = 0;
    const publish = next => {
      state = frozen(next);
      try { render(state); } catch { renderErrors += 1; }
    };
    return frozen({
      snapshot: () => frozen({ ...state, renderErrors }),
      async run(task) {
        if (disposed) return frozen({ applied: false, result: null });
        const mine = ++epoch;
        publish({ phase: "pending", result: null });
        let value;
        try { value = await task(); }
        catch { value = result("TASK_FAILED_LAB"); }
        if (disposed || mine !== epoch) return frozen({ applied: false, result: value });
        publish({ phase: "done", result: value });
        return frozen({ applied: true, result: value });
      },
      reset() {
        if (disposed) return;
        epoch += 1;
        publish({ phase: "idle", result: null });
      },
      dispose() {
        epoch += 1; disposed = true;
        state = frozen({ phase: "disposed", result: null });
      }
    });
  }
  function q(path, language, method = "GET") {
    return new Request(new URL(path, BASE), {
      method, headers: language ? { "Accept-Language": language } : {}
    });
  }
  const cases = frozen([
    ["vi", "Đúng bản tiếng Việt"], ["en", "Đúng bản tiếng Anh"],
    ["fragment", "Fragment khác, tài liệu không đổi"],
    ["edition", "Ấn bản 2 chưa có"], ["order", "Đổi thứ tự query"],
    ["head", "HEAD không đổi method"], ["header", "Header không nằm trong Vary"],
    ["language", "Thiếu header ngôn ngữ"], ["http", "Có phản hồi HTTP 404"],
    ["lookup-error", "Lỗi cổng tra cứu"], ["body-error", "Lỗi khi đọc body"],
    ["bad", "URL fixture không hợp lệ"], ["held", "Giữ kết quả để giao muộn"]
  ].map(pair => frozen(pair)));
  function fixture(name, wait = async () => {}) {
    const map = {
      vi: () => q("lessons/dom?edition=1", "vi"),
      en: () => q("lessons/dom?edition=1", "en"),
      fragment: () => q("lessons/dom?edition=1#part-2", "vi"),
      edition: () => q("lessons/dom?edition=2", "vi"),
      order: () => q("list?sort=title&view=wide"),
      head: () => q("list?view=wide&sort=title", "", "HEAD"),
      header: () => new Request(new URL("list?view=wide&sort=title", BASE),
        { headers: { Accept: "text/plain" } }),
      language: () => q("lessons/dom?edition=1"),
      http: () => q("notice"),
      "lookup-error": () => q("badge?decor=dot"),
      "body-error": () => q("badge?decor=dot"),
      bad: () => "https://[",
      held: () => q("lessons/dom?edition=1", "vi")
    };
    if (!Object.hasOwn(map, name)) throw new TypeError("BAD_CASE_LAB");
    const cache = createCache({ failLookup: name === "lookup-error",
      failBody: name === "body-error", beforeMatch: name === "held" ? wait : async () => {} });
    const query = map[name]();
    return () => lookup(cache, query);
  }
  async function runTests() {
    if (!supported) throw new Error("MISSING_API_LAB");
    let count = 0;
    const eq = (actual, expected, label) => {
      count += 1;
      if (actual !== expected) throw new Error(label + ": " + actual + " !== " + expected);
    };
    const rejects = async (work, label) => {
      let failed = false;
      try { await work(); } catch { failed = true; }
      eq(failed, true, label);
    };
    const expected = {
      vi: ["HIT", "dom-vi"], en: ["HIT", "dom-en"],
      fragment: ["HIT", "dom-vi"], edition: ["MISS", null],
      order: ["MISS", null], head: ["MISS", null], header: ["HIT", "list-wide"],
      language: ["MISS", null], http: ["HIT_HTTP_ERROR", "notice"],
      "lookup-error": ["LOOKUP_FAILED", null], "body-error": ["BODY_FAILED", "badge"],
      bad: ["BAD_INPUT", null]
    };
    for (const [name, [code, id]] of Object.entries(expected)) {
      const value = await fixture(name)();
      eq(value.code, code, name + " code");
      eq(value.id, id, name + " id");
      eq(value.freshness, "NOT_CHECKED", name + " freshness");
    }
    const cache = createCache();
    const input = q("lessons/dom?edition=1", "vi");
    const first = await cache.match(input);
    eq(first.bodyUsed, false, "body initially unread");
    eq(await first.text(), "Bài DOM mẫu tiếng Việt", "first body");
    eq(first.bodyUsed, true, "body consumed");
    await rejects(() => first.text(), "same response cannot read twice");
    const second = await cache.match(input);
    eq(second === first, false, "independent result object");
    eq(await second.text(), "Bài DOM mẫu tiếng Việt", "new lookup body");
    const notice = await fixture("http")();
    eq(notice.status, 404, "hit status retained");
    eq(notice.text, "Chưa có bài mẫu", "hit body retained");
    const badge = q("badge?decor=line");
    eq(await cache.match(badge), undefined, "cosmetic query still differs by default");
    eq((await cache.match(badge, { ignoreSearch: true })).headers.get("x-lab-id"),
      "badge", "declared equivalent public badge only");
    await rejects(() => cache.match(input, { ignoreSearch: "false" }), "strict lab type");
    await rejects(() => cache.match(input, { cacheName: "other" }), "wrong level in lab");
    const trace = cache.explain(q("lessons/dom?edition=1", "en"));
    eq(trace[0].reason, "VARY", "first variant rejected");
    eq(trace[1].reason, "MATCH", "second variant selected");
    trace[1].id = "changed";
    eq((await cache.match(q("lessons/dom?edition=1", "en"))).headers.get("x-lab-id"),
      "dom-en", "trace copy does not change catalog");
    const paused = gate();
    const snapCache = createCache({ beforeMatch: () => paused.promise });
    const mutable = q("lessons/dom?edition=1", "vi");
    const waiting = snapCache.match(mutable);
    mutable.headers.set("Accept-Language", "en");
    paused.open();
    eq((await waiting).headers.get("x-lab-id"), "dom-vi", "query snapshot before wait");
    let paints = 0;
    const view = controller(() => { paints += 1; });
    const oldGate = gate();
    const old = view.run(fixture("held", () => oldGate.promise));
    eq(view.snapshot().phase, "pending", "old pending");
    const fresh = await view.run(fixture("en"));
    eq(fresh.applied, true, "new applied");
    eq(view.snapshot().result.id, "dom-en", "new view");
    oldGate.open();
    eq((await old).applied, false, "old dropped");
    eq(view.snapshot().result.id, "dom-en", "old cannot overwrite");
    const resetGate = gate();
    const resetWork = view.run(fixture("held", () => resetGate.promise));
    view.reset(); resetGate.open();
    eq((await resetWork).applied, false, "reset invalidates old");
    eq(view.snapshot().phase, "idle", "idle survives late result");
    const disposeGate = gate();
    const disposeWork = view.run(fixture("held", () => disposeGate.promise));
    view.dispose(); disposeGate.open();
    eq((await disposeWork).applied, false, "dispose invalidates old");
    eq(view.snapshot().phase, "disposed", "disposed state");
    eq((await view.run(fixture("vi"))).applied, false, "no new work after dispose");
    eq(paints > 0, true, "render exercised");
    return frozen({ assertions: count, result: "PASS", nativeCacheTests: false });
  }
  function mount(doc) {
    const get = id => doc.getElementById(id);
    const choose = get("case"), read = get("read"), release = get("release");
    const reset = get("reset"), test = get("test"), status = get("status");
    const output = get("view"), tests = get("tests");
    if (!supported) {
      status.textContent = "Thiếu URL/Request/Response/Headers; lab chưa chạy.";
      for (const button of [read, release, reset, test]) button.disabled = true;
      return frozen({ dispose() {} });
    }
    for (const [id, title] of cases) {
      const option = doc.createElement("option");
      option.value = id; option.textContent = title; choose.append(option);
    }
    let held = null;
    let alive = true;
    let testing = false;
    const view = controller(state => {
      status.textContent = state.phase === "pending" ? "Đang chờ kết quả mô phỏng." :
        state.phase === "done" ? state.result.code + " · độ mới chưa kiểm tra" : "Chưa tra cứu.";
      output.textContent = JSON.stringify(state, null, 2);
    });
    const syncRelease = () => { release.disabled = held === null; };
    async function runCase(name) {
      if (!alive) return null;
      if (name === "held" && held !== null) {
        status.textContent = "Đã có một kết quả đang giữ; hãy giao nó trước.";
        return null;
      }
      let ownGate = null;
      if (name === "held") { ownGate = gate(); held = ownGate; syncRelease(); }
      try {
        return await view.run(fixture(name, () => ownGate.promise));
      } finally {
        if (ownGate && held === ownGate) { held = null; if (alive) syncRelease(); }
      }
    }
    const onRead = () => { void runCase(choose.value); };
    const onRelease = () => {
      const old = held; held = null; syncRelease(); if (old) old.open();
    };
    const onReset = () => view.reset();
    const onTest = async () => {
      if (testing || !alive) return;
      testing = true; test.disabled = true;
      try {
        const value = await runTests();
        if (alive) tests.textContent = JSON.stringify(value, null, 2);
      } catch (error) {
        if (alive) tests.textContent = "FAIL: " + error.message;
      } finally {
        testing = false; if (alive) test.disabled = false;
      }
    };
    read.addEventListener("click", onRead);
    release.addEventListener("click", onRelease);
    reset.addEventListener("click", onReset);
    test.addEventListener("click", onTest);
    return frozen({ runCase, snapshot: view.snapshot, dispose() {
      if (!alive) return;
      alive = false; view.dispose();
      read.removeEventListener("click", onRead);
      release.removeEventListener("click", onRelease);
      reset.removeEventListener("click", onReset);
      test.removeEventListener("click", onTest);
      if (held) held.open(); held = null;
      for (const button of [read, release, reset, test]) button.disabled = true;
    } });
  }
  g.matchLab = frozen({ supported, BASE, requestOf, optionsOf, urlKey, seed,
    decision, createCache, lookup, result, gate, controller, q, cases, fixture, runTests, mount });
})();
</script>
<script>
  globalThis.matchLabPage = matchLab.mount(document);
</script>
</html>
```

### 5.1. Ba quyết định thiết kế của case

**Một tập dữ liệu rõ ràng, không dò tất cả kho.** Cổng `createCache` nhận đúng sáu mục tổng hợp. Nhờ đó khi câu hỏi trả miss, người học nói được miss ở phạm vi nào. Điều bị đánh đổi là lab không thay thế một ứng dụng có nhiều cache, nhiều cửa sổ và dữ liệu cạnh tranh.

**Tách matcher, adapter và controller.** `decision` chỉ giải thích ứng viên; `lookup` phân loại phản hồi và đọc body; `controller` quyết định kết quả còn quyền vào view không. Một lỗi ở tầng render không được sửa thành lỗi cache. Số `renderErrors` cho biết view đã gặp vấn đề, trong khi kết quả dữ liệu vẫn được giữ để kiểm tra.

**Mọi lần chờ có snapshot và quyền công bố riêng.** `requestOf` dựng bản query trước `await`, rồi `controller.run` gán generation. Ca giữ kết quả làm lộ hai loại thời gian khác nhau: input nào được dùng khi tìm, và kết quả nào còn được đưa lên màn hình. Không cần mạng hay timer để quan sát sự khác nhau này.

Đầu-cuối của case thành công là chọn ngôn ngữ → chụp query → chọn đúng biến thể → nhận `Response` → đọc text → công bố `HIT` cùng `NOT_CHECKED`. Nhánh lỗi vẫn kết thúc bằng một snapshot có mã, không để màn hình treo chỉ vì muốn tránh mọi nhãn đỏ.

### 5.2. Những điểm lab chủ động không mô phỏng

- Không triển khai `CacheStorage`, `put`, `add`, `addAll`, quota, eviction hay persistence.
- Không triển khai đầy đủ Web IDL conversion; `requestOf` chỉ nhận string hoặc `Request` thuộc realm đang chạy và giới hạn origin/method của fixture. String tương đối dùng base `.invalid` cố định của lab, không dùng URL tài liệu hiện tại của browser.
- Không mô phỏng mọi tổ hợp header, giá trị `Vary`, opaque response, redirect, CORS hoặc chính sách quyền riêng tư.
- Không mô phỏng task scheduling, copy và header guard nội bộ của Cache native. `Response` được tạo bằng constructor nên không dùng kết quả sửa header của nó làm bằng chứng cho response native.
- Không chứng minh rằng một response đọc được trong Node sẽ có cùng nguồn gốc, loại response hay vòng đời như một response từ Cache ở browser.
- Không làm chính sách freshness. Trường `freshness` là lời nhắc về điều chưa được kiểm tra, không phải dữ liệu đo tuổi.

## 6. Đọc sâu các ranh giới dễ bị nhập làm một

### 6.1. `await` giải quyết thời điểm, không giải quyết ý nghĩa

Sau `await cache.match(query)`, code mới có kết quả của câu hỏi tìm. Nó chưa có text. Sau `await response.text()`, code mới có chuỗi. Chuỗi đó vẫn cần được so với hợp đồng view nếu ứng dụng đòi schema hay độ dài.

Trong demo, text đã được giới hạn từ catalog, nhưng adapter vẫn kiểm độ dài 128 code unit để nêu rõ ranh giới. Đây không phải hướng dẫn tải body bất kỳ rồi cắt ngắn để giả vờ an toàn về bộ nhớ. Bài chỉ dùng body nhỏ, do mình tạo sẵn, không dùng với nguồn lớn hoặc chưa tin cậy.

`lookup` trả kết quả chứa giá trị nguyên thủy và được freeze. View không nhận `Response` để hai nơi cùng tiêu thụ. Nếu màn hình cần cả log body lẫn render body, nên đọc một lần rồi chia sẻ dữ liệu đã đọc theo chính sách của tính năng. Không gọi `response.text()` hai lần để phục vụ hai consumer.

### 6.2. Body của response này và dữ liệu cho lần match sau

Lần gọi đầu trả một object `Response`. `text()` tiêu thụ body của chính object đó. Lần gọi sau vào mock dựng một `Response` mới từ chuỗi template trong RAM. Hai việc không mâu thuẫn: body của object đầu đã đọc, còn catalog không bị xóa hay bị đánh dấu dùng hết.

Để quan sát bằng dữ liệu nhỏ của bài:

```js
async function readTwiceByLookup() {
  const cache = matchLab.createCache();
  const request = matchLab.q("lessons/dom?edition=1", "vi");
  const first = await cache.match(request);
  const firstText = await first.text();
  const second = await cache.match(request);
  const secondText = await second.text();
  return { sameObject: first === second, sameText: firstText === secondText };
}
```

Kết quả mong đợi của hàm là `{ sameObject: false, sameText: true }`. Hàm chỉ chạy với mock. Phần `runTests` còn kiểm rằng đọc hai lần **cùng object** sẽ thất bại. Với Fetch, `bodyUsed`, việc body đã bị sử dụng và `clone()` là các khái niệm cần đọc theo trạng thái stream, không theo việc object còn nằm trong biến. [Fetch: Body mixin và Response](https://fetch.spec.whatwg.org/#body-mixin).

Không có nhu cầu clone trong UI vì adapter sở hữu body và chỉ đọc một lần. Nếu ở một thiết kế khác thật sự cần clone, phải quyết định trước khi body không còn dùng được và phải tính chi phí các nhánh. Bài không dùng clone cho dữ liệu lớn, không đo bộ nhớ và không suy ra hiệu năng từ fixture nhỏ.

### 6.3. Vì sao query đã chụp mà còn cần generation?

Snapshot input bảo vệ câu hỏi khỏi bị sửa sau khi một lượt đã bắt đầu. Generation bảo vệ người nhận kết quả khỏi lượt cũ. Một lượt có thể dùng đúng snapshot mà vẫn không còn phù hợp để hiện lên.

Trong ca giữ kết quả, A chụp query tiếng Việt. B chụp query tiếng Anh và hoàn tất trước. Khi A được giao, nội dung A vẫn đúng với câu hỏi A; cái sai sẽ là đặt nó lên view đang thuộc B. Vì thế `applied: false` không phải “match sai” và cũng không cần xóa catalog.

`reset()` làm tăng generation, bỏ kết quả đang hiện và trở về idle. Nó **không hủy** Promise đã phát. Nút giao kết quả cũ vẫn có thể hoàn tất công việc đang giữ, nhưng controller không công bố nó. `dispose()` còn gỡ listener của giao diện và mở cổng đang giữ để lời gọi có đường kết thúc. Đây là cleanup của fixture, không phải thao tác hủy Cache API.

### 6.4. Không tự fallback khi chưa biết lỗi gì

Một ví dụ nhỏ thường viết “không có kết quả thì thử mạng”. Khi đọc bài này, hãy tách phần thử nguồn khác thành một chính sách độc lập. Demo không có nguồn mạng và không thể kết luận thiết bị online/offline chỉ từ `MISS`.

Với một phòng thí nghiệm công khai, có thể hiển thị một lời giải thích cục bộ như “Không có bản mẫu cho ấn bản 2”. Nhưng nội dung đó không được ngụy trang thành response đã khớp cho ấn bản 2. Nếu adapter thêm một mã `LOCAL_EXPLANATION`, nó phải giữ riêng nguồn và không làm mất dấu miss ban đầu.

Tương tự, `LOOKUP_FAILED` không nên tự kích hoạt `clear()` rồi thử lại. Một vấn đề truy cập không xác nhận rằng dữ liệu cũ nên bị xóa. Bài không có quyền xóa kho và không cung cấp đường xóa như một cách chữa lỗi đọc.

## 7. Ma trận quan sát: dự đoán trước, bấm sau

Mỗi hàng dưới đây độc lập, không cần tạo trạng thái từ hàng trước, trừ ca giao muộn đã ghi rõ trình tự. Bộ dữ liệu và cache mock mới được tạo cho mỗi ca.

| Ca | Điều cần nhìn | Kết quả mong đợi |
| --- | --- | --- |
| `vi` | URL ấn bản 1 và field ngôn ngữ | `HIT`, `dom-vi`, 200 |
| `en` | Cùng URL với `vi` nhưng query header khác | `HIT`, `dom-en`, 200 |
| `fragment` | Chỉ đổi fragment | `HIT`, `dom-vi` |
| `edition` | Đổi tham số có ý nghĩa dữ liệu | `MISS`, không status |
| `order` | Cùng các cặp tham số nhưng đổi thứ tự trong fixture | `MISS`, không tự chuẩn hóa query |
| `head` | Không đổi method để chữa miss | `MISS` |
| `header` | Thêm field mà phản hồi không liệt kê trong `Vary` | `HIT`, `list-wide` |
| `language` | Không có field dùng chọn biến thể | `MISS`, không mặc định đoán `vi` |
| `http` | Phân biệt tìm thấy với HTTP `ok` | `HIT_HTTP_ERROR`, 404, vẫn có body |
| `lookup-error` | Cổng reject trước khi có response | `LOOKUP_FAILED` |
| `body-error` | Cổng trả response-like nhưng đọc body reject | `BODY_FAILED`, giữ ID và status |
| `bad` | Query không dựng được | `BAD_INPUT`, không cần hỏi cache |
| `held` rồi `en` | Tra cứu A chờ, B xong trước, sau đó giao A | A `applied: false`, view vẫn `dom-en` |

Không dùng thời gian chạy để xác định đúng sai. Nút giữ/giao quyết định thứ tự bằng một Promise hữu hạn. Trạng thái pending không chứng minh ổ đĩa chậm hoặc browser đang làm I/O; ở đây chính fixture đang giữ lời hứa chưa resolve.

### 7.1. Vì sao trace không phải API chẩn đoán native?

`explain()` trả sáu dòng `{ id, reason }`, giúp người học chỉ ra mục nào trượt `URL`, `METHOD` hoặc `VARY`. Native `Cache.match` không trả danh sách lý do như vậy. Không có ý định suy ra nội dung kho thật từ trace này.

Trace chỉ là bản sao metadata của fixture. Sửa `trace[1].id` không sửa catalog. Không mở rộng trace thành việc thu thập URL hay header từ một phiên người dùng thật. Trong sản phẩm, thông tin chẩn đoán cũng cần được tối thiểu hóa và đặt dưới cùng hợp đồng quyền riêng tư như dữ liệu ứng dụng.

### 7.2. Hit không phải freshness

Huy hiệu `badge` có header tự đặt chỉ ra `old` nhưng matcher vẫn chọn nó khi query đúng. Lab không có thời gian hiện tại, không đọc `Date`, không tự tính `Age` và không thực hiện revalidation. Do đó nhãn luôn nói `NOT_CHECKED`.

Chính sách freshness, nếu được thêm sau này, phải có dữ kiện và phép kiểm riêng. Không thể suy “mới nhất” từ việc Promise match vừa fulfill. Thời điểm tìm được bản đã lưu và thời điểm nội dung được tạo là hai đồng hồ khác nhau. Cache API cũng không được đồng nhất với HTTP cache tự quản lý freshness. [Service Workers: Cache lifetimes](https://w3c.github.io/ServiceWorker/#understanding-cache-lifetimes).

## 8. Kiểm thử đúng phạm vi

### 8.1. Chạy lại kiểm thử công bố

Nút **Chạy bộ kiểm thử** gọi đúng `matchLab.runTests()` được công bố trong HTML. Có thể chạy trực tiếp trong bản sao lab:

```js
matchLab.runTests().then(
  report => console.log(report),
  error => console.error("FAIL", error)
);
```

Kết quả `PASS` chỉ nói các assertion của bộ này đi qua trong runtime vừa chạy. `nativeCacheTests: false` là field cố ý nằm ngay trong báo cáo. Không xóa field đó khi trình bày kết quả.

Các nhóm assertion bao gồm:

- Ma trận kết quả của 12 ca không giữ cổng: code, ID và nhãn freshness.
- Một response không đọc hai lần được, hai lần match có object độc lập.
- Giữ nguyên status/body của phản hồi HTTP 404.
- Chỉ bỏ search trong thí nghiệm huy hiệu công khai đã khai báo tương đương.
- Validation cờ của lab và cấp gọi không hợp lệ đối với mock này.
- Trace là bản sao, query chụp trước khi chờ.
- Lượt mới, reset và dispose ngăn lượt cũ cập nhật view.

Đây là test logic ứng dụng với một cache giả; không phải bộ kiểm thử tương thích Cache API. Hai phía cùng viết một ý tưởng sai vẫn có thể làm test xanh. Vì thế phải đối chiếu các quyết định nền với đặc tả, và giữ những ranh giới không kiểm được thành một phần của tài liệu.

### 8.2. Kiểm độc lập, không chỉ chạy lại expected của chính mình

Các phép kiểm bổ sung nên đi vào điều bộ công bố có thể bỏ sót, nhưng vẫn dùng cùng dữ liệu nhỏ:

1. Header name đổi cách viết hoa có được `Headers` chuẩn hóa như mong đợi không?
2. Path đổi hoa/thường có bị code vô tình hợp nhất không?
3. Cổng trả `null` thay vì `undefined` có bị adapter gọi là miss sai không?
4. Body dài hơn hợp đồng có bị từ chối mà không làm `HIT` giả không?
5. Renderer ném lỗi có làm Promise tra cứu đổi thành lỗi cache không?
6. Đặt lại khi đang giữ cổng có còn đường cho công việc cũ kết thúc không?
7. Một cờ thuộc options bị sửa sau khi gọi có đổi lần tìm đang chờ không?
8. Gỡ mount có ngăn render sau khi đã hủy view và có gỡ đúng listener không?

Không cần tăng số bản ghi, tạo body lớn, đo quota hoặc chạm CacheStorage thật để kiểm các bất biến trên. Các câu hỏi khác như header guard immutable của kết quả native phải được ghi là chưa kiểm bằng lab, thay vì giả lập một object rồi gọi đó là bằng chứng native.

### 8.3. Bằng chứng và điều chưa được thử

Mã đã lưu được chạy với **Node v24.24.0**: bộ công bố **63 assertions PASS**; kiểm độc lập thêm **81 assertions logic/biên PASS** và **44 assertions DOM/event-shim PASS**. Tám khối JavaScript cùng hai script HTML đều compile; năm lời giải thực thi đúng đầu ra công bố. Bẫy truy cập các primitive cache/storage/mạng ghi nhận **0 lần gọi**. Các kiểm này dùng dữ liệu nhỏ trong RAM; không mở cache native hoặc gửi HTTP.

**Rà soát Phase 2 độc lập:** mã trong Markdown được chạy lại trên Node v24.24.0, bộ công bố giữ **63 assertions PASS**; bổ sung **123 assertions core/biên** và **66 assertions DOM/event-shim PASS**. Các kiểm gồm validation, URL và ngôn ngữ cố định, input/options snapshot trước cổng chờ, phản hồi thiếu hợp đồng, ranh giới text 128/129 code unit, renderer lỗi, body đang có reader, reset/dispose và kết quả đến muộn. Cả năm lời giải thực thi đúng; tám khối JS và hai script HTML compile. Toàn bộ **10 fenced blocks gốc giữ nguyên byte**. Bẫy primitive ghi nhận **0 truy cập cache/storage/mạng native**.

Đối chiếu độc lập đi theo `Cache.match` → `matchAll` → Query Cache, gồm cổng method mặc định, URL không xét fragment và các field do `Vary` chỉ định; đồng thời rà lại `CacheStorage.match`, URL serialization, Web IDL và Fetch Body. Đây là đối chiếu tài liệu và kiểm mô hình, **không** là kiểm thử Cache API trong browser. DOM shim chỉ kiểm binding, nhãn, trạng thái và gỡ listener; không xác nhận CSS, focus, bàn phím hay công nghệ hỗ trợ.

Phân biệt ba nguồn bằng chứng:

| Nguồn | Chứng minh được trong bài | Không chứng minh được |
| --- | --- | --- |
| Đối chiếu đặc tả | Hợp đồng API và các điểm để rà soát | Engine đang dùng đã thực thi đúng mọi điểm |
| Node với `URL`, `Request`, `Response`, `Headers` | Mã parser/body nhỏ và logic fixture trong phiên bản Node đó | Cache native, permission, policy hoặc storage browser |
| DOM/event shim nhỏ | Tên control, binding, nhãn text, cleanup và state UI | Layout, focus thực tế, keyboard, screen reader, CSS engine |

Không có truy cập CacheStorage, cookie, localStorage, IndexedDB, mạng hoặc tệp người dùng trong demo. Việc lưu tài liệu HTML để đọc là thao tác của người học, không phải đường I/O trong chương trình. Browser rendering, bàn phím, công nghệ hỗ trợ, quota, persistence, nhiều tab và hiệu năng đều cần kiểm riêng nếu chuyển thiết kế sang sản phẩm thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Hiện `HIT` khi Promise vừa được tạo | Kiểm object Promise thay vì đợi kết quả | `await` trong adapter, cho view trạng thái pending riêng |
| Lỗi đọc kho bị ghi thành “không có” | Gộp catch với nhánh `undefined` | Giữ `LOOKUP_FAILED` khác `MISS`, test hai fixture độc lập |
| 404 bị hiển thị như không có response | Dùng `ok` để quyết định tồn tại | Kiểm `undefined` trước, sau đó mới phân loại status |
| Đổi ấn bản vẫn hiện nội dung cũ | Bỏ query mà chưa có hợp đồng tương đương | Giữ default; coi edition là chiều dữ liệu |
| Có `en` mà chọn mục tiếng Việt | Không giữ field do `Vary` chỉ định | Dựng query đúng header, không đoán từ thứ tự mục |
| Thêm `Accept` lại tạo miss không cần thiết | So mọi header của query | Chỉ xét chiều biến thể mà hợp đồng phản hồi nêu |
| Đọc log xong view không còn body | Hai nơi tiêu thụ cùng response | Một adapter sở hữu body, phát snapshot text cho các consumer |
| Lần tra cứu sau cũng hết body | Mock trả lại cùng object Response đã tiêu thụ | Tách template RAM khỏi kết quả và tạo kết quả độc lập |
| Gọi `cache.match` kèm tên cache để đổi phạm vi | Nhầm cấp `Cache` với `CacheStorage` | Chọn cổng/phạm vi trước; không đưa field không thuộc contract |
| Bấm bài mới rồi bài cũ xuất hiện lại | Không có quyền công bố theo generation | Gán token trước khi chờ, kiểm lại ngay trước publish |
| Reset được mô tả như đã hủy I/O | Trộn bỏ kết quả với hủy công việc | Ghi rõ reset chỉ vô hiệu quyền công bố; cổng vẫn được giao để kết thúc |
| Nhãn “mới nhất” xuất hiện sau hit | Nhầm kết quả so khớp với policy freshness | Giữ `NOT_CHECKED`; chỉ thêm policy khi có dữ kiện/test riêng |

## Bài thực hành

Mỗi bài độc lập, dùng fixture mới và dữ liệu tổng hợp nhỏ đã có. Không nối mock sang CacheStorage native, không dùng URL thật, header tài khoản, mạng hoặc nội dung riêng tư. Làm phần đề trước, rồi mở đáp án để đối chiếu.

### Bài 1. Cùng đường dẫn, bốn câu hỏi khác nhau

Viết `fourQueries()` trả về bốn object chỉ có `code` và `id`, theo thứ tự:

1. DOM ấn bản 1, tiếng Việt.
2. DOM ấn bản 1, tiếng Anh.
3. DOM ấn bản 2, tiếng Việt.
4. DOM ấn bản 1, không đưa ngôn ngữ.

Tiêu chí: hai hit đầu khác ID; hai câu sau là miss. Không thêm default ngôn ngữ, không dùng cờ bỏ `Vary`, không thay dữ liệu seed.

<details>
<summary>Mở lời giải Bài 1 và giải thích</summary>

```js
async function fourQueries() {
  const L = matchLab;
  const cache = L.createCache();
  const queries = [L.q("lessons/dom?edition=1", "vi"),
    L.q("lessons/dom?edition=1", "en"),
    L.q("lessons/dom?edition=2", "vi"),
    L.q("lessons/dom?edition=1")];
  const out = [];
  for (const query of queries) {
    const value = await L.lookup(cache, query);
    out.push({ code: value.code, id: value.id });
  }
  return out;
}
```

Đầu ra mong đợi: `HIT/dom-vi`, `HIT/dom-en`, `MISS/null`, `MISS/null`. Ngôn ngữ là một phần của câu hỏi trong tập này, không phải một chuỗi để sửa sau khi đã lấy body. Nếu muốn default `vi`, đó phải là quyết định rõ ở tầng dựng query và phải có bài kiểm khác cho quyết định ấy.

</details>

### Bài 2. Bỏ fragment nhưng không tự sắp xếp query

Viết `urlMatrix()` với bốn phép kiểm boolean:

1. Fragment khác nhau nhưng URL còn lại giống nhau.
2. Host viết hoa/cổng HTTPS mặc định so với dạng chuẩn.
3. Đổi thứ tự hai tham số của danh sách.
4. Đổi hoa/thường ở path `list`.

Chỉ dùng `matchLab.urlKey` và `URL` với các chuỗi trong fixture. Tiêu chí đầu ra lần lượt `true, true, false, false`. Giải thích vì sao phép kiểm thứ ba không chứng minh máy chủ coi thứ tự tham số là quan trọng.

<details>
<summary>Mở lời giải Bài 2 và giải thích</summary>

```js
function urlMatrix() {
  const key = value => matchLab.urlKey(value, false);
  const root = matchLab.BASE;
  const path = "list?view=wide&sort=title";
  return [
    key(root + path + "#a") === key(root + path + "#b"),
    key("https://CACHE-LAB.invalid:443/" + path) === key(root + path),
    key(root + path) === key(root + "list?sort=title&view=wide"),
    key(root + path) === key(root + "List?view=wide&sort=title")
  ];
}
```

Kết quả mô tả phép so URL của lab, không phải thử nghiệm máy chủ. Không có request nào được gửi nên không có bằng chứng về cách server diễn giải query. Nếu ứng dụng chuẩn hóa query trước khi lưu và trước khi tìm, nó phải giữ cùng một quy tắc ở hai phía và chứng minh được quy tắc phù hợp dữ liệu.

</details>

### Bài 3. Phân loại kết quả mà không đánh mất nguồn lỗi

Viết `outcomeMatrix()` chạy bốn ca `edition`, `http`, `lookup-error`, `body-error`. Mỗi hàng giữ `code`, `status`, `hasText`. Tiêu chí: miss không status; 404 có text; lỗi tra cứu không status; lỗi body vẫn giữ status 200 và không có text.

Không bắt mọi lỗi rồi trả một trang mặc định. Đầu ra cần giúp người xem biết việc gì đã được xác nhận, không chỉ giúp mọi ô đều có chữ.

<details>
<summary>Mở lời giải Bài 3 và giải thích</summary>

```js
async function outcomeMatrix() {
  const out = [];
  for (const name of ["edition", "http", "lookup-error", "body-error"]) {
    const value = await matchLab.fixture(name)();
    out.push({ code: value.code, status: value.status,
      hasText: value.text !== null });
  }
  return out;
}
```

Các hàng mong đợi:

- `MISS`, `null`, `false`.
- `HIT_HTTP_ERROR`, `404`, `true`.
- `LOOKUP_FAILED`, `null`, `false`.
- `BODY_FAILED`, `200`, `false`.

`BODY_FAILED` ở đây dùng một response-like giả có `text()` reject. Nó không chứng minh một lỗi I/O thực đã xảy ra. Mục đích là buộc adapter giữ hai điểm thất bại riêng và giúp view không gọi mọi trường hợp là cache miss.

</details>

### Bài 4. Đặt lại view trong lúc chờ

Viết `resetDuringLookup()` dùng một controller mới và một gate. Bắt đầu ca held, gọi reset trước khi mở gate, sau đó đợi công việc cũ kết thúc. Trả về `{ applied, phase, hasResult }`.

Tiêu chí: `{ applied: false, phase: "idle", hasResult: false }`. Không sửa catalog, không đặt flag thành công cho reset và không mô tả nó là API hủy Cache.

<details>
<summary>Mở lời giải Bài 4 và giải thích</summary>

```js
async function resetDuringLookup() {
  const L = matchLab;
  const view = L.controller(() => {});
  const wait = L.gate();
  const old = view.run(L.fixture("held", () => wait.promise));
  view.reset();
  wait.open();
  const finished = await old;
  const snapshot = view.snapshot();
  return { applied: finished.applied, phase: snapshot.phase,
    hasResult: snapshot.result !== null };
}
```

Công việc cũ vẫn có kết quả riêng trong giá trị `finished.result`, nhưng không có quyền vào view sau reset. Bằng chứng đúng là `applied` và snapshot của controller, không phải việc Promise cũ có reject hay không. Quyền sở hữu dữ liệu và quyền sở hữu giao diện là hai lớp khác nhau.

</details>

### Bài 5. Một ứng dụng chỉ cho phép huy hiệu tương đương

Viết `readBadge()` chỉ truy vấn `badge?decor=line` trong fixture công khai; dùng cờ bỏ search vì hợp đồng của **riêng huy hiệu** đã xác nhận body không đổi. Trả `{ id, text, freshness }`, không nhận URL đầu vào từ người gọi và không dùng cờ đó cho DOM hoặc danh sách.

Tiêu chí: `badge`, `Cache lab`, `NOT_CHECKED`. Giải thích tại sao việc chọn được mục không cho phép ghi `FRESH` hoặc thay đổi chính sách của query `edition`.

<details>
<summary>Mở lời giải Bài 5 và giải thích</summary>

```js
async function readBadge() {
  const L = matchLab;
  const cache = L.createCache();
  const response = await cache.match(L.q("badge?decor=line"), { ignoreSearch: true });
  if (response === undefined || !response.ok) throw new Error("BAD_BADGE_FIXTURE");
  return { id: response.headers.get("x-lab-id"), text: await response.text(),
    freshness: "NOT_CHECKED" };
}
```

Hàm có miền dữ liệu hẹp: đường dẫn cố định, nội dung công khai và giả định tương đương được ghi trong bài. Không tổng quát hóa nó thành `matchAnything(url, { ignoreSearch: true })`. Cờ tìm không đo thời gian, không revalidate và không kiểm chứng ấn bản khác. Nhãn `NOT_CHECKED` vì vậy không đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `undefined` từ `match` khác một `Response` có status 404?
2. `Vary` được đọc từ phía nào, và giá trị field cần so được đọc từ những đâu?
3. Nếu `match` vừa hoàn tất lúc này, có được gắn nhãn nội dung mới nhất không?
4. Đọc hết một response có nhất thiết làm lần match sau cũng hết body không?
5. Một query đã snapshot đúng vì sao vẫn có thể bị bỏ khi trả về?
6. Truyền `cacheName` cho mock `Cache` bị từ chối có chứng minh native `Cache.match` cũng ném lỗi đó không?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. `undefined` nói không chọn được mục trong phạm vi truy vấn. 404 là metadata của một phản hồi đã tìm thấy; nó còn có thể có body. Adapter phải giữ cả thông tin tìm thấy và HTTP không `ok`.
2. Danh sách field `Vary` thuộc response đã lưu. Giá trị mỗi field được so giữa request đi cùng mục lưu và request query. Không lấy giá trị ngôn ngữ từ body để sửa quyết định chọn.
3. Không. Hoàn tất tìm là một mốc quan sát hiện tại, không là thời điểm tạo hoặc xác nhận lại nội dung. Lab không có policy freshness và luôn giữ `NOT_CHECKED`.
4. Không. Phải phân biệt object response đã tiêu thụ với template dữ liệu cho các lần đọc độc lập. Mock dựng một `Response` mới mỗi lần; việc đọc hai lần cùng object vẫn thất bại.
5. Snapshot bảo vệ câu hỏi, generation bảo vệ người nhận. Người dùng có thể chuyển view hoặc reset trong lúc chờ; kết quả cũ đúng với câu hỏi cũ nhưng không còn quyền công bố.
6. Không. `optionsOf` là validation nghiêm của lab; Web IDL có quy tắc chuyển đổi riêng. Điều cần sửa trong thiết kế là nhầm cấp API, không dựa vào tên lỗi của mock để dự đoán tất cả engine.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi tên được phạm vi cache mà tính năng định đọc, không vô tình tìm qua mọi phiên bản.
- [ ] Tách pending, miss, lỗi tra cứu và response tìm được bằng các nhánh quan sát được.
- [ ] Kiểm `undefined` trước khi đọc status và không biến 404 thành miss.
- [ ] Có expected URL đã chuẩn hóa, không dùng substring hoặc tự hạ chữ thường toàn bộ URL.
- [ ] Giữ query mặc định; chỉ nêu ngoại lệ tương đương trong miền dữ liệu cụ thể.
- [ ] Giữ method và các chiều `Vary` trong câu hỏi; không bật cờ chỉ để đạt hit.
- [ ] Một adapter sở hữu body và phát snapshot nhỏ, không chia một response cho hai lần tiêu thụ.
- [ ] Có test hai lần match độc lập và test đọc lặp cùng một response.
- [ ] Chụp query/options trước khi chờ và giữ quyền công bố theo generation.
- [ ] Reset/dispose được kiểm khi còn kết quả đang giữ, với đường kết thúc cho công việc cũ.
- [ ] Nhãn freshness không hứa quá dữ kiện; fixture không chạm mạng, kho thật hoặc dữ liệu người dùng.
- [ ] Báo riêng kiểm Node/shim, đối chiếu đặc tả và các phần native chưa thử.

## Tổng kết

Một đường đọc tốt không chỉ trả text. Nó làm rõ câu hỏi, phạm vi tìm, lý do không có kết quả, status của phản hồi tìm được, quyền tiêu thụ body và quyền công bố lên view. `match` là một mắt xích trong chuỗi ấy, không tự thay thế chính sách freshness hay chiến lược nguồn dữ liệu.

Dấu hiệu đã hiểu bài là bạn có thể giải thích vì sao hai query cùng path chọn hai mục khác nhau, vì sao một hit 404 vẫn không phải miss, và vì sao kết quả đúng của lượt cũ vẫn phải bị bỏ. Những điều này có thể kiểm bằng sáu mục RAM nhỏ trước khi đưa bất kỳ adapter native nào vào hệ thống.

## Tài liệu tham khảo

Các nguồn sơ cấp sau được đối chiếu ngày **17/12/2026**. Nội dung lab, fixture, giới hạn, mã kết quả và bài tập là thiết kế học tập riêng; không phải polyfill hay phép chứng nhận browser. Living Standard và Editor’s Draft có thể thay đổi.

1. [Service Workers: Cache interface và match](https://w3c.github.io/ServiceWorker/#cache-match): hình dạng API và kết quả tìm đầu tiên.
2. [Service Workers: Query Cache và Request Matches Cached Item](https://w3c.github.io/ServiceWorker/#query-cache): các đối tượng tham gia và điểm để rà soát logic URL/header.
3. [Service Workers: CacheStorage.match](https://w3c.github.io/ServiceWorker/#cache-storage-match): phân biệt phạm vi cấp nhiều cache với một cache đã chọn.
4. [WHATWG URL: URL equivalence](https://url.spec.whatwg.org/#concept-url-equals): phân tích, serialize và đối chiếu URL, thay vì so từng mẩu tự chế.
5. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): trạng thái body, đọc dữ liệu và ranh giới object/stream.
6. [RFC 9110: Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5): ý nghĩa field lựa chọn biểu diễn trong HTTP; không xem mô hình hai ngôn ngữ là toàn bộ HTTP negotiation.
7. [WHATWG Web IDL: Dictionaries](https://webidl.spec.whatwg.org/#idl-dictionaries): nhắc rằng validation nghiêm của lab không sao chép cơ chế chuyển đổi của API browser.
