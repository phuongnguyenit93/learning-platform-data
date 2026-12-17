# Mô hình database, object store, key và index

> **Trọng tâm bài học:** Nhận diện bản ghi bằng khóa chính và chọn đường tìm bằng chỉ mục mà không nhầm dữ liệu với cấu trúc tra cứu. **Nguyên tắc cốt lõi:** Mỗi lần thay bản ghi phải giữ nhất quán giữa store và các index; một kết quả đọc là dữ liệu để dùng, không phải quyền sửa trực tiếp bản ghi đang lưu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ quan hệ database → object store → record và phân biệt nó với database connection, transaction, request.
2. Phân biệt giá trị key với quy tắc `keyPath`, khóa nằm trong value với khóa truyền riêng.
3. Dự đoán tra cứu theo khóa chính, theo index không duy nhất và theo index duy nhất trên một bộ dữ liệu nhỏ.
4. Giải thích vì sao một bản ghi có thể không xuất hiện trong một index, dù vẫn tồn tại trong store.
5. Kiểm chứng thêm mới, thay thế và lỗi trùng khóa mà không để lại index cũ hoặc sửa dở dữ liệu.
6. Chỉ ra giới hạn của mô hình RAM trong bài trước khi kết luận về IndexedDB thật.

## 1. Bắt đầu từ câu hỏi cần trả lời

Giả sử một giao diện học JavaScript cần hiển thị ba thẻ nội dung tổng hợp. Mỗi thẻ có mã ổn định, một slug dùng trong menu, chủ đề và tiêu đề. Người học cần mở thẻ `c2`, liệt kê các thẻ chủ đề `dom`, hoặc tìm thẻ có slug `request-basics`.

Ba thao tác nghe gần giống nhau nhưng không hỏi cùng một thứ:

- “Thẻ có mã `c2` là gì?” dùng **định danh chính**.
- “Những thẻ nào thuộc `dom`?” dùng **thuộc tính có thể lặp**.
- “Thẻ có slug này là gì?” dùng **thuộc tính được ứng dụng yêu cầu duy nhất**.

Nếu đưa cả ba ý nghĩa vào một biến tên `key`, mã dễ chạy nhưng người đọc khó biết đang tra ở đâu. Nếu coi mọi thuộc tính đều có index sẵn, thiết kế lại hứa nhiều hơn cấu trúc thực sự có. Nếu chỉ giữ một `Map` từ topic đến một card, thẻ sau sẽ làm mất thẻ trước khi chúng cùng chủ đề.

Bài này xây một phòng thí nghiệm nhỏ để quan sát những khác biệt đó. Toàn bộ dữ liệu tự sinh, không có người dùng thật, tài khoản, cookie, token hay nội dung cá nhân. Demo chỉ dùng RAM của trang. Nó **không gọi `indexedDB`, Web Storage, Cache API hoặc mạng**, không tạo hay xóa database trên trình duyệt.

Đầu ra cần đạt không phải một thư viện IndexedDB. Đó là khả năng nhìn vào một schema, một cặp khóa–value và một câu hỏi truy vấn rồi giải thích đường đi và bất biến phải bảo vệ.

### 1.1. Bộ dữ liệu dùng xuyên suốt

```json
[
  {"id":"c1","slug":"dom-tree","topic":"dom","title":"Cây DOM","series":"core"},
  {"id":"c2","slug":"request-basics","topic":"network","title":"Yêu cầu mẫu"},
  {"id":"c3","slug":"event-path","topic":"dom","title":"Đường đi sự kiện","series":"core"}
]
```

`c1`, `c2`, `c3` là định danh tổng hợp; `dom`, `network`, `core` là nhãn trong fixture. Không dùng mã người học hoặc địa chỉ thật để làm bài khó hơn. Mỗi lần chạy ca kiểm tra đều bắt đầu từ một thế giới mới.

### 1.2. Điều kiện thành công có thể nhìn thấy

| Câu hỏi | Kết quả mong đợi trong fixture |
| --- | --- |
| Đọc khóa chính `c2` | Thẻ có slug `request-basics` |
| Đọc index `byTopic`, khóa `dom` | Hai thẻ `c1`, `c3`, không mất thẻ nào |
| Đọc index `bySlug`, khóa `dom-tree` | Một thẻ `c1` |
| Đọc index `bySeries`, khóa `core` | `c1`, `c3`; `c2` không tham gia index này |
| Thêm lại `c1` bằng lệnh thêm mới | Bị từ chối, snapshot trước và sau giống nhau |
| Thay `c1` bằng slug/topic mới | Khóa chính giữ nguyên, đường tra cũ mất đi, đường tra mới có mặt |
| Sửa object vừa nhận từ lệnh đọc | Store không đổi nếu chưa có lệnh ghi mới |

Đây là tiêu chí cho mô hình của bài. Chúng không phải kết quả đo độ bền đĩa, thời gian đáp ứng hay cách trình duyệt lập lịch transaction.

## 2. Từ vựng nền tảng và bản đồ suy nghĩ

Tóm tắt đối chiếu chuẩn: database chứa object store; record có primary key và value. Key path chỉ cách lấy key từ value. Index ánh xạ index key đến primary key và được duy trì cùng thay đổi record; cờ unique ngăn trùng index key. Store có thể dùng khóa in-line hoặc out-of-line. Key thuộc các nhóm number, date, string, binary, array hợp lệ, không phải mọi giá trị JavaScript. Schema đổi qua upgrade transaction; thao tác dữ liệu dùng transaction và request. [W3C Indexed Database API 3.0](https://www.w3.org/TR/IndexedDB-3/#constructs).

Đừng đọc mũi tên trong hình dưới như một chuỗi gọi hàm native. Nhánh trái mô tả **cấu trúc dữ liệu**; nhánh phải nhắc **đường truy cập API thật**. Demo chỉ thực hiện phần mô hình, không tạo các handle native bên phải.

```mermaid
flowchart TD
  A["Câu hỏi của giao diện"] --> B{"Biết primary key?"}
  B -->|Có| C["Tra object store"]
  B -->|Không| D{"Có index đúng thuộc tính?"}
  D -->|Có| E["Tra index key"]
  E --> F["Nhận primary key tham chiếu"]
  F --> C
  D -->|Không| G["Thiết kế đường đọc khác, không đoán"]
  C --> H["Nhận bản dữ liệu tách biệt"]
  I["Database logic"] --> J["cards store"]
  I --> K["labels store"]
  J --> L["bySlug unique"]
  J --> M["byTopic không unique"]
  J --> N["bySeries có thể thiếu entry"]
  O["API thật: connection"] --> P["transaction có scope/mode"]
  P --> Q["store hoặc index handle"]
  Q --> R["request và kết quả bất đồng bộ"]
```

### 2.1. Cấu trúc và handle không phải một

Trong lab, `schema()` trả một object mô tả hai store. Nó giống bản thiết kế để quan sát, không phải một `IDBDatabase`. `getCard()` trả object kết quả do ta thiết kế, không phải `IDBRequest`. Các tên này cố tình khác API thật để tránh thay nhầm mock vào ứng dụng.

Hãy dùng hai cột khi đọc mã:

| Cấu trúc muốn nói đến | Đối tượng trong lab để quan sát |
| --- | --- |
| Database của danh mục | Tên cố định `catalog-model`, version mô tả là 1 |
| Store chứa card | `cards`, một tập bản ghi có `id` |
| Store nhãn phụ | `labels`, một tập riêng với khóa truyền ngoài value |
| Primary key của card | Chuỗi `c1` đến `c9`, tối đa sáu record cùng lúc |
| Index theo slug | Danh sách cặp `[slug, id]` có ràng buộc không trùng slug |
| Index theo topic | Nhiều cặp có thể cùng topic nhưng khác `id` |
| Value đọc ra | Bản sao DTO, không phải object nội bộ của lab |

Version 1 ở đây chỉ là nhãn mô tả schema. Không có cơ chế migration hoặc upgrade event giả. Đổi nhãn version trong một object không tự tạo thay đổi schema của IndexedDB thật.

### 2.2. Ranh giới lưu trữ không nằm ở tên database

Tên `catalog-model` không có nghĩa dữ liệu của mọi website được gom vào cùng một nơi. Với API thật, còn có ngữ cảnh lưu trữ của nền tảng. Bài này không mô phỏng origin, phân vùng, phiên riêng tư, quota hay quyền truy cập. Chỉ dùng một tên logic để phân biệt database với store, không dùng tên đó như cơ chế bảo mật. [WHATWG Storage: storage keys](https://storage.spec.whatwg.org/#storage-keys).

Một schema tốt cũng không thay thế việc quyết định có nên lưu dữ liệu hay không. Catalog tổng hợp đủ để học mô hình. Không cần đưa lịch sử người học vào ví dụ chỉ vì IndexedDB có thể giữ object phức tạp.

## 3. Key là giá trị, keyPath là quy tắc

Trong card đầu tiên, `id` là **tên thuộc tính**, `"id"` là **mô tả key path**, còn `"c1"` là **giá trị khóa chính**. Thay `title` không đổi định danh. Thay `id` thành `c4` không còn mô tả cùng một định danh cũ.

### 3.1. So hai cách bố trí bằng dữ kiện nhỏ

```javascript
const inlineExample = {
  store: "cards",
  keyPath: "id",
  value: { id: "c1", title: "Cây DOM" },
  derivedPrimaryKey: "c1"
};
const outlineExample = {
  store: "labels",
  keyPath: null,
  suppliedPrimaryKey: "c1",
  value: { label: "Nhãn giao diện" }
};
console.log(inlineExample.derivedPrimaryKey === outlineExample.suppliedPrimaryKey);
// true: cùng giá trị chuỗi, nhưng ở hai store khác nhau trong ví dụ.
```

Khối trên là dữ liệu giải thích, không mở database. Với `cards`, adapter của lab lấy `value.id`. Với `labels`, `addLabel(value, key)` nhận key riêng và không lén thêm nó vào value. Chọn cách nào là chọn nơi đặt định danh, không phải chọn mức độ duy nhất cao hơn.

Các định danh chỉ cần duy nhất trong phạm vi đã thiết kế. Card `c1` và label `c1` có thể cùng tồn tại vì chúng ở hai store khác nhau. Ngược lại, hai card cùng `c1` không trở thành hai record khác nhau chỉ vì có title khác nhau.

### 3.2. Vì sao lab chỉ nhận chuỗi nhỏ?

Một bộ so sánh khóa native đầy đủ nằm ngoài phạm vi thí nghiệm nhập môn này. Lab chủ động nhận primary key khớp `c1`–`c9`, slug/nhãn index ASCII ngắn, và không dùng `Map` để giả định tương đương mọi loại khóa IndexedDB.

Ví dụ, hai array JavaScript có cùng phần tử vẫn là hai object khác nhau với phép kiểm tra identity của `Map`. Không thể lấy điều đó làm quy tắc so sánh array key của IndexedDB. Với chuỗi ASCII trong lab, phép so sánh `<`/`>` cho thứ tự xác định, và không cố trình bày thứ tự ngôn ngữ tự nhiên. [ECMAScript: Map objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects).

Đầu vào bị lab từ chối không đồng nghĩa bị IndexedDB từ chối. Số `7` bị lab từ chối vì không thuộc hợp đồng `c1`–`c9`, chứ không phải vì khóa IndexedDB chỉ có thể là string. Tương tự, không gọi `JSON.stringify` cho mọi key để “chuẩn hóa”; cách đó tự tạo một bộ quy tắc mới có thể làm mất phân biệt kiểu.

### 3.3. Những việc lab cố ý không làm

- Không sinh key tự động, không kiểm tra thuật toán `autoIncrement`.
- Không diễn giải key path lồng nhau hoặc compound key path.
- Không làm cursor, key range, `multiEntry` hay sắp xếp cho mọi loại key.
- Không clone toàn bộ hệ kiểu JavaScript.
- Không tạo request, transaction scheduler, rollback đa store hoặc persistence.

Các giới hạn này giúp một lỗi quan sát được có nguyên nhân rõ. Khi cần thêm khả năng, phải bổ sung hợp đồng và bằng chứng riêng, không chỉ đổi tên một hàm.

## 4. Index là đường tìm, không phải bản ghi thứ hai để ứng dụng sửa

Với ba card ban đầu, bảng chỉ mục của lab có thể đọc bằng tay:

| Index | Index key | Primary key tham chiếu |
| --- | --- | --- |
| `bySlug` | `dom-tree` | `c1` |
| `bySlug` | `event-path` | `c3` |
| `bySlug` | `request-basics` | `c2` |
| `byTopic` | `dom` | `c1` |
| `byTopic` | `dom` | `c3` |
| `byTopic` | `network` | `c2` |
| `bySeries` | `core` | `c1` |
| `bySeries` | `core` | `c3` |

Cặp `["dom", "c1"]` không phải một bản sao card có thể sửa title tại đó. Nó nói “đường tìm `dom` dẫn tới định danh `c1`”. Hàm `findCards` của lab dùng các định danh ấy để lấy DTO từ store và trả bản sao.

### 4.1. Duy nhất ở thuộc tính nào?

Hai card cùng topic là bình thường. Hai card cùng slug là lỗi trong sản phẩm mẫu vì slug được dùng cho một đích menu duy nhất. Hai loại ràng buộc này không mâu thuẫn:

- `byTopic` cần giữ **tất cả** các primary key phù hợp.
- `bySlug` chỉ chấp nhận tối đa **một** primary key cho mỗi slug.

Trường `title` không có index trong schema của lab. Điều đó không làm title vô dụng; nó chỉ không có đường tìm bằng index được định nghĩa ở đây. Nếu giao diện sau này cần tìm toàn văn theo title, phải thiết kế riêng thay vì gọi một index chưa tồn tại.

### 4.2. Index có thể không bao phủ mọi record

Card `c2` không có `series`, nhưng có `id`, slug, topic và title đầy đủ. Trong lab, nó vẫn được thêm vào `cards`, xuất hiện trong `bySlug` và `byTopic`, nhưng không sinh cặp trong `bySeries`. Lab cũng cho phép `series: null` với ý nghĩa “chưa xếp series” và xử lý tương tự.

Sự vắng mặt trong một index không phải bằng chứng bản ghi bị mất. Để trả lời câu hỏi “card này có tồn tại không?”, phải đọc theo primary key hoặc dùng một đường đọc có hợp đồng phù hợp. Không suy từ “không nằm trong series core” thành “không nằm trong database”.

Ở nền tảng thật, cần phân biệt giá trị lưu được với key rút ra được. Việc một value có thể được lưu không khiến mọi thuộc tính của nó trở thành key hợp lệ. Phần minh họa này chỉ giữ hai tình huống dễ quan sát: không có `series`, hoặc `series` là null.

### 4.3. Cập nhật phải bỏ được đường cũ

Giả sử `c1` đổi từ topic `dom` sang `ui`. Nếu store đã có card mới nhưng `byTopic("dom")` vẫn trả `c1`, hai đường đọc đang nói hai sự thật khác nhau. Nếu slug cũ vẫn trỏ đến `c1` sau khi đổi slug, menu cũng có thể dẫn sai.

Lab không sửa từng mảng index tại nhiều vị trí. Nó dựng candidate store nhỏ, xây lại ba index từ candidate, kiểm ràng buộc, rồi mới chốt hai biến nội bộ. Thiết kế này dễ kiểm chứng ở quy mô sáu record. Nó **không phải** thuật toán index hiệu năng cao hoặc cách ứng dụng phải tự duy trì index native.

## 5. Sản phẩm mẫu: một trang quan sát schema và đường tra

### 5.1. Cách dùng

Sao chép toàn bộ HTML bên dưới vào một tài liệu thử nghiệm riêng. Không dán vào DevTools của một trang đang có dữ liệu thật. Trang không có tài nguyên ngoài, không nhận nội dung người dùng và không gọi API lưu trữ native.

Chọn một ca, bấm **Chạy ca** rồi đọc theo thứ tự: thao tác → snapshot trước → kết quả → snapshot sau → audit. Bấm **Kiểm thử mô hình** để chạy bộ assertions công bố. Chạy lại ca tạo lab mới; đây không phải thao tác clear/delete database.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Phòng thí nghiệm mô hình IndexedDB</title>
  <style>
    body { font: 16px/1.5 system-ui,sans-serif; max-width: 960px; margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; margin: .25rem; padding: .4rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid; padding: 1rem; }
    .notice { border-inline-start: .3rem solid; padding-inline-start: .7rem; }
    :focus-visible { outline: 3px solid; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Database, store và index: mô hình RAM</h1>
  <p class="notice">Chỉ dữ liệu tổng hợp trong RAM. Không mở IndexedDB, không mạng, không lưu qua reload.</p>
  <label for="case">Ca cố định</label>
  <select id="case">
    <option value="primary">Đọc theo primary key</option>
    <option value="secondary">Đọc theo index</option>
    <option value="duplicate-primary">Thêm trùng primary key</option>
    <option value="duplicate-slug">Thêm trùng unique index</option>
    <option value="update">Thay một card và đổi index</option>
    <option value="sparse">Card không có series</option>
    <option value="copies">Không rò tham chiếu object</option>
    <option value="scopes">Cùng key ở hai store</option>
    <option value="missing">Không tìm thấy và đường tra sai</option>
  </select>
  <button id="run" type="button">Chạy ca</button>
  <button id="test" type="button">Kiểm thử mô hình</button>
  <p id="status" role="status" aria-live="polite">Chưa chạy ca.</p>
  <h2>Schema mô tả của lab</h2>
  <pre id="schema"></pre>
  <h2>Kết quả có snapshot trước và sau</h2>
  <pre id="output">Chưa có kết quả.</pre>
<script>
"use strict";
(() => {
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const fail = code => ({ ok: false, code });
  const good = fields => ({ ok: true, ...fields });
  const primary = k => typeof k === "string" && /^c[1-9]$/.test(k);
  const token = k => typeof k === "string" && /^[a-z][a-z0-9-]{0,31}$/.test(k);
  const shortText = (s, n) => typeof s === "string" && s.trim().length > 0 && s.length <= n;
  const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  const definitions = [
    { name: "bySlug", keyPath: "slug", unique: true },
    { name: "byTopic", keyPath: "topic", unique: false },
    { name: "bySeries", keyPath: "series", unique: false }
  ];
  function schema() {
    return {
      name: "catalog-model", version: 1, nativeDatabase: false,
      stores: [
        { name: "cards", keyPath: "id", autoIncrement: false,
          indexes: definitions.map(d => ({ ...d, multiEntry: false })) },
        { name: "labels", keyPath: null, autoIncrement: false, indexes: [] }
      ]
    };
  }
  function plainData(v, allowed) {
    if (v === null || typeof v !== "object" || Array.isArray(v)) return false;
    const p = Object.getPrototypeOf(v);
    if (p !== Object.prototype && p !== null) return false;
    const keys = Reflect.ownKeys(v);
    if (keys.length > allowed.length) return false;
    return keys.every(k => typeof k === "string" && allowed.includes(k) &&
      own(Object.getOwnPropertyDescriptor(v, k), "value"));
  }
  function normalizeCard(v) {
    if (!plainData(v, ["id", "slug", "topic", "title", "series"])) return fail("BAD_CARD");
    if (!["id", "slug", "topic", "title"].every(k => own(v, k))) return fail("BAD_CARD");
    if (!primary(v.id) || !token(v.slug) || !["dom", "network", "ui"].includes(v.topic) ||
        !shortText(v.title, 60)) return fail("BAD_CARD");
    if (own(v, "series") && v.series !== null && !token(v.series)) return fail("BAD_CARD");
    const value = { id: v.id, slug: v.slug, topic: v.topic, title: v.title };
    if (own(v, "series")) value.series = v.series;
    return good({ value });
  }
  function copyCard(v) {
    const c = { id: v.id, slug: v.slug, topic: v.topic, title: v.title };
    if (own(v, "series")) c.series = v.series;
    return c;
  }
  function buildIndexes(rows) {
    const indexes = new Map(definitions.map(d => [d.name, new Map()]));
    for (const [id, value] of [...rows].sort((a, b) => compare(a[0], b[0]))) {
      for (const d of definitions) {
        const k = value[d.keyPath];
        if (k === undefined || k === null) continue;
        const map = indexes.get(d.name);
        const ids = map.get(k) || [];
        if (d.unique && ids.length !== 0) return fail("DUP_SLUG");
        map.set(k, [...ids, id]);
      }
    }
    return good({ indexes });
  }
  function pairs(indexes, name) {
    const map = indexes.get(name);
    if (!map) return null;
    return [...map].sort((a, b) => compare(a[0], b[0]))
      .flatMap(([key, ids]) => ids.map(id => [key, id]));
  }
  function createLab() {
    let cards = new Map();
    let indexes = buildIndexes(cards).indexes;
    const labels = new Map();
    function writeCard(value, mode) {
      if (mode !== "add" && mode !== "put") return fail("BAD_MODE");
      const normalized = normalizeCard(value);
      if (!normalized.ok) return normalized;
      const next = normalized.value;
      if (mode === "add" && cards.has(next.id)) return fail("DUP_PRIMARY");
      if (!cards.has(next.id) && cards.size >= 6) return fail("LAB_LIMIT");
      const candidate = new Map(cards);
      candidate.set(next.id, next);
      const built = buildIndexes(candidate);
      if (!built.ok) return built;
      // Chốt đồng bộ của mô hình, KHÔNG phải transaction IndexedDB.
      cards = candidate;
      indexes = built.indexes;
      return good({ key: next.id, mode });
    }
    function getCard(key) {
      if (!primary(key)) return fail("BAD_KEY");
      const value = cards.get(key);
      return value ? good({ found: true, value: copyCard(value) }) : good({ found: false });
    }
    function findCards(indexName, indexKey) {
      const map = indexes.get(indexName);
      if (!map) return fail("NO_INDEX");
      if (!token(indexKey)) return fail("BAD_INDEX_KEY");
      const ids = map.get(indexKey) || [];
      return good({ values: ids.map(id => copyCard(cards.get(id))) });
    }
    function indexPairs(name) {
      const result = pairs(indexes, name);
      return result === null ? fail("NO_INDEX") : good({ pairs: result });
    }
    function addLabel(value, key) {
      if (!primary(key)) return fail("BAD_KEY");
      if (!plainData(value, ["label"]) || !own(value, "label") || !shortText(value.label, 30)) {
        return fail("BAD_LABEL");
      }
      if (labels.has(key)) return fail("DUP_PRIMARY");
      if (labels.size >= 3) return fail("LAB_LIMIT");
      labels.set(key, { label: value.label });
      return good({ key });
    }
    function getLabel(key) {
      if (!primary(key)) return fail("BAD_KEY");
      const value = labels.get(key);
      return value ? good({ found: true, value: { ...value } }) : good({ found: false });
    }
    function snapshot() {
      return {
        cards: [...cards].sort((a, b) => compare(a[0], b[0]))
          .map(([key, value]) => ({ key, value: copyCard(value) })),
        indexes: definitions.map(d => ({ name: d.name, pairs: pairs(indexes, d.name) })),
        labels: [...labels].sort((a, b) => compare(a[0], b[0]))
          .map(([key, value]) => ({ key, value: { ...value } }))
      };
    }
    function audit() {
      const built = buildIndexes(cards);
      const consistent = built.ok && definitions.every(d =>
        JSON.stringify(pairs(indexes, d.name)) === JSON.stringify(pairs(built.indexes, d.name)));
      return { consistent, cardCount: cards.size, labelCount: labels.size };
    }
    return { writeCard, getCard, findCards, indexPairs, addLabel, getLabel, snapshot, audit };
  }
  function fixture() {
    return [
      { id: "c1", slug: "dom-tree", topic: "dom", title: "Cây DOM", series: "core" },
      { id: "c2", slug: "request-basics", topic: "network", title: "Yêu cầu mẫu" },
      { id: "c3", slug: "event-path", topic: "dom", title: "Đường đi sự kiện", series: "core" }
    ];
  }
  function seeded() {
    const lab = createLab();
    for (const value of fixture()) {
      if (!lab.writeCard(value, "add").ok) throw new Error("Fixture nội bộ không hợp lệ");
    }
    return lab;
  }
  const caseNames = ["primary", "secondary", "duplicate-primary", "duplicate-slug",
    "update", "sparse", "copies", "scopes", "missing"];
  function runCase(name) {
    if (!caseNames.includes(name)) return fail("NO_CASE");
    const lab = seeded();
    const before = lab.snapshot();
    const actions = [];
    const note = (op, result) => actions.push({ op, result });
    if (name === "primary") note("getCard(c2)", lab.getCard("c2"));
    if (name === "secondary") {
      note("byTopic(dom)", lab.findCards("byTopic", "dom"));
      note("bySlug(request-basics)", lab.findCards("bySlug", "request-basics"));
    }
    if (name === "duplicate-primary") {
      note("add c1 mới", lab.writeCard({ ...fixture()[0], title: "Không được chốt" }, "add"));
    }
    if (name === "duplicate-slug") {
      note("add c4 nhưng slug dom-tree đã dùng", lab.writeCard({ ...fixture()[0], id: "c4" }, "add"));
    }
    if (name === "update") {
      note("put c1", lab.writeCard({ ...fixture()[0], slug: "dom-updated", topic: "ui" }, "put"));
      note("slug cũ", lab.findCards("bySlug", "dom-tree"));
      note("topic cũ", lab.findCards("byTopic", "dom"));
      note("topic mới", lab.findCards("byTopic", "ui"));
    }
    if (name === "sparse") {
      note("add c4 không có series", lab.writeCard({ id: "c4", slug: "layout-box", topic: "ui", title: "Hộp mẫu" }, "add"));
      note("đọc c4", lab.getCard("c4"));
      note("series core", lab.findCards("bySeries", "core"));
    }
    if (name === "copies") {
      const input = { ...fixture()[0], id: "c4", slug: "copy-demo" };
      note("add c4", lab.writeCard(input, "add"));
      input.title = "Sửa ở đầu vào";
      const read = lab.getCard("c4");
      read.value.title = "Sửa ở đầu ra";
      note("đọc lại sau hai lần sửa object bên ngoài", lab.getCard("c4"));
    }
    if (name === "scopes") {
      note("add label với key c1 truyền riêng", lab.addLabel({ label: "Nhãn giao diện" }, "c1"));
      note("getCard(c1)", lab.getCard("c1"));
      note("getLabel(c1)", lab.getLabel("c1"));
    }
    if (name === "missing") {
      note("primary key đúng hợp đồng nhưng vắng", lab.getCard("c9"));
      note("index key hợp lệ nhưng không khớp", lab.findCards("byTopic", "other"));
      note("index không tồn tại", lab.findCards("byTitle", "dom"));
      note("primary key sai hợp đồng lab", lab.getCard(2));
    }
    return good({ name, before, actions, after: lab.snapshot(), audit: lab.audit() });
  }
  function runModelTests() {
    let count = 0;
    const assert = (ok, name) => { if (!ok) throw new Error(name); count += 1; };
    const same = (a, b, name) => assert(JSON.stringify(a) === JSON.stringify(b), name);
    const lab = seeded();
    assert(lab.audit().consistent, "index ban đầu nhất quán");
    assert(lab.audit().cardCount === 3, "ba card");
    assert(lab.audit().labelCount === 0, "chưa có label");
    assert(lab.getCard("c2").value.slug === "request-basics", "primary lookup");
    same(lab.findCards("byTopic", "dom").values.map(v => v.id), ["c1", "c3"], "non-unique giữ hai card");
    same(lab.findCards("bySlug", "dom-tree").values.map(v => v.id), ["c1"], "unique lookup");
    same(lab.findCards("bySeries", "core").values.map(v => v.id), ["c1", "c3"], "sparse index");
    assert(lab.getCard("c9").found === false, "missing primary");
    same(lab.findCards("byTopic", "other").values, [], "missing index key");
    assert(lab.findCards("byTitle", "dom").code === "NO_INDEX", "missing index");
    assert(lab.getCard(2).code === "BAD_KEY", "model key type");
    assert(lab.findCards("byTopic", null).code === "BAD_INDEX_KEY", "invalid index key");
    let before = lab.snapshot();
    assert(lab.writeCard(fixture()[0], "add").code === "DUP_PRIMARY", "duplicate primary");
    same(lab.snapshot(), before, "duplicate primary không đổi snapshot");
    assert(lab.writeCard({ ...fixture()[0], id: "c4" }, "add").code === "DUP_SLUG", "duplicate unique index");
    same(lab.snapshot(), before, "duplicate slug không đổi snapshot");
    assert(lab.writeCard({ ...fixture()[0], slug: "event-path" }, "put").code === "DUP_SLUG", "put cũng kiểm unique");
    same(lab.snapshot(), before, "failed put giữ bản cũ");
    assert(lab.writeCard({ ...fixture()[0], slug: "dom-updated", topic: "ui" }, "put").ok, "put hợp lệ");
    assert(lab.audit().cardCount === 3, "put không tăng số card");
    same(lab.findCards("bySlug", "dom-tree").values, [], "bỏ slug cũ");
    same(lab.findCards("byTopic", "dom").values.map(v => v.id), ["c3"], "bỏ topic cũ");
    same(lab.findCards("byTopic", "ui").values.map(v => v.id), ["c1"], "thêm topic mới");
    assert(lab.getCard("c1").value.slug === "dom-updated", "store giữ bản mới");
    assert(lab.audit().consistent, "index sau put nhất quán");
    const c4 = { id: "c4", slug: "copy-demo", topic: "ui", title: "Bản sao" };
    assert(lab.writeCard(c4, "add").ok, "add card thiếu series");
    c4.title = "Không tự ghi";
    assert(lab.getCard("c4").value.title === "Bản sao", "copy đầu vào");
    const out = lab.getCard("c4"); out.value.title = "Không sửa nội bộ";
    assert(lab.getCard("c4").value.title === "Bản sao", "copy đầu ra");
    const list = lab.findCards("byTopic", "ui"); list.values[0].slug = "changed";
    assert(lab.getCard("c1").value.slug === "dom-updated", "copy từ truy vấn index");
    const ip = lab.indexPairs("bySlug"); ip.pairs[0][0] = "changed";
    assert(lab.indexPairs("bySlug").pairs[0][0] !== "changed", "copy index pairs");
    const snap = lab.snapshot(); snap.cards[0].value.title = "changed";
    assert(lab.getCard("c1").value.title !== "changed", "copy snapshot");
    assert(lab.addLabel({ label: "Nhãn phụ" }, "c1").ok, "out-of-line key");
    assert(lab.getCard("c1").found && lab.getLabel("c1").found, "hai store cùng key");
    assert(!own(lab.getLabel("c1").value, "id"), "key không tự chèn vào label value");
    assert(lab.addLabel({ label: "Khác" }, "c1").code === "DUP_PRIMARY", "trùng key cùng store");
    assert(lab.addLabel({ label: "Thiếu key" }).code === "BAD_KEY", "label cần key riêng");
    const label = lab.getLabel("c1"); label.value.label = "changed";
    assert(lab.getLabel("c1").value.label === "Nhãn phụ", "copy label");
    before = lab.snapshot();
    assert(lab.writeCard({ ...fixture()[0], topic: "other" }, "put").code === "BAD_CARD", "validate topic");
    assert(lab.writeCard({ ...fixture()[0], title: "" }, "put").code === "BAD_CARD", "validate title");
    assert(lab.writeCard(fixture()[0], "merge").code === "BAD_MODE", "không ngầm merge");
    same(lab.snapshot(), before, "validation không sửa dữ liệu");
    assert(lab.writeCard({ id: "c5", slug: "new-card", topic: "dom", title: "Mới", series: null }, "put").ok, "put có thể thêm key mới");
    same(lab.findCards("bySeries", "core").values.map(v => v.id), ["c1", "c3"], "null không vào series index");
    assert(lab.writeCard({ id: "c6", slug: "last-card", topic: "dom", title: "Cuối" }, "add").ok, "đủ sáu card");
    before = lab.snapshot();
    assert(lab.writeCard({ id: "c7", slug: "over-limit", topic: "dom", title: "Không thêm" }, "add").code === "LAB_LIMIT", "giới hạn fixture");
    same(lab.snapshot(), before, "limit không sửa snapshot");
    assert(lab.audit().consistent, "audit cuối");
    for (const name of caseNames) assert(runCase(name).audit.consistent, "audit ca " + name);
    assert(runCase("unknown").code === "NO_CASE", "ca không tồn tại");
    const info = schema(); info.stores[0].indexes[0].name = "changed";
    assert(schema().stores[0].indexes[0].name === "bySlug", "schema trả bản sao");
    return { assertions: count, status: "PASS", scope: "RAM model only" };
  }
  globalThis.idbModelLesson = { schema, createLab, fixture, seeded, runCase, runModelTests };
})();
</script>
<script>
"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const status = byId("status");
  const output = byId("output");
  const model = globalThis.idbModelLesson;
  function show(value, message) {
    output.textContent = JSON.stringify(value, null, 2);
    status.textContent = message;
  }
  byId("schema").textContent = JSON.stringify(model.schema(), null, 2);
  byId("run").addEventListener("click", () => {
    const result = model.runCase(byId("case").value);
    show(result, result.ok ? "Đã chạy ca RAM; xem kết quả từng thao tác và audit." : "Ca không hợp lệ.");
  });
  byId("test").addEventListener("click", () => {
    try {
      const result = model.runModelTests();
      show(result, result.assertions + " assertions PASS cho mô hình RAM.");
    } catch (error) {
      show({ status: "FAIL", message: String(error.message) }, "Kiểm thử mô hình thất bại; chưa có kết luận về native.");
    }
  });
})();
</script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế phải giữ

1. **Schema cố định, đầu vào nhỏ và không có I/O.** Câu hỏi là một card có những đường tra nào, không phải một trình duyệt có cấp dung lượng hay không. Sáu card, ba label và chín ca đủ để tạo xung đột. `LAB_LIMIT` là hàng rào học tập, không phải mô phỏng quota trình duyệt.
2. **Candidate trước, commit sau.** `writeCard` chuẩn hóa DTO, kiểm khóa, dựng candidate và index từ candidate. Chỉ khi tất cả hợp lệ mới thay `cards` và `indexes`. Vì hàm thuần đồng bộ, không có `await` hay callback xen vào giữa hai phép gán. Đó là bất biến của lab, không phải lời hứa về transaction đa tab.
3. **Không trả Map nội bộ.** Mọi đường đọc dựng object hoặc cặp khóa mới. Bảng schema cũng được sao ra. Người học có thể sửa output để thử nhưng không biến thao tác sửa object đó thành thao tác ghi ngầm.

Ba quyết định gắn với một sản phẩm đầu-cuối: từ schema được công bố, người học chọn ca, quan sát lệnh, xem trước/sau, rồi kiểm audit. Khi lỗi trùng slug xảy ra, kết quả đúng là một lỗi **cùng snapshot không đổi**, chứ không phải một dòng thông báo đỏ trong khi một index đã bị sửa.

## 6. Đọc mã theo bất biến, không theo độ dài hàm

### 6.1. DTO giới hạn khác khả năng lưu của nền tảng

`normalizeCard` cố ý chỉ nhận object dữ liệu thường, thuộc tính own dạng data, không nhận getter hay class tùy ý. Nó không phải validator của mọi giá trị IndexedDB. Cách dựng DTO theo field giúp bài này có một lớp ranh giới rõ giữa UI và mô hình.

Tiêu đề được giới hạn 60 code unit vì đây là chính sách lab nhỏ, không phải phép đo byte khi lưu. Không dùng con số này để tính quota. `series` có thể không tồn tại hoặc là null; các trường định danh và hiển thị bắt buộc còn lại vẫn phải hợp lệ. Thuộc tính lạ bị từ chối để người học không vô tình đưa dữ liệu ngoài hợp đồng vào snapshot.

Khi làm sản phẩm thật, kiểu dữ liệu và schema ứng dụng cần được định nghĩa theo nhu cầu của sản phẩm. Đừng sao chép giới hạn `c1`–`c9` rồi coi đó là giới hạn kỹ thuật của IndexedDB.

### 6.2. Không giả dùng JSON làm structured clone

Giá trị IndexedDB được tuần tự hóa theo cơ chế của nền tảng, không bị giới hạn thành một chuỗi JSON thủ công. `structuredClone()` cũng không phải giấy bảo đảm rằng mọi giá trị clone được đều được mọi storage API chấp nhận trong mọi ngữ cảnh; thuật toán dùng cho storage có mục đích riêng. [WHATWG HTML: structured serialization for storage](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage).

Lab chỉ copy DTO có các field chuỗi/null đã kiểm. Đó là lý do `{ ...value }` đủ cho label và `copyCard` đủ cho card ở đây. Nếu thêm một mảng mutable vào DTO, copy nông hiện tại không còn đủ để giữ bất biến “output không sửa nội bộ”. Phải sửa code và kiểm thử aliasing tương ứng, không chỉ thêm field vào validator.

`JSON.stringify` trong demo có hai vai trò nhỏ: hiển thị snapshot và so hai kết quả đã chuẩn hóa trong assertions. Nó không là lớp lưu trữ, không là cơ chế clone tổng quát, không là bộ so sánh key native.

### 6.3. Add và put là hai ý định khác nhau trong lab

`writeCard(value, "add")` từ chối key đang có. `writeCard(value, "put")` thay **toàn bộ DTO** cùng key, hoặc thêm nếu key chưa có và còn chỗ. Nó không merge field ngầm. Khi put `c1` không có `series`, bản cũ không giữ series chỉ vì nó từng tồn tại.

Sự khác biệt này quan trọng cho giao diện: một nút “Thêm thẻ” không nên âm thầm sửa thẻ cũ khi người dùng nhập lại định danh. Một nút “Lưu thay đổi” cũng không nên chỉ vá title mà quên xem các thuộc tính làm index đã đổi hay chưa.

Các mã `DUP_PRIMARY`, `DUP_SLUG`, `BAD_CARD` là **mã miền của lab**. Không gọi chúng là tên `DOMException` của IndexedDB. Luồng native còn có lỗi ném đồng bộ, request error và transaction abort; bài không giả lập hệ sự kiện đó.

### 6.4. Dựng index từ cùng candidate

Trong `buildIndexes`, mỗi card có thể góp một cặp vào từng index. Hai card cùng `topic` được ghi vào cùng mảng `ids`, không ghi đè lên nhau. Các card được xét theo primary key đã sắp để đầu ra lặp lại được. `pairs` sắp các index key để bảng quan sát không phụ thuộc thứ tự người học thêm thẻ.

Nếu có hai slug giống nhau, `buildIndexes` trả lỗi trước khi candidate trở thành state hiện tại. Dù một vài Map index tạm đã được tạo, chúng không được công bố cho caller và không thay thế index của state cũ. Bỏ candidate không hợp lệ ở đây là bỏ object RAM vừa dựng, không rollback một thao tác I/O đã diễn ra.

Không lấy độ phức tạp của lab làm kết luận về cơ chế index của trình duyệt. Dựng lại toàn bộ index sau một lần put có ích để dạy bất biến ở sáu record; không chứng minh nó tốt cho một catalog lớn.

### 6.5. Index lookup và số lượng kết quả

`findCards` luôn trả `values` là mảng khi query hợp lệ, kể cả không khớp (`[]`) hay chỉ khớp một record. Đây là hợp đồng wrapper của lab. Nó giúp UI không phải đoán loại dữ liệu theo số lượng kết quả.

Không suy ra rằng mọi phương thức đọc native đều trả mảng. Trong API thật, phải đọc đúng hợp đồng của `get`, `getKey`, `getAll`, cursor và nguồn là store hay index. Cụ thể, một lệnh chỉ trả một kết quả không chứng minh index chỉ có một record phù hợp; tính duy nhất là một ràng buộc schema, không phải thứ tự bạn nhìn thấy kết quả.

### 6.6. Audit không kiểm tra mọi thứ

`audit()` dựng lại index dự kiến từ cards và so với index hiện tại. Nó bắt sai lệch đường tra, nhưng không thể tự chứng minh rằng hàm dựng index đúng chuẩn IndexedDB. Nếu cùng một lỗi tồn tại trong cả đường ghi lẫn đường audit, audit có thể vẫn báo nhất quán.

Vì vậy assertions công bố còn kiểm các kết quả cụ thể: `dom` phải là `[c1,c3]`, slug cũ phải vắng sau put, bản cũ phải giữ nguyên sau lỗi, output sửa bên ngoài không làm thay state. Audit là một tín hiệu trong nhiều tín hiệu, không phải chứng chỉ toàn bộ hệ thống.

## 7. Chạy tay: dự đoán trước khi bấm

| Ca | Điều nên nhìn | Điều không được kết luận |
| --- | --- | --- |
| Primary | `getCard(c2)` có `found: true`, value đúng | Không suy ra request native là đồng bộ |
| Secondary | `dom` trả hai ID, slug trả một | Không suy ra tìm full-text đã có sẵn |
| Duplicate primary | `DUP_PRIMARY`, snapshot giống trước | Không suy ra lỗi native chỉ có một kênh |
| Duplicate slug | `DUP_SLUG`, không thêm `c4` | Không tắt unique để che dữ liệu trùng |
| Update | `dom-tree` vắng; `ui` có `c1`; `dom` còn `c3` | Không coi đây là merge hoặc transaction native |
| Sparse | `c4` tồn tại, `core` vẫn chỉ có `c1,c3` | Không kết luận vắng index là mất record |
| Copies | Title `c4` vẫn là title ban đầu | Không suy ra mọi object copy nông đều an toàn |
| Scopes | Hai store cùng có key `c1` | Không suy ra hai store tự có quan hệ khóa ngoại |
| Missing | Vắng dữ liệu khác sai index khác sai key | Không gộp mọi trường hợp thành “database lỗi” |

Một vòng đối chiếu hữu ích là ghi câu dự đoán bằng lời, rồi xác định field trong output chứng minh hoặc bác bỏ nó. “Ca chạy không ném lỗi” là bằng chứng yếu hơn “cả snapshot không đổi và mã lỗi đúng”.

### 7.1. Không tìm thấy có ba câu hỏi khác nhau

`getCard("c9")` thành công về mặt lệnh nhưng không có record. `findCards("byTopic", "other")` dùng một index có thật và query hợp lệ nhưng trả danh sách rỗng. `findCards("byTitle", "dom")` không có đường tra ấy nên trả lỗi `NO_INDEX`.

Ba kết quả nên dẫn đến hành động UI khác nhau. Một trang chi tiết có thể hiển thị “không có thẻ này”; một bộ lọc hiển thị “không có kết quả”; lỗi schema hoặc code cần chẩn đoán, không giả làm bộ lọc rỗng. Tương tự, khóa sai hợp đồng không nên trở thành một thao tác đọc để rồi báo “không tìm thấy”.

### 7.2. Thay định danh không phải sửa cùng record

Nếu dùng `put` với id `c4` trong khi đang nhìn thẻ `c1`, lab coi đó là record `c4`, không đổi khóa của record `c1`. Nếu slug vẫn của `c1`, unique có thể làm lệnh thất bại. Nếu slug cũng mới, lab có thể thêm `c4` mà `c1` vẫn còn.

Do đó, luồng chỉnh sửa nên giữ riêng “định danh đang chỉnh” và các field cho phép thay. Không dựa vào việc form có một ô id để quyết định người dùng đang sửa cùng một record. Lab không triển khai chức năng đổi primary key; nó làm rõ vì sao chức năng ấy cần một hợp đồng riêng.

## 8. Kiểm thử lại mã đã lưu và ranh giới bằng chứng

Có thể chạy phần lõi độc lập với DOM. Khối sau chỉ thực hiện bộ kiểm thử RAM, sau khi phần script lõi của demo đã được nạp. Không cần IndexedDB, service hoặc tệp dữ liệu.

```javascript
const result = globalThis.idbModelLesson.runModelTests();
console.log(result);
if (result.status !== "PASS") throw new Error("Mô hình chưa đạt");
```

Bộ kiểm thử được đặt cạnh core để người học đối chiếu cùng một hợp đồng, không dựa vào kết quả chụp sẵn. Nó đếm assertions thực chạy; nếu một điều kiện sai, hàm dừng ở tên lỗi thay vì vẫn trả PASS.

**Bằng chứng chạy bản mã đã lưu:** trên Node v24.24.0, bộ công bố trả **58 assertions PASS**; thêm **101 assertions** cho validator, copy boundary, thay series, giới hạn fixture và các ca từ chối PASS. **35 assertions DOM/event-shim** kiểm tra render schema, chín ca, ca sai, nút test và nhánh lỗi có kiểm soát PASS. Bảy khối JavaScript, hai script trong HTML và JSON được kiểm cú pháp; cả năm lời giải thực thi PASS. Bẫy truy cập native storage/IndexedDB và primitive mạng ghi nhận **0 lần truy cập** trong các kiểm thử đó. Đây là bằng chứng Node/shim, không phải chạy trình duyệt hoặc lưu trữ native.

**Kiểm duyệt độc lập Phase 2:** chạy lại mã lấy từ Markdown trên Node v24.24.0 cho **58 assertions công bố PASS** và **107 assertions độc lập PASS**. Các kiểm tra độc lập phủ đầu vào DTO ngoài hợp đồng, từ chối accessor mà không gọi getter, phạm vi khóa giữa hai store, giữ snapshot sau lỗi unique, thứ tự kết quả, thay thế làm mất field cũ, copy boundary và giới hạn fixture. **35 assertions DOM/event-shim PASS** kiểm schema, chín ca, lựa chọn không hợp lệ, nút kiểm thử và nhánh thất bại có kiểm soát; **cả năm lời giải thực thi PASS**. Bảy khối JavaScript, hai script HTML và JSON đều qua kiểm tra cú pháp. Các bẫy native storage/IndexedDB và mạng ghi nhận **0 lần truy cập**. Đối chiếu độc lập W3C IndexedDB, WHATWG HTML/Storage và ECMAScript không biến những kiểm tra này thành bằng chứng transaction hay trình duyệt native.

### 8.1. Ma trận bằng chứng

| Lớp | Cách kiểm trong bài | Kết luận được phép |
| --- | --- | --- |
| DTO | Field bắt buộc, enum, primary key và title | Validator đáp ứng hợp đồng fixture |
| Quan hệ store/index | Kết quả tra cụ thể và audit | Các đường tra của mô hình nhất quán ở ca đã thử |
| Chốt hoặc từ chối | So snapshot trước/sau | Candidate sai không sửa state RAM hiện tại |
| Tham chiếu | Sửa input/output/pairs/snapshot | Các đường copy đã thử không rò object mutable nội bộ |
| UI | Nạp core, bấm hai nút qua event shim | Mã render nối được với controller trong shim |
| API native | Không được gọi | Không có bằng chứng về transaction/quota/độ bền native |

Mức kiểm chứng ở đây không gồm browser engine, layout CSS, thao tác bàn phím thật, trình đọc màn hình, IndexedDB thật, khóa nhiều connection, dữ liệu qua reload, dung lượng đĩa hoặc hiệu năng. Không chuyển nhãn “Node PASS” thành “đã chạy trên Chrome/Firefox/Safari”.

### 8.2. Vì sao chưa viết một adapter native ở bài này?

Một adapter thật cần xử lý ít nhất mở connection, tạo schema đúng thời điểm, transaction scope/mode, lỗi request và sự hoàn tất transaction. Nó cũng cần phản ứng khi connection cũ giữ phiên bản, khi thao tác bị abort, hoặc khi storage không dùng được. Viết một vài dòng `open` để minh họa tên đối tượng mà bỏ các đường đó dễ khiến người học tưởng mô hình dữ liệu đã đủ làm một tầng lưu trữ đáng tin cậy.

Vì thế bài dừng ở ranh giới hợp lý: nhận diện đúng đối tượng và bất biến trước. Đọc định nghĩa request/transaction để chuẩn bị bước thực hành native, nhưng không gắn nhãn async giả vào một Map rồi gọi là IDB. [W3C IndexedDB: transaction lifecycle](https://www.w3.org/TR/IndexedDB-3/#transaction-lifecycle).

### 8.3. Không cần gây tải để kiểm tra đúng mô hình

Giới hạn sáu card là đủ tạo ca đạt trần. Không tăng lên hàng triệu record để chứng minh `LAB_LIMIT`; đó là tự đổi bài toán. Không cố làm đầy bộ nhớ hay quota trình duyệt. Ràng buộc unique, sparse entry và copy boundary đều kiểm được bằng vài object cố định.

Những quan sát về tốc độ trong lab cũng không đủ để chọn index cho sản phẩm. Quyết định index phải bắt đầu từ câu hỏi truy vấn và ràng buộc dữ liệu; sau đó mới có phép đo trên môi trường phù hợp. Có thêm index không phải miễn phí, nhưng bài không đo chi phí ghi, đĩa hay tối ưu truy vấn native.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa trong hợp đồng bài này |
| --- | --- | --- |
| Title được dùng làm id rồi sửa title làm mất đường đọc cũ | Trộn thuộc tính hiển thị với định danh ổn định | Giữ `id` riêng; title chỉ là value |
| `keyPath` được đặt thành `c1` | Nhầm quy tắc lấy khóa với giá trị khóa | Với card, dùng mô tả `id`; giá trị rút ra là `c1` |
| Chủ đề dom chỉ còn một card | Map topic → card bị ghi đè | Index không unique phải giữ nhiều primary key |
| Thêm slug trùng xong mới báo lỗi nhưng `c4` đã có | Sửa state trước khi kiểm unique | Dựng candidate, kiểm xong mới công bố |
| Put đổi topic nhưng vẫn tìm thấy ở topic cũ | Đường index cũ không được loại khỏi kết quả | Kiểm kết quả cũ và mới, không chỉ kiểm value trong store |
| Lấy `bySeries(core)` rồi kết luận c2 không tồn tại | Coi một index là danh sách bao phủ mọi record | Đọc bằng primary key cho câu hỏi tồn tại |
| Sửa object đọc ra và mong record tự đổi | Nhầm dữ liệu đọc với tham chiếu nội bộ có thể ghi | Tạo lệnh write rõ ràng; giữ output tách biệt |
| Gọi put với vài field và mong merge | Không phân biệt thay DTO với vá field | Dựng DTO đầy đủ theo hợp đồng; kiểm field bị bỏ |
| Number key bị lab từ chối nên tài liệu nói IDB chỉ có string | Suy giới hạn fixture thành giới hạn nền tảng | Ghi rõ tập con key mà model hỗ trợ |
| Card và label cùng c1 bị coi là xung đột | Bỏ mất phạm vi object store | So key trong đúng store, không trên mọi Map |
| Audit PASS được dùng để công bố đã test trình duyệt | Nhầm kiểm bất biến nội bộ với kiểm engine native | Liệt kê riêng kiểm thử logic, shim và NOT_TESTED |
| Lỗi schema bị hiển thị thành danh sách rỗng | Gộp lỗi đường tra với không có dữ liệu | Giữ `NO_INDEX`, `BAD_KEY` riêng với `found:false`/`values:[]` |

## Bài thực hành

Mỗi bài dùng một `seeded()` mới và fixture tổng hợp sẵn. Không cộng dồn state giữa các bài, không thay core bằng storage native, không tăng kích thước dữ liệu. Viết dự đoán trước rồi mới mở phần lời giải.

### Bài 1. Cùng một chuỗi, hai vai trò

Viết hàm `exercise1()` thêm label `{ label: "Cột menu" }` với key truyền ngoài `c1`, đọc card và label `c1`, rồi trả object chứng minh:

- Cả hai có mặt.
- Card có `value.id === "c1"`.
- Label không tự được thêm thuộc tính id.
- Thêm label thứ hai cùng key bị từ chối, card không bị ảnh hưởng.

Không thay key card hoặc thêm index mới để giải bài.

### Bài 2. Unique không đồng nghĩa một record mỗi topic

Viết hàm `exercise2()` thêm `c4` với slug mới `layout-note`, topic `dom`, title `Ghi chú hộp`. Kiểm `byTopic(dom)` có ba ID. Sau đó thử thêm `c5` với cùng slug của `c4` và topic `ui`. Yêu cầu thất bại do unique slug, snapshot giữ nguyên, `c5` không có mặt.

Cần kiểm cả record lẫn các index, không chỉ số lượng card.

### Bài 3. Put thay toàn bộ bản ghi

Viết hàm `exercise3()` put một DTO đầy đủ cho `c1` với slug `dom-updated`, topic `ui`, title `Thẻ đã đổi`, không có `series`. Kiểm:

- Số card vẫn là ba.
- Đường slug/topic cũ không còn dẫn đến `c1`.
- Slug/topic mới dẫn đến `c1`.
- Index series core còn `c3` thôi.
- Record mới không giữ field `series` cũ.

Không vá trực tiếp một mảng index.

### Bài 4. Một lần sửa ngoài không phải một lần lưu

Viết hàm `exercise4()` lấy card từ `findCards(byTopic, dom)`, sửa title và id của object vừa nhận. Sau đó sửa một cặp của `indexPairs(byTopic)`. Đọc lại store/index để chứng minh cả hai thao tác ngoài không thay state; `audit().consistent` vẫn đúng.

Phải chỉ ra vì sao shallow copy đủ cho DTO hiện tại nhưng chưa đủ nếu thêm mảng `tags` có thể sửa.

### Bài 5. Phân loại kết quả trước khi viết thông báo

Trong `exercise5()`, viết một hàm phân loại nhận **kết quả từ lab**, không tự nhận tên database. Hàm phân loại trả nhãn UI cho ba trường hợp: lỗi, lệnh hợp lệ nhưng không có kết quả, có dữ liệu. Cho `exercise5()` thử bốn kết quả từ `getCard(c9)`, `findCards(byTopic,other)`, `findCards(byTitle,dom)`, `getCard(c2)`.

Không biến lỗi `NO_INDEX` thành “không có thẻ”. Không dùng truthiness của `values` vì mảng rỗng vẫn truthy.

<details>
<summary>Mở lời giải và giải thích cho Bài 1–5</summary>

Các hàm dưới đây độc lập. Mỗi lần gọi tạo lab mới, không ghi tệp hoặc truy cập một kho nào ngoài RAM.

**Bài 1.** Phạm vi store được kiểm qua hai đường đọc, không qua phép so sánh tên key.

```javascript
function exercise1() {
  const lab = idbModelLesson.seeded();
  const first = lab.addLabel({ label: "Cột menu" }, "c1");
  const duplicate = lab.addLabel({ label: "Không thay" }, "c1");
  const card = lab.getCard("c1");
  const label = lab.getLabel("c1");
  const pass = first.ok && duplicate.code === "DUP_PRIMARY" &&
    card.found && label.found && card.value.id === "c1" &&
    !Object.prototype.hasOwnProperty.call(label.value, "id") &&
    label.value.label === "Cột menu" && card.value.slug === "dom-tree";
  if (!pass) throw new Error("Bài 1");
  return { pass, card, label };
}
console.log(exercise1());
```

**Bài 2.** Cùng topic có thể hợp lệ; trùng slug vẫn thất bại dù topic khác. So cả snapshot sau lệnh add đầu tiên mới tránh nhầm với state ban đầu.

```javascript
function exercise2() {
  const lab = idbModelLesson.seeded();
  const added = lab.writeCard({ id: "c4", slug: "layout-note", topic: "dom", title: "Ghi chú hộp" }, "add");
  const ids = lab.findCards("byTopic", "dom").values.map(v => v.id);
  const before = JSON.stringify(lab.snapshot());
  const rejected = lab.writeCard({ id: "c5", slug: "layout-note", topic: "ui", title: "Không thêm" }, "add");
  const pass = added.ok && JSON.stringify(ids) === '["c1","c3","c4"]' &&
    rejected.code === "DUP_SLUG" && !lab.getCard("c5").found &&
    before === JSON.stringify(lab.snapshot()) && lab.audit().consistent;
  if (!pass) throw new Error("Bài 2");
  return { pass, ids, rejected };
}
console.log(exercise2());
```

**Bài 3.** `series` bị bỏ khỏi DTO mới là một thay đổi dữ liệu có thể quan sát. Không chỉ kiểm lookup mới thành công, phải kiểm lookup cũ đã mất quan hệ đến `c1`.

```javascript
function exercise3() {
  const lab = idbModelLesson.seeded();
  const result = lab.writeCard({ id: "c1", slug: "dom-updated", topic: "ui", title: "Thẻ đã đổi" }, "put");
  const ids = (index, key) => lab.findCards(index, key).values.map(v => v.id);
  const pass = result.ok && lab.audit().cardCount === 3 &&
    ids("bySlug", "dom-tree").length === 0 &&
    JSON.stringify(ids("byTopic", "dom")) === '["c3"]' &&
    JSON.stringify(ids("byTopic", "ui")) === '["c1"]' &&
    JSON.stringify(ids("bySlug", "dom-updated")) === '["c1"]' &&
    JSON.stringify(ids("bySeries", "core")) === '["c3"]' &&
    !Object.prototype.hasOwnProperty.call(lab.getCard("c1").value, "series");
  if (!pass) throw new Error("Bài 3");
  return { pass, snapshot: lab.snapshot() };
}
console.log(exercise3());
```

**Bài 4.** Bất biến nằm ở đường copy. Với field chỉ là primitive, object/cặp mới ngăn sửa nội bộ qua output. Nếu có mảng mutable, cần copy mảng và kiểm những phần tử mutable bên trong theo schema.

```javascript
function exercise4() {
  const lab = idbModelLesson.seeded();
  const before = JSON.stringify(lab.snapshot());
  const read = lab.findCards("byTopic", "dom");
  read.values[0].id = "c9";
  read.values[0].title = "Chỉ sửa output";
  const pairs = lab.indexPairs("byTopic");
  pairs.pairs[0][0] = "other";
  pairs.pairs[0][1] = "c9";
  const pass = before === JSON.stringify(lab.snapshot()) &&
    lab.getCard("c1").value.title === "Cây DOM" &&
    lab.audit().consistent;
  if (!pass) throw new Error("Bài 4");
  return { pass, current: lab.findCards("byTopic", "dom") };
}
console.log(exercise4());
```

**Bài 5.** Hai dạng thành công của wrapper có field khác nhau; kiểm cấu trúc thay vì suy từ độ thật/giả của object. Hàm chỉ được gọi bằng kết quả đúng hợp đồng lab, không phải parser cho dữ liệu bên ngoài.

```javascript
function exercise5() {
  const label = result => {
    if (!result.ok) return "Lỗi: " + result.code;
    if (Object.prototype.hasOwnProperty.call(result, "found")) {
      return result.found ? "Có dữ liệu" : "Không có kết quả";
    }
    if (Array.isArray(result.values)) {
      return result.values.length ? "Có dữ liệu" : "Không có kết quả";
    }
    return "Thành công, không phải kết quả đọc";
  };
  const lab = idbModelLesson.seeded();
  const actual = [lab.getCard("c9"), lab.findCards("byTopic", "other"),
    lab.findCards("byTitle", "dom"), lab.getCard("c2")].map(label);
  const expected = ["Không có kết quả", "Không có kết quả", "Lỗi: NO_INDEX", "Có dữ liệu"];
  if (JSON.stringify(actual) !== JSON.stringify(expected)) throw new Error("Bài 5");
  return { pass: true, actual };
}
console.log(exercise5());
```

</details>

## Câu hỏi tự kiểm tra

1. Với `keyPath: "id"` và value `{ id: "c2", title: "A" }`, đâu là key path và đâu là primary key?
2. Vì sao `byTopic(dom)` có hai kết quả nhưng `bySlug(dom-tree)` chỉ có một trong schema mẫu?
3. Card không có series có thể nằm trong store mà không có entry ở `bySeries` không? Đọc bằng đường nào để kiểm tra tồn tại?
4. Khi put đổi slug/topic, cần kiểm cả đường cũ hay chỉ cần thấy đường mới có kết quả?
5. Vì sao lab từ chối key số không chứng minh IndexedDB từ chối mọi key số?
6. `audit().consistent === true` có chứng minh transaction native đã commit hoặc dữ liệu sống qua reload không?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. `"id"` là quy tắc lấy thuộc tính; `"c2"` là giá trị định danh rút ra. Title không tham gia định danh trong schema này.
2. `byTopic` không unique nên một topic có thể dẫn tới nhiều primary key. `bySlug` được ràng buộc unique; ít kết quả do ràng buộc ấy, không phải do UI chỉ hiển thị dòng đầu.
3. Có. Fixture c2 vẫn đọc được bằng `getCard("c2")`; nó không phải thành viên của series core và không cần bịa series để được lưu.
4. Cả hai. Nếu đường cũ vẫn dẫn đến c1, hai cách đọc mâu thuẫn. Kết quả mới đúng chưa đủ loại trừ index cũ bị giữ lại.
5. Lab chọn tập con `c1`–`c9` để khỏi giả một bộ so sánh key đầy đủ. Phải tách luật miền của thí nghiệm khỏi các nhóm key của nền tảng.
6. Không. Nó chỉ so cấu trúc RAM theo thuật toán của lab. Request, transaction, scheduler, storage và reload đều không được thực thi ở đây.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi tên được database, hai store và từng index mà không trộn chúng thành một Map chung.
- [ ] Chỉ ra `id` là field, `"id"` là key path, còn `"c1"` là giá trị key trong ca mẫu.
- [ ] Giải thích phạm vi duy nhất của primary key và của slug.
- [ ] Đọc `byTopic(dom)` được đủ c1/c3, không chọn bừa một thẻ.
- [ ] Phân biệt “không có record”, “không khớp query” và “không có index”.
- [ ] Sau lỗi trùng primary hoặc slug, so snapshot để chứng minh không có sửa dở.
- [ ] Sau put c1, kiểm cả đường slug/topic cũ và mới.
- [ ] Thử một card không có series mà không kết luận record đã mất.
- [ ] Sửa input/output/snapshot mà không đổi state nội bộ.
- [ ] Nhận ra DTO copy nông chỉ đủ vì schema hiện tại không có field mutable lồng nhau.
- [ ] Không dùng `Map` hoặc JSON để khẳng định đã mô phỏng mọi loại key/clone native.
- [ ] Ghi riêng các giới hạn NOT_TESTED; không gọi PASS của lab là kiểm thử trình duyệt thật.

## Tổng kết

Database là khung tổ chức; object store giữ record theo primary key; index cung cấp đường tìm theo thuộc tính khác. Trong lab, ba card đủ làm lộ những sai lầm quan trọng: mất kết quả khi index không unique bị coi là unique, index cũ còn sót sau put, hoặc nhầm object đọc ra với bản ghi mutable đang lưu.

Điểm cần mang sang phần API thật là những câu hỏi chính xác: định danh lấy ở đâu, đường tìm nào tồn tại, ràng buộc áp vào thuộc tính nào, khi từ chối phải giữ điều gì, và kết quả đã được xác nhận ở tầng nào. Không mang nguyên Map này làm polyfill, không suy từ các thao tác RAM đồng bộ ra cách native transaction hoạt động.

## Tài liệu tham khảo

Các nguồn sơ cấp được đối chiếu ngày **17/12/2026**. Đặc tả có thể cập nhật; một Working Draft hoặc Editor’s Draft không phải bảng xác nhận hỗ trợ của mọi phiên bản trình duyệt. Thuật toán lab, DTO, giới hạn và bộ bài tập là thiết kế minh họa riêng.

- [W3C Indexed Database API 3.0: Constructs](https://www.w3.org/TR/IndexedDB-3/#constructs): đối chiếu database, store, key, key path và index.
- [W3C IndexedDB: Object store interface](https://www.w3.org/TR/IndexedDB-3/#object-store-interface): hợp đồng thao tác store và ý định thêm/thay thế; không lấy wrapper lab làm chữ ký native.
- [W3C IndexedDB: Transaction lifecycle](https://www.w3.org/TR/IndexedDB-3/#transaction-lifecycle): ranh giới request và transaction mà lab không thực hiện.
- [WHATWG HTML: StructuredSerializeForStorage](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage): cơ chế tuần tự hóa cho lưu trữ, khác vai trò JSON trong UI của bài.
- [WHATWG Storage: storage keys](https://storage.spec.whatwg.org/#storage-keys): tên database không tự xác lập toàn bộ ngữ cảnh lưu trữ.
- [ECMAScript: Map objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects): ngữ nghĩa Map dùng trong mô hình, không thay thế ngữ nghĩa key của IndexedDB.
