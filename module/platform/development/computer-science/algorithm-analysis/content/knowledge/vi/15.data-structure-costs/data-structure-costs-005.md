# Thời gian kỳ vọng của bảng băm khác với bảo đảm xấu nhất

Bảng băm thường được mô tả là có thời gian tra cứu, chèn và xóa \(O(1)\). Cách nói ngắn gọn này chỉ đúng khi nêu rõ mô hình phân tích. Với các giả định phù hợp về hàm băm, hệ số tải và cách phân bố khóa, số thao tác trung bình hoặc kỳ vọng cho mỗi lần truy cập có thể là hằng số. Nhưng một bảng băm thông thường vẫn có thể gặp trường hợp mọi khóa rơi vào cùng một vị trí hoặc cùng một chuỗi va chạm; khi đó một thao tác riêng lẻ có thể tốn thời gian tuyến tính theo số khóa.

Vì vậy cần phân biệt **thời gian kỳ vọng** với **bảo đảm trường hợp xấu nhất**. Kỳ vọng là một kết luận xác suất dựa trên nguồn ngẫu nhiên hoặc mô hình phân bố đã nêu. Bảo đảm xấu nhất phải đúng cho mọi đầu vào và mọi trạng thái được phép trong mô hình. Hai loại kết luận trả lời hai câu hỏi khác nhau và không thể thay thế cho nhau.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học tập trung vào cách đọc và chứng minh các tuyên bố hiệu năng của bảng băm. Sau bài học, người học có thể:

- Phân biệt trung bình theo dữ liệu với kỳ vọng theo hàm băm ngẫu nhiên.
- Giải thích vai trò của hệ số tải và giả định phân bố đều.
- Phân tích thời gian kỳ vọng và xấu nhất của chaining và open addressing.
- Hiểu vì sao va chạm có thể làm một thao tác tốn \(O(n)\).
- Dùng băm phổ dụng hoặc ngẫu nhiên hóa để có bảo đảm kỳ vọng phù hợp.
- Phân biệt kỳ vọng của một thao tác, tổng kỳ vọng của nhiều thao tác và chi phí khấu hao khi mở rộng bảng.
- Chọn cấu trúc dữ liệu khi cần hiệu năng trung bình tốt hoặc bảo đảm xấu nhất rõ ràng.

## 1. Mô hình bảng băm

Bảng băm lưu các cặp khóa–giá trị. Một hàm băm ánh xạ khóa vào một vị trí hoặc bucket trong bảng:

\[
h:U\rightarrow\{0,1,\ldots,m-1\}
\]

Trong đó:

- \(U\) là miền khóa có thể có.
- \(m\) là số bucket hoặc số ô của bảng.
- \(n\) là số khóa hiện đang được lưu.
- \(h(x)\) là vị trí được tính cho khóa \(x\).

Nếu hai khóa khác nhau có cùng vị trí băm, chúng tạo ra một **va chạm** (collision). Vì miền khóa thường lớn hơn số vị trí của bảng, va chạm không thể luôn tránh được nếu số khóa có thể vượt số vị trí.

Một đại lượng quan trọng là **hệ số tải**:

\[
\alpha=\frac{n}{m}
\]

Hệ số tải mô tả mật độ khóa so với dung lượng bảng. Với chaining, \(\alpha\) cũng là số khóa trung bình trên mỗi bucket. Với open addressing, \(\alpha\) là phần ô đã bị chiếm và luôn nhỏ hơn 1 nếu vẫn còn chỗ trống để chèn.

Hệ số tải thấp thường giúp giảm va chạm hoặc số lần dò. Hệ số tải cao có thể làm chuỗi dài hơn hoặc khiến việc tìm ô trống khó hơn. Tuy nhiên, chỉ biết \(\alpha\) chưa đủ để suy ra thời gian của từng thao tác; cách các khóa phân bố giữa các bucket hoặc các vị trí dò cũng quan trọng.

## 2. Hai cách hiểu khác nhau về thời gian kỳ vọng

Khi nói thời gian kỳ vọng của bảng băm là \(O(1)\), cần hỏi kỳ vọng được lấy theo yếu tố ngẫu nhiên nào.

### 2.1. Kỳ vọng theo phân bố đầu vào

Một hàm băm cố định được dùng, nhưng khóa đầu vào được giả sử sinh theo một phân bố xác suất. Nếu các khóa có xu hướng phân bố đều trên các bucket, số va chạm kỳ vọng có thể thấp.

Kết luận này phụ thuộc vào phân bố dữ liệu. Nếu đầu vào thực tế có cấu trúc khác, chẳng hạn nhiều khóa có cùng phần dư theo hàm băm, thời gian có thể xấu hơn dự kiến.

### 2.2. Kỳ vọng theo lựa chọn hàm băm

Một tập khóa được cố định trước, sau đó thuật toán chọn ngẫu nhiên một hàm băm từ một họ hàm băm. Ta lấy kỳ vọng theo lựa chọn hàm băm.

Nếu họ hàm băm có tính chất phù hợp, xác suất hai khóa bất kỳ va chạm được giới hạn. Khi đó có thể chứng minh số khóa kỳ vọng trong bucket của một khóa truy vấn là nhỏ, kể cả khi tập khóa được chọn có chủ ý trước khi hàm băm được lấy ngẫu nhiên.

Đây là cách xây dựng bảo đảm xác suất mạnh hơn so với việc chỉ giả định dữ liệu đầu vào ngẫu nhiên.

### 2.3. Kỳ vọng không phải bảo đảm cho từng lần chạy

Giả sử số phép kiểm tra khóa của một thao tác là biến ngẫu nhiên \(X\), và:

\[
\mathbb{E}[X]\leq c
\]

với \(c\) là hằng số. Điều này nói rằng giá trị trung bình theo mô hình xác suất bị chặn bởi \(c\). Nó không nói mọi lần chạy đều dùng không quá \(c\) phép kiểm tra.

Một số lần chạy có thể tốn nhiều hơn đáng kể, miễn là xác suất của chúng đủ nhỏ để kỳ vọng vẫn bị chặn. Muốn có giới hạn cho xác suất vượt một ngưỡng hoặc một bảo đảm cho từng thao tác, cần chứng minh thêm, chẳng hạn dùng bất đẳng thức xác suất hoặc cấu trúc dữ liệu có cận xấu nhất.

## 3. Chaining: xử lý va chạm bằng danh sách trong bucket

Trong phương pháp chaining, mỗi bucket chứa một tập các khóa có cùng giá trị băm, thường được tổ chức thành danh sách liên kết hoặc một cấu trúc nhỏ khác.

Khi tra cứu khóa \(x\):

1. Tính \(h(x)\) để xác định bucket.
2. Duyệt các mục trong bucket đó.
3. So sánh khóa thực tế để tìm đúng mục hoặc kết luận không tồn tại.

Mã giả:

~~~text
Find(x):
    b = h(x)
    for entry in bucket[b]:
        if entry.key == x:
            return entry.value
    return NOT_FOUND
~~~

Nếu mọi khóa rơi vào các bucket tương đối cân bằng, danh sách cần duyệt thường ngắn. Nhưng nếu nhiều khóa cùng vào một bucket, thao tác phải duyệt gần như toàn bộ danh sách.

### 3.1. Số khóa trung bình trong bucket

Nếu \(n\) khóa được phân bố đều trên \(m\) bucket, số khóa trung bình trong mỗi bucket là:

\[
\frac{n}{m}=\alpha
\]

Giả sử hàm băm phân bố đều và độc lập theo mô hình đơn giản. Với một khóa truy vấn không có trong bảng, số mục phải kiểm tra trong bucket được chọn có kỳ vọng xấp xỉ \(\alpha\). Cộng thêm chi phí tính hàm băm và truy cập bucket, thời gian kỳ vọng là:

\[
\mathbb{E}[T_{\text{unsuccessful}}]=O(1+\alpha)
\]

Với tra cứu thành công, nếu vị trí của khóa trong danh sách không bị thiên lệch theo cách bất lợi, số mục phải kiểm tra cũng có cận \(O(1+\alpha)\). Hệ số cụ thể phụ thuộc quy ước chèn ở đầu hay cuối danh sách, thứ tự truy cập và cách chọn khóa truy vấn.

Nếu duy trì \(\alpha\leq c\) với \(c\) là hằng số, thời gian kỳ vọng cho tra cứu là \(O(1)\).

### 3.2. Trường hợp xấu nhất của chaining

Giả sử \(n\) khóa đều có cùng giá trị băm. Khi đó một bucket chứa cả \(n\) khóa:

\[
\text{length of longest chain}=n
\]

Một lần tìm kiếm không thành công phải kiểm tra cả danh sách; tìm kiếm thành công có thể phải kiểm tra đến mục cuối. Do đó:

\[
T_{\text{lookup,worst}}(n)=\Theta(n)
\]

Chèn một khóa mới vào đầu danh sách có thể là \(O(1)\), nhưng nếu thao tác phải kiểm tra khóa trùng trước khi chèn, việc tìm khóa có thể tốn \(O(n)\). Xóa cũng cần tìm đúng mục trước khi gỡ bỏ.

Điểm quan trọng: chaining xử lý được va chạm về mặt tính đúng đắn, nhưng không loại bỏ khả năng một bucket trở nên rất dài.

## 4. Phân tích xác suất cho chaining

Ta có thể mô hình hóa số khóa va chạm với một khóa truy vấn bằng biến ngẫu nhiên.

Giả sử có \(n\) khóa được lưu và một khóa truy vấn \(x\) không nằm trong bảng. Với mỗi khóa lưu \(y_i\), đặt:

\[
X_i=
\begin{cases}
1,&h(y_i)=h(x)\\
0,&h(y_i)\neq h(x)
\end{cases}
\]

Số khóa nằm trong bucket của \(x\) là:

\[
X=\sum_{i=1}^{n}X_i
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[X_i]
\]

Nếu xác suất va chạm của mỗi cặp khóa là \(1/m\), ta có:

\[
\mathbb{E}[X]=\frac{n}{m}=\alpha
\]

Kết quả này không yêu cầu các biến \(X_i\) độc lập; tính tuyến tính của kỳ vọng vẫn đúng. Đây là một lý do quan trọng khiến phân tích kỳ vọng thường đơn giản hơn việc tính phân bố đầy đủ.

Số phép so sánh trong tra cứu không thành công tỷ lệ với \(X\), nên kỳ vọng là \(O(1+\alpha)\). Với \(\alpha=O(1)\), ta thu được thời gian kỳ vọng hằng số.

### 4.1. Điều gì đã được giả định?

Kết quả trên dựa trên xác suất va chạm của các cặp khóa. Nếu dùng một hàm băm cố định và khóa được chọn có chủ ý, xác suất không còn là \(1/m\) theo mô hình này. Nếu chọn ngẫu nhiên hàm băm từ một họ có xác suất va chạm cặp được giới hạn, ta có thể lấy kỳ vọng theo lựa chọn hàm băm.

Không nên bỏ qua nguồn ngẫu nhiên trong lời giải. Một chứng minh phải nói rõ:

- Khóa được xem là ngẫu nhiên hay cố định?
- Hàm băm là cố định hay được chọn ngẫu nhiên?
- Xác suất được lấy theo phân bố nào?
- Hệ số tải có bị chặn hay không?

## 5. Open addressing: tìm vị trí trống bằng dãy dò

Trong open addressing, tất cả mục dữ liệu được lưu trực tiếp trong mảng bảng băm. Khi vị trí ban đầu bị chiếm, thuật toán thử các vị trí khác theo một dãy dò:

\[
h(x,0),h(x,1),\ldots
\]

Các chiến lược thường gặp:

- **Linear probing:** lần lượt kiểm tra các ô kế tiếp theo một bước cố định.
- **Quadratic probing:** bước dò tăng theo một hàm bậc hai.
- **Double hashing:** dùng hàm băm thứ hai để xác định bước nhảy.

Mã giả tìm kiếm:

~~~text
Find(x):
    for i = 0 to m - 1:
        p = probe(x, i)
        if table[p] is EMPTY:
            return NOT_FOUND
        if table[p].key == x:
            return table[p].value
    return NOT_FOUND
~~~

Trong bảng không có xóa hoặc đã xử lý dấu xóa đúng cách, gặp một ô trống có thể cho phép kết luận khóa chưa từng được chèn trên dãy dò. Với xóa, thường cần trạng thái TOMBSTONE để không làm đứt đường dò của các khóa được chèn sau va chạm.

### 5.1. Hệ số tải trong open addressing

Với open addressing, số ô trống giảm khi \(\alpha\) tiến gần 1. Một lần chèn phải tìm được ô trống; khi bảng gần đầy, dãy dò có thể dài.

Trong mô hình băm đều lý tưởng, số lần dò kỳ vọng của một lần tìm kiếm không thành công hoặc chèn có cận:

\[
\mathbb{E}[P_{\text{unsuccessful}}]\leq\frac{1}{1-\alpha}
\]

Với tìm kiếm thành công, một cận thường dùng trong mô hình uniform hashing là:

\[
\mathbb{E}[P_{\text{successful}}]
\leq
\frac{1}{\alpha}\ln\left(\frac{1}{1-\alpha}\right)
\]

Các công thức này dựa trên mô hình dò đều lý tưởng và giả định bảng chưa đầy, không phải công thức bảo đảm cho mọi cách dò hoặc mọi chuỗi khóa. Chúng cho thấy khi \(\alpha\) tiến gần 1, số lần dò kỳ vọng tăng nhanh.

Ví dụ:

| Hệ số tải \(\alpha\) | Cận kỳ vọng tìm không thành công \(1/(1-\alpha)\) |
|---:|---:|
| 0,25 | khoảng 1,33 |
| 0,50 | 2 |
| 0,75 | 4 |
| 0,90 | 10 |
| 0,95 | 20 |

Đây là cận theo mô hình uniform hashing, dùng để minh họa ảnh hưởng của tải bảng; không phải số phép dò đo được trong mọi triển khai.

### 5.2. Trường hợp xấu nhất của open addressing

Nếu các vị trí trong dãy dò bị chiếm trước hoặc dãy dò đi qua gần như mọi ô, một thao tác có thể kiểm tra đến \(m\) ô:

\[
T_{\text{lookup,worst}}=O(m)
\]

Khi \(m=\Theta(n)\), đây là \(O(n)\). Nếu bảng đầy, một lần chèn có thể kiểm tra toàn bộ bảng rồi thất bại vì không còn chỗ.

Với linear probing, các cụm ô đã chiếm liên tiếp (primary clustering) có thể làm dãy dò dài hơn. Vì vậy, phân tích kỳ vọng cho uniform hashing không tự động áp dụng nguyên vẹn cho linear probing.

## 6. Thời gian kỳ vọng và trường hợp xấu nhất không mâu thuẫn

Giả sử một bảng băm có 1.000 khóa. Với một hàm băm tốt và tập khóa thông thường, phần lớn bucket có thể chứa rất ít khóa; phần lớn thao tác chỉ kiểm tra một vài mục.

Nhưng tồn tại một tập khóa khác khiến cả 1.000 khóa cùng rơi vào một bucket. Khi đó, một thao tác tìm kiếm có thể phải kiểm tra 1.000 mục. Cả hai tình huống đều phù hợp với cùng một cấu trúc dữ liệu và cùng số khóa.

Kết luận kỳ vọng nói rằng tình huống dài thường ít xảy ra theo mô hình xác suất. Kết luận xấu nhất nói rằng nếu tình huống đó xảy ra, chi phí tối đa có thể lớn đến đâu.

| Câu hỏi | Thời gian kỳ vọng | Trường hợp xấu nhất |
|---|---|---|
| Đang lấy trung bình theo gì? | Theo phân bố đầu vào hoặc lựa chọn ngẫu nhiên hàm băm | Không lấy trung bình |
| Có cho phép thao tác chậm không? | Có, nếu xác suất và chi phí vẫn cho kỳ vọng đã chứng minh | Có, nhưng phải có cận tối đa |
| Chaining | \(O(1+\alpha)\) dưới giả định phân bố phù hợp | \(O(n)\) |
| Open addressing | Có thể \(O(1)\) khi tải bị chặn dưới 1 và mô hình dò phù hợp | \(O(m)\) lần dò |
| Có phải mọi lần chạy đều hằng số? | Không | Không |

Vì vậy, phát biểu chính xác thường là: “tra cứu có thời gian kỳ vọng \(O(1)\) khi hệ số tải được giữ dưới một hằng số và hàm băm thỏa giả định phân bố đã nêu; trường hợp xấu nhất của một thao tác là \(O(n)\).”

## 7. Băm phổ dụng

Một cách xây dựng bảo đảm kỳ vọng cho chaining là chọn hàm băm ngẫu nhiên từ một họ hàm băm phổ dụng (universal hashing).

Một họ \(\mathcal{H}\) được gọi là phổ dụng theo định nghĩa cơ bản nếu với mọi hai khóa khác nhau \(x\neq y\):

\[
\Pr_{h\sim\mathcal{H}}[h(x)=h(y)]\leq\frac{1}{m}
\]

Xác suất được lấy theo lựa chọn ngẫu nhiên hàm \(h\) từ họ. Tính chất này giới hạn xác suất va chạm của từng cặp khóa.

Với một tập \(n\) khóa cố định, số khóa kỳ vọng va chạm với khóa truy vấn bị chặn bởi:

\[
\mathbb{E}[X]\leq\frac{n}{m}=\alpha
\]

Do đó, tra cứu chaining có thời gian kỳ vọng \(O(1+\alpha)\) theo lựa chọn hàm băm. Nếu duy trì \(\alpha=O(1)\), kỳ vọng là \(O(1)\).

### 7.1. Băm phổ dụng bảo đảm điều gì?

- Tập khóa có thể được cố định trước khi chọn hàm băm.
- Kỳ vọng được lấy theo lựa chọn ngẫu nhiên hàm băm.
- Xác suất va chạm của từng cặp bị giới hạn.
- Có thể suy ra cận kỳ vọng cho số mục trong bucket của khóa truy vấn.

### 7.2. Băm phổ dụng không bảo đảm điều gì?

- Không bảo đảm mọi hàm được chọn đều phân bố hoàn hảo.
- Không loại bỏ hoàn toàn khả năng có chuỗi dài.
- Không biến cận kỳ vọng thành cận xấu nhất cho từng lần chạy.
- Không tự động chống mọi kiểu đối thủ thích nghi quan sát kết quả băm rồi chọn khóa tiếp theo.

Vì vậy, cần phân biệt bảo đảm xác suất của họ hàm với bảo đảm xác định của cấu trúc dữ liệu.

## 8. Đầu vào đối kháng và hàm băm cố định

Nếu hàm băm là công khai và cố định, người tạo dữ liệu có thể cố ý chọn nhiều khóa có cùng giá trị băm. Khi đó, bảng chaining có thể suy biến thành một danh sách dài; open addressing có thể phải dò qua một vùng lớn.

Đây không chỉ là vấn đề lý thuyết. Nếu chương trình xử lý dữ liệu do người dùng hoặc hệ thống bên ngoài cung cấp, dữ liệu có cấu trúc đối kháng có thể làm thời gian chạy tăng mạnh.

Một số biện pháp giảm rủi ro:

- Chọn hàm băm có khóa bí mật hoặc hạt giống ngẫu nhiên theo tiến trình.
- Dùng họ hàm băm có bảo đảm xác suất phù hợp.
- Giới hạn kích thước đầu vào hoặc số khóa trong bảng.
- Theo dõi hệ số tải và chiều dài chuỗi hoặc số lần dò.
- Chuyển bucket quá dài sang cấu trúc có cận tốt hơn nếu thư viện hỗ trợ.
- Dùng cây cân bằng khi yêu cầu cận xấu nhất logarit quan trọng hơn hệ số trung bình.

Hàm băm có khóa có thể làm khó việc tạo trước một tập va chạm có chủ ý, nhưng không phải là chứng minh rằng mọi lần tra cứu đều \(O(1)\). Nếu cần bảo đảm xấu nhất rõ ràng, phải chọn cấu trúc có bảo đảm đó hoặc nêu giới hạn vận hành phù hợp.

## 9. Tăng kích thước bảng và chi phí khấu hao

Khi số khóa tăng, bảng băm động thường mở rộng dung lượng khi hệ số tải vượt ngưỡng. Một lần mở rộng có thể:

1. Cấp phát một mảng bucket hoặc ô mới lớn hơn.
2. Tính lại vị trí cho các khóa hiện tại.
3. Chuyển các mục sang bảng mới.
4. Giải phóng bảng cũ.

Nếu có \(n\) khóa, một lần tái băm có thể tốn \(O(n)\). Vì vậy, một thao tác chèn riêng lẻ có thể tốn tuyến tính.

Nếu dung lượng tăng theo cấp số nhân, chẳng hạn gấp đôi mỗi lần, tổng số mục được chuyển qua nhiều lần mở rộng đến \(n\) lần chèn là:

\[
1+2+4+\cdots+2^k=O(n)
\]

Do đó, tổng chi phí mở rộng qua \(n\) lần chèn là \(O(n)\), và chi phí mở rộng khấu hao cho mỗi lần chèn là \(O(1)\).

Đây là **phân tích khấu hao**, khác với kỳ vọng xác suất:

- Kỳ vọng phụ thuộc vào một biến ngẫu nhiên, chẳng hạn lựa chọn hàm băm hoặc phân bố khóa.
- Khấu hao phân bổ tổng chi phí của một chuỗi thao tác cho mỗi thao tác, ngay cả khi chuỗi không có ngẫu nhiên.

Một lần chèn gây tái băm vẫn có thể tốn \(O(n)\), dù chi phí chèn khấu hao là \(O(1)\). Không nên diễn đạt chi phí khấu hao như một bảo đảm thời gian xấu nhất \(O(1)\) cho từng lần chèn.

## 10. Tách ba loại bảo đảm khi phân tích bảng băm

Khi báo cáo thời gian của bảng băm, nên tách:

1. **Chi phí tra cứu kỳ vọng:** số phép so sánh hoặc lần dò trung bình theo mô hình xác suất.
2. **Chi phí xấu nhất của một thao tác:** số bước tối đa khi các khóa va chạm hoặc bảng gần đầy.
3. **Chi phí khấu hao của cập nhật:** tổng chi phí qua một chuỗi chèn hoặc mở rộng chia cho số thao tác.

Ví dụ, với một bảng chaining có hàm băm phổ dụng và hệ số tải bị chặn:

- Tra cứu có kỳ vọng \(O(1)\) theo lựa chọn hàm băm.
- Một lần tra cứu riêng lẻ vẫn có thể là \(O(n)\) trong trường hợp xấu nhất.
- Nếu cấu trúc bucket là danh sách và chèn vào đầu không cần kiểm tra trùng, thao tác chèn sau khi tính vị trí có thể \(O(1)\); nếu cần tìm khóa trùng trước khi chèn thì phải tính thêm tra cứu.

Với bảng băm động:

- Chèn thường có chi phí kỳ vọng hoặc khấu hao nhỏ.
- Một lần mở rộng có thể tốn \(O(n)\).
- Hai loại phân tích này có thể cùng đúng vì chúng nói về những đại lượng khác nhau.

## 11. So sánh với cấu trúc có bảo đảm xấu nhất

Nếu ứng dụng yêu cầu thời gian tra cứu có cận xấu nhất logarit, cây tìm kiếm cân bằng là lựa chọn phổ biến:

\[
T_{\text{lookup,worst}}(n)=O(\log n)
\]

Một cây AVL hoặc cây đỏ–đen duy trì chiều cao \(O(\log n)\) sau các thao tác cập nhật. Đổi lại, mỗi lần tra cứu cần đi qua một đường từ gốc xuống lá, và mỗi nút thường có chi phí cấp phát cùng truy cập bộ nhớ riêng.

So sánh khái quát:

| Cấu trúc | Tra cứu kỳ vọng hoặc điển hình | Tra cứu xấu nhất | Hỗ trợ thứ tự |
|---|---|---|---|
| Bảng băm | \(O(1)\) kỳ vọng dưới giả định phù hợp | \(O(n)\) | Không |
| Cây cân bằng | \(O(\log n)\) | \(O(\log n)\) | Có |
| Mảng trực tiếp theo miền nhỏ | \(O(1)\) | \(O(1)\) | Theo chỉ số |
| Danh sách chưa sắp xếp | \(O(n)\) | \(O(n)\) | Không |

Mảng trực tiếp có cận hằng số khi khóa là chỉ số trong một miền nhỏ đã cấp phát được. Nhưng nếu miền khóa rất lớn và thưa, bộ nhớ cần thiết có thể không chấp nhận được.

Không có lựa chọn tốt nhất cho mọi ứng dụng. Nếu tải lớn, tra cứu chính xác và hiệu năng trung bình quan trọng, bảng băm thường phù hợp. Nếu cần thứ tự hoặc cận xấu nhất, cây cân bằng có thể phù hợp hơn.

## 12. Ví dụ phân tích cụ thể

Giả sử có \(n=12\,000\) khóa và \(m=16\,000\) bucket. Hệ số tải là:

\[
\alpha=\frac{12\,000}{16\,000}=0.75
\]

Với chaining và giả định phân bố đều:

\[
\mathbb{E}[\text{chain length}]=0.75
\]

Một tra cứu không thành công kiểm tra số khóa kỳ vọng cùng bucket, nên phần duyệt danh sách có kỳ vọng hằng số. Một tra cứu thành công cũng có cận kỳ vọng \(O(1+\alpha)=O(1)\).

Nhưng nếu mọi khóa va chạm vào cùng một bucket, danh sách dài 12.000 mục. Tra cứu khóa ở cuối hoặc không tồn tại có thể cần khoảng 12.000 phép so sánh. Cận xấu nhất là \(O(n)\).

Với open addressing ở cùng hệ số tải, bảng còn 25% ô trống. Theo mô hình uniform hashing, số lần dò kỳ vọng cho tìm kiếm không thành công bị chặn bởi:

\[
\frac{1}{1-0.75}=4
\]

Con số 4 là cận kỳ vọng theo mô hình lý tưởng, không phải giới hạn tối đa. Một dãy dò cụ thể vẫn có thể dài hơn nhiều và trường hợp xấu nhất có thể kiểm tra đến \(m\) ô.

Ví dụ cho thấy cùng hệ số tải có thể giúp dự báo chi phí kỳ vọng, nhưng không đủ để suy ra cận tối đa.

## 13. Đo thực nghiệm và cách đọc kết quả

Đo thời gian trên dữ liệu ngẫu nhiên có thể cho thấy bảng băm hoạt động tốt trong phân bố được thử. Nhưng kết quả đó không chứng minh cận xấu nhất.

Một thử nghiệm có ích nên có nhiều nhóm dữ liệu:

- Khóa phân bố đều theo miền.
- Khóa có mẫu lặp hoặc có cấu trúc.
- Khóa được chọn để tạo nhiều va chạm với một hàm băm cố định.
- Bảng ở hệ số tải thấp, trung bình và cao.
- Chuỗi thao tác dài có nhiều lần mở rộng.

Nên đo riêng:

- Thời gian tra cứu thành công và không thành công.
- Số phép so sánh hoặc số lần dò trên mỗi thao tác.
- Độ dài chuỗi lớn nhất và phân bố độ dài chuỗi.
- Hệ số tải tại thời điểm đo.
- Thời gian chèn thông thường và thời gian chèn gây tái băm.
- Phân vị thời gian như trung vị, phân vị 95 và 99, cùng giá trị lớn nhất.
- Thời gian tổng cho một chuỗi thao tác và số lượng khóa.

Trung bình đo được có thể che khuất một số thao tác rất chậm. Phân vị cao và giá trị lớn nhất giúp phát hiện đuôi phân bố. Tuy nhiên, đo thực nghiệm vẫn chỉ quan sát các trường hợp đã thử; chứng minh toán học mới xác lập cận theo mô hình.

## 14. Quy trình phân tích thời gian bảng băm

Khi gặp tuyên bố một thao tác bảng băm là \(O(1)\), hãy kiểm tra:

1. Cấu trúc dùng chaining hay open addressing?
2. Số khóa \(n\), số bucket hoặc ô \(m\), và hệ số tải \(\alpha\) là bao nhiêu?
3. Nguồn ngẫu nhiên là phân bố khóa, lựa chọn hàm băm hay cả hai?
4. Giả định nào được dùng: uniform hashing, simple uniform hashing hay universal hashing?
5. Cận được nói đến là kỳ vọng, trung bình theo đầu vào, khấu hao hay xấu nhất?
6. Chi phí băm và so sánh khóa có được giả sử là \(O(1)\) không?
7. Có tính chi phí mở rộng và tái băm không?
8. Đầu vào có thể được chọn đối kháng sau khi biết hàm băm không?
9. Hệ số tải có được giữ dưới một hằng số hay bảng có thể gần đầy?
10. Ứng dụng có yêu cầu giới hạn thời gian cho từng thao tác hay chỉ quan tâm tổng thời gian kỳ vọng?

Sau khi trả lời, hãy viết kết luận có đủ điều kiện. Ví dụ:

> Với chaining, nếu hàm băm được chọn từ một họ phổ dụng, tập khóa được cố định trước khi chọn hàm, và hệ số tải \(\alpha=O(1)\), thời gian tra cứu kỳ vọng là \(O(1)\). Trường hợp xấu nhất của một lần tra cứu vẫn là \(O(n)\).

Phát biểu này rõ ràng hơn câu “bảng băm tra cứu \(O(1)\)” vì nó nêu mô hình xác suất và giới hạn xấu nhất.

## 15. Những lỗi thường gặp

- **Đồng nhất kỳ vọng với bảo đảm từng lần chạy.** Kỳ vọng hằng số không loại trừ một thao tác tuyến tính.
- **Không nêu nguồn ngẫu nhiên.** Phải nói kỳ vọng theo dữ liệu hay theo lựa chọn hàm băm.
- **Bỏ qua hệ số tải.** Nếu \(\alpha\) tăng theo \(n\), cận \(O(1+\alpha)\) không còn là hằng số.
- **Giả định mọi hàm băm đều phân bố đều.** Hàm băm cố định có thể gặp tập khóa gây va chạm hàng loạt.
- **Áp dụng công thức uniform hashing cho mọi cách dò.** Linear probing có hiện tượng gom cụm và cần phân tích riêng.
- **Nói cây tìm kiếm luôn logarit.** Chỉ cây có bảo đảm cân bằng mới có cận logarit xấu nhất.
- **Nhầm khấu hao với kỳ vọng.** Khấu hao phân tích tổng chuỗi thao tác; kỳ vọng lấy trung bình theo xác suất.
- **Bỏ qua chi phí tái băm.** Một lần mở rộng có thể tốn tuyến tính dù chi phí khấu hao nhỏ.
- **Bỏ qua độ dài khóa.** Băm hoặc so sánh chuỗi dài có thể không phải \(O(1)\).
- **Dùng dữ liệu ngẫu nhiên để kết luận xấu nhất.** Thử nghiệm không thay thế chứng minh.
- **Không xem xét đối thủ thích nghi.** Một mô hình băm ngẫu nhiên phù hợp với đầu vào cố định có thể không đủ cho dữ liệu được chọn sau khi quan sát hệ thống.

## 16. Bài tập tự luyện

**Bài 1.** Một bảng chaining có \(n\) khóa và \(m\) bucket. Giả sử các khóa được phân bố đều. Hãy biểu diễn số khóa trung bình trên mỗi bucket theo hệ số tải và nêu cận thời gian kỳ vọng cho một lần tìm kiếm không thành công.

**Gợi ý đáp án:** Hệ số tải là \(\alpha=n/m\). Số khóa trung bình trong bucket là \(\alpha\). Cộng chi phí tính hàm băm và truy cập bucket, thời gian kỳ vọng là \(O(1+\alpha)\). Nếu \(\alpha=O(1)\), cận là \(O(1)\).

**Bài 2.** Vì sao bảng chaining vẫn có thời gian tìm kiếm xấu nhất \(\Theta(n)\), dù thời gian kỳ vọng là \(O(1)\)?

**Gợi ý đáp án:** Nếu mọi khóa có cùng giá trị băm, một bucket chứa \(n\) khóa. Tìm khóa ở cuối hoặc tìm một khóa không tồn tại phải duyệt danh sách dài \(n\) mục. Phân tích kỳ vọng không loại bỏ trường hợp này.

**Bài 3.** Với open addressing và mô hình uniform hashing, hệ số tải là \(\alpha=0.8\). Dùng cận \(1/(1-\alpha)\) để ước lượng số lần dò kỳ vọng tối đa cho tìm kiếm không thành công. Vì sao không được xem kết quả là số lần dò tối đa tuyệt đối?

**Gợi ý đáp án:** Cận kỳ vọng là \(1/(1-0.8)=5\). Đây là kỳ vọng trong mô hình uniform hashing; một lần dò cụ thể có thể cần nhiều hơn 5 ô, và trường hợp xấu nhất có thể kiểm tra đến toàn bộ bảng.

**Bài 4.** Một bảng băm động tăng gấp đôi dung lượng khi đầy. Một lần chèn làm bảng tái băm có thể tốn \(O(n)\). Vì sao vẫn có thể nói chi phí chèn khấu hao là \(O(1)\)?

**Gợi ý đáp án:** Qua \(n\) lần chèn, các lần tái băm chuyển tổng cộng \(O(n)\) mục vì dung lượng tăng theo cấp số nhân. Phân bổ tổng chi phí này cho \(n\) lần chèn cho chi phí khấu hao \(O(1)\) mỗi lần. Điều đó không làm lần chèn gây tái băm trở thành \(O(1)\) trong trường hợp riêng lẻ.

## Kết luận

Bảng băm thường có hiệu năng kỳ vọng tốt khi hệ số tải được kiểm soát và hàm băm phân bố khóa phù hợp. Với chaining, số khóa kỳ vọng trong bucket tỷ lệ với \(\alpha=n/m\); với open addressing, số lần dò kỳ vọng tăng nhanh khi bảng gần đầy. Tuy nhiên, va chạm có thể khiến một bucket hoặc một dãy dò dài tuyến tính, nên một thao tác riêng lẻ vẫn có cận xấu nhất \(O(n)\). Khi phân tích hoặc lựa chọn cấu trúc, cần nêu rõ nguồn ngẫu nhiên, giả định băm, hệ số tải và loại bảo đảm đang sử dụng. Nếu ứng dụng cần cận xấu nhất cho từng thao tác, hãy cân nhắc cấu trúc như cây tìm kiếm cân bằng thay vì dựa vào kỳ vọng của bảng băm.
