# Đếm thông tin và giới hạn của một phép truy vấn

Nhiều thuật toán giải quyết bài toán bằng cách đặt câu hỏi về dữ liệu: so sánh hai khóa, kiểm tra một phần tử có thuộc tập hay không, đọc một ô của ma trận, hoặc hỏi một truy vấn có một số câu trả lời hữu hạn. Mỗi câu trả lời loại bỏ một phần các khả năng còn lại. Muốn biết thuật toán cần ít nhất bao nhiêu truy vấn, ta có thể đếm lượng thông tin mà mỗi truy vấn cung cấp.

Ý tưởng cốt lõi là: nếu bài toán có \(M\) trường hợp cần phân biệt, thuật toán phải tạo ra ít nhất \(M\) kết quả phân biệt. Một truy vấn có tối đa \(b\) câu trả lời chỉ có thể tạo tối đa \(b\) nhánh. Sau \(q\) truy vấn, cây quyết định có nhiều nhất \(b^q\) lá. Vì vậy:

\[
b^q\geq M
\quad\Longrightarrow\quad
\boxed{q\geq\lceil\log_b M\rceil}
\]

Đây là cận dưới thông tin (*information-theoretic lower bound*). Nó áp dụng cho mô hình truy vấn đã xác định và cho biết lượng câu hỏi tối thiểu cần có để phân biệt các khả năng. Tuy nhiên, cận này có thể chưa chặt nếu thuật toán không được phép đặt mọi loại câu hỏi hoặc không thể chia tập khả năng thành các nhóm cân bằng.

## 1. Mô hình bài toán truy vấn

Một bài toán truy vấn có thể mô tả bằng ba thành phần:

- **Không gian trường hợp:** tập \(\mathcal{I}\) gồm các đầu vào hoặc trạng thái có thể xảy ra.
- **Kết quả cần xác định:** thuật toán phải phân biệt hoặc trả lời đúng một kết quả tương ứng với đầu vào.
- **Phép truy vấn:** một câu hỏi được phép đặt về đầu vào và tập các câu trả lời có thể nhận.

Ví dụ:

| Bài toán | Một truy vấn | Các câu trả lời có thể |
|---|---|---|
| Đoán số trong \(1,\ldots,N\) | “Số cần tìm có lớn hơn \(m\) không?” | Có / Không |
| Tìm kiếm nhị phân | So sánh khóa cần tìm với phần tử giữa | Nhỏ hơn / Bằng / Lớn hơn |
| Sắp xếp bằng so sánh | So sánh hai khóa | \(x<y\) / \(x>y\) nếu các khóa phân biệt |
| Kiểm tra thành viên | “Phần tử \(x\) có trong tập không?” | Có / Không |
| Đọc một ô dữ liệu | Truy vấn giá trị tại địa chỉ đã chọn | Các giá trị thuộc miền dữ liệu |

Số truy vấn là thước đo chi phí trong mô hình này. Khi chuyển sang phân tích thời gian thực tế, cần tính thêm chi phí tạo truy vấn, xử lý câu trả lời, truy cập bộ nhớ và các thao tác khác.

## 2. Cây quyết định

Một thuật toán thích nghi có thể chọn câu hỏi tiếp theo dựa trên các câu trả lời trước đó. Ta mô tả quá trình này bằng **cây quyết định** (*decision tree*):

- Mỗi nút trong biểu diễn một truy vấn.
- Mỗi cạnh đi ra biểu diễn một câu trả lời có thể.
- Mỗi lá biểu diễn kết quả mà thuật toán kết luận.
- Đường đi từ gốc đến lá là chuỗi truy vấn và câu trả lời trong một lần chạy.

Ví dụ, để đoán một số trong \(1,\ldots,8\), thuật toán có thể hỏi số cần tìm có lớn hơn 4 không. Nếu có, chỉ còn các số 5 đến 8; nếu không, chỉ còn các số 1 đến 4. Sau đó, thuật toán tiếp tục hỏi ở giữa khoảng còn lại.

Một cây nhị phân có thể có tối đa:

- 1 lá ở độ sâu 0.
- 2 lá ở độ sâu 1.
- 4 lá ở độ sâu 2.
- 8 lá ở độ sâu 3.

Tổng quát, cây có nhánh tối đa \(b\) và chiều cao \(q\) có nhiều nhất \(b^q\) lá nếu mọi đường đi có không quá \(q\) truy vấn.

Nếu hai đầu vào khác nhau cần hai kết quả khác nhau, chúng không thể kết thúc ở cùng một lá. Do đó, số lá cần có ít nhất bằng số trường hợp phải phân biệt.

## 3. Chứng minh cận dưới theo số nhánh

Giả sử:

- Có \(M\) trường hợp cần phân biệt.
- Mỗi truy vấn có không quá \(b\) câu trả lời.
- Thuật toán phải luôn trả kết quả chính xác.
- Số truy vấn trong trường hợp xấu nhất không vượt quá \(q\).

Cây quyết định có chiều cao tối đa \(q\), nên có nhiều nhất \(b^q\) lá. Mỗi trường hợp cần một lá riêng, vì vậy:

\[
M\leq b^q
\]

Lấy logarit cơ số \(b\):

\[
\log_b M\leq q
\]

Do số truy vấn là số nguyên:

\[
\boxed{q\geq\lceil\log_b M\rceil}
\]

Cận này không phụ thuộc cách thuật toán chọn câu hỏi. Nó đúng cho cả thuật toán không thích nghi và thuật toán thích nghi, miễn mỗi truy vấn có không quá \(b\) câu trả lời và thuật toán phải phân biệt chính xác mọi trường hợp.

### Cách hiểu bằng số bit

Một truy vấn nhị phân có tối đa hai câu trả lời, nên cung cấp không quá:

\[
\log_2 2=1
\]

bit thông tin trong trường hợp tốt nhất.

Một truy vấn có tối đa 8 câu trả lời cung cấp không quá:

\[
\log_2 8=3
\]

bit.

Để phân biệt \(M\) khả năng, cần ít nhất \(\log_2 M\) bit. Nếu mỗi truy vấn chỉ cung cấp tối đa \(\log_2 b\) bit, số truy vấn phải ít nhất là:

\[
q\geq\frac{\log_2 M}{\log_2 b}
=\log_b M
\]

Đây là cùng một lập luận dưới cách diễn giải thông tin.

## 4. Ví dụ: đoán một số trong khoảng 1 đến N

Giả sử một số nguyên \(x\) được chọn từ:

\[
x\in\{1,2,\ldots,N\}
\]

Ta được hỏi các câu hỏi có/không và phải xác định chính xác \(x\).

Có \(M=N\) khả năng. Mỗi truy vấn có hai câu trả lời, nên \(b=2\). Cận dưới số truy vấn trong trường hợp xấu nhất là:

\[
\boxed{q\geq\lceil\log_2 N\rceil}
\]

Ta có thể đạt cận này bằng cách hỏi về ngưỡng giữa khoảng:

1. Hỏi \(x\leq m\) hay không.
2. Giữ lại nửa khoảng phù hợp.
3. Lặp lại với khoảng nhỏ hơn.

Mỗi câu hỏi chia tập ứng viên thành hai phần có kích thước gần bằng nhau. Sau \(q\) câu hỏi, số ứng viên còn lại không vượt quá khoảng \(N/2^q\). Khi \(q=\lceil\log_2 N\rceil\), chỉ còn một ứng viên.

Ví dụ \(N=13\):

\[
\lceil\log_2 13\rceil=4
\]

Một chiến lược chia đôi có thể xác định số cần tìm trong tối đa 4 câu hỏi có/không.

Ở đây, cận dưới và thuật toán đạt cận có cùng bậc, nên số truy vấn tối ưu trong trường hợp xấu nhất là:

\[
\Theta(\log N)
\]

## 5. Ví dụ: tìm kiếm trong mảng đã sắp xếp

Cho mảng tăng dần gồm \(n\) khóa phân biệt:

\[
A[1]<A[2]<\cdots<A[n]
\]

Ta cần xác định vị trí của khóa \(x\), hoặc kết luận \(x\) không có trong mảng.

Nếu \(x\) không có trong mảng, nó có thể nằm ở một trong \(n+1\) khoảng:

\[
(-\infty,A[1]),\ 
(A[1],A[2]),\ldots,
(A[n-1],A[n]),\
(A[n],+\infty)
\]

Đó là \(n+1\) kết quả chèn khác nhau. Một thuật toán tìm kiếm chính xác phải phân biệt được tất cả các khoảng này.

Khi \(x\) không bằng phần tử nào, một phép so sánh với phần tử mảng chỉ có hai khả năng: \(x\) nhỏ hơn hoặc lớn hơn phần tử được so sánh. Vì vậy, cây quyết định cho các trường hợp không tìm thấy là cây nhị phân có ít nhất \(n+1\) lá.

Suy ra:

\[
\boxed{q\geq\lceil\log_2(n+1)\rceil}
\]

Do đó, mọi thuật toán tìm kiếm bằng so sánh trên mảng đã sắp xếp đều cần:

\[
\Omega(\log n)
\]

phép so sánh trong trường hợp xấu nhất nếu phải xác định cả vị trí chèn khi không tìm thấy.

Tìm kiếm nhị phân đạt cận này về bậc tiệm cận, nên là tối ưu theo số phép so sánh trong mô hình đó.

### Vì sao chỉ đếm số kết quả đôi khi chưa đủ?

Nếu tính cả trường hợp tìm thấy một khóa, có \(n\) kết quả thành công và \(n+1\) khoảng không thành công. Một phép so sánh ba ngả có thể trả lời nhỏ hơn, bằng hoặc lớn hơn, nên lập luận đơn giản \(3^q\geq2n+1\) chỉ cho cận:

\[
q\geq\log_3(2n+1)
\]

Cận này vẫn là \(\Omega(\log n)\), nhưng yếu hơn cận từ các khoảng không thành công. Khi xây dựng cận dưới, cần tận dụng cấu trúc của câu trả lời và tập trường hợp mà thuật toán buộc phải phân biệt, không chỉ đếm tổng số kết quả một cách máy móc.

## 6. Ví dụ kinh điển: cận dưới sắp xếp bằng so sánh

Xét bài toán sắp xếp \(n\) khóa phân biệt chỉ bằng cách so sánh từng cặp khóa.

Có:

\[
n!
\]

hoán vị đầu vào khác nhau. Để sắp xếp đúng, thuật toán phải phân biệt được mọi thứ tự đầu vào, vì mỗi hoán vị có thể dẫn đến một thứ tự kết quả tương ứng.

Trong mô hình so sánh với khóa phân biệt, mỗi phép so sánh có hai kết quả:

\[
x<y
\quad\text{hoặc}\quad
x>y
\]

Cây quyết định là cây nhị phân. Nếu số phép so sánh trong trường hợp xấu nhất là \(q\), cây có nhiều nhất \(2^q\) lá. Vì cần ít nhất \(n!\) lá:

\[
2^q\geq n!
\]

Suy ra:

\[
\boxed{q\geq\lceil\log_2(n!)\rceil}
\]

Dùng công thức Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Lấy logarit cơ số 2:

\[
\log_2(n!)
=n\log_2 n-(\log_2 e)n+O(\log n)
\]

Do đó:

\[
\boxed{q=\Omega(n\log n)}
\]

Cận dưới này áp dụng cho mọi thuật toán sắp xếp dựa trên so sánh, bất kể thuật toán chọn cặp khóa nào để so sánh tiếp theo.

Merge Sort và Heap Sort có thời gian \(O(n\log n)\), nên đạt tối ưu tiệm cận trong mô hình so sánh.

### Giới hạn của kết luận

Cận dưới \(\Omega(n\log n)\) không áp dụng cho mọi thuật toán sắp xếp trong mọi mô hình. Counting Sort hoặc Radix Sort khai thác miền khóa có cấu trúc và không chỉ dựa vào so sánh từng cặp. Chúng có thể đạt thời gian tuyến tính theo số phần tử và kích thước miền khóa hoặc số chữ số.

Một cận dưới luôn gắn với mô hình tính toán và loại truy vấn đã giả định.

## 7. Cận dưới theo kỳ vọng và entropy

Cận đếm lá trước đó tập trung vào số truy vấn lớn nhất trên một đường đi. Nếu các trường hợp không đồng xác suất và ta quan tâm số truy vấn trung bình, có thể dùng entropy.

Giả sử kết quả cần xác định là biến ngẫu nhiên \(X\) nhận các giá trị \(x_1,\ldots,x_M\) với xác suất \(p_1,\ldots,p_M\). Entropy của \(X\) là:

\[
H(X)=-\sum_{i=1}^{M}p_i\log_2 p_i
\]

Entropy đo lượng thông tin trung bình cần để xác định \(X\).

Nếu mỗi truy vấn có tối đa \(b\) câu trả lời, một truy vấn cung cấp không quá \(\log_2 b\) bit. Với một cây quyết định chính xác, số truy vấn kỳ vọng \(Q\) phải thỏa:

\[
\boxed{\mathbb{E}[Q]\geq\frac{H(X)}{\log_2 b}}
\]

Lý do là chuỗi câu trả lời kết thúc tại một lá tạo thành mã tiền tố: không chuỗi nào là tiền tố của chuỗi khác, vì khi đã đến lá thì thuật toán dừng. Với cây có tối đa \(b\) nhánh tại mỗi nút, độ dài trung bình của mã không thể nhỏ hơn entropy tính theo cơ số \(b\), tức \(H(X)/\log_2 b\) truy vấn.

Đặc biệt, nếu \(X\) phân bố đều trên \(M\) trường hợp:

\[
H(X)=\log_2 M
\]

nên:

\[
\mathbb{E}[Q]\geq\log_b M
\]

Cận entropy hữu ích khi một số kết quả xảy ra thường xuyên hơn kết quả khác. Nó cho phép đánh giá chi phí trung bình theo phân phối đầu vào, trong khi cận theo số lá tập trung vào trường hợp xấu nhất.

### Vì sao entropy của câu trả lời quan trọng?

Một truy vấn nhị phân không nhất thiết cung cấp đúng một bit thông tin trong mọi tình huống. Nếu câu trả lời “Có” xảy ra với xác suất 0,99 và “Không” với xác suất 0,01, entropy của câu trả lời là:

\[
H(0.99,0.01)
=-0.99\log_2 0.99-0.01\log_2 0.01
\]

Giá trị này nhỏ hơn 1 bit. Vì vậy, số nhánh tối đa cho cận worst-case, còn entropy mô tả lượng thông tin trung bình theo xác suất thực tế.

## 8. Truy vấn thích nghi và thông tin có điều kiện

Trong thuật toán thích nghi, truy vấn tiếp theo phụ thuộc câu trả lời trước. Sau mỗi câu hỏi, phân phối của các trường hợp còn lại thay đổi.

Gọi \(R_i\) là câu trả lời ở truy vấn thứ \(i\), và \(R_1,\ldots,R_{i-1}\) là lịch sử trước đó. Lượng thông tin mới do truy vấn thứ \(i\) cung cấp được mô tả bằng entropy có điều kiện:

\[
H(R_i\mid R_1,\ldots,R_{i-1})
\]

Theo quy tắc chuỗi của entropy:

\[
H(R_1,\ldots,R_q)
=\sum_{i=1}^{q}
H(R_i\mid R_1,\ldots,R_{i-1})
\]

Mỗi câu trả lời có không quá \(b\) giá trị, nên mỗi số hạng không vượt quá \(\log_2 b\). Nếu chuỗi câu trả lời xác định chính xác kết quả cần tìm, tổng thông tin phải đủ để phân biệt kết quả.

Điều này giải thích vì sao cận thông tin vẫn áp dụng cho cây quyết định thích nghi. Thuật toán có thể thay đổi câu hỏi theo lịch sử, nhưng mỗi câu trả lời vẫn chỉ có một lượng thông tin tối đa bị giới hạn bởi số nhánh.

## 9. Vì sao cận thông tin có thể chưa chặt?

Cận:

\[
q\geq\log_b M
\]

chỉ dựa trên số khả năng và số câu trả lời tối đa của một truy vấn. Nó không nói rằng thuật toán có thể chia các khả năng thành những nhóm cân bằng.

### Ví dụ: tìm một phần tử bằng truy vấn bằng nhau

Có \(N\) phần tử ứng viên và chắc chắn đúng một phần tử là mục tiêu. Mỗi truy vấn chỉ được hỏi:

> “Mục tiêu có phải phần tử \(i\) không?”

Mỗi truy vấn có hai câu trả lời:

- Có: đã tìm thấy.
- Không: loại phần tử \(i\).

Cận thông tin chỉ cho:

\[
q\geq\lceil\log_2 N\rceil
\]

Nhưng loại truy vấn bị hạn chế: câu trả lời “Có” chỉ xác nhận một ứng viên, còn “Không” chỉ loại một ứng viên. Nếu liên tục nhận “Không”, sau \(N-1\) truy vấn ta mới có thể suy ra phần tử cuối cùng là mục tiêu.

Vì vậy, số truy vấn worst-case của chiến lược tốt nhất trong mô hình này là \(N-1\), có bậc \(\Theta(N)\), lớn hơn nhiều so với \(\Theta(\log N)\).

Ngược lại, nếu được phép hỏi “mục tiêu nằm trong nửa đầu hay nửa sau?”, ta có thể chia tập ứng viên gần bằng nhau và tìm trong \(O(\log N)\) truy vấn.

Số nhánh không quyết định hoàn toàn sức mạnh của một truy vấn. Cần xem những cách phân hoạch nào thực sự được phép.

## 10. Cận dưới bằng lập luận đối kháng

Khi cận đếm thông tin quá yếu, có thể dùng đối kháng (*adversary argument*). Ta tưởng tượng câu trả lời của đối thủ luôn giữ lại nhiều khả năng nhất có thể, miễn vẫn nhất quán với một đầu vào hợp lệ.

Ví dụ, với truy vấn “mục tiêu có phải phần tử \(i\) không?”, đối thủ trả lời “Không” cho các ứng viên được hỏi đầu tiên. Thuật toán không thể loại phần tử chưa được hỏi.

Một ví dụ khác là tìm phần tử lớn nhất trong \(n\) khóa phân biệt bằng phép so sánh.

Mỗi phần tử trừ phần tử lớn nhất phải thua ít nhất một phép so sánh. Một phép so sánh chỉ có thể làm ít nhất một trong hai phần tử mất tư cách là phần tử lớn nhất. Do có \(n-1\) phần tử phải bị loại khỏi tập ứng viên cực đại, cần ít nhất:

\[
\boxed{n-1\text{ phép so sánh}}
\]

Thuật toán giải đấu hoặc quét tuyến tính đạt đúng \(n-1\) phép so sánh. Vì vậy, cận dưới này chặt.

Đây không phải cận từ số lá của cây quyết định; nó dựa trên lượng bằng chứng cần thiết để loại từng ứng viên.

## 11. Cận worst-case và cận trung bình khác nhau

Cần xác định rõ mục tiêu phân tích:

- **Worst-case:** số truy vấn lớn nhất trên mọi đầu vào hợp lệ.
- **Expected-case:** kỳ vọng số truy vấn theo một phân phối đầu vào hoặc theo ngẫu nhiên của thuật toán.
- **Best-case:** số truy vấn nhỏ nhất trên một đầu vào thuận lợi.

Cận thông tin worst-case dùng số khả năng phải phân biệt và chiều cao cây quyết định. Cận entropy dùng phân phối xác suất và độ dài trung bình của đường đi.

Ví dụ, tìm kiếm tuyến tính trong một mảng không sắp xếp:

- Best-case: mục tiêu ở đầu mảng, chỉ cần 1 lần kiểm tra.
- Worst-case: mục tiêu ở cuối hoặc không tồn tại, cần \(\Theta(n)\) lần kiểm tra.
- Expected-case: nếu mục tiêu phân bố đều trong mảng và chắc chắn tồn tại, số lần kiểm tra trung bình là \((n+1)/2\).

Một cận worst-case không thể thay thế phân tích expected-case. Tương tự, một thuật toán có kỳ vọng nhỏ không bảo đảm số truy vấn nhỏ trên mọi đầu vào.

## 12. Mỗi truy vấn phải có giới hạn thông tin rõ ràng

Cận thông tin chỉ có ý nghĩa khi mô hình truy vấn được xác định.

Cần nêu rõ:

1. Một truy vấn có thể trả về tối đa bao nhiêu kết quả?
2. Các câu trả lời có được mã hóa thành một trong \(b\) giá trị hữu hạn không?
3. Truy vấn có thể được chọn thích nghi theo lịch sử không?
4. Một truy vấn có thể đọc bao nhiêu phần dữ liệu?
5. Thuật toán phải trả lời chính xác hay được phép sai với xác suất nhỏ?
6. Có chi phí khác nhau giữa các loại truy vấn không?

Ví dụ, nếu một truy vấn được phép trả về toàn bộ một số nguyên 1.000 bit, không thể xem nó là một truy vấn nhị phân chỉ vì API có một lời gọi. Lượng thông tin trả về có thể rất lớn.

Ngược lại, nếu mỗi truy vấn chỉ trả về một bit, số lần gọi tối thiểu có thể lớn hơn đáng kể.

Đếm số lần gọi API mà không xác định lượng thông tin mỗi lần trả về có thể tạo ra một cận dưới vô nghĩa.

## 13. Thuật toán ngẫu nhiên và cận truy vấn

Với thuật toán ngẫu nhiên, cần nêu rõ yêu cầu đúng đắn:

- **Las Vegas:** luôn trả lời đúng, nhưng số truy vấn có thể ngẫu nhiên.
- **Monte Carlo:** giới hạn số truy vấn nhưng cho phép xác suất trả lời sai khác 0.

Với thuật toán Las Vegas trên một tập hữu hạn đầu vào, nếu mỗi lần chạy phải kết thúc và trả lời chính xác, cây quyết định ứng với các lựa chọn ngẫu nhiên hợp lệ vẫn phải phân biệt mọi trường hợp. Vì thế, cận worst-case theo số nhánh vẫn có vai trò.

Với thuật toán Monte Carlo, không phải mỗi đầu vào đều cần đi đến một lá riêng biệt trong mọi lần chạy, vì thuật toán được phép sai. Khi đó, cận đếm lá chính xác không thể áp dụng nguyên trạng. Cần thêm giả định về xác suất lỗi và dùng lập luận thông tin phù hợp, chẳng hạn các bất đẳng thức entropy hoặc kỹ thuật Yao cho cận truy vấn ngẫu nhiên.

Không nên áp dụng công thức \(b^q\geq M\) mà bỏ qua việc thuật toán được phép sai.

## 14. Từ cận truy vấn đến cận thời gian

Cận truy vấn là cận dưới cho số lần hỏi trong một mô hình. Để suy ra cận thời gian, cần biết chi phí mỗi truy vấn và các thao tác khác.

Nếu mỗi truy vấn tốn ít nhất \(c>0\) đơn vị thời gian, và thuật toán cần ít nhất \(q\) truy vấn, thì:

\[
T(n)\geq cq
\]

Nếu \(q=\Omega(\log n)\) và \(c=\Omega(1)\), suy ra:

\[
T(n)=\Omega(\log n)
\]

Tuy nhiên, một thuật toán còn có thể phải:

- Đọc hoặc khởi tạo dữ liệu.
- Tính toán trước khi đặt truy vấn.
- Xử lý câu trả lời.
- Cập nhật cấu trúc dữ liệu.
- Xuất kết quả.

Cận truy vấn không tự động tính các chi phí đó. Nó chỉ cho biết số lần hỏi tối thiểu trong mô hình đã định nghĩa.

## 15. Quy trình xây dựng cận dưới bằng đếm thông tin

Khi cần chứng minh một thuật toán phải dùng ít nhất một số truy vấn hoặc phép so sánh, hãy thực hiện:

1. Xác định chính xác những trường hợp đầu vào hoặc kết quả mà thuật toán phải phân biệt.
2. Đếm số trường hợp \(M\), kể cả các vị trí không tìm thấy hoặc các hoán vị khác nhau nếu chúng là kết quả riêng.
3. Xác định số câu trả lời tối đa \(b\) của một truy vấn.
4. Mô hình hóa thuật toán bằng cây quyết định.
5. Chứng minh mỗi trường hợp cần một lá khác nhau.
6. Dùng \(b^q\geq M\) để suy ra \(q\geq\lceil\log_b M\rceil\).
7. Kiểm tra xem các truy vấn có thực sự tạo được những phân hoạch cân bằng hay không.
8. Nếu cận quá yếu, dùng thêm cấu trúc thứ tự, đối kháng, bất biến hoặc số lần một ứng viên phải bị loại.
9. Nếu quan tâm chi phí trung bình, xác định phân phối đầu vào và dùng entropy.
10. Nêu rõ mô hình tính toán, loại truy vấn và yêu cầu đúng đắn.

Một chứng minh cận dưới tốt phải giải thích vì sao thuật toán không thể phân biệt các trường hợp với ít truy vấn hơn, thay vì chỉ nêu công thức logarit.

## 16. Những lỗi thường gặp

**Đếm số đầu vào nhưng quên số kết quả phải phân biệt.** Một bài toán tìm kiếm có thể có cả các trường hợp tìm thấy và các khoảng chèn khi không tìm thấy.

**Giả định mọi truy vấn đều cung cấp đúng \(\log_2 b\) bit.** Đây chỉ là lượng tối đa; phân phối câu trả lời có thể không đều và entropy thực tế thấp hơn.

**Kết luận cận thông tin luôn chặt.** Cận có thể yếu nếu loại truy vấn bị hạn chế và không thể chia tập ứng viên cân bằng.

**Nhầm số nhánh với số khả năng đầu ra.** Cây cần đủ lá cho mọi trường hợp cần phân biệt; một nhánh có thể chứa nhiều trường hợp chưa được tách.

**Bỏ qua mô hình so sánh.** Cận \(\Omega(n\log n)\) cho sắp xếp chỉ áp dụng cho thuật toán dựa trên so sánh khóa phân biệt.

**Dùng cận worst-case để kết luận expected-case.** Cần xác định phân phối hoặc dùng entropy để phân tích đường đi trung bình.

**Bỏ qua truy vấn thích nghi.** Cây quyết định phải cho phép câu hỏi tiếp theo phụ thuộc câu trả lời trước; cận vẫn đúng cho cây thích nghi.

**Áp dụng cận chính xác cho thuật toán có xác suất sai.** Nếu thuật toán được phép sai, cần điều chỉnh lập luận theo xác suất lỗi.

**Suy ra cận thời gian mà quên chi phí truy vấn.** Số truy vấn và thời gian chạy là hai đại lượng khác nhau; cần nêu chi phí mỗi truy vấn.

## 17. Tự kiểm tra

**Câu 1.** Một truy vấn có tối đa \(b\) câu trả lời. Sau \(q\) truy vấn, số kết quả tối đa có thể phân biệt là bao nhiêu?

**Gợi ý:** Không vượt quá \(b^q\), theo số lá tối đa của cây quyết định có chiều cao \(q\).

**Câu 2.** Nếu phải phân biệt \(N\) khả năng bằng truy vấn có/không, cận dưới worst-case là bao nhiêu?

**Gợi ý:** \(q\geq\lceil\log_2 N\rceil\).

**Câu 3.** Vì sao tìm kiếm trong mảng đã sắp xếp có cận dưới \(\Omega(\log n)\) phép so sánh?

**Gợi ý:** Có \(n+1\) khoảng chèn khi khóa không tồn tại; các trường hợp này phải được phân biệt bằng kết quả so sánh nhỏ hơn/lớn hơn.

**Câu 4.** Vì sao mọi thuật toán sắp xếp bằng so sánh cần \(\Omega(n\log n)\) phép so sánh?

**Gợi ý:** Có \(n!\) hoán vị cần phân biệt và mỗi phép so sánh có hai kết quả; do đó \(2^q\geq n!\).

**Câu 5.** Vì sao cận thông tin \(\Omega(\log N)\) có thể quá yếu cho truy vấn “mục tiêu có phải phần tử i không?”?

**Gợi ý:** Mỗi câu trả lời “Không” chỉ loại một ứng viên; loại truy vấn không thể chia tập ứng viên thành hai nửa cân bằng.

**Câu 6.** Entropy khác gì số trường hợp \(M\)?

**Gợi ý:** \(\log_2 M\) tương ứng phân phối đều; entropy dùng xác suất thực tế của từng trường hợp và đo thông tin trung bình.

**Câu 7.** Cận đếm lá có áp dụng nguyên trạng cho thuật toán Monte Carlo được phép sai không?

**Gợi ý:** Không. Vì thuật toán có thể không phân biệt chính xác mọi đầu vào trong mọi lần chạy; cần đưa xác suất lỗi vào lập luận.

**Câu 8.** Muốn suy ra cận thời gian từ cận số truy vấn, cần bổ sung thông tin gì?

**Gợi ý:** Cần biết chi phí mỗi truy vấn và các công việc khác của thuật toán.

