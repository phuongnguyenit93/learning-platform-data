# Giảm phụ thuộc vào cây kế thừa và trạng thái ẩn

## 1. Mục tiêu: nhìn thấy dữ liệu, quy tắc và tác dụng phụ

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn bằng hợp đồng rõ ràng, các phép xử lý được diễn đạt qua đầu vào và đầu ra, còn việc thay đổi trạng thái được đặt tại những ranh giới có thể kiểm soát. Một lý do quan trọng để làm như vậy là giảm sự phụ thuộc vào **cây kế thừa phức tạp** và **trạng thái ẩn**.

Sau bài học, bạn có thể:

1. Nhận ra khi nào cây kế thừa khiến hành vi khó dự đoán hoặc khó thay đổi.
2. Phân biệt trạng thái tường minh với trạng thái được giấu trong đối tượng, biến toàn cục, singleton hay các phụ thuộc bên ngoài.
3. Chuyển một ví dụ có lớp cơ sở và lớp con sang mô hình dữ liệu có kiểu rõ, kết hợp với các hàm xử lý.
4. Biết khi nào dùng **composition**, **tagged union**, **hàm thuần**, hoặc vẫn giữ **interface và đa hình**.
5. Di chuyển thiết kế theo từng bước, kiểm thử hành vi và đánh giá chi phí hiệu năng.

Mục tiêu **không phải loại bỏ mọi class, kế thừa hay trạng thái**. Một lớp quản lý tài nguyên, kết nối hoặc thiết bị vẫn có thể là thiết kế phù hợp. Điều quan trọng là tránh để quy tắc nghiệp vụ phụ thuộc vô tình vào thứ tự gọi phương thức, chi tiết lớp cha hoặc biến đổi dữ liệu không được thể hiện trong hợp đồng.

## 2. Hai nguồn phụ thuộc cần nhận diện

### 2.1. Cây kế thừa lớn

Kế thừa diễn đạt quan hệ “là một loại” và tái sử dụng hành vi. Nó hữu ích khi các lớp con thực sự tuân thủ hợp đồng lớp cha. Vấn đề xuất hiện khi cây kế thừa trở thành cách chính để kết hợp nhiều quy tắc độc lập:

~~~text
ShippingQuote
├── DomesticQuote
│   ├── StandardDomesticQuote
│   └── ExpressDomesticQuote
│       └── InsuredExpressDomesticQuote
└── InternationalQuote
    ├── StandardInternationalQuote
    └── ExpressInternationalQuote
~~~

Nếu thêm ưu đãi thành viên, bảo hiểm, loại khách hàng hoặc chính sách theo khu vực, ta có thể phải tạo thêm nhiều lớp hoặc đưa nhiều điều kiện xuống lớp cha. Hai cách đều có nguy cơ làm tăng phụ thuộc:

- Để hiểu kết quả một phương thức, phải lần theo mã từ lớp con đến nhiều lớp cha.
- Ghi đè một phương thức có thể thay đổi tiền điều kiện, hậu điều kiện hoặc tác dụng phụ mà mã gọi không thấy.
- Kế thừa dùng để mô hình hóa các lựa chọn **độc lập** sẽ dẫn đến bùng nổ tổ hợp biến thể.
- Lớp con có thể phải biết các trường `protected` của lớp cha và phụ thuộc vào thứ tự khởi tạo.
- Một thay đổi nhỏ trong lớp cơ sở có thể ảnh hưởng hàng loạt lớp con mà không rõ phạm vi.

Kế thừa không tự động gây lỗi. Khi phân cấp có ý nghĩa ổn định, tuân thủ khả năng thay thế lớp cha và thực sự cần mở rộng hành vi, kế thừa vẫn có giá trị. Điều cần tránh là dùng nó để mã hóa mọi tổ hợp của những đặc tính không có quan hệ “là một loại”.

### 2.2. Trạng thái ẩn

Trạng thái ẩn là dữ liệu có thể ảnh hưởng đến kết quả nhưng không được thấy rõ từ đầu vào của thao tác:

| Nguồn trạng thái | Ví dụ | Vì sao khó dự đoán |
|---|---|---|
| Trường biến đổi bên trong đối tượng | `this.discountVnd` được cập nhật bởi một phương thức trước đó | Cùng một lời gọi phương thức có thể cho kết quả khác nhau do lịch sử gọi |
| Biến module, singleton | `currentPricingPolicy` bị thay bởi một tác vụ khác | Phép tính phụ thuộc vào trạng thái chia sẻ ngoài tham số |
| Thời gian, ngẫu nhiên, môi trường | `Date.now()`, bộ sinh số ngẫu nhiên, biến môi trường | Kiểm thử phải điều khiển hoặc giả lập nhiều nguồn không tường minh |
| I/O nằm sâu trong mô hình | Phương thức tự truy vấn database hoặc gọi API | Khó biết phép tính là đồng bộ hay có độ trễ/lỗi bên ngoài |
| Bộ nhớ chia sẻ có thể sửa | Hai thành phần giữ tham chiếu đến cùng mảng đối tượng | Một thành phần có thể thay đổi kết quả của thành phần kia |
| Trạng thái của tiến trình hoặc cache | Giá trị phụ thuộc cache đã nạp ở lượt trước | Kết quả khác nhau theo thứ tự xử lý hoặc môi trường chạy |

Trạng thái ẩn không chỉ tồn tại trong lập trình hướng đối tượng. Một hàm được gọi là “utility” nhưng đọc biến toàn cục cũng có cùng vấn đề. Tiêu chí đánh giá là **đầu vào, phụ thuộc và quyền thay đổi trạng thái có được biểu diễn rõ hay không**.

## 3. Ví dụ ban đầu: phí vận chuyển phụ thuộc lịch sử gọi

Giả sử hệ thống tính phí vận chuyển theo cân nặng. Thiết kế sau gộp dữ liệu và phép xử lý vào đối tượng:

~~~typescript
class ShippingQuote {
  protected discountVnd = 0;

  constructor(public readonly weightGrams: number) {}

  setDiscount(discountVnd: number): void {
    this.discountVnd = discountVnd;
  }

  calculateFeeVnd(): number {
    const base = Math.ceil(this.weightGrams / 1000) * 15_000;
    return base - this.discountVnd;
  }
}

class ExpressShippingQuote extends ShippingQuote {
  override calculateFeeVnd(): number {
    return super.calculateFeeVnd() + 30_000;
  }
}

const quote = new ExpressShippingQuote(1500);
const first = quote.calculateFeeVnd(); // 60_000
quote.setDiscount(10_000);
const second = quote.calculateFeeVnd(); // 50_000
~~~

Đây là ví dụ minh họa một thiết kế có vấn đề, chưa phải mã sản phẩm hoàn chỉnh: phương thức `setDiscount` còn thiếu kiểm tra đầu vào, và người gọi có thể đặt mức giảm vượt phí.

Để hiểu kết quả `calculateFeeVnd()`, người đọc phải biết:

1. `weightGrams` đã được thiết lập lúc khởi tạo.
2. `discountVnd` là trạng thái `protected` của lớp cha.
3. Một phương thức khác có thể đổi mức giảm trước khi tính phí.
4. Lớp con gọi `super.calculateFeeVnd()` rồi cộng phụ phí.

Hai lần gọi cùng một phương thức trên cùng một đối tượng cho kết quả khác nhau vì lịch sử thay đổi trạng thái. Khi thêm nhiều lớp con ghi đè và thêm quy tắc, hành vi sẽ càng khó lần theo.

Vấn đề chính không nằm ở từ khóa `class`, mà ở sự kết hợp của **dữ liệu thay đổi kín**, **hành vi phụ thuộc vào phân cấp lớp** và **đầu vào không đầy đủ trong chữ ký hàm**.

## 4. Bước chuyển đổi: biểu diễn dữ liệu và hợp đồng tường minh

Trước tiên, mô tả thông tin cần để tính phí dưới dạng dữ liệu. Khu vực giao hàng và loại dịch vụ là hai đặc tính độc lập; ta không cần tạo một lớp cho mỗi tổ hợp.

~~~typescript
type Zone = "inner" | "outer";
type ShippingMethod = "standard" | "express";

type ShippingRequest = Readonly<{
  weightGrams: number;
  zone: Zone;
  method: ShippingMethod;
  discountVnd: number;
}>;

type RateCard = Readonly<{
  basePerKgVnd: number;
  zoneSurchargeVnd: Readonly<Record<Zone, number>>;
  expressSurchargeVnd: number;
}>;

type QuoteResult =
  | Readonly<{
      ok: true;
      subtotalVnd: number;
      discountVnd: number;
      totalVnd: number;
    }>
  | Readonly<{
      ok: false;
      reason:
        | "INVALID_WEIGHT"
        | "INVALID_DISCOUNT"
        | "DISCOUNT_EXCEEDS_FEE"
        | "INVALID_RATE_OR_OVERFLOW";
    }>;

function calculateShippingQuote(
  request: ShippingRequest,
  rateCard: RateCard
): QuoteResult {
  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    return { ok: false, reason: "INVALID_WEIGHT" };
  }

  if (
    !Number.isSafeInteger(request.discountVnd) ||
    request.discountVnd < 0
  ) {
    return { ok: false, reason: "INVALID_DISCOUNT" };
  }

  const weightUnits = Math.ceil(request.weightGrams / 1000);
  const zoneFee = rateCard.zoneSurchargeVnd[request.zone];
  const expressFee =
    request.method === "express"
      ? rateCard.expressSurchargeVnd
      : 0;

  const subtotalVnd =
    weightUnits * rateCard.basePerKgVnd +
    zoneFee +
    expressFee;

  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    return { ok: false, reason: "INVALID_RATE_OR_OVERFLOW" };
  }

  if (request.discountVnd > subtotalVnd) {
    return { ok: false, reason: "DISCOUNT_EXCEEDS_FEE" };
  }

  return {
    ok: true,
    subtotalVnd,
    discountVnd: request.discountVnd,
    totalVnd: subtotalVnd - request.discountVnd,
  };
}
~~~

**Các giả định của ví dụ:** đơn giá, phụ phí và giảm giá dùng đồng Việt Nam biểu diễn bằng số nguyên; cân nặng được làm tròn lên mỗi 1.000 gram; mức phí trong `RateCard` đã được xác thực là số nguyên an toàn không âm tại ranh giới nạp cấu hình; `zone` và `method` phải được xác thực khi dữ liệu đến từ JSON hoặc hệ thống bên ngoài. Thẻ kiểu TypeScript không thay thế kiểm tra dữ liệu lúc chạy. Trong hệ thống có quy tắc làm tròn hoặc tiền tệ khác, phải ghi rõ đơn vị và chính sách tính tiền tương ứng.

Lợi ích của biểu diễn này:

- Chữ ký hàm cho thấy **dữ liệu yêu cầu** và **chính sách tính giá** đều là đầu vào.
- Tính phí không phụ thuộc vào việc ai gọi `setDiscount` trước đó.
- Khu vực và phương thức giao hàng được **kết hợp bằng dữ liệu** thay vì bằng lớp con.
- Kết quả lỗi là một phần của hợp đồng; người gọi có thể xử lý theo `ok` và `reason`.
- Có thể đưa cùng dữ liệu vào hàm trong kiểm thử, xử lý hàng loạt hoặc công cụ mô phỏng.

Với đầu vào và chính sách hợp lệ, hàm không có tác dụng phụ và trả cùng kết quả cho cùng đầu vào. Tính chất này thường được gọi là **hàm thuần (pure function)**. Đổi tên hàm thành `calculate` không biến nó thành hàm thuần nếu bên trong vẫn đọc một singleton hoặc ghi vào đối tượng.

### Kiểm thử bằng bảng ví dụ

Giả sử chính sách là:

~~~typescript
const rates: RateCard = {
  basePerKgVnd: 15_000,
  zoneSurchargeVnd: { inner: 0, outer: 8_000 },
  expressSurchargeVnd: 30_000,
};
~~~

| Đầu vào | Kết quả mong đợi |
|---|---|
| 1.500 g, vùng inner, standard, giảm 0 | `subtotalVnd = 30_000`, `totalVnd = 30_000` |
| 1.500 g, vùng inner, express, giảm 10.000 | `subtotalVnd = 60_000`, `totalVnd = 50_000` |
| 1.500 g, vùng outer, express, giảm 0 | `totalVnd = 68_000` |
| Cân nặng bằng 0 | Lỗi `INVALID_WEIGHT` |
| Mức giảm âm | Lỗi `INVALID_DISCOUNT` |
| Mức giảm lớn hơn phí trước giảm | Lỗi `DISCOUNT_EXCEEDS_FEE` |

Các trường hợp nằm cạnh nhau dễ so sánh, không cần tạo đối tượng, gọi setter hoặc khởi động cơ sở dữ liệu. Một điểm kiểm thử quan trọng khác là gọi hàm hai lần với cùng đầu vào và xác minh kết quả không thay đổi.

## 5. Tách phép tính khỏi I/O và quyền thay đổi trạng thái

Trong ứng dụng thực tế, dữ liệu phải được lấy từ API, file hoặc database; kết quả đôi khi phải được lưu. Ta không thể xóa bỏ trạng thái của thế giới bên ngoài, nhưng có thể giữ ranh giới rõ:

~~~text
  API / database / file
           |
           v
  Đọc + xác thực đầu vào
           |
           v
  ShippingRequest + RateCard
           |
           v
  calculateShippingQuote(...)
           |
           v
  QuoteResult / quy tắc lỗi
           |
           v
   Ghi kết quả / phản hồi
~~~

Một lớp điều phối mỏng hoặc một hàm ứng dụng có thể xử lý I/O:

~~~typescript
interface ShippingRepository {
  readRequest(id: string): Promise<ShippingRequest>;
  saveQuote(id: string, result: Extract<QuoteResult, { ok: true }>): Promise<void>;
}

interface RateProvider {
  loadRates(): Promise<RateCard>;
}

async function calculateAndSaveQuote(
  requestId: string,
  shippingRepo: ShippingRepository,
  rateProvider: RateProvider
): Promise<QuoteResult> {
  const [request, rates] = await Promise.all([
    shippingRepo.readRequest(requestId),
    rateProvider.loadRates(),
  ]);

  const result = calculateShippingQuote(request, rates);
  if (result.ok) {
    await shippingRepo.saveQuote(requestId, result);
  }
  return result;
}
~~~

Trong ví dụ này, `readRequest` và `loadRates` phải xác thực dữ liệu ở biên trước khi trả về các kiểu đã khai báo. `saveQuote` là tác dụng phụ tường minh. Với sản phẩm thật, cần cân nhắc thêm cách xác định **phiên bản bảng giá**, bảo đảm giá được tính từ bản ghi nào, đồng thời và xử lý khi lưu thất bại; tính thuần của hàm báo giá **không tự tạo tính nguyên tử** cho thao tác lưu.

Phụ thuộc I/O được truyền qua tham số để có thể dùng bản thay thế trong kiểm thử. Việc khai báo `interface` ở đây không mâu thuẫn với tư duy hướng dữ liệu: interface mô tả hợp đồng tương tác ở ranh giới, còn phép tính nghiệp vụ vẫn dựa trên dữ liệu tường minh.

### Trạng thái cần thay đổi thì sao?

Ta có thể quản lý trạng thái ứng dụng bằng một phép chuyển đổi:

~~~typescript
type QuoteState = Readonly<{
  lastRequestId: string | null;
  successfulCount: number;
}>;

type QuoteEvent =
  | Readonly<{ kind: "quote-saved"; requestId: string }>
  | Readonly<{ kind: "quote-failed" }>;

function evolveQuoteState(
  current: QuoteState,
  event: QuoteEvent
): QuoteState {
  if (event.kind === "quote-saved") {
    return {
      lastRequestId: event.requestId,
      successfulCount: current.successfulCount + 1,
    };
  }
  return current;
}
~~~

Hàm này trả **trạng thái kế tiếp** thay vì sửa dữ liệu đầu vào. Để đảm bảo số đếm chính xác trong môi trường nhiều tiến trình, tầng lưu trữ vẫn phải giải quyết cập nhật cạnh tranh, ghi lặp và sự kiện trùng. Đây là cách tách **quy tắc chuyển trạng thái** khỏi **cơ chế duy trì trạng thái**.

## 6. Chọn composition, tagged union hay đa hình?

Không nên chuyển tất cả cây kế thừa thành một cấu trúc khổng lồ chứa hàng chục cờ boolean. Hãy xem bản chất của từng chiều thay đổi.

### 6.1. Composition: kết hợp các đặc tính độc lập

Nếu vùng giao hàng, mức ưu tiên và bảo hiểm độc lập về nghiệp vụ, biểu diễn chúng thành dữ liệu hoặc những phép tính nhỏ rồi kết hợp theo quy tắc rõ ràng:

~~~typescript
type ShippingOptions = Readonly<{
  express: boolean;
  insured: boolean;
  weekendDelivery: boolean;
}>;

function addServiceFees(
  baseVnd: number,
  options: ShippingOptions,
  expressFeeVnd: number,
  insuranceFeeVnd: number,
  weekendFeeVnd: number
): number {
  return (
    baseVnd +
    (options.express ? expressFeeVnd : 0) +
    (options.insured ? insuranceFeeVnd : 0) +
    (options.weekendDelivery ? weekendFeeVnd : 0)
  );
}
~~~

Đây là phép cộng phí minh họa, chưa bao gồm kiểm tra giá trị hay ràng buộc nghiệp vụ. Nếu “giao cuối tuần” không khả dụng tại một khu vực, cần mô tả ràng buộc đó trong hợp đồng xác thực. **Composition** giúp tách những chiều độc lập mà không cần tạo một lớp cho mỗi tổ hợp.

### 6.2. Tagged union: các biến thể khác hình dạng dữ liệu

Khi mỗi biến thể cần trường khác nhau, dùng một trường phân biệt có thể giúp trình biên dịch kiểm tra các nhánh:

~~~typescript
type DeliveryDestination =
  | Readonly<{ kind: "domestic"; provinceCode: string }>
  | Readonly<{
      kind: "international";
      countryCode: string;
      customsDeclarationId: string;
    }>;

function destinationLabel(d: DeliveryDestination): string {
  switch (d.kind) {
    case "domestic":
      return "Tỉnh: " + d.provinceCode;
    case "international":
      return "Nước: " + d.countryCode;
    default: {
      const unreachable: never = d;
      return unreachable;
    }
  }
}
~~~

Ở đây, một đơn nội địa không bị buộc có `customsDeclarationId`; một đơn quốc tế phải cung cấp trường này trong kiểu dữ liệu. Nhánh `never` giúp phát hiện khi mã chưa xử lý đầy đủ một biến thể mới trong lúc biên dịch. Khi đọc JSON từ bên ngoài, vẫn cần kiểm tra kiểu và thuộc tính thực tế trước khi coi dữ liệu là `DeliveryDestination`.

**Giới hạn:** tagged union hữu ích khi tập biến thể tương đối được kiểm soát bởi module. Nếu bên thứ ba cần tự bổ sung hành vi mới mà không sửa mã trung tâm, cơ chế đa hình hoặc registry chiến lược có thể linh hoạt hơn.

### 6.3. Đa hình và interface: hành vi thực sự cần mở rộng

Một giao diện `PaymentGateway` với các triển khai Stripe, cổng thanh toán nội bộ hoặc cổng giả lập trong test thường hợp lý. Các lớp có thể quản lý xác thực, vòng đời kết nối, retry và giao thức bên ngoài. Câu hỏi cốt lõi là:

- Dữ liệu và biến thể có phải **một tập được biết trước** không? Cân nhắc union và các hàm xử lý.
- Những yếu tố độc lập có được **kết hợp** với nhau không? Cân nhắc composition.
- Có nhiều **triển khai hành vi có vòng đời, I/O hoặc plugin** không? Interface/đa hình có thể hữu ích.
- Mọi lớp con có thật sự thay thế được lớp cha mà không phá điều kiện đầu vào và kết quả cam kết không? Nếu không, cần xem lại kế thừa.

Tư duy hướng dữ liệu đánh giá **tính tường minh của hợp đồng**, không chấm điểm thiết kế theo số lượng từ khóa `class` còn lại.

## 7. Bóc tách trạng thái ẩn trong một hệ thống đang chạy

Khi gặp hàm có kết quả khó dự đoán, đừng chỉ nhìn chữ ký. Hãy lần theo những gì hàm đọc và viết:

| Dấu hiệu | Câu hỏi kiểm tra | Hướng làm rõ |
|---|---|---|
| `this.*` thay đổi ở nhiều phương thức | Lịch sử gọi nào ảnh hưởng kết quả? | Truyền trạng thái hiện tại và trả trạng thái mới; hoặc thu hẹp quyền ghi |
| `static mutable`, biến module | Ai được phép thay giá trị? | Truyền cấu hình/snapshot qua tham số hoặc quản lý ownership rõ ràng |
| Gọi đồng hồ, random ở sâu trong hàm | Kết quả phụ thuộc thời điểm nào? | Truyền `now`, seed hoặc dịch vụ đồng hồ ở ranh giới |
| Đọc DB bên trong phép tính | Có thể tách bước đọc và tính không? | Đọc ở adapter, gọi hàm xử lý với dữ liệu đã xác thực |
| Có nhiều listener cùng sửa bản ghi | Ai có quyền thay đổi dữ liệu? | Thiết kế owner, giao thức thông điệp hoặc vùng cập nhật có kiểm soát |
| Lớp con ghi đè phương thức lớp cha | Có đổi quy tắc hoặc tác dụng phụ không? | Đưa quyết định vào dữ liệu và hàm riêng, hoặc chuẩn hóa hợp đồng đa hình |

Ví dụ một quy tắc hết hạn viết như sau khó kiểm thử:

~~~typescript
// Khó tái lập vì phụ thuộc vào thời gian hệ thống.
function isExpiredImplicit(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

// Đầu vào đầy đủ, dễ kiểm tra trường hợp biên.
function isExpired(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}
~~~

Phía ứng dụng vẫn cần đọc đồng hồ, nhưng đọc một lần tại ranh giới rồi truyền giá trị vào nhiều phép tính sẽ giúp kết quả của một lượt xử lý nhất quán hơn. Nếu các hệ thống phân tán dùng đồng hồ khác nhau, còn phải xác định thời gian nguồn chuẩn và mức sai lệch chấp nhận được.

## 8. Lộ trình chuyển đổi từ thiết kế hiện có

Việc chuyển đổi nên bắt đầu ở một luồng có yêu cầu rõ và kiểm thử được. Không cần xóa cả cây lớp trong một lần.

**Bước 1 — Chọn một hành vi dễ quan sát.** Chẳng hạn `calculateFeeVnd()`. Ghi vài trường hợp đầu vào và đầu ra đang được sản phẩm chấp nhận, kể cả trường hợp lỗi.

**Bước 2 — Vẽ phụ thuộc.** Liệt kê các trường lớp cha/lớp con được đọc, trạng thái thay đổi, dịch vụ ngoài, thời gian, cache và điều kiện ảnh hưởng kết quả.

**Bước 3 — Tạo mô hình dữ liệu logic.** Định nghĩa đơn vị (gram, VND), miền giá trị, trạng thái và chính sách. Phân biệt thông tin nguồn với giá trị có thể tính lại.

**Bước 4 — Trích xuất phép tính.** Viết hàm nhận đủ đầu vào, trả kết quả hoặc lỗi. Khi có phép tính mới, tạo phép so sánh kết quả với hành vi cũ bằng những ví dụ đã ghi.

**Bước 5 — Cô lập I/O và quyền sửa.** Giữ adapter đọc dữ liệu và ghi kết quả ở bên ngoài. Nếu cần trạng thái thay đổi, xác định nơi sở hữu và thời điểm cập nhật.

**Bước 6 — Đổi từng điểm gọi.** Có thể giữ lớp cũ như adapter tạm thời: lớp chuyển dữ liệu sang hàm mới và trả kết quả; khi các điểm gọi đã chuyển, loại bỏ đường triển khai cũ.

**Bước 7 — Đo tác động và dọn dẹp.** Kiểm tra số lượng đối tượng cấp phát, độ trễ và các trường hợp cạnh tranh nếu có. Xóa phương thức/field không còn sử dụng, tránh để hai nguồn quy tắc song song.

### Cách kiểm chứng phù hợp

| Loại kiểm tra | Điều cần chứng minh |
|---|---|
| Kiểm thử ví dụ (example-based) | Giá, quy tắc giảm giá và trường hợp biên khớp hợp đồng |
| Kiểm thử tính chất (property-based) | Phí không âm, giảm giá hợp lệ không làm tổng tăng; cùng đầu vào cho cùng kết quả |
| Kiểm thử tương thích hành vi | Với dữ liệu đầu vào đã được xác định, hàm mới và hệ thống cũ cho kết quả tương đương, trừ thay đổi nghiệp vụ có chủ đích |
| Kiểm thử tích hợp | Đọc cấu hình, xác thực dữ liệu, ghi quote và xử lý lỗi I/O đúng |
| Kiểm thử cạnh tranh | Hai yêu cầu cùng ghi không làm mất cập nhật hay sử dụng chính sách giá sai |
| Đo hiệu năng | Độ trễ đầu cuối, lượng cấp phát và bộ nhớ còn phù hợp workload |

Đừng viết kiểm thử chỉ để khớp cấu trúc hàm. Hãy kiểm thử **hợp đồng nghiệp vụ** và những tác dụng phụ thực sự cần đảm bảo.

## 9. Cân nhắc hiệu năng và thiết kế bộ nhớ

Tách dữ liệu khỏi phép xử lý cũng chuẩn bị cho các kỹ thuật tối ưu hướng dữ liệu ở cấp bộ nhớ:

- Khi dữ liệu được biểu diễn thành các bản ghi thuần, ta dễ kiểm tra **trường nào được đọc, trường nào được ghi** và tần suất truy cập.
- Khi xử lý tập dữ liệu lớn, có thể thay biểu diễn các đối tượng nằm rải rác trong heap bằng mảng hoặc cấu trúc theo cột (SoA) nếu đo cho thấy có lợi về tính cục bộ.
- Các phép biến đổi độc lập thuận lợi hơn cho **xử lý theo lô (batch)**, có thể hỗ trợ vector hóa/SIMD hoặc phân chia công việc.
- ECS có thể phù hợp khi nhiều thực thể được xử lý theo từng tập component, nhưng không bắt buộc cho nghiệp vụ tính giá hay CRUD thông thường.

Tuy nhiên, hàm trả dữ liệu mới có thể tạo thêm cấp phát và sao chép. Các vòng lặp nhạy cảm độ trễ đôi khi cần cập nhật tại chỗ trong một vùng có quyền sở hữu rõ ràng. Đồng thời, đưa mọi phép xử lý vào một `switch` lớn hoặc truy cập map động cũng có thể làm mã khó đọc và có chi phí runtime.

**Quy tắc thực tế:** tách hợp đồng nghiệp vụ trước; chọn cách bố trí và cập nhật dữ liệu dựa trên workload đã đo. Đừng kết luận mô hình dữ liệu tường minh hay hàm thuần luôn nhanh hơn đa hình. Độ trễ còn phụ thuộc vào runtime, GC, CPU cache, cách triển khai và I/O.

## 10. Những sai lầm thường gặp khi bỏ bớt kế thừa

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Thay cả cây lớp bằng một struct có nhiều cờ | Dễ tạo tổ hợp trạng thái không hợp lệ | Dùng union cho biến thể loại trừ nhau; kiểm tra ràng buộc giữa các cờ |
| Chuyển hết logic vào một hàm `switch` dài hàng nghìn dòng | Vi phạm tính cục bộ về tri thức và khó bảo trì | Tách các phép biến đổi nhỏ theo quy tắc; giữ bộ điều phối đơn giản |
| Chuyển field từ class sang biến toàn cục | Trạng thái vẫn ẩn và chia sẻ | Truyền dữ liệu và chính sách qua tham số, quản lý ownership |
| Gọi hàm là “thuần” nhưng nó sửa mảng đầu vào | Người gọi bị tác dụng phụ bất ngờ | Sao chép có mục đích hoặc ghi rõ hợp đồng cập nhật tại chỗ |
| Bất biến bằng cách sao chép mọi thứ | Chi phí CPU, bộ nhớ và GC có thể lớn | Dùng structural sharing, batch hoặc vùng đột biến được kiểm soát |
| Bỏ interface I/O chỉ vì muốn “không OOP” | Adapter và test trở nên khó thay thế | Giữ interface có mục đích cho ranh giới giao tiếp |
| Giữ hai nơi tính giá trong quá trình chuyển đổi quá lâu | Quy tắc bị lệch giữa phiên bản cũ và mới | Đo đối chiếu, chuyển dần điểm gọi, gỡ bỏ một nơi khi đã an toàn |
| Tin rằng kiểu TypeScript ngăn dữ liệu JSON sai | Lỗi dữ liệu có thể lọt vào tính toán | Xác thực runtime ở đầu vào và lúc nạp cấu hình |

## 11. Thực hành có hướng dẫn

### Bài tập 1 — Phát hiện trạng thái ẩn

Cho một lớp `ShoppingCart` có `items` và `discountCode` dạng mutable, phương thức `addItem()`, `applyCoupon()` và `total()`. Hãy liệt kê tất cả dữ liệu ảnh hưởng `total()`, xác định lời gọi nào làm thay đổi kết quả và viết lại chữ ký của một hàm tính tổng với đầu vào tường minh.

**Tiêu chí đạt:** có thể tính lại tổng tiền chỉ từ bản ghi giỏ hàng, chính sách giá và thông tin giảm giá đã xác thực; không phụ thuộc thứ tự gọi setter.

### Bài tập 2 — Chọn mô hình thay cho cây kế thừa

Một hệ thống có các lớp `StandardTicket`, `VIPTicket`, `OnlineTicket`, `VIPOnlineTicket`, `RefundableVIPOnlineTicket`. Hãy phân biệt “hạng vé”, “kênh phát hành” và “khả năng hoàn tiền”. Xác định chiều nào độc lập, chiều nào có điều kiện ràng buộc, và đề xuất mô hình dữ liệu tránh tạo một lớp cho mỗi tổ hợp.

**Tiêu chí đạt:** không tạo tổ hợp vé không hợp lệ; giải thích được tại sao dùng composition hay union cho từng chiều.

### Bài tập 3 — Cắt I/O ra khỏi nghiệp vụ

Hãy lấy một phương thức tự đọc thời gian hiện tại, truy vấn database và quyết định một đăng ký còn hiệu lực không. Viết lại thành hàm `isRegistrationActive(registration, nowMs)` và một hàm ứng dụng thực hiện I/O. Kiểm thử trường hợp trước, đúng và sau thời điểm hết hạn.

**Tiêu chí đạt:** kiểm thử quy tắc không cần đồng hồ hệ thống hay database, còn lớp điều phối có thể báo lỗi khi đọc dữ liệu thất bại.

### Bài tập 4 — So sánh trước và sau

Đối với chức năng tính phí trong bài, bổ sung quy tắc phụ phí cuối tuần. Hãy triển khai cùng quy tắc bằng mô hình kế thừa và bằng mô hình dữ liệu tường minh. So sánh số vị trí phải sửa, trường hợp kiểm thử mới, tính dễ quan sát và số lượng cấp phát khi chạy trên dữ liệu đại diện.

**Tiêu chí đạt:** nhận xét dựa trên bằng chứng về độ dễ hiểu và số đo; không mặc định phương án nào nhanh hơn.

## 12. Checklist tự đánh giá

- [ ] Tên, đơn vị và miền giá trị của dữ liệu được mô tả rõ trong hợp đồng.
- [ ] Người đọc có thể xác định dữ liệu nào ảnh hưởng một kết quả mà không cần lần theo nhiều setter.
- [ ] Các phụ thuộc như giá cấu hình, thời gian và dữ liệu từ database được truyền/đọc tại ranh giới rõ.
- [ ] Quy tắc xử lý có thể kiểm thử độc lập khỏi I/O ở những phần phù hợp.
- [ ] Những chiều thay đổi độc lập không bị ép thành một cây kế thừa nhiều tổ hợp.
- [ ] Union hoặc cấu trúc dữ liệu không cho phép tạo trạng thái nghiệp vụ vô nghĩa mà không được kiểm tra.
- [ ] Ownership và nơi được phép thay đổi trạng thái được xác định.
- [ ] Những nơi còn sử dụng interface/đa hình có lý do kỹ thuật hoặc nghiệp vụ rõ.
- [ ] Nếu tối ưu hiệu năng, đã đo tải và kiểm tra kết quả trước/sau thay đổi.

## Kết luận

**Giảm phụ thuộc vào cây kế thừa và trạng thái ẩn** nghĩa là làm cho dữ liệu, quy tắc và tác dụng phụ trở nên dễ nhìn thấy và dễ kiểm chứng. Hãy bắt đầu từ một hành vi cụ thể, xác định mọi thông tin ảnh hưởng kết quả, biểu diễn chúng thành hợp đồng dữ liệu, trích xuất phép tính và cô lập I/O. Dùng composition cho các đặc tính độc lập, tagged union cho biến thể khác hình dạng và giữ đa hình khi thật sự cần mở rộng hành vi hoặc quản lý tài nguyên. Thiết kế tốt không được đo bằng việc loại bỏ hết đối tượng, mà bằng khả năng hiểu, kiểm thử, thay đổi và đo lường hệ thống với chi phí hợp lý.
