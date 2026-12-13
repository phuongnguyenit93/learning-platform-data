# Kiểm chứng tính bất biến và phát hiện sửa dữ liệu qua tham chiếu dùng chung

Trong **DATA_ORIENTED_PROGRAMMING**, biểu diễn dữ liệu rõ ràng và giảm trạng thái biến đổi giúp các phép xử lý dễ kiểm chứng hơn. Tuy nhiên, một hàm có thể trông như “không sửa dữ liệu” nhưng vẫn để lộ **tham chiếu dùng chung**: caller sửa mảng đã truyền vào, consumer sửa object được trả ra, hoặc hai system cùng nắm một view tới buffer. Khi đó, dữ liệu của một pha xử lý có thể thay đổi **sau khi đã được xác thực**, khiến kết quả phụ thuộc vào thứ tự chạy và khó tái hiện lỗi.

**Tính bất biến (immutability)** không chỉ là thêm từ khóa `readonly`, `final` hay gọi `Object.freeze`. Nó là một **hợp đồng về khả năng quan sát trạng thái**: sau thời điểm công bố một giá trị bất biến, mọi consumer phải thấy cùng giá trị logic trong suốt thời gian dùng nó. Muốn kiểm chứng hợp đồng đó, ta cần tìm các đường tham chiếu gây aliasing, thử sửa dữ liệu **từ cả hai phía của API**, và biết giới hạn của những kỹ thuật clone/freeze.

Bài thuộc chương **Kiểm thử** trong module **DATA_ORIENTED_PROGRAMMING**. Ngoài các ví dụ JavaScript/Node.js, chúng ta sẽ liên hệ Java/JVM, mảng nguyên thủy, snapshot theo lô, cấu trúc chia sẻ, ECS và SIMD để hiểu khi nào việc chia sẻ bộ nhớ có lợi cho hiệu năng và khi nào nó phá vỡ tính đúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **bất biến theo hợp đồng**, **không thể gán lại biến**, **bất biến nông**, **bất biến sâu** và **quyền sở hữu độc quyền vùng nhớ**.
- Vẽ được đồ thị tham chiếu và nhận ra hai đường truy cập đang cùng trỏ tới một object, array hoặc `ArrayBuffer`.
- Chứng minh vì sao **shallow copy**, `Object.freeze` hoặc kiểu `Readonly<T>` riêng lẻ chưa bảo vệ mọi dữ liệu lồng nhau.
- Thiết kế API **copy-in/copy-out**, hạn chế public mutable aliases và công bố snapshot chỉ sau khi hoàn tất phép biến đổi.
- Viết bộ kiểm thử bằng **`node:test` và `node:assert/strict`** để phát hiện source mutation, output mutation, aliasing và mất ổn định của dữ liệu đã công bố.
- Xây property-based tests về *input unchanged*, *output independence*, *snapshot stability* và *functional equivalence*.
- Kiểm tra các trường hợp khó: typed array, `subarray`, `Buffer.slice`, `Date`, `Map`, `Set`, `structuredClone` và Java record chứa mảng.
- Đưa ra hợp đồng đồng thời cho SharedArrayBuffer, worker, ECS chunk và những pha xử lý theo lô mà không nhầm “mỗi worker dùng index khác nhau” với “dữ liệu là bất biến”.
- Chọn cách đo phù hợp để cân bằng chi phí sao chép, GC, memory retention, locality và throughput.

## 2. Một object, nhiều tham chiếu: nguồn gốc của aliasing

Giả sử một bản ghi chứa danh sách tag:

```js
const original = {
  eventId: "EV-1",
  metadata: { tags: ["active"] },
};

const alias = original;
alias.metadata.tags.push("changed");

console.log(original.metadata.tags);
// ["active", "changed"]
```

`alias` và `original` không phải hai bản dữ liệu độc lập. Chúng là **hai tên truy cập cùng một object**:

```mermaid
flowchart LR
    A["original"] --> C["Object Event"]
    B["alias"] --> C
    C --> D["metadata object"]
    D --> E["tags array"]
```

Tác động của một phép ghi theo đường `alias → metadata → tags` cũng được quan sát từ đường `original → metadata → tags`. Đây là **aliasing**. Nó không tự là lỗi: chia sẻ tham chiếu có thể tiết kiệm copy và rất hữu ích khi dữ liệu **thực sự không bị sửa**. Lỗi xảy ra khi một API **hứa** một giá trị ổn định nhưng vẫn cho phép một alias làm thay đổi nó.

Các kiểu chia sẻ khác nhau:

| Quan hệ | Ví dụ | Rủi ro |
| --- | --- | --- |
| Hai biến cùng trỏ tới object | `b = a` | Ghi qua một tên lộ qua tên kia |
| Object ngoài chứa array trong | `{ items: source.items }` | Sao chép vỏ ngoài nhưng không sao chép mảng |
| Hai view chung một buffer | `bytes.subarray(...)` | Ghi vào một view làm view kia đổi |
| Closure giữ reference | Callback capture `source` | Dữ liệu cũ có thể bị sửa hoặc giữ sống lâu |
| Cache giữ snapshot mutable | `cache.set(id, result)` | Consumer khác sửa nội dung đang được tái sử dụng |
| Nhiều worker chia bộ nhớ | `SharedArrayBuffer` | Cần đồng bộ và quy tắc công bố |

**Đồ thị tham chiếu**, chứ không chỉ tên kiểu dữ liệu, mới cho biết một đường ghi có thể ảnh hưởng tới những nơi nào.

## 3. Năm khái niệm thường bị đánh đồng

| Khái niệm | Điều được bảo đảm | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Không gán lại binding** | `const x` trong JavaScript không thể được gán sang một giá trị khác | Nội dung object mà `x` trỏ tới vẫn có thể thay đổi |
| **Readonly ở lớp kiểu** | `Readonly<T>`, `readonly` TypeScript ngăn nhiều kiểu phép gán tại compile time | Runtime JavaScript không tự khóa object, và alias mutable vẫn có thể tồn tại |
| **Bất biến nông (shallow)** | Các thuộc tính trực tiếp trên object có thể bị cấm gán/sửa | Object, array hoặc buffer nằm bên trong vẫn có thể mutable |
| **Bất biến sâu theo hợp đồng** | Những dữ liệu reachable được **công bố** không thể bị đổi qua API hợp lệ | Không tự suy ra mọi tài nguyên native, global hoặc thời gian đều bất biến |
| **Sở hữu độc quyền** | Chỉ một owner được ghi vào vùng dữ liệu trong một pha; consumer khác chưa có quyền ghi | Owner vẫn có thể sửa trước khi công bố; cần ranh giới pha rõ |

Một thiết kế data-oriented thường kết hợp: **dữ liệu bất biến ở ranh giới giữa các pha** và **buffer mutable có một chủ sở hữu bên trong pha tính toán**. Không nhất thiết phải đóng băng từng phép cộng trong vòng lặp SIMD. Quan trọng là không có observer nào nhìn thấy một trạng thái được công bố là “xong” nhưng thực ra vẫn đang bị sửa.

### Bất biến của giá trị khác ổn định của tham chiếu

Một reference có thể không đổi nhưng vùng nhớ mà nó trỏ tới được cập nhật. Ví dụ:

```js
const scores = [10, 20];
scores[0] = 999; // const không cấm sửa phần tử.
```

Ngược lại, một biến được gán lại nhiều lần có thể lần lượt trỏ tới các **giá trị bất biến** mà bản thân mỗi giá trị không bao giờ đổi:

```js
let current = Object.freeze({ version: 1, total: 10 });
current = Object.freeze({ version: 2, total: 20 });
```

Đó là một mô hình **công bố snapshot mới**. Reader đang giữ snapshot phiên bản 1 vẫn thấy giá trị cũ, miễn là không có alias sửa được các thành phần bên trong.

## 4. Bắt đầu từ hợp đồng tại ranh giới API

Giả sử một service tạo snapshot batch các sự kiện học tập. Hợp đồng có thể được mô tả rõ:

1. **Copy-in:** sau khi hàm tạo snapshot thành công, việc caller sửa object/array đầu vào **không làm thay đổi** snapshot.
2. **Copy-out hoặc read-only immutable view:** caller nhận kết quả **không thể sửa** dữ liệu nội bộ qua tham chiếu công khai.
3. **Không giữ lộ raw buffer:** nếu snapshot chứa một mảng byte mutable, API chỉ trả **bản sao** khi caller cần truy cập byte.
4. **Giữ nguyên ngữ nghĩa:** mọi sự kiện có ID và thời lượng hợp lệ, thứ tự được giữ, phép tính tổng chính xác theo đơn vị mili giây.
5. **Thời điểm công bố:** sau khi trả về snapshot, dữ liệu logic không đổi; muốn cập nhật phải tạo snapshot khác.
6. **Lỗi có tính nguyên tử theo API:** nếu validate thất bại, không sửa nguồn và không công bố một kết quả dở dang.
7. **Giới hạn:** số bản ghi, kích thước payload và thời gian sống của snapshot phải có chính sách phù hợp workload.

Ta sẽ kiểm thử **cả hai chiều**:

```text
Input mutable ── createSnapshot ──> Snapshot được công bố
     │                                    │
     ├── Caller cố sửa input               ├── Consumer cố sửa object trả ra
     └── Caller cố sửa byte buffer         └── Consumer cố sửa view/byte trả ra
                                          │
                             Giá trị snapshot phải giữ nguyên
```

Các bước xác thực và sao chép phải diễn ra **trước** khi tham chiếu snapshot thoát ra ngoài. Khi dữ liệu có thể bị thay đổi đồng thời bởi một worker khác, việc copy và validate cũng cần một giao thức đồng bộ riêng; copy không tự tạo snapshot nguyên tử của SharedArrayBuffer.

## 5. `Object.freeze` và shallow copy: hai chiếc bẫy

```js
const source = {
  eventId: "EV-1",
  details: { tags: ["ok"] },
};

const frozen = Object.freeze(source);
frozen.details.tags.push("injected");
console.log(source.details.tags); // ["ok", "injected"]
```

`Object.freeze(source)` khóa thuộc tính trực tiếp của `source`; nó **không đệ quy khóa** `details` hay `tags`.

Tương tự, toán tử spread chỉ tạo một bản sao **nông**:

```js
const copied = { ...source };
console.log(copied !== source);                // true
console.log(copied.details === source.details); // true

copied.details.tags.push("again");
console.log(source.details.tags);
// ["ok", "injected", "again"]
```

| Cách làm | Điều đạt được | Điều chưa đạt |
| --- | --- | --- |
| `const obj = ...` | Không gán lại tên biến | Không bảo vệ thuộc tính con |
| `{...obj}` | Bản sao object cấp ngoài | Con trỏ tới nested object vẫn chia sẻ |
| `array.slice()` | Mảng mới chứa các phần tử | Phần tử object bên trong vẫn chia sẻ |
| `Object.freeze(obj)` | Cấm ghi/xóa/thêm thuộc tính trực tiếp theo runtime | Không tự freeze child, Map nội bộ, Date hay buffer |
| `structuredClone(obj)` | Có thể clone sâu nhiều dạng dữ liệu được hỗ trợ | Không clone mọi loại như function; semantics và transfer phải xét |
| **Copy có chủ đích theo schema** | Chọn rõ field, ownership và kiểu cần bảo vệ | Có chi phí sao chép, cần bảo trì khi schema thay đổi |

Không có một hàm clone vạn năng cho mọi object và tài nguyên. Với một schema nghiệp vụ đã biết, **copy/validate từng trường** dễ kiểm thử hơn kỳ vọng thư viện tự biết phải xử lý `Map`, buffer, class instance, getters hay native handles như thế nào.

## 6. `Readonly` TypeScript không tạo rào chắn runtime

Ví dụ:

```ts
type View = Readonly<{
  id: string;
  tags: string[];
}>;

const mutable = { id: "EV-1", tags: ["ok"] };
const view: View = mutable;

// view.id = "EV-2"; // TypeScript báo lỗi ở lớp kiểu.
view.tags.push("changed"); // Vẫn cho phép: tags là string[].
mutable.id = "EV-3";      // Alias mutable còn tồn tại.
```

`Readonly<T>` chỉ là readonly **nông**. Có thể kết hợp `readonly string[]`, kiểu `ReadonlyArray<T>` hoặc kiểu deep-readonly để cải thiện kiểm tra tĩnh, nhưng:

- Kiểu bị **xóa khi chạy JavaScript**; một caller JavaScript không chịu kiểm tra TypeScript.
- Type assertion/`any`, thư viện không có type hoặc dữ liệu từ `JSON.parse` có thể bỏ qua ràng buộc.
- Một alias với kiểu mutable có thể được tạo **trước khi** đối tượng được truyền qua API readonly.
- Hai view trên cùng `ArrayBuffer` vẫn chia sẻ byte dù cả hai thuộc tính được khai báo `readonly`.

**Bài kiểm thử runtime** vẫn cần thiết khi API có yêu cầu bảo vệ dữ liệu qua ranh giới tin cậy, worker, plugin hoặc thư viện bên ngoài.

## 7. TypedArray, `subarray`, `slice` và buffer dùng chung

Với dữ liệu hướng cột, `Uint8Array`, `Int32Array`, `Float64Array` rất hữu ích vì payload phần tử đồng nhất và dễ duyệt tuần tự. Nhưng các **view** có thể chia sẻ đúng cùng vùng byte:

```js
const raw = Uint8Array.from([10, 20, 30, 40]);
const view = raw.subarray(1, 3); // Không sao chép.
const copy = raw.slice(1, 3);    // Với Uint8Array: sao chép.

view[0] = 99;
console.log(raw[1]);  // 99
console.log(copy[0]); // 20
```

Một view trên cùng `ArrayBuffer` có thể có offset và độ dài khác, nhưng **thay đổi byte ở vùng chồng lấp** vẫn được quan sát qua cả hai view.

### Bẫy tên `slice` trong Node.js

Trong Node.js, `Buffer` là một kiểu dựa trên `Uint8Array`, nhưng `Buffer.prototype.slice()` có hành vi lịch sử **tạo view**, không copy như `Uint8Array.prototype.slice()`:

```js
import { Buffer } from "node:buffer";

const source = Buffer.from([1, 2, 3]);
const view = source.slice(0, 2); // Chung bộ nhớ với source.
view[0] = 8;
console.log(source[0]);         // 8

const independent = Buffer.from(source.subarray(0, 2));
independent[0] = 7;
console.log(source[0]);         // Vẫn 8.
```

Muốn một bản sao byte độc lập, chọn API có hợp đồng **copy** rõ ràng: `Uint8Array.from(input)`, `new Uint8Array(input)` khi truyền typed array, hoặc `Buffer.from(view)` ở Node.js. **Không** mặc định mọi phương thức tên `slice` trên mọi lớp byte đều sao chép.

### Vì sao không nên freeze trực tiếp một typed array?

`Object.freeze` không phải cách phổ quát để khóa buffer. Trên JavaScript engine tuân theo hành vi hiện hành, **freeze một typed array chứa phần tử thường ném `TypeError`** vì nó có các indexed elements không thể được đóng băng theo cơ chế object thông thường:

```js
const bytes = Uint8Array.from([1, 2]);
// Object.freeze(bytes); // Thường ném TypeError.
```

Freeze **object chứa thuộc tính `bytes`** cũng không khóa nội dung mảng. Nếu API cần dữ liệu byte bất biến, hãy **giữ byte trong vùng private** và chỉ công bố bản sao hoặc một giao diện đọc được kiểm soát.

## 8. Ví dụ sai: service “readonly” vẫn để lộ dữ liệu

```js
function unsafeSnapshot(batch) {
  return Object.freeze({
    id: batch.id,
    events: batch.events,
    payload: batch.payload,
  });
}

const source = {
  id: "B-1",
  events: [{ eventId: "EV-1", durationMs: 10 }],
  payload: Uint8Array.from([1, 2, 3]),
};
const snapshot = unsafeSnapshot(source);

source.events[0].durationMs = 999;
snapshot.payload[0] = 99;

console.log(snapshot.events[0].durationMs); // 999
console.log(source.payload[0]);             // 99
```

API đã freeze vỏ ngoài nhưng **giữ nguyên reference** tới mảng sự kiện và typed array nguồn. Lỗi có hai chiều: caller sửa input sau khi snapshot tạo; consumer sửa output khiến input thay đổi. Không có kiểm thử nào chỉ gọi `unsafeSnapshot` rồi kiểm tra `snapshot.id` là đủ phát hiện lỗi này.

## 9. Thiết kế API: copy-in, freeze dữ liệu thường, copy-out cho byte

Ta xây một snapshot dùng cho batch học tập. Hợp đồng:

- `id` là chuỗi ASCII không rỗng, từ 1 tới 32 ký tự phù hợp biểu thức kiểm tra.
- `events` là mảng object thường, mỗi phần tử có `eventId`, `durationMs` là **số nguyên an toàn không âm**, và mảng `tags` gồm các chuỗi.
- `payload` là `Uint8Array` hữu hạn độ dài, được **copy-in**.
- Snapshot chỉ công bố một mảng sự kiện đã được **sao chép và freeze tới các tầng nested thực sự có mặt**.
- Payload byte được giữ kín trong closure; `copyPayload()` luôn trả một bản sao.
- Tổng thời lượng được tính bằng `bigint` để cộng nhiều số nguyên an toàn mà không mất chính xác.
- Mọi phép kiểm tra đều diễn ra trước khi trả snapshot. Không giữ reference mutable tới input.

### 9.1. Vì sao không chỉ gọi `structuredClone` rồi `Object.freeze`?

`structuredClone` có thể sao chép nhiều object và typed array, nhưng **freeze ở cấp ngoài vẫn không freeze sâu**, và `Object.freeze` không dùng để biến typed array thành immutable. Thêm nữa, `structuredClone` không giữ nguyên mọi prototype/hành vi class theo cách một domain model có thể mong đợi. Với API có schema rõ, ta có thể **chỉ clone những trường cần lưu**, validate miền số rồi kiểm soát đường đọc/ghi trong code.

Ví dụ dưới đây có thể chạy bằng **Node.js 20+**, sử dụng **ES module `.mjs`**, không cần cài thư viện test bên ngoài.

## 10. Node.js: cài đặt và kiểm thử snapshot trong một tệp

Lưu nguyên khối vào tệp `snapshot.test.mjs`; chạy:

```text
node --test snapshot.test.mjs
```

Đây là **ví dụ nguồn để tự thực hành**. Bài viết không báo cáo rằng lệnh đã được chạy. Mã gồm cả API, những ca kiểm thử nguồn/caller và một kiểm chứng với nhiều cỡ dữ liệu.

```js
import test from "node:test";
import assert from "node:assert/strict";

const ID = /^[A-Z0-9-]{1,32}$/;
const MAX_EVENTS = 10_000;
const MAX_BYTES = 4 * 1024 * 1024;

function createSnapshot(input) {
  if (input === null || typeof input !== "object") {
    throw new TypeError("Batch phải là object");
  }
  if (typeof input.id !== "string" || !ID.test(input.id)) {
    throw new TypeError("Batch ID không hợp lệ");
  }
  if (!Array.isArray(input.events) ||
      input.events.length > MAX_EVENTS) {
    throw new TypeError("events không phải array hợp lệ");
  }
  if (!(input.payload instanceof Uint8Array) ||
      input.payload.byteLength > MAX_BYTES) {
    throw new TypeError("payload không phải Uint8Array hợp lệ");
  }

  const ids = new Set();
  const ownedEvents = input.events.map((row) => {
    if (row === null || typeof row !== "object" ||
        typeof row.eventId !== "string" ||
        !ID.test(row.eventId) || ids.has(row.eventId)) {
      throw new TypeError("eventId lỗi hoặc trùng");
    }
    if (!Number.isSafeInteger(row.durationMs) ||
        row.durationMs < 0) {
      throw new TypeError("durationMs không hợp lệ");
    }
    if (!Array.isArray(row.tags) ||
        !row.tags.every((tag) => typeof tag === "string")) {
      throw new TypeError("tags không hợp lệ");
    }
    ids.add(row.eventId);

    // Copy và freeze từng tầng nested được công bố.
    return Object.freeze({
      eventId: row.eventId,
      durationMs: row.durationMs,
      tags: Object.freeze([...row.tags]),
    });
  });
  Object.freeze(ownedEvents);

  // Sao chép byte; không đưa reference này vào object trả ra.
  const ownedBytes = Uint8Array.from(input.payload);
  const totalDurationMs = ownedEvents.reduce(
    (sum, row) => sum + BigInt(row.durationMs),
    0n
  );

  return Object.freeze({
    id: input.id,
    events: ownedEvents,
    totalDurationMs,
    payloadLength: ownedBytes.byteLength,
    copyPayload() {
      return ownedBytes.slice(); // Bản sao mới, không lộ byte nội bộ.
    },
  });
}

function fixture() {
  return {
    id: "B-1",
    events: [
      { eventId: "EV-1", durationMs: 10, tags: ["watch"] },
      { eventId: "EV-2", durationMs: 20, tags: ["read"] },
    ],
    payload: Uint8Array.from([1, 2, 3]),
  };
}

test("copy-in: sửa input không ảnh hưởng snapshot", () => {
  const input = fixture();
  const snapshot = createSnapshot(input);
  input.id = "B-CHANGED";
  input.events[0].durationMs = 999;
  input.events[0].tags.push("changed");
  input.events.push({
    eventId: "EV-3", durationMs: 77, tags: [],
  });
  input.payload[0] = 99;

  assert.equal(snapshot.id, "B-1");
  assert.equal(snapshot.events.length, 2);
  assert.equal(snapshot.events[0].durationMs, 10);
  assert.deepEqual(snapshot.events[0].tags, ["watch"]);
  assert.equal(snapshot.copyPayload()[0], 1);
  assert.equal(snapshot.totalDurationMs, 30n);
});

test("copy-out: không được sửa dữ liệu qua API công khai", () => {
  const snapshot = createSnapshot(fixture());

  // ES module là strict mode: ghi vào object frozen sẽ lỗi.
  assert.throws(() => {
    snapshot.events[0].durationMs = 50;
  }, TypeError);
  assert.throws(() => {
    snapshot.events[0].tags.push("injected");
  }, TypeError);
  assert.throws(() => {
    snapshot.events.push({ eventId: "EV-3" });
  }, TypeError);

  const returnedBytes = snapshot.copyPayload();
  returnedBytes[0] = 255;
  assert.equal(snapshot.copyPayload()[0], 1);
});

test("mỗi snapshot độc lập với thay đổi sau đó", () => {
  const input = fixture();
  const oldSnapshot = createSnapshot(input);
  input.events[0].durationMs = 11;
  const newSnapshot = createSnapshot(input);

  assert.equal(oldSnapshot.totalDurationMs, 30n);
  assert.equal(newSnapshot.totalDurationMs, 31n);
  assert.equal(oldSnapshot.events[0].durationMs, 10);
  assert.equal(newSnapshot.events[0].durationMs, 11);
});

test("validate sai trước khi công bố", () => {
  const input = fixture();
  input.events[1].eventId = "EV-1"; // Trùng ID.
  assert.throws(() => createSnapshot(input), TypeError);

  const another = fixture();
  another.events[0].durationMs = -1;
  assert.throws(() => createSnapshot(another), TypeError);
});

test("các trường hợp rỗng và nhiều kích thước", () => {
  for (const n of [0, 1, 2, 7, 8, 9, 100]) {
    const input = {
      id: "B-TEST",
      events: Array.from({ length: n }, (_, i) => ({
        eventId: "EV-" + i,
        durationMs: i,
        tags: ["t" + i],
      })),
      payload: Uint8Array.from([n]),
    };
    const expected = BigInt(n) * BigInt(n - 1) / 2n;
    const snapshot = createSnapshot(input);
    assert.equal(snapshot.totalDurationMs, expected);
    assert.equal(snapshot.events.length, n);
    assert.equal(snapshot.copyPayload()[0], n);
  }
});
```

Lưu ý: ví dụ giả định input là **plain data được tạo trong một isolate và không bị worker khác ghi đồng thời trong lúc sao chép**. Nó không cố chống object có getter/proxy độc hại hoặc `SharedArrayBuffer` được thay đổi liên tục; những nguồn đó cần ranh giới tin cậy và giao thức snapshot riêng. `Object.freeze` cũng không phải một rào chắn bảo mật tổng quát cho mọi object có thể được cung cấp từ code đối kháng.

### Tại sao ví dụ bảo vệ được các đường ghi?

1. `ownedEvents` là **mảng mới**, các phần tử là **object mới**, và `tags` là **mảng mới**.
2. Mảng, phần tử và tags đều được `Object.freeze` sau khi copy; không có nested mutable object nào được **công bố** theo schema này.
3. `ownedBytes` được tạo bằng `Uint8Array.from`, không giữ view tới buffer nguồn.
4. `ownedBytes` chỉ nằm trong **closure không được công bố**. `copyPayload()` trả `ownedBytes.slice()`, là byte copy mới.
5. `totalDurationMs` dùng `bigint` để tránh tràn miền số nguyên an toàn khi tổng nhiều `durationMs`.
6. Các bài test chủ động sửa **input sau khi createSnapshot**, sửa **các đường xuất dữ liệu**, và tạo **snapshot mới** sau thay đổi để xác nhận snapshot cũ không bị đổi.

Điểm cần cân nhắc: giữ `ownedBytes` trong closure nghĩa là **snapshot còn sống thì payload còn được giữ**. Copy bảo vệ tính đúng nhưng không tự giảm retention; phải có vòng đời snapshot/cache rõ ràng. Mỗi lần `copyPayload()` còn tạo một mảng mới, nên cần đo chi phí nếu được gọi nhiều lần.

## 11. Phát hiện aliasing bằng phép kiểm thử chủ động

Một kiểm thử tính bất biến tốt không chỉ so `actual` với `expected` một lần. Nó **chủ động thử tạo điều kiện cho lỗi**:

| Tác nhân | Thao tác thử | Quan sát kỳ vọng |
| --- | --- | --- |
| Caller | Sửa field trên object input sau khi gọi API | Snapshot đã trả không đổi |
| Caller | `push`/`splice` phần tử input | Số phần tử và thứ tự snapshot không đổi |
| Caller | Sửa nested `tags[]` | Snapshot không chứa tag mới |
| Caller | Sửa byte trong `input.payload` | `snapshot.copyPayload()` vẫn cho byte cũ |
| Consumer | Sửa field trên `snapshot.events[i]` | Bị từ chối hoặc không ảnh hưởng dữ liệu nội bộ |
| Consumer | Sửa mảng `events` hoặc `tags` trả ra | Không thay đổi snapshot |
| Consumer | Sửa typed array do accessor trả ra | Lần đọc tiếp theo vẫn lấy byte cũ |
| Consumer thứ hai | Đọc cùng snapshot sau mọi thử sửa | Quan sát kết quả như lúc công bố |
| Batch kế tiếp | Tạo snapshot mới từ nguồn đã sửa | Có giá trị mới, không sửa snapshot trước |

**Không nên so hai biến đang cùng trỏ tới một object để chứng minh không đổi.** Ví dụ sau là một kiểm thử **giả an toàn**:

```js
const input = { tags: ["ok"] };
const before = input; // Không phải snapshot đối chứng!
input.tags.push("bad");
console.log(before.tags); // ["ok", "bad"], cả hai cùng thay đổi.
```

Một đối chứng đúng phải là **bản sao độc lập theo schema** hoặc một biểu diễn giá trị ổn định, rồi so trước/sau. Dùng `structuredClone` có thể hữu ích cho dữ liệu thường, nhưng phải hiểu giới hạn của nó với functions, prototypes, transfer, shared buffers và những resource đặc biệt.

## 12. Deep freeze không phải một giải pháp cho mọi đối tượng

Nhiều thư viện cung cấp `deepFreeze`. Với **cây object thuần** đã biết, ý tưởng freeze đệ quy có thể hữu ích. Nhưng nếu đối tượng chứa:

- `Uint8Array` có phần tử,
- `ArrayBuffer` hoặc view chung buffer,
- `Map`/`Set`,
- `Date`,
- class có private state,
- getter/setter hoặc `Proxy`,
- đối tượng native/tài nguyên I/O,

thì freeze đệ quy đơn giản có thể lỗi, không bảo vệ trạng thái nội bộ hoặc gọi getter gây side effect.

```js
const map = new Map([["a", 1]]);
Object.freeze(map);
map.set("b", 2);          // Vẫn thay đổi Map entries.

const date = new Date("2025-06-15T00:00:00.000Z");
Object.freeze(date);
date.setUTCFullYear(2030); // Vẫn đổi trạng thái thời gian Date.
```

`Map` và `Date` có **internal slots** được cập nhật qua phương thức của chúng; `Object.freeze` chỉ khóa cơ chế thuộc tính object thông thường, không khóa mọi trạng thái bên trong.

### Lựa chọn cho Map và Date

- Nếu API cần một ánh xạ bất biến, có thể **copy entries** sang cấu trúc private và chỉ công bố **các thao tác đọc**, hoặc công bố snapshot dưới dạng mảng các cặp bất biến có quy tắc khóa rõ ràng.
- Nếu cần biểu diễn thời điểm không đổi, lưu **epoch milliseconds** đã validate trong kiểu number/bigint hoặc chuỗi ISO canonical, thay vì trả reference tới `Date` mutable.
- Nếu buộc trả `Date` để tích hợp API cũ, trả `new Date(epochMs)` mỗi lần và không giữ reference đó làm nguồn chân lý bên trong.
- Nếu dùng persistent collections, phải xem hợp đồng của thư viện và bảo đảm không bị một nhánh mutable/unsafe accessor làm rò dữ liệu.

Mục tiêu là **bảo vệ giá trị logic được công bố**, không phải cố freeze mọi object của runtime bất kể bản chất.

## 13. Kiểm thử thuộc tính: invariant quan trọng hơn vài fixture

Unit test trên hai sự kiện là bước đầu; lỗi aliasing thường xuất hiện ở cấu trúc sâu, kích thước ranh giới hoặc khi một nhánh trả lại một tham chiếu gốc để “tối ưu”. Có thể chuyển hợp đồng thành những **properties**:

### P1 — Input unchanged

Với mọi input hợp lệ `x`:

```text
stateAfter(createSnapshot(x), x) = stateBefore(x)
```

Hàm tạo snapshot không được sửa input, kể cả khi một phần validate thất bại. Cần so **giá trị của các trường có ý nghĩa**, không chỉ so reference hoặc gọi `Object.is` trên object gốc.

### P2 — Independence from source

```text
s = createSnapshot(x)
mutate(x)              // Một thay đổi hợp lệ trên nguồn mutable.
observe(s) = observe(s trước mutate)
```

Đặc biệt sinh phép mutate cho **nested array**, **typed array**, **object con**, **thay đổi độ dài** và **thay toàn bộ phần tử**.

### P3 — Independence from consumer

```text
s = createSnapshot(x)
y = s.copyPayload()
mutate(y)
observe(s) = observe(s trước mutate)
```

Nếu API công bố read-only view thay vì copy, thuộc tính phải được phát biểu theo đúng chính sách: caller không được phép ghi; cần test rằng giao diện **không cấp đường ghi**. Không gọi một raw typed array mutable là read-only chỉ bằng chú thích.

### P4 — Functional equivalence

Với một hàm biến đổi thuần `f`:

```text
f(x) cho cùng giá trị logic => cùng kết quả logic.
x vẫn giữ nguyên sau f(x).
```

Nếu `f` trả một bản ghi mới nhưng tái sử dụng nested mutable array nguồn, kết quả có thể đúng ngay sau khi gọi mà sai sau một mutation tương lai; kết hợp P2/P3 mới phát hiện được.

### P5 — Failed operation must not publish partial output

Nếu gặp bản ghi sai ở phần tử cuối, API không được để lộ snapshot nửa hoàn tất hoặc sửa dữ liệu caller trước khi ném lỗi. Với một vòng **in-place** được cấp quyền ghi, hợp đồng có thể khác: nó cần quy định rollback hoặc cho phép cập nhật dở dang. Kiểm thử phải phản ánh **lời hứa thật** của API, không áp đặt immutability lên mọi thuật toán mutable.

## 14. Sinh dữ liệu và phép mutate để mở rộng độ bao phủ

Một chiến lược property-based testing có thể tạo **cây dữ liệu có kiểm soát** rồi áp dụng nhiều loại mutation:

```text
Kích thước events: 0, 1, 2, 7, 8, 9, 100, ranh giới tối đa
Số tag: 0, 1, nhiều
Byte payload: 0, 1, một slice ở offset khác 0, đầy giới hạn
Thời lượng: 0, giá trị dương lớn nhưng safe integer
Mutation:
  - thay field của event đầu/giữa/cuối
  - push/pop/splice mảng events/tags
  - ghi phần tử byte ở đầu/cuối
  - tạo subarray rồi ghi vào vùng chồng lấp
  - thay hẳn reference events hoặc payload
```

Đối với mỗi input, test:

1. Chụp **đối chứng độc lập** của các giá trị hợp lệ trước lời gọi.
2. Tạo snapshot, kiểm tra đúng giá trị và không sửa nguồn.
3. Áp dụng một hoặc nhiều mutation lên nguồn.
4. Kiểm tra snapshot cũ giữ nguyên.
5. Thử mutation trên output và buffer được trả từ API; kiểm tra không rò.
6. Khi thất bại, ghi **seed và chuỗi thao tác** để tái hiện chính xác.

**Không dùng randomness không kiểm soát làm test duy nhất.** Property-testing framework có thể sinh và *shrink* ví dụ phản chứng, nhưng test ranh giới cố định vẫn cần thiết, đặc biệt với aliasing, vì một lỗi ở `N = 0`, `N = 1` hay subarray lệch offset có thể không xuất hiện thường xuyên trong random data.

### Mutation testing của chính bộ kiểm thử

Ta có thể cố ý cài những lỗi nhỏ vào code để kiểm tra test có phát hiện:

- Bỏ `Uint8Array.from(input.payload)`, thay bằng `const ownedBytes = input.payload`.
- Bỏ `[...row.tags]`, dùng `row.tags` trực tiếp.
- Bỏ `Object.freeze(ownedEvents)`.
- Trả thẳng `ownedBytes` trong `copyPayload`.
- Tái sử dụng `input.events` làm mảng kết quả.

Nếu test suite **vẫn xanh** sau những thay đổi đó, nghĩa là kiểm thử chưa bao phủ hợp đồng quan trọng. Khi mutation testing, không phải mọi thay đổi mã là một lỗi quan sát được; mục tiêu là kiểm tra những biến đổi đã được thiết kế để vi phạm **thuộc tính cụ thể**, không đo chất lượng chỉ bằng một phần trăm số “mutant bị diệt”.

## 15. Java/JVM: `final`, record và defensive copy

Trên Java, `final` ngăn gán lại một biến/field nhưng không làm object mà nó trỏ tới bất biến:

```java
final byte[] raw = {1, 2, 3};
raw[0] = 99; // Hợp lệ dù raw là final.
```

`record` giúp khai báo dữ liệu ngắn gọn và các field component là `final`, nhưng **record có component kiểu mảng vẫn có thể lộ alias** nếu không sao chép:

```java
record UnsafePacket(byte[] payload) {}

byte[] bytes = {1, 2, 3};
UnsafePacket p = new UnsafePacket(bytes);
bytes[0] = 99;
System.out.println(p.payload()[0]); // 99
```

Một record an toàn hơn phải **copy-in và copy-out**.

### Ví dụ Java 17 chạy độc lập

Lưu toàn bộ đoạn vào `DefensiveCopyDemo.java`:

```java
import java.util.Arrays;
import java.util.Objects;

public final class DefensiveCopyDemo {
    record Packet(byte[] payload) {
        Packet {
            Objects.requireNonNull(payload, "payload");
            payload = payload.clone(); // Bản sao nhận vào.
        }

        @Override
        public byte[] payload() {
            return payload.clone();    // Bản sao trả ra.
        }

        int size() {
            return payload.length;     // Không clone chỉ để đếm.
        }
    }

    public static void main(String[] args) {
        byte[] original = {1, 2, 3};
        Packet packet = new Packet(original);

        original[0] = 99;               // Sửa source.
        if (packet.payload()[0] != 1) {
            throw new AssertionError("Copy-in thất bại");
        }

        byte[] returned = packet.payload();
        returned[1] = 77;               // Sửa output.
        if (!Arrays.equals(packet.payload(), new byte[] {1, 2, 3})) {
            throw new AssertionError("Copy-out thất bại");
        }

        System.out.println(packet.size()); // 3
        System.out.println(Arrays.toString(packet.payload()));
        // [1, 2, 3]
    }
}
```

Với JDK 17:

```text
javac DefensiveCopyDemo.java
java DefensiveCopyDemo
```

Trong record, accessor `payload()` được ghi đè để trả **bản sao**. Việc khai báo `private final byte[]` theo kiểu class thông thường cũng cần cùng chính sách nếu caller có thể sửa buffer.

Hai điểm cần biết:

- `List.copyOf(...)` và `Collections.unmodifiableList(...)` giúp kiểm soát **các thao tác trên cấu trúc danh sách**, nhưng không làm element mutable tự trở thành bất biến. `List.copyOf` tạo danh sách không sửa được theo hợp đồng; nếu element là `byte[]`, mảng đó vẫn có thể bị sửa qua alias.
- Record chứa mảng không tự có **equality theo nội dung phần tử**: phép `equals` được sinh của record dùng quy tắc so sánh component, mảng so theo identity. Nếu bài toán cần equality theo nội dung `byte[]`, phải định nghĩa `equals/hashCode` phù hợp; không dùng mỗi `record` rồi giả định hai payload giống byte sẽ bằng nhau.

Nếu dữ liệu rất lớn, copy mỗi lần getter có thể quá đắt. Khi đó, hãy cân nhắc **thiết kế quyền sở hữu vùng nhớ hoặc API xử lý theo callback** thay vì trả mảng mutable; nhưng phải đánh đổi rõ giữa hiệu năng và khả năng ngăn sửa ngoài ý muốn.

## 16. Structural sharing: không phải mọi chia sẻ tham chiếu đều sai

Trong cấu trúc dữ liệu bất biến/persistent, hai phiên bản có thể **cùng trỏ tới những node không thay đổi**:

```text
Snapshot v1 ──> Root v1 ──> Node A (bất biến)
                      └──> Node B (bất biến)

Snapshot v2 ──> Root v2 ──> Node A (chia sẻ an toàn)
                      └──> Node B' (node mới)
```

**Structural sharing** giảm lượng dữ liệu phải copy khi chỉ sửa một phần nhỏ. Điều kiện cốt lõi là các node **được chia sẻ thật sự không thể bị mutate qua bất kỳ alias nào** sau khi công bố. Nếu một mảng bên trong `Node A` vẫn mutable và được lộ ra, cả v1 và v2 có thể đổi cùng lúc.

Ví dụ copy-on-write trên array:

```js
const before = Object.freeze([10, 20, 30]);
const after = Object.freeze([
  before[0], 99, before[2],
]);
console.log(before); // [10, 20, 30]
console.log(after);  // [10, 99, 30]
```

Với phần tử nguyên thủy, cách làm đơn giản. Với phần tử là nested object, việc copy mảng ngoài **chưa đủ** nếu nested object có thể bị sửa. Cần biết node nào có thể được chia sẻ an toàn và node nào phải được copy.

### Hai bất biến cần kiểm chứng

1. **Old-version stability:** sau khi tạo v2, tất cả phép đọc qua v1 vẫn cho giá trị v1 đã công bố.
2. **Changed-path isolation:** mutation dùng để tạo v2 không ghi trực tiếp vào node của v1. Nếu có một builder mutable, nó phải cấp quyền ghi độc quyền và **không tái sử dụng node đã công bố theo kiểu mutable**.

Thêm phép kiểm thử qua nhiều phiên bản liên tiếp và thao tác thay đổi ở độ sâu khác nhau; lỗi thường xuất hiện ở bước chỉ clone một cấp rồi tái sử dụng reference sâu hơn.

## 17. Dữ liệu bất biến và xử lý đồng thời

Hai reader cùng đọc một snapshot thật sự bất biến thường không cần khóa chỉ để bảo vệ **giá trị đã công bố**. Nhưng nhiều worker **ghi** thì phải có quyền sở hữu, atomics hoặc cơ chế đồng bộ phù hợp.

| Tình huống | Có thể an toàn với hợp đồng nào? | Rủi ro |
| --- | --- | --- |
| Hai worker đọc cùng snapshot immutable | Không có đường ghi tới dữ liệu đã công bố | Có thể đọc song song |
| Một worker ghi buffer riêng, nhiều worker đọc snapshot cũ | Double buffering và công bố sau đồng bộ | Reader thấy dữ liệu cũ ổn định |
| Hai worker ghi hai khoảng không chồng nhau của một typed array | Quyền sở hữu khoảng, ranh giới pha và đồng bộ công bố | False sharing/ordering vẫn có thể ảnh hưởng |
| Một worker sửa ArrayBuffer khi worker khác đang đọc | Giao thức đồng bộ xác định bản dữ liệu nhất quán | Reader có thể thấy hỗn hợp cũ/mới |
| Nhiều worker sửa cùng accumulator `Map` | Phải có chủ sở hữu duy nhất hoặc primitive đồng bộ | Data race, mất cập nhật |
| Reader đọc một mảng nhiều phần tử qua `Atomics` | Một giao thức snapshot toàn bộ batch | Atomic từng phần tử **không** là snapshot nguyên tử của cả mảng |

**SharedArrayBuffer** cho phép những typed-array view từ nhiều worker chia sẻ cùng byte. Sao chép từ vùng shared trong khi writer còn ghi có thể tạo ảnh chụp **không nhất quán**, dù buffer copy cuối cùng độc lập. Cần đóng pha ghi bằng barrier, handoff quyền sở hữu, versioning có đồng bộ đúng hoặc giao thức snapshot do nền tảng hỗ trợ.

Không được dựa vào `Object.freeze` để bảo đảm **thread safety** của một vùng shared memory. Ngược lại, nhiều worker cùng chỉ đọc `SharedArrayBuffer` sau khi quá trình ghi đã hoàn tất và được công bố đúng cách có thể có lợi vì tránh copy lớn.

## 18. ECS, SoA và SIMD: test quyền sở hữu nhiều cột

Trong **Entity Component System**, system Movement có thể đọc `Velocity` và ghi `Position`. Một cách lưu theo cột:

```text
entityId[] :   E1   E2   E3   E4 ...
posX[]     :  1.0  2.0  3.0  4.0 ...
velX[]     :  0.1  0.2  0.3  0.4 ...
                cùng chỉ số i
```

Trong một pha tính, quyền ghi vào `posX` có thể thuộc **duy nhất system Movement**. Sau khi pha kết thúc, renderer nhận **snapshot ổn định** hoặc dữ liệu phiên bản đã được công bố. Đây là sự kết hợp giữa **mutable nội bộ có kiểm soát** và **immutable tại ranh giới pha**.

Một lỗi aliasing điển hình:

```js
const xBefore = world.posX; // Chỉ tạo alias, không tạo snapshot.
movementUpdate(world.posX, world.velX);
// xBefore cũng thấy các giá trị mới.
```

Nếu cần so sánh trước/sau, phải làm một bản sao theo hợp đồng:

```js
const xBefore = Float32Array.from(world.posX);
movementUpdate(world.posX, world.velX);
// xBefore không đổi khi posX được cập nhật.
```

Lưu ý `Float32Array` có độ chính xác float32; so số thực cần xét sai số và ngữ nghĩa FMA khi đổi thuật toán scalar/SIMD. Nhưng **sao chép trước** chỉ giải quyết aliasing, không tự chứng minh Movement tính đúng.

### Các bất biến ECS cần test

- **Cùng hàng:** `posX[i]` và `velX[i]` phải thuộc cùng entity, không chỉ vì hai mảng có cùng độ dài.
- **Không dùng index cũ:** nếu sparse set hoặc archetype chunk `swap-remove`/di chuyển entity, vị trí dense có thể đổi.
- **Handle có thế hệ:** một ID/index được tái sử dụng không được làm handle cũ trỏ nhầm tới entity mới.
- **Không mutate snapshot đang đọc:** renderer không thấy nửa frame cũ, nửa frame mới nếu hợp đồng đòi snapshot nhất quán.
- **Quyền ghi theo system/worker:** hai system không cập nhật cùng component mà không có thứ tự/đồng bộ đã định.
- **Không rò view tới pooled buffer:** nếu một chunk được tái sử dụng cho entity khác, snapshot cũ không được âm thầm đổi nội dung.

Với vòng SIMD, layout đồng nhất và truy cập liên tiếp giúp khả năng vector hóa, nhưng **SIMD không sửa lỗi aliasing**. Ngược lại, ghi vector lên một vùng chồng lấp có thể làm thay đổi dữ liệu mà lượt sau cần đọc. Cần test tính độc lập của các vòng lặp và alias của input/output trước khi tối ưu.

## 19. Xử lý theo lô, buffer pooling và vòng đời snapshot

Đối với pipeline **đọc → validate → transform → ghi**, cách giảm cấp phát thường là **tái sử dụng batch buffer**. Điều này có thể tạo lỗi nếu consumer vẫn còn giữ tham chiếu:

```text
Producer: fill buffer A với batch 1
Consumer: giữ view của buffer A làm "snapshot batch 1"
Producer: clear/fill lại buffer A với batch 2
Consumer: đọc batch 1 nhưng nhận byte của batch 2  ← LỖI
```

Một trong những hợp đồng có thể chọn:

1. **Copy khi công bố:** producer tạo một snapshot độc lập rồi được quyền tái sử dụng buffer gốc.
2. **Chuyển quyền sở hữu:** producer bàn giao buffer cho consumer; chỉ khi consumer release/ACK mới được trả buffer vào pool.
3. **Reference counting/lease:** buffer chỉ được tái sử dụng sau khi mọi consumer đã trả lease, với giao thức đồng bộ rõ ràng.
4. **Double/triple buffering:** producer ghi vùng mới, reader đọc vùng cũ; chuyển con trỏ công bố tại một ranh giới an toàn.

Không được dùng **view** có vẻ read-only như `subarray` hoặc `ByteBuffer.asReadOnlyBuffer()` rồi coi nó là bản sao bất biến: view có thể **không cho consumer ghi qua view**, nhưng owner của backing vẫn có thể thay đổi dữ liệu. Chúng bảo vệ một **hướng ghi**, không mặc nhiên bảo vệ **sự ổn định của dữ liệu được đọc**.

### Ba bài test vòng đời quan trọng

- **Reuse test:** giữ snapshot của batch 1, tái sử dụng buffer cho batch 2, kiểm tra snapshot 1 không đổi.
- **Cancellation test:** hủy consumer giữa chừng; buffer không được trả pool quá sớm nếu consumer khác vẫn dùng.
- **Retention test:** sau khi consumer kết thúc, registry/queue không được giữ hàng nghìn snapshot cũ không có lý do; clone để bất biến nhưng giữ vô hạn vẫn có thể gây memory retention.

Tính bất biến và quản lý bộ nhớ không đối nghịch, nhưng cần thiết kế cùng nhau: **sao chép quá nhiều** làm tăng GC/bandwidth, còn **chia sẻ sai** phá tính đúng. Phép đo chỉ có giá trị sau khi mọi hợp đồng đều được kiểm chứng.

## 20. Đo hiệu năng mà không làm yếu bộ kiểm thử

Không tối ưu bằng cách bỏ copy hoặc freeze chỉ vì một microbenchmark cho thấy nó tốn thời gian. Hãy tách các khoản chi phí:

| Biến thể | Quy tắc dữ liệu | Điều cần đo | Rủi ro |
| --- | --- | --- | --- |
| Copy-in + copy-out | Bảo vệ snapshot khỏi mọi alias công khai | Byte copy, cấp phát, GC | Chi phí cao khi payload lớn và accessor được gọi thường |
| Copy-in + đọc qua API thao tác | Buffer private, không công bố raw view | API overhead, cache locality | Cần API đủ khả năng cho workload |
| Ownership transfer | Không copy sau khi bàn giao | Latency, throughput, thời gian giữ buffer | Phải enforce không sử dụng lại buffer ở owner cũ |
| Immutable/persistent structure | Chia sẻ node không thể sửa | Allocation theo đường thay đổi, retained snapshots | Giữ phiên bản cũ lâu làm tăng memory |
| Buffer pooling | Tái sử dụng vùng nhớ | Peak RSS/heap, GC, số buffer đang cho thuê | Reuse quá sớm gây alias/stale data |
| In-place có một owner | Một worker được ghi trong pha | Thông lượng vòng nóng, locality/SIMD | Cần snapshot/đồng bộ trước khi reader truy cập |

Các chỉ số hữu ích: `bytes copied/request`, `allocations/s`, GC pause, peak heap/RSS, số buffer đang thuê, số snapshot đang giữ, throughput, p95 latency và tỷ lệ lỗi contract tests.

**Lưu ý về phép đo:** `Object.freeze` không tạo một bản sao; clone mới làm tăng chi phí theo lượng dữ liệu được copy. Nếu benchmark phiên bản có copy và phiên bản trả alias mà không xác định khác biệt hợp đồng, đó **không phải hai triển khai thay thế tương đương**. Phép so tốc độ chỉ có ý nghĩa nếu cả hai đáp ứng cùng yêu cầu bảo toàn dữ liệu, hoặc điều kiện quyền sở hữu đã được thay đổi và được công bố rõ.

## 21. Ma trận kiểm thử cho một API dữ liệu bất biến

| Loại kiểm thử | Đầu vào/hành động | Bất biến cần xác minh |
| --- | --- | --- |
| Đầu vào rỗng | 0 event, payload 0 byte | Snapshot hợp lệ và không tạo alias |
| Nested object | Metadata/tag lồng nhiều tầng | Không có đường sửa dữ liệu đã công bố |
| Thay field đầu vào | Sửa trực tiếp sau khi tạo snapshot | Snapshot giữ giá trị cũ |
| Thay array đầu vào | Push/splice/sort | Snapshot giữ tập phần tử và thứ tự cũ |
| Byte view | `subarray`, `Buffer.slice` | Không lộ reference tới backing cần bảo vệ |
| Kết quả trả về | Thử sửa field/array của snapshot | Mutation bị từ chối hoặc không ảnh hưởng nội bộ |
| Accessor trả buffer | Sửa copy lần 1, đọc lần 2 | Bản đọc lần 2 vẫn là dữ liệu gốc |
| `Map`, `Date` | Gọi mutator sau khi freeze object vỏ | Biết giới hạn và chọn biểu diễn an toàn |
| Nguồn không tin cậy | Sai kiểu, sai miền, getter/proxy | Chỉ chấp nhận trong phạm vi schema và trust boundary |
| Lỗi validate muộn | Phần tử cuối sai | Không làm input đổi hoặc lộ snapshot dở dang |
| Chuỗi snapshot | Tạo v1, v2, v3 | Old-version stability |
| Shared buffer | Writer ghi trong lúc reader chụp | Có giao thức snapshot/ownership đúng |
| ECS structural change | Xóa/di chuyển entity | Không dùng dense index/handle cũ để đọc nhầm |
| Batch pool reuse | Tái dùng vùng nhớ cũ | Snapshot đã công bố không đổi |
| Hủy/retry | Job dừng giữa chừng rồi chạy lại | Không trả buffer pool quá sớm, không giữ snapshot vô hạn |
| Tối ưu layout/SIMD | Thay AoS→SoA, scalar→vector | Kết quả tương đương, input contract vẫn đúng |

**Một test tốt phải có khả năng thất bại trước lỗi đã định**. Đừng chỉ kiểm `Object.isFrozen(snapshot)`: object ngoài có thể frozen trong khi mọi nested buffer vẫn mutable. Hãy kiểm **hành vi quan sát được** sau khi cố gắng sửa dữ liệu bằng các đường tham chiếu thực tế.

## 22. Những sai lầm thường gặp

1. **Đánh đồng `const` và immutable:** binding không đổi nhưng array/object vẫn sửa được.
2. **Tin `Readonly<T>` bảo vệ runtime:** TypeScript chỉ kiểm tra kiểu tại compile time.
3. **Chỉ freeze object ngoài:** nested object/array còn sửa được qua alias.
4. **Sao chép bằng spread rồi gọi đó là deep copy:** nested reference vẫn chia sẻ.
5. **Dùng `Array.slice()` để copy list of objects rồi coi phần tử độc lập:** mảng mới nhưng element cũ.
6. **Giả định `Buffer.slice` của Node.js tạo byte copy:** đó là view chia sẻ backing.
7. **Trả `Uint8Array.subarray` làm “snapshot”:** caller có thể sửa và owner có thể ghi đè backing.
8. **Cố `Object.freeze` typed array có phần tử để khóa byte:** thường ném TypeError; freeze wrapper cũng không bảo vệ byte.
9. **Đóng băng `Map` hoặc `Date` rồi tin internal state bất biến:** các phương thức mutator vẫn hoạt động.
10. **Dùng đối chứng `before = source`:** hai biến cùng tham chiếu; mutation làm cả hai cùng đổi.
11. **Chỉ kiểm giá trị ngay sau khi hàm trả về:** aliasing thường chỉ lộ ra sau mutation tiếp theo.
12. **Chỉ thử một chiều:** cần test cả sửa nguồn sau copy-in và sửa kết quả qua copy-out.
13. **Coi record Java và field `final` là deep immutable:** mảng component vẫn mutable nếu không copy.
14. **Dùng `List.copyOf` rồi tin mọi phần tử bất biến:** đó là kiểm soát list, không kiểm soát object bên trong.
15. **Coi `structuredClone` là lời giải cho mọi object:** resource, transfer, type và prototype có giới hạn.
16. **Chia sẻ cấu trúc persistent nhưng để lộ node mutable:** một mutation có thể đổi nhiều phiên bản.
17. **Tái sử dụng pooled buffer trước khi consumer trả quyền sở hữu:** dữ liệu cũ bị thay bằng batch mới.
18. **Đọc SharedArrayBuffer trong lúc writer ghi và gọi đó là snapshot:** không có ranh giới đồng bộ, bản đọc có thể không nhất quán.
19. **Chỉ test `Object.isFrozen` hoặc `===`:** không chứng minh dữ liệu nested và buffer ổn định.
20. **Cho rằng SIMD/vòng lặp nhanh hơn bù được lỗi aliasing:** phép tính rất nhanh vẫn có thể trả kết quả sai.
21. **Copy mọi thứ vô hạn để đạt immutable:** tăng cấp phát, GC, bandwidth và retention; nên thiết kế ownership phù hợp.

## 23. Bài tập vận dụng

Một hệ thống phân tích học tập xử lý **5 triệu sự kiện/ngày**. Dữ liệu được nhận theo từng batch, mỗi batch có `eventId`, `durationMs`, các tag, payload byte và những cột số phục vụ dashboard. Một số worker tính song song, còn dashboard cần đọc một snapshot nhất quán. Để giảm GC, nhóm muốn tái sử dụng `ArrayBuffer` từ pool sau khi hoàn tất từng batch.

1. Vẽ đồ thị tham chiếu cho `request → events[] → event.tags[]` và `request → bytes → ArrayBuffer`. Ghi rõ alias nào có thể làm snapshot thay đổi.
2. Phân biệt **binding const**, `Readonly<T>`, `Object.freeze`, deep immutability và exclusive ownership. Cho một ví dụ mà mỗi biện pháp riêng lẻ không đủ.
3. Viết một phiên bản `createSnapshot` **không** bảo vệ nested `tags`, rồi tạo test nguồn thay đổi sau khi gọi. Sau đó sửa bằng copy-in và freeze có chủ đích.
4. Dùng `Uint8Array.subarray` và `Buffer.slice` để tái hiện việc ghi qua view gây thay đổi buffer nguồn. Viết bản sửa bằng copy byte độc lập.
5. Thêm trường `metadata: { source: string, flags: string[] }` vào schema. Cập nhật cả **code copy-in** và **test mutation sâu** để không rò nested alias.
6. Viết bốn properties: không sửa input, độc lập với source, độc lập với consumer và giữ ổn định giữa các phiên bản. Mô tả cách sinh dữ liệu ranh giới và phép mutate.
7. Đổi API từ copy-out sang **ownership transfer**. Viết hợp đồng: thời điểm chuyển quyền, caller cũ không được làm gì nữa, consumer hoàn thành lúc nào và pool được tái sử dụng ra sao.
8. Với `Map` và `Date`, chứng minh `Object.freeze` không khóa state nội bộ. Thiết kế API chỉ trả dữ liệu nguyên thủy/copy hoặc facade đọc.
9. Thiết kế test Java 17 cho `record Packet(byte[] payload)`: mutate mảng nguồn, mutate accessor result, kiểm tra payload còn ổn định.
10. Trong ECS, nếu renderer giữ view tới `posX[]` cũ và Movement cập nhật in-place, hãy đề xuất **double buffering** hoặc snapshot copy. Kiểm tra cùng hàng entity và handle generation sau swap-remove.
11. Một worker bị hủy khi còn giữ lease trên buffer pool. Viết quy tắc release để buffer không bị trả sớm; mô tả test khi có hai consumer.
12. Đề xuất benchmark ba phương án **copy**, **shared immutable**, **transfer ownership** trên cùng workload. Đo byte copy, heap/RSS, GC, p95 latency, throughput và kiểm thử đúng trước khi so tốc độ.

**Tự kiểm tra:** một test bất biến mạnh phải vượt qua tình huống **caller sửa input**, **consumer sửa output**, **buffer được tái sử dụng**, và **nhiều phiên bản cùng tồn tại**. Nếu chỉ gọi `Object.freeze(snapshot)` rồi kiểm `Object.isFrozen(snapshot)`, test chưa nói được điều gì về những nested array, Map, Date hoặc byte view bên dưới.

**Ghi nhớ:** tính bất biến là **một hợp đồng về giá trị quan sát được và vòng đời quyền ghi**, không phải một từ khóa. Hãy vẽ đồ thị aliasing, sao chép hoặc chuyển quyền sở hữu đúng chỗ, không để lộ buffer mutable không kiểm soát và kiểm thử bằng cách **chủ động sửa dữ liệu qua mọi tham chiếu có thể truy cập**. Trong batch, ECS, SoA và SIMD, buffer có thể mutable trong pha tính, nhưng snapshot đã công bố phải ổn định theo hợp đồng. Chỉ tối ưu hiệu năng sau khi các bất biến đó được kiểm chứng.
