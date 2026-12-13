# Lựa chọn bố trí theo các trường thực sự được đọc trong vòng lặp

Trong **Data Oriented Programming (DOP)**, cấu trúc dữ liệu nên phục vụ những phép xử lý thực sự cần thực hiện, thay vì chỉ phản ánh việc một đối tượng “có những thuộc tính gì”. Một thực thể có thể chứa vị trí, vận tốc, máu, tên và cấu hình hiển thị; nhưng nếu vòng lặp nóng chỉ đọc **vị trí và vận tốc**, việc kéo các trường còn lại qua bộ nhớ có thể làm tăng lượng dữ liệu phải xử lý mà không mang lại lợi ích cho phép tính.

Bài học thuộc chương **Bố trí bộ nhớ** của module **DATA_ORIENTED_PROGRAMMING**. Chủ đề chính là **lựa chọn bố trí theo các trường thực sự được đọc trong vòng lặp**: nhận diện mẫu truy cập, so sánh **Array of Structures (AoS)**, **Structure of Arrays (SoA)** và bố trí theo khối, cân nhắc tính cục bộ của cache, xử lý theo lô, ECS và SIMD. Mọi lựa chọn vẫn phải giữ hợp đồng dữ liệu tường minh, hạn chế trạng thái biến đổi khó kiểm soát và tách phần xử lý khỏi chi tiết lưu trữ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập bảng **trường được đọc/ghi** cho từng vòng lặp quan trọng thay vì tối ưu toàn bộ kiểu dữ liệu một cách cảm tính.
2. Phân biệt **AoS**, **SoA**, **AoSoA/chunked layout** và **tách dữ liệu nóng–lạnh (hot/cold split)**.
3. Giải thích ảnh hưởng của thứ tự truy cập, cache line, lượng byte thực sự được tải, băng thông bộ nhớ, cấp phát và vector hóa.
4. Biết khi nào SoA có lợi, khi nào AoS thuận tiện hơn và khi nào nên giữ nhiều **projection** phục vụ các kiểu truy vấn khác nhau.
5. Viết các phép chuyển đổi giữa dữ liệu nghiệp vụ và cột số có kiểm tra, không làm sai quan hệ giữa các hàng.
6. Thiết kế phép đo, ca kiểm thử và quy tắc đồng bộ khi chèn, xóa, sắp xếp hoặc cập nhật dữ liệu theo lô.

## 2. Câu hỏi đầu tiên: vòng lặp thực sự dùng những trường nào?

Xét hệ thống mô phỏng các nhân vật. Một nhân vật có:

~~~typescript
type Agent = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;
~~~

Nhìn mô hình, ta có thể muốn giữ mọi trường của một nhân vật trong cùng một đối tượng. Tuy nhiên hệ thống có nhiều bước xử lý khác nhau:

| Công việc | Trường **đọc** | Trường **ghi/kết quả** | Nhịp thực hiện minh họa |
| --- | --- | --- | --- |
| Chuyển động | `x`, `y`, `vx`, `vy` | `x`, `y` mới | Mỗi khung hình |
| Tính khoảng cách tới mục tiêu | `x`, `y` | Khoảng cách hoặc cờ chọn | Mỗi khung hình |
| Kiểm tra trạng thái sống | `health` | Cờ còn sống | Mỗi vài khung hình |
| Phân nhóm đồng đội | `team`, đôi khi `id` | Danh sách nhóm | Khi đội hình đổi |
| Bảng điểm | `displayName`, `health`, `team` | DTO giao diện | Khi mở bảng |
| Lưu phiên chơi | Hầu hết trường có thẩm quyền | Bản ghi lưu | Theo sự kiện hoặc chu kỳ |

Đây là **ma trận truy cập theo thao tác**. Cùng một thực thể, nhưng các vòng lặp không cần cùng những trường. Nếu bước chuyển động là phần nóng nhất, bố trí “tất cả thuộc tính của một nhân vật cạnh nhau” không nhất thiết tối ưu cho nó.

**Trước khi chọn layout, hãy ghi nhận:**

- Vòng lặp chạy bao nhiêu lần, trên khoảng bao nhiêu phần tử?
- Mỗi lượt cần **đọc**, **ghi** hay chỉ kiểm tra điều kiện ở những trường nào?
- Nó duyệt gần như tất cả phần tử, hay truy cập ngẫu nhiên vài ID?
- Những trường nào được đọc cùng nhau, và những trường nào gần như không xuất hiện trong cùng một bước?
- Dữ liệu có được thêm, xóa, sắp xếp thường xuyên không? Có nhiều luồng cùng đọc/ghi không?
- Kết quả cần chính xác thế nào; các trường có bắt buộc giữ cùng kiểu số/độ chính xác không?

Đặt câu hỏi bằng **workload** là điểm khác biệt quan trọng của tư duy hướng dữ liệu.

## 3. AoS: các trường của một thực thể nằm cạnh nhau

**Array of Structures (AoS)** lưu mỗi phần tử dưới dạng một cấu trúc gồm nhiều trường:

~~~text
Agent 0: [x0, y0, vx0, vy0, health0, team0, ...]
Agent 1: [x1, y1, vx1, vy1, health1, team1, ...]
Agent 2: [x2, y2, vx2, vy2, health2, team2, ...]
...
~~~

Ví dụ C++ với một cấu trúc chứa sáu trường 32 bit:

~~~cpp
#include <cstdint>
#include <vector>

struct AgentHotAndExtra {
    float x;
    float y;
    float vx;
    float vy;
    float health;
    std::int32_t team;
};

void advanceAoS(std::vector<AgentHotAndExtra>& rows, float dt) {
    for (auto& agent : rows) {
        agent.x += agent.vx * dt;
        agent.y += agent.vy * dt;
    }
}
~~~

Trong ví dụ minh họa này, sáu trường có tổng kích thước dữ liệu danh nghĩa là **24 byte mỗi phần tử** (sáu trường × bốn byte). Bố trí cụ thể của `struct` còn phụ thuộc ABI và các quy tắc căn chỉnh; đừng suy đoán kích thước một cấu trúc phức tạp chỉ từ tổng kích thước trường.

**Ưu điểm của AoS:**

- Dễ đọc và thao tác khi cần nhiều trường của cùng một thực thể.
- Thuận tiện cho việc lấy một bản ghi và truyền qua các hàm nghiệp vụ.
- Các trường cùng được sử dụng ở một bước có thể nằm gần nhau trong bộ nhớ.
- Một mảng các `struct` C++ có bố trí liên tiếp, thuận lợi cho một số kiểu duyệt.

**Giới hạn:** nếu vòng lặp chỉ cần hai trong sáu trường, các trường còn lại vẫn nằm xen giữa các giá trị cần đọc. Việc đọc theo cache line có thể mang vào cache cả dữ liệu không dùng trong bước xử lý đó.

**Cẩn trọng với JavaScript:** một mảng object JavaScript như `[{x, vx, ...}, ...]` không có cùng bảo đảm biểu diễn vật lý với `std::vector<AgentHotAndExtra>`. Các object, thuộc tính và tham chiếu mảng do engine quản lý; không được xem thứ tự thuộc tính trong mã nguồn như bằng chứng về bố trí byte trong RAM.

## 4. SoA: các giá trị cùng trường nằm liên tiếp

**Structure of Arrays (SoA)** tách từng trường thành một dãy riêng, dùng **cùng chỉ mục hàng** để biểu diễn cùng thực thể:

~~~text
id:      [E0,   E1,   E2,   E3,  ...]
x:       [1.0,  2.0,  3.0,  4.0, ...]
y:       [5.0,  6.0,  7.0,  8.0, ...]
vx:      [0.1,  0.0, -0.2,  0.5, ...]
vy:      [0.0,  0.3,  0.1,  0.0, ...]
health:  [100,  80,   40,  100, ...]
team:    [1,    2,    1,    2,   ...]
~~~

Đối với vòng lặp chuyển động, ta có thể quét `x`, `y`, `vx`, `vy` mà không cần chạm tới cột `health`, `team` hoặc `displayName`.

~~~cpp
#include <stdexcept>
#include <vector>

struct MotionColumns {
    std::vector<float> x, y, vx, vy;
};

void advanceSoA(MotionColumns& c, float dt) {
    const std::size_t n = c.x.size();
    if (c.y.size() != n || c.vx.size() != n || c.vy.size() != n) {
        throw std::invalid_argument("Do dai cot khong khop");
    }
    for (std::size_t i = 0; i < n; ++i) {
        c.x[i] += c.vx[i] * dt;
        c.y[i] += c.vy[i] * dt;
    }
}
~~~

Trường được dùng cùng nhau ở đây vẫn là bốn cột, nhưng mỗi cột là vùng liên tiếp. Compiler **có cơ hội** tạo mã vector, bộ tiền nạp dữ liệu (*hardware prefetcher*) cũng có thể hoạt động tốt với các luồng truy cập tuần tự.

Không được kết luận “SoA luôn nhanh hơn”. Duyệt một nhân vật để hiển thị toàn bộ thuộc tính có thể khiến SoA phải đọc nhiều vùng bộ nhớ rời nhau. Với tập dữ liệu nhỏ đã nằm trong cache, sự khác biệt có thể không đáng kể, thậm chí bị chi phí quản lý nhiều mảng lấn át.

## 5. Nhìn bằng byte và cache line

Lấy một ví dụ đơn giản hơn: mỗi bản ghi gồm sáu số 32 bit, nhưng vòng lặp chỉ **đọc `x` và `vx`**, rồi **ghi `x`**.

~~~text
AoS, một bản ghi danh nghĩa 24 byte:
  [ x | y | vx | vy | health | team ]
    ^       ^
    cần    cần

SoA:
  x[]  -> quét liên tiếp
  vx[] -> quét liên tiếp
  các cột y[], vy[], health[], team[] không tham gia
~~~

Với `N` bản ghi, tổng dữ liệu của sáu trường là khoảng `24N` byte, còn hai cột nguồn cần cho phép tính chỉ chiếm `8N` byte. Đây là **tỉ lệ dữ liệu hữu ích 1/3** của cấu trúc danh nghĩa, **không phải tuyên bố SoA giảm lưu lượng RAM đúng ba lần**:

- Đường tải/ghi hoạt động theo **cache line**, không phải luôn theo từng trường.
- Cache line có thể đã có sẵn hoặc chứa dữ liệu được dùng ở phép xử lý tiếp theo.
- Ghi `x` có thể phát sinh lưu lượng bổ sung do cơ chế cache và write-allocate.
- Phần cứng, compiler, cách căn chỉnh, cache miss và khả năng tái sử dụng quyết định lưu lượng thực tế.

Nhiều CPU hiện đại dùng cache line **64 byte**, nhưng kích thước này không phải quy tắc bất biến cho mọi máy. Nếu một vòng lặp quét nhiều bản ghi AoS lớn, việc kéo các trường lạnh vào cache có thể chiếm chỗ của dữ liệu có ích.

### Tính cục bộ có hai dạng cần nhớ

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Spatial locality — cục bộ không gian** | Các địa chỉ truy cập gần nhau | Duyệt `vx[0], vx[1], vx[2]` liên tiếp. |
| **Temporal locality — cục bộ thời gian** | Dữ liệu đã truy cập được dùng lại sớm | Nhiều bước tính cùng cần `x[]` đang ở cache. |

SoA thường thuận lợi cho **spatial locality theo một cột**. AoS có thể thuận lợi khi nhiều thuộc tính của **cùng bản ghi** được truy cập liên tiếp. Không thể chọn cấu trúc chỉ bằng cách đếm số trường nếu chưa biết **thứ tự và nhịp truy cập**.

### Băng thông bộ nhớ và số phép tính

Nếu một vòng lặp thực hiện ít phép toán nhưng đọc/ghi khối lượng dữ liệu lớn, nó có thể bị **giới hạn bởi băng thông bộ nhớ**. Nếu một vòng lặp tính toán rất nhiều trên ít dữ liệu được tái sử dụng, giới hạn có thể nằm ở **thông lượng tính toán**.

Một chỉ số gợi ý là **cường độ số học**:

\[
\text{Arithmetic intensity}
= \frac{\text{số phép tính}}{\text{số byte phải dịch chuyển}}.
\]

Giảm các byte không cần đọc đôi khi hữu ích hơn việc giảm vài phép cộng. Nhưng phải xác định “byte phải dịch chuyển” ở cấp nào: cache gần CPU, cache cuối hay RAM; con số đo thực tế có thể khác đáng kể ước tính từ kích thước các trường.

## 6. Tách hot và cold: không nhất thiết mọi trường thành một cột

Một lựa chọn trung gian là **hot/cold split**: dữ liệu được dùng thường xuyên và cùng nhau nằm trong một vùng, còn dữ liệu ít dùng nằm ở vùng riêng.

~~~text
HotMotion:
  [x, y, vx, vy] cho các entity cần cập nhật

ColdMetadata:
  id -> {displayName, description, avatarUrl, ...}

HealthData:
  health[] hoặc {entityId, health} tùy workload
~~~

Ví dụ C++:

~~~cpp
#include <string>
#include <vector>
#include <cstdint>

struct Motion {
    float x, y, vx, vy;
};

struct IdentityAndPresentation {
    std::uint64_t id;
    std::string displayName;
};

std::vector<Motion> hotMotions;
std::vector<IdentityAndPresentation> coldDetails;
~~~

Đây **không tự động là hệ dữ liệu nhất quán**. Nếu hai mảng được ghép theo chỉ mục, phải bảo vệ quy tắc các hàng tương ứng. Nếu có thể chèn, xóa hoặc sắp xếp độc lập, nên dùng **ID ổn định và ánh xạ** để tránh ghép nhầm thông tin hiển thị sang thực thể khác.

Tách hot/cold thường hữu ích khi metadata lớn hoặc chứa chuỗi, vector, con trỏ, dữ liệu có vòng đời khác phần tính toán. Nhưng nếu giao diện cần đọc metadata của mọi thực thể mỗi khung hình, “cold” có thể không còn lạnh nữa. Cách đặt tên phải dựa trên số liệu sử dụng chứ không phải giả định.

## 7. AoSoA và xử lý theo chunk: tổ chức theo nhóm phần tử

Ngoài AoS và SoA thuần, còn có **Array of Structures of Arrays (AoSoA)** hay cách chia dữ liệu thành **khối/chunk**. Mỗi khối chứa một số phần tử; các trường bên trong khối được sắp theo cột:

~~~text
Chunk 0 (4 entity):
  x:  [x0,  x1,  x2,  x3]
  y:  [y0,  y1,  y2,  y3]
  vx: [vx0, vx1, vx2, vx3]
  vy: [vy0, vy1, vy2, vy3]

Chunk 1 (4 entity):
  x:  [x4,  x5,  x6,  x7]
  ...
~~~

Kiểu này kết hợp ý tưởng truy cập theo cột với tính cục bộ của một **tập con thực thể**. Nó có thể phù hợp khi:

- System xử lý tuần tự theo lô, chỉ một vài cột cho mỗi lô.
- Dữ liệu được phân nhóm theo **archetype** hoặc tập component chung trong ECS.
- Muốn bố trí bộ nhớ gần với kích thước batch, cache hoặc kiểu vector hóa mục tiêu.
- Cần chia công việc thành các chunk độc lập cho nhiều worker.

**Chiều dài chunk không tự động phải bằng số lane SIMD.** Kích thước tối ưu còn phụ thuộc số trường, băng thông, cách phân công worker, số phần tử được sử dụng và chi phí quản lý. Nếu chunk cuối chưa đầy, phải biểu diễn **số hàng hợp lệ hoặc mask**, không được coi các slot padding là thực thể thật.

## 8. Ví dụ hoàn chỉnh trong TypeScript: tách dữ liệu nghiệp vụ và layout tính toán

Giả sử dữ liệu đầu vào là mảng agent theo hợp đồng đã xác thực ở ranh giới:

~~~typescript
type Agent = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;

const agents: readonly Agent[] = [
  { id: "E-A", x: 1, y: 2, vx: 3, vy: 0,
    health: 100, team: 1, displayName: "An" },
  { id: "E-B", x: 4, y: 5, vx: -2, vy: 1,
    health: 60, team: 2, displayName: "Bình" },
  { id: "E-C", x: 7, y: 8, vx: 0, vy: -3,
    health: 80, team: 1, displayName: "Chi" }
];
~~~

Ở lớp nghiệp vụ, các bản ghi có cấu trúc đầy đủ. Trong vòng lặp chuyển động, ta chỉ cần ID để liên kết và bốn cột số.

### 8.1. Định nghĩa một layout nội bộ tường minh

~~~typescript
type MotionColumns = Readonly<{
  ids: readonly string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function assertConsistentMotion(c: MotionColumns): void {
  const n = c.ids.length;
  if (c.x.length !== n || c.y.length !== n ||
      c.vx.length !== n || c.vy.length !== n) {
    throw new Error("Các cột không có cùng số hàng");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    if (c.ids[i] === "" || seen.has(c.ids[i])) {
      throw new Error("ID rỗng hoặc bị trùng");
    }
    seen.add(c.ids[i]);
    if (![c.x[i], c.y[i], c.vx[i], c.vy[i]]
      .every(Number.isFinite)) {
      throw new Error("Giá trị chuyển động không hữu hạn");
    }
  }
}
~~~

Đây là **hợp đồng của buffer nội bộ**: cột bằng độ dài, cùng chỉ mục phải thuộc cùng entity, ID duy nhất trong snapshot, và giá trị số hữu hạn. `Readonly` trong TypeScript chỉ hạn chế thao tác ghi vào thuộc tính ở mức type checker; nó **không đóng băng nội dung `Float32Array`**. Hệ thống thực tế còn cần quy định ai sở hữu và được phép thay đổi buffer.

### 8.2. Chuyển từ bản ghi sang các cột

~~~typescript
function buildMotionColumns(rows: readonly Agent[]): MotionColumns {
  const ids: string[] = [];
  const x = new Float32Array(rows.length);
  const y = new Float32Array(rows.length);
  const vx = new Float32Array(rows.length);
  const vy = new Float32Array(rows.length);

  const seen = new Set<string>();
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.id === "" || seen.has(row.id)) {
      throw new Error("ID rỗng hoặc bị trùng");
    }
    seen.add(row.id);

    if (![row.x, row.y, row.vx, row.vy].every(Number.isFinite)) {
      throw new Error("Giá trị đầu vào không hữu hạn");
    }

    ids.push(row.id);
    x[i] = row.x;
    y[i] = row.y;
    vx[i] = row.vx;
    vy[i] = row.vy;

    // Chuyển number sang float32 có thể tràn hoặc mất độ chính xác.
    if (![x[i], y[i], vx[i], vy[i]].every(Number.isFinite)) {
      throw new Error("Giá trị vượt miền float32");
    }
  }

  const result: MotionColumns = { ids, x, y, vx, vy };
  assertConsistentMotion(result);
  return result;
}

const columns = buildMotionColumns(agents);
console.log(Array.from(columns.x)); // [1, 4, 7]
~~~

Hàm chỉ lấy các trường cần cho phép tính chuyển động; `health`, `team` và `displayName` không bị nhân bản sang layout nóng.

**Ranh giới độ chính xác:** JavaScript `number` thông thường dùng số thực 64 bit, còn `Float32Array` lưu theo `float32`. Việc chuyển đổi có thể làm tròn số ngay cả khi giá trị hữu hạn. Chỉ chọn bố trí này nếu **hợp đồng miền chấp nhận độ chính xác float32**. Nếu yêu cầu độ chính xác double, cân nhắc `Float64Array` và đo lại.

### 8.3. Kernel chỉ đọc và ghi các cột cần thiết

~~~typescript
function integrateMotion(
  input: MotionColumns,
  dt: number
): MotionColumns {
  assertConsistentMotion(input);
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt phải hữu hạn và không âm");
  }

  const n = input.ids.length;
  const nextX = new Float32Array(n);
  const nextY = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    const newX = input.x[i] + input.vx[i] * dt;
    const newY = input.y[i] + input.vy[i] * dt;
    if (!Number.isFinite(newX) || !Number.isFinite(newY)) {
      throw new Error("Kết quả chuyển động không hữu hạn");
    }
    nextX[i] = newX;
    nextY[i] = newY;
    if (!Number.isFinite(nextX[i]) || !Number.isFinite(nextY[i])) {
      throw new Error("Kết quả vượt miền float32");
    }
  }

  // Tạo snapshot kết quả: không sửa các cột đầu vào.
  return {
    ids: [...input.ids],
    x: nextX,
    y: nextY,
    vx: new Float32Array(input.vx),
    vy: new Float32Array(input.vy)
  };
}

const next = integrateMotion(columns, 0.5);
console.log(Array.from(next.x)); // [2.5, 3, 7]
console.log(Array.from(next.y)); // [2, 5.5, 6.5]
console.log(Array.from(columns.x)); // [1, 4, 7], input không đổi
~~~

Ví dụ trên cố ý tạo bản sao để dễ kiểm thử và tránh công bố trạng thái đang cập nhật dở. Trong game hoặc pipeline thông lượng cao, cấp phát toàn bộ cột mỗi frame có thể tốn kém; khi đó có thể cập nhật **tại chỗ** trên buffer độc quyền, hoặc dùng **double-buffering** với quy tắc đổi phiên bản rõ ràng.

Vòng lặp TypeScript chỉ là một **ứng viên về mẫu truy cập tốt**. Sử dụng `Float32Array` và SoA không bảo đảm engine JavaScript sẽ sinh SIMD; muốn biết phải benchmark/profiling trên runtime thực tế.

### 8.4. Ánh xạ trở lại bản ghi và bảo vệ danh tính

Kết quả cần ghép với metadata nghiệp vụ theo **ID**, không giả định bất kỳ hai danh sách nào cũng mãi có cùng thứ tự:

~~~typescript
function projectUpdatedAgents(
  originals: readonly Agent[],
  motion: MotionColumns
): readonly Agent[] {
  assertConsistentMotion(motion);

  const byId = new Map<string, number>();
  motion.ids.forEach((id, index) => byId.set(id, index));
  const seen = new Set<string>();

  const result = originals.map(agent => {
    if (seen.has(agent.id)) throw new Error("ID nguồn bị trùng");
    seen.add(agent.id);

    const row = byId.get(agent.id);
    if (row === undefined) {
      throw new Error("Thiếu chuyển động cho " + agent.id);
    }
    return {
      ...agent,
      x: motion.x[row],
      y: motion.y[row],
      vx: motion.vx[row],
      vy: motion.vy[row]
    };
  });

  if (seen.size !== motion.ids.length) {
    throw new Error("Có hàng chuyển động không có trong nguồn");
  }
  return result;
}

const updatedAgents = projectUpdatedAgents(agents, next);
console.log(updatedAgents[0].id, updatedAgents[0].x);
// "E-A", 2.5
~~~

Việc ánh xạ theo ID giúp tránh lỗi khi một bước đã sắp xếp lại các cột cho thuận lợi tính toán. Nếu muốn ghép theo vị trí để đạt hiệu năng cao, cần một hợp đồng mạnh hơn: **mọi cột và tập metadata liên quan di chuyển bằng cùng phép hoán vị, không bị thay đổi độc lập**.

## 9. Không nên dùng chung một layout cho mọi vòng lặp

Hãy quay lại ma trận truy cập:

| Vòng lặp | Bố trí có thể phù hợp | Điều cần đo |
| --- | --- | --- |
| Chuyển động mỗi frame | Bốn cột `x, y, vx, vy` liên tiếp; hoặc chunk SoA | Throughput cập nhật, băng thông, chi phí snapshot. |
| Va chạm | `x, y, radius` gần nhau; thêm cấu trúc phân vùng không gian | Chi phí lọc cặp, truy cập ngẫu nhiên, cache misses. |
| Render | `x, y, color` theo batch render | Chi phí đóng gói dữ liệu/tra tài nguyên. |
| Cập nhật bảng điểm | Bản ghi hoặc projection `displayName, health, team` | Số lần truy vấn, phân bổ bộ nhớ, độ trễ giao diện. |
| Tra thực thể theo ID | Bảng `ID -> index` hoặc cấu trúc tra cứu khác | Độ trễ truy cập ngẫu nhiên và chi phí duy trì chỉ mục. |
| Lưu dữ liệu | Schema ổn định cho lưu trữ/tuần tự hóa | Chi phí serialize, tính tương thích, transaction. |

Một thiết kế tốt có thể có **một nguồn sự thật được kiểm soát** và nhiều dạng dữ liệu suy diễn (*projection*) phục vụ các bước khác nhau. Tuy nhiên mỗi projection cần biết:

- Nó là ảnh chụp tại phiên bản nào?
- Ai cập nhật nó, khi nào và theo thứ tự nào?
- Nó có được phép trở thành nguồn ghi ngược không?
- Nếu bị trễ, có ảnh hưởng tới quyết định nghiệp vụ không?

**Đừng nhân bản toàn bộ trạng thái chỉ để tránh một phép tra cứu** nếu chi phí giữ các bản sao nhất quán lớn hơn lợi ích. “Đọc đúng các trường cần thiết” là nguyên tắc chọn layout, không phải lý do để tạo vô hạn bản sao.

## 10. Tỷ lệ phần tử được chọn làm thay đổi lựa chọn

Không phải mọi vòng lặp đều quét đủ `N` phần tử. Giả sử cần xử lý những entity có `health > 0`.

**Trường hợp A — đa số còn sống:** quét `health[]` để xây mask rồi xử lý nhiều giá trị trên các cột nóng có thể thuận lợi. Truy cập tuần tự có thể hỗ trợ prefetching và vectorization.

**Trường hợp B — chỉ 1% còn sống:** quét mọi cột chuyển động cho cả 100% phần tử có thể lãng phí. Có thể duy trì một danh sách **active indices**, hoặc nén các thực thể cần xử lý thành lô đặc:

~~~text
Tất cả ID:      [E0, E1, E2, E3, E4, E5, ...]
Health mask:    [ 1,  0,  0,  1,  0,  0, ...]
Active indices: [ 0,          3,         ...]
~~~

Hai cách tiếp cận lại có đánh đổi:

- **Duyệt chỉ số chọn lọc:** ít phần tử nhưng truy cập `x[index]`/`vx[index]` có thể rời rạc, phát sinh gather/cache miss.
- **Nén dữ liệu thành batch đặc:** tăng locality của kernel sau đó, nhưng phải copy/reorder dữ liệu và ánh xạ kết quả trở lại.
- **Quét liên tiếp với mask:** đơn giản và đôi khi nhanh khi nhiều phần tử được chọn, dù làm thêm công việc trên phần tử không chọn.

**Không có ngưỡng 1%, 10% hoặc 50% đúng cho mọi hệ thống.** Hiệu quả phụ thuộc mật độ, vị trí các phần tử được chọn, chi phí xử lý mỗi phần tử và chi phí tạo danh sách active. Hãy đo theo dữ liệu thực tế.

## 11. Dữ liệu được đọc cùng nhau nên cân nhắc nằm cùng nhóm

Mấu chốt không chỉ là “mỗi trường một mảng”, mà là **nhóm các trường theo mẫu sử dụng đồng thời**.

Ví dụ ba vòng lặp:

~~~text
Physics:   read x, y, vx, vy; write x, y
Damage:    read health, armor; write health
UI:        read displayName, health, team
~~~

Một thiết kế có thể tách:

~~~text
MotionChunk: x[], y[], vx[], vy[]
CombatChunk: health[], armor[]
Presentation: id -> {displayName, team}
~~~

Nhưng nếu hệ thống có một vòng lặp nóng thường xuyên đọc `health` và `armor` của **cùng entity**, AoS hai trường cũng có thể hợp lý. SoA và AoS có thể **phối hợp theo nhóm component**, không phải hai trường phái loại trừ nhau.

### Thêm một trường “lạnh” vào struct nóng

Nếu `Motion` ban đầu có `x, y, vx, vy` và sau đó được bổ sung `displayName` hoặc đường dẫn ảnh, vòng lặp chuyển động không cần chúng. Tùy ngôn ngữ và runtime, việc tăng kích thước struct hoặc thêm các trường tham chiếu có thể:

1. Giảm số phần tử nằm trên cùng một cache line.
2. Tăng lượng dữ liệu phải kéo vào cache khi quét.
3. Tăng số byte cần sao chép khi mảng tăng dung lượng.
4. Gây nhiều truy cập gián tiếp nếu xử lý có liên quan đến các object cấp phát rời.

Điểm quan trọng: **mô hình nghiệp vụ có thể phát triển mà không buộc layout nóng phát triển theo**. Tạo adapter chuyển dữ liệu sang một layout đủ cho kernel giúp tách hai mối quan tâm.

## 12. SIMD: bố trí hỗ trợ nhưng không thay thế thuật toán

SIMD (*Single Instruction, Multiple Data*) áp dụng cùng một thao tác cho nhiều phần tử dữ liệu. Một vòng lặp kiểu:

~~~text
for i = 0..N-1:
    x[i] = x[i] + vx[i] * dt
~~~

là **ứng viên phù hợp** vì công việc đồng dạng và truy cập các cột số tuần tự. Nhưng cần phân biệt:

- SoA **tạo thuận lợi** cho vector load và thao tác theo lane; nó không đảm bảo compiler/JIT sẽ vector hóa.
- Vòng lặp có **phụ thuộc dữ liệu giữa các lượt** hoặc lời gọi có tác dụng phụ có thể khó vector hóa.
- Dữ liệu **không căn chỉnh**, phần đuôi chưa đủ lane, aliasing giữa đầu vào/đầu ra và masked access cần được xử lý đúng.
- Nếu bài toán cần độ chính xác dấu phẩy động chặt chẽ, thay thứ tự cộng khi dùng vector reduction có thể làm khác kết quả do làm tròn.
- Nếu dữ liệu bị giới hạn bởi băng thông RAM, tăng số lane SIMD không nhất thiết tạo tốc độ tăng tương ứng.

Vì vậy, chiến lược hợp lý là **tách bước giải mã/kiểm tra dữ liệu khỏi kernel số học**, cung cấp buffer đã thỏa hợp đồng và dùng công cụ đo trên nền tảng thực tế.

### Tại sao batch có ích ngay cả khi không có SIMD?

Batching giúp:

1. Giảm overhead của việc gọi hàm nhỏ hoặc điều phối từng phần tử.
2. Giữ một tập dữ liệu trong cache đủ lâu để nhiều bước dùng chung.
3. Dồn bước kiểm tra/chuẩn hóa về một ranh giới, để kernel đơn giản hơn.
4. Cho phép phân chia các chunk độc lập cho nhiều worker khi quyền ghi rõ ràng.

Tuy nhiên batch lớn hơn không tự động tốt hơn: bộ nhớ tạm, độ trễ trước khi có kết quả và khả năng tận dụng cache cũng thay đổi.

## 13. ECS và tính đúng đắn khi các component thay đổi vị trí

Trong **Entity Component System**, một system thường duyệt các entity có tập component cụ thể. Ví dụ `MovementSystem` chỉ cần `Position` và `Velocity`; `CombatSystem` cần `Health` và `Armor`.

~~~mermaid
flowchart LR
    E["Entity IDs + thành phần"] --> M["Movement batch: Position / Velocity"]
    E --> C["Combat batch: Health / Armor"]
    E --> U["UI projection: tên / máu / đội"]
    M --> O["Trạng thái chuyển động"]
    C --> D["Trạng thái chiến đấu"]
    O --> P["Đồng bộ / xuất bản snapshot"]
    D --> P
    P --> U
~~~

Sơ đồ minh họa các góc nhìn vào một tập entity; không có nghĩa các system được tùy tiện ghi độc lập vào bản sao mà không phối hợp.

Các nguyên tắc bắt buộc:

- **Entity ID** không đồng nhất với hàng thứ `i` của một chunk.
- Khi xóa bằng **swap-remove**, phần tử cuối chuyển vào vị trí trống; mọi cột của cùng entity phải di chuyển đồng bộ.
- Khi phân loại lại entity vào archetype/chunk khác, các component đi kèm phải được ánh xạ và duy trì vòng đời đúng.
- **Generational handle** có thể giúp phát hiện slot cũ bị tái sử dụng, nhưng vẫn phải có cơ chế ánh xạ sang hàng dữ liệu hiện tại.
- Nếu hai system cùng ghi một component, phải có thứ tự, ownership hoặc đồng bộ; SoA không tự tạo an toàn luồng.

**Lợi ích DOP** là hợp đồng rõ: system chỉ đọc/ghi đúng những component nó khai báo cần, giúp dễ kiểm soát tính phụ thuộc, lên lịch thực thi và tối ưu truy cập hơn.

## 14. Điều kiện cập nhật: chi phí duy trì bố trí cũng là một phần workload

Một layout được tối ưu cho đọc có thể tốn công sức khi chèn, xóa hoặc đổi nhóm.

| Thao tác | AoS liên tiếp | SoA/chunk liên tiếp |
| --- | --- | --- |
| Thêm một bản ghi | Thêm một struct; có thể mở rộng/cấp phát lại | Thêm tương ứng vào mọi cột; phải giữ cùng số hàng. |
| Xóa giữ thứ tự | Dịch những struct phía sau | Dịch đồng bộ các cột phía sau. |
| Swap-remove | Dời struct cuối vào chỗ trống | Dời tất cả trường liên quan ở hàng cuối; cập nhật ánh xạ ID. |
| Sắp xếp theo một trường | Hoán vị cả struct | Áp dụng **cùng một permutation** cho mọi cột liên quan. |
| Thêm một trường mới | Thay struct, có thể thay kích thước và layout | Thêm cột, có thể giữ nguyên những cột khác. |
| Tra nhanh một thực thể | Có thể tra ID → index rồi đọc struct | Tra ID → row rồi đọc các cột cần. |

Ví dụ dữ liệu SoA trước và sau khi xóa `E-B` bằng swap-remove:

~~~text
Trước:
 id: [E-A, E-B, E-C]
 x:  [  1,   4,   7]
 vx: [  3,  -2,   0]

Xóa E-B, đưa E-C vào vị trí 1:
 id: [E-A, E-C]
 x:  [  1,   7]
 vx: [  3,   0]
~~~

Nếu chỉ sửa cột `id` và `x` nhưng quên `vx`, vòng lặp có thể dùng vận tốc của E-B cho E-C — một lỗi **không nhất thiết gây exception**. Do đó, hệ thống nên đóng gói thao tác thay đổi cấu trúc thành một hàm/transaction ở cấp bộ cột, không cho mỗi bên tự `splice` một cột riêng lẻ.

### Snapshot và quyền sở hữu bộ nhớ

Nếu vòng lặp tính toán đang duyệt `x[]` và `vx[]`, còn một worker khác sắp xếp lại `x[]`, kết quả có thể bị trộn hàng. Có thể chọn:

- **Pha cập nhật cấu trúc riêng:** ghi nhận thay đổi rồi áp dụng tại điểm đồng bộ.
- **Double buffering:** một buffer để đọc, một buffer để ghi và xuất bản sau khi hoàn tất.
- **Copy-on-write/versioned snapshot:** giữ ảnh chụp ổn định cho bên đọc.
- **Độc quyền sở hữu chunk:** chỉ một worker được ghi chunk trong một giai đoạn; công bố kết quả qua ranh giới rõ.

Mỗi chiến lược có chi phí bộ nhớ/độ trễ khác nhau. **Khả năng truy cập liên tiếp không thể bù cho vi phạm bất biến về quyền ghi.**

## 15. Khi trường thiếu, null và trạng thái không áp dụng

Giả sử có cột `temperature[]` nhưng một số entity không có cảm biến. Dùng `0` để đại diện cho cả “0 độ thật” và “không có số đo” sẽ đánh mất nghĩa dữ liệu.

Một cách là giữ cột giá trị và **validity bitmap**:

~~~text
temperature: [  0,  18,   0,  32 ]
valid:       [  1,   1,   0,   1 ]

Hàng 0: có số đo thật bằng 0
Hàng 2: không có số đo
~~~

Điểm cần phân biệt:

- **Giá trị thiếu:** không có số đo, không được coi là 0.
- **Giá trị NaN:** là một giá trị dấu phẩy động đặc biệt, không tự có nghĩa “missing” trừ khi hợp đồng đã quy định.
- **Không áp dụng:** có thể là trạng thái nghiệp vụ riêng, không nhất thiết giống dữ liệu chưa biết.
- **Giá trị mặc định:** chỉ được áp dụng ở ranh giới có quy tắc rõ ràng.

Khi vector hóa theo mask, hệ thống có thể bỏ qua những lane không hợp lệ hoặc dùng giá trị trung tính trong một phép tính cụ thể. Nhưng một lựa chọn trung tính phải **giữ đúng ý nghĩa phép tổng hợp**: với trung bình, cần cả tổng và số lượng phần tử hợp lệ; không thể cộng 0 rồi chia cho tổng số hàng nếu có giá trị thiếu.

Với dữ liệu **rất thưa**, lưu tất cả cột dày đặc có thể tốn bộ nhớ. Có thể cân nhắc sparse representation, danh sách ID có component đó hoặc chunk theo archetype. Khi đó lại phát sinh chi phí ánh xạ và truy cập gián tiếp. Chọn theo mật độ dữ liệu thực tế.

## 16. Từ bộ nhớ ứng dụng đến thiết kế dữ liệu bên ngoài

Không nên ép **API vận chuyển** hoặc **schema lưu trữ lâu dài** sao chép nguyên layout tối ưu của CPU.

Ví dụ một HTTP API có thể nhận:

~~~json
[
  { "id": "E-A", "x": 1, "vx": 3 },
  { "id": "E-B", "x": 4, "vx": -2 }
]
~~~

Bên trong, ứng dụng có thể chuyển thành:

~~~text
 ids: [E-A, E-B]
 x:   [1,   4]
 vx:  [3,  -2]
~~~

Hai biểu diễn phục vụ hai mối quan tâm khác nhau:

- **Wire/domain:** hợp đồng rõ, dễ tiến hóa, truyền, xác thực và liên hệ theo ID.
- **Layout nội bộ:** tối ưu theo vòng lặp đọc/ghi, có thể thay khi workload hoặc phần cứng đổi.

Tương tự trong hệ dữ liệu phân tích, **columnar storage** có thể giúp chỉ đọc vài cột cần cho truy vấn, còn **row-oriented storage** thuận tiện cho một số giao dịch cần nhiều cột của cùng hàng. Nhưng **định dạng database và layout trong RAM của một vòng lặp không phải cùng một tầng**; kỹ thuật tối ưu, thuật toán nén, bộ nhớ đệm và workload giao dịch có thể tạo đánh đổi khác nhau.

## 17. Đo hiệu năng trước khi kết luận

Một phép so sánh tốt cần trả lời: “Layout mới có cải thiện **thời gian của công việc thật** khi vẫn trả đúng kết quả không?”

### Quy trình đề xuất

1. **Xác định workload:** ví dụ cập nhật 500.000 entity mỗi frame, chỉ đọc/ghi `x,y,vx,vy`.
2. **Tạo dữ liệu đại diện:** đúng kích thước, mật độ active, mẫu thêm/xóa và phân bố truy cập.
3. **Chọn một bản tham chiếu dễ đúng:** AoS đơn giản hoặc hàm thuần trên bản ghi.
4. **Định nghĩa metric:** thời gian p50/p95, throughput, cấp phát, bộ nhớ đỉnh, cache misses, chi phí cập nhật cấu trúc và số byte truyền.
5. **Làm bản thử nghiệm:** SoA, hot/cold hoặc chunk, giữ cùng phép tính và hợp đồng độ chính xác.
6. **Đo tách và đo tổng:** kernel riêng, chi phí dựng layout/ánh xạ, chi phí convert/output, và toàn pipeline.
7. **Lặp lại và so trên cùng môi trường:** compiler/runtime, CPU, kích thước dữ liệu, cách khởi tạo và điều kiện chạy tương đương.

### Một bảng benchmark nên điền bằng dữ liệu thực

| Chỉ số | AoS | SoA / chunk | Ý nghĩa |
| --- | --- | --- | --- |
| Số entity | Cùng N | Cùng N | Bảo đảm tải giống nhau. |
| Trường thực sự dùng | `x,y,vx,vy` | `x,y,vx,vy` | Bảo đảm phép toán tương đương. |
| Thời gian kernel | Đo thực tế | Đo thực tế | Khả năng quét/tính thuần. |
| Thời gian chuyển layout | Đo | Đo | Không được bỏ chi phí adapter. |
| Bộ nhớ đỉnh | Đo | Đo | Bản sao, chunk và bảng ID. |
| Chi phí thêm/xóa/sắp xếp | Đo | Đo | Đánh đổi giữa đọc và cập nhật. |
| Sai khác kết quả | Chuẩn so sánh | Trong hợp đồng | Không đánh đổi sai số âm thầm. |
| Cache miss / bandwidth | Nếu công cụ hỗ trợ | Nếu công cụ hỗ trợ | Kiểm tra giả thuyết về locality. |

**Đừng điền số “SoA nhanh gấp ba” chỉ từ tỷ lệ byte danh nghĩa.** Nếu chỉ 15% thời gian của ứng dụng nằm trong kernel đã tối ưu, tổng tốc độ tăng của chương trình có thể khiêm tốn dù kernel nhanh hơn đáng kể.

### Những bẫy trong benchmark

- Chỉ đo input vài chục phần tử nằm trọn trong cache, rồi áp dụng cho hàng triệu phần tử.
- Chỉ đo kernel mà bỏ qua chi phí tạo cột trong mỗi request.
- Dùng `Float32Array` cho bản SoA nhưng dùng số 64 bit cho bản AoS, rồi tưởng hai bản cùng hợp đồng.
- Kết quả tính không được sử dụng, khiến compiler bỏ phép tính khi tối ưu.
- Không tính chi phí cập nhật `ID -> row` sau xóa/sắp xếp.
- Không kiểm tra kết quả khi có `NaN`, giá trị cận biên, tail, mask hoặc dữ liệu thưa.
- So sánh dưới tải không ổn định mà không ghi nhận biến động của CPU, bộ nhớ và nền tảng.

## 18. Các bất biến và kiểm thử quan trọng

Mỗi phép chuyển đổi layout nên có kiểm thử giữ đúng dữ liệu, không chỉ kiểm thử tốc độ.

| Bất biến | Kiểm tra |
| --- | --- |
| **Độ dài cột** | Mọi cột của cùng batch có số hàng logic như nhau. |
| **Danh tính không đổi** | Mỗi ID trong snapshot xuất hiện đúng một lần. |
| **Cột đồng bộ** | `x[i]`, `vx[i]` thuộc cùng ID tại vị trí `i`. |
| **Không mất dữ liệu sau hoán vị** | Tập ID trước và sau bằng nhau; mỗi trường đi cùng ID. |
| **Không có tham chiếu cũ sai** | Nếu index thay đổi, ánh xạ `ID -> index` được sửa hoặc xây lại. |
| **Kiểu số đúng** | Chuyển từ number sang float32/float64 tuân theo hợp đồng độ chính xác. |
| **Thiếu/null được giữ nghĩa** | Mask, số lượng hợp lệ và chính sách null rõ ràng. |
| **Mutation có quyền sở hữu** | Bên đọc không thấy cột trong trạng thái đang thay đổi dở. |
| **Output đúng phạm vi** | Projection dùng ID đúng; không tạo thừa hay bỏ sót thực thể. |

Một kiểm tra nhỏ trên ví dụ TypeScript:

~~~typescript
const inputColumns = buildMotionColumns(agents);
const outputColumns = integrateMotion(inputColumns, 0.5);
const reconstructed = projectUpdatedAgents(agents, outputColumns);

console.assert(reconstructed.length === agents.length);
console.assert(reconstructed[0].id === "E-A");
console.assert(reconstructed[0].x === 2.5);
console.assert(reconstructed[1].id === "E-B");
console.assert(reconstructed[1].x === 3);
console.assert(reconstructed[2].x === 7);
console.assert(agents[0].x === 1); // bản gốc không bị sửa
~~~

Với số thực không biểu diễn chính xác được, thay kiểm tra bằng bằng tuyệt đối bởi ngưỡng sai số được công bố. Ví dụ minh họa dùng các giá trị đơn giản để việc đọc kết quả rõ ràng.

### Kiểm tra khi sắp xếp hoặc lọc batch

Hãy tạo một phép hoán vị `p` và áp dụng **cùng `p` cho mọi cột**, rồi xây lại bảng `ID -> row`. Nếu `id` và `x` được sắp theo hai tiêu chí riêng, hệ thống có thể nối nhầm vị trí một cách im lặng. Tương tự, khi lọc bỏ một entity, phải lọc mọi cột liên quan theo **cùng một mask** hoặc xây lại đúng ánh xạ ID.

## 19. Các sai lầm cần tránh

| Sai lầm | Vì sao nguy hiểm | Giải pháp |
| --- | --- | --- |
| Chọn SoA chỉ vì nghe nói nhanh | Có thể làm các truy vấn theo bản ghi chậm hơn và tăng chi phí cập nhật | Bắt đầu từ ma trận trường đọc/ghi và profiling. |
| Đọc mọi trường trong vòng lặp chỉ vì object đã có | Tăng working set và lượng dữ liệu qua cache | Tách hot/cold hoặc projection đủ dùng. |
| Đồng nhất object JavaScript với một `struct` C++ | Hai runtime có bảo đảm vật lý khác nhau | Xác định kiểu container và engine cụ thể. |
| Sắp xếp một cột nhưng quên các cột khác | Nhầm thuộc tính giữa thực thể | Áp dụng cùng permutation/transaction ở cấp batch. |
| Dùng chỉ mục mảng làm ID lâu dài | Xóa/sắp xếp làm index trỏ sang thực thể khác | Dùng ID ổn định và ánh xạ sang row hiện tại. |
| Chuyển sang `Float32Array` mà không xét sai số | Có thể thay đổi giá trị miền và tính toán | Công bố kiểu/độ chính xác và kiểm tra chuyển đổi. |
| Dùng 0 thay cho dữ liệu thiếu | Không phân biệt số đo 0 và không có số đo | Giữ validity mask hoặc kiểu biểu diễn tương ứng. |
| Kỳ vọng mọi vòng lặp trên SoA được SIMD | Phụ thuộc compiler, aliasing, nhánh và ISA | Xem báo cáo compiler/profiling hoặc benchmark. |
| Đo chỉ phép cộng mà không đo chi phí chuyển layout | Có thể tối ưu cục bộ nhưng làm ứng dụng chậm hơn | Đo end-to-end với dữ liệu thực. |
| Để hai worker sửa chung cột khi đang duyệt | Race condition và dữ liệu lệch hàng | Chia quyền ghi, snapshot hoặc điểm đồng bộ. |

## 20. Bài tập vận dụng

### Bài tập 1 — Xác định trường nóng

Một hệ thống có bản ghi `Player(id, x, y, vx, vy, health, name, avatarUrl)`. Mỗi khung hình có 200.000 người chơi ảo cần cập nhật chuyển động; mỗi giây chỉ vài trăm người được mở bảng hồ sơ.

**Câu hỏi:** Trường nào cần nằm trong layout cho vòng chuyển động? Có cần kéo `name` và `avatarUrl` vào batch không?

*Gợi ý:* Vòng chuyển động cần `x, y, vx, vy`. Tên và URL không cần trong kernel; nên cân nhắc hot/cold split hoặc projection metadata theo ID. Vẫn cần chính sách giữ đúng ID khi hàng di chuyển.

### Bài tập 2 — Tính dữ liệu danh nghĩa

Một `struct` có sáu số `float32`. Kernel chỉ đọc hai trường và ghi lại một trong hai trường. Bỏ qua padding và chi tiết cache, sáu trường chiếm bao nhiêu byte mỗi bản ghi? Hai trường nguồn chiếm bao nhiêu byte?

**Đáp án:** Sáu trường × 4 = **24 byte**; hai trường nguồn × 4 = **8 byte**. Tỉ lệ 8/24 không phải phép đo lượng RAM thực sự tiết kiệm khi chuyển sang SoA, và ghi giá trị mới còn có lưu lượng bổ sung.

### Bài tập 3 — Phần tử chọn lọc

Chỉ 2% trong một triệu entity đang hoạt động. Vì sao quét đầy đủ mọi cột mỗi frame có thể lãng phí? Việc chỉ duyệt mảng chỉ số active có nhất thiết nhanh hơn không?

*Gợi ý:* Có thể quét thừa 98% entity, nhưng active indices lại gây truy cập rời rạc và cache misses. Một batch đặc có thể hữu ích nếu kernel đủ nặng để bù chi phí compact/merge. Hãy đo các phương án.

### Bài tập 4 — Bố trí có nhiều truy vấn

Một vòng physics đọc `x,y,vx,vy`; vòng render đọc `x,y,color`; bảng điểm đọc `name,health,team`. Hãy đề xuất một phương án layout và nói rõ chi phí đồng bộ.

*Gợi ý:* Có thể giữ cột chuyển động nóng, projection render theo batch và metadata cho UI. Đừng sao chép trạng thái không cần thiết; nếu nhiều projection có cùng vị trí, xác định nguồn sự thật, phiên bản và thời điểm cập nhật.

### Bài tập 5 — Lỗi sau xóa

Ba cột `id, x, vx` lần lượt là `[A,B,C]`, `[1,4,7]`, `[3,-2,0]`. Xóa B bằng swap-remove. Hãy viết kết quả đúng và cho biết bảng `ID -> row` phải như thế nào.

**Đáp án:**

~~~text
id: [A, C]
x:  [1, 7]
vx: [3, 0]
index: A -> 0, C -> 1
~~~

Không thể chỉ xóa phần tử ở cột `id`; mọi trường của C phải cùng chuyển về vị trí 1.

### Bài tập 6 — Chuyển kiểu số

Một ứng dụng quản lý giá tiền chính xác đang dùng số nguyên đơn vị nhỏ nhất và cần tính tổng không mất một đơn vị. Có nên tự động chuyển toàn bộ thành `Float32Array` chỉ để dễ SIMD?

*Gợi ý:* Không. Phải giữ hợp đồng chính xác của số tiền. `float32` không biểu diễn chính xác mọi số nguyên lớn; tối ưu không được thay đổi nghĩa dữ liệu. Xem xét kiểu số nguyên/decimal phù hợp hoặc thuật toán khác, rồi đo.

### Bài tập 7 — Phân biệt benchmark

Một microbenchmark cho thấy kernel SoA nhanh hơn, nhưng API xử lý một request có 40 bản ghi lại chậm hơn khi sử dụng SoA. Hãy đưa ra hai giả thuyết.

*Gợi ý:* Chi phí tạo typed array, validate, copy và ánh xạ trở lại lớn hơn lợi ích ở kích thước nhỏ; hoặc các bản ghi đã nằm trong cache nên vòng lặp ban đầu không bị giới hạn băng thông. Đo riêng kernel, conversion và toàn request.

## 21. Tổng kết

- **Bắt đầu từ các trường được đọc/ghi trong vòng lặp thật**, tần suất và kiểu truy cập; đừng bắt đầu từ tên mẫu thiết kế.
- **AoS** tiện khi cần nhiều thuộc tính của một bản ghi; **SoA** có thể giảm dữ liệu không cần chạm tới khi quét một số cột; **AoSoA/chunk** là lựa chọn trung gian hữu ích trong một số workload.
- **Hot/cold split** giữ các trường nóng gần phép tính, để metadata ít dùng không chiếm working set; nhưng cần duy trì quan hệ bằng ID và hợp đồng nhất quán.
- **Cache, băng thông, selectivity, tần suất cập nhật và chi phí chuyển layout** quyết định hiệu năng thực. Tỷ lệ byte danh nghĩa không phải hệ số tăng tốc đã được chứng minh.
- **ECS, xử lý theo lô và SIMD** hưởng lợi từ dữ liệu có bố trí phù hợp, nhưng không thay thế kiểm tra kiểu, độ chính xác, mask, quyền ghi và tính nhất quán của các cột.
- **Hợp đồng logic phải độc lập với layout vật lý.** Có thể chuyển giữa domain records và bộ cột nội bộ, miễn các phép biến đổi giữ đúng ID, ngữ nghĩa trường, độ chính xác và vòng đời.
- **Chọn bằng số liệu:** viết giả thuyết về locality, kiểm thử tính đúng, đo cả kernel lẫn end-to-end, rồi mới giữ tối ưu có lợi trong môi trường thực tế.

**Câu hỏi chốt:** Nếu nhìn vào vòng lặp quan trọng nhất của hệ thống, bạn có thể **gạch chân đúng những trường được đọc/ghi, giải thích vì sao chúng nên nằm cùng hoặc tách vùng bộ nhớ, và đưa ra phép đo thực tế chứng minh lựa chọn đó đúng** hay không?
