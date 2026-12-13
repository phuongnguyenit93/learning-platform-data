# Đọc nhiều phiên bản và ghi về biểu diễn chuẩn

## 1. Bài toán của lược đồ thay đổi theo thời gian

Trong **Data Oriented Programming (DOP)**, dữ liệu cần có hợp đồng tường minh, phép biến đổi tách khỏi biểu diễn lưu trữ và thay đổi trạng thái được kiểm soát. Khi phần mềm phát triển, hợp đồng lưu dữ liệu cũng thay đổi: một trường được đổi tên, một số nguyên cần mở rộng miền giá trị, một thuộc tính mới xuất hiện, hoặc cùng một thông tin được chuyển sang cấu trúc có ý nghĩa chính xác hơn.

Thử hình dung một nền tảng học tập đã lưu dữ liệu tiến độ học viên trong nhiều năm. Bản ghi cũ có thể dùng tên `done_count`; bản sau dùng `completedLessons`; bản mới nhất bổ sung phiên bản cập nhật và thời điểm xác nhận. Các bản cũ vẫn tồn tại trong database, tệp export, queue lưu trữ hoặc bản backup.

Nếu chương trình chỉ chấp nhận lược đồ mới nhất, nó sẽ không đọc được lịch sử. Nếu mọi nhánh nghiệp vụ đều phải biết cả ba hình dạng cũ, logic dần bị phân tán thành rất nhiều điều kiện phiên bản. Một cách thiết kế dễ quản lý là:

~~~text
                   DỮ LIỆU ĐÃ LƯU
                ┌────────┬────────┐
                │   v1   │   v2   │   v3
                └───┬────┴───┬────┴───┬─────
                    │        │        │
                 Reader v1 Reader v2 Reader v3
                    │        │        │
                    └────────┴────────┘
                             │
                    Validate + normalize
                             │
                             v
                   CANONICAL DATA MODEL
                   (một hợp đồng nội bộ)
                             │
                   xử lý nghiệp vụ thuần
                             │
                             v
                      Writer chuẩn v3
                             │
                             v
                   DỮ LIỆU GHI MỚI
~~~

**Nguyên tắc chủ đạo:** *read many versions, write one canonical representation* — chấp nhận có kiểm soát các dạng dữ liệu cũ còn được hỗ trợ, quy đổi thành **một kiểu chuẩn trong bộ nhớ**, và chỉ xuất dữ liệu mới theo **một định dạng ghi được công bố**.

Nguyên tắc này không có nghĩa tự ý sửa mọi bản ghi lịch sử mỗi khi đọc, cũng không có nghĩa vứt bỏ thông tin mà kiểu chuẩn không diễn đạt được. Bài học sẽ tách rõ **chuẩn hóa khi đọc**, **ghi dữ liệu mới**, và **di chuyển dữ liệu đã lưu**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `schemaVersion`, `sourceRevision` và phiên bản thuật toán nghiệp vụ.
2. Thiết kế các reader phiên bản riêng, nhưng chỉ một mô hình domain chuẩn.
3. Viết decoder xác thực kiểu, miền giá trị và quan hệ giữa các trường trước khi chuẩn hóa.
4. Không đánh đồng **thiếu thông tin lịch sử** với giá trị mặc định có nghĩa khác.
5. Ghi định dạng mới nhất một cách xác định và tránh vô tình làm mất dữ liệu.
6. Chọn giữa đọc tương thích trực tiếp, upcaster chain, lazy rewrite và backfill.
7. Triển khai rollout mở rộng–di chuyển–thu hẹp mà không làm đứt tương thích.
8. Bảo vệ concurrency, idempotency, provenance và khả năng phục hồi.
9. Xây bộ golden fixtures, property tests, kiểm thử negative cases và benchmark.

## 2. Ba phiên bản của cùng một bản ghi tiến độ

Để có ví dụ nhất quán, ta quy ước ba lược đồ JSON của một loại dữ liệu. Đây là **lược đồ minh họa của bài học**, không phải định dạng có sẵn của Java/TypeScript.

### 2.1. V1: tên trường cũ, không biết phiên bản chỉnh sửa

~~~json
{
  "schemaVersion": 1,
  "course_id": "course-42",
  "learner_id": "learner-7",
  "done_count": 6,
  "total_count": 8
}
~~~

V1 có thể cho ta biết sáu trong tám bài đã được hoàn thành. **Nó không có** thông tin revision để so sánh khi cập nhật cạnh tranh, và không có timestamp cho lần thay đổi cuối.

### 2.2. V2: đổi tên trường và thêm revision

~~~json
{
  "schemaVersion": 2,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": 4
}
~~~

V2 đưa tên trường về dạng camelCase và thêm `sourceRevision` bằng JSON number. Để liên thông với JavaScript, hợp đồng V2 chỉ cho phép **số nguyên an toàn** (`Number.isSafeInteger`).

### 2.3. V3: revision chính xác đến 64 bit và metadata có thể chưa biết

~~~json
{
  "schemaVersion": 3,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": "4",
  "updatedAt": "2026-12-13T00:00:00.000Z"
}
~~~

V3 chuyển `sourceRevision` thành **chuỗi thập phân** để giữ được số nguyên 64 bit trong JSON khi JavaScript là consumer. `updatedAt` là timestamp ISO 8601 UTC với đúng ba chữ số phần nghìn giây, hoặc `null` nếu lịch sử thật sự không có thông tin này.

Đối với bản ghi V1, khi chuyển sang mô hình chuẩn:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": null,
  "updatedAt": null
}
~~~

**Không tự gán** revision = 0 hoặc `updatedAt = now()`: bản cũ không nói những điều đó. `null` trong kiểu chuẩn ở đây có nghĩa **chưa biết**, không phải “revision 0” hoặc “xảy ra lúc hiện tại”.

### 2.4. Bất biến chung của cả ba phiên bản

- `courseId` và `learnerId` phải là chuỗi định danh không rỗng theo quy ước hệ thống.
- `0 <= completedLessons <= totalLessons <= 1_000_000`.
- Revision, nếu biết, là số nguyên không âm tối đa bằng giá trị lớn nhất của signed 64-bit.
- `updatedAt`, nếu biết, là timestamp UTC đã được chuẩn hóa và kiểm tra.
- Khóa nghiệp vụ là cặp `(courseId, learnerId)`, không phải tên field hoặc số bài đã hoàn thành.

Các reader không chỉ đổi tên field; chúng phải bảo vệ **cùng ý nghĩa dữ liệu** dù payload có các biểu diễn khác nhau.

## 3. Ba loại “phiên bản” không được trộn

| Phiên bản | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| **Schema version** | Dữ liệu đang theo cấu trúc/encoding nào? | V1 dùng `done_count`, V3 dùng `completedLessons` |
| **Entity/source revision** | Bản cập nhật của thực thể là lần thứ mấy? | `sourceRevision="4"` |
| **Business rule version** | Phép tính được định nghĩa theo quy tắc nào? | Cách làm tròn điểm thay đổi từ rule v1 sang v2 |
| **Event sequence** | Sự kiện nằm ở vị trí nào trong một luồng? | Offset 82019 trên partition |

Một bản ghi V1 có thể là dữ liệu mới nhất của một thực thể từ thời hệ thống cũ; một bản ghi V3 có thể chứa trạng thái nghiệp vụ cũ được khôi phục. **Schema mới không đồng nghĩa dữ liệu mới hơn**, và event offset không phải sourceRevision.

Nếu đổi công thức tính tiến độ, việc chỉ nâng `schemaVersion` chưa bảo đảm có thể tái lập các kết quả đã phát hành. Khi audit hoặc replay, hãy cân nhắc truyền **ruleVersion** như một phần của dữ liệu nghiệp vụ nếu thực sự cần.

## 4. Canonical model là gì và không phải là gì?

**Canonical model** là một biểu diễn đã được chuẩn hóa mà phần lớn code nghiệp vụ sử dụng. Với ví dụ:

~~~text
CanonicalProgress
  courseId          : string
  learnerId         : string
  completedLessons  : integer 0..1_000_000
  totalLessons      : integer 0..1_000_000
  sourceRevision    : decimal int64 string | null
  updatedAt         : normalized UTC timestamp | null
~~~

Nó giúp các bước sau chỉ cần hiểu **một** kiểu:

~~~text
read(v1|v2|v3) -> CanonicalProgress
                               |
                         validate business
                               |
                        pure compute / update
                               |
                        writeCanonical(v3)
~~~

### 4.1. Chuẩn nội bộ và chuẩn ghi không nhất thiết là một object

Canonical nội bộ **không có** `schemaVersion` vì đó là chi tiết của định dạng wire. Writer thêm `schemaVersion: 3` khi xuất dữ liệu. Tách hai khái niệm mang lại lợi ích:

- Business logic không phải biết nguồn ban đầu là V1 hay V3.
- Serializer có thể thay cách mã hóa mà không sửa từng quy tắc nghiệp vụ.
- Có thể có nhiều **wire destinations** (JSON/API, database, binary/event) nhưng vẫn dùng một hợp đồng domain.
- Tránh để tên trường di sản như `done_count` rò vào mọi phép tính mới.

### 4.2. Canonical không được làm mất thông tin cần thiết

Không phải mọi lược đồ cũ đều có thể map 1–1. Ví dụ V1 chỉ có **số lượng** bài hoàn thành, trong khi schema mới nếu đòi **danh sách ID bài** thì không thể suy ra danh sách từ một con số.

Khi thiếu thông tin, các lựa chọn hợp lệ là:

1. Giữ trường ở dạng **unknown/nullable** trong canonical.
2. Làm giàu từ nguồn phụ **có chứng cứ**, ghi provenance và điều kiện dữ liệu.
3. Chặn migration và đưa bản ghi vào quarantine nếu hợp đồng mới bắt buộc biết.
4. Duy trì adapter có thể đọc và xử lý dạng lịch sử cho một trường hợp chuyên biệt.

Tuyệt đối không tạo các ID bài ngẫu nhiên hoặc dùng `now()` làm timestamp để “điền đủ schema”. Dữ liệu có vẻ hợp lệ về hình dạng nhưng **sai ngữ nghĩa** nguy hiểm hơn lỗi parse rõ ràng.

### 4.3. Giữ provenance khi có yêu cầu audit

Canonical dùng cho compute không nhất thiết mang mọi metadata nguồn. Một lớp bao ngoài có thể giữ:

~~~typescript
type Decoded<T> = Readonly<{
  value: T;
  sourceSchemaVersion: 1 | 2 | 3;
  sourceId: string;
  sourceOffset: string | null;
}>;
~~~

`sourceSchemaVersion` là metadata phục vụ điều tra/migration, không phải quy tắc nghiệp vụ về tiến độ. Giữ nó ở boundary giúp không đánh mất khả năng truy lại lịch sử, đồng thời không làm ô nhiễm kiểu canonical chung.

## 5. Kiến trúc: đọc rộng, ghi hẹp

Một hệ thống có thể duy trì nhiều bộ đọc được version hóa, nhưng **một writer chuẩn**:

~~~text
     JSON V1        JSON V2         JSON V3
       |               |               |
       v               v               v
     Adapter1        Adapter2        Adapter3
       |               |               |
       +---------------+---------------+
                       |
                       v
              CanonicalProgress
                       |
             Business transformations
                       |
                       v
              CanonicalProgress
                       |
                   Writer V3
                       |
                   New bytes
~~~

Đây là mô hình **tolerant read, strict write có giới hạn**: “đọc rộng” nghĩa là hỗ trợ **các phiên bản đã được cho phép**, chứ không có nghĩa nhận mọi field, mọi kiểu, mọi giá trị hoặc bỏ qua dữ liệu lỗi.

### 5.1. Vì sao không có ba writer?

Nếu hệ thống tiếp tục xuất V1, V2 và V3 tùy lịch sử nguồn, dữ liệu mới sinh ra sẽ tiếp tục phân mảnh. Mỗi consumer phải hỗ trợ thêm tổ hợp version, QA và migration khó hoàn tất.

Một writer mới nhất tạo một **đích hội tụ**:

\[
\operatorname{write}(\operatorname{read}(x_v))
\longrightarrow
\text{wire V3 hợp lệ}
\]

với mọi bản ghi `x_v` thuộc các phiên bản reader hỗ trợ và có thể chuyển đổi theo hợp đồng.

**Quan trọng:** biểu thức này không hàm ý output byte V3 bằng byte V1/V2, và không có nghĩa dữ liệu đã lưu lập tức bị ghi đè khi đọc.

### 5.2. Các dạng dữ liệu hỗ trợ

Phải công bố rõ danh sách hỗ trợ, ví dụ:

| Input | Reader | Output sau khi cần ghi | Chính sách |
|---|---|---|---|
| V1 | `readV1` | V3 | Revision/timestamp không biết → null |
| V2 | `readV2` | V3 | Revision number → decimal string chính xác |
| V3 | `readV3` | V3 | Validate rồi chuẩn hóa |
| V0 chưa xác định | Không có | Không ghi | Từ chối/quarantine |
| V4 tương lai | Không có | Không ghi | Không đoán cấu trúc |

Không tự gán một JSON thiếu `schemaVersion` thành V1 nếu hợp đồng V1 không nói rõ trường hợp đó. Đoán phiên bản theo tập field có thể mơ hồ và chấp nhận payload thiếu/sai.

## 6. Chuẩn hóa phải bảo toàn ý nghĩa, không chỉ đổi tên field

Một phép mapping tốt phân biệt:

**Đổi tên thuần túy.** V1 `done_count` và V2 `completedLessons` có cùng đơn vị và cùng ý nghĩa — có thể map trực tiếp.

**Đổi kiểu mà không mất thông tin.** V2 `sourceRevision: 4` (safe integer) đổi thành V3 `sourceRevision: "4"` (decimal string), giữ nguyên giá trị.

**Đổi đơn vị.** Nếu V1 lưu milliseconds và V3 lưu seconds, phải chia theo quy tắc cụ thể, xác định cách làm tròn và xử lý phần dư. Đây không còn là rename.

**Đổi miền giá trị.** Nếu V3 giới hạn tối đa 1 triệu bài còn V1 thực tế đã lưu 2 triệu, không thể chỉ bỏ bớt hoặc clamp về 1 triệu mà không có quyết định nghiệp vụ.

**Thông tin mới không có trong lịch sử.** Timestamp hoặc revision chưa từng ghi phải giữ trạng thái “không biết” thay vì tự bịa.

**Tách/gộp field.** Nếu một string cũ chứa `"course/learner"`, không thể đơn giản `split("/")` khi ID hợp lệ cũng có dấu `/`; cần quy tắc escaping hoặc một nguồn khác.

### 6.1. Bảng mapping nên được review như API contract

| Canonical field | V1 | V2 | V3 | Quy tắc |
|---|---|---|---|---|
| `courseId` | `course_id` | `courseId` | `courseId` | Giữ nguyên ID |
| `learnerId` | `learner_id` | `learnerId` | `learnerId` | Giữ nguyên ID |
| `completedLessons` | `done_count` | `completedLessons` | `completedLessons` | Cùng miền số |
| `totalLessons` | `total_count` | `totalLessons` | `totalLessons` | Kiểm quan hệ count |
| `sourceRevision` | Không có | Safe integer | Decimal string / null | Không có → null |
| `updatedAt` | Không có | Không có | Timestamp / null | Không có → null |

Bảng này cần được kiểm tra với **dữ liệu lịch sử thật và người nắm ngữ nghĩa nghiệp vụ**. Hai trường tên giống nhau vẫn có thể có nghĩa khác nhau ở các giai đoạn khác.

## 7. Đầu vào không tin cậy phải được phân loại trước

Chuỗi JSON từ mạng, file hoặc queue là dữ liệu ngoài. Ngay cả khi code TypeScript viết:

~~~typescript
type V1 = { schemaVersion: 1; done_count: number };
~~~

thì `JSON.parse` không tự tạo bảo đảm runtime cho `V1`. Phải bắt đầu từ `unknown` và kiểm:

1. Kích thước payload theo byte trước khi tải/parse nếu có thể.
2. Object không phải array, null hoặc primitive.
3. Trường `schemaVersion` thuộc số phiên bản hỗ trợ.
4. Danh sách field, kiểu và miền giá trị đúng với **phiên bản cụ thể**.
5. ID, giá trị số, timestamp và bất biến giữa các trường.
6. Chuyển sang canonical, không giữ alias tới raw object không tin cậy.

**Quy tắc bài học:** reader của mỗi phiên bản từ chối **trường lạ hoặc trường thiếu**. Chính sách strict là lựa chọn của ví dụ, không phải bắt buộc cho mọi protocol. Nếu hệ thống thực cần forward compatibility bằng cách bỏ qua unknown fields, cần quy định rõ và có test riêng; không để parser mặc định quyết định âm thầm.

Khi yêu cầu từ chối **duplicate JSON keys**, phải dùng parser phát hiện ở cấp token/text trước khi tạo object. Sau `JSON.parse` thông thường, thông tin key trùng trong text đã mất.

## 8. Ví dụ TypeScript hoàn chỉnh: ba reader, một canonical model, một writer

Đoạn mã này không dùng thư viện ngoài. Mỗi phiên bản có hợp đồng field riêng, mọi phép đọc trả về **cùng kiểu** `CanonicalProgress`, và hàm ghi chỉ xuất **V3**.

### 8.1. Định nghĩa hợp đồng ở cấp kiểu

~~~typescript
type WireV1 = Readonly<{
  schemaVersion: 1;
  course_id: string;
  learner_id: string;
  done_count: number;
  total_count: number;
}>;

type WireV2 = Readonly<{
  schemaVersion: 2;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: number;
}>;

type WireV3 = Readonly<{
  schemaVersion: 3;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: string | null;
  updatedAt: string | null;
}>;

type CanonicalProgress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: string | null;
  updatedAt: string | null;
}>;

type DecodedProgress = Readonly<{
  data: CanonicalProgress;
  sourceSchemaVersion: 1 | 2 | 3;
}>;
~~~

Mục tiêu của `sourceRevision: string | null` là **không mất bit** khi revision vượt giới hạn số nguyên an toàn của JavaScript. Không dùng `number | bigint | string` tùy ý trong canonical, vì khi đó mọi phép xử lý downstream lại phải phân nhánh theo kiểu biểu diễn.

### 8.2. Validation chung và các bộ đọc theo phiên bản

~~~typescript
const utf8 = new TextEncoder();
const MAX_JSON_BYTES = 4096;
const MAX_ID_BYTES = 128;
const MAX_LESSONS = 1_000_000;
const MAX_REVISION = 9223372036854775807n; // signed int64 max

function requireObject(x: unknown): Record<string, unknown> {
  if (x === null || typeof x !== "object" || Array.isArray(x)) {
    throw new Error("EXPECTED_OBJECT");
  }
  return x as Record<string, unknown>;
}

function requireKeys(
  obj: Record<string, unknown>,
  keys: readonly string[]
): void {
  const actual = Object.keys(obj).sort();
  const expected = [...keys].sort();
  if (actual.length !== expected.length ||
      actual.some((key, i) => key !== expected[i])) {
    throw new Error("UNKNOWN_OR_MISSING_FIELD");
  }
}

function validUtf16(s: string): boolean {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      if (i + 1 >= s.length) return false;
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
      !validUtf16(value) ||
      utf8.encode(value).length > MAX_ID_BYTES) {
    throw new Error("INVALID_ID:" + field);
  }
  // Không trim, lowercase hoặc đổi Unicode normalization của ID.
  return value;
}

function requireCount(value: unknown, field: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0 || value > MAX_LESSONS) {
    throw new Error("INVALID_COUNT:" + field);
  }
  return value;
}

function requireV2Revision(value: unknown): string {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_V2_REVISION");
  }
  return String(value);
}

function requireRevision(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value) ||
      BigInt(value) > MAX_REVISION) {
    throw new Error("INVALID_REVISION");
  }
  return value;
}

function requireUtcTime(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("INVALID_TIMESTAMP");
  }
  const parsed = new Date(value);
  if (!Number.isFinite(parsed.getTime()) ||
      parsed.toISOString() !== value) {
    throw new Error("INVALID_TIMESTAMP");
  }
  return value;
}

function makeCanonical(value: CanonicalProgress): CanonicalProgress {
  const courseId = requireId(value.courseId, "courseId");
  const learnerId = requireId(value.learnerId, "learnerId");
  const completedLessons = requireCount(
    value.completedLessons, "completedLessons"
  );
  const totalLessons = requireCount(
    value.totalLessons, "totalLessons"
  );
  if (completedLessons > totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }
  const sourceRevision = requireRevision(value.sourceRevision);
  const updatedAt = requireUtcTime(value.updatedAt);
  // Các component đều là primitive immutable hoặc null.
  return Object.freeze({
    courseId, learnerId, completedLessons, totalLessons,
    sourceRevision, updatedAt
  });
}

function readV1(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "course_id", "learner_id",
    "done_count", "total_count"
  ]);
  return makeCanonical({
    courseId: requireId(raw.course_id, "course_id"),
    learnerId: requireId(raw.learner_id, "learner_id"),
    completedLessons: requireCount(raw.done_count, "done_count"),
    totalLessons: requireCount(raw.total_count, "total_count"),
    sourceRevision: null,
    updatedAt: null
  });
}

function readV2(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons", "sourceRevision"
  ]);
  return makeCanonical({
    courseId: requireId(raw.courseId, "courseId"),
    learnerId: requireId(raw.learnerId, "learnerId"),
    completedLessons: requireCount(
      raw.completedLessons, "completedLessons"
    ),
    totalLessons: requireCount(raw.totalLessons, "totalLessons"),
    sourceRevision: requireV2Revision(raw.sourceRevision),
    updatedAt: null
  });
}

function readV3(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons",
    "sourceRevision", "updatedAt"
  ]);
  return makeCanonical({
    courseId: requireId(raw.courseId, "courseId"),
    learnerId: requireId(raw.learnerId, "learnerId"),
    completedLessons: requireCount(
      raw.completedLessons, "completedLessons"
    ),
    totalLessons: requireCount(raw.totalLessons, "totalLessons"),
    sourceRevision: requireRevision(raw.sourceRevision),
    updatedAt: requireUtcTime(raw.updatedAt)
  });
}

function readAnyJson(text: string): DecodedProgress {
  if (utf8.encode(text).length > MAX_JSON_BYTES) {
    throw new Error("JSON_TOO_LARGE");
  }
  const raw: unknown = JSON.parse(text);
  const obj = requireObject(raw);
  // Chỉ những giá trị numeric literal 1, 2, 3 mới được chấp nhận.
  switch (obj.schemaVersion) {
    case 1:
      return { data: readV1(obj), sourceSchemaVersion: 1 };
    case 2:
      return { data: readV2(obj), sourceSchemaVersion: 2 };
    case 3:
      return { data: readV3(obj), sourceSchemaVersion: 3 };
    default:
      throw new Error("UNSUPPORTED_SCHEMA_VERSION");
  }
}
~~~

**Tính chất cần ghi nhớ:**

- Mỗi `readVn` chỉ hiểu một hợp đồng cũ và trả canonical; **business logic không nhận union V1|V2|V3**.
- `makeCanonical` kiểm lại invariant chung; điều này giúp bất kỳ đường tạo canonical nào cũng phải qua cùng ranh giới.
- `sourceRevision` của V1 vẫn `null`; của V2 được chuyển thành decimal string khi còn chắc chắn chính xác; V3 được giữ không mất bit.
- `updatedAt` chỉ tồn tại khi nguồn đã cung cấp một timestamp hợp lệ.
- `Object.freeze` bảo vệ object ở runtime ở cấp hiện tại. Với kiểu này tất cả component là primitive/null nên không có mutable object lồng; nếu thêm array/map thì phải xử lý alias mới.
- Code giới hạn kích thước **sau khi chuỗi đã vào RAM**. Server phải có thêm giới hạn HTTP body/stream **trước khi đọc toàn bộ** nếu nguồn không tin cậy.
- Không có cơ chế phát hiện duplicate JSON keys trong `JSON.parse`. Khi protocol cần cấm key trùng ở dạng text, dùng parser chuyên biệt.

### 8.3. Một writer V3 duy nhất

~~~typescript
function writeV3(canonical: CanonicalProgress): string {
  const value = makeCanonical(canonical);
  const wire: WireV3 = {
    schemaVersion: 3,
    courseId: value.courseId,
    learnerId: value.learnerId,
    completedLessons: value.completedLessons,
    totalLessons: value.totalLessons,
    sourceRevision: value.sourceRevision,
    updatedAt: value.updatedAt
  };
  return JSON.stringify(wire);
}

function canonicalEqual(
  a: CanonicalProgress, b: CanonicalProgress
): boolean {
  return a.courseId === b.courseId &&
    a.learnerId === b.learnerId &&
    a.completedLessons === b.completedLessons &&
    a.totalLessons === b.totalLessons &&
    a.sourceRevision === b.sourceRevision &&
    a.updatedAt === b.updatedAt;
}
~~~

Writer **không** nhận loại union `WireV1|WireV2|WireV3` để ghi lại “đúng format ban đầu”. Nó nhận canonical có invariant đã được kiểm, rồi tạo đúng một dạng V3. Chính sách field order của `JSON.stringify` không thay thế canonical byte format cho chữ ký số; ở đây ta chỉ yêu cầu **bằng về giá trị**.

### 8.4. Thử ba phiên bản, dữ liệu lỗi và phép chuẩn hóa

Các đoạn 8.1–8.4 ghép nối được trong **một tệp TypeScript**, ví dụ `schemaEvolutionDemo.ts`:

~~~typescript
const v1Json = JSON.stringify({
  schemaVersion: 1,
  course_id: "course-42",
  learner_id: "learner-7",
  done_count: 6,
  total_count: 8
});

const v2Json = JSON.stringify({
  schemaVersion: 2,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceRevision: 4
});

const v3Json = JSON.stringify({
  schemaVersion: 3,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceRevision: "9007199254740993",
  updatedAt: "2026-12-13T00:00:00.000Z"
});

function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error("ASSERTION: " + message);
}

function expectReject(json: string, reason: string): void {
  let rejected = false;
  try {
    readAnyJson(json);
  } catch {
    rejected = true;
  }
  assert(rejected, reason);
}

for (const json of [v1Json, v2Json, v3Json]) {
  const original = readAnyJson(json);
  const outputJson = writeV3(original.data);
  const normalized = readAnyJson(outputJson);

  assert(
    normalized.sourceSchemaVersion === 3,
    "writer must emit only V3"
  );
  assert(
    canonicalEqual(original.data, normalized.data),
    "semantic round trip mismatch"
  );
}

const fromV1 = readAnyJson(v1Json).data;
assert(fromV1.sourceRevision === null, "invented revision");
assert(fromV1.updatedAt === null, "invented timestamp");

const fromV3 = readAnyJson(v3Json).data;
assert(
  fromV3.sourceRevision === "9007199254740993",
  "lost int64 precision"
);

expectReject(JSON.stringify({
  schemaVersion: 1, course_id: "C", learner_id: "L",
  done_count: 9, total_count: 8
}), "invalid counts accepted");

expectReject(JSON.stringify({
  schemaVersion: 2, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: Number.MAX_SAFE_INTEGER + 2
}), "unsafe revision accepted");

expectReject(JSON.stringify({
  schemaVersion: 3, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: "0001", updatedAt: null
}), "noncanonical revision accepted");

expectReject(JSON.stringify({
  schemaVersion: 3, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: "1",
  updatedAt: "2025-02-30T00:00:00.000Z"
}), "nonexistent date accepted");

console.log("PASS: read V1/V2/V3, write V3, reject invalid");
~~~

Khi có TypeScript và runtime hiện đại hỗ trợ `TextEncoder`, `BigInt`, có thể biên dịch theo cấu hình phù hợp, ví dụ:

~~~bash
tsc --target ES2022 --lib ES2022,DOM \
  --module commonjs schemaEvolutionDemo.ts
node schemaEvolutionDemo.js
~~~

Đầu ra kỳ vọng:

~~~text
PASS: read V1/V2/V3, write V3, reject invalid
~~~

Các kiểu `WireV1` và `WireV2` được khai báo như tài liệu hợp đồng; decoder nhận `Record<string, unknown>` để **kiểm dữ liệu runtime** trước khi dựng canonical. Không được chuyển `JSON.parse(text) as WireV3` rồi bỏ qua validation.

## 9. Ba lớp an toàn độc lập: parse, schema và nghiệp vụ

Giải mã thành công không có nghĩa dữ liệu được phép áp dụng:

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| **Transport/parse** | Byte limit, JSON syntax, framing, UTF-8 | Body không quá giới hạn |
| **Schema decoder** | Version, tên field, type, range, timestamp | V2 revision là safe integer |
| **Domain construction** | Bất biến giữa field, ID, null/unknown | `completed <= total` |
| **Application** | Phân quyền, ownership, tenant, workflow | Learner thuộc khóa học phù hợp |
| **Persistence** | Revision/CAS, uniqueness, transaction | Không ghi đè bản mới bằng dữ liệu cũ |

Không để codec tự truy cập database, đọc clock, gọi mạng hoặc áp dụng quyền mà không được truyền vào. Bộ đọc lý tưởng là phép chuyển từ **raw data → canonical hoặc lỗi có cấu trúc**; service tầng ngoài quyết định hành động tiếp theo.

### 9.1. Giá trị mặc định phải là quyết định có chứng cứ

Giả sử V1 không có `updatedAt`. Chọn `null` trong canonical vì **không biết**. Trường hợp khác, nếu V1 quy định rõ “thiếu `isArchived` tương đương false”, thì adapter có thể gán `false` theo đúng **hợp đồng lịch sử**.

Quy tắc:

- **Default có chứng cứ** từ schema cũ → có thể map.
- **Default tiện tay** để qua validation → không nên.
- **Không thể biểu diễn unknown** trong kiểu chuẩn nhưng dữ liệu cũ thiếu → xem lại canonical hoặc tách nhóm dữ liệu, không tự bịa.

### 9.2. Không chuẩn hóa ID tùy tiện

`course-42` và `COURSE-42` có thể là hai ID khác nhau trong một hệ thống phân biệt chữ hoa/thường. Việc adapter tự lowercase, trim, đổi Unicode normalization hoặc nối/tách ID có thể làm các bản ghi từng khác nhau trở thành cùng một khóa.

Nếu cần đổi quy tắc ID, phải thực hiện **migration danh tính** riêng, có phát hiện collision, referential integrity và khả năng rollback; đó không chỉ là rename field.

## 10. Đọc nhiều phiên bản bằng adapter hay bằng chuỗi upcaster?

Có hai cách tổ chức chính:

**Đọc trực tiếp về canonical:**

~~~text
V1 ----> Canonical
V2 ----> Canonical
V3 ----> Canonical
~~~

**Chuỗi upcaster:**

~~~text
V1 -> V2 -> V3 -> Canonical
V2 ------> V3 -> Canonical
V3 ------------> Canonical
~~~

| Tiêu chí | Adapter trực tiếp | Chuỗi upcaster |
|---|---|---|
| Logic mỗi version | Một hàm version → canonical | Mỗi bước chỉ biết phiên bản kề |
| Chi phí thay đổi canonical | Có thể sửa nhiều adapter | Có thể sửa bước cuối/kiểu trung gian |
| Debug lỗi dữ liệu cũ | Đường chuyển ngắn | Cần theo dõi mọi bước trong chuỗi |
| Số lần tạo object trung gian | Có thể ít | Có thể nhiều nếu mỗi bước materialize |
| Quy tắc đổi ngữ nghĩa | Tường minh tại adapter | Có thể phân tán qua nhiều phiên bản |
| Dùng khi nào | Ít phiên bản, canonical ổn định | Nhiều thay đổi tuần tự, cần tái dùng bước migration |

### 10.1. Chuỗi upcaster không phải đường đi mặc định an toàn

Giả sử V1 không có revision. V1 → V2 yêu cầu trường `sourceRevision` kiểu number, không nullable. Nếu upcaster buộc đi qua V2, nó có thể phải **bịa revision = 0**, dẫn đến sai ngữ nghĩa. Trong ví dụ này, **đọc V1 trực tiếp về canonical V3 có revision nullable** là phương án trung thực hơn.

Nếu bắt buộc dùng upcaster chain, định dạng trung gian phải có khả năng **giữ unknown** và ghi rõ provenance; không tạo các object V2 “giả hợp lệ” chỉ để nối chuỗi.

### 10.2. Không sử dụng vòng lặp thử tất cả decoder

~~~text
Sai:
  thử decode V3
  nếu lỗi -> thử V2
  nếu lỗi -> thử V1
~~~

Một payload V3 bị lỗi kiểu có thể vô tình bị decoder V1 “đọc được” nếu policy quá lỏng, che lỗi dữ liệu. Hãy **đọc discriminator version trước**, rồi dispatch đúng decoder; nếu version không được hỗ trợ thì từ chối rõ.

### 10.3. Version tường minh là một phần của hợp đồng

Nếu dữ liệu cũ vốn **không có trường version**, phải có một quy tắc nhận diện đáng tin cậy như version của container file, migration manifest, nguồn dữ liệu hoặc một mốc cutover đã được chứng minh. Không suy phiên bản chỉ từ tên field trùng lặp hay “cứ thiếu field X thì coi là V1” nếu có nhiều khả năng.

## 11. “Đọc nhiều, ghi chuẩn” có phải tự ghi lại ngay khi đọc?

Không. Có ba hành động khác nhau:

**Read normalization:** Đọc payload V1, chuyển thành canonical và trả về cho phép xử lý. Bản ghi đã lưu **không nhất thiết thay đổi**.

**New write:** Khi nghiệp vụ tạo hoặc cập nhật dữ liệu, layer ghi xuất **V3** theo hợp đồng hiện tại.

**Storage migration:** Một job riêng quyết định có ghi lại các bản cũ thành V3 hay không, với kiểm tra phiên bản, transaction, backup và giám sát.

~~~text
HTTP GET:
  store V1 -> readV1 -> Canonical -> response
  store V1 vẫn giữ nguyên

HTTP PATCH:
  store V1 -> readV1 -> Canonical -> apply(action)
           -> validate -> writeV3 -> CAS/transaction -> store V3

Backfill:
  scan V1/V2 -> read -> Canonical -> writeV3
             -> conditional update -> store V3
~~~

Việc **GET làm thay đổi dữ liệu** âm thầm có thể tạo hành vi khó dự đoán: đọc trở nên có side effect, gây xung đột cạnh tranh, thay đổi audit timestamps, tiêu thụ I/O ghi và phá kỳ vọng của cache/monitoring. Nếu hệ thống chọn **migrate-on-read**, hãy biến đó thành một thao tác rõ ràng, giới hạn, idempotent và có cơ chế xử lý lỗi; không xem đó là tác dụng phụ vô hại của decoder.

### 11.1. Read-path chuẩn không phải lúc nào cũng dùng để rewrite

Một bản ghi cũ chỉ có `done_count`, không có danh sách ID các bài hoàn thành. Nếu canonical mới yêu cầu ID bài, việc đọc có thể được phép trả một **legacy summary view** cho truy vấn báo cáo nhưng **không được** ghi đè bản cũ bằng một dữ liệu “mới” giả tạo. Migration chỉ hợp lệ nếu có quy tắc chuyển đổi bảo toàn thông tin cần thiết.

### 11.2. Cẩn trọng với timestamps vận hành

`updatedAt` trong domain thường trả lời “thực thể được cập nhật khi nào?”. Nếu backfill chỉ thay định dạng JSON mà không đổi ý nghĩa nghiệp vụ, **không được tự thay** `updatedAt` bằng thời điểm migration.

Nếu cần biết khi nào payload đã được di chuyển, hãy dùng một trường **migration timestamp** riêng ở metadata vận hành hoặc audit. Không trộn ngày “đổi lược đồ” với ngày “tiến độ học viên thay đổi”.

## 12. Ghi chuẩn phải có kiểm tra đồng thời

Giả sử tiến độ `(course-42, learner-7)` đang lưu payload V1. Một worker chạy job migration, trong khi một request mới đánh dấu học viên hoàn thành thêm một bài.

~~~text
T0  Migrator đọc V1: completed=6, storageRevision=12
T1  API đọc V1:      completed=6, storageRevision=12
T2  API tính xong:   completed=7, ghi V3, revision=13
T3  Migrator ghi V3 dựa trên completed=6  <-- mất cập nhật!
~~~

Đây là **lost update**, dù cả hai bên đều ghi đúng schema V3. Cần kiểm tra **row revision** tại thời điểm ghi.

### 12.1. Phân biệt revision lưu trữ và revision nằm trong payload

Trong ví dụ, V1 không có `sourceRevision`. Tuy nhiên, database có thể giữ một cột riêng `row_revision` cho mọi hàng. Cột này dùng để điều khiển CAS:

~~~text
Storage envelope:
  key = (courseId, learnerId)
  storageSchemaVersion = 1 | 2 | 3
  rowRevision = 12
  payload = JSON V1/V2/V3

Domain payload:
  sourceRevision = null | decimal int64 string
~~~

`rowRevision` là bộ đếm cập nhật do persistence quản lý; `sourceRevision` là một field nghiệp vụ/nguồn được truyền trong payload. **Không tự đồng nhất chúng** chỉ vì cả hai có chữ “revision”. Nếu hệ thống định nghĩa chúng cùng nghĩa, điều đó phải là một hợp đồng riêng được công bố và kiểm thử.

### 12.2. Ví dụ conditional update với SQL minh họa

~~~sql
-- Ví dụ dạng PostgreSQL. Cú pháp :namedParameter chỉ là placeholder
-- cho prepared statements của application, không chạy trực tiếp trong psql.
UPDATE progress_store
SET
    payload_json = CAST(:canonicalV3Json AS jsonb),
    storage_schema_version = 3,
    row_revision = row_revision + 1
WHERE course_id = :courseId
  AND learner_id = :learnerId
  AND row_revision = :expectedRowRevision
  AND storage_schema_version = :expectedSchemaVersion
RETURNING row_revision;
~~~

Trong code thật, dùng **parameter binding** theo driver. Nếu cú pháp ép kiểu kết hợp named parameter không được driver hỗ trợ, cần sửa thành cú pháp placeholder của driver hoặc dùng `CAST(... AS jsonb)` phù hợp. Không nối raw JSON vào SQL bằng string concatenation.

Diễn giải:

- Một hàng được cập nhật → tại thời điểm atomic update, revision/version khớp kỳ vọng.
- Không có hàng được cập nhật → dữ liệu đã đổi, bị xóa hoặc version không khớp; **không** coi migration thành công.
- Khi conflict, đọc lại row mới và đánh giá: nếu đã là V3 hợp lệ thì **bỏ qua**; nếu còn cũ thì có thể retry theo ngân sách.
- Nếu write tạo event/checkpoint, dùng transaction chứa các thay đổi phải nhất quán với nhau.

**CAS không thay thế ràng buộc nghiệp vụ.** Với request cập nhật “thêm một bài hoàn thành”, sau conflict phải tính lại action trên state mới thay vì ghi lại payload cũ với một revision mới.

### 12.3. Không có cột revision trong storage cũ?

Nếu bảng di sản chưa từng có `row_revision`, không thể giả định revision bằng 0 rồi tiến hành rewrite song song với mọi writer. Có thể cần:

- Thêm cột metadata bằng một bước migration an toàn trước.
- Dùng transaction/locking thích hợp khi chuyển đổi.
- Dùng comparison với payload/checksum phiên bản cũ trong điều kiện UPDATE nếu phù hợp và đủ tin cậy.
- Có thời gian tạm dừng writer hoặc single-owner migration cho nguồn không hỗ trợ CAS.

Chiến lược đúng phụ thuộc database isolation và khả năng ghi cạnh tranh. **Đừng tạo cảm giác an toàn bằng một biến revision chỉ tồn tại ở phía ứng dụng**.

## 13. Backfill theo lô có thể tiếp tục sau sự cố

Khi nhiều triệu bản ghi lịch sử vẫn dùng V1/V2, một job di chuyển toàn bộ thành V3 không nên đọc và giữ mọi payload trong RAM.

~~~text
Backfill job
  |
  +-> chọn snapshot/scan window đã xác định
  |
  +-> lấy batch N hàng theo keyset cursor
  |
  +-> từng row: dispatch reader -> canonical -> writer V3
  |
  +-> conditional update theo rowRevision/version
  |
  +-> commit checkpoint + metrics
  |
  '--> batch tiếp theo đến hết
~~~

### 13.1. Keyset cursor và tính nhất quán của nguồn

Ví dụ, quét theo khóa `(course_id, learner_id)` hoặc một ID tăng đơn điệu. Offset pagination trên bảng đang có thêm/xóa hàng có thể bỏ sót/trùng bản ghi. Keyset có thể hạn chế vấn đề nhưng **không tự tạo snapshot nhất quán**.

Trước khi chạy cần quyết định:

- Quét một snapshot database tại một thời điểm, hay quét bảng live với CAS?
- Bản ghi mới xuất hiện trong lúc migration sẽ được writer mới tạo bằng V3 hay phải được quét lại?
- Nếu bản cũ được cập nhật thành V3 trước khi migrator tới, sẽ skip thế nào?
- Nếu có deletion, tombstone hoặc đổi khóa, phải xử lý ra sao?

Một cách phổ biến là bật **writer V3 trước**, sau đó backfill các row legacy; tại thời điểm hoàn tất cần kiểm tra lại **số lượng row cũ còn tồn**, không dựa duy nhất vào việc cursor đã tới cuối.

### 13.2. Pseudocode idempotent cho từng row

~~~typescript
type StoredRow = Readonly<{
  key: string;
  storageSchemaVersion: number;
  rowRevision: bigint;
  payloadJson: string;
}>;

interface ProgressStore {
  listLegacyAfter(cursor: string | null, limit: number):
    Promise<readonly StoredRow[]>;

  // Atomic compare-and-swap: chỉ trả true nếu đã ghi thành công.
  replaceIfUnchanged(input: {
    key: string;
    expectedSchemaVersion: number;
    expectedRowRevision: bigint;
    newPayloadJson: string;
    newSchemaVersion: 3;
  }): Promise<boolean>;
}

async function migrateOne(
  store: ProgressStore, row: StoredRow
): Promise<"MIGRATED" | "SKIPPED" | "CONFLICT"> {
  if (row.storageSchemaVersion === 3) return "SKIPPED";

  const decoded = readAnyJson(row.payloadJson);
  if (decoded.sourceSchemaVersion !== row.storageSchemaVersion) {
    throw new Error("ENVELOPE_PAYLOAD_VERSION_MISMATCH");
  }

  // Chỉ mã hóa sang V3; không tự tạo revision/timestamp.
  const outputJson = writeV3(decoded.data);
  const changed = await store.replaceIfUnchanged({
    key: row.key,
    expectedSchemaVersion: row.storageSchemaVersion,
    expectedRowRevision: row.rowRevision,
    newPayloadJson: outputJson,
    newSchemaVersion: 3
  });
  return changed ? "MIGRATED" : "CONFLICT";
}
~~~

Đây là **pseudocode giao diện lưu trữ**, không phải thư viện DB có thể chạy độc lập. Code gọi phải validate `row.key` trùng khóa bên trong payload trước khi update, dùng prepared statements, quản lý transaction, retry budget và giới hạn tài nguyên.

**Lưu ý về idempotency:** lần chạy đầu thành công làm row thành V3; lần chạy lại đọc row V3 sẽ bỏ qua. Nếu crash sau DB commit nhưng trước khi phản hồi, chạy lại không nhân đôi tác dụng nghiệp vụ. Cần tránh phát event “progress changed” chỉ vì **định dạng** đổi; nếu có sự kiện migration, hãy dùng mã event riêng và outbox/dedup phù hợp.

### 13.3. Chốt checkpoint không đồng nghĩa mọi hàng đã thành công

Nếu một batch có 1.000 row, 998 thành công, 1 conflict và 1 invalid:

~~~text
batch 1000:
  migrated = 998
  conflict = 1
  quarantined = 1
  scanned = 1000
~~~

Ta có thể checkpoint “đã quét đến key X” **chỉ khi** lưu đủ trạng thái xử lý cho conflict/quarantine, hoặc một cơ chế quét lại bảo đảm hàng chưa hoàn tất không bị bỏ sót. Nếu chỉ lưu cursor rồi bỏ qua các row lỗi, hệ thống có thể tuyên bố migration xong trong khi vẫn còn dữ liệu cũ.

Các lựa chọn:

1. Không tiến checkpoint qua batch chưa hoàn tất.
2. Ghi durable retry queue/quarantine cho từng row còn vấn đề, cùng checkpoint trong transaction phù hợp.
3. Cho phép cursor đi tiếp nhưng phải có **reconciliation pass** kiểm số legacy còn lại và giải quyết hàng tồn.

**Không có một chính sách chung đúng cho mọi database**; điều bắt buộc là chứng minh được không mất row và có thể tiếp tục an toàn sau crash.

## 14. Chọn eager migration, lazy migration hay chuyển đổi tại thời điểm đọc

| Chiến lược | Cách làm | Ưu điểm | Đánh đổi/rủi ro |
|---|---|---|---|
| **Read adapter only** | Giữ raw cũ, normalize khi đọc | Không tạo write load lớn | Reader cũ phải tồn tại lâu |
| **Eager backfill** | Job quét và viết lại theo lô | Hội tụ tương đối nhanh | DB I/O, lock, backup, vận hành |
| **Migrate on access** | Khi một row được dùng thì rewrite có kiểm soát | Chỉ đổi các row nóng | Đường đọc có side effect, race |
| **Migrate on business write** | Khi entity thật sự đổi, ghi theo format mới | Ít migration thuần túy | Row ít thay đổi vẫn ở bản cũ |
| **New store / dual read** | Viết V3 sang storage mới, đọc fallback cũ | Có thể rollback/đối soát | Đồng bộ hai nguồn, cutover và ownership |

### 14.1. Làm sao chọn?

- Nếu dataset nhỏ và cần bỏ adapter cũ sớm: có thể chọn eager migration trong cửa sổ bảo trì.
- Nếu rất nhiều dữ liệu hiếm khi đọc: read adapter hoặc migration có chọn lọc có thể kinh tế hơn.
- Nếu hệ thống phải giữ audit/event lịch sử nguyên gốc: thường **không rewrite sự kiện bất biến**; upcast khi đọc.
- Nếu nhiều writer phiên bản khác nhau còn chạy: triển khai hỗ trợ reader trước, kiểm soát cutover writer, rồi mới migrate.
- Nếu việc chuyển đổi mất thông tin: phải có phương án giữ legacy/raw hoặc enrich có chứng cứ, không ép viết V3 bằng giá trị bịa.

### 14.2. Rollback được đến đâu?

Với backfill ghi đè bản cũ, rollback code về một phiên bản **không đọc được V3** có thể làm hệ thống ngừng hoạt động. Vì thế rollback plan phải gồm khả năng đọc format V3, bản sao dữ liệu gốc hoặc migration ngược được chứng minh đúng — không chỉ lệnh rollback bản build.

Nếu V3 chứa dữ liệu không thể biểu diễn trong V2 (ví dụ revision vượt safe integer), **downcast V3 → V2 không bảo toàn dữ liệu**. Không hứa rollback dữ liệu đơn giản bằng cách đổi schemaVersion ngược lại.

## 15. Triển khai an toàn theo expand → migrate → contract

Một lộ trình nhiều giai đoạn:

1. **Expand readers:** phát hành các consumer có khả năng đọc V1, V2 và V3. Không bật writer V3 trước khi những consumer cần hỗ trợ đã được cập nhật.
2. **Verify compatibility:** chạy golden fixtures và theo dõi tỷ lệ lỗi decode/unknown version. Kiểm thử restore từ backup cũ.
3. **Enable writer V3:** mọi bản ghi mới hoặc nghiệp vụ cập nhật hợp lệ bắt đầu xuất một format chuẩn V3. Ngăn đường ghi mới tạo thêm V1/V2.
4. **Backfill in bounded batches:** dùng CAS, checkpoint, quarantine và giới hạn throughput để không làm nghẽn traffic production.
5. **Reconcile:** quét/count các bản ghi V1/V2 còn lại, kiểm tra checksum/field semantic và xác nhận không mất row.
6. **Contract:** chỉ bỏ reader cũ khi đã xét retention, backup, replay events, batch export, disaster recovery và mọi consumer phụ thuộc.

Điểm mấu chốt là **thứ tự triển khai**. Trong hệ thống rolling deployment, một khoảng thời gian có thể tồn tại đồng thời nhiều phiên bản ứng dụng. Nếu writer phát V3 khi consumer vẫn chỉ biết V2, dữ liệu mới có thể gây lỗi ngay cả khi code V3 hoàn toàn đúng.

### 15.1. Ma trận phiên bản producer/consumer

| Producer / Consumer | Chỉ đọc V1/V2 | Đọc V1/V2/V3 |
|---|---|---|
| Chỉ ghi V1/V2 | Tương thích trong phạm vi cũ | Tương thích |
| Chỉ ghi V3 | **Không tương thích** | Tương thích |

Đây là lý do cần triển khai hỗ trợ decoder mới **trước** khi chuyển writer, hoặc có một lớp chuyển đổi tạm ở ranh giới để bảo vệ consumer chưa nâng cấp.

### 15.2. Dual-write không tự bảo đảm đồng nhất

Một giai đoạn chuyển storage có thể muốn ghi đồng thời bảng cũ và bảng mới. Nếu chỉ:

~~~text
write old DB -> success
write new DB -> timeout
~~~

thì hai bên có thể khác nhau. Cần transaction khi cùng database và cùng vùng atomic commit, hoặc outbox/event-driven replication, dedup, reconciliation khi hai hệ thống không có transaction chung.

Không dùng việc có **hai bản ghi** như bằng chứng đã có tính sẵn sàng; nhiều nguồn sự thật thiếu giao thức còn tạo lỗi khó phát hiện hơn.

## 16. Các tình huống cần giữ dữ liệu gốc

Không phải mọi thay đổi đều an toàn với quy tắc `decode(old) → canonical → encode(new)`. Có những trường hợp phải giữ **raw payload** hoặc metadata ngoài canonical.

### 16.1. Chữ ký số và byte chính xác

Hai JSON text có thể mang cùng object nhưng khác thứ tự field hoặc khoảng trắng:

~~~json
{"courseId":"C","learnerId":"L"}
~~~

~~~json
{ "learnerId": "L", "courseId": "C" }
~~~

Đọc rồi ghi lại có thể làm byte thay đổi, kéo theo checksum/signature gốc không còn hợp lệ. Với tài liệu/sự kiện được ký, giữ **raw bytes** để kiểm xác thực, và tạo bản chuẩn hóa riêng cho compute; không giả định JSON stringify tạo canonical byte độc lập ngôn ngữ.

### 16.2. Unknown fields mang ý nghĩa cho hệ thống khác

Nếu canonical model của service A cố tình bỏ field của service B, A đọc rồi rewrite sẽ **xóa field B**. Điều đó chỉ an toàn nếu hợp đồng khẳng định A sở hữu toàn bộ payload và field lạ được phép loại bỏ.

Nếu cần **round-trip preservation**, phải:

- Giữ một vùng extension fields với quy tắc namespace/validation/lifetime rõ.
- Hoặc giữ raw payload và để owner đúng service thực hiện rewrite.
- Hoặc từ chối migration khi chưa biết các trường cần giữ.

Không dùng `...rawObject` một cách tùy tiện để bảo toàn mọi field từ dữ liệu không tin cậy: điều đó có thể tạo schema injection hoặc rò thông tin. Preservation phải có **allowlist và ownership**.

### 16.3. Event log bất biến

Event sourcing thường coi event đã ghi là sự kiện lịch sử không thay đổi:

~~~text
Event v1 stored permanently
  -> upcast v1 on consumption
  -> aggregate state canonical
  -> emit NEW event v3 for future changes
~~~

Không rewrite mọi event cũ thành V3 nếu điều đó phá audit, signatures, replay semantics hoặc offset của stream. Schema của event có thể phát triển độc lập với schema của snapshot/aggregate và phải có policy version riêng.

### 16.4. Tiến hóa dữ liệu thời gian và đơn vị

Một bản cũ ghi `deadline` theo timezone địa phương nhưng không ghi vùng giờ. Chuyển sang ISO UTC không thể làm chính xác nếu thiếu timezone và quy tắc DST của thời điểm đó. Không gắn `Z` tùy tiện rồi coi thời điểm lịch sử là đúng.

Tương tự, khi đổi đơn vị tiền (đồng → xu) hoặc float → decimal, phải xét rounding và giá trị không biểu diễn được. Các migration như vậy cần **chứng minh bảo toàn miền giá trị**, không chỉ thay kiểu và field name.

## 17. Quarantine, lỗi có cấu trúc và khả năng tiếp tục

Khi một trong nhiều triệu bản ghi lịch sử không đọc được, hệ thống cần phân biệt **lỗi dữ liệu** với **lỗi hạ tầng**:

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| `INVALID_JSON` | Payload không đúng cú pháp | Quarantine/human review |
| `UNSUPPORTED_SCHEMA_VERSION` | V0 hoặc V4 chưa có decoder | Route theo owner, không đoán |
| `INVALID_DOMAIN_VALUE` | `completed > total` | Kiểm nguồn, không tự clamp |
| `UNRESOLVABLE_HISTORY` | Cần ID bài nhưng V1 chỉ có count | Đợi enrichment/quyết định nghiệp vụ |
| `CONFLICT` | CAS không cập nhật do row đổi | Đọc lại, skip hoặc retry có giới hạn |
| `TRANSIENT_STORAGE_ERROR` | Timeout/connection reset | Retry có backoff và giới hạn |
| `AUTHORIZATION_ERROR` | Job không có quyền trên tenant | Dừng/điều tra, không retry vô hạn |
| `OUT_OF_RESOURCES` | Bộ nhớ, disk, queue quá tải | Giảm concurrency, giới hạn batch |

### 17.1. Không sử dụng một kiểu lỗi cho mọi trường hợp

~~~typescript
type MigrationOutcome =
  | { kind: "migrated"; key: string }
  | { kind: "alreadyCurrent"; key: string }
  | { kind: "conflict"; key: string }
  | { kind: "quarantined"; key: string; reasonCode: string };
~~~

Ở đây dùng **tagged union** để mô tả các kết quả hợp lệ thay vì gán `success: boolean` và hàng loạt field nullable. Đây là cách biểu diễn dữ liệu hợp với DOP: mỗi trường hợp mang đúng thông tin cần thiết.

### 17.2. Hồ sơ quarantine tối thiểu

Một bản ghi lỗi cần có đủ thông tin để điều tra nhưng không lộ bí mật:

~~~text
jobId
sourceType / sourceId
sourceOffset hoặc rowKey
expectedSchemaVersion
observedSchemaVersion (nếu đọc được)
reasonCode
payloadHash
firstSeenAt / lastSeenAt
attemptCount
resolutionStatus
~~~

`payloadHash` hỗ trợ đối chiếu nhưng không thay thế bản lưu gốc cần phục vụ điều tra. Raw payload có thể chứa dữ liệu cá nhân hoặc thông tin nhạy cảm, nên chỉ lưu trong kho được bảo vệ với kiểm soát quyền và retention theo chính sách; không ghi nguyên payload vào log/metric label.

### 17.3. Retry không dành cho lỗi cấu trúc

Một JSON thiếu `courseId` sẽ không tự hợp lệ sau 1.000 lần retry. Phân biệt:

- **Permanent:** lỗi schema/invariant, đưa vào quarantine theo chính sách.
- **Transient:** DB timeout, 429, lỗi mạng, retry backoff + jitter + budget.
- **Concurrency conflict:** đọc lại và xét phiên bản; không replay payload cũ mù quáng.

Nếu job chỉ tiến được khi không còn lỗi, có thể fail-fast hoặc stop từng partition. Nếu cho phép partial success, phải có **định nghĩa hoàn thành**: “hoàn tất 99,9%” khác “100% dữ liệu đã ở V3”.

## 18. Theo dõi tiến trình và chứng minh migration hoàn tất

Các metric nên ghi:

| Metric | Ý nghĩa |
|---|---|
| `read_count{schemaVersion}` | Phân bố phiên bản đầu vào thực tế |
| `write_count{schemaVersion}` | Phát hiện writer cũ còn xuất V1/V2 |
| `legacy_rows_remaining` | Số bản ghi còn ở V1/V2 |
| `migrated_rows` | Số row đã chuyển thành công |
| `skipped_current_rows` | Số row vốn đã ở V3 |
| `conflict_rows` | Mức độ cạnh tranh giữa migrator và writer |
| `quarantine_rows{reasonCode}` | Những lỗi cần điều tra |
| `decode_latency_ms` | Chi phí adapter |
| `backfill_rows_per_second` | Thông lượng di chuyển |
| `read_error_rate` | Tỷ lệ bản ghi không decode được |
| `batch_memory_bytes` | Bộ nhớ của worker/queue mỗi batch |

Không đưa `learnerId` hoặc khóa cá nhân thành label metric có cardinality rất lớn hoặc nhạy cảm. Các metric nên dùng tập label nhỏ như `schemaVersion`, `reasonCode` và shard.

### 18.1. “Cursor đến cuối” không đủ

Để báo migration hoàn thành, cần:

1. Không còn đường ghi tạo V1/V2.
2. Quét/reconcile xác minh `legacy_rows_remaining=0` (hoặc những ngoại lệ được phê duyệt/document).
3. Quarantine/conflict đã được xử lý hoặc có quyết định business chấp nhận giữ raw.
4. Đã kiểm tra khôi phục từ backup cũ và replay những event lịch sử còn dùng.
5. Có test các consumer downstream đọc V3.
6. Có tiêu chí rollback hoặc kế hoạch phục hồi sau triển khai.

Chỉ xóa decoder V1 khỏi code vì “không còn bản ghi trong bảng chính” là quá sớm nếu restore từ backup, file export hoặc event replay vẫn có thể đưa V1 trở lại.

### 18.2. Cần định nghĩa mục tiêu thành công

Một báo cáo nên phân biệt:

~~~text
Scanned:       10,000,000
Migrated:       9,600,000
Already V3:      390,000
Conflict:            5,000
Quarantine:          5,000
Unresolved:         10,000
~~~

Các con số này **chỉ minh họa một báo cáo có tổng hợp nhất quán**: 9.600.000 + 390.000 + 5.000 + 5.000 = 10.000.000 đã quét, trong đó 10.000 còn cần giải quyết. Không dùng thống kê “đã quét” như thay thế cho “đã chuyển thành công”.

## 19. Hiệu năng: normalization trực tiếp, cache và chi phí backfill

Việc hỗ trợ nhiều phiên bản có chi phí:

- Parse/detect version.
- Validate schema của version tương ứng.
- Đổi tên/kiểu và dựng canonical.
- Đọc/ghi database hoặc storage khi migration.
- Allocation của DTO trung gian, JSON strings/buffers và bản sao.

### 19.1. Tính toán sơ bộ

Với tổng `N` row, phần `p_v` thuộc version `v` và chi phí trung bình `t_v` để decode/normalize một row:

\[
T_{\mathrm{decode}}
\approx N\sum_v p_v t_v.
\]

Đây là mô hình lý tưởng chưa tính queue, GC, cache, I/O và biến thiên kích thước row. Nó giúp đặt câu hỏi: phiên bản nào chiếm nhiều dữ liệu và có decoder chậm nhất?

Với backfill, wall-clock thường bị giới hạn bởi **I/O/transaction throughput** chứ không chỉ CPU decode. Nếu mỗi row có 2 KB payload và phải đọc rồi viết lại, lưu lượng và log/replication có thể tăng mạnh; cần throttle để bảo vệ workload production.

### 19.2. Không materialize chuỗi upcast không cần thiết

Để chuyển V1 sang canonical, một đường có thể tạo:

~~~text
Raw V1 object
  -> temp V2
  -> temp V3
  -> canonical
~~~

Một adapter trực tiếp có thể:

~~~text
Raw V1 object -> canonical
~~~

Cách thứ hai giảm số object theo mã nguồn và giúp quản lý logic thiếu thông tin, nhưng performance thật phụ thuộc JIT/runtime, parser, dạng dữ liệu và số lần dùng kết quả. Không hy sinh chất lượng hợp đồng để loại vài object chưa được đo.

### 19.3. Bố trí theo cột khi batch lớn

Sau khi các version được normalized, một job phân tích có thể chuyển các trường số sang mảng liên tục:

~~~text
CanonicalProgress[]
       |
       v
completedLessons: int32[]
totalLessons:     int32[]
validity:         bitmap
~~~

Kernel tính nhiều tỷ lệ hoặc aggregate có thể tận dụng locality, batch và SIMD hơn so với truy cập rải rác nhiều object. Nhưng việc dựng SoA **có chi phí chuyển đổi**, và khả năng vectorization phụ thuộc compiler/runtime. Khi mỗi bản ghi chỉ được dùng một lần rồi ghi JSON, conversion có thể không đáng.

Một thiết kế DOP thường giữ **canonical schema logic** tại ranh giới dịch vụ, còn **physical layout** được chọn theo workload nóng, không bắt mọi hệ thống dùng cùng object layout.

### 19.4. Benchmark đúng hai mục tiêu

**Đo decoder riêng:** cùng raw payloads V1/V2/V3, đo bytes/op, throughput, allocation, latency, tỷ lệ lỗi.

**Đo end-to-end:** load → decode → normalize → compute → encode V3 → CAS/write → checkpoint, đo throughput, replication lag, DB contention, peak memory và thời gian hoàn tất.

Đừng tuyên bố một decoder “nhanh hơn 50%” là toàn migration nhanh hơn 50% khi database write/log có thể chiếm phần lớn thời gian.

## 20. Bộ kiểm thử bắt buộc cho đọc nhiều/ghi chuẩn

### 20.1. Golden fixtures cho từng phiên bản

Lưu những payload có thể kiểm chứng độc lập:

| Fixture | Input | Canonical mong đợi |
|---|---|---|
| `v1-basic` | `done_count=6,total_count=8` | completed=6,total=8, revision=null, updatedAt=null |
| `v2-revision` | revision number=4 | revision string="4" |
| `v3-large-revision` | revision="9007199254740993" | Giữ đúng chuỗi |
| `v3-time` | timestamp UTC hợp lệ | Không đổi thời điểm |
| `v1-zero` | 0/0 | Count hợp lệ, không NaN |

Trong test phải so **giá trị field** thay vì chỉ so reference hoặc kết quả stringify tùy ý. Cùng ngữ nghĩa có thể được serialize với thứ tự field khác.

### 20.2. Property: đọc rồi ghi chuẩn

Với một payload hợp lệ `x_v`:

\[
\operatorname{readV3}
(\operatorname{writeV3}(\operatorname{readV}(x_v)))
=
\operatorname{readV}(x_v).
\]

Ký hiệu bên trái là một phép round-trip ở **mức canonical data**, không yêu cầu byte gốc bằng byte mới.

Thêm property:

\[
\operatorname{writeV3}(
\operatorname{readV3}(\operatorname{writeV3}(c)))
\]

vẫn là wire V3 hợp lệ cho mọi canonical `c` hợp lệ. Nếu serializer có output order cố định, test có thể còn so byte trong cùng implementation, nhưng không mặc định mọi ngôn ngữ tạo cùng byte JSON.

### 20.3. Negative cases

| Dữ liệu lỗi | Kết quả mong đợi |
|---|---|
| Không có `schemaVersion` | Từ chối |
| `schemaVersion=4` | UNSUPPORTED |
| V1 thiếu `done_count` | INVALID |
| V2 chứa cả `done_count` và `completedLessons` | Từ chối theo strict policy |
| V2 revision không phải safe integer | Từ chối |
| V3 revision là number thay vì decimal string | Từ chối |
| V3 revision = "0001" | Từ chối dạng chưa canonical |
| V3 revision vượt signed 64-bit max | Từ chối |
| V3 `updatedAt` là ngày không tồn tại | Từ chối |
| Completed âm hoặc lớn hơn total | Từ chối |
| ID trắng, sai Unicode hoặc vượt byte limit | Từ chối |
| Một field tùy ý chứa object sâu/lớn | Từ chối bằng schema/size limits |
| Duplicate JSON keys (nếu policy cấm) | Parser token-level từ chối |
| Metadata envelope không khớp version payload | Quarantine, không rewrite |
| Payload key khác key của row DB | Từ chối, bảo vệ identity |

### 20.4. Test concurrency và fault injection

Các case quan trọng:

1. **Hai worker migrate cùng row:** chỉ một CAS thành công; worker còn lại retry/skip không ghi đè.
2. **Business write xen giữa backfill:** migrator cũ không ghi đè state mới.
3. **Commit thành công nhưng mất ACK:** retry không lặp side effect hoặc event nghiệp vụ.
4. **Crash giữa batch:** checkpoint và trạng thái từng row cho phép tiếp tục không bỏ sót.
5. **Có row sai:** quarantine không làm mất dữ liệu gốc; trạng thái job phản ánh lỗi.
6. **Rolling deployment:** reader cũ không nhận payload V3 trước khi được nâng cấp.
7. **Restore backup V1:** reader đang chạy vẫn hỗ trợ hoặc có pipeline restore/upcast.
8. **Backfill chạy quá nhanh:** có throttling/backpressure và metrics bảo vệ DB.

### 20.5. Fuzzing decoder

Sinh payload JSON lệch kiểu, thiếu field, số rất lớn, chuỗi Unicode lỗi, object lồng sâu và trường lạ. Fuzzer có thể kết hợp test theo property:

~~~text
valid input  -> canonical hợp lệ hoặc lỗi rõ
invalid input -> không tạo canonical vi phạm invariant
mọi input    -> không khiến reader cấp phát vô hạn
~~~

Với parser dữ liệu từ mạng/file, giới hạn tổng byte/độ sâu cần được bảo vệ ở tầng nhận dữ liệu, không chỉ sau `JSON.parse`.

## 21. Case study: nâng cấp dữ liệu tiến độ mà vẫn phục vụ request

Một hệ thống đang có:

- **80% row V1** dùng snake_case, không có revision trong payload.
- **20% row V2** dùng camelCase và revision JSON number.
- Hai API instance cũ vẫn có thể ghi V2.
- Một job báo cáo hàng đêm đọc toàn bảng.
- Một service sự kiện đang tiêu thụ payload từ queue.
- Yêu cầu mới: mọi dữ liệu **ghi mới** phải là V3 với revision chuỗi, timestamp UTC hoặc unknown rõ ràng.

Không thể chỉ deploy một encoder V3 rồi chạy lệnh UPDATE toàn bảng. Hãy thực hiện theo các giai đoạn:

### Giai đoạn 1 — Khóa hợp đồng và chuẩn bị fixtures

1. Xác minh `done_count` của V1 thật sự cùng ý nghĩa `completedLessons` ở V2.
2. Xác định nguồn `sourceRevision` của V2 có luôn ở miền safe integer hay không.
3. Kiểm tra field `updatedAt` là dữ liệu chưa từng tồn tại ở V1/V2; chọn `null`, không gán giờ hiện tại.
4. Thống nhất hành vi với bản ghi không có `schemaVersion` (ở ví dụ này: từ chối).
5. Ghi golden fixtures cho V1/V2/V3, Unicode, sourceRevision lớn và ngày không hợp lệ.
6. Đảm bảo row key của database trùng `(courseId,learnerId)` trong payload sau normalization.

### Giai đoạn 2 — Deploy read adapters, writer vẫn V2

Triển khai code đọc cả V1/V2/V3 lên API, báo cáo và consumer queue. Ban đầu **chưa thay đổi writer**. Chạy canary, theo dõi decode latency và lỗi version.

Nếu một consumer vẫn chỉ hỗ trợ V2, cần cập nhật trước hoặc có adapter ở ranh giới. Test API GET với các row lịch sử, xác minh không làm thay đổi row trong database.

### Giai đoạn 3 — Chuyển writer sang V3

Khi các consumer cần thiết đã hiểu V3:

1. Tắt mọi đường ghi V2 thông qua feature flag/cutover có kiểm soát.
2. Các request update đi qua `readAnyJson`, `apply` rồi `writeV3`.
3. Database áp dụng CAS theo `row_revision` độc lập với schemaVersion.
4. Monitor `write_count{schemaVersion=2}`; nếu vẫn tăng, truy nguồn writer cũ.
5. Không sửa event lịch sử: event mới có schema riêng phù hợp policy.

### Giai đoạn 4 — Backfill các row chưa cập nhật

Quét V1/V2 theo bounded batches. Mỗi row đi qua validate → canonical → writeV3 → CAS. Khi gặp conflict, đọc lại; nếu row đã V3 thì skip. Khi payload không thể map, quarantine nguyên nhân có kiểm soát.

Đặt ngân sách throughput để không làm tăng latency request hoặc replication lag vượt ngưỡng hoạt động. Giữ checkpoint, metrics, danh sách retry.

### Giai đoạn 5 — Reconcile và công bố hoàn tất

Không chỉ nhìn log “job finished”. Đối soát số row theo schemaVersion, số quarantine còn mở, số writer cũ, báo cáo và khả năng restore backup. Chỉ bỏ adapter V1/V2 khi retention và mọi consumer đã được xác nhận.

**Kết quả mong muốn:** business code chỉ dùng `CanonicalProgress`; mọi write mới là V3; dữ liệu lịch sử đã chuyển hoặc có lý do có thể audit để giữ lại. Không làm mất cập nhật khi migrator cạnh tranh với API.

## 22. Những ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận/lỗi | Hệ quả | Cách tiếp cận đúng |
|---|---|---|
| “Đọc rộng” nghĩa là parse mọi object | Dữ liệu sai cấu trúc vẫn lọt qua | Dispatch chỉ version hỗ trợ, validate theo schema |
| Thiếu revision V1 thì gán 0 | Bịa thông tin, nhầm với revision thật | Nullable/unknown có ý nghĩa rõ |
| Timestamp migration thay cho thời gian cập nhật nghiệp vụ | Sai audit và dữ liệu dẫn xuất | Metadata migration riêng |
| Đổi tên field nhưng không kiểm ngữ nghĩa | Map nhầm đơn vị/ý nghĩa | Bảng mapping được domain owner review |
| Source revision = schema version | Nhầm data lifecycle với encoding | Giữ trường/loại version độc lập |
| V1 → V2 bắt buộc dù V2 thiếu nullable | Buộc tạo dữ liệu giả | Direct-to-canonical hoặc intermediate giữ unknown |
| Thử decoder từ mới đến cũ đến khi thành công | Payload lỗi có thể bị nhận nhầm | Dispatch theo version tường minh |
| Bỏ unknown fields không có contract | Mất extension của bên khác | Ownership và preservation policy |
| Luôn rewrite khi GET | Tác dụng phụ ẩn, tranh chấp, I/O | Tách read normalization và migration |
| Tăng row revision rồi ghi payload đọc từ lúc trước | Lost update | CAS + đọc/tính lại khi conflict |
| Khi timeout coi commit chưa xảy ra | Replay ghi hoặc gửi sự kiện trùng | Idempotency + kiểm trạng thái bền vững |
| Quét offset trên bảng liên tục đổi | Có thể bỏ sót/trùng | Keyset + snapshot/reconciliation phù hợp |
| Checkpoint sau khi bỏ qua row lỗi | “Hoàn tất” giả, mất record | Quarantine/retry durable và reconciliation |
| Xóa decoder cũ khi bảng chính hết V1 | Restore/backup/event cũ thất bại | Xét retention và replay |
| Đổi type `long` sang JSON number | Mất số nguyên lớn ở JavaScript | Decimal string với schema version |
| Đồng nhất nullable với missing | Thay đổi semantics | Định nghĩa rõ từng trạng thái |
| Ghi SQL bằng cách nối raw JSON | SQL injection, lỗi escaping | Prepared statements |
| Dùng một canonical model cho mọi consumer bằng mọi giá | Bỏ sót nhu cầu audit/field riêng | Domain canonical + versioned wire/extension có kiểm soát |
| Không kiểm số legacy còn lại | Job chạy xong nhưng chưa migrate hết | Reconcile theo schemaVersion |
| Chỉ đo CPU decoder | Bỏ qua WAL, lock, GC và replica | Đo end-to-end và I/O |
| Rollback chỉ bằng deploy build cũ | Build cũ không đọc được dữ liệu mới | Compatibility/backup/restore plan |

## 23. Quy trình thiết kế “read-many, write-canonical”

**Bước 1 — Lập danh mục version.** Liệt kê tất cả schema hiện diện trong DB, file, backup, queue và API; xác định chủ sở hữu từng contract.

**Bước 2 — Chọn canonical semantic model.** Định nghĩa kiểu dữ liệu mà business code cần, invariant, ID và các trạng thái “chưa biết”.

**Bước 3 — Viết bảng mapping từng field.** Đánh dấu rename thuần túy, đổi đơn vị, widen/narrow, missing/null, computed fields và dữ liệu không thể phục hồi.

**Bước 4 — Viết reader có version.** Mỗi reader nhận dữ liệu chưa tin cậy, kiểm version/field/type/range, rồi tạo canonical mới hoặc trả lỗi có cấu trúc.

**Bước 5 — Viết một writer chuẩn.** Nhận canonical đã kiểm, tạo đúng schema version mới; không giữ dữ liệu nguồn dưới dạng union trong logic nghiệp vụ.

**Bước 6 — Giữ ranh giới sở hữu.** Không tự ghi vào storage khi parse; phân biệt sourceRevision và rowRevision; giữ raw/provenance khi cần.

**Bước 7 — Thiết kế persistence an toàn.** CAS, transaction, idempotency, checkpoint, quarantine, retries và policy cho event/backup.

**Bước 8 — Chạy kiểm thử tính đúng.** Golden fixtures, round-trip semantics, negative cases, writer V3-only, concurrency và cross-version compatibility.

**Bước 9 — Triển khai theo thứ tự.** Reader trước, writer sau, backfill có kiểm soát, reconcile và chỉ cuối cùng mới contract old readers.

**Bước 10 — Đo và giám sát.** Đếm legacy rows, errors, conflicts, latency, memory và throughput; giữ rollback/restore runbook.

## 24. Bài tập thực hành

### Bài tập A — Thiết kế bảng mapping

Một nền tảng trước đây lưu:

~~~json
{
  "schemaVersion": 1,
  "course_id": "C",
  "learner_id": "L",
  "done_count": 2,
  "total_count": 5
}
~~~

Phiên bản mới cần `courseId`, `learnerId`, `completedLessons`, `totalLessons`, `sourceRevision` và `updatedAt`. Hãy viết bảng mapping cho từng field và phân biệt điều gì biết, điều gì không thể suy ra.

**Tiêu chí đạt:** revision/timestamp từ V1 là unknown/null, không tạo 0 hoặc giờ hiện tại; count đã được kiểm miền/quan hệ.

### Bài tập B — Decoder đúng phiên bản

Mở rộng `readAnyJson` ở mục 8 bằng một V4 có thêm `completionPolicy: "strict" | "partial"`. Cập nhật schema và test; tất cả V1–V3 vẫn phải parse được theo hợp đồng đã định. Đặt một payload V4 sai kiểu policy và một payload V3 có field V4.

**Tiêu chí đạt:** decoder V4 chỉ chấp nhận biến thể được phép; V3 với field lạ bị từ chối theo strict policy; không dùng try-catch fallback sang version cũ.

### Bài tập C — Số nguyên lớn và giá trị null

Thử V2 với `sourceRevision` vượt `Number.MAX_SAFE_INTEGER`, và V3 với `sourceRevision="9007199254740993"`. Sau đó đọc V1 và ghi V3.

**Tiêu chí đạt:** V2 sai bị từ chối; V3 giữ nguyên chuỗi; V1 ghi V3 với revision=null thay vì bịa revision.

### Bài tập D — Upcaster chain hay direct adapter?

Một schema V1 không lưu `currency`; V2 thêm `currency` bắt buộc là `"USD"` hoặc `"VND"`; V3 cho phép currency unknown. Nếu upcast V1→V2→V3, nó có thể phải bịa currency.

**Yêu cầu:** đề xuất một đường chuyển không làm mất sự thật lịch sử, viết kết quả canonical mong đợi và giải thích khi nào có thể làm giàu từ nguồn khác.

**Tiêu chí đạt:** không tự gán `"VND"` nếu không có chứng cứ; direct-to-canonical hoặc intermediate hỗ trợ unknown.

### Bài tập E — Race giữa API và backfill

Cho thứ tự:

~~~text
Migrator đọc rowRevision=41 (count=3, V1)
API đọc rowRevision=41
API cập nhật count=4, ghi rowRevision=42, V3
Migrator thử ghi V3 count=3 với expectedRevision=41
~~~

Thiết kế câu UPDATE có CAS, cách xử lý khi affected rows bằng 0 và trạng thái cuối của row.

**Tiêu chí đạt:** count=4 không bị ghi đè; migrator skip/re-read; không tự ép cập nhật count=3.

### Bài tập F — Backfill có crash và quarantine

Một batch 100 row có 95 valid, 3 conflict và 2 payload lỗi. Sau khi 95 row đã commit, job crash trước khi ghi checkpoint.

Thiết kế cách resume, checkpoint hoặc retry record, quarantine, reconciliation và idempotency. Mô tả tác động khi mất ACK sau commit.

**Tiêu chí đạt:** không mất hai payload lỗi, không nhân đôi side effects; không xem cursor đến cuối là thành công tuyệt đối.

### Bài tập G — Ma trận rollout nhiều service

Có API A, báo cáo B, queue consumer C và job restore D. A đang ghi V2; B/C chỉ đọc V1/V2; D có thể hồi phục backup V1. Đề xuất thứ tự nâng cấp reader, chuyển writer V3, backfill và điều kiện bỏ decoder V1.

**Tiêu chí đạt:** không có giai đoạn consumer chưa biết V3 phải nhận V3; xét cả backup và replay.

### Bài tập H — Benchmark adapter

Sinh một triệu payload gồm 60% V1, 30% V2, 10% V3. Đo hai phương án: adapter trực tiếp về canonical và chuỗi upcaster có materialization. Ghi throughput, allocated bytes, peak memory, lỗi decode; sau đó đo job có CAS/write trên database thử nghiệm.

**Tiêu chí đạt:** cùng hợp đồng và dữ liệu đầu vào; kết quả canonical tương đương; không tuyên bố speedup nếu chưa có số đo; giải thích khác biệt microbenchmark/end-to-end.

### Bài tập I — Trường mới không thể suy từ dữ liệu cũ

Một schema mới thay `completedLessons` (count) bằng `completedLessonIds` (set ID). Với V1 chỉ có `done_count=3`, hãy thiết kế một representation giữ thông tin thiếu, và chính sách khi API yêu cầu xuất danh sách ID cụ thể.

**Tiêu chí đạt:** không tạo ID giả; phân biệt view summary và domain fact đầy đủ; có hướng enrichment hoặc từ chối có giải thích.

## 25. Checklist tự đánh giá

- [ ] Phân biệt schemaVersion, entity revision, event sequence và business rule version.
- [ ] Mô tả được ý tưởng **đọc nhiều phiên bản, ghi một biểu diễn chuẩn**.
- [ ] Không để business logic phụ thuộc toàn bộ union V1/V2/V3.
- [ ] Có bảng mapping trường với ngữ nghĩa, miền giá trị và thông tin thiếu.
- [ ] Không điền default không có chứng cứ vào dữ liệu lịch sử.
- [ ] Phân biệt missing, null và giá trị 0 theo hợp đồng.
- [ ] Đặt discriminator version rõ thay vì thử decoder theo may rủi.
- [ ] Validation diễn ra theo từng version trước khi tạo canonical.
- [ ] Không giả định TypeScript type assertion là runtime validation.
- [ ] Biết bảo vệ số nguyên lớn của JavaScript bằng decimal string/BigInt.
- [ ] Không thay đổi ID bằng trim/lowercase/normalization tùy tiện.
- [ ] Biết khi nào upcaster chain có thể mất thông tin.
- [ ] Writer chỉ ghi schema mới, không tái tạo phiên bản nguồn.
- [ ] Phân biệt read normalization, business write và backfill.
- [ ] Không âm thầm rewrite DB trong mọi GET.
- [ ] Phân biệt rowRevision của persistence và sourceRevision trong payload.
- [ ] Có CAS/transaction để tránh lost update khi migrate song song.
- [ ] Có idempotency và phương án retry sau timeout/commit mơ hồ.
- [ ] Dùng bounded batches, checkpoint, quarantine và reconciliation.
- [ ] Hiểu rollback code khác rollback format dữ liệu.
- [ ] Reader mới được deploy trước khi writer mới phát V3.
- [ ] Xét backup, export, event replay trước khi loại reader di sản.
- [ ] Giữ raw/provenance khi có chữ ký, audit hoặc field không thuộc quyền sở hữu.
- [ ] Có golden fixtures, round-trip, negative cases và concurrency tests.
- [ ] Có metrics legacy count, conflict, quarantine, latency và peak memory.
- [ ] Đo cả decoder riêng và job end-to-end trước khi tối ưu allocation/layout.

## Kết luận

**Đọc nhiều phiên bản và ghi về biểu diễn chuẩn** là một chiến lược hội tụ lược đồ: dữ liệu V1/V2/V3 được nhận qua những bộ đọc có kiểm tra riêng, chuyển thành **một hợp đồng canonical** dùng chung cho xử lý, và mọi dữ liệu mới được xuất qua **một writer theo schema hiện hành**. Điều quan trọng nhất là bảo toàn **ý nghĩa**, không chỉ đổi tên trường hay dựng object hợp lệ về kiểu.

Trong DOP, thiết kế này làm ranh giới dữ liệu rõ ràng và giữ logic nghiệp vụ tách khỏi encoding/lưu trữ. Tuy nhiên, di chuyển dữ liệu cũ vẫn cần xử lý thông tin chưa biết, quyền sở hữu, cập nhật cạnh tranh, transaction, checkpoint, tương thích nhiều service, audit và khả năng phục hồi. Hãy viết reader và writer có hợp đồng trước, chứng minh các phép chuyển đổi không làm sai dữ liệu, rồi mới triển khai backfill từng bước và tối ưu hiệu năng trên workload thực tế.
