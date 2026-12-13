# Tách phép biến đổi thuần khỏi tác vụ ghi dữ liệu

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn thành những giá trị có cấu trúc rõ ràng, còn thao tác trên dữ liệu được mô tả bằng các phép biến đổi độc lập. Một ranh giới quan trọng là tách **phần tính toán quyết định dữ liệu mới sẽ như thế nào** khỏi **phần thực hiện tác dụng phụ**, chẳng hạn ghi cơ sở dữ liệu, gửi thông điệp, cập nhật tệp hoặc gọi dịch vụ ngoài.

Phép biến đổi thuần nhận đầu vào tường minh và trả kết quả tường minh. Cùng đầu vào sẽ cho cùng đầu ra; hàm không âm thầm đọc/ghi trạng thái bên ngoài và không làm thay đổi dữ liệu mà bên gọi đang sở hữu. Tác vụ ghi dữ liệu có thể thất bại, bị thử lại, chạy đồng thời với yêu cầu khác hoặc chỉ thành công một phần nếu không được quản lý bằng giao dịch. Tách hai phần giúp ta kiểm thử quy tắc nghiệp vụ độc lập, đồng thời đặt việc ghi dữ liệu tại nơi có đủ thông tin để quản lý tính nhất quán.

Bài học thuộc chương **Biến đổi dữ liệu**. Ta sẽ dùng ví dụ đặt chỗ tồn kho để thấy một quyết định nghiệp vụ có thể được tính trước thành trạng thái mới và sự kiện dự kiến, sau đó được lưu bằng một giao dịch. Nguyên tắc này cũng áp dụng cho cập nhật tiến độ học tập, thanh toán, xử lý đơn hàng và các pipeline xử lý theo lô.

## 1. Phân biệt phép biến đổi thuần và tác vụ ghi

Hai câu hỏi cần được trả lời riêng:

- **Phép biến đổi:** Với dữ liệu hiện tại và yêu cầu này, kết quả hợp lệ tiếp theo là gì?
- **Tác vụ ghi:** Làm thế nào để lưu kết quả ấy một cách nhất quán vào hệ thống đang chạy?

Ví dụ, khi đặt chỗ 3 sản phẩm `BOOK-01`, phép biến đổi có thể tính tồn kho từ `10` xuống `7` và tạo sự kiện `stock.reserved`. Việc thực sự cập nhật bảng tồn kho và lưu sự kiện vào outbox là tác vụ ghi.

| Khía cạnh | Phép biến đổi thuần | Tác vụ ghi dữ liệu |
|---|---|---|
| Đầu vào | Giá trị, tham số và chính sách được truyền rõ | Repository/transaction, dữ liệu hiện tại, thông tin xác thực hoặc hệ thống ngoài |
| Đầu ra | Giá trị mới, kết quả từ chối hoặc danh sách sự kiện dự kiến | Kết quả lưu, mã lỗi I/O, trạng thái giao dịch |
| Tác dụng phụ | Không | Có: thay đổi dữ liệu bền vững hoặc hệ thống ngoài |
| Khả năng lặp lại | Cùng đầu vào cho cùng kết quả | Có thể tạo ghi trùng hoặc xung đột nếu không kiểm soát |
| Kiểm thử | Thường chỉ cần dữ liệu mẫu và so sánh kết quả | Cần kiểm tra giao dịch, lỗi lưu, thử lại và đồng thời |

Một hàm đọc cơ sở dữ liệu cũng không phải hàm thuần: kết quả phụ thuộc trạng thái bên ngoài và thời điểm truy vấn. Vì vậy, ranh giới I/O thường bao gồm cả đọc, ghi, đồng hồ hệ thống, số ngẫu nhiên và gửi thông điệp. Bài này tập trung vào tác vụ ghi, nhưng nguyên tắc tách phụ thuộc cũng áp dụng cho thao tác đọc.

## 2. Ví dụ đặt chỗ tồn kho

Giả sử hệ thống có các dòng tồn kho:

```json
[
  { "sku": "BOOK-01", "availableUnits": 10 },
  { "sku": "PEN-02", "availableUnits": 25 }
]
```

Khách hàng gửi yêu cầu đặt chỗ gồm 3 quyển `BOOK-01` và 2 chiếc `PEN-02`. Nếu dữ liệu đầu vào hợp lệ và tồn kho đủ, kết quả nghiệp vụ mong muốn là:

```json
{
  "nextStock": [
    { "sku": "BOOK-01", "availableUnits": 7 },
    { "sku": "PEN-02", "availableUnits": 23 }
  ],
  "events": [
    { "eventType": "stock.reserved", "sku": "BOOK-01", "quantity": 3 },
    { "eventType": "stock.reserved", "sku": "PEN-02", "quantity": 2 }
  ]
}
```

Đây mới là **kết quả tính toán**. Chưa có hàng nào được trừ khỏi cơ sở dữ liệu và chưa có thông điệp nào được gửi. Việc giữ rõ ranh giới này ngăn chương trình nhầm lẫn giữa “đã tính được trạng thái mong muốn” và “đã lưu thành công trạng thái đó”.

## 3. Viết phép biến đổi thuần

Trước tiên, định nghĩa dữ liệu và kết quả. Ví dụ TypeScript dưới đây giả định đầu vào đã được giải mã từ nguồn ngoài; hàm vẫn kiểm tra các bất biến cốt lõi để có kết quả xác định khi được gọi trực tiếp.

```ts
type StockRow = Readonly<{
  sku: string;
  availableUnits: number;
}>;

type ReservationLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type ReserveCommand = Readonly<{
  reservationId: string;
  orderId: string;
  requestedAtIso: string;
  lines: readonly ReservationLine[];
}>;

type StockReservedEvent = Readonly<{
  eventId: string;
  eventType: "stock.reserved";
  reservationId: string;
  orderId: string;
  sku: string;
  quantity: number;
  occurredAtIso: string;
}>;

type ReserveDecision =
  | Readonly<{
      ok: true;
      nextStock: readonly StockRow[];
      events: readonly StockReservedEvent[];
    }>
  | Readonly<{
      ok: false;
      reason:
        | "EMPTY_LINES"
        | "INVALID_COMMAND"
        | "INVALID_STOCK"
        | "DUPLICATE_STOCK_SKU"
        | "UNKNOWN_SKU"
        | "INSUFFICIENT_STOCK";
      sku?: string;
    }>;

function reserveStock(
  stock: readonly StockRow[],
  command: ReserveCommand
): ReserveDecision {
  if (!command.reservationId.trim() || !command.orderId.trim() ||
      !command.requestedAtIso.trim()) {
    return { ok: false, reason: "INVALID_COMMAND" };
  }
  if (command.lines.length === 0) {
    return { ok: false, reason: "EMPTY_LINES" };
  }

  const requested = new Map<string, number>();
  for (const line of command.lines) {
    if (!line.sku.trim() || !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      return { ok: false, reason: "INVALID_COMMAND", sku: line.sku };
    }
    const combined = (requested.get(line.sku) ?? 0) + line.quantity;
    if (!Number.isSafeInteger(combined)) {
      return { ok: false, reason: "INVALID_COMMAND", sku: line.sku };
    }
    requested.set(line.sku, combined);
  }

  const availableBySku = new Map<string, number>();
  for (const row of stock) {
    if (!row.sku.trim() || !Number.isSafeInteger(row.availableUnits) ||
        row.availableUnits < 0) {
      return { ok: false, reason: "INVALID_STOCK", sku: row.sku };
    }
    if (availableBySku.has(row.sku)) {
      return { ok: false, reason: "DUPLICATE_STOCK_SKU", sku: row.sku };
    }
    availableBySku.set(row.sku, row.availableUnits);
  }

  for (const [sku, quantity] of requested) {
    const available = availableBySku.get(sku);
    if (available === undefined) {
      return { ok: false, reason: "UNKNOWN_SKU", sku };
    }
    if (available < quantity) {
      return { ok: false, reason: "INSUFFICIENT_STOCK", sku };
    }
  }

  const nextStock = stock.map(row => {
    const quantity = requested.get(row.sku);
    return quantity === undefined
      ? row
      : { ...row, availableUnits: row.availableUnits - quantity };
  });

  const events = [...requested.entries()].map(([sku, quantity]) => ({
    eventId: `${command.reservationId}:${sku}`,
    eventType: "stock.reserved" as const,
    reservationId: command.reservationId,
    orderId: command.orderId,
    sku,
    quantity,
    occurredAtIso: command.requestedAtIso
  }));

  return { ok: true, nextStock, events };
}
```

Hàm trên chỉ dùng các giá trị đầu vào và cấu trúc cục bộ. Nó không gọi SQL, không sửa `stock`, không gọi `Date.now()` và không sinh mã ngẫu nhiên. Mã sự kiện và thời điểm được suy ra từ dữ liệu đã truyền vào, vì vậy cùng đầu vào sẽ cho cùng quyết định.

Một số chi tiết đáng chú ý:

- Các dòng đặt chỗ có cùng SKU được **gom số lượng trước**. Nếu không, hai dòng cùng SKU có thể mỗi dòng kiểm tra thấy tồn kho đủ rồi tổng lượng đặt lại vượt tồn kho.
- Hàm kiểm tra tất cả SKU và tồn kho **trước khi** tạo `nextStock`. Nếu một SKU thiếu hàng, kết quả là từ chối toàn bộ, không có trạng thái cập nhật một phần.
- `map()` tạo mảng mới; các dòng không đổi có thể dùng lại tham chiếu vì kiểu dữ liệu được xem là chỉ đọc. Dòng cần thay đổi được tạo thành đối tượng mới.
- `requestedAtIso` được truyền vào để tránh phụ thuộc đồng hồ toàn cục. Việc kiểm tra chuỗi thời gian đúng định dạng nên nằm ở bước xác thực hợp đồng đầu vào.

Trong ứng dụng thật, mã sự kiện cần có quy tắc duy nhất ổn định và được bảo vệ bằng ràng buộc lưu trữ. Cách ghép chuỗi `reservationId:sku` chỉ là minh họa; nếu định danh có thể chứa dấu phân cách hoặc một yêu cầu tạo nhiều loại sự kiện cho cùng SKU, hãy dùng quy tắc mã hóa/định danh rõ ràng.

## 4. Kiểm tra kết quả mà không cần cơ sở dữ liệu

Vì `reserveStock()` là hàm thuần, ta có thể kiểm tra kết quả chỉ bằng dữ liệu mẫu:

```ts
const stock: readonly StockRow[] = [
  { sku: "BOOK-01", availableUnits: 10 },
  { sku: "PEN-02", availableUnits: 25 }
];

const command: ReserveCommand = {
  reservationId: "RES-1001",
  orderId: "ORD-2042",
  requestedAtIso: "2026-12-13T02:00:00Z",
  lines: [
    { sku: "BOOK-01", quantity: 3 },
    { sku: "PEN-02", quantity: 2 }
  ]
};

const decision = reserveStock(stock, command);

if (decision.ok) {
  console.log(decision.nextStock);
  // [{ sku: "BOOK-01", availableUnits: 7 },
  //  { sku: "PEN-02", availableUnits: 23 }]
  console.log(decision.events.length); // 2
}

console.log(stock[0].availableUnits); // 10: đầu vào không đổi
```

Các trường hợp cần kiểm tra gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| Tồn kho đủ | Trả trạng thái mới và các sự kiện dự kiến. |
| Một SKU không tồn tại | Từ chối với `UNKNOWN_SKU`; không trả cập nhật một phần. |
| Tồn kho ít hơn số lượng yêu cầu | Từ chối với `INSUFFICIENT_STOCK`. |
| Số lượng bằng 0, âm hoặc không phải số nguyên an toàn | Từ chối đầu vào. |
| Hai dòng cùng SKU | Gom số lượng và kiểm tra tổng trước khi trừ. |
| Danh sách dòng rỗng | Từ chối với `EMPTY_LINES`. |
| Tồn kho đầu vào có SKU trùng | Từ chối vì trạng thái nguồn mơ hồ. |
| Gọi hai lần với cùng dữ liệu | Cùng quyết định và cùng dữ liệu đầu ra; không có ghi trùng vì hàm không ghi. |

Việc gọi hai lần cho cùng kết quả **không chứng minh tác vụ ghi bên ngoài là idempotent**. Nó chỉ cho thấy phép tính có tính xác định. Nếu hai lần gọi đều được đưa đến một repository ghi dữ liệu, tác vụ bên ngoài vẫn có thể tạo hai bản ghi nếu không có khóa chống trùng.

## 5. Đặt tác vụ ghi ở lớp điều phối

Sau khi có quyết định thuần, một lớp điều phối sẽ lấy dữ liệu hiện tại, gọi hàm biến đổi và yêu cầu lưu kết quả. Có thể mô tả luồng bằng giả mã TypeScript:

```ts
interface ReservationTransaction {
  findReservation(reservationId: string): Promise<unknown | null>;
  loadStockForUpdate(skus: readonly string[]): Promise<readonly StockRow[]>;
  updateStock(rows: readonly StockRow[]): Promise<void>;
  insertReservation(command: ReserveCommand): Promise<void>;
  insertOutbox(events: readonly StockReservedEvent[]): Promise<void>;
}

interface ReservationStore {
  transaction<T>(
    work: (tx: ReservationTransaction) => Promise<T>
  ): Promise<T>;
}

async function handleReservation(
  command: ReserveCommand,
  store: ReservationStore
): Promise<ReserveDecision | { ok: true; replayed: true }> {
  return store.transaction(async tx => {
    const existing = await tx.findReservation(command.reservationId);
    if (existing !== null) {
      return { ok: true, replayed: true };
    }

    const requestedSkus = [...new Set(command.lines.map(line => line.sku))];
    const currentStock = await tx.loadStockForUpdate(requestedSkus);
    const decision = reserveStock(currentStock, command);

    if (!decision.ok) {
      return decision;
    }

    await tx.updateStock(decision.nextStock);
    await tx.insertReservation(command);
    await tx.insertOutbox(decision.events);
    return decision;
  });
}
```

Đây là **phác thảo ranh giới**, không phải adapter hoàn chỉnh cho một hệ quản trị cụ thể. `loadStockForUpdate()` biểu thị việc đọc các dòng tồn kho với cơ chế khóa hoặc kiểm soát đồng thời phù hợp; `transaction()` phải bảo đảm các thao tác ghi thành công cùng nhau hoặc bị rollback cùng nhau.

Vai trò của từng bước:

1. **Đọc trạng thái hiện tại:** dữ liệu từ repository là một ảnh chụp tại thời điểm truy vấn. Hàm thuần không tự biết ảnh chụp có còn mới khi ghi hay không.
2. **Tính quyết định:** `reserveStock()` trả kết quả thành công hoặc lý do từ chối, không ghi dữ liệu.
3. **Lưu trạng thái mới:** cập nhật tồn kho và bản ghi đặt chỗ trong cùng giao dịch để tránh một phần đã ghi, một phần chưa ghi.
4. **Ghi outbox:** lưu sự kiện dự kiến trong cùng giao dịch với thay đổi nghiệp vụ. Một tiến trình riêng đọc outbox và gửi sự kiện sau khi giao dịch commit.

Tách như vậy cho phép kiểm thử quy tắc trừ tồn kho mà không phải dựng cơ sở dữ liệu; đồng thời vẫn đặt các bảo đảm về giao dịch ở lớp có thể thực thi chúng.

## 6. Tại sao không ghi dữ liệu ngay trong hàm biến đổi?

Hãy hình dung một hàm vừa tính số lượng mới vừa tự gọi `repository.updateStock()`:

```ts
// Ví dụ thiết kế khó kiểm thử và có phụ thuộc ẩn:
async function reserveStockAndSave(command: ReserveCommand) {
  const stock = await database.loadStock();
  // tính toán, thay đổi trạng thái...
  await database.updateStock(stock);
  await messageBus.publish({ type: "stock.reserved" });
}
```

Hàm này phụ thuộc vào `database` và `messageBus` toàn cục, nên kết quả không chỉ do tham số quyết định. Khi ghi SQL thành công nhưng gửi thông điệp thất bại, hệ thống có thể ở trạng thái nửa hoàn tất. Khi thử lại, hàm có thể trừ tồn kho lần thứ hai. Muốn kiểm tra phép tính, người viết phải giả lập nhiều dịch vụ và điều phối cả các lỗi I/O.

Tách hàm thuần khỏi tác vụ ghi tạo ra những lợi ích cụ thể:

- **Kiểm thử quy tắc độc lập:** truyền dữ liệu mẫu vào hàm và kiểm tra trạng thái mới.
- **Tái sử dụng phép tính:** API, tác vụ nền và chương trình mô phỏng có thể dùng chung một quy tắc nghiệp vụ.
- **Nhìn thấy tác dụng phụ:** chữ ký của lớp điều phối cho biết nó cần repository và giao dịch.
- **Quản lý lỗi đúng tầng:** lỗi thiếu hàng là kết quả nghiệp vụ; lỗi mất kết nối là lỗi I/O. Hai loại không nên bị trộn thành một thông báo chung.
- **Kiểm soát thử lại:** có thể thiết kế khóa idempotency, giao dịch và outbox mà không làm biến đổi thuần phụ thuộc vào chi tiết hạ tầng.

Không phải mọi logic đều phải là hàm thuần. Một lớp có thể điều phối trạng thái hoặc bảo vệ bất biến của một aggregate; điều quan trọng là xác định rõ thao tác nào thay đổi trạng thái và ở đâu thay đổi ấy được lưu bền vững.

## 7. Giao dịch, đồng thời và dữ liệu đã thay đổi

Một quyết định thuần chỉ chính xác **đối với dữ liệu đầu vào mà nó nhận được**. Ví dụ, lúc đọc tồn kho `BOOK-01` còn 5 quyển; hai yêu cầu độc lập đều muốn đặt 4 quyển. Cả hai phép tính trên cùng ảnh chụp 5 quyển đều có thể trả kết quả thành công. Nếu cả hai ghi `availableUnits = 1` mà không có khóa hoặc kiểm soát phiên bản, hệ thống có thể mất một lần trừ tồn kho.

Đây là lỗi **cập nhật cạnh tranh (race condition/lost update)**. Hàm thuần không giải quyết nó vì hàm không sở hữu trạng thái dùng chung. Lớp lưu trữ phải áp dụng cơ chế phù hợp, chẳng hạn:

- Khóa dòng trong giao dịch (ví dụ `SELECT ... FOR UPDATE` ở hệ quản trị hỗ trợ).
- Cập nhật có điều kiện: `UPDATE stock SET available = available - :q WHERE sku = :sku AND available >= :q`, rồi kiểm tra số dòng bị tác động.
- Kiểm soát phiên bản lạc quan (`version`): chỉ ghi nếu phiên bản đọc vẫn còn hiện hành; nếu xung đột, đọc lại và tính lại.
- Ràng buộc cơ sở dữ liệu bảo đảm tồn kho không âm, bổ trợ cho logic ứng dụng.

Ví dụ SQL minh họa một cập nhật có điều kiện:

```sql
UPDATE stock
SET available_units = available_units - :quantity
WHERE sku = :sku
  AND available_units >= :quantity;
```

Ứng dụng phải kiểm tra số dòng được cập nhật. Nếu bằng `0`, có thể SKU không tồn tại hoặc tồn kho đã thay đổi/không đủ; cần phân biệt nguyên nhân bằng cách đọc lại trong giao dịch hoặc trả lỗi phù hợp. Cập nhật có điều kiện phải được kết hợp với việc ghi đặt chỗ và các dòng liên quan trong cùng giao dịch.

Khi giao dịch thất bại do xung đột, có thể đọc lại trạng thái và **tính lại** bằng hàm thuần. Không nên lấy `nextStock` đã tính từ ảnh chụp cũ rồi thử ghi đi ghi lại vô hạn.

## 8. Idempotency và gửi sự kiện sau khi ghi

Một tác vụ ghi có thể được gọi lại do timeout, mất phản hồi hoặc cơ chế retry của hàng đợi. Client không biết giao dịch đã commit hay chưa có thể gửi lại cùng yêu cầu. Nếu không có định danh chống trùng, một yêu cầu đặt chỗ có thể bị xử lý hai lần.

**Idempotency key** là định danh ổn định cho một yêu cầu logic, ví dụ `reservationId`. Một thiết kế thường cần:

1. Ràng buộc duy nhất ở nơi lưu bản ghi đặt chỗ hoặc khóa xử lý.
2. Nếu cùng khóa được gửi lại với cùng nội dung, trả lại kết quả đã lưu thay vì thực hiện lại nghiệp vụ.
3. Nếu cùng khóa nhưng nội dung khác, từ chối xung đột; không tái sử dụng khóa để thực hiện yêu cầu mới.
4. Xác định kết quả được lưu cho cả trường hợp thành công và trường hợp từ chối, tùy hợp đồng API.

Trong giả mã ở trên, `findReservation()` chỉ minh họa ý định. Trong môi trường đồng thời, **chỉ kiểm tra trước rồi mới ghi là chưa đủ**: hai tiến trình có thể cùng thấy chưa tồn tại. Cần ràng buộc duy nhất/khóa idempotency trong cơ sở dữ liệu và xử lý xung đột duy nhất bằng cách đọc kết quả đã được tạo. Cơ chế cụ thể phụ thuộc hệ quản trị và cách lưu kết quả.

### Vì sao cần outbox?

Giả sử cập nhật tồn kho và commit cơ sở dữ liệu thành công, nhưng tiến trình gửi thông điệp `stock.reserved` bị mất mạng. Nếu sự kiện chỉ tồn tại trong bộ nhớ, dịch vụ kho có thể đã trừ hàng mà hệ thống vận chuyển không bao giờ nhận được thông báo.

Mẫu **transactional outbox** giải quyết phần ghi kép này bằng cách ghi thay đổi nghiệp vụ và bản ghi outbox trong **cùng giao dịch cơ sở dữ liệu**. Sau khi commit, một tiến trình khác đọc outbox, gửi thông điệp và đánh dấu đã xử lý. Bộ gửi vẫn có thể gửi lặp nếu crash sau khi gửi nhưng trước khi đánh dấu; vì vậy bên nhận thường cần xử lý idempotent theo `eventId`. Outbox cung cấp khả năng giao ít nhất một lần trong thiết kế phù hợp, không tự biến toàn hệ thống thành “exactly once”.

```mermaid
flowchart TD
    C[Command đặt chỗ] --> O[Điều phối / transaction]
    O --> R[Đọc tồn kho và khóa phù hợp]
    R --> F[Hàm thuần tính nextStock + events]
    F -->|Từ chối| X[Rollback / trả lý do]
    F -->|Chấp nhận| U[Cập nhật tồn kho]
    U --> B[Lưu reservation + outbox]
    B --> K[Commit giao dịch]
    K --> P[Outbox dispatcher]
    P --> M[Message broker]
    M --> S[Dịch vụ tiêu thụ idempotent]
```

## 9. Xử lý theo lô và cập nhật hàng loạt

Với một lô lớn, cách tách tương tự vẫn áp dụng. Một bước thuần có thể nhận một tập bản ghi và trả tập kết quả đã biến đổi; lớp điều phối quyết định cách chia lô, mở giao dịch và ghi theo lô.

```ts
type ProgressRow = Readonly<{
  learnerId: string;
  lessonId: string;
  secondsSpent: number;
}>;

type ProgressSummary = Readonly<{
  learnerId: string;
  totalSeconds: number;
}>;

function summarizeProgress(
  rows: readonly ProgressRow[]
): readonly ProgressSummary[] {
  const totals = new Map<string, number>();
  for (const row of rows) {
    totals.set(
      row.learnerId,
      (totals.get(row.learnerId) ?? 0) + row.secondsSpent
    );
  }
  return [...totals.entries()].map(([learnerId, totalSeconds]) => ({
    learnerId,
    totalSeconds
  }));
}
```

`summaryProgress` không đọc file hay ghi bảng; nó chỉ tạo kết quả tổng hợp. Một worker nền có thể thực hiện:

```text
1. Đọc một lô dữ liệu (ví dụ theo khoảng khóa hoặc thời gian).
2. Xác thực/chuẩn hóa dữ liệu nguồn.
3. Gọi summarizeProgress(batch).
4. Ghi kết quả bằng upsert hoặc giao dịch theo lô.
5. Lưu checkpoint sau khi commit để có thể tiếp tục khi lỗi.
```

Nếu tác vụ ghi thất bại, có thể thử lại lô dựa trên khóa và checkpoint. Cần bảo đảm phép tổng hợp có định nghĩa rõ khi một bản ghi xuất hiện ở nhiều lô, hoặc khi lô được chạy lại. `upsert` theo khóa tổng hợp và checkpoint trong giao dịch có thể giúp tránh nhân đôi kết quả; chi tiết phụ thuộc mô hình dữ liệu.

Với dữ liệu rất lớn, có thể tổ chức các mảng theo cột (SoA), xử lý tuần tự để tận dụng tính cục bộ bộ nhớ hoặc dùng SIMD cho phép tính thích hợp. Những tối ưu này nằm trong **phần biến đổi hoặc biểu diễn dữ liệu**. Cơ chế commit, khóa, retry và checkpoint vẫn thuộc lớp điều phối/lưu trữ. Tách ranh giới giúp thay cách bố trí dữ liệu mà không làm thay đổi chính sách ghi.

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Điều cần hiểu đúng |
|---|---|
| Hàm thuần chỉ là hàm không có từ khóa `async`. | Hàm `async` có thể vẫn xác định và không tác dụng phụ, nhưng tính thuần phụ thuộc việc đọc/ghi trạng thái và hành vi, không phụ thuộc cú pháp. Một hàm đồng bộ gọi biến toàn cục và sửa đối tượng vẫn không thuần. |
| Trả về `nextStock` nghĩa là tồn kho đã được cập nhật. | Đó chỉ là giá trị dự kiến. Chỉ sau khi giao dịch lưu thành công mới được báo đã ghi. |
| Dùng `Readonly` là dữ liệu bất biến tuyệt đối. | `Readonly` của TypeScript là ràng buộc lúc biên dịch; nó không tự đóng băng đối tượng ở runtime và không bảo vệ khỏi tham chiếu khác đang sửa dữ liệu. |
| Gọi hàm thuần hai lần là tác vụ ghi idempotent. | Phép tính lặp lại không tạo side effect; adapter ghi vẫn cần khóa chống trùng và ràng buộc duy nhất. |
| Ghi cơ sở dữ liệu xong rồi gửi message ngay là đủ. | Có thể mất message giữa commit và publish; transactional outbox giúp ghi ý định phát sự kiện cùng giao dịch. |
| Giao dịch tự bảo đảm mọi thứ chỉ gửi đúng một lần. | Giao dịch cơ sở dữ liệu không bao trùm mặc nhiên message broker/dịch vụ ngoài; cần outbox và consumer idempotent. |
| Hàm thuần loại bỏ nhu cầu xử lý lỗi. | Hàm vẫn cần trả kết quả từ chối có kiểu; lớp ghi vẫn cần xử lý timeout, deadlock, xung đột và lỗi mạng. |

## 11. Quy trình áp dụng trong một tính năng

Khi triển khai một thao tác thay đổi dữ liệu, có thể đi theo trình tự:

1. **Mô tả hợp đồng đầu vào:** định danh, kiểu, đơn vị, trường bắt buộc và ràng buộc. Xác thực dữ liệu chưa tin cậy ở ranh giới nhận.
2. **Xác định dữ liệu hiện tại cần thiết:** lấy trạng thái qua repository; quy định cách bảo vệ dữ liệu khỏi thay đổi cạnh tranh.
3. **Viết phép biến đổi thuần:** nhận trạng thái và command, trả quyết định, trạng thái mới hoặc lý do từ chối. Truyền thời gian, ID và chính sách qua tham số khi chúng ảnh hưởng kết quả.
4. **Kiểm thử phép biến đổi:** trường hợp thành công, dữ liệu sai, biên số lượng, nhiều dòng trùng khóa, dữ liệu rỗng và bảo đảm đầu vào không bị sửa.
5. **Viết lớp điều phối:** đặt hàm thuần trong luồng đọc/tính/ghi; không báo thành công trước khi giao dịch commit.
6. **Bảo vệ tác vụ ghi:** dùng transaction, ràng buộc duy nhất, cập nhật có điều kiện hoặc kiểm soát phiên bản tùy yêu cầu.
7. **Xử lý retry và sự kiện:** idempotency key, outbox và consumer idempotent nếu có giao tiếp bất đồng bộ.
8. **Đo hiệu năng:** nếu cần xử lý lô, tối ưu phép biến đổi và bố trí bộ nhớ sau khi đo; giữ nguyên hợp đồng và bảo đảm tính nhất quán khi ghi.

### Bài tập tự kiểm tra

Một hệ thống quản lý điểm muốn cập nhật điểm cuối kỳ của học viên và phát sự kiện `grade.finalized` cho dịch vụ chứng chỉ. Hãy trả lời:

1. Hàm thuần nên nhận những dữ liệu nào để tính điểm cuối kỳ và kiểm tra điều kiện đạt?
2. Vì sao `Date.now()` và việc gọi repository bên trong hàm tính điểm làm giảm tính xác định? Nên truyền thời gian và dữ liệu chính sách thế nào?
3. Nếu ghi điểm thành công nhưng gửi sự kiện thất bại, transactional outbox giúp xử lý ra sao?
4. Nếu client gửi lại cùng yêu cầu do timeout, cần khóa idempotency và ràng buộc nào để tránh phát sinh bản ghi hoặc sự kiện trùng?
5. Nếu 2 tiến trình đồng thời cập nhật cùng một học viên, cần cơ chế giao dịch hoặc kiểm soát phiên bản nào?

**Ghi nhớ:** Phép biến đổi thuần quyết định **dữ liệu tiếp theo nên là gì**; tác vụ ghi thực hiện **cách lưu quyết định đó một cách nhất quán**. Giữ hai trách nhiệm tách biệt giúp quy tắc nghiệp vụ dễ kiểm thử và tái sử dụng, trong khi giao dịch, idempotency, retry và outbox được quản lý ở ranh giới có đủ khả năng bảo vệ trạng thái dùng chung.
