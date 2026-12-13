# Giá trị mặc định và phân biệt thiếu trường với giá trị rỗng

## Mục tiêu bài học

Khi một hệ thống phát triển, lược đồ dữ liệu (*schema*) thường được bổ sung trường mới, thay đổi tính bắt buộc hoặc thêm quy tắc mặc định. Một quyết định nhỏ như “nếu thiếu giá trị thì lấy `false`” có thể làm thay đổi ý nghĩa dữ liệu lịch sử, phá hợp đồng cập nhật từng phần hoặc gây ra lỗi khó nhận biết khi các phiên bản dịch vụ chạy song song.

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn theo hợp đồng rõ ràng; các phép xử lý nhận và trả dữ liệu tường minh, hạn chế thay đổi trạng thái ngoài ý muốn. Vì vậy, **tiến hóa lược đồ** không chỉ là thêm trường vào một `interface` hoặc database table. Ta cần làm rõ **trường nào vắng mặt, trường nào được đặt `null` có chủ ý, trường nào có giá trị hợp lệ nhưng trông “rỗng”, và mặc định được áp dụng tại ranh giới nào**.

Bài **“Giá trị mặc định và phân biệt thiếu trường với giá trị rỗng”** tập trung vào sự khác biệt này khi tạo mới, đọc dữ liệu cũ, nhận lệnh cập nhật (PATCH), lưu trữ và xử lý số theo lô. Bài dùng TypeScript/JSON làm ví dụ chính, rồi đối chiếu với JSON Schema, SQL, Avro, Protocol Buffers và biểu diễn dữ liệu dạng cột.

Sau bài học, bạn có thể:

1. Phân biệt chính xác **trường thiếu**, **`undefined`**, **`null`**, chuỗi rỗng, số `0`, `false` và mảng rỗng.
2. Giải thích vì sao **giá trị mặc định là quyết định ngữ nghĩa**, không chỉ là kỹ thuật tránh lỗi khi đọc.
3. Chọn chính sách phù hợp cho **CREATE**, **đọc bản ghi cũ**, **PATCH**, **lưu dữ liệu** và **xuất qua API**.
4. Viết parser runtime phân biệt có/không có trường bằng `Object.prototype.hasOwnProperty.call`, không làm mất dữ liệu bằng `||` hoặc `??` sai chỗ.
5. Thiết kế migration từ lược đồ v1 sang v2 mà vẫn giữ được sự khác nhau giữa **chưa biết**, **đã xóa** và **đã cung cấp**.
6. Xây API cập nhật từng phần có ba hành động rõ ràng: **giữ nguyên**, **xóa**, **đặt giá trị**; kiểm tra phiên bản khi ghi.
7. Biết các giới hạn của default trong JSON Schema, SQL, Avro và trường primitive của Protocol Buffers.
8. Biểu diễn dữ liệu tùy chọn trong **SoA/TypedArray** mà không dùng `0` hoặc `NaN` làm dấu thiếu trường một cách mơ hồ; đo chi phí và kiểm thử tương thích.

> **Phạm vi:** ví dụ dùng TypeScript trên dữ liệu đáng kiểm tra ở runtime, không phụ thuộc framework. Quy tắc mặc định và trạng thái “đã xóa” là **hợp đồng minh họa** của hệ thống hồ sơ trong bài, không phải quy luật chung. Với dữ liệu nghiệp vụ thật, đội ngũ phải xác nhận ý nghĩa lịch sử trước khi thực hiện migration hàng loạt.

## 1. Sáu trường hợp trông “rỗng” nhưng mang nghĩa khác nhau

Xét các payload JSON:

~~~json
{}
~~~

~~~json
{"phoneNumber": null}
~~~

~~~json
{"phoneNumber": ""}
~~~

~~~json
{"notificationsEnabled": false}
~~~

~~~json
{"retryLimit": 0}
~~~

~~~json
{"labels": []}
~~~

| Biểu diễn | Điều chắc chắn biết được | Điều **không** được tự suy ra |
| --- | --- | --- |
| Không có khóa `phoneNumber` | Payload **không cung cấp** trường ấy | Người dùng đã xóa số điện thoại |
| `"phoneNumber": null` | Có khóa, giá trị JSON là `null` | Số điện thoại không tồn tại trong thế giới thực |
| `"phoneNumber": ""` | Có khóa, giá trị là chuỗi độ dài 0 | Chuỗi rỗng tự động tương đương `null` |
| `"notificationsEnabled": false` | Đã cung cấp boolean `false` | Trường này bị thiếu |
| `"retryLimit": 0` | Đã cung cấp số 0 | Không cần quan tâm đến số 0 vì nó là “falsy” |
| `"labels": []` | Đã cung cấp danh sách **không có phần tử** | Chưa có thông tin về danh sách |
| `"labels": null` | Có khóa và giá trị `null` | Có thể thay bằng mảng rỗng mà không đổi nghĩa |
| `"labels"` thiếu | Không biết danh sách được cung cấp hay không | Có thể xóa nhãn của bản ghi đang tồn tại |

Trong JavaScript còn có `undefined`, một giá trị **không phải thành viên của tập giá trị JSON**. Một object JavaScript có thể có khóa với giá trị `undefined`; còn JSON parse từ text hợp lệ sẽ không tạo ra trường có giá trị `undefined`.

**Thông điệp quan trọng:** “chưa được cung cấp”, “không có giá trị”, “giá trị rỗng hợp lệ” và “được đặt về mặc định” là bốn trạng thái **có thể khác nhau về nghiệp vụ**. Hợp đồng cần định nghĩa chúng trước khi viết logic rút gọn.

### Vì sao tên trường không đủ nói lên ý nghĩa?

Hai hệ thống có thể dùng `phoneNumber: null` khác nhau:

- Hệ A: `null` nghĩa là **người dùng chủ động xóa** số điện thoại.
- Hệ B: `null` nghĩa là **không thu thập được** số điện thoại.
- Hệ C: `null` không được phép; phải dùng một trạng thái rõ như `"unprovided"`.

Không có quy tắc nào đúng chung cho mọi miền. Điều quan trọng là một **ý nghĩa được công bố và nhất quán** giữa producer, consumer, storage và các phiên bản.

## 2. Mặc định dữ liệu khác với “lấy giá trị thuận tiện”

Giả sử ứng dụng v1 chưa có chức năng thông báo. Trong v2, ta thêm `notificationsEnabled`. Một quyết định có thể hợp lý là: **với bản ghi v1 không có trường này, khi nâng cấp đặt `false` vì hệ thống v1 thực sự không gửi thông báo**.

Nhưng hãy xét trường `marketingConsent`. Không có dữ liệu về đồng ý tiếp thị **không đồng nghĩa** người dùng đã từ chối một cách tường minh, càng không đồng nghĩa đã đồng ý. Nếu miền cần phân biệt, ta có thể dùng:

~~~ts
type MarketingConsent =
  | "unknown"
  | "not_granted"
  | "granted";
~~~

Áp dụng mặc định `"granted"` khi không có thông tin là một thay đổi ngữ nghĩa nghiêm trọng. Thậm chí chuyển `unknown` sang `"not_granted"` cũng làm mất thông tin về việc có ghi nhận quyết định hay không, dù một chính sách vận hành có thể chọn **không gửi tiếp thị** cho cả hai trạng thái.

### Mặc định phải trả lời năm câu hỏi

1. **Dùng trong tình huống nào?** Tạo bản ghi mới, đọc bản ghi cũ, cập nhật một phần hay hiển thị?
2. **Có thể chứng minh tương đương hành vi cũ không?** Nếu v1 sắp xếp theo thời gian mới nhất trước, `sortOrder = "newest"` ở v2 có thể phản ánh hành vi cũ.
3. **Mặc định mang tính hiển thị hay được lưu bền?** Một fallback chỉ để render UI khác với một giá trị được ghi lại vào database.
4. **Có làm mất thông tin về sự vắng mặt không?** Khi đã ghi `false`, có thể không còn biết người dùng chưa từng chọn hay đã chọn false.
5. **Ai là chủ sở hữu chính sách?** Parser, migration, tầng nghiệp vụ hay cơ sở dữ liệu; không nên có nhiều nơi tự quyết định các giá trị khác nhau.

Ví dụ bảng chính sách:

| Trường mới / thay đổi | Mặc định khả dĩ | Điều kiện để hợp lệ |
| --- | --- | --- |
| `sortOrder` thêm ở v2 | `"newest"` | v1 thực sự luôn sắp xếp mới nhất trước |
| `labels` thêm ở v2 | `[]` | v1 chưa có nhãn, không có nhãn lịch sử cần bảo toàn |
| `notificationsEnabled` ở v1 tùy chọn | `false` | Hợp đồng v1 xác nhận thiếu trường tương đương tính năng tắt |
| `phoneNumber` từ optional thành trạng thái chi tiết | Không ép chung thành `null` | Cần giữ khác nhau giữa thiếu, null và có giá trị |
| `marketingConsent` thiếu | `"unknown"` | Không tự khẳng định một sự đồng ý hay từ chối chưa được ghi nhận |
| `timeZone` thiếu | Không tự đoán theo địa chỉ/IP | Cần nguồn dữ liệu đáng tin hoặc một chính sách thời gian rõ |

**Mặc định không phải “dữ liệu thật được quan sát”.** Nếu mục tiêu là phân tích lịch sử, hãy cân nhắc giữ metadata về nguồn/version hoặc trạng thái suy ra để không nhầm giá trị được backfill với quyết định do người dùng đưa ra.

## 3. Cùng một trường, năm ngữ cảnh khác nhau

Việc xử lý trường vắng mặt nên được quyết định bởi **loại thao tác**.

| Ngữ cảnh | Trường không xuất hiện thường có nghĩa | `null` có thể có nghĩa | Ai quyết định? |
| --- | --- | --- | --- |
| **CREATE** | Dùng mặc định đã công bố, hoặc từ chối nếu bắt buộc | Đặt giá trị null nếu được phép; nếu không, từ chối | API tạo mới và schema |
| **READ bản ghi v1** | Dữ liệu lịch sử không có trường; migrate theo version | Một giá trị explicit có thể mang nghĩa riêng | Bộ đọc/migration |
| **PATCH một phần** | **Giữ nguyên**, không đụng đến trường | Xóa/clear **nếu** API quy định vậy | Hợp đồng PATCH |
| **DB INSERT** | Có thể kích hoạt `DEFAULT` của cột nếu bỏ cột theo cú pháp phù hợp | Thường lưu SQL `NULL` nếu cột chấp nhận, khác với default | DB schema và câu lệnh |
| **Response/API export** | Có thể do projection cố ý bỏ trường, hoặc trường không biết | Trạng thái được khai báo explicit | Hợp đồng đầu ra |

**Không áp dụng cùng một hàm “fill default cho mọi khóa thiếu” cho cả CREATE, READ và PATCH.** Trong PATCH, một khóa không có thường có nghĩa “đừng thay đổi giá trị hiện tại”; tự điền `false` vào khóa thiếu có thể vô tình tắt tính năng.

Sơ đồ xử lý:

~~~mermaid
flowchart TD
    A["Payload / Stored document"] --> B{"Nguồn dữ liệu?"}
    B -->|"CREATE"| C["Validate + chỉ áp dụng CREATE defaults được phép"]
    B -->|"READ old version"| D["Migrate từ schema cũ, giữ presence"]
    B -->|"PATCH"| E["Parse thành keep / clear / set"]
    C --> F["Domain record đã kiểm tra"]
    D --> F
    E --> G["Áp thay đổi lên snapshot hiện tại"]
    G --> H["Ghi có điều kiện theo revision"]
    F --> I["Logic nghiệp vụ / projection / batch"]
    H --> I
~~~

Một thiết kế tốt để các lối xử lý khác nhau cùng **hội tụ vào kiểu dữ liệu miền rõ ràng**; không để quy tắc mặc định rải rác trong UI, ORM, migration script và service theo những cách không đồng nhất.

## 4. Trong JavaScript: kiểm tra có khóa trước khi xem giá trị

Xem một object có khóa mang `undefined`:

~~~ts
const a: Record<string, unknown> = {};
const b: Record<string, unknown> = { phoneNumber: undefined };
const c: Record<string, unknown> = { phoneNumber: null };

const own = (o: object, key: string): boolean =>
  Object.prototype.hasOwnProperty.call(o, key);

console.log(own(a, "phoneNumber")); // false
console.log(own(b, "phoneNumber")); // true
console.log(own(c, "phoneNumber")); // true

console.log(a.phoneNumber); // undefined
console.log(b.phoneNumber); // undefined
console.log(c.phoneNumber); // null

console.log(JSON.stringify(a)); // "{}"
console.log(JSON.stringify(b)); // "{}": khóa undefined bị bỏ qua
console.log(JSON.stringify(c)); // '{"phoneNumber":null}'
~~~

Đây là lý do **chỉ so sánh `object.field === undefined` chưa đủ** nếu cần phân biệt khóa vắng mặt với khóa có mặt nhưng mang `undefined`. Khi dữ liệu đến từ JSON text, `undefined` không phải giá trị JSON; nhưng ở biên TypeScript gọi trực tiếp, object vẫn có thể chứa nó.

### Vì sao dùng hasOwnProperty.call thay vì `in`?

~~~ts
const original = { phoneNumber: "0123456789" };
const child = Object.create(original) as Record<string, unknown>;

console.log("phoneNumber" in child); // true: thấy cả prototype
console.log(
  Object.prototype.hasOwnProperty.call(child, "phoneNumber")
); // false: chỉ xét khóa của chính object
~~~

`in` kiểm tra cả chuỗi prototype. Với payload do JSON.parse tạo từ object JSON thông thường, ta vẫn nên dùng **own-property check** khi quyết định presence, đặc biệt nếu code nhận object từ nhiều nguồn hoặc có khả năng bị sửa prototype. Không gọi trực tiếp `obj.hasOwnProperty(...)` vì object có thể không có method đó hoặc có trường cùng tên.

### `??` và `||` không thay thế presence policy

~~~ts
const limit = 0;
const enabled = false;
const title = "";

console.log(limit || 10); // 10: sai nếu 0 là hợp lệ
console.log(limit ?? 10); // 0

console.log(enabled || true); // true: làm mất false
console.log(enabled ?? true); // false

console.log(title || "Mặc định"); // "Mặc định": làm mất ""
console.log(title ?? "Mặc định"); // ""
~~~

`??` chỉ dùng fallback khi giá trị là `null` hoặc `undefined`. Nó **vẫn không phân biệt được** “khóa thiếu” với “khóa có mặt và null”. Nếu `null` có nghĩa “xóa có chủ ý”, còn thiếu nghĩa “giữ nguyên”, `??` cũng không đủ. Hãy xác định presence trước và viết nhánh đúng theo hợp đồng.

## 5. Một kiểu dữ liệu minh bạch cho ba trạng thái lịch sử

Hệ thống ví dụ lưu hồ sơ người dùng. Lược đồ **v1** có:

- `schemaVersion = 1`.
- `id` là ID hồ sơ, `revision` dùng để kiểm soát ghi đồng thời.
- `displayName` bắt buộc và không rỗng.
- `phoneNumber` **tùy chọn**: **thiếu** là “chưa từng cung cấp”; **null** là “đã xóa rõ ràng”; **chuỗi không rỗng** là số đã lưu.
- `notificationsEnabled` tùy chọn, trong v1 thiếu có hành vi tương đương **tắt thông báo** (đây là giả định hợp đồng của ví dụ).

Ở **v2**, ta thêm `labels` và `sortOrder`, đồng thời nâng cách biểu diễn số điện thoại thành một **union có phân biệt**:

~~~ts
type PhoneState =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "number"; value: string }>;

type SortOrder = "newest" | "oldest";

type ProfileV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  revision: number;
  displayName: string;
  phone: PhoneState;
  notificationsEnabled: boolean;
  labels: readonly string[];
  sortOrder: SortOrder;
}>;
~~~

**Vì sao dùng union thay vì chỉ `string | null`?** Ta muốn có thể truy vấn:

- `{kind: "unprovided"}`: v1 chưa từng có khóa `phoneNumber`.
- `{kind: "cleared"}`: có khóa `phoneNumber: null`, biểu thị hành động xóa theo hợp đồng v1.
- `{kind: "number", value: "…"}`: có số.

Nếu chuyển cả thiếu và null thành cùng một `null` khi migrate, thông tin lịch sử bị mất và không thể khôi phục từ bản ghi v2 đã ghi đè.

### Hai bản ghi nhìn tương tự nhưng phải migrate khác nhau

~~~json
{
  "schemaVersion": 1,
  "id": "P-401",
  "revision": 8,
  "displayName": "Minh",
  "notificationsEnabled": false
}
~~~

~~~json
{
  "schemaVersion": 1,
  "id": "P-402",
  "revision": 3,
  "displayName": "Linh",
  "phoneNumber": null,
  "notificationsEnabled": false
}
~~~

Mục tiêu:

| Nguồn v1 | `phone` trong miền v2 |
| --- | --- |
| Thiếu `phoneNumber` | `{kind: "unprovided"}` |
| `"phoneNumber": null` | `{kind: "cleared"}` |
| `"phoneNumber": "0901234567"` | `{kind: "number", value: "0901234567"}` |

**Chính sách mặc định của ví dụ:** `labels = []` vì v1 chưa có nhãn; `sortOrder = "newest"` vì v1 đã hoạt động theo thứ tự mới nhất; `notificationsEnabled = false` khi trường v1 vắng mặt vì hợp đồng v1 đã xác định hành vi này. Một sản phẩm không có những bảo đảm ấy **không được sao chép chính sách y hệt**.

## 6. Parser runtime và migration v1 → v2 bằng TypeScript

Đây là phần triển khai có thể ghép trực tiếp với các đoạn phía dưới. Mọi đầu vào từ JSON/database chưa được tin tưởng được xử lý dưới kiểu `unknown`, rồi mới trả ra `ProfileV2`.

### Các hàm kiểm tra dùng chung

~~~ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function requireRecord(
  value: unknown,
  field: string
): Record<string, unknown> {
  if (!isRecord(value)) {
    throw new Error(field + " phải là object");
  }
  return value;
}

function hasOwn(
  value: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requireText(value: unknown, field: string): string {
  if (
    typeof value !== "string" ||
    value.length === 0 ||
    value.trim().length === 0
  ) {
    throw new Error(field + " phải là chuỗi không rỗng");
  }
  return value;
}

function requireRevision(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value <= 0) {
    throw new Error("revision phải là số nguyên dương an toàn");
  }
  return value;
}

function requireLabels(value: unknown): readonly string[] {
  if (!Array.isArray(value)) {
    throw new Error("labels phải là mảng chuỗi");
  }
  if (value.length > 100) {
    throw new Error("labels vượt giới hạn");
  }

  const result = value.map((item, index) =>
    requireText(item, "labels[" + index + "]")
  );

  if (new Set(result).size !== result.length) {
    throw new Error("labels không được trùng");
  }
  return Object.freeze(result);
}

function requireSortOrder(value: unknown): SortOrder {
  if (value !== "newest" && value !== "oldest") {
    throw new Error("sortOrder không hợp lệ");
  }
  return value;
}

function makePhone(kind: "unprovided" | "cleared"): PhoneState {
  // Trả từng nhánh cụ thể để TypeScript giữ được discriminated union.
  return kind === "unprovided"
    ? Object.freeze({ kind: "unprovided" as const })
    : Object.freeze({ kind: "cleared" as const });
}

function makePhoneNumber(value: unknown): PhoneState {
  return Object.freeze({
    kind: "number" as const,
    value: requireText(value, "phoneNumber"),
  });
}
~~~

`requireText` trong ví dụ **không tự trim giá trị trước khi lưu**, vì chuẩn hóa thầm có thể thay đổi ý nghĩa ID hoặc tên đã cung cấp. Thực tế nên có hợp đồng định dạng cho số điện thoại (ví dụ E.164 nếu hệ thống chọn), Unicode, giới hạn độ dài và bảo mật; đoạn này chỉ kiểm tra hình dạng tối thiểu.

### Chuyển bản ghi v1 sang miền v2

~~~ts
function migrateV1(input: Record<string, unknown>): ProfileV2 {
  if (input.schemaVersion !== 1) {
    throw new Error("Đây không phải profile v1");
  }

  let phone: PhoneState;

  if (!hasOwn(input, "phoneNumber")) {
    phone = makePhone("unprovided");
  } else if (input.phoneNumber === null) {
    phone = makePhone("cleared");
  } else {
    // undefined có mặt không phải JSON hợp lệ của hợp đồng v1.
    phone = makePhoneNumber(input.phoneNumber);
  }

  let notificationsEnabled = false; // Chính sách lịch sử v1.
  if (hasOwn(input, "notificationsEnabled")) {
    if (typeof input.notificationsEnabled !== "boolean") {
      throw new Error("notificationsEnabled phải là boolean");
    }
    notificationsEnabled = input.notificationsEnabled;
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requireText(input.id, "id"),
    revision: requireRevision(input.revision),
    displayName: requireText(input.displayName, "displayName"),
    phone,
    notificationsEnabled,
    labels: Object.freeze([] as string[]),
    sortOrder: "newest" as const,
  });
}
~~~

**Đọc v1 và kết quả có một đường ra thống nhất.** Ta không sửa `input`, không tự thêm `phoneNumber` vào object cũ, không ghi DB trong hàm này. Việc migration ở đây là **biến đổi giá trị thuần**, nên có thể kiểm thử với dữ liệu cố định.

Lưu ý một lựa chọn thiết kế: hai trường `labels` và `sortOrder` **chỉ mới tồn tại ở v2**, vì vậy v1 không được phép gửi chúng rồi mong hệ thống tự coi là dữ liệu v2. Một hệ sản phẩm có thể quyết định từ chối các khóa mới trong payload v1 để tránh lỗi producer dùng sai version; ví dụ ở đây chủ yếu validate các trường có nghĩa ở v1. Nếu nguồn không đáng tin, cần một lớp **whitelist theo phiên bản** hoặc schema validator chặt chẽ trước khi gọi migration.

### Đọc bản ghi v2 đã được lưu

Không nên làm kiểu “thiếu gì thì tự fill default” cho mọi trường ở v2, vì điều đó có thể che giấu **bản ghi v2 bị hỏng**. Những trường bắt buộc ở v2 phải tồn tại đúng kiểu.

~~~ts
function parsePhoneV2(value: unknown): PhoneState {
  const raw = requireRecord(value, "phone");
  if (raw.kind === "unprovided") {
    return makePhone("unprovided");
  }
  if (raw.kind === "cleared") {
    return makePhone("cleared");
  }
  if (raw.kind === "number") {
    return makePhoneNumber(raw.value);
  }
  throw new Error("Trạng thái phone không hợp lệ");
}

function parseV2(input: Record<string, unknown>): ProfileV2 {
  if (input.schemaVersion !== 2) {
    throw new Error("Đây không phải profile v2");
  }

  if (typeof input.notificationsEnabled !== "boolean") {
    throw new Error("Thiếu hoặc sai notificationsEnabled");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requireText(input.id, "id"),
    revision: requireRevision(input.revision),
    displayName: requireText(input.displayName, "displayName"),
    phone: parsePhoneV2(input.phone),
    notificationsEnabled: input.notificationsEnabled,
    labels: requireLabels(input.labels),
    sortOrder: requireSortOrder(input.sortOrder),
  });
}

function readStoredProfile(input: unknown): ProfileV2 {
  const raw = requireRecord(input, "profile");

  if (raw.schemaVersion === 1) return migrateV1(raw);
  if (raw.schemaVersion === 2) return parseV2(raw);

  throw new Error("Phiên bản profile chưa hỗ trợ");
}
~~~

Hàm `readStoredProfile` **đọc cả hai version cũ/mới thành kiểu miền chung**. Nếu thêm v3, không nên thay đổi v1 branch theo ý nghĩa mới một cách ngẫu nhiên; hãy bổ sung một đường migrate/parse có kiểm chứng, kèm dữ liệu mẫu lịch sử.

### Kiểm chứng ba trạng thái bằng dữ liệu cụ thể

~~~ts
const absentPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-401",
  revision: 8,
  displayName: "Minh",
  notificationsEnabled: false,
};

const clearedPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-402",
  revision: 3,
  displayName: "Linh",
  phoneNumber: null,
};

const givenPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-403",
  revision: 1,
  displayName: "Hoa",
  phoneNumber: "0901234567",
  notificationsEnabled: true,
};

const a = readStoredProfile(absentPhoneV1);
const b = readStoredProfile(clearedPhoneV1);
const c = readStoredProfile(givenPhoneV1);

console.log(a.phone); // { kind: "unprovided" }
console.log(b.phone); // { kind: "cleared" }
console.log(c.phone); // { kind: "number", value: "0901234567" }

console.log(a.notificationsEnabled); // false (giá trị có mặt)
console.log(b.notificationsEnabled); // false (mặc định v1)
console.log(a.sortOrder);             // "newest"
console.log(a.labels.length);         // 0
~~~

Về mặt loại dữ liệu, cả `a.notificationsEnabled` và `b.notificationsEnabled` đều là `false`. Nếu hệ thống có yêu cầu báo cáo “giá trị nào do người dùng đặt, giá trị nào do migration suy ra”, **kiểu miền hiện tại chưa đủ**: phải giữ thêm metadata nguồn hoặc một union presence cho trường đó. Việc **không giữ** provenance ở đây là quyết định có ý thức vì giả định v1 coi hai trường hợp là cùng hành vi.

## 7. Khi tạo mới: default chỉ điền ở nơi hợp đồng cho phép

Một lệnh **CREATE** tạo hồ sơ mới thường không có bản ghi hiện tại để “giữ nguyên”. Vì vậy, có thể hợp lệ khi không gửi `labels` và nhận danh sách mới là `[]`, hoặc không gửi `sortOrder` và nhận `"newest"`.

~~~ts
type CreateProfile = Readonly<{
  id: string;
  displayName: string;
  phone: PhoneState;
  notificationsEnabled: boolean;
  labels: readonly string[];
  sortOrder: SortOrder;
}>;

function parseCreateProfile(input: unknown): CreateProfile {
  const raw = requireRecord(input, "createProfile");

  let phone: PhoneState = makePhone("unprovided");
  if (hasOwn(raw, "phoneNumber")) {
    // CREATE chưa có giá trị cũ để "clear"; null bị từ chối.
    if (raw.phoneNumber === null) {
      throw new Error("CREATE không chấp nhận phoneNumber: null");
    }
    phone = makePhoneNumber(raw.phoneNumber);
  }

  if (
    hasOwn(raw, "notificationsEnabled") &&
    typeof raw.notificationsEnabled !== "boolean"
  ) {
    throw new Error("notificationsEnabled phải là boolean");
  }

  return Object.freeze({
    id: requireText(raw.id, "id"),
    displayName: requireText(raw.displayName, "displayName"),
    phone,
    notificationsEnabled: hasOwn(raw, "notificationsEnabled")
      ? raw.notificationsEnabled as boolean
      : false,
    labels: hasOwn(raw, "labels")
      ? requireLabels(raw.labels)
      : Object.freeze([] as string[]),
    sortOrder: hasOwn(raw, "sortOrder")
      ? requireSortOrder(raw.sortOrder)
      : "newest" as const,
  });
}

console.log(parseCreateProfile({
  id: "P-404",
  displayName: "Trang",
  notificationsEnabled: false,
  labels: [],
}).labels); // []
~~~

`parseCreateProfile` trả **giá trị để tạo mới** chứ không tự tạo revision hay ghi dữ liệu. Trong hợp đồng CREATE minh họa, **bỏ `phoneNumber`** nghĩa là chưa cung cấp; **`phoneNumber: null` bị từ chối** vì thao tác tạo mới không có số điện thoại cũ để “clear”. Đây là một quyết định theo ngữ cảnh: trong PATCH, `null` lại là hành động xóa đã được định nghĩa. Lớp ghi có thể cấp `schemaVersion: 2` và `revision: 1` theo transaction/port của hệ thống. Đối với sản phẩm thực tế, các field hệ thống như `id`, `revision` hoặc trạng thái quyền không nên bị client tự gán nếu hợp đồng chỉ cho server quản lý.

**Một API create không bắt buộc có cùng mặc định với migration.** Chúng chỉ nên giống nhau khi lý do nghiệp vụ thật sự giống nhau. Ví dụ hệ thống có thể đổi mặc định cho hồ sơ tạo mới trong v3 mà vẫn phải giữ hành vi lịch sử của các bản ghi v1/v2 cũ.

## 8. PATCH: thiếu trường là không đổi, null có thể là hành động xóa

Trong cập nhật từng phần (*partial update*), thiếu trường thường được hiểu là **không yêu cầu thay đổi**. Để tránh nhầm lẫn, ta không dùng trực tiếp object payload đã được “fill default” làm bản ghi thay thế.

Hợp đồng PATCH của ví dụ:

| Trường PATCH | Thiếu | `null` | Giá trị hợp lệ |
| --- | --- | --- | --- |
| `displayName` | Giữ nguyên | **Từ chối** | Chuỗi không rỗng: đặt tên mới |
| `phoneNumber` | Giữ trạng thái cũ | **Clear** thành `{kind:"cleared"}` | Chuỗi không rỗng: đặt số |
| `notificationsEnabled` | Giữ nguyên | **Từ chối** | `true` hoặc `false`: ghi đúng giá trị |
| `labels` | Giữ nguyên | **Từ chối** | `[]` hoặc mảng chuỗi: thay danh sách |
| `sortOrder` | Giữ nguyên | **Từ chối** | `"newest"` / `"oldest"` |
| `expectedRevision` | **Từ chối** | **Từ chối** | Số nguyên dương; dùng bảo vệ ghi đồng thời |

Có ba loại hành động cơ bản:

~~~ts
type Keep = Readonly<{ kind: "keep" }>;
type Clear = Readonly<{ kind: "clear" }>;
type SetValue<T> = Readonly<{ kind: "set"; value: T }>;

type Change<T> = Keep | SetValue<T>;
type NullableChange<T> = Keep | Clear | SetValue<T>;

const KEEP: Keep = Object.freeze({ kind: "keep" });

type ProfilePatch = Readonly<{
  expectedRevision: number;
  displayName: Change<string>;
  phoneNumber: NullableChange<string>;
  notificationsEnabled: Change<boolean>;
  labels: Change<readonly string[]>;
  sortOrder: Change<SortOrder>;
}>;
~~~

Loại `Keep` dùng cho **không yêu cầu thay đổi**, `Clear` dành riêng cho trường có thể xóa, và `SetValue<T>` giữ đúng kiểu giá trị (bao gồm `false`, `0` hoặc `[]` nếu schema cho phép). Đây là một dạng biểu diễn **command data**: logic xử lý không cần đoán ý định từ giá trị mặc định.

### Parser PATCH kiểm tra presence tường minh

~~~ts
function parseProfilePatch(input: unknown): ProfilePatch {
  const raw = requireRecord(input, "patch");

  const allowed = new Set([
    "expectedRevision",
    "displayName",
    "phoneNumber",
    "notificationsEnabled",
    "labels",
    "sortOrder",
  ]);

  // Không lặng lẽ bỏ qua field update không biết hoặc
  // field server-only như schemaVersion, revision, id.
  for (const key of Object.keys(raw)) {
    if (!allowed.has(key)) {
      throw new Error("Trường PATCH chưa hỗ trợ: " + key);
    }
  }

  const displayName: Change<string> =
    !hasOwn(raw, "displayName")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireText(raw.displayName, "displayName"),
        });

  const phoneNumber: NullableChange<string> =
    !hasOwn(raw, "phoneNumber")
      ? KEEP
      : raw.phoneNumber === null
        ? Object.freeze({ kind: "clear" as const })
        : Object.freeze({
            kind: "set" as const,
            value: requireText(raw.phoneNumber, "phoneNumber"),
          });

  let notificationsEnabled: Change<boolean> = KEEP;
  if (hasOwn(raw, "notificationsEnabled")) {
    if (typeof raw.notificationsEnabled !== "boolean") {
      throw new Error("notificationsEnabled phải là boolean");
    }
    notificationsEnabled = Object.freeze({
      kind: "set",
      value: raw.notificationsEnabled,
    });
  }

  const labels: Change<readonly string[]> =
    !hasOwn(raw, "labels")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireLabels(raw.labels),
        });

  const sortOrder: Change<SortOrder> =
    !hasOwn(raw, "sortOrder")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireSortOrder(raw.sortOrder),
        });

  if (
    [
      displayName, phoneNumber,
      notificationsEnabled, labels, sortOrder,
    ].every((change) => change.kind === "keep")
  ) {
    throw new Error("PATCH không chứa thay đổi");
  }

  return Object.freeze({
    expectedRevision: requireRevision(raw.expectedRevision),
    displayName,
    phoneNumber,
    notificationsEnabled,
    labels,
    sortOrder,
  });
}
~~~

Điểm cần quan sát:

- `notificationsEnabled: false` **không bị bỏ qua** vì falsy; nó trở thành `{kind:"set", value:false}`.
- `labels: []` được coi là **đặt danh sách rỗng**, không phải “không gửi danh sách”.
- `phoneNumber: null` là **yêu cầu clear**, khác với trường vắng mặt.
- `phoneNumber: undefined` trong object JavaScript không phải một PATCH hợp lệ; parser sẽ gọi `requireText(undefined)` và từ chối.
- `displayName: null` bị từ chối, thay vì thầm biến thành chuỗi mặc định.
- Mọi khóa cập nhật ngoài whitelist đều bị từ chối; điều này tránh bỏ sót lỗi client gõ nhầm `notificationsEnable` hoặc gửi field chưa hỗ trợ.

### Ví dụ PATCH hợp lệ và lỗi

~~~ts
const p1 = parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: null,
  notificationsEnabled: false,
  labels: [],
});

console.log(p1.phoneNumber.kind);         // "clear"
console.log(p1.notificationsEnabled);     // { kind: "set", value: false }
console.log(p1.labels);                   // { kind: "set", value: [] }

const p2 = parseProfilePatch({
  expectedRevision: 8,
  displayName: "Minh Anh",
});

console.log(p2.phoneNumber.kind);         // "keep"
console.log(p2.notificationsEnabled.kind); // "keep"
~~~

Ở một giao thức như JSON Merge Patch theo RFC 7396, `null` có nghĩa **xóa thành viên của object tài liệu đích**, không nhất thiết “đặt trường thành null”. Bộ parser trên mô tả **hợp đồng PATCH do bài học định nghĩa**, trong đó `phoneNumber: null` được hiểu là tác vụ **clear** và miền v2 giữ dấu `"cleared"`. Nếu hệ thống tuyên bố dùng một chuẩn PATCH cụ thể, phải tuân thủ đúng chuẩn ấy; không thể trộn các quy tắc rồi gọi chúng là tương đương.

## 9. Áp dụng PATCH lên snapshot bất biến và ghi có điều kiện

Một parser tốt chỉ là bước đầu. Sau khi có `ProfilePatch`, hàm nghiệp vụ áp dụng nó lên **snapshot đã được kiểm tra**, không sửa object đầu vào và không trực tiếp gọi database.

~~~ts
type PatchDecision =
  | Readonly<{
      ok: true;
      next: ProfileV2;
    }>
  | Readonly<{
      ok: false;
      code: "VERSION_CONFLICT" | "REVISION_OVERFLOW";
    }>;

function applyProfilePatch(
  current: ProfileV2,
  patch: ProfilePatch
): PatchDecision {
  if (current.revision !== patch.expectedRevision) {
    return { ok: false, code: "VERSION_CONFLICT" };
  }

  const nextRevision = current.revision + 1;
  if (!Number.isSafeInteger(nextRevision)) {
    return { ok: false, code: "REVISION_OVERFLOW" };
  }

  let phone = current.phone;

  if (patch.phoneNumber.kind === "clear") {
    phone = makePhone("cleared");
  } else if (patch.phoneNumber.kind === "set") {
    phone = makePhoneNumber(patch.phoneNumber.value);
  }

  const next: ProfileV2 = Object.freeze({
    ...current,
    revision: nextRevision,
    displayName: patch.displayName.kind === "set"
      ? patch.displayName.value
      : current.displayName,
    phone,
    notificationsEnabled:
      patch.notificationsEnabled.kind === "set"
        ? patch.notificationsEnabled.value
        : current.notificationsEnabled,
    labels: patch.labels.kind === "set"
      ? patch.labels.value
      : current.labels,
    sortOrder: patch.sortOrder.kind === "set"
      ? patch.sortOrder.value
      : current.sortOrder,
  });

  return { ok: true, next };
}

const current = readStoredProfile(absentPhoneV1);
const patch = parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: null,
  notificationsEnabled: false,
  labels: [],
});

const result = applyProfilePatch(current, patch);
if (!result.ok) throw new Error(result.code);

console.log(result.next.revision);             // 9
console.log(result.next.phone);                // { kind: "cleared" }
console.log(result.next.notificationsEnabled); // false
console.log(result.next.labels.length);        // 0
console.log(current.phone);                    // { kind: "unprovided" }
console.log(current.revision);                 // 8
~~~

Lõi `applyProfilePatch` tạo snapshot mới, giữ bản cũ nguyên vẹn. Vì các parser đã đóng băng `labels`/`phone` và không trả ra raw mutable array, việc chia sẻ những trường không thay đổi giữa snapshot cũ và mới là hợp lệ trong **phạm vi ví dụ**. TypeScript `Readonly` một mình không ngăn alias mutable; API thực phải bảo vệ dữ liệu ở ranh giới lưu trữ và chuyển giữa worker.

**Quy tắc phiên bản:** ví dụ tăng `revision` một lần cho mỗi PATCH được chấp nhận, ngay cả khi giá trị `set` giống hệt giá trị cũ. Một hệ thống khác có thể chọn bỏ qua thao tác không đổi, nhưng phải định nghĩa nó tường minh và kiểm tra cách xử lý sự kiện, cache và idempotency.

### Ghi theo revision: lõi thuần không tự chặn lost update

Giả sử A và B cùng đọc `revision = 8`, rồi đều tạo `next` phiên bản 9. Nếu repository chỉ ghi đè không kiểm tra, cập nhật sau có thể làm mất kết quả của cập nhật trước.

Hợp đồng repository cần là:

~~~text
loadProfile(id) -> snapshot có revision

parseProfilePatch(payload)
applyProfilePatch(snapshot, patch) -> next nếu hợp lệ

commitIfRevision(
  id = snapshot.id,
  expectedRevision = snapshot.revision,
  next = result.next
)

Nếu không có dòng nào được cập nhật:
  trả VERSION_CONFLICT hoặc đọc lại và xử lý theo chính sách.
~~~

Ở SQL có thể dùng một lệnh `UPDATE ... WHERE id = ? AND revision = ?` với kiểm tra số dòng thay đổi, hoặc một transaction với bảo đảm concurrency tương đương. **Kiểm tra trước ở hàm thuần không thay thế thao tác ghi nguyên tử.**

Nếu request được gửi lại sau khi server commit nhưng phản hồi bị mất, lệnh có `expectedRevision` cũ có thể nhận conflict. Nếu nghiệp vụ cần API idempotent, phải có **idempotency key** và kho kết quả đã xử lý phù hợp với transaction. Không được dùng việc “cả hai PATCH trả cùng giá trị” để suy ra ghi lặp luôn vô hại.

## 10. Một ma trận kiểm thử ngữ nghĩa presence

Các trường hợp sau giúp phân biệt điều gì phải được kiểm tra ở **parser**, **migration**, **hàm áp dụng** và **repository**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| v1 không có `phoneNumber` | V2 `phone.kind = "unprovided"` |
| v1 có `phoneNumber: null` | V2 `phone.kind = "cleared"` |
| v1 có `phoneNumber: "090..."` | V2 `phone.kind = "number"` với đúng chuỗi |
| v1 thiếu `notificationsEnabled` | Theo chính sách lịch sử, nhận `false` |
| v1 có `notificationsEnabled: false` | Giữ `false`, không biến thành `true` |
| v2 thiếu `notificationsEnabled` | **Từ chối** do hỏng hợp đồng v2 |
| PATCH thiếu `phoneNumber` | Giữ `current.phone` |
| PATCH có `phoneNumber: null` | Chuyển thành `cleared` |
| PATCH có `notificationsEnabled: false` | Đặt đúng `false` |
| PATCH có `labels: []` | Đặt danh sách rỗng |
| PATCH thiếu `labels` | Giữ danh sách hiện tại |
| PATCH có `labels: null` | Từ chối |
| PATCH có `phoneNumber: ""` | Từ chối theo hợp đồng số điện thoại không rỗng |
| PATCH không có trường thay đổi | Từ chối |
| PATCH thiếu/sai `expectedRevision` | Từ chối |
| Hai lệnh cùng ghi từ revision 8 | Chỉ một commit được chấp nhận khi dùng CAS |
| PATCH bị retry sau commit | Theo chính sách idempotency/revision, không ghi lặp mù |
| Đọc dữ liệu từ version chưa biết | Từ chối và cảnh báo/giữ lại dữ liệu, không tự đoán |

Có thể chuyển bảng thành unit test bằng `mustReject`:

~~~ts
function mustReject(action: () => unknown): void {
  let rejected = false;
  try {
    action();
  } catch {
    rejected = true;
  }
  if (!rejected) throw new Error("Đáng ra phải từ chối");
}

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  labels: null,
}));

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  notificationsEnabled: null,
}));

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: "",
}));

mustReject(() => readStoredProfile({
  schemaVersion: 2,
  id: "P-401",
  revision: 8,
  displayName: "Minh",
  phone: { kind: "unprovided" },
  labels: [],
  sortOrder: "newest",
  // Thiếu notificationsEnabled: v2 phải từ chối.
}));
~~~

Những test này chứng minh rằng hệ thống **không lấy default sai chỗ**. Bên cạnh unit test, cần kiểm thử round-trip serialize/deserialize và dữ liệu lịch sử thực đã ẩn danh nếu được phép, vì nhiều trường hợp thiếu/giá trị rỗng chỉ xuất hiện trên dữ liệu cũ.

## 11. Tiến hóa schema: tương thích không chỉ là “không lỗi parse”

Khi nâng từ v1 lên v2, cần cân nhắc:

- **Reader mới đọc writer cũ** (*backward compatibility*): reader v2 có thể đọc v1 nếu có nhánh migration.
- **Reader cũ đọc writer mới** (*forward compatibility*): reader v1 có thể không hiểu `phone.kind` mới, `labels` hoặc `sortOrder`.
- **Hai chiều** (*full compatibility*): hai hướng đều được hỗ trợ theo hợp đồng đã xác định.

Để **reader v1** đọc bản ghi v2, có thể phải cung cấp một **projection v1** hoặc tiếp tục ghi theo định dạng v1 trong giai đoạn chuyển đổi. Không thể coi việc “v2 có thêm trường” là chắc chắn tương thích nếu v1 dùng cấu trúc `phoneNumber` còn v2 chuyển thành union `phone`.

### Khi nào thêm trường có default là tương thích?

Chỉ khi **reader cũ** có chính sách chấp nhận trường lạ và **reader mới** biết xử lý trường thiếu từ dữ liệu cũ mà không làm sai ngữ nghĩa. Với giao thức nhị phân, còn phải xét quy tắc field number/position, type, wire encoding và presence.

**Ví dụ rủi ro:** v1 dùng `retryLimit = 0` với ý nghĩa “không retry”. v2 đổi default thành 3 và code mới dùng `obj.retryLimit || 3`. Khi đọc bản ghi v1 có số 0 explicit, v2 biến nó thành 3 — không chỉ lỗi lập trình mà còn **đổi chính sách vận hành**.

### Phân biệt dữ liệu thiếu do schema cũ và dữ liệu thiếu do corruption

Bản ghi v1 **không thể** có trường v2 `sortOrder` nếu schema v1 chưa định nghĩa nó. Thiếu trường ấy là **dự kiến**. Nhưng bản ghi v2 bắt buộc có `sortOrder` mà lại thiếu, đó là **vi phạm hợp đồng**.

Nếu reader cứ tự điền `"newest"` cho cả hai, dữ liệu v2 hỏng sẽ trông như đã được sửa, khiến vận hành khó phát hiện lỗi ghi. Một chính sách tốt phải **dựa vào version nguồn**, không phải chỉ nhìn xem field có vắng mặt hay không.

## 12. Các công nghệ khác hiểu “default” và “presence” khác nhau

Không thể bê nguyên một quy tắc từ JSON sang SQL hoặc một codec nhị phân mà không kiểm tra đặc tả.

### 12.1. JSON và JSON Schema

JSON phân biệt **vắng khóa**, `null`, chuỗi rỗng, số 0, boolean `false` và mảng rỗng. JSON không có `undefined`.

Trong JSON Schema:

- `required` cho biết khóa **phải hiện diện**; nếu khóa có `null`, tính hợp lệ còn phụ thuộc schema của giá trị.
- `type: "null"` hoặc một union như `type: ["string","null"]` có thể cho phép explicit null.
- `default` là **chú thích (annotation)**. Bản thân việc validate theo JSON Schema **không bảo đảm** công cụ sẽ tự điền giá trị mặc định vào instance.
- Một thư viện validation có thể cung cấp chế độ mutate/fill-default riêng; nếu dùng, phải kiểm tra tài liệu, version và sự khác nhau giữa **absent** và **null**.

Ví dụ schema cấu trúc rút gọn:

~~~json
{
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": { "type": "string", "minLength": 1 },
    "displayName": { "type": "string", "minLength": 1 },
    "phoneNumber": { "type": ["string", "null"] },
    "notificationsEnabled": {
      "type": "boolean",
      "default": false
    },
    "labels": {
      "type": "array",
      "items": { "type": "string" },
      "default": []
    }
  }
}
~~~

**Lưu ý:** một payload có `notificationsEnabled: null` sẽ **không hợp lệ** theo kiểu boolean trên, dù schema có `default: false`. Default không có nghĩa validator phải biến explicit null thành false.

### 12.2. SQL DEFAULT và SQL NULL

Trong nhiều hệ quản trị SQL, một cột có `DEFAULT` được sử dụng khi lệnh INSERT **không cung cấp giá trị cột** hoặc dùng biểu thức `DEFAULT` theo cú pháp của hệ. Một lệnh cung cấp **SQL NULL explicit** thường không tự biến thành default; kết quả phụ thuộc `NOT NULL` và hành vi cụ thể của DB.

~~~sql
CREATE TABLE preferences (
    profile_id VARCHAR(64) PRIMARY KEY,
    notifications_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    phone_number VARCHAR(32) NULL
);

-- Thiếu notifications_enabled: DB dùng DEFAULT FALSE.
INSERT INTO preferences (profile_id)
VALUES ('P-401');

-- NULL explicit ở phone_number: lưu NULL theo schema.
INSERT INTO preferences (profile_id, phone_number)
VALUES ('P-402', NULL);

-- Cung cấp NULL explicit cho cột NOT NULL thường bị từ chối;
-- không được mặc định rằng nó trở thành FALSE.
-- INSERT INTO preferences (profile_id, notifications_enabled)
-- VALUES ('P-403', NULL);
~~~

**Vắng khóa trong JSON không tự động giống SQL DEFAULT.** Nếu ORM luôn phát lệnh INSERT với `notifications_enabled = NULL` thì kết quả có thể khác với việc ORM bỏ hẳn cột. Tương tự, một phép UPDATE đặt `NULL` không phải hành động “bỏ qua field” — trừ khi ứng dụng tự xây câu lệnh có logic riêng.

Một cột SQL chỉ có hai trạng thái giá trị: NULL hoặc giá trị khác NULL. Nếu cần giữ cả **chưa cung cấp** và **đã clear**, phải lưu thêm trạng thái/flag hoặc biểu diễn khác; một SQL NULL đơn lẻ không đủ khôi phục hai trường hợp lịch sử.

### 12.3. Avro: reader default không đồng nghĩa writer tự thêm field

Trong Avro, schema của writer và reader có thể khác nhau. Khi reader schema có một trường **không xuất hiện trong writer schema**, default ở reader có thể được dùng trong quá trình schema resolution theo quy tắc Avro. Điều này **không đồng nghĩa** writer tự bổ sung giá trị vào mọi message đã ghi.

Điều cần kiểm tra:

- Writer schema nào đã được dùng với dữ liệu hiện có?
- Reader schema mới định nghĩa default hợp lệ cho kiểu trường hay không?
- Trường có thể nhận `null` không, và union branches được diễn đạt thế nào?
- Việc đổi tên, đổi kiểu hoặc đổi ý nghĩa có tuân thủ tương thích không?

Nếu byte đã ghi từ v1 **không có thông tin** để phân biệt “không thu thập được” và “đã xóa”, Avro default không thể tự tạo ra lịch sử mà hệ thống chưa từng lưu.

### 12.4. Protocol Buffers: default value và presence

Trong nhiều trường **scalar** theo proto3 với *implicit presence*, đọc một trường chưa được đặt có thể trả giá trị mặc định của kiểu như `0`, `false` hoặc chuỗi rỗng. Khi đó việc đọc giá trị đơn thuần không cho biết **trường chưa được gửi** hay **được gửi explicit bằng đúng giá trị mặc định**.

Các cơ chế như **`optional` với explicit presence**, `oneof` hoặc một message wrapper có thể giúp giữ thông tin presence khi phù hợp. Phải xem phiên bản schema/runtime đang sử dụng và quy tắc mapping sang JSON; không giả định mọi API generated code có cùng method kiểm tra presence.

Nếu nghiệp vụ cần phân biệt “không gửi” và “gửi số 0”, **đừng dựa vào một scalar với implicit presence mà không có quy tắc bổ sung**. Field number/tag và chính sách tiến hóa schema còn phải ổn định theo giao thức.

### 12.5. Định dạng tự mô tả cũng không tự cứu được ngữ nghĩa

JSON, CBOR hoặc MessagePack có thể mã hóa cấu trúc dữ liệu và nhiều loại giá trị rõ ràng hơn một buffer raw. Nhưng nếu producer ghi cùng một giá trị `null` cho hai trạng thái khác nhau, **mức độ tự mô tả của format không thể khôi phục thông tin đã bị gộp**.

Schema, validation, version, default policy và provenance là các lớp trách nhiệm **bổ sung cho nhau**, không thay thế nhau.

## 13. Lộ trình nâng cấp: expand → read → write → backfill → contract

Khi nhiều dịch vụ triển khai không đồng thời, không thể nâng toàn bộ schema chỉ bằng một thay đổi code.

Một lộ trình thận trọng:

~~~mermaid
flowchart LR
    A["1. Khai báo hợp đồng v2"] --> B["2. Reader mới đọc v1 và v2"]
    B --> C["3. Writer mới phát v2 theo kế hoạch"]
    C --> D["4. Backfill v1 có kiểm chứng"]
    D --> E["5. Đo và so khớp"]
    E --> F["6. Ngừng hỗ trợ v1 khi đủ điều kiện"]
~~~

### Bước 1 — Ghi chính sách trước khi sửa schema

Cho từng trường, ghi:

- Tên, kiểu, miền giá trị, đơn vị, required/optional/nullable.
- Ý nghĩa của **absent** và **null** trong từng version.
- Giá trị mặc định khi CREATE, khi đọc dữ liệu cũ và khi PATCH.
- Giá trị default là **hành vi tương đương** hay là một dữ liệu được suy ra.
- Các ràng buộc giữa trường, security/authorization và độ mới dữ liệu.

### Bước 2 — Triển khai reader mới trước

Reader v2 có thể đọc dữ liệu v1 và v2 qua `readStoredProfile`. Các bản v1 thật phải được kiểm tra bằng dữ liệu mẫu lịch sử (*golden fixtures*) và hợp đồng đã được xác thực.

Nếu có client cũ không đọc được v2, cần API projection tương thích hoặc trì hoãn writer v2. **Không coi roll-out an toàn chỉ vì tất cả dịch vụ nội bộ build thành công.**

### Bước 3 — Bắt đầu ghi v2 một cách có điều kiện

Ghi thêm trường mới chỉ sau khi các reader cần thiết đã hiểu nó; với hệ có nhiều phiên bản hoặc queue giao lại, cần xét:

- Event do phiên bản cũ tạo nhưng đến muộn.
- Cập nhật ghi đè bản mới bằng object v1 đã đọc trước đó.
- Mã PATCH cũ có thể bỏ qua hoặc xóa trường mới nếu dùng replace toàn bộ bản ghi.
- Thao tác rollback của writer mới có thể gửi lại dữ liệu theo v1.

Một thao tác **read–modify–write toàn bộ document** bằng client cũ có thể làm mất trường v2 dù không chủ ý. Có thể dùng optimistic concurrency, field-level update, hoặc cơ chế chuyển đổi/version guard để bảo vệ.

### Bước 4 — Backfill có checkpoint và provenance

Backfill là phép biến đổi dữ liệu đã lưu từ v1 sang v2. Cần:

1. Xác định tập bản ghi mục tiêu theo `schemaVersion` rõ ràng.
2. Tạo v2 bằng hàm migration đã kiểm thử.
3. Ghi có điều kiện theo ID/revision hoặc transaction phù hợp, không ghi đè thay đổi mới.
4. Ghi số lượng **đã nâng cấp / bị từ chối / cần rà soát**, và lý do.
5. Có khả năng chạy lại mà không ghi lặp sai: **idempotent migration** hoặc checkpoint đáng tin cậy.
6. Lưu version nguồn/provenance nếu phân tích lịch sử yêu cầu phân biệt giá trị suy ra.
7. Bảo đảm có backup hoặc kế hoạch khôi phục được kiểm chứng.

**Không dùng `UPDATE ... SET field = DEFAULT WHERE field IS NULL` mù quáng** nếu cả NULL explicit và missing cũ được biểu diễn như SQL NULL. Tại thời điểm đó, thông tin phân biệt có thể đã mất hoặc nằm trong audit log/phiên bản khác; cần thiết kế migration dựa trên nguồn thông tin thật.

### Bước 5 — Chỉ contract khi đã có bằng chứng

Có thể ngừng nhánh v1 khi các nguồn cũ, hàng đợi, tập lưu trữ lịch sử, bản sao và client đều đã được xử lý theo chính sách. Tránh gỡ parser v1 khi vẫn còn các message “nằm trên đường” hoặc người dùng giữ bản backup cũ cần import.

## 14. Giá trị thiếu trong dữ liệu dạng cột: đừng lấy 0 làm dấu rỗng

Trong DOP, hệ thống có thể chuyển từ object/record sang **Structure of Arrays (SoA)** để quét dữ liệu theo lô. Nhưng một `Float64Array` chỉ chứa số; nó không có giá trị `null` hay “khóa không tồn tại” tương đương JSON object.

Giả sử mỗi cảm biến có một ngưỡng cảnh báo `limitC`. Hợp đồng v2:

- **Thiếu**: chưa có thông tin ngưỡng → `state = 0`.
- **`null` explicit**: thiết bị đã xóa ngưỡng → `state = 1`.
- **Số thực hữu hạn**, bao gồm `0`: ngưỡng được đặt → `state = 2` và `valuesC[i]` giữ số.

Ta dùng **cột trạng thái (presence) bên cạnh cột giá trị**:

~~~ts
type OptionalLimit =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "number"; valueC: number }>;

type LimitColumns = Readonly<{
  states: Uint8Array;    // 0=unprovided, 1=cleared, 2=number
  valuesC: Float64Array;
}>;

function toLimitColumns(
  items: readonly OptionalLimit[]
): LimitColumns {
  const states = new Uint8Array(items.length);
  const valuesC = new Float64Array(items.length);

  for (let i = 0; i < items.length; i++) {
    const item = items[i]!;

    if (item.kind === "unprovided") {
      states[i] = 0;
    } else if (item.kind === "cleared") {
      states[i] = 1;
    } else {
      if (!Number.isFinite(item.valueC)) {
        throw new Error("Giá trị ngưỡng không hữu hạn");
      }
      states[i] = 2;
      valuesC[i] = item.valueC;
    }
  }

  return { states, valuesC };
}

function sumProvidedLimits(columns: LimitColumns): number {
  if (columns.states.length !== columns.valuesC.length) {
    throw new Error("Hai cột không thẳng hàng");
  }

  let result = 0;
  for (let i = 0; i < columns.states.length; i++) {
    const state = columns.states[i];

    if (state !== 0 && state !== 1 && state !== 2) {
      throw new Error("Mã trạng thái không hợp lệ");
    }
    if (state !== 2) continue;

    result += columns.valuesC[i]!;
    if (!Number.isFinite(result)) {
      throw new Error("Tổng không còn hữu hạn");
    }
  }
  return result;
}

const limits: readonly OptionalLimit[] = [
  { kind: "unprovided" },
  { kind: "cleared" },
  { kind: "number", valueC: 0 },
  { kind: "number", valueC: 2.5 },
];

const limitColumns = toLimitColumns(limits);
console.log(Array.from(limitColumns.states)); // [0, 1, 2, 2]
console.log(sumProvidedLimits(limitColumns));  // 2.5
~~~

Giá trị `valuesC[i] = 0` ở các phần tử **không có số** chỉ là payload chưa có nghĩa; phải kiểm tra `states[i]` trước khi dùng. Nhưng `0` ở phần tử `state = 2` là **giá trị hợp lệ** và cần được tính. Đây là cách tách **presence** và **value** mà không dùng sentinel mơ hồ.

### Vì sao không chọn NaN làm “missing”?

Trong một số workload có thể quy ước `NaN` là dấu thiếu dữ liệu, nhưng nó có vấn đề:

- `NaN` cũng có thể xuất hiện do lỗi số học, làm nhầm “thiếu” với “kết quả không hợp lệ”.
- Phép toán và so sánh với `NaN` có ngữ nghĩa đặc biệt.
- JSON không có literal `NaN` hợp lệ.
- Nếu nghiệp vụ cần phân biệt **thiếu** với **đã xóa**, một sentinel `NaN` đơn lẻ vẫn không đủ.

Một **bitmap/mảng trạng thái** có thể giúp giữ nghĩa mà vẫn cho phép dữ liệu số nằm liên tiếp. Cần đo chi phí của cột trạng thái và phép branch; nó không tự làm thuật toán nhanh hơn hoặc phù hợp SIMD.

## 15. Batch, ECS và quyền sở hữu khi thay đổi lược đồ

Từ cùng schema v2, các system khác nhau có thể cần representation khác nhau:

- API đọc một hồ sơ: record có `PhoneState` dễ hiểu.
- Báo cáo trên hàng triệu hồ sơ: một số cột `Uint8Array` cho presence và cột số cho các trường cần thống kê.
- ECS hoặc pipeline xử lý nhiều entity: component data có thể được lưu theo chunk và mỗi system chỉ đọc các cột cần thiết.
- Job migration: đọc snapshot theo version, tạo output mới, kiểm tra rồi ghi có điều kiện.

Dù dùng AoS, SoA, ECS, batch hay SIMD, phải giữ các bất biến:

1. **Cùng version và cùng thứ tự** giữa những cột thuộc một tập bản ghi.
2. **Không nhầm trạng thái chưa biết với giá trị 0/false**, nhất là khi tính trung bình, tổng hay phân loại.
3. **Không sửa dữ liệu cũ từ một alias mutable** khi pipeline khác còn đang đọc.
4. **Không công bố dữ liệu mới trước khi validation/migration hoàn tất**.
5. **Không chia việc song song** trên các chunk có cùng vùng ghi mà thiếu quyền sở hữu/đồng bộ.
6. **Đo cả chi phí projection, migration, kiểm tra presence và GC**, không chỉ vòng lặp cộng số.

Một cách triển khai an toàn là **mutable bên trong phạm vi owner, snapshot bất biến theo hợp đồng bên ngoài**. Ví dụ worker có thể ghi `Uint8Array` và `Float64Array` của chunk riêng rồi trả chúng sau khi hoàn tất. Khi công bố cho reader, phải quản lý vòng đời buffer, bảo vệ alias và tránh tái sử dụng quá sớm.

## 16. Quan sát, audit và kiểm thử evolution

Tính đúng của schema evolution không chỉ được xác nhận bằng một số ví dụ đẹp. Cần đo những điều mà một default sai có thể che giấu.

### Metric nên theo dõi

| Metric | Câu hỏi |
| --- | --- |
| Bản ghi theo `schemaVersion` | Tỷ lệ v1/v2 đang còn bao nhiêu? |
| Tần suất trường thiếu / null / có giá trị | Phân bố presence có thay đổi bất thường không? |
| Số trường được default do migration | Có tăng đột biến sau một deployment không? |
| Số payload bị từ chối | Lỗi version, null sai kiểu, field chưa hỗ trợ? |
| Lỗi ghi do revision conflict | Có client cũ ghi đè hoặc tranh chấp không? |
| Số backfill thành công/thất bại | Nâng cấp có tiến triển, có bản ghi không thể migrate? |
| Dữ liệu không đọc được bởi reader cũ | Có phát writer mới trước reader cần thiết không? |
| Sai khác số liệu tổng hợp | Có đổi nghĩa null/0/false trong báo cáo không? |
| Thời gian migration / decode / projection | Lược đồ mới có làm tăng latency/GC không? |
| Audit của fallback | Giá trị là explicit, inferred hay được hệ thống gán? |

Không nên log trực tiếp số điện thoại hoặc payload người dùng để tìm lỗi presence; có thể log **trạng thái**, version, mã lỗi và định danh đã được bảo vệ theo chính sách quyền riêng tư.

### Kiểm thử theo nhiều lớp

- **Unit test parser:** mọi trường hợp thiếu/null/false/0/[]/chuỗi rỗng.
- **Golden fixtures:** dữ liệu v1 có thật hoặc mô phỏng đúng hợp đồng cũ; kết quả migrate đã được phê duyệt.
- **Property-based test:** tạo nhiều biến thể field presence và xác minh bất biến không bị mất.
- **Round-trip test:** serialize rồi deserialize phải giữ ý nghĩa hiện diện nếu định dạng/hợp đồng tuyên bố hỗ trợ.
- **Contract test producer/consumer:** dịch vụ v1/v2 hoạt động khi roll-out lệch phiên bản.
- **Integration test DB:** SQL default, NULL, ORM insert/UPDATE, CAS/revision và retry.
- **Fault injection:** migration ngắt giữa chừng, client cũ ghi vào khi backfill, event đến muộn.
- **SoA correctness test:** tổng/quy tắc lọc trên record và trên các cột cho kết quả tương đương ở cùng snapshot.

## 17. Các anti-pattern thường gặp

1. **`value || default` với mọi loại field.** Làm mất `0`, `false` và `""` dù chúng có thể hợp lệ.
2. **`value ?? default` khi null mang ý nghĩa riêng.** Gộp trường vắng mặt và explicit null thành một trường hợp.
3. **Một parser “fill default” được dùng cho cả CREATE và PATCH.** PATCH thiếu khóa lại vô tình đặt giá trị mới.
4. **Đặt `null` như một loại rác cần “sửa sạch”.** Có thể xóa dấu vết của hành động clear có chủ ý.
5. **Mặc định là giá trị mới đẹp hơn, không phải hành vi lịch sử.** Khi đọc dữ liệu cũ, báo cáo hoặc chức năng thay đổi âm thầm.
6. **Không xét version khi bổ sung field.** Bản v2 hỏng bị coi như bản v1 hợp lệ và được che lỗi.
7. **Tin TypeScript optional field đủ bảo vệ runtime.** `as` và kiểu compile-time không kiểm tra JSON thật.
8. **Dùng SQL NULL để chứa cả unknown và cleared.** Khi cần phân biệt, một bit thông tin đã bị mất.
9. **Cho rằng JSON Schema `default` tự sửa instance.** Hành vi phụ thuộc library/chế độ validator, không phải bảo đảm chung.
10. **Cho rằng proto3 scalar `0` chứng tỏ producer đã gửi `0`.** Với implicit presence, thông tin đó có thể không còn.
11. **Tự động ghi đè mọi record v1 bằng v2 trong một lần quét.** Có thể làm mất cập nhật đồng thời hoặc không cho phép khôi phục.
12. **Không kiểm tra trường thừa trong PATCH.** Client gõ nhầm tên và hệ thống trả thành công dù không đổi gì.
13. **Trộn default của UI với giá trị persisted.** Một hiển thị fallback biến thành quyết định người dùng sau lần ghi kế tiếp.
14. **Lấy số 0 trong TypedArray làm “missing”.** Làm sai thống kê khi 0 là giá trị hợp lệ.
15. **Thử nghiệm trên một phiên bản dữ liệu sạch duy nhất.** Không phát hiện các trường hợp thiếu/null của dữ liệu lịch sử.

## 18. Bài tập vận dụng

**Bài 1 — Bảy trạng thái khác nhau.** Giải thích sự khác biệt giữa khóa thiếu, thuộc tính JS có mặt nhưng `undefined`, JSON `null`, chuỗi rỗng, số 0, boolean false và mảng rỗng. Trường hợp nào có thể xuất hiện trong JSON text chuẩn, trường hợp nào chỉ có trong object JavaScript?

**Bài 2 — Đọc sai với `||`.** Cho `retryLimit = 0`, `notificationsEnabled = false` và `displayName = ""`. Tính kết quả của `x || fallback` và `x ?? fallback`. Thiết kế logic kiểm tra presence đúng khi explicit null phải bị từ chối.

**Bài 3 — Thiết kế default khi nâng version.** Một hệ v1 không có `sortOrder`, luôn hiển thị mới nhất trước. V2 thêm `sortOrder`. Đề xuất default cho bản v1 và hồ sơ tạo mới. Điều gì thay đổi nếu tính năng v1 từng cho người dùng đổi thứ tự nhưng không lưu lựa chọn?

**Bài 4 — Migration giữ trạng thái.** Dùng ba bản ghi v1 ở mục 6 để kiểm tra `phone.kind`. Nếu một migration cũ đã đưa cả thiếu và null thành SQL NULL trước đây, có thể tái dựng ba trạng thái được không? Cần nguồn dữ liệu nào?

**Bài 5 — PATCH chính xác.** Với hồ sơ v2 có `notificationsEnabled = true`, `labels = ["important"]` và `phone.kind = "number"`, áp dụng PATCH chỉ chứa `{expectedRevision:8, notificationsEnabled:false, labels:[]}`. Giá trị phone sau cập nhật là gì? Nếu PATCH chứa `phoneNumber:null` thì kết quả khác thế nào?

**Bài 6 — Parser runtime.** Viết test từ chối PATCH thiếu `expectedRevision`, `displayName:null`, `notificationsEnabled:null`, `labels:null`, `phoneNumber:""`, `notificationsEnable:false`. Vì sao một API trả thành công và lặng lẽ bỏ khóa không biết có thể nguy hiểm?

**Bài 7 — Đọc v2 bị hỏng.** Tạo một object có `schemaVersion:2` nhưng thiếu `sortOrder`. Chỉ ra vì sao `parseV2` từ chối; tại sao không nên áp dụng default lịch sử v1 cho bản ghi này?

**Bài 8 — JSON Schema và database.** So sánh `default: false` trong JSON Schema với `BOOLEAN NOT NULL DEFAULT FALSE` trong SQL. Điều gì xảy ra nếu field vắng mặt? Nếu gửi explicit `null`? Vì sao một ORM gửi `NULL` có thể khác với việc bỏ cột khỏi `INSERT`?

**Bài 9 — Avro và Protobuf.** Trình bày sự khác nhau giữa Avro reader default khi writer thiếu trường và scalar proto3 implicit presence. Nếu cần phân biệt “không gửi” với “gửi explicit số 0”, chọn cơ chế schema nào thay vì chỉ đọc giá trị số?

**Bài 10 — Triển khai nhiều phiên bản.** Vẽ trình tự nâng reader, writer, backfill, contract khi có client v1 và v2 chạy song song. Một client v1 đọc–sửa–ghi đè toàn bộ document có thể gây lỗi gì? Đề xuất biện pháp phòng tránh.

**Bài 11 — SoA và dữ liệu thiếu.** Cho `limitC` của bốn cảm biến gồm absent, null, 0 và 2,5. Thiết kế `states: Uint8Array` và `valuesC: Float64Array`. Tính tổng chỉ trên trạng thái “đã cung cấp”; giải thích vì sao dùng `valuesC[i] === 0` để nhận diện missing là sai.

**Bài 12 — Quan sát migration.** Thiết kế dashboard theo version, số bản ghi thiếu/null/có giá trị, số default được materialize, số lỗi, revision conflict và sai khác báo cáo. Đề xuất ít nhất ba phép thử lỗi trước khi cho phép writer v2 phát dữ liệu.

**Bài 13 — Chi phí hiệu năng.** Đo thời gian read+validate+migrate cho 100.000 bản ghi v1; so sánh với v2 đã chuẩn hóa và với phép chiếu cột presence. Vì sao chỉ benchmark vòng lặp `Float64Array` mà bỏ qua conversion/migration là chưa đủ?

## Ghi nhớ

**“Thiếu trường” không phải “giá trị rỗng”, và “giá trị mặc định” không phải sự kiện đã từng xảy ra trong dữ liệu.** `null`, `false`, `0`, `""`, `[]` và một khóa không xuất hiện có thể mang các ý nghĩa khác nhau tùy schema/version/thao tác. Khi tiến hóa lược đồ, cần quyết định rõ lúc nào áp dụng default, lúc nào giữ nguyên, lúc nào từ chối và lúc nào phải lưu thêm trạng thái để tránh mất thông tin.

Một quy trình bền vững là: **khai báo hợp đồng version → kiểm tra presence bằng runtime parser → migrate dữ liệu cũ có ý thức → biểu diễn lệnh PATCH bằng keep/clear/set → ghi có điều kiện theo revision → kiểm tra tương thích và kết quả**. Khi chuyển sang SoA, ECS, batch hoặc SIMD, hãy giữ **cột trạng thái/presence** song song với giá trị số; tối ưu locality không được đánh đổi tính đúng của dữ liệu. Đo cả validation, migration, projection, đồng bộ và chi phí bộ nhớ thay vì chỉ đo một vòng lặp xử lý.
