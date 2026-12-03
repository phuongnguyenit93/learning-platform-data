# Giới hạn của suy đoán nghiệm từ một vài số liệu

Khi giải một hệ thức truy hồi, ta thường tính vài giá trị đầu rồi quan sát xem dãy có vẻ tăng tuyến tính, bậc hai, logarit hay hàm mũ. Cách làm này hữu ích để hình thành giả thuyết, nhưng **một số hữu hạn giá trị không đủ để xác định duy nhất nghiệm hoặc tốc độ tăng tiệm cận**.

Nhiều hàm khác nhau có thể trùng nhau ở mọi điểm đã quan sát nhưng tăng rất khác nhau sau đó. Ngay cả khi dữ liệu khớp với một công thức quen thuộc, vẫn cần căn cứ từ hệ thức truy hồi, điều kiện cơ sở và một chứng minh toán học để kết luận.

Trong phân tích thuật toán, ta cần phân biệt ba việc: quan sát dữ liệu, đề xuất dạng nghiệm và chứng minh nghiệm. Bài học này giải thích giới hạn của việc ngoại suy từ một vài số liệu, cách sử dụng dữ liệu đúng mục đích và các phương pháp kiểm chứng nghiệm của hệ thức truy hồi.

## 1. Vì sao một vài giá trị đầu chưa đủ?

Giả sử ta tính được một số giá trị của hàm chi phí:

| Kích thước \(n\) | Chi phí quan sát \(T(n)\) |
|---:|---:|
| 1 | 1 |
| 2 | 4 |
| 3 | 9 |
| 4 | 16 |

Các số liệu này khớp với công thức \(T(n)=n^2\). Ta có thể đặt giả thuyết rằng thuật toán có chi phí bậc hai. Nhưng bảng chỉ cho biết hàm nhận các giá trị đó tại bốn kích thước đã thử. Nó không chứng minh công thức đúng với mọi \(n\), càng không chứng minh tốc độ tăng khi \(n\) tiến đến vô hạn.

Để thấy rõ điều này, gọi \(m\) là số điểm đã quan sát và xét hai hàm:

\[
f(n)=n^2
\]

và:

\[
g(n)=n^2+2^n\prod_{j=1}^{m}(n-j).
\]

Với mọi \(n\in\{1,2,\ldots,m\}\), tích trong biểu thức của \(g(n)\) bằng 0. Vì vậy:

\[
g(n)=f(n)=n^2
\qquad (1\le n\le m).
\]

Hai hàm khớp hoàn toàn trên toàn bộ dữ liệu đã quan sát. Nhưng khi \(n>m\), tích không còn bằng 0 và thành phần mũ chi phối:

\[
f(n)=\Theta(n^2),
\qquad
g(n)=\Theta(2^n n^m).
\]

Như vậy, cùng một tập dữ liệu hữu hạn có thể phù hợp với các tốc độ tăng tiệm cận rất khác nhau. Dữ liệu đầu giúp ta phỏng đoán; nó không thay thế được chứng minh.

## 2. Ngoại suy có thể nhầm lẫn giữa nhiều dạng tăng trưởng

Ở kích thước nhỏ, các hàm có tốc độ tăng khác nhau có thể có giá trị khá gần nhau. Chẳng hạn, các hàm \(n\), \(n\log n\) và \(n^2\) đều có thể chưa tách biệt rõ ở một khoảng đầu vào hẹp. Một hàm mũ với hệ số nhỏ cũng có thể trông gần tuyến tính trên một số điểm đầu.

Ngoài ra, hệ số hằng số và thành phần bậc thấp có thể che khuất xu hướng tiệm cận. Xét:

\[
T_1(n)=1000n+10^6
\]

và:

\[
T_2(n)=n^2.
\]

Ở một số kích thước vừa phải, \(T_1(n)\) có thể lớn hơn \(T_2(n)\), nhưng khi \(n\) đủ lớn, \(T_2(n)\) sẽ tăng nhanh hơn. Việc so sánh một vài giá trị cụ thể không đủ để kết luận hàm nào có tốc độ tăng tiệm cận lớn hơn.

Ngược lại, một thuật toán có thành phần chi phí \(n\log n\) có thể trông giống tuyến tính ở dữ liệu nhỏ vì \(\log n\) tăng chậm. Muốn nhận diện đúng dạng tăng trưởng, cần xét miền kích thước rộng hơn và sử dụng lập luận từ cấu trúc thuật toán.

## 3. Hệ thức truy hồi phải đi cùng điều kiện cơ sở

Một hệ thức truy hồi mô tả quan hệ giữa giá trị tại kích thước hiện tại và các kích thước nhỏ hơn. Tuy nhiên, chỉ viết quan hệ truy hồi thường chưa đủ để xác định nghiệm duy nhất.

Ví dụ:

\[
T(n)=T(n-1)+1.
\]

Nếu chưa cho giá trị ban đầu \(T(0)\), ta có cả họ nghiệm:

\[
T(n)=n+C,
\]

trong đó \(C\) là hằng số tùy ý. Khi bổ sung điều kiện cơ sở \(T(0)=c\), nghiệm được xác định:

\[
T(n)=n+c.
\]

Trong ví dụ này, mọi \(c\) cố định đều cho cùng bậc \(\Theta(n)\), nhưng giá trị chính xác khác nhau. Với các truy hồi khác, điều kiện cơ sở có thể ảnh hưởng đến hệ số của thành phần chi phối, hoặc quyết định nghiệm có triệt tiêu một thành phần hay không.

Với truy hồi bậc hai như:

\[
F(n)=F(n-1)+F(n-2),
\]

cần hai giá trị ban đầu, chẳng hạn \(F(0)\) và \(F(1)\), để xác định duy nhất dãy. Nếu chỉ biết một giá trị, còn nhiều nghiệm có thể thỏa mãn quan hệ truy hồi.

Khi phân tích một thuật toán, cần ghi đầy đủ:

- Công thức truy hồi cho mọi kích thước ngoài miền cơ sở.
- Các giá trị hoặc điều kiện cơ sở cần thiết.
- Miền giá trị của \(n\), thường là số nguyên không âm hoặc số nguyên dương.
- Quy tắc làm tròn nếu kích thước bài toán con không chia hết, ví dụ \(T(\lfloor n/2\rfloor)\) và \(T(\lceil n/2\rceil)\).
- Đại lượng được đo: thời gian, số phép so sánh, số lời gọi hay bộ nhớ.

Thiếu một trong các thông tin này có thể khiến mô hình không mô tả đúng chương trình hoặc chưa xác định đầy đủ nghiệm.

## 4. Ví dụ: vài giá trị không chứng minh được truy hồi

Giả sử ta quan sát một dãy bắt đầu bằng:

\[
1,\ 1,\ 2,\ 3,\ 5.
\]

Các giá trị này gợi ý dãy Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2).
\]

Tuy nhiên, chỉ từ một đoạn hữu hạn, ta không thể kết luận mọi giá trị tiếp theo nhất thiết tuân theo công thức Fibonacci. Có thể xây dựng một dãy khác trùng với các giá trị đã quan sát rồi thay đổi quy luật ở những chỉ số lớn hơn.

Muốn chứng minh đây là dãy Fibonacci, ta phải có căn cứ rằng thuật toán hoặc định nghĩa bài toán thật sự tạo ra hai lời gọi con tương ứng với \(n-1\) và \(n-2\), đồng thời có hai điều kiện cơ sở \(F(0)=0\) và \(F(1)=1\). Sau đó mới dùng hệ thức truy hồi để suy ra các giá trị tiếp theo.

Trong phân tích thuật toán, hệ thức truy hồi nên được lập từ cấu trúc mã hoặc cách phân rã bài toán, không nên chỉ chọn công thức có vẻ khớp với một bảng số liệu.

## 5. Dữ liệu thực nghiệm có giá trị gì?

Đo thời gian chạy trên nhiều kích thước đầu vào vẫn rất hữu ích. Thực nghiệm có thể:

- Kiểm tra xem cài đặt có hành vi phù hợp với mô hình dự đoán hay không.
- Phát hiện chi phí cố định, chi phí cấp phát, cache miss hoặc I/O chưa được mô hình tính đến.
- So sánh các cách cài đặt trên phần cứng và bộ dữ liệu cụ thể.
- Giúp lựa chọn giữa các giả thuyết cần phân tích sâu hơn.
- Phát hiện lỗi hoặc sự thay đổi hiệu năng bất thường khi kích thước tăng.

Nhưng dữ liệu đo không tự chứng minh một cận tiệm cận. Một số lần chạy chỉ phản ánh kích thước, máy tính, trình biên dịch, dữ liệu và trạng thái hệ thống đã thử.

Khi đo thực nghiệm, nên:

1. Chọn nhiều kích thước đầu vào, trải rộng trên một miền đủ lớn.
2. Giữ điều kiện thử nghiệm nhất quán: phần cứng, phiên bản phần mềm, cấu hình và cách tạo dữ liệu.
3. Lặp lại phép đo để giảm ảnh hưởng của nhiễu và báo cáo cách tổng hợp như trung vị hoặc phân vị.
4. Phân biệt thời gian khởi tạo, đọc dữ liệu, xử lý và ghi kết quả nếu chúng có vai trò khác nhau.
5. Ghi rõ phân phối và đặc điểm dữ liệu, nhất là với thuật toán có thời gian phụ thuộc thứ tự đầu vào.
6. Dùng đồ thị và tỷ số tăng trưởng để đánh giá giả thuyết, nhưng không xem độ khớp trên các điểm đo là chứng minh toán học.

Ví dụ, nếu thời gian tăng gần gấp đôi khi \(n\) tăng gấp đôi, ta có thể nghi ngờ mô hình tuyến tính. Nhưng kết luận đó chỉ là dấu hiệu thực nghiệm; một khoảng dữ liệu hữu hạn vẫn có thể chưa bộc lộ thành phần bậc cao hơn.

## 6. Dùng tỷ số để khảo sát tốc độ tăng

Một cách hỗ trợ nhận diện dạng tăng trưởng là so sánh giá trị tại các kích thước có quan hệ cố định. Xét tỷ số:

\[
R(n)=\frac{T(2n)}{T(n)}.
\]

Nếu hàm có dạng \(T(n)=\Theta(n^k)\), ta kỳ vọng tỷ số tiến gần \(2^k\) khi \(n\) đủ lớn và các thành phần phụ không còn đáng kể.

Ví dụ:

- Tuyến tính \(T(n)=n\): \(T(2n)/T(n)=2\).
- Bậc hai \(T(n)=n^2\): tỷ số bằng 4.
- Bậc ba \(T(n)=n^3\): tỷ số bằng 8.

Với hàm \(T(n)=n\log_2 n\):

\[
\frac{T(2n)}{T(n)}
=\frac{2n\log_2(2n)}{n\log_2 n}
=2\left(1+\frac{1}{\log_2 n}\right).
\]

Tỷ số tiến gần 2 khi \(n\) tăng, nên chỉ nhìn tỷ số ở kích thước vừa phải có thể khiến \(n\log n\) trông gần tuyến tính.

Tỷ số là công cụ khám phá, không phải phép chứng minh tổng quát. Với hàm dao động, dữ liệu nhiễu hoặc thuật toán có nhiều chế độ hoạt động, tỷ số có thể không ổn định. Hơn nữa, quan sát tỷ số gần một hằng số trên một số điểm không chứng minh giới hạn của tỷ số tồn tại.

## 7. Từ giả thuyết đến chứng minh nghiệm

Sau khi có một dự đoán, cần kiểm tra nó bằng phương pháp phù hợp với loại truy hồi.

### Khai triển truy hồi

Thay liên tiếp biểu thức truy hồi vào chính nó để nhận ra cấu trúc các mức hoặc tổng chi phí.

Ví dụ:

\[
T(n)=T(n/2)+1,\qquad T(1)=1.
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=T(n/2)+1\\
&=T(n/4)+2\\
&=T(n/8)+3\\
&\ \vdots
\end{aligned}
\]

Sau \(k\) bước, kích thước còn \(n/2^k\). Khi đạt 1:

\[
\frac{n}{2^k}=1
\quad\Rightarrow\quad
k=\log_2 n.
\]

Vì mỗi mức thêm một đơn vị chi phí:

\[
T(n)=\Theta(\log n).
\]

Lập luận này dựa trên truy hồi và điều kiện cơ sở, không phải chỉ khớp với vài giá trị tính thử.

### Cây truy hồi

Với:

\[
T(n)=2T(n/2)+n,
\qquad T(1)=\Theta(1),
\]

cây có \(\log_2 n\) mức chia. Ở mỗi mức, tổng kích thước các bài toán con là \(n\), nên công việc mỗi mức là \(\Theta(n)\). Có \(\Theta(\log n)\) mức, do đó:

\[
T(n)=\Theta(n\log n).
\]

Cây truy hồi giải thích vì sao tổng chi phí có bậc này dựa trên số nút và chi phí từng mức.

### Định lý Master

Với truy hồi dạng:

\[
T(n)=aT(n/b)+f(n),
\]

trong các điều kiện áp dụng của định lý Master, ta so sánh \(f(n)\) với:

\[
n^{\log_b a}.
\]

Định lý giúp suy ra nghiệm tiệm cận mà không cần tính nhiều giá trị cụ thể. Tuy nhiên, phải kiểm tra đúng điều kiện của từng trường hợp, chẳng hạn điều kiện đa thức hoặc điều kiện đều đặn trong trường hợp tương ứng. Không thể áp dụng định lý chỉ vì truy hồi có hình thức giống công thức trên.

### Thế và quy nạp

Ta có thể đoán một cận, sau đó chứng minh bằng quy nạp. Ví dụ, nếu dự đoán \(T(n)=O(n\log n)\), ta giả sử cận đúng với các kích thước nhỏ hơn, thay giả thiết vào truy hồi và chọn hằng số đủ lớn để hoàn tất bất đẳng thức.

Để kết luận \(\Theta(n\log n)\), còn cần chứng minh cận dưới \(\Omega(n\log n)\). Chỉ chứng minh được một phía không đủ để khẳng định cận chặt.

## 8. Không được nhầm khớp số liệu với khớp mô hình thuật toán

Một đường cong có thể khớp tốt với số liệu đo nhưng không phản ánh đúng nguyên nhân chi phí. Chẳng hạn, thời gian đo được có thể gần:

\[
T(n)=an\log n+bn+c
\]

trong miền thử nghiệm. Thành phần \(c\) có thể là chi phí khởi tạo; \(bn\) có thể đến từ đọc dữ liệu; \(an\log n\) có thể đến từ thuật toán sắp xếp.

Nếu chỉ đo một vài kích thước, ta có thể chọn nhiều bộ hệ số khác nhau cho kết quả gần giống nhau. Nếu môi trường thay đổi, các hệ số cũng có thể thay đổi. Do đó, mô hình thực nghiệm cần đi cùng hiểu biết về thao tác của chương trình và môi trường thực thi.

Cũng cần phân biệt:

- **Mô hình thuật toán:** được suy ra từ cấu trúc giải thuật và giả định tính toán.
- **Mô hình thực nghiệm:** được khớp từ dữ liệu đo trong một môi trường cụ thể.
- **Nghiệm truy hồi:** được suy ra toán học từ hệ thức truy hồi cùng điều kiện cơ sở.

Ba mô hình có thể hỗ trợ kiểm tra lẫn nhau, nhưng chúng không thay thế nhau.

## 9. Những giới hạn khi suy đoán từ dữ liệu hữu hạn

| Cách suy đoán | Giới hạn |
|---|---|
| Tính vài giá trị đầu rồi nhận dạng công thức quen thuộc | Nhiều hàm có thể trùng nhau trên các điểm đó nhưng khác về sau. |
| Khớp đa thức qua các điểm quan sát | Đa thức nội suy khớp dữ liệu đã có, nhưng không bảo đảm mô tả thuật toán ở kích thước lớn. |
| Ngoại suy từ tỷ số \(T(2n)/T(n)\) | Tỷ số có thể chưa ổn định hoặc bị ảnh hưởng bởi thành phần bậc thấp và nhiễu. |
| Dựa vào một vài lần đo thời gian | Kết quả phụ thuộc máy, dữ liệu, trình biên dịch và trạng thái hệ thống. |
| Bỏ qua điều kiện cơ sở | Truy hồi có thể chưa xác định nghiệm duy nhất hoặc mô tả sai chương trình. |
| Chọn truy hồi vì nó khớp số liệu | Hệ thức cần được dẫn xuất từ cách thuật toán chia bài toán và thực hiện công việc. |
| Chỉ chứng minh cận trên | Chưa đủ để kết luận nghiệm có bậc \(\Theta\); cần thêm cận dưới. |

## 10. Quy trình làm việc đáng tin cậy

Khi cần giải một truy hồi hoặc dự đoán độ phức tạp, hãy theo trình tự:

1. **Đọc thuật toán và xác định đại lượng chi phí.** Chọn số phép toán, phép so sánh, thời gian RAM hay tài nguyên khác.
2. **Lập hệ thức truy hồi từ cấu trúc thuật toán.** Đếm số bài toán con, kích thước từng bài toán và công việc cục bộ.
3. **Ghi đầy đủ điều kiện cơ sở và miền \(n\).** Bao gồm quy tắc làm tròn nếu có.
4. **Tính một số giá trị nhỏ để kiểm tra.** Dùng chúng để phát hiện lỗi lập truy hồi hoặc lỗi tính toán, không dùng làm chứng minh.
5. **Đề xuất dạng nghiệm.** Dựa trên khai triển, cây truy hồi, định lý Master hoặc đặc trưng của truy hồi.
6. **Chứng minh cận hoặc nghiệm.** Dùng quy nạp, thế, cây truy hồi, phương trình đặc trưng hay phương pháp phù hợp khác.
7. **Kiểm tra cả hai phía nếu cần cận chặt.** Chứng minh \(O(g(n))\) và \(\Omega(g(n))\) để kết luận \(\Theta(g(n))\).
8. **Đối chiếu với thực nghiệm.** Kiểm tra xem mô hình có giải thích xu hướng đo được không và ghi rõ các yếu tố chưa được mô hình hóa.
9. **Công bố giả định và giới hạn.** Nêu miền dữ liệu, mô hình tính toán, trường hợp phân tích và phạm vi mà kết luận có hiệu lực.

Số liệu nhỏ giúp kiểm tra và gợi ý nghiệm; cấu trúc thuật toán giúp lập truy hồi; điều kiện cơ sở xác định nghiệm; chứng minh toán học mới xác nhận cận tiệm cận. Khi giữ riêng các bước này, ta tránh ngoại suy quá mức từ vài điểm dữ liệu và có thể giải thích rõ vì sao kết luận độ phức tạp đúng với mọi kích thước đủ lớn.
