# Phân tích công việc–độ sâu cho tổng, quét tiền tố và chia để trị

## 1. Vì sao cần phân tích cả công việc và độ sâu?

Một thuật toán song song có thể thực hiện nhiều phép toán cùng lúc, nhưng không phải mọi phép toán đều độc lập. Có phép toán phải chờ kết quả của phép toán trước; những quan hệ chờ này quyết định phần việc tối thiểu phải đi qua tuần tự. Vì vậy, chỉ đếm tổng số phép toán chưa đủ để đánh giá khả năng song song hóa.

Mô hình **công việc–độ sâu** (*work–depth model*) mô tả thuật toán bằng một đồ thị có hướng không chu trình (DAG). Mỗi đỉnh biểu diễn một thao tác nguyên thủy; cạnh từ đỉnh \(u\) đến đỉnh \(v\) biểu diễn rằng \(v\) chỉ có thể bắt đầu sau khi \(u\) hoàn thành. Hai thao tác không có quan hệ phụ thuộc trực tiếp hoặc gián tiếp có thể chạy đồng thời, nếu có đủ bộ xử lý.

>Mục tiêu của phân tích là trả lời hai câu hỏi: thuật toán phải làm tổng cộng bao nhiêu việc, và chuỗi phụ thuộc dài nhất buộc nó phải chờ trong bao lâu?

## 2. Hai đại lượng cốt lõi

### 2.1. Công việc \(W(n)\)

**Công việc** (*work*) là tổng số thao tác nguyên thủy mà thuật toán thực hiện với đầu vào kích thước \(n\). Nếu mỗi thao tác có chi phí đơn vị, \(W(n)\) cũng chính là thời gian chạy khi chỉ có một bộ xử lý, thường ký hiệu \(T_1(n)\).

Khi phân tích công việc, các nhánh độc lập vẫn được cộng lại vì tất cả thao tác của chúng đều phải được thực hiện. Chẳng hạn, nếu thuật toán tạo hai bài toán con có công việc lần lượt là \(W_1\) và \(W_2\), rồi thực hiện thêm \(W_c\) thao tác để kết hợp kết quả, thì:

\[
W(n)=W_1(n)+W_2(n)+W_c(n).
\]

### 2.2. Độ sâu \(S(n)\), hay độ dài đường găng

**Độ sâu** (*depth*) hoặc **span** là số thao tác trên đường phụ thuộc dài nhất trong DAG. Đường này được gọi là **đường găng** (*critical path*). Nó thể hiện lượng công việc tuần tự không thể rút ngắn chỉ bằng cách bổ sung thêm bộ xử lý.

Nếu hai bài toán con chạy độc lập đồng thời, thời gian chờ để cả hai hoàn thành phụ thuộc vào nhánh lâu hơn. Do đó, với hai nhánh có span \(S_1\), \(S_2\) và phần kết hợp có span \(S_c\):

\[
S(n)=\max(S_1(n),S_2(n))+S_c(n).
\]

Công thức trên giả định phần kết hợp bắt đầu sau khi cả hai nhánh hoàn tất. Nếu các thao tác kết hợp có thể chồng lấp với một phần công việc khác, cần mô hình hóa đúng các cạnh phụ thuộc trong DAG thay vì áp dụng máy móc công thức.

### 2.3. Song song tính và thời gian trên \(P\) bộ xử lý

Tỷ số

\[
\mathcal{P}(n)=\frac{W(n)}{S(n)}
\]

được gọi là **mức độ song song** (*parallelism*) của thuật toán. Nó cho biết mức song song trung bình mà DAG có thể khai thác. Nếu \(W/S\) nhỏ, đường găng dài so với tổng công việc và việc tăng số bộ xử lý sẽ nhanh chóng không còn giúp ích nhiều.

Với \(P\) bộ xử lý giống nhau, thời gian chạy \(T_P(n)\) luôn thỏa hai cận dưới:

\[
T_P(n)\geq \max\left(\frac{W(n)}{P},S(n)\right).
\]

- \(W/P\) là cận dưới do tổng công việc phải được chia cho \(P\) bộ xử lý.
- \(S\) là cận dưới do các phụ thuộc trên đường găng không thể chạy đồng thời.

Trong mô hình lập lịch tham lam lý tưởng, định lý Brent cho một cận trên dạng:

\[
T_P(n)\leq \frac{W(n)}{P}+O(S(n)).
\]

Vì vậy, biểu thức \(W/P+S\) thường được dùng để ước lượng thời gian song song trong mô hình này. Đây là mô hình lý tưởng: chi phí tạo tác vụ, đồng bộ, truyền dữ liệu và tranh chấp bộ nhớ chưa được tính vào \(W\) hoặc \(S\), trừ khi ta chủ động đưa chúng vào DAG.

Nếu thời gian tuần tự xấp xỉ \(W\), tốc độ tăng tốc lý tưởng không thể vượt quá:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}\leq \min\left(P,\frac{W}{S}\right).
\]

Điều này cho thấy số bộ xử lý hữu ích bị giới hạn bởi mức độ song song của thuật toán. Có thêm bộ xử lý không làm biến mất đường găng.

## 3. Ví dụ: tính tổng bằng phép rút gọn song song

Cho mảng \(A[0\ldots n-1]\), cần tính:

\[
\operatorname{sum}(A)=\sum_{i=0}^{n-1}A[i].
\]

### 3.1. Cộng tuần tự

Một cách làm là cộng lần lượt từng phần tử vào biến tích lũy:

~~~text
total = 0
for i = 0 .. n-1:
    total = total + A[i]
return total
~~~

Thuật toán thực hiện \(n\) phép đọc và khoảng \(n\) thao tác cập nhật, nên \(W(n)=\Theta(n)\). Mỗi phép cộng phụ thuộc vào kết quả phép cộng trước, do đó \(S(n)=\Theta(n)\). Mức độ song song chỉ là \(\Theta(1)\): viết lại vòng lặp thành nhiều tác vụ mà vẫn dùng một biến tích lũy chung không tạo ra các phép cộng độc lập.

### 3.2. Cây rút gọn cân bằng

Với phép cộng có tính kết hợp, có thể ghép các phần tử thành từng cặp, cộng mỗi cặp đồng thời, rồi tiếp tục rút gọn các kết quả theo từng tầng:

~~~text
function parallel_sum(A):
    while length(A) > 1:
        B = new array of size ceil(length(A) / 2)
        parallel for j = 0 .. length(B)-1:
            left = A[2*j]
            if 2*j + 1 < length(A):
                B[j] = left + A[2*j + 1]
            else:
                B[j] = left
        A = B
    return A[0]
~~~

Nếu \(n\) là lũy thừa của hai, tầng đầu có \(n/2\) phép cộng, tầng kế tiếp có \(n/4\), rồi \(n/8\), cho đến phép cộng cuối cùng. Tổng số phép cộng là:

\[
W(n)=\frac n2+\frac n4+\cdots+1=n-1=\Theta(n).
\]

Mỗi tầng chỉ cần một bước phụ thuộc và số tầng là \(\log_2 n\), vì vậy:

\[
S(n)=\Theta(\log n),\qquad
\mathcal{P}(n)=\Theta\left(\frac{n}{\log n}\right).
\]

Thuật toán giữ nguyên bậc công việc của cách tuần tự nhưng rút ngắn đường găng từ tuyến tính xuống logarit. Với \(P\) bộ xử lý, cận thời gian lý tưởng là:

\[
T_P(n)=O\left(\frac nP+\log n\right).
\]

Khi \(P\) đủ lớn để \(n/P\) nhỏ hơn hoặc cùng bậc với \(\log n\), đường găng trở thành giới hạn chính.

**Lưu ý về tính đúng đắn số học:** phép rút gọn cây thay đổi thứ tự cộng. Với số nguyên không tràn và phép cộng kết hợp, kết quả không đổi. Với số thực dấu phẩy động, phép cộng không hoàn toàn kết hợp do làm tròn; kết quả có thể khác cách cộng tuần tự ở vài bit cuối. Nếu cần kết quả tái lập, phải quy định cấu trúc rút gọn và chính sách xử lý sai số. Cũng cần kiểm tra kiểu số nguyên có đủ miền giá trị để tránh tràn.

## 4. Ví dụ: quét tiền tố (prefix scan)

Phép **quét tiền tố** (*prefix scan*) tính kết quả tích lũy của mọi đoạn bắt đầu từ đầu mảng. Scan tổng quát dùng một phép toán kết hợp \(\oplus\). Với mảng \(A\), dạng inclusive scan tại vị trí \(i\) là:

\[
P[i]=A[0]\oplus A[1]\oplus\cdots\oplus A[i].
\]

Dạng exclusive scan loại phần tử hiện tại:

\[
E[i]=e\oplus A[0]\oplus A[1]\oplus\cdots\oplus A[i-1],
\]

trong đó \(e\) là phần tử đơn vị của phép toán, thỏa \(e\oplus x=x\oplus e=x\). Với phép cộng, \(e=0\).

Ví dụ, với:

~~~text
A = [3, 1, 7, 0, 4, 1, 6, 3]
~~~

exclusive scan cho kết quả:

~~~text
E = [0, 3, 4, 11, 11, 15, 16, 22]
~~~

và inclusive scan cho kết quả:

~~~text
P = [3, 4, 11, 11, 15, 16, 22, 25]
~~~

### 4.1. Vì sao scan khó hơn một phép tổng?

Phép tổng chỉ cần một kết quả cuối cùng. Scan phải tạo ra kết quả cho mọi vị trí, trong khi kết quả ở vị trí sau phụ thuộc vào tổng hợp của các phần tử đứng trước. Nếu tính từng vị trí bằng một vòng lặp cộng dồn độc lập, công việc có thể lên tới \(\Theta(n^2)\). Nếu tính lần lượt một tổng tiền tố rồi ghi lại kết quả, công việc là \(\Theta(n)\) nhưng span vẫn là \(\Theta(n)\).

Để giảm span, có thể dùng cấu trúc cây. Một thuật toán scan hiệu quả về công việc thường được gọi là **Blelloch scan**; nó gồm hai pha:

1. **Up-sweep (tích lũy lên):** xây cây nhị phân trên các phần tử. Ở mỗi nút trong, lưu kết quả kết hợp của hai cây con. Sau pha này, gốc chứa kết quả của toàn mảng.
2. **Down-sweep (phân phối xuống):** đặt giá trị đơn vị \(e\) tại gốc, rồi truyền các tiền tố xuống hai nhánh. Nhánh trái nhận tiền tố của cha; nhánh phải nhận tiền tố của cha kết hợp với tổng của nhánh trái. Khi đến lá, mỗi lá chứa exclusive prefix tương ứng.

Nếu độ dài không phải lũy thừa của hai, có thể đệm các vị trí còn thiếu bằng phần tử đơn vị \(e\), hoặc xử lý cây không đầy đủ. Sau khi có exclusive scan, inclusive scan được tính bằng cách kết hợp mỗi kết quả với phần tử đầu vào tương ứng.

Mỗi pha có số nút được xử lý tổng cộng tuyến tính theo \(n\), và đường đi qua cây có độ dài logarit. Do đó:

\[
W(n)=\Theta(n),\qquad S(n)=\Theta(\log n).
\]

Đây là scan **hiệu quả về công việc**: tổng số thao tác cùng bậc với một thuật toán tuần tự tuyến tính, trong khi độ sâu giảm còn logarit.

### 4.2. So sánh với scan Hillis–Steele

Một cách scan song song khác là Hillis–Steele. Ở vòng \(d\), mỗi vị trí \(i\geq 2^d\) kết hợp giá trị hiện tại với giá trị cách nó \(2^d\) vị trí về trước. Sau \(\lceil\log_2 n\rceil\) vòng, mọi vị trí có đủ tiền tố.

Các vị trí trong cùng một vòng có thể cập nhật đồng thời nếu đọc từ mảng của vòng trước. Tuy nhiên, mỗi vòng có thể thực hiện \(\Theta(n)\) phép kết hợp, nên:

\[
W(n)=\Theta(n\log n),\qquad S(n)=\Theta(\log n).
\]

Hillis–Steele có cấu trúc dễ hiểu và độ sâu logarit, nhưng dùng nhiều công việc hơn Blelloch scan. So sánh này nhắc rằng **span thấp không tự động đồng nghĩa với thuật toán hiệu quả**: cần xem đồng thời cả \(W\) và \(S\).

### 4.3. Scan được dùng ở đâu?

Scan là một khối xây dựng quan trọng trong nhiều thuật toán:

- **Cấp phát vị trí:** scan số lượng phần tử cần ghi của từng nhóm để xác định offset bắt đầu của nhóm trong vùng kết quả.
- **Lọc song song (compaction):** tạo mảng cờ 0/1 cho phần tử cần giữ; exclusive scan các cờ cho biết vị trí đích của từng phần tử được giữ.
- **Histogram và xử lý luồng:** chuyển số lượng theo nhóm thành các mốc tích lũy để phân phối dữ liệu.
- **Cấu trúc dữ liệu thưa:** tạo chỉ số bắt đầu của từng hàng trong biểu diễn CSR từ số phần tử của mỗi hàng.

Scan tổng quát yêu cầu phép toán kết hợp. Nếu không có tính kết hợp, việc thay đổi cách nhóm các phép toán có thể làm thay đổi kết quả và thuật toán cây không còn tương đương với phép tính tuần tự ban đầu.

## 5. Phân tích công việc–độ sâu cho chia để trị

Chia để trị phân tách bài toán thành các bài toán con, giải chúng rồi kết hợp kết quả. Khi các bài toán con độc lập, chúng có thể chạy đồng thời. Điểm quan trọng là phải viết riêng công thức cho công việc và span.

Giả sử bài toán kích thước \(n\) được chia thành \(k\) bài toán con có kích thước \(n_1,\ldots,n_k\). Nếu các lời gọi đệ quy chạy song song, ta có dạng tổng quát:

\[
W(n)=\sum_{i=1}^{k}W(n_i)+W_{\text{combine}}(n),
\]

\[
S(n)=\max_{1\leq i\leq k}S(n_i)+S_{\text{combine}}(n).
\]

Ở đây \(W_{\text{combine}}\) đếm tất cả thao tác kết hợp, còn \(S_{\text{combine}}\) đo đường phụ thuộc dài nhất trong phần kết hợp. Nếu các lời gọi đệ quy chạy tuần tự, span của chúng phải được cộng thay vì lấy cực đại.

### 5.1. Tổng bằng đệ quy chia đôi

Chia mảng thành hai nửa, tính tổng mỗi nửa đồng thời rồi cộng hai kết quả:

\[
W(n)=2W(n/2)+\Theta(1),
\]

\[
S(n)=S(n/2)+\Theta(1).
\]

Theo định lý Master hoặc khai triển đệ quy, công việc là \(\Theta(n)\), còn span là \(\Theta(\log n)\). Đây chính là cấu trúc cây rút gọn đã dùng ở ví dụ tổng.

### 5.2. Merge sort với phần trộn tuần tự

Merge sort chia mảng thành hai nửa, sắp xếp hai nửa rồi trộn chúng thành một mảng có thứ tự. Hai lời gọi sắp xếp có thể chạy đồng thời. Nếu thao tác trộn hai mảng đã sắp xếp vẫn chạy tuần tự, ta có:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n),
\]

\[
S(n)=S(n/2)+\Theta(n)=\Theta(n).
\]

Mặc dù hai nửa được sắp xếp song song, mỗi tầng vẫn phải chờ phần trộn tuyến tính hoàn tất. Đường găng vì thế vẫn có bậc tuyến tính. Mức độ song song chỉ là \(\Theta(\log n)\).

### 5.3. Merge sort với phần trộn song song

Có thể thay phần trộn tuần tự bằng thuật toán trộn song song. Một cách tiếp cận là chọn phần tử giữa của một mảng, tìm vị trí tương ứng trong mảng còn lại bằng tìm kiếm nhị phân, rồi chia phần còn lại thành hai vùng có thể trộn độc lập. Cách chia này tạo ra các bài toán con nhỏ hơn và giới hạn span của thao tác trộn ở mức logarit, với tổng công việc tuyến tính.

Khi phần trộn có \(W_{\text{merge}}(n)=\Theta(n)\) và \(S_{\text{merge}}(n)=\Theta(\log n)\), các công thức trở thành:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n),
\]

\[
S(n)=S(n/2)+\Theta(\log n)=\Theta(\log^2 n).
\]

Như vậy, công việc tổng thể vẫn là \(\Theta(n\log n)\), nhưng span giảm từ \(\Theta(n)\) xuống \(\Theta(\log^2 n)\). Mức độ song song tăng lên khoảng \(\Theta(n/\log n)\). Đây là ví dụ cho thấy tối ưu hóa phần kết hợp có thể quyết định khả năng mở rộng của toàn bộ thuật toán chia để trị.

### 5.4. Đặt các thuật toán cạnh nhau

Bảng sau giả định phép toán đơn vị, cấu trúc cây cân bằng và các lời gọi độc lập được phép chạy đồng thời.

| Thuật toán | Công việc \(W(n)\) | Span \(S(n)\) | Mức độ song song \(W/S\) |
|---|---:|---:|---:|
| Cộng tuần tự | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(1)\) |
| Tổng bằng cây rút gọn | \(\Theta(n)\) | \(\Theta(\log n)\) | \(\Theta(n/\log n)\) |
| Blelloch scan | \(\Theta(n)\) | \(\Theta(\log n)\) | \(\Theta(n/\log n)\) |
| Hillis–Steele scan | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | \(\Theta(n)\) |
| Merge sort, trộn tuần tự | \(\Theta(n\log n)\) | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Merge sort, trộn song song | \(\Theta(n\log n)\) | \(\Theta(\log^2 n)\) | \(\Theta(n/\log n)\) |

Các bậc trong bảng là kết quả của mô hình lý tưởng. Hằng số, kích thước tác vụ và chi phí di chuyển dữ liệu có thể khiến thứ tự hiệu năng thực tế khác đi ở đầu vào nhỏ.

## 6. Quy trình phân tích một thuật toán song song

Khi gặp một thuật toán mới, có thể tiến hành theo trình tự sau:

1. **Xác định đầu vào và thao tác nguyên thủy.** Nêu rõ \(n\) đo đại lượng nào, một thao tác được tính là gì và giả định chi phí của thao tác.
2. **Lập quan hệ phụ thuộc.** Xác định thao tác nào có thể chạy đồng thời và thao tác nào phải chờ kết quả trước. Có thể vẽ DAG cho ví dụ nhỏ.
3. **Tính công việc.** Cộng số thao tác trên tất cả nhánh, vòng lặp và phần kết hợp để tìm \(W(n)\).
4. **Tính span.** Tìm đường phụ thuộc dài nhất. Với các nhánh độc lập chạy song song, lấy nhánh có span lớn nhất rồi cộng span của phần phải chờ sau đó.
5. **Giải các truy hồi riêng.** Không dùng một truy hồi duy nhất cho cả \(W\) và \(S\), vì phép cộng nhánh và phép lấy cực đại nhánh khác nhau.
6. **Tính mức độ song song và cận thời gian.** Dùng \(W/S\) để ước lượng khả năng khai thác song song, rồi dùng \(\max(W/P,S)\) làm cận dưới cho \(P\) bộ xử lý.
7. **Đối chiếu chi phí thực tế.** Xem xét đồng bộ, lập lịch, truyền dữ liệu, băng thông bộ nhớ và mất cân bằng tải trước khi kết luận về hiệu năng trên phần cứng cụ thể.

## 7. Những lỗi phân tích thường gặp

- **Cộng span của các nhánh chạy độc lập:** điều này giả định các nhánh phải chạy nối tiếp. Nếu chúng thực sự độc lập và được lập lịch đồng thời, span lấy cực đại của các nhánh.
- **Lấy cực đại công việc của các nhánh:** tổng công việc vẫn phải cộng tất cả nhánh, kể cả khi chúng chạy cùng lúc.
- **Đếm vòng lặp là song song chỉ vì các vòng lặp có cùng dạng:** cần kiểm tra mỗi vòng có đọc hoặc ghi dữ liệu phụ thuộc vào vòng khác hay không.
- **Chỉ báo cáo span:** Hillis–Steele scan có span logarit nhưng công việc \(\Theta(n\log n)\); phải đánh giá cả hai đại lượng.
- **Bỏ qua phép kết hợp:** một thuật toán chia để trị có thể có các lời gọi con rất song song nhưng phần kết hợp tuần tự dài, khiến span toàn thuật toán lớn.
- **Giả định mọi phép toán đều kết hợp:** scan và reduction dạng cây thường yêu cầu phép toán kết hợp; thay đổi thứ tự nhóm có thể làm thay đổi kết quả số học hoặc vi phạm ngữ nghĩa.

## 8. Giới hạn của mô hình và quyết định triển khai

Mô hình công việc–độ sâu giúp tách giới hạn do lượng tính toán khỏi giới hạn do phụ thuộc dữ liệu. Tuy nhiên, nó thường giả định thao tác có chi phí đơn vị, bộ xử lý có năng lực tương đương và việc chuyển dữ liệu không tốn thời gian. Máy thật còn có chi phí tạo và phân phối tác vụ, đồng bộ giữa các tầng, truy cập bộ nhớ, truyền dữ liệu giữa lõi và tranh chấp băng thông.

Với tác vụ quá nhỏ, chi phí lập lịch có thể lớn hơn phần tính toán. Với scan hoặc reduction trên mảng lớn, băng thông bộ nhớ có thể trở thành giới hạn trước khi đạt cận \(W/P+O(S)\). Với chia để trị không cân bằng, một nhánh đệ quy dài có thể chi phối span dù các nhánh còn lại đã hoàn thành sớm.

Do đó, phân tích \(W\) và \(S\) nên được dùng để sàng lọc cấu trúc thuật toán và đặt kỳ vọng về tốc độ tăng tốc. Khi triển khai, cần đo trên kích thước đầu vào đại diện, kiểm tra số tác vụ trên mỗi bộ xử lý, quan sát thời gian chờ đồng bộ và xác định liệu chương trình bị giới hạn bởi tính toán hay bởi bộ nhớ.

## 9. Kết luận

Công việc \(W\) đo tổng lượng tính toán; độ sâu \(S\) đo chuỗi phụ thuộc dài nhất. Tổng song song và Blelloch scan cho thấy có thể giữ công việc tuyến tính trong khi giảm span xuống logarit. Phân tích chia để trị cho thấy các lời gọi con độc lập chỉ tạo ra lợi ích lớn khi phần kết hợp cũng có span thấp. Khi đánh giá một thuật toán song song, cần trình bày cả \(W(n)\), \(S(n)\), mức độ song song \(W/S\), rồi mới suy ra cận thời gian với số bộ xử lý \(P\).
