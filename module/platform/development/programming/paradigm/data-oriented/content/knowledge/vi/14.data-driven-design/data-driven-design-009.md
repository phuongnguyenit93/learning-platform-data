# So sánh nhiều bố trí bằng cùng một khối lượng công việc

## 1. Từ “bố trí nào nhanh hơn?” đến “bố trí nào phù hợp với công việc này?”

Trong **Data Oriented Programming (DOP)**, dữ liệu được mô tả bằng hợp đồng tường minh, trạng thái biến đổi được kiểm soát và xử lý được tách khỏi mô hình dữ liệu. Ở phần thiết kế theo dữ liệu hướng hiệu năng, chúng ta còn quan tâm cách các giá trị được bố trí trên bộ nhớ để phục vụ những thao tác xảy ra thường xuyên. Một câu hỏi rất dễ gây hiểu lầm là:

> “Array of Structures (AoS) hay Structure of Arrays (SoA) nhanh hơn?”

Câu hỏi này thiếu điều kiện. Nếu mỗi thao tác cần toàn bộ thuộc tính của một thực thể, AoS có thể thuận lợi. Nếu ta quét hàng triệu thực thể nhưng chỉ dùng hai trường, SoA có thể tải ít dữ liệu không cần thiết hơn. Nếu phần lớn yêu cầu là tìm theo ID ngẫu nhiên, chỉ mục và chi phí truy cập gián tiếp có thể quan trọng hơn cả sự khác biệt AoS–SoA.

**Không có một bố trí bộ nhớ thắng trên mọi workload.** Cách đúng là:

1. Xác định **cùng dữ liệu logic, cùng hợp đồng kết quả và cùng khối lượng công việc**.
2. Chạy các phép xử lý tương đương trên từng bố trí.
3. Kiểm tra **tính đúng đắn trước khi đo tốc độ**.
4. Đo thời gian, thông lượng, bộ nhớ, chi phí xây dựng/chuyển đổi và hành vi trên các quy mô.
5. Chọn phương án theo tiêu chí của ứng dụng thật, không chọn theo một benchmark có lợi cho bố trí ưa thích.

Sau bài học, bạn sẽ biết thiết kế ma trận benchmark công bằng, viết ví dụ AoS/SoA có cùng ngữ nghĩa, tránh các lỗi đo phổ biến, đánh giá tradeoff của index/ECS/AoSoA, và đưa ra quyết định có thể giải thích bằng dữ liệu.

## 2. “Cùng workload” nghĩa là những gì phải giữ nguyên?

**Workload** là tập thao tác mà hệ thống thực hiện trên dữ liệu, cùng tần suất, kích thước, cách phân bố truy cập và yêu cầu đầu ra. Nó không đơn thuần là “chạy cùng một vòng lặp `for`”.

Ví dụ, một dịch vụ học tập có thể thực hiện trong mỗi chu kỳ:

- Quét tiến độ của toàn bộ học viên để tính thống kê.
- Cập nhật điểm và số bài hoàn thành cho học viên đang hoạt động.
- Tra cứu tiến độ một học viên theo ID.
- Xuất dữ liệu sang API hoặc lưu snapshot.

Mỗi thao tác đánh vào bộ nhớ khác nhau: quét tuần tự, chỉ đọc vài cột, cập nhật nhiều trường, truy cập ngẫu nhiên theo ID và chuyển định dạng. Thay đổi tỷ lệ các thao tác có thể đảo ngược thứ hạng giữa các bố trí.

### 2.1. Năm yếu tố phải khóa chặt khi so sánh

| Yếu tố | Điều phải giống hoặc được ghi rõ |
|---|---|
| **Dữ liệu logic** | Cùng số lượng hàng, các giá trị, ID, tính duy nhất, null, tỷ lệ active và phân bố giá trị |
| **Ngữ nghĩa thao tác** | Cùng điều kiện lọc, cùng công thức, cùng số lần cập nhật, cùng chính sách lỗi và tính nhất quán |
| **Lịch thao tác** | Cùng thứ tự các bước, tỷ lệ đọc/ghi, kích thước batch và phân bố truy vấn |
| **Điều kiện môi trường** | Cùng phần cứng, compiler/runtime, cấu hình tối ưu, số thread và chính sách cấp phát |
| **Đầu ra** | Cùng tập bản ghi, cùng trạng thái sau cập nhật, cùng giá trị thống kê trong sai số cho phép |

Nếu phiên bản SoA dùng SIMD còn phiên bản AoS cố ý bị tắt tối ưu, phép đo có thể vẫn hữu ích cho một **so sánh hệ thống hoàn chỉnh**, nhưng không được kết luận mức tăng đó chỉ do khác bố trí. Cần tách rõ so sánh **riêng layout** với so sánh **cả layout và thuật toán đã tối ưu hóa**.

### 2.2. Cùng ngữ nghĩa không nhất thiết có cùng số lệnh

Đổi AoS thành SoA là để chương trình có thể tải ít byte hoặc vector hóa tốt hơn. Nếu buộc hai chương trình phải có cùng số lệnh máy, ta đã vô tình loại bỏ một phần lợi ích cần đánh giá. Vì vậy:

- **Giữ bất biến mục tiêu nghiệp vụ và kết quả.**
- **Cho phép thuật toán thực hiện khác đi** khi nó là một phương án thiết kế hợp lệ.
- **Ghi lại những gì thay đổi**: layout, thuật toán, index, batch, khả năng SIMD hay cache.
- **Dùng nhiều nhóm thử nghiệm** để phân biệt tác dụng của từng thay đổi.

Hai phép triển khai có độ phức tạp `O(N)` vẫn có thể khác nhau đáng kể về cache miss, instruction count, branch prediction và bandwidth. Big-O không thay thế được benchmark.

## 3. Các bố trí cần đặt lên bàn cân

Giả sử mỗi thực thể có ID, vị trí, vận tốc và cờ active. Có nhiều cách biểu diễn cùng tập giá trị:

### 3.1. AoS — Array of Structures

~~~text
row[0] = [id, x, y, vx, vy, active]
row[1] = [id, x, y, vx, vy, active]
row[2] = [id, x, y, vx, vy, active]
...
~~~

**Ưu điểm:** các trường của một thực thể nằm gần nhau, tiện khi đọc/ghi cả thực thể, dễ thể hiện trong API hoặc logic xử lý từng object.

**Hạn chế:** quét chỉ một trường có thể phải tải cache line chứa nhiều trường không dùng. Trên JavaScript, mảng object không nhất thiết là một mảng struct nhị phân liền kề; phải hiểu runtime thật.

### 3.2. SoA — Structure of Arrays

~~~text
id:     [id0, id1, id2, ...]
x:      [ x0,  x1,  x2, ...]
y:      [ y0,  y1,  y2, ...]
vx:     [vx0, vx1, vx2, ...]
vy:     [vy0, vy1, vy2, ...]
active: [ a0,  a1,  a2, ...]
~~~

**Ưu điểm:** thuận lợi cho quét/lọc theo một vài trường, dễ xử lý nhiều phần tử cùng kiểu và có thể giúp vectorization.

**Hạn chế:** phải giữ các mảng đồng bộ về số hàng và vị trí; khi xử lý toàn bộ một thực thể, phải đọc nhiều vùng khác nhau. Đổi thứ tự hoặc xóa hàng phải cập nhật tất cả cột liên quan.

### 3.3. AoSoA — Array of Structures of Arrays

~~~text
block 0: x[0..7], y[0..7], vx[0..7], vy[0..7], active[0..7]
block 1: x[8..15], y[8..15], vx[8..15], vy[8..15], active[8..15]
...
~~~

**Ưu điểm:** kết hợp tính cục bộ theo block với tải vector theo từng trường; có thể phù hợp cho kernel SIMD hoặc batch.

**Hạn chế:** logic index phức tạp hơn (`block = i / B`, `lane = i % B`), xử lý tail khi số phần tử không chia hết block, và hiệu quả phụ thuộc block size, ISA, cache và truy vấn.

### 3.4. Bố trí lai (hybrid / hot-cold split)

~~~text
Hot columns: [id, x, y, active]       được dùng mỗi frame
Cold fields: [displayName, notes, ...] ít khi được đọc
~~~

Không bắt buộc chuyển **mọi** trường sang SoA. Ta có thể giữ các trường cần cùng nhau ở một nhóm liên tục, tách trường ít dùng ra vùng cold, hoặc giữ vài nhóm nhỏ theo thao tác.

### 3.5. ECS, sparse set, archetype và cột dữ liệu

- **ECS sparse set:** dense array cho các entity có component, ánh xạ ID sang vị trí. Thuận lợi khi quét component, nhưng thêm tầng tra cứu và cần cập nhật mapping khi xóa.
- **ECS archetype / chunk:** các entity có cùng nhóm component được đặt chung chunk. Phép xử lý chỉ cần vài component có thể duyệt các chunk phù hợp.
- **Columnar data:** mỗi cột có buffer riêng, có thể thêm validity bitmap, offsets, dictionary encoding và nén khi dữ liệu biến độ dài.
- **Indexed layout:** dữ liệu chính nằm trong mảng/cột liên tục, còn map/sorted index giúp truy vấn theo ID hoặc thuộc tính khác.

Đây không phải những lựa chọn loại trừ nhau. Một hệ thống có thể dùng SoA trong các chunk ECS và hash map để tra cứu ID, hoặc dùng AoSoA cho bộ tính toán rồi chuyển kết quả sang định dạng API theo hàng.

## 4. Thiết kế ca thử: cùng một tập thực thể, nhiều kiểu truy cập

Ta chọn một bài toán xử lý thực thể có sáu trường logic:

~~~text
Entity = {
  id: integer,
  x: float,
  y: float,
  vx: float,
  vy: float,
  active: boolean
}
~~~

Mỗi thực thể có vị trí, vận tốc và trạng thái hoạt động. Dữ liệu dùng để minh họa cách xử lý theo cột; nó cũng giống mô hình position/velocity trong DOD/ECS.

Đặt ba workload độc lập:

| Mã | Thao tác | Trường cần dùng | Đặc tính |
|---|---|---|---|
| **W1** | Tính tổng `x` của các entity active | `active, x` | Quét toàn bộ, ít trường |
| **W2** | Cập nhật `x += vx*dt`, `y += vy*dt` cho entity active rồi lấy checksum | `active, x, y, vx, vy` | Quét và ghi nhiều trường |
| **W3** | Trả về một số entity theo danh sách ID ngẫu nhiên | `id`/index và trường trả về | Truy cập ngẫu nhiên, có lookup gián tiếp |

Để so công bằng:

- Dùng **cùng N entity**, cùng giá trị ban đầu và cùng tỷ lệ active.
- Dùng **cùng `dt`**, điều kiện `active != 0` và cùng độ chính xác phép tính.
- Dùng **cùng danh sách ID tra cứu W3**, kể cả tỷ lệ ID không tồn tại.
- Với W2, **khôi phục cùng snapshot trước mỗi lần đo**; không để vòng lặp sau chạy trên trạng thái đã thay đổi.
- Với W3, tính cả chi phí xây index trong kịch bản end-to-end hoặc phân loại rõ rằng index đã được xây sẵn.
- Chọn nhiều giá trị `N` thay vì chỉ một quy mô: ví dụ vài nghìn, vài trăm nghìn, vài triệu entity.

### 4.1. Tỷ trọng workload quyết định cách chọn

Hai ứng dụng sử dụng cùng mô hình entity có thể cần bố trí khác nhau:

| Ứng dụng giả định | Quét W1 | Cập nhật W2 | Lookup W3 |
|---|---:|---:|---:|
| Công cụ phân tích định kỳ | 75% | 15% | 10% |
| Mô phỏng cập nhật liên tục | 10% | 80% | 10% |
| API tra cứu cá nhân hóa | 15% | 10% | 75% |

Các tỷ trọng ở đây là **đầu vào giả định để thiết kế benchmark**, không phải thống kê đo được. Trong thực tế cần lấy từ logging, tracing hoặc cấu hình tải dự kiến.

Tối ưu W1 có thể không giúp ứng dụng thiên về W2 hoặc W3. “Bố trí thắng benchmark tổng hợp” chỉ có nghĩa khi benchmark phản ánh đúng tần suất và mục tiêu của ứng dụng.

## 5. Mô hình dữ liệu và hai cách biểu diễn trong C++17

C++ là lựa chọn minh họa phù hợp cho bài này vì `std::vector<T>` lưu các phần tử `T` liên tục, làm rõ sự khác biệt giữa một mảng struct và các mảng trường. Trong JavaScript/TypeScript, muốn kiểm soát bố trí nhị phân tương tự cần typed arrays hoặc `ArrayBuffer` chứ không thể suy ra từ `Array<object>`.

Đoạn code dưới đây là một ví dụ tương đối đầy đủ: cả AoS và SoA được sinh từ **cùng dữ liệu gốc**, có hai kernel W1/W2 và phép kiểm tra kết quả.

~~~cpp
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct Entity {
    std::uint32_t id;
    float x, y, vx, vy;
    std::uint32_t active;  // 0 hoặc 1
};

struct Columns {
    std::vector<std::uint32_t> id, active;
    std::vector<float> x, y, vx, vy;

    std::size_t size() const { return id.size(); }
};

std::vector<Entity> generateRows(std::size_t n) {
    if (n >= std::numeric_limits<std::uint32_t>::max()) {
        throw std::range_error("Quá nhiều ID cho ví dụ uint32");
    }
    std::vector<Entity> rows;
    rows.reserve(n);
    for (std::size_t i = 0; i < n; ++i) {
        const auto u = static_cast<std::uint32_t>(i);
        rows.push_back({
            u + 1,
            static_cast<float>(i % 997) * 0.25f,
            static_cast<float>(i % 491) * 0.125f,
            static_cast<float>(static_cast<int>(i % 17) - 8) * 0.01f,
            static_cast<float>(static_cast<int>(i % 13) - 6) * 0.01f,
            i % 5 == 0 ? 0u : 1u
        });
    }
    return rows;
}

Columns toColumns(const std::vector<Entity>& rows) {
    Columns c;
    const auto n = rows.size();
    c.id.reserve(n);
    c.active.reserve(n);
    c.x.reserve(n); c.y.reserve(n);
    c.vx.reserve(n); c.vy.reserve(n);

    for (const auto& r : rows) {
        c.id.push_back(r.id);
        c.active.push_back(r.active);
        c.x.push_back(r.x);
        c.y.push_back(r.y);
        c.vx.push_back(r.vx);
        c.vy.push_back(r.vy);
    }
    return c;
}

// W1: chỉ đọc active và x.
double sumActiveX(const std::vector<Entity>& rows) {
    double sum = 0.0;
    for (const auto& r : rows) {
        if (r.active != 0) sum += r.x;
    }
    return sum;
}

double sumActiveX(const Columns& c) {
    double sum = 0.0;
    for (std::size_t i = 0; i < c.size(); ++i) {
        if (c.active[i] != 0) sum += c.x[i];
    }
    return sum;
}

// W2: cập nhật đúng cùng điều kiện, công thức, thứ tự.
double advance(std::vector<Entity>& rows, float dt) {
    double sum = 0.0;
    for (auto& r : rows) {
        if (r.active == 0) continue;
        r.x += r.vx * dt;
        r.y += r.vy * dt;
        sum += static_cast<double>(r.x) + r.y;
    }
    return sum;
}

double advance(Columns& c, float dt) {
    double sum = 0.0;
    for (std::size_t i = 0; i < c.size(); ++i) {
        if (c.active[i] == 0) continue;
        c.x[i] += c.vx[i] * dt;
        c.y[i] += c.vy[i] * dt;
        sum += static_cast<double>(c.x[i]) + c.y[i];
    }
    return sum;
}

void checkEquivalent(const std::vector<Entity>& a,
                     const Columns& b) {
    if (a.size() != b.size()) {
        throw std::runtime_error("Lệch số hàng");
    }
    for (std::size_t i = 0; i < a.size(); ++i) {
        if (a[i].id != b.id[i] || a[i].active != b.active[i] ||
            std::abs(a[i].x - b.x[i]) > 0.0001f ||
            std::abs(a[i].y - b.y[i]) > 0.0001f ||
            std::abs(a[i].vx - b.vx[i]) > 0.0001f ||
            std::abs(a[i].vy - b.vy[i]) > 0.0001f) {
            throw std::runtime_error("Lệch dữ liệu tại hàng " +
                                     std::to_string(i));
        }
    }
}

using Clock = std::chrono::steady_clock;

template <class Layout, class Kernel>
std::pair<double, double> medianMs(
    const Layout& initial, Kernel kernel, int repetitions
) {
    std::vector<double> durations;
    durations.reserve(static_cast<std::size_t>(repetitions));
    double lastChecksum = 0.0;

    for (int rep = 0; rep < repetitions; ++rep) {
        // Khôi phục từ cùng snapshot, KHÔNG tính thời gian copy.
        auto working = initial;
        const auto t0 = Clock::now();
        const double checksum = kernel(working);
        const auto t1 = Clock::now();

        if (!std::isfinite(checksum)) {
            throw std::runtime_error("Checksum không hợp lệ");
        }
        lastChecksum = checksum;
        const auto ms =
            std::chrono::duration<double, std::milli>(t1 - t0).count();
        durations.push_back(ms);
    }
    std::sort(durations.begin(), durations.end());
    return {durations[durations.size() / 2], lastChecksum};
}

int main() {
    const std::size_t n = 1'000'000;
    const float dt = 0.25f;
    const auto rows = generateRows(n);
    const auto cols = toColumns(rows);

    // Kiểm tra tính tương đương TRƯỚC benchmark.
    checkEquivalent(rows, cols);
    auto rowsOnce = rows;
    auto colsOnce = cols;
    const double checksumRow = advance(rowsOnce, dt);
    const double checksumCol = advance(colsOnce, dt);
    checkEquivalent(rowsOnce, colsOnce);
    const double scale =
        std::max({1.0, std::abs(checksumRow), std::abs(checksumCol)});
    if (std::abs(checksumRow - checksumCol) > 1e-7 * scale) {
        throw std::runtime_error("Lệch checksum W2");
    }

    auto [scanRowsMs, scanRowsSum] =
        medianMs(rows, [](const auto& data) {
            return sumActiveX(data);
        }, 9);
    auto [scanColsMs, scanColsSum] =
        medianMs(cols, [](const auto& data) {
            return sumActiveX(data);
        }, 9);
    auto [updateRowsMs, updateRowsSum] =
        medianMs(rows, [dt](auto& data) {
            return advance(data, dt);
        }, 9);
    auto [updateColsMs, updateColsSum] =
        medianMs(cols, [dt](auto& data) {
            return advance(data, dt);
        }, 9);

    std::cout << "sizeof(Entity)=" << sizeof(Entity) << " bytes\n";
    std::cout << "W1 rows (ms)=" << scanRowsMs
              << " checksum=" << scanRowsSum << "\n";
    std::cout << "W1 cols (ms)=" << scanColsMs
              << " checksum=" << scanColsSum << "\n";
    std::cout << "W2 rows (ms)=" << updateRowsMs
              << " checksum=" << updateRowsSum << "\n";
    std::cout << "W2 cols (ms)=" << updateColsMs
              << " checksum=" << updateColsSum << "\n";
}
~~~

Biên dịch trên môi trường có compiler C++17 thích hợp, ví dụ:

~~~bash
g++ -std=c++17 -O3 -march=native comparison.cpp -o comparison
./comparison
~~~

**Không có kết quả benchmark mặc định cho ví dụ này.** Chạy trên CPU của bạn và báo môi trường đo; các giá trị thời gian trong output sẽ tùy máy, compiler, dữ liệu và tải nền.

### 5.1. Kiểm soát đúng đắn của code

- `generateRows` tạo cùng ID, vị trí, vận tốc và trạng thái cho cả hai bố trí; `toColumns` chỉ chuyển cách lưu.
- `sumActiveX` có cùng điều kiện lọc và cùng thứ tự cộng từ hàng 0 đến hàng `N-1`.
- `advance` thực hiện cùng phép cập nhật trên hai bố trí; `checkEquivalent` xác nhận trạng thái sau một bước.
- Sai số dấu phẩy động cần được đặt theo ứng dụng thật. Với SIMD hoặc phép tổng hợp song song làm thay đổi thứ tự cộng, phép so sánh bit-by-bit thường không phù hợp; đồng thời **ngưỡng sai số quá rộng có thể che giấu lỗi**.
- `medianMs` dùng bản copy trước mỗi lượt để ngăn W2 tích lũy cập nhật qua nhiều lượt.

### 5.2. Giới hạn có chủ ý của harness

Đoạn code là **điểm khởi đầu để học cách so sánh**, chưa phải bộ đo benchmark chuẩn. Việc copy dữ liệu ngay trước khi bắt đầu timer có thể làm dữ liệu “ấm” trong cache; điều này quan trọng khi muốn đo DRAM streaming. Nó cũng có thể tạo khác biệt giữa bố trí vì số mảng được copy khác nhau. Ngoài ra, phần cập nhật W2 có thể được compiler tối ưu khác nhau; để kiểm tra công bằng hơn, cần đo trên nhiều `N`, quan sát trạng thái của buffer sau benchmark khi cần và dùng profiler để hiểu mã máy.

Đối với phép đo nghiêm túc:

1. Tách phép đo **warm-cache** khỏi phép đo **vượt LLC/đọc DRAM**.
2. Đảo/thay đổi thứ tự chạy AoS và SoA giữa các lượt để giảm bias do nhiệt độ/turbo.
3. Chạy nhiều vòng hơn, ghi cả phân bố và độ phân tán, không chỉ một median.
4. Kiểm soát CPU affinity, tần số, thread và tải nền khi môi trường cho phép.
5. So sánh end-to-end bao gồm chi phí build, chuyển đổi và export trong một phép đo riêng.

## 6. Tách chi phí kernel, chuyển đổi và vòng đời

Một phép đo thường vô tình chỉ tính “phần nhanh nhất” của phương án mới:

~~~text
API nhận object/JSON
       |
       v
Validate và decode
       |
       v
Chuyển AoS -> SoA     <-- chi phí C_convert có thể rất đáng kể
       |
       v
Chạy kernel nhiều lần <-- thường là phần được benchmark riêng
       |
       v
Chuyển SoA -> object
       |
       v
Serialize + trả kết quả
~~~

Nếu trong ứng dụng thật, mỗi request chỉ chạy kernel đúng một lần rồi trả object, chi phí chuyển đổi có thể lớn hơn lợi ích tính toán. Ngược lại, nếu dữ liệu nằm dạng SoA trong hàng nghìn lần xử lý trước khi export, chi phí chuyển đổi được **phân bổ qua nhiều lần dùng**.

Ta có thể lập mô hình:

\[
T_{\mathrm{AoS}} = B_A + K_A \times R + E_A
\]
\[
T_{\mathrm{SoA}} = B_S + K_S \times R + E_S
\]

Trong đó:

- `B`: thời gian nạp dữ liệu và xây bố trí/index.
- `K`: thời gian chạy một lần kernel với cùng công việc.
- `R`: số lần kernel được dùng lại trước khi dữ liệu bị hủy hoặc đổi hoàn toàn.
- `E`: thời gian export, serialize hoặc chuyển về bố trí cần cho consumer.

Nếu `K_S < K_A` nhưng `B_S + E_S > B_A + E_A`, SoA chỉ đáng dùng khi `R` đủ lớn:

\[
R >
\frac{(B_S+E_S)-(B_A+E_A)}
{K_A-K_S}
\quad\text{(khi mẫu số dương).}
\]

Đây là công thức **ngưỡng hòa vốn lý tưởng**. Nó chưa tính GC, cấp phát, cạnh tranh memory, thay đổi kích thước dữ liệu hoặc việc một phương án phải duy trì index qua nhiều đợt cập nhật. Hãy dùng công thức như một cách đặt câu hỏi, không như lời dự đoán tuyệt đối.

### Ví dụ số giả định

Giả sử để minh họa: xây/chuyển SoA tốn thêm 20 ms, mỗi lượt xử lý tiết kiệm 0,5 ms, chi phí export bằng nhau. Ngưỡng hòa vốn là:

\[
R > \frac{20}{0.5}=40.
\]

Nếu dữ liệu chỉ được xử lý 5 lượt rồi bỏ, cải thiện kernel không bù chi phí chuyển đổi. Nếu xử lý 1.000 lượt, nó có thể đáng giá. **Những số này là dữ liệu giả định để học công thức, không phải kết quả đo AoS hay SoA thực tế.**

## 7. Đo chi phí bộ nhớ trước khi xem tốc độ

Ở ví dụ C++:

- Mỗi entity logic có sáu trường, tất cả cùng dùng 4 byte: `id`, `x`, `y`, `vx`, `vy` và `active`.
- AoS thường có `sizeof(Entity) = 24` byte trên các ABI phổ biến, nhưng phải in `sizeof` để xác nhận padding và alignment của compiler.
- SoA dùng sáu vector, mỗi phần tử ứng với sáu giá trị 4 byte: tổng dữ liệu payload cũng xấp xỉ 24 byte/hàng, **chưa tính capacity dư và metadata vector**.

Với một triệu hàng, payload lý tưởng ở cả hai dạng xấp xỉ 24 MB theo đơn vị thập phân. Nhưng **lượng byte phải tải cho từng kernel có thể khác**:

| Kernel | Trường được dùng | Byte logic cần đọc/ghi (ước lượng tối thiểu) |
|---|---|---|
| W1 – chỉ cộng `x` nếu active | `active`, `x` | Khoảng 8 byte/hàng cho SoA trong cách biểu diễn ví dụ |
| W1 – cùng thao tác trên AoS | Hai trường nằm trong record 24 byte | Phép quét tuần tự có thể kéo qua các line chứa cả trường không dùng |
| W2 – cập nhật vị trí | `active`, `x`, `y`, `vx`, `vy` | Nhiều trường của mỗi hàng, lợi thế cắt cột ít hơn |
| W3 – lấy entity theo ID | Chỉ mục và các trường trả về | Phụ thuộc index, độ phân tán truy cập và số trường cần |

Con số “8 byte/hàng” là **byte giá trị logic** của hai cột `active` và `x`. Nó không tự bằng lưu lượng DRAM: cache line, store traffic, write allocate, prefetch và reuse có thể làm traffic thực tế khác. Với W2, ghi có thể gây read-for-ownership; tính chính xác bandwidth cần công cụ đo phù hợp.

### 7.1. Footprint của chỉ mục

Nếu cần lookup `id -> row`, một bảng position 32 bit có **4 byte trên mỗi entry logic**. Với mười triệu ID, riêng mảng position 32 bit có thể là 40 MB. Hash map còn có bucket, key, load factor và overhead allocator, nên không thể giả định nó chỉ dùng `4N` byte.

Chuyển sang SoA nhưng phải thêm nhiều index, cache và object trung gian có thể khiến tổng footprint lớn hơn AoS. Do đó, hãy đo:

- Bộ nhớ payload.
- Capacity dư và padding.
- Metadata, validity, offset, index và dictionary (nếu có).
- Bộ nhớ tạm khi chuyển đổi/sort/gather.
- Peak RSS/heap chứ không chỉ kích thước sau khi ổn định.

## 8. Working set, cache line và locality làm thứ hạng thay đổi

Một phương án có thể thắng ở `N=5.000` nhưng thua ở `N=5.000.000` vì kích thước working set vượt các tầng cache.

~~~text
Workload nhỏ:
  toàn bộ data / index có thể nằm trong L2/L3
  -> cache miss ít, overhead nhánh và vòng lặp lộ rõ

Workload lớn:
  working set vượt LLC
  -> băng thông DRAM, locality và cache miss quan trọng hơn

Lookup ngẫu nhiên:
  index cache line -> position -> data cache line
  -> dependent loads có thể chi phối latency
~~~

### Tính cục bộ không gian

Trong phép quét W1, SoA đặt `x[0], x[1], ...` cạnh nhau và tương tự với `active`, làm phần lớn byte được tải có ích cho truy vấn. AoS có thể tải cache line chứa cả `y, vx, vy, id` không được dùng. Đây là lý do **giả thuyết** SoA có lợi cho W1.

### Tính cục bộ thời gian

Trong W2, một thực thể được cập nhật toàn bộ vị trí/vận tốc trong một lần. AoS đặt những trường đó cạnh nhau trong một record. Nếu kernel liên tục dùng lại một thực thể hoặc cache nóng, AoS có thể cạnh tranh tốt hoặc thắng, tùy cách compiler phát sinh lệnh.

### Độ trễ truy cập và băng thông

Quét một mảng lớn thường có nhiều lần đọc độc lập, có thể tận dụng prefetch và memory-level parallelism. Tra cứu ID rồi đọc `data[position]` có thể phải chờ position trước khi biết địa chỉ data. Vì vậy, **số phép toán gần bằng nhau nhưng latency rất khác**.

Tỷ lệ L1/L2/LLC misses, DTLB misses, số bytes từ DRAM và memory stalls giúp giải thích phép đo. Không lấy một counter đơn lẻ làm bằng chứng tuyệt đối; tên và ý nghĩa counter khác nhau giữa CPU.

## 9. Selectivity và tỷ lệ active có thể đảo ngược kết quả

Giả sử điều kiện `active` chỉ chọn 1% hàng. Một kernel SoA có thể quét cờ active liên tục, rồi chỉ gather `x` hoặc vận tốc ở những hàng được chọn. Nếu chọn 99% hàng, gần như mọi cột đều phải được tải.

| Tỷ lệ chọn | Điều đáng quan sát | Chiến lược có thể hữu ích |
|---|---|---|
| 0,1% | Hầu hết hàng bị loại | Filter trên metadata nhỏ, late materialization |
| 10% | Một phần đáng kể được chọn | SoA, bitmap/selection vector hoặc batch |
| 50% | Nhánh có thể khó dự đoán | Branchless/vectorization nếu compiler và workload phù hợp |
| 95–100% | Gần như đọc/ghi mọi hàng | Quét tuần tự toàn bộ, AoS/SoA tùy trường cần |

Không thể kết luận layout chỉ từ một mức selectivity. Thay đổi tỷ lệ active cũng có thể làm thay đổi branch predictability: phân bố `1111100000...` theo block khác với phân bố ngẫu nhiên dù cùng tỷ lệ 50%.

### 9.1. Phân bố ID và thứ tự vật lý

Với W3, dữ liệu có thể được tra cứu theo:

- ID gần như tuần tự, trùng với vị trí hàng.
- ID ngẫu nhiên và rải rác.
- Phân bố lệch: 1% ID “hot” nhận 80% yêu cầu.
- Range query trả về các ID cùng một khoảng.

Các trường hợp này tạo working set và cache hit khác nhau. Nếu chỉ benchmark truy vấn tăng dần, ta có thể vô tình đo một phép quét thuận lợi thay vì **random lookup** mà ứng dụng thật thực hiện.

## 10. Cùng biểu diễn logic nhưng khác khả năng SIMD

SIMD (Single Instruction, Multiple Data) có thể xử lý nhiều phần tử cùng lúc. SoA thường thuận lợi cho kernel dạng:

~~~text
for i in 0..N-1:
    x[i] = x[i] + vx[i] * dt
~~~

Các giá trị `x` và `vx` nằm trong hai vùng liên tục, có thể tải nhiều phần tử theo vector. Với AoS, các trường `x` và `vx` của những entity kế tiếp cách nhau một record, nên tải vector có thể cần shuffle/gather hoặc compiler phải xử lý cách khác.

Nhưng phép lọc `if active`, phụ thuộc giữa các phần tử, aliasing hoặc layout không căn chỉnh có thể cản trở vectorization. Không tự gán nhãn “SoA = SIMD”, cũng không khẳng định compiler không thể vector hóa AoS.

### Cần kiểm tra điều gì?

- Compiler có vectorize kernel không? Dùng báo cáo vectorization hoặc profiler.
- Có khác biệt khi bật/tắt flags SIMD, fast-math, FMA không?
- Sai số số học có thay đổi do thứ tự cộng hoặc fused operation không?
- Thông lượng bị giới hạn bởi CPU compute hay memory bandwidth?
- Phần code xử lý tail khi số phần tử không chia hết vector width có đúng không?

**So sánh công bằng cần ghi flags compiler và các khác biệt về ngữ nghĩa floating-point**. Ví dụ, bật `-ffast-math` có thể làm thay đổi quy tắc đối với NaN, infinity, reassociation và độ chính xác; không nên bật tùy tiện chỉ cho một phương án.

## 11. Cùng dữ liệu nhưng thêm chỉ mục: được và mất gì?

Nếu W3 tra cứu theo ID ngẫu nhiên, một mảng AoS hoặc SoA không tự giải quyết việc ánh xạ ID sang position. Cả hai có thể cần một index bên ngoài:

~~~text
logicalId -> position
               |
               +-> rows[position]         (AoS)
               |
               '-> cols.x[position] ...   (SoA)
~~~

Nếu benchmark AoS dùng `unordered_map` trong khi SoA được truy cập bằng position đã biết sẵn, hai phương án **không làm cùng công việc**. Muốn so layout:

1. Cấp cho cả hai **cùng ánh xạ ID → position**, hoặc tính lookup trên cả hai.
2. Đo riêng **lookup index** và **gather payload**.
3. Trong end-to-end, tính cả chi phí xây/duy trì index.
4. Nếu một layout hỗ trợ index rẻ hơn do đặc điểm tổ chức, có thể xem đó là lợi thế, nhưng công bố rõ thay đổi hệ thống.

### 11.1. Chi phí các tầng tham chiếu

~~~text
id -> hash bucket -> position -> chunk -> column -> value
~~~

Mỗi tầng có thể bổ sung một lần đọc metadata và phụ thuộc bộ nhớ. Tuy nhiên, một index giúp tránh quét hàng triệu phần tử thường đáng giá. Sự so sánh cần xét **chi phí toàn bộ truy vấn**, không chỉ “có thêm một lần dereference”.

### 11.2. Duy trì index khi dữ liệu thay đổi

Khi xóa entity bằng swap-with-last, vị trí của entity cuối có thể đổi. Phải cập nhật `id → position` và mọi cột liên quan. Trong ECS sparse set hoặc archetype, đây là một bất biến quan trọng.

Một bố trí rất nhanh khi đọc nhưng cập nhật index đắt có thể không phù hợp workload ghi thường xuyên. Khi đo W2 hoặc W3 trong hệ thống động, hãy tính số lần thêm, xóa, compact, sắp xếp và xây lại index.

## 12. AoSoA và kích thước block là một biến thử nghiệm

AoSoA chia dữ liệu thành các block nhỏ. Với block size `B`, index logic `i` được tách:

\[
\text{block}=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
\text{lane}=i\bmod B
\]

Ví dụ:

~~~text
AoSoA B = 4
Block 0:
    x: [x0 x1 x2 x3]
    y: [y0 y1 y2 y3]
    vx:[v0 v1 v2 v3]

Block 1:
    x: [x4 x5 x6 x7]
    y: [y4 y5 y6 y7]
    vx:[v4 v5 v6 v7]
~~~

Block size có thể được chọn theo vector width, cache line, mức tái sử dụng trong kernel hoặc kích thước chunk. Nhưng block quá nhỏ tăng overhead metadata/chỉ số; block quá lớn có thể làm các trường nóng ở xa nhau hoặc tăng working set trước khi tái sử dụng.

**Không cố định B theo một con số “chuẩn” từ máy khác.** Hãy benchmark nhiều giá trị `B` trên phần cứng mục tiêu, với cùng workload và cùng dữ liệu. Nếu chương trình dùng cả CPU lẫn GPU, bố trí tối ưu cho mỗi thiết bị có thể khác nhau, dẫn tới nhu cầu chuyển đổi và đồng bộ.

## 13. ECS, archetype và tập entity thực sự được xử lý

Một lợi ích của ECS là hệ thống có thể chỉ duyệt các entity có đủ component mà một tác vụ cần. Ví dụ hệ thống di chuyển cần `Position`, `Velocity` và `Active`, còn hệ thống giao diện cần `Label` và `Avatar`.

Trong mô hình object lớn, mỗi entity có thể chứa nhiều trường mà hệ thống di chuyển không dùng. Trong ECS:

~~~text
System Move:
  query(Position, Velocity, Active)
  -> chỉ duyệt archetype/chunk phù hợp

System UI:
  query(Label, Avatar)
  -> dùng một tập component khác
~~~

Đây là sự thay đổi không chỉ về layout mà còn về **tập phần tử được quét**. Khi so sánh:

- Nếu phiên bản ECS bỏ qua entity không có Velocity, phiên bản AoS cũng cần áp dụng cùng tiêu chí.
- Nếu ECS đã chuẩn bị sẵn danh sách entity phù hợp, đo cả chi phí duy trì danh sách khi component thay đổi.
- Với entity thường xuyên thêm/bớt component, chuyển archetype có thể gây copy/move.
- Với sparse set, đọc component có thể cần ánh xạ ID → vị trí.

Một benchmark chỉ đo system di chuyển nóng, bỏ qua chi phí tạo/chuyển component và truy vấn hệ thống khác, **không đủ để kết luận toàn kiến trúc ECS tối ưu hơn**.

## 14. Đọc nhiều và ghi nhiều yêu cầu mô hình khác nhau

| Đặc điểm | Bố trí có thể thuận lợi | Giá phải trả |
|---|---|---|
| Quét một vài thuộc tính của nhiều hàng | SoA/columnar/hot-cold split | Đồng bộ các cột, có thể cần gather khi truy cập toàn entity |
| Cập nhật mọi trường của từng hàng | AoS hoặc block AoSoA | Có thể đọc cả trường ít dùng trong kernel khác |
| Thêm/xóa entity liên tục | Cấu trúc hỗ trợ insert/delete và index động | Fragmentation, di chuyển dữ liệu, duy trì mapping |
| Dataset lớn, phần lớn chỉ đọc | Columnar, nén, dictionary, index chọn lọc | Chi phí xây dựng/chuyển đổi và ghi delta |
| Truy vấn theo ID ngẫu nhiên | Map/direct table/handle + payload | Cache miss và bộ nhớ index |
| Batch SIMD trên cùng trường | SoA/AoSoA | Chuyển định dạng, mask/tail handling |

Một ứng dụng có thể cần hai bố trí cùng tồn tại: dữ liệu nguồn theo hàng để nhận transaction, bản sao theo cột để phân tích. Nhưng khi đó phải giải quyết **độ trễ đồng bộ** và **tính nhất quán giữa hai bản**, không chỉ benchmark tốc độ quét.

### 14.1. Snapshot và cập nhật có điều kiện

Nếu pipeline xây columnar snapshot `version=8` từ dữ liệu nguồn, hãy nêu rõ bản snapshot đại diện trạng thái đến thời điểm nào. Reader không nên vô tình kết hợp cột version 8 với index version 7. Một publish nguyên tử cho cùng bộ dữ liệu, copy-on-write hoặc giao thức version sẽ giúp tránh lỗi.

Đây cũng là điểm nối giữa DOP về **bất biến/hợp đồng dữ liệu** và DOD về **bố trí hiệu năng**: việc tối ưu không được phá danh tính, tính duy nhất hay tính nhất quán giữa các cột.

## 15. Thiết kế benchmark: microbenchmark và end-to-end

Ta nên có **hai lớp phép đo**, vì chúng trả lời hai câu hỏi khác nhau.

### 15.1. Microbenchmark cho từng kernel

Đo W1 và W2 riêng để xác định tác động của bố trí lên quét/lọc/cập nhật. Điều kiện:

- Dùng cùng dữ liệu và kết quả.
- Làm rõ working set có nằm trong cache hay vượt LLC.
- Không tính build/conversion nếu đang **cố ý đo riêng kernel**.
- Theo dõi checksum và trạng thái sau cập nhật.
- Đo nhiều kích thước và nhiều tỷ lệ active.

Microbenchmark trả lời: “Trong trạng thái dữ liệu đã được bố trí sẵn, kernel này chạy ra sao?”

### 15.2. End-to-end benchmark

Đo toàn bộ chuỗi:

~~~text
Decode input
    |
    v
Validate + transform
    |
    v
Build/index/layout
    |
    v
Run workloads W1/W2/W3 theo tỉ trọng thực
    |
    v
Serialize/export/persist
    |
    v
Phản hồi / kết quả hệ thống
~~~

End-to-end trả lời: “Với lịch vận hành thật và vòng đời dữ liệu thật, phương án nào đáp ứng mục tiêu tốt hơn?”

Ví dụ một pipeline xử lý batch 100.000 bản ghi rồi giải phóng dữ liệu có thể thua vì chuyển đổi layout; một dịch vụ giữ hàng triệu bản ghi trong RAM nhiều giờ lại có thể hưởng lợi đáng kể nếu cùng kernel chạy hàng nghìn lần.

### 15.3. Phân tích latency và throughput

**Latency** trả lời một đơn vị công việc mất bao lâu. **Throughput** trả lời mỗi giây hoàn thành bao nhiêu đơn vị. Tăng batch size có thể tăng throughput trong khi tăng latency chờ của một request riêng. Vì vậy, nếu hệ thống có SLA p95, không được chỉ tối ưu số bản ghi/giây.

Ghi rõ:

- Đơn vị đo: ms/request, ns/element, records/s, bytes/s.
- Percentile: median, p95, p99 nếu có ý nghĩa và đủ mẫu.
- Số thread, concurrency và giới hạn tài nguyên.
- Quy mô dữ liệu; tỷ lệ cache hit/miss nếu đo được.
- Kết quả đúng và số bản ghi thực sự được xử lý.

## 16. Kiểm soát nhiễu và thiên lệch phép đo

### 16.1. Warm-up, JIT và compiler

Trước khi đo, cần phân biệt:

- **C++/Rust/Go biên dịch trước:** compiler flags và phiên bản compiler ảnh hưởng mã máy; CPU có turbo/throttling.
- **JavaScript/Java/.NET có JIT:** các lượt đầu có thể chứa compilation, tiering và deoptimization.
- **Hệ thống có database/I/O:** connection pool, cache trang, network và lock contention cũng biến đổi theo thời gian.

Không trộn các lượt cold-start và steady-state vào một con số mà không nói rõ mục đích.

### 16.2. Thứ tự chạy có thể tạo bias

Chạy AoS 100 lần rồi SoA 100 lần có thể chịu ảnh hưởng khác nhau vì CPU đã nóng, tần số thay đổi hoặc caches có dữ liệu từ thử nghiệm trước. Nên:

- Randomize hoặc luân phiên thứ tự A/B giữa các vòng thử.
- Chạy nhiều vòng độc lập.
- Theo dõi nhiệt độ/tần số và tải nền nếu cần.
- Dùng median và phân bố thay vì chỉ chọn giá trị tốt nhất.

### 16.3. Dữ liệu phải có phân bố đại diện

Không dùng toàn `active=1` nếu ứng dụng thật có nhiều phần tử không hoạt động. Không dùng ID tăng dần cho benchmark vốn cần random lookup. Không chỉ dùng dataset vừa cache nếu production chứa nhiều GB.

Sử dụng seed cố định khi sinh dữ liệu ngẫu nhiên để tái lập; nhưng cũng nên thử nhiều seed để tránh phụ thuộc một mẫu may mắn. Phân biệt dữ liệu được **xáo trộn trước khi đo** với việc tính ngẫu nhiên trong timed region; nếu chỉ benchmark lookup, không nên tính cả chi phí sinh số ngẫu nhiên trừ khi production thực sự phải làm điều đó.

### 16.4. Đừng để benchmark bị loại bỏ

Compiler có thể loại bỏ vòng lặp nếu kết quả không được sử dụng. Trong ví dụ C++ đã in checksum và kiểm tra trạng thái trước đo; với một harness production nên có sink/black-box thích hợp cho compiler và framework đang dùng, đồng thời xác nhận output thực sự phụ thuộc dữ liệu được tính.

Một phép benchmark “không làm gì hữu ích” có thể đo rất nhanh nhưng hoàn toàn vô nghĩa.

## 17. Đo trên nhiều luồng: false sharing, NUMA và bão hòa bộ nhớ

Tăng số thread có thể làm các bố trí thay đổi thứ hạng:

- Với SoA, hai thread ghi hai phần tử gần nhau nhưng cùng cache line có thể tạo **false sharing** nếu cách chia công việc khiến các core liên tục đụng line.
- Với AoS, hai thread ghi trường khác nhau của cùng hoặc hai entity gần nhau cũng có thể tranh chấp cache line.
- Nếu chia dữ liệu theo chunk và mỗi thread sở hữu một vùng riêng, locality và coherence có thể thuận lợi hơn.
- Trên hệ thống NUMA, thread xử lý bộ nhớ ở node khác có thể chịu latency và bandwidth khác.
- Với workload streaming lớn, băng thông DRAM có thể bão hòa trước khi dùng hết CPU cores.

### 17.1. Các chế độ cần so

| Chế độ | Mục tiêu |
|---|---|
| Một thread, cache nóng | Xác định overhead và throughput kernel cơ bản |
| Một thread, dữ liệu vượt LLC | Thấy tác động của DRAM bandwidth/latency |
| Nhiều thread, chia vùng liên tục | Đánh giá locality và scaling |
| Nhiều thread, vùng truy cập chồng lấn | Đánh giá contention và coherence |
| Nhiều socket/NUMA node | Đánh giá local/remote access và memory placement |

Thay đổi số thread là một biến độc lập; đừng so một bản AoS một thread với bản SoA tám thread rồi kết luận layout tăng tốc tám lần. Có thể so **best achievable end-to-end** riêng, nhưng phải công bố rõ tài nguyên đã sử dụng.

## 18. Bảng kết quả và cách diễn giải

Nên ghi kết quả thực theo cấu trúc thay vì chỉ đưa một số speedup:

| Chỉ số | AoS | SoA | AoSoA B=8 | Ghi chú |
|---|---|---|---|---|
| Dữ liệu payload (MB) | Điền sau đo | Điền sau đo | Điền sau đo | Tính cả padding/capacity theo mục tiêu |
| Peak memory (MB) | Điền sau đo | Điền sau đo | Điền sau đo | Bao gồm conversion/index |
| W1 median (ms) | Điền sau đo | Điền sau đo | Điền sau đo | Cùng N và tỷ lệ active |
| W2 median (ms) | Điền sau đo | Điền sau đo | Điền sau đo | Khôi phục snapshot trước mỗi lượt |
| W3 p95 (ms) | Điền sau đo | Điền sau đo | Điền sau đo | Cùng tập ID và index scope |
| Build/conversion (ms) | Điền sau đo | Điền sau đo | Điền sau đo | Báo riêng và end-to-end |
| Full workflow throughput | Điền sau đo | Điền sau đo | Điền sau đo | Tỷ trọng workload đã khai báo |
| Correctness | PASS/FAIL | PASS/FAIL | PASS/FAIL | Bắt buộc trước khi xếp hạng |

**Không có số đo nào được điền sẵn**, vì bài học này không chạy benchmark trên máy cụ thể. Khi có dữ liệu thực, cần đính kèm cấu hình phần cứng, compiler, dataset, seed, repetitions và cách đo.

### 18.1. Tính speedup đúng hướng

Nếu metric là **thời gian**, hệ số tăng tốc của B so với A:

\[
\mathrm{Speedup}_{B/A} = \frac{T_A}{T_B}
\]

Ví dụ minh họa thuần toán học: A mất 12 ms, B mất 8 ms, thì B nhanh `12/8 = 1{,}5` lần; thời gian giảm khoảng `33{,}3\%`. Các số này không đại diện kết quả AoS/SoA.

Nếu metric là **throughput**, tỷ số phải đảo chiều so với thời gian:

\[
\mathrm{Throughput\ ratio}_{B/A}
= \frac{Q_B}{Q_A}
\]

Đừng gọi “nhanh hơn 50%” khi không nói đó là tăng throughput 50% hay giảm thời gian 50%; hai diễn giải dẫn đến hệ số khác nhau.

### 18.2. Đọc sự khác nhau giữa micro và end-to-end

Giả sử SoA thắng W1 nhưng thua W3 và mất nhiều thời gian chuyển đổi. Ta không nên kết luận “SoA thua hoàn toàn”. Có thể:

- Dùng SoA chỉ cho **bản snapshot phân tích**, giữ AoS cho giao diện truy vấn cá thể.
- Thêm index hoặc cache lookup có cơ chế đồng bộ rõ.
- Giữ hot fields theo cột, các trường khác theo hàng.
- Tăng số lượt tái sử dụng snapshot trước khi export.

Tương tự, nếu AoS thắng W2, không có nghĩa mọi hệ thống đều nên bỏ SoA. Quyết định phụ thuộc **tỷ trọng công việc** và các ràng buộc ngoài CPU như bộ nhớ, độ phức tạp và tính đúng đắn.

## 19. Ra quyết định nhiều mục tiêu thay vì xếp hạng một chiều

Giả sử có bốn tiêu chí:

1. **Độ trễ p95** của API phải dưới ngưỡng cam kết.
2. **Bộ nhớ cực đại** phải nằm trong giới hạn máy.
3. **Thông lượng batch** phải đáp ứng lịch xử lý.
4. **Chi phí phát triển/bảo trì** phải phù hợp năng lực nhóm.

Phương án nhanh nhất ở W1 có thể vượt giới hạn bộ nhớ hoặc làm p95 W3 xấu đi. Đây là bài toán **đa mục tiêu**.

### 19.1. Các ràng buộc cứng trước

Trước khi so điểm hiệu năng, loại những phương án:

- Không giữ đúng hợp đồng nghiệp vụ hoặc sai kết quả.
- Vượt giới hạn memory/số bản ghi/cấu trúc dữ liệu.
- Không đáp ứng yêu cầu đồng thời, tính nhất quán hoặc phân quyền.
- Vượt ngưỡng latency bắt buộc trong workload quan trọng.

Sau đó mới so những phương án **hợp lệ** về hiệu năng và chi phí.

### 19.2. Pareto frontier

Một phương án bị **chi phối (dominated)** nếu có phương án khác không tệ hơn ở mọi tiêu chí quan trọng và tốt hơn ở ít nhất một tiêu chí. Những phương án không bị chi phối tạo thành một tập ứng viên Pareto; quyết định cuối cùng vẫn cần ưu tiên sản phẩm.

Không cần biến mọi tiêu chí thành một “điểm tổng” võ đoán. Có thể ghi rõ: “SoA thắng thông lượng batch, AoS thắng bộ nhớ và latency lookup, bố trí lai đạt SLA cả hai với chi phí triển khai trung bình”.

**Chi phí kỹ thuật là chi phí thật:** nhiều chỉ mục, nhiều bản sao và nhiều luồng chuyển đổi có thể làm debugging và xử lý lỗi phức tạp. Đó là một tiêu chí cần nêu, không phải lý do để bỏ qua hiệu năng.

## 20. Quy trình áp dụng trong dự án

**Bước 1 — Chụp baseline.** Xác định latency, throughput, bộ nhớ và correctness của thiết kế hiện tại. Không đổi code trước khi biết nút thắt.

**Bước 2 — Thu thập workload.** Thống kê các loại truy vấn, tỷ lệ active, kích thước dữ liệu, read/write mix, thời gian giữ snapshot và tần suất conversion/export.

**Bước 3 — Chốt hợp đồng dữ liệu.** Trường nào bắt buộc, ID ổn định ra sao, null và thứ tự có ý nghĩa gì, cập nhật đồng thời cần bất biến nào.

**Bước 4 — Đề xuất các bố trí tối thiểu.** Chẳng hạn baseline AoS, SoA, hot-cold split; chỉ thêm AoSoA/ECS/index phức tạp nếu có giả thuyết cụ thể.

**Bước 5 — Viết phép biến đổi tương đương.** Mỗi phiên bản dùng cùng dữ liệu, cùng workload, cùng output; viết test so kết quả và trạng thái.

**Bước 6 — Đo riêng từng phần.** Build/conversion, W1/W2/W3, export và end-to-end. Ghi cả memory, cache/CPU counters khi có thể.

**Bước 7 — Mở rộng miền thử.** Thử N nhỏ/lớn, tỷ lệ active, truy cập ngẫu nhiên, hot keys, concurrency, dữ liệu thiếu và cập nhật/sắp xếp.

**Bước 8 — Đánh giá ràng buộc và tradeoff.** Loại phương án sai/không đạt SLA; so Pareto giữa latency, throughput, memory và maintenance.

**Bước 9 — Triển khai có kiểm soát.** Giữ test regression, benchmark có thể tái lập, đo production sau rollout và kế hoạch rollback nếu p95 hoặc memory xấu đi.

## 21. Lỗi thường gặp khi so bố trí

| Lỗi | Kết luận sai có thể xảy ra | Cách khắc phục |
|---|---|---|
| So dữ liệu AoS có nhiều trường với SoA chỉ chứa vài trường | “SoA tiết kiệm hơn” vì đã loại thông tin | Đảm bảo cùng schema hoặc công bố projection |
| Phiên bản A quét hết, B chỉ xử lý phần tử đã lọc | “B nhanh hơn” do ít công việc hơn | Giữ cùng tập kết quả và tính cả chi phí tạo selection |
| W2 không khôi phục snapshot giữa lượt chạy | Mỗi lần đo trên trạng thái mới | Reset từ baseline ngoài timed region hoặc thiết kế vòng đo khác |
| Chỉ đo kernel, bỏ conversion/export | Bỏ qua chi phí chiếm phần lớn request | Đo micro và end-to-end riêng |
| Dùng N nhỏ vừa cache rồi suy ra kết quả trên nhiều GB | Không thấy DRAM/cache miss | Thử nhiều kích thước working set |
| Benchmark ID tuần tự thay cho random lookup | Đánh giá quá cao locality | Dùng phân bố truy vấn đại diện |
| So compiler flags/threads khác nhau mà không công bố | Gán lợi ích sai cho layout | Cố định môi trường hoặc ghi rõ so cả hệ thống |
| Chỉ lấy lần nhanh nhất | Che nhiễu và kết quả p95 xấu | Lặp, thống kê median/percentile và độ phân tán |
| Không dùng checksum/kiểm tra output | Compiler loại bỏ công việc | Đảm bảo kết quả được quan sát và xác thực |
| Không tính metadata/index | Đánh giá sai footprint | Đo peak memory và chi phí cấu trúc phụ |
| Đổi thứ tự cộng float nhưng đòi bit-identical | Báo lỗi giả do sai số số học | Xác định tolerance có căn cứ |
| Tự động tin SoA luôn SIMD | Overclaim tốc độ | Kiểm tra vectorization report và mã máy |
| Chỉ đo read, bỏ thêm/xóa/compact | Chọn layout tốn chi phí cập nhật | Đo vòng đời dữ liệu |
| Chọn theo một metric dù không đạt SLA | Phương án “nhanh nhất” nhưng không dùng được | Áp ràng buộc cứng trước |
| Không xét NUMA/false sharing | Scaling khác khi thêm thread | Đo nhiều chế độ thread và ownership |
| Tối ưu theo số đo ở máy khác | Hiệu năng sản phẩm không cải thiện | Đo trên phần cứng/workload mục tiêu |

## 22. Bài tập thực hành

### Bài tập A — Chốt workload trước khi đo

Cho hệ thống quản lý 2 triệu học viên với các thao tác: tính điểm trung bình theo lớp, sửa điểm một học viên, tra cứu theo ID và xuất JSON. Hãy lập bảng tỷ trọng và phân bố truy cập cho từng thao tác. Nêu ba giả thuyết về AoS, SoA và bố trí lai.

**Tiêu chí đạt:** mục tiêu được định nghĩa theo hoạt động thực, không suy ra kết quả từ tên cấu trúc dữ liệu; mỗi giả thuyết có chỉ số cần đo.

### Bài tập B — Hai kernel C++ tương đương

Từ ví dụ W1/W2, thay tỷ lệ active bằng 1%, 50% và 99%. Chạy với N nhỏ hơn cache và N lớn hơn LLC. Kiểm tra checksum và trạng thái sau một bước trước khi ghi bảng thời gian.

**Tiêu chí đạt:** kết quả hai bố trí tương đương trong tolerance đã công bố; không báo cáo số đo không có thông tin N, active ratio hoặc môi trường.

### Bài tập C — Tính ngưỡng hòa vốn

Một phương án mới cần 30 ms chuyển đổi, giảm mỗi lần kernel từ 1,2 ms xuống 0,8 ms, export không đổi. Tính số lần kernel cần được dùng lại để bù chuyển đổi, rồi giải thích vì sao tần suất cập nhật dữ liệu gốc có thể làm thay đổi ngưỡng này.

**Gợi ý kiểm tra:** mỗi lượt tiết kiệm 0,4 ms; 30/0,4 = 75. Nếu chỉ xét thời gian, cần hơn 75 lượt để tổng thời gian mới thấp hơn; đúng 75 lượt là hòa vốn.

### Bài tập D — Tra cứu theo ID

Sinh danh sách 100.000 ID có cả phân bố dày và thưa, tạo cùng ánh xạ `ID -> position` cho AoS/SoA. Đo riêng xây index, lookup và gather dữ liệu; thử 0%, 10% và 50% ID không tồn tại.

**Tiêu chí đạt:** không so một bản truy cập trực tiếp theo position với một bản phải hash ID; nêu rõ bộ nhớ index và tỷ lệ hit/miss.

### Bài tập E — AoSoA và SIMD

Tạo bố trí AoSoA với B = 4, 8, 16, 32. Kiểm thử với số hàng không chia hết B. So W1/W2 với AoS và SoA, kiểm tra vectorization report và đo có/không tối ưu SIMD nếu công cụ cho phép.

**Tiêu chí đạt:** không truy cập phần tử padding như entity hợp lệ, không thay đổi công thức; kết luận dựa trên số đo.

### Bài tập F — Đưa ra quyết định đa mục tiêu

Giả sử bạn có ba phương án đã **được đo** với latency p95, thông lượng và peak memory. Đặt SLA: p95 dưới 40 ms, memory dưới 2 GiB. Hãy loại phương án vi phạm, xác định các phương án không bị chi phối và viết một đoạn quyết định có lý do về hiệu năng lẫn bảo trì.

**Tiêu chí đạt:** không chọn phương án chỉ vì throughput cao nhất nếu nó vi phạm SLA; công bố cách ưu tiên tiêu chí.

## 23. Checklist tự đánh giá

- [ ] Workload được mô tả bằng thao tác, tần suất, phân bố, kích thước và đầu ra.
- [ ] AoS, SoA, AoSoA hoặc hybrid đang biểu diễn cùng dữ liệu logic.
- [ ] Tất cả ứng viên dùng cùng điều kiện lọc, cập nhật và chính sách lỗi.
- [ ] Có kiểm tra correctness trước khi đo hiệu năng.
- [ ] Với phép ghi, mỗi lượt chạy bắt đầu từ cùng snapshot.
- [ ] Kernel, build/conversion, index và export được đo tách biệt khi cần.
- [ ] Có phép đo end-to-end phản ánh vòng đời và tỷ trọng công việc thực.
- [ ] Đã thử nhiều working set so với cache/DRAM và nhiều mức selectivity.
- [ ] Đã phân biệt direct lookup, indexed lookup và gather payload.
- [ ] Báo cáo compiler flags, runtime, CPU, số thread và cấu hình benchmark.
- [ ] Có warm-up, lặp đo, median/percentile, checksum và phương pháp tránh dead-code elimination.
- [ ] Bộ nhớ đo gồm payload, padding, metadata, index, capacity và allocation tạm.
- [ ] AoSoA/ECS/SIMD được đánh giá theo đường xử lý thật, không theo kỳ vọng lý thuyết.
- [ ] Khi có nhiều thread, đã cân nhắc bandwidth saturation, false sharing và NUMA.
- [ ] Quyết định cuối cùng thỏa correctness, SLA và ngân sách trước khi xếp hạng hiệu năng.
- [ ] Kết quả và hướng dẫn tái lập đủ để người khác kiểm chứng.

## Kết luận

Để so sánh các bố trí bộ nhớ, hãy bắt đầu từ **cùng khối lượng công việc và cùng hợp đồng kết quả**, không bắt đầu từ khẩu hiệu “SoA nhanh hơn AoS” hay “ECS luôn tối ưu”. AoS, SoA, AoSoA, bố trí lai và chỉ mục tạo ra những đánh đổi khác nhau về cache, độ trễ truy cập, băng thông, SIMD, footprint và chi phí cập nhật.

Một phép đo có giá trị cần **đúng dữ liệu, đúng tác vụ, đúng môi trường và đúng đơn vị đo**. Microbenchmark giúp tìm nguyên nhân ở kernel; benchmark end-to-end quyết định phương án có đáng dùng sau khi tính cả chuyển đổi, index, serialize và vòng đời trạng thái. Hãy kiểm tra tính đúng đắn trước, đo nhiều miền workload và chọn thiết kế thỏa ràng buộc sản phẩm với tổng chi phí hợp lý.
