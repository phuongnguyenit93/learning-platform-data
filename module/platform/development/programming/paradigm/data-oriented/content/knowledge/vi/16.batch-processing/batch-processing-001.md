# Chuyển từ xử lý từng đối tượng sang xử lý tập dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận biết những đoạn chương trình đang **xử lý từng đối tượng** với nhiều thao tác nhỏ, lặp lại chi phí điều phối hoặc truy cập dữ liệu chưa phù hợp.
- Chuyển từ tư duy “mỗi đối tượng tự xử lý” sang “một phép biến đổi trên tập dữ liệu” mà vẫn giữ đúng quy tắc nghiệp vụ.
- Phân biệt **thay đổi đơn vị gọi API**, **thay đổi biểu diễn dữ liệu** và **thay đổi thuật toán**.
- Thiết kế dữ liệu theo AoS, SoA hoặc chunk để cân nhắc tính cục bộ bộ nhớ, xử lý theo lô và SIMD.
- Xây dựng hợp đồng về ID, thứ tự, quyền sửa, lỗi, retry và tính nhất quán khi xử lý tập.
- Đo hiệu quả chuyển đổi bằng thời gian đầu-cuối, throughput, bộ nhớ và độ trễ thay vì chỉ nhìn số lần gọi hàm.

Bài thuộc chương **Xử lý theo lô** của **DATA_ORIENTED_PROGRAMMING**. Tư duy lập trình lấy dữ liệu làm trung tâm hướng đến biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi khó kiểm soát và tách phép xử lý khỏi mô hình dữ liệu. Chuyển sang xử lý tập dữ liệu là một cách áp dụng tư duy đó, đồng thời tạo cơ hội bố trí bộ nhớ phù hợp với cache, ECS, SIMD và xử lý theo lô.

## 1. Bài toán: một triệu thực thể cùng được cập nhật

Giả sử một hệ thống mô phỏng có hàng triệu thực thể. Mỗi thực thể có vị trí, vận tốc, định danh và tên hiển thị. Một thiết kế dễ hiểu là cho mỗi thực thể tự cập nhật:

~~~python
class Particle:
    def __init__(self, particle_id, x, y, vx, vy, name):
        self.particle_id = particle_id
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.name = name

    def advance(self, delta_time):
        self.x += self.vx * delta_time
        self.y += self.vy * delta_time

particles = [
    Particle("P-01", 1.0, 2.0, 0.5, -0.5, "Alpha"),
    Particle("P-02", 4.0, 3.0, 1.0,  0.0, "Beta"),
]

for particle in particles:
    particle.advance(0.25)
~~~

Thiết kế trên **không sai**. Với vài chục đối tượng, nó rõ ràng, dễ kiểm thử và phù hợp. Nhưng khi cập nhật hàng triệu vị trí mỗi khung hình, hãy đặt các câu hỏi:

1. Vòng tính chuyển động có thực sự cần tên hoặc ID không?
2. Vị trí và vận tốc có nằm gần nhau trong bộ nhớ không?
3. Mỗi phần tử có đòi hỏi một lần cấp phát đối tượng, tra cứu hoặc gọi API tốn chi phí không?
4. Có phải cùng một tham số được kiểm tra lặp lại hàng triệu lần không?
5. Có thể xử lý một nhóm dữ liệu bằng cùng một phép biến đổi không?

Với Python, một danh sách đối tượng giữ tham chiếu đến các đối tượng, không bảo đảm tất cả nội dung của chúng liên tục trong bộ nhớ. Với C++, một vector các bản ghi có thể đã nằm liên tiếp; phương thức nhỏ cũng có thể được trình biên dịch inline. Vì vậy **không được coi cú pháp gọi phương thức là nguyên nhân hiệu năng kém nếu chưa đo**.

### 1.1. Khác biệt về cách nhìn

~~~text
Theo từng đối tượng:

  Particle A -> advance() -> A mới
  Particle B -> advance() -> B mới
  Particle C -> advance() -> C mới
  ...

Theo tập dữ liệu:

  Tập trạng thái đầu vào
            |
            v
     Biến đổi cả tập
            |
            v
  Tập trạng thái đầu ra hoặc phiên bản đã công bố
~~~

Khi viết phép biến đổi ở cấp tập, chương trình có thể tổ chức vòng lặp, dữ liệu, bộ đệm, phân lô và song song hóa độc lập với định nghĩa của từng đối tượng.

**Điểm cần nhớ:** một hàm nhận danh sách chưa tự động nhanh. Nó có thể vẫn tạo một đối tượng tạm cho mỗi phần tử hoặc lần theo những con trỏ rời rạc. Ta cần xét đồng thời **hợp đồng, dữ liệu và cách thực thi**.

## 2. Ba bước thay đổi có thể làm độc lập

| Điều thay đổi | Trước | Sau | Lợi ích tiềm năng |
|---|---|---|---|
| **Đơn vị API** | Xử lý một bản ghi mỗi lần | Xử lý một tập hoặc batch | Giảm chi phí request, setup và điều phối |
| **Biểu diễn dữ liệu** | Đối tượng riêng hoặc bản ghi rộng | Mảng, cột, chunk | Tăng locality, giảm tải trường không dùng |
| **Thuật toán** | Nhiều thao tác rời rạc | Một lượt quét, phép nhóm và reduce | Giảm công việc thừa, tái sử dụng dữ liệu |

Ví dụ, chuyển từ 50.000 request **updateOne** sang 100 request **updateMany** không bắt buộc phải đổi đối tượng thành SoA. Ngược lại, một vòng lặp trên SoA có thể vẫn xử lý tuần tự chứ chưa dùng nhiều lõi.

Tách bạch các thay đổi này làm việc kiểm tra và benchmark dễ hơn. Nhóm phát triển biết phần lợi ích nào đến từ giảm round-trip, thay layout hoặc đổi thuật toán.

## 3. Bước 1: tách quy tắc xử lý khỏi đối tượng

Với chuyển động, công thức là:

\[
x' = x + v_x \Delta t,\qquad
y' = y + v_y \Delta t.
\]

Hợp đồng cần quy định:

- Mỗi phần tử có một định danh ổn định.
- Vận tốc không đổi sau một bước nếu nghiệp vụ chỉ cập nhật vị trí.
- Số lượng phần tử được giữ nguyên, trừ khi hàm công bố rõ có lọc.
- Thứ tự ID và trạng thái được giữ nguyên nếu không có quy tắc sắp xếp khác.
- Thực thể không hoạt động được giữ nguyên hoặc bị bỏ qua theo hợp đồng.
- Thời gian bước xử lý phải hợp lệ, chẳng hạn hữu hạn và không âm.
- Nếu nhiều nơi đọc dữ liệu, phải xác định khi nào trạng thái mới được công bố.

### 3.1. Một phép biến đổi dễ kiểm thử

~~~python
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class ParticleState:
    particle_id: str
    x: float
    y: float
    vx: float
    vy: float

def move_one(particle: ParticleState, delta_time: float) -> ParticleState:
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("delta_time phải hữu hạn và không âm")
    return ParticleState(
        particle_id=particle.particle_id,
        x=particle.x + particle.vx * delta_time,
        y=particle.y + particle.vy * delta_time,
        vx=particle.vx,
        vy=particle.vy,
    )
~~~

**ParticleState** là một bản ghi không cho gán lại trường theo API dataclass, còn **move_one** trả về trạng thái mới thay vì sửa đối tượng nguồn. Điều đó giúp so sánh chính xác đầu vào và đầu ra. Trong ví dụ, các trường chứa chuỗi và số, không có đối tượng con có thể sửa.

### 3.2. Viết API xử lý tập với cùng ngữ nghĩa

~~~python
def move_all(
    particles: tuple[ParticleState, ...],
    delta_time: float,
) -> tuple[ParticleState, ...]:
    return tuple(move_one(p, delta_time) for p in particles)

source = (
    ParticleState("P-01", 1.0, 2.0, 0.5, -0.5),
    ParticleState("P-02", 4.0, 3.0, 1.0,  0.0),
)
updated = move_all(source, 0.25)

assert source[0].x == 1.0
assert updated[0].x == 1.125
assert updated[0].y == 1.875
~~~

Đây là bước tiến về **hợp đồng và khả năng suy luận**, nhưng không phải bảo đảm tốc độ. Hàm vẫn tạo một bản ghi kết quả cho mỗi phần tử và vẫn gọi hàm xử lý từng bản ghi.

### 3.3. Xác thực tham số chung một lần

Nếu **delta_time** giống nhau cho toàn tập, việc xác thực tham số này trong mỗi lần gọi là lặp lại:

~~~python
def move_all_checked(particles, delta_time):
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("delta_time không hợp lệ")

    return tuple(
        ParticleState(
            p.particle_id,
            p.x + p.vx * delta_time,
            p.y + p.vy * delta_time,
            p.vx,
            p.vy,
        )
        for p in particles
    )
~~~

Chuyển việc xác thực **tham số chung** ra ranh giới tập giúp giảm một phép kiểm tra lặp. Tuy nhiên, dữ liệu từng phần tử vẫn phải thỏa hợp đồng: ID hợp lệ, số hữu hạn và các bất biến nghiệp vụ. Không được bỏ kiểm tra phần tử chỉ vì đã kiểm tra đầu vào chung.

## 4. Bước 2: nhìn vào trường dữ liệu được xử lý nhiều nhất

Trong thiết kế đối tượng ban đầu, mỗi Particle có tên và metadata hiển thị. MovementSystem không cần những thông tin đó.

**Array of Structures (AoS)** biểu diễn dữ liệu theo từng bản ghi:

~~~text
[id0 | x0 | y0 | vx0 | vy0 | name0]
[id1 | x1 | y1 | vx1 | vy1 | name1]
[id2 | x2 | y2 | vx2 | vy2 | name2]
...
~~~

**Structure of Arrays (SoA)** biểu diễn theo cột:

~~~text
id[]       [id0 id1 id2 ...]
x[]        [x0  x1  x2  ...]
y[]        [y0  y1  y2  ...]
vx[]       [vx0 vx1 vx2 ...]
vy[]       [vy0 vy1 vy2 ...]
name[]     [n0  n1  n2  ...]
~~~

Trong SoA, một system chỉ dùng vị trí và vận tốc có thể không truy cập các cột **id** và **name**. Dữ liệu số đồng nhất nằm liên tục theo cột có thể cải thiện tính cục bộ và tạo điều kiện cho SIMD.

### 4.1. Một biểu diễn cột bằng Python

~~~python
from array import array

x = array("d", [1.0, 4.0])
y = array("d", [2.0, 3.0])
vx = array("d", [0.5, 1.0])
vy = array("d", [-0.5, 0.0])

def move_columns(x, y, vx, vy, delta_time):
    n = len(x)
    if len(y) != n or len(vx) != n or len(vy) != n:
        raise ValueError("Các cột phải có cùng kích thước")
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("delta_time không hợp lệ")

    for i in range(n):
        x[i] += vx[i] * delta_time
        y[i] += vy[i] * delta_time

move_columns(x, y, vx, vy, 0.25)
assert x.tolist() == [1.125, 4.25]
assert y.tolist() == [1.875, 3.0]
~~~

**array("d")** trong CPython lưu các giá trị C double liên tiếp theo biểu diễn của nền tảng, khác với danh sách chứa tham chiếu đến các đối tượng float của Python. Nhưng **vòng for vẫn do Python thực thi**: chỉ đổi cách lưu không tự biến vòng lặp thành SIMD.

Với nhu cầu tính toán lớn, có thể dùng C/C++, thư viện vector như NumPy hoặc runtime phù hợp, rồi đo trên tải thực tế.

### 4.2. Dùng phép toán vector trên toàn mảng

Ví dụ khi môi trường có NumPy:

~~~python
import numpy as np

x = np.array([1.0, 4.0], dtype=np.float64)
vx = np.array([0.5, 1.0], dtype=np.float64)

x_next = x + vx * 0.25
assert np.allclose(x_next, [1.125, 4.25])
~~~

Ở đây, phép biến đổi được diễn đạt trên mảng thay vì lặp qua đối tượng ở tầng Python. Thư viện có thể chạy phần xử lý trong mã native, sử dụng vòng lặp tối ưu hoặc SIMD khi điều kiện phù hợp.

**x_next** là kết quả mới còn **x** không bị thay đổi trong phép gán này. Tuy nhiên, biểu thức có thể tạo vùng trung gian tùy cách triển khai. Nếu bộ nhớ đỉnh là vấn đề, cần cân nhắc hợp nhất phép toán hoặc dùng vùng đích riêng với quyền sửa rõ ràng.

## 5. Bước 3: so sánh AoS và SoA trong C++

### 5.1. AoS đã có thể có layout liên tục

~~~cpp
#include <cstdint>
#include <vector>

struct Particle {
    std::uint32_t id;
    float x, y, vx, vy;
    bool active;
};

void advance_objects(std::vector<Particle>& particles, float dt) {
    for (auto& p : particles) {
        if (!p.active) continue;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}
~~~

**std::vector<Particle>** đã chứa những bản ghi liên tục. Không thể kết luận mọi AoS đều cấp phát một đối tượng heap riêng. Nếu phần lớn phép toán dùng toàn bộ trường của mỗi Particle, AoS có thể thuận tiện và đủ nhanh.

### 5.2. SoA tách trường không dùng khỏi hot path

~~~cpp
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

struct MotionData {
    std::vector<std::uint32_t> id;
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint8_t> active;

    bool valid() const {
        const auto n = id.size();
        return x.size() == n && y.size() == n &&
               vx.size() == n && vy.size() == n &&
               active.size() == n;
    }
};

void advance_data(MotionData& d, float dt) {
    if (!d.valid()) {
        throw std::invalid_argument("Các cột lệch kích thước");
    }
    for (std::size_t i = 0; i < d.x.size(); ++i) {
        if (d.active[i] == 0) continue;
        d.x[i] += d.vx[i] * dt;
        d.y[i] += d.vy[i] * dt;
    }
}
~~~

Phiên bản SoA có các thuộc tính:

- **id[i]**, **x[i]**, **y[i]**, **vx[i]**, **vy[i]** và **active[i]** phải thuộc cùng một thực thể.
- Các cột phải có kích thước nhất quán khi thêm/xóa/sắp xếp.
- Nếu chỉ cần x/y/vx/vy, vòng xử lý không phải đọc toàn bộ cột ID.
- Cờ active làm xuất hiện nhánh; nếu phân bố phần tử hoạt động phức tạp, khả năng vector hóa có thể giảm.

Khi dữ liệu thay đổi cấu trúc, cần API quản lý tất cả cột nhất quán. Nếu thêm phần tử vào x nhưng quên vx, chương trình có thể đọc sai dữ liệu dù compiler không báo lỗi kiểu.

### 5.3. ID logic không phải chỉ số trong mảng

SoA thường cần một **entity ID** ổn định và ánh xạ **ID → vị trí hiện tại**. Khi xóa hoặc nén các dãy, chỉ số của thực thể khác có thể thay đổi; không nên lưu chỉ số cũ lâu dài như định danh.

Với slot được tái sử dụng, có thể dùng **handle có generation** để phát hiện handle cũ trỏ vào slot đã cấp cho đối tượng mới.

### 5.4. Tính toán số thực và thứ tự thực thi

Tối ưu vòng lặp, dùng SIMD hay fused multiply-add có thể thay đổi chi tiết làm tròn số thực. Khi yêu cầu kết quả xác định từng bit, phải quy định chế độ số học, thứ tự phép toán và chiến lược song song phù hợp thay vì giả định mọi cách thực hiện đều giống nhau.

## 6. Bước 4: chia tập dữ liệu thành các chunk

Với tập rất lớn, có thể chia thành nhiều khối có giới hạn:

~~~text
Tập N phần tử
     |
     +--> Chunk 0:  [0, B)
     +--> Chunk 1:  [B, 2B)
     +--> Chunk 2:  [2B, 3B)
     ...
     +--> Chunk cuối: có thể nhỏ hơn B phần tử
~~~

Nếu kích thước chunk là B dương, số chunk:

\[
K=\left\lceil\frac{N}{B}\right\rceil.
\]

Một vòng lặp chunk trong C++:

~~~cpp
#include <algorithm>

void advance_range(
    MotionData& d,
    std::size_t begin,
    std::size_t end,
    float dt
) {
    // Tiền điều kiện: d.valid(), 0 <= begin <= end <= size.
    for (std::size_t i = begin; i < end; ++i) {
        if (d.active[i] == 0) continue;
        d.x[i] += d.vx[i] * dt;
        d.y[i] += d.vy[i] * dt;
    }
}

void advance_chunked(
    MotionData& d, float dt, std::size_t chunk_size
) {
    if (!d.valid() || chunk_size == 0) {
        throw std::invalid_argument("Dữ liệu/chunk_size không hợp lệ");
    }
    const auto count = d.x.size();
    for (std::size_t begin = 0; begin < count;) {
        const auto length = std::min(chunk_size, count - begin);
        const auto end = begin + length;
        advance_range(d, begin, end, dt);
        begin = end;
    }
}
~~~

Đây vẫn là xử lý **tuần tự**. Chunk tạo ra đơn vị rõ ràng để phân bổ công việc, đo, giới hạn bộ nhớ hoặc chuyển sang worker pool khi các chunk độc lập.

### 6.1. Chunk quá lớn hay quá nhỏ?

**Chunk lớn** giảm số lần setup và lập lịch, nhưng có thể vượt working set của cache, làm tăng độ trễ, bộ nhớ đỉnh hoặc khó cân bằng tải.

**Chunk nhỏ** giúp chia tải và hủy công việc chi tiết, nhưng tăng số lần setup, chi phí lập lịch và đôi khi làm mất cơ hội tái sử dụng dữ liệu.

Kích thước tốt phụ thuộc vào số byte được đọc/ghi mỗi phần tử, thời gian xử lý, cache, số worker và sự phân bố dữ liệu. Không có một kích thước chuẩn cho mọi hệ thống.

### 6.2. Giới hạn theo số phần tử và tổng byte

Với bản ghi có độ dài gần cố định, giới hạn theo số phần tử có thể đủ rõ. Nhưng nếu mỗi bản ghi có payload từ vài byte đến hàng megabyte, batch 1.000 bản ghi có dung lượng rất khác nhau.

Hãy cân nhắc nhiều giới hạn đồng thời:

- Số phần tử tối đa.
- Tổng byte tối đa.
- Thời gian gom lô tối đa.
- Thời gian xử lý hoặc transaction tối đa.
- Giới hạn request, bộ đệm, quota của hệ thống phía sau.

## 7. Chuyển các thao tác I/O sang xử lý theo lô

Đôi khi nút thắt chính không phải CPU mà là **chi phí cố định của mỗi lượt giao tiếp** với cơ sở dữ liệu hoặc dịch vụ khác.

### 7.1. Xử lý riêng

~~~text
for each enrollment:
    validate(enrollment)
    database.update_one(enrollment)
~~~

Nếu mỗi lời gọi phát sinh một request hoặc transaction, hàng trăm nghìn phần tử sẽ tạo ra hàng trăm nghìn lần setup, xác thực, mạng và commit.

### 7.2. Xử lý theo batch

~~~text
validated = validate_all(enrollments)
for each batch in partition(validated, limit=500):
    database.update_many(batch)
~~~

Batch có thể giảm số round-trip, nhưng **không có nghĩa một request sẽ tự động nguyên tử**. Cần kiểm tra hợp đồng của dịch vụ đích:

- Một bản ghi lỗi có làm cả batch thất bại không?
- Bản ghi hợp lệ có thể được commit trước khi lỗi xảy ra không?
- Nếu timeout, làm sao biết các ID nào đã thành công?
- API có giới hạn số tham số, byte hoặc thời gian không?
- Có cần duy trì thứ tự cập nhật của cùng một khóa không?

### 7.3. Mô hình chi phí

Giả sử N phần tử, thời gian xử lý hữu ích t cho mỗi phần tử, chi phí setup c cho mỗi lần gọi và kích thước batch B:

\[
T_{\mathrm{one}}\approx Nt+Nc,
\qquad
T_{\mathrm{batch}}\approx Nt+\left\lceil\frac{N}{B}\right\rceil c.
\]

Nếu **N=10.000**, **c=2 ms** và **B=500**:

- Xử lý riêng: **10.000 × 2 ms = 20 giây** chi phí cố định.
- Theo batch: **20 × 2 ms = 40 ms** chi phí cố định.

Đây chỉ là **mô hình minh họa**. Trên hệ thống thật, batch còn tốn thời gian chuyển dữ liệu, kiểm tra, thực thi tại server, khóa và xử lý lỗi. Độ trễ người dùng có thể tăng nếu phải chờ gom lô.

## 8. Tư duy biến đổi tập: lọc, ánh xạ, nhóm và tổng hợp

Xử lý tập dữ liệu không chỉ là cập nhật nhiều bản ghi cùng lúc. Nó còn giúp mô tả một chuỗi biến đổi rõ ràng:

~~~text
Nguồn dữ liệu
     |
     +--> validate
     +--> filter
     +--> transform/map
     +--> group by key
     +--> reduce/aggregate
     +--> publish
~~~

Ví dụ một nền tảng học tập hoặc thương mại cần tính doanh thu theo mã sản phẩm. Thay vì yêu cầu từng dòng hàng tự cập nhật một bộ tổng toàn cục, có thể biểu diễn dữ liệu và hàm tổng hợp riêng:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    order_id: str
    sku: str
    quantity: int
    unit_price_vnd: int

def revenue_by_sku(lines: tuple[OrderLine, ...]) -> dict[str, int]:
    totals = {}
    for line in lines:
        if line.quantity <= 0 or line.unit_price_vnd < 0:
            raise ValueError("Dòng hàng không hợp lệ")
        totals[line.sku] = totals.get(line.sku, 0) + (
            line.quantity * line.unit_price_vnd
        )
    return totals

lines = (
    OrderLine("O-01", "KB-01", 2, 100_000),
    OrderLine("O-02", "MS-01", 1, 250_000),
    OrderLine("O-03", "KB-01", 3, 100_000),
)

assert revenue_by_sku(lines) == {
    "KB-01": 500_000,
    "MS-01": 250_000,
}
~~~

Hàm chỉ duyệt dữ liệu và trả một ánh xạ tổng hợp. Nó không cần biết dữ liệu lấy từ API, file hay cơ sở dữ liệu, và không làm thay đổi tập đầu vào.

### 8.1. Tổng hợp theo chunk rồi hợp nhất

Có thể tính tổng theo SKU trong từng chunk, rồi cộng các kết quả:

~~~python
def merge_totals(left, right):
    merged = dict(left)
    for sku, amount in right.items():
        merged[sku] = merged.get(sku, 0) + amount
    return merged
~~~

Với đơn vị tiền bằng số nguyên và không vượt phạm vi biểu diễn, phép cộng có thể gộp theo chunk mà vẫn giữ nghĩa. Trong hệ thống dùng kiểu nguyên có giới hạn, cần chính sách tràn số; với số thực dấu phẩy động, thứ tự cộng có thể ảnh hưởng sai số làm tròn.

**Không phải phép toán toàn tập nào cũng gộp từ kết quả cục bộ dễ dàng.** Tìm trung vị chính xác, kiểm tra ID duy nhất giữa các chunk hoặc sắp hạng toàn cục cần thêm bước hợp nhất, chỉ mục hoặc thuật toán tương ứng.

### 8.2. Phân biệt đơn vị thực thi và phạm vi logic

Một phép tổng doanh thu **trên toàn tập** có thể được thực thi bằng nhiều chunk và phép reduce. Ngược lại, một phép cập nhật độc lập trên từng dòng có thể được gom thành batch để giảm I/O.

Vì vậy cần nói rõ:

- **Hợp đồng logic:** kết quả phụ thuộc một phần tử, một nhóm khóa hay toàn tập?
- **Đơn vị thực thi:** một lời gọi, một chunk, một worker hay một transaction?
- **Layout:** bản ghi, cột, chunk hoặc index?

Đây là ba trục thiết kế khác nhau.

## 9. Quyền sở hữu, bất biến và thời điểm công bố

Xử lý theo lô có thể làm nhiều system cùng truy cập một khối dữ liệu. Nếu một nơi sửa trong lúc nơi khác đang đọc, người đọc có thể thấy trạng thái chưa hoàn tất.

Một quy trình phù hợp:

1. Nhận và kiểm tra dữ liệu theo hợp đồng.
2. Xây dựng hoặc sao chép dữ liệu vào **vùng do một thành phần sở hữu**.
3. Biến đổi theo lô hoặc theo chunk.
4. Kiểm tra các bất biến như số cột bằng nhau và ID hợp lệ.
5. Công bố một phiên bản hoàn chỉnh cho người đọc.
6. Chỉ tái sử dụng bộ đệm cũ khi không còn người đọc cần nó.

~~~text
Source revision R
        |
        v
  validate/build
        |
        v
  mutable work buffer -- transform batches --> completed buffer
                                                 |
                                                 v
                                         publish revision R+1
                                                 |
                                                 v
                                         readers see R+1
~~~

Data-Oriented Programming không buộc mọi byte phải bất biến mọi lúc. **Cập nhật có kiểm soát trong vùng sở hữu riêng** thường hợp lý, nhất là với dữ liệu lớn. Bất biến là cam kết đối với trạng thái mà người đọc được quan sát; layout là cách tổ chức byte để thực hiện cam kết ấy.

### 9.1. Snapshot không giống live view

Một unmodifiable view có thể cấm thao tác sửa qua tham chiếu được trả về nhưng vẫn phản ánh thay đổi của danh sách nguồn. Khi tác vụ báo cáo cần trạng thái ở một mốc, phải chụp một snapshot nhất quán hoặc đọc nguồn theo revision đã xác định.

Sao chép cấu trúc danh sách thường là **sao chép nông**; nếu các đối tượng phần tử còn sửa được, một snapshot về cấu trúc chưa bảo đảm dữ liệu lồng nhau bất biến.

### 9.2. Không nên sao chép cả tập sau mỗi phần tử

Nếu cứ cập nhật một phần tử rồi tạo bản sao toàn bộ tập N phần tử, tổng chi phí sao chép qua N lần cập nhật có thể tăng theo **O(N²)**. Một builder hoặc buffer do một nơi sở hữu rồi chụp **một lần tại ranh giới công bố** thường hợp lý hơn khi chỉ cần kết quả cuối.

Nếu cần giữ nhiều phiên bản, có thể cân nhắc structural sharing hoặc double buffering, nhưng phải đo chi phí đọc/ghi và quản lý vòng đời phiên bản.

## 10. Lỗi batch, giao dịch và thử lại an toàn

Khi đổi API từng đối tượng thành batch, phạm vi ảnh hưởng khi lỗi xảy ra cũng thay đổi.

### 10.1. Partial success

Một batch có thể trả kết quả của từng phần tử:

~~~json
{
  "batchId": "B-202",
  "results": [
    {"id": "E-01", "status": "ok"},
    {"id": "E-02", "status": "invalid", "reason": "missing-course"},
    {"id": "E-03", "status": "ok"}
  ]
}
~~~

Ở chính sách **partial success**, phần tử hợp lệ có thể thành công dù một phần tử khác lỗi. API phải trả đủ thông tin để bên gọi biết phần nào cần retry.

### 10.2. All-or-nothing

Nếu nghiệp vụ yêu cầu cả batch được chấp nhận hoặc không có thay đổi nào, cần transaction hoặc cơ chế tương đương. Một request HTTP chứa nhiều bản ghi **không tự động** có tính nguyên tử.

Transaction lớn cũng có thể làm thời gian giữ khóa dài, tăng tranh chấp hoặc độ trễ. Đơn vị transaction phải xuất phát từ **bất biến nghiệp vụ**, không chỉ từ ý muốn giảm số request.

### 10.3. Timeout không chứng minh chưa xử lý

Khi client không nhận phản hồi, server có thể đã xử lý một số phần tử. Retry toàn bộ có nguy cơ tạo side effect trùng.

Hợp đồng nên bao gồm:

- ID thao tác hoặc **idempotency key** cho từng phần tử khi cần.
- Truy vấn trạng thái theo ID để đối soát.
- Quy tắc xử lý cùng một yêu cầu được gửi nhiều lần.
- Kết quả chi tiết cho partial success.
- Checkpoint hoặc cursor nếu tác vụ rất lớn.

Những vấn đề này đặc biệt quan trọng với thanh toán, ghi danh, gửi thông báo và các thao tác làm thay đổi dữ liệu bên ngoài.

## 11. Thứ tự và phụ thuộc giữa các phần tử

Không phải lúc nào cũng có thể xử lý các chunk theo thứ tự tùy ý.

### 11.1. Phép biến đổi độc lập

Phép cập nhật vị trí chỉ đọc vận tốc và ghi vị trí của cùng một entity có thể chia chunk độc lập, miễn không có chia sẻ vùng ghi gây data race và hợp đồng snapshot/đồng thời được bảo đảm.

### 11.2. Phụ thuộc theo khóa

Các giao dịch làm thay đổi số dư của cùng một tài khoản thường phụ thuộc thứ tự; có thể phân vùng theo tài khoản, giữ thứ tự nội bộ nhưng chạy các tài khoản độc lập song song:

~~~text
Account A:  tx1 -> tx2 -> tx3
Account B:  tx4 -> tx5
Account C:  tx6 -> tx7 -> tx8
~~~

Nếu có giao dịch chuyển tiền giữa hai tài khoản, còn cần giải quyết ràng buộc liên tài khoản; chia theo khóa đơn giản không tự bảo đảm tính nguyên tử.

### 11.3. Reduction và sai số số thực

Với số thực dấu phẩy động, tổng theo chunk rồi gộp các tổng phụ có thể khác một chút so với cộng tuần tự vì thứ tự làm tròn thay đổi:

\[
(a+b)+c \neq a+(b+c)
\]

đối với một số bộ giá trị. Nếu cần tái lập kết quả bit-for-bit, cần quy định thuật toán, thứ tự giảm và chế độ số học. Với tiền tệ, nên dùng kiểu và chính sách làm tròn thích hợp.

## 12. ECS: một system biến đổi tập component

Trong **Entity-Component-System (ECS)**:

- **Entity:** thường là một ID.
- **Component:** các nhóm dữ liệu như Position và Velocity.
- **System:** phép xử lý trên các entity có component cần thiết.

Thay vì mỗi entity tự tìm Position, Velocity rồi tự cập nhật, MovementSystem có thể duyệt các chunk đã có hai component:

~~~text
Archetype Position + Velocity:

  Chunk 0:
    Position[]  P0 P1 P2 P3 ...
    Velocity[]  V0 V1 V2 V3 ...

  Chunk 1:
    Position[]  P4 P5 P6 P7 ...
    Velocity[]  V4 V5 V6 V7 ...

MovementSystem:
  for each matching chunk:
      update Position from Velocity
~~~

Lợi ích tiềm năng gồm giảm tra cứu component lặp lại, tăng locality, tách dữ liệu lạnh khỏi hot path và tạo cơ hội phân chia công việc theo chunk.

Đổi lại:

- Thêm/xóa component có thể chuyển entity sang chunk/archetype khác.
- Phải cập nhật mapping entity → vị trí.
- Nếu system truy cập quan hệ rất thưa, chỉ mục và indirection có thể chi phối.
- Các chunk không tự động độc lập nếu system có trạng thái chia sẻ.

Các ECS có thể dùng archetype, sparse set hoặc bố trí khác. Không nên mặc định mọi ECS có hiệu năng hoặc layout giống nhau.

## 13. SIMD, cache và giới hạn băng thông

Một vòng lặp áp dụng cùng phép nhân/cộng lên các phần tử số có layout phù hợp có thể được compiler hoặc thư viện vector hóa bằng **SIMD (Single Instruction, Multiple Data)**.

Tuy nhiên, tốc độ phụ thuộc cả **băng thông RAM**, **cache miss**, **độ trễ**, **nhánh** và lượng tính toán hữu ích.

- **Compute-bound:** năng lực thực hiện phép toán là nút thắt; tối ưu thuật toán, lệnh và vector hóa có thể hữu ích.
- **Bandwidth-bound:** lượng byte phải truyền chi phối; giảm tải dữ liệu thừa và tái sử dụng trong cache có thể quan trọng hơn SIMD.
- **Latency-bound:** nhiều địa chỉ truy cập phụ thuộc nhau, chẳng hạn lần theo con trỏ, làm CPU chờ từng lần đọc.

Batching và SoA có thể cải thiện locality, nhưng không bảo đảm SIMD. Cần kiểm tra compiler/profiler khi phù hợp và đo trên tập dữ liệu lớn hơn cache.

### 13.1. Đo cả chi phí chuyển đổi layout

Nếu dữ liệu gốc là danh sách đối tượng, mỗi lần xử lý phải:

1. Chuyển đối tượng sang SoA.
2. Chạy vòng lặp tối ưu.
3. Chuyển kết quả ngược lại thành đối tượng.

thì tổng chi phí có thể lớn hơn việc xử lý trực tiếp trên AoS. Chỉ benchmark riêng kernel đã chuẩn bị dữ liệu sẽ bỏ sót chi phí chuyển đổi.

### 13.2. Kiểm tra memory allocation

Một phép xử lý vector có thể tạo mảng trung gian. Một batch lớn có thể tốn bộ đệm, còn việc tạo task quá nhỏ tăng chi phí scheduler. Chọn cách tổ chức dựa trên **tổng byte cấp phát, vòng đời dữ liệu và đường truy cập nóng**.

## 14. Quy trình refactor từng bước

### Bước 1. Chọn hot path

Đo xem thời gian tập trung ở đâu: request từng bản ghi, truy cập đối tượng, CPU, RAM, cấp phát, GC hay I/O. Không tối ưu một đoạn chỉ chiếm tỷ lệ nhỏ thời gian.

### Bước 2. Ghi rõ hợp đồng đúng đắn

Xác định ID, thứ tự, trạng thái thiếu, phần tử trùng, phép biến đổi, quy tắc số học và tác dụng phụ. Chuẩn bị kiểm thử cho các trường hợp biên.

### Bước 3. Tách phép xử lý ra khỏi đối tượng

Biểu diễn phép biến đổi như một hàm nhận dữ liệu và trả kết quả hoặc cập nhật một vùng được sở hữu rõ ràng. Tránh truy cập trạng thái toàn cục không có trong hợp đồng.

### Bước 4. Đổi đơn vị API

Thử chuyển **updateOne(record)** sang **updateMany(records)** hoặc **updateRange(dataset, begin, end)**. Kiểm tra lợi ích từ giảm round-trip và điều phối trước khi viết lại layout.

### Bước 5. Đổi layout khi có bằng chứng

Thử AoS liên tục, SoA hoặc chunk khi hot path chỉ dùng một số trường. Xác định nguồn sự thật, ID và cách bảo trì chỉ mục khi thêm/xóa.

### Bước 6. Kiểm soát ownership

Quy định ai được sửa bộ đệm, lúc nào công bố dữ liệu mới, khi nào người đọc thôi cần phiên bản cũ và lúc nào vùng nhớ có thể được tái sử dụng.

### Bước 7. Thiết kế lỗi và retry

Xác định phạm vi transaction, partial success, idempotency và checkpoint. Đừng để hành vi retry thay đổi ngữ nghĩa dữ liệu.

### Bước 8. Đo đầu-cuối

So sánh tổng thời gian, throughput, p95/p99, cấp phát, băng thông, cache miss, chi phí chuyển layout, tỷ lệ lỗi và chi phí retry. Giữ cùng tập dữ liệu và kết quả nghiệp vụ.

## 15. Những nhầm lẫn thường gặp

### “Có hàm nhận danh sách là đã xử lý theo dữ liệu”

Chưa chắc. Hàm có thể vẫn gọi từng phương thức đối tượng với layout rời rạc. Một batch đúng nghĩa cần hợp đồng rõ và nên khấu hao được chi phí hoặc khai thác mẫu truy cập phù hợp.

### “SoA chắc chắn nhanh hơn AoS”

Sai. AoS liên tục đã có locality tốt khi một thao tác dùng hầu hết các trường của bản ghi. SoA cần nhiều cột và đòi hỏi quản lý đồng bộ chúng.

### “Batch càng lớn càng nhanh”

Batch lớn có thể tăng bộ nhớ đỉnh, độ trễ chờ, thời gian transaction và chi phí retry. Đo kích thước theo số phần tử, byte và thời gian.

### “Có SIMD là nhanh theo đúng số lane”

Không. Băng thông, nhánh, lệnh phụ, dữ liệu không liên tục và phần mã không vector hóa có thể giới hạn mức tăng tốc.

### “Bất biến nghĩa là cấm mọi cập nhật tại chỗ”

Một builder hoặc buffer do một system sở hữu có thể được phép sửa trong pha xử lý. Điều quan trọng là không làm rò rỉ trạng thái dang dở và có ranh giới công bố rõ ràng.

### “Chunk nào cũng có thể chạy song song”

Chỉ đúng khi không có phụ thuộc chéo hoặc ghi chung trái hợp đồng. Phải xét thứ tự, phụ thuộc trạng thái, data race và phép reduce.

### “Một request batch tương đương một transaction”

Tính nguyên tử phụ thuộc khả năng của API, hệ quản trị và cơ chế transaction, không phụ thuộc số request.

### “Benchmark vòng lặp đã đủ”

Chưa đủ nếu ứng dụng thực phải chuyển đổi dữ liệu, xây chỉ mục, cấp phát bộ đệm hoặc ghi kết quả. Đo đầy đủ đường xử lý.

## 16. Checklist quyết định

Trước khi chuyển sang xử lý tập dữ liệu, hãy trả lời:

1. Các phần tử có thể biến đổi độc lập không?
2. Hợp đồng đầu vào/đầu ra đã nêu rõ ID, thứ tự và giá trị thiếu chưa?
3. Những trường nào thực sự xuất hiện trong hot path?
4. Nút thắt nằm ở CPU, cache, RAM, mạng hay cơ sở dữ liệu?
5. API xử lý tập có giảm chi phí cố định đáng kể không?
6. Chunk/batch phải giới hạn theo số bản ghi, byte hay thời gian?
7. Có phụ thuộc theo khóa hoặc giữa các phần tử không?
8. Lỗi một phần tử làm ảnh hưởng cả batch như thế nào?
9. Ai sở hữu bộ đệm và lúc nào trạng thái được công bố?
10. Benchmark có kiểm tra cả tính đúng đắn và hiệu năng đầu-cuối không?

Không phải lúc nào cũng nên batch. Một thao tác tương tác đơn lẻ cần phản hồi ngay có thể phù hợp hơn với API một phần tử.

## 17. Bài tập tự kiểm tra

### Bài 1. Đổi đơn vị API hay đổi layout?

Một hệ thống chuyển từ 50.000 request cập nhật học viên sang 100 request, mỗi request 500 học viên, nhưng vẫn giữ học viên dưới dạng đối tượng.

**Câu hỏi:** Thay đổi chính nằm ở đâu và vì sao có thể tăng tốc?

**Gợi ý:** Chủ yếu là đơn vị API; giảm round-trip, setup, xác thực và transaction. Chưa có bằng chứng memory layout được cải thiện.

### Bài 2. Viết hợp đồng chuyển động

Một hệ thống bỏ qua entity không hoạt động và chỉ thay x/y khi cập nhật. Hãy nêu ít nhất năm bất biến cần giữ khi chuyển sang SoA.

**Gợi ý:** ID ổn định, các cột cùng độ dài, inactive giữ nguyên, x/y cập nhật theo dt, vận tốc giữ nguyên, thứ tự và chính sách số học rõ.

### Bài 3. Thay vòng lặp nhưng chưa đổi dữ liệu

Một nhóm đổi từ gọi **particle.advance(dt)** cho từng đối tượng sang **advance_all(particles, dt)**, nhưng bên trong hàm mới vẫn gọi **particle.advance(dt)**. Vì sao chưa thể kết luận sẽ tăng tốc?

**Gợi ý:** Layout và lượng công việc có thể không đổi; compiler có thể đã inline phương thức cũ.

### Bài 4. Tính số chunk

Có **125.000** phần tử, kích thước chunk tối đa **4.096**. Cần bao nhiêu chunk và chunk cuối có bao nhiêu phần tử?

**Đáp án:** \(\lceil125000/4096\rceil=31\) chunk; 30 chunk đầu có 4.096 phần tử và chunk cuối có **2.120** phần tử.

### Bài 5. Chọn AoS hay SoA

Một bản ghi có x, y, vx, vy, name và description. MovementSystem chỉ dùng bốn trường số; màn hình hồ sơ cần đủ tất cả trường.

**Gợi ý:** SoA hoặc chunk cho dữ liệu số nóng, AoS có thể thuận lợi khi truy vấn toàn bộ một bản ghi. Nếu tách hot/cold, cần ID và chỉ mục nhất quán.

### Bài 6. Giới hạn theo byte

Một batch tối đa 1.000 bản ghi nhưng mỗi bản ghi có payload từ 1 KB đến 10 MB. Vì sao giới hạn chỉ theo số bản ghi chưa đủ?

**Gợi ý:** Tổng byte có thể rất lớn; cần thêm giới hạn byte, thời gian chờ và thời gian xử lý.

### Bài 7. Chi phí cố định

Một dịch vụ xử lý 10.000 đối tượng, mỗi request tốn 2 ms setup. Nếu batch có 500 phần tử, chi phí setup lý tưởng giảm từ bao nhiêu xuống bao nhiêu?

**Đáp án:** Từ **20 giây** xuống **40 ms**, chưa tính thời gian xử lý và overhead của batch.

### Bài 8. Kiểm tra trùng toàn tập

Một mã học viên xuất hiện trong chunk 1 và chunk 100. Vì sao kiểm tra trùng chỉ bên trong mỗi chunk không phát hiện được? Đề xuất phương án.

**Gợi ý:** Ràng buộc duy nhất thuộc toàn tập; dùng hash set toàn cục, partition theo khóa hoặc sắp xếp rồi kiểm tra liền kề.

### Bài 9. Retry an toàn

Một batch 100 lệnh ghi danh timeout; server đã xử lý 70 lệnh nhưng client không biết lệnh nào. Cần hợp đồng gì để tránh ghi danh trùng?

**Gợi ý:** ID thao tác ổn định, idempotency key theo phần tử, truy vấn trạng thái theo ID và retry phần chưa được xác nhận.

### Bài 10. Khi nào không nên batch?

Người dùng thay đổi một cài đặt và cần kết quả ngay. Lưu lượng thấp, không có thao tác tương tự để gom cùng.

**Gợi ý:** Batch chờ 500 ms có thể làm tăng độ trễ mà không giảm chi phí đáng kể; xử lý một phần tử hợp lý hơn.

### Bài 11. SIMD không cải thiện tổng thời gian

Một vòng lặp được vector hóa nhưng thời gian toàn chương trình gần như không đổi. Hãy đưa ra hai giả thuyết và cách kiểm chứng.

**Gợi ý:** Vòng lặp chiếm ít thời gian hoặc đã bão hòa băng thông. Đo tỷ trọng hot path, byte/s, cache miss và throughput.

### Bài 12. ECS với component tùy chọn

MovementSystem chạy trên một triệu entity; một số không có Velocity, một số được thêm/xóa giữa các khung hình. Hãy mô tả cách chọn chunk và bảo vệ tính đúng đắn.

**Gợi ý:** Chỉ truy vấn entity có đủ Position và Velocity; cập nhật mapping khi chuyển chunk, giữ các cột khớp nhau và định nghĩa ranh giới đọc/ghi.

## Tổng kết

**Chuyển từ xử lý từng đối tượng sang xử lý tập dữ liệu** là quá trình làm rõ phép biến đổi và hợp đồng, gom công việc để giảm chi phí cố định, bố trí dữ liệu theo trường được dùng nhiều nhất và chia thành các chunk phù hợp. Phải giữ đúng ID, thứ tự, quy tắc nghiệp vụ, phạm vi lỗi và quyền sở hữu trong quá trình chuyển đổi.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy giữ phép xử lý tách khỏi mô hình dữ liệu, công bố trạng thái tại ranh giới rõ ràng, rồi dùng AoS/SoA, ECS, batching hoặc SIMD khi mẫu truy cập thực sự hưởng lợi. Không cần bỏ mọi xử lý từng phần tử: các thao tác nhỏ, độc lập và đòi hỏi phản hồi tức thì vẫn phù hợp với cách đó. **Bắt đầu bằng tính đúng đắn, tối ưu nút thắt đã đo, rồi kiểm chứng cả hợp đồng và hiệu năng đầu-cuối.**
