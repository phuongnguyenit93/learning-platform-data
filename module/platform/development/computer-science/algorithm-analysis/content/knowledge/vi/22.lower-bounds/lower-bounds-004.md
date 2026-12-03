# Cây quyết định và số khả năng phải phân biệt

Muốn chứng minh một thuật toán không thể chạy nhanh hơn một mức nào đó, ta cần lập luận về mọi thuật toán trong mô hình đang xét, chứ không chỉ phân tích một cách cài đặt cụ thể. Một kỹ thuật cơ bản là **cây quyết định** (*decision tree*): mỗi nút biểu diễn một phép kiểm tra, mỗi nhánh biểu diễn một kết quả có thể xảy ra và mỗi lá biểu diễn kết luận mà thuật toán có thể đưa ra.

Nếu bài toán có \(M\) kết quả khác nhau mà thuật toán buộc phải phân biệt, cây quyết định phải có ít nhất \(M\) lá. Khi mỗi phép kiểm tra có không quá \(b\) kết quả, cây có chiều cao \(h\) chỉ có thể có tối đa \(b^h\) lá. Vì vậy:

\[
\boxed{h\ge\lceil\log_b M\rceil.}
\]

Đây là cận dưới theo lượng thông tin mà thuật toán phải thu thập. Để dùng đúng kỹ thuật này, cần xác định chính xác mô hình phép kiểm tra, số kết quả cần phân biệt và loại đầu ra mà bài toán yêu cầu.

## 1. Mô hình cây quyết định

Một cây quyết định cho thuật toán có thể được mô tả như sau:

- **Nút trong:** một phép kiểm tra hoặc phép so sánh.
- **Nhánh:** một kết quả có thể xảy ra của phép kiểm tra.
- **Lá:** kết luận hoặc đầu ra mà thuật toán trả về.
- **Đường đi:** chuỗi kết quả mà thuật toán quan sát trên một đầu vào cụ thể.

Số phép kiểm tra mà thuật toán thực hiện trên đầu vào đó bằng độ dài đường đi từ gốc đến lá tương ứng. Thời gian chạy trường hợp xấu nhất trong mô hình này ít nhất bằng chiều cao của cây.

Nếu mỗi nút có nhiều nhất \(b\) nhánh và cây có chiều cao \(h\), tổng số nút tối đa là:

\[
1+b+b^2+\cdots+b^h
\]

Tuy nhiên, cận cần dùng là số lá. Nếu mọi lá đều có độ sâu không quá \(h\), số lá tối đa bị chặn bởi:

\[
L\le b^h.
\]

Do đó, nếu cần ít nhất \(M\) lá:

\[
M\le b^h
\quad\Rightarrow\quad
h\ge\log_b M.
\]

Vì số phép kiểm tra là số nguyên, ta có thể lấy trần của cận này.

## 2. Số kết quả cần phân biệt quyết định cận dưới

Điểm quan trọng nhất là xác định \(M\): có bao nhiêu kết quả khác nhau mà thuật toán phải phân biệt để trả lời đúng?

Không phải mọi đầu vào khác nhau đều cần một lá riêng. Nếu hai đầu vào khác nhau nhưng yêu cầu cùng một đầu ra, thuật toán có thể kết thúc ở cùng một lá. Cây chỉ cần phân biệt những trường hợp dẫn đến kết luận khác nhau.

Ví dụ:

- Nếu cần tìm phần tử nhỏ nhất và chỉ trả về giá trị nhỏ nhất, nhiều hoán vị khác nhau có thể cho cùng giá trị đầu ra.
- Nếu cần sắp xếp các bản ghi có khóa phân biệt, thuật toán phải xác định thứ tự tương đối của các bản ghi.
- Nếu cần tìm vị trí chèn của một khóa vào mảng đã sắp xếp, mỗi vị trí chèn khác nhau là một kết quả khác nhau.

Vì vậy, trước khi đếm lá, hãy mô tả đầu ra bắt buộc và các trường hợp đầu vào có đầu ra khác nhau.

## 3. Cận dưới cho sắp xếp dựa trên so sánh

Xét bài toán sắp xếp \(n\) phần tử phân biệt bằng thuật toán chỉ được so sánh các khóa. Mỗi hoán vị đầu vào có một thứ tự tương đối khác nhau. Một thuật toán đúng phải xác định thứ tự của tất cả \(n\) phần tử.

Số thứ tự có thể có là:

\[
M=n!.
\]

Trong mô hình so sánh hai chiều trên các khóa phân biệt, mỗi phép so sánh có hai kết quả:

- \(x_i<x_j\).
- \(x_i>x_j\).

Vì vậy cây quyết định là cây nhị phân. Nếu chiều cao là \(h\), cây có nhiều nhất \(2^h\) lá. Nhưng cần ít nhất \(n!\) lá, nên:

\[
2^h\ge n!.
\]

Suy ra:

\[
\boxed{h\ge\lceil\log_2(n!)\rceil.}
\]

Theo xấp xỉ Stirling:

\[
n!=\sqrt{2\pi n}\left(\frac ne\right)^n
\left(1+O\left(\frac1n\right)\right),
\]

nên:

\[
\begin{aligned}
\log_2(n!)
&=n\log_2 n-(\log_2 e)n
+O(\log n)\\
&\in\Theta(n\log n).
\end{aligned}
\]

Do đó mọi thuật toán sắp xếp dựa trên so sánh đều cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong trường hợp xấu nhất.

### Nếu phép so sánh có ba kết quả?

Một số mô hình cho phép phép so sánh trả về một trong ba kết quả: nhỏ hơn, bằng hoặc lớn hơn. Khi đó mỗi nút có tối đa 3 nhánh, và:

\[
3^h\ge n!
\quad\Rightarrow\quad
h\ge\log_3(n!)=\Omega(n\log n).
\]

Cơ số logarit thay đổi hằng số, nhưng không thay đổi bậc tiệm cận. Với cận dưới sắp xếp, cũng có thể chỉ xét tập con đầu vào gồm các khóa phân biệt; trên tập con này nhánh bằng không xảy ra.

## 4. Ví dụ nhỏ: sắp xếp ba phần tử

Với ba phần tử phân biệt \(a,b,c\), có:

\[
3!=6
\]

thứ tự đầu vào cần phân biệt. Một cây nhị phân có chiều cao 2 chỉ có tối đa:

\[
2^2=4
\]

lá, không đủ để biểu diễn cả 6 thứ tự. Do đó, cần chiều cao ít nhất:

\[
h\ge\lceil\log_2 6\rceil=3.
\]

Điều này chứng minh rằng trong trường hợp xấu nhất, bất kỳ thuật toán sắp xếp so sánh nào cho ba phần tử phân biệt cũng cần ít nhất 3 phép so sánh.

Ví dụ này cho thấy cận dưới không phụ thuộc vào việc ta đã nghĩ ra thuật toán nào. Nó xuất phát từ số khả năng đầu vào mà thuật toán phải phân biệt.

## 5. Số nhánh và số phép kiểm tra

Nếu mỗi phép kiểm tra có nhiều hơn hai kết quả, cần dùng đúng số nhánh tối đa \(b\). Với \(M\) kết quả bắt buộc phải phân biệt:

\[
h\ge\lceil\log_b M\rceil.
\]

Ví dụ:

- Phép kiểm tra đúng/sai có \(b=2\).
- Phép so sánh ba chiều có \(b=3\).
- Phép kiểm tra có \(b=4\) kết quả có thể phân biệt nhiều nhất 4 trường hợp sau một bước.

Không nên tùy ý chọn \(b\) lớn hơn số kết quả thực sự có thể quan sát trong mô hình. Ngược lại, nếu một phép toán trả về nhiều thông tin hơn một phép so sánh thông thường, cận dưới phải phản ánh mô hình mạnh hơn đó.

## 6. Ví dụ khác: tìm vị trí chèn trong mảng đã sắp xếp

Cho mảng đã sắp xếp gồm \(n\) phần tử phân biệt và một khóa \(x\). Nếu yêu cầu tìm vị trí chèn sao cho mảng vẫn có thứ tự, có \(n+1\) vị trí:

- Trước phần tử đầu tiên.
- Giữa từng cặp phần tử kề nhau.
- Sau phần tử cuối cùng.

Nếu mỗi phép kiểm tra là câu hỏi nhị phân “\(x\) có nhỏ hơn hoặc bằng phần tử ở vị trí \(i\) không?”, mỗi nút có hai nhánh. Cây phải phân biệt \(n+1\) vị trí chèn, nên:

\[
2^h\ge n+1
\]

và:

\[
\boxed{h\ge\lceil\log_2(n+1)\rceil.}
\]

Đây là cận dưới \(\Omega(\log n)\) cho số phép so sánh trong bài toán tìm vị trí chèn. Tìm kiếm nhị phân đạt cận này theo bậc tiệm cận.

Lưu ý rằng bài toán được phát biểu là tìm **vị trí chèn**. Nếu chỉ hỏi một khóa có xuất hiện hay không và không cần xác định khoảng chèn khi vắng mặt, số đầu ra cần phân biệt khác đi; phải xây dựng lại cây theo đúng yêu cầu đó.

## 7. Cận số lá có thể chưa đủ mạnh

Cận \(h\ge\log_b M\) chỉ dựa trên số lá. Nó có thể yếu hơn một lập luận khác về số phép kiểm tra bắt buộc.

Ví dụ, bài toán tìm phần tử lớn nhất trong \(n\) phần tử phân biệt có \(n\) khả năng về vị trí phần tử lớn nhất. Đếm lá chỉ cho:

\[
h\ge\lceil\log_2 n\rceil.
\]

Nhưng có một lập luận mạnh hơn: mỗi phần tử không phải lớn nhất phải thua ít nhất một phép so sánh. Một phần tử chỉ có thể bị loại khỏi khả năng là cực đại sau khi thua một phần tử khác. Do đó, \(n-1\) phần tử phải bị loại và cần ít nhất:

\[
\boxed{n-1}
\]

phép so sánh.

Thuật toán quét tuyến tính đạt đúng \(n-1\) phép so sánh. Ví dụ này cho thấy đếm số khả năng là một công cụ nền tảng, nhưng không phải lúc nào cũng cho cận dưới chặt nhất. Có thể kết hợp nó với lập luận loại trừ, bất biến hoặc cấu trúc của phép toán.

## 8. Cận dưới thông tin và entropy

Khi các kết quả cần phân biệt không xuất hiện đồng xác suất, có thể dùng góc nhìn thông tin. Một kết quả \(i\) có xác suất \(p_i\) mang lượng thông tin:

\[
I(i)=\log_2\frac1{p_i}.
\]

Entropy của phân bố kết quả là:

\[
H=-\sum_i p_i\log_2 p_i.
\]

Trong một cây quyết định nhị phân, các đường đi từ gốc đến lá tạo thành một mã tiền tố. Nếu kết quả ở lá thứ \(i\) có xác suất \(p_i\) và độ sâu lá là \(d_i\), độ sâu kỳ vọng thỏa:

\[
\mathbb{E}[D]=\sum_i p_i d_i\ge H.
\]

Một cây nhị phân có thể có đường đi ngắn hơn cho các kết quả thường gặp và đường đi dài hơn cho các kết quả hiếm, nhưng không thể làm số phép kiểm tra trung bình nhỏ hơn entropy của kết quả.

Vì vậy:

- Cận theo số lá thường cho cận chiều cao, tức trường hợp xấu nhất.
- Cận entropy thường phù hợp để nghiên cứu số phép kiểm tra kỳ vọng theo một phân bố đầu vào.

Không nên dùng cận số lá để kết luận trực tiếp về thời gian trung bình nếu chưa xét độ sâu trung bình của các lá và phân bố đầu vào.

## 9. Giới hạn của cận cây quyết định

Cận cây quyết định phụ thuộc vào mô hình phép toán được phép. Cận \(\Omega(n\log n)\) của sắp xếp dựa trên so sánh không tự động áp dụng cho thuật toán được phép khai thác giá trị số hoặc biểu diễn khóa.

Ví dụ, counting sort dùng khóa nguyên trong miền nhỏ làm chỉ số mảng đếm. Radix sort xử lý từng chữ số. Các thuật toán này dùng thêm cấu trúc của miền khóa, nên không được mô tả chỉ bằng các phép so sánh hai khóa.

Do đó, khi áp dụng một cận dưới, cần ghi rõ:

1. Mô hình tính toán.
2. Các phép toán mà thuật toán được phép dùng.
3. Đầu vào hợp lệ.
4. Số kết quả hoặc trạng thái phải phân biệt.
5. Đại lượng đang được chặn: số phép so sánh, số phép kiểm tra hay thời gian chạy.

Một cận dưới chỉ đúng trong mô hình đã chứng minh. Muốn mở rộng sang mô hình mạnh hơn, cần một chứng minh mới.

## 10. Quy trình xây dựng cận dưới bằng cây quyết định

Với một bài toán mới, có thể làm theo trình tự:

1. Xác định đầu ra mà thuật toán phải trả về.
2. Tìm một tập con đầu vào hợp lệ có nhiều kết quả khác nhau.
3. Đếm số kết quả \(M\) cần phân biệt.
4. Xác định một phép kiểm tra có tối đa bao nhiêu kết quả \(b\) trong mô hình.
5. Mô hình hóa thuật toán bằng cây quyết định có tối đa \(b\) nhánh mỗi nút.
6. Gọi \(h\) là số phép kiểm tra trong trường hợp xấu nhất và dùng \(M\le b^h\).
7. Suy ra \(h\ge\lceil\log_b M\rceil\).
8. Dùng Stirling hoặc công thức đếm phù hợp để rút gọn cận.
9. Kiểm tra cận có chặt không bằng cách so sánh với một thuật toán đạt cùng bậc hoặc bằng một lập luận mạnh hơn.

## 11. Những lỗi thường gặp

- **Đếm mọi đầu vào như một lá riêng:** chỉ cần một lá cho mỗi kết quả đầu ra khác nhau mà bài toán yêu cầu.
- **Quên số nhánh của phép kiểm tra:** phép so sánh ba chiều có thể có ba kết quả; mô hình phải nêu rõ.
- **Dùng cận số lá cho thời gian trung bình:** số lá chủ yếu cho cận chiều cao; phân tích trung bình cần xét phân bố và độ sâu lá.
- **Áp dụng cận sắp xếp so sánh cho mọi thuật toán sắp xếp:** counting sort và radix sort khai thác thêm thông tin ngoài phép so sánh.
- **Không xét trường hợp khóa bằng nhau:** có thể chứng minh trên tập con đầu vào gồm các khóa phân biệt, hoặc phải đếm số thứ tự phân biệt của đa tập khóa.
- **Cho rằng cận thông tin luôn chặt:** bài toán tìm cực đại cần \(n-1\) phép so sánh, mạnh hơn cận \(\log_2 n\) từ số lá.
- **Không nói rõ đầu ra:** tìm một giá trị, tìm chỉ số, tìm vị trí chèn và sắp xếp toàn bộ bản ghi là các yêu cầu khác nhau.

Cây quyết định chuyển một câu hỏi về tốc độ thành câu hỏi về thông tin: thuật toán phải phân biệt bao nhiêu kết quả và mỗi phép kiểm tra tiết lộ tối đa bao nhiêu nhánh thông tin. Từ số lá tối thiểu và số nhánh tối đa, ta suy ra cận dưới cho số phép kiểm tra trong trường hợp xấu nhất. Kết hợp cách đếm này với cấu trúc cụ thể của bài toán giúp xây dựng các cận dưới mạnh và đúng với mô hình tính toán đã chọn.
