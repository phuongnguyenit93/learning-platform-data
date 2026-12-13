# Xác định dữ liệu đầu vào, đầu ra và các phép xử lý chính

Trong **Data-Oriented Programming (DOP)**, một bài toán nên được mô tả trước hết bằng **dữ liệu đi vào**, **kết quả cần tạo ra** và **các phép biến đổi dữ liệu**. Cách nhìn này giúp người thiết kế xác định hợp đồng rõ ràng, giới hạn trạng thái có thể thay đổi và tách phần tính toán khỏi cách lưu trữ hay đối tượng đang nắm giữ dữ liệu. Khi bài toán có khối lượng xử lý lớn, cùng bản mô tả ấy còn là điểm xuất phát để chọn cách bố trí bộ nhớ, xử lý theo lô hoặc tối ưu truy cập dữ liệu.

Mục tiêu của bài học là trả lời được bốn câu hỏi:

1. **Hệ thống nhận dữ liệu nào?** Dữ liệu đến từ đâu, có cấu trúc và giới hạn gì?
2. **Hệ thống phải trả về điều gì?** Kết quả thành công và lỗi được biểu diễn như thế nào?
3. **Dữ liệu thay đổi qua những bước nào?** Bước nào kiểm tra, lọc, tính toán, kết hợp hay tổng hợp?
4. **Khối lượng và cách truy cập ra sao?** Phần nào cần tính dễ hiểu trước, phần nào có khả năng cần tổ chức bộ nhớ hiệu quả hơn?

## 1. Bắt đầu bằng luồng dữ liệu, không bắt đầu bằng lớp đối tượng

Ví dụ, yêu cầu “tính tiền đơn hàng” dễ dẫn đến việc tạo ngay các lớp `Order`, `Product`, `PriceCalculator` và phương thức cập nhật trạng thái bên trong chúng. Trước khi chọn cấu trúc mã, hãy viết lại thành một bài toán dữ liệu:

> Cho mã đơn hàng và danh sách dòng hàng gồm mã sản phẩm, số lượng, đơn giá, giảm giá; kiểm tra dữ liệu, tính số tiền của từng dòng, cộng tổng đơn hàng và tổng hợp theo mã sản phẩm. Trả về kết quả hoặc danh sách lỗi rõ ràng.

Đó là **đặc tả xử lý** có thể được triển khai bằng hàm thuần, cấu trúc bản ghi, mảng hoặc những giải pháp khác. Nó chưa buộc dữ liệu phải nằm trong một hệ thống lớp, cơ sở dữ liệu hay ECS (Entity Component System).

```mermaid
flowchart LR
    A[Đầu vào thô] --> B[Giải mã và kiểm tra]
    B -->|Hợp lệ| C[Chuẩn hóa]
    C --> D[Biến đổi từng bản ghi]
    D --> E[Tổng hợp]
    E --> F[Đầu ra có cấu trúc]
    B -->|Không hợp lệ| G[Danh sách lỗi]
```

Luồng này giúp phát hiện sớm những việc thường bị bỏ quên: dữ liệu thiếu trường, đơn vị không thống nhất, giá trị vượt giới hạn, cách xử lý bản ghi trùng lặp và khả năng kết quả phụ thuộc vào thứ tự đầu vào.

## 2. Xác định dữ liệu đầu vào

Một tên trường và kiểu dữ liệu chưa tạo thành hợp đồng đầy đủ. Với mỗi đầu vào, hãy ghi rõ:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Nguồn và ranh giới | Ai cung cấp, tin cậy đến đâu? | JSON nhận từ API cần kiểm tra lúc chạy; dữ liệu từ cơ sở dữ liệu cũng có thể thiếu hoặc cũ. |
| Cấu trúc | Bản ghi, danh sách, bảng hay luồng sự kiện? | Một đơn hàng chứa nhiều dòng hàng. |
| Ý nghĩa và đơn vị | Trường biểu thị điều gì? Đo bằng đơn vị nào? | `unitPriceVnd` là số nguyên đồng Việt Nam cho **một** sản phẩm. |
| Tính bắt buộc | Được thiếu, rỗng hoặc `null` không? | `sku` bắt buộc không rỗng; không tự hiểu giá thiếu là `0`. |
| Miền giá trị | Giá trị tối thiểu, tối đa và bất biến? | `quantity` là số nguyên dương; `discountVnd` không vượt thành tiền trước giảm. |
| Quan hệ | Có khóa, trùng lặp, thứ tự hay liên kết nào? | Nhiều dòng được phép cùng `sku`; khi tổng hợp phải cộng chúng. |
| Quy mô và thời điểm | Bao nhiêu bản ghi, một lần hay liên tục? | Một đơn vài dòng khác với một lô hàng triệu bản ghi. |
| Quyền sở hữu | Ai được phép sửa dữ liệu sau khi nhận? | Hàm xử lý chỉ đọc dữ liệu đầu vào, không sửa mảng do bên gọi nắm giữ. |

Với ví dụ tính tiền, dữ liệu logic có dạng:

```json
{
  "orderId": "DH-001",
  "lines": [
    { "sku": "A", "quantity": 2, "unitPriceVnd": 100000, "discountVnd": 20000 },
    { "sku": "B", "quantity": 1, "unitPriceVnd": 50000, "discountVnd": 0 }
  ]
}
```

**Những quy tắc phải chốt trước khi viết hàm:**

- `orderId` và `sku` là chuỗi không rỗng; `lines` là danh sách có ít nhất một phần tử.
- `quantity` là số nguyên lớn hơn `0`; `unitPriceVnd` và `discountVnd` là số nguyên không âm.
- `discountVnd` là **giảm giá của cả dòng**, không phải giảm giá mỗi sản phẩm; tổng trước giảm của dòng là `quantity × unitPriceVnd`.
- Tiền được biểu diễn bằng số nguyên VND; không dùng số thực dấu phẩy động để cộng trực tiếp các giá trị tiền có phần thập phân. Khi tích hoặc tổng vượt miền số nguyên an toàn của cách triển khai, hệ thống phải báo lỗi hoặc chuyển sang kiểu số phù hợp.
- Cho phép nhiều dòng cùng mã sản phẩm và giữ nguyên chúng trong kết quả theo dòng; kết quả tổng hợp theo `sku` sẽ gộp các dòng ấy.

Nếu yêu cầu nghiệp vụ chưa nói về thuế, phí vận chuyển hay tỷ giá, **không tự thêm chúng vào công thức**. Hãy ghi các giả định đã được chốt; nếu chúng thay đổi, hợp đồng và ca kiểm thử cũng phải thay đổi.

### Đầu vào logic và biểu diễn vật lý là hai quyết định khác nhau

Đầu vào logic trả lời *“cần những thông tin nào?”*. Biểu diễn vật lý trả lời *“thông tin nằm ở đâu và được đọc như thế nào?”*.

- Một API có thể gửi JSON chứa mảng bản ghi; đó là hình thức trao đổi dễ đọc.
- Một chương trình phân tích có thể đưa các cột số lượng, đơn giá, giảm giá vào các mảng riêng để xử lý liên tiếp.
- Một hệ thống ECS có thể lưu thành phần vị trí và vận tốc trong các vùng dữ liệu riêng, để chỉ xử lý các thực thể có đủ thành phần cần thiết.

Ba cách trên không làm thay đổi định nghĩa “số lượng”, “đơn giá” hay phép tính nghiệp vụ. Vì vậy nên xác định **ngữ nghĩa dữ liệu trước**, rồi mới tối ưu cách lưu và truy cập.

## 3. Xác định dữ liệu đầu ra và hợp đồng lỗi

Đầu ra cần được thiết kế cụ thể như đầu vào. Đừng chỉ ghi “trả tổng tiền”; hãy chỉ rõ hình dạng kết quả, ý nghĩa, thứ tự và các trường hợp không thể tính.

| Đầu ra | Ý nghĩa | Quy ước |
| --- | --- | --- |
| `orderId` | Định danh đơn hàng được xử lý | Giữ giá trị từ đầu vào hợp lệ. |
| `lines` | Thành tiền sau giảm của **từng dòng** | Giữ đúng thứ tự dòng đầu vào. |
| `totalVnd` | Tổng thành tiền sau giảm của các dòng | Số nguyên VND, không gồm thuế/phí ngoài phạm vi bài toán. |
| `bySku` | Tổng số lượng và số tiền theo mã sản phẩm | Mỗi `sku` xuất hiện một lần; sắp theo `sku` để kết quả có thứ tự xác định. |
| `errors` | Vị trí và lý do dữ liệu không hợp lệ | Trả khi xử lý thất bại, không xuất kết quả tính một phần. |

Kết quả thành công của ví dụ trên:

```json
{
  "ok": true,
  "data": {
    "orderId": "DH-001",
    "lines": [
      { "sku": "A", "quantity": 2, "amountVnd": 180000 },
      { "sku": "B", "quantity": 1, "amountVnd": 50000 }
    ],
    "totalVnd": 230000,
    "bySku": [
      { "sku": "A", "quantity": 2, "amountVnd": 180000 },
      { "sku": "B", "quantity": 1, "amountVnd": 50000 }
    ]
  }
}
```

Ví dụ lỗi:

```json
{
  "ok": false,
  "errors": ["lines[0].quantity phải là số nguyên dương"]
}
```

Một giao diện kết quả phân biệt rõ `ok: true` và `ok: false` giúp bên gọi không nhầm lẫn dữ liệu lỗi với dữ liệu hợp lệ. Không nên vừa trả `totalVnd` tạm tính vừa giấu các dòng không hợp lệ nếu yêu cầu nghiệp vụ là tính toàn bộ đơn hàng hoặc báo lỗi.

## 4. Liệt kê các phép xử lý chính theo thứ tự phụ thuộc

Sau khi chốt đầu vào và đầu ra, chia bài toán thành các phép xử lý nhỏ. Với đơn hàng:

| Giai đoạn | Phép xử lý | Dữ liệu nhận → dữ liệu tạo | Nguyên tắc |
| --- | --- | --- | --- |
| 1. Tiếp nhận | Giải mã, kiểm tra cấu trúc | JSON thô → bản ghi có kiểu | Không tin kiểu TypeScript khi dữ liệu thực sự đến từ mạng. |
| 2. Xác thực | Kiểm tra trường và quan hệ | Bản ghi → dữ liệu hợp lệ **hoặc** lỗi | Giá trị giảm không thể vượt thành tiền trước giảm. |
| 3. Chuẩn hóa | Đổi đơn vị, mã, định dạng nếu có quy định | Dữ liệu hợp lệ → dữ liệu thống nhất | Không tự cắt, làm tròn hoặc đổi `sku` khi chưa có quy tắc. |
| 4. Biến đổi | `map` / tính trên từng dòng | Dòng hàng → dòng có `amountVnd` | `amountVnd = quantity × unitPriceVnd − discountVnd`. |
| 5. Tổng hợp | `reduce`, `group by` | Các dòng đã tính → tổng đơn và tổng theo `sku` | Kiểm tra tràn số và quy tắc gộp trùng. |
| 6. Tạo kết quả | Sắp xếp, định dạng cấu trúc | Dữ liệu tổng hợp → kết quả công khai | Thứ tự và tên trường ổn định theo hợp đồng. |

Các tên phép xử lý thường gặp khi phân tích một bài toán dữ liệu:

- **`filter` (lọc):** chọn các bản ghi thỏa điều kiện, chẳng hạn sự kiện thuộc khoảng thời gian cần phân tích.
- **`map` (ánh xạ/biến đổi):** tính dữ liệu mới cho từng bản ghi, ví dụ tính thành tiền của mỗi dòng.
- **`reduce` (rút gọn):** cộng tổng, đếm số lượng hoặc lấy cực trị.
- **`group by` (phân nhóm):** gom bản ghi có cùng khóa, ví dụ cộng doanh thu theo `sku`.
- **`join` (kết hợp):** ghép dữ liệu từ hai tập theo khóa; phải xác định cách xử lý khóa thiếu hoặc trùng.
- **`sort`, `deduplicate`, xử lý theo cửa sổ:** sắp thứ tự, khử trùng hoặc tính thống kê trên những khoảng dữ liệu; các bước này chỉ xuất hiện khi yêu cầu thật sự cần.

Không phải chương trình nào cũng cần đủ các bước. Ví dụ đang dùng đã có dữ liệu đúng đơn vị VND nên giai đoạn chuẩn hóa không phải biến đổi thêm gì. Trong một hệ thống khác, tiếp nhận còn có thể phải kiểm tra tính mới của sự kiện, quyền truy cập, dữ liệu đến muộn hoặc khóa tham chiếu.

## 5. Triển khai minh họa bằng TypeScript

Để mô tả hợp đồng ngay trong mã, ta dùng các bản ghi dữ liệu tường minh và một hàm xử lý không phụ thuộc cơ sở dữ liệu hoặc trạng thái toàn cục. Ở ranh giới HTTP/JSON, ứng dụng **phải giải mã và kiểm tra cấu trúc dữ liệu `unknown`** trước khi truyền vào hàm dưới đây; chú thích kiểu của TypeScript không tự kiểm tra dữ liệu ngoài tại thời điểm chạy.

```ts
type LineInput = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
}>;

type OrderInput = Readonly<{
  orderId: string;
  lines: readonly LineInput[];
}>;

type PricedLine = Readonly<{
  sku: string;
  quantity: number;
  amountVnd: number;
}>;

type OrderOutput = {
  orderId: string;
  lines: PricedLine[];
  totalVnd: number;
  bySku: PricedLine[];
};

type Result =
  | { ok: true; data: OrderOutput }
  | { ok: false; errors: string[] };

function processOrder(input: OrderInput): Result {
  const errors: string[] = [];
  if (!input.orderId.trim()) errors.push("orderId không được rỗng");
  if (input.lines.length === 0) errors.push("lines phải có ít nhất một dòng");

  // Mỗi dòng hợp lệ được biến đổi thành bản ghi tính tiền mới.
  const pricedLines: PricedLine[] = [];
  input.lines.forEach((line, index) => {
    const path = `lines[${index}]`;
    if (!line.sku.trim()) {
      errors.push(`${path}.sku không được rỗng`);
      return;
    }

    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      errors.push(`${path}.quantity phải là số nguyên dương`);
      return;
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      errors.push(`${path}.unitPriceVnd phải là số nguyên không âm`);
      return;
    }
    if (!Number.isSafeInteger(line.discountVnd) || line.discountVnd < 0) {
      errors.push(`${path}.discountVnd phải là số nguyên không âm`);
      return;
    }

    const subtotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(subtotal) || line.discountVnd > subtotal) {
      errors.push(`${path}: thành tiền vượt giới hạn hoặc giảm giá quá lớn`);
      return;
    }
    pricedLines.push({
      sku: line.sku,
      quantity: line.quantity,
      amountVnd: subtotal - line.discountVnd,
    });
  });
  if (errors.length > 0) return { ok: false, errors };

  // Tổng hợp từ các dòng đã tính; chỉ thay đổi biến cục bộ.
  const totalsBySku = new Map<string, { quantity: number; amountVnd: number }>();
  let totalVnd = 0;
  for (const line of pricedLines) {
    const previous = totalsBySku.get(line.sku) ?? { quantity: 0, amountVnd: 0 };
    const nextTotal = totalVnd + line.amountVnd;
    const nextQuantity = previous.quantity + line.quantity;
    const nextAmount = previous.amountVnd + line.amountVnd;
    if (![nextTotal, nextQuantity, nextAmount].every(Number.isSafeInteger)) {
      return { ok: false, errors: ["Tổng vượt giới hạn số nguyên an toàn"] };
    }
    totalVnd = nextTotal;
    totalsBySku.set(line.sku, { quantity: nextQuantity, amountVnd: nextAmount });
  }

  const bySku = [...totalsBySku].map(([sku, value]) => ({ sku, ...value }));
  bySku.sort((a, b) => a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0);

  return {
    ok: true,
    data: { orderId: input.orderId, lines: pricedLines, totalVnd, bySku },
  };
}
```

Với hai dòng hàng trong ví dụ, phép tính là:

\[
\begin{aligned}
\text{Dòng A} &= 2 \times 100000 - 20000 = 180000,\\
\text{Dòng B} &= 1 \times 50000 - 0 = 50000,\\
\text{Tổng đơn} &= 180000 + 50000 = 230000\ \text{VND}.
\end{aligned}
\]

Nhận xét quan trọng về đoạn mã:

1. **Hợp đồng nằm trong các kiểu và quy tắc kiểm tra.** Hàm biết chính xác cần những trường nào và tạo ra kết quả gì.
2. **Phép tính không gây tác dụng phụ ra bên ngoài.** Với đầu vào hợp lệ như nhau, hàm cho kết quả như nhau; mảng và `Map` biến đổi chỉ tồn tại trong lời gọi hàm. DOP không cấm mọi biến cục bộ có thể thay đổi.
3. **Phép biến đổi và phép tổng hợp có ranh giới rõ.** Ta tính thành tiền từng dòng trước, rồi mới gộp theo `sku`.
4. **Lỗi là dữ liệu có cấu trúc.** Nếu phát hiện đầu vào không hợp lệ hoặc số tiền vượt giới hạn biểu diễn, hàm trả nhánh lỗi thay vì âm thầm chấp nhận kết quả sai.
5. **Độ phức tạp có thể phân tích.** Với `n` dòng và `k` mã sản phẩm khác nhau, duyệt và gộp tốn trung bình `O(n)` thời gian, sắp `bySku` tốn `O(k log k)`, bộ nhớ phụ dùng `O(n + k)` cho các kết quả trung gian; hiệu năng thực tế còn phụ thuộc chi phí cấp phát và tra cứu `Map`.

## 6. Từ các phép xử lý tới tổ chức dữ liệu hiệu quả

Mô tả luồng dữ liệu giúp ta xác định **truy cập nào lặp lại nhiều nhất**. Đây là bước kết nối giữa lập trình lấy dữ liệu làm trung tâm ở mức hợp đồng và thiết kế theo dữ liệu ở mức hiệu năng.

Giả sử một hệ thống mô phỏng cập nhật vị trí cho hàng triệu thực thể theo công thức `xNew[i] = x[i] + vx[i] × dt`. Các cách tổ chức dữ liệu có đặc điểm khác nhau:

| Biểu diễn | Minh họa | Phù hợp khi | Điều cần cân nhắc |
| --- | --- | --- | --- |
| **Array of Structures (AoS)** | `[{ x, y, vx, vy }, ...]` | Đọc nhiều thuộc tính của từng thực thể cùng lúc; dữ liệu ít hoặc cần biểu diễn thuận tiện | Khi chỉ cần `x` và `vx`, CPU có thể phải tải cả các trường không dùng. |
| **Structure of Arrays (SoA)** | `{ x: Float32Array, vx: Float32Array, ... }` | Quét một vài thuộc tính trên nhiều thực thể, xử lý theo lô | Phải giữ chỉ số các mảng nhất quán; thêm/xóa phần tử và chuyển đổi dữ liệu cần thiết kế cẩn thận. |
| **ECS / nhóm thành phần** | Hệ thống chỉ duyệt tập thực thể có `Position` và `Velocity` | Trò chơi, mô phỏng, tác vụ xử lý trên những tổ hợp thành phần nhất định | Cách tổ chức theo archetype/chunk ảnh hưởng đến chi phí truy vấn và thay đổi thành phần. |

Ví dụ ở mức dữ liệu SoA:

```ts
function advanceX(
  x: Float32Array,
  vx: Float32Array,
  dt: number,
): Float32Array {
  if (x.length !== vx.length) throw new Error("Các mảng không cùng độ dài");
  const nextX = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) {
    nextX[i] = x[i] + vx[i] * dt;
  }
  return nextX;
}
```

Ở đây, **đầu vào** là hai mảng cùng độ dài và bước thời gian `dt`; **đầu ra** là mảng vị trí mới; **phép xử lý chính** là một công thức áp dụng độc lập cho mỗi phần tử. Việc đọc các mảng số liên tục thường có lợi cho tính cục bộ bộ nhớ (cache locality) và có thể tạo điều kiện cho tối ưu vector/SIMD trên nền tảng phù hợp. Tuy nhiên, **không thể suy ra rằng vòng lặp TypeScript ở trên chắc chắn được SIMD hóa**; điều đó phụ thuộc runtime, môi trường thực thi và công cụ đo. Ngoài ra, `Float32Array` có giới hạn độ chính xác, chỉ nên dùng khi sai số của bài toán cho phép; không dùng nó thay thế số nguyên tiền trong ví dụ đơn hàng.

Các nguyên tắc khi cân nhắc hiệu năng:

- Ghi rõ **khối lượng**, dạng truy cập (theo hàng hay theo cột), tần suất biến đổi và yêu cầu độ trễ trước khi đổi cách biểu diễn.
- Nếu cùng phép tính áp dụng cho nhiều phần tử độc lập, cân nhắc **batch processing**; nếu còn phụ thuộc giữa các phần tử, phải mô tả phụ thuộc trước khi song song hóa.
- Chỉ chọn SoA, ECS, SIMD hoặc các bộ đệm chuyên dụng khi dữ liệu truy cập và phép đo hiệu năng chứng minh lợi ích đủ bù cho chi phí chuyển đổi, cấp phát, bảo trì và thay đổi cấu trúc.
- Bảo toàn bất biến của bài toán khi tối ưu: đầu vào, đầu ra và ý nghĩa kết quả phải nhất quán với hợp đồng đã chốt. Với số thực, thứ tự cộng có thể làm thay đổi sai số làm tròn; kiểm thử cần có dung sai phù hợp.

Như vậy, **xác định đầu vào, đầu ra và phép xử lý** là việc phải làm ngay cả khi chưa có nhu cầu tối ưu bộ nhớ. Bản phân tích ấy giúp hiểu công việc cần thực hiện và cho biết chỗ nào đáng đo đạc sau này.

## 7. Kiểm tra phân tích bằng các ca biên

Trước khi xem phân tích là hoàn chỉnh, thử xây dựng bảng trường hợp sau:

| Tình huống | Kết quả mong đợi | Điều được xác minh |
| --- | --- | --- |
| Hai dòng A và B như ví dụ | Tổng `230000` VND; hai dòng kết quả | Công thức và đơn vị đúng. |
| Cùng `sku` xuất hiện ở hai dòng | `lines` có hai mục, `bySku` gộp số lượng và tiền | Quy tắc trùng khóa rõ ràng. |
| `lines` rỗng | Trả lỗi | Ràng buộc số lượng phần tử. |
| `quantity = 0` hoặc `-1` | Trả lỗi | Miền giá trị đầu vào. |
| `discountVnd` lớn hơn `quantity × unitPriceVnd` | Trả lỗi | Bất biến quan hệ giữa các trường. |
| Giá trị tiền không nguyên, `NaN`, hoặc vượt số nguyên an toàn | Trả lỗi tại tầng thích hợp | Không tạo kết quả số không đáng tin cậy. |
| Đổi thứ tự các dòng đầu vào | `lines` đổi thứ tự tương ứng; `totalVnd` và `bySku` có cùng giá trị | Phân biệt đầu ra phụ thuộc và không phụ thuộc thứ tự. |
| JSON sai kiểu hoặc thiếu trường | Lớp giải mã/kiểm tra cấu trúc chặn trước hàm tính | Không xem kiểu TypeScript là kiểm tra dữ liệu runtime. |

Nếu phép tính có ngày giờ, múi giờ, quy đổi đơn vị, dữ liệu đến trễ hay phân trang, cần bổ sung các ca biên đặc thù đó. Với các luồng sự kiện, còn phải xác định chính sách xử lý sự kiện lặp, sự kiện sai thứ tự và thời điểm chốt kết quả. Các yêu cầu này thuộc **hợp đồng dữ liệu**, không phải chi tiết nhỏ để đoán trong lúc viết mã.

## 8. Mẫu phân tích có thể dùng cho bài toán khác

Trước khi triển khai, ghi ngắn gọn những mục sau:

```text
Tên bài toán / mục tiêu:
Nguồn dữ liệu và mức độ tin cậy:
Đầu vào: tên trường, kiểu, đơn vị, bắt buộc/tùy chọn, ràng buộc:
Bất biến và quan hệ giữa các trường:
Đầu ra thành công: cấu trúc, ý nghĩa, thứ tự, độ chính xác:
Đầu ra thất bại: mã lỗi, vị trí lỗi, có cho phép kết quả một phần?:
Chuỗi phép xử lý: kiểm tra -> chuẩn hóa -> lọc/biến đổi -> gộp -> tạo kết quả:
Tác dụng phụ được phép: đọc/ghi đâu, ở bước nào?:
Quy mô: số bản ghi, tần suất, cách truy cập, thời hạn xử lý:
Ca kiểm thử: bình thường, rỗng, trùng, sai kiểu, vượt giới hạn, sai thứ tự:
```

**Bài tập áp dụng.** Mở rộng bài toán đơn hàng bằng trường `shippingFeeVnd`. Hãy quyết định phí vận chuyển thuộc đầu vào của cả đơn hay từng dòng, cách kiểm tra miền giá trị, cách tính `totalVnd` mới và có nên phân bổ phí vào `bySku` hay không. Viết hợp đồng mới và ba ca kiểm thử **trước khi sửa hàm**. Nếu không có yêu cầu phân bổ, hãy giữ phí vận chuyển tách khỏi tổng theo sản phẩm để tránh ngầm thay đổi ý nghĩa của `bySku`.

Một phân tích tốt không bắt đầu từ câu hỏi “cần bao nhiêu lớp?”, mà từ sự thống nhất về **dữ liệu nào có mặt, dữ liệu nào cần được tạo ra và các phép biến đổi phải giữ đúng những quy tắc nào**. Khi ba yếu tố này rõ ràng, cả thiết kế hàm dễ kiểm thử lẫn các tối ưu theo lô, theo cột hay ECS đều có chung một cơ sở để đánh giá tính đúng đắn.
