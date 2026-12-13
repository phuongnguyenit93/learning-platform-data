# Các thuật ngữ nền tảng: mô hình, lược đồ, phép biến đổi và bố trí dữ liệu

> **Thuộc chương:** Tổng quan  
> **Phạm vi:** Data Oriented Programming (DOP) — lập trình lấy dữ liệu làm trung tâm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mô hình dữ liệu** (*data model*), **lược đồ** (*schema*), **phép biến đổi dữ liệu** (*data transformation*) và **bố trí dữ liệu** (*data layout*).
2. Giải thích vì sao định nghĩa rõ hình dạng và ý nghĩa của dữ liệu giúp giảm phụ thuộc vào trạng thái biến đổi, tách xử lý khỏi dữ liệu và làm rõ hợp đồng giữa các thành phần.
3. Thiết kế một luồng nhận dữ liệu → kiểm tra hợp lệ → chuẩn hóa → biến đổi → xuất kết quả có thể kiểm thử.
4. Nhận ra khi nào cách bố trí dữ liệu theo bản ghi, theo cột hoặc theo thành phần ảnh hưởng đến tính cục bộ bộ nhớ (*memory locality*), xử lý theo lô (*batch processing*) và SIMD.
5. Chọn thiết kế phù hợp theo khả năng hiểu, tính đúng đắn, độ ổn định của hợp đồng và số đo hiệu năng thực tế.

## 2. Bức tranh chung: bốn thuật ngữ trả lời bốn câu hỏi

Trong Data Oriented Programming, ta mô tả dữ liệu một cách tường minh, xây dựng phép xử lý trên dữ liệu và giới hạn những nơi được phép thay đổi trạng thái. Khi hiệu năng là yêu cầu quan trọng, ta còn xét cách dữ liệu nằm trong bộ nhớ để CPU truy cập hiệu quả.

| Thuật ngữ | Câu hỏi chính | Ví dụ với đơn hàng |
| --- | --- | --- |
| **Mô hình** (*model*) | Hệ thống cần biểu diễn **những thực thể, khái niệm và quan hệ nào**? | Đơn hàng gồm mã đơn và các dòng hàng; mỗi dòng có mã sản phẩm, số lượng, đơn giá. |
| **Lược đồ** (*schema*) | Dữ liệu được chấp nhận phải có **hình dạng, kiểu và ràng buộc nào**? | `quantity` là số nguyên từ 1 trở lên; `orderId` là chuỗi không rỗng. |
| **Phép biến đổi** (*transformation*) | Từ đầu vào hợp lệ, ta **tính ra dữ liệu mới như thế nào**? | Tính tổng số lượng và thành tiền của đơn hàng. |
| **Bố trí dữ liệu** (*layout*) | Dữ liệu được **tổ chức và truy cập ở đâu, theo thứ tự nào** trong bộ nhớ/lưu trữ? | Các dòng hàng là các bản ghi, hay số lượng và đơn giá nằm trong hai mảng liên tục riêng biệt. |

Bốn khái niệm liên quan nhưng không thay thế nhau:

- **Mô hình** thể hiện cách hiểu nghiệp vụ. Nó trả lời “có những gì” và “điều gì có ý nghĩa”.
- **Lược đồ** cụ thể hóa một hợp đồng của mô hình cho một điểm giao tiếp hoặc một phiên bản dữ liệu; nó trả lời “dạng nào được chấp nhận”.
- **Phép biến đổi** thể hiện hành vi tính toán trên dữ liệu; nó trả lời “đầu ra được suy ra ra sao”.
- **Bố trí** thể hiện tổ chức vật lý hoặc cấu trúc truy cập; nó trả lời “máy sẽ đọc, ghi và di chuyển dữ liệu như thế nào”.

Một mô hình nghiệp vụ có thể có nhiều lược đồ tùy ngữ cảnh (API, sự kiện, cơ sở dữ liệu); một lược đồ có thể được lưu bằng nhiều bố trí khác nhau; một phép biến đổi có thể giữ nguyên ý nghĩa trong khi cách triển khai vật lý thay đổi.

### 2.1. Hai trọng tâm dễ bị nhầm

Cụm “lấy dữ liệu làm trung tâm” thường xuất hiện trong hai mạch thảo luận có liên hệ:

- **Data Oriented Programming (DOP)** nhấn mạnh dữ liệu tường minh, hợp đồng rõ, cấu trúc dữ liệu dễ quan sát, phép biến đổi độc lập và quản lý trạng thái có kiểm soát.
- **Data-Oriented Design (DOD)** trong tối ưu hệ thống nhấn mạnh hình dạng dữ liệu theo mẫu truy cập, tính cục bộ bộ nhớ, giới hạn băng thông, xử lý theo lô và khả năng vector hóa.

Hai cách tiếp cận có thể bổ trợ nhau. Tuy nhiên, **không phải mọi chương trình theo DOP đều cần ECS, SIMD hay lưu trữ theo cột**; cũng không phải mọi tối ưu bộ nhớ đều làm mô hình nghiệp vụ dễ hiểu hơn. Bài này cung cấp bộ từ vựng để đánh giá cả tính rõ ràng lẫn hiệu năng.

## 3. Mô hình dữ liệu: diễn đạt ý nghĩa trước khi chọn cấu trúc

**Mô hình dữ liệu** là tập các khái niệm, thuộc tính, quan hệ và quy tắc mà chương trình dùng để diễn đạt một phần thế giới thực hoặc miền bài toán. Mô hình có thể được trình bày bằng sơ đồ, tài liệu, kiểu dữ liệu hoặc cấu trúc bản ghi.

Giả sử hệ thống bán hàng cần tính tổng tiền trước giảm giá của đơn hàng. Ta đưa ra mô hình tối thiểu:

- Một **đơn hàng** có `orderId` và ít nhất một **dòng hàng**.
- Mỗi dòng hàng có `sku` (mã sản phẩm), `quantity` (số lượng) và `unitPriceVnd` (đơn giá tính bằng đồng Việt Nam).
- `quantity` là số nguyên dương; `unitPriceVnd` là số nguyên không âm.
- Tổng tiền trước giảm giá bằng tổng `quantity × unitPriceVnd` của mọi dòng hàng.

Dữ liệu ví dụ:

```json
{
  "orderId": "DH-102",
  "lines": [
    { "sku": "BUT-01", "quantity": 2, "unitPriceVnd": 15000 },
    { "sku": "SO-02", "quantity": 1, "unitPriceVnd": 20000 }
  ]
}
```

Từ mô hình này, tổng số sản phẩm là `2 + 1 = 3`, còn tổng tiền là `2 × 15.000 + 1 × 20.000 = 50.000 VND`. Hai đại lượng có ý nghĩa khác nhau: **số dòng hàng** bằng 2, **tổng số lượng sản phẩm** bằng 3.

### 3.1. Ba tầng cần phân biệt

| Tầng | Nội dung | Ví dụ |
| --- | --- | --- |
| **Mô hình khái niệm** | Ngôn ngữ nghiệp vụ, không phụ thuộc công nghệ | “Đơn hàng có các dòng hàng; mỗi dòng có số lượng và đơn giá.” |
| **Mô hình logic** | Các trường, kiểu và mối liên hệ dùng trong phần mềm | `Order { orderId, lines: OrderLine[] }` |
| **Biểu diễn vật lý** | Cách lưu và truy cập trong hệ thống cụ thể | JSON qua HTTP; bảng quan hệ; mảng cấu trúc; các cột liên tục. |

Không nên đưa chi tiết như “bộ nhớ cache 64 byte” vào định nghĩa nghiệp vụ của đơn hàng. Ngược lại, không nên mặc định rằng sơ đồ nghiệp vụ quyết định trực tiếp cấu trúc tối ưu cho vòng lặp tính toán.

### 3.2. Bất biến (*invariant*) là một phần của mô hình

**Bất biến** là điều kiện phải luôn đúng tại một giai đoạn đã xác định của luồng dữ liệu. Ví dụ:

- Sau bước kiểm tra, `quantity` phải là số nguyên lớn hơn hoặc bằng 1.
- Sau bước chuẩn hóa, mọi đơn giá đều dùng cùng đơn vị VND, không lẫn USD hay số dạng “15k”.
- Tổng tiền không được vượt miền giá trị số nguyên mà cách biểu diễn đã chọn có thể lưu chính xác.

Cần nói rõ **bất biến có hiệu lực từ đâu**. Dữ liệu vừa nhận từ mạng chưa chắc hợp lệ; dữ liệu đã qua bước kiểm tra mới có thể được các phép biến đổi phía sau tin cậy. Cách phân ranh này tránh việc mọi hàm đều phải xử lý lại toàn bộ tình huống dữ liệu sai.

## 4. Lược đồ: biến kỳ vọng thành hợp đồng có thể kiểm tra

**Lược đồ dữ liệu** (*data schema*) mô tả cấu trúc và các ràng buộc có thể xác minh của một tập dữ liệu: tên trường, kiểu, trường bắt buộc, số phần tử, miền giá trị, quan hệ giữa trường và đôi khi quy tắc phiên bản.

Ví dụ lược đồ JSON Schema sau áp dụng cho đơn hàng mẫu (lược đồ dựa trên bản nháp 2020-12):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "lines"],
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity", "unitPriceVnd"],
        "properties": {
          "sku": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 },
          "unitPriceVnd": { "type": "integer", "minimum": 0 }
        }
      }
    }
  }
}
```

Lược đồ trên nói được rằng `quantity` không thể là số âm hoặc 1,5 và rằng mỗi dòng phải có đủ ba trường. Nhưng **không tự giải thích toàn bộ ý nghĩa nghiệp vụ**: nó không cho biết giá đã bao gồm thuế hay chưa, đơn giá chốt ở thời điểm nào, quyền truy cập dữ liệu thuộc về ai, hoặc quy tắc làm tròn khi có giảm giá. Các nội dung này cần tài liệu hợp đồng và quy tắc nghiệp vụ bổ sung.

### 4.1. Kiểu tĩnh không đồng nghĩa kiểm tra dữ liệu lúc chạy

Trong TypeScript, ta có thể mô tả cùng hình dạng:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;
```

Tuy nhiên:

- `number` của TypeScript bao gồm cả số thực, `NaN` và `Infinity`; kiểu này **không bảo đảm** giá trị là số nguyên không âm.
- `Readonly` và `ReadonlyArray` ngăn nhiều thao tác gán sai lúc kiểm tra kiểu, nhưng **không tự đóng băng dữ liệu ở runtime**.
- Một giá trị nhận từ `JSON.parse`, API hoặc cơ sở dữ liệu vẫn cần kiểm tra ở ranh giới tin cậy; chỉ ép kiểu bằng `as Order` không làm nó hợp lệ.

Vì thế, quy trình an toàn là **nhận `unknown` → kiểm tra/giải mã theo lược đồ → trả về giá trị có bất biến rõ → mới gọi hàm xử lý**. Thư viện kiểm tra lược đồ hoặc hàm kiểm tra viết tay đều có thể phục vụ mục đích này; lựa chọn tùy môi trường và yêu cầu.

### 4.2. Lược đồ còn là hợp đồng tiến hóa

Khi thay đổi lược đồ, hãy phân biệt:

- **Bổ sung trường tùy chọn:** đôi khi tương thích ngược, nếu bên đọc bỏ qua trường không biết. Với `additionalProperties: false`, các bên dùng lược đồ cũ sẽ từ chối trường mới; cần kế hoạch tương thích.
- **Đổi tên trường hoặc đổi đơn vị:** thường cần ánh xạ hoặc di trú dữ liệu.
- **Làm chặt ràng buộc:** có thể khiến dữ liệu cũ từng hợp lệ trở thành không hợp lệ.
- **Thay đổi ý nghĩa mà không đổi hình dạng:** dễ gây lỗi âm thầm, chẳng hạn `unitPriceVnd` chuyển từ “chưa thuế” sang “đã có thuế”.

Khi giao tiếp qua API hoặc sự kiện, nên công bố phiên bản hợp đồng, các giá trị mặc định được cho phép và chiến lược chuyển đổi dữ liệu cũ. **Khả năng đọc được cùng một cấu trúc không bảo đảm hai hệ thống hiểu nó giống nhau.**

## 5. Phép biến đổi dữ liệu: diễn tả xử lý bằng đầu vào và đầu ra

**Phép biến đổi** là thao tác nhận dữ liệu đầu vào và tạo ra kết quả theo quy tắc đã định. Ví dụ: lọc đơn hàng hợp lệ, chuẩn hóa mã sản phẩm, tính tổng, nhóm theo mã hàng hoặc chuyển dữ liệu bản ghi sang dạng cột.

Một phép biến đổi **thuần** (*pure transformation*) có hai đặc tính quan trọng:

1. Cùng đầu vào thì cho cùng đầu ra theo các giả định đã công bố.
2. Không gây tác dụng phụ quan sát được như ghi tệp, gửi yêu cầu mạng hay thay đổi đối tượng bên ngoài hàm.

Ví dụ TypeScript, giả sử `Order` đã được kiểm tra hợp lệ:

```ts
type OrderSummary = Readonly<{
  orderId: string;
  itemCount: number;
  totalVnd: number;
}>;

function summarizeOrder(order: Order): OrderSummary {
  const totals = order.lines.reduce(
    (acc, line) => {
      const amount = line.quantity * line.unitPriceVnd;
      const itemCount = acc.itemCount + line.quantity;
      const totalVnd = acc.totalVnd + amount;

      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(itemCount) ||
        !Number.isSafeInteger(totalVnd)
      ) {
        throw new RangeError("Gia tri vuot gioi han so nguyen an toan");
      }

      return { itemCount, totalVnd };
    },
    { itemCount: 0, totalVnd: 0 }
  );

  return { orderId: order.orderId, ...totals };
}
```

Với dữ liệu mẫu:

```ts
const order: Order = {
  orderId: "DH-102",
  lines: [
    { sku: "BUT-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SO-02", quantity: 1, unitPriceVnd: 20000 }
  ]
};

console.log(summarizeOrder(order));
// { orderId: "DH-102", itemCount: 3, totalVnd: 50000 }
```

Đặc điểm đáng chú ý:

- Hàm nhận toàn bộ phụ thuộc qua tham số; không đọc “đơn hàng hiện tại” từ biến toàn cục.
- Kết quả là một giá trị mới; hàm không sửa `order` hoặc các dòng hàng.
- Tên `itemCount` phân biệt với số dòng hàng.
- Kiểm tra `Number.isSafeInteger` ngăn kết quả tính tiền vượt miền số nguyên chính xác của `number` trong JavaScript. Bước kiểm tra đầu vào vẫn cần bảo đảm `quantity` và `unitPriceVnd` hợp lệ trước khi gọi.
- Đoạn mã minh họa **tổng tiền trước giảm giá**; chưa biểu diễn thuế, phí vận chuyển, hoàn tiền hay quy tắc tiền tệ khác.

### 5.1. Pipeline giúp xác định rõ trách nhiệm

```mermaid
flowchart LR
    A["JSON / nguồn ngoài"] --> B["Parse và validate"]
    B --> C["Mô hình hợp lệ"]
    C --> D["Chuẩn hóa"]
    D --> E["Biến đổi / tính toán"]
    E --> F["Kết quả"]
    F --> G["Ghi lưu trữ / trả API"]
```

Từng công đoạn có hợp đồng riêng:

| Công đoạn | Đầu vào | Đầu ra hoặc trách nhiệm |
| --- | --- | --- |
| Parse | Chuỗi JSON | Giá trị chưa được tin cậy; có thể lỗi cú pháp |
| Validate | Giá trị chưa được tin cậy | Đối tượng phù hợp lược đồ hoặc lỗi có thể chẩn đoán |
| Normalize | Đối tượng đã hợp lệ | Giá trị chuẩn thống nhất: tên mã, đơn vị, định dạng |
| Transform | Giá trị chuẩn | Kết quả tính toán, nhóm, lọc hoặc ánh xạ |
| I/O | Kết quả | Lưu, gửi, hiển thị; đây là nơi phát sinh tác dụng phụ |

Ví dụ, API nhận `unitPriceVnd` dưới dạng số nguyên nhưng một nguồn nhập liệu cũ dùng chuỗi `"15000"`. Không nên lặng lẽ coi chúng là như nhau trong mọi phép tính. Nếu được nghiệp vụ cho phép, hãy **chuyển đổi rõ ràng ở bước chuẩn hóa**, ghi nhận quy tắc và giữ phần xử lý phía sau chỉ dùng một biểu diễn.

### 5.2. Phân biệt tính thuần và bất biến

- **Tính thuần** nói về quan hệ đầu vào–đầu ra và tác dụng phụ của **hàm**.
- **Bất biến** (*immutability*) nói về việc **giá trị có được sửa đổi sau khi tạo hay không**.
- **Không trạng thái** (*stateless*) nói về việc **một thành phần có giữ trạng thái qua các lần gọi hay không**.

Một hệ thống có thể có phép biến đổi thuần nhưng vẫn có lớp lưu trạng thái đơn hàng. Ngược lại, một hàm không nhận tham số nhưng đọc biến toàn cục là không thuần dù không sửa biến ấy. Trong hệ thống cần hiệu năng cao, ta có thể cập nhật một bộ đệm nội bộ theo cách có kiểm soát mà vẫn giữ **giao diện dữ liệu tường minh và ranh giới tác dụng phụ rõ ràng**.

## 6. Bố trí dữ liệu: từ cấu trúc logic đến hành vi truy cập bộ nhớ

**Bố trí dữ liệu** (*data layout*) chỉ cách các giá trị được sắp xếp trong bộ nhớ hoặc lưu trữ: các trường cùng bản ghi nằm cạnh nhau hay mỗi trường ở một vùng riêng, cách căn chỉnh, kích thước phần tử, thứ tự tuần tự và kiểu truy cập.

Mô hình đơn hàng nêu trên phù hợp để trao đổi qua JSON dạng bản ghi. Nhưng giả sử một chương trình mô phỏng cần cập nhật vị trí của hàng triệu hạt mỗi khung hình. Mỗi hạt có `x`, `y`, `vx`, `vy` (tọa độ và vận tốc). Khi cần lặp qua tất cả giá trị `x` và `vx`, bố trí vật lý có thể ảnh hưởng đáng kể tới hiệu năng.

### 6.1. AoS: Array of Structures — mảng bản ghi

Minh họa theo cấu trúc C để thấy bố trí vật lý:

```c
typedef struct {
    float x;
    float y;
    float vx;
    float vy;
} Particle;

Particle particles[1000];
```

Các giá trị của một hạt thường nằm gần nhau trong mảng `particles`. Với bốn trường `float` 4 byte và không có phần đệm, mỗi bản ghi chiếm 16 byte. Nếu thao tác thường xuyên cần **đồng thời cả bốn trường của một hạt**, cách bố trí này có thể thuận lợi.

### 6.2. SoA: Structure of Arrays — cấu trúc các mảng

```c
typedef struct {
    float x[1000];
    float y[1000];
    float vx[1000];
    float vy[1000];
} Particles;
```

Toàn bộ `x` nằm trong một mảng liên tục, tương tự `y`, `vx` và `vy`. Khi vòng lặp chỉ đọc `x` và `vx`, chương trình có thể giảm lượng dữ liệu trường không liên quan phải đưa vào cache. SoA cũng thường thích hợp với vòng lặp xử lý theo lô và có thể giúp trình biên dịch vector hóa, **nhưng không tự bảo đảm chương trình chạy nhanh hơn**.

Trong JavaScript/TypeScript, một cách làm SoA có bố trí phần tử số liên tục rõ ràng là dùng typed array:

```ts
const x = new Float32Array([0, 10, 20]);
const vx = new Float32Array([1, -2, 0.5]);

function advanceX(
  positions: Float32Array,
  velocities: Float32Array,
  deltaSeconds: number
): void {
  if (positions.length !== velocities.length) {
    throw new Error("Hai mang phai cung kich thuoc");
  }

  for (let i = 0; i < positions.length; i++) {
    positions[i] += velocities[i] * deltaSeconds;
  }
}

advanceX(x, vx, 2);
// x xấp xỉ [2, 6, 21]
```

Ở đây, `advanceX` **cố ý cập nhật tại chỗ** mảng `positions`. Đây là một ví dụ hợp lý về biến đổi có kiểm soát trong đoạn xử lý nóng (*hot loop*) nếu quyền sở hữu bộ đệm và thời điểm cập nhật đã được quy định rõ. Khi cần giữ trạng thái cũ, có thể dùng bộ đệm đầu vào/đầu ra riêng (*double buffering*) hoặc tạo mảng kết quả mới.

Lưu ý: mảng các **đối tượng JavaScript thông thường** trông giống AoS về mặt cú pháp nhưng không bảo đảm các đối tượng thực sự nằm liền nhau trong bộ nhớ như mảng `struct` C. Không nên suy luận trực tiếp từ hình dạng cú pháp sang bố trí vật lý do JavaScript engine quản lý.

### 6.3. So sánh theo mẫu truy cập

| Bố trí | Ý tưởng | Phù hợp khi | Đánh đổi thường gặp |
| --- | --- | --- | --- |
| **AoS** | Mỗi phần tử chứa các trường liên quan | Thường xử lý toàn bộ trường của từng phần tử | Khi chỉ đọc vài trường, có thể tải thêm dữ liệu không dùng |
| **SoA** | Mỗi trường nằm trong mảng riêng | Quét một số trường trên nhiều phần tử, vector hóa | Truy cập một “đối tượng” cần nhảy giữa nhiều mảng; quản lý chỉ số phức tạp hơn |
| **AoSoA** | Chia dữ liệu thành các khối nhỏ; trong mỗi khối có các mảng trường | Cần cân bằng tính cục bộ theo khối và xử lý vector | Mã lập chỉ mục, xử lý phần dư và điều chỉnh kích thước khối phức tạp hơn |
| **Theo hàng / theo cột trong lưu trữ** | Gom dữ liệu theo bản ghi hay theo thuộc tính | Giao dịch đơn lẻ so với quét/đọc một số cột khi phân tích | Chi phí ghi, nén, truy vấn và cập nhật khác nhau theo hệ quản trị |

**Không có bố trí tối ưu cho mọi tác vụ.** Chọn bố trí dựa trên thao tác thực tế: đọc trường nào, theo thứ tự nào, bao nhiêu phần tử, tần suất cập nhật và chi phí chuyển đổi dữ liệu.

### 6.4. Tính cục bộ bộ nhớ (*memory locality*)

Hai dạng thường gặp:

- **Cục bộ theo không gian (*spatial locality*):** chương trình đọc các địa chỉ gần nhau. Việc duyệt mảng liên tục có thể tận dụng khối dữ liệu đã được nạp vào cache.
- **Cục bộ theo thời gian (*temporal locality*):** chương trình dùng lại dữ liệu gần đây; dữ liệu ấy có khả năng vẫn còn trong cache.

CPU thường truyền dữ liệu giữa RAM và cache theo những khối (*cache line*), không lấy riêng từng trường tùy ý. Ví dụ, cache line **thường** có kích thước 64 byte trên nhiều bộ xử lý hiện đại, nhưng phụ thuộc kiến trúc. Nếu vòng lặp chỉ cần trường `x` trong mỗi bản ghi 16 byte, cách duyệt AoS sẽ xen giữa dữ liệu `y`, `vx`, `vy` không dùng ở lượt đó; SoA có thể nạp các giá trị `x` tập trung hơn. Hiệu quả cuối cùng vẫn phụ thuộc cache, trình biên dịch, số hạt, vị trí dữ liệu và các thao tác khác.

**Bố trí dữ liệu là quyết định dựa trên mẫu truy cập**, không phải quy tắc “SoA luôn tốt hơn AoS”.

## 7. ECS, xử lý theo lô và SIMD liên hệ với bốn khái niệm thế nào?

### 7.1. ECS: Entity–Component–System

**ECS** là cách tổ chức được dùng nhiều trong mô phỏng và game:

- **Entity:** định danh cho một đối tượng trong thế giới mô phỏng, thường là ID.
- **Component:** nhóm dữ liệu thể hiện một khía cạnh, ví dụ `Position`, `Velocity`, `Health`.
- **System:** đoạn xử lý các entity có những component cần thiết, ví dụ hệ thống cập nhật vị trí đọc `Position` và `Velocity`.

Ví dụ khái niệm:

```text
Entity 42
 ├─ Position { x: 10, y: 2 }
 └─ Velocity { vx: 3, vy: -1 }

MovementSystem:
  Với mỗi entity có Position và Velocity:
    position += velocity * deltaTime
```

Trong ECS, **component là dữ liệu** còn **system là xử lý**. Việc tách này làm luồng xử lý dễ xác định và giúp các triển khai lưu component theo cụm hoặc mảng để duyệt hàng loạt.

Tuy nhiên, ECS không đồng nghĩa với SoA: ECS có nhiều cách lưu thành phần, ví dụ theo *archetype*, theo tập thưa (*sparse set*) hoặc kết hợp. Chi phí tạo/xóa entity, thêm/bớt component, truy vấn tập component và liên kết dữ liệu cũng ảnh hưởng hiệu năng. ECS hữu ích khi mẫu xử lý thực sự khớp với cấu trúc ấy; một ứng dụng CRUD nhỏ không cần ECS chỉ để “theo DOP”.

### 7.2. Xử lý theo lô (*batch processing*)

Thay vì lặp lại thao tác điều phối cho từng bản ghi, chương trình có thể gom các phần tử có cùng quy tắc và xử lý trong một lượt:

```text
Dữ liệu của 100.000 hạt
        |
        v
Lọc các hạt cần cập nhật
        |
        v
Duyệt tuần tự các mảng Position / Velocity
        |
        v
Ghi kết quả thành một lô
```

Xử lý theo lô có thể giảm chi phí gọi hàm, khóa, truyền dữ liệu, chuyển ngữ cảnh hoặc yêu cầu I/O tùy hệ thống. Nhưng lô quá lớn có thể tăng độ trễ, dùng nhiều RAM, gây khó xử lý lỗi từng phần tử. **Kích thước lô là tham số cần đo**, không có một con số chung.

### 7.3. SIMD: Single Instruction, Multiple Data

**SIMD** là cơ chế mà một chỉ thị xử lý nhiều phần tử dữ liệu cùng loại trong một lượt, chẳng hạn cộng nhiều cặp số thực. Vòng lặp cập nhật các phần tử độc lập với cấu trúc đồng nhất thường có điều kiện thuận lợi để vector hóa.

Để tận dụng SIMD hiệu quả thường cần xem xét:

- Dữ liệu liên tục, định dạng nhất quán và truy cập có thể dự đoán.
- Các phép tính độc lập giữa các phần tử hoặc được sắp xếp để loại bỏ phụ thuộc nguy hiểm.
- Điều kiện rẽ nhánh và mẫu truy cập ngẫu nhiên không làm mất phần lớn lợi ích.
- Khả năng của CPU, trình biên dịch, môi trường chạy và cách mã được biên dịch.

**SoA không tự động tạo SIMD** và “một vòng `for`” cũng không bảo đảm vector hóa. Phải quan sát bản dựng, công cụ phân tích và số đo. Với JavaScript, typed array giúp biểu diễn dữ liệu số đều đặn, nhưng mức tối ưu thực tế phụ thuộc engine và nền tảng.

## 8. Ví dụ xuyên suốt: một ý nghĩa, nhiều cách biểu diễn

Giả sử hệ thống cần phục vụ đồng thời hai nhu cầu:

1. **API đơn hàng:** cần gửi/nhận từng đơn, ưu tiên hợp đồng rõ, dữ liệu dễ đọc và dễ chẩn đoán.
2. **Thống kê nhiều triệu dòng hàng:** chủ yếu quét `quantity` và `unitPriceVnd` để tính tổng, ưu tiên băng thông và khả năng xử lý theo lô.

**Mô hình nghiệp vụ vẫn giữ nguyên:** một dòng hàng có số lượng và đơn giá, thành tiền bằng tích của hai giá trị đó.

Ở ranh giới API, ta dùng JSON dạng bản ghi và lược đồ ở mục 4. Ở công đoạn phân tích, ta có thể chuyển **một lô đã xác thực** sang dạng cột:

```text
Nguồn dạng bản ghi                Biểu diễn cho một lô phân tích

[{sku:"A", qty:2, price:15000},    quantity   = [2, 1, 4, ...]
 {sku:"B", qty:1, price:20000}, -> unitPrice = [15000, 20000, 9000, ...]
 {sku:"C", qty:4, price:9000}]
```

Ở ví dụ trên, `qty` và `price` là cách viết tắt cho sơ đồ; hợp đồng API chính thức vẫn dùng `quantity` và `unitPriceVnd`. Phép biến đổi tổng tiền có thể diễn đạt:

```text
totalVnd = sum(quantity[i] * unitPrice[i])  với mọi i trong lô
```

Nếu thiết kế theo cột, cần quy định và kiểm tra rằng hai mảng **cùng chiều dài**, cùng thứ tự dòng hàng và dùng cùng đơn vị. Nếu chuyển qua một biểu diễn số có miền giá trị nhỏ hơn, cần kiểm tra tràn và mất độ chính xác. Không nên chuyển tiền tệ sang `Float32Array` chỉ để đạt tốc độ: số thực 32 bit không biểu diễn chính xác mọi số nguyên VND lớn. Có thể dùng số nguyên an toàn theo phạm vi bài toán, số nguyên 64 bit hoặc cách biểu diễn thập phân phù hợp.

Bài học cốt lõi ở đây là **tách hợp đồng ngữ nghĩa khỏi hình thức lưu trữ phục vụ tác vụ**: một mô hình có thể được biểu diễn theo nhiều cách mà không làm thay đổi kết quả nghiệp vụ, miễn là các bất biến được bảo toàn.

## 9. Những lỗi thường gặp và cách nhận diện

| Nhầm lẫn | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “Có `type Order` tức là dữ liệu API đã hợp lệ.” | Dữ liệu runtime vẫn có thể sai kiểu, thiếu trường hoặc vượt miền | Kiểm tra đầu vào chưa tin cậy theo lược đồ; chỉ trả về kiểu đáng tin cậy sau kiểm tra |
| “Lược đồ chính là toàn bộ mô hình nghiệp vụ.” | Không mô tả được ý nghĩa tiền tệ, thời điểm, quy tắc hoặc quan hệ phức tạp | Viết rõ ngữ nghĩa, bất biến và quy tắc nghiệp vụ bên cạnh lược đồ |
| “Có hàm `map` hoặc `reduce` là DOP.” | Hàm vẫn có thể đọc/ghi trạng thái toàn cục, phụ thuộc thời gian hay I/O | Xem đầu vào, đầu ra, tác dụng phụ và quyền sở hữu dữ liệu |
| “Dữ liệu bất biến nghĩa là không bao giờ được sửa bộ nhớ.” | Sao chép mảng lớn không cần thiết, tăng cấp phát | Ưu tiên giao diện rõ; cho phép cập nhật bộ đệm trong vùng có trách nhiệm và vòng đời xác định |
| “SoA hoặc ECS luôn nhanh hơn.” | Thiết kế phức tạp mà không cải thiện tác vụ thực tế | Đo đúng kiểu truy cập; tính cả chi phí chuyển đổi, truy vấn và cập nhật |
| “Đổi bố trí không ảnh hưởng tính đúng đắn.” | Mảng lệch chỉ số, dữ liệu bỏ sót, sai đơn vị, tràn số | Kiểm tra bất biến khi chuyển đổi; so sánh kết quả hai biểu diễn trên cùng dữ liệu |
| “SIMD là thuật toán.” | Mong đợi tăng tốc khi công việc có phụ thuộc hoặc rẽ nhánh | Phân biệt thuật toán, biểu diễn dữ liệu và cơ chế thực thi phần cứng |

## 10. Cách lựa chọn thiết kế trong dự án thực tế

Hãy bắt đầu bằng việc trả lời một chuỗi câu hỏi:

1. **Ý nghĩa là gì?** Xác định khái niệm, đơn vị đo, quan hệ và bất biến của mô hình; thống nhất tên gọi với người dùng nghiệp vụ.
2. **Dữ liệu đến từ đâu và ai có quyền tin nó?** Công bố lược đồ cho API, file, sự kiện hoặc cơ sở dữ liệu; kiểm tra tại ranh giới.
3. **Dữ liệu được biến đổi ra sao?** Viết hàm nhận đầu vào rõ ràng, trả giá trị rõ ràng; tách I/O và nguồn trạng thái khỏi lõi tính toán khi khả thi.
4. **Chương trình truy cập dữ liệu như thế nào?** Quan sát trường được đọc, kích thước tập dữ liệu, vòng lặp, tần suất truy cập và cập nhật.
5. **Hiệu năng hiện tại có đáp ứng yêu cầu không?** Dùng bộ dữ liệu đại diện, đo thời gian và cấp phát, lập hồ sơ CPU/cache khi có công cụ; chỉ tối ưu những đoạn xử lý thực sự gây nghẽn.
6. **Đổi bố trí có làm tăng chi phí ở nơi khác không?** Tính đến chi phí chuyển AoS/SoA, đồng bộ dữ liệu, di trú lược đồ, lỗi chỉ mục, khó gỡ lỗi và độ phức tạp lâu dài.

Hai nguyên tắc thực dụng:

- **Thiết kế cho tính đúng đắn trước:** một phép tính sai nhanh hơn không có giá trị. Đặt ranh giới hợp đồng rõ ràng và đo bằng ca kiểm thử có đầu ra mong đợi.
- **Tối ưu cho mẫu truy cập thực tế:** chỉ chuyển sang SoA, AoSoA, ECS hoặc SIMD khi có giả thuyết hiệu năng cụ thể và số đo để xác minh; giữ mô hình nghiệp vụ dễ hiểu ở các ranh giới cần thiết.

### 10.1. Thước đo nên xem cùng nhau

Đối với các phép biến đổi khối lượng lớn, ngoài thời gian chạy cần cân nhắc bộ nhớ cấp phát, mức sử dụng cache, độ trễ phần trăm cao (khi có yêu cầu phản hồi), độ ổn định kết quả, chi phí chuyển đổi và khả năng bảo trì. Cùng độ phức tạp thuật toán `O(n)`, hai triển khai vẫn có thể chênh lệch đáng kể về hằng số chi phí vì khác bố trí, cấp phát hoặc mẫu truy cập.

## 11. Bài tập tự kiểm tra

**Bài 1 — Phân loại thuật ngữ.** Với bốn phát biểu sau, hãy gán mỗi phát biểu vào “mô hình”, “lược đồ”, “phép biến đổi” hoặc “bố trí”:

- (a) “Mỗi cảm biến có mã định danh và nhiều bản ghi đo theo thời gian.”
- (b) “Giá trị nhiệt độ phải là số hữu hạn, thời điểm đo phải theo định dạng đã công bố.”
- (c) “Tính nhiệt độ trung bình của các bản ghi còn hợp lệ.”
- (d) “Lưu toàn bộ nhiệt độ trong một typed array liên tục.”

**Bài 2 — Xác định ranh giới kiểm tra.** Một API gửi `{ "quantity": "2", "unitPriceVnd": 15000 }`. Theo lược đồ ở mục 4, dữ liệu đã hợp lệ chưa? Nếu muốn hỗ trợ kiểu chuỗi số từ phiên bản cũ, nên xử lý ở đâu?

**Bài 3 — Bất biến của biểu diễn theo cột.** Bạn chuyển 100.000 dòng hàng từ danh sách bản ghi thành hai mảng số lượng và đơn giá. Hãy nêu ít nhất ba điều kiện phải kiểm tra để kết quả tính tiền không đổi.

**Bài 4 — Lựa chọn bố trí.** Tác vụ A hiển thị chi tiết từng hạt gồm `x, y, vx, vy`. Tác vụ B duyệt một triệu hạt để chỉ cập nhật `x` bằng `vx`. AoS hay SoA đáng cân nhắc cho từng tác vụ? Cần thêm bằng chứng gì trước khi khẳng định nhanh hơn?

<details>
<summary>Gợi ý đáp án</summary>

- **Bài 1:** (a) mô hình; (b) lược đồ; (c) phép biến đổi; (d) bố trí.
- **Bài 2:** Chưa hợp lệ, vì `quantity` là chuỗi thay vì số nguyên. Nếu hỗ trợ định dạng cũ, chuyển đổi có kiểm tra tại ranh giới nhận dữ liệu hoặc bước chuẩn hóa tường minh; không ép kiểu ngầm trong mọi hàm nghiệp vụ.
- **Bài 3:** Hai mảng có cùng số phần tử; thứ tự phần tử tương ứng đúng cùng một dòng hàng; giá trị và đơn vị không thay đổi; mọi số nằm trong miền biểu diễn an toàn; quy tắc tính/ làm tròn không đổi.
- **Bài 4:** AoS có thể thuận lợi cho A, SoA đáng thử cho B. Cần số đo với khối lượng thật, bộ xử lý/runtime thật, tần suất cập nhật và chi phí chuyển đổi.

</details>

## 12. Tổng kết kiến thức và thuật ngữ

- **Data model — Mô hình dữ liệu:** khái niệm, mối quan hệ và ý nghĩa của dữ liệu trong bài toán.
- **Schema — Lược đồ:** hợp đồng về cấu trúc, kiểu và ràng buộc của dữ liệu tại một ranh giới.
- **Invariant — Bất biến:** điều kiện phải đúng trong một giai đoạn xác định của vòng đời dữ liệu.
- **Transformation — Phép biến đổi:** quy tắc chuyển đầu vào thành đầu ra; có thể thuần hoặc có tác dụng phụ.
- **Immutability — Tính bất biến của giá trị:** không sửa giá trị đã tạo; khác với tính thuần của hàm.
- **Data layout — Bố trí dữ liệu:** tổ chức các giá trị trong bộ nhớ/lưu trữ phục vụ mẫu truy cập cụ thể.
- **AoS / SoA / AoSoA:** các cách gom trường theo bản ghi, theo cột hoặc theo khối.
- **Memory locality — Tính cục bộ bộ nhớ:** mức độ truy cập gần nhau theo không gian hoặc thời gian.
- **ECS — Entity–Component–System:** cách tách danh tính, dữ liệu thành phần và hệ thống xử lý.
- **Batch processing — Xử lý theo lô:** xử lý nhiều phần tử cùng kiểu trong một đợt.
- **SIMD — Single Instruction, Multiple Data:** một cơ chế thực thi cho phép cùng một phép toán áp dụng lên nhiều phần tử dữ liệu.

Khi đọc hoặc thiết kế một hệ thống theo hướng dữ liệu, hãy lần lượt xác định **dữ liệu có nghĩa gì**, **thế nào là hợp lệ**, **nó được chuyển đổi ra sao** và **nó nằm trong bộ nhớ theo cách nào**. Bốn câu hỏi ấy tạo nên nền tảng để cân bằng thiết kế dễ hiểu, khả năng kiểm thử và hiệu năng.

