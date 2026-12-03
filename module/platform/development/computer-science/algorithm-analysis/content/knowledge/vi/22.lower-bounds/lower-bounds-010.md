# Quy dẫn một bài toán đã có cận dưới sang bài toán đang xét

Một cách chứng minh cận dưới cho bài toán mới là chỉ ra rằng nếu giải được bài toán mới nhanh thì ta cũng có thể giải nhanh một bài toán đã biết là khó. Ý tưởng này gọi là **quy dẫn** (reduction).

Hướng quy dẫn rất quan trọng: nếu bài toán A quy dẫn được về bài toán B, một thuật toán cho B có thể được dùng để giải A. Vì vậy B không thể dễ hơn A quá nhiều, trừ phần chi phí biến đổi đầu vào và xử lý kết quả. Nếu A đã có cận dưới lớn, cận đó có thể chuyển sang B khi chi phí quy dẫn đủ nhỏ và mô hình tính toán được bảo toàn.

Bài học trình bày cách định nghĩa quy dẫn, cách chuyển cận dưới qua quy dẫn, vai trò của kích thước đầu vào và mô hình tính toán, cùng một ví dụ kinh điển: quy dẫn sắp xếp sang bài toán bao lồi phẳng.

## 1. Ý tưởng của quy dẫn

Giả sử bài toán A đã biết có cận dưới thời gian L(n). Ta muốn chứng minh bài toán B cũng cần ít nhất một lượng thời gian đáng kể.

Ta xây dựng một phép biến đổi biến mỗi đầu vào x của A thành một đầu vào f(x) của B. Sau đó, nếu có thuật toán giải B, ta dùng nó để giải A:

1. Biến đổi đầu vào A thành đầu vào B.
2. Chạy thuật toán giải B trên đầu vào đã biến đổi.
3. Chuyển kết quả của B thành kết quả cho A.

Nếu cả ba bước tạo thành một thuật toán đúng cho A, thì thuật toán B nhanh sẽ kéo theo thuật toán A nhanh. Điều đó mâu thuẫn với cận dưới đã biết của A nếu tổng chi phí nhỏ hơn cận dưới ấy.

Ký hiệu thường dùng là:

~~~text
A <=_red B
~~~

Đọc là “A quy dẫn về B”. A là bài toán nguồn đã biết độ khó; B là bài toán đích cần chứng minh cận dưới.

## 2. Quy dẫn cho bài toán quyết định và bài toán tính toán

### 2.1. Bài toán quyết định

Với bài toán quyết định, mỗi đầu vào có câu trả lời Có hoặc Không. Một quy dẫn many-one từ A sang B là phép biến đổi f sao cho:

~~~text
x là đầu vào Có của A khi và chỉ khi f(x) là đầu vào Có của B
~~~

Điều kiện hai chiều bảo đảm phép biến đổi giữ nguyên câu trả lời. Nếu chỉ giữ một chiều, ta có thể không giải được bài toán nguồn từ câu trả lời của bài toán đích.

### 2.2. Bài toán tìm kiếm hoặc tối ưu

Với bài toán tìm kiếm, chỉ biến đổi đầu vào thường chưa đủ. Ta cần thêm phép giải mã kết quả: từ nghiệm của B trên f(x), phải khôi phục được nghiệm hợp lệ cho A.

Với bài toán tối ưu, quy dẫn phải bảo toàn quan hệ giữa nghiệm hoặc giá trị mục tiêu. Có thể cần chứng minh rằng nghiệm tối ưu của B tương ứng với nghiệm tối ưu của A, hoặc rằng một nghiệm xấp xỉ của B cho phép xây dựng nghiệm với chất lượng yêu cầu cho A.

Không được chỉ chứng minh rằng hai bài toán “có vẻ liên quan”. Cần nêu rõ phép biến đổi đầu vào, phép chuyển kết quả và lập luận tính đúng đắn.

## 3. Chuyển cận dưới qua quy dẫn

Giả sử có một thuật toán giải B với thời gian T_B(m), trong đó m là kích thước đầu vào của B. Nếu dùng thuật toán này để giải A, thời gian thu được có dạng:

~~~text
T_A(n) <= T_pre(n) + T_B(m(n)) + T_post(n)
~~~

Trong đó:

- T_pre(n) là thời gian biến đổi đầu vào A thành đầu vào B.
- m(n) là kích thước đầu vào B được tạo ra từ đầu vào A kích thước n.
- T_post(n) là thời gian chuyển kết quả B thành kết quả A.

Giả sử mọi thuật toán giải A trong mô hình đang xét đều cần thời gian ít nhất L(n), tức T_A(n) = Omega(L(n)). Vì thuật toán giải A ở trên là hợp lệ, ta có:

~~~text
L(n) = O(T_pre(n) + T_B(m(n)) + T_post(n))
~~~

Nếu tổng chi phí tiền xử lý và hậu xử lý là o(L(n)), thì phần giải B phải gánh phần lớn cận dưới:

~~~text
T_B(m(n)) = Omega(L(n))
~~~

Đây là nguyên tắc chuyển cận dưới. Cần giữ lại các số hạng chi phí quy dẫn; không được bỏ qua chúng nếu chúng cùng bậc hoặc lớn hơn cận đang muốn chứng minh.

### 3.1. Trường hợp chi phí quy dẫn tuyến tính

Nếu T_pre(n) + T_post(n) = O(n), trong khi L(n) = Omega(n log n), thì chi phí quy dẫn nhỏ hơn cận nguồn. Khi đó:

~~~text
T_B(m(n)) = Omega(n log n)
~~~

Nếu kích thước đầu vào đích m(n) = Theta(n), ta có thể viết lại:

~~~text
T_B(m) = Omega(m log m)
~~~

Việc đổi biến từ n sang m phải dựa trên quan hệ kích thước đã chứng minh, không dựa vào phỏng đoán rằng hai đầu vào “gần bằng nhau”.

### 3.2. Khi quy dẫn làm tăng kích thước

Giả sử m(n) = Theta(n^c) với c > 0 và cận nguồn là Omega(n^d). Nếu chi phí quy dẫn thấp hơn bậc này, cận truyền sang B có thể được viết theo m:

~~~text
n = Theta(m^(1/c))
T_B(m) = Omega(m^(d/c))
~~~

Ví dụ, nếu mỗi đầu vào nguồn kích thước n tạo ra đầu vào đích kích thước Theta(n^2), cận Omega(n log n) ở nguồn tương ứng với cận Omega(sqrt(m) log m) theo kích thước m của đích, với điều kiện các chi phí khác không lấn át.

Nếu kích thước đầu vào đích chỉ có quan hệ một phía hoặc không đơn điệu, cần phát biểu cận trên các kích thước thực sự được tạo ra bởi phép quy dẫn; không được tự ý đổi biến.

## 4. Ví dụ: từ sắp xếp đến bao lồi phẳng

Ta biết rằng sắp xếp n khóa phân biệt trong mô hình so sánh cần ít nhất Omega(n log n) phép so sánh trong trường hợp xấu nhất. Có thể dùng cận này để chứng minh bài toán tìm bao lồi phẳng cũng cần Omega(n log n) thời gian trong mô hình hình học tính toán phù hợp.

### 4.1. Biến đổi đầu vào

Cho đầu vào sắp xếp là các số thực phân biệt x_1, ..., x_n. Tạo n điểm trên mặt phẳng:

~~~text
p_i = (x_i, x_i^2), for i = 1, ..., n
~~~

Các điểm nằm trên parabol y = x^2. Vì hàm x^2 lồi nghiêm ngặt, mọi điểm trong tập đều là một đỉnh của bao lồi. Hơn nữa, tất cả điểm xuất hiện trên chuỗi biên phía dưới theo thứ tự hoành độ tăng dần.

### 4.2. Khôi phục thứ tự đã sắp xếp

Giả sử thuật toán bao lồi trả về các đỉnh theo thứ tự quanh biên đa giác. Trong chu trình đó, hai điểm có hoành độ nhỏ nhất và lớn nhất là hai đầu của chuỗi biên phía dưới. Đi theo chuỗi biên chứa các đỉnh trung gian từ đầu trái sang đầu phải sẽ thu được dãy các điểm theo thứ tự hoành độ tăng dần.

Do đó, chỉ từ kết quả bao lồi có thứ tự, ta khôi phục được x_(1) < x_(2) < ... < x_(n). Nếu thuật toán bao lồi chỉ trả về một tập đỉnh không có thứ tự biên, bước khôi phục này không được bảo đảm; quy dẫn đang xét yêu cầu đầu ra bao lồi có thứ tự.

### 4.3. Chi phí và kết luận

Tạo các điểm cần O(n) phép toán. Đọc chuỗi đỉnh và trích xuất thứ tự cũng cần O(n) thời gian. Vì vậy, nếu có thuật toán bao lồi chạy trong T_hull(n), ta sẽ có thuật toán sắp xếp chạy trong:

~~~text
T_sort(n) = O(n + T_hull(n))
~~~

Nhưng mọi thuật toán sắp xếp so sánh trong trường hợp xấu nhất cần Omega(n log n). Suy ra:

~~~text
T_hull(n) = Omega(n log n)
~~~

Đây là quy dẫn từ sắp xếp sang bao lồi: A = SORT, B = CONVEX-HULL. Bài toán bao lồi phải đủ mạnh để giải được sắp xếp sau một lượng tiền xử lý và hậu xử lý tuyến tính.

Lập luận này áp dụng trong mô hình mà phép dựng điểm và các phép kiểm tra hình học được tính với chi phí phù hợp, chẳng hạn mô hình cây quyết định đại số với các phép kiểm tra đa thức bậc hằng. Cận dưới sắp xếp trong mô hình so sánh không tự động áp dụng cho mọi mô hình tính toán khác.

### 4.4. Vì sao mọi điểm đều là đỉnh?

Có thể kiểm tra tính chất này bằng đường thẳng tiếp tuyến của parabol tại hoành độ x_i:

~~~text
y = 2 x_i x - x_i^2
~~~

Với một điểm p_j = (x_j, x_j^2), hiệu giữa tung độ điểm và tung độ đường thẳng tại cùng hoành độ là:

~~~text
x_j^2 - (2 x_i x_j - x_i^2) = (x_j - x_i)^2
~~~

Hiệu này dương với j khác i và bằng 0 khi j = i. Vì vậy đường thẳng là một đường đỡ chạm tập điểm duy nhất tại p_i; p_i là một đỉnh của bao lồi. Lập luận này cũng giải thích vì sao chuỗi biên phía dưới chứa các điểm theo thứ tự x tăng dần.

### 4.5. Cận dưới sắp xếp trong mô hình so sánh

Với n khóa phân biệt, có n! thứ tự đầu ra cần phân biệt. Một cây quyết định so sánh nhị phân có độ cao h chỉ có nhiều nhất 2^h lá. Vì vậy:

~~~text
2^h >= n!
h >= log_2(n!) = Omega(n log n)
~~~

Trong cây quyết định đại số, mỗi phép kiểm tra có số kết quả hữu hạn hằng số (thường là âm, bằng 0, dương), nên số lá ở độ sâu h nhiều nhất là c^h với hằng số c. Từ n! lá cần phân biệt vẫn suy ra độ sâu Omega(n log n).

Kết hợp cận dưới này với phép quy dẫn ở trên cho cận dưới Omega(n log n) của bài toán bao lồi trong mô hình phù hợp.

## 5. Hướng quy dẫn: lỗi dễ mắc nhất

Nếu A quy dẫn về B, thì thuật toán B giải được A sau khi thêm bước biến đổi. Vì vậy:

~~~text
A <=_red B  =>  B không dễ hơn A quá chi phí quy dẫn
~~~ 

Muốn chứng minh B khó, hãy bắt đầu từ một bài toán A đã biết khó và chỉ ra cách giải A bằng một lời giải cho B.

Một cách tự kiểm tra hướng quy dẫn là hỏi:

- Nếu ngày mai có một hộp đen giải B thật nhanh, tôi có thể dùng nó để giải A không?
- Tôi có thể biến mọi đầu vào hợp lệ của A thành đầu vào hợp lệ của B không?
- Từ đầu ra hộp đen B, tôi có khôi phục được câu trả lời hoặc nghiệm của A không?

Nếu câu trả lời cho một trong các câu hỏi là không, quy dẫn chưa hoàn chỉnh.

### 5.1. Vì sao chiều ngược lại không đủ?

Giả sử ta chỉ chứng minh B quy dẫn về A. Khi đó một thuật toán nhanh cho A có thể giúp giải B, nên cận dưới của B có thể chuyển sang A (nếu các điều kiện chi phí phù hợp). Nhưng điều đó không cho phép lấy cận dưới của A để kết luận B khó.

Quy tắc ghi nhớ:

~~~text
Nguồn khó  --->  Đích cần chứng minh khó
       A   <=red  B
~~~ 

## 6. Bảo toàn mô hình tính toán

Cận dưới luôn gắn với một mô hình tính toán. Một quy dẫn hợp lệ về mặt logic nhưng dùng phép toán mạnh hơn mô hình nguồn có thể không chuyển được cận.

Ví dụ, cận dưới Omega(n log n) của sắp xếp áp dụng cho mô hình so sánh: thuật toán chỉ thu được thông tin thứ tự bằng cách so sánh các khóa. Không thể dùng cận này để kết luận mọi thuật toán sắp xếp số nguyên đều cần Omega(n log n), vì mô hình word-RAM có thể khai thác biểu diễn bit, miền giá trị hữu hạn hoặc các phép toán từ máy.

Khi xây dựng quy dẫn, cần kiểm tra:

1. Phép biến đổi đầu vào dùng những phép toán nào?
2. Các phép toán đó có hợp lệ và được tính đúng chi phí trong mô hình đang xét không?
3. Thuật toán B có được dùng những thao tác mạnh hơn mà bài toán A không thể mô phỏng không?
4. Đầu ra B có giữ đủ thông tin để khôi phục kết quả A không?
5. Cận dưới nguồn áp dụng cho đúng mô hình, kích thước và loại bảo đảm đang phân tích không?

Trong ví dụ bao lồi, việc dựng (x_i, x_i^2) dùng số phép toán tuyến tính theo n. Lập luận cận dưới được phát biểu trong mô hình hình học như cây quyết định đại số, không phải một tuyên bố vô điều kiện cho mọi mô hình máy tính.

## 7. Trường hợp xấu nhất, kỳ vọng và thuật toán ngẫu nhiên

Phải giữ nguyên loại bảo đảm khi chuyển cận dưới:

- Cận dưới trường hợp xấu nhất của thuật toán tất định không tự động loại trừ một thuật toán ngẫu nhiên có thời gian kỳ vọng tốt hơn.
- Muốn chứng minh cận dưới cho thuật toán ngẫu nhiên, bài toán nguồn phải có cận dưới tương ứng cho thuật toán ngẫu nhiên, với cùng loại sai số hoặc bảo đảm đúng.
- Với thuật toán Las Vegas, kết quả luôn đúng nhưng thời gian là biến ngẫu nhiên; cần dùng cận dưới cho thời gian kỳ vọng hoặc cận thích hợp khác.
- Với thuật toán Monte Carlo, cần giữ xác suất sai số cho phép trong phép mô phỏng và trong phát biểu cận nguồn.

Nếu phép quy dẫn là tất định và chỉ gọi một lần thuật toán B, kết quả của B có thể được dùng để xây dựng thuật toán A với cùng loại ngẫu nhiên và sai số. Nếu quy dẫn gọi B nhiều lần, cần cộng thời gian của tất cả lời gọi và phân tích cách sai số tích lũy.

## 8. Quy dẫn nhiều lời gọi và quy dẫn kiểu hộp đen

Không phải quy dẫn nào cũng biến đổi một lần rồi gọi B đúng một lần. Có thể thuật toán giải A cần gọi thuật toán B nhiều lần, trong đó đầu vào của lần gọi sau phụ thuộc vào kết quả trước.

Nếu có q(n) lời gọi, mỗi lời gọi có kích thước không quá m(n), thời gian mô phỏng có dạng:

~~~text
T_A(n) <= T_pre(n) + q(n) * T_B(m(n)) + T_post(n)
~~~

Khi chuyển cận dưới, phải giữ hệ số q(n). Nếu q(n) lớn, cận suy ra cho một lời gọi B có thể yếu đi.

Với quy dẫn kiểu hộp đen (Turing reduction), thuật toán A được phép hỏi B nhiều lần và sử dụng các câu trả lời để quyết định câu hỏi tiếp theo. Khi đó cần tính cả số lượng lời gọi, kích thước từng truy vấn, chi phí tạo truy vấn và xử lý câu trả lời, tính thích nghi của truy vấn và xác suất sai nếu B ngẫu nhiên.

Quy dẫn many-one thường đơn giản hơn: một đầu vào A được biến thành một đầu vào B và một lời giải B đủ để khôi phục lời giải A. Khi đề bài yêu cầu cận thời gian, hãy nêu rõ đang dùng loại quy dẫn nào.

## 9. Mẫu trình bày một chứng minh cận dưới bằng quy dẫn

1. **Chọn bài toán nguồn A:** nêu cận dưới đã biết và mô hình áp dụng.
2. **Nêu bài toán đích B:** xác định chính xác biến thể cần chứng minh.
3. **Mô tả phép biến đổi:** từ đầu vào x của A tạo đầu vào f(x) của B.
4. **Chứng minh tính đúng:** chỉ ra lời giải B cho f(x) đủ để giải x của A.
5. **Phân tích kích thước:** xác định m(n), kích thước đầu vào B.
6. **Phân tích chi phí quy dẫn:** tính thời gian tiền xử lý, số lời gọi và hậu xử lý.
7. **Kiểm tra mô hình:** bảo đảm phép biến đổi không dùng thao tác mạnh hơn mô hình đã chọn.
8. **Chuyển cận:** viết bất đẳng thức thời gian và suy ra cận cho B.
9. **Nêu phạm vi:** ghi rõ cận áp dụng cho trường hợp xấu nhất, kỳ vọng, tất định hay ngẫu nhiên.

Mấu chốt của lập luận là: nếu B có thuật toán nhanh hơn cận đang xét, phép quy dẫn sẽ tạo ra thuật toán nhanh cho A; điều này mâu thuẫn với cận dưới đã biết của A.

## 10. Những lỗi thường gặp

- **Đảo chiều quy dẫn.** Muốn truyền cận từ A sang B, cần giải A bằng lời giải B; chiều ngược lại không đủ.
- **Không chứng minh khôi phục được kết quả.** Tạo được một đầu vào B chưa có nghĩa là lời giải B chứa đáp án A.
- **Chỉ xử lý một số đầu vào đặc biệt.** Phép biến đổi phải áp dụng cho mọi đầu vào nguồn hợp lệ cần xét.
- **Bỏ qua tiền xử lý và hậu xử lý.** Nếu chi phí này cùng bậc cận nguồn, không thể kết luận phần giải B phải đạt cận đó.
- **Bỏ qua số lời gọi.** Một quy dẫn gọi B nhiều lần phải tính tổng thời gian các lời gọi.
- **Đổi kích thước sai.** Cận theo n của nguồn không thể đổi thành cận theo m của đích nếu chưa chứng minh quan hệ m(n).
- **Không giữ mô hình tính toán.** Cận dưới trong mô hình so sánh không tự động áp dụng cho word-RAM hoặc mô hình mạnh hơn.
- **Nhầm đầu ra có thứ tự với tập không thứ tự.** Ví dụ bao lồi cần thứ tự các đỉnh quanh biên để khôi phục thứ tự sắp xếp.
- **Dùng cận tất định để kết luận cho thuật toán ngẫu nhiên.** Cần cận nguồn có cùng loại bảo đảm.
- **Không phân biệt cận trường hợp xấu nhất và cận trung bình.** Phép quy dẫn phải giữ đúng phân phối hoặc lượng tử đang xét.
- **Khẳng định hai bài toán tương đương mà không cần thiết.** Để truyền cận dưới từ A sang B, chỉ cần chứng minh A quy dẫn về B; không cần chứng minh chiều ngược lại.

## 11. Câu hỏi tự kiểm tra

1. Nếu A quy dẫn về B, bài toán nào là nguồn đã biết khó và bài toán nào là đích cần chứng minh khó?
2. Vì sao một thuật toán nhanh cho B có thể tạo ra thuật toán cho A?
3. Phép quy dẫn cho bài toán quyết định cần bảo toàn điều kiện Có/Không như thế nào?
4. Với bài toán tìm kiếm, vì sao cần phép chuyển đổi đầu ra?
5. Trong bất đẳng thức thời gian, hai số hạng tiền xử lý và hậu xử lý có vai trò gì?
6. Khi nào có thể bỏ qua chi phí quy dẫn khi suy ra bậc cận dưới?
7. Nếu kích thước đầu vào đích là Theta(n^2), cần đổi cận theo n sang m như thế nào?
8. Vì sao sắp xếp quy dẫn về bao lồi phẳng bằng các điểm trên parabol?
9. Vì sao bài toán bao lồi phải trả về các đỉnh theo thứ tự biên trong ví dụ đó?
10. Vì sao cận dưới sắp xếp trong mô hình so sánh không tự động áp dụng cho word-RAM?
11. Khi quy dẫn gọi B nhiều lần, cần tính những chi phí nào?
12. Vì sao cận dưới trường hợp xấu nhất cho thuật toán tất định không tự động loại trừ thuật toán ngẫu nhiên?

Quy dẫn biến một cận dưới đã biết thành công cụ phân tích bài toán mới. Mấu chốt không phải là sự giống nhau bề ngoài giữa hai bài toán, mà là một phép biến đổi đúng, có chi phí được kiểm soát, bảo toàn kích thước và mô hình tính toán. Luôn kiểm tra hướng quy dẫn: bài toán nguồn khó phải được giải bằng thuật toán cho bài toán đích cần chứng minh khó.
