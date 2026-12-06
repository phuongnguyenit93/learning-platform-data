# Chứng minh cận dưới và ghép thành cận Θ

Khi phân tích một thuật toán đệ quy, ta thường tìm được một công thức mô tả thời gian chạy, chẳng hạn T(n) = 2T(n/2) + n. Giải truy hồi có thể cho ta một cận trên, một cận dưới hoặc một kết quả chặt. Muốn kết luận T(n) = Θ(g(n)), cần chứng minh cả hai phía: T(n) = O(g(n)) và T(n) = Ω(g(n)). Một phép biến đổi đại số hoặc một dự đoán từ vài giá trị nhỏ chưa đủ để khẳng định cận chặt.

Bài học này tập trung vào cách chứng minh cận dưới của truy hồi, sau đó ghép nó với cận trên để thu được Θ. Ta dùng cây đệ quy để nhìn thấy công việc bắt buộc ở các lá và từng mức, dùng phương pháp thế để trình bày chứng minh quy nạp, rồi đối chiếu các kết quả với các trường hợp của định lý Master.

Bài học thuộc chương **Giải truy hồi** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát biểu chính xác ý nghĩa của Ω, O và Θ.
- Đọc cây đệ quy để tìm công việc tối thiểu mà thuật toán phải thực hiện.
- Chứng minh cận dưới từ số lá hoặc tổng công việc ở từng mức.
- Dùng phương pháp thế và quy nạp để chứng minh T(n) = Ω(g(n)).
- Ghép một cận dưới với cận trên tương ứng để kết luận Θ(g(n)).
- Áp dụng các ý tưởng này vào các truy hồi chia để trị thường gặp.
- Nhận biết điều kiện và giới hạn khi dùng định lý Master.

## 1. Ba ký pháp cần phân biệt

Cho T(n) là thời gian chạy của thuật toán trên đầu vào kích thước n và g(n) là một hàm dương khi n đủ lớn.

### 1.1. Cận trên O

Ta nói T(n) = O(g(n)) nếu tồn tại các hằng số c > 0 và n₀ sao cho:

~~~text
0 <= T(n) <= c * g(n), với mọi n >= n0
~~~

Cận O cho biết T(n) tăng không nhanh hơn g(n), bỏ qua hệ số hằng và các giá trị n nhỏ. Nó thường được dùng để chứng minh thuật toán không vượt quá một mức chi phí.

### 1.2. Cận dưới Ω

Ta nói T(n) = Ω(g(n)) nếu tồn tại c > 0 và n₀ sao cho:

~~~text
T(n) >= c * g(n), với mọi n >= n0
~~~

Cận Ω cho biết thuật toán phải tốn ít nhất một lượng công việc có bậc g(n) trong mô hình và giả định đang xét. Muốn chứng minh cận dưới, phải chỉ ra công việc bắt buộc; chỉ quan sát rằng một biểu thức có hạng tử g(n) không đủ nếu chưa xác định chiều bất đẳng thức.

### 1.3. Cận chặt Θ

Ta nói T(n) = Θ(g(n)) nếu tồn tại c₁, c₂ > 0 và n₀ sao cho:

~~~text
c1 * g(n) <= T(n) <= c2 * g(n), với mọi n >= n0
~~~

Tương đương, T(n) = O(g(n)) và T(n) = Ω(g(n)). Cận Θ cho biết tốc độ tăng của T(n) được xác định đến một hệ số hằng.

### 1.4. Quan hệ giữa các cận

| Kết quả | Ý nghĩa | Điều cần chứng minh |
| --- | --- | --- |
| O(g(n)) | Không tăng nhanh hơn g(n) | Một bất đẳng thức phía trên |
| Ω(g(n)) | Không nhỏ hơn g(n) về bậc | Một bất đẳng thức phía dưới |
| Θ(g(n)) | Tăng cùng bậc với g(n) | Cả hai phía |

Ví dụ, T(n) = O(n²) không cho phép kết luận T(n) = Θ(n²), vì T(n) cũng có thể là Θ(n log n), Θ(n) hoặc nhỏ hơn. Cần thêm cận dưới Ω(n²) để ghép thành Θ(n²).

## 2. Mô hình truy hồi và giả định

Xét truy hồi chia để trị dạng:

~~~text
T(n) = a * T(n / b) + f(n)
~~~

Trong đó:

- a >= 1 là số bài toán con ở mỗi lời gọi.
- b > 1 là hệ số giảm kích thước.
- f(n) là chi phí ngoài các lời gọi đệ quy, chẳng hạn chia dữ liệu và ghép kết quả.
- T(n) có giá trị cơ sở khi n đủ nhỏ.

Để đơn giản, trước tiên giả sử n là lũy thừa của b, chi phí không âm, T(n) = Θ(1) ở kích thước cơ sở và f(n) >= 0. Sau đó có thể xử lý floor, ceiling và kích thước không phải lũy thừa bằng cách điều chỉnh hằng số hoặc dùng các khoảng kích thước tương đương.

Giả định không âm rất quan trọng. Nếu một truy hồi có các hạng tử âm, không thể cộng các chi phí ở các mức rồi dùng tổng đó làm cận dưới mà bỏ qua khả năng triệt tiêu.

## 3. Cận dưới từ số lá của cây đệ quy

Cây đệ quy biểu diễn các lời gọi con. Gốc là bài toán kích thước n; mỗi nút sinh a nút con có kích thước n/b. Quá trình dừng khi kích thước còn ở mức cơ sở.

### 3.1. Chiều cao cây

Sau h mức, kích thước bài toán con là n/b^h. Cây chạm trường hợp cơ sở khi:

~~~text
n / b^h = 1
b^h = n
h = log_b(n)
~~~

Vì vậy chiều cao là Θ(log n), với cơ số log chỉ ảnh hưởng hệ số hằng.

### 3.2. Số lá

Mỗi nút sinh a nút con, nên số nút ở mức i là a^i. Ở mức lá h, số lá là:

~~~text
L = a^h
  = a^(log_b n)
  = n^(log_b a)
~~~

Đặt p = log_b(a). Khi đó L = n^p.

Nếu mỗi lá cần ít nhất một lượng công việc hằng số dương, tổng công việc tại các lá ít nhất là cL với c > 0. Do đó:

~~~text
T(n) = Omega(n^p)
~~~

Đây là cận dưới tự nhiên đến từ số lượng bài toán con cơ sở. Nó không phụ thuộc vào việc chi phí ở các nút trong lớn hay nhỏ, miễn các chi phí là không âm.

### 3.3. Ví dụ: T(n) = 3T(n/2) + n

Ở đây a = 3 và b = 2. Số lá là:

~~~text
L = n^(log_2 3)
~~~

Mỗi lá tốn Θ(1), nên riêng các lá đã cần Ω(n^(log₂3)) thời gian. Vì log₂3 lớn hơn 1, cận dưới này tăng nhanh hơn n. Phần công việc n ở gốc không thể làm tổng thời gian nhỏ đi.

Cận dưới từ lá là một cách chứng minh đơn giản, nhưng không phải lúc nào cũng chặt. Nếu f(n) lớn hơn đáng kể công việc của các lá, các mức trong có thể tạo ra cận dưới mạnh hơn.

## 4. Cận dưới từ tổng công việc ở từng mức

Tại mức i của cây, có a^i nút. Mỗi nút xử lý một bài toán kích thước n/b^i và thực hiện chi phí ngoài đệ quy là f(n/b^i). Tổng chi phí không đệ quy của mức i là:

~~~text
W_i = a^i * f(n / b^i)
~~~

Với các chi phí không âm, tổng thời gian ít nhất bằng tổng chi phí ở bất kỳ tập mức nào ta chọn. Do đó:

~~~text
T(n) >= sum(W_i, i in S)
~~~

với S là một tập mức hợp lệ. Đây là cơ sở để chứng minh Ω bằng cách tìm nhiều mức cùng đóng góp một lượng công việc đáng kể.

### 4.1. Trường hợp công việc mỗi mức không đổi theo n

Xét T(n) = 2T(n/2) + n. Ở mức i:

~~~text
W_i = 2^i * (n / 2^i) = n
~~~

Mỗi mức trong có tổng chi phí Θ(n). Cây có Θ(log n) mức trước khi đến lá. Vì vậy tổng chi phí các mức trong là:

~~~text
T(n) = Omega(n log n)
~~~

Đây là một cận dưới mạnh hơn cận Ω(n) chỉ thu được từ số lá.

### 4.2. Trường hợp tổng công việc giảm theo mức

Xét T(n) = 2T(n/2) + n². Ở mức i:

~~~text
W_i = 2^i * (n / 2^i)^2
    = n^2 / 2^i
~~~

Chi phí mức đầu là n²; các mức sau giảm theo cấp số nhân. Chỉ xét mức gốc đã cho T(n) = Ω(n²). Các mức sâu hơn không làm mất cận dưới này.

### 4.3. Trường hợp tổng công việc tăng về phía lá

Xét T(n) = 4T(n/2) + n. Ở mức i:

~~~text
W_i = 4^i * (n / 2^i)
    = n * 2^i
~~~

Tổng công việc tăng theo mức. Mức lá có số nút 4^(log₂n) = n², nên riêng lá đã cho cận Ω(n²).

### 4.4. Quy tắc nhận diện từ cây

| Tổng chi phí mỗi mức | Nguồn cận dưới mạnh |
| --- | --- |
| Xấp xỉ không đổi | Số mức nhân với chi phí mỗi mức |
| Giảm hình học | Một số mức đầu, thường là gốc |
| Tăng hình học | Các mức cuối, đặc biệt là lá |

Đây là cách nhìn định tính. Để có chứng minh chính thức, hãy viết W_i, chọn dãy mức và chỉ ra tổng của chúng có cận dưới mong muốn.

## 5. Chứng minh cận dưới bằng phương pháp thế

Phương pháp thế (substitution method) bắt đầu bằng một dự đoán T(n) = Ω(g(n)), sau đó chứng minh dự đoán bằng quy nạp. Tên gọi “thế” xuất phát từ việc thay giả thiết quy nạp cho các lời gọi con vào truy hồi.

### 5.1. Các bước chứng minh

1. Dự đoán hàm g(n) dựa trên cây đệ quy, định lý Master hoặc một phép khai triển.
2. Phát biểu mệnh đề đủ mạnh, chẳng hạn T(n) >= c g(n) với mọi n >= n₀.
3. Chọn hằng số c > 0 và ngưỡng n₀ phù hợp với trường hợp cơ sở.
4. Giả sử mệnh đề đúng cho các kích thước nhỏ hơn n.
5. Thế các giả thiết quy nạp vào truy hồi và biến đổi để thu được T(n) >= c g(n).
6. Kiểm tra riêng các kích thước cơ sở và các giá trị n nhỏ.

Một chứng minh cận dưới cần chiều bất đẳng thức đúng. Nếu truy hồi là T(n) = aT(n/b)+f(n) với các hạng tử không âm, thay cận dưới của T(n/b) sẽ cho cận dưới của T(n).

### 5.2. Ví dụ: chứng minh Ω(n log n)

Xét:

~~~text
T(n) = 2T(n/2) + n
T(1) = d, với d > 0
~~~

Ta muốn chứng minh T(n) = Ω(n log₂n). Giả sử n là lũy thừa của 2.

Chọn c = 1/2. Ta chứng minh T(n) >= c n log₂n cho n đủ lớn. Giả sử điều này đúng ở n/2. Khi đó:

~~~text
T(n) = 2T(n/2) + n
     >= 2 * [c * (n/2) * log2(n/2)] + n
     = c*n*(log2(n) - 1) + n
     = c*n*log2(n) + n - c*n
~~~

Với c <= 1, biểu thức n - c*n không âm. Do đó:

~~~text
T(n) >= c*n*log2(n)
~~~

Chọn ngưỡng n₀ đủ lớn để mệnh đề đúng ở các trường hợp cơ sở. Ta có T(n) = Ω(n log n).

Cây đệ quy đã gợi ý kết quả vì mỗi mức có tổng chi phí n và có Θ(log n) mức. Phương pháp thế biến quan sát đó thành chứng minh quy nạp.

### 5.3. Ví dụ: chứng minh Ω(n^p) từ số lá

Xét T(n) = 3T(n/2) + n với T(1) = d > 0. Đặt p = log₂3. Chỉ cần chứng minh số lá của cây là n^p và mỗi lá tốn ít nhất d.

Nếu n = 2^h, số lá là 3^h = (2^h)^(log₂3) = n^p. Tổng chi phí ở lá ít nhất d n^p, vì thế T(n) >= d n^p. Suy ra T(n) = Ω(n^p).

Lập luận này là một chứng minh trực tiếp bằng cấu trúc cây; cũng có thể viết lại thành quy nạp nếu muốn tuân theo khuôn phương pháp thế.

### 5.4. Cẩn thận với giả thiết quy nạp

Không được giả sử mệnh đề đúng cho n rồi dùng chính nó để chứng minh ở n. Với truy hồi giảm kích thước, giả thiết quy nạp phải áp dụng cho n/b hoặc các kích thước con nhỏ hơn n.

Nếu có floor hoặc ceiling, kích thước con có thể là floor(n/b) và ceiling(n/b). Khi đó cần phát biểu giả thiết cho mọi m < n đủ lớn và chọn hằng số để bao phủ cả hai nhánh.

## 6. Ghép cận dưới với cận trên để có Θ

Sau khi có cận dưới, cần một cận trên có cùng hàm g(n). Nếu hai phía khác nhau, chưa thể kết luận Θ theo hàm đang xét.

### 6.1. Nguyên tắc ghép

Giả sử đã chứng minh:

~~~text
T(n) >= c1 * g(n), với n >= n1
T(n) <= c2 * g(n), với n >= n2
~~~

Chọn n₀ = max(n₁,n₂). Với mọi n >= n₀, cả hai bất đẳng thức cùng đúng:

~~~text
c1 * g(n) <= T(n) <= c2 * g(n)
~~~

Do đó T(n) = Θ(g(n)). Đây là bước kết luận bắt buộc; không nên viết Θ chỉ vì một trong hai phía đã được chứng minh.

### 6.2. Ví dụ đầy đủ: T(n) = 2T(n/2) + n

Ta đã chứng minh cận dưới Ω(n log n) bằng cách đếm công việc ở mỗi mức hoặc bằng quy nạp. Bây giờ chứng minh cận trên.

Ở mức i, tổng chi phí ngoài đệ quy bằng n. Có log₂n mức trong, nên tổng chi phí các mức trong là O(n log n). Số lá là n; mỗi lá tốn Θ(1), nên chi phí lá là O(n). Tổng cộng:

~~~text
T(n) = O(n log n) + O(n)
     = O(n log n)
~~~

Ghép hai phía:

~~~text
T(n) = Omega(n log n)
T(n) = O(n log n)
T(n) = Theta(n log n)
~~~

### 6.3. Ví dụ: T(n) = 2T(n/2) + n²

Cận dưới: chi phí ở gốc đã là n², nên T(n) = Ω(n²).

Cận trên: ở mức i, chi phí là n²/2^i. Tổng các mức trong bị chặn bởi cấp số nhân:

~~~text
n^2 + n^2/2 + n^2/4 + ... < 2n^2
~~~

Các lá có tổng chi phí Θ(n), không vượt bậc n². Vì vậy T(n) = O(n²). Ghép lại:

~~~text
T(n) = Theta(n^2)
~~~

### 6.4. Ví dụ: T(n) = 3T(n/2) + n

Đặt p = log₂3 > 1. Cận dưới từ lá là Ω(n^p). Chi phí ở mức i là 3^i(n/2^i) = n(3/2)^i, tăng hình học về phía lá. Tổng chi phí các mức và lá bị chặn trên bởi hằng số nhân với n^p. Do đó T(n) = O(n^p). Ghép hai phía:

~~~text
T(n) = Theta(n^(log_2 3))
~~~

Ví dụ này cho thấy công việc tại các mức sâu và số lượng lá có thể chi phối cả cận dưới lẫn cận trên.

### 6.5. Cận dưới và cận trên không cùng bậc

Giả sử ta chỉ có Ω(n) và O(n²). Điều đó chỉ cho biết:

~~~text
c*n <= T(n) <= C*n^2
~~~

Ta chưa biết T(n) là Θ(n), Θ(n log n), Θ(n²) hay một hàm nằm giữa. Cần siết chặt ít nhất một phía cho đến khi hai hàm khớp nhau.

## 7. Liên hệ với định lý Master

Với truy hồi chuẩn:

~~~text
T(n) = a*T(n/b) + f(n)
a >= 1, b > 1
~~~

đặt p = log_b(a). Định lý Master so sánh f(n) với n^p. Ba trường hợp dưới đây cho cả kết quả Θ; có thể hiểu mỗi kết quả là sự kết hợp giữa cận dưới và cận trên từ cây đệ quy.

### 7.1. Trường hợp 1: lá chi phối

Nếu tồn tại ε > 0 sao cho:

~~~text
f(n) = O(n^(p-epsilon))
~~~

thì:

~~~text
T(n) = Theta(n^p)
~~~

Cận dưới Ω(n^p) đến từ số lá. Cận trên có được vì tổng chi phí ở các mức trong không vượt quá một cấp số nhân bị chặn bởi bậc của lá.

### 7.2. Trường hợp 2: nhiều mức cùng đóng góp

Nếu:

~~~text
f(n) = Theta(n^p * log^k(n)), với k >= 0
~~~

thì:

~~~text
T(n) = Theta(n^p * log^(k+1)(n))
~~~

Mỗi mức có tổng chi phí Θ(n^p log^k(n)); có Θ(log n) mức. Cộng các mức cho thêm một thừa số log n. Đây đồng thời là cách nhìn cho cận dưới và cận trên.

### 7.3. Trường hợp 3: chi phí ở gốc và các mức trên chi phối

Nếu tồn tại ε > 0 sao cho:

~~~text
f(n) = Omega(n^(p+epsilon))
~~~

và điều kiện đều (regularity condition) đúng: tồn tại c < 1 sao cho với n đủ lớn:

~~~text
a * f(n/b) <= c * f(n)
~~~

thì:

~~~text
T(n) = Theta(f(n))
~~~

Điều kiện đều bảo đảm chi phí ở các mức sâu giảm đủ nhanh so với mức cha. Cận dưới Ω(f(n)) đến trực tiếp từ chi phí ở gốc; tổng các mức còn lại và lá được chặn trên bởi cấp số nhân.

### 7.4. Bảng tóm tắt

| So sánh f(n) với n^p | Kết quả | Nguồn trực giác của cận dưới |
| --- | --- | --- |
| f(n) = O(n^(p-ε)) | Θ(n^p) | Số lá |
| f(n) = Θ(n^p log^k n) | Θ(n^p log^(k+1)n) | Θ(log n) mức cùng bậc |
| f(n) = Ω(n^(p+ε)) và đều | Θ(f(n)) | Chi phí ở gốc |

Không được áp dụng trường hợp 3 nếu chưa kiểm tra điều kiện đều. Nếu f(n) dao động mạnh hoặc truy hồi không có dạng chuẩn, cần dùng cây đệ quy, thế, hoặc một định lý tổng quát hơn.

## 8. Cận dưới bằng khai triển truy hồi

Không phải lúc nào cũng cần vẽ toàn bộ cây. Ta có thể thay truy hồi lặp đi lặp lại để đưa T(n) về các trường hợp cơ sở.

### 8.1. Truy hồi giảm một đơn vị

Xét:

~~~text
T(n) = T(n - 1) + 1
T(1) = d
~~~

Khai triển:

~~~text
T(n) = T(n - 2) + 2
     = T(n - 3) + 3
     = ...
     = T(1) + (n - 1)
~~~

Vì T(1) là hằng số dương, T(n) >= n-1. Suy ra T(n) = Ω(n). Mặt khác biểu thức khai triển cũng cho T(n) = O(n), nên T(n) = Θ(n).

### 8.2. Truy hồi giảm một nửa

Xét:

~~~text
T(n) = T(n/2) + 1
T(1) = d
~~~

Sau k lần khai triển:

~~~text
T(n) = T(n/2^k) + k
~~~

Dừng khi n/2^k = 1, tức k = log₂n. Vì vậy T(n) = d + log₂n = Θ(log n). Số bước đệ quy tạo ra cận dưới Ω(log n), còn phép khai triển đầy đủ cho cả cận trên O(log n).

### 8.3. Truy hồi có bất đẳng thức

Đôi khi chỉ biết:

~~~text
T(n) >= a*T(n/b) + f(n)
~~~

Nếu a, f(n) và T(n) không âm, ta vẫn có thể dùng cây đệ quy để tạo cận dưới. Mỗi lần thay thế chỉ làm vế phải nhỏ hơn hoặc bằng T(n), nên sau nhiều mức ta thu được một tổng các chi phí bắt buộc.

Ngược lại, nếu chỉ biết T(n) <= aT(n/b)+f(n), ta có cơ sở để chứng minh cận trên. Không thể đảo chiều bất đẳng thức khi chưa có giả định bổ sung.

## 9. Chọn đúng nguồn cận dưới

Một truy hồi có thể chứa nhiều nguồn chi phí. Hãy kiểm tra từng nguồn trước khi chọn cách chứng minh.

### 9.1. Cận từ chi phí tại gốc

Nếu f(n) >= c g(n) với c > 0, và T(n) bao gồm chi phí f(n) cùng các chi phí con không âm, thì ngay lập tức:

~~~text
T(n) >= f(n) >= c*g(n)
~~~

Do đó T(n) = Ω(g(n)). Đây thường là cách nhanh nhất khi chi phí ngoài đệ quy đã lớn.

### 9.2. Cận từ số lá

Nếu cây có L(n) lá và mỗi lá cần ít nhất một lượng chi phí dương hằng số, thì T(n) = Ω(L(n)). Đây là lựa chọn phù hợp khi số lượng bài toán con ở đáy tăng nhanh.

### 9.3. Cận từ một nhóm mức

Nếu mỗi mức trong một dải có tổng chi phí ít nhất c g(n), và dải có q(n) mức, thì:

~~~text
T(n) >= c * q(n) * g(n)
~~~

Ví dụ q(n) = Θ(log n) và g(n) = n^p cho ta Ω(n^p log n). Đây là lý do cần tính W_i thay vì chỉ đếm lá.

### 9.4. Cận từ một nhánh

Với truy hồi T(n) >= T(n/b) + f(n), chỉ cần đi theo một nhánh từ gốc đến lá đã cho:

~~~text
T(n) >= f(n) + f(n/b) + ... + f(1)
~~~

Cận này có thể hữu ích khi số nhánh không rõ hoặc cây không cân bằng. Tuy nhiên, một nhánh chỉ phản ánh phần công việc bắt buộc trên đường đi đó; nếu nhiều nhánh cùng được thực thi, cộng thêm các nhánh khác có thể cho cận mạnh hơn.

## 10. Từ cận của truy hồi đến cận của thuật toán

Cần phân biệt hai loại phát biểu:

- **Cận dưới của truy hồi T(n):** chứng minh thời gian của thuật toán đang được mô hình hóa bởi truy hồi ít nhất là Ω(g(n)).
- **Cận dưới của bài toán:** chứng minh mọi thuật toán trong một mô hình tính toán nhất định đều cần ít nhất Ω(g(n)) thao tác trong trường hợp đã nêu.

Một thuật toán cụ thể có thể chạy Θ(n²), nhưng điều đó không chứng minh bài toán cần Ω(n²) với mọi thuật toán. Có thể tồn tại thuật toán khác nhanh hơn.

Ví dụ, một thuật toán sắp xếp bằng hai vòng lặp có thể có thời gian Θ(n²). Để chứng minh mọi thuật toán sắp xếp so sánh cần Ω(n log n), phải dùng lập luận riêng về số thứ tự đầu vào và số lá của cây quyết định; không thể chỉ nhìn truy hồi của một thuật toán cụ thể.

### 10.1. Nêu rõ mô hình và trường hợp phân tích

Cận dưới phụ thuộc vào điều đang đếm:

- Worst-case, average-case hay best-case.
- Số phép so sánh, phép toán số học, thao tác bit hay I/O.
- Mô hình RAM, word-RAM, mô hình bit hoặc external-memory.
- Kích thước đầu vào n và cách đo kích thước đó.

Một cận Ω(n) theo số phép toán không tự động là cận Ω(n) theo số lần đọc đĩa nếu mỗi thao tác có thể xử lý một block nhiều phần tử.

## 11. Xử lý trường hợp cơ sở và kích thước không chia hết

Cây đệ quy thường được trình bày với n là lũy thừa của b để công thức gọn. Thuật toán thật có thể chia thành floor(n/b), ceiling(n/b) hoặc các phần có kích thước chênh lệch một đơn vị.

### 11.1. Floor và ceiling

Nếu truy hồi có dạng:

~~~text
T(n) = a*T(ceil(n/b)) + f(n)
~~~

thì chiều cao vẫn có bậc Θ(log n) khi b > 1 cố định. Số lá và kích thước lá có thể chênh lệch giữa các nhánh, nhưng thường có thể chặn bằng các cây cân bằng tương ứng để suy ra cùng bậc tiệm cận.

Không nên thay floor/ceiling bằng n/b trong một đẳng thức chính xác. Có thể dùng nó như xấp xỉ để dự đoán, nhưng chứng minh cần bất đẳng thức bao phủ mọi kích thước con.

### 11.2. Trường hợp cơ sở

Một chứng minh quy nạp phải bao phủ một tập hữu hạn các kích thước cơ sở. Nếu dùng T(n) >= c g(n), hãy chọn c đủ nhỏ để bất đẳng thức đúng trên toàn bộ khoảng cơ sở. Nếu cần, tăng n₀ và kiểm tra các giá trị n trong khoảng từ 1 đến n₀ riêng.

Hằng số c không cần tối ưu; nó chỉ cần dương và làm cho bất đẳng thức đúng.

### 11.3. Logarit và cơ số

Trong ký pháp tiệm cận, log₂n, log₃n và ln n khác nhau bởi hệ số hằng. Vì vậy Θ(n log₂n) = Θ(n ln n). Tuy nhiên, khi giải truy hồi cụ thể hoặc tính số mức, hãy dùng cùng cơ số để tránh sai lệch trong đại số.

## 12. Các lỗi thường gặp khi chứng minh cận dưới

- **Chỉ chứng minh O rồi kết luận Θ:** cận trên không cho biết thuật toán có thể nhanh hơn hay không.
- **Đếm số lá nhưng quên chi phí mỗi lá:** cận Ω(L) cần mỗi lá có chi phí ít nhất một hằng số dương.
- **Bỏ qua công việc ở các mức trong:** số lá có thể cho cận yếu hơn tổng công việc của nhiều mức.
- **Cộng chi phí mức sai chiều:** cận dưới cần dùng các chi phí không âm và bất đẳng thức >=.
- **Nhầm matching giữa cận của một thuật toán và cận của bài toán:** truy hồi của một thuật toán không chứng minh giới hạn cho mọi thuật toán.
- **Áp dụng Master khi sai dạng:** truy hồi không có số nhánh và kích thước con đồng nhất có thể cần công cụ khác.
- **Quên điều kiện đều ở Master case 3:** chỉ f(n) lớn hơn n^p chưa đủ để kết luận Θ(f(n)).
- **Bỏ qua trường hợp cơ sở:** quy nạp không hoàn chỉnh nếu không xác minh các giá trị ban đầu.
- **Xem floor/ceiling như đẳng thức:** cần chứng minh bất đẳng thức cho kích thước con thực tế.
- **Không nêu mô hình chi phí:** số phép toán, bit và I/O có thể dẫn đến các cận khác nhau.

## 13. Bài tập tự kiểm tra

### Bài 1: Cận từ số lá

Với T(n) = 5T(n/2) + n và T(1) = 1, hãy tính số lá của cây đệ quy và suy ra một cận dưới.

**Gợi ý trả lời:** h = log₂n, số lá là 5^h = n^(log₂5). Mỗi lá tốn hằng số dương nên T(n) = Ω(n^(log₂5)).

### Bài 2: Cận từ từng mức

Với T(n) = 2T(n/2) + n, tổng chi phí ngoài đệ quy ở mức i là bao nhiêu? Cận dưới nào thu được khi cộng các mức?

**Gợi ý trả lời:** W_i = 2^i(n/2^i) = n. Có Θ(log n) mức trong nên T(n) = Ω(n log n).

### Bài 3: Ghép cận

Bạn đã chứng minh T(n) = Ω(n²) và T(n) = O(n² log n). Có thể kết luận T(n) = Θ(n²) không? Cần thêm gì?

**Gợi ý trả lời:** chưa thể; hai cận chưa cùng hàm. Cần cải thiện cận trên thành O(n²) hoặc tìm một cận dưới mạnh hơn tương ứng, rồi ghép hai phía.

### Bài 4: Phương pháp thế

Với T(n) = 2T(n/2) + n và T(1) = 1, hãy phác thảo chứng minh T(n) = Ω(n log n) bằng quy nạp.

**Gợi ý trả lời:** dự đoán T(n) >= c n log₂n. Giả sử đúng cho n/2; thế vào truy hồi được T(n) >= c n(log₂n-1)+n. Chọn c <= 1 để biểu thức ít nhất c n log₂n, rồi kiểm tra cơ sở.

### Bài 5: Chi phí gốc

Với T(n) = 2T(n/2) + n³ và các chi phí con không âm, cận dưới trực tiếp nào có thể suy ra?

**Gợi ý trả lời:** chi phí tại gốc đã là n³ nên T(n) >= n³, tức Ω(n³).

### Bài 6: Phân biệt cận truy hồi và cận bài toán

Một thuật toán giải bài toán X có thời gian Θ(n²). Có thể kết luận mọi thuật toán giải X đều cần Ω(n²) không? Vì sao?

**Gợi ý trả lời:** không. Kết quả chỉ mô tả thuật toán đang xét. Cận dưới cho bài toán phải chứng minh mọi thuật toán trong mô hình đã xác định đều cần lượng công việc đó.

### Bài 7: Kiểm tra Master

Cho T(n) = 2T(n/2) + n². Xác định p = log₂2 và kiểm tra điều kiện đều để chọn trường hợp Master.

**Gợi ý trả lời:** p = 1; f(n)=n²=Ω(n^(1+1)). Ta có 2f(n/2)=2(n/2)²=n²/2 <= c n² với c=1/2<1. Master case 3 cho T(n)=Θ(n²).

## Kết luận

Muốn chứng minh T(n) = Ω(g(n)), hãy chỉ ra công việc bắt buộc của truy hồi: chi phí tại gốc, số lá, tổng chi phí của một dải mức hoặc chi phí dọc theo một nhánh. Cây đệ quy giúp xác định nguồn cận dưới; phương pháp thế chuyển dự đoán thành chứng minh quy nạp có hằng số và trường hợp cơ sở rõ ràng.

Để kết luận T(n) = Θ(g(n)), phải có cả T(n) = Ω(g(n)) và T(n) = O(g(n)) với cùng một hàm g(n). Khi ghép hai bất đẳng thức, chọn ngưỡng n₀ đủ lớn để cả hai cùng đúng. Định lý Master cung cấp một cách có hệ thống để thu được cận chặt cho truy hồi chia đều, nhưng mỗi trường hợp có điều kiện riêng, đặc biệt là điều kiện đều ở trường hợp 3.

Cuối cùng, hãy nêu rõ cận đang mô tả truy hồi của một thuật toán hay giới hạn của toàn bộ bài toán, đồng thời chỉ rõ mô hình chi phí và trường hợp phân tích. Một chứng minh cận dưới tốt không chỉ đưa ra ký hiệu Ω; nó giải thích chính xác công việc nào là bắt buộc và vì sao không thể ít hơn.
