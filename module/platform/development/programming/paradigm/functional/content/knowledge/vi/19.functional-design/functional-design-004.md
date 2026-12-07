# Giữ quy tắc nghiệp vụ độc lập cơ sở dữ liệu, mạng và giao diện

Một hệ thống bán hàng có thể nhận đơn qua website hôm nay, ứng dụng di động ngày mai và một tiến trình chạy theo lịch trong tương lai. Cơ sở dữ liệu có thể chuyển từ PostgreSQL sang một dịch vụ lưu trữ khác; API tồn kho có thể đổi nhà cung cấp. Nhưng quy tắc **“không được bán số lượng vượt tồn kho khả dụng”**, **“số lượng phải là số nguyên dương”** hay **“tổng tiền phải nằm trong hạn mức”** vẫn là những quyết định nghiệp vụ cốt lõi.

Trong thiết kế bằng hàm (*functional design*), ta cố gắng diễn đạt những quyết định đó thành **hàm thuần nhận dữ liệu và trả kết quả**, không cần biết dữ liệu đến từ HTTP, bảng SQL hay giao diện nào. Việc lấy dữ liệu, ghi kết quả và giao tiếp với thế giới bên ngoài được đưa ra **ranh giới tác dụng phụ** có hợp đồng rõ ràng.

Bài thuộc chương **Thiết kế bằng hàm** của module **FUNCTIONAL_PROGRAMMING**. Chủ đề liên hệ trực tiếp đến pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, `Result`/`Option`, Functor/Monad, đệ quy và lazy evaluation. Mục tiêu không phải tuyên bố một kiến trúc luôn tốt nhất, mà là biết **nơi nào thuộc quy tắc nghiệp vụ, nơi nào thuộc I/O và làm sao giữ ranh giới đó trong mã thực tế**.

Sau bài này, người học có thể:

- Giải thích nguyên tắc **functional core, imperative shell** và quan hệ với **ports and adapters**.
- Thiết kế một quyết định nghiệp vụ thành hàm có đầu vào/đầu ra tường minh, không gọi DB, mạng hay UI.
- Dùng kiểu dữ liệu, `Result` và dữ liệu bất biến để biểu diễn kết quả cùng trường hợp từ chối nghiệp vụ.
- Đặt các thao tác bên ngoài sau những **port** nhỏ, tiêm triển khai qua hàm bậc cao hoặc đối tượng phụ thuộc.
- Tổ chức use case đọc trạng thái, gọi lõi thuần rồi thực hiện ghi, nhưng không nhầm quyết định thuần với giao dịch bền vững.
- Kiểm thử quy tắc nghiệp vụ không cần cơ sở dữ liệu, đồng thời biết những gì vẫn cần kiểm thử tích hợp.

## 1. Nhận diện vấn đề: quy tắc bị khóa chặt vào I/O

Hãy xem một cách tổ chức dễ gặp:

```ts
async function submitOrder(req: any, res: any) {
  const stock = await database.query(
    "SELECT available, price_cents FROM stock WHERE sku = ?",
    [req.body.sku]
  );

  if (req.body.quantity <= 0) {
    return res.status(422).json({ message: "Số lượng không hợp lệ" });
  }

  if (stock[0].available < req.body.quantity) {
    return res.status(409).json({ message: "Không đủ hàng" });
  }

  const total = stock[0].price_cents * req.body.quantity;

  await database.insert("orders", {
    sku: req.body.sku,
    quantity: req.body.quantity,
    total
  });

  return res.status(201).json({ total });
}
```

Đoạn mã là **mã minh họa**, không gắn với một thư viện DB/HTTP cụ thể. Nó làm được một phần công việc, nhưng nhiều trách nhiệm nằm chung một nơi:

1. Đọc dữ liệu request theo cấu trúc của HTTP.
2. Truy vấn bảng và tên cột riêng của database.
3. Kiểm tra quy tắc số lượng và tồn kho.
4. Tính tổng tiền.
5. Ghi đơn.
6. Chọn HTTP status và định dạng response.

Kết quả là muốn kiểm thử “đặt 6 nhưng còn 2 phải bị từ chối” có thể phải dựng request/response giả, kết nối DB hoặc giả lập một thư viện truy vấn. Khi thay giao diện, quy tắc nghiệp vụ dễ bị **sao chép** ở nhiều handler. Khi thay cấu trúc bảng, mã kiểm tra nghiệp vụ cũng phải sửa theo.

Đoạn mã còn có các vấn đề không thể bỏ qua trong hệ thống thật: chưa xác thực kiểu runtime, thiếu kiểm tra tràn số tiền, chưa bảo đảm tồn kho không thay đổi giữa lúc đọc và ghi, chưa có cơ chế chống gửi trùng. **Tách hàm thuần là một cải tiến về khả năng suy luận, nhưng không tự giải quyết mọi vấn đề giao dịch**.

## 2. Nguyên tắc: functional core, imperative shell

**Functional core** là phần nhận dữ liệu đã được diễn giải theo ngữ nghĩa nghiệp vụ rồi **trả giá trị hoặc quyết định**, không trực tiếp gọi mạng, truy cập DB, đọc đồng hồ hay thay đổi UI. **Imperative shell** chịu trách nhiệm tiếp nhận đầu vào, thực hiện I/O, điều phối và chuyển kết quả ra môi trường bên ngoài.

```mermaid
flowchart TD
    UI["Web, Mobile, CLI"] --> AD["Adapter đầu vào"]
    AD --> UC["Use case: điều phối"]
    UC --> CORE["Lõi thuần: quy tắc nghiệp vụ"]
    UC --> P1["Port đọc tồn kho"]
    UC --> P2["Port ghi đơn"]
    P1 --> A1["Adapter HTTP / DB"]
    P2 --> A2["Adapter transaction / DB"]
    UC --> OUT["Result của use case"]
    OUT --> AD
    AD --> UI
```

Một quy trình thường là:

```text
Input từ ngoài
    → phân tích và xác thực hình dạng dữ liệu
    → lấy dữ liệu trạng thái qua port
    → gọi hàm nghiệp vụ thuần
    → nếu hợp lệ, yêu cầu thực hiện hiệu ứng qua port
    → dịch kết quả thành HTTP/UI/event
```

**Chiều phụ thuộc của mã rất quan trọng:** mô-đun quy tắc nghiệp vụ không import `express`, driver SQL, `fetch`, DOM hay SDK vendor. Những module bên ngoài có thể import hoặc gọi lõi nghiệp vụ, không phải ngược lại.

**Tách theo bản chất hành vi, không phải đặt tên thư mục.** Một file tên `domain.ts` nhưng gọi `fetch()` và `database.save()` trong lúc ra quyết định vẫn phụ thuộc hạ tầng. Ngược lại, một hàm thuần có thể nằm trong module nhỏ mà chưa cần một cấu trúc thư mục đồ sộ.

## 3. Ba loại trách nhiệm cần tách

| Trách nhiệm | Câu hỏi cần trả lời | Ví dụ | Vị trí thích hợp |
| --- | --- | --- | --- |
| **Quy tắc nghiệp vụ** | Dữ liệu này có được chấp nhận không? Kết quả toán học/nghiệp vụ là gì? | Tồn kho nhỏ hơn số lượng yêu cầu → từ chối | Hàm thuần trong lõi |
| **Điều phối use case** | Cần gọi những bước nào và theo thứ tự nào? | Đọc snapshot → kiểm tra → yêu cầu ghi | Application/service |
| **Chi tiết hạ tầng/UI** | Làm thế nào đọc, ghi hoặc trình bày dữ liệu? | SQL, HTTP, UI component, logger | Adapter bên ngoài |

Có những trường hợp **quy tắc nghiệp vụ phụ thuộc dữ liệu bên ngoài**, ví dụ tồn kho hiện tại hoặc tỷ giá theo thời điểm. Việc phụ thuộc **giá trị dữ liệu** không đồng nghĩa hàm quyết định phải tự phụ thuộc **cách lấy dữ liệu**.

Thay vì:

```ts
async function canPurchase(sku: string, quantity: number) {
  const stock = await fetchStockFromVendor(sku);
  return quantity <= stock.available;
}
```

hãy tách:

```ts
const canPurchase = (
  quantity: number,
  available: number
): boolean => quantity <= available;
```

Application đọc `available` từ nơi thích hợp rồi **truyền giá trị vào hàm thuần**. Hàm nghiệp vụ lúc đó có thể được kiểm thử trên các giá trị `quantity` và `available` mà không cần kết nối mạng.

Tuy nhiên, `canPurchase` chỉ là một **phép kiểm tra trên snapshot**. Nó không khóa, giữ chỗ hoặc thay đổi tồn kho. Phần ghi bền vững vẫn cần xử lý tính nhất quán.

## 4. Định nghĩa hợp đồng miền dữ liệu bằng kiểu rõ ràng

Ta xây một ví dụ đơn hàng có một dòng sản phẩm. Giả sử các adapter đã kiểm tra cấu trúc dữ liệu bên ngoài trước khi truyền vào lõi.

```ts
type PlaceOrderCommand = Readonly<{
  sku: string;
  quantity: number;
  requestId: string;
}>;

type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
  version: number;
}>;

type OrderPolicy = Readonly<{
  maxQuantity: number;
  maxTotalCents: number;
}>;

type OrderDraft = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
  expectedStockVersion: number;
}>;
```

Các kiểu có chủ đích:

- `PlaceOrderCommand` đại diện **ý định nghiệp vụ**, không chứa `Request`, `Response` hay tên cột SQL.
- `StockSnapshot` là ảnh chụp **trạng thái hiện có**, được cung cấp từ bên ngoài.
- `OrderPolicy` là quy tắc cấu hình có thể thay đổi theo sản phẩm/chính sách, được truyền **tường minh**, không đọc biến toàn cục ẩn.
- `OrderDraft` là **quyết định được chuẩn bị**. Nó không có nghĩa đơn đã được lưu hoặc hàng đã được giữ.

Lưu ý `unitPriceCents` dùng **đơn vị tiền nhỏ nhất** dưới dạng số nguyên để tránh một số rủi ro số dấu phẩy động. Nhưng `number` của JavaScript vẫn có giới hạn **số nguyên an toàn**, vì vậy phải kiểm tra các phép tính. Trong nghiệp vụ tiền tệ phức tạp có thể cần kiểu `Money`, định danh tiền tệ và các quy tắc làm tròn.

### Dùng `Result` thay vì trộn lỗi domain với ngoại lệ hạ tầng

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> => ({
  ok: true,
  value
});

const err = <E>(error: E): Result<never, E> => ({
  ok: false,
  error
});
```

Lỗi domain có mã và thông tin nghiệp vụ:

```ts
type DomainError =
  | Readonly<{
      kind: "invalid_quantity";
      min: number;
      max: number;
      received: number;
    }>
  | Readonly<{
      kind: "out_of_stock";
      sku: string;
      requested: number;
      available: number;
    }>
  | Readonly<{
      kind: "total_limit_exceeded";
      maxTotalCents: number;
      calculatedCents: number;
    }>
  | Readonly<{
      kind: "invalid_calculation";
    }>;
```

Ở đây lỗi `invalid_quantity` khác `out_of_stock` về cách xử lý; `total_limit_exceeded` còn mang số tiền tính được. Những mã này **không phụ thuộc văn bản dịch sang tiếng Việt hay tiếng Anh**, cũng không ép lõi lựa chọn HTTP status.

`Readonly` hỗ trợ hạn chế sửa thuộc tính **ở cấp kiểu TypeScript**, không tự `Object.freeze()` tại runtime. Tính bất biến thực tế còn phụ thuộc cách dữ liệu được chia sẻ và cách adapter xử lý tham chiếu.

## 5. Viết quyết định nghiệp vụ như một hàm thuần

Quy tắc mẫu:

- Số lượng phải là số nguyên an toàn từ `1` đến giới hạn chính sách.
- Số lượng yêu cầu không được vượt tồn kho trong snapshot.
- Tổng tiền phải là số nguyên an toàn, không vượt hạn mức.
- Nếu hợp lệ, trả **bản dự thảo** gắn phiên bản tồn kho đã đọc.

```ts
function prepareOrder(
  command: PlaceOrderCommand,
  stock: StockSnapshot,
  policy: OrderPolicy
): Result<OrderDraft, DomainError> {
  const { quantity, sku } = command;

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > policy.maxQuantity
  ) {
    return err({
      kind: "invalid_quantity",
      min: 1,
      max: policy.maxQuantity,
      received: quantity
    });
  }

  if (quantity > stock.available) {
    return err({
      kind: "out_of_stock",
      sku,
      requested: quantity,
      available: stock.available
    });
  }

  const totalCents = quantity * stock.unitPriceCents;

  if (!Number.isSafeInteger(totalCents) || totalCents < 0) {
    return err({ kind: "invalid_calculation" });
  }

  if (totalCents > policy.maxTotalCents) {
    return err({
      kind: "total_limit_exceeded",
      maxTotalCents: policy.maxTotalCents,
      calculatedCents: totalCents
    });
  }

  return ok({
    sku,
    quantity,
    totalCents,
    expectedStockVersion: stock.version
  });
}
```

Gọi trực tiếp bằng dữ liệu:

```ts
const policy: OrderPolicy = {
  maxQuantity: 10,
  maxTotalCents: 100000
};

const command: PlaceOrderCommand = {
  sku: "PEN-01",
  quantity: 3,
  requestId: "request-123"
};

const stock: StockSnapshot = {
  sku: "PEN-01",
  available: 8,
  unitPriceCents: 5000,
  version: 12
};

prepareOrder(command, stock, policy);
// Ok({
//   sku: "PEN-01",
//   quantity: 3,
//   totalCents: 15000,
//   expectedStockVersion: 12
// })
```

Với cùng dữ liệu đầu vào, hàm tạo cùng kết quả; nó không đọc mạng, ghi DB, phát sự kiện hay thay đổi UI.

**Tiền điều kiện cần rõ:** `stock` phải là snapshot **đã kiểm tra hợp lệ và đúng SKU của `command`**; `policy` phải được kiểm tra khi nạp cấu hình. Cụ thể `stock.available`, `stock.unitPriceCents`, `stock.version`, `policy.maxQuantity` và `policy.maxTotalCents` phải là những số nguyên an toàn phù hợp hợp đồng. Các adapter/application chịu trách nhiệm **xác thực dữ liệu từ bên ngoài** và bảo đảm khớp SKU trước khi gọi hàm. Nếu miền nghiệp vụ không thể bảo đảm các tiền điều kiện ấy, cần biểu diễn thêm lỗi tương ứng hoặc dùng kiểu đã xác thực/constructor thông minh.

### Tính thuần không có nghĩa hoàn toàn không dùng trạng thái

Hàm trên **sử dụng trạng thái tồn kho** làm đầu vào. Điểm khác biệt nằm ở chỗ trạng thái được **truyền vào tường minh** thay vì được truy cập ẩn qua một biến toàn cục hoặc một lời gọi API. Nó không sửa snapshot:

```ts
const result = prepareOrder(command, stock, policy);

// stock.available vẫn là 8 theo thiết kế; không có lệnh ghi.
// Kết quả có kiểu Result, không phải một giao dịch đã commit.
```

Giữ dữ liệu bất biến cho phép so sánh “trước/sau” và tái chạy quyết định với cùng snapshot trong kiểm thử hoặc phân tích sự kiện.

## 6. Đừng để dữ liệu hạ tầng lọt nguyên vào miền nghiệp vụ

Database có thể lưu:

```text
stock_items:
  item_code       VARCHAR
  qty_on_hand     INTEGER
  unit_price_minor BIGINT
  row_version     BIGINT
```

Một API tồn kho có thể trả:

```json
{
  "product_code": "PEN-01",
  "remaining_units": 8,
  "unit_price": 5000,
  "etag": 12
}
```

Hàm `prepareOrder` không nên phụ thuộc trực tiếp vào `row_version`, `etag` hoặc tên trường `remaining_units`. Adapter chuyển chúng thành:

```ts
type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
  version: number;
}>;
```

Sự chuyển đổi này có hai nhiệm vụ:

1. **Dịch ngôn ngữ kỹ thuật thành ngôn ngữ nghiệp vụ**: `item_code` → `sku`, `qty_on_hand` → `available`.
2. **Xác thực tính hợp lệ của dữ liệu ngoài**: kiểu, giới hạn, đối tượng không rỗng, SKU khớp yêu cầu, phiên bản hợp lệ.

Ví dụ một adapter kiểm tra kết quả:

```ts
type InventoryError =
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "bad_response" }>;

function isRecord(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null;
}

function decodeInventory(
  input: unknown,
  expectedSku: string
): Result<StockSnapshot, InventoryError> {
  if (!isRecord(input)) {
    return err({ kind: "bad_response" });
  }

  const { product_code, remaining_units, unit_price, etag } = input;

  if (
    typeof product_code !== "string" ||
    product_code !== expectedSku ||
    typeof remaining_units !== "number" ||
    !Number.isSafeInteger(remaining_units) ||
    remaining_units < 0 ||
    typeof unit_price !== "number" ||
    !Number.isSafeInteger(unit_price) ||
    unit_price < 0 ||
    typeof etag !== "number" ||
    !Number.isSafeInteger(etag) ||
    etag < 0
  ) {
    return err({ kind: "bad_response" });
  }

  return ok({
    sku: product_code,
    available: remaining_units,
    unitPriceCents: unit_price,
    version: etag
  });
}
```

Dù tên trường cụ thể của API có đổi, lớp **chuyển đổi** có thể thay đổi mà hàm domain `prepareOrder` không cần sửa.

Nếu giá trị kiểu số thật được biểu diễn bằng chuỗi nguyên hoặc vượt số nguyên an toàn, adapter phải dùng phép phân tích và biểu diễn thích hợp; không nên ép bừa sang `number` rồi giả định đã hợp lệ.

**Một nguyên tắc thực hành:** không để domain nhận các kiểu `Request`, `Response`, `SQLException`, `AxiosResponse` hay record DB tùy tiện. Chỉ đưa vào những **dữ liệu mang ý nghĩa nghiệp vụ** mà domain cần ra quyết định.

## 7. Đặt I/O sau các port có hợp đồng hẹp

**Port** là giao diện mô tả **khả năng cần thiết**, không chỉ định thư viện thực hiện. Với use case đặt hàng, ta cần:

- Đọc snapshot tồn kho.
- Yêu cầu ghi đơn và cập nhật tồn kho theo một cơ chế có bảo đảm nhất quán.

Các kiểu hạ tầng và kết quả lưu:

```ts
type CommitError =
  | Readonly<{ kind: "version_conflict" }>
  | Readonly<{ kind: "storage_unavailable" }>;

type SavedOrder = Readonly<{
  id: string;
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type OrderPorts = Readonly<{
  loadStock: (
    sku: string
  ) => Promise<Result<StockSnapshot, InventoryError>>;

  commitOrder: (
    requestId: string,
    draft: OrderDraft
  ) => Promise<Result<SavedOrder, CommitError>>;
}>;
```

Hợp đồng `commitOrder` là **một đơn vị nghiệp vụ có hiệu ứng**: adapter phải bảo đảm kiểm tra `expectedStockVersion` và ghi đơn/cập nhật tồn kho theo chính sách nguyên tử phù hợp, hoặc trả lỗi xung đột. `requestId` được dùng làm khóa **idempotency** nếu hệ thống có cam kết xử lý yêu cầu trùng.

**Không thể có bảo đảm nguyên tử chỉ nhờ TypeScript interface.** Đây là trách nhiệm của adapter và hạ tầng thật; phải được kiểm thử bằng cơ chế giao dịch, cập nhật có điều kiện, hoặc thiết kế phối hợp tương ứng.

Các port có chữ ký không nói “phải dùng PostgreSQL” hay “phải gọi REST”. Một adapter có thể sử dụng SQL transaction; adapter khác gọi một dịch vụ đã cung cấp API đặt hàng nguyên tử. Việc lựa chọn backend được đẩy ra khỏi lõi.

### Tại sao không viết một port `Database` thật lớn?

```ts
// Rất rộng, kéo chi tiết DB vào mọi use case.
type Database = {
  query(sql: string, params: unknown[]): Promise<unknown[]>;
  beginTransaction(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
};
```

Use case cần biết câu SQL và bảng dữ liệu nếu lệ thuộc port đó. Đúng hơn, port nên diễn đạt **ý định**, chẳng hạn `loadStock` hoặc `commitOrder`, để adapter được quyền chọn cách thực hiện.

Tuy vậy **đừng chia port vụn vô nghĩa**: nếu hai thao tác phải luôn nằm trong cùng một giao dịch, tách chúng thành hai port độc lập mà không có hợp đồng nguyên tử có thể làm khó bảo đảm tính nhất quán. Ranh giới port nên phản ánh **ranh giới giao dịch và trách nhiệm nghiệp vụ**, không chỉ phản ánh số lượng câu SQL.

## 8. Application/use case điều phối nhưng không “nuốt” quy tắc

Use case biết **cần đọc rồi quyết định rồi ghi**, nhưng không tự tính lại toàn bộ quy tắc số lượng và tiền. Nó dùng hàm domain đã viết.

```ts
type PlaceOrderError =
  | Readonly<{
      source: "domain";
      error: DomainError;
    }>
  | Readonly<{
      source: "inventory";
      error: InventoryError;
    }>
  | Readonly<{
      source: "commit";
      error: CommitError;
    }>;

async function placeOrder(
  command: PlaceOrderCommand,
  policy: OrderPolicy,
  ports: OrderPorts
): Promise<Result<SavedOrder, PlaceOrderError>> {
  const loaded = await ports.loadStock(command.sku);

  if (!loaded.ok) {
    return err({
      source: "inventory",
      error: loaded.error
    });
  }

  const prepared = prepareOrder(command, loaded.value, policy);

  if (!prepared.ok) {
    return err({
      source: "domain",
      error: prepared.error
    });
  }

  const committed = await ports.commitOrder(
    command.requestId,
    prepared.value
  );

  if (!committed.ok) {
    return err({
      source: "commit",
      error: committed.error
    });
  }

  return ok(committed.value);
}
```

Nhìn vào hàm này, ta có thể đọc ngay luồng:

```text
loadStock → prepareOrder → commitOrder
```

Nó **có hiệu ứng** vì gọi các port bất đồng bộ, nhưng các điều kiện miền và phép tính tiền vẫn nằm trong `prepareOrder`. Nếu sau này có thêm giao diện CLI hoặc một job xử lý hàng loạt, ta có thể gọi lại `placeOrder` với cùng hợp đồng mà không copy quy tắc.

Dùng `Result` giúp biểu diễn lỗi **đã dự kiến** và đưa các thông tin quan trọng qua từng tầng. Trong thực tế, `loadStock` hay `commitOrder` vẫn có thể reject Promise hoặc không bao giờ hoàn thành nếu adapter vi phạm hợp đồng; code cần thêm ranh giới giám sát lỗi bất thường, timeout và hủy theo yêu cầu hệ thống.

### Cách nhìn theo Functor/Monad

`prepareOrder` là một hàm từ dữ liệu sang `Result<OrderDraft,DomainError>`. Với nhiều bước thuần có thể thất bại, ta có thể dùng `map` để biến đổi giá trị thành công và `flatMap` để nối các bước **phụ thuộc kết quả trước**. Use case `placeOrder` cũng có trình tự phụ thuộc dữ liệu, nhưng còn kết hợp `Promise` và `Result`; một thư viện `TaskResult` có thể hỗ trợ hợp thành bằng `flatMap`.

Cốt lõi của thiết kế **không phải buộc mọi bước phải viết bằng Monad**, mà là **giữ kiểu kết quả và các ranh giới tác dụng phụ rõ ràng**. Với ba bước như ví dụ, `if`/`await` tường minh có thể dễ đọc và dễ kiểm soát hơn một chuỗi toán tử trừu tượng.

## 9. Cơ sở dữ liệu và tính nhất quán: kiểm tra thuần chưa đủ

Giả sử hai yêu cầu cùng đọc `available = 5`, mỗi yêu cầu muốn mua `4` sản phẩm.

```text
T1: đọc stock = 5
T2: đọc stock = 5
T1: prepareOrder -> Ok(4)
T2: prepareOrder -> Ok(4)
T1: lưu đơn, giảm tồn kho
T2: lưu đơn, giảm tồn kho
```

Nếu hai lần ghi không được bảo vệ, hệ thống có thể bán vượt tồn kho. **Cả hai lần gọi `prepareOrder` đều đúng trên snapshot đã đọc**, nhưng kết quả đó **không bảo đảm trạng thái sẽ vẫn đúng lúc ghi**.

Đó là vấn đề *time-of-check to time-of-use* (TOCTOU): khoảng cách giữa **kiểm tra** và **sử dụng kết quả kiểm tra**.

### Ranh giới nguyên tử ở adapter

Một adapter lưu trữ có thể áp dụng chiến lược như:

- **Cập nhật có điều kiện/optimistic concurrency:** chỉ giảm tồn kho nếu `version` khớp và `available` đủ.
- **Giao dịch với khóa phù hợp:** kiểm tra và cập nhật trạng thái dưới một giao dịch bảo đảm tính nhất quán theo mức cách ly được chọn.
- **Một API hạ tầng nguyên tử:** dịch vụ tồn kho tự nhận lệnh “giữ hàng hoặc từ chối” có hợp đồng rõ.

Một minh họa ý tưởng (không phải SQL triển khai độc lập DB):

```sql
UPDATE stock_items
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available >= :quantity;
```

Nếu số dòng bị cập nhật bằng `0`, adapter có thể diễn giải là **xung đột phiên bản hoặc điều kiện tồn kho không còn đúng**. Khi đã cập nhật thành công, việc lưu đơn cũng phải nằm trong một **đơn vị ghi nhất quán** nếu nghiệp vụ yêu cầu “có đơn thì phải trừ tồn kho và ngược lại”.

Bảo đảm nguyên tử **không xuất phát từ cú pháp câu lệnh trên**: việc ghi đơn, xử lý lỗi, khóa, giao dịch và cách ly phải được thiết kế/kiểm chứng trên DB hoặc dịch vụ cụ thể. Với các dịch vụ phân tán, một giao dịch DB đơn lẻ thường không bao trùm tất cả; có thể cần reservation, saga, outbox hoặc cơ chế bù trừ.

**Quy tắc miền nên độc lập DB, nhưng điều kiện nghiệp vụ phải được bảo vệ tại ranh giới ghi.** Đó không phải là mâu thuẫn: lõi trả **quyết định dựa trên dữ liệu**, còn hạ tầng chịu trách nhiệm bảo đảm quyết định ấy được áp dụng an toàn lên trạng thái thật.

## 10. Giao diện không quyết định chính sách nghiệp vụ

Giao diện có thể kiểm tra nhanh để tạo trải nghiệm tốt:

```ts
const quantityLooksValid = (raw: string): boolean =>
  /^[0-9]+$/.test(raw) && Number(raw) > 0;
```

Nhưng kiểm tra ở trình duyệt **không phải nguồn chân lý**. Người dùng có thể gửi request trực tiếp, phiên bản ứng dụng di động có thể cũ, hoặc hai giao diện có logic khác nhau.

Adapter đầu vào nên chịu trách nhiệm **chuyển đổi dữ liệu transport thành command có kiểu**, rồi gửi command vào use case. Không truyền thẳng DOM event, `Request` hay JSON chưa kiểm tra vào domain.

```ts
type InputError = Readonly<{ kind: "invalid_body" }>;

function decodeOrderBody(
  body: unknown,
  requestId: string
): Result<PlaceOrderCommand, InputError> {
  if (!isRecord(body)) {
    return err({ kind: "invalid_body" });
  }

  if (
    typeof body.sku !== "string" ||
    typeof body.quantity !== "number" ||
    body.sku.trim().length === 0
  ) {
    return err({ kind: "invalid_body" });
  }

  return ok({
    sku: body.sku.trim(),
    quantity: body.quantity,
    requestId
  });
}
```

Hàm `decodeOrderBody` kiểm tra **hình dạng** và chuẩn hóa chuỗi; `prepareOrder` kiểm tra **quy tắc nghiệp vụ** như khoảng số lượng cho phép.

Nếu HTML form gửi `"3"` dạng chuỗi, adapter có thể phân tích sang số với quy tắc rõ ràng; đó là **quyết định về định dạng đầu vào**, không phải trách nhiệm của domain. Nếu muốn domain tự quyết định cách xử lý “03”, dấu phẩy, khoảng trắng hay định dạng địa phương, hãy mô hình hóa chúng như quy tắc đầu vào nghiệp vụ tường minh thay vì phụ thuộc tiện ích UI.

### Ánh xạ lỗi domain sang HTTP ở ranh giới

```ts
type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function domainErrorToHttp(error: DomainError): HttpResponse {
  switch (error.kind) {
    case "invalid_quantity":
      return {
        status: 422,
        body: {
          code: "INVALID_QUANTITY",
          min: error.min,
          max: error.max
        }
      };

    case "out_of_stock":
      return {
        status: 409,
        body: {
          code: "OUT_OF_STOCK",
          requested: error.requested,
          available: error.available
        }
      };

    case "total_limit_exceeded":
      return {
        status: 422,
        body: {
          code: "TOTAL_LIMIT_EXCEEDED",
          maxTotalCents: error.maxTotalCents
        }
      };

    case "invalid_calculation":
      return {
        status: 422,
        body: { code: "INVALID_CALCULATION" }
      };
  }
}
```

Domain không biết `422`, `409` hoặc JSON. Chính adapter quyết định **cách công bố lỗi**. Việc hiển thị `available`, mã SKU hay giá tiền cho người dùng cũng phải tuân theo **quyền truy cập và chính sách bảo mật**.

Ứng dụng di động có thể ánh xạ cùng `DomainError` sang một hộp thoại khác, job hàng loạt có thể tạo một bản ghi lỗi, mà không sửa `prepareOrder`.

## 11. Tách dữ liệu và hiệu ứng nhưng không xóa bỏ trách nhiệm của use case

Một hiểu lầm là “thiết kế FP nghĩa là mọi thứ đều phải thuần”. Trong ứng dụng thực, một số thao tác **không thể thuần** nếu phải tương tác với thế giới bên ngoài.

Phân vai rõ ràng:

```text
decodeOrderBody  : unknown × requestId → Result<Command, InputError>
prepareOrder     : Command × Stock × Policy → Result<Draft, DomainError>
loadStock        : sku → Promise<Result<Stock, InventoryError>>
commitOrder      : requestId × Draft → Promise<Result<SavedOrder, CommitError>>
domainErrorToHttp: DomainError → HttpResponse
placeOrder       : Command × Policy × Ports → Promise<Result<SavedOrder, AppError>>
```

Trong đó:

- `decodeOrderBody` và `domainErrorToHttp` là các hàm **chuyển đổi dữ liệu** (thuần nếu không dùng ngoại lệ phụ thuộc môi trường).
- `prepareOrder` là hàm **quyết định nghiệp vụ thuần**.
- `loadStock` và `commitOrder` là **các khả năng I/O**.
- `placeOrder` là **bộ điều phối có hiệu ứng** nhưng không chứa chi tiết SQL hoặc HTTP.

Việc `placeOrder` có `await` không làm kiến trúc “thất bại về FP”. Tư duy hàm ở đây tập trung vào **cô lập tác dụng phụ và giữ cho vùng tính toán cốt lõi dễ suy luận**.

**Không nhất thiết phải xây lớp service/repository cho mỗi file.** Với dự án nhỏ, vài hàm và các tham số được truyền trực tiếp có thể đơn giản, dễ kiểm thử hơn một cây interface/class/DI container. Sự độc lập đạt được nhờ **quan hệ phụ thuộc và hợp đồng**, không nhờ số lượng thư mục.

## 12. Dependency injection: truyền khả năng thay vì mở kết nối bên trong

Một hàm phụ thuộc trực tiếp hạ tầng:

```ts
async function issueOrderDirectly(command: PlaceOrderCommand) {
  const db = connectToProductionDatabase();
  // Đọc, quyết định, ghi trong một hàm khó kiểm thử...
}
```

Ở đây `connectToProductionDatabase` chỉ là hàm minh họa, không được định nghĩa. Khi gọi, ứng dụng có thể mở kết nối ngoài ý muốn.

Ngược lại, use case nhận **các hàm thực hiện khả năng cần thiết** qua `OrderPorts`. Đây là *dependency injection* bằng tham số:

```ts
const livePorts: OrderPorts = {
  loadStock: async sku => {
    // Adapter thật sẽ gọi DB/API, xác thực response và trả Result.
    // Mẫu dưới không triển khai hạ tầng thật:
    return err({ kind: "unavailable" });
  },
  commitOrder: async (_requestId, _draft) => {
    return err({ kind: "storage_unavailable" });
  }
};
```

Đoạn `livePorts` là **skeleton minh họa hợp đồng**, không phải adapter sản xuất. Khi dùng thật, người lập trình phải cung cấp logic đọc/ghi và kiểm chứng các bảo đảm giao dịch.

Test có thể truyền một bộ port giả phù hợp kiểu:

```ts
let committedDraft: OrderDraft | null = null;

const testPorts: OrderPorts = {
  loadStock: async sku => ok({
    sku,
    available: 8,
    unitPriceCents: 5000,
    version: 12
  }),

  commitOrder: async (_requestId, draft) => {
    committedDraft = draft;

    return ok({
      id: "order-test-1",
      sku: draft.sku,
      quantity: draft.quantity,
      totalCents: draft.totalCents
    });
  }
};
```

Lúc này:

```ts
const response = await placeOrder(command, policy, testPorts);

// response = Ok({
//   id: "order-test-1",
//   sku: "PEN-01",
//   quantity: 3,
//   totalCents: 15000
// })
//
// committedDraft?.expectedStockVersion === 12
```

Không cần mở mạng hoặc DB để kiểm tra use case gọi các bước đúng thứ tự và tạo bản ghi dựa trên quyết định thuần.

**Điểm cần nhớ:** một stub cho kết quả đúng không chứng minh adapter thật xử lý race condition hoặc idempotency đúng. Phần đó cần **integration/contract tests** trên hệ thống lưu trữ hoặc dịch vụ liên quan.

## 13. Kiểm thử quy tắc nghiệp vụ bằng bảng trường hợp

Hàm thuần là một vị trí tốt để kiểm thử **đầu vào → kết quả**, không cần mock framework.

| Trường hợp | `quantity` | `available` | Giá đơn vị | Kỳ vọng |
| --- | ---: | ---: | ---: | --- |
| Hợp lệ | 3 | 8 | 5.000 | `Ok(totalCents = 15.000)` |
| Số lượng bằng 0 | 0 | 8 | 5.000 | `Err(invalid_quantity)` |
| Số lượng âm | -2 | 8 | 5.000 | `Err(invalid_quantity)` |
| Vượt giới hạn chính sách | 11 | 20 | 5.000 | `Err(invalid_quantity)` nếu `maxQuantity = 10` |
| Vượt tồn kho | 9 | 8 | 5.000 | `Err(out_of_stock)` |
| Vượt tổng tiền | 3 | 8 | 40.000 | `Err(total_limit_exceeded)` nếu max 100.000 |
| Tổng vượt số nguyên an toàn | 3 | 8 | Giá quá lớn | `Err(invalid_calculation)` |

Một mẫu kiểm tra:

```ts
const unavailableStock: StockSnapshot = {
  ...stock,
  available: 2
};

const denied = prepareOrder(command, unavailableStock, policy);

if (denied.ok || denied.error.kind !== "out_of_stock") {
  throw new Error("Expected out_of_stock");
}

if (
  denied.error.requested !== 3 ||
  denied.error.available !== 2
) {
  throw new Error("Lost business error detail");
}
```

Các trường hợp biên quan trọng khác:

- Số lượng `NaN`, `Infinity`, số lẻ hoặc số không nguyên an toàn.
- `maxQuantity` và `maxTotalCents` thay đổi theo chính sách.
- Dữ liệu đơn giá hoặc tồn kho sai hợp đồng ở **ranh giới adapter**.
- Kết quả xử lý không được mutate đối tượng đầu vào.
- `expectedStockVersion` phản ánh đúng snapshot đã dùng.

Kiểm thử thuần giúp tìm lỗi quy tắc nhanh và xác định, nhưng **không thay thế kiểm thử end-to-end về đọc/ghi thật, giao dịch, timeout, quyền truy cập, retry và bảo mật dữ liệu**.

### Property-based testing

Với số nguyên dương hợp lệ, ta có thể phát biểu tính chất:

```text
Nếu quantity > available:
  prepareOrder phải trả out_of_stock,
  miễn là các điều kiện số lượng và hợp đồng dữ liệu khác đã thỏa.
```

Hoặc:

```text
Nếu prepareOrder trả Ok(draft):
  draft.quantity = command.quantity
  draft.totalCents = command.quantity * stock.unitPriceCents
  draft.expectedStockVersion = stock.version
```

Các tính chất này có thể được kiểm thử trên nhiều bộ dữ liệu sinh tự động. Cần đặc biệt loại hoặc xử lý **đầu vào ngoài tiền điều kiện**, tránh để một phát biểu thiếu giả định tạo kết luận sai.

## 14. Kiểm thử use case: giả lập hạ tầng nhưng giữ contract

Use case có một chuỗi phụ thuộc:

```text
loadStock → prepareOrder → commitOrder
```

Các phép thử nên xác nhận **nếu bước trước thất bại, bước sau không được chạy**.

Ví dụ khi đọc tồn kho thất bại:

```ts
let commits = 0;

const failingPorts: OrderPorts = {
  loadStock: async _sku =>
    err({ kind: "unavailable" }),

  commitOrder: async (_requestId, _draft) => {
    commits += 1;
    return err({ kind: "storage_unavailable" });
  }
};

const failed = await placeOrder(command, policy, failingPorts);

// failed.ok === false
// failed.error.source === "inventory"
// commits === 0
```

Nếu `prepareOrder` trả `out_of_stock`, use case cũng không được gọi `commitOrder`. Ta có thể kiểm tra số lần ghi bằng một stub có bộ đếm như trên.

Trường hợp xung đột phiên bản cần được báo khác lỗi kết nối:

```ts
const conflictPorts: OrderPorts = {
  loadStock: async sku => ok({
    sku,
    available: 8,
    unitPriceCents: 5000,
    version: 12
  }),

  commitOrder: async (_requestId, _draft) =>
    err({ kind: "version_conflict" })
};

const conflict = await placeOrder(command, policy, conflictPorts);

// Err({ source: "commit", error: { kind: "version_conflict" } })
```

Đây là dấu hiệu rằng **quyết định dựa trên snapshot cũ không còn áp dụng được**. Application có thể yêu cầu người dùng thử lại, tải dữ liệu mới hoặc thực hiện một chính sách retry có giới hạn. Nhưng nếu retry, phải kiểm tra **idempotency và an toàn nghiệp vụ**; không được mặc định lỗi xung đột sẽ tự biến mất hoặc có thể lặp vô hạn.

## 15. Đưa thời gian, ngẫu nhiên, cấu hình và quyền truy cập vào đâu?

Không phải mọi phụ thuộc của nghiệp vụ đều là DB. Ví dụ một mã ưu đãi hết hạn theo thời gian, một giới hạn mua hàng tùy cấu hình, một chính sách tính giá theo vai trò.

Thay vì đọc trực tiếp đồng hồ trong hàm nghiệp vụ:

```ts
function isPromotionActiveBad(expiresAt: number): boolean {
  return Date.now() < expiresAt;
}
```

có thể truyền **thời gian đã chọn** vào:

```ts
const isPromotionActive = (
  nowEpochMs: number,
  expiresAtEpochMs: number
): boolean => nowEpochMs < expiresAtEpochMs;
```

`isPromotionActive` là một hàm thuần theo dữ liệu đầu vào. Application/adapter lấy thời gian thực:

```ts
type Clock = Readonly<{ now: () => number }>;

const realClock: Clock = {
  now: () => Date.now()
};

function checkPromotion(
  expiresAtEpochMs: number,
  clock: Clock
): boolean {
  return isPromotionActive(
    clock.now(),
    expiresAtEpochMs
  );
}
```

`checkPromotion` là một hàm **có phụ thuộc thời gian qua port**, còn `isPromotionActive` không phụ thuộc đồng hồ thật.

Tương tự:

| Phụ thuộc | Đầu vào cho lõi thuần | Nguồn cung cấp ở ranh giới |
| --- | --- | --- |
| Thời gian | `nowEpochMs` | Clock port |
| Tỷ giá | `ExchangeRateSnapshot` | API tỷ giá |
| Quyền truy cập | `ActorPermissions` hoặc `PolicyContext` | Dịch vụ auth/identity |
| Cấu hình hạn mức | `OrderPolicy` | Configuration port |
| Ngẫu nhiên | Seed/giá trị lựa chọn đã cung cấp | Randomness port |
| Tồn kho | `StockSnapshot` | Inventory port |

**Cẩn thận về thời gian và quyền:** một thời điểm snapshot hoặc kết quả kiểm tra quyền có thể hết hiệu lực giữa đọc và hành động. Các hành vi mang tính bảo mật hoặc nhất quán cao phải được **xác nhận lại ở ranh giới ghi/thao tác quan trọng** khi yêu cầu, tương tự vấn đề tồn kho.

## 16. UI, mạng và database có thể thay thế mà không sửa quy tắc

Giả sử doanh nghiệp chuyển từ web form sang ứng dụng di động.

- Web adapter nhận JSON, kiểm tra cấu trúc rồi tạo `PlaceOrderCommand`.
- Mobile adapter có thể nhận một DTO phiên bản khác rồi tạo **cùng kiểu command**.
- Job theo lịch có thể đọc thông điệp từ queue, tạo command và gọi cùng use case.

Tương tự với hạ tầng:

- SQL adapter đọc giá trị từ bảng và chuyển thành `StockSnapshot`.
- HTTP adapter gọi dịch vụ tồn kho và chuyển response thành `StockSnapshot`.
- Fake adapter trả snapshot có sẵn trong kiểm thử.

Mọi đường đi đều đưa vào cùng `prepareOrder`. Nếu điều kiện max quantity chuyển từ `10` sang `20`, thay `policy` và kiểm thử **một bộ quy tắc**, không cần sửa mọi handler.

Tuy nhiên, “độc lập” không có nghĩa **không bao giờ sửa core**. Nếu chính sách nghiệp vụ thật sự đổi, như thêm ưu đãi phức tạp hay đặt nhiều dòng hàng, domain phải thay đổi cho đúng yêu cầu. Điều ta muốn tránh là **sửa domain chỉ vì đổi SDK, tên cột, HTTP framework hoặc lớp UI**.

## 17. Đánh đổi: khi nào sự tách biệt là hợp lý?

Một số dự án nhỏ chỉ có vài thao tác CRUD đơn giản, gần như không có quy tắc nghiệp vụ. Khi đó việc xây hàng chục lớp adapter, repository và DTO có thể tạo **boilerplate** nhiều hơn giá trị.

Một cách đi từ đơn giản đến đủ dùng:

1. **Tách một hàm thuần** cho quy tắc có điều kiện và phép tính.
2. **Truyền dữ liệu vào** thay vì để hàm tự gọi API.
3. **Bọc các hiệu ứng phía ngoài** bằng những hàm I/O có tên và hợp đồng cụ thể.
4. **Thêm port/injection** khi cần test riêng use case, thay hạ tầng hoặc có nhiều adapter.
5. **Thêm mô hình bảo đảm giao dịch** khi có thao tác cạnh tranh, idempotency hoặc yêu cầu nhất quán cao.

| Tiêu chí | Lợi ích của thiết kế tách lõi | Chi phí / điều cần cân nhắc |
| --- | --- | --- |
| Khả năng kiểm thử | Test quy tắc không cần DB/mạng | Phải duy trì fake và contract tests |
| Khả năng thay thế hạ tầng | Hạn chế ảnh hưởng khi đổi SDK/DB | Cần mapping DTO và port |
| Suy luận | Dữ liệu, lỗi và ranh giới hiệu ứng rõ | Tăng số kiểu/hàm trung gian |
| Dùng nhiều giao diện | Tái dùng quy tắc giữa web/mobile/job | Phải tránh rò rỉ giả định từ adapter |
| Giao dịch | Có điểm chịu trách nhiệm rõ hơn | Không tự tạo tính nguyên tử |
| Hiệu năng | Có thể kiểm tra lõi bằng dữ liệu mẫu | Mapping và sao chép dữ liệu có chi phí; cần đo |

**Cách đánh giá:** nên cân nhắc tần suất thay đổi quy tắc, số lượng giao diện, độ phức tạp domain, nhu cầu test, vòng đời dự án và rủi ro giao dịch. Không nên áp đặt rằng mọi ứng dụng phải có cùng số lớp.

## 18. Anti-patterns: trông giống FP nhưng domain vẫn bị phụ thuộc

### 18.1. Hàm `pure` nhưng tự gọi DB

```ts
async function calculateDiscount(userId: string) {
  const user = await db.getUser(userId);
  return user.vip ? 0.2 : 0;
}
```

Hàm có vẻ chỉ “tính giảm giá” nhưng thật ra phụ thuộc DB. Tách thành:

```ts
type CustomerTier = "regular" | "vip";

const discountRate = (tier: CustomerTier): number =>
  tier === "vip" ? 0.2 : 0;
```

Application đọc `tier`, domain tính mức giảm.

### 18.2. Domain nhận request hoặc trả HTTP status

```ts
function validateOrderHttp(req: any): number {
  return req.body.quantity > 0 ? 200 : 422;
}
```

Đoạn này gắn nghiệp vụ với HTTP và dữ liệu chưa xác thực. Nên chuyển request thành command rồi để domain trả lỗi có mã; **HTTP adapter** mới chọn status.

### 18.3. Cấu hình và thời gian bị giấu trong biến toàn cục

```ts
const maxQuantity = globalSettings.orderLimit;
```

Nếu quy tắc phụ thuộc một biến có thể đổi ngoài phạm vi hàm, kết quả khó tái lập. Truyền `OrderPolicy` vào để biết quyết định phụ thuộc dữ liệu nào.

### 18.4. “Repository” chỉ là `query(sql)` trá hình

```ts
type Repo = {
  query: (sql: string) => Promise<unknown>;
};
```

Nếu use case vẫn viết SQL và biết cấu trúc bảng, sự phụ thuộc hạ tầng chưa thực sự bị đảo chiều. Port nên mô tả **khả năng theo ngữ nghĩa**, không chỉ đổi tên `database` thành `repository`.

### 18.5. Tất cả lỗi thành một chuỗi chung

```ts
try {
  // ...
} catch {
  return { ok: false, error: "FAILED" };
}
```

Cách làm này có thể che lỗi lập trình, lỗi quyền, timeout và từ chối nghiệp vụ. Lỗi dự kiến nên được **phân loại**, giữ đủ thông tin cho hành động tiếp theo. Exception bất thường cần được quan sát ở ranh giới thích hợp.

### 18.6. Chia read/validate/write nhưng quên race condition

Một lõi thuần xử lý `available` không khóa hàng tồn kho. Nếu adapter ghi không bảo đảm điều kiện phiên bản hoặc đủ hàng, hệ thống vẫn bán vượt tồn. Tách trách nhiệm **không** được dùng làm lý do bỏ bảo đảm nguyên tử.

## 19. Bài tập tự kiểm tra và hướng giải

### Bài 1 — phân loại trách nhiệm

Cho những thao tác sau: (a) `quantity * unitPriceCents`, (b) đọc đơn từ SQL, (c) ánh xạ `out_of_stock` sang HTTP 409, (d) xác định có được hủy đơn ở trạng thái `SHIPPED` hay không.

**Gợi ý đáp án:** (a) và (d) là quy tắc/tính toán domain thuần khi được cung cấp các giá trị cần thiết; (b) là adapter hạ tầng; (c) là adapter transport. Use case điều phối chúng theo yêu cầu.

### Bài 2 — kiểm tra tính thuần

Hàm dưới đây có thuần không? Làm sao sửa?

```ts
const shouldExpire = (expiresAt: number): boolean =>
  Date.now() >= expiresAt;
```

**Đáp án:** Không thuần vì phụ thuộc thời gian thực ngoài đối số. Sửa thành `(now: number, expiresAt: number) => now >= expiresAt`, lấy `now` tại ranh giới ứng dụng.

### Bài 3 — từ HTTP sang domain

Input JSON có dạng:

```json
{ "sku": "PEN-01", "quantity": 3 }
```

Hàm domain có nên nhận trực tiếp đối tượng `Request` của framework không?

**Đáp án:** Không. Adapter kiểm tra và chuyển JSON thành một `PlaceOrderCommand` hợp lệ, cung cấp `requestId` hoặc thông tin khác theo hợp đồng. Domain nhận kiểu miền dữ liệu, không nhận chi tiết framework.

### Bài 4 — ứng xử khi hết hàng

Nếu `command.quantity = 9`, `stock.available = 8` và số lượng không vượt giới hạn chính sách, `prepareOrder` phải trả gì?

**Đáp án:** `Err({ kind: "out_of_stock", sku: command.sku, requested: 9, available: 8 })`. Nó không gọi DB, không ghi đơn và không tự chọn HTTP status.

### Bài 5 — xung đột đồng thời

Hai khách cùng thấy tồn kho `5` rồi mỗi người mua `4`. Vì sao không thể giải quyết chỉ bằng `prepareOrder`?

**Đáp án:** Hai phép kiểm tra dùng **cùng snapshot cũ** có thể cùng cho `Ok`. Cần bảo vệ tại ranh giới ghi: kiểm tra lại version/tồn kho hoặc giao dịch nguyên tử, cùng xử lý lỗi xung đột.

### Bài 6 — thiết kế port

Hãy đổi:

```ts
type Repo = { query(sql: string): Promise<unknown> };
```

thành một port phù hợp với use case đọc tồn kho.

**Một đáp án:** `(sku: string) => Promise<Result<StockSnapshot, InventoryError>>`. Adapter chịu trách nhiệm SQL/API và xác thực dữ liệu, use case chỉ nhìn `StockSnapshot`.

### Bài 7 — thiết kế kiểm thử không kết nối mạng

Làm sao kiểm tra `placeOrder` không ghi đơn khi tồn kho không đủ?

**Gợi ý:** Cung cấp fake `loadStock` trả `available = 2` trong khi command có `quantity = 3`. Fake `commitOrder` tăng bộ đếm khi được gọi. Kỳ vọng kết quả lỗi domain `out_of_stock` và bộ đếm bằng `0`.

### Bài 8 — ranh giới bảo mật

Một dịch vụ kiểm tra quyền trả `canViewPrices = false`. Nếu web client vẫn tự hiển thị giá đã có sẵn trong response, chỉ cần ẩn thành phần UI có đủ bảo vệ không?

**Đáp án:** Không. Phải áp dụng kiểm tra quyền và **giới hạn dữ liệu tại ranh giới server/adapter thích hợp**. Một quy tắc thuần `canViewPrice(permissions)` có thể được tái sử dụng, nhưng không thay thế enforcement khi truy cập hoặc phát hành dữ liệu nhạy cảm.

### Bài 9 — lợi ích thực sự của đổi DB

Nếu chuyển từ một DB sang dịch vụ lưu trữ mới mà `prepareOrder` không thay đổi, điều đó chứng minh gì và **không** chứng minh gì?

**Đáp án:** Chứng minh quy tắc nghiệp vụ không phụ thuộc trực tiếp chi tiết lưu trữ; **không** chứng minh adapter mới giữ nguyên transaction isolation, idempotency, hiệu năng, schema hoặc tính nhất quán. Những điều này cần kiểm thử hợp đồng và tích hợp.

## 20. Checklist trước khi chốt một thiết kế bằng hàm

1. **Quy tắc nghiệp vụ được viết ở đâu?** Có thể chỉ ra những hàm nhận dữ liệu và trả quyết định, không gọi DB/HTTP/UI không?
2. **Đầu vào đã có kiểu nghiệp vụ chưa?** Dữ liệu ngoài đã qua adapter và kiểm tra runtime trước khi vào lõi chưa?
3. **Trạng thái được truyền thế nào?** Snapshot, policy, thời gian, quyền và cấu hình có được đưa vào tường minh không?
4. **Hàm có thuần không?** Có đọc biến toàn cục có thể đổi, gửi log, gọi API, sửa dữ liệu đầu vào hoặc phụ thuộc đồng hồ ẩn không?
5. **Lỗi có cấu trúc không?** `Result` có giữ mã và thông tin đủ cho quyết định tiếp theo không?
6. **Use case đang điều phối hay viết lại nghiệp vụ?** Có trùng logic giữa HTTP handler, job và mobile adapter không?
7. **Port có mô tả ý định không?** Nó có tránh để use case biết SQL, tên bảng, SDK hoặc hợp đồng HTTP ngoài không?
8. **Ranh giới ghi có nhất quán không?** Có TOCTOU, race condition, yêu cầu transaction, kiểm tra phiên bản hay reservation không?
9. **Retry có an toàn không?** Có idempotency key, timeout, điều kiện hủy và quy tắc xử lý xung đột không?
10. **Kiểm thử được những gì?** Có test thuần cho bảng quy tắc, test use case bằng fake và contract/integration test cho adapter không?
11. **Giao diện có độc lập không?** Domain có trả mã nghiệp vụ thay vì câu chữ hoặc HTTP status không?
12. **Mức trừu tượng có xứng đáng không?** Mỗi lớp/port có giải quyết một phụ thuộc hoặc yêu cầu kiểm thử thực sự không?

**Kết luận:** Giữ quy tắc nghiệp vụ độc lập cơ sở dữ liệu, mạng và giao diện không có nghĩa bỏ qua thế giới thực. Nó có nghĩa **phân biệt rõ quyết định nghiệp vụ thuần với việc lấy dữ liệu, áp dụng quyết định và trình bày kết quả**. Khi đầu vào, trạng thái, lỗi và chính sách được truyền bằng dữ liệu có kiểu, lõi nghiệp vụ dễ kiểm thử và tái sử dụng; khi port và adapter chịu trách nhiệm I/O cùng tính nhất quán, hệ thống có thể thay đổi công nghệ mà không tùy tiện làm sai quy tắc cốt lõi.
