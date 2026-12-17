# Thiết kế keyPath, khóa tự tăng và chỉ mục

> **Trọng tâm bài học:** Tách định danh bản ghi, cách cấp khóa và đường truy vấn thành ba quyết định độc lập. **Nguyên tắc cốt lõi:** Khóa chính giữ danh tính; chỉ mục phục vụ câu hỏi cụ thể; kết quả cấp khóa không thay thế xác nhận hoàn tất một giao dịch.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn khóa trong giá trị hoặc khóa nằm ngoài giá trị và giải thích vai trò của `keyPath`.
2. Dự đoán các ca cấp khóa tự động, cung cấp khóa tường minh, ghi thất bại và tạo khoảng trống.
3. Phân biệt khóa chính, khóa nghiệp vụ và khóa của chỉ mục, không dùng vị trí mảng làm định danh.
4. Thiết kế chỉ mục thường, `unique`, nhiều phần và `multiEntry` theo câu hỏi truy vấn.
5. Kiểm tra kết quả sau thay thế bản ghi, bảo vệ bản gốc khi gặp ràng buộc và không coi chỉ mục là bộ kiểm tra schema.
6. Giải thích chính xác điều mô hình RAM chứng minh được và điều cần kiểm thử riêng với IndexedDB trong trình duyệt.

## 1. Bắt đầu từ câu hỏi của giao diện

Giả sử một trang học tập hiển thị catalog tổng hợp ba bài. Không có tên người, tài khoản, lịch sử học hay dữ liệu lấy từ mạng. Mỗi hàng có một mã nghiệp vụ, nhóm, thứ hạng nhỏ và một vài nhãn. Bạn cần mở đúng một bài để sửa nhãn hiển thị, tìm bằng mã, liệt kê theo nhóm và lọc theo nhãn.

| Bài tổng hợp | Mã | Nhóm | Hạng | Nhãn |
| --- | --- | --- | --- | --- |
| Cấu trúc DOM | DOM-01 | web | 1 | dom, ui |
| Biểu mẫu | FORM-02 | web | 2 | forms, ui |
| Công việc nền | WORK-03 | perf | 1 | worker |

Danh tính của hàng không nên đổi khi sửa tiêu đề hoặc chuyển nhóm. Nếu lấy tiêu đề làm khóa chính, một thao tác đổi chữ có thể trở thành thao tác chuyển danh tính. Nếu lấy số thứ tự trên màn hình, sắp xếp lại cũng làm đường dẫn sửa trỏ vào hàng khác. Trong bài này, ta chọn `id` số làm danh tính nội bộ; `code` là mã nghiệp vụ cần duy nhất nhưng có đường truy vấn riêng.

Đó là **quyết định của ứng dụng mẫu**, không phải quy tắc rằng mọi object store đều cần số tự tăng. Nếu mã nghiệp vụ thực sự ổn định và đủ làm định danh, dùng chính mã làm khóa có thể đơn giản hơn. Hãy trả lời bằng bất biến cần bảo vệ thay vì chọn cấu hình theo thói quen.

Bốn câu hỏi dẫn đến bốn đường đọc:

- Đã biết danh tính: lấy theo `id`.
- Đã biết mã chính xác: tìm qua `by_code`.
- Cần mọi bài của một nhóm: tìm qua `by_track`.
- Cần một cặp nhóm–hạng hoặc một nhãn: dùng đường tương ứng, không phân tích chuỗi tự ghép.

**Phạm vi chạy:** Toàn bộ sản phẩm trong bài là mô hình đồng bộ trong RAM với tối đa tám hàng tổng hợp. Nó không mở database, không gọi `indexedDB`, không truy cập Web Storage, không ghi tệp và không gửi yêu cầu mạng. Các số `id` chỉ là nhãn của lượt mô phỏng. Khi tải lại trang, dữ liệu mẫu biến mất.

## 2. Đọc bản thiết kế: ba tên gần nhau, ba trách nhiệm

### 2.1. Khóa chính không phải keyPath

Khóa chính là giá trị định danh một bản ghi trong store. `keyPath` mô tả cách lấy khóa đó từ giá trị được lưu. Chẳng hạn, với một giá trị có dạng `{ id: 7, title: "Bài mẫu" }`, đường `"id"` chỉ ra nơi lấy số 7; bản thân chữ `"id"` không phải khóa của hàng.

Khóa ngoài giá trị gọi là out-of-line; khóa lấy qua keyPath gọi là in-line. Trong API thật, store in-line lấy khóa từ giá trị, không nhận thêm đối số khóa riêng cho `add`/`put`. Một lỗi thiết kế phổ biến là cấu hình in-line nhưng vẫn truyền khóa như đang dùng out-of-line. Bản tóm tắt cấu hình và giới hạn này dựa trên [W3C IndexedDB: object store](https://w3c.github.io/IndexedDB/#object-store-construct) và [add/put](https://w3c.github.io/IndexedDB/#add-or-put).

Trong catalog, ba thành phần nên được đọc như sau:

| Thành phần | Câu hỏi nó trả lời | Ví dụ của bài |
| --- | --- | --- |
| Primary key | Đây là hàng nào? | `7` |
| Key path | Lấy khóa ở đâu trong giá trị? | `"id"` |
| Index name | Chọn đường truy vấn nào? | `"by_code"` |
| Index key path | Lấy dữ kiện truy vấn từ đâu? | `"code"` |
| Index key | Đang tìm giá trị truy vấn nào? | `"DOM-01"` |

Đọc `store.index("by_code")` như chọn đường tìm kiếm, không như lấy hàng có khóa chính `"by_code"`. Ngược lại, biết mã `DOM-01` không có nghĩa truyền mã đó vào một store lấy khóa số sẽ tự đi qua chỉ mục.

### 2.2. Bảng lựa chọn schema

Bảng này là bản ghi quyết định, không thực hiện lời gọi nền tảng:

| Key path của store | Tự cấp khóa | Trách nhiệm dữ liệu |
| --- | --- | --- |
| `null` | Không | Bên gọi cung cấp khóa ngoài giá trị |
| `null` | Có | Có thể nhận khóa ngoài hoặc nhận khóa được cấp |
| `"id"` | Không | Giá trị phải cung cấp khóa hợp lệ tại `id` |
| `"id"` | Có | Dùng khóa có sẵn hoặc cấp khóa khi đường khóa không có giá trị |
| `["track", "code"]` | Không | Cả bộ thành phần tạo nên danh tính |

Không ghép `autoIncrement` với keyPath dạng danh sách hoặc chuỗi rỗng. Có thể có keyPath đi qua thuộc tính lồng, như `"meta.id"`; đây là đường thuộc tính, không phải biểu thức JavaScript hay cú pháp mảng `items[0]`. Xem [W3C: createObjectStore](https://w3c.github.io/IndexedDB/#dom-idbdatabase-createobjectstore) và [key path](https://w3c.github.io/IndexedDB/#key-path-construct).

Khi viết bản thiết kế cho catalog, ta ghi rõ ý định thay vì thực thi schema native:

```js
const catalogPlan = {
  store: "lessons",
  keyPath: "id",
  autoIncrement: true,
  indexes: [
    { name: "by_code", keyPath: "code", unique: true },
    { name: "by_track", keyPath: "meta.track" },
    { name: "by_track_rank", keyPath: ["meta.track", "rank"] },
    { name: "by_tag", keyPath: "tags", multiEntry: true }
  ]
};
```

Đây chỉ là object dữ liệu để thảo luận. Nó không mở database, không được truyền vào một trình tạo schema tổng quát và không tự tạo ràng buộc. Tên index do mình đặt; tên field do schema dữ liệu quy định. Việc hai tên trùng nhau không tạo mối liên hệ tự động.

### 2.3. Chọn định danh ổn định trước khi chọn bộ cấp số

Trong thiết kế mẫu, một lần đổi `title` hoặc `meta.track` không đổi `id`. `code` duy nhất giúp nhận biết hai bản nhập bị trùng, nhưng ứng dụng vẫn có thể quy định một quy trình sửa mã. Sự tách biệt đó có giá: cần quản lý cả khóa chính lẫn ràng buộc mã. Bù lại, giao diện chỉnh sửa không phải dựa vào một trường có thể thay đổi.

Nếu dùng khóa ghép làm danh tính, thay một thành phần có thể đồng nghĩa chuyển sang danh tính khác. Đừng xây UI đổi nhóm rồi âm thầm giả định đó vẫn là một cập nhật bằng khóa cũ. Bài này không thực hiện di chuyển khóa; mọi lệnh thay thế đều giữ `id` đã chọn.

Khóa tự cấp có phạm vi store cục bộ. Nó không phải mã toàn cục để hợp nhất hai catalog độc lập. Hai store mới có thể cùng xuất hiện số 1 mà không có xung đột nội bộ. Để liên kết dữ liệu từ các nguồn, cần thiết kế định danh riêng theo yêu cầu, không suy ra tính duy nhất toàn cục từ cách bộ đếm hoạt động.

## 3. Bộ cấp khóa không phải bộ đếm số lượng

### 3.1. Lập dự đoán bằng trạng thái, không bằng số hàng

Mô hình của bài bắt đầu `next = 1`. Sau ba lần thêm tự động thành công, có ba hàng và `next = 4`. Hai giá trị tình cờ liên hệ, nhưng chúng biểu diễn hai việc khác nhau:

- `rows.size` là số hàng còn có trong lượt RAM.
- `next` là ứng viên tiếp theo của bộ cấp khóa mô phỏng.

Xóa hàng 2 không làm ứng viên giảm về 3. Thêm một hàng với khóa tường minh 8 làm lần cấp sau trong mô hình nhận 9. Một lệnh bị từ chối vì mã trùng không được thay đổi cả hàng lẫn ứng viên. Chính các tình huống này làm việc lấy `size + 1` để giả làm generator trở nên sai.

Đặc tả quy định generator riêng cho từng store, khởi đầu ở 1, cập nhật khi phù hợp với khóa số, hoàn lại khi thao tác/giao dịch bị hoàn tác; xóa bản ghi không đặt lại generator. Mô hình chỉ chọn một miền số nguyên rất nhỏ để quan sát các ý này. Nó **không** mô phỏng toàn bộ miền khóa hay giới hạn số của IndexedDB. [W3C: key generators](https://w3c.github.io/IndexedDB/#key-generator-concept).

### 3.2. Thiếu khóa không đồng nghĩa khóa sai kiểu

Trong fixture, không có `id` hoặc `id` bằng `undefined` được hiểu là cần cấp. `id: null`, chuỗi `"4"`, số không nguyên hay ngoài miền 1–20 bị validator của **ứng dụng mẫu** từ chối. Việc dùng miền 1–20 là giới hạn học tập, không phải giới hạn của API thật.

Ta chủ động không tự ép chuỗi sang số, không dùng `Number(raw) || next` và không kiểm bằng `if (!value.id)`. Những cách đó trộn dữ liệu không hợp lệ với yêu cầu cấp khóa. Một UI tốt cần biết đang tạo mới hay thay thế trước khi dựng DTO.

Trong nền tảng thật, tập khóa hợp lệ rộng hơn DTO ở đây; không nên tổng quát hóa validator số của catalog thành validator IndexedDB. Chẳng hạn, việc một giá trị dùng được trong bản ghi không có nghĩa nó dùng được làm khóa. Bài chọn miền hẹp để tách logic ứng dụng khỏi chi tiết so sánh khóa tổng quát.

### 3.3. Nhận khóa không phải nhận bảo đảm lưu bền vững

Core RAM trả kết quả ngay, vì không có request hay giao dịch bất đồng bộ. Khi chuyển sang IndexedDB thật, phải phân biệt kết quả request với hoàn tất transaction. Đừng chuyển nhãn “đã lưu xong” từ core này vào UI native mà bỏ qua trạng thái cuối của giao dịch.

Trong bài, nhãn đúng là “kết quả mô hình”. Không có lời hứa về đĩa, quota, eviction, quyền truy cập hoặc vòng đời tab. Kiểm thử Node chỉ chứng minh phép biến đổi có đầu vào xác định; nó không chứng minh bộ lập lịch hay cơ chế lưu trữ của trình duyệt.

## 4. Chỉ mục là bản thiết kế câu hỏi

Sơ đồ dưới đọc từ trái sang phải theo hợp đồng của lab: chọn danh tính, xét toàn bộ ứng viên, rồi mới công bố các đường truy vấn. Nhánh lỗi quay về trạng thái đã chốt; không phải một bước ghi rồi cố sửa lại. Generator và unique giải quyết hai câu hỏi khác nhau, còn compound và multiEntry chỉ thay cách tra sau khi có dữ liệu hợp lệ.

```mermaid
flowchart LR
  A["DTO tổng hợp nhỏ"] --> B{"DTO đúng hợp đồng?"}
  B -->|Không| C["Từ chối và giữ snapshot cũ"]
  B -->|Có| D{"Có id hợp lệ?"}
  D -->|Không có id| E["Đề nghị khóa next trong lab"]
  D -->|Có| F["Giữ danh tính tường minh"]
  E --> G["Dựng candidate chưa commit"]
  F --> G
  G --> H{"Khóa và code có xung đột?"}
  H -->|Có| C
  H -->|Không| I["Commit rows, index và next cùng lượt RAM"]
  I --> J{"Câu hỏi của view là gì?"}
  J -->|Mã chính xác| K["by_code: unique code"]
  J -->|Nhóm| L["by_track: nhiều record"]
  J -->|Cặp nhóm và hạng| M["by_track_rank: tuple có thứ tự"]
  J -->|Một nhãn| N["by_tag: multiEntry mô phỏng"]
  K --> O["Tra primary key của record"]
  L --> O
  M --> O
  N --> O
  O --> P["Trả bản sao DTO cho view"]
```

Đây là sơ đồ quyền thay đổi và truy vấn của mô hình đồng bộ, không phải timeline transaction native. Nhận id hoặc trả DTO chưa thể chứng minh dữ liệu đã bền vững trên thiết bị.

### 4.1. Duy nhất và bắt buộc là hai điều khác nhau

`by_code` được chọn duy nhất vì hai hàng không được có cùng mã nghiệp vụ trong catalog mẫu. Nhưng tính duy nhất của index không thay thế kiểm tra field bắt buộc. Core tự kiểm tra `code`, `title`, `meta.track`, `rank` trước khi dựng indexes; nhờ vậy dữ liệu lỗi bị phân loại rõ, thay vì chờ một kết quả truy vấn thiếu hàng mới đoán ngược nguyên nhân.

Trong IDB, một index không nhất thiết có entry cho mọi record; đường khóa không cho khóa hợp lệ có thể không tạo entry. Không dùng số entry của index như tổng số record nếu chưa có bất biến dữ liệu tương ứng. [W3C: index](https://w3c.github.io/IndexedDB/#index-construct).

### 4.2. Chỉ mục nhiều phần không phải phép giao tùy ý

`by_track_rank` trong mô hình dùng tuple `[track, rank]`, ví dụ `["web", 1]`. Thứ tự thành phần thuộc hợp đồng. `[1, "web"]` không phải truy vấn tương đương. Mô hình chỉ hỗ trợ so khớp đầy đủ cặp đã biết; nó không triển khai range hay tìm theo tiền tố.

Muốn liệt kê mọi bài `web`, ta chọn `by_track`. Ta không đưa chuỗi `"web"` vào cổng tuple rồi mong hệ thống tự suy ra tìm tiền tố. Việc một index ghép có thể hỗ trợ một số dạng truy vấn theo thứ tự không có nghĩa mọi tập điều kiện đều được tối ưu. Hãy viết rõ câu hỏi rồi mới thiết kế đường đọc.

### 4.3. multiEntry khác compound key

`by_tag` tạo liên hệ từ từng nhãn đến danh tính hàng. Một hàng có `tags: ["dom", "ui"]` xuất hiện khi hỏi `dom` và khi hỏi `ui`. Core dùng `Set` để một nhãn lặp trong cùng hàng không nhân đôi hàng trong kết quả của nhãn đó.

Ngược lại, tuple `["web", 1]` trong `by_track_rank` được xem như một khóa truy vấn hoàn chỉnh. Không trải hai phần của tuple thành hai nhãn. Không kết hợp keyPath dạng danh sách với `multiEntry: true` trong thiết kế native. [W3C: createIndex](https://w3c.github.io/IndexedDB/#dom-idbobjectstore-createindex).

Ứng dụng mẫu cũng không mặc định rằng mọi nhãn đều có cùng kiểu chuẩn hóa. `"ui"` và `"UI"` không được âm thầm coi là giống nhau. Demo chỉ nhận tập nhãn viết thường đã định nghĩa. Nếu cần tìm không phân biệt hoa thường trong một sản phẩm khác, hãy quy định một trường chuẩn hóa và chính sách đối chiếu riêng, không hứa index sẽ tự xử lý ngôn ngữ tự nhiên.

## 5. Sản phẩm mẫu: phòng thí nghiệm schema hoàn toàn trong RAM

### 5.1. Hợp đồng và cách quan sát

Lưu nguyên khối HTML sau thành trang thử nghiệm do bạn tự tạo. Không dán vào DevTools của trang tài khoản hay website đang chứa dữ liệu thật. Demo không có thư viện hoặc tài nguyên ngoài. Mỗi lần bấm **Chạy ca mới**, nó tạo một world RAM hoàn toàn mới, nạp lại đúng ba hàng tổng hợp rồi chạy một ca hữu hạn.

Đầu ra gồm:

- Tên và mô tả ca.
- Kết quả lệnh hoặc truy vấn.
- Danh sách hàng, ứng viên cấp khóa kế và ảnh các đường chỉ mục.
- Thông báo giới hạn bằng chứng.

Nút **Chạy kiểm tra lõi** chạy assertion với world riêng, không sửa world đang hiển thị. Có thể quan sát lỗi có chủ đích mà không phải tạo một database hỏng. Không tăng số hàng, mở rộng miền khóa hay nối API native vào để làm ca khó hơn.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lab keyPath và index trong RAM</title>
<style>
  body { font: 1rem/1.55 system-ui,sans-serif; max-width: 64rem;
    margin: 2rem auto; padding: 0 1rem; }
  label, button, select { font: inherit; }
  select { max-width: 100%; padding: .4rem; }
  button { padding: .4rem .7rem; margin: .4rem .4rem .4rem 0; }
  button:focus-visible, select:focus-visible { outline: 3px solid #1769aa; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f4f7;
    padding: 1rem; border: 1px solid #a8b2bd; }
</style>
</head>
<body>
<h1>Khóa và đường truy vấn: mô hình RAM</h1>
<p>Chỉ dữ liệu tổng hợp. Không IndexedDB, Web Storage, mạng hoặc ghi tệp.</p>
<label for="case">Chọn một ca độc lập</label>
<select id="case">
  <option value="generated">Thêm và nhận khóa tự cấp</option>
  <option value="duplicateCode">Từ chối mã nghiệp vụ trùng</option>
  <option value="duplicateKey">Từ chối khóa chính trùng khi thêm</option>
  <option value="replace">Thay thế giữ danh tính và cập nhật index</option>
  <option value="noIdPut">Thay thế nhưng quên id</option>
  <option value="explicit">Khóa tường minh làm tiến generator</option>
  <option value="failedHigh">Lệnh khóa cao bị từ chối không làm tiến generator</option>
  <option value="hole">Bỏ một hàng không lấp lại khoảng trống</option>
  <option value="tags">Nhãn lặp trong một hàng không nhân đôi kết quả</option>
  <option value="compound">Truy vấn đúng cặp nhóm–hạng</option>
  <option value="sparse">Hàng không có nhãn vẫn ở store</option>
</select>
<div>
<button id="run" type="button">Chạy ca mới</button>
<button id="test" type="button">Chạy kiểm tra lõi</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<pre id="output" aria-label="Kết quả mô hình"></pre>
<script>
"use strict";
const keyIndexLab = (() => {
  const tracks = new Set(["web", "perf"]);
  const tagSet = new Set(["dom", "ui", "forms", "worker", "perf"]);
  const copy = row => ({ ...row, meta: { ...row.meta },
    ...(row.tags === undefined ? {} : { tags: [...row.tags] }) });
  const okayId = id => Number.isInteger(id) && id >= 1 && id <= 20;
  const fail = reason => ({ ok: false, reason });
  const tuple = (track, rank) => JSON.stringify([track, rank]);
  function valid(value) {
    if (!value || typeof value !== "object" || Array.isArray(value)) return false;
    const allowed = new Set(["id", "code", "title", "meta", "rank", "tags"]);
    if (Object.keys(value).some(key => !allowed.has(key))) return false;
    if (value.id !== undefined && !okayId(value.id)) return false;
    if (typeof value.code !== "string" || !/^[A-Z]{2,5}-[0-9]{2}$/.test(value.code)) return false;
    if (typeof value.title !== "string" || !value.title.trim() || value.title.length > 40) return false;
    if (!value.meta || typeof value.meta !== "object" || Array.isArray(value.meta)) return false;
    if (Object.keys(value.meta).length !== 1 || !Object.hasOwn(value.meta, "track") ||
      !tracks.has(value.meta.track)) return false;
    if (!Number.isInteger(value.rank) || value.rank < 1 || value.rank > 5) return false;
    if (value.tags !== undefined && (!Array.isArray(value.tags) || value.tags.length > 3 ||
      Array.from(value.tags).some(tag => !tagSet.has(tag)))) return false;
    return true;
  }
  function indexesFor(rows) {
    const code = new Map(), track = new Map(), pair = new Map(), tag = new Map();
    const add = (map, key, id) => {
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(id);
    };
    for (const row of [...rows.values()].sort((a, b) => a.id - b.id)) {
      if (code.has(row.code)) return fail("DUPLICATE_CODE");
      code.set(row.code, row.id);
      add(track, row.meta.track, row.id);
      add(pair, tuple(row.meta.track, row.rank), row.id);
      for (const label of new Set(row.tags ?? [])) add(tag, label, row.id);
    }
    return { ok: true, code, track, pair, tag };
  }
  function makeStore() {
    let rows = new Map(), next = 1, ix = indexesFor(rows);
    function write(mode, value) {
      if (!valid(value)) return fail("INVALID_DTO");
      const generated = value.id === undefined;
      const id = generated ? next : value.id;
      if (!okayId(id)) return fail("KEY_SPACE_OF_LAB");
      if (mode === "add" && rows.has(id)) return fail("DUPLICATE_KEY");
      if (!rows.has(id) && rows.size >= 8) return fail("ROW_LIMIT_OF_LAB");
      const candidate = new Map(rows);
      candidate.set(id, copy({ ...value, id }));
      const built = indexesFor(candidate);
      if (!built.ok) return built;
      const candidateNext = Math.max(next, id + 1);
      rows = candidate;
      ix = built;
      next = candidateNext;
      return { ok: true, id, generated, kind: mode === "add" ? "added" : "put" };
    }
    function query(name, key) {
      let ids;
      if (name === "by_code" && typeof key === "string") {
        const id = ix.code.get(key);
        ids = id === undefined ? [] : [id];
      } else if (name === "by_track" && tracks.has(key)) {
        ids = ix.track.get(key) ?? [];
      } else if (name === "by_tag" && tagSet.has(key)) {
        ids = ix.tag.get(key) ?? [];
      } else if (name === "by_track_rank" && Array.isArray(key) && key.length === 2 &&
        tracks.has(key[0]) && Number.isInteger(key[1]) && key[1] >= 1 && key[1] <= 5) {
        ids = ix.pair.get(tuple(key[0], key[1])) ?? [];
      } else return fail("BAD_QUERY_OF_LAB");
      return { ok: true, rows: ids.map(id => copy(rows.get(id))) };
    }
    function removeOne(id) {
      if (!okayId(id)) return fail("INVALID_ID");
      if (!rows.has(id)) return fail("NOT_FOUND_OF_LAB");
      const candidate = new Map(rows);
      candidate.delete(id);
      const built = indexesFor(candidate);
      rows = candidate;
      ix = built;
      return { ok: true, id };
    }
    const entries = map => [...map].map(([key, value]) => [key,
      Array.isArray(value) ? [...value] : value]);
    function snapshot() {
      return { rows: [...rows.values()].sort((a, b) => a.id - b.id).map(copy), next,
        indexes: { by_code: entries(ix.code), by_track: entries(ix.track),
          by_track_rank: entries(ix.pair), by_tag: entries(ix.tag) } };
    }
    return { add: value => write("add", value), put: value => write("put", value),
      query, removeOne, snapshot };
  }
  const row = (code = "CSS-04", extra = {}) => ({
    code, title: "Bài tổng hợp", meta: { track: "web" }, rank: 3,
    tags: ["ui"], ...extra
  });
  function seeded() {
    const store = makeStore();
    const fixtures = [
      row("DOM-01", { title: "Cấu trúc DOM", rank: 1, tags: ["dom", "ui"] }),
      row("FORM-02", { title: "Biểu mẫu", rank: 2, tags: ["forms", "ui"] }),
      row("WORK-03", { title: "Công việc nền", meta: { track: "perf" },
        rank: 1, tags: ["worker"] })
    ];
    for (const value of fixtures) {
      if (!store.add(value).ok) throw new Error("Sai fixture seed");
    }
    return store;
  }
  function scenario(name) {
    const store = seeded();
    let result, note;
    switch (name) {
      case "generated":
        result = store.add(row()); note = "Thêm mới: id 4, next 5."; break;
      case "duplicateCode":
        result = store.add(row("DOM-01")); note = "Mã trùng: cả rows và next giữ nguyên."; break;
      case "duplicateKey":
        result = store.add(row("CSS-04", { id: 2 })); note = "add không thay hàng id 2."; break;
      case "replace":
        result = store.put(row("FORM-02", { id: 2, title: "Biểu mẫu mới",
          meta: { track: "perf" }, rank: 2, tags: ["perf"] }));
        note = "id 2 giữ nguyên; entry nhóm/nhãn cũ không còn."; break;
      case "noIdPut":
        result = store.put(row()); note = "Không id: mô hình cấp id 4, không tự tìm mã để thay."; break;
      case "explicit":
        result = [store.add(row("CSS-08", { id: 8 })), store.add(row())];
        note = "Khóa tường minh 8 thành công; lần tự cấp sau nhận 9."; break;
      case "failedHigh":
        result = [store.add(row("DOM-01", { id: 8 })), store.add(row())];
        note = "Lệnh đầu bị từ chối; lần sau vẫn nhận 4, không nhận 9."; break;
      case "hole":
        result = [store.removeOne(2), store.add(row())];
        note = "Không còn 2 nhưng khóa mới là 4; không đánh lại số hàng."; break;
      case "tags":
        result = [store.add(row("CSS-04", { tags: ["ui", "ui", "dom"] })),
          store.query("by_tag", "ui")];
        note = "Nhãn ui lặp trong hàng 4, kết quả vẫn chỉ có 1, 2, 4."; break;
      case "compound":
        result = [store.query("by_track_rank", ["web", 1]),
          store.query("by_track", "web"), store.query("by_track_rank", "web")];
        note = "Cặp đầy đủ khác nhóm đơn; cổng tuple từ chối chuỗi."; break;
      case "sparse": {
        const value = row(); delete value.tags;
        result = [store.add(value), store.query("by_tag", "ui")];
        note = "Hàng 4 vẫn ở store nhưng không có entry nhãn."; break;
      }
      default: return fail("UNKNOWN_SCENARIO");
    }
    return { ok: true, name, note, result, state: store.snapshot() };
  }
  function runTests() {
    let count = 0;
    const assert = (condition, label) => {
      count += 1;
      if (!condition) throw new Error("Assertion " + count + ": " + label);
    };
    const eq = (a, b, label) => assert(JSON.stringify(a) === JSON.stringify(b), label);
    const ids = result => result.rows.map(value => value.id);
    const s = seeded();
    eq(s.snapshot().rows.length, 3, "seed count");
    eq(s.snapshot().next, 4, "seed generator");
    eq(ids(s.query("by_track", "web")), [1, 2], "group");
    eq(ids(s.query("by_code", "DOM-01")), [1], "business key");
    eq(ids(s.query("by_tag", "ui")), [1, 2], "shared label");
    eq(ids(s.query("by_track_rank", ["web", 1])), [1], "tuple");
    eq(s.query("by_track_rank", "web").ok, false, "no implicit prefix");
    eq(s.query("by_track_rank", [1, "web"]).ok, false, "tuple order");
    eq(s.query("none", "ui").ok, false, "known index only");
    const before = s.snapshot();
    eq(s.add(row("DOM-01")).reason, "DUPLICATE_CODE", "unique");
    eq(s.snapshot(), before, "unique failure preserves everything");
    eq(s.add(row("CSS-04", { id: 2 })).reason, "DUPLICATE_KEY", "add identity");
    eq(s.snapshot(), before, "key failure preserves everything");
    eq(s.add(row("DOM-01", { id: 8 })).reason, "DUPLICATE_CODE", "high failed key");
    eq(s.snapshot().next, 4, "failed high key not adopted");
    const supplied = row();
    eq(s.add(supplied).id, 4, "generated result");
    eq(supplied.id, undefined, "input not mutated");
    eq(s.snapshot().next, 5, "generator increment");
    supplied.meta.track = "perf";
    supplied.tags[0] = "perf";
    eq(s.query("by_code", "CSS-04").rows[0].meta.track, "web", "write copy");
    const view = s.query("by_code", "CSS-04"); view.rows[0].title = "Thay ở view";
    eq(s.query("by_code", "CSS-04").rows[0].title, "Bài tổng hợp", "read copy");
    eq(s.put(row("FORM-02", { id: 2, meta: { track: "perf" }, tags: ["perf"] })).ok,
      true, "replace existing identity");
    eq(s.snapshot().rows.length, 4, "replace does not add");
    eq(ids(s.query("by_track", "web")), [1, 4], "old group removed");
    eq(ids(s.query("by_track", "perf")), [2, 3], "new group indexed");
    eq(ids(s.query("by_tag", "forms")), [], "old tag removed");
    eq(ids(s.query("by_tag", "perf")), [2], "new tag added");
    eq(s.snapshot().next, 5, "lower explicit id not lower next");
    const prior = s.snapshot();
    eq(s.put(row("DOM-01", { id: 2 })).reason, "DUPLICATE_CODE", "replace conflict");
    eq(s.snapshot(), prior, "replace conflict does not lose old row");
    const t = seeded();
    eq(t.add(row("CSS-08", { id: 8 })).id, 8, "explicit key");
    eq(t.snapshot().next, 9, "explicit key updates generator");
    eq(t.add(row()).id, 9, "next follows explicit key");
    eq(t.removeOne(2).ok, true, "remove one");
    eq(t.snapshot().next, 10, "remove not reset generator");
    eq(t.query("by_code", "FORM-02").rows, [], "removed code");
    eq(t.removeOne(2).reason, "NOT_FOUND_OF_LAB", "model-specific missing result");
    eq(t.snapshot().next, 10, "missing remove preserves next");
    const u = seeded();
    eq(u.add(row("CSS-04", { tags: ["ui", "ui", "dom"] })).ok, true, "tag repeats");
    eq(ids(u.query("by_tag", "ui")), [1, 2, 4], "dedup within record");
    const noTags = row("NOTE-05"); delete noTags.tags;
    eq(u.add(noTags).ok, true, "optional absent");
    eq(u.snapshot().rows.length, 5, "store still has sparse row");
    eq(ids(u.query("by_tag", "ui")), [1, 2, 4], "index not total count");
    eq(u.add(row("NULL-06", { id: null })).reason, "INVALID_DTO", "null id");
    eq(u.add(row("TEXT-06", { id: "6" })).reason, "INVALID_DTO", "string id");
    eq(u.add(row("ZERO-06", { id: 0 })).reason, "INVALID_DTO", "domain bound");
    eq(u.add(row("MISS-06", { meta: {} })).reason, "INVALID_DTO", "required track");
    eq(u.add(row("LONG-06", { tags: ["ui", "ui", "ui", "ui"] })).reason,
      "INVALID_DTO", "bounded input");
    const v = seeded();
    eq(v.put(row()).id, 4, "put without identity creates");
    eq(v.snapshot().rows.length, 4, "put is not find-by-code");
    const mark = v.snapshot();
    eq(v.put(row("DOM-01")).reason, "DUPLICATE_CODE", "no implicit business upsert");
    eq(v.snapshot(), mark, "failed no-id put preserved");
    const edge = makeStore();
    eq(edge.add(row("EDGE-20", { id: 20 })).ok, true, "last model explicit id");
    eq(edge.snapshot().next, 21, "model next outside domain");
    eq(edge.add(row()).reason, "KEY_SPACE_OF_LAB", "model bound not IDB limit");
    eq(edge.snapshot().rows.length, 1, "no partial boundary write");
    eq(seeded().snapshot().next, 4, "isolated worlds");
    const empty = seeded().query("by_code", "NONE-00");
    eq(empty, { ok: true, rows: [] }, "missing query is not an error");
    return { ok: true, assertions: count,
      scope: "Logic RAM, không native IndexedDB hoặc trình duyệt" };
  }
  return Object.freeze({ makeStore, seeded, row, scenario, runTests });
})();
globalThis.keyIndexLab = keyIndexLab;
</script>
<script>
"use strict";
function mountKeyIndexLab(doc, api) {
  const select = doc.getElementById("case");
  const run = doc.getElementById("run");
  const test = doc.getElementById("test");
  const output = doc.getElementById("output");
  const status = doc.getElementById("status");
  let disposed = false;
  function show() {
    if (disposed) return;
    const result = api.scenario(select.value);
    output.textContent = JSON.stringify(result, null, 2);
    status.textContent = result.ok ? "Ca RAM đã chạy. Không ghi dữ liệu thật." : "Ca không hợp lệ.";
  }
  function check() {
    if (disposed) return;
    try {
      const result = api.runTests();
      status.textContent = result.assertions + " assertions lõi RAM PASS. Không phải test native.";
    } catch (error) {
      status.textContent = "Kiểm tra thất bại: " + error.message;
    }
  }
  run.addEventListener("click", show);
  test.addEventListener("click", check);
  show();
  return () => {
    disposed = true;
    run.removeEventListener("click", show);
    test.removeEventListener("click", check);
  };
}
if (typeof document !== "undefined") mountKeyIndexLab(document, keyIndexLab);
</script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế phải đọc cùng mã

**Một: clone DTO và chỉ commit sau kiểm tra toàn bộ ứng viên.** `write()` dựng `candidate`, tạo bộ chỉ mục mới và chỉ gán `rows`, `ix`, `next` sau khi không có lỗi. Bài không giả lập cơ chế giao dịch IDB. Đây là cách làm đồng bộ trong RAM để một lệnh lỗi không để lại trạng thái nửa cũ nửa mới. Đường lỗi unique được quan sát qua snapshot, không chỉ qua dòng chữ trên giao diện.

**Hai: rebuild chỉ mục vì fixture nhỏ, không để chứng minh hiệu năng.** `indexesFor()` duyệt tối đa tám hàng. Cách này làm entry cũ biến mất rõ ràng khi thay dữ liệu. Nó không phải kiến trúc cần dùng cho catalog lớn, không mô phỏng B-tree và không có phép đo tốc độ. Không thể so độ nhanh native bằng cách tăng mảng của mô hình.

**Ba: UI chọn ca cố định thay vì nhận mã tùy ý.** Người học điều khiển câu hỏi và quan sát đầu ra, không có cổng nhập đối tượng tùy ý, không có đường gọi provider thật. Mỗi ca tạo world riêng nên không phải nhớ dọn dữ liệu giữa các thử nghiệm. Các nút chỉ thay RAM và vùng văn bản, không thực hiện quyền lưu trữ nào.

### 5.3. Kết quả đầu-cuối cần đạt

Chọn ca **Thay thế giữ danh tính và cập nhật index**. Đầu ra phải có `result.ok === true`, `result.id === 2`, hàng số 2 ở nhóm `perf`, còn tổng số hàng là 3. Entry `forms` không còn trong `by_tag`; `perf` dẫn đến id 2; `by_track` của `web` chỉ còn id 1. `next` vẫn bằng 4.

Nếu chỉ nhìn thấy nhãn thành công mà không kiểm các đường đọc, bạn có thể bỏ sót bug giữ entry cũ. Nếu xóa hàng cũ trước rồi mới kiểm mã trùng, bạn có thể mất dữ liệu khi lệnh mới bị từ chối. Mô hình dùng snapshot trước/sau để kiểm cả hai lớp lỗi đó.

Ca **Lệnh khóa cao bị từ chối** là đối chứng quan trọng: ứng viên 8 chỉ được xét trong candidate; nó không trở thành mốc generator khi mã `DOM-01` đã thuộc hàng khác. Lệnh hợp lệ sau đó vẫn nhận 4. Không dùng việc khóa cao đã xuất hiện trong tham số làm bằng chứng nó đã được chấp nhận.

## 6. Đọc sâu các bất biến của core

### 6.1. Thay thế toàn bộ không phải vá một vài field

`put()` của mô hình lấy DTO mới làm toàn bộ giá trị của hàng tại khóa đã chọn. Nó không tự giữ trường cũ mà DTO mới không có. Trong ca `replace`, `tags: ["perf"]` thay cả danh sách nhãn, không nối thêm vào `forms, ui`. Đường đọc sau đó phải phản ánh giá trị mới, không phải hợp của hai thế hệ.

Khi một form chỉ cho chỉnh tiêu đề, controller có thể cần dựng DTO đầy đủ từ bản đã đọc và thay trường cho phép. Bước đó thuộc ứng dụng, không được gán cho `put` như một hành vi patch. Cũng không nên chép mọi field từ form vào record bằng cách trải object tùy ý: hãy xác định field được phép đổi và giữ danh tính trong một biến riêng.

Ví dụ ý định sửa tiêu đề trong chính mô hình RAM:

```js
function replaceTitleInLab(store, id, newTitle) {
  const current = store.snapshot().rows.find(value => value.id === id);
  if (!current) return { ok: false, reason: "MISSING_ROW_OF_LAB" };
  return store.put({ ...current, title: newTitle });
}
const titleStore = keyIndexLab.seeded();
const titleResult = replaceTitleInLab(titleStore, 2, "Biểu mẫu có nhãn rõ");
console.assert(titleResult.ok && titleResult.id === 2);
console.assert(titleStore.query("by_code", "FORM-02").rows[0].tags[0] === "forms");
```

Đây chỉ là thao tác đồng bộ của lab. Đọc snapshot rồi ghi ở một thời điểm khác trong ứng dụng thật không tự thành compare-and-swap hay giao dịch nguyên tử. Hai tab có thể cần chiến lược cập nhật khác. Không dùng hàm trên để suy ra cách tránh mất cập nhật trong native IndexedDB.

### 6.2. Xác minh cả phía cũ và phía mới

Một bài kiểm tra thay nhóm chỉ xác nhận `query("by_track", "perf")` có id 2 là chưa đủ. Nếu entry cũ vẫn còn, hàng 2 có thể xuất hiện đồng thời ở hai nhóm dù record chỉ có một nhóm. Bộ kiểm tra công bố kiểm cả:

1. Hàng 2 còn tồn tại với danh tính cũ.
2. Tổng số hàng không tăng.
3. Nhóm cũ không còn id 2.
4. Nhóm mới có id 2.
5. Nhãn cũ `forms` không trả hàng đó.
6. Nhãn mới `perf` trả hàng đó.
7. Generator không lùi khi ghi bằng một id nhỏ hơn `next`.

Cách đặt assertion này là một kỹ thuật kiểm chứng ứng dụng: kiểm bất biến trước/sau của cùng tình huống. Không cần tạo thêm một catalog lớn để tìm lỗi cập nhật chỉ mục. Với fixture ba hàng, sai sót đã quan sát được.

### 6.3. Giữ nguyên trạng thái khi dữ liệu bị từ chối

Core không sửa `rows` rồi mới phát hiện mã trùng. Nó dựng candidate trong biến cục bộ. Nếu `indexesFor(candidate)` trả lỗi, mọi tham chiếu trạng thái đã chốt vẫn giữ nguyên. `next` cũng chỉ nhận `candidateNext` sau bước đó.

Hãy đọc hai câu khác nhau:

- “Chưa có kết quả chấp nhận” là trạng thái điều khiển của lệnh.
- “Dữ liệu cũ còn nguyên” là bất biến cần kiểm tra bằng snapshot.

Một hàm trả `{ ok: false }` không tự chứng minh điều thứ hai. Nếu ai đó chuyển `rows = candidate` lên trước kiểm unique, cùng câu trả lỗi vẫn xuất hiện nhưng bản ghi đã bị thay. Vì thế test so toàn bộ snapshot trước/sau có giá trị hơn test chỉ nhìn `reason`.

### 6.4. Tách sao chép với kiểu dữ liệu được nền tảng hỗ trợ

`copy()` trong lab chỉ biết đúng DTO đã định nghĩa: object phẳng có `meta` nhỏ và mảng nhãn. Nó không phải bộ structured clone tổng quát. Không truyền Date, Blob, Map hoặc object có hành vi tùy ý vào hàm này rồi kết luận điều gì về khả năng lưu của IndexedDB.

IDB thật dùng cơ chế tuần tự hóa cho lưu trữ, không phải `JSON.stringify` mặc định. Ngược lại, `JSON.stringify([track, rank])` ở đây chỉ dùng làm khóa nội bộ của một `Map` cho tuple có dạng cố định. Nó không được dùng để serialize toàn bộ record và không phải hàm mã hóa khóa IndexedDB phổ quát. [WHATWG HTML: dữ liệu có cấu trúc](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage).

Hai phép sao chép có thể kiểm ngay trong lab:

- Sửa `supplied.meta.track` sau `add` không làm record đã nhận đổi nhóm.
- Sửa một object trong kết quả `query` không làm lần `query` tiếp theo đổi giá trị.

Điều này giúp view không vô tình trở thành writer. Nó không chứng minh hệ thống có versioning, lịch sử hay khóa chống cập nhật đồng thời.

### 6.5. Không dùng generator như dữ liệu trình bày

Một màn hình có ba hàng nhưng các id 1, 3, 4 là trạng thái bình thường của lab sau ca `hole`. UI có thể vẽ số thứ tự 1, 2, 3 bên cạnh, nhưng phải giữ `id` thật trong state điều khiển. “Hàng thứ hai đang hiển thị” và “record id 2” là hai kiểu dữ kiện khác nhau.

Khi chuyển cách sắp xếp, chỉ thứ tự view đổi. Không thay `id` của từng record cho đẹp. Không tính tổng số bài bằng khóa lớn nhất. Không coi khoảng trống là bằng chứng lỗi đồng bộ. Nếu cần số lượng, đếm theo đúng tập bản ghi/câu hỏi đang xét.

## 7. Ánh xạ thiết kế sang API native mà không chạy database

Đoạn dưới cho thấy cách thể hiện kế hoạch bằng các phương thức schema. Hàm chỉ là tài liệu tham chiếu: **demo HTML phía trên không gọi nó**. Nó giả định một database đang ở upgrade transaction và store `lessons` chưa tồn tại. Không truyền connection thật vào trong các bài thực hành này.

```js
function declareNewLessonStoreDuringUpgrade(db) {
  const store = db.createObjectStore("lessons", {
    keyPath: "id",
    autoIncrement: true
  });
  store.createIndex("by_code", "code", { unique: true });
  store.createIndex("by_track", "meta.track");
  store.createIndex("by_track_rank", ["meta.track", "rank"]);
  store.createIndex("by_tag", "tags", { multiEntry: true });
  return store;
}
```

Hàm không mở kết nối, không nâng phiên bản và không quyết định migration. Trong một sản phẩm thật, các bước đó cần thiết kế ở luồng mở/nâng phiên bản; không thể gọi tùy lúc rồi bắt lỗi bằng cách xóa store và tạo lại. Khi phát triển, cần kiểm rằng schema mới tương thích dữ liệu cũ và đường lỗi không làm mất dữ liệu. Bài này không thực hiện đổi schema của bất kỳ database nào.

Có thể kiểm nội dung lời gọi bằng một spy hoàn toàn trong RAM:

```js
function verifyDeclarationWithoutDatabase() {
  const calls = [];
  const fakeStore = {
    createIndex(name, path, options = {}) {
      calls.push({ kind: "index", name, path, options });
    }
  };
  const fakeDb = {
    createObjectStore(name, options) {
      calls.push({ kind: "store", name, options });
      return fakeStore;
    }
  };
  const returned = declareNewLessonStoreDuringUpgrade(fakeDb);
  if (returned !== fakeStore) throw new Error("Sai store được trả");
  if (calls.length !== 5) throw new Error("Thiếu khai báo");
  if (calls[0].options.keyPath !== "id") throw new Error("Sai keyPath");
  if (calls[0].options.autoIncrement !== true) throw new Error("Thiếu generator");
  if (calls[1].options.unique !== true) throw new Error("Thiếu unique code");
  if (calls[2].path !== "meta.track") throw new Error("Sai đường lồng");
  if (JSON.stringify(calls[3].path) !== '["meta.track","rank"]') {
    throw new Error("Sai thứ tự tuple");
  }
  if (calls[4].options.multiEntry !== true) throw new Error("Thiếu multiEntry");
  return { ok: true, calls };
}
console.assert(verifyDeclarationWithoutDatabase().ok);
```

Spy chỉ chứng minh chương trình đề nghị năm khai báo đúng theo kế hoạch. Nó không thực hiện thuật toán schema của IDB, không phát hiện tất cả lỗi native và không chứng minh index đã được tạo thành công. Không đổi nhãn test spy thành “đã kiểm IndexedDB”.

### 7.1. Bảng khác biệt cần giữ khi mang ý tưởng sang sản phẩm

| Mô hình học tập | Nền tảng thật cần xử lý riêng |
| --- | --- |
| Hàm đồng bộ trả object kết quả | Request, event, transaction và thời điểm hoàn tất |
| Miền id 1–20, tối đa tám record | Quy tắc khóa/generator của IndexedDB và hạn mức môi trường |
| Chỉ DTO số–chuỗi–mảng nhỏ | Structured serialization và các kiểu dữ liệu được hỗ trợ |
| Index dựng lại toàn bộ sau mỗi lệnh | Cơ chế index do database quản lý |
| Tuple chỉ so khớp đầy đủ | Key comparison, key ranges và thứ tự cursor |
| `removeOne` thiếu hàng báo lỗi riêng của lab | Không suy ra kết quả `delete` native từ hợp đồng lab |
| Mỗi ca một world cô lập | Nhiều connection/tab, upgrade, quyền và partition |
| Lỗi unique là envelope `reason` | Phân biệt exception đồng bộ, request error và transaction abort |

Không có hàng nào trong bảng cho phép “sửa vài tên phương thức” là đủ chuyển mô hình thành adapter IDB. Cần một lớp điều phối khác để giữ đúng lời hứa với UI. Chẳng hạn, nhãn hoàn tất phải chờ transaction của thao tác thực, trong khi lỗi đầu vào có thể được báo trước khi tạo request.

## 8. Ma trận quan sát và chiến lược kiểm thử

### 8.1. Các ca UI đã định nghĩa

| Ca | Quan sát bắt buộc | Điều không được suy ra |
| --- | --- | --- |
| generated | Record mới id 4, next 5 | Không chứng minh ghi đĩa |
| duplicateCode | Lỗi mã trùng, ba record cũ, next 4 | Không chứng minh đường lỗi event native |
| duplicateKey | Hàng id 2 không bị thay | Không coi mọi conflict là cùng một loại lỗi |
| replace | Id 2 giữ, entry cũ mất, entry mới có | Không gọi đây là patch từng field |
| noIdPut | Thêm một danh tính mới id 4 | Không hiểu put là tự tìm record theo code |
| explicit | Lần tiếp theo nhận 9 sau id 8 thành công | Không hiểu khóa tự cấp là số lượng |
| failedHigh | Lần hợp lệ sau vẫn nhận 4 | Không lấy tham số ứng viên làm khóa đã chốt |
| hole | Không lấp lại khóa 2 | Không coi khoảng trống là dữ liệu mất bất thường |
| tags | Một hàng chỉ xuất hiện một lần cho ui | Không gộp nhầm nhiều hàng cùng nhãn |
| compound | Cặp web,1 khác nhóm web | Không suy ra truy vấn tiền tố đã được mô phỏng |
| sparse | Hàng không tags vẫn có trong store | Không đếm record bằng số entry nhãn |

Các ca độc lập. Đừng cộng kết quả của `explicit` vào `hole` vì mỗi ca đều seed lại. Nếu bạn tự chạy liên tiếp nhiều lệnh trong console của trang mẫu, đó là một tình huống mới và cần ghi rõ trạng thái đầu vào riêng.

### 8.2. Kiểm thử công bố từ cùng core

Sau khi sao chép core HTML, có thể gọi:

```js
const published = keyIndexLab.runTests();
console.log(published);
if (!published.ok || published.assertions !== 57) {
  throw new Error("Bộ kiểm tra công bố chưa khớp");
}
```

Bộ kiểm tra hiện tại có **57 assertion**. Chúng kiểm dữ liệu và quyền thay đổi trạng thái của mô hình, gồm cả snapshot sau lệnh thất bại. Số assertion là dấu mốc để phát hiện chạy thiếu bộ test, không phải thang điểm chất lượng phổ quát. Một assertion chỉ kiểm số lượng hàng không thay cho assertion về đúng danh tính.

Các kiểm tra quan trọng được cố ý phân tách:

- Không trùng khóa chính khi dùng add.
- Không trùng mã nghiệp vụ qua đường unique.
- Put không có danh tính không tự tìm hàng bằng mã.
- Thay thế làm các đường đọc khớp dữ liệu mới.
- Lệnh lỗi không làm tiến generator.
- Đầu vào và kết quả đọc không alias vào trạng thái đã nhận.
- Query không có kết quả là thành công rỗng, khác query sai hợp đồng.
- Giới hạn record/id là giới hạn của lab, không gắn nhãn quota hoặc giới hạn native.

Khi soạn bản này, mã đã lưu được trích từ Markdown và chạy trên **Node v24.24.0**: 57 assertion công bố, 87 assertion logic/biên bổ sung và 21 assertion DOM/event-shim đều PASS. Mười hai đơn vị JavaScript/script, gồm các lời giải và spy schema, được kiểm cú pháp và thực thi trong ngữ cảnh thử hữu hạn. Bẫy truy cập storage native và primitive mạng ghi nhận 0 lần chạm. Đây là bằng chứng cho core/điều phối mô phỏng, không phải chứng nhận native IndexedDB.


Trong lượt rà soát độc lập Phase 2, core trích từ Markdown chạy lại đủ **57 assertion công bố** trên Node v24.24.0; **148 assertion bổ sung** kiểm các ca độc lập, giới hạn DTO/record/id, lệnh lỗi bảo toàn snapshot, cập nhật cả index cũ–mới và sao chép sâu đúng DTO. **26 assertion DOM/event-shim** kiểm lựa chọn ca, nút test không sửa đầu ra, thông báo lỗi và cleanup; cả năm lời giải cùng spy schema thực thi thành công, có 7 `console.assert` trong các snippet. Mười hai đơn vị JavaScript/script biên dịch PASS. Bẫy truy cập native storage và primitive mạng đều bằng 0; không nâng những kết quả này thành kiểm thử database, trình duyệt hay khả năng truy cập thật.

Đối chiếu độc lập [W3C IndexedDB: key generators](https://w3c.github.io/IndexedDB/#key-generator-concept), [createIndex](https://w3c.github.io/IndexedDB/#dom-idbobjectstore-createindex) và [WHATWG StructuredSerializeForStorage](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage) xác nhận các ranh giới được nêu: generator thuộc từng store và có quy tắc hoàn tác; keyPath ghép không đi cùng multiEntry; sao chép DTO hẹp không thay thuật toán tuần tự hóa cho lưu trữ. Đây là đối chiếu đặc tả, không phải kết quả chạy native.

### 8.3. Những kiểm tra không được thay bằng ảnh chụp

Một ảnh đầu ra của ca thành công không phát hiện được việc input bị gắn id ngược trở lại, hay index giữ entry cũ mà UI chưa hỏi đến. Hãy kiểm bằng dữ liệu sau lệnh, tạo một đầu vào mới cho mỗi ca và kiểm một số tình huống lỗi có mục đích.

Đối với UI, cần xác nhận nút chạy ca mới thực sự đọc lựa chọn hiện tại, đầu ra dùng `textContent`, nút test không thay world và hàm cleanup gỡ cả hai listener. DOM shim có thể kiểm luồng sự kiện đơn giản đó, nhưng không xác nhận được bố cục, thứ tự focus, tương phản hay cách trình đọc màn hình thông báo. Các kiểm tra đó phải được ghi riêng khi có trình duyệt thực.

Ở giai đoạn soạn bản này, bằng chứng thực thi là Node và mô hình/shim có điều khiển. **Native IndexedDB, transaction scheduler, quota, persistence, tab/partition, browser rendering, bàn phím, trình đọc màn hình và hiệu năng chưa được kiểm thử.** Demo không gọi primitive mạng hoặc truy cập storage native.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa theo hợp đồng bài |
| --- | --- | --- |
| Sửa tiêu đề tạo bản ghi thứ hai | DTO thay thế thiếu `id`; generator nhận yêu cầu tạo danh tính | Giữ id ngoài field người dùng sửa, truyền lại đúng id đã chọn |
| Tìm DOM-01 trong store khóa số nhưng không thấy | Trộn primary key và business code | Dùng đường `by_code` khi câu hỏi là mã |
| Hai hàng có cùng code dù đã check trước khi ghi | Coi lần đọc trước như một ràng buộc vĩnh viễn | Thiết kế unique ở schema native và xử lý conflict ở kết quả thao tác |
| Ghi thiếu code nhưng mong unique từ chối | Đồng nhất unique với required | Validator riêng cho DTO; index không thay schema nghiệp vụ |
| Sau đổi nhóm, kết quả nhóm cũ vẫn có hàng | Chỉ cập nhật record hoặc thêm entry mới, không loại entry cũ | Kiểm cả phía cũ/mới; ở lab rebuild từ candidate, native để database quản lý index |
| Ca lỗi vẫn làm lần cấp sau nhảy tới 9 | Gán next trước khi toàn bộ candidate được chấp nhận | Chỉ commit trạng thái và candidateNext sau kiểm tra |
| Sau bỏ hàng 2, id mới bị đánh lại là 3 | Dùng số lượng thay generator | Giữ bộ cấp độc lập; view tự có số thứ tự trình bày |
| Một hàng xuất hiện hai lần khi hỏi ui | Lặp nhãn bị biến thành hai entry của cùng hàng | Deduplicate nhãn trong mô hình multiEntry, giữ nhiều record khác nhau |
| Hỏi tuple bằng chuỗi ghép không ổn định | Tự nối thành phần bằng dấu phân cách không có hợp đồng | Giữ tuple có thứ tự; serializer nội bộ chỉ cho cặp cố định |
| Index trả ít hàng hơn store bị hiểu là hỏng | Dùng index thưa như danh sách bắt buộc đầy đủ | Kiểm field nào tùy chọn và chọn đúng nguồn để đếm |
| Thay `meta` của kết quả đọc làm record đổi theo | Trả tham chiếu sống của RAM | Trả DTO sao chép; kiểm lại bằng lần query mới |
| Test spy được báo là test native thành công | Đồng nhất kiểm tham số lời gọi với thực thi nền tảng | Ghi đúng lớp bằng chứng; dành native tests cho môi trường riêng |

Không cần thử dữ liệu nhạy cảm hay tạo tải để tái hiện các lỗi trên. Các fixture nhỏ đủ biểu diễn mâu thuẫn thiết kế. Khi một ca thất bại, giữ lại đầu vào, snapshot trước, kết quả lệnh và snapshot sau để chỉ ra bất biến nào bị vi phạm.

## Bài thực hành

Các bài độc lập, chỉ dùng core RAM và dữ liệu tổng hợp. Làm phần đề trước, sau đó mở lời giải. Không thay `makeStore` bằng database native, không mở rộng số bản ghi để đo hiệu năng và không chạy trên dữ liệu của website thật.

### Bài 1. Phân loại kế hoạch khóa trước khi viết lệnh

Viết một hàm `classifyPlan` cho đúng năm trường hợp đã cho: khóa ngoài không tự cấp, khóa ngoài tự cấp, `id` không tự cấp, `id` tự cấp và khóa ghép không tự cấp. Nếu thử ghép danh sách keyPath với tự cấp hoặc chuỗi rỗng với tự cấp, trả về nhãn cấu hình không phù hợp.

Hàm chỉ phân loại các kế hoạch trong đề, không làm parser keyPath đầy đủ. Tự nêu ai phải cung cấp danh tính trong từng trường hợp. Không mở database để thử lỗi.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
function classifyPlan(plan) {
  const path = plan.keyPath ?? null;
  const generated = plan.autoIncrement === true;
  if (generated && (Array.isArray(path) || path === "")) return "invalid-combination";
  if (path === null) return generated ? "out/generated-or-explicit" : "out/explicit";
  if (Array.isArray(path)) return "in/compound-explicit";
  return generated ? "in/generated-or-explicit" : "in/explicit";
}
const plannedCases = [
  [{ keyPath: null }, "out/explicit"],
  [{ autoIncrement: true }, "out/generated-or-explicit"],
  [{ keyPath: "id" }, "in/explicit"],
  [{ keyPath: "id", autoIncrement: true }, "in/generated-or-explicit"],
  [{ keyPath: ["track", "code"] }, "in/compound-explicit"],
  [{ keyPath: ["track", "code"], autoIncrement: true }, "invalid-combination"],
  [{ keyPath: "", autoIncrement: true }, "invalid-combination"]
];
for (const [plan, expected] of plannedCases) {
  if (classifyPlan(plan) !== expected) throw new Error("Phân loại sai");
}
```

Khóa ngoài cần bên gọi đưa khóa riêng, trừ trường hợp generator được dùng. Khóa in-line lấy từ giá trị; có generator thì có thể cấp khi thiếu đúng theo hợp đồng nền tảng. Khóa ghép trong đề cần đủ các thành phần. Hàm này không xác nhận tên keyPath có cú pháp hợp lệ, không áp dụng Web IDL conversion và không kiểm tra trạng thái upgrade. Đừng dùng kết quả phân loại làm bằng chứng một lệnh native sẽ thành công.

</details>

### Bài 2. Một lần lỗi có được làm tiến generator?

Tạo store mới rỗng. Lần lượt: thêm `DOM-01` tự cấp; thử thêm `DOM-01` với id 8; thêm `FORM-02` tự cấp; bỏ record id 1; thêm `WORK-03` tự cấp. Dự đoán id, next và tập id cuối trước khi chạy.

Yêu cầu kiểm trạng thái ngay sau lệnh lỗi, không chỉ ở cuối. Ghi rõ vì sao bỏ record không tạo cơ hội tái sử dụng id trong generator của mô hình.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
function exerciseGenerator() {
  const store = keyIndexLab.makeStore();
  const check = (test, label) => { if (!test) throw new Error(label); };
  const first = store.add(keyIndexLab.row("DOM-01"));
  check(first.id === 1, "Khóa đầu");
  const beforeFailure = JSON.stringify(store.snapshot());
  const rejected = store.add(keyIndexLab.row("DOM-01", { id: 8 }));
  check(rejected.reason === "DUPLICATE_CODE", "Đúng lý do từ chối");
  check(JSON.stringify(store.snapshot()) === beforeFailure, "Không đổi sau lỗi");
  const second = store.add(keyIndexLab.row("FORM-02"));
  check(second.id === 2, "Không nhận 9");
  check(store.removeOne(1).ok, "Bỏ đúng một hàng");
  const third = store.add(keyIndexLab.row("WORK-03"));
  check(third.id === 3, "Không tái cấp 1");
  check(store.snapshot().next === 4, "Next cuối");
  check(JSON.stringify(store.snapshot().rows.map(value => value.id)) === "[2,3]", "Tập id");
  return { ok: true, first, rejected, second, third };
}
console.assert(exerciseGenerator().ok);
```

Tập id còn lại là 2 và 3; next bằng 4. Số lượng cuối bằng 2 nhưng không dùng nó để tính khóa mới. Lệnh id 8 bị lỗi ở unique, nên cả generator lẫn dữ liệu đều giữ như trước lệnh. Bài không mô phỏng abort cả transaction; không suy ra thứ tự sự kiện native từ chuỗi lời gọi đồng bộ này.

</details>

### Bài 3. Thay mã và nhóm mà không để lại entry cũ

Dùng world seed mới. Thử thay hàng 2 thành mã `DOM-01` trước, xác nhận hàng cũ và mọi index còn nguyên khi bị từ chối. Sau đó thay chính hàng 2 thành mã `CSS-04`, nhóm `perf`, hạng 4 và nhãn `perf`.

Kiểm kết quả theo cả mã cũ/mới, nhóm cũ/mới và tổng số record. Không sửa bằng cách bỏ hàng 2 rồi thêm lại, vì thao tác đó che đi vấn đề danh tính đang cần kiểm.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
function exerciseReplace() {
  const store = keyIndexLab.seeded();
  const check = (test, label) => { if (!test) throw new Error(label); };
  const before = JSON.stringify(store.snapshot());
  const conflict = store.put(keyIndexLab.row("DOM-01", { id: 2 }));
  check(conflict.reason === "DUPLICATE_CODE", "Lỗi unique");
  check(JSON.stringify(store.snapshot()) === before, "Giữ record/index cũ");
  const changed = store.put(keyIndexLab.row("CSS-04", { id: 2,
    meta: { track: "perf" }, rank: 4, tags: ["perf"] }));
  check(changed.ok && changed.id === 2, "Giữ danh tính");
  check(store.snapshot().rows.length === 3, "Không thêm hàng");
  check(store.query("by_code", "FORM-02").rows.length === 0, "Bỏ mã cũ");
  check(store.query("by_code", "CSS-04").rows[0].id === 2, "Mã mới");
  const web = store.query("by_track", "web").rows.map(value => value.id);
  const perf = store.query("by_track", "perf").rows.map(value => value.id);
  check(JSON.stringify(web) === "[1]", "Bỏ nhóm cũ");
  check(JSON.stringify(perf) === "[2,3]", "Nhóm mới");
  check(store.query("by_tag", "forms").rows.length === 0, "Bỏ nhãn cũ");
  check(store.query("by_track_rank", ["perf", 4]).rows[0].id === 2, "Tuple mới");
  return { ok: true, state: store.snapshot() };
}
console.assert(exerciseReplace().ok);
```

Có thể đồng thời kiểm nhãn `perf` trả id 2 để tăng độ rõ. Quan trọng là không nhầm thất bại unique với mất hàng. Candidate bị lỗi không được trở thành trạng thái đang dùng. Sau lệnh hợp lệ, record và các đường đọc cùng phản ánh một giá trị mới.

</details>

### Bài 4. Khi số entry không bằng số record

Tạo world mới, thêm hàng không có `tags`, rồi thêm hàng có nhãn `ui` lặp hai lần. So sánh số record, danh sách id khi hỏi `ui`, và kết quả hỏi cặp `["web", 1]`.

Giải thích vì sao cùng một record có thể tham gia nhiều câu hỏi nhãn, nhưng một query nhãn không được nhân đôi nó do nhãn lặp. Nêu vì sao không được lấy tổng entry nhãn làm số record.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
function exerciseEntries() {
  const store = keyIndexLab.seeded();
  const check = (test, label) => { if (!test) throw new Error(label); };
  const absent = keyIndexLab.row("NOTE-04"); delete absent.tags;
  check(store.add(absent).id === 4, "Hàng không nhãn");
  check(store.add(keyIndexLab.row("STYLE-05", { tags: ["ui", "ui", "dom"] })).id === 5,
    "Hàng nhãn lặp");
  const ui = store.query("by_tag", "ui").rows.map(value => value.id);
  const pair = store.query("by_track_rank", ["web", 1]).rows.map(value => value.id);
  check(store.snapshot().rows.length === 5, "Tổng record");
  check(JSON.stringify(ui) === "[1,2,5]", "Không có 4, không lặp 5");
  check(JSON.stringify(pair) === "[1]", "Tuple là một câu hỏi khác");
  check(store.query("by_code", "NOTE-04").rows[0].id === 4, "Hàng 4 vẫn tồn tại");
  return { ok: true, ui, pair };
}
console.assert(exerciseEntries().ok);
```

Hàng 4 không tham gia đường nhãn vì không có danh sách nhãn. Hàng 5 tham gia `ui` và `dom`, nhưng mỗi đường chỉ trỏ tới nó một lần trong mô hình. Tổng entry nhãn vừa có thể thiếu record không nhãn, vừa có thể nhiều hơn số record vì mỗi record có nhiều nhãn. Hai phép đếm đó đo hai tập khác nhau.

</details>

### Bài 5. View có được thay writer không?

Đọc snapshot của world seed, sửa tiêu đề, nhóm, nhãn và một mảng id trong phần indexes của snapshot. Sau đó query lại world và xác nhận dữ liệu thật của mô hình chưa đổi. Tiếp tục gọi hàm thay tiêu đề ở mục 6.1 để chứng minh chỉ đường writer được chấp nhận mới đổi trạng thái.

Yêu cầu kiểm cả object lồng và mảng. Một phép sao chép nông duy nhất ở lớp ngoài không đủ cho DTO này.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
function exerciseSnapshot() {
  const store = keyIndexLab.seeded();
  const check = (test, label) => { if (!test) throw new Error(label); };
  const view = store.snapshot();
  view.rows[0].title = "Chỉ sửa view";
  view.rows[0].meta.track = "perf";
  view.rows[0].tags[0] = "perf";
  view.indexes.by_track[0][1].push(20);
  const current = store.query("by_code", "DOM-01").rows[0];
  check(current.title === "Cấu trúc DOM", "Title được tách");
  check(current.meta.track === "web", "Object lồng được tách");
  check(current.tags[0] === "dom", "Mảng được tách");
  check(!store.query("by_track", "web").rows.some(value => value.id === 20), "Index không alias");
  const changed = replaceTitleInLab(store, 1, "Tiêu đề qua writer");
  check(changed.ok, "Lệnh hợp lệ");
  check(store.query("by_code", "DOM-01").rows[0].title === "Tiêu đề qua writer", "Writer mới đổi");
  check(store.snapshot().rows.length === 3, "Giữ số hàng");
  return { ok: true };
}
console.assert(exerciseSnapshot().ok);
```

Bản sao là ranh giới quyền thay đổi trong mô hình: view có thể chỉnh bản trình bày nhưng không sở hữu trạng thái lưu. Điều đó không phải cơ chế bảo mật giữa các script cùng trang, cũng không phải một hệ thống đồng thời. Đừng dùng clone như lời thay thế cho thiết kế transaction hay phân quyền của ứng dụng thật.

</details>

## Câu hỏi tự kiểm tra

1. Trong plan `keyPath: "id"`, chữ `id` và số 7 ở một record có vai trò khác nhau thế nào?
2. Sau khi bỏ một record, vì sao không nên dùng `rows.length + 1` để bắt chước generator?
3. Unique index trên code đã đủ để khẳng định mọi record có code hợp lệ chưa?
4. Khóa ghép `["web", 1]` khác danh sách nhãn `["dom", "ui"]` trong hai index của lab ở điểm nào?
5. Put nhận DTO không có id có tự tìm record theo code trong mô hình không, và điều gì xảy ra nếu code đã thuộc record khác?
6. Spy xác nhận đúng lời gọi createIndex có chứng minh database native đã tạo index và transaction đã hoàn tất không?

<details>
<summary>Mở đáp án và giải thích</summary>

1. `"id"` là đường lấy khóa từ giá trị, còn 7 là giá trị khóa chính của một record. Tên index lại là lựa chọn đường truy vấn khác, không phải một trong hai thứ đó.
2. Số lượng chỉ đo các hàng còn lại. Bộ cấp giữ lịch sử mốc đã chấp nhận trong mô hình, không đánh lại số sau khi bỏ hàng; khóa tường minh cao cũng có thể làm mốc tiến xa hơn số lượng.
3. Chưa. Tính duy nhất khác tính bắt buộc và khác schema nghiệp vụ. Core phải kiểm DTO trước; một index có thể không có entry cho record thiếu giá trị phù hợp trong nền tảng thật.
4. Cặp nhóm–hạng được so như một tuple có thứ tự; nhãn được trải thành đường đến cùng record cho từng nhãn. Hai lựa chọn phục vụ hai kiểu câu hỏi, không thay thế nhau.
5. Không. Core đề nghị cấp một danh tính mới, sau đó vẫn kiểm mã unique. Nếu mã đã có, toàn bộ candidate bị từ chối và generator không thay đổi; không có upsert ngầm theo code.
6. Không. Spy chỉ kiểm tham số và thứ tự lời gọi của hàm khai báo. Trạng thái upgrade, thực thi storage, request và hoàn tất transaction là lớp bằng chứng khác chưa được test ở đây.

</details>

## Checklist trước khi xuất bản

- [ ] Có một câu giải thích vì sao khóa chính ổn định khi sửa nội dung hoặc sắp xếp UI.
- [ ] Tách primary key, keyPath, tên index và index key trong tài liệu thiết kế.
- [ ] Ghi rõ chọn khóa in-line hay out-of-line và ai có trách nhiệm cung cấp khóa.
- [ ] Không kết hợp generator với keyPath ghép hoặc chuỗi rỗng trong kế hoạch.
- [ ] Không dùng số hàng, khóa lớn nhất hay vị trí view làm generator thay thế.
- [ ] Phân biệt DTO yêu cầu tạo mới với DTO thay thế có danh tính đã chọn.
- [ ] Mỗi index có ít nhất một câu hỏi truy vấn cần nó, không thêm theo mọi field.
- [ ] Validator kiểm field bắt buộc; unique không bị giao thêm vai trò schema validation.
- [ ] Chạy `failedHigh`: lệnh hợp lệ sau nhận 4; chạy `replace`: id 2 giữ nguyên, nhóm web mất id 2 và perf có id 2.
- [ ] Chạy `compound`, `tags` và `sparse`: tuple đủ cặp mới hợp lệ, nhãn lặp không nhân đôi một record và record không nhãn vẫn ở store.
- [ ] Mọi kết luận từ Node/shim được ghi là bằng chứng mô hình, không là native IDB.
- [ ] Có kế hoạch kiểm riêng transaction, trình duyệt, khả năng truy cập và bảo toàn dữ liệu trước khi dùng adapter thật.

## Tổng kết

Một bản thiết kế dễ kiểm chứng tách danh tính khỏi nội dung hiển thị và khỏi đường tìm kiếm. Với catalog nhỏ, khóa số nội bộ giữ ổn định; mã nghiệp vụ có đường unique; nhóm, cặp nhóm–hạng và nhãn là các câu hỏi khác nhau. Generator chỉ cấp định danh trong phạm vi đã chọn, không giữ vai trò đếm hàng hay chứng minh thành công cuối của lưu trữ.

Phần khó không nằm ở nhớ bốn tùy chọn schema, mà ở kiểm các đường biên: thiếu id khi thay thế, mã trùng, entry cũ còn sót, snapshot alias và khoảng trống khóa. Fixture nhỏ làm các mâu thuẫn đó nhìn thấy được. Khi cần IndexedDB native, mang theo bất biến và bộ ca, không mang theo giả định rằng một Map đồng bộ là database thu nhỏ có cùng mọi bảo đảm.

## Tài liệu tham khảo

Các nguồn sơ cấp được đối chiếu khi soạn ngày 17-12-2026. IndexedDB 3.0 ở bản Editor’s Draft; cần đọc trạng thái tài liệu khi áp dụng. Fixture, giới hạn 8 record/20 id, các mã lỗi có hậu tố lab và cách dựng lại Map là thiết kế giảng dạy của bài.

1. [W3C IndexedDB: object store và khóa](https://w3c.github.io/IndexedDB/#object-store-construct), định danh record và nơi lấy khóa.
2. [W3C IndexedDB: key path](https://w3c.github.io/IndexedDB/#key-path-construct), các dạng đường khóa.
3. [W3C IndexedDB: key generators](https://w3c.github.io/IndexedDB/#key-generator-concept), cấp khóa và hoàn lại khi thao tác/giao dịch hoàn tác.
4. [W3C IndexedDB: index](https://w3c.github.io/IndexedDB/#index-construct), đường từ index key tới primary key.
5. [W3C IndexedDB: createIndex](https://w3c.github.io/IndexedDB/#dom-idbobjectstore-createindex), unique, multiEntry và điều kiện schema.
6. [W3C IndexedDB: add or put](https://w3c.github.io/IndexedDB/#add-or-put), phân biệt cung cấp khóa và kết quả request.
7. [WHATWG HTML: StructuredSerializeForStorage](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage), cơ chế dữ liệu có cấu trúc được dùng cho lưu trữ.
