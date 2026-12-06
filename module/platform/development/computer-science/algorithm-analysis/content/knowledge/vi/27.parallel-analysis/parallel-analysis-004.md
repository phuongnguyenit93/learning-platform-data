# Cận dưới thời gian theo số bộ xử lý và đường phụ thuộc

*Chương: Phân tích song song*

Khi có \(P\) bộ xử lý, một thuật toán có thể thực hiện nhiều công việc cùng lúc. Tuy nhiên, tăng số bộ xử lý không làm mọi phần việc chạy đồng thời: một thao tác có thể phải chờ kết quả của thao tác trước. Những quan hệ chờ này tạo thành **đường phụ thuộc** trong đồ thị tính toán và giới hạn tốc độ song song.

Hai đại lượng cơ bản mô tả giới hạn đó là:

- **Work \(W\):** tổng khối lượng công việc của tất cả tác vụ.
- **Span \(D\):** độ dài đường phụ thuộc dài nhất, còn gọi là critical-path length hoặc depth.

Trong mô hình \(P\) bộ xử lý giống nhau, mỗi bộ xử lý thực hiện tối đa một tác vụ đơn vị trong một đơn vị thời gian, mọi tác vụ có thời lượng một và chưa tính chi phí giao tiếp, ta có hai cận dưới:

\[
T_P\ge \frac WP,
\qquad
T_P\ge D.
\]

Do đó:

\[
\boxed{T_P\ge\max\left\{\frac WP,D\right\}.}
\]

Cận thứ nhất nói rằng \(P\) bộ xử lý không thể xử lý tổng công việc \(W\) nhanh hơn năng lực cộng lại của chúng. Cận thứ hai nói rằng các tác vụ trên một đường phụ thuộc phải được thực hiện theo thứ tự. Dù có vô hạn bộ xử lý, đường phụ thuộc dài \(D\) vẫn cần ít nhất \(D\) đơn vị thời gian.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Work và span giúp đánh giá liệu một thuật toán có đủ công việc song song để tận dụng \(P\) bộ xử lý hay bị giới hạn bởi một chuỗi phụ thuộc dài.

## 1. Mô hình tính toán song song

Để phát biểu cận dưới, trước hết cần cố định mô hình.

Trong mô hình cơ bản của bài học:

1. Có \(P\) bộ xử lý giống nhau.
2. Mỗi bộ xử lý chỉ thực hiện một tác vụ tại một thời điểm.
3. Mỗi tác vụ có thời lượng một đơn vị.
4. Một tác vụ chỉ bắt đầu khi tất cả tác vụ tiền nhiệm của nó đã hoàn tất.
5. Có thể chạy đồng thời các tác vụ không phụ thuộc nhau.
6. Bộ nhớ và truyền dữ liệu được xem là không giới hạn hoặc có chi phí bằng không trong mô hình ban đầu.

Giả định cuối cùng giúp cô lập giới hạn do số bộ xử lý và phụ thuộc. Trong hệ thống thật, giao tiếp, đồng bộ, tranh chấp bộ nhớ và I/O có thể làm thời gian lớn hơn cận lý tưởng.

## 2. Đồ thị phụ thuộc có hướng không chu trình

Một phép tính song song được biểu diễn bằng đồ thị có hướng không chu trình (DAG):

\[
G=(V,E).
\]

- Mỗi đỉnh \(v\in V\) là một tác vụ.
- Một cạnh có hướng \(u\to v\) nghĩa là \(v\) chỉ được thực hiện sau khi \(u\) hoàn tất.
- DAG không có chu trình, vì một tác vụ không thể phụ thuộc gián tiếp vào chính nó.

Ví dụ, để tính:

\[
z=(a+b)\cdot(c+d),
\]

ta có hai phép cộng độc lập. Phép nhân chỉ được thực hiện sau khi cả hai phép cộng hoàn tất. DAG có hai nút cộng không nối với nhau và một nút nhân nhận dữ liệu từ cả hai nút cộng.

Hai phép cộng có thể chạy đồng thời trên hai bộ xử lý. Phép nhân phải chờ cả hai.

## 3. Work: tổng khối lượng công việc

Với DAG có thời lượng tác vụ bằng một, work là số đỉnh:

\[
\boxed{W=|V|.}
\]

Nếu tác vụ có thời lượng khác nhau \(w(v)\), work là tổng thời lượng:

\[
W=\sum_{v\in V}w(v).
\]

Work đo tổng tài nguyên xử lý cần dùng nếu cộng thời gian của tất cả tác vụ, bất kể chúng chạy đồng thời hay tuần tự.

Trong mô hình tác vụ đơn vị, chạy DAG trên một bộ xử lý cần \(W\) đơn vị thời gian nếu không có overhead. Do đó, \(W\) thường cũng là thời gian tuần tự của chính DAG đó:

\[
T_1=W.
\]

Nếu thuật toán tuần tự được thiết kế theo cách khác hoặc có thêm công việc phụ, cần phân biệt \(W\) của DAG song song với thời gian của một chương trình tuần tự tham chiếu.

## 4. Span và đường phụ thuộc dài nhất

Một đường đi trong DAG là chuỗi tác vụ mà mỗi tác vụ sau phụ thuộc vào tác vụ trước. Với tác vụ đơn vị, độ dài đường đi là số đỉnh trên đường.

Span \(D\) là độ dài lớn nhất trong tất cả các đường phụ thuộc:

\[
\boxed{
D=\max_{\pi\text{ là đường trong DAG}}|\pi|.
}
\]

Nếu tác vụ có trọng số thời gian:

\[
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Đường đạt cực đại gọi là **critical path**. Mọi lịch thực thi hợp lệ đều phải giữ thứ tự trên đường này. Các tác vụ nằm trên critical path không thể được thực hiện đồng thời với tác vụ kế tiếp của chính đường đó.

Span còn được gọi là thời gian chạy lý tưởng với số bộ xử lý không giới hạn, nếu bỏ qua chi phí giao tiếp và mọi tác vụ độc lập có thể chạy ngay khi sẵn sàng:

\[
T_{\infty}=D.
\]

## 5. Chứng minh cận dưới từ work

Trong thời gian \(T_P\), mỗi bộ xử lý thực hiện được nhiều nhất \(T_P\) đơn vị công việc. Với \(P\) bộ xử lý, tổng công việc tối đa có thể hoàn thành là:

\[
P T_P.
\]

Muốn hoàn thành toàn bộ DAG, phải thực hiện đủ \(W\) đơn vị công việc:

\[
W\le P T_P.
\]

Chia hai vế cho \(P\):

\[
\boxed{T_P\ge W/P.}
\]

Vì thời gian thực thi thường là số nguyên đơn vị khi tác vụ có thời lượng một, có thể viết chặt hơn:

\[
T_P\ge\left\lceil\frac WP\right\rceil.
\]

Lập luận không phụ thuộc cách lập lịch. Thuật toán có thể dùng bộ xử lý rất tốt, nhưng không thể vượt quá tổng năng lực xử lý \(P\) tác vụ mỗi đơn vị thời gian trong mô hình này.

## 6. Chứng minh cận dưới từ span

Xét một đường phụ thuộc dài nhất có \(D\) tác vụ:

\[
v_1\to v_2\to\cdots\to v_D.
\]

Vì \(v_{i+1}\) chỉ bắt đầu sau khi \(v_i\) hoàn tất, các tác vụ trên đường này phải thực hiện tuần tự.

Mỗi tác vụ mất một đơn vị thời gian, do đó đường này cần ít nhất \(D\) đơn vị thời gian:

\[
\boxed{T_P\ge D.}
\]

Thêm bộ xử lý không làm ngắn chuỗi phụ thuộc. Bộ xử lý bổ sung chỉ có thể giúp chạy các tác vụ nằm ngoài đường đó đồng thời với những tác vụ đang sẵn sàng.

Với tác vụ có trọng số, tổng thời lượng trên critical path là cận dưới:

\[
T_P\ge\max_{\pi}\sum_{v\in\pi}w(v).
\]

Nếu một cạnh phụ thuộc còn có độ trễ truyền dữ liệu bắt buộc \(\delta(u,v)\), cần đưa độ trễ đó vào độ dài đường có trọng số khi mô hình hóa giao tiếp.

## 7. Kết hợp hai cận

Ta đã chứng minh:

\[
T_P\ge W/P
\]

và:

\[
T_P\ge D.
\]

Một thời gian thực thi phải thỏa đồng thời cả hai điều kiện. Vì vậy:

\[
\boxed{
T_P\ge\max\left\{\frac WP,D\right\}.
}
\]

Đây là cận dưới cơ bản của phân tích work-span. Nó thường được dùng để kiểm tra một thuật toán song song có thể nhanh đến mức nào trước khi xem xét chi phí triển khai.

Không được cộng hai cận thành \(W/P+D\) rồi gọi đó là cận dưới chung. Từ \(T_P\ge a\) và \(T_P\ge b\), ta suy ra \(T_P\ge\max(a,b)\), không nhất thiết suy ra \(T_P\ge a+b\).

## 8. Ví dụ: tính tổng bằng cây giảm song song

Cho \(n\) số:

\[
x_1,x_2,\ldots,x_n.
\]

Ta cần tính:

\[
S=\sum_{i=1}^{n}x_i.
\]

Một cây giảm cộng hai phần tử ở mỗi nút:

- Tầng đầu cộng các cặp.
- Tầng tiếp theo cộng các tổng từng cặp.
- Tiếp tục cho đến khi còn một tổng.

Với \(n\) là lũy thừa của 2, cây có:

\[
W=n-1
\]

phép cộng và:

\[
D=\log_2 n
\]

tầng phụ thuộc.

Với \(P\) bộ xử lý:

\[
T_P\ge
\max\left\{\frac{n-1}{P},\log_2 n\right\}.
\]

Nếu \(n\) không phải lũy thừa của 2, ta có thể ghép các phần tử theo tầng và dùng:

\[
D=\lceil\log_2 n\rceil,
\qquad W=n-1.
\]

Một lịch hợp lý có thể đạt thời gian cùng bậc:

\[
O(n/P+\log n)
\]

trong mô hình lý tưởng. Cây giảm vì vậy có work tuyến tính và span logarithmic.

## 9. Ví dụ: chuỗi phụ thuộc không thể song song hóa

Xét phép tính:

\[
x_1\to x_2\to x_3\to\cdots\to x_n,
\]

trong đó mỗi tác vụ cần kết quả của tác vụ ngay trước.

Khi đó:

\[
W=n,\qquad D=n.
\]

Cận dưới:

\[
T_P\ge\max\{n/P,n\}=n.
\]

Ngay cả khi có hàng nghìn bộ xử lý, thời gian vẫn ít nhất \(n\) đơn vị. Đây là phép tính có tính tuần tự hoàn toàn.

Ví dụ thực tế là một chuỗi cập nhật trạng thái mà mỗi bước phải đọc trạng thái do bước trước tạo ra, hoặc tính dãy truy hồi tuyến tính theo cách trực tiếp:

\[
F_i=F_{i-1}+F_{i-2}.
\]

Cách tính tuần tự có chuỗi phụ thuộc dài theo \(n\), dù có thể tồn tại thuật toán khác như fast doubling với DAG phụ thuộc khác và độ sâu thấp hơn.

## 10. Ví dụ: các pha song song nối tiếp

Giả sử thuật toán gồm \(r\) pha. Trong mỗi pha, có \(n\) tác vụ độc lập, sau đó phải có một bước đồng bộ trước khi sang pha kế tiếp.

Work:

\[
W=rn.
\]

Nếu mỗi pha có một hàng rào đồng bộ và các pha nối tiếp, span ít nhất:

\[
D\ge r
\]

nếu mỗi pha được xem như một bước song song đơn vị. Nếu trong mỗi pha còn có chuỗi \(d_i\) bước phụ thuộc, span là tổng các độ dài đường qua từng pha:

\[
D=\sum_{i=1}^{r}d_i
\]

với các giả định cấu trúc tương ứng.

Cận work cho \(P\) bộ xử lý:

\[
T_P\ge rn/P.
\]

Cận span:

\[
T_P\ge r
\]

trong mô hình pha đơn vị. Vì vậy:

\[
T_P\ge\max\{rn/P,r\}.
\]

Khi \(P\ge n\), tăng số bộ xử lý thêm không giúp rút ngắn thời gian dưới \(r\), vì vẫn phải chờ các pha theo thứ tự.

## 11. Parallelism: mức song song tối đa trung bình

Tỷ số:

\[
\boxed{\mathcal P=\frac WD}
\]

được gọi là parallelism của DAG (cũng có thể hiểu là average parallelism).

Nó cho biết tổng work lớn gấp bao nhiêu lần span. Vì:

\[
T_P\ge\max\{W/P,D\},
\]

speedup lý tưởng không thể vượt quá:

\[
\frac WD.
\]

Nếu \(P\) nhỏ hơn \(W/D\), cận work \(W/P\) thường là thành phần đáng kể. Khi \(P\) lớn hơn \(W/D\), cận span \(D\) chi phối và không thể tiếp tục tăng speedup tuyến tính theo \(P\).

Parallelism là trung bình số tác vụ có thể chạy đồng thời theo toàn bộ chiều dài phép tính. Nó không nhất thiết bằng độ rộng cực đại của DAG tại một thời điểm.

## 12. Speedup và hiệu suất

Gọi \(T_1\) là thời gian tuần tự và \(T_P\) là thời gian chạy trên \(P\) bộ xử lý.

Speedup:

\[
S_P=\frac{T_1}{T_P}.
\]

Efficiency:

\[
E_P=\frac{S_P}{P}
=\frac{T_1}{P T_P}.
\]

Nếu DAG có work \(W=T_1\), từ cận work:

\[
T_P\ge W/P
\]

suy ra:

\[
S_P\le P.
\]

Từ cận span:

\[
T_P\ge D
\]

suy ra:

\[
S_P\le W/D=\mathcal P.
\]

Kết hợp:

\[
\boxed{S_P\le\min\{P,W/D\}.}
\]

Do đó, speedup tuyến tính chỉ có thể đạt đến khi số bộ xử lý không vượt quá mức parallelism có sẵn, và còn phụ thuộc overhead cùng chất lượng lịch thực thi.

## 13. Điểm bão hòa của số bộ xử lý

Khi:

\[
P\approx W/D,
\]

hai cận work và span có cùng bậc:

\[
W/P\approx D.
\]

Đây là vùng mà số bộ xử lý đã đủ lớn để khai thác phần lớn parallelism trung bình của DAG. Tăng \(P\) vượt đáng kể mức này thường đem lại lợi ích giảm dần.

Ví dụ, nếu:

\[
W=10^9,\qquad D=10^4,
\]

thì:

\[
W/D=10^5.
\]

Một hệ thống có khoảng \(10^5\) bộ xử lý đã chạm mức song song trung bình theo work-span. Nếu tăng lên \(10^6\), cận span vẫn là \(10^4\); không thể kỳ vọng speedup tăng gấp 10 chỉ nhờ thêm bộ xử lý.

Điểm bão hòa là chỉ báo lý thuyết. Trong thực tế, giao tiếp và tranh chấp tài nguyên có thể khiến hiệu suất giảm trước khi đạt mức này.

## 14. Đối chiếu với định lý Brent

Cận dưới cho biết thời gian không thể nhỏ hơn:

\[
\max\{W/P,D\}.
\]

Để hiểu liệu một lịch có thể đạt gần cận đó hay không, ta dùng kết quả lập lịch work-span thường gắn với định lý Brent: với DAG tác vụ đơn vị và bộ lập lịch tham lam phù hợp, có thể đạt cận trên cùng bậc:

\[
T_P=O(W/P+D).
\]

Kết quả này cho thấy hai đại lượng work và span không chỉ tạo cận dưới; chúng còn dự đoán thời gian của một lịch song song tốt trong mô hình lý tưởng.

Vì:

\[
\max\{a,b\}\le a+b\le2\max\{a,b\},
\]

hai biểu thức \(\max\{W/P,D\}\) và \(W/P+D\) khác nhau tối đa một hệ số hằng số. Do đó, cận dưới và cận trên này khớp nhau về bậc tiệm cận trong mô hình giả định.

Định lý không nói rằng mọi lịch tùy ý đều đạt cận. Một lịch kém có thể để bộ xử lý nhàn rỗi dù còn tác vụ sẵn sàng.

## 15. Ví dụ tính thời gian với cây giảm

Giả sử:

\[
n=2^{20},\qquad W=n-1,\qquad D=20.
\]

Với \(P=2^{10}=1024\):

\[
\frac WP\approx\frac{2^{20}}{2^{10}}=2^{10}=1024.
\]

Vì \(1024\) lớn hơn \(20\), cận work chi phối:

\[
T_P\ge1024.
\]

Với \(P=2^{16}=65536\):

\[
\frac WP\approx16.
\]

Lúc này span \(D=20\) lớn hơn:

\[
T_P\ge20.
\]

Tăng bộ xử lý từ 1024 lên 65536 không thể làm thời gian xuống dưới 20 đơn vị vì cây có 20 tầng phụ thuộc. Một lịch tốt có thể chạy trong cùng bậc \(W/P+D\), nhưng thời gian thực còn phụ thuộc chi phí đồng bộ và truyền dữ liệu giữa các tầng.

## 16. DAG có tác vụ thời lượng khác nhau

Trong ứng dụng thực tế, các tác vụ không nhất thiết mất cùng thời gian. Ví dụ:

- Một phép cộng số nguyên nhỏ có thể nhanh.
- Một phép nhân ma trận có thể tốn nhiều thời gian.
- Một tác vụ đọc tệp có thể chờ thiết bị.
- Một tác vụ xử lý dữ liệu có kích thước thay đổi theo đầu vào.

Gán trọng số \(w(v)\) cho mỗi đỉnh. Work:

\[
W=\sum_{v\in V}w(v).
\]

Span:

\[
D=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Nếu mỗi bộ xử lý có tốc độ một đơn vị công việc mỗi đơn vị thời gian, ta vẫn có:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

Nếu bộ xử lý có tốc độ khác nhau, cần thay mô hình năng lực xử lý; không thể dùng nguyên công thức với \(P\) như thể mọi bộ xử lý giống nhau.

## 17. Cận dưới khi có chi phí giao tiếp

Trong mô hình cơ bản, cạnh phụ thuộc chỉ quy định thứ tự. Trong hệ thống phân tán hoặc đa lõi, dữ liệu của tác vụ trước có thể cần truyền sang bộ xử lý khác.

Chi phí bổ sung có thể gồm:

- Latency gửi/nhận thông điệp.
- Thời gian truyền theo kích thước dữ liệu.
- Đồng bộ hoặc barrier.
- Tranh chấp bus, cache line hoặc bộ nhớ dùng chung.

Nếu mỗi cạnh trên critical path cần độ trễ truyền tối thiểu \(\delta_i\), span có trọng số có thể được mở rộng:

\[
D_{\mathrm{comm}}
=\max_{\pi}
\left(
\sum_{v\in\pi}w(v)
+\sum_{e\in\pi}\delta(e)
\right).
\]

Khi đó:

\[
T_P\ge D_{\mathrm{comm}}.
\]

Đây là mô hình hóa cụ thể, không phải mọi cạnh phụ thuộc đều nhất thiết cần truyền thông điệp. Nếu hai tác vụ chạy trên cùng bộ xử lý hoặc dữ liệu đã nằm trong cache, chi phí thực có thể khác.

## 18. Đồng bộ có thể tạo đường phụ thuộc dài

Một barrier buộc các tác vụ trong pha hiện tại hoàn tất trước khi pha tiếp theo bắt đầu. Nếu thuật toán có \(r\) barrier tuần tự, span phải bao gồm độ trễ của các barrier đó.

Ví dụ:

1. Mỗi bộ xử lý tính tổng cục bộ.
2. Tất cả bộ xử lý chờ tại barrier.
3. Một tầng giảm tổng kết quả.
4. Có thể lại đồng bộ trước pha tiếp theo.

Nếu mỗi barrier có độ trễ \(\sigma\), một đường phụ thuộc đi qua \(r\) barrier có thể đóng góp ít nhất:

\[
r\sigma
\]

vào thời gian. Khi \(r\) lớn, chi phí đồng bộ có thể chi phối ngay cả khi work rất lớn và có nhiều bộ xử lý.

Tối ưu thuật toán song song vì thế thường tìm cách giảm số pha đồng bộ, gộp công việc hoặc thay barrier toàn cục bằng giao tiếp cục bộ.

## 19. Work thấp chưa đủ để bảo đảm thời gian thấp

Một thuật toán có work nhỏ vẫn có thể có span lớn.

Ví dụ, DAG là một chuỗi \(n\) tác vụ có:

\[
W=n,\qquad D=n.
\]

Work chỉ tuyến tính, nhưng span cũng tuyến tính. Tăng \(P\) không giúp giảm thời gian dưới \(n\).

Ngược lại, một DAG có nhiều tác vụ độc lập có thể có:

\[
W=n,\qquad D=1
\]

nếu mọi tác vụ đều có thể chạy đồng thời và kết thúc sau một bước. Khi đó, số bộ xử lý đủ lớn có thể giảm thời gian đáng kể.

Để đánh giá thuật toán song song, phải xem cả tổng công việc và chiều dài phụ thuộc. Chỉ báo số phép toán hoặc chỉ báo số bộ xử lý đều chưa đủ.

## 20. Work lớn nhưng span nhỏ

Một DAG có thể có rất nhiều tác vụ độc lập ở mỗi tầng và chỉ một số ít tầng phụ thuộc. Khi đó:

\[
W\gg D.
\]

Đây là trường hợp có nhiều parallelism. Ví dụ, thực hiện cùng một phép biến đổi độc lập trên \(n\) phần tử có:

\[
W=\Theta(n),\qquad D=\Theta(1)
\]

nếu mỗi phần tử được xử lý trong một tác vụ đơn vị và không có bước tổng hợp phụ thuộc.

Với \(P\) bộ xử lý:

\[
T_P\ge\max\{\Theta(n/P),\Theta(1)\}.
\]

Trong mô hình lý tưởng, khi \(P\) tăng đến cỡ \(n\), thời gian có thể giảm đến hằng số. Nhưng nếu phải gom kết quả, ghi đầu ra hoặc đồng bộ, các bước đó sẽ làm tăng span.

## 21. Cận dưới theo số bộ xử lý không phải bảo đảm thực thi

Biểu thức:

\[
T_P\ge\max\{W/P,D\}
\]

chỉ nói rằng mọi lịch hợp lệ đều phải mất ít nhất lượng thời gian đó. Nó không khẳng định có một lịch đạt chính xác cận.

Thời gian thực có thể lớn hơn vì:

- Bộ lập lịch không phân phối tác vụ tốt.
- Tác vụ sẵn sàng không được phát hiện kịp.
- Tác vụ quá nhỏ so với chi phí tạo và quản lý.
- Dữ liệu phải truyền giữa bộ xử lý.
- Bộ nhớ hoặc băng thông trở thành nút thắt.
- Có đồng bộ, I/O hoặc tranh chấp tài nguyên.

Để chứng minh thuật toán đạt cận, cần thêm một phân tích cận trên, chẳng hạn dùng định lý Brent trong mô hình phù hợp hoặc mô tả cụ thể lịch thực thi.

## 22. Chọn số bộ xử lý theo work và span

Nếu biết ước lượng \(W\) và \(D\), ta có thể ước lượng mức bộ xử lý hữu ích:

\[
P^*\approx W/D.
\]

Nếu \(P\ll P^*\), tài nguyên xử lý có thể chưa đủ để khai thác toàn bộ work song song. Nếu \(P\gg P^*\), span giới hạn thời gian và nhiều bộ xử lý có thể không có việc làm.

Trong triển khai, cần thêm:

- Số lõi vật lý và luồng phần cứng.
- Chi phí chuyển ngữ cảnh.
- Kích thước tác vụ tối thiểu có lợi.
- Chi phí tạo task và hàng đợi.
- Băng thông bộ nhớ và khả năng locality.
- Số lượng tác vụ sẵn sàng tại từng thời điểm.

Ước lượng \(W/D\) là điểm khởi đầu cho việc chọn \(P\), không thay thế benchmark trên kiến trúc thật.

## 23. Mở rộng: nhiều loại tài nguyên

Một số thuật toán cần cả CPU, GPU, bộ nhớ và I/O. Khi đó, cận work \(W/P\) chỉ phản ánh tài nguyên CPU nếu work được đo theo phép toán CPU.

Ta có thể lập các cận riêng:

- CPU work chia cho năng lực CPU.
- Số byte truyền chia cho băng thông bộ nhớ.
- Số byte I/O chia cho băng thông thiết bị.
- Critical path có trọng số bao gồm latency bắt buộc.

Thời gian tổng phải ít nhất bằng từng cận tài nguyên và cận phụ thuộc. Trong một mô hình đơn giản:

\[
T\ge\max\left\{
\frac{W_{\mathrm{CPU}}}{P},
\frac{Q_{\mathrm{mem}}}{\beta_{\mathrm{mem}}},
\frac{Q_{\mathrm{IO}}}{\beta_{\mathrm{IO}}},
D
\right\},
\]

trong đó \(Q_{\mathrm{mem}}\), \(Q_{\mathrm{IO}}\) là lượng dữ liệu truyền và \(\beta\) là băng thông tương ứng. Công thức này cần điều chỉnh nếu các tài nguyên không thể hoạt động đồng thời hoặc có chia sẻ băng thông.

## 24. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ dùng \(W/P\) làm thời gian song song | Bỏ qua chuỗi phụ thuộc | Tính thêm span \(D\) |
| Chỉ dùng \(D\) | Bỏ qua giới hạn tổng năng lực xử lý | Tính thêm \(W/P\) |
| Cộng hai cận dưới thành \(W/P+D\) | Hai cận riêng chỉ suy ra cận max | Viết \(\max\{W/P,D\}\) |
| Cho rằng thêm bộ xử lý luôn giảm thời gian tuyến tính | Span tạo giới hạn không thể vượt | Tính parallelism \(W/D\) |
| Nhầm số nút với độ dài đường dài nhất | Nhiều nút có thể chạy đồng thời | Tính critical path trên DAG |
| Bỏ trọng số tác vụ | Các phép toán có thời lượng khác nhau | Dùng work và span có trọng số |
| Bỏ chi phí truyền dữ liệu | Cạnh phụ thuộc có thể cần giao tiếp | Thêm latency/communication vào mô hình |
| Xem cận dưới là thời gian đạt được | Cận dưới không cung cấp lịch thực thi | Chứng minh thêm cận trên hoặc dùng lịch cụ thể |
| Dùng \(W/D\) như số lõi bắt buộc chính xác | Đây là parallelism trung bình, không phải width tại mọi thời điểm | Kết hợp cấu trúc DAG và benchmark |
| Bỏ chi phí barrier | Đồng bộ có thể nối các pha thành chuỗi | Tính độ sâu và chi phí đồng bộ |

## 25. Quy trình phân tích cận dưới thời gian song song

Với một thuật toán song song:

1. **Mô tả mô hình.** Số bộ xử lý \(P\), thời lượng tác vụ, bộ nhớ và chi phí giao tiếp.
2. **Vẽ DAG.** Mỗi nút là một tác vụ; mỗi cạnh là một quan hệ phụ thuộc.
3. **Tính work \(W\).** Cộng thời lượng tất cả tác vụ.
4. **Tìm critical path.** Tính span \(D\), bao gồm trọng số và latency bắt buộc nếu mô hình có.
5. **Suy ra cận work.** \(T_P\ge W/P\).
6. **Suy ra cận span.** \(T_P\ge D\).
7. **Kết hợp.** \(T_P\ge\max\{W/P,D\}\).
8. **Tính parallelism.** \(\mathcal P=W/D\).
9. **Đối chiếu cận trên.** Xem lịch tham lam/Brent hoặc lịch cụ thể có đạt \(O(W/P+D)\) không.
10. **Xem overhead.** Giao tiếp, đồng bộ, bộ nhớ, I/O và lập lịch.
11. **Chọn \(P\).** So sánh số bộ xử lý dự kiến với \(W/D\).
12. **Kiểm tra thực nghiệm.** Đo speedup, efficiency, CPU time, wall-clock time và mức sử dụng bộ xử lý.

## 26. Bài tập tự kiểm tra

### Bài 1

Một DAG có \(W=1200\) tác vụ đơn vị và span \(D=30\). Với \(P=10\), cận dưới thời gian là bao nhiêu?

**Đáp án:**

\[
T_P\ge\max\{1200/10,30\}=120.
\]

### Bài 2

Với cùng DAG, nếu \(P=100\), cận dưới là bao nhiêu?

**Đáp án:**

\[
T_P\ge\max\{12,30\}=30.
\]

Span chi phối.

### Bài 3

Vì sao DAG có \(W=n\) và \(D=n\) không tăng tốc khi thêm bộ xử lý?

**Đáp án:** Tất cả công việc nằm trên một chuỗi phụ thuộc dài \(n\). Cận span \(T_P\ge n\) không giảm theo \(P\).

### Bài 4

Một cây giảm tổng \(n=2^{10}\) số có \(W=n-1\) và \(D=10\). Parallelism là bao nhiêu?

**Đáp án:**

\[
\mathcal P=\frac{2^{10}-1}{10}\approx102.3.
\]

### Bài 5

Từ \(T_P\ge W/P\) và \(T_P\ge D\), kết luận kết hợp đúng là gì?

**Đáp án:**

\[
T_P\ge\max\{W/P,D\},
\]

không phải tự động là tổng của hai đại lượng.

### Bài 6

Nếu các tác vụ có thời lượng khác nhau, cần thay đổi cách tính work và span thế nào?

**Đáp án:** Work là tổng thời lượng của mọi tác vụ; span là tổng thời lượng trên đường phụ thuộc dài nhất.

### Bài 7

Vì sao một thuật toán có \(W/P\) nhỏ vẫn có thể chạy lâu?

**Đáp án:** Đường phụ thuộc dài, giao tiếp, đồng bộ, tranh chấp bộ nhớ hoặc I/O có thể chi phối thời gian. Cận work chỉ phản ánh năng lực xử lý tổng cộng.

## 27. Kết luận

Cận dưới thời gian song song được xác định bởi hai giới hạn độc lập. Tổng work \(W\) cần được phân chia cho \(P\) bộ xử lý, nên \(T_P\ge W/P\). Đường phụ thuộc dài nhất có span \(D\), và các tác vụ trên đường đó phải thực hiện theo thứ tự, nên \(T_P\ge D\). Kết hợp:

\[
\boxed{T_P\ge\max\{W/P,D\}.}
\]

Tỷ số \(W/D\) mô tả parallelism trung bình và cho biết số bộ xử lý hữu ích có thể khai thác trước khi span trở thành nút thắt. Định lý Brent cung cấp cận trên cùng bậc \(O(W/P+D)\) cho lịch tham lam phù hợp trong mô hình lý tưởng, giúp đối chiếu cận dưới với khả năng lập lịch.

Các công thức chỉ đúng theo mô hình và giả định đã nêu. Tác vụ có trọng số, truyền dữ liệu, barrier, bộ nhớ, I/O và bộ xử lý không đồng nhất có thể làm thay đổi work, span hoặc bổ sung cận tài nguyên. Một phân tích đáng tin cậy phải mô tả DAG, tính cả work lẫn critical path, rồi mới đánh giá speedup và hiệu quả của số bộ xử lý được cấp.
