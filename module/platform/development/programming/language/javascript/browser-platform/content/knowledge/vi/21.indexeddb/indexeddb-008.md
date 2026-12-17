# Lưu Blob và dữ liệu có cấu trúc bằng structured clone

> **Trọng tâm bài học:** Giữ đúng kiểu và đúng thời điểm của một bản ghi có dữ liệu nhị phân, thay vì biến mọi thứ thành chuỗi JSON. **Nguyên tắc cốt lõi:** Dữ liệu được phép lưu phải có hợp đồng riêng; một bản sao tạo được, một yêu cầu được nhận và một lần lưu hoàn tất là ba bằng chứng khác nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt JSON, structured clone và serialization dành cho lưu trữ, không xem ba cơ chế là tên khác nhau của cùng một hàm.
2. Dự đoán điều gì được giữ với Blob, Date, Map, Set, typed array, graph có alias hoặc chu trình; nhận ra điều không nên gửi đi như method hay đối tượng giao diện.
3. Dựng DTO nhỏ, có phiên bản và giới hạn byte rõ ràng, tách dữ liệu khỏi hành vi của ứng dụng.
4. Chứng minh snapshot không đổi khi draft hoặc bản sao vừa đọc bị sửa.
5. Xử lý lỗi schema, DataCloneError, lỗi xem trước và phiên bản chưa hỗ trợ mà không xóa bản cũ hoặc báo lưu thành công giả.
6. Thiết kế kiểm thử thuần RAM có phạm vi hữu hạn, diễn giải trung thực điều nó chưa chứng minh về IndexedDB native.

## 1. Một ghi chú có phần đính kèm, không phải một object để “ném vào kho”

Giả sử giao diện học tập có một thẻ minh họa gồm tiêu đề, nhãn chủ đề, thời điểm chỉnh sửa và vài byte text tổng hợp. Người học đang sửa draft A; khi bấm chuẩn bị lưu, ứng dụng cần giữ đúng A. Họ có thể gõ thành B trong khi thao tác trước chưa hoàn tất. Nếu UI sau đó ghi “B đã lưu” chỉ vì một Promise của A thành công, dữ liệu và lời hứa đã lệch nhau.

Cùng bài toán đó còn có một ranh giới kiểu. Tiêu đề là chuỗi nhưng phần đính kèm là Blob. Thời điểm có thể biểu diễn bằng Date. Mảng đánh dấu là Uint8Array. Một bản state của UI còn có hàm định dạng, listener hoặc đối tượng điều khiển mà ta không muốn lưu, dù nó nằm cạnh dữ liệu.

Bài này chỉ dùng **một slot trong RAM**, một Blob text ba byte và vài cấu trúc tổng hợp nhỏ. Không có file input, không có đường dẫn tệp, không mở database, không truy cập Web Storage và không gọi mạng. Người học được tự chạy từng bước để nhìn quan hệ nhân quả. Các giới hạn 64 byte cho Blob, tám byte cho marks, ba tag và 40 code unit cho title là **hợp đồng của lab**, không phải hạn mức của IndexedDB.

Đầu ra cần quan sát được:

- Sau chuẩn bị, slot đã chốt vẫn mang bản cũ.
- Sau sửa draft rồi chốt, slot chứa snapshot trước sửa, không phải draft hiện tại.
- Sửa object trả về từ đường đọc không âm thầm sửa slot.
- Draft sai hoặc clone thất bại không tạo pending và không thay slot cũ.
- Version chưa hiểu được bảo toàn; đường ghi bị chặn thay vì “sửa hộ”.
- Phần xem trước của một lượt đã bị bỏ không được vẽ lên lượt mới.

Đó là các bất biến sản phẩm của ví dụ. Chúng có ích cả khi sau này thay rack RAM bằng một adapter thật, nhưng kiểm thử của rack không tự trở thành kiểm thử của adapter.

## 2. Ba cơ chế có mục tiêu khác nhau

### 2.1. JSON là hợp đồng văn bản

JSON thuận tiện khi cần trao đổi một mô hình dữ liệu văn bản đã quy định. Vấn đề không phải JSON “yếu”, mà là ứng dụng phải chủ động chọn biểu diễn cho các kiểu ngoài mô hình ấy.

Trong một môi trường không có tùy biến serializer, Date thường đi qua dạng chuỗi do cơ chế toJSON; Map và Set không tự trở thành danh sách mục có nghĩa; Blob không tự trở thành nội dung byte. BigInt và chu trình cũng đòi hỏi cách biểu diễn hoặc xử lý riêng, thay vì một lời gọi stringify bất kỳ. Những điều này không được sửa bằng việc parse lại chuỗi vừa tạo.

Ví dụ nhỏ, không dùng kho:

```js
const before = {
  when: new Date("2026-01-02T00:00:00Z"),
  byTopic: new Map([["dom", 2]]),
  attachment: new Blob(["AB\n"], { type: "text/plain" })
};
const after = JSON.parse(JSON.stringify(before));
console.assert(typeof after.when === "string");
console.assert(Object.keys(after.byTopic).length === 0);
console.assert(Object.keys(after.attachment).length === 0);
```

Đây không phải kết luận rằng mọi chương trình có Map đều phải dùng IndexedDB. Nếu giao thức của bạn quy định Map thành mảng cặp và Blob thành một tài nguyên riêng, JSON vẫn phù hợp. Bài học là **không để chuyển đổi ngầm quyết định mô hình dữ liệu**. So sánh này dựa trên các phép thử nhỏ và quy tắc JSON trong [ECMAScript](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify).

### 2.2. Structured clone là cơ chế biểu diễn một graph dữ liệu

Hãy hình dung root trỏ tới hai thuộc tính cùng tham chiếu một object con. Một bản clone đúng không nhất thiết biến chúng thành hai object con khác nhau: quan hệ alias có thể được giữ **bên trong graph mới**. Đồng thời graph mới không còn trỏ đến object con cũ.

Chu trình cũng không đồng nghĩa dữ liệu không clone được. Graph hợp lệ có thể chứa cạnh quay về root. Nhưng một function đặt ở một thuộc tính được duyệt có thể khiến thao tác clone thất bại. Khả năng clone phụ thuộc giá trị thực tế, không chỉ tên lớp ở root.

Các ví dụ của bài dùng những kiểu quen thuộc như Date, Map, Set, Blob và typed array. Không biến bảng đó thành một whitelist chung cho mọi platform object. Một API có bước serialize riêng; kiểu được thêm ở một môi trường không chứng minh kiểu ấy được hỗ trợ ở mọi môi trường khác. Khung thuật toán và các ranh giới được mô tả trong [HTML: safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html).

### 2.3. Clone để truyền không tự chứng minh có thể lưu

Hàm structuredClone ở global là một API hữu ích để thử snapshot trong RAM. IndexedDB sử dụng hạ tầng serialization **dành cho lưu trữ** và các bước của chính IndexedDB; không gọi hàm global của trang để quyết định mọi kiểu có thể lưu.

Vì vậy:

| Bằng chứng đang có | Kết luận được phép | Điều chưa được kết luận |
| --- | --- | --- |
| structuredClone(dto) trả về | Giá trị ấy clone được trong lần gọi/môi trường đó | IndexedDB native đã nhận hoặc commit nó |
| store.put nhận giá trị và trả request | Yêu cầu đã được tạo theo điều kiện của API | Giao dịch đã complete |
| request có success | Thao tác request đã thành công trong giao dịch | Mọi ghi trong giao dịch đã hoàn tất |
| transaction complete | Giao dịch đã hoàn tất theo API | Bản sao lưu độc lập tồn tại hoặc dữ liệu không bao giờ mất |
| đọc lại Blob đúng trong mock | Hợp đồng clone của mock giữ dữ liệu thử | Hành vi quota, eviction, I/O, browser native đã được đo |

Ví dụ về một khác biệt khái niệm là dữ liệu chỉ hợp lệ trong cùng agent cluster, chẳng hạn shared memory theo điều kiện nền tảng: không được suy từ khả năng clone/truyền trong môi trường phù hợp sang khả năng đưa vào lưu trữ. Lab **không tạo hay sử dụng shared memory**. Nó giữ phạm vi ở plain DTO, Date, Uint8Array có ArrayBuffer riêng và Blob text nhỏ.

Thuật toán [clone a value của IndexedDB](https://w3c.github.io/IndexedDB/#clone-a-value) viện dẫn StructuredSerializeForStorage. Đây là lý do phải tách kiểm thử global clone của Node khỏi kiểm thử database native.

## 3. Chọn dữ liệu trước, rồi mới chọn cách sao chép

### 3.1. DTO là hợp đồng, không phải tên gọi cho toàn bộ state

DTO trong bài có đúng bảy field:

| Field | Hợp đồng của fixture | Lý do tồn tại |
| --- | --- | --- |
| v | Số 1 | Chọn cách đọc và chính sách migration |
| id | Chuỗi cố định lesson-blob | Định danh bản ghi tổng hợp |
| title | Chuỗi trim, dài 1–40 code unit | Nội dung hiển thị nhỏ |
| tags | Mảng tối đa ba enum không trùng | Lọc/hiển thị chủ đề |
| updatedAt | Date có time value hữu hạn | Dữ kiện thời điểm của fixture |
| attachment | Blob text/plain, tối đa 64 byte | Nội dung nhị phân nhỏ |
| marks | Uint8Array tối đa tám byte, buffer riêng | Dữ liệu có cấu trúc nhị phân nhỏ |

Field format trong ca method thuộc UI, không thuộc DTO. Hàm makeDTO dựng object mới từ các field đã chọn; nó không sao chép mọi property rồi xóa vài cái sau. Cách làm này cũng khiến review dễ hơn: muốn lưu thêm dữ liệu phải sửa hợp đồng có chủ ý.

DTO không tự động là JSON. Bạn có thể dùng cùng ý tưởng allowlist với một schema chứa kiểu được serialize bởi nền tảng. Ngược lại, clone thành công không phải validation nghiệp vụ: một chuỗi title rỗng vẫn có thể clone được nhưng bị lab từ chối.

### 3.2. Snapshot phải giữ cả phần mutable

Copy root bằng object spread chưa đủ khi tags hoặc marks vẫn dùng chung. makeDTO tạo mảng mới, Date mới và typed array mới; sau đó rack còn clone DTO để giữ quyền sở hữu riêng. Hai lớp này có nhiệm vụ khác:

1. Projection xác định **cái gì được lưu** và chuẩn hóa giới hạn.
2. Clone xác định **bản dữ liệu nào được giữ riêng** trong adapter RAM.

Không cần clone vô điều kiện ở mọi tầng của một ứng dụng thật. Cần chỉ ra ai sở hữu dữ liệu sau mỗi biên, rồi giữ đúng hợp đồng đó. Clone thừa có thể tăng công việc và bộ nhớ; thiếu clone có thể làm snapshot chỉ tồn tại trên danh nghĩa. Lab cố ý nhỏ để quan sát điều này, không cung cấp phép đo hiệu năng.

### 3.3. Blob là byte bất biến, không phải đường dẫn hay quyền đọc tệp

Blob trong ví dụ được tạo từ một mảng byte do chính hàm fresh tạo ra. Việc nó mang type text/plain không biến nó thành một tệp trên thiết bị. Không có quyền truy cập tên tệp hay nội dung người dùng nào được cấp bởi constructor này.

Blob giữ nội dung bất biến. Nếu cần “sửa phần đính kèm”, ứng dụng tạo Blob mới và thay field của draft; không sửa byte bên trong Blob cũ. Bản được giữ trong snapshot vẫn đại diện dữ liệu cũ. Wrapper object mới hay identity của wrapper không phải thước đo số lần sao chép vật lý bên dưới engine.

[File API](https://w3c.github.io/FileAPI/#blob-section) quy định Blob, thuộc tính size/type và các bước serialization. Lab kiểm kích thước byte thông qua size, không dùng độ dài title hay độ dài chuỗi để đo nhị phân.

### 3.4. Typed array có một bẫy về phạm vi buffer

Một view hai byte có thể nhìn vào một backing ArrayBuffer lớn hơn. Clone một view thường cần bảo toàn quan hệ với buffer theo thuật toán, không có nghĩa chỉ hai byte đang nhìn thấy trở thành toàn bộ graph mới.

Vì hợp đồng marks của bài chỉ cần tối đa tám byte nhìn thấy, makeDTO dùng Uint8Array.from để dựng vùng riêng gọn. Đây là **chuẩn hóa của ứng dụng**, không phải yêu cầu mọi typed array cần bị cắt gọn trước khi lưu. Nếu hai view trong một record cần chia sẻ cùng buffer, một phép chuẩn hóa tùy tiện có thể phá ý nghĩa dữ liệu.


### 3.5. Object dữ liệu không phải instance với toàn bộ hành vi

Một method khai báo trên prototype của class không giống một function nằm trực tiếp trong graph dữ liệu cần duyệt. Một instance đơn giản có thể clone được nhưng không mang theo prototype tùy biến và method của ứng dụng. Kết quả dưới đây vẫn có title, nhưng không còn là LessonCard:

```js
class LessonCard {
  constructor() { this.title = "A"; }
  label() { return this.title.toUpperCase(); }
}
const clonedCard = structuredClone(new LessonCard());
console.assert(clonedCard.title === "A");
console.assert(!(clonedCard instanceof LessonCard));
console.assert(typeof clonedCard.label === "undefined");
```

Đó là lý do không thiết kế đường load bằng giả định record sẽ tự có lại mọi phương thức. Hãy kiểm DTO rồi để code hiện tại của ứng dụng tạo model hoặc hàm thao tác phù hợp. Các thuộc tính như descriptor chỉ đọc, freeze và accessor cũng không nên được dùng làm hợp đồng bền vững của bản ghi sau serialization.

Ngoài ra, **kiểu dùng làm value không tự trở thành kiểu dùng làm key/index key**. Một Blob có thể nằm trong field attachment của value, nhưng tên id riêng vẫn chịu hợp đồng khóa của database. Không chọn khóa chỉ vì thấy giá trị ấy qua structuredClone.

## 4. Sản phẩm mẫu: một slot RAM và các snapshot có thể đối chiếu

### 4.1. Cách chạy

Sao chép toàn bộ khối HTML sau vào một tài liệu thử riêng rồi mở trong môi trường có structuredClone và Blob. Không dán vào trang tài khoản hoặc trang chứa dữ liệu thật. Demo không cần thư viện ngoài hay server, cũng không thử phát hiện browser đang dùng chế độ nào.

Chọn ca đầu tiên và làm đúng trình tự:

1. Bấm Đọc RAM: title là Bản cũ.
2. Bấm Chuẩn bị snapshot: code STAGED, savedTitle vẫn là Bản cũ.
3. Bấm Sửa draft: draftTitle thành Nháp B, pending vẫn còn.
4. Bấm Chốt RAM rồi Đọc RAM: savedTitle và lastReadTitle là Nháp A; text là AB cộng newline.
5. Bấm Sửa bản vừa đọc: lastReadTitle đổi, savedTitle không đổi.
6. Bấm Đọc RAM lần nữa: title lại là Nháp A.

Một lần bấm Đặt lại ca RAM tạo thế giới mô phỏng mới. Nó không phải lệnh xóa dữ liệu website, vì chưa có website storage nào được mở.

### 4.2. Luồng dữ liệu cần giữ

```mermaid
flowchart TD
  A["Draft của UI"] --> B["Chiếu field và kiểm hợp đồng"]
  B --> C{"DTO hợp lệ?"}
  C -->|Không| D["INVALID_DRAFT, giữ slot cũ"]
  C -->|Có| E["Clone DTO trong adapter RAM"]
  E --> F{"Clone thành công?"}
  F -->|Không| G["Không tạo pending"]
  F -->|Có| H["Pending sở hữu snapshot riêng"]
  H --> I{"Quyết định lab"}
  I -->|Bỏ| J["Bỏ pending, giữ bản cũ"]
  I -->|Chốt| K["Slot RAM nhận pending"]
  K --> L["Đọc tạo bản sao mới"]
  L --> M{"Schema đã hiểu?"}
  M -->|Không| N["Báo lỗi hoặc version lạ, không sửa"]
  M -->|Có| O["Đọc Blob để xem trước"]
  O --> P{"Lượt vẫn còn hiệu lực?"}
  P -->|Không| Q["Bỏ kết quả UI cũ"]
  P -->|Có| R["Vẽ mô tả bản sao"]
```

Sơ đồ mô tả hợp đồng lab. Hai nhánh Chốt/Bỏ không mô phỏng đầy đủ các task, event và durability của IDBTransaction. Chúng chỉ tạo một khoảng quan sát hữu hạn giữa snapshot và quyết định chốt.

### 4.3. HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blob và snapshot: lab RAM</title>
<style>
  body { font: 1rem/1.55 system-ui; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
  fieldset { border: 1px solid #64748b; padding: 1rem; }
  button, select { font: inherit; margin: .25rem; padding: .45rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #854d0e; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #f1f5f9; color: #172033; }
  .scope { padding: .8rem; border-left: .35rem solid #0f766e; }
</style>
</head>
<body>
<h1>Blob và structured clone: chỉ mô phỏng trong RAM</h1>
<p class="scope">Không IndexedDB, không đọc tệp, không mạng. Dữ liệu biến mất khi đóng trang.
  Hai nút Chốt/Bỏ là lịch của lab, không phải API transaction của trình duyệt.</p>
<fieldset id="controls">
<legend>Thí nghiệm với một slot tổng hợp</legend>
<label for="scenario">Ca dữ liệu</label>
<select id="scenario">
  <option value="normal">Bản cũ và draft hợp lệ</option>
  <option value="empty">Slot rỗng</option>
  <option value="method">Draft có method chỉ dành cho UI</option>
  <option value="bad-title">Title rỗng</option>
  <option value="bad-mime">MIME ngoài hợp đồng</option>
  <option value="too-large">Blob 65 byte</option>
  <option value="clone-fail">Clone write báo DataCloneError mô phỏng</option>
  <option value="unknown">Bản đã có mang version 2</option>
</select>
<div>
  <button id="reset" type="button">Đặt lại ca RAM</button>
  <button id="stage" type="button">Chuẩn bị snapshot</button>
  <button id="mutate" type="button">Sửa draft</button>
  <button id="accept" type="button">Chốt RAM</button>
  <button id="reject" type="button">Bỏ ứng viên</button>
  <button id="read" type="button">Đọc RAM</button>
  <button id="edit-read" type="button">Sửa bản vừa đọc</button>
</div>
<div>
  <button id="probe" type="button">Thử graph và kiểu</button>
  <button id="transfer" type="button">Copy so với transfer: 3 byte mới</button>
</div>
</fieldset>
<p id="notice" role="status" aria-live="polite"></p>
<h2>Trạng thái có thể kiểm chứng</h2>
<pre id="state" aria-label="Snapshot trạng thái lab"></pre>
<h2>Thí nghiệm riêng, không ghi vào slot</h2>
<pre id="experiment">Chưa chạy thí nghiệm.</pre>
<script>
(() => {
  "use strict";
  const fields = ["v", "id", "title", "tags", "updatedAt", "attachment", "marks"];
  const allowedTags = ["dom", "web", "db"];
  function supported() {
    return typeof globalThis.structuredClone === "function" &&
      typeof globalThis.Blob === "function" &&
      typeof globalThis.Uint8Array === "function";
  }
  function ownData(object, name) {
    const descriptor = Object.getOwnPropertyDescriptor(object, name);
    if (!descriptor || !Object.hasOwn(descriptor, "value")) {
      throw new TypeError("Trường phải là own data property: " + name);
    }
    return descriptor.value;
  }
  function plain(object) {
    return object !== null && typeof object === "object" &&
      (Object.getPrototypeOf(object) === Object.prototype ||
       Object.getPrototypeOf(object) === null);
  }
  function makeDTO(source) {
    if (!plain(source)) throw new TypeError("Draft phải là plain object");
    const id = ownData(source, "id");
    const title = ownData(source, "title");
    const tags = ownData(source, "tags");
    const updatedAt = ownData(source, "updatedAt");
    const attachment = ownData(source, "attachment");
    const marks = ownData(source, "marks");
    if (id !== "lesson-blob") throw new TypeError("id ngoài fixture");
    if (typeof title !== "string" || !title.trim() ||
        title.trim().length > 40) throw new TypeError("title không hợp lệ");
    if (!Array.isArray(tags) || tags.length > 3 ||
        Array.from(tags).some(tag => !allowedTags.includes(tag)) ||
        new Set(tags).size !== tags.length) {
      throw new TypeError("tags không hợp lệ");
    }
    if (!(updatedAt instanceof Date) ||
        !Number.isFinite(updatedAt.getTime())) {
      throw new TypeError("updatedAt không hợp lệ");
    }
    if (!(attachment instanceof Blob) || attachment.size > 64 ||
        attachment.type !== "text/plain") {
      throw new TypeError("attachment không hợp lệ");
    }
    if (!(marks instanceof Uint8Array) ||
        !(marks.buffer instanceof ArrayBuffer) || marks.byteLength > 8) {
      throw new TypeError("marks không hợp lệ");
    }
    return {
      v: 1, id, title: title.trim(), tags: [...tags],
      updatedAt: new Date(updatedAt.getTime()),
      attachment,
      marks: Uint8Array.from(marks)
    };
  }
  function inspectDTO(value) {
    if (!plain(value)) return "INVALID_RECORD";
    const version = Object.getOwnPropertyDescriptor(value, "v");
    if (!version || !Object.hasOwn(version, "value")) return "INVALID_RECORD";
    if (version.value !== 1) return "UNSUPPORTED_VERSION";
    const names = Reflect.ownKeys(value);
    if (names.length !== fields.length ||
        names.some(name => !fields.includes(name))) return "INVALID_RECORD";
    try {
      const canonical = makeDTO(value);
      if (canonical.title !== value.title) return "INVALID_RECORD";
      return "VALID";
    } catch {
      return "INVALID_RECORD";
    }
  }
  function fresh(title = "Nháp A") {
    const bytes = new Uint8Array([65, 66, 10]);
    return {
      id: "lesson-blob", title, tags: ["dom"],
      updatedAt: new Date("2026-01-02T00:00:00.000Z"),
      attachment: new Blob([bytes], { type: "text/plain" }),
      marks: new Uint8Array([1, 2, 3])
    };
  }
  function createRack({ clone = value => structuredClone(value), seed = null } = {}) {
    // Đây là rack RAM có đúng một slot, không phải IDBObjectStore.
    let saved = seed === null ? null : structuredClone(seed);
    let pending = null;
    function info() {
      return {
        savedPresent: saved !== null,
        savedTitle: saved && typeof saved.title === "string" ? saved.title : null,
        pendingPresent: pending !== null
      };
    }
    function stage(source) {
      if (pending !== null) return { code: "BUSY" };
      if (saved !== null && inspectDTO(saved) !== "VALID") {
        return { code: "PROTECTED_RECORD" };
      }
      let dto;
      try { dto = makeDTO(source); }
      catch { return { code: "INVALID_DRAFT" }; }
      try {
        const copy = clone(dto, "write");
        if (inspectDTO(copy) !== "VALID") return { code: "INVALID_CLONE" };
        pending = copy;
        return { code: "STAGED" };
      } catch (error) {
        return { code: error && error.name === "DataCloneError" ?
          "CLONE_FAILED" : "CLONE_UNEXPECTED" };
      }
    }
    function finish(accept) {
      if (pending === null) return { code: "NO_PENDING" };
      if (accept !== true) {
        pending = null;
        return { code: "REJECTED_RAM" };
      }
      saved = pending;
      pending = null;
      return { code: "COMMITTED_RAM" };
    }
    function read() {
      if (saved === null) return { code: "MISSING" };
      let value;
      try { value = clone(saved, "read"); }
      catch { return { code: "READ_CLONE_FAILED" }; }
      const code = inspectDTO(value);
      return code === "VALID" ? { code: "LOADED_RAM", value } : { code };
    }
    return Object.freeze({ info, stage, finish, read });
  }
  function setup(name) {
    const source = fresh();
    const old = makeDTO(fresh("Bản cũ"));
    let seed = old;
    let clone = value => structuredClone(value);
    switch (name) {
      case "normal": break;
      case "empty": seed = null; break;
      case "method": source.format = () => "chỉ dành cho UI"; break;
      case "bad-title": source.title = ""; break;
      case "bad-mime": source.attachment = new Blob(["AB"], { type: "text/html" }); break;
      case "too-large": source.attachment = new Blob(["x".repeat(65)], { type: "text/plain" }); break;
      case "clone-fail":
        clone = (value, purpose) => {
          if (purpose === "write") throw new DOMException("Lỗi fixture", "DataCloneError");
          return structuredClone(value);
        };
        break;
      case "unknown": seed = { ...old, v: 2 }; break;
      default: throw new TypeError("Ca không tồn tại");
    }
    return { source, rack: createRack({ clone, seed }) };
  }
  async function describe(value) {
    const text = await value.attachment.text();
    return {
      title: value.title, tags: value.tags.join(","),
      iso: value.updatedAt.toISOString(), bytes: value.attachment.size,
      mime: value.attachment.type, text,
      marks: Array.from(value.marks).join(",")
    };
  }
  function createController({ source, rack }, emit, preview = describe) {
    let alive = true, generation = 0, lastRead = null;
    let code = "READY", details = null;
    function view() {
      return {
        code, draftTitle: source.title, ...rack.info(),
        lastReadTitle: lastRead ? lastRead.title : null,
        details: details ? { ...details } : null
      };
    }
    function publish(next) {
      code = next;
      if (alive) emit(view());
      return view();
    }
    function invalidate() { generation++; details = null; lastRead = null; }
    function stage() {
      if (!alive) return view();
      invalidate();
      return publish(rack.stage(source).code);
    }
    function mutate() {
      if (!alive) return view();
      invalidate();
      source.title = source.title === "Nháp B" ? "Nháp A" : "Nháp B";
      source.tags[0] = "db";
      source.marks[0] = 9;
      source.attachment = new Blob(["CD\n"], { type: "text/plain" });
      return publish("DRAFT_CHANGED");
    }
    function finish(accept) {
      if (!alive) return view();
      invalidate();
      return publish(rack.finish(accept).code);
    }
    async function read() {
      if (!alive) return view();
      const token = ++generation;
      details = null; lastRead = null;
      const result = rack.read();
      if (result.code !== "LOADED_RAM") return publish(result.code);
      lastRead = result.value;
      publish("PREVIEW_PENDING");
      try {
        const next = await preview(result.value);
        if (!alive || token !== generation) return view();
        details = next;
        return publish("LOADED_RAM");
      } catch {
        if (!alive || token !== generation) return view();
        return publish("PREVIEW_FAILED");
      }
    }
    function editRead() {
      if (!alive || !lastRead) return view();
      generation++; details = null;
      lastRead.title = "Chỉ sửa bản đọc";
      lastRead.tags[0] = "web";
      lastRead.marks[0] = 8;
      return publish("READ_COPY_CHANGED");
    }
    function dispose() { alive = false; invalidate(); }
    publish("READY");
    return Object.freeze({ stage, mutate, finish, read, editRead, view, dispose });
  }
  function probe() {
    const shared = { n: 1 };
    const graph = { left: shared, right: shared };
    graph.self = graph;
    const copy = structuredClone(graph);
    const special = structuredClone({
      at: new Date("2026-01-02T00:00:00Z"),
      map: new Map([["topic", "dom"]]), set: new Set(["a"]), big: 7n
    });
    let functionError = "";
    try { structuredClone({ handler() {} }); }
    catch (error) { functionError = error.name; }
    return {
      newRoot: copy !== graph,
      aliasKept: copy.left === copy.right,
      cycleKept: copy.self === copy,
      noOldReference: copy.left !== shared,
      dateKept: special.at instanceof Date,
      mapValue: special.map.get("topic"),
      setValue: special.set.has("a"),
      bigType: typeof special.big,
      functionError
    };
  }
  function transferProbe() {
    // Chỉ buffer ba byte vừa tạo trong hàm này mới bị detach.
    const original = new Uint8Array([3, 4, 5]);
    const copy = structuredClone(original);
    const before = original.byteLength;
    const moved = structuredClone(original, { transfer: [original.buffer] });
    return {
      before, originalAfter: original.byteLength,
      copiedFirst: copy[0], movedFirst: moved[0],
      copiedLength: copy.byteLength, movedLength: moved.byteLength
    };
  }
  globalThis.blobCloneLesson = Object.freeze({
    supported, makeDTO, inspectDTO, fresh, createRack, setup,
    describe, createController, probe, transferProbe
  });
})();
</script>
<script>
(() => {
  "use strict";
  function mountBlobLesson(doc) {
    const $ = id => doc.getElementById(id);
    const output = $("state"), note = $("notice"), lab = $("controls");
    const L = globalThis.blobCloneLesson;
    if (!L || !L.supported()) {
      lab.disabled = true;
      note.textContent = "Thiếu structuredClone hoặc Blob. Không khởi tạo fixture.";
      return () => {};
    }
    let controller = null;
    const messages = {
      READY: "Sẵn sàng. Chưa có thao tác mới.",
      STAGED: "Đã giữ snapshot trong RAM, chưa chốt.",
      BUSY: "Đang có snapshot chờ quyết định.",
      INVALID_DRAFT: "Draft ngoài hợp đồng, bản cũ giữ nguyên.",
      INVALID_CLONE: "Cổng clone trả dữ liệu ngoài hợp đồng.",
      CLONE_FAILED: "Không tạo được snapshot: DataCloneError mô phỏng.",
      CLONE_UNEXPECTED: "Clone gặp lỗi khác, không có snapshot mới.",
      PROTECTED_RECORD: "Bản ghi chưa đọc hiểu được, chặn ghi đè.",
      COMMITTED_RAM: "Đã chốt slot RAM. Không phải bằng chứng lưu đĩa.",
      REJECTED_RAM: "Bỏ ứng viên, giữ bản cũ.",
      NO_PENDING: "Không có snapshot để chốt.",
      MISSING: "Slot RAM chưa có dữ liệu.",
      READ_CLONE_FAILED: "Không tạo được bản sao để đọc.",
      UNSUPPORTED_VERSION: "Chưa hỗ trợ phiên bản, không tự sửa.",
      INVALID_RECORD: "Bản ghi ngoài schema, không tự sửa.",
      DRAFT_CHANGED: "Đã đổi draft, snapshot đã stage không đổi.",
      PREVIEW_PENDING: "Đang đọc Blob tổng hợp của bản sao.",
      LOADED_RAM: "Đã đọc bản sao từ slot RAM.",
      PREVIEW_FAILED: "Có bản sao nhưng chưa đọc được phần xem trước.",
      READ_COPY_CHANGED: "Chỉ bản sao đang xem bị sửa."
    };
    function render(view) {
      output.textContent = JSON.stringify(view, null, 2);
      note.textContent = messages[view.code] || view.code;
      $("stage").disabled = view.pendingPresent;
      $("accept").disabled = !view.pendingPresent;
      $("reject").disabled = !view.pendingPresent;
      $("edit-read").disabled = view.lastReadTitle === null;
    }
    function reset() {
      if (controller) controller.dispose();
      controller = L.createController(L.setup($("scenario").value), render);
    }
    const listeners = [];
    function on(id, type, handler) {
      const element = $(id);
      element.addEventListener(type, handler);
      listeners.push(() => element.removeEventListener(type, handler));
    }
    on("scenario", "change", reset);
    on("reset", "click", reset);
    on("stage", "click", () => controller.stage());
    on("mutate", "click", () => controller.mutate());
    on("accept", "click", () => controller.finish(true));
    on("reject", "click", () => controller.finish(false));
    on("read", "click", () => { void controller.read(); });
    on("edit-read", "click", () => controller.editRead());
    for (const [id, task] of [["probe", L.probe], ["transfer", L.transferProbe]]) {
      on(id, "click", () => {
        try { $("experiment").textContent = JSON.stringify(task(), null, 2); }
        catch (error) { $("experiment").textContent = "Thí nghiệm lỗi: " + error.name; }
      });
    }
    reset();
    return () => {
      controller.dispose();
      for (const remove of listeners) remove();
    };
  }
  globalThis.mountBlobLesson = mountBlobLesson;
  if (typeof document !== "undefined") mountBlobLesson(document);
})();
</script>
</body>
</html>
```

### 4.4. Ba quyết định thiết kế của case

**Quyết định 1: DTO được dựng trước khi rack nhận quyền sở hữu.** makeDTO không tự đọc một biến UI toàn cục; nó nhận source được truyền rõ. Mỗi field được chọn có lý do tồn tại và được kiểm tra theo giới hạn của lab. Method chỉ dành cho hiển thị có thể tồn tại trên draft mà không bị kéo vào DTO. Đổi lại, mở rộng schema đòi hỏi chỉnh code có chủ ý, không thể chỉ thêm field vào state rồi mong kho hiểu.

**Quyết định 2: pending và saved là hai slot logic khác nhau.** stage trả STAGED nhưng info vẫn chỉ ra savedTitle của bản cũ. Sự khác nhau ấy giúp bắt lỗi UI chốt quá sớm. finish(false) bỏ ứng viên; finish(true) chuyển quyền sở hữu ứng viên sang slot đã chốt. Đây là lịch RAM có thể điều khiển, không phải cách viết một transaction native. Đổi sang IndexedDB cần xác định lại mốc complete và abort của giao dịch.

**Quyết định 3: mỗi đường đọc nhận bản sao và mỗi preview có thế hệ riêng.** read không đưa reference nội bộ ra ngoài. Controller còn dùng token để quyết định một kết quả Blob.text đến sau có được công bố hay không. Một bản sao hợp lệ không làm mất nhu cầu quản lý vòng đời UI. Khi đổi ca, dispose gỡ quyền render của controller cũ, dù một phép đọc Blob đã bắt đầu vẫn có thể hoàn tất.

Đầu-cuối của case là: draft được chọn → DTO → snapshot → quyết định RAM → bản sao đọc → mô tả byte → UI. Có thể kiểm đúng từng biên mà không cần một request mạng hay file thật.

## 5. Đọc core theo quyền sở hữu

### 5.1. Vì sao không clone toàn bộ component?

Một component thường giữ nhiều thứ phục vụ vận hành: callback, controller, Promise đang chạy, tham chiếu DOM hoặc cache tạm. Chúng không cùng vòng đời với một bản ghi. Nếu clone toàn bộ component thất bại, thêm try/catch chỉ làm lỗi ít ồn hơn, không sửa sai mô hình.

Ca method cho phép source có hàm format. Projection không gọi format và không đưa nó sang DTO. Khi người học bấm thí nghiệm graph, hàm probe lại **chủ ý** đặt function trong một object cần clone để quan sát DataCloneError. Hai tình huống không mâu thuẫn:

- Một object nguồn có method không có nghĩa projection dữ liệu từ nó phải thất bại.
- Một function thật sự nằm trong graph được serialize là câu hỏi khác.
- Clone không phải cơ chế serialize hành vi để chạy lại ở lần mở sau.

Không lưu source code của function thành chuỗi để “sửa” ca này. Dữ liệu nên mô tả lựa chọn, còn code của phiên bản ứng dụng quyết định hành vi tương ứng. Ví dụ một enum compact phù hợp hơn một chuỗi chương trình cần thực thi.

### 5.2. Descriptor trong bài làm gì và không làm gì?

ownData kiểm rằng field trực tiếp là data property, không phải getter/setter. Như vậy một getter vô tình được đặt ở title sẽ bị hợp đồng draft của lab từ chối trước khi đọc nó như dữ liệu. Điều này hỗ trợ tính dễ kiểm thử của fixture.

Đừng diễn giải nó thành bộ lọc an toàn cho mọi object không tin cậy. Một Proxy có thể có trap khi kiểm descriptor; các phần tử mảng cũng có thể có accessor; các realm khác có prototype khác. Lab chỉ nhận dữ liệu tổng hợp do chính code tạo, không chạy validator lên object từ một plugin hay nguồn ngoài. Với dữ liệu từ bên ngoài, hãy bắt đầu từ một định dạng và parser có hợp đồng rõ, rồi kiểm schema ở ranh giới phù hợp.

Serialization nói chung có thể quan sát thuộc tính theo các bước quy định, nên có thể kích hoạt hành vi của object. Một ứng dụng dễ lý giải không dựa vào side effect của getter trong lúc lưu. IndexedDB thậm chí có bước quản lý trạng thái transaction quanh việc clone; bài không dùng getter để điều khiển giao dịch.

### 5.3. Clone root mới không có nghĩa mọi tham chiếu đều khác nhau theo cách bạn muốn

probe tạo left và right cùng trỏ tới một object. Ở bản sao, left và right vẫn trỏ tới cùng một object **mới**. Nếu thay copy.left.n, copy.right.n cũng thay. Điều đó bảo toàn quan hệ của graph, không phải lỗi rò rỉ về graph gốc.

Tương tự, chu trình copy.self trỏ về copy là dữ kiện có nghĩa. Nó làm các công cụ dựa trên JSON phải xử lý riêng khi muốn xuất log. UI không stringify graph thô của probe; nó stringify một object chỉ gồm boolean, chuỗi và số. Vì thế nút thí nghiệm không bị lỗi chỉ vì đã chứng minh graph có cycle.

Một tiêu chí kiểm thử tốt ghi đúng quan hệ:

```js
const shared = { label: "A" };
const original = { first: shared, second: shared };
const cloned = structuredClone(original);
console.assert(cloned !== original);
console.assert(cloned.first === cloned.second);
console.assert(cloned.first !== original.first);
cloned.first.label = "B";
console.assert(original.first.label === "A");
```

Kiểm cả ba điều, thay vì chỉ kiểm cloned !== original. Một root mới vẫn có thể che một phép copy nông nếu adapter do ứng dụng viết sai.

### 5.4. Lỗi clone và lỗi nghiệp vụ cần thông điệp khác

Một Blob text/html bị lab từ chối là **INVALID_DRAFT**. Nó không chứng minh Blob ấy không serialize được. Ngược lại, ca clone-fail tạo một DOMException DataCloneError cố định tại cổng clone để thử đường thất bại, dù DTO bình thường hoàn toàn nhỏ và hợp lệ.

Hai lớp kiểm soát ấy giúp xác định nơi sửa:

| Mã trong lab | Nơi thất bại | Phản ứng phù hợp |
| --- | --- | --- |
| INVALID_DRAFT | Projection hoặc validation đầu vào | Giữ draft cho sửa; không gọi đó là quota hay lỗi I/O |
| CLONE_FAILED | Cổng clone write | Không tạo pending; giữ slot cũ; xem kiểu/graph và phạm vi API |
| CLONE_UNEXPECTED | Cổng clone ném lỗi khác | Giữ bản cũ, báo lỗi chung đúng mức; không gắn nhãn DataCloneError bừa |
| INVALID_CLONE | Adapter trả dữ liệu sai hợp đồng | Xem adapter/fixture; không chấp nhận chỉ vì không ném |
| PROTECTED_RECORD | Slot hiện tại chưa đọc hiểu được | Chặn ghi đè trong lab; không reset để che lỗi |
| READ_CLONE_FAILED | Không tạo được bản đọc | Không nói slot không tồn tại; không xóa slot |
| PREVIEW_FAILED | Đọc Blob để mô tả thất bại | Giữ bản ghi; phân biệt dữ liệu có sẵn và preview chưa có |
| REJECTED_RAM | Người học bỏ ứng viên | Kết thúc pending mà không đổi saved |
| COMMITTED_RAM | Slot RAM nhận ứng viên | Chỉ xác nhận phạm vi RAM, không nói dữ liệu đã bền trên đĩa |

Đối với API thật, lỗi không serialize được có thể được ném đồng bộ ở lời gọi tạo request; các lỗi của request và giao dịch có đường bất đồng bộ riêng. Vì thế code ứng dụng cần bao phủ cả hai ranh giới. Nhưng không được catch tất cả rồi tự tạo dữ liệu rỗng để báo thành công.

## 6. Một cổng request giả để nối khái niệm với IndexedDB

Không cần mở database để thấy một lỗi thiết kế thường gặp: hàm chỉ cần “gọi put được” đã trả saved. Cổng dưới đây **chỉ gọi dependency được truyền vào**, và ví dụ chỉ cấp một spy RAM. Nó không tìm indexedDB trên global và không tạo transaction.

```js
function offerPreparedRecord(storePort, draft) {
  const L = globalThis.blobCloneLesson;
  let dto;
  try { dto = L.makeDTO(draft); }
  catch { return { code: "INVALID_DRAFT" }; }
  try {
    const request = storePort.put(dto);
    return { code: "REQUEST_CREATED", request };
  } catch (error) {
    return {
      code: error && error.name === "DataCloneError" ?
        "REQUEST_CLONE_FAILED" : "REQUEST_NOT_CREATED"
    };
  }
}
const captured = [];
const port = {
  put(value) {
    captured.push(structuredClone(value));
    return { kind: "spy-request-only" };
  }
};
const offered = offerPreparedRecord(port, blobCloneLesson.fresh());
console.assert(offered.code === "REQUEST_CREATED");
console.assert(offered.request.kind === "spy-request-only");
console.assert(captured[0].attachment instanceof Blob);
```

Tên REQUEST_CREATED buộc người đọc giữ đúng bằng chứng. Spy chưa phát event success hay complete nào, nên không thể từ ba assertion này suy ra đã lưu vào database. Nếu thay dependency bằng native store trong một ứng dụng thật, caller còn phải quan sát giao dịch và quản lý kết nối; bài này không thực hiện bước thay đó.

Cũng không nên dùng structuredClone toàn bộ giá trị như một “preflight bảo đảm” rồi bỏ hết xử lý lỗi native. Một preflight có thể hữu ích để tách một số lỗi dữ liệu sớm, nhưng không chứng nhận hỗ trợ kiểu của API đích, trạng thái transaction, key, index constraint hay quota. Việc clone thêm cũng có chi phí riêng.

[IDBObjectStore của W3C](https://w3c.github.io/IndexedDB/#object-store-handle) là nơi đối chiếu hợp đồng add/put; các mốc complete/abort thuộc [IDBTransaction](https://w3c.github.io/IndexedDB/#transaction-lifecycle). Lab chỉ mượn ý tưởng tách dữ liệu khỏi lời hứa hoàn tất, không mô phỏng đầy đủ giao diện đó.

## 7. Storage khác transfer: đổi quyền sở hữu không phải thao tác lưu

### 7.1. Đọc kết quả của transferProbe

Nút Copy so với transfer chỉ tạo **một buffer ba byte mới trong chính hàm**. Hàm clone lần đầu không có transfer list, nên original còn dùng được. Lần sau nó chuyển buffer của original sang bản kết quả; view gốc có byteLength bằng 0 trong phép thử này.

Kết quả mong đợi:

| Trường | Giá trị | Ý nghĩa trong thí nghiệm |
| --- | --- | --- |
| before | 3 | View gốc ban đầu có ba byte |
| originalAfter | 0 | Buffer gốc đã bị detach bởi transfer |
| copiedFirst | 3 | Bản copy độc lập giữ byte đầu |
| movedFirst | 3 | Bản nhận transfer giữ byte đầu |
| copiedLength | 3 | Copy vẫn dùng được sau transfer khác |
| movedLength | 3 | Bản nhận có đủ dữ liệu |

Con số 0 không phải “đã nén xong” hay “đã ghi xong”. Nó phản ánh trạng thái quyền sở hữu của buffer trong thao tác cụ thể. Không đưa buffer mà phần khác của ứng dụng còn cần vào transfer list mà không thiết kế bàn giao.

### 7.2. Vì sao không có transfer list trong đường rack?

Rack dùng clone(value) không có transfer. Draft vẫn phải dùng được để hiển thị và tiếp tục sửa. marks của DTO cũng đã được chuẩn hóa về vùng riêng; việc chốt slot không được âm thầm detach draft.

IndexedDB put không có tham số transfer list để bạn dùng như postMessage hoặc structuredClone. Đừng thêm một object { transfer: ... } vào chỗ key rồi mong nó đổi cơ chế lưu; đó là nhầm hợp đồng API. Bài không thực hiện lời gọi như vậy.

Blob là serializable trong các phạm vi được đặc tả, nhưng không nên xếp nó vào cùng một danh sách “cứ bỏ vào transfer là zero-copy” với mọi ArrayBuffer. Cũng không thể suy số lần copy vật lý từ việc hai wrapper Blob khác identity. Những thuật ngữ copy/transfer ở API là hợp đồng quan sát được, không phải profile bộ nhớ của engine.

### 7.3. Thay reference Blob vẫn là một chỉnh sửa draft bình thường

mutate không gọi một phương thức sửa Blob. Nó tạo Blob mới CD cộng newline rồi gắn vào source. Pending đã giữ snapshot trước đó nên read sau commit vẫn cho AB cộng newline.

Nếu UI cần hiển thị nội dung nhị phân, việc đọc Blob là một công việc riêng. Ở demo, text chỉ là ba byte tổng hợp, không có binary decoder tùy ý, không có object URL và không có tải xuống. Điều này giữ thí nghiệm ở đúng câu hỏi snapshot/ownership thay vì mở rộng sang quản lý tài nguyên preview hoặc filesystem.

## 8. Ma trận quan sát: dự đoán trước, bấm sau

Mỗi dòng dưới đây bắt đầu bằng việc chọn lại ca tương ứng. Không cộng dồn trạng thái giữa các dòng. Nút Đặt lại ca RAM tạo bộ object mới và hủy quyền render của controller cũ.

| Ca | Chuỗi thao tác | Điều phải thấy |
| --- | --- | --- |
| normal | stage → mutate → accept → read | Draft B, saved/read A, Blob AB newline |
| normal | stage → reject → read | Bản cũ còn nguyên, không có pending |
| normal | read → edit-read → read | Chỉnh bản đọc không sửa slot |
| empty | read | MISSING, không tự tạo bản mặc định |
| empty | stage → accept → read | Có bản RAM mới sau quyết định chốt |
| method | stage → accept → read | DTO không chứa method UI; không phải function được serialize |
| bad-title | stage | INVALID_DRAFT, title cũ của slot vẫn còn |
| bad-mime | stage | INVALID_DRAFT, không phải DataCloneError |
| too-large | stage | 65 byte bị từ chối theo giới hạn lab |
| clone-fail | stage → read | CLONE_FAILED rồi vẫn đọc được Bản cũ |
| unknown | read → stage | UNSUPPORTED_VERSION rồi PROTECTED_RECORD |
| bất kỳ | probe | Graph mới giữ alias/cycle bên trong, function báo lỗi |
| bất kỳ | transfer | View nguồn của buffer mới tạo có độ dài 0 sau chuyển |

Có một ca khó không nên kiểm bằng tốc độ bấm: preview cũ hoàn tất sau khi đổi ca. Phép thử controller bên dưới dùng Promise điều khiển được để tạo đúng lịch đó. Không cần timer hoặc phỏng đoán máy sẽ chạy chậm.

## 9. Kiểm thử công bố từ đúng core

Dán hàm sau vào cùng môi trường JavaScript với blobCloneLesson của trang thử. Hàm chỉ tạo thêm fixture nhỏ độc lập; không sử dụng controller đang nhìn trên màn hình và không truy cập native storage. Sau đó gọi publishedBlobTests().then(console.log). Khi toàn bộ assertion qua, kết quả là **62**.

Dùng một function đếm và ném lỗi thật, thay vì dựa vào việc console.assert có màu đỏ hay không. Mỗi nhãn mô tả bất biến cần chứng minh. Thử xóa lớp clone ở read hoặc để stage giữ source trực tiếp sẽ làm các nhóm snapshot thất bại.


```js
async function publishedBlobTests() {
  const L = globalThis.blobCloneLesson;
  if (!L || !L.supported()) throw new Error("Thiếu API cho fixture");
  let count = 0;
  const ok = (test, label) => {
    if (!test) throw new Error(label);
    count++;
  };
  const source = L.fresh();
  const dto = L.makeDTO(source);
  ok(dto.v === 1, "schema");
  ok(dto !== source, "DTO mới");
  ok(dto.tags !== source.tags, "tags mới");
  ok(dto.updatedAt !== source.updatedAt, "Date mới");
  ok(dto.marks !== source.marks, "typed array mới");
  ok(dto.marks.buffer.byteLength === 3, "buffer gọn");
  ok(L.inspectDTO(dto) === "VALID", "DTO hợp lệ");
  const sparse = L.fresh(); sparse.tags = new Array(1);
  let sparseRejected = false;
  try { L.makeDTO(sparse); } catch { sparseRejected = true; }
  ok(sparseRejected, "không chấp nhận lỗ mảng");
  const rack = L.createRack();
  ok(rack.read().code === "MISSING", "kho rỗng");
  ok(rack.stage(source).code === "STAGED", "snapshot");
  ok(rack.info().pendingPresent, "có pending");
  ok(!rack.info().savedPresent, "chưa commit");
  ok(rack.stage(source).code === "BUSY", "single pending");
  source.title = "Sửa sau stage";
  source.tags[0] = "db";
  source.updatedAt.setUTCFullYear(2027);
  source.marks[0] = 9;
  source.attachment = new Blob(["khác"], { type: "text/plain" });
  ok(rack.finish(true).code === "COMMITTED_RAM", "chốt RAM");
  const first = rack.read().value;
  ok(first.title === "Nháp A", "title snapshot");
  ok(first.tags[0] === "dom", "tags snapshot");
  ok(first.updatedAt.getUTCFullYear() === 2026, "Date snapshot");
  ok(first.marks[0] === 1, "byte snapshot");
  ok(await first.attachment.text() === "AB\n", "Blob snapshot");
  ok(!rack.info().pendingPresent, "pending đã giải phóng");
  first.title = "Sửa bản đọc"; first.tags[0] = "web"; first.marks[0] = 8;
  const second = rack.read().value;
  ok(second !== first, "mỗi đọc root mới");
  ok(second.title === "Nháp A", "đọc không sửa kho");
  ok(second.tags[0] === "dom", "tags đọc độc lập");
  ok(second.marks[0] === 1, "byte đọc độc lập");
  ok(rack.finish(true).code === "NO_PENDING", "không chốt hai lần");
  ok(rack.stage(L.fresh("Ứng viên")).code === "STAGED", "stage lần hai");
  ok(rack.finish(false).code === "REJECTED_RAM", "từ chối");
  ok(rack.read().value.title === "Nháp A", "giữ bản cũ sau từ chối");
  const method = L.setup("method");
  ok(method.rack.stage(method.source).code === "STAGED", "chiếu bỏ method UI");
  method.rack.finish(true);
  ok(!Object.hasOwn(method.rack.read().value, "format"), "không lưu method");
  for (const name of ["bad-title", "bad-mime", "too-large"]) {
    const fixture = L.setup(name);
    ok(fixture.rack.stage(fixture.source).code === "INVALID_DRAFT", name);
    ok(fixture.rack.info().savedTitle === "Bản cũ", name + " giữ bản cũ");
  }
  const failed = L.setup("clone-fail");
  ok(failed.rack.stage(failed.source).code === "CLONE_FAILED", "lỗi clone");
  ok(!failed.rack.info().pendingPresent, "lỗi không có pending");
  ok(failed.rack.read().value.title === "Bản cũ", "lỗi không mất bản cũ");
  const unknown = L.setup("unknown");
  ok(unknown.rack.read().code === "UNSUPPORTED_VERSION", "version lạ");
  ok(unknown.rack.stage(unknown.source).code === "PROTECTED_RECORD", "khóa ghi");
  ok(unknown.rack.info().savedTitle === "Bản cũ", "version lạ không bị ghi đè");
  const p = L.probe();
  for (const name of ["newRoot", "aliasKept", "cycleKept", "noOldReference", "dateKept", "setValue"]) {
    ok(p[name], "graph/" + name);
  }
  ok(p.mapValue === "dom", "Map");
  ok(p.bigType === "bigint", "BigInt");
  ok(p.functionError === "DataCloneError", "function không clone");
  const move = L.transferProbe();
  ok(move.before === 3, "trước transfer");
  ok(move.originalAfter === 0, "detach riêng fixture");
  ok(move.copiedFirst === 3 && move.movedFirst === 3, "byte copy/move");
  ok(move.copiedLength === 3 && move.movedLength === 3, "độ dài copy/move");
  const emissions = [];
  const c = L.createController(L.setup("normal"), v => emissions.push(v));
  ok(c.stage().code === "STAGED", "controller stage");
  c.mutate();
  ok(c.finish(true).savedTitle === "Nháp A", "UI chốt snapshot cũ");
  await c.read();
  ok(c.view().details.text === "AB\n", "preview đúng Blob");
  c.editRead();
  ok(c.view().lastReadTitle === "Chỉ sửa bản đọc", "sửa bản đọc");
  await c.read();
  ok(c.view().lastReadTitle === "Nháp A", "đọc lại bản gốc");
  c.dispose();
  let release;
  const slow = new Promise(resolve => { release = resolve; });
  const oldViews = [];
  const old = L.createController(L.setup("normal"), v => oldViews.push(v), () => slow);
  const reading = old.read();
  old.dispose();
  const before = oldViews.length;
  release({ text: "kết quả cũ" });
  await reading;
  ok(oldViews.length === before, "dispose chặn preview muộn");
  ok(old.view().details === null, "không giữ preview muộn");
  return count;
}
```

### Bằng chứng Phase 1 trên bản Markdown đã lưu

Ngày 17/12/2026, core và snippet được trích từ chính file bài học để kiểm trên **Node v24.24.0**:

- 62 assertion công bố PASS; thêm 87 assertion logic/biên PASS.
- 40 assertion DOM/event-shim và feature guard PASS, gồm các nút của tám ca, gỡ listener và thiếu API.
- 13 console.assert trong snippet PASS; năm lời giải thực thi PASS với tổng 39 assertion.
- 10 khối JavaScript riêng và hai script trong HTML compile PASS; 12 fenced block đóng đủ.
- Bẫy truy cập IndexedDB/Web Storage/navigator và primitive mạng không bị gọi: 0.
- Browser thật, serialization-for-storage native, transaction native, I/O, quota/persistence/eviction, rendering, keyboard và AT: **NOT_TESTED**.

Đây là bằng chứng của giá trị tổng hợp và mô hình đã công bố, không phải chứng nhận tương thích hoặc hiệu năng. Feature guard kiểm cổng khởi tạo; nó không biến thiếu API thành lưu thành công.

### Bằng chứng kiểm duyệt Phase 2 độc lập

Ngày 17/12/2026, mã được trích lại từ chính Markdown và chạy trên **Node v24.24.0**, chỉ với giá trị tổng hợp nhỏ:

- 62 assertion công bố PASS; 145 assertion logic/biên độc lập PASS. Các ca kiểm cả Blob rỗng/64 byte/65 byte, marks 0/1/8 byte, snapshot Date và buffer, bản ghi sai/phiên bản lạ, clone lỗi và preview cũ thành công hoặc thất bại.
- 82 assertion DOM/event-shim và feature guard PASS: tám ca UI, tháo listener, nút thí nghiệm và không khởi tạo khi thiếu một trong ba API được guard.
- Năm lời giải thực thi PASS với 39 assertion; 13 console.assert trong các snippet PASS; 10 khối JS và hai script HTML compile PASS.
- Đối chiếu độc lập WHATWG HTML về StructuredSerializeForStorage, graph/view/buffer và transfer; W3C IndexedDB về clone a value; File API về Blob; ECMAScript về JSON. Các nguồn nằm trong mục Tài liệu tham khảo.
- Bẫy truy cập API storage/cookie và primitive mạng không bị gọi: **0**. Toàn bộ **12/12 fenced block gốc được giữ byte-exact**.
- Native browser/IndexedDB/serialization-for-storage/transaction/I/O/quota/persistence/eviction/rendering/keyboard/AT: **NOT_TESTED**. Việc chuyển buffer mới ba byte trong thí nghiệm không phải ghi hay đo kho lưu trữ.

### 9.1. Kiểm thử đã chứng minh tới đâu?

62 assertion công bố bao phủ projection, snapshot đầu vào, độc lập ở đường đọc, giữ bản cũ khi bỏ ứng viên, phân loại lỗi và preview đến muộn. Graph/transfer được kiểm trên giá trị mới tạo trong chính test. Những phép thử đó không làm đầy RAM, không khảo sát quota và không đọc một dữ liệu người dùng nào.

Các thuật ngữ cần giữ khi báo cáo:

- **Node-native structuredClone/Blob:** triển khai API có thật trong Node của lần kiểm.
- **Rack RAM:** adapter riêng của bài, không phải IndexedDB hoặc polyfill IndexedDB.
- **Controller/DOM shim:** kiểm luồng state, listener và text render qua một mô hình; không xác nhận keyboard, CSS hay cây accessibility của browser.
- **Đối chiếu đặc tả:** kiểm hợp đồng được tài liệu mô tả; không thay thế chạy trên các browser mục tiêu.
- **Chưa kiểm native:** serialization-for-storage, DataCloneError của IDB thật, transaction scheduling, I/O, quota, eviction, persistence và hành vi qua reload.

Để kiểm adapter thật trong một dự án được phép, cần một test harness riêng với dữ liệu tổng hợp, database thử do dự án sở hữu, vòng đời hoàn tất và dọn dẹp rõ ràng. Không lấy một database đang dùng để chạy lại thí nghiệm; bài hiện tại không mở database nào. Cũng không dùng việc một engine qua test để suy toàn bộ triển khai khác có cùng hỗ trợ kiểu.

### 9.2. Những mutation có ích cho chính mô hình

Bạn có thể đọc test rồi dự đoán nhóm nào sẽ bắt từng sửa đổi sai sau, không cần thực hiện trên dữ liệu thật:

| Sửa đổi giả định | Bất biến sẽ bị phá | Assertion phản ánh |
| --- | --- | --- |
| stage giữ source trực tiếp | Source đổi làm snapshot đổi | Title/tags/Date/marks/Blob snapshot |
| read trả saved trực tiếp | Sửa bản đọc sửa slot | Đọc lần hai phải vẫn là Nháp A |
| finish(false) ghi pending | Bỏ ứng viên thành lưu ứng viên | Giữ bản cũ sau từ chối |
| read lỗi trả MISSING | Lỗi bị biến thành “không tồn tại” | Phân loại READ_CLONE_FAILED |
| bỏ generation token | Preview cũ công bố sau đổi state | Không có emission muộn |
| clone mọi field của source | Hàm UI lọt vào graph | Ca method không còn đạt hợp đồng |
| bỏ kiểm version | Phiên bản lạ bị ghi đè | PROTECTED_RECORD và title cũ |

Đây là thiết kế kiểm thử bất biến, không phải cuộc thi số assertion. Nếu một assertion mới chỉ kiểm lại cùng một chuỗi tĩnh mà không phân biệt lỗi nào, nó ít giá trị hơn một ca lịch xử lý được kiểm soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| JSON parse xong nhưng attachment là object rỗng | Dùng JSON như serializer Blob mặc định | Chọn DTO có kiểu phù hợp; kiểm lại byte và type, không chỉ parse thành công |
| Sửa draft sau stage làm saved đổi theo | Biên sở hữu chỉ copy nông hoặc giữ reference | Kiểm title và cả tags/Date/typed array sau mutation trước commit |
| Sửa record vừa đọc làm lần đọc sau đổi | Adapter đưa object nội bộ ra ngoài | Tạo bản sao ở đường đọc; kiểm hai lượt độc lập |
| Hàm lưu đôi khi báo DataCloneError | Method/listener hoặc giá trị không serialize được nằm trong graph | Dựng DTO allowlist; tách lỗi clone khỏi lỗi schema |
| Blob text/html bị gọi là “không clone được” | Đánh đồng quy tắc ứng dụng với hỗ trợ của nền tảng | Ghi rõ INVALID_DRAFT là chính sách MIME của lab |
| Clone thành công nên báo “đã lưu” | Nhầm snapshot với hoàn tất thao tác đích | Giữ trạng thái STAGED/REQUEST_CREATED riêng; chỉ xác nhận đúng mốc có bằng chứng |
| Nhãn “đã lưu B” trong khi A mới chốt | UI đọc draft mới khi Promise cũ hoàn tất | Gắn kết quả với snapshot, không với state live |
| ByteLength của view nhỏ nhưng bản clone chứa backing buffer lớn | Quên quan hệ view/buffer | Chuẩn hóa vùng byte khi hợp đồng chỉ cần view; đừng phá alias có chủ ý |
| Transfer xong draft không còn byte | Bàn giao buffer còn được UI dùng | Chỉ transfer khi có hợp đồng ownership; đường lưu của lab không transfer |
| Version lạ bị biến thành mặc định rồi ghi lại | Fallback đọc bị gộp với lệnh sửa dữ liệu | Bảo toàn bản chưa hiểu, chặn ghi đè và yêu cầu đường migration riêng |
| Đổi ca rồi preview cũ hiện lại | Thiếu quyền sở hữu kết quả bất đồng bộ | Token theo lượt, dispose khi thay controller |
| Test Node qua nên tuyên bố browser/IDB đã qua | Trộn môi trường và mức bằng chứng | Báo riêng API đã chạy, mock đã chạy và native NOT_TESTED |

## Bài thực hành

Các bài dưới đây độc lập. Mỗi bài tạo fixture mới, không dùng state đang hiển thị ở demo. Giữ nguyên giới hạn nhỏ, không thay rack bằng kho native và không thêm mạng hoặc tệp thật. Hãy viết dự đoán trước khi mở đáp án.

### Bài 1. Một snapshot, năm chỗ có thể bị sửa

Từ fresh và createRack rỗng, stage draft A. Sau đó đổi title, phần tử tags, năm của Date, byte đầu marks và thay Blob bằng một Blob mới. Chốt rồi đọc.

**Yêu cầu:** chứng minh dữ liệu đã chốt vẫn là A ở đủ năm chỗ; sửa title của bản đọc cũng không thay lượt đọc kế tiếp. Cuối cùng xác nhận draft mới vẫn mang B. Không dùng JSON để so cả record vì Blob/Date sẽ làm phép so ấy sai phạm vi.

<details>
<summary>Mở lời giải Bài 1 và giải thích</summary>

Lời giải đếm chín assertion. Blob.text trả Promise nên hàm cần async. Có thể gọi answerBlob1().then(console.log) sau khi định nghĩa trong môi trường đã có core.

```js
async function answerBlob1() {
  const L = blobCloneLesson;
  const draft = L.fresh();
  const rack = L.createRack();
  let n = 0;
  const ok = x => { if (!x) throw new Error("Bài 1"); n++; };
  ok(rack.stage(draft).code === "STAGED");
  draft.title = "Nháp B";
  draft.tags[0] = "db";
  draft.updatedAt.setUTCFullYear(2028);
  draft.marks[0] = 7;
  draft.attachment = new Blob(["Z"], { type: "text/plain" });
  ok(rack.finish(true).code === "COMMITTED_RAM");
  const first = rack.read().value;
  ok(first.title === "Nháp A");
  ok(first.tags[0] === "dom");
  ok(first.updatedAt.getUTCFullYear() === 2026);
  ok(first.marks[0] === 1);
  ok(await first.attachment.text() === "AB\n");
  first.title = "Chỉ bản đọc";
  ok(rack.read().value.title === "Nháp A");
  ok(draft.title === "Nháp B");
  return n;
}
```

Điểm quan trọng là mutation diễn ra **sau stage, trước finish**. Nếu chỉ sửa draft sau khi mọi việc đã xong, test có thể bỏ sót một adapter trì hoãn snapshot đến lúc commit. Ngược lại, sửa bản đọc kiểm một biên khác nên cần một lượt read mới để quan sát slot.

Date được kiểm bằng time value/năm, không so Date object bằng identity để kết luận dữ liệu đúng. Blob được kiểm nội dung của chính bản snapshot. Việc nó còn text AB newline không nói gì về số lần copy vật lý trong engine.

</details>

### Bài 2. Hai byte nhìn thấy, mười sáu byte phía sau

Tạo backing Uint8Array 16 byte, đặt [4, 5] tại vị trí 6 rồi lấy subarray(6, 8). So sánh:

- Clone trực tiếp view.
- Gắn view vào marks và chạy makeDTO.
- Sửa backing[6] sau hai thao tác trên.

**Yêu cầu:** viết bảy assertion về độ dài view, độ dài backing buffer, byteOffset và byte đầu. Giải thích vì sao DTO gọn hơn nhưng không được áp dụng mù quáng cho mọi graph nhiều view.

<details>
<summary>Mở lời giải Bài 2 và giải thích</summary>

```js
function answerBlob2() {
  const L = blobCloneLesson;
  const backing = new Uint8Array(16);
  backing.set([4, 5], 6);
  const view = backing.subarray(6, 8);
  const rawCopy = structuredClone(view);
  const draft = L.fresh();
  draft.marks = view;
  const dto = L.makeDTO(draft);
  let n = 0;
  const ok = x => { if (!x) throw new Error("Bài 2"); n++; };
  ok(view.byteLength === 2);
  ok(view.buffer.byteLength === 16);
  ok(rawCopy.byteLength === 2 && rawCopy.byteOffset === 6);
  ok(rawCopy.buffer.byteLength === 16);
  ok(dto.marks.byteLength === 2 && dto.marks.buffer.byteLength === 2);
  backing[6] = 9;
  ok(dto.marks[0] === 4 && rawCopy[0] === 4);
  ok(view[0] === 9);
  return n;
}
```

Clone trực tiếp giữ mô hình view/buffer của giá trị. makeDTO chủ động chọn dữ liệu cần lưu là đoạn marks đang nhìn thấy, rồi dựng vùng byte riêng. Sau khi backing bị sửa, view gốc thấy 9 nhưng hai bản tách biệt vẫn bắt đầu bằng 4.

Nếu record biểu diễn hai view trỏ cùng một vùng và việc chia sẻ ấy có ý nghĩa, chuẩn hóa từng view thành buffer riêng sẽ làm chúng không còn liên kết như trước. Vì vậy “buffer gọn hơn” là lựa chọn theo schema, không phải tối ưu mặc định luôn đúng.

</details>

### Bài 3. Có method ở nguồn, nhưng không lưu method

Tạo draft có format là function. Chứng minh projection vẫn stage được và DTO đọc lại không có field đó. Sau đó thử clone trực tiếp một object có method để thấy lỗi khác.

Cuối cùng tạo **một getter title hiền, cố định** có bộ đếm số lần gọi. Nó phải bị ownData từ chối mà getter chưa chạy. Đây chỉ là ca tránh accessor ngoài ý muốn trong dữ liệu do lab sở hữu, không phải test bảo mật hay lời hứa xử lý Proxy.

<details>
<summary>Mở lời giải Bài 3 và giải thích</summary>

```js
function answerBlob3() {
  const L = blobCloneLesson;
  let n = 0;
  const ok = x => { if (!x) throw new Error("Bài 3"); n++; };
  const source = L.fresh();
  source.format = () => source.title;
  const rack = L.createRack();
  ok(rack.stage(source).code === "STAGED");
  rack.finish(true);
  const result = rack.read().value;
  ok(!Object.hasOwn(result, "format"));
  let errorName = "";
  try { structuredClone({ format() { return "A"; } }); }
  catch (error) { errorName = error.name; }
  ok(errorName === "DataCloneError");
  let hits = 0;
  const withGetter = L.fresh();
  Object.defineProperty(withGetter, "title", {
    enumerable: true, configurable: true,
    get() { hits++; return "A"; }
  });
  const secondRack = L.createRack();
  ok(secondRack.stage(withGetter).code === "INVALID_DRAFT");
  ok(hits === 0);
  ok(!secondRack.info().pendingPresent);
  ok(!secondRack.info().savedPresent);
  return n;
}
```

Bảy assertion phân biệt ba cơ chế: projection bỏ field không thuộc hợp đồng, clone trực tiếp graph có function thất bại, descriptor gate từ chối field không phải data property. Không có phép serialize hành vi nào được tạo ra.

Đừng sửa bằng cách gọi format rồi lưu mọi kết quả vào cùng field; thao tác đó đổi schema mà không có yêu cầu. Nếu ứng dụng muốn giữ một nhãn văn bản đã tính, hãy thêm field văn bản có nghĩa và kiểm nó theo schema.

</details>

### Bài 4. Preview cũ hoàn tất sau một lần sửa draft

Dùng Promise chờ được điều khiển bằng tay cho dependency preview của controller. Bắt đầu read, mutate draft trước khi Promise hoàn tất, sau đó mới resolve.

**Yêu cầu:** không có emission mới sau resolve; code vẫn DRAFT_CHANGED, details và lastReadTitle đều null; slot cũ không bị sửa. Không dùng setTimeout để “thường thì tạo được race”.

<details>
<summary>Mở lời giải Bài 4 và giải thích</summary>

```js
async function answerBlob4() {
  const L = blobCloneLesson;
  let release;
  const waiting = new Promise(resolve => { release = resolve; });
  const views = [];
  const controller = L.createController(
    L.setup("normal"), view => views.push(view), () => waiting
  );
  const reading = controller.read();
  let n = 0;
  const ok = x => { if (!x) throw new Error("Bài 4"); n++; };
  ok(controller.view().code === "PREVIEW_PENDING");
  controller.mutate();
  const afterMutation = views.length;
  release({ title: "Bản cũ", text: "kết quả đến muộn" });
  await reading;
  ok(views.length === afterMutation);
  ok(controller.view().code === "DRAFT_CHANGED");
  ok(controller.view().details === null);
  ok(controller.view().lastReadTitle === null);
  ok(controller.view().savedTitle === "Bản cũ");
  controller.dispose();
  return n;
}
```

Sáu assertion kiểm quyền công bố kết quả, không phải hủy byte-read vật lý. Controller không có API để bắt Blob.text dừng giữa chừng. Nó chỉ bảo đảm kết quả của lượt mất hiệu lực không còn được gắn vào state hiện tại.

Sửa draft không xóa slot đã chốt. Vì vậy savedTitle vẫn là Bản cũ. Đừng kiểm rằng mọi giá trị đều rỗng sau mutate: điều ấy sẽ trộn bản nháp, kết quả xem trước và dữ liệu đã có vào cùng một trạng thái.

</details>

### Bài 5. Rỗng hợp lệ khác thiếu, version lạ khác hỏng

Tạo các fixture mới để kiểm:

1. Blob rỗng nhưng có type text/plain được chấp nhận và sau commit có size 0.
2. Blob 65 byte bị từ chối mà Bản cũ còn nguyên.
3. Version 2 được nhận diện là chưa hỗ trợ, không có pending ghi đè.
4. Clone ném RangeError không bị gắn nhãn DataCloneError.
5. Clone ở đường đọc thất bại không bị biến thành MISSING.

**Yêu cầu:** mười assertion, không bắt exception rồi tự thay slot bằng mặc định.

<details>
<summary>Mở lời giải Bài 5 và giải thích</summary>

```js
function answerBlob5() {
  const L = blobCloneLesson;
  let n = 0;
  const ok = x => { if (!x) throw new Error("Bài 5"); n++; };
  const empty = L.fresh();
  empty.attachment = new Blob([], { type: "text/plain" });
  const rack = L.createRack();
  ok(rack.stage(empty).code === "STAGED");
  rack.finish(true);
  ok(rack.read().value.attachment.size === 0);
  const tooLarge = L.setup("too-large");
  ok(tooLarge.rack.stage(tooLarge.source).code === "INVALID_DRAFT");
  ok(tooLarge.rack.info().savedTitle === "Bản cũ");
  const unknown = L.setup("unknown");
  ok(unknown.rack.read().code === "UNSUPPORTED_VERSION");
  ok(unknown.rack.stage(unknown.source).code === "PROTECTED_RECORD");
  ok(!unknown.rack.info().pendingPresent);
  const otherError = L.createRack({ clone() { throw new RangeError("fixture"); } });
  ok(otherError.stage(L.fresh()).code === "CLONE_UNEXPECTED");
  const badRead = L.createRack({
    seed: L.makeDTO(L.fresh("Bản cũ")),
    clone(value, purpose) {
      if (purpose === "read") throw new Error("fixture");
      return structuredClone(value);
    }
  });
  ok(badRead.read().code === "READ_CLONE_FAILED");
  ok(badRead.info().savedTitle === "Bản cũ");
  return n;
}
```

Blob rỗng là một giá trị có thể mang ý nghĩa; MISSING nói về không có record. Unsupported version nói về **khả năng diễn giải** chứ không tự chứng minh dữ liệu hỏng. Hai phân biệt đó ngăn một tính năng tưởng là tự sửa lại làm mất dữ liệu.

RangeError trong fixture chỉ nhằm kiểm classifier, không tạo áp lực cấp phát. READ_CLONE_FAILED giữ nguyên sự không chắc chắn: slot có thể tồn tại nhưng chưa tạo được bản để đọc. Muốn cho phép thay một version mới bằng version cũ cần chính sách sản phẩm rõ ràng khác, không phải một catch ngầm.

</details>

## Câu hỏi tự kiểm tra

1. Một giá trị qua structuredClone trong Node đã chứng minh điều gì và chưa chứng minh điều gì về IndexedDB?
2. Tại sao hai thuộc tính cùng trỏ một object con ở bản clone không nhất thiết là lỗi copy nông?
3. Nếu Blob của draft được thay bằng Blob mới sau stage, snapshot đã chốt nên chứa Blob nào?
4. Tại sao request-created không đủ để UI nói “đã lưu”?
5. Hai byte trong typed array view có luôn đồng nghĩa cả backing buffer chỉ có hai byte không?
6. Nếu preview cũ hoàn tất sau dispose, ta đang ngăn điều gì, và ta chưa hứa điều gì?

<details>
<summary>Mở đáp án Câu 1–6 và giải thích</summary>

1. Nó chứng minh lần clone với giá trị và môi trường đó thành công. Nó chưa kiểm serialize-for-storage của IDB, key/index, transaction, quota, persistence hoặc browser mục tiêu. Đổi API đích cần kiểm lại điều kiện của API đích.
2. Cần xét **quan hệ trong graph mới** và **quan hệ với graph cũ**. Alias left/right có thể được giữ trong graph mới, trong khi object con ấy vẫn khác object con cũ. Root mới một mình chưa đủ bằng chứng tách sở hữu.
3. Snapshot giữ phần đính kèm tại biên stage theo hợp đồng lab. Draft trỏ Blob mới không sửa byte bất biến của Blob cũ. Một UI đúng hiển thị kết quả gắn với snapshot, không lấy field live để đặt nhãn.
4. Request có thể còn gặp lỗi hoặc giao dịch có thể abort. Tên trạng thái phải phản ánh mốc thực tế; trong lab, ngay cả COMMITTED_RAM cũng chỉ xác nhận slot RAM, không phải lưu đĩa.
5. Không. View có offset và byteLength riêng; backing ArrayBuffer có thể lớn hơn và còn được view khác dùng. Chuẩn hóa là lựa chọn theo dữ liệu cần lưu, không phải đặc tính tự động của mọi thao tác clone.
6. Ta ngăn công bố kết quả đã mất quyền sở hữu lên UI hiện tại. Ta không hứa hủy được Blob.text đang chạy hoặc thu hồi một thao tác I/O native; demo không thực hiện I/O native.

</details>

## Checklist trước khi xuất bản

- [ ] DTO có đúng bảy field đã công bố, v bằng 1; ca method không đưa format vào record.
- [ ] Ca bad-mime trả INVALID_DRAFT nhưng ca clone-fail trả CLONE_FAILED; cả hai giữ Bản cũ.
- [ ] Ghi rõ đơn vị giới hạn: byte của Blob/marks và code unit của title trong lab.
- [ ] Nhận diện Date/Map/Set/Blob/typed array theo nhu cầu thực, không dùng JSON round-trip để đoán kiểu.
- [ ] Kiểm biên snapshot bằng mutation sau stage nhưng trước mốc chốt.
- [ ] Kiểm đường đọc bằng sửa bản sao rồi đọc lại.
- [ ] Không đưa buffer còn được nơi khác dùng vào transfer list mà thiếu hợp đồng bàn giao.
- [ ] Tách clone failure đồng bộ, request/giao dịch thật và lỗi preview thành các mức kết quả.
- [ ] Giữ bản chưa hiểu schema; không tự ghi mặc định để che lỗi.
- [ ] Gắn kết quả bất đồng bộ với thế hệ UI và dispose chủ cũ.
- [ ] Dùng dữ liệu tổng hợp nhỏ, không probe dung lượng hay chạy trên kho đang chứa dữ liệu thật.
- [ ] Báo riêng Node/fixture/shim PASS và native browser/IndexedDB NOT_TESTED.

## Tổng kết

Structured clone hữu ích vì giữ được nhiều cấu trúc dữ liệu hơn một phép JSON round-trip ngầm. Nhưng giá trị chính của bài không nằm ở một danh sách kiểu dài: nó nằm ở **hợp đồng và quyền sở hữu**.

Projection quyết định phần dữ liệu nào được phép đi qua. Snapshot quyết định thời điểm nào được giữ lại. Adapter quyết định mốc xác nhận ở phạm vi nó thực sự làm được. Đường đọc quyết định caller được sửa một bản sao hay đang vô tình giữ state nội bộ. Controller quyết định kết quả cũ còn quyền công bố hay không.

Ở lab này, tất cả những điều đó quan sát được với một Blob ba byte và một slot RAM. Không cần dữ liệu thật, database thật hay mạng để phát hiện một UI hứa quá bằng chứng. Khi áp dụng vào IndexedDB native, giữ cách đặt câu hỏi ấy nhưng kiểm lại serialization-for-storage, request, transaction và vòng đời cụ thể của adapter.

## Tài liệu tham khảo

Các nguồn sơ cấp và tài liệu triển khai chính thức dưới đây được đối chiếu ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi; chúng không phải bảng bảo đảm hỗ trợ cho mọi phiên bản browser. Schema, giới hạn, mã kết quả, rack và bài tập là thiết kế riêng của bài.

1. [WHATWG HTML: structured data](https://html.spec.whatwg.org/multipage/structured-data.html) và [StructuredSerializeForStorage](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage): phân biệt serialization thường, lưu trữ, graph và transfer.
2. [W3C IndexedDB: clone a value](https://w3c.github.io/IndexedDB/#clone-a-value): nối hạ tầng structured data với thao tác trong IndexedDB; không dùng global structuredClone như bằng chứng commit.
3. [W3C IndexedDB: object store handle](https://w3c.github.io/IndexedDB/#object-store-handle) và [transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle): đối chiếu request tạo được với mốc hoàn tất giao dịch.
4. [W3C File API: Blob](https://w3c.github.io/FileAPI/#blob-section): byte bất biến, size/type, phương thức đọc và các bước serialization của Blob.
5. [ECMAScript: JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify): quy tắc JSON và lý do phải thiết kế biểu diễn thay vì kỳ vọng giữ mọi kiểu.
6. [ECMAScript: typed array objects](https://tc39.es/ecma262/multipage/indexed-collections.html#sec-typedarray-objects): mô hình view/ArrayBuffer khi giải thích phạm vi byte.
7. [Node.js: structuredClone](https://nodejs.org/api/globals.html#structuredclonevalue-options): phạm vi API của môi trường kiểm thử. Phiên bản thực sự đã chạy được báo trong bằng chứng, không suy từ phiên bản “latest” của trang tài liệu.
