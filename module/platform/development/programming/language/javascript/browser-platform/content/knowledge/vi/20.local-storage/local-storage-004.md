# Phạm vi origin, phiên tab và phân vùng lưu trữ

> **Trọng tâm bài học:** Xác định một thao tác lưu trữ thuộc ngữ cảnh nào trước khi kết luận dữ liệu có thể được dùng chung. **Nguyên tắc cốt lõi:** Cùng tên khóa không có nghĩa cùng vùng dữ liệu, và lưu được trong một ngữ cảnh không phải lời hứa về ngữ cảnh khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. So sánh origin của các URL HTTP(S) bằng bộ phân tích URL, không suy từ đường dẫn hay tên miền nhìn gần giống.
2. Tách phạm vi origin, cây ngữ cảnh trong một tab và chính sách phân vùng thành ba câu hỏi khác nhau.
3. Dự đoán kết quả đọc một tùy chọn giả định ở hai tab, một tài liệu con và một tài liệu được tạo lại trong cùng phiên.
4. Giải thích vì sao bản sao khởi đầu của session không phải liên kết đồng bộ lâu dài.
5. Thiết kế trạng thái thiếu dữ liệu hoặc bị từ chối mà không khôi phục dữ liệu xuyên ranh giới hay gây mất tùy chọn đang dùng.
6. Viết kiểm tra hữu hạn cho mô hình trong RAM, đồng thời ghi rõ những gì chưa được kiểm chứng trên trình duyệt thật.

## 1. Một lựa chọn giao diện, nhiều câu hỏi về phạm vi

Giả sử một ứng dụng học tập có tùy chọn mật độ giao diện. Người học chọn `compact` trong trang bài học. Trang mục lục muốn đọc lại lựa chọn ấy; một tab bài tập khác cũng muốn có giao diện dễ đọc. Một phiên bài tập có thêm bước hiện tại, chẳng hạn `step-2`, nhưng không muốn hai tab giành bước của nhau.

Đây chưa phải bài toán tìm API nào có tên ngắn hơn. Trước hết phải trả lời:

- Hai trang có thực sự cùng origin không?
- Hai tài liệu thuộc cùng cây tab hay hai tab độc lập?
- Ứng dụng đang ở trang cấp cao nhất hay được nhúng vào một trang khác?
- Chính sách lưu trữ có cho phép truy cập không, và có bổ sung ranh giới phân vùng không?
- Khi không đọc được, giao diện sẽ dùng mặc định hay làm người học bị kẹt?

Bài học dùng đúng hai giá trị vô hại: `pref:density` và `lesson:step`. Không có tài khoản, mã nhận diện, token, lịch sử truy cập hoặc dữ liệu người dùng. Tất cả ca thực hành chạy bằng `Map` trong RAM; các URL `.test` chỉ là chuỗi để phân tích. Trang demo không mở tab, không tạo iframe, không gửi mạng và không đụng `window.localStorage` hay `window.sessionStorage` thật.

**Sản phẩm đầu ra** là một phòng thí nghiệm nhỏ. Bạn chọn ca, tạo thế giới mô phỏng mới, rồi bấm từng bước để thấy giá trị nào đọc được, thông báo nào được xếp hàng và tài liệu nào không được nhận thông báo. Đây là công cụ kiểm tra suy luận, không phải máy đo chính sách của trình duyệt đang chạy nó.

## 2. Ba lớp phạm vi không thay thế cho nhau

### 2.1. Origin trả lời câu hỏi nào?

Với các URL HTTP(S) thông thường trong bài, hãy nghĩ origin qua scheme, host và cổng hiệu lực. Đường dẫn, query và fragment không tạo origin mới. `https://study.example.test/a` với `https://study.example.test/b?unit=2` có thể được chuẩn hóa về cùng origin; đổi host hoặc cổng không mặc định sẽ cho kết quả khác. Đây là nền tảng cách ly của web, không phải cách tổ chức menu. [HTML: origins](https://html.spec.whatwg.org/multipage/browsers.html#concept-origin).

Không dùng `startsWith()` để so origin. Phân tích URL rồi so `origin` cho tập HTTP(S) đã được chấp nhận rõ ràng. Chuẩn URL xử lý chi tiết như cổng mặc định; đừng tự nối chuỗi từ địa chỉ người dùng nhập. Đoạn dưới chỉ phân tích các hằng số, không điều hướng. [URL: origin](https://url.spec.whatwg.org/#concept-url-origin).

```js
const pairs = [
  ["https://study.example.test/a", "https://study.example.test/b"],
  ["https://study.example.test/a", "https://study.example.test:443/b"],
  ["https://study.example.test/a", "https://study.example.test:8443/b"],
  ["https://study.example.test/a", "http://study.example.test/b"],
  ["https://study.example.test/a", "https://notes.example.test/b"]
];
const result = pairs.map(([a, b]) => ({
  a: new URL(a).origin,
  b: new URL(b).origin,
  sameOrigin: new URL(a).origin === new URL(b).origin
}));
console.table(result);
```

Kết quả `sameOrigin` lần lượt là `true, true, false, false, false`. Đây chỉ là so sánh URL HTTP(S), không phải phép kiểm tra tổng quát cho mọi `Document`. Chẳng hạn, một tài liệu có origin opaque không thể được nhận diện an toàn chỉ bằng chuỗi `"null"`. Demo biểu diễn trường hợp opaque bằng trạng thái chặn riêng, không gom tất cả opaque origin vào một vùng chung.

### 2.2. Phiên tab trả lời câu hỏi nào?

Một cửa sổ hoặc tab cấp cao nhất có thể chứa nhiều tài liệu con. Không nên gọi mọi tài liệu con là “một tab khác”. Trong mô hình bài học, `top` là mã cây tab giả định, còn `id` là mã của một tài liệu đang sống. Hai tài liệu có thể cùng `top` nhưng khác `id`. Khái niệm chuẩn liên quan là top-level traversable và các child navigable; đây không phải số thứ tự tab mà JavaScript ứng dụng có thể tùy ý lấy từ trình duyệt. [HTML: document sequences](https://html.spec.whatwg.org/multipage/document-sequences.html#top-level-traversables).

Tại sao cần hai mã? Vì tạo lại một tài liệu không nhất thiết tạo một phiên mới; còn hai tab độc lập không trở thành một phiên chỉ vì đang hiện cùng URL. Trong demo:

| Mã | Vai trò giả định | Cây tab | Origin |
| --- | --- | --- | --- |
| A | Trang bài học | tab-a | study.example.test, HTTPS |
| AF | Tài liệu con cùng origin của A | tab-a | study.example.test, HTTPS |
| B | Trang bài tập mở độc lập | tab-b | study.example.test, HTTPS |
| P | Tài liệu cổng khác | tab-a | study.example.test:8443, HTTPS |

Mã `tab-a` do fixture tự đặt. Nó không được dùng để đo, nối hay nhận dạng các tab thật.

### 2.3. Phân vùng trả lời câu hỏi nào?

Một nội dung nhúng có thể gặp vùng dữ liệu khác khi nằm dưới hai trang cấp cao nhất khác nhau, hoặc bị từ chối truy cập. Phân vùng bổ sung ngữ cảnh vào cách chọn vùng, nhằm giảm việc dữ liệu của một nơi xuất hiện ở nơi không liên quan. Tài liệu Privacy Community Group mô tả hướng bổ sung top-level site nhưng cũng nêu rằng loại trạng thái khác nhau có thể cần cách khóa khác nhau. Đây không phải bảo đảm mọi API và trình duyệt dùng đúng một công thức. [Client-Side Storage Partitioning](https://privacycg.github.io/storage-partitioning/).

Cần đọc tài liệu chuẩn đúng tầng. Bản Storage Standard được đối chiếu cho bài vẫn mô tả storage key gồm origin và chỉ rõ phần này dự kiến thay đổi với công việc partitioning. Do đó không được lấy một công thức minh họa rồi gắn nhãn “khóa chuẩn hiện hành của tất cả trình duyệt”. [Storage: storage keys](https://storage.spec.whatwg.org/#storage-keys).

**Trong demo, và chỉ trong demo**, có ba chính sách:

| Nhãn | Hợp đồng mô phỏng |
| --- | --- |
| `origin` | Chọn vùng từ origin chuẩn hóa |
| `partitioned` | Chọn vùng từ cặp site token cố định và origin |
| `blocked` | Không trả vùng dữ liệu |

Site token chỉ có `site-study`, `site-a`, `site-b`, do đề bài cung cấp. Mã không tự tính registrable domain, không dùng public suffix list, không dò xem hai trang thật có cùng site hay không. Nhãn `partitioned` không bật tính năng bảo mật nào của trình duyệt; nó chỉ chọn nhánh `Map` trong chương trình học.

### 2.4. Same-site không phải same-origin

Với host tên miền thông thường, site có xét scheme dựa vào scheme và registrable domain; khi không có registrable domain thì cách xác định dùng host theo quy tắc tương ứng. Cổng không phải thành phần phân biệt site này. Vì thế hai origin HTTPS khác cổng có thể same-site nhưng vẫn cross-origin. Không thể dùng kết luận same-site để cấp quyền đọc vùng của origin khác. [HTML: sites](https://html.spec.whatwg.org/multipage/browsers.html#site).

Trong bài, site token chỉ giúp nhìn thấy một trục ngữ cảnh bổ sung. Nó không thay `origin`, không thay `top`, và không phải bộ tính site cho URL tùy ý. Nếu thay `ctx.origin` bằng `ctx.site` trong khóa vùng, bạn đã làm mất một ranh giới của hợp đồng mô hình.

## 3. Đặt kỳ vọng đúng với hai loại Web Storage

### 3.1. Bảng quyết định cho ứng dụng học tập

Tách **mong muốn sản phẩm** khỏi **kết quả API**:

| Dữ liệu giả định | Mong muốn | Quyết định của bài |
| --- | --- | --- |
| Mật độ giao diện | Có thể dùng lại trong các trang liên quan | Ưu tiên đọc từ phạm vi local khi được phép; thiếu thì mặc định |
| Bước đang làm | Hai tab bài tập không giành bước của nhau | Dùng phạm vi session của cây tab giả định |
| Trạng thái mở một hộp gợi ý | Không cần qua lần tạo lại tài liệu | Giữ trong state của view, không cần storage |
| Thông báo lỗi truy cập | Người học vẫn dùng được giao diện | Hiện trạng thái không lưu, giữ lựa chọn trong RAM |

`localStorage` và `sessionStorage` đều là lưu trữ key/value dạng chuỗi. Phạm vi session bổ sung ranh giới phiên cấp cao nhất; local hướng tới trạng thái có thể được dùng qua nhiều cửa sổ trong vùng tương ứng. Không suy ra rằng local là bản sao dự phòng hoặc session là cơ chế đăng xuất. Việc truy cập có thể bị chính sách từ chối, kể cả ngay ở getter. [HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html).

Chính sách sản phẩm của ví dụ cố ý khiêm tốn: “cố gắng nhớ mật độ ở vùng hiện tại”, không phải “ghi nhớ ở mọi nơi”. Vì vậy, thiếu giá trị là trạng thái bình thường. Không tự nối các vùng bị tách để phục hồi tùy chọn, không xin nới quyền chỉ vì giao diện hơi khác.

### 3.2. Bản sao session lúc khởi đầu không phải đồng bộ

Khi tạo top-level traversable có opener theo quy trình chuẩn tương ứng, tồn tại bước clone session storage shed. Điểm quan trọng cho người viết ứng dụng là một bản sao khởi đầu có thể tồn tại; điều đó không biến hai cây tab thành một vùng session chung. Những cách mở tab, chính sách opener và khôi phục phiên cần kiểm tra trong ngữ cảnh thật, không suy từ một nút “tab mới”. [HTML: tạo top-level traversable](https://html.spec.whatwg.org/multipage/document-sequences.html#creating-a-new-top-level-traversable).

Trong demo, nút thực nghiệm không gọi `window.open()`. Hàm `copyFixtureSession()` chỉ sao chép **một vùng session của fixture đã chỉ định** sang một cây tab trống. Nó không triển khai thuật toán clone toàn bộ storage shed và không hứa mô phỏng mọi cách mở tab. Sau khi sao chép, sửa một bản không sửa bản kia; cùng thấy `step-2` ban đầu chưa đủ để kết luận có đồng bộ.

### 3.3. Vòng đời không phải đồng hồ bảo mật

Đừng hứa local tồn tại vĩnh viễn hoặc đóng tab sẽ xóa an toàn mọi dấu vết. Người dùng có thể xóa dữ liệu, chính sách có thể giới hạn thời gian giữ, và khôi phục phiên là một khía cạnh riêng. Một ví dụ về chính sách nhà cung cấp là WebKit mô tả third-party LocalStorage có phân vùng và tính tạm thời. Không được biến mô tả ấy thành lịch xóa chung cho mọi trình duyệt. [WebKit: tracking prevention](https://webkit.org/tracking-prevention/).

Ứng dụng học tập vì thế chỉ xem storage như tối ưu trải nghiệm. Giá trị mặc định luôn dùng được; trạng thái quan trọng cần thiết kế lưu và phục hồi riêng theo yêu cầu sản phẩm. Bài không đặt thời gian xóa và không thử đóng, mở lại hay khôi phục trình duyệt thật.

## 4. Sản phẩm mẫu: phòng thí nghiệm phạm vi trong RAM

### 4.1. Hợp đồng nhỏ, quan sát được

Phòng thí nghiệm có tám ca, mỗi ca một thế giới mới:

1. `local-tabs`: A ghi mật độ; AF và B đọc cùng vùng local trong chính sách `origin`.
2. `session-tabs`: AF đọc bước của A; B không có bước ấy.
3. `origin-boundary`: cổng hoặc scheme khác không đọc được vùng local của A.
4. `new-document`: thay tài liệu A bằng tài liệu mới cùng fixture phiên; dữ liệu session mô hình còn, thông báo nhắm tài liệu cũ bị bỏ.
5. `copy-session`: sao chép một vùng fixture sang B, rồi chứng minh hai bản độc lập.
6. `partitioned`: widget giả định cùng origin ở hai site token có local tách nhau.
7. `denied`: ngữ cảnh bị chặn hoặc opaque không đọc được và không tạo dữ liệu.
8. `events`: ghi đổi giá trị mới xếp thông báo; ghi cùng giá trị không tạo thông báo mới; tài liệu ghi không tự nhận.

Các ca độc lập, không tích lũy dữ liệu qua lần chạy. Dữ liệu tối đa tám key mỗi vùng, 80 đơn vị mã UTF-16 mỗi value; số tài liệu tối đa 16, số vùng mỗi loại tối đa 32, hàng đợi tối đa 64 thông báo. Đây là giới hạn của **bài tập**, không phải quota Web Storage. Không tăng giới hạn để thử tải, không nhập dữ liệu ngoài.

Kết quả đọc phân biệt ba dạng:

```text
{ kind: "value", value: "compact" }
{ kind: "missing" }
{ kind: "blocked", reason: "policy" }
```

`missing` nói vùng đọc được nhưng chưa có key. `blocked` nói không có quyền truy cập theo hợp đồng mô phỏng. Nếu gộp cả hai thành chuỗi rỗng, giao diện không thể giải thích vì sao không nhớ được lựa chọn.

### 4.2. Sơ đồ một thao tác

```mermaid
flowchart TD
  A["Chọn tài liệu fixture"] --> B{"Tài liệu còn sống?"}
  B -->|Không| C["Báo đầu vào không hợp lệ"]
  B -->|Có| D{"Được truy cập và origin không opaque?"}
  D -->|Không| E["Trả blocked, không tạo vùng"]
  D -->|Có| F{"Chính sách fixture"}
  F -->|origin| G["Khóa vùng từ origin"]
  F -->|partitioned| H["Khóa vùng từ site token và origin"]
  G --> I{"Local hay session?"}
  H --> I
  I -->|Local| J["Map local tương ứng"]
  I -->|Session| K["Map của cây tab và khóa vùng"]
  J --> L{"Đọc hay ghi?"}
  K --> L
  L -->|Đọc| M["Trả value hoặc missing"]
  L -->|Ghi đổi| N["Cập nhật Map và xếp thông báo"]
  N --> O["Bước phát thông báo thủ công"]
  O --> P["Chỉ tài liệu nhận còn sống"]
```

Sơ đồ bắt đầu bằng một tham chiếu tài liệu hợp lệ, không bằng chuỗi key. Đó là lựa chọn thiết kế quan trọng: khi một tài liệu bị thay thế, callback cũ không được gán cho tài liệu mới chỉ vì dùng lại `id`.

### 4.3. Toàn bộ trang chạy độc lập

Lưu khối HTML vào một trang thử riêng và mở bằng trình duyệt có JavaScript hiện đại. Không có package, tài nguyên ngoài hay yêu cầu quyền. Không cần mở các URL ghi trong fixture. Trang chỉ thao tác dữ liệu do chính mã tạo. Nút **Thế giới mới** thay thế đối tượng trong RAM; nó không xóa dữ liệu trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thí nghiệm phạm vi lưu trữ</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; margin: 1.25rem auto;
      max-width: 68rem; padding: 0 1rem; color: #182331; background: #f6f8fa; }
    h1 { line-height: 1.2; }
    label { display: block; margin-block: 1rem .3rem; }
    button, select { font: inherit; padding: .5rem .7rem; margin: .2rem; }
    button:focus-visible, select:focus-visible { outline: 3px solid #1649b2;
      outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: white;
      border: 1px solid #bac5d1; padding: 1rem; min-height: 6rem; }
    .note { border-inline-start: .3rem solid #42639a; padding-inline-start: .8rem; }
  </style>
</head>
<body>
  <h1>Phạm vi lưu trữ: mô hình trong RAM</h1>
  <p class="note">Không dùng storage thật, không mở tab hay iframe, không mạng.
    Kết quả không xác nhận chính sách trình duyệt của bạn.</p>
  <label for="case">Ca độc lập</label>
  <select id="case">
    <option value="local-tabs">Local giữa A, AF và B</option>
    <option value="session-tabs">Session cùng cây tab</option>
    <option value="origin-boundary">Đổi origin</option>
    <option value="new-document">Thay tài liệu cùng phiên</option>
    <option value="copy-session">Bản sao session độc lập</option>
    <option value="partitioned">Hai site token</option>
    <option value="denied">Từ chối và opaque</option>
    <option value="events">Thông báo và ghi không đổi</option>
  </select>
  <div>
    <button id="start" type="button">Thế giới mới</button>
    <button id="next" type="button" disabled>Bước kế</button>
    <button id="checks" type="button">Chạy kiểm tra mô hình</button>
  </div>
  <p id="status" role="status">Chọn ca rồi tạo thế giới mới.</p>
  <h2>Nhật ký ca hiện tại</h2>
  <pre id="output">Chưa có thao tác.</pre>
  <h2>Kết quả kiểm tra</h2>
  <pre id="test-output">Chưa chạy.</pre>
  <script>
  (() => {
    "use strict";
    // MODEL START: dữ liệu tổng hợp hữu hạn, không API lưu trữ hoặc mạng thật.
    const SITE_TOKENS = new Set(["site-study", "site-a", "site-b"]);
    const POLICIES = new Set(["origin", "partitioned", "blocked"]);
    const KEYS = new Set(["pref:density", "lesson:step", "pref:contrast"]);
    function fail(message) { throw new TypeError(message); }
    function token(value) {
      return typeof value === "string" && /^[a-zA-Z][a-zA-Z0-9-]{0,23}$/.test(value);
    }
    function fixtureOrigin(raw) {
      if (typeof raw !== "string" || raw.length > 160) fail("URL fixture sai");
      const url = new URL(raw);
      if (!["https:", "http:"].includes(url.protocol) ||
          !url.hostname.endsWith(".test") || url.username || url.password) {
        fail("Chỉ dùng URL HTTP(S) .test tổng hợp");
      }
      return url.origin;
    }
    function context({ id, top, url, site = "site-study",
        policy = "origin", access = true, opaque = false }) {
      if (!token(id) || !token(top) || !SITE_TOKENS.has(site) ||
          !POLICIES.has(policy) || typeof access !== "boolean" ||
          typeof opaque !== "boolean") fail("Ngữ cảnh fixture sai");
      const parsedOrigin = fixtureOrigin(url);
      return Object.freeze({ id, top, url, site, policy, access,
        origin: opaque ? null : parsedOrigin });
    }
    function validKind(kind) {
      if (kind !== "local" && kind !== "session") fail("Loại vùng sai");
    }
    function validKey(key) {
      if (!KEYS.has(key)) fail("Khóa ngoài đề bài");
    }
    class ScopeLab {
      constructor() {
        this.contexts = new Map();
        this.local = new Map();
        this.session = new Map();
        this.queue = [];
        this.inboxes = new Map();
      }
      attach(ctx) {
        if (this.contexts.size >= 16 || this.contexts.has(ctx.id)) {
          fail("Trùng tài liệu hoặc quá giới hạn fixture");
        }
        // Tái tạo từ các giá trị đã xác minh; không nhận tham chiếu mutable.
        const copy = context({ ...ctx, opaque: ctx.origin === null });
        this.contexts.set(copy.id, copy);
        this.inboxes.set(copy, []);
        return copy;
      }
      detach(ctx) {
        this.assertLive(ctx);
        this.contexts.delete(ctx.id);
        this.inboxes.delete(ctx);
      }
      assertLive(ctx) {
        if (!ctx || this.contexts.get(ctx.id) !== ctx) fail("Tài liệu đã thay thế");
      }
      resolve(ctx, kind) {
        this.assertLive(ctx);
        validKind(kind);
        if (ctx.origin === null) return { kind: "blocked", reason: "opaque" };
        if (!ctx.access || ctx.policy === "blocked") {
          return { kind: "blocked", reason: "policy" };
        }
        const scope = ctx.policy === "partitioned"
          ? ["partitioned", ctx.site, ctx.origin]
          : ["origin", ctx.origin];
        const key = JSON.stringify(kind === "session" ? [ctx.top, scope] : scope);
        return { kind: "area", key, bank: kind === "local" ? this.local : this.session };
      }
      get(ctx, kind, key) {
        validKey(key);
        const area = this.resolve(ctx, kind);
        if (area.kind === "blocked") return area;
        const data = area.bank.get(area.key);
        return data && data.has(key)
          ? { kind: "value", value: data.get(key) }
          : { kind: "missing" };
      }
      recipients(ctx, kind, areaKey) {
        const result = [];
        for (const peer of this.contexts.values()) {
          if (peer === ctx) continue;
          const area = this.resolve(peer, kind);
          if (area.kind === "area" && area.key === areaKey) result.push(peer);
        }
        return result;
      }
      change(ctx, kind, key, next) {
        validKey(key);
        if (next !== null && (typeof next !== "string" || next.length > 80)) {
          fail("Value phải là chuỗi nhỏ hoặc null cho remove");
        }
        const area = this.resolve(ctx, kind);
        if (area.kind === "blocked") return area;
        let data = area.bank.get(area.key);
        const oldValue = data && data.has(key) ? data.get(key) : null;
        if (oldValue === next) return { kind: "unchanged" };
        const recipients = this.recipients(ctx, kind, area.key);
        if (this.queue.length + recipients.length > 64) fail("Hàng đợi fixture đầy");
        if (!data && area.bank.size >= 32) fail("Quá số vùng fixture");
        if (data && !data.has(key) && next !== null && data.size >= 8) {
          fail("Quá số key fixture");
        }
        if (!data) {
          data = new Map();
          area.bank.set(area.key, data);
        }
        if (next === null) data.delete(key); else data.set(key, next);
        const event = Object.freeze({ kind, key, oldValue, newValue: next,
          source: ctx.id, url: ctx.url });
        for (const target of recipients) this.queue.push({ target, event });
        return { kind: "changed", queued: recipients.length };
      }
      set(ctx, kind, key, value) {
        if (typeof value !== "string") fail("Set chỉ nhận chuỗi");
        return this.change(ctx, kind, key, value);
      }
      remove(ctx, kind, key) { return this.change(ctx, kind, key, null); }
      flush() {
        const pending = this.queue;
        this.queue = [];
        let delivered = 0;
        let dropped = 0;
        for (const item of pending) {
          // Đúng object tài liệu, không chỉ cùng chuỗi id.
          if (this.contexts.get(item.target.id) !== item.target) {
            dropped += 1;
            continue;
          }
          const inbox = this.inboxes.get(item.target);
          if (inbox.length === 32) inbox.shift();
          inbox.push(item.event);
          delivered += 1;
        }
        return { delivered, dropped };
      }
      inbox(ctx) {
        this.assertLive(ctx);
        return this.inboxes.get(ctx).map(event => ({ ...event }));
      }
      copyFixtureSession(from, to) {
        const source = this.resolve(from, "session");
        const target = this.resolve(to, "session");
        if (source.kind !== "area" || target.kind !== "area") fail("Không sao chép vùng chặn");
        if (from.top === to.top || from.origin !== to.origin ||
            from.policy !== to.policy || from.site !== to.site) fail("Không đúng cặp fixture");
        if (target.bank.has(target.key)) fail("Đích phải là vùng fixture chưa tạo");
        if (target.bank.size >= 32) fail("Quá số vùng fixture");
        target.bank.set(target.key, new Map(source.bank.get(source.key) || []));
        return { kind: "copied-one-fixture-area" };
      }
      snapshot(ctx) {
        return { id: ctx.id, top: ctx.top, origin: ctx.origin,
          siteToken: ctx.site, policy: ctx.policy,
          localDensity: this.get(ctx, "local", "pref:density"),
          sessionStep: this.get(ctx, "session", "lesson:step"),
          notifications: this.inbox(ctx).length };
      }
    }
    function world() {
      const lab = new ScopeLab();
      const base = "https://study.example.test";
      const add = data => lab.attach(context(data));
      const c = {
        A: add({ id: "A", top: "tab-a", url: base + "/lesson" }),
        AF: add({ id: "AF", top: "tab-a", url: base + "/outline" }),
        B: add({ id: "B", top: "tab-b", url: base + "/exercise" }),
        P: add({ id: "P", top: "tab-a", url: "https://study.example.test:8443/lesson" }),
        H: add({ id: "H", top: "tab-a", url: "http://study.example.test/lesson" }),
        WA: add({ id: "WA", top: "site-a-tab", url: "https://widget.example.test/view",
          site: "site-a", policy: "partitioned" }),
        WA2: add({ id: "WA2", top: "site-a-other", url: "https://widget.example.test/other",
          site: "site-a", policy: "partitioned" }),
        WB: add({ id: "WB", top: "site-b-tab", url: "https://widget.example.test/view",
          site: "site-b", policy: "partitioned" }),
        D: add({ id: "D", top: "blocked-tab", url: base + "/view", policy: "blocked" }),
        O: add({ id: "O", top: "opaque-tab", url: base + "/view", opaque: true })
      };
      return { lab, c };
    }
    const CASE_IDS = Object.freeze(["local-tabs", "session-tabs", "origin-boundary",
      "new-document", "copy-session", "partitioned", "denied", "events"]);
    function scenario(id) {
      if (!CASE_IDS.includes(id)) fail("Ca ngoài danh sách");
      const { lab, c } = world();
      const steps = [];
      const step = (label, action) => steps.push({ label, action });
      const read = (who, kind, key) => lab.get(c[who], kind, key);
      if (id === "local-tabs") {
        step("A ghi mật độ local", () => lab.set(c.A, "local", "pref:density", "compact"));
        step("AF và B đọc local", () => ({ AF: read("AF", "local", "pref:density"),
          B: read("B", "local", "pref:density") }));
        step("Phát thông báo", () => lab.flush());
      } else if (id === "session-tabs") {
        step("A ghi bước session", () => lab.set(c.A, "session", "lesson:step", "step-2"));
        step("AF và B đọc session", () => ({ AF: read("AF", "session", "lesson:step"),
          B: read("B", "session", "lesson:step") }));
        step("Phát thông báo", () => lab.flush());
      } else if (id === "origin-boundary") {
        step("A ghi local", () => lab.set(c.A, "local", "pref:density", "compact"));
        step("P và H đọc", () => ({ P: read("P", "local", "pref:density"),
          H: read("H", "local", "pref:density") }));
      } else if (id === "new-document") {
        step("AF ghi session, A cũ đang là người nhận", () =>
          lab.set(c.AF, "session", "lesson:step", "step-2"));
        step("Thay tài liệu A, giữ cùng cây tab trong mô hình", () => {
          const old = c.A;
          lab.detach(old);
          c.A = lab.attach(context({ ...old, url: "https://study.example.test/lesson?again=1" }));
          return read("A", "session", "lesson:step");
        });
        step("Phát hàng đợi nhắm A cũ", () => lab.flush());
      } else if (id === "copy-session") {
        step("A có bước 2", () => lab.set(c.A, "session", "lesson:step", "step-2"));
        step("Sao chép đúng một vùng fixture sang B", () => lab.copyFixtureSession(c.A, c.B));
        step("B chuyển bước 3", () => lab.set(c.B, "session", "lesson:step", "step-3"));
        step("Đọc hai bản", () => ({ A: read("A", "session", "lesson:step"),
          B: read("B", "session", "lesson:step") }));
      } else if (id === "partitioned") {
        step("WA ghi dưới site token A", () => lab.set(c.WA, "local", "pref:density", "compact"));
        step("Hai nơi đọc", () => ({ WA2: read("WA2", "local", "pref:density"),
          WB: read("WB", "local", "pref:density") }));
        step("WB chọn mặc định riêng của nơi B", () =>
          lab.set(c.WB, "local", "pref:density", "comfortable"));
        step("WA không đổi", () => read("WA", "local", "pref:density"));
      } else if (id === "denied") {
        step("D thử ghi trong mô hình", () => lab.set(c.D, "local", "pref:density", "compact"));
        step("D và O đọc", () => ({ D: read("D", "local", "pref:density"),
          O: read("O", "session", "lesson:step") }));
        step("A vẫn thiếu, không có thao tác bù xuyên vùng", () => read("A", "local", "pref:density"));
      } else if (id === "events") {
        step("Ghi giá trị mới", () => lab.set(c.A, "local", "pref:density", "compact"));
        step("Ghi y hệt", () => lab.set(c.A, "local", "pref:density", "compact"));
        step("Thông báo chưa tự phát", () => ({ A: lab.inbox(c.A).length,
          B: lab.inbox(c.B).length, queued: lab.queue.length }));
        step("Phát một lượt", () => lab.flush());
        step("A và B xem hộp nhận", () => ({ A: lab.inbox(c.A), B: lab.inbox(c.B) }));
      }
      return { lab, c, steps };
    }
    function runChecks() {
      let assertions = 0;
      const assert = (condition, message) => {
        assertions += 1;
        if (!condition) throw new Error(message);
      };
      const value = (lab, ctx, kind, key, expected, label) => {
        const got = lab.get(ctx, kind, key);
        assert(got.kind === "value" && got.value === expected, label);
      };
      const missing = (lab, ctx, kind, key, label) =>
        assert(lab.get(ctx, kind, key).kind === "missing", label);
      const throws = (action, label) => {
        let failed = false;
        try { action(); } catch (error) { failed = error instanceof TypeError; }
        assert(failed, label);
      };
      assert(fixtureOrigin("https://study.example.test:443/a") ===
        fixtureOrigin("https://study.example.test/b?q=1#part"), "Đường dẫn/cổng mặc định");
      assert(fixtureOrigin("https://study.example.test:8443/a") !==
        fixtureOrigin("https://study.example.test/a"), "Cổng khác");
      assert(fixtureOrigin("http://study.example.test/a") !==
        fixtureOrigin("https://study.example.test/a"), "Scheme khác");
      throws(() => fixtureOrigin("file:///lesson"), "Không nhận file URL");
      throws(() => fixtureOrigin("https://example.com/"), "Chỉ URL tổng hợp");
      {
        const { lab, c } = world();
        missing(lab, c.A, "local", "pref:density", "Khởi đầu thiếu");
        assert(lab.local.size === 0, "Đọc không tạo vùng");
        assert(lab.set(c.A, "local", "pref:density", "compact").queued === 2, "Hai người nhận local");
        value(lab, c.AF, "local", "pref:density", "compact", "AF cùng local");
        value(lab, c.B, "local", "pref:density", "compact", "B cùng local");
        missing(lab, c.P, "local", "pref:density", "Cổng khác không chung");
        missing(lab, c.H, "local", "pref:density", "HTTP không chung");
        assert(lab.inbox(c.B).length === 0, "Chưa flush");
        assert(lab.set(c.A, "local", "pref:density", "compact").kind === "unchanged", "Ghi không đổi");
        assert(lab.queue.length === 2, "Không thêm thông báo");
        assert(lab.flush().delivered === 2, "Phát hai thông báo");
        assert(lab.inbox(c.A).length === 0, "Người ghi không tự nhận");
        assert(lab.inbox(c.B)[0].oldValue === null, "Giá trị cũ null");
        assert(lab.inbox(c.B)[0].newValue === "compact", "Giá trị mới");
        assert(lab.inbox(c.P).length === 0, "Không phát sang origin khác");
        assert(lab.flush().delivered === 0, "Flush rỗng");
        assert(lab.remove(c.B, "local", "pref:density").queued === 2, "Remove thông báo người khác");
        missing(lab, c.A, "local", "pref:density", "Remove đúng vùng");
        assert(lab.remove(c.B, "local", "pref:density").kind === "unchanged", "Remove vắng không đổi");
      }
      {
        const { lab, c } = world();
        assert(lab.set(c.A, "session", "lesson:step", "step-2").queued === 1, "Một người nhận session");
        value(lab, c.AF, "session", "lesson:step", "step-2", "AF cùng cây tab");
        missing(lab, c.B, "session", "lesson:step", "B độc lập");
        missing(lab, c.A, "local", "lesson:step", "Local và session riêng");
        assert(lab.flush().delivered === 1, "Chỉ AF nhận session");
        assert(lab.inbox(c.B).length === 0, "B không nhận session");
        lab.copyFixtureSession(c.A, c.B);
        value(lab, c.B, "session", "lesson:step", "step-2", "B có bản sao");
        lab.set(c.B, "session", "lesson:step", "step-3");
        value(lab, c.A, "session", "lesson:step", "step-2", "A không theo B");
        value(lab, c.B, "session", "lesson:step", "step-3", "B tự đổi");
        throws(() => lab.copyFixtureSession(c.A, c.B), "Không đè đích đã tạo");
      }
      {
        const { lab, c } = world();
        lab.set(c.AF, "session", "lesson:step", "step-2");
        const old = c.A;
        lab.detach(old);
        c.A = lab.attach(context({ ...old, url: "https://study.example.test/again" }));
        value(lab, c.A, "session", "lesson:step", "step-2", "Tài liệu mới cùng phiên");
        throws(() => lab.get(old, "session", "lesson:step"), "Không dùng tài liệu cũ");
        assert(lab.flush().dropped === 1, "Bỏ thông báo cho tài liệu cũ");
        assert(lab.inbox(c.A).length === 0, "Không chuyển nhầm callback");
      }
      {
        const { lab, c } = world();
        assert(lab.set(c.WA, "local", "pref:density", "compact").queued === 1, "Cùng phân vùng có một người nhận");
        value(lab, c.WA2, "local", "pref:density", "compact", "WA2 chung phân vùng");
        missing(lab, c.WB, "local", "pref:density", "WB phân vùng khác");
        lab.set(c.WB, "local", "pref:density", "comfortable");
        value(lab, c.WA, "local", "pref:density", "compact", "WA không đổi theo WB");
        value(lab, c.WB, "local", "pref:density", "comfortable", "WB có giá trị riêng");
        assert(lab.flush().delivered === 1, "Thông báo không qua phân vùng");
        assert(lab.inbox(c.WB).length === 0, "WB không tự nhận");
        missing(lab, c.WA2, "session", "lesson:step", "Session chưa có");
        lab.set(c.WA, "session", "lesson:step", "step-2");
        missing(lab, c.WA2, "session", "lesson:step", "Cùng site nhưng cây tab khác");
      }
      {
        const { lab, c } = world();
        assert(lab.get(c.D, "local", "pref:density").reason === "policy", "Blocked không phải missing");
        assert(lab.set(c.D, "local", "pref:density", "compact").kind === "blocked", "Không ghi khi chặn");
        assert(lab.get(c.O, "session", "lesson:step").reason === "opaque", "Opaque riêng");
        assert(lab.local.size === 0 && lab.session.size === 0, "Không tạo vùng chặn");
        assert(lab.queue.length === 0, "Không xếp sự kiện chặn");
        throws(() => lab.set(c.A, "local", "pref:density", 1), "Chỉ chuỗi");
        throws(() => lab.set(c.A, "local", "pref:density", "x".repeat(81)), "Value hữu hạn");
        throws(() => lab.get(c.A, "local", "unknown"), "Key ngoài fixture");
        throws(() => lab.get(c.A, "other", "pref:density"), "Loại vùng sai");
      }
      for (const id of CASE_IDS) {
        const state = scenario(id);
        for (const item of state.steps) item.action();
        assert(state.steps.length >= 2 && state.steps.length <= 5, "Ca hữu hạn: " + id);
      }
      return { status: "PASS", assertions, scenarios: CASE_IDS.length,
        evidence: "Chỉ ScopeLab trong RAM; không kiểm chứng storage trình duyệt" };
    }
    // MODEL END
    function mount(doc) {
      const select = doc.getElementById("case");
      const start = doc.getElementById("start");
      const next = doc.getElementById("next");
      const checks = doc.getElementById("checks");
      const status = doc.getElementById("status");
      const output = doc.getElementById("output");
      const testOutput = doc.getElementById("test-output");
      if ([select, start, next, checks, status, output, testOutput].some(node => !node)) {
        return { mounted: false, reason: "Thiếu phần tử demo" };
      }
      let state = null;
      let index = 0;
      let history = [];
      function render() {
        const snapshots = state
          ? Object.values(state.c).map(ctx => state.lab.snapshot(ctx)) : [];
        output.textContent = JSON.stringify({ history, snapshots }, null, 2);
        next.disabled = !state || index >= state.steps.length;
      }
      function begin() {
        try {
          state = scenario(select.value);
          index = 0;
          history = [];
          status.textContent = "Thế giới RAM mới. Chưa thao tác dữ liệu.";
        } catch (error) {
          state = null;
          history = [];
          status.textContent = "Không tạo ca: " + error.message;
        }
        render();
      }
      function advance() {
        if (!state || index >= state.steps.length) return;
        const item = state.steps[index];
        try {
          const result = item.action();
          history.push({ step: index + 1, label: item.label, result });
          index += 1;
          status.textContent = index === state.steps.length
            ? "Hoàn tất ca mô hình. Có thể tạo thế giới RAM mới."
            : "Đã chạy bước " + index + "/" + state.steps.length + ".";
        } catch (error) {
          history.push({ step: index + 1, error: error.message });
          index = state.steps.length;
          status.textContent = "Ca dừng vì lỗi mô hình; không thao tác dữ liệu thật.";
        }
        render();
      }
      function changed() {
        state = null;
        history = [];
        status.textContent = "Đã đổi ca. Hãy tạo thế giới RAM mới.";
        render();
      }
      function check() {
        try { testOutput.textContent = JSON.stringify(runChecks(), null, 2); }
        catch (error) { testOutput.textContent = "FAIL: " + error.message; }
      }
      start.addEventListener("click", begin);
      next.addEventListener("click", advance);
      select.addEventListener("change", changed);
      checks.addEventListener("click", check);
      return { mounted: true, dispose() {
        start.removeEventListener("click", begin);
        next.removeEventListener("click", advance);
        select.removeEventListener("change", changed);
        checks.removeEventListener("click", check);
        state = null;
        history = [];
        next.disabled = true;
      } };
    }
    globalThis.scopeLesson = Object.freeze({ ScopeLab, context, fixtureOrigin,
      world, scenario, runChecks, mount, CASE_IDS });
    if (typeof document !== "undefined") mount(document);
  })();
  </script>
</body>
</html>
```

### 4.4. Kết quả nên thấy khi bấm từng bước

Chạy `session-tabs`. Bước đầu A ghi `lesson:step`. Trong snapshot, A và AF có `value: step-2`, B là `missing`. Trước bước phát, `notifications` vẫn bằng 0. Sau phát, AF có một thông báo; A và B vẫn không có. Như vậy **đọc giá trị** và **nhận thông báo** là hai quan sát độc lập.

Chạy `partitioned`. Sau WA ghi, WA2 đọc `compact`, WB đọc `missing`. Sau WB chọn `comfortable`, WA vẫn `compact`. Một lập trình viên nhìn nhầm `origin` của WA và WB rồi kết luận “trình duyệt làm mất dữ liệu” đã bỏ qua site token trong hợp đồng mô phỏng. Ngược lại, kết quả demo cũng không cho phép khẳng định trình duyệt thật của bạn đang có đúng chính sách đó.

Chạy `new-document`. AF ghi khiến hàng đợi có một mục nhắm A cũ. Thay A bằng object mới cùng mã `A`, dữ liệu phiên của mô hình vẫn còn. Khi phát, `dropped` bằng 1 và inbox A mới rỗng. Đây là phép thử quyền sở hữu callback, không phải mô phỏng chi tiết BFCache hay thuật toán task của trình duyệt.

### 4.5. Ba quyết định thiết kế cần giữ

1. **Chặn trước khi chọn vùng:** nếu policy hoặc opaque ngăn truy cập, không tạo Map “tạm” dưới một khóa đặc biệt rồi để các ngữ cảnh bị chặn dùng chung. UI nhận `blocked` rõ ràng.
2. **Tách session theo cây tab:** `id` của tài liệu không nằm trong khóa session, nhưng `top` có. Thay tài liệu trong cùng fixture phiên không đồng nghĩa tạo vùng mới; đổi cây tab thì vùng khác.
3. **Theo dõi tài liệu nhận bằng object:** thông báo chờ không tự chuyển sang đối tượng mới có cùng tên. Đây là mẫu chống callback cũ cập nhật view mới, có ích cả ngoài bài toán storage.

Cả ba quyết định đều phục vụ hợp đồng ví dụ. Đừng bê `resolve()` vào ứng dụng để “tính khóa thật”; trình duyệt quản lý vùng lưu trữ thật và không cho ứng dụng tùy ý chọn top-level site nhằm đọc dữ liệu nơi khác.

## 5. Đọc mô hình như một hợp đồng, không như bản sao trình duyệt

### 5.1. Vì sao `resolve()` không trả Map ngay?

`resolve()` có thể trả `blocked`. Đường thành công có cả `bank` và `key`, nhưng đường chặn không có. Nhờ đó mọi phương thức dữ liệu đi qua một nơi chọn phạm vi thống nhất. `get()` không đoán rằng key vắng đồng nghĩa bị cấm; `set()` không tự tạo vùng dự phòng.

Các trạng thái có thông tin khác nhau:

| Trạng thái | Giao diện có thể nói | Không nên suy ra |
| --- | --- | --- |
| `value` | Đã có tùy chọn trong vùng hiện tại | Tùy chọn sẽ tồn tại vĩnh viễn |
| `missing` | Dùng mặc định cho nơi này | Người dùng chưa từng chọn ở nơi nào khác |
| `blocked` | Không lưu được trong ngữ cảnh này | Cần tìm đường sang vùng khác |
| `unchanged` | Không có thay đổi dữ liệu mô hình | Người dùng không tương tác |
| Ngoại lệ đầu vào | Đề bài hoặc mã gọi sai | Chính sách trình duyệt thật từ chối |

Một lỗi `TypeError` của `ScopeLab` là lỗi hợp đồng fixture. Nó không phải `SecurityError` hay `QuotaExceededError` thật. Bài cố ý không giả mạo các tên ngoại lệ ấy để tránh tạo bằng chứng sai.

### 5.2. Thông báo của mô hình so với `storage` event

Web Storage có thông báo cho các đối tượng tương ứng ở tài liệu khác; với session còn có ràng buộc cây ngữ cảnh cấp cao nhất. Ghi không đổi dữ liệu không nên được dùng như cách phát tín hiệu. Sự kiện được xếp task, không phải callback đồng bộ trong `setItem()`. Không coi localStorage là khóa giao dịch liên tab; chuẩn nhắc tác giả không dựa vào locking. [HTML: Storage interface](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface).

Mô hình chỉ giữ vài quan sát cần cho bài:

- Người ghi không tự nhận.
- Peer phải giải ra cùng vùng theo chính sách fixture.
- Có bước cập nhật dữ liệu trước bước phát thông báo.
- Thông báo có old/new value và URL tổng hợp của nguồn.

Mô hình **không** phát `StorageEvent`, không dựng `storageArea`, không mô phỏng mọi task source, agent cluster, trạng thái fully active, event loop hoặc thứ tự liên tiến trình. `flush()` là nút điều khiển bài tập. Nếu cần listener thật trong sản phẩm, phải kiểm thử ngữ cảnh và thời điểm thật riêng; nút này không phải polyfill.

Một thông báo cũng không phải xác nhận bản ghi nghiệp vụ đã lưu an toàn. Trong bài chỉ có tùy chọn hiển thị nhỏ. Với dữ liệu quan trọng, quyết định đồng bộ và xung đột phải được thiết kế riêng, không xây trên giả định “vừa nhận storage event thì không ai khác đang ghi”.

### 5.3. Vì sao có cả giới hạn và kiểm tra trước mutation?

Mọi ca chỉ có ít thao tác. Tuy vậy, mô hình vẫn chặn dữ liệu ngoài hợp đồng. Nếu hàng đợi vượt giới hạn fixture, thao tác lỗi **trước** khi đổi Map; như vậy kiểm tra có thể khẳng định không có nửa thao tác âm thầm.

Giới hạn 80 đếm `String.length`, tức đơn vị mã UTF-16, không phải số byte lưu trữ thật. Ba khóa cho phép khiến giới hạn tám key chủ yếu là hàng rào thiết kế dự phòng. Không lấy các con số này làm dung lượng trình duyệt, không dùng chúng để ước lượng có thể lưu bao nhiêu tài liệu.

`inbox()` trả bản sao record. Test hoặc UI sửa bản sao đó không thay lịch sử nội bộ. Phần render chỉ dùng `textContent`, không diễn giải dữ liệu thành HTML. Các chi tiết này làm mô hình dễ kiểm tra mà không cần đọc hay chỉnh dữ liệu thật.

## 6. Chọn trải nghiệm khi không có vùng dữ liệu

### 6.1. Dùng mặc định có giải thích, không lặp yêu cầu

Với mật độ giao diện, có thể giữ lựa chọn của lần dùng hiện tại trong RAM. Thông điệp cần đúng sự thật: “Đang dùng lựa chọn cho trang này; chưa lưu cho lần sau.” Không cần làm người học mất khả năng dùng giao diện vì một tối ưu lưu trữ bị chặn.

Hàm dưới là controller thuần, nhận adapter từ bên ngoài. Nó **không** tự truy cập Window hoặc storage thật. Adapter mô hình có `get()` và `set()` theo hợp đồng trên. Nếu sản phẩm có adapter thật, phần lấy `window.localStorage` cũng phải nằm trong xử lý lỗi riêng của adapter; sự tồn tại của thuộc tính không chứng minh thao tác sẽ thành công.

```js
function createDensityController(adapter) {
  const allowed = new Set(["comfortable", "compact"]);
  let density = "comfortable";
  let persistence = "not-read";
  const view = () => ({ density, persistence });
  return {
    load() {
      try {
        const result = adapter.get();
        if (result.kind === "value" && allowed.has(result.value)) {
          density = result.value;
          persistence = "read-current-area";
        } else {
          persistence = result.kind === "blocked" ? "memory-only" : "default";
        }
      } catch {
        persistence = "memory-only";
      }
      return view();
    },
    choose(next) {
      if (!allowed.has(next)) throw new TypeError("Mật độ ngoài hợp đồng");
      density = next;
      try {
        const result = adapter.set(next);
        persistence = result.kind === "changed" || result.kind === "unchanged"
          ? "saved-current-area" : "memory-only";
      } catch {
        persistence = "memory-only";
      }
      return view();
    },
    view
  };
}
// Ví dụ kết nối sau khi đã chạy script của demo, chỉ dùng Map fixture:
const { lab, c } = scopeLesson.world();
const controller = createDensityController({
  get: () => lab.get(c.D, "local", "pref:density"),
  set: value => lab.set(c.D, "local", "pref:density", value)
});
console.log(controller.load());
console.log(controller.choose("compact"));
// density: compact, persistence: memory-only; người dùng vẫn dùng được lựa chọn.
```

Cụm `saved-current-area` chỉ mô tả kết quả adapter ngay lúc gọi. Nó không có nghĩa đã đồng bộ qua mọi tab, xuyên site, qua thiết bị hay qua tài khoản. Trong UI thực tế nên chọn câu từ khiêm tốn tương tự, không hiện dấu “đã sao lưu” cho một lần `setItem()`.

### 6.2. Đổi môi trường triển khai là một thay đổi dữ liệu

Một ứng dụng chuyển từ HTTP sang HTTPS, từ host cũ sang host mới hoặc sang cổng phát triển khác có thể nhìn thấy vùng dữ liệu khác. Vì thế không nên báo “dữ liệu hỏng” chỉ vì giá trị vắng. Bản phát hành cần có quyết định sản phẩm: dữ liệu nào chỉ là tùy chọn có thể mặc định lại, dữ liệu nào cần quy trình chuyển có chủ đích và đồng ý phù hợp.

Bài không triển khai chuyển dữ liệu xuyên origin. Với tùy chọn mật độ, mặc định lại là đủ. Không dựng kênh trung gian để nối vùng bị phân tách, không thử đọc các nơi người dùng từng truy cập. Phân vùng là ranh giới cần tôn trọng, không phải lỗi cần tìm cách lách.

### 6.3. Không dùng prefix như ranh giới quyền

Đặt key `course-a:pref` và `course-b:pref` giúp tránh va chạm tên, nhưng không biến chúng thành hai vùng bảo mật. Nếu hai phần ứng dụng thực sự cần không tin cậy nhau, việc chỉ đổi đường dẫn hoặc key prefix không đáp ứng yêu cầu ấy. Cần thiết kế ranh giới triển khai và quyền riêng của sản phẩm, không dựa vào quy ước chuỗi.

Trong demo, `pref:density` và `lesson:step` là hai tên để đọc log dễ hơn. Quyền đọc đến từ ngữ cảnh đã xác minh và vùng giải được; không đến từ dấu hai chấm trong tên khóa.

## 7. Ma trận kiểm chứng và giới hạn bằng chứng

### 7.1. Kiểm tra nào trả lời câu hỏi nào?

| Kiểm tra | Dữ kiện quan sát | Kết luận được phép |
| --- | --- | --- |
| Phân tích URL tổng hợp | origin chuẩn hóa | Phép so URL HTTP(S) của fixture đúng như dự kiến |
| `runChecks()` | Trạng thái Map, queue, inbox | Mô hình đáp ứng các ca đã công bố |
| Chạy tám ca từng bước | Snapshot hữu hạn | UI mô hình thể hiện các trạng thái đó |
| DOM shim kiểm controller | textContent, disabled, listener | Logic nối view có hành vi được kiểm tra |
| Đối chiếu chuẩn và tài liệu nhà cung cấp | Định nghĩa, phạm vi, lưu ý | Cách diễn giải có căn cứ, không phải đo tương thích |
| Chưa chạy hai tab/iframe thật | Không có bằng chứng runtime native | Không kết luận hành vi native đã PASS |

Không có ca nào đụng mạng, storage thật hoặc dữ liệu có sẵn trong trình duyệt. Test `new-document` chỉ thay object trong RAM; test `copy-session` chỉ copy một `Map`. Hai test này không xác nhận reload, opener, BFCache hay session restoration thật.

### 7.2. Chạy harness được công bố

Sau khi mở trang demo, bấm **Chạy kiểm tra mô hình**. Hàm `scopeLesson.runChecks()` cũng có thể được gọi trong môi trường JavaScript có `URL`, `Map`, `Set` sau khi nạp phần script. Nó trả số assertion thực sự chạy và tám scenario, hoặc ném lỗi tại assertion đầu tiên sai.

Bằng chứng khi soạn bài trên Node v24.24.0: harness công bố chạy **64 assertions / 8 scenario PASS**; kiểm tra bổ sung có **36 assertions core** và **22 assertions DOM shim PASS**. Bảy khối JavaScript và script HTML được parse; các đoạn chạy được, gồm năm lời giải, đã thực thi không lỗi. Guard phát hiện truy cập API storage/mạng thật ghi nhận **0 lần**. DOM shim chỉ kiểm logic gắn view, không kiểm rendering, bàn phím hoặc công nghệ hỗ trợ.

**Rà soát độc lập Phase 2:** chạy lại harness từ đúng mã đã lưu được **64 assertions / 8 scenario PASS** trên Node v24.24.0. Kiểm tra bổ sung có **53 assertions** về chuẩn hóa URL tổng hợp, giá trị rỗng, thao tác không đổi, phạm vi local/session, snapshot session, bản sao inbox, tài liệu cũ, vùng chặn và controller; **48 assertions DOM/event-shim** đi qua tám ca, lỗi chọn ca, kết quả kiểm tra và cleanup listener. Cả **20 assertions của năm lời giải** đều chạy qua; bảy khối JavaScript và một script HTML được parse. Guard truy cập storage/mạng ghi nhận **0 lần**. Các con số này thuộc lần rà soát riêng, không phải tổng cộng dồn hay phép đo trình duyệt native.

Các nguồn HTML, URL, Storage, Privacy CG và tài liệu WebKit bên dưới được đối chiếu độc lập ngày **17-12-2026**. Việc đối chiếu xác nhận cách phân biệt tầng khái niệm và giới hạn của mô hình; không nâng các nhánh fixture thành chính sách bảo đảm cho mọi engine hoặc phiên bản.

Không tăng số ca bằng vòng lặp tải lớn. Nếu sửa một nhánh, thêm một ca nhỏ có kết quả dự kiến rõ ràng. Ví dụ, muốn kiểm tra notification remove: A ghi, phát hết; B remove; trước phát mới, hộp A chưa có thông báo remove; sau phát, thông báo A có `newValue: null`. Chỉ cần một lần ghi và một lần xóa trong RAM.

### 7.3. Kế hoạch native riêng, chưa thực thi trong bài

Một lần kiểm tra tích hợp thật, nếu dự án yêu cầu và được cho phép, phải dùng môi trường thử do dự án sở hữu, dữ liệu tổng hợp, hồ sơ không có dữ liệu thật và phạm vi rõ ràng. Biên bản cần ghi engine/version, cấu hình riêng tư, trang cấp cao nhất hay nội dung nhúng, thao tác tạo tab và hành vi khôi phục cụ thể. Không dùng ca này để dò trạng thái của người khác hoặc cố mở ranh giới đã bị chặn.

Trong phạm vi bài hiện tại, native `localStorage`/`sessionStorage`, `StorageEvent`, tab/iframe, chính sách partition, private mode, opener, reload/restore, quota/eviction, bàn phím và công nghệ hỗ trợ đều **chưa được chạy kiểm thử**. Chuẩn và mô hình cùng quan trọng nhưng không thay thế bằng chứng tích hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa phù hợp |
| --- | --- | --- |
| Hai đường dẫn bị coi là hai kho | Nhầm tổ chức URL với ranh giới origin | So origin đã chuẩn hóa; dùng prefix chỉ để tổ chức tên |
| Cổng phát triển mới không thấy mật độ cũ | Chỉ so hostname | Xem scheme, host, cổng hiệu lực và chấp nhận mặc định nơi mới |
| Hai tab làm bài giành bước hiện tại | Chọn vùng dùng chung cho state riêng phiên | Đặt yêu cầu phiên trước; kiểm session ở cây tab độc lập |
| Tài liệu con cùng tab bị xem như tab độc lập | Chỉ đếm số Document | Phân biệt id tài liệu và cây ngữ cảnh cấp cao nhất |
| Bản sao session được gọi là đồng bộ | Chỉ kiểm giá trị ban đầu | Sửa B sau copy rồi kiểm A không đổi |
| Widget cùng origin bị kỳ vọng dùng chung ở mọi nơi | Bỏ qua ngữ cảnh nhúng/chính sách | Cho phép dữ liệu mặc định hoặc riêng vùng, không nối xuyên ranh giới |
| Bị chặn nhưng UI báo dữ liệu vắng | Gộp lỗi truy cập và key thiếu | Adapter phân biệt blocked/missing; giữ lựa chọn trong RAM |
| Đổi URL rồi kiểm tra opaque bằng chuỗi null | Dùng serialize như danh tính tổng quát | Không gom opaque origin; fixture chặn riêng, không cấp vùng chung |
| Writer chờ tự nhận thông báo | Dùng notification để cập nhật chính view ghi | Cập nhật view từ kết quả lệnh; peer nhận thông báo riêng |
| Callback cũ chạy trên tài liệu mới cùng id | So chuỗi id thay vì vòng đời object | Gắn token/object thế hệ và bỏ callback đã hết chủ sở hữu |
| `ScopeLab` PASS được báo là native PASS | Lẫn nguồn bằng chứng | Ghi Map/Node/shim riêng, đánh dấu native chưa kiểm thử |
| Local được mô tả như backup hoặc session như xóa an toàn | Đồng nhất phạm vi với bảo đảm lưu/xóa | Thiết kế phục hồi và bảo mật riêng; không dùng lời hứa vượt API |

Khi tìm lỗi, bắt đầu từ **một quan sát**. “B đọc missing” là dữ kiện; “storage hỏng” là giả thuyết. Hãy liệt kê origin, cây tab, chính sách và loại vùng của fixture rồi mới đổi mã. Cách này tránh sửa một lớp để che nhầm lẫn ở lớp khác.

## Bài thực hành

Các bài độc lập, dùng lại thế giới mới từ `scopeLesson.world()`. Không thay URL thành địa chỉ thật, không đọc storage thật và không tăng quy mô fixture. Làm đề trước, mở đáp án sau.

### Bài 1. Lập bảng trước khi chạy

A ghi `pref:density = compact` vào local và `lesson:step = step-2` vào session. Dự đoán hai kết quả của AF, B và P. Sau đó viết sáu assertion, không chỉ `console.log`.

**Đầu ra:** bảng 3 × 2 và đoạn kiểm tra có thông điệp lỗi riêng cho từng ô.

### Bài 2. Chứng minh bản sao không phải liên kết

Trong một thế giới mới, A ghi bước 2; copy đúng một vùng fixture sang B; B chuyển bước 3. Kiểm tra A vẫn bước 2 và B bước 3. Tiếp đó A chuyển bước 4; dự đoán B trước khi đọc.

**Đầu ra:** ba assertion về giá trị và một giải thích vì sao không dùng đồng nhất object `Map` để sao chép.

### Bài 3. Không gán callback cũ cho view mới

Dùng A và AF. AF ghi session để xếp thông báo cho A. Detach A, attach tài liệu thay thế cùng id/cây tab, rồi flush. Kiểm tra dữ liệu đọc được nhưng thông báo cũ bị bỏ, không được chuyển nhầm.

**Đầu ra:** ba assertion về dữ liệu, `dropped` và inbox mới. Không sửa thuật toán bằng cách xóa toàn bộ session.

### Bài 4. Adapter từ chối nhưng lựa chọn vẫn dùng được

Dùng `createDensityController()` với adapter của D, sau đó với adapter ném lỗi khi set. Trong cả hai ca, chọn `compact` vẫn giữ density trong RAM và báo `memory-only`. Mỗi ca có controller riêng.

**Đầu ra:** bốn assertion và câu thông báo người dùng không hứa đã lưu cho lần sau.

### Bài 5. Phân vùng và thông báo

WA ghi mật độ local; WA2 và WB đọc. Phát thông báo. Kiểm tra WA2 có giá trị và một thông báo, WB thiếu và không có thông báo. Không viết cơ chế lấy giá trị WA từ WB.

**Đầu ra:** bốn assertion và một câu giải thích site token trong mô hình khác gì top-level site do trình duyệt quản lý.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 và phần giải thích</summary>

Các đoạn bên dưới chạy riêng sau script demo. Hàm `ok` dùng chung ý tưởng nhưng mỗi bài có thể đặt trong scope riêng như dưới. Không có assertion native.

**Bài 1:** AF có cả hai giá trị. B có local nhưng thiếu session. P thiếu cả hai vì origin cổng khác; cùng `top` không xóa ranh giới origin.

```js
{
  const { lab, c } = scopeLesson.world();
  const ok = (test, label) => { if (!test) throw new Error(label); };
  const got = (who, kind, key) => lab.get(c[who], kind, key);
  lab.set(c.A, "local", "pref:density", "compact");
  lab.set(c.A, "session", "lesson:step", "step-2");
  ok(got("AF", "local", "pref:density").value === "compact", "AF local");
  ok(got("AF", "session", "lesson:step").value === "step-2", "AF session");
  ok(got("B", "local", "pref:density").value === "compact", "B local");
  ok(got("B", "session", "lesson:step").kind === "missing", "B session");
  ok(got("P", "local", "pref:density").kind === "missing", "P local");
  ok(got("P", "session", "lesson:step").kind === "missing", "P session");
}
```

**Bài 2:** Gán cùng một `Map` cho hai khóa sẽ khiến hai bên sửa chung; `new Map(source)` tạo bản sao các cặp chuỗi của fixture. Đây không phải bài toán deep clone object tùy ý vì value chỉ là chuỗi.

```js
{
  const { lab, c } = scopeLesson.world();
  const ok = (test, label) => { if (!test) throw new Error(label); };
  lab.set(c.A, "session", "lesson:step", "step-2");
  lab.copyFixtureSession(c.A, c.B);
  lab.set(c.B, "session", "lesson:step", "step-3");
  ok(lab.get(c.A, "session", "lesson:step").value === "step-2", "A giữ bước 2");
  ok(lab.get(c.B, "session", "lesson:step").value === "step-3", "B bước 3");
  lab.set(c.A, "session", "lesson:step", "step-4");
  ok(lab.get(c.B, "session", "lesson:step").value === "step-3", "B không theo A");
}
```

**Bài 3:** Session thuộc khóa vùng của cây tab mô hình, không thuộc inbox của object A. Bỏ callback cũ không cần xóa dữ liệu.

```js
{
  const { lab, c } = scopeLesson.world();
  const ok = (test, label) => { if (!test) throw new Error(label); };
  lab.set(c.AF, "session", "lesson:step", "step-2");
  const old = c.A;
  lab.detach(old);
  const replacement = lab.attach(scopeLesson.context({
    ...old, url: "https://study.example.test/replacement"
  }));
  ok(lab.get(replacement, "session", "lesson:step").value === "step-2", "Session còn");
  ok(lab.flush().dropped === 1, "Bỏ callback cũ");
  ok(lab.inbox(replacement).length === 0, "View mới không nhận nhầm");
}
```

**Bài 4:** Hai adapter khác nhau nhưng cùng chính sách UI. Không lặp yêu cầu quyền, không thay storage khác để lách từ chối. Thông báo gợi ý: “Đang dùng mật độ gọn trong trang này; chưa lưu cho lần sau.”

```js
{
  const { lab, c } = scopeLesson.world();
  const ok = (test, label) => { if (!test) throw new Error(label); };
  const blocked = createDensityController({
    get: () => lab.get(c.D, "local", "pref:density"),
    set: value => lab.set(c.D, "local", "pref:density", value)
  });
  const broken = createDensityController({
    get: () => ({ kind: "missing" }),
    set: () => { throw new Error("Lỗi adapter giả định"); }
  });
  const a = blocked.choose("compact");
  const b = broken.choose("compact");
  ok(a.density === "compact", "Blocked vẫn dùng compact");
  ok(a.persistence === "memory-only", "Blocked chỉ RAM");
  ok(b.density === "compact", "Lỗi set vẫn dùng compact");
  ok(b.persistence === "memory-only", "Lỗi set chỉ RAM");
}
```

**Bài 5:** Site token là dữ kiện đề bài, không phải khóa do ứng dụng được quyền đặt cho trình duyệt. WA2 cùng vùng local mô hình; WB khác vùng. Không có “đồng bộ cho tiện” xuyên ranh giới.

```js
{
  const { lab, c } = scopeLesson.world();
  const ok = (test, label) => { if (!test) throw new Error(label); };
  lab.set(c.WA, "local", "pref:density", "compact");
  lab.flush();
  ok(lab.get(c.WA2, "local", "pref:density").value === "compact", "WA2 đọc được");
  ok(lab.inbox(c.WA2).length === 1, "WA2 nhận");
  ok(lab.get(c.WB, "local", "pref:density").kind === "missing", "WB riêng vùng");
  ok(lab.inbox(c.WB).length === 0, "WB không nhận");
}
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `/lesson` và `/outline` không tự trở thành hai vùng local độc lập?
2. AF cùng tab với A nhưng P cũng cùng `top`; vì sao hai tài liệu này đọc session khác nhau?
3. Hai tab cùng có `step-2` lúc đầu có chứng minh chúng dùng chung một session không?
4. `blocked` khác `missing` thế nào đối với câu thông báo giao diện?
5. Vì sao mô hình không tính site bằng cách lấy hai nhãn cuối của hostname?
6. Chạy `runChecks()` PASS cho phép báo điều gì và chưa cho phép báo điều gì?

<details>
<summary>Mở đáp án Câu 1–6 và phần giải thích</summary>

1. Đường dẫn tổ chức tài nguyên, không tự đặt ranh giới origin. Trong fixture HTTP(S), cần so origin chuẩn hóa. Prefix key cũng chỉ là quy ước tổ chức.
2. Phiên mô hình cần cả cây tab lẫn vùng origin/chính sách. AF cùng origin và cây tab với A; P khác cổng nên khác origin. Cùng một trục không bù được trục còn lại.
3. Không. Có thể là hai bản sao khởi đầu hoặc hai giá trị được đặt độc lập. Sửa một bên rồi quan sát bên kia mới kiểm được giả thuyết dùng chung của mô hình.
4. `missing` có thể dùng mặc định cho vùng đọc được. `blocked` cần thể hiện không lưu/đọc được ở ngữ cảnh này, trong khi lựa chọn hiện tại vẫn có thể giữ trong RAM. Cả hai không là lý do đọc xuyên vùng.
5. Khái niệm site liên quan quy tắc chuẩn hóa, public suffix và ngữ cảnh; cách cắt chuỗi sơ sài không tổng quát. Bài không cần triển khai thuật toán ấy, nên cấp site token cố định và công bố giới hạn rõ ràng.
6. Cho phép nói các assertion của mô hình thuần RAM đã chạy thành công trong môi trường ghi nhận. Chưa xác nhận chính sách native, thời hạn lưu, opener/reload/restore, quota, trình đọc màn hình, hay tính tương thích của các trình duyệt khác.

</details>

## Checklist trước khi xuất bản

- [ ] Với mỗi dữ liệu, ghi rõ cần dùng chung hay riêng phiên trước khi chọn local hoặc session.
- [ ] Chạy năm cặp URL đầu bài và đối chiếu đúng chuỗi kết quả true, true, false, false, false.
- [ ] Ca denied trả blocked cho D/O, không tạo vùng và không chuyển sang dùng chung một khóa null.
- [ ] Ca session-tabs cho AF đọc step-2, còn B là missing dù cùng origin với A.
- [ ] Kiểm tra thao tác local không tạo hoặc thay đổi Map session và ngược lại.
- [ ] Ca copy-session cho A giữ step-2 sau khi B chuyển step-3; không gán chung Map.
- [ ] Ca partitioned cho WA2 đọc compact, WB missing; ghi chú site token chỉ là dữ kiện mô hình.
- [ ] Controller của D giữ compact trong RAM nhưng báo memory-only, không hứa đã lưu cho lần sau.
- [ ] Không có đường đọc hoặc sao chép xuyên vùng bị chặn/phân tách, không có dữ liệu nhận dạng.
- [ ] Ca events cho writer không tự nhận; ghi cùng giá trị không xếp thêm thông báo.
- [ ] Ca new-document bỏ đúng một thông báo nhắm tài liệu cũ, không xóa dữ liệu session.
- [ ] Ghi riêng kết quả Node/Map/shim và đánh dấu native storage, tab/iframe, opener/reload/restore, partition, rendering, bàn phím và AT chưa kiểm thử.

## Tổng kết

Một key chỉ có nghĩa sau khi xác định được vùng của nó. Trong phòng thí nghiệm, origin chọn một trục, cây tab bổ sung trục cho session, còn chính sách fixture có thể tách vùng hoặc từ chối hoàn toàn. Một kết quả thiếu dữ liệu không tự là lỗi và một giá trị đọc được không tự là lời hứa tồn tại lâu dài.

Thiết kế tốt ở đây không cố làm mọi nơi nhìn thấy cùng dữ liệu. Nó làm người học hiểu đúng phạm vi, vẫn dùng được lựa chọn giao diện khi lưu trữ không khả dụng, và giữ ranh giới riêng tư nguyên vẹn. Khi chuyển sang tích hợp thật, giữ nguyên sự trung thực ấy: điều gì chuẩn định nghĩa, điều gì mô hình minh họa, điều gì môi trường chạy đã thực sự chứng minh.

## Tài liệu tham khảo

- [WHATWG HTML: origins và sites](https://html.spec.whatwg.org/multipage/browsers.html#origin): ranh giới origin và sự khác nhau với site; không dùng site như phép thay thế tùy tiện cho cùng origin.
- [WHATWG URL: origin](https://url.spec.whatwg.org/#concept-url-origin): phân tích và chuẩn hóa URL; cơ sở cho phép so HTTP(S) trong fixture.
- [WHATWG HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): phạm vi API, getter, thay đổi dữ liệu và thông báo; không phải bảo đảm backup hay locking.
- [WHATWG HTML: document sequences](https://html.spec.whatwg.org/multipage/document-sequences.html#creating-a-new-top-level-traversable): ngữ cảnh cấp cao nhất, tài liệu con và bước clone khi tạo có opener theo quy trình tương ứng.
- [WHATWG Storage: storage keys và storage sheds](https://storage.spec.whatwg.org/#storage-keys): mô hình storage key, vùng local/session và ghi chú về công việc partitioning còn đang phát triển.
- [Privacy Community Group: Client-Side Storage Partitioning](https://privacycg.github.io/storage-partitioning/): hướng bổ sung khóa theo ngữ cảnh, không phải một công thức triển khai chung bất biến.
- [WebKit: Tracking Prevention](https://webkit.org/tracking-prevention/): ví dụ chính sách nhà cung cấp về phân vùng/tính tạm thời; không suy rộng thành kết quả native của trình duyệt đang dùng.
