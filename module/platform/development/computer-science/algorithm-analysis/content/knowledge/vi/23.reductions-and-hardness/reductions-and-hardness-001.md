# Quy dẫn như cách chuyển một bài toán thành bài toán khác

Khi đánh giá độ khó của một bài toán, ta thường muốn biết liệu một thuật toán đã biết có thể giải nó hay không, hoặc liệu nó có khó ít nhất như một bài toán nổi tiếng khác hay không. **Quy dẫn** (reduction) trả lời câu hỏi đó bằng cách biến mỗi đầu vào của bài toán này thành một đầu vào của bài toán khác sao cho quan hệ giữa đáp án được bảo toàn. Nhờ phép biến đổi này, một bộ giải cho bài toán đích có thể được dùng như một thành phần để giải bài toán ban đầu.

Quy dẫn là công cụ trung tâm trong phân tích độ phức tạp tính toán. Nó cho phép so sánh độ khó mà không cần tự xây dựng thuật toán tối ưu cho từng bài toán, đồng thời tạo cơ sở cho các chứng minh về lớp P, NP, NP-hard và NP-complete.

## 1. Ý tưởng: biến đổi đầu vào, giữ nguyên câu trả lời

Giả sử có hai bài toán quyết định:

- Bài toán \(A\): nhận một đầu vào \(x\) và trả lời YES hoặc NO.
- Bài toán \(B\): nhận một đầu vào \(y\) và cũng trả lời YES hoặc NO.

Một phép quy dẫn từ \(A\) sang \(B\) xây dựng một hàm biến đổi \(f\), nhận đầu vào \(x\) của \(A\) và tạo ra đầu vào \(f(x)\) của \(B\). Yêu cầu quan trọng là:

\[
x\text{ là YES của }A
\iff
f(x)\text{ là YES của }B.
\]

Hai chiều của dấu tương đương đều cần thiết. Nếu đầu vào YES của \(A\) luôn biến thành YES của \(B\), nhưng một số đầu vào NO của \(A\) cũng biến thành YES của \(B\), thì bộ giải \(B\) không thể giúp ta phân biệt chính xác mọi trường hợp của \(A\).

Có thể hình dung quy trình như sau:

~~~text
Đầu vào x của A
      |
      v
Biến đổi f(x)
      |
      v
Bộ giải cho B
      |
      v
Đáp án của B = đáp án của A
~~~

Phép quy dẫn không nhất thiết tự giải bài toán \(A\). Nó chỉ chuẩn bị một đầu vào tương đương cho bài toán \(B\), rồi sử dụng lời giải của \(B\) để lấy đáp án.

## 2. Quy dẫn đa thức và ký hiệu \(A \leq_p B\)

Trong phân tích độ phức tạp, loại quy dẫn thường dùng để so sánh độ khó là **quy dẫn many-one trong thời gian đa thức**, còn gọi là quy dẫn Karp. Ta viết:

\[
A\leq_p B.
\]

Ký hiệu này có nghĩa tồn tại một hàm \(f\) thỏa mãn hai điều kiện:

1. Có thể tính \(f(x)\) trong thời gian đa thức theo kích thước đầu vào \(x\).
2. Với mọi đầu vào \(x\), \(x\in A\) khi và chỉ khi \(f(x)\in B\).

Ở đây, xem bài toán quyết định như tập các chuỗi mã hóa những trường hợp có đáp án YES. Kích thước đầu vào là độ dài biểu diễn, thường ký hiệu \(|x|\). Vì thế, yêu cầu thời gian đa thức là \(O(|x|^c)\) với một hằng số \(c\) cố định.

Điều kiện thời gian đa thức bao gồm cả việc đọc, kiểm tra và ghi ra đầu vào mới. Một phép biến đổi tạo ra đầu vào có độ dài theo cấp số mũ sẽ không thể được xuất ra trong thời gian đa thức, nên không đáp ứng định nghĩa này.

Nếu có thuật toán giải \(B\) chạy trong thời gian \(T_B(m)\), ta có thể giải \(A\) bằng cách:

1. Tính \(y=f(x)\).
2. Chạy thuật toán giải \(B\) trên \(y\).
3. Trả lại đáp án mà thuật toán \(B\) đưa ra.

Thời gian tổng quát có dạng:

\[
T_A(n)=T_f(n)+T_B(|f(x)|),
\]

trong đó \(T_f(n)\) là thời gian tính phép biến đổi và \(n=|x|\). Vì \(f\) chạy trong thời gian đa thức, độ dài \(|f(x)|\) cũng bị chặn bởi một đa thức theo \(n\). Do đó, nếu \(B\) có thuật toán thời gian đa thức thì \(A\) cũng có thuật toán thời gian đa thức.

Nói ngắn gọn, quy dẫn \(A\leq_p B\) cho biết \(B\) đủ mạnh để giải \(A\) với phần chi phí bổ sung chỉ ở mức đa thức.

## 3. Hướng quy dẫn quyết định cách suy luận

Đây là điểm dễ nhầm nhất khi dùng quy dẫn. Trong \(A\leq_p B\), bài toán \(A\) được biến thành bài toán \(B\). Vì vậy, \(B\) ít nhất khó bằng \(A\), theo thước đo quy dẫn đa thức.

Từ \(A\leq_p B\), ta suy ra:

- Nếu \(B\in P\), thì \(A\in P\), vì có thể biến đổi rồi giải \(B\).
- Nếu \(A\) là NP-hard, thì \(B\) cũng là NP-hard.
- Nếu muốn chứng minh \(B\) khó, ta thường bắt đầu từ một bài toán \(A\) đã biết là khó và xây dựng \(A\leq_p B\).

Chiều suy luận này không thể đảo tùy ý. Từ \(A\leq_p B\) và việc \(A\) dễ, ta không kết luận được \(B\) dễ. Tương tự, việc \(B\) khó không chứng minh \(A\) khó, vì quy dẫn chỉ cho thấy bộ giải \(B\) có thể giải \(A\).

Một cách ghi nhớ là: **bài toán đứng bên phải có thể khó hơn bài toán đứng bên trái**. Khi đọc một chứng minh, hãy hỏi đầu vào của bài toán nào được chuyển thành đầu vào của bài toán nào trước khi kết luận về độ khó.

## 4. Ví dụ: Independent Set và Vertex Cover

Xét đồ thị vô hướng \(G=(V,E)\), với \(n=|V|\).

- **Independent Set**: cho \(G\) và ngưỡng \(k\), hỏi có tập đỉnh độc lập gồm ít nhất \(k\) đỉnh hay không. Tập đỉnh độc lập là tập mà không có cạnh nào nối hai đỉnh trong tập.
- **Vertex Cover**: cho \(G\) và ngưỡng \(c\), hỏi có tập đỉnh gồm không quá \(c\) đỉnh sao cho mỗi cạnh đều có ít nhất một đầu mút thuộc tập đó hay không. Tập như vậy được gọi là phủ đỉnh.

Trong phần xây dựng ánh xạ, giả sử các ngưỡng là số nguyên hợp lệ \(0\leq k,c\leq n\). Các giá trị ngoài khoảng này có thể được xử lý riêng như những trường hợp YES hoặc NO hiển nhiên trước khi áp dụng phép biến đổi.

Ta sẽ biến một trường hợp của Independent Set thành một trường hợp của Vertex Cover.

### 4.1. Quan hệ giữa hai tập đỉnh

Với một tập \(S\subseteq V\), xét phần bù \(C=V\setminus S\).

Ta có:

\[
S\text{ là tập độc lập}
\iff
V\setminus S\text{ là phủ đỉnh}.
\]

Giải thích hai chiều:

- Nếu \(S\) độc lập, không có cạnh nào có cả hai đầu mút cùng nằm trong \(S\). Vì vậy mỗi cạnh phải có ít nhất một đầu mút nằm ngoài \(S\), tức thuộc \(C\). Do đó \(C\) phủ mọi cạnh.
- Nếu \(C\) phủ mọi cạnh, không cạnh nào có cả hai đầu mút nằm trong phần bù \(S\). Vì vậy \(S\) là tập độc lập.

Kích thước hai tập liên hệ bởi:

\[
|C|=|V|-|S|=n-|S|.
\]

Vì thế, \(G\) có tập độc lập kích thước ít nhất \(k\) khi và chỉ khi \(G\) có phủ đỉnh kích thước không quá \(n-k\).

### 4.2. Xây dựng phép quy dẫn

Với đầu vào \((G,k)\) của Independent Set, tạo đầu vào:

\[
f(G,k)=(G,n-k)
\]

cho Vertex Cover. Phép biến đổi chỉ cần giữ nguyên đồ thị và tính \(n-k\), nên chạy trong thời gian đa thức theo kích thước đầu vào.

Từ quan hệ phần bù ở trên:

\[
(G,k)\in IndependentSet
\iff
(G,n-k)\in VertexCover.
\]

Do đó:

\[
IndependentSet\leq_p VertexCover.
\]

Nếu có một thuật toán giải Vertex Cover, ta có thể dùng nó để giải Independent Set: chuyển ngưỡng \(k\) thành \(n-k\), chạy bộ giải Vertex Cover và trả lại cùng đáp án YES hoặc NO.

Phép quy dẫn này cũng hoạt động theo chiều ngược lại. Từ trường hợp Vertex Cover \((G,c)\), ta tạo trường hợp Independent Set \((G,n-c)\). Vì vậy hai bài toán quyết định này quy dẫn đa thức cho nhau.

### 4.3. Một ví dụ nhỏ

Cho đồ thị có bốn đỉnh \(V=\{1,2,3,4\}\) và hai cạnh \(\{1,2\}\), \(\{2,3\}\). Đỉnh 4 không nối với đỉnh nào.

Tập \(S=\{1,3,4\}\) là độc lập vì không có cạnh nào nối hai đỉnh trong \(S\). Phần bù \(C=\{2\}\) phủ cả hai cạnh. Nếu bài toán Independent Set hỏi có tập độc lập kích thước ít nhất 3 hay không, đầu vào tương ứng của Vertex Cover hỏi có phủ đỉnh kích thước không quá \(4-3=1\) hay không. Cả hai câu trả lời đều là YES.

## 5. Quy dẫn dùng để chứng minh một bài toán khó

Giả sử ta biết bài toán \(A\) là NP-hard và muốn chứng minh bài toán mới \(B\) cũng NP-hard. Ta tìm một phép quy dẫn đa thức:

\[
A\leq_p B.
\]

Khi đó, nếu có thuật toán đa thức cho \(B\), ta có thể ghép phép biến đổi với thuật toán ấy để giải \(A\) trong thời gian đa thức. Điều này cho thấy \(B\) khó ít nhất như \(A\), nên \(B\) là NP-hard.

Để chứng minh \(B\) là NP-complete, cần thêm điều kiện \(B\in NP\). Điều kiện này thường được chứng minh bằng cách chỉ ra rằng với mọi trường hợp YES của \(B\), tồn tại một chứng cứ có kích thước đa thức và có thể kiểm tra trong thời gian đa thức.

Một chứng minh NP-complete thường có hai phần độc lập:

1. Chứng minh \(B\in NP\): mô tả chứng cứ và bộ kiểm tra đa thức.
2. Chứng minh \(B\) NP-hard: chọn bài toán NP-hard đã biết \(A\), rồi chứng minh \(A\leq_p B\).

Chỉ chứng minh \(B\in NP\) không cho biết \(B\) khó. Chỉ chứng minh \(B\) NP-hard cũng chưa đủ để kết luận \(B\) thuộc NP.

## 6. Quy trình thiết kế một phép quy dẫn

Khi xây dựng phép quy dẫn từ bài toán đã biết \(A\) sang bài toán cần nghiên cứu \(B\), có thể làm theo các bước sau:

1. **Chọn nguồn phù hợp.** Xác định bài toán \(A\) có độ khó đã được chứng minh và có cấu trúc gần với \(B\).
2. **Xác định đầu vào đích.** Tìm cách biểu diễn mỗi trường hợp \(x\) của \(A\) thành một trường hợp \(f(x)\) hợp lệ của \(B\).
3. **Thiết lập tương ứng.** Tìm mối quan hệ giữa nghiệm hoặc chứng cứ của hai bài toán. Với bài toán quyết định, cần bảo đảm cả chiều YES và chiều NO.
4. **Chứng minh bảo toàn đáp án.** Viết riêng hai chiều: nếu \(x\) là YES thì \(f(x)\) là YES; nếu \(f(x)\) là YES thì \(x\) là YES.
5. **Phân tích chi phí biến đổi.** Chứng minh có thể tính \(f(x)\) trong thời gian đa thức và kích thước đầu ra bị chặn đa thức theo kích thước đầu vào.
6. **Kết luận đúng hướng.** Nếu \(A\) khó và \(A\leq_p B\), suy ra \(B\) khó. Ghi rõ loại quy dẫn đang dùng.

Trong thực tế, phần khó nhất thường là chứng minh tương đương đáp án. Một phép biến đổi có vẻ hợp lý hoặc chạy nhanh vẫn chưa phải quy dẫn nếu nó làm thay đổi câu trả lời ở một số trường hợp.

## 7. Quy dẫn many-one và quy dẫn Turing

Quy dẫn đa thức many-one yêu cầu một lần biến đổi \(f(x)\), sau đó chỉ cần một lần gọi bộ giải \(B\). Đây là dạng phù hợp với ký hiệu \(A\leq_p B\) trong phần lớn các chứng minh NP-hard cơ bản.

Một khái niệm rộng hơn là **quy dẫn Turing trong thời gian đa thức**. Khi đó, thuật toán giải \(A\) được phép gọi bộ giải \(B\) nhiều lần, và các lần gọi có thể phụ thuộc vào kết quả của những lần trước. Thuật toán tổng thể vẫn phải chạy trong thời gian đa thức, tính cả thời gian xử lý và các lần gọi bộ giải.

Mọi quy dẫn many-one đa thức đều cho phép xây dựng một quy dẫn Turing đa thức, nhưng chiều ngược lại không nhất thiết đúng. Vì vậy, khi một tài liệu nói đến quy dẫn, cần đọc định nghĩa cụ thể thay vì mặc định mọi loại quy dẫn có cùng sức mạnh.

## 8. Tính bắc cầu và chuỗi quy dẫn

Quy dẫn many-one đa thức có tính bắc cầu. Nếu:

\[
A\leq_p B
\qquad\text{và}\qquad
B\leq_p C,
\]

thì:

\[
A\leq_p C.
\]

Thật vậy, gọi \(f\) là phép biến đổi từ \(A\) sang \(B\), và \(g\) là phép biến đổi từ \(B\) sang \(C\). Ta dùng phép biến đổi hợp thành \(h(x)=g(f(x))\). Hai phép biến đổi đều chạy trong thời gian đa thức, đầu ra của mỗi phép có kích thước đa thức, nên phép hợp thành cũng chạy trong thời gian đa thức. Tính bảo toàn đáp án được giữ qua cả hai bước.

Tính bắc cầu cho phép truyền kết quả độ khó qua một chuỗi bài toán. Nếu đã có \(A\leq_p B\), \(B\leq_p C\), và \(A\) là NP-hard, thì \(C\) cũng NP-hard.

## 9. Những lỗi thường gặp khi đọc và viết quy dẫn

| Lỗi | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Đảo hướng quy dẫn | \(A\leq_p B\) cho thấy \(B\) có thể giải \(A\), không phải chiều ngược lại | Ghi rõ đầu vào nào được biến đổi thành đầu vào nào |
| Chỉ chứng minh một chiều | Có thể làm một số trường hợp NO biến thành YES hoặc ngược lại | Chứng minh mệnh đề tương đương bằng hai chiều |
| Bỏ qua thời gian biến đổi | Một phép biến đổi quá chậm không bảo toàn kết luận về thời gian đa thức | Phân tích số bước và kích thước đầu ra |
| Chỉ nêu ý tưởng mà thiếu hàm biến đổi | Không thể xác minh ánh xạ có hợp lệ cho mọi đầu vào hay không | Viết rõ \(f(x)\) và miền giá trị |
| Nhầm NP-hard với NP-complete | NP-hard không tự động có nghĩa bài toán thuộc NP | Kiểm tra riêng điều kiện \(B\in NP\) |
| Dùng một bộ giải tối ưu khi đang định nghĩa bài toán quyết định mà không nêu ngưỡng | Hai dạng bài toán có đầu ra khác nhau | Chuyển phát biểu về dạng YES/NO với ngưỡng rõ ràng |

Khi kiểm tra một chứng minh, hãy thử các trường hợp biên như ngưỡng bằng 0, ngưỡng lớn hơn số phần tử, đồ thị rỗng hoặc đầu vào không có nghiệm. Những trường hợp này thường bộc lộ lỗi trong cách xác định đầu vào đích hoặc trong chứng minh bảo toàn đáp án.

## 10. Vai trò của quy dẫn trong phân tích thuật toán

Quy dẫn tạo ra một ngôn ngữ chung để so sánh bài toán dựa trên chi phí tính toán. Nó giúp trả lời ba câu hỏi quan trọng:

- Một bài toán có thể được giải bằng cách gọi bộ giải của bài toán khác hay không?
- Một thuật toán đa thức cho bài toán này có kéo theo thuật toán đa thức cho bài toán kia không?
- Độ khó đã biết của một bài toán có thể được chuyển sang bài toán mới bằng một phép biến đổi hiệu quả hay không?

Khi phân tích một thuật toán hoặc chứng minh độ khó, hãy luôn xác định rõ bài toán nguồn, bài toán đích, hàm biến đổi, điều kiện bảo toàn đáp án và chi phí thực hiện. Năm thành phần này làm cho lập luận quy dẫn có thể kiểm tra được và giúp tránh kết luận sai do nhầm chiều.
