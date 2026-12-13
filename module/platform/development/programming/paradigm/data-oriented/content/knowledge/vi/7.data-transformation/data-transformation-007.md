# Chuẩn hóa giá trị và chuyển đổi lược đồ

## Mục tiêu và phạm vi

Trong chương **Biến đổi dữ liệu** của **Data Oriented Programming**, dữ liệu cần được hiểu qua **ý nghĩa, hợp đồng và các phép biến đổi rõ ràng**. Hai bản ghi đến từ hai phiên bản API có thể dùng tên trường, kiểu giá trị và mã trạng thái khác nhau nhưng vẫn mô tả cùng một loại đơn hàng. Nếu mỗi hàm nghiệp vụ tự đoán cách hiểu những khác biệt đó, chương trình sẽ có nhiều nhánh xử lý rải rác, khó kiểm thử và khó đổi schema.

Giải pháp là thiết lập một **dạng dữ liệu chuẩn nội bộ** (*canonical representation*), kiểm tra dữ liệu ngay khi đi vào hệ thống, rồi chuyển mọi biểu diễn đầu vào đã được hỗ trợ về cùng một hợp đồng. Các phép tính còn lại chỉ cần xử lý dữ liệu chuẩn, không cần biết bản ghi ban đầu dùng phiên bản API nào.

Sau bài học, bạn có thể:

1. Phân biệt **kiểm tra hợp lệ**, **chuẩn hóa giá trị**, **chuyển đổi lược đồ** và **phép chiếu dữ liệu**.
2. Thiết kế hàm nhận `unknown`, nhận diện schema và trả về dữ liệu chuẩn đã kiểm tra.
3. Xác định rõ trường nào được làm sạch, đổi tên, ánh xạ, giữ nguyên hoặc phải từ chối.
4. Kiểm chứng các tính chất như **giữ nguyên ý nghĩa**, **không sửa đầu vào**, **tính nhất quán khi chạy lặp** và **không làm mất dữ liệu quan trọng**.
5. Cân nhắc cách xử lý dữ liệu lỗi, xử lý theo lô và chi phí chuyển đổi khi tạo biểu diễn thân thiện với bộ nhớ.

> **Giới hạn ví dụ:** bài học dùng tổng giá trị đơn hàng tính bằng đồng Việt Nam và trạng thái thanh toán để minh họa kỹ thuật. Chỉ số “giá trị đơn đã thanh toán” trong ví dụ không đồng nghĩa với doanh thu được ghi nhận theo chuẩn kế toán; chưa xét thuế, chiết khấu, hoàn tiền, tỷ giá hay thời gian ghi nhận.

## 1. Các loại biến đổi khác nhau ở đâu?

Giả sử một hệ thống nhận dữ liệu đơn hàng từ nhiều nguồn. Không nên gom mọi hoạt động chuẩn hóa, sửa sai, kiểm tra và đổi schema vào một hàm “cleanData” không có hợp đồng.

| Hoạt động | Câu hỏi chính | Ví dụ | Điều kiện an toàn |
| --- | --- | --- | --- |
| **Validation** – kiểm tra hợp lệ | Giá trị có tuân thủ hợp đồng đầu vào không? | Từ chối số tiền âm hoặc ID rỗng | Không biến dữ liệu sai thành dữ liệu có vẻ đúng |
| **Value normalization** – chuẩn hóa giá trị | Các biểu diễn được hợp đồng xem là tương đương sẽ có dạng chung nào? | Bỏ khoảng trắng đầu/cuối của ID khi hợp đồng cho phép | Không đổi định danh hoặc ý nghĩa nghiệp vụ |
| **Schema transformation** – chuyển đổi lược đồ | Chuyển cấu trúc phiên bản cũ sang cấu trúc chuẩn ra sao? | `order_id` → `id`, `total_vnd` → `totalVnd` | Có quy tắc ánh xạ và kiểm tra phiên bản rõ ràng |
| **Enrichment** – bổ sung dữ liệu | Trường bổ sung lấy từ nguồn nào, ở thời điểm nào? | Bổ sung tên khách từ danh mục khách hàng | Nêu rõ nguồn và tính nhất quán theo thời điểm |
| **Projection** – phép chiếu | Bên nhận cần tập con hoặc hình dạng nào? | API chỉ trả `id`, `status` và `totalVnd` | Không vô tình tiết lộ trường ngoài hợp đồng |
| **Serialization** – tuần tự hóa | Biểu diễn dữ liệu thành byte/chuỗi để trao đổi thế nào? | `JSON.stringify` một response hợp lệ | Có quy ước cho số, thời gian, phiên bản và encoding |

**Kiểm tra** trả lời dữ liệu có được chấp nhận hay không; **chuẩn hóa** quyết định hình dạng thống nhất của dữ liệu được chấp nhận. Chuyển đổi schema có thể dùng chuẩn hóa giá trị như một bước bên trong, nhưng cần giữ riêng ranh giới kiểm tra của từng phiên bản.

Một luồng dữ liệu hữu ích là:

```mermaid
flowchart LR
    A["API / JSON / file"] --> B["Nhận diện schema"]
    B --> C["Kiểm tra & chuẩn hóa theo phiên bản"]
    C --> D["CanonicalOrder"]
    D --> E["Hàm nghiệp vụ"]
    D --> F["Phép chiếu API / báo cáo"]
    D --> G["Biểu diễn cột cho xử lý theo lô"]
    C --> H["Báo lỗi / cách ly dữ liệu không hợp lệ"]
```

Hàm nghiệp vụ không cần lặp lại những đoạn như “nếu là phiên bản 1 thì dùng `order_id`, còn phiên bản 2 thì dùng `id`”. Quy tắc tương thích nằm ở ranh giới chuyển đổi, nơi có thể kiểm thử độc lập.

## 2. Chọn hợp đồng dữ liệu chuẩn trước khi viết phép chuyển đổi

Giả sử hệ thống đang nhận hai định dạng:

**Phiên bản 1** — dữ liệu cũ:

```json
{
  "schemaVersion": 1,
  "order_id": " O-101 ",
  "customer_code": " C-01 ",
  "state": "SETTLED",
  "total_vnd": " 380000 "
}
```

**Phiên bản 2** — dữ liệu mới:

```json
{
  "schemaVersion": 2,
  "id": "O-102",
  "customerId": "C-02",
  "status": "paid",
  "totalVnd": 200000
}
```

Đây là **hợp đồng giả định của bài học**; một hệ thống thực tế phải dùng quy tắc do API hoặc miền nghiệp vụ của chính nó công bố.

Ta quyết định dạng chuẩn trong chương trình là:

```ts
type PaymentStatus = "pending" | "paid" | "cancelled";

type CanonicalOrder = Readonly<{
  schemaVersion: 2;
  id: string;
  customerId: string;
  status: PaymentStatus;
  totalVnd: number;
}>;
```

Các bất biến bắt buộc:

- `schemaVersion` trong đối tượng chuẩn luôn là **số** `2`.
- `id`, `customerId` là chuỗi không rỗng, chỉ dùng chữ ASCII, chữ số hoặc dấu gạch ngang trong ví dụ; độ dài tối đa 40 ký tự.
- Khoảng trắng **đầu và cuối** ID được bỏ đi vì hợp đồng ví dụ cho phép; **không** tự đổi chữ hoa/thường của ID. `O-101` và `o-101` vẫn có thể là hai định danh khác nhau.
- `status` chỉ có ba giá trị `pending`, `paid`, `cancelled`.
- `totalVnd` là số nguyên không âm trong miền `Number.isSafeInteger`, đơn vị **đồng Việt Nam**, không phải phần trăm, xu hay số thực với dấu thập phân.
- Khi xử lý cả tập, `id` phải duy nhất theo chính quy tắc so sánh của hợp đồng.

Việc đặt `Vnd` vào tên trường giúp ngăn lỗi trộn đơn vị. Dùng số nguyên tránh lỗi biểu diễn các phần thập phân tiền tệ trong ví dụ; với giá trị lớn, cần kiểu số nguyên/decimal phù hợp và chiến lược chuyển đổi đồng nhất.

`Readonly` diễn đạt ý định không sửa bản ghi sau khi tạo trong TypeScript; nó chỉ kiểm tra kiểu ở thời điểm biên dịch, **không tự đóng băng object ở runtime**. Mức bất biến thực sự còn phụ thuộc vào quyền sở hữu và những tham chiếu mutable đang tồn tại.

## 3. Thiết kế bảng ánh xạ có ý nghĩa, không chỉ đổi tên trường

Một số thay đổi chỉ là cú pháp; một số là **dịch ngữ nghĩa nghiệp vụ**.

| Trường v1 | Trường chuẩn v2 | Quy tắc |
| --- | --- | --- |
| `order_id` | `id` | Kiểm tra chuỗi, `trim` theo hợp đồng, giữ nguyên chữ hoa/thường |
| `customer_code` | `customerId` | Cùng quy tắc như ID đơn |
| `state = "CREATED"` | `status = "pending"` | Chỉ khi tài liệu v1 xác nhận hai trạng thái tương đương |
| `state = "SETTLED"` | `status = "paid"` | Chuyển theo ý nghĩa trạng thái đã chốt thanh toán |
| `state = "VOIDED"` | `status = "cancelled"` | Chuyển theo ý nghĩa trạng thái đã hủy |
| `total_vnd = "380000"` | `totalVnd = 380000` | Chỉ chấp nhận chuỗi chữ số thập phân nguyên, kiểm tra số an toàn |
| `schemaVersion = 1` | `schemaVersion = 2` | Ghi rõ đầu ra đã theo hợp đồng chuẩn |

Không được suy ra rằng mọi `created` trong hệ thống khác đều là `pending`, hoặc mọi `settled` đều có nghĩa được ghi nhận doanh thu. Bảng này **là quyết định nghiệp vụ cần được xác nhận trước khi triển khai**.

Ví dụ ngược lại: nếu một schema cũ có cả `REFUNDED` nhưng schema mới chỉ hỗ trợ ba trạng thái trên, **không** tự ép `REFUNDED` thành `cancelled`. Hoặc mở rộng hợp đồng chuẩn với quy tắc rõ ràng, hoặc từ chối bản ghi và ghi nhận vấn đề tương thích. Một phép chuyển đổi không thể giữ đủ ý nghĩa có thể tạo sai lệch âm thầm dù cấu trúc đầu ra “đúng kiểu”.

## 4. Viết hàm chuyển đổi thuần và kiểm tra ở ranh giới

Dữ liệu nhận từ JSON, API hoặc hàng đợi phải được coi là `unknown` cho đến khi kiểm tra xong. Việc ép kiểu `raw as CanonicalOrder` không kiểm tra nội dung ở runtime.

Đoạn TypeScript sau là ví dụ **đầy đủ, có thể ghép thành một tệp**. Nó phân biệt đường đi của từng phiên bản, chỉ nhận những quy ước đã xác định và không sửa object đầu vào.

```ts
type PaymentStatus = "pending" | "paid" | "cancelled";

type CanonicalOrder = Readonly<{
  schemaVersion: 2;
  id: string;
  customerId: string;
  status: PaymentStatus;
  totalVnd: number;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": phải là chuỗi");
  }

  const normalized = value.trim();
  if (!/^[A-Za-z0-9-]{1,40}$/.test(normalized)) {
    throw new Error(field + ": định danh không hợp lệ");
  }

  return normalized;
}

function requireV2Amount(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("totalVnd: phải là số nguyên không âm an toàn");
  }
  return value;
}

function parseLegacyVnd(value: unknown): number {
  if (typeof value !== "string") {
    throw new Error("total_vnd: phải là chuỗi số");
  }

  // Chuỗi v1 cho phép khoảng trắng ngoài và không cho số thực,
  // dấu phân cách hàng nghìn, ký hiệu tiền tệ hay số mũ.
  const digits = value.trim();
  if (!/^(0|[1-9][0-9]*)$/.test(digits)) {
    throw new Error("total_vnd: cú pháp số tiền không hợp lệ");
  }

  const amount = Number(digits);
  if (!Number.isSafeInteger(amount)) {
    throw new Error("total_vnd: vượt giới hạn số nguyên an toàn");
  }
  return amount;
}

function fromLegacyState(value: unknown): PaymentStatus {
  switch (value) {
    case "CREATED": return "pending";
    case "SETTLED": return "paid";
    case "VOIDED": return "cancelled";
    default:
      throw new Error("state: trạng thái v1 không được hỗ trợ");
  }
}

function requireV2Status(value: unknown): PaymentStatus {
  if (value === "pending" ||
      value === "paid" ||
      value === "cancelled") {
    return value;
  }
  throw new Error("status: trạng thái v2 không hợp lệ");
}

function normalizeOrder(input: unknown): CanonicalOrder {
  if (!isRecord(input)) {
    throw new Error("Đơn hàng phải là object");
  }

  if (input.schemaVersion === 1) {
    return {
      schemaVersion: 2,
      id: requireId(input.order_id, "order_id"),
      customerId: requireId(input.customer_code, "customer_code"),
      status: fromLegacyState(input.state),
      totalVnd: parseLegacyVnd(input.total_vnd),
    };
  }

  if (input.schemaVersion === 2) {
    return {
      schemaVersion: 2,
      id: requireId(input.id, "id"),
      customerId: requireId(input.customerId, "customerId"),
      status: requireV2Status(input.status),
      totalVnd: requireV2Amount(input.totalVnd),
    };
  }

  throw new Error("schemaVersion: phiên bản chưa được hỗ trợ");
}
```

Những quyết định đáng chú ý:

1. **Kiểm tra phiên bản tường minh:** chỉ chấp nhận `schemaVersion` là số `1` hoặc `2`; chuỗi `"1"`, thiếu phiên bản hoặc phiên bản `3` bị từ chối. Không suy phiên bản từ việc có trường `order_id` vì một dữ liệu hỗn hợp có thể chứa cả hai tên.
2. **Kiểm tra trước khi dùng:** mọi giá trị bên ngoài còn là `unknown` cho đến khi qua hàm kiểm tra riêng. Giá tiền không được ép tự do bằng `Number(value)`.
3. **Không sửa đầu vào:** mỗi nhánh trả về một `CanonicalOrder` mới, giữ nguồn cũ để truy vết khi cần.
4. **Chỉ giữ trường đã công bố:** các trường không có trong canonical schema không tự đi vào kết quả. Đây là chính sách **loại bỏ trường ngoài hợp đồng**, cần cân nhắc với dữ liệu phải bảo toàn đầy đủ để lưu trữ.
5. **Không mặc định hóa trường quan trọng:** thiếu trạng thái hoặc số tiền phải bị từ chối. Đặt mặc định `pending` cho trạng thái không biết có thể che giấu lỗi truyền dữ liệu.

Để đổi chính sách ID thành không phân biệt chữ hoa/thường, cần điều chỉnh **hợp đồng định danh và kiểm tra trùng lặp**, không đơn giản thêm `.toLowerCase()` mà bỏ qua trường hợp hai mã khác nhau trở thành cùng một mã.

## 5. Chạy xuyên suốt ví dụ trên một tập bản ghi

Bốn đơn dưới đây gồm cả định dạng cũ và mới. Ta muốn dùng **cùng một hàm nghiệp vụ** để tính tổng giá trị các đơn `paid`.

```ts
const rawOrders: readonly unknown[] = [
  {
    schemaVersion: 1,
    order_id: " O-101 ",
    customer_code: " C-01 ",
    state: "SETTLED",
    total_vnd: " 380000 ",
  },
  {
    schemaVersion: 2,
    id: "O-102",
    customerId: "C-02",
    status: "paid",
    totalVnd: 200000,
  },
  {
    schemaVersion: 1,
    order_id: "O-103",
    customer_code: "C-01",
    state: "CREATED",
    total_vnd: "50000",
  },
  {
    schemaVersion: 1,
    order_id: "O-104",
    customer_code: "C-03",
    state: "VOIDED",
    total_vnd: "150000",
  },
];

function normalizeUniqueBatch(
  raw: readonly unknown[]
): readonly CanonicalOrder[] {
  const seen = new Set<string>();

  return raw.map((item) => {
    const order = normalizeOrder(item);

    // Kiểm tra tính duy nhất ở cấp tập, sau khi chuẩn hóa ID.
    if (seen.has(order.id)) {
      throw new Error("Mã đơn bị trùng: " + order.id);
    }
    seen.add(order.id);
    return order;
  });
}

function paidTotalVnd(data: readonly CanonicalOrder[]): number {
  let total = 0;
  for (const order of data) {
    if (order.status !== "paid") continue;
    total += order.totalVnd;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng vượt giới hạn số nguyên an toàn");
    }
  }
  return total;
}

const canonicalOrders = normalizeUniqueBatch(rawOrders);
console.log(canonicalOrders.map(({ id, status, totalVnd }) => ({
  id, status, totalVnd,
})));
console.log(paidTotalVnd(canonicalOrders)); // 580000
```

| Bản ghi gốc | Định dạng | Trạng thái chuẩn | Giá trị chuẩn (VND) | Tính vào tổng? |
| --- | --- | --- | ---: | --- |
| O-101 | v1, `SETTLED` | `paid` | 380.000 | Có |
| O-102 | v2, `paid` | `paid` | 200.000 | Có |
| O-103 | v1, `CREATED` | `pending` | 50.000 | Không |
| O-104 | v1, `VOIDED` | `cancelled` | 150.000 | Không |
| **Tổng** | | | **580.000** | 2 đơn |

Sau khi chuyển đổi, `paidTotalVnd` không cần biết dữ liệu đến từ v1 hay v2. Nếu thêm một API v3, ta chỉ cần viết nhánh chuyển **v3 → dạng chuẩn** và kiểm chứng lại các bất biến; logic tổng hợp không cần nhúng các tên trường cũ.

`normalizeUniqueBatch` minh họa chính sách **thất bại cả lô khi có một bản ghi sai hoặc ID trùng**. Nếu ứng dụng cần nhập phần hợp lệ và cách ly phần không hợp lệ, phải xây một quy trình nhập khác trả ra danh sách thành công và danh sách lỗi. Không nên âm thầm `filter` bỏ dữ liệu sai rồi coi tổng vừa tính là tổng đầy đủ.

## 6. Những tính chất nên có ở một phép chuẩn hóa

### 6.1. Giữ nguyên ý nghĩa

Nếu hai bản ghi có cùng ý nghĩa nghiệp vụ theo hợp đồng, sau chuẩn hóa chúng nên có cùng các giá trị chuẩn liên quan. Chẳng hạn:

```ts
const oldVersion = {
  schemaVersion: 1,
  order_id: " O-201 ",
  customer_code: "C-05",
  state: "SETTLED",
  total_vnd: "120000",
};

const newVersion = {
  schemaVersion: 2,
  id: "O-201",
  customerId: "C-05",
  status: "paid",
  totalVnd: 120000,
};

console.log(
  JSON.stringify(normalizeOrder(oldVersion)) ===
  JSON.stringify(normalizeOrder(newVersion))
); // true: cả hai trả ra cùng biểu diễn chuẩn trong ví dụ
```

Tính chất này chỉ đúng khi hợp đồng quy định hai bản ghi trên là tương đương. Không nên so sánh các trường bị mất trong phép chiếu rồi kết luận toàn bộ nguồn dữ liệu là tương đương; ví dụ địa chỉ vận chuyển hoặc thời gian thanh toán có thể khác nhau nhưng không có trong schema chuẩn đơn giản của bài.

### 6.2. Tính nhất quán khi chuẩn hóa lặp (*idempotence*)

Khi đầu ra đã ở dạng chuẩn, chuẩn hóa thêm lần nữa phải giữ **cùng giá trị dữ liệu**:

```ts
const once = normalizeOrder(oldVersion);
const twice = normalizeOrder(once);

console.log(JSON.stringify(once) === JSON.stringify(twice)); // true
console.log(once === twice); // false: mỗi lần tạo một object mới
```

Đây là tính chất `N(N(x)) = N(x)` ở cấp **giá trị**, không yêu cầu cùng identity trong bộ nhớ. Tính chất này giúp tránh thay đổi nội dung chỉ vì một bản ghi đi qua pipeline chuẩn hóa hai lần.

Không phải mọi bước trong hệ thống đều có tính chất này. Ví dụ hàm “thêm số thứ tự sự kiện”, “gắn thời điểm xử lý hiện tại” hoặc “gửi thông báo” có tác dụng phụ và cần quy tắc riêng; đừng gắn chúng vào một hàm chuẩn hóa được kỳ vọng là thuần.

### 6.3. Không thay đổi dữ liệu đầu vào

```ts
const source = {
  schemaVersion: 1,
  order_id: " O-301 ",
  customer_code: " C-08 ",
  state: "CREATED",
  total_vnd: "100000",
};

const normalized = normalizeOrder(source);

console.log(source.order_id); // " O-301 " – giữ nguyên
console.log(normalized.id);   // "O-301"
```

Không sửa input giúp dễ so sánh, ghi nhật ký lỗi và kiểm tra chuyển đổi; đồng thời tránh ảnh hưởng các thành phần khác đang giữ tham chiếu đến object nguồn.

### 6.4. Kiểm tra biến đổi không tạo xung đột mới

Chuẩn hóa có thể làm hai giá trị khác nhau trở thành cùng một giá trị: `"O-101"` và `" O-101 "` cùng cho `"O-101"`. Điều đó phù hợp với quy tắc bỏ khoảng trắng, nhưng nếu cả hai là hai bản ghi riêng trong một tập thì **có va chạm ID sau chuẩn hóa**.

Bởi vậy cần kiểm tra tính duy nhất **sau** bước chuẩn hóa, tại cấp tập dữ liệu hoặc ràng buộc cơ sở dữ liệu. `normalizeOrder` chỉ thấy một bản ghi nên không thể tự phát hiện mọi va chạm.

## 7. Đâu là “chuẩn hóa quá tay” gây mất dữ liệu?

Một phép chuẩn hóa đúng không đồng nghĩa với phép chuyển đổi càng nhiều càng tốt.

| Thao tác hấp tấp | Rủi ro | Cách thay thế |
| --- | --- | --- |
| `.toLowerCase()` trên mọi ID | Gộp các định danh khác nhau nếu ID phân biệt hoa/thường | Theo đúng hợp đồng nhận diện ID |
| `Number("380.000")` hoặc tự xóa mọi dấu | Nhầm dấu thập phân/dấu nhóm theo locale | Chọn định dạng số rõ ràng, từ chối dạng không hỗ trợ |
| `parseInt("150.5")` để lấy tiền | Mất phần thập phân không có quy tắc làm tròn | Từ chối hoặc áp dụng quy tắc làm tròn đã phê duyệt |
| Tự gán `paid` cho trạng thái lạ | Tính nhầm đơn chưa thanh toán | Yêu cầu mapping nghiệp vụ tường minh |
| Đổi số tiền nhưng không ghi đơn vị | Nhầm đồng, xu hoặc ngoại tệ | Đặt tên trường có đơn vị và quy tắc chuyển đổi |
| Chuyển thời gian không có múi giờ thành UTC | Thay đổi mốc thời gian quan sát | Phân biệt local date, local datetime và instant |
| Lấy ngày từ chuỗi ISO timestamp bằng cách cắt bỏ giờ | Có thể sai ngày nghiệp vụ theo múi giờ mục tiêu | Chuyển về múi giờ đã quy định rồi lấy ngày |
| Gộp nhiều phiên bản mà bỏ trường quan trọng | Không thể khôi phục thông tin để xử lý sau | Mở rộng canonical schema hoặc giữ nguồn gốc có kiểm soát |
| Lặng lẽ thay `null` bằng `0` | Đánh đồng “chưa có dữ liệu” với giá trị 0 | Quy định trường optional/null và ý nghĩa của giá trị thiếu |

Với văn bản người dùng, cần đặc biệt thận trọng. **Unicode normalization** như NFC có thể có ích để chuẩn hóa những chuỗi được xem là tương đương trong một hợp đồng cụ thể, nhưng không tự quyết định được rằng nên bỏ dấu tiếng Việt, xóa khoảng trắng bên trong tên, biến mọi chữ thành chữ thường hay hợp nhất các bí danh người dùng. Những quy tắc đó thuộc về nghiệp vụ và tìm kiếm, không thể áp dụng bừa cho mọi trường.

Tương tự, việc rút gọn khoảng trắng ở tên hiển thị có thể làm mất định dạng người dùng nhập. Chỉ chuẩn hóa trường nào có quy tắc được công bố, và kiểm thử chính quy tắc đó.

## 8. Chuyển đổi lược đồ khi hệ thống phát triển

Khi có schema mới, nên phân biệt **ba phạm vi chuyển đổi**:

1. **Chuyển đổi khi đọc (*read-time transformation*):** dịch các định dạng v1/v2 vào `CanonicalOrder` trong bộ nhớ. Đây là ví dụ ở trên. Dữ liệu gốc trên đĩa hoặc trong nguồn API không bắt buộc thay đổi.
2. **Chuyển đổi khi ghi (*write-time transformation*):** ghi dữ liệu mới theo schema mới, có thể đồng thời duy trì khả năng cung cấp phiên bản cũ cho client đang sử dụng.
3. **Di trú dữ liệu đã lưu (*storage migration/backfill*):** cập nhật dữ liệu lịch sử trong cơ sở dữ liệu hoặc kho lưu trữ. Đây là công việc riêng có giao dịch, kiểm tra số lượng bản ghi, khả năng phục hồi và kế hoạch tương thích.

Một chiến lược chuyển dần thường là:

```text
Giai đoạn A: đọc v1 + v2, ghi v1
Giai đoạn B: đọc v1 + v2, ghi v2
Giai đoạn C: chuyển dữ liệu cũ đã lưu sang v2 (nếu cần)
Giai đoạn D: xác minh client còn phụ thuộc v1 hay không
Giai đoạn E: ngừng hỗ trợ đọc v1 theo kế hoạch đã công bố
```

Thứ tự này chỉ là ví dụ; tình huống thực tế có thể yêu cầu nhiều bước và cách triển khai khác. Điểm cốt lõi là **khả năng đọc, khả năng ghi và di trú dữ liệu lưu trữ là những quyết định khác nhau**.

Một schema được gắn nhãn “v3” chưa chắc luôn tương thích ngược. Thêm trường optional thường dễ xử lý hơn đổi ý nghĩa của một trường, đổi đơn vị tiền, thay điều kiện xác định trạng thái hoặc xóa trường mà client cũ vẫn cần. Kiểm tra tương thích phải xét **ngữ nghĩa và hành vi**, không chỉ tên và kiểu trường.

### Cách theo dõi nguồn dữ liệu

Khi cần audit hoặc điều tra lỗi, có thể lưu metadata như `sourceSchemaVersion`, mã nguồn phát sinh, thời điểm nhận và ID bản ghi ở một **envelope riêng** quanh dữ liệu chuẩn. Nếu những thông tin đó có ảnh hưởng đến nghiệp vụ, đưa chúng vào hợp đồng dữ liệu chính thức; không giấu dưới dạng trường tùy tiện để logic phụ thuộc ngầm.

Ví dụ logic:

```text
{
  source: { schemaVersion: 1, receivedAt: "...", sourceId: "..." },
  value:  { schemaVersion: 2, id: "O-101", status: "paid", ... }
}
```

Đây là sơ đồ minh họa, không phải JSON bắt buộc. Khi ghi lỗi, chỉ ghi metadata cần thiết và tránh in toàn bộ dữ liệu cá nhân hoặc thông tin bí mật vào log.

## 9. Xử lý lỗi theo lô mà không che giấu dữ liệu bẩn

Một pipeline dữ liệu lớn có thể nhận hàng triệu bản ghi. Có hai chính sách phổ biến:

- **All-or-nothing:** một bản ghi lỗi làm cả lô không được chấp nhận. Phù hợp khi kết quả phải đầy đủ và nhất quán như một giao dịch.
- **Quarantine/partial import:** thu thập các bản ghi hợp lệ, giữ danh sách dòng bị từ chối cùng nguyên nhân, sau đó xử lý hoặc nhập lại các dòng lỗi. Phù hợp với nhập dữ liệu từ nhiều nguồn, nhưng báo cáo phải ghi rõ phạm vi dữ liệu đã nhận.

Một ví dụ cách ly lỗi có thể viết mà không sửa đầu vào:

```ts
type RejectedRecord = Readonly<{
  index: number;
  reason: string;
}>;

type ImportResult = Readonly<{
  accepted: readonly CanonicalOrder[];
  rejected: readonly RejectedRecord[];
}>;

function importOrders(raw: readonly unknown[]): ImportResult {
  const accepted: CanonicalOrder[] = [];
  const rejected: RejectedRecord[] = [];
  const seen = new Set<string>();

  raw.forEach((item, index) => {
    try {
      const order = normalizeOrder(item);
      if (seen.has(order.id)) {
        throw new Error("Mã đơn bị trùng trong lô");
      }
      seen.add(order.id);
      accepted.push(order);
    } catch (error) {
      rejected.push({
        index,
        reason: error instanceof Error ? error.message : "Lỗi không xác định",
      });
    }
  });

  return { accepted, rejected };
}
```

Nếu có `rejected.length > 0`, tổng tính trên `accepted` chỉ là **tổng các bản ghi được chấp nhận**, không phải tổng đầy đủ của nguồn. Trước khi công bố một báo cáo, cần quyết định bài toán có cho phép kết quả một phần hay bắt buộc sửa hết dữ liệu lỗi.

`seen` trong ví dụ chỉ kiểm tra trùng trong **một lô**. Khi nhiều lô hoặc nhiều tiến trình cùng nhập, cần ràng buộc ID ở nguồn lưu trữ có thẩm quyền hoặc cơ chế phối hợp phù hợp. Việc thử lại một lô cũng phải có khóa định danh/idempotency ở tầng nhập để tránh ghi cùng bản ghi nhiều lần.

## 10. Chuẩn hóa và hiệu năng: làm đúng trước, tối ưu sau

Khi cùng dữ liệu được dùng nhiều lần, chuẩn hóa ở **ranh giới đầu vào** thường giúp giảm mã xử lý rải rác:

```text
Dữ liệu chưa tin cậy
  → kiểm tra & chuyển schema một lần
  → dữ liệu chuẩn có hợp đồng
  → các hàm thuần và truy vấn chuyên biệt
```

Tuy nhiên, đọc một bản ghi và quét hàng triệu bản ghi là hai hợp đồng truy cập khác nhau. Dữ liệu chuẩn dạng object thuận tiện cho xử lý nghiệp vụ và kiểm tra. Nếu báo cáo phải tính nhiều lần trên một vài trường, ta có thể **chiếu có chủ đích** sang các mảng cột:

```ts
type RevenueColumns = Readonly<{
  totalVnd: Float64Array;
  isPaid: Uint8Array;
}>;

function toRevenueColumns(
  data: readonly CanonicalOrder[]
): RevenueColumns {
  const totalVnd = new Float64Array(data.length);
  const isPaid = new Uint8Array(data.length);

  for (let i = 0; i < data.length; i++) {
    const order = data[i]!;
    totalVnd[i] = order.totalVnd;
    isPaid[i] = order.status === "paid" ? 1 : 0;
  }

  return { totalVnd, isPaid };
}

function sumPaidColumns(columns: RevenueColumns): number {
  if (columns.totalVnd.length !== columns.isPaid.length) {
    throw new Error("Hai cột không thẳng hàng");
  }

  let result = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.isPaid[i] !== 1) continue;
    result += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(result)) {
      throw new Error("Tổng vượt giới hạn số nguyên an toàn");
    }
  }

  return result;
}

const columns = toRevenueColumns(canonicalOrders);
console.log(sumPaidColumns(columns)); // 580000
```

Đây là biểu diễn **Structure of Arrays (SoA)** phục vụ phép quét. Mỗi vị trí `i` của hai cột thuộc **cùng một đơn**; nếu sắp xếp hay lọc lệch một cột, phép tính sẽ sai. `Float64Array` biểu diễn chính xác các số nguyên trong phạm vi safe integer của JavaScript, nhưng không tự bảo đảm giá trị hợp lệ. Vì vậy chỉ nên chiếu dữ liệu **đã được kiểm tra**.

Chuyển `CanonicalOrder[]` sang hai cột cần thêm **O(n)** thời gian và bộ nhớ; nếu chỉ quét một lượt, chi phí chiếu có thể lớn hơn lợi ích. Khi quét nhiều lần, mảng số liên tiếp có thể cải thiện tính cục bộ cache và phù hợp hơn cho một số phép xử lý theo lô. **SIMD** có thể xử lý nhiều phần tử số cùng lúc trong môi trường hỗ trợ, nhưng dùng `TypedArray` không bảo đảm máy ảo JavaScript tự phát lệnh SIMD. Cần đo trên dữ liệu, runtime và phần cứng mục tiêu.

Bộ đệm `TypedArray` có trạng thái **mutable**: `Readonly<RevenueColumns>` không ngăn việc ghi phần tử, và các view dùng `subarray()` có thể chia sẻ cùng bộ nhớ. Hãy xác định owner, quyền ghi và thời điểm dữ liệu được công bố cho reader. Hợp đồng bất biến bên ngoài không bắt buộc cấm mọi biến cục bộ hoặc buffer nội bộ có quyền sở hữu độc quyền.

Trong ECS, tư duy tương tự xuất hiện khi system đọc các component có kiểu ổn định; trong batch processing, nhiều bản ghi được chuẩn hóa theo cùng quy tắc trước khi thực hiện phép quét trên cột. **Quyết định bố trí bộ nhớ không thay thế cho hợp đồng ngữ nghĩa.**

## 11. Kiểm thử chuyển đổi theo hợp đồng

Đừng chỉ kiểm thử “có tạo ra object”. Hãy kiểm tra giá trị, bất biến, lỗi dữ liệu và các quan hệ giữa các phiên bản.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Bản ghi v1 mẫu `SETTLED` | Đơn `O-101`, `status = paid`, `totalVnd = 380000` |
| Bản ghi v2 mẫu | Giữ cùng ngữ nghĩa, trả `schemaVersion = 2` |
| Tổng bốn đơn ở mục 5 | Hai đơn `paid`, tổng `580000` VND |
| v1 thiếu `total_vnd` hoặc `state` | Bị từ chối, không gán mặc định |
| `total_vnd = "12.5"`, `"1,200"` hoặc `"-5"` | Bị từ chối theo định dạng đã công bố |
| Số vượt `Number.MAX_SAFE_INTEGER` | Bị từ chối |
| `schemaVersion = "1"` hoặc `3` | Bị từ chối |
| Trạng thái v1 `REFUNDED` không được mapping | Bị từ chối; không tự ép thành trạng thái khác |
| Hai ID trở nên trùng sau `trim` | Bị phát hiện ở mức lô |
| Gọi `normalizeOrder` hai lần | Kết quả có cùng **giá trị**, không yêu cầu cùng identity |
| So sánh AoS với SoA từ cùng tập dữ liệu | Cùng trả `580000` VND |
| Một dòng lỗi trong chế độ quarantine | Xuất hiện trong `rejected`, báo cáo không được giả định đủ dữ liệu |

Có thể thêm một kiểm tra tự chứa cho hai tính chất quan trọng:

```ts
function sameJsonValue(a: unknown, b: unknown): boolean {
  // Chỉ dùng minh họa với canonical object có thứ tự trường cố định.
  // Đây không phải hàm so sánh sâu tổng quát cho mọi object.
  return JSON.stringify(a) === JSON.stringify(b);
}

const first = normalizeOrder(rawOrders[0]);
const second = normalizeOrder(first);

if (!sameJsonValue(first, second)) {
  throw new Error("Chuẩn hóa lặp đã làm thay đổi giá trị");
}

if (paidTotalVnd(canonicalOrders) !==
    sumPaidColumns(toRevenueColumns(canonicalOrders))) {
  throw new Error("Hai biểu diễn cho kết quả báo cáo khác nhau");
}
```

Kiểm thử bằng dữ liệu phát sinh có thể tạo nhiều bản ghi v1/v2 hợp lệ, chuẩn hóa theo cả hai đường đi và so sánh kết quả. Nếu phép chuyển schema có khả năng làm mất thông tin, cần bài kiểm thử nghiệp vụ xác nhận các trường bị bỏ có thể bỏ thật, hoặc thay đổi schema chuẩn để giữ chúng.

## 12. Bài tập vận dụng

**Bài 1 – Thêm phiên bản mới.** API v3 đổi `totalVnd` thành `amountMinorUnits` nhưng vẫn dùng VND. Hãy xác minh đơn vị mới là gì trước khi viết nhánh chuyển đổi. Nếu một đơn vị minor unit bằng một đồng, việc đổi tên có thể là đủ; nếu có hệ số chuyển đổi, phải đưa quy tắc chính xác vào hợp đồng và kiểm tra giới hạn số.

**Bài 2 – Không che giấu trạng thái lạ.** Nhận một đơn v1 có `state = "REFUNDED"`. Hãy mô tả vì sao ép thành `cancelled` có thể sai và hai lựa chọn thiết kế hợp lệ: mở rộng `PaymentStatus` với ngữ nghĩa rõ ràng, hoặc từ chối và cách ly bản ghi.

**Bài 3 – Kiểm tra trùng sau chuẩn hóa.** Thêm hai bản ghi có `order_id = "O-901"` và `order_id = " O-901 "`. Dự đoán kết quả của `normalizeUniqueBatch`, giải thích vì sao kiểm tra uniqueness trước bước `trim` là không đủ.

**Bài 4 – Tính tổng trên dữ liệu nhập một phần.** Trong 100 bản ghi có 2 bản ghi bị từ chối do giá trị tiền không hợp lệ. Hãy thiết kế đối tượng kết quả chứa số đã nhận, số bị từ chối, nguyên nhân và giá trị tổng của nhóm đã nhận. Đặt tên chỉ số sao cho người đọc không nhầm là tổng của cả 100 bản ghi.

**Bài 5 – Tính idempotence và so sánh hai biểu diễn.** Tạo 1.000 đơn hợp lệ thuộc hai schema, gọi chuẩn hóa một lần và hai lần; kiểm tra các giá trị không đổi. So sánh `paidTotalVnd` và `sumPaidColumns`, đo riêng thời gian chuyển cột và thời gian quét. Không giả định một cách nhanh hơn khi chưa đo.

## Ghi nhớ

**Chuẩn hóa giá trị và chuyển đổi lược đồ là các phép biến đổi có hợp đồng, không phải thao tác “sửa dữ liệu cho vừa kiểu”.** Hãy bắt đầu bằng ý nghĩa và bất biến của dạng chuẩn; kiểm tra đầu vào theo từng phiên bản, ánh xạ trạng thái và đơn vị rõ ràng, từ chối trường hợp không thể giữ đúng ngữ nghĩa và tạo kết quả không làm thay đổi dữ liệu nguồn. Khi cần hiệu năng, có thể chuyển dữ liệu chuẩn sang các cột hoặc xử lý theo lô, nhưng phải giữ nguyên phép tính và tính nhất quán của các trường. Một pipeline đáng tin cậy là pipeline mà dữ liệu sai được phát hiện, dữ liệu đúng có thể kiểm chứng, và việc nâng phiên bản không âm thầm đổi ý nghĩa nghiệp vụ.
