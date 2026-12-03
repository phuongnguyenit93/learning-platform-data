# Những sai lầm khi áp dụng cận độc lập cho dữ liệu phụ thuộc

Nhiều cận xác suất quen thuộc được chứng minh dưới giả định các biến ngẫu nhiên độc lập. Khi dữ liệu có phụ thuộc, áp dụng nguyên xi các cận đó có thể tạo ra kết luận quá mạnh, thậm chí sai hoàn toàn.

Trong phân tích thuật toán, phụ thuộc xuất hiện khi các mẫu dùng chung phần tử, các biến cùng chịu ảnh hưởng của một trạng thái ngẫu nhiên, các cạnh của những đại lượng khác nhau dùng chung đỉnh, hoặc thuật toán chọn bước tiếp theo dựa trên kết quả trước đó.

Cần xác định chính xác loại phụ thuộc trước khi dùng Markov, Chebyshev, Chernoff, Hoeffding hay một bất đẳng thức tập trung khác. Bài học phân biệt những cận cần độc lập với những cận không cần độc lập, chỉ ra nơi giả định độc lập đi vào chứng minh, và giới thiệu các cách xử lý phù hợp như dùng hiệp phương sai, cấu trúc phụ thuộc âm hoặc martingale.

## 1. Biến ngẫu nhiên độc lập và phụ thuộc

Hai biến ngẫu nhiên X và Y độc lập nếu với mọi tập giá trị phù hợp:

~~~text
P(X in A and Y in B) = P(X in A) P(Y in B)
~~~

Trực giác là biết giá trị của X không làm thay đổi phân phối của Y. Với nhiều biến, độc lập đồng thời mạnh hơn độc lập từng đôi: mọi nhóm con phải có phân phối chung bằng tích các phân phối biên.

Hai biến có thể không tương quan nhưng vẫn phụ thuộc. Độc lập kéo theo hiệp phương sai bằng 0 khi các phương sai hữu hạn, nhưng hiệp phương sai bằng 0 không đủ để kết luận độc lập.

### 1.1. Nguồn phụ thuộc trong thuật toán

- Lấy mẫu không hoàn lại: sau khi một phần tử được chọn, thành phần còn lại của tập thay đổi.
- Cửa sổ trượt: hai cửa sổ liên tiếp dùng chung phần lớn phần tử.
- Đồ thị ngẫu nhiên: bậc của hai đỉnh có thể cùng phụ thuộc vào cạnh nối giữa chúng.
- Băm hoặc phân phối: nhiều sự kiện va chạm có thể cùng phụ thuộc vào một lựa chọn hàm băm.
- Thuật toán thích nghi: lựa chọn ở bước sau phụ thuộc vào quan sát ở các bước trước.

Không nên kết luận độc lập chỉ vì mỗi biến được tạo ra bởi một phép thử ngẫu nhiên hoặc có cùng xác suất biên.

## 2. Phản ví dụ: các biến cùng chịu một nguồn ngẫu nhiên

Cho Z là biến Bernoulli với P(Z = 0) = P(Z = 1) = 1/2. Đặt X_1 = X_2 = ... = X_n = Z. Mỗi X_i đều nhận giá trị 0 hoặc 1 và có kỳ vọng 1/2. Tuy nhiên, các biến hoàn toàn phụ thuộc vì chúng luôn bằng nhau.

Đặt S = X_1 + ... + X_n. Khi đó:

~~~text
S = 0 với xác suất 1/2
S = n với xác suất 1/2
E[S] = n/2
P(S = n) = 1/2
~~~

Nếu nhầm các X_i là độc lập Bernoulli(1/2), ta có thể áp dụng Chernoff và kết luận xác suất S đạt n nhỏ theo hàm mũ của n. Nhưng xác suất thật là 1/2. Cận Chernoff độc lập không áp dụng cho các biến này.

Ví dụ cho thấy các xác suất biên và kỳ vọng riêng lẻ không đủ để suy ra mức tập trung của tổng. Phải biết cấu trúc phụ thuộc giữa các biến.

## 3. Vì sao Chernoff và Hoeffding cần điều kiện độc lập?

Giả sử S = X_1 + ... + X_n là tổng các biến ngẫu nhiên. Phương pháp hàm sinh moment thường xét E[exp(lambda S)] để chặn xác suất đuôi bằng Markov áp dụng cho exp(lambda S).

Ta có:

~~~text
E[exp(lambda S)] = E[product_i exp(lambda X_i)]
~~~

Nếu các X_i độc lập đồng thời, kỳ vọng của tích tách thành tích các kỳ vọng:

~~~text
E[exp(lambda S)] = product_i E[exp(lambda X_i)]
~~~

Đây là bước then chốt trong nhiều chứng minh Chernoff. Khi các biến phụ thuộc, đẳng thức phân tích tích này nói chung không còn đúng. Biết riêng từng phân phối biên không đủ để khôi phục nó.

Với các biến Bernoulli độc lập và tổng kỳ vọng mu, một dạng cận Chernoff là:

~~~text
P(S >= (1 + delta) mu) <= exp(-mu delta^2 / (2 + delta))
P(S <= (1 - delta) mu) <= exp(-mu delta^2 / 2), 0 < delta < 1
~~~

Với các biến độc lập X_i nằm trong đoạn [a_i, b_i], Hoeffding cho:

~~~text
P(S - E[S] >= t) <= exp(-2 t^2 / sum_i (b_i - a_i)^2)
~~~

Các cận này không được áp dụng chỉ vì từng biến bị chặn hoặc có cùng kỳ vọng. Cần kiểm tra điều kiện độc lập hoặc một giả định phụ thuộc thay thế được định lý cho phép.

## 4. Những cận vẫn đúng khi không có độc lập

Không phải mọi công cụ xác suất đều cần độc lập. Một số kết quả chỉ cần tính không âm, kỳ vọng hoặc xác suất của từng sự kiện.

### 4.1. Bất đẳng thức Markov

Với biến ngẫu nhiên X không âm và a > 0:

~~~text
P(X >= a) <= E[X] / a
~~~

Markov không yêu cầu độc lập giữa các biến khác. Nếu X là tổng của nhiều biến phụ thuộc, ta vẫn dùng được Markov sau khi tính hoặc chặn E[X].

### 4.2. Union bound

Với bất kỳ các sự kiện A_1, ..., A_n:

~~~text
P(A_1 or A_2 or ... or A_n) <= sum_i P(A_i)
~~~

Union bound không yêu cầu các sự kiện độc lập hay rời nhau. Vì vậy, khi có nhiều truy vấn hoặc nhiều bước có nguy cơ thất bại, ta có thể cộng các xác suất thất bại riêng để chặn xác suất có ít nhất một lỗi.

### 4.3. Tính tuyến tính của kỳ vọng

Với các biến có kỳ vọng hữu hạn:

~~~text
E[X_1 + ... + X_n] = E[X_1] + ... + E[X_n]
~~~

Đẳng thức này luôn đúng, kể cả khi các biến phụ thuộc. Đây là lý do kỹ thuật biến chỉ báo vẫn tính được kỳ vọng số sự kiện trong nhiều mô hình phụ thuộc.

### 4.4. Chebyshev và hiệp phương sai

Chebyshev cho biến X có phương sai hữu hạn:

~~~text
P(abs(X - E[X]) >= t) <= Var(X) / t^2
~~~

Chebyshev không cần độc lập. Tuy nhiên, nếu X = sum_i X_i thì phương sai phải tính đủ hiệp phương sai:

~~~text
Var(X) = sum_i Var(X_i) + 2 sum_{i<j} Cov(X_i, X_j)
~~~

Nếu bỏ các số hạng hiệp phương sai khi chúng khác 0, cận Chebyshev có thể bị tính sai.

Nếu các biến độc lập từng đôi, hiệp phương sai bằng 0 và phương sai tổng bằng tổng phương sai. Điều này giúp dùng Chebyshev, nhưng độc lập từng đôi vẫn chưa đủ để áp dụng mọi dạng Chernoff với đuôi giảm theo hàm mũ.

## 5. Các mô hình phụ thuộc thường gặp

### 5.1. Lấy mẫu không hoàn lại

Một tập có N phần tử, trong đó K phần tử mang thuộc tính cần tìm. Lấy k phần tử ngẫu nhiên không hoàn lại. Đặt X_i = 1 nếu lần lấy thứ i chọn được phần tử có thuộc tính, ngược lại bằng 0.

Mỗi lần lấy có xác suất thành công p = K/N, nhưng các X_i phụ thuộc: nếu lần đầu lấy được phần tử thành công, số phần tử thành công còn lại giảm đi.

Với i khác j:

~~~text
P(X_i = 1 and X_j = 1) = K(K-1) / (N(N-1))
Cov(X_i, X_j) = -p(1-p)/(N-1)
~~~

Hiệp phương sai âm phản ánh việc lấy một phần tử thành công làm giảm cơ hội thành công ở lần sau. Tổng số thành công có phân phối siêu bội; có các cận tập trung chuyên biệt cho mô hình này. Không nên giả vờ các lần lấy là độc lập để dùng trực tiếp mô hình nhị thức.

### 5.2. Các cửa sổ trượt chồng lấn

Giả sử X_1, ..., X_n là các quan sát độc lập. Tổng của cửa sổ bắt đầu tại i có dạng:

~~~text
W_i = X_i + X_{i+1} + ... + X_{i+k-1}
~~~

Hai cửa sổ W_i và W_{i+1} dùng chung k - 1 quan sát, nên chúng phụ thuộc dù dữ liệu gốc độc lập.

Nếu cần chặn xác suất một trong nhiều cửa sổ vượt ngưỡng, có thể tìm cận cho từng cửa sổ rồi dùng union bound. Union bound vẫn đúng dù các cửa sổ chồng lấn; chỉ cần tính đúng xác suất biên của từng cửa sổ.

### 5.3. Bậc đỉnh trong đồ thị ngẫu nhiên

Trong đồ thị ngẫu nhiên, bậc của một đỉnh là tổng các chỉ báo cạnh nối nó với những đỉnh khác. Với một đỉnh cố định trong mô hình G(n,p), các cạnh kề đỉnh đó độc lập, nên bậc có phân phối nhị thức.

Nhưng bậc của hai đỉnh u và v phụ thuộc vì cả hai cùng dùng biến chỉ báo cho cạnh (u,v). Do đó, dù có thể áp dụng Chernoff cho bậc của từng đỉnh, không thể tự động coi toàn bộ các bậc đỉnh là độc lập khi phân tích cực đại hoặc số đỉnh có bậc lớn.

## 6. Các cách xử lý khi dữ liệu phụ thuộc

Không có một cận duy nhất cho mọi cấu trúc phụ thuộc. Cần nhận diện loại phụ thuộc rồi chọn công cụ có giả định phù hợp.

### 6.1. Phụ thuộc âm

Một số biến phụ thuộc theo hướng một biến tăng thì biến khác có xu hướng giảm. Lấy mẫu không hoàn lại là ví dụ: chọn được một phần tử thành công làm giảm số phần tử thành công còn lại.

Với các biến Bernoulli có tính phụ thuộc âm theo định nghĩa phù hợp, một số dạng Chernoff vẫn có thể được chứng minh với cận gần như trường hợp độc lập. Các mô hình occupancy và lấy mẫu không hoàn lại có những định lý tập trung chuyên biệt.

Một cách phát biểu chuẩn của phụ thuộc âm là: với hai nhóm chỉ số rời nhau I và J, cùng hai hàm tăng theo từng tọa độ f và g, hiệp phương sai của f(X_I) và g(X_J) không dương, khi các kỳ vọng tồn tại.

Không được suy ra phụ thuộc âm chỉ từ việc các biến có hiệp phương sai âm từng đôi. Các định lý cần giả định cấu trúc phụ thuộc âm cụ thể, thường mạnh hơn điều kiện hiệp phương sai từng đôi không dương.

### 6.2. Martingale và bất đẳng thức Azuma-Hoeffding

Trong thuật toán thích nghi, bước tiếp theo thường phụ thuộc vào những gì đã quan sát. Có thể mô hình hóa quá trình bằng một martingale M_0, M_1, ..., M_n theo thông tin quan sát dần.

Nếu D_i = M_i - M_{i-1} thỏa:

~~~text
E[D_i | information before step i] = 0
|D_i| <= c_i
~~~

thì bất đẳng thức Azuma-Hoeffding cho:

~~~text
P(M_n - M_0 >= t) <= exp(-t^2 / (2 sum_i c_i^2))
~~~

Công cụ này phù hợp khi các bước phụ thuộc vào lịch sử nhưng độ thay đổi có điều kiện của martingale bị chặn. Cần chứng minh tính chất martingale và giới hạn từng bước; không thể chỉ gọi tên Azuma vì thuật toán có tính ngẫu nhiên.

### 6.3. Bất đẳng thức bounded differences

Đôi khi các kết quả đầu ra phụ thuộc nhau, nhưng chúng được tạo từ các đầu vào độc lập. Nếu đại lượng cần phân tích là hàm f(X_1, ..., X_n) của các đầu vào độc lập và thay đổi riêng X_i làm f thay đổi nhiều nhất c_i, bất đẳng thức McDiarmid cho:

~~~text
P(f - E[f] >= t) <= exp(-2 t^2 / sum_i c_i^2)
~~~

Điều kiện độc lập áp dụng cho các đầu vào X_i; bản thân các sự kiện được suy ra từ f không cần độc lập với nhau. Cách tiếp cận này hữu ích khi một thay đổi cục bộ trong dữ liệu chỉ ảnh hưởng giới hạn đến kết quả tổng thể.

### 6.4. Độc lập từng đôi và độc lập k-wise

Độc lập từng đôi đủ để các hiệp phương sai giữa các biến khác nhau bằng 0. Vì vậy có thể tính phương sai tổng bằng tổng phương sai và dùng Chebyshev.

Tuy nhiên, độc lập từng đôi không bảo đảm hàm sinh moment của tổng phân tích thành tích. Do đó, nó không tự động cho các cận đuôi hàm mũ của Chernoff.

Độc lập k-wise kiểm soát phân phối chung của mọi nhóm tối đa k biến. Tùy k và bài toán, có thể suy ra một số cận đuôi yếu hơn hoặc cận đủ tốt cho ứng dụng. Phải dùng định lý được chứng minh cho đúng mức độc lập đó.

## 7. Quy trình chọn cận cho dữ liệu phụ thuộc

Khi phân tích tổng S = sum_i X_i, hãy đi theo các bước:

1. Xác định chính xác nguồn ngẫu nhiên và đại lượng cần chặn.
2. Liệt kê các biến thành phần và kiểm tra chúng được tạo ra như thế nào.
3. Phân biệt độc lập đồng thời, độc lập từng đôi, phụ thuộc âm, phụ thuộc qua lịch sử và phụ thuộc do dùng chung dữ liệu.
4. Nếu chỉ cần kỳ vọng, dùng tính tuyến tính; không thêm giả định độc lập không cần thiết.
5. Nếu chỉ cần xác suất một sự kiện xảy ra, cân nhắc Markov hoặc union bound khi đủ điều kiện.
6. Nếu dùng Chebyshev, tính phương sai tổng và giữ các số hạng hiệp phương sai.
7. Nếu dùng Chernoff hoặc Hoeffding, kiểm tra điều kiện độc lập hoặc giả định thay thế được định lý nêu rõ.
8. Với quá trình thích nghi, xem có thể xây dựng martingale và chặn từng bước hay không.
9. Thử một mô hình phụ thuộc cực đoan để kiểm tra xem kết luận có hợp lý không.

## 8. Những lỗi thường gặp

- Coi các biến có cùng xác suất biên là độc lập. Cùng phân phối không kéo theo độc lập.
- Dùng Chernoff chỉ vì mỗi biến là Bernoulli. Chernoff chuẩn cho tổng Bernoulli cần độc lập hoặc cấu trúc phụ thuộc được định lý cho phép.
- Cho rằng độc lập từng đôi đủ cho cận đuôi hàm mũ. Điều này thường chỉ giúp tính phương sai tổng; nó không tự động cho phân tích MGF như trường hợp độc lập đồng thời.
- Bỏ hiệp phương sai khi tính phương sai của tổng. Các số hạng này có thể làm phương sai lớn hơn hoặc nhỏ hơn tổng phương sai riêng lẻ.
- Cho rằng mọi phụ thuộc đều làm cận tập trung yếu đi. Phụ thuộc âm có thể hỗ trợ một số cận Chernoff; cần dùng đúng định lý.
- Dùng union bound rồi nhân xác suất như thể các sự kiện độc lập. Union bound không cần độc lập; phép nhân xác suất thường cần điều kiện độc lập hoặc xác suất có điều kiện phù hợp.
- Coi các cửa sổ trượt là độc lập vì dữ liệu gốc độc lập. Các cửa sổ chồng lấn vẫn phụ thuộc.
- Áp dụng Azuma mà không xây dựng martingale. Phải kiểm tra kỳ vọng có điều kiện của từng hiệu bằng 0 và chặn độ lớn của hiệu.
- Quên phân biệt đầu vào độc lập với các đại lượng đầu ra phụ thuộc. Một hàm của các đầu vào độc lập có thể tạo ra nhiều biến đầu ra phụ thuộc; bounded differences có thể phù hợp nếu có giới hạn thay đổi từng tọa độ.

## 9. Câu hỏi tự kiểm tra

1. Vì sao các biến có cùng xác suất thành công không nhất thiết độc lập?
2. Trong chứng minh Chernoff bằng hàm sinh moment, độc lập được dùng ở bước nào?
3. Vì sao ví dụ X_1 = ... = X_n = Z làm cận Chernoff độc lập thất bại?
4. Markov và union bound cần những giả định nào, và có cần độc lập không?
5. Vì sao Chebyshev vẫn đúng khi các biến phụ thuộc nhưng phải tính hiệp phương sai?
6. Độc lập từng đôi giúp tính phương sai tổng như thế nào, và vì sao vẫn chưa đủ cho Chernoff?
7. Lấy mẫu không hoàn lại tạo ra loại phụ thuộc nào?
8. Vì sao hai cửa sổ trượt liên tiếp phụ thuộc dù các quan sát gốc độc lập?
9. Vì sao bậc của hai đỉnh trong đồ thị ngẫu nhiên có thể phụ thuộc?
10. Khi nào martingale và Azuma-Hoeffding là lựa chọn phù hợp?
11. Bounded differences yêu cầu độc lập ở các biến nào?
12. Vì sao không được kết luận phụ thuộc âm chỉ từ hiệp phương sai từng đôi không dương?

Một cận xác suất chỉ đáng tin khi các giả định trong chứng minh khớp với mô hình dữ liệu. Khi phát hiện phụ thuộc, hãy giữ lại những công cụ không cần độc lập, tính hiệp phương sai nếu cần phương sai, hoặc chuyển sang định lý dành riêng cho cấu trúc phụ thuộc như phụ thuộc âm, martingale hay bounded differences.
