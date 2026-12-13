# Xây dựng chuỗi chuẩn hóa, xác thực và tổng hợp dữ liệu nhập

Bạn nhận được một tệp dữ liệu sự kiện giao dịch từ đối tác. Tên khách hàng có khoảng trắng thừa, mã trạng thái viết hoa/thường lẫn lộn, số tiền có dạng chuỗi, một số dòng trùng do hệ gửi lại, một số ngày không tồn tại và có cả những bản ghi khác nhau cùng khai báo một mã sự kiện. Nếu lập tức gọi `reduce` để cộng tiền, bạn có thể tạo ra một báo cáo **đếm trùng, sai ngày, lẫn tenant hoặc mất chính xác số học**.

Bài thực hành này yêu cầu xây dựng **một chuỗi xử lý dữ liệu (data pipeline) có hợp đồng rõ ràng**:

~~~text
NDJSON nhập
    │
    ▼
Giới hạn tài nguyên + parse
    │
    ▼
Kiểm tra kiểu cơ sở + chuẩn hóa
    │
    ▼
Xác thực hợp đồng nghiệp vụ
    │
    ▼
Nhận diện duplicate và xung đột khóa
    │
    ▼
Tổng hợp theo tenant / khách hàng / ngày UTC
    │
    ▼
Báo cáo có thứ tự xác định + chỉ số lỗi
~~~

Bài thuộc chương **Bài thực hành** của module **DATA_ORIENTED_PROGRAMMING**. Mục tiêu không phải chỉ viết một trình đọc file. Bạn sẽ vận dụng cách nghĩ **hợp đồng dữ liệu trước, xử lý thuần theo từng giai đoạn, hạn chế mutation và tách phép xử lý khỏi biểu diễn**. Sau khi pipeline đúng, chúng ta mới cân nhắc batching, lưu dạng cột, locality, ECS và SIMD; **không vì hiệu năng mà bỏ validation hoặc thay đổi ý nghĩa kết quả**.

## 1. Kết quả cần nộp và tiêu chí hoàn thành

Đến cuối lab, bạn cần có:

1. Một chương trình Node.js **không cần thư viện ngoài**, đọc chuỗi NDJSON và tạo báo cáo nhóm.
2. Hợp đồng đầu vào và đầu ra viết rõ **kiểu, miền, quy tắc chuẩn hóa, phạm vi ID duy nhất, thời điểm UTC**.
3. Đường đi tách biệt giữa **parse → normalize → validate → deduplicate → aggregate → serialize**.
4. Chính sách **bỏ qua bản sao y hệt**, **từ chối bản ghi xung đột cùng khóa**, tiếp tục với những hàng hợp lệ.
5. Cách biểu diễn số tiền thành **`bigint` số xu** để không cộng số thực nhị phân trong báo cáo tài chính.
6. Bộ test gồm happy path, input sai, leap day, số tiền, duplicate, conflict, hai tenant, tập rỗng và tính xác định.
7. Báo cáo có **accepted, duplicate, rejected, số nhóm và danh sách lỗi theo dòng**, không lộ raw input nhạy cảm.
8. Một phần đánh giá trade-off: khi nào dùng streaming, khi nào nhóm theo khóa, bộ nhớ trung gian bao nhiêu và vì sao SoA/SIMD không phải điểm xuất phát.

**Điều kiện đạt:** tất cả assertion tự động trong ví dụ PASS; báo cáo có số tiền chính xác và mỗi dòng chỉ được **chấp nhận, bỏ vì duplicate hợp lệ hoặc từ chối** một cách minh bạch.

## 2. Bối cảnh: thu nhận sự kiện bán hàng

Giả sử hệ thống nhận sự kiện đã được xác nhận từ một nguồn. Mỗi sự kiện có:

| Field | Input | Ý nghĩa/hợp đồng |
| --- | --- | --- |
| `eventId` | Chuỗi | ID của sự kiện **duy nhất trong một tenant**, không phải duy nhất toàn hệ. |
| `tenantId` | Chuỗi | Đơn vị sở hữu dữ liệu; phải dùng trong khóa dedup và khóa group. |
| `customerId` | Chuỗi | Khách hàng thuộc tenant. |
| `kind` | Chuỗi | `sale` hoặc `refund`. |
| `amount` | Chuỗi thập phân | Số tiền **dương**, tối đa 2 chữ số sau dấu chấm; không chứa dấu tiền tệ. |
| `occurredAt` | Chuỗi UTC | Thời điểm chính xác theo định dạng `YYYY-MM-DDTHH:mm:ssZ`. |

Chúng ta chọn một **schema cụ thể** để bài tập có lời giải kiểm chứng được. Trong hệ thực, hợp đồng phải dựa trên nghiệp vụ và phiên bản dữ liệu, không được âm thầm lấy quy tắc của bài tập áp vào tất cả dịch vụ.

### Quy tắc ID

- Sau khi **trim khoảng trắng đầu/cuối** và **lowercase ASCII**, ID phải khớp `^[a-z][a-z0-9_-]{0,31}$`.
- ID có tối thiểu 1 và tối đa 32 ký tự; ký tự đầu là chữ cái ASCII.
- Chúng ta **chủ động chấp nhận** `" ACME "` và `"acme"` như cùng tenant.
- Không tự chuyển `"01"` thành `"1"`, không dùng Unicode normalization để gộp hai ID chưa được hợp đồng cho phép.
- `eventId` chỉ là duy nhất **trong tenant**, vì thế hai tenant có thể cùng sử dụng `ord-1`.

### Quy tắc số tiền

- `amount` bắt buộc là **chuỗi**, không tự ép một `number` JSON thành chuỗi.
- Chấp nhận `"1"`, `"1.2"`, `"1.20"`; sau trim khoảng trắng ở biên.
- Từ chối `"1e3"`, `"-1.00"`, `"1,000.00"`, `"01.20"`, `"1.234"`, chuỗi rỗng và giá trị 0.
- Trong lab, phần nguyên có tối đa 10 chữ số; `bigint` biểu diễn số xu chính xác.
- `sale` tăng doanh thu gộp; `refund` tăng số tiền hoàn trả **dương** và **giảm doanh thu ròng**.

### Quy tắc ngày

- Chỉ nhận thời gian UTC dạng `2026-12-01T08:30:00Z`.
- Từ chối `2026-02-30T00:00:00Z`, giờ 25, phút 70 và các ngày không tồn tại.
- Không ngầm hiểu timezone của máy đang chạy.
- Bài tập không nhận offset `+07:00`, millisecond hoặc leap second; đây là **quyết định của schema**, không phải giới hạn bắt buộc của chuẩn thời gian nói chung.
- Nhóm theo **ngày UTC** lấy từ một timestamp đã được xác thực.

## 3. Dữ liệu đầu vào: JSON Lines/NDJSON

Mỗi dòng không rỗng là **một JSON object độc lập**:

~~~json
{"eventId":" ORD-1 ","tenantId":" Acme ","customerId":" C-01 ","kind":" SALE ","amount":"12.50","occurredAt":"2026-12-01T10:00:00Z"}
{"eventId":"ord-2","tenantId":"acme","customerId":"c-01","kind":"refund","amount":"2.25","occurredAt":"2026-12-01T11:00:00Z"}
{"eventId":"ord-3","tenantId":"acme","customerId":"c-02","kind":"sale","amount":"5.00","occurredAt":"2026-12-01T12:00:00Z"}
~~~

Ưu điểm của NDJSON:

- Một dòng lỗi cú pháp **không nhất thiết làm hỏng mọi dòng khác**.
- Có thể đọc từng dòng với stream/batch thay vì load cả file.
- Dễ gắn số dòng vào thông báo lỗi và test fixture.
- Tương thích với một số log/event export.

**Không phải JSON object nào cũng là dữ liệu hợp lệ.** JSON parser chỉ kiểm tra cú pháp JSON; nó không xác thực ID, timestamp, amount, duplicate hay quyền truy cập.

### Giới hạn của parser trong lab

Mã ví dụ dùng `JSON.parse`. Hàm này không cung cấp kiểm tra **tên khóa JSON lặp** theo chính sách strict schema: input kiểu `{"amount":"1.00","amount":"2.00"}` có thể được parse với giá trị sau cùng. Nếu nguồn dữ liệu không tin cậy và hợp đồng yêu cầu từ chối duplicate property names, cần **strict JSON parser có hỗ trợ quy tắc đó**, không giả định `JSON.parse` phát hiện.

Với tập cực lớn hoặc nội dung độc hại, một bản parser nhận **toàn bộ chuỗi trong RAM** chưa đủ an toàn; ta sẽ phân biệt bản lab và bản streaming ở phần sau.

## 4. Kết quả yêu cầu: nhóm theo ba khóa

Sau khi chuẩn hóa, chỉ sự kiện **hợp lệ và chưa được tính** mới vào nhóm:

\[
G=(\text{tenantId},\ \text{customerId},\ \text{UTC day}).
\]

Mỗi nhóm có:

| Trường kết quả | Cách tính |
| --- | --- |
| `tenantId`, `customerId`, `day` | Khóa đã chuẩn hóa. |
| `eventCount` | Số sự kiện duy nhất đã chấp nhận trong nhóm. |
| `grossSalesCents` | Tổng xu của các sự kiện `sale`. |
| `refundsCents` | Tổng xu của các sự kiện `refund`, **luôn cộng dương**. |
| `netCents` | `grossSalesCents − refundsCents`, có thể âm. |

Ví dụ:

~~~text
sale:     12.50
refund:    2.25
----------------
gross:    12.50
refunds:   2.25
net:      10.25
events:       2
~~~

**Không dùng `toFixed(2)` để khắc phục tổng floating-point đã bị làm tròn sai.** Ở đây ta parse tiền thành `bigint` số xu trước khi cộng. Chỉ khi render người dùng mới chuyển thành chuỗi có dấu thập phân.

## 5. Sáu giai đoạn và trách nhiệm của từng giai đoạn

~~~mermaid
flowchart LR
    A["NDJSON line"] --> B["Parse JSON"]
    B --> C["Normalize"]
    C --> D["Validate"]
    D --> E["Deduplicate"]
    E --> F["Aggregate"]
    F --> G["Report"]
    B --> H["Reject log"]
    C --> H
    D --> H
    E --> H
~~~

| Giai đoạn | Đầu vào → đầu ra | Điều không nên làm |
| --- | --- | --- |
| **Parse** | Chuỗi → `unknown`. | Coi JSON hợp cú pháp là event hợp lệ. |
| **Normalize** | Object thô → các chuỗi canonical. | Tự sửa một giá trị sai thành “có vẻ đúng” nếu hợp đồng không cho. |
| **Validate** | Canonical fields → domain event đã kiểm tra. | Dùng coercion ngầm, parse ngày không xác định timezone. |
| **Dedup** | Domain event → mới/trùng/xung đột. | Dùng mỗi eventId làm khóa toàn hệ; im lặng nuốt xung đột. |
| **Aggregate** | Event duy nhất → trạng thái nhóm. | Cộng refund bằng phép nhân sai hoặc đếm sự kiện duplicate. |
| **Report** | Nhóm → danh sách có thứ tự và số tiền string. | JSON.stringify trực tiếp một `bigint` hoặc phụ thuộc thứ tự nhập. |

**Tách ranh giới** giúp viết test riêng, thay đổi biểu diễn bên trong mà không sửa hợp đồng và giảm trạng thái mutable cần giữ.

## 6. Normalize khác Validate

**Normalize** chuyển các biểu diễn khác nhau nhưng được **hợp đồng cho phép** về một dạng chung:

~~~text
" ACME "      -> "acme"
" SALE "      -> "sale"
" 12.50 "     -> "12.50"
"2026-12-01T10:00:00Z" -> giữ nguyên
~~~

**Validate** quyết định có chấp nhận giá trị sau chuẩn hóa không:

~~~text
"acme"       -> ID hợp lệ
"bad tenant" -> ID không hợp lệ
"1e3"        -> amount không hợp lệ
"2026-02-30T..." -> ngày không tồn tại
~~~

**Ranh giới quan trọng:** trước khi trim, một field phải được xác nhận là `string`. Không dùng `String(raw.amount)` cho mọi input: `null` có thể thành `"null"`, số thực thành chuỗi thập phân bị làm tròn, hoặc object thành `"[object Object]"`. Đây là **coercion ngầm** có thể che lỗi schema.

### Chuẩn hóa không phải sửa lỗi không có chứng cứ

Các quyết định cần ghi rõ:

- Có bỏ dấu tiếng Việt khỏi tên khách hàng không? **Không** trong lab; ID được giới hạn ASCII và đã có chính sách.
- Có đưa mọi unicode lookalike về một ký tự không? **Không**, vì có thể gây va chạm khóa và vấn đề bảo mật.
- Có coi `"1,20"` là 1,20 hay 120 không? **Không**, vì dấu phẩy tùy locale; từ chối và yêu cầu format nhất quán.
- Có coi `"2026-12-01 10:00"` là UTC không? **Không**, vì thiếu timezone.
- Có tự đổi `refund -2.25` thành `refund 2.25`? **Không**, vì contract yêu cầu amount dương và kind quyết định dấu.

## 7. Tại sao phải định nghĩa duplicate và conflict riêng?

Giả sử nguồn có cơ chế **at-least-once delivery**: một sự kiện có thể được gửi lại nếu ACK thất lạc. Bản sao có cùng tenant, eventId và **cùng nội dung canonical** là một duplicate hợp lệ:

~~~text
{tenant: acme, eventId: ord-1, customer: c-01,
 kind: sale, amount: 12.50, time: T}

{tenant: ACME, eventId: ORD-1, customer: C-01,
 kind: SALE, amount: 12.50, time: T}

-> Cùng event canonical: chỉ aggregate một lần.
~~~

Nhưng nếu cùng tenant/eventId mà amount khác:

~~~text
{tenant: acme, eventId: ord-1, amount: 12.50, ...}
{tenant: acme, eventId: ord-1, amount: 13.00, ...}

-> CONFLICTING_DUPLICATE_ID.
~~~

**Chính sách của lab:** dòng **hợp lệ đầu tiên** có một khóa (tenantId, eventId) được chấp nhận. Dòng identical được đếm là duplicate, dòng conflicting bị từ chối và ghi lỗi. Nếu muốn sửa sự kiện, hệ phải dùng **quy trình correction/version riêng**, không đổi dữ liệu cùng eventId âm thầm.

Điều này giúp:

- Không đếm hai lần sau retry.
- Không lẫn dữ liệu giữa tenant.
- Phân biệt lỗi nhập dữ liệu với cơ chế giao hàng lặp.
- Tránh “last write wins” không có hợp đồng khi tiền có liên quan.

**Cảnh báo:** cách xử lý first-valid-event-wins có thể tạo kết quả khác nếu những sự kiện **xung đột** tới theo thứ tự khác. Do đó không được tuyên bố pipeline bất biến theo mọi hoán vị; chỉ bất biến theo hoán vị khi **không có conflict** và phép tổng hợp có semantics tương ứng.

## 8. Chính sách lỗi theo từng dòng

Chúng ta chọn **best-effort ingestion** cho lab:

1. Dòng rỗng được bỏ qua, không tính accepted/rejected.
2. Dòng lỗi cú pháp/schema/miền: thêm một record lỗi gồm `line` và `code`; không aggregate.
3. Duplicate giống hệt: tăng `duplicate`, không aggregate lại.
4. Conflict cùng khóa: tăng `rejected` và ghi `CONFLICTING_DUPLICATE_ID`.
5. Những dòng khác tiếp tục xử lý.
6. Vượt hạn mức tổng số dòng là **lỗi toàn job**, không âm thầm cắt phần đuôi.

**Một pipeline tài chính trong production** có thể cần chính sách khác: fail toàn batch, quarantine trong hệ durable, transaction theo nguồn hoặc replay có checkpoint. Bản best-effort này không tạo commit atomic nhiều dòng và **không thay thế một ingest service production**.

### Phân loại lỗi không lộ raw input

Ví dụ:

~~~json
{"line":5,"code":"INVALID_AMOUNT"}
{"line":6,"code":"CONFLICTING_DUPLICATE_ID"}
{"line":9,"code":"INVALID_TIMESTAMP"}
~~~

Trong log nghiệp vụ, hạn chế in nguyên raw event vì có thể chứa dữ liệu cá nhân hoặc bí mật. Với debugging, dùng correlation ID/line number, mã lỗi và cơ chế lưu input lỗi an toàn theo chính sách.

## 9. Xử lý tiền chính xác: vì sao dùng `bigint`?

Số JavaScript thường là **binary64**:

~~~javascript
console.log(0.1 + 0.2 === 0.3); // false
~~~

Với tiền có hai chữ số thập phân, parse string thành **số xu nguyên**:

\[
\operatorname{cents}("12.50")
=12\times100+50=1250.
\]

Tổng:

\[
\operatorname{netCents}
=\sum_{\text{sale}}\operatorname{cents}
-\sum_{\text{refund}}\operatorname{cents}.
\]

Sử dụng `bigint` để tránh tràn miền nguyên an toàn khi tổng hợp số lượng lớn. `bigint` không được `JSON.stringify` mặc định, nên ở đầu ra chúng ta **chuyển thành chuỗi**; không ép ngược sang `number` nếu chưa kiểm tra miền.

**Giới hạn:** `bigint` giải quyết độ chính xác số nguyên, không giải quyết chính sách tỷ giá, thuế, làm tròn, hủy/điều chỉnh giao dịch hoặc quyền được hoàn tiền. Những quy tắc đó thuộc hợp đồng nghiệp vụ riêng.

## 10. Ngày UTC và quy tắc nhóm ngày

Hai sự kiện:

~~~text
2026-12-01T23:59:59Z -> day = 2026-12-01
2026-12-02T00:00:00Z -> day = 2026-12-02
~~~

Nếu input cho phép offset timezone, ví dụ `2026-12-02T01:00:00+07:00`, ngày theo UTC thực ra thuộc `2026-12-01`. Lab **chỉ nhận `Z`**, nên không có bước quy đổi múi giờ dễ gây nhầm.

**Không dùng `new Date(text).toLocaleDateString()`** làm khóa nhóm vì kết quả phụ thuộc locale/timezone môi trường chạy. Sau khi xác thực đúng timestamp UTC canonical, có thể lấy 10 ký tự đầu làm ngày UTC.

Trong production, nếu cần “ngày theo giờ địa phương của cửa hàng”, đó là một hợp đồng khác: phải lưu timezone IANA của cửa hàng và xử lý daylight-saving transitions. Không lấy timezone của máy chạy dịch vụ làm thay cho timezone nghiệp vụ.

## 11. Khóa nhóm không nên ghép chuỗi tùy tiện

Sai lầm:

~~~javascript
const key = tenantId + "|" + customerId + "|" + day;
~~~

Nếu `tenantId` hay `customerId` được phép chứa ký tự `|`, có thể xuất hiện **va chạm khóa** giữa các bộ ba khác nhau. Lab giới hạn ID ASCII không chứa `|`, nên cách ghép đó có thể đúng **theo hợp đồng hiện tại**, nhưng một cách độc lập hơn là dùng:

~~~javascript
const groupKey = JSON.stringify([
  tenantId, customerId, day
]);
~~~

JSON array bảo toàn ranh giới mỗi phần tử trong cấu trúc khóa. Chi phí tạo key string và map lookup vẫn tồn tại; với workload rất lớn có thể dùng **nested Map, integer dictionary IDs hoặc columnar grouping**, nhưng phải giữ đúng tính duy nhất theo namespace và quy tắc so sánh.

## 12. Chuẩn bị môi trường và cách chạy

Sử dụng Node.js hiện đại hỗ trợ **ES modules, `BigInt`, `node:assert/strict`**. Không cần npm package ngoài.

Tạo trên máy của bạn một file `ingest-lab.mjs`. **Ghép nguyên các khối JavaScript ở mục 13–18 theo đúng thứ tự** vào file đó. Đây là hướng dẫn cho người học; bài Markdown này không tự tạo file ở máy.

Chạy:

~~~bash
node ingest-lab.mjs
~~~

Chương trình gồm:

- `InputError`, hàm lấy string và kiểm tra schema.
- `normalizeRaw`.
- `parseAmountCents`, `parseUtcTimestamp` và `validateNormalized`.
- `aggregateEvent`, `serializeGroups`.
- `ingestNDJSON` và bộ test.

**Không ghép các ví dụ phản diện, đoạn SQL, pseudocode hoặc đoạn bài tập ở những mục ngoài 13–18 vào file chạy chính.** Các mục đó chỉ dùng để phân tích hoặc mở rộng.

## 13. Mã nguồn phần 1 — schema và chuẩn hóa

Khối đầu tiên là ranh giới **unknown → normalized strings**. Mọi input được coi là không đáng tin cho đến khi qua validate; không dùng type assertion để né runtime checks.

~~~javascript
// 1/6 — ingest-lab.mjs
import assert from "node:assert/strict";

const FIELDS = [
  "eventId",
  "tenantId",
  "customerId",
  "kind",
  "amount",
  "occurredAt"
];

const MAX_LINES = 100_000;
const MAX_LINE_CHARS = 8_192;
const ID_PATTERN = /^[a-z][a-z0-9_-]{0,31}$/;

class InputError extends Error {
  constructor(code) {
    super(code);
    this.name = "InputError";
    this.code = code;
  }
}

function fail(code) {
  throw new InputError(code);
}

function requireString(obj, field) {
  if (!Object.hasOwn(obj, field) ||
      typeof obj[field] !== "string") {
    fail("MISSING_OR_WRONG_TYPE");
  }
  return obj[field].trim();
}

function normalizeRaw(raw) {
  if (raw === null ||
      typeof raw !== "object" ||
      Array.isArray(raw)) {
    fail("NOT_AN_OBJECT");
  }

  // Bài lab dùng strict allow-list: không âm thầm giữ field lạ.
  const known = new Set(FIELDS);
  for (const key of Object.keys(raw)) {
    if (!known.has(key)) fail("UNKNOWN_FIELD");
  }

  return {
    eventId: requireString(raw, "eventId").toLowerCase(),
    tenantId: requireString(raw, "tenantId").toLowerCase(),
    customerId: requireString(raw, "customerId").toLowerCase(),
    kind: requireString(raw, "kind").toLowerCase(),
    amount: requireString(raw, "amount"),
    occurredAt: requireString(raw, "occurredAt")
  };
}
~~~

### Giải thích từng quyết định

- `FIELDS` là allow-list. Một producer vô ý gửi `"amountCent"` thay vì `"amount"` không được tạo ra kết quả “có vẻ bình thường”.
- `Object.hasOwn` tránh nhầm thuộc tính từ prototype với field thật.
- `requireString` **kiểm tra kiểu trước khi trim**: không biến `null`, boolean hoặc number thành string.
- `toLowerCase()` được áp lên ID/kind nhưng **không** lên timestamp/amount; ID được giới hạn ASCII trong bước validate.
- Không ghi đè input raw: `normalizeRaw` tạo **object mới**. Giai đoạn chuẩn hóa là một hàm thuần đối với input JSON hợp lệ.
- Giới hạn dòng và ký tự phòng những input quá lớn trong phạm vi lab; bản production còn cần **byte cap, depth limit, streaming và kiểm soát tổng tài nguyên**.

**Câu hỏi kiểm tra:** nếu input có một field mới `currency`, sẽ xảy ra gì? Theo strict schema này, nó bị từ chối bằng `UNKNOWN_FIELD`. Nếu phiên bản tiếp theo cần currency, phải nâng hợp đồng và cập nhật adapter, không bỏ qua field với mặc định tùy tiện.

## 14. Mã nguồn phần 2 — xác thực ID, tiền và ngày

Tại giai đoạn này, dữ liệu được nâng từ các string đã chuẩn hóa thành **domain event**:

~~~javascript
// 2/6 — tiếp ngay sau phần 1
function validateId(value) {
  if (!ID_PATTERN.test(value)) fail("INVALID_ID");
  return value;
}

function parseAmountCents(text) {
  // Tối đa 10 chữ số phần nguyên và tối đa hai chữ số lẻ.
  // Không nhận dấu âm, cộng, exponent, dấu phẩy hay leading zero.
  const pattern = /^(?:0|[1-9][0-9]{0,9})(?:\.[0-9]{1,2})?$/;
  if (!pattern.test(text)) fail("INVALID_AMOUNT");

  const [whole, fraction = ""] = text.split(".");
  const fractional = fraction.padEnd(2, "0");
  const cents = BigInt(whole) * 100n +
    BigInt(fractional.length > 0 ? fractional : "0");

  if (cents <= 0n) fail("INVALID_AMOUNT");
  return cents;
}

function parseUtcTimestamp(text) {
  const pattern =
    /^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z$/;

  if (!pattern.test(text)) fail("INVALID_TIMESTAMP");

  const date = new Date(text);
  if (Number.isNaN(date.getTime()) ||
      date.toISOString().slice(0, 19) + "Z" !== text) {
    // Bắt các ngày rollover như 2026-02-30.
    fail("INVALID_TIMESTAMP");
  }
  return text;
}

function validateNormalized(n) {
  const eventId = validateId(n.eventId);
  const tenantId = validateId(n.tenantId);
  const customerId = validateId(n.customerId);

  if (n.kind !== "sale" && n.kind !== "refund") {
    fail("INVALID_KIND");
  }

  const amountCents = parseAmountCents(n.amount);
  const occurredAt = parseUtcTimestamp(n.occurredAt);

  return Object.freeze({
    eventId,
    tenantId,
    customerId,
    kind: n.kind,
    amountCents,
    occurredAt,
    day: occurredAt.slice(0, 10)
  });
}
~~~

### Vì sao check timestamp hai lần?

Regex chỉ kiểm tra **hình dạng** và khoảng hợp lệ sơ bộ của tháng, ngày, giờ, phút và giây. Nó không biết tháng 2 có bao nhiêu ngày. Việc parse rồi so **dạng UTC canonical** giúp phát hiện input có ngày không tồn tại bị `Date` tự điều chỉnh.

Không chỉ kiểm tra `Number.isNaN(date.getTime())` rồi nhận mọi ngày: một runtime có thể parse một ngày vượt tháng bằng cách rollover, làm thay đổi **ngày nhóm**.

### Vì sao giữ `amountCents` là `bigint` trong domain?

Giai đoạn tổng hợp sẽ chỉ nhìn thấy **số nguyên xu đã được xác thực**. Nó không cần kiểm tra regex tiền nữa, tránh vừa tốn công vừa làm lệch chính sách giữa các nơi. Đây là ví dụ về **làm rõ hợp đồng đầu vào của từng hàm**:

~~~text
parseAmountCents(string hợp lệ theo schema) -> bigint > 0
aggregateEvent(domain event) -> tăng các tổng bigint
~~~

Với tiền khác hai chữ số thập phân, số âm nghiệp vụ hoặc nhiều currency, cần **schema và policy khác**; không nên đoán.

## 15. Mã nguồn phần 3 — phép tổng hợp thuần và trạng thái nhóm

Chỉ giai đoạn aggregate sở hữu và mutate `Map` các nhóm. Input event đã valid được đối xử như bất biến.

~~~javascript
// 3/6 — tiếp ngay sau phần 2
function groupKey(event) {
  return JSON.stringify([
    event.tenantId,
    event.customerId,
    event.day
  ]);
}

function aggregateEvent(groups, event) {
  const key = groupKey(event);
  let aggregate = groups.get(key);

  if (aggregate === undefined) {
    aggregate = {
      tenantId: event.tenantId,
      customerId: event.customerId,
      day: event.day,
      eventCount: 0,
      grossSalesCents: 0n,
      refundsCents: 0n,
      netCents: 0n
    };
    groups.set(key, aggregate);
  }

  if (event.kind === "sale") {
    aggregate.grossSalesCents += event.amountCents;
    aggregate.netCents += event.amountCents;
  } else {
    aggregate.refundsCents += event.amountCents;
    aggregate.netCents -= event.amountCents;
  }

  aggregate.eventCount++;
}

function compareText(a, b) {
  // Đơn giản, không phụ thuộc locale khi khóa chỉ dùng ASCII.
  return a < b ? -1 : a > b ? 1 : 0;
}

function serializeGroups(groups) {
  const rows = [...groups.values()];
  rows.sort((a, b) =>
    compareText(a.tenantId, b.tenantId) ||
    compareText(a.customerId, b.customerId) ||
    compareText(a.day, b.day)
  );

  return rows.map(row => {
    if (row.grossSalesCents - row.refundsCents !==
        row.netCents) {
      throw new Error("Internal aggregate invariant failed");
    }
    return {
      tenantId: row.tenantId,
      customerId: row.customerId,
      day: row.day,
      eventCount: row.eventCount,
      grossSalesCents: row.grossSalesCents.toString(),
      refundsCents: row.refundsCents.toString(),
      netCents: row.netCents.toString()
    };
  });
}

function displayCents(cents) {
  const negative = cents < 0n;
  const magnitude = negative ? -cents : cents;
  const whole = magnitude / 100n;
  const fraction = (magnitude % 100n)
    .toString().padStart(2, "0");
  return (negative ? "-" : "") +
    whole.toString() + "." + fraction;
}
~~~

### Ba dạng dữ liệu, ba trách nhiệm

1. **Raw input:** chuỗi và object chưa có hợp đồng.
2. **Canonical event:** ID chuẩn, thời gian UTC hợp lệ, tiền dạng số xu nguyên.
3. **Aggregate:** các tổng nội bộ `bigint`, chỉ **serialize thành string** tại output.

Không nhất thiết chuyển mọi aggregate thành `string` giữa các stage. Làm như vậy vừa tốn chuyển đổi vừa làm mất lợi ích kiểm soát kiểu. Ngược lại, không đưa `bigint` trực tiếp vào JSON vì `JSON.stringify` mặc định sẽ ném lỗi cho kiểu này.

### Tách bộ tính tổng khỏi định dạng trình bày

`displayCents(1250n)` trả `"12.50"` và `displayCents(-25n)` trả `"-0.25"`; chỉ nên dùng ở UI/formatting. Lớp tổng hợp vẫn phải giữ `bigint` để tránh các phép toán trên text.

**Trong hệ có nhiều currency, không được cộng tiền của hai currency vào cùng một nhóm mà không có hợp đồng quy đổi.** Lab cố ý giả định một đơn vị tiền chung vì input không có `currency`; nếu mở rộng thực tế, nên thêm currency vào schema, group key và validation.

## 16. Mã nguồn phần 4 — điều phối NDJSON và dedup

Giai đoạn điều phối làm nhiệm vụ **kết nối các hàm nhỏ**, không tự viết lại logic nghiệp vụ. Nó giữ hai bảng có quyền mutation riêng:

- `seen`: các sự kiện canonical đã chấp nhận, khóa theo tenant và eventId.
- `groups`: các aggregate đã cộng từ **những sự kiện mới**.

~~~javascript
// 4/6 — tiếp ngay sau phần 3
function eventKey(event) {
  return JSON.stringify([
    event.tenantId, event.eventId
  ]);
}

function eventFingerprint(event) {
  return JSON.stringify([
    event.customerId,
    event.kind,
    event.amountCents.toString(),
    event.occurredAt
  ]);
}

function ingestNDJSON(text) {
  if (typeof text !== "string") {
    throw new TypeError("Expected NDJSON text");
  }

  // Chấp nhận BOM UTF-8 khi nội dung đã giải mã thành string.
  const lines = text.replace(/^\uFEFF/, "")
    .split(/\r?\n/);

  if (lines.length > MAX_LINES) {
    fail("TOO_MANY_LINES");
  }

  const seen = new Map();
  const groups = new Map();
  const errors = [];

  let accepted = 0;
  let duplicate = 0;
  let rejected = 0;

  function reject(lineNumber, code) {
    rejected++;
    errors.push({ line: lineNumber, code });
  }

  for (let i = 0; i < lines.length; i++) {
    const lineNumber = i + 1;
    const line = lines[i];
    if (line.trim().length === 0) continue;

    if (line.length > MAX_LINE_CHARS) {
      reject(lineNumber, "LINE_TOO_LONG");
      continue;
    }

    try {
      const parsed = JSON.parse(line);
      const normalized = normalizeRaw(parsed);
      const event = validateNormalized(normalized);

      const key = eventKey(event);
      const fingerprint = eventFingerprint(event);
      const earlier = seen.get(key);

      if (earlier !== undefined) {
        if (earlier === fingerprint) {
          duplicate++;
        } else {
          reject(lineNumber, "CONFLICTING_DUPLICATE_ID");
        }
        continue;
      }

      // Chỉ cập nhật trạng thái sau khi parse/normalize/validate
      // và phát hiện không trùng một event đã chấp nhận.
      aggregateEvent(groups, event);
      seen.set(key, fingerprint);
      accepted++;
    } catch (error) {
      if (error instanceof InputError) {
        reject(lineNumber, error.code);
      } else if (error instanceof SyntaxError) {
        reject(lineNumber, "JSON_SYNTAX");
      } else {
        // Lỗi lập trình/tài nguyên không được che thành lỗi dữ liệu.
        throw error;
      }
    }
  }

  return {
    accepted,
    duplicate,
    rejected,
    groupCount: groups.size,
    groups: serializeGroups(groups),
    errors
  };
}
~~~

### Tại sao kiểm tra duplicate **sau validate**?

Giả sử một dòng có cùng eventId như một event đã biết, nhưng thiếu `occurredAt`. Nếu bỏ ngay theo ID mà không validate, hệ **âm thầm che một input sai**. Trong chính sách lab, mọi dòng không rỗng phải vượt qua schema/miền trước khi được phân loại là duplicate hay conflict.

Điều này làm số lần validate cao hơn nhưng chính sách dễ kiểm chứng. Trong một ingest service lớn, có thể tối ưu đường duplicate trước nếu **đã chứng minh** rằng điều đó giữ được nghĩa của error accounting, security và idempotency.

### Tính duy nhất của event trong ví dụ

`eventKey` dùng `JSON.stringify([tenantId,eventId])`, tránh va chạm do ghép chuỗi không có ranh giới. `eventFingerprint` dựa trên **nội dung canonical đã hợp lệ**. Vì `"12.5"` và `"12.50"` cùng 1.250 xu, chúng được coi là **cùng nội dung tiền**; đây là lựa chọn được công bố.

Nếu metadata khác cũng ảnh hưởng nghĩa sự kiện, phải **đưa vào fingerprint** hoặc xây event version/correction model. Không được chỉ hash một phần field rồi bỏ qua khác biệt quan trọng.

### Hợp đồng bộ nhớ

`seen` chứa một phần tử cho mỗi event duy nhất được chấp nhận, còn `groups` chứa một phần tử cho mỗi bộ (tenant, customer, day). Nếu có N event và G nhóm, bộ nhớ có xu hướng tăng theo **O(N + G)**, chưa tính input string, object allocation và error list. Với file rất lớn, `seen` có thể chiếm RAM dù số nhóm rất nhỏ.

**Chỉ chia input thành batch nhỏ chưa giải quyết được dedup toàn file.** Nếu mỗi batch có một `seen` riêng, duplicate nằm ở hai batch khác nhau có thể vẫn được đếm hai lần. Phần streaming sẽ bàn về lưu dedup state đủ bền.

## 17. Mã nguồn phần 5 — fixture và assertion happy path

Fixture này có bảy dòng:

1. Một giao dịch sale hợp lệ.
2. Một refund hợp lệ cùng tenant/customer/ngày.
3. Một bản copy của dòng đầu **khác cách viết nhưng cùng canonical event**.
4. Một sale hợp lệ cho khách hàng khác.
5. Một `amount` viết bằng scientific notation, không hợp lệ.
6. Một event khác tiền nhưng cùng tenant/eventId đã chấp nhận, là conflict.
7. Một tenant khác dùng lại cùng eventId, vẫn hợp lệ.

~~~javascript
// 5/6 — tiếp ngay sau phần 4
const first = {
  eventId: " ORD-1 ",
  tenantId: " ACME ",
  customerId: " C-01 ",
  kind: " SALE ",
  amount: "12.50",
  occurredAt: "2026-12-01T10:00:00Z"
};

const events = [
  first,
  {
    eventId: "ord-2",
    tenantId: "acme",
    customerId: "c-01",
    kind: "refund",
    amount: "2.25",
    occurredAt: "2026-12-01T11:00:00Z"
  },
  {
    ...first,
    eventId: "ord-1",
    tenantId: "acme",
    customerId: "c-01",
    kind: "sale",
    amount: "12.5"
  },
  {
    eventId: "ord-3",
    tenantId: "acme",
    customerId: "c-02",
    kind: "sale",
    amount: "5.00",
    occurredAt: "2026-12-01T12:00:00Z"
  },
  {
    eventId: "ord-4",
    tenantId: "acme",
    customerId: "c-02",
    kind: "sale",
    amount: "2e3",
    occurredAt: "2026-12-01T12:00:00Z"
  },
  { ...first, amount: "13.00" },
  {
    eventId: "ord-1",
    tenantId: "beta",
    customerId: "c-01",
    kind: "sale",
    amount: "1.00",
    occurredAt: "2026-12-02T01:00:00Z"
  }
];

const rawText = events.map(value =>
  JSON.stringify(value)
).join("\n");

const report = ingestNDJSON(rawText);

assert.equal(report.accepted, 4);
assert.equal(report.duplicate, 1);
assert.equal(report.rejected, 2);
assert.equal(report.groupCount, 3);

assert.deepEqual(report.errors, [
  { line: 5, code: "INVALID_AMOUNT" },
  { line: 6, code: "CONFLICTING_DUPLICATE_ID" }
]);

assert.deepEqual(report.groups, [
  {
    tenantId: "acme",
    customerId: "c-01",
    day: "2026-12-01",
    eventCount: 2,
    grossSalesCents: "1250",
    refundsCents: "225",
    netCents: "1025"
  },
  {
    tenantId: "acme",
    customerId: "c-02",
    day: "2026-12-01",
    eventCount: 1,
    grossSalesCents: "500",
    refundsCents: "0",
    netCents: "500"
  },
  {
    tenantId: "beta",
    customerId: "c-01",
    day: "2026-12-02",
    eventCount: 1,
    grossSalesCents: "100",
    refundsCents: "0",
    netCents: "100"
  }
]);

assert.equal(displayCents(1250n), "12.50");
assert.equal(displayCents(-25n), "-0.25");

console.log("HAPPY PATH PASS");
console.log(JSON.stringify(report, null, 2));
~~~

### Kết quả kỳ vọng

~~~text
accepted   = 4
duplicate  = 1
rejected   = 2
groupCount = 3

acme/c-01/2026-12-01:
  gross=12.50; refunds=2.25; net=10.25; count=2

acme/c-02/2026-12-01:
  gross=5.00; refunds=0.00; net=5.00; count=1

beta/c-01/2026-12-02:
  gross=1.00; refunds=0.00; net=1.00; count=1
~~~

Điều đặc biệt cần hiểu: `tenantId` là một phần của **cả khóa dedup lẫn khóa group**. Sự kiện `ord-1` của `beta` không trùng với `ord-1` của `acme`.

## 18. Mã nguồn phần 6 — test trường hợp biên

Khối cuối cùng thực hiện kiểm thử rejection và normalization. Hãy **ghép sau khối 5** để có chương trình hoàn chỉnh.

~~~javascript
// 6/6 — tiếp ngay sau phần 5
function expectRejected(value, code) {
  const output = ingestNDJSON(JSON.stringify(value));
  assert.equal(output.accepted, 0);
  assert.equal(output.duplicate, 0);
  assert.equal(output.rejected, 1);
  assert.deepEqual(output.errors, [{ line: 1, code }]);
}

expectRejected(
  { ...first, amount: "0" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "-1.00" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "01.20" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: "1.234" },
  "INVALID_AMOUNT"
);
expectRejected(
  { ...first, amount: 12.5 },
  "MISSING_OR_WRONG_TYPE"
);
expectRejected(
  { ...first, occurredAt: "2026-02-30T10:00:00Z" },
  "INVALID_TIMESTAMP"
);
expectRejected(
  { ...first, occurredAt: "2026-12-01T10:00:00+07:00" },
  "INVALID_TIMESTAMP"
);
expectRejected(
  { ...first, kind: "chargeback" },
  "INVALID_KIND"
);
expectRejected(
  { ...first, tenantId: "ＡＣＭＥ" },
  "INVALID_ID"
);
expectRejected(
  { ...first, currency: "USD" },
  "UNKNOWN_FIELD"
);
expectRejected([], "NOT_AN_OBJECT");
expectRejected({ ...first, eventId: null },
               "MISSING_OR_WRONG_TYPE");

const leapDay = {
  ...first,
  occurredAt: "2024-02-29T10:00:00Z"
};
assert.equal(
  ingestNDJSON(JSON.stringify(leapDay)).accepted,
  1
);

const empty = ingestNDJSON("\n \r\n");
assert.deepEqual(empty.groups, []);
assert.equal(empty.accepted, 0);
assert.equal(empty.rejected, 0);

const bomInput = "\uFEFF" + JSON.stringify(first);
assert.equal(ingestNDJSON(bomInput).accepted, 1);

const syntax = ingestNDJSON("{not-json}");
assert.deepEqual(syntax.errors, [
  { line: 1, code: "JSON_SYNTAX" }
]);

// Hoán vị input không có conflict vẫn cho cùng danh sách nhóm.
const independent = [events[0], events[1], events[3], events[6]];
const forward = ingestNDJSON(
  independent.map(value => JSON.stringify(value)).join("\n")
);
const backward = ingestNDJSON(
  [...independent].reverse()
    .map(value => JSON.stringify(value)).join("\n")
);
assert.deepEqual(forward.groups, backward.groups);

// Thêm một bản sao hợp lệ chỉ đổi duplicate count,
// không đổi aggregate.
const repeated = ingestNDJSON(
  [...independent, independent[0]]
    .map(value => JSON.stringify(value)).join("\n")
);
assert.deepEqual(repeated.groups, forward.groups);
assert.equal(repeated.duplicate, 1);

console.log("EDGE CASES PASS");
console.log("LAB PASS");
~~~

### Những gì test đã bảo vệ

- **Độ chính xác tiền:** hai chữ số lẻ, không exponent hoặc số âm, tổng bằng string cents đã biết.
- **Quy tắc thời gian:** ngày không tồn tại bị từ chối; ngày nhuận hợp lệ được nhận; offset bị từ chối theo schema.
- **ID normalization:** uppercase ASCII trở thành lowercase; ký tự Unicode lookalike không được tự gộp.
- **Strict schema:** field lạ và kiểu sai không âm thầm lọt qua.
- **Idempotency trong một lượt ingest:** duplicate giống canonical event không đổi aggregate.
- **Conflict:** khác payload nhưng trùng tenant/eventId bị từ chối.
- **Deterministic report:** các sự kiện **không xung đột** có thể đổi thứ tự nhưng nhóm được sắp canonical.
- **Input boundary:** tập rỗng và BOM đầu nguồn được xử lý theo chính sách.

**Không tự tuyên bố toàn hệ chính xác chỉ vì những test này pass.** Phải bổ sung test liên quan quyền truy cập, durability, checkpoint/replay, concurrency, giới hạn bytes/dòng, event correction, production schemas và dữ liệu thật trước khi sử dụng trong môi trường giao dịch.

## 19. Đi từng bước qua một sự kiện

Ví dụ:

~~~json
{"eventId":" A-7 ","tenantId":" ACME ","customerId":" C-09 ","kind":" Refund ","amount":"1.2","occurredAt":"2026-12-02T08:00:00Z"}
~~~

Theo pipeline:

| Bước | Giá trị quan sát | Giải thích |
| --- | --- | --- |
| Parse | Một object có sáu string field. | Chỉ mới hợp cú pháp JSON. |
| Normalize | `eventId=a-7`, `tenantId=acme`, `customerId=c-09`, `kind=refund`, `amount=1.2`. | Trim và lower theo contract. |
| Validate | `amountCents=120n`, `day=2026-12-02`. | Không dùng float để tính tiền; timestamp UTC hợp lệ. |
| Dedup | Khóa `["acme","a-7"]`. | Kiểm tra đã thấy cùng event chưa. |
| Aggregate | `refundsCents+=120n`, `netCents-=120n`. | Sự kiện refund làm net giảm. |
| Output | `"refundsCents":"120"` và `"netCents":"-120"`. | String dễ serialize JSON, không mất precision. |

### Tại sao không aggregate trước khi dedup?

Vì một event được gửi lại ba lần sẽ làm gross/refund tăng ba lần. Nếu chỉ kiểm tra duplicate **sau** khi đã mutate aggregate, hệ phải rollback phép cộng hoặc dựng lại từ source. Việc đặt dedup **trước aggregate** làm bất biến dễ giữ:

\[
\text{mỗi canonical event ID hợp lệ}
\rightarrow
\text{tối đa một lần áp vào aggregate}.
\]

**Đây không phải bảo đảm exactly-once end-to-end** khi có process crash. Trong lab, `seen` chỉ sống trong một lần gọi `ingestNDJSON`; restart hoặc ingest file khác làm mất lịch sử. Production cần lưu idempotency state/checkpoint trong một phạm vi giao dịch phù hợp.

## 20. Tính đúng: bốn lớp kiểm tra khác nhau

| Lớp | Ví dụ | Lỗi phát hiện |
| --- | --- | --- |
| **Schema/miền** | `amount` phải là string decimal, timestamp UTC canonical. | Coercion, field thừa/thiếu, ngày không tồn tại. |
| **Invariants** | `net=gross−refunds`, `accepted+duplicate+rejected=processed nonblank lines`. | Sai phép cộng hoặc đếm sai. |
| **Metamorphic properties** | Thêm bản sao y hệt không đổi `groups`. | Đếm lặp sau retry. |
| **Reference model** | Tính lại tổng từ một danh sách sự kiện đã chuẩn bằng cách đơn giản. | Cả pipeline và output có thể sai theo cách mà một invariant không phát hiện. |

### Một invariant về số dòng

Với một input có P dòng không rỗng, không vượt giới hạn toàn job:

\[
P=\text{accepted}+\text{duplicate}+\text{rejected}.
\]

Trong mã, duplicate giống nhau được **phân loại riêng**, không nằm trong accepted. Vì vậy nếu bạn báo “processed” như thể nó bằng accepted thì sẽ che những dòng bị từ chối.

### Đừng để invariant quá yếu

Chỉ kiểm tra `net = gross−refunds` không phát hiện một bug **bỏ sót sale** nếu cả `gross` và `net` đều giảm cùng lượng. Cần thêm:

- Golden fixtures có expected độc lập.
- Đếm số ID mới, số nhóm và tổng từng tenant.
- Kiểm tra map theo key (tenant/customer/day), không chỉ tổng toàn hệ.
- Mutation testing: cố ý bỏ một lần cộng và xem test có FAIL không.

## 21. Bài tập kiểm thử thuộc tính với dữ liệu sinh

Bạn có thể tạo một tập event có ID duy nhất, amount hợp lệ và timestamp cố định. Các thuộc tính gợi ý:

1. **Permutation invariance khi không conflict:** đổi thứ tự các sự kiện không đổi danh sách nhóm đã canonicalize.
2. **Idempotence trong một job:** thêm lại một event đã tồn tại làm `duplicate` tăng đúng một và `groups` không đổi.
3. **Partition by tenant:** thêm một tenant mới với eventId trùng tenant cũ không thay tổng tenant cũ.
4. **Conservation:** tổng `netCents` của mọi nhóm bằng tổng signed cents của các unique accepted events.
5. **Round-trip money:** với số xu nguyên bất kỳ trong miền bài tập, parse lại `displayCents(cents)` phải trả đúng lượng xu dương nếu cents dương; với số âm, phải định nghĩa parser riêng vì input `amount` cấm âm.
6. **Boundary:** ngày 29/02 chỉ hợp lệ ở năm nhuận; id length 32 pass nếu ký tự đúng, length 33 fail.

### Pseudocode generator

~~~text
for seed in seeds:
    events = generateValidUniqueEvents(seed)
    report1 = ingest(events)
    report2 = ingest(shuffle(events, seed))
    assert report1.groups == report2.groups

    pick = chooseOne(events)
    report3 = ingest(events + [pick])
    assert report3.groups == report1.groups
    assert report3.duplicate == report1.duplicate + 1
~~~

Để test có giá trị, generator phải thực sự sinh **giá trị khác nhau, ngày ranh giới, nhiều tenant và nhóm**, không chỉ một dãy amount bằng 1.00. Lưu seed và phản ví dụ tối thiểu khi test fail; nếu dùng một framework PBT chuyên dụng, cần thiết kế shrinker giữ tính hợp lệ của ID và timestamp.

**Tiền đề bắt buộc:** với input có **conflicting duplicates**, chính sách first-valid-event-wins phụ thuộc thứ tự; không áp property permutation invariance một cách vô điều kiện.

## 22. Thiết kế trạng thái trung gian theo tư duy DOP

Một vấn đề dễ gặp là dùng một object vừa chứa raw string, normalized string, lỗi validation, aggregate và trạng thái UI:

~~~javascript
// Phản diện: trộn nhiều vòng đời và tầng hợp đồng.
const row = {
  rawAmount: "12.50",
  amount: 12.5,
  cents: 1250n,
  error: null,
  selected: true,
  totalSoFar: 1250n
};
~~~

Nhược điểm:

- Có ba nguồn biểu diễn của cùng số tiền, dễ lệch sau khi sửa.
- Khó biết field nào được phép thay đổi ở giai đoạn nào.
- Phải giữ raw payload rất lâu dù chỉ cần canonical event.
- Vòng tổng hợp phải mang thêm error/selection metadata không dùng.

Thiết kế đã viết tách:

~~~text
Raw line (string)
  ↓ parse
Unknown JSON (short-lived)
  ↓ normalize
Normalized strings (short-lived)
  ↓ validate
Canonical event {ids, kind, cents: bigint, occurredAt}
  ↓ dedup
Aggregate map {groupKey -> totals}
  ↓ serialize
Report JSON-safe strings
~~~

Mỗi stage chỉ mang dữ liệu cần cho stage tiếp theo. Đây là **tách xử lý khỏi biểu diễn và giới hạn trạng thái biến đổi**; lợi ích đầu tiên là dễ hiểu và đúng, lợi ích bộ nhớ/hiệu năng cần đo.

## 23. Vì sao không phải tất cả các bản trung gian đều là “lưu trùng”?

Trong code lab:

- `raw text` tồn tại để parse và đối chiếu dòng lỗi.
- `normalized` là giá trị tạm trước validate.
- `canonical event` tồn tại trong một iteration, được dùng để tính.
- `seen` lưu fingerprint cần cho idempotency trong job.
- `groups` lưu aggregate sẽ xuất ra kết quả.

Chúng tồn tại **vì các trách nhiệm khác nhau**. Nhưng nếu hệ giữ toàn bộ raw events, normalized events, canonical events, object rows và SoA columns **đến khi job kết thúc**, memory amplification có thể tăng rất lớn mà không thêm giá trị.

### Ownership và lifetime

| Dữ liệu | Chủ sở hữu | Vòng đời nên có trong lab |
| --- | --- | --- |
| Input string | Hàm ingest/caller | Suốt lần gọi; có thể thay bằng streaming. |
| JSON object raw | Một iteration | Sau validate có thể cho GC thu hồi. |
| Normalized object | Một iteration | Không cần giữ sau khi tạo domain event. |
| Canonical event | Một iteration | Chỉ phục vụ dedup/aggregate; fingerprint được giữ. |
| Seen Map | Ingest job | Suốt job để dedup xuyên mọi dòng. |
| Group Map | Ingest job | Suốt job; kích thước theo số nhóm. |
| Errors | Ingest job | Theo số lỗi; production có thể cap diagnostics. |
| Report | Caller | Theo nhu cầu API/retention. |

**Một đối tượng có scope ngắn không tự bảo đảm zero allocation**. Runtime có thể cấp phát object tạm hoặc tối ưu chúng; dùng profiler để đo allocation rate và GC, không tự suy từ số biểu thức object literal.

## 24. Nút thắt đầu tiên khi file tăng đến hàng triệu dòng

Bản demo gọi:

~~~javascript
const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
~~~

Điều này có nghĩa:

- **Toàn bộ text** đã có trong bộ nhớ trước khi parse.
- `split` tạo danh sách dòng, có overhead tham chiếu/string.
- `seen` vẫn giữ một entry/fingerprint cho mỗi unique event.
- `groups` giữ một entry cho mỗi nhóm.
- `errors` có thể lớn tương đương số dòng lỗi.

Không được mô tả chương trình là **O(1) memory** chỉ vì nó xử lý mỗi dòng trong một vòng `for`.

Gọi:

- `N`: số event.
- `G`: số nhóm.
- `E`: số dòng lỗi.

Bộ nhớ thực tế xấp xỉ có các thành phần:

\[
M \sim M_{\text{text}}
+M_{\text{line list}}
+O(N)\_{\text{dedup}}
+O(G)\_{\text{aggregates}}
+O(E)\_{\text{diagnostics}}.
\]

Ký hiệu `O(N)` nói **tốc độ tăng tương đối**, không cho biết byte chính xác của `Map` hoặc heap JS. Cần benchmark/profiler cho số liệu thực.

## 25. Streaming NDJSON: giảm bộ nhớ input, không làm mất dedup

Khi chuyển sang streaming, phần đọc nguồn có thể theo:

~~~mermaid
flowchart TD
    A["File/network stream"] --> B["Giải mã UTF-8 tăng dần"]
    B --> C["Tách dòng với giới hạn byte"]
    C --> D["Parse + normalize + validate"]
    D --> E["Shared dedup state theo job"]
    E --> F["Shared aggregate state theo job"]
    F --> G["Flush/checkpoint + output"]
~~~

Trong Node.js, `readline` kết hợp với `fs.createReadStream` có thể phát từng dòng:

~~~javascript
// Ví dụ kỹ thuật riêng cho streaming I/O, không ghép vào
// file ingest-lab.mjs của mục 13–18.
import { createReadStream } from "node:fs";
import { createInterface } from "node:readline";

async function visitLines(filePath, handleLine) {
  const source = createReadStream(filePath, {
    encoding: "utf8",
    highWaterMark: 64 * 1024
  });
  const lines = createInterface({
    input: source,
    crlfDelay: Infinity
  });

  let lineNumber = 0;
  try {
    for await (const line of lines) {
      lineNumber++;
      await handleLine(line, lineNumber);
    }
  } finally {
    lines.close();
    source.destroy();
  }
}
~~~

**Chú ý:** đây chỉ là adapter để **đọc từng dòng**; bạn phải refactor logic của `ingestNDJSON` thành một `acceptLine(sharedState,line,lineNumber)` được gọi qua `handleLine`, thay vì gọi lại `ingestNDJSON(line)` cho từng dòng. Nếu tạo `new Map()` trong mỗi lời gọi, dedup sẽ **mất hiệu lực xuyên dòng**.

### Giới hạn quan trọng của ví dụ streaming

- `readline` có thể giữ một dòng rất lớn trong memory; `highWaterMark` **không phải giới hạn chiều dài một dòng**.
- `line.length` đếm **UTF-16 code units**, không nhất thiết đúng số byte UTF-8. Bản production cần **giới hạn byte đầu vào/dòng** trong bộ tách dòng phù hợp.
- Cần định nghĩa cách xử lý dòng cuối không có newline, BOM, CRLF và đoạn UTF-8 bị cắt/hỏng.
- Với network source, cần timeout, abort/cancellation, backpressure và chính sách resume.
- Nếu `handleLine` có I/O, `await` trong vòng là **xử lý tuần tự có backpressure**. Thay bằng `Promise.all` vô hạn có thể phá thứ tự, tăng memory và gây conflict race.

**Streaming không tự giải quyết tính đúng của log/checkpoint sau crash**. Nó chỉ thay đổi cách đưa byte tới parser.

## 26. Batching: gộp các tổng cục bộ có đúng không?

Khi dữ liệu lớn, có thể chia 10.000 sự kiện thành những batch 1.000 sự kiện để giảm overhead, giới hạn buffer và tận dụng locality. Với **các sự kiện đã được chuẩn hóa, valid và deduplicated toàn job**, phép tổng:

\[
S=\sum_{i=1}^{N}s_i
=\sum_{b=1}^{B}\left(\sum_{i\in b}s_i\right)
\]

đúng trong số học nguyên `bigint`. Vì phép cộng số nguyên có tính kết hợp và giao hoán, có thể merge các partial group maps theo khóa **nếu dữ liệu được phân đủ/không trùng**.

### Lỗi khi chia batch trước dedup

~~~text
Batch 1: event ord-1, amount 12.50
Batch 2: event ord-1, amount 12.50

Local dedup ở batch 1: chấp nhận 1
Local dedup ở batch 2: chấp nhận 1

Merge sums: 25.00  ← SAI, đúng phải là 12.50.
~~~

Do đó phải có một **cơ chế dedup toàn phạm vi giao việc** trước khi các tổng cục bộ được coi là độc lập, hoặc phải dùng protocol phân vùng bảo đảm **tất cả event cùng tenant/eventId đi tới cùng owner**.

### Các chiến lược phù hợp

1. **Dedup toàn cục trước, rồi partition:** đơn giản về semantics nhưng có thể là bottleneck.
2. **Partition theo (tenant,eventId):** mọi bản sao của cùng event đi cùng worker, sau đó tổng hợp theo (tenant,customer,day) bằng merge; cần một bước shuffle/merge.
3. **Persistent idempotency store:** chấp nhận event thông qua một thao tác duy nhất có tính giao dịch trước khi phát event cho aggregator.
4. **Nguồn đảm bảo event IDs duy nhất:** chỉ tin khi có **hợp đồng và bằng chứng**, không tự giả định.

### Bài toán giảm số round-trip

Batch apply có thể tiết kiệm số lần truy cập Map/DB, network round-trip và serialization. Tuy nhiên batch quá lớn có thể làm **peak RAM, latency chờ và thời gian rollback** tăng. Chọn batch size dựa trên throughput, p95/p99, queue length, GC và giới hạn memory, không chỉ số sự kiện/giây.

## 27. Gộp partial aggregates với một luật rõ

Khi các event đã được chia hợp lệ, một nhóm aggregate:

~~~text
{key, eventCount, grossSalesCents, refundsCents, netCents}
~~~

có phép gộp:

\[
(n_1,g_1,r_1,t_1)\oplus(n_2,g_2,r_2,t_2)
=(n_1+n_2,\ g_1+g_2,\ r_1+r_2,\ t_1+t_2).
\]

Phần tử đơn vị:

\[
e=(0,0,0,0).
\]

Với `bigint` totals, phép gộp có tính kết hợp; nếu data được dedup và không thiếu, kết quả **không phụ thuộc thứ tự merge**. Nhưng các thuộc tính nghiệp vụ phải còn đúng:

\[
t=g-r.
\]

### Pseudocode merge

~~~text
for each partialMap:
    for (key, partial) in partialMap:
        result[key].eventCount += partial.eventCount
        result[key].gross += partial.gross
        result[key].refunds += partial.refunds
        result[key].net += partial.net

assert for every key: net == gross - refunds
~~~

**Không gộp hai partial aggregates chứa cùng một event được tính hai lần** rồi tin rằng tính kết hợp cứu được kết quả. Tính chất đại số của phép cộng **không thay thế chính sách exactly-once effect**.

### BigInt khác floating-point ở đây

Nếu đổi aggregate sang `number` floating-point và dùng nhiều worker, việc merge khác thứ tự có thể làm kết quả khác do rounding:

~~~javascript
console.log((1e16 + -1e16) + 1); // 1
console.log((1e16 + 1) + -1e16); // 0
~~~

Vì vậy việc dùng `bigint` không chỉ bảo vệ cents mà còn làm phép merge totals dễ kiểm chứng khi song song hóa.

## 28. Checkpoint và idempotency xuyên nhiều lần chạy

Giả sử process đã aggregate các event đến dòng 500, sau đó crash trước khi xác nhận thành công. Khi restart, nó có thể đọc lại một phần hoặc toàn bộ dữ liệu:

~~~text
Run 1:
  source read 1..500
  aggregate tới 500
  crash trước ACK

Run 2:
  source replay 480..1000
  nếu không biết 480..500 đã áp: tổng tăng hai lần.
~~~

Một checkpoint chỉ lưu `lastLine=500` **không đủ** nếu:

- File nguồn bị sửa/reorder, line 500 không còn là cùng event.
- State aggregate và checkpoint không được commit cùng nhau.
- Reader có thể bỏ qua dòng lỗi mà checkpoint lại giả định mọi dòng đã áp.
- Batch nhiều event được ghi một phần khi crash.

### Thiết kế bền vững cần cân nhắc

- **Source identity:** file version/hash, stream partition/offset hoặc transaction sequence có nghĩa.
- **Atomicity:** persist aggregate/idempotency state và checkpoint trong một transaction hoặc dùng một giao thức bù/khôi phục.
- **Idempotency:** một event ID chỉ tạo một hiệu ứng dù có replay.
- **Schema version:** event format nào đã được parse; cách migrate khi schema đổi.
- **Replay:** có thể phát lại từ durable source để rebuild output và kiểm tra.
- **Failure policy:** khi nào reject, quarantine, retry, hoặc fail cả job.

Một giải pháp phổ biến là **transactional insert event ID với unique constraint**, rồi cộng aggregate trong cùng transaction. Cách khác lưu event log có thẩm quyền và tính lại read model khi cần. Mỗi cách có chi phí write/read/retention khác nhau.

**Không mô tả một `Set` trong RAM là hệ thống exactly-once**: state biến mất sau restart và không atomic với external database/message broker.

## 29. Dữ liệu nhập có thể đến sai thứ tự thời gian

Một event `occurredAt=2026-12-01` có thể được gửi tới dịch vụ sau một event `occurredAt=2026-12-02` vì mạng, retry hoặc batch chậm. Với bài toán **tổng hợp theo ngày sự kiện**, pipeline hiện tại không yêu cầu input có thứ tự thời gian. Đầu ra sắp theo `tenant/customer/day` cho tính xác định.

Nếu nghiệp vụ cần **số dư theo từng thời điểm** hoặc điều kiện “refund chỉ được phép sau sale đã tồn tại”, order/causal relationship sẽ quan trọng. Khi đó:

~~~text
sale(id=10) -> refund(originalId=10)
~~~

cần có thêm **reference to original transaction, lifecycle, sequence/version** và chính sách xử lý out-of-order. Một phép group-by tổng quát **không thể chứng minh giao dịch refund hợp lệ** nếu schema không cung cấp thông tin đó.

### Event time khác processing time

- **Event time:** `occurredAt` trong event, do nguồn công bố theo schema.
- **Processing time:** lúc pipeline nhận/xử lý event.
- **Ingestion time:** lúc sự kiện được lưu nhận trong hệ ingest.

Nếu nhóm theo processing time thay vì event time, dữ liệu trễ có thể chuyển sang ngày khác. Nếu yêu cầu báo cáo tháng/quý, phải định nghĩa **cửa sổ thời gian, late arrivals, watermark và policy sửa báo cáo**.

**Bài lab chọn group theo event time UTC**, không tự suy thêm chính sách watermark.

## 30. Vấn đề normalizer dưới góc độ bảo mật và danh tính

Lấy `trim + toLowerCase` có vẻ vô hại, nhưng với ID:

~~~text
"ACME" và "acme" -> "acme"
~~~

chúng chỉ nên được gộp khi hệ nguồn và hợp đồng **công nhận chúng tương đương**. Một số identifier thực là case-sensitive. Nếu tự lowercase một token ký số hoặc path có ý nghĩa phân biệt hoa/thường, có thể tạo **collision hoặc lỗi phân quyền**.

### Nguyên tắc

1. Quy định **canonical ID** ở ranh giới có thẩm quyền.
2. Kiểm tra tenant/authorization **trước khi** đưa dữ liệu sang vùng không được phép.
3. Không lấy customer ID từ payload để tự quyết định người dùng có quyền với tenant đó.
4. Không tự dùng Unicode NFKC hoặc bỏ dấu làm chuẩn cho security-sensitive identifier.
5. Không dùng việc normalize để thay đổi semantics của amount, timezone hoặc currency.
6. Cân nhắc lưu **raw input có kiểm soát** cho audit khi được phép, nhưng đừng giữ/ghi thừa PII.

**Trong ví dụ lab**, canonicalization chỉ áp cho các ID dạng ASCII của dữ liệu nhập, không phải bằng chứng rằng người gửi được phép sử dụng `tenantId`. Production cần xác thực nguồn/authorization độc lập.

## 31. Chính sách bỏ qua dòng lỗi hay từ chối toàn batch?

Hai phương án:

| Phương án | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| **Best-effort per line** (lab) | Tiếp tục xử lý những sự kiện tốt; dễ tạo báo cáo lỗi chi tiết. | Bản báo cáo có thể không đầy đủ; cần thông báo dữ liệu bị loại. |
| **Fail-fast/atomic batch** | Không xuất kết quả một phần khi một hàng không hợp lệ. | Dữ liệu tốt bị giữ lại; cần cơ chế sửa và gửi lại. |
| **Quarantine invalid records** | Có thể xem xét và khắc phục riêng. | Thêm storage, retention, bảo mật và replay policy. |
| **Dead-letter + retry** | Quản lý lỗi tạm thời của hệ thống. | Không nên retry vô hạn input sai vĩnh viễn. |

**Không có chính sách đúng cho mọi hệ.** Một dashboard thống kê thử nghiệm có thể chấp nhận `rejected>0` và báo completeness. Một sổ cái tài chính có thể yêu cầu transaction chính xác, đối chiếu với nguồn và không được publish báo cáo thiếu dòng mà không ghi trạng thái bất toàn.

### Hai loại lỗi cần phân biệt

- **Data error:** thiếu trường, sai kiểu, amount bất hợp lệ, ngày sai, conflict ID.
- **System error:** hết bộ nhớ, storage không sẵn sàng, lỗi logic nội bộ, IO timeout.

Mã lab từ chối lỗi dữ liệu theo dòng nhưng **ném lại lỗi hệ thống**. Nếu bắt mọi exception rồi ghi thành `INVALID_INPUT`, một lỗi lập trình có thể làm bạn mất dữ liệu mà không nhận ra.

## 32. Đo chất lượng dữ liệu thay vì chỉ đo tốc độ

Trước khi tối ưu, cần biết:

- Bao nhiêu dòng được nhận và bị từ chối?
- Lỗi phổ biến nhất là gì?
- Duplicate rate tăng vì retry hay vì producer sai?
- Conflict cùng ID có tăng theo phiên bản nguồn?
- Có bao nhiêu nhóm output, và một tenant/customer có quá nhiều event không?
- Có timestamp quá cũ/quá tương lai so với policy?
- Bao nhiêu lần phải replay/quarantine?

Một báo cáo chỉ nêu throughput `200.000 rows/s` nhưng **5% amount bị từ chối** không đủ để đánh giá chất lượng pipeline.

### Metric gợi ý

| Metric | Cách hiểu |
| --- | --- |
| `acceptedCount` | Số event unique đã được aggregate. |
| `duplicateCount` | Số bản sao canonical bị bỏ. |
| `rejectedCountByCode` | Số lỗi từng loại. |
| `conflictRate` | Conflict trên số event đã xét theo định nghĩa. |
| `lineParseLatency` | Thời gian parse/validate. |
| `aggregateLatency` | Thời gian update nhóm. |
| `groupCardinality` | Số khóa (tenant,customer,day). |
| `inputBytes` | Byte nguồn nhận; không bằng heap allocations. |
| `peakRSS` và `GC time` | Chi phí tài nguyên runtime. |
| `checkpointLag` | Độ trễ theo offset/version nếu có. |

**Không ghi raw event vào metric label**: tenant ID có thể được dùng như nhãn với giới hạn cardinality và chính sách privacy thích hợp, nhưng event ID/customer ID thường tạo cardinality cực lớn hoặc chứa dữ liệu nhạy cảm.

## 33. Benchmark đúng phạm vi: không so hai workload khác nghĩa

Đối với pipeline này, có ít nhất ba phép đo:

1. **End-to-end in-memory:** từ NDJSON string → JSON-safe report, gồm parse, normalize, validate, dedup và aggregate.
2. **Kernel aggregation:** từ event canonical đã validated → group Map, không tính parse/dedup.
3. **File streaming:** từ byte file → decode, read lines, parse, report và checkpoint tùy phạm vi.

Nếu tối ưu aggregator làm nhanh 3× nhưng parse chiếm 90% tổng thời gian, end-to-end có thể thay đổi rất ít. Theo mô hình Amdahl, nếu 10% tổng thời gian được tăng tốc 3×:

\[
S=\frac{1}{0.9+0.1/3}\approx1.071.
\]

Toàn pipeline chỉ tăng tốc khoảng **1,071×** trong mô hình đơn giản, không phải 3×.

### Kiểm soát dead-code elimination/constant folding

Trong benchmark CPU:

- Dùng input runtime có phân bố hợp lý; không chỉ 100.000 bản ghi giống hệt.
- **Consume kết quả** và kiểm tra expected output sau phép đo.
- Không đặt `console.log` vào vòng lặp từng sự kiện.
- Warm-up/runtime JIT, đo nhiều mẫu và báo biến thiên.
- Không dùng một mẫu nhanh nhất để quyết định.
- Không để hai phiên bản xử lý khác số valid/invalid/duplicates.

**Đừng tuyên bố đã thực hiện benchmark nếu chưa thực sự chạy và lưu kết quả đo**. Ví dụ phía dưới là công cụ thực hành; bài học không cung cấp số liệu hiệu năng giả như thể đã chạy máy.

## 34. Tách đo parse/normalize/aggregate như thế nào?

Một bảng dự kiến:

| Stage | Input/Output | Đơn vị đo | Điều cần giữ như nhau |
| --- | --- | --- | --- |
| Parse | NDJSON line → object | µs/line | Cùng JSON và kích thước. |
| Normalize | Raw object → canonical strings | µs/event | Cùng quy tắc trim/ID. |
| Validate | Canonical → domain event | µs/event | Cùng miền, số lỗi và loại lỗi. |
| Dedup | Domain event → accept/duplicate/conflict | µs/event | Cùng phân bố khóa trùng và policy. |
| Aggregate | Unique valid event → group update | µs/event | Cùng cardinality, tiền, kết quả. |
| Full pipeline | NDJSON → report | ms/job | Cùng dữ liệu, output và chính sách lỗi. |

Các stage không nhất thiết cộng tuyến tính trong runtime thật: chúng có thể được fused/batched, JIT tối ưu across calls và CPU cache có reuse khác. Instrumentation per-event có overhead; nên kết hợp **đo end-to-end**, đo stage ở khối đủ lớn và profiler.

### Khi dùng nhiều benchmark

1. Dùng **cùng bộ dữ liệu** cho baseline và candidate.
2. So JSON-safe reports và error counters trước timing.
3. Ghi Node version, OS, CPU, N, tỷ lệ duplicate/error và group cardinality.
4. Chạy warm-up, đo nhiều iteration/process.
5. Ghi trung vị và phân bố, không gán một speedup khi biến thiên lớn.
6. Đo cả allocated bytes và peak RSS nếu thay đổi layout/materialization.

## 35. Từ object events sang dữ liệu dạng cột: có nên làm ngay?

Trong lab, canonical event là một object:

~~~javascript
{
  tenantId: "acme",
  customerId: "c-01",
  eventId: "ord-1",
  kind: "sale",
  amountCents: 1250n,
  occurredAt: "2026-12-01T10:00:00Z",
  day: "2026-12-01"
}
~~~

Nếu một kernel phải xử lý **nhiều event hợp lệ cùng lúc**, có thể chuyển sang bố trí theo cột:

~~~text
tenantCode[]    : int dictionary ID
customerCode[]  : int dictionary ID
dayCode[]       : int dictionary ID
kindCode[]      : uint8 (sale/refund)
amountCents[]   : bigint values
~~~

Lợi ích tiềm năng:

- Chỉ đọc cột cần cho một phép tính, giảm trường lạnh.
- Group/scan theo batch có thể giảm overhead object reference.
- Dictionary-encode ID lặp để giảm payload string.
- Khi dữ liệu là kiểu primitive phù hợp, có thể khai thác cache locality và SIMD ở các kernel thích hợp.

**Nhưng bài lab không bắt buộc SoA** vì công việc chính là **parse JSON, validate chuỗi/regex, tra cứu khóa và group với bigint**. Những phần này thường không tự vector hóa thành một vòng SIMD đơn giản. Chuyển sang cột còn tốn **mã hóa dictionary, buffer capacity, ánh xạ ID và chi phí conversion**.

### Cẩn thận với `BigInt64Array`

`BigInt64Array` chứa **số nguyên có dấu 64-bit**, không giữ số `bigint` tùy ý lớn. Một giá trị vượt miền 64-bit có thể bị chuyển theo semantics typed array 64-bit, gây mất độ chính xác của tổng/giá trị nếu không có ràng buộc. Chỉ dùng khi:

1. Hợp đồng amount/tổng bảo đảm nằm trong miền.
2. Các phép cộng được kiểm tra overflow hoặc dùng accumulator `bigint` không bị giới hạn.
3. Test các giá trị biên và đường chuyển đổi.

Với domain event có amount `bigint` và số nhóm lớn, **một mảng JS `bigint[]`** không chắc có lợi về bộ nhớ hơn object layout; phải đo.

## 36. Làm ít vật chất hóa hơn trước khi đổi layout

Trong nhiều pipeline, một thay đổi đơn giản đã đem lại lợi ích:

~~~text
Baseline:
  parse all lines -> rawObjects[]
  normalize all -> normalizedObjects[]
  validate all -> canonicalEvents[]
  dedup all -> uniqueEvents[]
  group all -> groups

Fused single-pass:
  for each line:
      parse -> normalize -> validate -> dedup -> aggregate
  keep only seenMap + groupMap + diagnostics
~~~

Bản lab đã chọn **fused single-pass**: không giữ bốn mảng trung gian trên toàn job. Dù tạo object tạm cho một dòng, lifetime ngắn hơn và memory peak thường có tiềm năng thấp hơn.

### Tính đúng khi fusion

Không được thay đổi những ranh giới mang nghĩa nghiệp vụ:

- Validate trước khi dedup theo chính sách của lab.
- Dedup trước khi mutate aggregate.
- Tenant nằm trong khóa namespace.
- Lỗi riêng từng dòng không làm mất offset/line number.
- Không bỏ kiểm tra ngày/amount chỉ vì “chưa cần trong group”.
- Kết quả được sắp canonical trước xuất report.

**Fusion không có nghĩa trộn tất cả code vào một hàm khổng lồ.** Có thể giữ các hàm nhỏ thuần rồi gọi trong một vòng đọc; JIT có thể inline khi phù hợp. Tính dễ kiểm thử vẫn quan trọng hơn vi tối ưu chưa đo.

## 37. Song song hóa: một bảng quyết định phân vùng

Giả sử muốn dùng worker threads/processes để tăng throughput. Bài toán có hai khóa:

1. **Khóa dedup**: `(tenantId,eventId)`.
2. **Khóa group**: `(tenantId,customerId,day)`.

Chúng **không giống nhau**. Một chiến lược khả thi:

~~~mermaid
flowchart TD
    A["Input bytes + line offsets"] --> B["Parse / normalize / validate"]
    B --> C["Partition theo hash(tenant,eventId)"]
    C --> D["Worker 0: dedup"]
    C --> E["Worker 1: dedup"]
    C --> F["Worker K: dedup"]
    D --> G["Accepted unique events"]
    E --> G
    F --> G
    G --> H["Group partials theo tenant/customer/day"]
    H --> I["Merge totals bigint + canonical sort"]
~~~

Mỗi pair (tenant,eventId) **bắt buộc đến cùng owner** trong epoch, để mọi duplicate/conflict cùng được nhìn thấy. Sau khi có unique accepted events, có thể shuffle theo group key hoặc merge các partial group maps.

### Những điều phải giữ khi parallel

- **Output completeness:** mỗi dòng được phân loại chính xác một lần.
- **Duplicate ownership:** mọi bản sao cùng key tới cùng partition.
- **Conflict policy:** “first valid wins” cần một thứ tự đầu vào **được định nghĩa**; nếu worker hoàn thành khác thứ tự, không được lấy “arrives first at worker” làm thay thế thứ tự dòng khi contract nói first source line.
- **Line diagnostics:** error vẫn gắn số dòng nguồn, không gắn vị trí trong worker queue.
- **Bounded queues:** số event/byte đang chờ phải có cap.
- **Snapshot/commit:** không công bố group tổng trước khi toàn batch/window đã đạt consistency boundary.
- **Merging:** `bigint` totals có tính kết hợp, nhưng dedup state không thể được cộng như số.

### Nếu conflict được phép xuất hiện

Một protocol đơn giản là **chọn event hợp lệ có số dòng nhỏ nhất** trong cùng dedup key, và ghi conflict cho các event hợp lệ khác payload. Worker phải biết số dòng nguồn/offset, và việc chọn không được phụ thuộc thứ tự network arrival. Định nghĩa như vậy giúp kết quả **có tính xác định theo nguồn** khi xử lý song song.

**Không dùng `Promise.all` với một vòng tính đồng bộ để khẳng định CPU parallel**. Promise coordination có thể chồng lấp I/O, nhưng worker threads/processes mới là một trong những cơ chế triển khai CPU parallelism trên Node.js.

## 38. SIMD, ECS và tính cục bộ: học cách chọn chỗ tối ưu

Trong module DOP, SIMD/ECS là những công cụ quan trọng, nhưng **một pipeline text ingestion không phải mọi stage đều phù hợp**.

| Giai đoạn | Tính chất truy cập | Khả năng tối ưu |
| --- | --- | --- |
| Decode UTF-8/parse JSON | Chuỗi, escape, cấu trúc biến độ dài. | Dùng parser được tối ưu; có thể có vectorized parser chuyên dụng, nhưng không tự viết SIMD vội. |
| Trim/lowercase/ID regex | Chuỗi và ký tự, validation. | Cache rules, tránh normalize lặp, batch validation nếu có lợi. |
| Amount parse | Chuỗi → `bigint`. | Giảm chuyển kiểu lặp; giữ biểu diễn chuẩn lâu dài. |
| UTC timestamp validation | Chuỗi ngày chính xác. | Parser/validator rõ hợp đồng, hạn chế tạo Date khi có thể chứng minh tương đương. |
| Dedup Map | Hash/key lookup, random memory access. | Dictionary/interning, partition by key, tối ưu contention. |
| Group Map | Hash aggregation và `bigint`. | Partition/batch aggregation; memory theo key cardinality. |
| Scan numeric canonical columns | Dữ liệu primitive liên tiếp. | SoA/cache/SIMD nếu type và phép toán cho phép. |
| ECS world query | Entity/component theo archetype/chunk. | Chỉ duyệt component cần, batch traversal. |

### Vì sao ECS không phải layout tự nhiên cho một log giao dịch?

ECS hữu ích khi có **nhiều entity với tập component thay đổi theo thời gian** và các system thường xử lý tập entity chia sẻ component. Log giao dịch là **một chuỗi event**; áp ECS chỉ để lưu eventId/customerId có thể thêm entity lifecycle, index và structural mutation không cần thiết.

Nhưng cùng tư duy chọn **những cột được sử dụng, xử lý theo lô, tránh object trùng và giữ persistent identity** vẫn áp dụng tốt cho ingestion/analytics.

### Đo trước khi refactor

Nếu profiler cho thấy 60% thời gian ở `JSON.parse` và chỉ 5% ở aggregate, chuyển riêng group Map sang SoA khó đem lại speedup toàn hệ lớn. Nếu bottleneck là **group cardinality cao**, thiết kế dictionary keys/caching/partition có thể quan trọng hơn vectorization của phép cộng.

## 39. Mẫu thử kiểm tra hiệu năng có thể lặp lại

Không đưa vào chương trình chính ở mục 13–18; đây là gợi ý tạo **một benchmark riêng** sau khi toàn bộ test pass.

~~~javascript
import { performance } from "node:perf_hooks";

function median(samples) {
  const ordered = [...samples].sort((a, b) => a - b);
  return ordered[Math.floor(ordered.length / 2)];
}

function benchmarkIngest(ingest, input, rounds = 9) {
  const baseline = ingest(input);
  const signature = JSON.stringify({
    accepted: baseline.accepted,
    duplicate: baseline.duplicate,
    rejected: baseline.rejected,
    groups: baseline.groups,
    errors: baseline.errors
  });

  for (let warm = 0; warm < 5; warm++) {
    const value = ingest(input);
    if (JSON.stringify(value) !== JSON.stringify(baseline)) {
      throw new Error("Warm-up semantic mismatch");
    }
  }

  const samplesMs = [];
  let consumed = 0;
  for (let i = 0; i < rounds; i++) {
    const begin = performance.now();
    const value = ingest(input);
    const elapsed = performance.now() - begin;

    if (JSON.stringify(value) !== JSON.stringify(baseline)) {
      throw new Error("Output mismatch during benchmark");
    }
    consumed += value.accepted + value.groupCount;
    samplesMs.push(elapsed);
  }
  if (!signature) throw new Error("Missing report");
  return {
    medianMsPerJob: median(samplesMs),
    samplesMs,
    consumed
  };
}
~~~

### Phạm vi của benchmark

Mỗi lượt gọi `ingest(input)` làm **cả pipeline in-memory**, không đo việc đọc file từ SSD. Nó còn làm thêm `JSON.stringify` sau thời điểm được bấm giờ để **xác minh output**; chi phí kiểm tra không nằm trong elapsed. Số liệu trên chỉ để **thực hành phương pháp**, không tương đương với một công cụ benchmark production được hiệu chuẩn.

**Nếu hai phiên bản so sánh có chính sách lỗi khác nhau**, so thời gian của chúng là vô nghĩa cho bài toán “cùng công việc”. Phải so đúng JSON-safe output, error codes, accepted/rejected và idempotency behavior trước.

### Phép đo có thể bị nhiễu

- V8 warm-up/tiered optimization, garbage collection và JIT deoptimization.
- CPU frequency, nhiệt, OS scheduling và tiến trình nền.
- Input được giữ trong cache qua nhiều lần thử.
- `Map`/`string` allocation khác nhau giữa các iteration.
- Khác biệt số event, duplicate ratio và group cardinality.

Chạy nhiều process/seed, thử cả input lớn hơn cache, báo trung vị/độ dao động và kiểm tra peak RSS khi muốn ra quyết định kỹ thuật.

## 40. Quan sát write/read amplification khi lưu output

Giả sử hệ thực ghi:

1. Raw events vào durable log.
2. Canonical events vào DB.
3. Seen keys vào idempotency store.
4. Aggregates vào bảng nhóm.
5. Search/read cache cho dashboard.

Một event có thể phát sinh **nhiều write khác nhau**. Không nên mô tả đó là “dữ liệu trùng vô ích” trước khi biết bản nào phục vụ audit, recovery, idempotency hay query. Nhưng cũng không nên để mọi đội thêm một bản copy không có consumer.

### Bài tập inventory

| Bản dữ liệu | Vai trò | Phải giữ bao lâu? | Nguồn chuẩn? |
| --- | --- | --- | --- |
| Raw immutable log | Replay/audit nếu chính sách yêu cầu. | Theo retention. | Có thể là một nguồn durable có thẩm quyền. |
| Canonical event table | Validated event state. | Theo policy. | Có thể là nguồn chuẩn của query layer. |
| Seen ID index | Dedup. | Ít nhất theo idempotency window. | Derived/index hoặc transactional authority. |
| Aggregate view | Read model. | Rebuildable từ accepted events. | Thường là derived. |
| UI cache | Giảm read latency. | TTL/version bounded. | Không phải nguồn chuẩn. |

Nếu aggregate có thể rebuild từ canonical accepted events, ta cần định nghĩa **cách rebuild, log offset và version**, không mở thêm đường ghi tự do khiến group state có hai nguồn sự thật.

## 41. Debug theo dấu vết từng stage

Khi một báo cáo sai, đừng chỉnh ngay `aggregateEvent` mà chưa biết lỗi xảy ra ở đâu. Hãy theo một event cụ thể:

~~~text
Input line 87
  |
  +-- parse: success?
  |
  +-- normalize: ID/kind thành gì?
  |
  +-- validate: amountCents và day là gì?
  |
  +-- dedup: key nào? có match với ID trước đó?
  |
  +-- aggregate: group key nào? dấu sale/refund đúng?
  |
  +-- report: group có bị lọc/đổi thứ tự sai?
~~~

Một hướng điều tra:

| Triệu chứng | Khả năng cao | Test nên bổ sung |
| --- | --- | --- |
| Có ít accepted hơn input hợp lệ | Field validator quá chặt hoặc chính sách dedup sai. | Fixture đúng schema trên từng ranh giới. |
| Cùng event tính hai lần | Dedup state bị reset giữa batch hoặc khóa thiếu tenant. | Duplicate nằm ở hai batch/các thứ tự khác nhau. |
| Hai tenant bị gộp | Group key thiếu tenant. | Hai tenant cùng customerId/day. |
| Ngày nhóm sai một ngày | Dùng local time hoặc timezone conversion sai. | Dữ liệu sát 00:00 UTC. |
| Net tăng sau refund | Áp dấu sai cho refund. | Một refund độc lập, net âm. |
| Tổng tiền lệch vài xu | Dùng binary64 rồi làm tròn cuối. | 0.10, 0.20, nhiều giao dịch, giá trị lớn. |
| JSON output thất bại | Chưa serialize `bigint`. | Kiểm tra `JSON.stringify(report)`. |
| Kết quả đổi khi input hoán vị | Conflict first-wins, float reduction, thứ tự khác. | Tách test no-conflict và conflict. |
| OOM với số nhóm ít | `seen`/input/errors giữ quá nhiều dữ liệu. | File lớn, đo heap/retained data. |
| Duplicate count bất thường | Normalize ID hoặc fingerprint thiếu field. | Variants canonical và conflict. |

### Thu thập dấu vết an toàn

Trong môi trường thử nghiệm, có thể tạo diagnostic ở từng stage. Với production:

- Dùng `line/offset`, mã lỗi, version schema và correlation ID có phạm vi.
- Hạn chế log `amount`, `customerId` hoặc raw event nếu không có quyền/nhu cầu.
- Giữ metrics tổng hợp để tránh cardinality quá lớn.
- Đặt retention và quyền truy cập cho tệp lỗi/quarantine.

**Không biến một mã lỗi chung `INVALID_DATA` thành 10 dòng log raw chứa dữ liệu nhạy cảm** chỉ để debug thuận tiện.

## 42. Mở rộng thành transactional ingestion

Khi ingest vào DB, hai ghi dữ liệu liên quan:

1. Ghi nhận event ID + payload canonical là đã chấp nhận.
2. Cập nhật nhóm hoặc một outbox event cho read model.

Chúng cần một **consistency boundary** rõ. Một cách khái niệm:

~~~text
BEGIN TRANSACTION

  Validate canonical event.
  Attempt to insert (tenantId,eventId) into accepted_events.

  if ID absent:
      Insert event + apply aggregate delta (or write outbox).
  else if payload fingerprint identical:
      Record idempotent duplicate, do not aggregate.
  else:
      Reject as conflict, do not aggregate.

  Advance compatible source checkpoint if appropriate.

COMMIT TRANSACTION
~~~

**Không phải cứ viết hai SQL statement liên tiếp là atomic** nếu chúng không chạy trong cùng transaction có isolation phù hợp. Và **`ON CONFLICT DO NOTHING` đơn độc có thể che một payload xung đột**, vì nó chỉ biết unique key đã tồn tại mà chưa xác thực payload tương đương.

### Khi read model ở hệ thống khác

Nếu aggregate/search index nằm trong DB/service khác, transaction của source DB thường không thể cập nhật cả hai một cách atomic nếu không có giao thức giao dịch phân tán. Một thiết kế thông dụng:

- Ghi accepted event và **outbox record trong cùng transaction nguồn**.
- Publisher chuyển event ra message system.
- Consumer áp với idempotency, checkpoint và ordering thích hợp.
- Reconciliation định kỳ giữa source và read model.

**Transactional outbox không tự bảo đảm exactly-once delivery.** Consumer vẫn phải chịu được gửi lại, crash sau khi áp nhưng trước ACK và tình trạng log/chỉ mục bị trễ.

## 43. Các mở rộng nghiệp vụ không thể tự suy từ dữ liệu ban đầu

Nếu lab chuyển thành sản phẩm thực, có thể cần mở schema:

| Yêu cầu mới | Cần thêm gì? | Không được làm gì? |
| --- | --- | --- |
| Nhiều đồng tiền | `currency`, fraction digits/rules, group hoặc conversion policy. | Cộng USD, VND và JPY trực tiếp. |
| Hoàn tiền theo giao dịch gốc | `originalEventId`, kiểm tra sale tồn tại và số tiền còn có thể refund. | Coi mọi refund độc lập là đúng. |
| Sửa giao dịch | Event version/correction ID và state transition. | Ghi lại cùng eventId với amount mới rồi last-write-wins. |
| Ngày theo timezone cửa hàng | IANA timezone, DST rules, conversion theo event time. | Dùng timezone của server. |
| Sự kiện đến muộn | Watermark/window/revision policy. | Im lặng bỏ event cũ không có contract. |
| Chống gian lận/authorization | Nguồn xác thực, tenant permissions, audit. | Tin tenantId trong payload như một proof of access. |
| Strict duplicate JSON keys | Parser nhận diện key lặp. | Giả định `JSON.parse` tự từ chối. |
| Dữ liệu bí mật | Encryption, retention, logging redaction. | Ghi toàn bộ raw input vào logs thông thường. |
| Tỷ giá/thuế | Precision, rounding stage, versioned rates. | Nhân binary64 và làm tròn tùy ý cuối pipeline. |
| SLA realtime | Backpressure, queue, retry, metric lag và recovery. | Giữ một unbounded array các events trong RAM. |

**Mở rộng hợp đồng phải đi cùng migration và test.** Không chỉ thêm field vào report. Cần biết raw schema version nào đã parse, canonical event nào tương thích và cách rebuild aggregate cũ khi chính sách thay đổi.

## 44. Bộ bài tập thực hành

Mỗi bài nên có: một mô tả ngắn, test kỳ vọng và cách giải thích vì sao kết quả đúng. Có thể làm trên bản sao cá nhân của `ingest-lab.mjs`.

### Bài 1 — Chuẩn hóa ID

Input có `tenantId=" Foo_Bar "` và `tenantId="foo_bar"`. Hãy cho biết kết quả canonical và viết assertion.

**Đáp án:** Cả hai thành `foo_bar` theo quy tắc trim/lowercase ASCII; nếu chúng là cùng namespace, sẽ group cùng tenant.

### Bài 2 — Kiểm tra ký tự đầu

`customerId="9abc"` có được nhận không? Viết test dùng `expectRejected`.

**Đáp án:** Không. Regex yêu cầu bắt đầu bằng `[a-z]`. Nếu nghiệp vụ cho phép ID bắt đầu bằng số, phải cập nhật **hợp đồng và tests**, không chỉ bỏ validation.

### Bài 3 — Độ dài ID

Sinh một ID dài 32 ký tự và một ID dài 33 ký tự, cả hai bắt đầu bằng chữ ASCII. Kết quả?

**Đáp án:** 32 ký tự có thể hợp lệ; 33 bị từ chối `INVALID_ID`. Regex `{0,31}` tính **số ký tự còn lại sau ký tự đầu**.

### Bài 4 — Amount string và number

Vì sao input `"amount":12.50` bị từ chối, còn `"amount":"12.50"` được nhận?

**Đáp án:** Schema bắt buộc chuỗi decimal để áp regex chính xác, không nhận coercion từ binary64 JSON number.

### Bài 5 — Số có số 0 đầu

Input `"amount":"01.00"` bị từ chối. Hãy giải thích vì sao không tự bỏ số 0.

**Định hướng:** Contract định nghĩa canonical string rõ ràng; nếu nguồn cho phép leading zeros, cần thêm rule normalize có test để không che lỗi producer.

### Bài 6 — Refund làm net âm

Cho một nhóm chỉ có một refund `"0.50"`, không có sale. Kết quả `netCents`?

**Đáp án:** `"-50"`, `refundsCents="50"`, `grossSalesCents="0"`. Đây là kết quả tổng học của lab; nghiệp vụ production có thể từ chối refund không có sale gốc.

### Bài 7 — Chính xác với số lớn

Hai sale, mỗi sale `"9999999999.99"` thuộc cùng nhóm và eventId khác. Tổng gross?

**Đáp án:** `"1999999999998"` xu. `bigint` giữ được giá trị, không chuyển sang `number` trước khi serialize.

### Bài 8 — Ngày không tồn tại

So `2024-02-29T12:00:00Z` với `2026-02-29T12:00:00Z`.

**Đáp án:** 2024 là năm nhuận nên hợp lệ; 2026 không là năm nhuận nên invalid.

### Bài 9 — Ranh giới ngày

Hai sự kiện lúc `23:59:59Z` và `00:00:00Z` kế tiếp, cùng tenant/customer. Có bao nhiêu nhóm?

**Đáp án:** Hai nhóm nếu chúng thuộc hai ngày UTC khác nhau và các event đều valid/unique.

### Bài 10 — Duplicate khác kiểu trình bày

Một sự kiện `"amount":"1.2"` rồi gửi lại `"amount":"1.20"`, các field khác tương đương sau normalize. Có bị xem là conflict không?

**Đáp án:** Không. Cả hai parse thành `120n`, fingerprint canonical giống nhau; tăng duplicate chứ không thêm total.

### Bài 11 — Conflict

Hai event cùng tenant/eventId, amount lần lượt `"1.20"` và `"1.30"`. Khi xử lý theo thứ tự này, kết quả?

**Đáp án:** Dòng đầu accepted, dòng sau rejected `CONFLICTING_DUPLICATE_ID`. Khi đảo thứ tự, bản được chấp nhận thay đổi theo **first-valid-event-wins**, nên pipeline không có permutation invariance khi conflict.

### Bài 12 — Tenant scope

Hai tenant `acme` và `beta` đều có `eventId="ord-1"`. Số event được nhận nếu cả hai hợp lệ?

**Đáp án:** Hai, vì dedup key là (tenantId,eventId), không là eventId một mình.

### Bài 13 — Dòng JSON sai

NDJSON có ba dòng: valid, malformed JSON, valid. Chính sách best-effort tạo counters thế nào?

**Đáp án:** `accepted=2`, `rejected=1`, `duplicate=0` nếu hai event valid khác key; lỗi syntax mang đúng line number.

### Bài 14 — Nguồn rỗng

Input chỉ gồm các dòng trắng. Kết quả `groups`, `accepted`, `rejected`?

**Đáp án:** `[]`, `0`, `0`. Dòng trống không là event bị reject theo policy lab.

### Bài 15 — Field lạ

Producer thêm `"currency":"USD"`. Theo schema strict lab, phải xử lý thế nào?

**Đáp án:** `UNKNOWN_FIELD`. Nếu muốn hỗ trợ đa currency, cần sửa schema/parser/group policy và test, không âm thầm bỏ qua currency.

### Bài 16 — Idempotency xuyên batch

Event X nằm ở batch 1 và lại xuất hiện ở batch 2. Cả hai batch gọi `ingestNDJSON` riêng. Điều gì sai?

**Đáp án:** Mỗi hàm tạo `seen` mới nên X được accepted hai lần. Phải dùng shared/persistent dedup state hoặc partition/giao thức đảm bảo uniqueness.

### Bài 17 — Đổi thứ tự input

Với tập event valid, unique và không conflict, đảo thứ tự các dòng có đổi `groups` không?

**Đáp án:** Không, vì tổng bằng `bigint` và output được sort theo khóa. `errors`/line numbers có thể đổi nếu input có lỗi, nên property chỉ so những phần phù hợp tiền đề.

### Bài 18 — Source time và UTC

Producer gửi `2026-12-02T01:00:00+07:00` nhưng schema lab chỉ cho `Z`. Hệ nên tự nhận rồi group theo ngày nào?

**Đáp án:** Theo hợp đồng hiện tại phải **từ chối**. Nếu thêm offset support, cần parse chính xác instant rồi xác định **ngày UTC hoặc ngày nghiệp vụ** một cách tường minh.

### Bài 19 — Tại sao O(N) memory?

Một triệu event unique vào một nhóm. Vì sao group map nhỏ nhưng heap vẫn có thể lớn?

**Định hướng:** `seen` giữ gần một triệu key/fingerprint, input string và lines đã được materialize; `groups` nhỏ không quyết định tổng bộ nhớ.

### Bài 20 — Đếm byte thay vì chỉ số hàng

Hai file đều có 10.000 dòng; file A mỗi dòng 100 byte, file B mỗi dòng 10.000 byte. Có thể so chúng chỉ bằng “rows/s” không?

**Đáp án:** Không đủ. Cần bytes processed/s, distribution kích thước dòng, parse cost và memory peak; giới hạn của `MAX_LINE_CHARS` còn làm B bị reject nếu vượt ngưỡng.

### Bài 21 — Song song hóa an toàn

Đề xuất partition key cho dedup: theo `tenantId`, `eventId` hay `(tenantId,eventId)`?

**Định hướng:** Hash của **cặp (tenant,eventId)** giữ mọi duplicate cùng owner. Partition chỉ theo tenant cũng giữ được điều đó nhưng có thể skew mạnh nếu một tenant chiếm phần lớn traffic.

### Bài 22 — Checkpoint

Một process commit aggregate rồi crash trước ACK, sau đó nguồn replay 100 event. Cơ chế nào ngăn tính trùng?

**Định hướng:** Dedup state/idempotency **bền vững và atomic với commit hiệu ứng**, hoặc event log và read model có protocol replay idempotent. Map trong RAM không đủ.

### Bài 23 — Lỗi hệ thống khác lỗi dữ liệu

Nếu `aggregateEvent` vô tình ném `TypeError` vì code bug, có nên ghi `INVALID_AMOUNT` cho dòng đó rồi tiếp tục không?

**Đáp án:** Không. Đó là lỗi lập trình/hệ thống cần fail và điều tra; không được coi thành data rejection làm mất dòng âm thầm.

### Bài 24 — Refactor theo SoA

Hãy phác thảo dữ liệu dạng cột cho các canonical events: dùng dictionary code cho tenant/customer/day, kind mask và amount. Những chi phí mới cần đo?

**Định hướng:** Dictionary maps, encoding, capacity growth, conversion, typed-array bounds/overflow, index update, cache locality, GC và peak memory. Chỉ giữ nếu end-to-end workload cải thiện và tất cả outputs giữ nguyên.

### Bài 25 — Test chủ động tìm lỗi

Cố ý sửa `aggregateEvent`: nhánh refund cộng vào net thay vì trừ. Test nào sẽ fail ngay?

**Đáp án:** Happy-path fixture với sale 12.50, refund 2.25 kỳ vọng `netCents="1025"`; invariant `net=gross−refunds` cũng fail.

### Bài 26 — Quyết định kiến trúc

Một hệ nhận 500.000 event/ngày, 98% valid, 1% duplicate, 1% invalid, 100.000 group keys và có SLA cập nhật dashboard sau 5 giây. Lập kế hoạch chuyển từ file-in-memory sang streaming service.

**Định hướng:** Streaming UTF-8 với byte limits, validate/dedup persistent, checkpoint, batch apply, bounded queue, latency p95, group state store, quarantine/retry, schema versions, metrics lag, reconciliation và test replay/crash. Chọn trade-off theo đo thực và ngân sách, không chỉ thêm `readline` rồi coi như hoàn thành.

## 45. Rubric đánh giá bài lab (100 điểm)

Điểm chỉ dựa trên những kết quả **có thể kiểm tra được**, không dựa số dòng code hay một lời khẳng định “đã tối ưu”.

| Hạng mục | Điểm | Bằng chứng cần có |
| --- | ---: | --- |
| **Hợp đồng dữ liệu** | 15 | Schema rõ, ID namespace, thời gian UTC, amount decimal và lỗi được quy định. |
| **Normalize** | 10 | Chỉ thực hiện biến đổi được phép; không coercion im lặng; có test. |
| **Validation** | 15 | Kiểm tra kiểu, ID, amount, timestamp, missing/unknown fields và biên. |
| **Dedup + conflict** | 15 | Namespace tenant, fingerprint canonical, duplicate không tính lại, conflict rõ. |
| **Aggregate chính xác** | 15 | `bigint` cents, refund sign, grouped keys, sorted report, invariant. |
| **Kiểm thử tự động** | 15 | Happy path, bad inputs, duplicate, conflict, 2 tenant, ngày nhuận, empty. |
| **Đường đi dữ liệu DOP** | 10 | Phân tách stage, ownership/lifetime rõ, không giữ mảng trung gian vô ích. |
| **Diễn giải vận hành/hiệu năng** | 5 | Nêu giới hạn in-memory, streaming/dedup, memory và benchmark công bằng. |
| **Tổng** | **100** | |

### Các lỗi trọng yếu

Một số lỗi khiến phần tương ứng **chưa đạt**, dù chương trình không ném exception:

- Cộng bằng `number` rồi chỉ làm tròn đầu ra, không kiểm tra sai số tiền.
- Đếm lại duplicate hợp lệ.
- Gộp event từ tenant khác nhau.
- Chấp nhận date không tồn tại do parser rollover.
- Mặc định ID sau normalize là bằng chứng đã được authorization.
- Bỏ raw error mà không cho người dùng biết báo cáo đã mất dòng.
- Báo **“exactly once end-to-end”** chỉ từ một `Map` trong RAM.
- Đổi hai mã event conflict thành một bản “hợp lệ” dựa trên thứ tự thread chưa được đặc tả.

### Mức hoàn thành

- **Cơ bản:** chương trình chạy với 7 dòng mẫu, tạo đúng 3 nhóm, counters/lỗi chính xác.
- **Khá:** thêm test boundary, hoán vị no-conflict, duplicate across batches và golden amount cases.
- **Nâng cao:** streaming có giới hạn byte, persistent dedup/checkpoint, benchmark nhiều phân bố và khả năng replay/recovery.

Không yêu cầu mọi người học tự triển khai một database hay message broker để đạt mục tiêu cơ bản của bài.

## 46. Checklist trước khi kết luận pipeline đúng

### Hợp đồng và normalize

- [ ] Mọi field đã có **kiểu, miền và phạm vi định danh** rõ ràng.
- [ ] Chuẩn hóa ID/`kind` chỉ dùng các phép **được hợp đồng cho phép**.
- [ ] Không dùng coercion `String(x)` hoặc `Number(x)` cho raw input tùy ý.
- [ ] Timestamp UTC canonical, ngày không tồn tại và offset không hỗ trợ được xử lý đúng.
- [ ] Chuỗi amount được parse **chính xác** thành số xu nguyên.
- [ ] Strict schema quyết định rõ missing và unknown fields.

### Dedup và aggregation

- [ ] Tenant nằm trong cả khóa dedup và group.
- [ ] Duplicate canonical không thêm một lần tổng.
- [ ] Conflict cùng khóa nhưng khác nội dung có mã lỗi.
- [ ] Refund tăng `refundsCents` và giảm `netCents`.
- [ ] Mỗi group thỏa `net = gross−refunds`.
- [ ] Output `bigint` được chuyển thành string, không mất precision.
- [ ] Group ordering ổn định, không phụ thuộc thứ tự insert Map.
- [ ] Dòng lỗi có line number và code nhưng không log thừa input.

### Kiểm thử và an toàn

- [ ] Golden fixture có **expected output độc lập** và test tự động.
- [ ] Có trường hợp rỗng, một dòng, nhiều tenant, date boundary và amount boundary.
- [ ] Có test duplicate giống canonical và conflict khác payload.
- [ ] Các thuộc tính hoán vị được áp **đúng tiền đề no-conflict**.
- [ ] Lỗi hệ thống không bị che thành lỗi dữ liệu.
- [ ] In-memory limits, input bytes và resource caps được nhận diện.
- [ ] Có policy cho các event lỗi/không đầy đủ trước khi publish báo cáo.

### Thiết kế DOP, vận hành và hiệu năng

- [ ] Raw, normalized, canonical, dedup state và aggregates có **vòng đời/owner** rõ.
- [ ] Không giữ các bản sao AoS/SoA hoặc raw event array không có consumer.
- [ ] Batching/parallelism **không làm mất hiệu lực dedup** xuyên phạm vi.
- [ ] Với streaming có backpressure/timeout/cancellation và giới hạn dòng phù hợp.
- [ ] Restart/replay có idempotency/checkpoint đủ bền nếu hệ cam kết.
- [ ] Benchmark chỉ so **cùng dữ liệu, cùng semantics và cùng số operation**.
- [ ] Có cả metric chất lượng dữ liệu (error/duplicate) lẫn thời gian/bộ nhớ.
- [ ] Không suy rằng chuyển sang SoA hoặc SIMD luôn giúp parse JSON nhanh hơn.
- [ ] Có cách khôi phục, reconciliation và schema version khi chuyển lên production.

## 47. Tổng kết

Trong bài thực hành này, bạn đã xây dựng một pipeline có ý nghĩa đầy đủ:

\[
\text{NDJSON}
\xrightarrow{\text{parse}}
\text{unknown}
\xrightarrow{\text{normalize}}
\text{canonical strings}
\xrightarrow{\text{validate}}
\text{domain events}
\xrightarrow{\text{dedup}}
\text{unique events}
\xrightarrow{\text{aggregate}}
\text{report}.
\]

Những điều quan trọng nhất:

1. **Chuẩn hóa là biến đổi theo hợp đồng, không phải “sửa cho qua”.** Chỉ trim/lowercase những field và phạm vi đã được quy định; không tự ý sửa số tiền, timezone hoặc ID bảo mật.
2. **Xác thực là ranh giới tạo sự tin cậy.** Một object parse được chưa phải một domain event; timestamp, amount, namespace và kiểu phải được kiểm tra.
3. **Tiền cần biểu diễn chính xác.** `bigint` số xu cho phép cộng/trừ và merge totals không bị rounding kiểu binary64, nhưng cần serialize đúng và không trộn currency.
4. **Idempotency có phạm vi.** `seen` trong một job xử lý duplicate trong job, không tự bảo vệ crash, replay hay nhiều worker.
5. **Dedup trước aggregate.** Đó là ranh giới quyết định mỗi canonical event được tính tối đa một lần; conflict phải được ghi nhận, không im lặng chọn một bản.
6. **Kết quả tổng hợp có khóa rõ ràng.** Một report đúng cần tenant, customer và ngày UTC; không chỉ một con số toàn hệ có thể che lỗi mapping.
7. **Mọi trạng thái trung gian cần một lý do tồn tại.** Các hàm parse/normalize/validate ngắn gọn và dữ liệu tạm ngắn hạn giúp giảm mutation khó theo dõi; SoA/batching có thể bổ sung khi profiling chỉ ra lợi ích.
8. **Streaming và batching có trade-off.** Chúng giảm input buffer hoặc overhead, nhưng không tự giải quyết dedup toàn job, persistence, ordering, backpressure và transaction.
9. **Tính đúng đi trước hiệu năng.** Golden tests, invariants, metamorphic properties, lỗi biên và test replay cần được giữ nguyên khi refactor layout hoặc song song hóa.
10. **Production cần thêm giới hạn và giao thức.** Byte caps, authorization, schema version, transactional acceptance, checkpoint, reconciliation và giám sát lag là những bước ngoài phạm vi runner in-memory.

**Câu hỏi chốt:** Khi nhận một triệu dòng từ nhiều nguồn, bạn có thể trình bày và chứng minh được **quy tắc biến raw input thành domain event, cách từ chối input sai, cách tránh tính trùng, cách tính tổng chính xác, cách tái lập khi lỗi và cách giảm dữ liệu trung gian mà không thay đổi kết quả** hay không?







