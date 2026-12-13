# Thay một phần lưu trữ bằng mảng nguyên thủy hoặc bố trí theo cột

Một hệ thống đang vận hành thường không thể thay toàn bộ mô hình dữ liệu chỉ vì một phép quét mảng đang chậm. API vẫn nhận và trả các bản ghi cũ, cơ sở dữ liệu vẫn chứa lịch sử, những chức năng quản trị còn cần object đầy đủ, trong khi chỉ một số đường xử lý thường xuyên mới chịu áp lực về CPU, bộ nhớ hoặc Garbage Collection (GC). Trong trường hợp này, **thay một phần lưu trữ bằng mảng nguyên thủy hoặc bố trí theo cột** là một hướng chuyển đổi thiết kế thực dụng: cải thiện nơi cần tính cục bộ dữ liệu mà vẫn giữ được hợp đồng quan sát ở bên ngoài.

Theo tư duy **Data Oriented Programming (DOP)**, ta bắt đầu từ **hình dạng dữ liệu và thao tác thực tế**, sau đó chọn cách lưu trữ phù hợp. Một tập đối tượng (*Array of Structures — AoS*) thuận tiện để trao đổi dữ liệu; các cột số liên tiếp (*Structure of Arrays — SoA*) có thể thuận tiện hơn khi quét cùng một vài trường trên hàng triệu bản ghi; một phiên bản lai có thể giữ chuỗi và metadata bên ngoài các mảng nóng. Không có yêu cầu phải chuyển đổi mọi trường, mọi bảng hoặc mọi tầng cùng lúc.

Bài thuộc chương **Chuyển đổi thiết kế**, trình bày phương pháp di trú từng phần: xác định workload, giữ hợp đồng dữ liệu, chọn cột thích hợp, xây adapter, duy trì chỉ mục ID, xử lý null và số nguyên, cập nhật/xóa an toàn, thử tương đương hai đường xử lý, đo chi phí chuyển đổi và triển khai có khả năng quay lui. Ví dụ sử dụng tiến độ học tập trong TypeScript/JavaScript, có chương trình Node.js có thể chạy và liên hệ tới JVM, ECS, xử lý theo lô và SIMD.

> **Quy tắc thực hành:** Chuyển từ object sang mảng nguyên thủy là thay đổi **bố trí dữ liệu nội bộ**, không được âm thầm đổi ý nghĩa của bản ghi. Một thiết kế di trú tốt có thể thay thế một đường truy cập nóng trong khi reader, writer và API vẫn cùng hiểu đúng dữ liệu.

## 1. Tại sao chọn thay một phần thay vì viết lại toàn bộ?

Giả sử nền tảng học tập có hàng triệu bản ghi tiến độ. Các truy vấn khác nhau đọc những trường khác nhau:

| Đường xử lý | Những trường thường dùng | Đặc điểm |
|---|---|---|
| Trang chi tiết học viên | ID, tên, mô tả, bài học, trạng thái, thời gian | Đọc nhiều trường của ít bản ghi; object thuận tiện. |
| Dashboard đếm bài hoàn thành | Trạng thái, ID học viên/khóa học | Quét số lượng lớn; có thể tối ưu qua cột và chỉ mục. |
| Tổng hợp số giây học | `secondsSpent`, điều kiện chọn | Cần tải một vài cột số liên tiếp. |
| Đồng bộ tiến độ | ID, revision, thời điểm cập nhật, trạng thái | Cần hợp đồng cập nhật, thứ tự và tính nhất quán. |
| Xuất báo cáo | Nhiều trường, chuỗi, schema và phân quyền | Chuyển biểu diễn/serialize có thể chiếm chi phí đáng kể. |

Nếu hệ thống chỉ chậm ở bước **tính tổng trên nhiều bản ghi**, thay toàn bộ API từ object sang cột có thể tạo quá nhiều rủi ro. Thay vào đó:

1. Giữ **giao diện trao đổi** và mã nghiệp vụ không thuộc đường nóng.
2. Chọn vài trường có **độ rộng cố định** và được quét thường xuyên để đưa vào mảng nguyên thủy.
3. Giữ chuỗi, metadata hoặc dữ liệu thưa ở cấu trúc phụ.
4. Tạo một **adapter** để bên ngoài vẫn thấy bản ghi đúng schema.
5. Chỉ cắt chuyển đường đọc/ghi khi đã xác minh tính đúng và lợi ích đầu cuối.

Mục tiêu không phải “SoA luôn nhanh hơn AoS”, mà là **giảm chi phí ở đúng nơi**, trong giới hạn bộ nhớ, thời gian di trú và công sức bảo trì.

## 2. Tách hợp đồng logic khỏi cách đặt byte trong bộ nhớ

Một bản ghi tiến độ mẫu:

```ts
type Status = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  id: string;              // Khóa duy nhất, ổn định
  learnerId: string;       // Học viên
  lessonId: string;        // Bài học
  secondsSpent: number;    // Tổng giây học, số nguyên không âm
  status: Status;
  updatedAtMs: number | null; // Milliseconds từ Unix epoch UTC
}>;
```

Đây là **mô hình logic**, không phải cam kết rằng mọi hàng trong RAM phải là một object. Cùng một bản ghi có thể được hiện thực dưới các dạng:

```text
AoS (mỗi hàng là một object):
  [
    { id: A, learnerId: L1, secondsSpent: 120, status: in_progress },
    { id: B, learnerId: L2, secondsSpent: 300, status: completed }
  ]

SoA/hybrid (mỗi trường là một cột hoặc cấu trúc phụ):
  slot              0      1
  id                A      B
  secondsSpent     120    300
  statusCode         1      2
  learnerId         L1     L2
```

Nếu API vẫn trả `ProgressRow` với cùng ý nghĩa và cùng đơn vị, việc đổi cách bố trí *có thể* là thay đổi nội bộ. Nếu vô tình đổi `secondsSpent` từ giây sang mili giây, biến `null` thành `0` hoặc làm ID ở cột này lệch ID ở cột khác, đó là **thay đổi ngữ nghĩa**, không phải tối ưu nội bộ vô hại.

Một di trú cần giữ tối thiểu:

- **Danh tính:** một ID không được tự thay đổi khi phần tử chuyển vị trí.
- **Miền giá trị:** số nguyên không âm, giới hạn độ rộng và hành vi khi vượt miền.
- **Null/missing:** phân biệt “chưa có thời điểm” với thời điểm số `0`.
- **Trạng thái:** mã số bên trong phải ánh xạ đúng enum bên ngoài.
- **Thứ tự:** nếu API hứa trả theo thứ tự nào, adapter phải bảo toàn hoặc sắp xếp lại.
- **Phiên bản:** reader không được trộn cột từ hai snapshot khác nhau.

## 3. Khảo sát workload trước khi chọn cột

Không phải trường nào cũng đáng đổi sang mảng nguyên thủy. Hãy đo hoặc ghi nhận những truy vấn quan trọng:

| Câu hỏi | Vì sao cần biết |
|---|---|
| Trường nào được đọc nhiều lần trong vòng lặp? | Xác định *hot columns* có thể hưởng lợi từ truy cập liên tiếp. |
| Có bao nhiêu bản ghi mỗi lượt? | Dataset nhỏ có thể không đủ để bù chi phí adapter. |
| Đọc gần hết dữ liệu hay tìm vài ID? | Quét cột và lookup bằng index là hai kiểu công việc khác nhau. |
| Mỗi giây có bao nhiêu thêm, sửa, xóa? | Mảng liên tục có giá duy trì slot và dung lượng. |
| Có cần nhiều snapshot đồng thời không? | Mảng mutable đặt yêu cầu về ownership và công bố. |
| Dữ liệu gốc đã có dạng cột chưa? | Chuyển AoS → SoA mỗi request có thể đắt hơn phần tính toán. |
| Các phép tính có thể chia batch hoặc vectorize không? | Giúp quyết định SoA, AoSoA, SIMD hoặc ECS chunk. |

Một giả thuyết có thể kiểm chứng:

> Với một snapshot có một triệu bản ghi tiến độ và phép tính tổng giây được thực hiện nhiều lần, lưu sẵn `secondsSpent` cùng mã `status` trong các mảng nguyên thủy sẽ giảm chi phí quét/cấp phát so với việc duyệt object; lợi ích phải đủ lớn sau khi tính chi phí xây cột, đồng bộ cập nhật và tạo kết quả API.

Đây là **giả thuyết**, không phải kết luận. Nếu mỗi request chỉ quét một lần trên `ProgressRow[]` mới giải mã từ JSON, chi phí xây mảng có thể lấn át lợi ích. Phải so cả hai trường hợp.

## 4. Thiết kế lai: giữ metadata lạnh, chuyển trường nóng sang cột

Để giảm phạm vi thay đổi, ta có thể giữ:

- `Map<id, metadata>` chứa `learnerId` và `lessonId` là các chuỗi cần cho UI.
- `idBySlot[]` gắn một ID ổn định với mỗi vị trí vật lý.
- `slotById` để tra ID → vị trí trong O(1) trung bình.
- `Uint32Array secondsSpent` cho tổng giây.
- `Uint8Array statusCode` cho enum ba trạng thái.
- `Float64Array updatedAtMs` cho số mili giây **nguyên an toàn**.
- `Uint8Array hasUpdatedAt` để phân biệt thời điểm bị thiếu với thời điểm bằng 0.

```text
                               ID logic
                                  |
                 +----------------+----------------+
                 |                                 |
            slotById Map                     metadata Map
                 |                          ID -> learner, lesson
            slot vật lý
                 |
          +------+------+------+-------+
          |idBySlot|seconds|status|timestamp|
          +------+------+------+-------+
            slot 0   120      1    (null)
            slot 1   300      2    1760000000000
                       |
                  hasUpdatedAt[]
                    0     1
```

**Tại sao `Float64Array` cho timestamp?** JavaScript `number` biểu diễn chính xác số nguyên từ `-(2^53 - 1)` đến `2^53 - 1`. Một timestamp mili giây trong miền số nguyên an toàn có thể lưu đúng trong `Float64Array`. Nếu hợp đồng cần toàn bộ miền `u64`, không được ép một `bigint` tùy ý sang `number`: phải dùng `BigUint64Array` hoặc biểu diễn khác có bộ kiểm tra miền phù hợp.

**Tại sao `Uint32Array` cho giây?** Nó có payload **4 byte/phần tử** và miền `0..4.294.967.295`. Phần dữ liệu nào vượt miền phải bị từ chối hoặc dùng kiểu khác; không thể để phép gán vào `Uint32Array` âm thầm cắt phần cao của số.

## 5. Những lựa chọn kiểu số cần được quyết định trước

| Kiểu dữ liệu bên trong | Byte/phần tử | Phù hợp với | Rủi ro/đánh đổi |
|---|---:|---|---|
| `Uint8Array` | 1 | Cờ, trạng thái, validity bitmap dạng byte | Chỉ 0..255; cần quy ước mã trạng thái. |
| `Uint16Array` | 2 | Mã nhỏ, chỉ mục bảng từ điển vừa | Tràn miền khi số mã tăng. |
| `Uint32Array` | 4 | Bộ đếm, ID số không dấu vừa | Cắt/ép giá trị nếu thiếu validation trước khi ghi. |
| `Int32Array` | 4 | Số nguyên có dấu 32 bit | Không giữ được mọi số nguyên JS an toàn. |
| `Float32Array` | 4 | Tọa độ/đo lường chấp nhận sai số | Làm tròn giá trị trên 24 bit độ chính xác. |
| `Float64Array` | 8 | Số thực 64 bit, số nguyên an toàn JS | Không biểu diễn chính xác mọi số nguyên 64 bit. |
| `BigUint64Array` | 8 | Số nguyên không dấu 64 bit | Trả `bigint`; cần xử lý JSON và interoperability. |

Không chọn kiểu dựa trên payload nhỏ nhất mà chưa xem **ý nghĩa**. Ví dụ `Float32Array.of(16_777_217)[0]` là **16.777.216**, nên dùng `float32` cho ID hoặc bộ đếm chính xác có thể gây mất dữ liệu. Với timestamp, `0` là thời điểm Unix epoch chứ không phải giá trị “chưa biết”. Một **cột validity riêng** làm hợp đồng rõ hơn.

Số 4 byte, 8 byte ở đây là **payload phần tử**, chưa bao gồm `TypedArray` object, `ArrayBuffer`, ánh xạ ID, metadata, capacity dự phòng và overhead heap/runtime.

## 6. Hiện thực Node.js 20+: một kho cột có API bản ghi

Ví dụ sau viết bằng JavaScript ES module để có thể chạy trực tiếp với Node.js 20+, đồng thời dùng cách đặt tên gần với TypeScript. Đầu vào và đầu ra vẫn có **hình dạng `ProgressRow`**; phần lưu trữ bên trong là các mảng nguyên thủy kết hợp metadata.

**Hợp đồng của ví dụ**:

1. `id`, `learnerId` và `lessonId` là chuỗi khác rỗng.
2. `secondsSpent` là số nguyên an toàn, từ 0 đến `2^32 - 1`.
3. `status` thuộc một trong ba giá trị công bố.
4. `updatedAtMs` có mặt và là `null` hoặc số nguyên không âm an toàn.
5. `put(row)` chèn mới hoặc thay toàn bộ giá trị của một ID; `get(id)` trả **object mới**, không lộ buffer mutable.
6. `delete(id)` có thể đổi **vị trí vật lý** của dòng khác, nhưng không đổi ID logic.
7. Ví dụ vận hành **một writer đồng bộ**; không tự đảm bảo giao dịch bền vững hoặc an toàn đa luồng.

```js
// progress-columns.mjs — Node.js 20+
const STATUS_TO_CODE = Object.freeze({
  not_started: 0,
  in_progress: 1,
  completed: 2
});
const CODE_TO_STATUS = ["not_started", "in_progress", "completed"];
const MAX_U32 = 0xffff_ffff;

function checkRow(row) {
  if (row === null || typeof row !== "object" ||
      typeof row.id !== "string" || !row.id.trim() ||
      typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.lessonId !== "string" || !row.lessonId.trim() ||
      !Object.hasOwn(STATUS_TO_CODE, row.status) ||
      !Number.isSafeInteger(row.secondsSpent) ||
      row.secondsSpent < 0 || row.secondsSpent > MAX_U32 ||
      !Object.hasOwn(row, "updatedAtMs") ||
      (row.updatedAtMs !== null &&
       (!Number.isSafeInteger(row.updatedAtMs) ||
        row.updatedAtMs < 0))) {
    throw new TypeError("ProgressRow không thỏa hợp đồng");
  }
}

export class ProgressColumnStore {
  #idBySlot = [];                 // idBySlot[slot] -> ID
  #slotById = new Map();          // ID -> slot
  #metadata = new Map();          // ID -> { learnerId, lessonId }
  #seconds = new Uint32Array(4);
  #status = new Uint8Array(4);
  #updatedAt = new Float64Array(4);
  #hasUpdatedAt = new Uint8Array(4);

  get size() { return this.#idBySlot.length; }
  get capacity() { return this.#seconds.length; }

  #ensureCapacity(required) {
    if (required <= this.capacity) return;
    const nextSize = Math.max(required, this.capacity * 2);
    // Cấp phát tất cả buffer mới trước khi thay tham chiếu cũ.
    const seconds = new Uint32Array(nextSize);
    const status = new Uint8Array(nextSize);
    const updatedAt = new Float64Array(nextSize);
    const hasUpdatedAt = new Uint8Array(nextSize);
    seconds.set(this.#seconds);
    status.set(this.#status);
    updatedAt.set(this.#updatedAt);
    hasUpdatedAt.set(this.#hasUpdatedAt);
    this.#seconds = seconds;
    this.#status = status;
    this.#updatedAt = updatedAt;
    this.#hasUpdatedAt = hasUpdatedAt;
  }

  put(input) {
    checkRow(input); // Kiểm tra trước khi sửa bất kỳ cột nào.
    let slot = this.#slotById.get(input.id);
    if (slot === undefined) {
      slot = this.size;
      this.#ensureCapacity(slot + 1);
      this.#idBySlot.push(input.id);
      this.#slotById.set(input.id, slot);
    }
    // Metadata chỉ gồm chuỗi; không chia sẻ object đầu vào mutable.
    this.#metadata.set(input.id, Object.freeze({
      learnerId: input.learnerId,
      lessonId: input.lessonId
    }));
    this.#seconds[slot] = input.secondsSpent;
    this.#status[slot] = STATUS_TO_CODE[input.status];
    this.#hasUpdatedAt[slot] = input.updatedAtMs === null ? 0 : 1;
    this.#updatedAt[slot] = input.updatedAtMs ?? 0;
  }

  get(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return undefined;
    const meta = this.#metadata.get(id);
    if (meta === undefined) throw new Error("Metadata không nhất quán");
    return {
      id,
      learnerId: meta.learnerId,
      lessonId: meta.lessonId,
      secondsSpent: this.#seconds[slot],
      status: CODE_TO_STATUS[this.#status[slot]],
      updatedAtMs: this.#hasUpdatedAt[slot] === 0
        ? null : this.#updatedAt[slot]
    };
  }

  delete(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return false;
    const lastSlot = this.size - 1;
    if (slot !== lastSlot) {
      // Swap-and-pop: chuyển dòng cuối vào chỗ trống.
      const movedId = this.#idBySlot[lastSlot];
      this.#idBySlot[slot] = movedId;
      this.#seconds[slot] = this.#seconds[lastSlot];
      this.#status[slot] = this.#status[lastSlot];
      this.#updatedAt[slot] = this.#updatedAt[lastSlot];
      this.#hasUpdatedAt[slot] = this.#hasUpdatedAt[lastSlot];
      this.#slotById.set(movedId, slot);
    }
    this.#idBySlot.pop();
    this.#slotById.delete(id);
    this.#metadata.delete(id);
    return true;
  }

  totalSeconds() {
    let total = 0;
    for (let slot = 0; slot < this.size; slot++) {
      total += this.#seconds[slot];
      if (!Number.isSafeInteger(total)) {
        throw new RangeError("Tổng giây vượt miền number chính xác");
      }
    }
    return total;
  }

  countCompleted() {
    let count = 0;
    for (let slot = 0; slot < this.size; slot++) {
      if (this.#status[slot] === 2) count++;
    }
    return count;
  }

  // Tạo DTO; thứ tự hiện tại là thứ tự slot, KHÔNG hứa theo ID.
  toRows() {
    return this.#idBySlot.map(id => this.get(id));
  }

  verify() {
    if (this.#slotById.size !== this.size ||
        this.#metadata.size !== this.size) {
      throw new Error("Không khớp số ID hoặc metadata");
    }
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#slotById.get(id) !== slot ||
          !this.#metadata.has(id) ||
          this.#status[slot] > 2 ||
          this.#hasUpdatedAt[slot] > 1) {
        throw new Error("Dữ liệu cột không nhất quán tại slot " + slot);
      }
    }
  }
}
```

Một phần **lưu trữ nóng** đã chuyển sang mảng số, còn metadata string và tra cứu ID vẫn dùng Map/array. Không có yêu cầu phải chuyển tất cả chuỗi sang một bảng mã số ngay từ đầu. Trong hệ thống có hàng triệu bản ghi, có thể cân nhắc dictionary-encoding `learnerId` hoặc `courseId` ở giai đoạn sau, nhưng mỗi mã đó lại cần ánh xạ và quy tắc cập nhật riêng.

## 7. Kiểm tra sử dụng, cập nhật và xóa mà không làm sai ID

```js
// progress-columns.test.mjs — Node.js 20+
import test from "node:test";
import assert from "node:assert/strict";
import { ProgressColumnStore } from "./progress-columns.mjs";

const first = Object.freeze({
  id: "P-101", learnerId: "L-01", lessonId: "DOP-01",
  secondsSpent: 120, status: "in_progress", updatedAtMs: null
});
const second = Object.freeze({
  id: "P-102", learnerId: "L-01", lessonId: "DOP-02",
  secondsSpent: 300, status: "completed", updatedAtMs: 0
});
const third = Object.freeze({
  id: "P-103", learnerId: "L-02", lessonId: "DOP-01",
  secondsSpent: 180, status: "completed",
  updatedAtMs: 1760000000000
});

test("đọc lại đúng schema và phân biệt null với epoch 0", () => {
  const store = new ProgressColumnStore();
  store.put(first);
  store.put(second);
  store.put(third);
  assert.deepStrictEqual(store.get("P-101"), first);
  assert.deepStrictEqual(store.get("P-102"), second);
  assert.equal(store.totalSeconds(), 600);
  assert.equal(store.countCompleted(), 2);
  store.verify();
});

test("upsert, xóa giữa và sửa ID đang di chuyển", () => {
  const store = new ProgressColumnStore();
  for (const row of [first, second, third]) store.put(row);

  // Xóa ở giữa: P-103 chuyển từ slot 2 sang slot 1.
  assert.equal(store.delete("P-102"), true);
  assert.equal(store.delete("P-102"), false);
  assert.equal(store.get("P-102"), undefined);
  assert.deepStrictEqual(store.get("P-103"), third);

  // Sửa theo ID logic, không giữ slot vật lý cũ.
  store.put({
    ...third, status: "in_progress", secondsSpent: 200
  });
  assert.equal(store.get("P-103").secondsSpent, 200);
  assert.equal(store.countCompleted(), 0);
  store.verify();
});

test("không nhận số vượt u32 hoặc giá trị thiếu", () => {
  const store = new ProgressColumnStore();
  assert.throws(() => store.put({
    ...first, secondsSpent: 4_294_967_296
  }));
  assert.throws(() => store.put({
    ...first, status: "finished"
  }));
  assert.throws(() => store.put({
    ...first, updatedAtMs: undefined
  }));
  assert.equal(store.size, 0);
  assert.equal(first.secondsSpent, 120);
});
```

Chạy từ thư mục chứa hai file ví dụ:

```text
node --test progress-columns.test.mjs
```

Kiểm thử quan trọng nhất trong thiết kế mảng cột không chỉ là giá trị số, mà còn là **khớp ID sau thao tác thay đổi cấu trúc**. Trong `delete()`, swap-and-pop chuyển phần tử cuối vào vị trí bị xóa và sửa `slotById` cho ID vừa di chuyển. Nếu bỏ cập nhật đó, `get(id)` có thể đọc hàng khác dù tất cả cột đều có kiểu dữ liệu hợp lệ.

**Phạm vi ví dụ:** kiểm thử các đường thành công và lỗi nghiệp vụ bình thường. Không coi nó là bộ lưu trữ giao dịch bền vững: hết bộ nhớ bất ngờ ở giữa thao tác, crash, nhiều writer hoặc việc công bố buffer cho worker khác vẫn đòi thiết kế chặt hơn. Đối với hệ thống sản xuất, có thể cần transaction log, staging snapshot hoặc lớp persistence đảm bảo atomicity.

## 8. Bất biến của bộ lưu trữ lai

Một kho cột chỉ đúng khi nhiều quan hệ đồng thời được giữ:

1. `0 <= size <= capacity`, và mọi cột số có khả năng chứa ít nhất `size` phần tử.
2. Mọi `slot` trong `[0, size)` có đúng **một ID logic**.
3. `slotById.get(idBySlot[slot]) === slot`, kể cả sau swap-and-pop.
4. `metadata` có entry cho đúng các ID đang sống, không có ID mồ côi.
5. Mã `status` nằm trong tập `0, 1, 2`; cờ timestamp chỉ nhận `0` hoặc `1`.
6. Khi `hasUpdatedAt=0`, reader trả `null` dù payload ở cột số là `0`.
7. Khi snapshot đã công bố, reader không quan sát **metadata và cột số của các phiên bản khác nhau**.

```text
Sai:
  idBySlot[2] = P-103
  slotById[P-103] = 1
  seconds[2] = 180

Đúng:
  idBySlot[slot] <-> slotById[id] tương ứng một-một
  mọi cột ở cùng slot cùng thuộc một bản ghi logic
```

`verify()` phù hợp cho test, kiểm tra sau import hoặc kiểm tra debug. Vì hàm duyệt toàn bộ các slot, **không nên chạy O(n) sau từng cập nhật nhỏ** trong đường nóng mà không tính chi phí. Một thiết kế có thể dùng assertions cục bộ cho đường ghi và kiểm tra đầy đủ theo lịch riêng.

## 9. Chiến lược tăng capacity và xóa trong mảng liên tục

`TypedArray` có độ dài cố định; để tăng số slot, ví dụ tạo buffer lớn hơn và sao chép dữ liệu cũ. Nếu mỗi lần chèn đều tạo mảng có `n+1` phần tử, tổng chi phí copy sau n lần chèn có thể lên đến **O(n²)**. Vì vậy, ví dụ tăng capacity **theo cấp số nhân**:

```text
size:       1   2   3   4   5 ...  8   9 ...
capacity:   4   4   4   4   8 ...  8  16 ...
```

Với chiến lược nhân đôi, chi phí copy do **mở rộng dung lượng** được phân bổ trung bình (*amortized*) thành O(1) mỗi lần thêm, dù **lần mở rộng riêng lẻ** vẫn tốn O(n). Tốc độ và bộ nhớ đỉnh phải tính cả thời điểm **buffer cũ và mới cùng tồn tại**.

Xóa bằng **swap-and-pop** có chi phí di chuyển cột O(1) với số cột cố định, nhưng **không bảo toàn thứ tự slot**. Nếu API yêu cầu thứ tự theo `id` hoặc thời gian, phải sắp xếp hay duy trì chỉ mục thứ tự riêng. Nếu thiết kế cần slot ổn định vì hệ khác lưu index vật lý, có thể dùng **tombstone/free list** thay vì swap; nhưng cách đó gây lỗ trống, yêu cầu compaction và kiểm tra generation.

**Lựa chọn không có lợi miễn phí:** dense array quét nhanh hơn một số cấu trúc thưa, nhưng add/delete và mapping có chi phí. Đường xử lý thực tế quyết định cách quản lý slot thích hợp.

## 10. Tách payload và overhead: tính bộ nhớ đúng cách

Trong ví dụ, mỗi slot có bốn cột nguyên thủy:

| Cột | Kiểu | Payload/slot |
|---|---|---:|
| `secondsSpent` | `Uint32Array` | 4 byte |
| `statusCode` | `Uint8Array` | 1 byte |
| `updatedAtMs` | `Float64Array` | 8 byte |
| `hasUpdatedAt` | `Uint8Array` | 1 byte |
| **Tổng payload theo capacity** | | **14 byte/slot** |

Một triệu slot được cấp phát đúng bằng số hàng cần **14.000.000 byte payload**, xấp xỉ **13,35 MiB**. Nếu capacity là 1.048.576, payload buffer của các cột là `1.048.576 × 14 = 14.680.064 byte`. Đó chưa phải tổng bộ nhớ ứng dụng:

- `idBySlot[]` chứa các tham chiếu tới chuỗi ID.
- `slotById` và `metadata` có entry, bảng băm, object và chuỗi.
- `TypedArray`/`ArrayBuffer` có overhead runtime, alignment và cấp phát nội bộ.
- Bản gốc AoS có thể **vẫn được giữ** trong thời gian đối chiếu.
- Trong lúc mở rộng capacity, **cả buffer cũ và mới** cùng tồn tại.
- GC, heap fragmentation và cache có đặc tính riêng.

Vì thế, “SoA tốn 14 byte/hàng” chỉ chính xác với **payload của bốn cột nêu trên**. Không được dùng nó để kết luận RSS của toàn ứng dụng chỉ tăng 14 MiB trên một triệu bản ghi.

## 11. Tối ưu quét cột nào, giữ metadata ở đâu?

Phép tổng hợp **toàn bộ** `secondsSpent` hoặc đếm toàn bộ trạng thái `completed` chỉ cần đi qua cột số, không phải dereference metadata mỗi dòng. Đó là đường nóng có thể hưởng lợi từ locality.

Ngược lại, “tính tổng giây cho một học viên” trong ví dụ cần biết `learnerId`. Nếu mỗi slot phải gọi `metadata.get(id)`, chi phí tra Map và đọc chuỗi có thể **lấn át** lợi ích từ mảng `secondsSpent`. Có ba lựa chọn:

1. **Giữ Map hoặc chỉ mục theo học viên** khi truy vấn lookup theo ID chiếm ưu thế.
2. **Dictionary encode `learnerId` thành `Uint32Array learnerCode`** nếu lọc theo học viên xuất hiện nhiều trong batch; duy trì mapping chuỗi ↔ code và kiểm tra khả năng tràn mã.
3. **Phân vùng/chunk dữ liệu theo học viên hoặc khóa học** khi cần quét một nhóm liên tiếp; đổi lại insert/delete và đổi nhóm sẽ tốn chi phí di chuyển.

Đây là lý do bài học nói **thay một phần lưu trữ**: đôi khi chuyển đúng **hai cột số** là đủ; di trú toàn bộ metadata có thể tạo thêm phức tạp mà không tăng hiệu năng.

## 12. Mô hình chi phí: xây một lần, quét bao nhiêu lần?

Gọi:

- `C_convert`: chi phí chuyển từ AoS sang vùng cột.
- `T_A`: thời gian một lượt quét trên AoS.
- `T_S`: thời gian một lượt quét trên SoA.
- `m`: số lần các cột được dùng lại trước khi dữ liệu thay đổi hoặc phải rebuild.

Mô hình đơn giản:

```text
Chi phí AoS              = m × T_A
Chi phí chuyển rồi dùng SoA = C_convert + m × T_S

SoA có lợi về thời gian nếu:
    C_convert + m × T_S < m × T_A

Nếu T_A > T_S:
    m > C_convert / (T_A - T_S)
```

Ví dụ **giả định**, không phải số đo thực: chuyển cột tốn 24 ms, quét AoS 8 ms/lượt, quét SoA 3 ms/lượt. Khi đó cần `m > 24/(8-3) = 4,8`, tức ít nhất **5 lượt** để SoA có tổng thời gian nhỏ hơn theo mô hình. Nếu chỉ quét một lần, việc chuyển đổi có thể phản tác dụng.

Mô hình chưa tính **update cột, bộ nhớ, GC, serialization và cache**, nên chỉ dùng để đặt câu hỏi đo. Nếu dữ liệu đã nằm trong SoA ở storage, `C_convert` của request có thể không cần trả. Nếu writer phải đồng bộ hai bản sao sau mỗi thay đổi, chi phí thêm đó lại xuất hiện ở **đường ghi**.

## 13. Java/JVM: primitive arrays hay collection wrapper?

Trong Java, một bước di trú tương đương là chuyển trường nóng từ `List<Long>` hoặc `List<Progress>` sang `long[]`/`int[]`. Điều này có thể giảm số tham chiếu/object và giúp quét bộ nhớ liên tiếp hơn, nhưng phải giữ hợp đồng null và giá trị số.

```java
import java.util.List;

public final class PrimitiveMigration {
    static long[] toPrimitive(List<Long> source) {
        long[] result = new long[source.size()];
        for (int i = 0; i < source.size(); i++) {
            Long value = source.get(i);
            if (value == null) {
                throw new IllegalArgumentException("null tại vị trí " + i);
            }
            result[i] = value; // Unboxing + ghi vào buffer mới.
        }
        return result;
    }

    static long sum(long[] values) {
        long total = 0L;
        for (long value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        long[] values = toPrimitive(List.of(100L, 200L, 300L));
        if (sum(values) != 600L) throw new AssertionError();
        System.out.println(sum(values)); // 600
    }
}
```

`List<Long>` chứa wrapper/reference; `long[]` chứa primitive liên tiếp, nhưng **không thể nói mỗi autoboxing luôn tạo object mới**: wrapper cache và tối ưu JIT có thể thay đổi hành vi cấp phát. Cần dùng JFR/allocation profiler và benchmark có warm-up thay vì chỉ đếm từ khóa `Long`.

Đoạn ví dụ chọn **từ chối null**. Một hệ thống mà `null` mang ý nghĩa nghiệp vụ phải thay bằng **validity array**, `OptionalLong` ở ranh giới hoặc cách biểu diễn tương thích, chứ không tự gán null thành 0. Khi chuyển dữ liệu cho giao thức JSON hoặc CSDL, lại cần adapter; cấu trúc primitive trong RAM không tự động trở thành wire format.

## 14. Tách phần lõi tính toán khỏi adapter lưu trữ

Để di trú mà không phải sửa mọi hàm nghiệp vụ, nên tách ba tầng:

```mermaid
flowchart TD
    A[API / DTO ProgressRow] --> B[Validation + Adapter]
    B --> C{Nguồn lưu hiện tại}
    C --> D[AoS store cũ]
    C --> E[Hybrid column store mới]
    D --> F[Reader/Transform theo hợp đồng]
    E --> F
    F --> G[DTO / Serialization / UI]
```

Ở cấp hệ thống, có thể định nghĩa các thao tác logic:

```ts
interface ProgressRepository {
  get(id: string): Promise<ProgressRow | undefined>;
  put(row: ProgressRow): Promise<void>;
  delete(id: string): Promise<boolean>;
  summarize(): Promise<{
    totalSeconds: number;
    completedCount: number;
  }>;
}
```

Ví dụ class `ProgressColumnStore` ở trên là một **lõi lưu trữ trong RAM, đồng bộ**, nên khi đưa vào interface async thực tế cần lớp adapter phối hợp với persistence, versioning và snapshot. Không nên giả vờ một Map trong process đã thực hiện đầy đủ giao dịch database.

Tách interface theo **nghiệp vụ** cũng cần tránh che giấu cách truy cập: nếu API chỉ hỗ trợ `get(id)` nhưng tính tổng phải gọi `get` một triệu lần, nó sẽ mất cơ hội xử lý theo batch. Hãy thiết kế thao tác tổng hợp hoặc iterator/chunk phù hợp, **không buộc consumer phải đoán layout**.

## 15. Mở rộng dần: thiết kế một lộ trình triển khai an toàn

Một quá trình di trú từ AoS sang hybrid columns có thể thực hiện theo các pha rõ ràng:

| Pha | Công việc | Điều kiện tiếp tục |
|---|---|---|
| **0. Baseline** | Đo throughput, p95/p99, allocation, GC, memory và tính đúng của đường cũ. | Có dữ liệu đại diện và thước đo rõ. |
| **1. Adapter** | Tạo codec/validator Row ↔ ColumnStore, chưa chuyển traffic. | Round-trip đúng schema và miền số. |
| **2. Backfill** | Dựng cột từ snapshot cũ; xác định checkpoint/version. | Số bản ghi, checksum, ID mapping khớp. |
| **3. Shadow read** | Đọc cả đường cũ/mới để so kết quả, nhưng **chỉ công bố đường cũ**. | Tỷ lệ sai khác bằng 0 hoặc có giải thích hợp đồng. |
| **4. Đồng bộ thay đổi** | Ghi thay đổi vào nơi mới bằng sự kiện/CDC hoặc giao thức ghi nhất quán. | Không mất update, có idempotency và watermark. |
| **5. Cắt chuyển đọc** | Cho một phần traffic đọc cột mới qua feature flag. | p95/p99, lỗi, memory và parity đạt ngưỡng. |
| **6. Cắt chuyển ghi** | Chuyển nguồn thẩm quyền theo transaction/rollback plan. | Không bỏ dữ liệu trong lúc rollback; đã kiểm chứng replay. |
| **7. Thu hẹp** | Bỏ đường cũ khi an toàn và không còn reader phụ thuộc. | Backup, job lịch sử, offline clients và retention đã được kiểm kê. |

Không bắt buộc mọi hệ thống thực hiện **dual-write** ngay từ đầu; thứ tự pha phải phù hợp kiến trúc. Một số hệ thống giữ database làm nguồn sự thật và dùng SoA như **cache dẫn xuất** có thể xây lại, nên không cần chuyển quyền sở hữu dữ liệu gốc. Đây thường là phương án ít rủi ro hơn việc thay database bằng một buffer in-memory ngay lập tức.

## 16. Backfill và cập nhật đồng thời: tránh mất thay đổi

Một rủi ro phổ biến:

```text
T0: Bắt đầu quét database để tạo cột.
T1: Một tiến độ được cập nhật từ 120 -> 180 giây.
T2: Backfill hoàn thành và công bố bản 120 giây.

Lỗi: bản cột mới thiếu cập nhật xảy ra trong lúc đang dựng.
```

Cần một **ranh giới nhất quán**. Các cách triển khai tùy hệ lưu trữ:

- Dựng từ **snapshot tại phiên bản V**, sau đó đọc log thay đổi từ V+1 và áp dụng đầy đủ trước khi công bố.
- Tạm khóa writer trong một khoảng ngắn nếu hệ thống và SLA cho phép, rồi chuyển root trạng thái một cách nguyên tử.
- Dùng cơ chế **dual-write có transaction** khi hai biểu diễn nằm trong cùng một miền giao dịch; nếu nằm ở hai hệ, phải thiết kế retry, outbox/CDC và idempotency.
- Gắn **revision hoặc sequence number** với mỗi thay đổi để tránh sự kiện cũ ghi đè phiên bản mới.

Đồng bộ chỉ an toàn khi giải quyết cả **thứ tự, trùng lặp, mất sự kiện và retry**. “Writer gửi thành công tới hai nơi” không tự bảo đảm hai nơi luôn nhất quán khi có lỗi một phần. Với một cache SoA dẫn xuất, có thể chọn **eventual consistency** kèm watermark và quy tắc làm mới; nhưng tính trễ phải được công bố nếu người dùng cần read-your-writes.

## 17. Snapshot và quyền sở hữu bộ nhớ khi có nhiều reader

Ví dụ `ProgressColumnStore` dùng buffer mutable do một instance quản lý. Trong môi trường một writer đồng bộ, không có reader chen giữa các bước `put()`/`delete()` trên cùng event loop, nên nhiều trường hợp đơn giản dễ kiểm soát hơn. Nhưng khi có worker, bộ nhớ chia sẻ hoặc `await` giữa những bước cập nhật, cần quy tắc công bố:

```text
Reader A -> giữ Snapshot S0
Writer   -> xây các cột S1 hoặc vùng làm việc riêng
Writer   -> kiểm tra bất biến S1
Writer   -> công bố cùng lúc một root/phiên bản S1
Reader B -> dùng S1

Chỉ tái sử dụng buffer của S0 khi không còn reader phụ thuộc.
```

Ba chiến lược:

1. **Một writer + khóa hoặc hàng đợi lệnh:** quản lý tất cả cột cùng một vùng thay đổi, reader nhìn thấy trạng thái đã hoàn chỉnh.
2. **Copy-on-write theo chunk:** chỉ clone các chunk thay đổi, dùng lại chunk khác nếu dữ liệu bên trong thật sự bất biến.
3. **Double buffering:** writer ghi vào buffer riêng rồi đổi vai trò; phải giữ buffer cũ cho đến khi reader hoàn tất.

**Không công bố từng cột qua các con trỏ độc lập** rồi giả định reader tự động nhìn thấy cùng một phiên bản. Nếu `secondsSpent` đã ở S1 nhưng `statusCode` còn ở S0, một báo cáo có thể tổng hợp các dữ liệu thuộc hai thời điểm khác nhau.

## 18. Kiểm thử tương đương đường cũ và đường mới

Di trú thiết kế nên có một **implementation tham chiếu** dễ hiểu bằng AoS, dùng như oracle trong quá trình chuyển đổi. Nhưng phải xác minh oracle độc lập bằng các fixture đúng nghiệp vụ, vì hai implementation có thể cùng mắc lỗi.

```js
// So sánh kết quả không phụ thuộc thứ tự slot.
function normalizeRows(rows) {
  return [...rows].sort((a, b) =>
    a.id < b.id ? -1 : a.id > b.id ? 1 : 0
  );
}

function sameRows(oldRows, columnStore) {
  const oldValue = normalizeRows(oldRows);
  const newValue = normalizeRows(columnStore.toRows());
  return JSON.stringify(oldValue) === JSON.stringify(newValue);
}
```

Hàm `sameRows` ở đây là phép minh họa, dùng cho object chỉ có thuộc tính nguyên thủy với cùng thứ tự trường theo quá trình tạo đã thống nhất. Trong kiểm thử thực, nên dùng deep equality và **schema-aware comparator** để xử lý các trường optional, `null`, `bigint`, decimal và số thực theo hợp đồng; so chuỗi JSON không phải phép thử tổng quát cho mọi loại dữ liệu.

Các nhóm test bắt buộc:

| Nhóm | Kịch bản | Bất biến cần giữ |
|---|---|---|
| **Round-trip** | AoS → cột → DTO | Giá trị, null, status, ID, đơn vị. |
| **Giá trị biên** | 0, max `u32`, số vượt miền, invalid enum | Không âm thầm truncate/đổi nghĩa. |
| **Thay đổi** | Upsert một ID, cập nhật metadata, xóa đầu/giữa/cuối | Không có ID thiếu, trùng hoặc ghép sai cột. |
| **Capacity** | Chèn vượt 4, 8, 16 ... slot | Sau resize mọi cột và ID map vẫn khớp. |
| **Batch** | Nhiều lệnh trên cùng ID, lệnh lỗi ở giữa | Chính sách commit/rollback đúng hợp đồng. |
| **Snapshot** | Writer cập nhật khi reader giữ bản cũ | Reader không quan sát trạng thái lai. |
| **Schema** | Dữ liệu lịch sử thiếu trường hoặc có version mới | Adapter xử lý chính xác, không tự bịa default. |
| **Differential** | Quét AoS vs quét cột, nhiều dữ liệu sinh từ seed | Cùng kết quả theo giá trị, không phụ thuộc slot. |

Nếu SoA được dùng để tối ưu **số thực**, test cần quy tắc sai số cụ thể. Với các cột số nguyên trong ví dụ, so chính xác theo miền đã công bố là phù hợp.

## 19. Benchmark: so kernel và toàn bộ quá trình chuyển đổi

Một phép đo hợp lệ phải trả lời **chi phí ở ranh giới nào**. Không thể lấy một kernel SoA chạy trên dữ liệu đã chuyển sẵn so với cả pipeline AoS (đọc, validate, tính và serialize) rồi tuyên bố ứng dụng mới nhanh theo tỷ lệ đó.

Đề xuất tối thiểu bốn phép đo:

| Phép đo | Bao gồm | Không bao gồm |
|---|---|---|
| **AoS kernel** | Duyệt `ProgressRow[]` đã có sẵn để tính tổng. | Decode, chuyển, encode. |
| **SoA kernel** | Duyệt buffer số đã có sẵn. | Chi phí build cột. |
| **AoS pipeline** | Nạp/validate theo hợp đồng, tổng hợp, tạo DTO/serialize. | Các bước chỉ có ở SoA. |
| **SoA pipeline** | Nạp/validate, build hoặc cập nhật cột, tổng hợp, tạo DTO/serialize. | Không được âm thầm bỏ bước tương đương. |

Số liệu cần ghi gồm thời gian/operation, throughput, p50/p95/p99 nếu đủ mẫu, **allocation/operation**, heap/live set, RSS, GC CPU/pause, chi phí update/delete và số bản ghi. Cùng benchmark nên thử nhiều kích thước, tỷ lệ lọc, batch size và phân bố khóa.

Với Node.js, `performance.now()` có thể giúp minh họa; cần warm-up, nhiều lượt, nhiều process độc lập và tiêu thụ kết quả. Với Java, JMH và JFR phù hợp để tách microbenchmark khỏi allocation/GC profiling. **Không dùng thời gian một lần chạy để đưa ra kết luận** về hiệu năng sản xuất.

## 20. Giá trị kinh doanh của migration nằm ở chỉ số đầu cuối

Ngay cả khi quét cột nhanh hơn gấp nhiều lần, lợi ích của API phụ thuộc tỷ lệ thời gian dành cho quét. Với mô hình **Amdahl**:

```text
S_total = 1 / ((1 - f) + f / s)

f = phần thời gian API ở kernel
s = speedup của kernel
```

Ví dụ giả định kernel chiếm 10% request và nhanh gấp 3 lần, speedup tối đa khi các phần khác không đổi là:

```text
S_total = 1 / (0,90 + 0,10/3)
        ≈ 1,0714 lần.
```

Đó chỉ là khoảng **6,67% giảm thời gian**, trước khi tính copy mới, GC, persistence hoặc đồng bộ. Nếu workload thực cần đáp ứng **p95 request**, phải đo p95 trực tiếp trên request; **không cộng p95 của các pha**. Với batch, còn phải tính thời gian chờ gom dữ liệu, queue, retry, I/O và tốc độ tiêu thụ.

Một chuyển đổi có thể vẫn đáng làm nếu tiết kiệm CPU trên job chạy liên tục, ngay cả khi API latency giảm ít; ngược lại, một kernel chỉ chiếm 1% ứng dụng có thể không đáng thêm nhiều lớp adapter và đường rollback phức tạp.

## 21. Khi nào dùng SoA, AoSoA, ECS hoặc giữ AoS?

| Lựa chọn | Tình huống hợp lý | Chi phí/rủi ro nổi bật |
|---|---|---|
| **Giữ AoS** | Chủ yếu đọc nhiều trường của ít bản ghi, thường xuyên dựng DTO/API, tập nhỏ | Quét vài cột số trên tập cực lớn có thể tải nhiều dữ liệu không cần. |
| **Hybrid: cột nóng + metadata Map** | Chỉ một số aggregate/quét cần tăng tốc; muốn migration giới hạn | Hai hệ biểu diễn phải đồng bộ; metadata lookup vẫn đắt ở truy vấn theo khóa. |
| **SoA đầy đủ** | Pipeline phân tích thường xuyên quét các cột; đầu vào vốn columnar hoặc cột được tái dùng | Chi phí dựng cột, mapping khóa, schema thay đổi. |
| **AoSoA/chunk** | Xử lý từng block nhỏ, cache locality và vector lane quan trọng | Metadata chunk, tail lane, di chuyển entity và phân mảnh. |
| **ECS archetype** | System thường truy vấn một bộ component cố định trên nhiều entity | Structural changes, archetype moves, entity handle và scheduling. |
| **Columnar storage ngoài RAM** | Truy vấn phân tích đọc ít cột, nén/scan batch | Cập nhật ngẫu nhiên, compaction/index và transaction có thể đắt. |

**SIMD** có thể hữu ích khi các vòng lặp đủ độc lập, dữ liệu liên tiếp và kiểu số phù hợp. Nhưng `TypedArray` hoặc SoA **không bảo đảm** JIT đã vectorize; cần kiểm tra mã máy, compiler diagnostics/profiler hoặc đo throughput trên dữ liệu đại diện. Với phép reduction, thứ tự cộng số thực có thể làm khác kết quả, nên phải xác định dung sai/hợp đồng.

## 22. Những sai lầm thường gặp khi chuyển đổi từng phần

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| “SoA luôn nhanh nên chuyển mọi trường.” | Tăng adapter, copy, overhead và công sức bảo trì. | Chỉ đổi hot columns đã được profile. |
| “`Uint32Array` sẽ báo lỗi khi số vượt miền.” | Giá trị có thể bị cắt/ép trước khi lưu. | Validate miền dữ liệu trước mọi phép gán. |
| “Null và timestamp bằng 0 là một.” | Mất thông tin thời điểm chưa biết. | Dùng validity column hoặc quy tắc sentinel có chứng minh. |
| “Slot mảng là ID ổn định.” | Swap-and-pop trả nhầm bản ghi sau xóa. | Giữ ID logic và mapping ID↔slot, thử bất biến. |
| “Mỗi lần thêm cứ clone mảng n+1.” | Copy tích lũy có thể O(n²). | Capacity tăng theo lô/cấp số nhân, đo peak memory. |
| “Mảng không cấp phát object nên không có GC.” | Adapter, metadata, buffer, snapshot vẫn có vòng đời và allocation. | Profile toàn pipeline, không đo mỗi kernel. |
| “Shadow read đúng một lần là có thể cắt chuyển.” | Có thể bỏ sót update đồng thời hoặc trường hợp biên. | Đối chiếu theo version, replay, test dưới tải. |
| “Dual-write luôn nhất quán.” | Lỗi một phần, retry, sự kiện đến sai thứ tự. | Transaction/CDC/outbox + idempotency, watermark. |
| “Snapshot cũ không còn dùng ngay sau publish.” | Reader còn giữ buffer, reuse gây thay đổi ngoài ý muốn. | Quản lý ownership/lifetime và đồng bộ. |
| “Đổi `float64` thành `float32` chỉ giảm bộ nhớ.” | Có thể đổi giá trị số và kết quả nghiệp vụ. | Đánh giá miền/độ chính xác, kiểm thử trước. |
| “Không đổi wire schema tức là không thể sai dữ liệu.” | Các cột có thể lệch ID hoặc null bị chuyển sai. | Adapter test, differential tests và checksum. |
| “Microbenchmark thắng nghĩa là migration thành công.” | Chi phí dựng cột và API còn lớn. | Đo conversion, write path, GC và end-to-end. |

## 23. Checklist quyết định và triển khai

1. **Nơi nào thật sự chậm?** Có CPU profile, allocation và thống kê API/job đại diện?
2. **Hợp đồng đang có là gì?** ID, enum, null, đơn vị, độ rộng và thứ tự output?
3. **Trường nóng nào đáng chuyển?** Có dữ liệu cho thấy thường xuyên quét những cột đó?
4. **Mảng nguyên thủy nào phù hợp?** Miền giá trị, tràn số, dấu và precision đã được chứng minh?
5. **Metadata lạnh ở đâu?** Có index theo ID hay từ điển để không phải quét Map mỗi lượt?
6. **Slot có di chuyển không?** Swap-and-pop, grow, compaction và generation được quản lý?
7. **Quyền sở hữu ra sao?** Ai được sửa buffer; reader giữ snapshot bao lâu?
8. **Đường ghi đồng bộ thế nào?** Có transaction, version, CDC, replay và idempotency?
9. **Có adapter độc lập không?** API hiện tại vẫn đọc/ghi đúng `ProgressRow`?
10. **Shadow/differential tests đạt chưa?** Bao phủ giá trị biên, null, resize, update, delete và rollback?
11. **Benchmark đúng phạm vi không?** Tách kernel, conversion, serialize, GC và toàn operation?
12. **Có guardrails khi rollout không?** Lỗi dữ liệu, p95/p99, memory, throughput và tính nhất quán?
13. **Có thể quay lui không?** Nguồn dữ liệu có thẩm quyền, checkpoint và retention cho đường cũ được giữ?
14. **Khi nào được bỏ đường cũ?** Consumer, job lịch sử và dữ liệu tồn lưu đã được kiểm kê?

## 24. Bài tập vận dụng

Một nền tảng học tập có **5 triệu bản ghi tiến độ**. API hiện dùng `ProgressRow[]`; dashboard thường xuyên tính tổng giây và đếm số bài hoàn thành. Các request lấy chi tiết vẫn cần chuỗi `learnerId`, `lessonId` và đôi khi cần timestamp chưa biết (`null`).

1. **Thiết kế phạm vi chuyển đổi:** đề xuất hai trường nóng chuyển sang mảng nguyên thủy, hai trường giữ trong metadata và giải thích dựa trên workload.
2. **Tính payload:** với bốn cột `Uint32`, `Uint8`, `Float64`, `Uint8`, tính payload theo số slot của 5 triệu bản ghi. Vì sao con số đó chưa phải RSS toàn tiến trình?
3. **Kiểm tra kiểu:** khi `secondsSpent` vượt `2^32-1`, điều gì có thể xảy ra nếu gán thẳng vào `Uint32Array`? Bạn phải đặt validation ở đâu?
4. **Null semantics:** thiết kế cách biểu diễn `updatedAtMs = null` khác với `updatedAtMs = 0`. Viết test round-trip cho hai giá trị.
5. **ID mapping:** với ba hàng A/B/C ở slot 0/1/2, sau khi xóa B bằng swap-and-pop, bảng `slotById` cần thay đổi những entry nào?
6. **Giai đoạn vận hành:** mô tả thứ tự baseline → adapter → backfill → shadow read → cutover; trường hợp update xảy ra trong lúc backfill cần version/checkpoint ra sao?
7. **So sánh đường đọc cũ/mới:** thiết kế phép thử differential không phụ thuộc thứ tự slot, bao gồm metadata đổi, xóa giữa và resize capacity.
8. **Ownership:** khi reader A đang dùng snapshot cũ, writer muốn tái sử dụng buffer của snapshot đó. Hãy đưa ra một phương án an toàn bằng double buffering hoặc copy-on-write.
9. **Khấu hao chuyển đổi:** nếu một lần xây SoA tốn 24 ms, quét AoS 8 ms và quét SoA 3 ms, cần bao nhiêu lượt quét trên cùng dữ liệu để thắng theo mô hình lý tưởng?
10. **Java:** một dịch vụ có `List<Long>` trong khi kernel chỉ cần `long[]`. Hãy thiết kế adapter xử lý `null` và đo chi phí boxing/unboxing + chuyển đổi so với quét nguyên thủy.
11. **ECS/SIMD:** nếu thêm `Position` và `Velocity` theo chunk để xử lý nhiều entity, cần kiểm thử tính đúng ở tail lane và khi entity đổi archetype như thế nào?
12. **Quyết định thực tế:** lập một scorecard gồm query p95, update p95, throughput, allocated bytes, peak memory và rollback safety; nêu điều kiện nào khiến nhóm **không nên** triển khai SoA dù kernel nhanh hơn.

**Ghi nhớ:** **Thay một phần lưu trữ bằng mảng nguyên thủy hoặc bố trí theo cột là một quá trình di trú hợp đồng và vòng đời dữ liệu, không chỉ thay kiểu mảng.** Hãy bắt đầu từ workload, chuyển những trường nóng có miền giá trị rõ, giữ ID logic tách khỏi slot vật lý, duy trì null/enum/số học chính xác và quản lý dữ liệu cũ–mới theo cùng phiên bản. DOP cho phép giữ API dễ hiểu trong khi tối ưu cột nóng, batch, ECS hay SIMD ở bên trong; giá trị cuối phải được xác minh bằng kiểm thử tương đương, phép đo toàn pipeline và khả năng rollback an toàn.
