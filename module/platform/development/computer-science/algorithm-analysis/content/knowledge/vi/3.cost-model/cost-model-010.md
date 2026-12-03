# Phân biệt số phép toán lý thuyết với thời gian đồng hồ

Khi đánh giá một thuật toán, ta thường gặp hai loại kết quả: số phép toán được phân tích bằng toán học và số giây đo được khi chương trình chạy. Hai kết quả này liên quan với nhau nhưng không đồng nhất. **Số phép toán lý thuyết** mô tả lượng công việc theo một mô hình tính toán đã chọn; **thời gian đồng hồ** (*wall-clock time* hay *elapsed time*) đo khoảng thời gian thực tế trôi qua từ lúc bắt đầu đến lúc kết thúc một tác vụ.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta dùng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi và mô hình chi phí để dự đoán cách lượng công việc tăng theo kích thước đầu vào. Ta cũng dùng đo thực nghiệm để kiểm tra hiệu năng trên máy thật. Muốn diễn giải đúng kết quả, cần phân biệt điều mô hình lý thuyết cho biết với điều đồng hồ đo được.

## 1. Hai đại lượng trả lời hai câu hỏi khác nhau

Số phép toán lý thuyết trả lời câu hỏi: **Thuật toán phải thực hiện bao nhiêu đơn vị công việc theo mô hình đã chọn khi đầu vào có kích thước `n`?** Thời gian đồng hồ trả lời câu hỏi: **Người dùng phải chờ bao lâu để tác vụ hoàn thành trên môi trường đang chạy?**

| Khía cạnh | Số phép toán lý thuyết | Thời gian đồng hồ |
|---|---|---|
| Đơn vị | Phép so sánh, phép cộng, lần truy cập, thao tác từ máy... | Giây, mili giây, micro giây hoặc nano giây |
| Cách thu được | Phân tích thuật toán theo mô hình chi phí | Đo khi chương trình chạy |
| Phụ thuộc chính | Thuật toán, kích thước và loại đầu vào, mô hình phép toán | Thuật toán, dữ liệu, phần cứng, hệ điều hành, tải hệ thống và môi trường chạy |
| Mục đích | Hiểu xu hướng tăng trưởng và so sánh về mặt thuật toán | Đánh giá độ trễ thực tế trong một môi trường cụ thể |
| Khả năng khái quát | Có thể áp dụng cho nhiều máy nếu giả định mô hình phù hợp | Kết quả gắn với cấu hình và điều kiện đo |

Một thuật toán có thể thực hiện ít phép toán hơn nhưng mất nhiều thời gian hơn trên một máy cụ thể. Ngược lại, thuật toán có nhiều phép toán hơn vẫn có thể chạy nhanh hơn nhờ truy cập bộ nhớ tuần tự, lệnh được tối ưu tốt hoặc tận dụng song song. Vì vậy, không nên xem số phép toán là số giây, cũng không nên dùng một lần đo để thay thế phân tích độ phức tạp.

## 2. Số phép toán lý thuyết được xác định như thế nào?

Để đếm phép toán, trước hết phải chọn mô hình tính toán. Mô hình quy định những thao tác nào được xem là cơ bản và chi phí của chúng. Ví dụ, trong một mô hình RAM hoặc word-RAM, ta có thể xem phép so sánh hai số nguyên vừa trong một từ, phép cộng một từ và truy cập một ô nhớ là những thao tác có chi phí hằng số.

Với thuật toán `A` và đầu vào `x`, ký hiệu `C_A(x)` là số thao tác được đếm theo mô hình. Nếu kích thước đầu vào là `n`, ta có thể quan tâm đến:

- **Trường hợp tốt nhất:** số thao tác ít nhất trên các đầu vào hợp lệ có kích thước `n`.
- **Trường hợp xấu nhất:** số thao tác nhiều nhất trên các đầu vào hợp lệ có kích thước `n`.
- **Trường hợp trung bình:** số thao tác kỳ vọng theo một phân phối đầu vào được nêu rõ.
- **Trường hợp khấu hao:** chi phí trung bình trên một chuỗi thao tác, được chứng minh bằng phân tích khấu hao.

Ví dụ, tìm kiếm tuyến tính trong mảng có `n` phần tử có thể dừng ngay ở phần tử đầu tiên hoặc phải kiểm tra toàn bộ mảng. Nếu phần tử cần tìm luôn có mặt và vị trí của nó phân bố đều, số phép so sánh kỳ vọng là `(n + 1)/2`. Nếu phần tử không có mặt, thuật toán thực hiện `n` phép so sánh. Phân phối đầu vào và điều kiện của bài toán làm thay đổi kết quả phân tích.

### 2.1. Đếm phép toán không có nghĩa là đếm dòng mã

Một dòng mã có thể tương ứng với nhiều thao tác cơ bản; nhiều dòng mã cũng có thể được trình biên dịch kết hợp hoặc loại bỏ. Chẳng hạn:

```text
for i = 0 to n - 1:
    total = total + A[i]
```

Trong một mô hình đơn giản, mỗi vòng lặp có thể được phân tích thành một lần đọc phần tử, một phép cộng, một số phép gán, tăng chỉ số và kiểm tra điều kiện. Tổng số thao tác có dạng `a n + b`, với các hằng số phụ thuộc quy ước đếm. Vì vậy, thời gian theo mô hình là `Θ(n)`.

Khi chuyển sang mã máy, trình biên dịch có thể dùng thanh ghi, vector hóa nhiều phần tử, gộp lệnh hoặc thay đổi cách lặp. Số dòng mã, số thao tác trừu tượng và số lệnh máy là ba cách mô tả khác nhau.

### 2.2. Mô hình đơn vị và mô hình chi phí có trọng số

Mô hình đơn vị gán cùng một chi phí cho mọi thao tác cơ bản. Cách này đơn giản và thường đủ để xác định bậc tăng trưởng. Tuy nhiên, trên một hệ thống thật, đọc một phần tử trong cache, đọc từ RAM và đọc từ đĩa có chi phí rất khác nhau.

Một mô hình chi phí có trọng số có thể biểu diễn tổng chi phí như:

\[
C(n)=\sum_{i=1}^{m} c_i f_i(n),
\]

trong đó `f_i(n)` là số lần thực hiện thao tác loại `i`, còn `c_i` là chi phí gán cho mỗi thao tác loại đó. Nếu tất cả `c_i` là hằng số dương độc lập với `n`, mô hình có thể giữ nguyên bậc tiệm cận so với tổng số thao tác. Nhưng các hằng số khác nhau vẫn có thể tạo ra chênh lệch lớn khi triển khai.

Nếu một thao tác như đọc đĩa có chi phí thay đổi theo kích thước dữ liệu hoặc trạng thái hệ thống, không thể luôn gói nó thành một hằng số duy nhất. Khi đó cần mô hình I/O, mô hình cache hoặc một mô hình chi tiết hơn.

## 3. Thời gian đồng hồ là gì?

**Thời gian đồng hồ** là khoảng thời gian thực trôi qua giữa hai mốc đo. Nếu một tác vụ bắt đầu tại `t_start` và kết thúc tại `t_end`, thời gian trôi qua là:

\[
T_{elapsed}=t_{end}-t_{start}.
\]

Đại lượng này bao gồm thời gian CPU thực thi, thời gian chờ I/O, thời gian chờ khóa hoặc tài nguyên, thời gian bị hệ điều hành tạm dừng để chạy tác vụ khác và những khoảng chờ khác nằm trong phạm vi đo.

Đối với người dùng, wall-clock time thường gần với trải nghiệm chờ đợi. Một yêu cầu đọc dữ liệu từ mạng có thể chỉ dùng ít CPU nhưng vẫn mất vài trăm mili giây do độ trễ mạng. Một tác vụ tính toán có thể dùng CPU liên tục và có wall-clock time gần với CPU time.

### 3.1. Wall-clock time và CPU time

Hai khái niệm thường bị nhầm lẫn:

- **Wall-clock time:** Khoảng thời gian thực trôi qua từ đầu đến cuối tác vụ.
- **CPU time:** Tổng thời gian bộ xử lý đã dành để thực thi mã của tiến trình hoặc luồng được đo, theo định nghĩa của hệ điều hành và công cụ.

Với tác vụ một luồng chạy liên tục trên một lõi, CPU time có thể gần với wall-clock time. Nếu tác vụ chờ mạng hoặc đĩa, wall-clock time có thể lớn hơn CPU time nhiều. Với chương trình đa luồng chạy đồng thời trên nhiều lõi, tổng CPU time có thể lớn hơn wall-clock time.

Ví dụ, một tác vụ mất `2` giây theo đồng hồ, trong đó tiến trình dùng CPU `0,4` giây và chờ I/O khoảng thời gian còn lại. Một tác vụ song song khác có thể hoàn tất trong `2` giây nhưng tổng CPU time của các luồng cộng lại là `6` giây vì nhiều lõi cùng làm việc.

### 3.2. Thời gian CPU không phải số chu kỳ cố định

CPU time đo thời gian bộ xử lý dành cho tiến trình, còn số chu kỳ CPU (*cycles*) là một đại lượng khác. Tốc độ xung nhịp, thay đổi tần số, trạng thái tiết kiệm điện, tranh chấp tài nguyên và loại lệnh ảnh hưởng đến quan hệ giữa chu kỳ và thời gian.

Một phép toán trừu tượng có thể được biên dịch thành một hoặc nhiều lệnh máy; một lệnh máy có thể cần nhiều chu kỳ hoặc được thực hiện chồng lấp với lệnh khác. Vì vậy, không thể lấy số phép toán lý thuyết rồi chia cho một tần số CPU danh nghĩa để có thời gian chạy chính xác.

## 4. Những yếu tố làm thời gian thực khác với số phép toán

Thời gian đồng hồ chịu ảnh hưởng của nhiều yếu tố mà mô hình đếm thao tác đơn giản thường không mô tả.

### 4.1. Phần cứng và kiến trúc bộ xử lý

- **Tần số và trạng thái CPU:** Bộ xử lý có thể tăng hoặc giảm tần số tùy tải, nhiệt độ và giới hạn năng lượng.
- **Pipeline và thực thi ngoài thứ tự:** CPU có thể chồng lấp hoặc sắp xếp lại các lệnh khi điều kiện cho phép.
- **Vector hóa:** Một lệnh SIMD có thể xử lý nhiều phần tử cùng lúc.
- **Số lõi:** Các phần độc lập có thể chạy đồng thời nếu thuật toán và môi trường hỗ trợ.
- **Cache và băng thông bộ nhớ:** Truy cập dữ liệu tuần tự thường có đặc tính khác truy cập ngẫu nhiên; cache miss có thể làm tác vụ chậm đáng kể.
- **Phân nhánh:** Dự đoán nhánh sai có thể làm mất công việc đã thực hiện trong pipeline.

### 4.2. Hệ điều hành và môi trường thực thi

Hệ điều hành quyết định khi nào tiến trình được cấp CPU, quản lý bộ nhớ ảo, xử lý ngắt và điều phối I/O. Máy đang chạy nhiều tác vụ có thể làm một chương trình bị gián đoạn dù số phép toán của chương trình không thay đổi.

Môi trường thực thi cũng có ảnh hưởng: trình biên dịch và mức tối ưu hóa, thư viện, runtime, bộ thu gom rác, trình thông dịch hoặc JIT compiler. Với chương trình JIT, các lần chạy đầu có thể bao gồm chi phí biên dịch hoặc khởi động, còn những lần chạy sau dùng mã đã được tối ưu.

### 4.3. Dữ liệu và trạng thái hệ thống

Hai đầu vào có cùng kích thước `n` vẫn có thể có thời gian khác nhau vì cấu trúc dữ liệu khác nhau. Ví dụ, tìm kiếm tuyến tính có thể kết thúc sớm nếu phần tử nằm đầu mảng; sắp xếp có thể xử lý nhanh hơn trên dữ liệu gần có thứ tự tùy thuật toán; dữ liệu đã nằm trong cache có thể được đọc nhanh hơn dữ liệu chưa được nạp.

Thời gian còn phụ thuộc trạng thái hệ thống tại thời điểm đo: dữ liệu đã nằm trong cache hệ thống hay chưa, ổ đĩa đang bận hay không, mạng có độ trễ cao hay thấp, bộ nhớ có bị áp lực hay không.

## 5. Quan hệ giữa số phép toán và thời gian đồng hồ

Trong một mô hình đơn giản, nếu mỗi thao tác có chi phí trung bình `c` và thuật toán thực hiện `C(n)` thao tác, ta có thể hình dung:

\[
T(n)\approx c\cdot C(n).
\]

Đây là cách diễn giải gần đúng, không phải công thức dự đoán thời gian chính xác trên phần cứng hiện đại. `c` có thể thay đổi theo loại thao tác, vị trí dữ liệu, mức độ song song và trạng thái máy. Một mô hình có trọng số chi tiết hơn dùng tổng `\sum_i c_i f_i(n)`.

Phân tích tiệm cận thường tập trung vào tốc độ tăng trưởng khi `n` lớn. Thời gian thực ở kích thước nhỏ còn chịu ảnh hưởng mạnh của hằng số, chi phí khởi tạo, cấp phát bộ nhớ và cách triển khai.

### 5.1. Vì sao thuật toán có bậc tốt hơn chưa chắc chạy nhanh hơn với mọi đầu vào?

Giả sử thuật toán A có thời gian `T_A(n)=100n` và thuật toán B có thời gian `T_B(n)=n^2`, với đơn vị chi phí giả định như nhau. B có bậc tăng trưởng xấu hơn, nhưng khi `n` còn nhỏ, B có thể thực hiện ít thao tác hơn A. Điểm giao thỏa mãn:

\[
100n=n^2\quad\Longrightarrow\quad n=100.
\]

Với `n < 100`, mô hình đơn giản này cho B ít thao tác hơn; với `n > 100`, A ít thao tác hơn. Trên máy thật, hằng số và cách truy cập dữ liệu có thể làm điểm giao thay đổi.

Điều này không làm mất ý nghĩa của phân tích tiệm cận. Phân tích cho biết xu hướng khi quy mô tăng lớn; benchmark cho biết hiệu năng trong miền kích thước và môi trường cụ thể.

### 5.2. Một số phép toán có chi phí không tương đương

Xét hai thuật toán đều có `O(n)` thao tác ở mức đếm thô. Một thuật toán quét mảng tuần tự; thuật toán kia thực hiện `n` lần truy cập ngẫu nhiên vào những vị trí cách xa nhau. Số lần truy cập có thể cùng là `n`, nhưng thuật toán thứ hai có thể chịu nhiều cache miss hơn.

Tương tự, `n` phép cộng số nguyên một từ không có chi phí như `n` phép nhân ma trận lớn, `n` lần đọc đĩa hoặc `n` yêu cầu mạng. Khi các loại thao tác có chi phí chênh lệch đáng kể, cần chọn mô hình có trọng số hoặc mô hình chuyên biệt.

## 6. Đo thời gian thực nghiệm đúng cách

Đo thời gian giúp trả lời thuật toán chạy nhanh đến đâu trong một môi trường xác định. Một kết quả đáng tin cậy cần kiểm soát điều kiện đo và mô tả đủ thông tin để người khác có thể lặp lại.

### 6.1. Chọn đồng hồ phù hợp

Để đo khoảng thời gian, nên dùng đồng hồ đơn điệu có độ phân giải cao (*monotonic high-resolution timer*). Đồng hồ đơn điệu không nhảy lùi hoặc tiến bất thường do đồng bộ giờ hệ thống. Trong Python, `time.perf_counter()` hoặc `time.perf_counter_ns()` thường phù hợp để đo wall-clock duration.

Không nên lấy hai lần đọc thời gian lịch như `datetime.now()` để benchmark chính xác: thời gian hệ thống có thể được điều chỉnh, và độ phân giải có thể không phù hợp. Nếu cần đo CPU time của tiến trình trong Python, có thể dùng `time.process_time()` hoặc `time.process_time_ns()`; hàm này không tính thời gian chờ ngủ hoặc I/O theo cách wall-clock đo.

Ví dụ đo một hàm bằng thời gian đồng hồ:

```python
import statistics
import time

def benchmark(fn, repeats=9):
    # Làm nóng mã và dữ liệu trước khi lấy mẫu.
    fn()
    fn()
    samples = []

    for _ in range(repeats):
        start = time.perf_counter_ns()
        fn()
        elapsed = time.perf_counter_ns() - start
        samples.append(elapsed)

    return statistics.median(samples)
```

Hàm trên trả về trung vị của các mẫu tính bằng nano giây. Nó chỉ là khung đo cơ bản: `fn` cần thực hiện cùng một lượng công việc ở mỗi lần gọi; việc tạo dữ liệu đầu vào, dọn dẹp hoặc ghi kết quả cần được đặt trong hay ngoài vùng đo một cách có chủ đích.

### 6.2. Kiểm soát các yếu tố gây nhiễu

Khi so sánh hai cách cài đặt, hãy:

1. Dùng cùng máy, hệ điều hành, phiên bản runtime và cấu hình tối ưu hóa.
2. Dùng cùng bộ dữ liệu hoặc các bộ dữ liệu có đặc điểm tương đương.
3. Tách thời gian khởi tạo, nạp dữ liệu và biên dịch khỏi phần cần đo nếu chúng không thuộc tác vụ đang nghiên cứu.
4. Làm nóng chương trình khi có JIT hoặc cache, đồng thời xác định rõ đang đo trạng thái nóng hay lạnh.
5. Chạy lặp lại nhiều lần và báo cáo trung vị, phân vị hoặc độ phân tán thay vì chỉ chọn mẫu nhanh nhất.
6. Hạn chế tác vụ nền và ghi lại điều kiện tải hệ thống.
7. Kiểm tra kết quả đầu ra để chắc rằng hai chương trình thực sự làm cùng một công việc.

Không phải benchmark nào cũng nên loại bỏ chi phí khởi động hoặc cache lạnh. Nếu người dùng thường chạy chương trình đúng một lần, chi phí khởi động là một phần của trải nghiệm và nên được đo riêng hoặc đưa vào tổng thời gian. Cách đo phải khớp với câu hỏi cần trả lời.

### 6.3. Báo cáo kết quả có thể diễn giải

Một báo cáo benchmark nên ghi:

- Thuật toán và phiên bản cài đặt.
- Kích thước, cấu trúc và cách tạo dữ liệu đầu vào.
- Phần cứng, hệ điều hành, runtime và cờ biên dịch quan trọng.
- Phạm vi bắt đầu và kết thúc của phép đo.
- Số lần lặp, cách làm nóng và thống kê được báo cáo.
- Đơn vị thời gian và mức độ biến thiên giữa các lần chạy.
- Tình trạng kiểm tra tính đúng đắn của kết quả.

Nếu chỉ ghi “thuật toán chạy trong 0,2 giây”, người đọc không biết đó là một lần chạy hay trung vị, có tính thời gian đọc tệp hay không, và chạy trên kích thước đầu vào nào.

## 7. Độ trễ, thông lượng và thời gian CPU

Ngoài wall-clock time, hệ thống thường cần phân biệt thêm các đại lượng:

- **Độ trễ (latency):** Thời gian từ lúc một yêu cầu được gửi đến lúc có kết quả tương ứng. Độ trễ thường được đo cho từng yêu cầu hoặc theo phân vị như p50, p95, p99.
- **Thông lượng (throughput):** Số lượng yêu cầu hoặc đơn vị công việc hoàn thành trong một đơn vị thời gian, ví dụ yêu cầu mỗi giây.
- **CPU time:** Lượng thời gian CPU thực thi cho tiến trình hoặc luồng được đo.
- **Thời gian đồng hồ:** Khoảng thời gian thực trôi qua trong phạm vi đo.

Một hệ thống có thể tăng thông lượng bằng cách xử lý nhiều yêu cầu song song nhưng làm độ trễ của một số yêu cầu tăng do tranh chấp tài nguyên. Vì vậy, chỉ đo thời gian trung bình có thể bỏ sót trải nghiệm của những yêu cầu chậm nhất.

Với thuật toán song song, tổng công việc (*work*) và độ sâu (*depth* hoặc *span*) là các đại lượng lý thuyết quan trọng. Tổng công việc gần với lượng phép toán phải thực hiện; độ sâu mô tả chuỗi phụ thuộc dài nhất. Wall-clock time còn phụ thuộc số bộ xử lý, chi phí tạo luồng, đồng bộ và giao tiếp. Tăng số lõi không bảo đảm thời gian giảm theo cùng tỷ lệ.

## 8. Ví dụ so sánh phân tích và đo thực nghiệm

Giả sử cần tìm một khóa trong mảng đã sắp xếp. Ta so sánh tìm kiếm tuyến tính và tìm kiếm nhị phân:

| Thuật toán | Số phép so sánh trong trường hợp xấu nhất | Độ phức tạp thời gian theo mô hình |
|---|---:|---|
| Tìm kiếm tuyến tính | Tối đa `n` | `O(n)` |
| Tìm kiếm nhị phân | `O(log n)` | `O(log n)` |

Phân tích cho biết tìm kiếm nhị phân tăng chậm hơn theo `n`, với điều kiện mảng đã sắp xếp và truy cập phần tử có chi phí phù hợp với mô hình. Tuy nhiên, nếu mảng rất nhỏ, chi phí điều khiển vòng lặp, tính chỉ số hoặc nhánh có thể khiến hai cách chạy gần nhau. Nếu dữ liệu chưa sắp xếp và phải sắp xếp trước, chi phí tiền xử lý cũng cần được tính vào bài toán tổng thể.

Một benchmark có thể đo riêng:

- Thời gian tìm kiếm trên mảng đã được chuẩn bị sẵn.
- Thời gian bao gồm cả việc sắp xếp dữ liệu.
- Tổng thời gian của nhiều truy vấn trên cùng một mảng.

Ba phép đo trả lời ba câu hỏi khác nhau. Nếu có nhiều truy vấn trên cùng dữ liệu, chi phí sắp xếp một lần có thể được phân bổ qua các truy vấn. Nếu chỉ có một truy vấn, tiền xử lý có thể chiếm phần lớn tổng thời gian.

## 9. Cách kết hợp phân tích lý thuyết và thực nghiệm

Một quy trình đánh giá có thể tiến hành theo các bước:

1. **Xác định đặc tả:** Nêu rõ đầu vào hợp lệ, đầu ra, trường hợp biên và quy mô cần hỗ trợ.
2. **Chọn mô hình:** Xác định thao tác cơ bản, đơn vị chi phí, giả định về từ máy, bộ nhớ hoặc I/O.
3. **Phân tích:** Đếm thao tác, lập hệ thức truy hồi nếu cần, xác định trường hợp tốt nhất, xấu nhất hoặc trung bình.
4. **Dự đoán xu hướng:** Dùng `O`, `Θ`, `Ω` để mô tả tốc độ tăng trưởng và xác định kích thước mà thuật toán có thể gặp giới hạn.
5. **Thiết kế benchmark:** Chọn dữ liệu đại diện, môi trường đo và phạm vi thời gian phù hợp với câu hỏi.
6. **Đo và báo cáo:** Lặp lại phép đo, dùng thống kê thích hợp và ghi lại điều kiện thực nghiệm.
7. **Giải thích chênh lệch:** Xem xét hằng số, cache, I/O, song song, trình biên dịch, runtime và sự khác biệt giữa dữ liệu thử nghiệm với giả định lý thuyết.

Nếu kết quả đo khác xa dự đoán, hãy kiểm tra mô hình và phạm vi đo trước khi kết luận phân tích sai. Có thể mô hình đã bỏ qua một chi phí chi phối thực tế, chương trình đang đo một thao tác khác với dự định, hoặc dữ liệu chưa đại diện cho trường hợp cần hỗ trợ.

## 10. Những nhầm lẫn thường gặp

- **Đồng nhất `O(n)` với một số giây cụ thể:** Ký pháp tiệm cận mô tả tăng trưởng, không chỉ định tốc độ phần cứng.
- **Coi một phép toán trừu tượng bằng một lệnh máy:** Trình biên dịch và kiến trúc có thể ánh xạ khác nhau.
- **Chỉ đo một lần:** Một lần chạy có thể chịu ảnh hưởng của tải nền, cache hoặc lịch điều phối.
- **Dùng thời gian CPU thay cho thời gian người dùng chờ:** CPU time không bao gồm mọi khoảng chờ.
- **Chỉ báo cáo trung bình:** Trung bình có thể che khuất đuôi phân phối độ trễ.
- **So sánh các chương trình làm lượng công việc khác nhau:** Cần kiểm tra đầu ra và phạm vi tác vụ.
- **Bỏ qua tiền xử lý:** Sắp xếp, nạp dữ liệu hoặc biên dịch có thể là phần quan trọng của tác vụ tổng thể.
- **Cho rằng thuật toán có bậc tốt hơn luôn thắng ở mọi kích thước:** Hằng số và chi phí cố định có thể quyết định ở kích thước nhỏ.

## 11. Kết luận

Số phép toán lý thuyết là kết quả phân tích theo một mô hình tính toán; thời gian đồng hồ là khoảng thời gian thực tế trôi qua khi chạy chương trình trong một môi trường cụ thể. CPU time đo phần thời gian bộ xử lý dành cho tiến trình, còn wall-clock time còn bao gồm thời gian chờ và gián đoạn. Các đại lượng này bổ sung cho nhau nhưng không thể thay thế lẫn nhau.

Phân tích lý thuyết giúp hiểu thuật toán tăng chi phí thế nào khi đầu vào lớn lên. Đo thực nghiệm cho biết chương trình hoạt động ra sao trên phần cứng và dữ liệu cụ thể. Để đánh giá đáng tin cậy, hãy công bố mô hình và giả định, chọn đúng loại đồng hồ, kiểm soát điều kiện benchmark, đo lặp lại và giải thích chênh lệch bằng những chi phí mà mô hình trừu tượng có thể chưa bao quát.
