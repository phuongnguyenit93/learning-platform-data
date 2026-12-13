# Quản lý phiên bản dữ liệu độc lập với phiên bản mã nguồn

Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu có hợp đồng riêng: một bản ghi phải được diễn giải theo đúng **kiểu, đơn vị, miền giá trị, ý nghĩa trường và thời điểm** mà nó được tạo ra. Mã nguồn có thể được sửa hàng tuần, nhưng một tệp lưu trữ, sự kiện trong log hoặc bản sao lưu có thể tồn tại nhiều năm. Nếu chỉ dựa vào số phiên bản ứng dụng hiện tại để giải mã mọi dữ liệu, chương trình có nguy cơ đọc dữ liệu cũ theo quy tắc mới và trả về **kết quả hợp lệ về mặt cú pháp nhưng sai về mặt ngữ nghĩa**.

**Quản lý phiên bản dữ liệu độc lập với phiên bản mã nguồn** nghĩa là nhận diện và kiểm soát sự thay đổi của **hợp đồng dữ liệu**, chứ không giả định mọi thay đổi phần mềm đều khiến dữ liệu thay đổi, hoặc mọi bản ghi được viết bởi cùng một lần phát hành. Một chương trình mới có thể đọc đồng thời nhiều schema cũ; ngược lại, hai phiên bản chương trình có thể cùng ghi một schema đã thống nhất trong giai đoạn triển khai cuốn chiếu.

Bài học thuộc chương **Tiến hóa lược đồ** của module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ phân biệt các loại phiên bản, phân tích tương thích giữa reader và writer, thiết kế bước chuyển dữ liệu có kiểm soát, triển khai ví dụ TypeScript đọc hai phiên bản sự kiện học tập và liên hệ với snapshot, xử lý theo lô, dữ liệu theo cột, ECS và SIMD. Trọng tâm xuyên suốt là **đúng hợp đồng trước, tối ưu bộ nhớ và hiệu năng sau**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **phiên bản mã nguồn/bản phát hành**, **phiên bản schema dữ liệu**, **revision của tập dữ liệu**, **phiên bản quy tắc tính toán** và **offset của log sự kiện**.
- Giải thích tại sao dữ liệu cần có định danh schema hoặc được gắn với một schema có thể tra cứu **ngay cả khi mã nguồn đã thay đổi**.
- Phân tích tương thích đọc/ghi giữa producer và consumer, đặc biệt trong triển khai cuốn chiếu và khi đọc dữ liệu lưu trữ lâu năm.
- Nhận diện thay đổi tương thích và phá vỡ hợp đồng: thêm trường, đổi kiểu, đổi đơn vị, đổi ý nghĩa của `null`, đổi ID, đổi chính sách làm tròn.
- Thiết kế pipeline `wire version → validation → upcast → canonical domain representation` mà không làm mất dữ liệu hoặc tự bịa giá trị lịch sử.
- Cài đặt bộ giải mã TypeScript có phân nhánh schema v1/v2, giữ số học chính xác và từ chối **downgrade làm mất ý nghĩa**.
- Đề xuất chiến lược `expand → migrate → contract` và kiểm soát dual-read, dual-write, idempotency, rollback, checkpoint và audit.
- Tổ chức phép chuyển thành batch/projection theo cột cho ECS/SIMD mà vẫn giữ schema version, snapshot và ngữ nghĩa của các trường.

## 2. Vấn đề: một lần phát hành không thay đổi dữ liệu cũ

Giả sử phiên bản đầu của nền tảng học trực tuyến lưu sự kiện học với các trường:

```json
{
  "schemaVersion": 1,
  "eventId": "EV-1001",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationSeconds": 3,
  "occurredAt": "2025-06-15T10:20:30.000Z"
}
```

Sau đó, nhu cầu báo cáo chi tiết đòi hỏi đo tới mili giây và phân biệt loại client khi có thông tin:

```json
{
  "schemaVersion": 2,
  "eventId": "EV-1002",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationMs": "1500",
  "clientType": "mobile",
  "occurredAt": "2025-06-15T10:20:33.000Z"
}
```

Thay đổi này không đơn thuần là đổi tên `durationSeconds` thành `durationMs`: **đơn vị chuyển từ giây sang mili giây**, kiểu wire từ JSON number sang chuỗi số nguyên canonical, và mức chính xác đầu vào cũng tăng. Nếu code mới lấy số `3` của bản v1 rồi hiểu là `3 ms`, thống kê bị sai **1.000 lần** mà `JSON.parse` không báo lỗi.

Một hệ thống chỉ biết phiên bản mã nguồn hiện hành cũng không thể suy ra dữ liệu đã được ghi theo v1 hay v2. Khi nâng cấp, dữ liệu cũ **không tự biến đổi trên đĩa**, trong message log hay ở các bản sao lưu.

**Nguyên tắc:** định dạng/ý nghĩa của bản ghi phải được xác định bởi **hợp đồng gắn với bản ghi hoặc nguồn dữ liệu chứa nó**. Không dùng ngày triển khai hoặc phiên bản nhị phân đang chạy như một bộ giải mã ngầm cho tất cả dữ liệu lịch sử.

## 3. Những loại phiên bản thường bị trộn lẫn

| Loại phiên bản | Trả lời câu hỏi | Ví dụ | Có thay đổi khi nào? |
| --- | --- | --- | --- |
| **Code release/build** | Đang chạy mã nào? | `2026.12.3`, commit hash | Sửa thuật toán, log, giao diện hoặc dependency |
| **Data schema version** | Byte/field này có cấu trúc và ngữ nghĩa nào? | `learning.session@2` | Đổi kiểu, đơn vị, tính bắt buộc hoặc ngữ nghĩa dữ liệu |
| **Dataset revision / snapshot** | Đang đọc trạng thái dữ liệu ở thời điểm nào? | `catalogRevision=521` | Bản ghi được thêm/sửa/xóa nhưng schema có thể giữ nguyên |
| **Event sequence / offset** | Đã đọc đến đâu trong luồng sự kiện? | `partition=3, offset=9001` | Có thêm message vào log |
| **Rule/model version** | Phép tính áp dụng quy tắc nào? | `pricingRules=7` | Thuế, khuyến mại, công thức hoặc mô hình thay đổi |
| **API version** | Consumer gọi hợp đồng giao tiếp nào? | `/api/v2` | Giao diện công khai thay đổi |

Ví dụ, một bản phát hành `app 5.7` có thể **đọc schema 1 và 2**, nhưng vẫn **ghi schema 1** vì consumer cũ chưa được nâng cấp. Sau khi các consumer tương thích, cùng bản ứng dụng đó hoặc bản khác mới được cấu hình ghi schema 2. Đồng thời, dataset có thể nhận thêm hàng triệu bản ghi mà không thay đổi số schema.

Không có quan hệ bắt buộc `appVersion = schemaVersion = revision`. Nếu dùng một con số cho tất cả, bạn dễ gặp tình huống thay đổi giao diện làm “nâng version dữ liệu” không cần thiết, hoặc đổi đơn vị dữ liệu nhưng lại quên đánh dấu vì “không sửa phiên bản ứng dụng”.

## 4. Phiên bản phải gắn với đơn vị dữ liệu nào?

Không phải lúc nào cũng cần lặp `schemaVersion` trong từng hàng; cách đặt version phụ thuộc khả năng **trộn dữ liệu từ nhiều schema** và ranh giới lưu trữ.

| Đơn vị | Vị trí version có thể chọn | Điều kiện sử dụng |
| --- | --- | --- |
| Message/event độc lập | Envelope của từng message | Một topic/log có thể chứa v1 và v2 |
| Tệp chỉ có một schema | Header/metadata của tệp | Nội dung thuộc đúng schema được khai báo, có kiểm tra khi đọc |
| Dataset Parquet/Arrow | Metadata schema của file/batch/dataset | Quản lý thay đổi field và nhiều file với version khác nhau |
| Database table | Metadata migration/schema của database | Cần phân biệt schema DB với version payload nếu một cột chứa JSON hỗn hợp |
| Snapshot/cache | Metadata của snapshot và schema | Cache key phải phân biệt nguồn dữ liệu/phiên bản khi kết quả phụ thuộc chúng |
| Sự kiện nhiều kiểu trong cùng log | `schemaId` + `schemaVersion` hoặc schema fingerprint | Tránh hiểu nhầm version 2 của loại A thành version 2 của loại B |

Một envelope có thể như:

```json
{
  "schemaId": "learning.session",
  "schemaVersion": 2,
  "messageId": "MSG-102",
  "payload": {
    "eventId": "EV-1002",
    "studentId": "ST-01",
    "courseId": "CO-01",
    "durationMs": "1500",
    "clientType": "mobile",
    "occurredAt": "2025-06-15T10:20:33.000Z"
  }
}
```

Trong ví dụ TypeScript bên dưới, để tập trung vào phép chuyển dữ liệu, `schemaVersion` nằm ngay trên object sự kiện. Ở hệ thống có nhiều loại event, nên có thêm `schemaId` hoặc một cơ chế định danh loại payload đủ rõ. **Version không có namespace** thường chưa đủ cho một bộ giải mã dùng chung nhiều thông điệp.

## 5. Reader/writer compatibility là một quan hệ hai chiều

Khi hai phiên bản cùng tồn tại, cần trả lời **ai đọc dữ liệu của ai**, thay vì chỉ nói chung “backward compatible”.

| Tình huống | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Reader mới đọc writer cũ** | Code mới có hiểu đúng dữ liệu v1 không? | Reader v2 chuyển `durationSeconds` thành `durationMs` chính xác |
| **Reader cũ đọc writer mới** | Code cũ có hiểu dữ liệu v2 không? | Reader v1 chỉ biết giây sẽ không biết trường `durationMs` |
| **Một reader đọc nhiều version** | Có phân nhánh xác thực theo schema không? | Reader chấp nhận v1/v2 và tạo model chuẩn |
| **Producer mới vẫn ghi version cũ** | Có duy trì hợp đồng với consumer chưa nâng cấp không? | Code mới thực thi logic mới nhưng ghi sự kiện v1 |
| **Truy cập bản ghi lịch sử** | Reader hiện hành có giải mã đúng dữ liệu nhiều năm tuổi? | Replay cả v1 và v2 không lấy `appVersion` để đoán |

Thuật ngữ **backward** và **forward compatibility** đôi khi được diễn đạt từ các góc nhìn khác nhau trong tài liệu công nghệ; khi thiết kế giao thức, nên luôn ghi **`reader X` đọc `writer Y`** bằng một ma trận cụ thể, tránh hiểu nhầm.

Ví dụ ma trận công bố:

| Reader | Writer v1 | Writer v2 |
| --- | --- | --- |
| Reader v1 chỉ hiểu v1 | PASS | FAIL |
| Reader v2 có bộ giải mã v1/v2 | PASS | PASS |

Nếu consumer cũ không thể đọc v2, **không đổi writer sang v2 trước khi consumer đó được nâng cấp hoặc ngừng phụ thuộc**. Việc producer và consumer có cùng bản phát hành source code không phải điều kiện bắt buộc; quan trọng là khả năng đọc/ghi theo hợp đồng.

## 6. Phân loại thay đổi schema theo mức rủi ro

| Thay đổi | Có thể tương thích trong điều kiện nào? | Nguy cơ phá vỡ |
| --- | --- | --- |
| Thêm trường tùy chọn | Reader cũ được phép bỏ qua trường lạ | Reader strict từ chối; ý nghĩa nghiệp vụ vẫn có thể thay đổi |
| Thêm trường bắt buộc | Writer cũ có giá trị hợp lệ hoặc reader mới có quy tắc thiếu rõ ràng | Dữ liệu cũ thiếu field, không thể tự suy ra |
| Đổi tên trường | Có alias/migration được chỉ định | Reader cũ không tìm thấy trường cũ |
| Đổi `int` thành `long` | Cùng ý nghĩa, có giới hạn miền chung và codec hỗ trợ | Giá trị mới vượt phạm vi phía cũ |
| Đổi `number` thành chuỗi decimal | Reader được cập nhật tương ứng | Thư viện cũ vẫn chờ JSON number |
| Đổi đơn vị giây sang mili giây | Có phép chuyển chính xác và version rõ | Cùng con số bị diễn giải sai hệ số 1.000 |
| Đổi missing/`null` | Hai trạng thái được định nghĩa tương đương một cách tường minh | PATCH/audit mất phân biệt “không gửi” và “xóa” |
| Đổi enum | Reader cũ có nhánh unknown được thiết kế | Giá trị enum mới làm xử lý sai hoặc văng lỗi |
| Đổi thứ tự field trong JSON object | Phần mềm chỉ dựa vào khóa, không dựa vào byte serialization | Chữ ký byte hoặc hợp đồng canonical JSON có thể bị ảnh hưởng |
| Bỏ field | Mọi reader còn hoạt động đã ngừng dùng | Consumer cũ phụ thuộc field sẽ lỗi |
| Đổi ý nghĩa field nhưng giữ tên/kiểu | Hầu như luôn cần hợp đồng mới hoặc migration minh bạch | **Sai ngữ nghĩa không gây lỗi parse** |

Một thay đổi “thêm trường tùy chọn” cũng không tự động an toàn. Nếu một reader v1 dùng **strict schema** và từ chối field không biết, v2 thêm field có thể phá tương thích; nếu field mới điều khiển quyền truy cập hoặc kết quả tính, reader cũ **bỏ qua** nó có thể còn nguy hiểm hơn. Đánh giá cả **cú pháp, ngữ nghĩa và bảo mật**, không chỉ kiểm tra parser có chạy hay không.

## 7. Một sự kiện, hai schema, một biểu diễn chuẩn nội bộ

Ta mô hình hóa dữ liệu hoạt động học tập:

**Schema v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "EV-1001",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationSeconds": 3,
  "occurredAt": "2025-06-15T10:20:30.000Z"
}
```

**Schema v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "EV-1002",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationMs": "1500",
  "clientType": "mobile",
  "occurredAt": "2025-06-15T10:20:33.000Z"
}
```

Quy tắc:

1. `eventId`, `studentId`, `courseId` là **ID**, không phải số. Chúng có dạng `[A-Z][A-Z0-9-]{0,31}`.
2. `occurredAt` là **instant UTC canonical** `YYYY-MM-DDTHH:mm:ss.sssZ`; không lấy thời gian đọc/replay để thay thời gian sự kiện.
3. v1: `durationSeconds` là số nguyên an toàn từ **0 tới 86.400**.
4. v2: `durationMs` là **chuỗi số nguyên thập phân canonical**, từ **0 tới 86.400.000**. Số mili giây có thể không chia hết cho 1.000.
5. v2 có `clientType` là `"unknown"`, `"web"` hoặc `"mobile"`. v1 **không thu thập trường này**; khi chuyển v1 lên biểu diễn chuẩn, dùng `"unknown"` với nghĩa **“không biết”**, tuyệt đối không tự đoán là `"web"`.
6. Cả hai schema **từ chối trường lạ** trong ví dụ này. Trong giao thức khác, có thể có chính sách cho phép trường lạ, nhưng phải được công bố và kiểm thử.

Biểu diễn chuẩn trong bộ nhớ:

```ts
type ClientType = "unknown" | "web" | "mobile";

type SessionEvent = Readonly<{
  eventId: string;
  studentId: string;
  courseId: string;
  durationMs: bigint;
  occurredAtEpochMs: number;
  clientType: ClientType;
  sourceSchemaVersion: 1 | 2;
}>;
```

`sourceSchemaVersion` lưu **thông tin nguồn gốc**, còn `durationMs` là **đơn vị chuẩn để tính toán**. Khi ứng dụng mới tiếp nhận một sự kiện v1, nó không sửa vĩnh viễn bản ghi gốc; nó tạo một giá trị miền có kiểu thống nhất phục vụ thuật toán. Đây là **upcast khi đọc**, không phải migration dữ liệu trên đĩa.

## 8. TypeScript/Node.js: giải mã và upcast có hợp đồng

Ví dụ này phù hợp **Node.js 20+ và TypeScript**. Các hàm xử lý một JSON event hoàn chỉnh, không tự mở file hoặc dùng database. Lớp ngoài phải tách bản ghi và giới hạn byte trước khi gọi codec; ví dụ vẫn tự kiểm tra giới hạn để không nhận object JSON quá lớn.

### 8.1. Các bộ kiểm tra cơ sở

```ts
type ClientType = "unknown" | "web" | "mobile";

type SessionEvent = Readonly<{
  eventId: string;
  studentId: string;
  courseId: string;
  durationMs: bigint;
  occurredAtEpochMs: number;
  clientType: ClientType;
  sourceSchemaVersion: 1 | 2;
}>;

const MAX_EVENT_JSON_BYTES = 2048;
const MAX_DURATION_SECONDS = 86_400;
const MAX_DURATION_MS = 86_400_000n;
const ID_PATTERN = /^[A-Z][A-Z0-9-]{0,31}$/;
const MS_DECIMAL = /^(0|[1-9][0-9]*)$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;

function hasOwn(object: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(object, key);
}

function requireId(value: unknown, name: string): string {
  if (typeof value !== "string" || !ID_PATTERN.test(value)) {
    throw new TypeError(name + " phải là ID ASCII hợp lệ");
  }
  return value;
}

function requireUTCInstant(value: unknown): number {
  if (typeof value !== "string" || !UTC_MS.test(value)) {
    throw new TypeError("occurredAt phải là UTC ISO có 3 chữ số ms");
  }
  const epochMs = Date.parse(value);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== value) {
    throw new RangeError("occurredAt không phải instant hợp lệ");
  }
  return epochMs;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new TypeError("Event phải là JSON object");
  }
  return value as Record<string, unknown>;
}

function requireExactFields(
  object: Record<string, unknown>,
  fields: readonly string[]
): void {
  const allowed = new Set(fields);
  for (const key of Object.keys(object)) {
    if (!allowed.has(key)) {
      throw new TypeError("Trường không thuộc schema: " + key);
    }
  }
  for (const key of fields) {
    if (!hasOwn(object, key)) {
      throw new TypeError("Thiếu trường: " + key);
    }
  }
}

function requireClientType(value: unknown): ClientType {
  if (value === "unknown" || value === "web" || value === "mobile") {
    return value;
  }
  throw new TypeError("clientType không hợp lệ");
}
```

Điều kiện trong `requireUTCInstant` không chỉ kiểm tra regex: nó parse rồi **round-trip** về dạng UTC canonical. Nhờ vậy ngày không tồn tại, số giây ngoài miền hoặc một chuỗi bị normalize âm thầm sẽ bị từ chối. Hợp đồng v1/v2 của ví dụ đều cố định độ chính xác **mili giây**; nếu nâng tới micro giây trong tương lai cần codec/version mới, không nên nhét im lặng vào `Date`.

`requireExactFields` cố ý yêu cầu **đúng tập trường** của mỗi schema. Một hệ thống muốn hỗ trợ unknown optional fields có thể điều chỉnh, nhưng không nên dùng một tập field chung rồi coi field v1/v2 nào thiếu cũng tự động là giá trị mặc định.

### 8.2. Phân nhánh schema và tạo giá trị chuẩn

```ts
function decodeSessionEvent(json: string): SessionEvent {
  if (typeof json !== "string" ||
      Buffer.byteLength(json, "utf8") > MAX_EVENT_JSON_BYTES) {
    throw new RangeError("JSON event quá lớn hoặc sai kiểu");
  }

  let raw: unknown;
  try {
    raw = JSON.parse(json) as unknown;
  } catch {
    throw new SyntaxError("JSON event không hợp lệ");
  }
  const data = asRecord(raw);
  const version = data.schemaVersion;
  if (version !== 1 && version !== 2) {
    throw new RangeError("schemaVersion không được hỗ trợ");
  }

  const commonFields = [
    "schemaVersion", "eventId", "studentId",
    "courseId", "occurredAt",
  ] as const;

  requireExactFields(
    data,
    version === 1
      ? [...commonFields, "durationSeconds"]
      : [...commonFields, "durationMs", "clientType"]
  );

  const eventId = requireId(data.eventId, "eventId");
  const studentId = requireId(data.studentId, "studentId");
  const courseId = requireId(data.courseId, "courseId");
  const occurredAtEpochMs = requireUTCInstant(data.occurredAt);

  if (version === 1) {
    const seconds = data.durationSeconds;
    if (typeof seconds !== "number" ||
        !Number.isSafeInteger(seconds) ||
        seconds < 0 ||
        seconds > MAX_DURATION_SECONDS) {
      throw new RangeError("durationSeconds v1 không hợp lệ");
    }
    return Object.freeze({
      eventId, studentId, courseId, occurredAtEpochMs,
      durationMs: BigInt(seconds) * 1000n,
      clientType: "unknown" as const,
      sourceSchemaVersion: 1 as const,
    });
  }

  const millis = data.durationMs;
  if (typeof millis !== "string" ||
      millis.length > 8 ||
      !MS_DECIMAL.test(millis)) {
    throw new TypeError("durationMs v2 phải là chuỗi số nguyên chuẩn");
  }
  const durationMs = BigInt(millis);
  if (durationMs > MAX_DURATION_MS) {
    throw new RangeError("durationMs v2 vượt miền");
  }
  return Object.freeze({
    eventId, studentId, courseId, occurredAtEpochMs,
    durationMs,
    clientType: requireClientType(data.clientType),
    sourceSchemaVersion: 2 as const,
  });
}
```

**Giải thích phép chuyển:**

- Với v1, `BigInt(seconds) * 1000n` là phép đổi đơn vị **chính xác**, không dùng `number` qua một phép nhân lớn không được kiểm tra.
- V1 không chứa `clientType`: `"unknown"` là **sự thật “chưa từng ghi nhận”**, không phải giá trị tưởng tượng. Nếu nghiệp vụ yêu cầu biết `web/mobile`, bản ghi cũ không đáp ứng, cần từ chối phép tính hoặc báo dữ liệu không đủ.
- Với v2, chuỗi `"1500"` chuyển thành `1500n`, giữ độ chính xác mili giây.
- `sourceSchemaVersion` là **provenance** của bản ghi đã đọc. Nó không phải số phiên bản mã nguồn, không phải phiên bản thuật toán và không quyết định thứ tự thời gian của sự kiện.

Nếu một bản tin không có `schemaVersion`, codec **không đoán từ tên field**. Một định dạng cũ thiếu version vẫn có thể được hỗ trợ thông qua metadata của **nguồn dữ liệu đã biết**, nhưng đó phải là một quy tắc migration có bằng chứng (ví dụ tệp từ kho lưu trữ được ghi rõ định dạng v1), không phải phỏng đoán trên dữ liệu tùy ý.

## 9. Ghi v2 và từ chối downgrade mất dữ liệu

Sau khi có mô hình nội bộ, producer mới có thể tạo sự kiện schema v2. Bộ mã hóa phải **kiểm tra lại hợp đồng ở runtime** trước khi xuất; TypeScript annotation không tự validate một object được đưa từ nguồn bên ngoài.

```ts
function checkedDomain(event: SessionEvent): void {
  requireId(event.eventId, "eventId");
  requireId(event.studentId, "studentId");
  requireId(event.courseId, "courseId");
  if (typeof event.durationMs !== "bigint" ||
      event.durationMs < 0n ||
      event.durationMs > MAX_DURATION_MS) {
    throw new RangeError("durationMs ngoài miền");
  }
  requireClientType(event.clientType);
  if (typeof event.occurredAtEpochMs !== "number" ||
      !Number.isSafeInteger(event.occurredAtEpochMs)) {
    throw new RangeError("occurredAtEpochMs phải là số nguyên an toàn");
  }
  const date = new Date(event.occurredAtEpochMs);
  if (!Number.isFinite(date.getTime())) {
    throw new RangeError("occurredAtEpochMs ngoài miền Date");
  }
  requireUTCInstant(date.toISOString());
}

function encodeSessionV2(event: SessionEvent): string {
  checkedDomain(event);
  const wire = {
    schemaVersion: 2,
    eventId: event.eventId,
    studentId: event.studentId,
    courseId: event.courseId,
    durationMs: event.durationMs.toString(),
    clientType: event.clientType,
    occurredAt: new Date(event.occurredAtEpochMs).toISOString(),
  };
  return JSON.stringify(wire);
}

function encodeSessionV1Lossless(event: SessionEvent): string {
  checkedDomain(event);
  if (event.durationMs % 1000n !== 0n) {
    throw new Error("Không thể ghi giây mà giữ chính xác mili giây");
  }
  if (event.clientType !== "unknown") {
    throw new Error("Schema v1 không bảo toàn clientType đã biết");
  }
  const seconds = event.durationMs / 1000n;
  if (seconds > BigInt(MAX_DURATION_SECONDS)) {
    throw new RangeError("durationSeconds ngoài miền v1");
  }
  return JSON.stringify({
    schemaVersion: 1,
    eventId: event.eventId,
    studentId: event.studentId,
    courseId: event.courseId,
    durationSeconds: Number(seconds),
    occurredAt: new Date(event.occurredAtEpochMs).toISOString(),
  });
}
```

`encodeSessionV1Lossless` chỉ cho phép **downgrade thực sự bảo toàn các giá trị nghiệp vụ mà ví dụ đã xác định**. Với `durationMs = 1500n`, không thể diễn đạt đúng bằng số giây nguyên v1. Với `clientType = "mobile"`, v1 không có trường tương ứng; lặng lẽ bỏ thông tin này là **mất dữ liệu**. Trong một sản phẩm thực tế, có thể có chế độ chuyển đổi **lossy** vì yêu cầu tích hợp, nhưng nó phải được đặt tên và công bố rõ, kèm chính sách làm tròn hoặc bỏ field được chấp thuận; không gọi đó là chuyển đổi không mất thông tin.

**Lưu ý về timestamp:** ở phạm vi ví dụ, `checkedDomain` kiểm tra kiểu number, miền số nguyên an toàn và miền `Date` trước khi chuẩn hóa về ISO UTC bốn chữ số. Mỗi phần tử dữ liệu được xác thực **trước khi mã hóa**, thay vì để `new Date(...)` âm thầm chuyển một giá trị phân số mili giây thành giá trị nguyên hoặc chỉ dựa vào lỗi phát sinh từ `toISOString()`.

## 10. Kiểm thử: hai version, một phép tính

Một bộ kiểm thử hợp đồng có thể kiểm tra **khả năng đọc** và **khả năng không đánh mất ngữ nghĩa**:

```ts
function assert(ok: boolean, reason: string): void {
  if (!ok) throw new Error(reason);
}

const v1 =
  '{"schemaVersion":1,"eventId":"EV-1001",' +
  '"studentId":"ST-01","courseId":"CO-01",' +
  '"durationSeconds":3,' +
  '"occurredAt":"2025-06-15T10:20:30.000Z"}';

const v2 =
  '{"schemaVersion":2,"eventId":"EV-1002",' +
  '"studentId":"ST-01","courseId":"CO-01",' +
  '"durationMs":"1500","clientType":"mobile",' +
  '"occurredAt":"2025-06-15T10:20:33.000Z"}';

const oldEvent = decodeSessionEvent(v1);
const newEvent = decodeSessionEvent(v2);

assert(oldEvent.durationMs === 3000n, "Sai đơn vị v1");
assert(oldEvent.clientType === "unknown", "Không được đoán client");
assert(oldEvent.sourceSchemaVersion === 1, "Mất provenance v1");
assert(newEvent.durationMs === 1500n, "Sai độ chính xác v2");
assert(newEvent.sourceSchemaVersion === 2, "Mất provenance v2");

const totalMs = oldEvent.durationMs + newEvent.durationMs;
assert(totalMs === 4500n, "Tổng hai version phải cùng đơn vị");

const oldAsV2 = decodeSessionEvent(encodeSessionV2(oldEvent));
assert(oldAsV2.durationMs === 3000n, "Upcast v1 → v2 sai số");
assert(oldAsV2.clientType === "unknown", "Upcast bịa client");

const roundtripV1 =
  decodeSessionEvent(encodeSessionV1Lossless(oldEvent));
assert(roundtripV1.durationMs === oldEvent.durationMs,
       "V1 round-trip phải chính xác");

let rejectedDowngrade = false;
try {
  encodeSessionV1Lossless(newEvent);
} catch {
  rejectedDowngrade = true;
}
assert(rejectedDowngrade, "Phải chặn downgrade mất dữ liệu");
```

Khi chuyển `oldEvent` thành wire v2, `sourceSchemaVersion` trong **dữ liệu miền mới đọc lại** sẽ là `2` — vì bản tin mới đang theo schema v2. Nếu cần giữ **dấu vết ban đầu của sự kiện v1** xuyên qua việc ghi lại dữ liệu, phải lưu provenance ở metadata riêng như `originalSchemaVersion`/migration audit, chứ không kỳ vọng một field không có trong schema v2 được bảo toàn một cách thần kỳ. `eventId` vẫn giữ nguyên để kiểm tra idempotency, không tạo ID mới chỉ vì đổi format.

## 11. Không phải mọi schema cũ đều upcast chính xác được

Ví dụ v1 → v2 ở trên có quy tắc đổi giây thành mili giây **không làm mất thông tin**: mỗi số giây nguyên ánh xạ tới đúng một số mili giây. Nhưng chiều ngược lại không đúng với mọi bản ghi v2.

Những trường hợp khó hơn:

| Thay đổi | Có chuyển được không? | Hành động đúng |
| --- | --- | --- |
| `durationSeconds=3` → `durationMs="3000"` | Có, chính xác | Nhân 1.000 với kiểm tra miền |
| `durationMs="1500"` → giây nguyên | Không chính xác | Từ chối hoặc dùng chính sách làm tròn có công bố |
| v1 không có client type → v2 bắt buộc | Có nếu v2 có trạng thái `unknown` đúng ngữ nghĩa | Ghi `unknown`; không tự điền `web` |
| v1 thiếu `currency` của giao dịch | Không thể đoán nếu hệ thống bán đa tiền tệ | Tra nguồn có thẩm quyền hoặc đánh dấu `unresolved` |
| v1 dùng timestamp không offset | Không tự xác định instant | Cần timezone/source metadata và quy tắc DST |
| v1 chỉ giữ ngày, v2 yêu cầu thời điểm | Không thể suy ra chính xác thời điểm | Không đặt bừa 00:00 UTC làm thời điểm thật |
| ID được tái cấp theo vòng đời nhưng v2 cần thế hệ | Không thể tự suy ra generation | Thêm mapping/metadata lịch sử hoặc từ chối |

Khi có thông tin không thể khôi phục, một hệ thống đáng tin cậy cần **thể hiện sự không chắc chắn bằng dữ liệu**: `unknown`, `unresolved`, `optional` hay một trạng thái lỗi có cấu trúc. Việc “cho qua” bằng một giá trị mặc định ngụy tạo có thể khiến downstream tin rằng dữ liệu đã được quan sát thực tế.

## 12. Hai kiểu chuyển đổi: upcast khi đọc và migration khi ghi lại

**Upcasting khi đọc:** giữ byte/bản ghi cũ nguyên trạng, chọn codec v1/v2 tương ứng rồi chuyển ra model nội bộ. Cách này thích hợp cho event log append-only, dữ liệu lịch sử lớn và các hệ thống thường xuyên đọc lại bản ghi cũ.

**Migration vật lý:** đọc và xác thực dữ liệu cũ, tạo biểu diễn mới rồi **ghi lại** file, bảng, index hoặc snapshot theo một quy trình có checkpoint và khả năng rollback. Cách này có thể đơn giản hóa đường đọc về lâu dài, nhưng tiêu tốn I/O, dung lượng tạm và mang rủi ro thất bại giữa chừng.

| Yếu tố | Upcast khi đọc | Migration vật lý |
| --- | --- | --- |
| Dữ liệu lưu trữ ban đầu | Giữ nguyên | Có thể ghi lại/cấp nguồn mới |
| Chi phí đọc mỗi lần | Có chi phí chọn decoder/chuyển đổi | Có thể giảm sau khi hoàn tất migration |
| Chi phí một lần | Nhỏ, trừ khi đọc lại rất nhiều | Có thể lớn theo lượng dữ liệu |
| Truy xuất bản gốc | Dễ nếu lưu bản gốc | Cần chính sách backup/audit |
| Rollback | Đổi phiên bản reader nếu còn hỗ trợ | Cần nguồn cũ, snapshot hoặc migration đảo an toàn |
| Nguy cơ mất ngữ nghĩa | Codec sai hoặc default không hợp lệ | Có thêm nguy cơ ghi thiếu, duplicate, cutover sai |
| Phù hợp | Event sourcing, log lịch sử, reader đa phiên bản | Chuẩn hóa kho lâu dài, bỏ nợ tương thích |

Không phải lúc nào cũng nên migrate toàn bộ dữ liệu ngay khi code mới phát hành. Nếu 99% dữ liệu lịch sử không bao giờ được truy cập, việc rewrite hàng petabyte chỉ để “mọi file cùng version” có thể là quyết định rất đắt. Nhưng nếu mỗi truy vấn nóng phải giải mã lại hàng triệu bản ghi cũ, một migration **đo lường được hiệu quả** có thể đáng giá.

## 13. Triển khai cuốn chiếu: expand → migrate → contract

Trong hệ thống nhiều dịch vụ hoặc nhiều pod, không thể giả định tất cả producer/consumer đổi phiên bản cùng một mili giây. Một trình tự an toàn thường là:

```mermaid
flowchart TD
    A["Hiện tại: Writer v1, Reader v1"] --> B["Expand: phát hành reader hỗ trợ v1 và v2"]
    B --> C["Kiểm tra tất cả consumer, job và công cụ đọc lịch sử"]
    C --> D["Switch writer: bắt đầu phát v2 khi đã an toàn"]
    D --> E["Migrate dữ liệu lưu trữ nếu có nhu cầu"]
    E --> F["Contract: bỏ v1 khi chính sách lưu trữ cho phép"]
```

**Pha expand:** cập nhật reader **trước** khi chuyển writer. Các reader mới phải đọc chính xác v1 và v2; cần kiểm tra cả batch job, dashboard, công cụ kiểm toán, consumer không chạy thường xuyên và các phiên bản có thể khôi phục sau sự cố.

**Pha switch writer:** chỉ khi năng lực đọc v2 của tất cả consumer liên quan được xác nhận, producer mới bắt đầu phát v2. Writer có thể chạy code mới nhưng **tiếp tục ghi v1** trong thời gian chờ; đây không phải lỗi phiên bản.

**Pha migrate:** nếu cần, chuyển những bản ghi/tệp cũ sang schema mới qua pipeline có kiểm tra và khả năng tiếp tục. Đối với log append-only, có thể giữ sự kiện v1 bất biến và để reader upcast khi replay.

**Pha contract:** xóa hỗ trợ v1 **chỉ khi** không còn nguồn, bản sao lưu, hợp đồng đối tác hoặc kịch bản rollback nào cần đọc v1. Chỉ vì không thấy sự kiện v1 trong ngày hôm qua không đủ để chứng minh có thể bỏ bộ giải mã lịch sử.

### Dual-write không phải bước bắt buộc

Ghi **cả v1 lẫn v2** vào cùng một luồng có thể khiến consumer tính cùng một sự kiện **hai lần** nếu không có định danh và quy tắc dedup. Nếu buộc dual-publish, hãy tách topic/endpoint hoặc định nghĩa một nhóm message cùng `eventId`, đồng thời kiểm tra idempotency và chính sách ưu tiên bản nào. Trong nhiều hệ thống, **dual-read + đổi writer sau khi reader đã sẵn sàng** đơn giản và an toàn hơn.

## 14. Migration theo lô phải có tính tiếp tục và idempotency

Với một dataset lớn, thao tác `read all → convert all → overwrite` có thể vượt RAM và để lại trạng thái dở dang. Một pipeline phù hợp:

```text
Nguồn phiên bản cố định
   → đọc từng batch có giới hạn
   → kiểm tra schema gốc
   → chuyển theo quy tắc đã chọn
   → kiểm tra schema đích
   → ghi đích tạm / staging
   → đối soát số lượng, khóa, checksum, tổng logic
   → commit/cutover có kiểm soát
```

Các thuộc tính quan trọng:

1. **Nguồn cố định:** gắn `sourceRevision`, snapshot hoặc watermark; không vừa migrate vừa đọc nguồn thay đổi mà không có chiến lược CDC/đồng bộ.
2. **Checkpoint có danh tính:** `migrationId`, `sourceVersion`, `partitionId`, `lastCommittedKey/offset`. Một offset chỉ có ý nghĩa với đúng nguồn và thứ tự đã xác định.
3. **Idempotency:** xử lý lại cùng bản ghi/batch không tạo thêm sự kiện nghiệp vụ hoặc cộng đôi số liệu; ghi theo khóa ổn định có phiên bản.
4. **Đối soát:** tổng số bản ghi, số bản ghi lỗi, độ phủ ID, ranh giới thời gian và các phép tổng có nghĩa phải được kiểm tra theo quy tắc đổi đơn vị.
5. **Đầu ra chưa công bố:** bản ghi đã convert nhưng chưa xác nhận hoàn tất không được làm người đọc tưởng toàn bộ dataset đã sang schema v2.
6. **Rollback:** có bản gốc hoặc backup và quy trình quay lại cả writer/reader/schema; không tuyên bố một migration là đảo ngược được nếu đã mất thông tin.
7. **Giới hạn tài nguyên:** đặt `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, số key aggregate, tệp tạm và ngân sách I/O.

Nếu dùng database, chiến lược `expand → backfill → switch reads → stop old writes → contract` thường phù hợp hơn đổi cột bất ngờ trong một bước. Chi tiết atomicity, lock, transaction isolation và rollback phụ thuộc hệ quản trị; code migration phải dựa vào hợp đồng của nền tảng cụ thể.

## 15. Khi dữ liệu mới đến trong lúc đang migrate

Giả sử kho `events` chứa v1 trong khi producer đã bắt đầu ghi v2. Migration có thể phải xử lý đồng thời hai việc:

- **Backfill:** chuyển dữ liệu lịch sử v1 đã có.
- **Catch-up:** tiếp nhận các bản ghi mới hoặc thay đổi xuất hiện sau snapshot khởi đầu.

Cần xác định **ranh giới nhất quán** (snapshot revision, log sequence, watermark) để không bỏ sót bản ghi nằm giữa lần quét cuối của backfill và thời điểm bật reader mới. Với event append-only, nếu đọc đúng từ offset sau snapshot và hợp nhất theo `eventId`/partition theo hợp đồng, hệ thống có thể chuyển sang nguồn mới an toàn hơn.

Đối với dữ liệu có thể cập nhật, phải xét cả **thứ tự và phiên bản bản ghi**: một phép backfill chậm không được ghi đè bản đã được cập nhật mới hơn bởi CDC hoặc writer mới. Có thể dùng optimistic concurrency, version check hoặc phép upsert có điều kiện; tuyệt đối không lấy “tệp nào ghi cuối” làm bằng chứng bản ghi đúng nhất nếu không có quy tắc.

## 16. Rollback phần mềm không phải rollback định dạng dữ liệu

Một kịch bản nguy hiểm:

```text
Thứ Hai: app mới đọc v1/v2 và bắt đầu ghi v2.
Thứ Ba: phát hiện bug, rollback app về bản chỉ đọc v1.
Kết quả: app rollback không thể đọc sự kiện v2 vừa được ghi.
```

Muốn có **rollback-safe rollout**, có thể:

- Giữ phiên bản reader tương thích v1/v2 trong bản rollback ứng viên.
- Chậm chuyển writer sang v2 cho tới khi phương án rollback đã sẵn sàng.
- Có adapter/consumer độc lập đọc v2 và xuất một dạng mà app cũ hiểu được **chỉ khi chuyển đổi là hợp lệ**.
- Giữ log/snapshot gốc để có đường tái tạo nếu migration vật lý thất bại.

Không được tuyên bố rollback an toàn chỉ vì có thể triển khai lại một image cũ. Khi dữ liệu đã ghi v2 có ý nghĩa mới, **code cũ có thể không hiểu nó**, và downgrade đôi khi làm mất dữ liệu không thể phục hồi.

## 17. Schema version ảnh hưởng snapshot, cache và kết quả dẫn xuất

Trong thiết kế hướng dữ liệu, một dataset có thể được chuẩn hóa thành projection cho nhiều tác vụ:

```text
Raw event v1/v2
    │ decode + upcast
    ▼
SessionEvent (ms, clientType, eventId)
    │ projection theo công việc
    ├── Tổng thời lượng theo khóa học
    ├── Thống kê theo clientType
    └── Phát hiện sự kiện bất thường
```

Một cache của những kết quả đó không chỉ phụ thuộc schema:

| Metadata | Vì sao cần? |
| --- | --- |
| `schemaVersion` của dữ liệu nguồn | Giải mã đúng kiểu và đơn vị, biết phép upcast nào đã áp dụng |
| `sourceRevision` / snapshot | Xác định **dữ liệu ở thời điểm nào** |
| `projectionVersion` | Phép biến đổi/kết quả dẫn xuất có hợp đồng nào |
| `ruleVersion` nếu có | Quy tắc nghiệp vụ được áp dụng khi tính |
| `cacheFormatVersion` nếu cache lưu byte | Đọc lại cache theo đúng format, tránh đưa dữ liệu cũ vào codec mới |

Ví dụ hai bản `SessionEvent` cùng `schemaVersion = 2` nhưng đến từ hai ngày khác nhau không phải cùng **dataset revision**. Ngược lại, cùng tập dữ liệu lịch sử có thể được đọc bằng codec mới rồi tạo projection khác vì sửa quy tắc tính. Cache key chỉ dùng `schemaVersion` có thể gây phục vụ **kết quả cũ** dù dữ liệu hoặc thuật toán đã thay đổi.

Nếu dữ liệu được chia sẻ qua nhiều worker, phải công bố snapshot có **quyền sở hữu và vòng đời** rõ: upcast chỉ tạo object mới không tự đóng băng những buffer khác; immutable snapshot phải được bảo vệ khỏi mutation ngoài ý muốn.

## 18. Data-oriented pipeline: tách phần chuyển schema khỏi vòng lặp nóng

Một hệ thống tối ưu cache và SIMD không nên liên tục kiểm tra `if (schemaVersion === 1)` rồi đổi đơn vị bên trong mỗi phép cộng nóng. Tốt hơn là **giải mã và chuẩn hóa tại biên**, sau đó xử lý một dạng thống nhất:

```mermaid
flowchart LR
    A["Event v1 / v2<br/>log, file, API"] --> B["Validate schema + upcast"]
    B --> C["Bản ghi chuẩn<br/>durationMs: bigint"]
    C --> D["Dựng batch / cột số"]
    D --> E["Vòng tính theo lô"]
    E --> F["Kết quả có metadata version"]
```

Với ví dụ, `durationMs: bigint` cho phép tổng thời lượng chính xác. Nếu miền luôn thuộc signed 64 bit và dữ liệu được validate, một batch có thể dùng `BigInt64Array` khi phù hợp:

```ts
function toDurationColumn(
  events: readonly SessionEvent[]
): BigInt64Array {
  const column = new BigInt64Array(events.length);
  for (let i = 0; i < events.length; i++) {
    const duration = events[i].durationMs;
    if (duration < 0n || duration > MAX_DURATION_MS) {
      throw new RangeError("duration ngoài miền khi dựng cột");
    }
    column[i] = duration;
  }
  return column;
}
```

`BigInt64Array` chỉ giữ số nguyên 64 bit theo ngữ nghĩa typed array; nếu giá trị vượt miền khi ghi, việc chuyển đổi có thể làm mất thông tin theo quy tắc của loại typed array, nên **validate trước** như ví dụ. Phép **tổng của hàng triệu giá trị int64** còn có thể vượt int64: dùng `bigint` cho accumulator nếu hợp đồng yêu cầu chính xác, thay vì tự đưa toàn bộ phép reduction vào số 64 bit có thể tràn.

**SIMD:** dù một cột số đồng nhất tạo điều kiện tốt cho xử lý theo lô, không thể mặc định `BigInt64Array` sẽ được JIT vector hóa. Nếu định chuyển sang `Float64Array`, phải chứng minh miền số nguyên an toàn và sai số cho phép. **Không đánh đổi tính đúng của dữ liệu lịch sử lấy thông lượng giả định.**

**ECS:** nếu session/event được biểu diễn bằng các component theo cột hoặc một bảng archetype, các cột phải cùng hàng và cùng snapshot. Đổi schema không được làm mất ánh xạ `eventId → row`, cũng không được dùng một row index cũ sau swap-remove/migration cấu trúc.

## 19. Registry, schema ID và hợp đồng xuyên ngôn ngữ

Khi có nhiều dịch vụ và ngôn ngữ, việc mỗi nơi tự diễn giải version dễ gây lệch nhau. Một **schema registry** hoặc kho hợp đồng tập trung có thể quản lý:

- Định danh **`schemaId`** cho từng loại dữ liệu.
- Những revision schema được công bố và quan hệ tương thích được phép.
- Quy tắc dành cho field mới, field đã ngừng dùng, enum, dữ liệu không biết.
- Bộ test vector hoặc contract test được chia sẻ giữa producer và consumer.
- Thông tin codec/schema fingerprint nếu dùng định dạng nhị phân.

Trong **Protocol Buffers**, ví dụ, số field (*field number*) là phần quan trọng của wire compatibility; không thể tự ý tái sử dụng field number của một field đã xóa cho ý nghĩa khác. Trong **Avro**, writer schema và reader schema có cơ chế resolution theo quy tắc của định dạng. Với JSON tự thiết kế, bạn phải **tự định nghĩa các quy tắc tương đương**; chỉ có `schemaVersion` không đủ để tự sinh migration an toàn.

Một bộ contract test hữu ích nên chạy **cả dữ liệu do producer cũ tạo** qua reader mới, và dữ liệu producer mới qua các reader vẫn còn hoạt động. Khi dùng code generation hoặc thư viện schema, vẫn phải kiểm tra **ngữ nghĩa** đổi đơn vị, giá trị mặc định và quy tắc thời gian — compiler schema không tự hiểu nghiệp vụ.

## 20. Kiểm thử tiến hóa schema và tính đúng khi replay

| Tình huống | Kỳ vọng |
| --- | --- |
| Reader hiện hành nhận v1 hợp lệ | Đổi giây sang ms chính xác, `clientType="unknown"` |
| Reader nhận v2 hợp lệ | Giữ được mili giây không chia hết 1.000 và client type |
| JSON thiếu `schemaVersion` | Từ chối hoặc chỉ dùng nguồn có metadata schema đã xác thực |
| Version `0`, `3`, chuỗi `"2"` | Từ chối theo hợp đồng ví dụ |
| Field thừa hoặc thiếu | Từ chối vì mỗi version có đúng tập field |
| V1 `durationSeconds` âm, lẻ, quá 86.400 | Từ chối |
| V2 `durationMs` có dấu `+`, số 0 đầu, JSON number hoặc vượt miền | Từ chối |
| Thời điểm UTC không tồn tại hoặc format sai | Từ chối, không tự lấy thời gian xử lý |
| V1 chuyển sang V2 rồi đọc lại | Giữ ID, thời điểm, duration và client unknown |
| V2 có `1500 ms` bị yêu cầu ghi V1 | Từ chối downgrade không chính xác |
| V2 có client type đã biết bị yêu cầu ghi V1 | Từ chối vì mất thông tin |
| Replay cùng `eventId` qua hai lần đọc | Consumer không đếm hai lần nếu hợp đồng cần exactly-once effect |
| Bộ giải mã mới đọc tệp lịch sử và snapshot cũ | Dùng đúng schema/version của từng nguồn |
| Migration bị dừng ở 60% | Có thể tiếp tục/rollback, không công bố đích dở dang |
| Thống kê cũ và mới sau chuyển đổi | Đối soát theo **cùng đơn vị ms**; các tổng có ý nghĩa phải bằng nhau |

Ngoài unit test của codec, cần **golden files** chứa byte bản tin v1/v2 thực tế, test end-to-end theo `reader X × writer Y`, test backfill trên một tập dữ liệu đại diện và test rollback ứng viên. Đối với phiên bản chạy lâu dài, có thể dùng test tính chất để sinh nhiều thời lượng/ID/thời điểm ở biên và khẳng định `decode(encode(value))` giữ những trường được hợp đồng bảo toàn.

### Cẩn trọng với duplicate JSON keys

`JSON.parse` không cung cấp cơ chế phát hiện khóa JSON trùng ở cấp token theo mặc định. Một chuỗi có hai lần `"schemaVersion"` có thể bị parse theo giá trị cuối, khiến bộ giải mã không thấy sự nhập nhằng ban đầu. Nếu yêu cầu ký byte, audit hoặc strict canonicalization, phải sử dụng **parser/token validator phát hiện duplicate keys** ở lớp trước. Việc lọc `Object.keys` sau `JSON.parse` không giải quyết vấn đề đó.

## 21. Các lỗi thiết kế thường gặp

1. **Dùng `appVersion` để suy schema của mọi bản ghi:** dữ liệu cũ không đổi theo việc deploy code mới.
2. **Gắn schema version cho cả hệ thống mà không định danh loại dữ liệu:** version 2 của `learning.session` không phải version 2 của `user.profile`.
3. **Đổi đơn vị nhưng giữ cùng tên và kiểu field:** parser thành công nhưng phép tính sai hệ số.
4. **Thêm field bắt buộc mà không có quy tắc cho dữ liệu cũ:** upcaster buộc phải bịa giá trị.
5. **Dùng default mang vẻ hợp lệ để thay thông tin không biết:** mất dấu vết rằng v1 không từng thu thập giá trị đó.
6. **Chỉ kiểm tra tương thích cú pháp:** không kiểm tra miền, đơn vị, enum hoặc quyền truy cập.
7. **Thay writer trước khi nâng consumer:** consumer cũ không đọc được bản tin mới.
8. **Dual-write không có idempotency:** cùng sự kiện có thể bị tính hai lần.
9. **Tự động downgrade mà không kiểm tra mất thông tin:** v2 mili giây có thể không chuyển về giây nguyên.
10. **Rollback image cũ sau khi đã viết schema mới:** code cũ không hiểu dữ liệu vừa tạo.
11. **Migrate trực tiếp đè bản gốc không checkpoint/đối soát:** khó phục hồi khi lỗi giữa chừng.
12. **Đọc dữ liệu thay đổi trong lúc backfill mà không có revision/watermark:** bỏ sót hoặc ghi đè bản cập nhật mới.
13. **Bỏ bộ giải mã cũ ngay sau cutover:** backup, replay hay job định kỳ vẫn có thể cần đọc dữ liệu v1.
14. **Tưởng cache theo schema version là đủ:** dữ liệu, thuật toán và snapshot còn có revision riêng.
15. **Đưa logic phân nhánh schema vào mọi vòng lặp nóng:** trộn I/O/hợp đồng với phép tính và khó tối ưu locality.
16. **Gán int64 vào typed array mà không validate:** có thể làm mất thông tin theo ngữ nghĩa chuyển kiểu.
17. **Coi thứ tự vật lý của rows/components là ID bền vững:** migration/compaction/swap-remove có thể đổi vị trí.
18. **Tin schema registry tự giải quyết nghiệp vụ:** registry không tự biết currency, DST, null semantics hay quy tắc làm tròn.
19. **Chỉ kiểm thử dữ liệu mới:** khả năng đọc dữ liệu lịch sử mới là phần dễ bị bỏ quên.
20. **Nhầm `sourceSchemaVersion` với provenance vĩnh viễn sau re-encode:** cần audit metadata nếu phải giữ định dạng nguồn ban đầu.

## 22. Bài tập vận dụng

Một hệ thống phân tích học tập có **2 tỷ sự kiện lịch sử**:

- **Schema v1:** `durationSeconds` là số nguyên, không có thông tin thiết bị, thời gian theo UTC.
- **Schema v2:** `durationMs` là chuỗi số nguyên, có `clientType`.
- **Schema v3 dự kiến:** thêm `qualityCode` và thời điểm có độ chính xác micro giây.

Ba dịch vụ đang chạy: **Producer**, **Dashboard** và **Archive Reader**. Một số consumer chỉ chạy mỗi tháng. Hệ thống còn tạo các snapshot tổng thời lượng theo `courseId`, đồng thời dùng mảng số theo cột để xử lý batch.

Hãy thực hiện:

1. Lập bảng tách riêng **app build**, **schema ID/version**, **dataset revision**, **event offset**, **aggregation rule version** và **cache format version**. Cho mỗi loại một ví dụ về thay đổi không làm các loại khác đổi.
2. Vẽ ma trận reader/writer v1/v2/v3 cho Producer, Dashboard và Archive Reader. Nêu chính xác ai đọc được dữ liệu của ai trong từng bước triển khai.
3. Xây hợp đồng v3: `qualityCode` là bắt buộc hay optional? Nếu v1/v2 không có, dùng `unknown`, `null` hay lỗi? Giải thích lý do và ngữ nghĩa.
4. Chọn biểu diễn cho thời điểm micro giây: số nguyên 64 bit, chuỗi ISO có sáu chữ số phần thập phân hoặc một dạng khác; chỉ ra hạn chế của JavaScript `Date` vốn có độ chính xác mili giây.
5. Thiết kế `decodeV1`, `decodeV2`, `decodeV3` và bước chuyển về một mô hình nội bộ. Phân biệt dữ liệu **thiếu mà có thể dùng unknown** với dữ liệu **không thể khôi phục**.
6. Mô tả một trường hợp **downgrade v3 → v1** không thể giữ đúng dữ liệu; hãy làm rõ tại sao phải từ chối hoặc đặt tên quy tắc chuyển đổi có mất thông tin.
7. Xây kế hoạch triển khai `expand → migrate → contract`: thứ tự nâng reader, chuyển writer, xử lý consumer hàng tháng, chính sách bản sao lưu và phương án rollback.
8. Với 2 tỷ sự kiện, đề xuất pipeline backfill **theo lô có backpressure**; đặt `sourceRevision`, checkpoint, version của output, idempotency key và phương pháp đối soát.
9. Nếu producer tiếp tục ghi trong lúc backfill, chọn cơ chế snapshot + catch-up để không bỏ sót sự kiện. Đưa ra test khi backfill và CDC cập nhật cùng ID.
10. Thiết kế cache key cho dashboard để kết quả không bị nhầm khi thay đổi schema, dataset revision hoặc công thức tính.
11. Chọn layout các cột `eventId`, `durationMs`, `occurredAt`, `clientType`, `qualityState` và validity mask; xác định miền số, cùng số hàng/cùng ID, quyền sở hữu và xử lý dữ liệu v1/v2/v3.
12. Thiết kế bộ test golden events, test `reader × writer`, test replay, test rollback và benchmark đọc trực tiếp v1 so với đọc bản đã migrate. Đo cả CPU, allocation, peak memory, I/O và tính đúng của phép tổng.

**Tự kiểm tra:** một thiết kế đúng phải trả lời **“bản ghi này tuân theo schema nào?”** mà không nhìn vào mã nguồn đang chạy, đồng thời trả lời **“dataset này ở revision nào?”** mà không nhầm với schema. Bài toán chỉ hoàn tất khi cả dữ liệu cũ lẫn mới được đọc theo đúng đơn vị, khi consumer cũ không bị phá bất ngờ và khi rollback không dẫn tới việc hiểu sai dữ liệu đã ghi.

**Ghi nhớ:** dữ liệu có vòng đời độc lập với mã nguồn. Hãy **phiên bản hóa hợp đồng dữ liệu** tại ranh giới lưu trữ/truyền nhận, kiểm tra khả năng `reader X` đọc `writer Y`, và chuyển các schema lịch sử về biểu diễn chuẩn **không tự bịa thông tin**. Triển khai reader trước writer, dùng migration có checkpoint/đối soát khi cần, tách schema version khỏi dataset revision và rule version. Khi hợp đồng đã đúng, mới tổ chức dữ liệu theo batch, SoA, ECS hay SIMD để tối ưu hiệu năng mà vẫn bảo toàn ý nghĩa lịch sử.
