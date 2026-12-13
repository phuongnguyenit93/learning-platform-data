# Thứ tự byte, độ rộng trường và tương thích nền tảng

**Tuần tự hóa** (*serialization*) biến dữ liệu logic thành chuỗi byte để lưu trữ hoặc truyền qua ranh giới tiến trình, ngôn ngữ, hệ điều hành hay phần cứng. Trong bộ nhớ ứng dụng, một trường có thể là `number`, `long`, `uint32_t` hoặc một thuộc tính của đối tượng; nhưng khi thành tệp hay thông điệp nhị phân, bên nhận chỉ nhìn thấy **byte và quy tắc diễn giải byte**. Nếu hai bên không thống nhất thứ tự byte, độ rộng trường và cách căn chỉnh, chúng có thể đọc cùng một chuỗi byte thành những giá trị hoàn toàn khác nhau.

Trong **Data Oriented Programming (DOP)**, hợp đồng dữ liệu cần tách khỏi cách bố trí tối ưu bên trong. Ta có thể lưu tiến độ học tập dưới dạng mảng đối tượng (**AoS**), các cột số liên tiếp (**SoA**), những khối **AoSoA** hoặc thành phần trong **ECS**; nhưng dữ liệu ghi xuống tệp hay gửi qua mạng nên tuân theo **một định dạng được mô tả tường minh**. Việc thay cấu trúc nội bộ không buộc các chương trình tiêu thụ phải biết kích thước `struct`, kiểu số mặc định hay byte order của máy chủ.

Bài thuộc chương **Tuần tự hóa**, tập trung vào ba yếu tố nền tảng: **thứ tự byte** (*endianness*), **độ rộng và dấu của trường** (*field width/signedness*) và **tính tương thích giữa các nền tảng** (*cross-platform compatibility*). Ví dụ chính dùng một bản ghi tiến độ nhị phân dài 28 byte, mã hóa bằng TypeScript `DataView` và đọc tương đương bằng Java. Từ đó ta xem xét padding, số lớn, chuỗi UTF-8, phiên bản giao thức, giới hạn kích thước và kiểm thử liên ngôn ngữ.

> **Ý chính:** Không nên coi ảnh bộ nhớ của một đối tượng là giao thức tuần tự hóa. Hãy định nghĩa *trường nào, rộng bao nhiêu bit, có dấu hay không, theo thứ tự byte nào, có đơn vị gì và nằm ở offset nào*. Sau đó dùng bộ chuyển đổi tại ranh giới để giữ hợp đồng ổn định khi cách lưu dữ liệu bên trong thay đổi.

## 1. Dữ liệu logic, biểu diễn trong RAM và chuỗi byte là ba tầng khác nhau

Xét một bản ghi tiến độ học tập:

```ts
type LessonProgress = Readonly<{
  learnerId: number;
  lessonId: number;
  secondsSpent: number;
  completed: boolean;
  updatedAtMs: bigint;
}>;
```

Đây mới là **mô hình logic**. `secondsSpent` tính bằng giây, `completed` là trạng thái hoàn thành, `updatedAtMs` là số mili giây kể từ Unix epoch (UTC). Các định danh minh họa là số nguyên không âm; hệ thống thật có thể dùng chuỗi, UUID hoặc các khóa khác.

Mô hình này có thể được lưu dưới nhiều dạng:

| Tầng | Ví dụ | Trách nhiệm |
|---|---|---|
| **Dữ liệu logic** | `secondsSpent = 300`, `completed = true` | Định nghĩa ý nghĩa, đơn vị, miền giá trị và bất biến. |
| **Bố trí nội bộ** | Object TypeScript, `struct` C++, SoA hoặc chunk ECS | Tối ưu cách truy cập, cache, số lần cấp phát, vòng đời bộ nhớ. |
| **Biểu diễn trao đổi** | Dãy byte có `secondsSpent` ở offset 16, dài 4 byte, big-endian | Cho mọi bên nhận diễn giải cùng thông tin theo hợp đồng. |

Nếu lấy các byte từ một đối tượng C++ rồi gửi nguyên vẹn, kết quả có thể chứa padding, phụ thuộc ABI và thứ tự byte của CPU. Nếu gửi thẳng `Float32Array.buffer` trong JavaScript, bên nhận còn phải biết kiểu phần tử, byte order, offset và độ dài của vùng chứa. **Tách tầng** cho phép tối ưu nội bộ mà không phát tán những ràng buộc vật lý đó ra bên ngoài.

## 2. Endianness: cùng một số, nhiều cách sắp byte

Một byte có 8 bit. Một số nguyên 32 bit chứa **4 byte**; khi đặt bốn byte ấy vào bộ nhớ hay chuỗi truyền, ta phải quyết định byte có trọng số cao nhất xuất hiện trước hay sau.

Ví dụ số `0x12345678` có bốn byte theo trọng số là `12`, `34`, `56`, `78` (viết theo hệ 16):

```text
Giá trị số: 0x12345678

Big-endian (byte trọng số cao trước):
    offset:       0    1    2    3
    byte (hex):  12   34   56   78

Little-endian (byte trọng số thấp trước):
    offset:       0    1    2    3
    byte (hex):  78   56   34   12
```

Với **big-endian**, chuỗi byte được đọc từ trái qua phải theo thứ tự byte có trọng số giảm dần. Với **little-endian**, byte có trọng số thấp nhất nằm ở offset nhỏ nhất. Hai dạng mã hóa cùng **một giá trị**; sai lầm xảy ra khi bên nhận *dùng quy tắc khác* với bên gửi.

Chẳng hạn `12 34 56 78` giải mã thành `0x12345678` khi xem là big-endian, nhưng thành `0x78563412` khi xem là little-endian. Điều này không phải “mất mát dữ liệu do truyền mạng”; nó là **không thống nhất hợp đồng giải mã**.

| Thuật ngữ | Ý nghĩa | Điều cần nhớ |
|---|---|---|
| **Host byte order** | Cách CPU/runtime biểu diễn những giá trị nhiều byte trong bộ nhớ vật lý. | Có thể khác giữa kiến trúc; không nên suy ra từ ngôn ngữ lập trình. |
| **Wire byte order** | Thứ tự byte do giao thức/tệp quy định. | Phải được công bố tường minh và giữ ổn định. |
| **Network byte order** | Theo quy ước lịch sử của nhiều giao thức mạng, thường là big-endian. | Không đồng nghĩa mọi giao thức mới hay mọi payload đều phải big-endian. |

Nhiều CPU phổ biến chạy ở chế độ little-endian, nhưng không có lý do để một định dạng lưu trữ tự chọn theo host. Một giao thức có thể quy định **big-endian** cho tất cả số nhiều byte, hoặc quy định **little-endian** như một số định dạng nhị phân khác. **Chọn một quy tắc, ghi rõ và kiểm thử** quan trọng hơn tranh luận thứ tự nào “đúng” tuyệt đối.

## 3. Độ rộng trường: `int` không phải hợp đồng trao đổi

Để các nền tảng hiểu cùng một bản ghi, cần quy định **số bit**, **dấu** và **miền giá trị** cho từng trường. Không nên viết trong đặc tả chỉ là “một số nguyên” vì một `int` ở ngôn ngữ này không nhất thiết cùng độ rộng hoặc cách biểu diễn với kiểu ở ngôn ngữ khác.

| Kiểu wire | Số byte | Miền giá trị | Lưu ý khi dùng |
|---|---:|---|---|
| `u8` | 1 | 0 đến 255 | Flags, mã trạng thái, phiên bản; không bị ảnh hưởng byte order. |
| `u16` | 2 | 0 đến 65.535 | Cần quy định big- hay little-endian. |
| `u32` | 4 | 0 đến 4.294.967.295 | Có thể đọc chính xác bằng JavaScript `number`. |
| `i32` | 4 | −2.147.483.648 đến 2.147.483.647 | Cần quy định biểu diễn số có dấu; với giao thức này giả sử two's complement. |
| `u64` | 8 | 0 đến 2⁶⁴ − 1 | JavaScript nên dùng `bigint` để giữ nguyên mọi giá trị; Java cần cách hiểu unsigned. |
| `f32` IEEE 754 | 4 | Số thực dấu phẩy động độ chính xác đơn | Cần quy định byte order và chính sách `NaN`, `Infinity`, `−0` nếu có. |
| `f64` IEEE 754 | 8 | Số thực độ chính xác kép | Không dùng làm số nguyên chính xác tùy ý vượt 2⁵³ − 1. |

Kiểu `number` của JavaScript thường là **IEEE 754 binary64**. Nó biểu diễn chính xác số nguyên trong khoảng `−(2⁵³ − 1)` đến `2⁵³ − 1`; vì vậy, một `u64` tổng quát **không thể luôn chuyển an toàn thành `number`**. `BigInt` phù hợp với số nguyên 64 bit nhưng `JSON.stringify()` không trực tiếp mã hóa `bigint` như JSON number; giao diện JSON thường phải chọn một chuỗi thập phân hoặc một quy ước có schema rõ.

Trong Java, `byte` và `long` là kiểu có dấu; `ByteBuffer.getInt()` trả `int` có dấu và `getLong()` trả `long` có dấu. Nếu wire chứa `u32`, có thể chuyển biểu diễn bit của `int` thành miền không dấu bằng `Integer.toUnsignedLong(...)`. Với `u64`, có thể giữ 64 bit trong `long` và dùng `Long.toUnsignedString(...)` hoặc `BigInteger` khi cần miền giá trị không dấu đầy đủ. Không được mặc định một `long` dương có thể biểu diễn mọi `u64`.

### Miền giá trị và đơn vị cũng phải được thống nhất

Một trường `secondsSpent` ở wire dạng `u32` chỉ chứa được từ 0 đến `2³² − 1` giây. Cần **từ chối hoặc chuyển sang phiên bản có kiểu lớn hơn** nếu giá trị vượt miền, không để hàm ép kiểu âm thầm cắt bit. Tương tự, `timestamp` cần chỉ rõ **giây hay mili giây**, epoch nào và dùng múi giờ nào cho biểu diễn hiển thị. Số nguyên có đúng byte order vẫn có thể sai dữ liệu gấp một nghìn lần nếu một phía dùng giây và phía kia dùng mili giây.

## 4. Padding, alignment và ABI: không gửi nguyên `struct`

Một lỗi tương thích rất thường gặp là giả định rằng kích thước cấu trúc trong RAM bằng tổng kích thước các trường:

```cpp
#include <cstdint>

struct RecordInMemory {
    std::uint8_t status;   // 1 byte payload
    std::uint32_t seconds; // 4 byte payload
};
```

Tổng payload là **5 byte**, nhưng trên nhiều ABI `sizeof(RecordInMemory)` có thể là **8 byte** vì compiler chèn padding trước trường `seconds` để bảo đảm căn chỉnh. Bố trí cụ thể phụ thuộc hệ biên dịch, ABI, quy tắc đóng gói và căn chỉnh; không nên mặc định luôn là 8 byte.

```text
Một bố trí bộ nhớ khả dĩ:

offset:  0        1    2    3      4    5    6    7
field:   status  padding padding padding  seconds (4 byte)

Hợp đồng wire 5 byte có thể quy định:
offset:  0       1    2    3    4
field:   status  seconds (big-endian)
```

Trong giao thức, **offset là một phần hợp đồng**. Nếu một chương trình ghi trực tiếp `sizeof(struct)` byte, một chương trình khác có thể đọc nhầm padding hoặc những byte không có ý nghĩa. Vùng padding cũng không nên được gửi như thông tin tin cậy, vì nội dung padding không nhất thiết được xác định bởi giá trị các trường.

Ngoài padding còn có nhiều khác biệt khác:

- **ABI và alignment:** kích thước đối tượng, cách xếp bit-field và quy tắc căn chỉnh không mặc định giống nhau giữa compiler/nền tảng.
- **Con trỏ và tham chiếu:** địa chỉ RAM trong tiến trình gửi không có nghĩa trong tiến trình nhận.
- **Vtable, object header, GC metadata:** các cấu trúc runtime không thuộc dữ liệu nghiệp vụ và không phải định dạng trao đổi.
- **Trường hợp mã hóa số thực:** ngoài kích thước và byte order, cần xét định dạng IEEE 754, `NaN` và quy tắc làm tròn.
- **Chuỗi:** đối tượng `String`/`std::string` không phải trực tiếp một chuỗi UTF-8 có độ dài xác định.

Một lựa chọn an toàn là **ghi từng trường bằng các thao tác chuyển đổi tường minh**; không dùng `reinterpret_cast` nguyên `struct` thành byte stream như định dạng lâu dài, ngay cả khi thử nghiệm trên hai máy hiện tại cho kết quả giống nhau.

## 5. Thiết kế một hợp đồng nhị phân 28 byte

Ta xây một định dạng minh họa cho **một bản ghi tiến độ học tập**. Để tập trung vào byte order và width, `learnerId` và `lessonId` là số nguyên không dấu 32 bit. Nếu miền nghiệp vụ dùng UUID hoặc chuỗi, cần một schema khác hoặc bảng ánh xạ định danh rõ ràng.

**Quy ước của phiên bản 1:** các trường nhiều byte dùng **big-endian**, offset tính từ byte đầu bản ghi, không có padding, kích thước đúng **28 byte**.

| Offset (byte) | Kích thước | Trường | Kiểu wire | Quy tắc |
|---:|---:|---|---|---|
| 0–3 | 4 | `magic` | Bốn byte cố định | ASCII `DOP1`, tương ứng `44 4F 50 31` (hex). |
| 4 | 1 | `version` | `u8` | Chính xác `1`. |
| 5 | 1 | `flags` | `u8` | Bit 0 biểu diễn `completed`; bit 1–7 phải bằng 0 trong V1. |
| 6–7 | 2 | `reserved` | `u16` BE | Phải bằng 0 trong V1. |
| 8–11 | 4 | `learnerId` | `u32` BE | Mã học viên. |
| 12–15 | 4 | `lessonId` | `u32` BE | Mã bài học. |
| 16–19 | 4 | `secondsSpent` | `u32` BE | Thời gian học, đơn vị **giây**. |
| 20–27 | 8 | `updatedAtMs` | `u64` BE | Mili giây tính từ Unix epoch UTC. |

Tổng độ dài: `4 + 1 + 1 + 2 + 4 + 4 + 4 + 8 = 28 byte`. Những phần trống dành cho phiên bản tương lai được đặt về 0, không được dùng âm thầm để phát dữ liệu mới dưới danh nghĩa V1.

```text
       0        4   5   6   8       12      16      20        28
       |--------|---|---|---|-------|-------|-------|---------|
       | MAGIC  |ver|flag|res|learner| lesson|seconds|timestamp|
       | 4 byte | 1 | 1 | 2 | 4 byte | 4 byte| 4 byte|  8 byte |
       |--------|---|---|---|-------|-------|-------|---------|

Mọi số nhiều byte đều là big-endian; không có native padding.
```

**Thông tin thuộc hợp đồng nhưng không nằm ở mỗi trường:** mỗi thông điệp chứa **đúng một bản ghi 28 byte**; nếu truyền qua TCP hoặc file nhiều bản ghi, lớp vận chuyển phải đóng khung/ghép đúng số byte trước khi giải mã. TCP là luồng byte, một lần `read()` không được giả định trả đúng trọn 28 byte. Phiên bản sau nếu đổi độ dài cần cơ chế xác định khung và version tương thích.

### Một test vector byte-for-byte

Với dữ liệu `learnerId = 1`, `lessonId = 0x12345678`, `secondsSpent = 300`, `completed = true`, `updatedAtMs = 0`, V1 phải tạo:

```text
44 4f 50 31    // magic DOP1
01             // version 1
01             // flags: completed = true
00 00          // reserved
00 00 00 01    // learnerId = 1
12 34 56 78    // lessonId = 0x12345678 (big-endian)
00 00 01 2c    // secondsSpent = 300
00 00 00 00 00 00 00 00  // updatedAtMs = 0
```

Đây là **golden vector** dùng để kiểm tra độc lập các chương trình viết bằng những ngôn ngữ khác nhau. Nếu một bên tạo `78 56 34 12` cho `lessonId`, họ đang dùng little-endian không đúng hợp đồng, dù vòng round-trip riêng của họ vẫn có thể thành công.

## 6. TypeScript: mã hóa tường minh với DataView

`DataView` cho phép đọc/ghi các kiểu số ở offset byte và chỉ định byte order khi trường có nhiều byte. Nó phù hợp để triển khai serializer nhị phân độc lập với cách máy chủ lưu mảng số trong RAM.

```ts
type ProgressWireV1 = Readonly<{
  learnerId: number;
  lessonId: number;
  secondsSpent: number;
  completed: boolean;
  updatedAtMs: bigint;
}>;

const WIRE_BYTES = 28;
const MAGIC = [0x44, 0x4f, 0x50, 0x31] as const;
const MAX_U32 = 0xffffffff;
const MAX_U64 = (1n << 64n) - 1n;
const BIG_ENDIAN = false; // DataView: false = big-endian

function requireU32(value: number, field: string): void {
  if (!Number.isSafeInteger(value) || value < 0 || value > MAX_U32) {
    throw new RangeError(`${field} phải thuộc miền u32`);
  }
}

function encodeProgressV1(row: ProgressWireV1): Uint8Array {
  requireU32(row.learnerId, "learnerId");
  requireU32(row.lessonId, "lessonId");
  requireU32(row.secondsSpent, "secondsSpent");

  if (typeof row.completed !== "boolean") {
    throw new TypeError("completed phải là boolean");
  }
  if (typeof row.updatedAtMs !== "bigint" ||
      row.updatedAtMs < 0n || row.updatedAtMs > MAX_U64) {
    throw new RangeError("updatedAtMs phải thuộc miền u64");
  }

  const bytes = new Uint8Array(WIRE_BYTES);
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );

  bytes.set(MAGIC, 0);
  view.setUint8(4, 1); // version
  view.setUint8(5, row.completed ? 1 : 0); // flags
  view.setUint16(6, 0, BIG_ENDIAN); // reserved
  view.setUint32(8, row.learnerId, BIG_ENDIAN);
  view.setUint32(12, row.lessonId, BIG_ENDIAN);
  view.setUint32(16, row.secondsSpent, BIG_ENDIAN);
  view.setBigUint64(20, row.updatedAtMs, BIG_ENDIAN);

  return bytes;
}
```

`setUint8()` không cần tham số byte order vì một byte không có thứ tự giữa nhiều byte. `setUint16()`, `setUint32()` và `setBigUint64()` dùng `false` để ghi big-endian. Tham số `false` cũng là mặc định của các hàm DataView tương ứng, nhưng **ghi tường minh trong serializer giúp hợp đồng dễ đọc và tránh hiểu lầm**.

Kiểu `ProgressWireV1` và các hàm trên hướng đến môi trường hỗ trợ `BigInt` và `DataView.setBigUint64()` (các runtime JavaScript hiện đại với hỗ trợ ES2020). Nếu nguồn đầu vào là JSON hoặc một hệ thống kiểu động, vẫn phải xác thực giá trị tại thời gian chạy như đã làm với các trường số; **TypeScript không tự ngăn dữ liệu sai kiểu từ mạng**.

## 7. TypeScript: giải mã, xác thực phiên bản và giữ nguyên số 64 bit

Một bộ giải mã không chỉ đọc từng trường. Nó còn cần **từ chối dữ liệu sai kích thước, magic, phiên bản, bit dự trữ và miền hợp đồng** trước khi biến chúng thành đối tượng nghiệp vụ.

```ts
function decodeProgressV1(bytes: Uint8Array): ProgressWireV1 {
  if (bytes.byteLength !== WIRE_BYTES) {
    throw new RangeError("Bản ghi V1 phải dài đúng 28 byte");
  }

  // Rất quan trọng khi bytes là subarray có byteOffset khác 0.
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Magic không hợp lệ");
    }
  }

  const version = view.getUint8(4);
  if (version !== 1) {
    throw new Error(`Không hỗ trợ phiên bản ${version}`);
  }

  const flags = view.getUint8(5);
  if ((flags & ~1) !== 0) {
    throw new Error("V1 có bit flags chưa được định nghĩa");
  }
  if (view.getUint16(6, BIG_ENDIAN) !== 0) {
    throw new Error("V1 yêu cầu reserved = 0");
  }

  return {
    learnerId: view.getUint32(8, BIG_ENDIAN),
    lessonId: view.getUint32(12, BIG_ENDIAN),
    secondsSpent: view.getUint32(16, BIG_ENDIAN),
    completed: (flags & 1) !== 0,
    updatedAtMs: view.getBigUint64(20, BIG_ENDIAN)
  };
}

const sample: ProgressWireV1 = {
  learnerId: 1,
  lessonId: 0x12345678,
  secondsSpent: 300,
  completed: true,
  updatedAtMs: 0n
};

const encoded = encodeProgressV1(sample);
const decoded = decodeProgressV1(encoded);

console.log(encoded.length); // 28
console.log([...encoded.slice(12, 16)]
  .map(b => b.toString(16).padStart(2, "0"))
  .join(" ")); // 12 34 56 78
console.log(decoded.lessonId.toString(16)); // 12345678
console.log(decoded.secondsSpent); // 300
console.log(decoded.updatedAtMs); // 0n
```

**Chú ý `byteOffset`:** một `Uint8Array` có thể là `subarray` dùng chung `ArrayBuffer` với nhiều bản ghi khác. Nếu tạo `DataView(bytes.buffer)` mà quên `bytes.byteOffset`, bộ giải mã sẽ đọc từ đầu buffer gốc, có thể lấy nhầm dữ liệu của bản ghi khác. Việc kiểm tra `byteLength === 28` không giải quyết được lỗi offset này; phải dùng cả `buffer`, `byteOffset`, `byteLength`.

### U64 không nên âm thầm biến thành JSON number

`updatedAtMs` được giải mã thành `bigint`. Khi muốn trả một DTO JSON, có thể quy định trường là **chuỗi số nguyên thập phân**:

```ts
const dto = {
  learnerId: decoded.learnerId,
  lessonId: decoded.lessonId,
  secondsSpent: decoded.secondsSpent,
  completed: decoded.completed,
  updatedAtEpochMs: decoded.updatedAtMs.toString()
};

console.log(JSON.stringify(dto));
// ... "updatedAtEpochMs":"0" ...
```

Không tự dùng `Number(decoded.updatedAtMs)` cho mọi `u64`: giá trị lớn có thể bị làm tròn. Nếu cần chuyển thành thời điểm `Date`, phải kiểm tra miền mà JavaScript `Date` hỗ trợ, mục tiêu thời gian và độ chính xác trước khi chuyển đổi. `u64` biểu diễn byte không đồng nghĩa mọi `u64` là thời điểm nghiệp vụ hợp lệ.

## 8. Java đọc cùng một wire format bằng ByteBuffer

Để kiểm tra **tương thích xuyên ngôn ngữ**, ví dụ Java 17+ sau đọc đúng 28 byte của golden vector. `ByteBuffer.order(ByteOrder.BIG_ENDIAN)` ghi rõ thứ tự byte, còn `Integer.toUnsignedLong()` giữ giá trị `u32` trong miền không dấu.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HexFormat;

public final class ReadProgressWireV1 {
    private ReadProgressWireV1() {}

    public static void main(String[] args) {
        // Cùng một vector với ví dụ TypeScript.
        String hex = "444f5031"  // magic
                   + "01"        // version
                   + "01"        // flags
                   + "0000"      // reserved
                   + "00000001"  // learnerId
                   + "12345678"  // lessonId
                   + "0000012c"  // secondsSpent
                   + "0000000000000000"; // updatedAtMs

        byte[] bytes = HexFormat.of().parseHex(hex);
        if (bytes.length != 28) throw new IllegalArgumentException();

        ByteBuffer b = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
        if (b.get(0) != 0x44 || b.get(1) != 0x4f ||
            b.get(2) != 0x50 || b.get(3) != 0x31) {
            throw new IllegalArgumentException("Bad magic");
        }

        int version = Byte.toUnsignedInt(b.get(4));
        int flags = Byte.toUnsignedInt(b.get(5));
        int reserved = Short.toUnsignedInt(b.getShort(6));
        if (version != 1 || (flags & ~1) != 0 || reserved != 0) {
            throw new IllegalArgumentException("Unsupported V1 data");
        }

        long learnerId = Integer.toUnsignedLong(b.getInt(8));
        long lessonId = Integer.toUnsignedLong(b.getInt(12));
        long secondsSpent = Integer.toUnsignedLong(b.getInt(16));
        long updatedAtBits = b.getLong(20); // Có thể là số âm của Java.

        System.out.printf("learner=%d, lesson=%08x, seconds=%d%n",
                learnerId, lessonId, secondsSpent);
        System.out.println("completed=" + ((flags & 1) != 0));
        System.out.println("updatedAtMs="
                + Long.toUnsignedString(updatedAtBits));
    }
}
```

Với vector minh họa, kết quả chính là `learner=1`, `lesson=12345678`, `seconds=300`, `completed=true`, `updatedAtMs=0`. Nếu `updatedAtBits` mang bit cao nhất bằng 1, `long` Java có thể in ra giá trị âm khi dùng in số có dấu; `Long.toUnsignedString` mới diễn giải đầy đủ miền không dấu đã công bố.

Ở đây cả TypeScript và Java đều **dùng vị trí và byte order của wire**, không dùng `sizeof` hay byte order của máy. Đây là kiểm thử tương tác thiết thực hơn việc chỉ mã hóa rồi giải mã bằng cùng một hàm ở một ngôn ngữ.

## 9. C++: dùng kiểu độ rộng cố định nhưng vẫn ghi byte tường minh

C++ hỗ trợ các kiểu như `std::uint8_t`, `std::uint16_t`, `std::uint32_t`, `std::uint64_t` trong `<cstdint>` trên những nền tảng cung cấp các kiểu có độ rộng tương ứng. Chúng giúp xác định miền số, nhưng **không tự cố định byte order khi ghi ảnh bộ nhớ**.

Ví dụ cách xuất một `u32` dưới dạng big-endian, độc lập host byte order:

```cpp
#include <cstdint>
#include <vector>

void appendU32BE(std::vector<std::uint8_t>& out,
                 std::uint32_t value) {
    out.push_back(static_cast<std::uint8_t>((value >> 24) & 0xffu));
    out.push_back(static_cast<std::uint8_t>((value >> 16) & 0xffu));
    out.push_back(static_cast<std::uint8_t>((value >> 8) & 0xffu));
    out.push_back(static_cast<std::uint8_t>(value & 0xffu));
}

int main() {
    std::vector<std::uint8_t> data;
    appendU32BE(data, 0x12345678u);
    // data chứa: 0x12, 0x34, 0x56, 0x78.
}
```

Có thể viết hàm đọc ngược lại bằng phép dịch bit sau khi **kiểm tra số byte còn đủ**, ví dụ `((u32)b0 << 24) | ((u32)b1 << 16) | ...`. Khi chuyển kiểu và dịch, cần ép sang kiểu **không dấu đủ rộng** trước khi dịch. Tránh dùng kiểu `char` mặc định để suy luận dấu, vì tính có dấu của `char` có thể khác giữa môi trường.

C++20 có `std::endian` trong `<bit>` để xác định thuộc tính endianness của kiểu scalar trên nền tảng, nhưng **không cần hỏi host endianness** nếu serializer luôn ghi byte theo dịch bit như trên. Việc “nếu máy little-endian thì đảo byte” chỉ là một phương án triển khai khác; vẫn phải xử lý alignment, lifetime, aliasing và đầy đủ hợp đồng.

## 10. Kích thước biến đổi: chuỗi và trường độ dài thay đổi

Không phải dữ liệu nào cũng có độ rộng cố định. Một tên học viên hay URL có độ dài biến thiên; khi lưu thành byte cần quy định rõ **bảng mã và cách đóng khung**.

Ví dụ một trường chuỗi có thể dùng:

```text
u16 BE : độ dài payload tính theo BYTE
bytes  : dữ liệu UTF-8 có đúng độ dài đó
```

Với chuỗi tiếng Việt `"Học"`, số **ký tự** không bằng số **byte UTF-8**. Vì vậy phải tính độ dài từ **byte đã mã hóa**, không từ số code unit UTF-16 của JavaScript (`string.length`).

```ts
const encoder = new TextEncoder();
const text = "Học";
const payload = encoder.encode(text);

console.log(text.length);     // 3 code unit UTF-16
console.log(payload.length);  // 5 byte UTF-8

if (payload.length > 0xffff) {
  throw new RangeError("Chuỗi quá dài cho tiền tố u16");
}
const message = new Uint8Array(2 + payload.length);
const view = new DataView(message.buffer);
view.setUint16(0, payload.length, false); // Độ dài BYTE, BE
message.set(payload, 2);
```

Nếu độ dài chứa số **ký tự**, còn bên nhận đọc số **byte**, ranh giới trường kế tiếp sẽ lệch. Nếu ký tự được mã hóa bằng UTF-16 trên một hệ thống và UTF-8 trên hệ thống khác mà schema không quy định, kết quả có thể hỏng dù cả hai đều gọi là `String`.

Với dữ liệu đến từ mạng, nên dùng giải mã UTF-8 **nghiêm ngặt** khi hợp đồng yêu cầu từ chối chuỗi sai mã hóa; chẳng hạn `new TextDecoder("utf-8", { fatal: true })` trong môi trường hỗ trợ. Đồng thời cần quy định cách xử lý Unicode normalization nếu khóa nghiệp vụ phải so sánh chuỗi tương đương theo quy tắc Unicode; đây là **vấn đề ngữ nghĩa dữ liệu**, không chỉ byte order.

## 11. Kiểu có độ dài biến thiên, varint và căn chỉnh theo giao thức

Một số định dạng không dùng bốn hoặc tám byte cho mọi số nguyên. **Varint** mã hóa số không âm bằng số byte thay đổi theo giá trị; trong nhiều thiết kế, các nhóm 7 bit được chứa trong từng byte kèm bit tiếp diễn. Nó có thể tiết kiệm dung lượng khi phần lớn số nhỏ, nhưng có thêm chi phí giải mã và cần quy định số byte tối đa, miền giá trị và cách từ chối mã hóa quá dài.

| Lựa chọn | Lợi ích | Đánh đổi |
|---|---|---|
| **Fixed-width `u32`** | Offset dễ tính, đọc ngẫu nhiên dễ, độ rộng rõ ràng. | Luôn dùng 4 byte, kể cả giá trị rất nhỏ. |
| **Fixed-width `u64`** | Chứa miền số lớn, phù hợp ID/timestamp khi cần. | 8 byte mỗi trường; cần xử lý unsigned/BigInt giữa ngôn ngữ. |
| **Varint** | Nén tốt nhiều giá trị nhỏ. | Độ dài biến thiên, phải quét/giải mã để tìm trường sau. |
| **Bit packing** | Nén cờ/trạng thái xuống vài bit. | Thao tác bit và bố trí phức tạp hơn; cần mô tả bit order. |
| **Giao thức có padding/alignment tường minh** | Có thể thuận tiện cho giải mã hoặc phần cứng cụ thể. | Payload lớn hơn; padding phải được xác định/kiểm tra. |

Nếu định dạng cố ý yêu cầu căn chỉnh trường vào biên 4 hoặc 8 byte, hãy mô tả **padding nằm ở đâu, có bao nhiêu byte và giá trị padding**. Khác với padding tự phát sinh của compiler, padding wire là một phần **schema đã công bố**. Nó có thể giúp truy cập trong một vài môi trường nhưng không đương nhiên nhanh hơn sau khi tính I/O và bộ nhớ.

Tương tự, khi nén cờ vào một byte, phải quy định `bit 0` tương ứng trạng thái nào; đừng nhầm **bit numbering trong một byte** với **byte order giữa nhiều byte**. Trong ví dụ V1, `completed` dùng bit thấp nhất của byte `flags`, các bit khác bị từ chối.

## 12. Số thực, độ chính xác và sự tương thích ngữ nghĩa

Byte order và field width giải quyết **cách diễn giải bit**, nhưng không giải quyết hết **ngữ nghĩa số**. Nếu cần tuần tự hóa tọa độ, nhiệt độ hoặc điểm số, hai hướng thông dụng là:

- **Số thực IEEE 754 (`f32`, `f64`):** quy định kiểu, byte order và điều kiện chấp nhận `NaN`, `Infinity`, `−0`.
- **Số nguyên theo tỷ lệ (*fixed-point/scaled integer*):** ví dụ nhiệt độ được lưu bằng `i32` với đơn vị phần nghìn độ hoặc tiền tệ bằng số đơn vị nhỏ nhất. Cần quy định thang đo, quy tắc làm tròn, miền tràn và dấu.

Trong một hệ thống cần kết quả chính xác tới đơn vị cent, chuyển đổi giữa `0.1` dạng `f32` và `0.1` dạng `f64` có thể không giữ cùng biểu diễn số học; nếu bản ghi thể hiện số tiền, thường thích hợp hơn khi dùng số nguyên/decimal theo hợp đồng. **Đừng tự đổi f64 thành f32 chỉ để tiết kiệm bốn byte** mà chưa tính sai số tích lũy và miền nghiệp vụ.

Ngay cả với IEEE 754, các giá trị `NaN` có thể có nhiều **bit pattern**; hai bộ mã hóa có thể cùng diễn giải “không phải số” nhưng tạo byte khác nhau. Nếu yêu cầu **byte-for-byte reproducibility**, phải quy định quy tắc canonicalize `NaN`, `−0`, thứ tự tính và cách mã hóa; nếu chỉ cần tương đương ngữ nghĩa, kiểm thử theo quy tắc giá trị/dung sai được công bố.

Với xử lý số theo **SIMD**, SoA hoặc AoSoA có thể làm phép đọc/ghi nhanh hơn; nhưng SIMD có thể thay đổi thứ tự reduction hoặc cách sử dụng FMA, dẫn đến kết quả số thực khác nhau. **Tuần tự hóa chính xác bit không tự bảo đảm tính toán của hai nền tảng tạo ra cùng bit.** Phải tách hợp đồng tính toán và hợp đồng truyền byte.

## 13. Tương thích phiên bản: không tự mở rộng schema một cách mơ hồ

Giả sử sau một năm, `secondsSpent` vượt miền `u32` hoặc sản phẩm cần thêm `deviceId`. Nếu tiếp tục ghi trường mới vào những byte V1 đang được phía cũ xem là dữ liệu khác, reader V1 có thể diễn giải sai. Thay đổi định dạng cần **quy tắc tiến hóa**:

1. **Nhận diện phiên bản trước khi giải mã payload.** Reader V1 từ chối version không biết thay vì đoán offset.
2. **Giữ ổn định ý nghĩa trường cũ.** Đổi `secondsSpent` từ giây sang mili giây dưới cùng tên/schema là thay đổi phá vỡ tương thích.
3. **Thay đổi độ rộng phải có thiết kế mới.** Nâng `u32` lên `u64` làm các trường sau dịch offset; không thể chỉ đổi kiểu trong mã nguồn writer và kỳ vọng reader cũ hoạt động.
4. **Quy định cách bỏ qua phần mở rộng.** Nếu muốn backward-compatible, dùng khung có độ dài, TLV (*type–length–value*) hoặc schema với quy tắc unknown fields, thay vì tự nhét thêm vào bản ghi cố định 28 byte.
5. **Quy định bit dự trữ.** V1 của bài này yêu cầu reserved và các bit chưa biết bằng 0; writer muốn dùng chúng phải có đặc tả mở rộng và chiến lược nâng cấp người đọc.
6. **Lên kế hoạch reader/writer rollout.** Trong hệ thống có dữ liệu lâu dài, có thể cần hỗ trợ đọc V1 và V2, cùng công cụ migrate hoặc chọn kiểu ghi theo khả năng bên nhận.

Ví dụ, một V2 có thể lưu `secondsSpent` bằng `u64`, thêm checksum và tiền tố độ dài. Reader cần biết độ dài và phiên bản trước khi dùng offset; V1 vẫn có thể được đọc bằng decoder V1 nếu tệp/thông điệp giữ khả năng phân biệt định dạng. **Không nên trộn bản ghi V1 28 byte và V2 dài khác trong cùng luồng mà thiếu framing**.

Một giao thức như Protocol Buffers, FlatBuffers hoặc MessagePack có quy tắc mã hóa riêng về kiểu và phiên bản, nhưng dùng thư viện **không thay thế việc hiểu schema**: trường bắt buộc, field number, đơn vị, giá trị enum, unknown field handling và kiểu số giữa các ngôn ngữ vẫn cần được quản lý. Không nên suy rằng mọi thư viện nhị phân đều bảo đảm tương thích mà không cần chính sách tiến hóa.

## 14. Bảo mật và tính toàn vẹn: parser không được tin mọi byte nhận được

Dữ liệu trên mạng hoặc từ tệp có thể bị lỗi, cắt ngắn hoặc cố ý tạo để gây tiêu thụ tài nguyên quá mức. Bộ giải mã là **ranh giới tin cậy**; kiểm tra kích thước và miền giá trị vừa bảo vệ tính đúng vừa hạn chế nguy cơ xử lý dữ liệu không an toàn.

Một checklist parser tối thiểu:

- **Kiểm tra đủ byte trước khi đọc trường.** Đừng gọi `getUint32()` ở offset không đủ dữ liệu rồi phụ thuộc ngẫu nhiên vào exception của runtime để mô tả lỗi nghiệp vụ.
- **Giới hạn kích thước thông điệp và trường độ dài biến thiên** trước khi cấp phát hoặc giải nén. Kiểm tra phép cộng `offset + length` có tràn hay vượt buffer không.
- **Xác minh magic, version, flags, reserved** và mọi mã enum/giá trị bắt buộc trước khi dùng.
- **Không giả định dữ liệu nhận luôn đúng endian.** Byte order sai có thể làm giá trị length phình lớn, dẫn tới lỗi cấp phát hoặc đọc lệch.
- **Phân biệt dữ liệu cú pháp hợp lệ với dữ liệu nghiệp vụ hợp lệ.** Một `u32` đúng định dạng vẫn có thể là ID không tồn tại hoặc số giây vượt giới hạn chính sách.
- **Kiểm tra tính toàn vẹn và xác thực riêng.** CRC hoặc checksum giúp phát hiện một số lỗi truyền/lưu, nhưng không chứng minh dữ liệu đến từ bên đáng tin; dùng cơ chế xác thực toàn vẹn như MAC/chữ ký hoặc kênh truyền bảo mật theo mô hình đe dọa.
- **Giới hạn vòng đời byte buffer.** Nếu decoder trả `subarray` hoặc view trực tiếp vào buffer tái sử dụng, bên nhận có thể thấy nội dung đổi sau đó; dùng quyền sở hữu rõ hoặc sao chép phần cần giữ.

Đối với định dạng V1 cố định, kiểm tra `byteLength === 28` trước khi tạo `DataView` đã giúp loại các thông điệp quá ngắn/quá dài ở tầng decoder. Trong hệ thống streaming, **lớp framing** vẫn phải giới hạn tổng số byte chờ ghép, chống buffer tăng vô hạn khi đối tác không hoàn thành thông điệp.

## 15. Hiệu năng: binary không tự động nhanh hơn mọi phương án

Định dạng cố định 28 byte có một số lợi điểm rõ ràng: kích thước mỗi bản ghi biết trước, offset trường cố định, không cần cấp phát các chuỗi tên trường như JSON và có thể giải mã với ít thao tác ở mức byte. Với **1.000.000 bản ghi**, payload thô là:

\[
1.000.000\times28=28.000.000\ \text{byte}
\approx26{,}70\ \text{MiB}.
\]

Con số này **chỉ tính payload của bản ghi V1**, không tính framing, index, buffer dự phòng, object kết quả, copy tạm hoặc cấu trúc lưu trữ nội bộ. JSON có thêm tên trường và văn bản số, nhưng có thể được nén tốt; một định dạng columnar có thể lưu từng trường liên tục và nén tốt hơn định dạng row-based. “Nhị phân” không đồng nghĩa luôn nhỏ hoặc luôn nhanh hơn nếu workload đọc ít cột hoặc cần lọc theo khóa.

| Tác vụ | Biểu diễn thuận lợi có thể thử | Điều cần đo |
|---|---|---|
| Gửi từng bản ghi qua API | Binary row format hoặc JSON DTO | Độ trễ encode/decode, byte truyền, độ tương thích client. |
| Quét chỉ `secondsSpent` của hàng triệu hàng | SoA/cột liên tục hoặc định dạng columnar | Băng thông đọc, cache miss, chi phí lấy cột. |
| Phát nhiều bản ghi đã sắp xếp | Batch với framing rõ ràng | Số syscall/batch, buffer đỉnh và thời gian giải mã. |
| Truy vấn theo học viên | Index hoặc truy vấn CSDL phù hợp | Độ trễ lookup, chi phí xây/bảo trì index. |
| Mô phỏng ECS/SoA/AoSoA | Cột và chunk theo system | SIMD, tính cục bộ, copy từ layout nội bộ sang wire. |

**Chi phí chuyển đổi layout** cũng cần được tính. Một engine ECS có thể lưu `Position`/`Velocity` theo SoA để tính toán nhanh, sau đó tạo DTO row-based để gửi qua mạng. Nếu phải materialize nhiều object trung gian chỉ để ghi 28 byte, chi phí cấp phát/GC có thể lấn át lợi ích từ wire cố định. Có thể viết encoder trực tiếp từ các cột dưới quyền sở hữu phù hợp, miễn là vẫn giữ **đúng offset và hợp đồng wire**.

Không dùng `new Uint32Array(bytes.buffer)` để giả định bốn byte tiếp theo tương đương `u32` big-endian. `TypedArray` nhiều byte phản ánh byte order của môi trường và còn có ràng buộc alignment/offset. `DataView` hoặc các phép dịch bit là lựa chọn rõ ràng hơn ở ranh giới giao thức; sau đó hãy benchmark với triển khai tối ưu cụ thể nếu đây thật sự là điểm nghẽn.

## 16. Kiểm thử xuyên nền tảng: round-trip chưa đủ

Một serializer và deserializer **cùng sai theo cùng một cách** vẫn có thể round-trip thành công. Ví dụ, cả encoder và decoder đều dùng little-endian trong khi hợp đồng quy định big-endian, nên chúng tái tạo đúng giá trị trong ứng dụng đó nhưng **không tương thích** với một ứng dụng đúng chuẩn.

Vì vậy nên kiểm thử ở ba mức:

1. **Golden vectors:** so sánh từng byte với vector độc lập đã được đặc tả; ưu tiên giá trị có các byte khác nhau như `0x12345678`, không chỉ kiểm tra số 0 hoặc 1.
2. **Cross-language interoperability:** TypeScript encode → Java decode, Java encode → TypeScript decode và C++ tương đương, với cùng schema và dữ liệu biên.
3. **Tính chất/fuzzing:** tạo nhiều trường hợp hợp lệ và không hợp lệ để kiểm tra miền, kích thước, version và khả năng từ chối dữ liệu bị cắt/ngẫu nhiên.

| Trường hợp | Kỳ vọng |
|---|---|
| `0x12345678` ở `u32` BE | Byte `12 34 56 78`, không phải `78 56 34 12`. |
| `u32` tối đa `0xFFFFFFFF` | Giải mã ra `4294967295`, không thành số âm trong DTO JS. |
| `updatedAtMs` vượt `Number.MAX_SAFE_INTEGER` | Vẫn giữ nguyên `bigint`, không ép thành `number` mất chính xác. |
| Bản ghi 27 hoặc 29 byte | Bị từ chối theo V1. |
| Sai magic hoặc version 2 | Decoder V1 từ chối; không tự đoán định dạng. |
| Bit flags chưa định nghĩa hoặc reserved khác 0 | Bị từ chối theo quy định V1. |
| `secondsSpent` âm hoặc vượt miền `u32` khi encode | Bị chặn trước khi ghi byte. |
| `Uint8Array.subarray` có `byteOffset > 0` | Giải mã đúng 28 byte của view, không đọc từ đầu buffer gốc. |
| Nhiều bản ghi qua stream chia ở ranh giới tùy ý | Lớp framing ghép đúng thông điệp, không giả định một `read()` đủ 28 byte. |
| Chuỗi UTF-8 có dấu hoặc emoji | Độ dài được tính theo byte; decoder dùng đúng charset và chính sách lỗi. |

Trong kiểm thử tích hợp, nên chạy cùng bộ golden vectors trên những nền tảng thực sự được hỗ trợ. Nếu giao thức lưu trữ lâu dài, giữ các vector của **phiên bản cũ** để bản phát hành mới không vô tình thay đổi byte order hoặc ý nghĩa trường. Thêm thử nghiệm khi dữ liệu đến từ socket, mmap, buffer chia sẻ hoặc vùng nhớ tái sử dụng, vì lỗi vòng đời buffer không hiện ra trong round-trip trên mảng mới tạo.

## 17. Checklist thiết kế một định dạng tuần tự hóa

Trước khi công bố schema hoặc tối ưu serializer, hãy trả lời:

1. **Dữ liệu logic có ý nghĩa gì?** Các trường có đơn vị, khóa, miền giá trị và bất biến nào?
2. **Dùng kiểu wire nào?** Độ rộng bit, có dấu/không dấu, số thực hay số nguyên tỷ lệ?
3. **Byte order nào?** Mọi trường nhiều byte có cùng quy tắc hay có ngoại lệ được mô tả rõ?
4. **Offset và framing ra sao?** Fixed-size hay length-prefix; có padding hoặc alignment tường minh không?
5. **Trường tùy chọn biểu diễn thế nào?** Flags, bitmask, sentinel, length zero hay cấu trúc tagged field?
6. **Chuỗi mã hóa theo chuẩn nào?** UTF-8, byte length, normalization và xử lý dữ liệu sai charset?
7. **Số lớn được xử lý ra sao?** `u64` qua JS BigInt, Java signed long và DTO JSON có giữ nguyên không?
8. **Schema tiến hóa thế nào?** Magic, version, unknown fields, reader/writer rollout và đường migrate?
9. **Parser bảo vệ gì?** Giới hạn kích thước, offset, enum, reserved, nguồn chưa tin cậy và tài nguyên?
10. **Các nền tảng có thực sự tương thích?** Có golden vectors độc lập, thử cả encode/decode giữa nhiều ngôn ngữ không?
11. **Bố trí nội bộ có tách khỏi wire?** Thay AoS/SoA/AoSoA/ECS mà vẫn giữ hợp đồng quan sát được chứ?
12. **Tối ưu có đáng giá?** Đã đo chi phí encode, decode, cấp phát, băng thông, bộ nhớ đỉnh và độ trễ đầu cuối chưa?

## 18. Bài tập vận dụng

Một nhóm phát triển gửi tiến độ học tập giữa dịch vụ Java trên máy chủ và ứng dụng TypeScript, đồng thời lưu bản sao nhị phân để xử lý theo lô. Họ đang cân nhắc gửi trực tiếp các đối tượng đã đóng gói trong RAM để “khỏi viết serializer”.

1. Hãy giải thích vì sao `sizeof(struct)` trong C++ không phải kích thước wire ổn định. Với cấu trúc gồm một `u8` và một `u32`, trường padding có thể xuất hiện ở đâu? Vì sao raw memory copy nguy hiểm cho tương thích nền tảng?
2. Cho số `0x12345678`, hãy viết bốn byte tương ứng ở big-endian và little-endian. Nếu decoder little-endian nhận chuỗi big-endian, nó thu được số gì?
3. Theo hợp đồng V1 28 byte của bài, hãy tự tính offset và kích thước của từng trường. Với `learnerId=1`, `lessonId=0x12345678`, `secondsSpent=300`, `completed=true`, `updatedAtMs=0`, hãy đối chiếu kết quả với golden vector.
4. Một giá trị `updatedAtMs` có bit cao nhất bằng 1. Trong Java, `getLong()` trả giá trị thế nào nếu in dưới dạng signed decimal? Trong TypeScript, cách giữ chính xác và cách đưa nó vào JSON an toàn là gì?
5. Nếu `secondsSpent` phải đổi từ `u32` sang `u64`, các offset phía sau sẽ thay đổi ra sao? Hãy đề xuất cơ chế version/framing để reader cũ không nhầm bản ghi V2 thành V1.
6. Một trường `displayName` được thêm dưới dạng UTF-8 có `u16` byte length. Vì sao không được dùng `string.length` của JavaScript làm byte length? Cần giới hạn kích thước và xử lý dữ liệu UTF-8 lỗi như thế nào?
7. Nếu hệ thống nội bộ đổi từ `ProgressRow[]` sang SoA có các cột `learnerId[]`, `lessonId[]`, `secondsSpent[]`, hãy phác thảo encoder vẫn xuất cùng wire V1. Những bất biến cột nào phải giữ để tránh ghép nhầm bản ghi?
8. Thiết kế một bộ test liên ngôn ngữ gồm dữ liệu biên, test vector độc lập, dữ liệu bị cắt, flags chưa biết và `Uint8Array` có `byteOffset > 0`. Vì sao chỉ test `decode(encode(x)) === x` là chưa đủ?

**Ghi nhớ:** **Byte order, độ rộng trường, dấu, đơn vị và offset là một phần của hợp đồng dữ liệu**, không phải chi tiết có thể suy ra tùy tiện từ RAM. Khi tuần tự hóa trong DOP, hãy định nghĩa một biểu diễn wire ổn định, mã hóa/giải mã tường minh, giữ nguyên miền giá trị giữa JavaScript, Java, C++ và những nền tảng khác, đồng thời kiểm thử byte-for-byte và quản lý phiên bản. Bố trí AoS, SoA, AoSoA, ECS và tối ưu SIMD có thể thay đổi theo hiệu năng; người tiêu thụ dữ liệu không cần phụ thuộc vào những quyết định nội bộ ấy.
