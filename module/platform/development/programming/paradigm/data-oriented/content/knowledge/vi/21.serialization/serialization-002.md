# Ánh xạ bản ghi sang JSON và dữ liệu nhị phân

## 1. Từ bản ghi trong bộ nhớ đến dữ liệu trao đổi

Trong **Data Oriented Programming (DOP)**, một bản ghi không chỉ là một object đang nằm trong heap: nó là một tập giá trị có **hợp đồng rõ ràng**. Khi gửi bản ghi qua HTTP, lưu vào file, ghi sự kiện hoặc chuyển giữa các tiến trình, ta phải quyết định cách biến nó thành một dãy byte. Công đoạn đó là **tuần tự hóa (serialization)**; đọc byte và tái tạo dữ liệu có kiểu là **giải tuần tự hóa (deserialization)**.

Hai định dạng hay gặp là **JSON**, dễ đọc và phổ biến trong API, và **dữ liệu nhị phân**, có thể biểu diễn chặt chẽ độ dài/kiểu và giảm overhead trong một số workload.

~~~text
         Dữ liệu nguồn chưa tin cậy
                    |
             parse / decode
                    |
         kiểm tra schema và giới hạn
                    |
                    v
          Bản ghi domain hợp lệ
       (ID, counters, sourceVersion)
                    |
              pure compute
                    |
           Projection/result
              /         \
             v           v
         JSON wire   Binary wire
             \           /
              v         v
       File / HTTP / queue / IPC
~~~

**Điểm quan trọng:** một record có kiểu trong Java hoặc một interface trong TypeScript không tự tạo ra một giao thức truyền dữ liệu. Ta vẫn phải định nghĩa tên trường, giá trị hợp lệ, phiên bản schema, encoding, độ dài, thứ tự byte, ý nghĩa của `null`, phạm vi số và cách xử lý dữ liệu lỗi.

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu logic, biểu diễn trong runtime và **wire format**.
2. Ánh xạ record sang JSON theo schema có phiên bản, rồi giải mã với validation cụ thể.
3. Xây một khung nhị phân có header, length prefix, thứ tự byte và giới hạn kích thước.
4. Phân biệt field thiếu, `null`, giá trị mặc định và giá trị không hợp lệ.
5. Nhận diện vấn đề Unicode, số nguyên lớn, floating-point, array, ID và duplicate keys.
6. Thiết kế thay đổi schema có tương thích, không làm hỏng dữ liệu đã lưu.
7. Đo kích thước payload, allocation, copy, throughput và độ trễ mà không đánh đổi tính đúng đắn.

Ví dụ xuyên suốt là bản ghi tiến độ của một học viên trong khóa học. Ta ưu tiên cách biểu diễn **dữ liệu có hợp đồng** và **tách encode/decode khỏi logic nghiệp vụ**, rồi mới cân nhắc bố trí bộ nhớ, batch và SIMD nếu workload cho thấy cần thiết.

## 2. Ba tầng biểu diễn cần tách riêng

Một dữ liệu logic có thể được biểu diễn khác nhau mà vẫn có cùng ý nghĩa.

| Tầng | Ví dụ | Trách nhiệm |
|---|---|---|
| **Domain record** | `Progress(courseId, learnerId, completedLessons, totalLessons, sourceVersion)` | Invariant, identity, phép xử lý nghiệp vụ |
| **In-memory layout** | Java record, object TypeScript, mảng SoA, ECS component | Cách runtime quản lý reference, cache, owner và mutation |
| **Wire format** | JSON UTF-8, một frame nhị phân, schema Protobuf | Byte trao đổi/lưu bền vững, schema, tương thích |

Không được đồng nhất:

- `record Progress(...)` trong Java với một struct nhị phân cố định trên đĩa. Record trên JVM vẫn có biểu diễn object phụ thuộc runtime.
- `JSON.stringify(obj)` với một **bản sao bất biến và đã được kiểm tra**. Nó chỉ tạo text JSON theo quy tắc JavaScript, có thể làm mất hoặc đổi một số giá trị.
- `ByteBuffer` với protocol đã hoàn thiện. ByteBuffer là công cụ đọc/ghi byte; protocol cần tự định nghĩa.
- Một khung nhị phân ngắn hơn với xử lý nhanh hơn. Framing, compression, allocation, parsing và môi trường thực tế quyết định chi phí.

### 2.1. Chỉ truyền những trường thuộc hợp đồng

Một object nội bộ có thể chứa cache, token, logger, reference đến entity khác, tên hiển thị hoặc dữ liệu tạm. Giao thức không nên lấy toàn bộ field có thể truy cập rồi tự serialize một cách tùy tiện.

~~~text
Internal model:
  courseId, learnerId, counters, version
  cachedScore, dbSession, accessToken, objectReference

Wire progress v1:
  schemaVersion, courseId, learnerId,
  completedLessons, totalLessons, sourceVersion
~~~

Việc **map rõ ràng từ domain sang DTO/wire record** giúp tránh rò dữ liệu ngoài ý muốn và giảm phụ thuộc vào cấu trúc object nội bộ.

## 3. Hợp đồng cho ví dụ tiến độ học viên

Định nghĩa bản ghi logic:

~~~text
Progress
  courseId          : ID không rỗng
  learnerId         : ID không rỗng
  completedLessons  : số nguyên 0..1_000_000
  totalLessons      : số nguyên 0..1_000_000
  sourceVersion     : số nguyên không âm

Invariant:
  completedLessons <= totalLessons
  khóa nghiệp vụ = (courseId, learnerId)
~~~

Quy ước bài học:

- Mỗi ID được mã hóa UTF-8 hợp lệ, dài **1–128 byte**, không chỉ 128 ký tự. Chuỗi không được chỉ chứa khoảng trắng.
- Không tự đổi chữ hoa/thường hoặc Unicode normalization của ID. Những phép đó có thể làm hai định danh bị nhập làm một, trừ khi domain đã định nghĩa.
- `sourceVersion` ở domain Java là `long >= 0`. Khi trao đổi dưới dạng **JSON number với JavaScript**, ví dụ v1 này giới hạn nó vào khoảng số nguyên an toàn của JS. Nếu cần toàn miền `long`, dùng **chuỗi số thập phân** hoặc một quy ước schema khác.
- Tỷ lệ hoàn thành là **dữ liệu dẫn xuất**, không cần có trong payload gốc: `completionBps = 10000 × completedLessons / totalLessons` theo quy tắc làm tròn, và `totalLessons=0` có giá trị 0.
- Không dùng số lượng bài hoàn thành làm identity. Hai hàng của hai khóa học khác nhau vẫn có thể có cùng `learnerId`.

Ví dụ bản ghi:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": 4
}
~~~

`schemaVersion` chỉ thuộc **wire JSON**, không bắt buộc lưu cùng dữ liệu domain. Nó mô tả **cách đọc payload**, khác với `sourceVersion` chỉ phiên bản thay đổi của tiến độ học viên.

### 3.1. Tại sao không serialize mọi giá trị dẫn xuất?

Nếu payload lưu cả `completedLessons`, `totalLessons` và `completionBps`, dữ liệu có thể mâu thuẫn:

~~~json
{
  "completedLessons": 6,
  "totalLessons": 8,
  "completionBps": 10000
}
~~~

Nên chọn một trong hai chính sách:

- **Không truyền** `completionBps`; consumer tính lại từ dữ liệu nguồn theo công thức đã công bố.
- **Truyền projection** có `completionBps` nhưng validate quan hệ với các trường nguồn hoặc công bố rằng projection do producer sở hữu và có phiên bản thuật toán riêng.

Trong bài này, wire progress v1 truyền số đếm gốc; compute ratio là bước riêng để tránh hai nguồn sự thật.

## 4. JSON: biểu diễn có tên trường và giá trị động

JSON có sáu nhóm giá trị: object, array, string, number, boolean và `null`. Nó không mang trực tiếp kiểu Java `long`, `Date`, `Set`, reference object, bytes hoặc discriminated union của TypeScript.

| Domain | JSON thường chọn | Điều phải quy định |
|---|---|---|
| ID/key | String | Encoding UTF-8, độ dài, quy tắc chuẩn hóa |
| Count/version nhỏ | Number | Integer, khoảng giá trị, giới hạn JS safe integer |
| Version lớn | String decimal | Parse bằng BigInt/long, không dùng JSON number thiếu chính xác |
| Boolean | `true`/`false` | Không tự ép `0/1` nếu schema không cho phép |
| Nullable field | `null` hoặc thiếu field | Hai trạng thái có cùng nghĩa hay không? |
| Timestamp | ISO 8601 string có timezone | UTC, offset, độ chính xác và quy tắc parse |
| Bytes | Base64 string, array số, hoặc format khác | Overhead, alphabet, kích thước tối đa |
| Set | JSON array | Uniqueness, thứ tự, khi nào coi là tập hợp |
| Sealed/tagged union | Object + discriminator `type` | Allowed variants, version và payload riêng |

### 4.1. JSON number không là Java long

JSON chỉ định cú pháp **number**, không buộc mọi consumer hỗ trợ đúng mọi số nguyên 64 bit. JavaScript `Number` dùng IEEE 754 binary64 nên chỉ bảo đảm biểu diễn chính xác mọi số nguyên trong khoảng:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

Ví dụ:

~~~typescript
const safe = Number.MAX_SAFE_INTEGER; // 9007199254740991
Number.isSafeInteger(safe);           // true
Number.isSafeInteger(safe + 2);       // false
~~~

Không truyền `long` bất kỳ vào JSON number rồi giả định JavaScript sẽ đọc nguyên vẹn. Một schema có thể chọn:

~~~json
{
  "sourceVersion": "9007199254740993"
}
~~~

và quy định trường này là **decimal string**, consumer JS đọc bằng `BigInt(...)` sau validation. Điều này là **một phiên bản schema khác** với wire v1 số ở phần ví dụ; không tự chuyển kiểu number → string mà không cập nhật hợp đồng API.

### 4.2. Quy tắc đặc biệt của JSON.stringify

~~~typescript
JSON.stringify({ a: undefined, b: null });
// {"b":null} — thuộc tính undefined bị bỏ khỏi object.

JSON.stringify({ x: NaN, y: Infinity });
// {"x":null,"y":null} — giá trị không hữu hạn thành null.

JSON.stringify({ amount: 10n });
// TypeError với BigInt, nếu không có chuyển đổi tùy chỉnh.
~~~

Ngoài ra, `Date` được serialize thành chuỗi theo cơ chế `toJSON()` nếu phù hợp; `Map`/`Set` không tự tạo JSON array/object mang đầy đủ dữ liệu theo kỳ vọng nghiệp vụ. Những hành vi này khiến việc “serialize object domain trực tiếp” dễ làm mất ngữ nghĩa.

**Khuyến nghị:** xây một wire DTO chỉ chứa đúng trường đã quy định, validate rồi stringify DTO; không dựa vào hành vi tình cờ của mọi object nội bộ.

## 5. Parse JSON là bước nhận dữ liệu không tin cậy

`JSON.parse(text)` kiểm tra cú pháp JSON; **nó không kiểm tra schema nghiệp vụ**.

~~~typescript
const raw: unknown = JSON.parse(
  '{"courseId":"C","completedLessons":999}'
);
~~~

Đoạn JSON trên hoàn toàn hợp lệ về cú pháp nhưng thiếu `learnerId`, `totalLessons` và `sourceVersion`. Nó không được xem là một bản `Progress` hợp lệ.

Một decoder an toàn nên làm theo thứ tự:

1. Giới hạn **số byte**, thời gian và độ sâu trước/khi parse theo khả năng thư viện.
2. Parse ra một giá trị **unknown**; không cast ép sang type domain rồi tin ngay.
3. Kiểm tra object thật, trường bắt buộc, kiểu dữ liệu và version.
4. Kiểm tra miền số, độ dài UTF-8, ID, tương quan giữa các trường.
5. Ánh xạ **chỉ các field được phép** vào một object/record mới.
6. Chỉ sau đó đưa dữ liệu qua compute, storage hoặc downstream.

### 5.1. Field thiếu khác `null` và giá trị 0

~~~json
{}
~~~

~~~json
{"completedLessons":null}
~~~

~~~json
{"completedLessons":0}
~~~

Ba trường hợp khác nhau:

- **Thiếu:** producer không gửi trường.
- **`null`:** producer gửi rõ một giá trị rỗng.
- **`0`:** một số nguyên có ý nghĩa nghiệp vụ.

Nếu v1 yêu cầu `completedLessons`, hai trường hợp đầu là lỗi; không đổi `null` thành 0 một cách ngầm định. Nếu nghiệp vụ cho phép nullable, schema phải diễn đạt riêng.

Đặc biệt, với API cập nhật một phần (PATCH), **“không thay đổi”, “xóa giá trị” và “đặt về 0”** thường là ba hành động khác nhau.

### 5.2. Duplicate JSON keys

JSON text có thể chứa cùng một tên thành viên nhiều lần:

~~~json
{
  "completedLessons": 2,
  "completedLessons": 100
}
~~~

Không nên dựa vào duplicate keys để biểu đạt dữ liệu. Nhiều parser, trong đó có `JSON.parse` của JavaScript, lấy một giá trị khi gặp key trùng (thực tế giá trị sau cùng thường thắng); một số hệ thống khác có thể từ chối hoặc có hành vi khác.

Nếu giao thức yêu cầu **từ chối duplicate keys**, phải dùng parser hoặc tầng kiểm tra trên **JSON text/token stream** hỗ trợ việc đó. Sau khi `JSON.parse` đã trả object, thường không thể biết chắc ban đầu có key trùng hay không.

### 5.3. Không tin thuộc tính mang tên nhạy cảm

Khi xử lý object không tin cậy, tránh:

~~~typescript
// Không nên hòa dữ liệu tùy ý từ mạng vào object có quyền:
// Object.assign(internalConfig, parsedFromNetwork);
~~~

Các tên thuộc tính đặc biệt như `__proto__` hoặc `constructor` có thể tạo nguy cơ trong các cách merge/assignment thiếu an toàn. Bài học dùng cách **lấy đúng các field whitelist** và dựng object kết quả mới; không spread tất cả thuộc tính chưa được kiểm tra vào cấu trúc nội bộ.

## 6. TypeScript: hợp đồng JSON v1 và decoder kiểm tra chặt

Để minh họa, tạo một object domain sau khi kiểm tra payload. Giới hạn ID theo **số byte UTF-8**, không theo riêng `string.length`.

~~~typescript
type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: number;
}>;

type ProgressWireV1 = Readonly<Progress & {
  schemaVersion: 1;
}>;

const MAX_JSON_BYTES = 4096;
const MAX_ID_BYTES = 128;
const MAX_LESSONS = 1_000_000;
const encoder = new TextEncoder();

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function isWellFormedUtf16(s: string): boolean {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      if (i + 1 === s.length) return false;
      const next = s.charCodeAt(++i);
      if (next < 0xdc00 || next > 0xdfff) return false;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      !isWellFormedUtf16(value)) {
    throw new Error("INVALID_ID: " + field);
  }
  const bytes = encoder.encode(value);
  if (bytes.length < 1 || bytes.length > MAX_ID_BYTES) {
    throw new Error("INVALID_ID_BYTES: " + field);
  }
  return value;
}

function requireInt(
  value: unknown, field: string, upper: number
): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0 || value > upper) {
    throw new Error("INVALID_NUMBER: " + field);
  }
  return value;
}

function requireExactKeys(
  object: Record<string, unknown>,
  expected: readonly string[]
): void {
  const actual = Object.keys(object).sort();
  const want = [...expected].sort();
  if (actual.length !== want.length ||
      actual.some((key, i) => key !== want[i])) {
    throw new Error("UNEXPECTED_OR_MISSING_FIELD");
  }
}

function parseProgressJson(text: string): Progress {
  if (encoder.encode(text).byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON_TOO_LARGE");
  }

  const raw: unknown = JSON.parse(text);
  if (!isObject(raw)) throw new Error("EXPECTED_OBJECT");
  requireExactKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons", "sourceVersion"
  ]);
  if (raw.schemaVersion !== 1) {
    throw new Error("UNSUPPORTED_SCHEMA_VERSION");
  }

  const courseId = requireId(raw.courseId, "courseId");
  const learnerId = requireId(raw.learnerId, "learnerId");
  const completedLessons = requireInt(
    raw.completedLessons, "completedLessons", MAX_LESSONS
  );
  const totalLessons = requireInt(
    raw.totalLessons, "totalLessons", MAX_LESSONS
  );
  const sourceVersion = requireInt(
    raw.sourceVersion, "sourceVersion", Number.MAX_SAFE_INTEGER
  );
  if (completedLessons > totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }

  return {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  };
}

function toJson(progress: Progress): string {
  // progress phải là domain record đã được kiểm tra.
  const wire: ProgressWireV1 = {
    schemaVersion: 1,
    courseId: progress.courseId,
    learnerId: progress.learnerId,
    completedLessons: progress.completedLessons,
    totalLessons: progress.totalLessons,
    sourceVersion: progress.sourceVersion
  };
  return JSON.stringify(wire);
}

const p = parseProgressJson(JSON.stringify({
  schemaVersion: 1, courseId: "course-42", learnerId: "learner-7",
  completedLessons: 6, totalLessons: 8, sourceVersion: 4
}));
const encoded = toJson(p);
const replay = parseProgressJson(encoded);
if (JSON.stringify(p) !== JSON.stringify(replay)) {
  throw new Error("ROUND_TRIP_MISMATCH");
}
~~~

### 6.1. Các đặc tính và giới hạn của ví dụ

- Decoder trả **object mới với đúng năm trường domain**, không sao chép field lạ của input.
- `sourceVersion` được kiểm tra là **safe integer** ở JS để không vô tình làm mất độ chính xác.
- `TextEncoder` đo kích thước UTF-8; helper `isWellFormedUtf16` từ chối surrogate đơn lẻ trước khi encoder thay thế bằng ký tự dự phòng.
- Validation dùng chính sách **strict unknown fields** cho v1. Đây là quyết định có chủ đích; nếu muốn forward compatibility bằng cách bỏ qua trường lạ, phải cập nhật chính sách và test.
- `requireExactKeys` kiểm tra tên khóa của object sau parse; nó **không phát hiện duplicate JSON keys trong text**.
- `toJson` giả định đối số đã hợp lệ. Tại boundary công khai không tin cậy, cần validate lại hoặc chỉ cho phép khởi tạo `Progress` qua constructor/factory đã kiểm tra.
- Kiểm tra round-trip ở cuối là minh họa với object được tạo cùng thứ tự thuộc tính. Một bài test tính đúng mạnh hơn nên so **giá trị từng field**; không dựa vào `JSON.stringify` của object tùy ý như cơ chế equality.

### 6.2. Chặn payload quá lớn phải diễn ra đúng chỗ

Mã kiểm kích thước **text đã nằm trong RAM**. Với HTTP/file, lớp transport cần hạn chế byte stream **trước khi tải/parsing toàn bộ payload** để phòng các payload khổng lồ. Tương tự, giới hạn độ sâu JSON và tổng số phần tử của array thường phải được xử lý ở parser/transport phù hợp.

## 7. Ánh xạ sang JSON không làm dữ liệu bất biến

Trong một hàm thuần, cùng dữ liệu và cùng quy tắc sẽ tạo cùng **giá trị wire**. Nhưng nếu object nguồn bị sửa trong khi serializer đang đọc, kết quả có thể trộn trạng thái:

~~~text
Worker A:
  đọc completedLessons từ snapshot mới

Worker B:
  thay đổi totalLessons của object đang được dùng chung

Worker A:
  đọc totalLessons từ snapshot cũ / khác thời điểm
~~~

Không thể khắc phục bằng việc gọi `JSON.stringify` nhanh hơn. Cần **snapshot ổn định**, ownership hoặc synchronization ở thời điểm ánh xạ.

### 7.1. Copy và view

- Copy một DTO mới bảo vệ ranh giới **thuộc tính cấp đầu**, nhưng dữ liệu lồng mutable có thể vẫn chia sẻ alias.
- `Object.freeze` là bảo vệ nông mặc định, không tương đương deep immutable.
- Trong Java, record có `List` hoặc `byte[]` vẫn có thể chứa dữ liệu lồng mutable.
- Nếu dùng `ByteBuffer` view hoặc typed-array view, phải xét ai có quyền ghi vào backing storage.

Mục tiêu của DOP là **rõ quyền sở hữu và trạng thái tại boundary**, không phải tạo bản sao ở mọi bước một cách máy móc.

## 8. Từ JSON text đến byte UTF-8

Một chuỗi JSON không trực tiếp là một dãy byte ổn định cho mọi transport. Khi gửi qua mạng hoặc ghi file, cần xác định **character encoding**, thông thường là UTF-8.

~~~text
Domain Progress
    |
    v
JSON object fields
    |
    v
JSON text (Unicode)
    |
    v
UTF-8 encoding
    |
    v
Byte sequence
~~~

Ví dụ ký tự `"Đ"` thường được mã hóa UTF-8 thành nhiều byte, không phải một byte. `string.length` trong JavaScript đếm UTF-16 code units, `String.length()` của Java cũng dùng UTF-16 code units; cả hai **không trực tiếp cho số byte UTF-8**.

### 8.1. Cần định nghĩa cả ranh giới thông điệp

Một TCP connection chuyển **dòng byte**, không tự lưu lại ranh giới từng lời gọi gửi. Nếu gửi hai JSON object nối nhau:

~~~text
{"id":"A"}{"id":"B"}
~~~

consumer không thể dùng `JSON.parse` trên toàn bộ chuỗi để biết đó là hai bản ghi độc lập mà không có protocol phân tách.

Các cách có thể chọn:

- Một JSON document cho mỗi HTTP request/response, framing do HTTP đảm nhiệm.
- **NDJSON**: mỗi dòng là một JSON value, cần quy tắc newline và escape.
- **Length-prefixed JSON**: ghi số byte UTF-8 trước payload.
- Một array JSON chứa toàn batch, có giới hạn kích thước.

Đừng nhầm newline trong chuỗi (được escape đúng trong JSON) với newline dùng để phân tách bản ghi. Với stream, cần protocol rõ ràng về lỗi giữa chừng, giới hạn dòng/length và cơ chế retry.

### 8.2. Canonical JSON, checksum và chữ ký

Hai chuỗi JSON có thể biểu diễn **cùng một giá trị** nhưng có byte khác nhau:

~~~json
{"courseId":"C","learnerId":"L"}
~~~

~~~json
{
  "learnerId": "L",
  "courseId": "C"
}
~~~

JSON object không mang ngữ nghĩa thứ tự các tên trường; khoảng trắng cũng có thể khác. Vì vậy không nên tính hash/signature của JSON bất kỳ rồi giả định mọi ngôn ngữ sẽ tự tạo **cùng một dãy byte**.

Nếu cần ký payload hoặc so checksum byte ổn định giữa nhiều hệ thống, phải thống nhất một **cách canonicalize**, bao gồm quy tắc sắp tên trường, biểu diễn số, escaping và xử lý Unicode; hoặc ký một định dạng byte được định nghĩa chặt, có version. Cũng phải xác định **ký payload trước hay sau compression** và liệu metadata như schemaVersion có nằm trong dữ liệu được ký không.

## 9. Tại sao dùng dữ liệu nhị phân?

Một giao thức nhị phân có thể tránh tên trường lặp lại cho mỗi bản ghi, dùng số bit xác định cho các trường số và giúp parse mà không cần đi qua cú pháp JSON text.

| Tiêu chí | JSON | Nhị phân có schema |
|---|---|---|
| Đọc bằng mắt | Thuận lợi | Cần decoder/tool |
| Tên trường | Có trong mỗi object | Có thể nằm trong schema thay vì payload |
| Số nguyên chính xác | Phụ thuộc consumer/quy tắc | Có thể chọn int32/int64 rõ |
| Encoding string | JSON text, thường UTF-8 khi gửi | Phải khai báo charset/length |
| Thứ tự byte | Không áp dụng cho number text | Phải khai báo endianness |
| Khả năng mở rộng | Có thể thêm field nhưng cần policy | Phụ thuộc tagged fields/schema/version |
| Khả năng bỏ qua field lạ | Theo parser/decoder policy | Phụ thuộc protocol |
| Debug thủ công | Dễ hơn | Phải có schema, hex dump hoặc tooling |
| Tốc độ/dung lượng | Phụ thuộc dữ liệu và parser | Có thể tốt hơn, nhưng phải benchmark |

**Nhị phân không đồng nghĩa an toàn hoặc nhanh mặc định.** Một decoder nhị phân sai length, overflow hoặc endian có thể đọc vượt buffer; một giao thức không có version có thể trở nên khó nâng cấp hơn JSON.

## 10. Định nghĩa protocol nhị phân v1 trước khi viết ByteBuffer

Ta thiết kế **một frame chứa một bản ghi Progress**; chưa dùng compression và chưa có checksum. Chọn byte order **big-endian (network byte order)** để hai implementation trên các kiến trúc khác nhau đồng thuận.

~~~text
Offset    Kích thước     Trường                     Encoding
0         4 byte         Magic "DOPS"               ASCII bytes
4         1 byte         Binary protocol version    unsigned, phải = 1
5         1 byte         Flags                      unsigned, phải = 0
6         4 byte         Payload length             uint32 big-endian
10        ...            Payload                   chi tiết bên dưới

Payload (theo đúng thứ tự):
  2 byte       courseIdLength       uint16, big-endian
  N byte       courseIdBytes        UTF-8, 1 <= N <= 128
  2 byte       learnerIdLength      uint16, big-endian
  M byte       learnerIdBytes       UTF-8, 1 <= M <= 128
  4 byte       completedLessons     int32 big-endian, >= 0
  4 byte       totalLessons         int32 big-endian, >= 0
  8 byte       sourceVersion        int64 big-endian, >= 0
~~~

Hợp đồng:

- Payload length là **số byte sau header**, không tính 10 byte header.
- Mỗi ID dài tối đa 128 byte UTF-8 hợp lệ, không rỗng/blank. Trong Java, encoding và decoding phải từ chối UTF-16/UTF-8 lỗi thay vì âm thầm thay ký tự.
- Hai số đếm nằm trong `0..1_000_000` và `completedLessons <= totalLessons`.
- Version trong **header** = 1 chỉ protocol layout; `sourceVersion` trong **payload** chỉ phiên bản tiến độ.
- Flags v1 phải = 0; nếu khác thì từ chối, không diễn giải byte theo một tính năng chưa biết.
- Parser từ chối **payload bị thiếu, byte dư, magic sai, version lạ hoặc độ dài không nhất quán**.

Kích thước payload:

\[
L = 2+N+2+M+4+4+8 = 20+N+M.
\]

Kích thước frame:

\[
F = 10 + L = 30+N+M.
\]

Với `courseId="C"` (1 byte UTF-8), `learnerId="L"` (1 byte), `L=22` và frame dài **32 byte**. Đó là độ dài từ đặc tả, **không phải benchmark**.

### 10.1. Vì sao vẫn cần length và giới hạn?

Nếu decoder tin trực tiếp một length từ mạng rồi cấp phát một mảng cực lớn, kẻ tấn công có thể gây **memory exhaustion**. Nếu tính độ dài bằng các phép cộng số nguyên không kiểm soát, có thể dẫn đến overflow hoặc đọc vượt biên.

Protocol bài học giới hạn mỗi ID tối đa 128 byte, nên `L <= 276`. Decoder nên từ chối payload dài hơn **276 byte**, và không cần cấp phát dựa trên length không tin cậy trước khi kiểm tra.

### 10.2. Khung nhị phân không phải memory dump của Java record

Không bao giờ làm kiểu:

~~~text
serialize = copy bytes của object từ heap JVM
~~~

Tham chiếu, object header, alignment và nội dung `String` trong heap không phải một protocol portable. Phải **ghi rõ từng field** theo thứ tự và encoding đã thỏa thuận.

## 11. Java 17: bộ mã hóa và giải mã nhị phân đầy đủ

Ta hiện thực đúng protocol v1 đã định nghĩa, không dùng thư viện serialization ngoài JDK. Ví dụ này nhấn mạnh **kiểm tra trước khi đọc**, **giới hạn byte** và **round-trip theo giá trị**, thay vì cố đạt tốc độ tối đa.

### 11.1. Mã nguồn `ProgressBinaryDemo.java`

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class ProgressBinaryDemo {
    private static final int MAGIC = 0x444F5053; // ASCII "DOPS"
    private static final int HEADER_BYTES = 10;
    private static final int MAX_ID_BYTES = 128;
    private static final int MAX_PAYLOAD = 20 + 2 * MAX_ID_BYTES;
    private static final int MAX_LESSONS = 1_000_000;

    public record Progress(
        String courseId,
        String learnerId,
        int completedLessons,
        int totalLessons,
        long sourceVersion
    ) {
        public Progress {
            validateId(courseId);
            validateId(learnerId);
            if (completedLessons < 0 ||
                totalLessons < 0 ||
                completedLessons > totalLessons ||
                totalLessons > MAX_LESSONS ||
                sourceVersion < 0) {
                throw new IllegalArgumentException("Invalid progress");
            }
        }
    }

    // Byte encoder strict: không âm thầm thay surrogate lỗi.
    private static byte[] utf8Bytes(String value)
            throws CharacterCodingException {
        ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(value));

        byte[] result = new byte[encoded.remaining()];
        encoded.get(result);
        if (result.length < 1 || result.length > MAX_ID_BYTES) {
            throw new IllegalArgumentException("Invalid ID byte length");
        }
        return result;
    }

    private static void validateId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid ID");
        }
        try {
            utf8Bytes(id);
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException("Malformed ID text", e);
        }
    }

    private static void requireRemaining(ByteBuffer src, int bytes) {
        if (bytes < 0 || src.remaining() < bytes) {
            throw new IllegalArgumentException("Truncated frame");
        }
    }

    public static byte[] encode(Progress value)
            throws CharacterCodingException {
        Objects.requireNonNull(value, "value");
        byte[] course = utf8Bytes(value.courseId());
        byte[] learner = utf8Bytes(value.learnerId());
        int payload = 20 + course.length + learner.length;

        ByteBuffer dst = ByteBuffer
            .allocate(HEADER_BYTES + payload)
            .order(ByteOrder.BIG_ENDIAN);

        dst.putInt(MAGIC);
        dst.put((byte) 1);  // protocol version
        dst.put((byte) 0);  // reserved flags
        dst.putInt(payload);

        dst.putShort((short) course.length);
        dst.put(course);
        dst.putShort((short) learner.length);
        dst.put(learner);
        dst.putInt(value.completedLessons());
        dst.putInt(value.totalLessons());
        dst.putLong(value.sourceVersion());

        return dst.array();
    }

    private static String readId(ByteBuffer src)
            throws CharacterCodingException {
        requireRemaining(src, 2);
        int size = Short.toUnsignedInt(src.getShort());
        if (size < 1 || size > MAX_ID_BYTES) {
            throw new IllegalArgumentException("Invalid ID length");
        }
        requireRemaining(src, size);
        byte[] bytes = new byte[size];
        src.get(bytes);

        String id = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        return id;
    }

    public static Progress decode(byte[] frame)
            throws CharacterCodingException {
        Objects.requireNonNull(frame, "frame");
        if (frame.length < HEADER_BYTES) {
            throw new IllegalArgumentException("Short header");
        }

        ByteBuffer src = ByteBuffer.wrap(frame)
            .order(ByteOrder.BIG_ENDIAN);
        if (src.getInt() != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }
        int version = Byte.toUnsignedInt(src.get());
        int flags = Byte.toUnsignedInt(src.get());
        if (version != 1 || flags != 0) {
            throw new IllegalArgumentException("Unsupported protocol");
        }

        // Với protocol này, length tối đa 276 nên signed int đủ.
        int payload = src.getInt();
        if (payload < 22 || payload > MAX_PAYLOAD ||
            src.remaining() != payload) {
            throw new IllegalArgumentException("Invalid frame length");
        }

        String courseId = readId(src);
        String learnerId = readId(src);
        requireRemaining(src, 4 + 4 + 8);
        int completed = src.getInt();
        int total = src.getInt();
        long sourceVersion = src.getLong();
        if (src.hasRemaining()) {
            throw new IllegalArgumentException("Trailing bytes");
        }

        return new Progress(
            courseId, learnerId, completed, total, sourceVersion
        );
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        Progress input = new Progress(
            "course-42", "learner-7", 6, 8, 4L
        );
        byte[] frame = encode(input);
        Progress decoded = decode(frame);
        check(input.equals(decoded), "Round-trip mismatch");

        // Frame bị cắt một byte phải bị từ chối.
        byte[] truncated = Arrays.copyOf(frame, frame.length - 1);
        try {
            decode(truncated);
            throw new AssertionError("Truncated frame accepted");
        } catch (IllegalArgumentException expected) {
            // Đúng hợp đồng.
        }

        // Protocol version lạ phải bị từ chối.
        byte[] unknownVersion = frame.clone();
        unknownVersion[4] = (byte) 2;
        try {
            decode(unknownVersion);
            throw new AssertionError("Unknown version accepted");
        } catch (IllegalArgumentException expected) {
            // Đúng hợp đồng.
        }

        // UTF-8 không hợp lệ trong courseId phải bị từ chối.
        byte[] malformedUtf8 = frame.clone();
        malformedUtf8[12] = (byte) 0xFF;
        try {
            decode(malformedUtf8);
            throw new AssertionError("Malformed UTF-8 accepted");
        } catch (CharacterCodingException expected) {
            // Decoder strict đã bắt lỗi.
        }

        System.out.println("PASS; frameBytes=" + frame.length);
    }
}
~~~

Biên dịch và chạy bằng JDK 17 trở lên:

~~~bash
javac --release 17 ProgressBinaryDemo.java
java ProgressBinaryDemo
~~~

Kết quả dự kiến với hai ID của ví dụ là:

~~~text
PASS; frameBytes=48
~~~

*Cách kiểm tra độ dài:* `"course-42"` có 9 byte ASCII, `"learner-7"` có 9 byte. Frame dài `30 + 9 + 9 = 48` byte.

### 11.2. Tại sao phải kiểm tra cả trước và sau khi decode?

- `validateId` bảo đảm các giá trị được tạo trong Java đúng hợp đồng domain cơ bản.
- `utf8Bytes` dùng encoder strict và giới hạn byte cho **wire input**.
- `decode` kiểm header, version, flags và payload length **trước khi đọc fields**.
- `readId` kiểm length rồi mới cấp phát mảng nhỏ và decode UTF-8 strict.
- `new Progress(...)` kiểm tra lại quan hệ `completed <= total` và phiên bản không âm sau khi giải mã.
- `src.hasRemaining()` kiểm tra parser **đã tiêu thụ đúng mọi byte** theo phiên bản v1.

Đây là một decoder toàn frame trong RAM, **không phải streaming parser hoàn chỉnh**, không có checksum, chữ ký số hoặc mã hóa. Nó minh họa một giao thức nhỏ có hợp đồng độc lập với layout của Java object.

### 11.3. Giới hạn phiên bản và ngôn ngữ

`sourceVersion` của Java dùng `long`, vì thế nhị phân có thể biểu diễn số lớn hơn `Number.MAX_SAFE_INTEGER`. Nhưng JSON v1 trong ví dụ TypeScript chỉ hỗ trợ sourceVersion **an toàn với JS number**. Khi chuyển cùng bản ghi qua hai định dạng, phải xác nhận nó nằm trong **miền chung**, hoặc định nghĩa JSON v2 truyền sourceVersion dưới dạng chuỗi decimal.

Một codec tốt không bí mật làm tròn hoặc cắt giá trị để cố xuất dữ liệu. Nếu bản ghi không biểu diễn được trong một wire schema, hãy trả lỗi có mã rõ.

## 12. Đọc byte nhị phân bằng hex và kiểm tra endianness

Với `courseId="C"`, `learnerId="L"`, `completedLessons=6`, `totalLessons=8`, `sourceVersion=4`, frame theo protocol trên có thể biểu diễn theo từng nhóm:

~~~text
44 4F 50 53              Magic "DOPS"
01                       Version 1
00                       Flags
00 00 00 16              Payload length = 22 bytes

00 01 43                 courseId length = 1, bytes = "C"
00 01 4C                 learnerId length = 1, bytes = "L"
00 00 00 06              completedLessons = 6
00 00 00 08              totalLessons = 8
00 00 00 00 00 00 00 04  sourceVersion = 4
~~~

Tổng = 32 byte. Nếu đổi sang little-endian ở encoder nhưng decoder vẫn đọc big-endian, hai phía có thể hiểu length hoặc giá trị số sai hoàn toàn.

### 12.1. Signed và unsigned

Java `byte` và `short` là kiểu số nguyên **có dấu**, nhưng protocol lại có `uint8`/`uint16`:

~~~java
int u8 = Byte.toUnsignedInt(src.get());
int u16 = Short.toUnsignedInt(src.getShort());
~~~

Ta cố tình đọc length của payload `uint32` bằng `getInt()` rồi **từ chối mọi giá trị ngoài khoảng nhỏ 22..276**. Vì vậy không cần xử lý unsigned 32-bit dài tới `2^32-1` trong protocol này. Với giao thức tổng quát hơn phải chuyển và kiểm tra `uint32` bằng kiểu đủ rộng trước khi cấp phát.

### 12.2. Fixed-width number cũng cần miền giá trị

Ghi `completedLessons` bằng int32 không có nghĩa mọi bit pattern int32 đều hợp lệ. Các giá trị âm, vượt giới hạn bài học hoặc `completed > total` phải bị từ chối khi tạo bản ghi domain.

Tương tự, `sourceVersion` lưu bằng signed int64 nhưng chỉ nhận `>= 0`. Kích thước field là **độ rộng lưu trữ**, không tự biểu diễn mọi invariant nghiệp vụ.

### 12.3. Floating-point và thứ tự byte

Nếu một protocol khác truyền `float32`/`float64`, phải xác định độ rộng IEEE 754, endian, NaN/infinity, signed zero và quy tắc làm tròn. Không giả định JSON number và binary float32 có cùng miền giá trị hoặc cùng kết quả bit.

Đối với tỷ lệ hoàn thành, cách dùng **hai số đếm nguyên** hoặc basis points có quy tắc rõ giúp dễ kiểm tra hơn việc truyền một số thực rồi mỗi bên làm tròn theo cách khác.

## 13. Đọc nhiều frame từ stream cần thêm một lớp framing

Ví dụ `decode(byte[])` yêu cầu nhận **đúng một frame hoàn chỉnh**. Trên TCP/file stream, một lần đọc có thể trả:

- Chỉ một phần header.
- Header và một phần payload.
- Nhiều frame nối tiếp.

Vì vậy không được giả định `read()` luôn trả đủ một bản ghi trong một lượt.

Một luồng hợp lệ:

~~~text
byte stream:
  [header1][payload1][header2][payload2][header3][payload3]
      |        |        |        |        |        |
      +--- frame 1 -----+        |        |        |
                        +--- frame 2 -----+        |
                                           frame 3 ...
~~~

### 13.1. Đọc header trước, kiểm length trước khi allocate

Ví dụ ý tưởng Java 17 cho một frame:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

// Đặt đoạn code trong một helper/class thích hợp.
// Trả null chỉ khi EOF xuất hiện ngay đầu frame.
static byte[] readOneFrame(InputStream in) throws IOException {
    final int headerBytes = 10;
    final int maxPayload = 276;
    byte[] header = in.readNBytes(headerBytes);
    if (header.length == 0) return null;
    if (header.length != headerBytes) {
        throw new EOFException("Truncated header");
    }

    ByteBuffer h = ByteBuffer.wrap(header)
        .order(ByteOrder.BIG_ENDIAN);
    int magic = h.getInt();
    int version = Byte.toUnsignedInt(h.get());
    int flags = Byte.toUnsignedInt(h.get());
    int length = h.getInt();

    if (magic != 0x444F5053 || version != 1 || flags != 0 ||
        length < 22 || length > maxPayload) {
        throw new IOException("Invalid frame header/length");
    }

    byte[] payload = in.readNBytes(length);
    if (payload.length != length) {
        throw new EOFException("Truncated payload");
    }

    byte[] frame = Arrays.copyOf(header, headerBytes + length);
    System.arraycopy(payload, 0, frame, headerBytes, length);
    return frame;
}
~~~

Ở ví dụ này, `readNBytes(n)` được dùng để cố đọc đến `n` byte hoặc EOF theo hợp đồng Java 17; nó không giả định một lời gọi `InputStream.read` sẽ đủ. Lớp gọi sau đó truyền frame vào `ProgressBinaryDemo.decode(frame)`.

Đây là **lớp nạp một frame** tách với lớp **validate payload**; nó còn copy byte vào một mảng frame hoàn chỉnh để dùng lại decoder. Khi profiling chỉ ra chi phí copy đáng kể, có thể viết decoder nhận `ByteBuffer` đã được giới hạn theo một frame và kiểm soát ownership, thay vì vội xóa copy khiến code dễ đọc quá biên.

### 13.2. Khi gặp frame lỗi

Không đơn giản tăng cursor đến byte kế tiếp rồi thử tìm magic mới nếu protocol không định nghĩa khả năng **resynchronization**. Một chuỗi byte trong payload cũng có thể trùng magic tình cờ.

Các lựa chọn tùy hệ thống:

- Từ chối connection/file segment và báo vị trí lỗi.
- Ghi thông tin frame lỗi vào quarantine có giới hạn và cơ chế điều tra.
- Dùng record framing của container format/queue làm ranh giới.
- Định nghĩa cơ chế phục hồi rõ trong một protocol phiên bản khác.

Với stream không tin cậy, cần timeout, tối đa số frame, tổng byte và độ sâu/độ dài payload, không chỉ giới hạn một frame đơn lẻ.

## 14. Java record và JSON library: mapping không thay validation

Java SE không có một lời gọi tiêu chuẩn `JSON.parse` tương ứng JavaScript. Trên JVM thường dùng các thư viện JSON như Jackson, Gson hoặc JSON-B, nhưng cách hỗ trợ record, cấu hình constructor, unknown fields và sealed polymorphism phụ thuộc thư viện/phiên bản.

Một wire record **khác domain record** có thể được khai báo:

~~~java
public record ProgressJsonV1(
    int schemaVersion,
    String courseId,
    String learnerId,
    int completedLessons,
    int totalLessons,
    long sourceVersion
) {
    public ProgressJsonV1 {
        if (schemaVersion != 1) {
            throw new IllegalArgumentException("Unsupported schema");
        }
        // Domain validation chi tiết có thể được gọi từ đây,
        // hoặc từ một mapper/factory có hợp đồng rõ.
    }
}
~~~

Một bước ánh xạ rõ ràng:

~~~java
static ProgressBinaryDemo.Progress toDomain(ProgressJsonV1 wire) {
    if (wire == null || wire.schemaVersion() != 1) {
        throw new IllegalArgumentException("Invalid JSON DTO");
    }
    return new ProgressBinaryDemo.Progress(
        wire.courseId(), wire.learnerId(),
        wire.completedLessons(), wire.totalLessons(),
        wire.sourceVersion()
    );
}
~~~

Đoạn ví dụ này chỉ thể hiện **mapping record-to-record** và dùng lại validation của domain record. Để parse JSON text thành `ProgressJsonV1`, cần một parser/library phù hợp cùng cấu hình từ chối dữ liệu ngoài schema.

### 14.1. Không được nhầm “deserialize thành record” với “an toàn”

Trước/sau khi mapper tạo record, vẫn cần:

- Giới hạn kích thước JSON và độ sâu.
- Cấu hình duplicate property policy nếu đây là yêu cầu giao thức.
- Từ chối hoặc quy định unknown fields.
- Xác định hành vi với missing field/null; một số mapper có thể dùng default primitive `0` nếu không cấu hình chặt.
- Kiểm soát các lựa chọn polymorphic typing: không cho dữ liệu không tin cậy chỉ định class Java tùy ý.
- Kiểm tra quyền truy cập, tenant và giá trị miền.
- Bảo đảm version và các ranh giới schema nhất quán với consumer khác ngôn ngữ.

Hợp đồng ứng dụng vẫn là nguồn đúng; không dựa vào hành vi mặc định thay đổi theo phiên bản thư viện.

## 15. Truyền list, map, set và quan hệ dữ liệu

Một bản ghi thực tế có thể chứa nhiều bài đã hoàn thành, metadata hoặc danh sách component:

~~~json
{
  "schemaVersion": 1,
  "learnerId": "L7",
  "completedLessonIds": [1, 2, 4]
}
~~~

JSON array có **thứ tự**, trong khi một tập ID có ngữ nghĩa **không trùng và không phụ thuộc thứ tự**. Nếu domain dùng `Set<Integer>`, cần quyết định:

- Khi serialize có sắp tăng để tạo output ổn định không?
- Khi deserialize nếu trùng ID thì từ chối hay bỏ trùng?
- ID cần bảo đảm miền hợp lệ nào?
- `[]` khác `null` hoặc thiếu field không?

Ví dụ:

~~~json
{"completedLessonIds":[1,4,2,2]}
~~~

Nếu domain yêu cầu một **tập**, JSON trên có trùng dữ liệu. Decoder có thể từ chối thay vì âm thầm gộp, đặc biệt khi payload cũng chứa `completedCount` mà có thể mâu thuẫn.

### 15.1. Map keys trong JSON

Tên thuộc tính JSON là string, trong khi `Map<Integer,Score>` có key dạng số. Khi xuất thành object JSON:

~~~json
{"10":5000,"20":7500}
~~~

consumer phải biết chuyển key chuỗi về số và kiểm tra miền, trùng nghĩa hoặc các biểu diễn khác nhau (`"01"` vs `"1"`). Có thể chọn array cặp:

~~~json
[
  {"lessonId":10,"scoreBps":5000},
  {"lessonId":20,"scoreBps":7500}
]
~~~

Định dạng array cặp có thể tốn byte hơn, nhưng làm kiểu key và validation rõ hơn, đặc biệt khi phải tương thích nhiều ngôn ngữ.

### 15.2. Graph và object identity

JSON không tự biểu diễn được **shared reference** hoặc chu trình object:

~~~text
Node A -> Node B
Node B -> Node A
~~~

Không serialize trực tiếp cây object có vòng để mong `JSON.stringify` hiểu identity. Thường dùng **ID/reference**:

~~~json
{
  "nodes": [
    {"id":"A","nextId":"B"},
    {"id":"B","nextId":"A"}
  ]
}
~~~

Decoder cần kiểm tra ID duy nhất, reference có tồn tại và chính sách cho chu trình, không tự tạo graph object không giới hạn từ dữ liệu ngoài.

### 15.3. Binary cho mảng và offset

Một schema nhị phân cho array thường cần **số phần tử** hoặc **số byte**; cho string biến độ dài cần length prefix/offset. Khi dùng định dạng cột, có thể lưu:

~~~text
completed[]:  [2, 6, 8, 0]
total[]:      [8, 8, 8, 8]
validity[]:   [1, 1, 1, 0]
learnerIds:   UTF-8 data + offsets
~~~

Đây là bố trí **SoA/columnar**, hữu ích khi tính lặp lại trên số lượng lớn. Nhưng serializer phải định nghĩa số hàng, version của toàn khối, offset monotonic, validity bitmap, alignment và giới hạn truy cập. Không phải một frame record đơn giản chỉ vì được ghi bằng byte.

## 16. Tiến hóa schema không làm dữ liệu cũ trở nên sai

Khi production có nhiều client và dữ liệu lưu bền vững, một thay đổi field có thể làm consumer cũ lỗi. Các dạng thay đổi:

| Thay đổi | JSON v1 strict decoder | Binary v1 cố định | Hướng xử lý |
|---|---|---|---|
| Thêm field tùy chọn | Bị từ chối nếu unknown fields | Payload dài hơn → bị từ chối | Version mới hoặc chính sách bỏ qua field lạ có kiểm soát |
| Đổi tên field | Thiếu field cũ → lỗi | Không có tên trong payload | Migration/mapper/version mới |
| Đổi count int thành decimal string | Sai kiểu | Cần đổi schema/width | Tạo version mới, adapter |
| Thêm biến thể trạng thái | Tag không biết → lỗi | Opcode/flag lạ → lỗi | Thỏa thuận version/feature |
| Đổi quy tắc round/ID | Có thể parse nhưng sai ý nghĩa | Có thể decode nhưng sai ý nghĩa | Version quy tắc nghiệp vụ |
| Bỏ trường bắt buộc | Thiếu → lỗi | Thiếu byte → lỗi | Tạo giá trị mặc định được công bố hoặc migrate |

### 16.1. Một kế hoạch nâng từ v1 lên v2

Giả sử thêm `recordedAt` dạng ISO 8601 UTC:

~~~json
{
  "schemaVersion": 2,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": "9007199254740993",
  "recordedAt": "2026-12-13T00:00:00Z"
}
~~~

Đồng thời, `sourceVersion` ở JSON v2 chuyển sang **decimal string** để hỗ trợ toàn dải `long` không âm. Việc này đòi mapper có phiên bản:

~~~text
read JSON:
  if schemaVersion == 1:
      validate v1 (sourceVersion là safe JSON number)
      convert -> Progress domain
  else if schemaVersion == 2:
      validate v2 (sourceVersion là decimal string)
      parse long/BigInt với range checks
      convert -> Progress domain + metadata
  else:
      reject / route theo chính sách
~~~

Với binary, thay đổi wire layout tương tự cần **binary protocol version = 2**, hoặc ngay từ đầu chọn một format dựa trên tag có quy tắc bỏ qua field lạ. Không tự append bytes vào v1 rồi mong decoder v1 bỏ qua: decoder ví dụ cố tình từ chối byte dư.

### 16.2. Tương thích tiến và tương thích lùi

- **Backward compatibility:** reader mới đọc được dữ liệu do writer cũ tạo.
- **Forward compatibility:** reader cũ có thể xử lý dữ liệu writer mới trong giới hạn chính sách.

Không phải hệ thống nào cũng cần reader cũ đọc được tất cả trường mới. Với các thay đổi ảnh hưởng an toàn/ngữ nghĩa, việc **từ chối version chưa hiểu** thường tốt hơn giải mã im lặng.

Một số giao thức dựa trên schema (ví dụ Protobuf hoặc Avro trong cấu hình thích hợp) có quy tắc evolution chuyên biệt. Muốn tận dụng, phải tuân theo quy tắc cụ thể của format, không áp đặt quy tắc JSON strict hay custom binary v1 của bài này lên tất cả.

## 17. Đọc binary v1 từ TypeScript bằng DataView

Ví dụ Java ở mục 11 ghi field theo **big-endian**. TypeScript/JavaScript có `DataView` để đọc số theo byte order được chỉ định, khác với cách hiểu phụ thuộc host khi truy cập bộ nhớ qua một số typed array.

Một decoder TypeScript cho cùng frame:

~~~typescript
type BinaryProgress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: bigint;
}>;

function decodeProgressBinary(frame: Uint8Array): BinaryProgress {
  const HEADER = 10;
  const MAX_PAYLOAD = 276;
  if (frame.byteLength < HEADER) {
    throw new Error("SHORT_HEADER");
  }

  // Tôn trọng byteOffset của một Uint8Array view/slice.
  const view = new DataView(
    frame.buffer, frame.byteOffset, frame.byteLength
  );
  if (view.getUint32(0, false) !== 0x444f5053) {
    throw new Error("INVALID_MAGIC");
  }
  if (view.getUint8(4) !== 1 || view.getUint8(5) !== 0) {
    throw new Error("UNSUPPORTED_PROTOCOL");
  }
  const payload = view.getUint32(6, false);
  if (payload < 22 || payload > MAX_PAYLOAD ||
      frame.byteLength !== HEADER + payload) {
    throw new Error("INVALID_LENGTH");
  }

  let offset = HEADER;
  const utf8Decoder = new TextDecoder("utf-8", {
    fatal: true,
    ignoreBOM: true
  });

  function readId(): string {
    if (offset + 2 > frame.byteLength) {
      throw new Error("TRUNCATED_ID_LENGTH");
    }
    const n = view.getUint16(offset, false);
    offset += 2;
    if (n < 1 || n > 128 || offset + n > frame.byteLength) {
      throw new Error("INVALID_ID_LENGTH");
    }
    const encoded = frame.subarray(offset, offset + n);
    offset += n;
    const id = utf8Decoder.decode(encoded);
    if (id.trim().length === 0) {
      throw new Error("BLANK_ID");
    }
    return id;
  }

  const courseId = readId();
  const learnerId = readId();
  if (offset + 16 !== frame.byteLength) {
    throw new Error("INVALID_NUMERIC_FIELDS_LENGTH");
  }
  const completedLessons = view.getInt32(offset, false);
  offset += 4;
  const totalLessons = view.getInt32(offset, false);
  offset += 4;
  const sourceVersion = view.getBigInt64(offset, false);
  offset += 8;

  if (completedLessons < 0 || totalLessons < 0 ||
      totalLessons > 1_000_000 ||
      completedLessons > totalLessons ||
      sourceVersion < 0n) {
    throw new Error("INVALID_DOMAIN_VALUES");
  }
  return {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  };
}
~~~

Điều cần chú ý:

- Tham số `false` ở `getUint32/getUint16/getInt32/getBigInt64` nghĩa là **big-endian**. Nếu truyền `true`, decoder sẽ hiểu little-endian và sai hợp đồng.
- `new DataView(frame.buffer, frame.byteOffset, frame.byteLength)` giữ đúng vùng của `Uint8Array` view; không vô tình đọc từ đầu một buffer lớn khác.
- `new TextDecoder("utf-8", { fatal: true })` từ chối UTF-8 không hợp lệ thay vì dùng ký tự thay thế.
- `ignoreBOM: true` giữ byte-order mark đầu chuỗi dưới dạng ký tự U+FEFF thay vì bỏ nó khỏi giá trị ID; lựa chọn này giúp bảo toàn nội dung byte khi so với Java decoder. Nếu domain cấm U+FEFF trong ID, cần validate và từ chối tường minh ở cả hai phía.
- `getBigInt64` giữ nguyên bit và miền giá trị signed int64, không tự ép sang `Number`. Tính năng này cần môi trường JS/TypeScript có hỗ trợ BigInt/DataView BigInt methods.
- `frame.subarray(...)` là một **view**, không copy payload bytes ở bước tách chuỗi; `TextDecoder.decode` vẫn tạo chuỗi JavaScript mới.
- Java `String.isBlank()` và JavaScript `String.trim()` không nhất thiết có chính xác cùng tập ký tự whitespace ở mọi phiên bản Unicode/runtime. Khi hệ thống cần **tương thích byte-for-byte giữa nhiều ngôn ngữ**, phải định nghĩa chính xác quy tắc ID/normalization theo một chuẩn hoặc giới hạn alphabet; không để hai bộ validator có hành vi âm thầm khác nhau.

### 17.1. Chuyển binary sourceVersion sang JSON

Với `sourceVersion: bigint`, không gọi thẳng `JSON.stringify` trên object. Có hai nhánh theo hợp đồng:

~~~typescript
function versionAsJsonV1(value: bigint): number {
  if (value < 0n || value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("NOT_REPRESENTABLE_IN_JSON_V1");
  }
  return Number(value);
}

function versionAsJsonV2(value: bigint): string {
  if (value < 0n || value > 9223372036854775807n) {
    throw new Error("OUTSIDE_SIGNED_INT64");
  }
  return value.toString(10);
}
~~~

Việc chọn number hay decimal string phụ thuộc **schemaVersion**; không tự thay kiểu ở giữa pipeline. Đây là một ví dụ rõ về sự khác biệt giữa dữ liệu logic và kiểu đại diện của một wire format cụ thể.

## 18. JSON, các định dạng binary có schema và dữ liệu cột

Không nhất thiết tự xây protocol nhị phân cho sản phẩm thật. Một số họ định dạng đáng cân nhắc:

| Format/họ công nghệ | Điểm mạnh thường gặp | Điều cần đánh đổi/kiểm chứng |
|---|---|---|
| **JSON** | Dễ debug, HTTP APIs phổ biến, tooling phong phú | Text parse, kích thước, number/schema policy |
| **CBOR** | Biểu diễn kiểu dữ liệu phong phú hơn JSON trong binary | Quy ước tags, canonicalization, tooling/compatibility |
| **MessagePack** | Binary compact cho nhiều cấu trúc JSON-like | Versioning/schema ngoài hoặc quy ước riêng |
| **Protocol Buffers** | Schema rõ, field numbers, nhiều ngôn ngữ | Cần quản lý file schema, semantics default/unknown fields |
| **Avro** | Schema resolution phù hợp nhiều pipeline/event | Reader/writer schemas và quy tắc evolution |
| **FlatBuffers** | Truy cập cấu trúc binary theo offset trong một số workload | Ràng buộc schema, verification, alignment/lifetime |
| **Arrow IPC** | Columnar format, dữ liệu phân tích/batch | Không tối ưu cho mọi request đơn bản ghi; ownership/buffer lifetime |
| **Custom fixed layout** | Kiểm soát byte tối đa cho trường hợp cụ thể | Tự chịu trách nhiệm versioning, security, tooling, test liên ngôn ngữ |

Tên công nghệ **không thay kết quả benchmark**. Một format binary có thể nhỏ hơn JSON mà vẫn tốn thời gian tạo buffer, giải mã string hoặc copy vào domain objects. Một format columnar có thể rất hiệu quả cho quét nhiều hàng nhưng quá phức tạp với API gửi một record mỗi request.

### 18.1. Row-oriented và column-oriented

Với dữ liệu:

~~~text
Row 0: learnerId=L0, completed=2, total=8
Row 1: learnerId=L1, completed=6, total=8
Row 2: learnerId=L2, completed=8, total=8
~~~

**Row-oriented** giữ các trường của một record gần nhau; thuận lợi khi service lấy trọn một record. **Column-oriented** giữ `completed[]`, `total[]` liên tục; thuận lợi cho quét/mã hóa SIMD và tính toán theo lô khi chỉ cần vài cột.

Không thể kết luận columnar luôn nhỏ hơn/hay nhanh hơn. Bố trí nào phù hợp phụ thuộc truy vấn, kích thước batch, các trường được dùng, compression, index và chi phí chuyển đổi.

### 18.2. Bố trí nội bộ có thể khác wire

Một thiết kế hợp lý:

~~~text
Domain:        Progress record (hợp đồng)
       |
       +--> API: JSON ProgressV1/V2
       |
       +--> Queue: Protobuf / Avro event
       |
       '--> Analytics: columnar Arrow / primitive arrays
~~~

Không cần buộc domain model giữ nguyên hình dạng binary trong RAM. Tách biểu diễn giúp thay parser/storage mà không làm mất quy tắc nghiệp vụ.

## 19. Giảm cấp phát và sao chép trong serializer nhưng giữ ownership

Từ góc nhìn quản lý bộ nhớ, một đường encode/decode có thể tạo:

~~~text
Domain record
   -> wire DTO
   -> JSON string
   -> UTF-8 byte[]
   -> network buffer (có thể copy thêm)
~~~

Một đường binary có thể là:

~~~text
Domain record
   -> tính length
   -> ByteBuffer
   -> byte[]
   -> transport
~~~

Số bước không bằng số heap allocations thực tế. JIT, thư viện, direct buffers, vectorization và network stack đều ảnh hưởng.

### 19.1. Pre-size buffer

Với custom binary v1, kích thước đã được tính trước `30+N+M`. Có thể cấp phát đúng một buffer đầu ra trước khi ghi. Lợi ích là tránh growth/copy khi xây payload, nhưng còn phải tạo hai mảng byte UTF-8 của ID trong ví dụ.

Với JSON, kích thước byte chưa chắc bằng `String.length()` vì escape/UTF-8 có thể thay đổi độ dài. Đừng dùng một phép tính capacity quá đơn giản để tự ghi JSON thủ công rồi tạo lỗi escaping.

### 19.2. Reuse scratch và pool buffer

Có thể dùng pool buffer khi:

- Payload lớn, allocation đáng kể theo profiler.
- Buffer có một owner rõ trong vòng đời xử lý.
- Không còn view hoặc consumer nào giữ backing storage khi trả buffer.
- Giới hạn được tổng byte giữ lại, không giữ vô hạn các buffer kích thước bất thường.

Nếu truyền cùng `ByteBuffer` mutable tới nhiều worker ghi dữ liệu khác nhau mà không bảo đảm vùng ghi **không chồng lấn**, ta dễ gây data race hoặc nội dung frame hỏng.

Với `slice()` và `asReadOnlyBuffer()`, read-only view không làm backing data bất biến. Khi producer reuse buffer mà consumer vẫn decode view, consumer có thể đọc giá trị ở thời điểm khác.

### 19.3. Zero-copy là một mục tiêu có điều kiện

“Zero-copy” thường có nghĩa giảm một hoặc nhiều lần copy **ở một ranh giới cụ thể**, không phải bảo đảm từ domain object đến socket hoàn toàn không copy:

- Nhận một `ByteBuffer` view có thể tránh copy payload trước khi parse.
- Decode UTF-8 sang `String` thường vẫn cần dựng giá trị chuỗi.
- Chuyển object graph thành wire binary thường cần ghi hoặc ánh xạ field.
- TLS, kernel networking, driver và thư viện có thể tạo thêm bản sao hoặc buffer.

**Không hy sinh an toàn của ownership để tiết kiệm một bản sao chưa được profiling xác nhận.**

### 19.4. Batch encode

Khi cần gửi 10.000 record, lặp 10.000 lần gọi mạng có thể tốn overhead hơn việc gom các record thành batch giới hạn:

~~~text
Batch header:
  schema version
  item count
  total bytes

Record 0: [length][record bytes]
Record 1: [length][record bytes]
...
~~~

Đây là **một thiết kế khác** so với protocol single-frame ở mục 10; cần công bố rõ count, tối đa byte, endianness, checksum, lỗi từng record và cách retry batch. Không nối tùy ý frame rồi tự xem đó là một batch mới nếu downstream chưa có quy ước.

## 20. Bảo mật và độ tin cậy ở ranh giới serialization

Mọi decoder nhận dữ liệu từ mạng/file không tin cậy phải được xem là **ranh giới bảo mật**:

| Rủi ro | Ví dụ | Cách bảo vệ |
|---|---|---|
| **Payload quá lớn** | Length prefix hàng gigabyte | Giới hạn byte trước cấp phát; giới hạn toàn request |
| **Truncated/extra bytes** | Bị cắt giữa ID, có trailer không mong muốn | Kiểm remaining chính xác, không đọc vượt |
| **Integer overflow** | Cộng length tạo số âm | Kiểm trong kiểu đủ rộng trước allocate |
| **Malformed Unicode** | UTF-8 lỗi, surrogate đơn lẻ | Decoder/encoder strict nếu contract yêu cầu |
| **Unicode ambiguity** | Hai dạng biểu diễn ký tự tương tự | Chính sách ID và normalization thống nhất |
| **Unknown version/flag** | Parser dùng layout sai | Từ chối hoặc route decoder theo version |
| **Duplicate/unknown keys** | JSON chứa hai `sourceVersion` | Parser chính sách chặt, whitelist fields |
| **Deep nesting / enormous arrays** | JSON tree cực sâu | Giới hạn depth/array count, timeout |
| **Decompression bomb** | Payload nén nhỏ giải ra rất lớn | Giới hạn kích thước sau giải nén, ratio/time |
| **Unsafe polymorphism** | Gửi tên class để decoder tự tạo | Allowlist variants, không deserialize class tùy ý |
| **Data leak** | Wire chứa accessToken/internal fields | Map explicit DTO, review fields/log |
| **Tampering/replay** | Frame bị thay byte hoặc gửi lại | TLS/signature/MAC nếu cần xác thực, version/idempotency |

### 20.1. Checksum không là chữ ký số

CRC32 hoặc checksum có thể phát hiện **một số hỏng dữ liệu vô ý** trong lưu trữ/truyền tải, nhưng không ngăn đối thủ có chủ ý sửa payload rồi tính lại checksum. Nếu cần xác thực nguồn và tính toàn vẹn trước tấn công, dùng giao thức bảo mật phù hợp như TLS với xác thực, chữ ký số hoặc MAC theo thiết kế hệ thống.

Protocol `DOPS v1` trong bài **không có checksum/authentication**, chỉ có các kiểm tra cấu trúc. Không dùng nó làm chứng cứ payload không bị cố tình sửa.

### 20.2. Serialization không phải authorization

Payload có `learnerId="L7"` hợp lệ về schema không có nghĩa caller được phép đọc hoặc sửa tiến độ của L7. Cần xác thực/ủy quyền theo tenant và identity ở tầng ứng dụng.

Tránh log nguyên văn payload chứa dữ liệu cá nhân, access token hoặc thông tin nhạy cảm. Log metadata phục vụ điều tra như `requestId`, `schemaVersion`, số byte, mã lỗi, checkpoint và danh tính đã được rút gọn theo chính sách.

## 21. Kiểm thử round-trip, compatibility và dữ liệu lỗi

Một codec đúng phải kiểm tra nhiều hơn “encode xong rồi decode không ném exception”.

### 21.1. Round-trip ở mức giá trị

Với mọi `Progress` hợp lệ:

\[
\operatorname{decode}(\operatorname{encode}(p)) = p.
\]

Phép bằng ở đây là **bằng về giá trị các field domain**, không bắt buộc là so cùng object/reference.

Hãy test:

- ID ASCII và ID Unicode hợp lệ.
- Độ dài ID đúng giới hạn 128 byte và vượt 128 byte.
- `completed=0,total=0`, `completed=total`, `total=1_000_000`.
- `sourceVersion=0` và giá trị int64 lớn.
- Các phép tính dẫn xuất từ bản ghi đã decode cho cùng kết quả.
- Những byte mẫu chuẩn (golden bytes) từ Java phải được decoder TypeScript đọc đúng.

Nếu hai bộ encode của hai ngôn ngữ tạo byte khác nhau nhưng decode ra cùng giá trị, cần xem **protocol có yêu cầu canonical encoding không**. Đối với giao thức v1 này, độ dài và thứ tự field được cố định, nhưng Unicode normalization chưa được yêu cầu nên hai chuỗi nhìn giống nhau vẫn có thể tạo bytes khác nhau.

### 21.2. Ma trận test âm tính

| Payload lỗi | Kết quả mong đợi |
|---|---|
| Header ngắn 0–9 byte | Từ chối |
| Magic không phải `DOPS` | Từ chối |
| Version = 2 khi decoder chỉ biết v1 | Từ chối |
| Flags khác 0 | Từ chối |
| Payload length quá nhỏ/lớn | Từ chối trước cấp phát |
| Payload length không bằng byte còn lại | Từ chối |
| ID length 0 hoặc trên 128 | Từ chối |
| UTF-8 lỗi | Từ chối theo decoder strict |
| Giá trị count âm | Từ chối |
| `completed > total` | Từ chối |
| `sourceVersion < 0` | Từ chối |
| Byte dư cuối frame | Từ chối |
| JSON thiếu trường bắt buộc | Từ chối |
| JSON có `null` thay number | Từ chối |
| JSON number ngoài miền safe integer | Từ chối |
| JSON có trường lạ theo policy v1 strict | Từ chối |
| JSON duplicate keys nếu protocol cấm | Phải dùng parser phát hiện duplicate |

### 21.3. Fuzz testing và property-based testing

Một decoder nhị phân nên được thử trên dữ liệu **tùy ý và dữ liệu đã bị biến đổi**:

1. Sinh hàng loạt Progress hợp lệ ở giá trị biên.
2. Encode rồi decode và kiểm tương đương.
3. Đột biến từng byte, cắt ngắn frame, thay length/version/flag.
4. Chạy decoder dưới giới hạn tài nguyên để bảo đảm lỗi được báo có kiểm soát, không đọc ngoài biên hoặc cấp phát quá lớn.
5. Thử nhiều seed và lưu các case lỗi làm regression fixtures.

Không yêu cầu mọi frame bị đổi một byte đều phải bị từ chối: **không có checksum**, một số thay đổi có thể vẫn tạo bản ghi hợp lệ khác. Điều quan trọng là parser không bị crash ngoài ý muốn, không vi phạm invariant, và không chấp nhận dữ liệu ngoài hợp đồng.

### 21.4. Cross-language golden fixtures

Để kiểm Java và TypeScript liên thông:

~~~text
fixture-1:
  Progress("C", "L", 6, 8, 4)
  expected binary = 32 bytes (theo hex mục 12)

fixture-2:
  ID có ký tự Unicode (UTF-8 nhiều byte)
  encode Java -> decode TypeScript
  encode TypeScript -> decode Java (nếu đã có TS encoder)

fixture-3:
  sourceVersion = 9007199254740993
  binary: phải giữ nguyên long/BigInt
  JSON v1: phải từ chối hoặc dùng schema v2 decimal string
~~~

Khi phát hành codec mới, chạy lại golden fixtures và bộ test negative. Việc cả hai phía tự encode/decode thành công **không chứng minh hai phía tương thích** nếu chúng cùng mắc lỗi endian hoặc cùng hiểu sai một trường.

## 22. Benchmark serialization đúng cách

Một benchmark công bằng phải dùng **cùng bản ghi logic và các phép kiểm tra kết quả tương đương**.

| Chỉ số | Vì sao quan trọng |
|---|---|
| Byte payload/record | Chi phí mạng và lưu trữ |
| Encode throughput (records/s) | Khả năng sản xuất dữ liệu |
| Decode throughput (records/s) | Khả năng tiếp nhận dữ liệu |
| Encode/decode latency p50/p95 | Hành vi request nhạy trễ |
| Allocated bytes/op | GC và áp lực bộ nhớ |
| Peak heap/RSS | Giới hạn bộ nhớ, buffer và queue |
| CPU profile | Parse, UTF-8, copy, compression, validation |
| End-to-end throughput | Tác động thật lên API/job |

### 22.1. Cùng workload, không cùng số dòng code

Thử ít nhất:

- 1 record nhỏ (API request/response).
- 1.000 record trong batch giới hạn.
- 100.000 record với chuỗi ID độ dài khác nhau.
- Trường hợp ID Unicode, phần tử lỗi, tỷ lệ trường tùy chọn nếu schema cho phép.
- Thử dữ liệu dễ nén và khó nén nếu dùng compression.

**Không đo encode binary mà bỏ validation, rồi so với JSON encode có validation.** Hoặc cả hai nhận domain records đã xác thực, hoặc cả hai đo toàn bộ parse/validate/encode theo cùng contract.

### 22.2. Tách microbenchmark và end-to-end

~~~text
Input -> Validate -> Map -> Encode -> Network/Queue -> Decode -> Validate -> Compute
         |             |       |                      |
         +----------- đo từng stage ------------------+
         +--------------- đo end-to-end --------------------------+
~~~

Nếu network latency chiếm 90% thời gian, việc làm binary encode nhanh gấp đôi có thể chỉ cải thiện ít thời gian tổng. Ngược lại, khi lưu hàng tỷ record, byte/record và CPU parsing có thể là chi phí chính.

### 22.3. Đo trên JVM và JavaScript

Với JVM, cân nhắc JMH cho kernel encode/decode, JFR/GC logs và allocation profiler. Với JavaScript, cần warm-up, dùng clock monotonic thích hợp, giữ kết quả được sử dụng để tránh dead-code elimination, và ghi rõ runtime (Node/browser, phiên bản, flags).

Không gán một con số speedup cố định cho JSON, Protobuf hay custom binary nếu chưa đo trên:

- Cùng CPU/GC/runtime.
- Cùng dataset, field, ID length, tỷ lệ Unicode, batch size.
- Cùng schema validation, compression và framing.
- Cùng kiểu output sau decode.

Một định dạng “nhanh nhất” ở microbenchmark parse 1 KB chưa chắc tốt nhất ở API có I/O và transaction.

## 23. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Serialize nguyên object heap rồi gọi đó là protocol | Phụ thuộc runtime/reference/layout | Ghi schema và thứ tự/encoding rõ |
| Tin `JSON.parse` đã xác thực domain | Chỉ kiểm cú pháp | Validate field, type, invariant |
| Cast `JSON.parse(...) as Progress` | Type assertion không kiểm runtime | Parse `unknown` và xây data mới |
| Nhầm `null` với thiếu trường và số 0 | Mất ngữ nghĩa cập nhật | Định nghĩa cả ba trạng thái |
| Dùng JSON number cho mọi Java `long` | Mất precision ở JavaScript | Range safe integer hoặc decimal string |
| Ghi BigInt trực tiếp qua `JSON.stringify` | Có thể ném lỗi | Chuyển theo schema riêng |
| Dùng `String.length` làm byte length UTF-8 | Unicode nhiều byte | Đo UTF-8 bytes |
| Dùng encoder/decoder thay ký tự lỗi âm thầm | Thay đổi định danh | Dùng strict policy khi cần |
| Đọc `ByteBuffer` mà không chỉ định endian | Hai phía có thể hiểu khác | Contract big/little-endian |
| Nhầm `short` Java signed với uint16 wire | Length âm/sai | Dùng `Short.toUnsignedInt` |
| Tin length prefix rồi cấp mảng cực lớn | Memory exhaustion | Giới hạn trước allocate |
| Dùng một `InputStream.read` cho cả frame | Có thể đọc thiếu | Read fully/framing state |
| Không kiểm byte dư sau decode | Dễ chấp nhận payload không đúng version | Kiểm consumed length chính xác |
| Thêm field binary mà giữ version cũ | Consumer cũ đọc sai | Version/migration hoặc tagged schema |
| Cho phép polymorphic class name tùy ý | Dữ liệu không tin cậy điều khiển type | Allowlist/discriminator |
| Coi JSON array đã là Set hợp lệ | Có thể trùng ID | Check uniqueness/semantics |
| Map graph object có chu trình bằng stringify | Không có biểu diễn reference chuẩn | ID/reference table rõ |
| Coi read-only ByteBuffer là immutable | Alias khác có thể sửa backing bytes | Ownership/snapshot rõ |
| Ghi checksum rồi coi payload đã được xác thực | Checksum không chống sửa có chủ đích | TLS/MAC/signature phù hợp |
| Chỉ so kích thước byte | Bỏ qua CPU, GC và chi phí decode | Đo cùng workload end-to-end |
| Tối ưu copy nhưng phá backing-buffer lifetime | Use-after-reuse/corruption | Copy hoặc chuyển ownership |
| Cập nhật `sourceVersion` như protocol version | Nhầm data version với schema version | Hai field/tầng riêng |

## 24. Quy trình thiết kế ánh xạ dữ liệu sang wire format

**Bước 1 — Viết bản ghi domain.** Danh tính, phạm vi số, nullable, invariants, độ dài string và mối quan hệ giữa các trường.

**Bước 2 — Phân biệt wire và domain.** Field nào cần gửi? Field nào chỉ phục vụ cache, logging, security hoặc compute nội bộ?

**Bước 3 — Chọn format theo workload.** JSON cho tương thích/tooling; binary có schema cho nhu cầu byte/throughput; columnar khi quét theo cột. Đừng quyết định trước khi biết kích thước/tần suất/thời gian sống.

**Bước 4 — Định nghĩa schema có phiên bản.** Tên field hoặc offset, type/width, byte order, encoding, default/null, ID validation, giới hạn và discriminator.

**Bước 5 — Viết encoder rõ ràng.** Nhận domain object đã validate; không tự gửi field ngoài allowlist; tính length đúng trước khi ghi.

**Bước 6 — Viết decoder phòng vệ.** Kiểm size, version, malformed text, missing/extra/duplicate fields và invariant; tạo một domain record mới hợp lệ.

**Bước 7 — Bảo vệ ownership.** Snapshot khi cần, không để serializer đọc object đang bị ghi, không giữ view quá vòng đời backing buffer.

**Bước 8 — Thiết kế schema evolution.** Reader cũ/mới xử lý version nào? Khi nào từ chối? Migration và golden fixtures ra sao?

**Bước 9 — Test liên ngôn ngữ.** Round-trip, golden bytes, negative cases, malformed input, số lớn, Unicode, endian và fuzzing.

**Bước 10 — Đo và tối ưu.** Byte/record, throughput, latency, allocation/GC, copy, batch size, I/O và tính đúng sau mỗi thay đổi.

## 25. Bài tập thực hành

### Bài tập A — Thiết kế JSON schema v1

Từ `Progress` của mục 3, viết ba payload: một hợp lệ, một thiếu `learnerId` và một có `completedLessons > totalLessons`. Giải thích payload nào hợp lệ về cú pháp JSON nhưng không hợp lệ về domain.

**Tiêu chí đạt:** không nhầm parse thành công với validation thành công; schemaVersion và sourceVersion có ý nghĩa khác nhau.

### Bài tập B — Safe integer và decimal string

Cho `sourceVersion=9007199254740993`. Thử đưa nó qua JSON number của JavaScript và qua JSON decimal string. Viết bộ kiểm tra miền number/BigInt cho v1 và v2.

**Tiêu chí đạt:** không mất precision âm thầm và biết vì sao BigInt không được JSON.stringify trực tiếp theo cách thông thường.

### Bài tập C — Viết tay hex frame

Theo protocol v1, mã hóa `Progress("C","L",6,8,4)` thành các byte hex. Tính payload length và frame length. Giải thích vì sao `00 00 00 16` là length 22 theo big-endian.

**Tiêu chí đạt:** frame 32 byte; các field đúng thứ tự, không nhầm uint16 length với bytes string.

### Bài tập D — Bảo vệ binary decoder

Sửa một byte trong magic, đặt version=2, đặt ID length=500, cắt mất byte cuối và thêm một byte sau frame. Xác nhận Java/TypeScript decoder từ chối đúng trường hợp. Thêm test UTF-8 lỗi.

**Tiêu chí đạt:** không đọc vượt mảng, không allocate theo length không tin cậy, báo lỗi rõ.

### Bài tập E — Chuỗi Unicode và độ dài byte

Đặt `courseId` là chuỗi có ký tự nhiều byte. Đo `String.length()` trong Java hoặc `string.length` trong JS và so với số byte UTF-8. Đề xuất một quy tắc cho ID cần tương thích đa ngôn ngữ.

**Tiêu chí đạt:** phân biệt code unit, code point và byte; không giả định cùng danh sách Unicode whitespace/normalization giữa runtime.

### Bài tập F — Version hóa khi thêm field

Thiết kế JSON v2 thêm `recordedAt` và chuyển `sourceVersion` sang decimal string. Mô tả cách reader v2 đọc v1, cách reader v1 từ chối v2 và bộ golden fixtures cho hai phiên bản.

**Tiêu chí đạt:** backward/forward compatibility được phát biểu cụ thể; không tự đổi wire type mà giữ nguyên version.

### Bài tập G — Tập hợp và quan hệ theo ID

Biểu diễn một tiến độ có `completedLessonIds={1,2,4}` thành JSON array. Tạo payload có ID trùng, ID ngoài phạm vi và graph chứa chu trình bằng các cặp `id/nextId`. Thiết kế validator.

**Tiêu chí đạt:** giữ uniqueness, range và referential integrity theo domain, không serialize chu trình object trực tiếp.

### Bài tập H — Benchmark JSON so với binary

Sinh cùng 100.000 Progress với ID ngắn/dài, thêm Unicode và thử batch size khác nhau. Đo bytes/record, encode/decode throughput, bytes allocated, peak heap và thời gian end-to-end. Đưa cả version checks và validation vào hai phương án theo cùng hợp đồng.

**Tiêu chí đạt:** có bảng kết quả thực đo, không tuyên bố binary luôn nhanh; ghi rõ runtime, phiên bản, CPU, seed và kiểm tra round-trip.

## 26. Checklist tự đánh giá

- [ ] Phân biệt domain record, in-memory layout và wire format.
- [ ] Biết serialize/deserialize khác validation và authorization.
- [ ] JSON có kiểu number chung, không tự bảo đảm mọi `long` chính xác ở JavaScript.
- [ ] Biết xử lý BigInt hoặc decimal string theo schema có phiên bản.
- [ ] Phân biệt field thiếu, `null` và giá trị 0.
- [ ] Biết Java Stream/object hay TS type không tự tạo JSON contract.
- [ ] Chỉ ánh xạ những field được phép, không merge object ngoài tùy ý.
- [ ] Hiểu duplicate JSON keys cần parser hỗ trợ nếu muốn từ chối.
- [ ] Đặt rõ encoding và đo đúng byte UTF-8, kể cả Unicode.
- [ ] Biết timestamp, bytes, set, map và tagged union cần quy ước riêng khi xuất JSON.
- [ ] Biết frame binary cần magic/version/length/endian và miền số.
- [ ] Không nhầm signed `short` của Java với uint16 trên wire.
- [ ] Decoder kiểm giới hạn length trước khi đọc/cấp phát.
- [ ] Decoder từ chối malformed UTF-8, byte thiếu/dư, version/flag lạ.
- [ ] Biết TCP/file stream có thể trả frame bị chia nhỏ; cần framing.
- [ ] Nhận diện việc copy object bytes từ heap không phải serialization portable.
- [ ] Thiết kế schema evolution và golden fixtures cho reader/writer nhiều phiên bản.
- [ ] Phân biệt row-oriented, column-oriented và schema format.
- [ ] Kiểm soát lifetime/ownership của ByteBuffer, slice và mutable backing storage.
- [ ] Không coi checksum là bảo đảm xác thực/chống giả mạo.
- [ ] Có test round-trip, negative inputs, số lớn, Unicode và cross-language.
- [ ] Benchmark cả encode, decode, validation, allocation/GC và end-to-end.

## Kết luận

**Ánh xạ bản ghi sang JSON và dữ liệu nhị phân** là một bài toán thiết kế **hợp đồng dữ liệu qua ranh giới**, không chỉ là gọi `JSON.stringify` hay ghi các field vào `ByteBuffer`. JSON làm rõ tên trường và thuận tiện cho API; nhị phân có thể quản lý độ rộng số và bố trí byte chặt chẽ hơn. Cả hai đều cần schema có phiên bản, kiểm tra miền giá trị, giới hạn tài nguyên và quy tắc xử lý khi dữ liệu lỗi.

Theo tinh thần lập trình lấy dữ liệu làm trung tâm, hãy giữ **record domain, phép tính, lớp encode/decode và lưu trữ** có trách nhiệm rõ ràng. Chọn wire format dựa trên nhu cầu tương thích, kích thước, độ trễ và workload; bảo vệ ownership khi tối ưu copy hoặc xử lý theo lô; kiểm tra round-trip và dữ liệu lỗi trước khi benchmark. Một codec tốt không chỉ tạo ít byte mà còn giữ được **đúng ý nghĩa của dữ liệu** khi đi qua nhiều hệ thống và nhiều phiên bản.
