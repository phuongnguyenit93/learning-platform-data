# Kiểm tra kiểu, miền giá trị và ràng buộc giữa các trường

## 1. Mục tiêu: dữ liệu có cấu trúc chưa chắc đã hợp lệ

Trong **Data Oriented Programming (DOP)**, dữ liệu là đầu vào và đầu ra tường minh của các phép xử lý. Tách dữ liệu khỏi hành vi giúp mã dễ kiểm thử và giảm trạng thái biến đổi ẩn, nhưng lợi ích này chỉ bền vững khi hệ thống có **hợp đồng dữ liệu (data contract)**: dữ liệu có hình dạng gì, giá trị nào được chấp nhận, các trường liên hệ với nhau ra sao và lỗi được xử lý như thế nào.

Ví dụ, bản ghi sau có cú pháp JSON hợp lệ:

~~~json
{
  "sessionId": "session-42",
  "capacity": 20,
  "registeredSeats": 25,
  "opensAtIso": "2026-12-20T08:00:00.000Z",
  "closesAtIso": "2026-12-19T08:00:00.000Z"
}
~~~

Tuy nhiên, số chỗ đã đăng ký vượt sức chứa và thời điểm đóng đăng ký xảy ra trước thời điểm mở. Nếu chỉ kiểm tra JSON parse được hay các trường đều đúng kiểu, bản ghi vẫn lọt qua dù sai nghiệp vụ.

Bài học này tập trung vào ba lớp kiểm tra:

1. **Kiểu và hình dạng:** một giá trị là chuỗi, số, boolean, mảng hay object? Trường nào bắt buộc, trường nào được phép thiếu?
2. **Miền giá trị:** số có nằm trong khoảng cho phép, chuỗi có đúng định dạng, thời điểm có hợp lệ và enum có nằm trong tập đã định nghĩa không?
3. **Ràng buộc giữa các trường:** quan hệ nào phải đúng khi xem nhiều trường cùng lúc, chẳng hạn `registeredSeats <= capacity` hoặc `closesAtIso > opensAtIso`?

Sau bài, bạn có thể định nghĩa hợp đồng dữ liệu, kiểm tra dữ liệu không tin cậy tại ranh giới hệ thống, biểu diễn lỗi rõ ràng, viết kiểm thử cho các điều kiện biên và phân biệt những quy tắc cần bảo đảm thêm bằng transaction hoặc cơ chế lưu trữ.

## 2. Ba tầng kiểm tra: từ hình dạng đến ý nghĩa

| Tầng | Câu hỏi | Ví dụ hợp lệ | Ví dụ bị từ chối |
|---|---|---|---|
| **Kiểu / cấu trúc** | Trường có tồn tại và đúng kiểu không? | `capacity` là số; `mode` là chuỗi | `capacity: "20"` nếu hợp đồng đòi số |
| **Miền giá trị** | Giá trị đơn lẻ có đúng giới hạn, độ dài, định dạng, tập giá trị không? | `capacity = 20`, giới hạn 1–500 | `capacity = -2` hoặc `capacity = 1.5` |
| **Liên trường (cross-field)** | Những giá trị có nhất quán khi xét cùng nhau không? | `registeredSeats = 8` khi `capacity = 20` | `registeredSeats = 25` khi `capacity = 20` |

Một bước kiểm tra khác là **quy tắc phụ thuộc ngữ cảnh hoặc trạng thái bên ngoài**. Ví dụ: một `courseId` có thật không; người dùng có quyền tạo phiên học này không; đã có một đăng ký trùng trong database chưa? Những câu hỏi này thường cần I/O hoặc trạng thái cập nhật đồng thời. Không nên nhầm chúng với kiểm tra hình dạng của một bản ghi độc lập.

### Bốn câu dễ bị nhầm lẫn

- “`price` là `number`” là yêu cầu **kiểu**; chưa bảo đảm giá nguyên, không âm hoặc có độ chính xác phù hợp.
- “`price` phải từ 0 đến 10 triệu đồng” là yêu cầu **miền giá trị**; cần nêu rõ đơn vị và cách làm tròn.
- “`discountVnd` không lớn hơn `subtotalVnd`” là yêu cầu **liên trường**; không thể kiểm tra đúng bằng cách xem từng trường riêng lẻ.
- “Đơn hàng chỉ được xác nhận khi còn hàng” có thể đòi **đọc và cập nhật trạng thái lưu trữ nguyên tử**; kiểm tra đầu vào trước đó không thay thế được ràng buộc cạnh tranh.

## 3. Kiểu tĩnh không thay thế kiểm tra lúc chạy

Trong TypeScript, một kiểu có thể ghi:

~~~typescript
type SessionDraft = {
  sessionId: string;
  capacity: number;
  registeredSeats: number;
};
~~~

Kiểu này giúp công cụ biên dịch phát hiện nhiều lỗi trong mã đã được kiểm tra kiểu. Nhưng nó không tự kiểm tra dữ liệu JSON đến từ HTTP, hàng đợi, tệp, database cũ hoặc hệ thống khác:

~~~typescript
const raw: unknown = JSON.parse(requestBody);

// Ép kiểu không làm dữ liệu bên ngoài trở nên hợp lệ.
const unsafe = raw as SessionDraft;

// Lời gọi này có thể nhận "20", NaN, số âm hoặc thiếu trường.
// TypeScript không chặn những giá trị sai xuất hiện lúc chạy.
console.log(unsafe.capacity);
~~~

**Nguyên tắc:** sau khi giải mã dữ liệu từ nguồn không tin cậy, hãy giữ kiểu `unknown` cho đến khi có **kiểm tra runtime** thành công. Khi kiểm tra thành công, hàm có thể trả về một cấu trúc đã được xác thực để phần xử lý phía sau sử dụng.

Điểm kiểm tra thường cần có:

- Request HTTP, form, CLI, file CSV/JSON/YAML và thông điệp hàng đợi.
- Dữ liệu từ bên thứ ba hoặc người dùng có thể sửa.
- Cấu hình triển khai, biến môi trường và dữ liệu từng được lưu bằng phiên bản schema cũ.
- Đầu ra của parser hoặc bộ giải tuần tự; giải mã thành công chỉ chứng minh cú pháp/định dạng truyền tải hợp lệ.
- Những phần API nội bộ được dùng qua ranh giới ngôn ngữ, phiên bản hay mức tin cậy khác nhau.

Trong mã nội bộ đã có hợp đồng và luồng tạo dữ liệu được kiểm soát, không nhất thiết phải kiểm tra lại toàn bộ tại mỗi bước. Đặt validation ở **ranh giới tin cậy** sẽ giúp tránh làm rải rác cùng một quy tắc trong mọi hàm.

## 4. Thiết kế hợp đồng trước khi viết hàm kiểm tra

Giả sử nền tảng tạo một **phiên học** có sức chứa và khoảng thời gian mở đăng ký. Phiên học có hai hình thức: `online` cần mã phòng họp; `onsite` cần mã phòng học.

### 4.1. Phát biểu bằng ngôn ngữ nghiệp vụ

Một phiên học hợp lệ cần bảo đảm:

1. `sessionId` là định danh không rỗng theo quy ước hệ thống.
2. `mode` chỉ có thể là `online` hoặc `onsite`.
3. `capacity` là số nguyên an toàn trong khoảng **1–500** chỗ.
4. `registeredSeats` là số nguyên an toàn trong khoảng **0–capacity**.
5. `opensAtIso` và `closesAtIso` là thời điểm UTC có định dạng thống nhất; thời điểm đóng phải **sau** thời điểm mở.
6. Với `online`, `meetingCode` bắt buộc và `roomId` không được có mặt.
7. Với `onsite`, `roomId` bắt buộc và `meetingCode` không được có mặt.

Các giới hạn **1–500**, mã định danh và định dạng UTC ở đây là **quy ước minh họa**. Sản phẩm thật phải lấy các ngưỡng và đơn vị từ yêu cầu nghiệp vụ, không sao chép máy móc.

### 4.2. Tách trường chung và biến thể

~~~typescript
type SessionBase = Readonly<{
  sessionId: string;
  capacity: number;
  registeredSeats: number;
  opensAtIso: string;
  closesAtIso: string;
}>;

type Session =
  | (SessionBase & Readonly<{
      mode: "online";
      meetingCode: string;
    }>)
  | (SessionBase & Readonly<{
      mode: "onsite";
      roomId: string;
    }>);
~~~

Kiểu **discriminated union / tagged union** dùng trường `mode` để tách hai biến thể có hình dạng khác nhau. Điều này giảm các tổ hợp vô nghĩa như “phiên online nhưng chỉ có `roomId`”. Dù vậy, kiểu tĩnh vẫn cần một hàm xác thực dữ liệu đầu vào lúc chạy để đạt được bảo đảm thực tế.

### 4.3. Ghi rõ sự khác biệt giữa thiếu, `null` và giá trị rỗng

| Giá trị | Ý nghĩa có thể có | Cách quyết định |
|---|---|---|
| Không có trường | Trường không được gửi, hoặc không áp dụng cho biến thể này | Khai báo bắt buộc/tùy chọn; xét phiên bản hợp đồng |
| `null` | Người gửi cố ý nói “không có giá trị” | Chỉ chấp nhận khi hợp đồng cho phép `null` |
| `""` | Chuỗi được gửi nhưng rỗng | Hợp lệ hay không phải dựa vào miền giá trị |
| `0` | Số không | Có thể hợp lệ với `registeredSeats`, sai với `capacity` |
| `false` | Giá trị boolean âm tính | Phải phân biệt với thiếu trường |

Không nên viết kiểm tra tổng quát `if (!value)` khi `0` hoặc `false` có thể là giá trị hợp lệ. Hãy kiểm tra đúng kiểu và điều kiện của từng trường.

## 5. Ví dụ TypeScript: validator thuần, trả lỗi có cấu trúc

Thay vì ném lỗi đầu tiên hoặc trả về `true/false`, ta định nghĩa một kết quả có thể mang **dữ liệu hợp lệ** hoặc **danh sách vấn đề**. Cách này phù hợp cho API, form và kiểm thử.

~~~typescript
type ValidationIssue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; data: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

// Quy ước ID minh họa: 3–32 ký tự ASCII, bắt đầu bằng chữ/số.
function isIdentifier(value: unknown): value is string {
  return typeof value === "string" &&
    /^[a-zA-Z0-9][a-zA-Z0-9_-]{2,31}$/.test(value);
}

function isSafeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value);
}

// Chấp nhận chuỗi UTC chuẩn, ví dụ "2026-12-20T08:00:00.000Z".
function parseCanonicalUtc(value: unknown): number | null {
  if (typeof value !== "string") return null;
  const millis = Date.parse(value);
  if (!Number.isFinite(millis)) return null;
  return new Date(millis).toISOString() === value ? millis : null;
}
~~~

Hàm `parseCanonicalUtc` yêu cầu chuỗi giống hệt biểu diễn của `Date.toISOString()`: có mili giây và hậu tố `Z`. Điều này loại bỏ cách ghi mơ hồ về múi giờ. Nếu nghiệp vụ cần nhận offset như `+07:00`, hãy định nghĩa thêm bước parse/chuyển đổi được kiểm tra rõ; không nên tùy tiện chấp nhận mọi chuỗi mà `Date.parse()` hiểu được.

Tiếp theo, viết validator sử dụng các hàm trợ giúp:

~~~typescript
function validateSession(input: unknown): ValidationResult<Session> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "INVALID_OBJECT",
        message: "Đầu vào phải là một object",
      }],
    };
  }

  const issues: ValidationIssue[] = [];
  const add = (path: string, code: string, message: string) => {
    issues.push({ path, code, message });
  };

  if (!isIdentifier(input.sessionId)) {
    add("sessionId", "INVALID_ID", "ID không hợp lệ");
  }
  if (input.mode !== "online" && input.mode !== "onsite") {
    add("mode", "INVALID_ENUM", "Chỉ nhận online hoặc onsite");
  }

  const capacityValid =
    isSafeInteger(input.capacity) &&
    input.capacity >= 1 &&
    input.capacity <= 500;
  if (!capacityValid) {
    add("capacity", "OUT_OF_RANGE", "Sức chứa phải từ 1 đến 500");
  }

  const registeredValid =
    isSafeInteger(input.registeredSeats) &&
    input.registeredSeats >= 0;
  if (!registeredValid) {
    add(
      "registeredSeats",
      "INVALID_COUNT",
      "Số chỗ đã đăng ký phải là số nguyên không âm"
    );
  }

  // Chỉ so sánh hai trường khi từng trường đã hợp lệ.
  if (
    capacityValid &&
    registeredValid &&
    (input.registeredSeats as number) > (input.capacity as number)
  ) {
    add(
      "registeredSeats",
      "EXCEEDS_CAPACITY",
      "Số chỗ đã đăng ký vượt sức chứa"
    );
  }

  const opensAtMs = parseCanonicalUtc(input.opensAtIso);
  const closesAtMs = parseCanonicalUtc(input.closesAtIso);
  if (opensAtMs === null) {
    add("opensAtIso", "INVALID_DATE", "Cần thời điểm UTC chuẩn");
  }
  if (closesAtMs === null) {
    add("closesAtIso", "INVALID_DATE", "Cần thời điểm UTC chuẩn");
  }
  if (
    opensAtMs !== null &&
    closesAtMs !== null &&
    closesAtMs <= opensAtMs
  ) {
    add(
      "closesAtIso",
      "INVALID_WINDOW",
      "Đóng đăng ký phải sau mở đăng ký"
    );
  }

  const hasField = (key: string): boolean =>
    Object.prototype.hasOwnProperty.call(input, key);

  if (input.mode === "online") {
    if (!isIdentifier(input.meetingCode)) {
      add("meetingCode", "REQUIRED_FOR_ONLINE", "Thiếu mã họp");
    }
    if (hasField("roomId")) {
      add("roomId", "FORBIDDEN_FOR_ONLINE", "Không nhận roomId");
    }
  }
  if (input.mode === "onsite") {
    if (!isIdentifier(input.roomId)) {
      add("roomId", "REQUIRED_FOR_ONSITE", "Thiếu mã phòng");
    }
    if (hasField("meetingCode")) {
      add("meetingCode", "FORBIDDEN_FOR_ONSITE", "Không nhận meetingCode");
    }
  }

  const allowed = new Set([
    "sessionId", "mode", "capacity", "registeredSeats",
    "opensAtIso", "closesAtIso", "meetingCode", "roomId",
  ]);
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) {
      add(key, "UNKNOWN_FIELD", "Trường không thuộc hợp đồng");
    }
  }

  if (issues.length > 0) return { ok: false, issues };

  // Các ép kiểu sau đây nằm SAU toàn bộ kiểm tra runtime.
  const base: SessionBase = {
    sessionId: input.sessionId as string,
    capacity: input.capacity as number,
    registeredSeats: input.registeredSeats as number,
    opensAtIso: input.opensAtIso as string,
    closesAtIso: input.closesAtIso as string,
  };

  if (input.mode === "online") {
    return {
      ok: true,
      data: {
        ...base,
        mode: "online",
        meetingCode: input.meetingCode as string,
      },
    };
  }

  return {
    ok: true,
    data: {
      ...base,
      mode: "onsite",
      roomId: input.roomId as string,
    },
  };
}
~~~

Để dùng validator:

~~~typescript
const incoming: unknown = {
  sessionId: "session-42",
  mode: "online",
  capacity: 30,
  registeredSeats: 8,
  opensAtIso: "2026-12-20T08:00:00.000Z",
  closesAtIso: "2026-12-22T08:00:00.000Z",
  meetingCode: "meet-42",
};

const result = validateSession(incoming);
if (!result.ok) {
  console.log(result.issues);
} else {
  // result.data là Session đã qua kiểm tra ở ranh giới.
  console.log(result.data.capacity - result.data.registeredSeats);
}
~~~

### Vì sao validator được tổ chức như vậy?

- **Nhận `unknown`:** không giả định dữ liệu bên ngoài đã đáng tin.
- **Kiểm tra hình dạng trước:** tránh truy cập thuộc tính của `null` hoặc mảng như thể đó là object.
- **Kiểm tra trường riêng lẻ trước khi so sánh liên trường:** tránh báo sai “vượt sức chứa” khi thực chất `capacity` là chuỗi hoặc bị thiếu.
- **Dùng kết quả có nhánh `ok`:** sau khi thành công, hàm xử lý chính làm việc với `Session` mà không cần lặp lại mọi phép kiểm tra.
- **Lỗi có mã và đường dẫn:** API có thể trả `code`, giao diện có thể gắn thông báo vào trường tương ứng, test có thể so sánh kết quả ổn định.
- **Dữ liệu trả về được tạo mới từ các trường cho phép:** không truyền nguyên object chưa được kiểm soát vào lõi nghiệp vụ.

Ví dụ minh họa được thiết kế cho đầu vào JSON và dạng dữ liệu tương tự. Với đối tượng JavaScript bất kỳ có getter, prototype lạ hoặc dữ liệu có thể bị thay đổi đồng thời, cần có ranh giới sao chép/giải mã phù hợp; kiểm tra như trên không có nghĩa nhận an toàn mọi kiểu object động. Các giới hạn về độ dài payload và độ sâu JSON cũng nên đặt ở lớp nhận dữ liệu trước khi validator xử lý.

## 6. Cách kiểm tra miền giá trị có hệ thống

### 6.1. Số: giới hạn, đơn vị và độ chính xác

Để kiểm tra một giá trị số, đừng dừng ở `typeof value === "number"`. JavaScript có `NaN` và `Infinity` cùng mang kiểu `number`. Phải xác định:

- Cho phép số nguyên hay số thực? Có yêu cầu `Number.isSafeInteger` không?
- Có cận dưới/cận trên? Cận có bao gồm giá trị biên không?
- Đơn vị là gram, giây, phút, phần trăm hay đồng tiền?
- Cho phép âm hay bằng không trong trường hợp nào?
- Có quy tắc làm tròn, độ chính xác hoặc nguy cơ tràn số không?

Ví dụ tiền nên được biểu diễn bằng **số nguyên của đơn vị nhỏ nhất mà nghiệp vụ dùng** hoặc kiểu thập phân chính xác, tránh cộng trừ số thực nhị phân một cách tùy tiện. `totalCents: 1050` dễ kiểm soát hơn `totalDollars: 10.5` nếu mọi phép tính đều dùng cent. Với số lớn hơn phạm vi nguyên an toàn JavaScript, dùng biểu diễn thích hợp như chuỗi thập phân/`BigInt` tại những ranh giới đã định nghĩa.

### 6.2. Chuỗi: không rỗng, định dạng và chuẩn hóa

Một chuỗi có thể có yêu cầu về độ dài, ký tự, encoding, tính duy nhất hoặc dạng chuẩn. Ví dụ:

- `sessionId` theo quy ước cho phép 3–32 ký tự ASCII; không tự áp dụng regex này cho tên người hoặc nội dung tiếng Việt.
- Email không nên được xác thực bằng regex tự chế đơn giản rồi coi như đã được xác minh chủ sở hữu; kiểm tra cú pháp và xác minh địa chỉ là hai việc khác nhau.
- Chuỗi `"  Phòng A  "` có thể cần cắt khoảng trắng, nhưng cắt trước hay từ chối phải là **quy tắc hợp đồng**.
- Nếu so sánh mã không phân biệt chữ hoa/thường, cần thống nhất phép chuẩn hóa và xử lý xung đột.

Đừng tự loại bỏ ký tự, chuyển kiểu hay sửa dữ liệu đầu vào mà không công bố, vì thao tác chuẩn hóa có thể làm hai giá trị khác nhau trở thành một hoặc làm mất ý nghĩa nghiệp vụ.

### 6.3. Ngày giờ: xác thực giá trị và ngữ nghĩa

Ngày giờ cần trả lời ít nhất:

- Là **thời điểm tuyệt đối** hay **ngày lịch** theo múi giờ địa phương?
- Đầu vào dùng offset, UTC `Z` hay tên vùng thời gian?
- Có yêu cầu thứ tự `start < end` và thời hạn tối đa hay không?
- Với lịch lặp, xử lý ngày chuyển giờ mùa hè và thời điểm không tồn tại ra sao?

Không được so sánh chuỗi ngày giờ mơ hồ theo thứ tự từ điển, nhất là khi có nhiều định dạng hoặc offset. Hãy parse thành biểu diễn thời gian được chuẩn hóa, rồi so sánh giá trị thời gian. Đối với “ngày sinh” hoặc “ngày nghỉ”, thường cần kiểu **ngày lịch**, không nên tùy tiện ép thành thời điểm UTC.

### 6.4. Enum, mảng và dữ liệu lồng nhau

Với enum, cần chỉ rõ giá trị hợp lệ và chính sách khi phiên bản mới xuất hiện. Với mảng, cần kiểm tra số phần tử, kiểu từng phần tử, phần tử trùng, thứ tự và giới hạn tổng kích thước. Với object lồng nhau, lỗi nên có đường dẫn cụ thể như `items[2].quantity` để người dùng biết nơi cần sửa.

Ví dụ, một đơn hàng có 100 dòng đều đúng kiểu nhưng hai dòng cùng `sku` có thể vẫn sai nếu hợp đồng chỉ cho một dòng trên mỗi SKU. **Tính duy nhất trong tập hợp** là bất biến giữa nhiều phần tử và cần được kiểm tra riêng.

## 7. Ràng buộc giữa các trường: nhìn vào quan hệ, không chỉ từng giá trị

Các điều kiện liên trường thường chia thành những nhóm sau:

| Nhóm | Ví dụ | Cách kiểm tra |
|---|---|---|
| **So sánh** | `registeredSeats <= capacity` | Sau khi cả hai giá trị đúng kiểu và miền |
| **Thứ tự thời gian** | `closesAtIso > opensAtIso` | Parse thời gian chuẩn rồi so sánh |
| **Phụ thuộc có điều kiện** | `mode = online` thì cần `meetingCode` | Union theo discriminator và nhánh điều kiện |
| **Loại trừ lẫn nhau** | `meetingCode` và `roomId` không cùng xuất hiện | Kiểm tra sự hiện diện của trường |
| **Tổng và thành phần** | `total = subtotal - discount + fee` | Tính theo quy tắc tiền tệ và chính sách làm tròn |
| **Tính nhất quán danh sách** | Không có hai dòng cùng `sku` | Dùng `Set` hoặc cấu trúc tra cứu có khóa |
| **Chuyển trạng thái** | Không chuyển trực tiếp từ `cancelled` sang `paid` | Kiểm tra trạng thái hiện tại và hành động |
| **Liên thực thể** | `courseId` phải tồn tại và thuộc đúng tenant | Tra cứu/ràng buộc lưu trữ theo ngữ cảnh |

### Một số điều kiện không thể xét từ một bản ghi độc lập

Giả sử người dùng gửi yêu cầu giữ chỗ khi `registeredSeats = 29` và `capacity = 30`. Validator xác nhận bản ghi đọc được là hợp lệ. Nhưng nếu hai yêu cầu cùng tăng `registeredSeats`, cả hai có thể “nhìn thấy” còn một chỗ rồi cùng chấp nhận. Hợp đồng nghiệp vụ **không vượt sức chứa** phải được thực thi thêm bằng cơ chế ghi nguyên tử, ví dụ:

~~~sql
UPDATE sessions
SET registered_seats = registered_seats + 1
WHERE session_id = :session_id
  AND registered_seats < capacity;
~~~

Ứng dụng cần kiểm tra số hàng cập nhật và kết hợp việc tạo bản ghi đăng ký với cập nhật số chỗ trong **cùng transaction** nếu hai thay đổi phải thành công hoặc thất bại cùng nhau. Nếu có yêu cầu chống đăng ký trùng, cần ràng buộc duy nhất hoặc cơ chế tương đương phù hợp với tình huống đồng thời.

Hàm validator thuần và transaction ở tầng lưu trữ giữ **hai trách nhiệm khác nhau**: hàm thuần xác nhận tính hợp lệ của dữ liệu đã quan sát; transaction bảo vệ bất biến khi nhiều thao tác cạnh tranh cập nhật.

## 8. JSON Schema và mã nghiệp vụ phối hợp thế nào?

Với hệ thống trao đổi JSON, **JSON Schema** giúp mô tả cấu trúc, kiểu, miền số và nhiều quy tắc điều kiện theo dạng có thể chia sẻ giữa các bên. Ví dụ rút gọn theo JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "sessionId", "mode", "capacity", "registeredSeats",
    "opensAtIso", "closesAtIso"
  ],
  "properties": {
    "sessionId": {
      "type": "string",
      "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_-]{2,31}$"
    },
    "mode": { "enum": ["online", "onsite"] },
    "capacity": { "type": "integer", "minimum": 1, "maximum": 500 },
    "registeredSeats": { "type": "integer", "minimum": 0 },
    "opensAtIso": { "type": "string", "format": "date-time" },
    "closesAtIso": { "type": "string", "format": "date-time" },
    "meetingCode": { "type": "string", "minLength": 3 },
    "roomId": { "type": "string", "minLength": 3 }
  },
  "allOf": [
    {
      "if": {
        "properties": { "mode": { "const": "online" } },
        "required": ["mode"]
      },
      "then": {
        "required": ["meetingCode"],
        "not": { "required": ["roomId"] }
      }
    },
    {
      "if": {
        "properties": { "mode": { "const": "onsite" } },
        "required": ["mode"]
      },
      "then": {
        "required": ["roomId"],
        "not": { "required": ["meetingCode"] }
      }
    }
  ],
  "additionalProperties": false
}
~~~

Schema này cố ý là bản rút gọn và **không thay thế** validator nghiệp vụ:

- `format: "date-time"` không tự đảm bảo bộ công cụ đang bật chế độ kiểm tra `format`; trong Draft 2020-12, cần cấu hình/vocabulary hỗ trợ `format-assertion` nếu muốn kiểm tra như một assertion.
- Schema chấp nhận nhiều cách biểu diễn thời gian RFC 3339 hơn hàm `parseCanonicalUtc`; nếu cần duy nhất dạng `.sssZ`, phải bổ sung quy tắc.
- `minLength: 3` cho `meetingCode` và `roomId` chưa chặt bằng `isIdentifier` trong ví dụ TypeScript. Một hợp đồng sản phẩm phải thống nhất hai nơi, chẳng hạn đưa cùng biểu thức `pattern` vào schema.
- JSON Schema chuẩn không có cách tổng quát để nói `registeredSeats <= capacity` bằng phép tham chiếu giá trị của trường khác; quy tắc này nên nằm ở validator nghiệp vụ hoặc cơ chế có khả năng hỗ trợ tương ứng.
- Schema không chứng minh được ID có thật, người gọi có quyền truy cập hay dữ liệu không bị ghi cạnh tranh.

Khi tổ chức dùng JSON Schema, OpenAPI hoặc một thư viện validate runtime, nên xác định **nguồn hợp đồng chuẩn** và cách sinh/chia sẻ kiểu, tránh duy trì nhiều bản mô tả tương tự nhưng dễ lệch nhau. Trình biên dịch, schema và validator nghiệp vụ bổ sung cho nhau; không cơ chế đơn lẻ nào giải quyết toàn bộ.

## 9. Quy trình xử lý dữ liệu ở ranh giới hệ thống

Một pipeline thực tế có thể tổ chức như sau:

~~~text
Nguồn ngoài (HTTP, queue, file, database cũ)
                  |
                  v
      Giới hạn kích thước / cú pháp
                  |
                  v
         Parse về kiểu unknown
                  |
                  v
      Kiểm tra cấu trúc và kiểu
                  |
                  v
       Kiểm tra miền và chuẩn hóa
                  |
                  v
       Kiểm tra ràng buộc liên trường
                  |
                  v
       Dữ liệu miền đã được xác thực
                  |
                  v
       Xử lý nghiệp vụ / quyền truy cập
                  |
                  v
       Cập nhật / I/O với bảo đảm phù hợp
~~~

Đây là thứ tự khái niệm; trong triển khai, chuẩn hóa và validation đôi khi cần lặp lại có kiểm soát. Hãy phân biệt hai loại thao tác:

- **Parse/normalize:** chuyển chuỗi ngày thành dạng chuẩn, quy đổi đơn vị hoặc cắt khoảng trắng *nếu hợp đồng cho phép*. Điều này có thể thay đổi dữ liệu.
- **Validate:** xác nhận cấu trúc và bất biến của dữ liệu ở dạng mà logic sẽ thực sự sử dụng.

Ví dụ, nếu muốn cho phép số lượng `"20"` trong một form, hãy định nghĩa bước chuyển chuỗi sang số an toàn. Đừng để một số API chấp nhận chuỗi nhưng API khác từ chối mà không có lý do. Nếu đã chuẩn hóa, phải validate **kết quả sau chuẩn hóa**, không chỉ đầu vào ban đầu.

### Trả lỗi như một phần của hợp đồng

Một phản hồi lỗi có thể có dạng:

~~~json
{
  "error": "VALIDATION_FAILED",
  "issues": [
    {
      "path": "registeredSeats",
      "code": "EXCEEDS_CAPACITY",
      "message": "Số chỗ đã đăng ký vượt sức chứa"
    },
    {
      "path": "closesAtIso",
      "code": "INVALID_WINDOW",
      "message": "Đóng đăng ký phải sau mở đăng ký"
    }
  ]
}
~~~

Ứng dụng nên giữ mã lỗi ổn định để client xử lý tự động, còn thông điệp có thể được dịch theo ngôn ngữ. Không đưa dữ liệu nhạy cảm, stack trace hoặc chi tiết hạ tầng vào phản hồi công khai. Nếu giới hạn số lỗi trả về, hãy định nghĩa cách chọn lỗi để tránh payload quá lớn.

Trong batch processing, có thể thu thập lỗi của từng dòng kèm `rowIndex` và `path`; với một thao tác yêu cầu tất cả phần tử hợp lệ trước khi ghi, cần kiểm tra cả lô hoặc có chính sách rollback rõ ràng. Đây là cách tận dụng việc **tách dữ liệu khỏi xử lý**: validator nhận dữ liệu, trả lỗi/dữ liệu đúng và có thể tái sử dụng cho API hoặc pipeline nhập liệu.

## 10. Kiểm thử validator và các bất biến

Một validator có thể chứa nhiều nhánh. Hãy xây bộ kiểm thử từ **đặc tả hợp đồng**, không chỉ lặp lại điều kiện có sẵn trong mã. Với ví dụ phiên học:

| Nhóm | Đầu vào thử | Kết quả mong đợi |
|---|---|---|
| Cấu trúc | `null`, mảng, chuỗi | `INVALID_OBJECT` |
| Kiểu | `capacity: "20"` | Từ chối, không ngầm chuyển chuỗi thành số |
| Số không hợp lệ | `capacity: NaN`, `Infinity`, `1.5` | Từ chối |
| Biên dưới | `capacity: 0` và `capacity: 1` | Từ chối 0, nhận 1 |
| Biên trên | `capacity: 500` và `capacity: 501` | Nhận 500, từ chối 501 |
| Quan hệ | `registeredSeats: 21` khi `capacity: 20` | `EXCEEDS_CAPACITY` |
| Thời gian | `closesAtIso` bằng hoặc trước `opensAtIso` | `INVALID_WINDOW` |
| Biến thể online | Thiếu `meetingCode` hoặc có thêm `roomId` | Lỗi tương ứng |
| Biến thể onsite | Thiếu `roomId` hoặc có thêm `meetingCode` | Lỗi tương ứng |
| Trường lạ | Thêm `isAdmin: true` | `UNKNOWN_FIELD` |
| Dữ liệu hợp lệ | Phiên online/onsite đầy đủ và nhất quán | `ok: true` và dữ liệu đúng |

Có thể viết các ca kiểm thử đơn vị:

~~~typescript
// Ví dụ sử dụng Node.js test runner, cùng phạm vi module.
import assert from "node:assert/strict";
import { test } from "node:test";

const validSession = {
  sessionId: "session-42",
  mode: "online",
  capacity: 20,
  registeredSeats: 8,
  opensAtIso: "2026-12-20T08:00:00.000Z",
  closesAtIso: "2026-12-21T08:00:00.000Z",
  meetingCode: "meet-42",
};

test("số chỗ đã đăng ký không vượt sức chứa", () => {
  const result = validateSession({
    ...validSession,
    registeredSeats: 21,
  });
  assert.equal(result.ok, false);
  if (!result.ok) {
    assert.ok(
      result.issues.some(issue => issue.code === "EXCEEDS_CAPACITY")
    );
  }
});

test("phiên online hợp lệ", () => {
  const result = validateSession(validSession);
  assert.equal(result.ok, true);
});
~~~

Đoạn test giả định `validateSession` được khai báo trong cùng module hoặc được import; khi tích hợp vào repository cần điều chỉnh đường dẫn import và cấu hình TypeScript phù hợp. Đây là **minh họa để học**, không phải kết quả chạy thử trong dự án.

### Kiểm thử tính chất (property-based)

Ngoài ca ví dụ, có thể kiểm tra những tính chất tổng quát:

- Với mọi kết quả thành công, `capacity` là số nguyên từ 1 đến 500.
- Với mọi kết quả thành công, `0 <= registeredSeats <= capacity`.
- Với mọi kết quả thành công, `closesAtIso` nằm sau `opensAtIso`.
- Với mọi phiên `online` hợp lệ, không có `roomId` trong dữ liệu đã trả.
- Validator không sửa đầu vào; cùng một đầu vào JSON không bị thay đổi cho cùng kết quả.

Tính chất giúp phát hiện trường hợp biên chưa nghĩ tới. Tuy nhiên, kiểm thử không chứng minh mọi đầu vào đều hợp lệ: vẫn cần xem xét bất biến, giới hạn runtime và luồng ghi đồng thời.

## 11. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách điều chỉnh |
|---|---|---|
| Chỉ kiểm tra kiểu | `capacity` đúng kiểu `number` nhưng âm hoặc vượt ngưỡng | Kiểm tra miền và đơn vị |
| Dùng `as SomeType` thay validator | Dữ liệu ngoài bị gán kiểu mà không có kiểm tra runtime | Nhận `unknown`, xác thực rồi mới sử dụng |
| Dùng `if (!value)` cho mọi trường | Từ chối nhầm `0` hoặc `false` | Kiểm tra thiếu, `null` và giá trị rỗng riêng |
| So sánh liên trường trước khi xác nhận kiểu | Có thể ép kiểu ngầm, tạo kết quả và thông báo sai | Kiểm tra từng trường trước, liên trường sau |
| Lặng lẽ ép chuỗi thành số hoặc tự sửa dữ liệu | Đầu vào thay ý nghĩa, khó tái lập kết quả | Công bố bước chuẩn hóa và validate kết quả |
| Dùng thời gian theo múi giờ ngầm định | Cùng dữ liệu cho kết quả khác theo môi trường | Định nghĩa định dạng, múi giờ và quy tắc chuyển đổi |
| Xác nhận `courseId` có thật bằng một lần đọc rồi tin sẽ luôn tồn tại | Xóa/ghi đồng thời vẫn làm mất tính nhất quán | Sử dụng ràng buộc lưu trữ, transaction hoặc cơ chế phù hợp |
| Mỗi lớp tự viết lại cùng quy tắc | Validator ở API, batch và database dễ lệch nhau | Dùng mô tả hợp đồng chung và phân công nơi thực thi |
| Trả lỗi chỉ là một chuỗi chung | Client khó gắn lỗi vào trường và kiểm thử | Trả mã lỗi, đường dẫn, thông báo có cấu trúc |
| Kiểm tra lại cùng dữ liệu ở mọi hàm nhỏ | Lặp mã và chi phí không cần thiết | Kiểm tra ở ranh giới tin cậy; giữ kiểu miền đã xác thực |
| Coi schema của DB là hợp đồng hoàn chỉnh | DB không biết hết quan hệ nghiệp vụ, quyền hay tương tác ngoài DB | Dùng schema, validator miền và ràng buộc lưu trữ bổ trợ nhau |

## 12. Chi phí, hiệu năng và khả năng tiến hóa

Validation cũng có chi phí CPU và bộ nhớ. Với dữ liệu lớn, kiểm tra từng phần tử có thể là công việc đáng kể. Cách tối ưu đúng phụ thuộc yêu cầu:

- **Kiểm tra một lần ở ranh giới:** sau khi tạo cấu trúc dữ liệu đã xác thực, cho phép các hàm nội bộ tin vào hợp đồng thay vì parse lại toàn bộ trong mỗi vòng lặp.
- **Đặt giới hạn trước khi parse sâu:** giới hạn kích thước request, số phần tử và độ sâu phù hợp để tránh dữ liệu quá lớn làm cạn tài nguyên.
- **Dùng batch khi hợp lý:** gom lỗi theo dòng trong nhập liệu; cân bằng giữa phản hồi chi tiết và chi phí tạo hàng triệu object lỗi.
- **Đo trước khi tối ưu:** benchmark đại diện cho payload thật, phân biệt thời gian giải mã, kiểm tra, I/O và ghi.
- **Tách bố trí bộ nhớ khỏi quy tắc kiểm tra:** kiểu miền có thể được chuyển sang mảng liên tục, SoA, ECS hoặc đường xử lý SIMD ở bước hiệu năng; hợp đồng miền giá trị vẫn phải được bảo đảm ở nơi dữ liệu đi vào.

Khi thay đổi hợp đồng, cần định nghĩa chính sách **tương thích phiên bản**:

1. Trường mới bắt buộc hay tùy chọn? Dữ liệu cũ thiếu trường phải xử lý ra sao?
2. Siết miền giá trị có khiến dữ liệu đang lưu trở nên không hợp lệ không?
3. Client cũ có gửi enum cũ hoặc trường từng hợp lệ không?
4. Cần chuyển đổi dữ liệu cũ, chạy song song hai phiên bản hay hỗ trợ đọc phiên bản cũ không?
5. Ai sở hữu hợp đồng và cách giám sát tỷ lệ dữ liệu bị từ chối sau triển khai?

**Đừng xem validation chỉ là một đoạn `if`.** Nó là một phần của giao diện giữa các thành phần và cần được thay đổi có chủ đích.

## 13. Quy trình thực hành cho một loại dữ liệu mới

**Bước 1 — Viết ngữ nghĩa.** Dữ liệu đại diện điều gì, ai tạo nó, ai có quyền sửa, đơn vị nào được sử dụng?

**Bước 2 — Liệt kê trường.** Với mỗi trường, ghi kiểu, bắt buộc/tùy chọn, cho phép `null` hay không, giá trị mặc định và ý nghĩa khi thiếu.

**Bước 3 — Xác định miền.** Giới hạn số, độ dài chuỗi, enum, định dạng ngày giờ, số lượng phần tử mảng và độ chính xác.

**Bước 4 — Xác định bất biến liên trường.** So sánh, phụ thuộc có điều kiện, tính duy nhất, quan hệ tổng–thành phần và chuyển trạng thái.

**Bước 5 — Phân loại quy tắc cần ngữ cảnh.** Đánh dấu kiểm tra cần database, quyền truy cập, thời gian hiện tại, trạng thái bên ngoài hoặc thao tác nguyên tử.

**Bước 6 — Thiết kế kết quả lỗi.** Chọn cách trả `path`, `code`, thông báo, fail-fast hay tích lũy lỗi theo nhu cầu client.

**Bước 7 — Viết validator và kiểm thử.** Kiểm tra ranh giới, trường hợp sai kiểu, sai giá trị, điều kiện chéo và tình huống hợp lệ.

**Bước 8 — Kết nối các tầng.** Kiểm soát việc giải mã, validate runtime, nghiệp vụ và transaction ở những điểm chịu trách nhiệm; không để dữ liệu chưa được xác thực đi thẳng vào lõi xử lý.

## 14. Bài tập tự luyện

### Bài tập A — Hợp đồng cho đơn hàng

Thiết kế `OrderInput` gồm danh sách dòng hàng, `subtotalCents`, `discountCents` và `totalCents`. Xác định kiểu và miền của từng trường, cách tính tổng và điều kiện `discountCents <= subtotalCents`. Nếu giá bán được xác định bởi hệ thống thay vì người mua, hãy chỉ ra trường nào **không nên tin từ client**.

**Tiêu chí đạt:** không dùng số thực nhị phân để tính tiền khi nghiệp vụ cần kết quả chính xác; có kiểm tra tổng, số lượng và đơn vị.

### Bài tập B — Hai biến thể thanh toán

Thiết kế hợp đồng thanh toán `kind = "bank_transfer"` yêu cầu `bankReference` hoặc `kind = "card"` yêu cầu `paymentToken`. Hai trường riêng của từng biến thể không được xuất hiện cùng nhau. Hãy viết tagged union và ít nhất sáu dữ liệu kiểm thử sai/hợp lệ.

**Tiêu chí đạt:** giải thích được vì sao chỉ kiểm tra từng trường “là chuỗi” chưa đủ; không ghi dữ liệu thẻ nhạy cảm vào log lỗi.

### Bài tập C — Khoảng thời gian

Viết validator nhận `startsAtIso`, `endsAtIso` và `maxDurationMinutes`. Yêu cầu thời điểm kết thúc sau bắt đầu, không vượt giới hạn cho phép và đều có múi giờ tường minh. Thử các trường hợp bằng nhau, sai định dạng, vượt giới hạn và khác offset.

**Tiêu chí đạt:** so sánh được thời điểm thật sau khi parse và biết quy tắc nào phụ thuộc định dạng/miền giá trị.

### Bài tập D — Validation không đủ cho cạnh tranh

Giả sử hai học viên cùng đăng ký chỗ cuối cùng trong một lớp. Hãy nêu những gì validator thuần có thể kiểm tra, những gì bắt buộc giao cho transaction hoặc phép cập nhật nguyên tử, và kiểm thử nào chứng minh hệ thống không đăng ký vượt sức chứa.

**Tiêu chí đạt:** phân biệt tính hợp lệ của bản ghi đầu vào với bất biến của hệ thống khi nhiều thao tác đồng thời.

## 15. Checklist tự đánh giá

- [ ] Các trường có tên, kiểu, đơn vị, ý nghĩa và trạng thái bắt buộc/tùy chọn rõ ràng.
- [ ] Có quy tắc riêng cho thiếu trường, `null`, chuỗi rỗng, `0` và `false`.
- [ ] Đã định nghĩa giới hạn số, độ chính xác, enum, định dạng chuỗi và thời gian.
- [ ] Các bất biến liên trường được viết thành điều kiện có thể kiểm thử.
- [ ] Dữ liệu không tin cậy được kiểm tra lúc chạy, không chỉ ép kiểu tĩnh.
- [ ] Kiểm tra liên trường chỉ chạy khi những giá trị tham gia đã được xác thực đủ.
- [ ] Chuẩn hóa có quy tắc rõ và kết quả sau chuẩn hóa được kiểm tra lại.
- [ ] Validator trả kết quả hoặc lỗi có mã/đường dẫn để phía gọi xử lý.
- [ ] Ràng buộc tồn tại, quyền và cập nhật đồng thời được phân công cho tầng phù hợp.
- [ ] Hợp đồng giữa code, schema trao đổi và lưu trữ không mâu thuẫn.
- [ ] Có test cho giá trị biên, kiểu sai, biến thể có điều kiện và dữ liệu hợp lệ.
- [ ] Khi thay đổi schema/miền giá trị, đã cân nhắc dữ liệu cũ và tương thích client.

## Kết luận

Một hợp đồng dữ liệu đáng tin cậy cần vượt qua **ba lớp kiểm tra**: **đúng kiểu và hình dạng → đúng miền giá trị → đúng quan hệ giữa các trường**. Với dữ liệu không tin cậy, hãy xác thực tại ranh giới, trả kết quả và lỗi tường minh rồi để lõi nghiệp vụ xử lý dữ liệu đã có hợp đồng rõ ràng. Những điều kiện phụ thuộc quyền, thực thể bên ngoài hoặc cập nhật đồng thời vẫn cần cơ chế bảo đảm riêng.

Làm rõ hợp đồng từ sớm giúp giảm trạng thái ẩn, tách dữ liệu khỏi xử lý và hạn chế lỗi khi chuyển dữ liệu giữa API, bộ nhớ, dịch vụ và hệ thống lưu trữ. Khi tối ưu bố trí bộ nhớ, tính cục bộ, xử lý theo lô hoặc SIMD về sau, các bất biến nghiệp vụ vẫn là tiêu chuẩn phải được bảo toàn.
