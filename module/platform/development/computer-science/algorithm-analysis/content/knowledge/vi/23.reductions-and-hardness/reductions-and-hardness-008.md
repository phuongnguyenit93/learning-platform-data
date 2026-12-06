# NP-khó, NP-đầy đủ và điều kiện chứng minh tương ứng

Khi nghiên cứu một bài toán, ta thường muốn biết liệu có thể giải nó trong thời gian đa thức theo kích thước đầu vào hay không. Với một số bài toán, ta tìm được thuật toán đa thức. Với những bài toán khác, nhiều thuật toán đã biết vẫn cần thời gian tăng rất nhanh theo đầu vào, và việc tìm một thuật toán đa thức vẫn là câu hỏi mở. Lý thuyết độ khó tính toán cung cấp một cách so sánh bài toán bằng **quy dẫn** (reduction).

Hai khái niệm quan trọng là **NP-khó** (NP-hard) và **NP-đầy đủ** (NP-complete). Một bài toán NP-khó có độ khó ít nhất bằng mọi bài toán trong lớp NP theo loại quy dẫn đang xét. Một bài toán NP-đầy đủ vừa thuộc NP, vừa NP-khó. Vì vậy, để chứng minh một bài toán là NP-đầy đủ, ta phải hoàn thành hai phần chứng minh độc lập: chứng minh lời giải có thể được kiểm tra trong thời gian đa thức, và chứng minh bài toán đủ khó bằng một quy dẫn đa thức từ bài toán NP-đầy đủ đã biết.

Bài học này trình bày mô hình bài toán quyết định, chứng nhận và bộ kiểm tra, định nghĩa quy dẫn many-one đa thức, cách xác định đúng chiều quy dẫn, cùng các điều kiện cần cho chứng minh NP-khó và NP-đầy đủ. Ví dụ quy dẫn từ 3-SAT sang CLIQUE minh họa cách xây dựng phép biến đổi và chứng minh hai chiều. Ta cũng xem xét chuỗi quy dẫn, bài toán tối ưu, hệ quả nếu một bài toán NP-khó có thuật toán đa thức, và các lỗi thường gặp khi lập luận độ khó. Nội dung thuộc phạm vi **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi ta đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán; trong chương **Quy dẫn và độ khó**, trọng tâm là so sánh độ khó bằng các phép biến đổi có thể tính được trong thời gian đa thức.

## 1. Bài toán quyết định và lớp P

Trong định nghĩa chuẩn của NP, ta thường biểu diễn một bài toán quyết định bằng một ngôn ngữ:

\[
L\subseteq\Sigma^*,
\]

trong đó \(\Sigma^*\) là tập mọi chuỗi hữu hạn trên bảng chữ cái \(\Sigma\). Một đầu vào \(x\) thuộc \(L\) có đáp án YES; nếu \(x\notin L\), đáp án là NO.

Ví dụ:

- **CLIQUE:** Cho đồ thị \(G=(V,E)\) và số nguyên \(k\). Hỏi \(G\) có một clique gồm ít nhất \(k\) đỉnh không?
- **VERTEX-COVER:** Cho đồ thị \(G=(V,E)\) và số nguyên \(k\). Hỏi có tập đỉnh kích thước không quá \(k\) sao cho mọi cạnh có ít nhất một đầu mút trong tập đó không?
- **3-SAT:** Cho công thức logic dạng hội của các mệnh đề, mỗi mệnh đề có ba literal. Hỏi có phép gán chân trị làm công thức đúng không?

Lớp **P** gồm các bài toán quyết định có thuật toán xác định giải trong thời gian đa thức theo độ dài mã hóa đầu vào. Nếu độ dài đầu vào là \(N\), thời gian đa thức có dạng \(O(N^c)\) với một hằng số \(c\) không phụ thuộc đầu vào.

Độ dài mã hóa rất quan trọng. Nếu một số nguyên \(M\) được viết ở dạng nhị phân, độ dài biểu diễn của nó là \(O(\log M)\), không phải \(O(M)\). Khi nói thời gian đa thức, ta đo theo số bit của đầu vào, trừ khi mô hình khác được nêu rõ.

## 2. Lớp NP và chứng nhận

Lớp **NP** gồm các bài toán quyết định mà với mọi đầu vào có đáp án YES, tồn tại một chứng nhận (certificate) có độ dài đa thức để một bộ kiểm tra xác định xác minh trong thời gian đa thức.

Ta có thể mô tả bằng bộ kiểm tra \(V\):

\[
x\in L
\iff
\exists y,\ |y|\le \operatorname{poly}(|x|)
\text{ sao cho }V(x,y)=1,
\]

trong đó \(V\) chạy trong thời gian đa thức theo tổng độ dài đầu vào và chứng nhận.

Chứng nhận \(y\) là bằng chứng ứng viên cho câu trả lời YES. Bộ kiểm tra không cần tìm chứng nhận; nó chỉ cần kiểm tra một chứng nhận được cung cấp.

### 2.1. Ví dụ chứng nhận cho CLIQUE

Đầu vào là đồ thị \(G=(V,E)\) và số nguyên \(k\). Chứng nhận là danh sách \(k\) đỉnh:

\[
y=(v_1,v_2,\ldots,v_k).
\]

Bộ kiểm tra xác minh:

1. Có đúng \(k\) đỉnh được liệt kê.
2. Các đỉnh đều thuộc \(V\) và đôi một khác nhau.
3. Với mọi cặp \(i<j\), cạnh \((v_i,v_j)\) thuộc \(E\).

Có \(O(k^2)\) cặp cần kiểm tra. Nếu đồ thị được mã hóa bằng danh sách cạnh hoặc ma trận kề, các kiểm tra có thể thực hiện trong thời gian đa thức theo kích thước đầu vào. Vì vậy, CLIQUE thuộc NP.

### 2.2. Ví dụ chứng nhận cho 3-SAT

Với công thức có \(n\) biến, chứng nhận là phép gán \(n\) giá trị TRUE/FALSE. Bộ kiểm tra thay các giá trị vào từng literal, kiểm tra từng mệnh đề và xác nhận toàn bộ công thức có đúng hay không.

Phép kiểm tra cần thời gian tuyến tính theo kích thước công thức nếu cách biểu diễn phù hợp. Do đó, 3-SAT thuộc NP.

### 2.3. NP không có nghĩa là “không đa thức”

Tên NP bắt nguồn từ nondeterministic polynomial time. Cách hiểu bằng chứng nhận cho thấy NP là lớp bài toán có thể kiểm tra chứng nhận YES trong thời gian đa thức.

Ta biết:

\[
P\subseteq NP.
\]

Nếu có thuật toán đa thức để tự tìm đáp án, ta cũng có thể kiểm tra đáp án trong thời gian đa thức. Câu hỏi liệu \(P=NP\) hay \(P\ne NP\) vẫn chưa được giải quyết.

Không nên hiểu NP là “non-polynomial”. Một bài toán trong NP có thể thuộc P; ví dụ các bài toán tìm đường đi ngắn nhất hoặc kiểm tra tính liên thông đều có thuật toán đa thức.

## 3. Quy dẫn đa thức many-one

Cho hai bài toán quyết định \(A\) và \(B\). Ta nói \(A\) quy dẫn đa thức về \(B\), ký hiệu:

\[
\boxed{A\le_p B,}
\]

nếu tồn tại một hàm biến đổi \(f\) thỏa mãn:

1. \(f\) tính được trong thời gian đa thức.
2. Với mọi đầu vào \(x\):

   \[
   x\in A\iff f(x)\in B.
   \]

Đây là quy dẫn đa thức many-one (còn gọi là quy dẫn Karp). Một đầu vào của \(A\) được biến thành đúng một đầu vào của \(B\), sao cho đáp án YES/NO được bảo toàn.

### 3.1. Ý nghĩa của hai điều kiện

Điều kiện tính được trong thời gian đa thức bảo đảm phép biến đổi không tự nó tốn thời gian quá lớn. Điều kiện tương đương đáp án bảo đảm lời giải cho đầu vào đã biến đổi cho ta thông tin chính xác về đầu vào gốc.

Nếu \(x\in A\) nhưng \(f(x)\notin B\), hoặc ngược lại, phép biến đổi không phải quy dẫn hợp lệ.

### 3.2. Hệ quả quan trọng

Nếu:

\[
A\le_p B
\]

và \(B\in P\), thì \(A\in P\). Ta giải \(A\) bằng cách:

1. Tính \(f(x)\) trong thời gian đa thức.
2. Chạy thuật toán đa thức cho \(B\) trên \(f(x)\).
3. Trả về cùng đáp án cho \(x\).

Tổng của hai thời gian đa thức vẫn là đa thức, vì kích thước \(f(x)\) cũng bị chặn đa thức theo \(|x|\).

Do đó, chiều \(A\le_p B\) có nghĩa \(B\) ít nhất khó bằng \(A\) theo phép so sánh độ khó này. Ta biến bài toán \(A\) thành một trường hợp của \(B\).

## 4. Định nghĩa NP-khó

Một bài toán quyết định \(B\) là **NP-khó** nếu mọi bài toán trong NP đều quy dẫn đa thức về \(B\):

\[
\boxed{
\forall A\in NP,\quad A\le_p B.
}
\]

Nói cách khác, \(B\) khó ít nhất bằng mọi bài toán trong NP theo quy dẫn many-one đa thức.

Để chứng minh định nghĩa này trực tiếp, ta sẽ phải đưa ra quy dẫn từ mọi bài toán \(A\in NP\), điều này thường không thực tế. Ta dùng một định lý nền tảng:

Nếu \(A\) đã biết là NP-đầy đủ và:

\[
A\le_p B,
\]

thì \(B\) là NP-khó.

Lý do: với mọi \(C\in NP\), vì \(A\) NP-đầy đủ nên \(C\le_p A\). Theo tính bắc cầu của quy dẫn:

\[
C\le_p A\le_p B,
\]

nên \(C\le_p B\). Điều này đúng với mọi \(C\in NP\), đúng theo định nghĩa NP-khó.

### 4.1. NP-khó không đòi hỏi bài toán thuộc NP

Định nghĩa NP-khó không yêu cầu \(B\in NP\). Vì vậy, một bài toán NP-khó có thể:

- Thuộc NP, khi đó nếu đồng thời thỏa điều kiện này thì nó NP-đầy đủ.
- Không thuộc NP, chẳng hạn vì không có chứng nhận YES độ dài đa thức được kiểm tra trong thời gian đa thức.
- Là một bài toán quyết định không thuộc NP; định nghĩa NP-khó không yêu cầu bài toán đích phải có bộ kiểm tra đa thức.
- Được gọi là NP-khó theo quy ước mở rộng cho bài toán tối ưu. Khi đó cần nêu rõ phiên bản quyết định tương ứng hoặc loại quy dẫn dùng để chuyển độ khó.

Vì thế, không được kết luận “NP-khó nên thuộc NP”.

## 5. Định nghĩa NP-đầy đủ

Một bài toán \(B\) là **NP-đầy đủ** (NP-complete) khi và chỉ khi thỏa mãn cả hai điều kiện:

\[
\boxed{B\in NP}
\]

và:

\[
\boxed{B\text{ là NP-khó}.}
\]

Hay viết gọn:

\[
\boxed{B\in NP\ \land\ \forall A\in NP,\ A\le_p B.}
\]

Hai điều kiện trả lời hai câu hỏi khác nhau:

- \(B\in NP\): nếu câu trả lời là YES, có chứng nhận ngắn và kiểm tra được trong thời gian đa thức.
- \(B\) NP-khó: mọi bài toán trong NP có thể biến đổi về \(B\) trong thời gian đa thức.

Một bài toán NP-đầy đủ vừa nằm trong NP, vừa là một trong những bài toán khó nhất của NP theo quy dẫn đang dùng.

## 6. Ba loại kết luận cần phân biệt

| Kết luận | Điều kiện phải chứng minh |
|---|---|
| \(B\in NP\) | Có chứng nhận YES độ dài đa thức và bộ kiểm tra đa thức |
| \(B\) NP-khó | Mọi bài toán trong NP quy dẫn về \(B\); thực tế thường dùng một bài toán NP-đầy đủ đã biết \(A\) với \(A\le_p B\) |
| \(B\) NP-đầy đủ | Cả \(B\in NP\) và \(B\) NP-khó |

Một chứng minh chỉ đưa ra chứng nhận cho \(B\) mới hoàn thành phần thuộc NP. Nó chưa nói gì về độ khó. Ngược lại, một quy dẫn từ bài toán NP-đầy đủ đã biết chứng minh độ khó, nhưng chưa tự chứng minh \(B\in NP\).

## 7. Chiều quy dẫn đúng khi chứng minh NP-khó

Đây là điểm dễ nhầm nhất.

Muốn chứng minh bài toán mới \(B\) là NP-khó, ta phải lấy một bài toán đã biết khó \(A\) và chứng minh:

\[
\boxed{A\le_p B.}
\]

Ta biến đầu vào của bài toán nguồn \(A\) thành đầu vào của bài toán đích \(B\). Nếu giải được \(B\) nhanh, ta sẽ giải được \(A\) nhanh.

Sơ đồ:

~~~text
Đầu vào x của A
       |
       | biến đổi f trong thời gian đa thức
       v
Đầu vào f(x) của B
       |
       | thuật toán giải B
       v
Đáp án của B = đáp án của A
~~~

Nếu chứng minh ngược:

\[
B\le_p A,
\]

ta chỉ cho thấy \(A\) ít nhất khó bằng \(B\). Điều này không chứng minh \(B\) khó; bài toán \(B\) có thể dễ hơn rất nhiều.

### 7.1. Mẹo ghi nhớ

- Nguồn \(A\): bài toán đã biết khó.
- Đích \(B\): bài toán mới muốn chứng minh khó.
- Mũi tên đi từ nguồn sang đích: \(A\le_p B\).
- Nếu giải được đích, ta giải được nguồn.

Hãy tự hỏi: “Nếu tôi có hộp đen giải \(B\), tôi có thể dùng nó để giải \(A\) không?” Nếu câu trả lời là có và phần biến đổi đa thức, chiều quy dẫn đang đúng cho chứng minh NP-khó.

## 8. Điều kiện của một phép biến đổi hợp lệ

Một phép biến đổi \(f\) dùng trong quy dẫn phải được kiểm tra trên ba khía cạnh.

### 8.1. Tính đúng của phép biến đổi

Phải chứng minh với mọi đầu vào \(x\):

\[
x\in A\iff f(x)\in B.
\]

Thông thường tách thành hai chiều:

- Nếu \(x\) là YES-instance của \(A\), chứng minh \(f(x)\) là YES-instance của \(B\).
- Nếu \(f(x)\) là YES-instance của \(B\), chứng minh \(x\) là YES-instance của \(A\).

Chỉ chứng minh một chiều là chưa đủ cho quy dẫn many-one.

### 8.2. Thời gian xây dựng

Phải mô tả cách tạo \(f(x)\) và chứng minh thuật toán tạo ra nó chạy trong thời gian đa thức theo kích thước \(x\).

Không đủ để nói “ta tạo một đồ thị tương ứng”. Cần chỉ ra số đỉnh, số cạnh, số biến, số mệnh đề hoặc các thành phần được tạo ra đều bị chặn đa thức.

### 8.3. Kích thước đầu ra

Nếu \(f\) chạy trong thời gian đa thức, đầu ra không thể có độ dài lớn hơn số bước ghi ra theo một mô hình máy tính thông thường. Tuy vậy, trong bài chứng minh, vẫn nên nêu rõ kích thước đầu ra để người đọc kiểm tra tính đa thức.

Ví dụ, nếu tạo một đỉnh cho mỗi lần xuất hiện literal và một cạnh cho mỗi cặp đỉnh thỏa điều kiện, số đỉnh tuyến tính và số cạnh tối đa là bình phương số lần xuất hiện literal. Cả hai đều đa thức.

## 9. Ví dụ nền: 3-SAT quy dẫn về CLIQUE

Ta dùng 3-SAT làm bài toán nguồn. 3-SAT đã biết là NP-đầy đủ. Bài toán đích là CLIQUE:

**CLIQUE:** Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\), hỏi có tập \(k\) đỉnh đôi một kề nhau không?

Ta sẽ xây dựng quy dẫn:

\[
\boxed{3SAT\le_p CLIQUE.}
\]

### 9.1. Đầu vào của 3-SAT

Giả sử công thức có dạng:

\[
\varphi=C_1\land C_2\land\cdots\land C_m,
\]

trong đó mỗi mệnh đề \(C_j\) chứa đúng ba literal. Một literal là biến \(x\) hoặc phủ định \(\neg x\).

Ví dụ:

\[
\varphi=(x_1\lor\neg x_2\lor x_3)
\land(\neg x_1\lor x_2\lor x_4).
\]

Ta cần biến công thức thành một đồ thị sao cho công thức thỏa được khi và chỉ khi đồ thị có clique kích thước \(m\).

### 9.2. Xây dựng đồ thị

Tạo một đỉnh cho mỗi lần xuất hiện literal trong mỗi mệnh đề. Đỉnh được gắn nhãn bằng cặp (mệnh đề, literal occurrence). Nếu có \(m\) mệnh đề, mỗi mệnh đề có ba literal, đồ thị có \(3m\) đỉnh.

Chỉ nối hai đỉnh khi thỏa cả hai điều kiện:

1. Hai đỉnh đến từ hai mệnh đề khác nhau.
2. Hai literal được gắn nhãn không mâu thuẫn, nghĩa là chúng không phải \(x\) và \(\neg x\) của cùng một biến.

Đặt:

\[
k=m.
\]

Không có cạnh giữa hai đỉnh thuộc cùng một mệnh đề. Các cạnh chỉ nối những lựa chọn literal có thể đồng thời đúng.

### 9.3. Chiều thuận: công thức thỏa được thì có clique

Giả sử có phép gán làm \(\varphi\) đúng. Vì \(\varphi\) là phép AND của các mệnh đề, mỗi \(C_j\) có ít nhất một literal đúng.

Với mỗi mệnh đề, chọn một đỉnh đại diện cho một literal đúng trong mệnh đề đó. Ta chọn được đúng \(m\) đỉnh, mỗi mệnh đề đóng góp một đỉnh.

Xét hai đỉnh được chọn từ hai mệnh đề khác nhau. Cả hai literal đều đúng theo cùng một phép gán, nên chúng không thể là một cặp mâu thuẫn \(x\) và \(\neg x\). Theo quy tắc xây dựng, hai đỉnh này có cạnh nối.

Mọi cặp đỉnh được chọn đều kề nhau. Vì vậy, các đỉnh tạo thành clique kích thước \(m\).

Suy ra:

\[
\varphi\in3SAT\implies(G,m)\in CLIQUE.
\]

### 9.4. Chiều ngược: có clique thì công thức thỏa được

Giả sử \(G\) có clique gồm \(m\) đỉnh.

Vì không có cạnh giữa hai đỉnh cùng mệnh đề, clique không thể chứa hai đỉnh từ cùng một mệnh đề. Có đúng \(m\) mệnh đề và clique có \(m\) đỉnh, nên clique phải chứa đúng một đỉnh từ mỗi mệnh đề.

Các đỉnh trong clique đôi một có cạnh. Theo quy tắc xây dựng, không có hai literal được chọn nào mâu thuẫn nhau. Ta có thể gán các biến sao cho mọi literal được chọn đều đúng; các biến không xuất hiện trong những literal được chọn có thể gán tùy ý.

Mỗi mệnh đề có một literal được chọn và literal đó đúng. Vì thế, mọi mệnh đề đều đúng, nên \(\varphi\) thỏa được.

Suy ra:

\[
(G,m)\in CLIQUE\implies\varphi\in3SAT.
\]

Kết hợp hai chiều:

\[
\boxed{
\varphi\in3SAT
\iff
(G,m)\in CLIQUE.
}
\]

### 9.5. Thời gian xây dựng

Đồ thị có \(3m\) đỉnh. Ta có thể xét mọi cặp đỉnh, kiểm tra chúng có thuộc hai mệnh đề khác nhau và có literal không mâu thuẫn hay không. Có \(O(m^2)\) cặp đỉnh, và mỗi kiểm tra có thể thực hiện trong thời gian đa thức theo độ dài tên biến.

Do đó, đồ thị được xây dựng trong thời gian đa thức. Phép biến đổi là quy dẫn many-one đa thức:

\[
3SAT\le_p CLIQUE.
\]

Vì 3-SAT NP-đầy đủ, CLIQUE là NP-khó.

### 9.6. Hoàn tất điều kiện NP-đầy đủ cho CLIQUE

Ta đã chứng minh CLIQUE NP-khó. Ở phần chứng nhận, ta cũng đã chỉ ra một danh sách \(k\) đỉnh là chứng nhận có thể kiểm tra trong thời gian đa thức. Do đó:

\[
CLIQUE\in NP.
\]

Kết hợp:

\[
\boxed{CLIQUE\text{ là NP-đầy đủ}.}
\]

Ví dụ này thể hiện cấu trúc của một chứng minh hoàn chỉnh: quy dẫn từ bài toán nguồn NP-đầy đủ, chứng minh tương đương hai chiều, chứng minh phép biến đổi đa thức, rồi chứng minh bài toán đích thuộc NP.

## 10. Một chuỗi quy dẫn khác: CLIQUE, Independent Set và Vertex Cover

Các quy dẫn có thể nối thành chuỗi. Ta minh họa bằng hai bài toán đồ thị.

### 10.1. CLIQUE quy dẫn về INDEPENDENT SET

Cho đồ thị \(G=(V,E)\), đồ thị bù \(\overline G\) có cùng tập đỉnh và có cạnh giữa hai đỉnh phân biệt khi và chỉ khi cạnh đó không thuộc \(E\).

Một tập đỉnh là clique trong \(G\) khi và chỉ khi nó là tập độc lập trong \(\overline G\). Vì vậy:

\[
(G,k)\in CLIQUE
\iff
(\overline G,k)\in INDEPENDENT\ SET.
\]

Phép tạo đồ thị bù chạy trong thời gian đa thức. Do đó:

\[
CLIQUE\le_p INDEPENDENT\ SET.
\]

### 10.2. INDEPENDENT SET quy dẫn về VERTEX-COVER

Một tập \(S\subseteq V\) là độc lập khi không có cạnh nào nối hai đỉnh trong \(S\). Điều này tương đương với việc tập bù \(V\setminus S\) phủ mọi cạnh: mỗi cạnh phải có ít nhất một đầu mút ngoài \(S\).

Do đó:

\[
(G,k)\in INDEPENDENT\ SET
\iff
(G,|V|-k)\in VERTEX\text{-}COVER.
\]

Phép biến đổi chỉ cần tính \(|V|-k\), nên chạy trong thời gian đa thức.

### 10.3. Tính bắc cầu

Ta có:

\[
3SAT\le_p CLIQUE
\le_p INDEPENDENT\ SET
\le_p VERTEX\text{-}COVER.
\]

Theo tính bắc cầu, cả INDEPENDENT SET và VERTEX-COVER đều NP-khó. Mỗi bài cũng thuộc NP vì chứng nhận tương ứng có thể kiểm tra trong thời gian đa thức. Do đó, cả hai đều NP-đầy đủ.

## 11. Tính bắc cầu của quy dẫn

Nếu:

\[
A\le_p B
\quad\text{và}\quad
B\le_p C,
\]

thì:

\[
\boxed{A\le_p C.}
\]

Giả sử \(f\) biến đầu vào \(A\) thành đầu vào \(B\), còn \(g\) biến đầu vào \(B\) thành đầu vào \(C\). Ta dùng hợp thành:

\[
h(x)=g(f(x)).
\]

Vì \(f\) và \(g\) đều tính được trong thời gian đa thức, và kích thước đầu ra của mỗi phép biến đổi bị chặn đa thức, \(h\) cũng tính được trong thời gian đa thức.

Đồng thời:

\[
x\in A
\iff f(x)\in B
\iff g(f(x))\in C.
\]

Vì vậy, \(h\) là quy dẫn đa thức từ \(A\) về \(C\).

Tính bắc cầu cho phép bắt đầu từ một bài toán NP-đầy đủ đã quen thuộc và xây dựng chuỗi quy dẫn đến bài toán mới.

## 12. Chứng minh một bài toán mới là NP-khó

Giả sử \(B\) là bài toán mới. Một mẫu chứng minh chuẩn:

1. Chọn bài toán nguồn \(A\) đã biết NP-đầy đủ.
2. Nêu rõ đầu vào của \(A\) và \(B\).
3. Với mỗi đầu vào \(x\) của \(A\), xây dựng đầu vào \(f(x)\) của \(B\).
4. Chứng minh \(f\) tính được trong thời gian đa thức.
5. Chứng minh chiều thuận: \(x\in A\Rightarrow f(x)\in B\).
6. Chứng minh chiều ngược: \(f(x)\in B\Rightarrow x\in A\).
7. Kết luận \(A\le_p B\), rồi dùng tính NP-đầy đủ của \(A\) để kết luận \(B\) NP-khó.

Không cần chứng minh mọi bài toán trong NP quy dẫn trực tiếp về \(B\), vì định lý bắc cầu đã xử lý phần đó.

## 13. Chứng minh một bài toán mới là NP-đầy đủ

Để kết luận \(B\) NP-đầy đủ, cần thêm một phần:

### Phần A: chứng minh \(B\in NP\)

- Đưa ra dạng chứng nhận cho mọi đầu vào YES.
- Chứng minh chứng nhận có độ dài đa thức.
- Mô tả bộ kiểm tra.
- Chứng minh bộ kiểm tra chạy trong thời gian đa thức.
- Bảo đảm bộ kiểm tra chấp nhận khi và chỉ khi chứng nhận hợp lệ.

### Phần B: chứng minh \(B\) NP-khó

- Chọn \(A\) đã biết NP-đầy đủ.
- Xây dựng quy dẫn \(A\le_p B\).
- Chứng minh phép biến đổi đa thức.
- Chứng minh hai chiều tương đương.

### Kết luận

Chỉ sau khi cả hai phần đều hoàn tất, ta mới được kết luận:

\[
\boxed{B\text{ là NP-đầy đủ}.}
\]

Nếu chỉ hoàn thành phần B, kết luận đúng là NP-khó. Không được tự động thêm điều kiện \(B\in NP\).

## 14. Bài toán tối ưu và phiên bản quyết định

Nhiều bài toán thực tế yêu cầu tìm lời giải tốt nhất, không chỉ trả lời YES/NO:

- Tìm clique lớn nhất.
- Tìm vertex cover nhỏ nhất.
- Tìm tour có tổng trọng số nhỏ nhất.
- Tìm lịch có makespan nhỏ nhất.

Các bài toán này là bài toán tối ưu. Định nghĩa NP-đầy đủ chuẩn áp dụng cho bài toán quyết định, nên ta thường xét phiên bản quyết định tương ứng.

Ví dụ, bài toán tối ưu Vertex Cover yêu cầu tìm tập phủ đỉnh nhỏ nhất. Phiên bản quyết định hỏi:

\[
\text{Có vertex cover kích thước không quá }k\text{ hay không?}
\]

Phiên bản quyết định này thuộc NP-đầy đủ.

Nếu có thuật toán đa thức giải bài toán tối ưu chính xác, ta có thể dùng nó để trả lời phiên bản quyết định bằng cách tính kích thước nghiệm tối ưu và so sánh với \(k\). Vì vậy, thuật toán đa thức cho bài toán tối ưu sẽ kéo theo thuật toán đa thức cho phiên bản quyết định.

Đây là lý do người ta thường nói bài toán tối ưu Vertex Cover là NP-khó. Cần phân biệt cách dùng thuật ngữ này với định nghĩa hình thức NP-đầy đủ cho ngôn ngữ quyết định.

## 15. Hệ quả nếu giải được một bài toán NP-khó trong thời gian đa thức

Giả sử \(B\) là NP-khó và \(B\in P\). Với mọi \(A\in NP\), theo định nghĩa:

\[
A\le_p B.
\]

Như đã chứng minh, nếu \(B\in P\), thì \(A\in P\). Do đó:

\[
NP\subseteq P.
\]

Mà \(P\subseteq NP\), nên:

\[
\boxed{P=NP.}
\]

Vì vậy, nếu \(P\ne NP\), không có thuật toán đa thức cho bất kỳ bài toán NP-khó nào trong mô hình quy dẫn đã nêu. Kết luận này áp dụng cho thuật toán giải đúng mọi đầu vào theo bảo đảm đang xét.

Điều đó không có nghĩa mọi trường hợp cụ thể của bài toán đều khó. Một số đầu vào có thể giải rất nhanh; độ khó NP-khó là phát biểu về toàn bộ bài toán và trường hợp xấu nhất.

## 16. NP-đầy đủ là một lớp tương đương về độ khó

Nếu \(A\) và \(B\) đều NP-đầy đủ, thì:

\[
A\le_p B
\quad\text{và}\quad
B\le_p A.
\]

Vì \(A\in NP\) và \(B\) NP-khó, chiều đầu đúng. Chiều còn lại cũng đúng theo cách tương tự.

Điều này không có nghĩa hai bài toán giống nhau hoặc có cùng thời gian chạy trên mọi đầu vào. Nó có nghĩa mỗi bài có thể được biến đổi sang bài kia trong thời gian đa thức, nên việc tìm thuật toán đa thức cho một bài sẽ dẫn đến thuật toán đa thức cho bài còn lại.

Các bài toán NP-đầy đủ có thể khác nhau rất nhiều về cấu trúc, cách biểu diễn, hằng số và độ khó của các trường hợp thực tế.

## 17. Quy dẫn many-one và các loại quy dẫn khác

Trong bài học này, ký hiệu \(\le_p\) chỉ quy dẫn many-one đa thức:

\[
x\in A\iff f(x)\in B.
\]

Một loại khác là quy dẫn Turing đa thức, trong đó thuật toán giải \(A\) được phép gọi bộ giải \(B\) nhiều lần, có thể chọn truy vấn sau dựa trên kết quả trước.

Quy dẫn Turing đa thức linh hoạt hơn many-one. Vì vậy, khi phát biểu NP-khó, phải nói rõ đang dùng loại quy dẫn nào. Các định lý NP-đầy đủ chuẩn trong giáo trình thường dùng quy dẫn many-one đa thức.

Ngoài ra còn có:

- Quy dẫn bảo toàn xấp xỉ, dùng khi nghiên cứu độ khó của thuật toán gần đúng.
- Quy dẫn ngẫu nhiên, cho phép phép biến đổi dùng ngẫu nhiên với một mức lỗi xác định.
- Quy dẫn trong độ phức tạp tham số, theo dõi cách tham số biến đổi.

Không thể thay một loại quy dẫn bằng loại khác mà không kiểm tra điều kiện định lý đang áp dụng.

## 18. Độ phức tạp của phép biến đổi cũng là một phần của chứng minh

Giả sử phép biến đổi tạo ra một đồ thị có số đỉnh bằng \(2^n\), trong khi đầu vào gốc chỉ dài \(O(n)\). Dù có thể mô tả đồ thị bằng một công thức ngắn, nếu quy dẫn yêu cầu xuất tường minh toàn bộ đồ thị thì phép biến đổi có thể cần thời gian mũ.

Khi đó, đây không phải quy dẫn đa thức theo kích thước đầu vào gốc.

Một quy dẫn hợp lệ phải kiểm tra:

- Số đối tượng được tạo ra.
- Số quan hệ hoặc ràng buộc được tạo ra.
- Độ dài biểu diễn của các số nguyên mới.
- Thời gian xây dựng từng đối tượng và quan hệ.
- Việc đầu ra có thể được ghi ra trong thời gian đa thức.

Nếu một tham số \(k\) được chuyển thành \(2^k\), cần xem \(k\) là một phần của đầu vào được mã hóa thế nào. Không được kết luận phép biến đổi đa thức chỉ vì số phép toán đa thức theo giá trị số của tham số.

## 19. Vì sao phải dùng bài toán nguồn đã biết NP-đầy đủ?

Khi chọn bài toán nguồn \(A\), ta cần biết chắc nó NP-đầy đủ hoặc ít nhất NP-khó theo cùng loại quy dẫn.

Nếu chỉ biết \(A\in NP\), rồi chứng minh:

\[
A\le_p B,
\]

ta chưa đủ cơ sở kết luận \(B\) NP-khó. Một bài toán dễ trong P cũng thuộc NP; quy dẫn từ bài toán dễ sang \(B\) không chứng minh \(B\) khó.

Ví dụ, nếu \(A\in P\), việc \(A\le_p B\) chỉ nói rằng một bài toán dễ có thể biểu diễn qua \(B\). Nó không kéo theo mọi bài toán trong NP quy dẫn về \(B\).

Vì vậy, phải ghi rõ nguồn \(A\) đã được biết là NP-đầy đủ hoặc NP-khó trước khi dùng nó làm nền tảng chứng minh.

## 20. Chứng nhận cho bài toán đích cần được thiết kế cẩn thận

Khi chứng minh \(B\in NP\), không phải lúc nào chứng nhận cũng là toàn bộ lời giải tối ưu. Nó chỉ cần đủ để kiểm tra câu trả lời YES.

Ví dụ với CLIQUE:

- Không cần chứng nhận rằng clique là lớn nhất.
- Chỉ cần cung cấp \(k\) đỉnh đôi một kề nhau.
- Bộ kiểm tra xác nhận tập đó có kích thước ít nhất \(k\).

Với bài toán tối ưu, chứng nhận cho phiên bản quyết định thường là một nghiệm đạt ngưỡng:

- Vertex Cover: danh sách không quá \(k\) đỉnh phủ mọi cạnh.
- TSP quyết định: một tour có tổng trọng số không quá ngưỡng \(B\).
- Scheduling: một lịch thỏa các ràng buộc và hoàn thành trước deadline.

Bộ kiểm tra không cần chứng minh nghiệm được cung cấp là tối ưu; nó chỉ cần xác nhận nghiệm đạt ngưỡng yêu cầu.

## 21. Những kết luận không được suy ra từ NP-khó

NP-khó không tự động có nghĩa:

- Mọi đầu vào đều cần thời gian mũ.
- Không tồn tại thuật toán thực tế tốt cho các trường hợp thường gặp.
- Không có thuật toán xấp xỉ.
- Bài toán không thuộc NP.
- Bài toán chắc chắn không có thuật toán đa thức.
- Một thuật toán heuristic không thể tìm được nghiệm tốt.

Kết luận chuẩn là: nếu có thuật toán đa thức giải đúng bài toán NP-khó theo mô hình many-one đa thức, thì \(P=NP\). Khi chưa biết \(P\ne NP\), đây là hệ quả có điều kiện, không phải chứng minh rằng thuật toán đa thức chắc chắn không tồn tại.

Đối với bài toán tối ưu, độ khó xấp xỉ cần các quy dẫn bảo toàn xấp xỉ hoặc những định lý riêng. NP-khó của phiên bản quyết định không tự động cho biết tỷ lệ xấp xỉ tốt nhất có thể đạt.

## 22. Kiểm tra một chứng minh NP-khó

Trước khi kết luận, hãy tự trả lời:

| Câu hỏi | Điều cần có |
|---|---|
| Bài toán nguồn là gì? | Một bài đã biết NP-đầy đủ hoặc NP-khó |
| Chiều quy dẫn có đúng không? | Nguồn khó \(A\) quy dẫn về đích mới \(B\) |
| Ánh xạ được định nghĩa đầy đủ chưa? | Mọi đầu vào \(x\) tạo được một \(f(x)\) hợp lệ |
| Có bảo toàn đáp án không? | Chứng minh cả \(x\in A\Rightarrow f(x)\in B\) và chiều ngược |
| Có đa thức không? | Thời gian xây dựng và kích thước đầu ra đều đa thức |
| Có dùng đúng loại quy dẫn không? | Many-one, Turing hoặc loại khác được nêu rõ |

Nếu thiếu một mục, chứng minh độ khó chưa hoàn chỉnh.

## 23. Kiểm tra một chứng minh NP-đầy đủ

Ngoài bảng kiểm tra NP-khó, cần kiểm tra phần thuộc NP:

| Câu hỏi | Điều cần có |
|---|---|
| Chứng nhận là gì? | Dữ liệu đủ để chứng minh một đầu vào YES |
| Độ dài chứng nhận? | Bị chặn bởi đa thức theo kích thước đầu vào |
| Bộ kiểm tra? | Thuật toán xác định kiểm tra chứng nhận |
| Tính đúng của bộ kiểm tra? | Chấp nhận đúng các chứng nhận hợp lệ và không chấp nhận chứng nhận sai |
| Thời gian kiểm tra? | Đa thức theo kích thước đầu vào và chứng nhận |
| Phần NP-khó? | Có một quy dẫn hợp lệ từ bài toán NP-đầy đủ đã biết |

Chỉ khi cả hai bảng đều đạt, kết luận NP-đầy đủ mới có cơ sở.

## 24. Các lỗi thường gặp khi chứng minh

- **Đảo chiều quy dẫn.** Muốn chứng minh \(B\) NP-khó, phải chứng minh \(A\le_p B\) từ một bài toán nguồn đã biết khó.
- **Chỉ chứng minh một chiều tương đương.** Quy dẫn many-one cần \(x\in A\iff f(x)\in B\).
- **Dùng bài toán nguồn chỉ biết thuộc NP.** Cần nguồn đã biết NP-đầy đủ hoặc NP-khó.
- **Quên chứng minh phép biến đổi đa thức.** Một ánh xạ đúng về logic nhưng cần thời gian mũ không phải quy dẫn đa thức.
- **Bỏ qua kích thước mã hóa.** Thời gian phải đa thức theo số bit của đầu vào, không chỉ theo giá trị số của tham số.
- **Kết luận NP-đầy đủ chỉ từ NP-khó.** Phải chứng minh thêm \(B\in NP\).
- **Kết luận NP-khó chỉ từ \(B\in NP\).** Chứng nhận dễ kiểm tra không chứng minh bài toán khó.
- **Nhầm NP với non-polynomial.** NP bao gồm P.
- **Coi mọi bài toán tối ưu là bài toán NP.** Định nghĩa NP chuẩn dành cho bài toán quyết định; tối ưu thường được gọi NP-khó qua phiên bản quyết định hoặc quy dẫn thích hợp.
- **Cho rằng NP-khó nghĩa mọi trường hợp đều khó.** Độ khó là phát biểu worst-case về bài toán, không phải từng đầu vào.
- **Dùng cận NP-khó để kết luận độ khó xấp xỉ.** Muốn có kết luận xấp xỉ cần quy dẫn và định lý phù hợp.
- **Áp dụng lập luận cho Monte Carlo như thuật toán zero-error.** Khi cho phép sai với xác suất dương, phải xử lý mức lỗi trong mô hình quy dẫn hoặc cận độ phức tạp.

## 25. Quy trình làm bài chứng minh

Khi đề bài yêu cầu “chứng minh \(B\) là NP-đầy đủ”, có thể triển khai theo trình tự:

1. **Xác định phiên bản quyết định:** viết rõ đầu vào và câu hỏi YES/NO.
2. **Chứng minh \(B\in NP\):** nêu chứng nhận, bộ kiểm tra, độ dài và thời gian kiểm tra.
3. **Chọn bài toán nguồn:** ưu tiên một bài NP-đầy đủ đã biết có cấu trúc gần với \(B\).
4. **Xây dựng ánh xạ:** mô tả cách tạo \(f(x)\) từ đầu vào nguồn.
5. **Chứng minh chiều thuận:** lời giải YES của nguồn tạo lời giải YES của đích.
6. **Chứng minh chiều ngược:** lời giải YES của đích suy ra lời giải YES của nguồn.
7. **Phân tích thời gian:** đếm số đối tượng và thao tác cần để tạo \(f(x)\).
8. **Kết luận quy dẫn:** ghi rõ \(A\le_p B\), rồi kết luận \(B\) NP-khó.
9. **Kết luận NP-đầy đủ:** kết hợp với \(B\in NP\).
10. **Nêu hệ quả có điều kiện:** nếu \(B\) có thuật toán đa thức thì \(P=NP\).

Trong bài viết, nên đặt tên rõ cho đầu vào nguồn, đầu vào đích, tham số và chứng nhận để tránh nhầm lẫn giữa hai bài toán.

## 26. Bài tập tự kiểm tra

**Câu 1.** Lớp NP được định nghĩa bằng chứng nhận như thế nào?

**Đáp án:** Một đầu vào YES có chứng nhận độ dài đa thức mà bộ kiểm tra xác định có thể xác minh trong thời gian đa thức; đầu vào NO không có chứng nhận được chấp nhận.

**Câu 2.** Quy dẫn many-one đa thức \(A\le_p B\) cần thỏa điều kiện nào?

**Đáp án:** Có hàm \(f\) tính được trong thời gian đa thức và bảo toàn đáp án: \(x\in A\) khi và chỉ khi \(f(x)\in B\).

**Câu 3.** Muốn chứng minh bài toán mới \(B\) là NP-khó, phải quy dẫn theo chiều nào?

**Đáp án:** Từ bài toán nguồn \(A\) đã biết NP-đầy đủ sang bài toán mới: \(A\le_p B\).

**Câu 4.** Hai điều kiện để \(B\) NP-đầy đủ là gì?

**Đáp án:** \(B\in NP\) và \(B\) NP-khó.

**Câu 5.** Vì sao một quy dẫn từ bài toán chỉ biết thuộc NP chưa đủ chứng minh NP-khó?

**Đáp án:** Bài toán nguồn có thể nằm trong P; quy dẫn từ một bài toán dễ không cho thấy mọi bài toán trong NP quy dẫn về bài toán đích.

**Câu 6.** Trong quy dẫn 3-SAT sang CLIQUE, vì sao clique kích thước \(m\) phải chọn một literal từ mỗi mệnh đề?

**Đáp án:** Không có cạnh giữa hai đỉnh thuộc cùng mệnh đề, nên clique chỉ có tối đa một đỉnh từ mỗi mệnh đề. Có \(m\) mệnh đề và clique có \(m\) đỉnh, nên phải có đúng một đỉnh từ mỗi mệnh đề.

**Câu 7.** Nếu một bài toán NP-khó có thuật toán đa thức giải đúng mọi đầu vào, hệ quả là gì?

**Đáp án:** Mọi bài toán trong NP cũng có thuật toán đa thức nhờ quy dẫn, nên \(P=NP\).

---

NP-khó và NP-đầy đủ là hai khái niệm được xác định bằng quy dẫn đa thức. Để chứng minh \(B\) NP-khó, ta lấy một bài toán nguồn đã biết NP-đầy đủ \(A\) và xây dựng quy dẫn \(A\le_p B\), kèm theo chứng minh bảo toàn đáp án ở cả hai chiều và phân tích thời gian đa thức. Để chứng minh \(B\) NP-đầy đủ, còn phải chứng minh \(B\in NP\) bằng một chứng nhận có độ dài đa thức và bộ kiểm tra đa thức. Quy dẫn phải đi từ bài toán đã biết khó sang bài toán mới; đảo chiều không chứng minh được độ khó của đích. Nếu một bài toán NP-khó có thuật toán đa thức giải đúng mọi đầu vào, ta suy ra \(P=NP\), nhưng điều đó không có nghĩa mọi trường hợp cụ thể đều khó hoặc không thể tìm nghiệm gần đúng.
