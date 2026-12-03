# Vì sao NP-đầy đủ không phải chứng minh cận dưới hàm mũ vô điều kiện

Khi một bài toán được chứng minh là NP-đầy đủ, ta biết rằng nó đại diện cho mức độ khó của toàn bộ lớp NP dưới phép quy dẫn đa thức. Kết quả này rất mạnh để so sánh bài toán và chứng minh rằng một thuật toán đa thức cho bài toán đó sẽ kéo theo \(P=NP\). Tuy nhiên, nó **không chứng minh vô điều kiện rằng mọi thuật toán đều cần thời gian hàm mũ**.

Muốn khẳng định một cận dưới như \(2^{\Omega(n)}\), ta cần thêm giả thiết hoặc một định lý cận dưới phù hợp, đồng thời phải kiểm soát cách phép quy dẫn làm thay đổi kích thước đầu vào. Bài học này phân biệt điều NP-đầy đủ thực sự cho biết với những kết luận mạnh hơn thường được dùng trong phân tích thuật toán.

## 1. NP-đầy đủ cho biết điều gì?

Một bài toán quyết định \(B\) là **NP-đầy đủ** (NP-complete) khi thỏa mãn đồng thời:

1. \(B\in NP\): với mỗi trường hợp YES, tồn tại một chứng cứ có kích thước đa thức và có thể kiểm tra trong thời gian đa thức.
2. \(B\) là NP-hard: mọi bài toán trong NP có thể quy dẫn về \(B\) bằng phép quy dẫn many-one trong thời gian đa thức.

Điều kiện thứ hai có nghĩa là với mọi bài toán \(A\in NP\), tồn tại phép biến đổi đa thức \(f\) sao cho:

\[
x\in A\iff f(x)\in B.
\]

Nếu có thuật toán thời gian đa thức cho \(B\), ta có thể biến đổi đầu vào của bất kỳ bài toán \(A\in NP\), chạy thuật toán đó và nhận được đáp án của \(A\). Khi ấy mọi bài toán trong NP đều thuộc P, tức là \(P=NP\).

Vì vậy, với một bài toán NP-đầy đủ \(B\):

\[
B\in P\iff P=NP.
\]

Đây là hệ quả cốt lõi của NP-đầy đủ. Nếu giả sử \(P\ne NP\), ta kết luận \(B\notin P\). Nói cách khác, không có thuật toán tất định thời gian đa thức giải mọi đầu vào của \(B\) trong trường hợp xấu nhất.

## 2. Vì sao điều đó chưa cho cận dưới hàm mũ?

Phát biểu \(B\notin P\) chỉ loại trừ các thời gian bị chặn bởi một đa thức cố định. Nó không xác định tốc độ tăng cụ thể của thời gian chạy. Những dạng tăng sau đây đều không phải đa thức:

\[
n^{\log n},\qquad
2^{\sqrt{n}},\qquad
2^{n^{0.1}},\qquad
2^{\Theta(n)}.
\]

Các ví dụ này có tốc độ tăng rất khác nhau. Hai dạng \(2^{\sqrt n}\) và \(2^{n^{0.1}}\) vẫn là dưới hàm mũ theo \(n\), trong khi \(2^{\Theta(n)}\) là hàm mũ theo nghĩa thông dụng. Giả thiết \(P\ne NP\), nếu đúng, không tự nó phân biệt được các mức tăng này.

Đối với các bài toán NP-đầy đủ quen thuộc như SAT, hiện chưa có chứng minh vô điều kiện rằng mọi thuật toán tổng quát trong mô hình tính toán chuẩn đều cần thời gian \(2^{\Omega(n)}\) ở trường hợp xấu nhất. Ta có các thuật toán hàm mũ tổng quát và nhiều cải tiến thực tế, nhưng cận dưới hàm mũ mạnh thường dựa trên giả thiết bổ sung như ETH hoặc SETH.

Vì thế, ba kết luận sau có sức mạnh khác nhau:

| Phát biểu | Nội dung |
|---|---|
| \(B\) NP-đầy đủ | \(B\in NP\) và mọi bài toán trong NP quy dẫn đa thức về \(B\) |
| \(P\ne NP\) | Không có thuật toán đa thức cho bài toán NP-đầy đủ |
| ETH/SETH và quy dẫn thích hợp | Có thể suy ra những giới hạn mạnh hơn về thuật toán dưới hàm mũ hoặc tốc độ hàm mũ |

Không nên thay phát biểu thứ nhất bằng phát biểu thứ ba nếu chưa đưa ra giả thiết và chứng minh chuyển cận.

## 3. NP-đầy đủ là kết quả về trường hợp xấu nhất

Một chứng minh NP-đầy đủ cho bài toán quyết định nói về mọi đầu vào hợp lệ và độ khó trong trường hợp xấu nhất. Nó không trực tiếp cho biết:

- Hầu hết đầu vào thực tế có khó hay không.
- Một bộ dữ liệu cụ thể có giải được nhanh hay không.
- Thuật toán có thời gian trung bình lớn hay nhỏ.
- Thuật toán có thể xử lý tốt những lớp đầu vào có cấu trúc đặc biệt hay không.

Một bài toán NP-đầy đủ vẫn có thể có thuật toán chạy rất nhanh trên nhiều đầu vào thực tế, hoặc có thuật toán đa thức cho một lớp trường hợp riêng. Chẳng hạn, một bài toán trên đồ thị có thể khó trong trường hợp tổng quát nhưng dễ trên cây, đồ thị có độ rộng cây bị chặn, hoặc khi tham số đầu vào nhỏ.

Khi nói về cận dưới, cần nêu rõ đại lượng được đo và phạm vi:

- **Trường hợp xấu nhất:** thời gian lớn nhất trên mọi đầu vào có kích thước \(n\).
- **Trường hợp trung bình:** kỳ vọng theo một phân phối đầu vào đã xác định.
- **Theo tham số:** thời gian được biểu diễn theo kích thước đầu vào \(n\) và một tham số \(k\).
- **Theo mô hình:** máy Turing, mạch Boolean, mô hình RAM hoặc một mô hình hạn chế khác.

Kết luận về độ khó trong một mô hình hoặc phân phối không tự động chuyển thành kết luận cho mô hình khác.

## 4. Quy dẫn đa thức bảo toàn độ khó đa thức, không tự động bảo toàn số mũ

Giả sử có phép quy dẫn many-one đa thức từ bài toán \(A\) sang bài toán \(B\):

\[
A\leq_p B.
\]

Với đầu vào \(x\) của \(A\), phép biến đổi tạo đầu vào \(f(x)\) của \(B\). Gọi:

- \(n=|x|\) là kích thước đầu vào nguồn.
- \(N=|f(x)|\) là kích thước đầu vào đích.
- \(R(n)\) là thời gian tính phép biến đổi.
- \(T_B(N)\) là thời gian của thuật toán giải \(B\).

Thuật toán giải \(A\) bằng cách quy dẫn rồi gọi bộ giải \(B\) có thời gian:

\[
T_A(n)\leq R(n)+T_B(N(n)).
\]

Định nghĩa quy dẫn đa thức bảo đảm \(R(n)\) và \(N(n)\) đều bị chặn bởi một đa thức theo \(n\). Điều này đủ để chuyển tính chất “có thuật toán đa thức” từ \(B\) sang \(A\). Nhưng một đa thức có thể làm kích thước tăng từ \(n\) lên \(n^2\), \(n^3\), hoặc \(n^d\). Khi thời gian chạy có dạng hàm mũ theo kích thước, sự tăng kích thước này làm thay đổi đáng kể số mũ.

### Ví dụ về độ phình kích thước

Giả sử phép quy dẫn tạo đầu vào có kích thước:

\[
N=\Theta(n^3).
\]

Nếu thuật toán cho \(B\) chạy trong \(2^{\sqrt[3]{N}}\), khi áp dụng lên đầu ra của phép quy dẫn, thời gian này trở thành:

\[
2^{\sqrt[3]{\Theta(n^3)}}=2^{\Theta(n)}.
\]

Đây vẫn là thời gian hàm mũ theo \(n\), chứ không phải dưới hàm mũ theo \(n\). Vì vậy, chỉ biết phép quy dẫn có kích thước đầu ra đa thức không đủ để chuyển mọi cận dưới hàm mũ với cùng số mũ.

Một hệ quả hữu ích là: nếu \(N=O(n^d)\) và thuật toán cho \(B\) chạy trong \(2^{o(N^{1/d})}\), thì thuật toán ghép sẽ giải \(A\) trong \(2^{o(n)}\), vì \(N^{1/d}=O(n)\) và chi phí đa thức \(R(n)\) cũng là \(2^{o(n)}\). Nếu một giả thiết cấm thuật toán dưới hàm mũ cho \(A\), ta suy ra giới hạn tương ứng cho \(B\).

Trường hợp đặc biệt, nếu phép quy dẫn có kích thước đầu ra tuyến tính \(N=O(n)\), một thuật toán \(2^{o(N)}\) cho \(B\) sẽ cho thuật toán \(2^{o(n)}\) cho \(A\). Khi đó việc chuyển cận dưới dưới hàm mũ thuận lợi hơn.

## 5. ETH: giả thiết về thời gian dưới hàm mũ cho 3-SAT

**Exponential Time Hypothesis (ETH)** là một giả thiết độ phức tạp cho rằng 3-SAT không có thuật toán giải trong thời gian dưới hàm mũ theo số biến. Một cách phát biểu thường dùng là không tồn tại thuật toán tất định giải mọi công thức 3-SAT có \(n\) biến trong thời gian:

\[
2^{o(n)}\cdot \operatorname{poly}(|\varphi|),
\]

trong đó \(|\varphi|\) là độ dài biểu diễn công thức và \(n\) là số biến.

ETH mạnh hơn phát biểu \(P\ne NP\) ở chỗ nó loại trừ một họ thuật toán dưới hàm mũ cho 3-SAT. Tuy nhiên, ETH vẫn là giả thiết chưa được chứng minh. Khi một bài báo dùng ETH để khẳng định cận dưới, kết luận đó là **cận dưới có điều kiện theo ETH**, không phải cận dưới vô điều kiện.

ETH thường được dùng cùng một phép quy dẫn từ 3-SAT sang bài toán đích \(B\). Trong các lập luận này, định lý thưa hóa (sparsification lemma) thường cho phép chuyển sang xét những công thức có số mệnh đề tuyến tính theo số biến, với chi phí và hằng số được kiểm soát. Nếu phép quy dẫn trên lớp công thức thưa giữ kích thước đầu ra tuyến tính theo số biến, một thuật toán dưới hàm mũ theo kích thước đầu vào của \(B\) sẽ tạo ra thuật toán dưới hàm mũ cho 3-SAT thưa, trái với dạng ETH tương ứng.

Nếu kích thước đầu ra tăng theo \(N=O(n^d)\), kết luận cần điều chỉnh theo quan hệ kích thước. Một thuật toán cho \(B\) chạy trong \(2^{o(N^{1/d})}\) sẽ dẫn đến thuật toán \(2^{o(n)}\) cho 3-SAT. Không thể chỉ dựa vào một quy dẫn có độ phình đa thức bất kỳ để kết luận rằng \(B\) không có thuật toán \(2^{o(N)}\).

## 6. SETH và các cận dưới tinh hơn

**Strong Exponential Time Hypothesis (SETH)** là một giả thiết mạnh hơn ETH, thường được phát biểu theo số biến của bài toán \(k\)-SAT: với mọi \(\varepsilon>0\), tồn tại một giá trị \(k\) đủ lớn sao cho \(k\)-SAT không có thuật toán chạy trong \((2-\varepsilon)^n\) nhân một thừa số đa thức theo kích thước công thức.

SETH cho phép nghiên cứu những cận dưới tinh hơn dạng “không thể nhanh hơn cơ số \(2-\varepsilon\)” cho một số bài toán, khi có quy dẫn bảo toàn đủ tốt số biến hoặc tham số. Các chứng minh kiểu này thuộc phân tích độ phức tạp tinh (fine-grained complexity).

Khi chuyển SETH qua quy dẫn, cần kiểm tra kỹ:

1. Số biến của công thức nguồn biến thành tham số nào ở bài toán đích.
2. Kích thước đầu ra tăng tuyến tính, đa thức hay theo một hàm khác.
3. Chi phí xây dựng đầu ra có nhỏ hơn thời gian bị cấm hay không.
4. Cơ số hàm mũ có bị thay đổi bởi hệ số trong quan hệ tham số hay không.

Một phép quy dẫn đa thức tổng quát có thể đủ để chứng minh NP-hard, nhưng chưa chắc đủ để bảo toàn một cận dưới tinh như \(2^n\), \((2-\varepsilon)^n\) hoặc \(2^{\Omega(k)}\).

## 7. Ví dụ suy luận cận dưới có điều kiện qua quy dẫn

Xét dạng thưa của ETH, trong đó công thức 3-SAT có \(n\) biến và \(O(n)\) mệnh đề. Giả sử ta có các thông tin sau:

- ETH đúng.
- Có quy dẫn từ 3-SAT với \(n\) biến sang bài toán \(B\).
- Phép quy dẫn chạy trong thời gian đa thức theo kích thước công thức, do đó là đa thức theo \(n\) trên lớp công thức thưa.
- Đầu vào đích có kích thước \(N=O(n)\).

Giả sử ngược lại rằng \(B\) có thuật toán chạy trong \(2^{o(N)}\). Ta có thể giải 3-SAT bằng cách:

1. Nhận công thức 3-SAT \(\varphi\).
2. Dùng phép quy dẫn tạo đầu vào \(y=f(\varphi)\) cho \(B\).
3. Chạy thuật toán \(2^{o(N)}\) của \(B\) trên \(y\).
4. Trả lại đáp án của \(B\), vốn bằng đáp án của \(\varphi\).

Vì \(N=O(n)\), thời gian bước giải \(B\) là \(2^{o(n)}\). Chi phí quy dẫn đa thức cũng bị chặn bởi \(2^{o(n)}\). Tổng thời gian do đó là \(2^{o(n)}\), mâu thuẫn với ETH.

Suy ra, dưới ETH, \(B\) không có thuật toán \(2^{o(N)}\) trong mô hình và phạm vi đầu vào đã nêu. Đây là một cận dưới có điều kiện. Nếu bỏ giả thiết ETH, lập luận mâu thuẫn không còn cơ sở.

Nếu chỉ có \(N=O(n^3)\), lập luận trên chỉ loại trừ thuật toán \(2^{o(N^{1/3})}\) cho \(B\). Một thuật toán \(2^{o(N)}\) vẫn có thể tương ứng với thời gian không dưới hàm mũ theo \(n\), nên chưa tạo ra mâu thuẫn với ETH.

## 8. Phân biệt cận dưới hàm mũ với cách viết \(2^{\Omega(n)}\)

Trong tài liệu thuật toán, cụm “cận dưới hàm mũ” đôi khi được dùng như cách nói ngắn cho việc không có thuật toán dưới hàm mũ \(2^{o(n)}\). Tuy nhiên, hai cách phát biểu hình thức:

- Không tồn tại thuật toán có thời gian \(2^{o(n)}\).
- Mọi thuật toán đều có thời gian ít nhất \(2^{c n}\) với một hằng số \(c>0\) trên mọi kích thước đủ lớn.

không hoàn toàn đồng nghĩa nếu không bổ sung điều kiện về hàm độ phức tạp và cách hiểu cận tiệm cận. Hàm thời gian có thể dao động theo kích thước; phủ định một cận dưới dưới hàm mũ không tự động tạo ra một hằng số mũ cố định áp dụng đồng đều.

Do đó, khi trích dẫn hoặc phát biểu kết quả từ ETH/SETH, hãy giữ nguyên dạng định lý được chứng minh: “không có thuật toán \(2^{o(n)}\)” hoặc “không có thuật toán \((2-\varepsilon)^n\)” theo đúng tham số và mô hình. Chỉ viết \(2^{\Omega(n)}\) khi giả thiết và định lý thực sự cho phép kết luận đó theo quy ước đang dùng.

## 9. Những kết luận không được suy ra chỉ từ NP-đầy đủ

| Kết luận | Chỉ từ NP-đầy đủ có suy ra được không? | Điều kiện hoặc lý do |
|---|---|---|
| Không có thuật toán đa thức | Không vô điều kiện | Cần giả thiết \(P\ne NP\) |
| Không có thuật toán \(2^{o(n)}\) | Không | Cần ETH hoặc giả thiết cận dưới thích hợp |
| Không có thuật toán \((2-\varepsilon)^n\) | Không | Thường cần SETH và quy dẫn bảo toàn tham số |
| Mọi đầu vào thực tế đều khó | Không | NP-đầy đủ nói về trường hợp xấu nhất |
| Thuật toán chính xác luôn chậm | Không | Có thể giải nhanh nhiều lớp trường hợp riêng |
| Bài toán tối ưu liên quan cũng khó | Cần lập luận bổ sung | Phải chỉ ra quan hệ giữa phiên bản quyết định và tối ưu |

Một cách diễn đạt chính xác nên nêu đủ bốn yếu tố: bài toán nguồn, giả thiết độ khó, phép quy dẫn và tham số dùng để đo kích thước. Thiếu một trong các yếu tố này, kết luận có thể mạnh hơn điều chứng minh thực sự hỗ trợ.

## 10. Quy trình đánh giá một tuyên bố cận dưới

Khi đọc một bài báo hoặc tự xây dựng chứng minh về độ khó, hãy lần lượt kiểm tra:

1. **Kết quả nền tảng:** bài toán được chứng minh là NP-hard hay NP-complete? Phép quy dẫn được dùng là many-one đa thức hay loại khác?
2. **Giả thiết:** kết luận dựa trên \(P\ne NP\), ETH, SETH hay một giả thiết khác? Giả thiết đó đã được nêu rõ chưa?
3. **Mô hình:** cận dưới áp dụng cho thuật toán tất định hay ngẫu nhiên, trường hợp xấu nhất hay trung bình?
4. **Tham số:** \(n\) là số biến, số đỉnh, số cạnh, độ dài mã hóa hay kích thước đầu vào tổng quát?
5. **Kích thước sau quy dẫn:** đầu vào đích có kích thước \(N(n)\) như thế nào? Hệ số và số mũ có được bảo toàn không?
6. **Chi phí biến đổi:** thời gian xây dựng đầu vào đích có nhỏ hơn mức cận dưới đang muốn chứng minh không?
7. **Dạng kết luận:** kết quả chứng minh không có thuật toán đa thức, không có thuật toán dưới hàm mũ, hay một cận \(2^{\Omega(n)}\) cụ thể?

NP-đầy đủ là bằng chứng mạnh về quan hệ độ khó theo quy dẫn đa thức. Nó cho thấy một thuật toán đa thức cho bài toán NP-đầy đủ sẽ kéo theo \(P=NP\), nhưng không tự chứng minh cận dưới hàm mũ vô điều kiện. Để có cận dưới mạnh hơn, cần nêu giả thiết như ETH hoặc SETH, rồi chứng minh phép quy dẫn giữ được chi phí và quan hệ kích thước cần thiết.
