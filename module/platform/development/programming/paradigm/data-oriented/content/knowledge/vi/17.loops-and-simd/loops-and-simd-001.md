# Vòng lặp đơn giản và điều kiện để xử lý dữ liệu hiệu quả

## 1. Vì sao một vòng lặp đơn giản có thể rất nhanh?

Trong **Data Oriented Programming (DOP)**, ta ưu tiên làm rõ **dữ liệu**, **hợp đồng** và **phép biến đổi** thay vì buộc mọi thao tác phải đi qua một mạng lưới đối tượng có trạng thái ẩn. Khi chương trình xử lý hàng triệu bản ghi, cách biểu diễn đó còn ảnh hưởng trực tiếp đến bộ nhớ đệm CPU, băng thông truy cập và khả năng dùng SIMD.

Xem hai cách mô tả một thao tác: “cập nhật vị trí của mọi đối tượng đang hoạt động”.

~~~text
Theo từng object:
    lấy object -> gọi phương thức -> tìm component
    -> kiểm tra trạng thái -> đọc velocity -> cập nhật position
    -> sang object khác

Theo dữ liệu:
    for i = 0..N-1:
        if active[i]:
            x[i] += vx[i] * dt
            y[i] += vy[i] * dt
~~~

Cách thứ hai không đương nhiên nhanh hơn; nó có một ưu điểm nền tảng: **luồng điều khiển và các vùng dữ liệu cần truy cập hiện rõ**. Compiler có cơ hội phân tích phụ thuộc giữa các lần lặp, tải dữ liệu liên tiếp, giảm overhead và chuyển một số phép toán thành SIMD. Người lập trình cũng dễ đo chính xác một kernel đang làm gì.

Bài học này trả lời ba câu hỏi:

1. **Vòng lặp thế nào được xem là đơn giản?** Công việc lặp lại dễ hiểu, ranh giới rõ, hạn chế tác dụng phụ và trạng thái ẩn.
2. **Điều kiện nào giúp xử lý hiệu quả?** Dữ liệu liên tục, có tính cục bộ, ít phụ thuộc giữa phần tử, không có aliasing nguy hiểm, điều kiện nhánh phù hợp và compiler biết được các ràng buộc cần thiết.
3. **Khi nào không nên ép SIMD?** Khi kết quả phụ thuộc tuần tự, dữ liệu rải rác, dữ liệu quá nhỏ, logic không đồng nhất hoặc nút thắt nằm ngoài CPU.

Sau bài học, bạn có thể viết kernel xử lý dữ liệu có hợp đồng rõ ràng, phân biệt loop overhead với memory bandwidth, nhận diện cơ hội vectorization, đọc báo cáo compiler, kiểm thử biến thể SIMD và đo trước khi tối ưu.

## 2. Ba khái niệm phải phân biệt: vòng lặp, vectorization và song song hóa

Một vòng lặp chỉ là cách diễn đạt **lặp lại công việc**. Nó chưa nói CPU sẽ thực hiện các phần tử như thế nào.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Scalar loop** | Mỗi lệnh tính toán thao tác với một hoặc một số phần tử scalar | Cộng `x[i] + vx[i]` |
| **SIMD / vectorization** | Một lệnh vector xử lý nhiều lane dữ liệu theo cùng kiểu phép toán | Cộng nhiều cặp số thực trong một vector |
| **Multi-threading / parallelism** | Nhiều luồng/core cùng xử lý các phần việc có thể độc lập | Mỗi worker xử lý một dải hàng |
| **Batching** | Gom nhiều bản ghi để giảm overhead và tăng tính cục bộ | Xử lý 4.096 phần tử mỗi batch |
| **Unrolling** | Triển khai nhiều lần lặp trong cùng một thân vòng lặp | Xử lý 4 chỉ số mỗi lượt |

SIMD và multi-threading có thể dùng cùng lúc nhưng không phải một. Một thread trên một core có thể dùng SIMD; nhiều thread cũng có thể chỉ chạy các vòng lặp scalar. Batch processing là cách tổ chức công việc, không bảo đảm tự sinh lệnh SIMD.

### 2.1. SIMD là gì?

**SIMD (Single Instruction, Multiple Data)** nghĩa là một thao tác được thực hiện trên nhiều phần tử trong các **lane**:

~~~text
Scalar:
  out[0] = a[0] + b[0]
  out[1] = a[1] + b[1]
  out[2] = a[2] + b[2]
  out[3] = a[3] + b[3]

SIMD minh họa với 4 lane:
  vector A: [a0, a1, a2, a3]
  vector B: [b0, b1, b2, b3]
            +   +   +   +
  vector C: [c0, c1, c2, c3]
~~~

Số lane phụ thuộc độ rộng vector, loại dữ liệu và kiến trúc: cùng một vector có thể chứa nhiều số nguyên 8 bit hơn số thực 64 bit. Các họ ISA như x86 SSE/AVX/AVX-512, ARM NEON hoặc ARM SVE có đặc điểm và giới hạn khác nhau. Không cần biết trực tiếp tên intrinsic để học cách viết vòng lặp thuận lợi cho compiler.

### 2.2. Auto-vectorization

Một compiler tối ưu có thể nhận ra các phép toán độc lập giữa những lần lặp và sinh lệnh SIMD từ mã nguồn scalar. Ví dụ:

~~~cpp
void addArrays(const float* a, const float* b,
               float* out, std::size_t n) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

Vòng lặp này có **cơ hội** được vector hóa. Tuy nhiên compiler phải xét aliasing, kích thước vòng lặp, target ISA, flags và những điều kiện khác. **Viết một vòng `for` đơn giản không bảo đảm mã máy có SIMD.**

## 3. Hợp đồng của một kernel dữ liệu

Trước khi chọn cách viết vòng lặp, hãy mô tả dữ liệu và bất biến đầu vào. Một kernel tính vị trí có thể có hợp đồng:

- Các mảng `x`, `y`, `vx`, `vy` và `active` có cùng số phần tử `N`.
- Với mỗi `i` trong khoảng `[0,N)`, phần tử `i` của các mảng đề cập **cùng một thực thể**.
- `active[i]` là 0 hoặc 1; khi 0 thì không được sửa vị trí.
- `dt` là một giá trị hữu hạn theo đơn vị giây.
- Các dải nguồn và đích không chồng lấn theo cách khiến lần ghi này thay đổi phần tử mà lần lặp khác chưa đọc.
- Mỗi thực thể có thể được cập nhật độc lập, không yêu cầu giữ một thứ tự riêng giữa các thực thể.

Những điều kiện này vừa phục vụ **tính đúng đắn** vừa giúp compiler/người lập trình hiểu điều gì có thể thực hiện lại, vector hóa hoặc chia cho nhiều worker.

Ví dụ một hàm nhận trực tiếp các span/buffer thường dễ phân tích hơn hàm tự tìm đối tượng toàn cục, tự gọi database, đọc đồng hồ hoặc ghi log bên trong mỗi lần lặp.

### 3.1. Tách dữ liệu điều khiển khỏi dữ liệu tính toán

Một kernel có thể nhận `dt` và dữ liệu đã được xác thực thay vì tự đọc `now()` mỗi vòng. Nếu thời gian thay đổi giữa các phần tử, phép tính không còn cùng một phép biến đổi:

~~~text
Không rõ:
  mỗi phần tử -> now() -> tính dt khác nhau

Rõ ràng:
  tại ranh giới batch -> chọn dt
  mỗi phần tử -> dùng cùng dt đã truyền
~~~

Trong DOP, điều này là cách **giảm trạng thái ẩn**, không phải chỉ là mẹo tăng tốc. Tính xác định giúp kiểm thử so sánh các phiên bản scalar/SIMD và tái lập kết quả.

## 4. Vòng lặp đơn giản ưu tiên dữ liệu liên tiếp

Với một mảng số nguyên liên tục:

~~~cpp
#include <cstddef>
#include <cstdint>

std::int64_t sumValues(const std::int32_t* values,
                       std::size_t n) {
    std::int64_t sum = 0;
    for (std::size_t i = 0; i < n; ++i) {
        sum += values[i];
    }
    return sum;
}
~~~

Lần truy cập thứ `i+1` ở địa chỉ ngay sau `i`. CPU có thể dùng cache line và hardware prefetcher để đưa những phần tử tiếp theo về gần core. Một cache line phổ biến trên nhiều CPU x86-64 chứa 64 byte; với phần tử 4 byte, một line có thể chứa 16 phần tử nếu ranh giới căn chỉnh phù hợp. Con số 64 byte chỉ là ví dụ, **không phải hằng số cho mọi kiến trúc**.

Ngược lại:

~~~cpp
struct Node {
    std::int32_t value;
    Node* next;
};

std::int64_t sumLinked(const Node* node) {
    std::int64_t sum = 0;
    while (node != nullptr) {
        sum += node->value;
        node = node->next;
    }
    return sum;
}
~~~

Các node có thể nằm rải rác trong heap. Để biết địa chỉ node kế tiếp, CPU cần đọc `next` của node hiện tại: đây là **pointer chasing**. Khi có cache miss, chuỗi phụ thuộc có thể làm CPU chờ từng bước, trong khi vòng lặp mảng liên tục dễ có nhiều lần tải độc lập và prefetch hiệu quả hơn.

Không nên kết luận mọi linked list đều chậm hoặc mọi mảng luôn nhanh. Cần xét dữ liệu có nằm trong cache không, thao tác chủ yếu là quét hay chèn/xóa và chi phí duy trì cấu trúc. **Mẫu truy cập thực tế** mới là yếu tố quyết định.

## 5. Stride: đọc đủ một cache line hay chỉ dùng một phần nhỏ?

**Stride** là khoảng cách địa chỉ giữa các phần tử được truy cập liên tiếp. Vòng lặp đi qua `values[i]` có stride bằng kích thước phần tử. Vòng lặp `values[i * 16]` có stride lớn hơn:

~~~cpp
std::int64_t sumWithStride(const std::int32_t* values,
                           std::size_t count,
                           std::size_t stride) {
    std::int64_t sum = 0;
    for (std::size_t i = 0; i < count; ++i) {
        sum += values[i * stride]; // Tiền điều kiện: chỉ số hợp lệ
    }
    return sum;
}
~~~

Nếu stride bằng 16 với phần tử 4 byte, hai lần đọc cách nhau 64 byte. Trong tình huống xấu, mỗi lần đọc sử dụng một giá trị 4 byte nhưng làm cache phải tải line chứa nhiều byte không dùng. Một số prefetcher vẫn dự đoán được stride cố định, vì vậy không thể suy ra chính xác hiệu năng chỉ từ công thức.

### 5.1. Duyệt ma trận theo hàng và theo cột

Với ma trận lưu **row-major**, phần tử ở hàng `r`, cột `c` có chỉ số `r * cols + c`:

~~~cpp
std::int64_t sumMatrixRowMajor(
    const std::int32_t* matrix,
    std::size_t rows,
    std::size_t cols
) {
    std::int64_t sum = 0;
    for (std::size_t r = 0; r < rows; ++r) {
        for (std::size_t c = 0; c < cols; ++c) {
            sum += matrix[r * cols + c];
        }
    }
    return sum;
}
~~~

Vòng trong thay đổi `c` nên truy cập liên tục. Nếu đảo hai vòng:

~~~cpp
for (std::size_t c = 0; c < cols; ++c) {
    for (std::size_t r = 0; r < rows; ++r) {
        sum += matrix[r * cols + c];
    }
}
~~~

Vòng trong nhảy theo khoảng `cols` phần tử. Với ma trận lớn, nó có thể kém locality. Nhưng thay thứ tự duyệt phải **giữ nguyên hợp đồng**: nếu mỗi phần tử có tác dụng phụ, hoặc phép tính yêu cầu thứ tự nhất định, không được đảo vòng chỉ vì muốn tăng tốc.

Với cộng số nguyên 64 bit trong ví dụ, cần đảm bảo tổng không vượt miền `int64`; với số thực, thay thứ tự cộng có thể thay đổi sai số do làm tròn.

## 6. Bố trí AoS và SoA ảnh hưởng đến vòng lặp

Một entity có vị trí, vận tốc và trạng thái:

~~~cpp
struct Particle {
    float x, y;
    float vx, vy;
    std::uint32_t active;
};
~~~

**Array of Structures (AoS)** lưu `Particle[0]`, `Particle[1]`, ... liên tiếp. **Structure of Arrays (SoA)** lưu `x[]`, `y[]`, `vx[]`, `vy[]`, `active[]` thành các mảng riêng.

| Truy vấn | AoS có thể thuận lợi | SoA có thể thuận lợi |
|---|---|---|
| Đọc mọi trường của một entity | Các trường nằm gần nhau | Phải đọc nhiều vùng mảng |
| Quét mọi giá trị `x` | Cache line có thể chứa trường không dùng | Các `x[i]` liên tục |
| Cập nhật `x,y` từ `vx,vy` cho toàn bộ entity | Duyệt theo record | Các mảng số phù hợp xử lý vector |
| Truy cập entity bất kỳ theo ID | Cần mapping ID → row khi ID thưa | Cũng cần mapping; có thể phải gather nhiều cột |
| Thêm/xóa entity | Di chuyển hoặc thay đổi mảng record | Phải đồng bộ vị trí giữa nhiều cột |

### 6.1. Vì sao SoA có thể làm vòng lặp dễ vector hóa?

~~~cpp
void updateX(float* x, const float* vx,
             std::size_t n, float dt) {
    for (std::size_t i = 0; i < n; ++i) {
        x[i] += vx[i] * dt;
    }
}
~~~

Các giá trị `x` và `vx` nằm liên tiếp; compiler có thể tải chúng thành vector. Trên AoS, giá trị `x` của hai particle kế tiếp có thể cách nhau `sizeof(Particle)` byte; khi chỉ cần `x`, vòng lặp có stride lớn hơn.

Tuy nhiên, **SoA không mặc định nhanh hơn**. Nếu xử lý từng entity cần đủ tất cả trường, chi phí đọc nhiều mảng hoặc quản lý index có thể lớn hơn. Cần đo trên cùng workload và tính cả chi phí chuyển đổi AoS ↔ SoA.

### 6.2. Chỉ tách trường nóng

Bố trí **hot–cold split** lưu `x, y, vx, vy` trong các mảng liên tục, còn `displayName`, `notes`, `metadata` ở nơi khác. Nhờ vậy, kernel cập nhật không kéo theo các string/metadata ít dùng.

Thiết kế tốt không nhất thiết biến toàn bộ mô hình nghiệp vụ thành typed arrays. API có thể nhận/trả object theo hợp đồng và chỉ chuyển những trường nóng sang bố trí tối ưu khi dữ liệu được dùng lại đủ nhiều lần.

## 7. Điều kiện quan trọng nhất: các vòng lặp có độc lập không?

Compiler không được thay đổi kết quả chương trình. Muốn xử lý nhiều phần tử trong cùng vector, các phép toán giữa những lần lặp phải **độc lập** hoặc phải có thuật toán vector hợp lệ bảo toàn ngữ nghĩa.

### 7.1. Không có phụ thuộc giữa phần tử

~~~cpp
void scale(const float* input, float* output,
           std::size_t n, float factor) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * factor;
    }
}
~~~

Nếu input/output là các vùng không chồng lấn nguy hiểm, việc tính `output[i]` không cần giá trị `output[i-1]`. Đây là dạng map theo từng hàng thuận lợi cho SIMD và chia batch.

### 7.2. Phụ thuộc theo vòng lặp (loop-carried dependency)

~~~cpp
void prefixSum(const float* input, float* output,
               std::size_t n) {
    float running = 0.0f;
    for (std::size_t i = 0; i < n; ++i) {
        running += input[i];
        output[i] = running;
    }
}
~~~

Giá trị `output[i]` phụ thuộc vào tất cả phần tử trước đó. Không thể tự ý đổi thành phép cộng từng lane độc lập; đây là **prefix sum (scan)**, cần thuật toán parallel scan đặc biệt nếu muốn vector hóa/song song hóa.

### 7.3. Phụ thuộc không hiển nhiên

~~~cpp
for (std::size_t i = 1; i < n; ++i) {
    a[i] = a[i - 1] + 1;
}
~~~

Mỗi lần ghi dùng kết quả của lần trước. Compiler phải giữ ngữ nghĩa này. Một thuật toán thay thế có thể tồn tại nếu ta biết công thức toàn cục, nhưng đó là **thay đổi thuật toán dựa trên hợp đồng**, không chỉ “bật SIMD”.

### 7.4. Sự độc lập phải xét cả vùng nhớ

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    out[i] = in[i] + 1;
}
~~~

Nhìn vào chỉ số, từng vòng có vẻ độc lập. Nhưng nếu `out = in + 1` trên cùng một buffer, lần ghi `out[0]` làm thay đổi `in[1]` trước khi lần lặp tiếp theo đọc. Vòng lặp khi đó có phụ thuộc qua **aliasing**, không thể xử lý như hai vùng độc lập.

Kết luận: trước khi tối ưu, cần xác định **ai sở hữu buffer, các vùng có chồng lấn không và những lần ghi có thể ảnh hưởng lần đọc tương lai không**.

## 8. Aliasing và quyền sở hữu dữ liệu

**Aliasing** xảy ra khi hai biến/con trỏ có thể tham chiếu đến cùng vùng bộ nhớ. Nó quan trọng trong tối ưu vì compiler phải bảo toàn hành vi của các vùng có thể trùng nhau.

~~~text
Không alias:
  input:  [a0 a1 a2 a3]
  output: [b0 b1 b2 b3]
  mỗi output[i] độc lập

Alias cùng địa chỉ:
  output == input
  có thể hợp lệ nếu thao tác được định nghĩa in-place

Alias lệch:
  output = input + 1
  một lần ghi có thể làm thay đổi lần đọc sau
~~~

### 8.1. Thiết kế hợp đồng vùng nhớ

Thay vì giả định, hãy chọn và tài liệu hóa một trong các khả năng:

1. **Không chồng lấn:** các dải input/output không chia sẻ byte; caller chịu trách nhiệm bảo đảm.
2. **In-place hoàn toàn:** `output == input` được hỗ trợ và có test riêng.
3. **Overlap tùy ý:** implementation phải xử lý theo thứ tự hoặc copy tạm, giống việc thiết kế hàm `memmove` chứ không phải `memcpy`.

Với C/C++, một số compiler hỗ trợ từ khóa/annotation kiểu `restrict` hoặc `__restrict__` để công bố giả định không alias; cách viết và quy tắc khác nhau theo chuẩn/compiler. **Không được thêm annotation nhằm ép tốc độ nếu caller vẫn có thể truyền buffer chồng lấn**: tối ưu dựa trên lời hứa sai có thể dẫn đến kết quả không xác định hoặc sai ngữ nghĩa.

Với JavaScript typed arrays, hai view khác nhau có thể cùng trỏ tới một `ArrayBuffer`. Muốn biết hai view có chồng lấn không phải xét backing buffer, `byteOffset` và `byteLength`, không chỉ so tên biến.

### 8.2. Aliasing và mô hình bất biến

DOP thường khuyến khích hàm thuần và dữ liệu bất biến theo hợp đồng. Một phép tính nhận input chỉ đọc và trả output riêng giúp suy luận về phụ thuộc dễ hơn. Nhưng copy mọi thứ sẽ tăng bộ nhớ và bandwidth.

Trong kernel hiệu năng cao, có thể dùng **buffer mutable với quyền sở hữu độc quyền** bên trong một phạm vi hẹp, đồng thời giữ giao diện bên ngoài không cho phép sửa tùy ý. Đây là cách dung hòa dễ hiểu và hiệu quả: **kiểm soát mutation**, không nhất thiết cấm mọi mutation.

## 9. Nhánh điều kiện: khi nào dễ chuyển thành SIMD mask?

Nhiều workload có điều kiện:

~~~cpp
void updateActive(float* x, const float* vx,
                  const std::uint8_t* active,
                  std::size_t n, float dt) {
    for (std::size_t i = 0; i < n; ++i) {
        if (active[i] != 0) {
            x[i] += vx[i] * dt;
        }
    }
}
~~~

Compiler có thể sử dụng **masked vector operations**, phép chọn theo lane hoặc một dạng loop có nhánh tùy CPU/ISA. Khả năng đó chịu ảnh hưởng tỷ lệ phần tử active, số nhánh, tính phức tạp của thân vòng và liệu compiler có thể chứng minh an toàn hay không.

### 9.1. Hai phân bố cùng tỷ lệ nhưng khác tốc độ

~~~text
50% active có quy luật:
  11111111000000001111111100000000

50% active ngẫu nhiên:
  10100110101101001010100111100010
~~~

Mức active giống nhau nhưng mức dự đoán nhánh và locality có thể khác. Với dữ liệu có phân bố rõ, branch predictor có thể làm việc tốt. Với điều kiện khó dự đoán, branch misprediction có thể tốn đáng kể chu kỳ.

### 9.2. Branchless không mặc định nhanh hơn

Một biểu thức điều kiện có thể được compiler biến thành phép chọn thay vì nhánh. Nhưng “tính cả hai vế rồi chọn” có thể gây hại nếu vế bị bỏ qua thực hiện phép đọc không hợp lệ, truy cập ngoài biên hoặc tác dụng phụ.

Ví dụ **không được** tự thay:

~~~cpp
if (index[i] < n) {
    output[i] = data[index[i]];
}
~~~

bằng một phép đọc vô điều kiện `data[index[i]]` rồi mới mask kết quả. Khi index ngoài giới hạn, phép đọc đó vẫn sai. Vectorization **phải giữ đúng điều kiện an toàn bộ nhớ**.

Tương tự, không nên hy sinh quy tắc NaN, signed zero hoặc overflow chỉ để biến code thành branchless nếu hợp đồng không cho phép.

## 10. Reduction: một giá trị tổng có thể làm loop phụ thuộc nhau

**Reduction** là phép gộp nhiều phần tử thành một kết quả, ví dụ sum, min, max, count, histogram.

~~~cpp
double sumFloats(const float* x, std::size_t n) {
    double total = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        total += x[i];
    }
    return total;
}
~~~

Ở mã nguồn, `total` được cập nhật mỗi vòng; vòng sau phải dùng kết quả vòng trước. Compiler có thể thực hiện nhiều **partial accumulators** rồi gộp cuối, nếu chứng minh hợp lệ và chính sách số học cho phép. Với số thực, thay thứ tự cộng có thể thay kết quả do làm tròn.

### 10.1. Sai số dấu phẩy động

Trong số học thực, phép cộng có tính kết hợp:

\[
(a+b)+c = a+(b+c).
\]

Trong floating-point hữu hạn, nói chung:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\neq
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

Vì vậy, một parallel reduction có thể cho kết quả **gần nhau nhưng không bit-identical** với reduction scalar theo thứ tự từ trái sang phải.

Cần chọn hợp đồng:

- Nếu bắt buộc bit-for-bit reproducibility, giữ thuật toán/thứ tự và cấu hình số học cố định hoặc áp dụng phương pháp tính xác định đã được thiết kế.
- Nếu cho phép sai số, chọn tolerance có căn cứ từ miền dữ liệu, không đặt một ngưỡng quá rộng che giấu bug.
- Nếu dùng số nguyên, phải bảo vệ tràn số. Trong C++, tràn số nguyên có dấu là undefined behavior; trong các ngôn ngữ khác, quy tắc overflow có thể khác.
- Nếu dữ liệu có NaN hoặc infinity, phải định nghĩa phép so sánh và gộp rõ ràng.

### 10.2. Các phép reduction không phải phép nào cũng đơn giản

| Phép toán | Khả năng xử lý theo lô | Điểm cần lưu ý |
|---|---|---|
| Đếm hàng thỏa điều kiện | Dễ chia và cộng các count | Tránh đếm trùng batch khi retry |
| Tổng số nguyên | Dễ chia nếu miền không tràn | Kiểm tra overflow, signedness |
| Tổng floating-point | Có thể chia, gộp | Sai số phụ thuộc thứ tự cộng |
| Min/max | Thường gộp tốt | NaN, tie-break và null |
| Average | Gộp cặp `(sum,count)` | Không lấy trung bình các trung bình không trọng số |
| Top-K | Cần cấu trúc giữ ứng viên | Tie-break, bộ nhớ và merge |
| Prefix sum | Phụ thuộc thứ tự | Cần thuật toán scan |
| Histogram | Có thể tính cục bộ rồi gộp | Tranh chấp ghi, số bin và skew |

Một hệ thống batch cần phân biệt **map**, **filter**, **reduce**, **scan** và **gather/scatter** trước khi chọn chiến lược SIMD/parallel.

## 11. Gather và scatter: chỉ mục gián tiếp có thể phá tính liên tục

Một vòng lặp không nhất thiết truy cập `data[i]`:

~~~cpp
void gather(const float* data, const std::uint32_t* positions,
            float* out, std::size_t count) {
    for (std::size_t i = 0; i < count; ++i) {
        out[i] = data[positions[i]]; // positions đã được validate
    }
}
~~~

Nếu `positions = [1, 2000, 4, 900000, ...]`, vòng lặp phải đọc nhiều vùng bộ nhớ xa nhau. Compiler có thể dùng vector gather trên ISA hỗ trợ, nhưng chi phí truy cập ngẫu nhiên và cache miss vẫn tồn tại.

**Gather** đọc theo danh sách chỉ mục; **scatter** ghi vào những vị trí được chọn.

### 11.1. Giả định an toàn cho gather

- Tất cả `positions[i]` phải nhỏ hơn số phần tử `data`.
- Mảng vị trí phải tồn tại đủ `count` phần tử.
- Nếu `data` và `out` chồng lấn, thứ tự đọc/ghi phải được quy định.
- Nếu index đến từ nguồn ngoài, phải xác thực trước khi dereference.

### 11.2. Scatter và trùng vị trí

~~~cpp
for (std::size_t i = 0; i < count; ++i) {
    data[positions[i]] += delta[i];
}
~~~

Nếu hai `positions` trùng nhau, hai lần lặp ghi cùng vị trí. Compiler và hệ thống đa luồng không được tự coi các lần ghi là độc lập. Khi parallel/scatter, phải chọn chính sách rõ:

- Cấm vị trí trùng và xác thực trước.
- Gộp `delta` theo khóa rồi mới cập nhật một lần.
- Dùng atomic operation nếu ngữ nghĩa và kiểu dữ liệu hỗ trợ.
- Ghi tuần tự để bảo toàn thứ tự, nếu thứ tự là yêu cầu nghiệp vụ.

Tránh việc khai báo “mọi phần tử độc lập” chỉ vì chỉ số vòng lặp khác nhau. **Địa chỉ đích** mới là yếu tố quyết định có race/phụ thuộc hay không.

## 12. Loại bỏ công việc thừa và trạng thái ẩn trong thân loop

Các vòng lặp hiệu quả thường có **ít việc không liên quan trong thân**. Ví dụ, một hàm xử lý hàng không nên tự đọc cấu hình, kiểm tra schema đầy đủ, tạo đối tượng tạm và gọi logger nếu các thao tác đó có thể thực hiện ở ranh giới batch:

~~~text
Trước:
  for each row:
      parse config
      validate full schema
      allocate temporary object
      call service
      compute
      serialize

Sau (khi hợp đồng cho phép):
  parse config một lần
  validate input batch
  lấy dữ liệu cần thiết thành buffer
  for each row:
      compute
  serialize / write theo batch
~~~

Không phải mọi bước đều được phép chuyển ra ngoài loop. Validation có thể cần kiểm tra **từng hàng**; điều quan trọng là đặt đúng lớp validation: kiểm tra schema/nguồn trước, rồi kernel có thể tin vào những bất biến đã được bảo đảm.

### 12.1. Function call và inlining

Một hàm nhỏ gọi trong mỗi vòng lặp không nhất thiết chậm. Compiler có thể inline, áp dụng constant propagation và vectorize xuyên qua lời gọi. Nhưng lời gọi **ảo/dynamic dispatch**, plugin tùy biến, callback không xác định hoặc lời gọi có tác dụng phụ có thể làm optimizer khó phân tích.

Đừng tự biến toàn bộ code thành một hàm khổng lồ để “né function call” nếu chưa đo. Hãy giữ API rõ, dùng profiling và kiểm tra mã máy/báo cáo vectorization khi nghi ngờ overhead gọi hàm.

### 12.2. Tách đường nóng và đường lạnh

Trên workload có nhiều hàng hợp lệ và một số rất ít hàng lỗi, có thể dùng:

~~~text
Validate / normalize ở biên dữ liệu
       |
       +-- lỗi -> cấu trúc lỗi có mã, path, lý do
       |
       '-- hợp lệ -> kernel nóng chỉ làm phép tính cần thiết
~~~

Cách này làm hợp đồng rõ ràng: xử lý lỗi đúng chỗ và tránh pha logic báo lỗi vào từng phép cộng của vòng lặp nóng.

## 13. Loop fusion và loop fission: gộp hay tách vòng lặp?

Hai phép tính có thể chạy trong một lần duyệt hoặc trong hai lần:

~~~cpp
// Hai pass:
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
}
for (std::size_t i = 0; i < n; ++i) {
    y[i] += vy[i] * dt;
}

// Một pass:
for (std::size_t i = 0; i < n; ++i) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
}
~~~

**Loop fusion** gộp nhiều pass, có thể giảm loop overhead và tái sử dụng dữ liệu nóng. Nhưng nó có thể tăng số vùng nhớ được truy cập cùng lúc, tăng áp lực register hoặc khiến compiler khó vectorize một phần phức tạp.

**Loop fission** tách một vòng lặp thành nhiều pass, có thể giúp mỗi kernel đồng nhất và vectorize dễ hơn, hoặc chỉ tải các cột phù hợp. Đổi lại, dữ liệu có thể bị quét nhiều lần và tăng traffic.

### 13.1. Ranh giới không được gộp/tách tùy ý

Giả sử xử lý:

~~~text
Pass A: cập nhật x cho tất cả entity
Pass B: tính lực dựa trên x của các entity lân cận
~~~

Gộp A và B theo từng entity có thể khiến B đọc một số hàng đã cập nhật và một số hàng chưa cập nhật, làm **thay đổi ngữ nghĩa mô phỏng**. Chỉ được fusion khi phụ thuộc dữ liệu và yêu cầu snapshot cho phép.

Đây là lý do kiến thức về **data dependencies** quan trọng hơn các “mẹo tốc độ”. Tối ưu đúng phải giữ nguyên kết quả và bất biến.

## 14. Loop unrolling, blocking và chunking

### 14.1. Unrolling

Loop unrolling giảm overhead của việc kiểm tra nhánh vòng lặp và có thể phơi bày nhiều phép toán độc lập cho compiler. Nhưng compiler hiện đại thường đã tự unroll khi phù hợp.

~~~cpp
// Minh họa unroll 4 (chỉ là ý tưởng; compiler có thể tự làm):
std::size_t i = 0;
for (; i + 3 < n; i += 4) {
    out[i]     = a[i]     + b[i];
    out[i + 1] = a[i + 1] + b[i + 1];
    out[i + 2] = a[i + 2] + b[i + 2];
    out[i + 3] = a[i + 3] + b[i + 3];
}
for (; i < n; ++i) {
    out[i] = a[i] + b[i];
}
~~~

Unroll quá nhiều làm mã máy lớn, tăng register pressure và có thể làm instruction cache kém hiệu quả. Phần **tail loop** phải xử lý đúng mọi `n`, kể cả 0, 1, 2, 3.

### 14.2. Blocking / tiling

Khi xử lý ma trận hoặc dữ liệu đa chiều, chia thành block có thể tăng tái sử dụng cache. Với bộ dữ liệu quá lớn, xử lý theo chunk cũng giúp giới hạn bộ nhớ và phân chia cho nhiều worker.

~~~text
Không block:
  quét dữ liệu lớn theo một thứ tự có thể làm mất cache locality

Có block:
  lấy block B vừa working set
  thực hiện các phép toán liên quan trên B
  chuyển sang block kế tiếp
~~~

Nhưng kích thước block tốt phụ thuộc L1/L2/LLC, loại dữ liệu, register, số thread và pattern truy cập. Không có số B mặc định đúng cho mọi hệ thống. **Đo nhiều B trên máy mục tiêu** và tính cả thời gian chuẩn bị/reorder block.

### 14.3. Chunking không tự sinh SIMD

Một pipeline có thể chia dữ liệu thành chunk 4.096 hàng nhưng vẫn chạy callback phức tạp và truy cập ngẫu nhiên từng hàng. Chunking giúp tổ chức dữ liệu/tài nguyên; compiler chỉ vectorize được nếu thân kernel và các ràng buộc của nó phù hợp.

## 15. Căn chỉnh, kích thước vector và các phần tử đuôi

Một vector gồm nhiều lane, nhưng `N` thường không chia hết số lane. Ví dụ, vector minh họa xử lý 8 giá trị mỗi lượt và `N = 19`:

~~~text
Lượt 1: [0 1 2 3 4 5 6 7]
Lượt 2: [8 9 10 11 12 13 14 15]
Đuôi:   [16 17 18]   -> xử lý riêng hoặc dùng mask
~~~

Compiler có thể sinh:

- Vector loop cho các nhóm đủ lane.
- Scalar remainder loop cho phần còn lại.
- Masked vector loop cho tail, nếu ISA và chiến lược compiler hỗ trợ.

**Không được** tự đọc vượt cuối mảng để lấp đủ lane trừ khi buffer thật sự được cấp đủ, thao tác được định nghĩa an toàn và hợp đồng cho phép. Cấp phát padding là một phương án thiết kế nhưng phải tách rõ phần tử dữ liệu hợp lệ và phần tử đệm.

### Alignment có cần tự tối ưu?

Nhiều ISA hiện đại hỗ trợ tải không căn chỉnh, nhưng chi phí có thể thay đổi khi vector băng qua cache line/trang nhớ. Một số intrinsic yêu cầu địa chỉ căn chỉnh; dùng sai có thể gây lỗi.

Trước khi tối ưu alignment:

1. Xác định căn chỉnh thực tế của allocator và buffer.
2. Xem compiler có sinh tải vector phù hợp không.
3. Kiểm tra workload có nhiều lần tải lệch hoặc crossing cache line không.
4. Benchmark trên phần cứng mục tiêu.

Không thêm các giả định alignment sai vào code chỉ để compiler vectorize; hành vi không xác định hoặc lỗi bộ nhớ còn tệ hơn việc chạy scalar.

## 16. Dữ liệu có độ dài thay đổi: SIMD không tự giải quyết mọi việc

Các cột `float[]` hoặc `int32[]` tương đối dễ đưa vào vòng lặp có bước cố định. Nhưng chuỗi UTF-8, danh sách lồng và payload nhị phân có độ dài khác nhau:

~~~text
strings:
  ["An", "", "Học", "Vector hóa"]

offsets:
  [0, 2, 2, 7, ...]

data:
  các byte UTF-8 nối liên tục
~~~

Để giải mã từng chuỗi, chương trình phải xem ranh giới và có thể thực hiện nhánh tùy độ dài/encoding. Một bộ xử lý byte chuyên dụng vẫn có thể dùng SIMD ở cấp độ byte, nhưng **định dạng columnar + offsets không có nghĩa mọi thao tác xử lý string đều dễ vector hóa**.

Một cách tận dụng vòng lặp đơn giản là **lọc bằng metadata trước**:

~~~cpp
std::size_t countNonEmptyUtf8(
    const std::uint32_t* offsets,
    const std::uint8_t* validity,
    std::size_t rows
) {
    std::size_t count = 0;
    for (std::size_t i = 0; i < rows; ++i) {
        const bool present =
            (validity[i >> 3] & (std::uint8_t{1} << (i & 7))) != 0;
        if (present && offsets[i + 1] > offsets[i]) ++count;
    }
    return count;
}
~~~

Đoạn code xét **số byte UTF-8 khác 0**, không kiểm tra số ký tự hiển thị. Nó yêu cầu `offsets` đã được validate, có ít nhất `rows+1` phần tử, `validity` đủ bit và không bị sửa đồng thời. Khi cần đếm grapheme, phải dùng một phép xử lý Unicode phù hợp chứ không thể suy ra từ byte length.

Tư duy ở đây là tránh giải mã hoặc cấp phát string nếu truy vấn chỉ cần thuộc tính có thể tính từ offset/bitmap.

## 17. Một ví dụ C++17 tự chứa: giữ cùng kết quả khi thay layout

Ta dùng ví dụ mô phỏng vị trí/velocity. Hai cách triển khai cần thực hiện đúng một hợp đồng: cập nhật `x`, `y` của entity active từ cùng `dt`. Mục đích không phải tuyên bố phương án thắng, mà minh họa cách **viết kernel đơn giản và kiểm tra tương đương**.

~~~cpp
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

struct Particle {
    float x, y, vx, vy;
    std::uint32_t active;
};

struct SoAParticles {
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint32_t> active;

    std::size_t size() const { return x.size(); }
};

SoAParticles toSoA(const std::vector<Particle>& rows) {
    SoAParticles result;
    const auto n = rows.size();
    result.x.reserve(n);
    result.y.reserve(n);
    result.vx.reserve(n);
    result.vy.reserve(n);
    result.active.reserve(n);
    for (const Particle& p : rows) {
        result.x.push_back(p.x);
        result.y.push_back(p.y);
        result.vx.push_back(p.vx);
        result.vy.push_back(p.vy);
        result.active.push_back(p.active);
    }
    return result;
}

void updateAoS(std::vector<Particle>& rows, float dt) {
    for (Particle& p : rows) {
        if (p.active == 0) continue;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}

void updateSoA(SoAParticles& p, float dt) {
    for (std::size_t i = 0; i < p.size(); ++i) {
        if (p.active[i] == 0) continue;
        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
    }
}

void checkEquivalent(const std::vector<Particle>& rows,
                     const SoAParticles& cols) {
    const auto n = rows.size();
    if (cols.x.size() != n || cols.y.size() != n ||
        cols.vx.size() != n || cols.vy.size() != n ||
        cols.active.size() != n) {
        throw std::runtime_error("Lệch kích thước các cột");
    }

    for (std::size_t i = 0; i < n; ++i) {
        const Particle& r = rows[i];
        if (r.active != cols.active[i] ||
            std::fabs(r.x - cols.x[i]) > 0.00001f ||
            std::fabs(r.y - cols.y[i]) > 0.00001f ||
            std::fabs(r.vx - cols.vx[i]) > 0.00001f ||
            std::fabs(r.vy - cols.vy[i]) > 0.00001f) {
            throw std::runtime_error("Sai dữ liệu tại một hàng");
        }
    }
}

int main() {
    std::vector<Particle> rows = {
        {1.0f, 2.0f, 0.5f, 1.0f, 1},
        {3.0f, 4.0f, 2.0f, 0.5f, 0},
        {5.0f, 6.0f, 1.5f, 2.0f, 1}
    };
    SoAParticles cols = toSoA(rows);

    checkEquivalent(rows, cols);
    const float dt = 0.25f;
    updateAoS(rows, dt);
    updateSoA(cols, dt);
    checkEquivalent(rows, cols);

    std::cout << "PASS: AoS and SoA agree; x0="
              << rows[0].x << "\n";
}
~~~

Có thể biên dịch với compiler C++17, ví dụ:

~~~bash
g++ -std=c++17 -O3 loops.cpp -o loops
./loops
~~~

Đây là **ví dụ correctness**, không phải benchmark đáng tin cậy: chỉ có ba phần tử, overhead của lời gọi, khởi tạo và kiểm tra sẽ áp đảo bất kỳ khác biệt SIMD nào. Khi muốn đo, cần hàng trăm nghìn hoặc hàng triệu phần tử, dữ liệu đại diện và một harness tách giai đoạn khởi tạo khỏi phép tính.

### 17.1. Vì sao kết quả tương đương nhưng hiệu năng có thể khác?

Trong AoS, mỗi `Particle` chứa `x, y, vx, vy, active` cùng nhau. Trong SoA, mọi `x` nằm liên tục, mọi `vx` cũng vậy. Compiler có thể phát sinh các chuỗi load/store khác nhau; kernel update chỉ được tính là có lợi khi **toàn bộ workload thực tế** cải thiện, bao gồm cả chuyển layout nếu có.

### 17.2. Bảo vệ điều kiện đầu vào

Ví dụ đã kiểm tra chiều dài các cột trong `checkEquivalent`. Một API production nên xác thực trước khi gọi `updateSoA`: các cột đúng chiều dài, cờ active hợp lệ, `dt` hữu hạn, không có buffer bị sửa đồng thời. Kernel nóng có thể **tin vào dữ liệu đã được chuẩn hóa** mà không lặp toàn bộ validation cho từng phần tử.

## 18. Đọc báo cáo auto-vectorization thay vì phỏng đoán

Compiler có thể tự chuyển một vòng lặp đơn giản thành SIMD, nhưng kết quả phụ thuộc compiler, ISA, flags, kiểu dữ liệu và ngữ nghĩa số học. Một cách kiểm tra thực tế là yêu cầu compiler báo vòng nào đã được vector hóa và vòng nào không.

Ví dụ các lệnh **tham khảo**:

~~~bash
# GCC: báo các trường hợp vectorize thành công/thất bại.
g++ -std=c++17 -O3 -march=native \
  -fopt-info-vec-optimized \
  -fopt-info-vec-missed \
  loops.cpp -o loops

# Clang: remark về vectorization.
clang++ -std=c++17 -O3 -march=native \
  -Rpass=loop-vectorize \
  -Rpass-missed=loop-vectorize \
  loops.cpp -o loops
~~~

Tùy phiên bản compiler và platform, các cờ có thể khác hoặc không được hỗ trợ. `-march=native` tối ưu cho CPU đang biên dịch, **không phù hợp khi cần binary chạy trên máy có ISA cũ hơn**. Trong ứng dụng phân phối cho nhiều máy, phải chọn target hoặc runtime dispatch phù hợp.

### Cần đọc gì trong báo cáo?

- Vòng lặp nào đã được vectorize?
- Compiler chọn vector width và interleave factor nào?
- Vòng nào bị từ chối do dependence/aliasing/control flow/call?
- Có tạo runtime check để xác nhận các vùng input/output không overlap không?
- Có sinh scalar remainder/tail handling không?
- Nếu báo “vectorized”, performance thực tế có tốt hơn không?

**Một remark “vectorized” không bảo đảm tăng tốc.** Nếu kernel bị memory-bound, vectorization có thể chỉ nhanh hơn một chút hoặc không cải thiện. Nếu phần chuẩn bị/ghi dữ liệu chiếm đa số, tăng tốc kernel cũng không cải thiện nhiều cho toàn tác vụ.

## 19. Memory-bound và compute-bound: tối ưu đúng giới hạn

Một vòng lặp có thể bị giới hạn bởi **khả năng tính toán** hoặc **khả năng đưa dữ liệu đến CPU**:

~~~text
Compute-bound:
  nhiều phép tính trên mỗi byte được nạp
  -> SIMD/tăng ILP có thể giúp đáng kể

Bandwidth-bound:
  quét rất nhiều byte, ít phép tính
  -> tối ưu byte traffic, locality và số kênh nhớ

Latency-bound:
  pointer chasing, lookup ngẫu nhiên phụ thuộc
  -> giảm indirection, tăng MLP, batch độc lập
~~~

Một thước đo khái niệm là **arithmetic intensity**:

\[
\text{Arithmetic intensity}
=
\frac{\text{Số phép toán hữu ích}}
{\text{Số byte phải chuyển ở ranh giới bộ nhớ đang xét}}
\]

Ví dụ kernel cộng hai mảng `float32` rồi ghi một mảng kết quả:

~~~cpp
for (std::size_t i = 0; i < n; ++i) {
    out[i] = a[i] + b[i];
}
~~~

Mỗi phần tử có ít nhất hai giá trị đọc và một giá trị ghi, tức 12 byte **logic** cho một phép cộng. Với dữ liệu rất lớn và không tái sử dụng trong cache, kernel dễ bị giới hạn bởi memory bandwidth. Nhưng traffic DRAM thực tế có thể khác do cache, write allocate, streaming stores hoặc dữ liệu đã nằm trong cache.

### 19.1. Roofline là mô hình định hướng, không phải lời hứa tốc độ

Mô hình Roofline khái quát:

\[
\text{Performance}
\leq
\min(\text{Peak compute},
\text{Bandwidth}\times\text{Arithmetic intensity})
\]

Nó giúp đặt câu hỏi: cần giảm byte chuyển hay tăng số phép tính thực hiện mỗi chu kỳ? Tuy nhiên **branching, latency ngẫu nhiên, lock, I/O, TLB và chi phí gọi hàm** có thể không được giải thích đầy đủ chỉ bằng một điểm trên đồ thị Roofline.

### 19.2. Amdahl: tăng tốc loop không đồng nghĩa tăng tốc cả ứng dụng

Nếu kernel chiếm 20% thời gian một request, còn 80% là nạp/ghi dữ liệu, ngay cả khi kernel nhanh gấp vô hạn, speedup end-to-end cũng không vượt `1/0.8 = 1.25` lần.

Công thức Amdahl:

\[
S_{\mathrm{total}}
=
\frac{1}{(1-p)+p/S_{\mathrm{kernel}}}
\]

Trong đó `p` là tỷ trọng thời gian ban đầu của phần được tối ưu và `S_kernel` là speedup riêng của nó. **Đo thời gian từng giai đoạn trước khi đầu tư tối ưu SIMD**.

## 20. Benchmark vòng lặp đúng cách

Một benchmark nghiêm túc phải tách **hiệu năng kernel** khỏi **tính đúng**, **khởi tạo dữ liệu** và **chi phí chuyển bố trí**.

### 20.1. Bộ thử nghiệm nên thay đổi những gì?

| Biến | Các mức gợi ý để thử | Tác động cần quan sát |
|---|---|---|
| `N` / working set | Nhỏ hơn L1/L2, gần LLC, lớn hơn LLC | Cache hit và DRAM bandwidth |
| Dạng dữ liệu | `int32`, `float32`, `float64` | Số lane, kiểu SIMD và byte traffic |
| Bố trí | AoS, SoA, AoSoA nếu có | Tính cục bộ và vectorization |
| Tỷ lệ active | 0%, 1%, 50%, 99%, 100% | Phân nhánh, lượng ghi |
| Phân bố active | Theo block, ngẫu nhiên, hotspot | Branch prediction, locality |
| Truy cập | Tuần tự, stride, gather ngẫu nhiên | Prefetch, cache/TLB miss |
| Kiểu kernel | Map, filter, reduction, scan | Data dependencies |
| Compiler | Flags/target ISA được công bố | Autovec, inlining, FMA |
| Số thread | 1, 2, 4, 8... theo máy | Scaling, contention, bandwidth saturation |

Các mức trên dùng để thiết kế thí nghiệm, không phải kết quả đo hoặc khuyến nghị cố định.

### 20.2. Tách hai phép đo: kernel và toàn chu trình

~~~text
Input -> Validate -> Build layout -> Compute -> Export/Write
         |                |           |          |
         +-------- đo từng stage -------+          |
         +------------ đo end-to-end -------------+
~~~

Nếu SoA làm kernel nhanh hơn nhưng mỗi request phải chuyển object sang SoA rồi trở lại, tổng thời gian có thể chậm hơn AoS. Nếu một snapshot SoA được dùng lại cho hàng nghìn lần tính, chi phí build có thể được phân bổ và bố trí đó có thể đáng giá.

### 20.3. Những điều kiện bắt buộc để tránh sai số đo

- **Dùng cùng dữ liệu và kết quả:** checksum, snapshot hoặc so sánh từng phần tử trước khi xem thời gian.
- **Warm-up và lặp nhiều lần:** tránh kết luận từ một lượt khi caches/JIT/turbo chưa ổn định.
- **Dùng monotonic clock:** không lấy đồng hồ hệ thống có thể bị chỉnh để đo khoảng thời gian.
- **Chống dead-code elimination:** đảm bảo output được dùng và compiler không loại bỏ toàn bộ loop.
- **Giữ nguồn/đích hợp lệ:** không đo undefined behavior, tràn số có dấu hoặc truy cập ngoài biên.
- **Tách setup khỏi timer** nếu đang đo kernel; **tính setup vào** phép đo end-to-end.
- **Khôi phục đầu vào khi loop có ghi** để mọi lượt benchmark làm cùng công việc.
- **Đảo hoặc ngẫu nhiên hóa thứ tự thử nghiệm** để giảm thiên lệch do nhiệt độ, tần số và caches.
- **Ghi môi trường:** CPU, RAM, compiler/runtime, flags, kích thước dữ liệu, số thread, seed, median/p95 và độ phân tán.

### 20.4. Benchmark code ví dụ nhỏ

~~~cpp
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <vector>

using Clock = std::chrono::steady_clock;

float axpyChecksum(std::vector<float>& x,
                   const std::vector<float>& v,
                   float dt) {
    for (std::size_t i = 0; i < x.size(); ++i) {
        x[i] += v[i] * dt;
    }
    float sum = 0.0f;
    for (float value : x) sum += value;
    return sum;
}

int main() {
    const std::size_t n = 1'000'000;
    std::vector<float> original(n, 1.0f);
    std::vector<float> velocity(n, 0.25f);
    std::vector<double> milliseconds;
    volatile float observed = 0.0f;

    for (int rep = 0; rep < 15; ++rep) {
        // Copy nằm ngoài timed region để mỗi lượt có cùng input.
        std::vector<float> working = original;
        const auto start = Clock::now();
        for (std::size_t i = 0; i < n; ++i) {
            working[i] += velocity[i] * 0.1f;
        }
        const auto stop = Clock::now();
        // Đọc kết quả ngoài timer; chỉ là sink minh họa.
        observed = working[n / 2];
        const double ms =
            std::chrono::duration<double, std::milli>(
                stop - start
            ).count();
        milliseconds.push_back(ms);
    }
    std::sort(milliseconds.begin(), milliseconds.end());
    std::cout << "Median kernel ms="
              << milliseconds[milliseconds.size() / 2]
              << " observed=" << observed << "\n";
}
~~~

Đoạn code chỉ dùng để học cách tách timer, giữ kết quả được quan sát và lấy median. Với `original` mới được copy ngay trước mỗi lượt, data có thể còn **nóng trong cache**, làm sai mục tiêu nếu bạn muốn đo streaming từ DRAM. Ngoài ra, kết quả `observed` chỉ kiểm tra một phần tử; benchmark production phải kiểm tra toàn bộ output bằng một checksum phù hợp hoặc test correctness riêng, và cần thêm nhiều cấu hình/dataset.

Khi muốn biết compiler có vectorize hay không, đọc remark hoặc mã máy; khi muốn biết lợi ích end-to-end, đo toàn bộ pipeline với các ràng buộc thực tế.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách tiếp cận tốt hơn |
|---|---|---|
| “Cứ viết `for` là CPU dùng SIMD” | Compiler còn cần chứng minh tính an toàn và hiệu quả | Đọc báo cáo vectorization |
| “Vòng lặp ít dòng hơn thì nhanh hơn” | Byte traffic, cache miss và nhánh quan trọng hơn số dòng | Profile và đo trên workload |
| “SoA luôn nhanh hơn AoS” | Phụ thuộc trường được dùng và truy cập | Thử cùng phép biến đổi và dữ liệu |
| “Thêm `restrict` là luôn an toàn” | Sai hợp đồng alias có thể tạo undefined behavior | Chỉ khai báo khi đảm bảo không overlap |
| “Dùng SIMD là chạy song song nhiều core” | SIMD và multi-thread là hai tầng khác nhau | Phân biệt lane với worker/core |
| “Branchless luôn nhanh” | Có thể thực hiện phép đọc sai hoặc việc thừa | Giữ ngữ nghĩa, benchmark |
| “Mọi reduction đều cộng/gộp tùy ý” | Floating-point không kết hợp tuyệt đối; scan có phụ thuộc | Định nghĩa sai số và kiểu reducer |
| “Unroll càng nhiều càng tốt” | Tăng mã máy, register pressure và I-cache footprint | Để compiler tối ưu rồi đo |
| “Lượt benchmark nhanh nhất là tốt nhất” | Dễ bị nhiễu do turbo/caches | Nhiều lượt, median/percentiles |
| “Mảng lớn luôn bị CPU-bound” | Kernel có thể bị DRAM bandwidth giới hạn | Đo byte traffic và cache |
| “Vector gather nhanh như load liên tiếp” | Địa chỉ ngẫu nhiên vẫn tốn cache/TLB | Tận dụng locality/batch nếu hợp lý |
| “Tất cả alias đều nguy hiểm” | In-place đúng hợp đồng có thể hoàn toàn hợp lệ | Xác định chính xác loại overlap |
| “Tách vòng lặp không thay đổi nghĩa” | Pass có thể cần snapshot toàn phần | Phân tích phụ thuộc trước |
| “Không cần đo chi phí chuyển layout” | Build/export có thể chi phối request | Đo kernel riêng và end-to-end |
| “Compiler hiện đại chắc chắn tối ưu tốt mọi thứ” | Intrinsics, alias, đích ISA và runtime có giới hạn | Quan sát report/mã máy và profiling |

## 22. Quy trình thiết kế vòng lặp hướng dữ liệu

**Bước 1 — Định nghĩa phép toán.** Đây là map, filter, reduce, scan, gather, scatter hay sự kết hợp? Đầu vào và output mong muốn là gì?

**Bước 2 — Đặt bất biến.** Kích thước buffer, quyền sở hữu, aliasing, độ rộng kiểu dữ liệu, null/missing, phạm vi chỉ số và các điều kiện số học nào được bảo đảm?

**Bước 3 — Viết phiên bản scalar đơn giản.** Ưu tiên một `for` rõ ràng, chỉ đọc những trường cần, dễ so kết quả và dễ chạy test.

**Bước 4 — Xác định phụ thuộc.** Những lần lặp có đọc kết quả của nhau không? Có scatter trùng vị trí không? Có tác dụng phụ ẩn trong callback không?

**Bước 5 — Phân tích bố trí.** AoS hay SoA, dữ liệu có liên tục không, stride thế nào, có pointer chasing, TLB hoặc working set vượt cache không?

**Bước 6 — Đo baseline.** Ghi latency/throughput, memory footprint, kết quả đúng, compiler flags, phần cứng và các kích thước `N`.

**Bước 7 — Kiểm tra autovec.** Dùng compiler remarks, profiler và nếu cần mã máy để hiểu vì sao compiler vectorize hoặc không.

**Bước 8 — Thử một thay đổi mỗi lần.** Có thể tách trường nóng, giảm alias, fusion/fission, blocking, giảm nhánh, chuyển dữ liệu sang SoA, hoặc đổi thuật toán reduction.

**Bước 9 — Kiểm thử lại correctness.** Bao gồm `N=0`, `N` nhỏ, tail không chia hết lane, vùng overlap theo contract, NaN/overflow, dữ liệu hiếm và thay đổi thứ tự tính.

**Bước 10 — Chọn theo toàn workload.** Kernel nhanh hơn chưa chắc API nhanh hơn; tính cả conversion, allocation, GC, I/O, truy cập ID và khả năng bảo trì.

## 23. Bài tập thực hành

### Bài tập A — Phân loại vòng lặp

Với các phép sau, hãy cho biết là map, reduction, scan, gather hay scatter; giải thích liệu các lần lặp độc lập không:

1. `out[i] = a[i] * 2`.
2. `total += a[i]`.
3. `out[i] = out[i-1] + a[i]`.
4. `out[i] = data[indices[i]]`.
5. `data[indices[i]] += delta[i]`.

**Tiêu chí đạt:** nhận ra phụ thuộc của scan và nguy cơ trùng địa chỉ ghi ở scatter; không kết luận chỉ dựa vào chỉ số `i`.

### Bài tập B — Kiểm tra alias

Xét hàm `out[i] = in[i] + 1`. Thử ba lời gọi: hai buffer tách biệt, `out == in` và `out = in + 1` trong cùng buffer. Viết output mong đợi của scalar loop và quyết định phiên bản nào được hợp đồng SIMD không overlap cho phép.

**Tiêu chí đạt:** nêu rõ trường hợp in-place có thể đúng theo phần tử nhưng shifted overlap tạo phụ thuộc giữa lần lặp; không dùng giả định alias sai.

### Bài tập C — AoS và SoA

Tạo 100.000 particle có các trường `x, y, vx, vy, active`; viết hai kernel cùng cập nhật một bước. Thử tỷ lệ active 1%, 50% và 99%. So sánh trạng thái sau cập nhật trước khi ghi thời gian.

**Tiêu chí đạt:** test correctness đạt, cùng dữ liệu/`dt`, báo cả chi phí tạo SoA nếu dùng trong pipeline thật.

### Bài tập D — Row-major và stride

Tạo ma trận `4096 × 4096` lưu row-major; đo vòng lặp tổng theo hàng và theo cột. Giải thích cache line, stride, working set và việc đổi thứ tự phép cộng ảnh hưởng thế nào nếu chuyển sang floating-point.

**Tiêu chí đạt:** không nói hai loop hoàn toàn giống ngữ nghĩa số học float theo bit; diễn giải kết quả có thông tin CPU và compiler.

### Bài tập E — Tail và vector width

Viết một phép cộng mảng xử lý theo nhóm bốn phần tử với scalar tail. Kiểm thử `N = 0, 1, 2, 3, 4, 5, 7, 8, 9`, cả input/output khác vùng và in-place nếu hợp đồng có hỗ trợ.

**Tiêu chí đạt:** không đọc/ghi vượt `N`, không bỏ sót phần tử và kết quả giống scalar reference.

### Bài tập F — Reduction và sai số

Cho dãy `[1e20, 1, -1e20, 3]` theo một kiểu floating-point phù hợp. Tính tổng theo các thứ tự khác nhau và quan sát sai số. Thiết kế test so sánh dùng absolute/relative tolerance, giải thích giới hạn của hai loại tolerance gần 0 hoặc khi dữ liệu có NaN.

**Tiêu chí đạt:** không giả định mọi cách reduction đều bit-identical; nêu khi nào cần thuật toán tái lập xác định.

### Bài tập G — Compiler report và bottleneck

Biên dịch `addArrays` và `updateActive` với tối ưu phù hợp; xem remark auto-vectorization. Đo các mảng nhỏ và lớn hơn LLC, theo dõi thời gian/throughput. Nếu có profiler, ghi cache miss hoặc memory bandwidth.

**Tiêu chí đạt:** giải thích bằng bằng chứng thay vì đoán từ mã nguồn; không tự khẳng định SIMD mang lại tốc độ gấp số lane.

### Bài tập H — Chọn tối ưu theo toàn quy trình

Một batch có thời gian: load 40 ms, transform 30 ms, compute 10 ms, write 120 ms. Giả sử SIMD làm compute giảm từ 10 xuống 2 ms. Tính tổng thời gian trước/sau trong mô hình tuần tự và mức cải thiện. Đề xuất hai vùng khác nên đo trước khi tối ưu thêm.

**Gợi ý kiểm tra:** trước `200 ms`, sau `192 ms`, speedup `200/192 ≈ 1,042` lần; giảm thời gian 4%. Không đồng nhất với speedup kernel 5 lần.

## 24. Checklist tự đánh giá

- [ ] Biết vì sao một vòng lặp đơn giản giúp mô tả phép xử lý tường minh.
- [ ] Phân biệt scalar, SIMD, unrolling, batching và multi-threading.
- [ ] Hiểu các lane của SIMD và giới hạn phụ thuộc ISA/kiểu dữ liệu.
- [ ] Đặt rõ hợp đồng kích thước, quyền sở hữu và aliasing trước khi tối ưu.
- [ ] Nhận diện spatial/temporal locality, stride và pointer chasing.
- [ ] Biết chọn AoS, SoA hoặc hot–cold split theo trường được sử dụng.
- [ ] Phân biệt vòng lặp độc lập và loop-carried dependency.
- [ ] Hiểu tại sao shifted overlap có thể ngăn auto-vectorization.
- [ ] Không thay một nhánh kiểm tra bounds bằng truy cập vô điều kiện nguy hiểm.
- [ ] Phân biệt map, filter, reduce, scan, gather và scatter.
- [ ] Nhận ra trùng đích scatter và yêu cầu reduction/atomic hoặc thứ tự.
- [ ] Biết phép cộng floating-point có thể đổi kết quả khi reorder.
- [ ] Đánh giá được loop fusion, fission, unroll và blocking theo phụ thuộc và số đo.
- [ ] Xử lý đúng tail, alignment và dữ liệu có kích thước không chia hết lane.
- [ ] Biết đọc compiler remark thay vì tin rằng `for` luôn thành SIMD.
- [ ] Phân biệt compute-bound, bandwidth-bound và latency-bound.
- [ ] Benchmark trên cùng input/output, có warm-up, nhiều lượt và checksum.
- [ ] Tính cả chi phí xây/chuyển layout và hiệu năng end-to-end.
- [ ] Không hy sinh hợp đồng dữ liệu, độ chính xác hoặc an toàn bộ nhớ chỉ vì tăng tốc.

## Kết luận

Một **vòng lặp đơn giản** là điểm khởi đầu tốt cho xử lý dữ liệu hiệu quả vì nó làm rõ dữ liệu nào được đọc, phép tính nào được áp dụng và phần tử nào được ghi. CPU/compiler có thể tận dụng những vòng lặp này để cải thiện tính cục bộ, prefetch, unrolling và **SIMD**, nhưng chỉ khi các điều kiện về phụ thuộc dữ liệu, aliasing, quyền sở hữu bộ nhớ, nhánh, thứ tự và an toàn truy cập cho phép.

Trong lập trình lấy dữ liệu làm trung tâm, mục tiêu không phải biến mọi vòng lặp thành intrinsic vector mà là **biểu diễn hợp đồng rõ, giữ phép xử lý dễ kiểm thử và bố trí dữ liệu phù hợp với workload**. Hãy viết phiên bản scalar đúng trước, dùng công cụ kiểm tra auto-vectorization, đo cache/băng thông trên máy thật, rồi chọn các thay đổi cải thiện **toàn bộ công việc** mà không làm sai dữ liệu.
