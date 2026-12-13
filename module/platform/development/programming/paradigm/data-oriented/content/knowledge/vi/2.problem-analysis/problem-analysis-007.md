# Xác định quan hệ sở hữu và các nơi cùng tham chiếu dữ liệu

## Mục tiêu bài học

Trong **Data Oriented Programming**, việc mô tả dữ liệu bằng cấu trúc rõ ràng và tách hàm xử lý khỏi dữ liệu mới chỉ là một phần của thiết kế. Trước khi quyết định dùng dữ liệu bất biến, sao chép, lưu theo hàng (AoS), lưu theo cột (SoA) hay phân chia thành các component của ECS, cần trả lời một câu hỏi quan trọng:

> **Ai chịu trách nhiệm về một phần dữ liệu, những nơi nào đang giữ tham chiếu đến nó và nơi nào có quyền làm thay đổi nó?**

Bài học thuộc chương **Phân tích bài toán**. Ta tập trung vào quan hệ sở hữu (*ownership*) và bí danh tham chiếu (*aliasing*) như bước phân tích trước khi chọn cách tổ chức mã và bộ nhớ. Sau bài học, bạn có thể:

1. Phân biệt **dữ liệu có cùng giá trị**, **cùng đối tượng** và **bản sao độc lập**.
2. Vẽ sơ đồ đường đi của tham chiếu qua kho lưu trữ, giao diện và chức năng xử lý.
3. Chỉ ra nơi có quyền ghi, nơi chỉ đọc, thời điểm dữ liệu được tạo, thay thế hoặc ngừng sử dụng.
4. Chọn hợp lý giữa bất biến theo hợp đồng, sao chép có chủ đích, chuyển giao quyền sở hữu và dùng chung bộ đệm để xử lý hiệu quả.
5. Phát hiện rủi ro khi nhiều nơi cùng tham chiếu dữ liệu, đặc biệt ở cấu trúc lồng nhau, các mảng số và tác vụ bất đồng bộ.

## 1. Ba khái niệm cần tách biệt

**Dữ liệu** là các giá trị mà chương trình xử lý: mã đơn hàng, số lượng, giá bán, trạng thái. **Tham chiếu** là cách một biến hoặc cấu trúc khác truy cập một đối tượng có danh tính trong bộ nhớ. **Sở hữu** trong bài này là trách nhiệm và quyền hạn do thiết kế ứng dụng quy định: thành phần nào được tạo/thay thế/sửa dữ liệu và thành phần nào được chia sẻ để đọc.

Trong JavaScript/TypeScript, cơ chế quản lý bộ nhớ chủ yếu do garbage collector đảm nhiệm; ngôn ngữ **không tự động thực thi mô hình “một chủ sở hữu duy nhất”** như các ngôn ngữ có kiểm tra sở hữu ở cấp trình biên dịch. Vì vậy “chủ sở hữu” ở đây là **hợp đồng kiến trúc**, phải thể hiện qua ranh giới API và cách dùng dữ liệu.

| Thuật ngữ | Ý nghĩa | Câu hỏi phân tích |
| --- | --- | --- |
| **Owner (chủ sở hữu logic)** | Thành phần được giao trách nhiệm điều phối trạng thái và quyền ghi | Ai là nguồn dữ liệu có thẩm quyền? |
| **Alias (bí danh tham chiếu)** | Hai hay nhiều đường truy cập đến **cùng một đối tượng/vùng nhớ** | Ai nhìn thấy thay đổi nếu đối tượng bị sửa? |
| **Reader (bên đọc)** | Thành phần cần quan sát dữ liệu mà không thay đổi nó | Có cần đọc bản mới nhất hay một snapshot cố định? |
| **Writer (bên ghi)** | Thành phần có quyền thay đổi hoặc thay thế dữ liệu | Có nhiều bên cùng ghi mà không có phối hợp không? |
| **Snapshot** | Ảnh chụp dữ liệu tại một thời điểm, theo ranh giới sao chép xác định | Các phần lồng nhau đã tách tham chiếu chưa? |
| **Lifetime (vòng đời)** | Khoảng thời gian dữ liệu còn có thể được truy cập | Tham chiếu nào còn tồn tại sau khi dữ liệu “hết hiệu lực” về mặt nghiệp vụ? |

Hai đối tượng có thể có nội dung giống nhau nhưng không phải cùng một đối tượng:

```ts
const a = { quantity: 2 };
const b = a;                  // cùng tham chiếu với a
const c = { quantity: 2 };    // đối tượng độc lập, giá trị ban đầu giống a

console.log(a === b); // true
console.log(a === c); // false

b.quantity = 5;
console.log(a.quantity); // 5: a quan sát thay đổi qua cùng đối tượng
console.log(c.quantity); // 2: c không bị ảnh hưởng
```

Thay đổi **đối tượng qua một tham chiếu** khác với **gán lại biến đang giữ tham chiếu**. Khi gán lại một biến `let` sang đối tượng mới, các bí danh đang trỏ đến đối tượng cũ không tự chuyển theo. Phân biệt này rất cần thiết khi thiết kế cập nhật trạng thái.

## 2. Tình huống xuyên suốt: đơn hàng được nhiều chức năng sử dụng

Giả sử ứng dụng bán hàng có ba chức năng: màn hình đơn hàng, báo cáo doanh thu và tác vụ điều chỉnh số lượng. Cả ba đều cần đọc một đối tượng đơn hàng đang lưu trong cache.

Dữ liệu ban đầu:

```ts
type OrderStatus = "draft" | "confirmed";

type Line = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

type Order = {
  id: string;
  status: OrderStatus;
  lines: Line[];
};

const cachedOrder: Order = {
  id: "O-201",
  status: "draft",
  lines: [
    { sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const uiOrder = cachedOrder;
const reportOrder = cachedOrder;

uiOrder.lines[0].quantity = 3;
console.log(reportOrder.lines[0].quantity); // 3
```

Không có lệnh nào ở phần báo cáo yêu cầu tăng số lượng, nhưng báo cáo vẫn nhìn thấy `3`: cả `uiOrder` và `reportOrder` là bí danh của `cachedOrder`.

```mermaid
flowchart LR
    C["cachedOrder"] --> O["Order #A"]
    U["uiOrder"] --> O
    R["reportOrder"] --> O
    O --> L["lines: Array #B"]
    L --> X["Line P-01: Object #C"]
    L --> Y["Line P-02: Object #D"]
```

Trong đồ thị này, ba biến cùng trỏ đến **Order #A**. Bản thân **Order #A** giữ tham chiếu đến **Array #B**, còn mảng chứa tham chiếu đến từng dòng hàng. Một phép ghi vào **Object #C** có thể được nhìn thấy từ mọi đường đi dẫn đến đối tượng đó.

Điều cần phân tích không chỉ là `uiOrder === reportOrder`, mà còn là **mọi cấp tham chiếu lồng nhau**: đơn hàng → mảng dòng hàng → dòng hàng. Nếu chỉ sao chép lớp ngoài, các cấp bên trong vẫn có thể dùng chung.

### Bảng quan hệ sở hữu để làm rõ quyết định thiết kế

Hãy giả định **OrderStore** là nơi có thẩm quyền lưu trạng thái đơn hàng. Bảng sau ghi lại một thiết kế mục tiêu, thay vì mô tả quyền đã được TypeScript tự bảo vệ:

| Dữ liệu | Chủ sở hữu logic | Nơi cần đọc | Nơi được yêu cầu thay đổi | Chính sách chia sẻ |
| --- | --- | --- | --- | --- |
| Đơn hàng hiện tại | `OrderStore` | UI, báo cáo, lớp xuất dữ liệu | `OrderStore` sau khi kiểm tra lệnh | Cung cấp snapshot chỉ đọc |
| Dòng hàng | Cùng vòng đời với đơn | UI, bộ tính tổng | `OrderStore` cập nhật theo mã SKU | Không để UI sửa trực tiếp |
| Tổng tiền đơn | Hàm tính từ snapshot | UI, báo cáo | Không có writer riêng | Tính lại hoặc cache theo phiên bản |
| Bộ đệm số lượng phục vụ phân tích | Tác vụ xử lý theo lô | Hệ thống quét số lượng | Tác vụ được chỉ định | Xác định rõ ai giữ bộ đệm và thời điểm hết hiệu lực |

Đối với dữ liệu được đọc từ API hoặc cơ sở dữ liệu, “chủ sở hữu logic” có thể là dịch vụ hoặc kho dữ liệu nằm ngoài tiến trình; `OrderStore` chỉ là chủ sở hữu của **bản biểu diễn trong bộ nhớ ứng dụng**. Cần xác định đúng cấp sở hữu, không nhầm cache cục bộ với nguồn có thẩm quyền toàn hệ thống.

## 3. Truy tìm các nơi cùng tham chiếu dữ liệu

Khi đọc mã hiện có, hãy truy vết theo **đường đi của đối tượng**, không chỉ theo tên biến. Một đối tượng có thể được giữ lại gián tiếp trong:

- **Trường của đối tượng khác:** `session.currentOrder`, `cart.lines[0]`, `state.orders[3]`.
- **Cấu trúc lưu trữ:** `Map`, mảng, cache, singleton hoặc một kho trạng thái.
- **Tham số hàm và giá trị trả về:** việc truyền object vào hàm không mặc định tạo bản sao.
- **Closure và callback:** hàm được lưu để chạy sau vẫn có thể truy cập đối tượng mà nó đã nhận.
- **Giao diện/đăng ký sự kiện:** nhiều component, subscriber hoặc tác vụ có thể cùng giữ một tham chiếu.
- **View trên vùng nhớ:** `TypedArray.subarray()` tạo một view dùng chung bộ đệm với mảng gốc.

Ví dụ dưới đây thể hiện một dạng bí danh dễ bỏ sót:

```ts
const source = {
  id: "O-202",
  lines: [{ sku: "P-01", quantity: 2 }],
};

const copiedOuter = { ...source };
console.log(copiedOuter === source);             // false
console.log(copiedOuter.lines === source.lines); // true

copiedOuter.lines[0].quantity = 7;
console.log(source.lines[0].quantity); // 7
```

Toán tử spread `{ ...source }` chỉ sao chép **các thuộc tính ở cấp ngoài**. Trường `lines` vẫn trỏ đến cùng mảng, và phần tử của mảng vẫn trỏ đến cùng đối tượng dòng hàng. Tương tự, `array.slice()`, `[...array]` và `array.map(x => x)` tạo **mảng mới** nhưng không tự sao chép các đối tượng bên trong.

Ngược lại, việc chia sẻ **giá trị nguyên thủy bất biến** như chuỗi và số không gây ra cùng loại rủi ro sửa đối tượng. Hai đơn có cùng chuỗi `sku` là bình thường; điều cần theo dõi là các đối tượng hoặc vùng nhớ có thể biến đổi.

### Checklist khi phân tích một dòng dữ liệu

Với mỗi cấu trúc quan trọng, ghi rõ:

1. **Tạo ở đâu?** Dữ liệu được parse từ JSON, đọc từ DB hay sinh từ tính toán?
2. **Ai nắm bản có thẩm quyền?** Dữ liệu gốc thuộc store, module, tác vụ hay dịch vụ nào?
3. **Đi qua đâu?** API nào trả tham chiếu gốc; callback nào giữ nó; cache nào lưu lại?
4. **Ai có thể ghi?** Hàm nào sửa trực tiếp một trường, gán phần tử mảng hay ghi vào buffer?
5. **Đọc trong bao lâu?** Reader cần trạng thái sống liên tục hay snapshot tại thời điểm bắt đầu?
6. **Có dùng chung ở mức lồng nhau không?** Mảng, Map, đối tượng con và view có được sao chép?
7. **Nếu có nhiều writer, việc ghi được phối hợp thế nào?** Có giao dịch, hàng đợi, khóa, phiên bản hay điều phối hệ thống không?

## 4. Thiết kế quyền ghi: dữ liệu đi vào hàm, kết quả đi ra hàm

Khi phân tích thấy nhiều reader cần cùng một đơn hàng, một lựa chọn dễ hiểu là: **bên sở hữu tạo snapshot, các hàm tính toán chỉ đọc snapshot, các lệnh cập nhật trả dữ liệu mới**.

```ts
type ReadonlyLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  lines: ReadonlyArray<ReadonlyLine>;
}>;

function totalVnd(order: OrderSnapshot): number {
  return order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  );
}

// Tạo snapshot tách được mảng và các đối tượng dòng hàng
// vì mô hình Line ở đây chỉ chứa các trường nguyên thủy.
function snapshotOf(order: Order): OrderSnapshot {
  return {
    id: order.id,
    status: order.status,
    lines: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
    })),
  };
}

const originalOrder: Order = {
  id: "O-203",
  status: "draft",
  lines: [{ sku: "P-01", quantity: 2, unitPriceVnd: 150_000 }],
};

const readerSnapshot = snapshotOf(originalOrder);
originalOrder.lines[0].quantity = 6;

console.log(totalVnd(readerSnapshot)); // 300000
console.log(originalOrder.lines[0].quantity); // 6
```

`readerSnapshot` vẫn biểu diễn đơn hàng lúc số lượng là `2`. Nó không bị cập nhật ngầm bởi việc sửa `originalOrder`.

Một cập nhật kiểu **copy-on-write** có thể tạo phiên bản mới thay vì sửa dữ liệu do reader đang cầm:

```ts
function changeQuantity(
  previous: OrderSnapshot,
  sku: string,
  nextQuantity: number
): OrderSnapshot {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Số lượng phải là số nguyên dương an toàn");
  }
  if (!previous.lines.some((line) => line.sku === sku)) {
    throw new Error("Không tìm thấy SKU");
  }

  return {
    ...previous,
    lines: previous.lines.map((line) =>
      line.sku === sku ? { ...line, quantity: nextQuantity } : line
    ),
  };
}

const nextSnapshot = changeQuantity(readerSnapshot, "P-01", 4);
console.log(totalVnd(readerSnapshot)); // 300000
console.log(totalVnd(nextSnapshot));   // 600000
```

`changeQuantity` tạo đối tượng đơn mới, mảng dòng hàng mới và đối tượng mới cho dòng bị thay đổi. Các dòng **không đổi** có thể được tái sử dụng bằng tham chiếu để tiết kiệm bộ nhớ, với điều kiện **mọi bên tuân thủ hợp đồng không sửa những dòng được chia sẻ**. Mô hình `ReadonlyLine` ở đây chỉ có thuộc tính nguyên thủy; nếu sau này thêm đối tượng `metadata`, phải phân tích lại tham chiếu lồng nhau.

Một mô hình luồng dữ liệu điển hình:

```text
API / DB
   │ dữ liệu chưa tin cậy
   ▼
Kiểm tra và chuẩn hóa
   │
   ▼
Store sở hữu trạng thái ── snapshot chỉ đọc ──► UI / báo cáo
   ▲
   │ bản cập nhật mới
   └──────────── hàm biến đổi (snapshot, lệnh) ◄── lệnh đã xác thực
```

Đây là lựa chọn thiết kế, không phải quy định rằng mọi chương trình đều phải sao chép toàn bộ dữ liệu. Với tập dữ liệu rất lớn, có thể chọn chia sẻ cấu trúc bất biến, cập nhật theo phiên bản hoặc cấp quyền ghi độc quyền trong một giai đoạn xử lý.

## 5. “Chỉ đọc” và “bản sao” có nhiều cấp độ

Một số tên API nghe có vẻ bảo đảm an toàn, nhưng thực tế chỉ giới hạn hành vi ở một mức nhất định.

| Cách làm | Bảo đảm chính | Giới hạn cần nhớ |
| --- | --- | --- |
| `const object = ...` | Không gán lại tên biến `object` | Thuộc tính bên trong vẫn sửa được |
| `Readonly<T>` | Kiểm tra gán thuộc tính cấp ngoài trong TypeScript | Chỉ có hiệu lực khi kiểm tra kiểu; không khóa runtime, không tự bất biến sâu |
| `ReadonlyArray<T>` | Không gọi các thao tác sửa mảng qua kiểu chỉ đọc | Nếu `T` là đối tượng mutable, vẫn có thể sửa đối tượng phần tử |
| `{ ...object }` | Tạo đối tượng cấp ngoài mới | Các tham chiếu lồng nhau được giữ lại |
| `array.slice()` (mảng object thông thường) | Tạo mảng mới | Các đối tượng phần tử vẫn được dùng chung |
| Sao chép từng cấp cần thiết | Tách các cấp mà ứng dụng xác định | Phải cập nhật khi mô hình dữ liệu thay đổi |
| `structuredClone(data)` | Sao chép sâu nhiều loại dữ liệu tương thích | Có chi phí; có kiểu không clone được; không mặc định giữ mọi hành vi/prototype riêng |
| `Object.freeze(object)` | Ngăn thay đổi thuộc tính của đối tượng được đóng băng ở runtime | Đóng băng nông; đối tượng lồng nhau vẫn cần xử lý riêng |

Ví dụ `const` không làm đối tượng bất biến:

```ts
const line = { quantity: 2 };
line.quantity = 5; // hợp lệ: tên biến line không bị gán lại
```

Trong hệ thống TypeScript, `Readonly` rất hữu ích để **thể hiện ý định ở API**, nhưng vẫn có thể bị vượt qua qua bí danh kiểu mutable, ép kiểu hoặc mã JavaScript runtime. Do đó, phân tích quyền sở hữu phải xét cả **ai đang giữ tham chiếu gốc**, chứ không dừng ở việc hàm nhận một tham số kiểu `Readonly`.

**Chọn sao chép theo nhu cầu quan sát:** màn hình chỉnh sửa có thể cần snapshot độc lập để người dùng hủy thay đổi; báo cáo cuối ngày cần phiên bản dữ liệu nhất quán; hàm chỉ đọc chạy tức thời có thể chia sẻ dữ liệu nếu quyền ghi được kiểm soát. Sao chép sâu mọi đầu vào có thể tăng chi phí bộ nhớ và thời gian mà không tăng giá trị ở những trường hợp đó.

## 6. Quan hệ sở hữu khi tối ưu bố trí bộ nhớ: AoS, SoA và các view

Trong biểu diễn **Array of Structures (AoS)**, mỗi đơn hàng chứa đầy đủ các trường. Trong **Structure of Arrays (SoA)**, các giá trị của cùng một trường được đặt vào một mảng riêng. Với các vòng lặp quét hàng triệu giá trị, SoA và `TypedArray` có thể cải thiện tính cục bộ bộ nhớ, tạo điều kiện xử lý theo lô hoặc khai thác SIMD trong môi trường phù hợp.

Tuy nhiên, khi chuyển cách bố trí dữ liệu, **đơn vị sở hữu thay đổi**: thay vì nghĩ “ai sở hữu object đơn hàng”, cần hỏi “ai sở hữu từng mảng cột và bộ đệm bên dưới”.

```ts
const quantities = new Uint32Array([2, 3, 1, 4]);

// subarray tạo một view, không sao chép các phần tử.
const firstBatch = quantities.subarray(0, 2);
firstBatch[0] = 9;
console.log(quantities[0]); // 9

// slice của TypedArray tạo dữ liệu phần tử độc lập.
const isolatedBatch = quantities.slice(0, 2);
isolatedBatch[0] = 7;
console.log(quantities[0]); // vẫn là 9
```

Đáng chú ý, `TypedArray.prototype.slice()` **sao chép phần tử**, trong khi `Array.prototype.slice()` trên một mảng object chỉ sao chép mảng ngoài. Còn `TypedArray.prototype.subarray()` giữ chung bộ đệm và tạo một góc nhìn với khoảng chỉ số khác. Chẳng hạn:

```text
ArrayBuffer #M
  ├─ quantities:  view [0 .. 3]  ── quyền ghi thuộc batch owner
  └─ firstBatch:  view [0 .. 1]  ── cùng vùng nhớ với quantities
```

Nếu các nhóm xử lý đồng thời nhận các view bị chồng lấn và đều có quyền ghi, chúng có thể làm ảnh hưởng kết quả của nhau. Phân tích cần ghi rõ **khoảng chỉ số được giao**, quyền đọc/ghi, thời hạn sử dụng view và ai chịu trách nhiệm hợp nhất kết quả. Trong JavaScript thông thường, `await` có thể làm các tác vụ xen kẽ theo thời gian; khi dùng worker/shared memory, cần cân nhắc cơ chế đồng bộ tương ứng.

Khi làm việc với SoA, hãy giữ thêm một bất biến quan trọng: **các cột cùng chỉ số phải thuộc cùng thực thể**. Nếu lọc, sắp xếp hay xóa một cột mà không cập nhật các cột còn lại, dữ liệu có thể bị ghép sai ngay cả khi không có lỗi aliasing.

### Liên hệ ECS

Trong kiến trúc **Entity–Component–System (ECS)**, entity thường được nhận diện bằng ID, component lưu dữ liệu, system xử lý những component cần thiết. Khi phân tích quyền sở hữu, có thể lập bảng:

| Nhóm dữ liệu | Reader | Writer được chỉ định | Ranh giới phối hợp |
| --- | --- | --- | --- |
| `Position` | Renderer, hệ thống va chạm | MovementSystem | Theo pha cập nhật của một frame |
| `Velocity` | MovementSystem, công cụ quan sát | PhysicsSystem | Theo thứ tự hệ thống hoặc lịch phụ thuộc |
| `Health` | UI, hệ thống điều kiện kết thúc | DamageSystem | Gom sự kiện thay đổi trước khi áp dụng |

Bảng trên là **ví dụ phân công**: hệ thống thực có thể chọn cách khác. Ý tưởng cần nhớ là dữ liệu thành phần có thể được nhiều system đọc nhưng nên có **quy tắc rõ ràng về writer và thứ tự ghi**, nhất là khi xử lý song song. Lợi thế của ECS phụ thuộc cấu hình truy cập và cách bố trí component, không đến chỉ từ việc đổi tên lớp thành entity/system.

SIMD xử lý nhiều phần tử cùng một kiểu phép toán; nó không tự giải quyết xung đột quyền ghi. Xử lý theo lô cũng vậy: chia dữ liệu thành batch giúp kiểm soát vùng dữ liệu và hiệu năng, nhưng cần tránh vùng ghi trùng nhau hoặc thiếu nhất quán khi tổng hợp.

## 7. Các rủi ro khi có nhiều nơi ghi

### Rủi ro 1: UI sửa thẳng dữ liệu dùng chung

```ts
function editQuantityDirectly(order: Order, next: number): void {
  order.lines[0].quantity = next;
}
```

Hàm này có tác dụng phụ lên đối tượng đầu vào. Nếu `order` còn được cache, báo cáo hoặc một callback sử dụng, thay đổi có thể xuất hiện ở nơi không dự kiến. Cách khắc phục là xác định **chủ sở hữu duy nhất tiếp nhận lệnh cập nhật**, kiểm tra số lượng hợp lệ, tạo phiên bản mới hoặc ghi trong vùng dữ liệu mà nó có quyền sửa, rồi thông báo trạng thái mới cho các reader.

### Rủi ro 2: Tác vụ bất đồng bộ cùng dùng một giá trị cũ

Ví dụ tồn kho còn một sản phẩm. Hai yêu cầu đặt hàng đều đọc tồn kho trước khi chờ kiểm tra thanh toán:

```ts
type Stock = { available: number };

async function reserveUnsafely(
  stock: Stock,
  checkPayment: () => Promise<void>
): Promise<void> {
  if (stock.available <= 0) throw new Error("Hết hàng");
  await checkPayment(); // Hai lần gọi có thể cùng đi qua phép kiểm tra.
  stock.available -= 1;
}
```

Nếu hai lời gọi bắt đầu khi `available = 1` và đều qua kiểm tra trước `await`, chúng có thể lần lượt trừ xuống `0` rồi `-1`. Đây là **lỗi phối hợp trên trạng thái chung**, dù JavaScript trên một event loop không nhất thiết chạy hai dòng lệnh cùng một thời điểm.

Với tồn kho thực tế, thao tác “kiểm tra còn hàng + trừ hàng” cần **nguyên tử ở nguồn dữ liệu có thẩm quyền**, ví dụ cập nhật có điều kiện trong giao dịch cơ sở dữ liệu hoặc một cơ chế cấp phát có phối hợp. Chỉ dùng `Readonly`, clone dữ liệu hay đặt một writer trong tiến trình ứng dụng không tự bảo đảm đúng khi có nhiều tiến trình hoặc nhiều máy chủ.

### Rủi ro 3: Giữ một tham chiếu quá lâu

Một tác vụ xuất báo cáo giữ tham chiếu tới đối tượng mutable được cache. Trong lúc tạo báo cáo, store cập nhật vài dòng hàng. Kết quả có thể kết hợp dữ liệu từ những thời điểm khác nhau. Cần quyết định **tính nhất quán theo thời điểm**: cố định snapshot, dùng phiên bản dữ liệu, khóa ghi trong khoảng rất ngắn hoặc đọc từ nguồn có cơ chế snapshot phù hợp.

## 8. Cách lập bản đồ sở hữu cho một bài toán mới

Trước khi viết lớp, hàm hay chọn cấu trúc dữ liệu, hãy đi theo trình tự:

1. **Liệt kê thực thể và dữ liệu:** đơn hàng, dòng hàng, số tiền, snapshot báo cáo, buffer phân tích. Mỗi đối tượng cần có phạm vi rõ ràng.
2. **Đánh dấu nơi sinh và nơi lưu có thẩm quyền:** API, DB, store cục bộ, hàm tính toán hoặc worker.
3. **Vẽ đồ thị tham chiếu:** các cạnh từ biến, trường, phần tử mảng, cache, closure hoặc view đến đối tượng/buffer thực. Với kiểu lồng nhau, mở rộng đến cấp có thể bị sửa.
4. **Phân quyền đọc và ghi:** đánh dấu các writer hiện tại; nếu cùng ghi, quyết định cách phối hợp hoặc thu hẹp quyền ghi.
5. **Xác định thời điểm quan sát:** reader cần nhìn thấy cập nhật ngay, hay cần snapshot ổn định trong một tác vụ?
6. **Chọn ranh giới dữ liệu:** tham số `Readonly`, bản sao theo yêu cầu, thông điệp/lệnh cập nhật, bộ đệm tách biệt hoặc view chỉ đọc theo quy ước.
7. **Đo khi cần tối ưu:** chỉ đổi sang SoA, chia batch hay triển khai SIMD khi phép đo cho thấy lợi ích tương xứng với chi phí chuyển đổi và độ phức tạp quản lý tham chiếu.

Đầu ra của phân tích nên là một **bảng sở hữu** có thể kiểm tra trong review mã:

| Cấu trúc | Owner/nguồn thẩm quyền | Alias và reader | Writer | Thời hạn dữ liệu | Quy tắc |
| --- | --- | --- | --- | --- | --- |
| `OrderSnapshot` | Store tạo snapshot | UI, báo cáo | Không qua snapshot | Tới khi reader dùng xong | Không sửa đầu vào; cập nhật tạo phiên bản mới |
| `Inventory.available` | Dịch vụ tồn kho/DB | API, dịch vụ đặt hàng | Giao dịch đặt hàng | Theo bản ghi kho | Kiểm tra và trừ nguyên tử |
| `quantities: Uint32Array` | Tác vụ phân tích | Các view theo lô | Một pha ghi được chỉ định | Theo vòng xử lý | Xác định vùng ghi, tránh view chồng lấn |

## 9. Bài tập tự luyện

**Bài 1 – Tìm bí danh.** Cho đoạn mã:

```ts
const o1 = { lines: [{ quantity: 1 }] };
const o2 = { ...o1 };
const o3 = { lines: o1.lines.map((line) => ({ ...line })) };

o2.lines[0].quantity = 4;
console.log(o1.lines[0].quantity);
console.log(o3.lines[0].quantity);
```

Dự đoán hai kết quả và giải thích **cấp nào được sao chép**. Đáp án kiểm tra: `4` và `1`.

**Bài 2 – Bảng sở hữu.** Một ứng dụng có cache sản phẩm, trang chi tiết, giỏ hàng và dịch vụ cập nhật giá. Hãy lập bảng gồm owner, reader, writer, vòng đời và chính sách đồng bộ. Quyết định giỏ hàng lưu **giá tại thời điểm thêm hàng** hay luôn dùng **giá hiện tại**, rồi giải thích ảnh hưởng đến snapshot và dữ liệu được chia sẻ.

**Bài 3 – Chọn cách copy.** Một đối tượng đơn hàng có `lines: { sku, quantity }[]` và `shippingAddress: { city, district }`. Hãy viết hàm tạo bản sao để giao diện sửa địa chỉ và số lượng nhưng vẫn có thể hủy thay đổi mà không ảnh hưởng bản đang lưu. Tự kiểm tra `copy.lines[0] !== original.lines[0]` và `copy.shippingAddress !== original.shippingAddress`.

**Bài 4 – Phân vùng xử lý theo lô.** Có `Uint32Array` gồm một triệu phần tử. Chia thành bốn view không giao nhau cho bốn tác vụ cập nhật chỉ số của mỗi vùng. Hãy mô tả cách bảo đảm không có hai tác vụ ghi lên cùng một chỉ số và cách xác định thời điểm hoàn tất trước khi đọc kết quả toàn bộ.

## Ghi nhớ

- **Sở hữu là câu hỏi về trách nhiệm và quyền ghi; tham chiếu là câu hỏi về đường truy cập đến cùng đối tượng hoặc vùng nhớ.**
- Một bản sao cấp ngoài không bảo đảm các cấu trúc lồng nhau đã tách; `Readonly` cũng không tự làm dữ liệu bất biến ở runtime.
- Nhiều nơi cùng **đọc** có thể an toàn khi dữ liệu ổn định; nhiều nơi cùng **ghi** đòi hỏi phân quyền và phối hợp rõ ràng.
- AoS, SoA, ECS, xử lý theo lô và SIMD có thể thay đổi đơn vị chia sẻ dữ liệu; luôn truy vết đến cấp mảng, component hoặc buffer thật sự được truy cập.
- Trước khi tối ưu bộ nhớ và hiệu năng, hãy làm rõ **owner → alias/reader → writer → vòng đời → ranh giới nhất quán** để tránh lỗi khó dự đoán và giữ thiết kế dễ hiểu.
