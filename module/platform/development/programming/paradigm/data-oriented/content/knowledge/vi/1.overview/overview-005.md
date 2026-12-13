# Phân biệt Data-Oriented Programming và Data-Oriented Design

Trong chủ đề **Tổng quan** của **Data-Oriented Programming (DOP)**, hai thuật ngữ *Data-Oriented Programming* và *Data-Oriented Design (DOD)* rất dễ bị dùng thay cho nhau. Chúng có chung một điểm xuất phát: **đặt dữ liệu và cách sử dụng dữ liệu vào trung tâm quyết định thiết kế**. Tuy nhiên, hai thuật ngữ thường hướng sự chú ý vào những câu hỏi khác nhau:

- **Data-Oriented Programming:** Làm thế nào biểu diễn dữ liệu rõ ràng, kiểm soát thay đổi trạng thái và tổ chức các phép biến đổi để chương trình dễ hiểu, dễ kiểm thử, dễ mở rộng?
- **Data-Oriented Design:** Dữ liệu đang nằm ở đâu trong bộ nhớ, được truy cập theo mẫu nào và phải tổ chức lại ra sao để xử lý hiệu quả trên phần cứng thực tế?

Đây là **hai góc nhìn có thể kết hợp**, không phải hai trường phái loại trừ lẫn nhau. Một hệ thống có thể áp dụng DOP ở ranh giới nghiệp vụ và DOD ở đoạn xử lý dữ liệu lớn, nhạy cảm với hiệu năng.

## 1. Data-Oriented Programming: thiết kế chương trình quanh dữ liệu

DOP nhấn mạnh việc mô tả **dữ liệu là gì** và **hàm nào biến đổi dữ liệu**. Thay vì gắn mọi hành vi vào các đối tượng có trạng thái ẩn, ta có thể sử dụng bản ghi, danh sách, ánh xạ hoặc cấu trúc dữ liệu thông thường, kèm các hàm xử lý tách biệt.

Những nguyên tắc thường gặp trong cách hiểu DOP chú trọng tính đơn giản và khả năng bảo trì:

1. **Tách dữ liệu khỏi mã xử lý:** dữ liệu có thể được đọc, truyền, kiểm tra và chuyển đổi mà không cần gọi phương thức của chính nó.
2. **Biểu diễn hợp đồng dữ liệu rõ ràng:** xác định trường bắt buộc, kiểu dữ liệu, điều kiện hợp lệ và quy tắc tương thích ở ranh giới hệ thống. Hợp đồng có thể được thể hiện bằng kiểu tĩnh, schema hoặc kiểm tra lúc chạy.
3. **Hạn chế trạng thái biến đổi chia sẻ:** ưu tiên các phép biến đổi tạo kết quả mới khi điều này giúp suy luận và kiểm thử dễ hơn. Không phải toàn bộ chương trình đều phải bất biến.
4. **Dùng cách biểu diễn dữ liệu phù hợp với nhu cầu:** các cấu trúc thông dụng như record, list, map giúp dễ tuần tự hóa và tích hợp; kiểu dữ liệu chuyên biệt vẫn hữu ích khi cần bảo đảm bất biến và ngữ nghĩa miền nghiệp vụ.

Trong một số tài liệu, đặc biệt cách tiếp cận của Yehonathan Sharvit, **DOP** được mô tả cụ thể hơn qua bốn nguyên tắc: tách mã khỏi dữ liệu; dùng cấu trúc dữ liệu tổng quát; giữ dữ liệu bất biến; và tách schema khỏi biểu diễn dữ liệu. Ở đây, thuật ngữ được dùng theo **nghĩa rộng về tổ chức chương trình**, vì cách dùng trong cộng đồng không hoàn toàn thống nhất.

### Ví dụ: cập nhật vị trí một thực thể

```ts
type Position = Readonly<{ x: number; y: number }>;
type Velocity = Readonly<{ x: number; y: number }>;

type Actor = Readonly<{
  id: string;
  position: Position;
  velocity: Velocity;
}>;

function move(actor: Actor, deltaSeconds: number): Actor {
  return {
    ...actor,
    position: {
      x: actor.position.x + actor.velocity.x * deltaSeconds,
      y: actor.position.y + actor.velocity.y * deltaSeconds,
    },
  };
}

const actors: Actor[] = [
  { id: "a-1", position: { x: 10, y: 20 }, velocity: { x: 2, y: -1 } },
];
const nextActors = actors.map((actor) => move(actor, 0.016));
```

Trong ví dụ trên:

- **Hợp đồng dữ liệu** nằm trong các kiểu `Actor`, `Position` và `Velocity`.
- `move` nhận dữ liệu đầu vào và trả về dữ liệu đầu ra; kết quả không phụ thuộc trạng thái toàn cục.
- Bản ghi đầu vào không bị thay đổi; việc kiểm thử chỉ cần cung cấp dữ liệu và đối chiếu kết quả.
- `map` tạo mảng mới và `move` tạo các đối tượng mới, nên cách viết này **không mặc nhiên tối ưu bộ nhớ hay tốc độ** nếu phải cập nhật hàng triệu thực thể ở mỗi khung hình.

Điểm mạnh của ví dụ là **tính rõ ràng của phép biến đổi**. Nó chưa trả lời câu hỏi các trường `x`, `y`, `velocity` được đặt trong bộ nhớ ra sao.

## 2. Data-Oriented Design: thiết kế quanh mẫu truy cập dữ liệu

DOD bắt đầu bằng **khối lượng công việc và cách CPU truy cập dữ liệu**. Tư duy này phổ biến trong game engine, mô phỏng, đồ họa, xử lý tín hiệu, hệ thống thời gian thực và các tác vụ tính toán trên tập dữ liệu lớn.

Các câu hỏi điển hình của DOD là:

- Mỗi vòng lặp thật sự đọc và ghi những trường nào?
- Dữ liệu thường được xử lý **từng bản ghi** hay **hàng loạt theo một vài trường**?
- Các phần tử dùng cùng nhau có ở gần nhau trong bộ nhớ, giúp tăng **tính cục bộ (locality)** và hiệu quả cache hay không?
- Có thể giảm truy cập gián tiếp, cấp phát, tạo rác và bỏ qua dữ liệu không cần thiết không?
- Công việc có thể chia thành các lô đồng nhất, thuận lợi cho vector hóa hoặc **SIMD** (*Single Instruction, Multiple Data*) không?

DOD không đồng nghĩa với một cấu trúc duy nhất. **Array of Structures (AoS)**, **Structure of Arrays (SoA)**, các khối dữ liệu đóng gói theo lô, và **Entity Component System (ECS)** là những kỹ thuật có thể phù hợp tùy mẫu truy cập.

### AoS và SoA có gì khác nhau?

Giả sử cần cập nhật vị trí của rất nhiều thực thể:

```text
AoS (Array of Structures):
[
  { x, y, vx, vy, name, color },
  { x, y, vx, vy, name, color },
  { x, y, vx, vy, name, color },
  ...
]

SoA (Structure of Arrays):
x:     [x0,  x1,  x2,  ...]
y:     [y0,  y1,  y2,  ...]
vx:    [vx0, vx1, vx2, ...]
vy:    [vy0, vy1, vy2, ...]
name:  [...]
color: [...]
```

Nếu vòng lặp chỉ cần `x`, `y`, `vx`, `vy`, cách bố trí SoA có thể giúp đọc liên tiếp dữ liệu cần thiết, tránh kéo theo nhiều trường ít sử dụng. Ngược lại, nếu công việc thường dùng **toàn bộ thông tin của một thực thể**, AoS hoặc cách bố trí kết hợp có thể phù hợp hơn. Kết quả thực tế còn phụ thuộc ngôn ngữ, runtime, phần cứng và kích thước dữ liệu.

### Ví dụ: cập nhật theo lô với typed array

```ts
type MotionBuffers = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advance(buffers: MotionBuffers, deltaSeconds: number): void {
  const { x, y, vx, vy } = buffers;
  if (x.length !== y.length || x.length !== vx.length || x.length !== vy.length) {
    throw new Error("Các mảng thành phần phải có cùng số phần tử");
  }

  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaSeconds;
    y[i] += vy[i] * deltaSeconds;
  }
}

const count = 100_000;
const motion: MotionBuffers = {
  x: new Float32Array(count),
  y: new Float32Array(count),
  vx: new Float32Array(count),
  vy: new Float32Array(count),
};

// Sau khi nạp giá trị ban đầu cho các mảng:
advance(motion, 0.016);
```

Ở đây, các giá trị số của từng thành phần được chứa trong mảng liên tiếp; vòng lặp cập nhật trực tiếp dữ liệu đã cấp phát và không tạo đối tượng mới cho mỗi phần tử. Đổi lại, người lập trình phải bảo đảm **cùng chỉ số biểu thị cùng một thực thể**, độ dài các mảng thống nhất và quy tắc sở hữu bộ đệm rõ ràng.

**Lưu ý:** ví dụ sử dụng `Float32Array` cho bố trí dữ liệu, **không chứng minh JavaScript tự động thực thi SIMD**. Có sử dụng SIMD thực tế hay không phụ thuộc trình biên dịch/JIT, nền tảng và mã được tối ưu. SoA cũng không bảo đảm luôn nhanh hơn AoS; cần đo trên khối lượng công việc cụ thể.

## 3. So sánh trực tiếp

| Khía cạnh | Data-Oriented Programming (DOP) | Data-Oriented Design (DOD) |
|---|---|---|
| Câu hỏi trung tâm | Biểu diễn và biến đổi dữ liệu thế nào cho rõ ràng, dễ kiểm soát? | Bố trí và truy cập dữ liệu thế nào cho xử lý hiệu quả? |
| Trọng tâm | Hợp đồng, phép biến đổi, trạng thái, ranh giới thành phần | Bố trí bộ nhớ, cache locality, mẫu truy cập, thông lượng |
| Đơn vị suy nghĩ | Record, collection, schema, hàm xử lý | Bộ đệm, mảng thành phần, chunk, lô xử lý |
| Kỹ thuật thường thấy | Tách dữ liệu/hàm, dữ liệu bất biến khi phù hợp, hàm thuần, kiểm tra schema | AoS/SoA, phân tách hot/cold data, batching, ECS, vectorization/SIMD |
| Thay đổi dữ liệu | Thường hạn chế mutation chia sẻ để dễ suy luận | Có thể cập nhật tại chỗ có kiểm soát để tránh cấp phát và sao chép |
| Đánh giá kết quả | Dễ đọc, dễ kiểm thử, rõ hợp đồng, ít lỗi trạng thái | Độ trễ, thông lượng, cache miss, cấp phát, mức dùng bộ nhớ |
| Rủi ro nếu áp dụng máy móc | Sao chép dữ liệu quá nhiều; cấu trúc quá tổng quát làm mất bất biến miền | Tăng độ phức tạp; ràng buộc chỉ số/bộ đệm; tối ưu sớm khiến mã khó bảo trì |

Phần giao nhau đáng chú ý là **phân tách dữ liệu và cách xử lý**. Trong DOP, việc này chủ yếu làm luồng dữ liệu minh bạch; trong DOD, nó còn mở đường cho việc tổ chức lại dữ liệu theo các phép tính thực tế. Song DOD có thể dùng mutation và lưu trữ chuyên biệt; DOP có thể dùng đối tượng bất biến và cấu trúc tổng quát. Không nên đồng nhất hai mục tiêu.

## 4. ECS, xử lý theo lô và SIMD thuộc bức tranh nào?

**ECS (Entity Component System)** thường gắn với DOD nhưng không phải điều kiện bắt buộc của DOD. Trong ECS:

- **Entity** đại diện cho danh tính, thường là một ID.
- **Component** lưu dữ liệu như `Position`, `Velocity`, `Health`.
- **System** xử lý các nhóm thực thể có những component cần thiết.

Một `MovementSystem` có thể truy vấn thực thể mang `Position` và `Velocity`, rồi cập nhật chúng theo lô. Nếu dữ liệu các component được lưu thành các khối liền nhau theo nhóm truy vấn, hệ thống có thể tận dụng tính cục bộ bộ nhớ tốt hơn. Tuy nhiên, **chỉ đặt tên lớp là `Entity`, `Component`, `System` chưa bảo đảm có hiệu năng DOD**; layout và kiểu truy cập mới là yếu tố quyết định.

**Batching** là gom nhiều thao tác tương tự để giảm chi phí gọi hàm, chuyển ngữ cảnh hoặc chi phí xử lý trên từng phần tử. **SIMD** cho phép một chỉ thị thực hiện cùng phép toán trên nhiều giá trị; việc khai thác hiệu quả phụ thuộc dữ liệu đồng nhất, điều kiện nhánh, sự căn chỉnh và hỗ trợ của công cụ biên dịch/phần cứng. Batching và dữ liệu liên tục có thể *tạo điều kiện* cho SIMD nhưng không tự động đồng nghĩa với SIMD.

Ví dụ, cập nhật vị trí của 100.000 thực thể là công việc thường phù hợp để cân nhắc DOD. Ngược lại, kiểm tra quyền truy cập một yêu cầu HTTP với nhiều quy tắc nghiệp vụ và nhiều trường hợp lỗi thường hưởng lợi trước tiên từ hợp đồng và phép biến đổi rõ ràng của DOP.

## 5. Có thể dùng DOP và DOD trong cùng một hệ thống không?

Có. Hãy hình dung một dịch vụ nhận dữ liệu vận động từ thiết bị và tính toán thống kê trên hàng triệu điểm:

1. **Ở biên hệ thống (thiên về DOP):** nhận JSON, kiểm tra schema, chuẩn hóa đơn vị, chuyển thành bản ghi dữ liệu có kiểu rõ ràng. Hàm kiểm tra/chuẩn hóa được viết dễ kiểm thử, hạn chế tác động phụ.
2. **Ở lõi tính toán (thiên về DOD):** đưa các trường số cần xử lý vào bộ đệm theo cột, chạy bộ lọc hoặc phép tổng hợp theo lô. Bộ đệm có thể được thay đổi có kiểm soát trong phạm vi lõi tính toán.
3. **Ở đầu ra (thiên về DOP):** chuyển kết quả thành cấu trúc dữ liệu mô tả rõ ý nghĩa, kiểm tra hợp đồng đầu ra và trả về cho bên gọi.

```mermaid
flowchart LR
    A["Dữ liệu đầu vào"] --> B["Kiểm tra hợp đồng, chuẩn hóa<br/>DOP"]
    B --> C["Bộ đệm theo trường, xử lý theo lô<br/>DOD"]
    C --> D["Kết quả có cấu trúc rõ ràng<br/>DOP"]
```

Như vậy, **bất biến tại ranh giới** và **cập nhật tại chỗ bên trong vùng xử lý được kiểm soát** có thể cùng tồn tại. Điều quan trọng là nêu rõ ai sở hữu dữ liệu, ai được phép thay đổi nó và kết quả được xuất ra theo hợp đồng nào.

## 6. Chọn điểm bắt đầu phù hợp

| Tình huống | Điểm bắt đầu hợp lý | Lý do |
|---|---|---|
| API nghiệp vụ có nhiều quy tắc, khó kiểm thử | DOP | Cần minh bạch dữ liệu đầu vào, đầu ra và tác động phụ |
| Đồng bộ dữ liệu giữa nhiều dịch vụ, schema thay đổi theo phiên bản | DOP | Hợp đồng và phép chuyển đổi dữ liệu là rủi ro chính |
| Game/mô phỏng cập nhật hàng trăm nghìn thực thể mỗi khung hình | DOD, kết hợp hợp đồng rõ ràng từ DOP | Truy cập bộ nhớ và số lần cấp phát có thể chi phối hiệu năng |
| Phân tích chuỗi số, xử lý ảnh hoặc dữ liệu cảm biến theo lô | DOD | Các phép tính lặp trên khối dữ liệu đồng nhất có thể hưởng lợi từ tính cục bộ và vector hóa |
| Ứng dụng còn nhỏ, chưa có nút thắt hiệu năng xác định | DOP trước; đo đạc rồi tối ưu DOD khi cần | Dễ duy trì thiết kế rõ ràng, tránh trả giá độ phức tạp khi chưa có bằng chứng |

Nếu cân nhắc thay đổi bố trí dữ liệu để tối ưu, hãy **đo một đường cơ sở trước khi sửa**: thời gian xử lý, độ trễ phân vị, thông lượng, lượng bộ nhớ/cấp phát và (nếu công cụ hỗ trợ) cache miss. Sau đó thử trên một đoạn xử lý thực sự nóng, so sánh cùng dữ liệu đầu vào, kiểm tra tính đúng đắn và đo lại. Một thiết kế SoA hoặc ECS chỉ có giá trị khi cải thiện trường hợp dùng thực tế đủ để bù chi phí bảo trì.

## 7. Những nhầm lẫn thường gặp

**“DOP là một tên khác của DOD.”** Không chính xác. Chúng cùng ưu tiên dữ liệu nhưng một bên thường nhấn mạnh tổ chức logic và hợp đồng, bên kia nhấn mạnh bố trí và xử lý hiệu quả. Cách sử dụng thuật ngữ có thể khác nhau giữa các tác giả.

**“DOP bắt buộc dùng map/JSON và không được tạo kiểu chuyên biệt.”** Không. Cấu trúc dữ liệu tổng quát có ích cho tuần tự hóa và biến đổi, nhưng kiểu miền nghiệp vụ và cơ chế kiểm tra bất biến vẫn có vai trò. Mục tiêu là dữ liệu rõ nghĩa, không phải xóa bỏ mọi ràng buộc kiểu.

**“DOP luôn bất biến còn DOD luôn biến đổi dữ liệu.”** Đây là những xu hướng thiết kế, không phải luật cứng. Trong DOP, mutation cục bộ được kiểm soát có thể hợp lý; trong DOD, bộ đệm chỉ đọc hoặc kết quả tạo mới vẫn có thể được chọn theo bài toán.

**“Cứ dùng ECS hoặc SoA thì chương trình sẽ nhanh.”** Không. ECS có thể mang chi phí truy vấn và quản lý thành phần; SoA có thể gây bất lợi khi thường xuyên cần đọc toàn bộ bản ghi. Cần phân tích mẫu truy cập và đo đạc.

**“DOP/DOD luôn đối lập với OOP.”** Không hẳn. Một chương trình hướng đối tượng vẫn có thể dùng hợp đồng dữ liệu rõ ràng và các thuật toán xử lý theo lô. Điều đáng xem xét là cấu trúc hiện tại có che giấu luồng dữ liệu hoặc gây truy cập bộ nhớ không hiệu quả hay không, thay vì chỉ xét tên mô hình lập trình.

## 8. Tự kiểm tra nhận thức

**Tình huống A:** Một hệ thống tính cước vận chuyển sai vì giá trị mặc định, phép làm tròn và thay đổi trạng thái được rải rác trong nhiều đối tượng. Nên ưu tiên điều gì?

> **Gợi ý:** DOP. Định nghĩa rõ schema đầu vào, quy tắc kiểm tra, các hàm tính cước và dữ liệu kết quả; dùng test kiểm chứng từng phép biến đổi. Chưa có bằng chứng cho thấy bố trí bộ nhớ là vấn đề.

**Tình huống B:** Một vòng lặp cập nhật vị trí của 500.000 hạt mỗi khung hình dành phần lớn thời gian đọc/ghi các trường số và cấp phát đối tượng. Nên xem xét điều gì?

> **Gợi ý:** DOD. Đo đạc, cân nhắc lưu `x`, `y`, `vx`, `vy` theo mảng liên tục, xử lý theo lô và giảm cấp phát; xác minh lại độ chính xác kết quả. Không mặc định phải dùng ECS nếu vài mảng số đã đáp ứng tốt.

**Tình huống C:** Một hệ thống dùng schema nghiêm ngặt ở API nhưng cập nhật bộ đệm `Float32Array` tại chỗ trong bước tính toán. Có mâu thuẫn không?

> **Gợi ý:** Không. Phần giao tiếp có thể ưu tiên hợp đồng và trạng thái dễ kiểm soát theo DOP, còn phần tính toán ưu tiên mẫu truy cập theo DOD. Hợp đồng sở hữu và phạm vi mutation cần được ghi rõ.

## Kết luận

**Data-Oriented Programming** giúp trả lời *“Dữ liệu và phép biến đổi được mô tả, kiểm soát thế nào?”*; **Data-Oriented Design** giúp trả lời *“Dữ liệu được lưu và xử lý ra sao để tận dụng tài nguyên tính toán?”*. Nắm vững cả hai giúp lựa chọn có cơ sở giữa **mã dễ suy luận** và **hiệu năng**, thay vì đánh đổi một cách vô thức. Hãy làm rõ hợp đồng trước, hiểu mẫu truy cập thực tế và chỉ tối ưu bố trí dữ liệu khi đã có số đo phù hợp.
