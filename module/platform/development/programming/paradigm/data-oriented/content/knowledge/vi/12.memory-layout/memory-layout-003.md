# Array of Structures: tổ chức nhiều bản ghi theo từng đối tượng

> **Chương:** Bố trí bộ nhớ  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Hiểu Array of Structures (AoS) như một cách tổ chức dữ liệu thành dãy bản ghi, xác định khi nào nó tận dụng tốt cache và khi nào việc chỉ dùng một vài trường khiến phải tải nhiều byte không cần thiết.

Một ứng dụng mô phỏng có một triệu hạt. Mỗi hạt có tọa độ và vận tốc theo hai trục: `x`, `y`, `vx`, `vy`. Ta có thể đặt bốn giá trị của **mỗi hạt cạnh nhau**, sau đó xếp các hạt thành một dãy. Đây là ý tưởng của **Array of Structures (AoS)**.

```text
Particle 0       Particle 1       Particle 2
[x0 y0 vx0 vy0]  [x1 y1 vx1 vy1]  [x2 y2 vx2 vy2] ...
```

Khi một bước tính cần đọc **cả bốn giá trị của từng hạt**, cách bố trí này rất tự nhiên: chương trình lấy một bản ghi và xử lý ngay. Nhưng nếu một bước chỉ đọc trường `x` của **mọi hạt**, CPU phải đi qua khoảng cách giữa các trường `x`, đồng thời có thể nạp vào cache cả những byte `y`, `vx`, `vy` không sử dụng trong bước đó.

Vì vậy, AoS không phải mặc định nhanh hay chậm. Nó là một **quyết định về bố trí dữ liệu** cần được đánh giá dựa trên mẫu truy cập, kích thước bản ghi, sự căn chỉnh, tỷ lệ trường thực sự được dùng, số bản ghi và cách chúng được cập nhật.

Trong **Data-Oriented Programming (DOP)**, dữ liệu được biểu diễn bằng hợp đồng rõ ràng và quá trình xử lý được tách khỏi chi tiết mô hình. Khi cần tối ưu cache, bố trí bộ nhớ, ECS, batch hay SIMD, ta có thể lựa chọn AoS, SoA hoặc một cách kết hợp, miễn **định danh, bất biến dữ liệu và quyền sở hữu vùng nhớ** vẫn đúng. Bài học này cung cấp mô hình để đưa ra lựa chọn đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích AoS là gì và phân biệt **dãy bản ghi logic** với **mảng cấu trúc được đặt liên tiếp thật sự trong bộ nhớ**.
2. Mô tả kích thước bản ghi (*record stride*), thứ tự trường, khoảng đệm (*padding*) và căn chỉnh (*alignment*).
3. Ước lượng dung lượng và số byte có thể phải đi qua cache khi xử lý từng bản ghi hoặc quét riêng một trường.
4. So sánh AoS với **Structure of Arrays (SoA)** và **Array of Structures of Arrays (AoSoA)** theo kiểu truy cập thực tế.
5. Viết mã minh họa AoS bằng `std::vector<Particle>` trong C++ và bằng vùng `Float32Array` đan xen trong TypeScript.
6. Nhận diện vấn đề **định danh bị nhầm với chỉ số**, aliasing, iterator invalidation và false sharing khi xử lý song song.
7. Thiết kế phép đo công bằng để xác định AoS phù hợp với workload của mình, thay vì suy luận tốc độ chỉ từ cú pháp.

## 2. AoS là gì?

Một **structure** trong tên AoS là một bản ghi gồm nhiều thuộc tính có liên hệ. Một **array of structures** là tập nhiều bản ghi như vậy, được tổ chức theo **thứ tự từng bản ghi**.

Ví dụ biểu diễn một hạt:

```cpp
struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};

std::vector<Particle> particles;
```

Mỗi phần tử `particles[i]` là một hạt có đủ bốn trường. Khi dãy bản ghi được lưu liên tiếp theo kiểu C++ ở trên, bộ nhớ có thể hình dung:

```text
Địa chỉ tăng dần →
+-------------------+-------------------+-------------------+
| Particle[0]       | Particle[1]       | Particle[2]       |
| x y vx vy         | x y vx vy         | x y vx vy         |
+-------------------+-------------------+-------------------+
```

Từ đây, có hai đặc điểm:

- **Tính cục bộ trong một bản ghi:** các trường của cùng một hạt thường nằm gần nhau.
- **Bước nhảy giữa các bản ghi:** trường `x` của hạt kế tiếp cách trường `x` hiện tại một khoảng bằng **kích thước đầy đủ của một bản ghi**, kể cả khoảng đệm.

Điểm thứ hai thường quyết định tốc độ khi hệ thống chỉ quan tâm một trường.

### 2.1. AoS khác với “mỗi đối tượng là một object”

Trong mã ứng dụng, ta có thể viết:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 1, vx: 2, vy: 3 },
  { x: 4, y: 5, vx: 6, vy: 7 },
];
```

Đây là **AoS ở mức mô hình logic**: một mảng chứa các bản ghi. Tuy nhiên, một `Particle[]` của JavaScript không đảm bảo bốn số của mỗi object chiếm đúng 16 byte liên tiếp, và cũng không đảm bảo các object được đặt sát nhau về mặt vật lý. Mảng có thể giữ **tham chiếu** đến object nằm ở những nơi khác nhau trong heap; engine còn có metadata và chính sách biểu diễn riêng.

Vì vậy, khi nói đến tính cục bộ cache:

- **C++ `std::vector<Particle>`:** các phần tử `Particle` được lưu liên tiếp theo hợp đồng của `std::vector`; bố trí các trường bên trong phần tử theo ABI và quy tắc C++.
- **JavaScript `Particle[]`:** thuận tiện cho lập trình nhưng không thể mặc định có layout nhị phân AoS liên tiếp.
- **JavaScript `Float32Array` đan xen:** tạo một buffer số có **thứ tự byte và kích thước phần tử rõ ràng**, có thể biểu diễn các bản ghi AoS cố định.

Cần phân biệt **thiết kế dữ liệu** với **đảm bảo bố trí vật lý của ngôn ngữ/runtime**.

## 3. Layout một bản ghi: offset, stride và số byte

Giả sử trên một nền tảng, `float` chiếm 4 byte và cấu trúc `Particle` gồm bốn `float` liền nhau, không cần thêm padding:

| Trường | Offset so với đầu bản ghi | Kích thước |
| --- | ---: | ---: |
| `x` | 0 byte | 4 byte |
| `y` | 4 byte | 4 byte |
| `vx` | 8 byte | 4 byte |
| `vy` | 12 byte | 4 byte |
| **Tổng bản ghi** | | **16 byte** |

Biểu đồ một bản ghi:

```text
Byte offset: 0       4       8       12      16
             |-------|-------|-------|-------|
Particle:    |   x   |   y   |  vx   |  vy   |
             +-------+-------+-------+-------+
```

Nếu bản ghi bắt đầu tại địa chỉ \(B\), phần tử thứ \(i\) có địa chỉ bắt đầu:

\[
\operatorname{recordAddress}(i)=B+i\times S
\]

trong đó \(S\) là **stride giữa hai bản ghi**. Với một mảng C++ gồm các phần tử cùng kiểu, stride bằng `sizeof(Particle)`. Với ví dụ 16 byte:

\[
\operatorname{xAddress}(i)=B+16i+0
\]

\[
\operatorname{vyAddress}(i)=B+16i+12
\]

**Nhớ:** `sizeof` và offset thực cần được kiểm tra theo compiler/ABI mục tiêu. Ví dụ 16 byte phổ biến với bốn `float32` nhưng không được suy từ tên “AoS” mà không xét kiểu trường, padding và căn chỉnh.

### 3.1. Mảng AoS có tính liên tiếp thế nào?

Với một triệu bản ghi, mỗi bản ghi 16 byte:

\[
B_{\mathrm{payload}}=1\,000\,000\times16
=16\,000\,000\ \text{byte}
\]

Tức khoảng **16 MB** theo đơn vị thập phân, tương đương khoảng **15,26 MiB**.

Đó là kích thước **payload** được mô hình hóa. Dung lượng bộ nhớ tiến trình còn có overhead của container, capacity dự phòng, allocator, stack, hệ điều hành và những vùng dữ liệu khác.

Một `std::vector` có thể có `capacity > size`, nên vùng được cấp phát đủ chỗ cho nhiều phần tử hơn số đang sử dụng; không nên lấy `size × sizeof(T)` làm tổng RAM chính xác.

## 4. Padding và alignment: bản ghi không phải lúc nào cũng là tổng kích thước trường

Một cấu trúc có ba trường như sau:

```cpp
#include <cstdint>

struct Sample {
    std::uint8_t active;
    double x;
    float vx;
};
```

Trên nhiều ABI phổ biến:

```text
Offset 0:  active  (1 byte)
Offset 1–7: padding
Offset 8:  x       (8 byte)
Offset 16: vx      (4 byte)
Offset 20–23: padding cuối bản ghi

sizeof(Sample) thường là 24 byte trên ABI giả định này.
```

Nếu chỉ cộng kích thước logic các trường:

\[
1+8+4=13\ \text{byte}
\]

Nhưng 13 byte **không phải** stride thực của mảng `Sample` nếu ABI yêu cầu `double` căn chỉnh 8 byte và cấu trúc cũng được làm tròn kích thước để các phần tử liên tiếp căn chỉnh đúng.

### 4.1. Tại sao compiler thêm padding?

**Alignment** giúp mỗi trường nằm tại địa chỉ phù hợp với các yêu cầu của kiểu dữ liệu và kiến trúc. Compiler/ABI có thể chèn khoảng trống giữa trường hoặc ở cuối struct để thỏa yêu cầu căn chỉnh.

Ví dụ nếu `Sample` cần alignment 8 byte, việc cho hai phần tử trong array nằm cách nhau 24 byte sẽ giữ mỗi phần tử bắt đầu ở bội số 8.

**Không nên khẳng định mọi CPU luôn cần 8-byte alignment cho `double` hoặc mọi compiler tạo `sizeof(Sample) == 24`.** Muốn biết layout thực:

```cpp
#include <cstddef>
#include <iostream>
#include <type_traits>

struct Sample {
    unsigned char active;
    double x;
    float vx;
};

int main() {
    static_assert(std::is_standard_layout_v<Sample>);

    std::cout << "sizeof(Sample)="
              << sizeof(Sample) << "\n";
    std::cout << "alignof(Sample)="
              << alignof(Sample) << "\n";
    std::cout << "offset active="
              << offsetof(Sample, active) << "\n";
    std::cout << "offset x="
              << offsetof(Sample, x) << "\n";
    std::cout << "offset vx="
              << offsetof(Sample, vx) << "\n";
}
```

Ví dụ cần C++17 cho `std::is_standard_layout_v`. Mã không cố áp đặt kết quả offset; nó **đo kiểu trên compiler/ABI thực tế**.

### 4.2. Đổi thứ tự trường có thể giảm padding

Trên một ABI giả định, đặt các trường lớn trước:

```cpp
struct ReorderedSample {
    double x;
    float vx;
    std::uint8_t active;
};
```

Có thể tạo bố trí:

```text
Offset 0–7:   x      (8 byte)
Offset 8–11:  vx     (4 byte)
Offset 12:    active (1 byte)
Offset 13–15: padding cuối

sizeof(ReorderedSample) có thể là 16 byte.
```

So với 24 byte, 16 byte cho mỗi bản ghi có thể giảm đáng kể dung lượng khi có hàng triệu bản ghi. Nhưng đổi thứ tự trường không phải lúc nào cũng được phép: cấu trúc có thể thuộc một ABI, định dạng file hoặc giao thức nhị phân đã tồn tại.

**Quy tắc:** sắp xếp trường theo access pattern và layout thực tế khi được phép thay đổi; không phá hợp đồng bên ngoài chỉ vì muốn giảm vài byte.

### 4.3. Packed struct không phải giải pháp miễn phí

Một số compiler hỗ trợ yêu cầu đóng gói (*packing*) để giảm padding. Điều này có thể khiến thành phần nằm ở địa chỉ không căn chỉnh như cách compiler/CPU mong đợi và tạo chi phí hoặc rủi ro tương thích tùy kiến trúc.

Không nên bật packed cho mọi struct để “tiết kiệm RAM”. Cần hiểu:

- Cách compiler thực hiện các truy cập không căn chỉnh.
- Nguy cơ khi lấy địa chỉ trường rồi dùng ở nơi yêu cầu căn chỉnh.
- Hạn chế của ABI, phiên bản compiler và kiến trúc.
- Tác động đến tốc độ của workload thực tế.

Nếu cần định dạng nhị phân có kích thước cố định trên đường truyền, nên xây **bộ tuần tự hóa theo byte có schema rõ ràng** thay vì dùng layout bộ nhớ của struct như giao thức.

## 5. Cache line: AoS được nạp theo khối, không theo tên trường

Cache của CPU thường tổ chức dữ liệu theo **cache line**. Lấy giả định line 64 byte và bản ghi 16 byte được căn chỉnh thuận lợi:

```text
Một cache line 64 byte:

+----------------+----------------+----------------+----------------+
| Particle 0     | Particle 1     | Particle 2     | Particle 3     |
| x y vx vy      | x y vx vy      | x y vx vy      | x y vx vy      |
+----------------+----------------+----------------+----------------+
       16 B            16 B             16 B             16 B
```

Một line có thể chứa **bốn bản ghi**.

Giả sử vòng lặp xử lý toàn bộ các trường của mỗi hạt:

```cpp
for (auto& p : particles) {
    p.x += p.vx * dt;
    p.y += p.vy * dt;
}
```

Vòng lặp dùng cả bốn trường và đi từ bản ghi này sang bản ghi kế. Nếu dữ liệu nằm sát nhau, lần nạp một dòng có thể phục vụ nhiều phép tính. Đây là tình huống AoS có **spatial locality** tốt.

### 5.1. Khi chỉ đọc `x` của từng hạt

```cpp
float sumX = 0.0f;
for (const auto& p : particles) {
    sumX += p.x;
}
```

Mỗi bản ghi 16 byte nhưng lần này chỉ có 4 byte `x` phục vụ phép tính. Trong mô hình line 64 byte chứa bốn bản ghi, chương trình sử dụng:

\[
4\ \text{hạt}\times 4\ \text{byte x}
=16\ \text{byte hữu ích trên line 64 byte}
\]

Tỷ lệ byte hữu ích của **riêng phép quét này** là:

\[
u_{\mathrm{AoS,x}}=\frac{16}{64}=25\%.
\]

Nếu chỉ đọc `x` và `y`:

\[
u_{\mathrm{AoS,xy}}
=\frac{4\times(4+4)}{64}
=50\%.
\]

Đó là **mô hình xét payload được chứa trong cache line**, không phải một con số dự đoán trực tiếp thời gian chạy hay băng thông DRAM. Dữ liệu có thể đã nằm trong cache hoặc những trường khác có thể được dùng ngay sau đó, làm chi phí nạp được chia cho nhiều tác vụ.

### 5.2. Ranh giới cache line và căn chỉnh

Nếu vùng AoS bắt đầu giữa một dòng cache, một cụm bốn bản ghi có thể cắt qua hai dòng. Với số lượng bản ghi lớn, chi phí căn chỉnh đầu/cuối thường ít quan trọng hơn tính chất quét toàn bộ, nhưng cần xem xét khi cấu trúc quá lớn, bản ghi cắt qua dòng hoặc truy cập không đều.

**Mọi CPU không có cùng kích thước line hay chi phí cache miss.** 64 byte là giả định minh họa phổ biến, không phải định luật của C++ hoặc JavaScript.

### 5.3. Cache hit, miss và băng thông thực tế

Một lần truy cập trường `x` **không đồng nghĩa** một lần đọc 64 byte từ DRAM. Nếu dòng đã có trong L1 hoặc L2, CPU có thể nhận dữ liệu từ cache. Nếu không có, hệ thống có thể nạp dòng từ cấp cache thấp hơn hoặc từ bộ nhớ; các đường truyền còn có cơ chế prefetch và buffer.

Vì vậy, 25% là **tỷ lệ byte của dòng được thuật toán sử dụng** theo giả định. Muốn đo hiệu năng phải dùng thời gian, throughput và nếu có thể là counter phần cứng cho cache/memory traffic.

## 6. AoS thuận lợi với phép xử lý theo bản ghi

Một thuật toán thường có dạng:

```text
for each particle:
    đọc x, y, vx, vy
    tính vị trí mới
    cập nhật x, y
```

Đây là **per-record processing**: hầu hết những trường của cùng một bản ghi được dùng gần nhau về thời gian.

Các lợi ích AoS thường thấy:

1. **Tính cục bộ trong bản ghi:** các trường cần xử lý cùng nhau được đặt gần nhau.
2. **Tạo dữ liệu dễ hình dung:** một `Particle` hoặc `CustomerRow` biểu diễn một đối tượng có các trường gắn kết.
3. **Truy cập ngẫu nhiên theo chỉ số:** nếu biết vị trí `i`, một thao tác `particles[i]` đưa ta tới bản ghi chứa các trường.
4. **Dễ trao đổi với các API dùng struct:** nhiều thư viện C/C++ và giao diện hệ thống nhận con trỏ đến các bản ghi có layout xác định.
5. **Thao tác nguyên bản ghi:** chèn, di chuyển, sắp xếp hoặc sao chép một bản ghi có thể có ý nghĩa rõ ràng.
6. **Giữ dữ kiện liên quan ở gần nhau:** nếu nghiệp vụ thường xử lý tất cả trường cùng lúc, điều này phù hợp với mẫu truy cập.

Nhưng các lợi ích trên phụ thuộc bản ghi **được đặt liên tiếp thật** và số trường nóng/tổng kích thước bản ghi. Một struct lớn với hàng chục trường ít dùng có thể gây lãng phí băng thông ngay cả khi vòng lặp “xử lý từng đối tượng”.

### 6.1. Một ví dụ nghiệp vụ

Giả sử thao tác tính phí giao hàng cần cho **mỗi kiện hàng**:

```text
length, width, height, weight
```

Nếu mỗi kiện được đọc đủ bốn giá trị để tính thể tích và khối lượng quy đổi, AoS gồm bốn giá trị có thể rất hợp lý. Ngược lại, dashboard chỉ vẽ phân bố `weight` cho hàng triệu kiện có thể hưởng lợi từ một mảng riêng chứa trọng lượng.

**Đừng tối ưu theo tên domain** (kiện hàng, hạt, đơn hàng); hãy tối ưu theo **các trường thực sự được đọc trong tác vụ nóng**.

## 7. Khi AoS gặp giới hạn: quét một vài cột của hàng triệu bản ghi

Xét `N = 1_000_000` hạt, mỗi bản ghi bốn `float32`, tổng payload AoS khoảng 16 MB.

Một bước chỉ cộng `x` của tất cả hạt cần đọc có ý nghĩa **4 MB giá trị x**. Trong AoS, các giá trị `x` cách nhau 16 byte.

```text
AoS:
[x y vx vy] [x y vx vy] [x y vx vy] ...
 ^           ^           ^
 chỉ dùng x  chỉ dùng x  chỉ dùng x
```

Với dãy liên tục và giả định dữ liệu chưa được cache, các cache line chứa AoS có thể mang theo gần như **toàn bộ payload 16 MB**, mặc dù chỉ khoảng 4 MB phục vụ phép cộng này.

Nếu có một mảng `x` riêng liên tục, cache line nạp vào có thể chứa **toàn các giá trị đang được dùng**. Mô hình byte cần được cấp dữ liệu có thể giảm đáng kể.

Tuy nhiên:

- Phần cứng có thể prefetch dòng, làm độ trễ khác với kỳ vọng.
- Nếu trước/sau bước `sumX` có tác vụ dùng `y`, `vx`, `vy` khi dữ liệu vẫn ở cache, tính chung cả chuỗi tác vụ có thể khác.
- Cách tổ chức SoA có thêm luồng truy cập và đôi khi cần gather ID hoặc cập nhật đồng bộ nhiều cột.
- Hiệu quả còn phụ thuộc CPU, compiler, JIT, size of working set, cache conflict và các phép tính khác.

**Kết luận hợp lý:** AoS dễ gặp **read amplification** khi mỗi tác vụ nóng chỉ dùng một phần nhỏ của bản ghi; mức ảnh hưởng phải được đo trong toàn workload.

## 8. AoS so với SoA: cùng dữ liệu, đổi thứ tự byte

Với bốn trường `x`, `y`, `vx`, `vy`:

### 8.1. Array of Structures (AoS)

```text
+------+-----+-----+-----+------+-----+-----+-----+...
| x0   | y0  | vx0 | vy0 | x1   | y1  | vx1 | vy1 |
+------+-----+-----+-----+------+-----+-----+-----+...
  \_________Particle 0______/ \________Particle 1______/
```

### 8.2. Structure of Arrays (SoA)

```text
x:  [x0 x1 x2 x3 x4 ...]
y:  [y0 y1 y2 y3 y4 ...]
vx: [v0 v1 v2 v3 v4 ...]
vy: [w0 w1 w2 w3 w4 ...]
```

Trong SoA, mỗi trường tạo thành một mảng liên tiếp. Vòng lặp chỉ cần `x` có thể đọc một luồng liên tục không xen các trường khác.

| Tiêu chí | AoS | SoA |
| --- | --- | --- |
| Dữ liệu cùng bản ghi | Các trường đặt gần nhau | Phân bố trên các cột/mảng |
| Duyệt mọi trường của từng bản ghi | Thường thuận lợi | Nhiều luồng đọc, vẫn có thể tốt |
| Duyệt riêng một trường trên tất cả bản ghi | Có stride bằng record size | Đọc tuần tự một cột |
| Thêm bản ghi | Thêm một struct | Thêm đồng bộ vào mọi cột |
| Xóa/đổi thứ tự | Di chuyển bản ghi nguyên khối | Phải di chuyển cùng vị trí ở tất cả cột |
| Vector hóa nhiều phần tử cùng trường | Có thể cần shuffle/gather hoặc phân tích compiler | Thường dễ tổ chức thành vector liền nhau |
| Số byte payload | Phụ thuộc padding của struct | Phụ thuộc độ dài và kiểu từng mảng |
| Truy cập một bản ghi theo ID/index | Trực tiếp nếu biết vị trí | Cần đọc nhiều cột tương ứng |
| Tương thích API nhị phân theo struct | Có thể thuận lợi nếu ABI trùng khớp | Thường cần chuyển đổi |
| Quản lý bất biến dữ liệu | Một đối tượng/struct mỗi phần tử | Bất biến độ dài và ánh xạ ID của mọi cột |

**Không có bên thắng tuyệt đối.** SoA giúp khi workload tập trung vào cột; AoS có thể đơn giản và hiệu quả khi tác vụ xử lý đầy đủ từng bản ghi. Có những lựa chọn lai để giảm nhược điểm của cả hai.

### 8.3. So sánh payload thô

Với một triệu hạt và bốn `float32`:

- AoS **nếu struct 16 byte**: \(1\,000\,000\times16 = 16\) MB.
- SoA bốn cột `Float32Array`: \(4\times1\,000\,000\times4 = 16\) MB.

**Tổng payload có thể giống nhau**, nhưng thứ tự bố trí byte khác. Đổi sang SoA không có nghĩa tự động giảm lượng RAM lưu trữ tất cả trường; lợi ích thường xuất hiện ở **lượng dữ liệu phải đưa qua cache cho một phép tính cụ thể**.

Nếu AoS có padding đáng kể trong mỗi struct, SoA có thể làm giảm tổng payload. Ngược lại, SoA có thể cần metadata/capacity riêng cho mỗi mảng hoặc phải lưu thêm ánh xạ chỉ số.

## 9. C++: AoS liên tiếp bằng `std::vector<Particle>`

Ví dụ C++17 hoàn chỉnh:

```cpp
#include <cassert>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <type_traits>
#include <vector>

struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};

void advance(std::vector<Particle>& particles, float dt) {
    if (!std::isfinite(dt)) {
        throw std::invalid_argument("dt must be finite");
    }

    for (Particle& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}

int main() {
    static_assert(std::is_standard_layout_v<Particle>);
    static_assert(std::is_trivially_copyable_v<Particle>);

    std::vector<Particle> particles = {
        {0.0f, 0.0f, 2.0f, -1.0f},
        {5.0f, 3.0f, 0.5f, 1.0f},
        {8.0f, 2.0f, -2.0f, 0.0f},
    };

    std::cout << "record stride: "
              << sizeof(Particle) << " bytes\n";
    std::cout << "record alignment: "
              << alignof(Particle) << " bytes\n";

    advance(particles, 0.5f);

    assert(particles[0].x == 1.0f);
    assert(particles[0].y == -0.5f);
    assert(particles[1].x == 5.25f);
    assert(particles[1].y == 3.5f);

    // Với vector không rỗng, phần tử nằm liên tiếp.
    const Particle* first = particles.data();
    assert(&first[1] == &first[0] + 1);
}
```

Điểm cần hiểu:

- `std::vector<Particle>` đảm bảo các phần tử được lưu liên tiếp; `vector<bool>` là ngoại lệ đặc biệt nhưng không liên quan kiểu `Particle`.
- `sizeof(Particle)` cho biết stride tính bằng byte giữa hai phần tử trên nền tảng đang biên dịch.
- `std::is_standard_layout_v` và `std::is_trivially_copyable_v` mô tả các tính chất kiểu; **không tự đảm bảo số byte là 16, không có padding hoặc dữ liệu dùng được làm wire format**.
- Vòng lặp `advance` làm thay đổi chính vùng nhớ thuộc container; trong ứng dụng lớn phải xác định ai có quyền sửa container này.
- Với số thực, việc cộng/nhân có thể làm tròn hoặc tràn; ví dụ chọn số nhỏ để kiểm thử đơn giản.

### 9.1. Truy cập bản ghi và truy cập trường

```cpp
// Duyệt từng bản ghi, dùng nhiều trường:
for (auto& p : particles) {
    p.x += p.vx * 0.1f;
    p.y += p.vy * 0.1f;
}

// Duyệt một trường qua các bản ghi:
float sumX = 0.0f;
for (const auto& p : particles) {
    sumX += p.x;
}
```

Hai vòng lặp có **khác biệt về tập trường cần đọc**. Vòng thứ hai có stride giữa các `x` là `sizeof(Particle)`, không phải `sizeof(float)`.

### 9.2. Con trỏ tới phần tử có thể mất hiệu lực

```cpp
std::vector<Particle> particles;
particles.reserve(2);
particles.push_back({0, 0, 1, 1});

Particle* saved = &particles[0];

// Thêm đủ nhiều phần tử có thể khiến vector tái cấp phát.
// Khi đó saved trở thành con trỏ không còn hợp lệ.
particles.push_back({1, 1, 2, 2});
particles.push_back({2, 2, 3, 3});

// Không được dereference saved nếu reallocation đã xảy ra.
```

Ở đây `reserve(2)` bảo đảm capacity ít nhất hai phần tử. Lần `push_back` thứ ba khiến size tăng lên 3; do capacity có thể lớn hơn 2 tùy triển khai, không nên khẳng định chính xác lần thứ ba **luôn** gây reallocation trong mọi tình huống. Điểm cốt lõi: **khi vector tái cấp phát, con trỏ/tham chiếu/iterator tới phần tử cũ bị vô hiệu**.

Ngay cả khi không tái cấp phát, `erase` hoặc `insert` ở giữa có quy tắc invalidation riêng. Nếu giữ ID của entity ở nơi khác, phải kiểm tra vòng đời và ánh xạ ID → vị trí thay vì lưu con trỏ từ lâu không còn đáng tin.

## 10. TypeScript: hai cách viết giống AoS nhưng có hợp đồng bộ nhớ khác nhau

### 10.1. Mảng object: rõ nghĩa, không đảm bảo layout nhị phân

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const objects: Particle[] = [
  { x: 0, y: 1, vx: 2, vy: 3 },
  { x: 4, y: 5, vx: 6, vy: 7 },
];
```

Đây là dạng tự nhiên, dễ đọc và thuận tiện truyền object trong ứng dụng. Nhưng không nên dùng công thức `N × 16 byte` để kết luận tổng RAM của mảng này: `number`, object header, tham chiếu mảng, GC và cách lưu của engine đều có chi phí riêng.

Để chủ động bố trí các giá trị `float32` theo record stride cố định, dùng typed array.

### 10.2. Buffer đan xen theo bản ghi

```typescript
// Bốn float32 cho mỗi hạt: x, y, vx, vy.
const STRIDE = 4;

const raw = new Float32Array(3 * STRIDE);

// Hạt 0: [x=0, y=1, vx=2, vy=3]
raw.set([0, 1, 2, 3], 0);

// Hạt 1: [x=4, y=5, vx=6, vy=7]
raw.set([4, 5, 6, 7], STRIDE);

// Hạt 2: [x=8, y=9, vx=10, vy=11]
raw.set([8, 9, 10, 11], 2 * STRIDE);

const particle1X = raw[STRIDE * 1 + 0];   // 4
const particle1Vy = raw[STRIDE * 1 + 3];  // 7
```

Dữ liệu trong `Float32Array` là các phần tử số thực IEEE 754 32-bit được lưu liên tiếp. Một record gồm bốn phần tử, tức stride **4 phần tử = 16 byte**.

So với mảng object, giờ ta có layout **dễ dự đoán hơn**:

```text
float index:  0  1  2  3  |  4  5  6  7  |  8  9 10 11
meaning:      x0 y0 vx0 vy0 | x1 y1 vx1 vy1 | x2 y2 vx2 vy2
```

Tuy nhiên, `Float32Array` vẫn có object wrapper và `ArrayBuffer`; mô hình 16 byte/hạt mô tả **payload bên trong buffer**, không tính toàn bộ bộ nhớ tiến trình.

### 10.3. Truy cập từng trường trong buffer đan xen

```typescript
function integrateAoS(
  data: Float32Array,
  dt: number
): void {
  if (
    data.length % 4 !== 0 ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Dữ liệu không hợp lệ");
  }

  for (let base = 0; base < data.length; base += 4) {
    const x = data[base + 0];
    const y = data[base + 1];
    const vx = data[base + 2];
    const vy = data[base + 3];

    data[base + 0] = x + vx * dt;
    data[base + 1] = y + vy * dt;
  }
}

const example = new Float32Array([
  0, 0, 2, -1,
  5, 3, 0.5, 1,
]);

integrateAoS(example, 0.5);
console.log(Array.from(example));
// [1, -0.5, 2, -1, 5.25, 3.5, 0.5, 1]
```

Hàm cố ý cập nhật **tại chỗ**. Nó chỉ nên được gọi khi nơi gọi sở hữu vùng buffer hoặc có cơ chế đồng bộ phù hợp. `Readonly<Float32Array>` trong TypeScript **không làm phần tử buffer bất biến ở runtime**.

Hàm kiểm tra độ dài và `dt`, nhưng giả định các giá trị đầu vào đã được kiểm tra là số hữu hạn trong miền chấp nhận. Với dữ liệu lớn hoặc giá trị cực đại, phép tính có thể tràn phạm vi float32 hoặc làm tròn; production code cần bổ sung ràng buộc số học nếu đây là dữ liệu quan trọng.

## 11. Đóng gói AoS thành một kiểu có quyền sở hữu rõ

Một buffer số có thể được truyền cho nhiều hàm và bị sửa không mong muốn. Ta có thể tạo một lớp nhỏ để **giữ quyền ghi bên trong**, chỉ trả bản sao giá trị khi nơi khác muốn đọc.

Đây là ví dụ minh họa một container **append-only**, không tự quản lý ID entity, không hỗ trợ xóa hay lưu bền vững.

```typescript
type ParticleValue = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

class OwnedParticleAoS {
  private readonly buffer: Float32Array;
  private used = 0;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("capacity không hợp lệ");
    }

    this.buffer = new Float32Array(capacity * 4);
  }

  get length(): number {
    return this.used;
  }

  append(p: ParticleValue): number {
    const values = [p.x, p.y, p.vx, p.vy];

    if (!values.every(Number.isFinite)) {
      throw new RangeError("Particle phải chứa số hữu hạn");
    }
    if (this.used >= this.buffer.length / 4) {
      throw new RangeError("Không đủ dung lượng");
    }

    const index = this.used;
    const base = index * 4;
    for (let i = 0; i < 4; i++) {
      this.buffer[base + i] = values[i];
    }
    this.used++;
    return index;
  }

  read(index: number): ParticleValue {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.used
    ) {
      throw new RangeError("index không hợp lệ");
    }

    const base = index * 4;

    // Object mới: không trả reference tới buffer nội bộ.
    return {
      x: this.buffer[base + 0],
      y: this.buffer[base + 1],
      vx: this.buffer[base + 2],
      vy: this.buffer[base + 3],
    };
  }

  integrate(dt: number): void {
    if (!Number.isFinite(dt)) {
      throw new RangeError("dt phải hữu hạn");
    }

    for (let i = 0; i < this.used; i++) {
      const base = i * 4;

      const nextX =
        this.buffer[base] + this.buffer[base + 2] * dt;
      const nextY =
        this.buffer[base + 1] + this.buffer[base + 3] * dt;

      const x32 = Math.fround(nextX);
      const y32 = Math.fround(nextY);

      if (!Number.isFinite(x32) || !Number.isFinite(y32)) {
        throw new RangeError("Kết quả vượt miền float32");
      }

      this.buffer[base] = x32;
      this.buffer[base + 1] = y32;
    }
  }

  snapshot(): readonly ParticleValue[] {
    const result: ParticleValue[] = [];

    for (let i = 0; i < this.used; i++) {
      result.push(Object.freeze(this.read(i)));
    }

    return Object.freeze(result);
  }
}

const owned = new OwnedParticleAoS(2);
owned.append({ x: 0, y: 0, vx: 2, vy: -1 });
owned.append({ x: 5, y: 3, vx: 0.5, vy: 1 });

owned.integrate(0.5);
console.log(owned.read(0)); // x=1, y=-0.5, vx=2, vy=-1
console.log(owned.snapshot().length); // 2
```

Những điểm chính:

- `buffer` không được trả trực tiếp cho nơi gọi; dữ liệu số được quản lý theo quyền sở hữu của container.
- `append` viết bốn trường liên tiếp của một record.
- `read` tạo **object mới**: sửa object đó không sửa buffer.
- `snapshot` tạo các bản ghi độc lập rồi đóng băng chúng để dễ chia sẻ cho nơi chỉ cần đọc.
- `integrate` dùng mutation cục bộ trong buffer, không có I/O và không tạo một object cho mỗi phần tử ở từng vòng.

**Giới hạn quan trọng:** `integrate` không có đảm bảo *all-or-nothing* nếu một hạt ở cuối phép tính gây lỗi. Các hạt trước đó có thể đã được cập nhật. Nếu giao dịch nghiệp vụ đòi hỏi hoặc một snapshot phải hoàn tất toàn bộ mới được công bố, cần **tính vào workspace riêng, validate mọi kết quả rồi thay thế/công bố một lần**. Không được đánh đồng “buffer do một chủ sở hữu quản lý” với “mọi phép cập nhật tự động có tính nguyên tử”.

### 11.1. Index trong ví dụ không phải business ID

`append` trả vị trí hiện tại của hạt, chứ không trả ID bền vững. Vì lớp này chỉ append, vị trí vẫn còn ý nghĩa khi không xóa/sắp xếp. Nếu về sau hỗ trợ xóa, compact hoặc sắp xếp, cần bổ sung định danh và chính sách quản lý vòng đời.

Không nên dùng chỉ số buffer làm ID có thể lưu vào database hoặc phát qua API nếu các bản ghi có thể di chuyển.

## 12. Chuyển đổi AoS và SoA: không khó về nguyên tắc, nhưng có chi phí

Với hai hệ thống cần những layout khác nhau, đôi khi giải pháp tốt là **chuyển dữ liệu tại một biên**: API hoặc editor dùng object, còn vòng lặp tính toán dùng SoA. Điều đó tăng chi phí chuyển đổi nhưng có thể giảm tổng chi phí của phần xử lý nóng.

Ví dụ một tập đối tượng logic:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function toSoA(
  rows: readonly Particle[]
): ParticleSoA {
  const n = rows.length;
  const x = new Float32Array(n);
  const y = new Float32Array(n);
  const vx = new Float32Array(n);
  const vy = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    const p = rows[i];
    x[i] = p.x;
    y[i] = p.y;
    vx[i] = p.vx;
    vy[i] = p.vy;
  }

  return { x, y, vx, vy };
}

function toRows(
  columns: ParticleSoA
): Particle[] {
  const n = columns.x.length;

  if (
    columns.y.length !== n ||
    columns.vx.length !== n ||
    columns.vy.length !== n
  ) {
    throw new Error("Các cột không đồng bộ độ dài");
  }

  const result: Particle[] = [];
  for (let i = 0; i < n; i++) {
    result.push({
      x: columns.x[i],
      y: columns.y[i],
      vx: columns.vx[i],
      vy: columns.vy[i],
    });
  }
  return result;
}
```

Mã dùng `Float32Array` nên các số có thể được **làm tròn thành float32** tại bước chuyển đổi. Nó không có nghĩa mọi giá trị `number` đầu vào sẽ giữ nguyên bit-for-bit; cần kiểm tra miền và chính sách sai số.

Độ phức tạp chuyển đổi mỗi chiều là \(O(N)\) về thời gian và tạo dữ liệu mới tỷ lệ với \(N\). Nếu chỉ chạy một phép tính cực nhỏ, chi phí chuyển đổi có thể lớn hơn lợi ích. Nếu chạy hàng trăm phép tính theo cột trên cùng một tập hạt, chi phí chuyển đổi ban đầu có thể được bù lại.

### 12.1. Nguyên tắc đặt biên chuyển đổi

- **Chuyển một lần, dùng nhiều lần** cho pha tính toán lớn khi có thể.
- Không chuyển AoS ↔ SoA trong mỗi vòng lặp nhỏ.
- Không để cả hai bản tự do được sửa rồi giả định chúng luôn đồng bộ.
- Xác định nguồn sự thật (*source of truth*) và lúc nào phải cập nhật bản dẫn xuất.
- Khi thay đổi danh sách entity, phải cập nhật đồng bộ tất cả cột và ánh xạ ID.

**Tối ưu layout thường là lựa chọn nội bộ.** Không nên buộc client API trao đổi dữ liệu theo byte layout tối ưu CPU nếu người dùng cần một hợp đồng có cấu trúc khác.

## 13. AoSoA: kết hợp khả năng xử lý theo bản ghi và theo cột

**Array of Structures of Arrays (AoSoA)** chia các bản ghi thành các block nhỏ. Trong mỗi block, các phần tử cùng trường được lưu liên tiếp; các block nằm cạnh nhau.

Giả sử một block có bốn hạt:

```text
AoS:
[x0 y0 vx0 vy0] [x1 y1 vx1 vy1] [x2 y2 vx2 vy2] [x3 y3 vx3 vy3]

SoA:
[x0 x1 x2 x3 ...]
[y0 y1 y2 y3 ...]
[vx0 vx1 vx2 vx3 ...]
[vy0 vy1 vy2 vy3 ...]

AoSoA, một block 4 hạt:
[x0 x1 x2 x3] [y0 y1 y2 y3] [vx0 vx1 vx2 vx3] [vy0 vy1 vy2 vy3]
                    rồi tới block 4 hạt kế tiếp
```

AoSoA có thể:

- Tăng tính liên tiếp cho **một trường trên vài phần tử** trong block.
- Cho phép một block vừa có toàn bộ những trường cần cho vài phần tử.
- Tạo ranh giới tự nhiên cho batch hoặc SIMD width phù hợp.
- Giữ working set mỗi block có kích thước tương đối kiểm soát được.

Nhưng AoSoA cũng thêm công thức ánh xạ chỉ số. Nếu block size là \(B\) và mỗi record có \(F\) trường, vị trí của phần tử thứ \(i\), trường thứ \(f\), có thể tính:

\[
b=\left\lfloor\frac{i}{B}\right\rfloor,\qquad
r=i\bmod B
\]

\[
\operatorname{index}(i,f)=b(BF)+fB+r
\]

Giả sử các block đầy đủ và được lưu lần lượt. Block cuối có thể chưa đầy, cần **padding hoặc cách xử lý phần dư**. Việc chọn \(B\) phải căn cứ số liệu và yêu cầu thuật toán; không phải cứ \(B\) bằng chiều rộng SIMD danh nghĩa là tối ưu.

### 13.1. AoSoA có luôn nhanh hơn cả AoS và SoA?

Không. Nó có thể giúp một số phép toán nhưng cũng làm mã phức tạp hơn, tăng chi phí lấy một bản ghi theo ID và gây các khoảng đệm ở block cuối. Nếu workload chỉ quét một trường trên toàn bộ tập, SoA thuần có thể tốt hơn. Nếu xử lý đầy đủ từng bản ghi, AoS thuần có thể đủ nhanh và đơn giản hơn.

**AoSoA là phương án đo thử**, không phải một công thức thay thế mọi layout khác.

## 14. SIMD: AoS có thể yêu cầu tách trường khỏi bản ghi

**SIMD (Single Instruction, Multiple Data)** cho phép một lệnh xử lý nhiều phần tử dữ liệu cùng lúc, khi compiler/runtime và ISA hỗ trợ.

Giả sử muốn cộng 8 giá trị `x` của 8 hạt:

- **SoA:** `x0, x1, ..., x7` nằm liên tiếp, thuận lợi để nạp một vector dữ liệu cùng kiểu.
- **AoS:** `x0`, `x1`, ... cách nhau bằng stride đầy đủ của bản ghi; có thể cần gather, shuffle hoặc thao tác nạp/tách tùy CPU, compiler và thuật toán.
- **AoSoA:** các giá trị `x` của một block nằm liền nhau, có thể phù hợp một nhóm vector.

Tuy nhiên không nên phát biểu “AoS không thể SIMD”. Compiler có thể vector hóa AoS trong nhiều tình huống, đặc biệt khi truy cập đều, cấu trúc nhỏ, không có aliasing khó xác định hoặc có khả năng chuyển đổi dữ liệu hiệu quả. Một số hệ thống hỗ trợ gather/scatter và lệnh vector cho dữ liệu không liên tiếp.

Tương tự, có `Float32Array` hoặc SoA **không đồng nghĩa JavaScript tự động dùng lệnh SIMD**. Cần dựa vào profiling, khả năng của compiler/JIT hoặc những API/vector library thích hợp.

### 14.1. Các cản trở ngoài layout

Ngay cả với SoA, vector hóa có thể bị hạn chế bởi:

- Phụ thuộc giữa vòng lặp, nhất là ghi vào vị trí sẽ được đọc ở lượt tiếp theo.
- Nhánh nghiệp vụ khác nhau trên mỗi phần tử.
- Aliasing khiến compiler không chứng minh được hai mảng độc lập.
- Độ dài tập dữ liệu nhỏ hoặc chia lô quá vụn.
- Yêu cầu số học chính xác hoặc thứ tự cộng số thực không được thay đổi.
- Băng thông đã bão hòa khiến tăng số phép toán mỗi lệnh không mang nhiều lợi ích.

AoS/SoA/AoSoA chỉ là một phần trong toàn bộ quyết định tối ưu.

## 15. ID, sắp xếp và xóa: vị trí AoS không phải định danh

Mảng AoS khiến việc truy cập `particles[i]` đơn giản. Nhưng **`i` là vị trí hiện tại**, không nhất thiết là định danh ổn định của hạt hay đơn hàng.

Giả sử:

```text
index 0 → entity E-10
index 1 → entity E-20
index 2 → entity E-30
```

Xóa entity ở index 1 bằng **swap-and-pop**:

```text
Trước:
  [E-10, E-20, E-30]

Đưa E-30 vào vị trí 1 rồi bỏ phần tử cuối:
  [E-10, E-30]
```

Entity `E-30` vẫn là cùng một thực thể, nhưng index của nó đổi từ 2 sang 1. Một hệ thống lưu `index = 2` làm ID sẽ trỏ sai hoặc vượt miền.

### 15.1. Cách biểu diễn an toàn hơn

Tách hai khái niệm:

```text
Entity ID / handle: E-30
Dense position:     1

mapping[E-30] = 1
particles[1]  = dữ liệu E-30
```

Khi xóa hoặc sắp xếp, cập nhật ánh xạ ID → vị trí. Nếu ID nội bộ có thể được tái sử dụng, dùng **generation/version** trong handle để phát hiện tham chiếu cũ.

### 15.2. Không lấy địa chỉ bộ nhớ làm ID bền vững

Con trỏ đến `Particle` trong `std::vector` có thể mất hiệu lực sau khi vector tăng capacity. Ngay cả khi địa chỉ hiện tại ổn định, nó không có ý nghĩa khi serialize qua mạng, qua tiến trình, qua lần khởi động mới hoặc qua cơ chế cấp phát khác.

Trong API dữ liệu, ID nghiệp vụ như `orderId` cần có hợp đồng **phạm vi và vòng đời** riêng, không dựa vào offset trong AoS.

## 16. AoS trong ECS: truy cập nhóm component và lựa chọn archetype

Trong **Entity–Component–System (ECS)**, không phải thực thể nào cũng có cùng tập component. Có entity có `Position`, `Velocity`, `Health`; có entity chỉ có `Position`.

Nếu lưu mọi thuộc tính của mọi entity vào một struct khổng lồ, có thể phải dành bộ nhớ cho các component không tồn tại và kiểm tra nhiều nhánh mỗi frame. Nhưng điều đó **không có nghĩa AoS vô dụng trong ECS**.

Có ít nhất ba cách kết hợp:

1. **AoS theo từng archetype/chunk:** những entity có cùng bộ component được nhóm chung; các trường cần dùng cùng nhau có thể được đóng gói theo bản ghi.
2. **SoA theo component trong chunk:** nhóm entity có cùng archetype nhưng mỗi cột component nằm liên tiếp; phù hợp cho system duyệt một vài component.
3. **Layout lai:** một số component nóng gắn vào phần AoS nhỏ, còn dữ liệu ít dùng nằm ngoài hoặc ở SoA.

Một system `MovementSystem` dùng `Position + Velocity` có thể thích hợp với AoS gồm bốn số `x,y,vx,vy` nếu hầu hết phép tính cần cả bốn. Nhưng một `RenderSystem` chỉ đọc `x,y` có thể phải nạp thêm vận tốc không dùng nếu tất cả nằm trong cùng struct.

### 16.1. Không ghép hai mảng AoS theo index khi entity khác nhau

```text
Position records:
index 0 → E-1
index 1 → E-2
index 2 → E-5

Velocity records:
index 0 → E-2
index 1 → E-5
```

`Position[0]` và `Velocity[0]` **không thuộc cùng entity**. Muốn join phải dùng ID hoặc một hợp đồng chung của archetype/chunk đảm bảo các hàng tương ứng cùng entity.

AoS giải quyết **cách nhóm trường trong một record**; nó không tự giải quyết **cách join các tập component**.

## 17. Trường nóng và trường lạnh: tránh bản ghi quá lớn

Một bản ghi nghiệp vụ có thể chứa:

```text
Entity:
  positionX, positionY, velocityX, velocityY
  displayName, description, icon, metadata
  lastAuditTime, debugFlags, history, ...
```

Nếu vòng lặp vật lý chỉ cần bốn số đầu, đặt toàn bộ thông tin mô tả và metadata vào mỗi phần tử có thể khiến stride rất lớn.

Một chiến lược là **hot/cold splitting**:

```text
Hot AoS (dùng mỗi frame):
  [x y vx vy] [x y vx vy] ...

Cold data (ít đọc):
  entityId → name, description, audit, ...
```

Ta vẫn giữ **AoS cho nhóm trường nóng** nhưng tách trường lạnh sang vùng khác. Nhờ đó một vòng quét vật lý không phải bước qua những byte không liên quan.

### 17.1. Khi nào gắn trường vào record, khi nào dùng tham chiếu?

Đặt trường trực tiếp trong struct có thể tăng stride nhưng giúp truy cập cục bộ nếu trường thường được dùng cùng bản ghi. Đặt dữ liệu lớn ở vùng khác giảm kích thước struct nóng, nhưng nếu thường xuyên truy cập nó, ta phải trả chi phí truy cập gián tiếp.

Ví dụ:

```cpp
struct HotParticle {
    float x, y, vx, vy;
    std::uint32_t metadataId;
};

// Dữ liệu lạnh được quản lý ở vùng khác theo metadataId.
```

Cấu trúc trên không đảm bảo `sizeof(HotParticle) == 20`: còn phụ thuộc alignment và padding. Cần kiểm tra `sizeof`, `alignof`, layout và mẫu truy cập thực.

**Câu hỏi quyết định:** dữ liệu lạnh có được truy cập trong chính vòng lặp nóng hay không? Nếu có, tách ra có thể tạo pointer chasing và làm chậm. Nếu hiếm khi đọc, tách ra thường đáng cân nhắc.

## 18. Xử lý song song: chia vùng AoS và false sharing

Với một mảng AoS liên tiếp, có thể chia dải index cho nhiều worker:

```text
Worker 0: records [0, 1000)
Worker 1: records [1000, 2000)
Worker 2: records [2000, 3000)
```

Mục tiêu là mỗi worker **chỉ ghi vào những bản ghi thuộc vùng nó sở hữu**. Nhưng còn một rủi ro phần cứng: **false sharing**.

### 18.1. Hai record khác nhau có thể nằm trong cùng cache line

Nếu mỗi `Particle` 16 byte và cache line 64 byte:

```text
Một line:
+-----------+-----------+-----------+-----------+
| Particle0 | Particle1 | Particle2 | Particle3 |
+-----------+-----------+-----------+-----------+

Worker A ghi Particle1
Worker B ghi Particle2
```

Hai worker ghi hai bản ghi khác nhau nên không nhất thiết có data race trên cùng biến, nhưng có thể cùng tranh **quyền ghi một cache line**. Coherence traffic có thể khiến hiệu năng giảm.

Trong chương trình song song, hai vấn đề cần tách:

- **Tính đúng đắn / data race:** worker có cùng sửa một ô dữ liệu hoặc có phụ thuộc chưa đồng bộ không?
- **False sharing:** worker sửa ô khác nhau nhưng cùng vùng coherence, gây chi phí hiệu năng.

Giải quyết data race bằng đúng ownership/đồng bộ **không tự loại bỏ false sharing**.

### 18.2. Chia dải phù hợp ranh giới và phân vùng công việc

Nếu dữ liệu bắt đầu căn chỉnh theo dòng và bản ghi 16 byte, mỗi line chứa 4 bản ghi. Việc phân vùng theo bội số 4 record có thể giảm nguy cơ hai worker ghi cùng line ở ranh giới.

Nhưng nếu base address không được căn chỉnh 64 byte, ranh giới chia theo 4 record chưa chắc trùng ranh giới cache line. Cũng có thể các trường nóng ở AoS có stride khác hoặc cache line thực tế khác 64 byte.

Các chiến lược cần đo:

- Chia **chunk đủ lớn**, giảm số điểm ranh giới giữa worker.
- Đảm bảo mỗi worker có quyền ghi độc quyền trong pha xử lý.
- Dùng buffer riêng cho mỗi worker rồi gộp/commit theo pha.
- Căn chỉnh/padding khi chứng minh được tác động của false sharing đáng kể.
- Hạn chế chia một cache line cho nhiều luồng ghi thường xuyên.

Padding mỗi record lên 64 byte có thể loại bỏ một số false sharing nhưng tăng payload của một hạt bốn float từ 16 lên tới 64 byte. Đây là một **đánh đổi rất lớn về locality và RAM**; thường nên thử chia chunk theo line trước khi padding toàn bộ record.

### 18.3. An toàn đồng thời không đến từ AoS

AoS, SoA và AoSoA đều không tự tạo đồng bộ. Nếu một worker thêm/xóa bản ghi trong khi worker khác quét vector, việc tái cấp phát hoặc thay đổi thứ tự có thể làm dữ liệu hoặc iterator không còn hợp lệ.

Một mô hình rõ ràng:

```mermaid
flowchart LR
    A["Snapshot / danh sách entity trước pha"] --> B["Chia chunk + cấp quyền ghi"]
    B --> C["Các worker xử lý vùng riêng"]
    C --> D["Điểm đồng bộ"]
    D --> E["Áp dụng thêm/xóa, compact hoặc công bố kết quả"]
```

Nếu giao diện module công bố snapshot bất biến, có thể cho nhiều bên đọc trong khi một vùng làm việc riêng được cập nhật rồi công bố phiên bản mới. Nguyên tắc này cho phép mutation hiệu quả trong nội bộ mà vẫn giữ hợp đồng ổn định bên ngoài.

## 19. Bố trí nhị phân trong RAM không phải hợp đồng file hoặc API

Một lỗi thường gặp là coi layout C++ của `struct Particle` là một giao thức truyền dữ liệu cố định:

```cpp
// Không nên coi cách này là wire format portable:
file.write(
    reinterpret_cast<const char*>(&particle),
    sizeof(particle)
);
```

Đoạn mã có thể dùng cho một số tình huống rất kiểm soát được, nhưng **không tự bảo đảm tính portable** giữa compiler, ABI, kiến trúc hoặc phiên bản schema. Những điều cần xét:

- Kích thước của các kiểu số, endianness và cách biểu diễn dấu phẩy động.
- Padding giữa các trường và padding cuối struct.
- Phiên bản schema và trường mới.
- Dữ liệu con trỏ/tham chiếu nếu struct chứa những thành phần không thể serialize trực tiếp.
- Kiểm tra tính toàn vẹn, kích thước và giới hạn khi đọc dữ liệu từ nguồn không tin cậy.

### 19.1. Serialization nên là phép biến đổi có hợp đồng riêng

Ở biên API, một hạt có thể được xuất thành JSON:

```json
{
  "x": 1.5,
  "y": 2.25,
  "velocity": {
    "x": 0.1,
    "y": -0.4
  }
}
```

Đây là một hình dạng trao đổi **được thiết kế cho người nhận**, không bắt buộc giống 16 byte nhị phân bên trong AoS.

Nếu cần giao thức nhị phân, nên quy định:

- Thứ tự trường.
- Kích thước và định dạng số.
- Thứ tự byte.
- Quy tắc căn chỉnh/padding nếu có.
- Schema version và khả năng tiến hóa.
- Cách xác định số bản ghi và giới hạn độ dài.
- Cách validate trước khi đưa byte vào miền dữ liệu.

Có thể dùng `DataView` trong JavaScript để đọc/ghi `float32` tại offset byte với endian được chọn rõ:

```typescript
const bytes = new ArrayBuffer(16);
const view = new DataView(bytes);

// littleEndian = true là lựa chọn của định dạng minh họa.
view.setFloat32(0, 1.5, true);
view.setFloat32(4, 2.25, true);
view.setFloat32(8, 0.1, true);
view.setFloat32(12, -0.4, true);

const x = view.getFloat32(0, true);
console.log(x); // 1.5
```

Đây là ví dụ serialize một record 16 byte, không phải một giao thức production đã hoàn chỉnh. API dữ liệu thực còn cần quản lý phiên bản và ràng buộc đầu vào.

## 20. Mô hình chi phí: khi nào sự khác biệt có thể đáng kể?

Xét ba tác vụ trên một triệu bản ghi bốn `float32`:

| Tác vụ | Byte dữ liệu thực sự cần từ mỗi record | AoS 16 B/record: tải theo layout | SoA: các cột cần đọc |
| --- | ---: | --- | --- |
| Cộng `x` | 4 byte | Có thể quét gần 16 MB payload AoS | Khoảng 4 MB cột `x` |
| Vẽ điểm `x,y` | 8 byte | Có thể quét gần 16 MB payload AoS | Khoảng 8 MB cột `x,y` |
| Cập nhật `x,y` bằng `vx,vy` | 16 byte | Dùng các trường thuộc 16 MB AoS | Đọc/ghi trên bốn cột tổng payload 16 MB |

Những con số là **mô hình dữ liệu chứa trong các dòng cần chạm**, không phải lưu lượng DRAM được đo trực tiếp. Việc ghi có thể tạo thêm lưu lượng do write-back, write-allocate hoặc coherence; cache hit và reuse có thể thay đổi tổng lưu lượng ở mỗi cấp.

### 20.1. AoS có thể nhanh hơn trong những bài toán nào?

Khi mọi bản ghi cần đọc nhiều trường cùng nhau, cấu trúc nhỏ và các trường nóng được đặt cạnh nhau, AoS có thể:

- Giảm số vùng/cột phải quản lý.
- Giúp hoàn thành công việc trên một record trước khi chuyển record tiếp theo.
- Tránh một số thao tác ghép cột hoặc tra index.
- Hạn chế chuyển đổi dữ liệu giữa các biểu diễn.
- Đơn giản hóa code và invariant của bản ghi.

AoS cũng có thể tốt cho dữ liệu ít phần tử, khi mọi phương án đều nằm trong cache và chi phí mã phức tạp vượt lợi ích tối ưu.

### 20.2. SoA có thể nhanh hơn trong những bài toán nào?

Khi phép tính nóng dùng một hoặc vài trường trên tập lớn, SoA có thể:

- Tăng tỷ lệ byte được dùng trong mỗi cache line.
- Giảm việc nạp trường lạnh.
- Tạo luồng nạp liên tiếp cho compiler/hardware prefetch.
- Dễ tổ chức SIMD cho nhiều giá trị cùng kiểu.

Nhưng nếu mỗi frame cần đổi SoA về AoS để giao việc khác, hoặc phải join nhiều tập ID với thứ tự khác nhau, chi phí chuyển đổi và lookup có thể giảm lợi ích.

### 20.3. Độ phức tạp thời gian không thay cho mô hình byte

Hai phép quét đều có \(O(N)\), nhưng hệ số và kiểu truy cập khác nhau. Để dự đoán hiệu năng, cần thêm:

- Kích thước và stride của một record.
- Số trường nóng và cách chúng được phân bố.
- Working set và khả năng cache giữ các dòng.
- Tính tuần tự, số nhánh, truy cập gián tiếp và mức song song của các yêu cầu nhớ.
- Số byte ghi và chính sách coherence.
- Thời gian chuyển đổi layout, cấp phát và quản lý vòng đời dữ liệu.

Một phép tính chỉ đọc 4 byte nhưng cần đi qua 16 byte/record có thể bị hạn chế bởi bandwidth; một phép tính khác truy cập con trỏ chuỗi dài có thể bị hạn chế bởi **latency**. Không nên dùng một mô hình duy nhất cho mọi trường hợp.

## 21. Benchmark AoS/SoA: so công việc giống nhau

Để so layout, phải giữ **cùng dữ liệu và cùng phép toán**. Ví dụ muốn tính tổng tọa độ `x` của tất cả hạt, ta có thể tạo hai biểu diễn typed array với cùng các giá trị `x`.

```typescript
const N = 200_000;

// AoS interleaved: [x, y, vx, vy] cho mỗi hạt.
const aos = new Float32Array(N * 4);

// SoA: chỉ tạo cột x để minh họa phép quét x.
const soaX = new Float32Array(N);

for (let i = 0; i < N; i++) {
  const x = i % 100;
  aos[i * 4 + 0] = x;
  aos[i * 4 + 1] = i % 7;
  aos[i * 4 + 2] = 1;
  aos[i * 4 + 3] = -1;
  soaX[i] = x;
}

function sumXAoS(): number {
  let sum = 0;
  for (let i = 0; i < N; i++) {
    sum += aos[i * 4 + 0];
  }
  return sum;
}

function sumXSoA(): number {
  let sum = 0;
  for (let i = 0; i < N; i++) {
    sum += soaX[i];
  }
  return sum;
}

console.log(sumXAoS() === sumXSoA()); // true với dữ liệu nguyên nhỏ
```

Ở đây hai hàm thực hiện cùng số phép cộng với cùng trình tự giá trị `x`. Điều này giúp so **mẫu truy cập**. Tuy nhiên SoA chỉ lưu cột x trong ví dụ, còn AoS lưu đủ bốn cột. Trong một hệ thống SoA đầy đủ, các cột khác vẫn được lưu, nhưng phép đo quét x chỉ cần đụng đến cột `x`.

### 21.1. Đo thời gian nhiều lượt

```typescript
function measure(
  label: string,
  fn: () => number,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new Error("repetitions không hợp lệ");
  }

  // Warm-up sơ bộ, không đủ thay cho benchmark nghiêm ngặt.
  let checksum = fn();
  checksum += fn();

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    checksum += fn();
  }
  const elapsed = performance.now() - start;

  console.log({
    label,
    milliseconds: elapsed,
    checksum,
  });
}

measure("AoS: sum x", sumXAoS, 30);
measure("SoA: sum x", sumXSoA, 30);
```

Đoạn mã dùng `performance.now()` trong môi trường hỗ trợ API này. Kết quả là **thời gian quan sát được của môi trường cụ thể**, không phải bằng chứng rằng AoS luôn chậm hoặc SoA luôn nhanh.

### 21.2. Các bẫy benchmark

- **Warm-up/JIT:** JavaScript engine có thể tối ưu lại code trong quá trình chạy; vài lượt warm-up không bảo đảm ổn định.
- **Cache nóng/lạnh:** chạy AoS trước có thể làm thay đổi trạng thái cache cho lần đo SoA; cần đảo thứ tự và lấy nhiều mẫu.
- **Khác khối lượng công việc:** so phép cập nhật cả bốn trường với phép đọc chỉ x sẽ không công bằng.
- **Khác kiểu dữ liệu:** `Particle[]` và `Float32Array` có nhiều khác biệt ngoài layout; nên tách tác động của representation và thuật toán.
- **Chi phí chuyển đổi:** nếu hệ thống thật phải chuyển AoS sang SoA mỗi lần chạy, benchmark cũng cần tính thời gian đó.
- **Compiler tối ưu bỏ công việc:** kết quả phải được sử dụng/kiểm tra, không đo một vòng lặp mà runtime có thể bỏ đi.
- **Mẫu truy cập giả:** dữ liệu thực có thể được lọc, tra ID ngẫu nhiên hoặc cập nhật một phần, khác với quét tuần tự.
- **Sai số float:** đổi thứ tự cộng có thể thay đổi kết quả; xác nhận tiêu chí sai số hoặc dùng dữ liệu phù hợp.
- **Tài nguyên:** theo dõi GC, bộ nhớ đỉnh, băng thông, số luồng và tác vụ nền.

### 21.3. Thiết kế bộ phép đo đầy đủ hơn

| Kịch bản | Tác vụ | Điều muốn biết |
| --- | --- | --- |
| A | Đọc `x` của mọi hạt | SoA có giảm chi phí quét một cột không? |
| B | Cập nhật `x,y` bằng `vx,vy` | AoS và SoA khác nhau thế nào khi tất cả trường nóng? |
| C | Truy cập ngẫu nhiên 1% hạt qua ID | Lookup/index ảnh hưởng nhiều hơn layout không? |
| D | Thêm/xóa và compact liên tục | Chi phí quản lý các cột, bản ghi và ID |
| E | Chuyển DTO object ↔ layout tính toán | Chi phí chuyển đổi so với phần tính nóng |
| F | Xử lý song song trên chunk | Có false sharing hoặc mất cân bằng tải không? |
| G | Tăng \(N\) từ nhỏ tới lớn hơn cache | Điểm chuyển từ cache-bound sang memory-bound |

Một benchmark tốt cần **kiểm tra tính đúng đắn của kết quả** trước khi so thời gian.

## 22. Kiểm thử bất biến khi dùng AoS

Layout tối ưu nhưng map ID sai, cập nhật nhầm hạt hoặc làm mất giá trị không phải là tối ưu có ích.

### 22.1. Kiểm thử thứ tự trường và stride

Với `Float32Array` đan xen:

```typescript
const data = new Float32Array([
  1, 2, 3, 4,
  5, 6, 7, 8,
]);

const getParticle = (index: number) => {
  const base = index * 4;
  return {
    x: data[base],
    y: data[base + 1],
    vx: data[base + 2],
    vy: data[base + 3],
  };
};

console.log(getParticle(0));
// { x: 1, y: 2, vx: 3, vy: 4 }

console.log(getParticle(1));
// { x: 5, y: 6, vx: 7, vy: 8 }
```

Kiểm thử cần bắt nhầm offset, nhầm stride và lẫn dữ liệu hai bản ghi.

### 22.2. Kiểm thử cùng kết quả AoS và SoA

Nếu cả hai phép cập nhật đều dùng cùng `dt`, cùng quy tắc làm tròn và cùng thứ tự thao tác cho từng hạt, có thể so kết quả:

```typescript
function advanceSoA(
  x: Float32Array,
  y: Float32Array,
  vx: Float32Array,
  vy: Float32Array,
  dt: number
): void {
  const n = x.length;
  if (
    y.length !== n ||
    vx.length !== n ||
    vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Dữ liệu không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}

const row = new Float32Array([0, 1, 2, 3]);
const colX = new Float32Array([0]);
const colY = new Float32Array([1]);
const colVx = new Float32Array([2]);
const colVy = new Float32Array([3]);

integrateAoS(row, 0.5);
advanceSoA(colX, colY, colVx, colVy, 0.5);

console.assert(row[0] === colX[0]);
console.assert(row[1] === colY[0]);
```

Đây là phép so một hạt để minh họa, không phải bộ test đầy đủ. Với xử lý nhiều hạt và các công thức dùng phép cộng giảm dần, quy tắc số thực có thể gây khác biệt khi compiler vector hóa hoặc đổi thứ tự; cần tiêu chí chấp nhận được định nghĩa rõ.

### 22.3. Kiểm thử riêng các bất biến khác

- **Độ dài:** buffer AoS phải có số phần tử chia hết cho số trường trong một record, trừ khi có header/cấu trúc khác theo hợp đồng.
- **Miền dữ liệu:** mỗi trường số thuộc miền chấp nhận, không có giá trị không hữu hạn ngoài chính sách.
- **ID:** thêm/xóa/sắp xếp không làm mất hoặc nhân đôi ID; map ID → index được cập nhật đúng.
- **Đồng bộ giữa cột:** nếu chuyển sang SoA, mọi cột có cùng số entity và cùng thứ tự entity.
- **Ownership:** snapshot đã công bố không bị sửa ngầm khi workspace tính toán thay đổi.
- **Serialization:** byte xuất qua API không chứa padding hoặc dữ liệu nội bộ ngoài schema.
- **Bảo toàn ý nghĩa:** tối ưu layout không thay đổi quy tắc nghiệp vụ, đơn vị số hoặc hành vi của các phép tính.

## 23. Các ngộ nhận thường gặp

**“Mảng object trong JavaScript chắc chắn là AoS liên tiếp 16 byte.”** Không. Nó là dãy bản ghi về mặt logic; engine có thể lưu object và tham chiếu khác với packed struct.

**“AoS luôn nhanh hơn SoA vì mỗi object nằm cạnh nhau.”** Không. AoS thường tốt khi nhiều trường của từng record được dùng cùng nhau; nếu quét riêng một trường, stride lớn có thể gây tải dữ liệu thừa.

**“SoA luôn nhanh hơn AoS vì SIMD.”** Không. SIMD còn phụ thuộc compiler, phụ thuộc dữ liệu, layout thật, nhánh và băng thông. Với tác vụ xử lý đủ mọi trường, AoS có thể phù hợp hoặc nhanh hơn.

**“`sizeof(struct)` luôn bằng tổng kích thước các trường.”** Không. Alignment và padding có thể làm record stride lớn hơn.

**“Dùng `#pragma pack` là tối ưu tự động.”** Không. Truy cập không căn chỉnh và tương thích ABI cần được đánh giá.

**“Bốn `float32` thì mỗi cache line luôn chứa đúng bốn record.”** Chỉ theo mô hình line 64 byte, struct 16 byte, vùng được căn chỉnh thuận lợi và không có yếu tố khác.

**“Đổi sang SoA chắc chắn giảm tổng RAM bốn lần.”** Không. Nếu vẫn lưu đủ bốn trường float32, tổng payload có thể bằng nhau; lợi ích thường là giảm byte cần đọc cho phép toán chỉ dùng một vài cột.

**“Chỉ số array là ID entity.”** Không. Sắp xếp, xóa, compact và tái cấp phát có thể làm index hoặc địa chỉ thay đổi.

**“Một buffer mutable do lớp sở hữu thì mọi lần cập nhật đều atomic.”** Không. Nếu cập nhật từng record rồi gặp lỗi giữa chừng, trạng thái có thể mới một phần. Cần workspace và cơ chế commit rõ ràng nếu yêu cầu all-or-nothing.

**“Hai worker ghi hai record khác nhau thì chắc chắn không chia sẻ cache line.”** Không. Nhiều record có thể nằm trong cùng line, tạo false sharing dù không ghi đúng cùng biến.

**“Dạng struct trong RAM có thể gửi nguyên bytes qua mạng.”** Không thể mặc định. Padding, endian, schema version và hợp đồng bảo mật có thể không phù hợp.

**“Benchmark chỉ cần chạy một lần và nhìn thời gian.”** Không. Phải kiểm tra kết quả, kích thước working set, JIT/warm-up, nhiễu và các chi phí chuyển đổi/layout thực tế.

## 24. Checklist khi chọn AoS

| Nhóm câu hỏi | Nội dung cần xác nhận |
| --- | --- |
| **Mẫu truy cập** | Tác vụ nóng thường dùng tất cả trường của một record hay một trường của mọi record? |
| **Bố trí vật lý** | AoS là packed struct/vector thật hay chỉ là danh sách tham chiếu tới object? |
| **Kích thước** | `sizeof` và alignment thực bao nhiêu? Có padding lớn không? |
| **Cache** | Bao nhiêu byte trong mỗi line được dùng? Có working set lớn và stride đáng chú ý? |
| **Số lượng** | Dữ liệu gồm bao nhiêu record và có vừa cache không? |
| **Cập nhật** | Có append/delete/sort/compact? Index hoặc con trỏ bị ảnh hưởng thế nào? |
| **Định danh** | ID entity có độc lập với vị trí trong mảng và có generation khi tái sử dụng slot không? |
| **Vòng lặp** | Có cần SIMD, xử lý theo batch hay join nhiều tập component? |
| **Đồng thời** | Ai có quyền ghi? Có data race, false sharing hay thay đổi container giữa khi đọc? |
| **Biên dữ liệu** | Dữ liệu được chuyển đổi sang API/DTO theo hợp đồng riêng hay lộ layout nội bộ? |
| **Độ chính xác** | Dùng float32 có làm tròn/tràn sai ràng buộc nghiệp vụ không? |
| **Benchmark** | Có so cùng công việc, cùng kết quả và đo cả chi phí chuyển đổi/cấp phát không? |

Checklist giúp đánh giá AoS theo ngữ cảnh, không bắt mọi bài toán nhỏ phải tối ưu ở cấp byte. Với một vài trăm bản ghi hoặc một tác vụ hiếm khi chạy, kiểu dữ liệu dễ hiểu và ít lỗi có thể đáng giá hơn một layout phức tạp.

## 25. Bài tập thực hành

### Bài tập 1: Tính stride và offset

Một kiểu dữ liệu được bảo đảm có đúng bốn `float32` theo thứ tự `x,y,vx,vy`, không padding, stride 16 byte.

**Yêu cầu:** Xác định offset của `vx` và địa chỉ tương đối của `x` thuộc bản ghi thứ 25 (đánh số từ 0).

**Gợi ý:** `vx` ở offset 8 byte; `x` của bản ghi thứ 25 ở offset `25 × 16 = 400` byte so với đầu buffer.

### Bài tập 2: Cache line utilisation

Giả định cache line 64 byte và AoS 16 byte/record, dữ liệu được căn chỉnh thuận lợi.

**Yêu cầu:** Tính tỷ lệ byte hữu ích nếu một bước chỉ đọc `x`, nếu đọc `x,y` và nếu đọc cả bốn trường. Giải thích vì sao các tỷ lệ này không phải tỷ lệ cache hit thực đo.

**Gợi ý:** Lần lượt 25%, 50% và 100% theo mô hình byte payload. Cache hit còn phụ thuộc dữ liệu đã được nạp, cách truy cập và các cấp cache.

### Bài tập 3: Padding

Một struct gồm `uint8_t active`, `double x`, `float vx`. Trên ABI giả định, `double` căn chỉnh 8 byte, `float` căn chỉnh 4 byte, struct căn chỉnh tối đa 8 byte.

**Yêu cầu:** Vẽ offset từng trường, tính size khi đặt `active` trước và khi đặt `double` trước. Nêu vì sao cần kiểm tra `sizeof` trên nền tảng thật.

**Gợi ý:** Bố trí ban đầu có thể tốn 24 byte, đặt `double` trước có thể xuống 16 byte. Chỉ kết luận theo giả định ABI đã cho.

### Bài tập 4: Viết vòng lặp TypeScript trên AoS đan xen

Cho buffer:

```typescript
const data = new Float32Array([
  1, 2, 3, 4,
  5, 6, 7, 8,
  9, 10, 11, 12,
]);
```

**Yêu cầu:** Viết hàm trả tổng `x` của ba bản ghi mà không đọc sai sang `vx` hoặc `y`.

**Gợi ý:** Duyệt `i = 0..2`, đọc `data[i * 4]`; kết quả `1 + 5 + 9 = 15`.

### Bài tập 5: Chuyển AoS sang SoA

Có 100.000 record `(x,y,vx,vy)`. Một pipeline trong mỗi frame chỉ cần thống kê `x`, còn cứ 100 frame mới cần tính vị trí đầy đủ.

**Yêu cầu:** Đề xuất layout, điểm chuyển đổi nếu cần và dữ kiện benchmark cần đo.

**Gợi ý:** Một cột `x` riêng có thể hữu ích cho thống kê thường xuyên, nhưng phải cân nhắc chi phí duy trì đồng bộ với phần dữ liệu còn lại. Có thể dùng SoA toàn bộ hoặc bố trí lai nếu workload chứng minh lợi ích.

### Bài tập 6: Xóa bản ghi mà không mất ID

AoS ban đầu chứa `(E-1, E-2, E-3, E-4)`. Xóa `E-2` bằng swap-and-pop.

**Yêu cầu:** Ghi lại thứ tự sau khi xóa và các mục cần cập nhật trong map ID → denseIndex.

**Gợi ý:** `E-4` chuyển vào vị trí trước của `E-2`; `E-2` bị xóa khỏi map; `E-4` trỏ đến vị trí mới. Không sử dụng index cũ của `E-4` như một business ID.

### Bài tập 7: False sharing giữa các record

Hai worker cùng cập nhật số nguyên của những record khác nhau, nhưng những record nằm trong cùng một cache line.

**Yêu cầu:** Phân biệt data race và false sharing. Đề xuất hai phương án giảm ảnh hưởng có thể benchmark.

**Gợi ý:** Chia các vùng ghi theo chunk phù hợp, hoặc gom cập nhật cục bộ rồi hợp nhất. Padding là một lựa chọn có đánh đổi về RAM và locality.

### Bài tập 8: AoS và định dạng API

Một `struct Customer` lưu `customerId`, `displayName`, `riskScore` và `internalFlags`. Một client chỉ cần ID và tên hiển thị.

**Yêu cầu:** Giải thích tại sao không nên gửi nguyên bytes của struct; thiết kế DTO đầu ra.

**Gợi ý:** DTO có thể là `{ customerId, displayName }`. Không lộ các trường nội bộ, padding, địa chỉ hay định dạng chuỗi phụ thuộc runtime.

### Bài tập 9: Kiểm tra tính tương đương khi đổi layout

Một phép tính cập nhật vị trí trong AoS và một phiên bản SoA được viết riêng.

**Yêu cầu:** Thiết kế kiểm thử so kết quả cho nhiều bộ dữ liệu, gồm giá trị biên và số thực. Nêu trường hợp có thể cần sai số chấp nhận thay vì so tuyệt đối.

**Gợi ý:** Kiểm tra mọi ID và từng trường; chú ý float32 rounding, thứ tự phép toán, overflow và giá trị không hữu hạn theo chính sách ứng dụng.

### Bài tập 10: AoSoA theo block

Chọn block size 4, mỗi hạt có bốn trường. Cần biểu diễn 10 hạt.

**Yêu cầu:** Vẽ các block, giải thích hai hạt ở block cuối được xử lý ra sao, và tính số vị trí float cần cấp nếu mỗi block luôn dành đủ chỗ cho 4 hạt.

**Gợi ý:** Có 3 block; mỗi block đủ 4 hạt × 4 trường = 16 số; cấp 48 vị trí float trong khi chỉ 40 vị trí chứa dữ liệu hợp lệ. Cần mask/count cho block cuối và tránh đọc các ô padding như hạt thật.

## 26. Ghi nhớ

**Array of Structures (AoS) là cách đặt các trường của từng bản ghi cạnh nhau rồi xếp những bản ghi theo dãy.** Nó tự nhiên, dễ biểu diễn các thao tác xử lý đầy đủ một thực thể và có thể khai thác tốt tính cục bộ khi các trường nóng được dùng cùng nhau.

Tuy nhiên, tính đúng đắn và hiệu năng phụ thuộc những chi tiết cụ thể:

- **Kiểu dữ liệu và ABI:** record stride chịu ảnh hưởng của kích thước trường, alignment và padding; đừng chỉ cộng kích thước logic các trường.
- **Ngôn ngữ/runtime:** `std::vector<Particle>` có bố trí bản ghi liên tiếp, còn `Particle[]` của JavaScript không đảm bảo object được đóng gói như struct 16 byte.
- **Cache locality:** với AoS, quét một trường có thể tải những trường khác không dùng; SoA hoặc AoSoA có thể phù hợp hơn với tác vụ theo cột.
- **SIMD và batch:** layout ảnh hưởng cách lấy dữ liệu cho phép tính vector, nhưng không tự quyết định compiler sẽ vector hóa.
- **Định danh và quyền sở hữu:** vị trí mảng không phải ID bền vững; xóa, sort, compact và xử lý song song phải giữ đúng ánh xạ và quyền ghi.
- **Biên API:** layout nội bộ không nên bị dùng làm hợp đồng truyền dữ liệu; cần serializer có schema, kiểu số và quyền truy cập được xác định.
- **Đo lường:** chỉ có phép đo trên workload thực, cùng ngữ nghĩa và có kiểm thử đúng đắn, mới chứng minh được AoS, SoA hay AoSoA là lựa chọn tốt.

Tinh thần của **DATA_ORIENTED_PROGRAMMING** không phải thay mọi object bằng mảng số, mà là **làm rõ dữ liệu cần trao đổi và xử lý, chọn bố trí phù hợp với truy cập, giữ vùng mutable có quyền sở hữu rõ và kiểm chứng bằng số liệu**. AoS là một lựa chọn mạnh khi các trường của mỗi thực thể được sử dụng cùng nhau — và cần được cân nhắc lại khi phần lớn công việc chuyển sang các phép quét trên từng cột.

