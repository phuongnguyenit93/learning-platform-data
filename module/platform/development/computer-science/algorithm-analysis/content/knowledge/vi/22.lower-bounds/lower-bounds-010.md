# Quy dẫn một bài toán đã có cận dưới sang bài toán đang xét

Một cách chứng minh cận dưới cho bài toán mới là chỉ ra rằng nếu có thuật toán giải bài toán mới đủ nhanh, ta có thể dùng nó để giải một bài toán cũ mà cận dưới đã được biết. Khi phép chuyển đổi đầu vào và chuyển đổi kết quả đủ rẻ, thuật toán mới không thể nhanh hơn mức mà bài toán cũ cho phép.

Ý tưởng này được gọi là **quy dẫn** (reduction). Hướng quy dẫn rất quan trọng: để chuyển cận dưới từ bài toán nguồn \(A\) sang bài toán đích \(B\), ta phải biến một thể hiện của \(A\) thành thể hiện của \(B\), rồi dùng lời giải của \(B\) để khôi phục lời giải cho \(A\). Nói ngắn gọn, ta cần chứng minh \(A\) có thể được giải bằng một thuật toán cho \(B\).

Nếu mọi thuật toán giải \(A\) cần ít nhất \(\Omega(g(n))\) đơn vị chi phí, và việc quy dẫn chỉ tốn chi phí thấp hơn bậc đó, thì thuật toán giải \(B\) cũng phải chịu cận tương ứng. Ví dụ, sắp xếp \(n\) khóa phân biệt cần \(\Omega(n\log n)\) phép so sánh. Nếu một thuật toán tính hạng của từng phần tử nhanh hơn mức đó, ta có thể dùng các hạng để dựng lại mảng đã sắp xếp, mâu thuẫn với cận dưới của sắp xếp. Vì vậy, bài toán tính hạng mọi phần tử cũng cần \(\Omega(n\log n)\) phép so sánh.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nơi ta đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng mô hình chi phí, ký pháp tiệm cận và các phương pháp chứng minh cận dưới. Ta sẽ xây dựng khuôn mẫu quy dẫn, phân tích chi phí chuyển đổi, phân biệt quy dẫn nhiều loại, rồi áp dụng vào các bài toán sắp xếp, tính hạng và tìm cực trị.

Sau bài học, bạn có thể:

- Xác định đúng bài toán nguồn và bài toán đích trong một phép quy dẫn.
- Giải thích vì sao phải quy dẫn từ bài toán đã có cận dưới sang bài toán đang xét.
- Mô tả phép biến đổi đầu vào và phép khôi phục đầu ra.
- Thiết lập bất đẳng thức chi phí giữa thuật toán nguồn và thuật toán đích.
- Kiểm tra chi phí quy dẫn có làm mất bậc cận dưới hay không.
- Chuyển cận \(\Omega(n\log n)\) từ sắp xếp sang bài toán tính hạng.
- Chuyển cận \(\Omega(n)\) từ tìm cực tiểu sang bài toán tìm cả cực tiểu lẫn cực đại.
- Phân biệt quy dẫn nhiều-một, quy dẫn Turing và quy dẫn bảo toàn xấp xỉ.
- Giữ nhất quán mô hình tính toán, kích thước đầu vào và loại bảo đảm.
- Nhận diện các lỗi thường gặp khi suy luận cận dưới bằng quy dẫn.

## 1. Bài toán nguồn và bài toán đích

Giả sử ta cần chứng minh một bài toán \(B\) có cận dưới. Có thể ta chưa biết cách phân tích trực tiếp mọi thuật toán giải \(B\), nhưng đã biết một bài toán \(A\) khó đến mức nào.

Ta gọi:

- **Bài toán nguồn \(A\):** bài toán có cận dưới đã biết.
- **Bài toán đích \(B\):** bài toán mới mà ta muốn chứng minh cận dưới.

Một phép quy dẫn từ \(A\) sang \(B\) phải bảo đảm rằng lời giải cho \(B\) có thể được dùng để giải \(A\). Vì thế, nếu \(B\) có thuật toán rất nhanh thì \(A\) cũng sẽ có thuật toán nhanh, sau khi cộng chi phí chuyển đổi.

Quan hệ này thường được viết:

\[
A\leq B
\]

hoặc ghi rõ loại quy dẫn như \(A\leq_m B\) đối với quy dẫn nhiều-một. Ký hiệu có thể khác nhau giữa các tài liệu; điều quan trọng là định nghĩa hướng chuyển đổi phải được phát biểu rõ.

### Hướng quy dẫn quyết định kết luận

Muốn chứng minh \(B\) khó ít nhất như \(A\), hãy chuyển một thể hiện của \(A\) thành thể hiện của \(B\). Nếu quy dẫn theo hướng ngược lại, ta chỉ biết \(A\) có thể không khó hơn \(B\), và không thể tự động suy ra cận dưới mong muốn cho \(B\).

Có thể ghi nhớ bằng sơ đồ:

~~~text
Thể hiện x của A
       |
       | biến đổi đầu vào f
       v
Thể hiện y = f(x) của B
       |
       | thuật toán giải B
       v
Lời giải cho y
       |
       | biến đổi kết quả g
       v
Lời giải cho x của A
~~~

Nếu toàn bộ chuỗi trên giải được \(A\), ta đã xây dựng một thuật toán cho \(A\) từ thuật toán cho \(B\).

### Vì sao đây là cách chứng minh cận dưới?

Giả sử \(A\) đã có cận dưới \(\Omega(g(n))\). Nếu \(B\) có thuật toán với chi phí nhỏ đến mức toàn bộ quy trình quy dẫn giải \(A\) trong \(o(g(n))\), thì ta mâu thuẫn với cận dưới của \(A\). Do đó, thuật toán cho \(B\) phải đủ tốn kém để tránh mâu thuẫn.

## 2. Định nghĩa phép quy dẫn cho bài toán tính toán

Với bài toán quyết định, đầu ra thường là YES hoặc NO. Với bài toán hàm, đầu ra có thể là một cấu trúc dữ liệu, một hoán vị, một đường đi hoặc một giá trị tối ưu.

Một phép quy dẫn thuật toán từ \(A\) sang \(B\) có ba thành phần:

1. **Biến đổi đầu vào \(f\):** từ thể hiện \(x\) hợp lệ của \(A\), tạo thể hiện \(y=f(x)\) hợp lệ của \(B\).
2. **Lời giải đích:** chạy thuật toán giải \(B\) trên \(y\).
3. **Biến đổi đầu ra \(g\):** dùng kết quả của \(B\), cùng thông tin đã lưu nếu cần, để tạo lời giải đúng cho \(A\).

Tính đúng đắn yêu cầu với mọi thể hiện hợp lệ \(x\) của \(A\), kết quả cuối cùng phải là lời giải hợp lệ của \(A\). Không đủ nếu phép chuyển đổi chỉ đúng trên một số ví dụ hoặc trên dữ liệu ngẫu nhiên thuận lợi.

### Quy dẫn phải giữ quan hệ giữa câu trả lời

Đối với bài toán quyết định, thường cần:

\[
x\in A_{\mathrm{YES}}
\quad\Longleftrightarrow\quad
f(x)\in B_{\mathrm{YES}}.
\]

Điều này bảo đảm câu trả lời của \(B\) xác định chính xác câu trả lời của \(A\).

Đối với bài toán hàm, điều kiện tương ứng là lời giải của \(B\) phải chứa đủ thông tin để biến đổi thành lời giải đúng của \(A\). Không nhất thiết đầu ra hai bài toán giống nhau.

### Quy dẫn nhiều-một

Quy dẫn nhiều-một tạo đúng một thể hiện \(y=f(x)\) của bài toán đích cho mỗi thể hiện \(x\) của bài toán nguồn. Sau khi giải \(B\) một lần, ta chuyển kết quả về lời giải của \(A\).

Đây là dạng thuận tiện để chứng minh cận dưới vì số lần gọi thuật toán đích được kiểm soát rõ.

### Quy dẫn Turing

Quy dẫn Turing có thể gọi bộ giải \(B\) nhiều lần, thậm chí chọn truy vấn tiếp theo dựa trên câu trả lời trước. Khi đó, tổng chi phí phải tính cả số lần gọi, chi phí mỗi lần, việc tạo truy vấn và xử lý câu trả lời.

Nếu một thuật toán nguồn cần \(q(n)\) lần gọi bộ giải đích, không thể bỏ qua hệ số \(q(n)\) khi chuyển cận.

## 3. Công thức chuyển cận dưới có tính chi phí quy dẫn

Giả sử đầu vào của \(A\) có kích thước \(n\). Phép quy dẫn tạo đầu vào của \(B\) có kích thước \(m(n)\).

Gọi:

- \(R(n)\): chi phí biến đổi đầu vào.
- \(T_B(m(n))\): chi phí thuật toán giải \(B\).
- \(P(n)\): chi phí chuyển kết quả thành lời giải của \(A\).
- \(T_A(n)\): chi phí của thuật toán \(A\) được xây dựng từ quy trình trên.

Ta có:

\[
T_A(n)
\leq
R(n)+T_B(m(n))+P(n).
\]

Nếu mọi thuật toán giải \(A\) đều cần ít nhất \(L_A(n)\) đơn vị chi phí, thì:

\[
L_A(n)
\leq
R(n)+T_B(m(n))+P(n).
\]

Sắp xếp lại:

\[
\boxed{
T_B(m(n))
\geq
L_A(n)-R(n)-P(n).
}
\]

Đây là bất đẳng thức cốt lõi. Cận dưới của \(B\) phụ thuộc vào cận của \(A\) sau khi trừ chi phí quy dẫn.

### Khi nào giữ được nguyên bậc tiệm cận?

Nếu:

\[
L_A(n)=\Omega(g(n))
\]

và:

\[
R(n)+P(n)=o(g(n)),
\]

thì chi phí quy dẫn nhỏ hơn bậc cận dưới. Vì vậy:

\[
T_B(m(n))=\Omega(g(n))
\]

theo tham số \(n\), với điều kiện kích thước \(m(n)\) được kiểm soát phù hợp.

Ví dụ, nếu \(A\) cần \(\Omega(n\log n)\) phép so sánh, còn hai bước chuyển đổi tổng cộng chỉ tốn \(O(n)\) thời gian và không thêm phép so sánh, phần chi phí tuyến tính không làm mất cận \(\Omega(n\log n)\).

### Nếu chi phí quy dẫn cùng bậc thì sao?

Giả sử cận nguồn là \(\Omega(n\log n)\), nhưng biến đổi đầu vào đã tốn \(O(n\log n)\). Từ bất đẳng thức:

\[
T_B(m(n))
\geq
\Omega(n\log n)-O(n\log n)
\]

ta không thể kết luận một cận dương \(\Omega(n\log n)\). Hai hạng cùng bậc có thể triệt tiêu trong phép trừ.

Trong trường hợp này, quy dẫn chưa đủ mạnh để chứng minh cận mong muốn. Ta cần tìm một phép quy dẫn rẻ hơn hoặc một cận nguồn mạnh hơn.

## 4. Theo dõi kích thước đầu vào sau biến đổi

Cận dưới thường được viết theo kích thước đầu vào của bài toán đích, không phải tham số của bài toán nguồn. Vì thế, phải biết mối quan hệ giữa \(n\) và \(m(n)\).

### Kích thước được giữ tuyến tính

Nếu:

\[
m(n)=\Theta(n),
\]

thì cận \(\Omega(g(n))\) theo \(n\) thường chuyển trực tiếp thành cận tương ứng theo \(m\), sau khi đổi biến.

Ví dụ \(g(n)=n\log n\), với \(m=\Theta(n)\), ta có:

\[
\Omega(n\log n)=\Omega(m\log m).
\]

### Kích thước tăng theo lũy thừa

Nếu:

\[
m(n)=\Theta(n^c),\qquad c>0,
\]

thì \(n=\Theta(m^{1/c})\). Cận nguồn \(\Omega(g(n))\) trở thành:

\[
\Omega\left(g(m^{1/c})\right).
\]

Chẳng hạn, nếu \(g(n)=n\log n\), cận chuyển sang tham số \(m\) là:

\[
\Omega\left(m^{1/c}\log m\right),
\]

bỏ qua hằng số nhân trong logarit.

### Kích thước tăng quá nhanh

Nếu phép quy dẫn tạo một đầu vào đích lớn hơn rất nhiều so với đầu vào nguồn, cận theo kích thước đích có thể yếu đi đáng kể. Không thể chỉ nói “kích thước tăng đa thức” rồi kết luận giữ nguyên bậc \(\Omega(n\log n)\). Phải viết rõ hàm \(m(n)\) và đổi biến.

### Kích thước và biểu diễn đầu vào

Kích thước đầu vào có thể được đo bằng số phần tử, số bit, số đỉnh và cạnh, hoặc chiều dài chuỗi mã hóa. Hai cách biểu diễn khác nhau có thể làm thay đổi bậc cận. Một số nguyên \(N\) có giá trị lớn nhưng chỉ cần \(O(\log N)\) bit để mã hóa; không được xem kích thước bit của nó là \(N\).

## 5. Ví dụ: chuyển cận sắp xếp sang bài toán tính hạng

Xét hai bài toán:

- \(A\): sắp xếp \(n\) khóa phân biệt theo thứ tự tăng dần.
- \(B\): với mỗi phần tử đầu vào \(x_i\), tính hạng của nó trong toàn bộ tập, tức số phần tử nhỏ hơn \(x_i\).

Ta đã biết trong mô hình so sánh, sắp xếp \(n\) khóa phân biệt cần ít nhất:

\[
\left\lceil\log_2(n!)\right\rceil
=
\Omega(n\log n)
\]

phép so sánh.

Ta sẽ dùng cận này để chứng minh bài toán tính hạng cũng cần \(\Omega(n\log n)\) phép so sánh.

### Phép quy dẫn

Cho đầu vào sắp xếp:

\[
x_1,x_2,\ldots,x_n
\]

gồm các khóa phân biệt.

Ta đưa nguyên dãy đó vào thuật toán tính hạng. Không cần biến đổi dữ liệu đầu vào; đây là bước có chi phí \(O(n)\) nếu tính việc truyền hoặc sao chép dữ liệu, hoặc có thể xem là không tốn phép so sánh trong mô hình so sánh.

Giả sử thuật toán \(B\) trả về các hạng:

\[
r_1,r_2,\ldots,r_n
\]

trong đó \(r_i\) là vị trí của \(x_i\) trong thứ tự tăng dần, dùng chỉ số từ \(1\) đến \(n\).

Ta dựng mảng kết quả \(S\) bằng cách:

\[
S[r_i]=x_i.
\]

Vì các khóa phân biệt nên mỗi hạng là duy nhất và các hạng tạo thành hoán vị của \(1,\ldots,n\). Ta thu được đúng mảng đã sắp xếp.

### Phân tích chi phí

Việc đặt mỗi phần tử vào vị trí \(r_i\) cần \(O(n)\) phép ghi hoặc thao tác chỉ số, không cần so sánh khóa.

Gọi \(C_B(n)\) là số phép so sánh của thuật toán tính hạng. Quy trình trên tạo ra một thuật toán sắp xếp với cùng số phép so sánh khóa:

\[
C_{\mathrm{sort}}(n)\leq C_B(n)
\]

nếu bỏ qua thao tác không so sánh; nếu mô hình tính cả mọi thao tác, ta cộng thêm \(O(n)\).

Do cận dưới sắp xếp:

\[
C_{\mathrm{sort}}(n)=\Omega(n\log n),
\]

suy ra:

\[
\boxed{
C_B(n)=\Omega(n\log n).
}
\]

Nếu dùng mô hình thời gian tổng quát và có thêm \(O(n)\) thao tác hậu xử lý, ta vẫn có:

\[
T_B(n)+O(n)=\Omega(n\log n),
\]

nên:

\[
T_B(n)=\Omega(n\log n).
\]

Đây là một quy dẫn có chi phí chuyển đổi thấp hơn bậc cận nguồn, vì vậy cận được giữ nguyên.

### Điều kiện về khóa trùng nhau

Lập luận trên dùng các khóa phân biệt để hạng là duy nhất. Nếu bài toán tính hạng có quy tắc xử lý khóa trùng, ta có thể giới hạn đầu vào của bài toán nguồn vào các khóa phân biệt. Một thuật toán đúng cho bài toán đích tổng quát vẫn phải giải đúng các trường hợp con này.

## 6. Ví dụ: từ tìm cực tiểu sang tìm cả cực tiểu và cực đại

Xét:

- \(A\): tìm phần tử nhỏ nhất trong \(n\) số phân biệt.
- \(B\): tìm đồng thời phần tử nhỏ nhất và lớn nhất.

Trong mô hình so sánh, tìm phần tử nhỏ nhất cần ít nhất \(n-1\) phép so sánh. Lý do là mỗi phần tử không phải nhỏ nhất phải thua ít nhất một phép so sánh; nếu một phần tử chưa từng thua, nó vẫn có thể là cực tiểu.

### Phép quy dẫn

Đưa nguyên dãy số của \(A\) vào thuật toán \(B\). Thuật toán \(B\) trả về cả cực tiểu và cực đại. Ta chỉ lấy thành phần cực tiểu để trả lời bài toán \(A\).

Phần biến đổi đầu vào không cần so sánh. Phần hậu xử lý chỉ chọn một trường kết quả, tốn \(O(1)\).

Nếu \(C_B(n)\) là số phép so sánh của thuật toán tìm cả hai cực trị, thì thuật toán tìm cực tiểu được tạo ra không dùng nhiều phép so sánh hơn:

\[
C_A(n)\leq C_B(n).
\]

Vì \(C_A(n)\geq n-1\), ta suy ra:

\[
\boxed{C_B(n)\geq n-1=\Omega(n).}
\]

Quy dẫn này chứng minh cận tuyến tính cho bài toán tìm cả hai cực trị.

### Cận được chuyển có thể chưa phải cận tốt nhất

Quy dẫn chỉ sử dụng độ khó của việc tìm cực tiểu. Nó không khai thác đầy đủ yêu cầu phải tìm cả cực tiểu và cực đại. Một phân tích trực tiếp mạnh hơn có thể chứng minh cận số phép so sánh lớn hơn, chẳng hạn bằng cách xét các phần tử cần được so sánh để loại khỏi khả năng là cực tiểu hoặc cực đại.

Điều này minh họa một điểm quan trọng: quy dẫn là công cụ chuyển cận đã biết, nhưng chất lượng cận phụ thuộc vào bài toán nguồn được chọn. Chọn một bài toán nguồn quá yếu có thể chỉ cho cận dưới yếu.

## 7. Quy dẫn cho bài toán quyết định và bài toán hàm

Không phải mọi bài toán đều chỉ trả lời YES hoặc NO. Phải chọn cách mô tả quy dẫn phù hợp với kiểu đầu ra.

### Bài toán quyết định

Ví dụ:

- Có tồn tại đường đi từ \(s\) đến \(t\) không?
- Mảng có chứa phần tử trùng lặp không?
- Có tập con nào có tổng đúng bằng \(K\) không?

Một quy dẫn nhiều-một thường tạo một thể hiện đích sao cho câu trả lời YES/NO được giữ nguyên. Khi chứng minh cận dưới, phải chỉ ra hai chiều tương đương:

\[
\text{Đáp án của }A(x)
=
\text{Đáp án của }B(f(x)).
\]

Nếu chỉ chứng minh một chiều, có thể xuất hiện trường hợp câu trả lời đích không đủ để xác định câu trả lời nguồn.

### Bài toán hàm

Ví dụ:

- Sắp xếp dãy.
- Trả về một cây khung nhỏ nhất.
- Tìm đường đi ngắn nhất.
- Trả về hạng của từng phần tử.

Với bài toán hàm, cần chứng minh kết quả của \(B\) có thể được chuyển thành kết quả đúng của \(A\). Phép chuyển đổi có thể cần thông tin phụ đã lưu từ bước tạo đầu vào.

Không thể chỉ nói “B chứa thông tin của A” mà không chỉ ra cách khôi phục cụ thể.

### Bài toán tối ưu

Nếu \(A\) và \(B\) là bài toán tối ưu, cần bảo đảm phép quy dẫn giữ quan hệ giữa nghiệm và giá trị mục tiêu. Với một số mục tiêu, nghiệm tối ưu của \(B\) có thể chuyển thành nghiệm tối ưu của \(A\). Với bài toán xấp xỉ, cần bảo toàn tỷ lệ hoặc sai số theo một cách được chứng minh rõ ràng.

## 8. Quy dẫn nhiều-một và quy dẫn Turing trong cận thời gian

### Quy dẫn nhiều-một

Một thể hiện nguồn tạo ra một thể hiện đích, gọi bộ giải đích một lần, rồi chuyển câu trả lời. Nếu chi phí tạo và giải mã thấp, ta có công thức:

\[
T_A(n)\leq R(n)+T_B(m(n))+P(n).
\]

Đây là dạng dễ kiểm tra nhất khi chứng minh cận thời gian.

### Quy dẫn Turing

Một thuật toán nguồn có thể cần nhiều truy vấn tới bộ giải đích. Giả sử có tối đa \(q(n)\) truy vấn, kích thước truy vấn thứ \(i\) là \(m_i\), và chi phí tạo/xử lý truy vấn tổng cộng là \(R(n)+P(n)\). Khi đó:

\[
T_A(n)
\leq
R(n)+
\sum_{i=1}^{q(n)}T_B(m_i)
+P(n).
\]

Nếu mọi truy vấn có kích thước không quá \(m(n)\), ta có cận thô:

\[
T_A(n)
\leq
R(n)+q(n)\,T_B(m(n))+P(n).
\]

Muốn chuyển cận, phải giải bất đẳng thức có cả hệ số \(q(n)\). Nếu số lần gọi lớn, cận cho mỗi lần gọi có thể yếu đi.

### Ví dụ về tác động số lần gọi

Giả sử cận nguồn là \(\Omega(n^2)\), thuật toán quy dẫn gọi bộ giải đích \(n\) lần, và chi phí ngoài các lần gọi là \(O(n)\). Khi đó:

\[
n^2
\lesssim
n\,T_B(n)+O(n).
\]

Ta chỉ suy ra:

\[
T_B(n)=\Omega(n),
\]

không phải \(\Omega(n^2)\).

Không được bỏ qua số lần gọi chỉ vì mỗi lời gọi dùng cùng một thuật toán đích.

## 9. Chọn bài toán nguồn phù hợp

Một bài toán nguồn tốt phải đáp ứng ba điều kiện:

1. Cận dưới của nó đã được chứng minh trong mô hình tính toán đang xét.
2. Có phép biến đổi đầu vào hợp lệ và đủ rẻ sang bài toán đích.
3. Lời giải bài toán đích cho phép khôi phục lời giải nguồn với chi phí được kiểm soát.

### Ưu tiên cận nguồn mạnh nhưng đúng mô hình

Nếu bài toán đích dùng mô hình so sánh, một cận dưới trong mô hình so sánh thường phù hợp. Nếu bài toán đích chạy trên RAM với phép toán số học, cận trong mô hình truy vấn hoặc mô hình bit có thể không chuyển trực tiếp.

### Ưu tiên phép biến đổi đơn giản

Phép biến đổi càng ít thao tác và càng ít làm tăng kích thước đầu vào, việc phân tích càng rõ. Phép đồng nhất đầu vào, thêm một số lượng tuyến tính phần tử hoặc mã hóa một cấu trúc bằng kích thước tương đương thường dễ kiểm soát hơn một phép xây dựng kích thước bậc cao.

### Kiểm tra đầu vào khó có được bảo toàn không

Cận dưới nguồn thường phát biểu rằng có một trường hợp khó hoặc mọi thuật toán đều có một trường hợp khó trong một tập đầu vào. Phép quy dẫn phải ánh xạ được các trường hợp cần thiết sang đầu vào đích hợp lệ. Nếu chỉ ánh xạ được những trường hợp dễ của \(A\), cận dưới không được chuyển như mong muốn.

## 10. Mô hình tính toán phải nhất quán

Cận dưới luôn phụ thuộc vào mô hình chi phí. Một phép quy dẫn đúng về mặt logic vẫn có thể không chuyển được cận nếu nó làm thay đổi mô hình tính toán.

### Mô hình so sánh

Trong mô hình so sánh, thuật toán chỉ thu được thông tin về thứ tự của các khóa thông qua phép so sánh. Cận dưới sắp xếp dựa trên số hoán vị có thể có và số lá của cây quyết định.

Khi dùng cận này, phải đếm phép so sánh khóa. Không được tự ý cho thuật toán đích dùng phép toán số học hoặc truy cập biểu diễn bit để suy ra thứ tự nếu mô hình nguồn không cho phép.

### Mô hình RAM

Trong mô hình RAM, chi phí có thể tính theo thao tác truy cập bộ nhớ, phép toán số học, so sánh và thao tác trên từ máy. Nếu quy dẫn cần xây dựng một cấu trúc dữ liệu lớn, phải tính thời gian và bộ nhớ xây dựng cấu trúc đó.

### Mô hình truy vấn

Trong mô hình truy vấn, chi phí thường là số lần thuật toán hỏi một bit, một phần tử hoặc một vị trí đầu vào. Một phép biến đổi có thể tốn ít thời gian CPU nhưng đọc toàn bộ đầu vào, làm tăng số truy vấn. Khi chuyển cận truy vấn, phải tính cả các lần đọc của phép quy dẫn.

### Mô hình bit

Nếu số nguyên có thể dài tùy ý, một phép cộng hoặc nhân không nhất thiết tốn thời gian hằng số. Cận trong mô hình số học đơn vị có thể khác cận trong mô hình bit. Hãy nêu rõ độ dài mã hóa và chi phí của các thao tác số.

## 11. Cận dưới thời gian và cận dưới bộ nhớ

Quy dẫn có thể chuyển cận thời gian hoặc bộ nhớ, nhưng cần lập luận riêng cho từng loại tài nguyên.

### Cận thời gian

Với cận thời gian, cộng chi phí tiền xử lý, số lần gọi thuật toán đích và hậu xử lý:

\[
T_A(n)\leq R(n)+q(n)T_B(m(n))+P(n).
\]

Sau đó dùng cận dưới của \(A\) để suy ra giới hạn cho \(T_B\).

### Cận bộ nhớ

Gọi \(S_A(n)\) là bộ nhớ của thuật toán nguồn, \(S_B(m(n))\) là bộ nhớ của thuật toán đích và \(W(n)\) là bộ nhớ phụ cần cho phép quy dẫn. Nếu có thể thực hiện quy dẫn theo cách:

\[
S_A(n)\leq S_B(m(n))+W(n),
\]

thì cận dưới bộ nhớ của \(A\) có thể chuyển sang \(B\) sau khi trừ \(W(n)\).

Tuy nhiên, nếu phép quy dẫn cần lưu toàn bộ đầu vào hoặc một cấu trúc kích thước lớn, bộ nhớ phụ có thể chiếm hết cận cần chứng minh. Không được suy ra cận bộ nhớ của \(B\) chỉ từ một quy dẫn có chi phí thời gian nhỏ.

### Cận đầu ra

Nếu bài toán đích phải xuất ra \(n\) phần tử, chỉ riêng việc ghi đầu ra đã cần \(\Omega(n)\) thao tác trong mô hình đầu ra tuần tự. Đây là một loại cận đơn giản, nhưng phải phân biệt với cận tính toán nội bộ. Nếu đầu ra có thể được biểu diễn ngầm hoặc chỉ cần một tham chiếu, lập luận ghi \(n\) phần tử không còn áp dụng.

## 12. Quy dẫn cho thuật toán ngẫu nhiên

Nếu thuật toán đích có lựa chọn ngẫu nhiên, quy dẫn phải giữ đúng loại bảo đảm mà ta muốn chuyển.

### Bảo đảm đúng tuyệt đối

Nếu thuật toán \(B\) luôn trả lời đúng với mọi lựa chọn ngẫu nhiên có thể xảy ra, việc dùng nó trong quy dẫn thường tương tự thuật toán xác định. Vẫn cần cộng chi phí kỳ vọng hoặc xấu nhất tùy mô hình thời gian.

### Bảo đảm đúng với xác suất cao

Nếu \(B\) chỉ đúng với xác suất ít nhất \(1-\delta\), thuật toán nguồn được xây dựng cũng chỉ đạt bảo đảm tương ứng sau khi tính xác suất lỗi của các bước chuyển đổi và số lần gọi.

Nếu có \(q\) lần gọi và mỗi lần có xác suất lỗi không quá \(\delta\), union bound cho xác suất ít nhất một lần lỗi không quá \(q\delta\), không cần giả định các lần lỗi độc lập.

### Kỳ vọng và trường hợp xấu nhất

Một cận dưới cho thuật toán xác định trong trường hợp xấu nhất không tự động trở thành cận dưới cùng dạng cho thời gian kỳ vọng của thuật toán ngẫu nhiên. Để chứng minh cận cho thuật toán ngẫu nhiên, cần dùng một định lý phù hợp với mô hình và bảo đảm, chẳng hạn nguyên lý phân bố Yao trong các bài toán truy vấn hoặc mô hình xác định rõ.

Khi viết phép quy dẫn, hãy nêu rõ thuật toán đích được giả định là xác định hay ngẫu nhiên, và chi phí đang đo là xấu nhất, kỳ vọng hay với xác suất cao.

## 13. Quy dẫn bảo toàn xấp xỉ

Với bài toán tối ưu, đôi khi ta không chỉ quan tâm thuật toán chính xác mà còn muốn chứng minh giới hạn cho thuật toán xấp xỉ.

Một phép quy dẫn bảo toàn xấp xỉ phải kiểm soát cách chất lượng nghiệm thay đổi. Nếu thuật toán \(B\) trả về nghiệm có tỷ lệ xấp xỉ \(\alpha\), phép chuyển đổi cần bảo đảm tạo được nghiệm của \(A\) với tỷ lệ được suy ra từ \(\alpha\).

Không phải mọi quy dẫn đúng cho bài toán chính xác đều bảo toàn tỷ lệ xấp xỉ. Một biến đổi có thể giữ nghiệm tối ưu nhưng làm nghiệm gần tối ưu của \(B\) trở thành nghiệm rất kém của \(A\).

Để chuyển một cận dưới xấp xỉ:

- Nêu rõ hàm mục tiêu và hướng tối ưu hóa.
- Xác định cách chuyển nghiệm.
- Chứng minh quan hệ giữa giá trị nghiệm trước và sau biến đổi.
- Theo dõi hệ số xấp xỉ và sai số cộng.
- Kiểm tra kích thước và thời gian của phép quy dẫn.

Nếu không chứng minh các điều kiện này, chỉ có thể kết luận về bài toán chính xác theo phép quy dẫn đã xây dựng, không thể suy rộng sang xấp xỉ.

## 14. Quy trình chứng minh cận dưới bằng quy dẫn

Khi gặp một bài toán mới, có thể sử dụng quy trình sau.

1. **Định nghĩa bài toán đích:** nêu rõ đầu vào, đầu ra, ràng buộc và mô hình tính toán.
2. **Chọn bài toán nguồn:** tìm một bài toán có cận dưới đã biết trong mô hình tương thích.
3. **Chọn hướng quy dẫn:** chuyển thể hiện nguồn sang thể hiện đích.
4. **Xây dựng biến đổi đầu vào:** viết rõ từng bước tạo dữ liệu đích.
5. **Chứng minh tính hợp lệ:** đầu vào mới phải thỏa ràng buộc của bài toán đích.
6. **Xây dựng biến đổi đầu ra:** chỉ ra cách khôi phục lời giải nguồn từ lời giải đích.
7. **Chứng minh tính đúng:** với mọi thể hiện nguồn hợp lệ, kết quả thu được phải đúng.
8. **Phân tích kích thước:** xác định \(m(n)\), kích thước đầu vào đích.
9. **Phân tích tài nguyên:** tính \(R(n)\), \(P(n)\), số lần gọi và bộ nhớ phụ.
10. **Viết bất đẳng thức chi phí:** dùng \(T_A(n)\leq R(n)+q(n)T_B(m(n))+P(n)\).
11. **Thay cận nguồn:** đưa cận dưới đã biết của \(A\) vào bất đẳng thức.
12. **Đổi biến và kết luận:** biểu diễn cận theo kích thước đầu vào của \(B\), ghi rõ điều kiện để giữ nguyên bậc.

### Mẫu lập luận

“Giả sử tồn tại thuật toán \(B\) giải bài toán đích với chi phí \(T_B(m)\). Ta xây dựng thuật toán cho bài toán nguồn \(A\): biến đổi đầu vào trong \(R(n)\), gọi thuật toán \(B\), rồi chuyển kết quả trong \(P(n)\). Kích thước đầu vào đích là \(m(n)\). Vì thuật toán nguồn cần ít nhất \(L_A(n)\) chi phí:

\[
L_A(n)
\leq R(n)+T_B(m(n))+P(n).
\]

Suy ra:

\[
T_B(m(n))
\geq L_A(n)-R(n)-P(n).
\]

Nếu \(L_A(n)=\Omega(g(n))\), còn \(R(n)+P(n)=o(g(n))\), thì \(T_B(m(n))=\Omega(g(n))\).”

## 15. Những lỗi thường gặp

**Quy dẫn sai hướng.** Muốn chuyển cận từ \(A\) sang \(B\), phải dùng thuật toán \(B\) để giải \(A\). Chiều ngược lại không cho kết luận đó.

**Chỉ nêu ý tưởng mà không mô tả phép biến đổi.** Phải chỉ ra cách tạo thể hiện đích và khôi phục lời giải nguồn.

**Không chứng minh tính đúng đắn.** Một phép biến đổi tạo ra đầu vào hợp lệ nhưng không bảo toàn câu trả lời thì không phải quy dẫn hợp lệ.

**Bỏ qua chi phí tiền xử lý và hậu xử lý.** Cần cộng cả hai vào tổng thời gian.

**Bỏ qua số lần gọi bộ giải đích.** Quy dẫn Turing có thể gọi nhiều lần; phải tính hệ số số lần gọi.

**Không theo dõi kích thước đầu vào mới.** Nếu \(m(n)\) tăng theo lũy thừa, phải đổi biến trước khi phát biểu cận theo \(m\).

**Để chi phí quy dẫn cùng bậc với cận nguồn.** Phép trừ hai hạng cùng bậc không bảo đảm giữ lại cận dưới.

**Trộn mô hình tính toán.** Cận so sánh, cận truy vấn, cận RAM và cận bit không thể hoán đổi tùy ý.

**Chuyển cận thời gian thành cận bộ nhớ.** Hai loại tài nguyên cần công thức và phân tích riêng.

**Áp dụng cận xác định cho thuật toán ngẫu nhiên mà không có định lý hỗ trợ.** Phải nêu loại bảo đảm và nguồn ngẫu nhiên.

**Cho rằng quy dẫn chính xác tự động bảo toàn xấp xỉ.** Bài toán xấp xỉ cần quan hệ định lượng giữa chất lượng nghiệm.

**Chọn bài toán nguồn quá yếu.** Quy dẫn hợp lệ vẫn có thể chỉ cho cận yếu; hãy chọn nguồn phản ánh phần khó quan trọng của bài toán đích.

## 16. Bài tập tự kiểm tra

### Bài 1 — Hướng quy dẫn

Muốn dùng cận dưới đã biết của bài toán \(A\) để chứng minh cận dưới cho \(B\), ta cần xây dựng hướng nào?

**Đáp án:** Quy dẫn \(A\) sang \(B\), tức dùng một bộ giải \(B\) để giải \(A\).

### Bài 2 — Thành phần của quy dẫn

Nêu ba thành phần chính của một quy dẫn thuật toán.

**Đáp án:** Biến đổi đầu vào, chạy bộ giải bài toán đích và biến đổi kết quả để thu lời giải bài toán nguồn.

### Bài 3 — Công thức chi phí

Nếu tiền xử lý tốn \(R(n)\), hậu xử lý tốn \(P(n)\), và bộ giải đích tốn \(T_B(m(n))\), hãy viết cận trên cho thuật toán nguồn được xây dựng.

**Đáp án:**

\[
T_A(n)\leq R(n)+T_B(m(n))+P(n).
\]

### Bài 4 — Chi phí thấp hơn bậc cận

Bài toán nguồn có cận dưới \(\Omega(n\log n)\). Hai bước chuyển đổi tốn \(O(n)\). Cận nào được chuyển cho bài toán đích nếu kích thước giữ tuyến tính?

**Đáp án:** \(\Omega(n\log n)\), vì \(O(n)=o(n\log n)\).

### Bài 5 — Chi phí cùng bậc

Bài toán nguồn có cận \(\Omega(n^2)\), nhưng tiền xử lý tốn \(O(n^2)\). Có thể kết luận bài toán đích có cận \(\Omega(n^2)\) từ phép quy dẫn đó không?

**Đáp án:** Không. Chi phí quy dẫn cùng bậc có thể chiếm toàn bộ cận nguồn; phép trừ không bảo đảm còn lại một cận dương cùng bậc.

### Bài 6 — Sắp xếp sang tính hạng

Vì sao thuật toán tính hạng mọi phần tử có thể được dùng để sắp xếp dãy khóa phân biệt?

**Đáp án:** Đặt phần tử \(x_i\) vào vị trí bằng hạng \(r_i\). Vì các khóa phân biệt nên các hạng là duy nhất và tạo thành các vị trí từ \(1\) đến \(n\).

### Bài 7 — Cận sắp xếp

Cận dưới số phép so sánh của sắp xếp \(n\) khóa phân biệt là bao nhiêu theo bậc tiệm cận?

**Đáp án:** \(\Omega(n\log n)\), suy ra từ số \(n!\) hoán vị và chiều cao cây quyết định.

### Bài 8 — Tìm cực tiểu và cực đại

Tìm cực tiểu cần ít nhất \(n-1\) phép so sánh. Vì sao cận này chuyển sang bài toán tìm cả cực tiểu lẫn cực đại?

**Đáp án:** Một thuật toán tìm cả hai cực trị cũng trả về cực tiểu; chỉ cần bỏ qua cực đại là giải được bài toán nguồn. Do đó bài toán đích cần ít nhất \(\Omega(n)\) phép so sánh.

### Bài 9 — Quy dẫn nhiều lần gọi

Một quy dẫn nguồn có cận \(\Omega(n^2)\), gọi bộ giải đích \(n\) lần và có chi phí ngoài lời gọi \(O(n)\). Cận tối thiểu suy ra cho mỗi lời gọi đích là bao nhiêu?

**Đáp án:** Từ \(n^2\leq nT_B(n)+O(n)\), suy ra \(T_B(n)=\Omega(n)\).

### Bài 10 — Kích thước tăng theo lũy thừa

Nếu kích thước đích \(m=\Theta(n^3)\) và cận nguồn là \(\Omega(n\log n)\), cận tương ứng theo \(m\) là gì?

**Đáp án:**

\[
\Omega(m^{1/3}\log m).
\]

### Bài 11 — Mô hình tính toán

Có thể dùng cận dưới sắp xếp trong mô hình so sánh để kết luận trực tiếp cận tương tự cho thuật toán đích được phép dùng phép toán trên biểu diễn bit không?

**Đáp án:** Không tự động. Phải kiểm tra phép quy dẫn và mô hình có tương thích hay không; thuật toán đích có thể khai thác thông tin mà mô hình so sánh không cho phép.

### Bài 12 — Bộ nhớ

Một phép quy dẫn cần lưu bản sao đầy đủ kích thước \(n\) của đầu vào. Có thể dùng nó để chuyển một cận bộ nhớ \(\Omega(n)\) từ nguồn sang đích mà không phân tích thêm không?

**Đáp án:** Không. Bộ nhớ phụ của phép quy dẫn đã là \(O(n)\), có thể chiếm hết cận nguồn. Cần thiết kế quy dẫn tiết kiệm bộ nhớ hơn hoặc phân tích lại cách cộng tài nguyên.

## 17. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách chuyển cận dưới bằng quy dẫn khi có thể:

- Phân biệt bài toán nguồn và bài toán đích.
- Chọn đúng hướng quy dẫn từ bài toán có cận sang bài toán đang xét.
- Viết rõ phép biến đổi đầu vào và phép khôi phục đầu ra.
- Chứng minh phép quy dẫn giữ tính đúng đắn trên mọi thể hiện hợp lệ.
- Thiết lập bất đẳng thức tổng chi phí và trừ chi phí quy dẫn.
- Xác định điều kiện để chi phí tiền/hậu xử lý không làm mất bậc cận.
- Theo dõi kích thước \(m(n)\) và đổi biến chính xác.
- Chuyển cận sắp xếp sang bài toán tính hạng.
- Chuyển cận tìm cực tiểu sang bài toán tìm cả hai cực trị.
- Phân biệt quy dẫn nhiều-một và quy dẫn Turing.
- Giữ đúng mô hình thời gian, bộ nhớ, so sánh, truy vấn hoặc bit.
- Nhận diện giới hạn khi thuật toán đích ngẫu nhiên hoặc chỉ cần xấp xỉ.

Quy dẫn biến một cận dưới đã biết thành công cụ cho bài toán mới. Để kết luận đúng, cần giữ đúng chiều \(A\to B\), chứng minh cách khôi phục lời giải, tính toàn bộ chi phí chuyển đổi và theo dõi kích thước đầu vào sau biến đổi. Khi chi phí quy dẫn thấp hơn bậc cận nguồn và mô hình tính toán tương thích, độ khó của bài toán nguồn buộc bài toán đích phải có cận dưới tương ứng.