# Chi phí chuyển đổi, sao chép và cấp phát khi mã hóa dữ liệu

> **Chương:** Tuần tự hóa  
> **Module:** DATA_ORIENTED_PROGRAMMING — học lập trình lấy dữ liệu làm trung tâm: mô tả hợp đồng rõ ràng, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi mô hình dữ liệu. Bài này phân tích đường đi từ dữ liệu trong bộ nhớ sang dạng truyền/lưu trữ và trở lại, liên hệ với layout, locality, ECS, batch và SIMD khi đánh giá hiệu năng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **biểu diễn trong bộ nhớ**, **mã hóa/tuần tự hóa**, **chuyển đổi kiểu/layout**, **sao chép**, **cấp phát** và **giải mã**.
2. Vẽ đường đi của dữ liệu từ object/SoA qua JSON, UTF-8, buffer, network/storage rồi quay về runtime và chỉ rõ những vùng nhớ sống đồng thời.
3. Phân tích chi phí CPU và bộ nhớ của `JSON.stringify`, `JSON.parse`, `TextEncoder`, `TextDecoder`, base64 và một codec nhị phân.
4. Nhận diện bản sao không cần thiết do `slice`, `Buffer.from`, `Uint8Array.set`, spread, intermediate arrays hoặc chuyển đổi AoS↔SoA.
5. Phân biệt **zero-copy payload view**, **copy**, **transfer ownership** và **shared memory**; không gọi mọi view hoặc mọi API “nhanh” là zero-copy.
6. Thiết kế encoder/decoder với giới hạn kích thước, version, byte order, kiểm tra số nguyên, UTF-8 hợp lệ và xử lý dữ liệu không tin cậy.
7. Ước lượng kích thước wire format, chi phí buffer tạm, peak memory và dữ liệu giữ sống trên một batch.
8. So sánh streaming/chunking, pooling, preallocation, compression và batch theo điều kiện workload thực.
9. Đo riêng parse/normalize/encode/copy/send/decode/validate và đo end-to-end với correctness gate.
10. Chọn giữ hoặc bỏ tối ưu khi đã biết ảnh hưởng lên throughput, p95/p99 latency, peak memory và độ phức tạp bảo trì.

## 2. Một bản ghi có thể tồn tại ở bao nhiêu dạng?

Xét một dòng đơn hàng:

```ts
type Order = Readonly<{
  id: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const order: Order = {
  id: "D-001",
  quantity: 3,
  unitPriceVnd: 125000
};
```

Từ góc nhìn nghiệp vụ, đây là một dòng đơn hàng duy nhất. Nhưng trong hệ thống có thể đồng thời tồn tại:

- Object TypeScript/JavaScript có ba property.
- Chuỗi JSON chứa tên trường và giá trị.
- Byte array UTF-8 của chuỗi JSON.
- Buffer được giao cho một thư viện I/O.
- Bản sao buffer trong queue hoặc tầng network.
- Object mới từ `JSON.parse` ở bên nhận.
- Các cột SoA hoặc typed arrays dùng trong bước xử lý.
- DTO hoặc response object ở bước xuất dữ liệu.

```mermaid
flowchart LR
  A["Object / dữ liệu miền"] --> B["Validate và normalize"]
  B --> C["Encode: JSON hoặc binary"]
  C --> D["Byte buffer"]
  D --> E["Queue / network / storage"]
  E --> F["Byte buffer nhận"]
  F --> G["Decode + validate"]
  G --> H["Dữ liệu miền / SoA"]
```

Sơ đồ mô tả *các pha logic*, không khẳng định pha nào cũng tạo một copy. Thư viện hoặc runtime có thể hợp nhất, chia sẻ hoặc nhân bản dữ liệu tùy API và điều kiện.

**Cần phân tích đường đi thực, không chỉ đếm số lần gọi hàm encode.**

### 2.1. Câu hỏi đúng khi tối ưu

Thay vì chỉ hỏi “JSON hay binary nhanh hơn?”, hãy hỏi:

- Từ nguồn đầu vào tới nơi tiêu thụ dữ liệu có bao nhiêu lần tạo biểu diễn mới?
- Có thể bỏ biểu diễn trung gian nào mà vẫn giữ đúng hợp đồng?
- Có bao nhiêu byte đi qua CPU cache, RAM và network?
- Mỗi copy tồn tại bao lâu và có bị giữ bởi queue không?
- Có thể truyền ownership hoặc reuse buffer an toàn không?
- Codec đang chiếm bao nhiêu phần trăm tổng latency/CPU?
- Đổi format có làm phát sinh schema/version hoặc debug cost mới không?

## 3. Định nghĩa rõ các loại chi phí

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Serialization/encoding** | Chuyển giá trị sang biểu diễn lưu hoặc truyền | Object → JSON text |
| **Deserialization/decoding** | Khôi phục giá trị từ biểu diễn nhận | JSON text → object |
| **Type conversion** | Đổi representation/miền giá trị | `number` → `float32` |
| **Layout conversion** | Đổi vị trí/trật tự lưu dữ liệu | AoS → SoA |
| **Copy** | Tạo payload mới độc lập hoặc ghi lại byte | `Uint8Array.slice()` |
| **View** | Mô tả vùng con chia sẻ backing storage | `Uint8Array.subarray()` |
| **Allocation** | Dành vùng nhớ cho object/array/buffer | `new Uint8Array(n)` |
| **Retention** | Giữ vùng nhớ còn reachable | Queue giữ buffer chưa gửi |
| **GC work** | Quản lý/thu hồi object không còn reachable | Nhiều object ngắn hạn |
| **I/O work** | Ghi/đọc qua mạng hoặc storage | Socket, file, database |

Một thao tác có thể thuộc nhiều loại. Ví dụ `JSON.stringify` vừa chuyển cấu trúc thành text vừa tạo chuỗi kết quả; `TextEncoder.encode` chuyển text thành UTF-8 và tạo `Uint8Array` mới.

### 3.1. Đừng lẫn wire bytes với heap bytes

Wire size là số byte thuộc payload được truyền/lưu; heap footprint gồm object metadata, strings, backing buffers, capacity dự trữ và reference. Một payload 1 MiB không bảo đảm chỉ dùng 1 MiB bộ nhớ tiến trình trong lúc encode.

### 3.2. Không suy ra allocation từ cú pháp

JavaScript engine có thể tối ưu một số biểu thức không thoát khỏi hàm, giữ buffer pool hoặc sao chép nội bộ. Không thể kết luận một object literal luôn tiêu đúng một số byte hay một lời gọi API luôn tạo đúng một native allocation. Dùng profiler để kiểm chứng.

## 4. JSON stringify và UTF-8 là hai bước khác nhau

`JSON.stringify` tạo **chuỗi JavaScript**. Để truyền qua API cần byte buffer, thường còn một bước encode UTF-8.

```ts
const order = {
  id: "D-001",
  quantity: 3,
  unitPriceVnd: 125000
};

const jsonText = JSON.stringify(order);
const utf8Bytes = new TextEncoder().encode(jsonText);

console.log(typeof jsonText); // "string"
console.log(utf8Bytes instanceof Uint8Array); // true
console.log(utf8Bytes.byteLength);
```

Đường đi khái niệm:

```text
Object
  |
  | JSON.stringify
  v
JavaScript String
  |
  | TextEncoder.encode
  v
Uint8Array (UTF-8 bytes)
  |
  | I/O API
  v
Network / file / message queue
```

Việc `JSON.stringify` đã chạy xong không có nghĩa dữ liệu đã ở dạng UTF-8; và chuỗi JSON có độ dài 1.000 ký tự không nhất thiết cần 1.000 byte UTF-8.

### 4.1. Unicode: ký tự, code unit và byte khác nhau

JavaScript `string.length` đếm UTF-16 code units. UTF-8 có quy tắc số byte riêng.

```ts
const examples = ["ABC", "é", "Đ", "🙂"];

const encoder = new TextEncoder();

for (const value of examples) {
  console.log({
    value,
    codeUnits: value.length,
    utf8Bytes: encoder.encode(value).byteLength
  });
}
```

Ví dụ `"🙂"` gồm hai UTF-16 code units nhưng bốn UTF-8 bytes. Với ID, category hay nội dung quốc tế, không dùng `string.length` làm độ dài trường UTF-8 trong binary protocol.

### 4.2. TextEncoder.encode tạo buffer mới

```ts
const encoder = new TextEncoder();
const first = encoder.encode("hello");
const second = encoder.encode("hello");

console.log(first === second); // false
```

Mỗi lần `encode` trả một typed array mới. Nếu tạo hàng triệu message ngắn mỗi giây, lượng allocation từ buffer có thể đáng đo. Nhưng chưa thể kết luận tái sử dụng luôn nhanh hơn; cần benchmark trên kích thước message và runtime mục tiêu.

### 4.3. TextEncoder.encodeInto: ghi vào buffer caller sở hữu

```ts
const encoder = new TextEncoder();
const target = new Uint8Array(32);

const result = encoder.encodeInto("Xin chào", target);

console.log(result.read);    // Số UTF-16 code units đã đọc
console.log(result.written); // Số UTF-8 bytes đã ghi

const payloadView = target.subarray(0, result.written);
```

`encodeInto` có thể tránh cấp một buffer payload riêng nếu caller đã có buffer đủ lớn. Tuy nhiên:

- `target` vẫn phải được cấp phát ở đâu đó.
- `payloadView` là object view nhỏ, chia sẻ backing buffer.
- Nếu target quá nhỏ, `read` có thể nhỏ hơn độ dài input; phải xử lý phần chưa ghi.
- Không gửi toàn bộ capacity nếu chỉ `written` bytes hợp lệ.
- Không reuse target khi consumer còn cần payload view cũ.

### 4.4. EncodeInto không tạo ra phép thuật zero-copy

Text đã ở UTF-16 và cần biến thành UTF-8: vẫn phải tính toán và ghi bytes. “Không allocate payload mới” không đồng nghĩa “không chuyển đổi” hay “không copy”. Giảm allocation và giảm CPU work là hai mục tiêu khác nhau.

## 5. JSON không phải bản sao trung thực của mọi object

JSON có hợp đồng giá trị khác với JavaScript runtime. Việc lựa chọn format ảnh hưởng không chỉ tốc độ mà cả **tính đúng đắn**.

### 5.1. Undefined và missing

```ts
console.log(JSON.stringify({ a: undefined, b: null }));
// {"b":null}

console.log(JSON.stringify([undefined, null]));
// [null,null]
```

Nếu nghiệp vụ cần phân biệt **missing**, **undefined** và **null**, JSON không biểu diễn cả ba theo cùng một cách. Cần schema hoặc tag rõ ở ranh giới.

### 5.2. Number và BigInt

```ts
console.log(JSON.stringify({ score: Number.NaN }));
// {"score":null}

console.log(JSON.stringify({ score: Infinity }));
// {"score":null}

// JSON.stringify({ id: 9007199254740993n })
// TypeError nếu không có quy tắc chuyển đổi tùy chỉnh.
```

Không dùng JSON `number` để truyền mọi số nguyên 64-bit mà kỳ vọng JavaScript giữ nguyên độ chính xác. Với ID lớn hoặc tiền tệ vượt số nguyên an toàn, dùng chuỗi decimal có schema hoặc binary integer format với decoder có hỗ trợ thích hợp.

### 5.3. Map, Set, Date và typed arrays

```ts
console.log(JSON.stringify(new Map([["x", 1]]));
// "{}" nếu không tự chuyển đổi Map.

console.log(JSON.stringify(new Set([1, 2])));
// "{}" nếu không tự chuyển đổi Set.

console.log(JSON.stringify({
  createdAt: new Date("2026-01-01T00:00:00.000Z")
}));
// Ngày thường xuất hiện dưới dạng ISO string.
```

Một `Date` khi parse JSON không tự trở về Date object. Tương tự, Map/Set/typed arrays cần conversion/schema do ứng dụng quyết định. Không coi `JSON.parse(JSON.stringify(value))` là một phép clone bảo toàn toàn bộ semantics.

### 5.4. Tham chiếu vòng tròn và chia sẻ tham chiếu

```ts
const a: { name: string; self?: unknown } = {
  name: "A"
};

a.self = a;

// JSON.stringify(a) gây lỗi vì vòng tham chiếu.
```

Ngay cả khi không có vòng, JSON không tự bảo tồn danh tính dùng chung. Hai property cùng trỏ một object có thể được serialize thành hai cấu trúc giá trị riêng; sau parse, không còn alias như ban đầu.

### 5.5. Thứ tự trường, canonicalization và hash

Một số protocol dùng JSON như chuỗi cần ký số hoặc băm. Không nên coi một cách stringify tùy ý là canonical JSON. Hợp đồng cần quy định:

- Thứ tự key.
- Chuẩn hóa chuỗi nếu cần.
- Cách biểu diễn number.
- Quy tắc escaping và xử lý dấu âm zero.
- Version/canonical format để mọi bên tạo cùng bytes.

Nếu chỉ cần trao đổi dữ liệu nghiệp vụ, không cần canonicalization quá mức; nếu dùng digital signature, byte-for-byte equivalence là yêu cầu nghiêm ngặt.

## 6. Bốn kiểu “copy” thường bị trộn lẫn

### 6.1. Copy shallow object

```ts
const src = { id: "E-01", meta: { level: 3 } };
const shallow = { ...src };

console.log(shallow !== src);       // true
console.log(shallow.meta === src.meta); // true
```

Object ngoài được tạo mới, nhưng nested object được chia sẻ. Đây không phải deep clone và không phải byte-copy theo nghĩa protocol.

### 6.2. Copy payload bằng slice

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const independent = bytes.slice(1, 3);
independent[0] = 99;

console.log(bytes[1]); // 20: vùng nguồn không đổi
```

`slice` tạo một `Uint8Array` với backing storage độc lập cho phần được chọn.

### 6.3. View bằng subarray

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const view = bytes.subarray(1, 3);
view[0] = 99;

console.log(bytes[1]); // 99: cùng backing storage
```

`subarray` không copy phần tử nhưng vẫn tạo một object view. View không có quyền sở hữu độc lập đối với payload; nếu caller giữ nó, backing buffer có thể tiếp tục còn reachable.

### 6.4. Buffer.from có overload khác nhau

Trong Node.js, `Buffer.from(typedArray)` thường sao chép các giá trị phần tử vào Buffer mới; còn `Buffer.from(arrayBuffer, byteOffset, length)` tạo view chia sẻ cùng backing store theo hợp đồng API.

```ts
// Ví dụ Node.js:
const bytes = Uint8Array.from([10, 20, 30]);

const copied = Buffer.from(bytes);

const shared = Buffer.from(
  bytes.buffer,
  bytes.byteOffset,
  bytes.byteLength
);

shared[0] = 77;

console.log(bytes[0]);  // 77: shared backing store
console.log(copied[0]); // 10: copied payload
```

Đọc đúng overload và offset. Dùng `Buffer.from(bytes.buffer)` mà bỏ byteOffset/byteLength có thể vô tình mở rộng view ra vùng không thuộc payload ban đầu.

## 7. Đường dữ liệu end-to-end và nơi phát sinh peak memory

Giả sử nhận một message JSON và sau đó chuyển sang cấu trúc SoA.

```mermaid
flowchart TD
  A["Network bytes"] --> B["UTF-8 decode: string"]
  B --> C["JSON.parse: object tree"]
  C --> D["Runtime validate/normalize"]
  D --> E["Pack: typed arrays SoA"]
  E --> F["System xử lý theo cột"]
  F --> G["Serialize output"]
```

Trong một số thời điểm, cả bytes nhận, chuỗi JSON, object tree và buffer SoA đều có thể còn reachable. Mức peak có thể lớn hơn nhiều so với byte-length payload.

### 7.1. Bộ nhớ tăng ở các “ranh giới chuyển đổi”

- Bytes → string: có thể tạo text mới.
- String → JSON object tree: tạo object/array/strings.
- DTO → typed arrays: cấp buffer và copy/convert giá trị.
- Typed arrays → DTO: tạo record nếu API cần biểu diễn dạng object.
- DTO → JSON string → bytes: lại tạo representation trung gian.
- Buffer → queue: có thể giữ buffer cho tới lúc I/O hoàn tất.

Số bản sao thật phụ thuộc API; sơ đồ là công cụ điều tra chứ không phải một khẳng định rằng mọi tầng nhất thiết copy.

### 7.2. Không đo mỗi một lời gọi stringify

Nếu `JSON.stringify` mất 1 ms nhưng phần tiếp theo tạo UTF-8 bytes, copy sang queue, compress và gửi mất thêm nhiều ms, chỉ đo stringify có thể tối ưu sai chỗ. Ngược lại nếu stringify chiếm 80% CPU của pipeline, đó là hotspot có căn cứ.

### 7.3. Kết quả nhận được phải quan sát

Một microbenchmark encode nhưng bỏ kết quả ngay có thể khác workload thật. Hãy tiêu thụ payload theo cách có ý nghĩa, kiểm tra round-trip và tính cả phần I/O hoặc queue nếu đó là mục tiêu end-to-end.

## 8. Ước lượng chi phí cấp phát và bộ nhớ

Đặt:

- `N`: số record trong batch.
- `S`: số byte wire format trung bình/record.
- `K`: số biểu diễn dữ liệu lớn có thể cùng sống.
- `C`: số batch đồng thời.
- `H`: overhead/runtime buffers và metadata.

Một ước lượng planning đơn giản:

\[
M_{\mathrm{payload}} \approx C \times K \times N \times S
\]

Tổng memory có thể lớn hơn vì các representation có footprint khác nhau và còn có `H`. **Không dùng công thức này như hạn mức chắc chắn** nếu không có bounds và measurement.

### 8.1. Ví dụ giả định

Một batch có 20.000 record, wire size trung bình 200 byte/record, tức khoảng 4 MB/batch. Nếu pipeline giữ một JSON string, một UTF-8 buffer và một buffer gửi, tổng payload tương đương có thể khoảng 12 MB, chưa tính object tree và string representation. Với 40 batch đồng thời, các peak có thể trở nên đáng kể.

Không tự suy ra JSON string trong heap luôn là đúng 4 MB. Runtime có nhiều representation và encoding; chỉ dùng phép nhân để lập ngân sách sơ bộ.

### 8.2. Allocation rate khác retained memory

Nếu encode một triệu event/s và tạo 200 byte buffer tạm/event theo giả định, allocation rate khoảng 200 MB/s. Nếu các buffer chỉ sống rất ngắn, retained set có thể nhỏ nhưng GC/allocator phải làm nhiều việc. Nếu queue giữ 10 giây payload, live memory có thể rất lớn ngay cả khi allocation rate không đổi.

### 8.3. Concurrency nhân peak

Giảm 2 MB cho mỗi batch có thể quan trọng khi có 500 batch in flight. Ngược lại, lưu buffer pool 100 MB cho một request hiếm có thể làm tăng memory baseline. Hãy đo peak theo concurrency và kích thước message thật.

## 9. JSON, text, binary: chọn theo hợp đồng

| Khía cạnh | JSON text | Nhị phân có schema |
| --- | --- | --- |
| Dễ đọc và debug | Tốt | Cần decoder/tools |
| Key names trên wire | Thường có | Có thể dùng field tags/offsets |
| Dữ liệu số khối lớn | Thường dài hơn raw numeric bytes | Có thể compact và đọc cột trực tiếp |
| Schema evolution | Cần quy tắc optional/default/version | Cần version/tags/compatibility tương ứng |
| Streaming/partial decode | Tùy parser và format framing | Có thể thiết kế để đọc từng frame |
| Allocation | Parse thường materialize object tree | Tùy decoder, có thể view/copy |
| Tính tương thích | Rộng | Phụ thuộc codec/thiết kế |
| Bảo mật | Cần giới hạn kích thước/depth/kiểu | Cần giới hạn length/count/offsets |
| SIMD/locality | Thường phải parse/pack | Có thể thuận lợi khi layout phù hợp |
| Khả năng ký/băm | Cần canonicalization nếu ký bytes | Cần canonical byte protocol |

Nhị phân không mặc định nhanh hơn JSON trong mọi workload. Một codec nhị phân tự viết có thể tốn nhiều branch, copy hoặc kiểm tra; thư viện JSON của engine có thể được tối ưu sâu.

### 9.1. Protobuf, CBOR, Avro và các format khác

Các định dạng và thư viện thường khác nhau về schema, framing, encoding số, backward compatibility và API zero-copy/view. Chọn format cần xét hệ sinh thái, chi phí vận hành, cách sinh code, tooling và benchmark trên payload thật; không suy từ tên format rằng mọi field đều luôn zero-copy.

### 9.2. Những dữ liệu vốn đã có dạng bytes

Ảnh, audio chunk, compressed payload hay tensor có thể đã ở typed-array/buffer format. Chuyển chúng thành JSON array số hoặc base64 có thể phát sinh nhiều chuyển đổi không cần thiết. Nếu giao thức cho phép truyền bytes nhị phân và metadata tách biệt, hãy cân nhắc giữ bytes ở dạng đó.

## 10. Base64 và các tầng encoding thêm

Base64 thường dùng khi binary phải đi qua một trường chỉ nhận text. Với `n` byte đầu vào, kích thước encoded ASCII về mặt ký tự là:

\[
4 \left\lceil \frac{n}{3} \right\rceil
\]

Với payload lớn, Base64 làm kích thước text tăng xấp xỉ 4/3 trước chi phí JSON escaping và wrapper. Ví dụ 3.000 byte trở thành 4.000 ký tự ASCII base64.

### 10.1. Base64 không phải nén

Base64 là mã hóa biểu diễn, không làm payload nhỏ đi và không che nội dung an toàn. Nó còn có thể yêu cầu buffer tạm cho encoding/decoding.

### 10.2. Bẫy nhiều tầng

```text
Raw bytes → Base64 string → JSON string
    → UTF-8 bytes → network
    → UTF-8 decode → JSON.parse
    → Base64 decode → raw bytes
```

Nếu giao thức có thể gửi binary frame, bỏ các tầng chuyển đổi này có thể giảm CPU/allocations và wire bytes. Nhưng cần bảo toàn metadata, xác thực loại nội dung và kiểm soát kích thước.

## 11. Format nhị phân cần ranh giới và version

Một số ứng dụng chỉ cần vài trường cố định nhưng lượng bản ghi lớn. Codec binary có thể mô tả rõ byte layout.

Ví dụ format minh họa cho **một batch dòng đơn hàng**:

| Phần | Kiểu | Kích thước | Ý nghĩa |
| --- | --- | ---: | --- |
| Magic | 4 byte | 4 | Xác nhận loại message: ASCII `DOP1` |
| Version | unsigned 8-bit | 1 | Bắt đầu với version 1 |
| Count | unsigned 16-bit BE | 2 | Số record |
| Mỗi record: ID length | unsigned 16-bit BE | 2 | Số byte UTF-8 của ID |
| Mỗi record: ID | UTF-8 | biến đổi | Không null terminator |
| Mỗi record: quantity | unsigned 32-bit BE | 4 | Số lượng |
| Mỗi record: unitPriceVnd | unsigned 32-bit BE | 4 | Giá đơn vị |

Sơ đồ:

```text
| D O P 1 | version | count |
| idLen | id UTF-8 bytes | quantity | unitPriceVnd |
| idLen | id UTF-8 bytes | quantity | unitPriceVnd |
| ...
```

**BE** nghĩa là big-endian, byte có trọng số cao ở trước. Chọn endianness phải được ghi trong protocol; không tùy tiện dựa vào byte order của CPU.

### 11.1. Hợp đồng cấp cao

- Tối đa 1.024 record.
- ID có 1 đến 256 byte UTF-8, không chứa surrogate chưa ghép.
- Quantity là số nguyên từ 0 đến 2^32−1.
- Price VND là số nguyên từ 0 đến 2^32−1.
- Tổng byte của packet không vượt 1 MiB.
- Mỗi packet phải có đúng một version đã hiểu.
- Decoder không chấp nhận dữ liệu thiếu, UTF-8 sai hoặc byte thừa.
- Business rule khác (ID unique, quantity dương, giới hạn giá thực tế) cần validation riêng.

Đây là protocol học tập. Nó không có checksum, authentication, message ID, compression flag hoặc schema registry. Không dùng trực tiếp cho traffic không tin cậy mà bỏ qua kiểm tra bối cảnh nghiệp vụ.

### 11.2. Tại sao length prefix?

Length prefix giúp decoder biết bao nhiêu byte thuộc ID. Nếu không có framing và length, decoder phải tìm delimiter hoặc suy định dạng; điều đó có thể tạo branch, scan hoặc lỗi khi dữ liệu chứa delimiter.

Length prefix là dữ liệu **không tin cậy**. Phải kiểm tra giới hạn trước khi dùng nó để cấp buffer hoặc tăng offset.

### 11.3. Giá trị integer và precision

Protocol dùng `uint32` để truyền quantity/price, không truyền số thực kiểu `Float32` vì tiền tệ thường cần semantics số nguyên. Nếu quantity × price có thể vượt `Number.MAX_SAFE_INTEGER`, tính tổng cần `BigInt` hoặc kiểm tra overflow theo hợp đồng; codec lưu trường đúng không có nghĩa mọi phép toán sau decode đều an toàn.

## 12. Encoder nhị phân: thiết kế hai pha

Một cách giảm grow/copy của output là:

1. **Validate** mọi record và encode chuỗi ID thành byte arrays.
2. **Tính kích thước chính xác** và kiểm tra quota.
3. **Cấp một output buffer** đúng kích thước.
4. **Ghi header và record** bằng `DataView` và `Uint8Array.set`.
5. **Trả payload** mà không tự tạo bản sao thứ hai.

Đổi lại, việc giữ trước ID bytes của mọi record tạo các buffer tạm. Đây là đánh đổi dễ hiểu: giảm grow của packet cuối nhưng vẫn cấp phát một `Uint8Array` cho mỗi ID. Sau khi có baseline đúng, có thể tối ưu bằng mã hóa vào workspace có ownership rõ nếu profiling cho thấy cần.

### 12.1. Type và giới hạn

```ts
type OrderRow = Readonly<{
  id: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const MAGIC = Uint8Array.of(68, 79, 80, 49); // DOP1
const VERSION = 1;
const MAX_ROWS = 1024;
const MAX_ID_BYTES = 256;
const MAX_PACKET_BYTES = 1024 * 1024;
const UINT32_MAX = 0xFFFFFFFF;
const HEADER_BYTES = 7;
const ROW_FIXED_BYTES = 2 + 4 + 4;
```

### 12.2. Kiểm tra chuỗi không có surrogate đơn lẻ

`TextEncoder` có quy tắc thay thế surrogate UTF-16 chưa ghép bằng ký tự U+FFFD. Nếu yêu cầu encode→decode giữ chính xác chuỗi ID gốc, cần từ chối trường hợp đó trước.

```ts
function hasLoneSurrogate(input: string): boolean {
  for (let i = 0; i < input.length; i++) {
    const cu = input.charCodeAt(i);

    if (cu >= 0xD800 && cu <= 0xDBFF) {
      const next = input.charCodeAt(++i);
      if (!(next >= 0xDC00 && next <= 0xDFFF)) {
        return true;
      }
      continue;
    }

    if (cu >= 0xDC00 && cu <= 0xDFFF) {
      return true;
    }
  }

  return false;
}
```

Nếu một high surrogate ở cuối chuỗi, `charCodeAt` trả `NaN` cho index kế tiếp và hàm từ chối. Nếu high surrogate được theo sau bởi low surrogate, cả hai được tiêu thụ. Nếu gặp low surrogate riêng lẻ, hàm cũng từ chối.

### 12.3. Kiểm tra trường số

```ts
function requireUint32(
  value: number,
  name: string
): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > UINT32_MAX
  ) {
    throw new RangeError(
      name + " phải là unsigned 32-bit integer"
    );
  }
}
```

Không dựa vào `DataView.setUint32` để báo lỗi overflow: JavaScript có thể chuyển đổi giá trị thành số nguyên 32-bit khi ghi; validation trước khi ghi giúp giữ hợp đồng.


### 12.4. Encoder hoàn chỉnh có kiểm tra kích thước

```ts
function encodeOrders(
  rows: readonly OrderRow[]
): Uint8Array {
  if (rows.length > MAX_ROWS) {
    throw new RangeError("Quá nhiều bản ghi");
  }

  const encoder = new TextEncoder();
  const ids: Uint8Array[] = [];

  let totalBytes = HEADER_BYTES;

  // Pha 1: validate, mã hóa ID và tính kích thước.
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      typeof row.id !== "string" ||
      row.id.length === 0 ||
      hasLoneSurrogate(row.id)
    ) {
      throw new RangeError("ID không hợp lệ tại " + i);
    }

    requireUint32(row.quantity, "quantity");
    requireUint32(row.unitPriceVnd, "unitPriceVnd");

    const idBytes = encoder.encode(row.id);

    if (
      idBytes.byteLength === 0 ||
      idBytes.byteLength > MAX_ID_BYTES
    ) {
      throw new RangeError("ID UTF-8 quá dài tại " + i);
    }

    ids.push(idBytes);
    totalBytes += ROW_FIXED_BYTES + idBytes.byteLength;

    if (totalBytes > MAX_PACKET_BYTES) {
      throw new RangeError("Packet vượt kích thước tối đa");
    }
  }

  // Pha 2: chỉ cấp output sau khi validate hết input.
  const output = new Uint8Array(totalBytes);
  const view = new DataView(output.buffer);

  output.set(MAGIC, 0);
  view.setUint8(4, VERSION);
  view.setUint16(5, rows.length, false); // big-endian

  let offset = HEADER_BYTES;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const idBytes = ids[i];

    view.setUint16(
      offset,
      idBytes.byteLength,
      false
    );
    offset += 2;

    output.set(idBytes, offset);
    offset += idBytes.byteLength;

    view.setUint32(offset, row.quantity, false);
    offset += 4;

    view.setUint32(offset, row.unitPriceVnd, false);
    offset += 4;
  }

  if (offset !== totalBytes) {
    throw new Error("Invariant encoder: byte count lệch");
  }

  return output;
}
```

Trong ví dụ này:

- `ids` giữ các buffer ID tạm cho toàn batch.
- `output` chỉ được cấp sau khi biết kích thước.
- `output.set` copy ID bytes một lần vào packet.
- `DataView` giúp điều khiển endianness rõ ràng.
- Không có việc grow packet nhiều lần trong vòng lặp.
- Không có allocation per-record cho phần số trong output, nhưng vẫn có các object ID byte arrays và những thứ khác do runtime tạo.

**Không thể gọi encoder “zero allocation” hay “zero copy”: nó có cấp phát ID bytes/output và có copy ID vào output.** Nếu profiling cho thấy allocations của `ids` đáng kể, hãy thử giao thức hai-pass phù hợp hoặc workspace với `encodeInto`; chỉ giữ thay đổi sau benchmark.

### 12.5. Kiểm tra transaction của bước encode

Nếu một record không hợp lệ, encoder phải từ chối. Bản code trên validate mọi record trước khi tạo output packet. Tuy nhiên, nếu caller tự mutate `rows` giữa hai pha (hoặc có getter có side effect), dữ liệu ở pha hai có thể khác pha một.

Hợp đồng của encoder giả định mảng/record không bị mutate đồng thời trong một lần encode. Có thể:

- Cấm mutation trong call và giữ ownership trong một thread.
- Sao chép dữ liệu đầu vào cần thiết sang snapshot trước pha hai.
- Encode một-pass vào buffer tăng trưởng có kiểm soát khi snapshot quá đắt.
- Gắn version hoặc transaction boundary nếu dữ liệu đến từ shared state.

TypeScript `readonly` chỉ là kiểm tra tại thời điểm biên dịch và không bảo đảm dữ liệu bất biến ở runtime.

## 13. Decoder nhị phân: xác thực trước khi cấp phát

Decoder nhận bytes có thể đến từ network, file hoặc storage không tin cậy. Một length prefix giả có thể khiến mã thử cấp mảng lớn, đọc vượt buffer hoặc bỏ qua byte thừa.

Hợp đồng decoder:

1. Kiểm tra packet size trước khi giải mã.
2. Kiểm tra magic/version.
3. Giới hạn count trước khi tạo array.
4. Với mỗi record, kiểm tra còn đủ bytes cho length và giá trị số.
5. Kiểm tra ID length, UTF-8 và thông tin miền.
6. Không chấp nhận byte thừa.
7. Chỉ trả kết quả khi toàn packet hợp lệ.

### 13.1. Decoder có bounds checking

```ts
function decodeOrders(
  packet: Uint8Array
): OrderRow[] {
  if (
    packet.byteLength < HEADER_BYTES ||
    packet.byteLength > MAX_PACKET_BYTES
  ) {
    throw new RangeError("Kích thước packet không hợp lệ");
  }

  // Không giả định packet bắt đầu tại offset 0
  // của ArrayBuffer gốc.
  const view = new DataView(
    packet.buffer,
    packet.byteOffset,
    packet.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Magic không hợp lệ");
    }
  }

  const version = view.getUint8(4);
  if (version !== VERSION) {
    throw new Error("Không hỗ trợ version " + version);
  }

  const count = view.getUint16(5, false);
  if (count > MAX_ROWS) {
    throw new RangeError("Số record vượt giới hạn");
  }

  const decoder = new TextDecoder(
    "utf-8",
    { fatal: true, ignoreBOM: true }
  );
  const rows: OrderRow[] = [];

  let offset = HEADER_BYTES;

  function requireBytes(length: number): void {
    if (
      !Number.isSafeInteger(length) ||
      length < 0 ||
      length > packet.byteLength - offset
    ) {
      throw new RangeError("Packet bị cắt hoặc length sai");
    }
  }

  for (let i = 0; i < count; i++) {
    requireBytes(2);
    const idLength = view.getUint16(offset, false);
    offset += 2;

    if (idLength === 0 || idLength > MAX_ID_BYTES) {
      throw new RangeError("Độ dài ID không hợp lệ");
    }

    requireBytes(idLength + 8);

    const idView = packet.subarray(
      offset,
      offset + idLength
    );

    // fatal=true từ chối UTF-8 sai.
    // ignoreBOM=true bảo toàn ký tự BOM nếu là dữ liệu ID.
    const id = decoder.decode(idView);

    if (id.length === 0) {
      throw new Error("ID sau decode rỗng");
    }

    offset += idLength;

    const quantity = view.getUint32(offset, false);
    offset += 4;

    const unitPriceVnd = view.getUint32(offset, false);
    offset += 4;

    rows.push({ id, quantity, unitPriceVnd });
  }

  if (offset !== packet.byteLength) {
    throw new Error("Packet chứa byte thừa");
  }

  return rows;
}
```

Bản decoder này tạo:

- Array `rows` có tối đa `MAX_ROWS` entry.
- Một object cho mỗi record.
- Chuỗi JavaScript cho ID.
- Các view `subarray` dùng làm đầu vào decode, không sao chép phần tử.
- Các object nhỏ như `DataView`, `TextDecoder`.

Nếu consumer chỉ cần lọc/tổng hợp, có thể thiết kế decoder xuất vào SoA hoặc callback theo từng record để tránh materialize toàn bộ array. Nhưng streaming output cần định nghĩa lỗi ở record sau có thể xảy ra khi record trước đã được xử lý; nếu cần atomicity toàn packet, phải validate toàn bộ trước khi commit side effects.

### 13.2. Kiểm tra round-trip

```ts
const inputRows: OrderRow[] = [
  { id: "D-001", quantity: 3, unitPriceVnd: 125000 },
  { id: "Đ-002", quantity: 1, unitPriceVnd: 89000 },
  { id: "🙂", quantity: 0, unitPriceVnd: 0 }
];

const bytes = encodeOrders(inputRows);
const restored = decodeOrders(bytes);

if (restored.length !== inputRows.length) {
  throw new Error("Round-trip sai số record");
}

for (let i = 0; i < inputRows.length; i++) {
  const before = inputRows[i];
  const after = restored[i];

  if (
    before.id !== after.id ||
    before.quantity !== after.quantity ||
    before.unitPriceVnd !== after.unitPriceVnd
  ) {
    throw new Error("Round-trip khác tại " + i);
  }
}
```

Không dùng riêng việc kiểm tra bytes có độ dài lớn hơn 0 làm correctness gate. Cần đối chiếu mọi trường, thứ tự và quy tắc miền.

### 13.3. Chú ý Unicode và ID

Format lưu UTF-8 hợp lệ và trả chuỗi Unicode theo code point. Nó không tự chuẩn hóa NFC/NFD; hai cách biểu diễn Unicode có thể nhìn giống nhau nhưng khác bytes. Nếu ID yêu cầu canonical normalization, hãy định nghĩa ở bước validate/normalize và dùng thống nhất hai bên.

### 13.4. Decoder không tự xác thực nguồn gốc

Kiểm tra magic, version và length **không bảo đảm** packet đến từ nguồn đáng tin, chưa bị giả mạo hoặc không chứa giá trị nghiệp vụ sai. Nếu protocol đi qua môi trường không tin cậy, cần authentication/integrity thích hợp, phân quyền và kiểm tra domain, bên ngoài bài toán byte layout.

## 14. Tính kích thước, reserve và buffer growth

Có ba chiến lược encode phổ biến.

| Chiến lược | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Tính trước đúng kích thước | Một buffer output, không grow | Có thể phải duyệt hai lần hoặc giữ bytes tạm |
| Buffer tăng capacity | Một lượt encode, linh hoạt | Grow/copy, capacity dư và peak |
| Stream từng chunk | Giữ mỗi chunk nhỏ, hỗ trợ backpressure | Framing, nhiều lệnh I/O, partial failure |

### 14.1. Hai-pass không luôn rẻ nhất

Nếu ID là UTF-8 variable-length, không thể tính byte length chính xác từ `string.length`. Có thể encode từng ID để đo rồi giữ bytes tạm, như ví dụ trên. Nếu muốn không giữ mảng ID bytes, có thể tính độ dài qua phép duyệt chuỗi, rồi encode lần hai, nhưng tốn thêm CPU.

Lựa chọn phải dựa trên payload length distribution, allocation profile, peak memory và throughput.

### 14.2. Growth factor và tổng copy

Một buffer grow mỗi lần chỉ đủ thêm một record có thể copy lại dữ liệu rất nhiều lần. Grow theo hệ số giảm số lần copy nhưng tăng capacity dự trữ và peak khi thay buffer.

Ví dụ growth:

```ts
function nextCapacity(
  current: number,
  required: number,
  maxCapacity: number
): number {
  if (
    !Number.isSafeInteger(current) ||
    !Number.isSafeInteger(required) ||
    !Number.isSafeInteger(maxCapacity) ||
    current < 0 ||
    current > maxCapacity ||
    required < 0 ||
    maxCapacity < required
  ) {
    throw new RangeError("Capacity không hợp lệ");
  }

  let capacity = Math.min(maxCapacity, Math.max(64, current));

  while (capacity < required) {
    capacity = Math.min(maxCapacity, capacity * 2);
    if (capacity < required && capacity === maxCapacity) {
      throw new RangeError("Không đủ capacity");
    }
  }

  return capacity;
}
```

Hàm nêu chính sách doubling đơn giản, chưa tự cấp buffer. Khi áp dụng còn phải kiểm tra giới hạn typed array/ArrayBuffer của runtime và memory budget.

### 14.3. Byte length khác capacity

```ts
const output = new Uint8Array(4096);
const usedBytes = 300;

const payload = output.subarray(0, usedBytes);
```

`payload.byteLength` là 300, nhưng backing buffer vẫn 4.096 byte. Nếu queue giữ `payload` lâu, có thể giữ nguyên cả backing buffer 4.096 byte. Một payload view nhỏ không chứng minh retained memory nhỏ.

### 14.4. Giảm peak khi nhiều request

Nếu có 100 request encode đồng thời, mỗi request dùng hai buffer 8 MiB trong lúc grow, peak có thể rất cao. Cần giới hạn concurrency, max packet size, output queue và bytes in flight.

## 15. “Zero-copy” nghĩa là không copy payload ở đoạn nào?

Từ *zero-copy* thường bị dùng quá rộng. Một API tạo view không copy payload trong bộ nhớ, nhưng những lớp sau có thể copy khi enqueue, kernel send, TLS, compression hoặc serialize.

### 15.1. Subarray là zero-copy **về payload của view**

```ts
const full = new Uint8Array([1, 2, 3, 4, 5]);
const part = full.subarray(1, 4);

part[0] = 99;

console.log(full[1]); // 99
```

Đây là bằng chứng `part` chia sẻ backing buffer, không phải bằng chứng toàn bộ pipeline gửi `part` qua network không có copy.

### 15.2. View có thể giữ buffer lớn

```ts
function sliceHeaderView(
  hugePacket: Uint8Array
): Uint8Array {
  return hugePacket.subarray(0, 8);
}
```

Nếu caller giữ view 8 bytes lâu dài, toàn backing buffer lớn có thể vẫn reachable. Khi chỉ cần header lưu lâu, copy 8 bytes bằng `slice` có thể giảm retained memory, dù làm thêm một allocation.

Đây là ví dụ **copy có thể tốt hơn view** theo lifetime contract.

### 15.3. Transfer ownership giữa worker

Trong môi trường hỗ trợ:

```ts
const buffer = new ArrayBuffer(4096);
const payload = new Uint8Array(buffer);

// API Worker postMessage với transfer list:
worker.postMessage({ buffer }, [buffer]);

// Sau khi transfer thành công, backing buffer ở bên
// gửi bị detach. Không tiếp tục dùng payload để đọc/ghi.
```

Transfer có thể tránh copy payload giữa các ngữ cảnh, nhưng caller phải chấp nhận mất quyền truy cập ở bên gửi. Metadata khác có thể vẫn được structured clone. Không gọi transfer nếu cần tiếp tục dùng cùng buffer bên gửi.

### 15.4. SharedArrayBuffer và đồng bộ

`SharedArrayBuffer` cho phép truy cập chung mà không cần sao chép payload giữa các worker. Đổi lại cần memory-ordering protocol, atomic flags/barrier, quyền ghi theo phase và quy tắc lifetime. Nếu không, reader có thể thấy dữ liệu chưa ghi xong hoặc bị ghi đồng thời.

Không chọn shared memory chỉ vì “zero-copy”; cost đồng bộ và correctness phải được tính.

## 16. Sự khác nhau giữa encoding và compression

Encoding quyết định biểu diễn giá trị trên wire. Compression cố gắng giảm kích thước bytes dựa trên tính lặp/thống kê của dữ liệu.

```text
Domain data
   |
   | serialize
   v
Serialized bytes
   |
   | compress (tùy chọn)
   v
Compressed bytes
   |
   | send/store
   v
Receiver
   |
   | decompress
   v
Serialized bytes
   |
   | deserialize
   v
Domain data
```

Compression có thể giảm network/storage bytes nhưng tăng CPU, temporary buffers, độ trễ và khả năng bị giải nén quá kích thước.

### 16.1. Khi compression có thể giúp

- Payload lớn và có tính lặp cao.
- Network/storage bandwidth là nút thắt.
- Chấp nhận thêm CPU/latency.
- Codec hỗ trợ stream/chunk có bounds rõ.
- Lợi ích nén đo được trên dữ liệu thật.

### 16.2. Khi compression có thể không đáng

- Message rất nhỏ, overhead khởi tạo lớn.
- Dữ liệu đã nén hoặc entropy cao.
- CPU là nút thắt.
- p95 latency rất chặt.
- Việc nén/giải nén buộc tạo thêm bản sao lớn.

### 16.3. Decompression bomb

Bản nén có thể nhỏ nhưng giải nén ra dữ liệu rất lớn. Decoder phải đặt giới hạn **decoded output bytes**, CPU/time budget và nesting/depth nếu format có cấu trúc lồng nhau. Không kiểm tra mỗi compressed input size rồi tin output sẽ nhỏ.

## 17. Streaming/chunked serialization

Với dataset lớn, tạo một JSON string khổng lồ rồi encode thành một buffer có thể gây peak cao. Streaming cho phép emit chunks theo thứ tự.

Một hướng thiết kế:

```text
Source batches
   |
   v
Validate / normalize chunk
   |
   v
Encode chunk to bounded buffer
   |
   v
Await sink/backpressure
   |
   v
Release/reuse workspace after sink done
```

### 17.1. JSON streaming đòi hỏi framing hợp lệ

Không thể đơn giản nối các JSON objects với nhau rồi gọi `JSON.parse` như một document hợp lệ nếu không có format framing. Có thể dùng:

- JSON Lines/NDJSON: mỗi dòng là một JSON value, với quy tắc newline/escaping rõ.
- JSON array streaming: ghi dấu mở, dấu phân cách và dấu đóng chính xác.
- Length-prefixed frames cho mỗi message.
- Một format nhị phân hỗ trợ frame/chunk.

### 17.2. Ví dụ NDJSON với backpressure

```ts
type RowSink = (bytes: Uint8Array) => Promise<void>;

async function emitNdjson<T>(
  source: AsyncIterable<T>,
  sink: RowSink
): Promise<void> {
  const encoder = new TextEncoder();

  for await (const row of source) {
    const text = JSON.stringify(row);

    if (typeof text !== "string") {
      throw new TypeError(
        "Row không thể biểu diễn thành JSON text"
      );
    }

    const bytes = encoder.encode(text + "\n");

    // Sink phải hoàn tất dùng bytes trước khi Promise resolve
    // nếu caller có ý định tái sử dụng buffer.
    await sink(bytes);
  }
}
```

Ví dụ này vẫn allocate ít nhất chuỗi JSON và buffer UTF-8 mỗi dòng. Ưu điểm chính là không materialize toàn bộ tập dữ liệu. Các sản phẩm thực tế cần giới hạn bytes/row, deadline, retry, framing, error handling và input validation; `JSON.stringify` có thể throw với BigInt/circular reference.

### 17.3. Sink không trả về đồng nghĩa xong?

Một API `write` có thể chỉ enqueue bytes rồi resolve trước khi consumer thực sự xử lý. Khi muốn reuse buffer, phải đọc đúng contract: **Promise resolve có nghĩa bytes được copy, được ghi, hay mới chỉ được xếp hàng?**

Nếu API giữ tham chiếu đến buffer cho tới callback/event hoàn tất, reuse sớm có thể khiến dữ liệu truyền bị thay đổi. Không tự suy từ chữ `await` rằng ownership đã được trả lại.

### 17.4. Backpressure không tự áp giới hạn upstream

`await sink` điều tiết producer trong vòng lặp này, nhưng source/network broker vẫn có thể buffer vô hạn trước đó. Cần kiểm soát end-to-end: max queued bytes, concurrency, retry, spill-to-disk và lỗi overload.

## 18. Batching giảm overhead nhưng tăng working set

Thay vì gửi 1 record mỗi lần, một batch có thể chứa 1.000 record. Lợi ích có thể là:

- Ít header/protocol overhead hơn trên mỗi record.
- Ít lần gọi encoder/sink hoặc transaction.
- Tăng thông lượng nhờ truy cập tuần tự.
- Dễ tận dụng layout cột cho numeric workload.

Đổi lại:

- Batch càng lớn, buffer và peak càng cao.
- Một record lỗi có thể làm cả batch thất bại nếu atomic.
- Hủy hoặc retry một batch lớn có thể tốn kém.
- Latency của record đầu tiên tăng nếu phải chờ đủ batch.
- Có thể phát sinh chunk copy hoặc compression buffer lớn.

### 18.1. Cân bằng batch theo budget

Đặt `B` là byte tối đa/batch và `C` là số batch in flight. Dung lượng payload tối đa đang giữ ít nhất cùng bậc `B × C`, chưa tính nhiều representation/copy và buffer dự trữ. Đặt quota cho cả hai, không chỉ số record.

### 18.2. Phân nhóm theo schema và version

Batch nhiều loại message cần framing cho từng loại hoặc schema union rõ. Đừng chỉ đặt length mà bỏ version/type tags; decoder có thể giải nhầm field khi schema thay đổi.

## 19. Parse/validate/normalize/encode: sắp thứ tự để tránh lãng phí

Một pipeline có thể là:

```mermaid
flowchart LR
  A["Input unknown"] --> B["Bounds + parse"]
  B --> C["Validate schema"]
  C --> D["Normalize domain"]
  D --> E["Encode"]
  E --> F["Output bytes"]
```

Một tối ưu hữu ích là **từ chối đầu vào lỗi càng sớm càng có thể trong khi vẫn đúng hợp đồng**:

- Kiểm tra max byte size trước parse.
- Kiểm tra count/depth trước cấp cấu trúc lớn nếu parser hỗ trợ.
- Kiểm tra field type/range trước packing thành typed array.
- Tránh tạo output buffer khi đã biết input invalid.
- Khi message hợp lệ, có thể stream/chunk để tránh giữ mọi record.

### 19.1. Validation không phải việc tùy chọn cho performance

Nếu dữ liệu bên ngoài chưa tin cậy, loại bỏ validation để benchmark nhanh hơn là thay đổi điều kiện an toàn/tính đúng. Có thể benchmark riêng compute-only sau validation, nhưng báo cáo end-to-end phải tính validation nếu production phải làm.

### 19.2. Normalize một lần, dùng nhiều lần

Nếu nhiều system cần cùng một conversion từ JSON string sang domain code, có thể normalize tại boundary một lần rồi tái dùng cấu trúc đã xác thực trong phạm vi hợp lệ. Đừng để mỗi system tự parse lại hoặc chuyển cùng trường nhiều lần nếu profiling cho thấy overhead.

### 19.3. Tránh materialize khi chỉ cần aggregate

Nếu receiver chỉ cần đếm/tổng hợp, một streaming decoder có callback hoặc accumulator có thể tránh tạo mảng record trung gian. Nhưng phải quyết định atomicity: nếu record thứ 999 sai, kết quả của 998 record trước đã commit hay toàn batch rollback? Đây là hợp đồng quan trọng hơn vài microsecond.

## 20. AoS ↔ SoA, ECS và serializing cột dữ liệu

Trong ứng dụng ECS hoặc xử lý số theo lô, dữ liệu nội bộ có thể ở SoA:

```ts
type MotionSoA = {
  entityIds: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
};
```

Nếu JSON API yêu cầu mỗi entity là object `{ id, x, y, vx, vy }`, cần materialize một dạng AoS/DTO hoặc một encoder biết cách đọc trực tiếp các cột.

### 20.1. Hai đường đi

```text
Đường A:
  SoA → AoS objects → JSON.stringify → UTF-8 → network

Đường B:
  SoA → schema-aware binary encoder → bytes → network
```

Đường B có thể bỏ bước tạo object AoS nếu schema phù hợp; nhưng có thể thêm versioning, endian conversion, padding, checksum và tooling cost. Không kết luận thắng chỉ vì số bước nhìn ít hơn.

### 20.2. Snapshot ECS phải xác định identity và lifetime

Entity ID nội bộ có thể là slot index + generation, không phải ID bền vững để lưu dài hạn. Khi serialize world:

- Dùng stable/persistent ID nếu cần load lại lâu dài.
- Hoặc định nghĩa snapshot scope/epoch nếu chỉ truyền runtime state cùng session.
- Chọn component set cần ghi rõ.
- Đảm bảo không serialize trong lúc component table đang bị structural change không được đồng bộ.
- Định nghĩa thiếu component, default và schema version.

### 20.3. Kiểu Float32 và tiền tệ

Một số cột vị trí phù hợp Float32 theo tolerance mô phỏng. Nhưng giá tiền VND, IDs và số đếm không nên âm thầm chuyển sang Float32 nếu phải chính xác. Mỗi cột cần hợp đồng numeric riêng.

## 21. Sao chép có thể đúng và rẻ hơn sửa ownership

Không phải mọi copy đều cần loại bỏ.

Ví dụ một decoder trả view vào buffer nhận 64 MiB nhưng consumer chỉ cần giữ 16 byte header qua nhiều phút. Giữ view có thể giữ nguyên backing buffer lớn. Copy 16 byte để dùng lâu có thể tiết kiệm retained memory.

Một số copy hợp lý khác:

- Snapshot bất biến cho cross-thread consumer.
- Tránh aliasing khi một system ghi buffer mà system khác vẫn đọc.
- Ranh giới security hoặc tenant cần tách vùng nhớ.
- Đảm bảo một value sau decode không bị sửa ngoài ý muốn.
- Tách lifetime của message khỏi buffer pool đang reuse.
- Giảm thời gian nắm giữ tài nguyên I/O.

**Tối ưu đúng là chọn nơi copy có ý nghĩa và nơi chia sẻ an toàn, không phải đạt số copy tuyệt đối bằng 0.**

## 22. Giới hạn input: độ sâu, độ dài, tỷ lệ giải nén và quota

Một decoder an toàn phải coi input có thể sai hoặc cố ý tạo áp lực tài nguyên.

| Rủi ro | Biện pháp kiểm soát |
| --- | --- |
| Packet bytes quá lớn | Max input bytes trước parse |
| Count khổng lồ | Max records trước cấp array |
| ID/string quá dài | Max UTF-8 bytes và validation |
| Nested JSON sâu | Giới hạn depth/shape sau parse hoặc parser có quota |
| Binary length sai | Kiểm tra remaining bytes trước mọi read/copy |
| Integer overflow | Validate miền trước encode, kiểm tra phép tính sau decode |
| Unsupported version | Từ chối hoặc route decoder tương thích |
| Dữ liệu nén cực lớn sau giải nén | Max decompressed bytes và resource budget |
| Queue sink vô hạn | Backpressure, max queued bytes |
| CPU bị giữ quá lâu | Deadline/time budget theo ứng dụng |
| Duplicate message | ID/idempotency policy |
| Partial frame | Framing parser có trạng thái và bounds |

### 22.1. Không tin vào length prefix

Length prefix chỉ là giá trị do bên gửi cung cấp. Nếu code cấp mảng theo length trước khi kiểm tra giới hạn, một packet rất nhỏ có thể yêu cầu một allocation cực lớn.

### 22.2. Max count và max total bytes phải cùng tồn tại

Một packet có nhiều record ngắn và một packet có ít record cực dài tạo rủi ro khác nhau. Giới hạn count không thay cho byte limit, và byte limit không thay cho nested depth/CPU budget.

### 22.3. Quota không thay authentication

Packet đúng schema vẫn có thể là request không được phép. Authentication, authorization, replay protection và policy ở application boundary là trách nhiệm riêng.


## 23. Đo riêng từng pha và đo toàn pipeline

Một đường encode/decode có thể gồm:

```mermaid
flowchart LR
  A["Dữ liệu miền"] --> B["Validate / normalize"]
  B --> C["Serialize"]
  C --> D["UTF-8 / binary bytes"]
  D --> E["Compress / queue / I/O"]
  E --> F["Receive / decompress"]
  F --> G["Decode / validate"]
```

Đo riêng từng pha giúp tìm hotspot; đo đầu cuối mới trả lời tối ưu có ý nghĩa với sản phẩm hay không.

| Mốc đo | Câu hỏi |
| --- | --- |
| Validate | Từ chối input sai có tốn nhiều CPU? |
| Normalize/project | Có materialize dữ liệu trung gian không cần thiết? |
| Serialize | JSON.stringify hoặc binary encoder tốn bao lâu? |
| UTF-8 conversion | TextEncoder tạo bao nhiêu buffer mới? |
| Copy/pack | Có bao nhiêu byte được sao chép? |
| Compression | Giảm wire size có bù CPU và memory? |
| Enqueue/send | Queue giữ buffer bao lâu? |
| Receive/decompress | Decoding bytes và decompression có tốn CPU? |
| Parse/validate decoded | Có bảo toàn cùng schema và domain? |
| End-to-end | p50/p95/p99, throughput, peak RSS và GC? |

### 23.1. Thước đo nên có

- Bytes trên wire theo record/batch.
- Records/s và packets/s.
- Encode, decode, compression và transport latency.
- Allocation rate hoặc allocation profiling.
- Heap used, external/ArrayBuffer và RSS nếu runtime có.
- Peak memory trong lúc parse/encode/grow/queue.
- GC pause time và p95/p99 latency.
- Số batch/bytes đang in flight.
- Tỷ lệ packet bị từ chối do schema, size hoặc version.
- CPU và memory khi sink chậm.

### 23.2. Không chỉ đo một lời gọi

Nếu stringify mất 1 ms nhưng UTF-8 encode, copy và gửi tốn 8 ms, tối ưu stringify có thể cải thiện tổng thời gian ít. Nếu codec chiếm phần lớn CPU, nó mới là mục tiêu có cơ sở.

## 24. Benchmark encode có warm-up và nhiều sample

Một microbenchmark JavaScript cần warm-up, nhiều mẫu và sử dụng kết quả, thay vì đo một lần rồi kết luận.

### 24.1. Tóm tắt median và p95

```ts
function percentile(
  sorted: readonly number[],
  p: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(p) ||
    p < 0 || p > 1
  ) {
    throw new RangeError("Percentile không hợp lệ");
  }

  const index = Math.max(
    0,
    Math.ceil(p * sorted.length) - 1
  );

  return sorted[index];
}

function summarizeMs(samples: readonly number[]) {
  if (samples.length === 0) {
    throw new RangeError("Không có sample");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 === 0
    ? (sorted[middle - 1] + sorted[middle]) / 2
    : sorted[middle];

  return {
    minMs: sorted[0],
    medianMs: median,
    p95Ms: percentile(sorted, 0.95),
    maxMs: sorted[sorted.length - 1]
  };
}
```

### 24.2. Harness

```ts
type BenchmarkCase = Readonly<{
  name: string;
  run: () => number;
}>;

function benchmark(
  testCase: BenchmarkCase,
  warmupRounds = 20,
  sampleCount = 30,
  roundsPerSample = 5
) {
  if (
    !Number.isSafeInteger(warmupRounds) ||
    warmupRounds < 0 ||
    !Number.isSafeInteger(sampleCount) ||
    sampleCount < 1 ||
    !Number.isSafeInteger(roundsPerSample) ||
    roundsPerSample < 1
  ) {
    throw new RangeError("Cấu hình benchmark sai");
  }

  let checksum = 0;

  for (let i = 0; i < warmupRounds; i++) {
    checksum += testCase.run();
  }

  const samples: number[] = [];

  for (let sample = 0; sample < sampleCount; sample++) {
    const start = performance.now();

    for (let i = 0; i < roundsPerSample; i++) {
      checksum += testCase.run();
    }

    samples.push(
      (performance.now() - start) / roundsPerSample
    );
  }

  return {
    name: testCase.name,
    ...summarizeMs(samples),
    sampleCount,
    checksum
  };
}
```

`checksum` khiến output được quan sát, nhưng không bảo đảm runtime không có tối ưu hóa khác. Hàm `run` phải thực hiện cùng workload ở mỗi lượt. Nếu nó mutate input, cần reset có quy tắc; quyết định rõ reset nằm trong hay ngoài vùng đo.

### 24.3. So sánh JSON UTF-8 và codec nhị phân

```ts
const fixture: OrderRow[] = Array.from(
  { length: 1000 },
  (_, i) => ({
    id: "D-" + i,
    quantity: (i % 20) + 1,
    unitPriceVnd: 50000 + (i % 100)
  })
);

const jsonEncoder = new TextEncoder();

const jsonCase: BenchmarkCase = {
  name: "JSON + UTF-8",
  run: () => {
    const jsonText = JSON.stringify({
      version: VERSION,
      rows: fixture
    });
    const bytes = jsonEncoder.encode(jsonText);
    return bytes.byteLength;
  }
};

const binaryCase: BenchmarkCase = {
  name: "Binary DOP1",
  run: () => {
    const bytes = encodeOrders(fixture);
    return bytes.byteLength;
  }
};

const jsonResult = benchmark(jsonCase);
const binaryResult = benchmark(binaryCase);

console.log(jsonResult);
console.log(binaryResult);
```

Hai ca này chỉ đo **encode ra bytes**. Chúng chưa so decode, runtime schema validation, compression, network, lưu trữ hay tính tương thích.

### 24.4. Correctness gate trước timing

```ts
function assertRowsEqual(
  expected: readonly OrderRow[],
  actual: readonly OrderRow[]
): void {
  if (expected.length !== actual.length) {
    throw new Error("Sai số bản ghi");
  }

  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];

    if (
      a.id !== b.id ||
      a.quantity !== b.quantity ||
      a.unitPriceVnd !== b.unitPriceVnd
    ) {
      throw new Error("Sai bản ghi tại " + i);
    }
  }
}

assertRowsEqual(fixture, decodeOrders(encodeOrders(fixture)));
```

Với JSON cũng phải có decoder và schema validation tương đương. `JSON.parse` tự nó không xác thực hợp đồng kiểu, miền và version. Không công bố “binary nhanh hơn JSON” từ encode-only khi ứng dụng cần round-trip.

### 24.5. Quan sát bộ nhớ trong Node.js

```ts
function memorySnapshot(label: string) {
  const m = process.memoryUsage();

  return {
    label,
    rssBytes: m.rss,
    heapUsedBytes: m.heapUsed,
    heapTotalBytes: m.heapTotal,
    externalBytes: m.external,
    arrayBufferBytes: m.arrayBuffers
  };
}
```

Ví dụ này dành cho Node.js, không chạy trực tiếp trong mọi browser. Snapshot trước/sau không đo tổng byte đã cấp phát hay peak ở giữa. Dùng allocation profiler/sampling nếu cần nguồn allocation và retained references.

### 24.6. Kiểm soát nhiễu

- Warm-up cùng kiểu và phân bố dữ liệu.
- Dùng nhiều sample, ghi median/p95.
- Luân phiên thứ tự hai biến thể.
- Không tạo fixture chỉ cho một bên trong vùng đo.
- Không `console.log` trong vòng loop đo.
- Không chạy nhiều benchmark CPU-bound song song.
- Thử nhiều kích thước và phân bố dữ liệu thật.
- Ghi runtime/OS/hardware/commit/seed.
- Không ép GC tùy tiện ở một ca rồi so với ca khác.
- Đo thêm cold-start nếu runtime gọi codec không thường xuyên.

## 25. Đọc kết quả benchmark theo workload

Bảng sau **chỉ là ví dụ giả định**, không phải số đo thực tế:

| Phương án | Encode p50 | Decode p50 | Peak tạm | Wire size |
| --- | ---: | ---: | --- | --- |
| JSON + UTF-8 | 2,4 ms | 3,0 ms | Trung bình | 300 KiB |
| Binary hai pha | 1,7 ms | 2,1 ms | Trung bình | 180 KiB |
| Binary grow buffer | 1,9 ms | 2,1 ms | Có thể cao khi grow | 180 KiB |
| Chunked streaming | 2,7 ms tổng | Theo chunk | Thấp nếu queue có bound | Phụ thuộc framing |

Cách đọc:

- Binary có thể giảm wire size nhưng cần schema/version tooling.
- Hai-pass tránh copy do grow nhưng giữ ID bytes trung gian.
- Streaming có thể tăng tổng CPU nhưng giảm peak.
- Đo p95/p99 là cần thiết nếu ứng dụng nhạy latency.
- Lợi ích nhỏ hơn nhiễu giữa các sample chưa đủ để giữ tối ưu.

### 25.1. Speedup và giảm thời gian

\[
\text{Speedup} =
\frac{T_{\mathrm{base}}}{T_{\mathrm{new}}}
\]

\[
\text{Time reduction} =
\frac{T_{\mathrm{base}} - T_{\mathrm{new}}}
{T_{\mathrm{base}}} \times 100\%
\]

Nếu 5 ms còn 4 ms, speedup là 1,25× và thời gian giảm 20%, không phải cùng một đại lượng.

### 25.2. Phần thời gian không tối ưu vẫn tồn tại

Nếu encode chỉ chiếm 10% total time, dù encode nhanh gấp hai, total time chỉ giảm tối đa khoảng 5% khi các pha khác giữ nguyên. Đừng chấp nhận binary format rất phức tạp chỉ vì một microbenchmark encode nhanh hơn 2× khi encode không phải nút thắt.

## 26. Case study: đồng bộ trạng thái mô phỏng ECS

Giả sử một server cần gửi 100.000 vị trí entity mỗi giây. Data nội bộ ở SoA gồm ID và hai cột Float32.

### 26.1. JSON qua DTO

```ts
type PositionDto = Readonly<{
  id: number;
  x: number;
  y: number;
}>;

function buildDtos(
  ids: Uint32Array,
  x: Float32Array,
  y: Float32Array,
  count: number
): PositionDto[] {
  if (
    !Number.isSafeInteger(count) ||
    count < 0 ||
    count > ids.length ||
    count > x.length ||
    count > y.length
  ) {
    throw new RangeError("count không hợp lệ");
  }

  const result: PositionDto[] = [];

  for (let i = 0; i < count; i++) {
    result.push({
      id: ids[i],
      x: x[i],
      y: y[i]
    });
  }

  return result;
}
```

Đường đi thường: SoA → DTO objects → JSON string → UTF-8 buffer → transport.

### 26.2. Encoder binary đọc cột trực tiếp

Nếu giao thức nhận schema cố định, encoder có thể ghi `id` bằng `DataView.setUint32` và `x, y` bằng `setFloat32`, trực tiếp từ các cột, không materialize 100.000 DTO mới.

Nhưng phải định nghĩa:

- Framing, version, count, endian.
- Entity ID là runtime handle, network ID hay persistent ID?
- Tick/time của snapshot, full state hay delta update?
- Sai số Float32/NaN/Infinity có được chấp nhận?
- Memory view còn hợp lệ trong lúc encode?
- Structural changes của ECS có được thực hiện đồng thời?
- Packet size quota và cơ chế chia chunks.

### 26.3. Không chỉ so number of allocations

Nếu ứng dụng chỉ truyền một lần rồi bỏ, việc chuyển AoS↔SoA có thể không đáng. Nếu một snapshot SoA còn được dùng trong nhiều system và batch, chi phí pack có thể được phân bổ. Benchmark phải dùng cùng số entity, numeric precision, compression setting và output semantics.

## 27. Schema evolution có chi phí

Một codec nhị phân không có version có thể diễn giải sai dữ liệu sau khi schema thay đổi.

| Thay đổi | Vấn đề |
| --- | --- |
| Thêm field optional | Decoder cũ có bỏ qua hay đọc sai offset? |
| Đổi uint32 sang uint64 | Precision và layout thay đổi |
| Đổi đơn vị mét sang centimet | Cùng bytes nhưng nghĩa khác |
| Thêm enum value | Decoder cũ xử lý unknown thế nào? |
| Đổi ID sang persistent ID | Cần remap và migration |
| Đổi endian/framing | Hỏng toàn bộ offset |
| Đổi JSON missing/null policy | Mất phân biệt giá trị |
| Đổi Unicode normalization | Hash/ID có thể đổi |

Format DOP1 của bài chỉ hỗ trợ version 1. Khi có version 2, cần decoder riêng hoặc migration protocol; không tùy tiện đọc dữ liệu v2 bằng offsets của v1.

Quá trình migrate có thể đòi hỏi giữ **bản cũ và bản mới cùng sống**, copy nhiều lần và tăng peak. Đo đúng workload nhiều version nếu sản phẩm phải hỗ trợ compatibility lâu dài.


## 28. Bảng kiểm trước khi tối ưu mã hóa

### 28.1. Hợp đồng dữ liệu

- [ ] Xác định input/output domain và round-trip semantics.
- [ ] Phân biệt missing, null, undefined và các giá trị JSON không biểu diễn trực tiếp.
- [ ] Chọn numeric width/endianness, chính sách overflow và sai số float.
- [ ] Quy định UTF-8, Unicode normalization và độ dài theo byte.
- [ ] Có schema version, framing và quy tắc unknown fields.
- [ ] Có giới hạn bytes, count, depth và decompression output.
- [ ] Validate mọi length trước khi tăng offset hoặc cấp buffer.
- [ ] Decoder từ chối packet truncated hoặc trailing bytes ngoài hợp đồng.
- [ ] Có test malformed UTF-8, byte order, zero-length và max-length.
- [ ] Có policy khi decode failure xảy ra giữa batch.

### 28.2. Copy, allocation và ownership

- [ ] Biết chỗ nào copy payload, chỗ nào tạo view.
- [ ] Phân biệt `slice` copy payload với `subarray` chia sẻ vùng nhớ.
- [ ] Tạo Node Buffer đúng overload và byte offset.
- [ ] View nhỏ không giữ backing buffer lớn ngoài lifetime cần thiết.
- [ ] Workspace/pool chỉ reuse sau khi consumer không còn đọc.
- [ ] Transfer không dùng lại buffer đã detach.
- [ ] Shared memory có synchronization protocol rõ.
- [ ] Grow có peak memory budget và giới hạn capacity.
- [ ] Packet/batch/queue/concurrency có byte quota.
- [ ] Copy phục vụ snapshot/isolation vẫn được giữ khi cần.

### 28.3. Benchmark và quyết định

- [ ] Có reference codec và round-trip test.
- [ ] Đo cả encode và decode trên cùng data/schema.
- [ ] Đo text→bytes, copy, compression và I/O.
- [ ] Có warm-up, nhiều sample, median/p95.
- [ ] Có data nhỏ/lớn, Unicode và trường hợp biên.
- [ ] Đo allocation rate, GC, peak RSS/external khi phù hợp.
- [ ] Có benchmark end-to-end, không chỉ kernel.
- [ ] Lợi ích vượt nhiễu và bù maintenance/versioning cost.
- [ ] Loại bỏ biến thể phức tạp không tạo lợi ích.

## 29. Lỗi thường gặp khi chuyển đổi và tuần tự hóa

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi stringify đã có UTF-8 bytes | Bỏ sót conversion và allocation | Đo thêm TextEncoder |
| Dùng `string.length` làm UTF-8 length | Sai length prefix với Unicode | Dùng byteLength UTF-8 |
| Không validate trước `setUint32` | Chuyển đổi ngoài miền âm thầm | Check integer/range |
| Bỏ `byteOffset` cho `DataView` | Đọc sai packet từ view | Dùng buffer, offset, length |
| Coi `subarray` là copy | Aliasing/stale data | Rõ view lifetime |
| Giữ view nhỏ từ buffer lớn | Retain cả backing buffer | Copy phần nhỏ cần giữ |
| Reuse buffer khi sink chưa dùng xong | Corrupt dữ liệu phát ra | Completion/ownership |
| Tin count/length từ network | Resource exhaustion | Quota trước allocation/read |
| Bỏ qua byte thừa | Chấp nhận malformed frame | Strict framing |
| Không xử lý partial frame | Mất/đọc sai record | State machine và tests |
| Tin kiểu TypeScript cho JSON input | Nhận runtime values ngoài schema | Validate `unknown` |
| Không version khi đổi schema | Decoder đọc sai offset | Version/migration |
| Nén mọi message nhỏ | CPU/latency tăng | Đo theo kích thước |
| Chỉ giới hạn compressed bytes | Decompression bomb | Giới hạn decoded bytes |
| Cho rằng zero-copy = zero-allocation | Bỏ qua view/metadata/retention | Phân biệt payload copy |
| Chỉ đo encode-only | Bỏ qua decode/copy/I/O | Đo toàn pipeline |
| Không so round-trip | Tăng tốc bằng cách bỏ dữ liệu | Correctness gate |
| Chỉ nhìn average memory | Peak/OOM vẫn xảy ra | Đo peak/concurrency |
| Đổi binary quá sớm | Tăng compatibility/debug cost | Profile rồi quyết định |

## 30. Bài tập thực hành

### Bài 1 — Liệt kê representation

API chuyển object → JSON.stringify → TextEncoder.encode → Buffer.from(Uint8Array) → queue. Hãy liệt kê những representation có thể cùng sống. Ở đâu có nguy cơ copy? Đo thế nào để không suy đoán?

### Bài 2 — Độ dài UTF-8

Protocol ghi length vào `uint16` rồi ghi UTF-8 bytes. Vì sao `id.length` không đúng khi ID chứa `"Đ"`, `"é"` hoặc emoji? Viết cách tính byte length.

### Bài 3 — View hay copy?

Receiver đọc 8 byte header từ packet 64 MiB và giữ header suốt một ngày. So `packet.subarray(0, 8)` và `packet.slice(0, 8)` về allocation/copy và retained memory.

### Bài 4 — Buffer.from overload

`bytes = parent.subarray(100, 150)`. Nếu tạo Node Buffer từ `bytes.buffer` mà không có offset/length, điều gì sai? Viết cách tạo view đúng 50 bytes.

### Bài 5 — Tính packet length

Format DOP1: header 7 byte; mỗi record gồm 2 byte ID length, `L_i` byte ID, 8 byte cho hai số. Viết công thức total size với `N` record và tính size cho 3 ID lengths 2, 3, 5.

### Bài 6 — Truncated packet

Bỏ byte cuối của packet hợp lệ. Decoder phải làm gì? Vì sao không commit một phần nếu batch yêu cầu atomicity?

### Bài 7 — Versioning

Protocol v2 thêm trường discount sau price. Nếu thiếu version/framing, decoder v1 có thể nhầm điều gì? Nêu hai chiến lược migration.

### Bài 8 — UTF-8 hỏng

Thay một byte ID bằng `0xFF`. `TextDecoder("utf-8", { fatal: true })` nên làm gì? Vì sao silent replacement U+FFFD có thể làm ID sai?

### Bài 9 — Benchmark công bằng

So JSON+UTF-8 và binary trên batch 1.000 và 100.000 record. Mô tả correctness gate, warm-up, samples, median/p95, heap/RSS/GC và các mốc parse/encode/copy/queue/decode.

### Bài 10 — Lợi ích đầu cuối

Binary encode nhanh gấp 2 nhưng encode chỉ chiếm 8% total latency. Cải thiện đầu cuối lý thuyết nếu những pha khác giữ nguyên là bao nhiêu? Vì sao thực tế có thể thấp hơn?

### Bài 11 — NDJSON và backpressure

Source gửi 30.000 record/s nhưng sink chỉ xử lý 10.000 record/s. Queue không giới hạn sẽ ra sao? Thiết kế quotas, backpressure và retry.

### Bài 12 — Decompression bomb

Payload nén 50 KiB nhưng giải nén thành 300 MiB. Vì sao max input bytes không đủ? Nêu ba tài nguyên cần giới hạn.

### Bài 13 — Snapshot ECS

Một ECS lưu runtime `index + generation` và Position/Velocity ở SoA. Khi save để load sau restart, bạn dùng ID nào và encode những field/version nào? Tại sao view trực tiếp tới working buffer có thể không an toàn?

### Bài 14 — Giữ hay bỏ tối ưu?

Codec mới giảm wire bytes 35% và encode time 20%, nhưng tăng peak memory 60%, p95 tệ hơn 12% và code khó debug hơn. Khi nào nên giữ, sửa hoặc bỏ?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Object, JSON string, UTF-8 bytes, Node Buffer và queued payload có thể cùng sống. `Buffer.from(Uint8Array)` thường copy; queue/network cũng có thể copy. Dùng allocation profiler, memory snapshots và timing từng pha.

**Bài 2.** `string.length` đếm UTF-16 code units, UTF-8 có byte count khác. Dùng `new TextEncoder().encode(id).byteLength`; validate không vượt giới hạn length prefix.

**Bài 3.** `subarray` không copy payload nhưng có thể giữ backing buffer 64 MiB reachable; `slice` copy 8 byte vào buffer độc lập. Nếu header sống lâu, copy nhỏ thường có lợi về retained memory.

**Bài 4.** `Buffer.from(bytes.buffer)` có thể lộ vùng trước/sau 50 byte. Dùng `Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength)` để tạo view chia sẻ đúng vùng; `Buffer.from(bytes)` tạo bản sao độc lập.

**Bài 5.** `7 + Σ(10 + L_i) = 7 + 10N + ΣL_i`; với 2,3,5: `7 + 30 + 10 = 47 byte`.

**Bài 6.** Từ chối packet do thiếu byte; khi yêu cầu atomic batch, không commit record đầu nếu record sau lỗi. Validate toàn bộ trước commit hoặc có rollback phù hợp.

**Bài 7.** V1 có thể đọc bytes discount như record khác hoặc báo trailing bytes. Thêm version và decoder riêng v1/v2, hoặc dùng tagged fields và migration tại boundary.

**Bài 8.** Decoder fatal ném lỗi, không thay bằng ký tự U+FFFD. Với identifier, silent replacement có thể thay ID và làm sai lookup/quyền truy cập.

**Bài 9.** Cùng logical records; round-trip đầy đủ và runtime schema validation trước timing. Warm-up, nhiều sample, đo encode/decode/bytes/peak/GC; chạy nhiều kích thước và đo cả end-to-end.

**Bài 10.** Từ 100 đơn vị, 8 đơn vị encode giảm còn 4, tổng thành 96: cải thiện khoảng 4% khi các pha khác giữ nguyên. Copy, GC và queue cost có thể làm lợi ích thấp hơn.

**Bài 11.** Queue tăng ròng 20.000 record/s và có thể OOM. Dùng backpressure, max queued bytes, bounded concurrency, durable overflow hoặc overload response; retry có deadline/idempotency.

**Bài 12.** Kích thước output có thể lớn gấp nhiều lần input. Giới hạn decompressed bytes, CPU/time budget và memory/concurrency; thêm parser depth nếu nội dung lồng nhau.

**Bài 13.** Dùng persistent/network ID phù hợp thay slot runtime nếu load qua restart. Ghi schema/version, IDs, units, numeric width, component set và relations. Snapshot phải qua barrier hoặc copy để tránh dữ liệu đổi giữa encode.

**Bài 14.** Nếu memory peak và p95 là chỉ số chính, nên sửa hoặc bỏ. Chỉ giữ với workload bị giới hạn bandwidth khi budgets cho phép, correctness không đổi và benchmark end-to-end chứng minh giá trị.

</details>

## 31. Thuật ngữ và kết luận

- **Serialization/encoding:** chuyển dữ liệu sang biểu diễn lưu hoặc truyền.
- **Deserialization/decoding:** khôi phục dữ liệu từ biểu diễn nhận.
- **Wire format:** cấu trúc bytes/text của message.
- **UTF-8:** mã hóa Unicode bằng byte có độ dài biến đổi.
- **Byte length:** số byte payload, khác `string.length`.
- **Buffer:** vùng nhớ chứa bytes hoặc phần tử kiểu cố định.
- **View:** tham chiếu vào vùng backing buffer, có thể chia sẻ.
- **Copy:** tạo payload độc lập hoặc ghi bytes sang vùng khác.
- **Zero-copy:** tránh copy payload ở một đoạn cụ thể, không tự loại bỏ mọi allocation.
- **Transfer:** chuyển ownership backing buffer sang ngữ cảnh khác.
- **Shared memory:** vùng nhớ truy cập chung cần synchronization.
- **Allocation rate:** memory được cấp phát trên đơn vị thời gian.
- **Retained set:** dữ liệu còn được giữ bởi references.
- **Peak memory:** mức memory lớn nhất trong khoảng đo.
- **Framing:** quy tắc phân tách các messages.
- **Length prefix:** trường ghi byte length của payload tiếp theo.
- **Endianness:** thứ tự byte của giá trị nhiều byte.
- **Canonicalization:** quy tắc tạo một biểu diễn bytes xác định khi cần ký/băm.
- **Schema evolution:** thay đổi schema qua version.
- **Compression:** nén để giảm bytes, đổi lấy CPU/memory.
- **Backpressure:** điều tiết producer khi downstream chậm.
- **Batching:** gom nhiều bản ghi xử lý/truyền trong một lượt.
- **SoA:** Structure of Arrays, các trường nằm trong cột riêng.
- **ECS:** Entity–Component–System.
- **SIMD:** xử lý nhiều lane dữ liệu trong một chỉ thị.
- **Correctness gate:** kiểm chứng kết quả trước khi so tốc độ.
- **Round-trip:** encode rồi decode, so với dữ liệu đầu.
- **End-to-end benchmark:** đo toàn pipeline, không chỉ codec kernel.

**Kết luận:** Tối ưu tuần tự hóa không đơn thuần là chọn JSON hay binary. Chi phí thực phát sinh khi dữ liệu đổi representation, cấp buffer, copy, nén, giữ queue và giải mã. View có thể tránh copy nhưng giữ backing memory lớn; copy nhỏ đôi khi giảm retained memory. Với DOP, hãy định nghĩa data contract tại boundary, kiểm tra version/length/byte order và ownership, giới hạn tài nguyên, đo mọi pha cùng pipeline đầu cuối. Chỉ giữ tối ưu khi round-trip correctness được bảo toàn và lợi ích throughput, latency hoặc memory đủ lớn để bù độ phức tạp và chi phí tương thích.
