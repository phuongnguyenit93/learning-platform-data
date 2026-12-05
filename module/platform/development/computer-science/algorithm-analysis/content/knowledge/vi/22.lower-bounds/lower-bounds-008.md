# Phương pháp đối thủ và trì hoãn thông tin

Phương pháp đối thủ (adversary method) chứng minh cận dưới bằng cách xem thuật toán như một người đặt câu hỏi và xây dựng câu trả lời sao cho thuật toán buộc phải thực hiện nhiều thao tác. Đối thủ không được trả lời tùy tiện: mọi câu trả lời phải nhất quán với ít nhất một đầu vào hợp lệ. Ý tưởng quan trọng là **trì hoãn thông tin**. Sau mỗi câu hỏi, vẫn còn nhiều đầu vào có thể phù hợp với những gì thuật toán đã quan sát; thuật toán chưa thể kết luận đúng cho đến khi loại bỏ đủ các khả năng đó.

Trong mô hình so sánh, một phép so sánh chỉ tiết lộ quan hệ giữa hai khóa. Trước khi có đủ thông tin, nhiều thứ tự toàn phần vẫn tương thích với các kết quả đã thấy. Cây quyết định biểu diễn quá trình này: mỗi nút trong cây là một câu hỏi, mỗi nhánh là một kết quả, và mỗi lá là một kết luận mà thuật toán có thể trả về. Nếu bài toán có nhiều kết quả đầu ra phân biệt, thuật toán cần đủ lá để phân biệt chúng; từ số lá ta suy ra độ sâu cần thiết.

Bài học này thuộc chương **Cận dưới** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào cách xây dựng đối thủ hợp lệ, duy trì tập ứng viên, trì hoãn quyết định, dùng đồ thị so sánh và cây quyết định để chứng minh cận dưới.

## 1. Cận dưới trả lời câu hỏi nào?

Phân tích cận trên cho biết một thuật toán cần không quá bao nhiêu công việc. Phân tích cận dưới hỏi ngược lại: với mô hình tính toán và giả thiết đầu vào đã cho, mọi thuật toán đúng đều phải thực hiện ít nhất bao nhiêu công việc trong trường hợp cần xét?

Ví dụ:

- Tìm một khóa trong mảng chưa sắp xếp cần \(\Omega(n)\) lần kiểm tra trong trường hợp xấu nhất.
- Sắp xếp \(n\) khóa phân biệt bằng so sánh cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.
- Tìm phần tử lớn nhất trong \(n\) phần tử cần ít nhất \(n-1\) phép so sánh.

Một cận dưới có ý nghĩa khi nó nêu rõ:

1. Bài toán và tập đầu vào hợp lệ.
2. Mô hình tính toán, chẳng hạn mô hình so sánh.
3. Đơn vị chi phí đang đếm.
4. Loại bảo đảm: trường hợp xấu nhất, trung bình, khấu hao hay kỳ vọng.
5. Lập luận cho thấy mọi thuật toán đúng trong mô hình đều phải trả chi phí đó.

Không thể kết luận một bài toán cần \(\Omega(n\log n)\) trong mọi mô hình chỉ từ một chứng minh dành riêng cho thuật toán sắp xếp bằng so sánh. Nếu cho phép khai thác miền khóa nguyên bị giới hạn hoặc thao tác đặc biệt, cận có thể thay đổi.

## 2. Trực giác của phương pháp đối thủ

Hãy tưởng tượng thuật toán đang hỏi về đầu vào. Đối thủ trả lời mỗi câu hỏi sao cho:

- Câu trả lời hợp lệ theo quy tắc của bài toán.
- Các câu trả lời trước và sau không mâu thuẫn.
- Sau câu trả lời, vẫn còn ít nhất một đầu vào hợp lệ phù hợp với toàn bộ lịch sử.
- Nếu có thể, vẫn còn nhiều đầu vào khác nhau khiến thuật toán chưa biết đáp án.

Đối thủ không cần biết trước toàn bộ đầu vào. Trong chứng minh, đối thủ có thể duy trì một tập các đầu vào còn khả dĩ rồi thu hẹp tập đó khi thuật toán đặt câu hỏi.

Khi thuật toán dừng, nếu còn hai đầu vào cùng tạo ra đúng một lịch sử quan sát nhưng yêu cầu hai đầu ra khác nhau, thuật toán không thể đúng trên cả hai. Do đó thuật toán phải tiếp tục hỏi cho đến khi lịch sử đủ phân biệt các khả năng liên quan.

Đây là ý nghĩa của trì hoãn thông tin: không tiết lộ quan hệ hoặc thuộc tính chưa cần phải quyết định, miễn là mọi câu trả lời vẫn có thể được mở rộng thành một đầu vào hợp lệ.

## 3. Mô hình trò chơi đối thủ

Một chứng minh đối thủ thường có các thành phần:

- **Thuật toán:** chọn câu hỏi hoặc phép toán tiếp theo dựa trên các câu trả lời đã nhận.
- **Đối thủ:** chọn câu trả lời cho câu hỏi hiện tại theo chiến lược đã định.
- **Trạng thái chứng minh:** mô tả những đầu vào còn phù hợp với lịch sử.
- **Điều kiện nhất quán:** trạng thái luôn chứa ít nhất một đầu vào hợp lệ.
- **Điều kiện kết thúc:** xác định khi nào thuật toán có đủ thông tin để trả lời đúng.
- **Chi phí:** số câu hỏi, phép so sánh hoặc thao tác bắt buộc trước khi điều kiện kết thúc đạt được.

Có thể mô tả một lượt như sau:

~~~text
state = all valid inputs
cost = 0

while algorithm has not determined the answer:
    query = algorithm.choose_query(history)
    answer = adversary.choose_consistent_answer(state, query)
    state = inputs_consistent_with(state, query, answer)
    assert state is not empty
    history.append(query, answer)
    cost += query_cost

return lower_bound(cost)
~~~

Đây là khung lập luận, không phải mã chạy trên dữ liệu cụ thể. Một chứng minh hoàn chỉnh phải mô tả chính xác state, câu trả lời hợp lệ và lý do thuật toán chưa thể dừng.

## 4. Tập ứng viên và lịch sử quan sát

Gọi \(U\) là tập tất cả đầu vào hợp lệ. Sau \(t\) câu hỏi và câu trả lời, đặt:

\[
S_t=\{x\in U:x\text{ phù hợp với toàn bộ lịch sử sau }t\text{ câu hỏi}\}.
\]

Ta gọi \(S_t\) là tập ứng viên còn lại.

Ban đầu:

\[
S_0=U.
\]

Sau mỗi câu hỏi, đối thủ chọn một câu trả lời sao cho:

\[
\varnothing\neq S_{t+1}\subseteq S_t.
\]

Nếu thuật toán cần xuất một kết quả \(f(x)\), nó chỉ có thể dừng khi mọi đầu vào trong tập ứng viên cho cùng kết quả:

\[
\forall x,y\in S_t,\quad f(x)=f(y).
\]

Nếu tồn tại \(x,y\in S_t\) sao cho \(f(x)\neq f(y)\), cùng một lịch sử vẫn tương thích với hai đáp án khác nhau. Một thuật toán xác định không thể chọn một đầu ra đúng cho cả hai.

Điều kiện này là nền tảng của nhiều chứng minh cận dưới bằng thông tin.

## 5. Đối thủ phải nhất quán với một đầu vào cố định

Trong một chứng minh cận dưới cho thuật toán xác định, đối thủ thường được mô tả như thể trả lời trực tuyến. Tuy nhiên, không được để đối thủ đưa ra một chuỗi câu trả lời mà không có đầu vào nào có thể tạo ra chuỗi đó.

Ta cần chứng minh sau mọi tiền tố lịch sử:

\[
S_t\neq\varnothing.
\]

Khi thuật toán dừng, chọn một đầu vào \(x^\star\in S_t\). Toàn bộ câu trả lời đối thủ đã đưa ra đều nhất quán với đầu vào cố định \(x^\star\). Vì vậy, có một đầu vào thực tế mà thuật toán đã phải thực hiện ít nhất số thao tác được chứng minh.

Đây là bước chuyển từ trò chơi thích nghi sang một đầu vào hợp lệ cho trường hợp xấu nhất.

Nếu không chứng minh tính nhất quán, đối thủ có thể vô tình trả lời \(a<b\) ở một bước và \(b<a\) ở bước khác. Một lịch sử mâu thuẫn như vậy không chứng minh được cận dưới cho bất kỳ đầu vào thật nào.

## 6. Trì hoãn thông tin trong mô hình so sánh

Trong mô hình so sánh, thuật toán không đọc trực tiếp giá trị khóa. Nó chỉ hỏi các câu hỏi như:

\[
x_i<x_j?
\]

Mỗi câu trả lời cung cấp một quan hệ thứ tự giữa hai khóa. Sau một số phép so sánh, ta thường chỉ biết một thứ tự bộ phận (partial order), chưa biết thứ tự toàn phần (total order).

Một thứ tự toàn phần tương thích với các quan hệ đã biết được gọi là một phần mở rộng tuyến tính (linear extension) của thứ tự bộ phận đó.

Ví dụ, nếu đã biết:

\[
a<b,\qquad a<c,
\]

thì cả hai thứ tự:

\[
a<b<c
\]

và:

\[
a<c<b
\]

đều còn phù hợp. Thuật toán chưa biết \(b\) hay \(c\) lớn hơn.

Đối thủ trì hoãn việc quyết định quan hệ \(b\) với \(c\) cho đến khi thuật toán thực sự so sánh hoặc các quan hệ khác buộc thứ tự đó phải được xác định.

## 7. Ví dụ nền tảng: tìm phần tử lớn nhất

Cho \(n\) phần tử phân biệt:

\[
A=\{a_1,a_2,\ldots,a_n\}.
\]

Ta cần tìm phần tử lớn nhất bằng các phép so sánh hai phần tử.

Kết quả:

\[
\boxed{\text{Cần ít nhất }n-1\text{ phép so sánh.}}
\]

Đây là cận dưới chặt vì giải thuật giải đấu (tournament) có thể tìm phần tử lớn nhất bằng đúng \(n-1\) phép so sánh.

### 7.1. Lập luận bằng đồ thị so sánh

Tạo một đồ thị vô hướng:

- Mỗi phần tử là một đỉnh.
- Nối hai đỉnh nếu thuật toán đã so sánh hai phần tử tương ứng.

Nếu đồ thị so sánh chưa liên thông, nó có ít nhất hai thành phần liên thông. Không có phép so sánh nào giữa hai thành phần, nên ta có thể dịch các giá trị của một thành phần lên trên hoặc xuống dưới thành phần còn lại mà không làm thay đổi bất kỳ kết quả so sánh nào đã quan sát.

Do đó, nếu đồ thị chưa liên thông, cùng lịch sử so sánh vẫn tương thích với các đầu vào mà phần tử lớn nhất nằm trong những thành phần khác nhau. Thuật toán chưa thể xác định chắc chắn phần tử lớn nhất.

Để có thể xác định phần tử lớn nhất, đồ thị so sánh phải liên thông.

Một đồ thị vô hướng liên thông có \(n\) đỉnh cần ít nhất \(n-1\) cạnh. Mỗi phép so sánh tạo nhiều nhất một cạnh, vì vậy:

\[
\boxed{C(n)\geq n-1.}
\]

### 7.2. Cách nhìn theo trì hoãn thông tin

Ban đầu mỗi phần tử có thể là phần tử lớn nhất. Khi so sánh hai phần tử thuộc hai thành phần chưa liên hệ, kết quả chỉ thiết lập quan hệ giữa hai nhóm. Nếu chưa nối hết các thành phần, vẫn còn những nhóm có thể chứa giá trị lớn nhất.

Đối thủ có thể giữ cho các nhóm chưa được so sánh với nhau vẫn có thứ tự tương đối chưa xác định. Thuật toán phải tạo đủ liên hệ để mọi phần tử có thể bị chứng minh nhỏ hơn một phần tử khác thông qua các đường so sánh.

Đây là một ví dụ về đối thủ trì hoãn quan hệ giữa các phần của đầu vào.

### 7.3. Vì sao không thể chỉ đếm số phần tử thua trực tiếp?

Một phần tử có thể được chứng minh không phải lớn nhất thông qua một chuỗi quan hệ:

\[
a>b,\qquad b>c
\quad\Longrightarrow\quad a>c.
\]

Vì vậy, không cần so sánh trực tiếp mọi phần tử với người chiến thắng. Đồ thị liên thông và tính bắc cầu của quan hệ thứ tự giải thích chính xác vì sao \(n-1\) phép so sánh vẫn là cận dưới.

## 8. Ví dụ: tìm kiếm trong mảng chưa sắp xếp

Cho mảng gồm \(n\) phần tử và một khóa \(x\). Thuật toán cần xác định \(x\) có xuất hiện hay không.

Nếu không có thông tin về thứ tự hoặc cấu trúc của mảng, một phép kiểm tra phần tử chỉ cho biết một vị trí có bằng \(x\) hay không.

Đối thủ có thể trả lời “không bằng \(x\)” cho mỗi vị trí mà thuật toán kiểm tra, miễn là vẫn còn ít nhất một vị trí chưa kiểm tra có thể chứa \(x\).

Nếu thuật toán dừng sau khi kiểm tra ít hơn \(n\) vị trí và kết luận không có \(x\), một đầu vào khác có thể đặt \(x\) tại vị trí chưa kiểm tra. Lịch sử quan sát vẫn giống nhau nhưng đáp án khác.

Vì vậy, để kết luận không tìm thấy \(x\), thuật toán phải kiểm tra cả \(n\) vị trí trong trường hợp xấu nhất:

\[
\boxed{C_{\mathrm{search}}(n)=\Omega(n).}
\]

Nếu \(x\) có mặt, đối thủ có thể đặt nó ở vị trí cuối cùng theo thứ tự thuật toán kiểm tra, buộc thuật toán thực hiện \(n\) phép kiểm tra trước khi tìm thấy.

Thuật toán quét tuyến tính dùng tối đa \(n\) phép kiểm tra, nên cận dưới là chặt trong mô hình này.

## 9. Tìm kiếm trong mảng đã sắp xếp

Nếu mảng đã được sắp xếp tăng dần, mỗi phép so sánh với khóa \(x\) có thể loại bỏ một phần lớn các vị trí còn khả dĩ.

Có \(n+1\) vị trí chèn có thể có của \(x\): trước phần tử đầu, giữa hai phần tử liên tiếp, hoặc sau phần tử cuối. Thuật toán cần phân biệt các vị trí này nếu nhiệm vụ là xác định chính xác vị trí chèn.

Nếu biết trước \(x\) khác mọi khóa trong mảng, mỗi phép so sánh có hai kết quả: \(x\) nhỏ hơn hoặc lớn hơn khóa đang xét. Cây quyết định nhị phân có độ sâu \(h\) với nhiều nhất \(2^h\) lá. Vì cần phân biệt \(n+1\) vị trí:

\[
2^h\geq n+1
\quad\Longrightarrow\quad
h\geq\log_2(n+1).
\]

Nếu \(x\) có thể bằng một khóa, phép so sánh có tối đa ba kết quả: nhỏ hơn, bằng hoặc lớn hơn. Khi đó dùng cây ba nhánh:

\[
3^h\geq n+1
\quad\Longrightarrow\quad
h\geq\log_3(n+1).
\]

Cả hai cách đều cho cận \(\Omega(\log n)\). Binary search đạt \(O(\log n)\), nên cận dưới đúng bậc tiệm cận.

Nếu nhiệm vụ chỉ là tìm xem khóa có tồn tại hay không, số đầu ra chỉ là hai. Tuy nhiên, đối thủ có thể duy trì một đoạn vị trí còn có thể chứa khóa. Sau mỗi phép so sánh, nó chọn nhánh còn lại có nhiều vị trí nhất; số vị trí có thể còn lại giảm không quá một hệ số hằng số. Vì thế cần \(\Omega(\log n)\) phép so sánh trong trường hợp xấu nhất.

## 10. Sắp xếp bằng so sánh: cận dưới \(\Omega(n\log n)\)

Xét \(n\) khóa phân biệt và một thuật toán chỉ được phép truy cập thứ tự khóa thông qua phép so sánh hai khóa.

Có:

\[
n!
\]

thứ tự đầu vào khác nhau. Mỗi hoán vị có thể yêu cầu một thứ tự đầu ra khác nhau theo danh tính các phần tử.

Một thuật toán sắp xếp đúng phải phân biệt đủ các trường hợp để xác định hoán vị đầu vào và xuất đúng thứ tự tăng dần.

### 10.1. Cây quyết định so sánh

Ta biểu diễn thuật toán bằng cây quyết định:

- Mỗi nút trong biểu diễn một phép so sánh.
- Nhánh trái có thể là kết quả \(a<b\).
- Nhánh phải có thể là kết quả \(a>b\).
- Mỗi lá biểu diễn một lịch sử so sánh và một kết quả sắp xếp.

Vì khóa phân biệt, một lá không thể đại diện cho hai hoán vị đầu vào khác nhau mà thuật toán chưa phân biệt: nếu vậy, thuật toán sẽ đi cùng đường trong cây và xuất cùng thứ tự, nên sai với ít nhất một hoán vị.

Do đó cây cần ít nhất \(n!\) lá.

### 10.2. Đếm số lá

Một cây nhị phân có độ sâu lớn nhất \(h\) có nhiều nhất:

\[
2^h
\]

là. Vì cần ít nhất \(n!\) lá:

\[
2^h\geq n!.
\]

Lấy logarit cơ số 2:

\[
\boxed{h\geq\log_2(n!).}
\]

### 10.3. Dùng công thức Stirling

Theo công thức Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Lấy logarit:

\[
\log_2(n!)
=n\log_2 n-(\log_2 e)n+O(\log n).
\]

Vì \(\log_2 e\) là hằng số:

\[
\boxed{\log_2(n!)=\Omega(n\log n).}
\]

Do đó mọi thuật toán sắp xếp bằng so sánh đều cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong trường hợp xấu nhất.

Merge sort và heapsort có cận trên \(O(n\log n)\), nên đạt tối ưu về bậc tiệm cận trong mô hình so sánh.

## 11. Trì hoãn thứ tự toàn phần khi sắp xếp

Một cách hiểu trực tiếp hơn về cận dưới sắp xếp là đối thủ giữ lại một thứ tự bộ phận sau mỗi phép so sánh.

Ví dụ thuật toán đã biết:

\[
a<b,\qquad c<d.
\]

Nhưng chưa biết quan hệ giữa \(a,c\), \(a,d\), \(b,c\) và \(b,d\). Có nhiều thứ tự toàn phần phù hợp với hai quan hệ đã biết.

Mỗi phép so sánh bổ sung có thể loại bỏ một số thứ tự còn khả dĩ. Đối thủ trả lời sao cho kết quả vẫn nhất quán với ít nhất một thứ tự toàn phần.

Thuật toán chỉ có thể xuất kết quả khi mọi thứ tự toàn phần còn tương thích dẫn đến cùng một thứ tự sắp xếp.

Nếu còn hai thứ tự khác nhau, thuật toán không thể biết phải đặt các phần tử chưa được phân biệt theo thứ tự nào.

Lập luận cây quyết định đếm toàn bộ số trường hợp cần phân biệt; lập luận đối thủ mô tả cách thông tin bị tiết lộ từng bước. Hai cách nhìn bổ trợ cho nhau.

## 12. Mỗi phép so sánh cung cấp bao nhiêu thông tin?

Một phép so sánh giữa hai khóa phân biệt có hai kết quả:

\[
a<b\quad\text{hoặc}\quad a>b.
\]

Do đó, trong cây quyết định nhị phân, một phép so sánh tạo nhiều nhất hai nhánh. Sau \(h\) phép so sánh, số lịch sử kết quả tối đa là \(2^h\).

Nếu bài toán cần phân biệt \(M\) trường hợp đầu vào có kết quả khác nhau, ta có:

\[
2^h\geq M
\quad\Longrightarrow\quad
h\geq\log_2 M.
\]

Đây là nguyên tắc thông tin cơ bản của cận dưới trong mô hình quyết định.

Nếu một truy vấn có nhiều hơn hai kết quả, số nhánh tối đa thay đổi. Nếu mỗi truy vấn có không quá \(b\) kết quả, cây có độ sâu \(h\) có nhiều nhất \(b^h\) lá, nên:

\[
\boxed{h\geq\log_b M.}
\]

Phải dùng số kết quả có thể xảy ra trong mô hình thật. Không được mặc định mọi phép toán chỉ cung cấp một bit nếu nó có nhiều nhánh kết quả.

## 13. Đầu ra phân biệt và số trường hợp cần nhận diện

Trong chứng minh bằng số lá, cần xác định chính xác các trường hợp đầu vào nào phải dẫn đến các kết luận khác nhau.

Không phải lúc nào số đầu vào cũng bằng số lá cần thiết. Nhiều đầu vào có thể cùng yêu cầu một đầu ra.

Ví dụ:

- Với bài toán tìm phần tử lớn nhất, nhiều hoán vị đầu vào có thể có cùng phần tử lớn nhất theo danh tính.
- Với bài toán sắp xếp các khóa phân biệt, mỗi hoán vị của danh tính đầu vào tạo ra một thứ tự đầu ra khác nhau.
- Với bài toán kiểm tra tồn tại, đầu ra chỉ là có hoặc không, nhưng thuật toán vẫn có thể cần nhiều câu hỏi để phân biệt các đầu vào thuộc hai nhóm.

Vì vậy, trước khi đếm lá, phải chứng minh hai đầu vào được gộp vào cùng một lá có thể dùng chung một đáp án đúng hay không.

## 14. Đối thủ và đồ thị so sánh

Đồ thị so sánh là một cách biểu diễn thông tin đã thu được:

- Đỉnh là phần tử.
- Cạnh có hướng \(a\to b\) biểu diễn đã biết \(a<b\).
- Một đường đi \(a\leadsto b\) cho phép suy ra \(a<b\) nhờ tính bắc cầu.

Nếu đồ thị có chu trình có hướng, lịch sử so sánh mâu thuẫn và không thể đến từ các khóa phân biệt có thứ tự toàn phần.

Một đối thủ hợp lệ phải duy trì đồ thị không có chu trình có hướng. Khi thêm một quan hệ mới, phải bảo đảm không tạo chu trình.

Trong nhiều chứng minh, đối thủ có thể trả lời theo một thứ tự toàn phần đang phù hợp với đồ thị. Sau đó, khi cần, nó chọn một thứ tự khác vẫn phù hợp với các quan hệ đã công bố.

Đây là cách chính thức hóa việc “chưa quyết định” thứ tự giữa các phần tử chưa được so sánh.

## 15. Đối thủ thích nghi và đối thủ cố định

Hai khái niệm thường gặp:

**Đối thủ thích nghi (adaptive adversary):** chọn câu trả lời hoặc yêu cầu tiếp theo dựa trên các hành động và quan sát trước đó của thuật toán.

**Đối thủ cố định hoặc đầu vào cố định (oblivious adversary):** chọn một đầu vào trước khi thuật toán bắt đầu, không điều chỉnh đầu vào theo các lựa chọn ngẫu nhiên trong lúc chạy.

Với thuật toán xác định, một chiến lược đối thủ thích nghi có thể được dùng để xây dựng đầu vào xấu nhất nếu chứng minh được mọi câu trả lời nhất quán với một đầu vào cố định.

Với thuật toán ngẫu nhiên, cần cẩn thận hơn. Nếu đối thủ được nhìn thấy các bit ngẫu nhiên của thuật toán rồi mới chọn đầu vào, mô hình đó mạnh hơn trường hợp đầu vào được cố định trước khi thuật toán tung đồng xu.

Không được dùng một chứng minh trước đối thủ thích nghi mạnh để kết luận trực tiếp về thuật toán ngẫu nhiên trước đầu vào cố định nếu mô hình bài toán không cho phép đối thủ quan sát ngẫu nhiên.

## 16. Cận dưới cho thuật toán ngẫu nhiên và nguyên lý Yao

Một cách chuẩn để chứng minh cận dưới cho thuật toán ngẫu nhiên là dùng nguyên lý minimax của Yao.

Ý tưởng:

1. Chọn một phân phối \(\mathcal D\) trên các đầu vào hợp lệ.
2. Chứng minh mọi thuật toán xác định đều có chi phí kỳ vọng ít nhất \(L\) khi đầu vào được lấy từ \(\mathcal D\).
3. Suy ra mọi thuật toán ngẫu nhiên đều có một đầu vào mà chi phí kỳ vọng theo ngẫu nhiên của nó ít nhất \(L\).

Lý do trực giác: thuật toán ngẫu nhiên là một phân phối trên các thuật toán xác định, tương ứng với việc cố định trước các bit ngẫu nhiên. Nếu mọi thuật toán xác định có kỳ vọng ít nhất \(L\) dưới \(\mathcal D\), thì trung bình theo cả đầu vào và bit ngẫu nhiên cũng ít nhất \(L\). Vì trung bình trên đầu vào không thể lớn hơn mọi giá trị riêng lẻ, phải tồn tại ít nhất một đầu vào có chi phí kỳ vọng theo ngẫu nhiên ít nhất \(L\).

Phát biểu này cho phép chứng minh cận dưới cho thuật toán ngẫu nhiên mà không cần cho đối thủ quan sát các bit ngẫu nhiên trong lúc chạy.

### 16.1. Điều kiện phải giữ rõ

- Phân phối \(\mathcal D\) phải nằm trên các đầu vào hợp lệ.
- Cận phải áp dụng cho mọi thuật toán xác định trong mô hình.
- Chi phí đang xét phải là cùng một đại lượng, thường là kỳ vọng.
- Kết luận là tồn tại đầu vào xấu cho kỳ vọng của thuật toán ngẫu nhiên, không nhất thiết mọi đầu vào đều có chi phí đó.

Yao là một nguyên lý chứng minh cận dưới; không phải thuật toán để trực tiếp tìm đầu vào xấu.

## 17. Ví dụ Yao ở mức khung lập luận

Giả sử muốn chứng minh mọi thuật toán ngẫu nhiên giải bài toán \(P\) có thời gian kỳ vọng trường hợp xấu nhất ít nhất \(L(n)\).

Ta tìm một phân phối \(\mathcal D_n\) sao cho:

\[
\forall A_{\mathrm{det}},\quad
\mathbb E_{x\sim\mathcal D_n}[C(A_{\mathrm{det}},x)]
\geq L(n).
\]

Với một thuật toán ngẫu nhiên \(R\), cố định ngẫu nhiên nội bộ thành một lựa chọn thuật toán xác định \(A_r\). Khi đó:

\[
\begin{aligned}
\mathbb E_{x\sim\mathcal D_n}
\mathbb E_r[C(R,x)]
&=\mathbb E_r
\mathbb E_{x\sim\mathcal D_n}[C(A_r,x)]\\
&\geq L(n).
\end{aligned}
\]

Do đó tồn tại \(x^\star\) sao cho:

\[
\mathbb E_r[C(R,x^\star)]\geq L(n).
\]

Suy ra:

\[
\boxed{
\max_x\mathbb E_r[C(R,x)]\geq L(n).
}
\]

Đây là dạng cận dưới kỳ vọng trường hợp xấu nhất cho thuật toán ngẫu nhiên.

## 18. Đối thủ cho bài toán tìm kiếm: giữ vị trí chưa biết

Trong tìm kiếm mảng chưa sắp xếp, đối thủ có thể giữ một vị trí chưa kiểm tra có khả năng chứa khóa cần tìm.

Sau mỗi lần thuật toán kiểm tra một vị trí:

- Nếu thuật toán kiểm tra vị trí đó và đối thủ trả lời “không phải khóa cần tìm”, vị trí bị loại.
- Các vị trí chưa kiểm tra vẫn có thể chứa khóa.
- Nếu thuật toán dừng khi còn một vị trí chưa kiểm tra và trả lời “không có”, đối thủ đặt khóa tại vị trí đó.

Để trả lời “không có” một cách chắc chắn, thuật toán phải loại hết các vị trí. Trong trường hợp xấu nhất, cần \(n\) lần kiểm tra.

Đối thủ có thể được hiểu là trì hoãn vị trí của khóa cho đến khi thuật toán đã kiểm tra mọi vị trí khác.

## 19. Đối thủ cho tìm kiếm nhị phân

Với mảng đã sắp xếp, tập vị trí có thể chứa khóa tạo thành một khoảng liên tiếp.

Ban đầu có \(n+1\) khoảng chèn có thể có. Mỗi phép so sánh với phần tử giữa có thể loại bỏ một phần các khoảng.

Đối thủ chọn nhánh còn lại có nhiều khả năng nhất. Trong cây quyết định nhị phân, sau \(h\) phép so sánh có nhiều nhất \(2^h\) lá. Để phân biệt \(n+1\) vị trí:

\[
h\geq\log_2(n+1).
\]

Binary search chọn điểm giữa để giảm số khả năng gần một nửa mỗi bước, đạt cận \(O(\log n)\).

Điểm cần học từ đối thủ là: nó không cần làm cho thuật toán đi theo một đường cụ thể đã định trước. Nó chỉ cần luôn giữ lại một nhánh có đủ nhiều trường hợp chưa phân biệt.

## 20. Đối thủ và bài toán tìm cả min lẫn max

Tìm cả phần tử nhỏ nhất và lớn nhất có thể được giải bằng cách so sánh theo cặp:

1. So sánh các phần tử thành từng cặp.
2. Phần tử nhỏ hơn trong mỗi cặp chỉ cần cạnh tranh cho min.
3. Phần tử lớn hơn trong mỗi cặp chỉ cần cạnh tranh cho max.
4. Tìm min trong nhóm nhỏ và max trong nhóm lớn.

Với \(n\) chẵn, cách này dùng:

\[
\frac n2+\left(\frac n2-1\right)
+\left(\frac n2-1\right)
=\frac{3n}{2}-2
\]

phép so sánh.

Cận dưới cũng có thể được chứng minh bằng cách đếm thông tin:

- Để xác định min, mọi phần tử trừ min phải được chứng minh không phải min.
- Để xác định max, mọi phần tử trừ max phải được chứng minh không phải max.
- Một phép so sánh giữa hai phần tử chưa được phân loại có thể loại một phần tử khỏi nhóm ứng viên min và một phần tử khỏi nhóm ứng viên max.

Một phân tích chi tiết theo trạng thái thắng/thua cho thấy số phép so sánh tối thiểu là khoảng \(3n/2\), chính xác \(\lceil3n/2\rceil-2\) cho \(n\geq2\). Ví dụ này cho thấy cận dưới có thể cần theo dõi nhiều loại thông tin cùng lúc, thay vì chỉ đếm một nhóm ứng viên.

## 21. Trạng thái đối thủ có thể chứa nhiều loại thông tin

Trong một bài toán, trạng thái cần duy trì không nhất thiết chỉ là tập đầu vào còn lại. Có thể cần:

- Tập các khóa chưa được so sánh đủ.
- Các thành phần liên thông của đồ thị so sánh.
- Khoảng vị trí mà một khóa có thể nằm.
- Tập các cấu hình còn phù hợp với câu trả lời.
- Số phần tử chưa bị loại khỏi vai trò ứng viên.
- Các quan hệ thứ tự bộ phận hoặc ràng buộc logic.

Một chiến lược đối thủ tốt chọn trạng thái sao cho:

1. Mô tả được chính xác thông tin đã tiết lộ.
2. Có thể cập nhật sau mỗi thao tác.
3. Luôn duy trì ít nhất một đầu vào hợp lệ.
4. Có một đại lượng tiến triển mà mỗi thao tác chỉ thay đổi một lượng bị giới hạn.
5. Khi thuật toán dừng, đại lượng đó buộc số thao tác phải lớn.

## 22. Bất biến trong chứng minh đối thủ

Bất biến là một phát biểu luôn đúng sau mọi lượt của trò chơi.

Ví dụ:

- Tập ứng viên không rỗng.
- Đồ thị quan hệ thứ tự không có chu trình.
- Có ít nhất \(k\) thành phần chưa được liên hệ.
- Một khoảng vị trí chưa xác định vẫn còn ít nhất \(s\) điểm có thể.
- Mọi câu trả lời đã đưa ra có thể mở rộng thành một đầu vào hợp lệ.

Một chứng minh đối thủ thường có cấu trúc quy nạp:

**Cơ sở:** bất biến đúng ở trạng thái ban đầu.

**Bước quy nạp:** giả sử bất biến đúng trước câu hỏi tiếp theo; chứng minh đối thủ có thể trả lời để bất biến vẫn đúng.

**Kết thúc:** khi thuật toán dừng, bất biến cho thấy còn một lượng thông tin chưa được phân biệt hoặc một số thành phần chưa được kết nối; từ đó suy ra thuật toán chưa thể dừng hoặc đã thực hiện ít nhất một số thao tác.

Nếu không nêu rõ bất biến, người đọc khó kiểm tra đối thủ có trả lời nhất quán hay không.

## 23. Đối thủ và phép giảm bài toán

Một cách khác để chứng minh cận dưới là giảm một bài toán đã biết có cận dưới sang bài toán đang xét. Nếu giải bài toán mới nhanh sẽ cho phép giải bài toán cũ nhanh, cận dưới của bài toán cũ chuyển sang bài toán mới.

Phương pháp đối thủ và phép giảm có thể kết hợp:

- Đối thủ mô tả trực tiếp thông tin mà thuật toán phải thu thập.
- Phép giảm chuyển một bài toán khó thành trường hợp đặc biệt của bài toán đang xét.

Hai phương pháp không thay thế nhau trong mọi tình huống. Chọn cách nào tùy vào cấu trúc của bài toán và mô hình chi phí.

## 24. Cận dưới theo số bit thông tin

Nếu có \(M\) kết quả cần phân biệt và mỗi phép truy vấn có tối đa \(b\) kết quả, sau \(h\) truy vấn có nhiều nhất \(b^h\) lịch sử:

\[
b^h\geq M.
\]

Do đó:

\[
\boxed{h\geq\lceil\log_b M\rceil.}
\]

Đây là cận dưới thông tin. Nó đặc biệt hữu ích khi:

- Bài toán có nhiều đầu ra khác nhau.
- Mỗi phép toán chỉ cung cấp một lượng thông tin hữu hạn.
- Có thể biểu diễn thuật toán bằng cây quyết định.

Nếu một truy vấn có kết quả không cân bằng hoặc xác suất các nhánh khác nhau, số lá vẫn cho cận trường hợp xấu nhất. Để chứng minh cận trung bình, cần phân tích độ sâu trung bình và phân phối xác suất của lá, không chỉ đếm số lá.

## 25. Cận trường hợp xấu nhất và cận trung bình

Phương pháp đối thủ thường nhắm đến trường hợp xấu nhất: đối thủ chọn một đầu vào hợp lệ khiến thuật toán tốn nhiều công việc.

Với cận trung bình, cần một phân phối đầu vào hoặc một mô hình xác suất cụ thể. Không thể lấy một đầu vào xấu nhất rồi kết luận thời gian trung bình cũng lớn như vậy.

Ba phát biểu cần phân biệt:

- **Worst-case:** \(\max_x C(A,x)\).
- **Average-case:** \(\mathbb E_{x\sim\mathcal D}[C(A,x)]\) với phân phối \(\mathcal D\) được nêu rõ.
- **Expected over internal randomness:** \(\mathbb E_R[C(A,x,R)]\) cho đầu vào cố định \(x\).

Một cận dưới phải ghi rõ đang áp dụng cho đại lượng nào.

## 26. Đối thủ cho thuật toán trực tuyến

Trong bài toán trực tuyến (online), thuật toán nhận các yêu cầu từng bước và phải quyết định trước khi biết toàn bộ tương lai.

Đối thủ có thể chọn chuỗi yêu cầu để làm thuật toán trực tuyến trả chi phí cao. Tuy nhiên, cần xác định mô hình:

- Đối thủ biết thuật toán nhưng không biết bit ngẫu nhiên.
- Đối thủ được quan sát trạng thái hoặc quyết định trước đó.
- Đối thủ được phép chọn yêu cầu tiếp theo sau khi thấy hành động trước.
- Đối thủ phải cố định toàn bộ chuỗi trước khi thuật toán chạy.

Các mô hình này có sức mạnh khác nhau và dẫn đến các cận khác nhau.

### 26.1. Ví dụ trực giác: thuê hay mua

Một người cần sử dụng một thiết bị trong \(T\) ngày nhưng không biết trước \(T\). Có thể thuê mỗi ngày với chi phí 1 hoặc mua thiết bị với giá \(B\).

Thuật toán trực tuyến phải quyết định thuê thêm hay mua mà chưa biết khi nào nhu cầu kết thúc.

Đối thủ có thể chọn thời điểm kết thúc sao cho:

- Nếu thuật toán mua sớm, nhu cầu có thể kết thúc ngay sau đó.
- Nếu thuật toán tiếp tục thuê lâu, nhu cầu có thể kéo dài đủ lâu để chi phí thuê lớn.

Đây là trực giác về việc thiếu thông tin tương lai. Một chứng minh competitive ratio hoàn chỉnh phải so sánh chi phí thuật toán với chi phí tối ưu biết trước \(T\), và phải xác định rõ đối thủ có được chọn \(T\) sau khi quan sát quyết định hay không.

## 27. Đối thủ thích nghi không được vượt quyền mô hình

Một chứng minh có thể cho đối thủ quyền chọn đầu vào sau khi nhìn thấy hành động của thuật toán. Điều đó hợp lệ trong một mô hình trực tuyến hoặc mô hình đối thủ thích nghi được định nghĩa rõ.

Nhưng nếu bài toán giả định đầu vào cố định trước khi thuật toán bắt đầu, đối thủ không được thay đổi đầu vào tùy theo các bit ngẫu nhiên đã quan sát.

Khi viết chứng minh, hãy nêu:

1. Đối thủ biết thuật toán ở mức nào.
2. Đối thủ quan sát được những kết quả nào.
3. Đối thủ có biết ngẫu nhiên nội bộ hay không.
4. Đối thủ có thể thay đổi đầu vào sau mỗi bước hay chỉ xây dựng một đầu vào từ từ.
5. Tại sao lịch sử trả lời vẫn tương ứng với một đầu vào hợp lệ.

Đây là điều kiện để cận dưới phản ánh đúng mô hình đang nghiên cứu.

## 28. Đối thủ và thuật toán ngẫu nhiên: ví dụ về sự khác biệt mô hình

Giả sử thuật toán ngẫu nhiên chọn một chỉ số \(j\) đều trong mảng. Một đối thủ thích nghi nhìn thấy \(j\) rồi đặt phần tử đặc biệt vào vị trí khác. Đối thủ này đã dùng thông tin về bit ngẫu nhiên của thuật toán.

Nếu đầu vào phải được cố định trước khi \(j\) được sinh, đối thủ không thể làm vậy. Vì thế một chứng minh trước đối thủ thích nghi quan sát ngẫu nhiên không tự động là cận dưới cho mô hình đầu vào cố định.

Để xử lý thuật toán ngẫu nhiên trong mô hình đầu vào cố định, có thể:

- Dùng phân phối đầu vào và nguyên lý Yao.
- Chứng minh cận kỳ vọng với một đầu vào cố định.
- Dùng một đối thủ chỉ quan sát lịch sử được phép trong mô hình.

Không được trộn các mô hình đối thủ khi kết luận.

## 29. Cận dưới và số câu hỏi thích nghi

Trong một cây quyết định, câu hỏi tiếp theo có thể phụ thuộc vào kết quả của các câu hỏi trước. Đây là truy vấn thích nghi.

Độ sâu của cây là số câu hỏi tối đa trên một đường đi. Cận dưới bằng logarit số lá là cận cho số câu hỏi trong trường hợp xấu nhất.

Nếu thuật toán thực hiện các truy vấn song song, một vòng có thể hỏi nhiều câu cùng lúc. Khi đó cần phân tích số vòng (round complexity) và số truy vấn tổng (query complexity) riêng:

- Cận theo tổng số truy vấn có thể không trực tiếp cho cận số vòng.
- Một vòng có nhiều truy vấn không thích nghi bên trong vòng đó.
- Thông tin từ kết quả vòng hiện tại chỉ ảnh hưởng các vòng sau.

Đối thủ có thể trì hoãn thông tin giữa các vòng. Mô hình này hữu ích trong thuật toán song song và truy vấn oracle.

## 30. Đối thủ và chi phí I/O

Trong mô hình RAM, một phép truy cập phần tử có thể được xem là \(O(1)\). Trong mô hình I/O, đọc hoặc ghi một khối dữ liệu có chi phí riêng.

Một đối thủ có thể xây dựng truy vấn buộc thuật toán truy cập nhiều khối khác nhau. Để chứng minh cận I/O:

- Xác định kích thước khối \(B\).
- Xác định bộ nhớ trong có thể giữ \(M\) phần tử hoặc khối.
- Đếm số khối bắt buộc phải đọc/ghi.
- Chứng minh thuật toán không thể biết kết quả nếu chưa lấy đủ thông tin từ các khối liên quan.

Cận dưới theo số phép so sánh không tự động là cận dưới I/O. Cần mô hình hóa chi phí chuyển dữ liệu và khả năng truy cập song song giữa các khối.

## 31. Cách xây dựng một chiến lược đối thủ

Một quy trình thực hành:

1. Xác định loại thông tin mà thuật toán quan sát được.
2. Xác định các đầu vào khác nhau có thể yêu cầu các đầu ra khác nhau.
3. Tìm một trạng thái gọn biểu diễn các khả năng còn lại.
4. Xác định câu hỏi nào làm giảm số khả năng hoặc hợp nhất các thành phần.
5. Thiết kế câu trả lời giữ trạng thái hợp lệ và làm tiến triển chậm nhất có thể.
6. Chứng minh mọi câu trả lời có thể mở rộng thành đầu vào hợp lệ.
7. Chọn một bất biến được duy trì sau mỗi lượt.
8. Chứng minh thuật toán chưa thể dừng khi bất biến còn cho phép hai đáp án khác nhau.
9. Đếm số lượt tối thiểu để bất biến có thể bị phá vỡ.
10. Chuyển chiến lược thích nghi thành một đầu vào xấu nhất cố định nếu mô hình yêu cầu.

Không phải lúc nào đối thủ cũng cần tối ưu hóa số ứng viên còn lại. Có thể tối ưu một đại lượng khác, chẳng hạn số thành phần liên thông, số phần tử chưa bị loại, hoặc số bit thông tin còn thiếu.

## 32. Cách viết chứng minh bằng cây quyết định

Một chứng minh cây quyết định thường có cấu trúc:

1. Xác định tập các đầu vào phân biệt mà thuật toán phải xử lý.
2. Xây dựng cây mô tả các phép truy vấn của thuật toán.
3. Chứng minh mỗi lá chỉ có thể đại diện cho một nhóm đầu vào có cùng đáp án.
4. Chứng minh số lá tối thiểu là \(M\).
5. Dùng số nhánh tối đa mỗi nút để chặn số lá theo độ sâu.
6. Giải bất đẳng thức để thu được cận dưới.

Ví dụ sắp xếp bằng so sánh:

\[
2^h\geq n!
\quad\Longrightarrow\quad
h\geq\log_2(n!)
=\Omega(n\log n).
\]

Phần quan trọng nhất thường là bước 3: phải giải thích tại sao hai đầu vào yêu cầu kết quả khác nhau không thể kết thúc ở cùng một lá.

## 33. Cách viết chứng minh bằng bất biến đối thủ

Một chứng minh đối thủ trực tiếp thường có cấu trúc:

**Trạng thái ban đầu:** mô tả mọi khả năng còn lại.

**Bất biến:** nêu thông tin luôn được duy trì.

**Chiến lược trả lời:** với từng loại câu hỏi, chỉ rõ đối thủ trả lời thế nào.

**Tính nhất quán:** chứng minh sau câu trả lời vẫn còn đầu vào hợp lệ.

**Điều kiện dừng:** chỉ ra vì sao thuật toán chưa thể trả lời khi trạng thái còn một số khả năng nhất định.

**Đếm chi phí:** chứng minh cần ít nhất \(L(n)\) câu hỏi hoặc thao tác.

Ví dụ tìm max bằng đồ thị so sánh:

- Trạng thái: đồ thị các phép so sánh đã thực hiện.
- Bất biến: các kết quả so sánh nhất quán với ít nhất một thứ tự toàn phần.
- Điều kiện dừng: đồ thị phải liên thông để xác định duy nhất thành phần có thể chứa max.
- Đếm: đồ thị liên thông cần ít nhất \(n-1\) cạnh.

## 34. Kiểm tra tính nhất quán của đối thủ

Sau khi thiết kế chiến lược, hãy thử các câu hỏi:

- Đối thủ có bao giờ tạo ra \(a<b\) và \(b<a\) không?
- Có chu trình quan hệ thứ tự không?
- Có còn đầu vào hợp lệ sau mọi câu trả lời không?
- Có trường hợp biên khiến thuật toán đã biết đáp án sớm hơn không?
- Đối thủ có đang sử dụng thông tin mà mô hình không cho phép quan sát không?
- Khi thuật toán dừng, có thật sự tồn tại hai đầu vào tương thích nhưng có đáp án khác nhau không?

Nếu câu trả lời cho một trong các câu hỏi này không rõ, chứng minh cần được hoàn thiện trước khi kết luận cận dưới.

## 35. Cận dưới không đồng nghĩa với thuật toán tối ưu trong mọi mô hình

Nếu chứng minh mọi thuật toán so sánh cần \(\Omega(n\log n)\) phép so sánh để sắp xếp khóa phân biệt, điều đó không loại trừ thuật toán có thời gian tốt hơn trong mô hình khác.

Ví dụ:

- Counting sort khai thác miền khóa nguyên nhỏ và dùng truy cập mảng.
- Radix sort xử lý các chữ số hoặc nhóm bit theo giả thiết về biểu diễn khóa.
- Bucket sort có thể nhanh theo kỳ vọng dưới giả thiết phân phối dữ liệu.

Các thuật toán này không vi phạm cận dưới so sánh vì chúng dùng thêm cấu trúc hoặc thao tác không có trong mô hình so sánh thuần túy.

Một cận dưới luôn gắn với mô hình tính toán và giả thiết đầu vào cụ thể.

## 36. Phân biệt cận dưới cho một thao tác và cho cả chuỗi

Phương pháp đối thủ có thể chứng minh:

- Một thao tác riêng lẻ cần ít nhất \(L(n)\) bước trong trường hợp xấu nhất.
- Một chuỗi \(m\) thao tác cần ít nhất \(L(n,m)\) bước tổng cộng.
- Một thuật toán trực tuyến có competitive ratio ít nhất một giá trị nào đó.

Không được tự động nhân cận một thao tác với \(m\). Nếu các thao tác chia sẻ thông tin hoặc trạng thái, thao tác sau có thể rẻ hơn nhờ kết quả trước.

Để chứng minh cận cho cả chuỗi, đối thủ phải duy trì bất biến qua toàn bộ chuỗi hoặc dùng một lập luận tổng hợp phù hợp. Ngược lại, một cận tổng không nhất thiết nói mỗi thao tác đều đắt.

## 37. Cận dưới và phân tích khấu hao

Phân tích khấu hao thường cho cận trên tổng chi phí của một chuỗi thao tác:

\[
\sum_{i=1}^{m}c_i\leq A(m).
\]

Phương pháp đối thủ có thể được dùng để chứng minh cận dưới:

\[
\sum_{i=1}^{m}c_i\geq L(m)
\]

cho một chuỗi hoặc đầu vào xấu nhất.

Hai công cụ có vai trò bổ sung:

- Cận trên khấu hao cho biết thuật toán cụ thể thực hiện tốt đến mức nào trên cả chuỗi.
- Cận dưới đối thủ cho biết mọi thuật toán trong mô hình phải tốn ít nhất bao nhiêu.

Nếu hai cận trùng nhau về bậc tiệm cận, ta có bằng chứng thuật toán là tối ưu về bậc trong mô hình đã chọn.

## 38. Ví dụ hoàn chỉnh: cận dưới sắp xếp bằng so sánh

**Bài toán.** Sắp xếp \(n\) khóa phân biệt theo thứ tự tăng dần. Thuật toán chỉ được dùng phép so sánh hai khóa.

**Bước 1: Số đầu vào cần phân biệt.**

Có \(n!\) hoán vị đầu vào.

**Bước 2: Cây quyết định.**

Mỗi phép so sánh có hai kết quả, nên cây là cây nhị phân.

**Bước 3: Số lá.**

Hai hoán vị khác nhau cần hai thứ tự đầu ra khác nhau. Vì thế mỗi lá chỉ có thể xử lý một hoán vị:

\[
L\geq n!.
\]

**Bước 4: Độ sâu.**

Nếu độ sâu lớn nhất là \(h\), số lá không vượt \(2^h\):

\[
2^h\geq n!.
\]

**Bước 5: Suy ra cận.**

\[
h\geq\log_2(n!)
=\Omega(n\log n).
\]

**Kết luận.** Mọi thuật toán sắp xếp bằng so sánh có trường hợp xấu nhất cần \(\Omega(n\log n)\) phép so sánh. Merge sort và heapsort đạt \(O(n\log n)\), nên tối ưu về bậc trong mô hình này.

## 39. Ví dụ hoàn chỉnh: cận dưới tìm max

**Bài toán.** Tìm phần tử lớn nhất trong \(n\) phần tử phân biệt bằng phép so sánh.

**Bước 1: Đồ thị so sánh.**

Tạo một đỉnh cho mỗi phần tử và một cạnh cho mỗi cặp đã so sánh.

**Bước 2: Nếu đồ thị chưa liên thông.**

Có ít nhất hai thành phần không có phép so sánh nối chúng. Ta có thể chọn một thứ tự toàn phần phù hợp với các kết quả trong từng thành phần, rồi đặt một thành phần lên trên các thành phần khác. Ta cũng có thể chọn một thứ tự phù hợp khác khiến một thành phần khác chứa phần tử lớn nhất.

Hai đầu vào này không bị phân biệt bởi lịch sử so sánh hiện tại. Thuật toán chưa thể biết max nằm ở thành phần nào.

**Bước 3: Điều kiện cần.**

Đồ thị phải liên thông.

**Bước 4: Đếm cạnh.**

Đồ thị liên thông \(n\) đỉnh cần ít nhất \(n-1\) cạnh. Mỗi phép so sánh tạo một cạnh:

\[
C(n)\geq n-1.
\]

**Kết luận.** Tìm max cần ít nhất \(n-1\) phép so sánh. Giải thuật giải đấu đạt đúng số phép so sánh này.

## 40. Những lỗi thường gặp

- **Để đối thủ trả lời tùy ý:** mọi câu trả lời phải nhất quán với ít nhất một đầu vào hợp lệ.
- **Không nêu tập ứng viên:** không rõ thuật toán còn thiếu thông tin gì.
- **Không chứng minh điều kiện dừng:** phải chỉ ra vì sao hai đầu vào còn lại yêu cầu hai kết quả khác nhau.
- **Nhầm số đầu vào với số lá:** nhiều đầu vào có thể yêu cầu cùng một kết quả; cần đếm các trường hợp thực sự phải phân biệt.
- **Dùng số nhánh sai:** cây quyết định phải phản ánh số kết quả có thể có của một truy vấn.
- **Bỏ qua tính bắc cầu:** trong đồ thị so sánh, quan hệ qua đường đi có thể cung cấp thông tin mà không cần so sánh trực tiếp.
- **Tạo chu trình thứ tự:** đối thủ không thể đưa ra một lịch sử mâu thuẫn với mọi thứ tự toàn phần.
- **Nhầm đối thủ thích nghi với đầu vào cố định:** phải chứng minh lịch sử trả lời có thể mở rộng thành một đầu vào cố định.
- **Dùng đối thủ quan sát bit ngẫu nhiên cho mô hình đầu vào cố định:** cần Yao hoặc một mô hình đối thủ hợp lệ.
- **Suy cận trung bình từ cận trường hợp xấu nhất:** phải nêu phân phối đầu vào khi phân tích trung bình.
- **Quên mô hình tính toán:** cận so sánh không áp dụng nguyên vẹn cho thuật toán khai thác miền khóa hoặc thao tác khác.
- **Nhân cận một thao tác cho cả chuỗi:** trạng thái và thông tin có thể được tái sử dụng giữa các thao tác.
- **Chỉ trình bày trực giác:** cần bất biến, bước quy nạp, tính nhất quán và phép đếm rõ ràng.
- **Không nêu đơn vị chi phí:** phép so sánh, truy cập RAM và I/O là các mô hình khác nhau.

## 41. Tự kiểm tra

**Câu 1.** Phương pháp đối thủ dùng để chứng minh điều gì?

**Đáp án:** Nó xây dựng câu trả lời nhất quán cho các truy vấn của thuật toán để cho thấy thuật toán phải thực hiện ít nhất một số thao tác trong trường hợp xấu nhất.

**Câu 2.** Tập ứng viên \(S_t\) biểu diễn điều gì?

**Đáp án:** Tập tất cả đầu vào hợp lệ vẫn phù hợp với lịch sử câu hỏi và câu trả lời sau \(t\) bước.

**Câu 3.** Khi nào thuật toán xác định có thể dừng và trả lời đúng?

**Đáp án:** Khi mọi đầu vào còn trong tập ứng viên đều yêu cầu cùng một đầu ra.

**Câu 4.** Vì sao tìm max cần ít nhất \(n-1\) phép so sánh?

**Đáp án:** Đồ thị so sánh phải liên thông để xác định thành phần có thể chứa max; đồ thị liên thông \(n\) đỉnh cần ít nhất \(n-1\) cạnh.

**Câu 5.** Vì sao sắp xếp bằng so sánh cần ít nhất \(\log_2(n!)\) phép so sánh trong trường hợp xấu nhất?

**Đáp án:** Có \(n!\) hoán vị cần phân biệt, mỗi phép so sánh có hai kết quả và cây độ sâu \(h\) có nhiều nhất \(2^h\) lá.

**Câu 6.** Trì hoãn thông tin trong mô hình so sánh có nghĩa là gì?

**Đáp án:** Đối thủ giữ nhiều thứ tự toàn phần còn tương thích với các phép so sánh đã trả lời, chỉ xác định thêm quan hệ khi thuật toán hỏi hoặc khi quan hệ khác buộc phải suy ra.

**Câu 7.** Vì sao đối thủ thích nghi cần được kiểm tra tính nhất quán?

**Đáp án:** Nếu không có đầu vào hợp lệ nào tạo ra toàn bộ câu trả lời, chiến lược đó không chứng minh được trường hợp xấu nhất thật.

**Câu 8.** Yao giúp chứng minh cận dưới cho thuật toán ngẫu nhiên như thế nào?

**Đáp án:** Chọn một phân phối đầu vào mà mọi thuật toán xác định có chi phí kỳ vọng ít nhất \(L\); từ đó suy ra mọi thuật toán ngẫu nhiên có một đầu vào với chi phí kỳ vọng ít nhất \(L\).

## Kết luận

Phương pháp đối thủ chứng minh cận dưới bằng cách duy trì những đầu vào còn phù hợp với lịch sử quan sát và trả lời sao cho thuật toán chưa thể kết luận sớm. Tính nhất quán là điều kiện bắt buộc: mọi tiền tố câu trả lời phải có ít nhất một đầu vào hợp lệ mở rộng được. Trong mô hình so sánh, các quan hệ đã biết tạo thành một thứ tự bộ phận; đối thủ trì hoãn những quan hệ chưa được xác định. Cây quyết định biến lượng thông tin cần phân biệt thành số lá, từ đó cho cận \(\log_b M\). Các ví dụ tìm max và sắp xếp bằng so sánh lần lượt cho cận \(n-1\) và \(\Omega(n\log n)\). Khi xử lý thuật toán ngẫu nhiên hoặc trực tuyến, phải nêu rõ quyền quan sát và thời điểm đối thủ chọn đầu vào; nguyên lý Yao là một công cụ để chứng minh cận kỳ vọng trong mô hình đầu vào cố định. Mọi kết luận cuối cùng phải gắn với mô hình tính toán, loại chi phí và giả thiết đầu vào đã nêu.
