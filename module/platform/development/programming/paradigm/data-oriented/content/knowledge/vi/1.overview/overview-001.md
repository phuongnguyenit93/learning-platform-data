# Lập trình định hướng dữ liệu là gì và dữ liệu giữ vai trò trung tâm ra sao

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **lập trình định hướng dữ liệu (Data-Oriented Programming)** và lý do đặt dữ liệu ở trung tâm khi thiết kế phần mềm.
2. Phân biệt việc **mô hình hóa dữ liệu rõ ràng** với việc **bố trí dữ liệu để xử lý hiệu quả**; hiểu điểm giao nhau giữa Data-Oriented Programming và Data-Oriented Design.
3. Tổ chức một luồng xử lý gồm **đầu vào → kiểm tra hợp đồng → biến đổi dữ liệu → tác động ra bên ngoài**, đồng thời kiểm soát trạng thái biến đổi.
4. Nhận biết khi nào cách tổ chức theo **bản ghi, mảng cột, xử lý theo lô, ECS hoặc SIMD** có ích, và khi nào cần đo đạc trước khi tối ưu.

## 1. Đặt câu hỏi về dữ liệu trước khi chọn lớp hay hàm

Giả sử một ứng dụng nhận đơn hàng, tính tổng tiền, áp dụng giảm giá, lưu kết quả và gửi thông báo. Bạn có thể bắt đầu bằng các lớp như `Order`, `OrderService`, `DiscountManager` hoặc bằng danh sách hàm. Tuy nhiên, trước khi quyết định cấu trúc mã, có những câu hỏi cơ bản hơn:

- **Dữ liệu là gì?** Một đơn hàng có mã, các dòng sản phẩm, số lượng và đơn giá.
- **Dữ liệu hợp lệ khi nào?** Mã đơn không rỗng; số lượng là số nguyên dương; đơn giá không âm; tiền được biểu diễn thống nhất theo một đơn vị.
- **Dữ liệu thay đổi như thế nào?** Thêm sản phẩm tạo trạng thái đơn hàng mới; tính tổng tạo ra giá trị dẫn xuất.
- **Ai có quyền thay đổi dữ liệu?** Phần tính giá chỉ đọc; phần lưu trữ thực hiện ghi; dữ liệu ngoài hệ thống phải được kiểm tra trước khi sử dụng.
- **Dữ liệu được đọc theo mẫu nào?** Tính tổng chỉ cần số lượng và đơn giá; hiển thị hóa đơn lại cần tên và thông tin sản phẩm.

**Lập trình định hướng dữ liệu** bắt đầu từ những câu hỏi đó: làm rõ hình dạng, ý nghĩa, ràng buộc, dòng chảy và cách sử dụng dữ liệu, rồi chọn các thao tác và cách tổ chức chương trình phù hợp.

> “Dữ liệu giữ vai trò trung tâm” không có nghĩa là mọi logic phải viết trong cơ sở dữ liệu, mọi biến đều phải công khai, hoặc chương trình không được có lớp. Điều đó có nghĩa **mô hình dữ liệu và cách dữ liệu được xử lý là cơ sở để đưa ra quyết định thiết kế**.

## 2. Hai góc nhìn thường cùng được gọi là “định hướng dữ liệu”

Thuật ngữ trong tài liệu kỹ thuật không phải lúc nào cũng được dùng hoàn toàn thống nhất. Trong phạm vi bài học này, cần nhận diện hai góc nhìn có liên hệ nhưng mục đích nhấn mạnh khác nhau:

| Góc nhìn | Câu hỏi trọng tâm | Kỹ thuật thường gặp | Mục tiêu |
|---|---|---|---|
| **Data-Oriented Programming (DOP)**, theo hướng tổ chức logic quanh dữ liệu | Dữ liệu được biểu diễn, xác thực, biến đổi và truyền qua hệ thống ra sao? | Bản ghi rõ cấu trúc, hợp đồng dữ liệu, hàm biến đổi, dữ liệu bất biến khi phù hợp, tách phần thuần khỏi I/O | Dễ hiểu, dễ thử nghiệm, dễ trao đổi giữa các phần của hệ thống |
| **Data-Oriented Design (DOD)**, theo hướng tổ chức phép tính quanh dữ liệu | Bộ xử lý đọc những trường nào, theo thứ tự nào, với chi phí bộ nhớ ra sao? | Data locality, mảng cột (SoA), xử lý theo lô, ECS, SIMD, đo đạc bộ nhớ/cache | Khai thác tốt hơn đường đi dữ liệu và hiệu năng trên khối lượng lớn |

Hai góc nhìn **không đồng nghĩa**: một hàm thuần biến đổi JSON chưa chắc có bố trí bộ nhớ tối ưu; một vòng lặp xử lý mảng liên tục có thể chủ động cập nhật tại chỗ thay vì tạo bản sao bất biến. Điểm chung là **không xem dữ liệu chỉ như chi tiết bị che giấu bên trong các đối tượng**, mà nghiên cứu trực tiếp cấu trúc, quy tắc và cách truy cập dữ liệu.

Ví dụ, hệ thống đặt hàng có thể dùng bản ghi bất biến và hàm tính tiền thuần để tránh lỗi trạng thái. Ngược lại, hệ thống mô phỏng hàng triệu hạt có thể lưu vị trí và vận tốc thành các mảng số liên tiếp rồi cập nhật tại chỗ theo từng khung hình. Cả hai đều xuất phát từ nhu cầu xử lý dữ liệu cụ thể.

## 3. Dữ liệu giữ vai trò trung tâm trong thiết kế phần mềm như thế nào?

### 3.1. Hình dạng và ý nghĩa dữ liệu phải được mô tả rõ

Một bản ghi không chỉ là tập hợp các trường. Nó còn có **ngữ nghĩa và bất biến (invariants)**:

| Thành phần | Ví dụ trong đơn hàng | Câu hỏi phải xác định |
|---|---|---|
| Danh tính | `id: "DH-1042"` | Mã có duy nhất trong phạm vi nào? Có được sửa không? |
| Cấu trúc | `lines: OrderLine[]` | Mỗi dòng gồm những trường gì? Danh sách có thể rỗng không? |
| Ràng buộc | `quantity > 0` | Giá trị nào bị từ chối ngay khi nhận? |
| Đơn vị | `unitPriceCents: 12500` | Đơn vị tiền là gì? Quy tắc làm tròn ra sao? |
| Giá trị dẫn xuất | `subtotalCents` | Có cần lưu lại hay có thể tính từ các dòng hàng? |
| Vòng đời | Đơn nháp → đã thanh toán | Chuyển trạng thái nào hợp lệ, ai được thực hiện? |

Tên trường chính xác, đơn vị và quy tắc hợp lệ giúp giảm các lỗi như nhầm tiền đồng với tiền xu, dùng chuỗi cho số lượng, hoặc tính giá từ dữ liệu chưa kiểm tra.

### 3.2. Luồng dữ liệu cần thấy được

Một đường đi đơn giản có thể mô tả như sau:

```mermaid
flowchart LR
    A["Đầu vào bên ngoài<br/>JSON / API / biểu mẫu"] --> B["Kiểm tra và chuẩn hóa<br/>schema / bất biến"]
    B --> C["Dữ liệu nghiệp vụ<br/>cấu trúc rõ ràng"]
    C --> D["Hàm biến đổi / tính toán"]
    D --> E["Kết quả mới"]
    E --> F["Ranh giới tác động<br/>CSDL / mạng / thông báo"]
```

Mỗi bước có trách nhiệm cụ thể. Đầu vào bên ngoài là **không đáng tin cậy** cho đến khi được xác thực; phép tính dùng dữ liệu đã hợp lệ; lưu cơ sở dữ liệu hoặc gọi mạng được gom tại nơi có thể theo dõi lỗi và thử lại.

Phần lớn hệ thống thực vẫn cần trạng thái và I/O. Điểm quan trọng là nhận ra **ranh giới** giữa dữ liệu đầu vào, phép biến đổi và tác động bên ngoài.

### 3.3. Dữ liệu có thể có nhiều cách sử dụng

Cùng bản ghi đơn hàng có thể được tính tiền, hiển thị trên màn hình, ghi log có kiểm soát, hoặc xuất báo cáo. Các thao tác này thường **đọc cùng một dữ liệu theo cách khác nhau**. Khi dữ liệu được mô tả độc lập với một đối tượng mang quá nhiều trách nhiệm, việc viết thêm phép biến đổi thường đơn giản hơn.

Tuy vậy, **không có nghĩa là mở toàn bộ dữ liệu cho mọi nơi sửa tùy ý**. Bạn vẫn cần quyền sở hữu trạng thái, kiểm tra đầu vào, phân quyền nghiệp vụ và một nơi chịu trách nhiệm ghi.

## 4. Ví dụ TypeScript: dữ liệu tường minh và hàm biến đổi

Ta xây dựng một phần nhỏ của quy trình báo giá. Mỗi dòng hàng chứa mã sản phẩm, số lượng và đơn giá tính bằng **đơn vị nhỏ nhất của tiền tệ** (ở đây dùng `Cents` cho ví dụ, không phải quy ước áp dụng cho mọi loại tiền). Đơn hàng và kết quả báo giá là các bản ghi; việc tính giá nằm trong hàm riêng.

```typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type Order = Readonly<{
  id: string;
  lines: ReadonlyArray<OrderLine>;
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  totalCents: number;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null &&
    !Array.isArray(value);
}

// Chặn dữ liệu không hợp lệ tại ranh giới đầu vào.
// Đồng thời sao chép các trường được phép dùng vào mô hình nội bộ.
function parseOrder(raw: unknown): Order {
  if (!isRecord(raw) ||
      typeof raw.id !== "string" ||
      raw.id.trim() === "" ||
      !Array.isArray(raw.lines)) {
    throw new Error("Đơn hàng không hợp lệ");
  }

  const lines: OrderLine[] = raw.lines.map((item: unknown) => {
    if (!isRecord(item) ||
        typeof item.sku !== "string" ||
        item.sku.trim() === "" ||
        typeof item.quantity !== "number" ||
        !Number.isSafeInteger(item.quantity) ||
        item.quantity <= 0 ||
        typeof item.unitPriceCents !== "number" ||
        !Number.isSafeInteger(item.unitPriceCents) ||
        item.unitPriceCents < 0) {
      throw new Error("Dòng hàng không hợp lệ");
    }

    return {
      sku: item.sku,
      quantity: item.quantity,
      unitPriceCents: item.unitPriceCents
    };
  });

  return { id: raw.id, lines };
}

// Hàm tính báo giá không sửa đơn hàng và không gọi I/O.
// 1 basis point = 0,01%; 1000 basis points = 10%.
function quoteOrder(order: Order, discountBps: number): Quote {
  if (!Number.isInteger(discountBps) ||
      discountBps < 0 || discountBps > 10_000) {
    throw new Error("Mức giảm giá không hợp lệ");
  }

  const subtotalCents = order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceCents, 0
  );
  if (!Number.isSafeInteger(subtotalCents)) {
    throw new RangeError("Tổng tiền vượt giới hạn số nguyên an toàn");
  }

  // Ví dụ này làm tròn một lần trên tổng đơn hàng.
  const discountCents = Math.round(subtotalCents * discountBps / 10_000);

  return {
    subtotalCents,
    discountCents,
    totalCents: subtotalCents - discountCents
  };
}

// Thay đổi đơn hàng bằng cách tạo bản ghi mới.
function withAddedLine(order: Order, line: OrderLine): Order {
  return { ...order, lines: [...order.lines, { ...line }] };
}

const raw: unknown = {
  id: "DH-1042",
  lines: [
    { sku: "BOOK", quantity: 2, unitPriceCents: 12500 },
    { sku: "PEN", quantity: 3, unitPriceCents: 2500 }
  ]
};

const order = parseOrder(raw);
const firstQuote = quoteOrder(order, 1000);
// { subtotalCents: 32500, discountCents: 3250, totalCents: 29250 }

const updatedOrder = withAddedLine(order, {
  sku: "ERASER", quantity: 1, unitPriceCents: 3500
});
const nextQuote = quoteOrder(updatedOrder, 1000);
// { subtotalCents: 36000, discountCents: 3600, totalCents: 32400 }

// firstQuote và order vẫn giữ giá trị ban đầu.
```

Có bốn đặc điểm cần quan sát:

1. **Mô hình là dữ liệu có ý nghĩa.** `Order`, `OrderLine` và `Quote` mô tả những thông tin cần trao đổi; không bắt buộc phải có đối tượng gắn cả dữ liệu lẫn mọi hành vi.
2. **Kiểm tra trước khi xử lý.** `parseOrder` nhận kiểu `unknown`, xác minh các điều kiện cơ bản và tạo bản ghi mới. TypeScript chỉ kiểm tra kiểu khi biên dịch; một giá trị JSON từ mạng vẫn cần kiểm tra **lúc chạy**.
3. **Tính toán tách khỏi I/O.** Với cùng `order` và `discountBps`, `quoteOrder` cho cùng kết quả, không ghi đè đầu vào và không gửi yêu cầu mạng. Đây là dạng hàm thuần (pure function) dễ kiểm thử.
4. **Thay đổi được biểu diễn rõ.** `withAddedLine` trả về trạng thái mới; người gọi có thể so sánh đơn cũ, đơn mới hoặc hoàn tác bằng cách giữ lại phiên bản trước.

**Các giới hạn cần hiểu đúng:** `Readonly` và `ReadonlyArray` chủ yếu bảo vệ ở mức kiểu TypeScript, không tự đóng băng dữ liệu trong JavaScript lúc chạy. Hàm `withAddedLine` giả định dòng hàng mới đã hợp lệ từ lớp gọi; đầu vào bên ngoài phải đi qua bước xác thực. Ví dụ dùng `number` và cách làm tròn theo tổng đơn hàng để dễ học; hệ thống thanh toán thật cần chính sách tiền tệ, giới hạn giá trị, quy tắc làm tròn, tràn số và có thể cần số nguyên lớn hoặc thư viện số thập phân chính xác.

### 4.1. Có phải cách này loại bỏ lập trình hướng đối tượng?

Không. Một thiết kế hướng đối tượng tốt cũng có thể đảm bảo bất biến, sử dụng value object, giới hạn tác động phụ và giữ các phương thức dễ kiểm thử. Khác biệt là **điểm xuất phát**: khi ưu tiên dữ liệu, ta chủ động hỏi một thao tác cần trường nào và sẽ tạo kết quả gì, trước khi quyết định gói chúng vào lớp, mô-đun hay hàm.

Chẳng hạn, một đối tượng kết nối cơ sở dữ liệu cần quản lý tài nguyên và vòng đời; dùng lớp có thể hợp lý. Còn phép tính báo giá là phép biến đổi trên dữ liệu; biểu diễn dưới dạng hàm thuần thường giúp trách nhiệm dễ nhìn hơn. Hai cách có thể sống chung trong một ứng dụng.

## 5. Hợp đồng dữ liệu và trạng thái biến đổi

### Hợp đồng dữ liệu: hơn cả khai báo kiểu

**Hợp đồng dữ liệu (data contract)** mô tả điều kiện mà bên cung cấp và bên tiêu thụ dữ liệu cùng thống nhất. Ít nhất nên nêu:

- **Cấu trúc và kiểu:** trường bắt buộc, trường tùy chọn, danh sách, enum.
- **Bất biến và ý nghĩa:** giới hạn giá trị, đơn vị, mối quan hệ giữa các trường, quy tắc trùng lặp.
- **Quy tắc lỗi:** từ chối bản ghi, trả thông báo lỗi, hay chuẩn hóa được phép.
- **Quyền sở hữu và phiên bản:** ai tạo/sửa dữ liệu, cách thay đổi schema và giữ tương thích.
- **Phạm vi tin cậy:** dữ liệu từ API, file, hàng đợi hay database có cần kiểm tra lại không.

Ví dụ, `quantity: number` chưa đủ nghĩa. `quantity` phải là **số nguyên dương**, còn `unitPriceCents` phải **không âm**, và số tiền cần thống nhất đơn vị. Bản ghi hợp lệ về mặt cú pháp vẫn có thể sai nghiệp vụ, như đặt hàng sản phẩm đã ngừng bán; quy tắc này đòi hỏi dữ liệu hoặc thao tác kiểm tra bổ sung.

**Nguyên tắc thực tế:** kiểm tra nghiêm ngặt tại các ranh giới tiếp nhận; sau đó các hàm nội bộ có thể dựa vào kiểu và bất biến đã xác lập. Khi dữ liệu đi qua ranh giới tin cậy mới, cân nhắc kiểm tra lại.

### Giảm trạng thái biến đổi chung, không phủ nhận mọi phép gán

Nếu nhiều thành phần cùng sở hữu một đối tượng và thay đổi nó theo thời gian, kết quả có thể phụ thuộc vào **thứ tự gọi hàm**. Khi lỗi xuất hiện, người đọc phải truy ngược ai đã thay đổi trường nào. Một cách giảm độ phức tạp là biểu diễn thay đổi bằng:

```text
oldState + command -> newState
```

Ví dụ, “đơn hàng hiện tại” là một giá trị đầu vào; “thêm dòng hàng” tạo một giá trị mới. Việc **lưu phiên bản mới** vào cơ sở dữ liệu vẫn là tác động phụ, nhưng nằm ở bước được chỉ rõ.

Bất biến không miễn phí: sao chép mảng lớn trong mỗi lần cập nhật có thể tốn bộ nhớ và thời gian. Với dữ liệu lớn hoặc cập nhật liên tục, có thể dùng cấu trúc chia sẻ dữ liệu, cập nhật theo lô, hoặc **cho phép mutation trong phạm vi sở hữu rõ ràng**. Điều cần tránh nhất là trạng thái thay đổi ngầm và khó kiểm soát.

### Tách phần tính toán khỏi phần tác động bên ngoài

Ví dụ luồng nghiệp vụ:

```text
HTTP request
  -> parse/validate
  -> calculateQuote(order, rule)
  -> persistQuote(quote)      // ghi cơ sở dữ liệu
  -> publishQuoteEvent(...)   // gửi sự kiện
  -> HTTP response
```

`calculateQuote` có thể được thử nghiệm chỉ bằng dữ liệu đầu vào và kết quả kỳ vọng. Các bước ghi dữ liệu, gọi mạng hoặc phát sự kiện cần kiểm tra bổ sung về lỗi I/O, tính nhất quán, idempotency và khả năng thử lại. Tách chúng ra làm rõ **loại lỗi** và **cách xử lý**.

## 6. Khi dữ liệu trung tâm dẫn tới thiết kế bộ nhớ

Ở mức nghiệp vụ, câu hỏi chính là *dữ liệu biểu diễn điều gì*. Ở mức hiệu năng, cần hỏi thêm *phép tính đọc dữ liệu nào, theo thứ tự nào*.

Giả sử mô phỏng có một triệu hạt. Mỗi hạt có tọa độ `x, y` và vận tốc `vx, vy`. Mỗi khung hình, chương trình cập nhật:

\[
x_{\mathrm{new}} = x_{\mathrm{old}} + v_x \Delta t,\qquad
y_{\mathrm{new}} = y_{\mathrm{old}} + v_y \Delta t.
\]

### 6.1. Array of Structures (AoS) và Structure of Arrays (SoA)

**AoS — mảng các bản ghi** (minh họa theo cấu trúc logic):

```text
[
  {x: 1, y: 2, vx: 0.1, vy: 0.2},
  {x: 3, y: 4, vx: 0.2, vy: 0.1},
  {x: 5, y: 6, vx: 0.0, vy: 0.3}
]
```

**SoA — một nhóm mảng theo trường**:

```text
x:  [1,   3,   5  ]
y:  [2,   4,   6  ]
vx: [0.1, 0.2, 0.0]
vy: [0.2, 0.1, 0.3]
```

Cách nhìn trực quan:

```mermaid
flowchart TB
    subgraph A["AoS: theo từng thực thể"]
      direction LR
      A1["Hạt 1<br/>x y vx vy"] --- A2["Hạt 2<br/>x y vx vy"] --- A3["Hạt 3<br/>x y vx vy"]
    end
    subgraph B["SoA: theo từng thuộc tính"]
      direction TB
      B1["x: x1 x2 x3 …"]
      B2["y: y1 y2 y3 …"]
      B3["vx: vx1 vx2 vx3 …"]
      B4["vy: vy1 vy2 vy3 …"]
    end
```

| Đặc điểm | AoS | SoA |
|---|---|---|
| Tổ chức logic | Các thuộc tính của một thực thể nằm cùng bản ghi | Các giá trị cùng thuộc tính nằm trong một mảng |
| Hợp với thao tác | Đọc nhiều trường của từng thực thể | Duyệt một vài trường trên rất nhiều thực thể |
| Ưu điểm có thể có | Trực quan, thuận tiện xử lý từng thực thể | Giúp truy cập tuần tự, tận dụng cache/băng thông tốt trong một số tác vụ |
| Chi phí và đánh đổi | Duyệt một trường có thể kéo theo dữ liệu không cần thiết | Quản lý nhiều mảng, đồng bộ chỉ số, có thể bất tiện khi thao tác theo từng thực thể |

Trong JavaScript, **mảng các object không nhất thiết nằm liên tiếp trong bộ nhớ như một mảng cấu trúc của C/C++**. Vì vậy, hình AoS trên chỉ thể hiện cách tổ chức logic; hiệu năng thực phụ thuộc engine và kiểu dữ liệu. Ngược lại, `Float32Array` cung cấp vùng lưu trữ số liên tục, phù hợp hơn khi muốn kiểm soát bố cục cột.

### 6.2. Ví dụ cập nhật theo cột bằng typed array

```typescript
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advanceParticles(data: ParticleColumns, dt: number): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}

const particles: ParticleColumns = {
  x: new Float32Array([1, 3]),
  y: new Float32Array([2, 4]),
  vx: new Float32Array([0.5, 1]),
  vy: new Float32Array([0, -0.5])
};

advanceParticles(particles, 2);
// x = [2, 5]; y = [2, 3]
```

Hàm cố ý **cập nhật tại chỗ** để tránh tạo nhiều bản sao mỗi khung hình. Điều này không trái với mục tiêu giảm trạng thái biến đổi khó kiểm soát: các mảng có chủ sở hữu rõ ràng, thuật toán cập nhật tập trung trong một hệ thống và không yêu cầu mọi đối tượng khác tự ý sửa chúng.

Lưu ý, `Float32Array` có độ chính xác dấu phẩy động 32 bit; phép tính có thể bị làm tròn. Không nên dùng biểu diễn này để xử lý tiền tệ chính xác. SoA cũng **không tự động nhanh hơn** trong mọi chương trình: tạo bộ nhớ, chi phí truy cập, tối ưu hóa của runtime và tỷ lệ dữ liệu thật sự được đọc đều ảnh hưởng kết quả.

### 6.3. Data locality, xử lý theo lô, ECS và SIMD

**Data locality (tính cục bộ dữ liệu)**: CPU và hệ thống bộ nhớ thường khai thác tốt truy cập vào các vùng gần nhau, nhất là khi vòng lặp đi theo thứ tự tuần tự. Nếu một thao tác chỉ cần `x` và `vx`, việc đọc liên tục hai cột này có thể hữu ích hơn việc lần qua nhiều đối tượng chứa cả các trường không dùng đến. Tính cục bộ cần xét cả không gian (địa chỉ gần nhau) lẫn thời gian (dữ liệu được dùng lại sớm).

**Xử lý theo lô (batch processing)**: gom nhiều phần tử rồi áp dụng cùng một phép biến đổi. Thay vì mỗi thực thể tự gọi xử lý riêng kèm nhiều lần điều phối, chương trình duyệt một tập dữ liệu theo vòng lặp. Cách này có thể giảm chi phí điều phối và giúp dễ phân tích mẫu truy cập bộ nhớ.

**Entity–Component–System (ECS)**: một cách kiến trúc thường gặp trong game và mô phỏng, gồm:

- **Entity:** định danh cho một thực thể.
- **Component:** dữ liệu có cấu trúc, ví dụ `Position`, `Velocity`, `Health`.
- **System:** thao tác trên những thực thể có các component phù hợp.

Chẳng hạn, `MovementSystem` chọn các thực thể có cả `Position` và `Velocity` rồi cập nhật vị trí theo vận tốc. Dữ liệu có thể được nhóm theo component hoặc nhóm kiểu thực thể (archetype) để duyệt hiệu quả. ECS **không đồng nghĩa** với việc mọi component bắt buộc dùng mảng cột, và việc dùng ECS không bảo đảm cải thiện hiệu năng: cách lưu trữ, truy vấn, thêm/xóa component và mẫu truy cập đều quan trọng.

**SIMD (Single Instruction, Multiple Data)**: một lệnh xử lý nhiều phần tử dữ liệu độc lập cùng lúc, thường qua vector của CPU hoặc cơ chế liên quan. Cấu trúc dữ liệu liên tục và phép toán lặp lại có thể tạo điều kiện thuận lợi cho vector hóa, nhưng **SIMD không tự xuất hiện chỉ vì đã dùng SoA**. Khả năng tận dụng phụ thuộc ngôn ngữ, trình biên dịch, runtime, phần cứng và cách triển khai cụ thể.

Những kỹ thuật này tập trung vào **đường đi của dữ liệu qua bộ nhớ và phép tính**. Chúng có ích nhất khi có lượng dữ liệu đáng kể và phép đo chỉ ra rằng CPU, cache hay băng thông bộ nhớ là nút thắt.

## 7. Kết hợp tính dễ hiểu với hiệu năng: hai phạm vi khác nhau

Một hệ thống có thể áp dụng **dữ liệu gần như bất biến ở ranh giới nghiệp vụ** và **cập nhật có kiểm soát trong vòng lặp hiệu năng cao**.

| Phạm vi | Ưu tiên thường hợp lý | Ví dụ |
|---|---|---|
| API và dữ liệu nghiệp vụ | Hợp đồng rõ, xác thực đầu vào, thay đổi quan sát được | `parseOrder`, `quoteOrder` |
| Xử lý luồng, ETL, phân tích | Biến đổi có thể kiểm chứng, xử lý theo lô, giảm bản sao không cần thiết | Lọc và tổng hợp một triệu giao dịch |
| Game, mô phỏng, tính toán số | Truy cập bộ nhớ có kế hoạch, phân bổ ít, mutation có sở hữu | `advanceParticles` |
| Tích hợp và lưu trữ | Phân định I/O, lỗi, giao dịch và quyền ghi | Lưu báo giá, phát sự kiện |

Không có quy tắc “mọi dữ liệu phải bất biến” hoặc “mọi thứ phải là SoA”. Chọn giải pháp từ **yêu cầu tính đúng, giới hạn bộ nhớ, tốc độ và độ phức tạp bảo trì**. Nếu hiệu năng là lý do thay đổi bố cục, hãy đo trên bài toán thực tế.

## 8. Quy trình áp dụng khi thiết kế một tính năng

1. **Liệt kê dữ liệu và vòng đời.** Dữ liệu xuất phát từ đâu, ai sở hữu, ai tiêu thụ, khi nào thay đổi, khi nào hết hiệu lực?
2. **Định nghĩa mô hình và bất biến.** Đặt tên trường rõ nghĩa, thống nhất đơn vị và xác định trạng thái hợp lệ.
3. **Xác định ranh giới tin cậy.** Kiểm tra, chuẩn hóa và loại bỏ trường không được phép ở đầu vào; xử lý lỗi minh bạch.
4. **Tách biến đổi khỏi tác động phụ.** Tìm các phép tính có thể viết thành hàm nhận dữ liệu và trả kết quả; đưa ghi CSDL/gọi mạng ra ranh giới riêng.
5. **Quyết định quyền thay đổi.** Dùng dữ liệu bất biến nơi cần dễ suy luận; cho phép cập nhật tại chỗ trong vùng sở hữu rõ ràng khi có lợi.
6. **Quan sát mẫu truy cập.** Với phần nặng tính toán, xem các trường nào được đọc cùng nhau, quy mô dữ liệu, bộ nhớ cấp phát và cách duyệt.
7. **Đo rồi mới đổi cấu trúc.** Dùng benchmark đại diện và profiler trước khi chuyển AoS sang SoA, dùng ECS hoặc tối ưu vector hóa. Đo lại sau khi thay đổi và kiểm tra tính đúng.

### Khi nào nên áp dụng mạnh?

Cách tiếp cận này rất hữu ích cho hệ thống nhận dữ liệu từ nhiều nguồn, luồng xử lý nghiệp vụ có nhiều bước, các bài toán phân tích theo lô, game/simulation, hoặc dịch vụ cần kết quả dễ tái hiện khi kiểm thử. Lợi ích có thể là **mô hình dễ hiểu**, **dữ liệu trao đổi nhất quán**, **ít lỗi do trạng thái chia sẻ** hoặc **hiệu năng tốt hơn** ở các điểm nóng đã đo được.

### Những đánh đổi thường gặp

- **Quá nhiều bản sao:** liên tục tạo bản ghi và mảng mới có thể tốn CPU và bộ nhớ.
- **Mô hình quá “mở”:** thiếu lớp kiểm tra và quyền sở hữu có thể khiến dữ liệu bị sửa không hợp lệ.
- **Tổ chức SoA phức tạp:** các cột phải cùng chỉ số và phải được thêm/xóa nhất quán; việc xử lý từng thực thể có thể bất tiện.
- **Kiến trúc ECS vượt nhu cầu:** chi phí thiết kế truy vấn và vòng đời component có thể cao hơn lợi ích cho dự án nhỏ.
- **Tối ưu sớm:** bố trí dữ liệu phức tạp chỉ dựa trên phỏng đoán dễ làm mã khó bảo trì mà không cải thiện hiệu năng.

Dữ liệu làm trung tâm là một **cách đặt câu hỏi và đưa ra quyết định**, không phải danh sách kỹ thuật bắt buộc dùng hết.

## 9. Tự kiểm tra hiểu bài

**Tình huống A — ứng dụng bán hàng:** Một hàm vừa sửa trực tiếp giỏ hàng, vừa tính giảm giá, ghi cơ sở dữ liệu và gửi email. Hãy đề xuất các bước tách: nhận dữ liệu, xác thực, tính toán, cập nhật trạng thái và thực hiện I/O. Chỉ ra bước nào có thể là hàm thuần và bước nào cần kiểm soát lỗi bên ngoài.

**Tình huống B — phân tích log:** Bạn có mười triệu bản ghi, mỗi bản ghi gồm 30 trường nhưng phép tính chỉ cần `timestamp` và `durationMs`. Việc chỉ đọc hai cột liên tục có thể có lợi thế gì? Những chi phí chuyển đổi hoặc bộ nhớ nào phải cân nhắc?

**Tình huống C — mô phỏng:** Một hệ thống cần cập nhật vị trí hàng trăm nghìn thực thể mỗi khung hình. Bạn sẽ đo những gì trước khi quyết định dùng SoA/ECS/SIMD? Hãy xét cả thời gian cập nhật, số lượng cấp phát, mẫu truy cập và độ chính xác kết quả.

**Gợi ý đối chiếu:**

- Với A, phép tính tổng/giảm giá nên nhận đơn hàng hợp lệ và trả báo giá; ghi dữ liệu, gọi dịch vụ ngoài và phát thông báo là các ranh giới tác động cần xử lý lỗi riêng.
- Với B, đọc ít trường và truy cập tuần tự có thể giảm lượng dữ liệu phải tải; cần tính chi phí tạo cột, chuyển đổi dữ liệu, bộ nhớ phụ và đặc điểm truy vấn thực tế.
- Với C, hãy đo trước và sau trên dữ liệu đại diện, kiểm tra kết quả số học, thời gian khung hình và chi phí tổ chức component; không kết luận một kiến trúc nhanh hơn chỉ từ tên kỹ thuật.

## 10. Ghi nhớ

- **Bắt đầu từ dữ liệu:** mô tả đúng cấu trúc, đơn vị, bất biến, vòng đời và cách sử dụng.
- **Làm rõ luồng xử lý:** kiểm tra đầu vào, biến đổi dữ liệu và tách các tác động ra bên ngoài.
- **Kiểm soát mutation:** ưu tiên thay đổi minh bạch; vẫn có thể cập nhật tại chỗ trong phạm vi sở hữu rõ ràng.
- **Thiết kế theo mẫu truy cập:** locality, SoA, batch, ECS và SIMD là lựa chọn có điều kiện, phải gắn với phép đo.
- **Cân bằng mục tiêu:** tính đúng, khả năng đọc hiểu và hiệu năng có thể được tối ưu ở những tầng khác nhau của cùng một hệ thống.

Tư duy cốt lõi là: **hiểu dữ liệu trước, thiết kế phép biến đổi tiếp theo, và chỉ tối ưu cách lưu trữ/truy cập khi có lý do kỹ thuật cụ thể**.
