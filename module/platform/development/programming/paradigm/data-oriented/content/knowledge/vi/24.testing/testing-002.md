# Kiểm thử ràng buộc, dữ liệu thiếu và dữ liệu sai kiểu

## 1. Vì sao kiểm thử dữ liệu là một phần của thiết kế DOP?

**Data Oriented Programming (DOP)** đặt dữ liệu và hợp đồng xử lý dữ liệu ở trung tâm. Thay vì để mỗi đối tượng che giấu một phần trạng thái rồi hy vọng các lời gọi phương thức giữ chúng nhất quán, ta mô tả rõ **dữ liệu hợp lệ trông như thế nào**, cách dữ liệu đi vào hệ thống và các phép biến đổi được phép thực hiện.

Trong một ứng dụng, nhiều lỗi không đến từ công thức tính sai mà đến từ đầu vào **không đúng hợp đồng**:

- Thiếu `learnerId` nhưng chương trình vẫn tạo được một bản ghi.
- Có `completedLessons="5"` (string) thay vì số nguyên 5.
- `totalLessons=0` trong khi danh sách bài hoàn thành chứa ID 1.
- Hai lần xuất hiện cùng lesson ID dù nghiệp vụ yêu cầu một tập duy nhất.
- Client gửi `null` nhưng service âm thầm thay bằng giá trị mặc định.
- Một worker sửa mảng mà worker khác tin rằng đó là snapshot đã được kiểm tra.
- Lược đồ đã đổi nhưng test chỉ dùng dữ liệu mới, khiến hàng triệu bản ghi cũ không thể đọc.

Kiểm thử các trường hợp này là cách kiểm tra **hợp đồng dữ liệu có thực sự được thực thi hay không**, chứ không phải chỉ kiểm xem code có ném exception.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ràng buộc cấu trúc**, **ràng buộc kiểu**, **miền giá trị** và **ràng buộc liên trường**.
2. Thiết kế test cho **thiếu field**, `null`, `undefined`, giá trị rỗng, giá trị 0 và field lạ.
3. Viết decoder bắt đầu từ `unknown`, không dựa vào ép kiểu TypeScript tại compile time.
4. Test một bộ dữ liệu có tập ID duy nhất, số nguyên an toàn và snapshot không bị sửa qua alias.
5. Dùng bảng ca kiểm thử, giá trị biên, partition, property và metamorphic testing.
6. Kiểm thử kết quả, mã lỗi và **không phát sinh tác dụng phụ** khi dữ liệu không hợp lệ.
7. Phân biệt validation tại boundary, transition nghiệp vụ, lưu trữ và đồng thời.
8. Tổ chức regression suite và đo chi phí validation mà không đánh đổi tính đúng.

Các ví dụ chính viết bằng **TypeScript** (chạy trên JavaScript runtime hiện đại). Phần sau có ví dụ **Java 17 record** và đối chiếu ràng buộc database. Đây là bài về **kiểm thử**, không phải khẩu hiệu “càng nhiều kiểm tra runtime càng tốt”: cần chọn đúng ranh giới, đúng hợp đồng và đúng chứng cứ.

## 2. Mô hình dữ liệu để làm ví dụ xuyên suốt

Giả sử hệ thống lưu tiến độ của một học viên trong một khóa học. Một bản ghi nhận từ API v1 có hình dạng:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "totalLessons": 8,
  "completedLessonIds": [1, 3, 5],
  "status": "active",
  "sourceVersion": 4,
  "displayLabel": "Tiến độ học tập"
}
~~~

Ở wire v1, `displayLabel` là field **tùy chọn**. Các field còn lại **bắt buộc**. Dữ liệu domain chuẩn sau khi decode:

~~~text
Progress
  courseId           : string, ID hợp lệ
  learnerId          : string, ID hợp lệ
  totalLessons       : integer 0..10_000
  completedLessonIds : sorted unique integer IDs, mỗi ID 1..totalLessons
  status             : "active" | "archived"
  sourceVersion      : safe nonnegative integer
  displayLabel       : string | null

Derived:
  completedCount     = completedLessonIds.length
  completionBps      = totalLessons=0 ? 0 :
                       round(10000 * completedCount/totalLessons)
~~~

### 2.1. Quy tắc kiểm tra được công bố

| Field | Ràng buộc hình dạng và kiểu | Ràng buộc miền giá trị |
|---|---|---|
| `schemaVersion` | JSON number, giá trị 1 | Chỉ nhận đúng phiên bản v1 |
| `courseId` | String bắt buộc | 1–128 **byte UTF-8**, không toàn khoảng trắng, UTF-16 hợp lệ |
| `learnerId` | String bắt buộc | Cùng quy tắc với `courseId` |
| `totalLessons` | JSON number, số nguyên an toàn | 0–10.000 |
| `completedLessonIds` | Array bắt buộc | Mỗi phần tử là số nguyên, 1..totalLessons, không trùng |
| `status` | String bắt buộc | Chỉ `"active"` hoặc `"archived"` |
| `sourceVersion` | JSON number, số nguyên an toàn | Không âm |
| `displayLabel` | Có thể thiếu; nếu có là string hoặc `null` | Nếu string: không trắng, tối đa 80 byte UTF-8 |

Thêm quy tắc:

- Field ngoài danh sách trên bị từ chối trong **ví dụ v1 strict schema**. Đây là lựa chọn có chủ đích; một giao thức khác có thể cho phép bỏ qua field lạ để tương thích tiến, nhưng phải có test.
- Mỗi lesson ID có nghĩa trong **đúng khóa học**. Bài học dùng miền ID `1..totalLessons` để minh họa; sản phẩm thật có thể dùng ID định danh bất kỳ và kiểm tra bằng tập ID bài học được cung cấp.
- Danh sách đầu vào có thể chưa được sắp theo thứ tự. Canonical sẽ lưu một **bản sao đã sort tăng** để bảo đảm trình tự ổn định khi so kết quả.
- Không tự lower-case hay trim ID; chỉ **kiểm tra** và giữ nguyên giá trị. Việc đổi danh tính cần hợp đồng riêng.
- `displayLabel` thiếu hoặc bằng `null` trong **request tạo mới v1** có cùng nghĩa “chưa có nhãn”; nhưng trong **PATCH**, thiếu và `null` sẽ có nghĩa khác. Ta sẽ kiểm thử riêng.

### 2.2. Vì sao lưu tập ID thay vì chỉ lưu một số đếm?

Nếu chỉ có `completedCount`, việc retry lệnh “hoàn thành bài 3” có thể tăng count lần nữa. Lưu tập ID duy nhất khiến thêm bài đã có trở thành thao tác idempotent theo ngữ nghĩa:

~~~text
completed = [1, 3]
markComplete(3) -> [1, 3]  (không đổi)
markComplete(4) -> [1, 3, 4]
~~~

Điều này tạo ra những **property test** mạnh hơn một vài ví dụ số học: phần tử duy nhất, số lượng không vượt tổng, thao tác retry cho cùng kết quả.

## 3. Ràng buộc có nhiều lớp, và test phải đúng lớp

| Lớp kiểm tra | Ví dụ | Test nên kiểm điều gì? |
|---|---|---|
| **Cú pháp/transport** | JSON hỏng, body quá lớn | Parser từ chối an toàn, giới hạn trước parse |
| **Schema/structure** | Thiếu `learnerId`, có field lạ | Decoder không trả domain value |
| **Kiểu runtime** | `"8"` thay cho number 8 | Không tự ép kiểu không được cho phép |
| **Miền giá trị** | `totalLessons=-1`, version vượt safe integer | Bắt boundary values |
| **Ràng buộc liên trường** | Completed ID lớn hơn total | Không tạo state vô nghĩa |
| **Ownership/snapshot** | Caller sửa array gốc sau validate | Dữ liệu đã công bố không đổi |
| **Transition nghiệp vụ** | Hoàn thành bài không thuộc course | Action bị từ chối/không làm thay state |
| **Application/security** | Learner thuộc tenant khác | Không cho phép cập nhật dù schema hợp lệ |
| **Persistence/concurrency** | Hai request cùng revision | CAS/transaction không mất cập nhật |

Một dữ liệu có kiểu đúng **không tự có quyền** được lưu, và một record hợp lệ hôm nay có thể không hợp lệ với ngữ cảnh của một course khác. Ví dụ lesson ID 3 là số hợp lệ, nhưng không nhất thiết thuộc mọi khóa học.

Trong DOP, thường nên đặt các kiểm tra bất biến **có thể quyết định hoàn toàn từ dữ liệu đã truyền** vào constructor/factory/decoder hoặc hàm thuần, còn kiểm tra cần DB, identity, clock và transaction ở application/persistence boundary. Nhờ vậy test unit không cần mạng/DB.

## 4. Thiết kế ma trận kiểm thử: không chỉ có happy path

Đối với mỗi field, hãy xây **các lớp tương đương (equivalence classes)**:

1. Một số giá trị hợp lệ tiêu biểu.
2. Một số giá trị hợp lệ ở **biên dưới và biên trên**.
3. Field **thiếu**.
4. Giá trị `null`.
5. **Sai kiểu** (chuỗi, số, boolean, object, array).
6. Giá trị **ngoài miền** hoặc có định dạng không hợp lệ.
7. Giá trị làm hỏng **ràng buộc liên trường**.

Ví dụ cho `totalLessons`:

| Ca | Input | Kỳ vọng |
|---|---|---|
| Min hợp lệ | `0`, completed IDs = `[]` | PASS |
| Hợp lệ thường | `8` | PASS |
| Max hợp lệ | `10_000` | PASS |
| Dưới min | `-1` | REJECT |
| Trên max | `10_001` | REJECT |
| Thập phân | `2.5` | REJECT |
| String | `"8"` | REJECT |
| Null | `null` | REJECT |
| Boolean | `true` | REJECT |
| Thiếu field | Không có `totalLessons` | REJECT |
| Liên trường | `totalLessons=0`, completed IDs = `[1]` | REJECT |

Những ca này tạo kiểm thử có **chứng cứ về biên**. Thử 500 con số ngẫu nhiên trong khoảng giữa mà không thử `-1` hoặc `10_001` có thể bỏ sót lỗi quan trọng.

### 4.1. Error code hay chỉ mong một exception?

Nếu một test chỉ viết “phải ném bất kỳ exception nào”, có thể nó PASS vì `TypeError` do code dereference `undefined`, chứ không phải validator thực sự phát hiện lỗi.

Nên có **mã lỗi ổn định**:

~~~text
INVALID_JSON
JSON_TOO_LARGE
EXPECTED_OBJECT
UNSUPPORTED_SCHEMA_VERSION
UNKNOWN_OR_MISSING_FIELD
INVALID_ID
INVALID_COUNT
INVALID_LESSON_IDS
DUPLICATE_LESSON_ID
ID_OUT_OF_RANGE
INVALID_STATUS
INVALID_SOURCE_VERSION
INVALID_LABEL
~~~

Error message chi tiết có thể thay đổi theo phiên bản; test có thể assert `error.code` và một số thuộc tính vị trí/field công khai. Không dùng dữ liệu nhạy cảm nguyên văn trong error message trả về client.

## 5. Thiếu, null, undefined, rỗng và 0 là những trường hợp khác nhau

Trong JavaScript/TypeScript:

~~~typescript
const a = {};                            // thiếu "displayLabel"
const b = { displayLabel: undefined };   // có own-property, value undefined
const c = { displayLabel: null };        // giá trị null
const d = { displayLabel: "" };          // chuỗi rỗng
const e = { displayLabel: "Nhãn" };      // chuỗi hợp lệ
~~~

Các giá trị trên không mặc nhiên có cùng ngữ nghĩa. Trên wire JSON:

~~~typescript
JSON.stringify({ a: undefined, b: null });
// {"b":null}: thuộc tính undefined bị bỏ khỏi JSON object.
~~~

`JSON.parse` từ một JSON object thông thường không tạo giá trị field là `undefined`. Nhưng một **hàm validate công khai** cũng có thể được gọi trực tiếp bằng object JavaScript, lúc này own-property có giá trị `undefined` hoàn toàn tồn tại.

### 5.1. Một chính sách cụ thể cho create v1

Trong bài học:

- Thiếu `displayLabel` → canonical `displayLabel=null`.
- `displayLabel=null` → canonical `displayLabel=null`.
- `displayLabel=""` hoặc toàn whitespace → **REJECT**.
- `displayLabel="Nhãn"` → giữ nguyên nội dung.
- Có field `displayLabel` nhưng value `undefined` → **REJECT** nếu decoder được gọi trực tiếp bằng object; nó không phải JSON value hợp lệ.
- Thiếu bất kỳ field **bắt buộc** nào → **REJECT**, không cấp default 0 hoặc chuỗi rỗng.

Đây là chính sách cho **lệnh tạo mới**. Không áp dụng nguyên xi cho request cập nhật.

### 5.2. PATCH: thiếu không phải yêu cầu xóa

Cho trạng thái hiện tại có `displayLabel="Tiến độ"`:

~~~json
{"expectedVersion": 4}
~~~

Không có `displayLabel` nghĩa là **giữ nguyên nhãn**.

~~~json
{"expectedVersion": 4, "displayLabel": null}
~~~

`null` nghĩa là **xóa nhãn**.

~~~json
{"expectedVersion": 4, "displayLabel": "Học kỳ 2"}
~~~

String hợp lệ nghĩa là **thay nhãn**.

Vì vậy, trong PATCH không được dùng:

~~~typescript
// SAI: gộp thiếu, null, "", false, 0 thành cùng một nhánh.
const next = raw.displayLabel || current.displayLabel;
~~~

Và cũng không được dùng phép `??` nếu `null` mang nghĩa **xóa**:

~~~typescript
// SAI theo hợp đồng PATCH: null sẽ bị xem như không thay đổi.
const next = raw.displayLabel ?? current.displayLabel;
~~~

Phải kiểm **sự hiện diện của own property**:

~~~typescript
const present = Object.prototype.hasOwnProperty.call(
  raw, "displayLabel"
);
~~~

Sau khi biết trường có mặt, mới phân biệt `null` và string hợp lệ. Đây là lỗi rất hay gặp trong API cập nhật từng phần.

## 6. Dữ liệu sai kiểu: TypeScript interface không thay runtime validation

Một câu lệnh ép kiểu:

~~~typescript
type CountRequest = { totalLessons: number };
const raw = JSON.parse('{"totalLessons":"8"}') as CountRequest;
~~~

**Không chuyển** chuỗi `"8"` thành number 8. `as CountRequest` chỉ hướng dẫn type checker tin người viết code; JSON runtime vẫn mang string. Ví dụ `raw.totalLessons + 1` có thể cho kết quả `"81"` thay vì 9.

Tương tự, các phép ép kiểu ngầm định:

~~~typescript
Number("");       // 0
Number(null);     // 0
Number(true);     // 1
Number("8");      // 8
~~~

không nhất thiết được phép theo hợp đồng API. Nếu schema yêu cầu **JSON number**, các giá trị string/null/boolean phải bị từ chối, không tự chuyển đổi.

### 6.1. Số nguyên không chỉ là `typeof x === "number"`

~~~typescript
typeof NaN;       // "number"
typeof Infinity;  // "number"
typeof 3.14;      // "number"
~~~

Với counter:

- Kiểm `typeof value === "number"`.
- Kiểm `Number.isSafeInteger(value)`.
- Kiểm min/max rõ.
- Chọn chính sách cho `-0`. Ví dụ này **từ chối -0** ở object input trực tiếp để có một biểu diễn chuẩn cho 0.

Trên JSON, `NaN` và `Infinity` không phải number literal hợp lệ, nhưng một object JavaScript có thể chứa chúng. `JSON.stringify` lại chuyển chúng thành `null` trong nhiều cấu trúc, nên không được tin rằng JSON serialize rồi parse sẽ “sửa” số không hợp lệ.

### 6.2. Number và Boolean không hoán đổi

~~~json
{"totalLessons":true}
~~~

Phải **REJECT**, kể cả JavaScript có thể chuyển `true` thành 1. Nếu domain dùng cờ, khai báo riêng `boolean`; không chấp nhận `"true"`, `1` và `true` là một nếu wire schema chưa nói rõ.

### 6.3. String dài: đo byte hay độ dài ký tự?

`"Đ"`, emoji và nhiều ký tự Unicode có số byte UTF-8 khác `String.length()` của Java hoặc `string.length` của JavaScript (đếm UTF-16 code units). Nếu giới hạn payload theo **byte**, test cần chuỗi có ký tự nhiều byte.

Đặc biệt, JavaScript string có thể chứa **surrogate đơn lẻ** (UTF-16 không hợp lệ). `TextEncoder` có thể thay ký tự lỗi khi encode; nếu ID không được phép thay âm thầm, cần kiểm tính well-formed trước khi mã hóa.

## 7. Ràng buộc giữa các trường và tính duy nhất trong tập

Các field hợp lệ riêng lẻ không bảo đảm toàn bộ bản ghi hợp lệ:

~~~json
{
  "totalLessons": 3,
  "completedLessonIds": [1, 2, 4]
}
~~~

Mỗi phần tử đều là số nguyên dương, nhưng ID 4 nằm **ngoài khóa học có ba bài**.

~~~json
{
  "totalLessons": 3,
  "completedLessonIds": [1, 2, 2]
}
~~~

Mỗi ID đều trong miền, nhưng bài 2 xuất hiện hai lần. Tập `[1,2,2]` không thỏa tính duy nhất.

### 7.1. Test ràng buộc tập hợp

| Input | Kết quả | Lý do |
|---|---|---|
| `total=0, ids=[]` | PASS | Khóa học rỗng |
| `total=3, ids=[3,1,2]` | PASS, canonical sort `[1,2,3]` | Thứ tự input không phải ý nghĩa tập |
| `total=3, ids=[1,2,2]` | REJECT | Trùng |
| `total=3, ids=[0]` | REJECT | ID ngoài miền |
| `total=3, ids=[4]` | REJECT | ID ngoài miền |
| `total=3, ids=[1.2]` | REJECT | Không nguyên |
| `total=3, ids=["1"]` | REJECT | Sai kiểu |
| `total=3, ids=[null]` | REJECT | Sai kiểu |
| `total=3, ids=[]` | PASS | Chưa có bài hoàn thành |
| `total=3, ids=[1,2,3,4]` | REJECT | Số phần tử vượt tổng |

Quy tắc “mỗi ID duy nhất” và “ID thuộc course” là ràng buộc nghiệp vụ. Không được lặng lẽ dùng `new Set(ids)` rồi bỏ trùng nếu hợp đồng yêu cầu **phát hiện và báo lỗi** producer gửi dữ liệu sai.

### 7.2. Kiểm tra canonical snapshot

Sau khi validate, caller không nên sửa được danh sách bên trong:

~~~text
caller mutable ids = [1,3]
   -> validate + copy + sort + freeze
   -> canonical ids = [1,3]
caller push(5)
   -> canonical ids vẫn [1,3]
~~~

Một test chỉ so output lúc tạo sẽ bỏ sót lỗi **alias mutable**. Test cần sửa input sau khi decode (nếu decoder nhận object trực tiếp) và xác nhận snapshot vẫn giữ nguyên. Không cần clone mọi thứ vô hạn: ta copy đúng collection mutable cần cô lập, và các phần tử số nguyên là primitive bất biến.

## 8. Phân vùng test theo tổ hợp giá trị, không thử mọi tích Descartes

Giả sử có 8 field, mỗi field có 10 lớp dữ liệu: kiểm mọi kết hợp sẽ là `10^8` trường hợp — thường không khả thi và không cần thiết.

Một kế hoạch hợp lý:

1. **Mỗi constraint một test tối thiểu**: thay đúng một field trên một bản ghi chuẩn hợp lệ.
2. **Boundary value analysis**: min−1, min, min+1, max−1, max, max+1.
3. **Pairwise** hoặc tổ hợp quan trọng: ví dụ `total=0` với `ids=[]` và `ids=[1]`.
4. **Cross-field invariants**: các quan hệ liên trường không thể bắt từ test field đơn.
5. **Property tests**: các bất biến giữ đúng với nhiều input được sinh.
6. **Fuzzing malformed inputs**: đánh vào parser/decoder và các corner cases khó dự đoán.
7. **Regression tests** từ lỗi thật: mỗi lỗi production có fixture tái hiện được.

Không dùng property tests như cái cớ bỏ ví dụ nhỏ dễ đọc. **Một test biên có tên rõ** thường giải thích hợp đồng tốt hơn hàng nghìn giá trị ngẫu nhiên mà khi fail không biết vì sao.

## 9. Ví dụ TypeScript: decoder kiểm tra dữ liệu trước khi tạo domain record

Ta xây một decoder có thể được gọi theo hai cách:

- `decodeProgressObject(value: unknown)`: dùng với object vừa parse hoặc object JavaScript do caller chuyển vào.
- `decodeProgressJson(text: string)`: nhận JSON text, kiểm kích thước và cú pháp rồi gọi decoder trên.

Đường đi dự kiến:

~~~text
untrusted JSON / unknown object
        |
        v
    schema checks
        |
        v
  type and range checks
        |
        v
cross-field + uniqueness checks
        |
        v
copy / sort / freeze
        |
        v
    Progress canonical
~~~

### 9.1. Domain type và lỗi có mã ổn định

Những đoạn TypeScript trong mục 9–12 có thể ghép **theo thứ tự** thành một tệp `progressValidationDemo.ts`; chúng dùng cùng các tên hàm/type:

~~~typescript
type ProgressStatus = "active" | "archived";

type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  totalLessons: number;
  completedLessonIds: readonly number[];
  status: ProgressStatus;
  sourceVersion: number;
  displayLabel: string | null;
}>;

class DataContractError extends Error {
  constructor(
    public readonly code: string,
    public readonly field?: string
  ) {
    super(field === undefined ? code : code + ":" + field);
    this.name = "DataContractError";
  }
}

const MAX_JSON_BYTES = 16 * 1024;
const MAX_ID_BYTES = 128;
const MAX_LABEL_BYTES = 80;
const MAX_LESSONS = 10_000;
const encoder = new TextEncoder();

const REQUIRED_FIELDS = [
  "schemaVersion", "courseId", "learnerId",
  "totalLessons", "completedLessonIds",
  "status", "sourceVersion"
] as const;

const ALLOWED_FIELDS = [
  ...REQUIRED_FIELDS, "displayLabel"
] as const;
~~~

Type `Progress` khai báo danh sách ID là `readonly number[]` để code TypeScript bên ngoài không thể gọi `push` qua biến đã được type-check. Nhưng `readonly` **không tự bảo vệ runtime**. Ta sẽ copy rồi `Object.freeze` cả mảng và object canonical.

### 9.2. Những helper không tự ép kiểu

~~~typescript
function isPlainRecord(
  value: unknown
): value is Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null ||
      Array.isArray(value)) {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function hasOwn(object: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(object, key);
}

function isWellFormedUtf16(value: string): boolean {
  for (let i = 0; i < value.length; i++) {
    const unit = value.charCodeAt(i);
    if (unit >= 0xd800 && unit <= 0xdbff) {
      if (i + 1 >= value.length) return false;
      const next = value.charCodeAt(++i);
      if (next < 0xdc00 || next > 0xdfff) return false;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function requireText(
  value: unknown, field: string, maxBytes: number
): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      !isWellFormedUtf16(value) ||
      encoder.encode(value).byteLength > maxBytes) {
    throw new DataContractError(
      field === "displayLabel" ? "INVALID_LABEL" : "INVALID_ID",
      field
    );
  }
  // Validation khác normalization: không tự trim/lowercase ID.
  return value;
}

function requireInteger(
  value: unknown, field: string, max: number
): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      Object.is(value, -0) ||
      value < 0 || value > max) {
    throw new DataContractError(
      field === "sourceVersion"
        ? "INVALID_SOURCE_VERSION"
        : "INVALID_COUNT",
      field
    );
  }
  return value;
}

function requireStatus(value: unknown): ProgressStatus {
  if (value !== "active" && value !== "archived") {
    throw new DataContractError("INVALID_STATUS", "status");
  }
  return value;
}

function requireLabel(value: unknown): string | null {
  if (value === null) return null;
  return requireText(value, "displayLabel", MAX_LABEL_BYTES);
}

function requireExactFields(
  raw: Record<string, unknown>
): void {
  for (const key of REQUIRED_FIELDS) {
    if (!hasOwn(raw, key)) {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
  for (const key of Object.keys(raw)) {
    if (!(ALLOWED_FIELDS as readonly string[]).includes(key)) {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
}
~~~

Giải thích một vài lựa chọn có ý nghĩa với test:

- `isPlainRecord` không chấp nhận `null`, array, class instance hoặc `Date` làm input. Nếu ứng dụng cần hỗ trợ object từ framework, phải định nghĩa rõ converter thay vì nới validator tùy tiện.
- `hasOwn` phân biệt một field **tự có trong payload** với field đến từ prototype.
- `requireInteger` kiểm **safe integer**, min/max và từ chối riêng `-0` để tránh hai biểu diễn cho cùng con số 0 khi gọi bằng object trực tiếp.
- `requireText` kiểm số **byte UTF-8** và surrogate không hợp lệ. `trim()` chỉ dùng để phát hiện chuỗi trắng; kết quả được trả **không bị trim**, tránh thay đổi danh tính.
- `requireExactFields` chấp nhận field tùy chọn `displayLabel`, nhưng không chấp nhận field lạ. Không dùng vòng lặp lấy mọi field thẳng vào canonical.

### 9.3. Kiểm tập ID rồi tạo một snapshot bất biến

~~~typescript
function requireCompletedIds(
  value: unknown, totalLessons: number
): readonly number[] {
  if (!Array.isArray(value) ||
      value.length > totalLessons) {
    throw new DataContractError(
      "INVALID_LESSON_IDS", "completedLessonIds"
    );
  }

  const seen = new Set<number>();
  const copy: number[] = [];
  for (const rawId of value) {
    if (typeof rawId !== "number" ||
        !Number.isSafeInteger(rawId) ||
        Object.is(rawId, -0) ||
        rawId < 1 || rawId > totalLessons) {
      throw new DataContractError(
        "ID_OUT_OF_RANGE", "completedLessonIds"
      );
    }
    if (seen.has(rawId)) {
      throw new DataContractError(
        "DUPLICATE_LESSON_ID", "completedLessonIds"
      );
    }
    seen.add(rawId);
    copy.push(rawId);
  }

  copy.sort((a, b) => a - b);
  return Object.freeze(copy);
}

function decodeProgressObject(value: unknown): Progress {
  if (!isPlainRecord(value)) {
    throw new DataContractError("EXPECTED_OBJECT");
  }
  const raw = value;

  if (raw.schemaVersion !== 1) {
    throw new DataContractError(
      "UNSUPPORTED_SCHEMA_VERSION", "schemaVersion"
    );
  }
  requireExactFields(raw);

  const courseId = requireText(
    raw.courseId, "courseId", MAX_ID_BYTES
  );
  const learnerId = requireText(
    raw.learnerId, "learnerId", MAX_ID_BYTES
  );
  const totalLessons = requireInteger(
    raw.totalLessons, "totalLessons", MAX_LESSONS
  );
  const completedLessonIds = requireCompletedIds(
    raw.completedLessonIds, totalLessons
  );
  const status = requireStatus(raw.status);
  const sourceVersion = requireInteger(
    raw.sourceVersion,
    "sourceVersion",
    Number.MAX_SAFE_INTEGER
  );

  // Field tùy chọn: thiếu khác với own property = undefined.
  const displayLabel = hasOwn(raw, "displayLabel")
    ? requireLabel(raw.displayLabel)
    : null;

  return Object.freeze({
    courseId, learnerId, totalLessons,
    completedLessonIds, status, sourceVersion,
    displayLabel
  });
}

function decodeProgressJson(text: string): Progress {
  if (encoder.encode(text).byteLength > MAX_JSON_BYTES) {
    throw new DataContractError("JSON_TOO_LARGE");
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(text) as unknown;
  } catch {
    throw new DataContractError("INVALID_JSON");
  }
  return decodeProgressObject(parsed);
}
~~~

Các điểm cần ghi nhớ:

1. Hai field ID phải hợp lệ trước khi tạo `Progress`.
2. Kiểm `totalLessons` trước khi xác minh ID bài hoàn thành, vì miền ID phụ thuộc tổng số bài.
3. Nếu array quá dài hoặc có ID ngoài miền, decoder **từ chối** thay vì tự cắt, clamp hoặc xóa phần tử.
4. Sắp xếp **bản sao** của array, không sửa array input. Object canonical được freeze sau khi dựng hoàn chỉnh.
5. `decodeProgressJson` kiểm kích thước của **chuỗi đã ở RAM**. Server vẫn cần giới hạn HTTP/file body **trước khi nạp vào RAM**.
6. Một `JSON.parse` thông thường không thể báo duplicate JSON object keys đã bị ghi đè trong quá trình parse. Nếu protocol yêu cầu cấm duplicate keys, dùng parser có thể kiểm ở cấp token.
7. Hai bản ghi có cùng tập ID nhưng thứ tự JSON khác nhau sẽ cho cùng danh sách canonical đã sort, giúp test so theo ngữ nghĩa thay vì theo thứ tự nhập.

### 9.4. Giới hạn của decoder này

Nó là ví dụ cho **schema v1 cụ thể**, không phải validator tổng quát cho mọi object. Nó chưa kiểm các điều cần DB như quyền truy cập tenant hoặc bài học thật sự tồn tại. Nó cũng không kiểm giới hạn độ sâu nested JSON trước khi parse; vì payload chủ yếu gồm scalar và array ngắn, giới hạn byte và kiểm schema giúp nhưng **không thay thế** resource limits tại tầng parser/transport.

Nếu cần chấp nhận các record JavaScript tạo bằng getter có side effect, proxy hoặc prototype tùy ý, decoder phải có chính sách riêng; ví dụ hiện tại chỉ hướng tới dữ liệu JSON plain object không có tính toán ẩn khi đọc field.

## 10. Bảng kiểm thử có thể chạy không cần test framework

Để người học dễ đối chiếu, ta viết một số helper nhỏ. Khi đưa vào dự án thật, có thể thay bằng Vitest/Jest/node:test, nhưng ý nghĩa test cần giữ nguyên.

~~~typescript
function expectValid(
  input: unknown, check?: (p: Progress) => void
): void {
  const p = decodeProgressObject(input);
  if (check) check(p);
}

function expectInvalid(
  input: unknown, expectedCode: string
): void {
  try {
    decodeProgressObject(input);
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== expectedCode) {
      throw error;
    }
  }
}

function check(condition: boolean, message: string): void {
  if (!condition) throw new Error("ASSERT_FAILED:" + message);
}

const validInput = {
  schemaVersion: 1,
  courseId: "course-42",
  learnerId: "learner-7",
  totalLessons: 8,
  completedLessonIds: [1, 3, 5],
  status: "active",
  sourceVersion: 4,
  displayLabel: "Tiến độ học tập"
};

expectValid(validInput, p => {
  check(p.completedLessonIds.join(",") === "1,3,5", "IDs");
  check(p.displayLabel === "Tiến độ học tập", "label");
});

const invalidCases: Array<{
  name: string;
  input: unknown;
  code: string;
}> = [
  {
    name: "missing required learnerId",
    input: (() => {
      const { learnerId: unused, ...rest } = validInput;
      return rest;
    })(),
    code: "UNKNOWN_OR_MISSING_FIELD"
  },
  {
    name: "null total",
    input: { ...validInput, totalLessons: null },
    code: "INVALID_COUNT"
  },
  {
    name: "numeric string",
    input: { ...validInput, totalLessons: "8" },
    code: "INVALID_COUNT"
  },
  {
    name: "boolean is not a count",
    input: { ...validInput, totalLessons: true },
    code: "INVALID_COUNT"
  },
  {
    name: "fractional total",
    input: { ...validInput, totalLessons: 2.5 },
    code: "INVALID_COUNT"
  },
  {
    name: "over maximum",
    input: { ...validInput, totalLessons: 10_001 },
    code: "INVALID_COUNT"
  },
  {
    name: "duplicate completed ID",
    input: { ...validInput, completedLessonIds: [1, 1, 3] },
    code: "DUPLICATE_LESSON_ID"
  },
  {
    name: "out-of-range ID",
    input: { ...validInput, completedLessonIds: [1, 9] },
    code: "ID_OUT_OF_RANGE"
  },
  {
    name: "ID item has wrong type",
    input: { ...validInput, completedLessonIds: ["1"] },
    code: "ID_OUT_OF_RANGE"
  },
  {
    name: "unknown field",
    input: { ...validInput, role: "admin" },
    code: "UNKNOWN_OR_MISSING_FIELD"
  },
  {
    name: "optional field is undefined",
    input: { ...validInput, displayLabel: undefined },
    code: "INVALID_LABEL"
  },
  {
    name: "blank learnerId",
    input: { ...validInput, learnerId: "  " },
    code: "INVALID_ID"
  },
  {
    name: "invalid source version",
    input: {
      ...validInput,
      sourceVersion: Number.MAX_SAFE_INTEGER + 2
    },
    code: "INVALID_SOURCE_VERSION"
  },
  {
    name: "unknown status",
    input: { ...validInput, status: "paused" },
    code: "INVALID_STATUS"
  }
];

for (const c of invalidCases) {
  expectInvalid(c.input, c.code);
}

expectValid({
  ...validInput,
  totalLessons: 0,
  completedLessonIds: [],
  displayLabel: null
});

expectValid({
  ...validInput,
  totalLessons: MAX_LESSONS,
  completedLessonIds: [10_000, 1, 3]
}, p => {
  check(p.completedLessonIds.join(",") === "1,3,10000",
        "canonical sorting");
});

const before = validInput.completedLessonIds.slice();
const snapshot = decodeProgressObject(validInput);
validInput.completedLessonIds.push(7);
check(snapshot.completedLessonIds.join(",") === "1,3,5",
      "caller mutation leaked into snapshot");
validInput.completedLessonIds.splice(
  0, validInput.completedLessonIds.length, ...before
);

check(Object.isFrozen(snapshot), "record not frozen");
check(Object.isFrozen(snapshot.completedLessonIds),
      "IDs array not frozen");

console.log("PASS: validation, missing, wrong types, aliases");
~~~

### 10.1. Chạy ví dụ

Đặt nội dung mục 9.1–9.3 và 10 vào cùng tệp theo thứ tự, biên dịch với TypeScript có thư viện DOM để dùng `TextEncoder`:

~~~bash
tsc --target ES2022 --lib ES2022,DOM \
  --module commonjs progressValidationDemo.ts
node progressValidationDemo.js
~~~

Kết quả mong đợi:

~~~text
PASS: validation, missing, wrong types, aliases
~~~

Những test trên là **minh họa có thể chạy**, không phải kết quả đã được thực thi trong bài viết. Trong sản phẩm, cần cấu hình test runner/CI phù hợp và bổ sung các ca bên dưới.

### 10.2. Một bộ test tốt cũng phải kiểm đầu vào hợp lệ ở biên

Đừng chỉ có test REJECT. Kiểm:

- `totalLessons=0` cùng danh sách rỗng.
- `totalLessons=10_000` và ID cuối = 10.000.
- `sourceVersion=0` và `Number.MAX_SAFE_INTEGER`.
- `displayLabel` **thiếu** hoặc `null` (đều hợp lệ trong create v1).
- Mảng ID đảo thứ tự nhưng hợp lệ → canonical được sort đúng.
- ID Unicode hợp lệ có byte length đúng ngưỡng, không tự normalize.

Đây là cách ngăn validator **quá nghiêm** khiến nó từ chối cả dữ liệu hợp lệ trong khi test chỉ xác nhận rằng dữ liệu xấu bị loại.

## 11. Kiểm thử PATCH: thay đổi một phần nhưng giữ đúng nghĩa thiếu/null

Một PATCH chỉ thay nhãn cần phân biệt ba trạng thái:

~~~typescript
type LabelChange =
  | Readonly<{ kind: "keep" }>
  | Readonly<{ kind: "set"; value: string | null }>;

type LabelPatch = Readonly<{
  expectedVersion: number;
  change: LabelChange;
}>;

function decodeLabelPatch(value: unknown): LabelPatch {
  if (!isPlainRecord(value)) {
    throw new DataContractError("EXPECTED_OBJECT");
  }
  for (const key of Object.keys(value)) {
    if (key !== "expectedVersion" && key !== "displayLabel") {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
  if (!hasOwn(value, "expectedVersion")) {
    throw new DataContractError(
      "UNKNOWN_OR_MISSING_FIELD", "expectedVersion"
    );
  }
  const expectedVersion = requireInteger(
    value.expectedVersion, "sourceVersion",
    Number.MAX_SAFE_INTEGER
  );
  if (!hasOwn(value, "displayLabel")) {
    return { expectedVersion, change: { kind: "keep" } };
  }
  return {
    expectedVersion,
    change: {
      kind: "set", value: requireLabel(value.displayLabel)
    }
  };
}

function applyLabelPatch(
  current: Progress, patch: LabelPatch
): Progress {
  if (current.sourceVersion !== patch.expectedVersion) {
    throw new DataContractError("VERSION_CONFLICT");
  }
  if (patch.change.kind === "keep" ||
      current.displayLabel === patch.change.value) {
    return current;
  }
  // Không tự tăng sourceVersion: revision được DB writer cập nhật
  // atomically cùng commit. Đây mới là pure transition.
  return Object.freeze({
    ...current, displayLabel: patch.change.value
  });
}

const current = decodeProgressObject(validInput);
const kept = applyLabelPatch(
  current, decodeLabelPatch({ expectedVersion: 4 })
);
check(kept.displayLabel === current.displayLabel, "missing must keep");

const cleared = applyLabelPatch(
  current, decodeLabelPatch({
    expectedVersion: 4, displayLabel: null
  })
);
check(cleared.displayLabel === null, "null must clear");
check(current.displayLabel !== null, "old snapshot changed");

const changed = applyLabelPatch(
  current, decodeLabelPatch({
    expectedVersion: 4, displayLabel: "Học kỳ 2"
  })
);
check(changed.displayLabel === "Học kỳ 2", "set failed");

try {
  applyLabelPatch(
    current, decodeLabelPatch({
      expectedVersion: 3, displayLabel: null
    })
  );
  throw new Error("EXPECTED_CONFLICT");
} catch (e) {
  if (!(e instanceof DataContractError) ||
      e.code !== "VERSION_CONFLICT") throw e;
}
~~~

**Ý nghĩa:** cùng một field có quy tắc presence khác nhau giữa **create** và **PATCH**. Kiểm thử cần xuất phát từ operation contract, không dùng một hàm “default null” cho mọi request.

### 11.1. PATCH rỗng có được phép không?

Ví dụ `decodeLabelPatch({ expectedVersion: 4 })` tạo một patch **no-op**. Đây là lựa chọn cụ thể: hệ thống cho phép lệnh không thay đổi. Một API khác có thể yêu cầu ít nhất một field cần sửa và trả `EMPTY_PATCH`. Cả hai chính sách đều hợp lệ nếu được **công bố và kiểm thử**; không để hành vi tình cờ của ngôn ngữ quyết định.

### 11.2. Pure transition không thay transaction

`applyLabelPatch` so phiên bản của snapshot **trong bộ nhớ**. Hai worker vẫn có thể cùng đọc version 4, cùng tính state mới. Chỉ khi writer thực hiện atomic compare-and-set theo version ở DB, hệ thống mới tránh được **lost update**. Test unit của transition và test concurrency của repository là hai lớp khác nhau.

## 12. Kiểm thử chuyển trạng thái với action có kiểu

Một số hành động phù hợp biểu diễn bằng tagged union thay vì object có nhiều field tùy chọn:

~~~typescript
type ProgressAction =
  | Readonly<{ kind: "markComplete"; lessonId: number }>
  | Readonly<{ kind: "clearCompleted" }>;

function applyAction(
  current: Progress, action: ProgressAction
): Progress {
  if (current.status === "archived") {
    throw new DataContractError("INVALID_TRANSITION");
  }
  if (action.kind === "clearCompleted") {
    if (current.completedLessonIds.length === 0) return current;
    return Object.freeze({
      ...current,
      completedLessonIds: Object.freeze([] as number[])
    });
  }

  const lessonId = action.lessonId;
  if (!Number.isSafeInteger(lessonId) ||
      lessonId < 1 || lessonId > current.totalLessons) {
    throw new DataContractError(
      "ID_OUT_OF_RANGE", "lessonId"
    );
  }
  if (current.completedLessonIds.includes(lessonId)) {
    return current;
  }
  const nextIds = [...current.completedLessonIds, lessonId];
  nextIds.sort((a, b) => a - b);
  return Object.freeze({
    ...current,
    completedLessonIds: Object.freeze(nextIds)
  });
}

const start = decodeProgressObject(validInput);
const once = applyAction(start, {
  kind: "markComplete", lessonId: 7
});
const twice = applyAction(once, {
  kind: "markComplete", lessonId: 7
});
check(twice === once, "same action must be idempotent");
check(start.completedLessonIds.join(",") === "1,3,5",
      "old snapshot mutated");
check(once.completedLessonIds.join(",") === "1,3,5,7",
      "markComplete result");

const clearedOnce = applyAction(once, { kind: "clearCompleted" });
check(clearedOnce.completedLessonIds.length === 0,
      "clearCompleted result");
~~~

Ở đây mutation của `nextIds` là **cục bộ** trước khi publish immutable result; không làm biến đổi `current`. Vì input được xem là domain value đã validate, ta chỉ kiểm invariant mới chịu ảnh hưởng bởi action. Với dữ liệu từ mạng, `ProgressAction` phải được **decode từ unknown** trước khi gọi `applyAction`; một type alias TypeScript không phải ranh giới validation runtime.

Các property nên kiểm thử:

- Nếu action hợp lệ, output vẫn giữ các invariant của `Progress`.
- `markComplete(id)` trên state đã có id không đổi giá trị (idempotent).
- Thêm một ID mới chỉ làm số lượng tăng đúng 1.
- Clear xong có danh sách rỗng, nhưng giữ đúng course/learner/version/status.
- Một action không hợp lệ hoặc state archived phải **không làm biến đổi state cũ**.
- Nếu hai action không giao hoán (ví dụ clear và mark), không được tự reorder chúng chỉ để batch nhanh hơn.

## 13. Property-based testing: kiểm bất biến với nhiều dữ liệu sinh

**Example-based tests** xác nhận những ca cụ thể. **Property-based tests** phát biểu một quy luật cần đúng với *mọi* dữ liệu trong một miền được mô tả, rồi thử nhiều dữ liệu sinh từ miền đó.

Ví dụ với `Progress`:

1. Số ID hoàn thành không bao giờ vượt `totalLessons`.
2. Mọi ID là số nguyên thuộc `1..totalLessons`.
3. Mỗi ID xuất hiện đúng một lần.
4. Danh sách canonical tăng nghiêm ngặt.
5. Encode → decode giữ nguyên **giá trị canonical**, nếu định dạng encode không làm mất dữ liệu.
6. Thêm một ID đã tồn tại không đổi kết quả.
7. Với cùng tập ID nhưng thứ tự input khác, canonical có cùng nội dung.

### 13.1. Sinh dữ liệu hợp lệ, rồi kiểm property

Ví dụ sau dùng một generator xác định theo seed, tránh yêu cầu thư viện bên ngoài. Mục đích là minh họa logic; với dự án lớn, dùng một thư viện property testing có khả năng **shrink** dữ liệu lỗi sẽ hữu ích hơn.

~~~typescript
function seededRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed;
  };
}

function canonicalValueEqual(a: Progress, b: Progress): boolean {
  return a.courseId === b.courseId &&
    a.learnerId === b.learnerId &&
    a.totalLessons === b.totalLessons &&
    a.status === b.status &&
    a.sourceVersion === b.sourceVersion &&
    a.displayLabel === b.displayLabel &&
    a.completedLessonIds.length === b.completedLessonIds.length &&
    a.completedLessonIds.every(
      (id, i) => id === b.completedLessonIds[i]
    );
}

const nextRandom = seededRandom(20261213);
for (let iteration = 0; iteration < 1000; iteration++) {
  const total = nextRandom() % 101;
  const count = nextRandom() % (total + 1);
  const pool = Array.from(
    { length: total }, (_, i) => i + 1
  );

  // Fisher-Yates để lấy các ID không trùng trong thứ tự bất kỳ.
  for (let i = pool.length - 1; i > 0; i--) {
    const j = nextRandom() % (i + 1);
    [pool[i], pool[j]] = [pool[j], pool[i]];
  }

  const raw = {
    schemaVersion: 1,
    courseId: "course-X",
    learnerId: "learner-" + iteration,
    totalLessons: total,
    completedLessonIds: pool.slice(0, count),
    status: "active",
    sourceVersion: iteration
  };
  const canonical = decodeProgressObject(raw);
  check(canonical.completedLessonIds.length === count,
        "count changed");
  check(canonical.completedLessonIds.every(
    (id, i, ids) =>
      id >= 1 && id <= total &&
      (i === 0 || ids[i - 1] < id)
  ), "range, uniqueness or sorting violated");

  // Encode lại v1 rồi decode phải giữ cùng giá trị canonical.
  const roundTrip = decodeProgressJson(JSON.stringify({
    schemaVersion: 1,
    courseId: canonical.courseId,
    learnerId: canonical.learnerId,
    totalLessons: canonical.totalLessons,
    completedLessonIds: [...canonical.completedLessonIds],
    status: canonical.status,
    sourceVersion: canonical.sourceVersion,
    displayLabel: canonical.displayLabel
  }));
  check(canonicalValueEqual(canonical, roundTrip),
        "semantic round trip");
}
~~~

Đoạn này tạo 1.000 bản ghi hợp lệ có miền nhỏ và ID duy nhất. Vì nó luôn sinh **dữ liệu hợp lệ**, nó **không thay thế** bảng các ca lỗi trong mục 10. Một generator hợp lệ chạy rất lâu vẫn không kiểm được lỗi “accept string thay number” nếu không sinh string.

### 13.2. Sinh dữ liệu sai có chủ đích

Một kỹ thuật hữu ích: sinh một bản ghi hợp lệ, rồi **đột biến chính xác một điều kiện**:

~~~text
valid progress
  -> remove learnerId          => MISSING_FIELD
  -> totalLessons = "8"        => WRONG_TYPE
  -> completed IDs thêm 0      => ID_OUT_OF_RANGE
  -> duplicate ID đã có        => DUPLICATE_LESSON_ID
  -> sourceVersion = NaN       => INVALID_SOURCE_VERSION
  -> add unknown field         => UNKNOWN_FIELD
~~~

Khi test thất bại, một framework property testing tốt có thể **shrink** input: rút từ một mảng dài, chuỗi dài hay số lớn về một ca nhỏ nhất còn gây lỗi. Điều này làm triage dễ hơn nhiều so với log một payload ngẫu nhiên 500 KB.

Hãy lưu **seed, phiên bản generator, schema version và payload tối giản** của mỗi lỗi để có thể chạy lại. Không gửi payload chứa thông tin người dùng thật vào hệ thống telemetry công cộng.

### 13.3. Property không nên lặp lại chính implementation

Nếu test `completionBps` tính lại bằng **chính helper** của sản phẩm, cả code và test có thể cùng sai. Dùng một **oracle độc lập**:

- Bảng giá trị biên do người thiết kế nghiệp vụ tính trước.
- Một phép tính đơn giản hơn nhưng tương đương để kiểm ở miền nhỏ.
- Golden fixtures từ phiên bản hệ thống đã được xác minh.
- Một implementation tham chiếu dễ hiểu, dù chậm hơn.

Property test mạnh nhất khi nó kiểm một **điều đúng về domain**, không chỉ sao chép cách code hiện tại viết.

## 14. Metamorphic testing: thay đầu vào theo quy tắc biết trước

Có những phép tính mà ta khó viết kết quả mong đợi cho mọi input lớn, nhưng biết mối quan hệ giữa **hai** input và output của chúng. Đó là **metamorphic testing**.

Với `Progress`, các quan hệ có ích:

### 14.1. Đổi thứ tự mảng không đổi tập

Nếu `completedLessonIds` có cùng thành phần nhưng thứ tự khác, hai canonical result phải tương đương:

~~~text
decode([3, 1, 5]) -> [1, 3, 5]
decode([5, 3, 1]) -> [1, 3, 5]
~~~

Vì schema đã định nghĩa đây là một tập, tính chất này chính xác. Nếu schema thực tế nói array mang ý nghĩa **thứ tự hoàn thành**, việc sort sẽ là **lỗi**, và test này không còn đúng.

### 14.2. Một action lặp lại không đổi state

Với `markComplete(id)`:

\[
\mathrm{apply}(\mathrm{apply}(s, a), a)
=
\mathrm{apply}(s, a)
\]

khi `a` là hành động hoàn thành **cùng ID** và trạng thái/course vẫn cho phép hành động. Đây là tính lũy đẳng theo nghĩa nghiệp vụ, không phải mọi action đều có tính chất này.

### 14.3. Hai khóa độc lập có thể xử lý riêng

Nếu hai nhóm `(courseId,learnerId)` hoàn toàn độc lập, kết quả xử lý từng nhóm rồi ghép phải bằng xử lý toàn bộ theo cùng thứ tự trong mỗi nhóm. Điều này hữu ích khi chuyển từ xử lý tuần tự sang batch/concurrency.

**Không áp dụng** nếu action có constraint liên khóa, global quota hoặc thứ tự sự kiện giữa nhóm. Metamorphic property phải được xác minh dựa trên domain, không từ mong muốn tối ưu SIMD/batch.

### 14.4. Dữ liệu lỗi nên giữ nguyên lỗi sau những thay đổi không liên quan

Ví dụ một bản ghi sai `totalLessons="8"` không thể trở nên hợp lệ chỉ vì đổi `displayLabel` sang một chuỗi khác. Test có thể tạo nhiều biến thể label nhưng mong cùng mã `INVALID_COUNT`, nếu thứ tự validation và thứ tự báo lỗi đã là một phần contract.

Nếu hệ thống chỉ bảo đảm “bất kỳ dữ liệu sai đều bị từ chối” mà **không** cố định thứ tự lỗi, đừng viết test giòn buộc đúng một lỗi đầu tiên khi có hai lỗi độc lập.

## 15. Fuzzing dữ liệu thô, giới hạn tài nguyên và parser

Fuzzing gửi các chuỗi byte/text hoặc object được biến đổi nhằm phát hiện trường hợp mà bộ test viết tay chưa nghĩ tới:

~~~text
text đầu vào:
  ""
  "{"
  "null"
  "[]"
  "{\"totalLessons\":1}"
  string lồng sâu
  array rất dài
  JSON với Unicode escape không hợp lệ về domain
  JSON có key trùng
  số có nhiều chữ số
~~~

### 15.1. Cần phân biệt parse lỗi và schema lỗi

| Dữ liệu | Tầng phát hiện | Kỳ vọng |
|---|---|---|
| `"{"` | JSON syntax | `INVALID_JSON` |
| `"null"` | Root type | `EXPECTED_OBJECT` |
| `"[]"` | Root type | `EXPECTED_OBJECT` |
| `{"schemaVersion": 2, ...}` | Version | `UNSUPPORTED_SCHEMA_VERSION` |
| `{"totalLessons": "8", ...}` | Type validation | `INVALID_COUNT` |
| Array quá nhiều phần tử | Schema/size | Từ chối không cấp phát vô hạn |
| Body HTTP 100 MB | Transport/body limit | Từ chối **trước** parse |

`JSON.parse` không hỗ trợ `NaN`, `Infinity` như literal hợp lệ. Để kiểm chúng, truyền object JavaScript trực tiếp tới `decodeProgressObject` hoặc test các chuỗi JSON không hợp lệ tương ứng.

### 15.2. Duplicate JSON keys cần parser phù hợp

~~~json
{
  "totalLessons": 8,
  "totalLessons": 0
}
~~~

Sau `JSON.parse`, thông tin rằng `totalLessons` xuất hiện hai lần đã bị mất. Nếu giao thức yêu cầu **từ chối key trùng**, phải kiểm ở **cấp token/text** bằng parser hỗ trợ, hoặc có tầng kiểm tra từ raw stream. Không viết test `Object.keys(JSON.parse(text))` rồi tuyên bố đã phát hiện duplicate keys.

### 15.3. Resource safety là một property

Một decoder không được:

- Tin length prefix không giới hạn rồi cấp phát mảng cực lớn.
- Đệ quy vô hạn qua JSON lồng quá sâu hoặc graph tham chiếu có chu trình.
- Giữ view tới backing buffer đã bị trả lại pool.
- Đọc vượt phạm vi slice/array khi gặp payload bị cắt.
- Trả domain object vi phạm invariant từ dữ liệu đã parse.

Thực tế nên giới hạn **body bytes, nesting depth, array length, thời gian decode và concurrency** ở tầng phù hợp. Test trên môi trường riêng có quota, không dùng input thật chứa thông tin nhạy cảm. Khi có native code, binary parser hoặc thư viện bất an, fuzzing còn đặc biệt quan trọng để tìm lỗi vượt biên và crash.

## 16. Kiểm thử lỗi phải chứng minh không có side effect

Trong một hệ thống học tập, decoder từ chối bản ghi sai **chưa đủ** nếu repository đã ghi một phần dữ liệu trước khi lỗi được phát hiện.

~~~text
KHÔNG AN TOÀN:
  for each row:
    validate row
    write row ngay
  row 999 sai -> 998 row đã bị ghi

NẾU HỢP ĐỒNG LÀ ALL-OR-NOTHING:
  parse/validate toàn batch
  compute/stage kết quả
  commit atomic theo transaction/manifest
~~~

### 16.1. Test số lần gọi repository

Ví dụ:

~~~typescript
interface ProgressRepository {
  save(progress: Progress): Promise<void>;
}

async function createProgress(
  payload: unknown, repo: ProgressRepository
): Promise<void> {
  const valid = decodeProgressObject(payload);
  await repo.save(valid);
}

async function testNoWriteOnInvalid(): Promise<void> {
  const saved: Progress[] = [];
  const fakeRepo: ProgressRepository = {
    async save(progress) { saved.push(progress); }
  };

  try {
    await createProgress(
      { ...validInput, totalLessons: "8" },
      fakeRepo
    );
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== "INVALID_COUNT") {
      throw error;
    }
  }
  check(saved.length === 0, "write occurred on invalid data");
}
~~~

Một test tích hợp còn cần kiểm database thực sự không ghi khi validation lỗi, bởi repository fake không thể phát hiện tất cả lỗi transaction.

### 16.2. Test atomicity và partial success khác nhau

Một API có thể hợp lệ theo hai chính sách:

- **Atomic batch:** một hàng sai → toàn batch bị từ chối, không ghi hàng nào.
- **Per-row result:** hàng đúng được ghi, hàng sai có mã lỗi riêng, kết quả trả cả số thành công/thất bại.

Không được đổi giữa hai chính sách khi tối ưu loop fusion/streaming mà không cập nhật hợp đồng. Test phải phát biểu rõ kỳ vọng về **số hàng đã commit, thứ tự lỗi, checkpoint và khả năng retry**.

### 16.3. Không phát sự kiện trước khi commit

Nếu service phát `ProgressUpdated` trước khi database transaction thành công, consumer có thể thấy sự kiện về trạng thái **chưa từng được ghi**. Khi cần nhất quán, cân nhắc transactional outbox hoặc cơ chế tương đương.

Kiểm thử:

- DB transaction fail → không phát event đã được coi là committed.
- Commit thành công nhưng ACK mất → retry không nhân đôi event hoặc business effect.
- Batch lỗi một phần → trạng thái outbox/checkpoint tuân theo chính sách công bố.

## 17. Kiểm thử đồng thời: state hợp lệ vẫn có thể bị ghi đè

Hai request có thể đều mang dữ liệu **hợp lệ**, nhưng cập nhật cạnh tranh vẫn gây lost update:

~~~text
State ở DB: sourceVersion=4, completed=[1]

Worker A đọc v4, tính completed=[1,2]
Worker B đọc v4, tính completed=[1,3]

Nếu B ghi đè sau A không kiểm version:
  completed=[1,3]  -> mất bài 2.
~~~

### 17.1. So sánh và cập nhật atomically

Một ví dụ SQL với placeholder theo driver:

~~~sql
UPDATE progress
SET
    completed_ids = :newCompletedIds,
    source_version = source_version + 1
WHERE course_id = :courseId
  AND learner_id = :learnerId
  AND source_version = :expectedVersion;
~~~

Nếu affected rows = 0, dữ liệu có thể đã đổi hoặc bị xóa. Worker phải **đọc lại và đánh giá action trên state mới**, không chỉ ghi lại payload cũ với expectedVersion cao hơn.

Đây là ví dụ SQL mang tính khái niệm; cách binding mảng/JSON và mức transaction isolation phụ thuộc database.

### 17.2. Một test interleaving có kiểm soát

~~~text
Given: row version 4, ids=[1]
1. A đọc v4.
2. B đọc v4.
3. A tính add(2), CAS(expected=4) -> success, version 5.
4. B tính add(3), CAS(expected=4) -> conflict.
5. B đọc lại v5, tính add(3) -> ids=[1,2,3].
6. B CAS(expected=5) -> success, version 6.
Then: mọi ID đều được giữ, không duplicate, version tăng hợp lệ.
~~~

Điều cần test là **hành vi với conflict**, không chỉ chạy 10.000 worker và hy vọng race condition ngẫu nhiên xuất hiện. Với hệ thống phức tạp, dùng barrier, fake clock, deterministic scheduler, transaction fault injection hoặc công cụ kiểm thử concurrency thích hợp để tạo interleavings có ý nghĩa.

### 17.3. Validity của snapshot khác với publication

Một `Progress` có danh sách ID frozen và bất biến là thuận tiện cho reader, nhưng **không thay thế** cơ chế publish/synchronize giữa thread, worker hoặc process. Nếu có mutable buffer, false sharing, index version hoặc shared memory, cần kiểm riêng quyền ghi, ranh giới publish và lifetime.

Một batch song song chỉ có thể xử lý độc lập theo key khi hành động giữa các key **không có ràng buộc toàn cục**. Kiểm thử locality/partitioning cần xác nhận mỗi khóa được owner đúng và kết quả ghép tương đương chạy tuần tự theo ngữ nghĩa.

## 18. Java 17: record có constructor bảo vệ bất biến

Trong Java, compiler giúp loại nhiều lỗi **sai kiểu tĩnh**: nếu hàm đòi `int` mà ta truyền `String`, mã Java thông thường sẽ không biên dịch. Nhưng dữ liệu từ JSON, database, reflection hoặc các API động vẫn cần kiểm tra runtime **trước hoặc trong quá trình xây domain object**.

Record có các field final nhưng **không tự kiểm miền giá trị** và **không tạo deep immutability**:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public record StudentProgress(
    String courseId,
    String learnerId,
    int totalLessons,
    List<Integer> completedLessonIds
) {
    public StudentProgress {
        Objects.requireNonNull(courseId, "courseId");
        Objects.requireNonNull(learnerId, "learnerId");
        if (courseId.isBlank() || learnerId.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        if (totalLessons < 0 || totalLessons > 10_000) {
            throw new IllegalArgumentException("Invalid total");
        }

        // Copy ngắt alias mutable từ phía caller.
        completedLessonIds = List.copyOf(
            Objects.requireNonNull(
                completedLessonIds, "completedLessonIds"
            )
        );
        if (completedLessonIds.size() > totalLessons) {
            throw new IllegalArgumentException("Too many IDs");
        }

        Set<Integer> seen = new HashSet<>();
        for (int id : completedLessonIds) {
            if (id < 1 || id > totalLessons) {
                throw new IllegalArgumentException("ID out of range");
            }
            if (!seen.add(id)) {
                throw new IllegalArgumentException("Duplicate ID");
            }
        }

        ArrayList<Integer> sorted =
            new ArrayList<>(completedLessonIds);
        sorted.sort(Integer::compare);
        completedLessonIds = List.copyOf(sorted);
    }

    public int completedCount() {
        return completedLessonIds.size();
    }
}
~~~

Trong compact constructor, ta có thể gán lại **tham số component** `completedLessonIds` sau khi copy/sort. Các field record tương ứng được Java gán ngầm khi constructor kết thúc. Sau đó accessor chỉ trả danh sách không thể sửa qua API của nó, và các phần tử `Integer` bất biến.

### 18.1. Test constructor với JUnit 5

Đoạn sau là **ví dụ test dùng dependency JUnit Jupiter**, không chạy riêng bằng `javac` nếu chưa thêm thư viện:

~~~java
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class StudentProgressTest {
    @Test
    void acceptsBoundsAndSorts() {
        StudentProgress empty =
            new StudentProgress("C", "L", 0, List.of());
        assertEquals(0, empty.completedCount());

        StudentProgress progress =
            new StudentProgress("C", "L", 3, List.of(3, 1));
        assertEquals(List.of(1, 3),
                     progress.completedLessonIds());
    }

    @Test
    void rejectsInvalidRelationships() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new StudentProgress("C", "L", 2,
                                      List.of(1, 3))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new StudentProgress("C", "L", 3,
                                      List.of(1, 1))
        );
    }

    @Test
    void protectsAgainstAlias() {
        ArrayList<Integer> source =
            new ArrayList<>(List.of(1, 2));
        StudentProgress p =
            new StudentProgress("C", "L", 3, source);

        source.add(3);
        assertEquals(List.of(1, 2),
                     p.completedLessonIds());
        assertThrows(
            UnsupportedOperationException.class,
            () -> p.completedLessonIds().add(3)
        );
    }
}
~~~

### 18.2. Type safety của Java không thay thế JSON validation

Một JSON có `"totalLessons": "8"` không thể truyền thẳng String vào constructor `StudentProgress(..., int totalLessons, ...)` trong mã Java đã type-check. Nhưng thư viện JSON có thể tự ép kiểu, dùng default giá trị primitive, hoặc ném lỗi theo **cấu hình/phiên bản**.

Khi giao thức yêu cầu JSON number, test cần xác minh:

- Parser/mapper từ chối string `"8"` nếu không cho phép coercion.
- Field bắt buộc bị thiếu không tự trở thành `0` hoặc `null` hợp lệ.
- Null collection không bị chuyển thành tập rỗng mà thiếu chứng cứ.
- JSON array có trùng phần tử không bị biến thành Set rồi làm mất dấu lỗi.
- Constructor domain vẫn từ chối out-of-range value sau khi parse.

Tách **wire DTO** và **domain record** khi cần để có chính sách strict rõ ràng; đừng dựa vào mặc định của thư viện JSON như một phần hợp đồng không được test.

## 19. Database constraint và test tích hợp

Validation trong application không được xem là “bằng chứng database không thể có dữ liệu sai”. Nhiều chương trình cùng ghi một bảng, import scripts, migration cũ hoặc admin tool có thể bỏ qua validation của service.

Một schema quan hệ minh họa:

~~~sql
CREATE TABLE progress_summary (
    course_id       TEXT NOT NULL,
    learner_id      TEXT NOT NULL,
    total_lessons   INTEGER NOT NULL
        CHECK (total_lessons BETWEEN 0 AND 10000),
    completed_count INTEGER NOT NULL
        CHECK (completed_count >= 0),
    source_version  BIGINT NOT NULL
        CHECK (source_version >= 0),
    PRIMARY KEY (course_id, learner_id),
    CHECK (completed_count <= total_lessons),
    CHECK (length(trim(course_id)) > 0),
    CHECK (length(trim(learner_id)) > 0)
);
~~~

Ví dụ SQL này hướng tới một hệ quản trị hỗ trợ cú pháp `CHECK`, `trim` và `length` tương ứng. **Ràng buộc uniqueness** của lesson IDs trong một quan hệ con cần thêm thiết kế:

~~~sql
CREATE TABLE progress_completed_lesson (
    course_id  TEXT NOT NULL,
    learner_id TEXT NOT NULL,
    lesson_id  INTEGER NOT NULL CHECK (lesson_id >= 1),
    PRIMARY KEY (course_id, learner_id, lesson_id),
    FOREIGN KEY (course_id, learner_id)
        REFERENCES progress_summary(course_id, learner_id)
);
~~~

Khóa chính bảng con ngăn trùng ID cho cùng learner/course. Nhưng `lesson_id <= total_lessons` liên quan **bảng khác** và không được bảo vệ bởi một CHECK đơn giản ở bảng con. Hệ thống vẫn cần logic transaction, trigger/ràng buộc bổ sung hoặc mô hình lưu dữ liệu khác.

### 19.1. Không lưu hai nguồn sự thật mà thiếu quy tắc đồng bộ

Nếu lưu `completed_count` trong bảng summary **và** danh sách từng lesson hoàn thành trong bảng con, hai nguồn có thể mâu thuẫn. Có thể:

- Tính count từ bảng con trong truy vấn, không lưu bản sao.
- Lưu count có chủ đích để tối ưu, nhưng cập nhật **cùng transaction** với tập ID.
- Dùng cơ chế materialized view/trigger hoặc reconciliation theo DB tương ứng.

Một test tích hợp phải sửa tập bài rồi kiểm count vẫn đúng, kể cả khi một thao tác trong transaction thất bại.

### 19.2. Test bằng database thật hoặc cấu hình tương đương

Test unit với fake repository không chứng minh:

- Database có thực sự từ chối CHECK/UNIQUE/FK violation không?
- Transaction có rollback toàn bộ khi một statement lỗi không?
- CAS theo version có atomic dưới concurrency không?
- Collation hoặc kiểu string của DB có gộp các ID khác nhau không?
- Đường import/bulk load có tuân thủ constraint không?

Hãy dùng database thử nghiệm có cùng **engine và hành vi constraint/isolation** khi cần xác minh những tính chất này. Đừng dùng một DB in-memory khác hoàn toàn rồi suy ra production chắc chắn giống vậy.

## 20. Test nhiều phiên bản schema và trường mới

Sau khi triển khai, dữ liệu cũ có thể vẫn tồn tại. Một bộ kiểm thử v1 không đủ khi writer đã chuyển sang v2.

~~~text
V1:
  schemaVersion=1
  completedLessonIds: number[]

V2:
  schemaVersion=2
  completedLessonIds: number[]
  completionPolicy: "strict" | "partial"
~~~

Một migration có thể đặt:

~~~text
readV1  -> canonical với policy theo hợp đồng lịch sử
readV2  -> canonical có policy được validate
writeV2 -> chỉ xuất V2
~~~

Nhưng **chỉ gán default policy cho V1 nếu schema lịch sử đã xác định một hành vi mặc định**, hoặc nếu có quyết định migration được công bố và chấp nhận. Không bịa policy chỉ để test passing.

### 20.1. Contract tests ở ranh giới phiên bản

| Input | Bộ đọc | Kỳ vọng |
|---|---|---|
| V1 hợp lệ | Reader V1 | Tạo canonical hợp lệ |
| V2 hợp lệ | Reader V2 | Tạo canonical hợp lệ |
| V1 có field mới của V2 | Reader V1 strict | Từ chối trường lạ |
| V2 thiếu field bắt buộc | Reader V2 | Từ chối |
| Schema version chưa hỗ trợ | Dispatcher | Từ chối/route rõ |
| Canonical xuất lại | Writer V2 | Chỉ tạo V2 |
| Dữ liệu không map đầy đủ | Migration | Quarantine/unknown có nghĩa đúng |

Nhớ phân biệt **khả năng đọc dữ liệu cũ** với **quyền phát dữ liệu mới**. Thường cần nâng consumer để đọc version mới **trước khi** writer bắt đầu phát ra version đó.

### 20.2. Golden fixtures độc lập

Lưu các mẫu dữ liệu versioned được review:

- Một mẫu hợp lệ cho mỗi schema version.
- Mẫu có đầy đủ biên số/Unicode/field tùy chọn.
- Mẫu dữ liệu lỗi theo chính sách của từng version.
- Mẫu “historical unknown” không có dữ liệu để suy ra field mới.
- Mẫu round-trip semantics: đọc V1 → canonical → ghi V2 → đọc V2 cho kết quả cùng nghĩa.

Nếu cần canonical byte format để kiểm chữ ký/checksum, phải định nghĩa thêm cách sort field, số, escaping và Unicode. Hai JSON object cùng nghĩa có thể khác nhau về bytes.

## 21. Kết quả validation có kiểu thay vì chỉ ném lỗi

Ném exception là cách phù hợp cho ví dụ nhỏ, nhưng trong một pipeline batch có thể muốn giữ **mã lỗi cho từng hàng** mà không dừng toàn job.

~~~typescript
type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{
      ok: false;
      code: string;
      field: string | null;
    }>;

function tryDecodeProgress(input: unknown):
    ValidationResult<Progress> {
  try {
    return { ok: true, value: decodeProgressObject(input) };
  } catch (error) {
    if (error instanceof DataContractError) {
      return {
        ok: false,
        code: error.code,
        field: error.field ?? null
      };
    }
    // Không biến lỗi lập trình/tài nguyên thành lỗi dữ liệu vờ vô hại.
    throw error;
  }
}
~~~

Lợi ích:

- Compiler yêu cầu kiểm `ok` trước khi dùng `value` ở code TypeScript được type-check đúng.
- Batch có thể tổng hợp `accepted` và `rejected` mà không gộp chúng thành một danh sách giá trị có null.
- Mã lỗi ổn định giúp quan sát phân bố dữ liệu sai theo schema/field.
- Có thể quarantine từng hàng hoặc trả lỗi có cấu trúc mà không log toàn payload.

Đừng thêm quá nhiều thông tin nhạy cảm vào `field` hoặc `code`; ở đây chỉ có tên field/schema và mã do server quy định.

### 21.1. Validation không nhất thiết kiểm mọi thứ bằng một hàm

Một kết quả có kiểu `ValidationResult<Progress>` chỉ đảm bảo decoder đã kiểm những invariant trong **hợp đồng của nó**. Nó chưa chứng minh learner có quyền truy cập course, database version chưa đổi hay dữ liệu sẵn sàng cho mọi tính toán SIMD.

Đặt tên type/hàm chính xác để consumer không suy ra những bảo đảm mà code chưa làm.

## 22. Đo chi phí kiểm tra dữ liệu mà không xóa validation

Với một triệu bản ghi, validation có thể tiêu tốn CPU, cấp phát object hoặc tạo hash set để tìm ID trùng. Nhưng bỏ kiểm tra trong đường nóng là nguy hiểm nếu dữ liệu chưa thực sự được xác thực.

Một pipeline hợp lý:

~~~text
Raw untrusted input
        |
  parse + validate once
        |
  Canonical snapshot/columns
        |
  many compute passes
        |
  write or publish result
~~~

Nếu một batch được xử lý 1.000 lần, hãy cân nhắc **validate một lần khi đưa vào vùng dữ liệu được sở hữu rõ** rồi chạy kernel trên dữ liệu đã xác thực. Khi copy/mutate/nhận dữ liệu mới, phải xét liệu invariant còn được giữ không.

### 22.1. So sánh công bằng

| Phương án | Phần cần đo | Bảo đảm bắt buộc |
|---|---|---|
| Decode từng object | Parse, checks, copy/sort/freeze | Mọi bản ghi hợp lệ |
| Validate rồi chuyển SoA | Checks + chi phí conversion | Columns cùng hàng, cùng phiên bản |
| Batch decode+compute fused | Checks và kernel một lượt | Không công bố kết quả một phần khi hợp đồng all-or-nothing |
| Cache dữ liệu đã validate | Cache hit, lifetime, invalidation | Không có writer sửa dữ liệu đã tin cậy |

Các chỉ số nên ghi:

- Validation throughput (rows/s), latency mỗi batch và p95/p99.
- Allocated bytes/op, peak heap, garbage collection.
- Tỷ lệ lỗi theo mã, **không chỉ số lượng exception chung**.
- Kích thước mảng, độ dài ID và phân bố dữ liệu.
- Chi phí normalize/sort và copy.
- Tốc độ end-to-end có DB/network/serialization, không chỉ riêng decoder.

### 22.2. Không benchmark dữ liệu hợp lệ một chiều

Test performance trên 100% dữ liệu hợp lệ có thể bỏ qua chi phí của đường reject/quarantine. Nhưng đo toàn dữ liệu sai cũng không đại diện workload production. Hãy ghi tỷ lệ input hợp lệ/lỗi, tỷ lệ status, độ dài list và version schema.

**Không suy đoán** rằng một vòng `for` luôn nhanh hơn hàm thư viện hoặc dùng Set luôn nhanh hơn sorting. Cần benchmark trên runtime/máy/dataset thật, tránh xóa boundary validation chỉ vì tối ưu microbenchmark.

### 22.3. Data locality và kiểm thử output theo lô

Nếu chuyển từ `List<Progress>` sang SoA:

~~~text
courseIds[]    learnerIds[]
totalLessons[] completedCounts[]
validity[]     sourceVersions[]
~~~

Kiểm thử cần chứng minh các cột có **cùng số hàng**, thứ tự row phù hợp, validity bitmap đúng, không có cột của version cũ kết hợp với cột của version mới, và output aggregate tương đương reference implementation.

SoA có thể cải thiện tính cục bộ và cơ hội SIMD, nhưng **không thay thế** ràng buộc kiểu/miền giá trị tại boundary. Một số invalid value có thể bị ép kiểu khi chuyển sang `Int32Array`, ví dụ phân số hoặc số lớn bị cắt/tràn theo phép chuyển đổi; phải validate **trước khi** chuyển nếu không muốn mất dấu sai lệch.

## 23. Xây bộ test nhiều tầng để CI phát hiện lỗi sớm

Một bộ kiểm thử có cấu trúc sẽ phân biệt **lỗi nhỏ tại decoder** với **lỗi tích hợp transaction** và **lỗi khi các hệ thống triển khai khác phiên bản**.

| Tầng | Mục tiêu | Ví dụ test |
|---|---|---|
| Unit tests cho helper | Miền kiểu/giá trị | Number safe integer, UTF-8, label nullable |
| Decoder contract tests | Raw input → canonical | Thiếu/null/sai kiểu, field lạ, arrays |
| Domain transition tests | Tính thuần và invariant | Mark complete idempotent, archived reject |
| Property/metamorphic | Quy luật trên nhiều input | Sort, uniqueness, round-trip |
| Integration tests với DB | Constraint và transaction | UNIQUE, CAS, rollback |
| API contract tests | HTTP JSON, status/error codes | 400/409 theo chính sách, không có ghi |
| Cross-version tests | Reader/writer versioned | V1/V2 golden fixtures |
| Fault injection | Crash/timeouts/race | Mất ACK sau commit, retry đúng |
| Performance/regression | Chi phí xử lý thực | bytes/op, GC, batch throughput |

Không cần chạy mọi nhóm trong mỗi lần lưu file: unit/decoder tests nhanh có thể chạy liên tục; integration, fuzzing kéo dài và benchmark được xếp theo lịch hoặc trên các pull request phù hợp. Nhưng **mọi thay đổi liên quan contract** nên ít nhất chạy test biên và golden fixtures có liên quan.

### 23.1. Kiểm thử parser và lỗi đầu vào bằng bảng riêng

Trong ví dụ TypeScript:

~~~typescript
function expectInvalidJson(
  text: string, expectedCode: string
): void {
  try {
    decodeProgressJson(text);
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== expectedCode) {
      throw error;
    }
  }
}

expectInvalidJson("{", "INVALID_JSON");
expectInvalidJson("null", "EXPECTED_OBJECT");
expectInvalidJson("[]", "EXPECTED_OBJECT");

expectInvalidJson(JSON.stringify({
  ...validInput, schemaVersion: 2
}), "UNSUPPORTED_SCHEMA_VERSION");

// Giới hạn byte của JSON text, không phải tổng số field.
expectInvalidJson(" ".repeat(MAX_JSON_BYTES + 1),
                  "JSON_TOO_LARGE");
~~~

Ví dụ test này cần dùng cùng helper/constant ở mục 9. Một payload JSON lớn hơn 16 KiB bị từ chối **trước `JSON.parse`** trong hàm `decodeProgressJson`, nhưng chuỗi vẫn đã được cấp phát trong test. Trên HTTP cần bổ sung test body limit ở transport.

### 23.2. Kiểm thử lỗi có hai mục tiêu

Một ca sai phải kiểm:

1. **Không tạo kết quả domain** sai invariant.
2. **Phản hồi đúng loại lỗi** theo API contract.

Với lỗi cần xử lý như 400 Bad Request hoặc 422 Unprocessable Content, lựa chọn status nào tùy chính sách API; không tự xem một code cố định là chuẩn cho mọi hệ thống. Với conflict phiên bản, nhiều API dùng 409 Conflict. Những status này cần test theo hợp đồng thực tế, không suy từ tên lỗi JavaScript.

### 23.3. Code coverage không phải độ đầy đủ của hợp đồng

Một bộ test có thể đạt 100% line coverage cho `requireInteger` chỉ với một input hợp lệ và một input lỗi. Nó vẫn có thể thiếu:

- `-0`, phân số, safe integer boundary.
- `null`, boolean và string number.
- Giá trị `NaN`/`Infinity` từ object trực tiếp.
- Max+1 và Min−1.

Hãy dùng bảng constraint và test evidence làm tiêu chí, không chỉ dựa trên % coverage.

### 23.4. Regression test sau mỗi lỗi thực tế

Khi phát hiện lỗi production, lưu một **fixture tối giản không chứa bí mật** làm tái hiện:

~~~text
Issue: PATCH với displayLabel=null không xóa nhãn.
Root cause: code dùng ?? để thay giá trị mặc định.
Regression:
  PATCH thiếu field -> giữ nhãn.
  PATCH null -> xóa nhãn.
  PATCH string -> thay nhãn.
  PATCH "" -> từ chối.
~~~

Một regression test tốt ghi **hợp đồng**, không chỉ snapshot output hiện tại để tránh test củng cố sai lầm cũ.

## 24. Những sai lầm thường gặp khi kiểm thử dữ liệu

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ test happy path | Không phát hiện field thiếu/sai | Lập ma trận invalid/biên |
| Cast `JSON.parse` sang interface rồi tin type | Sai kiểu lọt vào runtime | Decode từ `unknown` |
| Coi `typeof x === "number"` là số nguyên | NaN, số thập phân được chấp nhận | `Number.isSafeInteger` và range |
| Tự ép `"8"`, `true` thành số | Chấp nhận input ngoài schema | Kiểm kiểu trước, cấm coercion nếu không công bố |
| Dùng `if (!value)` kiểm thiếu | Gộp 0, false, "", null, undefined | Kiểm presence và value riêng |
| Dùng `??` cho PATCH xóa bằng null | Không xóa field | Kiểm own-property trước |
| Cho field bắt buộc default 0 | Che lỗi producer | Từ chối thiếu/null |
| Chỉ test field độc lập | Bỏ sót quan hệ completed/total | Test cross-field invariants |
| Tự dùng Set để bỏ duplicate | Che dữ liệu lỗi | Test trùng và chọn reject policy |
| So input/output mà không sửa input sau decode | Không phát hiện alias mutable | Mutation/ownership tests |
| Tưởng `readonly` TypeScript bảo vệ runtime | Caller JS vẫn có thể sửa dữ liệu | Copy/freeze hoặc ownership rõ |
| Tưởng record Java bất biến sâu | List/mảng bên trong vẫn đổi | Defensive copy và test alias |
| Test chỉ cần một exception bất kỳ | TypeError ngoài ý muốn vẫn PASS | Assert mã lỗi hợp đồng |
| Dùng một dữ liệu lỗi có nhiều nguyên nhân, buộc đúng mã đầu tiên | Test giòn và khó chẩn đoán | Mỗi test thay một điều kiện |
| Chỉ sinh dữ liệu hợp lệ trong property tests | Không thử nhánh từ chối | Mutation generators cho dữ liệu sai |
| Gọi cùng helper trong test làm oracle | Code và test có thể cùng sai | Golden fixtures/reference độc lập |
| Kiểm duplicate JSON keys sau `JSON.parse` | Dữ liệu key trùng đã bị mất | Parser token-level nếu contract cần |
| Coi unit test fake DB chứng minh transaction | Không phát hiện isolation/constraint DB | Integration/concurrency tests |
| Chỉ test thứ tự mặc định của input | Không thấy lỗi sort/set semantics | Metamorphic permutation tests |
| Thay đổi schema nhưng không chạy fixtures cũ | Hỏng dữ liệu/consumer lịch sử | Cross-version regression |
| Loại validation để benchmark nhanh | Dữ liệu sai vào kernel | Validate boundary, đo cùng hợp đồng |
| Tin buffer đã validate nhưng vẫn cho writer sửa | Invariant có thể bị phá sau publish | Ownership/snapshot and mutation tests |
| Log nguyên payload lỗi | Rò dữ liệu cá nhân/bí mật | Log mã lỗi, request ID, metadata đã kiểm soát |
| Thấy job đã quét hết và coi hoàn tất | Có thể còn quarantine/conflict | Reconciliation và tiêu chí hoàn thành |

## 25. Quy trình thiết kế kiểm thử từ hợp đồng dữ liệu

**Bước 1 — Chốt operation.** Đây là create, replace, PATCH, replay event hay batch import? Cùng field có thể mang nghĩa khác nhau theo operation.

**Bước 2 — Viết schema logic.** Field nào bắt buộc, nullable, optional? Number phải nguyên không, string tối đa theo byte hay ký tự, array có thứ tự hay là tập?

**Bước 3 — Định nghĩa invariant.** Không chỉ từng field, mà cả quan hệ như `completed <= total`, uniqueness, reference ID, version và quyền sở hữu.

**Bước 4 — Viết bảng dữ liệu biên/sai kiểu.** Có ít nhất một test cho missing, null, wrong type, min/max và cross-field. Chọn policy chính xác cho unknown fields.

**Bước 5 — Xây decoder từ unknown.** Kiểm parse/structure/type/range trước khi tạo domain; không dùng ép kiểu để bỏ qua lỗi.

**Bước 6 — Dựng canonical snapshot.** Kiểm copy/freeze, không rò array/map mutable; các phép chuyển trạng thái không sửa input đã publish.

**Bước 7 — Test các phép xử lý.** Dùng ví dụ cụ thể, property/metamorphic tests, golden fixtures và một oracle độc lập khi cần.

**Bước 8 — Test side effects.** Với dữ liệu sai, repository và event sink có được gọi không? Nếu batch lỗi, transaction có tuân thủ all-or-nothing hoặc per-row policy không?

**Bước 9 — Test concurrency/version.** Cùng một key có hai writer; CAS conflict, retry, crash sau commit và checkpoint được xử lý thế nào?

**Bước 10 — Chạy contract/regression và đo.** CI chạy bộ test liên quan, profile validation khi dữ liệu lớn, ghi bằng chứng hiệu năng và không bỏ bớt kiểm tra để đạt benchmark đẹp.

## 26. Bài tập thực hành

### Bài tập A — Ma trận missing/null/wrong type

Từ JSON v1 của mục 2, tạo các test cho `learnerId`, `totalLessons` và `displayLabel`: thiếu, null, undefined (khi gọi decoder bằng object JS), string rỗng, số 0, boolean và một giá trị hợp lệ.

**Tiêu chí đạt:** đúng phân biệt required/optional; không tự ép kiểu; biết vì sao JSON wire không có undefined.

### Bài tập B — Mốc biên số nguyên

Thử `totalLessons` lần lượt là `-1,0,1,9_999,10_000,10_001,2.5`. Thử `sourceVersion` bằng `0`, `Number.MAX_SAFE_INTEGER`, `Number.MAX_SAFE_INTEGER+2`, `NaN` và `Infinity` qua object trực tiếp.

**Tiêu chí đạt:** chỉ giá trị nguyên trong miền được nhận; giải thích lý do phải dùng safe integer.

### Bài tập C — Tập hợp ID và thứ tự

Cho cùng tập ID theo ba thứ tự khác nhau. Kiểm canonical output bằng nhau theo nội dung. Tạo các ca duplicate, ID=0, ID>total, ID là string và danh sách dài hơn total.

**Tiêu chí đạt:** xác minh uniqueness, range và sorting; không lặng lẽ xóa duplicate khi contract yêu cầu reject.

### Bài tập D — Snapshot và aliasing

Tạo một object input có mảng ID mutable, decode, rồi `push` thêm ID hợp lệ vào mảng gốc. Cố sửa danh sách của canonical output. Lặp lại bài tập với Java record và `ArrayList<Integer>`.

**Tiêu chí đạt:** snapshot không đổi; trong Java, `List.copyOf` bảo vệ cấu trúc nhưng không tự copy sâu mọi phần tử mutable.

### Bài tập E — PATCH ba trạng thái

Với trạng thái có `displayLabel="Đang học"`, thử PATCH không có field, có `displayLabel:null`, string hợp lệ, string trắng và `undefined` (gọi bằng object JS). So trước/sau và version conflict.

**Tiêu chí đạt:** thiếu giữ nguyên, null xóa, string thay; request sai không làm biến đổi state và không qua writer.

### Bài tập F — Property-based testing và shrinking

Viết generator cho tổng bài trong `0..100` và danh sách ID duy nhất, rồi kiểm các property về miền, sorting và idempotency của `markComplete`. Sau đó sinh input invalid bằng cách chèn duplicate hoặc đổi count thành string. Nếu dùng framework property testing, lưu seed và giá trị được shrink khi có lỗi.

**Tiêu chí đạt:** property được phát biểu độc lập với implementation; invalid generator thực sự đi vào đường reject.

### Bài tập G — Atomic batch

Một batch có 1.000 hàng, hàng số 999 có `totalLessons="8"`. Thiết kế hai API: (a) all-or-nothing và (b) per-row result. Viết test để xác nhận số hàng đã commit, danh sách lỗi và checkpoint.

**Tiêu chí đạt:** không vô tình tạo 998 bản ghi đã ghi trong API all-or-nothing; per-row API có kết quả thành công/thất bại rõ.

### Bài tập H — Concurrency và CAS

Hai worker cùng đọc version 4, một worker hoàn thành bài 2, worker còn lại hoàn thành bài 3. Viết interleaving test để tạo conflict thật và kiểm logic retry sau conflict.

**Tiêu chí đạt:** không mất cập nhật; trạng thái cuối có cả bài 2 và 3, không trùng, revision đúng; không chỉ dựa vào chạy nhiều thread ngẫu nhiên.

### Bài tập I — Kiểm thử ranh giới JSON/Java

Tạo cùng một contract JSON được giải mã bằng TypeScript và Java. Kiểm các case `"totalLessons":"8"`, thiếu total, Unicode ID quá giới hạn byte, duplicate lesson IDs và trường status lạ.

**Tiêu chí đạt:** hai bên đồng thuận trên dữ liệu hợp lệ/sai theo policy; Java parser không tự nhận string number nếu schema cấm coercion.

### Bài tập J — Tối ưu xử lý theo lô nhưng giữ test correctness

Đề xuất một pipeline validate một lần rồi chuyển các trường số sang `Int32Array`/cột primitive, thực hiện nhiều vòng tính toán và trả projection cuối. Viết test so với implementation reference theo hàng.

**Tiêu chí đạt:** phát hiện số bị cắt/tràn trước khi vào typed array, cột luôn cùng số hàng/đúng thứ tự, output tương đương, có số đo allocation/throughput trên dữ liệu thực nghiệm.

## 27. Checklist tự đánh giá

- [ ] Biết DOP cần kiểm thử hợp đồng dữ liệu ở ranh giới, không chỉ kiểm happy path.
- [ ] Phân biệt schema/structure, type, range, cross-field và application constraints.
- [ ] Có test cho field required, optional và nullable.
- [ ] Biết thiếu, undefined, null, "", false và 0 có thể mang nghĩa khác nhau.
- [ ] Không dùng truthiness/`??` sai với semantics của PATCH.
- [ ] Không tin `as Type` của TypeScript là runtime validation.
- [ ] Không cho string number, boolean và null tự ép thành số khi schema cấm.
- [ ] Kiểm `Number.isSafeInteger`, min/max và các giá trị không hữu hạn.
- [ ] Kiểm độ dài theo UTF-8 byte nếu hợp đồng yêu cầu giới hạn byte.
- [ ] Có test ID trùng, ngoài miền, sai kiểu và array rỗng.
- [ ] Có test liên trường `completed <= total` hoặc ID thuộc course.
- [ ] Biết khi nào canonical sorting được phép và khi nào array order có ý nghĩa.
- [ ] Decoder dựng object mới, không lộ alias mutable.
- [ ] Hiểu `readonly` và Java `final` không tự tạo deep immutability.
- [ ] Test một dữ liệu sai dẫn đến đúng mã lỗi, không chỉ bất kỳ exception.
- [ ] Dùng boundary analysis và equivalence classes thay vì thử toàn bộ tổ hợp.
- [ ] Có golden fixtures, property, metamorphic và regression tests.
- [ ] Biết cách sinh invalid inputs, lưu seed và shrink lỗi khi phù hợp.
- [ ] Biết giới hạn của `JSON.parse` về duplicate keys và resource safety.
- [ ] Kiểm không có repository write/event trước khi validation hoàn tất.
- [ ] Phân biệt atomic batch với per-row success rõ ràng.
- [ ] Có integration test database constraints, transaction và CAS.
- [ ] Không coi snapshot bất biến là giải pháp tự động cho lost update.
- [ ] Test schema cũ/mới và hành vi field thiếu/không tương thích.
- [ ] Ghi log mã lỗi/metadata có kiểm soát, không rò payload nhạy cảm.
- [ ] Nếu tối ưu SoA/batch/SIMD, giữ kiểm thử tương đương kết quả.
- [ ] Đo chi phí validation/GC/latency sau khi đảm bảo tính đúng.

## Kết luận

**Kiểm thử ràng buộc, dữ liệu thiếu và dữ liệu sai kiểu** là cách biến hợp đồng DOP thành bằng chứng thực thi được. Một decoder tốt không chỉ nhận dữ liệu đúng kiểu; nó còn từ chối field thiếu, sai miền, quan hệ bất hợp lệ và những trạng thái mà domain không thể diễn đạt. Một bộ test tốt không chỉ kiểm đầu ra hợp lệ mà còn kiểm **mã lỗi, tính bất biến, quyền sở hữu và việc không phát sinh side effect khi input sai**.

Khi thiết kế theo dữ liệu, hãy viết rõ schema trước, dùng ca biên và invalid cases để chốt ngữ nghĩa, xây canonical snapshot chỉ sau khi kiểm tra, và dùng property/metamorphic tests để bao phủ những quy luật lớn hơn từng ví dụ. Cuối cùng, kiểm tra cả transaction/concurrency và schema evolution, rồi mới đánh giá chi phí validation, bố trí bộ nhớ và xử lý theo lô trên workload thực tế.
