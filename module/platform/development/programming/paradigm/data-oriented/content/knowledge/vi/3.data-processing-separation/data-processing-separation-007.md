# Phối hợp hàm và đối tượng mà vẫn giữ ranh giới dữ liệu rõ

Trong **Data-Oriented Programming (DOP)**, tách dữ liệu khỏi xử lý không có nghĩa là một chương trình không được sử dụng lớp (*class*) hay đối tượng (*object*). Nhiều ứng dụng vẫn cần đối tượng để quản lý kết nối cơ sở dữ liệu, cấu hình, bộ nhớ đệm, vòng đời dịch vụ và giao tiếp với các hệ thống bên ngoài. Vấn đề quan trọng là **đối tượng chịu trách nhiệm gì, hàm xử lý nhận dữ liệu nào, và ranh giới giữa hai phần có thể kiểm tra được hay không**.

Một cách phối hợp thực dụng là:

- **Dữ liệu nghiệp vụ:** các giá trị có cấu trúc, biểu diễn hợp đồng đầu vào và đầu ra bằng bản ghi, danh sách hoặc cấu trúc phù hợp.
- **Hàm xử lý:** nhận dữ liệu và tham số tường minh, tính toán hoặc biến đổi rồi trả về dữ liệu mới; ưu tiên không phụ thuộc trạng thái bên ngoài.
- **Đối tượng điều phối và đối tượng tích hợp:** quản lý tài nguyên, gọi dịch vụ, đọc/ghi dữ liệu, thực hiện tác dụng phụ và quyết định khi nào gọi hàm xử lý.

Bài học thuộc chương **Tách dữ liệu và xử lý** của module `DATA_ORIENTED_PROGRAMMING`: trọng tâm là giữ hợp đồng và luồng dữ liệu minh bạch, giảm trạng thái biến đổi khó kiểm soát, đồng thời vẫn có chỗ cho bố trí bộ nhớ, xử lý theo lô, ECS và SIMD khi bài toán thực sự cần.

## 1. Nhìn từ trách nhiệm thay vì lựa chọn “hàm hay đối tượng”

Hãy xét yêu cầu: “Khi nhận đơn hàng, lấy giá sản phẩm hiện hành, tính tổng tiền và lưu hóa đơn.” Có ba nhóm việc khác nhau:

1. **Đọc thông tin từ bên ngoài:** nhận yêu cầu HTTP, tải bảng giá từ hệ thống lưu trữ.
2. **Tính theo quy tắc nghiệp vụ:** số lượng nhân đơn giá, kiểm tra giới hạn số tiền, cộng tổng.
3. **Thực hiện tác dụng phụ:** ghi hóa đơn, phát sự kiện hoặc phản hồi cho người gọi.

Nếu mọi việc nằm trong `Order.calculateAndSave()` và đối tượng `Order` tự truy cập cơ sở dữ liệu, sửa thuộc tính, tra giá rồi ghi kết quả, việc kiểm thử công thức sẽ phụ thuộc vào cả hệ thống lưu trữ và trạng thái đối tượng. Một thay đổi về kết nối có thể ảnh hưởng đến phần tính toán vốn không cần biết kết nối đó tồn tại.

Ta có thể đặt ranh giới như sau:

```mermaid
flowchart TD
    A[HTTP / CLI / tác vụ nền] --> C[Đối tượng CheckoutService]
    C --> B[Hàm parseCheckout: xác thực dữ liệu đầu vào]
    B -->|Command hoặc lỗi| C
    C --> D[CatalogPort: lấy ảnh chụp bảng giá]
    D --> C
    C --> E[Hàm calculateReceipt]
    E -->|Kết quả hoặc lỗi nghiệp vụ| C
    C --> F[ReceiptStore: ghi hóa đơn]
    F --> C
    C --> G[Kết quả trả về]
```

Sơ đồ này không yêu cầu mọi đối tượng đều không có trạng thái. Ví dụ `CheckoutService` có thể giữ các dependency, một adapter có thể giữ pool kết nối. Điều cần bảo vệ là **hàm tính hóa đơn không bí mật đọc biến toàn cục, gọi cơ sở dữ liệu hoặc sửa một đơn hàng đang được nhiều nơi chia sẻ**.

## 2. Phân vai cụ thể: dữ liệu, hàm và đối tượng

| Thành phần | Trách nhiệm phù hợp | Dữ liệu đi qua ranh giới | Dấu hiệu ranh giới bị mờ |
| --- | --- | --- | --- |
| Bản ghi dữ liệu (DTO/value) | Diễn tả đầu vào, đầu ra, mã lỗi và bất biến | Trường, kiểu, đơn vị, danh sách | Đối tượng dữ liệu tự mở kết nối, gọi API hoặc ghi cơ sở dữ liệu. |
| Hàm xử lý nghiệp vụ | Kiểm tra quy tắc, tính toán, lọc, tổng hợp, chuyển đổi | Đầu vào và dependency dạng **giá trị** được truyền tường minh | Hàm truy cập singleton, thời gian hệ thống hoặc cấu hình ẩn để tính kết quả. |
| Đối tượng điều phối (*service*) | Chỉ huy thứ tự bước, tạo snapshot, gọi hàm và quản lý kết quả | Command → dữ liệu tham chiếu → receipt | Mọi công thức nghiệp vụ và trạng thái tạm bị dồn vào nhiều thuộc tính mutable. |
| Adapter I/O | Đọc/ghi, phân trang, retry, cache, chuyển giao thức | Dữ liệu từ HTTP/DB → giá trị theo hợp đồng | Trả về bản ghi database hoặc entity ORM còn sống để domain sửa trực tiếp. |
| Đối tượng quản lý tài nguyên | Quản lý vòng đời socket, transaction, pool, buffer | Handle và thao tác được giới hạn | Đối tượng trở thành nơi giữ cả trạng thái nghiệp vụ lẫn logic tính toán. |

Sự phân chia này dựa vào **mức độ phụ thuộc và quyền sở hữu dữ liệu**, không dựa vào cú pháp. Một phương thức của đối tượng bất biến cũng có thể là phép tính dễ hiểu; một hàm tự do vẫn có thể gây tác dụng phụ nếu đọc/ghi trạng thái toàn cục. Không nên coi `class` mặc nhiên là sai hay `function` mặc nhiên là thuần.

### Hợp đồng cần công khai những gì?

Với mỗi ranh giới, mô tả ít nhất:

- **Kiểu và ý nghĩa:** dữ liệu có những trường nào, dùng đơn vị gì (đồng Việt Nam, mili giây, mét, v.v.).
- **Tính hợp lệ:** giá trị nào được phép, có cho phép thiếu, rỗng, trùng hoặc vượt giới hạn không.
- **Quyền sở hữu:** ai được thay đổi dữ liệu; bên nhận có được giữ tham chiếu sau lời gọi không.
- **Tính ổn định:** dữ liệu có là snapshot tại một thời điểm hay có thể thay đổi trong lúc tính.
- **Lỗi và tác dụng phụ:** lỗi nghiệp vụ biểu diễn thế nào; bước nào có thể truy cập mạng, ghi dữ liệu hoặc phát sự kiện.
- **Thứ tự và tính lặp lại:** đầu ra có phụ thuộc thứ tự đầu vào không; gọi lại với cùng dữ liệu có tạo cùng kết quả không.

Khi hợp đồng rõ, ta có thể thay lớp adapter, thay cách lưu dữ liệu hoặc thay thuật toán mà không bắt những phần còn lại đoán cách đối tượng hoạt động từ bên trong.

## 3. Ví dụ xuyên suốt: tính và lưu hóa đơn

Giả sử mỗi đơn hàng gồm mã đơn và các dòng `{ sku, quantity }`. Đơn giá được lấy từ một nguồn tin cậy, không lấy từ dữ liệu khách hàng gửi. Tiền tính bằng số nguyên **VND**, không có thuế hoặc phí vận chuyển trong phạm vi ví dụ.

Để tránh tính sai khi dùng kiểu `number` của JavaScript, hợp đồng yêu cầu mọi đơn giá, thành tiền và tổng tiền đều là số nguyên an toàn; nếu vượt giới hạn, hàm trả lỗi. Giá được hiểu là snapshot ổn định trong một lần tính đơn.

### 3.1. Định nghĩa cấu trúc dữ liệu

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CheckoutCommand = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

type ReceiptLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;

type Receipt = Readonly<{
  orderId: string;
  lines: readonly ReceiptLine[];
  totalVnd: number;
}>;

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

const fail = (error: string): Result<never> => ({ ok: false, error });
```

Các kiểu `Readonly` và `readonly` cho biết ý định không sửa dữ liệu đã nhận. Nhưng chúng là ràng buộc ở mức TypeScript, **không phải cơ chế đóng băng sâu ở runtime**. Nếu một mảng hoặc `Map` vẫn được nơi khác giữ và sửa, hàm có thể thấy dữ liệu thay đổi. Ranh giới thực tế cần thêm quy ước về **snapshot, sao chép hoặc chuyển giao quyền sở hữu**.

### 3.2. Xác thực dữ liệu ngoài tại ranh giới

Dữ liệu từ JSON có kiểu thực tế là `unknown`. Cần kiểm tra cấu trúc trước khi đưa vào hàm nghiệp vụ; việc ép `as CheckoutCommand` không tự kiểm tra giá trị lúc chạy.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseCheckout(raw: unknown): Result<CheckoutCommand> {
  if (!isRecord(raw)) return fail("Đơn hàng phải là một bản ghi");
  if (typeof raw.orderId !== "string" || raw.orderId.trim() === "") {
    return fail("orderId phải là chuỗi không rỗng");
  }
  if (!Array.isArray(raw.lines) || raw.lines.length === 0) {
    return fail("lines phải là danh sách có ít nhất một dòng");
  }

  const lines: OrderLine[] = [];
  for (let index = 0; index < raw.lines.length; index++) {
    const row: unknown = raw.lines[index];
    if (!isRecord(row)) return fail(`lines[${index}] không hợp lệ`);
    if (typeof row.sku !== "string" || row.sku.trim() === "") {
      return fail(`lines[${index}].sku phải là chuỗi không rỗng`);
    }
    if (typeof row.quantity !== "number" ||
        !Number.isSafeInteger(row.quantity) || row.quantity <= 0) {
      return fail(`lines[${index}].quantity phải là số nguyên dương`);
    }
    lines.push({ sku: row.sku, quantity: row.quantity });
  }

  // Tạo dữ liệu mới, không giữ tham chiếu tới mảng do bên ngoài gửi.
  return { ok: true, value: { orderId: raw.orderId, lines } };
}
```

Hàm giải mã **không gọi cơ sở dữ liệu** và không tự sửa payload. Nó kiểm tra rồi tạo một cấu trúc dữ liệu mới. Ở hệ thống thực, có thể dùng thư viện kiểm tra schema, nhưng vẫn cần xác định cùng các ràng buộc nghiệp vụ và thông báo lỗi phù hợp.

### 3.3. Đặt phép tính trong hàm xử lý độc lập

```ts
function calculateReceipt(
  command: CheckoutCommand,
  prices: ReadonlyMap<string, number>,
): Result<Receipt> {
  const lines: ReceiptLine[] = [];
  let totalVnd = 0;

  for (const line of command.lines) {
    const unitPriceVnd = prices.get(line.sku);
    if (unitPriceVnd === undefined) {
      return fail(`Không tìm thấy giá cho sản phẩm ${line.sku}`);
    }
    if (!Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return fail(`Đơn giá không hợp lệ cho sản phẩm ${line.sku}`);
    }

    const amountVnd = line.quantity * unitPriceVnd;
    const nextTotal = totalVnd + amountVnd;
    if (!Number.isSafeInteger(amountVnd) ||
        !Number.isSafeInteger(nextTotal)) {
      return fail("Thành tiền hoặc tổng tiền vượt giới hạn an toàn");
    }

    lines.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd,
      amountVnd,
    });
    totalVnd = nextTotal;
  }

  return {
    ok: true,
    value: { orderId: command.orderId, lines, totalVnd },
  };
}
```

Hàm này chỉ thực hiện tính toán với dữ liệu được truyền vào. **Tiền điều kiện:** `command` đã qua `parseCheckout` (hoặc một bộ xác thực tương đương) và `prices` là snapshot ổn định trong lời gọi; nếu xuất bản hàm này như một API độc lập cho bên gọi không đáng tin cậy, phải kiểm tra lại các ràng buộc tương ứng tại ranh giới đó. `lines` và `totalVnd` là biến cục bộ có thể thay đổi trong lúc tính; **DOP không đòi hỏi xóa bỏ mọi biến cục bộ**, mà ưu tiên hạn chế trạng thái biến đổi được chia sẻ ra bên ngoài. Hàm không thay đổi `command`, không cập nhật `prices`, không quyết định lấy giá từ nguồn nào và không lưu hóa đơn.

Ví dụ đầu vào:

```json
{
  "orderId": "DH-208",
  "lines": [
    { "sku": "SACH", "quantity": 2 },
    { "sku": "BUT", "quantity": 3 }
  ]
}
```

Nếu snapshot giá có `SACH = 120000` và `BUT = 5000`, kết quả từ hàm tính là:

```json
{
  "orderId": "DH-208",
  "lines": [
    { "sku": "SACH", "quantity": 2, "unitPriceVnd": 120000, "amountVnd": 240000 },
    { "sku": "BUT", "quantity": 3, "unitPriceVnd": 5000, "amountVnd": 15000 }
  ],
  "totalVnd": 255000
}
```

### 3.4. Dùng đối tượng điều phối và adapter để xử lý I/O

Lớp điều phối chỉ giữ các dependency. Hai interface (*port*) làm rõ những thao tác ngoại vi được phép:

```ts
interface CatalogPort {
  // Trả snapshot giá ổn định trong suốt một lần tính.
  findPrices(skus: readonly string[]): Promise<ReadonlyMap<string, number>>;
}

interface ReceiptStore {
  save(receipt: Receipt): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly catalog: CatalogPort,
    private readonly receipts: ReceiptStore,
  ) {}

  async checkout(raw: unknown): Promise<Result<Receipt>> {
    const parsed = parseCheckout(raw);
    if (!parsed.ok) return { ok: false, error: parsed.error };

    const skus = [...new Set(parsed.value.lines.map(line => line.sku))];
    const prices = await this.catalog.findPrices(skus);

    const calculated = calculateReceipt(parsed.value, prices);
    if (!calculated.ok) return calculated;

    await this.receipts.save(calculated.value);
    return calculated;
  }
}
```

Một adapter cụ thể có thể sử dụng SQL, HTTP hay bộ nhớ đệm để triển khai `CatalogPort`. Một adapter khác triển khai `ReceiptStore` bằng transaction với cơ sở dữ liệu. **Hàm `calculateReceipt` không cần thay đổi khi thay adapter**, miễn dữ liệu đi vào vẫn đáp ứng cùng hợp đồng.

Ví dụ trên cố ý tách lỗi nghiệp vụ (giá thiếu, dữ liệu không hợp lệ) khỏi lỗi hạ tầng (mạng mất kết nối, ghi thất bại). Trong hệ thống triển khai, adapter hoặc lớp điều phối cấp trên cần có chính sách riêng cho lỗi hạ tầng, logging, retry và transaction. Một yêu cầu được gửi lại cũng cần cơ chế **idempotency** theo mã yêu cầu/đơn hàng để tránh lưu trùng hóa đơn; đoạn mã minh họa chưa tự bảo đảm đặc tính này.

## 4. Bảo vệ ranh giới dữ liệu khi đối tượng có trạng thái

Ranh giới rõ không chỉ đến từ chữ ký hàm. Phải hiểu đối tượng nào nắm quyền sở hữu dữ liệu, thời điểm dữ liệu thay đổi và ai có thể quan sát thay đổi đó.

| Rủi ro | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Chia sẻ tham chiếu mutable | Adapter trả về `Map` đang được cache cập nhật đồng thời; hàm đọc các mức giá từ hai thời điểm khác nhau | Trả snapshot độc lập hoặc phiên bản dữ liệu ổn định cho toàn bộ phép tính. |
| Rò rỉ thực thể hạ tầng | Domain nhận đối tượng ORM còn gắn session và gọi getter có thể truy vấn DB | Chuyển thành bản ghi dữ liệu đơn giản trước ranh giới domain. |
| Trạng thái ẩn | Hàm tính đọc `globalDiscount` hoặc `Date.now()` | Truyền giảm giá và thời điểm áp dụng như tham số tường minh. |
| Chia sẻ đối tượng kết quả | Service đưa mảng nội bộ cho caller rồi tiếp tục sửa | Tạo kết quả mới; đóng băng hoặc chuyển quyền sở hữu nếu cần bảo đảm runtime. |
| Nhiều bản sao thiếu đồng bộ | Ghi hóa đơn từ một snapshot giá, nhưng phản hồi khách dùng giá vừa cập nhật | Trả dữ liệu từ chính receipt đã tính, ghi nhận thời điểm/phiên bản giá. |
| Tác dụng phụ xen lẫn tính toán | Hàm cộng tiền tự ghi từng dòng và gặp lỗi ở giữa | Hoàn tất kiểm tra, tính toán trước; kiểm soát ghi dữ liệu ở một ranh giới riêng. |

`readonly` không thay thế được kiểm soát đồng thời, giao thức sở hữu hay transaction. Đặc biệt, đối tượng có thể là wrapper quanh bộ nhớ đang chia sẻ: wrapper không có phương thức sửa vẫn có thể quan sát thay đổi do thành phần khác tạo ra.

### Chỉ đưa vào hàm những dữ liệu mà hàm cần

Thay vì truyền cả một `ApplicationContext` có database, cache, logger, người dùng và cấu hình, hàm tính hóa đơn chỉ cần `CheckoutCommand` cùng snapshot giá. Điều này khiến hợp đồng phản ánh đúng phụ thuộc nghiệp vụ và giảm khả năng vô tình kéo I/O vào phần xử lý.

Đối với phép tính phụ thuộc thời gian, nên truyền `effectiveAt` hoặc một snapshot quy tắc áp dụng tại thời điểm xác định. Đối với phép tính phụ thuộc cấu hình, hãy truyền một `PricingPolicy` có các trường rõ nghĩa. Nếu chính sách phức tạp, có thể biểu diễn bằng hàm được tiêm vào, miễn tác dụng phụ và tính xác định của nó được mô tả rõ.

## 5. Khi nào nên dùng hàm, khi nào nên dùng đối tượng?

Đặt câu hỏi theo *trách nhiệm và vòng đời*, thay vì theo tên mô hình lập trình.

| Tình huống | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| Chuyển đổi định dạng, lọc hoặc tổng hợp dữ liệu | Hàm nhận và trả giá trị | Đơn giản để thử nghiệm, kiểm thử và chạy theo lô. |
| Công thức nghiệp vụ có đầu vào rõ | Hàm thuần hoặc phương thức không có tác dụng phụ trên value object | Giữ kết quả dễ dự đoán, giảm trạng thái ẩn. |
| Quản lý connection pool, socket, file handle | Đối tượng có vòng đời | Cần giữ và giải phóng tài nguyên. |
| Gọi nhiều nguồn dữ liệu rồi lưu kết quả | Service/đối tượng điều phối cùng các port | Tách quản lý I/O khỏi logic tính toán. |
| Đối tượng đại diện thực thể có định danh dài hạn | Đối tượng hoặc handle, với contract truy cập rõ | Định danh và vòng đời có ý nghĩa, nhưng không cần đặt mọi phép xử lý bên trong thực thể. |
| Xử lý hàng triệu phần tử cùng một công thức | Hàm xử lý theo batch trên mảng/buffer phù hợp | Có thể cải thiện tính cục bộ bộ nhớ; cần đo để chọn cấu trúc thực tế. |

Không nhất thiết viết service class cho mọi hàm nhỏ. Nếu ứng dụng chỉ cần chuyển một danh sách thành danh sách khác, một hàm độc lập có thể đủ. Ngược lại, khi có dependency cần điều phối, việc dùng một đối tượng làm ranh giới vòng đời thường làm hệ thống dễ quản lý hơn.

## 6. Kiểm thử theo ranh giới thay vì dựng toàn bộ hệ thống

Việc phân tách cho phép kiểm tra theo hai mức:

**Kiểm thử quy tắc tính toán:** cấp dữ liệu và snapshot giá cố định, kiểm tra kết quả. Không cần cơ sở dữ liệu, HTTP hay đối tượng service.

```ts
const command: CheckoutCommand = {
  orderId: "DH-208",
  lines: [
    { sku: "SACH", quantity: 2 },
    { sku: "BUT", quantity: 3 },
  ],
};

const prices = new Map([
  ["SACH", 120000],
  ["BUT", 5000],
]);

const result = calculateReceipt(command, prices);
if (!result.ok || result.value.totalVnd !== 255000) {
  throw new Error("Tính hóa đơn không đúng");
}
```

**Kiểm thử điều phối:** tạo adapter giả có thể đếm số lần gọi và lưu dữ liệu trong bộ nhớ. Kiểm tra rằng dữ liệu sai bị chặn trước khi gọi catalog, thiếu giá không gọi `save`, còn dữ liệu hợp lệ gọi `save` đúng một lần với receipt vừa tính. Cũng cần thử trường hợp adapter ném lỗi và xác minh cơ chế giao dịch hoặc retry theo chính sách đã định.

Các ca kiểm thử đáng có:

1. Dữ liệu hợp lệ: `2 × 120000 + 3 × 5000 = 255000` VND.
2. `quantity = 0`, `NaN` hoặc giá thiếu: lỗi có cấu trúc và không ghi hóa đơn.
3. Giá trị số nguyên vượt giới hạn an toàn: hàm báo lỗi trước khi thực hiện tác dụng phụ.
4. Đổi thứ tự các dòng: kết quả giữ thứ tự dòng và tổng tiền vẫn đúng.
5. Adapter cung cấp snapshot giá nhất quán trong suốt phép tính.
6. Cùng yêu cầu được gửi lại: kiểm tra idempotency tại ranh giới lưu hoặc điều phối theo chính sách thực tế.

Đặc biệt, không nên dùng mock sâu vào nội bộ của `calculateReceipt`: dữ liệu đầu vào và đầu ra đã đủ để kiểm chứng công thức. Mock có ích tại các **port hạ tầng**, nơi cần kiểm tra tương tác bên ngoài.

## 7. Mở rộng sang tối ưu theo dữ liệu: AoS, SoA, ECS, batch và SIMD

Tách hàm và đối tượng cũng hữu ích khi chuyển sang các bài toán lớn: dữ liệu nghiệp vụ có thể được biểu diễn đơn giản ở ranh giới API, còn phần lõi xử lý dùng bố trí tối ưu hơn mà không làm lan cách lưu trữ xuống toàn bộ ứng dụng.

Giả sử hệ thống mô phỏng có hàng triệu thực thể với tọa độ `x`, `y` và vận tốc `vx`, `vy`:

```ts
// Dạng dễ trao đổi và đọc: Array of Structures (AoS).
type Motion = Readonly<{ x: number; y: number; vx: number; vy: number }>;
const motions: readonly Motion[] = [
  { x: 1, y: 2, vx: 0.5, vy: 0 },
  { x: 3, y: 4, vx: 0.2, vy: -0.1 },
];

// Dạng xử lý theo cột: Structure of Arrays (SoA).
type MotionBuffers = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function advanceX(buffers: MotionBuffers, dt: number): Float32Array {
  if (buffers.x.length !== buffers.vx.length) {
    throw new Error("Các mảng x và vx phải có cùng độ dài");
  }
  const nextX = new Float32Array(buffers.x.length);
  for (let i = 0; i < nextX.length; i++) {
    nextX[i] = buffers.x[i] + buffers.vx[i] * dt;
  }
  return nextX;
}
```

Adapter có thể chuyển bản ghi AoS thành các buffer SoA ở ranh giới xử lý. Hàm `advanceX` chỉ nhận các mảng cần thiết rồi tạo kết quả mới; một đối tượng điều phối khác quyết định khi nào cập nhật trạng thái mô phỏng. Các mảng số liên tục có thể hỗ trợ truy cập bộ nhớ tuần tự, xử lý theo lô và trên nền tảng phù hợp có thể giúp vector hóa/SIMD. Tuy vậy, **đo hiệu năng là bắt buộc**: JavaScript không đảm bảo mọi vòng lặp trên `Float32Array` được SIMD hóa, và `Float32Array` có sai số số thực.

Với **ECS (Entity Component System)**, đối tượng/handle có thể đại diện cho ID thực thể hoặc giữ vòng đời của hệ thống; còn các thành phần (*component*) là dữ liệu, và các *system* xử lý những nhóm thực thể có thành phần cần thiết. Ranh giới rõ giúp một system xử lý `Position` cùng `Velocity` mà không cần nhúng phương thức cập nhật vào từng đối tượng thực thể.

Cần cân nhắc chi phí của các lần chuyển đổi AoS ↔ SoA, cấp phát buffer, đồng bộ trạng thái và ghi ngược kết quả. Nếu chỉ xử lý vài bản ghi, các bước chuyển đổi có thể tốn nhiều hơn lợi ích từ tính cục bộ bộ nhớ. Mục tiêu vẫn là **đúng hợp đồng trước, đo nút thắt thực tế rồi tối ưu cách xử lý và bố trí dữ liệu**.

## 8. Những lỗi thiết kế cần nhận diện

| Biểu hiện | Hệ quả | Hướng điều chỉnh |
| --- | --- | --- |
| `Order` tự tải bảng giá, tính tiền và lưu hóa đơn | Khó kiểm thử độc lập; phụ thuộc hạ tầng lan vào nghiệp vụ | Dữ liệu đơn hàng là bản ghi; hàm tính dùng snapshot giá; service điều phối I/O. |
| Một hàm nhận cả service container | Phụ thuộc ẩn, dễ thêm tác dụng phụ không chủ đích | Truyền đúng những giá trị mà phép xử lý cần. |
| Mọi trạng thái tính toán được giữ trong thuộc tính service | Các yêu cầu đồng thời dễ ảnh hưởng nhau | Dùng biến cục bộ cho mỗi lượt xử lý, giữ service chủ yếu là dependency. |
| `Readonly<T>` được coi là bất biến sâu | Bên khác vẫn sửa mảng, `Map` hoặc đối tượng lồng nhau | Thỏa thuận ownership, tạo snapshot, sao chép/đóng băng khi cần. |
| Domain nhận thẳng entity ORM | Đọc trường có thể gây truy vấn hoặc phụ thuộc session | Chuyển entity sang DTO/value ở adapter. |
| Tối ưu SoA được phơi ra ở mọi API | Nhiều phần của hệ thống lệ thuộc bố trí bộ nhớ nội bộ | Đặt adapter chuyển đổi ở ranh giới, giữ giao diện nghiệp vụ rõ nghĩa. |
| Tạo class chỉ để chứa một phép cộng đơn giản | Tăng số lượng thành phần và cách gọi không cần thiết | Dùng hàm trực tiếp khi không có vòng đời hay state cần quản lý. |

## 9. Mẫu thiết kế có thể áp dụng

Trước khi triển khai một luồng nghiệp vụ kết hợp hàm và đối tượng, hãy điền những câu hỏi sau:

```text
Tên luồng nghiệp vụ và kết quả cần có:
Đầu vào bên ngoài, nguồn và mức độ tin cậy:
DTO/value đã kiểm tra: các trường, đơn vị, ràng buộc:
Hàm nghiệp vụ: đầu vào -> đầu ra và nhánh lỗi:
Giá trị phụ thuộc cần truyền tường minh (giá, thời điểm, chính sách):
Đối tượng/adapter cần thiết và tài nguyên chúng sở hữu:
Bước nào được phép đọc/ghi mạng, DB, file hoặc phát sự kiện:
Quyền sở hữu dữ liệu, snapshot và chính sách thay đổi:
Xử lý lỗi hạ tầng, transaction, retry, idempotency:
Các ca kiểm thử nghiệp vụ thuần và kiểm thử điều phối:
Khối lượng dữ liệu, working set và lý do cần tối ưu (nếu có):
```

**Bài tập thực hành.** Mở rộng ví dụ hóa đơn với chương trình giảm giá theo thời điểm. Hãy thiết kế `PricingPolicy` là dữ liệu tường minh chứa mã chính sách, thời điểm hiệu lực và mức giảm; truyền snapshot chính sách vào hàm `calculateReceipt`, hoặc tạo hàm tính giá sau giảm riêng. Quyết định nơi kiểm tra hiệu lực, nơi đọc thời gian, nơi ghi hóa đơn, cách biểu diễn lỗi chính sách hết hạn và cách bảo đảm một lần tính chỉ dùng **một phiên bản chính sách**. Sau đó viết các ca thử với thời điểm cố định, chính sách không hợp lệ và yêu cầu được gửi lại.

Khi phối hợp hàm và đối tượng theo các ranh giới này, chương trình vẫn tận dụng được đóng gói và quản lý tài nguyên của hướng đối tượng, đồng thời giữ phép xử lý dữ liệu minh bạch, dễ kiểm thử và dễ thay đổi cách biểu diễn. Đây là nền tảng để bắt đầu bằng thiết kế dễ hiểu, rồi lựa chọn xử lý theo lô, bố trí bộ nhớ, ECS hay SIMD khi phép đo cho thấy chúng có lợi.
