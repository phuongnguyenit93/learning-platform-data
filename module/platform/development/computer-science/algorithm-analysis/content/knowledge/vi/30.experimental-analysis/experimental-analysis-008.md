# Trung vị, phân vị, độ phân tán và các lần chạy bất thường

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Phân tích thực nghiệm**. Khi đo một thuật toán nhiều lần, kết quả hiếm khi giống hệt nhau. Hệ điều hành lập lịch tiến trình khác nhau, cache có thể nóng hoặc lạnh, bộ thu gom rác có thể chạy giữa một lần đo, thiết bị lưu trữ có độ trễ biến động và các worker có thể tranh chấp tài nguyên. Một bảng chỉ ghi thời gian trung bình không cho biết đầy đủ độ ổn định hoặc hành vi ở phần đuôi của phân bố.

Các thống kê như trung vị, phân vị, khoảng tứ phân vị và độ lệch tuyệt đối trung vị giúp mô tả dữ liệu benchmark theo nhiều góc nhìn. Chúng cũng hỗ trợ phát hiện những lần chạy bất thường, nhưng một giá trị khác biệt không tự động là lỗi cần xóa. Có thể đó là nhiễu đo, nhưng cũng có thể là một sự kiện thực mà người dùng sẽ gặp trong vận hành.

Bài học trình bày cách tóm tắt phân bố thời gian chạy, định nghĩa rõ phương pháp tính phân vị, đo độ phân tán, nhận diện ngoại lệ, phân biệt warm-up với sự cố, và báo cáo độ bất định khi so sánh thuật toán. Mục tiêu là đưa ra kết luận có thể kiểm tra, thay vì chọn một con số thuận lợi từ nhiều lần đo.

## 1. Dữ liệu thực nghiệm và đơn vị quan sát

Giả sử ta đo thời gian chạy của một thuật toán trên cùng cấu hình đầu vào nhiều lần. Kết quả là dãy số dương:

\[
x_1,x_2,\ldots,x_n
\]

Trong đó x_i là thời gian của lần chạy thứ i, n là số lần chạy được ghi nhận. Có thể đo bằng microsecond, millisecond hoặc second; mọi phép tính phải dùng cùng đơn vị.

### 1.1. Xác định đúng một lần chạy

Một lần chạy có thể là:
- Một lần khởi động chương trình và xử lý toàn bộ dữ liệu.
- Một request độc lập được gửi tới dịch vụ đang chạy.
- Một vòng lặp benchmark gồm nhiều thao tác, lấy thời gian tổng rồi chia cho số thao tác.
- Một lượt xử lý một tập dữ liệu trên một worker.

Không nên trộn các loại quan sát này trong cùng một mẫu. Ví dụ, thời gian khởi động tiến trình và thời gian của một request sau khi dịch vụ đã sẵn sàng đo hai giai đoạn khác nhau.

Nếu một lần benchmark gồm hàng nghìn thao tác trong cùng tiến trình, các thao tác đó có thể chia sẻ cache, JIT, bộ cấp phát và trạng thái runtime. Chúng không nhất thiết là hàng nghìn quan sát độc lập. Đơn vị thống kê nên phản ánh cách workload thực tế được thực hiện.

### 1.2. Ghi metadata cùng thời gian

Mỗi quan sát nên đi kèm thông tin đủ để giải thích kết quả:
- Phiên bản chương trình, commit hoặc build.
- Kích thước và đặc điểm đầu vào.
- CPU, bộ nhớ, hệ điều hành và runtime.
- Cấu hình compiler và tham số chạy.
- Số worker, thread hoặc tiến trình.
- Trạng thái cache và việc có tính thời gian khởi động hay không.
- Thời điểm đo, trạng thái tải hệ thống và các sự kiện đáng chú ý.
- Đơn vị đo và phương pháp lấy thời gian.

Nếu thiếu metadata, một lần chạy chậm có thể bị gán nhầm cho thuật toán trong khi nguyên nhân là một tiến trình nền hoặc một lần page fault.

### 1.3. Phân bố thời gian thường lệch phải

Thời gian chạy là đại lượng không âm. Nhiều benchmark có phần lớn lần chạy tập trung quanh một vùng, nhưng một số lần chậm hơn đáng kể do tranh chấp tài nguyên, thu gom rác hoặc I/O. Phân bố vì thế thường có đuôi phải dài.

Với dữ liệu lệch phải, trung bình số học có thể bị kéo lên bởi một vài lần chạy lớn. Trung vị và các phân vị thường mô tả tốt hơn mức điển hình và hành vi đuôi.

### 1.4. Thống kê mô tả không thay thế mô hình độ phức tạp

Một benchmark có thể cho thấy trung vị tăng gần tuyến tính khi n tăng, nhưng điều đó không chứng minh cận O(n) cho mọi đầu vào. Phân tích tiệm cận là lập luận về thuật toán; thống kê thực nghiệm mô tả những đầu vào, môi trường và lần chạy đã quan sát.

Hai cách tiếp cận bổ sung cho nhau:
- Phân tích lý thuyết giải thích cơ chế và giới hạn.
- Thực nghiệm kiểm tra hằng số, hiệu ứng cache, runtime và hành vi trên workload cụ thể.

## 2. Trung bình và trung vị

### 2.1. Trung bình số học

Trung bình của n quan sát là:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Trung bình dùng mọi giá trị và có các tính chất đại số hữu ích. Tuy nhiên, nó nhạy với giá trị rất lớn hoặc rất nhỏ.

Ví dụ, thời gian của năm lần chạy là:

\[
10,\ 10,\ 11,\ 12,\ 57\text{ ms}
\]

Trung bình:

\[
\bar{x}=\frac{10+10+11+12+57}{5}=20\text{ ms}
\]

Bốn lần chạy nằm trong khoảng 10–12 ms, nhưng trung bình là 20 ms do một lần mất 57 ms.

### 2.2. Trung vị

Trung vị là giá trị nằm giữa sau khi sắp xếp dữ liệu tăng dần.

Gọi dãy đã sắp xếp là:

\[
x_{(1)}\leq x_{(2)}\leq\cdots\leq x_{(n)}
\]

Nếu n lẻ:

\[
\operatorname{Median}(x)=x_{((n+1)/2)}
\]

Nếu n chẵn, một quy ước phổ biến là lấy trung bình hai giá trị giữa:

\[
\operatorname{Median}(x)
=\frac{x_{(n/2)}+x_{(n/2+1)}}{2}
\]

Với ví dụ trên, dãy đã sắp xếp là 10, 10, 11, 12, 57 ms. Trung vị bằng 11 ms, phản ánh mức điển hình của phần lớn lần chạy tốt hơn trung bình.

### 2.3. Khi nào nên báo cáo trung vị?

Trung vị phù hợp khi:
- Dữ liệu lệch hoặc có một số lần chạy rất chậm.
- Muốn mô tả lần chạy ở giữa phân bố.
- Benchmark chịu ảnh hưởng của nhiễu hệ thống khó kiểm soát.
- Một số lần chạy có thể bị gián đoạn nhưng chưa đủ căn cứ để loại bỏ.

Trung vị không cho biết độ phân tán. Hai thuật toán có cùng trung vị nhưng một thuật toán có thời gian rất ổn định còn thuật toán kia có đuôi chậm dài. Vì vậy, không nên báo cáo trung vị một mình.

### 2.4. Trung bình vẫn có ích

Nếu mọi lần chạy đều có ý nghĩa và mục tiêu là tổng thời gian kỳ vọng trên một phân bố workload, trung bình có thể là đại lượng quan trọng. Trung bình cũng phù hợp khi cộng chi phí qua nhiều tác vụ: tổng thời gian của nhiều tác vụ được liên hệ trực tiếp với tổng các quan sát.

Cách trình bày tốt thường nêu trung vị cùng một thước đo phân tán, và bổ sung trung bình nếu nó trả lời một câu hỏi vận hành cụ thể.

## 3. Phân vị và percentile

Phân vị p mô tả ngưỡng mà một tỷ lệ p của dữ liệu nằm ở hoặc dưới ngưỡng đó. Trong benchmark, các phân vị thường dùng gồm P50, P90, P95 và P99.

- P50 thường trùng với trung vị theo quy ước phổ biến.
- P90 là ngưỡng mà khoảng 90% quan sát không vượt qua.
- P95 mô tả phần đuôi chậm hơn P90.
- P99 tập trung vào các lần chạy rất chậm, nhưng cần nhiều quan sát để ước lượng ổn định.

### 3.1. Cách tính nearest-rank

Một quy ước đơn giản là nearest-rank. Với phân vị p trong khoảng (0,1], sắp xếp dữ liệu tăng dần và chọn:

\[
k=\lceil pn\rceil
\]

theo chỉ số bắt đầu từ 1. Khi đó:

\[
Q_p=x_{(k)}
\]

Ví dụ có 20 quan sát và muốn tính P90:

\[
k=\lceil0,9\cdot20\rceil=18
\]

P90 là giá trị ở vị trí 18 tính từ nhỏ lên.

### 3.2. Có nhiều quy ước phân vị

Một số thư viện dùng nội suy tuyến tính giữa hai điểm đã sắp xếp. Các phương pháp khác nhau có thể cho kết quả khác, đặc biệt khi n nhỏ.

Vì vậy, báo cáo phải nêu:
- Phần mềm hoặc hàm dùng để tính.
- Quy ước phân vị hoặc phương pháp nội suy.
- Cách xử lý dữ liệu trùng nhau.
- Số lượng quan sát n.

Không nên so sánh hai P95 được tính bằng hai quy ước khác nhau mà không ghi rõ.

### 3.3. Đọc P90, P95 và P99

Nếu P95 = 18 ms, có thể diễn giải rằng khoảng 95% quan sát không vượt 18 ms theo phương pháp ước lượng đã chọn; khoảng 5% nằm ở phần đuôi phía trên.

Phân vị không có nghĩa mọi request đều hoàn thành trong ngưỡng đó. P99 cũng không phải giới hạn trên tuyệt đối; khoảng 1% quan sát có thể lớn hơn.

Trong dịch vụ trực tuyến, phân vị đuôi quan trọng vì người dùng bị ảnh hưởng bởi các lần chậm hiếm gặp. Một hệ thống có P50 tốt nhưng P99 rất cao có thể vẫn tạo trải nghiệm không ổn định.

### 3.4. Cỡ mẫu ảnh hưởng phân vị đuôi

Với n = 100, phần 1% đuôi chỉ tương ứng trung bình một quan sát. P99 vì vậy rất nhạy với một giá trị đơn lẻ.

Với n = 1.000, phần 1% đuôi có khoảng 10 quan sát kỳ vọng. Ước lượng vẫn có thể biến động đáng kể. Muốn đánh giá P99 ổn định thường cần nhiều lần chạy hơn, đồng thời phải bảo đảm các quan sát đại diện cho workload và không bị tương quan quá mạnh.

Không có một cỡ mẫu duy nhất đúng cho mọi hệ thống. Cần chọn n dựa trên phân vị cần đo, mức biến động, độ rộng khoảng tin cậy chấp nhận được và chi phí thực nghiệm.

### 3.5. Phân vị không thể cộng tùy ý

P95 của tổng thời gian hai pha không nhất thiết bằng tổng P95 của từng pha. Các pha có thể tương quan hoặc phần đuôi của chúng xảy ra ở những lần chạy khác nhau.

Nếu cần phân vị của end-to-end latency, hãy đo trực tiếp thời gian end-to-end trên từng quan sát. Không cộng các phân vị thành phần rồi xem đó là phân vị tổng nếu chưa có chứng minh về quan hệ phân bố.
## 4. Độ phân tán: dữ liệu biến động bao nhiêu?

Độ phân tán cho biết các quan sát nằm gần hay xa trung tâm. Một giá trị trung tâm giống nhau có thể đi cùng mức biến động rất khác.

### 4.1. Khoảng biến thiên

Khoảng biến thiên là:

\[
R=x_{\max}-x_{\min}
\]

Nó dễ tính và cho biết khoảng cách giữa hai giá trị cực trị. Tuy nhiên, chỉ một quan sát bất thường cũng có thể làm R tăng mạnh. Vì vậy, range nhạy với ngoại lệ và phụ thuộc cỡ mẫu.

### 4.2. Khoảng tứ phân vị (IQR)

Q1 là phân vị 25%, Q3 là phân vị 75%. Khoảng tứ phân vị:

\[
\boxed{IQR=Q_3-Q_1}
\]

IQR mô tả độ rộng của 50% quan sát ở giữa. Nó ít nhạy với các giá trị cực trị hơn range và độ lệch chuẩn.

Khi báo cáo IQR, cần nêu quy ước tính Q1 và Q3. Với mẫu nhỏ, các phương pháp phân vị khác nhau có thể tạo IQR khác nhau.

### 4.3. Độ lệch tuyệt đối trung vị (MAD)

MAD được tính bằng cách lấy độ lệch tuyệt đối của từng quan sát so với trung vị, rồi lấy trung vị của các độ lệch:

\[
\boxed{
MAD=\operatorname{Median}(|x_i-\operatorname{Median}(x)|)
}
\]

MAD là thước đo bền vững trước một số giá trị ngoại lệ. Nếu một lần chạy cực chậm xuất hiện, MAD thường ít thay đổi hơn độ lệch chuẩn.

Với dữ liệu gần phân bố chuẩn, có thể dùng phiên bản chuẩn hóa:

\[
MAD_{\mathrm{normal}}\approx1,4826\cdot MAD
\]

Hệ số 1,4826 làm cho MAD chuẩn hóa có quy mô tương đương độ lệch chuẩn dưới giả định phân bố chuẩn. Thời gian benchmark thường lệch phải, nên không được mặc định dữ liệu chuẩn chỉ vì đã nhân hệ số này.

### 4.4. Phương sai và độ lệch chuẩn mẫu

Trung bình mẫu là \(\bar x\). Phương sai mẫu:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{s^2}
\]

Mẫu số n−1 thường được dùng để ước lượng phương sai tổng thể từ mẫu độc lập. Nếu dữ liệu là toàn bộ tổng thể cần mô tả, có thể dùng mẫu số n; báo cáo phải nêu quy ước.

Độ lệch chuẩn dùng mọi quan sát và nhấn mạnh sai lệch lớn vì bình phương độ lệch. Nó hữu ích khi phân bố không quá lệch và câu hỏi liên quan đến biến động quanh trung bình, nhưng có thể bị một lần chạy rất chậm chi phối.

### 4.5. Hệ số biến thiên

Hệ số biến thiên là:

\[
CV=\frac{s}{\bar{x}}
\]

CV không có đơn vị, giúp so sánh độ phân tán tương đối giữa các đại lượng có thang đo khác nhau. Chẳng hạn, độ lệch chuẩn 2 ms có ý nghĩa khác nhau nếu trung bình là 5 ms hoặc 500 ms.

CV không phù hợp khi trung bình bằng 0 hoặc rất gần 0. Với thời gian dương nhưng phân bố lệch mạnh, CV cũng có thể bị ảnh hưởng bởi đuôi dài; nên xem cùng median, IQR hoặc MAD.

### 4.6. Chọn thước đo phù hợp

| Thước đo | Tập trung vào | Nhạy với ngoại lệ? | Khi hữu ích |
|---|---|---|---|
| Range | Hai cực trị | Rất cao | Kiểm tra phạm vi tổng thể |
| IQR | 50% dữ liệu giữa | Thấp hơn | Mô tả độ phân tán bền vững |
| MAD | Độ lệch quanh median | Thấp | Dữ liệu lệch hoặc có spike |
| Độ lệch chuẩn | Độ lệch quanh mean | Cao | Phân bố tương đối ổn định |
| CV | Độ lệch chuẩn tương đối | Cao nếu mean bị kéo | So sánh biến động theo tỷ lệ |

Không có một thước đo duy nhất phù hợp mọi phân bố. Với benchmark thời gian, median + IQR hoặc median + MAD là một bộ tóm tắt bền vững thường hữu ích; P95/P99 bổ sung góc nhìn về đuôi.

## 5. Nhận diện lần chạy bất thường

Một lần chạy bất thường là quan sát khác biệt đáng kể so với phần còn lại hoặc so với mô hình kỳ vọng. Trong thống kê, nó thường được gọi là outlier. Trong benchmark, cần phân biệt ít nhất ba tình huống:

1. **Lỗi đo:** đồng hồ bị đọc sai, log ghép nhầm, đơn vị không nhất quán hoặc tiến trình bị lỗi.
2. **Nhiễu môi trường:** tiến trình nền, context switch, page fault, GC hoặc tải thiết bị tăng đột ngột.
3. **Hành vi hợp lệ nhưng hiếm:** cache miss, I/O chậm, nhánh dữ liệu khó hoặc request lớn mà hệ thống thật vẫn có thể gặp.

Cả ba có thể tạo giá trị xa trung tâm, nhưng cách xử lý khác nhau. Lỗi đo cần sửa quy trình; nhiễu môi trường cần ghi nhận và có thể chạy lại; hành vi hiếm hợp lệ thường phải được giữ trong đánh giá độ trễ đuôi.

### 5.1. Quy tắc 1,5×IQR

Một quy tắc thăm dò phổ biến xác định hàng rào:

\[
L=Q_1-1,5IQR
\]

\[
U=Q_3+1,5IQR
\]

Quan sát nhỏ hơn L hoặc lớn hơn U được gắn cờ để điều tra. Với thời gian chạy không âm, hàng rào dưới có thể âm; khi đó không có quan sát dương nào bị gắn cờ ở phía dưới.

Quy tắc này không phải phép kiểm định xác suất phổ quát. Nó là một heuristic mô tả dựa trên phân bố của mẫu. Với mẫu nhỏ hoặc phân bố có đuôi dài tự nhiên, nhiều quan sát hợp lệ có thể vượt hàng rào.

### 5.2. Modified z-score dựa trên MAD

Nếu MAD > 0, có thể tính:

\[
M_i=0,6745\frac{x_i-\widetilde{x}}{MAD}
\]

trong đó \(\widetilde{x}\) là trung vị. Một ngưỡng thăm dò thường dùng là:

\[
|M_i|>3,5
\]

Giá trị vượt ngưỡng được đánh dấu để kiểm tra. Đây không phải quy tắc loại bỏ tự động. Nếu MAD = 0, công thức không xác định; điều đó có thể xảy ra khi nhiều lần chạy bằng nhau do độ phân giải đồng hồ hoặc thời gian được làm tròn. Khi đó cần dùng phương pháp khác hoặc xem lại độ phân giải đo.

### 5.3. Vì sao không nên xóa ngoại lệ ngay?

Giả sử 99 lần chạy hoàn thành trong 10 ms và một lần mất 200 ms. Nếu 200 ms do một lần GC, người dùng thực tế có thể cũng gặp GC; loại nó khỏi mọi báo cáo sẽ che giấu tail latency.

Nếu lần chạy đó do người khác chiếm CPU trong lúc benchmark, nó có thể không đại diện cho môi trường mục tiêu. Nhưng cần có bằng chứng như log tải CPU hoặc sự kiện hệ thống, và quy tắc xử lý phải được xác định trước.

Quy trình hợp lý:
- Giữ dữ liệu gốc.
- Gắn cờ bằng quy tắc đã công bố.
- Điều tra metadata và log.
- Phân loại nguyên nhân.
- Chỉ loại khi chứng minh được lỗi đo hoặc vi phạm giao thức.
- Báo cáo số quan sát bị loại và lý do.
- Giữ riêng kết quả có và không có các quan sát bị loại nếu chúng ảnh hưởng kết luận.

### 5.4. Ngoại lệ có thể nằm ở cả hai phía

Một lần chạy quá chậm có thể do nhiễu hoặc workload khó. Một lần chạy nhanh bất thường cũng cần điều tra:
- Kết quả được lấy từ cache thay vì tính lại?
- Benchmark vô tình bỏ qua công việc?
- Compiler loại bỏ đoạn mã vì kết quả không được sử dụng?
- Dữ liệu đã được nạp sẵn hoặc trạng thái đã được warm-up?
- Đồng hồ hoặc bộ đếm thời gian bị dùng sai?

Không chỉ các giá trị lớn mới là đáng ngờ.

## 6. Các nguyên nhân thường tạo spike trong benchmark

### 6.1. Lập lịch hệ điều hành

Tiến trình có thể bị tạm dừng để chạy tác vụ khác. Context switch, interrupt và tranh chấp CPU làm một số lần đo dài hơn.

Có thể giảm nhiễu bằng cách dùng máy ít tải, ghi nhận tải nền và chạy nhiều lần. Pin tiến trình vào CPU đôi khi giúp kiểm soát biến động nhưng cũng có thể làm thay đổi hành vi scheduler; phải ghi cấu hình nếu sử dụng.

### 6.2. Thay đổi tần số và trạng thái CPU

CPU có thể tăng hoặc giảm tần số theo nhiệt độ, công suất và tải. Turbo boost giúp một số lần chạy nhanh hơn; throttling nhiệt có thể làm các lần sau chậm hơn.

Cần theo dõi nhiệt độ, tần số và trạng thái nguồn khi benchmark nhạy với biến động phần cứng. Chạy liên tục quá lâu có thể làm hệ thống nóng lên và tạo xu hướng thời gian tăng.

### 6.3. Cache và bộ nhớ

Lần đầu truy cập dữ liệu có thể chịu cache miss, TLB miss hoặc page fault. Những lần sau có thể nhanh hơn do dữ liệu đã nằm trong cache.

Cần quyết định mục tiêu là:
- **Cold run:** đo chi phí khi dữ liệu chưa nằm trong cache.
- **Warm run:** đo hiệu năng sau khi hệ thống đã làm nóng.
- **Mixed workload:** mô phỏng tỷ lệ cold/warm theo hoạt động thật.

Không trộn các chế độ này rồi chỉ báo cáo một trung vị.

### 6.4. Garbage collection và cấp phát

Runtime có GC có thể dừng hoặc làm chậm tiến trình khi thu gom bộ nhớ. Một benchmark cấp phát nhiều đối tượng có thể có một số lần chạy chứa GC pause.

Nếu workload sản xuất cũng cấp phát như vậy, GC là một phần của hiệu năng cần đo. Nếu mục tiêu chỉ là đo kernel tính toán, cần tách thời gian cấp phát và GC nhưng vẫn báo rõ phạm vi phép đo.

### 6.5. JIT và warm-up

Runtime biên dịch đúng lúc có thể tối ưu mã sau một số lần gọi. Các lần chạy đầu tiên có thể bao gồm:
- Nạp lớp hoặc module.
- Biên dịch JIT.
- Tạo cache nội bộ.
- Khởi tạo connection pool.
- Nạp dữ liệu hoặc chỉ mục.

Warm-up không phải lúc nào cũng là “ngoại lệ”. Nếu người dùng thường xuyên chạy chương trình từ trạng thái lạnh, chi phí khởi động là một phần quan trọng. Nếu dịch vụ chạy lâu dài, cần đo riêng startup latency và steady-state latency.

### 6.6. I/O và mạng

Độ trễ file system, SSD, mạng và dịch vụ phụ thuộc có thể biến động. Một lần đọc dữ liệu từ cache hệ điều hành khác với lần đọc thực sự từ thiết bị.

Đối với thuật toán phân tán, thời gian một request có thể phụ thuộc tải mạng, retransmission và hàng đợi. Cần ghi latency từng pha hoặc thông tin hệ thống nếu muốn giải thích spike.

### 6.7. Dữ liệu đầu vào không đồng nhất

Không phải mọi đầu vào cùng kích thước đều có cùng chi phí. Một cấu trúc dữ liệu có thể tạo nhiều va chạm hash hơn; một đồ thị có phân bố bậc khác; một truy vấn có thể đi sâu hơn trong cây.

Nếu các lần chạy dùng đầu vào khác nhau, biến động có thể đến từ thuật toán xử lý dữ liệu chứ không phải nhiễu đo. Hãy giữ đầu vào cố định khi đo độ nhiễu của cùng một workload, rồi thay đổi workload trong một thí nghiệm riêng.
## 7. Warm-up, steady state và các lần chạy độc lập

### 7.1. Tách giai đoạn khởi động

Nếu hệ thống cần warm-up, quy trình có thể gồm:
1. Khởi động tiến trình hoặc dịch vụ.
2. Chạy một số vòng warm-up không đưa vào mẫu steady-state.
3. Chờ hệ thống ổn định theo tiêu chí đã định.
4. Thu thập các lần đo chính.
5. Ghi riêng thời gian startup nếu đó là chỉ số cần quan tâm.

Số vòng warm-up không nên chọn tùy tiện. Có thể kiểm tra đường thời gian theo thứ tự chạy để xem khi nào kết quả ổn định, nhưng tránh bỏ những lần chậm chỉ vì chúng không thuận lợi.

### 7.2. Tiến trình mới và cùng tiến trình

Chạy mỗi mẫu trong một tiến trình mới giúp quan sát startup và trạng thái lạnh, nhưng thêm chi phí tạo tiến trình. Chạy nhiều mẫu trong cùng tiến trình giảm overhead nhưng các mẫu có thể phụ thuộc nhau qua cache, GC, JIT và allocator.

Chọn cách phù hợp với mục tiêu và mô tả rõ đơn vị quan sát.

### 7.3. Độc lập và tự tương quan

Các lần chạy liên tiếp không nhất thiết độc lập. Ví dụ:
- CPU nóng dần theo thời gian.
- Cache còn giữ dữ liệu từ lần trước.
- GC xuất hiện theo chu kỳ.
- Tải nền tăng hoặc giảm theo thời điểm.
- Dịch vụ có hàng đợi tích lũy.

Nếu có tự tương quan, coi mọi lần lặp là mẫu độc lập có thể làm khoảng tin cậy quá hẹp. Có thể chia dữ liệu thành các block thời gian, chạy nhiều phiên độc lập hoặc dùng phân tích phù hợp với chuỗi phụ thuộc.

### 7.4. Ngẫu nhiên hóa thứ tự chạy

Khi so sánh phiên bản A và B, không nên luôn chạy toàn bộ A trước rồi toàn bộ B sau nếu hệ thống có xu hướng nóng lên hoặc tải nền thay đổi.

Có thể:
- Xen kẽ A và B.
- Ngẫu nhiên hóa thứ tự trong từng cặp.
- Dùng cùng bộ dữ liệu cho hai phiên bản.
- Ghi thời điểm và trạng thái môi trường.

Thiết kế paired benchmark giúp giảm tác động của biến động chung nếu hai lần đo trong một cặp chịu điều kiện tương tự.

### 7.5. Không dùng vòng lặp lặp lại để giả tạo cỡ mẫu

Nếu một tiến trình chạy cùng thao tác một triệu lần trong một vòng lặp và chỉ đo tổng thời gian, đó có thể là một quan sát có độ chính xác tốt cho throughput trung bình của vòng lặp. Nó không tạo ra một triệu mẫu độc lập để ước lượng P99 latency.

Muốn đo phân vị latency của request, cần thu thời gian từng request hoặc một phương pháp sampling có thiết kế phù hợp. Cần tránh overhead của bộ đo làm thay đổi chính workload; có thể dùng sampling, nhưng phải công bố tỷ lệ lấy mẫu và giới hạn của nó.

## 8. Khoảng tin cậy và độ bất định

Một thống kê mẫu như trung vị hoặc P95 chỉ là ước lượng từ dữ liệu đã quan sát. Nếu lặp lại thí nghiệm với mẫu khác, kết quả có thể thay đổi.

Khoảng tin cậy biểu diễn độ bất định của ước lượng theo một phương pháp và giả định thống kê cụ thể. Ví dụ, khoảng tin cậy 95% cho trung vị không có nghĩa 95% các lần chạy nằm trong khoảng đó. Nó mô tả tính bất định của ước lượng trung vị.

### 8.1. Bootstrap cho trung vị

Bootstrap là phương pháp lấy mẫu lại từ dữ liệu đã quan sát:
1. Có n quan sát gốc.
2. Lấy ngẫu nhiên n quan sát có hoàn lại để tạo một mẫu bootstrap.
3. Tính trung vị của mẫu đó.
4. Lặp lại nhiều lần để tạo phân bố các trung vị bootstrap.
5. Lấy các phân vị thích hợp của phân bố bootstrap làm khoảng tin cậy.

Ví dụ, với mức 95%, một phương pháp percentile đơn giản lấy P2,5 và P97,5 của các trung vị bootstrap.

Bootstrap không sửa được dữ liệu thiên lệch hoặc thiết kế thí nghiệm sai. Nếu các quan sát phụ thuộc theo thời gian, lấy mẫu từng quan sát độc lập có thể không phù hợp; cần cân nhắc bootstrap theo block hoặc thu thập các phiên độc lập.

### 8.2. Khoảng tin cậy cho phân vị đuôi

Ước lượng P95 hoặc P99 thường cần nhiều mẫu hơn trung vị. Có thể bootstrap phân vị, nhưng với mẫu nhỏ, phần đuôi chứa quá ít điểm nên khoảng tin cậy rộng hoặc không ổn định.

Một báo cáo tốt nên ghi cả:
- Giá trị phân vị ước lượng.
- Cỡ mẫu.
- Khoảng tin cậy hoặc nhận xét về độ bất định.
- Phương pháp tính phân vị.
- Điều kiện đo và thời gian thu thập.

### 8.3. Trung vị của nhiều phiên

Nếu một benchmark chạy thành nhiều phiên độc lập, có thể tính trung vị trong mỗi phiên rồi so sánh giữa các phiên. Cách này giúp tránh một phiên dài có quá nhiều vòng lặp lấn át các phiên khác.

Cần nêu rõ thống kê được tính trên:
- Tất cả quan sát gộp lại.
- Trung vị từng phiên rồi lấy trung vị giữa phiên.
- Trung bình từng phiên rồi tổng hợp.

Các cách tổng hợp này trả lời câu hỏi khác nhau và có thể cho kết quả khác.

### 8.4. Khi nào chưa đủ dữ liệu?

Nếu P99 thay đổi mạnh khi thêm vài lần chạy, hoặc khoảng tin cậy rất rộng, kết luận nên ghi là chưa đủ dữ liệu để ước lượng ổn định. Không nên chọn một giá trị rồi trình bày như một giới hạn chắc chắn.

## 9. So sánh hai phiên bản bằng dữ liệu ghép cặp

Giả sử muốn so sánh phiên bản A và B. Chạy A trên đầu vào i được thời gian a_i, chạy B trên cùng đầu vào được thời gian b_i.

Có thể tính tỷ lệ tốc độ cho từng cặp:

\[
r_i=\frac{a_i}{b_i}
\]

Nếu r_i > 1, B nhanh hơn A trên cặp đó; nếu r_i < 1, B chậm hơn A.

Tập các tỷ lệ r_i cho biết biến động theo từng đầu vào hoặc từng cặp chạy. Có thể báo cáo trung vị của r_i và các phân vị của tỷ lệ.

### 9.1. Vì sao ghép cặp có ích?

Nếu đầu vào i khó hơn đầu vào j, cả A và B có thể đều chậm trên i. So sánh A_i với B_i trên cùng đầu vào loại bớt biến động do độ khó đầu vào.

Để ghép cặp hợp lý:
- Hai phiên bản dùng cùng dữ liệu và cấu hình.
- Thứ tự A/B được xen kẽ hoặc ngẫu nhiên hóa.
- Các lần đo trong cặp diễn ra đủ gần để điều kiện hệ thống tương tự.
- Không để một phiên bản luôn được chạy ở trạng thái cache nóng còn phiên bản kia ở trạng thái lạnh.

### 9.2. Tỷ số trung vị và tỷ số của trung vị

Hai đại lượng sau không nhất thiết bằng nhau:

\[
\operatorname{Median}\left(\frac{a_i}{b_i}\right)
\]

và:

\[
\frac{\operatorname{Median}(a_i)}
{\operatorname{Median}(b_i)}
\]

Nếu đã thiết kế dữ liệu ghép cặp, trung vị của tỷ số từng cặp thường trả lời trực tiếp câu hỏi “B nhanh hơn A bao nhiêu trên một cặp tương ứng?”. Tỷ số của hai trung vị mô tả hai trung tâm riêng, không giữ thông tin ghép cặp.

Báo cáo cần ghi rõ đại lượng được dùng.

### 9.3. Tốc độ tăng phần trăm

Nếu thời gian trung vị của A là 100 ms và B là 80 ms, mức giảm thời gian là:

\[
\frac{100-80}{100}\cdot100\%=20\%
\]

Tỷ lệ speedup A/B là 100/80 = 1,25, tức B có throughput lý thuyết cao hơn 25% nếu công việc và điều kiện tương đương. “Giảm latency 20%” và “speedup 1,25×” là hai cách diễn đạt khác nhau; không nên nhầm phần trăm giảm với phần trăm tăng throughput.

### 9.4. Kết luận phải xét độ bất định

Nếu khoảng tin cậy của mức cải thiện bao gồm giá trị không cải thiện, dữ liệu chưa cung cấp bằng chứng rõ ràng rằng một phiên bản nhanh hơn. Điều này không tự động chứng minh hai phiên bản bằng nhau; có thể cần thêm mẫu hoặc phép kiểm định phù hợp.

Không nên chỉ dựa vào việc hai trung vị khác nhau vài phần trăm để khẳng định cải thiện có ý nghĩa.
## 10. Ví dụ phân tích một tập benchmark

Giả sử chín lần chạy một thuật toán có thời gian:

\[
9,8;\ 10,0;\ 10,1;\ 10,2;\ 10,3;\ 10,4;\ 10,5;\ 10,7;\ 18,0\text{ ms}
\]

Dữ liệu đã được sắp xếp tăng dần.

### 10.1. Trung vị và trung bình

Có n = 9, trung vị là giá trị thứ 5:

\[
Median=10,3\text{ ms}
\]

Tổng các quan sát bằng 100 ms, nên:

\[
\bar x=\frac{100}{9}\approx11,11\text{ ms}
\]

Trung bình cao hơn trung vị do lần chạy 18 ms.

### 10.2. Q1, Q3 và IQR

Trong ví dụ này, dùng quy ước trung vị của nửa dưới và nửa trên, không bao gồm trung vị toàn bộ:
- Nửa dưới: 9,8; 10,0; 10,1; 10,2.
- Nửa trên: 10,4; 10,5; 10,7; 18,0.

Do mỗi nửa có bốn giá trị:

\[
Q_1=\frac{10,0+10,1}{2}=10,05
\]

\[
Q_3=\frac{10,5+10,7}{2}=10,6
\]

\[
IQR=10,6-10,05=0,55\text{ ms}
\]

Đây là một quy ước phân vị cụ thể. Phần mềm dùng phương pháp nội suy khác có thể cho Q1 và Q3 khác một chút.

### 10.3. Gắn cờ theo hàng rào IQR

Hàng rào trên:

\[
U=10,6+1,5\cdot0,55=11,425\text{ ms}
\]

Hàng rào dưới:

\[
L=10,05-1,5\cdot0,55=9,225\text{ ms}
\]

Quan sát 18 ms vượt U nên được gắn cờ. Điều đó chưa chứng minh nó là lỗi đo; cần xem log, GC, tải CPU hoặc I/O tại thời điểm đó.

### 10.4. MAD

Các độ lệch tuyệt đối so với median 10,3 ms là:

\[
0,5;\ 0,3;\ 0,2;\ 0,1;\ 0;\ 0,1;\ 0,2;\ 0,4;\ 7,7
\]

Sắp xếp các độ lệch:

\[
0;\ 0,1;\ 0,1;\ 0,2;\ 0,2;\ 0,3;\ 0,4;\ 0,5;\ 7,7
\]

Trung vị của các độ lệch là:

\[
MAD=0,2\text{ ms}
\]

Modified z-score của quan sát 18 ms:

\[
M=0,6745\frac{18-10,3}{0,2}\approx25,95
\]

Giá trị này vượt xa ngưỡng thăm dò 3,5. Ta có lý do để điều tra lần chạy, nhưng vẫn không nên tự động xóa nó.

### 10.5. P90 với mẫu nhỏ

Theo nearest-rank:

\[
k=\lceil0,9\cdot9\rceil=9
\]

P90 là 18 ms. Vì chỉ có chín quan sát, một lần chạy đã quyết định toàn bộ P90. Đây là minh họa vì sao phân vị đuôi cần cỡ mẫu đủ lớn.

### 10.6. Báo cáo ví dụ

Một báo cáo thận trọng có thể viết:

“Chín lần chạy cho trung vị 10,3 ms, trung bình 11,11 ms, IQR 0,55 ms và MAD 0,2 ms. Một lần chạy 18 ms vượt hàng rào 1,5×IQR và có modified z-score khoảng 25,95. Lần chạy này được giữ trong dữ liệu gốc và gắn cờ để điều tra; P90 theo nearest-rank bằng 18 ms nhưng chưa ổn định do cỡ mẫu nhỏ.”

Cách viết này cho biết cả mức điển hình, độ phân tán, quan sát bất thường và giới hạn của dữ liệu.

## 11. Quy trình thu thập và báo cáo thống kê benchmark

Một quy trình có thể áp dụng:

1. **Chọn đơn vị quan sát:** request, process run, batch hay phiên benchmark.
2. **Định nghĩa workload:** kích thước, phân bố đầu vào và trạng thái hệ thống.
3. **Chọn chế độ đo:** cold start, warm-up, steady state hoặc hỗn hợp.
4. **Thu thập đủ mẫu:** số lần chạy phù hợp với median hoặc phân vị đuôi cần báo cáo.
5. **Ghi metadata:** phiên bản, phần cứng, runtime, tải hệ thống và thời điểm.
6. **Giữ dữ liệu thô:** không chỉ lưu trung bình hoặc trung vị.
7. **Sắp xếp và tính trung tâm:** median, mean nếu hữu ích.
8. **Tính phân vị:** P50, P90, P95 hoặc P99 theo phương pháp được nêu.
9. **Tính độ phân tán:** IQR, MAD, độ lệch chuẩn hoặc CV theo câu hỏi.
10. **Gắn cờ quan sát bất thường:** dùng hàng rào IQR hoặc modified z-score như công cụ điều tra.
11. **Điều tra nguyên nhân:** kiểm tra log, GC, CPU, cache, I/O và dữ liệu đầu vào.
12. **Quyết định xử lý có căn cứ:** giữ, phân nhóm, chạy lại hoặc loại theo quy tắc đã công bố.
13. **Ước lượng độ bất định:** khoảng tin cậy hoặc bootstrap khi phù hợp.
14. **So sánh công bằng:** dùng cặp dữ liệu tương ứng và thứ tự chạy được kiểm soát.
15. **Báo cáo giới hạn:** cỡ mẫu, quy ước phân vị, môi trường và những nguồn nhiễu còn lại.

### 11.1. Mẫu bảng kết quả

| Chỉ số | Phiên bản A | Phiên bản B |
|---|---:|---:|
| Số lần chạy n | ... | ... |
| Trung vị (ms) | ... | ... |
| P90 (ms) | ... | ... |
| P95 (ms) | ... | ... |
| P99 (ms) | ... | ... |
| IQR (ms) | ... | ... |
| MAD (ms) | ... | ... |
| Trung bình (ms) | ... | ... |
| Độ lệch chuẩn (ms) | ... | ... |
| Số lần bị gắn cờ | ... | ... |
| Số lần bị loại và lý do | ... | ... |

Nếu hai phiên bản được đo theo cặp, nên bổ sung phân bố tỷ số a_i/b_i, khoảng tin cậy của mức cải thiện và cách ngẫu nhiên hóa thứ tự chạy.

### 11.2. Những biểu đồ hữu ích

- **Histogram:** cho biết hình dạng phân bố, độ lệch và nhiều cụm.
- **Box plot:** thể hiện median, Q1, Q3, IQR và các điểm vượt hàng rào.
- **Violin plot hoặc density plot:** mô tả hình dạng phân bố nếu có đủ dữ liệu.
- **Empirical CDF:** cho biết tỷ lệ quan sát không vượt một ngưỡng thời gian.
- **Run-order plot:** vẽ thời gian theo thứ tự chạy để phát hiện warm-up, drift hoặc chu kỳ GC.
- **Scatter plot theo kích thước đầu vào:** cho thấy thời gian và biến động thay đổi theo n.

Biểu đồ nên đi kèm số liệu và cỡ mẫu. Box plot không cho thấy toàn bộ phân bố; histogram với bin không phù hợp có thể che giấu cụm hoặc đuôi.

## 12. Những lỗi thường gặp

**Chỉ báo cáo trung bình.** Một số lần chạy chậm có thể kéo trung bình lên; trung bình không cho biết hình dạng phân bố.

**Chỉ báo cáo trung vị.** Median không mô tả độ phân tán hoặc đuôi chậm. Cần bổ sung IQR, MAD hoặc phân vị.

**Gọi P95 là giới hạn tối đa.** P95 cho biết ngưỡng của phần lớn quan sát, vẫn có khoảng 5% vượt ngưỡng theo định nghĩa.

**Báo cáo P99 với quá ít mẫu.** Một hoặc vài điểm có thể quyết định toàn bộ ước lượng đuôi.

**Không nêu phương pháp tính phân vị.** Nearest-rank và nội suy có thể cho kết quả khác nhau trên cùng dữ liệu.

**Xóa mọi ngoại lệ.** Một lần chậm có thể là hành vi hợp lệ mà người dùng thật sẽ gặp. Phải điều tra trước khi loại.

**Chỉ coi giá trị lớn là bất thường.** Một lần nhanh khác thường cũng có thể do benchmark bỏ qua công việc hoặc dùng dữ liệu đã cache.

**Trộn cold run và warm run.** Hai chế độ đo có mục tiêu khác nhau; cần tách hoặc mô tả tỷ lệ của chúng.

**Coi các vòng lặp trong cùng một tiến trình là mẫu độc lập.** Cache, JIT và GC có thể tạo phụ thuộc giữa các quan sát.

**Chạy A trước, B sau trong mọi lần thử.** Drift theo nhiệt độ hoặc tải hệ thống có thể bị nhầm là cải thiện của B.

**So sánh tỷ số của hai median như thể là median tỷ số.** Hai phép tổng hợp không tương đương khi dữ liệu ghép cặp.

**Không lưu dữ liệu thô.** Chỉ giữ một con số tổng hợp khiến việc điều tra ngoại lệ và tính lại phân vị không thể thực hiện.

**Nhầm khoảng tin cậy với khoảng chứa 95% lần chạy.** Khoảng tin cậy của median mô tả độ bất định của ước lượng median, không phải phân bố từng quan sát.

**Bỏ qua tự tương quan.** Bootstrap độc lập trên các mẫu phụ thuộc có thể đánh giá thấp độ bất định.

**Đưa ra kết luận vượt quá dữ liệu.** Benchmark trên một máy và một workload không chứng minh thuật toán nhanh hơn trên mọi hệ thống hoặc mọi đầu vào.

## 13. Bài tập tự kiểm tra

**Bài 1.** Với dãy thời gian 8, 9, 10, 12, 40 ms, hãy tính trung bình và trung vị.

**Bài 2.** Vì sao trung vị thường ít bị một lần chạy cực chậm ảnh hưởng hơn trung bình?

**Bài 3.** Theo nearest-rank, P90 của 20 quan sát nằm ở vị trí thứ mấy sau khi sắp xếp?

**Bài 4.** P99 của 100 quan sát có thể không ổn định vì lý do gì?

**Bài 5.** Định nghĩa IQR và nêu phần dữ liệu mà nó mô tả.

**Bài 6.** Định nghĩa MAD.

**Bài 7.** Viết công thức phương sai mẫu và độ lệch chuẩn mẫu.

**Bài 8.** Quy tắc 1,5×IQR dùng để làm gì? Nó có tự động chứng minh một quan sát là lỗi đo không?

**Bài 9.** Khi MAD = 0, vì sao modified z-score không dùng trực tiếp được?

**Bài 10.** Nêu ba nguyên nhân phần cứng hoặc runtime có thể tạo một lần chạy chậm bất thường.

**Bài 11.** Vì sao cần tách startup latency và steady-state latency?

**Bài 12.** Khi so sánh hai phiên bản trên cùng các đầu vào, tỷ số nào giữ thông tin ghép cặp?

**Bài 13.** Vì sao không nên cộng P95 của hai pha để suy ra P95 end-to-end?

**Bài 14.** Bootstrap median hoạt động theo nguyên tắc nào và giả định độc lập có vai trò gì?

**Bài 15.** Một báo cáo benchmark tối thiểu nên ghi những thống kê và metadata nào?

### Gợi ý đáp án

1. Trung bình (8+9+10+12+40)/5 = 15,8 ms; trung vị là 10 ms.
2. Trung vị phụ thuộc thứ tự và vị trí giữa, nên một giá trị cực lớn không kéo vị trí giữa lên như cách nó kéo trung bình.
3. k = ceil(0,9×20) = 18, vị trí thứ 18.
4. Phần 1% đuôi chỉ có khoảng một quan sát kỳ vọng; thay đổi một điểm có thể làm ước lượng biến động mạnh.
5. IQR = Q3 − Q1, mô tả độ rộng 50% dữ liệu ở giữa.
6. MAD = Median(|x_i − Median(x)|).
7. s² = sum((x_i − x̄)²)/(n−1), s = sqrt(s²).
8. Gắn cờ các quan sát nằm ngoài Q1−1,5IQR và Q3+1,5IQR; nó là heuristic điều tra, không chứng minh lỗi đo.
9. Công thức chia cho MAD nên không xác định khi MAD bằng 0; cần phương pháp khác hoặc xem lại độ phân giải dữ liệu.
10. Context switch, cache/TLB miss, page fault, GC pause, CPU throttling, I/O hoặc mạng chậm.
11. Startup có thể gồm nạp module, JIT và khởi tạo; steady-state đo hoạt động sau warm-up. Hai đại lượng phục vụ mục tiêu khác nhau.
12. r_i = a_i/b_i trên cùng đầu vào hoặc cùng cặp đo.
13. Các pha có thể tương quan và phần đuôi không xảy ra ở cùng quan sát; cần đo trực tiếp end-to-end.
14. Lấy mẫu lại có hoàn lại, tính median mỗi mẫu rồi lấy các phân vị của phân bố median để tạo khoảng tin cậy. Phụ thuộc giữa quan sát cần bootstrap theo block hoặc phiên độc lập.
15. n, median, một số percentile, IQR/MAD, phương pháp tính percentile, dữ liệu đầu vào, phiên bản, phần cứng, runtime, trạng thái warm/cold và quy tắc xử lý ngoại lệ.

## Kết luận

Trung vị mô tả mức điển hình bền vững hơn trung bình khi benchmark có một số lần chạy cực đoan. Phân vị như P90, P95 và P99 cho biết hành vi ở phần đuôi; IQR và MAD mô tả độ phân tán bền vững; độ lệch chuẩn và CV bổ sung góc nhìn quanh trung bình. Mỗi thống kê trả lời một câu hỏi khác nhau và phải đi cùng cỡ mẫu cùng quy ước tính.

Một lần chạy bất thường là tín hiệu cần điều tra, không phải lý do tự động xóa dữ liệu. Hãy phân biệt lỗi đo, nhiễu môi trường và hành vi hiếm nhưng hợp lệ; giữ dữ liệu gốc và công bố mọi quy tắc loại bỏ. Khi so sánh thuật toán, dùng thiết kế ghép cặp, kiểm soát thứ tự chạy, xem xét tự tương quan và báo cáo độ bất định. Kết luận thực nghiệm chỉ có giá trị trong phạm vi workload, thiết bị và giao thức đã đo; kết hợp nó với phân tích lý thuyết để giải thích cả xu hướng lẫn các trường hợp bất thường.
