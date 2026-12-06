# Nguyên lý Brent và điều kiện của mô hình lập lịch

Khi một thuật toán được chia thành nhiều tác vụ có thể chạy đồng thời, số bộ xử lý không phải yếu tố duy nhất quyết định thời gian hoàn thành. Các tác vụ có thể độc lập, nhưng cũng có thể phụ thuộc lẫn nhau: một tác vụ chỉ sẵn sàng sau khi các tác vụ tiền nhiệm kết thúc. Vì vậy, dù có rất nhiều bộ xử lý, một chuỗi phụ thuộc dài vẫn buộc một phần công việc phải thực hiện tuần tự.

Nguyên lý Brent mô tả mối quan hệ giữa ba đại lượng: tổng công việc \(W\), độ dài đường găng \(S\) và số bộ xử lý \(P\). Với một đồ thị phụ thuộc gồm các thao tác đơn vị và một bộ lập lịch tham lam (greedy), thời gian thực hiện \(T_P\) được chặn bởi:

\[
\boxed{
\max\left(\frac{W}{P},S\right)
\le T_P
\le \frac{W}{P}+S
}
\]

Cận dưới cho biết giới hạn do tổng lượng công việc và chuỗi phụ thuộc. Cận trên cho biết một lịch tham lam có thể hoàn thành trong khoảng thời gian gần tổng công việc chia cho số bộ xử lý, cộng thêm độ dài đường găng. Kết quả này chỉ đúng trong mô hình lập lịch đã nêu. Chi phí truyền dữ liệu, đồng bộ, tạo tác vụ, tranh chấp bộ nhớ hoặc tác vụ không thể chia nhỏ có thể làm thời gian thực tế khác đi.

Bài học này định nghĩa work và span, chứng minh cận Brent bằng cách phân loại các bước lập lịch, giải thích mức song song trung bình \(W/S\), rồi phân tích điều kiện để dùng kết quả trong thuật toán và hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô hình hóa một phép tính song song bằng đồ thị có hướng không chu trình (DAG).
- Định nghĩa tổng công việc \(W\) và độ dài đường găng \(S\).
- Giải thích hai cận dưới \(W/P\) và \(S\).
- Phát biểu nguyên lý Brent cho bộ lập lịch tham lam với các thao tác đơn vị.
- Chứng minh cận trên \(T_P\le W/P+S\).
- Phân biệt bộ lập lịch greedy với một lịch bất kỳ.
- Tính mức song song trung bình \(W/S\), speedup và efficiency.
- Ước lượng thời gian thực hiện khi số bộ xử lý P thay đổi.
- Nhận biết ảnh hưởng của granularity, đồng bộ và chi phí truyền dữ liệu.
- Nêu các trường hợp cần mở rộng mô hình trước khi áp dụng cận Brent.

## 2. Biểu diễn phép tính bằng DAG

### 2.1. Nút và cạnh phụ thuộc

Một phép tính song song có thể được mô hình hóa bằng đồ thị có hướng không chu trình:

\[
G=(V,E).
\]

Trong đó:

- Mỗi nút \(v\in V\) là một thao tác hoặc tác vụ.
- Một cạnh có hướng \((u,v)\in E\) biểu thị \(v\) chỉ được bắt đầu sau khi \(u\) hoàn thành.
- DAG không có chu trình, nên không tồn tại chuỗi phụ thuộc quay trở lại chính nó.

Ví dụ, phép tính:

\[
z=(a+b)\cdot(c+d)
\]

có hai phép cộng độc lập. Phép nhân chỉ được thực hiện sau khi cả hai phép cộng hoàn thành.

Có thể biểu diễn như sau:

~~~mermaid
flowchart TD
    A["Cộng a + b"] --> C["Nhân hai kết quả"]
    B["Cộng c + d"] --> C
    C --> D["Kết quả z"]
~~~

Hai nút cộng không phụ thuộc nhau và có thể chạy đồng thời. Nút nhân phụ thuộc vào cả hai kết quả.

### 2.2. Tác vụ sẵn sàng

Một nút được gọi là *ready* (sẵn sàng) nếu tất cả nút tiền nhiệm của nó đã hoàn thành.

Tại một thời điểm:

- Nút đã hoàn thành không cần được lập lịch lại.
- Nút có ít nhất một tiền nhiệm chưa hoàn thành chưa sẵn sàng.
- Nút sẵn sàng có thể được giao cho một bộ xử lý còn rảnh.

Tập nút sẵn sàng thay đổi theo tiến trình thực thi. Khi một nút kết thúc, các nút con có thể trở thành sẵn sàng.

### 2.3. Một lịch thực thi

Lịch (schedule) gán mỗi thao tác vào một khoảng thời gian và một bộ xử lý sao cho:

- Mỗi thao tác được thực hiện đúng một lần.
- Không có bộ xử lý nào thực hiện hai thao tác đồng thời.
- Mọi ràng buộc phụ thuộc được tôn trọng.
- Không thao tác nào bắt đầu trước khi các tiền nhiệm cần thiết kết thúc.

Một lịch hợp lệ có thể để bộ xử lý rảnh dù còn tác vụ sẵn sàng. Bộ lập lịch tốt cần tránh sự lãng phí đó.

## 3. Tổng công việc W

### 3.1. Định nghĩa

Trong mô hình mỗi nút là một thao tác có thời lượng đơn vị, tổng công việc là số nút của DAG:

\[
\boxed{W=|V|.}
\]

Nếu một phép tính có 1.000 thao tác đơn vị, thì \(W=1.000\), bất kể chúng chạy tuần tự hay song song.

W đo tổng lượng tính toán mà toàn bộ hệ thống phải thực hiện. Tăng số bộ xử lý không làm giảm W nếu thuật toán và DAG không thay đổi.

### 3.2. Công việc của một lịch

Nếu một lịch sử dụng P bộ xử lý và hoàn thành trong \(T_P\) bước thời gian, tổng số khe xử lý được cung cấp là \(P T_P\). Tuy nhiên, không phải mọi khe đều nhất thiết được sử dụng.

Tổng số khe xử lý thực sự bận bằng W trong mô hình thao tác đơn vị:

\[
\text{Số khe bận}=W.
\]

Phần còn lại là thời gian bộ xử lý rảnh do thiếu tác vụ sẵn sàng hoặc do lịch không tận dụng được tài nguyên.

### 3.3. Work không đồng nghĩa với thời gian tuần tự tối ưu

W là số thao tác trong thuật toán song song đang xét. Nó không nhất thiết bằng thời gian của thuật toán tuần tự tốt nhất cho cùng bài toán.

Một thuật toán song song có thể tạo thêm công việc để khai thác đồng thời, chẳng hạn sao chép dữ liệu, chia miền, tạo tác vụ hoặc thực hiện phép tính dư thừa.

Nếu \(T_1\) là thời gian của một triển khai tuần tự tham chiếu, ta chỉ có thể xem \(W\) là chi phí tuần tự của DAG khi mỗi thao tác có cùng chi phí và DAG đó được thực thi tuần tự không tạo overhead. Để thuật toán song song có hiệu quả, thường mong muốn W không lớn hơn quá nhiều so với chi phí tuần tự tốt nhất.

## 4. Độ dài đường găng S

### 4.1. Định nghĩa

Một đường đi trong DAG là chuỗi nút mà mỗi nút, ngoại trừ nút cuối, có cạnh đến nút tiếp theo.

Độ dài đường đi là số nút trên đường đó trong mô hình thao tác đơn vị. Đường găng (critical path) là đường đi dài nhất.

Đặt:

\[
\boxed{S=\text{độ dài đường đi dài nhất trong DAG}.}
\]

S còn được gọi là *span* hoặc *depth* của phép tính.

S đo phần công việc không thể thực hiện đồng thời vì các phụ thuộc nối tiếp.

### 4.2. Ví dụ hai nhánh

Xét phép tính:

\[
z=(a+b)\cdot(c+d).
\]

DAG có ba thao tác chính:

1. Tính \(a+b\).
2. Tính \(c+d\).
3. Nhân hai kết quả.

Hai phép cộng chạy đồng thời, nhưng phép nhân phải đợi cả hai. Tổng công việc:

\[
W=3.
\]

Đường dài nhất đi qua một phép cộng rồi đến phép nhân, nên:

\[
S=2.
\]

Với hai bộ xử lý, hai phép cộng chạy trong bước đầu và phép nhân chạy ở bước tiếp theo. Thời gian là 2 bước.

### 4.3. Đường găng giới hạn tốc độ

Dù có vô hạn bộ xử lý, các nút trên đường găng vẫn phải tuân theo thứ tự phụ thuộc. Vì vậy:

\[
T_P\ge S.
\]

Đây là cận dưới độc lập với số bộ xử lý.

Nếu S lớn, tăng P có thể không giúp nhiều vì phần công việc nối tiếp vẫn chi phối thời gian.

## 5. Hai cận dưới cơ bản

Mọi lịch hợp lệ trên P bộ xử lý đều phải tôn trọng hai giới hạn.

### 5.1. Cận do tổng công việc

Có P bộ xử lý, mỗi bộ xử lý thực hiện tối đa một thao tác đơn vị trong một bước. Trong \(T_P\) bước, tổng năng lực xử lý không vượt quá \(P T_P\).

Để hoàn thành W thao tác:

\[
W\le P T_P.
\]

Suy ra:

\[
\boxed{T_P\ge\frac{W}{P}.}
\]

Cận này được gọi là *work law*. Nó nói rằng không thể hoàn thành nhanh hơn tốc độ tổng công việc chia cho năng lực xử lý.

### 5.2. Cận do đường găng

Mọi thao tác trên đường găng phải chạy theo thứ tự. Do đó:

\[
\boxed{T_P\ge S.}
\]

Đây là *span law* hoặc *critical-path lower bound*.

### 5.3. Kết hợp hai cận

Thời gian phải thỏa đồng thời hai bất đẳng thức:

\[
\boxed{
T_P\ge\max\left(\frac{W}{P},S\right).
}
\]

Đây là cận dưới quan trọng để đánh giá một lịch song song. Nếu thời gian thực tế gần cận dưới, lịch đã khai thác tốt phần song song sẵn có trong DAG.

## 6. Nguyên lý Brent

### 6.1. Phát biểu trong mô hình thao tác đơn vị

Xét một DAG gồm W thao tác đơn vị, có span S. Có P bộ xử lý giống nhau.

Một bộ lập lịch *greedy* ở mỗi bước thực hiện càng nhiều thao tác sẵn sàng càng tốt, tối đa P thao tác:

- Nếu có ít nhất P thao tác sẵn sàng, nó chọn P thao tác.
- Nếu có ít hơn P thao tác sẵn sàng, nó thực hiện tất cả thao tác đó.
- Nó không để bộ xử lý rảnh khi vẫn còn thao tác sẵn sàng chưa được giao.

Với một lịch greedy, thời gian hoàn thành thỏa:

\[
\boxed{T_P\le\frac{W}{P}+S.}
\]

Kết hợp với hai cận dưới:

\[
\boxed{
\max\left(\frac{W}{P},S\right)
\le T_P
\le\frac{W}{P}+S.
}
\]

Đây là dạng thường dùng của nguyên lý Brent. Một số cách phát biểu có hằng số hoặc cách định nghĩa thời gian bước hơi khác; cần giữ nhất quán mô hình thao tác và lịch.

### 6.2. Ý nghĩa

Cận trên có hai thành phần:

- \(W/P\): thời gian cần thiết nếu chia đều tổng công việc cho P bộ xử lý.
- \(S\): phần thời gian bổ sung để xử lý các phụ thuộc nối tiếp.

Nếu DAG có rất nhiều công việc độc lập so với span, phần \(W/P\) chi phối. Nếu span lớn, phần nối tiếp trở thành nút thắt.

Cận này không nói mọi lịch bất kỳ đều đạt được kết quả đó. Một bộ lập lịch cố ý để bộ xử lý rảnh trong khi tác vụ đã sẵn sàng có thể chậm tùy ý.

## 7. Chứng minh cận trên Brent

Ta chia các bước của một lịch greedy thành hai loại.

### 7.1. Bước đầy đủ

Một bước là *đầy đủ* nếu có ít nhất P thao tác sẵn sàng và bộ lập lịch thực hiện P thao tác.

Mỗi bước đầy đủ hoàn thành P đơn vị công việc.

Gọi F là số bước đầy đủ. Vì tổng công việc là W:

\[
FP\le W.
\]

Do đó:

\[
\boxed{F\le\frac{W}{P}.}
\]

### 7.2. Bước không đầy đủ

Một bước là *không đầy đủ* nếu có ít hơn P thao tác sẵn sàng. Vì lịch greedy thực hiện tất cả thao tác sẵn sàng, có ít nhất một thao tác được thực hiện trong bước đó.

Xét DAG còn lại tại đầu bước. Mọi đường găng của phần công việc còn lại đều bắt đầu bằng một nút sẵn sàng, vì nút đầu tiên trên đường không còn tiền nhiệm chưa hoàn thành trong phần DAG đó.

Vì bước không đầy đủ có ít hơn P nút sẵn sàng và bộ lập lịch greedy thực hiện tất cả các nút sẵn sàng, nút đầu của **mọi** đường găng hiện tại đều được thực hiện trong bước đó.

Sau bước này, không đường đi nào còn lại giữ nguyên độ dài S: mỗi đường găng cũ đã mất ít nhất nút đầu tiên. Mọi đường đi còn lại vì thế có độ dài không quá S−1, nên span của phần DAG còn lại giảm ít nhất một đơn vị.

Ban đầu span là S và không thể giảm dưới 0. Vì vậy, số bước không đầy đủ U bị chặn:

\[
\boxed{U\le S.}
\]

### 7.3. Cộng hai loại bước

Tổng thời gian là:

\[
T_P=F+U.
\]

Dùng hai bất đẳng thức vừa chứng minh:

\[
T_P
\le\frac{W}{P}+S.
\]

Suy ra:

\[
\boxed{T_P\le\frac{W}{P}+S.}
\]

Chứng minh cho thấy cận trên đến từ tính chất greedy. Mỗi bước đầy đủ tiêu thụ nhiều công việc; mỗi bước không đầy đủ làm ngắn đường găng còn lại.

## 8. Bộ lập lịch greedy và điều kiện cần

### 8.1. Work-conserving

Một bộ lập lịch *work-conserving* không để bộ xử lý rảnh nếu có tác vụ sẵn sàng mà bộ xử lý đó có thể thực hiện.

Trong mô hình thao tác đơn vị và P bộ xử lý giống nhau, lịch greedy thực hiện tối đa P tác vụ sẵn sàng ở mỗi bước, nên có tính chất work-conserving.

### 8.2. Vì sao lịch bất kỳ không được bảo đảm?

Giả sử có 100 tác vụ độc lập, mỗi tác vụ tốn một bước và có 10 bộ xử lý.

Một lịch greedy hoàn thành trong:

\[
T_{10}=10.
\]

Một lịch kém có thể chỉ giao một tác vụ ở mỗi bước, để 9 bộ xử lý còn lại rảnh. Nó cần 100 bước.

DAG không thay đổi; sự khác biệt đến từ chính sách lập lịch. Vì vậy, không thể áp dụng cận trên Brent cho một lịch tùy ý không có tính chất greedy.

### 8.3. Chọn tác vụ nào khi có nhiều tác vụ sẵn sàng?

Trong mô hình thao tác đơn vị, cận Brent nêu trên không yêu cầu một thứ tự ưu tiên đặc biệt giữa các tác vụ sẵn sàng: lịch chỉ cần thực hiện tối đa số tác vụ có thể ở mỗi bước.

Trong hệ thống thực tế, lựa chọn tác vụ có thể ảnh hưởng:

- Tính cục bộ cache.
- Cân bằng tải giữa các bộ xử lý.
- Chi phí truyền dữ liệu.
- Số lần đồng bộ.
- Khả năng tạo thêm tác vụ.

Khi các yếu tố này có chi phí, mô hình đơn vị cơ bản chưa đủ để dự đoán thời gian thực.

## 9. Mức song song trung bình W/S

### 9.1. Định nghĩa

Tỷ số:

\[
\boxed{\Pi=\frac{W}{S}}
\]

được gọi là mức song song trung bình (average parallelism) của DAG.

Nó biểu diễn lượng công việc trung bình có thể được khai thác trên mỗi đơn vị thời gian của đường găng, hay tổng công việc so với phần nối tiếp dài nhất.

\(\Pi\) không nhất thiết là số tác vụ sẵn sàng lớn nhất tại một thời điểm. Một DAG có thể có nhiều nút độc lập ở một số giai đoạn nhưng ít nút sẵn sàng ở giai đoạn khác.

### 9.2. Liên hệ với speedup tối đa

Trong mô hình lý tưởng, với một bộ xử lý và không có overhead, thời gian tuần tự của DAG là W.

Speedup trên P bộ xử lý:

\[
\operatorname{Speedup}(P)=\frac{W}{T_P}.
\]

Vì \(T_P\ge S\), ta có:

\[
\operatorname{Speedup}(P)\le\frac{W}{S}=\Pi.
\]

Vì \(T_P\ge W/P\), ta cũng có:

\[
\operatorname{Speedup}(P)\le P.
\]

Kết hợp:

\[
\boxed{\operatorname{Speedup}(P)\le\min(P,\Pi).}
\]

Đây là giới hạn speedup do số bộ xử lý và phụ thuộc trong DAG.

### 9.3. Khi P lớn hơn mức song song

Nếu:

\[
P\gg\Pi=\frac{W}{S},
\]

thì:

\[
\frac{W}{P}\ll S.
\]

Cận dưới bị chi phối bởi span. Thêm bộ xử lý không thể rút ngắn đường găng.

Theo cận Brent:

\[
T_P\le\frac{W}{P}+S\approx S.
\]

Khi P đủ lớn, thời gian tiến gần giới hạn span; phần cứng bổ sung không tạo ra lợi ích tương xứng.

### 9.4. Mức song song và slackness

Tỷ số:

\[
\sigma=\frac{W}{PS}
=\frac{\Pi}{P}
\]

có thể dùng để mô tả mức công việc song song so với số bộ xử lý.

- Nếu \(\sigma\) lớn hơn 1 đáng kể, DAG có nhiều công việc so với P và có khả năng giữ các bộ xử lý bận.
- Nếu \(\sigma\) gần 1, mức song song trung bình xấp xỉ số bộ xử lý.
- Nếu \(\sigma\ll1\), số bộ xử lý vượt mức song song trung bình; nhiều bộ xử lý có thể không có việc trong một phần lịch.

Đây là chỉ số tổng hợp; nó không thay thế việc quan sát độ rộng DAG ở từng thời điểm.

## 10. Speedup và hiệu suất song song

### 10.1. Speedup

Nếu thời gian tuần tự tham chiếu là \(T_1\) và thời gian trên P bộ xử lý là \(T_P\), speedup được định nghĩa:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}.
\]

Trong mô hình DAG lý tưởng với \(T_1=W\):

\[
\operatorname{Speedup}(P)=\frac{W}{T_P}.
\]

Speedup lý tưởng tuyến tính là P, tức thời gian giảm P lần. Phụ thuộc DAG có thể giới hạn speedup ở \(\Pi=W/S\).

### 10.2. Hiệu suất

Hiệu suất song song:

\[
\operatorname{Efficiency}(P)
=
\frac{\operatorname{Speedup}(P)}{P}.
\]

Trong mô hình lý tưởng:

\[
E(P)=\frac{W}{P T_P}.
\]

- \(E(P)=1\): mọi bộ xử lý đều bận trong toàn bộ thời gian.
- \(E(P)<1\): có thời gian rảnh hoặc công việc bị phân phối chưa đều.
- Hiệu suất giảm khi P vượt mức song song có sẵn hoặc overhead tăng.

### 10.3. Cận hiệu suất từ span

Vì \(T_P\ge S\):

\[
E(P)
=
\frac{W}{P T_P}
\le
\frac{W}{PS}
=
\frac{\Pi}{P}.
\]

Do đó, nếu P lớn hơn nhiều so với \(\Pi\), hiệu suất không thể cao dù bộ lập lịch hoàn hảo.

## 11. Ví dụ: tổng song song bằng cây giảm

Giả sử cần tính tổng 1.024 giá trị bằng một cây cộng nhị phân cân bằng.

Mỗi phép cộng là một thao tác đơn vị.

### 11.1. Work

Để cộng n giá trị thành một tổng cần n−1 phép cộng:

\[
W=1024-1=1023.
\]

### 11.2. Span

Cây giảm có 10 mức vì:

\[
2^{10}=1024.
\]

Một đường từ lá đến gốc đi qua 10 phép cộng:

\[
S=10.
\]

### 11.3. Với 8 bộ xử lý

Cận dưới do công việc:

\[
\frac{W}{P}
=
\frac{1023}{8}
\approx127.875.
\]

Cận dưới do span:

\[
S=10.
\]

Vì vậy:

\[
T_8\ge\max(127.875,10)=127.875.
\]

Cận Brent cho lịch greedy:

\[
T_8\le127.875+10=137.875.
\]

Thời gian là số bước nguyên, nên một cận làm tròn an toàn là không quá 138 bước trong mô hình này.

Mức song song trung bình:

\[
\Pi=\frac{1023}{10}=102.3.
\]

Tám bộ xử lý thấp hơn nhiều so với mức song song trung bình, nên DAG có đủ lượng công việc để giữ các bộ xử lý hoạt động trong phần lớn lịch.

### 11.4. Nếu tăng lên 256 bộ xử lý

Khi \(P=256\):

\[
\frac{W}{P}\approx3.996.
\]

Nhưng span vẫn bằng 10, nên:

\[
T_{256}\ge10.
\]

Cận trên Brent:

\[
T_{256}\le3.996+10\approx13.996.
\]

Dù có thêm nhiều bộ xử lý, không thể hoàn thành trong ít hơn 10 bước vì chuỗi phụ thuộc của cây cộng vẫn dài 10.

Ví dụ cho thấy tăng P chỉ hữu ích đến khi span và độ rộng của DAG trở thành giới hạn chính.

## 12. Tách thuật toán khỏi bộ lập lịch

Một phân tích song song cần phân biệt hai lớp:

**Thuật toán** xác định DAG: có bao nhiêu thao tác, phụ thuộc nào tồn tại, có bao nhiêu nhánh độc lập và đường găng dài bao nhiêu.

**Bộ lập lịch** quyết định thao tác sẵn sàng được giao cho bộ xử lý nào và vào thời điểm nào.

Hai thuật toán giải cùng bài toán có thể có work và span khác nhau. Cùng một DAG cũng có thể có thời gian khác nhau dưới các bộ lập lịch khác nhau.

Ví dụ, một thuật toán có ít work nhưng span dài có thể kém hiệu quả trên nhiều bộ xử lý. Một thuật toán làm thêm công việc để tạo nhiều nhánh độc lập có thể có span ngắn hơn và chạy nhanh hơn khi có đủ tài nguyên.

Vì vậy, không nên chỉ báo cáo số bộ xử lý. Cần báo cáo W, S, mô hình scheduler và overhead.

## 13. Tác vụ có thời lượng khác nhau

### 13.1. Mô hình thao tác đơn vị

Dạng Brent cơ bản giả định mỗi nút có thời lượng một bước. Điều này giúp đếm W bằng số nút và S bằng số nút trên đường găng.

Nếu một nút có thời lượng khác nhau, có thể mô hình hóa thời lượng bằng trọng số trên nút:

\[
w(v)>0.
\]

Khi đó:

\[
W=\sum_{v\in V}w(v),
\]

và span là tổng trọng số trên đường đi dài nhất:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Các cận dưới \(T_P\ge W/P\) và \(T_P\ge S\) vẫn có ý nghĩa trong mô hình xử lý liên tục lý tưởng.

### 13.2. Tác vụ không thể chia nhỏ

Nếu một tác vụ dài không thể ngắt hoặc chia thành các phần nhỏ hơn, bộ lập lịch có thể không tận dụng được tất cả bộ xử lý trong khoảng thời gian tác vụ đó đang chạy.

Khi đó, không được tự động áp dụng chứng minh theo từng bước đơn vị mà không điều chỉnh mô hình. Cần dùng kết quả lập lịch cho tác vụ có trọng số, nêu rõ tác vụ có được ngắt hay không và cách bộ lập lịch xử lý chúng.

Một lựa chọn trong thiết kế thuật toán là chia tác vụ lớn thành các đơn vị nhỏ hơn nếu có thể. Việc chia nhỏ có thể tăng overhead và thêm cạnh phụ thuộc, nên cần tính lại W và S.

## 14. Chi phí lập lịch, đồng bộ và truyền dữ liệu

Cận Brent cơ bản giả định:

- Giao một thao tác cho bộ xử lý không tốn thời gian.
- Các thao tác có chi phí đồng nhất.
- Không có tranh chấp tài nguyên ngoài số bộ xử lý.
- Truyền dữ liệu giữa các tác vụ không có chi phí riêng.
- Đồng bộ và chờ phụ thuộc được mô hình hóa hoàn toàn bằng cạnh DAG.
- Không có thời gian khởi động hoặc kết thúc riêng.

Trong chương trình thật, các giả định này thường không hoàn toàn đúng.

### 14.1. Chi phí tạo và lập lịch tác vụ

Nếu một tác vụ rất nhỏ, thời gian tạo, đưa vào hàng đợi và phân phối nó có thể lớn hơn thời gian tính toán.

Gọi \(H_s\) là tổng chi phí scheduling. Khi đó, một mô hình thực tế hơn có thể là:

\[
T_P^{\mathrm{real}}
\approx
T_P^{\mathrm{ideal}}+H_s
\]

như một ước lượng sơ bộ. Trong thực tế, overhead có thể chồng lấp với tính toán hoặc làm thay đổi lịch, nên không phải lúc nào cũng cộng đơn giản được.

### 14.2. Đồng bộ

Barrier, lock, atomic operation và chờ kết quả có thể làm các bộ xử lý dừng dù có thao tác khác về mặt logic.

Nếu đồng bộ được biểu diễn bằng cạnh phụ thuộc, phần chờ đó có thể làm tăng span. Nhưng chi phí thực thi của primitive đồng bộ vẫn cần mô hình riêng nếu không phải thao tác đơn vị.

### 14.3. Truyền dữ liệu

Trong hệ đa lõi, tác vụ có thể cần đọc dữ liệu từ cache của lõi khác hoặc từ RAM. Trong hệ phân tán, dữ liệu phải đi qua mạng.

Một DAG chỉ có cạnh phụ thuộc không tự động tính số byte truyền hoặc độ trễ mạng. Có thể mở rộng mô hình bằng trọng số cho cạnh, chi phí giao tiếp hoặc mô hình BSP/LogP phù hợp.

### 14.4. Tranh chấp bộ nhớ

Nhiều bộ xử lý có thể cùng truy cập RAM hoặc cache line. Băng thông bộ nhớ có giới hạn; false sharing và cache coherence có thể làm thời gian tăng dù DAG có nhiều công việc độc lập.

Khi đó, số bộ xử lý P không đồng nghĩa với năng lực tính toán tăng tuyến tính P lần.

## 15. Độ hạt tác vụ (granularity)

Độ hạt mô tả kích thước công việc của mỗi tác vụ.

- Tác vụ quá nhỏ: overhead tạo và lập lịch chiếm tỷ lệ lớn.
- Tác vụ quá lớn: ít tác vụ sẵn sàng, tải có thể mất cân bằng.
- Tác vụ vừa phải: đủ nhiều đơn vị để phân phối nhưng chi phí điều phối được khấu hao trên nhiều phép tính.

### 15.1. Ví dụ chia vòng lặp

Giả sử vòng lặp có n phần tử độc lập. Có thể tạo n tác vụ, mỗi tác vụ xử lý một phần tử. Nhưng nếu mỗi phần tử chỉ cần vài phép toán, chi phí tạo n tác vụ có thể rất lớn.

Thay vào đó, chia thành các chunk có kích thước g:

\[
q=\left\lceil\frac{n}{g}\right\rceil
\]

tác vụ, mỗi tác vụ xử lý khoảng g phần tử.

Khi g tăng:

- Số tác vụ q giảm.
- Chi phí scheduling có thể giảm.
- Khả năng cân bằng tải có thể kém hơn nếu thời gian mỗi phần tử không đồng đều.

Khi g giảm, có nhiều tác vụ hơn để bộ lập lịch cân bằng tải nhưng overhead tăng.

### 15.2. Work và span thay đổi khi đổi độ hạt

Nếu mỗi phần tử có chi phí cố định và chunk chỉ gom các phần tử, tổng work tính toán gần như không đổi. Tuy nhiên, số thao tác điều phối tăng hoặc giảm.

Span có thể thay đổi do chunk tạo thành một đơn vị không thể chia nhỏ. Nếu một chunk xử lý tuần tự g phần tử, độ dài của chunk có thể tăng theo g.

Do đó, chọn độ hạt là quyết định ảnh hưởng cả khả năng lập lịch lẫn overhead.

## 16. Quan hệ với work stealing

Work stealing là một chiến lược lập lịch động: mỗi bộ xử lý thường lấy việc từ hàng đợi riêng; khi hết việc, nó có thể lấy (steal) tác vụ từ bộ xử lý khác.

Đối với một số lớp phép tính có cấu trúc, đặc biệt là computation fully strict, các kết quả work-stealing cho biết thời gian kỳ vọng có dạng:

\[
\mathbb{E}[T_P]
=
O\left(\frac{W}{P}+S\right)
\]

với các giả định của mô hình và thuật toán work-stealing cụ thể.

Không nên suy rộng kết quả này cho mọi DAG, mọi scheduler hoặc mọi hệ thống. Cần nêu lớp phép tính, cách tạo tác vụ, chi phí steal và giả định xác suất.

Nguyên lý Brent cung cấp cận cho lịch greedy trong mô hình trừu tượng. Work stealing là một cơ chế cụ thể nhằm tạo lịch gần với giới hạn đó trong những điều kiện nhất định.

## 17. Khi nào cận Brent hữu ích?

Cận Brent hữu ích khi:

- Muốn ước lượng thời gian song song từ W và S mà chưa mô phỏng scheduler chi tiết.
- So sánh hai DAG có tổng work và span khác nhau.
- Xác định số bộ xử lý có ích trước khi span trở thành giới hạn.
- Đánh giá liệu thuật toán có đủ mức song song cho một máy nhiều lõi.
- Thiết kế phép giảm cây, chia để trị hoặc vòng lặp song song.
- Tách giới hạn thuật toán khỏi chất lượng của bộ lập lịch.

Cận đặc biệt hữu ích ở giai đoạn thiết kế. Nó cho biết giới hạn lý tưởng trước khi thêm chi phí phần cứng và triển khai.

## 18. Khi nào cần mô hình phong phú hơn?

Không nên dùng trực tiếp \(W/P+S\) làm dự đoán thời gian thực nếu:

- Tác vụ có thời lượng rất khác nhau và không thể chia nhỏ.
- Chi phí giao tiếp giữa bộ xử lý lớn.
- Thuật toán bị giới hạn băng thông bộ nhớ.
- Có nhiều barrier hoặc lock có chi phí đáng kể.
- Bộ lập lịch có thể để bộ xử lý rảnh khi còn việc.
- Tác vụ được sinh động và chi phí tạo tác vụ lớn.
- Dữ liệu đầu vào phải đọc từ thiết bị lưu trữ.
- Có giới hạn bộ nhớ hoặc tranh chấp cache.
- Một số tài nguyên chỉ cho phép một tác vụ chạy tại một thời điểm.

Trong các trường hợp này, cần mở rộng DAG bằng các nút hoặc trọng số chi phí, hoặc dùng mô hình tài nguyên phù hợp. Cận Brent vẫn là tham chiếu lý tưởng cho phần công việc và phụ thuộc đã mô hình hóa, nhưng không tự bao gồm mọi chi phí.

## 19. Quy trình áp dụng nguyên lý Brent

Có thể phân tích một thuật toán song song theo các bước:

**Bước 1: Xác định các thao tác.**

Chọn đơn vị công việc rõ ràng, chẳng hạn một phép cộng, một lần xử lý phần tử hoặc một chunk.

**Bước 2: Xây DAG phụ thuộc.**

Tạo nút cho mỗi thao tác và cạnh cho mọi quan hệ bắt buộc về thứ tự.

**Bước 3: Tính work W.**

Cộng chi phí của tất cả thao tác. Với thao tác đơn vị, W là số nút.

**Bước 4: Tính span S.**

Tìm đường đi dài nhất theo thời lượng. Với thao tác đơn vị, S là số nút trên đường găng.

**Bước 5: Xác định P.**

Nêu số bộ xử lý giống nhau có thể thực thi đồng thời.

**Bước 6: Kiểm tra scheduler.**

Xác định bộ lập lịch có greedy/work-conserving hay không và có tác vụ sẵn sàng nào bị bỏ qua không.

**Bước 7: Tính cận thời gian.**

Dùng:

\[
\max(W/P,S)\le T_P\le W/P+S.
\]

**Bước 8: Tính mức song song.**

Tính \(\Pi=W/S\) để biết P có vượt quá mức song song trung bình hay không.

**Bước 9: Đưa overhead vào mô hình.**

Ước lượng scheduling, communication, synchronization, memory và I/O.

**Bước 10: Đối chiếu thực nghiệm.**

Đo thời gian trên các giá trị P khác nhau, kiểm tra speedup và efficiency, rồi giải thích khoảng cách so với cận lý tưởng.

## 20. Những lỗi thường gặp

- **Đồng nhất W với thời gian song song.** W là tổng công việc, không phải thời gian khi có P bộ xử lý.
- **Bỏ qua span.** Dù P rất lớn, đường găng vẫn cần ít nhất S bước.
- **Chỉ dùng W/P làm dự đoán.** Đây là cận dưới; phụ thuộc có thể làm thời gian dài hơn.
- **Cho rằng mọi lịch đều thỏa cận trên Brent.** Cận trên yêu cầu lịch greedy trong mô hình đã nêu.
- **Nhầm số nút với span.** W đếm toàn DAG; S chỉ đếm đường dài nhất.
- **Nhầm mức song song W/S với độ rộng cực đại.** W/S là tỷ số trung bình, không cho biết số tác vụ sẵn sàng ở mọi thời điểm.
- **Coi P lớn luôn tốt.** Khi P vượt W/S, phần lớn bộ xử lý không thể được sử dụng hiệu quả.
- **Quên chi phí đồng bộ.** Barrier và lock có thể tạo thời gian chờ ngoài mô hình đơn vị.
- **Bỏ qua truyền dữ liệu.** DAG phụ thuộc không tự mô tả độ trễ mạng hoặc băng thông.
- **Tạo tác vụ quá nhỏ.** Overhead lập lịch có thể lấn át công việc.
- **Tạo tác vụ quá lớn.** Số tác vụ sẵn sàng có thể không đủ để giữ P bộ xử lý bận.
- **Áp dụng kết quả thao tác đơn vị cho tác vụ dài không chia nhỏ.** Cần nêu mô hình thời lượng và khả năng ngắt.
- **Dùng W làm thời gian tuần tự tốt nhất mà không kiểm tra.** Thuật toán song song có thể làm thêm công việc.
- **Coi cận lý thuyết là số đo thực tế.** Cần đo và mô hình hóa tài nguyên thật.

## 21. Bài tập tự kiểm tra

### Bài 1: Work và span

Một DAG có 40 nút thao tác đơn vị. Đường đi dài nhất có 9 nút. W và S bằng bao nhiêu?

**Lời giải.**

\[
W=40,\qquad S=9.
\]

### Bài 2: Cận dưới

Một thuật toán có W=120, S=15 và P=6. Cận dưới thời gian là bao nhiêu?

**Lời giải.**

\[
T_P\ge\max(120/6,15)=20.
\]

### Bài 3: Cận Brent

Với W=120, S=15 và P=6, cận trên cho lịch greedy là bao nhiêu?

**Lời giải.**

\[
T_P\le120/6+15=35.
\]

Do đó:

\[
20\le T_P\le35.
\]

### Bài 4: Mức song song

Một DAG có W=900 và S=30. Mức song song trung bình là bao nhiêu?

**Lời giải.**

\[
\Pi=W/S=900/30=30.
\]

### Bài 5: Bộ xử lý vượt mức song song

Với \(\Pi=30\), nếu dùng P=120 bộ xử lý, cận trên về speedup là bao nhiêu?

**Lời giải.**

\[
\operatorname{Speedup}(P)\le\min(P,\Pi)=30.
\]

Không thể đạt speedup lớn hơn 30 trong mô hình DAG này.

### Bài 6: Lịch không greedy

Có 64 tác vụ độc lập, mỗi tác vụ một bước và P=8. Một lịch chỉ chạy một tác vụ mỗi bước cần bao lâu? Lịch greedy cần bao lâu?

**Lời giải.**

Lịch chỉ dùng một bộ xử lý cần 64 bước. Lịch greedy chạy 8 tác vụ mỗi bước nên cần \(64/8=8\) bước.

### Bài 7: Cộng song song

Cộng 256 giá trị bằng cây nhị phân cân bằng. Có bao nhiêu phép cộng và span bằng bao nhiêu?

**Lời giải.**

\[
W=256-1=255,
\qquad
S=\log_2 256=8.
\]

### Bài 8: Hiệu suất tối đa

Một DAG có W=400, S=20 và P=40. Cận trên của hiệu suất từ span là bao nhiêu?

**Lời giải.**

\[
E(P)\le\frac{W}{PS}
=\frac{400}{40\cdot20}
=0.5.
\]

Hiệu suất không thể vượt 50% trong mô hình lý tưởng với 40 bộ xử lý.

### Bài 9: Overhead

Một chương trình có nhiều tác vụ nhỏ, thời gian tính toán mỗi tác vụ thấp hơn thời gian tạo và đưa tác vụ vào hàng đợi. Cận Brent cơ bản có đủ để dự đoán thời gian không?

**Lời giải.** Không. Mô hình cơ bản giả định chi phí lập lịch bằng 0. Cần tính overhead tạo tác vụ, hàng đợi và phân phối công việc hoặc tăng độ hạt để giảm chi phí tương đối.

## 22. Kết luận

Nguyên lý Brent liên hệ tổng công việc W, span S và số bộ xử lý P. Mọi lịch hợp lệ đều cần ít nhất:

\[
\max(W/P,S)
\]

thời gian. Với một DAG gồm thao tác đơn vị và bộ lập lịch greedy, thời gian được chặn trên bởi:

\[
W/P+S.
\]

Chứng minh dựa trên hai loại bước: bước đầy đủ tiêu thụ P đơn vị công việc, còn mỗi bước không đầy đủ làm giảm span của phần DAG còn lại ít nhất một đơn vị. Vì thế số bước đầy đủ không vượt W/P và số bước không đầy đủ không vượt S.

Tỷ số \(W/S\) mô tả mức song song trung bình và giới hạn speedup do phụ thuộc. Tăng số bộ xử lý chỉ có ích khi DAG cung cấp đủ công việc sẵn sàng. Trong hệ thống thật, scheduling, đồng bộ, truyền dữ liệu, bộ nhớ và I/O có thể làm thời gian vượt cận lý tưởng. Một phân tích chính xác cần nêu DAG, đơn vị thao tác, scheduler và các chi phí đã hoặc chưa được mô hình hóa.
