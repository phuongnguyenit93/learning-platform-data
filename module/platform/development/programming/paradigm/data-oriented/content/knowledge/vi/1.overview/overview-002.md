# Bài toán thay đổi mô hình, chia sẻ dữ liệu và xử lý khối lượng lớn

> **Ngữ cảnh:** Bài học thuộc chương **Tổng quan** của module **DATA_ORIENTED_PROGRAMMING**. Ta tìm hiểu vì sao sự thay đổi của mô hình dữ liệu, nhu cầu chia sẻ dữ liệu giữa nhiều thành phần và việc xử lý lượng bản ghi lớn thường kéo theo chi phí bảo trì hoặc hiệu năng; từ đó nhận diện khi nào tư duy lập trình lấy dữ liệu làm trung tâm giúp ích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ba loại vấn đề: **tiến hóa mô hình dữ liệu**, **chia sẻ và kiểm soát trạng thái**, **xử lý dữ liệu ở quy mô lớn**.
2. Xác định ranh giới hợp đồng dữ liệu, quy tắc kiểm tra dữ liệu đầu vào và chiến lược chuyển đổi giữa các phiên bản mô hình.
3. Giải thích vì sao dữ liệu dễ quan sát, phép biến đổi tường minh và hạn chế trạng thái biến đổi dùng chung giúp giảm sự phụ thuộc giữa các thành phần.
4. So sánh cách tổ chức bộ nhớ **Array of Structures (AoS)** và **Structure of Arrays (SoA)**; liên hệ tính cục bộ bộ nhớ với cache, xử lý theo lô và SIMD.
5. Nhận biết vai trò, điều kiện áp dụng và giới hạn của **Entity–Component–System (ECS)** cùng các đánh đổi giữa tính dễ hiểu, độ linh hoạt và hiệu năng.

## 1. Một hệ thống, ba áp lực tăng trưởng

Hãy xét **một hệ thống đơn hàng giả định**. Phiên bản đầu tiên chỉ cần lưu mã đơn, tổng tiền và trạng thái đã thanh toán. Sau khi sản phẩm phát triển, hệ thống phải:

- Bổ sung nhiều loại tiền tệ, thanh toán từng phần và các trạng thái hoàn tiền.
- Phục vụ đồng thời API, trang quản trị, dịch vụ vận chuyển và báo cáo phân tích.
- Xử lý hàng triệu dòng giao dịch lịch sử, đối soát dữ liệu và xây dựng báo cáo định kỳ.

Ban đầu, một đối tượng `Order` có các thuộc tính và phương thức riêng có thể rất dễ dùng. Khó khăn xuất hiện khi **cấu trúc dữ liệu, người tiêu thụ dữ liệu và kiểu thao tác lên dữ liệu đều thay đổi**.

| Áp lực | Câu hỏi thực tế | Dấu hiệu thiết kế cần xem lại |
| --- | --- | --- |
| **Thay đổi mô hình** | Một bản ghi cũ có còn đọc được khi trường mới xuất hiện? | Mã nguồn phụ thuộc vào nhiều trường ngầm định; sửa một thuộc tính kéo theo hàng loạt thay đổi không dự đoán được. |
| **Chia sẻ dữ liệu** | Ai được sửa một đơn hàng, vào thời điểm nào, và người khác nhìn thấy phiên bản nào? | Nhiều thành phần nắm tham chiếu đến cùng đối tượng có thể thay đổi, khó lần theo nơi gây lỗi. |
| **Xử lý khối lượng lớn** | Mỗi lượt tính toán thực sự cần những trường nào và phải đọc bao nhiêu dữ liệu? | Chương trình liên tục tải/giải mã toàn bộ đối tượng dù chỉ dùng vài trường; thời gian và bộ nhớ tăng khó kiểm soát. |

Ba vấn đề có liên hệ nhưng **không đồng nhất**. Bất biến dữ liệu có thể giúp chia sẻ an toàn hơn mà không tự động làm báo cáo nhanh hơn. Tổ chức dữ liệu liên tiếp trong bộ nhớ có thể tăng tốc một vòng lặp mà không giải quyết được việc đổi hợp đồng API. Vì vậy cần lựa chọn kỹ thuật theo từng nguyên nhân cụ thể.

### Tư duy lấy dữ liệu làm trung tâm là gì?

Trong **Data-Oriented Programming (DOP)**, dữ liệu được biểu diễn bằng các cấu trúc rõ ràng, ít mang theo hành vi ẩn. Các thao tác được mô tả thành hàm hoặc bước xử lý nhận dữ liệu đầu vào và cho ra kết quả có thể quan sát, kiểm tra.

Trong **Data-Oriented Design (DOD)**, câu hỏi về dữ liệu còn đi sâu vào **cách truy cập và bố trí trong bộ nhớ**: những trường nào thường được đọc cùng nhau, bộ xử lý di chuyển qua dữ liệu ra sao và tổ chức nào giảm chi phí cache/memory.

Hai cách nhìn có điểm chung nhưng không nên coi là hai tên gọi hoàn toàn đồng nghĩa: DOP nhấn mạnh cấu trúc dữ liệu và tính tường minh của xử lý; DOD thường tập trung mạnh vào luồng truy cập và hiệu năng. Một chương trình có thể kết hợp cả hai mà không phải từ bỏ toàn bộ hướng đối tượng hay các mô hình kiến trúc khác.

## 2. Bài toán thay đổi mô hình: dữ liệu hôm nay khác dữ liệu hôm qua

### 2.1. Một trường mới có thể làm thay đổi nghĩa của dữ liệu cũ

Giả sử phiên bản đầu có cấu trúc:

```json
{
  "id": "O-102",
  "totalCents": 125000,
  "paid": true
}
```

Phiên bản mới cần phân biệt trạng thái thanh toán và đơn vị tiền tệ:

```json
{
  "schemaVersion": 2,
  "id": "O-102",
  "totalCents": 125000,
  "currency": "VND",
  "paymentStatus": "paid"
}
```

Ở ví dụ trên, đơn vị `totalCents` được định nghĩa là **đơn vị tiền tệ nhỏ nhất** theo hợp đồng của hệ thống; tên trường chỉ là ví dụ và phải được thống nhất với cách lưu từng loại tiền tệ. Việc gán `currency = "VND"` cho dữ liệu cũ **chỉ hợp lệ nếu tất cả dữ liệu phiên bản cũ thực sự dùng VND**. Nếu trước đó có nhiều loại tiền tệ nhưng không được lưu, không thể suy ra chính xác từ bản ghi.

Chỉ thêm trường vào lớp hay giao diện kiểu dữ liệu không đủ. Hệ thống cần trả lời: bản ghi chưa có `currency` được xử lý thế nào, khi nào dữ liệu được chuyển đổi, và mã nguồn nào còn kỳ vọng trường `paid`?

### 2.2. Biến hợp đồng dữ liệu thành thứ đọc được và kiểm chứng được

Ví dụ sau dùng TypeScript để mô tả rõ hai phiên bản, rồi chuẩn hóa về một mô hình đọc chung:

```typescript
type OrderV1 = Readonly<{
  id: string;
  totalCents: number;
  paid: boolean;
}>;

type PaymentStatus = "pending" | "paid";

type OrderV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  totalCents: number;
  currency: "VND";
  paymentStatus: PaymentStatus;
}>;

function normalizeOrder(order: OrderV1 | OrderV2): OrderV2 {
  if ("schemaVersion" in order && order.schemaVersion === 2) {
    return order;
  }

  // Điều kiện miền nghiệp vụ: mọi đơn V1 dùng VND.
  return {
    schemaVersion: 2,
    id: order.id,
    totalCents: order.totalCents,
    currency: "VND",
    paymentStatus: order.paid ? "paid" : "pending",
  };
}
```

Hàm `normalizeOrder` không thay đổi bản ghi đầu vào; với dữ liệu cũ, hàm trả về bản ghi mới có cấu trúc chuẩn. Điều này giúp các bước phía sau chỉ cần xử lý `OrderV2`.

**Giới hạn cần nhớ:** kiểu TypeScript chỉ kiểm tra được mã nguồn tại lúc phát triển. Một JSON đi qua mạng, từ tệp hoặc cơ sở dữ liệu vẫn phải được **kiểm tra tại thời gian chạy** trước khi ép về `OrderV1` hay `OrderV2`. Một hệ thống thực tế còn cần kiểm tra mã đơn không rỗng, trạng thái hợp lệ, số tiền trong phạm vi cho phép, trường bắt buộc và phiên bản hỗ trợ. Đặc biệt, `Readonly` của TypeScript chỉ áp dụng ở mức kiểu và chỉ bảo vệ nông; nó không tự đóng băng đối tượng khi chạy.

### 2.3. Cách đưa phiên bản mới vào hệ thống

Một lộ trình chuyển đổi an toàn thường diễn ra như sau:

1. **Xác định hợp đồng:** ý nghĩa từng trường, đơn vị đo, giá trị được phép, quy tắc thiếu trường và tính bất biến cần bảo toàn.
2. **Chấp nhận dữ liệu cũ tại ranh giới:** đọc V1, kiểm tra, chuyển thành dạng chuẩn V2 trước khi chạy nghiệp vụ.
3. **Ghi dữ liệu mới theo V2:** khi các thành phần liên quan đã có khả năng đọc V2, hạn chế tạo thêm dữ liệu ở định dạng cũ.
4. **Chuyển đổi dữ liệu tồn đọng nếu cần:** thực hiện theo lô có thể kiểm tra, dừng và tiếp tục; lưu dấu vết lỗi và bản ghi không thể tự chuyển đổi.
5. **Loại bỏ hỗ trợ V1 có kiểm soát:** chỉ sau khi các bên tiêu thụ và kho dữ liệu liên quan đã hết phụ thuộc vào V1.

Đây là một biến thể của chiến lược **mở rộng khả năng đọc → chuyển đổi → thu hẹp hỗ trợ phiên bản cũ**. Không phải hệ thống nào cũng cần cập nhật toàn bộ dữ liệu lịch sử; đôi khi chuẩn hóa khi đọc là đủ. Nếu dữ liệu liên quan đến tài chính, thay đổi ý nghĩa của trường cần có quy tắc kiểm toán rõ ràng và không được tự đoán giá trị.

### 2.4. Điều không thể giải quyết chỉ bằng mô hình dữ liệu

Mô hình tường minh **không tự động** đảm bảo tương thích giữa các dịch vụ. Ví dụ, một thành phần vẫn có thể không nhận ra trạng thái `refunded` dù schema mới cho phép. Cần có hợp đồng phiên bản, kiểm thử tương thích, quy tắc xử lý trường không biết và cách thông báo thay đổi cho bên tiêu thụ.

Khi dữ liệu đã phân tán sang nhiều dịch vụ hoặc người dùng, **khả năng nâng cấp dần** thường quan trọng hơn việc mọi phần cùng lập tức sử dụng một cấu trúc “hoàn hảo”.

## 3. Bài toán chia sẻ dữ liệu: ai nắm quyền thay đổi trạng thái?

### 3.1. Tham chiếu dùng chung khiến luồng thay đổi khó thấy

Xem một ví dụ JavaScript:

```javascript
const order = { id: "O-102", paymentStatus: "pending" };
const forReport = order;
const forShipping = order;

forShipping.paymentStatus = "paid";

console.log(forReport.paymentStatus); // "paid"
```

Cả `forReport` và `forShipping` trỏ đến **cùng một đối tượng**. Báo cáo có thể quan sát một giá trị đổi ngoài bước xử lý của nó. Trong hệ thống lớn, thay đổi kiểu này có thể đến từ callback, bộ nhớ đệm, tác vụ bất đồng bộ hoặc một module khác.

Vấn đề không nằm ở việc mọi thay đổi đều xấu. Vấn đề là **quyền thay đổi, thời điểm thay đổi và tác động của thay đổi không hiển thị rõ qua giao diện hàm**.

### 3.2. Biểu diễn thao tác thành phép biến đổi dữ liệu

Một cách tiếp cận là cho hàm nhận trạng thái hiện tại và trả về trạng thái mới:

```typescript
function withPaymentStatus(
  order: OrderV2,
  nextStatus: PaymentStatus
): OrderV2 {
  if (order.paymentStatus === nextStatus) {
    return order;
  }
  return { ...order, paymentStatus: nextStatus };
}

const before: OrderV2 = {
  schemaVersion: 2,
  id: "O-102",
  totalCents: 125000,
  currency: "VND",
  paymentStatus: "pending",
};

const after = withPaymentStatus(before, "paid");
// before.paymentStatus vẫn là "pending".
// after.paymentStatus là "paid".
```

Hàm trên **không sửa `before`**. Nó dễ kiểm thử vì với cùng đầu vào và trạng thái mong muốn, kết quả có thể dự đoán được. Việc hàm trả về chính đối tượng cũ khi không có thay đổi giúp tránh tạo bản sao không cần thiết.

Một kiến trúc thường tách ba nhóm trách nhiệm:

| Nhóm | Ví dụ | Tại sao nên tách |
| --- | --- | --- |
| **Nhận dữ liệu** | Đọc JSON, kiểm tra schema, lấy đơn hàng từ kho lưu trữ | Dữ liệu từ bên ngoài có thể thiếu hoặc sai; đây là nơi phát hiện lỗi hợp đồng. |
| **Xử lý nghiệp vụ** | Tính tổng, đổi trạng thái, xác định điều kiện xuất hàng | Có thể kiểm thử bằng dữ liệu mẫu, không cần mạng hay cơ sở dữ liệu. |
| **Tác động bên ngoài** | Lưu bản ghi, gửi sự kiện, gọi cổng thanh toán | Dễ kiểm soát lỗi, retry, giao dịch và nhật ký theo dõi. |

Phân tách này không đòi hỏi mọi hàm đều thuần túy. Chương trình vẫn cần đọc/ghi và thực hiện hiệu ứng; mục tiêu là để **vị trí phát sinh hiệu ứng trở nên tường minh**.

### 3.3. Bất biến dữ liệu giúp gì và không giúp gì?

- **Giúp suy luận theo từng phiên bản:** một tác vụ giữ snapshot cũ sẽ không bị sửa bất ngờ bởi phép biến đổi tạo snapshot mới.
- **Giúp chia sẻ qua nhiều luồng xử lý:** dữ liệu bất biến có thể được nhiều nơi đọc mà không cần khóa chỉ để bảo vệ thao tác đọc.
- **Giúp truy vết:** có thể lưu đầu vào, quyết định nghiệp vụ và đầu ra của từng bước biến đổi.
- **Có chi phí:** tạo nhiều bản sao sâu có thể tiêu tốn bộ nhớ; có thể cân nhắc *structural sharing* (các phiên bản cùng tham chiếu các phần con không thay đổi) hoặc cập nhật có kiểm soát ở vùng dữ liệu riêng.

Tuy nhiên, **bất biến đối tượng không giải quyết tranh chấp cập nhật**. Hai yêu cầu có thể cùng đọc phiên bản `revision = 5`, cùng tính ra bản ghi mới, rồi ghi đè kết quả của nhau. Cơ sở dữ liệu vẫn cần giao dịch, khóa hoặc kiểm tra phiên bản khi ghi (optimistic concurrency control).

Ví dụ nguyên tắc cập nhật có điều kiện:

```text
Đọc đơn O-102 ở revision = 5
    ↓
Tính trạng thái mới từ snapshot revision = 5
    ↓
Ghi CHỈ NẾU revision hiện tại vẫn = 5
    ├─ Thành công: lưu revision = 6
    └─ Xung đột: đọc lại và xử lý theo quy tắc nghiệp vụ
```

Nếu dữ liệu được truyền **qua tiến trình hoặc qua mạng**, còn phải tính đến tuần tự hóa, quyền truy cập, trễ mạng, sự kiện trùng lặp, thứ tự nhận và cơ chế đồng bộ. DOP giúp làm rõ đầu vào/đầu ra của những bước này nhưng không thay thế các bảo đảm của hệ thống phân tán.

### 3.4. Chia sẻ hợp đồng thay vì chia sẻ toàn bộ mô hình nội bộ

Một dịch vụ vận chuyển có thể chỉ cần `orderId`, `recipient` và `deliveryAddress`; bộ phận báo cáo chỉ cần `orderId`, `totalCents`, `currency` và `paymentStatus`. Truyền toàn bộ đối tượng đơn hàng cho mọi nơi có thể làm lộ dữ liệu không liên quan và tạo phụ thuộc vào trường nội bộ.

Có thể xác định **bản trình bày theo nhu cầu** (projection) với hợp đồng riêng cho từng giao tiếp. Khi mô hình lõi thay đổi, chỉ các bước chuyển đổi sang từng hợp đồng cần được xem xét; các thành phần khác không nhất thiết phải biết toàn bộ cấu trúc bên trong.

## 4. Bài toán khối lượng lớn: dữ liệu đi qua CPU thế nào?

### 4.1. “Nhiều dữ liệu” chưa chắc nghĩa là CPU bị nghẽn

Giả sử hệ thống nhận **5 triệu sự kiện/ngày**. Trung bình tương đương khoảng **58 sự kiện/giây**, nhưng tải thực tế có thể dồn theo giờ; số sự kiện không đủ để kết luận vòng lặp CPU là nút thắt. Cần xác định hệ thống chậm vì truy vấn, mạng, giải mã JSON, số lần cấp phát đối tượng, bộ thu gom rác (GC), thuật toán hay truy cập bộ nhớ.

Trước khi tối ưu bố trí dữ liệu, hãy hỏi:

1. **Có đang xử lý ít dữ liệu nhất cần thiết không?** Ví dụ lọc tại cơ sở dữ liệu, chỉ lấy cột cần dùng và phân trang/stream.
2. **Thuật toán có phù hợp không?** Một phép nối dữ liệu bậc hai không thể được “cứu” chỉ nhờ cache tốt.
3. **Đang mất thời gian ở đâu?** Đo thời gian theo bước, bộ nhớ đỉnh, tốc độ xử lý, p95/p99 và hồ sơ cấp phát.
4. **Dữ liệu được đọc theo mẫu nào?** Đọc tuần tự một vài trường khác với liên tục đi qua đối tượng có nhiều tham chiếu.

DOD đặc biệt hữu ích ở câu hỏi cuối.

### 4.2. AoS: mỗi thực thể giữ tất cả thuộc tính

Giả sử mô phỏng có nhiều vật thể với tọa độ, vận tốc và trạng thái hoạt động:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 2, vy: 0, active: true },
  { x: 5, y: 1, vx: 1, vy: 3, active: false },
];

function updateParticles(dt: number): void {
  for (const p of particles) {
    if (!p.active) continue;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}
```

Đây là cách nhìn **Array of Structures (AoS)** về mặt tổ chức dữ liệu: danh sách các bản ghi, mỗi bản ghi mang nhiều trường. Nó rất tự nhiên khi ta thường đọc hoặc sửa **toàn bộ thuộc tính của từng thực thể**.

Với JavaScript/TypeScript, mảng đối tượng ở ví dụ này không đảm bảo các bản ghi nằm liên tục như `struct` trong C/C++; engine quản lý chúng theo cách riêng. Vì thế không thể dùng sơ đồ AoS để khẳng định chính xác bố trí vật lý của các đối tượng JavaScript.

### 4.3. SoA: mỗi thuộc tính có một dãy riêng

Nếu vòng lặp chỉ cần tọa độ, vận tốc và cờ hoạt động, có thể chuyển sang cách tổ chức theo cột:

```typescript
const x = new Float64Array([0, 5]);
const y = new Float64Array([0, 1]);
const vx = new Float64Array([2, 1]);
const vy = new Float64Array([0, 3]);
const active = new Uint8Array([1, 0]);

function updatePositions(dt: number): void {
  const count = x.length;
  if (
    y.length !== count ||
    vx.length !== count ||
    vy.length !== count ||
    active.length !== count
  ) {
    throw new Error("Các mảng thành phần phải cùng độ dài");
  }

  for (let i = 0; i < count; i++) {
    if (active[i] === 0) continue;
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}
```

Đây là **Structure of Arrays (SoA)**: các giá trị cùng loại được đặt trong các mảng riêng. `Float64Array` lưu các số 64 bit liên tiếp trong vùng đệm của mỗi mảng; `Uint8Array` dùng một byte cho mỗi cờ hoạt động. Lựa chọn `Float64Array` trong ví dụ giúp giữ độ chính xác số học tương đồng với kiểu `number` thường dùng trong JavaScript; thay bằng `Float32Array` sẽ giảm kích thước nhưng thay đổi độ chính xác và có thể làm khác kết quả.

Sơ đồ khái niệm:

```text
AoS (theo bản ghi):
[P0: x,y,vx,vy,active] [P1: x,y,vx,vy,active] ...

SoA (theo cột):
x      [x0] [x1] [x2] [x3] ...
y      [y0] [y1] [y2] [y3] ...
vx     [v0] [v1] [v2] [v3] ...
active [a0] [a1] [a2] [a3] ...
```

| Tiêu chí | AoS | SoA |
| --- | --- | --- |
| Truy cập toàn bộ một thực thể | Thuận tiện, dữ liệu đi theo bản ghi | Phải đọc nhiều mảng theo cùng chỉ số |
| Quét một hoặc vài thuộc tính của nhiều thực thể | Có thể mang theo trường không cần dùng và chi phí tham chiếu | Có cơ hội đọc tuần tự vùng nhớ liên tiếp |
| Thêm/bớt một thực thể | Thường dễ biểu diễn bằng một bản ghi | Phải giữ các mảng thành phần đồng bộ chỉ số |
| Khả năng SIMD, truy cập theo lô | Tùy ngôn ngữ và bố trí thực tế | Thường thuận lợi hơn cho tính toán theo cột |
| Dễ phát triển logic nghiệp vụ từng đối tượng | Thường trực quan | Cần lớp truy cập hoặc hệ thống quản lý thành phần |

**Tính cục bộ bộ nhớ (data locality)** nghĩa là chương trình sử dụng những phần dữ liệu gần nhau trong bộ nhớ hoặc lặp lại dữ liệu vừa được truy cập, giúp bộ nhớ đệm CPU hữu ích hơn. Một vòng lặp SoA tuần tự có thể giảm số byte không liên quan phải đọc. Lợi ích thực tế còn tùy loại CPU, độ lớn tập dữ liệu, khả năng tối ưu của runtime và chi phí truy cập các mảng phụ.

### 4.4. Ước lượng dung lượng để hiểu đánh đổi

Nếu lưu **một triệu thực thể**, mỗi thực thể có bốn số 64 bit (`x`, `y`, `vx`, `vy`), thì riêng **bốn cột số** trong SoA chiếm khoảng:

```text
1.000.000 × 4 trường × 8 byte = 32.000.000 byte
≈ 32 MB (hệ thập phân)
```

Nếu thêm cờ `active` kiểu `Uint8Array`, dữ liệu thô tăng thêm khoảng **1 MB**. Đây chỉ là kích thước bộ đệm số, **chưa tính** các đối tượng quản lý mảng, bộ nhớ dư, dữ liệu đi kèm và chi phí hệ thống. Một triệu đối tượng JavaScript thường có chi phí quản lý bổ sung, nhưng không có tỷ lệ chênh lệch cố định giữa hai cách biểu diễn; phải đo trong môi trường thật.

Không phải cứ SoA là nhanh hơn. Khi thao tác thường xuyên cần **tất cả thuộc tính của một phần tử**, hoặc tập dữ liệu đủ nhỏ để nằm trong cache, sự phức tạp quản lý nhiều mảng có thể không đáng đổi lấy hiệu năng.

### 4.5. Xử lý theo lô, streaming và SIMD

**Xử lý theo lô (batch processing)** gom nhiều bản ghi để xử lý cùng một kiểu thao tác, giảm lặp lại chi phí gọi hàm, truy cập I/O hoặc chuẩn bị dữ liệu. **Streaming** đọc từng phần khi dữ liệu lớn hơn dung lượng bộ nhớ hoặc khi cần độ trễ thấp. Hai kỹ thuật thường kết hợp với nhau bằng các lô có kích thước giới hạn.

Ví dụ luồng tổng hợp báo cáo, ở mức mã giả:

```text
for each batch from readOrdersInBatches(20_000):
    validOrders = validateAndNormalize(batch)
    partialTotals = summarizeByCurrencyAndStatus(validOrders)
    persistPartialResultIdempotently(partialTotals)
```

Trong triển khai thực tế, tổng hợp theo lô cần xử lý **trùng lặp sự kiện**, thất bại giữa chừng, tính nhất quán của kết quả và ranh giới giao dịch. Nếu phân lô theo thời gian, còn phải thống nhất dùng thời gian phát sinh hay thời gian nhận sự kiện. Kích thước 20.000 trong ví dụ chỉ là thông số minh họa, phải đo và điều chỉnh.

**SIMD (Single Instruction, Multiple Data)** cho phép một lệnh xử lý nhiều phần tử dữ liệu cùng lúc khi kiến trúc và trình biên dịch/runtime hỗ trợ. Dãy số liên tiếp, thao tác đều đặn và ít rẽ nhánh thường tạo điều kiện thuận lợi cho vector hóa. Tuy nhiên, **viết SoA không đảm bảo máy tự sinh lệnh SIMD**. JavaScript, WebAssembly, C/C++ hoặc các thư viện số có mức hỗ trợ và điều kiện tối ưu khác nhau; cần đo hoặc xem công cụ phân tích phù hợp mới kết luận được.

## 5. ECS: khi dữ liệu và hành vi được nhóm theo thành phần

**Entity–Component–System (ECS)** là một kiến trúc phổ biến trong mô phỏng, game và một số hệ thống xử lý số lượng lớn thực thể có tập thuộc tính khác nhau:

- **Entity:** định danh một thực thể, thường là ID.
- **Component:** dữ liệu thuộc một khía cạnh, chẳng hạn `Position`, `Velocity` hoặc `Health`.
- **System:** bước xử lý các thực thể thỏa điều kiện có những component cần thiết.

Ví dụ, `MovementSystem` chỉ cần `Position` và `Velocity`. Nó không cần nạp cấu hình hiển thị, lịch sử giao dịch hay mọi thuộc tính khác của cùng entity.

```text
Entity 17 ─┬─ Position {x, y}
           ├─ Velocity {vx, vy}
           └─ Sprite   {assetId}

Entity 18 ─┬─ Position {x, y}
           └─ Health   {hp}

MovementSystem:
  chọn các entity có Position + Velocity
  → cập nhật Position theo Velocity và dt
```

Một ECS có thể dùng **archetype** (nhóm entity có cùng tập component) hoặc **sparse set** (cấu trúc ánh xạ entity đến vị trí thành phần) để truy vấn nhanh. Cách tổ chức cụ thể sẽ ảnh hưởng mạnh tới hiệu năng, số lần di chuyển dữ liệu khi thêm/bớt component và tính phức tạp của mã nguồn.

ECS minh họa rõ nguyên tắc **xử lý theo dữ liệu mà hệ thống cần**, nhưng không phải lời giải mặc định cho mọi phần mềm. Với ứng dụng nghiệp vụ có ít đối tượng và luồng trạng thái phức tạp, DTO rõ ràng kết hợp hàm biến đổi có thể dễ bảo trì hơn. Với hệ thống có hàng trăm nghìn thực thể cập nhật đồng dạng qua từng khung hình, ECS và bố trí SoA có thể mang lại lợi ích lớn hơn.

## 6. Ghép ba vấn đề thành một kiến trúc đơn hàng dễ kiểm soát

Quay lại hệ thống đơn hàng giả định. Ta có thể tách đường đi của dữ liệu thành các bước:

```mermaid
flowchart TD
    A["API / sự kiện / dữ liệu lưu trữ"] --> B["Kiểm tra hợp đồng và chuẩn hóa phiên bản"]
    B --> C["Mô hình đơn hàng chuẩn"]
    C --> D["Hàm xử lý nghiệp vụ"]
    D --> E["Ghi có kiểm tra phiên bản / giao dịch"]
    E --> F["Phát sự kiện hoặc cập nhật bản đọc"]
    C --> G["Chiếu ra các trường cần phân tích"]
    G --> H["Đọc theo lô / theo dòng"]
    H --> I["Tổng hợp và ghi kết quả"]
```

Chú ý hai nhu cầu khác nhau:

- **Đường xử lý giao dịch:** ưu tiên tính đúng đắn của trạng thái, kiểm tra hợp đồng, sự kiện nghiệp vụ, tránh cập nhật mất dữ liệu và độ trễ phản hồi.
- **Đường phân tích:** ưu tiên quét những trường cần dùng, lọc sớm, tính toán theo lô, tổ chức lưu trữ phù hợp và khả năng phục hồi khi xử lý lượng dữ liệu lớn.

Hai đường có thể cùng sử dụng **định nghĩa dữ liệu nhất quán về mặt ngữ nghĩa**, nhưng không nhất thiết phải có **cùng bố trí vật lý trong bộ nhớ hoặc kho lưu trữ**. Chẳng hạn, dịch vụ giao dịch lưu bản ghi đơn hàng; hệ thống phân tích lưu theo cột để quét `totalCents` và `currency` hiệu quả hơn.

### Ví dụ: cùng dữ liệu, hai phép xử lý có nhu cầu khác nhau

Trên đường giao dịch:

```typescript
function canShip(order: OrderV2): boolean {
  return order.paymentStatus === "paid";
}
```

Hàm `canShip` kiểm tra một điều kiện nghiệp vụ, nhưng hệ thống thực tế có thể cần thêm trạng thái tồn kho, hủy đơn và chính sách chống gian lận. Mọi điều kiện đó phải được thể hiện rõ trong hợp đồng tương ứng, không được ngầm coi ví dụ là quy tắc giao hàng hoàn chỉnh.

Trên đường phân tích:

```typescript
function totalPaidCents(orders: readonly OrderV2[]): number {
  let total = 0;

  for (const order of orders) {
    if (order.paymentStatus === "paid") {
      total += order.totalCents;
    }
  }

  return total;
}
```

Hàm chỉ truy cập hai trường của mỗi đơn. Nếu cần tính trên tập dữ liệu rất lớn, ta có thể chuẩn bị **hai cột tương ứng** để đọc tuần tự thay vì giữ toàn bộ các object đầy đủ. Tuy nhiên, tổng tiền vượt giới hạn số nguyên an toàn của JavaScript (`Number.MAX_SAFE_INTEGER`) đòi hỏi cách biểu diễn khác, chẳng hạn `bigint` hoặc kiểu decimal phù hợp. Đồng thời, ví dụ chỉ cộng các đơn có cùng tiền tệ; với nhiều loại tiền tệ phải **tách nhóm hoặc quy đổi theo tỷ giá và thời điểm đã xác định**, tuyệt đối không cộng trực tiếp các giá trị khác đơn vị.

Điểm mấu chốt là **hợp đồng dữ liệu giữ tính đúng đắn, còn cách tổ chức dữ liệu cho từng bước xử lý có thể khác nhau**.

## 7. Chọn kỹ thuật theo nút thắt, không theo trào lưu

| Tình huống quan sát được | Hướng tiếp cận nên cân nhắc | Điều cần kiểm chứng |
| --- | --- | --- |
| API thay trường và các dịch vụ liên tục lỗi | Schema tường minh, kiểm tra đầu vào, phiên bản, hàm chuyển đổi | Tương thích với dữ liệu cũ, các bên tiêu thụ, quy tắc mặc định |
| Một module sửa object làm module khác nhận giá trị bất ngờ | Phép biến đổi trả dữ liệu mới, giới hạn quyền ghi, snapshot | Chi phí sao chép và quy tắc đồng bộ khi ghi |
| Hai yêu cầu cập nhật cùng bản ghi gây mất thay đổi | Transaction, kiểm tra revision, xử lý xung đột | Tính nguyên tử và chiến lược retry/idempotency |
| Xử lý hàng triệu bản ghi khiến bộ nhớ tăng vọt | Streaming, chia lô, giảm cột tải, giới hạn song song | Bộ nhớ đỉnh, backpressure, phục hồi sau lỗi |
| Vòng lặp tính toán quét một vài trường của rất nhiều thực thể | SoA, typed arrays, truy cập tuần tự, cân nhắc SIMD | Profile CPU/cache, độ chính xác, chi phí chuyển đổi |
| Tập thực thể rất lớn với các tổ hợp thuộc tính thay đổi | ECS hoặc mô hình component và system phù hợp | Chi phí thêm/bớt component, truy vấn và độ phức tạp |
| Phần lớn thời gian nằm ở mạng hoặc truy vấn cơ sở dữ liệu | Tối ưu truy vấn, chỉ mục, I/O, batching | Thời gian đầu cuối và thời gian thực của từng bước |

Một **lộ trình cải tiến nhỏ, đo được** thường hiệu quả hơn thay đổi toàn bộ kiến trúc:

1. **Ghi lại hợp đồng và bất biến** của một luồng dữ liệu đang có vấn đề.
2. **Tách một phép biến đổi** khỏi thao tác I/O để kiểm tra hành vi dễ dàng hơn.
3. **Đo bằng dữ liệu đại diện:** thời gian p50/p95, throughput, CPU, GC, dung lượng nhớ và độ chính xác kết quả.
4. **Chỉ đổi bố trí dữ liệu ở đoạn nóng** nếu số liệu cho thấy truy cập bộ nhớ hoặc cấp phát là nút thắt.
5. **So sánh trước/sau**, kể cả độ phức tạp mã nguồn, khả năng mở rộng và chi phí chuyển đổi dữ liệu.

Không có một biểu diễn tốt nhất cho mọi nhu cầu. Lưu trữ dạng bản ghi phù hợp cho thao tác trên từng đơn; lưu trữ theo cột phù hợp cho một số kiểu phân tích; cấu trúc bất biến phù hợp cho chia sẻ phiên bản; vùng nhớ được cập nhật có kiểm soát có thể phù hợp cho vòng lặp hiệu năng cao.

## 8. Những ngộ nhận dễ gặp

**“DOP nghĩa là không bao giờ được sửa dữ liệu.”** Không đúng. Tinh thần quan trọng là làm rõ và giới hạn tác động của việc sửa dữ liệu. Vòng lặp SoA dùng typed array ở trên vẫn sửa mảng tại chỗ để tránh cấp phát liên tục; cần bảo đảm vùng dữ liệu đó có chủ sở hữu và thời điểm cập nhật rõ ràng.

**“Chỉ cần chuyển class thành object/JSON là hệ thống đã data-oriented.”** Không đủ. Nếu JSON có nhiều trường không được kiểm tra, các hàm phụ thuộc ngầm vào cấu trúc và mọi nơi cùng sửa dữ liệu, những vấn đề cũ vẫn còn.

**“Readonly nghĩa là chương trình được bảo vệ hoàn toàn khỏi mutation.”** Không đúng. `Readonly` trong TypeScript chỉ hỗ trợ kiểm tra kiểu tĩnh và nông. Với cấu trúc lồng nhau, cần hợp đồng sở hữu, copy thích hợp hoặc công cụ bất biến ở mức runtime nếu yêu cầu.

**“SoA luôn nhanh hơn AoS.”** Không đúng. Hiệu năng phụ thuộc mẫu truy cập, kích thước dữ liệu, cách lưu vật lý, chi phí chuyển đổi, compiler/runtime và phần cứng.

**“Dữ liệu bất biến là đủ để tránh race condition.”** Không đúng. Hai snapshot bất biến vẫn có thể cùng tạo hai cập nhật cạnh tranh nhau tại kho lưu trữ. Phải kiểm soát ghi và thứ tự thay đổi.

**“ECS là cách tổ chức bắt buộc cho Data-Oriented Programming.”** Không đúng. ECS chỉ là một kiến trúc ứng dụng trong số nhiều lựa chọn; phần lớn cải thiện về hợp đồng dữ liệu và phép biến đổi không cần ECS.

## 9. Bài tập áp dụng

### Bài tập 1: Chuyển đổi mô hình

Một dịch vụ cũ lưu `{ id, amount, paid }`. Phiên bản mới muốn dùng `{ id, amountMinor, currency, paymentStatus }`. Có thể tự động đổi mọi bản ghi cũ sang bản ghi mới không?

**Gợi ý:** Chưa thể kết luận. Cần biết `amount` đang tính theo đơn vị nào, đã có bao nhiêu loại tiền tệ và `paid = false` có thể bao gồm trạng thái nào. Chỉ sau khi xác nhận những quy tắc đó mới thiết kế được hàm chuyển đổi bảo toàn nghĩa; dữ liệu không thể suy ra phải được xử lý theo chính sách nghiệp vụ, không tự gán mặc định.

### Bài tập 2: Tranh chấp khi chia sẻ

Hai tiến trình đọc số lượng tồn kho bằng 10. Tiến trình A bán 2 sản phẩm, tiến trình B bán 3 sản phẩm. Cả hai dùng hàm bất biến để tạo bản ghi tồn kho mới rồi ghi vào cơ sở dữ liệu. Có chắc số tồn cuối là 5?

**Gợi ý:** Không. Nếu cả hai cùng dựa trên giá trị 10 và ghi đè, kết quả cuối có thể là 7 hoặc 8. Cần transaction, cập nhật nguyên tử hoặc kiểm tra phiên bản để phát hiện xung đột; sau đó áp dụng lại quy tắc trừ tồn kho trên trạng thái mới.

### Bài tập 3: Chọn bố trí dữ liệu

Một hệ thống có một triệu thực thể với 20 thuộc tính. Mỗi khung hình, chương trình cập nhật hai tọa độ từ hai vận tốc cho tất cả thực thể đang hoạt động. Nên thử hướng tối ưu nào?

**Gợi ý:** Sau khi đo xác định vòng lặp thực sự là nút thắt, hãy thử lưu `x`, `y`, `vx`, `vy` và cờ hoạt động ở dạng các mảng thành phần, cập nhật tuần tự và so sánh hiệu năng. Kiểm tra chi phí chuyển đổi dữ liệu, duy trì chỉ số, độ chính xác và số lần rẽ nhánh. Không cần chuyển mọi thuộc tính sang SoA chỉ để tối ưu phép tính này.

## 10. Ghi nhớ

Tư duy lấy dữ liệu làm trung tâm bắt đầu từ việc **biết dữ liệu có nghĩa gì, ai được thay đổi nó và chương trình thực sự truy cập phần nào của dữ liệu**. Với thay đổi mô hình, câu trả lời là hợp đồng và chuyển đổi phiên bản tường minh. Với chia sẻ dữ liệu, câu trả lời là kiểm soát quyền sở hữu, phép biến đổi dễ quan sát và cơ chế ghi an toàn. Với lượng dữ liệu lớn, câu trả lời đến từ đo đạc, chọn thuật toán, tổ chức dữ liệu hợp với mẫu truy cập và chỉ tối ưu nơi có nút thắt.

DOP, DOD, AoS, SoA, batch, SIMD và ECS là những công cụ có thể bổ sung cho nhau. Giá trị của chúng thể hiện ở **tính đúng đắn, khả năng bảo trì và kết quả đo được** trong bối cảnh cụ thể, không nằm ở việc áp dụng càng nhiều thuật ngữ càng tốt.

