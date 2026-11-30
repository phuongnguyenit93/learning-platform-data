# Tách mảng cấu trúc thành các mảng trường và đánh đổi bố trí dữ liệu

Giả sử một ứng dụng mô phỏng có một triệu hạt, mỗi hạt gồm vị trí `x, y` và vận tốc `vx, vy`. Mỗi khung hình, chương trình cập nhật vị trí theo vận tốc; đôi khi ứng dụng chỉ cần đọc tọa độ `x` của tất cả hạt để tính ranh giới. Dữ liệu vẫn là cùng một triệu hạt, nhưng **cách xếp bốn trường vào bộ nhớ** có thể thay đổi đáng kể số byte phải đọc, khả năng tận dụng cache và khả năng xử lý song song.

Bài học thuộc chương **Mảng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, trong lộ trình xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Bên cạnh bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ, bài này tập trung vào một quyết định thiết kế cụ thể: **khi nào dùng mảng các cấu trúc (AoS) và khi nào tách thành các mảng trường (SoA)**, cùng những đánh đổi khi chuyển đổi giữa hai cách biểu diễn.

## 1. AoS và SoA là gì?

Trong cách tổ chức **Array of Structures (AoS)**, mỗi phần tử mảng là một bản ghi gồm nhiều trường. Các bản ghi lần lượt nằm trong mảng:

```text
AoS — mảng các bản ghi

particles[0]          particles[1]          particles[2]
┌────┬────┬────┬────┐ ┌────┬────┬────┬────┐ ┌────┬────┬────┬────┐
│ x0 │ y0 │vx0 │vy0 │ │ x1 │ y1 │vx1 │vy1 │ │ x2 │ y2 │vx2 │vy2 │
└────┴────┴────┴────┘ └────┴────┴────┴────┘ └────┴────┴────┴────┘
```

Trong cách tổ chức **Structure of Arrays (SoA)**, mỗi trường có một mảng riêng; phần tử cùng chỉ số của các mảng tạo nên một bản ghi logic:

```text
SoA — các mảng trường

x:  ┌────┬────┬────┐
    │ x0 │ x1 │ x2 │ ...
    └────┴────┴────┘
y:  ┌────┬────┬────┐
    │ y0 │ y1 │ y2 │ ...
    └────┴────┴────┘
vx: ┌─────┬─────┬─────┐
    │ vx0 │ vx1 │ vx2 │ ...
    └─────┴─────┴─────┘
vy: ┌─────┬─────┬─────┐
    │ vy0 │ vy1 │ vy2 │ ...
    └─────┴─────┴─────┘
```

Trong AoS, `particles[i]` là bản ghi thứ `i`. Trong SoA, bản ghi thứ `i` được khôi phục về mặt logic từ bộ `(x[i], y[i], vx[i], vy[i])`. **Không thay đổi tập dữ liệu hay ý nghĩa trường; chỉ thay cách bố trí dữ liệu vật lý.**

Hai cách tổ chức này cũng được gọi tương ứng là **row-oriented** và **column-oriented** trong một số ngữ cảnh, nhưng không nên đồng nhất mọi chi tiết của chúng với hệ quản trị cơ sở dữ liệu hàng/cột: cơ sở dữ liệu còn có nén, chỉ mục, định dạng lưu trữ và cơ chế thực thi truy vấn riêng.

## 2. Bố trí địa chỉ và bước nhảy (*stride*)

Giả sử mỗi trường có kiểu `float32` chiếm 4 byte, một bản ghi có bốn trường và không có byte đệm. Khi đó mỗi bản ghi AoS chiếm `16` byte:

| Địa chỉ tương đối (byte) | Dữ liệu AoS |
| ---: | --- |
| 0, 4, 8, 12 | `x0, y0, vx0, vy0` |
| 16, 20, 24, 28 | `x1, y1, vx1, vy1` |
| 32, 36, 40, 44 | `x2, y2, vx2, vy2` |

Nếu chỉ đọc `x`, chương trình lấy các giá trị ở địa chỉ tương đối `0, 16, 32, ...`, nghĩa là **stride 16 byte**. Với SoA, `x[0], x[1], x[2], ...` nằm cách nhau 4 byte, nên stride là **4 byte** trong mảng `x`.

**Đây là khác biệt về truy cập bộ nhớ, không phải khác biệt về Big-O.** Quét `n` giá trị `x` bằng cả hai cách đều có thời gian `O(n)`, nhưng lượng dữ liệu không cần thiết được mang vào cache và cách bộ xử lý tạo lệnh có thể khác nhau.

### 2.1. Padding và alignment làm bản ghi AoS có thể lớn hơn tổng kích thước trường

Trong C/C++, mỗi trường có thể phải nằm tại địa chỉ đáp ứng yêu cầu căn chỉnh (*alignment*). Trình biên dịch có thể chèn **padding** giữa các trường và ở cuối cấu trúc:

```cpp
#include <cstddef>
#include <iostream>

struct Mixed {
    char flag;
    double score;
    int id;
};

int main() {
    std::cout << "sizeof(Mixed) = " << sizeof(Mixed) << '\n';
    std::cout << "offset(score) = " << offsetof(Mixed, score) << '\n';
    std::cout << "offset(id) = " << offsetof(Mixed, id) << '\n';
}
```

Trên nhiều môi trường có `char` 1 byte, `double` 8 byte và alignment 8 byte, `sizeof(Mixed)` thường là **24 byte** mặc dù tổng kích thước ba trường chỉ là **13 byte**. Đây là **ví dụ phụ thuộc ABI và nền tảng**; hãy đo bằng `sizeof`, `alignof` và `offsetof` trong chương trình thực tế, không coi 24 là kết quả bắt buộc.

Với SoA, có thể dùng ba mảng `flag[]`, `score[]`, `id[]` riêng, giúp tránh padding **giữa các trường trong từng bản ghi**. Đổi lại, sẽ có thêm metadata của nhiều mảng, các lần cấp phát riêng và phần dung lượng dự phòng ở từng mảng. Ngoài ra, trường có kiểu như `std::string` thường chỉ chứa đối tượng quản lý chuỗi; byte ký tự thực tế có thể nằm ở nơi khác. Vì vậy “AoS liên tiếp” chỉ bảo đảm các **bản ghi** liên tiếp, không bảo đảm toàn bộ dữ liệu lồng sâu cũng liên tiếp.

## 3. Cài đặt AoS và SoA bằng C++

### 3.1. AoS: một `vector` chứa các bản ghi

```cpp
#include <cstddef>
#include <vector>

struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};

void advanceAoS(std::vector<Particle>& particles, float dt) {
    for (Particle& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}
```

`std::vector<Particle>` giữ các đối tượng `Particle` liên tiếp trong bộ đệm của vector. Nếu phải xử lý **toàn bộ trường** của từng hạt, lập trình viên có thể dùng ngay `p.x`, `p.vx` mà không phải đồng bộ nhiều mảng. Một lần `push_back(p)` thêm cả bản ghi về mặt logic.

### 3.2. SoA: mỗi trường là một `vector` riêng

```cpp
#include <cassert>
#include <cstddef>
#include <stdexcept>
#include <vector>

struct Particle {
    float x, y, vx, vy;
};

struct ParticlesSoA {
    std::vector<float> x, y, vx, vy;

    std::size_t size() const {
        return x.size();
    }

    void reserve(std::size_t n) {
        x.reserve(n);
        y.reserve(n);
        vx.reserve(n);
        vy.reserve(n);
    }

    void add(const Particle& p) {
        const std::size_t oldSize = size();
        try {
            x.push_back(p.x);
            y.push_back(p.y);
            vx.push_back(p.vx);
            vy.push_back(p.vy);
        } catch (...) {
            // Rollback nếu một lần cấp phát giữa chừng thất bại.
            // Với vector<float>, thu nhỏ về oldSize là thao tác hợp lệ.
            x.resize(oldSize);
            y.resize(oldSize);
            vx.resize(oldSize);
            vy.resize(oldSize);
            throw;
        }
    }

    void advance(float dt) {
        assert(x.size() == y.size());
        assert(x.size() == vx.size());
        assert(x.size() == vy.size());
        for (std::size_t i = 0; i < size(); ++i) {
            x[i] += vx[i] * dt;
            y[i] += vy[i] * dt;
        }
    }

    void eraseUnordered(std::size_t i) {
        if (i >= size()) {
            throw std::out_of_range("chi so hat khong hop le");
        }
        const std::size_t last = size() - 1;
        if (i != last) {
            x[i] = x[last];
            y[i] = y[last];
            vx[i] = vx[last];
            vy[i] = vy[last];
        }
        x.pop_back();
        y.pop_back();
        vx.pop_back();
        vy.pop_back();
    }
};
```

Ví dụ sử dụng:

```cpp
ParticlesSoA particles;
particles.reserve(1000);
particles.add(Particle{1.0f, 2.0f, 0.5f, 0.0f});
particles.add(Particle{3.0f, 4.0f, -1.0f, 1.0f});

particles.advance(2.0f);
// Bản ghi logic đầu: x[0] = 2.0f; y[0] = 2.0f.
```

**Bất biến cốt lõi của SoA:** tại mọi thời điểm mà cấu trúc sẵn sàng phục vụ thao tác, các mảng trường có **cùng độ dài** và vị trí `i` trong mỗi mảng phải thuộc **cùng một thực thể logic**:

\[
|x| = |y| = |vx| = |vy| = n,
\qquad
P_i = (x_i,y_i,vx_i,vy_i).
\]

Hàm `add` dùng rollback để tránh tình huống thêm thành công vào `x`, `y` rồi thất bại cấp phát ở `vx`, khiến kích thước các mảng lệch nhau. Ví dụ này dùng các `vector<float>` nên thu nhỏ về kích thước cũ đơn giản; với kiểu trường có constructor/destructor có thể ném ngoại lệ, cần thiết kế cơ chế giao dịch phù hợp hơn.

Hàm `eraseUnordered` **đổi vị trí phần tử cuối** về chỗ phần tử bị xóa để tránh dịch các phần tử ở giữa. Cách này nhanh nhưng **làm thay đổi thứ tự**. Nó chỉ phù hợp khi không có yêu cầu giữ thứ tự hoặc khi các cấu trúc chỉ mục bên ngoài được cập nhật tương ứng.

Mã minh họa để các vector ở mức `public` cho dễ quan sát. Trong cài đặt thực tế, nên **đóng gói các mảng trường ở mức `private`**, chỉ cung cấp các hàm đọc và cập nhật có kiểm soát; nếu người dùng tự sửa `x` mà không sửa `y, vx, vy`, bất biến SoA có thể bị phá vỡ.

**Lưu ý về mã mẫu:** hai đoạn cài đặt minh họa hai kiểu dữ liệu khác nhau; nếu đưa vào cùng một tệp dịch, chỉ khai báo `struct Particle` một lần.

## 4. Vì sao kiểu truy cập quyết định hiệu năng?

### 4.1. Truy vấn một hoặc vài trường: SoA thường có lợi

Giả sử chỉ tính `minX` của một triệu hạt:

```cpp
// AoS
float minX = particlesAoS[0].x;
for (const auto& p : particlesAoS) {
    if (p.x < minX) minX = p.x;
}

// SoA
float minX2 = particlesSoA.x[0];
for (float value : particlesSoA.x) {
    if (value < minX2) minX2 = value;
}
```

Ví dụ giả định hai tập không rỗng, dữ liệu tương ứng và không có các giá trị NaN làm thay đổi cách so sánh. Cả hai vòng lặp đều `O(n)`, nhưng với giả định bản ghi AoS có 4 trường `float32` và không padding, lần quét `x` ở AoS đi qua các bản ghi 16 byte, còn SoA đi trên mảng `x` 4 byte mỗi phần tử.

Nếu cache line là **64 byte** và các dữ liệu vừa phải nạp từ bộ nhớ, một cache line AoS chứa bốn bản ghi, tức chỉ bốn giá trị `x`; một cache line của mảng `x` trong SoA chứa mười sáu giá trị `x`. Phép đếm này giải thích **khả năng giảm băng thông dữ liệu thừa**, không phải cam kết rằng SoA chạy nhanh gấp bốn lần: kết quả thực tế còn phụ thuộc cache đã chứa dữ liệu chưa, prefetch, lệnh xử lý, alignment, compiler và giới hạn của toàn chương trình.

Những tác vụ thường phù hợp SoA gồm quét một cột số liệu, lọc theo một hoặc hai thuộc tính, cộng dồn thống kê, xử lý khối lượng lớn điểm/vận tốc và tính toán dạng batch.

### 4.2. Truy cập một bản ghi đầy đủ: AoS có thể thuận tiện hơn

Giả sử ứng dụng thường yêu cầu `getParticle(i)` để xuất cả `x, y, vx, vy`, hoặc lặp từng hạt và xử lý cả bốn trường. AoS đặt các trường của cùng bản ghi gần nhau, thường thuận tiện cho cache khi thao tác lần lượt từng đối tượng.

Ở SoA, muốn lấy bản ghi thứ `i` phải đọc `x[i]`, `y[i]`, `vx[i]`, `vy[i]` từ **bốn vùng nhớ**; đó là bốn địa chỉ thuộc bốn mảng khác nhau. Nếu gọi truy cập kiểu này không đều và chỉ cho một vài hạt, AoS có thể có lợi thế về tính cục bộ và đơn giản của API.

Tuy nhiên, khi quét **tất cả hạt** và dùng tất cả trường, SoA vẫn có thể hoạt động rất tốt vì mỗi trong bốn luồng truy cập là tuần tự. Không có quy tắc tuyệt đối “dùng mọi trường thì AoS luôn nhanh hơn”; kết quả còn tùy kiến trúc, số trường, độ lớn bản ghi, cách compiler vector hóa và kiểu vòng lặp.

### 4.3. SIMD và truy cập theo luồng

**SIMD** (*Single Instruction, Multiple Data*) cho phép một lệnh thực hiện cùng phép tính trên nhiều phần tử. Với SoA, các giá trị `x[i], x[i+1], ...` và `vx[i], vx[i+1], ...` liên tiếp nhau, giúp phép tính

\[
x_i \leftarrow x_i + vx_i\,dt
\]

có dạng tự nhiên để xử lý theo vector. AoS có các giá trị `x` đan xen với `y, vx, vy`; một trình biên dịch vẫn có thể vector hóa nhưng đôi lúc cần thêm thao tác tải có stride hoặc sắp xếp lại các lane dữ liệu.

Không phải mọi vòng lặp SoA đều được tự động SIMD hóa. Các điều kiện như **phụ thuộc giữa vòng lặp**, aliasing, loại dữ liệu, căn chỉnh, điều kiện rẽ nhánh và cờ tối ưu hóa của compiler đều ảnh hưởng. Nên kiểm tra báo cáo vectorization/assembly hoặc đo benchmark trước khi kết luận.

Trên GPU, khả năng các luồng lân cận truy cập các địa chỉ lân cận (*coalescing*) cũng có thể ưu ái SoA, nhưng mức độ lợi ích phụ thuộc cách ánh xạ luồng vào phần tử, kích thước trường và thiết bị; không phải cứ SoA là GPU luôn nhanh hơn.

## 5. Độ phức tạp thời gian và bộ nhớ

Ký hiệu `n` là số bản ghi, `k` là số trường (xem `k` là hằng số cố định trong phần lớn bảng dưới đây). Giả định trường có kích thước và chi phí sao chép hằng số, lưu dữ liệu bằng mảng động có tăng dung lượng theo cấp số nhân.

| Thao tác | AoS: mảng bản ghi | SoA: các mảng trường | Điều kiện / đánh đổi |
| --- | --- | --- | --- |
| Đọc **toàn bộ bản ghi** tại `i` | `O(k)` để đọc/copy `k` trường; truy cập tham chiếu tới bản ghi `O(1)` | `O(k)` để tổng hợp `k` trường từ các mảng | Khi `k` cố định, đều gọi là `O(1)` |
| Đọc **một trường** tại `i` | `O(1)` | `O(1)` | Khác biệt chủ yếu ở bố trí và cache |
| Quét một trường của mọi bản ghi | `O(n)` | `O(n)` | SoA thường tiết kiệm lưu lượng bộ nhớ hơn nếu chỉ cần một trường |
| Quét `k` trường của mọi bản ghi | `O(nk)` | `O(nk)` | Với `k` cố định đều `O(n)`; hiệu năng thực tế cần đo |
| Thêm bản ghi vào cuối | `O(k)` khấu hao | `O(k)` khấu hao trên `k` mảng | SoA phải thêm đủ trường và xử lý thất bại giữa chừng |
| Xóa vị trí `i` và **giữ thứ tự** | `O((n-i)k)` | `O((n-i)k)` | Phải dời tất cả bản ghi hoặc cùng vùng chỉ số trong mọi mảng |
| Xóa vị trí `i` bằng **đổi với phần tử cuối** | `O(k)` | `O(k)` | Nhanh nhưng thay đổi thứ tự và vị trí logic |
| Bộ nhớ lưu `n` bản ghi | `O(nk)` cho các trường | `O(nk)` cho các trường | Có padding, metadata mảng và dung lượng dự phòng khác nhau |

Một vài điểm cần lưu ý:

- **Big-O giống nhau không bảo đảm hiệu năng giống nhau.** Cache miss, SIMD và việc mang các trường không cần thiết vào cache thường thể hiện qua **hệ số hằng số**.
- Với `k` cố định, cả hai biểu diễn đều cần `O(n)` bộ nhớ để lưu `n` bản ghi. SoA có khoảng `k` mảng/metadata và thường có **`k` lần cấp phát riêng**; AoS với một `vector` chỉ có bộ đệm bản ghi chính.
- `std::vector` có thể dành dung lượng `capacity > size`. AoS dự trữ thêm **bản ghi**, SoA mỗi mảng dự trữ thêm **phần tử của trường** và dung lượng các mảng có thể khác nhau.
- Nếu `k` tăng theo bài toán, không được tự động lược bỏ `k` khi phân tích; thao tác cần cập nhật mọi trường có thể thật sự tốn `\Theta(k)` cho một bản ghi.
- Độ phức tạp `O(1)` khấu hao của thao tác thêm cuối cần **chính sách tăng dung lượng thích hợp**. Nếu mỗi lần đầy chỉ tăng capacity thêm một ô, tổng chi phí sao chép có thể là `\Theta(n^2)` cho `n` lần thêm.

## 6. Bất biến và sự nhất quán khi cập nhật SoA

**Tách bản ghi thành các mảng trường chuyển một cập nhật logic duy nhất thành nhiều cập nhật vật lý.** Đây là nguồn lỗi quan trọng nhất của SoA, kể cả khi phép tính nhanh hơn.

### 6.1. Mọi trường cùng chỉ số phải thuộc cùng một thực thể

Giả sử:

```text
id:    [101, 102, 103]
x:     [1.0, 2.0, 3.0]
y:     [4.0, 5.0, 6.0]
```

Nếu xóa `x[1]` nhưng quên xóa `y[1]` và `id[1]`, các mảng không còn thể hiện cùng tập bản ghi. Nếu xóa chỉ số `1` ở mỗi mảng bằng kỹ thuật khác nhau, độ dài có thể vẫn bằng nhau nhưng **dữ liệu đã ghép sai thực thể**. Do đó, bất biến phải gồm **độ dài** và **ánh xạ chỉ số → thực thể**, không chỉ kiểm tra `size()`.

Giải pháp là gom mọi phép `add/remove/swap/reorder` thành **một API quản lý tập trung**, kiểm tra điều kiện và cập nhật tất cả mảng theo cùng phép biến đổi chỉ số.

### 6.2. Xóa nhanh bằng đổi phần tử cuối và vấn đề định danh

Giả sử có ba hạt:

```text
Chỉ số: 0     1     2
ID:    A     B     C
x:     1     2     3
y:     4     5     6
```

Khi xóa `B` ở chỉ số `1` bằng `swap-with-last`, ta phải chuyển **mọi trường của C** từ chỉ số `2` về `1` rồi giảm kích thước tất cả mảng:

```text
Chỉ số: 0     1
ID:    A     C
x:     1     3
y:     4     6
```

Nếu một hệ thống khác lưu `indexOfC = 2`, chỉ số này giờ không còn hợp lệ. Muốn hỗ trợ handle ổn định, thường phải bổ sung một lớp ánh xạ `ID → index` và cập nhật nó mỗi lần đổi chỗ. Ngoài ra, nếu tái sử dụng ID/slot, có thể cần **generation counter** để phát hiện handle đã lỗi thời.

Đây là một ví dụ về **cấu trúc kết hợp**: SoA cung cấp truy cập trường theo lô hiệu quả, còn bảng băm cung cấp tra cứu thực thể theo ID. Đánh đổi là thêm bộ nhớ và bất biến đồng bộ giữa `ID`, `index` và các mảng trường.

### 6.3. Nhiều mảng có thể thất bại cấp phát ở các thời điểm khác nhau

Trong AoS, một lần `vector.push_back(record)` do thư viện quản lý cả bản ghi. Với SoA, nếu lần `x.push_back` thành công nhưng `y.push_back` thất bại, cấu trúc có thể nằm trong trạng thái không nhất quán nếu không xử lý.

Cách bảo vệ tùy thiết kế:

1. **Kiểm tra và giữ dung lượng trước** bằng `reserve` khi dự đoán số phần tử, giúp giảm tần suất tái cấp phát nhưng không loại bỏ mọi lỗi cấp phát.
2. **Rollback** các mảng đã tăng kích thước nếu thao tác sau thất bại, như ví dụ `vector<float>` ở mục 3.2.
3. Dùng **batch/buffer tạm và commit** khi cần cập nhật nhiều trường có thể ném ngoại lệ hoặc khi cần điều kiện nhất quán mạnh hơn.
4. Định nghĩa rõ trạng thái nào người dùng được phép quan sát; trong môi trường đa luồng, khóa hoặc cơ chế đồng bộ còn cần thiết để các luồng khác không nhìn thấy cập nhật nửa chừng.

Tự tách AoS thành SoA không tự động làm code **an toàn đa luồng**. Các luồng ghi/đọc cùng vùng dữ liệu vẫn có thể gây data race; riêng việc chia mảng thành các trường không thay thế đồng bộ.

### 6.4. Tham chiếu, iterator và vùng nhớ tái cấp phát

Ở cả AoS và SoA dựa trên `std::vector`, tăng dung lượng có thể di chuyển vùng lưu trữ và khiến **con trỏ, tham chiếu hoặc iterator** cũ bị vô hiệu hóa. Với SoA, **mỗi mảng có thể tái cấp phát vào thời điểm khác nhau**. Vì vậy không nên cất con trỏ lâu dài vào `x[i]` rồi mặc định nó còn hợp lệ sau các thao tác thêm/xóa/reorder.

Trong môi trường có GC như Python, các danh sách đối tượng cũng có thể giữ tham chiếu tới các giá trị lâu hơn dự kiến nếu không xóa đúng phần tử. Khi xóa bản ghi SoA cần bỏ đồng bộ mọi trường và mọi cấu trúc phụ liên quan để tránh **giữ tham chiếu không cần thiết**; việc này là một phần của bất biến vòng đời dữ liệu.

## 7. Các đánh đổi thực tế ngoài độ phức tạp

| Tiêu chí | AoS | SoA |
| --- | --- | --- |
| Đọc một đối tượng đầy đủ | Thuận tiện, trường cùng bản ghi nằm gần nhau | Phải ghép dữ liệu từ nhiều mảng |
| Quét một tập trường hẹp | Có thể tải thêm trường không dùng | Chỉ đọc những mảng cần thiết |
| SIMD/vectorization | Có thể cần sắp xếp lại lane hoặc compiler tối ưu tốt | Các trường đồng kiểu liên tiếp, thường thuận lợi |
| Padding nội bộ bản ghi | Có thể tồn tại ở mỗi phần tử | Tránh padding giữa các trường trong từng bản ghi; có overhead khác |
| Số vùng cấp phát | Thường một vùng cho vector bản ghi | Thường một vùng cho mỗi mảng trường |
| Thêm/xóa một bản ghi | Thường một API thay đổi toàn bản ghi | Phải phối hợp `k` mảng và xử lý lỗi giữa chừng |
| Phát triển schema | Thêm trường vào struct khá trực tiếp | Thêm mảng mới, cập nhật mọi phép insert/delete/serialize |
| Dùng API hướng đối tượng | Trả con trỏ/tham chiếu tới bản ghi tự nhiên | Có thể cần view/proxy hoặc tạo bản ghi tạm |
| Giữ thứ tự và ID bên ngoài | Vẫn cần chú ý khi reorder/erase | Cần thêm chú ý vì mọi cột phải reorder giống nhau |
| Bảo trì | Thường ít mã điều phối hơn | Thường thêm mã quản lý nhất quán và công cụ đo |

**Bộ nhớ dùng ít hơn** không tự động đồng nghĩa **chạy nhanh hơn**. Một SoA có bốn mảng liên tục có thể giảm dữ liệu thừa khi quét `x`, nhưng phải duy trì bốn bộ đệm và có thể gây thêm áp lực TLB/cache khi đọc xen kẽ nhiều trường. Ngoài ra, cách lưu dữ liệu ngoài lõi CPU (đĩa, mạng, GPU) còn có ràng buộc về chuẩn trao đổi, serialization và định dạng của API gọi.

### 7.1. Bộ nhớ đệm và false sharing khi đa luồng

SoA có thể giúp chia công việc theo trường: một luồng xử lý `x[]`, luồng khác xử lý `y[]`, giúp cô lập vùng ghi hơn so với hai luồng sửa hai trường khác nhau nằm trong cùng bản ghi AoS. Trong một số điều kiện, AoS có nguy cơ **false sharing** nếu các luồng độc lập liên tục ghi các địa chỉ khác nhau nhưng nằm chung cache line.

Tuy nhiên, SoA **không tự loại bỏ false sharing**: hai luồng ghi các phần tử khác nhau nhưng cùng cache line của mảng `x[]` vẫn có thể tranh chấp. Việc chia khoảng chỉ số, căn chỉnh và đồng bộ luồng mới quyết định kết quả. Không nên thay AoS bằng SoA chỉ dựa trên giả thuyết về đa luồng mà chưa có phép đo.

### 7.2. Trường có độ dài thay đổi hoặc thường xuyên vắng mặt

Một bản ghi thực tế có thể chứa chuỗi, danh sách hoặc trường tùy chọn. Khi đó SoA không nhất thiết là `k` mảng số đơn giản:

- Có thể dùng `offset[]` và một mảng dữ liệu liên tiếp để lưu danh sách có độ dài thay đổi.
- Có thể dùng **bitmap hiện diện** để cho biết phần tử nào có trường tùy chọn.
- Có thể dùng ID/handle trỏ tới đối tượng riêng nếu trường lớn hoặc hiếm được truy cập.

Tất cả cách này đều tạo bất biến mới: offset phải tăng không giảm, phạm vi dữ liệu hợp lệ, bitmap phải khớp từng hàng, ID phải còn hiệu lực. Cách biểu diễn hiệu quả phụ thuộc không chỉ vào số trường mà còn vào **tỷ lệ dữ liệu trống, độ dài biến thiên và kiểu truy vấn**.

## 8. Khi nào dùng kiểu lai AoSoA?

Giữa AoS và SoA còn có cách kết hợp **Array of Structures of Arrays (AoSoA)**: chia dữ liệu thành các khối nhỏ, mỗi khối chứa vài mảng trường. Ví dụ kích thước khối `B = 4`:

```text
Block 0 (hạt 0..3):
  x  = [x0  x1  x2  x3]
  y  = [y0  y1  y2  y3]
  vx = [vx0 vx1 vx2 vx3]
  vy = [vy0 vy1 vy2 vy3]

Block 1 (hạt 4..7):
  x  = [x4  x5  x6  x7]
  y  = [y4  y5  y6  y7]
  vx = [vx4 vx5 vx6 vx7]
  vy = [vy4 vy5 vy6 vy7]
```

Trong một khối, các giá trị cùng trường nằm liên tiếp để xử lý theo vector; các trường của một nhóm phần tử lại ở gần nhau về bố trí. AoSoA có thể phù hợp khi chương trình thường quét theo từng **batch** nhỏ, muốn đồng bộ với chiều rộng SIMD hoặc đơn vị xử lý của GPU.

Với phần tử chỉ số toàn cục `i`, cách ánh xạ là:

\[
\text{block} = \lfloor i/B \rfloor,
\qquad
\text{lane} = i\bmod B.
\]

AoSoA phức tạp hơn vì phải xử lý khối cuối thiếu phần tử, phép chia/lấy dư hoặc ánh xạ chỉ số, cập nhật nhiều trường và căn chỉnh theo thiết bị. Không có một kích thước khối tối ưu cho mọi CPU/GPU; chọn `B` cần căn cứ dữ liệu, phần cứng và benchmark.

Một lựa chọn lai khác là **hot/cold split**: giữ các trường đọc liên tục như `x, y, vx, vy` trong SoA, còn metadata ít dùng như tên hiển thị, ghi chú hoặc thông tin debug ở cấu trúc riêng được tra qua ID. Cách này giảm lượng dữ liệu lạnh phải đưa vào cache khi thực hiện vòng lặp nóng.

## 9. Quy trình quyết định dựa trên mẫu truy cập

Trước khi chuyển đổi dữ liệu, nên trả lời:

1. **Vòng lặp nào chiếm thời gian chính?** Quét một trường trên nhiều phần tử hay đọc tất cả trường của từng đối tượng?
2. **Tỷ lệ trường cần đọc là bao nhiêu?** Nếu bản ghi có `20` trường mà thao tác nóng chỉ dùng `2` trường, SoA hoặc hot/cold split đáng thử hơn trường hợp thao tác luôn cần đủ `20` trường.
3. **Bản ghi có kích thước cố định không?** Padding, chuỗi động, con trỏ và dữ liệu tùy chọn ảnh hưởng lợi ích của bố trí.
4. **Thao tác nào thay đổi dữ liệu thường xuyên?** Append, erase giữ thứ tự, erase không giữ thứ tự, sort theo khóa, lọc và merge sẽ khiến SoA phải phối hợp nhiều mảng.
5. **Có định danh/handle bên ngoài không?** Nếu có, hãy thiết kế cách cập nhật `ID → index` trước khi dùng swap-and-pop hoặc reorder.
6. **Giới hạn bộ nhớ và độ trễ là gì?** Nhiều mảng có thể tăng số lần cấp phát, trong khi chuyển đổi giữa AoS và SoA có thể cần giữ đồng thời hai bản sao dữ liệu trong thời gian ngắn.

### 9.1. Ví dụ trong nền tảng học tập

Một nền tảng lưu điểm của hàng triệu bài làm với các trường `studentId`, `score`, `durationMs`, `submittedAt` và metadata dài:

| Nhiệm vụ | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Trả về một bài làm đầy đủ theo ID | AoS hoặc dữ liệu bản ghi + chỉ mục ID | Lấy một đối tượng và phần lớn trường trong cùng lần xử lý |
| Tính điểm trung bình theo nhiều triệu bài làm | SoA cho `score[]` (và các trường lọc cần thiết) | Quét ít cột, giảm dữ liệu metadata không cần thiết |
| Tính thống kê thời lượng theo từng học phần | SoA/hot-cold split | Xử lý theo lô các trường `durationMs`, `courseId` |
| Hiển thị trang chi tiết kèm ghi chú dài | AoS hoặc metadata truy cập gián tiếp qua ID | Truy cập theo thực thể, cần nhiều thông tin |
| Thêm/xóa liên tục và phải giữ thứ tự thời gian | Cân nhắc AoS hoặc cấu trúc chỉ mục phù hợp | SoA phải sắp/xóa đồng bộ tất cả cột; thứ tự lưu trữ cũng có thể cần chỉ mục riêng |

Đây là **gợi ý thử nghiệm**, không phải kết luận rằng mọi hệ thống học tập phải chọn đúng một bố trí. Một hệ thống có thể dùng AoS ở tầng API, SoA trong vùng tính toán theo batch và bảng băm hoặc cây để tổ chức tra cứu theo khóa.

### 9.2. Chuyển đổi từ AoS sang SoA

Khi đã có dữ liệu AoS:

1. Chốt **schema** và quy tắc ánh xạ bản ghi `i` sang các cột `field[i]`.
2. Cấp phát các mảng trường với dung lượng thích hợp; `reserve(n)` nếu biết trước `n`.
3. Duyệt từng bản ghi AoS, chép trường tương ứng vào từng mảng; với `k` trường cố định, chuyển đổi `n` bản ghi mất `O(n)` thời gian và cần `O(n)` bộ nhớ mới.
4. Kiểm tra kích thước, thứ tự, ID và các ràng buộc dữ liệu trước khi thay cấu trúc cũ.
5. Khi mọi thành phần dùng SoA đã sẵn sàng, chuyển luồng đọc/ghi và giải phóng dữ liệu cũ theo chính sách vòng đời.

Nếu cần đồng thời giữ cả AoS và SoA trong thời gian chuyển đổi, **đỉnh bộ nhớ** có thể cao hơn nhiều so với chỉ giữ một biểu diễn. Đặc biệt quan trọng với dữ liệu lớn, chương trình nhạy độ trễ hoặc môi trường bộ nhớ giới hạn.

## 10. Benchmark thế nào để đánh giá công bằng?

**Không có câu trả lời tối ưu chỉ từ tên AoS/SoA.** Hãy đo bằng dữ liệu và truy vấn đại diện:

- Dùng **cùng số phần tử, giá trị và kết quả đầu ra** giữa hai biểu diễn.
- Biên dịch ở cấu hình tối ưu hóa thực tế (ví dụ `-O2` hoặc `-O3` tùy toolchain) và ghi lại compiler, kiến trúc CPU, cờ tối ưu hóa.
- Tách bài đo **quét một cột**, **cập nhật vài cột**, **xử lý toàn bản ghi**, **thêm/xóa** và **chuyển đổi dữ liệu**.
- Thử nhiều kích cỡ: dữ liệu nằm trong cache nhỏ, cache cuối và lớn hơn bộ nhớ cache. Kết quả từ vài trăm phần tử có thể khác rất nhiều so với hàng triệu phần tử.
- Tránh phép đo bị tối ưu hóa bỏ vì kết quả không được dùng: thu gom kết quả vào biến hoặc kiểm tra bằng phương tiện benchmark phù hợp.
- Warm-up hoặc kiểm soát trạng thái cache và tần số CPU; đo nhiều lần và xem phân phối kết quả, không chỉ một con số.
- Nếu có công cụ, đo thêm **cache misses, throughput bộ nhớ, lệnh SIMD, số lần cấp phát và peak RSS**.

Ví dụ một ma trận thử nghiệm:

| Tác vụ | Dữ liệu đọc/ghi | Giả thuyết cần kiểm chứng |
| --- | --- | --- |
| `sum(x)` | Đọc `x` | SoA có thể tiết kiệm cache line vì không đọc trường khác |
| `advance(dt)` | Đọc `vx, vy`; cập nhật `x, y` | SoA có thể vector hóa thuận lợi; AoS cũng có thể tối ưu tốt |
| `processOne(i)` | Đọc cả bốn trường của một hạt | AoS có thể thuận lợi nhờ các trường gần nhau |
| `append` liên tục | Ghi đủ mọi trường | SoA có thể có nhiều vùng cấp phát/điểm lỗi hơn |
| `eraseRandom` có giữ thứ tự | Dời phần tử sau vị trí xóa | Cả hai đều có chi phí `O(n)`, khác hệ số và cách đồng bộ |

Nếu kết quả khác nhau rất ít, **độ đơn giản và an toàn dữ liệu** của API có thể quan trọng hơn một tối ưu khó bảo trì. Nếu phép đo cho thấy SoA giúp vòng lặp nóng rõ rệt và chi phí cập nhật chấp nhận được, chuyển đổi có cơ sở thực nghiệm.

## 11. Những nhầm lẫn cần tránh

1. **“SoA luôn nhanh hơn AoS.”** Sai. Kết quả phụ thuộc truy cập theo cột hay theo bản ghi, kiến trúc bộ nhớ, compiler, SIMD và dữ liệu thực tế.
2. **“Tách mảng làm giảm độ phức tạp quét từ `O(n)` xuống `O(1)`.”** Sai. Cả hai vẫn phải xử lý `n` phần tử; sự khác biệt chủ yếu nằm ở hằng số, băng thông và khả năng song song.
3. **“SoA dùng ít bộ nhớ hơn trong mọi trường hợp.”** Sai. SoA có thể giảm padding trong mỗi bản ghi, nhưng tăng số vector, metadata và cấp phát; mảng có `capacity` khác nhau cũng làm tăng phần dự trữ.
4. **“Chỉ cần các mảng có cùng `size` là nhất quán.”** Sai. Thứ tự/ID của từng thực thể phải khớp ở mọi mảng.
5. **“Xóa bất kỳ phần tử bằng swap-with-last vẫn giữ nguyên thứ tự.”** Sai. Cách này đổi vị trí phần tử cuối; các handle theo index và bảng ID phụ có thể phải cập nhật.
6. **“Bỏ sót một mảng khi `append` thì chương trình sẽ tự sửa.”** Sai. Thất bại cấp phát ở mảng thứ ba có thể để hai mảng đầu đã đổi kích thước. API SoA phải có chính sách rollback/commit.
7. **“AoS đảm bảo mọi dữ liệu của đối tượng nằm liên tiếp.”** Sai với trường chứa con trỏ, chuỗi hoặc vector con; bản ghi và payload được trỏ tới có thể ở vùng nhớ khác nhau.
8. **“SoA tự động có SIMD và hết false sharing.”** Sai. Cần kiểm tra compiler, phụ thuộc dữ liệu và cách phân chia công việc giữa các luồng.

## 12. Bài tập tự luyện và gợi ý

**Bài 1.** Cho `n` bản ghi, mỗi bản ghi có bốn trường `float32` `x, y, vx, vy` không padding. Tính số byte dữ liệu logic của AoS và SoA khi bỏ qua metadata, dung lượng dự phòng và bộ nhớ cấp phát.

*Gợi ý:* Mỗi bản ghi có `4 × 4 = 16` byte, tổng đều là `16n` byte. SoA thay đổi **thứ tự** của các byte, không làm biến mất những dữ liệu bắt buộc phải lưu.

**Bài 2.** Một vòng lặp chỉ đọc `x` của mỗi bản ghi. Nếu mỗi cache line là 64 byte và bản ghi AoS dài 16 byte, một line AoS chứa bao nhiêu giá trị `x` hữu ích? Một line của mảng SoA `x[]` có bao nhiêu giá trị?

*Gợi ý:* AoS là `64 / 16 = 4` giá trị `x`; SoA là `64 / 4 = 16` giá trị `x`. Đây là phép đếm về bố trí cache line trong giả định đơn giản, **không phải phép suy ra tốc độ chạy nhanh hơn bốn lần**.

**Bài 3.** SoA có `id=[A,B,C]`, `x=[1,2,3]`, `y=[4,5,6]`. Hãy xóa `B` theo chiến lược `swap-with-last` và nêu những gì phải cập nhật nếu có map `ID → index`.

*Gợi ý:* Kết quả `id=[A,C]`, `x=[1,3]`, `y=[4,6]`; xóa `B` khỏi map và sửa `C → 1`. Các phần tử `A` không thay đổi.

**Bài 4.** Trong mã SoA, `x.push_back` và `y.push_back` thành công nhưng `vx.push_back` ném ngoại lệ. Vi phạm bất biến gì và nên xử lý ở đâu?

*Gợi ý:* Các mảng có kích thước không bằng nhau, làm hỏng quan hệ chỉ số → thực thể. API `add` phải rollback hoặc dùng cơ chế commit nhất quán; không để người dùng tự `push_back` độc lập vào từng mảng.

**Bài 5.** Một bài toán thường đọc cả `id, timestamp, name, note` cho từng bản ghi trong tập chỉ vài trăm phần tử, thỉnh thoảng chèn/xóa giữ thứ tự. Có nên bắt buộc chuyển sang SoA không?

*Gợi ý:* Chưa có căn cứ. AoS thường đơn giản hơn khi xử lý đầy đủ bản ghi và tập dữ liệu nhỏ. Cần đo các thao tác thực tế; nếu `note` rất lớn nhưng ít sử dụng, có thể thử tách trường lạnh thay vì tách tất cả.

## 13. Ghi nhớ trọng tâm

- **AoS** lưu các bản ghi liền nhau; thuận tiện xử lý một thực thể với nhiều trường và đơn giản hóa thao tác cập nhật toàn bản ghi.
- **SoA** lưu từng trường thành một mảng riêng; thường thích hợp khi quét, lọc hoặc tính toán theo lô trên một phần nhỏ các trường.
- **Cả hai đều có thể có `O(n)` thời gian cho quét và `O(n)` bộ nhớ khi số trường cố định.** Thay đổi bố trí ảnh hưởng chủ yếu đến cache locality, băng thông, SIMD, padding và chi phí điều phối.
- **Bất biến SoA:** mọi mảng trường phải cùng kích thước, cùng thứ tự thực thể và được thêm/xóa/đổi chỗ nhất quán; các chỉ mục ngoài cần được cập nhật.
- **AoSoA và hot/cold split** cho phép cân bằng việc xử lý theo khối và việc đọc từng bản ghi, nhưng phải kiểm chứng bằng benchmark.

Trước khi chọn một cấu trúc dữ liệu, hãy hỏi **chương trình thực sự truy cập những trường nào, theo thứ tự nào và với tần suất bao nhiêu**. Đáp án về bố trí dữ liệu nên được rút ra từ những vòng lặp và bất biến đó, rồi xác nhận bằng phép đo trên khối lượng công việc thực tế.
