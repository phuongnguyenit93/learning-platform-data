# Cách quy dẫn đa thức khác với quy dẫn bảo toàn cận thời gian chặt

Quy dẫn (reduction) là cách chuyển một bài toán thành bài toán khác để dùng thuật toán hoặc kết quả về độ khó của bài toán đích. Trong lý thuyết độ phức tạp, quy dẫn thời gian đa thức thường trả lời câu hỏi: “Nếu giải được bài toán B trong thời gian đa thức, ta có giải được bài toán A trong thời gian đa thức không?”. Nó bảo toàn tính dễ hoặc khó ở mức phân loại đa thức.

Trong phân tích thuật toán, đôi khi câu hỏi cần chi tiết hơn: “Nếu B có thuật toán \(O(n^{1.4})\), ta suy ra A có thuật toán với số mũ nào?”. Một quy dẫn đa thức thông thường có thể làm kích thước đầu ra tăng thành \(n^2\), \(n^3\) hoặc lớn hơn. Khi ghép với thuật toán của B, số mũ thời gian có thể bị nhân lên. Vì vậy, quy dẫn đa thức không tự động bảo toàn cận thời gian chặt.

Quy dẫn tinh (fine-grained reduction) được thiết kế để theo dõi chính xác hơn thời gian xây dựng thể hiện mới, kích thước đầu ra và cách tham số thay đổi. Mục tiêu là chuyển một cải thiện nhỏ về số mũ của bài toán đích thành một cải thiện có ý nghĩa cho bài toán nguồn, từ đó chứng minh các cận dưới có điều kiện như “không có thuật toán \(O(n^{2-\varepsilon})\)” nếu một giả thuyết độ khó chuẩn đúng.

Bài học này xây dựng công thức chi phí khi ghép một quy dẫn với thuật toán đích, giải thích hướng quy dẫn, phân biệt bảo toàn tính đa thức với bảo toàn số mũ, rồi trình bày cách đọc và sử dụng quy dẫn tinh trong chứng minh cận dưới.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa quy dẫn many-one thời gian đa thức giữa hai bài toán quyết định.
- Giải thích đúng hướng quy dẫn và hệ quả khi bài toán đích có thuật toán nhanh.
- Tính thời gian của thuật toán nguồn được tạo bằng cách quy dẫn rồi gọi bộ giải đích.
- Phân tích ảnh hưởng của thời gian xây dựng và kích thước đầu ra đến số mũ.
- Giải thích vì sao quy dẫn đa thức bảo toàn tính đa thức nhưng thường không bảo toàn cận thời gian chặt.
- Phân biệt quy dẫn many-one với quy dẫn Turing.
- Mô tả các yêu cầu của quy dẫn tinh: chi phí thấp, kích thước đầu ra và ánh xạ tham số.
- Suy ra điều kiện để một thuật toán đích cải thiện sẽ mâu thuẫn với giả thuyết cận dưới của bài toán nguồn.
- Phân biệt cận dưới vô điều kiện với cận dưới có điều kiện.
- Nhận biết các lỗi thường gặp khi chuyển cận dưới qua một quy dẫn.

## 2. Quy dẫn giữa hai bài toán là gì?

Gọi \(A\) và \(B\) là hai bài toán quyết định. Một thể hiện \(x\) của \(A\) cần được chuyển thành một thể hiện \(f(x)\) của \(B\).

Quy dẫn many-one (hay quy dẫn Karp) yêu cầu:

\[
x\in A \iff f(x)\in B.
\]

Nói cách khác, câu trả lời “có” hoặc “không” của thể hiện nguồn được giữ nguyên qua phép biến đổi.

Ngoài tính đúng đắn, ta còn giới hạn thời gian tính \(f\). Nếu \(f\) tính được trong thời gian đa thức theo kích thước đầu vào, ta viết:

\[
A\le_p B.
\]

Ký hiệu này có nghĩa A quy dẫn đa thức về B.

### 2.1. Hai điều kiện cốt lõi

Một quy dẫn đúng phải thỏa hai điều kiện:

1. **Bảo toàn câu trả lời:** \(x\) là thể hiện chấp nhận được của A khi và chỉ khi \(f(x)\) là thể hiện chấp nhận được của B.
2. **Tính được hiệu quả:** có thuật toán xây dựng \(f(x)\) trong thời gian đa thức theo kích thước \(x\).

Điều kiện thứ nhất bảo đảm bài toán được chuyển đúng. Điều kiện thứ hai bảo đảm bước chuyển không tự nó vượt ra ngoài lớp thời gian đa thức.

### 2.2. Hướng quy dẫn rất quan trọng

Nếu:

\[
A\le_p B
\]

và B có thuật toán thời gian đa thức, ta có thể giải A trong thời gian đa thức:

1. Nhận đầu vào \(x\) của A.
2. Tính \(y=f(x)\).
3. Chạy thuật toán giải B trên \(y\).
4. Trả lại câu trả lời của B.

Vì thế:

\[
B\in P \implies A\in P.
\]

Nếu A là bài toán NP-khó và A quy dẫn đa thức về B, thì B cũng NP-khó. Một thuật toán đa thức cho B sẽ kéo theo thuật toán đa thức cho A và do đó cho mọi bài toán trong NP.

Sơ đồ:

    Đầu vào x của A
          |
          v
    Tính y = f(x)
          |
          v
    Chạy bộ giải B trên y
          |
          v
    Trả lời cho A

Không được đảo chiều suy luận. Từ \(A\le_p B\) và A dễ giải không thể kết luận B dễ giải. Cũng không thể tự động kết luận \(B\le_p A\).

### 2.3. Ví dụ khái niệm: 3-SAT và CLIQUE

Một quy dẫn kinh điển chuyển một công thức 3-SAT thành một đồ thị cùng một số nguyên \(k\), sao cho công thức thỏa được khi và chỉ khi đồ thị có clique kích thước ít nhất \(k\).

Ý nghĩa của ví dụ:

- Công thức là thể hiện của bài toán nguồn.
- Đồ thị và \(k\) là thể hiện của bài toán đích.
- Quy dẫn phải bảo toàn tính thỏa mãn.
- Việc tạo đồ thị cần thời gian đa thức.

Nếu có bộ giải đa thức cho CLIQUE, ghép nó với phép chuyển này sẽ cho bộ giải đa thức cho 3-SAT. Kết luận ở đây là về tính đa thức; để so sánh các số mũ thời gian cụ thể, phải phân tích riêng chi phí tạo đồ thị và kích thước đồ thị.

## 3. Thời gian của thuật toán ghép

Đây là phép tính quan trọng nhất khi muốn chuyển một cận thời gian qua quy dẫn.

Giả sử:

- Đầu vào của A có kích thước \(n\).
- Quy dẫn \(f\) chạy trong \(O(n^c)\).
- Kích thước thể hiện đích \(f(x)\) không vượt \(O(n^d)\).
- B có thuật toán chạy trong \(O(m^k)\), với \(m\) là kích thước đầu vào của B.

Khi giải A bằng cách quy dẫn sang B, tổng thời gian là:

\[
T_A(n)
=
T_f(n)+T_B(|f(x)|).
\]

Thay các cận trên:

\[
T_A(n)
=
O(n^c)+O((n^d)^k).
\]

Suy ra:

\[
\boxed{
T_A(n)=O(n^c+n^{dk})
=O(n^{\max(c,dk)}).
}
\]

Công thức này cho thấy hai nguồn chi phí:

- Chi phí tự xây dựng thể hiện đích.
- Chi phí chạy thuật toán đích trên thể hiện đã được mở rộng.

Một thuật toán B có số mũ nhỏ vẫn có thể tạo ra thuật toán A với số mũ lớn nếu thể hiện đích tăng kích thước nhanh.

### 3.1. Ví dụ tính số mũ

Giả sử quy dẫn có:

\[
T_f(n)=O(n^{1.2}),
\qquad
m=O(n^{1.5}).
\]

Nếu B có thuật toán:

\[
T_B(m)=O(m^{1.1}),
\]

thì:

\[
T_A(n)
=
O(n^{1.2}+n^{1.5\cdot1.1})
=
O(n^{1.65}).
\]

Thuật toán đích có số mũ 1,1 nhưng thuật toán nguồn thu được có số mũ 1,65.

Nếu thay bộ giải B bằng \(O(m^{1.4})\), ta có:

\[
T_A(n)
=
O(n^{1.2}+n^{2.1})
=
O(n^{2.1}).
\]

Bởi vậy, muốn chuyển một cận dưới gần \(n^2\), phép quy dẫn có thể cần kiểm soát kích thước đầu ra rất chặt.

### 3.2. Khi kích thước đầu ra gần tuyến tính

Nếu:

\[
m=O(n),
\]

và thời gian quy dẫn là \(O(n^c)\), thì:

\[
T_A(n)=O(n^c+n^k).
\]

Nếu \(c\le k\), số mũ \(k\) được giữ nguyên trong cận trên của thuật toán ghép.

Tuy nhiên, nếu mục tiêu là chứng minh không thể có thuật toán dưới \(n^\alpha\), chi phí quy dẫn phải nhỏ hơn ngưỡng \(\alpha\). Một bước quy dẫn tốn \(n^\alpha\) đã tự chiếm toàn bộ ngân sách cần chứng minh, dù bộ giải đích có nhanh đến đâu.

### 3.3. Kích thước đầu ra và thời gian tạo đầu ra không thể tách rời

Một thuật toán không thể ghi ra một thể hiện dài \(n^d\) trong thời gian \(o(n^d)\) nếu phải xuất tường minh từng ký hiệu trong mô hình tính toán thông thường.

Vì vậy, thời gian quy dẫn và kích thước đầu ra có quan hệ. Dẫu vậy, vẫn cần ghi cả hai:

- Kích thước đầu ra quyết định chi phí của bộ giải đích.
- Thời gian quy dẫn quyết định chi phí phải trả trước khi gọi bộ giải.

Nếu thể hiện đích có cấu trúc nén hoặc được biểu diễn ngầm, phải nói rõ bộ giải đích nhận biểu diễn nào và kích thước nào được dùng để đo thời gian.

## 4. Quy dẫn đa thức bảo toàn điều gì?

Quy dẫn thời gian đa thức được thiết kế để bảo toàn khả năng giải trong thời gian đa thức.

Giả sử:

\[
T_f(n)=O(n^c),\qquad |f(x)|=O(n^d)
\]

và B có thuật toán đa thức:

\[
T_B(m)=O(m^k)
\]

với \(c,d,k\) là các hằng số.

Khi đó:

\[
T_A(n)=O(n^{\max(c,dk)}),
\]

vẫn là một đa thức theo \(n\).

Đó là lý do quy dẫn đa thức rất phù hợp cho các kết quả như:

- Chứng minh một bài toán thuộc P.
- Chứng minh NP-khó.
- Chứng minh NP-đầy đủ.
- Chuyển tính giải được trong thời gian đa thức giữa các bài toán.

Nhưng số mũ \(\max(c,dk)\) có thể rất khác \(k\). Do đó, quy dẫn đa thức không tự động bảo toàn:

- Số mũ thời gian.
- Hệ số hằng.
- Các thừa số logarit.
- Thời gian gần tuyến tính.
- Cận thời gian có dạng \(n^{\alpha-o(1)}\).
- Cận bộ nhớ hoặc số phép truy cập dữ liệu.

### 4.1. Ví dụ về mất mát số mũ

Giả sử B có thuật toán \(O(m^2)\). Quy dẫn từ A sang B tạo thể hiện có kích thước \(m=O(n^3)\), và bản thân quy dẫn chạy trong \(O(n^4)\).

Thuật toán ghép cho A có thời gian:

\[
O(n^4+(n^3)^2)=O(n^6).
\]

Kết quả này vẫn đa thức. Nhưng nó không cho ta thuật toán \(O(n^2)\), \(O(n^3)\) hay thậm chí \(O(n^4)\) cho A.

Nếu mục tiêu là nghiên cứu ranh giới giữa \(n^2\) và \(n^{2-\varepsilon}\), phép quy dẫn này quá tốn kém để bảo toàn thông tin cần thiết.

### 4.2. Quy dẫn có thể đủ cho NP-khó nhưng không đủ cho cận tinh

Một quy dẫn có kích thước đầu ra tăng đa thức là đủ để chứng minh NP-khó theo nghĩa chuẩn. Khi chứng minh cận dưới tinh, mức tăng đa thức đó có thể phá hủy số mũ.

Đây không phải lỗi của quy dẫn đa thức. Nó chỉ được thiết kế để bảo toàn một thuộc tính thô hơn: tính đa thức.

## 5. Quy dẫn many-one và quy dẫn Turing

Không phải mọi quy dẫn đều chỉ gọi bộ giải đích một lần.

### 5.1. Quy dẫn many-one

Quy dẫn many-one tính một thể hiện \(f(x)\) duy nhất và chuyển câu trả lời của B thành câu trả lời của A:

\[
x\in A\iff f(x)\in B.
\]

Đây là mô hình dễ phân tích chi phí ghép nhất.

### 5.2. Quy dẫn Turing

Quy dẫn Turing cho phép thuật toán giải A gọi bộ giải B như một oracle nhiều lần, có thể chọn truy vấn sau dựa trên câu trả lời trước.

Chi phí tổng quát gồm:

\[
T_A(n)
=
T_{\mathrm{điều\ phối}}(n)
+
\sum_{i=1}^{q}T_B(m_i),
\]

trong đó:

- \(q\) là số lần gọi oracle.
- \(m_i\) là kích thước truy vấn thứ \(i\).
- \(T_{\mathrm{điều\ phối}}\) là chi phí tạo truy vấn và xử lý câu trả lời.

Một quy dẫn Turing đa thức vẫn có thể bảo toàn tính đa thức, nhưng việc bảo toàn số mũ đòi hỏi kiểm soát số lần gọi, kích thước từng truy vấn và chi phí điều phối.

### 5.3. Vì sao phải nêu loại quy dẫn?

Khi một định lý nói “A quy dẫn về B”, cần biết:

- Một lần gọi hay nhiều lần gọi?
- Có được dùng câu trả lời trước để chọn truy vấn tiếp theo không?
- Kích thước truy vấn tối đa là bao nhiêu?
- Tổng thời gian tạo và xử lý truy vấn là bao nhiêu?

Không có các thông tin này, không thể tính chính xác chi phí của thuật toán ghép.

## 6. Quy dẫn bảo toàn cận thời gian chặt

Quy dẫn tinh (fine-grained reduction) nhằm chuyển một giả thuyết hoặc cận dưới về số mũ thời gian của bài toán nguồn sang bài toán đích với mức mất mát nhỏ.

Một dạng phân tích tổng quát dùng ba tham số:

- \(\alpha\): số mũ cận dưới giả định của bài toán nguồn.
- \(\gamma\): số mũ thời gian của phép quy dẫn.
- \(\delta\): số mũ tăng kích thước đầu ra.

Giả sử:

\[
T_{\mathrm{red}}(n)=O(n^{\gamma+o(1)}),
\]

\[
m=O(n^{\delta+o(1)}).
\]

Nếu bài toán đích có thuật toán:

\[
T_B(m)=O(m^{\beta+o(1)}),
\]

thì bài toán nguồn có thuật toán:

\[
T_A(n)
=
O(n^{\gamma+o(1)}+n^{\delta\beta+o(1)}).
\]

Vì vậy, số mũ của thuật toán nguồn được tạo ra xấp xỉ:

\[
\boxed{\max(\gamma,\delta\beta).}
\]

Nếu giả thuyết nguồn nói rằng không có thuật toán dưới \(n^\alpha\) (theo cách hiểu \(n^{\alpha-o(1)}\)), thì một thuật toán đích với:

\[
\gamma<\alpha
\quad\text{và}\quad
\delta\beta<\alpha
\]

sẽ tạo ra mâu thuẫn.

Nếu \(\gamma<\alpha\), điều kiện còn lại là:

\[
\beta<\frac{\alpha}{\delta}.
\]

Do đó, quy dẫn có thể chuyển cận dưới nguồn thành cận dưới đích với ngưỡng số mũ được điều chỉnh bởi hệ số tăng kích thước \(\delta\).

### 6.1. Trường hợp gần tuyến tính

Một mục tiêu thường gặp là có:

\[
m=n^{1+o(1)}
\]

và thời gian quy dẫn:

\[
T_{\mathrm{red}}(n)=n^{1+o(1)}.
\]

Khi bài toán nguồn có số mũ \(\alpha>1\), chi phí quy dẫn gần tuyến tính có thể nhỏ hơn ngân sách nguồn. Kích thước đích gần tuyến tính cũng giúp giữ gần nguyên số mũ của bộ giải đích.

Đây là lý do các quy dẫn tinh thường quan tâm đến việc tránh tạo ra thể hiện lớn hơn đáng kể so với đầu vào nguồn.

### 6.2. Cần phân biệt \(O(n^{1+o(1)})\) với \(O(n)\)

Ký hiệu \(n^{1+o(1)}\) cho phép các thừa số tăng chậm hơn mọi lũy thừa cố định của \(n\), chẳng hạn một số dạng thừa số polylogarithm.

Nó không nhất thiết bằng \(O(n)\). Trong phân tích tinh, các thừa số polylogarithm có thể được xem là nhỏ hơn mọi lũy thừa \(n^\varepsilon\), nhưng vẫn cần ghi chính xác khi kết luận yêu cầu cận chặt hơn.

## 7. Ví dụ số: chuyển một giả thuyết cận dưới

Giả sử bài toán nguồn A có giả thuyết:

\[
\text{Không có thuật toán }O(n^{2-\varepsilon})
\]

với mọi hằng số \(\varepsilon>0\) trong mô hình đang xét.

Ta có quy dẫn từ A sang B với:

\[
T_{\mathrm{red}}(n)=O(n^{1.2}),
\qquad
m=O(n^{1.5}).
\]

### 7.1. Thuật toán đích có số mũ 1,2

Giả sử B có thuật toán:

\[
T_B(m)=O(m^{1.2}).
\]

Khi đó:

\[
T_A(n)
=
O(n^{1.2}+n^{1.5\cdot1.2})
=
O(n^{1.8}).
\]

Đây là thuật toán \(O(n^{2-0.2})\) cho A, mâu thuẫn với giả thuyết nguồn.

Vì vậy, dưới giả thuyết đã nêu, B không thể có thuật toán \(O(m^{1.2})\) trong mô hình tương thích với quy dẫn.

### 7.2. Ngưỡng số mũ đích

Điều kiện tránh mâu thuẫn là:

\[
1.5\beta\ge2,
\]

nên:

\[
\beta\ge\frac43.
\]

Với các điều kiện và cách hiểu tiệm cận đã nêu, giả thuyết A chuyển thành cận dưới có điều kiện xấp xỉ \(m^{4/3-o(1)}\) cho B.

Đây là kết luận có điều kiện, không phải cận dưới vô điều kiện cho mọi bài toán B.

### 7.3. Khi chi phí quy dẫn quá lớn

Nếu thay vào đó:

\[
T_{\mathrm{red}}(n)=O(n^2),
\]

thì ngay cả khi B được giải trong thời gian gần như tức thời, thuật toán A thu được vẫn tốn \(O(n^2)\).

Phép quy dẫn không tạo ra thuật toán dưới \(n^2\), nên không thể dùng nó để mâu thuẫn với giả thuyết nguồn không có thuật toán \(n^{2-\varepsilon}\).

Điều này cho thấy thời gian quy dẫn là một phần thiết yếu của chứng minh, không chỉ là chi tiết triển khai.

## 8. Bảo toàn tham số và kích thước thể hiện

Trong một số bài toán, kích thước đầu vào không phải đại lượng duy nhất quan trọng. Một tham số \(k\) có thể đo độ phức tạp cấu trúc, số phần tử được chọn hoặc số lần thay đổi.

Một quy dẫn tinh cần theo dõi cả:

\[
n\longmapsto m,
\qquad
k\longmapsto k'.
\]

Nếu bộ giải đích có thời gian phụ thuộc cả \(m\) và \(k'\), chẳng hạn:

\[
T_B(m,k')=O(m^2+k'^3),
\]

thì sau quy dẫn phải thay đúng các biểu thức \(m(n,k)\) và \(k'(n,k)\). Không thể chỉ so sánh kích thước tổng quát rồi bỏ qua tham số.

### 8.1. Quy dẫn tham số không tự động bảo toàn số mũ theo n

Giả sử:

\[
m=O(n^2),\qquad k'=O(k).
\]

Nếu thuật toán đích chạy \(O(m+k'^3)\), thuật toán nguồn sau quy dẫn có thời gian:

\[
O(n^2+k^3+T_{\mathrm{red}}).
\]

Một cận tốt theo \(k\) có thể vẫn bị chi phối bởi \(n^2\). Cần xác định mục tiêu là cận theo \(n\), theo \(k\), hay theo cả hai.

### 8.2. Kích thước mã hóa

Một đồ thị có \(v\) đỉnh có thể được biểu diễn bằng:

- Ma trận kề với \(O(v^2)\) bit.
- Danh sách kề với kích thước phụ thuộc số cạnh.
- Một biểu diễn nén nếu cấu trúc cho phép.

Nếu một thuật toán được phân tích theo số đỉnh nhưng quy dẫn tạo đồ thị dày, chi phí đọc biểu diễn có thể lớn hơn đáng kể. Phải dùng cùng một định nghĩa kích thước khi tính cận.

## 9. Quy dẫn cho cận dưới có điều kiện

Nhiều cận dưới tinh dựa trên giả thuyết rằng một bài toán nền tảng không có thuật toán nhanh hơn một số mũ đã biết hoặc được tin là tối ưu.

Quy trình chứng minh thường là:

1. Phát biểu giả thuyết độ khó của A.
2. Xây dựng quy dẫn từ A sang B.
3. Chứng minh quy dẫn bảo toàn câu trả lời hoặc nghiệm.
4. Chứng minh thời gian quy dẫn đủ nhỏ.
5. Chứng minh kích thước đầu ra và tham số tăng không quá mức cho phép.
6. Giả sử B có thuật toán nhanh hơn ngưỡng.
7. Ghép quy dẫn với thuật toán B để tạo thuật toán A.
8. Tính số mũ của thuật toán A.
9. Chỉ ra nó mâu thuẫn với giả thuyết nguồn.
10. Kết luận B có cận dưới có điều kiện tương ứng.

### 9.1. Vì sao gọi là cận dưới có điều kiện?

Nếu giả thuyết nguồn chưa được chứng minh, kết luận cho B cũng phụ thuộc giả thuyết đó.

Ví dụ, từ một giả thuyết không có thuật toán \(O(n^{2-\varepsilon})\) cho A và một quy dẫn thích hợp, ta có thể kết luận có điều kiện rằng B không có thuật toán dưới một ngưỡng số mũ nhất định.

Không nên trình bày kết quả này như một định lý vô điều kiện. Cách viết đúng là:

> Nếu giả thuyết độ khó A đúng và quy dẫn thỏa các điều kiện đã chứng minh, thì B không có thuật toán với số mũ thấp hơn ngưỡng suy ra.

### 9.2. Cận dưới và thuật toán hiện có

Một cận dưới có điều kiện không nhất thiết chứng minh thuật toán hiện tại là tối ưu tuyệt đối. Nó cho biết một cải thiện vượt qua ngưỡng nào đó sẽ kéo theo hệ quả bị giả thuyết loại trừ.

Để xác định khoảng cách giữa thuật toán tốt nhất hiện có và cận dưới, cần trình bày cả hai:

- Cận trên: thuật toán cụ thể với thời gian đã chứng minh.
- Cận dưới: giới hạn suy ra từ giả thuyết và quy dẫn.

## 10. Ví dụ quy dẫn đa thức và quy dẫn tinh trả lời hai câu hỏi khác nhau

Giả sử ta có hai phép quy dẫn từ A sang B.

| Thuộc tính | Quy dẫn đa thức thông thường | Quy dẫn tinh |
|---|---|---|
| Tính đúng đắn | Bắt buộc | Bắt buộc |
| Thời gian xây dựng | Bất kỳ đa thức nào | Phải đủ thấp so với ngưỡng cần bảo toàn |
| Kích thước đầu ra | Có thể tăng thành \(n^c\) với \(c>1\) | Thường cần gần tuyến tính hoặc mức tăng được kiểm soát |
| Mục tiêu | Bảo toàn tính đa thức/độ khó NP | Bảo toàn số mũ hoặc cận thời gian gần chặt |
| Hệ quả | B dễ trong P kéo theo A dễ trong P | Thuật toán nhanh cho B có thể tạo cải thiện số mũ cho A |
| Mất mát | Có thể lớn nhưng vẫn là đa thức | Được định lượng rõ và giữ dưới ngưỡng |

Hai loại quy dẫn không đối lập nhau. Một quy dẫn tinh đủ điều kiện thường cũng là quy dẫn đa thức, nhưng thêm các bảo đảm định lượng mạnh hơn.

## 11. Những điều cần chứng minh trong một quy dẫn tinh

Một mô tả quy dẫn tinh nên cung cấp ít nhất các thành phần sau.

### 11.1. Tính đúng đắn

Chứng minh đầu vào nguồn là “có” khi và chỉ khi thể hiện đích là “có”, hoặc nghiệm của bài toán nguồn có thể được chuyển thành nghiệm đích và ngược lại theo yêu cầu của dạng quy dẫn.

### 11.2. Thời gian xây dựng

Đưa ra cận cụ thể:

\[
T_{\mathrm{red}}(n)=O(n^\gamma)
\]

hoặc dạng có thừa số logarit:

\[
T_{\mathrm{red}}(n)=O(n^\gamma\log^c n).
\]

Nếu số mũ là mục tiêu nghiên cứu, không nên viết đơn giản “đa thức” rồi bỏ qua \(\gamma\).

### 11.3. Kích thước đầu ra

Đưa ra cận:

\[
m=O(n^\delta)
\]

hoặc một quan hệ chặt hơn như \(m=n^{1+o(1)}\).

Cần xác định \(m\) là số bit của biểu diễn, số đỉnh, số phần tử hay đại lượng nào mà thuật toán đích dùng để đo đầu vào.

### 11.4. Ánh xạ tham số

Nếu bài toán có nhiều tham số, nêu từng tham số biến đổi như thế nào. Một tham số tăng từ \(k\) lên \(k^2\) có thể làm mất tính hữu ích của thuật toán tham số.

### 11.5. Tính chất thuật toán được bảo toàn

Nếu thuật toán đích là:

- Tất định.
- Ngẫu nhiên với thời gian kỳ vọng.
- Ngẫu nhiên với xác suất thành công cao.
- Thuật toán xấp xỉ.
- Thuật toán dùng bộ nhớ giới hạn.

thì quy dẫn cần bảo đảm phép ghép giữ được loại bảo đảm tương ứng.

Ví dụ, nếu bộ giải đích có xác suất lỗi \(\varepsilon\), phép quy dẫn không được làm tăng lỗi mà không có phân tích. Nếu bộ giải đích trả nghiệm xấp xỉ, cần chứng minh chất lượng nghiệm sau khi chuyển đổi.

## 12. Quy dẫn và độ phức tạp không gian

Bài học tập trung vào thời gian, nhưng cùng một nguyên tắc áp dụng cho bộ nhớ.

Giả sử phép quy dẫn tạo thể hiện đích có kích thước \(m\), và thuật toán B dùng \(S_B(m)\) bộ nhớ phụ.

Thuật toán A cần lưu:

- Đầu vào hoặc cấu trúc trung gian.
- Thể hiện \(f(x)\).
- Bộ nhớ phụ của thuật toán B.
- Dữ liệu cần thiết để chuyển kết quả trở lại.

Vì vậy, cận không gian của A có dạng:

\[
S_A(n)
=
S_{\mathrm{red}}(n)
+
S_B(m)
+
S_{\mathrm{post}}(n,m),
\]

tùy cách triển khai và có thể tái sử dụng bộ nhớ hay không.

Một quy dẫn có thời gian tốt nhưng tạo thể hiện rất lớn có thể làm cận bộ nhớ kém. Nếu mục tiêu là chứng minh cận dưới không gian, phải phân tích riêng kích thước biểu diễn và bộ nhớ làm việc.

## 13. Quy dẫn trong thuật toán ngẫu nhiên

Nếu thuật toán đích ngẫu nhiên, thời gian ghép có thể là kỳ vọng hoặc một bảo đảm xác suất cao.

Giả sử bộ giải B có:

\[
E[T_B(m)]\le O(m^\beta).
\]

Nếu bước quy dẫn xác định, tổng thời gian kỳ vọng của thuật toán nguồn là:

\[
E[T_A(n)]
=
T_{\mathrm{red}}(n)+E[T_B(m)].
\]

Nếu quy dẫn cũng ngẫu nhiên hoặc phụ thuộc vào dữ liệu ngẫu nhiên, cần xét kỳ vọng trên cả hai nguồn ngẫu nhiên và kiểm tra tính độc lập nếu lập luận sử dụng nó.

Nếu bộ giải B có xác suất lỗi \(\varepsilon_B\), và quy dẫn bảo toàn câu trả lời một cách chính xác, thuật toán ghép thường kế thừa xác suất lỗi đó. Nếu có nhiều lần gọi B, xác suất lỗi tổng có thể tăng; cần dùng hợp các biến cố hoặc cơ chế khuếch đại thích hợp.

Không nên chuyển một cận thời gian tất định sang một thuật toán ngẫu nhiên mà không nói rõ đang đo thời gian xấu nhất, kỳ vọng hay xác suất cao.

## 14. Cách kiểm tra một lập luận quy dẫn

Khi đọc một chứng minh, hãy lần theo chuỗi câu hỏi sau:

1. Bài toán nguồn là gì?
2. Bài toán đích là gì?
3. Hướng quy dẫn có đúng là nguồn sang đích không?
4. Câu trả lời hoặc nghiệm có được bảo toàn không?
5. Thời gian tạo thể hiện đích là bao nhiêu?
6. Kích thước đầu ra được đo theo đơn vị nào?
7. Bộ giải đích có số mũ nào theo kích thước đó?
8. Thời gian ghép là tổng hay tích của những đại lượng nào?
9. Số mũ sau khi ghép là bao nhiêu?
10. Giả thuyết nguồn cấm thuật toán nhanh hơn ngưỡng nào?
11. Thuật toán đích giả định có thực sự tạo ra mâu thuẫn không?
12. Kết luận là vô điều kiện hay có điều kiện?

Một phép quy dẫn có thể hoàn toàn hợp lệ về mặt đa thức nhưng không đủ mạnh để chứng minh cận thời gian tinh. Cần đánh giá nó theo mục tiêu của định lý đang chứng minh.

## 15. Các lỗi thường gặp

- **Đảo hướng quy dẫn.** Nếu A quy dẫn về B, thuật toán nhanh cho B giúp giải A.
- **Chỉ ghi “thời gian đa thức”.** Điều này không đủ để theo dõi số mũ.
- **Bỏ qua kích thước thể hiện đích.** Bộ giải B chạy theo \(m\), không nhất thiết theo \(n\).
- **Nhân số mũ sai.** Nếu \(m=n^\delta\) và B chạy \(m^\beta\), chi phí là \(n^{\delta\beta}\).
- **Bỏ qua thời gian quy dẫn.** Tổng thời gian là chi phí xây dựng cộng chi phí gọi bộ giải.
- **Cho rằng quy dẫn đa thức bảo toàn \(n^k\).** Nó chỉ bảo toàn tính đa thức nói chung.
- **Dùng quy dẫn có chi phí bằng cận dưới nguồn.** Khi đó bước quy dẫn tự nó đã tiêu hết ngân sách.
- **Không nêu loại quy dẫn.** Many-one và Turing có số lần gọi oracle khác nhau.
- **Không nêu đơn vị kích thước.** Số đỉnh và số bit biểu diễn đồ thị có thể khác bậc.
- **Bỏ qua tham số.** Kích thước tham số sau quy dẫn có thể tăng mạnh.
- **Gọi cận dưới có điều kiện là vô điều kiện.** Phải nêu giả thuyết nguồn.
- **Không kiểm tra xác suất lỗi.** Nhiều lần gọi một thuật toán ngẫu nhiên có thể làm tăng xác suất lỗi tổng.
- **Suy ra thuật toán tối ưu chỉ từ cận dưới.** Cần có cận trên đạt cùng bậc hoặc ngưỡng mới kết luận được khoảng cách.

## 16. Quy trình tính số mũ sau một quy dẫn

Cho các thông tin:

\[
T_{\mathrm{red}}(n)=O(n^\gamma),
\qquad
m=O(n^\delta),
\qquad
T_B(m)=O(m^\beta).
\]

Thực hiện:

**Bước 1.** Viết thời gian ghép:

\[
T_A(n)=T_{\mathrm{red}}(n)+T_B(m).
\]

**Bước 2.** Thay kích thước đầu ra:

\[
T_A(n)=O(n^\gamma+(n^\delta)^\beta).
\]

**Bước 3.** Nhân số mũ:

\[
(n^\delta)^\beta=n^{\delta\beta}.
\]

**Bước 4.** Lấy số mũ lớn hơn:

\[
\boxed{T_A(n)=O(n^{\max(\gamma,\delta\beta)}).}
\]

**Bước 5.** So sánh với giả thuyết nguồn \(n^{\alpha-o(1)}\).

Nếu:

\[
\max(\gamma,\delta\beta)<\alpha,
\]

thì thuật toán ghép nhanh hơn mức giả thuyết cho phép và tạo mâu thuẫn.

Nếu một trong hai số mũ bằng hoặc lớn hơn \(\alpha\), phép quy dẫn này chưa tạo ra mâu thuẫn cần thiết.

## 17. Bài tập tự kiểm tra

### Bài 1: Hướng quy dẫn

Biết \(A\le_p B\). Nếu B có thuật toán đa thức, ta suy ra điều gì?

**Lời giải.** Ta có thể biến đổi đầu vào A thành đầu vào B, chạy bộ giải B rồi trả câu trả lời. Do đó A cũng có thuật toán đa thức.

### Bài 2: Kích thước đầu ra tăng bậc hai

Phép quy dẫn chạy \(O(n^2)\), tạo đầu vào B có kích thước \(m=O(n^2)\). B có thuật toán \(O(m^3)\). Thời gian ghép là bao nhiêu?

**Lời giải.**

\[
T_A(n)=O(n^2+(n^2)^3)=O(n^6).
\]

### Bài 3: Tính ngưỡng số mũ

Nguồn A có giả thuyết không có thuật toán dưới \(n^3\). Quy dẫn chạy \(O(n^{1.5})\), tạo đầu vào đích kích thước \(m=O(n^2)\). B có thuật toán \(O(m^\beta)\). Với giá trị \(\beta\) nào thuật toán ghép mâu thuẫn với giả thuyết?

**Lời giải.** Thời gian ghép có số mũ lớn nhất giữa \(1.5\) và \(2\beta\). Vì \(1.5<3\), cần \(2\beta<3\), tức \(\beta<1.5\).

### Bài 4: Quy dẫn quá tốn kém

Nguồn A có giả thuyết cận dưới \(n^{2-o(1)}\), nhưng quy dẫn A sang B tốn \(O(n^2)\). Vì sao không thể dùng quy dẫn này để loại thuật toán nhanh cho B?

**Lời giải.** Ngay cả khi bộ giải B gần như miễn phí, thuật toán A ghép vẫn tốn \(O(n^2)\) do bước quy dẫn. Nó không tạo ra thuật toán \(n^{2-\varepsilon}\), nên không mâu thuẫn với giả thuyết.

### Bài 5: Gần tuyến tính

Một quy dẫn tạo thể hiện đích kích thước \(m=n^{1+o(1)}\), có chi phí \(n^{1+o(1)}\). Nếu nguồn có giả thuyết cận dưới \(n^{2-o(1)}\), tại sao quy dẫn này hữu ích?

**Lời giải.** Chi phí quy dẫn nhỏ hơn số mũ 2 và kích thước đầu ra gần tuyến tính. Một thuật toán đích có số mũ thấp hơn 2 một lượng cố định có thể tạo ra thuật toán nguồn nhanh hơn \(n^{2-o(1)}\), dẫn đến mâu thuẫn.

### Bài 6: Many-one và Turing

Một phép quy dẫn gọi bộ giải B nhiều lần, trong đó truy vấn tiếp theo phụ thuộc vào câu trả lời trước. Đây là dạng quy dẫn nào?

**Lời giải.** Đây là quy dẫn Turing. Cần tính số lần gọi, kích thước từng truy vấn và chi phí điều phối.

### Bài 7: Cận dưới có điều kiện

Một cận dưới cho B được suy ra từ giả thuyết độ khó A. Có được gọi nó là cận dưới vô điều kiện không?

**Lời giải.** Không. Kết luận phụ thuộc vào giả thuyết nguồn và các điều kiện của quy dẫn. Phải nêu rõ tính có điều kiện.

### Bài 8: Số đỉnh và kích thước biểu diễn

Một quy dẫn tạo đồ thị có \(n\) đỉnh. Có thể luôn nói kích thước đầu vào đích là \(O(n)\) không?

**Lời giải.** Không. Ma trận kề có \(O(n^2)\) ô; danh sách kề phụ thuộc số cạnh. Cần nêu cách biểu diễn và đo kích thước theo đúng mô hình.

## 18. Kết luận

Quy dẫn đa thức bảo toàn tính giải được trong thời gian đa thức: nếu bài toán đích có thuật toán đa thức thì bài toán nguồn cũng có. Nhưng nó không tự động bảo toàn số mũ thời gian, vì phép biến đổi có thể tốn nhiều thời gian và làm kích thước thể hiện đích tăng theo một lũy thừa của kích thước nguồn.

Khi quy dẫn chạy \(O(n^\gamma)\), tạo thể hiện đích kích thước \(O(n^\delta)\), và bộ giải đích chạy \(O(m^\beta)\), thuật toán ghép cho bài toán nguồn chạy:

\[
O(n^{\max(\gamma,\delta\beta)}).
\]

Quy dẫn tinh kiểm soát các đại lượng này đủ chặt để một cải thiện số mũ ở bài toán đích tạo ra cải thiện tương ứng ở bài toán nguồn. Nhờ đó, ta có thể chuyển giả thuyết độ khó thành cận dưới có điều kiện cho một bài toán khác.

Khi đọc hoặc xây dựng một quy dẫn, hãy kiểm tra hướng quy dẫn, tính đúng đắn, thời gian xây dựng, kích thước đầu ra, ánh xạ tham số và loại bảo đảm của thuật toán đích. Chỉ khi các yếu tố này được tính đầy đủ mới có thể kết luận một cận thời gian chặt đã được bảo toàn.
