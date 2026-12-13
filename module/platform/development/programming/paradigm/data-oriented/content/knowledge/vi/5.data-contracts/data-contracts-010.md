# Lược đồ linh hoạt và nguy cơ đẩy lỗi từ biên dịch sang thời gian chạy

Trong **Data Oriented Programming (DOP)**, dữ liệu thường được biểu diễn tường minh dưới dạng bản ghi, danh sách, bản đồ khóa–giá trị và các cấu trúc đơn giản; các hàm xử lý dữ liệu được tách khỏi phần lưu trữ hay điều phối. Cách làm này giúp chia sẻ một mô hình giữa nhiều phép xử lý và giảm phụ thuộc vào hệ phân cấp lớp. Tuy nhiên, **độ linh hoạt của biểu diễn dữ liệu không tự bảo đảm tính đúng đắn của hợp đồng**. Nếu bỏ các ràng buộc về trường và kiểu mà không thay bằng cơ chế kiểm tra tương xứng, nhiều lỗi từng có thể được phát hiện khi biên dịch sẽ chỉ lộ ra lúc chương trình chạy với dữ liệu thực.

Bài học thuộc chương **Hợp đồng dữ liệu**, tập trung vào lựa chọn một lược đồ đủ linh hoạt để phát triển nhưng vẫn rõ nghĩa, kiểm tra được và an toàn ở ranh giới hệ thống. Mục tiêu là hiểu *lỗi sẽ được phát hiện ở đâu, bởi cơ chế nào* và *ai chịu trách nhiệm khi dữ liệu thay đổi*.

> **Nguyên tắc:** Không có quy tắc “schema càng linh hoạt càng tốt” hoặc “schema càng cứng càng an toàn”. Một phần mềm DOP tốt cho phép dữ liệu thay đổi có kiểm soát, đồng thời đưa các bất biến quan trọng thành hợp đồng được thực thi bằng kiểu tĩnh, xác thực lúc chạy, kiểm tra nghiệp vụ và ràng buộc lưu trữ khi thích hợp.

## 1. “Lược đồ linh hoạt” có thể mang những nghĩa khác nhau

**Lược đồ (schema)** mô tả trường dữ liệu, kiểu, tính bắt buộc, cấu trúc lồng nhau và có thể cả miền giá trị. **Lược đồ linh hoạt (flexible schema)** là thiết kế cho phép một số khác biệt trong những dữ liệu được chấp nhận, ví dụ trường tùy chọn, tập trường mở rộng, nhiều biến thể sự kiện hoặc các phiên bản cùng tồn tại.

Trong thực tế, có ít nhất bốn kiểu linh hoạt thường gặp:

| Cơ chế | Ví dụ | Lợi ích | Rủi ro nếu thiếu quy ước |
|---|---|---|---|
| **Trường tùy chọn** | `score?: number` | Tương thích với nguồn chưa có điểm số | Không phân biệt được “chưa có”, “không áp dụng” và “đã quên gửi”. |
| **Bản đồ trường mở** | `metadata: Record<string, unknown>` | Cho phép nguồn gửi bổ sung thuộc tính | Không biết trước kiểu/ý nghĩa; dễ sai tên khóa. |
| **Nhiều biến thể** | Sự kiện `lesson.completed` và `lesson.started` | Biểu diễn nhiều trường hợp nghiệp vụ | Trình xử lý có thể bỏ sót biến thể mới. |
| **Nhiều phiên bản schema** | `schemaVersion: 1` hoặc `2` | Triển khai và chuyển đổi dần | Cùng một tên trường có thể mang ý nghĩa khác nhau. |

Cần phân biệt **schema mở** với **không có schema**. Một đối tượng cho phép thêm trường vẫn có thể yêu cầu các trường cốt lõi, giới hạn tên khóa và giới hạn kiểu giá trị. Một cơ sở dữ liệu tài liệu cũng có thể thực thi schema và quy tắc xác thực. Ngược lại, một bản ghi có kiểu tĩnh vẫn có thể nhận dữ liệu sai từ HTTP nếu không được kiểm tra khi chạy.

Sự linh hoạt có thể nằm ở **mô hình logic**, **định dạng trao đổi**, **cách lưu trữ** hoặc chỉ ở **đường chuyển đổi giữa phiên bản**. Nên chỉ rõ tầng nào đang mở và tầng nào vẫn phải đóng.

## 2. Biên dịch bắt được lỗi nào, thời gian chạy bắt được lỗi nào?

Trong ngôn ngữ có hệ thống kiểu tĩnh như TypeScript, trình biên dịch có thể phát hiện việc truy cập trường không tồn tại hoặc truyền sai kiểu **khi dữ liệu được mô hình hóa bằng các kiểu đủ chính xác**. Ví dụ:

```ts
type LessonCompleted = Readonly<{
  eventType: "lesson.completed";
  learnerId: string;
  lessonId: string;
}>;

function handleCompleted(event: LessonCompleted): string {
  return event.lessonId;
}

// Nếu viết `event.lesssonId` (thừa chữ s),
// TypeScript báo lỗi: Property 'lesssonId' does not exist.
```

Nếu thay bằng cấu trúc động và `any`, bộ kiểm tra kiểu không còn giúp phát hiện lỗi đó:

```ts
function handleLoosely(event: any): unknown {
  return event.lesssonId; // Biên dịch được, nhưng có thể trả undefined.
}

const raw = { learnerId: "L-01", lessonId: "LESSON-01" };
console.log(handleLoosely(raw)); // undefined
```

Lỗi đã **chuyển vị trí phát hiện**: thay vì có thông báo ngay khi viết mã, hệ thống chỉ có thể nhận kết quả `undefined` khi chạy. Thậm chí chưa chắc chương trình dừng; `undefined` có thể tiếp tục bị đưa vào báo cáo, cache hoặc cơ sở dữ liệu, khiến lỗi lộ ra muộn hơn và khó truy vết nguồn gốc.

Điều đó **không có nghĩa mọi schema linh hoạt đều mất kiểm tra tĩnh**. Ta có thể dùng `unknown` thay vì `any` để buộc mã kiểm tra trước khi sử dụng:

```ts
function handleUnknown(event: unknown): string {
  // Không được truy cập event.lessonId trực tiếp:
  // TypeScript yêu cầu thu hẹp kiểu trước.
  if (
    typeof event === "object" && event !== null &&
    "lessonId" in event && typeof event.lessonId === "string"
  ) {
    return event.lessonId;
  }
  throw new Error("Dữ liệu thiếu lessonId hợp lệ");
}
```

Ở ví dụ cuối, trình biên dịch giúp đảm bảo **có bước kiểm tra kiểu** trước khi dùng trường; quy tắc nghiệp vụ như `lessonId` không rỗng vẫn cần kiểm tra thêm. Kiểm tra tĩnh và kiểm tra lúc chạy bổ trợ nhau, không thay thế nhau.

### Sơ đồ hành trình phát hiện lỗi

```mermaid
flowchart TD
    S[Mã nguồn và khai báo kiểu] --> C{Kiểm tra tĩnh}
    C -->|Sai kiểu đã mô tả| CE[Thông báo khi biên dịch]
    C -->|Hợp lệ| R[Chạy ứng dụng]
    X[Dữ liệu từ API / hàng đợi / tệp] --> V[Giải mã và xác thực lúc chạy]
    R --> V
    V -->|Sai hợp đồng| RE[Lỗi dữ liệu tại biên]
    V -->|Đạt hợp đồng| D[Dữ liệu miền được tin cậy trong phạm vi đã kiểm tra]
    D --> B[Kiểm tra ngữ cảnh nghiệp vụ]
    B -->|Sai quy tắc| BE[Từ chối thao tác]
    B -->|Được phép| P[Biến đổi / lưu / xuất kết quả]
```

Không có lớp nào tự bắt được tất cả lỗi. Trình biên dịch không thể chứng minh từ một khai báo `number` rằng điểm số sẽ nằm trong khoảng `0..100`, hay từ `string` rằng một học viên có quyền học bài đó. Mặt khác, chỉ dựa vào kiểm tra lúc chạy khiến lỗi sai tên trường trong chính mã nguồn có thể được phát hiện muộn hơn cần thiết.

## 3. Tình huống: sự kiện hoàn thành bài học

Một nền tảng học tập nhận sự kiện khi học viên hoàn thành bài. Ban đầu, một sự kiện có thể có dữ liệu:

```json
{
  "eventType": "lesson.completed",
  "schemaVersion": 1,
  "data": {
    "learnerId": "L-01",
    "lessonId": "LESSON-01",
    "completedAtEpochMs": 1796101200000
  },
  "extensions": {
    "client": "mobile",
    "offline": false
  }
}
```

Trong ví dụ, `completedAtEpochMs` là thời điểm tính bằng **mili giây kể từ Unix epoch (UTC)**. Đây là một số nguyên, nhưng **không đủ chỉ có kiểu `number`**: ta còn cần quy định nó không âm, nằm trong phạm vi số nguyên an toàn khi sử dụng JavaScript và, nếu nghiệp vụ yêu cầu, không ở quá xa tương lai.

Các trường `eventType`, `schemaVersion` và `data` tạo **lõi hợp đồng**; `extensions` cho phép bổ sung thông tin phụ trợ như tên ứng dụng hoặc cờ chạy ngoại tuyến. Nếu để `extensions` nhận mọi giá trị tùy ý, các bên gửi có thể vô tình truyền cấu trúc cực lớn, dữ liệu nhạy cảm hoặc các kiểu giá trị mà bên nhận không biết xử lý.

Ta có thể công bố hợp đồng cho lõi bằng kiểu tĩnh, đồng thời cho phép phần mở rộng có kiểu giới hạn:

```ts
type ExtensionValue = string | number | boolean | null;

type LessonCompletedV1 = Readonly<{
  eventType: "lesson.completed";
  schemaVersion: 1;
  data: Readonly<{
    learnerId: string;
    lessonId: string;
    completedAtEpochMs: number;
  }>;
  extensions?: Readonly<Record<string, ExtensionValue>>;
}>;

function keyForProgress(event: LessonCompletedV1): string {
  return `${event.data.learnerId}:${event.data.lessonId}`;
}
```

Kiểu trên hỗ trợ tự động hoàn thành tên trường, phát hiện lỗi gõ nhầm trong `data` và diễn đạt phần mở rộng có thể thiếu. Nhưng **không thể xác thực payload từ mạng chỉ bằng kiểu**. Đặc biệt, JavaScript có thể sinh `NaN`, `Infinity` hay số nguyên vượt phạm vi an toàn; những giá trị ấy phải được xử lý trước khi biến thành dữ liệu được tin cậy.

**Quy tắc thiết kế hữu ích:** dữ liệu mà mọi phép xử lý nghiệp vụ đều cần đọc phải nằm trong **lõi có tên và kiểu rõ**. Chỉ dùng phần mở rộng cho thông tin thực sự tùy chọn; không giấu trường bắt buộc như `lessonId` vào `extensions["id"]` chỉ vì muốn tránh cập nhật schema.

## 4. Chi phí của việc mở rộng tự do

Các lỗi sau thường xảy ra khi bản đồ khóa–giá trị bị dùng thay cho hợp đồng miền:

| Rủi ro | Ví dụ | Hậu quả có thể gặp |
|---|---|---|
| Sai tên khóa | `lesssonId` thay vì `lessonId` | Dữ liệu bị bỏ qua; tính tiến độ thiếu bản ghi. |
| Thiếu trường | Bản phát hành mới không gửi `completedAtEpochMs` | Sắp xếp sự kiện sai hoặc tạo thời điểm mặc định không chính xác. |
| Sai kiểu | `"score": "90"` thay cho số `90` | Phép tính tổng hợp sai; so sánh chuỗi thay vì so sánh số. |
| Sai miền giá trị | `"score": 120` | Báo cáo vẫn chạy nhưng vi phạm thang điểm quy định. |
| Hai cách biểu diễn cùng ý nghĩa | `"mobile"`, `"Mobile"`, `"app"` | Số liệu bị chia thành các nhóm giả tạo. |
| Thay nghĩa mà giữ tên trường | `duration` đổi từ giây sang mili giây | Số liệu biến động 1.000 lần mà có thể không gây lỗi cú pháp. |
| Chênh lệch phiên bản | Bên gửi dùng `score`, bên nhận chỉ biết `percent` | Trường mới bị bỏ hoặc hiểu sai. |
| Phần mở rộng không giới hạn | Thêm danh sách rất lớn vào `extensions` | Tăng I/O, bộ nhớ, chi phí lưu và rủi ro nghẽn dịch vụ. |

Lỗi kiểu này không nhất thiết tạo ngoại lệ ngay. **Sai dữ liệu nhưng chương trình vẫn chạy** đôi khi nguy hiểm hơn lỗi dừng rõ ràng, vì các báo cáo có thể tiếp tục sai trong thời gian dài.

Sự linh hoạt còn có chi phí tổ chức: các đội cần thống nhất ai sở hữu tên trường, từ điển giá trị, thời gian giữ tương thích và cách phản hồi khi nhận phần mở rộng không nhận biết được. Nếu không, schema sẽ “mở” trên giấy nhưng trở thành những giả định ngầm, không đồng nhất trong từng đoạn mã.

## 5. Xác thực `unknown` tại ranh giới để giữ hợp đồng

Ví dụ TypeScript sau kiểm tra sự kiện phiên bản 1 ở **ranh giới nhận dữ liệu**. Đầu vào dùng `unknown`, nên hàm phải kiểm tra trước khi trả `LessonCompletedV1` cho các hàm nghiệp vụ.

```ts
type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function isNonBlankString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function isSafeEpochMs(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function onlyKeys(
  object: Record<string, unknown>,
  allowed: readonly string[]
): boolean {
  return Object.keys(object).every(key => allowed.includes(key));
}

function isExtensionValue(value: unknown): value is ExtensionValue {
  return value === null || typeof value === "string" ||
    typeof value === "boolean" ||
    (typeof value === "number" && Number.isFinite(value));
}

function parseLessonCompletedV1(
  raw: unknown
): ValidationResult<LessonCompletedV1> {
  if (!isObject(raw) ||
      !onlyKeys(raw, ["eventType", "schemaVersion", "data", "extensions"]) ||
      raw.eventType !== "lesson.completed" ||
      raw.schemaVersion !== 1 || !isObject(raw.data)) {
    return { ok: false, errors: ["Sai cấu trúc hoặc phiên bản sự kiện"] };
  }

  const data = raw.data;
  if (!onlyKeys(data, ["learnerId", "lessonId", "completedAtEpochMs"]) ||
      !isNonBlankString(data.learnerId) ||
      !isNonBlankString(data.lessonId) ||
      !isSafeEpochMs(data.completedAtEpochMs)) {
    return { ok: false, errors: ["Dữ liệu hoàn thành bài không hợp lệ"] };
  }

  const extensions: Record<string, ExtensionValue> = {};
  if (raw.extensions !== undefined) {
    if (!isObject(raw.extensions)) {
      return { ok: false, errors: ["extensions phải là đối tượng"] };
    }
    const entries = Object.entries(raw.extensions);
    if (entries.length > 20) {
      return { ok: false, errors: ["Quá nhiều trường mở rộng"] };
    }
    for (const [key, value] of entries) {
      if (!/^[a-z][a-zA-Z0-9_]{0,31}$/.test(key) ||
          !isExtensionValue(value) ||
          (typeof value === "string" && value.length > 256)) {
        return { ok: false, errors: [`Phần mở rộng không hợp lệ: ${key}`] };
      }
      extensions[key] = value;
    }
  }

  return {
    ok: true,
    value: {
      eventType: "lesson.completed",
      schemaVersion: 1,
      data: {
        learnerId: data.learnerId,
        lessonId: data.lessonId,
        completedAtEpochMs: data.completedAtEpochMs
      },
      extensions
    }
  };
}
```

Bộ kiểm tra này tách **lõi đóng** khỏi **phần mở rộng có giới hạn**. Dữ liệu được tái tạo thành đối tượng mới chứa những trường đã kiểm tra. Có thể dùng một thư viện xác thực hoặc JSON Schema để giảm mã thủ công; yêu cầu thực chất vẫn là **đầu vào chưa tin cậy không được tự động trở thành mô hình miền**.

Ví dụ về đầu vào hợp lệ và không hợp lệ:

```ts
const valid: unknown = {
  eventType: "lesson.completed",
  schemaVersion: 1,
  data: {
    learnerId: "L-01",
    lessonId: "LESSON-01",
    completedAtEpochMs: 1796101200000
  },
  extensions: { client: "mobile", offline: false }
};

const wrong: unknown = {
  eventType: "lesson.completed",
  schemaVersion: 1,
  data: {
    learnerId: "L-01",
    lessonID: "LESSON-01", // Sai tên khóa
    completedAtEpochMs: 1796101200000
  }
};

console.log(parseLessonCompletedV1(valid).ok); // true
console.log(parseLessonCompletedV1(wrong).ok); // false
```

Hàm này minh họa **xác thực cấu trúc và giá trị cục bộ**. Nó chưa kiểm tra người học có tồn tại, bài có thuộc khóa học, sự kiện có bị gửi lại, thời điểm có hợp lệ với trạng thái miền hay người gửi có quyền phát sự kiện. Những điều đó cần dữ liệu ngữ cảnh và ràng buộc lưu trữ.

Một số giới hạn cần nhớ: giới hạn 20 trường chỉ giảm số phần tử, chưa thay thế **giới hạn kích thước toàn bộ thông điệp** ở tầng HTTP/hàng đợi; giá trị số trong `extensions` được kiểm tra hữu hạn nhưng chưa có ngữ nghĩa nghiệp vụ; các trường nhạy cảm vẫn phải bị cấm theo chính sách dữ liệu. Nếu thông điệp có chữ ký, kiểm tra chữ ký và nguồn phát là trách nhiệm ở ranh giới phù hợp.

## 6. JSON Schema: giữ lõi chặt mà vẫn cho phép mở rộng

Không nhất thiết phải tự viết tất cả trình xác thực. JSON Schema có thể mô tả một hợp đồng linh hoạt có kiểm soát. Đoạn sau minh họa **một phần** lược đồ sự kiện phiên bản 1 theo draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventType", "schemaVersion", "data"],
  "additionalProperties": false,
  "properties": {
    "eventType": { "const": "lesson.completed" },
    "schemaVersion": { "const": 1 },
    "data": {
      "type": "object",
      "required": ["learnerId", "lessonId", "completedAtEpochMs"],
      "additionalProperties": false,
      "properties": {
        "learnerId": { "type": "string", "minLength": 1 },
        "lessonId": { "type": "string", "minLength": 1 },
        "completedAtEpochMs": { "type": "integer", "minimum": 0 }
      }
    },
    "extensions": {
      "type": "object",
      "maxProperties": 20,
      "propertyNames": { "pattern": "^[a-z][a-zA-Z0-9_]{0,31}$" },
      "additionalProperties": {
        "type": ["string", "number", "boolean", "null"]
      }
    }
  }
}
```

`additionalProperties: false` ở cấp sự kiện và `data` từ chối trường lạ trong lõi. Ngược lại, `extensions` cho phép tên khóa mới nếu khớp `propertyNames`, số khóa không vượt `maxProperties` và giá trị có kiểu hợp lệ. Đó là **schema linh hoạt có giới hạn**, không phải đối tượng tùy ý.

**Chú ý sự khác biệt giữa hai ví dụ:** JSON Schema trên chưa diễn đạt giới hạn số nguyên an toàn của JavaScript, tính hữu hạn của mọi số theo môi trường xử lý, giới hạn 256 ký tự của giá trị chuỗi mở rộng hay quy tắc “không toàn khoảng trắng”. Các quy tắc thêm ở mã kiểm tra cần được đưa vào hợp đồng chính thức hoặc thống nhất tại một nơi để tránh hai bộ xác thực cho kết quả khác nhau. JSON Schema là tài liệu khai báo; muốn kiểm tra dữ liệu thật phải chạy bộ validator hỗ trợ đúng phiên bản schema.

Việc dùng `additionalProperties: false` cũng là **quyết định tương thích**: bên nhận cũ sẽ từ chối trường lõi mới nếu bên gửi tự ý thêm vào. Nếu cần tiến hóa schema, nên có quy tắc phiên bản và triển khai theo thứ tự tương thích.

## 7. Phiên bản hóa và nhiều biến thể: làm linh hoạt mà vẫn tường minh

Giả sử ở phiên bản 2, sự kiện hoàn thành **bắt buộc** gửi `scorePercent` (điểm từ `0` đến `100`), còn phiên bản 1 không có thông tin này. Đừng tự suy ra rằng mọi sự kiện cũ đều có điểm bằng `0` — `0` là một giá trị nghiệp vụ, khác với **chưa biết**.

Ta có thể diễn đạt hai phiên bản bằng **discriminated union**:

```ts
type LessonCompletedV2 = Readonly<{
  eventType: "lesson.completed";
  schemaVersion: 2;
  data: Readonly<{
    learnerId: string;
    lessonId: string;
    completedAtEpochMs: number;
    scorePercent: number;
  }>;
  extensions?: Readonly<Record<string, ExtensionValue>>;
}>;

type CompletedEvent = LessonCompletedV1 | LessonCompletedV2;

function getScorePercent(event: CompletedEvent): number | null {
  if (event.schemaVersion === 1) {
    return null; // V1 không có điểm số: chưa biết, không phải 0.
  }
  return event.data.scorePercent;
}
```

Nhờ `schemaVersion` có kiểu literal, trình biên dịch biết trong nhánh phiên bản 2 có trường `scorePercent`. **Tuy nhiên, trước khi tạo `LessonCompletedV2` từ JSON, bộ kiểm tra runtime vẫn phải xác minh `scorePercent` là số hữu hạn trong khoảng `0..100`** theo hợp đồng. Kiểu `number` một mình không đủ.

Một bước xử lý phiên bản hợp lý:

1. Đọc `eventType` và `schemaVersion` từ thông điệp chưa tin cậy theo cách an toàn.
2. Chọn trình kiểm tra ứng với phiên bản đã được công bố.
3. Từ chối hoặc đưa vào luồng xử lý riêng nếu phiên bản không được hỗ trợ; không tùy tiện đọc phiên bản mới như phiên bản cũ.
4. Chuyển đổi dữ liệu cũ sang biểu diễn nội bộ thống nhất (*upcast*) khi có phép chuyển đổi đúng nghĩa; nếu thông tin thiếu không suy ra được, biểu diễn rõ là chưa biết.
5. Chỉ sau đó gọi các hàm nghiệp vụ, rồi lưu/gửi kết quả với phiên bản đầu ra đã chọn.

Khi không thể chuyển đổi một cách đúng nghĩa, duy trì nhiều nhánh xử lý có hợp đồng rõ có thể an toàn hơn việc thêm giá trị mặc định mang ý nghĩa sai. Đối với các tập sự kiện lịch sử, việc giữ và đọc đúng phiên bản gốc còn quan trọng để tái dựng dữ liệu nhất quán.

## 8. Thiết kế hệ thống: mở ở nơi cần, đóng ở nơi quan trọng

Một kiến trúc dữ liệu DOP có thể chia các ranh giới như sau:

```text
Nguồn ngoài / JSON / hàng đợi (chưa tin cậy)
    ↓ giải mã + kiểm tra phiên bản + kiểm tra schema
Sự kiện được kiểm tra (lõi chặt, phần mở rộng có giới hạn)
    ↓ chuẩn hóa hoặc upcast có quy tắc
Mô hình dữ liệu miền ổn định
    ↓ hàm thuần: tính tiến độ, thống kê, tạo trạng thái mới
Kết quả có hợp đồng rõ
    ↓ adapter: ghi CSDL, xuất API, gửi sự kiện
Thế giới bên ngoài
```

**Tách xử lý khỏi mô hình dữ liệu** không có nghĩa để mọi hàm chấp nhận `Record<string, unknown>`. Làm thế sẽ buộc từng hàm tự kiểm tra khóa, ép kiểu và quyết định giá trị mặc định, dẫn đến các định nghĩa tính hợp lệ khác nhau. Một giải pháp tốt hơn thường là chỉ giữ tính linh hoạt ở phần nhận/phiên bản/metadata, rồi chuyển sang **mô hình đủ chặt** cho phần nghiệp vụ chính.

Ví dụ, một hàm tính số lượt hoàn thành chỉ cần nhận danh sách dữ liệu đã được kiểm tra:

```ts
type CompletionRecord = Readonly<{
  learnerId: string;
  lessonId: string;
  completedAtEpochMs: number;
}>;

function countCompletions(
  records: readonly CompletionRecord[],
  lessonId: string
): number {
  return records.filter(record => record.lessonId === lessonId).length;
}
```

Ở đây, `countCompletions` đếm **số bản ghi hoàn thành**, không nhất thiết là **số học viên riêng biệt**. Nếu một học viên có thể gửi cùng sự kiện nhiều lần, cần dedup theo định danh sự kiện hoặc khóa nghiệp vụ trước khi dùng kết quả cho số học viên đã hoàn thành. Những ràng buộc theo tập như tính duy nhất không được bảo đảm chỉ bằng kiểu `CompletionRecord`.

### Cách chọn mức linh hoạt

| Cách thiết kế | Phù hợp khi | Điều cần kiểm soát |
|---|---|---|
| **Schema đóng** | Hợp đồng nội bộ ổn định, yêu cầu độ chính xác cao | Thay đổi trường cần nâng phiên bản/điều phối triển khai. |
| **Lõi chặt + extensions giới hạn** | Sự kiện và API cần mở rộng metadata nhưng nghiệp vụ vẫn ổn định | Giới hạn kích thước/kiểu/tên khóa; không dùng metadata thay trường bắt buộc. |
| **Union theo loại và phiên bản** | Có nhiều biến thể/đời schema với nghĩa khác nhau | Nhánh xử lý đầy đủ, quy tắc upcast và chính sách phiên bản lạ. |
| **Dữ liệu hoàn toàn động** | Khám phá dữ liệu hoặc công cụ duyệt tài liệu chưa biết schema | Mọi điểm tiêu thụ phải thu hẹp kiểu; hạn chế giả định nghiệp vụ và quan sát lỗi. |

Không cần đóng mọi trường nếu ứng dụng thực sự phải nhận dữ liệu chưa biết trước. Nhưng với các trường quyết định tiền, quyền, trạng thái hay tiến độ học tập, **tính rõ ràng của hợp đồng thường có giá trị lớn hơn vài dòng mã khai báo kiểu tiết kiệm được**.

## 9. Liên hệ với bất biến, xử lý theo lô và hiệu năng

Một ưu điểm của mô hình dữ liệu rõ ràng là các hàm tính toán có thể nhận giá trị đầu vào đã chuẩn hóa và tạo giá trị đầu ra mới, tránh sửa chung trạng thái ngoài ý muốn. Dữ liệu bất biến giúp giảm số vị trí phải suy luận khi kiểm thử; tuy nhiên, `readonly` của TypeScript là kiểm tra kiểu, không tự đóng băng dữ liệu khi chạy.

Khi chuyển dữ liệu từ bản ghi linh hoạt sang xử lý **theo lô**, schema cũng đóng vai trò bảo vệ phép tính. Ví dụ, một tác vụ phân tích có thể rút `completedAtEpochMs` từ các sự kiện và lưu thành `Float64Array` để quét liên tục. Nếu một sự kiện gửi thời gian bằng **giây** thay cho **mili giây**, kiểu số vẫn đúng nhưng kết quả sẽ sai rất lớn. Bước chuẩn hóa đơn vị theo hợp đồng là yêu cầu về tính đúng đắn trước khi tối ưu.

Các kỹ thuật như **Structure of Arrays (SoA)**, tận dụng **tính cục bộ bộ nhớ**, **SIMD** hay **Entity Component System (ECS)** có thể giảm chi phí truy cập hoặc tăng thông lượng trong tải phù hợp. Chúng không thay thế schema: một hệ thống SoA vẫn phải bảo đảm các cột có số phần tử tương ứng và chỉ số cùng vị trí thuộc cùng thực thể; một system ECS vẫn cần thống nhất ý nghĩa của component. Chọn bố trí vật lý nên dựa trên phép đo cụ thể, vì chuyển đổi từ dữ liệu động sang cột có chi phí và không phải thao tác nào cũng được lợi.

Không nên xác thực đầy đủ toàn bộ schema **ở mỗi phần tử trong mỗi vòng lặp nóng** nếu dữ liệu đã được kiểm tra và đóng gói tại ranh giới đáng tin cậy. Thay vào đó, xác thực lúc nhập, duy trì bất biến khi biến đổi và kiểm tra lại khi dữ liệu vượt qua ranh giới tin cậy mới. Nếu đường xử lý có thể sửa dữ liệu tại chỗ, phải quản lý quyền sở hữu bộ nhớ để không phá hợp đồng đã được kiểm tra.

## 10. Biện pháp vận hành và kiểm thử để lỗi lộ sớm

Lược đồ linh hoạt đòi hỏi kỷ luật kỹ thuật rõ ràng:

1. **Công bố hợp đồng:** tên trường, đơn vị, kiểu, miền giá trị, trường bắt buộc/tùy chọn, phiên bản và quy định về trường lạ phải được mô tả đầy đủ.
2. **Dùng kiểu tĩnh khi biết cấu trúc:** tránh lan truyền `any` qua ứng dụng; dùng `unknown` cho đầu vào chưa tin cậy và `union` để biểu diễn các biến thể cụ thể.
3. **Xác thực tại biên:** kiểm tra cấu trúc, giá trị, kích thước và phiên bản; chỉ chuyển dữ liệu đạt điều kiện vào mô hình miền. Kiểm tra quyền và các điều kiện cần trạng thái hệ thống ở nơi có đủ ngữ cảnh.
4. **Có chính sách mở rộng:** xác định ai được thêm khóa, quy tắc đặt tên, giới hạn dung lượng, dữ liệu nhạy cảm bị cấm và thời gian hỗ trợ phiên bản cũ.
5. **Làm rõ lỗi:** trả lỗi có mã và đường dẫn trường (chẳng hạn `data.lessonId`), ghi lại phiên bản/nguồn phát phù hợp với chính sách bảo mật; tránh biến lỗi thành giá trị mặc định không được thỏa thuận.
6. **Kiểm thử hợp đồng:** gồm dữ liệu đúng, thiếu trường, sai kiểu, sai tên, số vượt giới hạn, khóa lạ, phiên bản lạ, dữ liệu quá lớn, trường `null`, thay đổi đơn vị và các quy tắc liên trường.
7. **Giám sát dữ liệu không hợp lệ:** theo dõi tỷ lệ bị từ chối theo loại lỗi và phiên bản để phát hiện sự lệch schema giữa các dịch vụ sau triển khai.

Một số kiểm thử có thể diễn đạt trực tiếp bằng bảng:

| Đầu vào | Kết quả mong đợi | Lý do |
|---|---|---|
| V1 hợp lệ, không có `extensions` | Chấp nhận | Metadata là tùy chọn. |
| V1 có `data.lessonID` thay cho `lessonId` | Từ chối | Sai tên trường lõi, không có `lessonId`. |
| V1 có thời điểm `-1` | Từ chối | Vượt ra ngoài miền thời gian đã quy định. |
| V1 có `extensions.client = "mobile"` | Chấp nhận | Trường mở rộng phù hợp quy tắc. |
| V1 có `extensions.score = { "raw": 90 }` | Từ chối | Giá trị mở rộng dạng đối tượng chưa được cho phép. |
| `schemaVersion = 3` chưa hỗ trợ | Từ chối hoặc cách ly có ghi nhận | Không tự suy diễn cấu trúc phiên bản mới. |
| Dữ liệu hợp lệ nhưng học viên không có quyền | Từ chối thao tác | Hợp lệ về schema không có nghĩa được phép về nghiệp vụ. |

### Bài tập tình huống

Nhóm phân tích muốn thêm `deviceType` vào mỗi sự kiện hoàn thành bài; nhóm sản phẩm lại muốn bắt đầu lưu `scorePercent` để quyết định cấp chứng chỉ. Hãy thiết kế hai thay đổi này và trả lời:

1. Trường nào hợp lý khi nằm trong `extensions` và trường nào phải trở thành dữ liệu lõi có hợp đồng rõ? Vì sao?
2. Nếu bản phát hành cũ không gửi `scorePercent`, có nên mặc định giá trị `0` không? Cần diễn đạt “chưa biết” thế nào?
3. Trong TypeScript, vì sao `any` làm lỗi sai tên trường lộ muộn hơn `unknown` hoặc kiểu cụ thể?
4. Nếu sự kiện V2 được gửi tới dịch vụ mới nâng cấp một nửa, cần chính sách phiên bản và thứ tự triển khai nào để tránh sai số liệu?
5. Nếu xử lý hàng triệu sự kiện bằng SoA/SIMD, bước nào bảo đảm mọi giá trị thời gian dùng cùng đơn vị và các cột vẫn liên kết đúng với từng bản ghi?

**Ghi nhớ:** Lược đồ linh hoạt hữu ích khi hệ thống phải phát triển và trao đổi dữ liệu với nhiều bên. Rủi ro xuất hiện khi sự linh hoạt biến thành **thiếu hợp đồng**, để lỗi sai trường, sai kiểu hoặc sai ý nghĩa vượt qua bước biên dịch và âm thầm xuất hiện trong lúc chạy. Tư duy DOP hiệu quả là giữ dữ liệu tường minh, kiểm tra ở ranh giới, mô hình hóa biến thể và phiên bản rõ ràng, rồi mới đưa dữ liệu đã được kiểm soát vào các phép biến đổi đơn giản hoặc đường xử lý tối ưu hiệu năng.
