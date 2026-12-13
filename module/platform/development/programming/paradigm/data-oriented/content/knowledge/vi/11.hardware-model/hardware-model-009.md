# Giới hạn do tính toán khác với giới hạn do truy cập bộ nhớ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **giới hạn do năng lực tính toán (compute-bound)** với **giới hạn do việc chuyển hoặc truy cập dữ liệu (memory-bound)**; nhận ra trường hợp chủ yếu bị chặn bởi **độ trễ truy cập** thay vì **băng thông**.
- Giải thích vai trò của CPU, SIMD, các tầng cache, RAM, băng thông, độ trễ và tính cục bộ khi xử lý dữ liệu.
- Ước lượng **cường độ số học (arithmetic intensity)** và dùng mô hình **Roofline** như công cụ phân tích giới hạn hiệu năng lý tưởng.
- Nhận biết khi nào thay đổi từ AoS sang SoA, xử lý theo lô, tái sử dụng dữ liệu hoặc giảm truyền byte có thể đem lại lợi ích.
- Đọc dấu hiệu từ profiler và thiết kế phép đo để phân biệt vấn đề tính toán, băng thông, độ trễ, đồng bộ hoặc I/O.
- Liên hệ mô hình phần cứng với **DATA_ORIENTED_PROGRAMMING**: hợp đồng dữ liệu rõ ràng, quyền sở hữu có kiểm soát và lựa chọn bố trí bộ nhớ theo mẫu truy cập thực tế.

## 1. Cùng một CPU nhưng hai chương trình chậm vì hai nguyên nhân khác nhau

Giả sử hai phép xử lý cùng chạy trên một máy:

1. **Phép tính A** liên tục thực hiện nhiều phép toán trên một nhóm số nhỏ có thể nằm trong cache.
2. **Phép tính B** đọc một khối dữ liệu rất lớn, mỗi phần tử chỉ được cộng hoặc nhân một lần rồi chuyển sang phần tử tiếp theo.

Với phép A, CPU có thể dành phần lớn thời gian thực hiện lệnh tính toán. Với phép B, CPU có thể thực hiện phép cộng rất nhanh nhưng phải đợi dữ liệu được đưa từ các tầng bộ nhớ đến nơi thực thi.

Hai tình huống đó dẫn tới hai câu hỏi tối ưu khác nhau:

- **Nếu đang compute-bound:** có thể giảm số phép toán không cần thiết, tận dụng vector hóa/SIMD, chọn thuật toán tốt hơn hoặc dùng thêm tài nguyên tính toán.
- **Nếu đang memory-bound:** có thể giảm lượng byte phải chuyển, truy cập liên tiếp, tái sử dụng phần dữ liệu đã đọc, giảm lần theo con trỏ và tránh sao chép thừa.

**Điểm mấu chốt:** tăng tốc phép toán không nhất thiết làm chương trình chạy nhanh nếu dữ liệu đến CPU không đủ nhanh. Ngược lại, sắp xếp dữ liệu liên tục không tự giúp được một thuật toán bị chi phối bởi lượng tính toán nặng.

### 1.1. Ba dạng giới hạn cần nhận biết

| Dạng giới hạn | Tài nguyên/điều kiện nổi bật | Dấu hiệu điển hình | Hướng kiểm tra đầu tiên |
|---|---|---|---|
| **Compute-bound** | Thông lượng lệnh hoặc đơn vị số học | Tỷ lệ thời gian thực hiện phép tính cao, tăng dữ liệu không làm đổi đặc tính chính | Thuật toán, số phép toán, vector hóa, instruction throughput |
| **Bandwidth-bound** | Tốc độ chuyển dữ liệu qua cache/RAM | Quét tập lớn, ít phép tính trên mỗi byte, băng thông đạt gần giới hạn đo được | Lượng byte, locality, bố trí liên tục, tái sử dụng dữ liệu |
| **Latency-bound** | Thời gian chờ từng lần truy cập phụ thuộc | Nhiều lần tra cứu ngẫu nhiên/lần theo con trỏ; khó tạo nhiều truy cập độc lập cùng lúc | Cấu trúc chỉ mục, pointer chasing, prefetch, memory-level parallelism |

Trong thực tế còn có giới hạn do **rẽ nhánh**, **đồng bộ**, **khóa**, **cấp phát**, **thiết bị lưu trữ** hoặc **mạng**. Không nên gán mọi chương trình chậm vào đúng một trong hai nhãn compute-bound/memory-bound; đây là các mô hình giúp khoanh vùng nguyên nhân.

## 2. Mô hình đơn giản của đường đi dữ liệu trong máy tính

Một phép toán trên CPU không thể diễn ra trước khi toán hạng sẵn sàng. Dữ liệu có thể nằm trong thanh ghi, cache hoặc RAM, và đường đi của chúng có độ trễ cùng thông lượng khác nhau.

~~~text
                     CPU core
       ┌─────────────────────────────────┐
       │ Thanh ghi / đơn vị thực thi      │
       │ ALU, FPU, vector/SIMD            │
       └────────────────┬────────────────┘
                        │
                  Cache gần CPU
                  L1 → L2 → L3*
                        │
                  Bộ điều khiển nhớ
                        │
                       RAM

* Cấu trúc cache, mức chia sẻ và số tầng tùy kiến trúc.
~~~

Sơ đồ chỉ nêu quan hệ khái niệm, không phải cấu tạo bắt buộc của mọi CPU. Có CPU có cache riêng cho dữ liệu và lệnh, cache dùng chung giữa nhiều lõi hoặc những tổ chức bộ nhớ khác.

### 2.1. Hai đại lượng dễ nhầm: độ trễ và băng thông

- **Độ trễ (latency):** khoảng thời gian từ khi yêu cầu dữ liệu đến khi dữ liệu sẵn sàng cho lần sử dụng cần thiết.
- **Băng thông (bandwidth):** lượng dữ liệu có thể truyền trong một đơn vị thời gian, chẳng hạn GB/s, khi có đủ yêu cầu để duy trì truyền tải.

Ví dụ giả định một hệ thống có khả năng đọc dữ liệu tuần tự ở hàng chục GB/s. Điều đó **không** có nghĩa một lần đọc ngẫu nhiên không nằm trong cache được trả về tức thì. Khi có nhiều yêu cầu độc lập, hệ thống có thể che giấu một phần độ trễ bằng cách thực hiện nhiều yêu cầu song song.

Một đường truy cập lần theo con trỏ có thể không tạo đủ số yêu cầu độc lập:

~~~text
Node A → đọc địa chỉ B → Node B → đọc địa chỉ C → Node C ...

Muốn biết địa chỉ C phải đọc xong B trước.
~~~

Đường truy cập này có thể **bị giới hạn bởi độ trễ** dù tổng số byte đọc mỗi giây còn thấp hơn nhiều so với băng thông tối đa.

### 2.2. Cache line và tính cục bộ

Cache thường trao đổi dữ liệu thành những khối gọi là **cache line**. Kích thước line phụ thuộc phần cứng; **64 byte** là giá trị phổ biến trên nhiều CPU hiện đại, nhưng không phải quy tắc áp dụng cho mọi hệ thống.

Khi cần đọc một phần tử trong mảng số liên tục, một line thường chứa thêm nhiều phần tử lân cận. Nếu vòng lặp đi qua các phần tử kế tiếp, nhiều lần đọc có thể hưởng lợi từ cùng line.

~~~text
Mảng float32 liên tiếp, ví dụ line 64 byte:

| f0 f1 f2 ... f15 | f16 f17 ... f31 | ...
|    line số 0     |    line số 1     |
~~~

Trong giả định này, một line 64 byte có thể chứa **16 giá trị float32** không kèm padding. Nếu vòng lặp chỉ dùng một giá trị rồi bỏ qua 15 giá trị kế tiếp, nhiều byte được đưa vào cache có thể không tạo ra công việc hữu ích.

**Tính cục bộ không gian (spatial locality)** là việc truy cập những địa chỉ gần nhau; **tính cục bộ thời gian (temporal locality)** là việc sớm dùng lại dữ liệu vừa truy cập. Tận dụng cả hai có thể giảm lưu lượng truy cập xuống bộ nhớ chậm hơn.

## 3. Compute-bound: lượng tính toán là nút thắt

Một đoạn mã có thể compute-bound khi khả năng thực hiện phép toán/lệnh của bộ xử lý quyết định tốc độ, trong khi dữ liệu được cung cấp đủ nhanh cho nhịp tính toán đó.

Ví dụ ứng viên:

- Một phép biến đổi lặp lại nhiều lần trên dữ liệu nhỏ có khả năng nằm trong cache.
- Một nhân ma trận được chặn khối (tiled) hợp lý để tái sử dụng phần tử nhiều lần.
- Một bộ nhân tính toán có nhiều phép toán trên một byte dữ liệu đã nạp.

Tuy nhiên, **chỉ nhìn mã nguồn không đủ để kết luận**. Trình biên dịch có thể vector hóa, loại bỏ công việc, biến đổi công thức hoặc bị hạn chế bởi phụ thuộc dữ liệu. Một thuật toán có nhiều phép toán nhưng truy cập bộ nhớ không đều vẫn có thể chờ bộ nhớ đáng kể.

### 3.1. Giảm phép toán và tăng thông lượng

Các hướng tối ưu thường là:

1. **Thuật toán:** giảm số phép tính cần thiết; một cải tiến độ phức tạp thường quan trọng hơn vi tối ưu.
2. **Vector hóa:** thực hiện cùng phép toán lên nhiều giá trị bằng SIMD nếu cấu trúc dữ liệu và phép toán cho phép.
3. **Tận dụng song song:** phân việc thành tác vụ đủ độc lập, giới hạn chi phí phối hợp.
4. **Giảm phụ thuộc lệnh:** tránh chuỗi lệnh tuần tự dài nếu có cách tính độc lập tương đương.
5. **Tính toán với độ chính xác phù hợp:** chỉ đổi kiểu số khi hợp đồng sai số và độ chính xác cho phép.

**SIMD** có thể tăng năng lực tính toán hiệu dụng cho phép toán phù hợp. Nhưng nếu băng thông bộ nhớ đã bão hòa, tăng gấp đôi thông lượng số học cũng có thể mang lại rất ít thay đổi thời gian chạy.

### 3.2. Nút thắt tính toán có thể là loại lệnh khác FLOP

Không phải mọi bài toán tính toán đều là phép toán dấu phẩy động. Hashing, giải mã, xử lý ký tự, nhánh điều kiện hoặc phép chia nguyên có thể bị giới hạn bởi thông lượng/độ trễ của những loại lệnh riêng.

Vì vậy, một mô hình dùng **FLOP/s** chỉ phù hợp nhất với công việc có thể mô tả bằng phép toán dấu phẩy động. Đối với các thao tác khác, cần chọn đại lượng như phần tử/giây, bản ghi/giây, chu kỳ/lệnh hoặc số byte giải mã/giây và đọc bộ đếm hiệu năng liên quan.

## 4. Memory-bound: di chuyển dữ liệu là nút thắt

Một đoạn mã thường bị giới hạn bởi băng thông khi nó phải di chuyển lượng lớn dữ liệu, nhưng thực hiện ít công việc trên mỗi byte. Ví dụ:

~~~cpp
#include <cstddef>
#include <span>
#include <stdexcept>

void scale_in_place(std::span<float> values, float factor) {
    for (std::size_t i = 0; i < values.size(); ++i) {
        values[i] *= factor;
    }
}
~~~

Đoạn mã duyệt tuần tự một dãy **float32**, đọc và ghi mỗi phần tử. Nếu dãy lớn hơn nhiều so với cache và không có lợi thế tái sử dụng đặc biệt, lượng truyền dữ liệu có thể chi phối thời gian. Nhưng khi dãy nhỏ nằm trong cache, đặc tính lại khác.

Một ví dụ khác là **dot product**:

~~~cpp
float dot_product(std::span<const float> a,
                  std::span<const float> b) {
    if (a.size() != b.size()) {
        throw std::invalid_argument("Hai dãy khác kích thước");
    }

    float result = 0.0f;
    for (std::size_t i = 0; i < a.size(); ++i) {
        result += a[i] * b[i];
    }
    return result;
}
~~~

Thông thường người ta đếm **một phép nhân và một phép cộng** cho mỗi cặp phần tử, tức khoảng **2 FLOP**. Nếu hai dãy **float32** rất lớn phải đọc từ RAM và bỏ qua chi phí phụ, mỗi cặp yêu cầu khoảng **8 byte dữ liệu đầu vào**. Cường độ số học lý tưởng theo lưu lượng đầu vào là:

\[
I \approx \frac{2\ \text{FLOP}}{8\ \text{byte}}
  = 0{,}25\ \text{FLOP/byte}.
\]

Đây là ước lượng để suy luận, không phải một phép đo byte thực tế: cache, prefetch, giao thức ghi, truy cập ngoài mảng và cách trình biên dịch biến đổi phép cộng dồn đều có thể ảnh hưởng.

### 4.1. Vì sao cộng thêm lõi không luôn tăng tốc?

Khi nhiều lõi cùng đọc những dãy dữ liệu lớn từ RAM, chúng có thể chia sẻ một giới hạn băng thông ở hệ thống bộ nhớ. Nếu một số lõi đã dùng gần hết băng thông khả dụng, thêm luồng xử lý có thể không giúp chương trình nhanh hơn tương ứng, thậm chí làm tăng tranh chấp.

Ngược lại, một vòng lặp bị giới hạn bởi độ trễ của các truy cập độc lập đôi khi được cải thiện bằng cách phát nhiều yêu cầu song song, cho tới khi chạm vào giới hạn khác. Vì thế cần phân biệt **băng thông đã bão hòa** với **CPU đang chờ vì thiếu memory-level parallelism**.

## 5. Cường độ số học (arithmetic intensity)

**Arithmetic intensity**, ký hiệu **I**, là lượng phép toán dấu phẩy động trên mỗi byte dữ liệu chuyển qua **ranh giới bộ nhớ đang xét**:

\[
I = \frac{\text{số FLOP}}
         {\text{số byte được chuyển qua ranh giới đã chọn}}.
\]

Đơn vị là **FLOP/byte**.

Nếu một đoạn mã thực hiện 10 triệu FLOP và truyền 40 triệu byte giữa RAM và các tầng cache, thì:

\[
I = 10/40 = 0{,}25\ \text{FLOP/byte}.
\]

**Điều cần nói rõ:** cùng một thuật toán có thể có cường độ khác nhau khi đo tại **RAM**, **last-level cache** hay **L1**, vì dữ liệu có thể được dùng lại nhiều lần bên trong các tầng cache. Mô hình tính bằng số byte của mã nguồn không luôn khớp với bộ đếm byte thực tế.

### 5.1. Cường độ thấp và cao

| Công việc | Khả năng tái sử dụng dữ liệu | Xu hướng cường độ |
|---|---|---|
| Đọc hai mảng rất lớn để cộng từng phần tử | Ít, mỗi giá trị dùng một lần | Thường thấp |
| Sao chép một khối nhớ | Không có FLOP hữu ích theo định nghĩa | Gần 0 FLOP/byte |
| Tính dot product của hai mảng lớn | Ít, đọc hai số và cộng vào biến tích lũy | Thường thấp |
| Nhân ma trận có chia khối, tái sử dụng các ô trong cache | Nhiều phép toán cho mỗi phần tử nạp | Có thể cao |
| Phép toán dày đặc trên dữ liệu nhỏ được dùng lặp lại | Có thể giữ lại trong cache/thanh ghi | Có thể cao ở ranh giới RAM |

Không phải cứ thêm những phép tính không có ý nghĩa là “tối ưu được cường độ”. Mục tiêu là **tăng lượng công việc hữu ích trên mỗi byte phải chuyển**, ví dụ bằng tái sử dụng dữ liệu hoặc giảm các lần nạp không cần thiết.

## 6. Mô hình Roofline: đặt trần lý tưởng cho tốc độ

**Roofline** là cách biểu diễn mối quan hệ giữa khả năng tính toán tối đa và băng thông bộ nhớ tối đa của một hệ thống. Mô hình cơ bản:

\[
P_{\mathrm{attainable}}
 \leq \min\left(P_{\mathrm{peak}},\ I \times B_{\mathrm{peak}}\right).
\]

Trong đó:

- **P_attainable:** thông lượng tính toán có thể đạt được, thường tính bằng FLOP/s.
- **P_peak:** mức trần thông lượng tính toán của loại phép toán và độ chính xác đang xét.
- **B_peak:** mức trần băng thông tại ranh giới bộ nhớ đã chọn, byte/s.
- **I:** cường độ số học tương ứng ranh giới đó, FLOP/byte.

Hình dạng của mô hình:

~~~text
Thông lượng (FLOP/s)
       ^
       |                   ┌──────────── Trần tính toán P_peak
       |                  /
       |                 /
       |                /
       |               /  Trần băng thông I × B_peak
       |______________/____________________________> I (FLOP/byte)
                   ngưỡng I*
~~~

Ở cường độ thấp, trần thông lượng tăng gần tuyến tính với **I** do giới hạn băng thông. Khi đạt **P_peak**, đường trần nằm ngang: tăng cường độ mà không tăng năng lực tính toán không đẩy được trần này cao hơn.

### 6.1. Ví dụ có số

Giả sử một máy **giả định** có:

- Băng thông bộ nhớ hiệu dụng tối đa được dùng cho mô hình: **100 GB/s**.
- Thông lượng tính toán đỉnh tương ứng kiểu phép tính: **1 TFLOP/s = 1000 GFLOP/s**.

Ngưỡng chuyển pha:

\[
I^* = \frac{P_{\mathrm{peak}}}{B_{\mathrm{peak}}}
    = \frac{1000\ \mathrm{GFLOP/s}}
           {100\ \mathrm{GB/s}}
    = 10\ \mathrm{FLOP/byte}.
\]

| Cường độ I | Trần do bộ nhớ I × B | Trần do tính toán | Trần Roofline |
|---:|---:|---:|---:|
| 0,25 FLOP/byte | 25 GFLOP/s | 1000 GFLOP/s | 25 GFLOP/s |
| 2 FLOP/byte | 200 GFLOP/s | 1000 GFLOP/s | 200 GFLOP/s |
| 10 FLOP/byte | 1000 GFLOP/s | 1000 GFLOP/s | 1000 GFLOP/s |
| 20 FLOP/byte | 2000 GFLOP/s | 1000 GFLOP/s | 1000 GFLOP/s |

Các số này là **trần lý tưởng của mô hình**, không phải kết quả dự đoán chính xác rằng chương trình sẽ đạt mức ấy. Ứng dụng thực có thể thấp hơn vì lệnh phụ, phụ thuộc dữ liệu, độ trễ, nhánh, truy cập không đều, chi phí song song, nhiệt độ hoặc giới hạn điện năng.

### 6.2. Nhìn vào Roofline để chọn hướng tối ưu

**Trường hợp 1: I nhỏ hơn I***. Mô hình cho thấy nút thắt có thể ở băng thông. Ví dụ I = 0,25 FLOP/byte, trần là 25 GFLOP/s. Một CPU có thể nhân nhanh hơn nhưng không giúp nhiều nếu khối lượng byte đi qua RAM không đổi và đường bộ nhớ đã bão hòa.

**Trường hợp 2: I lớn hơn I***. Trần do năng lực tính toán là giới hạn nổi bật; khai thác vector hóa, giảm số phép toán hoặc tăng khả năng thực thi có thể đáng ưu tiên.

**Trường hợp 3: số đo thấp xa trần cả hai phía**. Cần kiểm tra những giới hạn Roofline cơ bản chưa mô tả: latency-bound, phụ thuộc chuỗi phép toán, code không vector hóa, nhánh, khóa hoặc nguồn dữ liệu không liên tiếp.

Một biểu đồ Roofline chính xác còn có thể thêm các “trần” dưới đỉnh do vector hóa không đủ, số lõi không sử dụng hết và các tầng cache khác nhau. Không nên chỉ dùng hai thông số lý thuyết của hãng để kết luận hiệu năng cuối cùng.

### 6.3. Thay đổi thuật toán có thể đổi cường độ

Ví dụ phép nhân ma trận lớn: nếu thực hiện theo thứ tự truy cập kém và phải nạp lại nhiều phần tử từ cache thấp hơn, lưu lượng dữ liệu tăng. Một thuật toán **chia khối (tiling/blocking)** cố gắng tái sử dụng một nhóm phần tử trong cache trước khi chuyển sang nhóm khác:

~~~text
Không chia khối: A và B có thể bị nạp lại nhiều lần.

Chia khối:
  đưa một block A và B vào vùng nhớ nhanh,
  tính nhiều kết quả từ block đó,
  sau đó mới chuyển sang block tiếp theo.
~~~

Giảm số byte chuyển qua RAM trong khi vẫn thực hiện lượng phép tính hữu ích tương tự làm **I tại ranh giới RAM tăng**. Đây là thay đổi cả về thuật toán truy cập và bố trí dữ liệu, thường có ý nghĩa hơn việc chỉ đổi một phép cộng thành một lệnh vector.

## 7. Bandwidth-bound khác với latency-bound

Hai chương trình cùng “chờ dữ liệu” nhưng cần tối ưu khác nhau.

### 7.1. Duyệt tuần tự mảng lớn

~~~cpp
double sum_values(std::span<const float> values) {
    double sum = 0.0;
    for (float value : values) {
        sum += value;
    }
    return sum;
}
~~~

Phép duyệt này dùng các phần tử liên tiếp. Phần cứng có thể dự đoán hướng truy cập và đưa dữ liệu đến trước (prefetch) trong nhiều tình huống. Khi dãy lớn và nhiều yêu cầu nhớ cùng hoạt động, chương trình có thể tiến đến giới hạn băng thông.

Nhưng tính chất **cộng dồn phụ thuộc kết quả cũ** có thể tạo một nút thắt thực thi khác, tùy cách trình biên dịch tổ chức phép cộng, độ chính xác và khả năng tách nhiều bộ tích lũy. Vì vậy phải đo trước khi kết luận.

### 7.2. Lần theo con trỏ ngẫu nhiên

~~~cpp
#include <cstdint>
#include <span>

std::uint32_t follow_links(
    std::span<const std::uint32_t> next,
    std::uint32_t start,
    std::size_t steps
) {
    std::uint32_t index = start;
    for (std::size_t i = 0; i < steps; ++i) {
        // Hợp đồng: start và mọi next[index] đều nằm trong phạm vi.
        index = next[index];
    }
    return index;
}
~~~

Vòng lặp phải lấy được **next[index]** trước khi biết chỉ số tiếp theo. Khi dữ liệu không nằm trong cache và liên kết nhảy ngẫu nhiên, khó phát nhiều yêu cầu độc lập. Dù dữ liệu truyền tính theo byte không lớn, thời gian có thể bị chi phối bởi từng lần đợi RAM.

Mã trên giả định toàn bộ chỉ số hợp lệ; với đầu vào chưa được kiểm tra, phải xác thực để tránh truy cập vượt biên. Đây là đoạn minh họa **phụ thuộc địa chỉ**, không phải API chấp nhận dữ liệu không tin cậy.

### 7.3. Cách xử lý hai kiểu giới hạn

| Đặc điểm | Bandwidth-bound | Latency-bound |
|---|---|---|
| Kiểu truy cập thường gặp | Nhiều byte liên tục hoặc luồng dữ liệu lớn | Con trỏ/khóa dẫn đến địa chỉ mới, không dự đoán được |
| Điều đang thiếu | Byte/s tại ranh giới bộ nhớ | Khả năng che giấu từng lần chờ |
| Thay đổi có thể giúp | Giảm byte, nén phù hợp, giữ dữ liệu trong cache, lọc sớm | Dữ liệu liên tục hơn, giảm mức gián tiếp, tạo nhiều truy cập độc lập |
| Thêm luồng | Có thể nhanh tới khi bão hòa băng thông | Có thể tăng số truy cập đồng thời, nhưng cũng tăng tranh chấp |
| Rủi ro chẩn đoán | Đo bandwidth thấp vì chưa tạo đủ tải | Cho rằng RAM không bão hòa nên chắc không có vấn đề bộ nhớ |

Một cấu trúc truy cập ngẫu nhiên như hash map đôi khi là lựa chọn đúng vì giảm số thao tác từ O(n) xuống kỳ vọng O(1). **Tính cục bộ là một chi phí cần cân nhắc, không phải lý do loại bỏ chỉ mục hoặc thuật toán tốt hơn**.

## 8. AoS và SoA: đặt dữ liệu theo đúng phép xử lý

**Array of Structures (AoS)** lưu các trường của từng thực thể gần nhau. **Structure of Arrays (SoA)** lưu một dãy riêng cho từng trường.

### 8.1. AoS: dữ liệu cùng thực thể nằm cạnh nhau

~~~cpp
#include <cstdint>
#include <vector>

struct Particle {
    float x;
    float y;
    float vx;
    float vy;
    std::uint32_t id;
};

std::vector<Particle> particles;
~~~

Về ngữ nghĩa:

~~~text
[x0 y0 vx0 vy0 id0] [x1 y1 vx1 vy1 id1] ...
~~~

Khi một thuật toán đọc **tất cả các trường của mỗi Particle**, AoS có thể thuận lợi. Với **std::vector<Particle>**, các bản ghi được lưu liên tiếp theo **sizeof(Particle)**, nhưng số byte của bản ghi trong RAM có thể có padding; không nên mặc định bằng tổng byte các trường ở mọi ABI.

Nếu chỉ cần **x** và **vx**, một phần dữ liệu của mỗi bản ghi (y, vy, id, padding) có thể được đưa vào cache dù không phục vụ vòng tính đó.

### 8.2. SoA: trường được dùng cùng nhau thành những dãy liên tục

~~~cpp
struct ParticlesSoA {
    std::vector<float> x;
    std::vector<float> y;
    std::vector<float> vx;
    std::vector<float> vy;
    std::vector<std::uint32_t> id;
};

void update_x(ParticlesSoA& p, float dt) {
    // Bất biến: mọi vector trường có cùng số phần tử.
    for (std::size_t i = 0; i < p.x.size(); ++i) {
        p.x[i] += p.vx[i] * dt;
    }
}
~~~

Về ngữ nghĩa:

~~~text
x:  [x0 x1 x2 ...]
y:  [y0 y1 y2 ...]
vx: [v0 v1 v2 ...]
vy: [...]
id: [...]
~~~

System **update_x** chỉ cần tải từ dãy **x** và **vx**, không nhất thiết đụng vào các trường khác. Kiểu dãy đồng nhất và truy cập liên tiếp có thể giúp tăng hiệu quả cache và tạo điều kiện vector hóa.

**Cảnh báo:** phương thức này giả định các vector cùng độ dài. Trong mã sản xuất, nên kiểm tra hợp đồng khi xây cấu trúc hoặc dùng API quản lý thêm/xóa phần tử đồng thời trên tất cả cột; nếu không, chỉ số có thể lệch và truy cập sai.

### 8.3. AoS có luôn chậm hơn SoA?

Không. Nếu tác vụ cần toàn bộ thông tin của một thực thể, AoS có thể tránh việc phải đọc nhiều dãy riêng. Nếu việc thêm/xóa thực thể thường xuyên, SoA đòi hỏi cập nhật đồng bộ nhiều cột và duy trì mapping ID → vị trí.

Hiệu năng còn phụ thuộc:

- Mỗi phép toán dùng bao nhiêu trường?
- Dữ liệu có nằm trong cache không?
- Cần truy cập tuần tự, theo nhóm hay theo ID ngẫu nhiên?
- Có lọc bỏ nhiều phần tử trước khi tính toán không?
- Vector hóa có xảy ra không?
- Phần lớn thời gian thực sự dành ở đoạn mã này hay ở chỗ khác?

Nên chọn **layout theo hệ thống thao tác hot path**, không cố dùng một layout duy nhất cho mọi mục đích.

### 8.4. Chỉ số không phải định danh

Trong SoA, **x[i]** và **vx[i]** phải thuộc cùng một thực thể. Nếu thêm/xóa hoặc nén dữ liệu làm đổi vị trí **i**, các chỗ lưu vị trí cũ có thể trở nên vô hiệu.

Một **entity ID** hoặc khóa ổn định giúp tách định danh logic khỏi vị trí vật lý; chỉ mục ánh xạ ID sang vị trí có thể được cập nhật khi dữ liệu được sắp xếp lại. Đây là khía cạnh của hợp đồng dữ liệu, không chỉ là tối ưu tốc độ.

## 9. Kết hợp ECS, xử lý theo lô và SIMD

Trong **Entity-Component-System (ECS)**, entity thường được biểu diễn bằng ID; các component là dữ liệu; system chọn nhóm component cần đọc và biến đổi.

Ví dụ:

- **MovementSystem** dùng Position và Velocity.
- **RenderSystem** dùng Position và Renderable.
- **AISystem** dùng trạng thái/hành vi của nhóm entity khác.

Thay vì mỗi entity là một đối tượng chứa tất cả trường và hành vi, dữ liệu có thể được nhóm theo **component được dùng cùng nhau**. Một số ECS dùng archetype/chunk để giữ các nhóm component cần thiết gần nhau; một số khác dùng sparse sets. Mỗi cách có chi phí cập nhật thành phần, tra cứu và duyệt khác nhau.

### 9.1. Xử lý theo lô giúp giảm gì?

Giả sử có hai triệu entity, nhưng một system chỉ cần cập nhật vị trí:

~~~text
Pha 1: lấy nhóm entity có Position + Velocity.
Pha 2: duyệt dữ liệu Position/Velocity tuần tự theo các chunk.
Pha 3: công bố trạng thái sau khi hoàn tất pha.
~~~

Nếu dữ liệu liên tục, xử lý theo lô có thể:

- Giảm chi phí tìm đối tượng hoặc gọi hàm từng entity.
- Tận dụng cache line và prefetch hơn.
- Giảm số lần chuyển qua các nhánh logic không cần thiết.
- Tạo cơ hội cho compiler/thư viện áp dụng SIMD.

Đổi lại, nếu một system cần tập component rất thưa hoặc có nhiều quan hệ liên kết ngẫu nhiên, việc tập hợp dữ liệu và tra cứu chỉ mục vẫn có chi phí.

### 9.2. Tại sao SIMD không chữa được mọi memory bottleneck?

SIMD tăng khả năng xử lý nhiều giá trị bằng lệnh vector, nhưng khi vòng lặp đã đạt giới hạn băng thông bộ nhớ, khả năng nhân/cộng nhanh hơn không khiến RAM truyền thêm byte nếu băng thông không đổi.

Đối với một vòng lặp số:

~~~cpp
for (std::size_t i = 0; i < x.size(); ++i) {
    x[i] = x[i] + vx[i] * dt;
}
~~~

Trình biên dịch có thể vector hóa nếu điều kiện phù hợp. Để biết liệu điều đó giúp ích, phải đo cả:

1. Mức tăng thông lượng tính toán nhờ SIMD.
2. Lượng byte phải đọc/ghi tại cache và RAM.
3. Phần trăm thời gian chạy của vòng lặp trên toàn chương trình.

Một bước tối ưu tốt là **đảm bảo dữ liệu được dùng hiệu quả**, rồi mới quyết định tăng khả năng tính toán. Nhưng thứ tự này không cố định: hãy dựa vào profiler để chọn nút thắt hiện tại.

## 10. Giảm chuyển dữ liệu bằng tái sử dụng và hợp đồng rõ ràng

Trong DATA_ORIENTED_PROGRAMMING, tính đúng đắn và hiệu năng có thể hỗ trợ nhau khi dữ liệu có **quyền sở hữu rõ ràng**.

### 10.1. Tách pha đọc/ghi

Một system có thể được trao quyền thay đổi một mảng trong một pha xử lý:

~~~text
Pha xây dựng:
  tạo dữ liệu trong bộ đệm riêng.

Pha tính toán:
  system được phép cập nhật các mảng do nó sở hữu.

Ranh giới công bố:
  xác thực trạng thái, chuyển quyền đọc hoặc công bố phiên bản mới.
~~~

Không nhất thiết phải tạo một bản sao toàn bộ bộ nhớ **sau mỗi phần tử cập nhật** để theo đuổi bất biến. Có thể cho phép thay đổi cục bộ trong phạm vi đã kiểm soát, sau đó cung cấp **snapshot** hoặc một bộ đệm đọc ổn định khi người đọc cần nhất quán.

Nếu dùng **double buffering**, một vùng để đọc và vùng khác để ghi. Khi chuyển pha, phải bảo đảm không còn người đọc đang sử dụng vùng chuẩn bị được tái sử dụng. Chỉ hoán đổi hai biến tham chiếu không tự giải quyết vấn đề đồng thời.

### 10.2. Giảm sao chép và dữ liệu tạm

Một pipeline có thể tạo nhiều mảng trung gian:

~~~text
input -> filter -> mảng A
      -> transform -> mảng B
      -> normalize -> mảng C
~~~

Nếu hợp đồng cho phép, có thể **hợp nhất các bước xử lý** hoặc dùng bộ đệm theo lô để giảm byte đọc/ghi và số cấp phát. Tuy nhiên, hợp nhất quá nhiều cũng có thể gây áp lực lên thanh ghi, làm mất khả năng tái sử dụng, cản vector hóa hoặc khiến mã khó kiểm thử.

Một cách cân bằng là giữ các **hàm biến đổi logic** rõ ràng nhưng cho phép bộ thực thi tổ chức chúng thành các pha vật lý có hiệu quả trên bộ nhớ.

### 10.3. Nén và mã hóa dữ liệu

Nếu băng thông là giới hạn, lưu dữ liệu gọn hơn có thể giảm số byte truyền. Ví dụ, các ID nhỏ có thể dùng độ rộng phù hợp; dữ liệu dạng cột có thể tận dụng dictionary encoding hoặc nén theo khối.

Đánh đổi là **thêm phép toán giải mã**. Nén có thể giúp khi tiết kiệm byte nhiều hơn chi phí giải mã, hoặc khi dữ liệu nén vừa cache tốt hơn. Nếu thuật toán đã compute-bound, giải mã có thể làm chậm thêm. Phải đo cả hai phía.

## 11. Nhiều luồng, chia sẻ cache và false sharing

Khi dùng nhiều lõi, cách sắp xếp dữ liệu còn ảnh hưởng đến **cache coherence**. Hai luồng có thể cập nhật hai biến khác nhau nhưng các biến ấy nằm trong cùng một cache line. Hệ thống vẫn phải phối hợp quyền ghi line giữa các lõi, tạo chi phí không cần thiết.

Đó là **false sharing**:

~~~text
Cache line (minh họa):
| counter_of_thread_0 | counter_of_thread_1 | ... |
           ^                   ^
           |                   |
      Luồng 0 ghi          Luồng 1 ghi

Hai ô logic độc lập, nhưng nằm chung đơn vị coherence.
~~~

False sharing không giống **data race**: mỗi luồng có thể sửa vùng riêng hợp lệ nhưng vẫn tranh chấp line. Biện pháp có thể gồm phân vùng dữ liệu theo luồng, gộp kết quả vào cuối pha hoặc bố trí các biến ghi nóng sang những line khác nhau khi chi phí đáng kể.

Tuy nhiên, padding mọi trường để tránh false sharing có thể làm tăng dung lượng bộ nhớ và giảm tính cục bộ cho quá trình đọc. Chỉ thực hiện khi phép đo cho thấy đây là vấn đề thật.

### 11.1. NUMA và vị trí dữ liệu

Trên máy nhiều socket hoặc kiến trúc **NUMA (Non-Uniform Memory Access)**, một lõi có thể truy cập vùng RAM gắn với nút cục bộ thuận lợi hơn vùng gắn với nút khác. Một thuật toán quét mảng lớn theo nhiều luồng có thể bị ảnh hưởng bởi cách phân bổ trang nhớ và vị trí thực thi các luồng.

Khi chạy benchmark lớn, cần chú ý:

- Số lõi/số luồng và cách ghim luồng, nếu cần.
- Vùng nhớ được cấp và chạm lần đầu ở đâu.
- Băng thông được chia sẻ ở cấp lõi, socket hoặc toàn hệ thống.
- Kích thước tập dữ liệu có vượt cache hoặc dung lượng RAM cục bộ không.

Không nên gắn nhãn mọi vấn đề NUMA là “CPU yếu”; đây là một phần của mô hình truy cập bộ nhớ.

## 12. Cách chẩn đoán nút thắt bằng phép đo

### 12.1. Bắt đầu từ khối công việc có ý nghĩa

Trước khi tối ưu, xác định:

1. Khối dữ liệu thực tế lớn bao nhiêu?
2. Tần suất gọi hàm và khối lượng công việc mỗi lần?
3. Thời gian tổng chương trình dành ở đâu?
4. Đo **độ trễ một thao tác** hay **thông lượng cả hệ thống**?
5. Có giới hạn về thời gian đáp ứng p95/p99 hay dung lượng bộ nhớ không?

Không tối ưu vòng lặp chỉ chiếm 1% tổng thời gian nếu phần khác mới là nguyên nhân trễ chính.

### 12.2. Dấu hiệu nên quan sát

| Quan sát | Gợi ý điều tra | Không nên kết luận vội |
|---|---|---|
| Băng thông RAM gần mức tối đa đã đo | Streaming/bandwidth-bound | Mọi cách tăng SIMD đều vô dụng cho toàn chương trình |
| Nhiều cache miss và truy cập phụ thuộc, băng thông thấp | Latency-bound, pointer chasing | RAM còn dư băng thông nên truy cập bộ nhớ không liên quan |
| Thông lượng vector/FP thấp, ít cache miss | Phụ thuộc lệnh, nhánh, không vector hóa hoặc tải nhỏ | Cứ cần thêm lõi là nhanh |
| Thêm luồng gần như không cải thiện | Bão hòa băng thông, khóa, NUMA hoặc mất cân bằng | Chắc chắn là memory-bound |
| Số byte cấp phát hoặc GC rất lớn | Sao chép/bộ đệm trung gian quá nhiều | GC là nguyên nhân duy nhất |
| Throughput cải thiện nhưng p99 tăng | Tranh chấp/bộ đệm/GC hoặc độ trễ nền | Hệ thống đã tối ưu hoàn toàn |

Trong một số môi trường, có thể dùng profiler, bộ đếm hiệu năng CPU (cache miss, memory bandwidth, cycles, instructions) và báo cáo vector hóa của compiler. Bộ đếm nào có sẵn và độ chính xác ra sao phụ thuộc phần cứng, hệ điều hành và công cụ.

**CPU utilization 100% không đồng nghĩa compute-bound.** Một lõi có thể bận hoặc ở trạng thái hoạt động nhưng có nhiều chu kỳ bị chặn vì đợi dữ liệu. Ngược lại, công việc bị giới hạn bởi mạng hoặc đĩa thường phải được phân tích ở tầng thiết bị/I/O, không chỉ dựa vào Roofline của RAM.

### 12.3. Quy trình đo có kiểm soát

Một quy trình thực hành hợp lý:

1. **Chốt tính đúng đắn:** kết quả đầu ra của các phương án tương đương theo quy tắc số học.
2. **Chọn kích thước:** tập nhỏ nằm trong cache và tập lớn vượt cache; mô hình hóa quy mô thực tế.
3. **Khởi động và lặp lại:** để tối ưu runtime/JIT hoặc trạng thái hệ thống ổn định khi phù hợp.
4. **Giữ công việc không bị loại bỏ:** sử dụng kết quả đo theo cách trình biên dịch không thể bỏ toàn bộ phép tính.
5. **Giữ điều kiện so sánh:** cùng dữ liệu, chế độ biên dịch tối ưu, số luồng, thiết bị và trạng thái nguồn.
6. **Đo cả thời gian và lưu lượng:** thêm số byte/s, cache miss, số cấp phát, GC nếu thu thập được.
7. **Kiểm tra nhiều lần chạy:** ghi chênh lệch và độ biến thiên thay vì tin một con số duy nhất.

Với C++ có thể dùng trình biên dịch tối ưu và benchmark harness phù hợp; với Java có thể dùng JMH, profiler và bộ đếm GC. Đừng tạo một vòng lặp vài microsecond rồi dùng thời gian đồng hồ một lần để kết luận; nhiễu hệ điều hành và tối ưu compiler có thể lấn át phép đo.

### 12.4. Một thử nghiệm nhỏ mang tính suy luận

Lấy cùng một mảng số rồi so sánh:

- Quét mọi phần tử **tuần tự**.
- Đọc cùng số lượng phần tử nhưng theo **chỉ số được xáo trộn**, với cách truy cập và dữ liệu được kiểm tra giống nhau.

Nếu dạng ngẫu nhiên chậm hơn nhiều trên dữ liệu lớn, hãy kiểm tra cache miss, prefetch và phụ thuộc truy cập. Khi mẫu dữ liệu còn nhỏ và nằm trong cache, chênh lệch có thể thay đổi.

Muốn đo công bằng, hai phép thử phải tạo **cùng kết quả hữu ích** hoặc cùng lượng truy cập cần thiết; không thể so thời gian “duyệt 100% mảng” với “duyệt 1% mảng” rồi chỉ kết luận theo tính cục bộ.

## 13. Bốn quyết định tối ưu thường gặp

### 13.1. Thuật toán hay layout trước?

Hãy ưu tiên **độ phức tạp thuật toán** nếu có sự khác biệt đáng kể. Ví dụ dùng hash index để tránh quét hàng triệu bản ghi có thể giúp nhiều hơn một tối ưu cache nhỏ, dù truy cập hash có tính ngẫu nhiên.

Khi thuật toán đã phù hợp và profiling cho thấy đường truy cập dữ liệu nóng, hãy xem xét layout, batching và giảm lần gián tiếp.

### 13.2. Tăng số phép tính để giảm đọc RAM?

Đôi khi hợp lý. Ví dụ tính lại một giá trị rẻ có thể nhanh hơn tải giá trị đã lưu từ RAM, đặc biệt nếu phép tính có đầu vào nằm sẵn trong thanh ghi/cache. Nhưng tính lại một giá trị đắt trên nhiều lõi có thể chuyển nút thắt sang compute-bound.

Quyết định nên so sánh **byte tránh phải truyền** với **phép tính thêm** và ảnh hưởng đến cache/độ trễ. Không cố ý thêm FLOP vô ích chỉ để cường độ số học nhìn đẹp hơn.

### 13.3. Snapshot hay cập nhật tại chỗ?

Một snapshot giúp hợp đồng dễ suy luận và chia sẻ phiên bản ổn định, nhưng tạo bản sao mảng lớn ở mỗi bước có thể gây nhiều lưu lượng bộ nhớ. Một vùng ghi có quyền sở hữu riêng hoặc double buffering có thể giảm việc sao chép trung gian mà vẫn duy trì ranh giới công bố dữ liệu rõ ràng.

Cần cân nhắc khi có nhiều luồng đọc: vòng đời phiên bản cũ, thời điểm chuyển quyền sở hữu và cách bảo đảm người đọc không nhìn thấy một bản ghi đang viết dở.

### 13.4. Tối ưu CPU hay đường I/O?

Nếu một báo cáo bị chậm do đọc dữ liệu từ ổ đĩa hoặc gọi API mạng, việc đổi AoS sang SoA cho một phép tính ngắn có thể không đem lại tác động đáng kể. Mô hình đầy đủ cần gồm **I/O, giải mã, chuyển dữ liệu, tính toán, ghi kết quả**.

Phải phân tách các giai đoạn bằng số đo trước khi quyết định tối ưu ở đâu.

## 14. Checklist quyết định cho Data-Oriented Programming

Trước khi tái cấu trúc dữ liệu để tăng tốc, hãy trả lời:

1. **Có bằng chứng vùng hot path không?** Đo tổng thời gian và tần suất trước.
2. **Công việc thực hiện bao nhiêu phép toán hữu ích trên mỗi byte?** Ước lượng cường độ tại ranh giới phù hợp.
3. **Dữ liệu thường nằm ở cache hay RAM?** Kích thước working set quan trọng.
4. **Truy cập liên tục, theo stride hay ngẫu nhiên?** Có phụ thuộc địa chỉ qua con trỏ không?
5. **Băng thông có bão hòa không?** Nếu không, có thể đang latency-bound hoặc bị nút thắt khác.
6. **System thực sự dùng những trường nào?** AoS, SoA hoặc nhóm chunk phù hợp?
7. **Có thể tái sử dụng dữ liệu theo lô không?** Blocking, tiling, cache-aware batching có giúp không?
8. **Cách cập nhật có làm rò rỉ trạng thái không?** Quyền sở hữu, bất biến và ranh giới công bố đã rõ chưa?
9. **Nhiều lõi có tranh chấp không?** Bộ nhớ chia sẻ, NUMA, false sharing, khóa và cấp phát?
10. **Kết quả sau thay đổi có đúng và nhanh trên tải thật không?** Đo cả throughput, độ trễ và bộ nhớ.

Hợp đồng dữ liệu tốt giúp việc tối ưu dễ kiểm soát: các system có thể hiểu chính xác ý nghĩa các trường, thứ tự và quyền sửa, trong khi cách bố trí vật lý vẫn có thể được điều chỉnh theo mẫu truy cập.

## 15. Bài tập tự kiểm tra

### Bài 1. Tìm giới hạn qua phép toán và byte

Một hàm nhận hai mảng **float32** rất lớn, thực hiện dot product, mỗi cặp phần tử dùng hai phép toán dấu phẩy động và đọc tổng cộng tám byte dữ liệu. Bỏ qua chi phí phụ và giả định mọi dữ liệu được đọc từ RAM.

**Câu hỏi:** cường độ số học là bao nhiêu? Với băng thông 80 GB/s, trần do bộ nhớ là bao nhiêu GFLOP/s?

**Đáp án:** \(I=2/8=0{,}25\) FLOP/byte; trần băng thông \(0{,}25\times80=20\) GFLOP/s. Đây là trần lý tưởng theo giả định; hiệu năng thực có thể thấp hơn.

### Bài 2. Phân biệt băng thông và độ trễ

Chương trình A duyệt 20 GB dữ liệu liên tục, chương trình B lần theo 10 triệu con trỏ trỏ tới vị trí ngẫu nhiên. Cả hai đều có nhiều cache miss. Vì sao không thể kết luận chúng đều bị giới hạn bởi băng thông RAM?

**Gợi ý:** A có thể phát nhiều yêu cầu độc lập/prefetch để sử dụng băng thông; B phụ thuộc kết quả truy cập trước để biết địa chỉ tiếp theo, nên độ trễ từng lần truy cập có thể chi phối.

### Bài 3. Tính ngưỡng Roofline

Một GPU giả định có thông lượng đỉnh **12 TFLOP/s** cho phép toán đang xét và băng thông bộ nhớ **600 GB/s**. Hãy tính \(I^*\). Một kernel có \(I=5\) FLOP/byte sẽ bị giới hạn bởi trần nào theo Roofline cơ bản?

**Đáp án:** \(I^*=12000/600=20\) FLOP/byte. Với \(I=5\), trần do bộ nhớ là \(5\times600=3000\) GFLOP/s, tức **3 TFLOP/s**, thấp hơn trần tính toán 12 TFLOP/s.

### Bài 4. Cải thiện locality

Một system chỉ cập nhật **x** và **vx** trong bản ghi gồm **x, y, vx, vy, id, name** của hai triệu thực thể. Hãy đề xuất layout và giải thích khi nào AoS vẫn có thể phù hợp.

**Gợi ý:** SoA hoặc chunk chỉ chứa các trường cần thiết có thể giảm tải dữ liệu không dùng. Nếu phần lớn thao tác cần tất cả trường cùng một thực thể, AoS có thể thuận tiện và có lợi.

### Bài 5. Xác định phép đo còn thiếu

Sau khi tăng số luồng từ 4 lên 16, thông lượng quét mảng chỉ tăng 5%. Một thành viên kết luận “đã memory-bound”. Bạn cần thu thập thêm gì để xác nhận?

**Gợi ý:** Đo băng thông thật, cache miss, CPU utilization, lock contention, NUMA, scheduling, kích thước working set và mức đạt trần băng thông máy. Độ tăng thấp cũng có thể do giới hạn khác.

### Bài 6. Khi nào SIMD không đem lại tốc độ mong đợi?

Một vòng lặp rất đơn giản được vector hóa thành công nhưng thời gian quét khối mảng lớn gần như không đổi. Hãy đưa ra hai giả thuyết và cách kiểm chứng.

**Gợi ý:** Có thể đang bão hòa băng thông hoặc phần khác chiếm phần lớn thời gian chương trình. Đo bytes/s, tỷ trọng thời gian của vòng lặp và số FLOP/s trước/sau.

### Bài 7. Cập nhật và công bố dữ liệu

Một system ECS có hai bộ đệm vị trí; system A ghi vào bộ đệm B, system B đọc bộ đệm A để hiển thị. Hãy mô tả ranh giới chuyển pha để không có luồng đọc vùng đang bị ghi.

**Gợi ý:** Chỉ công bố B khi ghi hoàn tất; không tái sử dụng A trước khi mọi người đọc A hoàn tất hoặc chuyển sang cơ chế phiên bản khác; dùng đồng bộ và quản lý quyền sở hữu phù hợp.

### Bài 8. Nén hay tăng năng lực tính toán?

Một phép quét cần đọc 8 GB dữ liệu, mỗi byte thực hiện ít công việc. Cách mã hóa mới giảm dữ liệu đọc còn 3 GB nhưng phải giải mã thêm. Những thông số nào quyết định liệu cách nén có lợi?

**Gợi ý:** Băng thông bộ nhớ thực đo, thông lượng giải mã, kích thước cache, lượng dữ liệu trung gian, thời gian end-to-end và phần trăm dữ liệu được dùng lại.

### Bài 9. False sharing

Hai luồng cập nhật hai bộ đếm riêng nhưng vẫn có contention dù không dùng cùng biến. Hãy giải thích vì sao việc hai biến nằm chung cache line có thể làm chậm, và vì sao padding tất cả bộ đếm chưa chắc là giải pháp tốt.

**Gợi ý:** Cache coherence hoạt động trên line. Padding có thể tách vùng ghi nóng, nhưng cũng làm tăng working set; cần profiler xác nhận trước.

### Bài 10. Tính toán nhanh không đồng nghĩa hệ thống nhanh

Một API có thời gian truy vấn cơ sở dữ liệu 80 ms, giải mã JSON 15 ms và xử lý số học 5 ms. Nếu tối ưu tính toán làm đoạn 5 ms nhanh gấp đôi, thời gian tổng giảm bao nhiêu theo mô hình cộng đơn giản?

**Đáp án:** Từ **100 ms** còn **97,5 ms**, tức giảm **2,5%**. Ví dụ cho thấy cần tối ưu nơi chiếm nhiều thời gian; kết quả thực còn phụ thuộc việc các giai đoạn có chồng lấp hay không.

## Tổng kết

**Compute-bound** và **memory-bound** là hai nguyên nhân giới hạn hiệu năng khác nhau: một bên bị chặn bởi khả năng thực hiện phép toán, bên kia bị chặn bởi khả năng cung cấp hoặc di chuyển dữ liệu. Trong nhóm vấn đề bộ nhớ, **thiếu băng thông** và **độ trễ do truy cập phụ thuộc** cũng cần được phân biệt. Mô hình Roofline, cường độ số học, locality và các phép đo phần cứng cung cấp khung để chọn hướng tối ưu, nhưng không thay thế việc profiling trên tải thực tế.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy tổ chức dữ liệu để các phép xử lý thực sự cần chúng truy cập hiệu quả: chọn AoS/SoA hoặc chunk theo hot path, tăng tái sử dụng trong cache, dùng batching và SIMD khi phù hợp, đồng thời giữ hợp đồng dữ liệu và quyền sửa rõ ràng. **Đo trước khi đổi cấu trúc; tối ưu nút thắt thực tế; kiểm tra lại tính đúng đắn và hiệu năng sau mỗi thay đổi.**
