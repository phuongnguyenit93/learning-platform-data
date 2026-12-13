# Tổ chức dữ liệu phục vụ tác vụ thay vì sao chép hình dạng lớp nghiệp vụ

Trong **DATA_ORIENTED_PROGRAMMING**, câu hỏi thiết kế không dừng ở “hệ thống có những lớp nghiệp vụ nào?” mà tiếp tục với “**tác vụ cụ thể cần đọc, biến đổi và ghi những dữ liệu nào, theo thứ tự nào?**”. Một mô hình nghiệp vụ có thể biểu diễn rất tốt khách hàng, đơn hàng, sản phẩm và các quan hệ của chúng. Nhưng sao chép nguyên cây đối tượng đó vào mọi bước tính, mọi bản tin và mọi bộ đệm xử lý có thể khiến chương trình mang theo nhiều trường không dùng, phải lần qua nhiều tham chiếu và khó xác định quyền sở hữu dữ liệu.

**Thiết kế theo dữ liệu phục vụ tác vụ** (*task-oriented data design*) bắt đầu từ phép xử lý và hợp đồng đầu ra. Mỗi tác vụ có thể dùng một **hình chiếu dữ liệu** (*projection*), một tập bản ghi hoặc một bố trí bộ nhớ khác với hình dạng các lớp nghiệp vụ ban đầu. Mục tiêu không phải từ bỏ mô hình miền, mà là **tách biểu diễn thuận tiện để hiểu nghiệp vụ khỏi biểu diễn thuận tiện để thực hiện một công việc cụ thể**.

Bài học thuộc chương **Thiết kế theo dữ liệu**. Ta sẽ dùng hệ thống bán hàng có giỏ hàng và danh mục sản phẩm để thiết kế hai đường xử lý độc lập: **tính giá giỏ hàng** và **phát hiện sản phẩm cần bổ sung tồn kho**. Cùng một nguồn dữ liệu nhưng hai tác vụ cần trường, phép biến đổi, thứ tự truy cập và kết quả khác nhau. Từ đó, ta liên hệ hợp đồng, bất biến, snapshot, tính cục bộ bộ nhớ, xử lý theo lô, ECS và SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **mô hình nghiệp vụ**, **mô hình lưu trữ**, **hợp đồng API** và **biểu diễn tối ưu cho một tác vụ**; không mặc định bốn lớp này giống hệt nhau.
- Xác định tập trường đọc/ghi và mẫu truy cập của một đường xử lý trước khi quyết định dữ liệu nên lồng, chuẩn hóa, gom thành bản ghi nhỏ hay chuyển sang mảng cột.
- Thiết kế phép chuyển `domain snapshot → task projection → result` mà không để các hàm tính toán truy cập I/O hoặc sửa trạng thái nguồn ngoài ý muốn.
- Phân tích tác hại của việc lặp lại cấu trúc object đầy đủ, giải tham chiếu nhiều tầng, sao chép dữ liệu lạnh và tạo cache không có chính sách làm mới.
- Viết và kiểm thử ví dụ TypeScript sử dụng cùng dữ liệu đầu vào nhưng tạo **hai biểu diễn phục vụ hai nhiệm vụ khác nhau**.
- Đánh giá khi nào cần AoS/SoA, chỉ số theo ID, batch, ECS hoặc SIMD; đo lợi ích trên toàn đường xử lý thay vì chỉ tính chi phí một vòng lặp.

## 2. Sai lầm bắt đầu từ việc sao chép cây lớp

Giả sử mô hình nghiệp vụ của cửa hàng gồm:

```text
Customer
  ├── customerId
  ├── displayName
  ├── addresses[]
  └── preferences

Cart
  ├── cartId
  ├── customer -> Customer
  └── lines[]
        ├── product -> Product
        │     ├── sku
        │     ├── title
        │     ├── category
        │     ├── warehouse
        │     ├── price
        │     ├── stockOnHand
        │     └── reorderPoint
        └── quantity
```

Một cách làm có vẻ tự nhiên là đưa nguyên `Cart` và các object lồng nhau vào mọi hàm: `calculateCartTotal(cart)`, `exportInventoryReport(carts)`, `buildPromotionPreview(cart)`... Nhưng ở đây:

- **Tính tổng giá giỏ hàng** chỉ cần mã giỏ, số lượng, mã sản phẩm và đơn giá đúng tại snapshot đang xét. Tên hiển thị, ảnh sản phẩm, mô tả kho và địa chỉ khách hàng không tham gia phép nhân.
- **Phát hiện cần bổ sung hàng** chỉ cần mã hàng, vị trí kho, số lượng đang có và ngưỡng đặt thêm. Không cần đi qua giỏ hàng hoặc khách hàng.
- **Hiển thị chi tiết sản phẩm** lại cần tên, ảnh, mô tả và nhãn danh mục, nhưng thường không cần quét hàng triệu dòng giao dịch.

Nếu tất cả các bước đều nhận một object lớn, chữ ký hàm che mất những phụ thuộc thực sự. Nó cũng tạo cơ hội **truy cập dữ liệu không liên quan**, dẫn tới nhiều lần giải tham chiếu và khó kiểm thử một bước tính độc lập.

**Điểm quan trọng:** không phải object lớn nào cũng gây vấn đề. Với vài chục bản ghi, việc truyền object có tên trường rõ ràng có thể đơn giản, dễ bảo trì và đủ nhanh. Chỉ khi biết **tác vụ nào chạy thường xuyên** và **nó cần gì**, ta mới có cơ sở thiết kế một biểu diễn riêng.

## 3. Bốn cách nhìn cùng một dữ liệu

| Cách nhìn | Câu hỏi chính | Ví dụ phù hợp | Không nên mặc định |
| --- | --- | --- | --- |
| **Mô hình nghiệp vụ** (*domain model*) | Những thực thể/quy tắc nào có ý nghĩa? | Cart, Product, Customer, trạng thái thanh toán | Mọi thuật toán phải đi theo đúng cây object đó |
| **Mô hình lưu trữ** (*storage model*) | Làm sao quản lý nguồn sự thật, khóa, giao dịch và chỉ mục? | Bảng Product, CartLine, Inventory; index theo SKU | Bảng lưu trữ nhất thiết phải là kiểu dữ liệu trong mọi vòng lặp |
| **Hợp đồng trao đổi** (*API/DTO*) | Người gọi cần nhận/gửi những trường nào? | JSON giỏ hàng lồng để UI hiển thị | Phản hồi tiện cho UI là bố trí tối ưu cho CPU |
| **Biểu diễn phục vụ tác vụ** (*task projection*) | Bước tính này thường đọc/ghi những trường nào? | Giá và số lượng; mã SKU và mức tồn | Phải sao chép tất cả trường của lớp nghiệp vụ |

Một sản phẩm có thể đồng thời xuất hiện trong **nguồn lưu trữ chuẩn hóa**, trong **DTO lồng** của một màn hình và trong **mảng số liên tiếp** của tác vụ tính giá. Không có mâu thuẫn nếu các ranh giới chuyển đổi được thiết kế rõ và dữ liệu được lấy từ những snapshot nhất quán.

Mỗi lựa chọn đều có chi phí: việc dựng projection cần đọc/kiểm tra dữ liệu; việc lưu nhiều view cần quản lý phiên bản; việc chuyển sang dữ liệu cột có thể làm tăng độ phức tạp khi thêm/xóa hoặc tra cứu từng bản ghi. Vì vậy, thiết kế theo tác vụ **không đồng nghĩa tạo một bản sao mới cho mọi hàm**.

## 4. Bắt đầu bằng bảng đọc/ghi và đường truy cập

Trước khi viết cấu trúc dữ liệu, hãy liệt kê những đường xử lý thực tế:

| Tác vụ | Tập đầu vào | Trường thật sự cần | Thao tác chính | Kết quả |
| --- | --- | --- | --- | --- |
| Dự toán tổng tiền giỏ hàng | CartLine + bảng giá tại một snapshot | `cartId`, `sku`, `quantity`, `unitPriceMinor` | Tra giá theo SKU, nhân, nhóm theo cart | Tổng tiền của từng giỏ |
| Cảnh báo bổ sung hàng | Tồn kho theo SKU/kho | `sku`, `warehouseId`, `stockOnHand`, `reorderPoint` | So sánh ngưỡng, lọc, sắp xếp | Danh sách thiếu hàng |
| Trang chi tiết sản phẩm | Product, Category, Media | `title`, mô tả, ảnh, nhãn | Tra theo ID, dựng view lồng | DTO thuận tiện cho UI |
| Báo cáo doanh số đã chốt | OrderLine lịch sử | `saleId`, `unitPriceAtSale`, `quantity`, thời điểm | Nhóm, tính tổng, đối soát | Báo cáo lịch sử |

Một số câu hỏi cần trả lời:

1. Tác vụ duyệt **toàn bộ một cột**, lấy vài bản ghi theo ID, hay đi qua nhiều quan hệ?
2. Dữ liệu có **thay đổi trong khi xử lý** không? Nếu có, snapshot được xác định thế nào?
3. Kết quả có cần **thứ tự ổn định**, đơn vị đo và quy tắc số học cụ thể không?
4. Ai được sửa bộ đệm? Kết quả có được chia sẻ cho nhiều consumer hoặc giữ làm lịch sử không?
5. Đường này chạy một lần mỗi giờ hay hàng triệu lần trong một phút? Chi phí tạo projection có được bù lại không?

Nếu chưa trả lời được những câu này, việc chuyển mọi lớp sang SoA hoặc tạo DTO theo từng lớp chỉ là **đổi hình thức biểu diễn**, chưa chứng minh có thiết kế phục vụ tác vụ.

## 5. Kiến trúc: nguồn sự thật và các hình chiếu độc lập

```mermaid
flowchart LR
    A["Nguồn dữ liệu có thẩm quyền<br/>Cart / Product / Inventory"] --> B["Đọc snapshot nhất quán<br/>kiểm tra hợp đồng"]
    B --> C["Projection tính giá<br/>cartId, SKU, quantity, price"]
    B --> D["Projection tồn kho<br/>SKU, warehouse, stock, threshold"]
    B --> E["DTO chi tiết UI<br/>title, images, attributes"]
    C --> F["Tổng tiền theo giỏ"]
    D --> G["Danh sách cần bổ sung"]
    E --> H["Màn hình người dùng"]
```

Điểm chung của các nhánh là **đầu vào có hợp đồng, có thời điểm/phiên bản rõ ràng**. Mỗi nhánh giữ những trường đủ cho công việc đó, không cần có cùng hình dạng object.

Tại đây phải phân biệt:

- **Projection là kết quả dẫn xuất**, không nhất thiết là bản sao lưu trữ mới. Có thể tạo trong bộ nhớ cho một request, dùng trong một batch hoặc cache theo một snapshot.
- **Nguồn sự thật** và cơ chế kiểm tra ràng buộc vẫn thuộc hệ thống lưu trữ/nghiệp vụ. Một `PriceRow` nhỏ không thay thế Product với tất cả thuộc tính và quy tắc vòng đời.
- **Số lần chuyển đổi** là quyết định quan trọng. Một projection chỉ có lợi nếu giúp giảm công việc đáng kể hoặc làm rõ hợp đồng, không nên tạo rồi hủy nó liên tục mà không có lý do.
- **Tính quyết định** yêu cầu chính sách khóa, xử lý trùng, số học và thứ tự kết quả rõ ràng, không dựa vào vị trí tình cờ của object trong bộ nhớ.

## 6. Ví dụ TypeScript: một snapshot, hai tác vụ

Ví dụ minh họa chỉ xét **một kho chính trên mỗi SKU** và giá hiện hành của một snapshot. Đây là mô hình tối giản có chủ đích; hệ thống thực có thể tách `Product`, `PriceVersion` và `InventoryByWarehouse` thành các tập riêng. Tác vụ tính giá dưới đây là **dự toán giỏ hàng hiện tại**, không phải tái tính doanh thu lịch sử bằng giá hiện tại.

### 6.1. Kiểu dữ liệu nguồn

```ts
type Product = Readonly<{
  sku: string;
  title: string;            // phục vụ UI, không cần trong phép tính giá
  categoryId: string;       // không cần trong hai tác vụ minh họa
  warehouseId: string;
  unitPriceMinor: number;   // đơn vị tiền nguyên nhỏ nhất đã quy ước
  stockOnHand: number;
  reorderPoint: number;
}>;

type CartLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Cart = Readonly<{
  cartId: string;
  customerId: string;       // không cần trong phép nhân giá
  lines: readonly CartLine[];
}>;

type SourceSnapshot = Readonly<{
  snapshotId: string;
  products: readonly Product[];
  carts: readonly Cart[];
}>;
```

`SourceSnapshot` là **hợp đồng dữ liệu đã được giải mã ở biên**, không phải sự cho phép ép thẳng JSON tùy ý bằng `as SourceSnapshot`. Dữ liệu ngoài hệ thống phải được đọc từ `unknown`, kiểm tra trường bắt buộc và kiểu runtime trước khi tạo snapshot. Phần ví dụ bên dưới còn kiểm tra khóa trùng, tham chiếu và miền số liên quan đến hai tác vụ.

**Đơn vị số học:** `unitPriceMinor` là số nguyên không âm theo đơn vị tiền nhỏ nhất của hệ thống, không dùng số thực để diễn đạt trực tiếp phần tiền lẻ. Ta dùng `bigint` cho phép nhân và tổng để không mất chính xác khi nhiều dòng có giá trị lớn. Khi trả JSON, `bigint` cần được chuyển thành chuỗi thập phân hoặc một định dạng tiền tệ được quy định tại biên.

### 6.2. Bước xác thực và lập chỉ mục theo SKU

```ts
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function validateAndIndex(
  snapshot: SourceSnapshot
): ReadonlyMap<string, Product> {
  const idPattern = /^[A-Z0-9-]{1,32}$/;
  if (snapshot.snapshotId.trim().length === 0) {
    throw new Error("Thiếu snapshotId");
  }

  const productsBySku = new Map<string, Product>();
  for (const product of snapshot.products) {
    if (
      !idPattern.test(product.sku) ||
      !idPattern.test(product.warehouseId)
    ) {
      throw new Error("SKU hoặc warehouseId không hợp lệ");
    }
    if (productsBySku.has(product.sku)) {
      throw new Error("SKU trùng: " + product.sku);
    }
    for (const value of [
      product.unitPriceMinor,
      product.stockOnHand,
      product.reorderPoint,
    ]) {
      if (!Number.isSafeInteger(value) || value < 0) {
        throw new Error("Giá hoặc số lượng phải là số nguyên không âm");
      }
    }
    productsBySku.set(product.sku, product);
  }

  const seenCartIds = new Set<string>();
  for (const cart of snapshot.carts) {
    if (!idPattern.test(cart.cartId) || seenCartIds.has(cart.cartId)) {
      throw new Error("cartId không hợp lệ hoặc bị trùng");
    }
    seenCartIds.add(cart.cartId);
    for (const line of cart.lines) {
      if (!productsBySku.has(line.sku)) {
        throw new Error("SKU không có trong catalog: " + line.sku);
      }
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new Error("Số lượng dòng giỏ phải là số nguyên dương");
      }
    }
  }
  return productsBySku;
}
```

`Map` ở đây giúp tra theo SKU thay vì quét lại toàn bộ catalog cho từng dòng giỏ. Bản thân `Map` là **index tạm cho một snapshot**; nó không phải một bảng giá độc lập và không thay thế tính nhất quán của nguồn. Một `ReadonlyMap` chỉ hạn chế thao tác qua kiểu TypeScript, không làm các object nguồn bất biến ở runtime. Người gọi phải bảo đảm snapshot không bị sửa đồng thời trong lúc dựng các projection, hoặc tạo **bản sao bảo vệ/đọc giao dịch** ở ranh giới trước bước này.

Nếu nguồn thật có nhiều kho cho cùng SKU, khóa thực thể tồn kho thường phải là `(sku, warehouseId)`. Lúc ấy không được dùng một `Map<string, Product>` như thể mỗi SKU chỉ có một lượng tồn duy nhất; phải thay đổi schema theo hợp đồng nghiệp vụ.

### 6.3. Projection phục vụ tác vụ tính giá

Đường tính giá không cần `title`, `categoryId`, `stockOnHand`, `reorderPoint` hay thông tin khách hàng. Ta chuyển các dòng giỏ thành bản ghi nhỏ chỉ chứa những trường được dùng để tính:

```ts
type PricingRow = Readonly<{
  cartId: string;
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type PricingBatch = Readonly<{
  snapshotId: string;
  cartIds: readonly string[];
  rows: readonly PricingRow[];
}>;

function buildPricingBatch(
  snapshot: SourceSnapshot,
  productsBySku: ReadonlyMap<string, Product>
): PricingBatch {
  const rows: PricingRow[] = [];

  for (const cart of snapshot.carts) {
    for (const line of cart.lines) {
      const product = productsBySku.get(line.sku);
      if (product === undefined) {
        throw new Error("Thiếu SKU đã được kiểm tra: " + line.sku);
      }
      rows.push(Object.freeze({
        cartId: cart.cartId,
        sku: line.sku,
        quantity: line.quantity,
        unitPriceMinor: product.unitPriceMinor,
      }));
    }
  }

  // Giữ cả giỏ rỗng để kết quả có tổng tiền = 0.
  const cartIds = snapshot.carts
    .map((cart) => cart.cartId)
    .sort(compareId);

  return Object.freeze({
    snapshotId: snapshot.snapshotId,
    cartIds: Object.freeze(cartIds),
    rows: Object.freeze(rows),
  });
}

type CartTotal = Readonly<{
  cartId: string;
  totalMinor: bigint;
}>;

function totalsByCart(batch: PricingBatch): readonly CartTotal[] {
  const totals = new Map<string, bigint>(
    batch.cartIds.map((id) => [id, 0n] as const)
  );

  for (const row of batch.rows) {
    const subtotal =
      BigInt(row.quantity) * BigInt(row.unitPriceMinor);
    const previous = totals.get(row.cartId);
    if (previous === undefined) {
      throw new Error("Dòng giá tham chiếu tới giỏ không tồn tại");
    }
    totals.set(row.cartId, previous + subtotal);
  }

  const result = [...totals].map(([cartId, totalMinor]) =>
    Object.freeze({ cartId, totalMinor })
  );
  result.sort((a, b) => compareId(a.cartId, b.cartId));
  return Object.freeze(result);
}
```

Vì những trường của `PricingRow` đều là số và chuỗi nguyên thủy, việc tạo bản ghi mới rồi đóng băng object/mảng bảo vệ kết quả khỏi những thay đổi qua tham chiếu đầu vào. Nếu thêm trường lồng mutable, cần xem lại việc sao chép; `Object.freeze` ở một tầng không tự đóng băng toàn bộ đồ thị.

`cartIds` được giữ riêng để một giỏ **không có dòng nào** vẫn có kết quả tổng tiền `0n`. Tránh để sự vắng mặt của dòng giỏ vô tình khiến giỏ biến mất khỏi báo cáo. Ta cũng sắp kết quả theo `cartId` thay vì ngầm dựa vào thứ tự chèn của `Map`; trong ví dụ, mã ID có bảng chữ cái kỹ thuật ASCII nên phép so sánh `<` ổn định theo quy tắc đã chọn.

### 6.4. Projection độc lập phục vụ cảnh báo tồn kho

Đường tồn kho không cần lặp qua `Cart` và hoàn toàn không dùng đơn giá:

```ts
type ReorderRow = Readonly<{
  warehouseId: string;
  sku: string;
  stockOnHand: number;
  shortfall: number;
}>;

function buildReorderRows(
  snapshot: SourceSnapshot
): readonly ReorderRow[] {
  const rows: ReorderRow[] = [];

  for (const product of snapshot.products) {
    if (product.stockOnHand < product.reorderPoint) {
      rows.push(Object.freeze({
        warehouseId: product.warehouseId,
        sku: product.sku,
        stockOnHand: product.stockOnHand,
        shortfall: product.reorderPoint - product.stockOnHand,
      }));
    }
  }

  rows.sort(
    (a, b) =>
      compareId(a.warehouseId, b.warehouseId) ||
      compareId(a.sku, b.sku)
  );
  return Object.freeze(rows);
}
```

Hai projection **không phải hai bản sao thu nhỏ giống nhau**. `PricingRow` có `cartId`, `quantity` và đơn giá; `ReorderRow` có `warehouseId`, tồn kho và lượng thiếu. Chúng được thiết kế từ **câu hỏi của tác vụ**, không từ việc sao chép các field của `Product` sang một DTO chung.

Trong ví dụ này, kết quả `shortfall` là lượng cần để đạt lại **ngưỡng `reorderPoint`**, không tự đồng nghĩa với số lượng đặt mua tối ưu. Nếu nghiệp vụ cần xét thời gian giao hàng, hàng đang trên đường, MOQ hay điểm đặt hàng khác mức tồn mục tiêu, phải bổ sung hợp đồng và dữ liệu tương ứng.

### 6.5. Chạy thử với cùng snapshot

```ts
const snapshot: SourceSnapshot = {
  snapshotId: "SNAP-7",
  products: [
    {
      sku: "A-01", title: "Chuột", categoryId: "ACCESSORY",
      warehouseId: "W-1", unitPriceMinor: 12_500,
      stockOnHand: 3, reorderPoint: 5,
    },
    {
      sku: "B-02", title: "Bàn phím", categoryId: "ACCESSORY",
      warehouseId: "W-1", unitPriceMinor: 25_000,
      stockOnHand: 12, reorderPoint: 4,
    },
  ],
  carts: [
    {
      cartId: "C-01", customerId: "U-01",
      lines: [
        { sku: "A-01", quantity: 2 },
        { sku: "B-02", quantity: 1 },
      ],
    },
    {
      cartId: "C-02", customerId: "U-02",
      lines: [{ sku: "A-01", quantity: 1 }],
    },
    { cartId: "C-03", customerId: "U-03", lines: [] },
  ],
};

const productIndex = validateAndIndex(snapshot);
const pricing = buildPricingBatch(snapshot, productIndex);
const totals = totalsByCart(pricing);
const reorder = buildReorderRows(snapshot);

console.log(totals.map((row) => [
  row.cartId, row.totalMinor.toString(),
]));
// [["C-01", "50000"], ["C-02", "12500"], ["C-03", "0"]]

console.log(reorder);
// [{ warehouseId: "W-1", sku: "A-01", stockOnHand: 3, shortfall: 2 }]

console.log(pricing.rows[0]);
// { cartId: "C-01", sku: "A-01", quantity: 2, unitPriceMinor: 12500 }
```

Để gửi `totals` qua JSON, ví dụ dùng `row.totalMinor.toString()` theo hợp đồng chuỗi thập phân. Gọi `JSON.stringify(totals)` trực tiếp sẽ lỗi vì `bigint` không được JSON hỗ trợ mặc định. Ở hệ thống thật, còn cần ghi rõ **mã tiền tệ**, thuế, giảm giá, làm tròn và cách chuyển giữa các phiên bản bảng giá.

## 7. Những phép biến đổi vừa có ích vừa có chi phí

Không có quy tắc “luôn tạo projection”. Hãy xét tổng đường xử lý:

```text
Tổng chi phí ≈ lấy dữ liệu + giải mã/kiểm tra + dựng index/projection
             + xử lý chính + kết xuất kết quả + quản lý bộ nhớ
```

Với ví dụ trên, gọi `P` là số sản phẩm, `C` là số giỏ, `L` là tổng dòng giỏ và `R` là số SKU phải bổ sung:

| Bước | Thời gian ước lượng | Bộ nhớ thêm | Ghi chú |
| --- | --- | --- | --- |
| Xác thực và tạo `Map<sku, product>` | `O(P + C + L)` kỳ vọng | `O(P + C)` cho index/set | Giả định hash lookup chi phí trung bình ổn định |
| Dựng `PricingBatch` | `O(L + C log C)` | `O(L + C)` | Gồm sắp ID giỏ |
| Tính tổng từng giỏ | `O(L + C log C)` kỳ vọng | `O(C)` | Cộng `bigint` còn phụ thuộc độ lớn bit của số |
| Lọc và sắp cảnh báo tồn kho | `O(P + R log R)` | `O(R)` | Chỉ ghi ra những bản ghi thiếu hàng |

Các công thức được dùng để **so sánh sơ bộ**, không thay thế phép đo thực tế. Một pipeline làm cùng phép toán một lần trên 50 dòng có thể chạy tốt nhất với object ban đầu. Nếu tính hàng trăm báo cáo từ một snapshot có hàng triệu dòng, việc dựng index/projection **một lần rồi tái sử dụng có kiểm soát** có thể có lợi hơn việc đi lại các quan hệ nhiều lần.

Một chi phí dễ bị bỏ quên là **sao chép các trường không dùng**. Nếu `Product` có ảnh, mô tả, lịch sử giá và metadata lớn, đưa toàn bộ các trường đó vào mỗi dòng giá nhân bản dữ liệu lạnh, làm tăng cấp phát và lượng dữ liệu GC phải quản lý. Projection chỉ lấy trường cần thiết sẽ rõ nghĩa hơn; ở quy mô lớn, có thể chuyển tiếp sang biểu diễn cột.

## 8. Khi nào cần sắp xếp, nhóm và tạo index?

Lựa chọn cấu trúc chỉ hiệu quả khi phù hợp cách sử dụng:

- **Tra một sản phẩm theo SKU nhiều lần:** dùng index `Map<sku, product>` cho snapshot thay vì quét toàn bộ catalog sau mỗi dòng.
- **Quét tất cả sản phẩm để tìm hàng thiếu:** chỉ cần một lượt qua các bản ghi; tạo thêm hash map chỉ để quét mọi phần tử thường không có lợi.
- **Tính tổng cho nhiều giỏ:** nhóm theo `cartId` hoặc duyệt từng giỏ nếu dữ liệu đã nhóm; đừng tạo nhóm rồi sắp lại nhiều lần nếu thứ tự không cần thiết.
- **Trả danh sách quyết định:** nếu kết quả cần thứ tự ổn định, đặt khóa sắp xếp rõ ràng và thực hiện sắp trong phạm vi cần thiết.
- **Join nhiều tập:** cân nhắc làm index theo khóa chung một lần; tránh `find` trên cả mảng sản phẩm trong mỗi vòng lặp giỏ khiến chi phí có thể gần `O(L×P)`.

Một phép biến đổi data-oriented tốt không chỉ “đọc dữ liệu nhanh”, mà còn thể hiện **điều kiện hợp lệ và ý nghĩa của kết quả**. Nếu `sku` trùng trong catalog, việc một `Map` vô tình giữ bản ghi cuối mà không báo lỗi có thể tạo ra sai lệch giá. Vì vậy, ví dụ kiểm tra trùng khóa thay vì dựa vào chi tiết thứ tự input.

## 9. Thiết kế theo tác vụ không có nghĩa làm mất mô hình nghiệp vụ

Có những quy tắc cần được quản lý ở **nguồn có thẩm quyền**, không được sao chép rời rạc vào mọi projection:

1. **Danh tính và quan hệ:** SKU đại diện cho sản phẩm nào, `cartId` thuộc giỏ nào, cách xử lý sản phẩm ngừng bán.
2. **Vòng đời:** giá có hiệu lực từ khi nào, tồn kho thuộc kho và thời điểm nào, giỏ đã được chốt hay chưa.
3. **Giao dịch:** trừ tồn kho, tạo đơn hàng và ghi thanh toán có thể cần cập nhật nguyên tử giữa nhiều thực thể.
4. **Quyền truy cập:** một projection thiếu thông tin bảo mật không có nghĩa nó tự được phép công bố cho mọi caller.
5. **Quy tắc nghiệp vụ:** thuế, khuyến mại, hoàn tiền và làm tròn cần hợp đồng riêng; một `PriceRow` tối giản không thể tự suy ra toàn bộ quy tắc đó.

Điều này dẫn đến một phân tách thực dụng:

> Mô hình miền giữ **ý nghĩa và bất biến**; các task projection giữ **trường và layout cần cho phép tính**; lớp điều phối giữ **I/O, giao dịch, phiên bản và quyền sử dụng kết quả**.

Chúng liên hệ với nhau qua những phép chuyển đổi có thể kiểm thử. Nếu một tác vụ chỉ là đọc đơn giản, lớp projection có thể không cần tồn tại. **Số lượng mô hình phải phản ánh nhu cầu thật**, không tăng theo một khuôn kiến trúc máy móc.

## 10. Tính nhất quán giữa snapshot và dữ liệu dẫn xuất

Khi nhân một dòng giỏ với giá sản phẩm, ta đã kết hợp **hai nguồn thông tin**. Nếu giỏ đến từ thời điểm `t1` nhưng giá đến từ `t2`, liệu đó có phải kết quả mong muốn?

Trong ví dụ trên, `snapshotId` được giả định định danh **toàn bộ tập dữ liệu được đọc nhất quán**. Chỉ thêm trường ID vào một object không làm phép đọc trở nên nguyên tử: hệ thống lấy dữ liệu phải bảo đảm cùng snapshot/giao dịch hoặc chính sách phiên bản tương đương. Nếu giá và tồn kho có nguồn phiên bản độc lập, có thể cần giữ cả `catalogRevision` và `inventoryRevision`, cùng quy tắc ghép hợp lệ.

| Trường hợp | Nguy cơ | Thiết kế cần cân nhắc |
| --- | --- | --- |
| Giá đổi giữa lúc tính tổng | Cùng giỏ có các dòng dùng hai bảng giá khác nhau | Đọc giá từ cùng revision hoặc snapshot được chốt |
| Tồn kho đổi sau khi dựng cảnh báo | Danh sách thiếu hàng trở nên cũ | Gắn timestamp/version, làm mới hoặc chấp nhận tính gần đúng |
| Cache projection sống quá lâu | Người dùng nhìn kết quả khác nguồn hiện hành | TTL, version key hoặc vô hiệu hóa theo sự kiện |
| Đơn đã thanh toán được tính lại bằng giá hôm nay | Báo cáo lịch sử bị sai | Lưu `unitPriceAtSale` và dữ liệu chốt theo nghiệp vụ |
| Hai worker cùng sửa một buffer dẫn xuất | Reader thấy giá trị nửa cũ nửa mới | Quyền sở hữu độc quyền, snapshot bất biến hoặc đồng bộ |

**Projection có thể là dữ liệu dẫn xuất theo phiên bản**, không nên bị xem là bản ghi “sự thật mới” chỉ vì nó chứa ít trường và xử lý nhanh. Nếu cần cập nhật nguồn, lớp điều phối phải thực thi lại quy tắc nghiệp vụ và giao dịch thích hợp.

## 11. Chọn AoS, SoA hay cấu trúc kết hợp

`PricingRow[]` ở ví dụ là **mảng các object**, tiện cho việc diễn giải và kiểm thử. Nhưng khi chạy phép nhân giá × số lượng cho hàng triệu dòng, đường xử lý nóng có thể không cần object cho từng dòng.

Một dạng **SoA (Structure of Arrays)** có thể dùng:

```ts
type PriceColumns = Readonly<{
  cartIndex: Int32Array;
  quantity: Float64Array;
  unitPriceMinor: Float64Array;
}>;

function toPriceColumns(
  rows: readonly PricingRow[],
  cartIdToIndex: ReadonlyMap<string, number>
): PriceColumns {
  const cartIndex = new Int32Array(rows.length);
  const quantity = new Float64Array(rows.length);
  const unitPriceMinor = new Float64Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const index = cartIdToIndex.get(row.cartId);
    if (index === undefined || !Number.isInteger(index) ||
        index < 0 || index > 0x7FFF_FFFF) {
      throw new Error("cartIndex không hợp lệ");
    }
    cartIndex[i] = index;
    quantity[i] = row.quantity;
    unitPriceMinor[i] = row.unitPriceMinor;
  }
  return { cartIndex, quantity, unitPriceMinor };
}
```

Ở đây, `cartIdToIndex` là ánh xạ ID đã được xây dựng theo **cùng phiên bản danh sách giỏ**, không được tự tái sử dụng sau khi sắp xếp/xóa giỏ mà không cập nhật mapping. Các cột phải có cùng số phần tử và chỉ số `i` ở ba cột phải mô tả **cùng một dòng giá**.

Một `Float64Array` lưu chính xác các giá trị nguyên thuộc miền số nguyên an toàn của JavaScript, nhưng **phép nhân/tổng bằng số thực** vẫn có thể mất chính xác khi kết quả vượt giới hạn. Nếu hợp đồng yêu cầu tính tiền chính xác với giá trị lớn, phải giữ phép cộng bằng `bigint`, dùng các cột số nguyên trong miền đã chứng minh an toàn, hoặc dùng biểu diễn tiền có kiểm tra tràn phù hợp. Ví dụ SoA này chỉ minh họa **layout**, không tự thay thế cách tính `bigint` đã được lựa chọn.

| Biểu diễn | Thích hợp khi | Đánh đổi |
| --- | --- | --- |
| **Object/AoS**: `PricingRow[]` | Cần thao tác từng dòng, dễ debug, khối lượng vừa | Object và tham chiếu có overhead; dữ liệu có thể phân tán |
| **SoA**: các cột số | Quét vài trường trên tập dữ liệu lớn, xử lý theo lô | Cần giữ cùng chỉ số, schema và quyền sở hữu các buffer |
| **Mảng phẳng xen kẽ** | Thường cần tất cả trường số của một dòng cùng lúc | Offset tính tay; quét một trường có stride |
| **Index + các vùng dữ liệu** | Vừa cần tra theo ID vừa cần quét theo cột | Tốn bộ nhớ index, cập nhật/đồng bộ phức tạp hơn |
| **View lồng cho API** | Giao diện đọc một thực thể đầy đủ | Không nhất thiết tốt cho quét số lớn |

Một chương trình thực tế có thể dùng **object để nhận và biểu diễn nghiệp vụ**, **projection dạng hàng để kiểm tra**, rồi chỉ **một vài batch nóng** chuyển thành cột nguyên thủy. Điều cần đo là lợi ích sau khi cộng cả chi phí chuyển đổi và cấp phát.

## 12. Liên hệ ECS và SIMD

**ECS (Entity Component System)** cũng thể hiện tư duy tổ chức dữ liệu theo **hệ thống xử lý**, không nhất thiết theo cây object đối tượng. Một hệ thống chuyển động cần `Position` và `Velocity`, không cần `DisplayName`, `Inventory` hay `QuestHistory`; vì vậy, việc gom component cần cho vòng cập nhật có thể giảm truy cập dữ liệu lạnh.

Tuy vậy, ECS có những trách nhiệm riêng:

- Bảo toàn ánh xạ entity ID ↔ vị trí lưu component.
- Xử lý thêm/xóa component, thay đổi archetype hoặc chunk.
- Điều phối quyền đọc/ghi giữa nhiều system khi chạy song song.
- Duy trì bất biến nghiệp vụ không nằm trọn trong một system.

**SIMD** có thể hữu ích cho phép toán cùng loại trên cột số liên tiếp, ví dụ tính nhiệt độ hiệu chỉnh hay tọa độ trong một batch. Nhưng SIMD không giải quyết mọi loại tác vụ: tra SKU chuỗi, kiểm tra xung đột phiên bản, chọn quy tắc khuyến mại nhiều nhánh và giao dịch database không tự nhanh hơn chỉ nhờ đổi sang SoA.

Mục tiêu là **tách phần phụ thuộc dữ liệu và điều kiện phức tạp ra trước khi vào vòng tính nóng**, nếu làm vậy không đổi ngữ nghĩa. Bước chuẩn bị có thể đắt nhưng chỉ thực hiện một lần; vòng xử lý trên một snapshot mới có cơ hội tận dụng locality và vectorization. Trình biên dịch/runtime có dùng SIMD thật hay không phải được xác nhận bằng đo đạc và công cụ phù hợp.

## 13. Kiểm thử một thiết kế hướng tác vụ

Kiểm thử không chỉ hỏi “các con số có đúng không?” mà còn hỏi “**projection có giữ đúng ý nghĩa của nguồn và không làm hỏng trạng thái không?**”.

| Tình huống | Điều kiện cần xác nhận |
| --- | --- |
| Hai sản phẩm cùng SKU trong snapshot | Bị từ chối; không chọn bản tùy theo thứ tự nhập |
| Dòng giỏ tham chiếu SKU không có | Trả lỗi rõ, không âm thầm tính giá `0` |
| `quantity = 0`, âm, lẻ hoặc vượt số nguyên an toàn | Bị từ chối theo hợp đồng |
| Giá, tồn kho, ngưỡng đặt thêm âm hoặc không phải số nguyên an toàn | Bị từ chối |
| Giỏ không có dòng | Vẫn có kết quả tổng tiền bằng `0n` |
| Một giỏ có hai dòng cùng SKU | Tổng tiền cộng cả hai dòng theo chính sách đã định |
| Danh sách giỏ được hoán vị nhưng cùng dữ liệu hợp lệ | Kết quả tổng tiền theo ID không đổi |
| Một sản phẩm có tồn kho dưới ngưỡng | Cảnh báo đúng `shortfall = reorderPoint - stockOnHand` |
| Một sản phẩm tồn bằng ngưỡng | Không xuất hiện trong cảnh báo |
| Caller sửa sản phẩm sau khi projection đã hoàn tất | Các bản ghi projection đã tạo không thay đổi |
| Hai bộ dữ liệu có cùng `snapshotId` nhưng nội dung khác nhau | Hệ thống nguồn phải ngăn sự mâu thuẫn về phiên bản; tên ID không tự xác thực nội dung |
| Biên trả JSON cho tổng tiền `bigint` | Chuyển thành chuỗi hoặc định dạng tiền rõ ràng |

Một số kiểm tra ngắn, sử dụng các hàm ở mục 6:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const totalsText = totals.map(
  (row) => [row.cartId, row.totalMinor.toString()]
);
assert(
  JSON.stringify(totalsText) ===
    JSON.stringify([
      ["C-01", "50000"], ["C-02", "12500"], ["C-03", "0"],
    ]),
  "Tổng tiền hoặc thứ tự giỏ không đúng"
);

assert(reorder.length === 1, "Phải có đúng một cảnh báo");
assert(reorder[0].sku === "A-01" && reorder[0].shortfall === 2,
  "Lượng thiếu hàng không đúng");

const firstPrice = pricing.rows[0].unitPriceMinor;
// Projection có object riêng; input gốc được phép thay ở thời điểm khác.
(snapshot.products as Product[])[0] = {
  ...snapshot.products[0],
  unitPriceMinor: 1,
};
assert(pricing.rows[0].unitPriceMinor === firstPrice,
  "Projection không được giữ alias tới object nguồn");
```

Đoạn cuối cố ý cho thấy **đầu ra đã tạo là một snapshot độc lập ở các trường được dùng**; nó không khuyến khích sửa nguồn giữa lúc nhiều projection đang được tạo. Nếu dùng snapshot thật sự bất biến, test có thể thay bằng việc dựng **một bản snapshot mới** rồi so sánh kết quả cũ với kết quả mới, tránh ép kiểu để ghi.

Các kiểm thử tính chất (*property-based*) có thể bổ sung: tổng của từng giỏ bằng tổng các dòng tương ứng, thứ tự input không làm đổi kết quả theo giá trị, cảnh báo chỉ chứa sản phẩm dưới ngưỡng và `PricingBatch.snapshotId` đúng bằng phiên bản nguồn. Hàm `buildReorderRows` hiện chỉ trả danh sách dòng; **nếu cache hoặc công bố cảnh báo tồn kho độc lập**, hãy bọc danh sách đó trong một kết quả có `snapshotId` và kiểm thử phiên bản đi kèm. Khi có cả pipeline giao dịch, cần kiểm thử tích hợp về phiên bản nguồn và nhất quán dữ liệu ở lúc đọc.

## 14. Khi nào không nên tạo thêm biểu diễn?

Một số dấu hiệu cho thấy thiết kế theo tác vụ cần được áp dụng có chừng mực:

1. **Tác vụ ít khi chạy:** dựng index/SoA chỉ để xử lý vài bản ghi mỗi giờ có thể làm mã phức tạp mà không cải thiện trải nghiệm.
2. **Nguồn thay đổi liên tục:** cache projection phải được làm mới nhiều đến mức chi phí giữ nhất quán lớn hơn lợi ích.
3. **Tác vụ cần toàn bộ object:** nếu gần như mọi trường đều được dùng, projection chỉ lặp lại hình dạng nguồn và tạo cấp phát thừa.
4. **Đường xử lý phụ thuộc I/O:** thời gian network/database lấn át CPU; nên giảm N+1 query, gom I/O hoặc thay đổi index lưu trữ trước khi tối ưu layout trong RAM.
5. **Khó bảo toàn hợp đồng:** nhiều cột và mapping tự quản có thể gây lỗi ghép nhầm thực thể; kiểu dữ liệu giàu ngữ nghĩa có thể an toàn hơn.
6. **Không đo được nút thắt:** nếu chưa có baseline, việc đổi kiểu dữ liệu hàng loạt có thể tối ưu nhầm phần không quan trọng.

Một projection **chỉ được lưu lâu dài khi có lý do**: nhiều tác vụ đọc đi đọc lại, có chính sách snapshot/version rõ ràng và đã đo thấy lợi ích. Nếu chỉ được dùng một lần, có thể tạo dữ liệu cục bộ rồi hủy sau xử lý; nếu cần chia sẻ, có thể dùng cấu trúc bất biến hoặc chuyển quyền sở hữu phù hợp.

## 15. Hướng dẫn quyết định theo từng bước

| Bước | Câu hỏi | Sản phẩm đầu ra |
| --- | --- | --- |
| 1. Xác định công việc | Mục tiêu và điều kiện đúng/sai là gì? | Hợp đồng kết quả, ví dụ đầu vào/đầu ra |
| 2. Liệt kê trường | Trường nào thực sự được đọc/ghi? | Ma trận read/write set |
| 3. Chỉ ra truy cập | Quét tuần tự, tra theo ID, nhóm theo khóa hay join? | Mẫu truy cập và chi phí dự kiến |
| 4. Chọn ranh giới | Snapshot nào, ai giữ quyền ghi, có I/O ở đâu? | API chuẩn bị và API xử lý riêng |
| 5. Chọn biểu diễn đơn giản nhất | Object nhỏ, record gọn, Map hay các cột số? | Cấu trúc dữ liệu vừa đủ cho task |
| 6. Kiểm thử bất biến | Trùng khóa, thiếu tham chiếu, sai miền, thứ tự, lỗi? | Bộ test theo hợp đồng |
| 7. Đo trên workload thật | Chi phí chuẩn bị, xử lý, cấp phát, GC, cache? | Cơ sở quyết định tối ưu |
| 8. Tối ưu có kiểm soát | Cần batch, SoA, ECS/SIMD hay caching không? | Phiên bản mới và số đo so sánh |

Thứ tự này giúp tránh hai cực đoan: **chỉ thiết kế lớp nghiệp vụ mà bỏ quên đường xử lý nóng**, hoặc **vội chuyển mọi thứ thành buffer số rồi đánh mất ngữ nghĩa, tính an toàn và khả năng bảo trì**.

## 16. Bài tập vận dụng

Một nền tảng học trực tuyến có **Courses**, **Students**, **Enrollments**, **Lessons** và **ActivityEvents**. Hai tác vụ cần chạy:

- **Tác vụ A:** mỗi giờ tính tỷ lệ hoàn thành từng khóa học để hiển thị trên dashboard.
- **Tác vụ B:** khi sinh viên đăng nhập, liệt kê 10 bài học tiếp theo mà sinh viên chưa hoàn thành.

Hãy thực hiện:

1. Vẽ cây object nghiệp vụ điển hình có thể được sử dụng cho hai tác vụ. Chỉ ra những tham chiếu hoặc trường nào từng tác vụ thật sự cần; những trường nào là dữ liệu lạnh.
2. Thiết kế **hai task projection khác nhau**, mỗi projection có các trường đủ để tạo kết quả mà không sao chép toàn bộ `Course`, `Student` và `Lesson`.
3. Với tác vụ A, chọn biểu diễn quan hệ theo `courseId`, `studentId`, `lessonId` và bản ghi hoàn thành. Cân nhắc `Map`, nhóm theo khóa, bitset hay mảng số; nêu điều kiện áp dụng.
4. Với tác vụ B, quy định cách tìm bài tiếp theo và thứ tự kết quả (ví dụ `position`, rồi `lessonId`), xử lý bài học bị ẩn hoặc chưa được mở khóa.
5. Chọn nguồn sự thật và phiên bản cho mỗi projection. Nếu trạng thái hoàn thành đổi trong lúc dashboard đang tính, hợp đồng yêu cầu snapshot hay cho phép kết quả gần đúng?
6. Viết phép biến đổi có đầu vào/đầu ra rõ, tách I/O khỏi tính toán, và tạo test về tham chiếu thiếu, trùng khóa, dữ liệu sai miền, thứ tự kết quả, tính nhất quán.
7. Giả sử có 2 triệu sự kiện hoạt động mỗi ngày, hãy so sánh: đi theo cây object cho mỗi sự kiện; lập index theo ID; chuẩn bị batch theo cột; dùng bitmap hoàn thành. Đưa ra benchmark gồm cả thời gian tạo projection, cấp phát và độ trễ truy vấn.
8. Chỉ ra một tình huống **không cần** tạo projection mới; giải thích dựa trên mức sử dụng, quy mô dữ liệu và tính đơn giản của API.

**Tự kiểm tra:** một thiết kế đúng cần nói rõ dữ liệu nào có thẩm quyền, dữ liệu nào là dẫn xuất, phiên bản nào đang dùng, phép xử lý có quyền sửa gì và kết quả được sắp xếp/tính toán theo quy tắc nào. Việc “ít object hơn” chỉ là một khả năng tối ưu, **không phải định nghĩa của thiết kế theo dữ liệu**.

**Ghi nhớ:** tổ chức dữ liệu phục vụ tác vụ là bắt đầu từ **công việc và mẫu truy cập** rồi chọn một biểu diễn vừa đủ để thực hiện phép biến đổi đó. Mô hình nghiệp vụ giữ ngữ nghĩa và bất biến; projection giúp đường tính rõ phụ thuộc, giảm thao tác thừa và có cơ hội cải thiện locality. Kết hợp hợp đồng sở hữu, snapshot và phép đo toàn pipeline để quyết định khi nào cần index, dữ liệu cột, ECS, batch hoặc SIMD — thay vì sao chép nguyên hình dạng lớp nghiệp vụ vào mọi công đoạn.
