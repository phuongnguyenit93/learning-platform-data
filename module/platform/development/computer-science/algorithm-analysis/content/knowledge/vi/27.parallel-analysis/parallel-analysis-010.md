# Tranh chấp, mất cân bằng tải và chia sẻ giả

Một chương trình có thể chia công việc cho nhiều luồng nhưng vẫn chạy chậm khi số luồng tăng. Nguyên nhân thường nằm ở cách các luồng dùng tài nguyên chung, cách công việc được phân phối và cách dữ liệu được đặt trong bộ nhớ. Ba hiện tượng cần phân biệt là **tranh chấp tài nguyên (contention)**, **mất cân bằng tải (load imbalance)** và **chia sẻ giả (false sharing)**. Chúng có thể xuất hiện đồng thời, nhưng để lại dấu hiệu khác nhau và cần cách xử lý khác nhau.

Bài học này đặt ba hiện tượng vào mô hình phân tích thuật toán song song: xác định phần công việc hữu ích, chi phí chờ và đồng bộ, thời gian của luồng hoàn thành muộn nhất, cùng hoạt động của hệ thống bộ nhớ. Mục tiêu là giải thích được vì sao tốc độ tăng không như kỳ vọng, tìm đúng nút thắt và lựa chọn cách cải thiện có thể đo lường.

Sau bài học, người học có thể:

- Phân biệt tranh chấp trên cùng tài nguyên, mất cân bằng giữa các luồng và chia sẻ giả ở mức dòng bộ nhớ đệm.
- Ước lượng ảnh hưởng của từng hiện tượng đến thời gian chạy, speedup và hiệu suất song song.
- Chọn cách phân vùng dữ liệu, lập lịch, gom thao tác hoặc bố trí bộ nhớ phù hợp với nguyên nhân.
- Thiết kế phép đo để kiểm chứng rằng một thay đổi thực sự cải thiện hiệu năng.

## 1. Vì sao tăng số luồng chưa chắc làm chương trình nhanh hơn?

Với \(p\) luồng, một mô hình lý tưởng thường lấy thời gian tuần tự \(T_1\) chia cho \(p\). Khi đó speedup là \(S(p)=T_1/T_p\), và hiệu suất song song là \(E(p)=S(p)/p\). Nếu \(T_p=T_1/p\), ta có \(S(p)=p\) và \(E(p)=1\). Đây là mốc tham chiếu, không phải kết quả mặc định.

Trong thực tế, các luồng có thể phải chờ khóa, tranh quyền truy cập bộ nhớ, chờ luồng khác đến điểm đồng bộ hoặc xử lý những phần việc có kích thước khác nhau. Thời gian của vùng song song thường bị chi phối bởi luồng hoàn thành muộn nhất. Một mô hình gần đúng để suy luận là:

\[
T_p \approx \max_i(T_i) + T_{\text{lập lịch}} + T_{\text{đồng bộ}} + T_{\text{giao tiếp}} + T_{\text{coherence}}.
\]

Trong đó \(T_i\) là thời gian xử lý phần việc của luồng \(i\). Các thành phần chi phí có thể chồng lấp, nên biểu thức này dùng để phân loại nguyên nhân chứ không phải công thức cộng chính xác cho mọi hệ thống. Tranh chấp có thể làm tăng thời gian phục vụ một thao tác; mất cân bằng làm tăng \(\max_i(T_i)\); chia sẻ giả làm tăng lưu lượng trao đổi quyền sở hữu dòng cache.

Một cách phân tích hữu ích là hỏi ba câu riêng biệt:

1. **Các luồng có đang phải xếp hàng để dùng chung một tài nguyên không?** Nếu có, hãy tìm tranh chấp.
2. **Các luồng có nhận lượng công việc hoặc thời gian xử lý khác nhau không?** Nếu có, hãy tìm mất cân bằng tải.
3. **Các luồng có ghi vào những biến khác nhau nhưng nằm trên cùng dòng cache không?** Nếu có, hãy tìm chia sẻ giả.

Không nên kết luận chỉ từ một con số speedup thấp. Cần quan sát cách chương trình sử dụng CPU, thời gian chờ, phân bố thời gian giữa các luồng và hành vi bộ nhớ.

## 2. Tranh chấp tài nguyên

### 2.1. Khái niệm và nguồn gốc

Tranh chấp xảy ra khi nhiều luồng đồng thời cần một tài nguyên có khả năng phục vụ hữu hạn. Tài nguyên đó có thể là:

- Một vùng dữ liệu được bảo vệ bởi mutex hoặc critical section.
- Một biến nguyên tử mà nhiều luồng cùng cập nhật.
- Một cấu trúc dữ liệu dùng chung như hàng đợi, bảng băm hoặc bộ cấp phát.
- Băng thông bộ nhớ, cache dùng chung, kênh I/O hoặc thiết bị ngoại vi.

Ví dụ, nếu mỗi phần tử của mảng đều làm tăng một bộ đếm toàn cục, các luồng phải phối hợp để cập nhật cùng một địa chỉ. Dùng khóa sẽ buộc các luồng đi vào vùng tới hạn lần lượt. Dùng phép cộng nguyên tử bảo đảm cập nhật không bị mất, nhưng nhiều thao tác vẫn có thể tranh quyền sở hữu cùng một vị trí nhớ. Khi số luồng tăng, hàng đợi chờ hoặc chi phí phối hợp có thể tăng nhanh hơn phần công việc hữu ích.

### 2.2. Tác động đến khả năng mở rộng

Giả sử một phần \(s\) của chương trình phải thực hiện tuần tự, phần còn lại có thể chia đều cho \(p\) luồng. Định luật Amdahl cho cận speedup:

\[
S(p) \leq \frac{1}{s + (1-s)/p}.
\]

Một vùng khóa được dùng thường xuyên có thể làm tăng phần công việc bị tuần tự hóa. Tuy nhiên, tranh chấp thực tế còn có thể tệ hơn mô hình Amdahl đơn giản: thời gian chờ khóa, chuyển luồng, cache miss và chi phí hàng đợi có thể tăng theo số luồng. Vì vậy, không nên xem \(s\) là hằng số chính xác nếu mức tranh chấp thay đổi theo tải.

Một nút thắt khác là băng thông bộ nhớ. Nếu mỗi luồng liên tục đọc hoặc ghi dữ liệu lớn, tổng nhu cầu có thể vượt băng thông mà hệ thống cung cấp. Khi đó thêm luồng không làm tăng thông lượng; các luồng chỉ chia nhau cùng một giới hạn. Với lượng dữ liệu phải chuyển là \(D\) byte và băng thông hữu hiệu tối đa \(B\) byte/giây, thời gian truyền có cận dưới gần \(D/B\), bất kể có bao nhiêu luồng phát yêu cầu.

### 2.3. Ví dụ: bộ đếm dùng chung

Đoạn mã sau đúng về mặt cập nhật vì phép tăng là nguyên tử, nhưng mọi luồng đều tranh cùng một biến:

```cpp
std::atomic<long long> total{0};

#pragma omp parallel for
for (int i = 0; i < n; ++i) {
    total.fetch_add(values[i], std::memory_order_relaxed);
}
```

`memory_order_relaxed` vẫn bảo đảm mỗi phép cập nhật nguyên tử, nhưng không tạo thứ tự đồng bộ bổ sung cho các thao tác bộ nhớ khác. Nó không loại bỏ sự tranh chấp trên chính biến `total`.

Nếu mục tiêu chỉ là tính tổng, có thể dùng phép rút gọn để mỗi luồng tích lũy cục bộ rồi kết hợp các kết quả:

```cpp
long long total = 0;

#pragma omp parallel for reduction(+:total)
for (int i = 0; i < n; ++i) {
    total += values[i];
}
```

Phép rút gọn thường giảm số lần nhiều luồng cùng ghi vào một vị trí. Nó vẫn có chi phí tạo giá trị riêng và kết hợp kết quả, nhưng phần lớn thao tác cộng diễn ra cục bộ. Với cấu trúc dữ liệu phức tạp, có thể dùng một bản sao hoặc một phân vùng cho mỗi luồng, sau đó hợp nhất theo lô.

### 2.4. Cách giảm tranh chấp

- **Tích lũy cục bộ rồi rút gọn:** thay nhiều cập nhật dùng chung bằng các bộ tích lũy riêng và một bước kết hợp.
- **Chia nhỏ tài nguyên:** phân vùng bảng băm, hàng đợi hoặc bộ đếm thành nhiều shard; mỗi shard có khóa riêng. Cách này giảm số luồng cùng tranh một khóa nhưng làm bước tổng hợp phức tạp hơn.
- **Giảm tần suất đồng bộ:** gom nhiều cập nhật thành một lô trước khi ghi vào vùng dùng chung.
- **Giảm thời gian ở vùng tới hạn:** chỉ giữ khóa trong khoảng thao tác bắt buộc; tránh thực hiện I/O, cấp phát lớn hoặc tính toán dài khi đang giữ khóa.
- **Chọn cấu trúc dữ liệu phù hợp:** cấu trúc không khóa hoặc phân vùng có thể hữu ích, nhưng phải đánh giá chi phí retry, cấp phát và độ phức tạp.
- **Kiểm tra giới hạn băng thông:** nếu bộ nhớ hoặc thiết bị đã bão hòa, cần giảm lượng dữ liệu di chuyển, cải thiện tính cục bộ hoặc tái sử dụng dữ liệu thay vì chỉ tăng luồng.

Không phải mọi dữ liệu dùng chung đều gây tranh chấp. Nhiều luồng chỉ đọc một vùng bất biến thường có thể chia sẻ hiệu quả. Vấn đề xuất hiện khi các thao tác cần quyền ghi, cần đồng bộ hoặc cùng tiêu thụ một tài nguyên có giới hạn.

## 3. Mất cân bằng tải

### 3.1. Luồng chậm nhất quyết định thời gian hoàn thành

Giả sử tổng khối lượng công việc là \(W\), được chia cho \(p\) luồng. Nếu luồng \(i\) nhận khối lượng \(W_i\), có tốc độ xử lý như nhau và không tính chi phí khác, thời gian hoàn thành vùng song song tỷ lệ với:

\[
T_p \propto \max_i W_i.
\]

Ngay cả khi tổng công việc không đổi, phân phối lệch làm tăng giá trị lớn nhất này. Hiệu suất chỉ do mất cân bằng có thể biểu diễn bằng:

\[
E_{\text{cân bằng}} = \frac{W}{p\,\max_i W_i}.
\]

Giá trị bằng 1 khi mọi luồng nhận phần việc bằng nhau; càng nhỏ thì càng nhiều năng lực xử lý bị lãng phí vì một số luồng đã rảnh nhưng phải đợi luồng chậm nhất. Nếu tốc độ các luồng khác nhau, cần xét thời gian \(W_i/r_i\), với \(r_i\) là tốc độ của luồng \(i\), thay vì chỉ so sánh số lượng phần tử.

### 3.2. Vì sao công việc bị lệch?

Mất cân bằng thường xuất hiện trong các tình huống sau:

- **Chi phí mỗi phần tử khác nhau:** một số phần tử cần nhiều bước hơn, truy cập dữ liệu lớn hơn hoặc đi qua nhánh xử lý phức tạp.
- **Phân vùng theo số lượng thay vì chi phí:** chia đều số phần tử nhưng các phần tử không có thời gian xử lý đồng đều.
- **Dữ liệu có phân bố lệch:** một số khóa, nút đồ thị hoặc vùng không gian tập trung nhiều công việc hơn phần còn lại.
- **Cây tìm kiếm hoặc đệ quy có nhánh không đều:** một nhánh sinh nhiều việc con, nhánh khác kết thúc sớm.
- **Tác động của hệ thống:** luồng bị gián đoạn, tranh chấp tài nguyên, truy cập NUMA xa hoặc thiết bị có độ trễ khác nhau.

Ví dụ, chia một đồ thị theo số đỉnh có thể không cân bằng nếu một vùng chứa nhiều cạnh hơn hẳn vùng khác. Khi duyệt đồ thị, chi phí thường liên quan đến số cạnh cần xử lý và cấu trúc truy cập, không chỉ số đỉnh.

### 3.3. Lập lịch tĩnh và động

Với công việc có chi phí gần như đồng đều, lập lịch tĩnh thường hiệu quả. Mỗi luồng nhận một vùng chỉ số cố định, giảm chi phí phân phối và có thể giữ tính cục bộ của dữ liệu.

```cpp
#pragma omp parallel for schedule(static)
for (int i = 0; i < n; ++i) {
    process(i);
}
```

Nếu thời gian xử lý mỗi phần tử biến thiên đáng kể, lập lịch động chia công việc thành các khối nhỏ và cấp phát thêm khối khi luồng hoàn thành phần trước:

```cpp
#pragma omp parallel for schedule(dynamic, 16)
for (int i = 0; i < n; ++i) {
    process(i);
}
```

Ở đây `16` là kích thước khối minh họa, cần điều chỉnh theo bài toán. Khối nhỏ giúp phân phối linh hoạt nhưng làm tăng chi phí lấy việc và có thể phá vỡ tính cục bộ. Khối lớn giảm chi phí lập lịch nhưng có thể để lại một khối nặng ở cuối. Lập lịch guided thường bắt đầu bằng khối lớn rồi giảm dần kích thước khối, cân bằng giữa chi phí phân phối và khả năng thích ứng.

| Chiến lược | Điểm mạnh | Hạn chế | Thường phù hợp khi |
|---|---|---|---|
| Tĩnh (`static`) | Chi phí lập lịch thấp, phân vùng dễ dự đoán | Khó thích ứng khi chi phí phần tử lệch | Vòng lặp đều, dữ liệu có cấu trúc ổn định |
| Động (`dynamic`) | Phân phối lại việc khi luồng hoàn thành | Có chi phí lấy việc và đồng bộ hàng đợi | Công việc không đều, thời lượng khó dự đoán |
| Guided | Khối lớn lúc đầu, khối nhỏ dần về cuối | Vẫn có chi phí lập lịch; không tối ưu cho mọi phân bố | Vòng lặp biến thiên, cần giảm phần đuôi kéo dài |
| Work stealing | Luồng rảnh lấy việc từ luồng khác | Cần quản lý hàng đợi và cân nhắc tính cục bộ | Đồ thị tác vụ, đệ quy hoặc công việc sinh động |

### 3.4. Chia việc theo chi phí và xử lý phần đuôi

Nếu có thể ước lượng chi phí, hãy phân vùng theo tổng chi phí dự kiến thay vì số phần tử. Chẳng hạn, khi xử lý các hàng có số phần tử khác nhau, có thể sắp xếp hoặc gom các hàng nặng với hàng nhẹ để tổng tải giữa các nhóm gần nhau. Tuy nhiên, sắp xếp cũng có chi phí và có thể làm thay đổi tính cục bộ; cần tính cả chi phí tiền xử lý.

Với công việc động, chia thành các task độc lập và để runtime phân phối có thể giảm phần đuôi. Kỹ thuật work stealing cho phép luồng rảnh lấy task từ hàng đợi của luồng bận. Nó hữu ích khi thời gian task không biết trước, nhưng không miễn phí: việc tạo task quá nhỏ khiến chi phí lập lịch lớn hơn công việc, còn task quá lớn lại làm mất cân bằng.

Một điểm đồng bộ dạng barrier làm rõ tác động của mất cân bằng: các luồng hoàn thành sớm phải chờ đến khi luồng chậm nhất tới barrier. Có thể giảm chi phí này bằng cách chia nhỏ giai đoạn, dùng pipeline hoặc loại bỏ barrier không cần thiết, miễn là vẫn giữ đúng phụ thuộc dữ liệu.

## 4. Chia sẻ giả

### 4.1. Hai biến riêng vẫn có thể tranh chấp cache

CPU và hệ thống cache thường theo dõi quyền sở hữu và tính nhất quán theo **dòng cache** (cache line), có kích thước phụ thuộc kiến trúc. Nhiều hệ thống phổ biến dùng dòng 64 byte, nhưng không được giả định mọi bộ xử lý đều như vậy.

Chia sẻ giả xảy ra khi hai luồng ghi vào hai biến khác nhau, nhưng các biến đó nằm trên cùng một dòng cache. Ở mức chương trình, mỗi luồng cập nhật địa chỉ riêng nên không nhất thiết có race condition. Ở mức phần cứng, giao thức nhất quán cache có thể phải chuyển quyền sở hữu hoặc làm mất hiệu lực dòng cache giữa các lõi. Dòng cache liên tục di chuyển qua lại, gây giảm hiệu năng.

Phân biệt:

- **Chia sẻ thật (true sharing):** nhiều luồng truy cập hoặc cập nhật cùng một vị trí dữ liệu logic. Cần phối hợp để bảo đảm ngữ nghĩa.
- **Chia sẻ giả (false sharing):** các luồng truy cập các vị trí khác nhau nhưng những vị trí đó nằm chung một dòng cache. Xung đột phát sinh do đơn vị quản lý cache lớn hơn biến riêng lẻ.

Vì vậy, chia sẻ giả chủ yếu là vấn đề hiệu năng và tính cục bộ bộ nhớ. Nó không tự động có nghĩa là chương trình sai về đồng bộ; ngược lại, sửa bố trí bộ nhớ cũng không thay thế việc bảo vệ dữ liệu khi có truy cập đồng thời thật sự.

### 4.2. Ví dụ các bộ đếm liền kề

Giả sử mỗi luồng tăng một phần tử riêng trong mảng:

```cpp
std::uint64_t counts[MAX_THREADS] = {};

#pragma omp parallel
{
    int tid = omp_get_thread_num();
    for (int j = 0; j < iterations; ++j) {
        ++counts[tid];
    }
}
```

Các luồng không ghi cùng một phần tử. Tuy nhiên, nếu các phần tử liền kề cùng nằm trong một dòng cache, việc ghi từ nhiều lõi có thể làm dòng đó liên tục chuyển quyền sở hữu. Hiện tượng này đặc biệt đáng kể khi vòng lặp ghi rất thường xuyên và các luồng chạy trên những lõi khác nhau.

Một cách xử lý là đặt bộ đếm của mỗi luồng trên vùng nhớ được căn chỉnh và đệm để hạn chế việc cùng nằm trên một dòng cache:

```cpp
constexpr std::size_t CACHE_LINE_BYTES = 64; // Giá trị minh họa, cần xác minh trên máy đích.

struct alignas(CACHE_LINE_BYTES) PaddedCounter {
    std::uint64_t value = 0;
};

PaddedCounter counts[MAX_THREADS];

#pragma omp parallel
{
    int tid = omp_get_thread_num();
    for (int j = 0; j < iterations; ++j) {
        ++counts[tid].value;
    }
}
```

Đệm làm tăng lượng bộ nhớ sử dụng. Kích thước 64 byte trong ví dụ chỉ là giả định minh họa; khi triển khai cần dựa trên đặc tính nền tảng hoặc hằng số căn chỉnh phù hợp của môi trường biên dịch. Căn chỉnh cũng cần được kiểm tra cùng bố trí thực tế của mảng và phần tử.

Một giải pháp thường tốt hơn là để mỗi luồng tích lũy trong biến cục bộ, sau đó ghi kết quả một lần vào vùng tổng hợp. Cách này vừa giảm số lần ghi vừa có thể tránh chia sẻ giả. Nếu cần cập nhật thường xuyên để quan sát tiến độ, hãy cân nhắc tần suất cập nhật và cách bố trí bộ đếm.

### 4.3. Khi nào cần nghi ngờ chia sẻ giả?

Chia sẻ giả đáng nghi khi:

- Mỗi luồng làm việc trên dữ liệu riêng nhưng hiệu năng giảm rõ khi tăng số lõi.
- Vòng lặp có nhiều lần ghi vào các phần tử nhỏ, liền kề nhau.
- Thời gian chạy giảm mạnh sau khi đệm hoặc tách các biến theo luồng, trong khi số phép tính và thuật toán không đổi.
- Bộ đo hiệu năng cho thấy nhiều sự kiện cache coherence hoặc truyền dòng cache giữa các lõi.

Không nên đệm mọi biến theo thói quen. Đệm làm tăng footprint bộ nhớ, có thể giảm số phần tử nằm trong cache và tăng lưu lượng bộ nhớ. Nó chỉ có lợi khi chi phí coherence do chia sẻ giả lớn hơn chi phí bộ nhớ tăng thêm.

## 5. Phân biệt ba hiện tượng qua dấu hiệu đo

Ba hiện tượng có thể cùng xuất hiện, nhưng các dấu hiệu sau giúp định hướng điều tra:

| Dấu hiệu quan sát | Nguyên nhân có khả năng | Phép kiểm tra tiếp theo |
|---|---|---|
| Nhiều luồng dành thời gian chờ cùng khóa hoặc cập nhật cùng biến | Tranh chấp đồng bộ | Đo thời gian chờ khóa, số lần vào vùng tới hạn, thử gom hoặc phân vùng cập nhật |
| CPU không bão hòa nhưng một số luồng kết thúc sớm, một số luồng kéo dài | Mất cân bằng tải hoặc chờ phụ thuộc | Đo thời gian và số việc từng luồng, quan sát barrier, thử thay đổi chiến lược lập lịch |
| Mỗi luồng ghi biến riêng nhưng có nhiều lần chuyển dòng cache giữa lõi | Chia sẻ giả | Kiểm tra địa chỉ và khoảng cách biến, thử căn chỉnh hoặc đệm có kiểm soát |
| Băng thông bộ nhớ gần giới hạn, tăng luồng không tăng thông lượng | Tranh chấp băng thông | Đo byte đọc/ghi, giảm dữ liệu di chuyển, cải thiện tái sử dụng và tính cục bộ |
| Thời gian tăng sau khi chia việc thành task rất nhỏ | Chi phí lập lịch quá cao | Tăng kích thước task hoặc gom việc nhỏ thành lô |

Một phép đo tốt cần có phiên bản tuần tự làm mốc, cùng dữ liệu đầu vào và cùng điều kiện chạy. Đo nhiều lần, báo cáo trung vị hoặc phân bố thay vì chỉ chọn lần chạy tốt nhất. Tách thời gian khởi tạo, cấp phát, nạp dữ liệu và thời gian của vùng cần phân tích nếu các thành phần đó không thuộc mục tiêu đo.

Các chỉ số cơ bản gồm:

- Thời gian tuần tự \(T_1\) và thời gian song song \(T_p\).
- Speedup \(S(p)=T_1/T_p\) và hiệu suất \(E(p)=S(p)/p\).
- Thông lượng: số phần tử, tác vụ hoặc byte xử lý trên một đơn vị thời gian.
- Phân bố thời gian hoàn thành giữa các luồng và thời gian chờ ở barrier.
- Số lần khóa, thời gian chờ khóa, số thao tác nguyên tử và lượng dữ liệu bộ nhớ di chuyển.

Trên Linux, một số công cụ như `perf lock` có thể hỗ trợ khảo sát khóa; `perf c2c` có thể giúp tìm dòng cache được nhiều lõi truy cập gây tranh chấp. Công cụ và sự kiện khả dụng tùy bộ xử lý, nhân hệ điều hành và quyền đo. Các bộ phân tích hiệu năng khác cũng có thể cung cấp thống kê tương ứng. Số liệu công cụ cần được diễn giải cùng mã nguồn và thiết kế dữ liệu, vì sự kiện cache miss đơn lẻ không đủ để kết luận có chia sẻ giả.

## 6. Ví dụ tích hợp: tính histogram song song

Cho mảng \(A\) gồm \(N\) giá trị, cần đếm số lần xuất hiện của từng nhóm trong \(K\) nhóm. Hàm `bucket(x)` ánh xạ một giá trị vào chỉ số từ 0 đến \(K-1\).

### 6.1. Cách cập nhật một histogram chung

Một cách trực tiếp là để mọi luồng cập nhật cùng mảng đếm:

```cpp
std::vector<std::atomic<std::uint64_t>> hist(K);
for (auto& cell : hist) {
    cell.store(0, std::memory_order_relaxed);
}

#pragma omp parallel for
for (int i = 0; i < N; ++i) {
    int b = bucket(A[i]);
    hist[b].fetch_add(1, std::memory_order_relaxed);
}
```

Cách này có thể chịu tranh chấp mạnh nếu nhiều giá trị rơi vào cùng một nhóm. Khi phân bố dữ liệu lệch, một vài ô đếm trở thành điểm nóng. Dù các phép tăng là nguyên tử, nhiều lõi vẫn phải phối hợp để cập nhật cùng vị trí. Nếu các ô đếm liền kề được cập nhật bởi những luồng khác nhau, chia sẻ giả cũng có thể xuất hiện.

### 6.2. Histogram riêng cho từng luồng

Có thể tạo mảng đếm cục bộ cho mỗi luồng rồi cộng gộp:

```cpp
std::vector<std::uint64_t> local(num_threads * K, 0);

#pragma omp parallel num_threads(num_threads)
{
    int tid = omp_get_thread_num();

    #pragma omp for schedule(static)
    for (int i = 0; i < N; ++i) {
        ++local[tid * K + bucket(A[i])];
    }
}

std::vector<std::uint64_t> hist(K, 0);
for (int tid = 0; tid < num_threads; ++tid) {
    for (int b = 0; b < K; ++b) {
        hist[b] += local[tid * K + b];
    }
}
```

Trong phần đếm, mỗi luồng chỉ ghi vào histogram riêng nên giảm tranh chấp trên các ô đếm. Bước kết hợp tốn khoảng \(O(pK)\) phép cộng với \(p\) luồng. Bộ nhớ phụ cũng tăng theo \(O(pK)\); nếu \(K\) rất lớn, cần dùng phân vùng thưa, gom theo lô hoặc chia miền giá trị để tránh chi phí bộ nhớ quá cao.

Lập lịch tĩnh phù hợp khi chi phí xử lý mỗi phần tử gần như nhau. Nếu `bucket` hoặc xử lý sau phân nhóm có chi phí phụ thuộc dữ liệu, có thể cần lập lịch động hay chia việc theo ước lượng chi phí. Nếu các bộ đếm cục bộ được đặt sát nhau và mỗi luồng ghi thường xuyên vào vùng kế cận, cần kiểm tra thêm chia sẻ giả ở ranh giới giữa các vùng. Có thể căn chỉnh đầu mỗi vùng hoặc gom kết quả trong biến cục bộ trước khi ghi.

Ví dụ này cho thấy ba vấn đề có thể nối tiếp nhau: cập nhật chung tạo tranh chấp; phân phối công việc không đều tạo phần đuôi; bố trí các bộ đếm riêng thiếu căn chỉnh có thể tạo chia sẻ giả. Một tối ưu chỉ giải quyết một nguyên nhân có thể làm nguyên nhân khác trở nên nổi bật hơn.

## 7. Quy trình phân tích và cải thiện

Khi một thuật toán song song không đạt speedup mong muốn, có thể thực hiện theo trình tự sau:

1. **Xác nhận tính đúng đắn:** kiểm tra race condition, deadlock, kết quả sai và điều kiện đồng bộ. Tối ưu hiệu năng chỉ có ý nghĩa khi kết quả vẫn đúng.
2. **Lập mốc đo:** đo phiên bản tuần tự và song song với cùng dữ liệu, số luồng, cấu hình máy và cách biên dịch. Tính \(S(p)\) và \(E(p)\).
3. **Đo theo luồng:** ghi lại thời gian xử lý, số phần tử hoặc số task của từng luồng. Chênh lệch lớn gợi ý mất cân bằng.
4. **Đo chờ và đồng bộ:** kiểm tra khóa, atomic, barrier và hàng đợi. Nếu chờ tập trung quanh một tài nguyên, thử phân vùng hoặc gom cập nhật.
5. **Kiểm tra bộ nhớ:** đo băng thông, cache miss và sự kiện coherence nếu có. Xem các luồng có ghi các địa chỉ gần nhau hay không.
6. **Thay đổi một yếu tố:** đổi lịch, kích thước khối, cách tích lũy hoặc căn chỉnh dữ liệu; giữ các điều kiện khác ổn định để biết nguyên nhân của thay đổi.
7. **Đo lại trên nhiều mức song song:** thử 1, 2, 4, 8 luồng hoặc các mức phù hợp với máy. Tìm điểm bão hòa thay vì giả định số luồng càng lớn càng tốt.
8. **Kiểm tra chi phí phụ:** tính cả bộ nhớ tăng, bước hợp nhất, chi phí tạo task, ảnh hưởng locality và thời gian khởi tạo.

Một tối ưu được xem là có cơ sở khi phép đo lặp lại cho thấy cải thiện ổn định, kết quả vẫn đúng và chi phí mới không làm xấu đi trường hợp tải quan trọng khác.

## 8. Những nhầm lẫn thường gặp

- **Cho rằng atomic luôn rẻ hơn khóa.** Atomic có thể hiệu quả với cập nhật ít tranh chấp, nhưng một biến nóng được hàng chục lõi cập nhật liên tục vẫn là điểm nghẽn.
- **Cho rằng chia đều số phần tử là chia đều công việc.** Chi phí mỗi phần tử có thể khác nhau; cần đo hoặc ước lượng chi phí thực tế.
- **Cho rằng chia sẻ giả là race condition.** Hai luồng có thể ghi hai biến khác nhau mà không vi phạm tính đúng đắn, nhưng vẫn gây trao đổi dòng cache.
- **Cho rằng thêm padding luôn tăng tốc.** Padding tăng footprint bộ nhớ và có thể làm giảm locality; chỉ dùng khi đo cho thấy lợi ích.
- **Cho rằng dynamic luôn tốt hơn static.** Lập lịch động giảm mất cân bằng nhưng thêm chi phí phân phối, đồng bộ và có thể làm dữ liệu kém cục bộ.
- **Chỉ đo tổng thời gian.** Tổng thời gian cho biết có vấn đề nhưng ít nói nguyên nhân. Cần kết hợp số liệu theo luồng, thời gian chờ và hành vi bộ nhớ.
- **Tối ưu nhiều thứ cùng lúc.** Nếu đổi lịch, cấu trúc dữ liệu và cách căn chỉnh trong một lần, khó xác định thay đổi nào tạo ra hiệu quả.

## 9. Bài tập tự kiểm tra

### Bài 1: Tranh chấp hay mất cân bằng?

Một vòng lặp có 8 luồng. Bảy luồng hoàn thành sau khoảng 1 giây, luồng cuối hoàn thành sau 7 giây. Không có khóa dùng chung và CPU của luồng cuối luôn bận.

**Gợi ý đáp án:** Dấu hiệu chính là mất cân bằng tải. Thời gian vùng song song bị quyết định bởi luồng cuối. Cần kiểm tra phân phối dữ liệu, số phần tử và chi phí từng phần tử; sau đó cân nhắc lập lịch động, chia lại miền công việc hoặc work stealing.

### Bài 2: Một bộ đếm nguyên tử

Khi tăng số luồng từ 2 lên 16, chương trình đếm giảm tốc. Mọi luồng gọi `fetch_add` trên cùng một biến nguyên tử sau mỗi phần tử.

**Gợi ý đáp án:** Đây là dấu hiệu tranh chấp trên vị trí cập nhật chung. Thử tích lũy cục bộ và rút gọn theo lô, sau đó đo lại. Đổi sang một kiểu atomic khác mà vẫn cập nhật cùng địa chỉ thường không giải quyết được điểm nóng.

### Bài 3: Hai bộ đếm riêng

Luồng 0 tăng `counts[0]`, luồng 1 tăng `counts[1]`; hai phần tử là hai địa chỉ khác nhau. Khi thêm padding giữa chúng, thời gian chạy giảm đáng kể.

**Gợi ý đáp án:** Kết quả phù hợp với chia sẻ giả. Cần kiểm tra kích thước dòng cache và bố trí thực tế để xác nhận. Hai biến riêng không đồng nghĩa với hai dòng cache riêng.

### Bài 4: Chọn lập lịch

Một vòng lặp xử lý ảnh có thời gian xử lý mỗi điểm ảnh gần như bằng nhau và các điểm ảnh nằm liên tiếp trong bộ nhớ. Nên bắt đầu thử với `static` hay `dynamic`? Vì sao?

**Gợi ý đáp án:** Bắt đầu với `static` vì công việc tương đối đều, chi phí lập lịch thấp và phân vùng liên tiếp hỗ trợ locality. Chỉ chuyển sang `dynamic` nếu đo cho thấy thời gian xử lý thực tế lệch đáng kể.

### Bài 5: Chọn biện pháp cho histogram lệch

Một histogram có hàng triệu giá trị nhưng phần lớn rơi vào một nhóm. Mỗi luồng cập nhật trực tiếp một histogram chung bằng atomic. Biện pháp nào nên thử trước?

**Gợi ý đáp án:** Dùng histogram cục bộ theo luồng hoặc theo nhóm luồng rồi hợp nhất. Cách này giảm số cập nhật tranh chấp vào nhóm nóng. Cần cân nhắc bộ nhớ \(O(pK)\) và chi phí hợp nhất; với \(K\) lớn có thể cần cấu trúc thưa hoặc chia lô.

## 10. Kết luận

Tranh chấp làm các luồng chờ cùng tài nguyên; mất cân bằng làm một số luồng phải xử lý lâu hơn và giữ các luồng khác ở trạng thái rảnh; chia sẻ giả khiến các luồng ghi dữ liệu độc lập nhưng vẫn phải trao đổi quyền sở hữu dòng cache. Phân biệt đúng ba hiện tượng giúp chọn cách sửa phù hợp: giảm cập nhật chung, phân phối việc theo chi phí hoặc bố trí dữ liệu để giảm coherence. Mọi thay đổi cần được đánh giá bằng phép đo có đối chứng, nhiều lần lặp và kiểm tra tính đúng đắn.
