# Phụ thuộc giữa các lần lặp và trở ngại cho vector hóa

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn rõ ràng và các phép xử lý thường được tổ chức thành những vòng lặp trên mảng hoặc các khối bản ghi. Khi một vòng lặp thực hiện cùng một phép tính trên nhiều phần tử, CPU có thể dùng **SIMD** (*Single Instruction, Multiple Data*): một lệnh xử lý nhiều giá trị cùng kiểu trong các *lane* của thanh ghi vector. Tuy nhiên, **không phải vòng lặp nhìn giống phép tính hàng loạt nào cũng có thể vector hóa mà vẫn giữ đúng kết quả**.

Trở ngại quan trọng là **phụ thuộc giữa các lần lặp** (*loop-carried dependence*): iteration hiện tại phải quan sát một giá trị được đọc hoặc ghi bởi iteration khác. Ngoài phụ thuộc dữ liệu, trình biên dịch còn phải cân nhắc aliasing, nhánh điều kiện, truy cập gián tiếp, thứ tự ngoại lệ, chính xác dấu phẩy động và khả năng sinh mã vector có lợi trên phần cứng thực tế.

Bài học thuộc chương **Vòng lặp và SIMD**, giúp người học nhận biết các phụ thuộc, phân biệt tính **hợp lệ** của biến đổi với **lợi ích hiệu năng**, và chọn phương án xử lý an toàn trong bối cảnh DOP: tách dữ liệu khỏi logic, hạn chế trạng thái biến đổi khó kiểm soát, tận dụng tính cục bộ, AoS/SoA, ECS và xử lý theo lô khi phù hợp.

> **Nguyên tắc:** Muốn vector hóa một vòng lặp, trước tiên cần chứng minh các phép xử lý có thể diễn ra song song hoặc được tổ chức lại theo một quy tắc tương đương. Sau đó mới đo xem vector hóa có nhanh hơn hay không. Một vòng lặp có dependency không tự động là thiết kế tồi; có những thuật toán vốn cần thông tin tuần tự.

## 1. SIMD xử lý nhiều phần tử như thế nào?

Hình dung một phép nhân trên bốn phần tử cùng lúc:

```text
Scalar (minh họa tuần tự):
  y[0] = x[0] * scale
  y[1] = x[1] * scale
  y[2] = x[2] * scale
  y[3] = x[3] * scale

SIMD (minh họa vector có 4 lane):
  x:      [x0, x1, x2, x3]
  scale:  [ s,  s,  s,  s]
             │ nhân theo lane
  y:      [y0, y1, y2, y3]
```

Mỗi `y[i]` chỉ phụ thuộc `x[i]` và `scale`; tính `y[2]` không cần chờ kết quả `y[1]`. Đây là tính chất **độc lập theo phần tử** mà nhiều vòng lặp SIMD tận dụng.

SIMD không đồng nghĩa tự động chạy nhiều luồng CPU: các lane trong một lệnh vector khác với các luồng được hệ điều hành lập lịch. Một phép xử lý có thể vừa vector hóa trong từng luồng vừa chia dữ liệu ra nhiều luồng, nhưng hai mức song song có cơ chế và chi phí riêng.

**Bề rộng vector** cũng không phải con số cố định cho mọi máy. Các tập lệnh, kiểu phần tử và mô hình vector có độ rộng cố định hoặc biến thiên khác nhau. Chẳng hạn, một thanh ghi 256 bit *có thể* chứa tám số `float` 32 bit, nhưng điều đó không bảo đảm compiler tạo lệnh xử lý tám phần tử hay vòng lặp chạy nhanh gấp tám lần.

## 2. Vòng lặp độc lập: cơ sở để vector hóa

Ví dụ mô phỏng chuyển động bằng các mảng tọa độ và vận tốc:

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

std::vector<float> calculateNextX(
    const std::vector<float>& x,
    const std::vector<float>& vx,
    float dt
) {
    if (x.size() != vx.size()) {
        throw std::invalid_argument("Kich thuoc mang khong khop");
    }

    std::vector<float> next(x.size());
    for (std::size_t i = 0; i < x.size(); ++i) {
        next[i] = x[i] + vx[i] * dt;
    }
    return next;
}
```

Trong ví dụ này, `x` và `vx` chỉ được đọc, `next[i]` là vị trí ghi riêng cho iteration i, còn `dt` là tham số tường minh. Không iteration nào cần đọc kết quả `next[j]` của iteration khác. Một trình biên dịch tối ưu **có thể** vector hóa phần tính toán nếu điều kiện về kiểu, truy cập và chi phí thực thi thuận lợi.

Hàm trả giá trị mới thay vì sửa nguồn, phù hợp với việc tách phép biến đổi khỏi bộ chứa dữ liệu. Tuy nhiên, cấp phát `next` có chi phí; trên đường nóng, một API ghi vào bộ đệm đích có quyền sở hữu rõ có thể tiết kiệm cấp phát. Đổi sang ghi tại chỗ đòi hỏi xem lại các quan hệ đọc/ghi và aliasing trước khi kết luận vẫn an toàn.

```mermaid
flowchart TD
    A[Dữ liệu đầu vào và hợp đồng] --> B{Iteration có dùng kết quả của iteration khác?}
    B -->|Không| C[Ứng viên cho vector hóa]
    B -->|Có| D[Phân tích RAW / WAR / WAW / reduction]
    D --> E{Có biến đổi tương đương?}
    E -->|Có| C
    E -->|Không| F[Giữ thứ tự hoặc chọn thuật toán khác]
    C --> G[Kiểm tra aliasing, điều khiển, số học, bố trí]
    G --> H[Kiểm thử tính đúng và đo hiệu năng]
```

## 3. Phụ thuộc giữa các lần lặp là gì?

Gọi mỗi lượt thực hiện phần thân vòng lặp tại chỉ số i là **iteration i**. Phụ thuộc dữ liệu liên iteration xuất hiện khi ít nhất hai iteration truy cập **cùng một vị trí bộ nhớ**, trong đó có một truy cập ghi, và thứ tự những truy cập đó có ý nghĩa với kết quả.

Ta thường phân biệt ba quan hệ:

| Loại | Ký hiệu | Tình huống | Vì sao cần chú ý |
|---|---|---|---|
| **Phụ thuộc thực / luồng dữ liệu** (*true/flow*) | **RAW** (*Read After Write*) | Iteration sau đọc kết quả iteration trước vừa ghi. | Thường không thể thực hiện iteration sau trước khi dữ liệu sẵn sàng. |
| **Phản phụ thuộc** (*anti*) | **WAR** (*Write After Read*) | Iteration sau ghi vào vị trí iteration trước còn cần đọc. | Đổi thứ tự có thể ghi đè giá trị chưa được đọc. |
| **Phụ thuộc đầu ra** (*output*) | **WAW** (*Write After Write*) | Nhiều iteration ghi vào cùng vị trí. | Giá trị cuối có thể phụ thuộc thứ tự ghi. |

**Read After Read (RAR)** chỉ có đọc chung dữ liệu nên thông thường **không tạo phụ thuộc dữ liệu cần bảo toàn thứ tự**. Tuy nhiên, nếu truy cập có side effect, volatile hoặc đồng bộ đặc biệt, vẫn phải xét ngữ nghĩa chương trình, không coi mọi thao tác “đọc” đều vô hại.

Một điểm rất quan trọng: **phụ thuộc trong cùng một iteration không đồng nghĩa phụ thuộc giữa các iteration**. Ví dụ `const t = x[i] * 2; y[i] = t + 1;` có thứ tự tính trong iteration i nhưng các iteration khác nhau vẫn độc lập.

### Khoảng cách phụ thuộc

Nếu iteration i ghi `a[i]` và iteration `i+1` đọc `a[i]`, khoảng cách phụ thuộc là 1. Khoảng cách có thể lớn hơn; ví dụ iteration `i+4` đọc kết quả từ i. Khoảng cách này ảnh hưởng chiến lược song song hóa, nhưng **không đủ một mình để chứng minh có thể vector hóa**: còn phải xét chiều phụ thuộc, miền chỉ số, nhánh và truy cập khác trong vòng lặp.

## 4. RAW: phép truy hồi cần kết quả iteration trước

Ví dụ tính một chuỗi trạng thái bằng phép truy hồi:

```cpp
// state[0] là giá trị ban đầu đã có.
// Mỗi trạng thái mới phụ thuộc trực tiếp trạng thái trước.
for (std::size_t i = 1; i < state.size(); ++i) {
    state[i] = state[i - 1] * decay + input[i];
}
```

Iteration i đọc `state[i-1]`, nhưng đó chính là giá trị đã được iteration `i-1` ghi. Nếu hai iteration chạy đồng thời mà iteration i đọc trạng thái cũ, kết quả sẽ sai. Đây là phụ thuộc **RAW giữa các iteration**, khoảng cách 1.

```text
Iteration 1:  state[1] <- f(state[0], input[1])
                         |
                         v
Iteration 2:  state[2] <- f(state[1], input[2])
                         |
                         v
Iteration 3:  state[3] <- f(state[2], input[3])

Đường truyền dữ liệu phải đi theo thứ tự 1 -> 2 -> 3.
```

Một phép phổ biến có cấu trúc phụ thuộc tương tự là **tổng tiền tố** (*prefix sum*):

```cpp
for (std::size_t i = 1; i < values.size(); ++i) {
    values[i] += values[i - 1];
}
```

Sau vòng lặp, `values[i]` chứa tổng từ phần tử đầu đến i. Không thể thay đơn giản bằng bốn lane cùng thực hiện `values[i] += values[i-1]` trên **cùng trạng thái chưa cập nhật** mà giữ nguyên kết quả tuần tự.

### Chuyển sang đọc một snapshot có giống thuật toán cũ không?

```cpp
for (std::size_t i = 1; i < previous.size(); ++i) {
    next[i] = previous[i - 1] * decay + input[i];
}
```

Với điều kiện `previous`, `next` và `input` là những vùng dữ liệu độc lập theo hợp đồng, mỗi `next[i]` có thể được tính riêng. **Nhưng đây không còn là phép truy hồi trong cùng một dãy**: mọi iteration đều đọc ảnh chụp `previous`, không đọc kết quả iteration trước vừa tạo. Đây là một **thuật toán khác** trừ khi yêu cầu nghiệp vụ vốn mô tả việc cập nhật toàn bộ trạng thái từ snapshot của bước thời gian trước.

Khi cần prefix sum thật sự, có những **thuật toán parallel scan** sử dụng nhiều giai đoạn và phép kết hợp phù hợp. Chúng không phải là việc bỏ qua dependency, mà là **tổ chức lại dependency** để thực hiện một phần công việc song song. Một số biến thể work-efficient có O(n) công việc và O(log n) độ sâu song song, nhưng cần thêm đồng bộ/bộ nhớ; kiểu số và quy tắc tràn hay làm tròn phải được xác định.

## 5. WAR và WAW: thứ tự ghi cũng có thể cản trở

**WAR** xảy ra khi một iteration cần đọc giá trị gốc trước khi iteration khác ghi đè vị trí ấy. Ví dụ dịch phần tử sang trái bằng thao tác tại chỗ:

```cpp
// Ví dụ sử dụng giá trị ban đầu của a[i+1].
for (std::size_t i = 0; i + 1 < a.size(); ++i) {
    a[i] = a[i + 1];
}
```

Iteration i đọc `a[i+1]`, còn iteration `i+1` sẽ ghi vào `a[i+1]`. Thứ tự **đọc trước khi ghi** phải được bảo toàn. Một số phép dịch như ví dụ này vẫn có thể được compiler tối ưu bằng cách nạp trước hoặc dùng thao tác sao chép vùng nhớ có ngữ nghĩa phù hợp; **WAR không có nghĩa vòng lặp chắc chắn không thể vector hóa**. Nó có nghĩa không được tùy tiện đổi lịch truy cập làm thay đổi dữ liệu quan sát được.

**WAW** thường gặp khi vị trí ghi được xác định gián tiếp:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    output[index[i]] = measurement[i];
}
```

Nếu `index[2] == index[7]`, iteration 2 và 7 cùng ghi một ô. Theo vòng lặp tuần tự, lượt ghi sau có thể quyết định giá trị cuối. Cho nhiều lane ghi tự do có thể tạo kết quả khác hoặc data race khi thực thi song song. Chỉ có thể bỏ qua ràng buộc thứ tự nếu hợp đồng đảm bảo các `index[i]` phân biệt hoặc thay đổi thuật toán theo một quy tắc kết hợp đã xác định.

Trường hợp `output[index[i]] += measurement[i]` còn phức tạp hơn vì nó là **read-modify-write**. Hai iteration cùng chỉ số không chỉ ghi đè mà còn cần bảo toàn mọi phép cộng. Atomic, gom nhóm hoặc bộ đệm cục bộ có thể giải quyết tính đúng, nhưng mỗi lựa chọn có chi phí và các vấn đề số học riêng.

## 6. Reduction: dependency có thể tái cấu trúc

Một phép tính tổng tuần tự chứa phụ thuộc qua biến tích lũy:

```cpp
double sum = 0.0;
for (std::size_t i = 0; i < values.size(); ++i) {
    sum += values[i];
}
```

Iteration i+1 phải đọc `sum` vừa được iteration i cập nhật. Tuy vậy, đây là dạng phụ thuộc **reduction**. Ta có thể giữ một tổng riêng cho từng lane hoặc từng khối, rồi gộp các tổng lại:

```text
Lane 0: x0 + x4 + x8  + ... = s0
Lane 1: x1 + x5 + x9  + ... = s1
Lane 2: x2 + x6 + x10 + ... = s2
Lane 3: x3 + x7 + x11 + ... = s3

Sau đó: combine(s0, s1, s2, s3)
```

**Điều kiện then chốt là phép kết hợp có ngữ nghĩa cho phép nhóm lại.** Với số nguyên không tràn trong miền quy định, phép cộng có thể được nhóm theo cách phù hợp. Với số thực IEEE 754, `(a + b) + c` có thể khác `a + (b + c)` do làm tròn; đổi thứ tự cộng có thể đổi vài bit hoặc nhiều hơn với dữ liệu đặc biệt. Compiler có thể không vector hóa phép tổng dưới chế độ yêu cầu giữ chặt thứ tự số học, hoặc cần các tùy chọn tối ưu cho phép tái kết hợp.

Đừng bật tùy chọn nới lỏng số học chỉ để đạt SIMD nếu ứng dụng yêu cầu kết quả **bitwise reproducible**, xử lý `NaN`/`Infinity` đặc biệt hoặc có quy tắc tính toán nghiêm ngặt. Nếu kết quả cho phép sai số, hãy **công bố dung sai** và kiểm thử cả trường hợp triệt tiêu lớn, tổng nhiều phần tử và số rất lớn/rất nhỏ. Với phép cộng tiền tệ hoặc bộ đếm, nên chọn kiểu và quy tắc chống tràn phù hợp hợp đồng.

Các reduction khác gồm `min`, `max`, đếm theo điều kiện và các phép tổng hợp có cấu trúc kết hợp. Nhưng `min/max` với `NaN`, thứ tự ưu tiên khi bằng nhau, hoặc tính nhất quán trên nhiều kiến trúc có thể cần quy tắc rõ hơn phép toán nhìn thấy ở mã.

## 7. Aliasing: không biết hai con trỏ có trỏ cùng vùng nhớ không

Đôi khi từng phép tính theo chỉ số có vẻ độc lập, nhưng **đầu vào và đầu ra có thể chồng lấn**. Ví dụ:

```cpp
void scaleValues(const float* input, float* output,
                 std::size_t n, float scale) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * scale;
    }
}
```

Nếu `input` và `output` là hai vùng không chồng lấn, các iteration độc lập. Nếu trùng hoàn toàn (`output == input`), mỗi iteration vẫn chỉ đọc và ghi **cùng phần tử i**; với ví dụ này, thay đổi tại chỗ là hợp lệ. Nhưng nếu người gọi truyền `output = input + 1` và có đủ vùng nhớ hợp lệ, thì:

```text
Iteration 0 đọc input[0], rồi ghi input[1].
Iteration 1 đọc input[1] (đã bị iteration 0 thay đổi).
Iteration 2 đọc input[2] (đã bị iteration 1 thay đổi).
```

Lúc này vòng lặp có phụ thuộc RAW do **vùng nhớ chồng lấn lệch chỉ số**, dù biểu thức luôn dùng `input[i]` và `output[i]`. Nếu compiler không chứng minh được quan hệ con trỏ, nó có thể giữ vòng scalar hoặc sinh kiểm tra chồng lấn tại runtime rồi chọn đường vector phù hợp.

Các cách xử lý:

1. **Quy định hợp đồng bộ đệm:** đầu vào và đầu ra không chồng lấn, hoặc chỉ cho phép cập nhật chính xác cùng một vùng nếu thuật toán hỗ trợ.
2. **Sở hữu bộ nhớ rõ ràng:** ở DOP, lớp điều phối cấp/giữ buffer và cung cấp cho kernel theo một ràng buộc đã kiểm tra.
3. **Dùng ngôn ngữ/công cụ thích hợp:** một số trình biên dịch hỗ trợ `restrict` hoặc cơ chế tương tự để biểu đạt không alias, nhưng đó không phải từ khóa C++17 tiêu chuẩn; khai báo sai tiền điều kiện có thể làm hành vi không xác định. Không nên thêm `restrict` theo thói quen.
4. **Chọn thuật toán chịu được overlap:** nếu yêu cầu thật sự cần sao chép vùng chồng lấn, thiết kế thứ tự xử lý hoặc dùng primitive có ngữ nghĩa phù hợp như `memmove` cho bộ nhớ dạng byte/trivially copyable trong tình huống tương ứng.

Aliasing cho thấy **hợp đồng dữ liệu không chỉ là kiểu trường**: còn có hợp đồng về **quyền sở hữu, vùng nhớ được phép ghi và quan hệ chồng lấn**.

## 8. Scatter, histogram và truy cập gián tiếp

Không phải mọi phụ thuộc có thể xác định bằng mắt từ chỉ số vòng lặp. Với **gather**, vòng lặp đọc `source[index[i]]`; nếu nguồn chỉ đọc, nhiều iteration có thể đọc cùng một giá trị mà không xung đột ghi. Gather vẫn có thể chậm vì truy cập bộ nhớ phân tán và cache miss.

Với **scatter**, vị trí đích có thể trùng:

```cpp
// category[i] là chỉ số nhóm nằm trong [0, binCount).
for (std::size_t i = 0; i < samples.size(); ++i) {
    histogram[category[i]] += 1;
}
```

Nếu nhiều mẫu thuộc cùng nhóm, nhiều iteration cùng tăng một phần tử histogram: vừa có phụ thuộc read-modify-write vừa có nguy cơ tranh chấp. **Không được** cho nhiều luồng cập nhật `histogram` thường mà thiếu đồng bộ. Với SIMD, các lane cũng có thể ghi vào cùng địa chỉ, nên cần kế hoạch xử lý xung đột.

Một hướng đi là tạo **histogram cục bộ cho từng luồng/khối** rồi gộp lại:

```text
Batch 0 -> histogram_local_0[0..g-1]
Batch 1 -> histogram_local_1[0..g-1]
Batch 2 -> histogram_local_2[0..g-1]

Kết thúc pha: histogram_final[b] = tổng histogram_local_t[b]
```

Với bộ đếm nguyên, cần kiểm tra miền để tránh tràn khi hợp nhất. Bộ nhớ phụ khoảng O(g × p) cho g nhóm và p bộ tổng hợp cục bộ, chưa kể cấu trúc quản lý. Nếu g rất lớn hoặc các nhóm rất thưa, bảng băm cục bộ có thể phù hợp hơn mảng đặc. Atomic increment có thể giúp bảo vệ tính đúng trong một số thiết kế, nhưng tranh chấp cao có thể làm giảm thông lượng. Không có một chiến lược tối ưu cho mọi phân bố chỉ số.

**Khác nhau giữa đúng và nhanh:** phân nhóm/privatization làm thay đổi chi phí bộ nhớ và giai đoạn hợp nhất để giảm tranh chấp; nó không tự thay đổi đơn vị dữ liệu được đếm. Nếu phải đếm **entity duy nhất** thay vì sự kiện, cần thêm quy tắc khử trùng, không thể chỉ gộp histogram bằng cách cộng số sự kiện.

## 9. Nhánh điều kiện, kết thúc sớm và mặt nạ SIMD

Vòng lặp không có phụ thuộc ghi chéo vẫn có thể khó vector hóa nếu các lane làm công việc khác nhau:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    if (active[i] != 0) {
        nextX[i] = x[i] + vx[i] * dt;
    } else {
        nextX[i] = x[i];
    }
}
```

Mỗi kết quả vẫn chỉ phụ thuộc phần tử i. Trình biên dịch hoặc thư viện SIMD có thể dùng **mask** để chọn giá trị ứng với từng lane thay vì tách nhánh tuần tự, nếu kiểu dữ liệu, tập lệnh và chi phí phù hợp. Tuy nhiên, mask không tự giải quyết mọi vấn đề: nếu nhánh chứa gọi I/O, cấp phát, ngoại lệ hoặc ghi tới địa chỉ không hợp lệ, không thể tùy tiện tính cả hai nhánh rồi chọn kết quả.

**Kết thúc sớm** cũng cần phân tích. Ví dụ:

```cpp
for (std::size_t i = 0; i < n; ++i) {
    if (values[i] < 0.0f) {
        firstNegative = i;
        break;
    }
}
```

Hợp đồng yêu cầu **vị trí âm đầu tiên**, không chỉ “có giá trị âm”. Một giải pháp SIMD có thể kiểm tra từng block và xác định lane đầu tiên âm trong block sớm nhất, nhưng vẫn phải bảo toàn việc chọn chỉ số nhỏ nhất. Nếu phép kiểm tra có side effect hoặc việc đọc phần tử sau điểm dừng bị cấm, cách vector hóa phải tuân thủ ràng buộc đó.

Một số thuật toán còn có số vòng lặp phụ thuộc dữ liệu, chẳng hạn “lặp tới khi hội tụ”. Những vòng lặp ấy không có cùng số bước cho mọi lane; cần thiết kế mask tiến trình, compaction hoặc cách chia việc phù hợp, và chi phí điều phối có thể lớn hơn lợi ích SIMD.

## 10. Bố trí dữ liệu, cache và cơ hội vector hóa

**Độc lập về dependency là điều kiện cần, không phải điều kiện đủ để có tốc độ cao.** Khi tính `position += velocity × dt` cho rất nhiều thực thể, cách bố trí dữ liệu quyết định CPU đọc bao nhiêu byte hữu ích:

| Biểu diễn | Đặc điểm khi quét cùng một trường | Hệ quả cho SIMD |
|---|---|---|
| **AoS** (*Array of Structures*) | Nhiều trường nằm trong một bản ghi; quét riêng `x` có bước nhảy theo kích thước bản ghi. | Có thể phải tách/gather giá trị; thuận tiện nếu kernel dùng hầu hết trường cùng entity. |
| **SoA** (*Structure of Arrays*) | Mỗi trường có một mảng liên tiếp. | Thường dễ tạo phép tính theo lane cho vài cột số; phải giữ các cột cùng chỉ số thuộc cùng entity. |
| **AoSoA** (*Array of Structures of Arrays*) | Các nhóm nhỏ chứa mảng theo cột. | Có thể xử lý SIMD theo block; phải xử lý lane hợp lệ của block cuối. |

Trong **ECS**, Movement System có thể chỉ cần `Position` và `Velocity`, không cần tải `Health`, `Texture` hay dữ liệu AI. Lưu component thành những cột/chunk phù hợp có thể giảm dữ liệu vô ích trong vòng lặp nóng. Nhưng **ECS không đồng nghĩa SIMD**, cũng không bảo đảm code được vector hóa: query, aliasing, đọc/ghi giữa system, cập nhật cấu trúc và sự phân bố dữ liệu vẫn ảnh hưởng hiệu năng.

**Tính cục bộ bộ nhớ** và **phụ thuộc giữa iteration** là hai trục khác nhau. Một vòng lặp trên `float[]` liên tục có thể có cache locality tốt nhưng vẫn chứa recurrence `a[i] += a[i-1]`. Ngược lại, một vòng lặp hoàn toàn độc lập có thể đọc các địa chỉ ngẫu nhiên dẫn đến cache miss cao. Phải phân tích cả hai.

### Gộp hay tách vòng lặp?

**Loop fusion** có thể giữ một giá trị trung gian trong thanh ghi/cache để dùng ngay cho phép tính tiếp theo. Nhưng fusion có thể đưa thêm nhánh hoặc phụ thuộc vào vòng lặp vốn độc lập, tăng số giá trị sống và gây áp lực thanh ghi. **Loop fission** tách vòng lặp đôi khi giúp compiler tạo SIMD tốt hơn khi mỗi bước chỉ xử lý một cột. **Tiling/blocking** giúp xử lý những vùng vừa với cache; nó không tự xóa các dependency không hợp lệ.

Chỉ gộp/tách sau khi đã kiểm tra ngữ nghĩa và chi phí. Hai vòng lặp có cùng giới hạn chỉ số chưa chắc có thể gộp nếu vòng sau cần dữ liệu của iteration tương lai, hoặc nếu thứ tự tác dụng phụ phải được giữ.

## 11. Khi nào nên đổi thuật toán thay vì ép compiler vector hóa?

Những biến đổi hữu ích thường **tái cấu trúc dependency** thay vì che giấu nó:

| Vấn đề | Phương án đáng cân nhắc | Điều phải giữ đúng |
|---|---|---|
| Recurrence/prefix sum | Parallel scan hoặc chia khối với pha truyền tổng giữa khối | Thứ tự và quy tắc kết hợp số học. |
| Reduction một biến | Tổng cục bộ theo lane/khối, sau đó gộp | Miền số, tràn và dung sai làm tròn. |
| Histogram nhiều ghi cùng bin | Histogram cục bộ theo worker rồi hợp nhất; hoặc atomic | Không mất lần đếm, không tràn bộ đếm. |
| Aliasing chưa rõ | Hợp đồng không chồng lấn, buffer riêng hoặc runtime alias guard | Quan hệ đọc/ghi quan sát được. |
| Nhiều nhánh độc lập | Mask SIMD, phân nhóm active hoặc xử lý theo pha | Không thực thi tác dụng phụ của nhánh bị bỏ qua. |
| Truy cập ngẫu nhiên | Sắp/gom theo khóa, cache blocking, cải thiện chỉ mục | Giữ liên kết giữa ID và dữ liệu, thứ tự khi cần. |
| Vòng lặp dài với nhiều tác vụ | Loop fission hoặc pipeline theo block | Không làm đổi dependency và thứ tự hiệu ứng. |

Mỗi phương án có chi phí mới: scan cần nhiều pha, histogram cục bộ tốn RAM, gom nhóm có thể cần sắp xếp hoặc xây chỉ mục, mask có thể tính nhiều hơn số phần tử thực sự hoạt động. Một giải pháp **hợp lệ** có thể vẫn **chậm hơn bản scalar đơn giản** trên dữ liệu nhỏ.

## 12. Đọc phản hồi vectorization từ compiler

Đừng kết luận một vòng lặp được vector hóa chỉ vì mã nguồn trông đơn giản. Nhiều compiler hỗ trợ **báo cáo tối ưu hóa** để cho biết vòng lặp nào được vector hóa hoặc bỏ qua và, đôi khi, lý do. Ví dụ các cờ thường gặp (phụ thuộc phiên bản toolchain):

```text
GCC (ví dụ):
  g++ -O3 -fopt-info-vec-optimized -fopt-info-vec-missed main.cpp

Clang (ví dụ):
  clang++ -O3 -Rpass=loop-vectorize \
    -Rpass-missed=loop-vectorize main.cpp
```

Thông báo có thể nhắc tới loop-carried dependence, unsafe memory dependence, unknown pointer aliasing, function call, control flow hoặc việc vector hóa **không đáng lợi** theo mô hình chi phí. Không nên xem một báo cáo là bằng chứng hoàn chỉnh: compiler có thể vector hóa bằng nhiều chiến lược, kể cả kiểm tra điều kiện tại runtime, còn tốc độ thực tế phụ thuộc bộ nhớ và dữ liệu.

Một quy trình hữu ích là quan sát ba tầng:

1. **Mã nguồn và hợp đồng:** hiểu độc lập iteration, aliasing và phạm vi dữ liệu.
2. **Báo cáo tối ưu/mã máy:** xác nhận đường vector, đường scalar dự phòng, kích thước lane và các phép gather/scatter/mask nếu công cụ cho phép.
3. **Đo hiệu năng thật:** benchmark trên CPU mục tiêu, với dữ liệu đại diện và cả chi phí chuẩn bị/chuyển đổi bộ đệm.

Không nên thêm cờ ép vector hóa, pragma hoặc intrinsic khi chưa chứng minh an toàn. Chúng có thể làm code khó bảo trì và phụ thuộc nền tảng; trình biên dịch tự động thường là điểm xuất phát phù hợp cho vòng lặp đơn giản.

## 13. Kiểm thử tính đúng trước khi đo tốc độ

Khi biến đổi một vòng scalar thành SIMD, cần xác nhận **hợp đồng đầu ra** chứ không chỉ quan sát không có crash. Một bảng kiểm tra tối thiểu:

| Dữ liệu/tình huống | Điều cần kiểm tra |
|---|---|
| Mảng rỗng và một phần tử | Không đọc/ghi vượt biên; kết quả theo quy tắc rỗng. |
| Số phần tử không chia hết cho số lane SIMD | Xử lý đúng *tail* và mask cuối, không tính lane thừa. |
| Chồng lấn bộ nhớ đầu vào–đầu ra | Hợp đồng cho phép tình huống nào thì kiểm đúng tình huống đó. |
| Chỉ số scatter bị trùng | Giữ đúng thứ tự hoặc phép kết hợp đã công bố, không mất dữ liệu. |
| Trường hợp `active` toàn 0, toàn 1, phân bố ngẫu nhiên | Không bỏ sót hay ghi nhầm lane. |
| Số âm, số rất lớn/nhỏ, `NaN`, `Infinity` | Xử lý theo hợp đồng số học; không tự đổi chính sách giá trị. |
| Biên kiểu số nguyên và bộ đếm | Không xảy ra tràn ngoài miền đã quy định. |
| Tập dữ liệu nhiều luồng | Không có data race; thứ tự quan sát được đúng yêu cầu. |

**Baseline** nên là phiên bản scalar được tin cậy, với dữ liệu đầu vào cố định. So sánh đầu ra theo đúng quy tắc: số nguyên có thể yêu cầu bằng tuyệt đối; số thực có thể cần sai số tuyệt đối/tương đối khi thuật toán và hợp đồng cho phép đổi thứ tự. Nếu yêu cầu tính xác định từng bit, kiểm thử bằng sai số nhỏ là **chưa đủ**.

Đối với hệ thống ECS hoặc batch, cũng cần kiểm tra rằng dữ liệu cùng chỉ số ở các cột SoA/AoSoA vẫn thuộc cùng entity, xử lý đúng lane chưa sử dụng và việc đổi lịch system không làm khác thời điểm cập nhật. Các lỗi **đúng kiểu nhưng sai quan hệ dữ liệu** đặc biệt nguy hiểm vì có thể không gây exception.

## 14. Benchmark: tính cả chi phí và không nhầm hợp lệ với nhanh

Khi đã có thuật toán đúng, hãy đặt câu hỏi hiệu năng cụ thể: vòng lặp bị giới hạn bởi băng thông bộ nhớ, cache miss, số phép tính hay chi phí điều phối? Một phương án đo công bằng:

1. **Giữ cùng hợp đồng:** phiên bản scalar và vector dùng cùng kiểu, đơn vị, input, phép biến đổi và quy tắc sai số; không âm thầm bỏ các kiểm tra chỉ ở một phía.
2. **Thử nhiều quy mô:** dữ liệu nằm trong L1/L2, vượt cache cuối và lớn hơn RAM cache thường cho hành vi khác nhau; không kết luận từ một kích thước duy nhất.
3. **Đo kernel và đầu cuối:** tách thời gian vòng lặp khỏi việc tạo typed array, chuyển AoS→SoA, phân nhóm, phân bổ buffer và ghi kết quả cho API.
4. **Kiểm soát môi trường:** dùng cấu hình tối ưu hóa tương đương, chạy nhiều lần, loại tác động của tải nền khi có thể và ghi CPU/toolchain/cờ biên dịch.
5. **Kiểm tra mã máy:** xác nhận đường scalar/SIMD và xem compiler có sinh kiểm tra alias hoặc làm nhiều nhánh phụ không.
6. **Quan sát nhiều chỉ số:** thời gian trung vị và p95, throughput phần tử/giây, bộ nhớ đỉnh, cache miss, branch miss, mức dùng CPU và số byte đọc/ghi nếu công cụ hỗ trợ.
7. **Tính cả độ phức tạp bảo trì:** mã dùng intrinsic hoặc nhiều buffer tạm có thể không đáng đổi nếu lợi ích nhỏ hoặc chỉ xuất hiện trên một CPU hiếm gặp.

| Cách triển khai | Tính đúng | Tốc độ kernel | Bộ nhớ phụ | Chi phí chuyển đổi | Nhận xét |
|---|---|---|---|---|---|
| Scalar trên AoS | Kiểm tra | Đo | Đo | Đo | Baseline dễ đọc |
| Scalar/auto-vector trên SoA | Kiểm tra | Đo | Đo | Đo | Dữ liệu theo cột |
| SIMD với mask | Kiểm tra | Đo | Đo | Đo | Phụ thuộc phân bố nhánh |
| Block/AoSoA | Kiểm tra | Đo | Đo | Đo | Phụ thuộc kích thước block |
| Reduction theo lane/worker | Kiểm tra | Đo | Đo | Đo | Có chi phí hợp nhất |

Bảng không điền tốc độ giả định. Ví dụ, tự vector hóa phép cộng có thể tăng thông lượng kernel nhưng không giảm thời gian API nếu giải mã JSON, truy vấn CSDL hoặc truyền dữ liệu qua mạng mới là điểm nghẽn chính. Tối ưu SIMD phải phục vụ workload thực tế, không phải một vòng benchmark tách khỏi hệ thống.

## 15. Checklist phân tích một vòng lặp

Trước khi viết intrinsics hoặc ép auto-vectorization, lần lượt trả lời:

1. **Dữ liệu nào được đọc/ghi trong mỗi iteration?** Hãy nêu rõ các tập chỉ số và vùng nhớ.
2. **Có RAW, WAR, WAW giữa iteration khác nhau không?** Nếu có, chỉ ra khoảng cách và chiều phụ thuộc.
3. **Có aliasing không được kiểm soát không?** Hợp đồng input/output có cho phép overlap không?
4. **Có reduction hoặc scan đặc biệt không?** Phép kết hợp có thể nhóm lại và vẫn đúng số học không?
5. **Có scatter trùng chỉ số, gọi hàm có side effect, I/O hoặc thứ tự ngoại lệ cần giữ không?**
6. **Có nhánh hoặc số bước không đồng nhất theo lane không?** Mask, phân nhóm hay giữ scalar phù hợp hơn?
7. **Dữ liệu nằm theo AoS, SoA hay AoSoA?** Chi phí gather, cache và chuyển đổi biểu diễn là gì?
8. **Compiler đang làm gì?** Báo cáo và mã máy có xác nhận vector hóa hợp lệ không?
9. **Kết quả còn tương đương không?** Kiểm thử ở biên, tail lane, tràn số và dung sai dấu phẩy động.
10. **Tốc độ thật có cải thiện không?** Benchmark đúng CPU, đúng kích thước và tính cả overhead đầu cuối.

## 16. Bài tập vận dụng

Một hệ thống phân tích và mô phỏng chứa hàng triệu bản ghi vị trí, vận tốc và trạng thái hoạt động. Nhóm muốn áp dụng SIMD cho các vòng lặp dưới đây. Hãy xác định **iteration có độc lập không, loại phụ thuộc nếu có, cách sửa an toàn** và **phép đo cần làm**:

```cpp
// A. Biến đổi độc lập
for (std::size_t i = 0; i < n; ++i)
    nextX[i] = x[i] + vx[i] * dt;

// B. Truy hồi
for (std::size_t i = 1; i < n; ++i)
    state[i] = state[i - 1] + delta[i];

// C. Reduction
for (std::size_t i = 0; i < n; ++i)
    sum += values[i];

// D. Histogram / scatter
for (std::size_t i = 0; i < n; ++i)
    counts[bucket[i]] += 1;
```

1. Với vòng A, những tiền điều kiện nào về chiều dài mảng, aliasing và tính hữu hạn của `dt` giúp kernel an toàn? Nếu `nextX = x + 1` trên cùng buffer, điều gì thay đổi?
2. Với vòng B, vì sao copy `state` sang một mảng `previous` rồi đọc `previous[i-1]` không còn tương đương với truy hồi gốc? Khi nào nên dùng parallel scan?
3. Với vòng C, hãy giải thích cách tạo tổng từng lane rồi hợp nhất; cần xử lý thế nào nếu yêu cầu kết quả dấu phẩy động giống hệt từng bit?
4. Với vòng D, nếu `bucket[2] == bucket[5]`, loại phụ thuộc nào xuất hiện? So sánh atomic update và histogram cục bộ theo khối về tính đúng, bộ nhớ và khả năng tranh chấp.
5. Với một mảng `active`, viết ý tưởng dùng mask để chỉ cập nhật hạt đang hoạt động. Vì sao không được tự động thực thi một nhánh có side effect rồi mới chọn kết quả?
6. Thiết kế benchmark so sánh AoS, SoA, AoSoA và xử lý scalar/SIMD trên dữ liệu nhỏ, vừa và lớn, gồm xác nhận compiler có vector hóa, kiểm thử tail lane và đo thời gian đầu cuối.

**Ghi nhớ:** Vector hóa chỉ an toàn khi các iteration độc lập hoặc phụ thuộc được **tái tổ chức một cách tương đương**. RAW, WAR, WAW, reduction, aliasing, scatter và nhánh điều khiển đặt ra những ràng buộc khác nhau; không thể giải quyết tất cả chỉ bằng việc thay `for` bằng SIMD. Tư duy DOP giúp làm rõ hợp đồng, quyền sở hữu dữ liệu và đường xử lý, còn bố trí SoA/AoSoA, batching và SIMD là công cụ để tối ưu **sau khi** đã chứng minh đúng và đo hiệu năng.
