# Đồng nhất đối tượng, đồng nhất giá trị và quy tắc so sánh

> **Chương:** Biểu diễn dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Hiểu chính xác “cùng một” nghĩa là gì khi thiết kế dữ liệu, kiểm tra thay đổi, khử trùng lặp và tối ưu xử lý.

Hai bản ghi có cùng nội dung có phải là một bản ghi? Hai biến cùng trỏ đến một object có nhất thiết chứa cùng giá trị mãi mãi? Khi một đối tượng nghiệp vụ thay đổi trạng thái, hệ thống đang làm việc với **một thực thể qua nhiều phiên bản** hay với **nhiều thực thể khác nhau**? Các câu hỏi này quyết định cách viết phép so sánh, xây khóa dữ liệu, lưu cache, kiểm thử và đồng bộ trạng thái.

Trong tư duy **Data-Oriented Programming (DOP)**, dữ liệu nên có cấu trúc và hợp đồng tường minh; quy tắc biến đổi, chia sẻ và so sánh được diễn đạt rõ ràng thay vì phụ thuộc vào tham chiếu đối tượng hoặc hành vi ngầm. Bài này phân biệt ba lớp khái niệm: **đồng nhất tham chiếu trong bộ nhớ**, **đồng nhất thực thể trong nghiệp vụ** và **bằng nhau về giá trị**. Chúng liên quan nhưng trả lời các câu hỏi khác nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt object identity, domain identity, value equality và revision/snapshot equality; chọn quan hệ phù hợp với tình huống.
2. Giải thích quy tắc `===`, `Object.is`, `Map` và `Set` trong JavaScript/TypeScript, kể cả `NaN`, `+0` và `-0`.
3. Thiết kế hàm so sánh dựa trên hợp đồng nghiệp vụ, có xét định danh, phạm vi, phiên bản và giá trị.
4. Tạo khóa tổng hợp, chuẩn hóa dữ liệu trước khi so sánh; nhận biết rủi ro của `JSON.stringify`, số thực và chuỗi Unicode.
5. Hiểu quan hệ giữa equality, hashing, bất biến dữ liệu, cache, xử lý theo lô và hệ thống Entity–Component–System (ECS).
6. Kiểm thử tính phản xạ, đối xứng, bắc cầu và các tình huống biên của quy tắc so sánh.

## 2. Một tình huống gây nhầm lẫn: đơn hàng và các bản sao

Giả sử có hai bản ghi đơn hàng:

```json
{
  "tenantId": "SHOP-A",
  "orderId": "O-1042",
  "status": "paid",
  "totalMinor": "125000",
  "currency": "VND"
}
```

Một bản ghi được trả về từ API; bản còn lại được đọc từ cache. Chúng có thể là **hai object khác nhau trong bộ nhớ**, nhưng cùng mô tả **một đơn hàng** và có **cùng nội dung** tại thời điểm đọc.

Ngày hôm sau, trạng thái đơn hàng đổi thành `shipped`. Hai bản ghi lúc này có thể vẫn thuộc **cùng một đơn hàng**, nhưng nội dung không còn bằng nhau.

Trong khi đó, hai khách hàng khác nhau có thể đặt hai đơn hàng trùng mọi mặt hàng và tổng tiền; nội dung thanh toán có thể bằng nhau nhưng **không phải cùng đơn hàng**.

Từ ví dụ này, có ít nhất bốn câu hỏi:

| Câu hỏi | Quan hệ cần xét | Câu trả lời phụ thuộc vào |
| --- | --- | --- |
| Hai biến đang tham chiếu đến cùng một object trong tiến trình? | **Đồng nhất tham chiếu** (*reference identity*) | Địa chỉ/định danh object do runtime quản lý |
| Hai bản ghi đại diện cho cùng một đơn hàng nghiệp vụ? | **Đồng nhất thực thể** (*entity identity*) | Khóa định danh và phạm vi duy nhất |
| Hai bản ghi mô tả cùng một phiên bản đơn hàng? | **Đồng nhất phiên bản** (*revision identity*) | Khóa thực thể và số phiên bản được quản lý đúng |
| Hai bản ghi có cùng những giá trị quan trọng cho một mục đích? | **Bằng nhau về giá trị** (*value equality*) | Hợp đồng trường dữ liệu và quy tắc so sánh |

Không tồn tại một hàm `equals` mặc định đúng cho mọi dòng trong bảng.

## 3. Đồng nhất tham chiếu: “có phải cùng một object không?”

### 3.1. Tham chiếu trong JavaScript/TypeScript

Với các object thông thường, `===` so sánh **tham chiếu**, không so sánh từng thuộc tính:

```typescript
const a = { id: "O-1042", status: "paid" };
const alias = a;
const b = { id: "O-1042", status: "paid" };

console.log(a === alias); // true: cùng một object
console.log(a === b);     // false: hai object khác nhau
```

Mặc dù `a` và `b` có cùng trường và giá trị, chúng được tạo thành hai object độc lập. Ngược lại, `alias` là một tham chiếu khác đến chính `a`.

Điều này quan trọng khi dữ liệu có thể thay đổi:

```typescript
const source = { id: "O-1042", status: "paid" };
const otherReference = source;

source.status = "shipped";

console.log(otherReference.status); // "shipped"
console.log(source === otherReference); // true
```

Một thay đổi qua `source` lập tức được quan sát qua `otherReference` vì cả hai chỉ cùng một object.

### 3.2. Sao chép không đồng nghĩa với giữ định danh tham chiếu

```typescript
const original = {
  id: "O-1042",
  shipping: { city: "Hà Nội" },
};

const copy = { ...original };

console.log(copy === original);                // false
console.log(copy.shipping === original.shipping); // true
```

Phép trải object (`...`) tạo object cấp ngoài mới nhưng **sao chép nông**: object `shipping` lồng bên trong vẫn là tham chiếu dùng chung.

`structuredClone` có thể tạo bản sao sâu cho nhiều loại dữ liệu được hỗ trợ, nhưng không phải mọi giá trị JavaScript đều clone được, và bản sao mới vẫn mang định danh tham chiếu khác. Không nên chọn phương án clone chỉ để ép `===` cho kết quả mong muốn.

### 3.3. “Readonly” và “immutable” không hoàn toàn giống nhau

```typescript
type OrderView = Readonly<{
  id: string;
  metadata: { note: string };
}>;

const order: OrderView = {
  id: "O-1042",
  metadata: { note: "giao giờ hành chính" },
};

// order.id = "O-2048"; // TypeScript báo lỗi
order.metadata.note = "giao cuối tuần"; // vẫn có thể sửa
```

`Readonly` của TypeScript là ràng buộc kiểu **nông và tại thời điểm phát triển**, không tự đóng băng object khi chạy. `Object.freeze` cũng chỉ đóng băng các thuộc tính trực tiếp của object, trừ khi được áp dụng thêm cho các object lồng nhau.

Tư duy lấy dữ liệu làm trung tâm thường ưu tiên **hợp đồng sở hữu và cập nhật rõ ràng**, nhờ vậy việc có hai tham chiếu đến một object không trở thành nguồn mutation bất ngờ.

## 4. Bằng nhau về giá trị: “hai dữ liệu biểu diễn cùng giá trị không?”

Khác với entity, **value object** được định nghĩa bởi các thành phần giá trị có ý nghĩa. Ví dụ, hai số tiền cùng số lượng và đơn vị tiền tệ có thể được coi là bằng nhau dù được tạo từ hai object khác nhau.

```typescript
type Currency = "VND" | "USD";

type Money = Readonly<{
  amountMinor: bigint;
  currency: Currency;
}>;

function sameMoney(a: Money, b: Money): boolean {
  return (
    a.amountMinor === b.amountMinor &&
    a.currency === b.currency
  );
}

const p1: Money = { amountMinor: 125000n, currency: "VND" };
const p2: Money = { amountMinor: 125000n, currency: "VND" };
const p3: Money = { amountMinor: 125000n, currency: "USD" };

console.log(p1 === p2);           // false: khác object
console.log(sameMoney(p1, p2));   // true: cùng giá trị
console.log(sameMoney(p1, p3));   // false: khác tiền tệ
```

Ở ví dụ này, `amountMinor` được hiểu là số lượng **đơn vị tiền tệ nhỏ nhất theo hợp đồng**. Với USD đó thường là cent; với VND đơn vị thực tế trong ví dụ là đồng. Không được so sánh hoặc cộng trực tiếp hai lượng tiền khác đơn vị tiền tệ chỉ vì có cùng số nguyên.

Sử dụng `bigint` giúp biểu diễn số nguyên lớn chính xác, nhưng `JSON.stringify` **không tự tuần tự hóa `bigint`**; API hoặc kho lưu trữ cần định nghĩa rõ cách chuyển sang chuỗi, kiểm tra chuỗi đầu vào rồi chuyển về `bigint`.

### 4.1. Cần chọn đúng các trường tạo nên giá trị

Một địa chỉ gồm tên người nhận, số nhà, phường, quận, thành phố, quốc gia và mã bưu chính. Nếu nghiệp vụ yêu cầu khẳng định **hai địa chỉ giao hàng thực sự tương đương**, so sánh mỗi tên thành phố là sai.

Ngược lại, để **nhóm báo cáo theo thành phố**, chỉ tên thành phố sau khi chuẩn hóa có thể là đúng. Cả hai phép so sánh đều có thể hợp lệ, miễn mục đích và quy tắc được đặt tên rõ ràng:

```typescript
type Address = Readonly<{
  recipient: string;
  line1: string;
  cityCode: string;
  countryCode: string;
}>;

function sameDeliveryAddress(a: Address, b: Address): boolean {
  return (
    a.recipient === b.recipient &&
    a.line1 === b.line1 &&
    a.cityCode === b.cityCode &&
    a.countryCode === b.countryCode
  );
}

function sameReportingCity(a: Address, b: Address): boolean {
  return (
    a.cityCode === b.cityCode &&
    a.countryCode === b.countryCode
  );
}
```

Trong hệ thống thực tế, tên người nhận và dòng địa chỉ có thể cần quy tắc chuẩn hóa riêng; hai hàm trên giả định dữ liệu đã được kiểm tra và chuẩn hóa từ trước. Việc gộp địa chỉ theo một vài trường **không chứng minh** đó là cùng địa điểm thực tế.

### 4.2. Equality không nhất thiết là “so tất cả byte”

Nếu hai bản ghi JSON có cùng ý nghĩa nhưng các thuộc tính được lưu theo thứ tự khác nhau, chuỗi JSON có thể khác. Nếu một bản ghi có trường metadata chỉ phục vụ logging, một phép so sánh để tính tiền có thể cố ý bỏ qua trường đó.

Vì vậy, “bằng nhau về giá trị” thường có nghĩa **bằng nhau theo một hợp đồng ngữ nghĩa cụ thể**, không phải luôn có biểu diễn byte giống hệt nhau.

## 5. Đồng nhất thực thể: “có phải cùng một thứ qua thời gian không?”

**Entity** có định danh ổn định trong phạm vi nghiệp vụ, ngay cả khi các thuộc tính thay đổi.

Ví dụ:

```typescript
type OrderSnapshot = Readonly<{
  tenantId: string;
  orderId: string;
  version: number;
  status: "new" | "paid" | "shipped";
  total: Money;
}>;

function sameOrderEntity(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    a.tenantId === b.tenantId &&
    a.orderId === b.orderId
  );
}

const before: OrderSnapshot = {
  tenantId: "SHOP-A",
  orderId: "O-1042",
  version: 7,
  status: "paid",
  total: { amountMinor: 125000n, currency: "VND" },
};

const after: OrderSnapshot = {
  ...before,
  version: 8,
  status: "shipped",
};

console.log(sameOrderEntity(before, after)); // true
console.log(before.status === after.status); // false
```

Chúng là **hai snapshot của cùng một đơn hàng**, với nội dung nghiệp vụ khác nhau.

### 5.1. Tại sao cần cả phạm vi của định danh?

Trong hệ thống nhiều tổ chức (*multi-tenant*), cùng chuỗi `orderId = "O-1042"` có thể xuất hiện ở hai cửa hàng khác nhau. So sánh mỗi `orderId` sẽ gộp nhầm đơn.

Một định danh nghiệp vụ chỉ có ý nghĩa khi đi kèm **phạm vi đảm bảo duy nhất**. Tùy hệ thống, đó có thể là:

- `(tenantId, orderId)`;
- `(accountId, transactionId)`;
- định danh toàn cục được đảm bảo duy nhất qua tất cả tenant;
- một bộ khóa tự nhiên mà hợp đồng nghiệp vụ bảo đảm không thay đổi.

Không nên suy ra rằng một chuỗi giống UUID tự động đúng phạm vi và tính duy nhất. Nguồn sinh, thời gian sống, khả năng tái sử dụng và chính sách nhập dữ liệu đều ảnh hưởng đến hợp đồng nhận dạng.

### 5.2. Phiên bản không phải định danh thực thể

Hai snapshot có thể có cùng `tenantId` và `orderId` nhưng `version` khác nhau: vẫn cùng một entity. Nếu cần xác định chúng là **cùng revision**, có thể viết:

```typescript
function sameOrderRevision(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    sameOrderEntity(a, b) &&
    a.version === b.version
  );
}

console.log(sameOrderRevision(before, after)); // false
```

Hàm này có ý nghĩa nếu hệ thống duy trì được các bất biến:

1. `version` có phạm vi theo đúng một entity.
2. Mỗi thay đổi trạng thái có ý nghĩa đều làm tăng hoặc cập nhật version theo quy tắc nhất quán.
3. Một version đã ghi đại diện cho snapshot bất biến; không âm thầm sửa dữ liệu mà giữ nguyên version.

Nếu không có các bảo đảm trên, hai bản ghi cùng version **chưa chứng minh** chúng có cùng nội dung. Version có thể dùng để **phát hiện xung đột cập nhật**, nhưng bản thân nó không là dữ liệu nội dung.

### 5.3. Bằng nhau về nội dung khác bằng nhau về định danh

```typescript
function sameOrderDisplayedValues(
  a: OrderSnapshot,
  b: OrderSnapshot
): boolean {
  return (
    a.status === b.status &&
    sameMoney(a.total, b.total)
  );
}

const independentOrder: OrderSnapshot = {
  ...before,
  orderId: "O-2048",
};

console.log(
  sameOrderDisplayedValues(before, independentOrder)
); // true
console.log(sameOrderEntity(before, independentOrder)); // false
```

Tên hàm `sameOrderDisplayedValues` nhấn mạnh rằng ta chỉ so các trường dùng để **hiển thị**. Không nên dùng hàm này để phân biệt đơn hàng trong database hoặc để cấp quyền thực hiện hành động trên một đơn cụ thể.

## 6. “Equals” cần thỏa tính chất gì?

Trong toán học và thiết kế phần mềm, quan hệ **bằng nhau thực sự** thường được kỳ vọng là một **quan hệ tương đương** (*equivalence relation*) trên miền dữ liệu hợp lệ:

1. **Phản xạ:** với mọi `a` hợp lệ, `equals(a, a) = true`.
2. **Đối xứng:** `equals(a, b) = equals(b, a)`.
3. **Bắc cầu:** nếu `equals(a, b)` và `equals(b, c)` thì `equals(a, c)`.

Các tính chất này rất quan trọng khi dùng phép so sánh để tạo tập hợp, nhóm dữ liệu hoặc khóa hash. Nếu không bắc cầu, việc phân nhóm có thể phụ thuộc thứ tự dữ liệu được duyệt.

### 6.1. Xem xét các phép bằng nhau của số trong JavaScript

```javascript
console.log(NaN === NaN);            // false
console.log(Object.is(NaN, NaN));    // true

console.log(+0 === -0);              // true
console.log(Object.is(+0, -0));      // false

console.log(1 === "1");              // false
console.log(Object.is(1, 1));        // true
```

`===` không thỏa phản xạ đối với giá trị số `NaN`. `Object.is` phân biệt `+0` và `-0`, trong khi `===` coi chúng bằng nhau. Điều đó không có nghĩa `Object.is` luôn phù hợp hơn; lựa chọn phụ thuộc vào **ý nghĩa của sự khác biệt** trong bài toán.

| Cơ chế | `NaN` với `NaN` | `+0` với `-0` | Hai object cùng cấu trúc |
| --- | --- | --- | --- |
| `===` | Khác nhau | Bằng nhau | Khác nếu khác tham chiếu |
| `Object.is` | Bằng nhau | Khác nhau | Khác nếu khác tham chiếu |
| `Map` / `Set` với *SameValueZero* | Bằng nhau | Bằng nhau | Khác nếu khác tham chiếu |
| Hàm so sánh giá trị tự định nghĩa | Theo hợp đồng | Theo hợp đồng | Có thể bằng nhau theo trường |

JavaScript `Map` và `Set` dùng quan hệ **SameValueZero** cho khóa/phần tử: tương tự `===` về hầu hết trường hợp, nhưng coi `NaN` bằng chính nó. Chúng **không tự so sánh sâu** object.

### 6.2. So sánh gần đúng không phải quan hệ tương đương

Đối với dữ liệu đo lường hoặc tính toán số thực, ta có thể chấp nhận sai số:

```typescript
function approximatelyEqual(
  a: number,
  b: number,
  epsilon: number
): boolean {
  return (
    Number.isFinite(a) &&
    Number.isFinite(b) &&
    epsilon >= 0 &&
    Number.isFinite(epsilon) &&
    Math.abs(a - b) <= epsilon
  );
}

const eps = 1;
console.log(approximatelyEqual(0, 0.9, eps));   // true
console.log(approximatelyEqual(0.9, 1.8, eps)); // true
console.log(approximatelyEqual(0, 1.8, eps));   // false
```

Quan hệ “chênh lệch không quá epsilon” **không bắc cầu**. Vì vậy không nên dùng nó làm quan hệ equality cho khóa `Map`, khử trùng lặp theo nhóm tương đương hoặc nhận diện entity.

Trong thực tế, kiểm tra số thực còn có thể phối hợp **sai số tuyệt đối và sai số tương đối**, tùy đơn vị đo, thang giá trị và thuật toán. Đối với tiền, điểm tính phí hay số lượng nguyên, nên chọn biểu diễn chính xác thích hợp thay vì dùng `epsilon` để che lỗi làm tròn.

## 7. Chuẩn hóa dữ liệu trước khi so sánh

Hai biểu diễn khác nhau có thể mang cùng ý nghĩa nghiệp vụ. Nhưng điều đó chỉ đúng nếu hệ thống có **quy tắc chuẩn hóa (normalization)** được xác định trước.

### 7.1. Khoảng trắng, chữ hoa/chữ thường và Unicode

```typescript
const rawA = "  Café ";
const rawB = "Cafe\u0301";

console.log(rawA === rawB); // false

function normalizeLabel(value: string): string {
  return value.trim().normalize("NFC");
}

console.log(
  normalizeLabel(rawA) === normalizeLabel(rawB)
); // true
```

`"é"` có thể xuất hiện dưới dạng một ký tự mã hóa sẵn hoặc một ký tự `e` kèm dấu kết hợp. Chuẩn hóa Unicode `NFC` giúp thống nhất các chuỗi tương đương về mặt Unicode chuẩn hóa.

Tuy nhiên, **không được chuẩn hóa tùy tiện**:

- Email có các quy tắc so khớp phức tạp và phụ thuộc nhà cung cấp; không được tự ý xóa dấu chấm hoặc bỏ phần sau dấu cộng để suy ra hai tài khoản là một.
- Mã sản phẩm có thể phân biệt chữ hoa/thường, chẳng hạn `sku-1` và `SKU-1` là hai mã riêng.
- Tên người không nhất thiết là khóa định danh; hai người cùng tên không phải cùng thực thể.
- Cắt khoảng trắng, bỏ dấu tiếng Việt hoặc chuyển mọi chuỗi thành chữ thường có thể phá nghĩa dữ liệu.

Nếu hợp đồng quy định mã quốc gia dùng ISO dạng chữ hoa, có thể chuẩn hóa khi **tiếp nhận**:

```typescript
function normalizeCountryCode(raw: string): string {
  return raw.trim().toUpperCase();
}
```

Đây mới chỉ là chuẩn hóa hình thức; bước tiếp theo vẫn phải **kiểm tra giá trị có thuộc tập mã được hỗ trợ**. Với dữ liệu đã chuẩn hóa, các phép so sánh phía sau đơn giản và ổn định hơn.

### 7.2. Biểu diễn ngày giờ

Hai chuỗi thời gian có thể khác nhau nhưng biểu diễn cùng một thời điểm:

```typescript
const a = "2026-01-01T09:00:00+07:00";
const b = "2026-01-01T02:00:00Z";

console.log(a === b); // false
console.log(Date.parse(a) === Date.parse(b)); // true
```

`Date.parse` có thể trả `NaN` nếu đầu vào không hợp lệ. Khi xử lý dữ liệu từ bên ngoài, cần kiểm tra định dạng được hỗ trợ và kiểm tra kết quả là một thời điểm hữu hạn trước khi so sánh. Đối với **ngày theo lịch** như ngày sinh hoặc ngày tính công, không phải lúc nào cũng đúng khi đổi sang một instant UTC; hợp đồng phải nêu rõ đó là ngày lịch, thời điểm hay ngày giờ địa phương.

### 7.3. Chuẩn hóa phải có hợp đồng nhất quán

Nên phân biệt rõ:

- **Raw value:** chuỗi hoặc object được nhập/đọc từ bên ngoài.
- **Validated value:** dữ liệu đã được kiểm tra cấu trúc, kiểu và giới hạn.
- **Canonical value:** dữ liệu đã chuyển về biểu diễn được hợp đồng chấp nhận là chuẩn.

Ví dụ, nếu ID được định nghĩa là chuỗi chữ hoa theo bảng ký tự ASCII, tất cả thành phần dùng ID cần thống nhất cách parse/normalize và **cùng phạm vi duy nhất**. Không nên để nơi ghi dùng so sánh phân biệt chữ hoa còn nơi đọc dùng so sánh không phân biệt chữ hoa.

## 8. Không dùng `JSON.stringify` như một phép “deep equal” mặc định

Một cách làm phổ biến là chuyển hai object thành chuỗi JSON rồi so sánh chuỗi:

```javascript
const a = { x: 1, y: 2 };
const b = { y: 2, x: 1 };

console.log(JSON.stringify(a)); // {"x":1,"y":2}
console.log(JSON.stringify(b)); // {"y":2,"x":1}
console.log(JSON.stringify(a) === JSON.stringify(b)); // false
```

Trong ví dụ này, hai object có cùng các cặp khóa–giá trị nhưng thứ tự chèn thuộc tính khác nhau, nên chuỗi khác nhau. Ngoài ra:

- `undefined` và các thuộc tính có giá trị là hàm có thể bị bỏ qua khi tuần tự hóa object.
- `NaN` và `Infinity` trong dữ liệu JSON có thể được chuyển thành `null`.
- `Date` được biểu diễn thành chuỗi theo quy tắc tuần tự hóa, không giữ nguyên kiểu `Date`.
- `Map` và `Set` không được biểu diễn đầy đủ như object JSON thông thường.
- `bigint` gây lỗi khi tuần tự hóa nếu không có chiến lược chuyển đổi.
- Tham chiếu vòng (*circular reference*) gây lỗi với `JSON.stringify` mặc định.

Điều này không có nghĩa JSON vô ích: nếu có **định dạng chuẩn hóa được định nghĩa chặt chẽ** (canonical JSON hoặc định dạng nhị phân có quy tắc), nó có thể phục vụ chữ ký, định danh nội dung hay trao đổi dữ liệu. Nhưng gọi `JSON.stringify` trực tiếp lên object bất kỳ **không tạo ra một hợp đồng equality đầy đủ**.

### 8.1. So sánh sâu nên biết kiểu dữ liệu và mục đích

Một bộ so sánh cấu trúc tổng quát phải quyết định cách đối xử với array, object, `Date`, `Map`, `Set`, giá trị đặc biệt, prototype, vòng tham chiếu và kiểu dữ liệu do ứng dụng tự tạo. Ví dụ:

- Trong một danh sách **có thứ tự**, `[A, B]` khác `[B, A]`.
- Trong một tập hợp **không có thứ tự**, hai danh sách đó có thể biểu diễn cùng nhóm.
- Với số tiền, thiếu đơn vị tiền tệ là lỗi hợp đồng chứ không phải lý do để coi hai con số bằng nhau.

Hàm so sánh riêng cho kiểu dữ liệu nghiệp vụ như `sameMoney` thường dễ kiểm tra hơn một tiện ích “deepEqual mọi thứ” được dùng mà không định nghĩa phạm vi.

## 9. Dùng định danh làm khóa cho Map, Set và dữ liệu lưu trữ

### 9.1. Map với object dùng tham chiếu

```typescript
const first = { orderId: "O-1042" };
const second = { orderId: "O-1042" };

const cache = new Map<object, string>();
cache.set(first, "đã tải");

console.log(cache.get(first));  // "đã tải"
console.log(cache.get(second)); // undefined
```

Dùng object làm khóa `Map` là hợp lệ khi **tham chiếu object chính là định danh cần theo dõi**, ví dụ metadata gắn với một instance trong runtime. Nếu muốn cache **theo đơn hàng nghiệp vụ**, phải tạo khóa dựa trên định danh nghiệp vụ.

### 9.2. Khóa tổng hợp phải không mơ hồ

Nếu định danh gồm `tenantId` và `orderId`, nối chuỗi bằng một ký tự phân cách tùy ý có thể tạo va chạm:

```text
tenantId = "A|B", orderId = "C" → "A|B|C"
tenantId = "A",   orderId = "B|C" → "A|B|C"
```

Có thể mã hóa các thành phần **theo một định dạng có ranh giới rõ ràng**. Với hai trường đã được xác thực là chuỗi, một ví dụ đơn giản:

```typescript
type OrderKeyFields = Readonly<{
  tenantId: string;
  orderId: string;
}>;

function orderKey(order: OrderKeyFields): string {
  return JSON.stringify([order.tenantId, order.orderId]);
}

const key1 = orderKey({ tenantId: "A|B", orderId: "C" });
const key2 = orderKey({ tenantId: "A", orderId: "B|C" });

console.log(key1 === key2); // false
```

Ở đây, `JSON.stringify` chỉ mã hóa một **mảng có số phần tử cố định và kiểu chuỗi đã kiểm tra**, không được dùng để so sánh cấu trúc tùy ý. Với hệ thống phân tán, hợp đồng khóa còn cần quy định phiên bản mã hóa, Unicode normalization, phạm vi tenant và chuẩn escape nếu có nhiều ngôn ngữ triển khai.

### 9.3. Cache theo ID và cache theo version

Hai kiểu cache này có ngữ nghĩa khác nhau:

```text
cache theo entity:
  key = (tenantId, orderId)
  value = snapshot mới nhất đã biết

cache theo snapshot:
  key = (tenantId, orderId, version)
  value = snapshot tại version cụ thể
```

Cache theo entity cần chiến lược làm mới hoặc vô hiệu hóa vì dữ liệu thay đổi theo thời gian. Cache theo version có thể giữ dữ liệu bất biến theo phiên bản, **nếu** version không bị dùng lại và snapshot tại version đó không bị sửa ngầm.

Tham chiếu object còn có thể được dùng để tối ưu trong cùng tiến trình, nhưng **không thay thế được ID ổn định** khi trao đổi dữ liệu qua API, message queue hoặc database.

## 10. Equality và hashing phải nhất quán

Trong một số ngôn ngữ và cấu trúc dữ liệu, object có thể cung cấp `equals` và `hashCode`. Một bất biến quan trọng là:

> Nếu hai giá trị được định nghĩa là bằng nhau, chúng **phải tạo cùng hash** theo cùng hợp đồng.

Chiều ngược lại không bắt buộc: **hai giá trị khác nhau có thể trùng hash** vì va chạm (*hash collision*).

Giả sử khóa nghiệp vụ là `(tenantId, orderId)`. Nếu phép equality so cả hai trường nhưng hàm hash chỉ dùng trạng thái đơn hàng, những entity khác nhau có thể trùng hash rất nhiều. Điều này không tự phá tính đúng đắn của cấu trúc hash có kiểm tra equality, nhưng thường làm giảm hiệu năng.

Nguy hiểm hơn là khi hash phụ thuộc vào thuộc tính **có thể đổi sau khi đưa vào tập hợp**. Trong các cấu trúc mà hash được tính khi chèn, đổi trường làm cơ sở hash có thể khiến việc tìm lại không đúng như mong đợi. Vì vậy **khóa theo giá trị nên bất biến trong suốt thời gian lưu**.

JavaScript `Map` dùng cơ chế nội bộ và so khóa object theo tham chiếu; bạn không cung cấp `hashCode` tùy ý như trong Java. Điều này giúp tránh một số sai lệch do user-defined hash, nhưng **không biến Map thành cấu trúc so sánh sâu**.

### 10.1. Băm nội dung khác nhận dạng thực thể

**Content address** là cách nhận diện một nội dung bằng hàm băm của biểu diễn chuẩn hóa. Hai nội dung giống nhau trong cùng định dạng chuẩn sẽ cho cùng hash; thay một byte có thể cho hash khác. Cách này hữu ích cho lưu trữ dữ liệu bất biến, kiểm tra nội dung và loại bỏ bản sao.

Tuy nhiên:

- Hash không thay thế định danh nghiệp vụ qua các lần cập nhật nội dung.
- Phải xác định chính xác **biểu diễn canonical** trước khi băm.
- Va chạm về nguyên tắc vẫn có thể xảy ra; yêu cầu bảo mật cần chọn thuật toán băm mật mã và mô hình tin cậy phù hợp.
- Nếu băm bao gồm trường không quan trọng như thời điểm ghi log, cùng nội dung nghiệp vụ có thể có hash khác.

Không nên tự chọn hash nội dung làm ID đơn hàng nếu nghiệp vụ cần theo dõi một entity có trạng thái thay đổi qua thời gian.

## 11. Quy tắc so sánh để sắp xếp khác quy tắc bằng nhau

**Equality** trả lời “hai giá trị có được coi là tương đương?”. **Ordering** trả lời “giá trị nào đứng trước?”. Chúng liên quan nhưng không giống nhau.

### 11.1. So sánh số: tránh bẫy sắp xếp mặc định

```typescript
const numbers = [20, 3, 100];

console.log([...numbers].sort()); // [100, 20, 3]
console.log([...numbers].sort((a, b) => a - b)); // [3, 20, 100]
```

Không truyền comparator, `Array.prototype.sort` mặc định so các phần tử theo dạng chuỗi. Trong ví dụ, `[...numbers]` tạo mảng mới để thao tác sort không sửa mảng ban đầu.

### 11.2. Sắp xếp tiền phải có đơn vị chung

```typescript
function compareSameCurrencyMoney(
  a: Money,
  b: Money
): number {
  if (a.currency !== b.currency) {
    throw new Error("Không thể so số tiền khác đơn vị");
  }

  if (a.amountMinor < b.amountMinor) return -1;
  if (a.amountMinor > b.amountMinor) return 1;
  return 0;
}
```

Với `bigint`, cách so bằng `<` và `>` tránh phải trừ rồi đổi sang `number`. Nếu cần xếp thứ tự giữa nhiều tiền tệ, phải định nghĩa chính sách quy đổi, tỷ giá, thời điểm chốt tỷ giá và quy tắc làm tròn; không thể mặc định so hai `amountMinor`.

### 11.3. Sắp xếp bản ghi cần quy tắc phá hòa

Ví dụ khi xếp các đơn theo `version` tăng dần rồi theo ID:

```typescript
function compareOrders(
  a: OrderSnapshot,
  b: OrderSnapshot
): number {
  if (a.version !== b.version) {
    return a.version < b.version ? -1 : 1;
  }

  const keyA = orderKey(a);
  const keyB = orderKey(b);

  if (keyA < keyB) return -1;
  if (keyA > keyB) return 1;
  return 0;
}
```

Comparator này định nghĩa một thứ tự cố định theo **số version và chuỗi khóa đã mã hóa**, thích hợp cho một nhu cầu kỹ thuật cụ thể. Nó **không** ngụ ý version của hai entity khác nhau có ý nghĩa thời gian chung.

Đối với tên người hoặc từ ngữ tự nhiên, có thể dùng `Intl.Collator` theo locale và mục đích, nhưng quy tắc đối chiếu chữ có thể phụ thuộc cấu hình/ngôn ngữ. Nếu sắp xếp cần tái lập tuyệt đối giữa các hệ thống, cần thống nhất phiên bản và hợp đồng collation hoặc dùng khóa canonical cụ thể.

### 11.4. Đặc tính cần giữ của comparator

Với dữ liệu hợp lệ, một comparator dùng trong sort nên nhất quán: không đổi kết quả khi đầu vào không đổi, trả `0` đối với giá trị ngang thứ tự, đổi dấu khi đảo tham số và giữ quan hệ bắc cầu. Một comparator ngẫu nhiên hoặc phụ thuộc đồng hồ có thể cho kết quả không đáng tin cậy.

Một số quy tắc sắp xếp cho phép hai giá trị khác nhau cùng trả `0`. Khi đó, `0` nghĩa là **ngang hạng theo tiêu chí đang chọn**, không nhất thiết là cùng entity hay cùng nội dung.

## 12. Một ví dụ thực tế: khử trùng lặp sự kiện

Hệ thống đơn hàng nhận event từ queue. Hệ thống giao nhận thông điệp ít nhất một lần (*at-least-once*) có thể gửi lại cùng event. Làm sao phân biệt:

1. Sự kiện mới cần xử lý.
2. Sự kiện cũ được gửi lại hợp lệ.
3. Hai sự kiện có cùng ID nhưng payload mâu thuẫn?

Trước hết, chọn hợp đồng **định danh sự kiện**: `(tenantId, eventId)`. Sau đó xác định **bằng nhau về nội dung nghiệp vụ**.

```typescript
type PaymentEvent = Readonly<{
  tenantId: string;
  eventId: string;
  orderId: string;
  amount: Money;
}>;

function samePaymentEventContent(
  a: PaymentEvent,
  b: PaymentEvent
): boolean {
  return (
    a.orderId === b.orderId &&
    sameMoney(a.amount, b.amount)
  );
}

type DedupDecision = "new" | "duplicate" | "id_conflict";

function decideDedup(
  existing: PaymentEvent | null,
  incoming: PaymentEvent
): DedupDecision {
  if (existing === null) return "new";

  if (
    existing.tenantId !== incoming.tenantId ||
    existing.eventId !== incoming.eventId
  ) {
    throw new Error("Truy vấn sự kiện cũ sai khóa");
  }

  return samePaymentEventContent(existing, incoming)
    ? "duplicate"
    : "id_conflict";
}
```

Giả định `existing` được đọc bằng đúng khóa của `incoming`. Hàm `decideDedup` là một phép quyết định **không I/O**; nó không ghi database hay xác nhận message.

Lớp điều phối thực hiện:

```mermaid
flowchart TD
    A["Nhận PaymentEvent"] --> B["Kiểm tra schema và chuẩn hóa"]
    B --> C["Tìm event đã xử lý theo tenantId + eventId"]
    C --> D["decideDedup(existing, incoming)"]
    D --> E{"Kết quả?"}
    E -->|new| F["Ghi nhận event và thay đổi nghiệp vụ trong transaction"]
    E -->|duplicate| G["Trả kết quả đã xử lý / ACK theo hợp đồng"]
    E -->|id_conflict| H["Báo xung đột dữ liệu, không xử lý lại"]
    F --> I["COMMIT rồi ACK"]
```

**Lưu ý quan trọng:** Hai worker có thể đồng thời đọc “chưa thấy sự kiện” và đều nhận kết quả `new`. Do đó việc chống trùng **phải được bảo đảm bằng ràng buộc duy nhất và transaction nguyên tử ở nơi lưu**, không thể chỉ dựa vào kiểm tra bộ nhớ. Nếu lệnh xử lý còn gây hiệu ứng ngoài như gọi cổng thanh toán, cần cơ chế idempotency và bảo đảm giao nhận riêng cho hiệu ứng đó.

Nếu event schema có thêm các trường nghiệp vụ ảnh hưởng kết quả, `samePaymentEventContent` phải được cập nhật theo hợp đồng mới. Không được lặng lẽ bỏ qua một trường có ý nghĩa chỉ vì mã ví dụ đang so hai trường.

### 12.1. Thử lại cùng ID khác payload không phải bản sao hợp lệ

Ví dụ:

```typescript
const existing: PaymentEvent = {
  tenantId: "SHOP-A",
  eventId: "EV-88",
  orderId: "O-1042",
  amount: { amountMinor: 50000n, currency: "VND" },
};

const duplicate: PaymentEvent = {
  ...existing,
  amount: { amountMinor: 50000n, currency: "VND" },
};

const conflict: PaymentEvent = {
  ...existing,
  amount: { amountMinor: 70000n, currency: "VND" },
};

console.log(decideDedup(existing, duplicate)); // "duplicate"
console.log(decideDedup(existing, conflict));  // "id_conflict"
```

Ở đây **đồng nhất ID** là điều kiện xác định đang nói về cùng event; **đồng nhất payload** là điều kiện xác định lần gửi lại có tương thích với event đã ghi không.

## 13. Vai trò của bất biến dữ liệu, cache và hiệu năng

### 13.1. Equality theo tham chiếu giúp tối ưu khi có hợp đồng cập nhật

Trong UI và thư viện memoization, việc so tham chiếu có thể là một phép kiểm tra nhanh:

```typescript
const previous = {
  id: "O-1042",
  status: "paid",
};

const unchanged = previous;
const updated = { ...previous, status: "shipped" };

console.log(unchanged === previous); // true
console.log(updated === previous);   // false
```

Nếu kiến trúc tuân thủ quy tắc **“không đổi dữ liệu thì giữ tham chiếu; có thay đổi thì tạo object mới tại đường dẫn thay đổi”**, một số kiểm tra theo tham chiếu có thể giúp tránh so sâu hoặc tính toán lại.

Nhưng cần lưu ý:

- **Hai object khác tham chiếu có thể vẫn cùng giá trị.** Điều đó có thể gây tính toán lại không cần thiết.
- **Cùng một tham chiếu vẫn có thể bị mutation.** Nếu ai đó sửa object tại chỗ, kiểm tra theo tham chiếu không phát hiện sự thay đổi.
- **Structural sharing** cho phép bản ghi mới tái sử dụng phần con không thay đổi, giảm chi phí tạo bản sao sâu nhưng đòi hỏi quy tắc quản lý mutation nhất quán.

Vì vậy equality theo tham chiếu là **tối ưu theo hợp đồng cập nhật**, không phải phép so giá trị mặc định.

### 13.2. Giá của mỗi loại so sánh

| Cách so | Chi phí điển hình | Lợi ích | Rủi ro khi dùng sai |
| --- | --- | --- | --- |
| So tham chiếu object | Thường hằng số | Nhanh, phù hợp memoization theo identity | Không phát hiện cùng giá trị ở object khác |
| So khóa định danh cố định | Phụ thuộc kích thước khóa; thường nhỏ | Rõ domain identity, dùng được xuyên hệ thống | Khóa thiếu scope gây gộp nhầm |
| So giá trị theo một số trường | Theo số trường và chi phí mỗi trường | Đúng mục đích nghiệp vụ | Bỏ sót trường quan trọng hoặc so dư |
| So sâu toàn bộ cấu trúc | Có thể tăng theo kích thước dữ liệu | Phù hợp so snapshot phức tạp khi có hợp đồng | Chậm, xử lý cycle và kiểu đặc biệt khó |
| So hash nội dung | Hash đã có: nhanh ở bước lọc; tính hash tốn thời gian theo dữ liệu | Hữu ích cho lưu trữ và so nội dung bất biến | Collision, chuẩn hóa không nhất quán |

Ký hiệu “thường hằng số” không có nghĩa hệ thống luôn nhanh trong mọi bối cảnh: so chuỗi ID có thể tốn thời gian theo chiều dài chuỗi, còn so sâu có thể kết thúc sớm nếu gặp khác biệt ở trường đầu tiên. Cần đo khi dữ liệu lớn.

### 13.3. Khi làm việc với dữ liệu theo cột, batch và SIMD

Trong **data-oriented design**, dữ liệu có thể được bố trí dưới dạng **Structure of Arrays (SoA)** để xử lý một số trường liên tiếp bằng vòng lặp/batch/SIMD. Khi đó **chỉ số mảng** không nhất thiết là định danh nghiệp vụ:

```text
entityIds: [E-10, E-20, E-30]
positionX: [10.0, 5.0,  7.0]
velocityX: [1.0,  0.5, -1.0]
```

Sau khi loại bỏ `E-20` và nén mảng, entity `E-30` có thể chuyển từ chỉ số `2` sang `1`. Nếu dùng index làm ID ổn định, hệ thống có thể cập nhật nhầm thực thể.

Trong ECS, **entity handle** có thể gồm index và generation để phát hiện slot đã bị tái sử dụng. Đây là định danh của entity trong cấu trúc runtime theo hợp đồng ECS cụ thể; nó không nhất thiết là khóa nghiệp vụ bền vững dùng qua tiến trình hoặc giữa các lần khởi động.

Điểm quan trọng là **mỗi tầng có thể cần một định danh khác nhau**:

- **Business ID:** ổn định theo nghiệp vụ, dùng cho database/API/sự kiện.
- **Runtime handle:** tra cứu nhanh trong bộ nhớ, có vòng đời riêng.
- **Revision:** phân biệt phiên bản của cùng entity.
- **Value equality:** xác định hai bộ giá trị có ý nghĩa giống nhau.

Sử dụng đúng định danh giúp tận dụng tối ưu bộ nhớ mà không đánh đổi tính đúng đắn của dữ liệu.

## 14. Chọn quan hệ so sánh bằng một chuỗi câu hỏi

```mermaid
flowchart TD
    A["Muốn biết 'hai dữ liệu có bằng nhau không?'"] --> B{"Bạn đang hỏi về điều gì?"}
    B -->|"Cùng object trong tiến trình?"| C["So tham chiếu"]
    B -->|"Cùng thực thể nghiệp vụ?"| D["So ID + scope"]
    B -->|"Cùng phiên bản thực thể?"| E["So ID + scope + revision"]
    B -->|"Cùng giá trị cho một tác vụ?"| F["So các trường theo hợp đồng"]
    B -->|"Gần nhau theo sai số số học?"| G["Dùng phép gần đúng, không coi là equality tương đương"]
    B -->|"Thứ tự hiển thị/tính toán?"| H["Dùng comparator có quy tắc rõ ràng"]
    D --> I["Kiểm tra định danh hợp lệ và không bị tái sử dụng sai"]
    F --> J["Kiểm tra chuẩn hóa, đơn vị, giá trị thiếu và phiên bản schema"]
```

Có thể áp dụng bảng quyết định nhanh:

| Nhu cầu thực tế | Quy tắc nên dùng | Ví dụ |
| --- | --- | --- |
| Theo dõi một object sống trong bộ nhớ | Reference identity | Metadata cho một instance |
| Truy cập một đơn hàng ở nhiều dịch vụ | Scoped entity identity | `tenantId + orderId` |
| Phát hiện cập nhật xung đột | Scoped ID + revision | `WHERE id = ? AND version = ?` |
| So tiền thanh toán | Value equality có đơn vị | `amountMinor + currency` |
| Phát hiện event được gửi lại | Scoped event ID + kiểm tra payload | `tenantId + eventId` |
| Nhóm thống kê theo địa phương | Equality của khóa nhóm | `countryCode + cityCode` |
| So hai kết quả tính toán số thực | Sai số trong phạm vi được định nghĩa | `approximatelyEqual` |
| Sắp xếp danh sách | Comparator được định nghĩa tường minh | Số tăng dần, khóa phụ phá hòa |

## 15. Kiểm thử hợp đồng so sánh

### 15.1. Test theo tình huống nghiệp vụ

```typescript
import { strict as assert } from "node:assert";

const orderA: OrderSnapshot = {
  tenantId: "SHOP-A",
  orderId: "O-1",
  version: 1,
  status: "paid",
  total: { amountMinor: 100000n, currency: "VND" },
};

const equivalentSnapshot: OrderSnapshot = {
  ...orderA,
  total: { amountMinor: 100000n, currency: "VND" },
};

const laterRevision: OrderSnapshot = {
  ...orderA,
  version: 2,
  status: "shipped",
};

const otherTenant: OrderSnapshot = {
  ...orderA,
  tenantId: "SHOP-B",
};

assert.equal(orderA === equivalentSnapshot, false);
assert.equal(sameOrderEntity(orderA, equivalentSnapshot), true);
assert.equal(sameOrderRevision(orderA, equivalentSnapshot), true);
assert.equal(sameOrderEntity(orderA, laterRevision), true);
assert.equal(sameOrderRevision(orderA, laterRevision), false);
assert.equal(sameOrderEntity(orderA, otherTenant), false);
assert.equal(sameOrderDisplayedValues(orderA, otherTenant), true);
```

Dòng cuối cố ý chỉ ra một trường hợp dễ mắc lỗi: **hai entity khác tenant có thể có cùng những giá trị để hiển thị**.

### 15.2. Test các tính chất toán học

Với một hàm `equals` được định nghĩa cho kiểu dữ liệu hợp lệ, nên bổ sung kiểm tra:

```typescript
const samples: Money[] = [
  { amountMinor: 0n, currency: "VND" },
  { amountMinor: 10n, currency: "VND" },
  { amountMinor: 10n, currency: "VND" },
  { amountMinor: 10n, currency: "USD" },
];

for (const a of samples) {
  assert.equal(sameMoney(a, a), true); // phản xạ

  for (const b of samples) {
    assert.equal(sameMoney(a, b), sameMoney(b, a)); // đối xứng

    for (const c of samples) {
      if (sameMoney(a, b) && sameMoney(b, c)) {
        assert.equal(sameMoney(a, c), true); // bắc cầu
      }
    }
  }
}
```

Bộ kiểm tra nhỏ trên chỉ minh họa ý tưởng. Với kiểu dữ liệu phong phú, kiểm thử theo thuộc tính (*property-based testing*) có thể sinh nhiều đầu vào hợp lệ và phát hiện trường hợp biên. Ngoài ra nên có kiểm thử định danh trùng trong hai tenant, ID không hợp lệ, Unicode khác biểu diễn, thời gian tương đương khác múi giờ, `NaN`/`-0` và payload event mâu thuẫn.

### 15.3. Đặt tên hàm biểu đạt ý nghĩa

Thay vì gọi mọi hàm là `equals`, tên như sau giúp người đọc không suy đoán:

- `sameOrderEntity`: cùng thực thể qua các phiên bản.
- `sameOrderRevision`: cùng entity và revision.
- `sameMoney`: cùng số lượng tiền và cùng đơn vị.
- `sameReportingCity`: cùng khóa nhóm báo cáo.
- `samePaymentEventContent`: payload tương đương theo hợp đồng event.

Khi schema thay đổi, tên và tài liệu hợp đồng giúp biết hàm nào cần cập nhật.

## 16. Các ngộ nhận phổ biến

**“Hai object có cùng dữ liệu thì `===` sẽ trả `true`.”** Sai với các object được tạo riêng trong JavaScript. `===` kiểm tra tham chiếu của object.

**“Nếu tạo bản sao sâu, hai object sẽ bằng nhau theo `===`.”** Không. Bản sao mới có tham chiếu mới, dù nội dung có thể bằng nhau.

**“Cùng ID chắc chắn là cùng entity.”** Chỉ khi ID có phạm vi, tính duy nhất và vòng đời được xác định. ID cục bộ của hai tenant khác nhau có thể trùng chuỗi.

**“Cùng entity nghĩa là nội dung phải giống hệt.”** Không. Một entity có nhiều revision và trạng thái qua thời gian.

**“Chỉ cần `JSON.stringify` hai object rồi so chuỗi.”** Không an toàn cho object tùy ý; có vấn đề thứ tự thuộc tính, kiểu dữ liệu đặc biệt, dữ liệu bị bỏ qua và vòng tham chiếu.

**“Hash giống nhau chứng minh nội dung giống nhau.”** Không. Hash có khả năng va chạm; cần chính sách kiểm tra phù hợp với mục đích sử dụng.

**“Dùng sai số epsilon cho số thực sẽ có một phép equals hoàn chỉnh.”** Không. So gần đúng thường không bắc cầu, nên không phù hợp làm khóa nhận dạng.

**“Index của một phần tử trong mảng SoA chính là ID bền vững của entity.”** Không chắc. Vị trí có thể đổi sau khi xóa, nén hoặc sắp xếp lại. Cần cơ chế ánh xạ/handle đúng vòng đời.

**“Bất biến dữ liệu nghĩa là không cần quản lý đồng thời.”** Sai. Hai snapshot bất biến vẫn có thể dẫn đến ghi đè kết quả nếu không có transaction hoặc kiểm tra version khi cập nhật.

## 17. Bài tập thực hành

### Bài tập 1: Chọn phép so sánh

Cho hai đơn hàng:

```text
A = { tenantId: "T1", orderId: "10", version: 3, total: 100000 VND }
B = { tenantId: "T1", orderId: "10", version: 4, total: 110000 VND }
```

**Câu hỏi:** A và B có cùng tham chiếu, cùng entity, cùng revision và cùng giá trị tiền không?

**Gợi ý:** Không thể suy ra cùng tham chiếu từ dữ liệu biểu diễn. Chúng cùng entity nếu khóa `(tenantId, orderId)` ổn định, khác revision và khác giá trị tiền. Nếu hai object được tạo riêng, tham chiếu của chúng khác nhau.

### Bài tập 2: Thiết kế khóa tổng hợp

Một hệ thống lưu mã giao dịch theo `(tenantId, deviceId, transactionId)`. Các mã đầu vào có thể chứa dấu `:`, dấu `|` hoặc ký tự Unicode.

**Yêu cầu:** Thiết kế hàm tạo khóa có thể dùng qua nhiều dịch vụ mà không gộp nhầm bộ ba giá trị. Mô tả nơi kiểm tra và chuẩn hóa từng thành phần.

**Gợi ý:** Dùng một định dạng có cấu trúc hoặc length-prefix/canonical encoding thay vì nối chuỗi có ký tự phân cách tùy ý; quy định rõ phiên bản mã hóa và các trường hợp chuỗi rỗng.

### Bài tập 3: So sánh giá sản phẩm

Hai mặt hàng có giá `100000 VND` và `100000 USD`. Một hàm `samePrice` hiện chỉ so `amountMinor`.

**Yêu cầu:** Giải thích lỗi và viết lại phép so sánh. Nếu cần sắp xếp giá giữa hai đồng tiền, cần bổ sung dữ liệu nào?

**Gợi ý:** Cần so cả đơn vị tiền tệ, và nếu có quy đổi phải xác định tỷ giá, thời điểm cùng quy tắc làm tròn.

### Bài tập 4: Phát hiện lỗi ở phép khử trùng lặp

Một hệ thống nhận hai sự kiện:

```text
event 1: tenant=T1, id=EV-9, amount=50000 VND
event 2: tenant=T1, id=EV-9, amount=70000 VND
```

**Yêu cầu:** Phân loại event thứ hai và mô tả cách hệ thống lưu trữ ngăn hai worker xử lý đồng thời cùng ID.

**Gợi ý:** Đây là một **xung đột dùng lại ID với payload khác**, không phải bản sao hợp lệ. Cần unique constraint hoặc cơ chế ghi nguyên tử và chính sách kiểm tra/đối soát payload.

### Bài tập 5: Chọn identity trong ECS

Một hệ thống mô phỏng xóa entity ở vị trí 7, rồi tái sử dụng vị trí đó cho entity mới. Một module khác vẫn giữ `index = 7`.

**Yêu cầu:** Giải thích nguy cơ và đề xuất cơ chế nhận dạng.

**Gợi ý:** Index có thể trỏ sang thực thể mới. Có thể dùng handle gồm index/generation và cơ chế kiểm tra generation, đồng thời giữ domain ID riêng nếu cần lưu trữ bền vững.

## 18. Ghi nhớ

Khi thấy cụm từ **“hai dữ liệu bằng nhau”**, hãy hỏi cụ thể: bằng nhau về **tham chiếu**, **định danh nghiệp vụ**, **revision**, **giá trị theo một hợp đồng**, hay chỉ **gần nhau về số học**? Mỗi câu hỏi dẫn tới một phép so sánh khác nhau.

Thiết kế dữ liệu tường minh giúp biểu diễn ổn định các quan hệ ấy: entity có ID và scope rõ ràng, value object có quy tắc equality, dữ liệu nhận từ bên ngoài được kiểm tra/chuẩn hóa, và cache/hash/sort dùng chính xác quan hệ mà chúng cần. Khi hệ thống tối ưu theo SoA, batch, SIMD hoặc ECS, cần giữ tách biệt identity bền vững với vị trí bộ nhớ tạm thời.

**Một phép so sánh đúng không chỉ phụ thuộc vào cú pháp `===` hay một thư viện deep-equal; nó phụ thuộc trước hết vào câu hỏi nghiệp vụ và hợp đồng dữ liệu mà ứng dụng đã chọn.**

