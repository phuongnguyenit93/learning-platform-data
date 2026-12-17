# Tuần tự hóa dữ liệu, giới hạn kiểu và xử lý lỗi JSON

> **Trọng tâm bài học:** JSON là định dạng biểu diễn, không phải bản sao toàn bộ thế giới JavaScript. **Nguyên tắc cốt lõi:** Tách đọc chuỗi, phân tích cú pháp, kiểm tra hợp đồng, dựng snapshot và ghi chuỗi thành các quyết định quan sát được, bảo toàn bản ghi khi chưa đọc hiểu nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Dự đoán kết quả của `stringify` với giá trị không thuộc mô hình dữ liệu JSON, thay vì chờ đến khi mất thông tin.
- Phân biệt khóa chưa tồn tại, văn bản JSON `null`, lỗi cú pháp, sai kiểu và phiên bản chưa hỗ trợ.
- Thiết kế DTO nhỏ có phiên bản, kiểm tra kiểu rõ ràng và chụp dữ liệu trước khi ghi.
- Giữ bản ghi cũ khi đọc hoặc kiểm tra thất bại; không âm thầm ghi giá trị mặc định lên dữ liệu chưa hiểu.
- Tách lỗi tạo chuỗi khỏi lỗi truy cập kho; chỉ báo thành công sau khi thao tác ghi trả về bình thường.
- Kiểm chứng logic bằng fixture hữu hạn, nêu riêng những điều chưa kiểm thử trong trình duyệt thật.

Một trang học có thể nhớ lựa chọn giao diện bằng một chuỗi rất ngắn. Khó khăn không nằm ở việc gọi `JSON.stringify` một lần, mà ở việc quyết định **thông tin nào được phép đi qua chuỗi**, làm gì khi đọc lại thất bại và khi nào được nói với người dùng rằng thay đổi đã được lưu.

Bài này xây dựng một hợp đồng JSON cho tùy chọn hiển thị: chủ đề sáng/tối/theo hệ thống, số mục trên trang, cách trình bày gọn và ba mã bài được ghim. Tất cả dữ liệu đều do ví dụ tự tạo. Demo dùng kho nhớ trong RAM có thể tiêm lỗi, không truy cập `localStorage`, không đọc tệp, không dùng tài khoản và không có yêu cầu mạng.

## 1. Hợp đồng nằm giữa object và chuỗi

**Tuần tự hóa** là chuyển dữ liệu sang một biểu diễn có thể lưu hoặc trao đổi. **Giải tuần tự hóa** là đọc biểu diễn đó để tạo lại dữ liệu. Với JSON trong JavaScript, cặp thao tác quen thuộc là `JSON.stringify(value)` và `JSON.parse(text)`. Một object trong RAM và một chuỗi mô tả object là hai thứ khác nhau.

```js
const prefs = { theme: "dark", compact: false };
const text = JSON.stringify(prefs);
const restored = JSON.parse(text);
console.assert(typeof text === "string");
console.assert(restored.theme === "dark");
console.assert(restored !== prefs);
```

Ví dụ không chứng minh mọi object đều được bảo toàn. Nó chỉ cho thấy hai field cụ thể của một record đơn giản đi qua phép chuyển đổi. Nếu thêm phương thức, `undefined`, `Date` hoặc quan hệ tham chiếu, cần đặt lại câu hỏi về ý nghĩa của việc “giữ nguyên”.

Trong ứng dụng, hãy phân biệt ba lớp:

| Lớp | Ví dụ trong bài | Trách nhiệm |
| --- | --- | --- |
| Mô hình trong RAM | Object tùy chọn do form tạo | Thuận tiện cho logic và giao diện |
| DTO lưu trữ | `{ v: 1, prefs: { ... } }` | Xác định những field và kiểu được lưu |
| Văn bản lưu trữ | Một chuỗi JSON | Đi qua cổng `getItem`/`setItem` |

DTO là object dành riêng cho việc đi qua ranh giới dữ liệu, không phải tên mới của toàn bộ state ứng dụng. Không đưa DOM node, handler, cờ “đang mở hộp thoại” hoặc kết quả trung gian vào DTO chỉ vì chúng đang có sẵn trong cùng object.

Quyết định quan trọng của bài là **chiếu sang DTO được biết trước**. Chúng ta không viết bộ tuần tự hóa tổng quát cho mọi đối tượng JavaScript. Mô hình được hỗ trợ càng nhỏ thì việc giải thích lỗi và kiểm thử round-trip càng rõ.

## 2. JSON không có đủ mọi kiểu của JavaScript

JSON biểu diễn object, array, string, number, boolean và `null`. Hãy tự chạy ma trận ngắn sau trên runtime đang dùng; đây là kiểm tra hành vi của các giá trị nhỏ, không phải đo tương thích mọi engine. Các kết quả tương ứng với thuật toán trong [ECMAScript về JSON](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify).

```js
console.assert(JSON.stringify({ x: undefined }) === "{}");
console.assert(JSON.stringify([undefined]) === "[null]");
console.assert(JSON.stringify(undefined) === undefined);
console.assert(JSON.stringify({ x: () => 1 }) === "{}");
console.assert(JSON.stringify([Symbol("note")]) === "[null]");
console.assert(JSON.stringify({ n: NaN, p: Infinity }) === '{"n":null,"p":null}');
console.assert(JSON.stringify(-0) === "0");
console.assert(JSON.stringify(new Map([["theme", "dark"]])) === "{}");
console.assert(JSON.stringify(new Set(["dom"])) === "{}");
console.assert(JSON.stringify(new Date("2026-01-02T00:00:00.000Z")) === '"2026-01-02T00:00:00.000Z"');
let bigintFailed = false;
try { JSON.stringify(1n); } catch (e) { bigintFailed = e instanceof TypeError; }
console.assert(bigintFailed);
const cycle = {};
cycle.self = cycle;
let cycleFailed = false;
try { JSON.stringify(cycle); } catch (e) { cycleFailed = e instanceof TypeError; }
console.assert(cycleFailed);
```

Đọc ma trận theo tác động tới **hợp đồng của ứng dụng**, không chỉ theo việc có exception hay không:

| Dữ liệu đầu vào | Câu hỏi cần trả lời trước khi lưu |
| --- | --- |
| Field `undefined` bị bỏ | “Không cung cấp” có khác “đã đặt về rỗng” không? |
| Một vị trí array thành `null` | Vị trí đó còn giữ đúng nghĩa không? |
| Số không hữu hạn thành `null` | `null` có vô tình trở thành giá trị hợp lệ trong hợp đồng mới không? |
| Ngày thành string | Bên đọc biết field nào là ngày và kiểm tra theo quy tắc nào? |
| Map/Set không tự thành danh sách nghiệp vụ | Có nên chọn một mảng cặp hoặc mảng mã thay thế? |
| BigInt/vòng tham chiếu gây lỗi | Có cần DTO khác, hay dữ liệu đó không thuộc chức năng lưu này? |

### 2.1. Một phép round-trip thành công vẫn có thể làm mất ý nghĩa

Công thức `JSON.parse(JSON.stringify(value))` không phải công cụ clone vạn năng. Xét một object dùng chung ở hai chỗ:

```js
const shared = { theme: "dark" };
const source = { a: shared, b: shared };
const copy = JSON.parse(JSON.stringify(source));
console.assert(source.a === source.b);
console.assert(copy.a !== copy.b);
copy.a.theme = "light";
console.assert(copy.b.theme === "dark");
```

Nếu logic dựa vào identity chung, một bản sao với hai object riêng đã khác mô hình ban đầu, dù các field ban đầu có cùng giá trị. Nếu cần clone trong RAM, hãy đánh giá cơ chế phù hợp với loại dữ liệu của mình. [HTML Standard về structured cloning](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeinternal) mô tả một cơ chế khác JSON. `structuredClone` cũng không tạo ra chuỗi cho Web Storage và không thay thế hợp đồng kiểm tra dữ liệu.

### 2.2. Số lớn: lỗi có thể xảy ra trước bước kiểm tra

Một mã định danh không dùng để tính toán thường nên là string. Đừng chuyển nó thành `Number` rồi mong stringify lấy lại các chữ số đã mất.

```js
const parsedNumber = JSON.parse('{"id":9007199254740993}');
console.assert(parsedNumber.id === 9007199254740992);
const parsedString = JSON.parse('{"id":"9007199254740993"}');
console.assert(parsedString.id === "9007199254740993");
console.assert(Number.isSafeInteger(parsedNumber.id) === false);
```

[RFC 8259, phần số](https://www.rfc-editor.org/rfc/rfc8259.html#section-6) lưu ý giới hạn tương tác về độ chính xác. Trong hợp đồng bài này, `pageSize` chỉ là một trong ba số nhỏ `10`, `20`, `30`; không có lý do nhận chuỗi số, `Infinity` hoặc số lớn rồi tự đoán cách sửa.

### 2.3. Unicode, độ dài và chi phí là các câu hỏi riêng

Ví dụ chỉ lưu các mã ASCII nhỏ, nhưng ứng dụng tiếng Việt vẫn cần biết mình đang đếm gì. `text.length` của JavaScript đo số code unit UTF-16, không phải số byte UTF-8 hay số ký tự người dùng nhìn thấy. Hai cách viết Unicode có thể trông giống nhau mà không có cùng chuỗi code unit. Không tự chuẩn hóa nội dung người dùng nếu hợp đồng chưa yêu cầu điều đó.

`JSON.stringify` xử lý escape cần thiết cho chuỗi; không tự nối dấu ngoặc kép để tạo JSON. Tài liệu [well-formed JSON.stringify của TC39](https://tc39.es/proposal-well-formed-stringify/) giải thích việc escape surrogate đơn lẻ. Việc một chuỗi có thể biểu diễn thành JSON không làm nó trở thành HTML để đưa thẳng vào `innerHTML`. Demo luôn hiển thị chuỗi qua `textContent`.

Giới hạn `2048` trong demo là **chính sách số code unit của bài**, không phải quota của trình duyệt, không phải ngưỡng hiệu năng phổ quát và không phải chứng minh tránh được mọi chi phí phân tích cú pháp. Fixture dài nhất chỉ hơn ngưỡng một chút để kiểm tra nhánh từ chối, không tăng tải để tìm giới hạn máy.

## 3. Parse được chưa có nghĩa là dùng được

Các văn bản `null`, `false`, `0`, `"dark"` và `[]` có thể là JSON hợp lệ nhưng không phải DTO tùy chọn của chúng ta. Ngược lại, object literal JavaScript có dấu nháy đơn hoặc dấu phẩy cuối không tự trở thành JSON hợp lệ. Không sửa cú pháp bằng thay thế ký tự mù quáng và không dùng `eval` để đọc dữ liệu.

Bộ đọc trong bài thực hiện thứ tự:

1. Nhận `null` từ cổng đọc: khóa chưa có.
2. Xác nhận kết quả còn lại là string và nằm trong giới hạn chính sách.
3. Parse văn bản JSON, tách riêng nhánh lỗi cú pháp.
4. Kiểm tra envelope, số phiên bản, field bắt buộc, kiểu và miền giá trị.
5. Dựng object mới chỉ gồm những field được hỗ trợ.
6. Nếu thất bại, cấp mặc định **trong RAM**, giữ bản ghi nguyên trạng và cung cấp mã nguyên nhân.

Không dùng `if (!raw)` cho bước 1. Chuỗi rỗng là một bản ghi tồn tại nhưng sai cú pháp; nó khác khóa chưa có. Cũng không đưa trực tiếp `getItem` vào `JSON.parse` rồi kết luận `null` có cùng nghĩa trong mọi trường hợp. Trong JavaScript, `JSON.parse` có bước chuyển đối số sang string; ranh giới của ứng dụng nên rõ kiểu hơn thế.

Bản ghi hỗ trợ trong bài có dạng:

```json
{
  "v": 1,
  "prefs": {
    "theme": "dark",
    "pageSize": 20,
    "compact": false,
    "pinned": ["dom", "fetch"]
  }
}
```

Các quy tắc dưới đây là **quy tắc của demo**, không phải quy tắc áp dụng cho mọi JSON:

- Envelope có đúng hai field `v` và `prefs`; phiên bản hiện tại là số nguyên `1`.
- `prefs` có đúng bốn field được minh họa; không tự trộn với field lạ.
- `theme` thuộc `light`, `dark`, `system`; `pageSize` thuộc `10`, `20`, `30`.
- `compact` phải là boolean, do đó `false` hợp lệ và phải được giữ.
- `pinned` là array dày, không trùng, tối đa ba mã trong `dom`, `forms`, `fetch`; thứ tự có ý nghĩa hiển thị.
- Dữ liệu từ phiên bản khác không được ghi đè bằng writer chỉ biết phiên bản 1.

Reject field lạ là một lựa chọn dễ quan sát trong phòng thí nghiệm này. Sản phẩm có thể chọn bỏ qua field mở rộng hoặc dùng chiến lược migration, nhưng phải thiết kế và kiểm thử riêng. Từ chối không đồng nghĩa với xóa.

```mermaid
flowchart TD
  A[Đọc đúng một khóa] --> B{Đọc được?}
  B -- Không --> C[Mặc định trong RAM; chặn lưu]
  B -- Có --> D{Khóa vắng?}
  D -- Có --> E[Mặc định trong RAM; chưa ghi]
  D -- Không --> F{Chuỗi nằm trong giới hạn?}
  F -- Không --> G[Giữ nguyên bản ghi]
  F -- Có --> H[Parse JSON]
  H -- Lỗi --> G
  H -- Thành công --> I[Kiểm tra envelope và phiên bản]
  I -- Phiên bản khác --> J[Giữ nguyên; writer hiện tại không ghi đè]
  I -- Sai hợp đồng --> G
  I -- Hợp lệ --> K[Dựng snapshot tùy chọn]
  E --> L[Người dùng bấm Lưu]
  K --> L
  G --> M[Chỉ thay bản lỗi khi xác nhận rõ]
  M --> L
  L --> N[Kiểm tra và encode snapshot]
  N -- Lỗi --> O[Không gọi ghi]
  N -- Được --> P[Đọc lại trạng thái hiện tại]
  P --> Q{Được phép ghi?}
  Q -- Không --> O
  Q -- Có --> R[Gọi setItem một lần]
  R -- Lỗi --> S[Thông báo chưa lưu]
  R -- Trả bình thường --> T[Thông báo đã ghi vào kho RAM]
```

## 4. Sản phẩm mẫu: phòng thí nghiệm JSON trong RAM

Lưu **toàn bộ** khối HTML dưới đây thành một trang thử riêng rồi mở trong trình duyệt có JavaScript hiện đại. Không dán vào website đang chứa dữ liệu quan trọng. Demo không tham chiếu đối tượng `localStorage` hay `sessionStorage`; tải lại trang làm mất kho giả vì nó chỉ là một biến trong RAM.

Chọn từng ca mô phỏng, đọc thông báo, sửa tùy chọn và bấm Lưu. Với bản sai cú pháp hoặc sai hợp đồng, lần lưu đầu bị chặn. Hộp xác nhận cho phép **thay đúng bản ghi giả của ca hiện tại**, không xóa cả kho. Với phiên bản chưa hỗ trợ hoặc lỗi đọc, writer vẫn từ chối dù đã đánh dấu hộp này.

Mã được chia thành core thuần dữ liệu, repository nhận cổng kho, kho giả và phần nối DOM. Đối tượng `jsonPrefsLesson` được công khai chỉ để chạy bài kiểm tra trong phòng thí nghiệm; ứng dụng thực nên đóng gói theo cấu trúc module của mình.

**Một lượt đầu-cuối để nghiệm thu:** Chọn ca “Sai cú pháp”, nạp mặc định và quan sát số lần ghi bằng 0. Sửa chủ đề sang sáng rồi bấm Lưu: nhận `repair-required`, chuỗi lỗi vẫn còn. Chỉ sau khi đánh dấu xác nhận thay bản giả và bấm Lưu lần nữa mới nhận `saved`; nạp lại phải có chủ đề sáng và đúng một lần ghi. Đổi sang ca phiên bản 2: cùng xác nhận đó vẫn không cho writer phiên bản 1 thay dữ liệu.

Ba quyết định thiết kế trực tiếp tạo nên đầu ra này:

1. **Result có mã nguyên nhân, không chỉ giá trị fallback:** Cùng form mặc định nhưng `missing`, `syntax` và `version` dẫn tới quyền ghi khác nhau; caller không được suy đoán từ màu sắc hay giá trị đang hiển thị.
2. **DTO nhỏ và snapshot riêng:** Chỉ bốn field đã kiểm tra được đưa vào envelope; boolean `false` và thứ tự ghim được giữ, còn sửa object kết quả không tự sửa chuỗi kho.
3. **Xác nhận và điểm ghi là hai cổng riêng:** Xác nhận chỉ cho phép thay đúng loại bản lỗi được hỗ trợ; lỗi đọc, phiên bản khác và `setItem` thất bại vẫn có đầu ra riêng, không bị biến thành thông báo đã lưu.

Các quyết định này phục vụ chức năng trong RAM của bài, không tạo transaction hoặc quyền truy cập kho trình duyệt. Phần 5 phân tích từng ranh giới trong mã.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng thí nghiệm JSON cho tùy chọn</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; margin: 2rem auto; padding: 0 1rem; max-width: 70rem; }
  label, fieldset { display: block; margin: .7rem 0; }
  button, select { font: inherit; margin: .25rem; padding: .35rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #eee; color: #111; }
  .columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr)); gap: 1.5rem; }
  :focus-visible { outline: 3px solid #174aad; outline-offset: 3px; }
  #notice { border-left: .3rem solid #174aad; padding-left: 1rem; min-height: 3rem; }
</style>
<h1>Tùy chọn hiển thị: JSON có hợp đồng</h1>
<p>Mọi ca dùng dữ liệu tự tạo trong RAM. Không lưu bền, không mạng, không tài khoản.</p>
<label>Ca mô phỏng
  <select id="scenario">
    <option value="missing">Chưa có khóa</option>
    <option value="valid">Bản hợp lệ, compact bằng false</option>
    <option value="syntax">Sai cú pháp</option>
    <option value="root-null">JSON null, không phải envelope</option>
    <option value="shape">Sai kiểu pageSize</option>
    <option value="future">Phiên bản 2 chưa hỗ trợ</option>
    <option value="long">Vượt giới hạn chính sách</option>
    <option value="read-error">Cổng đọc báo lỗi</option>
    <option value="write-error">Cổng ghi báo lỗi</option>
  </select>
</label>
<p id="notice" role="status" aria-live="polite"></p>
<div class="columns">
<section aria-labelledby="edit-heading">
  <h2 id="edit-heading">Bản nháp trong RAM</h2>
  <form id="prefs-form">
    <label>Chủ đề
      <select id="theme">
        <option value="system">Theo hệ thống</option>
        <option value="light">Sáng</option>
        <option value="dark">Tối</option>
      </select>
    </label>
    <label>Số mục trên trang
      <select id="page-size"><option>10</option><option>20</option><option>30</option></select>
    </label>
    <label><input id="compact" type="checkbox"> Trình bày gọn</label>
    <fieldset><legend>Bài ghim trong ví dụ</legend>
      <label><input type="checkbox" name="pin" value="dom"> DOM</label>
      <label><input type="checkbox" name="pin" value="forms"> Forms</label>
      <label><input type="checkbox" name="pin" value="fetch"> Fetch</label>
    </fieldset>
    <button type="submit">Lưu vào kho RAM</button>
    <button id="reload" type="button">Nạp lại bản ghi mô phỏng</button>
  </form>
  <label><input id="allow-repair" type="checkbox"> Tôi cho phép thay đúng bản ghi giả bị lỗi ở ca này khi bấm Lưu. Không áp dụng cho phiên bản khác hoặc lỗi đọc.</label>
</section>
<section aria-labelledby="raw-heading">
  <h2 id="raw-heading">Đang có trong kho giả</h2>
  <pre id="raw"></pre>
  <h3>Lần đọc/ghi được gọi</h3><pre id="calls"></pre>
</section>
</div>
<script>
"use strict";
const jsonPrefsLesson = (() => {
  const KEY = "lesson.json-prefs";
  const MAX_RAW = 2048;
  const THEMES = ["system", "light", "dark"];
  const SIZES = [10, 20, 30];
  const PIN_IDS = ["dom", "forms", "fetch"];
  const DEFAULT = Object.freeze({
    theme: "system", pageSize: 10, compact: false,
    pinned: Object.freeze([])
  });
  const copyPrefs = p => ({
    theme: p.theme, pageSize: p.pageSize, compact: p.compact,
    pinned: [...p.pinned]
  });
  const defaults = () => copyPrefs(DEFAULT);

  // Records nội bộ hoặc từ JSON.parse; không là bộ kiểm tra mọi Proxy.
  function hasDataFields(value, names) {
    if (value === null || typeof value !== "object" || Array.isArray(value)) return false;
    const proto = Object.getPrototypeOf(value);
    if (proto !== Object.prototype && proto !== null) return false;
    const own = Reflect.ownKeys(value);
    if (own.length !== names.length) return false;
    return names.every(name => {
      const d = Object.getOwnPropertyDescriptor(value, name);
      return d !== undefined && Object.hasOwn(d, "value") && d.enumerable;
    });
  }
  function validPins(value) {
    if (!Array.isArray(value) || Object.getPrototypeOf(value) !== Array.prototype) return false;
    if (value.length > PIN_IDS.length) return false;
    if (Reflect.ownKeys(value).length !== value.length + 1) return false;
    const seen = new Set();
    for (let i = 0; i < value.length; i++) {
      const d = Object.getOwnPropertyDescriptor(value, String(i));
      if (!d || !Object.hasOwn(d, "value") || !d.enumerable) return false;
      if (!PIN_IDS.includes(d.value) || seen.has(d.value)) return false;
      seen.add(d.value);
    }
    return true;
  }
  function prefsIssue(value) {
    if (!hasDataFields(value, ["theme", "pageSize", "compact", "pinned"])) return "Sai cấu trúc prefs.";
    if (!THEMES.includes(value.theme)) return "theme không thuộc tập hỗ trợ.";
    if (!SIZES.includes(value.pageSize)) return "pageSize phải là số 10, 20 hoặc 30.";
    if (typeof value.compact !== "boolean") return "compact phải là boolean.";
    if (!validPins(value.pinned)) return "pinned phải là danh sách mã hợp lệ, dày và không trùng.";
    return "";
  }
  function fallback(kind, issue) {
    return { kind, issue, value: defaults() };
  }
  function decodeRaw(raw) {
    if (raw === null) return fallback("missing", "Khóa chưa có; chỉ dùng mặc định trong RAM.");
    if (typeof raw !== "string") return fallback("raw-type", "Đầu vào bộ giải mã phải là string hoặc null.");
    if (raw.length > MAX_RAW) return fallback("too-long", "Bản ghi vượt giới hạn code unit của demo.");
    let dto;
    try { dto = JSON.parse(raw); }
    catch { return fallback("syntax", "Văn bản không đúng cú pháp JSON."); }
    if (dto === null || typeof dto !== "object" || Array.isArray(dto)) {
      return fallback("shape", "Envelope phải là record.");
    }
    if (!Object.hasOwn(dto, "v") || !Number.isInteger(dto.v) || dto.v < 1) {
      return fallback("shape", "v phải là số nguyên dương.");
    }
    if (dto.v !== 1) return fallback("version", "Writer này chỉ hỗ trợ phiên bản 1; không ghi đè.");
    if (!hasDataFields(dto, ["v", "prefs"])) return fallback("shape", "Sai envelope v/prefs.");
    const issue = prefsIssue(dto.prefs);
    if (issue) return fallback("shape", issue);
    return { kind: "valid", issue: "Đã đọc được DTO phiên bản 1.", value: copyPrefs(dto.prefs) };
  }
  function encodePrefs(input) {
    try {
      const issue = prefsIssue(input);
      if (issue) return { kind: "invalid-input", issue };
      const snapshot = copyPrefs(input);
      const raw = JSON.stringify({ v: 1, prefs: snapshot });
      if (typeof raw !== "string" || raw.length > MAX_RAW) {
        return { kind: "encode-error", issue: "Không tạo được chuỗi trong giới hạn." };
      }
      return { kind: "encoded", raw, value: snapshot };
    } catch {
      return { kind: "encode-error", issue: "Không thể đọc/tuần tự hóa snapshot đầu vào." };
    }
  }
  function createRepository(openStorage) {
    function readSlot() {
      try {
        const port = openStorage();
        if (!port || typeof port.getItem !== "function" || typeof port.setItem !== "function") {
          throw new TypeError("Sai cổng kho");
        }
        const raw = port.getItem(KEY);
        if (raw !== null && typeof raw !== "string") throw new TypeError("Sai kiểu getItem");
        return { port, result: decodeRaw(raw) };
      } catch {
        return { result: fallback("storage-read", "Không đọc được kho; chưa ghi dữ liệu.") };
      }
    }
    return Object.freeze({
      load() { return readSlot().result; },
      save(input, allowRepair = false) {
        const encoded = encodePrefs(input);
        if (encoded.kind !== "encoded") return encoded;
        const slot = readSlot();
        if (slot.result.kind === "storage-read") {
          return { kind: "save-blocked", issue: slot.result.issue };
        }
        if (slot.result.kind === "version") {
          return { kind: "save-blocked", issue: "Không thay bản ghi phiên bản chưa hỗ trợ." };
        }
        const usable = ["missing", "valid"].includes(slot.result.kind);
        if (!usable && allowRepair !== true) {
          return { kind: "repair-required", issue: "Chưa lưu: cần xác nhận thay đúng bản ghi giả bị lỗi." };
        }
        try { slot.port.setItem(KEY, encoded.raw); }
        catch { return { kind: "storage-write", issue: "Ghi thất bại; bản nháp vẫn chưa được lưu." }; }
        return { kind: "saved", issue: "Đã ghi vào kho RAM của ca này, không phải lưu bền.", value: copyPrefs(encoded.value) };
      }
    });
  }
  function createMemoryStorage({ seed = null, denyRead = false, denyWrite = false } = {}) {
    if (seed !== null && typeof seed !== "string") throw new TypeError("seed");
    let raw = seed;
    let reads = 0;
    let writes = 0;
    return Object.freeze({
      getItem(key) {
        reads++;
        if (denyRead) throw new Error("Mô phỏng lỗi đọc");
        return key === KEY ? raw : null;
      },
      setItem(key, value) {
        writes++;
        if (denyWrite) {
          const error = new Error("Mô phỏng lỗi ghi");
          error.name = "QuotaExceededError";
          throw error;
        }
        if (key !== KEY || typeof value !== "string" || value.length > MAX_RAW) {
          throw new TypeError("Sai hợp đồng cổng ghi của demo");
        }
        raw = value;
      },
      // Hai hàm sau chỉ để quan sát fixture, không thuộc Storage thật.
      peek() { return raw; },
      calls() { return { reads, writes }; }
    });
  }
  const validRaw = JSON.stringify({
    v: 1, prefs: { theme: "dark", pageSize: 20, compact: false, pinned: ["dom", "fetch"] }
  });
  function createScenario(id) {
    const config = {
      missing: {},
      valid: { seed: validRaw },
      syntax: { seed: '{"v":1,' },
      "root-null": { seed: "null" },
      shape: { seed: validRaw.replace('"pageSize":20', '"pageSize":"20"') },
      future: { seed: validRaw.replace('"v":1', '"v":2') },
      long: { seed: " ".repeat(MAX_RAW + 1) },
      "read-error": { seed: validRaw, denyRead: true },
      "write-error": { seed: validRaw, denyWrite: true }
    };
    if (!Object.hasOwn(config, id)) throw new RangeError("Ca không có trong danh mục");
    return createMemoryStorage(config[id]);
  }
  return Object.freeze({ KEY, MAX_RAW, defaults, decodeRaw, encodePrefs, createRepository, createMemoryStorage, createScenario });
})();
globalThis.jsonPrefsLesson = jsonPrefsLesson;

function startJsonPrefsDemo(doc) {
  const byId = id => doc.getElementById(id);
  const form = byId("prefs-form");
  const pins = [...doc.querySelectorAll('input[name="pin"]')];
  let memory;
  let repository;
  let pinOrder = [];
  function showStorage() {
    const raw = memory.peek();
    byId("raw").textContent = raw === null ? "(khóa chưa có)" : JSON.stringify(raw);
    byId("calls").textContent = JSON.stringify(memory.calls(), null, 2);
  }
  function fill(prefs) {
    pinOrder = [...prefs.pinned];
    byId("theme").value = prefs.theme;
    byId("page-size").value = String(prefs.pageSize);
    byId("compact").checked = prefs.compact;
    for (const pin of pins) pin.checked = prefs.pinned.includes(pin.value);
  }
  function collect() {
    const selected = pins.filter(pin => pin.checked).map(pin => pin.value);
    const pinned = [
      ...pinOrder.filter(id => selected.includes(id)),
      ...selected.filter(id => !pinOrder.includes(id))
    ];
    return {
      theme: byId("theme").value,
      pageSize: Number(byId("page-size").value),
      compact: byId("compact").checked,
      pinned
    };
  }
  function load() {
    const result = repository.load();
    fill(result.value);
    byId("allow-repair").checked = false;
    byId("notice").textContent = result.kind + ": " + result.issue;
    showStorage();
  }
  function chooseScenario() {
    memory = jsonPrefsLesson.createScenario(byId("scenario").value);
    repository = jsonPrefsLesson.createRepository(() => memory);
    load();
  }
  byId("scenario").addEventListener("change", chooseScenario);
  byId("reload").addEventListener("click", load);
  form.addEventListener("input", () => {
    byId("notice").textContent = "Đang sửa bản nháp; chưa gọi ghi vào kho.";
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    const result = repository.save(collect(), byId("allow-repair").checked);
    if (result.kind === "saved") {
      pinOrder = [...result.value.pinned];
      byId("allow-repair").checked = false;
    }
    byId("notice").textContent = result.kind + ": " + result.issue;
    showStorage();
  });
  chooseScenario();
}
if (typeof document !== "undefined") startJsonPrefsDemo(document);
</script>
</html>
```

## 5. Đọc kỹ các ranh giới trong demo

### 5.1. Không tự động ghi khi vừa khởi động

`load()` chỉ đọc. Nếu khóa chưa có, `decodeRaw(null)` trả `missing` cùng một object mặc định mới. Nếu văn bản hỏng, nó trả một trạng thái lỗi cùng object mặc định mới. **Hai nhánh có thể hiển thị cùng lựa chọn trên form nhưng khác quyền ghi tiếp theo.**

Mặc định là một phương án để trang còn hoạt động, không phải bằng chứng rằng dữ liệu cũ vô giá trị. Ví dụ, bản ghi phiên bản 2 có thể do một tab mới hơn tạo ra. Writer phiên bản 1 không được nhận quyền ghi đè chỉ vì nó biết cách tạo mặc định phiên bản 1.

Không có `setItem` trong `decodeRaw`, `load` hay `fill`. Vì vậy việc nạp trang, đổi ca và đọc lại không gây ghi “tiện thể”. Có thể kiểm tra bằng bộ đếm `writes`, thay vì chỉ xem giao diện có vẻ đúng.

### 5.2. Parse, schema và phiên bản không bị gom thành một lỗi

- `syntax`: không tạo được giá trị JavaScript từ văn bản JSON.
- `shape`: đã parse nhưng không phải hợp đồng phiên bản 1 mà bài hỗ trợ.
- `version`: có chỉ dấu phiên bản nguyên dương khác 1; writer không suy đoán ý nghĩa dữ liệu còn lại.
- `too-long`: bộ đọc từ chối trước parse theo giới hạn riêng của demo.
- `storage-read`: không lấy được dữ liệu qua cổng kho hoặc cổng vi phạm kiểu trả về.

Các mã này dành cho logic và kiểm thử. Thông điệp trên UI dành cho người học: đang dùng gì, cái gì chưa được lưu, bản ghi cũ có bị thay hay không. Không hiển thị toàn bộ exception hoặc nội dung riêng tư để làm “thông báo thân thiện”. Phòng thí nghiệm hiện raw chỉ vì mọi fixture đều tự tạo và vô hại.

Đặc biệt, việc nhận `version` không chứng nhận rằng một writer phiên bản 2 sẽ chấp nhận toàn bộ bản ghi. Nó chỉ nói rằng writer hiện tại **không có đủ hợp đồng để ghi đè**. Giữ dữ liệu là một quyết định bảo toàn, không phải migration.

### 5.3. Kiểu đúng và miền giá trị đúng là hai bước khác nhau

Nếu chỉ kiểm `typeof pageSize === "number"`, các số không dùng được trong UI vẫn lọt qua. Nếu gọi `Number(pageSize)` trong validator, chuỗi `"20"` có thể được chấp nhận mà không báo việc đổi hợp đồng. Demo yêu cầu đúng một trong ba số và không ép kiểu tại ranh giới đọc.

Việc gọi `Number` ở `collect()` có nghĩa khác: form chủ động chuyển giá trị của **select do ứng dụng định nghĩa** sang mô hình RAM rồi đưa qua validator. Đây là một bước adapter được biết trước. Dữ liệu lấy từ chuỗi lưu trữ không đi qua phép ép kiểu này.

Tương tự, không dùng `value.compact || DEFAULT.compact` để bù dữ liệu. Một giá trị `false` hợp lệ không được coi là thiếu. Core kiểm boolean rồi chép nguyên giá trị; không cần phép chọn mặc định theo truthiness.

### 5.4. Snapshot làm rõ ta đang lưu cái gì

`encodePrefs` kiểm tra đầu vào và dựng object mới. Writer không đưa object form gốc trực tiếp vào JSON, không chạy một `replacer` tổng quát để cố loại “những field không muốn”. Những field được lưu phải có mặt trong hàm chiếu `copyPrefs`.

Bộ kiểm tra record dùng descriptor để từ chối accessor và field ẩn/lạ trong mẫu đầu vào mà demo hỗ trợ. Danh sách mã ghim phải dày; `every` đơn thuần có thể bỏ qua lỗ của array. Những rào chắn này làm rõ hợp đồng record nội bộ và dữ liệu JSON, **không biến validator thành sandbox cho object JavaScript tùy ý, Proxy hay môi trường đã thay đổi các built-in**.

Mảng ghim được sao chép ở cả hướng encode và decode. Form giữ thứ tự các mã đã nạp còn được chọn; mã mới được thêm cuối theo thứ tự danh mục checkbox. Đây không phải giao diện kéo thả để sắp xếp tùy ý. Sửa mảng của một kết quả `load()` không tự sửa chuỗi đang nằm trong kho. Ngược lại, snapshot cũng không tạo transaction nhiều tab: nếu hai writer thật ghi gần nhau, cần một thiết kế đồng bộ khác.

### 5.5. Chỉ báo đã ghi sau điểm commit của cổng kho

`save` thực hiện encode trước. Đầu vào sai không làm tăng số lần đọc hoặc ghi kho. Sau đó nó đọc lại trạng thái hiện tại một lần qua cùng cổng sẽ dùng để ghi:

- Lỗi đọc: không ghi, kể cả khi có hộp xác nhận thay bản lỗi.
- Phiên bản khác: không ghi.
- Khóa vắng hoặc bản hợp lệ: có thể ghi.
- Bản lỗi cú pháp/hợp đồng hoặc quá dài: chỉ ghi khi đối số cho phép là boolean `true`.

Khi `setItem` ném lỗi, UI giữ bản nháp và báo chưa lưu. Không tô nhãn “đã lưu” ngay sau encode rồi mới thử ghi. Thành công trong phòng thí nghiệm chỉ có nghĩa kho RAM chấp nhận chuỗi trong lượt gọi đó. Nó không nói dữ liệu đã được đồng bộ lên máy chủ, đã có bản sao lưu hay sẽ tồn tại sau khi đóng tab.

Trong API thật, các giá trị đi qua [giao diện Storage của HTML Standard](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface) là chuỗi; quyền truy cập và thao tác ghi có thể thất bại. Getter lấy `localStorage` cũng cần nằm trong ranh giới xử lý lỗi thích hợp. Demo dùng `openStorage` để có thể kiểm tra trường hợp không mở được cổng mà không động đến kho thật.

### 5.6. Quyết định đánh đổi cần giữ khi mang ra sản phẩm

1. **Strict schema, không tự sửa dữ liệu:** lỗi được nhìn thấy sớm; đổi lại bản mở rộng chưa hỗ trợ có thể không đọc được. Không tùy tiện “nới” validator ở một chỗ mà quên writer và kiểm thử.
2. **Mặc định trong RAM, bảo toàn bản cũ:** trang dùng được mà không tự xóa dữ liệu; đổi lại UI cần nói rõ việc dùng mặc định chưa phải đã lưu mặc định.
3. **Một khóa, một chuỗi nhỏ, cổng đồng bộ:** dễ quan sát và kiểm thử; không phải kiến trúc cho dữ liệu lớn, nhiều bản ghi cần transaction hay nhiều tab ghi cạnh tranh.
4. **Từ chối phiên bản khác:** tránh downgrade âm thầm; migration cần một hợp đồng riêng, dữ liệu mẫu riêng và chiến lược phục hồi riêng.

[Phần Web Storage của HTML Standard](https://html.spec.whatwg.org/multipage/webstorage.html#introduction) lưu ý không nên giả định có cơ chế khóa giữa các bên dùng trạng thái chung. Việc demo “đọc lại rồi ghi” không phải compare-and-swap và không xử lý tranh chấp nhiều tác nhân. Không quảng bá nó như giải pháp chống mất cập nhật.

## 6. Replacer, toJSON và reviver: dùng khi hợp đồng thật sự cần

### 6.1. Replacer không phải validator

Có thể truyền danh sách field hoặc hàm vào `stringify`, nhưng việc lọc ra một chuỗi hợp lệ không chứng minh dữ liệu ban đầu đúng hợp đồng. Ví dụ sau cố tình làm mất `compact`:

```js
const nested = { v: 1, prefs: { theme: "dark", compact: false } };
const filtered = JSON.stringify(nested, ["v", "prefs", "theme"]);
console.assert(filtered === '{"v":1,"prefs":{"theme":"dark"}}');
```

Một danh sách tên được áp dụng khi duyệt các object liên quan, không phải một bản mô tả schema theo từng đường dẫn. Trong bài này, việc viết DTO rõ ràng dễ đọc và dễ chứng minh hơn. Nếu sau này có transformer, hãy kiểm tra cả điều kiện trước và sau transformer, đồng thời ghi lại field nào chủ ý bị đổi.

### 6.2. toJSON có thể thay biểu diễn trước khi replacer nhìn thấy

`Date` là ví dụ quen thuộc: phương thức `toJSON` mặc định của nó tạo ra biểu diễn string cho ngày hợp lệ. Vì vậy, thấy một string trong replacer không chứng minh dữ liệu ban đầu đã là string. Một object ứng dụng cũng có thể định nghĩa `toJSON` riêng hoặc có getter ném lỗi. Không dùng stringify như phép thăm dò vô hại với mọi object lạ.

Thực hành an toàn hơn cho chức năng nhỏ là chọn field từ snapshot nội bộ, kiểm tra rồi dựng DTO thuần dữ liệu. Nếu cần lưu ngày, định nghĩa rõ đó là ngày lịch, thời điểm UTC hay số mili giây. Một string có dấu gạch ngang chưa đủ để tự động biến nó thành `Date`.

### 6.3. Reviver trả undefined có ý nghĩa xóa

Hàm reviver có thể biến đổi kết quả parse. Một lỗi thường gặp là quên trả lại giá trị ở nhánh không xử lý. Ví dụ có chủ đích sau chỉ bỏ field `temporary`:

```js
const revived = JSON.parse('{"theme":"dark","temporary":1}', (key, value) => {
  if (key === "temporary") return undefined;
  return value;
});
console.assert(revived.theme === "dark");
console.assert(!Object.hasOwn(revived, "temporary"));
const accidentallyGone = JSON.parse('{"theme":"dark"}', () => undefined);
console.assert(accidentallyGone === undefined);
```

Đừng dùng reviver để đoán mọi string giống ngày, mọi object có một field đặc biệt hoặc mọi chuỗi số là một lớp tùy ý. Với một DTO đã có phiên bản, thường rõ hơn khi parse trước, validate theo đúng phiên bản rồi dựng domain object ở bước riêng.

Đặc tả hiện hành còn có khả năng cung cấp ngữ cảnh nguồn cho reviver ở các trường hợp thích hợp; demo này không phụ thuộc vào đối số đó. Không biến một khả năng trong đặc tả thành khẳng định mọi trình duyệt mục tiêu đều đã hỗ trợ giống nhau nếu chưa kiểm tra môi trường.

### 6.4. Khi cần kiểu giàu hơn, hãy chọn biểu diễn tường minh

Ví dụ một map nhỏ có thể được đổi chủ động thành danh sách cặp. Điều đó chỉ hợp lý khi hợp đồng cho phép đúng kiểu key/value được chọn; nó không tự phục hồi một map chứa mọi loại object.

```js
const counts = new Map([["dom", 2], ["forms", 1]]);
const dto = { counts: [...counts.entries()] };
const text = JSON.stringify(dto);
const parsed = JSON.parse(text);
const valid = Array.isArray(parsed.counts) && parsed.counts.length <= 3 &&
  parsed.counts.every(pair => Array.isArray(pair) && pair.length === 2 &&
    ["dom", "forms", "fetch"].includes(pair[0]) &&
    Number.isInteger(pair[1]) && pair[1] >= 0 && pair[1] <= 10) &&
  new Set(parsed.counts.map(pair => pair[0])).size === parsed.counts.length;
if (!valid) throw new TypeError("Sai danh sách đếm trong ví dụ");
const restored = new Map(parsed.counts);
console.assert(restored.get("dom") === 2);
```

Đây là ví dụ riêng, không thay schema của demo tùy chọn. Không đăng ký bộ phục hồi global hoặc sửa `BigInt.prototype.toJSON` chỉ để né một exception ở một chức năng. Các thay đổi global có thể làm một đoạn mã khác đổi biểu diễn mà không biết.

## 7. Kiểm thử có mục đích và giới hạn của bằng chứng

### 7.1. Bảng ca quan sát

| Ca | Kết quả đọc mong đợi | Điều cần giữ |
| --- | --- | --- |
| Không có khóa | `missing`, mặc định trong RAM | Chưa gọi ghi |
| DTO hợp lệ có `false` | `valid` | Giữ boolean, không thay bằng mặc định khác |
| Chuỗi rỗng hoặc bị cắt | `syntax` | Không tự nối/sửa, không ghi |
| Văn bản `null` | `shape` | Không nhầm với khóa chưa có |
| pageSize là string | `shape` | Không ép kiểu ở bộ đọc |
| Phiên bản khác | `version` | Không downgrade, kể cả khi có xác nhận thay bản lỗi |
| Quá ngưỡng chính sách | `too-long` | Không cắt chuỗi rồi parse phần đầu |
| Không mở/đọc được cổng | `storage-read` | Không khẳng định dữ liệu vắng |
| Encode đầu vào sai | `invalid-input` hoặc `encode-error` | Không đọc/ghi kho |
| Ghi bị từ chối | `storage-write` | Không báo đã lưu, giữ bản nháp |

Hai ca có cùng hình thức hiển thị mặc định vẫn cần hai assertion khác nhau. Bản ghi `null` và khóa chưa có là ví dụ trực tiếp. Bộ đếm ghi giúp phân biệt “không thấy khác biệt trên UI” với “thật sự không thay dữ liệu”.

### 7.2. Bộ kiểm tra chạy lại được

Sau khi mở trang demo, chạy toàn bộ đoạn sau trong console của trang thử. Nó chỉ tạo thêm kho RAM nhỏ. Có thể chạy core và bộ kiểm tra trong Node để kiểm chứng logic JavaScript; điều đó không kiểm chứng DOM hoặc Web Storage native.

```js
function runJsonPrefsChecks(api = globalThis.jsonPrefsLesson) {
  const { defaults, encodePrefs, decodeRaw, createMemoryStorage, createRepository, MAX_RAW } = api;
  let checks = 0;
  function ok(condition, label) {
    if (!condition) throw new Error("FAIL: " + label);
    checks++;
  }
  const rawOf = value => JSON.stringify({ v: 1, prefs: value });
  const good = () => ({ theme: "dark", pageSize: 20, compact: false, pinned: ["dom", "fetch"] });
  const raw = rawOf(good());
  ok(decodeRaw(null).kind === "missing", "khóa vắng");
  ok(decodeRaw("").kind === "syntax", "chuỗi rỗng không phải vắng");
  ok(decodeRaw("null").kind === "shape", "JSON null không phải vắng");
  ok(decodeRaw("false").kind === "shape", "boolean không phải envelope");
  ok(decodeRaw("[]").kind === "shape", "array không phải envelope");
  ok(decodeRaw('{"v":1,').kind === "syntax", "cú pháp bị cắt");
  ok(decodeRaw(raw).kind === "valid", "bản chuẩn");
  ok(decodeRaw(raw).value.compact === false, "giữ false");
  ok(decodeRaw(raw).value.pinned.join(",") === "dom,fetch", "giữ thứ tự");
  ok(decodeRaw(" ".repeat(MAX_RAW + 1)).kind === "too-long", "giới hạn chính sách");
  ok(decodeRaw(123).kind === "raw-type", "không ép kiểu raw");
  for (const value of ["20", 0, 15, null]) {
    ok(decodeRaw(rawOf({ ...good(), pageSize: value })).kind === "shape", "pageSize sai");
  }
  ok(decodeRaw(rawOf({ ...good(), theme: "blue" })).kind === "shape", "theme lạ");
  ok(decodeRaw(rawOf({ ...good(), compact: 0 })).kind === "shape", "compact sai kiểu");
  ok(decodeRaw(rawOf({ ...good(), pinned: ["dom", "dom"] })).kind === "shape", "pin trùng");
  ok(decodeRaw(rawOf({ ...good(), pinned: ["other"] })).kind === "shape", "pin lạ");
  ok(decodeRaw(rawOf({ ...good(), extra: true })).kind === "shape", "field prefs lạ");
  ok(decodeRaw('{"v":1,"prefs":{}}').kind === "shape", "thiếu field prefs");
  ok(decodeRaw('{"v":"1","prefs":{}}').kind === "shape", "version không ép kiểu");
  ok(decodeRaw('{"v":2,"prefs":{}}').kind === "version", "version khác");
  ok(decodeRaw('{"v":2,"prefs":{},"extra":true}').kind === "version", "không suy đoán schema phiên bản khác");
  const encoded = encodePrefs(good());
  ok(encoded.kind === "encoded", "encode chuẩn");
  ok(decodeRaw(encoded.raw).kind === "valid", "round-trip hợp đồng");
  ok(encodePrefs({ ...good(), pageSize: 1n }).kind === "invalid-input", "BigInt không đi vào DTO");
  ok(encodePrefs(undefined).kind === "invalid-input", "không encode undefined");
  ok(encodePrefs({ ...good(), pinned: new Array(1) }).kind === "invalid-input", "không nhận array có lỗ");
  let getterCalls = 0;
  const accessor = good();
  Object.defineProperty(accessor, "theme", { enumerable: true, get() { getterCalls++; return "dark"; } });
  ok(encodePrefs(accessor).kind === "invalid-input", "từ chối accessor");
  ok(getterCalls === 0, "không đọc getter bị từ chối");
  const original = good();
  const snap = encodePrefs(original);
  original.pinned.push("forms");
  ok(decodeRaw(snap.raw).value.pinned.length === 2, "encode chụp array");
  const d1 = defaults();
  d1.pinned.push("dom");
  ok(defaults().pinned.length === 0, "mặc định độc lập");
  const missingStore = createMemoryStorage();
  const missingRepo = createRepository(() => missingStore);
  ok(missingRepo.load().kind === "missing", "repository đọc vắng");
  ok(missingStore.calls().writes === 0, "load không ghi");
  ok(missingRepo.save(good()).kind === "saved", "save vào khóa vắng");
  ok(missingStore.calls().writes === 1, "một lần ghi");
  ok(decodeRaw(missingStore.peek()).kind === "valid", "chuỗi đã ghi đúng schema");
  const loaded = missingRepo.load();
  loaded.value.pinned.push("forms");
  ok(missingRepo.load().value.pinned.length === 2, "load không chia sẻ snapshot");
  const corruptStore = createMemoryStorage({ seed: "{" });
  const corruptRepo = createRepository(() => corruptStore);
  ok(corruptRepo.load().kind === "syntax", "repository nhận cú pháp hỏng");
  ok(corruptStore.peek() === "{", "load giữ raw hỏng");
  ok(corruptRepo.save(good()).kind === "repair-required", "chặn sửa ngầm");
  ok(corruptStore.calls().writes === 0, "chặn trước cổng ghi");
  ok(corruptRepo.save(good(), "true").kind === "repair-required", "xác nhận phải boolean true");
  ok(corruptRepo.save(good(), true).kind === "saved", "xác nhận sửa đúng bản ghi giả");
  ok(corruptStore.calls().writes === 1, "repair chỉ ghi một lần");
  const futureStore = createMemoryStorage({ seed: '{"v":2,"prefs":{},"extra":1}' });
  const futureRepo = createRepository(() => futureStore);
  const futureBefore = futureStore.peek();
  ok(futureRepo.save(good(), true).kind === "save-blocked", "không downgrade khi đã xác nhận");
  ok(futureStore.peek() === futureBefore, "giữ bản phiên bản khác");
  ok(futureStore.calls().writes === 0, "version không tới cổng ghi");
  const readStore = createMemoryStorage({ seed: raw, denyRead: true });
  const readRepo = createRepository(() => readStore);
  ok(readRepo.load().kind === "storage-read", "đọc lỗi khác với vắng");
  ok(readRepo.save(good(), true).kind === "save-blocked", "đọc lỗi chặn ghi");
  ok(readStore.calls().writes === 0, "lỗi đọc không ghi");
  const writeStore = createMemoryStorage({ seed: raw, denyWrite: true });
  const writeRepo = createRepository(() => writeStore);
  ok(writeRepo.save({ ...good(), theme: "light" }).kind === "storage-write", "ghi lỗi khác với encode lỗi");
  ok(writeStore.peek() === raw, "mock giữ chuỗi cũ khi ghi lỗi");
  ok(writeStore.calls().writes === 1, "đã thử ghi một lần");
  const invalidStore = createMemoryStorage({ seed: raw });
  const invalidRepo = createRepository(() => invalidStore);
  ok(invalidRepo.save({ ...good(), compact: "false" }).kind === "invalid-input", "đầu vào sai chặn sớm");
  ok(invalidStore.calls().reads === 0, "đầu vào sai không đọc kho");
  ok(invalidStore.calls().writes === 0, "đầu vào sai không ghi kho");
  const getterRepo = createRepository(() => { throw new Error("Không mở được cổng"); });
  ok(getterRepo.load().kind === "storage-read", "mở cổng cũng nằm trong try");
  ok(getterRepo.save(good()).kind === "save-blocked", "không mở được thì không ghi");
  let badWrites = 0;
  const badRepo = createRepository(() => ({ getItem: () => 12, setItem: () => { badWrites++; } }));
  ok(badRepo.load().kind === "storage-read", "cổng sai kiểu là lỗi truy cập hợp đồng");
  ok(badRepo.save(good(), true).kind === "save-blocked", "không sửa cổng hỏng bằng dữ liệu mới");
  ok(badWrites === 0, "cổng sai kiểu không được ghi");
  const onceStore = createMemoryStorage({ seed: raw });
  const onceRepo = createRepository(() => onceStore);
  ok(onceRepo.save(good()).kind === "saved", "lượt save đơn");
  ok(onceStore.calls().reads === 1 && onceStore.calls().writes === 1, "một đọc kiểm tra, một ghi");
  return checks + " assertions PASS";
}
console.log(runJsonPrefsChecks());
```

Bộ kiểm tra công bố trả `65 assertions PASS` trên Node v24.24.0 khi chạy core của đúng bản demo này. Đây là kết quả logic offline, không phải chứng nhận Web Storage native.

Nếu assertion dừng, đọc nhãn ca trước khi chỉnh code. Đừng sửa expected value chỉ để bộ kiểm tra xanh. Cần giải thích hợp đồng nào đã đổi, người dùng sẽ thấy gì và bản ghi cũ chịu tác động gì.

### 7.3. Đã chứng minh gì, chưa chứng minh gì?

Ngoài 65 assertion công bố, bản core này đã chạy 65 assertion biên bổ sung và 24 assertion với DOM shim trên Node v24.24.0. Các lượt kiểm tra gồm ranh giới độ dài, field ẩn/lạ, mảng có lỗ, phiên bản khác với field mở rộng, không ghi khi thiếu xác nhận, trạng thái UI và giữ thứ tự các mã ghim. 13 khối JavaScript cùng script của HTML parse được; cả năm lời giải thực thi qua. Không có lời gọi mạng hoặc kho native trong các lượt này.

Lượt rà soát độc lập trên Node v24.24.0 chạy lại 65 assertion công bố, thêm **72 assertion core** và **81 assertion DOM/event-shim**, đều qua. Các ca bổ sung gồm đúng biên độ dài, field ẩn/lạ, array có lỗ, snapshot, phiên bản khác, xác nhận thay bản lỗi và việc UI giữ bản nháp sau thất bại. Toàn bộ 13 khối JavaScript chạy được trong các context thử tách biệt, gồm năm lời giải; JSON và script HTML cũng parse được. Các cổng mạng/kho native được chặn trong harness và không bị gọi. Đây vẫn chỉ là bằng chứng của fixture và shim, không nâng các giới hạn native liệt kê bên dưới thành kết quả đã thử.

Bộ kiểm tra dùng `JSON.parse`/`JSON.stringify` của runtime và cổng kho RAM tự viết. Nó kiểm tra phân nhánh, snapshot, quyền thay bản lỗi và điểm thông báo thành công. Mock chỉ thể hiện các đặc điểm đã mã hóa trong nó; đặt tên lỗi là `QuotaExceededError` không làm nó trở thành cơ chế quota native.

Nếu chạy core trên Node, các điều sau vẫn **chưa được kiểm thử**: getter Web Storage trong một origin thật, quota thật, chế độ riêng tư, chính sách trình duyệt, tranh chấp nhiều tab, event `storage`, mất điện/đóng trang, hiệu năng render, thứ tự focus, keyboard và công nghệ hỗ trợ. DOM shim cũng không thay thế việc người dùng bàn phím hoặc trình đọc màn hình thao tác với trình duyệt thật.

Khi mở demo trong trình duyệt để quan sát, hãy tự kiểm tra: thông báo có đọc được không, thứ tự tab có theo luồng hợp lý không, nhãn có gắn đúng control không, việc thất bại có được báo bằng chữ thay vì chỉ màu không. Đây là danh sách công việc kiểm chứng tiếp, không phải kết quả đã được khẳng định sẵn.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa theo hợp đồng bài này |
| --- | --- | --- |
| Mở trang là bản ghi hỏng biến mất | Nhánh catch gọi ghi mặc định | Tách fallback RAM khỏi persistence; kiểm `writes === 0` sau load |
| `null` được xem là chưa có khóa | Parse trước khi phân biệt kết quả `getItem` | Xét `raw === null` trước parse; văn bản `"null"` đi qua kiểm tra schema |
| Giá trị `false` bị thay | Dùng `||` để bù mọi field | Validate boolean rồi giữ nguyên; chỉ áp dụng mặc định theo chính sách cụ thể |
| String `"20"` lọt vào model | Validator vừa kiểm vừa ép kiểu | Tách adapter form khỏi decoder; decoder yêu cầu đúng Number thuộc tập hỗ trợ |
| Không thấy exception nhưng thiếu field | Tưởng stringify bảo toàn mọi kiểu | Chọn DTO và viết test round-trip cho từng field; không dựa vào “không ném lỗi” |
| Bản phiên bản mới bị ghi đè | Chỉ kiểm tra schema phiên bản cũ, coi mọi sai khác là hỏng | Nhận marker phiên bản trước; chặn writer chưa biết phiên bản đó |
| Ghi thất bại nhưng UI báo đã lưu | Thông báo thành công đặt trước `setItem` | Để thông báo sau điểm ghi trả bình thường; lỗi giữ draft và trạng thái chưa lưu |
| Sửa kết quả load làm các nơi khác thay theo | Chia sẻ object hoặc array mặc định | Trả snapshot mới; thử sửa mảng của một kết quả rồi đọc lại |
| Dùng stringify làm so sánh nghiệp vụ | Nhầm biểu diễn văn bản với quan hệ tương đương | So sánh các field theo ý nghĩa; object có cùng dữ liệu có thể được dựng theo thứ tự field khác |
| Dọn lỗi JSON bằng xóa toàn bộ storage | Phạm vi phục hồi vượt quyền sở hữu | Không có lệnh clear trong chức năng này; chỉ thay đúng key khi được phép và đã đọc rõ trạng thái |

Không nên gom mọi lỗi thành `return defaults()`. Làm vậy dễ viết, nhưng caller mất thông tin để biết có được ghi tiếp hay không. Một result có `kind` buộc caller nhìn nhận khác biệt mà exception và giá trị dự phòng thường che khuất.

## Bài thực hành

Các bài dùng fixture nhỏ trong RAM. Làm phần đề trước, chỉ mở phần tự đối chiếu sau khi đã viết dự đoán. Không thay cổng giả bằng storage của website đang dùng và không tạo tải lớn để tìm quota.

### Bài 1. Một giao diện mặc định, ba nguyên nhân

**Đề:** Tạo ba kho với seed lần lượt là `null`, chuỗi rỗng và văn bản `null`. Gọi `load()` mỗi kho một lần. Ghi lại `kind`, giá trị mặc định và số lần ghi. Chứng minh ba nhánh không bị đồng nhất chỉ vì UI có thể hiển thị giống nhau.

**Đầu ra cần có:** Ba mã trạng thái khác nhau theo hợp đồng và không kho nào bị ghi.

<details>
<summary>Tự đối chiếu bài 1</summary>

```js
(() => {
  const api = globalThis.jsonPrefsLesson;
  const cases = [[null, "missing"], ["", "syntax"], ["null", "shape"]];
  for (const [seed, expected] of cases) {
    const store = api.createMemoryStorage({ seed });
    const result = api.createRepository(() => store).load();
    if (result.kind !== expected) throw new Error("Sai nhánh " + expected);
    if (result.value.theme !== "system") throw new Error("Sai fallback");
    if (store.calls().writes !== 0) throw new Error("Load không được ghi");
    if (store.peek() !== seed) throw new Error("Seed đã bị thay");
  }
})();
```

Mặc định giúp caller tiếp tục hiển thị. `kind` và dữ liệu nguyên trạng mới quyết định cách xử lý tiếp. Không suy ra quyền ghi từ việc `value.theme` đang bằng `system`.

</details>

### Bài 2. Không nhận dữ liệu “gần đúng”

**Đề:** Dùng một object chuẩn rồi tạo bốn biến thể sai: `compact` là string, `pageSize` là string, ghim trùng và thêm field ngoài hợp đồng. Lưu chúng vào repository của kho rỗng. Chứng minh thất bại diễn ra trước khi kho được đọc hoặc ghi. Sau đó lưu một object đúng với `compact: false`.

**Đầu ra cần có:** Bốn kết quả `invalid-input`, bộ đếm vẫn bằng 0/0 trước lần hợp lệ và giá trị `false` được đọc lại đúng.

<details>
<summary>Tự đối chiếu bài 2</summary>

```js
(() => {
  const api = globalThis.jsonPrefsLesson;
  const base = { theme: "light", pageSize: 10, compact: false, pinned: [] };
  const store = api.createMemoryStorage();
  const repo = api.createRepository(() => store);
  const invalid = [
    { ...base, compact: "false" },
    { ...base, pageSize: "10" },
    { ...base, pinned: ["forms", "forms"] },
    { ...base, extra: true }
  ];
  for (const input of invalid) {
    if (repo.save(input).kind !== "invalid-input") throw new Error("Đã nhận sai hợp đồng");
  }
  const before = store.calls();
  if (before.reads !== 0 || before.writes !== 0) throw new Error("Đã chạm kho quá sớm");
  if (repo.save(base).kind !== "saved") throw new Error("Bản đúng bị chặn");
  if (repo.load().value.compact !== false) throw new Error("Mất false");
})();
```

Ép `Boolean("false")` sẽ cho `true`, vì đó là một string không rỗng. Cách sửa là không nhận string ở ranh giới này, không phải thêm một phép ép kiểu nữa. Nếu giao diện muốn nhận văn bản tự do, cần một adapter riêng có thông báo lỗi rõ.

</details>

### Bài 3. Chọn biểu diễn cho kiểu không thuộc JSON

**Đề:** Ở một ví dụ tách biệt khỏi schema tùy chọn, cần lưu một bộ đếm `BigInt` và một thời điểm UTC cố định do fixture tạo. Thiết kế DTO chỉ chứa string. Viết bộ đọc kiểm tra tối đa 20 chữ số theo dạng thập phân không có số 0 thừa ở đầu, và chỉ nhận timestamp đã ở dạng ISO chuẩn đúng như producer sinh. Không viết reviver tự động cho mọi string.

**Đầu ra cần có:** Khôi phục đúng số nguyên và thời điểm mẫu, từ chối biểu diễn ngày thiếu thời gian, không làm đổi schema hoặc kho của demo chính.

<details>
<summary>Tự đối chiếu bài 3</summary>

```js
(() => {
  const count = 9007199254740993n;
  const instant = new Date("2026-01-02T00:00:00.000Z");
  const text = JSON.stringify({ count: count.toString(), at: instant.toISOString() });
  function restore(sample) {
    const dto = JSON.parse(sample);
    if (dto === null || typeof dto !== "object" || Array.isArray(dto) ||
        Object.keys(dto).length !== 2 || !Object.hasOwn(dto, "count") || !Object.hasOwn(dto, "at")) {
      throw new TypeError("Sai DTO");
    }
    if (typeof dto.count !== "string" || !/^(0|[1-9]\d{0,19})$/.test(dto.count)) {
      throw new TypeError("Sai biểu diễn bộ đếm");
    }
    if (typeof dto.at !== "string") throw new TypeError("Sai kiểu thời điểm");
    const date = new Date(dto.at);
    if (!Number.isFinite(date.getTime()) || date.toISOString() !== dto.at) {
      throw new TypeError("Thời điểm không phải dạng chuẩn đã thỏa thuận");
    }
    return { count: BigInt(dto.count), at: date };
  }
  const restored = restore(text);
  if (restored.count !== count) throw new Error("Mất độ chính xác");
  if (restored.at.getTime() !== instant.getTime()) throw new Error("Sai thời điểm");
  let rejected = false;
  try { restore('{"count":"1","at":"2026-01-02"}'); } catch { rejected = true; }
  if (!rejected) throw new Error("Đã nhận biểu diễn ngoài hợp đồng");
})();
```

Bộ đọc này dành riêng cho đúng DTO bài tập. Nó không nhận mọi cách biểu diễn ngày hợp lệ trong JavaScript, không phải thư viện lịch và không tự đoán múi giờ của người dùng. Chuỗi bộ đếm được kiểm tra trước khi đưa vào `BigInt`; fixture không tăng độ dài vô hạn.

</details>

### Bài 4. Thất bại ở cổng ghi không phải thất bại ở JSON

**Đề:** Tạo một seed hợp lệ và kho có `denyWrite: true`. Đọc thành công, sửa chủ đề trong object riêng rồi lưu. Chứng minh chuỗi mới có thể được encode nhưng repository vẫn phải báo chưa lưu. Đối chiếu raw trước/sau và số lần thử ghi.

**Đầu ra cần có:** `encoded`, tiếp theo `storage-write`, chuỗi kho giữ nguyên và đúng một lần thử ghi. Không thêm vòng retry tự động hoặc xóa key để “giải phóng chỗ”.

<details>
<summary>Tự đối chiếu bài 4</summary>

```js
(() => {
  const api = globalThis.jsonPrefsLesson;
  const seed = api.encodePrefs(api.defaults()).raw;
  const store = api.createMemoryStorage({ seed, denyWrite: true });
  const repo = api.createRepository(() => store);
  const loaded = repo.load();
  if (loaded.kind !== "valid") throw new Error("Lỗi không nằm ở bước đọc");
  const next = { ...loaded.value, theme: "dark" };
  if (api.encodePrefs(next).kind !== "encoded") throw new Error("Lỗi không nằm ở JSON");
  if (repo.save(next).kind !== "storage-write") throw new Error("Báo sai trạng thái ghi");
  if (store.peek() !== seed) throw new Error("Mock đã làm mất bản cũ");
  if (store.calls().writes !== 1) throw new Error("Số lần ghi không đúng");
  if (next.theme !== "dark") throw new Error("Bản nháp không nên bị xóa");
})();
```

Giữ bản nháp cho phép người dùng tiếp tục sửa hoặc chọn một cách lưu khác do sản phẩm thiết kế. Không hứa việc thử lại sẽ thành công nếu chưa biết nguyên nhân. Mock này không cho phép kết luận mọi loại lỗi lưu trữ thật đều có cùng cơ chế nội bộ.

</details>

### Bài 5. Bảo toàn dữ liệu chưa hiểu và kiểm tra snapshot

**Đề:** Tạo seed có `v: 2`, thêm một field mở rộng nhỏ. Thử lưu mặc định với quyền thay bản lỗi là `true`. Bản seed vẫn phải còn nguyên. Sau đó, dùng một kho khác chứa phiên bản 1 hợp lệ, sửa mảng trong kết quả `load()` và chứng minh chưa có ghi ngầm.

**Đầu ra cần có:** Phiên bản khác bị `save-blocked`, 0 lần ghi; sửa snapshot không làm chuỗi kho tự đổi.

<details>
<summary>Tự đối chiếu bài 5</summary>

```js
(() => {
  const api = globalThis.jsonPrefsLesson;
  const future = '{"v":2,"prefs":{"newChoice":"small"},"extra":true}';
  const futureStore = api.createMemoryStorage({ seed: future });
  const futureRepo = api.createRepository(() => futureStore);
  if (futureRepo.save(api.defaults(), true).kind !== "save-blocked") throw new Error("Downgrade ngầm");
  if (futureStore.peek() !== future || futureStore.calls().writes !== 0) throw new Error("Mất bản chưa hiểu");
  const seed = api.encodePrefs(api.defaults()).raw;
  const store = api.createMemoryStorage({ seed });
  const repo = api.createRepository(() => store);
  const loaded = repo.load();
  loaded.value.pinned.push("dom");
  if (store.peek() !== seed || store.calls().writes !== 0) throw new Error("Ghi ngầm");
  if (repo.load().value.pinned.length !== 0) throw new Error("Chia sẻ snapshot");
})();
```

Sao chép dữ liệu và xin quyền ghi là hai vấn đề khác nhau. Có object mới trong RAM không tự cho phép thay bản cũ. Có quyền thay một bản lỗi cũng không làm writer biết đọc phiên bản mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao văn bản `null` khác khóa chưa tồn tại, dù cả hai có thể dẫn tới giao diện mặc định?
2. Tại sao `JSON.stringify` không ném lỗi vẫn chưa chứng minh round-trip bảo toàn ý nghĩa?
3. Tại sao validator từ chối `"20"`, trong khi adapter form có thể chủ động tạo `Number` từ select?
4. Vì sao writer đọc lại một lần trước khi ghi vẫn chưa có transaction nhiều tab?
5. Khi nào hộp xác nhận thay bản ghi giả vẫn không cho phép `save` tiếp tục?
6. Một bộ kiểm tra trên Node với kho RAM đã chứng minh và chưa chứng minh điều gì?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. `getItem` trả `null` là thiếu key; string `"null"` là văn bản tồn tại, parse ra một giá trị không phải DTO. Nhánh đầu có thể lưu bản mới; nhánh sau cần chính sách thay bản lỗi, và load của cả hai không được tự ghi.
2. Field có thể bị bỏ, kiểu có thể đổi, số có thể mất ý nghĩa và identity có thể không được giữ. Phải kiểm tra hợp đồng trên các field cần bảo toàn, không chỉ kiểm tra sự vắng mặt của exception.
3. Adapter form biết nguồn select do mình dựng và có trách nhiệm chuyển biểu diễn UI. Decoder đọc ranh giới lưu trữ phải kiểm kiểu đã thỏa thuận, không tự sửa một producer hoặc bản ghi khác.
4. Giữa đọc và ghi có thể có writer khác. Cặp thao tác riêng lẻ không phải compare-and-swap; demo không xử lý tranh chấp, lock hay đồng bộ nhiều key.
5. Lỗi mở/đọc cổng và marker phiên bản chưa hỗ trợ luôn chặn. Đầu vào mới sai hợp đồng cũng chặn trước truy cập kho. Xác nhận chỉ áp dụng cho đúng loại bản lỗi mà writer phiên bản 1 được phép thay.
6. Đã có bằng chứng cho logic JSON, schema, snapshot và các nhánh mock đã xây dựng. Chưa có bằng chứng về kho native, quota thật, chính sách origin, sự bền vững, nhiều tab, render, keyboard hay AT.

</details>

## Checklist trước khi xuất bản

- [ ] Định nghĩa field nào thuộc dữ liệu cần lưu, field nào chỉ là state tạm của UI.
- [ ] Ghi rõ biểu diễn cho ngày, định danh hoặc số không phù hợp với kiểu JSON được chọn.
- [ ] Phân biệt `null` từ cổng đọc với văn bản `null`, chuỗi rỗng và dữ liệu sai cú pháp.
- [ ] Kiểm tra envelope, marker phiên bản, kiểu, miền giá trị và quy tắc field lạ.
- [ ] Không dùng truthiness để thay thế `false` hoặc các giá trị hợp lệ khác.
- [ ] Tạo snapshot mới và kiểm tra round-trip cho đúng hợp đồng, không coi JSON là clone vạn năng.
- [ ] Dùng mặc định trong RAM mà không tự ghi đè bản ghi chưa đọc hiểu được.
- [ ] Không downgrade phiên bản chưa hỗ trợ, không xóa toàn bộ kho để xử lý lỗi một key.
- [ ] Đặt mở cổng, đọc và ghi trong ranh giới lỗi phù hợp; không nhầm encode thành công với lưu thành công.
- [ ] Giới hạn dữ liệu theo chính sách cụ thể và ghi đúng đơn vị, không bịa quota hay số đo hiệu năng.
- [ ] Render văn bản dữ liệu bằng API văn bản; chỉ lưu thông tin tối thiểu, không đưa bí mật hoặc theo dõi người dùng vào mẫu.
- [ ] Tách bằng chứng Node/mock khỏi kiểm thử trình duyệt thật, quyền truy cập, nhiều tab, bàn phím và AT.

## Tổng kết

Một hàm `parse` tốt không chỉ có `try/catch`. Nó trả lời được đang thiếu dữ liệu, không đọc được dữ liệu, không hiểu cú pháp, không nhận hợp đồng hay chưa hỗ trợ phiên bản. Một hàm `save` tốt không chỉ tạo ra chuỗi: nó biết dữ liệu nào được lưu, bản ghi hiện tại có được thay không và điểm nào mới đủ để báo thành công.

Với một chức năng nhỏ, DTO rõ ràng, validator nghiêm và một chính sách phục hồi không phá dữ liệu thường có giá trị hơn bộ chuyển đổi kiểu quá thông minh. Bắt đầu bằng hợp đồng hẹp, fixture nhỏ và những invariant có thể kiểm chứng; chỉ mở rộng khi yêu cầu sản phẩm thực sự cần.

## Tài liệu tham khảo

- [ECMAScript: JSON.parse và thuật toán phân tích JSON](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): cú pháp, kết quả và reviver.
- [ECMAScript: JSON.stringify và các thuật toán tuần tự hóa](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify): mô hình duyệt giá trị, toJSON, replacer và giới hạn kiểu.
- [RFC 8259: The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): định dạng trao đổi JSON và lưu ý tương tác số/chuỗi.
- [WHATWG HTML: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface): hợp đồng string của cổng kho, lỗi và giới hạn giả định đồng bộ.
- [TC39: Well-formed JSON.stringify](https://tc39.es/proposal-well-formed-stringify/): bối cảnh escape surrogate trong biểu diễn string JSON.
- [WHATWG HTML: Safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html#safe-passing-of-structured-data): phân biệt structured cloning với biểu diễn văn bản JSON.
