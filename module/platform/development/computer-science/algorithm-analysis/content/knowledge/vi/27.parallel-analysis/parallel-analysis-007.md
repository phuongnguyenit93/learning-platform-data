# Định luật Amdahl và phần công việc phải chạy tuần tự

Khi một chương trình được chuyển từ một bộ xử lý sang nhiều lõi, thời gian chạy thường giảm, nhưng mức giảm hiếm khi tỷ lệ thuận với số lõi. Một phần công việc có thể được chia cho nhiều lõi, trong khi một phần khác phải hoàn thành theo thứ tự: chuẩn bị dữ liệu, cập nhật trạng thái dùng chung, đồng bộ, hoặc tổng hợp kết quả. Nếu phần tuần tự vẫn chiếm một tỷ lệ đáng kể, việc bổ sung lõi sẽ sớm đem lại lợi ích nhỏ dần.

Định luật Amdahl mô tả giới hạn này. Nó giúp ước lượng mức tăng tốc tối đa của một chương trình khi chỉ một phần công việc được song song hóa, đồng thời chỉ ra vì sao tối ưu phần tuần tự có thể quan trọng hơn việc tiếp tục tăng số bộ xử lý.

## 1. Mô hình thời gian và các đại lượng

Xét một chương trình giải cùng một bài toán với cùng kích thước đầu vào. Gọi:

- \(T_1\): thời gian chạy trên một bộ xử lý trong cấu hình cơ sở.
- \(T(p)\): thời gian chạy khi dùng \(p\) bộ xử lý hoặc lõi.
- \(s\): tỷ lệ thời gian cơ sở dành cho phần bắt buộc tuần tự, với \(0 \le s \le 1\).
- \(f=1-s\): tỷ lệ thời gian cơ sở thuộc phần có thể thực hiện song song.

Trong mô hình lý tưởng, phần tuần tự vẫn cần toàn bộ thời gian của nó. Phần song song được chia đều cho \(p\) bộ xử lý và không phát sinh chi phí bổ sung. Khi đó:

\[
T(p)=T_1\left(s+\frac{f}{p}\right)
=T_1\left(s+\frac{1-s}{p}\right)
\]

Tốc độ tăng tốc, hay speedup, được định nghĩa là thời gian cơ sở chia cho thời gian mới:

\[
S(p)=\frac{T_1}{T(p)}
=\frac{1}{s+\frac{1-s}{p}}
\]

Đây là dạng phổ biến của định luật Amdahl. Có thể viết tương đương bằng tỷ lệ song song \(f\):

\[
S(p)=\frac{1}{(1-f)+\frac{f}{p}}
\]

Hai cách viết chỉ khác cách đặt tên: \(s\) là phần tuần tự, còn \(f\) là phần có thể song song hóa.

### Ví dụ về cấu trúc công việc

Một tác vụ phân tích dữ liệu có thể gồm ba giai đoạn:

1. Đọc cấu hình, kiểm tra đầu vào và cấp phát cấu trúc dữ liệu.
2. Tính toán độc lập trên nhiều phân vùng dữ liệu.
3. Gộp kết quả, kiểm tra điều kiện kết thúc và ghi báo cáo.

Giai đoạn thứ hai có thể chia cho nhiều lõi. Giai đoạn đầu và cuối có thể chứa các phụ thuộc tuần tự. Tuy nhiên, việc phân loại phải dựa trên thời gian đo được trong cấu hình cơ sở, không dựa vào số dòng mã hoặc số bước nhìn thấy trong thuật toán.

~~~mermaid
flowchart LR
    A["Chuẩn bị dữ liệu<br/>tuần tự"] --> B["Chia dữ liệu"]
    B --> C1["Tính toán<br/>lõi 1"]
    B --> C2["Tính toán<br/>lõi 2"]
    B --> C3["Tính toán<br/>lõi p"]
    C1 --> D["Gộp kết quả<br/>tuần tự"]
    C2 --> D
    C3 --> D
~~~

Sơ đồ thể hiện một cấu trúc thường gặp. Trong chương trình thực tế, các giai đoạn có thể xen kẽ nhiều lần; phần đồng bộ và giao tiếp giữa chúng cũng góp vào thời gian chạy.

## 2. Vì sao phần tuần tự giới hạn tốc độ tăng tốc?

Khi \(p\) tăng, thành phần \(f/p\) giảm dần. Thành phần \(s\) không đổi trong mô hình. Vì vậy, khi số bộ xử lý tiến tới vô hạn:

\[
\lim_{p\to\infty}S(p)=\frac{1}{s}
\qquad (s>0)
\]

Giới hạn \(1/s\) được gọi là tốc độ tăng tốc tối đa theo định luật Amdahl. Nếu 10% thời gian cơ sở là tuần tự, không thể đạt tốc độ tăng tốc lớn hơn 10 lần chỉ bằng cách thêm bộ xử lý, ngay cả trong mô hình lý tưởng.

| Phần tuần tự \(s\) | Phần song song \(f\) | Tốc độ tăng tốc tối đa |
|---:|---:|---:|
| 20% | 80% | 5 lần |
| 10% | 90% | 10 lần |
| 5% | 95% | 20 lần |
| 2% | 98% | 50 lần |
| 1% | 99% | 100 lần |
| 0,5% | 99,5% | 200 lần |

Bảng cho thấy một tỷ lệ tuần tự nhỏ vẫn tạo ra giới hạn hữu hạn. Muốn đạt mức tăng tốc hàng chục hoặc hàng trăm lần, phần tuần tự phải rất nhỏ và các giả định lý tưởng phải gần đúng.

Nếu \(s=0\), toàn bộ công việc đều song song hóa hoàn hảo và mô hình cho \(S(p)=p\). Đây là trường hợp đặc biệt. Nếu \(s=1\), không có phần việc nào được tăng tốc bằng cách thêm lõi và \(S(p)=1\).

## 3. Tính tốc độ tăng tốc với số lõi hữu hạn

Giả sử 90% thời gian cơ sở có thể song song hóa, còn 10% phải chạy tuần tự. Khi đó \(f=0,9\), \(s=0,1\):

\[
S(p)=\frac{1}{0,1+\frac{0,9}{p}}
\]

Một số giá trị:

| Số lõi \(p\) | Thời gian tương đối \(T(p)/T_1\) | Speedup \(S(p)\) | Hiệu suất \(E(p)=S(p)/p\) |
|---:|---:|---:|---:|
| 1 | 1,0000 | 1,00 | 100% |
| 2 | 0,5500 | 1,82 | 90,9% |
| 4 | 0,3250 | 3,08 | 76,9% |
| 8 | 0,2125 | 4,71 | 58,8% |
| 16 | 0,1563 | 6,40 | 40,0% |
| 32 | 0,1281 | 7,80 | 24,4% |
| 64 | 0,1141 | 8,77 | 13,7% |
| 128 | 0,1070 | 9,35 | 7,3% |

Số lõi tăng gấp đôi không có nghĩa tốc độ tăng gấp đôi. Từ 8 lên 16 lõi, speedup tăng từ khoảng 4,71 lên 6,40; từ 64 lên 128 lõi, mức tăng chỉ còn khoảng 0,58. Phần song song đã được rút ngắn đáng kể, nên phần tuần tự ngày càng chiếm tỷ trọng lớn trong tổng thời gian.

### Tính số lõi cần thiết cho một mục tiêu

Có thể biến đổi công thức để ước lượng số lõi cần dùng nhằm đạt một speedup mục tiêu \(S_t\):

\[
p \ge \frac{1-s}{\frac{1}{S_t}-s}
\]

Công thức chỉ có ý nghĩa khi \(S_t < 1/s\), tức mục tiêu thấp hơn giới hạn lý tưởng. Nếu \(S_t=1/s\), cần số lõi tiến tới vô hạn trong mô hình; nếu mục tiêu lớn hơn giới hạn, không thể đạt bằng cách chỉ tăng số lõi.

Ví dụ, với \(s=0,1\), muốn đạt speedup ít nhất 5 lần:

\[
p \ge \frac{0,9}{0,2-0,1}=9
\]

Mô hình dự đoán cần ít nhất 9 lõi. Kết quả này là ước lượng lý tưởng; chi phí triển khai song song có thể khiến số lõi thực tế cần nhiều hơn hoặc khiến mục tiêu không đạt được.

## 4. Hiệu suất song song và lợi ích biên

Speedup cho biết chương trình nhanh hơn bao nhiêu lần. Hiệu suất song song cho biết mỗi bộ xử lý được tận dụng tốt đến mức nào:

\[
E(p)=\frac{S(p)}{p}
=\frac{1}{ps+(1-s)}
\]

Trong mô hình lý tưởng, hiệu suất không vượt quá 1. Khi phần tuần tự dương và \(p\) tăng, hiệu suất giảm. Điều này không nhất thiết có nghĩa các lõi bị lỗi hoặc không hoạt động; nó phản ánh việc thời gian của phần tuần tự không được chia cho nhiều lõi.

Cần phân biệt ba câu hỏi:

- **Speedup:** thời gian chạy đã giảm bao nhiêu lần so với cấu hình cơ sở?
- **Efficiency:** mức tăng tốc thu được so với mức tăng số bộ xử lý là bao nhiêu?
- **Throughput:** trong một khoảng thời gian, hệ thống hoàn thành được bao nhiêu tác vụ?

Một hệ thống có thể tăng throughput bằng cách chạy nhiều yêu cầu độc lập đồng thời, dù thời gian hoàn thành một yêu cầu riêng lẻ gần như không giảm. Định luật Amdahl thường được áp dụng cho thời gian giải một bài toán cố định, vì vậy không nên dùng speedup của một yêu cầu để thay thế số đo throughput của cả hệ thống.

Lợi ích biên của việc thêm lõi cũng giảm dần. Với \(s>0\), giới hạn speedup là hữu hạn; khi \(p\) đã lớn, phần \(f/p\) chỉ còn là một phần nhỏ so với \(s\). Khi đó, giảm thời gian tuần tự, giảm đồng bộ hoặc cải thiện cách phân chia dữ liệu thường đem lại lợi ích lớn hơn việc tăng thêm lõi.

## 5. Ví dụ tính toán từng bước

Một chương trình xử lý ảnh mất 100 giây trên một lõi. Đo đạc cho thấy 8 giây dành cho bước đọc cấu hình, tạo bảng tra cứu và ghi kết quả; 92 giây còn lại là tính toán trên các vùng ảnh độc lập. Giả sử phần 92 giây được chia đều và không có chi phí bổ sung.

Ta có:

\[
T_1=100,\quad s=0,08,\quad f=0,92
\]

Với 8 lõi:

\[
T(8)=100\left(0,08+\frac{0,92}{8}\right)
=19,5\text{ giây}
\]

\[
S(8)=\frac{100}{19,5}\approx5,13
\]

Với 32 lõi:

\[
T(32)=100\left(0,08+\frac{0,92}{32}\right)
=10,875\text{ giây}
\]

\[
S(32)=\frac{100}{10,875}\approx9,20
\]

Khi số lõi tăng từ 8 lên 32, số lõi tăng bốn lần nhưng speedup chỉ tăng từ khoảng 5,13 lên 9,20. Giới hạn lý tưởng của chương trình là:

\[
S_{\max}=\frac{1}{0,08}=12,5
\]

Ngay cả khi có vô hạn lõi, thời gian vẫn không thể thấp hơn 8 giây theo mô hình này. Trong hệ thống thật, thời gian tối thiểu còn có thể cao hơn do giao tiếp, truy cập bộ nhớ và các chi phí khác.

### Mã kiểm tra nhanh công thức

~~~python
def amdahl_speedup(serial_fraction, workers):
    if not 0 <= serial_fraction <= 1:
        raise ValueError("serial_fraction must be between 0 and 1")
    if workers < 1:
        raise ValueError("workers must be at least 1")

    parallel_fraction = 1 - serial_fraction
    return 1 / (serial_fraction + parallel_fraction / workers)


serial = 0.08

for workers in (1, 2, 4, 8, 16, 32, 64):
    speedup = amdahl_speedup(serial, workers)
    efficiency = speedup / workers
    print(workers, round(speedup, 3), round(efficiency, 3))
~~~

Hàm nhận tỷ lệ thời gian tuần tự và số bộ xử lý, sau đó tính speedup cùng hiệu suất theo mô hình lý tưởng. Mã này không đo hiệu năng thực tế; nó chỉ giúp kiểm tra phép tính và xem ảnh hưởng của số lõi.

## 6. Phần tuần tự đến từ đâu?

Phần tuần tự không chỉ là một đoạn mã được viết trong một luồng. Nó có thể xuất hiện do phụ thuộc dữ liệu, trạng thái dùng chung, thứ tự đầu ra hoặc giới hạn tài nguyên.

### Phụ thuộc dữ liệu

Nếu bước sau cần kết quả của bước trước, hai bước không thể thực hiện đồng thời theo thứ tự tùy ý. Ví dụ, tính tổng tiền tố:

\[
y_i=\sum_{j=0}^{i}x_j
\]

Kết quả \(y_i\) phụ thuộc vào các phần tử đứng trước. Có thể thiết kế thuật toán song song cho phép tính tổng tiền tố theo cây, nhưng thuật toán đó vẫn cần các pha phối hợp và trao đổi dữ liệu. Việc thay đổi thuật toán có thể làm giảm span, song không tự động xóa mọi chi phí.

### Cập nhật trạng thái dùng chung

Nhiều luồng cùng cập nhật một bộ đếm hoặc một cấu trúc dữ liệu có thể phải dùng khóa, phép nguyên tử hoặc vùng tới hạn. Nếu mọi luồng tranh chấp trên cùng một vị trí, các thao tác cập nhật bị tuần tự hóa. Chia bộ đếm thành bộ đếm cục bộ rồi gộp lại có thể giảm tranh chấp, nhưng bước gộp vẫn có chi phí.

### Đồng bộ và giao tiếp

Barrier buộc các luồng chờ nhau trước khi sang pha tiếp theo. Trong hệ phân tán, gửi thông điệp, truyền dữ liệu và chờ phản hồi có thể làm giảm thời gian hữu ích. Một thuật toán có nhiều pha song song nhỏ thường chịu chi phí đồng bộ lớn hơn thuật toán gom công việc thành các khối đủ lớn.

### Tạo và phân phối công việc

Khởi tạo luồng, đưa tác vụ vào hàng đợi, đánh thức worker và thu kết quả đều tiêu tốn thời gian. Với tác vụ rất nhỏ, chi phí lập lịch có thể lớn hơn phần tính toán. Gom nhiều tác vụ nhỏ thành một lô thường giúp giảm chi phí quản lý.

### Tài nguyên dùng chung

Nhiều lõi có thể cùng truy cập bộ nhớ chính, bộ nhớ đệm, thiết bị lưu trữ hoặc mạng. Khi băng thông của một tài nguyên bão hòa, thêm lõi không làm tăng tốc độ xử lý tương ứng. Trường hợp này không phải phần tuần tự thuần túy theo công thức cơ bản, nhưng tạo ra một giới hạn tương tự trong kết quả đo.

## 7. Mở rộng mô hình để tính chi phí thực tế

Định luật Amdahl cơ bản giả định phần song song được chia đều, không có chi phí điều phối và các bộ xử lý hoạt động độc lập. Chương trình thật thường vi phạm một hoặc nhiều giả định này.

Một mô hình đơn giản có thể cộng chi phí bổ sung vào thời gian lý tưởng:

\[
T_{\text{thực}}(p)
=
T_1\left(s+\frac{1-s}{p}\right)
+T_{\text{overhead}}(p)
\]

Trong đó \(T_{\text{overhead}}(p)\) có thể gồm:

- Chi phí tạo, kết thúc và lập lịch luồng.
- Chi phí khóa, barrier, phép nguyên tử và chờ đợi.
- Chi phí truyền dữ liệu hoặc sao chép dữ liệu.
- Chi phí cache miss, truy cập NUMA và tranh chấp băng thông bộ nhớ.
- Thời gian nhàn rỗi do các phần việc có độ dài khác nhau.

Mô hình này chỉ là cách phân rã để suy nghĩ và đo lường. Không nên coi mọi chi phí đều tăng đơn điệu theo \(p\); một số chi phí có thể giảm khi tăng số lõi, trong khi chi phí khác tăng hoặc xuất hiện ngưỡng bão hòa.

### Mất cân bằng tải

Giả sử phần song song được chia thành \(p\) tác vụ có thời gian \(t_1,t_2,\ldots,t_p\). Nếu mỗi lõi nhận một tác vụ và tất cả phải chờ pha kết thúc, thời gian pha gần với:

\[
T_{\text{pha}}=\max(t_1,t_2,\ldots,t_p)
\]

Thời gian lý tưởng nếu chia đều tổng công việc là:

\[
T_{\text{lý tưởng}}=\frac{\sum_{i=1}^{p}t_i}{p}
\]

Tỷ lệ sử dụng do mất cân bằng có thể ước lượng bằng:

\[
U=\frac{\sum_{i=1}^{p}t_i}
{p\cdot\max(t_1,t_2,\ldots,t_p)}
\]

Giá trị \(U\) nằm trong khoảng \(0<U\le1\). Nếu một tác vụ lâu hơn hẳn các tác vụ khác, các lõi đã hoàn thành phải chờ lõi đó. Bộ lập lịch động, chia nhỏ công việc và work stealing có thể giảm thời gian nhàn rỗi, nhưng chúng cũng có chi phí quản lý.

### Giới hạn do băng thông

Một chương trình có thể có nhiều phép tính độc lập nhưng cần đọc cùng một lượng dữ liệu lớn. Khi số lõi tăng, yêu cầu truy cập bộ nhớ cũng tăng cho đến khi băng thông đạt giới hạn. Từ thời điểm đó, thời gian chạy không giảm theo \(1/p\).

Vì vậy, khi phân tích kết quả, cần tách thời gian tính toán, thời gian chờ bộ nhớ, thời gian giao tiếp và thời gian đồng bộ. Chỉ gán toàn bộ phần không giảm theo số lõi vào một tỷ lệ tuần tự có thể che khuất nguyên nhân thật.

## 8. Liên hệ với work và span

Với một thuật toán song song được biểu diễn bằng đồ thị phụ thuộc, có thể định nghĩa:

- \(W\): tổng khối lượng công việc nếu thực hiện tuần tự.
- \(D\): span, tức độ dài đường phụ thuộc dài nhất; đây là thời gian tối thiểu trong mô hình vô hạn bộ xử lý với các đơn vị công việc có chi phí chuẩn hóa.

Trên \(p\) bộ xử lý, thời gian chạy không thể nhỏ hơn cả giới hạn do tổng công việc và giới hạn do đường phụ thuộc:

\[
T_p\ge \max\left(\frac{W}{p},D\right)
\]

Do đó speedup không thể vượt quá:

\[
S_p\le\min\left(p,\frac{W}{D}\right)
\]

Tỷ lệ \(W/D\) là giới hạn song song của cấu trúc phụ thuộc trong mô hình này. Một thuật toán có tổng công việc lớn nhưng đường phụ thuộc dài vẫn có thể không tận dụng được nhiều lõi.

Amdahl và work/span nhìn cùng vấn đề từ hai góc độ liên quan. Amdahl phân tích tỷ lệ thời gian tuần tự trong một lần chạy cơ sở. Work/span phân tích tổng công việc và chuỗi phụ thuộc của thuật toán. Nếu một phần lớn công việc nằm trên đường phụ thuộc, việc chỉ tăng số bộ xử lý không thể loại bỏ giới hạn đó. Muốn cải thiện cần thay đổi cách tổ chức thuật toán hoặc giảm các phụ thuộc.

## 9. Khi nào định luật Amdahl phù hợp?

Định luật Amdahl phù hợp nhất khi:

- Kích thước bài toán được giữ cố định giữa các lần chạy.
- Có một cấu hình cơ sở đáng tin cậy để đo \(T_1\).
- Có thể ước lượng tỷ lệ thời gian tuần tự và song song.
- Mục tiêu là hiểu strong scaling: thời gian xử lý một bài toán cố định thay đổi thế nào khi tăng số bộ xử lý.

Ví dụ điển hình là xử lý cùng một ảnh, cùng một tập dữ liệu hoặc cùng một mô hình với số lõi khác nhau.

Khi kích thước bài toán tăng theo số bộ xử lý, câu hỏi có thể khác. Một hệ thống nhiều lõi thường được dùng để xử lý tập dữ liệu lớn hơn trong thời gian tương đương. Trong bối cảnh đó, định luật Gustafson thường được dùng để mô tả scaled speedup:

\[
S_G(p)=p-s(p-1)
\]

Ở đây \(s\) là tỷ lệ thời gian tuần tự quan sát trong lần chạy song song được chuẩn hóa. Công thức nhấn mạnh rằng khi phần công việc song song tăng theo quy mô bài toán, tổng speedup có thể tăng gần tuyến tính hơn. Điều này không phủ định định luật Amdahl; hai định luật trả lời hai câu hỏi khác nhau: giữ nguyên bài toán hay tăng quy mô công việc cùng tài nguyên.

Không nên áp dụng trực tiếp công thức Gustafson cho một phép đo strong scaling, hoặc dùng công thức Amdahl để kết luận về throughput của một dịch vụ xử lý nhiều yêu cầu độc lập mà không xác định rõ đơn vị công việc.

## 10. Cách dùng định luật Amdahl khi tối ưu chương trình

Một quy trình thực tế có thể tiến hành như sau:

1. **Chọn bài toán đại diện.** Cố định đầu vào, cấu hình phần cứng, phiên bản chương trình và điều kiện chạy.
2. **Đo cấu hình cơ sở.** Ghi lại thời gian tổng thể và các pha chính khi chạy một lõi hoặc một worker.
3. **Xác định phần tuần tự.** Tìm các pha bắt buộc theo thứ tự, phụ thuộc dữ liệu, vùng tranh chấp và bước tổng hợp kết quả.
4. **Ước lượng giới hạn.** Dùng \(1/s\) để biết mức speedup tối đa lý tưởng nếu chỉ tăng số lõi.
5. **Dự đoán số lõi.** Tính \(S(p)\), \(E(p)\) và so sánh lợi ích dự kiến với chi phí phần cứng.
6. **Triển khai và đo.** Thử một số mức song song; ghi thời gian, speedup, hiệu suất, mức sử dụng CPU, băng thông và thời gian chờ.
7. **Điều tra sai khác.** Nếu kết quả thấp hơn dự đoán, kiểm tra mất cân bằng tải, tranh chấp khóa, giao tiếp, cache miss, cấp phát và giới hạn bộ nhớ.
8. **Ưu tiên điểm nghẽn.** Giảm phần tuần tự hoặc thay đổi cấu trúc phụ thuộc trước khi tiếp tục tăng lõi nếu mô hình cho thấy phần tuần tự đã chi phối.

Nên chạy nhiều lần và báo cáo trung vị hoặc phân bố thời gian, đặc biệt khi hệ thống có nhiễu từ tiến trình khác, tần số CPU thay đổi hoặc cache nóng/lạnh. Tỷ lệ tuần tự được suy ra từ phép đo cũng phụ thuộc vào đầu vào và môi trường; nó không phải hằng số phổ quát của mã nguồn.

### Tối ưu phần tuần tự có thể tạo khác biệt lớn

Giả sử chương trình có \(s=0,1\) và dùng 32 lõi. Speedup lý tưởng là:

\[
S(32)=\frac{1}{0,1+0,9/32}\approx7,80
\]

Nếu tái cấu trúc bước chuẩn bị và tổng hợp để giảm phần tuần tự xuống 5%, trong khi tỷ lệ còn lại có thể song song hóa, ta có:

\[
S(32)=\frac{1}{0,05+0,95/32}\approx12,55
\]

Mức tăng tốc dự kiến thay đổi đáng kể dù số lõi không đổi. Đây là lý do cần xem xét tối ưu thuật toán, giảm thao tác dùng chung, gom pha đồng bộ hoặc thay đổi cấu trúc dữ liệu, thay vì chỉ tăng tài nguyên.

Tuy nhiên, giảm một pha tuần tự có thể làm tăng chi phí ở pha khác. Ví dụ, chuyển sang các bộ đếm cục bộ giúp giảm tranh chấp nhưng cần bước gộp; chia dữ liệu thành nhiều tác vụ nhỏ giúp cân bằng tải nhưng làm tăng chi phí lập lịch. Cần đo toàn bộ chương trình sau mỗi thay đổi.

## 11. Những ngộ nhận thường gặp

**“Có 16 lõi thì chương trình sẽ nhanh hơn 16 lần.”** Chỉ đúng trong mô hình có thể chia đều toàn bộ công việc, không có phần tuần tự và không có chi phí bổ sung. Trong thực tế, các điều kiện này hiếm khi đồng thời thỏa mãn.

**“Chỉ cần đếm dòng mã tuần tự để tìm \(s\).”** Tỷ lệ \(s\) là tỷ lệ thời gian, không phải tỷ lệ dòng mã. Một dòng khởi tạo có thể tốn ít thời gian, trong khi một thao tác khóa ngắn nằm trên đường nóng có thể được thực hiện hàng triệu lần.

**“Phần tuần tự là cố định với mọi đầu vào.”** Một đầu vào khác có thể thay đổi số nhánh, số lần truy cập, kích thước dữ liệu và mức tranh chấp. Cần đo trên nhiều đầu vào đại diện.

**“Speedup thấp chứng minh chương trình có quá nhiều mã tuần tự.”** Speedup thấp cũng có thể do băng thông bộ nhớ, mất cân bằng tải, chi phí giao tiếp, tần số CPU giảm hoặc phép đo không ổn định.

**“Tăng số luồng luôn làm tăng hiệu suất.”** Khi số luồng vượt quá khả năng xử lý hoặc băng thông của máy, chi phí lập lịch và tranh chấp có thể làm thời gian chạy tăng.

**“Giới hạn Amdahl là giới hạn vật lý bất biến của chương trình.”** Giới hạn \(1/s\) phụ thuộc vào cách phân chia công việc và tỷ lệ thời gian cơ sở. Thay đổi thuật toán, cấu trúc dữ liệu hoặc cách tổ chức thực thi có thể làm thay đổi \(s\).

**“Amdahl và Gustafson mâu thuẫn.”** Amdahl giữ kích thước bài toán cố định; Gustafson xem xét tăng quy mô công việc theo tài nguyên. Cần xác định câu hỏi và cách chuẩn hóa trước khi chọn mô hình.

## 12. Bài tập tự kiểm tra

### Bài 1: Tính giới hạn

Một chương trình có 15% thời gian cơ sở phải chạy tuần tự. Hãy tính tốc độ tăng tốc tối đa theo định luật Amdahl.

**Gợi ý:** \(S_{\max}=1/s\).

**Đáp án:** \(1/0,15\approx6,67\) lần. Thêm lõi không thể vượt giới hạn này nếu tỷ lệ tuần tự không thay đổi và chỉ áp dụng mô hình Amdahl.

### Bài 2: So sánh số lõi

Một chương trình có 5% phần tuần tự. Tính speedup lý tưởng khi dùng 4, 8 và 16 lõi.

**Đáp án:**

\[
S(4)=\frac{1}{0,05+0,95/4}\approx3,48
\]

\[
S(8)=\frac{1}{0,05+0,95/8}\approx5,93
\]

\[
S(16)=\frac{1}{0,05+0,95/16}\approx9,14
\]

Số lõi tăng từ 8 lên 16 nhưng speedup không tăng gấp đôi vì phần tuần tự vẫn tồn tại.

### Bài 3: Tìm số lõi tối thiểu

Một hệ thống có \(s=0,2\). Muốn đạt speedup ít nhất 2,5 lần, cần bao nhiêu lõi trong mô hình lý tưởng?

**Đáp án:**

\[
p\ge\frac{0,8}{1/2,5-0,2}
=\frac{0,8}{0,2}=4
\]

Cần ít nhất 4 lõi. Giới hạn tối đa của chương trình là 5 lần.

### Bài 4: Giải thích sai khác giữa dự đoán và đo đạc

Một chương trình có tỷ lệ tuần tự 10% theo phép đo cơ sở. Mô hình dự đoán speedup khoảng 7,8 lần ở 32 lõi, nhưng thực tế chỉ đạt 4 lần. Hãy nêu ít nhất ba nguyên nhân cần điều tra.

**Đáp án gợi ý:** Tranh chấp khóa hoặc vùng tới hạn; mất cân bằng tải; băng thông bộ nhớ bão hòa; chi phí tạo và lập lịch tác vụ; giao tiếp giữa các lõi; cache miss hoặc truy cập NUMA; phép đo bị nhiễu. Cần thu thập số liệu để phân biệt các nguyên nhân.

### Bài 5: Chọn hướng tối ưu

Một chương trình có phần tuần tự 12%, trong đó bước gộp kết quả chiếm phần lớn. Khi tăng số lõi từ 16 lên 32, speedup chỉ cải thiện nhẹ. Nên thử những thay đổi nào trước?

**Đáp án gợi ý:** Kiểm tra xem có thể gộp theo cây, gộp từng phần trong lúc tính toán, dùng cấu trúc dữ liệu cục bộ hoặc giảm lượng dữ liệu cần tổng hợp hay không. Sau thay đổi, đo lại cả thời gian gộp lẫn thời gian toàn chương trình vì cách gộp mới có thể làm tăng giao tiếp hoặc bộ nhớ.

## 13. Kết luận

Định luật Amdahl liên hệ trực tiếp tỷ lệ công việc tuần tự với giới hạn tốc độ tăng tốc của một chương trình có kích thước đầu vào cố định. Công thức \(S(p)=1/(s+(1-s)/p)\) cho thấy phần song song được rút ngắn khi tăng số lõi, còn phần tuần tự tạo ra một ngưỡng không thể vượt qua trong mô hình lý tưởng.

Khi phân tích một hệ thống thực, cần đo tỷ lệ thời gian thay vì đếm mã, đồng thời xem xét đồng bộ, mất cân bằng tải, giao tiếp và giới hạn bộ nhớ. Kết quả phân tích giúp quyết định nên tăng số lõi, giảm phần tuần tự hay thay đổi cấu trúc thuật toán để cải thiện hiệu năng một cách có cơ sở.
