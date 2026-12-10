# Đóng gói phép toán nghiệp vụ thay vì truyền kiểu nguyên thủy khắp hệ thống

Trong một hệ thống bán hàng, những giá trị như `100000`, `2`, `0.1` hoặc `"VND"` có thể lần lượt mang ý nghĩa *giá sản phẩm*, *số lượng*, *tỷ lệ giảm giá* và *đơn vị tiền tệ*. Nhưng với trình biên dịch, chúng thường chỉ là `number` hoặc `string`. Khi các giá trị này đi qua hàng loạt controller, use case và repository mà không có ý nghĩa nghiệp vụ rõ ràng, một thao tác cộng tiền sai đơn vị, tính tỷ lệ sai quy ước hoặc truyền số lượng âm có thể lọt vào nơi lưu trữ.

**Value Object (đối tượng giá trị)** giải quyết vấn đề đó bằng cách đóng gói **giá trị, điều kiện hợp lệ và các phép toán có ý nghĩa nghiệp vụ** vào một loại dữ liệu cụ thể. Thay vì truyền giá tiền và tỷ lệ chiết khấu dưới dạng `number` khắp hệ thống, ta có thể dùng `MoneyVnd`, `Quantity` và `DiscountRate`; thay vì lặp công thức giảm giá trong controller hoặc use case, ta định nghĩa phép tính và quy tắc làm tròn ở chính những đối tượng chịu trách nhiệm.

Đây là một kỹ thuật quan trọng trong **Clean Architecture**: chính sách nghiệp vụ thuộc vòng trong, còn giao diện, cơ sở dữ liệu và framework ở vòng ngoài. Value Object giúp entity và use case diễn đạt ý nghĩa bằng ngôn ngữ miền nghiệp vụ; adapter chuyển đổi dữ liệu nguyên thủy từ HTTP/SQL/SDK thành các kiểu đó. Cách làm này hỗ trợ **Dependency Rule**, kiểm thử độc lập và thay đổi công nghệ mà không phải viết lại phép toán cốt lõi.

Bài học thuộc chương **Value Object**. Sau bài này, người học có thể:

- Nhận ra hiện tượng **primitive obsession**: dùng `string`/`number`/`boolean` cho những khái niệm có luật riêng.
- Phân biệt Value Object với entity, DTO, enum, wrapper kỹ thuật và domain service.
- Thiết kế Value Object **hợp lệ ngay khi tạo, bất biến, so sánh theo giá trị**, có phép toán phản ánh nghiệp vụ.
- Mô hình hóa tiền VND, số lượng và tỷ lệ chiết khấu với quy tắc làm tròn nhất quán.
- Đưa Value Object qua entity, domain policy, use case và port; ánh xạ sang JSON/database đúng ranh giới.
- Viết unit test cho bất biến, phép toán, trường hợp biên, và tổ chức refactor từ những kiểu nguyên thủy rải rác.

## 1. Primitive obsession gây lỗi như thế nào?

**Primitive obsession** là dấu hiệu thiết kế khi những khái niệm có ngữ nghĩa khác nhau đều được biểu diễn bằng kiểu nguyên thủy, khiến quy tắc kiểm tra và phép toán bị phân tán.

Xét hàm:

~~~ts
function calculateTotal(
  price: number,
  quantity: number,
  discount: number,
): number {
  return price * quantity * (1 - discount);
}
~~~

Đoạn mã trông ngắn gọn, nhưng chứa nhiều điều chưa được xác định:

- `price` là VND hay USD? Giá đã bao gồm thuế chưa?
- `quantity` có được bằng 0, âm hoặc số thực không?
- `discount` là `0.1`, `10` hay `1000` basis points để chỉ 10%?
- Khi kết quả có phần lẻ, làm tròn xuống, lên hay làm tròn gần nhất?
- `price * quantity` có thể vượt giới hạn số nguyên an toàn của JavaScript không?
- Nếu truyền nhầm `quantity` vào tham số `price`, TypeScript có phát hiện được không?

Ví dụ, `calculateTotal(100_000, 2, 10)` cho ra giá trị âm do người gọi dùng `10` để biểu diễn 10%. Đây không phải lỗi cú pháp; nó là **lỗi ngữ nghĩa** vì hợp đồng kiểu dữ liệu quá yếu.

Một đoạn mã khác có thể tự tính:

~~~ts
const payable = Math.round(subtotal * 0.9);
~~~

Trong khi nơi khác dùng `Math.floor(subtotal * 0.9)` hoặc trừ một khoản giảm tối đa. Hai nơi cùng mô tả “giảm 10%” nhưng có thể cho kết quả khác nhau khi gặp giá trị lẻ hoặc điều kiện mức trần.

Value Object không thể tự sửa mọi lỗi nghiệp vụ, nhưng giúp **tập trung nơi quy định điều kiện và phép toán**, đồng thời khiến nhiều lỗi dùng nhầm loại giá trị trở nên khó xảy ra hơn.

## 2. Đặc trưng của một Value Object

Một Value Object thường có những đặc điểm sau:

| Đặc trưng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Có ngữ nghĩa miền nghiệp vụ** | Tên và hành vi giải thích giá trị đại diện cho điều gì. | `Quantity.of(2)`, `MoneyVnd.of(100_000n)`. |
| **Không có danh tính nghiệp vụ riêng** | Hai đối tượng có cùng các thuộc tính ý nghĩa được xem là bằng nhau. | Hai số tiền `100_000 VND` có cùng giá trị dù được tạo ở hai thời điểm khác nhau. |
| **Bất biến (immutable)** | Không thay đổi trạng thái đã tạo; phép toán tạo kết quả mới. | `money.add(fee)` trả `MoneyVnd` mới. |
| **Tự bảo vệ tính hợp lệ** | Không thể tạo thành công đối tượng với dữ liệu vi phạm luật của chính nó. | `Quantity.of(-3)` bị từ chối. |
| **Đóng gói hành vi** | Cung cấp phép toán, so sánh và chuyển đổi có ý nghĩa. | `subtotal.percentFloor(rate)`. |
| **Độc lập công nghệ** | Không biết request HTTP, ORM, SQL hoặc thư viện giao diện. | `MoneyVnd` không cần kết nối database để cộng hai số tiền. |

### 2.1. Value equality khác identity equality

Hai đối tượng `MoneyVnd.of(50_000n)` có thể là hai instance khác nhau nhưng mang **cùng giá trị**. Trong JavaScript, `first === second` so sánh tham chiếu và thường trả `false`; để biểu diễn ngữ nghĩa miền, cần phương thức như `first.equals(second)`.

Ngược lại, **entity** như `Order` có danh tính `orderId`. Hai đối tượng `Order` có cùng tổng tiền vẫn có thể là hai đơn khác nhau. Danh tính và vòng đời của đơn không được suy từ việc chúng chứa các giá trị giống nhau.

### 2.2. Bất biến không chỉ là `readonly`

Trong TypeScript, `readonly` chủ yếu kiểm soát việc gán thuộc tính ở thời điểm biên dịch. Nếu Value Object giữ mảng hoặc object có thể sửa, caller vẫn có thể làm thay đổi dữ liệu bên trong qua tham chiếu nếu không sao chép hoặc đóng băng phù hợp.

Ví dụ:

~~~ts
type UnsafeAddress = Readonly<{
  lines: string[];
}>;

const lines = ["12 Tran Phu"];
const address: UnsafeAddress = { lines };
lines.push("Tầng 2"); // Vẫn thay đổi mảng đang được address tham chiếu.
~~~

Với dữ liệu có cấu trúc, Value Object nên **copy defensively**, dùng các Value Object con bất biến hoặc kỹ thuật đảm bảo bất biến phù hợp. Với giá trị nguyên thủy bất biến như `bigint`, đóng gói đơn giản hơn.

### 2.3. Value Object không bắt buộc là một class

Có thể dùng record bất biến, hàm tạo có kiểm tra, branded type hoặc một class tùy ngôn ngữ và quy mô dự án. Điều quan trọng là **không thể bỏ qua điều kiện tạo và phép toán nghiệp vụ** qua một đường dùng công khai.

Ví dụ, một alias `type Price = number` cải thiện khả năng đọc nhưng **không ngăn truyền nhầm** một số nguyên bất kỳ vào chỗ cần giá. Một class hoặc branded type với constructor được kiểm soát thường bảo vệ tốt hơn.

## 3. Nhận diện khái niệm đáng thành Value Object

Không phải mọi `number` hay `string` đều cần một class mới. Hãy ưu tiên Value Object khi giá trị có:

1. **Điều kiện hợp lệ riêng:** số lượng dương, email đúng định dạng ứng dụng chấp nhận, khoảng thời gian có điểm kết thúc sau điểm bắt đầu.
2. **Phép toán có luật:** cộng/trừ tiền, tính phần trăm, cộng ngày làm việc, so sánh khoảng thời gian.
3. **Đơn vị hoặc ngữ nghĩa dễ nhầm:** VND với USD, kilomet với mét, tỷ lệ 10% với số `10`.
4. **Quy tắc được dùng ở nhiều nơi:** cùng một giá trị cần được tạo từ API, CSV, database hoặc batch job.
5. **Hậu quả đáng kể khi sai:** tiền, thuế, hạn mức, thời hạn hợp đồng, số dư, tỷ lệ lãi.

| Dữ liệu ban đầu | Ứng viên Value Object | Quy tắc có thể đóng gói |
| --- | --- | --- |
| `price: number` | `MoneyVnd` hoặc `UnitPrice` | Không âm, đơn vị VND, cộng/trừ/làm tròn chính xác. |
| `quantity: number` | `Quantity` | Số nguyên dương, nhân tiền theo số lượng. |
| `discount: number` | `DiscountRate` | Chuẩn hóa đơn vị basis points, khoảng cho phép. |
| `startAt, endAt: Date` | `TimeInterval` | Bắt đầu trước kết thúc, kiểm tra giao nhau. |
| `currencyCode: string` | `CurrencyCode` | Mã tiền tệ được hệ thống hỗ trợ, chuyển đổi có chủ đích. |
| `email: string` | `EmailAddress` | Chuẩn hóa và kiểm tra giới hạn phù hợp; không tự tuyên bố email tồn tại. |
| `latitude, longitude: number` | `Coordinates` | Giá trị tọa độ trong miền hợp lệ. |

Nếu trường chỉ là một chuỗi mô tả tự do, không có bất biến hay hành vi đặc biệt, giữ nó ở dạng `string` có thể hợp lý. **Tạo nhiều Value Object rỗng chỉ để bọc primitive** sẽ làm mã dài ra mà không cải thiện chính sách.

## 4. Thiết kế phép toán nghiệp vụ trước khi viết mã

Giả sử hệ thống bán hàng sử dụng **VND nguyên**, với các quy tắc minh họa:

- Giá đơn vị và tổng tiền hàng không âm.
- Số lượng dòng hàng là số nguyên dương.
- Tỷ lệ chiết khấu được biểu diễn bằng **basis points**: 10% = 1.000 bps; 100% = 10.000 bps.
- Khi chiết khấu tạo ra phần nhỏ hơn một VND, làm tròn **xuống** tới VND nguyên.
- Khách GOLD được giảm 10% nếu tiền hàng đạt 500.000 VND, nhưng tối đa 100.000 VND.
- Phí vận chuyển, thuế, hoàn tiền và đổi ngoại tệ không thuộc phạm vi ví dụ.

**Lưu ý:** đây là quy định học tập cho một miền cụ thể. Thuế, hoàn tiền, tiền đa quốc gia hay tỷ lệ vượt 100% có thể yêu cầu những Value Object và chính sách khác.

### 4.1. Bảng hợp đồng cho ba Value Object

| Value Object | Tạo hợp lệ | Các phép toán công khai | Kết quả khi vi phạm |
| --- | --- | --- | --- |
| `Quantity` | Số nguyên an toàn, lớn hơn 0. | `equals`, lấy giá trị cho serialization. | Từ chối số âm, 0, số thực, `NaN`, `Infinity`. |
| `DiscountRate` | Số nguyên basis points từ 0 đến 10.000. | `equals`, lấy basis points. | Từ chối dưới 0, trên 100%, số thực. |
| `MoneyVnd` | Số VND nguyên không âm, lưu bằng `bigint`. | `add`, `subtract`, `multiply`, `percentFloor`, `min`, `lessThan`, `equals`. | Từ chối số âm và phép trừ cho kết quả âm. |

Từ bảng này, có thể đặt tên biểu đạt rõ ý định:

~~~ts
const quantity = Quantity.of(2);
const unitPrice = MoneyVnd.of(300_000n);
const rate = DiscountRate.ofBasisPoints(1_000); // 10%

const subtotal = unitPrice.multiply(quantity);
const discount = subtotal.percentFloor(rate);
const total = subtotal.subtract(discount);
~~~

Phần tính toán không cần biết TypeScript runtime đang phục vụ HTTP hay một job chạy nền. Các phép toán bảo vệ đơn vị và tính hợp lệ ngay tại nơi được gọi.

## 5. Ví dụ TypeScript: Value Object có phép toán và bất biến

Các đoạn mã dưới đây sử dụng TypeScript với mục tiêu từ **ES2020** trở lên để hỗ trợ `bigint`. Các định nghĩa ở những tệp `domain/value-objects` được đặt trong vòng trong và không import hạ tầng.

### 5.1. Quantity: số lượng nguyên dương

~~~ts
// domain/value-objects/quantity.ts
export class Quantity {
  private constructor(private readonly count: number) {
    Object.freeze(this);
  }

  static of(value: number): Quantity {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("Số lượng phải là số nguyên dương an toàn");
    }
    return new Quantity(value);
  }

  toNumber(): number {
    return this.count;
  }

  equals(other: Quantity): boolean {
    return this.count === other.count;
  }
}
~~~

Số lượng `2.5` hoặc `-1` không thể được dùng hợp lệ chỉ vì nó có kiểu `number`. Mọi caller phải đi qua `Quantity.of()`. Nếu nghiệp vụ cho phép số lượng thập phân (như 1,25 kg), cần một kiểu khác như `Weight` hoặc `MeasuredQuantity`, không nới lỏng `Quantity` đến mức mất ý nghĩa.

### 5.2. DiscountRate: bỏ mơ hồ giữa 10, 0.1 và 1000

~~~ts
// domain/value-objects/discount-rate.ts
export class DiscountRate {
  private constructor(private readonly bps: number) {
    Object.freeze(this);
  }

  static ofBasisPoints(value: number): DiscountRate {
    if (!Number.isSafeInteger(value) || value < 0 || value > 10_000) {
      throw new Error("Tỷ lệ chiết khấu phải nằm từ 0% đến 100%");
    }
    return new DiscountRate(value);
  }

  toBasisPoints(): number {
    return this.bps;
  }

  equals(other: DiscountRate): boolean {
    return this.bps === other.bps;
  }
}
~~~

API `ofBasisPoints` làm rõ ngay đơn vị của tham số. Không có phương thức mơ hồ như `DiscountRate.of(10)` vì người gọi có thể tưởng 10 nghĩa là 10%. Nếu muốn API theo phần trăm, có thể bổ sung `ofWholePercent(10)` với quy tắc chuyển đổi và kiểm tra rõ ràng.

### 5.3. MoneyVnd: tiền nguyên với phép toán an toàn

~~~ts
// domain/value-objects/money-vnd.ts
import { Quantity } from "./quantity";
import { DiscountRate } from "./discount-rate";

export class MoneyVnd {
  private constructor(private readonly amountVnd: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("Số tiền VND phải là số nguyên bigint không âm");
    }
    return new MoneyVnd(value);
  }

  static fromVndString(value: string): MoneyVnd {
    // Hợp đồng: chuỗi số nguyên không dấu, không khoảng trắng, không phần thập phân.
    if (typeof value !== "string" || !/^(0|[1-9][0-9]*)$/.test(value)) {
      throw new Error("Số tiền VND phải là chuỗi số nguyên không âm");
    }
    return MoneyVnd.of(BigInt(value));
  }

  static zero(): MoneyVnd {
    return MoneyVnd.of(0n);
  }

  add(other: MoneyVnd): MoneyVnd {
    return MoneyVnd.of(this.amountVnd + other.amountVnd);
  }

  subtract(other: MoneyVnd): MoneyVnd {
    if (other.amountVnd > this.amountVnd) {
      throw new Error("Không thể trừ ra số tiền âm");
    }
    return MoneyVnd.of(this.amountVnd - other.amountVnd);
  }

  multiply(quantity: Quantity): MoneyVnd {
    return MoneyVnd.of(this.amountVnd * BigInt(quantity.toNumber()));
  }

  percentFloor(rate: DiscountRate): MoneyVnd {
    const basisPoints = BigInt(rate.toBasisPoints());
    // Chia số nguyên không âm: luôn làm tròn xuống tới VND nguyên.
    return MoneyVnd.of(this.amountVnd * basisPoints / 10_000n);
  }

  min(other: MoneyVnd): MoneyVnd {
    return this.amountVnd <= other.amountVnd ? this : other;
  }

  lessThan(other: MoneyVnd): boolean {
    return this.amountVnd < other.amountVnd;
  }

  equals(other: MoneyVnd): boolean {
    return this.amountVnd === other.amountVnd;
  }

  toVndString(): string {
    return this.amountVnd.toString();
  }
}
~~~

Đặc điểm quan trọng của ví dụ:

- **Không dùng dấu phẩy động cho tiền:** `bigint` lưu VND nguyên và nhân/chia bằng phép toán nguyên; không có lỗi do biểu diễn `0.1` bằng floating point.
- **Không lẫn loại tiền:** `MoneyVnd` biểu diễn VND. Với USD, cần kiểu hoặc trường đơn vị rõ ràng; không cộng hai đơn vị tiền khác nhau nếu chưa chuyển đổi có chủ đích.
- **Phép trừ giữ bất biến:** số tiền không âm, nên `subtract` từ chối trường hợp âm. Miền hoàn tiền, công nợ hoặc bút toán âm cần kiểu có ngữ nghĩa phù hợp, thay vì dùng sai Value Object này.
- **Mỗi phép toán trả đối tượng mới:** `subtotal` ban đầu vẫn giữ nguyên sau `subtotal.subtract(discount)`.
- **Giới hạn làm tròn rõ ràng:** `percentFloor` dùng chia nguyên cho 10.000 bps và làm tròn xuống. Với thuế hoặc tiền có đơn vị nhỏ nhất khác, quy tắc làm tròn có thể khác.
- **So sánh theo giá trị:** `MoneyVnd.of(100n).equals(MoneyVnd.of(100n))` là `true` dù là hai instance.

Trong code TypeScript, `private` ngăn truy cập thuộc tính từ mã TypeScript thông thường tại thời điểm biên dịch; đây không phải biên bảo mật với JavaScript tùy ý. `Object.freeze(this)` trong ví dụ bảo vệ đối tượng không bị gán lại thuộc tính tại runtime; kiểu dữ liệu nội bộ `bigint` vốn bất biến. Đừng xem Value Object là cơ chế chống đầu vào độc hại thay cho validation tại trust boundary.

### 5.4. Phép toán đơn giản nhưng kết quả mang ý nghĩa

~~~ts
const quantity = Quantity.of(3);
const unitPrice = MoneyVnd.of(199_999n);
const subtotal = unitPrice.multiply(quantity); // 599.997 VND
const rate = DiscountRate.ofBasisPoints(1_000); // 10%
const discount = subtotal.percentFloor(rate);   // 59.999 VND (làm tròn xuống)
const payable = subtotal.subtract(discount);    // 539.998 VND

console.log(payable.toVndString()); // "539998"
~~~

Điều này dễ review hơn một biểu thức duy nhất như `Math.floor(price * quantity * (1 - 0.1))`, vì đơn vị, tính hợp lệ và quy tắc làm tròn được đặt tên riêng. Một người đọc không cần nhớ mỗi tham số `number` đang đại diện cho điều gì.

### 5.5. Các phép toán phải tuân theo một hợp đồng có chủ đích

| Phép toán | Tiền điều kiện | Hậu điều kiện |
| --- | --- | --- |
| `Quantity.of(q)` | `q` là số nguyên an toàn và `q > 0`. | Trả số lượng hợp lệ hoặc lỗi. |
| `DiscountRate.ofBasisPoints(r)` | `0 <= r <= 10000` và r nguyên. | Tỷ lệ nằm trong khoảng 0–100%. |
| `MoneyVnd.add(x)` | Hai vế đều là `MoneyVnd` hợp lệ. | Trả tổng không âm, không sửa toán hạng. |
| `MoneyVnd.subtract(x)` | `x` không lớn hơn số tiền hiện tại. | Trả hiệu không âm hoặc lỗi. |
| `MoneyVnd.multiply(q)` | `q` là `Quantity` hợp lệ. | Trả tổng tiền hàng cho số lượng đó. |
| `MoneyVnd.percentFloor(r)` | `r` là `DiscountRate` hợp lệ. | Trả số tiền giảm theo tỷ lệ, làm tròn xuống VND nguyên. |
| `MoneyVnd.equals(x)` | Cả hai là `MoneyVnd`. | So sánh **giá trị tiền**, không so sánh tham chiếu. |

Phần lớn quy tắc về **cách cộng, trừ, nhân, làm tròn và giữ đơn vị** nằm trong Value Object. Những quyết định như **ai được giảm, được giảm khi nào, mức tối đa bao nhiêu** thuộc một chính sách nghiệp vụ cấp cao hơn; đó có thể là domain service hoặc entity tùy miền.

## 6. Entity dùng Value Object để bảo vệ bất biến

Entity khác Value Object ở chỗ nó có **danh tính**, **vòng đời** và có thể thay đổi trạng thái bằng các hành vi nghiệp vụ. Nhưng entity không cần tự viết lại phép toán tiền hoặc kiểm tra số lượng nguyên dương khi Value Object đã thực hiện.

Ví dụ một entity `Order` có trạng thái nháp và xác nhận:

~~~ts
// domain/order.ts
import { MoneyVnd } from "./value-objects/money-vnd";
import { Quantity } from "./value-objects/quantity";

export type OrderLine = Readonly<{
  productId: string;
  quantity: Quantity;
  unitPrice: MoneyVnd;
}>;

export class Order {
  private state: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly items: OrderLine[] = [];
  private discount: MoneyVnd = MoneyVnd.zero();

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id?.trim() || !customerId?.trim()) {
      throw new Error("Thiếu định danh đơn hoặc khách hàng");
    }
  }

  addLine(productId: string, quantity: Quantity, price: MoneyVnd): void {
    if (this.state !== "DRAFT") {
      throw new Error("Không thể thay đổi đơn đã xác nhận");
    }
    if (!productId?.trim()) {
      throw new Error("Thiếu mã sản phẩm");
    }
    this.items.push({ productId, quantity, unitPrice: price });
  }

  subtotal(): MoneyVnd {
    return this.items.reduce(
      (sum, line) => sum.add(line.unitPrice.multiply(line.quantity)),
      MoneyVnd.zero(),
    );
  }

  confirm(discount: MoneyVnd): void {
    if (this.state !== "DRAFT" || this.items.length === 0) {
      throw new Error("Chỉ xác nhận đơn nháp có sản phẩm");
    }
    if (this.subtotal().lessThan(discount)) {
      throw new Error("Giảm giá không thể vượt tổng tiền hàng");
    }
    this.discount = discount;
    this.state = "CONFIRMED";
  }

  total(): MoneyVnd {
    return this.subtotal().subtract(this.discount);
  }

  get status(): "DRAFT" | "CONFIRMED" {
    return this.state;
  }

  get lines(): readonly OrderLine[] {
    // Array được copy; Quantity/MoneyVnd bên trong là Value Object bất biến.
    return this.items.map((line) => ({ ...line }));
  }

  get discountVnd(): MoneyVnd {
    return this.discount;
  }
}
~~~

Mã trên minh họa cách **phân trách nhiệm**:

- `Quantity` chịu trách nhiệm số lượng dương.
- `MoneyVnd` chịu trách nhiệm tiền không âm và phép nhân/cộng/trừ chính xác.
- `Order` bảo vệ trạng thái, không thêm dòng sau khi xác nhận và không giảm quá tổng tiền.
- Một chính sách riêng quyết định mức chiết khấu phù hợp với khách hàng.
- Use case sẽ lấy giá sản phẩm từ nguồn đáng tin cậy, tạo đơn, tính chính sách và yêu cầu lưu.

Trong hệ thống thật, `Order` có thể cần quy tắc SKU trùng, giới hạn tổng số tiền, tồn kho, thuế, đổi trả và concurrency. Value Object giúp phân chia điều kiện, nhưng không tự giải quyết toàn bộ vòng đời đơn.

## 7. Phân biệt phép toán Value Object với chính sách miền và use case

**Value Object** trả lời “hai khoản tiền cộng thế nào?”, “tỷ lệ này có hợp lệ không?”, “khoảng thời gian có giao nhau không?”. **Domain service** trả lời câu hỏi chính sách không có entity đơn lẻ sở hữu tự nhiên: “với hạng khách này và tổng tiền đó, được giảm bao nhiêu?”. **Use case** trả lời “để đặt hàng, hệ thống phải làm các bước nào và giao tiếp với thành phần ngoài bằng hợp đồng gì?”.

### 7.1. Domain service tính chính sách, sử dụng phép toán Value Object

~~~ts
// domain/gold-discount-policy.ts
import { MoneyVnd } from "./value-objects/money-vnd";
import { DiscountRate } from "./value-objects/discount-rate";

export type CustomerTier = "STANDARD" | "GOLD";

export class GoldDiscountPolicy {
  private readonly threshold = MoneyVnd.of(500_000n);
  private readonly cap = MoneyVnd.of(100_000n);
  private readonly goldRate = DiscountRate.ofBasisPoints(1_000);

  calculate(subtotal: MoneyVnd, tier: CustomerTier): MoneyVnd {
    if (tier !== "GOLD" || subtotal.lessThan(this.threshold)) {
      return MoneyVnd.zero();
    }
    return subtotal.percentFloor(this.goldRate).min(this.cap);
  }
}
~~~

Chính sách hạng GOLD được giữ ở một nơi. Nếu ngưỡng giảm hoặc mức trần thay đổi, ta sửa `GoldDiscountPolicy` và kiểm thử chính sách. **Không cần thay cách `MoneyVnd` cộng, nhân hay làm tròn số tiền**, trừ khi nghiệp vụ thay đổi chính quy tắc phép toán đó.

### 7.2. Use case không nhận giá tiền do trình duyệt tự khai

Use case có thể nhận input DTO chứa dữ liệu thô ở biên ứng dụng; nó tạo Value Object càng sớm càng phù hợp và chuyển các kiểu miền đó xuống entity/domain service. Việc chấp nhận input DTO có `quantity: number` **không đồng nghĩa để primitive tiếp tục lan qua mọi tầng**.

~~~ts
// application/ports.ts
import { MoneyVnd } from "../domain/value-objects/money-vnd";
import { Order } from "../domain/order";
import type { CustomerTier } from "../domain/gold-discount-policy";

export type CustomerInfo = Readonly<{
  id: string;
  tier: CustomerTier;
  canOrder: boolean;
}>;

export interface CustomerReader {
  findById(id: string): Promise<CustomerInfo | null>;
}

export interface ProductCatalog {
  getUnitPrices(
    productIds: readonly string[],
  ): Promise<ReadonlyMap<string, MoneyVnd>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

~~~ts
// application/place-order.ts
import { MoneyVnd } from "../domain/value-objects/money-vnd";
import { Quantity } from "../domain/value-objects/quantity";
import { GoldDiscountPolicy } from "../domain/gold-discount-policy";
import { Order } from "../domain/order";
import type {
  CustomerReader, ProductCatalog, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  authenticatedCustomerId: string;
  items: readonly { productId: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  totalVnd: string;
  discountVnd: string;
}>;

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly discountPolicy: GoldDiscountPolicy,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.authenticatedCustomerId?.trim() ||
        !Array.isArray(input.items) || input.items.length === 0) {
      throw new Error("Thiếu khách hàng hoặc dòng hàng");
    }

    const requested = input.items.map((item) => ({
      productId: item.productId,
      quantity: Quantity.of(item.quantity),
    }));
    const customer = await this.customers.findById(
      input.authenticatedCustomerId,
    );
    if (customer === null || !customer.canOrder) {
      throw new Error("Khách không đủ điều kiện đặt hàng");
    }

    const prices = await this.catalog.getUnitPrices(
      requested.map((item) => item.productId),
    );
    const order = new Order(this.ids.next(), customer.id);

    for (const item of requested) {
      const price: MoneyVnd | undefined = prices.get(item.productId);
      if (price === undefined) {
        throw new Error("Không tìm thấy giá hợp lệ của sản phẩm");
      }
      order.addLine(item.productId, item.quantity, price);
    }

    const discount = this.discountPolicy.calculate(
      order.subtotal(), customer.tier,
    );
    order.confirm(discount);
    await this.orders.save(order);

    return {
      orderId: order.id,
      totalVnd: order.total().toVndString(),
      discountVnd: order.discountVnd.toVndString(),
    };
  }
}
~~~

Đoạn mã là tình huống học tập: customer eligibility có thể được sở hữu bởi entity `Customer` trong một mô hình đầy đủ; cách báo lỗi và xử lý giá thay đổi đồng thời cần thiết kế theo hợp đồng hệ thống thực. Điểm cần quan sát là `Quantity`, `MoneyVnd` và `DiscountRate` **được dùng trong miền nghiệp vụ**, không để những phép toán quan trọng trôi dạt sang controller hoặc SQL adapter.

**`authenticatedCustomerId` phải do adapter xác thực tạo ra**, không lấy trực tiếp một trường `customerId` do client tự khai. Use case điều phối chính sách, còn xác minh token thuộc vòng ngoài.

### 7.3. Bản đồ phụ thuộc

~~~mermaid
flowchart TB
    subgraph INF["Vòng ngoài: giao diện và hạ tầng"]
        HTTP["HTTP Adapter"]
        SQL["SQL/External Catalog Adapters"]
        ROOT["Composition Root"]
    end
    subgraph APP["Application"]
        UC["PlaceOrder Use Case"]
        PORT["CustomerReader / ProductCatalog / OrderWriter"]
    end
    subgraph DOM["Domain"]
        ORDER["Order Entity"]
        POLICY["GoldDiscountPolicy"]
        VO["MoneyVnd / Quantity / DiscountRate"]
    end
    HTTP --> UC
    UC --> PORT
    UC --> ORDER
    UC --> POLICY
    ORDER --> VO
    POLICY --> VO
    SQL -. "implements" .-> PORT
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

Mũi tên biểu thị **phụ thuộc của mã nguồn**. Khi chạy, `PlaceOrder` có thể gọi `OrderWriter.save()` được thực hiện bởi SQL adapter, nhưng lớp SQL adapter phải phụ thuộc vào port do application sở hữu; application không import `SqlOrderWriter`. Entity, domain policy và Value Object càng không được import ORM hoặc HTTP framework.

## 8. Giao tiếp qua boundary: chuyển đổi nguyên thủy ở đâu?

Trong môi trường thực tế, HTTP, JSON, SQL và các API bên ngoài vẫn sử dụng chuỗi và số nguyên thủy. Mục tiêu không phải xóa mọi primitive, mà là **giữ chúng tại những điểm giao tiếp phù hợp**, chuyển thành giá trị có ngữ nghĩa trước khi xử lý chính sách.

### 8.1. HTTP input adapter

~~~ts
// infrastructure/http/place-order-route.ts (mã minh họa)
router.post("/orders", async (request, response, next) => {
  try {
    // Giả định middleware đã xác thực và kiểm tra cấu trúc request.
    const result = await placeOrder.execute({
      authenticatedCustomerId: request.auth.customerId,
      items: request.body.items,
    });
    response.status(201).json(result);
  } catch (error) {
    next(error);
  }
});
~~~

Adapter cần kiểm tra cấu trúc JSON, kích thước payload, các trường bắt buộc và quyền xác thực; application/domain vẫn giữ những kiểm tra không được phép bỏ qua qua các kênh khác.

### 8.2. Database và JSON không hiểu Value Object tự động

`bigint` không được `JSON.stringify` hỗ trợ theo mặc định. Vì vậy:

~~~ts
const price = MoneyVnd.of(123_456_789_012_345n);

const dto = {
  amountVnd: price.toVndString(),
};

JSON.stringify(dto);
// {"amountVnd":"123456789012345"}
~~~

**Chuỗi số nguyên** giúp giữ chính xác mọi chữ số. Một API có thể quy định `amountVnd` là chuỗi hoặc số trong một giới hạn an toàn; cần chọn và ghi rõ hợp đồng, không tự chuyển một `bigint` lớn sang `number` vì có thể mất chính xác.

Ở persistence adapter, giá trị có thể được ánh xạ sang cột `BIGINT` hoặc `NUMERIC/DECIMAL` có giới hạn và precision phù hợp. Quy tắc mapping là trách nhiệm của adapter:

~~~ts
// infrastructure/sql/mappers.ts (mã minh họa)
import { MoneyVnd } from "../../domain/value-objects/money-vnd";

export function moneyFromDb(raw: string): MoneyVnd {
  return MoneyVnd.fromVndString(raw);
}

export function moneyToDb(money: MoneyVnd): string {
  return money.toVndString();
}
~~~

Đoạn mã giả định driver trả một chuỗi số nguyên không dấu. Nếu driver trả `NUMERIC` dạng `"100000.00"` hoặc một kiểu đối tượng khác, adapter phải chuẩn hóa **chính xác, có kiểm tra phần thập phân** trước khi gọi factory; không nên âm thầm làm tròn tại tầng lưu trữ.

### 8.3. Lợi ích khi đổi công nghệ

| Thay đổi | Thành phần thường cần sửa | Thành phần nên giữ nguyên nếu chính sách không đổi |
| --- | --- | --- |
| Chuyển REST sang GraphQL/CLI | Input/output adapter, schema giao thức. | `MoneyVnd`, `Quantity`, entity, chính sách chiết khấu. |
| Đổi SQL database | Repository adapter, mapping và kiểm thử tích hợp. | Các phép toán tiền trong domain. |
| Thay JSON number bằng chuỗi tiền nguyên | DTO, bộ chuyển đổi và client contract. | Cách cộng, nhân, làm tròn của `MoneyVnd`. |
| Tăng ngưỡng giảm GOLD lên 700.000 VND | `GoldDiscountPolicy` và kiểm thử chính sách. | Value Object tiền và số lượng. |
| Thêm USD và quy tắc tỷ giá | Mô hình tiền/tỷ giá, policy chuyển đổi, adapter dữ liệu tỷ giá. | Các quy tắc không liên quan đến ngoại tệ. |

**Composition root** lắp ghép use case với các adapter cụ thể. Nó có thể biết về hạ tầng và port, nhưng không nên trở thành nơi tính giá hoặc ra quyết định giảm giá.

## 9. Kiểm thử Value Object theo bất biến và tính chất phép toán

Value Object lý tưởng có thể kiểm thử mà không khởi động web server hoặc kết nối database. Ngoài các ví dụ thông thường, hãy kiểm tra **những tính chất luôn đúng** của phép toán.

### 9.1. Bảng kiểm thử

| Loại kiểm thử | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Tạo `Quantity` | `1`, `2`, `0`, `-1`, `2.5`, `NaN`, `Infinity`. | Chỉ số nguyên dương an toàn được chấp nhận. |
| Tạo `DiscountRate` | `0`, `1_000`, `10_000`, `-1`, `10_001`, số thực. | Chỉ bps nguyên trong [0, 10.000]. |
| Tạo `MoneyVnd` | `0n`, `100n`, `-1n` và chuỗi `"001"`, `"12.5"`. | Chỉ VND nguyên không âm đúng định dạng. |
| Bằng nhau theo giá trị | Hai `MoneyVnd` chứa cùng số VND. | `equals` đúng, dù tham chiếu khác nhau. |
| Cộng/trừ | `a.add(b)`, `a.subtract(b)`, thử trừ vượt số hiện có. | Kết quả đúng; trừ âm bị từ chối; toán hạng không đổi. |
| Nhân số lượng | `100_000 VND × 3`. | `300_000 VND`, không dùng floating point. |
| Làm tròn tỷ lệ | 10% của `19 VND`. | `1 VND` khi làm tròn xuống. |
| Mức trần chiết khấu | GOLD tổng 1.200.000 VND. | Giảm 100.000 VND, không phải 120.000. |
| Ngưỡng | 499.999 VND và 500.000 VND. | Dưới ngưỡng 0; đúng ngưỡng áp dụng 10%. |
| Ranh giới adapter | Tiền lớn chuyển ra JSON và đọc từ database. | Không mất chữ số hoặc đổi đơn vị. |

### 9.2. Test tạo, so sánh và làm tròn

~~~ts
// domain/value-objects/value-objects.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { MoneyVnd } from "./money-vnd";
import { Quantity } from "./quantity";
import { DiscountRate } from "./discount-rate";

assert.throws(() => Quantity.of(0));
assert.throws(() => Quantity.of(2.5));
assert.throws(() => DiscountRate.ofBasisPoints(10_001));
assert.throws(() => MoneyVnd.of(-1n));
assert.throws(() => MoneyVnd.fromVndString("001"));

const a = MoneyVnd.of(50_000n);
const b = MoneyVnd.fromVndString("50000");

assert.equal(a === b, false); // Hai instance khác tham chiếu.
assert.equal(a.equals(b), true); // Cùng giá trị nghiệp vụ.

const total = a.multiply(Quantity.of(3));
assert.equal(total.toVndString(), "150000");
assert.equal(a.toVndString(), "50000"); // Không sửa giá trị gốc.

const tenPercent = DiscountRate.ofBasisPoints(1_000);
assert.equal(
  MoneyVnd.of(19n).percentFloor(tenPercent).toVndString(),
  "1",
);
assert.throws(() => MoneyVnd.of(5n).subtract(MoneyVnd.of(6n)));
~~~

### 9.3. Test chính sách có ngưỡng và mức trần

~~~ts
// domain/gold-discount-policy.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { GoldDiscountPolicy } from "./gold-discount-policy";
import { MoneyVnd } from "./value-objects/money-vnd";

const policy = new GoldDiscountPolicy();
const discount = (vnd: bigint, tier: "STANDARD" | "GOLD") =>
  policy.calculate(MoneyVnd.of(vnd), tier).toVndString();

assert.equal(discount(499_999n, "GOLD"), "0");
assert.equal(discount(500_000n, "GOLD"), "50000");
assert.equal(discount(1_200_000n, "GOLD"), "100000");
assert.equal(discount(1_200_000n, "STANDARD"), "0");
~~~

Ở đây các phép toán căn bản thuộc Value Object, còn ngưỡng giảm, loại khách và mức trần thuộc domain service. Hai nhóm test có **lý do thay đổi riêng**.

### 9.4. Kiểm thử các tính chất bất biến

Có thể viết property-based test cho những tính chất như:

- Với mọi `a` và `b` không âm, `a.add(b)` không âm; `a` và `b` không bị sửa.
- Phép cộng cùng đơn vị có tính giao hoán và kết hợp trong miền số nguyên không bị giới hạn bởi storage: `a + b = b + a` và `(a + b) + c = a + (b + c)`.
- Nếu `a >= b` thì `a.subtract(b).add(b).equals(a)` là đúng.
- Với `rate` trong [0, 10.000 bps], số tiền giảm từ `percentFloor(rate)` không vượt tổng tiền gốc.
- Serialization `MoneyVnd.of(v).toVndString()` và `MoneyVnd.fromVndString(...)` phải round-trip về cùng giá trị.

Những tính chất này hữu ích hơn việc chỉ nhân bản từng dòng thực thi vào test. Tuy nhiên, unit test Value Object không xác nhận SQL adapter lưu đúng độ chính xác; việc đó cần **integration test với database thật**.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Chỉ đổi tên `number` mà không tăng sức bảo vệ

~~~ts
type Money = number;
type Quantity = number;

function calculate(price: Money, count: Quantity): Money {
  return price * count;
}
~~~

Alias trên hỗ trợ đọc mã nhưng trình biên dịch vẫn cho phép truyền mọi `number` vào cả hai vị trí. Nếu sai đơn vị hoặc sai miền giá trị gây rủi ro, cần factory và kiểu có ý nghĩa mạnh hơn.

### 10.2. Value Object có setter công khai

Một class `Money` có `setAmount(-10)` hoặc cho sửa `currency` sau khi tạo sẽ đánh mất lời hứa bất biến. Hãy để các phép toán **trả đối tượng mới**; với entity, dùng hành vi để cập nhật reference tới Value Object mới.

### 10.3. Đặt phép tính tiền trong controller hoặc repository

Nếu controller tính giảm giá và repository cũng làm tròn tiền, chính sách có thể phân kỳ giữa REST, batch job và CLI. Domain Value Object sở hữu phép toán tiền; domain policy sở hữu điều kiện áp dụng; adapter chỉ ánh xạ dữ liệu và thực thi I/O.

### 10.4. Dùng `number` floating point cho mọi số tiền

JavaScript không biểu diễn chính xác tất cả số thập phân: `0.1 + 0.2` không bằng đúng `0.3` ở phép so sánh số học thông thường. Không dùng floating point mà không có chiến lược làm tròn rõ để quyết định số tiền phải thu. Có thể dùng **đơn vị nhỏ nhất với số nguyên**, `bigint` hoặc decimal library được cô lập trong domain theo yêu cầu hệ thống.

### 10.5. Trộn các đơn vị tiền khác nhau

`MoneyVnd.of(100_000n).add(moneyUsd)` không có ý nghĩa nếu chưa đổi tiền. Nên dùng lớp/kiểu đặc thù hoặc Value Object tổng quát mang `currency` và kiểm tra sự tương thích khi cộng/trừ; tỷ giá và thời điểm tỷ giá thuộc chính sách chuyển đổi riêng.

### 10.6. Gán cùng phép toán cho mọi chính sách làm tròn

Làm tròn tiền lãi, thuế, phí, chiết khấu và chuyển đổi ngoại tệ có thể theo quy tắc khác nhau. Không nên hard-code một `round()` “dùng chung cho tất cả” khi chưa có yêu cầu. Ví dụ này cố ý dùng `percentFloor` để tên phương thức nói đúng quy tắc.

### 10.7. Biến Value Object thành dịch vụ truy cập dữ liệu

`MoneyVnd.loadExchangeRate()` hoặc `EmailAddress.sendVerificationMail()` làm Value Object biết về I/O. Nếu cần dữ liệu bên ngoài, use case gọi port lấy dữ liệu rồi truyền vào domain policy/Value Object để tính toán.

### 10.8. Dùng Value Object thay entity có danh tính

Hai đơn có cùng danh sách hàng và tổng tiền không phải cùng một đơn. Không so sánh entity theo mọi thuộc tính rồi quên `orderId`. Ngược lại, hai `MoneyVnd` cùng giá trị VND nên bằng nhau bất kể chúng được tạo ở đâu.

### 10.9. Quá nhiều wrapper không có quy tắc

Tạo một class cho mọi trường `name`, `description` hay `note` khi không có validation/phép toán có ý nghĩa sẽ làm mã rườm rà. Dùng Value Object khi **ngôn ngữ nghiệp vụ và bất biến** cần được mô hình hóa; không áp dụng theo chỉ tiêu số lớp.

### 10.10. Không nghĩ đến dữ liệu cũ và khả năng tương thích

Khi chuyển trường `price` từ `number` sang `MoneyVnd`, database hoặc API có thể đang chứa giá âm, dữ liệu thập phân, chuỗi có dấu phẩy hoặc số lớn. Adapter cần chiến lược migration, báo lỗi hoặc kiểm tra dữ liệu lịch sử. Không nên âm thầm ép những bản ghi không hợp lệ qua constructor để “cho chạy”.

## 11. Refactor từ primitive sang Value Object theo từng bước

Giả sử một ứng dụng đang tính tổng tiền ở nhiều controller:

~~~ts
const subtotal = request.body.items.reduce(
  (sum, line) => sum + line.price * line.quantity,
  0,
);
const discount = Math.floor(subtotal * 0.1);
const total = subtotal - discount;
~~~

Luồng cũ có ít nhất hai nguy cơ: giá do client gửi có thể không đáng tin cậy và việc giảm 10% có thể thiếu ngưỡng/trần. Một quy trình thay đổi có kiểm soát:

1. **Liệt kê ngữ nghĩa thật của các primitive:** giá thuộc tiền tệ nào, quantity có cho số thực không, discount biểu diễn bằng gì, cách làm tròn ra sao.
2. **Xác định chính sách đang bị sao chép:** giá lấy từ đâu, điều kiện GOLD, ngưỡng, trần, quyền đặt hàng và thời điểm lưu thành công.
3. **Tạo Value Object nhỏ trước:** `Quantity`, `DiscountRate`, `MoneyVnd` với factory, bất biến và unit test cho trường hợp biên.
4. **Chuyển công thức thành phép toán có tên:** `multiply`, `percentFloor`, `subtract` và một domain policy cho ngưỡng/trần.
5. **Đưa Value Object vào entity/use case:** input adapter vẫn parse JSON, application tạo VO sớm, domain không truyền giá trị không có ngữ nghĩa.
6. **Tách đọc giá và lưu đơn qua port:** giá phải đến từ danh mục tin cậy; SQL/HTTP adapter chịu trách nhiệm mapping.
7. **Thiết kế tương thích dữ liệu:** chuẩn hóa API/database khi cần; đảm bảo không mất chữ số khi serialize tiền.
8. **Kiểm tra end-to-end và xóa công thức cũ:** so sánh hành vi hợp lệ trước/sau, xử lý thay đổi nghiệp vụ có chủ đích, tránh hai nguồn sự thật.
9. **Thêm architecture test nếu hệ thống cần:** domain không import framework/ORM, adapter phụ thuộc vào interface phía trong.

Không cần viết lại toàn bộ domain trong một lần. Từ luồng có rủi ro cao hoặc hay thay đổi nhất, có thể dần đưa phép toán vào các Value Object và cập nhật caller theo từng use case.

## 12. Bài tập thực hành

### Bài tập A — Phát hiện nhầm đơn vị

Một hàm tính khoảng cách nhận `distance: number` và `speed: number`. Đôi khi `distance` là kilomet, đôi khi là mét, còn `speed` được gửi ở km/h.

**Yêu cầu:** đề xuất những Value Object nên có và phép toán tương ứng.

**Gợi ý:** `DistanceKm`, `SpeedKmPerHour` và `DurationHours` hoặc các Value Object đo lường có đơn vị rõ ràng. Định nghĩa `distance.divideBy(speed)` trả thời gian phù hợp. Nếu cần chuyển kilomet sang mét, viết phép chuyển đổi rõ; tránh nhân/chia số thô không mang đơn vị.

### Bài tập B — Thiết kế khoản tiền nhiều ngoại tệ

Ứng dụng nhận hai khoản tiền: 100.000 VND và 10 USD. Một lập trình viên viết `amount1 + amount2` vì cả hai là số.

**Yêu cầu:** mô tả Value Object và quy tắc cần có để phép cộng có ý nghĩa.

**Gợi ý:** tiền phải đi kèm đơn vị hoặc có kiểu VND/USD riêng. Phép cộng chỉ hợp lệ với cùng currency. Chuyển đổi cần tỷ giá, thời điểm, nguồn tỷ giá và quy tắc làm tròn; nên do use case/domain policy điều phối với dữ liệu từ rate port, không tự lấy tỷ giá trong `Money`.

### Bài tập C — Làm tròn chiết khấu

Với 3 sản phẩm đơn giá 199.999 VND, khách GOLD được giảm 10% và chưa chạm mức trần.

**Yêu cầu:** dùng `MoneyVnd`, `Quantity` và `DiscountRate` để tính tiền hàng, giảm giá và số phải trả.

**Gợi ý:** `subtotal = 199999 × 3 = 599997 VND`; giảm giá `floor(599997 × 1000 / 10000) = 59999 VND`; phải trả `539998 VND`. Hãy kiểm tra rằng phép toán không sửa giá trị ban đầu.

### Bài tập D — Chọn Value Object hay entity

Hai địa chỉ giao hàng có cùng nội dung nhưng được nhập trong hai lần đặt hàng khác nhau. Hai đơn hàng chứa các địa chỉ giống nhau cũng có tổng tiền giống nhau.

**Yêu cầu:** khi nào so sánh theo giá trị, khi nào so sánh theo danh tính?

**Gợi ý:** `ShippingAddress` có thể là Value Object nếu hệ thống chỉ quan tâm nội dung địa chỉ. Hai địa chỉ có cùng các trường được chuẩn hóa theo quy tắc đã định thì bằng nhau. `Order` là entity: hai đơn khác `orderId` vẫn khác nhau dù dữ liệu chứa bên trong giống hệt.

### Bài tập E — Ranh giới JSON và database

Hệ thống gửi số tiền `9_007_199_254_740_993 VND` từ domain ra JSON. Người phát triển đổi `bigint` thành `number` để gọi `JSON.stringify`.

**Yêu cầu:** nêu rủi ro và đề xuất cách serialize.

**Gợi ý:** giá trị này lớn hơn `Number.MAX_SAFE_INTEGER`; đổi sang `number` có thể làm mất độ chính xác. Dùng chuỗi số nguyên từ `toVndString()` trong output DTO và đọc lại qua factory kiểm tra định dạng. Integration test xác nhận round-trip qua database/API vẫn đúng.

### Bài tập F — Phân công trách nhiệm trong Clean Architecture

Use case tạo hóa đơn cần nhân `Quantity` với `UnitPrice`, áp dụng `TaxRate`, lưu hóa đơn và gửi email.

**Yêu cầu:** phân loại ai nên sở hữu phép nhân tiền, quy tắc thuế, điều phối và cơ chế gửi thư.

**Gợi ý:** phép toán nhân/làm tròn thuộc Value Object phù hợp; quy tắc áp dụng thuế thuộc entity/domain policy; use case quyết định trình tự và cam kết kết quả; output ports mô tả nhu cầu lưu/gửi; adapter hiện thực SQL/email; composition root lắp ghép dependency. Nếu gửi email sau lưu mà cần bảo đảm không thất lạc, hãy xét outbox/idempotency thay vì gọi trực tiếp từ Value Object.

## 13. Checklist review Value Object

- [ ] Tên kiểu mô tả một **khái niệm miền nghiệp vụ**, không chỉ tên primitive.
- [ ] Factory/constructor từ chối giá trị không hợp lệ, kể cả trường hợp biên.
- [ ] Dữ liệu bên trong không bị sửa qua setter hoặc aliasing; phép toán trả kết quả mới.
- [ ] So sánh theo **giá trị** được định nghĩa rõ, không dựa ngẫu nhiên vào reference equality.
- [ ] Phép toán đặt tên theo ngữ nghĩa; đơn vị, quy tắc làm tròn và khoảng giá trị được ghi rõ.
- [ ] Số tiền tránh mất chính xác; có chiến lược cho loại tiền, giá trị âm, số lớn và serialization.
- [ ] Value Object không truy vấn database, gọi HTTP, gửi email hoặc đọc framework state.
- [ ] Entity giữ bất biến/vòng đời của mình; domain policy giữ điều kiện giảm giá/thuế; use case điều phối.
- [ ] DTO có hợp đồng rõ, adapter map dữ liệu qua boundary không làm mất ý nghĩa.
- [ ] Unit test bao phủ input sai, phép toán, equality, bất biến và các mốc làm tròn.
- [ ] Integration test xác nhận database và giao thức bảo toàn giá trị khi lưu/truyền.
- [ ] Không tạo wrapper cho những primitive chưa có ý nghĩa hoặc quy tắc riêng.
- [ ] Phụ thuộc mã nguồn của domain/application vẫn hướng vào trong theo Dependency Rule.

## Kết luận

Value Object biến các giá trị nguyên thủy rời rạc thành **khái niệm nghiệp vụ có hợp đồng rõ ràng**. Nó giúp bắt lỗi sớm, đóng gói phép toán, bảo vệ bất biến và giảm việc lặp công thức trong controller, use case hoặc repository. Với ví dụ bán hàng, `MoneyVnd` chịu trách nhiệm tiền và phép toán chính xác, `Quantity` kiểm tra số lượng, `DiscountRate` định nghĩa tỷ lệ, còn `GoldDiscountPolicy` quyết định thời điểm áp dụng giảm giá.

Trong **Clean Architecture**, giá trị nguyên thủy vẫn có chỗ ở các giao thức và cơ sở dữ liệu, nhưng nên được chuyển đổi có chủ đích tại boundary. Entity dùng Value Object để giữ trạng thái hợp lệ; use case điều phối chính sách qua port; adapter xử lý công nghệ và composition root lắp ghép chúng. Nhờ vậy, hệ thống có thể thay đổi giao diện, database hoặc framework mà không phải viết lại những phép toán nghiệp vụ cốt lõi.
