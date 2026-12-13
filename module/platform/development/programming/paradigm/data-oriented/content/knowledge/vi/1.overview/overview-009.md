# Lợi ích, chi phí, giới hạn áp dụng và thứ tự tiếp cận kiến thức

## 1. Mục tiêu và phạm vi

**Data Oriented Programming (DOP)** đặt dữ liệu ở trung tâm thiết kế: mô tả dữ liệu và hợp đồng của nó một cách tường minh, tách phép xử lý khỏi cấu trúc lưu trữ khi có thể, đồng thời kiểm soát việc thay đổi trạng thái. Với những hệ thống nhạy cảm về hiệu năng, góc nhìn hướng dữ liệu còn mở rộng sang **cách bố trí dữ liệu trong bộ nhớ**, tính cục bộ truy cập, xử lý theo lô, Entity Component System (ECS) và SIMD.

Bài này giúp bạn:

1. Nhận diện lợi ích có thể kiểm chứng của cách tiếp cận hướng dữ liệu.
2. Dự trù chi phí thiết kế, chuyển đổi, vận hành và tối ưu bộ nhớ.
3. Biết khi nào nên dùng, dùng một phần hoặc chưa cần áp dụng.
4. Xây dựng thứ tự học từ tính đúng đắn và hợp đồng dữ liệu đến tối ưu hiệu năng dựa trên đo đạc.

Trong phạm vi module `DATA_ORIENTED_PROGRAMMING`, cần phân biệt hai trọng tâm thường cùng được gọi là “hướng dữ liệu”:

| Trọng tâm | Câu hỏi thiết kế | Kỹ thuật thường gặp | Tiêu chí thành công |
|---|---|---|---|
| **DOP ở mức mô hình và nghiệp vụ** | Dữ liệu có hình dạng gì, phép biến đổi nào được phép, trạng thái thay đổi ở đâu? | Hợp đồng/schema tường minh, hàm xử lý dữ liệu, biểu diễn dữ liệu đơn giản, hạn chế đột biến, tách I/O | Dễ hiểu, dễ thử nghiệm, dễ kiểm tra và tiến hóa |
| **Thiết kế hướng dữ liệu ở mức thực thi (Data-Oriented Design, DOD)** | Hệ thống đọc/ghi những trường nào, theo thứ tự nào, với tần suất bao nhiêu? | Array of Structures (AoS), Structure of Arrays (SoA), tính cục bộ cache, ECS, batch processing, SIMD | Độ trễ, thông lượng, bộ nhớ và chi phí phần cứng được cải thiện qua phép đo |

Hai trọng tâm có thể bổ trợ nhau nhưng **không đồng nghĩa**. Một hàm nghiệp vụ thuần có thể xử lý các bản ghi bình thường mà không cần SoA; ngược lại, một vòng lặp SoA hiệu năng cao có thể dùng phép cập nhật tại chỗ có kiểm soát, không hoàn toàn bất biến. Tính đúng đắn và hợp đồng của dữ liệu luôn cần được xác định trước khi chọn cách tối ưu biểu diễn.

## 2. Vì sao dữ liệu nên là điểm xuất phát?

Khi hành vi được phân tán vào nhiều đối tượng có trạng thái ẩn, việc trả lời “dữ liệu đầu vào nào tạo ra kết quả này?” có thể cần lần theo nhiều lời gọi và tác dụng phụ. Cách tiếp cận hướng dữ liệu đưa những thành phần quan trọng lên bề mặt:

```text
Đầu vào (dữ liệu + hợp đồng)
           |
           v
    Kiểm tra điều kiện
           |
           v
   Biến đổi / tính toán
           |
           v
Đầu ra (dữ liệu + hợp đồng)
           |
           v
  I/O và lưu trạng thái
```

Đây là **mô hình tổ chức tư duy**, không phải quy định rằng mọi xử lý phải có đúng năm bước. Chẳng hạn, với hệ thống đơn hàng, hàm tính tổng tiền có thể nhận dữ liệu đơn hàng và trả số tiền; phần lấy đơn hàng từ cơ sở dữ liệu và phần lưu kết quả nằm ở ranh giới riêng.

### Ví dụ: xác nhận đơn hàng bằng phép biến đổi rõ ràng

```typescript
type Item = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type Order = Readonly<{
  id: string;
  version: number;
  status: "draft" | "confirmed";
  items: readonly Item[];
}>;

// Phép tính thuần: cùng đầu vào hợp lệ -> cùng kết quả.
function totalCents(order: Order): number {
  return order.items.reduce(
    (sum, item) => sum + item.quantity * item.unitPriceCents,
    0
  );
}

// Trả một giá trị mới; không sửa order đã nhận.
function confirm(order: Order): Order {
  if (order.status !== "draft") {
    throw new Error("Đơn hàng không ở trạng thái nháp");
  }
  return {
    ...order,
    status: "confirmed",
    version: order.version + 1,
  };
}

interface OrderRepository {
  get(id: string): Promise<Order>;
  saveIfVersionMatches(
    next: Order,
    expectedVersion: number
  ): Promise<void>;
}

// I/O tập trung ở ranh giới ứng dụng.
async function confirmAndSave(
  id: string,
  repository: OrderRepository
): Promise<number> {
  const current = await repository.get(id);
  const next = confirm(current);
  await repository.saveIfVersionMatches(next, current.version);
  return totalCents(next);
}
```

Có thể kiểm tra riêng `totalCents` và `confirm` bằng đầu vào cố định, không cần khởi động cơ sở dữ liệu. `saveIfVersionMatches` phải thực hiện phép kiểm tra phiên bản và cập nhật **nguyên tử** để tránh ghi đè khi có hai tác vụ xác nhận cùng một đơn. Khả năng kiểm soát cạnh tranh đến từ giao thức lưu trữ đúng, không tự xuất hiện chỉ vì sử dụng dữ liệu bất biến.

Ví dụ được giản lược để minh họa ranh giới. Trong sản phẩm thực tế, đầu vào cần được xác thực: số lượng là số nguyên dương, đơn giá và tổng tiền biểu diễn chính xác trong đơn vị nhỏ nhất (ví dụ cent), phiên bản hợp lệ, và tổng không vượt giới hạn số nguyên an toàn của JavaScript. `Readonly` trong TypeScript chủ yếu kiểm tra **lúc biên dịch**, không tự đóng băng mọi đối tượng ở thời điểm chạy.

## 3. Lợi ích và điều kiện để lợi ích xuất hiện

| Lợi ích | Cơ chế tạo ra lợi ích | Dấu hiệu có thể kiểm chứng |
|---|---|---|
| **Dễ hiểu và truy vết** | Đầu vào, đầu ra, quy tắc biến đổi và tác dụng phụ được chỉ rõ | Người khác xác định được nơi kiểm tra dữ liệu và nơi ghi trạng thái mà không lần theo nhiều đối tượng |
| **Dễ kiểm thử** | Hàm xử lý ít phụ thuộc môi trường; cùng đầu vào dẫn tới cùng kết quả | Kiểm thử đơn vị không cần mạng, thời gian thực hay cơ sở dữ liệu; dễ tạo ca biên |
| **Kiểm soát thay đổi trạng thái** | Ưu tiên tạo giá trị mới hoặc gom vùng đột biến về ranh giới rõ ràng | Giảm trường hợp một hàm vô tình sửa dữ liệu mà hàm khác đang dùng |
| **Dễ trao đổi và tích hợp** | Dữ liệu có hợp đồng rõ, dễ tuần tự hóa, ghi log có chọn lọc và truyền qua API | Hợp đồng đọc được, có xác thực và cách xử lý phiên bản |
| **Tái sử dụng phép biến đổi** | Quy tắc nghiệp vụ phụ thuộc dạng dữ liệu công khai thay vì trạng thái riêng của từng lớp | Dùng lại xử lý cho API, batch job hoặc công cụ kiểm thử |
| **Thuận lợi cho song song hóa có kiểm soát** | Những phép biến đổi độc lập có thể được phân chia mà ít chia sẻ trạng thái ghi | Các tác vụ không tranh chấp cùng bản ghi; kết quả khi kết hợp vẫn đúng |
| **Tiềm năng tối ưu hiệu năng** | Bố trí trường thường dùng gần nhau; giảm truy cập rải rác và xử lý nhiều phần tử mỗi lượt | Đo được cải thiện thông lượng/độ trễ hoặc giảm cache miss, cấp phát, bộ nhớ |

**Lợi ích là hệ quả có điều kiện.** Ví dụ, đưa tất cả thuộc tính vào một bản đồ khóa–giá trị không có schema có thể làm giảm số lớp nhưng lại tăng lỗi dữ liệu. Tương tự, chuyển từ AoS sang SoA không tự động nhanh hơn: nếu mỗi lần xử lý luôn cần toàn bộ thuộc tính của một bản ghi, AoS có thể phù hợp hơn.

### Ba góc nhìn khác nhau khi đánh giá

- **Tính đúng đắn:** phép biến đổi có bảo toàn bất biến nghiệp vụ không? Hợp đồng có phát hiện dữ liệu không hợp lệ ở biên không?
- **Khả năng bảo trì:** thay đổi yêu cầu có khiến nhiều phần của hệ thống cùng phải chỉnh sửa không? Thử nghiệm có còn đơn giản không?
- **Hiệu năng:** trên khối lượng dữ liệu và phần cứng đại diện, thời gian CPU, số lần cấp phát, mức dùng bộ nhớ và độ trễ thực tế có cải thiện không?

Không nên lấy một chỉ số làm đại diện cho cả ba. Mã dễ kiểm thử chưa chắc nhanh hơn; mã nhanh hơn trong benchmark nhỏ chưa chắc làm giảm độ trễ toàn hệ thống.

## 4. Chi phí và đánh đổi cần dự trù

### 4.1. Chi phí biểu diễn dữ liệu và hợp đồng

Kiểu dữ liệu, schema, xác thực ở biên và chính sách phiên bản tạo thêm công việc ban đầu. Khi một trường thay đổi ý nghĩa, cần kiểm tra nơi đọc/ghi dữ liệu cũ, quy tắc tương thích ngược và dữ liệu tồn tại lâu dài. Tuy nhiên, đây cũng là cách làm lộ ra chi phí tích hợp vốn thường bị che giấu trong mã.

Một biểu diễn quá tổng quát như `Record<string, unknown>` ở mọi tầng khiến việc sửa đổi ban đầu có vẻ nhanh nhưng làm mất gợi ý kiểu và chuyển lỗi sang thời điểm chạy. Chọn cấu trúc đơn giản **và** đủ chặt chẽ: dùng kiểu/schema chuyên biệt tại biên quan trọng; chỉ dùng bản đồ động ở nơi dữ liệu thực sự linh hoạt.

### 4.2. Chi phí tạo bản sao và quản lý vòng đời

Nếu mỗi phép biến đổi đều sao chép toàn bộ tập dữ liệu gồm `n` phần tử, chi phí bộ nhớ và thời gian có thể tăng theo `O(n)` cho mỗi lần sao chép. Khi thực hiện lặp lại, lượng cấp phát và áp lực bộ thu gom rác có thể lớn. Một số cách hạn chế:

- Chỉ sao chép phần cần thay đổi; sử dụng chia sẻ cấu trúc (structural sharing) hoặc cấu trúc dữ liệu bền vững (persistent data structures) khi phù hợp.
- Gom biến đổi thành lô, tránh tạo nhiều đối tượng trung gian ngắn hạn trên đường xử lý nóng.
- Cho phép vùng cập nhật tại chỗ có phạm vi sở hữu rõ ràng nếu đo đạc chứng minh cần thiết.

**Hạn chế đột biến** là một công cụ quản lý độ phức tạp, không phải yêu cầu sao chép mù quáng mọi phần tử.

### 4.3. Chi phí tối ưu bố trí bộ nhớ

Chuyển từ các đối tượng đa năng sang mảng theo cột, bộ đệm liên tục hoặc ECS thường đòi hỏi:

- Thiết kế lại cách thêm, xóa, tìm và liên kết phần tử; quản lý chỉ số hoặc định danh ổn định.
- Viết lớp chuyển đổi ở đầu vào/đầu ra; xử lý dữ liệu thưa, trường tùy chọn và phiên bản.
- Kiểm soát đồng bộ giữa các mảng; bảo đảm tất cả cột tương ứng cùng một thực thể.
- Tăng công sức debug vì dữ liệu không còn được quan sát như một đối tượng độc lập.

Chi phí này thường chỉ đáng trả khi phần mã xử lý đủ nhiều dữ liệu và lặp lại đủ thường xuyên.

### 4.4. Chi phí tổ chức và chuyển đổi

Nhóm phát triển cần thống nhất cách đặt tên dữ liệu, hợp đồng giữa các module, quy tắc sở hữu trạng thái và cách đo hiệu năng. Chuyển đổi toàn bộ một hệ thống hoạt động ổn định có thể tạo rủi ro hồi quy, thay đổi dữ liệu lưu trữ và phát sinh giai đoạn hai mô hình cùng tồn tại. Chiến lược thực tế là chuyển đổi **một luồng xử lý có ranh giới rõ**, kiểm thử và đo trước khi mở rộng.

| Chi phí/rủi ro | Tình huống dễ gặp | Biện pháp |
|---|---|---|
| Boilerplate khi chuyển dữ liệu giữa lớp | Nhiều mô hình API, nghiệp vụ, lưu trữ có ý nghĩa gần nhau | Chỉ chuyển ở ranh giới thật sự khác hợp đồng; tránh tạo DTO trùng lặp không có mục đích |
| Bản sao và cấp phát lớn | Biến đổi bất biến trên tập dữ liệu lớn với tần suất cao | Chia sẻ cấu trúc, xử lý theo lô, giới hạn vùng đột biến |
| Sai lệch dữ liệu giữa các cột | SoA/ECS thêm, xóa hoặc sắp xếp không đồng bộ | Gói thao tác thành API nhất quán; kiểm tra bất biến của chỉ số và độ dài |
| Khó tương thích phiên bản | Sự kiện, API hoặc bản ghi lưu lâu thay đổi schema | Xác thực, versioning, migration, kiểm thử dữ liệu cũ |
| Tối ưu nhầm nút thắt | Chỉnh layout CPU trong khi phần lớn độ trễ ở mạng hoặc DB | Profile hệ thống trước, đo lại sau từng thay đổi |
| Khó đọc do trừu tượng hóa quá sớm | Lớp xử lý tổng quát hoặc ECS cho bài toán nhỏ | Bắt đầu với cấu trúc và hàm cụ thể; chỉ tổng quát hóa khi có nhu cầu lặp lại |

## 5. Giới hạn áp dụng: chọn đúng phần của cách tiếp cận

### 5.1. Những trường hợp thường phù hợp

**DOP ở mức nghiệp vụ** hữu ích khi dữ liệu thường đi qua nhiều ranh giới: API, hàng đợi, hệ thống lưu trữ, batch job; hoặc khi quy tắc chuyển đổi cần kiểm thử độc lập. Ví dụ: xác thực đơn hàng, tính giá, xử lý tệp cấu hình, chuẩn hóa dữ liệu, quản lý sự kiện và đồng bộ trạng thái.

**DOD ở mức bộ nhớ** đáng cân nhắc khi hệ thống duyệt tập dữ liệu lớn lặp đi lặp lại và truy cập một tập trường có quy luật, chẳng hạn mô phỏng, đồ họa, game engine, xử lý tín hiệu, phân tích số liệu theo cột hoặc bộ xử lý luồng có thông lượng cao. Kết quả phụ thuộc đặc tính workload, ngôn ngữ, runtime và phần cứng.

### 5.2. Những trường hợp nên áp dụng có chọn lọc

| Bối cảnh | Hướng ưu tiên | Vì sao |
|---|---|---|
| Dịch vụ CRUD nhỏ, nghiệp vụ đơn giản | Kiểu và xác thực dữ liệu rõ ràng; tách I/O ở mức vừa đủ | Dễ bảo trì quan trọng hơn kiến trúc tổng quát |
| Dịch vụ bị giới hạn bởi truy vấn DB hoặc độ trễ mạng | Giảm số truy vấn, tối ưu chỉ mục, cache và giao thức | Sắp xếp lại dữ liệu trong RAM có thể ít tác động đến thời gian đầu cuối |
| Giao diện nhiều sự kiện và trạng thái tương tác | Mô hình cập nhật trạng thái rõ ràng; chỉ bất biến ở phần mang lại giá trị | Có thể vẫn cần đối tượng trạng thái hoặc cơ chế quan sát thay đổi của framework |
| Bộ xử lý thời gian thực, giới hạn cấp phát | Kiểm soát vòng đời bộ nhớ, ownership và vùng đột biến | Sao chép bất biến thường xuyên có thể làm tăng jitter hoặc độ trễ |
| Mô phỏng hàng trăm nghìn thực thể cùng được cập nhật | Profile rồi thử SoA, batch, ECS nếu truy vấn theo component phù hợp | Dữ liệu thường được xử lý theo nhóm trường hơn là từng đối tượng độc lập |
| Dữ liệu thưa, liên kết phức tạp, cập nhật từng bản ghi | So sánh map, index, graph, AoS hoặc cấu trúc lai | SoA thuần có thể khiến thao tác ngẫu nhiên và cập nhật quan hệ tốn kém |

Không cần thay mọi lớp bằng bản ghi dữ liệu hay đưa mọi hệ thống vào ECS. Đối tượng có thể tiếp tục biểu diễn tài nguyên, thiết bị, phiên kết nối và ranh giới có vòng đời phức tạp. Dữ liệu bất biến và dữ liệu thay đổi có chủ đích có thể cùng tồn tại nếu hợp đồng sở hữu rõ ràng.

### 5.3. Ranh giới kỹ thuật quan trọng

1. **Bất biến không giải quyết tự động cạnh tranh phân tán.** Hai tiến trình có thể tạo hai giá trị hợp lệ từ cùng phiên bản cũ. Cần transaction, compare-and-swap, khóa hoặc giao thức xung đột tùy tình huống.
2. **Schema không thay thế xác thực dữ liệu lúc chạy.** Kiểu tĩnh, dữ liệu JSON, bản ghi cũ và thông điệp bên ngoài có mức tin cậy khác nhau.
3. **Tính cục bộ bộ nhớ không đảm bảo tăng tốc.** Đặc tính cache, cách truy cập, căn chỉnh, vector hóa và tối ưu compiler/runtime đều ảnh hưởng kết quả.
4. **SIMD và song song hóa có điều kiện.** Cần dữ liệu phù hợp, ít phụ thuộc giữa các phần tử và chi phí tổ chức nhỏ hơn phần việc tiết kiệm được.
5. **ECS là kiến trúc có chi phí.** Nó phát huy khi nhiều thực thể có tập component và hệ thống xử lý đồng dạng; không phải mặc định tốt hơn mô hình đối tượng.
6. **Độ đơn giản có tính bối cảnh.** Một biểu diễn lý tưởng cho tính toán theo cột có thể bất tiện cho API cần đọc cả bản ghi; có thể cần các biểu diễn khác nhau ở từng tầng.

## 6. Từ mô hình dữ liệu đến bố trí bộ nhớ

Xét cập nhật vị trí của nhiều phần tử theo vận tốc. Hai cách biểu diễn phổ biến:

**Array of Structures (AoS):** mỗi phần tử giữ các trường của nó ở gần nhau về mặt logic.

```typescript
type Particle = { x: number; y: number; vx: number; vy: number };
const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 5, y: 4, vx: -1, vy: 0 },
];

for (const p of particles) {
  p.x += p.vx;
  p.y += p.vy;
}
```

**Structure of Arrays (SoA):** dữ liệu tách thành các cột cho cùng một tập phần tử.

```typescript
const x = new Float32Array([0, 5]);
const y = new Float32Array([0, 4]);
const vx = new Float32Array([1, -1]);
const vy = new Float32Array([2, 0]);

for (let i = 0; i < x.length; i++) {
  x[i] += vx[i];
  y[i] += vy[i];
}
```

Ở SoA, nếu chỉ cần xử lý `x` và `vx`, chương trình có thể đọc hai cột liên tiếp mà không cần tải những trường không liên quan; điều này **có thể** tạo thuận lợi cho cache và vector hóa. Nhưng SoA cũng làm tăng việc duy trì quan hệ “phần tử thứ `i`” giữa các mảng, và nếu một phép xử lý luôn cần tất cả trường của từng phần tử thì chênh lệch có thể nhỏ hoặc ngược chiều.

Ví dụ trên cũng chỉ ra một đánh đổi quan trọng: vòng lặp cập nhật trực tiếp các mảng có thể thích hợp trong vùng xử lý nóng đã được cô lập. Hệ thống vẫn có thể dùng dữ liệu đầu vào được xác thực và API đầu ra rõ ràng ở bên ngoài vùng này. Trong JavaScript/TypeScript, `Float32Array` có độ chính xác 32-bit, khác `number` thông thường; cần kiểm tra dung sai số học và yêu cầu chính xác trước khi đổi biểu diễn.

### ECS, batch và SIMD đứng ở đâu?

- **Batch processing:** gom các phần tử có phép xử lý giống nhau, giảm overhead gọi hàm hoặc chuyển ngữ cảnh, thuận lợi cho truy cập tuần tự.
- **ECS:** tách định danh thực thể, dữ liệu component và các system xử lý; hữu ích khi system cần duyệt nhanh các thực thể có một tổ hợp component cụ thể.
- **SIMD:** thực hiện một phép toán trên nhiều phần tử mỗi lệnh ở mức máy; phụ thuộc vào công cụ, dữ liệu và khả năng vector hóa thực tế.

Thứ tự hợp lý là **xác định thao tác → đo nút thắt → chọn layout → xử lý theo lô → cân nhắc ECS/SIMD**. Không cần học hoặc áp dụng đồng thời tất cả.

## 7. Thứ tự tiếp cận kiến thức

Hành trình học nên đi từ **mô hình dữ liệu đúng** đến **đo đạc**, rồi mới tới các cấu trúc tối ưu phần cứng. Mỗi chặng có một sản phẩm cụ thể để kiểm tra.

| Chặng | Nội dung trọng tâm | Bài thực hành và dấu hiệu đạt |
|---|---|---|
| **1. Nhận diện dữ liệu và trạng thái** | Phân biệt dữ liệu đầu vào, trạng thái lưu trữ, phép xử lý và tác dụng phụ | Vẽ luồng dữ liệu của một tính năng; chỉ rõ nơi đọc/ghi DB, file, network |
| **2. Thiết kế hợp đồng** | Cấu trúc dữ liệu, ràng buộc, giá trị thiếu, lỗi, schema và xác thực ở biên | Định nghĩa `Order`/`Item`; tạo ca kiểm thử cho số lượng âm, trạng thái sai, trường bị thiếu |
| **3. Tách dữ liệu khỏi xử lý** | Hàm thuần, đầu vào/đầu ra tường minh, giảm phụ thuộc vào biến toàn cục | Đưa phép tính tổng và xác nhận đơn hàng ra khỏi lớp chứa I/O; kiểm thử độc lập |
| **4. Quản lý thay đổi** | Giá trị bất biến, sao chép có chọn lọc, ownership, vùng đột biến có kiểm soát | Chứng minh hàm không làm thay đổi đầu vào; chỉ rõ chỗ cần cập nhật tại chỗ |
| **5. Dữ liệu đi qua ranh giới** | Serialization, API, persistence, schema evolution, versioning, backward compatibility | Đọc dữ liệu phiên bản cũ, chuyển sang dạng mới và kiểm tra kết quả |
| **6. Phép biến đổi trên tập dữ liệu** | Map, filter, reduce, truy vấn, xử lý theo lô; đánh giá độ phức tạp | Xây pipeline biến đổi có test và số đo thời gian/bộ nhớ ban đầu |
| **7. Hiểu mô hình thực thi** | Cache, locality, allocations, GC, AoS/SoA, kiểu dữ liệu liên tục | So sánh hai layout trên workload tương đương; ghi kết quả có bối cảnh |
| **8. Kỹ thuật nâng cao có điều kiện** | ECS, SIMD, đồng thời, phân hoạch dữ liệu; đo và đánh giá đánh đổi | Chọn một nút thắt đã đo được, thử tối ưu và kiểm tra tính đúng đắn sau thay đổi |

Các chặng là **thứ tự ưu tiên**, không phải điều kiện cứng để bắt đầu mọi dự án. Chẳng hạn người viết game engine có thể tìm hiểu layout sớm hơn, nhưng vẫn cần hiểu dữ liệu, tính đúng đắn và phương pháp đo.

### Gợi ý ba bài tập tăng dần

**Bài tập A — Tách logic nghiệp vụ:** xây hàm nhận một giỏ hàng và chính sách giảm giá, trả kết quả tính tiền mà không chạm vào DB. Viết kiểm thử cho giỏ rỗng, số lượng không hợp lệ, quy tắc làm tròn và kết quả nhất quán giữa các lần gọi. **Đạt** khi dữ liệu vào/ra và bất biến nghiệp vụ được mô tả rõ.

**Bài tập B — Tiến hóa schema:** giả sử bản ghi v1 chỉ có `totalCents`, bản ghi v2 tách `subtotalCents` và `discountCents`. Thiết kế bộ đọc dữ liệu cũ, quy tắc mặc định hợp lệ, cách ghi v2 và test tương thích. **Đạt** khi dữ liệu cũ vẫn được đọc đúng và không mất ý nghĩa nghiệp vụ.

**Bài tập C — Đo bố trí bộ nhớ:** cập nhật vị trí một tập phần tử lớn bằng hai phương án AoS và SoA. Dùng cùng đầu vào, cùng thuật toán, kiểm tra sai số và chạy nhiều lần sau khi khởi động ổn định. Ghi ít nhất độ trễ, thông lượng, cấp phát/bộ nhớ; thử thêm trường hợp chỉ đọc một hoặc đọc tất cả các trường. **Đạt** khi kết luận nêu được workload và dữ liệu đo; có thể kết luận giữ nguyên AoS nếu SoA không tốt hơn.

## 8. Quy trình ra quyết định khi áp dụng vào dự án

Trước mỗi thay đổi kiến trúc, hãy trả lời lần lượt:

1. **Vấn đề thật là gì?** Khó kiểm thử, thay đổi nghiệp vụ dễ gây lỗi, trạng thái khó theo dõi, hay tốc độ xử lý không đạt yêu cầu?
2. **Dữ liệu và bất biến ở đâu?** Những giá trị nào phải hợp lệ; ai sở hữu quyền sửa; có tác vụ I/O hoặc cạnh tranh nào?
3. **Điểm can thiệp nhỏ nhất là gì?** Có thể bắt đầu bằng một hàm thuần, một schema biên, một batch job hoặc một vòng lặp nóng được cô lập không?
4. **Tiêu chí đạt là gì?** Chẳng hạn số lỗi hồi quy, thời gian viết test, p95 latency, thông lượng, lượng cấp phát hoặc bộ nhớ đỉnh. Thiết lập giá trị ban đầu trước khi sửa.
5. **Đánh đổi có chấp nhận được không?** So sánh độ phức tạp, chi phí chuyển đổi, khả năng đọc hiểu, tính chính xác và số đo mới.

Nếu mục tiêu là **dễ bảo trì**, ưu tiên hợp đồng và ranh giới xử lý rõ ràng. Nếu mục tiêu là **hiệu năng**, đo xem CPU, bộ nhớ, I/O hay đồng bộ đang chiếm chi phí; chỉ áp dụng layout, batch hoặc SIMD khi có căn cứ. Trong cả hai trường hợp, triển khai từng phần và giữ một bộ kiểm thử hành vi để so sánh trước/sau.

### Cách đo mà không tự đánh lừa

- Dùng dữ liệu đại diện cho quy mô, phân bố và kiểu truy cập của sản phẩm; kết quả với 100 phần tử không nhất thiết phản ánh một triệu phần tử.
- So sánh các phương án có **cùng kết quả**; kiểm tra sai số số thực khi đổi `number` sang `Float32Array`.
- Tránh đưa chi phí sinh dữ liệu kiểm thử vào chỉ số của một phương án nhưng không tính ở phương án kia.
- Đo nhiều lần, xem phân bố và thời gian khởi động của runtime; ghi môi trường phần cứng, runtime, đầu vào và cách đo.
- Đánh giá cả **end-to-end**: một vòng lặp nhanh hơn không giúp nhiều nếu tổng thời gian chủ yếu dành cho mạng hoặc cơ sở dữ liệu.

## 9. Các hiểu lầm thường gặp

| Nhận định dễ mắc | Cách hiểu chính xác hơn |
|---|---|
| “DOP nghĩa là không dùng class.” | Trọng tâm là biểu diễn và xử lý dữ liệu minh bạch. Class vẫn có ích cho ranh giới, tài nguyên và vòng đời cụ thể. |
| “Mọi dữ liệu phải bất biến.” | Bất biến giúp giảm lỗi chia sẻ trạng thái; đột biến có kiểm soát có thể cần cho thuật toán hiệu năng cao hoặc thiết bị có giới hạn. |
| “Dùng JSON/map là đã hướng dữ liệu.” | Dữ liệu còn cần hợp đồng, quy tắc xác thực, phép biến đổi rõ và chính sách tiến hóa. |
| “SoA, ECS hay SIMD luôn tăng tốc.” | Hiệu quả phụ thuộc workload, cách truy cập, runtime và phần cứng; cần đo sau khi đảm bảo kết quả đúng. |
| “Càng nhiều lớp trừu tượng dữ liệu càng tốt.” | Một cấu trúc đơn giản, có tên và hợp đồng tốt thường dễ hiểu hơn hệ thống adapter và generic dư thừa. |
| “Mọi module phải chuyển đổi cùng lúc.” | Chuyển đổi tăng dần theo luồng dữ liệu hoặc nút thắt cụ thể thường dễ kiểm soát hơn. |

## 10. Checklist tự đánh giá

Trước khi coi một phần hệ thống đã áp dụng tư duy hướng dữ liệu hiệu quả, hãy kiểm tra:

- [ ] Hình dạng dữ liệu, các trạng thái hợp lệ và quy tắc chuyển đổi được mô tả rõ.
- [ ] Nguồn dữ liệu không tin cậy được xác thực tại ranh giới phù hợp.
- [ ] Quy tắc tính toán chính có thể kiểm thử mà không bắt buộc khởi động I/O.
- [ ] Ai được sửa dữ liệu và khi nào cần ghi/lưu đã được xác định.
- [ ] Tranh chấp cập nhật và phiên bản dữ liệu có cơ chế xử lý nếu bài toán cần.
- [ ] Thay đổi layout hoặc cấu trúc xử lý có lý do và kết quả đo phù hợp.
- [ ] Lợi ích thu được tương xứng với chi phí bảo trì, tích hợp và chuyển đổi.

**Kết luận:** Hướng dữ liệu trước hết giúp ta **nhìn thấy hợp đồng, luồng biến đổi và quyền thay đổi trạng thái**. Khi cần hiệu năng, cùng tư duy quan sát dữ liệu mở đường cho việc lựa chọn layout, tính cục bộ, xử lý theo lô và SIMD. Hãy học và áp dụng theo thứ tự: **hiểu dữ liệu → làm đúng → tách xử lý → kiểm soát thay đổi → đo thực tế → tối ưu có mục tiêu**.
