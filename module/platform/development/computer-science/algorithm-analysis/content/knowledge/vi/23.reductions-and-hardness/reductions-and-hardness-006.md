# Bài toán quyết định, tìm kiếm, tối ưu và đếm

Một tình huống tính toán có thể được đặt thành nhiều câu hỏi khác nhau. Với cùng một tập dữ liệu, ta có thể chỉ hỏi có tồn tại lời giải hay không, yêu cầu tìm một lời giải cụ thể, yêu cầu lời giải tốt nhất, hoặc muốn biết có bao nhiêu lời giải. Bốn cách đặt bài toán này lần lượt là **quyết định**, **tìm kiếm**, **tối ưu** và **đếm**.

Phân biệt chúng rất quan trọng khi phân tích thuật toán và độ khó. Một thuật toán trả lời “có” có thể không cho biết phải xây dựng lời giải thế nào. Một thuật toán tìm được lời giải hợp lệ chưa chắc đã tìm được lời giải tối ưu. Một thuật toán tối ưu thường giải quyết được câu hỏi quyết định tương ứng, nhưng chiều ngược lại cần thêm cách tìm ngưỡng hoặc khôi phục nghiệm. Bài toán đếm còn phải biểu diễn một lượng thông tin lớn hơn câu trả lời đúng/sai.

Sau bài học, người học có thể:

- Mô hình hóa cùng một tình huống thành bài toán quyết định, tìm kiếm, tối ưu và đếm.
- Viết rõ đầu vào, điều kiện khả thi, hàm mục tiêu và dạng đầu ra của từng loại bài toán.
- Giải thích quan hệ giữa tìm kiếm và quyết định thông qua kiểm tra tính tồn tại và xây dựng nhân chứng.
- Chuyển bài toán tối ưu thành các câu hỏi quyết định theo ngưỡng.
- Phân biệt việc hỏi số lượng lời giải với việc hỏi có ít nhất một lời giải.
- Nhận biết vai trò của các lớp P, NP, FNP, FP và #P ở mức mô hình bài toán.
- Đánh giá cách các phép quy dẫn bảo toàn câu trả lời, lời giải, giá trị tối ưu hoặc số lượng nghiệm.

## 1. Bốn câu hỏi có thể đặt ra cho cùng một bài toán

Giả sử ta có một đồ thị \(G\), một số nguyên \(k\), và muốn biết liệu đồ thị có một tập đỉnh độc lập kích thước ít nhất \(k\) hay không. Từ cùng dữ liệu đó, có thể đặt bốn yêu cầu:

| Dạng bài toán | Câu hỏi | Đầu ra |
|---|---|---|
| Quyết định (decision) | Có tập đỉnh độc lập kích thước ít nhất \(k\) không? | YES hoặc NO |
| Tìm kiếm (search) | Hãy tìm một tập đỉnh độc lập kích thước ít nhất \(k\), nếu có | Một tập đỉnh hoặc báo không tồn tại |
| Tối ưu (optimization) | Tập đỉnh độc lập lớn nhất có kích thước bao nhiêu, và tập nào đạt được? | Giá trị tối ưu và/hoặc một nghiệm tối ưu |
| Đếm (counting) | Có bao nhiêu tập đỉnh độc lập kích thước ít nhất \(k\)? | Một số nguyên |

Các câu hỏi liên quan chặt chẽ nhưng không có cùng đầu ra. Câu hỏi quyết định chỉ cần một bit thông tin. Câu hỏi tìm kiếm cần một nhân chứng cụ thể. Tối ưu cần so sánh các nghiệm khả thi theo một tiêu chí. Đếm cần xác định số nghiệm thỏa điều kiện.

Một thuật toán có thể xử lý một dạng dễ hơn dạng khác, tùy cấu trúc bài toán. Vì vậy, khi nói một bài toán “khó”, phải nói rõ đang xét phiên bản nào và phép tính nào được phép.

## 2. Mô hình hóa bài toán quyết định

Bài toán quyết định nhận một đầu vào \(x\) và trả lời một trong hai giá trị:

\[
\mathrm{DEC}(x)\in\{\mathrm{YES},\mathrm{NO}\}.
\]

Ta có thể biểu diễn bài toán bằng một tập ngôn ngữ \(L\): đầu vào thuộc \(L\) khi và chỉ khi câu trả lời là YES.

Ví dụ:

- **Tồn tại đường đi:** đầu vào là đồ thị \(G\) và hai đỉnh \(s,t\); trả lời YES nếu có đường đi từ \(s\) đến \(t\).
- **Đường đi có giới hạn:** thêm ngưỡng \(K\); trả lời YES nếu có đường đi từ \(s\) đến \(t\) dài không quá \(K\).
- **SAT:** đầu vào là công thức Boolean; trả lời YES nếu có phép gán biến làm công thức đúng.
- **Vertex Cover:** đầu vào là đồ thị \(G\) và số \(k\); trả lời YES nếu có tập không quá \(k\) đỉnh chạm mọi cạnh.
- **Subset Sum:** đầu vào là các số và mục tiêu \(T\); trả lời YES nếu tồn tại một tập con có tổng đúng bằng \(T\).

Đầu ra ngắn không có nghĩa bài toán dễ. Một câu trả lời YES/NO có thể đòi hỏi tìm kiếm qua không gian nghiệm rất lớn. Câu trả lời chỉ có một bit, nhưng việc xác định bit đó có thể là phần khó nhất.

## 3. Mô hình hóa bài toán tìm kiếm

Bài toán tìm kiếm yêu cầu xây dựng một đối tượng thỏa điều kiện. Ta mô tả bằng một quan hệ kiểm tra:

\[
R(x,y),
\]

trong đó \(x\) là đầu vào, \(y\) là ứng viên lời giải, và \(R(x,y)\) đúng khi \(y\) là lời giải hợp lệ cho \(x\).

Thuật toán tìm kiếm cần:

- Trả về một \(y\) sao cho \(R(x,y)\) đúng nếu tồn tại.
- Báo không có lời giải nếu không tồn tại, theo đặc tả của bài toán.

Ví dụ với SAT, \(x\) là công thức Boolean, còn \(y\) là phép gán giá trị cho các biến. Bộ kiểm tra có thể thế phép gán vào công thức và xác nhận trong thời gian đa thức theo kích thước công thức.

Một lời giải \(y\) có thể được gọi là **nhân chứng** (witness). Nếu nhân chứng có độ dài đa thức theo kích thước đầu vào và có thể kiểm tra trong thời gian đa thức, ta có cấu trúc thường gặp của bài toán trong NP ở phiên bản quyết định tương ứng.

Không phải mọi bài toán tìm kiếm đều yêu cầu nhân chứng có độ dài đa thức, nhưng điều kiện này rất quan trọng khi liên hệ tìm kiếm với NP và các phép quy dẫn tính toán.

## 4. Mô hình hóa bài toán tối ưu

Bài toán tối ưu có một tập nghiệm khả thi \(F(x)\) và một hàm mục tiêu \(c(x,y)\). Ta cần tìm nghiệm khả thi có giá trị mục tiêu tốt nhất:

\[
\mathrm{OPT}(x)=\min_{y\in F(x)}c(x,y)
\]

cho bài toán tối thiểu hóa, hoặc:

\[
\mathrm{OPT}(x)=\max_{y\in F(x)}c(x,y)
\]

cho bài toán tối đa hóa.

Đầu ra có thể gồm giá trị tối ưu, một nghiệm đạt giá trị đó, hoặc cả hai. Nếu \(F(x)\) rỗng, đặc tả phải quy định kết quả là không khả thi.

Ví dụ:

- Đường đi ngắn nhất: tìm đường từ \(s\) đến \(t\) có tổng trọng số nhỏ nhất.
- Vertex Cover tối thiểu: tìm tập đỉnh nhỏ nhất chạm mọi cạnh.
- TSP: tìm chu trình Hamilton có tổng chi phí nhỏ nhất.
- Lập lịch: tìm cách gán công việc vào tài nguyên để tối thiểu hóa thời gian hoàn tất.

Tối ưu không chỉ là “tìm một lời giải”. Một lời giải hợp lệ có thể rất xa giá trị tối ưu. Thuật toán tối ưu chính xác phải bảo đảm không tồn tại nghiệm khả thi nào tốt hơn nghiệm được trả về.

## 5. Mô hình hóa bài toán đếm

Bài toán đếm yêu cầu xác định số đối tượng thỏa một điều kiện. Với quan hệ \(R(x,y)\), số nghiệm là:

\[
\#R(x)=|\{y:R(x,y)\}|.
\]

Ví dụ:

- Đếm số phép gán thỏa mãn một công thức Boolean (#SAT).
- Đếm số đường đi đơn từ \(s\) đến \(t\).
- Đếm số tập độc lập có kích thước đúng \(k\).
- Đếm số cách lập lịch thỏa các ràng buộc.

Đặc tả phải nói rõ hai cấu trúc được xem là hai nghiệm khác nhau khi nào. Chẳng hạn, với đồ thị vô hướng, một chu trình đi theo chiều kim đồng hồ và ngược chiều có được xem là cùng một chu trình hay không? Với tập con, thứ tự phần tử không tạo ra nghiệm mới. Nếu không xác định quy tắc đếm, kết quả số nguyên có thể mơ hồ.

Số nghiệm có thể tăng theo hàm mũ theo kích thước đầu vào. Tuy vậy, số bit cần để viết số lượng nghiệm thường chỉ tăng đa thức nếu mỗi nghiệm được mô tả bằng số bit đa thức. Ví dụ, nếu có tối đa \(2^{p(n)}\) nghiệm thì số đếm cần không quá \(p(n)+1\) bit.

## 6. Một ví dụ thống nhất: bài toán SAT

Cho công thức Boolean \(\varphi(x_1,\ldots,x_n)\). Bốn phiên bản được xác định như sau:

| Dạng | Định nghĩa |
|---|---|
| Quyết định | Có tồn tại phép gán làm \(\varphi\) đúng không? |
| Tìm kiếm | Tìm một phép gán thỏa \(\varphi\), nếu có |
| Tối ưu | Tìm phép gán thỏa mãn nhiều mệnh đề nhất (Max-SAT), hoặc tối thiểu hóa số biến đổi tùy mô hình |
| Đếm | Có bao nhiêu phép gán làm \(\varphi\) đúng? |

Phiên bản quyết định SAT thuộc NP: nếu câu trả lời là YES, một phép gán là nhân chứng có thể được kiểm tra bằng cách đánh giá công thức.

Phiên bản tìm kiếm cần trả về phép gán, chứ không chỉ xác nhận tồn tại. Phiên bản đếm có thể trả về một số rất lớn, tối đa \(2^n\) cho công thức có \(n\) biến và do đó cần tối đa \(n+1\) bit để biểu diễn số đếm.

Max-SAT thay đổi mục tiêu: một phép gán bất kỳ không đủ; cần phép gán làm đúng số mệnh đề lớn nhất. Bài toán quyết định ngưỡng tương ứng hỏi có phép gán làm đúng ít nhất \(K\) mệnh đề hay không.

## 7. Quan hệ giữa tìm kiếm và quyết định

Nếu có thuật toán tìm kiếm trả về một nghiệm hoặc báo không có nghiệm, ta có thể giải bài toán quyết định bằng cách chạy thuật toán đó rồi kiểm tra nó có trả về nghiệm hay không. Vì vậy, với cùng đặc tả và cách biểu diễn, tìm kiếm đủ mạnh để trả lời câu hỏi tồn tại.

Chiều ngược lại cần thêm điều kiện. Một bộ giải quyết định chỉ trả lời YES/NO, nhưng với các bài toán có nhân chứng ngắn và có thể kiểm tra từng phần, ta có thể dùng bộ giải quyết định như một oracle để xây dựng nghiệm từng bước.

### Xây dựng nhân chứng bằng các truy vấn tiền tố

Giả sử nghiệm \(y\) là chuỗi \(p(n)\) bit và quan hệ \(R(x,y)\) kiểm tra được trong thời gian đa thức. Ta giả sử có oracle trả lời liệu có tồn tại nghiệm phù hợp với một tiền tố đã cố định hay không.

Quy trình:

1. Hỏi có nghiệm nào cho đầu vào \(x\) không.
2. Nếu không, báo không có nghiệm.
3. Thử cố định bit đầu tiên của \(y\) bằng 0 và hỏi liệu còn nghiệm phù hợp không.
4. Nếu có, giữ bit 0; nếu không, đặt bit đó thành 1.
5. Lặp cho từng vị trí của nhân chứng.
6. Khi đã cố định đủ \(p(n)\) bit, thu được một nghiệm và có thể kiểm tra lại.

Quy trình dùng \(O(p(n))\) truy vấn quyết định, cộng chi phí xây dựng câu hỏi và kiểm tra nhân chứng. Đây là cách mô tả trực quan mối liên hệ giữa tìm kiếm và quyết định đối với các bài toán tự quy giảm (self-reducible) có nhân chứng độ dài đa thức.

Không thể áp dụng máy móc cho mọi bài toán tìm kiếm. Cần chứng minh câu hỏi “có nghiệm mở rộng tiền tố này không?” vẫn là một truy vấn thuộc bài toán quyết định mà ta có oracle giải được.

## 8. Quan hệ giữa tối ưu và quyết định qua ngưỡng

Một bài toán tối ưu có thể được chuyển thành họ bài toán quyết định theo ngưỡng. Với bài toán tối thiểu hóa, định nghĩa:

\[
\mathrm{DEC}_K(x)=
\begin{cases}
\mathrm{YES}, & \text{nếu tồn tại nghiệm khả thi có }c(x,y)\le K,\\
\mathrm{NO}, & \text{nếu không có.}
\end{cases}
\]

Với bài toán tối đa hóa, dùng điều kiện \(c(x,y)\ge K\).

Nếu giá trị mục tiêu là số nguyên trong khoảng \([L,U]\), và câu trả lời theo ngưỡng có tính đơn điệu, ta có thể tìm giá trị tối ưu bằng tìm kiếm nhị phân trên \(K\). Với bài toán tối thiểu hóa:

- Nếu ngưỡng \(K\) đủ lớn, câu trả lời thường là YES.
- Khi giảm \(K\) qua giá trị tối ưu, câu trả lời chuyển thành NO.
- Giá trị nhỏ nhất còn cho YES chính là giá trị tối ưu.

Số truy vấn quyết định là \(O(\log(U-L+1))\), ngoài chi phí xây dựng từng truy vấn. Nếu miền giá trị có kích thước mũ theo \(n\) nhưng \(U\) được mã hóa bằng số bit đa thức, số truy vấn vẫn có thể đa thức theo độ dài biểu diễn vì \(\log U\) là số bit của \(U\).

Nếu mục tiêu là số thực, miền giá trị không có cận rời rạc, hoặc cần độ chính xác \(\varepsilon\), phải xác định cách tìm kiếm và số bước theo độ chính xác. Không thể dùng lập luận tìm kiếm nhị phân trên số nguyên mà bỏ qua giả định này.

## 9. Từ giá trị tối ưu đến một nghiệm tối ưu

Biết giá trị tối ưu chưa chắc đã cho ta cấu trúc đạt giá trị đó. Ta cần một bước khôi phục nghiệm.

Với các bài toán có tính tự quy giảm, có thể cố định dần quyết định:

1. Tìm giá trị tối ưu \(K^*\) bằng các truy vấn quyết định theo ngưỡng.
2. Xét một lựa chọn cục bộ, chẳng hạn có đưa một đỉnh vào tập hay không.
3. Tạo bài toán còn lại với lựa chọn đó đã cố định và ngưỡng mục tiêu \(K^*\).
4. Hỏi liệu có nghiệm đạt \(K^*\) tương thích với lựa chọn đó không.
5. Giữ lựa chọn nếu câu trả lời là YES; nếu không, thử lựa chọn khác.
6. Lặp đến khi xác định đủ nghiệm.

Ví dụ, với bài toán tìm tập độc lập lớn nhất, sau khi biết kích thước tối ưu \(K^*\), ta có thể lần lượt hỏi liệu có tập độc lập kích thước \(K^*\) chứa đỉnh \(v\) hay không. Nếu có, giữ \(v\) và loại các đỉnh kề khỏi phần còn lại; nếu không, bỏ \(v\). Cần mô tả chính xác bài toán con để bảo đảm số truy vấn là đa thức.

Đây là một dạng quy dẫn từ tìm kiếm nghiệm tối ưu về các câu hỏi quyết định. Nó phụ thuộc cấu trúc bài toán và không phải mọi bài toán tối ưu đều có quy trình khôi phục đơn giản như vậy.

## 10. Quan hệ giữa đếm và quyết định

Nếu biết số nghiệm:

\[
N(x)=\#R(x),
\]

thì có thể trả lời quyết định bằng phép kiểm tra:

\[
\mathrm{DEC}(x)=\mathrm{YES}
\iff N(x)>0.
\]

Vì vậy, một bộ đếm chính xác giải được câu hỏi tồn tại tương ứng.

Chiều ngược lại không đơn giản. Oracle quyết định chỉ cho biết số nghiệm bằng 0 hay lớn hơn 0. Nó không trực tiếp cho biết có 1, 10 hay hàng triệu nghiệm. Có thể dùng các truy vấn quyết định trên những bài toán con để đếm trong một số cấu trúc tự quy giảm, nhưng quá trình có thể cần số lượng truy vấn hoặc thời gian rất lớn. Không có phép biến đổi một truy vấn đơn giản nào biến câu trả lời YES/NO thành số nghiệm chính xác nói chung.

Ví dụ, hai công thức có thể đều thỏa SAT nhưng số phép gán thỏa mãn khác nhau rất nhiều. Cùng một câu trả lời YES không phân biệt được các số đếm đó.

## 11. Các lớp độ phức tạp liên quan

Các lớp dưới đây phân loại những dạng bài toán khác nhau:

| Lớp | Dạng bài toán | Ý nghĩa khái quát |
|---|---|---|
| P | Quyết định | Có thuật toán xác định giải trong thời gian đa thức |
| NP | Quyết định | Với đầu vào YES, tồn tại nhân chứng độ dài đa thức kiểm tra được trong thời gian đa thức |
| FP | Hàm/tìm kiếm | Có thể tính đầu ra hàm trong thời gian đa thức bằng thuật toán xác định |
| FNP | Tìm kiếm | Quan hệ nghiệm có nhân chứng độ dài đa thức kiểm tra được trong thời gian đa thức |
| #P | Đếm | Đếm số nhân chứng hoặc số nhánh chấp nhận của một máy không tất định thời gian đa thức theo định nghĩa chuẩn |

NP không có nghĩa là “không đa thức”. Chữ N chỉ mô hình không tất định; một bài toán trong P cũng nằm trong NP.

Với một quan hệ tìm kiếm có nhân chứng đa thức, phiên bản quyết định tồn tại tương ứng thường thuộc NP. Phiên bản đếm số nhân chứng của một quan hệ NP chuẩn là dạng bài toán #P. Cần quy định cách mã hóa nhân chứng để tránh đếm cùng một nghiệm logic nhiều lần do nhiều cách biểu diễn.

Các lớp này không phải nhãn thay thế cho việc mô tả đầu vào và đầu ra. Trước hết cần xác định bài toán là quyết định, tìm kiếm, tối ưu hay đếm; sau đó mới phát biểu lớp phù hợp.

## 12. Ví dụ: Subset Sum

Cho các số nguyên dương \(a_1,\ldots,a_n\) và mục tiêu \(T\).

**Quyết định:** Có tập chỉ số \(S\subseteq\{1,\ldots,n\}\) sao cho:

\[
\sum_{i\in S}a_i=T
\]

hay không?

**Tìm kiếm:** Trả về một tập chỉ số \(S\) thỏa tổng bằng \(T\), nếu tồn tại.

**Tối ưu:** Tìm tập con có tổng lớn nhất nhưng không vượt quá \(T\):

\[
\max_{S\subseteq[n]}
\left\{\sum_{i\in S}a_i:
\sum_{i\in S}a_i\le T\right\}.
\]

**Đếm:** Đếm số tập chỉ số \(S\) có tổng đúng bằng \(T\).

Một quy hoạch động có thể giải quyết phiên bản quyết định và tìm kiếm trong thời gian \(O(nT)\) với số nguyên dương và cách biểu diễn theo tổng mục tiêu. Đây là thời gian giả đa thức: nếu \(T\) được mã hóa nhị phân, độ dài biểu diễn của \(T\) chỉ là \(O(\log T)\), nên \(O(nT)\) không nhất thiết là đa thức theo số bit đầu vào.

Phiên bản đếm có thể dùng quy hoạch động đếm số tập con cho mỗi tổng. Giá trị đếm có thể lớn, vì vậy cần tính cả số bit của kết quả và chi phí số học trên số nguyên lớn.

## 13. Ví dụ: đường đi trong đồ thị

Cho đồ thị có trọng số không âm \(G\) và hai đỉnh \(s,t\).

| Dạng | Phát biểu |
|---|---|
| Quyết định | Có đường đi từ \(s\) đến \(t\) có tổng trọng số không quá \(K\) không? |
| Tìm kiếm | Tìm một đường đi từ \(s\) đến \(t\) thỏa tổng trọng số không quá \(K\) |
| Tối ưu | Tìm đường đi có tổng trọng số nhỏ nhất |
| Đếm | Đếm số đường đi đơn từ \(s\) đến \(t\) có tổng trọng số không quá \(K\), hoặc đếm số đường đi ngắn nhất theo một quy ước xác định |

Với trọng số không âm, Dijkstra giải phiên bản tối ưu đường đi ngắn nhất trong thời gian đa thức. Từ khoảng cách tối ưu \(d(s,t)\), câu hỏi quyết định theo ngưỡng \(K\) được trả lời bằng phép so sánh \(d(s,t)\le K\). Mảng cha hoặc cấu trúc tiền nhiệm cho phép khôi phục một đường đi tối ưu.

Phiên bản đếm cần định nghĩa rõ đối tượng. Nếu đếm đường đi đơn, mỗi đỉnh không được lặp. Nếu đếm đường đi ngắn nhất, cần tránh cách hiểu số đường đi bộ có thể vô hạn khi có chu trình trọng số 0. Đếm tất cả đường đi đơn có thể khó hơn rất nhiều so với tìm một đường đi ngắn nhất.

Ví dụ này cho thấy các phiên bản cùng dùng đồ thị nhưng có độ khó khác nhau rõ rệt.

## 14. Ví dụ: TSP và các dạng đầu ra

Với bài toán người du lịch (Traveling Salesperson Problem, TSP), đầu vào là các thành phố và chi phí đi giữa từng cặp thành phố. Ta cần một chu trình thăm mỗi thành phố đúng một lần rồi quay về điểm xuất phát.

- **Quyết định:** Có chu trình TSP có tổng chi phí không vượt \(K\) không?
- **Tìm kiếm:** Tìm một chu trình có chi phí không vượt \(K\).
- **Tối ưu:** Tìm chu trình có tổng chi phí nhỏ nhất.
- **Đếm:** Đếm số chu trình có chi phí không vượt \(K\), hoặc số chu trình tối ưu.

Một chu trình và chu trình đi theo chiều ngược có thể được xem là cùng một nghiệm nếu quy ước không phân biệt hướng; nếu quy ước có phân biệt, chúng là hai nghiệm khác nhau. Cần cố định thành phố bắt đầu hoặc quy tắc chuẩn hóa chu trình để tránh đếm lặp do phép quay vòng biểu diễn.

TSP quyết định là một bài toán NP-complete trong mô hình chuẩn; phiên bản tối ưu là NP-hard. Việc phiên bản quyết định và tối ưu có quan hệ qua ngưỡng không có nghĩa chúng có cùng kiểu đầu ra hoặc cùng định nghĩa độ phức tạp.

## 15. Quy dẫn giữa các dạng bài toán

Quy dẫn (reduction) biến một thể hiện của bài toán này thành một thể hiện của bài toán khác sao cho quan hệ cần bảo toàn được giữ nguyên. Khi so sánh các dạng bài toán, phải nói rõ phép quy dẫn bảo toàn điều gì:

| Quy dẫn | Điều cần bảo toàn |
|---|---|
| Quyết định sang quyết định | YES/NO của thể hiện gốc tương ứng với YES/NO của thể hiện mới |
| Tìm kiếm sang tìm kiếm | Nghiệm của thể hiện mới có thể chuyển thành nghiệm của thể hiện gốc |
| Tối ưu sang tối ưu | Nghiệm khả thi và giá trị mục tiêu được ánh xạ đúng, có kiểm soát |
| Đếm sang đếm | Số nghiệm được bảo toàn hoặc có thể khôi phục qua công thức đã chứng minh |

Quy dẫn many-one đa thức cho bài toán quyết định thường dùng một phép biến đổi \(f\) sao cho:

\[
x\in L_1\iff f(x)\in L_2.
\]

Phép biến đổi phải tính được trong thời gian đa thức. Với bài toán tìm kiếm, tối ưu hoặc đếm, chỉ bảo toàn câu trả lời YES/NO là chưa đủ. Cần có hàm ánh xạ nghiệm hoặc quan hệ giữa các số lượng.

Ví dụ, nếu biến đổi một bài toán tối ưu thành bài toán quyết định theo ngưỡng, ta có thể hỏi nhiều ngưỡng khác nhau. Đây là cách dùng oracle quyết định, thường được mô tả như quy dẫn Turing hoặc quy dẫn bằng truy vấn, chứ không nhất thiết là một phép many-one duy nhất.

## 16. Đầu ra và chi phí tính toán

Độ phức tạp không chỉ phụ thuộc số bước tìm kiếm; kích thước đầu ra cũng có thể chi phối thời gian.

- Quyết định trả về một bit, nên chi phí ghi kết quả là \(O(1)\).
- Tìm kiếm có thể phải xuất một nhân chứng dài \(p(n)\), nên riêng việc ghi nhân chứng cần \(\Omega(p(n))\) thời gian.
- Tối ưu có thể phải xuất cả giá trị mục tiêu và nghiệm đạt giá trị đó.
- Đếm có thể phải xuất số nguyên có nhiều bit. Nếu có tối đa \(2^{p(n)}\) nghiệm, số đếm cần tối đa \(p(n)+1\) bit.

Khi phân tích một thuật toán, cần tách:

\[
T_{\mathrm{total}}
=T_{\mathrm{compute}}+T_{\mathrm{construct}}+T_{\mathrm{output}}.
\]

Với bài toán tìm kiếm, việc xác minh nhân chứng có thể nhanh nhưng việc tìm ra nhân chứng vẫn khó. Với bài toán đếm, việc viết số đếm có thể rẻ hơn nhiều so với tính nó. Không được suy ra độ khó chỉ từ độ dài đầu ra.

## 17. Cách chọn phiên bản bài toán khi phân tích độ khó

Trước khi áp dụng một định lý hoặc phép quy dẫn, hãy kiểm tra:

1. **Đầu vào:** dữ liệu gồm những gì và được mã hóa thế nào?
2. **Đầu ra:** YES/NO, một nhân chứng, giá trị tối ưu, hay số lượng nghiệm?
3. **Tính khả thi:** điều kiện nào xác định một nghiệm hợp lệ?
4. **Hàm mục tiêu:** nếu là tối ưu, cần tối thiểu hóa hay tối đa hóa đại lượng nào?
5. **Quy tắc đếm:** hai nghiệm được xem là khác nhau theo tiêu chí nào?
6. **Mô hình tính toán:** phép so sánh, số học, truy cập bộ nhớ hoặc oracle nào được phép?
7. **Độ dài đầu ra:** kết quả có thể dài bao nhiêu bit?
8. **Loại quy dẫn:** phép biến đổi bảo toàn câu trả lời, nhân chứng, giá trị tối ưu hay số đếm?
9. **Độ phức tạp được xét:** trường hợp xấu nhất, kỳ vọng, giả đa thức hay xấp xỉ?

Một phát biểu như “bài toán này NP-hard” cần gắn với một phiên bản quyết định hoặc một lớp bài toán được định nghĩa chính xác. Nếu đang nói phiên bản tối ưu, cách phát biểu thường là NP-hard; nếu nói phiên bản quyết định, có thể xét NP-complete khi đồng thời thuộc NP.

## 18. Những lỗi thường gặp

**Đồng nhất quyết định với tìm kiếm.** YES chỉ xác nhận tồn tại, không cung cấp nhân chứng. Muốn chuyển sang tìm kiếm phải có cách xây dựng nghiệm, chẳng hạn truy vấn tiền tố cho bài toán tự quy giảm.

**Cho rằng một nghiệm hợp lệ là nghiệm tối ưu.** Tìm kiếm chỉ cần thỏa điều kiện; tối ưu cần chứng minh không có nghiệm tốt hơn.

**Nghĩ rằng đếm chỉ là quyết định chạy nhiều lần.** Quyết định trả lời số nghiệm có bằng 0 hay không. Để tính chính xác số lượng, cần thông tin bổ sung hoặc nhiều truy vấn có cấu trúc; số nghiệm có thể rất lớn.

**Bỏ qua quy ước phân biệt nghiệm.** Chu trình đảo chiều, phép gán có biến không ảnh hưởng, hoặc cách biểu diễn khác nhau có thể tạo đếm trùng nếu đặc tả không rõ.

**Dùng quy dẫn many-one cho bài toán tối ưu mà chỉ bảo toàn YES/NO.** Cần bảo toàn giá trị mục tiêu hoặc có cách khôi phục nghiệm tối ưu; một phép kiểm tra ngưỡng thường cần nhiều truy vấn.

**Nhầm NP với “không thể giải đa thức”.** NP là lớp bài toán quyết định có nhân chứng YES kiểm tra được trong thời gian đa thức. P nằm trong NP.

**Bỏ qua độ dài biểu diễn số.** Quy hoạch động \(O(nT)\) có thể là giả đa thức nếu \(T\) được mã hóa nhị phân. Cần phân tích theo số bit đầu vào.

**Không tính chi phí đầu ra.** Tìm một đường đi, xuất lịch hoặc ghi số lượng nghiệm có thể cần thời gian tỷ lệ với kích thước kết quả.

## 19. Bài tập tự kiểm tra

### Bài 1. Phân loại bốn phiên bản

Cho đồ thị \(G\) và số \(k\). Hãy viết phiên bản quyết định, tìm kiếm, tối ưu và đếm cho bài toán tập đỉnh độc lập. Nêu rõ đầu ra của từng phiên bản.

**Gợi ý:** Một tập độc lập không chứa hai đỉnh kề; phiên bản tối ưu tìm tập có kích thước lớn nhất.

### Bài 2. Từ tối ưu sang quyết định

Một bài toán tối thiểu hóa có giá trị mục tiêu nguyên trong \([0,10^6]\). Hãy mô tả cách dùng oracle quyết định theo ngưỡng để tìm giá trị tối ưu và ước lượng số truy vấn.

**Gợi ý:** Tính đơn điệu của câu hỏi “có nghiệm với chi phí không quá \(K\)?” cho phép tìm kiếm nhị phân.

### Bài 3. Tìm kiếm bằng oracle quyết định

Một nhân chứng là chuỗi \(n\) bit. Giả sử có oracle trả lời liệu có nhân chứng thỏa quan hệ \(R(x,y)\) với một tiền tố đã cố định hay không. Hãy mô tả cách dựng nhân chứng bằng các truy vấn và đếm số truy vấn.

**Gợi ý:** Thử bit 0; nếu không còn nghiệm thì chọn bit 1.

### Bài 4. Đếm và quyết định

Hai công thức Boolean đều thỏa SAT. Công thức thứ nhất có 1 phép gán thỏa, công thức thứ hai có \(2^{20}\) phép gán thỏa. Vì sao oracle SAT chỉ trả lời YES không phân biệt được hai trường hợp?

**Gợi ý:** Oracle quyết định chỉ cung cấp thông tin về số đếm bằng 0 hay lớn hơn 0.

### Bài 5. Độ dài đầu ra

Một bài toán tìm kiếm yêu cầu xuất một chu trình qua \(n\) đỉnh. Hãy nêu cận dưới thời gian chỉ do việc ghi đầu ra và giải thích vì sao nó cần được tính riêng với thời gian tìm nghiệm.

**Gợi ý:** Danh sách chu trình chứa \(n\) mã đỉnh; kích thước mã có thể phụ thuộc cách biểu diễn.

## 20. Kết luận

Bài toán quyết định hỏi một điều kiện có đúng hay không; bài toán tìm kiếm yêu cầu một nhân chứng; bài toán tối ưu tìm nghiệm tốt nhất theo hàm mục tiêu; bài toán đếm trả về số nghiệm. Chúng có thể được xây dựng từ cùng một mô hình dữ liệu nhưng mang đầu ra và yêu cầu tính toán khác nhau.

Các phiên bản liên hệ với nhau qua kiểm tra nhân chứng, truy vấn theo ngưỡng, tự quy giảm và các phép quy dẫn phù hợp. Tuy nhiên, một phép quy dẫn chỉ bảo toàn YES/NO không tự động bảo toàn nghiệm, giá trị tối ưu hoặc số lượng. Khi phân tích độ khó, hãy định nghĩa chính xác đầu vào, đầu ra, quy tắc đếm, mô hình tính toán và dạng quy dẫn trước khi đưa ra kết luận về P, NP, FNP, FP hay #P.
