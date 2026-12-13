# Mối liên hệ với lập trình hàm, hướng đối tượng và mô hình quan hệ

Trong **Data Oriented Programming (DOP)**, ta bắt đầu từ câu hỏi: *Dữ liệu có hình dạng gì, có những ràng buộc nào, đi qua những phép biến đổi nào và được sử dụng với tần suất ra sao?* Cách đặt vấn đề này có nhiều điểm gặp nhau với lập trình hàm (functional programming, FP), lập trình hướng đối tượng (object-oriented programming, OOP) và mô hình dữ liệu quan hệ (relational model). Tuy nhiên, mỗi hướng tiếp cận tập trung vào một khía cạnh khác nhau; chúng có thể kết hợp trong cùng một hệ thống.

> **Phân biệt thuật ngữ:** Trong tài liệu này, *data-oriented programming* nhấn mạnh dữ liệu được biểu diễn tường minh, hợp đồng dữ liệu rõ ràng và phép xử lý tách khỏi cấu trúc lưu dữ liệu. *Data-oriented design* thường nhấn mạnh thêm cách dữ liệu được bố trí, truy cập và xử lý trong bộ nhớ để tối ưu hiệu năng. Hai cách nhìn liên quan chặt chẽ nhưng không đồng nghĩa; DOP không bắt buộc mọi chương trình phải dùng ECS, SIMD hoặc tối ưu bộ nhớ ở mức thấp.

## 1. Một bài toán chung để so sánh

Giả sử một đơn hàng chứa các dòng hàng có mã sản phẩm (`sku`), số lượng (`quantity`) và đơn giá tính bằng đồng Việt Nam (`unitPriceDong`). Tổng tiền trước giảm giá được tính bằng:

\[
\text{totalDong} = \sum_{i=1}^{n} \text{quantity}_i \times \text{unitPriceDong}_i
\]

Ví dụ, đơn hàng `OD-42` có hai dòng:

```json
{
  "orderId": "OD-42",
  "lines": [
    { "sku": "BOOK-1", "quantity": 2, "unitPriceDong": 150000 },
    { "sku": "PEN-2", "quantity": 3, "unitPriceDong": 20000 }
  ]
}
```

Kết quả là `2 × 150.000 + 3 × 20.000 = 360.000 đồng`. Phép tính đơn giản này đủ để thấy cách tổ chức khác nhau giữa các trường phái. Trong hệ thống thực tế, cần kiểm tra `quantity` là số nguyên dương, `unitPriceDong` là số nguyên không âm, đơn vị tiền tệ nhất quán và tổng không vượt phạm vi số an toàn của kiểu đang dùng.

## 2. DOP gặp lập trình hàm: dữ liệu tường minh và phép biến đổi

Lập trình hàm thường ưu tiên **hàm thuần** (cùng đầu vào cho cùng kết quả, không gây tác dụng phụ quan sát được), **giá trị bất biến** và **phép hợp thành hàm**. DOP có cùng lợi ích khi mô hình hóa dữ liệu thành các giá trị dễ truyền, dễ kiểm tra và đặt logic vào hàm riêng.

Ví dụ TypeScript:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceDong: number;
}>;

type OrderData = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

function totalDong(order: OrderData): number {
  return order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceDong,
    0
  );
}

const order: OrderData = {
  orderId: "OD-42",
  lines: [
    { sku: "BOOK-1", quantity: 2, unitPriceDong: 150000 },
    { sku: "PEN-2", quantity: 3, unitPriceDong: 20000 }
  ]
};

console.log(totalDong(order)); // 360000
```

Trong đoạn mã này:

- **Tư duy DOP:** `OrderData` là dữ liệu có cấu trúc rõ ràng; `totalDong` là thao tác độc lập, không cần một đối tượng tự mang hành vi. Hợp đồng đầu vào/đầu ra có thể dùng chung giữa nhiều cách xử lý.
- **Tư duy FP:** `totalDong` là hàm thuần; `reduce` diễn đạt phép tổng hợp trên các giá trị; `readonly` thể hiện chủ đích tránh sửa dữ liệu ngay trong phép tính.
- **Ranh giới cần nhớ:** `Readonly` của TypeScript giúp kiểm tra lúc biên dịch, không tự xác thực JSON lúc chạy và không đóng băng đối tượng trong bộ nhớ. Dữ liệu nhận từ HTTP, hàng đợi hay cơ sở dữ liệu vẫn cần được kiểm tra tại ranh giới hệ thống.

**Khác biệt quan trọng:** FP đặt yêu cầu mạnh vào tính thuần và bất biến; DOP đặt câu hỏi rộng hơn về *hình dạng dữ liệu, luồng dữ liệu và cách xử lý hiệu quả*. Một chương trình DOP có thể dùng hàm thuần ở phần logic nghiệp vụ, nhưng chủ động ghi vào một bộ đệm được quản lý trong vòng lặp xử lý hàng triệu phần tử để giảm cấp phát. Đột biến có kiểm soát không tự động làm chương trình “không còn DOP”.

Kết hợp DOP với FP đặc biệt hữu ích cho các phép lọc, ánh xạ, tổng hợp, kiểm tra quy tắc nghiệp vụ và kiểm thử đơn vị: đưa một giá trị đầu vào cụ thể vào hàm rồi đối chiếu với giá trị đầu ra mong đợi.

## 3. DOP và hướng đối tượng: ranh giới giữa dữ liệu và hành vi

Trong OOP, trạng thái và hành vi thường được **đóng gói cùng một đối tượng**. Cùng bài toán trên có thể viết theo hướng sau:

```ts
class LineItem {
  constructor(
    readonly sku: string,
    readonly quantity: number,
    readonly unitPriceDong: number
  ) {}

  subtotalDong(): number {
    return this.quantity * this.unitPriceDong;
  }
}

class Order {
  constructor(private readonly items: readonly LineItem[]) {}

  totalDong(): number {
    return this.items.reduce(
      (sum, item) => sum + item.subtotalDong(),
      0
    );
  }
}

const oopOrder = new Order([
  new LineItem("BOOK-1", 2, 150000),
  new LineItem("PEN-2", 3, 20000)
]);

console.log(oopOrder.totalDong()); // 360000
```

Ở đây, lời gọi `oopOrder.totalDong()` hỏi đối tượng thực hiện hành vi của chính nó. Trong ví dụ DOP/FP, ta gọi `totalDong(order)` với một cấu trúc dữ liệu tường minh. Cả hai đều có thể chính xác, dễ kiểm thử và bảo đảm bất biến nếu được thiết kế cẩn thận.

### Khi nào cách tổ chức của OOP có lợi?

- Một đối tượng đại diện cho **thực thể có danh tính và vòng đời** rõ rệt, chẳng hạn đơn hàng đi qua các trạng thái “mới tạo → đã thanh toán → đã giao”.
- Các thao tác cần bảo vệ **bất biến miền nghiệp vụ**: không cho xác nhận giao hàng trước khi thanh toán, không cho thêm dòng hàng vào đơn đã khóa.
- Việc đóng gói giúp ẩn chi tiết triển khai, cung cấp giao diện thao tác ổn định cho các thành phần khác.

### Khi nào cách tổ chức của DOP có lợi?

- Dữ liệu cần dễ tuần tự hóa, lưu trữ, gửi qua API, ghi log hoặc chuyển giữa các tiến trình.
- Nhiều phép xử lý cùng quét một tập bản ghi lớn; tách chức năng khỏi từng đối tượng giúp tổ chức thành các bước xử lý theo lô.
- Hệ thống cần nhiều cách nhìn hoặc cách xử lý khác nhau trên cùng một dữ liệu, ví dụ kiểm tra hợp lệ, tính tổng, thống kê và xuất báo cáo.

**Không nên hiểu DOP là phủ nhận OOP.** Một lớp `OrderService` có thể điều phối giao dịch và vòng đời đơn hàng trong khi các hàm tính toán bên trong nhận cấu trúc dữ liệu đơn giản. Ngược lại, không phải mọi đối tượng OOP đều tốn bộ nhớ hoặc có hiệu năng kém; chi phí phụ thuộc cấu trúc thực tế và cách truy cập. Khác biệt thiết kế thường nằm ở **nơi đặt trách nhiệm**: trong phương thức đối tượng, trong hàm biến đổi dữ liệu, hoặc phối hợp cả hai.

## 4. DOP và mô hình quan hệ: cấu trúc, ràng buộc và phép truy vấn

Mô hình quan hệ tổ chức dữ liệu thành các **quan hệ** với thuộc tính và ràng buộc, đồng thời cung cấp các phép toán như chọn, chiếu, kết và tổng hợp. Ở mức khái niệm, mô hình quan hệ mô tả *dữ liệu là gì và kết quả truy vấn cần thỏa điều kiện gì*, không bắt lập trình viên mô tả từng bước duyệt từng hàng trong bộ nhớ.

Ta có thể lưu dòng hàng ở cơ sở dữ liệu quan hệ như sau (SQL minh họa, cú pháp chi tiết có thể thay đổi theo hệ quản trị):

```sql
CREATE TABLE order_lines (
    order_id       VARCHAR(32) NOT NULL,
    sku            VARCHAR(64) NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_dong BIGINT NOT NULL CHECK (unit_price_dong >= 0),
    PRIMARY KEY (order_id, sku)
);

SELECT order_id,
       SUM(quantity * unit_price_dong) AS total_dong
FROM order_lines
WHERE order_id = 'OD-42'
GROUP BY order_id;
```

Với hai dòng dữ liệu minh họa, truy vấn trả về tổng `360000`. Khóa chính `(order_id, sku)` giả định một mã sản phẩm chỉ xuất hiện một dòng trong mỗi đơn; nếu một sản phẩm có thể xuất hiện nhiều dòng với giá/khuyến mãi khác nhau, cần mô hình khóa khác, ví dụ `line_id`.

Có những điểm tương đồng đáng chú ý:

- **Hợp đồng dữ liệu:** kiểu cột, khóa và ràng buộc SQL tương ứng với yêu cầu định dạng, tính hợp lệ và tính nhất quán của dữ liệu trong DOP. Kiểu TypeScript chỉ xác nhận lúc biên dịch; `CHECK`, `NOT NULL` và khóa được cơ sở dữ liệu kiểm tra khi ghi.
- **Xử lý theo tập:** `SUM`, `GROUP BY`, `WHERE` hay `JOIN` biểu đạt xử lý cả tập bản ghi thay vì gửi một yêu cầu riêng cho từng dòng. Điều này đồng điệu với tư duy xử lý theo lô của DOP.
- **Tách dữ liệu và thao tác:** truy vấn SQL tác động lên quan hệ; dữ liệu không cần có một phương thức `totalDong()` gắn vào từng bản ghi.

Nhưng **mô hình quan hệ không đồng nghĩa với bố trí bộ nhớ kiểu DOP**. Quan hệ là mô hình logic; hệ quản trị tự quyết định kế hoạch thực thi, chỉ mục và cách lưu vật lý. Một bảng SQL không mặc nhiên là một mảng liên tiếp trong RAM. Tương tự, *column store* của hệ cơ sở dữ liệu và *Structure of Arrays* (SoA) trong ứng dụng đều có thể ưu tiên truy cập theo cột nhưng khác phạm vi, bộ máy thực thi và mục tiêu thiết kế.

SQL thực tế còn dùng **ngữ nghĩa đa tập (bag)** trong nhiều phép truy vấn: các dòng trùng có thể xuất hiện nếu không dùng `DISTINCT`. Đây là chi tiết cần phân biệt với mô hình quan hệ thuần túy dựa trên tập hợp khi phân tích kết quả tổng hợp và phép kết.

## 5. Từ biểu diễn dữ liệu đến bố trí bộ nhớ: AoS, SoA, ECS và SIMD

Ở các chương trước, dạng dữ liệu danh sách các đối tượng/dòng hàng phù hợp cho nghiệp vụ và trao đổi qua API. Khi tính tổng cho lượng bản ghi rất lớn, DOP kết hợp tư duy thiết kế lấy dữ liệu làm trung tâm để quan sát **cột nào thực sự được đọc** và **bộ xử lý truy cập chúng như thế nào**.

Giả sử chỉ cần `quantity` và `unitPriceDong`, không cần `sku` trong vòng lặp cộng dồn:

```text
Array of Structures (AoS) — thuận tiện khi thao tác từng dòng:
[
  { sku: "BOOK-1", quantity: 2, unitPriceDong: 150000 },
  { sku: "PEN-2",  quantity: 3, unitPriceDong: 20000  }
]

Structure of Arrays (SoA) — thuận tiện khi quét các thuộc tính cần dùng:
quantities:     [2, 3]
unitPricesDong: [150000, 20000]
```

Một biểu diễn SoA tối giản có thể dùng mảng số chuyên dụng:

```ts
type OrderColumns = Readonly<{
  quantities: Int32Array;
  unitPricesDong: Float64Array;
}>;

function totalColumnarDong(columns: OrderColumns): number {
  const { quantities, unitPricesDong } = columns;
  if (quantities.length !== unitPricesDong.length) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  let sum = 0;
  for (let i = 0; i < quantities.length; i++) {
    sum += quantities[i] * unitPricesDong[i];
  }
  return sum;
}

const columns: OrderColumns = {
  quantities: new Int32Array([2, 3]),
  unitPricesDong: new Float64Array([150000, 20000])
};

console.log(totalColumnarDong(columns)); // 360000
```

Hai mảng phải được căn chỉnh theo **cùng một chỉ số dòng**; nguồn dữ liệu cần kiểm tra số lượng dương, giá nguyên không âm và kết quả trong giới hạn biểu diễn an toàn. `Float64Array` không tự bảo đảm các phần tử là số nguyên. Ví dụ ưu tiên đơn giản hóa; nếu cần tiền tệ rất lớn hoặc yêu cầu kế toán chặt chẽ, nên chọn kiểu số và quy tắc làm tròn phù hợp ngay từ hợp đồng dữ liệu.

SoA có thể cải thiện **tính cục bộ bộ nhớ (memory locality)** và giảm việc đọc các trường không cần thiết. Quét tuần tự theo lô cũng có thể tạo điều kiện cho trình biên dịch sử dụng **SIMD** (một lệnh xử lý nhiều phần tử), tùy ngôn ngữ, trình biên dịch, CPU và phép toán. Không nên mặc định rằng đổi AoS sang SoA sẽ nhanh hơn: bước chuyển dữ liệu có chi phí, truy cập theo từng bản ghi có thể thuận tiện hơn với AoS, và hiệu quả cần đo bằng benchmark trên tải thực tế.

**Entity Component System (ECS)** trong trò chơi hoặc mô phỏng minh họa ý tưởng tương tự: thực thể được định danh bằng `entityId`, dữ liệu được chia thành các component như `Position` hay `Velocity`, còn *system* cập nhật một tập thực thể thỏa điều kiện. Việc tách dữ liệu component và hệ thống xử lý có nét giống DOP/FP; nếu component được lưu liền kề theo cách truy cập, ECS còn khai thác được tính cục bộ. Dù có thao tác nối dữ liệu theo `entityId`, ECS không phải mô hình quan hệ hay hệ quản trị SQL.

## 6. Kết hợp các góc nhìn trong một kiến trúc

Một ứng dụng đặt hàng có thể dùng đồng thời cả bốn ý tưởng:

```mermaid
flowchart LR
    DB[(Bảng quan hệ)] -->|Đọc các dòng hàng| V[Kiểm tra hợp đồng dữ liệu]
    V --> D[OrderData rõ cấu trúc]
    D --> F[Hàm nghiệp vụ thuần]
    D --> C[Chuyển sang cột SoA khi cần]
    C --> B[Xử lý theo lô]
    F --> R[Kết quả / API]
    B --> R
    DB -->|SUM / GROUP BY ngay tại CSDL| R
    O[Đối tượng điều phối vòng đời đơn hàng] --> V
    O --> R
```

Luồng trong sơ đồ là **những phương án có thể chọn**: nếu cơ sở dữ liệu đã tính tổng chính xác bằng `SUM`, không cần tải mọi dòng lên ứng dụng chỉ để cộng lại; nếu nghiệp vụ cần xử lý từng dòng, hàm thuần nhận `OrderData` phù hợp; nếu phép tính trên tập lớn trở thành điểm nóng hiệu năng, mới cân nhắc chuyển sang SoA/xử lý theo lô.

Có thể phân công trách nhiệm theo ranh giới:

1. **Cơ sở dữ liệu quan hệ:** quản lý dữ liệu bền vững, khóa, giao dịch và những phép truy vấn/tổng hợp thích hợp.
2. **Lớp kết nối và kiểm tra:** chuyển dữ liệu bên ngoài thành cấu trúc `OrderData` đã xác minh; tránh giả định JSON hợp lệ chỉ vì có khai báo kiểu.
3. **Hàm nghiệp vụ DOP/FP:** tính toán và biến đổi dữ liệu tường minh, dễ kiểm thử, ít phụ thuộc vào framework hoặc lưu trữ.
4. **Lớp đối tượng OOP (nếu cần):** điều phối trạng thái, quyền truy cập, giao dịch và các quy tắc vòng đời.
5. **Đường xử lý hiệu năng cao (nếu có bằng chứng):** tổ chức dữ liệu theo cách quét, xử lý theo lô, cân nhắc SIMD và đo trước/sau khi tối ưu.

## 7. Bảng so sánh để chọn cách thiết kế

| Góc nhìn | Lập trình hàm (FP) | Hướng đối tượng (OOP) | Mô hình quan hệ | Data Oriented Programming (DOP) |
|---|---|---|---|---|
| Câu hỏi trung tâm | Phép biến đổi và tác dụng phụ được kiểm soát ra sao? | Đối tượng nào sở hữu trạng thái và hành vi? | Dữ liệu, ràng buộc và truy vấn được mô tả thế nào? | Hình dạng, luồng và cách xử lý dữ liệu ra sao? |
| Đơn vị thường gặp | Hàm, giá trị bất biến | Đối tượng, phương thức | Quan hệ, thuộc tính, truy vấn | Bản ghi, cột, lô dữ liệu, hàm/system xử lý |
| Trạng thái | Ưu tiên bất biến, cô lập tác dụng phụ | Đóng gói và bảo vệ trạng thái | Kiểm soát qua ràng buộc, giao dịch | Làm rõ nơi dữ liệu được thay đổi; có thể đột biến cục bộ có kiểm soát |
| Điểm mạnh điển hình | Dễ kiểm thử và hợp thành các phép biến đổi | Diễn đạt vòng đời, danh tính và bất biến của đối tượng | Toàn vẹn dữ liệu, truy vấn theo tập, tính bền vững | Dễ quan sát luồng dữ liệu; thuận lợi cho xử lý lô và tối ưu truy cập |
| Điều cần cân nhắc | Sao chép dữ liệu có thể tốn chi phí khi thiếu cấu trúc phù hợp | Đồ thị đối tượng phức tạp có thể gây khó khăn khi quét tập lớn | Mỗi truy vấn có chi phí; phụ thuộc kế hoạch thực thi và I/O | Cần quản lý hợp đồng dữ liệu, thứ tự cột và ranh giới đột biến cẩn thận |

Bảng này mô tả **khuynh hướng**, không phải các quy tắc loại trừ. OOP vẫn có thể dùng hàm thuần; FP vẫn cần dữ liệu và I/O; truy vấn SQL cũng có thể dùng bên trong một ứng dụng OOP; DOP có thể dựa trên cả ba cách tổ chức đó.

## 8. Những nhầm lẫn thường gặp

- **“DOP = FP.”** Không hoàn toàn. Cùng ưu tiên dữ liệu rõ ràng và xử lý tách biệt, nhưng FP nhấn mạnh tính thuần/bất biến; DOP còn quan tâm cấu trúc và chi phí truy cập dữ liệu.
- **“DOP đối lập với OOP.”** Không bắt buộc. Lớp có thể giữ vòng đời/giao dịch, hàm DOP xử lý dữ liệu; sự lựa chọn phụ thuộc nhiệm vụ cụ thể.
- **“Một bảng SQL chính là một mảng SoA.”** Sai ở tầng trừu tượng. SQL mô tả quan hệ và truy vấn logic; SoA mô tả cách tổ chức các vùng nhớ trong một thuật toán.
- **“Dùng ECS hoặc SIMD thì chương trình tự động nhanh.”** Hiệu năng phụ thuộc dữ liệu, mức độ liên tục của truy cập, chi phí chuyển đổi, mức độ vector hóa thực sự và phép đo.
- **“Kiểu tĩnh đã là đủ để dữ liệu hợp lệ.”** Các hợp đồng kiểu không thay thế việc kiểm tra dữ liệu tại biên HTTP/JSON/CSDL và các quy tắc miền nghiệp vụ.

## 9. Câu hỏi tự kiểm tra

1. Vì sao `totalDong(order)` vừa minh họa tư duy DOP vừa có tính chất của FP? Trường hợp nào vẫn cần kiểm tra dữ liệu khi chạy?
2. Nếu đơn hàng có quy tắc chuyển trạng thái phức tạp nhưng việc báo cáo cần quét hàng triệu dòng, bạn sẽ đặt trách nhiệm nào trong đối tượng và trách nhiệm nào trong hàm xử lý lô?
3. Nếu dữ liệu đã nằm trong một cơ sở dữ liệu quan hệ, lúc nào nên dùng `SUM`/`GROUP BY` ngay trong SQL thay vì tải toàn bộ dữ liệu lên ứng dụng?
4. Điều kiện gì khiến việc chuyển từ AoS sang SoA có ích, và bạn cần đo những gì để chứng minh lợi ích ấy?

**Ghi nhớ:** FP giúp diễn đạt phép biến đổi rõ ràng; OOP giúp tổ chức hành vi và vòng đời; mô hình quan hệ giúp quản lý, truy vấn và bảo vệ dữ liệu bền vững; DOP kết nối các góc nhìn bằng cách coi cấu trúc, hợp đồng và đường đi của dữ liệu là quyết định thiết kế quan trọng. Hãy chọn cách biểu diễn phù hợp với tác vụ, chỉ tối ưu bố trí bộ nhớ khi tải thực tế cho thấy nhu cầu và đo lường được kết quả.
