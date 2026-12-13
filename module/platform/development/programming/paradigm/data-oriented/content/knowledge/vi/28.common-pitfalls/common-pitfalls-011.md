# Làm lộ bố trí nội bộ khiến API khó tiến hóa

Một hệ thống có thể bắt đầu bằng `ProgressRow[]` rất dễ đọc, sau đó chuyển một số trường sang `Uint32Array` hoặc một bố trí **Structure of Arrays (SoA)** để quét nhanh hơn. Nếu lớp gọi bên ngoài chỉ biết đến các **bản ghi logic**, quá trình này có thể được kiểm thử, chuyển đổi và triển khai mà không phải sửa mọi client. Nhưng nếu API trả thẳng `secondsSpent[]`, `statusCode[]`, vị trí `slot` hoặc địa chỉ/chỉ số `chunk`, các chi tiết tối ưu hóa nội bộ sẽ trở thành **phần hợp đồng mà client phụ thuộc**.

Hậu quả thường xuất hiện muộn: một thay đổi như **swap-and-pop** để xóa nhanh, nén cột, tái phân vùng dữ liệu, thêm trường nullable, đổi kiểu ID, dùng ECS archetype hoặc thay đổi kích thước batch khiến client đọc nhầm bản ghi, giữ view đã hết hiệu lực hoặc phải nâng cấp đồng loạt. **API rất nhanh ở phiên bản đầu nhưng ngày càng khó tiến hóa**.

Trong **Data Oriented Programming (DOP)**, dữ liệu và hợp đồng được biểu diễn tường minh, trạng thái biến đổi không cần thiết được giới hạn, còn phép xử lý được tách khỏi cách mô hình hóa dữ liệu. Những nguyên tắc đó **không có nghĩa phải che giấu mọi byte**: API nhị phân, zero-copy và dữ liệu dạng cột đều có thể hợp lý nếu được thiết kế thành **hợp đồng công khai có phiên bản, quyền sở hữu và quy tắc tương thích rõ**. Lỗi thường gặp nằm ở việc **vô tình biến layout tối ưu hóa trong một tiến trình thành giao diện ổn định bên ngoài**.

> **Nguyên tắc:** **Công khai ý nghĩa dữ liệu và những khả năng thao tác được cam kết; chỉ công khai layout vật lý khi layout đó thực sự là một hợp đồng được thiết kế và quản lý.** Thay đổi AoS, SoA, AoSoA, ECS, SIMD hoặc cơ chế lưu trữ không nên tự động trở thành thay đổi phá vỡ API.

## 1. Phân biệt dữ liệu logic, bố trí vật lý và hợp đồng API

Ba khái niệm thường được gọi chung là “cấu trúc dữ liệu”, nhưng chúng phục vụ các mục đích khác nhau.

| Tầng | Mục đích | Ví dụ | Ai nên phụ thuộc? |
|---|---|---|---|
| **Mô hình logic** | Diễn đạt thực thể và các quy tắc nghiệp vụ | Một tiến độ có ID, bài học, trạng thái, số giây học | Mã nghiệp vụ, hợp đồng dữ liệu. |
| **Bố trí nội bộ** | Tổ chức byte/đối tượng, bộ nhớ và chỉ mục để xử lý hiệu quả | AoS, SoA, chunk ECS, `Uint32Array`, `Map<ID,slot>` | Bộ lưu trữ và các kernel được phép truy cập layout đó. |
| **Hợp đồng API** | Cam kết giá trị, thao tác, lỗi, phiên bản và thời điểm quan sát | `getProgress(id)` trả DTO có `id` và `secondsSpent` | Client, consumer, các module độc lập. |

Ví dụ dữ liệu logic:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressDTO = Readonly<{
  id: string;
  learnerId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;          // Giây, số nguyên không âm
  lastActivityEpochMs: number | null;
  revision: number;              // Phiên bản trạng thái của bản ghi
}>;
```

Cùng một `ProgressDTO` có thể được đọc từ bảng SQL theo hàng, JSON object, một bộ lưu trữ SoA hay snapshot ECS. **Tên trường, đơn vị, ý nghĩa null, quyền truy cập và revision** là hợp đồng logic; việc `status` đang được lưu bằng enum string hay `Uint8Array` ở RAM có thể chỉ là chi tiết nội bộ.

**Không đồng nhất “ẩn layout” với “ẩn quy tắc nghiệp vụ”.** Client vẫn cần biết `secondsSpent` là giây hay mili giây, revision có thể thay đổi khi nào, ID có ổn định hay không và lỗi nào được trả khi dữ liệu không tồn tại.

## 2. Một API vô tình để lộ bố trí bên trong trông như thế nào?

Giả sử tác giả muốn cho phía gọi đọc SoA với chi phí thấp:

```ts
// Ví dụ THIẾT KẾ DỄ GÂY PHỤ THUỘC, không khuyến nghị làm public API.
interface LeakyProgressStore {
  ids: string[];
  learnerIds: string[];
  statusCodes: Uint8Array;
  seconds: Uint32Array;
  activeCount: number;

  getSlotById(id: string): number;
  updateSecondsAtSlot(slot: number, newValue: number): void;
}
```

Một client có thể viết:

```ts
const slot = store.getSlotById("P-101");
const secondsSpent = store.seconds[slot];
const completed = store.statusCodes[slot] === 2;
store.updateSecondsAtSlot(slot, secondsSpent + 30);
```

Đoạn gọi này đang ngầm phụ thuộc **rất nhiều điều**: slot không thay đổi, ID và cột có cùng thứ tự, mã trạng thái 2 luôn là hoàn thành, `seconds` là số nguyên không dấu 32 bit, không có cột validity, client được phép update một cột độc lập và bộ đệm còn sống khi client đọc.

Sau này, chỉ cần đổi một giả định là có thể phá client dù ý nghĩa “cộng 30 giây học” không hề thay đổi.

| Thay đổi nội bộ | Client đang phụ thuộc sẽ gặp gì? |
|---|---|
| Xóa một row bằng **swap-and-pop** | Slot cũ có thể trỏ sang người học khác. |
| Chuyển `statusCode` sang bitmap hoặc mã mới | `statusCodes[slot] === 2` có thể không còn đúng. |
| Đổi `Uint32Array` sang `Float64Array` hoặc kiểu số 64 bit | Hình dạng truy cập, miền giá trị và cách serialization thay đổi. |
| Sắp xếp/nhóm lại theo `learnerId` | Thứ tự hàng khác; index vật lý mất ý nghĩa bên ngoài. |
| Chia thành chunk AoSoA hay archetype ECS | Có thể không còn “một slot toàn cục” duy nhất. |
| Thêm các bản ghi không hoạt động/tombstone | `length`, `capacity` và số row sống không trùng nhau. |
| Dùng snapshot bất biến và thay root | View/con trỏ giữ từ snapshot trước có thể cũ hoặc không còn hợp lệ. |

**Mã vẫn có thể chạy** mà đọc sai dữ liệu; đây là loại lỗi nghiêm trọng hơn lỗi biên dịch. Nếu client nhìn vào vị trí mảng để suy ra quyền truy cập hoặc danh tính người học, hậu quả còn có thể liên quan đến **bảo mật và tính riêng tư**.

## 3. Rò rỉ layout là rò rỉ điều gì?

Không chỉ có việc public một mảng `x[]`. Bất kỳ chi tiết nào của cách lưu hoặc thi hành mà client xem như cam kết đều là dạng rò rỉ thiết kế.

1. **Vị trí vật lý:** slot, offset, pointer, chunk index, vị trí trang, thứ tự array.
2. **Mã hóa nội bộ:** enum integer, bit mask, sentinel, độ rộng số, cách nén.
3. **Vòng đời dữ liệu:** “view này vẫn hợp lệ sau cập nhật”, “buffer không đổi địa chỉ”.
4. **Quy tắc cập nhật:** client ghi trực tiếp từng cột, bỏ qua validation và transaction.
5. **Thuật toán lưu trữ:** “ID luôn liên tiếp”, “xóa phải giữ thứ tự”, “mỗi entity đúng một chunk cố định”.
6. **Hiệu năng nội bộ:** “đọc phải O(1) trên một slot”, “không bao giờ có allocation khi trả dữ liệu”.
7. **Cách sắp xếp ngầm:** thứ tự vật lý bị hiểu thành thứ tự nghiệp vụ hay thứ tự thời gian.

Rò rỉ không chỉ xảy ra qua kiểu dữ liệu. Tên hàm như `getInternalIndex()`, tham số `rowOffset` hoặc một JSON field `slot` cũng có thể làm client phụ thuộc layout.

Trong phạm vi **nội bộ cùng một kernel/nhóm module được sở hữu chung**, có thể chủ động chia sẻ layout để tránh overhead. Vấn đề xuất hiện khi ranh giới ấy **không được xác định**: một lớp tối ưu hóa phục vụ vài system dần bị nhiều module độc lập, plugin hoặc client ngoài tiến trình gọi trực tiếp.

## 4. API ổn định nên mô tả thao tác và dữ liệu, không phải cách đặt chúng

Một cổng truy cập logic (*port*) cho tiến độ học tập có thể được viết:

```ts
interface ProgressReader {
  get(id: string): ProgressDTO | undefined;
  listByLearner(learnerId: string): readonly ProgressDTO[];
}

interface ProgressWriter {
  upsert(row: ProgressDTO): void;
  delete(id: string): boolean;
}

type ProgressRepository = ProgressReader & ProgressWriter;
```

API này có những cam kết cụ thể:

- **Tra cứu bằng ID logic** thay vì slot vật lý.
- **Trả giá trị theo schema** thay vì view vào buffer nội bộ.
- **Công bố xử lý lỗi:** ví dụ `undefined` nghĩa là không tìm thấy; input không hợp lệ phải bị từ chối.
- **Danh sách theo người học** là một thao tác logic, không yêu cầu caller biết index/chunk.
- **Đường ghi được kiểm soát**, không cho caller sửa một cột rồi quên cập nhật index hoặc cột liên quan.

Một triển khai có thể dùng `Map<string, ProgressDTO>`; triển khai khác dùng `Uint32Array`, `Uint8Array` và `Map<string, number>`. Khi chuyển đổi layout, **caller không cần sửa dòng code**, nếu hai triển khai thực sự tuân thủ cùng hợp đồng.

**Cần cẩn trọng với chính API trên:** `upsert(row)` chỉ hợp lý cho một ví dụ lưu trạng thái. Trong dịch vụ đa người dùng, không nên cho client HTTP tự đặt `revision`, `learnerId` hoặc trạng thái nhạy cảm tùy ý. Lớp xác thực và nghiệp vụ phải quyết định ai được cập nhật gì, có kiểm soát phiên bản và giao dịch phù hợp. **Che layout không thay thế kiểm soát quyền**.

## 5. Hợp đồng giá trị không đồng nghĩa chỉ cần khai báo `Readonly`

Một sai lầm khác là cho rằng `Readonly<T>` tự bảo đảm dữ liệu không bị sửa:

```ts
type ExposedSnapshot = Readonly<{
  ids: string[];
  seconds: Uint32Array;
}>;

// Readonly không cấm sửa nội dung của mảng con:
function change(snapshot: ExposedSnapshot): void {
  snapshot.seconds[0] = 999;
}
```

`Readonly` ở TypeScript chủ yếu hạn chế phép gán property ở **compile time**. Nó không tự đóng băng buffer ở runtime, không tạo bản sao và không giải quyết aliasing. Với JS, `Object.freeze` trên object ngoài chỉ là đóng băng nông; nó không tự khiến mọi object/mảng con trở thành bất biến. Việc đóng băng trực tiếp các typed-array view có phần tử còn có những giới hạn trong JavaScript, nên **không xem freeze là cơ chế sở hữu buffer**.

Một API trả về `ProgressDTO` chứa các trường nguyên thủy và string có thể tạo **value snapshot** đơn giản hơn. Với object lồng nhau, cần thêm quy tắc copy, immutable data structure, copy-on-write hoặc quyền sở hữu rõ ràng.

**Quy tắc cần nêu ra công khai:** người nhận có thể sửa kết quả không, kết quả có sống qua update không, thứ tự có ổn định không, và giá trị có đại diện cho **một thời điểm nhất quán** không.

## 6. Vì sao slot vật lý không được dùng như danh tính?

Trong một kho SoA/ECS có các slot đặc, xóa thường dùng **swap-and-pop**:

```text
Trước khi xóa P-102:

  slot:        0       1       2
  id:        P-101   P-102   P-103
  seconds:    120     300     180

Xóa P-102:
  Đưa P-103 từ slot 2 về slot 1, giảm size.

  slot:        0       1
  id:        P-101   P-103
  seconds:    120     180

=> slot 1 KHÔNG còn là P-102.
```

Nếu một client lưu `slot=1` để lần sau cập nhật, nó có thể ghi vào **P-103**. Trong khi đó, ID logic `"P-102"` vẫn có thể được xác định là đã xóa, và ID `"P-103"` vẫn được tra qua ánh xạ hiện tại:

```text
get("P-103")
    |
    v
slotById["P-103"] = 1
    |
    v
Đọc các cột ở slot 1 -> ProgressDTO có id="P-103"
```

Một hệ có thể dùng **generation handle** như `(index, generation)` để phát hiện slot bị tái sử dụng. Khi handle là hợp đồng ngoài, phải quy định generation, quyền truy cập và vòng đời của nó; không mặc định index+generation là ID ổn định qua restart, compact, migration hay chuyển shard.

Ở API nghiệp vụ, ID nên có **ý nghĩa ổn định phù hợp phạm vi** — ví dụ định danh tiến độ không đổi sau khi tái bố trí bộ nhớ. Không được nhầm **revision của bản ghi** với **schema version** hoặc **thế hệ của slot**.

## 7. Trả buffer trực tiếp: zero-copy có thể khiến API khó tiến hóa

Một API trả thẳng `Uint32Array` hoặc `subarray` có vẻ tiết kiệm bản sao:

```js
const source = Uint32Array.from([120, 300, 180]);
const view = source.subarray(0, 2);
const copy = source.slice(0, 2);

source[0] = 999;
console.log(view[0]); // 999: view chia sẻ vùng nhớ.
console.log(copy[0]); // 120: copy độc lập.
```

Nếu client nhận `view` rồi một writer sửa nguồn, client có thể thấy **giá trị mới không đồng bộ** với những cột khác. Nếu nguồn được cấp phát lại hoặc pool tái sử dụng vùng nhớ, view có thể trỏ tới **phiên bản cũ** hoặc vùng đã thay mục đích. `subarray` tạo view trên payload cũ, **không phải snapshot bất biến**.

Các cách xử lý có chủ đích:

| Chính sách | Hợp đồng của API | Đánh đổi |
|---|---|---|
| **Trả DTO hoặc bản sao** | Người nhận có giá trị độc lập tại thời điểm đọc | Có copy/materialization và allocation. |
| **Borrowed read-only view có thời hạn** | View chỉ dùng trong callback/lease, không giữ qua commit | Phải cưỡng chế hoặc kiểm soát lifetime. |
| **Immutable snapshot** | Reader giữ root/buffer của một phiên bản, writer không sửa nó | Bộ nhớ cho nhiều phiên bản, reference counting/epoch hoặc cơ chế thu hồi. |
| **Owned transferable buffer** | Quyền sở hữu chuyển từ producer sang consumer | Bên gửi không tiếp tục dùng dữ liệu như trước; cần protocol chuyển quyền. |
| **Phiên bản nhị phân công khai** | Layout byte là hợp đồng wire có version | Phải duy trì tương thích byte/endianness/schema, không còn hoàn toàn nội bộ. |

**Zero-copy không có nghĩa zero-contract.** Nó giảm một loại chi phí nhưng tăng yêu cầu về quyền sở hữu, version, lifetime, alignment và khả năng tương thích. Nên chọn chính sách theo ranh giới: giữa hai system trong một vòng tick có thể khác hoàn toàn với HTTP API phục vụ nhiều client.

## 8. Ví dụ về một hợp đồng ngoài ổn định

Một JSON DTO gửi qua API có thể được công bố:

```json
{
  "id": "P-101",
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "status": "in_progress",
  "secondsSpent": 120,
  "lastActivityEpochMs": null,
  "revision": 3
}
```

Hợp đồng cần nói rõ:

- `id` ổn định trong phạm vi hệ thống; không phải slot/chỉ số.
- `status` là một enum **ngữ nghĩa**, không phải mã `0/1/2` của cột lưu trữ.
- `secondsSpent` tính theo **giây**, là số nguyên không âm có giới hạn phù hợp ứng dụng.
- `lastActivityEpochMs` dùng **mili giây UTC từ Unix epoch**; `null` nghĩa là chưa biết, **khác `0`**.
- `revision` là phiên bản của trạng thái bản ghi, dùng cho kiểm soát ghi đồng thời nếu hệ thống hỗ trợ.
- API có chính sách với **trường thiếu, null, enum chưa biết** và các phiên bản schema.

DTO không bắt client biết dữ liệu bắt nguồn từ `Map`, row SQL, buffer, cache SoA hay snapshot ECS. **Hợp đồng dữ liệu vẫn phải có schema và version phù hợp** nếu client tồn tại qua nhiều lần nâng cấp.

## 9. Một lớp chuyển đổi tại ranh giới thay vì phát tán layout

Tầng adapter có thể **chuyển một biểu diễn nội bộ thành DTO**:

```mermaid
flowchart LR
    A[Client / API] --> B[DTO + validation]
    B --> C[Port ProgressRepository]
    C --> D[Adapter AoS]
    C --> E[Adapter SoA / ColumnStore]
    C --> F[Adapter SQL / Cache]
    D --> G[Kernel / storage riêng]
    E --> G
    F --> G
```

Khi thử tối ưu:

1. Giữ **schema DTO và hành vi của port**.
2. Đổi adapter hoặc cấu trúc lưu trữ bên dưới.
3. Chạy **contract tests** chung cho mọi adapter.
4. Đo thêm **chi phí adapter** để tránh giấu một bước copy quá đắt.
5. Triển khai một phần traffic, theo dõi tương đương và khả năng quay lui.

Không nhất thiết xây một **object DTO cho từng hàng** nếu consumer đang thực hiện tổng hợp trên hàng triệu bản ghi. Adapter có thể cung cấp **truy vấn logic theo lô** hoặc projection mà không rò rỉ slot và kiểu buffer. Đó là chủ đề của các mục sau.

## 10. Ví dụ Node.js 20+: hai kho lưu trữ, một API giá trị

Ta triển khai hai repository **độc lập về bố trí**:

- `RowStore` giữ object ở `Map<ID, ProgressDTO>`.
- `ColumnStore` giữ cột `Uint32Array`, `Uint8Array`, `Float64Array` với ánh xạ `ID → slot` và metadata ở Map.

Cả hai đều công bố **`upsert(row)`, `get(id)`, `listByLearner(id)`, `delete(id)`**. Bên ngoài không nhìn thấy status code, vị trí row, capacity hoặc byte buffer. Mẫu code phục vụ học tập **chạy đồng bộ trong một process**, không thay thế transaction DB, phân quyền hay optimistic concurrency của một hệ thống thật.

### 10.1. Bộ kiểm tra và chuẩn hóa DTO dùng chung

Tạo tệp minh họa `progress-repository.mjs`, bắt đầu bằng những hàm sau:

```js
// progress-repository.mjs — Node.js 20+
const STATUSES = ["not_started", "in_progress", "completed"];
const MAX_U32 = 0xffff_ffff;

function validId(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function normalize(row) {
  if (row === null || typeof row !== "object" || Array.isArray(row) ||
      !validId(row.id) || !validId(row.learnerId) ||
      !validId(row.lessonId) || !STATUSES.includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) ||
      row.secondsSpent < 0 || row.secondsSpent > MAX_U32 ||
      !Object.hasOwn(row, "lastActivityEpochMs") ||
      (row.lastActivityEpochMs !== null &&
        (!Number.isSafeInteger(row.lastActivityEpochMs) ||
         row.lastActivityEpochMs < 0)) ||
      !Number.isSafeInteger(row.revision) ||
      row.revision < 1 || row.revision > MAX_U32) {
    throw new TypeError("ProgressDTO không hợp lệ");
  }

  // Sao chép có chọn lọc theo hợp đồng, không đưa field nội bộ ra ngoài.
  return Object.freeze({
    id: row.id,
    learnerId: row.learnerId,
    lessonId: row.lessonId,
    status: row.status,
    secondsSpent: row.secondsSpent,
    lastActivityEpochMs: row.lastActivityEpochMs,
    revision: row.revision
  });
}

function compareId(a, b) {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

export class RowStore {
  #rows = new Map();

  get size() { return this.#rows.size; }

  upsert(input) {
    const row = normalize(input);
    this.#rows.set(row.id, row);
  }

  get(id) {
    const row = this.#rows.get(id);
    return row === undefined ? undefined : normalize(row);
  }

  listByLearner(learnerId) {
    const result = [];
    for (const row of this.#rows.values()) {
      if (row.learnerId === learnerId) result.push(normalize(row));
    }
    return result.sort(compareId);
  }

  delete(id) { return this.#rows.delete(id); }
}
```

Hàm `normalize` **kiểm tra miền số trước khi lưu** và chỉ sao chép các trường đã định nghĩa trong DTO. Ví dụ chủ động giới hạn giây/revision theo `u32` để hai adapter có cùng miền giá trị. Nếu một hệ thống thật yêu cầu số giây vượt `2^32−1` hoặc revision lớn hơn, phải đổi **hợp đồng và codec** chứ không để `Uint32Array` tự cắt giá trị.

`RowStore.get()` trả một bản sao object có giá trị nguyên thủy, còn `Object.freeze` bảo vệ lớp ngoài trước một số phép sửa runtime. Với dữ liệu lồng nhau, cần chiến lược copy/ownership sâu hơn. Việc sort theo ID trong `listByLearner` là **lựa chọn công khai có chủ đích**, không dựa vào thứ tự vật lý hay thứ tự duyệt Map.

### 10.2. ColumnStore với cột kín và ID ổn định

Thêm vào cùng `progress-repository.mjs`:

```js
export class ColumnStore {
  #idBySlot = [];
  #slotById = new Map();
  #metadata = new Map(); // ID -> {learnerId, lessonId}

  #seconds = new Uint32Array(2);
  #status = new Uint8Array(2);
  #epoch = new Float64Array(2);
  #hasEpoch = new Uint8Array(2);
  #revision = new Uint32Array(2);

  get size() { return this.#idBySlot.length; }

  #grow(required) {
    if (required <= this.#seconds.length) return;
    const capacity = Math.max(required, this.#seconds.length * 2);

    const seconds = new Uint32Array(capacity);
    const status = new Uint8Array(capacity);
    const epoch = new Float64Array(capacity);
    const hasEpoch = new Uint8Array(capacity);
    const revision = new Uint32Array(capacity);

    seconds.set(this.#seconds);
    status.set(this.#status);
    epoch.set(this.#epoch);
    hasEpoch.set(this.#hasEpoch);
    revision.set(this.#revision);

    this.#seconds = seconds;
    this.#status = status;
    this.#epoch = epoch;
    this.#hasEpoch = hasEpoch;
    this.#revision = revision;
  }

  upsert(input) {
    const row = normalize(input); // Validate trước khi thay cột.
    let slot = this.#slotById.get(row.id);
    if (slot === undefined) {
      slot = this.size;
      this.#grow(slot + 1);
      this.#idBySlot.push(row.id);
      this.#slotById.set(row.id, slot);
    }

    this.#metadata.set(row.id, Object.freeze({
      learnerId: row.learnerId,
      lessonId: row.lessonId
    }));
    this.#status[slot] = STATUSES.indexOf(row.status);
    this.#seconds[slot] = row.secondsSpent;
    this.#hasEpoch[slot] = row.lastActivityEpochMs === null ? 0 : 1;
    this.#epoch[slot] = row.lastActivityEpochMs ?? 0;
    this.#revision[slot] = row.revision;
  }

  #toDto(slot) {
    const id = this.#idBySlot[slot];
    const metadata = this.#metadata.get(id);
    if (metadata === undefined) {
      throw new Error("ColumnStore: thiếu metadata");
    }
    return normalize({
      id,
      learnerId: metadata.learnerId,
      lessonId: metadata.lessonId,
      status: STATUSES[this.#status[slot]],
      secondsSpent: this.#seconds[slot],
      lastActivityEpochMs: this.#hasEpoch[slot] === 0
        ? null : this.#epoch[slot],
      revision: this.#revision[slot]
    });
  }

  get(id) {
    const slot = this.#slotById.get(id);
    return slot === undefined ? undefined : this.#toDto(slot);
  }

  listByLearner(learnerId) {
    const rows = [];
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#metadata.get(id)?.learnerId === learnerId) {
        rows.push(this.#toDto(slot));
      }
    }
    return rows.sort(compareId);
  }

  delete(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return false;

    const last = this.size - 1;
    if (slot !== last) {
      const movedId = this.#idBySlot[last];
      this.#idBySlot[slot] = movedId;
      this.#seconds[slot] = this.#seconds[last];
      this.#status[slot] = this.#status[last];
      this.#epoch[slot] = this.#epoch[last];
      this.#hasEpoch[slot] = this.#hasEpoch[last];
      this.#revision[slot] = this.#revision[last];
      this.#slotById.set(movedId, slot);
    }

    this.#idBySlot.pop();
    this.#slotById.delete(id);
    this.#metadata.delete(id);
    return true;
  }

  verify() {
    if (this.#slotById.size !== this.size ||
        this.#metadata.size !== this.size) {
      throw new Error("Không khớp số ID và metadata");
    }
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#slotById.get(id) !== slot ||
          !this.#metadata.has(id) ||
          this.#status[slot] >= STATUSES.length ||
          this.#hasEpoch[slot] > 1) {
        throw new Error("Sai bất biến tại slot " + slot);
      }
    }
  }
}
```

**Điều đáng chú ý nhất:** API công khai của `ColumnStore` **không có** `getSlotById()`, `getStatusBuffer()`, `getCapacity()` hay phương thức cập nhật một cột theo offset. Nó có thể nhân đôi capacity, dùng swap-and-pop, nén trạng thái hoặc chia chunk ở phiên bản sau mà không làm client phụ thuộc trực tiếp vào vị trí lưu trữ.

Hàm `verify()` giúp kiểm tra cấu trúc nội bộ trong test, không phải một phần API nghiệp vụ cần triển khai tới client. Kiểm tra toàn bộ sau **mỗi** thay đổi có thể tốn O(n), nên trong hệ thống thực phải chọn thời điểm sử dụng và bộ assertion cục bộ hợp lý.

**Giới hạn của ví dụ:** `upsert` coi toàn bộ giá trị đầu vào là snapshot đã được nghiệp vụ chấp thuận, không thực thi kiểm tra `expectedRevision`. Nó chạy đồng bộ, không có `await` giữa các phép ghi và không tự xử lý lỗi hết bộ nhớ, database crash hay writer đa luồng. Khi dùng thật, phải bọc trong giao thức giao dịch/đồng bộ và kiểm soát revision tương ứng.

## 11. Contract tests: đổi bố trí không đổi kết quả

Thay vì viết một bộ test riêng chỉ hiểu slot của `ColumnStore`, ta viết **cùng một bộ kiểm thử cho cả hai implementation**. Tạo `progress-repository.test.mjs`:

```js
// progress-repository.test.mjs — Node.js 20+
import test from "node:test";
import assert from "node:assert/strict";
import { RowStore, ColumnStore } from "./progress-repository.mjs";

const a = {
  id: "P-101", learnerId: "L-01", lessonId: "DOP-01",
  status: "in_progress", secondsSpent: 120,
  lastActivityEpochMs: null, revision: 1
};
const b = {
  id: "P-102", learnerId: "L-01", lessonId: "DOP-02",
  status: "completed", secondsSpent: 300,
  lastActivityEpochMs: 0, revision: 2
};
const c = {
  id: "P-103", learnerId: "L-02", lessonId: "DOP-03",
  status: "not_started", secondsSpent: 0,
  lastActivityEpochMs: 1760000000000, revision: 1
};

for (const Store of [RowStore, ColumnStore]) {
  test(Store.name + ": round-trip giữ đúng DTO", () => {
    const store = new Store();
    for (const row of [a, b, c]) store.upsert(row);

    assert.equal(store.size, 3);
    assert.deepStrictEqual(store.get("P-101"), a);
    assert.deepStrictEqual(store.get("P-102"), b);
    assert.equal(store.get("P-999"), undefined);
    assert.deepStrictEqual(
      store.listByLearner("L-01").map(row => row.id),
      ["P-101", "P-102"]
    );

    // Mỗi lần get là một DTO độc lập, không phải con trỏ cột.
    const first = store.get("P-101");
    const second = store.get("P-101");
    assert.notStrictEqual(first, second);
    assert.equal(Object.isFrozen(first), true);
    assert.equal(store.get("P-101").lastActivityEpochMs, null);
    assert.equal(store.get("P-102").lastActivityEpochMs, 0);
    if (store instanceof ColumnStore) store.verify();
  });

  test(Store.name + ": xóa giữa không đổi danh tính row còn sống", () => {
    const store = new Store();
    for (const row of [a, b, c]) store.upsert(row);

    assert.equal(store.delete("P-102"), true);
    assert.equal(store.delete("P-102"), false);
    assert.deepStrictEqual(store.get("P-103"), c);
    assert.equal(store.get("P-102"), undefined);

    store.upsert({ ...c, secondsSpent: 60, revision: 2 });
    assert.equal(store.get("P-103").secondsSpent, 60);
    assert.deepStrictEqual(
      store.listByLearner("L-02").map(row => row.id), ["P-103"]
    );
    if (store instanceof ColumnStore) store.verify();
  });

  test(Store.name + ": từ chối input sai trước khi ghi", () => {
    const store = new Store();
    store.upsert(a);
    assert.throws(() => store.upsert({
      ...a, secondsSpent: 4_294_967_296
    }));
    assert.throws(() => store.upsert({
      ...a, status: "finished"
    }));
    assert.throws(() => store.upsert({
      ...a, lastActivityEpochMs: undefined
    }));
    assert.deepStrictEqual(store.get("P-101"), a);
    if (store instanceof ColumnStore) store.verify();
  });
}
```

Chạy tại thư mục chứa hai tệp minh họa:

```text
node --test progress-repository.test.mjs
```

Đây là ví dụ về **contract testing**: cùng tập đầu vào, hành vi quan sát và dữ liệu trả về; test không cần biết phiên bản nào dùng object, phiên bản nào dùng buffer. Một test quan trọng là xóa **P-102** rồi đọc **P-103**: nếu mapping slot bị sai sau swap-and-pop, phép kiểm tra sẽ phát hiện.

Trong hệ thống thật, nên bổ sung **property-based/differential tests** trên nhiều chuỗi thao tác (chèn, cập nhật, xóa, thay metadata, resize, snapshot), thử miền giá trị lớn và **không dùng cùng một implementation đang test để sinh toàn bộ expected output**. Golden fixtures độc lập giúp phát hiện lỗi chung giữa hai adapter.

## 12. Bỏ chi tiết slot nhưng không bỏ khả năng xử lý nhanh theo lô

Một phản đối chính đáng với DTO là: **tạo object cho hàng triệu bản ghi rồi xử lý có thể đắt**. Cách giải quyết không phải nhất thiết mở toàn bộ buffer nội bộ ra công khai. Có thể mở rộng **hợp đồng tác vụ** theo nhu cầu:

```ts
type ProgressSummary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;

interface ProgressAnalytics {
  summarizeByLearner(learnerId: string): ProgressSummary;
  listByLearner(
    learnerId: string,
    options?: Readonly<{ limit?: number; cursor?: string }>
  ): readonly ProgressDTO[];
}
```

Ở đây:

- `summarizeByLearner` cho phép adapter thực hiện vòng quét SoA/columnar **bên trong**, không buộc dựng DTO trung gian.
- `listByLearner` là thao tác có semantics ở mức nghiệp vụ; một bản khác có thể dùng index hoặc scan.
- API được phép có **projection** như `getProgressOverview(id)` với schema được công bố, thay vì trả mọi field rồi bắt client lọc.
- Một số consumer có thể dùng **iterator/stream bản ghi logic** để giảm peak memory.

API tốt **không bắt buộc chậm**. Nó tách **cách đặt dữ liệu** khỏi **cách yêu cầu công việc**, giúp mỗi adapter tối ưu đường chạy phù hợp.

**Tránh hứa hẹn mọi method đều O(1).** `listByLearner` của `ColumnStore` trong ví dụ quét metadata theo slot, nên là O(n) theo số bản ghi đang sống; với workload nhiều lookup theo learner cần thêm index hoặc dictionary encoding. Chi phí duy trì index vẫn phải đo trên đường ghi.

## 13. Projection và batch phải là hợp đồng logic có phiên bản

Trong hệ thống có nhiều consumer, không phải ai cũng cần mọi trường. Thay vì tiết lộ cột nội bộ để tránh tạo object, hãy công bố một **projection**:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "summary": {
    "completedLessons": 12,
    "totalSeconds": 3600
  }
}
```

Nó cho biết **ý nghĩa**, không cho biết server tính bằng `Array.reduce`, SoA, SIMD hay SQL `GROUP BY`. Với dữ liệu nhiều, có thể trả **batch gồm các DTO hoặc các cột công khai có schema riêng** nếu hợp đồng được thiết kế ngay từ đầu.

Nếu chọn columnar wire format, cần công bố:

| Yếu tố | Ví dụ câu hỏi hợp đồng |
|---|---|
| **Schema/version** | Consumer xác định phiên bản cột và field ID bằng cách nào? |
| **Mã hóa** | Kiểu số, endian, chiều dài và null bitmap là gì? |
| **Danh tính** | Mỗi hàng ứng với ID nào? Có cho phép ID trùng không? |
| **Thứ tự** | Thứ tự có ý nghĩa hay chỉ là chi tiết trong từng batch? |
| **Snapshot** | Mọi cột có đại diện cùng một mốc dữ liệu không? |
| **Vòng đời buffer** | Ai sở hữu, được sửa hay giữ tới lúc nào? |
| **Tương thích** | Reader cũ xử lý cột mới/enum mới ra sao? |

**Arrow, Parquet, Protobuf hoặc các giao thức columnar/binary khác** có thể có quy tắc rõ cho một số yếu tố trên, nhưng không thể mặc định chỉ cần gắn một tên định dạng là đủ cho mọi schema evolution hay zero-copy. Đọc/ghi qua nhiều hệ thống vẫn cần đối chiếu chính xác hợp đồng dữ liệu và vòng đời tài nguyên.

## 14. Không biến capacity, index hoặc thứ tự ngẫu nhiên thành API

Một kho SoA thường giữ `capacity >= size` để tránh copy khi thêm hàng. Nếu client nhìn trực tiếp `seconds.length`, nó có thể đếm cả **slot chưa dùng**; các phần tử 0 đó có thể bị hiểu là tiến độ hợp lệ.

Tương tự, việc `Map` trả key theo thứ tự chèn hay dữ liệu SQL đang tình cờ trả theo primary key không có nghĩa API **cam kết thứ tự nghiệp vụ**. Khi migrate sang B-tree, đổi shard hoặc swap-and-pop, thứ tự có thể thay đổi.

Thay vì trả `capacity` hoặc `internalIndex`, API nên công bố các giá trị có ý nghĩa như:

- `totalCount`: số bản ghi logic đang tồn tại;
- `hasMore` và `nextCursor`: khả năng duyệt phần còn lại;
- `sort` và `sortDirection`: thứ tự được yêu cầu/cam kết;
- `revision` hoặc `snapshotId`: phiên bản dữ liệu khi cần tính nhất quán;
- `limit`: số kết quả tối đa theo một hợp đồng rõ.

**Cursor không nên chỉ là slot mảng dưới dạng chuỗi Base64.** Encode một offset vật lý không giải quyết chuyện offset đổi khi compaction, dữ liệu chèn trước trang hiện tại hay phân vùng thay đổi. Cursor ổn định cần gắn với **khóa sắp xếp logic, phạm vi query và snapshot/version thích hợp**, hoặc một giao thức được công bố rằng cursor có thể hết hạn.

## 15. Đừng vô tình công khai nội bộ qua lỗi, log và debug endpoint

Đôi khi API được thiết kế DTO nhưng thông tin layout vẫn rò rỉ qua:

- Thông báo lỗi chứa `chunk=7,slot=204` rồi client dựa vào đó để retry.
- Endpoint `/debug/columns` được giữ trong môi trường thật và thành một giao thức không chính thức.
- Event có trường `physicalOffset` mà consumer dùng như định danh.
- Tham số update `expectedArrayIndex` thay vì ID/revision nghiệp vụ.
- Telemetry chứa ID nhạy cảm hoặc snapshot payload và bị dùng như nguồn dữ liệu thay thế.

**Logging cho chẩn đoán có thể chứa thông tin nội bộ**, nhưng không nên mặc định là API ổn định hay công bố tới client không tin cậy. Giới hạn quyền truy cập, ẩn thông tin nhạy cảm và phân biệt mã lỗi nghiệp vụ với thông tin debug.

Ví dụ, lỗi ngoài có thể là `PROGRESS_NOT_FOUND` hoặc `REVISION_CONFLICT`; chi tiết `slotById` không khớp thuộc log vận hành bảo vệ riêng, không phải thuộc tính để client xử lý tự động.

## 16. Tương thích ngược và xuôi khi thay layout

Cần phân biệt **thay bố trí trong RAM** với **thay hợp đồng API**:

| Thay đổi | Có cần đổi schema API? | Điều kiện |
|---|---|---|
| AoS → SoA trong cùng tiến trình | Thường **không** | DTO và hành vi quan sát giữ nguyên. |
| Đổi `Uint32Array` thành `Float64Array` trong adapter | Thường không, nếu miền/ý nghĩa DTO không đổi | Validate số, không để precision/truncation đổi kết quả. |
| Dùng ECS chunk thay vì mảng chung | Thường không | ID và snapshot vẫn đúng, không lộ slot. |
| Thêm trường DTO tùy chọn | Có thay đổi hợp đồng, có thể không phá vỡ | Reader cũ cho phép unknown field, ý nghĩa trường cũ giữ nguyên. |
| Đổi `secondsSpent` từ giây sang mili giây | **Breaking về ngữ nghĩa** | Cần schema/version hoặc trường mới với đơn vị rõ. |
| Đổi enum công khai hoặc ý nghĩa `null` | Có thể breaking | Phải kiểm tra reader cũ/reader mới. |
| Trả binary columnar thay JSON DTO | Thay đổi định dạng trao đổi | Cần thỏa thuận schema, decoder và migration. |

**Tương thích ngược theo chiều đọc** nghĩa là reader mới có thể hiểu dữ liệu cũ; **tương thích xuôi theo chiều đọc** nghĩa là reader cũ có thể hiểu dữ liệu mới theo hợp đồng. Không tự động có cả hai chiều chỉ vì JSON cho phép thêm field. Nếu reader cũ từ chối unknown fields hoặc field mới làm thay đổi ý nghĩa bảo mật, việc mở rộng vẫn có thể không an toàn.

Một cách thiết kế tốt là giữ **đường API cũ** trong khoảng thời gian tương thích, sử dụng adapter chuyển schema, và chỉ bỏ hỗ trợ khi đã kiểm kê các consumer cùng dữ liệu lịch sử.

## 17. Vấn đề null, enum và độ rộng số khi che layout

Một trường nullable như `lastActivityEpochMs` có thể được lưu nội bộ bằng:

```text
epoch[]    = [0, 1760000000000, 0]
hasEpoch[] = [0,             1, 1]

DTO:
slot 0 -> null
slot 1 -> 1760000000000
slot 2 -> 0  (Unix epoch thực sự, KHÔNG phải null)
```

Nếu client đọc thẳng `epoch[slot]`, nó không phân biệt được slot 0 với slot 2. Một adapter có trách nhiệm ghép **cột dữ liệu và cờ validity** trước khi trả DTO.

Tương tự, `statusCode=2` có nghĩa gì chỉ được quy định bởi bộ mã nội bộ. API nên trả enum đã công bố, hoặc nếu trả mã số thì mã đó phải là **giao thức công khai được versioning**, không được lặng lẽ tái sử dụng mã cũ cho ý nghĩa mới.

Với số nguyên, `Uint32Array` lưu theo miền `0..2^32-1`; gán số vượt miền có thể tạo giá trị bị cắt/ép, không phải luôn ném lỗi. Vì vậy, **kiểm tra miền trước khi ghi** là bước quan trọng; không được hy sinh để làm kernel nhanh hơn. `Float32Array` có thể mất chính xác với các số nguyên lớn như `16_777_217`, trong khi `Float64Array` giữ chính xác mọi **safe integer** của JavaScript nhưng không thay thế đầy đủ `BigInt` 64 bit.

## 18. Thay đổi layout và tính nguyên tử của một bản ghi

Khi một record có nhiều cột, writer có thể phải sửa `statusCode[i]`, `secondsSpent[i]`, `epoch[i]` và `revision[i]`. Nếu reader nhìn thấy từng bước ghi riêng lẻ, nó có thể đọc một **tổ hợp chưa từng tồn tại ở trạng thái logic hoàn chỉnh**.

```text
Trạng thái S0:
  status = in_progress, seconds = 120, revision = 3

Writer đang cập nhật:
  statusCode[i] = completed
  // Reader chen vào ở đây.
  seconds[i] = 300
  revision[i] = 4

Reader có thể thấy:
  status = completed, seconds = 120, revision = 3  <-- trạng thái lai
```

Che layout sau một API `get(id)` **chưa đủ** nếu implementation `get` đọc các cột không nhất quán. Cần xác định mô hình đồng thời:

1. **Single-writer, không xen giữa:** thực hiện update nguyên một chuỗi đồng bộ và chỉ cho reader chạy sau khi xong trong phạm vi event loop thích hợp.
2. **Mutex/read-write lock:** bảo vệ tất cả cột và index như một miền nhất quán.
3. **Immutable snapshot:** writer tạo phiên bản mới, công bố cùng một root cho các cột; reader giữ đúng phiên bản.
4. **Transactional storage:** commit đồng thời các thay đổi ở DB trong phạm vi giao dịch.
5. **Eventual consistency có version:** công bố rõ độ trễ nếu dữ liệu dẫn xuất cập nhật sau nguồn sự thật.

Không hứa **linearizable read**, **read-your-writes** hay atomic update nếu code chưa cung cấp những bảo đảm đó. Hợp đồng API còn bao gồm **tính nhất quán theo thời gian**, không chỉ định dạng JSON.

## 19. Bảo toàn quyền sở hữu dữ liệu khi tối ưu bằng zero-copy

Ở đường nội bộ rất nóng, việc tạo DTO cho từng entity có thể gây áp lực GC. Có thể chủ động dùng một **borrowed view API**:

```ts
interface BorrowedProgressColumns {
  readonly length: number;
  // View có lifetime được định nghĩa bởi một phiên đọc/snapshot.
  readonly secondsSpent: Uint32Array;
  readonly statusCodes: Uint8Array;
}

interface InternalBatchReader {
  withReadLease<T>(
    use: (columns: BorrowedProgressColumns) => T
  ): T;
}
```

**Đây là một API nội bộ có hợp đồng khác DTO**, không phải cách che giấu hoàn toàn layout. Nếu dùng nó, cần quy định cấm giữ view ngoài lease, cấm ghi nếu chỉ có quyền đọc, cách xử lý buffer pool, phiên bản cột và xử lý exception. TypeScript không tự cưỡng chế lifetime hay read-only của phần tử `Uint8Array`; có thể cần thiết kế runtime, phạm vi module hoặc ngôn ngữ có cơ chế borrowing mạnh hơn.

Giải pháp khác là trả **batch logical rows** qua iterator hoặc streaming decoder, giới hạn số object sống đồng thời. Lựa chọn tùy workload:

- **Tính số liệu:** nên cung cấp operation tổng hợp ngay trong adapter hoặc kho dữ liệu.
- **Xuất hàng triệu row:** dùng stream/batch DTO, có backpressure và schema version.
- **Kernel ECS/SIMD nội bộ:** cho phép xử lý trực tiếp các cột có ownership rõ.
- **Client HTTP lâu dài:** ưu tiên hợp đồng dữ liệu ổn định, tránh view phụ thuộc RAM của server.

**Không nên xây abstraction quá tổng quát** buộc mọi tác vụ thành hàng triệu lần `get(id)`, rồi nói “API sạch nhưng chậm”. Mục tiêu là ranh giới **đúng mức**, đủ giàu để tối ưu được những workload thật.

## 20. ECS và AoSoA: che nơi đặt component, công khai ý nghĩa entity

Trong ECS, entity có thể chuyển từ archetype này sang archetype khác khi thêm hoặc xóa component. Một system có thể xử lý **chunk** với các cột `Position` và `Velocity`; chunk index, lane và slot có thể thay đổi sau structural change.

```text
Tầng logic:
  entity ID 101 -> có Position, Velocity, Health

Tầng vật lý tại T0:
  archetype A, chunk 3, slot 8

Tầng vật lý tại T1 (sau thêm component):
  archetype B, chunk 1, slot 4

Entity 101 vẫn là entity 101, nhưng vị trí lưu không còn giống T0.
```

Nếu một public API hứa `getPositionByChunkSlot(3,8)` luôn trả entity 101, nó sẽ chặn các tối ưu layout như compaction, archetype migration và swap-and-pop. Một API ổn định hơn có thể là `getPosition(entityId)` hoặc `applyMovement(entityId, delta)` với quyền truy cập và revision được quy định.

Khi cần tối ưu theo lô, system nội bộ có thể dùng **query theo component** trả các chunk trong một vòng đời xác định. Điều này không nhất thiết phải biến vị trí chunk thành một loại định danh công khai lâu dài.

**Lưu ý:** một handle có generation có thể được dùng trong ECS như ID logic **theo vòng đời của world**, nhưng không mặc nhiên ổn định qua serializing, restart hoặc network replication. Cần quy định phạm vi ID trước khi cung cấp ra bên ngoài.

## 21. Khi nào công khai bố trí là quyết định đúng?

Không phải lúc nào ẩn layout cũng tối ưu. Có những API mà **bố trí byte chính là sản phẩm**:

- Giao diện GPU hoặc SIMD nhận buffer định kiểu với stride/alignment cụ thể.
- Giao thức columnar cho analytics nơi consumer xử lý hàng triệu phần tử.
- Memory-mapped file hoặc shared-memory protocol với phiên bản và quyền sở hữu rõ.
- Binary file format có offset, byte order, length/framing và schema được tài liệu hóa.
- API cho compiler/runtime hoặc công cụ profiling cần quan sát bộ nhớ.

Điểm khác biệt là **chủ đích và hợp đồng**. Nếu chọn expose SoA, hãy công bố rõ:

| Khía cạnh | Câu hỏi bắt buộc |
|---|---|
| **Version** | Thay layout có tăng version? Reader hỗ trợ version nào? |
| **Byte layout** | Loại số, endian, alignment, stride, header và padding? |
| **Metadata** | null bitmap, schema ID, dictionary codes, count, capacity? |
| **Identity/order** | Row ID liên hệ các cột thế nào; có được sắp xếp lại? |
| **Ownership** | Ai được sửa buffer; có được giữ qua callback/snapshot không? |
| **Concurrency** | Memory order/synchronization và thời điểm công bố? |
| **Compatibility** | Field mới/field bỏ, unknown fields, migration và fallback? |
| **Failure behavior** | Buffer hết hạn, sai version, overflow hay CRC lỗi được báo ra sao? |

Khi đó layout **không còn là chi tiết nội bộ**, mà là một giao thức cần quản trị vòng đời. Điều này có thể đáng giá cho hiệu năng, nhưng không nên xảy ra vô tình chỉ vì một phương thức `getRawBuffer()` tiện viết.

## 22. Đo chi phí adapter thay vì xóa bỏ mọi abstraction

Mỗi lớp adapter có thể tạo chi phí: lookup ID, kiểm tra schema, ghép DTO, cấp phát và serialize. Cách đo công bằng là tách:

```text
Request ngoài
   -> Auth/Validation
   -> Adapter / Query dispatch
   -> Dữ liệu (AoS hay SoA)
   -> Kernel / Aggregate
   -> DTO / Encode
   -> Response
```

So sánh ít nhất các đường:

| Đoạn đo | Câu hỏi |
|---|---|
| **Kernel trực tiếp** | Layout nào nhanh hơn cho phép tính đã cô lập? |
| **Adapter lookup** | `get(id)` hay `listByLearner` thêm bao nhiêu overhead? |
| **Projection/batch** | Có tránh dựng object không cần thiết mà giữ hợp đồng không? |
| **Đầu cuối** | P95/p99 request, throughput và lỗi thay đổi thế nào? |
| **Đường ghi** | Index, metadata, compaction và đồng bộ cột làm update đắt thêm bao nhiêu? |
| **Tài nguyên** | Allocation, GC, live set, RSS, memory bandwidth, cache misses? |

**Giả thuyết cần kiểm chứng, không phải kết luận:** “Trả DTO làm hệ thống quá chậm.” Có thể đúng khi một API trả một triệu object cho kernel chỉ cần hai cột; nhưng nếu server trả vài chục row sau khi lọc, overhead DTO có thể rất nhỏ so với I/O. Cách tốt hơn có thể là **thiết kế API tổng hợp hoặc projection**, không mở tất cả buffer.

Định luật **Amdahl** nhắc rằng tối ưu một đoạn chiếm tỷ lệ nhỏ của latency toàn request khó đem lại cải thiện lớn. Nếu adapter chiếm 2% request, làm nó nhanh gấp 2 chỉ giảm tối đa khoảng 1% tổng thời gian trong mô hình lý tưởng (phần khác không đổi). Đừng thay một hợp đồng ổn định bằng raw layout chỉ vì một benchmark vi mô.

## 23. Lộ trình sửa một API đã làm lộ layout

Nếu client đã phụ thuộc `slot`, `statusCode` hoặc raw buffer, không thể chỉ xóa API cũ mà chờ mọi thứ tiếp tục hoạt động. Có thể áp dụng một lộ trình:

1. **Kiểm kê consumer thực tế:** service, job, plugin, mobile client, pipeline batch và dữ liệu lịch sử nào dùng API cũ?
2. **Định nghĩa hợp đồng logic thay thế:** ID ổn định, schema DTO, error, status, null, revision và thứ tự.
3. **Xây adapter cho layout hiện tại:** API mới trả cùng dữ liệu, nhưng được ánh xạ từ layout cũ.
4. **Tạo contract tests:** chạy test dữ liệu/operation cũ và mới, dùng golden fixtures độc lập.
5. **Đưa đường mới vào song song:** consumer chuyển dần; ghi telemetry mức sử dụng API cũ.
6. **Đo hiệu năng:** xác nhận DTO/projection/batch có đáp ứng SLO; tối ưu bên trong adapter trước khi kết luận abstraction quá đắt.
7. **Thay nội bộ sau khi đã có ranh giới:** chuyển AoS→SoA/AoSoA, đổi index, chunk ECS hoặc codec theo lộ trình riêng.
8. **Shadow read/differential:** so dữ liệu logic trả về từ hai đường trên cùng snapshot/revision.
9. **Cắt chuyển và rollback:** feature flag, đo lỗi/latency, giữ dữ liệu gốc và đường cũ trong cửa sổ an toàn.
10. **Ngừng API rò rỉ:** chỉ sau khi consumer được nâng và lịch hỗ trợ đã công bố; xóa quyền raw access không dùng.

### Backfill và thay đổi đồng thời

Một adapter mới đọc buffer cũ thường đơn giản; nhưng nếu xây SoA **dẫn xuất** từ row storage trong lúc writer vẫn ghi, cần một **điểm snapshot hoặc checkpoint** để không bỏ lỡ update xảy ra giữa backfill và công bố. Có thể dùng snapshot + change log/CDC, transactional dual-write hoặc rebuild dưới writer lock trong giới hạn cho phép.

**Không hứa rollback an toàn chỉ vì giữ code cũ.** Nếu writer mới đã ghi dữ liệu hoặc enum mà reader cũ không hiểu, quay về binary cũ có thể thất bại. Cần kế hoạch tương thích schema và dữ liệu tồn lưu tách khỏi việc đổi layout RAM.

## 24. Lỗi về bảo mật khi API coi layout là danh tính hoặc quyền

Một API như `PATCH /progress/slot/42` nguy hiểm nếu slot 42 có thể chuyển sang học viên khác. Dù không hề có lỗi tràn bộ nhớ, một client cũ vẫn có thể gửi update tới **bản ghi mới tại cùng slot**. Nếu server kiểm tra quyền dựa trên index cũ, sai lầm có thể trở thành **lỗi phân quyền**.

Thiết kế an toàn hơn:

- Lấy **ID logic** từ yêu cầu, xác thực người dùng, kiểm tra quyền đối với **bản ghi hiện tại**.
- Không dùng offset/slot nội bộ như bằng chứng client có quyền.
- Kiểm soát **revision/expected version** khi có nhiều writer để tránh lost update.
- Không trả raw buffer chứa dữ liệu của tenant khác chỉ vì cùng chunk vật lý.
- Lọc trường nhạy cảm **trước khi serialize** theo hợp đồng, không gửi toàn bộ object nội bộ rồi chờ client tự ẩn.
- Ghi log lỗi có cấu trúc mà không để lộ thông tin cá nhân hoặc chi tiết layout không cần thiết.

Một DTO có schema tốt vẫn cần authorization và validation; **tách layout khỏi API** chỉ giúp tránh một nhóm coupling và giảm bề mặt nhầm lẫn, không tự bảo đảm an toàn hệ thống.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
|---|---|---|
| “Đưa thẳng `Uint32Array` ra API nhanh và không tốn gì.” | Buffer aliasing, lifetime và phiên bản trở thành trách nhiệm client. | Chỉ zero-copy khi có hợp đồng ownership rõ. |
| “`slot` là ID vì hiện tại ID bằng index.” | Sau xóa, compaction hoặc shard, ID có thể trỏ sai entity. | Dùng ID logic; slot chỉ là địa chỉ vật lý. |
| “Chỉ cần `Readonly` là view bất biến.” | Typed-array element vẫn có thể được sửa qua alias. | Tách runtime ownership với hạn chế type-system. |
| “JSON serialize typed array cho ra DTO bình thường.” | Output có thể khác schema mong đợi. | Dùng encoder/adapter có hợp đồng rõ. |
| “`capacity` và `length` là số bản ghi.” | Slot chưa dùng bị hiểu thành bản ghi. | Công khai count logic, phân biệt size/capacity. |
| “Chuyển `status` từ string sang mã 2 không đổi API.” | Client có thể cần enum công khai, không hiểu mã nội bộ. | Decode/encode ở ranh giới. |
| “Bỏ adapter để tối ưu mọi trường hợp.” | Client bị khóa chặt vào layout và version. | Tối ưu bằng projection/batch/operation đúng nghĩa. |
| “Che layout đồng nghĩa clone mọi thứ.” | Tăng cấp phát không cần thiết. | Chọn DTO nhỏ, aggregate, stream, borrowed lease có giới hạn. |
| “Nếu cả hai dùng cùng DTO thì chắc chắn nhất quán.” | Reader có thể thấy cột từ nhiều phiên bản. | Thiết kế công bố snapshot/transaction. |
| “API trả danh sách mặc định theo thứ tự storage.” | Rebuild, hash hoặc swap làm thứ tự thay đổi. | Công bố sort/cursor logic nếu cần. |
| “Đổi schema mà giữ tên field là tương thích.” | Đổi đơn vị, precision, security vẫn phá ngữ nghĩa. | Kiểm thử cả tương thích ngữ nghĩa. |
| “Một benchmark kernel đủ quyết định public API.” | Không tính adapter, I/O, GC hay maintenance. | Đo workload đầu cuối và rủi ro nâng cấp. |

## 26. Checklist thiết kế API không rò rỉ bố trí

1. **Phân định ranh giới:** đâu là module tối ưu nội bộ, đâu là API phục vụ client độc lập?
2. **Định nghĩa schema:** ID, kiểu, đơn vị, null, enum, revision, thứ tự và lỗi có rõ không?
3. **Kiểm tra tên API:** có `slot`, `offset`, `chunk`, `internalIndex` hoặc mã bit không có nghĩa nghiệp vụ?
4. **Bảo vệ danh tính:** delete/compaction/shard có làm ID công khai thay đổi không?
5. **Tách ownership:** object/view trả về có thể bị sửa, hết hạn hay alias với writer không?
6. **Kiểm tra tính nhất quán:** mọi trường trả về có thuộc cùng một snapshot/revision?
7. **Giữ quyền xử lý nhanh:** API có aggregate, projection, batch/stream khi workload cần, thay vì ép hàng triệu `get(id)`?
8. **Versioning đúng mức:** schema ngoài có quy tắc nâng cấp/unknown fields; layout nội bộ được đổi độc lập?
9. **Chẩn đoán hiệu năng:** biết chi phí adapter, CPU, cache, GC, serialization và p95/p99 chưa?
10. **Kiểm thử chung:** hai adapter AoS/SoA có cùng contract tests/golden fixtures?
11. **Đường ghi:** kiểm tra revision, validation, authorization và tính nguyên tử trước khi sửa cột?
12. **Di trú:** có shadow read, version/checkpoint, rollback và thống kê consumer dùng API cũ?
13. **Bảo mật:** raw buffer, log và debug endpoint có lộ dữ liệu hoặc cấu trúc nhạy cảm?
14. **Chỉ công khai layout khi chủ đích:** nếu cần API nhị phân/zero-copy, đã đặc tả byte layout, owner và lifetime chưa?

## 27. Bài tập vận dụng

Một nền tảng học tập có **hai triệu bản ghi tiến độ**. Dịch vụ hiện trả `{ ids: string[], statusCodes: Uint8Array, seconds: Uint32Array }` cho mọi consumer. Đội dữ liệu muốn chuyển sang ECS chunk, còn ứng dụng di động cũ lưu `slot` để cập nhật tiến độ và giả định `statusCode=2` nghĩa là “hoàn thành”.

1. **Nhận diện coupling:** liệt kê ít nhất sáu chi tiết layout mà API hiện đã làm lộ. Mỗi chi tiết có thể bị phá bởi thay đổi nào?
2. **Thiết kế DTO:** đề xuất một `ProgressDTO` ổn định gồm ID logic, trạng thái có nghĩa, giây học, timestamp nullable và revision. Những trường nội bộ nào không nên xuất hiện?
3. **Swap-and-pop:** khi xóa row ở slot 1 và đưa row cuối vào slot đó, tại sao mobile client giữ `slot=1` có thể sửa nhầm dữ liệu? Thiết kế đường update theo ID thế nào?
4. **Nullable timestamp:** nếu storage dùng `epoch[]` và `hasEpoch[]`, hãy giải thích vì sao chỉ trả `epoch[slot]` khiến `null` và `0` bị nhầm.
5. **Chạy code:** viết hai tệp `progress-repository.mjs` và `progress-repository.test.mjs` từ bài, chạy `node --test`. Tại sao test chung không cần biết slot?
6. **Giữ hiệu năng:** dashboard cần tổng hợp 2 triệu row mà không muốn tạo DTO cho từng hàng. Đề xuất API `summarizeByLearner` hoặc batch/projection để adapter có thể dùng SoA bên trong.
7. **Tính nhất quán:** writer đổi `status`, `secondsSpent` và `revision` ở ba cột; reader có thể thấy trạng thái lai nào? Chọn một cơ chế atomic publish/snapshot.
8. **Versioning:** API V1 trả `status` dạng string; V2 muốn thêm `progressLevel`. Khi nào thêm field vẫn tương thích, và khi nào reader cũ không đọc được?
9. **Zero-copy:** giải thích khác biệt giữa `TypedArray.subarray` và `slice` về aliasing, allocation và quyền sở hữu. Đề xuất hợp đồng lease nội bộ nếu cần zero-copy.
10. **Pagination:** vì sao cursor là Base64 của offset vật lý có thể bị lỗi sau compaction? Một cursor theo khóa logic và snapshot cần thêm thông tin nào?
11. **Bảo mật:** trình bày một tình huống ID người học A và B nằm cùng chunk; raw buffer được trả không kiểm tra quyền có thể làm lộ dữ liệu như thế nào?
12. **Di trú an toàn:** lập kế hoạch chuyển từ API raw columns sang DTO/aggregate, gồm kiểm kê consumer, adapter, contract tests, shadow read, cắt chuyển và rollback.
13. **Kết luận về đánh đổi:** nếu tạo DTO làm tăng allocation nhưng API chỉ trả 20 bản ghi sau mỗi truy vấn, việc thay public API bằng raw SoA có đáng không? Cần đo và cân nhắc những gì?

**Ghi nhớ:** **Làm lộ bố trí nội bộ khiến API khó tiến hóa** vì biến những quyết định như slot mảng, mã hóa enum, chunk ECS, kiểu `TypedArray` và vòng đời buffer thành cam kết dài hạn cho client. Tư duy DOP là **biểu diễn hợp đồng dữ liệu tường minh, tách cách lưu khỏi cách dùng và kiểm soát trạng thái**, không phải bắt mọi client biết SoA hay cấu trúc bộ nhớ. Hãy công khai ID và thao tác logic, dùng adapter, DTO, projection hoặc batch phù hợp workload, kiểm thử tương đương AoS/SoA, quản lý snapshot/ownership và chỉ công khai layout byte khi đó là một giao thức được thiết kế, versioning và bảo vệ có chủ đích.
