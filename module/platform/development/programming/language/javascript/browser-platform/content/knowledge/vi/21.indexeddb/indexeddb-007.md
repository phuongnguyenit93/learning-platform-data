# Duyệt cursor, khoảng khóa và truy vấn theo chỉ mục

> **Trọng tâm bài học:** Chọn đúng đường tra và đọc từng kết quả theo một thứ tự có thể giải thích, kể cả khi nhiều bản ghi cùng khóa chỉ mục. **Nguyên tắc cốt lõi:** Chụp dữ liệu cần dùng trong lượt xử lý hiện tại, chỉ yêu cầu một bước tiếp theo và phân biệt hết khoảng với dừng ở giới hạn hay thất bại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt khóa của cursor, khóa chính của bản ghi và giá trị được đọc từ object store hoặc index.
2. Diễn giải cận mở, cận đóng và dự đoán kết quả truy vấn theo khoảng số trong fixture.
3. Giải thích thứ tự khóa chỉ mục rồi khóa chính, cùng tác động của bốn hướng duyệt.
4. Phân biệt `continue()`, bước nhảy theo khóa và bỏ qua một số vị trí.
5. Thiết kế một lần đọc có chủ sở hữu, giới hạn đầu ra, điểm hoàn tất và đường hủy rõ ràng.
6. Kiểm chứng logic bằng mô hình RAM mà không nhầm kết quả ấy với kiểm thử IndexedDB trong trình duyệt.

## 1. Từ câu hỏi của giao diện đến đường tra

Một màn hình học tập muốn hiện các thẻ có thời lượng từ 10 đến 20 phút. Danh sách phải tăng theo thời lượng; nếu bằng nhau, có thứ tự phụ xác định. Màn hình chỉ lấy tối đa ba thẻ trong một lượt. Người học có thể đổi bộ lọc trước khi lượt cũ xong.

Ba câu hỏi cần chốt trước khi viết vòng duyệt:

- **Tra theo gì?** Mã thẻ, thời lượng hay một tổ hợp thuộc tính.
- **Phạm vi nào?** Có lấy đúng 10 và 20 không, hay chỉ lấy phần nằm giữa.
- **Khi nào được công bố?** Nhìn thấy ba kết quả chưa đồng nghĩa việc đọc hoàn tất; hủy và lỗi không được đổi thành kết quả thành công.

Trong bài này, mọi dữ liệu đều được tạo sẵn trong mã. Demo không mở database, không truy cập storage, không gọi mạng và không đọc dữ liệu trên thiết bị. Nó là phòng thí nghiệm về lựa chọn, thứ tự và quyền sở hữu; không phải polyfill IndexedDB.

### 1.1. Catalog cố định

| id, cũng là khóa chính | Tiêu đề | minutes |
| --- | --- | --- |
| 1 | Cây DOM | 10 |
| 2 | Luồng sự kiện | 20 |
| 3 | Biểu mẫu | 10 |
| 4 | Truy vấn phần tử | 5 |
| 5 | Bố cục | 20 |
| 6 | Trạng thái giao diện | 15 |
| 7 | Lưu trữ | 25 |
| 8 | Trang kết | Không có |

`id` là số nguyên, không phải vị trí của thẻ trong một mảng đã lọc. `minutes` bị thiếu ở thẻ 8 có ý nghĩa minh họa: một đường tra theo thời lượng không nhất thiết bao phủ mọi bản ghi trong store.

Không đổi thẻ thành người thật, tài khoản, nhật ký hoạt động hoặc dữ liệu nhạy cảm. Không tăng catalog để thử giới hạn bộ nhớ. Tám bản ghi đã đủ tạo biên khoảng, khóa trùng và kết quả rỗng.

### 1.2. Kết quả cần quan sát

Với đường tra `minutes`, thứ tự tăng của cặp `(key, primaryKey)` trong mô hình là:

`(5,4), (10,1), (10,3), (15,6), (20,2), (20,5), (25,7)`.

Vì thế, khoảng đóng 10–20 trả dãy id `1,3,6,2,5`. Khoảng mở ở cả hai đầu chỉ trả `6`. Đổi hướng duyệt không đổi membership của khoảng; nó đổi thứ tự đi qua các phần tử đã thuộc khoảng.

Màn hình phải ghi riêng:

- Kết quả **đang gom**, chưa được xác nhận.
- Kết quả **lần thành công gần nhất**.
- Lý do kết thúc: đã nhận điểm hết khoảng, chạm giới hạn, hủy hoặc lỗi.

Các nhãn này là hợp đồng sản phẩm do bài thiết kế. Chúng không mô tả toàn bộ trạng thái nội bộ của database engine.

## 2. Bản đồ API thật: nguồn, khoảng, request và cursor

`openCursor()` trên index trả một request. Kết quả thành công có thể là cursor hoặc `null`; cursor của index đi theo index, không đi theo thứ tự khóa chính của store. Đây là nền tảng để đọc sơ đồ dưới đây. [Tài liệu IDBIndex.openCursor](https://developer.mozilla.org/en-US/docs/Web/API/IDBIndex/openCursor).

```mermaid
flowchart TD
  A[Câu hỏi của giao diện] --> B{Biết khóa chính?}
  B -- Có --> C[Chọn object store]
  B -- Không --> D[Chọn index phù hợp]
  C --> E[Chốt khoảng và hướng]
  D --> E
  E --> F[Mở một lượt đọc có chủ sở hữu]
  F --> G[Nhận một kết quả]
  G --> H{Có cursor?}
  H -- Không --> I[Ghi nhận hết khoảng]
  H -- Có --> J[Chụp key và primaryKey]
  J --> K[Gom DTO nhỏ]
  K --> L{Đã chạm giới hạn?}
  L -- Chưa --> M[Yêu cầu tiếp một bước]
  M --> G
  L -- Rồi --> N[Không yêu cầu thêm]
  I --> O[Chờ hoàn tất lượt đọc]
  N --> O
  O --> P[Công bố snapshot thành công]
  F --> Q[Hủy hoặc lỗi]
  Q --> R[Không công bố candidate]
```

### 2.1. Ba giá trị tại một vị trí

| Giá trị | Cursor trên store | Cursor trên index minutes |
| --- | --- | --- |
| `key` | Khóa chính | Khóa index, thí dụ 10 |
| `primaryKey` | Khóa chính | Khóa chính, thí dụ 3 |
| `value` | Giá trị bản ghi khi dùng cursor có value | Giá trị bản ghi tương ứng khi dùng cursor có value |

Một cursor gắn với nguồn và transaction. Trên index có khóa trùng, vị trí không chỉ cần khóa index mà còn liên quan khóa chính để tiếp tục đúng. Hai hướng unique bỏ các vị trí có cùng khóa index; đó không phải phép hợp nhất các object theo nội dung. [Đặc tả IndexedDB: cursor](https://w3c.github.io/IndexedDB/#cursor-concept).

Trong catalog, `key === 10` chỉ nói tới nhóm hai thẻ; `primaryKey === 3` mới chỉ ra thẻ Biểu mẫu. Dùng `key` làm khóa cho hàng UI sẽ làm hai hàng trùng định danh. Demo lưu cả hai và hiển thị cả hai.

### 2.2. Chọn dữ liệu hay chỉ cần khóa

Nếu chỉ cần định danh, nền tảng có cursor chỉ khóa qua `openKeyCursor()`. Cursor có value phù hợp khi cần dựng thẻ từ nội dung bản ghi. [Tài liệu IDBIndex.openKeyCursor](https://developer.mozilla.org/en-US/docs/Web/API/IDBIndex/openKeyCursor).

Chế độ “Chỉ khóa” của demo chỉ minh họa hình dạng đầu ra không có `value`. Core RAM vẫn có sẵn catalog; không được dùng số byte hoặc thời gian chạy của nó để tuyên bố tiết kiệm I/O native. Nó cũng không tự đọc lại value chỉ để điền tiêu đề cho đẹp.

### 2.3. Không giữ cursor làm state của màn hình

State ứng dụng mẫu giữ DTO nhỏ gồm `key`, `primaryKey`, `title`. Không giữ object cursor để một nút ở lượt tương tác sau mới gọi tiếp. Mỗi lần bắt đầu tạo chủ sở hữu mới; mỗi sự kiện được xử lý trong lượt hiện tại.

Đây là quyết định thiết kế của bài để tách dữ liệu khỏi công cụ duyệt. Các quy tắc hoạt động của transaction native còn phụ thuộc vòng đời transaction và lịch task. Mô hình bước thủ công bên dưới cố ý không tái hiện lịch đó.

## 3. Khoảng khóa là điều kiện trên khóa của nguồn

Một range gồm cận dưới, cận trên và quy tắc nhận hai đầu. Các dạng `only`, `lowerBound`, `upperBound`, `bound` và `includes` giúp biểu diễn điều kiện này. Cờ open đúng nghĩa là loại cận tương ứng. [Tài liệu IDBKeyRange](https://developer.mozilla.org/en-US/docs/Web/API/IDBKeyRange).

### 3.1. Cùng các số, khác đường tra

| Nguồn trong fixture | Điều kiện | Dãy id theo next |
| --- | --- | --- |
| store | 3 ≤ id ≤ 6 | 3,4,5,6 |
| minutes | 10 ≤ minutes ≤ 20 | 1,3,6,2,5 |
| minutes | 10 < minutes < 20 | 6 |
| minutes | minutes = 10 | 1,3 |
| minutes | minutes = 12 | Rỗng |
| minutes | Không đặt cận | 4,1,3,6,2,5,7 |

Số 12 không có kết quả là một truy vấn hợp lệ. Không dùng cùng một nhãn cho “không tìm thấy” và “không đọc được”.

### 3.2. Cận không hợp lệ khác kết quả rỗng

`bound(20,10)` có cấu hình đảo cận. Core RAM còn từ chối hai cận cùng 10 nếu loại một trong hai đầu, trước khi tạo lượt đọc; đó là **chính sách đầu vào hẹp của lab**, không phải kết luận chung về mọi phiên bản API native.

**Lưu ý đối chiếu phiên bản:** thuật toán `bound()` trong [W3C IndexedDB 3.0 Editor’s Draft, 30-10-2026](https://w3c.github.io/IndexedDB/#keyrange) đã đối chiếu chỉ từ chối thứ tự cận khi lower lớn hơn upper; hai cận bằng nhau và có đầu mở biểu diễn khoảng rỗng theo cờ membership. Không lấy assertion từ chối của lab để chứng nhận hành vi trình duyệt. Bài giữ core hẹp để phân biệt cấu hình bị lab chặn với truy vấn được lab chấp nhận nhưng không có hàng; chưa kiểm thử API native.

Ngược lại, `only(12)` được dựng bình thường, rồi điểm kết thúc xác nhận không có hàng nào. Khi test, phải giữ hai đường này riêng:

- Cấu hình sai: không cấp tài nguyên, không thay kết quả cũ.
- Truy vấn hợp lệ nhưng rỗng: hoàn tất bình thường với snapshot rỗng.

### 3.3. Giới hạn khóa số của bài

Core chỉ nhận khóa số hữu hạn. Nó không triển khai so sánh Date, binary, array hay toàn bộ miền key native. Vì catalog chỉ có số nhỏ, phép so sánh số của JavaScript đủ cho mô hình này.

Không lấy `array.sort()` mặc định, `localeCompare()` hoặc stringify làm định nghĩa tổng quát của thứ tự khóa IndexedDB. Khi làm việc với khóa native, sử dụng hợp đồng và công cụ so sánh của IndexedDB, không mở rộng hàm số trong demo bằng một phép ép chuỗi.

Với câu hỏi “cùng chủ đề, theo thời lượng”, một index tổ hợp có thể phù hợp hơn lọc sau một đường tra quá rộng. Bài không mô phỏng index tổ hợp; lựa chọn ấy cần schema và truy vấn được thiết kế cùng nhau.

## 4. Hướng duyệt, khóa trùng và bước tiếp theo

### 4.1. Bốn hướng với cùng catalog

| Hướng | Dãy id trong fixture minutes không cận |
| --- | --- |
| next | 4,1,3,6,2,5,7 |
| prev | 7,5,2,6,3,1,4 |
| nextunique | 4,1,6,2,7 |
| prevunique | 7,2,6,1,4 |

Để mô hình unique chọn một đại diện xác định, core giữ bản ghi đầu tiên theo khóa chính trong mỗi nhóm đã sắp tăng, sau đó đảo các nhóm khi cần hướng ngược. Đừng suy ra `prevunique` bằng cách lấy mảng `prev` rồi giữ phần tử đầu mỗi nhóm. Trên fixture, cách làm ấy chọn id 5 cho thời lượng 20 thay vì id 2.

Các dãy trong bảng là kết quả dự kiến của fixture, không là kết quả chạy database thật. Đối chiếu quy tắc hướng và vị trí với [mục cursor trong đặc tả IndexedDB](https://w3c.github.io/IndexedDB/#cursor-concept) khi ánh xạ sang nền tảng.

### 4.2. Continue không phải vòng while đồng bộ

`continue()` yêu cầu vị trí kế tiếp; `continue(key)` có thể nhảy tới khóa đích theo hướng, và không trả một Promise. Gọi tiếp lần hai trước khi nạp vị trí mới là lỗi trạng thái. Khóa đích phải tiến đúng chiều, không bằng hoặc lùi so với khóa hiện tại. [Tài liệu IDBCursor.continue](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/continue).

Trên fixture tại `(10,1)`:

- Không truyền đích: bước kế tiếp là `(10,3)`.
- Truyền đích 20 khi đi next: bỏ qua phần còn lại của 10 và 15, tới `(20,2)`.
- Truyền lại 10 không có nghĩa “thẻ kế trong nhóm 10”; core từ chối.
- Sau khi đã hẹn bước kế tiếp, cùng lượt không được hẹn thêm lần nữa.

Không đặt việc xử lý một cursor vào `while (cursor)` rồi gọi `continue()` lặp mà không chờ sự kiện kế tiếp.

### 4.3. Advance và tiếp tục trong nhóm trùng

`advance(count)` bỏ qua một số vị trí theo hướng; count không phải khóa cần tìm. `continuePrimaryKey(key, primaryKey)` dành cho cursor từ index với hướng next hoặc prev, cho phép diễn đạt cả hai thành phần vị trí. [Tài liệu IDBCursor.advance](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/advance), [Tài liệu IDBCursor.continuePrimaryKey](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/continuePrimaryKey).

Core có `advance()` giới hạn 1–8 để làm bài tập; nó không có `continuePrimaryKey()`. Bài không dùng một adapter thiếu tính năng rồi đặt tên như đã bao phủ toàn bộ API.

Nếu cần lưu dấu phân trang theo index không duy nhất, chỉ lưu `minutes` có thể thiếu dữ kiện. Dấu của ứng dụng phải gắn với truy vấn và hướng, đồng thời tính tới `primaryKey`. Ngay cả dấu đủ hai thành phần cũng không biến hai transaction cách nhau thành cùng một ảnh chụp dữ liệu.

## 5. Ví dụ hoàn chỉnh: giao từng vị trí bằng tay

### 5.1. Cách chạy và phạm vi

Lưu toàn bộ khối HTML sau thành tài liệu học tập riêng. Trang không tải tài nguyên ngoài. Nút “Bước kế” chỉ lấy một việc từ queue RAM; không giữ transaction native sống qua nút bấm.

1. Chọn ca `Khoảng đóng`, bấm bắt đầu.
2. Bấm bước kế năm lần để thấy năm candidate.
3. Bước tiếp theo nhận điểm hết khoảng, nhưng chưa công bố.
4. Bước tiếp theo nữa mới xác nhận hoàn tất và chuyển candidate thành kết quả.
5. Chọn `Giới hạn ba`: lần đọc không cần nhận điểm hết khoảng; nhãn thành công là chạm giới hạn, không phải đã lấy hết.
6. Chọn ca lỗi: đã thấy candidate cũng không được công bố nếu lượt đọc bị abort.

Toàn bộ fixture tối đa tám hàng; queue tối đa một việc đang chờ. Không thay factory bằng DB native, không thêm dữ liệu người dùng, mạng hay tác vụ ghi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thí nghiệm cursor RAM</title>
  <style>
    body { max-width: 68rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif; }
    button, select { font: inherit; margin: .2rem; padding: .4rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      border: 1px solid #777; padding: 1rem; }
    :focus-visible { outline: 3px solid #1565c0; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Cursor, range và index trong RAM</h1>
  <p>Chỉ mô phỏng. Không mở IndexedDB, storage hoặc mạng.</p>
  <label for="case">Ca mô phỏng</label>
  <select id="case"></select>
  <div>
    <button id="start" type="button">Bắt đầu</button>
    <button id="step" type="button">Bước kế</button>
    <button id="stop" type="button">Hủy lượt đang đọc</button>
    <button id="reset" type="button">Đặt lại lab</button>
  </div>
  <p id="status" role="status" aria-live="polite"></p>
  <h2>Trạng thái và dữ liệu tổng hợp</h2>
  <p>candidate: đang gom; committed: lần thành công gần nhất.
    selected: ca đang chạy, có thể chưa tạo kết quả thành công mới.</p>
  <pre id="output"></pre>
  <script>
  "use strict";
  globalThis.cursorLab = (() => {
    const catalog = [
      { id: 1, title: "Cây DOM", minutes: 10 },
      { id: 2, title: "Luồng sự kiện", minutes: 20 },
      { id: 3, title: "Biểu mẫu", minutes: 10 },
      { id: 4, title: "Truy vấn phần tử", minutes: 5 },
      { id: 5, title: "Bố cục", minutes: 20 },
      { id: 6, title: "Trạng thái giao diện", minutes: 15 },
      { id: 7, title: "Lưu trữ", minutes: 25 },
      { id: 8, title: "Trang kết" }
    ];
    const copy = value => JSON.parse(JSON.stringify(value));
    const namedError = (name, message) => Object.assign(new Error(message), { name });
    const number = value => {
      if (typeof value !== "number" || !Number.isFinite(value)) {
        throw namedError("DataError", "Lab chỉ nhận khóa số hữu hạn");
      }
      return value;
    };
    function range(lo = null, hi = null, lowerOpen = false, upperOpen = false) {
      if (lo !== null) number(lo);
      if (hi !== null) number(hi);
      if (typeof lowerOpen !== "boolean" || typeof upperOpen !== "boolean") {
        throw new TypeError("Cờ cận phải là boolean");
      }
      if (lo !== null && hi !== null &&
          (lo > hi || (lo === hi && (lowerOpen || upperOpen)))) {
        throw namedError("DataError", "Cặp cận không tạo range hợp lệ");
      }
      return Object.freeze({ lo, hi, lowerOpen, upperOpen });
    }
    const R = Object.freeze({
      all: () => range(),
      only: key => range(number(key), key),
      bound: (lo, hi, a = false, b = false) => range(number(lo), number(hi), a, b),
      lower: (lo, open = false) => range(number(lo), null, open, false),
      upper: (hi, open = false) => range(null, number(hi), false, open)
    });
    function includes(r, key) {
      number(key);
      return (r.lo === null || key > r.lo || (key === r.lo && !r.lowerOpen)) &&
        (r.hi === null || key < r.hi || (key === r.hi && !r.upperOpen));
    }
    function normalize(input = {}) {
      if (!input || typeof input !== "object" || Array.isArray(input)) {
        throw new TypeError("Cần cấu hình object");
      }
      const source = input.source ?? "minutes";
      const direction = input.direction ?? "next";
      const cap = input.cap ?? 8;
      const keysOnly = input.keysOnly ?? false;
      const raw = input.range ?? R.all();
      if (!["store", "minutes"].includes(source)) throw new TypeError("Nguồn không hợp lệ");
      if (!["next", "prev", "nextunique", "prevunique"].includes(direction)) {
        throw new TypeError("Hướng không hợp lệ");
      }
      if (!Number.isInteger(cap) || cap < 1 || cap > 8) throw new TypeError("cap: 1–8");
      if (typeof keysOnly !== "boolean") throw new TypeError("keysOnly phải boolean");
      if (!raw || typeof raw !== "object") throw new TypeError("range phải object");
      const checked = range(raw.lo, raw.hi, raw.lowerOpen, raw.upperOpen);
      const faultAt = input.faultAt ?? null;
      if (faultAt !== null && (!Number.isInteger(faultAt) || faultAt < 0 || faultAt > 7)) {
        throw new TypeError("faultAt: null hoặc 0–7");
      }
      const jump = input.jump ?? null;
      if (jump !== null) number(jump);
      return Object.freeze({ source, direction, cap, keysOnly,
        range: checked, faultAt, jump });
    }
    function view(input) {
      const o = normalize(input);
      let entries = catalog
        .filter(row => o.source === "store" || Object.hasOwn(row, "minutes"))
        .map(row => ({ key: o.source === "store" ? row.id : row.minutes,
          primaryKey: row.id, value: copy(row) }))
        .filter(entry => includes(o.range, entry.key))
        .sort((a, b) => a.key - b.key || a.primaryKey - b.primaryKey);
      if (o.direction.endsWith("unique")) {
        entries = entries.filter((entry, i, all) => i === 0 || entry.key !== all[i - 1].key);
      }
      if (o.direction.startsWith("prev")) entries.reverse();
      return entries.map(entry => {
        if (!o.keysOnly) return entry;
        return { key: entry.key, primaryKey: entry.primaryKey };
      });
    }
    function createScan(input, onEvent) {
      const options = normalize(input);
      if (typeof onEvent !== "function") throw new TypeError("Cần callback");
      const entries = view(options);
      let phase = "running";
      let queue = [];
      let visited = 0;
      let active = false;
      let got = false;
      let current = -1;
      function abort(reason = { kind: "cancelled", name: "AbortError" }) {
        if (phase !== "running") return false;
        phase = "aborting";
        got = false;
        queue = [() => {
          phase = "aborted";
          onEvent({ kind: "abort", reason: copy(reason) });
        }];
        return true;
      }
      function checkCurrent(position) {
        if (phase !== "running" || !active) {
          throw namedError("TransactionInactiveError", "Ngoài callback hoạt động của lab");
        }
        if (!got || position !== current) {
          throw namedError("InvalidStateError", "Đã tiến hoặc snapshot không còn quyền");
        }
      }
      function schedule(position) {
        got = false;
        queue = [() => deliver(position)];
      }
      function completeLater() {
        queue = [() => {
          phase = "complete";
          onEvent({ kind: "complete" });
        }];
      }
      function deliver(position) {
        if (phase !== "running") return;
        if (options.faultAt !== null && visited === options.faultAt) {
          abort({ kind: "error", name: "ReadError", message: "Lỗi fixture cố định" });
          return;
        }
        current = position;
        if (current >= entries.length) {
          active = true;
          try {
            onEvent({ kind: "end", cursor: null });
          } catch (error) {
            abort({ kind: "error", name: error.name, message: error.message });
          } finally {
            active = false;
          }
          if (phase === "running") completeLater();
          return;
        }
        got = true;
        active = true;
        visited += 1;
        const snapshot = copy(entries[current]);
        const cursor = Object.freeze({
          ...snapshot,
          continue(target) {
            checkCurrent(position);
            let next = current + 1;
            if (target !== undefined) {
              number(target);
              const forward = !options.direction.startsWith("prev");
              if ((forward && target <= snapshot.key) || (!forward && target >= snapshot.key)) {
                throw namedError("DataError", "Đích phải tiến đúng hướng");
              }
              while (next < entries.length &&
                     (forward ? entries[next].key < target : entries[next].key > target)) {
                next += 1;
              }
            }
            schedule(next);
          },
          advance(count) {
            checkCurrent(position);
            if (!Number.isInteger(count) || count < 1 || count > 8) {
              throw new TypeError("advance của lab chỉ nhận 1–8");
            }
            schedule(current + count);
          }
        });
        try {
          onEvent({ kind: "row", cursor });
        } catch (error) {
          abort({ kind: "error", name: error.name, message: error.message });
        } finally {
          active = false;
        }
        if (phase === "running" && got) {
          got = false;
          completeLater();
        }
      }
      schedule(0);
      return Object.freeze({
        step() {
          const task = queue.shift();
          if (!task) return false;
          task();
          return true;
        },
        abort,
        dispose() {
          phase = "disposed";
          got = false;
          queue = [];
        },
        inspect() { return { phase, queued: queue.length, visited }; }
      });
    }
    const cases = Object.freeze({
      closed: { label: "Khoảng đóng 10–20", range: R.bound(10, 20) },
      open: { label: "Khoảng mở 10–20", range: R.bound(10, 20, true, true) },
      only: { label: "Chỉ thời lượng 10", range: R.only(10) },
      empty: { label: "Không có thời lượng 12", range: R.only(12) },
      reverse: { label: "Đi ngược, có khóa trùng", direction: "prev" },
      unique: { label: "Nhóm duy nhất, đi xuôi", direction: "nextunique" },
      reverseUnique: { label: "Nhóm duy nhất, đi ngược", direction: "prevunique" },
      limited: { label: "Giới hạn ba", cap: 3 },
      jump: { label: "Từ hàng đầu nhảy tới 20", jump: 20 },
      store: { label: "Store: khóa 3–6", source: "store", range: R.bound(3, 6) },
      keys: { label: "Chỉ khóa, khoảng đóng", range: R.bound(10, 20), keysOnly: true },
      failure: { label: "Lỗi sau hai hàng", faultAt: 2 }
    });
    function controller(notify = () => {}) {
      if (typeof notify !== "function") throw new TypeError("notify phải là hàm");
      let driver = null;
      let generation = 0;
      let status = "idle";
      let selected = null;
      let candidate = [];
      let committed = [];
      let endSeen = false;
      let log = [];
      function inspect() {
        return { status, selected, generation, endSeen,
          candidate: copy(candidate), committed: copy(committed),
          log: [...log], queued: driver ? driver.inspect().queued : 0 };
      }
      function emit() { notify(inspect()); }
      function start(name) {
        if (status === "disposed") throw new Error("Controller đã tháo");
        if (!Object.hasOwn(cases, name)) throw new TypeError("Ca không tồn tại");
        const options = normalize(cases[name]);
        if (driver) driver.dispose();
        const token = ++generation;
        status = "reading";
        selected = name;
        candidate = [];
        endSeen = false;
        log = [];
        driver = createScan(options, event => {
          if (token !== generation) return;
          log.push(event.kind);
          if (event.kind === "row") {
            const c = event.cursor;
            candidate.push({ key: c.key, primaryKey: c.primaryKey,
              title: options.keysOnly ? "(chỉ khóa)" : c.value.title });
            if (candidate.length < options.cap) {
              if (candidate.length === 1 && options.jump !== null) c.continue(options.jump);
              else c.continue();
            }
          } else if (event.kind === "end") {
            endSeen = true;
          } else if (event.kind === "complete") {
            committed = copy(candidate);
            status = endSeen ? "exhausted" : "bounded";
          } else if (event.kind === "abort") {
            status = event.reason.kind === "cancelled" ? "cancelled" : "error";
            candidate = [];
            log.push(event.reason.name);
          }
        });
        emit();
      }
      return Object.freeze({
        start,
        step() {
          const changed = driver ? driver.step() : false;
          if (changed) emit();
          return changed;
        },
        stop() {
          if (!driver || !driver.abort()) return false;
          status = "cancelling";
          emit();
          return true;
        },
        dispose() {
          generation += 1;
          if (driver) driver.dispose();
          driver = null;
          status = "disposed";
          candidate = [];
          emit();
        },
        inspect
      });
    }
    return Object.freeze({ R, includes, normalize, view, createScan, controller,
      cases, catalog: () => copy(catalog) });
  })();
  </script>
  <script>
  "use strict";
  (() => {
    const L = globalThis.cursorLab;
    const choose = document.getElementById("case");
    const output = document.getElementById("output");
    const status = document.getElementById("status");
    const step = document.getElementById("step");
    const stop = document.getElementById("stop");
    const labels = {
      idle: "Chưa có lượt đọc.",
      reading: "Đang gom, chưa công bố kết quả mới.",
      cancelling: "Đã yêu cầu hủy, chờ xác nhận.",
      cancelled: "Đã hủy; không công bố candidate.",
      error: "Lượt đọc lỗi; không công bố candidate.",
      exhausted: "Thành công; đã quan sát điểm hết khoảng.",
      bounded: "Thành công; dừng ở giới hạn, chưa chứng minh hết khoảng.",
      disposed: "Lab cũ đã tháo."
    };
    for (const [name, item] of Object.entries(L.cases)) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = item.label;
      choose.append(option);
    }
    function render(s) {
      status.textContent = labels[s.status];
      output.textContent = JSON.stringify(s, null, 2);
      step.disabled = s.queued === 0;
      stop.disabled = s.status !== "reading";
    }
    let app = L.controller(render);
    render(app.inspect());
    document.getElementById("start").addEventListener("click", () => app.start(choose.value));
    step.addEventListener("click", () => app.step());
    stop.addEventListener("click", () => app.stop());
    document.getElementById("reset").addEventListener("click", () => {
      app.dispose();
      app = L.controller(render);
      render(app.inspect());
    });
  })();
  </script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế phải giữ

1. **Nguồn cố định, lịch điều khiển được.** Các hàng, thời điểm lỗi và giới hạn đều nhỏ, nên mỗi lần bấm có đầu ra dự đoán được. Queue thủ công giúp thấy sự khác nhau giữa vị trí cuối, điểm `null` và hoàn tất mà không cần làm chậm máy hay giữ tài nguyên native.
2. **Candidate và committed có nhãn riêng.** Lượt mới không xóa snapshot thành công cũ. Lỗi xóa candidate nhưng giữ committed; UI không nói snapshot cũ thuộc truy vấn đang lỗi. Người đọc cần nhìn `selected`, `status` và nhãn “lần thành công gần nhất” cùng nhau.
3. **Một chủ sở hữu điều khiển đường tiếp.** Callback chụp DTO, tự quyết định đúng một continuation hoặc không tiếp. Controller giữ generation, driver chịu queue; reset hủy quyền phát của driver cũ. Không dùng cursor như state chia sẻ giữa nhiều nút.

Các quyết định trên là chính sách của bài. Trong ứng dụng khác có thể hiển thị kết quả từng phần, nhưng phải ghi rõ đó là dữ liệu tạm và có cách loại bỏ khi transaction lỗi. Không được đổi nhãn mà giữ nguyên giả định ẩn.

### 5.3. Những điểm cố ý không giống engine

- `view()` dựng mảng và sắp xếp toàn bộ catalog RAM trước. Native cursor không được mô tả là phải làm y như thế.
- `step()` có thể được gọi sau một lần người dùng bấm khác. Đó là scheduler học tập, không là cách kéo dài transaction thật.
- Object `cursor` ở đây chứa snapshot field và phương thức một lượt. Nó không tái hiện toàn bộ getter, identity, request hay DOMException ordering của IDBCursor.
- `faultAt` là lỗi giả định do bài cài, không phải cách gây lỗi thiết bị.
- Cận chỉ là số hữu hạn; không có composite keys, Date, binary, multiEntry, cập nhật hoặc xóa trong lúc scan.
- Hoàn tất mô hình chỉ xác nhận hợp đồng RAM của bài, không chứng minh độ bền, isolation, quota, I/O hoặc khả năng hỗ trợ của trình duyệt.

Không loại bỏ các giới hạn này khi đem một phần mã vào ghi chú khác. Chúng quyết định cách diễn giải mọi assertion bên dưới.

## 6. Đọc sâu luồng điều khiển và điểm hoàn tất

### 6.1. Một hàng chưa phải một trang

Trong core, `createScan()` cấp một driver và hẹn việc đầu tiên. `step()` giao đúng một việc; callback nhận hàng rồi quyết định có hẹn việc kế không.

Thử dừng ở từng checkpoint của ca khoảng đóng:

| Checkpoint | candidate | endSeen | status | committed mới? |
| --- | --- | --- | --- | --- |
| Vừa start | 0 | false | reading | Không |
| Sau hàng thứ năm | 5 | false | reading | Không |
| Sau điểm end | 5 | true | reading | Không |
| Sau complete | 5 | true | exhausted | Có |

Ở native, sự kiện complete của transaction là điểm để biết transaction hoàn tất thành công. Không resolve một Promise tổng chỉ vì vừa thấy một request success. [Tài liệu IDBTransaction.complete](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event).

Trong mô hình, ca `limited` sau hàng thứ ba không hẹn continuation. Việc tiếp là complete, không phải end. Kết quả đã chọn được xác nhận, nhưng không có bằng chứng thực thi rằng không còn hàng khác. Nhãn `bounded` nói đúng điều đã quan sát.

### 6.2. Dừng tiếp tục khác hủy

Hai hành vi có mục đích khác nhau:

- **Đủ ba hàng:** không hẹn thêm, chờ complete, công bố ba hàng.
- **Người dùng hủy:** yêu cầu abort, chờ sự kiện abort, không công bố candidate của lượt đó.

Trong ca `failure`, hai candidate có thể đã xuất hiện. Lượt đọc sau đó lỗi, nên chúng bị loại. Nếu trước đó đã có một snapshot thành công, snapshot cũ vẫn giữ nguyên.

Nhấn reset khác với hủy một lượt: reset tháo controller cũ, xóa hàng đợi RAM của nó và tạo controller mới. Nó không xóa database, cookie hay file nào.

### 6.3. Một continuation cho mỗi vị trí

Mỗi callback hàng có quyền chọn một trong ba đường:

1. `continue()` để yêu cầu kế tiếp.
2. `continue(target)` hoặc `advance(count)` để chọn bước tiến khác.
3. Không yêu cầu thêm và để lượt đọc hoàn tất theo chính sách của lab.

Sau khi schedule, `got` thành false. Hẹn tiếp lần nữa trong cùng callback sẽ bị từ chối. Sau khi callback trở về, `active` thành false. Giữ phương thức cursor để gọi bên ngoài không hợp lệ trong lab.

Đây là máy trạng thái hẹp nhằm dạy quyền phát một bước. Nó không định nghĩa lại toàn bộ hành vi callback, microtask và transaction của nền tảng. Đặc biệt, không suy ra “mọi await đều làm transaction chết” từ cờ active đơn giản này.

### 6.4. Snapshot và quyền sửa

`catalog()`, `view()` và `inspect()` trả bản sao dữ liệu JSON nhỏ. Việc sửa snapshot để thử UI không thay catalog hoặc committed nội bộ. Không có reference bí mật cho caller cập nhật store.

Vì dữ liệu chỉ gồm số, chuỗi và array/object thuần, copy bằng JSON đáp ứng hợp đồng fixture. Đây không là thay thế tổng quát cho structured clone. Nếu đổi dữ liệu thành Date, binary hoặc kiểu không biểu diễn được bằng JSON, thiết kế copy này cần xem lại trước.

### 6.5. Lượt cũ không chiếm lại UI

Khi start mới, controller dispose driver cũ trước, rồi tăng generation. Hai lớp bảo vệ có vai trò khác nhau:

- Dispose bỏ việc chưa giao của driver cũ.
- Token generation từ chối sự kiện không thuộc lượt đang có quyền công bố.

Trong fixture này, dispose đã đủ chặn queue cũ. Token vẫn diễn đạt quyền sở hữu rõ cho controller, nhưng không được lấy đó làm bằng chứng đã thử callback native đến muộn. Các assertion chỉ kiểm việc tháo queue RAM và thay lượt.

## 7. Ánh xạ sang một hàm đọc native có phạm vi hẹp

Đoạn dưới là **mã minh họa hợp đồng**, không được gọi bởi demo HTML. Nó nhận dependency từ caller, không tự đọc `globalThis.indexedDB`, không mở database và không có dữ liệu thật đi kèm. Trong bài, chỉ kiểm syntax và dùng object giả để đối chiếu luồng.

Giả định schema đã có store `cards`, khóa chính số, index `byMinutes` theo `minutes`. Hàm chỉ minh họa một preview 1–8 hàng của catalog tổng hợp. Nó sở hữu transaction readonly vừa tạo; nó **mượn connection** nên không tự đóng connection của caller.

```javascript
function collectBoundedPreview(db, KeyRange, input) {
  const { lower, upper, cap = 3 } = input;
  if (!Number.isFinite(lower) || !Number.isFinite(upper) || lower > upper) {
    return Promise.reject(new TypeError("Cặp cận số không hợp lệ"));
  }
  if (!Number.isInteger(cap) || cap < 1 || cap > 8) {
    return Promise.reject(new TypeError("Giới hạn preview: 1–8"));
  }
  let selectedRange;
  try {
    selectedRange = KeyRange.bound(lower, upper);
  } catch (error) {
    return Promise.reject(error);
  }
  return new Promise((resolve, reject) => {
    let tx;
    let request;
    let primaryError = null;
    let settled = false;
    let endSeen = false;
    const candidate = [];
    function cleanup() {
      if (tx) {
        tx.removeEventListener("complete", complete);
        tx.removeEventListener("abort", aborted);
      }
      if (request) {
        request.onsuccess = null;
        request.onerror = null;
      }
    }
    function finish(error, result) {
      if (settled) return;
      settled = true;
      cleanup();
      if (error) reject(error);
      else resolve(result);
    }
    function complete() {
      finish(primaryError, {
        rows: candidate.map(row => ({ ...row })),
        endObserved: endSeen,
        reason: endSeen ? "exhausted" : "bounded"
      });
    }
    function aborted() {
      finish(primaryError || tx.error || new Error("Lượt đọc bị hủy"));
    }
    function fail(error) {
      primaryError ||= error;
      try { tx.abort(); }
      catch { finish(primaryError); }
    }
    try {
      tx = db.transaction("cards", "readonly");
      tx.addEventListener("complete", complete);
      tx.addEventListener("abort", aborted);
      request = tx.objectStore("cards").index("byMinutes")
        .openCursor(selectedRange, "next");
      request.onerror = () => {
        primaryError ||= request.error || new Error("Request đọc lỗi");
        // Không preventDefault: không che đường lỗi mặc định.
      };
      request.onsuccess = () => {
        try {
          const c = request.result;
          if (c === null) { endSeen = true; return; }
          const v = c.value;
          if (!Number.isInteger(c.primaryKey) || !Number.isFinite(c.key) ||
              !v || typeof v.title !== "string" || v.title.length > 80) {
            throw new TypeError("Kết quả không đúng DTO preview");
          }
          candidate.push({ key: c.key, primaryKey: c.primaryKey, title: v.title });
          if (candidate.length < cap) c.continue();
        } catch (error) { fail(error); }
      };
    } catch (error) {
      if (tx) fail(error);
      else finish(error);
    }
  });
}
```

Điểm cần đọc:

- Range được dựng trước transaction; cận sai không mở transaction rồi mới chờ UI sửa.
- Không có lời gọi mạng, timer hay hộp thoại trong handler cursor.
- Chỉ handler complete được resolve đầu ra thành công.
- `endObserved` là bằng chứng riêng; `rows.length === cap` không chứng minh còn hay hết.
- Request error không bị chặn để biến lỗi thành success giả. Hàm lưu nguyên nhân để abort có chẩn đoán hữu ích.
- Listener và handler được gỡ khi settle; mảng candidate không lộ ra trong lúc pending.
- Không có quyền abort transaction do người khác tạo: hàm dùng chính transaction nó vừa cấp.

Hàm chưa có AbortSignal, không xử lý nhiều truy vấn cùng UI và không quản lý connection lifecycle cấp ứng dụng. Muốn dùng thật phải thêm hợp đồng của ứng dụng và kiểm thử native riêng; việc compile hoặc chạy với fake không xác nhận các nhánh scheduler của engine.

Ngoài ra, input của ví dụ là object tin cậy do ứng dụng dựng. Một API nhận dữ liệu tùy ý cần validate cả hình dạng input ở ranh giới trước khi destructure. Đừng quảng bá ví dụ hẹp thành thư viện chung cho mọi caller.

## 8. Bộ kiểm thử lõi có thể chạy lại

Mở demo học tập riêng, rồi chạy khối sau trong cùng ngữ cảnh có `cursorLab`. Khối test không gọi API storage hay mạng. Các vòng lặp chỉ bơm tối đa 12 việc cho một fixture.

`ok()` ném lỗi ngay khi một bất biến sai. Không dựa vào `console.assert` rồi vẫn in “PASS” sau một lần thất bại. Kết quả cuối in số assertion thực sự đã đi qua.

```javascript
(() => {
  const L = globalThis.cursorLab;
  let assertions = 0;
  function ok(value, label) {
    assertions += 1;
    if (!value) throw new Error("FAIL: " + label);
  }
  function eq(a, b, label) {
    ok(JSON.stringify(a) === JSON.stringify(b), label);
  }
  function throws(fn, name, label) {
    let error = null;
    try { fn(); } catch (caught) { error = caught; }
    ok(error && error.name === name, label);
  }
  function drain(owner) {
    for (let i = 0; i < 12; i += 1) {
      if (!owner.step()) return owner.inspect();
    }
    throw new Error("Queue không kết thúc trong giới hạn fixture");
  }
  const ids = rows => rows.map(row => row.primaryKey);
  const specs = [
    ["closed", [1, 3, 6, 2, 5], "exhausted"],
    ["open", [6], "exhausted"],
    ["only", [1, 3], "exhausted"],
    ["empty", [], "exhausted"],
    ["reverse", [7, 5, 2, 6, 3, 1, 4], "exhausted"],
    ["unique", [4, 1, 6, 2, 7], "exhausted"],
    ["reverseUnique", [7, 2, 6, 1, 4], "exhausted"],
    ["limited", [4, 1, 3], "bounded"],
    ["jump", [4, 2, 5, 7], "exhausted"],
    ["store", [3, 4, 5, 6], "exhausted"],
    ["keys", [1, 3, 6, 2, 5], "exhausted"],
    ["failure", [], "error"]
  ];
  for (const [name, expected, state] of specs) {
    const app = L.controller();
    app.start(name);
    const end = drain(app);
    eq(ids(end.committed), expected, name + " ids");
    eq(end.status, state, name + " trạng thái");
    eq(end.queued, 0, name + " queue đã dọn");
  }
  throws(() => L.R.bound(20, 10), "DataError", "cận đảo");
  throws(() => L.R.bound(10, 10, true, false), "DataError", "hai cận bằng, loại đầu");
  throws(() => L.R.only(NaN), "DataError", "NaN không vào fixture");
  throws(() => L.normalize({ cap: 0 }), "TypeError", "cap zero");
  throws(() => L.normalize({ direction: "up" }), "TypeError", "hướng lạ");
  eq(L.includes(L.R.lower(10, true), 10), false, "loại cận dưới");
  eq(L.includes(L.R.upper(20), 20), true, "nhận cận trên");
  const app = L.controller();
  app.start("closed");
  for (let i = 0; i < 5; i += 1) app.step();
  eq(app.inspect().candidate.length, 5, "đã nhận năm hàng");
  eq(app.inspect().committed, [], "chưa công bố ở hàng cuối");
  app.step();
  eq(app.inspect().endSeen, true, "đã thấy hết khoảng");
  eq(app.inspect().status, "reading", "vẫn chờ complete");
  app.step();
  eq(app.inspect().status, "exhausted", "complete xác nhận");
  const saved = app.inspect().committed;
  app.start("failure");
  drain(app);
  eq(app.inspect().committed, saved, "lỗi giữ snapshot cũ");
  eq(app.inspect().candidate, [], "lỗi bỏ candidate");
  app.start("closed");
  app.step();
  ok(app.stop(), "hủy được lượt đang chạy");
  eq(app.inspect().status, "cancelling", "hủy chưa xác nhận");
  drain(app);
  eq(app.inspect().status, "cancelled", "abort xác nhận hủy");
  eq(app.inspect().committed, saved, "hủy không đè kết quả cũ");
  ok(!app.stop(), "hủy lại không có tác dụng");
  app.start("reverse");
  app.step();
  app.start("only");
  drain(app);
  eq(ids(app.inspect().committed), [1, 3], "lượt mới có quyền công bố");
  const external = app.inspect();
  external.committed[0].title = "Sửa snapshot";
  ok(app.inspect().committed[0].title !== "Sửa snapshot", "không lộ reference");
  let held;
  const sequence = [];
  const driver = L.createScan({}, event => {
    if (event.kind !== "row") return;
    held = event.cursor;
    sequence.push(held.primaryKey);
    held.advance(2);
    throws(() => held.continue(), "InvalidStateError", "không tiến hai lần");
  });
  drain(driver);
  eq(sequence, [4, 3, 2, 7], "advance theo vị trí");
  throws(() => held.continue(), "TransactionInactiveError", "không gọi ngoài callback");
  const one = L.createScan({}, event => {
    if (event.kind !== "row") return;
    throws(() => event.cursor.continue(event.cursor.key), "DataError", "đích bằng khóa");
  });
  drain(one);
  eq(one.inspect().visited, 1, "không continue thì chỉ một hàng");
  const old = L.createScan({}, () => { throw new Error("Không được giao"); });
  old.dispose();
  ok(!old.step(), "dispose bỏ việc đang hẹn");
  eq(old.inspect().phase, "disposed", "driver đã tháo");
  const keys = L.view({ keysOnly: true });
  ok(!Object.hasOwn(keys[0], "value"), "key-only không lộ value");
  eq(L.view({ source: "store" }).length, 8, "store có tám hàng");
  eq(L.view({ source: "minutes" }).length, 7, "index thiếu một hàng");
  console.log("PASS", assertions, "assertions của mô hình RAM");
})();
```

### 8.1. Vì sao test cả trạng thái và danh sách?

Test chỉ so dãy id có thể bỏ lọt việc công bố quá sớm. Test chỉ so `status` có thể bỏ lọt mất khóa trùng. Vì thế mỗi fixture có ba kiểm tra độc lập: dữ liệu, trạng thái cuối và queue đã dọn.

Các checkpoint trước complete bảo vệ một lỗi khác: một hàng thành công làm UI tưởng toàn lượt đã xong. Ca hủy và ca lỗi bảo vệ việc giữ kết quả trước, không chỉ khả năng đi hết danh sách.

### 8.2. Ma trận chạy tay bổ sung

| Thao tác | Quan sát phải có |
| --- | --- |
| Khoảng rỗng, một bước | endSeen true, vẫn reading |
| Khoảng rỗng, hai bước | exhausted, committed rỗng |
| Giới hạn ba, ba bước | ba candidate, chưa committed mới |
| Giới hạn ba, bốn bước | bounded, endSeen false |
| Đang đọc một hàng rồi hủy | cancelling; bước sau cancelled |
| Đang đọc rồi start ca khác | log và candidate của lượt mới không lẫn lượt cũ |
| Đổi select nhưng chưa start | Lượt đang đọc vẫn là selected cũ |
| Reset khi đang chờ | Controller mới idle, không còn queue cũ |

Đổi select chỉ chọn cấu hình cho lần start sau. Tách lựa chọn UI chưa áp dụng khỏi truy vấn đã chạy giúp người đọc không phải đoán snapshot đang thuộc bộ lọc nào.

### 8.3. Bằng chứng và điều chưa được thử

Khối test mô hình có thể chạy bằng JavaScript thuần với core đã tách. Việc parse HTML script chỉ chứng minh cú pháp; DOM shim chỉ kiểm logic render và sự kiện giả định. Không tầng nào trong đó chứng minh đã thử bàn phím, screen reader, CSS layout hoặc scheduler IndexedDB thật.

Không có phép đo hiệu năng trong bài. Số lần `step` thuộc hợp đồng fixture, không chuyển được thành số task, số lần I/O, số byte được engine đọc hoặc milliseconds trong trình duyệt.

### 8.4. Bằng chứng khi soạn bài

Mã trích lại từ chính Markdown đã lưu được kiểm trên **Node v24.24.0** với dữ liệu tổng hợp:

- Bộ test công bố ở mục 8: **70 assertions PASS**.
- Kiểm bổ sung thứ tự, snapshot, quyền continuation cũ, lỗi callback, hủy và tháo controller: **67 assertions PASS**.
- DOM/event shim của HTML: **35 assertions PASS**, gồm chọn ca, complete, hủy, lỗi, reset và nhãn key-only.
- Hàm minh họa ở mục 7 chạy với transaction/request/range **giả**, không database: **30 assertions PASS** về pending trước complete, lỗi, cleanup và quyền mượn connection.
- **9 đơn vị JavaScript/script** parse PASS; cả **5 lời giải** thực thi PASS. Chín fenced blocks đóng đủ.

Các bẫy truy cập đặt trên native storage, IndexedDB và primitive mạng trong ngữ cảnh test không bị gọi. Những con số trên là bằng chứng cho mã và fixture hữu hạn này; không là số test conformance của IndexedDB.

**Chưa kiểm thử:** IndexedDB native, task/microtask scheduler của trình duyệt, I/O, isolation, quota, persistence, tab/partition, CSS rendering, bàn phím, công nghệ hỗ trợ và hiệu năng.

### 8.5. Kiểm chứng độc lập ở Phase 2

Từ chính bản Markdown, trên **Node v24.24.0**, bộ test công bố được chạy lại với **70 assertions PASS**. Kiểm tra độc lập có **150 assertions PASS** về ma trận nguồn/hướng/range, biên số, bước nhảy, quyền continuation, end/complete, hủy và snapshot; cả **5 lời giải** thực thi PASS.

Hàm preview ở mục 7 đi qua **70 assertions với transaction/request/range giả**, gồm pending trước complete, lỗi cấu hình không mở transaction, giữ lỗi chính, dọn handler và không đóng connection mượn. HTML đi qua **33 assertions DOM/event-shim** cho lựa chọn chưa áp dụng, giới hạn, lỗi, hủy, key-only và reset. **9 đơn vị JavaScript/script** compile PASS. Không gọi IndexedDB, storage, cookie hoặc primitive mạng native.

Đối chiếu độc lập đặc tả W3C về vị trí index, hai hướng unique, range và continuation; điểm khác biệt của chính sách equal-open đã ghi tại mục 3.2. Các kiểm tra fake/shim không xác nhận engine, I/O, lịch task, tab, CSS, bàn phím, công nghệ hỗ trợ hay hiệu năng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Hai thẻ thời lượng 10 ghi đè nhau ở UI | Dùng khóa index làm định danh hàng | Giữ primaryKey; kiểm dãy 1,3 có đủ |
| Tưởng khoảng 10–20 chỉ có ba hàng | Đếm giá trị distinct thay vì record | Chạy closed, kiểm năm primaryKey |
| Khoảng mở vẫn nhận 10 hoặc 20 | Đọc sai cờ open | Kiểm riêng membership hai cận và 15 |
| Chọn byMinutes nhưng range dùng id | Trộn khóa nguồn với khóa chính | Ghi nguồn ngay cạnh cấu hình range |
| nextunique bị dùng để lấy mọi thẻ | Nhầm nhóm duy nhất với record duy nhất | Dùng next cho danh sách đầy đủ |
| prevunique chọn id 5 ở nhóm 20 | Đảo toàn bộ rồi mới giữ đại diện theo cách sai | Dự đoán cặp khóa và đối chiếu 7,2,6,1,4 |
| while gọi continue liên tục | Coi continuation là bước đồng bộ trả cursor mới | Chỉ yêu cầu một lần trong một callback |
| continue(10) lỗi khi đang ở 10 | Nhầm đích khóa với tiến trong nhóm | continue() hoặc cơ chế hai thành phần phù hợp |
| Có ba candidate là báo xong | Bỏ qua điểm hoàn tất | Chỉ công bố khi complete |
| cap bằng số hàng thật thì báo hết | Chưa nhận điểm kết thúc nhưng suy diễn | Nhãn bounded; không khẳng định còn hay hết |
| Hủy vẫn thay kết quả trước | Commit candidate trên mọi đường kết thúc | Abort loại candidate, giữ snapshot cũ |
| Bài test mock PASS thành chứng nhận native | Không phân tách nguồn bằng chứng | Ghi rõ RAM/DOM shim và native NOT_TESTED |

## Bài thực hành

Mỗi bài dùng fixture mới, cùng tám bản ghi tổng hợp. Không nối storage native, mạng hay dữ liệu người dùng. Đề và lời giải được tách để có thể tự dự đoán trước.

### Bài 1. Ma trận hai đầu

Viết `boundaryMatrix()` trả dãy id cho bốn tổ hợp cận mở/đóng của 10–20, theo thứ tự: cả hai đóng; mở dưới; mở trên; cả hai mở. Không đổi catalog.

Điều kiện đạt: bảng trả đúng số hàng và hai nhóm khóa trùng không bị vô tình khử.

<details>
<summary>Mở lời giải Bài 1</summary>

```javascript
function boundaryMatrix() {
  const L = globalThis.cursorLab;
  return [[false, false], [true, false], [false, true], [true, true]]
    .map(([a, b]) => L.view({ range: L.R.bound(10, 20, a, b) })
      .map(entry => entry.primaryKey));
}
const expectedMatrix = [[1, 3, 6, 2, 5], [6, 2, 5], [1, 3, 6], [6]];
if (JSON.stringify(boundaryMatrix()) !== JSON.stringify(expectedMatrix)) {
  throw new Error("Sai ma trận cận");
}
```

Mở dưới loại cả nhóm thời lượng 10, không chỉ loại một bản ghi. Mở trên cũng loại cả nhóm 20. Range đặt điều kiện trên khóa index, không đặt điều kiện “bỏ hàng đầu/cuối”.

</details>

### Bài 2. Hai hướng unique có phải ảnh đảo của prev?

Viết hàm trả ba dãy: prev, nextunique và prevunique. Chỉ ra vì sao “giữ phần tử đầu mỗi nhóm của prev” chọn sai đại diện theo hợp đồng của fixture.

Điều kiện đạt: kiểm cả cặp key/primaryKey của nhóm 20, không chỉ kiểm số nhóm.

<details>
<summary>Mở lời giải Bài 2</summary>

```javascript
function compareDirections() {
  const L = globalThis.cursorLab;
  const result = {};
  for (const direction of ["prev", "nextunique", "prevunique"]) {
    result[direction] = L.view({ direction }).map(e => [e.key, e.primaryKey]);
  }
  return result;
}
const directions = compareDirections();
if (JSON.stringify(directions.prevunique) !==
    JSON.stringify([[25, 7], [20, 2], [15, 6], [10, 1], [5, 4]])) {
  throw new Error("Sai đại diện unique");
}
if (directions.prev[1][1] !== 5 || directions.prevunique[1][1] !== 2) {
  throw new Error("Chưa phân biệt thứ tự với đại diện nhóm");
}
```

prev đi qua cả hai bản ghi 20, theo thứ tự ngược. prevunique giữ đại diện đầu của nhóm có khóa chính nhỏ hơn trong mô hình và đổi chiều các nhóm. Nó không có nhiệm vụ chọn thẻ “mới nhất”, vì fixture chưa có trường hay index mô tả yêu cầu ấy.

</details>

### Bài 3. Không công bố trước khi hoàn tất

Dùng controller, chạy ca limited. Chụp snapshot ngay sau hàng thứ ba rồi sau bước kế tiếp. Trả lại hai snapshot và kiểm trạng thái, số hàng cùng endSeen.

Điều kiện đạt: trước complete chưa có committed mới; sau complete là bounded, không phải exhausted.

<details>
<summary>Mở lời giải Bài 3</summary>

```javascript
function inspectLimitBoundary() {
  const app = globalThis.cursorLab.controller();
  app.start("limited");
  for (let i = 0; i < 3; i += 1) app.step();
  const before = app.inspect();
  app.step();
  const after = app.inspect();
  if (before.candidate.length !== 3 || before.committed.length !== 0 ||
      before.status !== "reading") throw new Error("Công bố quá sớm");
  if (after.committed.length !== 3 || after.endSeen ||
      after.status !== "bounded") throw new Error("Sai ý nghĩa giới hạn");
  return { before, after };
}
inspectLimitBoundary();
```

Một giới hạn đầu ra là chính sách ứng dụng. Nếu bỏ yêu cầu tiếp sau hàng thứ ba, ứng dụng có ít thông tin hơn một lượt đã quan sát điểm end. Nhãn cần phản ánh khác biệt ấy.

</details>

### Bài 4. Advance có phải nhảy tới khóa?

Tạo scan minutes theo prev, và sau mỗi hàng dùng advance(2). Tìm dãy primaryKey. Sau đó tạo scan next, từ hàng đầu nhảy tới khóa 17 một lần, rồi tiếp từng bước. Không thêm khóa 17 vào catalog.

Điều kiện đạt: bước nhảy không đòi khóa đích phải tồn tại, nhưng vẫn theo đúng hướng và range.

<details>
<summary>Mở lời giải Bài 4</summary>

```javascript
function twoMovementExamples() {
  const L = globalThis.cursorLab;
  function run(options, move) {
    const found = [];
    const driver = L.createScan(options, event => {
      if (event.kind !== "row") return;
      found.push(event.cursor.primaryKey);
      move(event.cursor, found.length);
    });
    for (let i = 0; i < 12; i += 1) if (!driver.step()) return found;
    throw new Error("Quá giới hạn lịch fixture");
  }
  const skipPositions = run({ direction: "prev" }, c => c.advance(2));
  const jumpKey = run({}, (c, n) => n === 1 ? c.continue(17) : c.continue());
  if (JSON.stringify(skipPositions) !== JSON.stringify([7, 2, 3, 4])) {
    throw new Error("advance bị hiểu như giá trị key");
  }
  if (JSON.stringify(jumpKey) !== JSON.stringify([4, 2, 5, 7])) {
    throw new Error("Sai vị trí sau đích 17");
  }
  return { skipPositions, jumpKey };
}
twoMovementExamples();
```

Vị trí thỏa đích 17 đầu tiên theo next là key 20, primaryKey 2. Advance(2) chỉ đếm vị trí trong thứ tự đã chọn; nó không tìm key bằng 2.

</details>

### Bài 5. Giữ kết quả cũ khi lượt mới lỗi hoặc hủy

Chạy ca only thành công. Lần tiếp theo chạy failure; lần sau nữa chạy closed nhưng hủy sau một hàng. Trả ba snapshot cuối.

Điều kiện đạt: committed luôn giữ hai id 1,3 sau lỗi và hủy; candidate rỗng khi đã xác nhận abort; queue không còn việc. Không biến lỗi thành kết quả rỗng thành công.

<details>
<summary>Mở lời giải Bài 5</summary>

```javascript
function preservePreviousResult() {
  const app = globalThis.cursorLab.controller();
  function drain() {
    for (let i = 0; i < 12; i += 1) {
      if (!app.step()) return app.inspect();
    }
    throw new Error("Quá giới hạn fixture");
  }
  app.start("only");
  const success = drain();
  app.start("failure");
  const failure = drain();
  app.start("closed");
  app.step();
  app.stop();
  const cancelled = drain();
  for (const snapshot of [success, failure, cancelled]) {
    if (JSON.stringify(snapshot.committed.map(r => r.primaryKey)) !== "[1,3]") {
      throw new Error("Mất snapshot thành công");
    }
    if (snapshot.queued !== 0) throw new Error("Queue chưa dọn");
  }
  if (failure.status !== "error" || cancelled.status !== "cancelled" ||
      failure.candidate.length || cancelled.candidate.length) {
    throw new Error("Đường abort không đúng");
  }
  return { success, failure, cancelled };
}
preservePreviousResult();
```

Giữ kết quả trước không có nghĩa nó đáp ứng truy vấn mới. Giao diện phải cho biết trạng thái lỗi/hủy và nguồn gốc snapshot cũ. Khi thiết kế UI thật, đừng chỉ render committed mà bỏ nhãn selected và status.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng key 10 vẫn có hai hàng, và định danh hàng nên lấy gì trong bài này?
2. Vì sao only(12) rỗng không giống bound(20,10) bị từ chối?
3. Vì sao ba hàng đã nhận chưa đủ để công bố thành công?
4. Khi cap trùng đúng số hàng của nguồn, vì sao nhãn bounded vẫn trung thực?
5. Continue(20) từ key 10 khác advance(2) ở thông tin nào?
6. Vì sao PASS trong mô hình RAM không xác nhận transaction native sống qua một nút bấm?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Key của index là giá trị tra, có thể lặp; primaryKey phân biệt các thẻ. Trong catalog, id 1 và 3 cùng minutes 10.
2. Truy vấn thứ nhất có hợp đồng hợp lệ nhưng không có phần tử phù hợp. Truy vấn thứ hai có cặp cận sai trước khi scan; không được che lỗi cấu hình thành “không tìm thấy”.
3. Candidate chưa đi qua điểm complete. Ca lỗi sau khi có candidate chứng minh vì sao chốt theo row là sai.
4. Ứng dụng đã tự dừng continuation mà chưa nhận end, nên chưa quan sát được hết khoảng. Cũng không nên khẳng định chắc còn dữ liệu chỉ từ nhãn này.
5. Continue nhận khóa đích theo hướng; advance nhận số vị trí phải tiến. Khóa đích có thể không xuất hiện mà vẫn có vị trí kế phù hợp.
6. Queue thủ công là thiết kế dạy học. Nó không dùng task source, trạng thái transaction hay I/O của IndexedDB; bằng chứng của hai hệ khác nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Viết rõ nguồn là store hay index, cùng khóa mà range đang lọc.
- [ ] Có expected order cho các cặp key/primaryKey, đặc biệt ở nhóm trùng.
- [ ] Chọn cận mở/đóng bằng yêu cầu dữ liệu, không bằng việc thử đến khi UI đẹp.
- [ ] Giữ riêng lỗi cấu hình và kết quả hợp lệ nhưng rỗng.
- [ ] Dùng primaryKey để định danh record trong ví dụ, không gộp theo key index.
- [ ] Mỗi vị trí chỉ phát một continuation hoặc dừng tiếp có chủ đích.
- [ ] Có giới hạn đầu ra hữu hạn; không tuyên bố giới hạn này đo được I/O hay bộ nhớ engine.
- [ ] Chụp DTO cần dùng, không đưa cursor đang hoạt động vào state lâu dài.
- [ ] Chỉ công bố candidate sau điểm hoàn tất thành công của lượt đọc.
- [ ] Hủy/lỗi không sửa snapshot trước; UI vẫn nói rõ trạng thái và truy vấn.
- [ ] Không đưa dữ liệu người dùng, kho native hoặc mạng vào fixture này.
- [ ] Tách bằng chứng logic RAM/DOM shim khỏi kiểm thử native, bàn phím, AT và hiệu năng.

## Tổng kết

Một truy vấn tốt bắt đầu bằng nguồn, khoảng và thứ tự, sau đó mới đến cách tiến cursor. Trong catalog nhỏ này, khác biệt giữa key và primaryKey quyết định việc giữ đủ bản ghi trùng; khác biệt giữa hàng cuối, điểm hết khoảng và complete quyết định thông báo thành công có đúng không.

Bài cung cấp một mô hình đủ nhỏ để dự đoán và phản bác bằng assertion. Nó không cố giữ database thật sống qua thao tác UI, không đo tốc độ engine và không mở rộng quyền đọc dữ liệu. Khi chuyển sang ứng dụng native, giữ lại các bất biến về đầu ra và quyền sở hữu, rồi kiểm chứng adapter và lịch hoạt động bằng bộ kiểm thử phù hợp riêng.

## Tài liệu tham khảo

Các liên kết dưới đây là đặc tả và tài liệu API chính thức đã đối chiếu khi soạn ngày **17/12/2026**. Editor’s Draft có thể thay đổi; không xem mô hình hay các fixture trong bài là thuật toán của engine.

1. [W3C Indexed Database API: cursor](https://w3c.github.io/IndexedDB/#cursor-concept), [key range](https://w3c.github.io/IndexedDB/#keyrange): nền tảng về nguồn, vị trí, hướng và khoảng khóa.
2. [MDN: IDBIndex.openCursor](https://developer.mozilla.org/en-US/docs/Web/API/IDBIndex/openCursor): request và kết quả khi mở cursor trên index.
3. [MDN: IDBKeyRange](https://developer.mozilla.org/en-US/docs/Web/API/IDBKeyRange): biểu diễn cận, cờ open và kiểm membership.
4. [MDN: IDBCursor.continue](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/continue), [advance](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/advance): tiến theo khóa hoặc số vị trí.
5. [MDN: IDBCursor.continuePrimaryKey](https://developer.mozilla.org/en-US/docs/Web/API/IDBCursor/continuePrimaryKey): continuation có cả key lẫn primaryKey và giới hạn hướng/nguồn.
6. [MDN: IDBIndex.openKeyCursor](https://developer.mozilla.org/en-US/docs/Web/API/IDBIndex/openKeyCursor): đường đọc chỉ khóa.
7. [MDN: IDBTransaction complete event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event): điểm xác nhận transaction thành công.
8. [MDN: IDBFactory.cmp](https://developer.mozilla.org/en-US/docs/Web/API/IDBFactory/cmp): công cụ so sánh khóa native, khác phép so sánh số hẹp trong fixture.
