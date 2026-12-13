# Dữ liệu thiếu, giá trị null, giá trị mặc định và trạng thái chưa biết

Trong **Data Oriented Programming (DOP)**, dữ liệu là hợp đồng giữa những bước xử lý. Một mô hình có thể viết rất ngắn nhưng vẫn khó hiểu nếu cùng một giá trị `null`, `0` hoặc chuỗi rỗng vừa mang nghĩa “chưa được nhập”, vừa mang nghĩa “không áp dụng”, vừa mang nghĩa “đang chờ kết quả”. Khi các ý nghĩa bị trộn lẫn, mã xử lý phải đoán ý định của dữ liệu và dễ đưa ra quyết định sai.

Bài học này nằm trong chương **Biểu diễn dữ liệu** của module **DATA_ORIENTED_PROGRAMMING**. Ta sẽ thiết kế hợp đồng thể hiện rõ sự **vắng mặt**, **giá trị null**, **mặc định** và **chưa biết**; đặt quy tắc chuẩn hóa ở ranh giới hệ thống; sau đó xét cách biểu diễn phù hợp cho cơ sở dữ liệu, API, xử lý theo lô, ECS và các cấu trúc tối ưu cho bộ nhớ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **trường không hiện diện**, **trường hiện diện với `null`**, **giá trị cụ thể**, **giá trị mặc định do quy tắc tạo ra** và **trạng thái chưa biết được mô hình hóa tường minh**.
- Xác định ý nghĩa của những trạng thái này theo từng thao tác: tạo mới, cập nhật một phần, ghi đè hoàn toàn, truy vấn và báo cáo.
- Thiết kế kiểu dữ liệu có nhãn trạng thái thay vì dựa vào các giá trị thay thế mơ hồ như `-1`, `0`, `""` hoặc `NaN`.
- Viết bước kiểm tra và chuẩn hóa dữ liệu để mã nghiệp vụ không phải liên tục suy đoán về dữ liệu đầu vào.
- Hiểu ảnh hưởng của trạng thái thiếu/null đến truy vấn SQL, số liệu thống kê, bố trí cột trong bộ nhớ, xử lý theo lô và khả năng vector hóa.

## 2. Bốn trạng thái cần phân biệt và một quy tắc thường bị nhầm

Giả sử ứng dụng quản lý vận chuyển có trường `deliveryDays`, thể hiện **số ngày dự kiến để giao hàng**.

| Tình huống | Biểu diễn ở ranh giới API | Ý nghĩa được chọn cho ví dụ |
| --- | --- | --- |
| **Thiếu / absent** | Không có khóa `deliveryDays` | Bên gửi không cung cấp trường này. Trong PATCH: giữ nguyên. |
| **Null tường minh** | `"deliveryDays": null` | Không áp dụng giao hàng, ví dụ đơn chỉ chứa sản phẩm số. |
| **Có giá trị** | `"deliveryDays": 0` hoặc `3` | Đã biết 0 ngày (giao trong ngày) hoặc 3 ngày. |
| **Chưa biết / unknown** | Cấu trúc có nhãn, ví dụ `{"kind":"unknown"}` | Có giao hàng vật lý nhưng nhà vận chuyển chưa đưa dự kiến. |
| **Mặc định / default** | Do **quy tắc xử lý** xác lập | Chỉ dùng một số ngày dự kiến mặc định nếu hợp đồng nghiệp vụ cho phép. |

Điểm quan trọng: **mặc định không phải tự thân là một dạng “thiếu dữ liệu”**. Nó là một **chính sách** để chọn giá trị khi gặp một điều kiện đã xác định. Nếu ứng dụng tự gán `3` cho mọi trường `deliveryDays` bị thiếu thì người đọc không biết số `3` đến từ nhà vận chuyển hay do hệ thống suy ra.

Và **unknown không phải lúc nào cũng giống `null`**. `null` chỉ là một biểu diễn có sẵn trong một số ngôn ngữ hay định dạng. Nghĩa của nó tùy hợp đồng: không áp dụng, đã xóa, chưa có dữ liệu, hoặc “không biết”. Khi cần phân biệt các trường hợp này, nên dùng một kiểu có nhãn rõ ràng.

### Thiếu ở đâu?

Từ “thiếu” có thể nói về nhiều tầng:

1. **Thiếu trên đường truyền:** JSON không chứa khóa.
2. **Thiếu trong mô hình nghiệp vụ:** chưa thu thập được thuộc tính, dù hệ thống biết thuộc tính ấy có tồn tại.
3. **Thiếu trong bảng dữ liệu:** một hàng không có cột được lưu hoặc cột có giá trị `NULL` theo lược đồ hiện tại.
4. **Thiếu trong dữ liệu phân tích:** dữ liệu không được ghi nhận hoặc mất vì lỗi thu thập.

Không thể mặc định bốn trường hợp này có cùng ý nghĩa. Một dịch vụ có thể nhận khóa vắng mặt ở API, áp dụng quy tắc mặc định và lưu giá trị cụ thể vào cơ sở dữ liệu. Dữ liệu đầu ra lúc đó không còn “thiếu”, nhưng có thể cần lưu dấu **nguồn tạo giá trị**.

## 3. Ví dụ với JSON: không có khóa khác với `null`

Xét ba nội dung JSON hợp lệ:

~~~json
{}
~~~

~~~json
{"deliveryDays": null}
~~~

~~~json
{"deliveryDays": 0}
~~~

Ba thông điệp này có cấu trúc và ý nghĩa khác nhau. Với JavaScript/TypeScript:

~~~typescript
const payload: Record<string, unknown> = {};

console.log("deliveryDays" in payload); // false
console.log(Object.prototype.hasOwnProperty.call(
  payload, "deliveryDays"
)); // false
console.log(payload.deliveryDays); // undefined

const withNull: Record<string, unknown> = { deliveryDays: null };
console.log(Object.prototype.hasOwnProperty.call(
  withNull, "deliveryDays"
)); // true
console.log(withNull.deliveryDays); // null

const withZero: Record<string, unknown> = { deliveryDays: 0 };
console.log(withZero.deliveryDays); // 0, một giá trị có nghĩa
~~~

Lưu ý: phép truy cập `payload.deliveryDays` cho kết quả `undefined` không chứng minh khóa vắng mặt, vì một đối tượng JavaScript cũng có thể **chứa khóa với giá trị `undefined`**. Để kiểm tra chính xác sự hiện diện của khóa, dùng `Object.prototype.hasOwnProperty.call(...)` hoặc thao tác tương đương. Toán tử `in` còn xét cả thuộc tính được kế thừa qua prototype.

`undefined` không phải giá trị JSON tiêu chuẩn. Khi gọi `JSON.stringify` trên đối tượng, thuộc tính có giá trị `undefined` thường bị bỏ qua, còn thuộc tính `null` được giữ:

~~~typescript
console.log(JSON.stringify({ a: undefined, b: null, c: 0 }));
// {"b":null,"c":0}
~~~

Đừng đặt hợp đồng mạng lên sự khác nhau giữa “khóa vắng mặt” và “khóa có `undefined`” nếu hệ thống truyền dữ liệu bằng JSON; trường hợp thứ hai không được JSON biểu diễn trực tiếp.

### Hai lỗi JavaScript rất dễ gặp

~~~typescript
const deliveryDays = 0;

const wrong = deliveryDays || 3;   // 3: làm mất số 0 hợp lệ
const safer = deliveryDays ?? 3;   // 0: chỉ thay thế null/undefined
~~~

`||` áp dụng giá trị thay thế cho mọi giá trị *falsy* như `0`, `false`, `""`, `null` và `undefined`. `??` chỉ thay thế `null` và `undefined`, nên thường đúng hơn khi `0` hoặc `false` là dữ liệu hợp lệ.

Tuy vậy, **`??` vẫn trộn `null` với `undefined`**. Nếu `null` có nghĩa “không áp dụng” còn thiếu nghĩa “chọn mặc định”, phải kiểm tra sự hiện diện hoặc nhãn trạng thái trước khi chọn giá trị.

## 4. Ngữ cảnh quyết định ý nghĩa: CREATE, PATCH và PUT

Không có một quy tắc “null luôn là xóa” hay “thiếu luôn là mặc định” áp dụng cho mọi giao diện. Hợp đồng phải nói rõ.

| Thao tác | Trường thiếu | `null` tường minh | Giá trị cụ thể |
| --- | --- | --- | --- |
| **CREATE** | Có thể dùng mặc định, để chờ nhập, hoặc báo thiếu bắt buộc. | Có thể được chấp nhận là “không áp dụng”, hoặc bị từ chối. | Kiểm tra rồi tạo. |
| **PATCH tùy biến** | Thường là **không thay đổi** trường cũ. | Có thể là **xóa**, **đặt null**, hoặc báo lỗi, theo hợp đồng. | Đặt giá trị mới. |
| **PUT thay thế toàn bộ** | Theo hợp đồng tài nguyên đầy đủ: thường cần định nghĩa rõ trường thiếu có hợp lệ hay không. | Diễn giải theo lược đồ của tài nguyên. | Thay bằng giá trị mới. |
| **Dữ liệu kết quả GET** | Có thể trường không được trả vì phân quyền, chọn trường hay phiên bản API. | Có thể nghĩa không áp dụng hoặc chưa có dữ liệu. | Giá trị được công bố. |

Trong **JSON Merge Patch (RFC 7396)**, `null` có ý nghĩa loại bỏ một thành viên của đối tượng. Nhưng đó là quy tắc của **một chuẩn PATCH cụ thể**, không phải quy tắc chung cho mọi API. Với **JSON Patch (RFC 6902)**, thao tác được ghi bằng các lệnh như `add`, `replace`, `remove`. Một API tự thiết kế cũng có thể dùng `null` để lưu `null`, miễn mô tả rõ.

Vì vậy, khi viết API hãy ghi hợp đồng theo **thao tác và trường dữ liệu**, thay vì hy vọng các client cùng hiểu một ký hiệu.

## 5. Biểu diễn trạng thái bằng kiểu dữ liệu có nhãn

Khi hệ thống thực sự cần biết sự khác nhau giữa “không được gửi”, “không áp dụng”, “chưa biết” và “đã biết”, ta có thể dùng **discriminated union**:

~~~typescript
type FieldState<T> =
  | { kind: "missing" }
  | { kind: "notApplicable" }
  | { kind: "unknown"; reason: "pending" | "notCollected" }
  | { kind: "known"; value: T };

type DeliveryEstimate = FieldState<number>;

function renderEstimate(estimate: DeliveryEstimate): string {
  switch (estimate.kind) {
    case "missing":
      return "Chưa có thông tin ở nguồn đầu vào";
    case "notApplicable":
      return "Không cần giao hàng";
    case "unknown":
      return estimate.reason === "pending"
        ? "Đang chờ nhà vận chuyển"
        : "Chưa thu thập dự kiến giao hàng";
    case "known":
      return estimate.value === 0
        ? "Giao trong ngày"
        : `Dự kiến ${estimate.value} ngày`;
  }
}
~~~

Ưu điểm là mọi nhánh xử lý đều nhìn thấy trạng thái cụ thể. Nếu sau này xuất hiện loại `"estimatedRange"` hoặc `"failed"`, các nơi dùng `switch` có thể được cập nhật có chủ đích. Với union hiện tại, khi kiểm tra `estimate.kind === "known"`, TypeScript biết thuộc tính `value` tồn tại.

Để trình biên dịch cảnh báo khi bổ sung trường hợp mới mà chưa xử lý, có thể dùng kiểm tra `never`:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Trạng thái chưa được xử lý");
}

function label(estimate: DeliveryEstimate): string {
  switch (estimate.kind) {
    case "missing": return "Thiếu";
    case "notApplicable": return "Không áp dụng";
    case "unknown": return "Chưa biết";
    case "known": return String(estimate.value);
    default: return assertNever(estimate);
  }
}
~~~

**Hợp đồng kiểu tĩnh không thay thế kiểm tra runtime.** Một JSON nhận từ mạng vẫn có thể chứa `{"kind":"known","value":"ba"}` hoặc `{"kind":"known","value":-5}`, dù khai báo TypeScript mong đợi một số ngày không âm. Mã ở ranh giới hệ thống cần xác thực dữ liệu trước khi tạo union.

### Không phải lúc nào cũng cần bốn nhánh

Nếu yêu cầu chỉ cho phép “có hoặc không”, kiểu `T | null` hay `Option<T>` có thể đủ. Union bốn nhánh chỉ có ích khi **người dùng hoặc nghiệp vụ thực sự xử lý khác nhau** cho từng trường hợp. Thêm trạng thái mà không có hành vi khác biệt sẽ làm cả lưu trữ lẫn mã xử lý phức tạp hơn.

## 6. Chuẩn hóa dữ liệu tại ranh giới

Thiết kế theo dữ liệu khuyến khích tách ba lớp:

~~~mermaid
flowchart LR
    A[JSON / Database / File: dữ liệu chưa tin cậy]
    B[Decoder: kiểm tra kiểu và phân loại trạng thái]
    C[Model: FieldState có hợp đồng]
    D[Hàm xử lý nghiệp vụ]
    E[Kết quả / Sự kiện / Dữ liệu lưu]
    A --> B --> C --> D --> E
~~~

Với API tạo hoặc cập nhật dự kiến giao hàng, một decoder có thể phân biệt **không có khóa**, **null** và **số nguyên không âm**:

~~~typescript
type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

function decodeDeliveryDays(input: unknown): DecodeResult<DeliveryEstimate> {
  if (typeof input !== "object" || input === null ||
      Array.isArray(input)) {
    return { ok: false, error: "Payload phải là object" };
  }

  const obj = input as Record<string, unknown>;
  const hasField = Object.prototype.hasOwnProperty.call(
    obj, "deliveryDays"
  );

  if (!hasField) {
    return { ok: true, value: { kind: "missing" } };
  }

  const raw = obj["deliveryDays"];
  if (raw === null) {
    // Theo hợp đồng của ví dụ này, null nghĩa không áp dụng.
    return { ok: true, value: { kind: "notApplicable" } };
  }
  if (typeof raw === "number" &&
      Number.isSafeInteger(raw) && raw >= 0) {
    return { ok: true, value: { kind: "known", value: raw } };
  }

  return { ok: false, error: "deliveryDays phải là số nguyên >= 0 hoặc null" };
}
~~~

Một vài đầu vào minh họa:

~~~typescript
decodeDeliveryDays({});                    // { ok: true, value: { kind: "missing" } }
decodeDeliveryDays({ deliveryDays: null }); // { ok: true, value: { kind: "notApplicable" } }
decodeDeliveryDays({ deliveryDays: 0 });    // { ok: true, value: { kind: "known", value: 0 } }
decodeDeliveryDays({ deliveryDays: "" });   // { ok: false, error: ... }
~~~

Trong ví dụ này, `unknown` không được suy từ một chuỗi hoặc số sai kiểu. **Đầu vào không hợp lệ là lỗi**, không phải “chưa biết”. Khi dịch vụ đã xác nhận rằng có giao hàng vật lý nhưng chưa nhận được dự kiến từ nhà vận chuyển, **bước xử lý nghiệp vụ** mới có thể tạo:

~~~typescript
const awaitingCarrier: DeliveryEstimate = {
  kind: "unknown",
  reason: "pending"
};
~~~

Nếu API muốn cho client trực tiếp gửi trạng thái `unknown`, phải định nghĩa lược đồ riêng cho union đó và kiểm tra từng nhánh. Decoder ở trên chỉ minh họa một hợp đồng đầu vào nhỏ có ba trường hợp.

## 7. Mặc định là một quyết định nghiệp vụ

Giả sử hệ thống nhắc khách kiểm tra đơn hàng sau `reminderDays` ngày. Số ngày mặc định là `3`, nhưng `0` có nghĩa **không đợi ngày nào**, và `null` có nghĩa **tắt lời nhắc**.

Ta phải tránh cả `||` lẫn `??` nếu muốn giữ đủ ba ý nghĩa:

~~~typescript
type ReminderPolicy =
  | { kind: "disabled" }
  | { kind: "enabled"; days: number; origin: "user" | "default" };

function decodeReminderPolicy(
  input: Record<string, unknown>
): DecodeResult<ReminderPolicy> {
  const present = Object.prototype.hasOwnProperty.call(
    input, "reminderDays"
  );

  if (!present) {
    return {
      ok: true,
      value: { kind: "enabled", days: 3, origin: "default" }
    };
  }

  const days = input["reminderDays"];
  if (days === null) {
    return { ok: true, value: { kind: "disabled" } };
  }
  if (typeof days === "number" &&
      Number.isSafeInteger(days) && days >= 0 && days <= 30) {
    return {
      ok: true,
      value: { kind: "enabled", days, origin: "user" }
    };
  }
  return { ok: false, error: "reminderDays không hợp lệ" };
}
~~~

Trong hợp đồng **CREATE** này:

- Không có `reminderDays`: dùng mặc định `3`, lưu `origin: "default"`.
- Có `reminderDays: 0`: giữ đúng `0`, lưu `origin: "user"`.
- Có `reminderDays: null`: lời nhắc bị tắt.
- Có dữ liệu sai kiểu hoặc ngoài miền: từ chối.

Nếu `3` là giá trị do người dùng nhập, nó **không giống về nguồn gốc** với `3` do hệ thống tạo mặc định. Lưu `origin` là hữu ích khi muốn giải thích quyết định, audit, hoặc đổi chính sách sau này.

Đồng thời cần quyết định rõ **khi nào áp dụng mặc định**:

- **Khi tạo:** hệ thống ghi giá trị mặc định thành trạng thái chính thức; về sau đổi cấu hình mặc định không tự làm thay đổi bản ghi cũ.
- **Khi đọc:** hệ thống giữ dữ liệu gốc là thiếu và suy ra giá trị tại thời điểm truy vấn; nếu chính sách mặc định đổi, kết quả đọc cũng có thể đổi.
- **Khi chạy tác vụ:** một bước xử lý chỉ dùng mặc định tạm thời, không ghi trở lại nguồn. Cách này phù hợp cho tùy chọn hiển thị hơn là quyết định tài chính hay hành vi nghiệp vụ cần audit.

Không có cách nào luôn đúng. Đối với dữ liệu quan trọng, nên ghi lại phiên bản quy tắc hoặc nguồn gốc mặc định nếu cần tái hiện kết quả về sau.

## 8. PATCH: mô hình hóa ý định cập nhật

Trong biểu diễn dữ liệu, **trạng thái hiện có** và **lệnh muốn thay đổi trạng thái** là hai loại dữ liệu khác nhau.

Một bản ghi có thể đang lưu `null`, trong khi một yêu cầu PATCH có ba ý định rõ ràng: **giữ nguyên**, **đặt giá trị mới**, **xóa giá trị**.

~~~typescript
type Change<T> =
  | { op: "keep" }
  | { op: "set"; value: T }
  | { op: "clear" };

type Profile = Readonly<{
  displayName: string | null;
}>;

function applyDisplayNameChange(
  current: Profile,
  change: Change<string>
): Profile {
  switch (change.op) {
    case "keep":
      return current;
    case "set":
      return { ...current, displayName: change.value };
    case "clear":
      return { ...current, displayName: null };
  }
}
~~~

Ví dụ, nếu quyết định rằng thiếu khóa là giữ nguyên, `null` là xóa và chuỗi khác rỗng là đặt tên, lớp giải mã HTTP có thể chuyển dữ liệu thành `Change<string>`. Một hàm cập nhật như trên chỉ quan tâm ý định đã được kiểm tra, không cần biết `null` đến từ JSON Merge Patch, form hay thông điệp khác.

Đừng nhầm **`clear`** với **`unknown`**: xóa dữ liệu là một **hành động**; chưa biết một giá trị là một **trạng thái nhận thức**. Với các trường chứa dữ liệu cá nhân, việc xóa còn có thể phải xóa khỏi nơi lưu và bản sao, không chỉ đặt `null` trong một DTO.

## 9. Cơ sở dữ liệu: `NULL` và logic ba giá trị

Trong SQL, biểu thức so sánh thông thường với `NULL` trả về giá trị logic **UNKNOWN** thay vì `TRUE` hay `FALSE`. Vì vậy:

~~~sql
SELECT * FROM orders WHERE delivery_days = NULL;
-- Không dùng để tìm các hàng NULL.

SELECT * FROM orders WHERE delivery_days IS NULL;
-- Tìm hàng có giá trị NULL.

SELECT * FROM orders WHERE delivery_days = 0;
-- Tìm những hàng đã biết là 0 ngày.
~~~

Trong một mệnh đề `WHERE`, chỉ những hàng có điều kiện `TRUE` được giữ; điều kiện `FALSE` và `UNKNOWN` đều không được giữ. Xét `delivery_days <> 3`, các hàng `NULL` không tự động trở thành “khác 3”.

Ví dụ tổng hợp:

~~~sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(delivery_days) AS known_non_null_rows,
  SUM(CASE WHEN delivery_days IS NULL THEN 1 ELSE 0 END) AS null_rows
FROM orders;
~~~

`COUNT(*)` đếm số hàng, còn `COUNT(delivery_days)` chỉ đếm các giá trị **không NULL**. `AVG(delivery_days)` cũng bỏ qua `NULL` trong cách tính trung bình. Tự thay `NULL` bằng `0` sẽ làm lệch trung bình nếu `NULL` mang nghĩa “chưa biết” hoặc “không áp dụng”.

**SQL `NULL` không tự động phân biệt được “chưa thu thập”, “đang chờ”, “không áp dụng”.** Nếu cả ba cùng được lưu thành `NULL`, hệ thống sẽ mất thông tin. Khi cần, có thể lưu:

~~~sql
CREATE TABLE delivery_estimates (
  order_id BIGINT PRIMARY KEY,
  estimate_state VARCHAR(20) NOT NULL,
  delivery_days INTEGER NULL,
  CHECK (estimate_state IN (
    'unknown', 'not_applicable', 'known'
  )),
  CHECK (
    (estimate_state = 'known' AND
      delivery_days IS NOT NULL AND delivery_days >= 0)
    OR
    (estimate_state <> 'known' AND delivery_days IS NULL)
  )
);
~~~

Ở đây, trạng thái **missing** trên đường truyền được xử lý ở biên API và không nhất thiết phải lưu thành một trạng thái của bản ghi đã tạo. Nếu nghiệp vụ cần lưu “chưa được nhập”, ta bổ sung một trạng thái được định nghĩa rõ. Lược đồ dùng `CHECK` để tránh cặp dữ liệu mâu thuẫn như `estimate_state='known'` nhưng `delivery_days=NULL`.

## 10. Dữ liệu phân tích: thiếu không đồng nghĩa bằng không

Trong hệ thống theo dõi hiệu suất, một sensor chưa gửi giá trị nhiệt độ lúc 10:00 khác với sensor gửi đúng **0°C**. Một chiến dịch chưa có báo cáo doanh thu cũng không tự động tương đương doanh thu **0**.

Việc chọn cách xử lý thiếu dữ liệu phụ thuộc vào mục tiêu:

| Cách xử lý | Khi nào cân nhắc | Rủi ro cần hiểu |
| --- | --- | --- |
| Giữ trạng thái thiếu và đếm riêng | Cần đo chất lượng dữ liệu, làm báo cáo minh bạch | Các phép tính phải biết loại trừ hoặc diễn giải riêng. |
| Bỏ các dòng thiếu trong một phép tính | Khi chỉ muốn thống kê dữ liệu đã quan sát | Có thể tạo thiên lệch nếu dữ liệu thiếu không ngẫu nhiên. |
| Điền mặc định theo hợp đồng | Khi giá trị mặc định thật sự có nghĩa nghiệp vụ | Dễ biến “không biết” thành “biết sai” nếu áp dụng tràn lan. |
| Nội suy hoặc ước lượng | Khi mô hình thống kê và mục tiêu cho phép | Giá trị ước lượng phải được đánh dấu nguồn gốc/độ tin cậy. |

Ví dụ: báo cáo có 100 đơn, chỉ 80 đơn có thời gian giao ghi nhận. Trung bình `2.5` ngày từ 80 đơn là **trung bình của những đơn đã có dữ liệu**, không tự động là trung bình của toàn bộ 100 đơn. Báo cáo tốt nên hiển thị cả tỷ lệ dữ liệu có mặt `80/100 = 80%`.

Khi điền thiếu bằng `0`, phép tổng có thể không đổi trong một số tình huống, nhưng phép đếm, trung bình, tỉ lệ, phân phối và các mô hình học máy có thể bị thay đổi đáng kể. Nên giữ một trường `isImputed`, `source` hoặc nhãn trạng thái khi giá trị đã qua xử lý.

## 11. Biểu diễn trong bộ nhớ: trạng thái đi cùng cột dữ liệu

DOP không chỉ hướng tới hợp đồng dễ hiểu mà còn quan tâm **bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD**. Trong hệ thống xử lý hàng triệu giá trị số, dùng một object riêng cho từng giá trị có nhãn có thể gây nhiều cấp truy cập và chi phí bộ nhớ. Ta có thể lưu **một cột giá trị** và **một cột trạng thái**:

~~~text
index:         0    1    2    3    4
state:         2    3    1    2    0
value:         0    ?    ?    5    ?

Mã trạng thái:
0 = missing
1 = notApplicable
2 = known
3 = unknown

Giá trị ở những vị trí state != 2 không được đọc như dữ liệu hợp lệ.
~~~

Ví dụ sử dụng hai `TypedArray`:

~~~typescript
const MISSING = 0;
const NOT_APPLICABLE = 1;
const KNOWN = 2;
const UNKNOWN = 3;

type NumberColumn = {
  values: Float64Array;
  state: Uint8Array;
};

function sumKnown(column: NumberColumn): {
  sum: number;
  count: number;
} {
  if (column.values.length !== column.state.length) {
    throw new Error("Độ dài cột không khớp");
  }

  let sum = 0;
  let count = 0;
  for (let i = 0; i < column.values.length; i++) {
    if (column.state[i] === KNOWN) {
      sum += column.values[i];
      count++;
    }
  }
  return { sum, count };
}

const deliveryDays: NumberColumn = {
  values: new Float64Array([0, 0, 0, 5, 0]),
  state: new Uint8Array([
    KNOWN, UNKNOWN, NOT_APPLICABLE, KNOWN, MISSING
  ])
};

console.log(sumKnown(deliveryDays)); // { sum: 5, count: 2 }
~~~

Giá trị `0` trong `values` ở các hàng không phải `KNOWN` chỉ là dữ liệu đệm không có nghĩa nghiệp vụ. **Cột `state` quyết định tính hợp lệ**, nên không được đọc trực tiếp `values[i]` mà bỏ qua trạng thái.

Cách tách cột này có một số điểm cần cân nhắc:

- **Rõ nghĩa và dễ kiểm thử:** mã trạng thái có quy ước, phép tính chỉ xử lý hàng hợp lệ.
- **Tính cục bộ:** số liệu được lưu liên tiếp trong `Float64Array`, hỗ trợ duyệt theo lô; trạng thái cũng được lưu liên tiếp.
- **Chi phí:** mỗi hàng có thêm dữ liệu trạng thái và nhánh kiểm tra. Nếu chỉ cần phân biệt hợp lệ/không hợp lệ, một **validity bitmap** thường tiết kiệm bộ nhớ hơn một byte cho mỗi hàng.
- **SIMD:** việc bỏ qua các hàng không hợp lệ có thể cần mặt nạ (*mask*) hoặc các lô dữ liệu đã được lọc; chỉ dùng TypedArray không tự động tạo vector hóa/SIMD. Cần đo trên tác vụ và nền tảng thực tế.
- **Độ chính xác:** `Float64Array` vẫn có `NaN`, `Infinity` và sai số số thực; các giá trị đó phải được kiểm tra theo hợp đồng. Không dùng `NaN` làm “thiếu” nếu `NaN` có thể xuất hiện do lỗi tính toán cần phân biệt.

### Liên hệ với ECS

Trong **Entity Component System**, một thực thể **không có component** `Velocity` khác với thực thể **có `Velocity` với các thành phần bằng 0**:

~~~text
Entity A: không có Velocity     -> không tham gia hệ thống cập nhật vận tốc
Entity B: Velocity = (0, 0)     -> có vận tốc đã biết bằng 0
Entity C: Velocity đang chờ dữ liệu mạng -> trạng thái pending riêng
~~~

Nếu gán `Velocity=(0,0)` cho tất cả thực thể không có dữ liệu, ta có thể vô tình thay đổi tập thực thể được một system xử lý. Nên biểu diễn trạng thái hiện diện component rõ ràng, sau đó tổ chức **system chỉ duyệt các thực thể phù hợp**, hoặc dùng cột trạng thái có mặt nạ khi thiết kế cần tối ưu truy cập.

## 12. Chọn mô hình theo yêu cầu thật

Không cần biến mọi trường tùy chọn thành một union bốn nhánh. Hãy xác định **thông tin nào phải giữ lại** và **hành động nào phụ thuộc vào thông tin đó**.

| Nhu cầu | Mô hình thường đủ | Lý do |
| --- | --- | --- |
| Tên đệm của người dùng có thể không có | `string | null` hoặc `Option<string>` | Nếu “không có” và “chưa biết” không cần phân biệt. |
| PATCH tên hiển thị | `keep / set / clear` | Biểu đạt ý định cập nhật, không trộn với trạng thái lưu. |
| Dự kiến giao hàng đang chờ nhà vận chuyển | `known / unknown / notApplicable` | Giao diện và xử lý cần hành vi khác nhau. |
| Dữ liệu số ở hàng triệu bản ghi | Cột giá trị + cột trạng thái/bitmap | Có thể giảm cấp phát và hỗ trợ xử lý theo lô. |
| Tùy chọn có mặc định và cần audit | Giá trị + nguồn gốc/phiên bản quy tắc | Phân biệt cấu hình người dùng với kết quả mặc định. |
| Sự kiện đo lường có thể thất lạc | Giá trị + trạng thái thu thập + thời điểm | Không nhầm thiếu mẫu với kết quả đo bằng 0. |

Các câu hỏi hữu ích trước khi chọn biểu diễn:

1. Trường **không tồn tại** có cùng nghĩa với trường tồn tại nhưng **không áp dụng** không?
2. Có cần phân biệt **chưa thu thập**, **đang chờ** và **thu thập thất bại**?
3. `0`, `false`, chuỗi rỗng hoặc tập rỗng có phải giá trị hợp lệ không?
4. Giá trị mặc định xuất phát từ **chính sách nào**, tại **thời điểm nào**, và có cần ghi nguồn gốc không?
5. Dữ liệu ở đây là **trạng thái được lưu**, **đầu vào chưa xác thực**, hay **lệnh cập nhật**?
6. Khi thống kê hay tối ưu theo lô, những hàng nào được phép tham gia phép tính?
7. Điều gì xảy ra nếu thêm một trạng thái mới ở phiên bản sau? Mã xử lý cũ có thể nhận biết và từ chối an toàn không?

## 13. Bài tập tình huống

**Bài tập 1 — Hạn mức tín dụng.** API trả `creditLimit: 0` cho tài khoản A, `creditLimit: null` cho tài khoản B và bỏ hẳn khóa này ở tài khoản C. Có thể xem cả ba là tài khoản không có hạn mức không?

**Gợi ý:** Không thể suy ra điều đó chỉ từ hình dạng JSON. `0` có thể là hạn mức thực sự bằng 0; `null` có thể mang nghĩa chưa xác định hoặc không áp dụng; khóa thiếu có thể do API không cung cấp. Phải xem hợp đồng từng trường và ngữ cảnh truy vấn.

**Bài tập 2 — Cập nhật lời nhắc.** Trạng thái hiện tại là bật nhắc sau 5 ngày. Hệ thống nhận `{}`, `{"reminderDays":null}` và `{"reminderDays":0}` qua API PATCH có quy ước “thiếu = giữ nguyên, null = tắt”. Kết quả mong đợi là gì?

**Đáp án:** `{}` giữ 5 ngày; `null` tắt lời nhắc; `0` bật lời nhắc với độ trễ 0 ngày. Quy tắc mặc định 3 ngày của **CREATE** không được áp dụng lại cho một yêu cầu PATCH thiếu trường.

**Bài tập 3 — Thống kê cảm biến.** Có năm bản đo nhiệt độ với trạng thái `KNOWN, UNKNOWN, KNOWN, MISSING, KNOWN` và các giá trị đã biết `0, 5, 10`. Trung bình nhiệt độ của các mẫu đã quan sát là bao nhiêu, tỷ lệ đầy đủ là bao nhiêu?

**Đáp án:** `(0 + 5 + 10) / 3 = 5°C`; tỷ lệ đầy đủ `3/5 = 60%`. Không coi hai mẫu thiếu/chưa biết là `0°C`.

**Bài tập 4 — ECS.** Một hệ thống chuyển động duyệt các thực thể có `Velocity`. Tại sao không nên khởi tạo `Velocity=(0,0)` cho mọi thực thể?

**Gợi ý:** Vì “không có component” và “component có giá trị bằng 0” thường được dùng để xác định **tập đối tượng cần xử lý**, bên cạnh ý nghĩa số học. Khởi tạo hàng loạt có thể làm thay đổi hành vi và tăng công việc mỗi khung hình.

## 14. Ghi nhớ

- **Thiếu**, **null**, **chưa biết** và **có giá trị** là các trường hợp cần được phân biệt khi chúng dẫn đến hành vi khác nhau. **Mặc định** là một quy tắc chọn giá trị, không phải bằng chứng rằng dữ liệu gốc đã được quan sát.
- **Giá trị bằng 0 là dữ liệu**, không tự mang nghĩa “thiếu”. Không dùng `||` để đặt mặc định khi `0`, `false` hoặc `""` có thể hợp lệ.
- **Đầu vào, trạng thái nghiệp vụ và lệnh cập nhật có hợp đồng khác nhau.** Hãy kiểm tra dữ liệu chưa tin cậy ở biên hệ thống, chuyển thành kiểu có nhãn, rồi xử lý theo quy tắc rõ ràng.
- **SQL `NULL` có logic ba giá trị; thống kê phải xét hàng thiếu riêng.** Lấp dữ liệu thiếu bằng số 0 hoặc mặc định một cách âm thầm có thể làm sai kết quả.
- **DOP kết hợp biểu diễn đúng nghĩa với bố trí phù hợp:** union dễ hiểu ở tầng nghiệp vụ; cột trạng thái, bitmap và bộ đệm liên tiếp hữu ích ở tầng xử lý theo lô, ECS hoặc SIMD khi đã chứng minh nhu cầu hiệu năng.

**Câu hỏi chốt:** Khi một trường dữ liệu “không có giá trị”, bạn có thể nói chính xác nó **không được gửi**, **không áp dụng**, **chưa được biết**, **bị từ chối vì sai dữ liệu**, hay **đã được thay bằng mặc định theo một quy tắc có chủ đích** không? Nếu không, mô hình dữ liệu đang làm mất thông tin mà các bước xử lý có thể cần.
