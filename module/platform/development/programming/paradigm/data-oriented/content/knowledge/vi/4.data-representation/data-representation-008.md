# Thời gian, tiền tệ, đơn vị đo và các kiểu giá trị nghiệp vụ

Trong **Data-Oriented Programming (DOP)**, thiết kế dữ liệu không dừng ở việc chọn `string`, `number` hay một lớp đối tượng. Cần mô tả chính xác **giá trị có ý nghĩa gì, dùng đơn vị nào, có hợp lệ không và được phép kết hợp với giá trị nào**. Những quy tắc này tạo thành *hợp đồng dữ liệu* để các hàm xử lý hoạt động rõ ràng, dễ kiểm thử và ít phụ thuộc trạng thái biến đổi bên ngoài.

Một `number` có thể là 3 mét, 3 kilômét, 3 giây, 3 đồng hoặc một thời điểm biểu diễn bằng mili giây. Một `string` có thể là mã khách hàng, ngày lịch, ngày giờ theo UTC hoặc mã tiền tệ. Nếu tất cả đều chỉ là kiểu nguyên thủy, chương trình dễ chấp nhận các phép toán có vẻ đúng cú pháp nhưng sai nghiệp vụ.

Ví dụ:

```ts
const distance = 2500;         // 2500 mét hay 2500 kilômét?
const amount = 1999;           // 1999 đồng hay 19,99 USD?
const deliveryDate = "2026-12-14"; // Ngày theo lịch nào, tại múi giờ nào?

// Cú pháp hợp lệ nhưng ý nghĩa không xác định nếu thiếu hợp đồng:
const result = distance + amount;
```

Bài học thuộc chương **Biểu diễn dữ liệu** của module `DATA_ORIENTED_PROGRAMMING`. Ta sẽ xây dựng cách biểu diễn rõ ràng cho **thời gian, tiền tệ, đại lượng có đơn vị và kiểu giá trị nghiệp vụ**, rồi xem cách giữ nguyên ngữ nghĩa ấy khi chuyển sang mảng liên tục, xử lý theo lô, ECS hoặc SIMD để tối ưu hiệu năng.

## 1. Bắt đầu từ ngữ nghĩa trước khi chọn kiểu lưu trữ

Với mỗi trường dữ liệu, cần trả lời ít nhất sáu câu hỏi:

1. Giá trị biểu diễn **điều gì**: thời điểm, khoảng thời gian, số tiền, độ dài, khối lượng, tỷ lệ hay định danh?
2. **Đơn vị, hệ quy chiếu và độ chính xác** là gì: VND, xu USD, gam, mét, mili giây, UTC hay múi giờ địa phương?
3. **Miền hợp lệ** gồm những gì: âm được không, bằng không được không, tối đa bao nhiêu, có chấp nhận giá trị không tồn tại không?
4. Những **phép toán nào hợp nghĩa**: cộng, trừ, so sánh, nhân với tỷ lệ, chuyển đổi đơn vị hoặc so theo thời gian?
5. Giá trị được **biểu diễn và trao đổi** như thế nào: chuỗi ISO 8601, chuỗi thập phân, số nguyên nhỏ nhất hay bản ghi gồm giá trị và đơn vị?
6. Có cần **tính bất biến và quy tắc làm tròn** không: giá trị có được sửa sau khi tạo, có giữ phiên bản quy tắc hoặc thời điểm định giá không?

| Ý nghĩa nghiệp vụ | Biểu diễn dễ gây nhầm lẫn | Hợp đồng tường minh hơn |
| --- | --- | --- |
| Thời điểm xảy ra sự kiện | `"14/12/2026 10:30"` | Thời điểm UTC chuẩn hoặc epoch mili giây, kèm quy ước định dạng. |
| Ngày giao hàng | `Date` với giờ ngẫu nhiên | `LocalDate` dạng `YYYY-MM-DD`, gắn với lịch và múi giờ nghiệp vụ. |
| Thời lượng xử lý | `5000` | `durationMillis = 5000` hoặc kiểu `DurationMillis`. |
| Số tiền | `19.99` | `{ currency: "USD", amountMinor: "1999" }` nếu dùng đơn vị cent. |
| Khoảng cách | `2.5` | `distanceMeters = 2500` hoặc giá trị có đơn vị. |
| Khối lượng kiện hàng | `1.2` | `weightGrams = 1200`. |
| Trạng thái đơn hàng | `"done"` | Tập giá trị được kiểm soát và quy tắc chuyển trạng thái rõ. |

**Nguyên tắc:** diễn tả ý nghĩa trong tên trường, kiểu và ràng buộc; không bắt mọi hàm phải đoán từ ngữ cảnh. Có thể dùng bản ghi dữ liệu đơn giản cho hợp đồng công khai và chọn cấu trúc vật lý khác trong phần xử lý hiệu năng cao.

## 2. Biểu diễn thời gian: phân biệt thời điểm, ngày lịch và thời lượng

### 2.1. Ba loại dữ liệu thời gian không được đánh đồng

| Loại | Ví dụ | Ý nghĩa và cách sử dụng |
| --- | --- | --- |
| **Instant** (thời điểm tuyệt đối) | `2026-12-13T08:15:00.000Z` | Một mốc cụ thể trên dòng thời gian; dùng để ghi sự kiện, so trước/sau và tính khoảng cách giữa hai thời điểm. |
| **Local date** (ngày lịch) | `2026-12-14` | Một ngày trên lịch, chưa xác định thời điểm cụ thể; dùng cho ngày sinh, ngày đến hạn, ngày làm việc. |
| **Local date-time** | `2026-12-14 09:00` tại `Asia/Ho_Chi_Minh` | Giờ trên đồng hồ tại một vùng; cần múi giờ và quy tắc giải quyết mơ hồ trước khi suy ra Instant. |
| **Duration** (thời lượng) | `900000` mili giây | Khoảng dài cố định 15 phút; có thể cộng vào Instant. |
| **Calendar period** (khoảng theo lịch) | “1 tháng”, “1 ngày làm việc” | Phụ thuộc ngày bắt đầu, lịch và quy tắc nghiệp vụ; không phải luôn là số mili giây cố định. |

Ngày `2026-12-14` không đồng nghĩa `2026-12-14T00:00:00Z`. Trong múi giờ `Asia/Ho_Chi_Minh` (UTC+07:00 vào thời điểm của ví dụ), đầu ngày 14/12/2026 tương ứng **17:00 UTC của ngày 13/12/2026**. Chuyển một ngày lịch thành Instant mà bỏ qua múi giờ có thể làm lệch ngày giao hàng hoặc hạn thanh toán.

Tương tự, một ngày trên lịch không luôn dài chính xác 24 giờ ở các khu vực áp dụng giờ mùa hè (*daylight saving time*). “Cộng 24 giờ” và “sang ngày lịch kế tiếp” là hai phép toán khác nhau. Khi có múi giờ đổi giờ, một giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần; hợp đồng cần chỉ rõ xử lý trường hợp này như thế nào.

### 2.2. UTC, độ lệch UTC và mã múi giờ

- **UTC** là hệ quy chiếu để biểu diễn một thời điểm thống nhất giữa các hệ thống.
- **UTC offset**, chẳng hạn `+07:00`, cho biết độ lệch tại một thời điểm; nó không chứa toàn bộ quy tắc lịch sử và thay đổi giờ.
- **Mã múi giờ IANA**, chẳng hạn `Asia/Ho_Chi_Minh` hoặc `America/Los_Angeles`, định danh quy tắc múi giờ để diễn giải giờ địa phương theo ngày cụ thể.

Khi API gửi Instant, nên yêu cầu chuỗi ISO 8601 có `Z` hoặc độ lệch UTC rõ ràng, hoặc dùng epoch mili giây với đơn vị được quy định chính xác. Nếu ứng dụng cần đặt lịch “9 giờ sáng hằng ngày tại một thành phố”, nên lưu **giờ địa phương cùng mã múi giờ và chính sách xử lý thay đổi giờ**; không thể thay bằng một offset cố định cho mọi ngày trong tương lai.

### 2.3. Ranh giới thời gian và nguồn đồng hồ

Một số quy tắc giúp kết quả xác định:

- Phân biệt **event time** (lúc sự kiện thực sự xảy ra) và **processing time** (lúc hệ thống tiếp nhận/xử lý). Sự kiện có thể đến muộn hoặc sai thứ tự.
- Với khoảng thời gian truy vấn, ưu tiên quy ước nửa mở **`[startInclusive, endExclusive)`**. Hai khoảng liền kề không đếm trùng sự kiện đúng tại ranh giới.
- Chỉ dùng một độ chính xác thống nhất trong từng hợp đồng: giây, mili giây hay nano giây. Không cộng nhầm `epochSeconds` với `durationMillis`.
- Với tính toán cần thời điểm hiện tại, **đọc đồng hồ ở ranh giới I/O và truyền Instant vào hàm**; điều này giúp kiểm thử với thời điểm cố định.
- Khi cần đo thời gian thực thi, dùng đồng hồ đo khoảng thời gian đơn điệu (*monotonic clock*) của nền tảng thay vì giả định đồng hồ lịch không bị điều chỉnh.

Ví dụ: nếu có hai đợt tổng hợp trong ngày, dùng các khoảng `[08:00, 09:00)` và `[09:00, 10:00)` tại cùng hệ quy chiếu; sự kiện đúng `09:00` chỉ thuộc khoảng thứ hai.

### 2.4. Thời gian trong JavaScript/TypeScript

`Date` của JavaScript thường biểu diễn Instant bằng số mili giây kể từ mốc Unix; múi giờ ảnh hưởng cách trình bày chứ không phải giá trị Instant bên trong. `Date` không tự mang ý nghĩa ngày lịch hay múi giờ nghiệp vụ. Khi nhận chuỗi ngày giờ bên ngoài, nên có bộ giải mã chặt chẽ và **không dựa vào cách runtime tự suy diễn một chuỗi thiếu offset**.

```ts
type InstantMillis = number & { readonly __unit: "epoch-millis" };

type ParseResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

function parseUtcInstant(value: unknown): ParseResult<InstantMillis> {
  // Hợp đồng này chấp nhận đúng định dạng UTC có 3 chữ số mili giây.
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    return { ok: false, error: "Thời điểm phải có dạng YYYY-MM-DDTHH:mm:ss.SSSZ" };
  }
  const millis = Date.parse(value);
  if (!Number.isFinite(millis) || new Date(millis).toISOString() !== value) {
    return { ok: false, error: "Thời điểm UTC không tồn tại hoặc không hợp lệ" };
  }
  return { ok: true, value: millis as InstantMillis };
}
```

Đoạn mã sử dụng `Date.parse()` nhưng kiểm tra lại định dạng chuẩn sau khi giải mã để tránh chấp nhận thời điểm bị chuẩn hóa ngoài ý muốn. Kiểu gắn nhãn `InstantMillis` chỉ hỗ trợ phân biệt tại **thời điểm biên dịch**; kiểm tra runtime vẫn nằm ở `parseUtcInstant`. Khi xử lý dữ liệu vượt phạm vi `Date`/mili giây hoặc cần ngày giờ địa phương theo múi giờ, phải dùng kiểu và thư viện thời gian phù hợp với nền tảng.

## 3. Biểu diễn tiền tệ: đúng đơn vị nhỏ nhất, đúng phép toán

### 3.1. Tránh số thực nhị phân cho phép tính tiền tùy ý

Một lỗi nổi tiếng trong JavaScript:

```ts
0.1 + 0.2 === 0.3; // false
```

Số `number` dùng biểu diễn dấu phẩy động nhị phân; một số phân số thập phân không được lưu chính xác tuyệt đối. Khi số tiền chịu các quy tắc làm tròn hoặc cần đối soát, **không nên dùng phép cộng số thực tùy ý mà không có chính sách định lượng**.

Các lựa chọn phổ biến:

| Biểu diễn | Khi phù hợp | Giới hạn cần biết |
| --- | --- | --- |
| **Số nguyên đơn vị tiền nhỏ nhất** | Tiền có quy ước số chữ số thập phân cố định, ví dụ VND theo đồng hoặc USD theo cent | Phải xác định chính xác số đơn vị nhỏ nhất; `number` chỉ chính xác với số nguyên an toàn. |
| **`bigint` đơn vị nhỏ nhất** | Muốn giữ số nguyên lớn một cách chính xác | JSON không trực tiếp tuần tự hóa `bigint`; cần chuyển thành chuỗi. |
| **Decimal chính xác** | Thuế, lãi, tỷ giá hoặc phép tính cần nhiều chữ số thập phân | Cần thư viện/kiểu decimal và chính sách precision, scale, rounding rõ ràng. |
| **Chuỗi thập phân ở ranh giới** | API, lưu trữ hoặc nhập liệu yêu cầu bảo toàn số chữ số | Phải parse và xác thực trước khi tính; không cộng chuỗi như số. |

Trong ví dụ này, **1 đơn vị nhỏ nhất của VND là 1 đồng**; với USD, **1 đơn vị nhỏ nhất thường dùng là 1 cent**. Cùng giá trị `1999` sẽ mang nghĩa khác nhau theo `currency` và quy ước `amountMinor`.

```json
{
  "currency": "USD",
  "amountMinor": "1999"
}
```

Bản ghi trên nghĩa là **19,99 USD**, không phải 1.999 USD. Chuỗi `"1999"` được dùng để trao đổi chính xác một số nguyên có thể lớn; bên nhận phải kiểm tra định dạng và giới hạn trước khi đưa vào phép tính.

### 3.2. Đồng tiền là một phần của giá trị

Không được cộng trực tiếp `100000 VND` với `20 USD`. Tên biến `amount` và kiểu số nguyên không đủ để ngăn lỗi. Hợp đồng tiền nên chứa ít nhất:

- **Mã tiền tệ** (`currency`), ví dụ `VND` hoặc `USD`.
- **Số tiền theo đơn vị nhỏ nhất** (`amountMinor`) hoặc decimal với scale rõ.
- **Quy tắc làm tròn** cho phép tính có phần lẻ đơn vị nhỏ nhất.
- **Nguồn và thời điểm tỷ giá** nếu có chuyển đổi tiền tệ.

```ts
type Currency = "VND" | "USD";
type Money = Readonly<{ currency: Currency; amountMinor: bigint }>;

function addMoney(a: Money, b: Money): ParseResult<Money> {
  if (a.currency !== b.currency) {
    return { ok: false, error: "Không thể cộng hai loại tiền khác nhau" };
  }
  return {
    ok: true,
    value: { currency: a.currency, amountMinor: a.amountMinor + b.amountMinor },
  };
}

const usd1: Money = { currency: "USD", amountMinor: 1999n };
const usd2: Money = { currency: "USD", amountMinor: 101n };
// addMoney(usd1, usd2) cho 2100 cent = 21,00 USD.
```

Đối với chuyển đổi ngoại tệ, cần mô hình hóa **tỷ giá và quy tắc làm tròn như dữ liệu đầu vào**, chẳng hạn tỷ lệ dạng phân số nguyên hoặc decimal, cùng mã tiền nguồn/đích và thời điểm hiệu lực. Chuyển đổi xong mới cộng với khoản tiền cùng loại. Với thuế hoặc chiết khấu, phải ghi rõ **làm tròn ở từng dòng hay trên toàn hóa đơn**: hai cách có thể cho tổng khác nhau.

Ví dụ tích cực về một quy tắc nghiệp vụ: với cước tính bằng VND và số kilômét tính phí được làm tròn **lên nguyên kilômét**, tiền có thể được tính hoàn toàn bằng số nguyên. Cần phân biệt đây là **làm tròn đại lượng tính phí**, không phải quy tắc làm tròn tiền.

## 4. Đơn vị đo: số đúng nhưng đơn vị sai vẫn là lỗi

### 4.1. Chuẩn hóa đơn vị tại ranh giới

Một hệ thống vận chuyển có thể nhận khối lượng theo kg từ giao diện người dùng nhưng xử lý và lưu theo **gam**, trong khi quãng đường được nhận theo km và xử lý theo **mét**. Chọn một đơn vị chuẩn cho mỗi đại lượng giúp phần lõi không phải liên tục đoán hoặc đổi đơn vị.

| Đại lượng | Đơn vị chuẩn trong ví dụ | Quy tắc chuyển đổi |
| --- | --- | --- |
| Chiều dài / khoảng cách | Mét (`m`) | `1 km = 1000 m`. |
| Khối lượng | Gam (`g`) | `1 kg = 1000 g`. |
| Thời lượng | Mili giây (`ms`) | `1 s = 1000 ms`. |
| Tốc độ | Mét/giây (`m/s`) | Tính từ quãng đường và thời lượng sau khi cùng hệ đơn vị. |
| Tiền cước | Đồng Việt Nam (`VND`) | Số nguyên đồng theo hợp đồng đã chốt. |

Không nên chỉ đổi tên biến `weightKg` thành `weightGrams`: giá trị cũng phải được chuyển bằng phép tính đúng. Nếu người dùng nhập `1.25 kg`, lớp tiếp nhận cần tạo `1250 g` theo quy tắc làm tròn và miền cho phép. Nếu cần đo chính xác tới phần nhỏ hơn gam, chọn đơn vị chuẩn nhỏ hơn hoặc loại decimal phù hợp, thay vì âm thầm làm mất thông tin.

### 4.2. Kiểu gắn đơn vị ở mức TypeScript

```ts
type Brand<T, Unit extends string> = T & { readonly __unit: Unit };

type Meters = Brand<number, "meters">;
type Grams = Brand<number, "grams">;

function metersFromInteger(value: number): ParseResult<Meters> {
  return Number.isSafeInteger(value) && value > 0
    ? { ok: true, value: value as Meters }
    : { ok: false, error: "Khoảng cách phải là số nguyên mét dương" };
}

function gramsFromInteger(value: number): ParseResult<Grams> {
  return Number.isSafeInteger(value) && value > 0
    ? { ok: true, value: value as Grams }
    : { ok: false, error: "Khối lượng phải là số nguyên gam dương" };
}
```

Các *branded type* giảm khả năng vô tình truyền gam vào hàm cần mét trong mã TypeScript, nhưng **không tạo ra lớp bảo vệ runtime**. Khi dữ liệu đến từ JSON, CSV hoặc cơ sở dữ liệu, phải kiểm tra kiểu, giới hạn và đơn vị ở ranh giới thực tế. Nếu ai đó ép kiểu bằng `as`, họ cũng có thể bỏ qua hợp đồng; vì vậy cần đặt hàm xây dựng đã xác thực ở nơi kiểm soát được.

### 4.3. Những phép tính cần đặc biệt cẩn thận

- **Cộng/trừ:** chỉ cộng cùng đại lượng và đơn vị đã quy về chuẩn, ví dụ 500 m + 750 m = 1250 m.
- **Nhân/chia:** đại lượng kết quả có thể đổi loại; ví dụ `meters / seconds` tạo **tốc độ** `m/s`, không còn là khoảng cách.
- **Giới hạn:** độ dài, cân nặng và thời lượng thường không âm; nhưng nhiệt độ Celsius và độ chênh nhiệt độ có quy tắc khác nhau. Không dùng cùng phép chuyển cho mọi đại lượng.
- **Làm tròn:** đơn vị đo thực tế và đơn vị tính phí có thể khác nhau. Kiện hàng 1201 g có thể bị tính theo **2 kg bắt đầu**, nhưng khối lượng thực vẫn phải là 1201 g.
- **Chuyển đổi không nguyên:** nếu đổi sang đơn vị khiến số bị lẻ, phải xác định độ chính xác và làm tròn; tránh tự làm tròn ở nhiều bước khác nhau.

## 5. Kiểu giá trị nghiệp vụ và các bất biến

Một *value type* được hiểu theo **giá trị và quy tắc hợp lệ** của nó, thay vì cần một định danh riêng hoặc trạng thái sống lâu dài. Ví dụ: `Money`, `Distance`, `LocalDate`, `DateRange`, `EmailAddress`, `OrderStatus`, `ShippingQuote`.

### 5.1. Đặc điểm của một kiểu giá trị tốt

- Có **nghĩa cụ thể**: `InstantMillis` khác `DurationMillis`; `WeightGrams` khác `DistanceMeters`.
- Có **miền hợp lệ**: ngày thật trên lịch, số tiền được biểu diễn an toàn, khoảng thời gian có đầu trước cuối.
- Có **phép toán có nghĩa**: cộng hai số tiền cùng loại, lấy khoảng cách thời gian giữa hai Instant, đổi mét sang kilômét.
- Có **so sánh theo giá trị** khi nghiệp vụ yêu cầu; không phụ thuộc việc hai bản ghi có cùng địa chỉ bộ nhớ hay không.
- Có **định dạng trao đổi ổn định** và quy tắc tương thích phiên bản khi lưu hoặc truyền qua API.

```ts
type TimeRange = Readonly<{
  startInclusive: InstantMillis;
  endExclusive: InstantMillis;
}>;

function makeTimeRange(
  start: InstantMillis,
  end: InstantMillis,
): ParseResult<TimeRange> {
  if (end <= start) {
    return { ok: false, error: "Thời điểm kết thúc phải sau bắt đầu" };
  }
  return { ok: true, value: { startInclusive: start, endExclusive: end } };
}

function containsInstant(range: TimeRange, point: InstantMillis): boolean {
  return range.startInclusive <= point && point < range.endExclusive;
}
```

Thay vì cài mọi quy tắc trong getter/setter của một đối tượng có trạng thái mutable, ta có thể dùng bản ghi dữ liệu rõ nghĩa và các hàm tạo/biến đổi tách biệt. `Readonly` diễn tả ý định bất biến ở TypeScript; khi nhiều thành phần cùng giữ tham chiếu, phải có quy ước về quyền sở hữu, sao chép hoặc đóng băng runtime nếu thật sự cần bảo đảm dữ liệu không đổi.

### 5.2. Dùng kiểu tổng thay cho chuỗi trạng thái tự do

Với trạng thái nghiệp vụ, một *discriminated union* thể hiện những trường chỉ xuất hiện trong trạng thái tương ứng:

```ts
type DeliveryState =
  | { status: "CREATED"; createdAt: InstantMillis }
  | { status: "DISPATCHED"; dispatchedAt: InstantMillis; courierId: string }
  | { status: "DELIVERED"; deliveredAt: InstantMillis; receiverId: string }
  | { status: "CANCELLED"; cancelledAt: InstantMillis; reason: string };
```

Kiểu này giúp ngăn trường hợp một bản ghi có `status: "DELIVERED"` nhưng không có `deliveredAt` tại thời điểm biên dịch. Tuy vậy, các **chuyển trạng thái hợp lệ** (ví dụ không được chuyển từ `DELIVERED` về `CREATED`) vẫn phải được kiểm soát bằng hàm nghiệp vụ hoặc chính sách xác thực runtime; TypeScript không tự thực hiện quy tắc chuyển trạng thái.

## 6. Ví dụ hoàn chỉnh: tính báo giá giao hàng với giá trị có đơn vị

Giả sử hệ thống giao hàng nhận ba đầu vào: quãng đường tính bằng **mét**, khối lượng tính bằng **gam** và thời điểm lấy hàng ở **UTC**. Báo giá chỉ được lập cho thời điểm lấy hàng trong tương lai.

Quy tắc của ví dụ:

- Phí cơ bản: **15.000 VND**.
- Cước khoảng cách: **1.000 VND cho mỗi kilômét bắt đầu**; 2.501 m được tính thành 3 km.
- Cước khối lượng: **2.000 VND cho mỗi kilôgam bắt đầu**; 1.201 g được tính thành 2 kg.
- Báo giá hết hạn sau **15 phút** hoặc khi tới giờ lấy hàng, tùy mốc nào đến trước.
- Thời điểm hiện tại được **truyền vào** từ lớp điều phối, không được đọc bằng `Date.now()` ngay trong hàm tính.

### 6.1. Giải mã tại ranh giới hệ thống

Đoạn mã dưới đây dùng lại `ParseResult<T>`, `InstantMillis`, `Meters`, `Grams` và các hàm xây dựng đã định nghĩa ở trên.

```ts
type ShippingInput = Readonly<{
  distanceMeters: Meters;
  weightGrams: Grams;
  pickupAt: InstantMillis;
}>;

function parseShippingInput(raw: unknown): ParseResult<ShippingInput> {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    return { ok: false, error: "Dữ liệu giao hàng phải là một bản ghi" };
  }
  const record = raw as Record<string, unknown>;
  if (typeof record.distanceMeters !== "number" ||
      typeof record.weightGrams !== "number") {
    return { ok: false, error: "Khoảng cách và khối lượng phải là số" };
  }

  const distance = metersFromInteger(record.distanceMeters);
  if (!distance.ok) return { ok: false, error: distance.error };

  const weight = gramsFromInteger(record.weightGrams);
  if (!weight.ok) return { ok: false, error: weight.error };

  const pickup = parseUtcInstant(record.pickupAtUtc);
  if (!pickup.ok) return { ok: false, error: pickup.error };

  return {
    ok: true,
    value: {
      distanceMeters: distance.value,
      weightGrams: weight.value,
      pickupAt: pickup.value,
    },
  };
}
```

Hàm chỉ tiếp nhận dữ liệu không tin cậy và tạo **bản ghi mới đã kiểm tra**. Nó không truy cập dịch vụ bên ngoài và không tự đổi số mét thành số kilômét tính cước; bước làm tròn tính phí thuộc quy tắc nghiệp vụ tiếp theo.

### 6.2. Hàm tính cước chỉ dùng dữ liệu được truyền vào

```ts
type MoneyVnd = Readonly<{ currency: "VND"; amountMinor: bigint }>;

type ShippingQuote = Readonly<{
  total: MoneyVnd;
  billedKilometers: bigint;
  billedKilograms: bigint;
  pickupAt: InstantMillis;
  validUntil: InstantMillis;
}>;

function calculateShippingQuote(
  input: ShippingInput,
  quotedAt: InstantMillis,
): ParseResult<ShippingQuote> {
  // Bảo vệ cả đầu vào thời gian đã được cung cấp bởi lớp điều phối.
  if (!Number.isSafeInteger(quotedAt) ||
      !Number.isFinite(new Date(quotedAt).getTime())) {
    return { ok: false, error: "Thời điểm lập báo giá không hợp lệ" };
  }
  if (input.pickupAt <= quotedAt) {
    return { ok: false, error: "Thời điểm lấy hàng phải ở tương lai" };
  }

  // Số nguyên + BigInt giữ phép làm tròn lên chính xác cho miền số hợp lệ.
  const billedKilometers = (BigInt(input.distanceMeters) + 999n) / 1000n;
  const billedKilograms = (BigInt(input.weightGrams) + 999n) / 1000n;
  const amountMinor = 15000n + 1000n * billedKilometers
                    + 2000n * billedKilograms;

  const fifteenMinutes = 15 * 60 * 1000;
  const expiresAt = quotedAt + fifteenMinutes;
  if (!Number.isSafeInteger(expiresAt) ||
      !Number.isFinite(new Date(expiresAt).getTime())) {
    return { ok: false, error: "Thời điểm hết hạn vượt giới hạn biểu diễn" };
  }

  return {
    ok: true,
    value: {
      total: { currency: "VND", amountMinor },
      billedKilometers,
      billedKilograms,
      pickupAt: input.pickupAt,
      validUntil: Math.min(expiresAt, input.pickupAt) as InstantMillis,
    },
  };
}

function quoteToApi(value: ShippingQuote) {
  return {
    currency: value.total.currency,
    amountMinor: value.total.amountMinor.toString(),
    billedKilometers: value.billedKilometers.toString(),
    billedKilograms: value.billedKilograms.toString(),
    pickupAtUtc: new Date(value.pickupAt).toISOString(),
    validUntilUtc: new Date(value.validUntil).toISOString(),
  };
}
```

**Vì sao chọn cách này?** Hàm nhận các giá trị có nghĩa rõ ràng, không sửa đầu vào, không truy cập đồng hồ hay cơ sở dữ liệu, và trả về một bản ghi kết quả mới. Các biến cục bộ được phép sử dụng để tính toán; điều cần giảm là **trạng thái biến đổi được chia sẻ** giữa những lời gọi. `BigInt` giúp nhân và cộng tiền nguyên chính xác trong ví dụ, còn bước tuần tự hóa chuyển thành chuỗi để JSON có thể trao đổi được.

### 6.3. Dữ liệu mẫu và kết quả

Đầu vào JSON:

```json
{
  "distanceMeters": 2501,
  "weightGrams": 1201,
  "pickupAtUtc": "2026-12-14T08:00:00.000Z"
}
```

Giả sử lớp điều phối đã đọc đồng hồ một lần và truyền `quotedAt = 2026-12-13T08:15:00.000Z` cho hàm. Kết quả:

\[
\begin{aligned}
\text{Khoảng cách tính phí} &= \lceil 2501/1000 \rceil = 3\ \text{km},\\
\text{Khối lượng tính phí} &= \lceil 1201/1000 \rceil = 2\ \text{kg},\\
\text{Tổng cước} &= 15000 + 1000 \times 3 + 2000 \times 2\\
                  &= 22000\ \text{VND}.
\end{aligned}
\]

Giá trị sau `quoteToApi`:

```json
{
  "currency": "VND",
  "amountMinor": "22000",
  "billedKilometers": "3",
  "billedKilograms": "2",
  "pickupAtUtc": "2026-12-14T08:00:00.000Z",
  "validUntilUtc": "2026-12-13T08:30:00.000Z"
}
```

Đây chỉ là công thức minh họa. Trong sản phẩm thực, đơn vị tính phí, mức cước, thuế/phụ phí, giới hạn khối lượng và thời điểm áp dụng bảng giá phải là **hợp đồng hoặc dữ liệu chính sách có phiên bản rõ ràng**. Ví dụ hiện tại không bao gồm các yếu tố đó.

## 7. Giữ ngữ nghĩa khi thay đổi bố trí bộ nhớ và tối ưu hiệu năng

DOP khuyến khích tách **mô hình dữ liệu logic** khỏi **cách dữ liệu được sắp trong bộ nhớ**. Một API có thể gửi những bản ghi `Shipment`, còn thuật toán xử lý hàng triệu chuyến giao hàng có thể sử dụng các mảng số theo cột để tăng tính cục bộ bộ nhớ (*cache locality*).

| Biểu diễn | Ví dụ | Điểm mạnh | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Bản ghi theo dòng (AoS) | `[{distanceMeters, weightGrams, ...}, ...]` | Dễ diễn giải và thao tác một chuyến hàng | Truy cập toàn bộ object khi chỉ cần vài trường có thể tốn bộ nhớ và cache. |
| Mảng theo cột (SoA) | `distanceMeters[]`, `weightGrams[]` | Hữu ích khi xử lý cùng phép tính trên nhiều chuyến | Phải giữ các cột cùng chỉ số và đơn vị chính xác. |
| Mảng có kiểu | `Float64Array`, `Int32Array`, `BigInt64Array` | Bố trí liên tục, có thể giảm overhead object | Miền biểu diễn khác nhau; `Int32Array` và `BigInt64Array` có thể cắt/tràn giá trị khi ghi không kiểm tra. |
| ECS | `Position`, `Velocity`, `DeliveryStatus` theo nhóm thành phần | Chỉ duyệt những thực thể có các thành phần cần thiết | Không để thành phần mất thông tin đơn vị hoặc bỏ qua quy tắc đồng bộ và vòng đời. |
| Batch / SIMD | Áp dụng một phép biến đổi cho nhiều giá trị | Giảm overhead điều phối; có thể tận dụng vector trên nền tảng phù hợp | Cần đo đạc; thứ tự và sai số số thực có thể ảnh hưởng kết quả. |

Ví dụ, nếu phần lõi cần xử lý các trọng lượng nguyên nằm trong miền phù hợp, có thể truyền một `Int32Array` chứa số **gam**. Tuy nhiên, `Int32Array` chỉ biểu diễn số nguyên có dấu 32-bit, trong khi `Number` của JavaScript hỗ trợ số nguyên an toàn lớn hơn nhiều. Không thể thay `number` hoặc `bigint` bằng `Int32Array` chỉ vì muốn tối ưu mà không kiểm tra giới hạn của dữ liệu.

```ts
// Hai cột có cùng chỉ số: chuyến i dùng distanceMeters[i], weightGrams[i].
const distanceMeters = new Int32Array([2501, 800]);
const weightGrams = new Int32Array([1201, 650]);

// Tính theo lô bằng công thức nguyên đã kiểm tra tại ranh giới.
function totalVndForBatch(distances: Int32Array, weights: Int32Array): bigint[] {
  if (distances.length !== weights.length) {
    throw new Error("Các cột dữ liệu không cùng độ dài");
  }
  const totals: bigint[] = [];
  for (let i = 0; i < distances.length; i++) {
    if (distances[i] <= 0 || weights[i] <= 0) {
      throw new Error(`Giá trị ở dòng ${i} phải dương`);
    }
    const km = (BigInt(distances[i]) + 999n) / 1000n;
    const kg = (BigInt(weights[i]) + 999n) / 1000n;
    totals.push(15000n + 1000n * km + 2000n * kg);
  }
  return totals;
}
```

Hàm batch dùng cùng đơn vị và cùng công thức giá như hàm cho một chuyến. Nó không đảm bảo SIMD: thao tác `BigInt` và cấu trúc mảng này có hiệu năng tùy runtime. Với nhiều loại dữ liệu, tối ưu đúng có thể là giảm cấp phát, truy cập liên tiếp, xử lý theo nhóm hoặc giữ dữ liệu đã chuẩn hóa. **Độ đúng về đơn vị và tiền tệ không được đánh đổi chỉ để tăng tốc**.

Một cách bảo vệ ranh giới là để adapter chuyển `Shipment` từ API sang buffer đã xác thực, phần lõi chỉ xử lý buffer, rồi chuyển kết quả thành bản ghi có trường `currency`, `amountMinor` và đơn vị rõ ràng trước khi trả cho bên ngoài. Cách này cũng giúp tránh đưa `Date`, object ORM hoặc cấu trúc ECS cụ thể vào hợp đồng trao đổi.

## 8. Những lỗi thường gặp và cách phát hiện

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Dùng `Date` để lưu ngày sinh hoặc ngày hẹn chỉ có ngày | Chuyển múi giờ có thể làm ngày hiển thị lệch | Dùng kiểu ngày lịch, chỉ chuyển sang Instant khi có lịch và múi giờ. |
| Nhận giờ địa phương nhưng không có múi giờ | Không xác định hoặc mơ hồ Instant cần xử lý | Yêu cầu múi giờ IANA hoặc offset theo đúng nhu cầu nghiệp vụ. |
| Cộng “1 ngày” bằng `24 × 60 × 60 × 1000` trong mọi ngữ cảnh | Sai quanh chuyển đổi giờ mùa hè hoặc thời hạn theo lịch | Phân biệt Duration cố định với ngày theo lịch. |
| Trộn giây và mili giây | Dữ liệu lệch hàng nghìn lần | Đặt tên trường và kiểu có đơn vị, kiểm tra tại ranh giới. |
| Dùng số thực trực tiếp cho mọi phép tính tiền | Lỗi làm tròn và đối soát | Dùng đơn vị nhỏ nhất dạng nguyên hoặc decimal chính xác, quy định cách làm tròn. |
| Cộng tiền khác loại | Tổng vô nghĩa | Kiểm tra mã tiền; chuyển đổi với tỷ giá và thời điểm hiệu lực rõ ràng. |
| Dùng `JSON.stringify` trực tiếp với `bigint` | Lỗi tuần tự hóa | Chuyển `bigint` sang chuỗi với hợp đồng parse ngược. |
| Không phân biệt khối lượng thực và khối lượng tính phí | Báo giá sai hoặc mất thông tin đo | Giữ giá trị gốc; làm tròn chỉ tại phép tính cước. |
| Tin rằng branded type hoặc `Readonly` kiểm tra runtime | Dữ liệu ngoài và thay đổi tham chiếu lọt qua | Xác thực, định nghĩa ownership và tạo snapshot khi cần. |
| Dùng buffer số hẹp mà không kiểm tra miền | Tràn, cắt hoặc sai dấu dữ liệu | Kiểm tra min/max trước khi chuyển đổi, đo chi phí và tính đúng. |

## 9. Mẫu hợp đồng giá trị nghiệp vụ

Có thể dùng mẫu sau để chuẩn bị trước khi viết hàm xử lý:

```text
Tên giá trị và ý nghĩa nghiệp vụ:
Nguồn dữ liệu, trường bắt buộc và điều kiện hợp lệ:
Đơn vị và độ chính xác (VND, cent, m, g, ms, ngày lịch...):
Hệ quy chiếu (UTC, múi giờ, mã tiền tệ, chuẩn đo lường):
Giá trị cho phép: âm / bằng 0 / min / max / null / thiếu:
Cách biểu diễn nội bộ và cách trao đổi bên ngoài:
Hàm tạo/giải mã có kiểm tra:
Phép toán hợp lệ, quy tắc đổi đơn vị và làm tròn:
Thời điểm hoặc phiên bản quy tắc được áp dụng:
Quyền sở hữu, bất biến và khả năng chia sẻ tham chiếu:
Cách xử lý lỗi và các tình huống biên:
Tác động lên bố trí bộ nhớ, batch và kiểu số khi tối ưu:
```

**Bài tập áp dụng.** Mở rộng ví dụ giao hàng để hỗ trợ khách đặt lịch theo `localDate = "2026-12-14"`, `localTime = "09:00"` và `timeZone = "Asia/Ho_Chi_Minh"`. Hãy xác định cách tạo một Instant duy nhất, cách xử lý múi giờ có giờ không tồn tại hoặc trùng lặp, và cách lưu thông tin đặt lịch khi quy tắc múi giờ được cập nhật. Sau đó thêm một bảng giá USD theo cent: tính một báo giá riêng bằng USD, biểu diễn kết quả dưới dạng chuỗi nguyên ở ranh giới JSON, và nêu rõ vì sao không thể cộng nó trực tiếp với báo giá VND. Viết kiểm thử với các trường hợp sát ngưỡng `1000 m`, `1001 m`, `1000 g`, `1001 g`, thời điểm lấy hàng đã qua và dữ liệu sai đơn vị.

Biểu diễn dữ liệu theo **ý nghĩa, đơn vị, miền giá trị và quy tắc biến đổi** giúp chương trình tránh những lỗi khó phát hiện khi mọi thứ chỉ là `string` hoặc `number`. Khi hợp đồng đã rõ, các hàm có thể xử lý dữ liệu độc lập với I/O và ít trạng thái chia sẻ; việc thay bố trí bộ nhớ, dùng ECS, batch hay SIMD sau này vẫn phải bảo toàn cùng những bất biến nghiệp vụ đó.
