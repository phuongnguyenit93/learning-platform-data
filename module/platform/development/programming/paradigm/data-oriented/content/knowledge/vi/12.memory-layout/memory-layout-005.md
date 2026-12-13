# Array of Structures of Arrays: kết hợp nhóm nhỏ với bố trí theo cột

**Array of Structures of Arrays (AoSoA)** là một cách **bố trí bộ nhớ** nằm giữa hai kiểu quen thuộc: *Array of Structures* (AoS, mảng bản ghi) và *Structure of Arrays* (SoA, các mảng theo trường). AoSoA chia tập dữ liệu thành những **khối nhỏ** (*block*, *tile* hoặc *chunk*); trong mỗi khối, giá trị của từng trường nằm thành một mảng liên tiếp. Các khối lại được lưu thành một dãy.

Kỹ thuật này xuất hiện trong xử lý hạt, mô phỏng, đồ họa, hệ thống ECS (*Entity Component System*) và các phép xử lý lặp trên lượng dữ liệu lớn. Trong **Data Oriented Programming (DOP)**, AoSoA thể hiện ý tưởng: hợp đồng mô tả *dữ liệu có ý nghĩa gì* còn biểu diễn vật lý được chọn theo *cách dữ liệu thực sự được xử lý*. Nó có thể tạo điều kiện khai thác tính cục bộ bộ nhớ, xử lý theo lô và SIMD, nhưng không tự đảm bảo nhanh hơn AoS hay SoA.

> **Điểm cốt lõi:** AoSoA = **mảng các khối**, mỗi khối là **một cấu trúc chứa các mảng theo trường**. Kích thước khối là tham số thiết kế phải đo đạc; các phần tử cùng *lane* trong một khối phải thuộc cùng một bản ghi logic.

## 1. Ôn lại AoS và SoA bằng cùng một mô hình

Giả sử chương trình mô phỏng nhiều hạt chuyển động hai chiều. Mỗi hạt có tọa độ `(x, y)`, vận tốc `(vx, vy)` và cờ `active` cho biết có cần cập nhật hạt đó hay không.

### AoS: các trường của một hạt ở cùng bản ghi

```cpp
struct Particle {
    float x, y;
    float vx, vy;
    bool active;
};

std::vector<Particle> particles;
```

Khái niệm trong bộ nhớ:

```text
AoS (mỗi dấu ngoặc là một bản ghi)

[x0 y0 vx0 vy0 active0] [x1 y1 vx1 vy1 active1] [x2 y2 vx2 vy2 active2] ...
```

**Ưu điểm:** dễ đọc, dễ quản lý một hạt, thuận tiện khi tác vụ cần hầu hết trường của một bản ghi. **Giới hạn:** nếu chỉ tính tổng `x` trên nhiều hạt, CPU có thể phải đi qua các vùng chứa `y`, `vx`, `vy`, `active` hoặc bước nhảy lớn giữa các giá trị `x` hữu ích. Trong C/C++, `std::vector<Particle>` lưu các phần tử `Particle` liên tiếp nhưng **kích thước `struct` có thể chứa padding** do căn chỉnh.

### SoA: mọi giá trị cùng trường nằm trong một dãy

```cpp
struct ParticlesSoA {
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint8_t> active;
};
```

```text
SoA (mỗi dòng là một trường)

x:       [x0       x1       x2       x3       ...]
y:       [y0       y1       y2       y3       ...]
vx:      [vx0      vx1      vx2      vx3      ...]
vy:      [vy0      vy1      vy2      vy3      ...]
active:  [active0  active1  active2  active3  ...]
```

**Ưu điểm:** dễ duyệt một hoặc vài cột liên tục, thuận tiện cho phép tính vector trên số liệu đồng dạng. **Giới hạn:** cần giữ mọi cột thẳng hàng theo chỉ số, đồng bộ khi thêm/xóa hạt và có thể phải đọc nhiều vùng tách biệt khi xử lý từng hạt đầy đủ. SoA không có nghĩa là luôn nhanh hơn: quyết định phụ thuộc số trường được truy cập và cách xử lý.

## 2. AoSoA nằm giữa hai cách bố trí như thế nào?

Chọn kích thước khối **B = 4** để minh họa. Mỗi khối chứa tối đa bốn hạt, nhưng bên trong khối các giá trị được nhóm **theo trường**:

```text
AoSoA, B = 4

Khối 0 (hạt 0, 1, 2, 3)
┌───────────────────────────────────────────────────────┐
│ x:       [x0       x1       x2       x3      ]        │
│ y:       [y0       y1       y2       y3      ]        │
│ vx:      [vx0      vx1      vx2      vx3     ]        │
│ vy:      [vy0      vy1      vy2      vy3     ]        │
│ active:  [a0       a1       a2       a3      ]        │
└───────────────────────────────────────────────────────┘

Khối 1 (hạt 4, 5, 6, 7)
┌───────────────────────────────────────────────────────┐
│ x:       [x4       x5       x6       x7      ]        │
│ y:       [y4       y5       y6       y7      ]        │
│ vx:      [vx4      vx5      vx6      vx7     ]        │
│ vy:      [vy4      vy5      vy6      vy7     ]        │
│ active:  [a4       a5       a6       a7      ]        │
└───────────────────────────────────────────────────────┘

Khối 2 (hạt 8, 9; hai lane cuối chưa dùng)
┌───────────────────────────────────────────────────────┐
│ x:       [x8       x9       --       --      ]        │
│ y:       [y8       y9       --       --      ]        │
│ vx:      [vx8      vx9      --       --      ]        │
│ vy:      [vy8      vy9      --       --      ]        │
│ active:  [a8       a9       --       --      ]        │
└───────────────────────────────────────────────────────┘
```

Mỗi cột thực chất là **một mảng nhỏ nằm trong khối**; không phải năm mảng lớn toàn cục như SoA. Các khối có thể nằm liên tiếp trong `std::vector<Block>` hoặc được quản lý qua một bộ cấp phát chuyên dụng.

Với chỉ số phần tử logic `i` và kích thước khối `B`, tọa độ bên trong AoSoA là:

\[
\text{block}(i)=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
\text{lane}(i)=i\bmod B.
\]

Ví dụ với `B = 4`: hạt 0 là `(block 0, lane 0)`; hạt 3 là `(0, 3)`; hạt 4 là `(1, 0)`; hạt 9 là `(2, 1)`. Tìm một trường, chẳng hạn `x` của hạt `i`, có dạng khái niệm `blocks[i / B].x[i % B]`.

**Hai bất biến phải giữ:** các trường tại cùng `(block, lane)` thuộc cùng hạt; chỉ những lane được đánh dấu là **đã sử dụng** mới được phép xử lý. Không được tùy ý sắp xếp riêng mảng `x` mà không sắp xếp các mảng còn lại tương ứng.

## 3. Vì sao gọi là “Array of Structures of Arrays”?

Cách đọc tên từ ngoài vào trong:

1. **Array:** có một dãy các **khối**.
2. **Structures:** mỗi phần tử trong dãy là một cấu trúc `Block`.
3. **of Arrays:** bên trong `Block` là các mảng `x[B]`, `y[B]`, `vx[B]`, `vy[B]`, `active[B]`.

Kết quả là mỗi phép tính có thể tập trung vào các lane đồng dạng trong một khối, rồi lặp sang khối tiếp theo. Khi cần truy cập đầy đủ một hạt, các trường nằm trong cùng khối, dù không kề nhau như một bản ghi AoS.

Suy xét hai giới hạn để dễ hình dung: nếu `B = 1`, mỗi khối chỉ chứa một phần tử của từng trường, nên hành vi gần với AoS nhưng có thêm metadata khối. Nếu `B` rất lớn và gần với toàn bộ số phần tử, một khối chứa các mảng dài, nên gần với SoA. Đó là **phép so sánh về cách bố trí**, không có nghĩa hai biểu diễn hoàn toàn giống nhau về overhead, API hay bảo đảm hiệu năng.

## 4. Cài đặt AoSoA đơn giản bằng C++17

Đoạn mã sau minh họa một bộ chứa hạt với kích thước khối đặt qua tham số mẫu. Nó sử dụng `std::array` cho từng trường, `std::vector` cho dãy khối và `used` để tránh đọc những lane chưa có dữ liệu. Có thể biên dịch với trình biên dịch hỗ trợ C++17.

```cpp
#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

struct Particle {
    float x, y, vx, vy;
    bool active;
};

template <std::size_t B>
class ParticleAoSoA {
    static_assert(B > 0, "Block width must be positive");

    struct Block {
        std::array<float, B> x{};
        std::array<float, B> y{};
        std::array<float, B> vx{};
        std::array<float, B> vy{};
        std::array<std::uint8_t, B> active{};
        std::size_t used = 0;
    };

    std::vector<Block> blocks_;
    std::size_t count_ = 0;

public:
    void push_back(const Particle& p) {
        if (blocks_.empty() || blocks_.back().used == B) {
            blocks_.emplace_back();
        }

        Block& block = blocks_.back();
        const std::size_t lane = block.used++;

        block.x[lane] = p.x;
        block.y[lane] = p.y;
        block.vx[lane] = p.vx;
        block.vy[lane] = p.vy;
        block.active[lane] = p.active ? 1 : 0;
        ++count_;
    }

    // Cập nhật tại chỗ trong bộ đệm mà container sở hữu.
    void integrate(float dt) {
        for (Block& block : blocks_) {
            for (std::size_t lane = 0; lane < block.used; ++lane) {
                if (block.active[lane] == 0) continue;
                block.x[lane] += block.vx[lane] * dt;
                block.y[lane] += block.vy[lane] * dt;
            }
        }
    }

    Particle at(std::size_t i) const {
        if (i >= count_) throw std::out_of_range("Particle index");
        const Block& block = blocks_[i / B];
        const std::size_t lane = i % B;
        return Particle{
            block.x[lane], block.y[lane],
            block.vx[lane], block.vy[lane],
            block.active[lane] != 0
        };
    }

    std::size_t size() const noexcept { return count_; }
    static constexpr std::size_t blockBytes() { return sizeof(Block); }
};

int main() {
    ParticleAoSoA<8> particles;
    particles.push_back(Particle{0.0f, 0.0f, 2.0f, 4.0f, true});
    particles.push_back(Particle{5.0f, 6.0f, 1.0f, 1.0f, false});

    particles.integrate(0.5f);

    const Particle a = particles.at(0);
    const Particle b = particles.at(1);
    std::cout << a.x << ", " << a.y << "\n"; // 1, 2
    std::cout << b.x << ", " << b.y << "\n"; // 5, 6: inactive
}
```

Trong ví dụ, **phương thức `integrate` có biến đổi dữ liệu tại chỗ**, nên nó **không phải hàm thuần**. Điều đó không mâu thuẫn với DOP: với đường xử lý hiệu năng cao, biến đổi trong **bộ đệm có quyền sở hữu rõ ràng** có thể tránh chi phí sao chép; khi cần tính thuần, có thể xây một snapshot mới và giữ nguyên bản đầu vào. Sự khác biệt quan trọng là không gây tác dụng phụ **ẩn** lên dữ liệu do nhiều thành phần không kiểm soát cùng nắm giữ.

`dt` được truyền tường minh thay vì tự đọc đồng hồ. Hợp đồng ứng dụng cần kiểm tra `dt` hữu hạn, không âm (nếu chỉ cập nhật tiến) và bảo đảm tọa độ không vượt miền giá trị cho phép; lớp chứa trên được cố ý giữ nhỏ để làm rõ cách bố trí. Dữ liệu nguồn chưa tin cậy vẫn phải qua xác thực trước khi nạp.

### Vì sao phải theo dõi `used`?

Giả sử có 10 hạt và `B = 8`. Khối đầu chứa 8 hạt, khối cuối chỉ có 2 hạt. Cả hai khối đều **cấp chỗ cho 8 lane**, nhưng vòng lặp ở khối cuối chỉ được xử lý `lane = 0` và `lane = 1`. Nếu lặp vô điều kiện đủ tám lần, chương trình có thể tính cả các lane chưa có phần tử logic, làm sai thống kê hoặc phát sinh dữ liệu không có nghĩa.

Trong những kernel vector hóa, có thể dùng **mặt nạ hợp lệ** (*valid-lane mask*) cho các lane cuối thay vì vòng lặp theo `used`, nhưng vẫn phải xử lý đúng trường hợp khối chưa đầy và mặt nạ `active` của hạt. `active = false` và “lane chưa được sử dụng” là **hai ý nghĩa khác nhau**.

## 5. Chạy một phép xử lý theo khối

Trong mô phỏng hạt, mỗi bước thời gian cần cập nhật `x` và `y` từ `vx`, `vy`. Với AoSoA, bộ xử lý có thể lấy một khối rồi duyệt những dãy có cùng số lane:

```text
Cho mỗi block:
    n = số lane đã sử dụng
    Với lane từ 0 đến n - 1:
        Nếu active[lane] = 1:
            x[lane] = x[lane] + vx[lane] * dt
            y[lane] = y[lane] + vy[lane] * dt
```

Lợi ích tiềm năng đến từ việc xử lý nhiều phần tử đồng dạng liên tiếp, giảm chuyển đổi qua lại giữa các trường không cần thiết. Một block có thể vừa đủ nhỏ để nhiều cột được truy cập cùng lúc nằm trong phần bộ nhớ đệm phù hợp, nhưng cũng đủ lớn để CPU có cơ hội vector hóa phép tính. Điều kiện này phụ thuộc rất nhiều vào phần cứng và chuỗi phép tính cụ thể.

**SIMD (*Single Instruction, Multiple Data*)** cho phép một lệnh thao tác lên nhiều phần tử cùng kiểu dữ liệu. Ví dụ, tám số `float` 32 bit có tổng phần tử 32 byte, trùng bề rộng của một thanh ghi vector 256 bit; nhưng điều đó **không có nghĩa `B = 8` chắc chắn nhanh nhất hoặc trình biên dịch tự động sinh lệnh SIMD**. Còn các yếu tố như tập lệnh CPU, căn chỉnh, phân nhánh theo `active`, thứ tự phép toán, khả năng compiler vectorize, chi phí load/store và kích thước dữ liệu.

Với cờ `active` phân bố ngẫu nhiên, phép `if` trong từng lane có thể làm giảm khả năng vector hóa. Một phương án là xử lý bằng **mask SIMD** hoặc phân nhóm riêng các hạt đang hoạt động; phương án sau phát sinh chi phí xây và cập nhật nhóm. Phải đo trên phân bố dữ liệu thực tế trước khi chọn.

## 6. Phân tích độ phức tạp và chi phí bộ nhớ

Giả sử có `n` phần tử logic, mỗi khối chứa tối đa `B` phần tử. Số khối cần cấp phát là:

\[
N_{\text{blocks}}=\left\lceil\frac{n}{B}\right\rceil.
\]

Nếu một bản ghi logic có `F` trường, trường thứ `j` có kích thước vật lý `s_j` byte thì **payload thô của các mảng dữ liệu trong khối**, chưa tính header, metadata và căn chỉnh, xấp xỉ:

\[
M_{\text{columns}} =
N_{\text{blocks}}\times B\times\sum_{j=1}^{F}s_j.
\]

Số lane chưa dùng do khối cuối chưa đầy là `N_blocks × B − n`; payload dành cho các lane trống là:

\[
M_{\text{unused lanes}} =
(N_{\text{blocks}}B-n)\sum_{j=1}^{F}s_j.
\]

Ví dụ với **10 hạt, B = 4**, mỗi hạt cần bốn trường `float` 4 byte và một mã `active` 1 byte: payload logic = `10 × (4×4 + 1) = 170` byte. AoSoA cấp chỗ cho 3 khối × 4 lane = 12 lane, tương ứng `12 × 17 = 204` byte payload mảng; **34 byte** trong đó thuộc hai lane chưa dùng. Số này *chưa* gồm `used` của từng khối, các khoảng đệm căn chỉnh, overhead `std::vector` hay dung lượng dự trữ.

Ở C++ thực tế, `sizeof(Block)` có thể lớn hơn tổng kích thước các mảng do metadata và padding. Đặc biệt nếu dùng `alignas(32)` hoặc `alignas(64)` cho khối, kích thước đối tượng có thể tăng để bảo đảm căn chỉnh. Có thể quan sát bằng `ParticleAoSoA<8>::blockBytes()` ở môi trường biên dịch, nhưng **không lấy một giá trị `sizeof` trên một nền tảng làm kết luận cho mọi CPU/ABI**.

| Tác vụ | AoS | SoA | AoSoA |
|---|---|---|---|
| Duyệt tất cả n hạt | O(n) | O(n) | O(n) |
| Truy cập hạt theo chỉ số hợp lệ | O(1) | O(1) | O(1), tính `block` và `lane` |
| Thêm một hạt cuối dãy có đủ dung lượng | Thường O(1) trung bình | Thường O(1) trung bình cho các cột | Thường O(1) trung bình; có thể tạo khối mới |
| Xóa hạt giữa dãy mà **giữ thứ tự** | Có thể O(n) do dịch phần tử | Có thể O(n) trong mọi cột | Có thể O(n), tùy chiến lược và di chuyển khối/lane |
| Bộ nhớ lưu n hạt | O(n) | O(n) | O(n), có thêm lane đệm và metadata mỗi khối |

Mọi phương án vẫn có thời gian O(n) khi phải cập nhật toàn bộ n hạt. AoSoA chủ yếu tác động đến **hằng số chi phí, số byte đọc/ghi và cách thực thi ở tầng CPU**, không tự làm độ phức tạp tiệm cận biến từ O(n) thành O(1).

## 7. Chọn kích thước khối B: không có một số tối ưu cho mọi trường hợp

Kích thước khối là yếu tố then chốt. Một khối nhỏ hơn có thể:

- Giảm dung lượng dữ liệu phải mang theo khi chỉ xử lý một nhóm nhỏ và cải thiện độ linh hoạt khi phân công công việc.
- Làm tăng **số khối**, metadata và thao tác điều khiển vòng lặp.
- Hạn chế lượng phần tử liên tiếp trong mỗi mảng, có thể khiến vectorization khó tận dụng hơn.

Khối lớn hơn có thể:

- Tạo các dãy cột dài hơn thuận lợi cho một số vòng lặp SIMD và truy cập liên tiếp.
- Giảm metadata trên mỗi phần tử khi có nhiều dữ liệu.
- Làm tăng lượng dữ liệu một khối mang theo, khả năng không vừa cache và lượng chỗ trống của khối cuối hoặc các khối chưa đầy.

**Không mặc định `B` bằng số lane SIMD.** Độ rộng thanh ghi SIMD chỉ là một dữ kiện. Chẳng hạn nếu một phép tính cần đồng thời bốn cột số, `B = 32` tương ứng `4 × 32 × 4 = 512` byte payload số cho một khối, chưa tính cờ hoạt động và metadata. Cách các cột được đọc, bộ nhớ đệm, vòng lặp và CPU cụ thể đều quyết định lựa chọn. Các giá trị thử nghiệm như `B = 4, 8, 16, 32, 64` chỉ là **ứng viên để benchmark**, không phải bảng cấu hình đúng cho mọi máy.

### Căn chỉnh và phép toán địa chỉ

Với `B` là lũy thừa của hai, phép chia và lấy dư theo B thường có thể được tối ưu thành phép dịch và mặt nạ bit khi trình biên dịch biết B tại thời điểm biên dịch. Tuy vậy, không nên tối ưu thủ công những phép tính nhỏ trước khi chứng minh đó là điểm nghẽn. Việc căn chỉnh các mảng nhỏ vào biên thuận lợi cho vector load/store cũng phải được kiểm chứng với `alignof`/`sizeof` và mã máy thực tế; dùng `alignas` thiếu cân nhắc có thể làm tăng padding.

## 8. So sánh AoS, SoA và AoSoA theo kiểu truy cập

| Nhu cầu xử lý | AoS | SoA | AoSoA |
|---|---|---|---|
| Thao tác chủ yếu trên **một bản ghi đầy đủ** | Thường tự nhiên, ít ánh xạ | Phải đọc nhiều cột | Đọc nhiều cột trong cùng khối |
| Quét **một trường** cho tất cả phần tử | Bước nhảy theo kích thước bản ghi | Rất phù hợp với dãy liên tục | Dãy ngắn liên tục trong từng khối |
| Cập nhật **nhiều trường** cho mỗi hạt | Tốt nếu dữ liệu liên quan gần nhau | Các cột tách biệt | Các cột cần thiết được nhóm theo tile |
| SIMD trên dữ liệu số đồng dạng | Có thể cần chuyển/gather tùy cấu trúc | Thường có lợi thế bố trí | Có thể vectorize theo từng block |
| Thêm/xóa phần tử thường xuyên | Cấu trúc đơn giản hơn | Phải duy trì mọi cột | Phải quản lý block, lane và dữ liệu đồng bộ |
| Trường thưa hoặc thành phần tùy chọn | Có thể chứa nhiều ô trống | Có thể dùng mảng thưa/sparse set | Cần chiến lược tile và quản lý độ đầy |
| Tính dễ hiểu và bảo trì | Cao cho miền dữ liệu nhỏ | Cần giữ bất biến chỉ số | Nhiều lớp chỉ số, metadata và quy tắc cập nhật |

Đây là **đánh giá định tính**, không phải cam kết hiệu năng. Ví dụ, nếu công việc chính chỉ đọc trường `x` cho toàn bộ dữ liệu, SoA với một mảng `x` liên tục có thể đơn giản và nhanh hơn AoSoA vì không phải đi qua nhiều block. Ngược lại, nếu kernel cần một nhóm vài trường theo từng tile, AoSoA có thể tạo cân bằng tốt. Nếu tác vụ chủ yếu tìm hạt bằng định danh, cả ba dạng đều có thể cần **chỉ mục riêng** để tránh quét O(n).

## 9. Xóa, sắp xếp và bảo toàn quan hệ giữa các cột

Cài đặt minh họa ở trên chỉ **thêm vào cuối** và **đọc/cập nhật** để giữ ánh xạ `i → (i/B, i%B)` đơn giản. Trong hệ thống thật, xóa hạt có ba hướng thường gặp:

1. **Dịch phần tử để giữ thứ tự:** mọi cột trong mọi block bị ảnh hưởng phải được dịch cùng nhau; tốn O(n) trong trường hợp xấu và có thể làm dịch chuyển nhiều bộ nhớ.
2. **Swap-and-pop:** chép **toàn bộ các trường của phần tử cuối** vào vị trí bị xóa rồi giảm số phần tử; có thể tiết kiệm thời gian nếu không cần thứ tự ổn định. Khi đó chỉ số logic của hạt được chuyển thay đổi, nên chỉ mục entity ID → vị trí cũng phải cập nhật.
3. **Tombstone/free-list:** đánh dấu lane chưa sử dụng và tái dùng về sau; tránh dịch dữ liệu, nhưng làm xuất hiện **lỗ trống trong các khối**, cần bitmap/valid mask và cơ chế tái nén.

Nếu dùng tombstone, giả định “mọi khối trừ khối cuối đều đầy” không còn đúng và cách truy cập bằng `i/B` đơn thuần **không còn đại diện cho phần tử logic thứ i**. Cần phân biệt ID ổn định, slot vật lý và thứ tự logic. Để đơn giản hóa bài, ví dụ C++ ở trên không hỗ trợ xóa; thêm tính năng xóa mà không sửa hợp đồng truy cập sẽ dễ sinh lỗi khó phát hiện.

**Sắp xếp** cũng tương tự: không được sắp xếp riêng mảng `x` mà quên `y`, `vx`, `vy`, `active`. Muốn sắp xếp theo vị trí, cần hoán đổi mọi trường của mỗi hạt hoặc xây lại dãy khối theo thứ tự mới. Một cách khác là giữ dãy chỉ số đã sắp xếp, đánh đổi thêm bộ nhớ và một bước truy cập gián tiếp.

## 10. Liên hệ AoSoA với ECS và xử lý theo lô

Trong **ECS**, dữ liệu của entity được lưu trong các **component** còn các **system** xử lý những tập component phù hợp. Một số kiến trúc ECS dùng **archetype/chunk** để nhóm entity có cùng tập component; bên trong chunk có thể tổ chức dữ liệu theo kiểu cột hoặc cách bố trí gần AoSoA.

Tuy nhiên, **ECS không đồng nghĩa AoSoA**: ECS là cách tổ chức thành phần và hành vi ở cấp kiến trúc; AoSoA là một **lựa chọn bố trí vật lý** cho dữ liệu. Có ECS lưu trữ gần SoA hoặc sparse set; có AoSoA dùng cho mô phỏng không hề dùng ECS. Việc đồng nhất hai khái niệm dẫn đến quyết định kiến trúc không cần thiết.

Một system cập nhật chuyển động có thể nhận các block chứa `position` và `velocity`; system va chạm lại cần những trường khác. Chia công việc theo block giúp phân phối cho nhiều luồng và xử lý theo lô; nhưng phải xác định quyền sở hữu dữ liệu để tránh hai luồng cùng ghi lên một phần tử.

**Vấn đề song song:** giao việc theo block khác nhau thường thuận tiện hơn chia theo từng hạt, nhưng không tự động tránh *false sharing*. Hai luồng có thể ghi các vùng khác nhau vẫn nằm cùng một cache line, gây trao đổi cache line giữa các lõi. Căn chỉnh hoặc bố trí block có thể giảm một số trường hợp nhưng tăng padding; đo đạc vẫn là điều kiện cuối cùng.

Nếu mỗi khối được xử lý trên GPU, kích thước block còn cần cân nhắc cách bố trí bộ nhớ và kích thước nhóm luồng của GPU; các quy tắc tối ưu cho CPU không thể tự động áp sang GPU. Trong cả hai môi trường, giữ **hợp đồng dữ liệu logic** độc lập với cách bố trí giúp thay backend xử lý mà không sửa ý nghĩa hạt hoặc kết quả API.

## 11. Cách đo hiệu năng AoSoA một cách công bằng

Để biết AoSoA có đáng dùng, cần benchmark đúng tác vụ và tính đủ chi phí. Một quy trình thực dụng:

1. **Chốt bài toán:** ví dụ cập nhật vị trí cho n hạt trong 1.000 bước thời gian, với tỷ lệ `active` xác định; hoặc tính tổng `x` và `y` trên một triệu phần tử.
2. **Giữ hợp đồng thống nhất:** AoS, SoA và AoSoA dùng cùng số hạt, cùng giá trị ban đầu, cùng kiểu số, cùng quy tắc cập nhật và cho kết quả tương đương trong sai số số thực đã quy định.
3. **Dùng cùng môi trường:** ghi nhận CPU, phiên bản compiler, cờ tối ưu, hệ điều hành, cấu hình số luồng và trạng thái tải nền. Trên C++, có thể thử cấu hình Release với mức tối ưu phù hợp.
4. **Phân biệt chi phí xây dựng và xử lý:** đo riêng chuyển AoS→AoSoA, thêm/xóa, giải mã cho API, rồi đo vòng lặp nóng; nếu thực tế phải chuyển đổi ở mỗi request, phải tính chi phí ấy vào độ trễ đầu cuối.
5. **Thử nhiều B:** ví dụ `4, 8, 16, 32, 64`, đo cùng dữ liệu và không chỉ chọn dựa trên số lane SIMD của CPU.
6. **Kiểm tra compiler và phần cứng:** nếu nghi ngờ vector hóa, xem báo cáo vectorization, mã máy hoặc bộ đếm hiệu năng khi môi trường cho phép. Không suy ra chỉ từ việc cấu trúc “trông liên tục”.
7. **Theo dõi bộ nhớ:** kích thước `sizeof(Block)`, số block thực tế, `std::vector::capacity()`, bộ nhớ đỉnh, số lần cấp phát, cache miss và thời gian GC nếu môi trường có GC.
8. **Lặp lại nhiều lần:** tách chạy khởi động khỏi chạy đã ổn định, báo số liệu trung vị và độ phân tán, kiểm soát ảnh hưởng của trình tối ưu và tải nền.

Trong C++ benchmark, trình biên dịch có thể bỏ hẳn phép tính nếu kết quả không được quan sát; cần dùng công cụ benchmark hoặc bước tiêu thụ kết quả phù hợp để tránh đo một vòng lặp đã bị loại bỏ. Đồng thời, không được để bước kiểm tra tính đúng xen vào vòng lặp nóng của chỉ một phương án, vì như vậy việc so sánh không còn công bằng.

| Phương án | Thời gian xây/chuyển | Thời gian cập nhật n hạt | Bộ nhớ đỉnh | Tính đúng | Nhận xét |
|---|---|---|---|---|---|
| AoS | Đo | Đo | Đo | Kiểm tra | Dễ thao tác từng bản ghi |
| SoA | Đo | Đo | Đo | Kiểm tra | Các cột liên tục toàn cục |
| AoSoA, B = 8 | Đo | Đo | Đo | Kiểm tra | Khối nhỏ, nhiều block hơn |
| AoSoA, B = 32 | Đo | Đo | Đo | Kiểm tra | Cột dài hơn trong mỗi block |
| AoSoA, B = 64 | Đo | Đo | Đo | Kiểm tra | Cần xét kích thước working set |

Bảng cố ý **không điền số giả định**. Nếu chỉ xử lý một vài trăm hạt hoặc có nhiều thao tác tùy biến theo từng phần tử, AoS đơn giản có thể đã đủ tốt. Nếu cần quét một cột trên rất nhiều hạt, SoA có thể phù hợp hơn. AoSoA đáng cân nhắc khi **khối dữ liệu vừa cho các kernel** là đơn vị truy cập chủ đạo và phép đo chứng minh lợi ích.

## 12. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Truy cập tất cả B lane của khối cuối | Xử lý lane không có phần tử logic | Theo dõi `used` hoặc valid mask và chỉ xử lý lane hợp lệ. |
| Sắp xếp/xóa một cột riêng | `x`, `y`, `vx`, `vy` của các hạt bị ghép sai | Hoán đổi/di chuyển **toàn bộ** trường theo một đơn vị hạt. |
| Gán `B` bằng SIMD width và mặc định nhanh | Có thể tăng padding hoặc không vector hóa được | Thử nhiều B, xem mã máy và benchmark. |
| Dùng `alignas` tràn lan | Tăng `sizeof(Block)` và bộ nhớ đệm bị lãng phí | Đo bố trí thực tế và chỉ căn chỉnh khi có lợi. |
| Lẫn slot vật lý với entity ID | Xóa/swap làm chỉ mục trỏ nhầm entity | Dùng ánh xạ ID → slot và cập nhật nhất quán. |
| Dùng `std::vector` rồi giữ tham chiếu dài hạn vào block | Reallocation có thể làm tham chiếu/con trỏ tới block không còn hợp lệ | Hạn chế giữ tham chiếu sau khi thêm; reserve trước nếu phù hợp hoặc dùng thiết kế ổn định địa chỉ. |
| Cho nhiều luồng ghi cùng block | Data race và kết quả không xác định | Phân quyền sở hữu, đồng bộ hoặc dùng vùng dữ liệu riêng. |
| Chỉ đo vòng lặp sau khi chuyển đổi | Bỏ qua chi phí tạo AoSoA, sao chép và trả API | Đo riêng kernel lẫn thời gian đầu cuối trên workload thực. |

## 13. Bài tập vận dụng

Một hệ thống mô phỏng có **10 hạt**, mỗi hạt chứa `x`, `y`, `vx`, `vy` dạng `float` 32 bit và cờ `active` dạng một byte. Nhóm thử AoSoA với `B = 4`.

1. Có bao nhiêu block? Hạt số 6 (đếm từ 0) nằm ở block và lane nào? Khối cuối còn bao nhiêu lane chưa dùng?
2. Hãy tính payload logic và payload đã cấp cho các mảng trong các block, **không tính** metadata, alignment và bộ nhớ dự phòng.
3. Nếu muốn xử lý `x += vx × dt` bằng SIMD, vì sao B = 4 không tự bảo đảm chương trình dùng SIMD và nhanh hơn SoA?
4. Hãy bổ sung `countActive()` cho lớp `ParticleAoSoA<B>` sao cho không đếm các lane trống trong khối cuối. Điều gì thay đổi nếu cho phép tombstone ở mọi khối?
5. Nếu cần xóa hạt số 2 bằng swap-and-pop, những cột nào phải cập nhật, và một bảng `entityId → slot` cần thay đổi ra sao?
6. Với một triệu hạt và 30% hạt `active`, hãy phác thảo benchmark so sánh AoS, SoA, AoSoA B = 8 và B = 32; cần kiểm tra tính đúng, bộ nhớ đỉnh và những chỉ số hiệu năng nào?

**Ghi nhớ:** AoSoA kết hợp **nhóm nhỏ (block/tile)** với **các mảng theo cột bên trong từng nhóm**, giúp người thiết kế kiểm soát đơn vị xử lý và cân nhắc giữa truy cập một bản ghi với quét nhiều bản ghi. Giá trị của nó nằm ở **đặc điểm truy cập thực tế**, không ở tên gọi hay công thức Big-O. Hãy bảo toàn ánh xạ block–lane, xử lý đúng phần khối chưa đầy, kiểm soát quyền sở hữu dữ liệu và đo cache, SIMD, bộ nhớ cùng chi phí chuyển đổi trước khi áp dụng.
