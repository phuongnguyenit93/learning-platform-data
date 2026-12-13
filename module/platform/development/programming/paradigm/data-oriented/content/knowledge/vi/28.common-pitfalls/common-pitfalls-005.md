# Chọn SoA dù phần lớn thao tác luôn cần toàn bộ bản ghi

Trong tài liệu về tối ưu hiệu năng, **Structure of Arrays (SoA)** thường xuất hiện cùng các khái niệm *cache locality*, xử lý theo lô và **SIMD**. Điều đó dễ dẫn đến một suy luận quá nhanh: “Dữ liệu càng lớn thì càng nên chuyển mọi bản ghi sang các mảng cột.” Thực tế, **SoA chỉ là một cách bố trí**, và cách bố trí có lợi hay không phụ thuộc vào **trường nào được truy cập, theo thứ tự nào, bao nhiêu lần và phải trả chi phí gì để duy trì dữ liệu**.

Giả sử ứng dụng quản lý các đối tượng mô phỏng với tọa độ, vận tốc, khối lượng, trạng thái hoạt động và ID. Mỗi lượt xử lý cần **tất cả các trường của cùng một đối tượng**, sau đó trả về một bản ghi đầy đủ. Nếu chia mỗi trường thành một mảng riêng, một lần xử lý đối tượng có thể phải đọc từ nhiều vùng nhớ độc lập, tra lại ID và cuối cùng ghép các cột thành object để trả cho API. Trong khi đó, một mảng cấu trúc (**Array of Structures — AoS**) có thể giữ những trường liên quan gần nhau và làm đường xử lý dễ hiểu hơn.

Đây là một **lỗi thường gặp** khi áp dụng **Data Oriented Programming (DOP)**: nhầm **lập trình hướng dữ liệu** với **bắt buộc sử dụng SoA ở mọi nơi**. DOP nhấn mạnh hợp đồng dữ liệu rõ, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi biểu diễn và lựa chọn layout có cơ sở từ workload. Nó không có một quy tắc rằng layout cột luôn thắng layout hàng. Bài này phân tích phản ví dụ, điều kiện ngoại lệ, cách đo, kiểm thử và các lựa chọn lai như AoSoA hoặc ECS để đưa ra quyết định đúng.

> **Nguyên tắc:** Nếu phần lớn thao tác thường xuyên dùng **toàn bộ bản ghi**, hãy xem AoS hoặc một bố trí lai là **ứng viên nghiêm túc**. Chỉ chọn SoA sau khi xác minh rằng lợi ích quét cột, vectorization, nén hoặc tái sử dụng dữ liệu **đủ bù chi phí truy cập nhiều cột, chuyển đổi, đồng bộ và tái dựng bản ghi**.

## 1. Đừng coi AoS và SoA là hai “trường phái” đối lập

Hai cách tổ chức dữ liệu có thể biểu diễn **cùng một hợp đồng logic**:

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  mass: number;
  active: boolean;
}>;
```

Trong **AoS**, các trường của một thực thể được nhóm thành một bản ghi. Trong **SoA**, các giá trị cùng loại được nhóm thành một cột.

```text
AoS — dữ liệu theo hàng:

 [id x y vx vy mass active]  [id x y vx vy mass active]  ...
 |----- particle 0 ------|  |----- particle 1 ------|

SoA — dữ liệu theo cột:

 id[]:      [id0, id1, id2, ...]
 x[]:       [ x0,  x1,  x2, ...]
 y[]:       [ y0,  y1,  y2, ...]
 vx[]:      [vx0, vx1, vx2, ...]
 vy[]:      [vy0, vy1, vy2, ...]
 mass[]:    [ m0,  m1,  m2, ...]
 active[]:  [ a0,  a1,  a2, ...]
```

Ở AoS, truy cập bản ghi `i` thường bắt đầu bằng một vị trí/hàng rồi đọc các field của hàng đó. Ở SoA, thao tác trên bản ghi `i` phải lấy **cùng một chỉ số `i` ở nhiều cột**. Nếu chỉ đọc `x` và `vx` cho **mọi phần tử**, SoA có thể tránh mang theo `mass`, `id` hoặc metadata không cần dùng. Nếu luôn đọc cả bảy trường, lợi thế “không tải trường vô ích” có thể không còn.

**Điểm tinh tế về ngôn ngữ:** `std::vector<Particle>` trong C++ đặt các cấu trúc `Particle` liên tiếp theo quy tắc layout/ABI của C++; còn `Particle[]` trong JavaScript là **mảng tham chiếu tới các object**, không bảo đảm byte của mỗi object nằm sát byte của object kế tiếp. Vì vậy, “AoS có locality tốt hơn” phải được xét theo **biểu diễn thật của runtime**, không suy từ hình vẽ cho mọi ngôn ngữ.

## 2. Nhận diện kiểu truy cập: theo hàng hay theo cột?

Câu hỏi quan trọng nhất không phải “có bao nhiêu bản ghi?”, mà là **mỗi thao tác cần những trường nào**:

| Workload | Dạng truy cập chủ đạo | Ứng viên cần thử |
|---|---|---|
| Lấy một bản ghi theo ID rồi hiển thị tất cả trường | Tập trung **một hàng**, đọc gần đủ field | AoS/row store, index tới bản ghi. |
| Cập nhật một thực thể bằng toàn bộ trạng thái của nó | Đọc và sửa nhiều field của cùng hàng | AoS hoặc chunk giữ các field gần nhau. |
| Tạo DTO JSON đầy đủ cho từng thực thể | Gom toàn bộ field theo hàng | AoS thường thuận tiện; SoA có chi phí ghép hàng. |
| Cộng riêng tất cả giá trị `secondsSpent` | Quét **một cột** trên n hàng | SoA/columnar hoặc projection. |
| Cập nhật `x += vx * dt` cho mọi entity | Quét **hai cột** trong một vòng | SoA/AoSoA đáng thử, SIMD có thể hữu ích. |
| Lọc theo ID rồi lấy vài hàng, mỗi hàng nhiều field | Tra cứu ngẫu nhiên và đọc bản ghi đầy đủ | Index + AoS/chunk hoặc kho row-oriented. |
| Chạy 20 kernel khác nhau, mỗi kernel chỉ cần 1–2 field | Tái sử dụng các cột qua nhiều lượt | SoA/AoSoA đáng thử nếu chi phí xây cột được khấu hao. |
| Quét nhiều bản ghi, phép tính dùng **mọi cột số** | Nhiều luồng quét song song, có thể vectorize | Phải benchmark cả AoS, SoA và AoSoA; không kết luận trước. |

**“Phần lớn thao tác” phải được định nghĩa theo chi phí hoặc tần suất**, không chỉ đếm số hàm trong mã nguồn. Có thể 90% tên hàm đọc đủ bản ghi nhưng chạy rất hiếm, trong khi 10% hàm quét hai cột chiếm 95% CPU. Khi đó, SoA vẫn có thể rất đáng giá. Ngược lại, nếu 95% traffic là lookup và trả row đầy đủ, chuyển sang SoA chỉ để tăng tốc một dashboard chạy mỗi đêm có thể là quyết định tốn kém.

## 3. Vì sao AoS có thể hợp lý khi luôn đọc toàn bộ bản ghi?

Hãy xét một mảng C++ có các `struct` kích thước tương đối nhỏ. Nếu chương trình truy cập từng bản ghi theo thứ tự và dùng gần hết field, nó có thể tận dụng các byte được tải cùng **cache line**. Một số ưu điểm tiềm năng:

1. **Các field cùng entity gần nhau.** Ít phải điều phối nhiều con trỏ cột cho một thao tác row-centric.
2. **Bản ghi hoàn chỉnh thuận tiện cho API.** Không phải ghép một object/`struct` từ nhiều cột ở mỗi lượt truy vấn.
3. **Sửa/xử lý một hàng dễ kiểm soát.** Các field liên quan có thể được xây thành một giá trị mới rồi công bố nhất quán.
4. **Index theo ID thường trỏ được tới một bản ghi.** Sau khi tìm đúng hàng, dữ liệu liên quan có thể nằm trong ít vùng nhớ hơn.
5. **Đơn giản về bất biến.** Không cần luôn kiểm tra `id[i]`, `x[i]` và `mass[i]` có đang cùng thuộc một entity sau xóa/di chuyển hay không.

Tuy nhiên, AoS **không tự động nhanh**. Có thể có **padding**, field lạnh nằm xen giữa field nóng, object phân tán trên heap, pointer chasing hoặc kích thước struct vượt quá vài cache line. Một mảng `struct` lớn chứa nhiều field ít dùng cũng có thể tải lượng byte không cần thiết.

Vì vậy, ưu điểm của AoS trong bài này là **khả năng phù hợp với truy cập theo bản ghi đầy đủ**, không phải một bảo đảm tốc độ có thể suy ra mà không đo.

## 4. Khi SoA gây thêm công việc cho thao tác full-record

Với mỗi bản ghi `i`, một phép tính cần `x[i]`, `y[i]`, `vx[i]`, `vy[i]`, `mass[i]`, `active[i]` và `id[i]`. SoA có thể phải:

- Đọc từ **nhiều mảng** tại cùng chỉ số; những cache line chứa chúng có thể nằm ở các vùng nhớ độc lập.
- Duy trì **độ dài và thứ tự** mọi cột, cùng ánh xạ ID → slot.
- Khôi phục thành bản ghi `{id,x,y,vx,vy,mass,active}` nếu caller/API yêu cầu row.
- Đồng bộ cập nhật khi một entity đổi nhóm, bị xóa, chuyển chunk hoặc thay schema.
- Giữ nhiều buffer cùng tồn tại khi resize, snapshot hoặc chuyển đổi.

Với **truy cập ngẫu nhiên một row**, thay vì có một record tại một địa chỉ logic, SoA có thể gây truy cập vào nhiều vùng cache độc lập. Trong workload này, chi phí của nhiều cache miss hoặc TLB miss có thể đáng kể.

Nhưng với **quét tuần tự n rất lớn**, phần cứng có thể prefetch nhiều cột; compiler có thể vectorize các phép toán qua các mảng riêng; SoA có thể giảm padding và cho phép nén cột. Do đó **“cần mọi field” không phải bằng chứng SoA chắc chắn chậm**. Nó chỉ loại bỏ một lý do thường được dùng để mặc định SoA tốt hơn: tránh đọc những field không sử dụng.

## 5. Cache line, padding và lưu lượng bộ nhớ: lập luận đúng phạm vi

Giả sử một ví dụ C++ có năm trường `float`, một `uint32_t` và một `uint8_t`. Payload logic là:

```text
5 × 4 byte float     = 20 byte
1 × 4 byte uint32_t  =  4 byte
1 × 1 byte uint8_t   =  1 byte
----------------------------
Tổng payload logic  = 25 byte
```

Nhưng `sizeof(Particle)` **có thể lớn hơn 25 byte** vì padding/alignment theo ABI. Không được lấy tổng kích thước trường để kết luận kích thước một `struct` hoặc số byte thật sự truyền qua DRAM.

Một SoA kiểu nguyên thủy có thể giữ đúng **25 byte payload logic/phần tử** trong các cột tương ứng (chưa tính buffer header, khả năng làm tròn capacity, ID mapping và metadata). Khi xử lý mọi field, **cả AoS lẫn SoA đều phải xử lý giá trị logic tương ứng**; khác biệt thực tế đến từ padding, số luồng truy cập, cache line utilization, khả năng vector hóa, chính sách ghi và cấp phát.

Một ví dụ với **cache line 64 byte** (chỉ là giả định minh họa): một bản ghi AoS nhỏ có thể dùng một hoặc một vài line; SoA truy cập cùng chỉ số ở bảy cột có thể đụng tới các line thuộc bảy vùng. Nhưng **mỗi line của SoA chứa nhiều phần tử liên tiếp**, nên khi lặp tuần tự, chi phí line đó có thể được khấu hao qua nhiều iteration. Không được tính “bảy cache miss cho mỗi entity” một cách máy móc.

**Kết luận có thể kiểm tra:** nếu thao tác là lookup ngẫu nhiên từng row, locality theo hàng có thể lợi. Nếu thao tác là quét nhiều triệu phần tử qua một vài cột, locality theo cột có thể lợi. Nếu là quét tuần tự **mọi cột**, cần đo vì SIMD/padding/prefetch có thể làm kết quả khác trực giác.

## 6. Ví dụ C++: mảng cấu trúc thực sự liên tục trong bộ nhớ

Trong C++17, một `std::vector<Particle>` lưu các phần tử `Particle` liên tục theo thứ tự; điều đó rõ ràng hơn `Array<object>` của JavaScript về bố trí các bản ghi.

```cpp
#include <cstdint>
#include <iostream>
#include <vector>

struct Particle {
    std::uint32_t id;
    float x, y;
    float vx, vy;
    float mass;
    std::uint8_t active;
};

std::vector<Particle> stepAoS(
    const std::vector<Particle>& source, float dt
) {
    std::vector<Particle> result;
    result.reserve(source.size());

    for (const Particle& p : source) {
        Particle next = p; // Bản ghi kết quả hoàn chỉnh.
        if (p.active != 0) {
            const float factor = dt / p.mass; // Hợp đồng: mass > 0.
            next.x = p.x + p.vx * factor;
            next.y = p.y + p.vy * factor;
        }
        result.push_back(next);
    }
    return result;
}

int main() {
    std::vector<Particle> items = {
        {1, 1.0f, 2.0f, 3.0f, 4.0f, 2.0f, 1},
        {2, 5.0f, 6.0f, 1.0f, 1.0f, 1.0f, 0}
    };
    const auto next = stepAoS(items, 0.5f);
    std::cout << next[0].x << ", " << next[1].x << '\n';
    // 1.75, 5
}
```

Phép tính là mô phỏng đơn giản `position += velocity * dt / mass`, không phải mô hình cơ học tổng quát. Mọi `mass` phải **dương và hữu hạn** trước khi gọi kernel; `active` biểu diễn 0 hoặc 1. Kết quả không sửa dữ liệu nguồn, phù hợp cách tách phép biến đổi trong DOP.

**Không suy từ việc các struct liên tục rằng CPU sẽ luôn chỉ cần một cache line**. Kích thước struct, alignment, số entity, cách compiler phát lệnh và tỷ lệ dữ liệu được dùng đều ảnh hưởng hiệu năng.

## 7. Cùng thuật toán với SoA: đọc được gì từ mã?

Một SoA tương ứng có thể được mô tả bằng các vector riêng:

```cpp
struct ParticlesSoA {
    std::vector<std::uint32_t> id;
    std::vector<float> x, y, vx, vy, mass;
    std::vector<std::uint8_t> active;
};

ParticlesSoA stepSoA(const ParticlesSoA& p, float dt) {
    const std::size_t n = p.id.size();
    // Trong sản xuất: xác thực chiều dài mọi cột và mass.
    ParticlesSoA out = p; // Minh họa đơn giản: sao chép mọi cột.

    for (std::size_t i = 0; i < n; ++i) {
        if (p.active[i] == 0) continue;
        const float factor = dt / p.mass[i];
        out.x[i] = p.x[i] + p.vx[i] * factor;
        out.y[i] = p.y[i] + p.vy[i] * factor;
    }
    return out;
}
```

Ở đây, `out = p` **sao chép toàn bộ các vector**. Đó là một lựa chọn dễ hiểu để giữ bất biến nguồn, nhưng không phải triển khai tối ưu duy nhất. Có thể tạo cột `x`, `y` mới và dùng chung các cột bất biến, hoặc cho phép writer sở hữu riêng buffer đích rồi ghi trực tiếp. Nếu so microbenchmark C++ mà một bên copy toàn bộ SoA còn bên kia chỉ copy những field cần thiết, chúng ta phải nói rõ **hợp đồng ownership của output** và công việc thực sự được đo.

Phép tính còn dùng cùng chỉ số trên bảy cột. Nó có thể vectorize tốt hơn hoặc kém hơn AoS tùy trường hợp. **Nhìn vào mã không đủ để kết luận**; nên dùng compiler vectorization diagnostics, profiling và benchmark ở các kích thước khác nhau.

## 8. Phản ví dụ kinh điển: chuyển AoS sang SoA mỗi request rồi dựng row lại

Một API có dữ liệu gốc dạng row thường làm:

```text
Request
   |
   v
Đọc/giải mã -> ProgressRow[] (AoS)
   |
   +--- Đường A: xử lý các row -> serialize DTO -> response
   |
   +--- Đường B: chuyển sang cột -> kernel SoA
                                  -> dựng lại từng row
                                  -> serialize DTO -> response
```

Đường B trả thêm chi phí **xây cột và ghép lại bản ghi**, dù kernel ở giữa có thể nhanh. Nếu tất cả API consumer đều cần **đầy đủ field của từng row** và mỗi request chỉ chạy một kernel, lợi ích không được khấu hao.

Một mô hình thời gian đơn giản:

```text
T_AoS = T_read + T_row_kernel + T_serialize_rows

T_SoA = T_read + T_convert_to_columns
                + T_column_kernel
                + T_materialize_rows
                + T_serialize_rows
```

Nếu hai phương án có điều kiện I/O, validation và output giống nhau, đường SoA chỉ thắng khi **tiết kiệm của kernel** lớn hơn **chi phí chuyển đổi + dựng row** (và tác động phát sinh lên GC, cache, bộ nhớ, đồng bộ).

Ngược lại, nếu dữ liệu **vốn ở dạng cột** từ storage, không còn bước convert của request; hoặc nếu cùng cột phục vụ **nhiều kernel** trước khi cần output, SoA có thể hoàn toàn hợp lý. Tránh dùng một tình huống lãng phí để suy rằng mọi hệ cột đều kém.

## 9. Ví dụ Node.js: cùng một hợp đồng, hai bố trí dữ liệu

Để thấy chi phí quan sát được, ta xây một ví dụ **Node.js 20+** không cần thư viện bên ngoài. Dữ liệu logic gồm `id, x, y, vx, vy, mass, active`. Một lượt cập nhật tính vị trí mới theo cùng công thức, rồi hệ thống trả về **đầy đủ bản ghi**.

**Quy tắc tính**:

- Với `active === true`: `factor = dt / mass`, `x' = x + vx × factor`, `y' = y + vy × factor`.
- Với `active === false`: giữ nguyên `x` và `y`.
- `id`, `vx`, `vy`, `mass` và `active` phải được giữ nguyên ở đầu ra.
- Không sửa input; mọi bản ghi nguồn có `mass > 0`, mọi số đều hữu hạn.
- Dùng `Float64Array` để giảm khác biệt độ chính xác với `number` của JavaScript trong ví dụ này.

Ta đo riêng **kernel** với dữ liệu đã được chuẩn bị, và **pipeline** có cả việc chuyển sang cột, cập nhật, tái dựng row và tạo JSON. Ví dụ không mô phỏng database hoặc mạng thực.

### Mã hoàn chỉnh `compare-layouts.mjs`

```js
// compare-layouts.mjs — Node.js 20+
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const n = Number(process.argv[2] ?? 50_000);
const dt = 0.5;
if (!Number.isSafeInteger(n) || n < 1000 || n > 300_000) {
  throw new Error("Dùng: node compare-layouts.mjs <n 1000..300000>");
}

function makeRows(count) {
  const rows = new Array(count);
  for (let i = 0; i < count; i++) {
    rows[i] = {
      id: i + 1,
      x: (i % 97) + 0.25,
      y: (i % 53) - 0.5,
      vx: (i % 7) - 3,
      vy: (i % 9) - 4,
      mass: (i % 10) + 1,
      active: i % 5 !== 0
    };
  }
  return rows;
}

function toColumns(rows) {
  const size = rows.length;
  const cols = {
    id: new Uint32Array(size),
    x: new Float64Array(size),
    y: new Float64Array(size),
    vx: new Float64Array(size),
    vy: new Float64Array(size),
    mass: new Float64Array(size),
    active: new Uint8Array(size)
  };
  for (let i = 0; i < size; i++) {
    const p = rows[i];
    // Đầu vào đã được tạo và xác thực theo hợp đồng ở ranh giới.
    cols.id[i] = p.id;
    cols.x[i] = p.x;
    cols.y[i] = p.y;
    cols.vx[i] = p.vx;
    cols.vy[i] = p.vy;
    cols.mass[i] = p.mass;
    cols.active[i] = p.active ? 1 : 0;
  }
  return cols;
}

function toRows(cols) {
  const size = cols.id.length;
  const result = new Array(size);
  for (let i = 0; i < size; i++) {
    result[i] = {
      id: cols.id[i],
      x: cols.x[i],
      y: cols.y[i],
      vx: cols.vx[i],
      vy: cols.vy[i],
      mass: cols.mass[i],
      active: cols.active[i] !== 0
    };
  }
  return result;
}

function stepAoS(rows, timestep) {
  const result = new Array(rows.length);
  for (let i = 0; i < rows.length; i++) {
    const p = rows[i];
    const factor = p.active ? timestep / p.mass : 0;
    result[i] = {
      id: p.id,
      x: p.x + p.vx * factor,
      y: p.y + p.vy * factor,
      vx: p.vx,
      vy: p.vy,
      mass: p.mass,
      active: p.active
    };
  }
  return result;
}

function stepSoA(cols, timestep) {
  const size = cols.id.length;
  const x = new Float64Array(size);
  const y = new Float64Array(size);
  for (let i = 0; i < size; i++) {
    const factor = cols.active[i] !== 0
      ? timestep / cols.mass[i] : 0;
    x[i] = cols.x[i] + cols.vx[i] * factor;
    y[i] = cols.y[i] + cols.vy[i] * factor;
  }
  // Chỉ x,y đổi; các cột còn lại được chia sẻ như dữ liệu bất biến.
  return { ...cols, x, y };
}

function endpointAoS(rows) {
  return JSON.stringify(stepAoS(rows, dt));
}

function endpointSoA(rows) {
  // Conversion và materialization nằm TRONG phép đo pipeline.
  return JSON.stringify(toRows(stepSoA(toColumns(rows), dt)));
}

function nearestRank(sorted, fraction) {
  return sorted[Math.max(0, Math.ceil(fraction * sorted.length) - 1)];
}

function summarizeTimes(samples) {
  const sorted = [...samples].sort((a, b) => a - b);
  return {
    count: sorted.length,
    medianMs: Number(nearestRank(sorted, 0.5).toFixed(3)),
    p95Ms: Number(nearestRank(sorted, 0.95).toFixed(3)),
    minMs: Number(sorted[0].toFixed(3)),
    maxMs: Number(sorted[sorted.length - 1].toFixed(3))
  };
}

const rows = makeRows(n);
const cols = toColumns(rows);
const expected = stepAoS(rows, dt);
assert.deepStrictEqual(toRows(stepSoA(cols, dt)), expected);
assert.strictEqual(endpointSoA(rows), endpointAoS(rows));

const cases = [
  { name: "kernel_AoS_full_record", run: () => stepAoS(rows, dt) },
  { name: "kernel_SoA_columns", run: () => stepSoA(cols, dt) },
  { name: "pipeline_AoS_rows_JSON", run: () => endpointAoS(rows) },
  { name: "pipeline_SoA_convert_rows_JSON", run: () => endpointSoA(rows) }
];

// Cùng số lượt warm-up; không trộn cold start với steady state.
for (let warm = 0; warm < 8; warm++) {
  for (const item of cases) item.run();
}

const times = Object.fromEntries(cases.map(item => [item.name, []]));
let sink = 0; // Tiêu thụ kết quả, tránh đo một phép tính không quan sát.

for (let round = 0; round < 20; round++) {
  const order = round % 2 === 0 ? cases : [...cases].reverse();
  for (const item of order) {
    const start = performance.now();
    const output = item.run();
    const elapsed = performance.now() - start;
    times[item.name].push(elapsed);

    if (typeof output === "string") {
      sink += output.length;
    } else if (Array.isArray(output)) {
      sink += output.length + output[0].x;
    } else {
      sink += output.x.length + output.x[0];
    }
  }
}

console.log(JSON.stringify({
  n,
  firstExpected: expected[0],
  metrics: Object.fromEntries(
    cases.map(item => [item.name, summarizeTimes(times[item.name])])
  ),
  sink
}, null, 2));
```

Chạy từ thư mục chứa file minh họa:

```text
node --version
node compare-layouts.mjs 1000
node compare-layouts.mjs 50000
node compare-layouts.mjs 200000
```

Chương trình **không đưa ra kết quả tốc độ định sẵn**. Nó in ra thời gian được quan sát trên runtime/máy hiện tại. **20 mẫu trong một process không đủ để khẳng định p95/p99 có ý nghĩa thống kê mạnh**; chúng phục vụ mục tiêu học cách đo theo hai ranh giới. Với quyết định sản xuất cần nhiều process độc lập, dữ liệu đại diện, profiler CPU/GC và phép đo end-to-end.

## 10. Vì sao không được so chéo hai ranh giới benchmark?

Đây là bốn phép đo khác nhau:

| Tên | Đã có dữ liệu dạng nào ở đầu vùng đo? | Đã đo gì? |
|---|---|---|
| `kernel_AoS_full_record` | `Particle[]` | Cập nhật và tạo **mảng row mới**. |
| `kernel_SoA_columns` | Các cột `TypedArray` | Cập nhật `x,y` và trả các cột (chia sẻ cột không đổi). |
| `pipeline_AoS_rows_JSON` | `Particle[]` | Cập nhật AoS, dựng rows và serialize JSON. |
| `pipeline_SoA_convert_rows_JSON` | `Particle[]` | AoS→SoA, cập nhật cột, SoA→rows, serialize JSON. |

Hai kernel **không có cùng hình dạng output vật lý**: một bên tạo object rows, bên kia tạo `Float64Array` và chia sẻ các cột bất biến. So sánh chúng vẫn có ích để nhận diện chi phí của từng mô hình kernel, **nhưng không đủ để kết luận hai pipeline có cùng hợp đồng output cuối**. Cặp pipeline mới dùng cùng **chuỗi JSON** nên gần hơn với câu hỏi “API vẫn trả bản ghi đầy đủ thì layout nào tốt hơn?”.

Đối với phép đo đầu cuối thật, còn phải bao gồm **fetch, parse, quyền truy cập, đồng bộ, queue, encode và network** theo yêu cầu sản phẩm. Benchmark Node.js minh họa không có những bước ấy, nên không gọi nó là API end-to-end.

**Lưu ý ownership:** `stepSoA()` trả về cột `x,y` mới nhưng **chia sẻ** các cột `vx,vy,mass,id,active` từ input. Điều này chỉ an toàn khi các cột nguồn được coi là bất biến trong vòng đời của kết quả. Nếu caller được phép sửa chúng sau đó, cần copy-on-write, snapshot hoặc một hợp đồng quản lý quyền sở hữu rõ ràng; không được xem `{...cols}` là deep copy.

## 11. SoA vẫn có thể thắng dù cần mọi trường: các ngoại lệ quan trọng

Không nên sửa lỗi “luôn chọn SoA” bằng lỗi đối xứng “cần toàn bộ row thì luôn chọn AoS”. Những cơ chế sau có thể khiến SoA tốt hơn:

1. **SIMD tự nhiên hơn:** compiler dễ phát lệnh vector trên từng cột liên tục; phép tính cần nhiều field nhưng có thể tổ chức thành các phép toán vector độc lập.
2. **Giảm padding hoặc kiểu lưu phù hợp:** AoS struct có khoảng trống căn chỉnh, trong khi các cột primitive có payload chặt hơn.
3. **Dữ liệu cột đã tồn tại:** không có chi phí convert theo request; consumer có thể đọc trực tiếp.
4. **Dùng chung cột qua nhiều system:** cùng `Position` được quét bởi rendering, movement hoặc collision; mỗi system có subset riêng, dù toàn ứng dụng rốt cuộc dùng mọi field.
5. **Nén theo cột:** dữ liệu có giá trị lặp hoặc phân bố thuận lợi có thể nén tốt trong columnar storage.
6. **GPU/vectorized execution:** thiết bị/thư viện cụ thể có thể thích dữ liệu định kiểu, liên tục, đồng nhất.

Điều phải kiểm tra là **tần suất theo từng phép xử lý**. Việc ứng dụng cuối cùng đọc đủ field không có nghĩa **mỗi kernel** đều đọc đủ field: nếu các kernel tách biệt dùng tập con khác nhau, SoA có thể rất mạnh.

## 12. Mô hình chi phí có tính workload và đường ghi

Đặt:

- `Q_row`: số lần xử lý/lấy **bản ghi đầy đủ** trong khoảng đo.
- `Q_col`: số lần **quét subset cột**.
- `U`: số lần thêm/sửa/xóa bản ghi.
- `C_convert`: chi phí dựng cột từ nguồn nếu cần.
- `C_materialize`: chi phí ghép cột thành bản ghi đầu ra nếu cần.
- `C_row`, `C_col`: chi phí tương ứng của các loại truy cập trên từng layout.
- `C_maint`: chi phí bảo trì index/slot/cột sau cập nhật.

Mô hình để **đặt câu hỏi**, chưa phải công thức tiên đoán chính xác:

```text
Cost(AoS) ≈ Q_row * row_AoS
          + Q_col * colscan_AoS
          + U * update_AoS

Cost(SoA) ≈ C_convert
          + Q_row * (row_SoA + C_materialize)
          + Q_col * colscan_SoA
          + U * (update_SoA + C_maint)
          + C_snapshot / C_storage
```

Nếu `Q_row` lớn và `Q_col` ít, chi phí ghép row từ cột và metadata lookup dễ trở thành bất lợi. Nhưng nếu `Q_col` quét hàng triệu phần tử ở tần suất rất cao, chi phí quét nhanh hơn có thể bù toàn bộ.

**Không lấy tần suất request thay cho số byte hay CPU time.** Một request tra một row có thể rất nhẹ, trong khi một job quét 100 triệu row chỉ chạy mỗi giờ vẫn chiếm phần lớn CPU. Nên đo **tỷ trọng CPU/I/O thực**, tốc độ update, p95/p99 và bộ nhớ khi quyết định.

## 13. Khi cần đầy đủ bản ghi, một index tốt quan trọng hơn bố trí cột

Ví dụ một API:

```sql
SELECT id, learner_id, lesson_id, status, seconds_spent, updated_at_ms
FROM lesson_progress
WHERE id = 101;
```

Đường truy cập được quyết định trước hết bởi **có tìm đúng bản ghi nhanh không**, ví dụ khóa chính hoặc chỉ mục. Sau khi xác định hàng, lấy đủ field có thể thuận tiện ở row-oriented storage. Nếu chuyển sang columnar nhưng vẫn phải lấy một ID từ sáu cột và giải mã nhiều vùng dữ liệu, hiệu quả chưa chắc tăng.

Ngược lại, báo cáo:

```sql
SELECT SUM(seconds_spent)
FROM lesson_progress
WHERE course_id = 'DOP';
```

có thể được lợi từ index, projection pushdown, dữ liệu theo cột hoặc một pipeline tổng hợp ngay trong DB. Trong cả hai trường hợp, **cách thực thi của database và statistics thực tế** quan trọng hơn một khẩu hiệu chọn AoS/SoA. Row store không có nghĩa mọi trường nằm trong một cache line, và column store không có nghĩa bắt buộc giải mã mọi cột cho mọi truy vấn.

Đừng tự chuyển toàn bộ kết quả SQL thành SoA chỉ vì muốn áp dụng DOP. Trước hết hãy xem **có thể đẩy điều kiện lọc và tổng hợp vào cơ sở dữ liệu hay không**, dữ liệu cần thực sự được truyền là bao nhiêu và chi phí dựng object sau truy vấn.

## 14. API, serializer và schema có thể kéo dữ liệu về dạng row

Nhiều API JSON biểu diễn kết quả như danh sách object:

```json
[
  {
    "id": 101,
    "status": "completed",
    "secondsSpent": 300
  },
  {
    "id": 102,
    "status": "in_progress",
    "secondsSpent": 120
  }
]
```

Khi hệ thống lưu SoA nhưng giao diện yêu cầu từng object có tên trường, adapter phải **ghép cột theo cùng ID và schema**. Điều này không phải sai — adapter là một ranh giới hữu ích — nhưng là **chi phí thật**. Nếu phần lớn request chỉ để dựng những object đầy đủ, cần tính số object mới, thao tác lookup cột và JSON encode.

Một wire format nhị phân theo row có thể giảm overhead tên trường, nhưng lại thêm hợp đồng về độ rộng, byte order, null, offset và phiên bản. Định dạng columnar có thể phù hợp với batch analytics; đổi wire format cho mọi client là một **dự án tương thích giao thức**, không chỉ đổi một vòng lặp.

**Nguyên tắc di trú:** tách **layout nội bộ** và **hợp đồng trao đổi**. Giữ schema DTO ở bên ngoài trong khi thử các bố trí khác nhau ở bên trong; chỉ thay wire schema khi có lợi ích rõ, kế hoạch versioning và khả năng đọc dữ liệu cũ.

## 15. Cập nhật nguyên bản ghi: điểm yếu của nhiều cột rời

Giả sử một command thay đồng thời `status`, `secondsSpent`, `updatedAtMs` và `revision` của cùng một bài. Với AoS bất biến, ta có thể tạo **một bản ghi mới hoàn chỉnh** rồi công bố qua khóa ID. Với SoA mutable, các field nằm ở nhiều buffer khác nhau:

```text
Trước update:
 status[slot] = 1
 seconds[slot] = 120
 updatedAt[slot] = 1000

Sau update:
 status[slot] = 2
 seconds[slot] = 300
 updatedAt[slot] = 2000
```

Nếu reader có thể chạy xen giữa các phép gán, nó có nguy cơ quan sát **trạng thái lai**: `status=completed` nhưng `seconds=120` và timestamp cũ. Đây là vấn đề **nhất quán khi công bố**, không phải lỗi riêng của SoA, nhưng SoA làm nhiều phép gán nằm ở những địa chỉ khác nhau trở nên dễ thấy trong code.

Một số chiến lược:

- **Single writer** áp dụng thay đổi, chỉ cho reader quan sát ở ranh giới tick/batch hoàn chỉnh.
- **Khóa theo chunk/bản ghi** nếu hệ thống đa luồng yêu cầu atomicity logic.
- **Immutable snapshot/Copy-on-write** công bố cùng lúc một root chứa các cột nhất quán.
- **Staging buffer + version** khi cần đọc snapshot không bị xé giữa các cột.
- **Transaction** khi dữ liệu được lưu bền vững trong database.

Không được giả định việc gán từng `Float64Array[i]` hoặc `Uint8Array[i]` trong JavaScript tự tạo một giao dịch nguyên tử ở cấp **nhiều trường**. Quyền sở hữu buffer và quy tắc đồng bộ phải tường minh.

## 16. Xóa hoặc di chuyển entity: mapping mới là phần dễ sai

Trong ECS hoặc kho SoA dense, `id` logic không nhất thiết bằng **chỉ số slot**. Nếu xóa một entity bằng **swap-and-pop**, phần tử cuối thường được chuyển vào chỗ trống để mảng vẫn đặc:

```text
Trước:
 slot:     0     1     2
 id:     101   102   103
 x:       10    20    30

Xóa id=102:
 slot:     0     1
 id:     101   103
 x:       10    30

Phải sửa mapping id=103 -> slot 1.
```

Nếu writer chỉ thay `id[]` và `x[]` mà quên `mass[]`, nó có thể ghép khối lượng của entity 102 với vị trí entity 103. Kết quả vẫn là những số hợp lệ, nên lỗi **khó phát hiện nếu test chỉ kiểm tra kiểu**.

Một lớp mapping `id → slot` hoặc handle có **generation** hỗ trợ phát hiện slot tái sử dụng. Nếu snapshot có reader còn giữ slot cũ, cần cơ chế phiên bản/ownership. Chọn SoA không bắt buộc mọi ứng dụng phải dùng swap-and-pop; hệ có yêu cầu slot ổn định có thể dùng tombstone/free list, nhưng phải đo compaction, phân mảnh và cache.

## 17. Bố trí lai và AoSoA là giải pháp trung gian đáng thử

Khi có **hai nhóm workload** — một nhóm đọc full record, nhóm khác quét vài cột — có nhiều lựa chọn ngoài AoS thuần hoặc SoA thuần:

| Phương án | Hình dung | Khi nào có thể hợp lý |
|---|---|---|
| **AoS + chỉ mục** | Row liên tiếp hoặc object store, index theo ID | Lookup full record và cập nhật một hàng chiếm ưu thế. |
| **AoS + một cột dẫn xuất** | Row gốc + `secondsSpent[]` để tổng hợp | Chỉ một phép tổng hợp rất nóng cần tăng tốc; chấp nhận maintenance. |
| **Hot/Cold split** | Struct nhỏ các field luôn cùng dùng, metadata lạnh ở ngoài | Full-row theo **nhóm field nóng**, không cần string/metadata mỗi lượt. |
| **AoSoA** | Mỗi chunk có cột của B entity | Muốn gần nhau theo block và vectorize trong từng chunk. |
| **ECS archetype** | Các entity cùng tập component ở chung chunk | System có query tập con component và structural changes có kiểm soát. |
| **Hai biểu diễn có version** | AoS authoritative, SoA snapshot dẫn xuất | Job phân tích lặp lại trên cùng snapshot, có kế hoạch rebuild. |

Ví dụ **AoSoA** với block kích thước `B`:

```text
Chunk 0 (B = 4):
  id     [id0, id1, id2, id3]
  x      [ x0,  x1,  x2,  x3]
  y      [ y0,  y1,  y2,  y3]
  vx     [vx0, vx1, vx2, vx3]
  ...

Chunk 1:
  id     [id4, id5, id6, id7]
  ...
```

Một thao tác cần toàn bộ bản ghi vẫn đọc nhiều cột trong **cùng chunk**; một kernel cập nhật `x`/`vx` có thể quét liên tiếp theo block. Đổi lại, phải quản lý kích thước chunk, phần tử **đuôi không đủ block**, ID mapping và di chuyển entity. Không thể khẳng định block size 4, 8 hay 32 tối ưu trên mọi CPU.

## 18. Một quyết định dựa trên workload, không phải tỷ lệ dùng field đơn lẻ

Có thể chia một hệ thống thành **luồng công việc** và đo chi phí theo từng đường:

```mermaid
flowchart TD
    A[Quan sát workload thực] --> B{Đường nóng đọc field nào?}
    B -->|Gần đủ field của một row| C[Thử AoS / hot-cold split]
    B -->|Ít cột trên nhiều row| D[Thử SoA / columnar]
    B -->|Nhiều hệ thống, mẫu hỗn hợp| E[Thử AoSoA / hybrid]
    C --> F[So tính đúng và chi phí end-to-end]
    D --> F
    E --> F
    F --> G{Đạt metric và guardrails?}
    G -->|Có| H[Triển khai thận trọng]
    G -->|Không| I[Giữ bố trí hiện tại hoặc thử giả thuyết khác]
```

**Bước phân loại quan trọng:** cần xét **truy cập theo từng hệ thống**, không chỉ “ứng dụng cuối cùng đọc mọi trường”. Một render system có thể chỉ dùng `Position` và màu; physics system chỉ cần `Position`/`Velocity`; persistence lại dùng gần mọi component. Nếu các system chạy nhiều lần mỗi frame, SoA/AoSoA có thể hợp lý dù cuối cùng persistence đọc toàn bộ entity.

Ngược lại, một dịch vụ CRUD hầu như luôn đọc/cập nhật/ghi toàn bộ một hàng, với ít tính toán số học, có thể được phục vụ tốt hơn bằng row store, index và DTO object rõ ràng.

## 19. Kiểm thử tương đương trước khi so tốc độ

Thay layout không được thay nghĩa dữ liệu. Với ví dụ `Particle`, một test suite cần xác minh:

| Nhóm kiểm thử | Điều cần xác nhận |
|---|---|
| **Đồng nhất entity** | `id[i]` và mọi cột tại slot `i` thuộc cùng particle. |
| **Đủ field** | `toRows(toColumns(rows))` bảo toàn `id,x,y,vx,vy,mass,active`. |
| **Giá trị biên** | `n=0,1`, giới hạn capacity, khối lượng nhỏ nhưng dương, vận tốc âm. |
| **Tính bất biến** | Kernel không sửa input khi hợp đồng yêu cầu output mới. |
| **Trạng thái thưa** | Entity không hoạt động được giữ đúng vị trí và field. |
| **Xóa/di chuyển** | Swap-and-pop giữ ID→slot đúng, không ghép cột của hai entity. |
| **Float** | Sai số/bit pattern tương ứng kiểu số và hợp đồng tính toán. |
| **Tail lane** | Kích thước không chia hết bề rộng SIMD/chunk vẫn xử lý đủ. |
| **Schema** | Serializer giữ tên trường, đơn vị và cách hiểu null/unknown. |
| **Đồng thời** | Reader không thấy snapshot lai giữa nhiều cột. |

Một kiểm thử **differential** có thể chạy cùng đầu vào qua AoS và SoA rồi so kết quả theo **ID logic**, không theo vị trí vật lý nếu layout được phép sắp lại. Với phép tính floating-point, chọn **dung sai tuyệt đối/tương đối** hoặc yêu cầu bit-exact rõ ràng; so sánh tuyệt đối không phải lúc nào cũng phù hợp khi đổi thứ tự tính/SIMD.

**Không dùng kết quả của code đang được kiểm thử làm expected output duy nhất.** Nên có một tập **golden fixtures độc lập** được xác nhận theo hợp đồng và một reference implementation đơn giản, dễ đọc.

## 20. Cách đo: từ kernel tới request hoặc tick

Ít nhất nên so hai tầng:

1. **Microbenchmark**: AoS kernel với dữ liệu AoS sẵn có; SoA kernel với cột SoA sẵn có. Kết quả giúp hiểu cơ chế truy cập bộ nhớ.
2. **Component/end-to-end benchmark**: với cùng nguồn dữ liệu, bao gồm conversion, validation, index, cập nhật, dựng DTO, serialization, I/O và đồng bộ khi chúng là phần công việc thật.

Các chỉ số nên bao gồm:

- **Latency/request hoặc tick** ở các tải có ý nghĩa, p50/p95/p99 khi đủ mẫu.
- **Throughput** theo record/s hoặc request/s với đơn vị công việc cùng nghĩa.
- **Allocation/operation**, **peak memory** và GC pause/CPU.
- **Cache miss, branch miss, memory bandwidth** nếu có profiler/hardware counters.
- **Chi phí insert/update/delete**, resize, compaction và rebuild index.
- **Độ mới/nhất quán** nếu một bản cột dẫn xuất được cập nhật bất đồng bộ.
- **Tính đúng kết quả** và số bản ghi lỗi, không chỉ thời gian của các request thành công.

Ví dụ số học **giả định**, không phải kết quả benchmark: một kernel chiếm 10% thời gian request và nhanh lên 4 lần. Theo **Amdahl**, speedup tổng lý tưởng là:

```text
S_total = 1 / ((1 - f) + f / s)
        = 1 / (0,90 + 0,10/4)
        ≈ 1,081 lần.
```

Tức thời gian toàn request chỉ giảm khoảng **7,5%** trước chi phí chuyển layout. Do đó, khi người dùng cần giảm p95 API mạnh, tối ưu một kernel nhỏ dù 4× có thể không phải nơi đáng đầu tư.

## 21. Những nhầm lẫn thường gặp và cách sửa

| Kết luận vội vàng | Vì sao dễ sai | Hướng tiếp cận |
|---|---|---|
| “SoA là DOP đúng chuẩn.” | DOP là tư duy dữ liệu/hợp đồng, không phải một layout duy nhất. | Chọn layout theo đường truy cập thật. |
| “Dữ liệu lớn thì luôn dùng SoA.” | Lookup random/full row có thể không lợi. | Đo selectivity, field set, cache và update cost. |
| “Cần mọi field thì AoS luôn nhanh hơn.” | SoA có thể vectorize, giảm padding, dùng cột sẵn. | Benchmark cả hai và AoSoA trên workload. |
| “Một mảng object JS là các struct liên tục.” | JS engine không bảo đảm layout như C++ vector struct. | Phân biệt các runtime và profile. |
| “SoA chỉ tốn tổng byte của các cột.” | Có capacity, buffer header, ID map, metadata, snapshots. | Đo RSS/heap/external và payload thực. |
| “Các cột cùng index thì luôn là cùng entity.” | Xóa/compaction có thể làm mapping lệch. | Bất biến ID-slot và tests sau update/delete. |
| “`{...cols}` là bản sao đầy đủ.” | Spread chỉ copy object ngoài, các typed columns còn dùng chung. | Quy định ownership/immutability. |
| “Kernel SoA nhanh nghĩa là API nhanh.” | Conversion và materialization có thể lấn át. | Đo toàn pipeline, cả serialization/I/O. |
| “Dùng `Float32Array` không thay nghĩa dữ liệu.” | Độ chính xác có thể giảm. | Kiểm tra miền số/sai số và schema. |
| “AoS cho phép update toàn row nguyên tử.” | Gán nhiều field của object mutable vẫn có thể bị quan sát từng phần. | Công bố snapshot/transaction nhất quán. |
| “Càng nhiều chỉ mục/cột copy càng nhanh.” | Mỗi update phải bảo trì và đồng bộ thêm biểu diễn. | Chỉ giữ bản dẫn xuất có lợi ích ròng. |
| “Bench trên 100 dòng đủ kết luận cho 10 triệu dòng.” | Cache, GC, bandwidth và JIT thay đổi theo quy mô. | Thử nhiều n, mức tải và mẫu độc lập. |

## 22. Quy trình chọn bố trí thay thế an toàn

Một nhóm cân nhắc SoA vì kỳ vọng SIMD có thể thực hiện theo các bước:

1. **Đo baseline**: xác định operation nóng, workload, độ trễ, throughput, CPU/GC/memory.
2. **Vẽ đường truy cập**: mỗi operation đọc các trường nào, tất cả row hay chỉ vài cột, tuần tự hay ngẫu nhiên?
3. **Xác định nguồn dữ liệu**: đã AoS hay SoA, dữ liệu đến từ SQL/JSON, mỗi request có cần chuyển đổi không?
4. **Viết hợp đồng logic**: ID, kiểu số, null, đơn vị, thứ tự, revision và trách nhiệm mutation.
5. **Thiết kế ít nhất hai ứng viên**: AoS/hot-cold split và SoA hoặc AoSoA theo đúng workload.
6. **Lập bảng chi phí**: kernel, conversion, materialization, memory, GC, index, insert/update/delete.
7. **Viết test tương đương**: golden vectors, n=0/1, float, sparse entity, xóa/di chuyển và snapshot.
8. **Đo micro và end-to-end**: warm-up, nhiều process, input đại diện, A/B đổi thứ tự, đầy đủ guardrails.
9. **Xác định lợi ích ròng**: kernel nhanh hơn bao nhiêu, request/tick nhanh hơn bao nhiêu, chi phí bảo trì tăng bao nhiêu?
10. **Triển khai nhỏ và quay lui**: feature flag, shadow read, đối chiếu dữ liệu, theo dõi p95/p99 và lỗi.

Trong hệ thống đã có AoS hoạt động tốt, một bước chuyển an toàn có thể là **giữ row authoritative** và tạo **một cột dẫn xuất** cho báo cáo nặng, thay vì chuyển mọi trường và buộc các luồng CRUD phải ghép chúng lại mỗi lần. Nếu cột dẫn xuất cập nhật bất đồng bộ, phải nêu **độ mới** và cách xử lý stale data.

## 23. Bài tập vận dụng

Một nền tảng có **2 triệu bản ghi**. Trong ngày, phần lớn request là lấy hoặc cập nhật đầy đủ một bản ghi; mỗi đêm, một job tính tổng từ hai trường số trên toàn bộ dữ liệu. Một nhóm đề xuất chuyển toàn bộ storage sang SoA để mọi chức năng cùng dùng mảng cột.

1. **Phân loại workload:** hãy lập bảng các thao tác đọc đủ field, đọc subset và ghi. Nếu 95% request là full-row nhưng job ban đêm chiếm 70% CPU, nên cân trọng số tần suất và chi phí như thế nào?
2. **Vẽ layout:** mô tả AoS và SoA cho `Particle` với `id,x,y,vx,vy,mass,active`. Một truy vấn ngẫu nhiên theo ID cần mấy vùng dữ liệu logic ở mỗi layout?
3. **Cache/padding:** tính payload logic của 5 `float`, một `uint32_t` và một `uint8_t`. Vì sao payload không nhất thiết bằng `sizeof(Particle)`? Có thể khẳng định SoA luôn ít cache miss hơn không?
4. **Chạy ví dụ Node.js:** so bốn phép đo của `compare-layouts.mjs` trên n=1.000, 50.000 và 200.000. Vì sao `kernel_SoA_columns` không thể được so trực tiếp với `pipeline_AoS_rows_JSON` để kết luận về API?
5. **Đo conversion:** giả sử mỗi request chỉ chạy một kernel và phải trả JSON đầy đủ. Hãy xây một bảng thời gian gồm convert, kernel, materialize, encode và tổng cho hai layout; nêu điều kiện khiến SoA có lợi.
6. **Tái sử dụng cột:** nếu một snapshot được 20 system xử lý, mỗi system chỉ dùng 2–3 field, thì “toàn ứng dụng đọc mọi field” có phải lý do để tránh SoA không? Giải thích theo từng system.
7. **Không làm hỏng ID:** mô tả test khi xóa entity 102 bằng swap-and-pop rồi lấy entity 103. Những cột và mapping nào phải đổi?
8. **Tính đúng số học:** chuyển mảng `number` sang `Float32Array` có thể đổi giá trị ID, tiền hoặc phép tổng ra sao? Đề xuất miền dữ liệu/tolerance phù hợp cho tọa độ mô phỏng.
9. **Concurrency:** nếu một writer cập nhật `status` rồi `secondsSpent` ở hai cột, reader có thể nhìn thấy trạng thái lai nào? Đề xuất cơ chế snapshot hoặc transaction.
10. **Đề xuất lai:** thiết kế giải pháp AoS authoritative + cột tổng hợp dẫn xuất hoặc AoSoA theo chunk. Xác định chi phí cập nhật, memory peak và điều kiện rollback.
11. **Kết luận dựa trên số liệu:** dùng Amdahl với một kernel chiếm 10% thời gian request và nhanh gấp 4 lần; tính speedup lý tưởng và nêu vì sao API có thể cải thiện ít hơn.

**Ghi nhớ:** **Chọn SoA khi phần lớn thao tác luôn cần toàn bộ bản ghi có thể là một tối ưu nhầm chỗ.** DOP không yêu cầu lưu mọi trường ở các cột riêng; nó yêu cầu hiểu hợp đồng dữ liệu và cách sử dụng thực tế. AoS thuận lợi cho nhiều thao tác row-centric; SoA có thể mạnh với quét cột, vectorization và tái sử dụng nhiều kernel; AoSoA/hybrid giúp cân bằng. Hãy đo **toàn bộ công việc** gồm truy cập, chuyển đổi, cập nhật, ghép bản ghi, GC và I/O, kiểm thử tính đúng theo ID/snapshot, rồi mới quyết định bố trí đáng giữ.
