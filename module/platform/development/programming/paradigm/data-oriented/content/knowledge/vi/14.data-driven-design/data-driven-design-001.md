# Data-Oriented Design: bắt đầu từ dữ liệu và phép biến đổi cần thực hiện

Khi xây dựng phần mềm, ta thường bắt đầu bằng các danh từ: `Customer`, `Order`, `Player`, `Particle`, rồi thiết kế một kiểu đối tượng cho mỗi danh từ. Cách tiếp cận ấy có thể phù hợp với nhiều ứng dụng, nhưng chưa trả lời được một câu hỏi rất quan trọng: **hệ thống sẽ thực sự làm gì với những dữ liệu đó, theo thứ tự nào và với chi phí bao nhiêu?**

**Data-Oriented Design (DOD)** đề xuất một điểm xuất phát bổ sung: xác định **dữ liệu cần xử lý**, **những phép biến đổi tạo ra kết quả**, **mẫu đọc/ghi** và **ràng buộc của workload**, rồi mới chọn cách tổ chức dữ liệu, hàm xử lý và bố trí bộ nhớ. DOD thường được nhắc đến trong game engine, mô phỏng hoặc xử lý dữ liệu lớn, nhưng tư duy này cũng hữu ích khi thiết kế API, báo cáo, pipeline nghiệp vụ và các hệ thống có nhiều dạng biểu diễn.

Bài học thuộc chương **Thiết kế theo dữ liệu** trong module **DATA_ORIENTED_PROGRAMMING**. Mục tiêu chung của module là biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi mô hình dữ liệu và cân nhắc giữa thiết kế dễ hiểu với hiệu năng; đồng thời hiểu tác động của bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD. DOD là một góc nhìn thiết kế hỗ trợ những mục tiêu đó, **không phải một bộ quy tắc bắt buộc dùng một ngôn ngữ hay cấu trúc duy nhất**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tư duy “**bắt đầu từ dữ liệu và phép biến đổi**” thay vì mặc định bắt đầu từ sơ đồ đối tượng.
2. Đi từ yêu cầu nghiệp vụ đến **đầu vào, đầu ra, bất biến, các bước chuyển đổi và quyền đọc/ghi** cụ thể.
3. Lập ma trận cho biết **vòng lặp nào đọc trường nào, ghi trường nào, thường xuyên đến đâu**.
4. So sánh **AoS**, **SoA**, bố trí theo khối, **hot/cold split** và chỉ mục theo ID dựa trên workload.
5. Thiết kế pipeline có các ranh giới rõ giữa dữ liệu vận chuyển, dữ liệu miền và dạng bộ nhớ dùng để tính toán.
6. Đánh giá tác động của tính cục bộ, SIMD, ECS, phân vùng công việc, thay đổi cấu trúc và tính nhất quán.
7. Kiểm thử tính đúng rồi đo **end-to-end** trước khi giữ lại một tối ưu.

## 2. DOD không bắt đầu từ “nên tạo lớp nào?”

Hãy xét một hệ mô phỏng có hàng trăm nghìn tác nhân. Mỗi tác nhân có ID, vị trí, vận tốc, sức khỏe, phe và tên hiển thị. Mỗi khung hình, hệ thống cần:

- Cập nhật vị trí từ vận tốc.
- Kiểm tra va chạm ở một số tác nhân.
- Áp dụng sự kiện sát thương.
- Chuẩn bị dữ liệu cần thiết cho khâu hiển thị.
- Đôi khi lưu trạng thái hoặc tạo báo cáo.

Một câu hỏi dựa chủ yếu vào đối tượng có thể là: “Thiết kế lớp `Agent` với những phương thức gì?”. DOD bổ sung một chuỗi câu hỏi khác:

1. Cập nhật chuyển động cần chính xác những trường nào?
2. Có phải duyệt mọi tác nhân không, hay chỉ những người đang hoạt động?
3. Các phép tính có phụ thuộc lẫn nhau giữa hai tác nhân không?
4. Phải đọc/ghi bao nhiêu dữ liệu trong một khung hình?
5. Những trường nào hiếm khi dùng, nhưng lại chiếm nhiều bộ nhớ?
6. Thứ tự thêm, xóa và cập nhật thực thể có làm hỏng các tham chiếu không?
7. Bước xử lý nào thực sự chiếm thời gian theo số liệu đo?

Những câu hỏi này dẫn tới **quyết định cấu trúc dựa trên việc sử dụng dữ liệu**. Có thể vẫn có lớp, interface, hàm thuần, module hoặc dịch vụ; DOD không yêu cầu cấm chúng.

### DOD, DOP và OOP liên hệ thế nào?

| Khái niệm | Trọng tâm thường gặp | Điều không nên suy diễn |
| --- | --- | --- |
| **DOD — Data-Oriented Design** | Thiết kế quanh dữ liệu, phép biến đổi, mẫu truy cập và chi phí xử lý. | Không đồng nghĩa mọi trường phải đặt trong một `Float32Array`. |
| **DOP — Data Oriented Programming** | Tập trung biểu diễn dữ liệu tường minh, tách xử lý khỏi dữ liệu, kiểm soát thay đổi và hợp đồng. | Không đồng nghĩa phải tối ưu CPU trước tính dễ hiểu. |
| **OOP — Object-Oriented Programming** | Đóng gói trạng thái và hành vi quanh đối tượng, dùng abstraction và phân quyền truy cập. | Không có nghĩa mọi chương trình OOP đều chậm hoặc không thể dùng dữ liệu theo cột. |

Các cách tiếp cận **có thể phối hợp**. Ví dụ một module OOP quản lý vòng đời batch, trong khi một kernel bên trong xử lý các cột số theo DOD; API của module vẫn công bố những kiểu dữ liệu miền rõ ràng. Chọn kiến trúc nên dựa trên **tính đúng, khả năng bảo trì và workload thực tế**, không dựa trên tranh luận nhị nguyên về phong cách lập trình.

## 3. Điểm xuất phát chuẩn: đầu vào, đầu ra và bất biến

Trước khi nghĩ về cấu trúc lưu trữ, hãy viết câu hỏi nghiệp vụ thành một **hợp đồng có thể kiểm thử**.

Ví dụ yêu cầu: “Mỗi bước mô phỏng, cập nhật vị trí của các tác nhân đang hoạt động theo vận tốc và khoảng thời gian `dt`.”

**Đầu vào:**

- Tập tác nhân có ID duy nhất.
- Các trường `x`, `y`, `vx`, `vy` cho tác nhân đang hoạt động.
- `dt` là khoảng thời gian không âm, hữu hạn, có đơn vị được quy định (ví dụ giây).

**Đầu ra:**

- Vị trí mới `x' = x + vx × dt`, `y' = y + vy × dt`.
- ID, sức khỏe, tên, phe và các thuộc tính không liên quan được giữ nguyên.
- Tác nhân không hoạt động không bị bước chuyển động này sửa vị trí.

**Bất biến:**

- Không sinh ID trùng hoặc gán nhầm vị trí sang tác nhân khác.
- Không đọc/ghi ngoài phạm vi các mảng.
- Các cột dữ liệu của cùng một hàng luôn thuộc cùng tác nhân.
- Không trả kết quả không hữu hạn nếu hợp đồng của hệ thống cấm `NaN` và `Infinity`.
- Nếu dữ liệu có thể được sửa đồng thời, phải có snapshot hoặc cơ chế đồng bộ xác định.

**Câu hỏi không được bỏ qua:** Số thực `float32` có đủ chính xác không? Đơn vị vận tốc là mét/giây hay pixel/giây? Dữ liệu từ API có thể thiếu trường không? Những chi tiết này quyết định tính đúng trước khi tối ưu.

## 4. Bản đồ các phép biến đổi thay vì một object graph

Một cách thể hiện hệ mô phỏng là sơ đồ **dữ liệu đi qua các bước xử lý**:

~~~mermaid
flowchart LR
    A["Yêu cầu / sự kiện bên ngoài"] --> B["Decode & validate"]
    B --> C["Trạng thái miền có ID ổn định"]
    C --> D["Chọn tác nhân cần tính"]
    D --> E["Xây batch chuyển động"]
    E --> F["Kernel: tích phân vị trí"]
    F --> G["Gắn kết quả về đúng ID"]
    G --> H["Kiểm tra & xuất bản trạng thái"]
    H --> I["Projection cho render/API"]
    H --> J["Snapshot / lưu trữ"]
~~~

Mỗi bước nên nêu rõ:

| Bước | Đọc | Sinh ra hoặc ghi | Tính chất |
| --- | --- | --- | --- |
| Decode/validate | JSON, message hoặc bản ghi ngoài | Dữ liệu đã kiểm tra hoặc lỗi | Không nên cập nhật trạng thái nghiệp vụ khi dữ liệu chưa hợp lệ. |
| Chọn tác nhân | ID, trạng thái hoạt động | Tập ID hoặc chỉ mục cần xử lý | Có thể lọc, tạo batch. |
| Xây batch | `x, y, vx, vy` và ID | Các cột số hoặc chunk | Chuyển layout, kiểm tra độ dài và danh tính. |
| Tính chuyển động | `x, y, vx, vy, dt` | `x', y'` | Thuần số học nếu đầu vào đã hợp lệ. |
| Ghép kết quả | ID và vị trí mới | Trạng thái/projection mới | Không được ghép theo chỉ mục cũ nếu có sắp xếp. |
| Xuất bản | Trạng thái đã hoàn tất | Snapshot cho consumer | Phải tránh trạng thái nửa chừng. |

Đây không phải lời khẳng định mọi hệ thống phải có sáu lớp code riêng. **Điểm quan trọng là nhận diện các phép biến đổi và quyền sở hữu dữ liệu** để có thể tối ưu hoặc thay thế từng phần mà không làm biến dạng nghĩa của dữ liệu.

## 5. Lập ma trận đọc/ghi để tìm dữ liệu thật sự quan trọng

Giả sử mỗi tác nhân có tám trường: `id`, `x`, `y`, `vx`, `vy`, `health`, `team` và `displayName`.

| Phép xử lý | Trường đọc | Trường ghi hoặc kết quả | Tần suất minh họa |
| --- | --- | --- | --- |
| Movement | `x, y, vx, vy` | `x, y` mới | Mỗi frame |
| Collision broad phase | `x, y` và kích thước va chạm nếu có | Danh sách cặp ứng viên | Mỗi frame hoặc theo lịch |
| Damage | `health`, ID của sự kiện | `health` mới | Khi có sự kiện |
| Team filter | `team`, ID | Danh sách theo phe | Khi cần |
| Leaderboard | `displayName, health, team` | DTO để hiển thị | Khi có người xem |
| Save | Nhiều trường có thẩm quyền | Dữ liệu lưu | Theo mốc/sự kiện |

Nếu **Movement** chiếm phần lớn thời gian CPU, một layout dành riêng cho bốn trường số có thể đem lại lợi ích. Nếu mọi frame đều xử lý tất cả tám trường, việc tách chúng thành tám cột có thể không giúp ích, thậm chí thêm chi phí phối hợp và truy cập nhiều vùng.

Ma trận đọc/ghi là **đầu ra thiết kế cụ thể**, không phải một khẩu hiệu. Khi thêm tính năng, hãy cập nhật ma trận trước khi đổi cấu trúc:

- Một phép xử lý mới đọc thêm trường nào?
- Trường đó được dùng trên tất cả phần tử hay chỉ trên 1%?
- Thay đổi có khiến dữ liệu trước đây “lạnh” trở thành “nóng” không?
- Có cần đồng bộ quyền ghi giữa hai hệ thống?

### Tần suất và mức chọn lọc cùng quan trọng

Hai vòng lặp cùng đọc `x, y` nhưng có hành vi khác nhau:

- Vòng A duyệt **100%** tác nhân mỗi frame.
- Vòng B chỉ đọc **0,5%** tác nhân được chọn theo ID mỗi giây.

Vòng A có thể hưởng lợi từ các cột liên tiếp, còn vòng B có thể cần bảng ID → vị trí để truy cập ngẫu nhiên mà không quét toàn bộ dữ liệu. **Không nên tối ưu hai vòng bằng cùng một cấu trúc nếu mục tiêu sử dụng rất khác nhau.**

## 6. Chọn biểu diễn từ mẫu truy cập: AoS, SoA và chunk

### 6.1. AoS — Array of Structures

~~~text
Actor 0: [x0, y0, vx0, vy0, health0, team0]
Actor 1: [x1, y1, vx1, vy1, health1, team1]
Actor 2: [x2, y2, vx2, vy2, health2, team2]
...
~~~

**AoS** tiện khi mỗi lần xử lý cần nhiều trường của cùng tác nhân. Trong C++, một mảng `struct` có thể nằm liên tiếp. Trong JavaScript, mảng object **không** bảo đảm những object nằm liên tiếp như các struct C++ vì engine quản lý vùng nhớ và tham chiếu.

### 6.2. SoA — Structure of Arrays

~~~text
x:      [x0,  x1,  x2,  x3,  ...]
y:      [y0,  y1,  y2,  y3,  ...]
vx:     [vx0, vx1, vx2, vx3, ...]
vy:     [vy0, vy1, vy2, vy3, ...]
health: [h0,  h1,  h2,  h3,  ...]
team:   [t0,  t1,  t2,  t3,  ...]
~~~

**SoA** thuận lợi khi vòng lặp quét một vài trường trên nhiều bản ghi. Thay vì kéo các trường không sử dụng vào working set, ta có thể quét những cột cần thiết.

### 6.3. AoSoA và chunk

**AoSoA** (*Array of Structures of Arrays*) chia dữ liệu thành khối; trong mỗi khối, các giá trị được sắp theo cột:

~~~text
Chunk 0:
  x:  [x0,  x1,  x2,  x3]
  vx: [vx0, vx1, vx2, vx3]

Chunk 1:
  x:  [x4,  x5,  x6,  x7]
  vx: [vx4, vx5, vx6, vx7]
~~~

Bố trí theo khối có thể giúp đóng gói công việc thành batch, giữ dữ liệu có liên quan gần nhau và phân vùng công việc cho nhiều worker. **Kích thước chunk tối ưu không tự động bằng số lane SIMD**; còn phụ thuộc số trường, cache, tỷ lệ active và chi phí thêm/xóa.

### Bảng quyết định ban đầu

| Workload | Bố trí nên thử trước | Đánh đổi chính |
| --- | --- | --- |
| Đọc đầy đủ từng bản ghi, quy mô vừa | AoS | Vòng lặp chỉ cần ít trường có thể đọc dữ liệu thừa. |
| Quét vài cột số trên rất nhiều hàng | SoA | Duy trì nhiều cột cùng thứ tự; tra toàn bộ một bản ghi kém thuận tiện hơn. |
| Xử lý từng batch hoặc nhóm component | AoSoA/chunk | Quản lý chunk, tail, di chuyển thực thể giữa chunk. |
| Một số trường đọc mỗi frame, còn tên/metadata hiếm đọc | Hot/cold split | Cần ánh xạ và cơ chế nhất quán giữa hot và cold. |
| Truy cập theo ID ngẫu nhiên | ID → row/index hoặc map phù hợp | Thêm bộ nhớ, cập nhật ánh xạ khi xóa/sắp xếp. |
| Phần lớn dữ liệu không có một component | Sparse storage/archetype | Phải quản lý ánh xạ, truy cập gián tiếp hoặc thay đổi cấu trúc. |

Đây là **giả thuyết để kiểm chứng**, không phải bảng đáp án tuyệt đối.

## 7. Tư duy chi phí: byte được đọc cũng quan trọng như phép toán

Giả sử một struct C++ có tám trường, mỗi trường 4 byte. Kích thước danh nghĩa là 32 byte nếu không có padding. Một vòng lặp chỉ cần bốn trường, tức 16 byte dữ liệu hữu ích mỗi bản ghi.

~~~text
AoS: [field0 | field1 | field2 | field3 | field4 | field5 | field6 | field7]
       đọc      đọc     đọc      đọc      không dùng trong vòng lặp

SoA: field0[] field1[] field2[] field3[]
     quét riêng những cột cần
~~~

Không được suy rằng SoA vì thế **chắc chắn nhanh gấp đôi**:

- Dữ liệu được chuyển qua nhiều cấp cache và cache line, không nhất thiết từng trường.
- Bộ nhớ cần ghi có thể gây thêm lưu lượng ngoài các lần tải.
- Prefetch, căn chỉnh, working set và các phép xử lý kế tiếp ảnh hưởng hiệu quả.
- Chi phí chuyển AoS → SoA và gắn kết quả trở lại có thể lớn khi request nhỏ.

Một công thức tư duy đơn giản:

\[
T_{\text{toàn pipeline}}
\approx T_{\text{validate}}
+ T_{\text{chọn}}
+ T_{\text{đổi layout}}
+ T_{\text{kernel}}
+ T_{\text{ghép}}
+ T_{\text{xuất bản}}.
\]

Tối ưu riêng `T_kernel` chỉ đáng giá nếu nó chiếm tỷ trọng đủ lớn trong **tổng thời gian** hoặc là điểm nghẽn mà hệ thống thực sự gặp.

### Locality, băng thông và SIMD

- **Spatial locality:** duyệt địa chỉ liên tiếp có thể giúp tận dụng cache line và prefetch.
- **Temporal locality:** dữ liệu được dùng lại trước khi bị đẩy khỏi cache có thể tránh truy cập bộ nhớ xa hơn.
- **Băng thông:** nếu thuật toán chỉ thực hiện vài phép toán nhưng chuyển rất nhiều byte, tăng năng lực tính toán không đảm bảo tăng thông lượng tương ứng.
- **SIMD:** các cột số liên tiếp với phép tính đồng dạng có thể là ứng viên vector hóa, nhưng `TypedArray` hoặc SoA **không bảo đảm** compiler/JIT phát sinh SIMD.

DOD tìm cách giảm **công việc và dữ liệu không cần thiết** trước, sau đó mới tận dụng khả năng phần cứng.

## 8. Ví dụ TypeScript: tách dữ liệu miền khỏi batch tính toán

Để biến nguyên tắc thành chương trình kiểm thử được, ta xây dựng một pipeline nhỏ. Đoạn mã dùng `Float64Array` để giữ biểu diễn số thực 64 bit tương thích với `number` trong JavaScript. Nếu muốn chuyển sang `Float32Array` để giảm bộ nhớ, phải xác nhận hợp đồng chấp nhận sai số và nguy cơ tràn số mới.

### 8.1. Mô hình dữ liệu có nghĩa nghiệp vụ

~~~typescript
type Agent = Readonly<{
  id: string;
  active: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;

const agents: readonly Agent[] = [
  { id: "E-A", active: true,
    x: 1, y: 2, vx: 3, vy: 0,
    health: 100, team: 1, displayName: "An" },
  { id: "E-B", active: true,
    x: 4, y: 5, vx: -2, vy: 1,
    health: 60, team: 2, displayName: "Bình" },
  { id: "E-C", active: false,
    x: 7, y: 8, vx: 10, vy: 10,
    health: 0, team: 1, displayName: "Chi" }
];
~~~

Trong ví dụ, `active` là quyết định trạng thái từ hệ thống miền; **không tự suy hoạt động chỉ từ `health > 0`** nếu nghiệp vụ có những trạng thái khác như hồi sinh hoặc bị khóa di chuyển.

### 8.2. Hợp đồng cho bộ cột

~~~typescript
type MotionBatch = Readonly<{
  ids: readonly string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function validateMotionBatch(batch: MotionBatch): void {
  const n = batch.ids.length;
  if (batch.x.length !== n || batch.y.length !== n ||
      batch.vx.length !== n || batch.vy.length !== n) {
    throw new Error("Các cột phải có cùng số hàng");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    const id = batch.ids[i];
    if (id.trim() === "" || seen.has(id)) {
      throw new Error("ID rỗng hoặc trùng trong batch");
    }
    seen.add(id);

    if (![batch.x[i], batch.y[i], batch.vx[i], batch.vy[i]]
          .every(Number.isFinite)) {
      throw new Error("Tọa độ hoặc vận tốc không hữu hạn");
    }
  }
}
~~~

Những bất biến này phải đúng **trước** khi kernel chạy. TypeScript `Readonly` chỉ là kiểm tra ở tầng kiểu; đối tượng chứa `Float64Array` vẫn có thể bị sửa ở runtime. Phải có chính sách về **quyền sở hữu và thời điểm công bố buffer** nếu dùng giữa nhiều phần xử lý.

### 8.3. Chọn các hàng cần xử lý rồi xây SoA

~~~typescript
function buildMotionBatch(rows: readonly Agent[]): MotionBatch {
  const ids = new Set<string>();
  for (const row of rows) {
    if (row.id.trim() === "" || ids.has(row.id)) {
      throw new Error("ID nguồn rỗng hoặc trùng");
    }
    ids.add(row.id);
  }

  const activeRows = rows.filter(row => row.active);
  const n = activeRows.length;
  const result: MotionBatch = {
    ids: activeRows.map(row => row.id),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n)
  };

  for (let i = 0; i < n; i++) {
    const row = activeRows[i];
    result.x[i] = row.x;
    result.y[i] = row.y;
    result.vx[i] = row.vx;
    result.vy[i] = row.vy;
  }

  validateMotionBatch(result);
  return result;
}

const before = buildMotionBatch(agents);
console.log(before.ids);         // ["E-A", "E-B"]
console.log(Array.from(before.x)); // [1, 4]
~~~

Ở đây, `health`, `team` và `displayName` **không được sao chép** vào batch chuyển động. Kernel chỉ thấy những trường nó cần; đó là thiết kế từ **phép xử lý** chứ không phải từ toàn bộ thuộc tính có thể có của `Agent`.

Lưu ý: ví dụ xác thực các trường chuyển động đối với **tác nhân đang hoạt động**. Một ứng dụng sản xuất vẫn phải kiểm tra toàn bộ dữ liệu đầu vào theo hợp đồng miền tại ranh giới thích hợp, kể cả trường của tác nhân không hoạt động nếu có quy tắc bắt buộc.

### 8.4. Kernel tính toán có đầu vào/đầu ra rõ

~~~typescript
function advanceMotion(
  input: MotionBatch,
  dtSeconds: number
): MotionBatch {
  validateMotionBatch(input);
  if (!Number.isFinite(dtSeconds) || dtSeconds < 0) {
    throw new Error("dtSeconds phải hữu hạn và không âm");
  }

  const n = input.ids.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);

  for (let i = 0; i < n; i++) {
    const x = input.x[i] + input.vx[i] * dtSeconds;
    const y = input.y[i] + input.vy[i] * dtSeconds;
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Kết quả tính chuyển động không hữu hạn");
    }
    nextX[i] = x;
    nextY[i] = y;
  }

  return {
    ids: [...input.ids],
    x: nextX,
    y: nextY,
    vx: new Float64Array(input.vx),
    vy: new Float64Array(input.vy)
  };
}

const after = advanceMotion(before, 0.5);
console.log(Array.from(after.x)); // [2.5, 3]
console.log(Array.from(after.y)); // [2, 5.5]
console.log(Array.from(before.x)); // [1, 4], đầu vào không bị sửa
~~~

Hàm không cần biết về tên tác nhân, bảng xếp hạng hoặc database. Việc tạo các mảng mới khiến kết quả dễ kiểm thử, nhưng **cấp phát nhiều buffer mỗi frame có thể tốn chi phí**. Nếu số liệu cho thấy đó là điểm nghẽn, có thể cập nhật tại chỗ trên buffer **độc quyền sở hữu**, tái sử dụng capacity hoặc double-buffer theo phiên bản.

### 8.5. Ghép kết quả về dữ liệu miền theo ID

~~~typescript
function applyMotionById(
  source: readonly Agent[],
  batch: MotionBatch
): readonly Agent[] {
  validateMotionBatch(batch);
  const positionById = new Map<string, number>();
  batch.ids.forEach((id, i) => positionById.set(id, i));

  const seenSource = new Set<string>();
  let activeCount = 0;
  const updated = source.map(agent => {
    if (seenSource.has(agent.id)) {
      throw new Error("ID nguồn trùng: " + agent.id);
    }
    seenSource.add(agent.id);

    if (!agent.active) {
      if (positionById.has(agent.id)) {
        throw new Error("Batch chứa tác nhân không hoạt động");
      }
      return agent;
    }

    activeCount++;
    const i = positionById.get(agent.id);
    if (i === undefined) {
      throw new Error("Thiếu kết quả cho " + agent.id);
    }
    return { ...agent, x: batch.x[i], y: batch.y[i] };
  });

  if (activeCount !== batch.ids.length) {
    throw new Error("Có kết quả không khớp tác nhân nguồn");
  }
  return updated;
}

const nextAgents = applyMotionById(agents, after);
console.log(nextAgents.map(a => [a.id, a.x, a.y]));
// [["E-A", 2.5, 2], ["E-B", 3, 5.5], ["E-C", 7, 8]]
~~~

**Ghép theo ID**, không ghép theo “hàng thứ `i` ở một mảng khác”. Nếu batch bị phân vùng hoặc sắp xếp để tận dụng cache, ID cho phép gắn kết quả về đúng thực thể.

Ví dụ cho thấy:

- **Dữ liệu nghiệp vụ** có trường đầy đủ và ý nghĩa rõ.
- **Batch tính toán** chỉ chứa dữ liệu cần cho phép biến đổi.
- **Kernel** không cần biết tên, quyền sở hữu hoặc cách dữ liệu được gửi qua HTTP.
- **Bước kết hợp** bảo vệ danh tính và trạng thái không được thay đổi.

Trong hệ thống có nhiều request/worker, còn cần kiểm tra **phiên bản snapshot** ở lúc ghi kết quả: một kết quả tính đúng trên trạng thái cũ không tự có quyền ghi đè thay đổi mới hơn.

## 9. Phân biệt bố trí dữ liệu với quyền sở hữu dữ liệu

DOD thường được thảo luận cùng hiệu năng, nhưng **tính đúng của trạng thái** không thể được đánh đổi để đạt throughput.

Giả sử hai system:

- `MovementSystem` đọc `vx, vy` và ghi `x, y`.
- `CollisionSystem` đọc `x, y` và có thể tạo sự kiện điều chỉnh vận tốc.

Nếu chúng chạy đồng thời mà không có lịch đồng bộ, một system có thể thấy **vị trí của frame mới** đi cùng **vận tốc của frame cũ**, hoặc cập nhật chồng lên nhau. Việc dùng SoA không giải quyết vấn đề.

Một lịch đơn giản có thể là:

~~~mermaid
flowchart TD
    A["Nhận lệnh / sự kiện của frame"] --> B["Xác thực và xây tập tác nhân"]
    B --> C["Đóng snapshot đầu frame"]
    C --> D["Movement: tạo vị trí mới"]
    D --> E["Collision: đọc vị trí đã xác định"]
    E --> F["Áp dụng thay đổi cấu trúc có kiểm soát"]
    F --> G["Xuất bản snapshot cuối frame"]
~~~

Với mỗi bước, xác định rõ **tập dữ liệu được đọc, tập dữ liệu được ghi, phiên bản và người sở hữu**. Nếu các phép xử lý độc lập thật sự, chúng có thể được chia lên nhiều worker; nếu ghi cùng một cột, phải định nghĩa cách phối hợp.

### Chèn, xóa và sắp xếp có thể làm sai toàn bộ batch

Trong một SoA, hàng `i` của tất cả cột phải thuộc **cùng ID**. Xóa bằng `swap-remove` đưa hàng cuối về vị trí trống; phải di chuyển đồng bộ các cột và cập nhật `ID → row`. Sắp xếp theo `x` cũng phải áp dụng cùng **permutation** cho mọi cột liên quan.

~~~text
Trước:
  id: [A, B, C]
  x:  [1, 4, 7]
  vx: [3,-2, 0]

Xóa B, đưa C vào hàng 1:
  id: [A, C]
  x:  [1, 7]
  vx: [3, 0]
~~~

Nếu chỉ sửa cột `id` và `x` mà quên `vx`, mã vẫn có thể chạy bình thường nhưng dùng vận tốc của B để di chuyển C. Đây là **lỗi ngữ nghĩa dữ liệu**, không phải chỉ là lỗi bố trí bộ nhớ.

## 10. Liên hệ Entity Component System

**ECS (Entity Component System)** là một cách cụ thể để hệ thống dựa trên tập component và các system xử lý chúng:

- **Entity:** có định danh, không cần chứa tất cả hành vi như một object lớn.
- **Component:** dữ liệu như `Position`, `Velocity`, `Health`.
- **System:** một phép biến đổi có nhu cầu đọc/ghi các component rõ ràng.

Ví dụ:

~~~text
MovementSystem:  READ Position, Velocity; WRITE Position
DamageSystem:    READ Health, DamageEvent; WRITE Health
RenderSystem:    READ Position, Sprite; OUTPUT RenderCommands
~~~

Chính ma trận này giúp quyết định **những component cần đặt gần nhau hoặc cùng chunk**. Một số ECS dùng *archetype chunks* (các entity có cùng tập component được nhóm vào vùng lưu), số khác dùng *sparse sets* hoặc các chiến lược khác. Không có quy tắc mọi ECS đều phải có cùng layout.

### Entity ID và runtime handle

Khi một entity chuyển chunk, chỉ mục hoặc slot có thể thay đổi. Một **ID ổn định** giữ danh tính logic, trong khi **handle** nội bộ có thể cần thêm generation để tránh tham chiếu cũ trỏ sang entity mới sau khi tái sử dụng slot.

~~~text
Trước xóa: Handle(slot=12, generation=3) -> Entity A
Sau xóa:   slot 12 được giải phóng, generation tăng
Tái dùng:  Handle(slot=12, generation=4) -> Entity B

Handle cũ (12,3) phải bị từ chối.
~~~

Handle có generation là một kỹ thuật quản lý vòng đời, **không đồng nhất với ID bền vững qua nhiều lần chạy hoặc qua API**.

## 11. DOD không chỉ dành cho engine: ví dụ pipeline đơn hàng

Trong hệ thống thương mại, yêu cầu “tính doanh thu theo khu vực mỗi giờ” cũng nên được thiết kế từ dữ liệu và phép biến đổi.

### Đặt câu hỏi trước khi chọn lớp

- Đầu vào là **sự kiện thanh toán thành công**, đơn hàng hay dòng đơn?
- Doanh thu có bao gồm hoàn tiền, thuế, phí giao hàng và giảm giá không?
- Một sự kiện phát lại có được tính hai lần không?
- Khóa nhóm là `(region, hourUtc)` hay `(region, localHour)`?
- Giá trị doanh thu dùng đơn vị nào? Có nhiều loại tiền tệ không?
- Cần xem cập nhật tức thì hay báo cáo chốt cuối ngày?

### Pipeline dữ liệu

~~~mermaid
flowchart LR
    A["Sự kiện giao dịch"] --> B["Validate schema và ID"]
    B --> C["Chuẩn hóa thời gian, tiền tệ"]
    C --> D["Khử trùng theo chính sách"]
    D --> E["Chọn khóa khu vực + giờ"]
    E --> F["Tổng hợp theo batch/partition"]
    F --> G["Gộp trạng thái"]
    G --> H["Báo cáo / projection API"]
~~~

Đối với phép tổng/đếm, ta có thể lưu **trạng thái tóm tắt theo khóa** thay vì tạo một object graph chứa toàn bộ sự kiện trong từng nhóm:

~~~typescript
type Totals = Readonly<{
  transactionCount: number;
  revenueMinor: bigint;
}>;

function mergeTotals(a: Totals, b: Totals): Totals {
  return {
    transactionCount: a.transactionCount + b.transactionCount,
    revenueMinor: a.revenueMinor + b.revenueMinor
  };
}

const emptyTotals: Totals = {
  transactionCount: 0,
  revenueMinor: 0n
};
~~~

`revenueMinor` là số nguyên ở **đơn vị nhỏ nhất theo hợp đồng tiền tệ**; phải xử lý từng tiền tệ đúng cách, không cộng lẫn hai loại tiền mà chưa có quy tắc quy đổi. `bigint` không đưa trực tiếp vào JSON bằng `JSON.stringify` thông thường; adapter API cần mã hóa thành chuỗi hoặc dạng đã công bố.

Việc gộp trạng thái tóm tắt có thể phù hợp cho xử lý theo lô hoặc phân vùng, nhưng nếu cùng một giao dịch xuất hiện ở hai batch thì kết quả vẫn **đếm trùng**. DOD không thay thế hợp đồng deduplication, kiểm tra nghiệp vụ hay giao dịch nguyên tử.

**Bài học chung của hai ví dụ:** trước hết xác định dữ liệu, đơn vị, bất biến, phép biến đổi và đầu ra; chỉ sau đó mới quyết định nên dùng object, map, cột số hay bảng lưu trữ.

## 12. DOP và các ranh giới biểu diễn

Một hệ thống thực tế thường có nhiều hình dạng dữ liệu chính đáng:

| Tầng | Mục tiêu | Dạng dữ liệu ví dụ |
| --- | --- | --- |
| **Transport** | Dễ gửi, version, xác thực và giữ hợp đồng API | JSON chứa `id`, trường nghiệp vụ, timestamp có offset. |
| **Domain** | Quy tắc, ID ổn định, đơn vị và trạng thái hợp lệ | `Agent`, `Order` hoặc lệnh bất biến. |
| **Processing layout** | Đọc đúng trường cần dùng, xử lý batch và SIMD | `Float64Array`/`Float32Array`, ID → row, chunk. |
| **Persistence** | Ghi bền vững, transaction, index và truy vấn | Bảng quan hệ, document, event log. |
| **Read projection** | Tối ưu cho một màn hình hoặc báo cáo | Dữ liệu tổng hợp theo khu vực, danh sách hiển thị. |

Không cần một object gánh tất cả vai trò. Nếu API nhận một chuỗi thời gian theo múi giờ địa phương, domain cần một thời điểm đã chuẩn hóa, storage cần một loại cột phù hợp và kernel cần một số nguyên hoặc float có đơn vị rõ, thì **chuyển đổi tường minh** giữa các hình dạng ấy là điều đúng đắn.

Tuy nhiên, cũng không nên tạo thêm tầng chỉ để sao chép cùng trường mà không có khác biệt về hợp đồng. **DOD giúp lựa chọn biểu diễn theo nhiệm vụ**, chứ không khuyến khích abstraction không có mục đích.

### Bảo vệ tính nhất quán khi có nhiều projection

Một projection cho render có thể chỉ chứa vị trí và màu; projection cho bảng điểm chỉ chứa tên và số máu. Phải biết:

1. Nguồn có thẩm quyền của mỗi trường là gì?
2. Projection được xây từ phiên bản nào và cập nhật lúc nào?
3. Một projection được phép trễ bao lâu?
4. Nó có quyền ghi ngược hay chỉ để đọc?
5. Nếu một bước thất bại, cách xây lại projection từ nguồn là gì?

**Không dùng dữ liệu đọc có thể trễ làm căn cứ duy nhất cho quyết định cần tính nhất quán mạnh**, chẳng hạn trừ tồn kho hoặc thanh toán.

## 13. Phân chia và song song hóa theo khả năng phụ thuộc

DOD không chỉ chọn cách đặt trường trong RAM. Nó còn giúp đặt câu hỏi: **có thể tách công việc thành những phần độc lập hay không?**

Ví dụ cập nhật vị trí từ vận tốc có thể chia các tác nhân đang hoạt động thành nhiều khoảng:

~~~text
Worker 0: rows [0, 9999]
Worker 1: rows [10000, 19999]
Worker 2: rows [20000, 29999]
...
~~~

Nếu mỗi worker chỉ ghi vùng kết quả riêng, không có tác nhân nào cần kết quả của tác nhân khác trong cùng bước, việc chia này tương đối đơn giản. Ngược lại, xử lý va chạm cần thông tin **tương tác giữa các tác nhân**, có thể phải xây cấu trúc không gian, trao đổi dữ liệu biên và giải quyết xung đột.

### Phân biệt hai dạng phụ thuộc

**Phụ thuộc dữ liệu giữa các phần tử:** `x[i] = x[i-1] + delta[i]` không thể tùy tiện tính các `i` độc lập như công thức `x[i] = x[i] + vx[i] × dt`. Có thể cần thuật toán prefix scan hoặc cách tổ chức khác có tính toán tương đương.

**Phụ thuộc giữa các hệ thống:** `RenderSystem` cần đọc vị trí đã được `MovementSystem` xuất bản. Không nên chạy render đọc buffer đang được movement cập nhật tại chỗ khi chưa có cơ chế snapshot/đồng bộ.

Một ma trận quyền đọc/ghi có thể hỗ trợ lập lịch:

| System | Đọc | Ghi | Có thể chạy song song với ai? |
| --- | --- | --- | --- |
| Movement | Velocity, Position cũ | Position mới | Với tác vụ không đọc/ghi Position đang thay đổi và có dữ liệu riêng. |
| Health analytics | Health | Summary riêng | Có thể song song nếu Health được đọc từ snapshot ổn định. |
| Damage | Health, DamageEvents | Health mới | Cần phối hợp với các system ghi Health khác. |
| Renderer | Position đã chốt, Sprite | RenderCommands | Chạy trên snapshot đã xuất bản, không đọc buffer đang ghi. |

**Khả năng song song** xuất phát từ hợp đồng đọc/ghi và sự độc lập của phép biến đổi, không đơn thuần từ việc hệ thống có nhiều core CPU.

## 14. Thiết kế hiệu năng không đồng nghĩa tối ưu sớm

Nên phân biệt ba lớp quyết định:

1. **Logic đúng:** đầu vào nào hợp lệ, phép biến đổi nào cần thực hiện, kết quả là gì.
2. **Tổ chức dữ liệu:** lưu hàng, cột, chunk, bảng băm, index, bitmap hoặc cấu trúc không gian.
3. **Cơ chế thực thi:** scalar, SIMD, đa luồng, GPU, I/O theo batch hay truy vấn database.

Mỗi lớp có thể thay đổi khi nhu cầu hoặc bằng chứng mới xuất hiện. Đừng trộn tất cả vào một hàm vừa parse JSON, vừa cập nhật database, vừa cấp phát buffer, vừa tính vector rồi trả HTTP.

### Tại sao một layout “có vẻ tối ưu” có thể chậm hơn?

- Bước xử lý quá nhỏ, chi phí dựng batch lớn hơn kernel.
- Workload đọc toàn bộ object, nên tách cột tạo thêm nhiều truy cập.
- Chỉ một tỷ lệ rất nhỏ phần tử hoạt động; quét toàn bộ cột vẫn lãng phí.
- Cấu trúc cần chèn/xóa liên tục, làm việc giữ các cột đồng bộ tốn thời gian.
- Tất cả dữ liệu đã nằm trong cache, nên giảm byte danh nghĩa không tạo lợi ích đáng kể.
- Vòng lặp bị giới hạn bởi truy cập ngẫu nhiên, điều kiện phức tạp hoặc I/O thay vì thông lượng số học.

**DOD là phương pháp đặt câu hỏi và kiểm chứng**, không phải lời hứa rằng “đổi sang SoA là nhanh hơn”.

## 15. Đo đúng thứ cần đo

Một chiến lược thí nghiệm thực dụng:

1. **Ghi rõ giả thuyết.** Ví dụ: “Vòng Movement chỉ cần bốn cột; SoA có thể giảm working set và tăng throughput so với AoS.”
2. **Chốt hợp đồng kết quả.** Dùng cùng dữ liệu đầu vào, cùng số học, cùng yêu cầu sai số và cùng cách xử lý phần tử không hoạt động.
3. **Đo baseline.** Dùng cách triển khai dễ hiểu, chạy trên dữ liệu đại diện.
4. **Thử một thay đổi.** Ví dụ tách hot/cold hoặc tạo batch SoA; không thay đồng thời nhiều thuật toán.
5. **Đo kernel và toàn luồng.** Bao gồm chuyển layout, xác thực, copy, cập nhật chỉ mục và xuất kết quả.
6. **Đo trên các kích thước khác nhau.** Tập nhỏ trong cache, tập lớn hơn cache, tỷ lệ active khác nhau và mẫu xóa/thêm thực tế.
7. **Xác minh kết quả rồi mới giữ tối ưu.** Kiểm tra sai số, định danh và tính nhất quán dữ liệu trước khi so sánh tốc độ.

### Những chỉ số nên theo dõi

| Chỉ số | Nó giúp trả lời |
| --- | --- |
| Thời gian p50/p95 của bước xử lý | Tốc độ trung bình và độ trễ đuôi có đáp ứng mục tiêu không? |
| Throughput (phần tử/giây) | Có thực sự xử lý được nhiều bản ghi hơn không? |
| Dung lượng bộ nhớ và số lần cấp phát | Đổi layout có làm tốn quá nhiều buffer tạm không? |
| Cache misses / băng thông (nếu có công cụ) | Giả thuyết về locality có đúng không? |
| Chi phí thêm/xóa/chuyển chunk | Kernel nhanh hơn nhưng vận hành cấu trúc có chậm đi không? |
| Thời gian end-to-end | Người dùng hoặc hệ thống phụ thuộc có thấy lợi ích không? |
| Độ sai khác kết quả | Có thay đổi nghĩa dữ liệu vì kiểu số hoặc thứ tự xử lý không? |

Một công thức Amdahl minh họa: nếu kernel chiếm 60% tổng thời gian và được tăng tốc ba lần, trong điều kiện phần còn lại không đổi:

\[
S = \frac{1}{0.4 + 0.6/3} \approx 1.67.
\]

Toàn chương trình chỉ nhanh khoảng **1,67 lần**, không phải ba lần. Trong thực tế, chi phí dựng/ghép batch còn có thể làm lợi ích thấp hơn.

**Không công bố số đo tưởng tượng.** Bất kỳ khẳng định “nhanh hơn 2×” nào cũng cần benchmark cùng môi trường, input, phiên bản runtime và cách tính thời gian rõ ràng.

## 16. Những bất biến cần bảo vệ khi đổi layout

Một bản SoA chạy nhanh nhưng gán nhầm `health` của người này sang người khác là một thất bại thiết kế. Trước khi tối ưu, phải có bộ kiểm tra:

| Bất biến | Cách kiểm tra |
| --- | --- |
| ID nguồn không rỗng và duy nhất | Decoder/validator báo lỗi thay vì ghi đè khi trùng. |
| Các cột có cùng số hàng logic | So sánh length/size và số hàng hợp lệ ở mỗi chunk. |
| Hàng tương ứng đúng ID | Mọi cột áp dụng cùng hoán vị khi sắp xếp/xóa. |
| Không mất hoặc nhân bản tác nhân | Tập ID sau chuyển đổi bằng tập ID dự kiến. |
| Tác nhân không hoạt động không bị cập nhật | So sánh các trường trước và sau. |
| Giá trị số có ý nghĩa | Kiểm tra finite, đơn vị, phạm vi và sai số thích hợp. |
| Không rò quyền ghi | Mỗi giai đoạn có buffer hoặc snapshot với chủ sở hữu rõ. |
| Không tham chiếu sai sau xóa | ID → row được cập nhật; handle hết hạn bị từ chối. |
| Projection không biến thành nguồn sự thật giả | Kiểm tra phiên bản và cơ chế đồng bộ/cập nhật. |

### Một số kiểm thử nhỏ cho ví dụ TypeScript

~~~typescript
const batch = buildMotionBatch(agents);
const advanced = advanceMotion(batch, 0.5);
const result = applyMotionById(agents, advanced);

console.assert(batch.ids.length === 2);
console.assert(result.length === 3);
console.assert(result[0].id === "E-A");
console.assert(result[0].x === 2.5);
console.assert(result[1].id === "E-B");
console.assert(result[1].y === 5.5);
console.assert(result[2].id === "E-C");
console.assert(result[2].x === 7); // không hoạt động
console.assert(agents[0].x === 1); // nguồn không bị sửa
~~~

Những ca quan trọng hơn nên kiểm tra riêng: input rỗng, ID trùng, dữ liệu thiếu, `NaN`, `Infinity`, `dt` âm, kết quả số vượt miền biểu diễn, batch sắp xếp khác thứ tự nguồn, xóa bằng swap-remove, cập nhật song song và ghi dựa trên snapshot cũ.

Với số thực, không phải mọi phép tính đều có thể so sánh bằng `===` nếu có thay đổi độ chính xác hoặc thứ tự tính. Hãy xác định dung sai và kiểm thử theo hợp đồng. Ví dụ trên dùng những số đơn giản cho phép đọc kết quả trực tiếp.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Bắt đầu từ hệ phân cấp class rồi mặc định mọi bước đọc toàn object | Không thấy những trường thực sự dùng trong vòng lặp nóng | Viết đầu vào/đầu ra và ma trận đọc/ghi trước. |
| Coi DOD là “luôn dùng SoA” | Tăng độ phức tạp, có thể giảm tốc ở workload khác | So AoS, SoA, chunk và hot/cold dựa trên đo lường. |
| Biến chỉ mục mảng thành ID nghiệp vụ | Chèn/xóa/sort làm tham chiếu trỏ sai đối tượng | Dùng ID ổn định và ánh xạ tới row hiện hành. |
| Sắp xếp một cột riêng lẻ | Dữ liệu các cột lệch hàng | Áp dụng cùng phép hoán vị ở cấp batch. |
| Copy tất cả trường vào kernel “cho tiện” | Tăng working set, băng thông và chi phí cấp phát | Chỉ chuyển đúng trường cần thiết. |
| Chuyển số chính xác sang float32 tùy tiện | Mất độ chính xác, sai hợp đồng nghiệp vụ | Chọn kiểu số theo miền, kiểm tra sai số trước. |
| Đánh đồng `null` và `0` | Không phân biệt giá trị thiếu và giá trị thật | Dùng mask/kiểu biểu diễn có nghĩa rõ. |
| Để hai worker cùng sửa dữ liệu mà không đồng bộ | Race condition, trạng thái nửa chừng | Phân quyền ghi, snapshot và điểm đồng bộ. |
| Chỉ benchmark kernel | Bỏ qua chi phí chuyển đổi và công bố kết quả | Đo end-to-end và tách từng thành phần chi phí. |
| Tin rằng TypedArray tự tạo SIMD | Dự đoán sai về hiệu năng | Kiểm tra compiler/JIT, benchmark trên nền tảng mục tiêu. |
| Tối ưu trước khi chốt quy tắc nghiệp vụ | Chạy nhanh nhưng xử lý sai | Kiểm thử hợp đồng và bất biến trước. |

## 18. Quy trình bảy bước để áp dụng DOD

Khi bắt đầu một tính năng mới, bạn có thể dùng quy trình sau:

**Bước 1 — Mô tả đầu ra có giá trị.** Người dùng hoặc consumer cần kết quả gì, theo quy tắc nào, với độ trễ và độ chính xác ra sao?

**Bước 2 — Liệt kê dữ liệu nguồn.** Tên trường, kiểu, đơn vị, khóa, khả năng thiếu/null, nguồn có thẩm quyền, quy tắc bảo mật và vòng đời.

**Bước 3 — Vẽ các phép biến đổi.** Decode, validate, filter, join, group, transform, aggregate, persist, present. Xác định thứ tự và chỗ có tác dụng phụ.

**Bước 4 — Lập ma trận đọc/ghi.** Với từng bước, trường nào đọc/ghi, bao nhiêu phần tử, tần suất nào, có phụ thuộc giữa các phần tử không?

**Bước 5 — Chọn biểu diễn vừa đủ.** Dùng bản ghi dễ hiểu ở biên; thử layout phù hợp cho bước nóng; giữ ID và các phép ánh xạ tường minh.

**Bước 6 — Kiểm tra bất biến và quyền sở hữu.** Cập nhật nhiều cột cùng hàng, kiểm soát xóa/sắp xếp, snapshot, phiên bản và đồng thời.

**Bước 7 — Đo và điều chỉnh.** Giữ baseline, benchmark công bằng và theo dõi chi phí toàn pipeline. Chỉ giữ layout phức tạp nếu lợi ích đủ lớn.

~~~mermaid
flowchart TD
    A["1. Đầu ra / yêu cầu"] --> B["2. Dữ liệu & hợp đồng"]
    B --> C["3. Phép biến đổi"]
    C --> D["4. Ma trận đọc / ghi"]
    D --> E["5. Chọn biểu diễn"]
    E --> F["6. Kiểm tra bất biến"]
    F --> G["7. Đo & đánh giá"]
    G -->|Giả thuyết chưa đúng| D
    G -->|Đáp ứng mục tiêu| H["Giữ thiết kế và ghi rõ đánh đổi"]
~~~

Quy trình này áp dụng được cả khi **không có bottleneck hiệu năng**: bước 1–4 vẫn giúp mô hình rõ hơn, còn bước 5 có thể chọn cấu trúc đơn giản nhất để bảo trì.

## 19. Bài tập vận dụng

### Bài tập 1 — Đổi câu hỏi thiết kế

Bạn được giao tạo hệ quản lý 200.000 thiết bị IoT. Mỗi thiết bị có `id`, `name`, `location`, `temperature`, `battery`, `firmwareVersion` và `lastSeen`. Mỗi giây hệ thống cần tính số thiết bị có nhiệt độ vượt ngưỡng; giao diện chỉ hiển thị tên và firmware khi người dùng xem chi tiết.

**Yêu cầu:** Viết ma trận trường đọc/ghi cho hai công việc và đề xuất một bố trí dữ liệu.

*Gợi ý:* Vòng tổng hợp cần nhiệt độ, trạng thái hợp lệ và có thể ID nếu cần truy ngược. Tên và firmware hiếm dùng nên có thể đặt ở metadata riêng. Cần làm rõ timestamp có được dùng để loại số đo cũ hay không.

### Bài tập 2 — Chọn AoS hay SoA

Một hệ mô phỏng có `x,y,vx,vy,health,name`. Kernel chạy mỗi frame chỉ dùng `x,y,vx,vy` trên một triệu tác nhân. Hãy đề xuất hai phương án layout và nêu ít nhất ba chỉ số cần đo.

*Gợi ý:* So sánh AoS đơn giản với các cột chuyển động (hoặc chunk SoA); đo thời gian kernel, memory bandwidth/cache miss, chi phí chuyển layout và chi phí cập nhật khi thêm/xóa.

### Bài tập 3 — Vị trí không phải định danh

Mảng ban đầu:

~~~text
id: [A, B, C]
x:  [1, 4, 7]
vx: [3,-2, 0]
~~~

Xóa B bằng swap-remove. Hãy viết kết quả và cập nhật bảng `ID → row`. Vì sao không được chỉ sửa cột `id`?

**Đáp án:**

~~~text
id: [A, C]
x:  [1, 7]
vx: [3, 0]
index: A -> 0, C -> 1
~~~

Vì nếu không di chuyển `vx`, C sẽ nhận nhầm vận tốc -2 của B.

### Bài tập 4 — Tính lợi ích toàn chương trình

Một kernel chiếm 25% thời gian và sau tối ưu nhanh hơn bốn lần; 75% còn lại không đổi. Tốc độ tăng lý tưởng của toàn chương trình là bao nhiêu?

**Đáp án:**

\[
S = 1/(0.75 + 0.25/4) = 1/0.8125 \approx 1.23.
\]

Dù kernel nhanh hơn bốn lần, toàn chương trình chỉ nhanh khoảng **1,23 lần** theo giả định lý tưởng.

### Bài tập 5 — Lỗi hợp đồng số

Một người chọn `Float32Array` cho toàn bộ tiền thanh toán nhằm tận dụng SIMD, dù dữ liệu yêu cầu chính xác từng đơn vị. Hãy giải thích vấn đề và đề xuất hướng thay thế.

*Gợi ý:* Float32 có giới hạn độ chính xác và không thể đại diện chính xác mọi số nguyên lớn. Cần kiểu nguyên/decimal theo đơn vị tiền được quy định hoặc thuật toán phù hợp; hiệu năng chỉ được so sau khi bảo toàn tính đúng.

### Bài tập 6 — Thiết kế pipeline khác game engine

Bạn cần thống kê số giao dịch và doanh thu theo `(region, dayUtc)` từ hàng triệu sự kiện. Một số message có thể đến trễ và phát lại. Hãy chỉ rõ:

1. Dữ liệu đầu vào hợp lệ.
2. Phép chuyển đổi và khóa nhóm.
3. Trạng thái trung gian có thể gộp.
4. Chính sách khử trùng và sự kiện đến muộn.
5. Chỉ số cần đo khi thử xử lý theo lô.

*Gợi ý:* Đừng chỉ mô tả `TransactionService` và `ReportService`. Bắt đầu bằng sơ đồ dữ liệu: decode → normalize → deduplicate → group → aggregate → merge → publish. Công bố đơn vị, múi giờ, cách cập nhật báo cáo đã chốt và tính nhất quán.

### Bài tập 7 — Khi nào không cần tối ưu?

Một endpoint chỉ xử lý vài chục bản ghi mỗi phút, truy cập đầy đủ các trường, nhưng nhóm đề xuất chuyển toàn bộ sang SoA và SIMD. Hãy đưa ra tiêu chí quyết định.

*Gợi ý:* Nếu không có bottleneck đo được và cấu trúc ban đầu đủ nhanh, dễ hiểu, thì chi phí phức tạp hóa và bảo trì có thể lớn hơn lợi ích. DOD cũng có thể dẫn đến quyết định **giữ cấu trúc đơn giản**.

## 20. Ghi nhớ

- **Data-Oriented Design bắt đầu từ dữ liệu, đầu ra và những phép biến đổi phải thực hiện**, không mặc định bắt đầu từ lớp, đối tượng hoặc một layout được cho là tối ưu.
- **Ma trận đọc/ghi và tần suất xử lý** là công cụ thực tế để chọn dữ liệu nào nên ở gần nhau, dữ liệu nào nên tách, và nơi nào có thể xử lý theo lô hoặc song song.
- **AoS, SoA, AoSoA và hot/cold split** là những lựa chọn có đánh đổi khác nhau; không có một bố trí tốt nhất cho mọi workload.
- **Hợp đồng logic không được phụ thuộc vào chỉ mục vật lý.** Giữ ID ổn định, kiểm soát phép chuyển đổi và cập nhật các cột đồng bộ khi xóa/sắp xếp.
- **DOP và DOD có thể bổ trợ nhau:** dữ liệu rõ nghĩa và các hàm xử lý tường minh giúp kernel dễ kiểm thử, tối ưu và thay thế hơn.
- **ECS, cache locality, batching và SIMD** chỉ phát huy tác dụng khi phù hợp với mẫu truy cập; chúng không thay thế kiểm tra dữ liệu, đồng thời hay chính sách cập nhật trạng thái.
- **Tính đúng trước, số liệu sau:** đo cả pipeline, tính chi phí chuyển layout, kiểm tra sai số và chỉ giữ tối ưu có ích trong điều kiện thực tế.

**Câu hỏi chốt:** Nếu bỏ toàn bộ tên class của một tính năng, bạn có thể mô tả đầy đủ **dữ liệu đầu vào, bất biến, các phép biến đổi, trường đọc/ghi, dữ liệu đầu ra, ranh giới trách nhiệm và phép đo chứng minh lựa chọn biểu diễn** hay không?
