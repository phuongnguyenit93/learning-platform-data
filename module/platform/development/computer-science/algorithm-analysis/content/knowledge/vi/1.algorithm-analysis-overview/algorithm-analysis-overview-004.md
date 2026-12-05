# Tài nguyên thời gian, bộ nhớ, truyền dữ liệu và số phép toán

Một thuật toán đúng vẫn có thể không dùng được trong thực tế nếu chạy quá lâu, chiếm quá nhiều bộ nhớ hoặc phải truyền một lượng dữ liệu vượt khả năng của hệ thống. Vì vậy, phân tích thuật toán không dừng ở việc chứng minh kết quả đúng. Ta còn cần xác định thuật toán tiêu thụ những tài nguyên nào, lượng tài nguyên thay đổi ra sao khi đầu vào lớn lên và mô hình tính toán nào đang được giả định.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán kết hợp ký pháp tiệm cận, phân tích vòng lặp và hệ thức truy hồi, phân tích khấu hao và xác suất, cận dưới, độ khó, tính toán song song, chi phí I/O và đo thực nghiệm. Bài học này xây dựng nền tảng để đọc và trình bày các kết quả đó: phân biệt thời gian, bộ nhớ, truyền dữ liệu và số phép toán; biết cách đếm chúng; và hiểu vì sao một thuật toán có thể tốt theo một tài nguyên nhưng tốn kém theo tài nguyên khác.

## 1. Bốn loại tài nguyên cần theo dõi

### 1.1. Thời gian tính toán

Thời gian tính toán mô tả lượng công việc mà thuật toán phải thực hiện. Trong phân tích lý thuyết, ta thường không đo trực tiếp bằng giây. Ta đếm số bước cơ bản theo một mô hình tính toán đã chọn, rồi biểu diễn số bước đó thành hàm của kích thước đầu vào.

Gọi \(T(n)\) là số bước của thuật toán trên đầu vào có kích thước \(n\). Nếu mỗi bước cơ bản được tính là một đơn vị, \(T(n)\) là số phép toán hoặc số bước trừu tượng. Trong thực tế, thời gian chạy còn phụ thuộc vào bộ xử lý, trình biên dịch, ngôn ngữ, hệ điều hành, bộ nhớ đệm, dữ liệu và tải của hệ thống.

Do đó, cần phân biệt:

- **Độ phức tạp thời gian**: hàm mô tả số bước theo kích thước đầu vào trong một mô hình.
- **Thời gian CPU**: thời gian bộ xử lý thực sự dành để thực thi chương trình.
- **Thời gian thực (wall-clock time)**: khoảng thời gian người dùng chờ từ lúc bắt đầu đến lúc kết thúc, có thể bao gồm chờ I/O, lập lịch và giao tiếp mạng.

Một thuật toán có ít phép toán nhưng thường xuyên chờ ổ đĩa hoặc mạng có thể có thời gian thực lớn. Ngược lại, một thuật toán thực hiện nhiều phép toán độc lập có thể tận dụng nhiều bộ xử lý và giảm thời gian thực.

### 1.2. Bộ nhớ

Bộ nhớ mô tả lượng không gian lưu trữ thuật toán cần trong khi chạy. Khi phân tích, hãy quan tâm đến lượng bộ nhớ tối đa được sử dụng đồng thời, không chỉ tổng số byte từng được cấp phát trong suốt chương trình.

Các thành phần thường gặp gồm:

- Dữ liệu đầu vào được giữ trong bộ nhớ.
- Cấu trúc dữ liệu phụ như mảng đánh dấu, hàng đợi, ngăn xếp, bảng băm và cây.
- Biến tạm, bộ đệm và vùng nhớ do thuật toán cấp phát.
- Ngăn xếp lời gọi hàm, gồm thông tin của các lời gọi đệ quy còn đang hoạt động.
- Dữ liệu đầu ra nếu thuật toán tạo và giữ kết quả trong bộ nhớ.

Ta thường phân biệt **tổng bộ nhớ** và **bộ nhớ phụ**. Tổng bộ nhớ tính cả vùng lưu đầu vào và đầu ra đang tồn tại. Bộ nhớ phụ (auxiliary space) chỉ tính phần bộ nhớ bổ sung mà thuật toán cần ngoài cách lưu đầu vào, và trong một số quy ước còn loại trừ vùng chứa đầu ra. Khi công bố độ phức tạp không gian, phải nói rõ đang dùng quy ước nào.

Ví dụ, thuật toán sắp xếp tại chỗ có thể chỉ cần \(O(1)\) hoặc \(O(\log n)\) bộ nhớ phụ, tùy thuật toán và cách triển khai. Một thuật toán sắp xếp trộn thông thường cần \(O(n)\) bộ nhớ phụ để lưu vùng trộn, ngoài ngăn xếp đệ quy có độ sâu \(O(\log n)\).

### 1.3. Truyền dữ liệu và I/O

Truyền dữ liệu là việc di chuyển thông tin giữa các mức lưu trữ hoặc các thành phần tính toán. Dữ liệu có thể đi từ ổ đĩa vào RAM, từ RAM vào bộ nhớ đệm CPU, giữa các máy qua mạng hoặc giữa các bộ xử lý trong một hệ thống song song.

Chi phí truyền dữ liệu có thể được đo bằng:

- Số byte hoặc bit được đọc, ghi hay gửi.
- Số lần truy cập hoặc số khối dữ liệu được chuyển.
- Số thông điệp và độ trễ giao tiếp.
- Thời gian chờ do băng thông hoặc do truy cập ngẫu nhiên.

Trong mô hình I/O theo khối, giả sử một lần truyền có thể chuyển \(B\) byte. Nếu thuật toán phải đọc tuần tự \(N\) byte, số lần truyền khối tối thiểu xấp xỉ \(\lceil N/B\rceil\). Một thuật toán đọc cùng lượng byte nhưng nhảy ngẫu nhiên qua nhiều vị trí có thể cần nhiều lần I/O hơn vì mỗi lần truy cập có thể chạm vào một khối khác nhau.

### 1.4. Số phép toán

Số phép toán là cách định lượng công việc ở mức chi tiết hơn. Ta có thể đếm số phép cộng, nhân, so sánh, gán, truy cập mảng, hoán đổi hoặc thao tác trên cấu trúc dữ liệu.

Số phép toán thường là cơ sở để suy ra độ phức tạp thời gian. Tuy nhiên, không phải mọi phép toán đều có chi phí như nhau. Một phép cộng hai số nguyên máy có thể được xem là hằng số trong mô hình word-RAM; phép cộng hai số nguyên có hàng triệu bit cần xử lý nhiều bit hơn. Một phép truy cập RAM và một lần đọc dữ liệu từ ổ đĩa cũng có chi phí rất khác nhau.

Vì vậy, khi nói “thuật toán thực hiện \(O(n)\) phép toán”, cần nêu phép toán nào được tính là cơ bản và mô hình nào đang được dùng.

## 2. Biểu diễn các tài nguyên bằng hàm

Với kích thước đầu vào \(n\), ta có thể mô tả thuật toán bằng một nhóm hàm:

| Ký hiệu | Đại lượng | Câu hỏi cần trả lời |
|---|---|---|
| \(T(n)\) | Thời gian hoặc số bước | Cần bao nhiêu bước tính toán? |
| \(S(n)\) | Không gian bộ nhớ | Cần tối đa bao nhiêu bộ nhớ đồng thời? |
| \(Q(n)\) | Số lần truyền khối I/O | Cần bao nhiêu lần chuyển dữ liệu giữa các mức lưu trữ? |
| \(C(n)\) | Lượng dữ liệu truyền | Cần đọc, ghi hoặc gửi bao nhiêu bit/byte? |
| \(W(n)\) | Tổng công việc | Tổng số phép toán của tất cả tiến trình trong thuật toán song song là bao nhiêu? |
| \(D(n)\) | Độ sâu hoặc đường găng | Chuỗi phụ thuộc dài nhất gồm bao nhiêu bước tuần tự? |

Không phải bài toán nào cũng cần tất cả các hàm trên. Với chương trình nhỏ chạy trên một máy, \(T(n)\) và \(S(n)\) có thể đã đủ để so sánh ở mức cơ bản. Với cơ sở dữ liệu, xử lý tệp lớn hoặc tính toán phân tán, \(Q(n)\), \(C(n)\) và độ trễ truyền dữ liệu có thể quyết định hiệu năng.

Ký pháp \(O\), \(\Omega\), \(\Theta\) được dùng cho từng tài nguyên. Chẳng hạn, \(T(n)=O(n\log n)\) mô tả một cận trên cho thời gian theo mô hình đã chọn; \(S(n)=O(n)\) mô tả một cận trên cho bộ nhớ. Ký hiệu Big-O tự nó không nói đó là trường hợp xấu nhất, trung bình hay kỳ vọng. Phải ghi rõ loại phân tích.

Ta thường quan tâm đến:

- **Trường hợp tốt nhất**: chi phí nhỏ nhất trong các đầu vào có cùng kích thước.
- **Trường hợp xấu nhất**: chi phí lớn nhất trong các đầu vào có cùng kích thước.
- **Trường hợp trung bình**: chi phí trung bình theo một phân phối đầu vào được xác định.
- **Chi phí kỳ vọng**: kỳ vọng theo tính ngẫu nhiên của thuật toán, của đầu vào hoặc cả hai; cần nêu biến ngẫu nhiên nào được lấy trung bình.

Phân tích khấu hao trả lời một câu hỏi khác: với một chuỗi thao tác, tổng chi phí có thể được giới hạn thế nào và chi phí trung bình trên mỗi thao tác là bao nhiêu? Kết quả khấu hao không đòi hỏi thao tác thực sự được chọn ngẫu nhiên. Không nên nhầm chi phí khấu hao với thời gian trung bình theo một phân phối xác suất.

## 3. Đếm số phép toán trong vòng lặp

Đếm phép toán bắt đầu bằng việc xác định đơn vị cơ bản. Với một vòng lặp, ta cần biết thân vòng lặp chạy bao nhiêu lần và mỗi lần thực hiện bao nhiêu thao tác.

### 3.1. Vòng lặp đơn

Xét đoạn mã giả:

~~~text
count = 0
for i = 0 to n - 1:
    count = count + 1
~~~

Thân vòng lặp chạy đúng \(n\) lần. Mỗi lần thực hiện một phép cộng và một phép gán, nên số thao tác trong thân là \(2n\). Phần khởi tạo và kiểm tra vòng lặp chỉ thêm một lượng thao tác tỷ lệ với \(n\) hoặc hằng số, tùy quy ước đếm. Tổng số bước là \(\Theta(n)\).

Nếu chỉ cần bậc tăng trưởng, ta không phải đếm chính xác từng phép so sánh và phép tăng biến đếm. Ta có thể viết \(T(n)=an+b\), với \(a,b\) là hằng số dương, rồi kết luận \(T(n)=\Theta(n)\).

### 3.2. Vòng lặp lồng nhau

Xét:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(i, j)
~~~

Với mỗi giá trị \(i\), vòng trong chạy \(n\) lần; vòng ngoài có \(n\) giá trị. Tổng số lần gọi process là \(n\cdot n=n^2\), do đó thời gian là \(\Theta(n^2)\) nếu thao tác process có chi phí hằng số.

Không phải vòng lặp lồng nhau nào cũng có \(n^2\) lần lặp. Nếu giới hạn của vòng trong phụ thuộc vào biến ngoài:

\[
\sum_{i=0}^{n-1} i=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Nếu vòng trong chạy \(n-i\) lần, tổng số lần lặp cũng là:

\[
\sum_{i=0}^{n-1}(n-i)=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Hãy tính tổng số lần thực thi thân vòng lặp, thay vì chỉ đếm số câu lệnh lặp.

### 3.3. Vòng lặp tăng theo cấp số nhân

Xét:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

Sau \(k\) lần lặp, giá trị \(i\) là \(2^k\). Vòng lặp dừng khi \(2^k\ge n\), do đó số lần lặp xấp xỉ \(\lceil\log_2 n\rceil\). Nếu thân vòng lặp có chi phí hằng số, thời gian là \(\Theta(\log n)\).

Nếu thân vòng lặp có chi phí \(O(n)\), tổng thời gian sẽ là \(O(n\log n)\). Cần nhân số lần lặp với chi phí mỗi lần, không được mặc định rằng một vòng lặp logarit luôn có tổng thời gian logarit.

### 3.4. Vòng lặp có chi phí thân thay đổi

Giả sử ở bước \(i\), thuật toán xử lý \(i\) phần tử:

~~~text
for i = 1 to n:
    process i items
~~~

Tổng công việc là:

\[
T(n)=\sum_{i=1}^{n} \Theta(i)=\Theta(n^2).
\]

Trong trường hợp tổng quát, nếu vòng lặp có \(n\) lượt và chi phí lượt thứ \(i\) là \(f(i)\), ta cần phân tích:

\[
T(n)=\sum_{i=1}^{n} f(i).
\]

Đây là cách nhìn hữu ích cho các thuật toán có dữ liệu thay đổi theo từng vòng, chẳng hạn chèn phần tử vào một mảng đã sắp xếp hoặc duyệt các danh sách kề có độ dài khác nhau.

## 4. Đếm công việc trong thuật toán đệ quy

Với thuật toán đệ quy, số phép toán thường được mô tả bằng hệ thức truy hồi. Một hệ thức truy hồi thể hiện chi phí của lời gọi hiện tại và chi phí của các lời gọi con.

Ví dụ, thuật toán chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả có thể được mô tả bởi:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d,
\]

trong đó \(cn\) là chi phí trộn và \(d\) là chi phí cơ sở. Kết quả là:

\[
T(n)=\Theta(n\log n).
\]

Ta có thể hiểu kết quả này bằng cây đệ quy. Ở mỗi mức, tổng kích thước các đoạn cần trộn là \(n\), nên chi phí mỗi mức là \(\Theta(n)\). Số mức chia đôi là \(\Theta(\log n)\). Tổng chi phí là \(\Theta(n\log n)\).

Thời gian và bộ nhớ đệ quy là hai tài nguyên khác nhau. Với ví dụ trên, các lời gọi đang hoạt động nằm trên một nhánh của cây đệ quy, nên độ sâu ngăn xếp là \(O(\log n)\). Phần mảng phụ để trộn cần \(O(n)\) ô. Vì thế, bộ nhớ phụ tổng thể là \(O(n)\), dù ngăn xếp đệ quy chỉ chiếm \(O(\log n)\).

Khi phân tích đệ quy, hãy xác định riêng:

1. Số lời gọi con và kích thước bài toán con.
2. Chi phí không đệ quy ở mỗi lời gọi.
3. Tổng số công việc trên mọi lời gọi.
4. Số lời gọi đồng thời còn nằm trên ngăn xếp.
5. Các vùng nhớ phụ được giữ lại trong lúc lời gọi con thực thi.

Tổng số lời gọi có thể lớn trong khi độ sâu ngăn xếp nhỏ. Ngược lại, đệ quy tuyến tính có thể chỉ thực hiện \(O(n)\) lời gọi nhưng giữ \(O(n)\) khung ngăn xếp cùng lúc.

## 5. Phân tích bộ nhớ theo thời điểm sử dụng

Để tính bộ nhớ, hãy xác định các vùng lưu trữ tồn tại đồng thời trong thời gian chạy. Nếu nhiều vùng được cấp phát rồi giải phóng trước khi vùng tiếp theo xuất hiện, không nhất thiết phải cộng tổng dung lượng của tất cả vùng đó để tính bộ nhớ cực đại.

### 5.1. Mảng và cấu trúc dữ liệu

Một mảng có \(n\) phần tử, mỗi phần tử dùng \(w\) bit, chiếm:

\[
S(n)=\Theta(nw)\text{ bit}.
\]

Nếu \(w\) là hằng số của mô hình, ta thường viết \(\Theta(n)\) từ máy. Một ma trận \(r\times c\) có phần tử kích thước \(w\) bit cần \(\Theta(rcw)\) bit. Một danh sách liên kết hoặc bảng băm còn cần vùng lưu con trỏ, khóa, thông tin điều khiển và có thể có dung lượng dư; phân tích thực tế nên tính các phần này nếu chúng đáng kể.

### 5.2. Bộ nhớ phụ và đầu ra

Giả sử thuật toán nhận một mảng đầu vào có \(n\) phần tử và tạo một mảng kết quả mới cũng có \(n\) phần tử. Nếu tính cả đầu vào và đầu ra, tổng bộ nhớ dữ liệu là \(\Theta(n)\). Nếu đầu vào được cung cấp sẵn và ta chỉ đo bộ nhớ phụ, mảng kết quả có thể được tính riêng là không gian đầu ra; quy ước phải được nêu rõ.

Một thuật toán biến đổi mảng tại chỗ có thể chỉ cần vài biến tạm, tức \(O(1)\) bộ nhớ phụ. Tuy nhiên, nếu thuật toán cần một ngăn xếp đệ quy sâu \(n\), bộ nhớ phụ vẫn có thể là \(O(n)\), dù không tạo mảng phụ.

### 5.3. Bộ nhớ cực đại và vòng đời đối tượng

Gọi \(M(t)\) là lượng bộ nhớ đang được giữ tại thời điểm \(t\). Bộ nhớ cực đại là:

\[
S_{\max}=\max_t M(t).
\]

Đây là đại lượng phù hợp để đánh giá nguy cơ vượt giới hạn bộ nhớ. Tổng lượng bộ nhớ đã cấp phát qua mọi thời điểm có thể lớn hơn nhiều \(S_{\max}\), đặc biệt trong chương trình tạo và giải phóng nhiều đối tượng tuần tự.

Với ngôn ngữ có bộ thu gom rác, thời điểm thu hồi bộ nhớ có thể không trùng ngay với thời điểm đối tượng hết được tham chiếu. Vì vậy, số byte thực tế của tiến trình có thể cao hơn lượng dữ liệu còn sống theo phân tích thuật toán.

## 6. Đếm truyền dữ liệu và chi phí I/O

Một thuật toán có thể thực hiện ít phép toán nhưng chạy chậm vì dữ liệu phải di chuyển nhiều. Điều này thường gặp khi dữ liệu lớn hơn RAM, khi truy cập bộ nhớ không liên tục hoặc khi các bộ xử lý phải trao đổi dữ liệu qua mạng.

### 6.1. Mô hình I/O theo khối

Giả sử hệ thống chuyển dữ liệu theo các khối \(B\) byte. Một lượt quét tuần tự qua \(N\) byte cần khoảng:

\[
Q(N)=\left\lceil\frac{N}{B}\right\rceil
\]

lần đọc khối. Nếu thuật toán đọc lại cùng một vùng nhiều lần, số lần truyền có thể tăng. Nếu các truy cập ngẫu nhiên rơi vào nhiều khối khác nhau, chi phí I/O cũng có thể cao dù tổng số byte hữu ích được sử dụng không lớn.

Một số thuật toán sắp xếp ngoài (external-memory sorting) được thiết kế để giảm số lượt đọc và ghi khối, bởi chi phí di chuyển dữ liệu giữa đĩa và RAM có thể lớn hơn chi phí so sánh trong RAM.

### 6.2. Độ trễ và băng thông

Trong giao tiếp mạng hoặc giữa các bộ xử lý, tổng thời gian truyền thường phụ thuộc vào cả số thông điệp và kích thước thông điệp. Một mô hình đơn giản cho một thông điệp có \(M\) byte là:

\[
T_{\text{message}}\approx \alpha+\beta M,
\]

trong đó \(\alpha\) biểu diễn độ trễ cố định để khởi tạo một lần truyền, còn \(\beta\) là thời gian truyền mỗi byte (nghịch đảo của băng thông hiệu dụng). Mô hình này cho thấy nhiều thông điệp nhỏ có thể tốn thời gian vì phải trả độ trễ nhiều lần, trong khi gộp dữ liệu thành ít thông điệp lớn hơn có thể giảm chi phí khởi tạo.

Đây là mô hình gần đúng. Tắc nghẽn mạng, tranh chấp tài nguyên, giao thức, kích thước gói và cấu trúc liên kết có thể làm thời gian thực tế khác đi.

### 6.3. Truy cập tuần tự và truy cập ngẫu nhiên

Đọc tuần tự tận dụng tốt tính cục bộ không gian: sau khi lấy một khối, chương trình thường sử dụng nhiều phần tử nằm gần nhau. Truy cập ngẫu nhiên có thể gây nhiều lần nạp khối và làm giảm hiệu quả bộ nhớ đệm.

Khi phân tích dữ liệu lớn, cần mô tả cả lượng dữ liệu và kiểu truy cập. Chỉ nói “đọc \(N\) phần tử” có thể chưa đủ để dự đoán số lần truyền khối.

## 7. Tài nguyên trong tính toán song song

Trong thuật toán song song, tổng số phép toán và thời gian hoàn thành không còn là cùng một đại lượng. Ta thường dùng:

- **Work \(W(n)\)**: tổng số phép toán mà tất cả bộ xử lý thực hiện.
- **Span \(D(n)\)**: số bước trên đường phụ thuộc dài nhất, tức độ dài chuỗi công việc phải thực hiện tuần tự.
- **\(P\)**: số bộ xử lý sẵn có.
- **Communication**: dữ liệu cần trao đổi giữa bộ xử lý hoặc giữa các máy.

Một cận dưới lý tưởng cho thời gian chạy song song là:

\[
T_P(n)\ge \max\left(\frac{W(n)}{P},D(n)\right).
\]

Vế \(W/P\) phản ánh giới hạn chia đều tổng công việc cho \(P\) bộ xử lý; vế \(D\) phản ánh phần phụ thuộc không thể chạy song song. Thực tế còn có chi phí lập lịch, đồng bộ, tạo tác vụ, tranh chấp bộ nhớ và truyền dữ liệu, nên thời gian thường lớn hơn cận lý tưởng.

Ví dụ, nếu một thuật toán có \(W(n)=\Theta(n^2)\) và \(D(n)=\Theta(n)\), tăng số bộ xử lý có thể giảm thời gian cho đến khi giới hạn bởi đường găng hoặc bởi chi phí giao tiếp. Nếu các bộ xử lý phải liên tục gửi dữ liệu cho nhau, băng thông và độ trễ có thể trở thành nút thắt.

Do đó, không thể đánh giá một thuật toán song song chỉ bằng số phép toán. Cần xem xét đồng thời work, span, bộ nhớ và giao tiếp.

## 8. Ví dụ tổng hợp: nhân ma trận với véc-tơ

Cho ma trận vuông \(A\) kích thước \(n\times n\), véc-tơ \(x\) có \(n\) phần tử và cần tính \(y=A x\). Thuật toán trực tiếp:

~~~text
for i = 0 to n - 1:
    sum = 0
    for j = 0 to n - 1:
        sum = sum + A[i][j] * x[j]
    y[i] = sum
~~~

Giả sử mỗi phép nhân và cộng trên một phần tử có chi phí hằng số trong mô hình từ máy.

**Thời gian và số phép toán.** Vòng lặp trong thực hiện \(n\) lần cho mỗi hàng, và có \(n\) hàng. Thuật toán thực hiện \(n^2\) phép nhân và xấp xỉ \(n^2\) phép cộng. Vì vậy:

\[
T(n)=\Theta(n^2).
\]

**Bộ nhớ.** Nếu ma trận và véc-tơ đầu vào đã được cấp phát, thuật toán chỉ cần một biến sum và các chỉ số vòng lặp để tính từng phần tử. Bộ nhớ phụ ngoài kết quả là \(O(1)\). Véc-tơ kết quả \(y\) cần \(O(n)\) phần tử. Nếu tính cả đầu vào, đầu ra và giả sử mỗi phần tử có kích thước cố định, tổng dung lượng dữ liệu là \(\Theta(n^2)\).

**Lượng dữ liệu được truy cập.** Mỗi phần tử của ma trận được đọc một lần, tức có \(n^2\) lượt đọc phần tử ma trận. Véc-tơ \(x\) được tham chiếu \(n^2\) lần theo mã giả. Nếu véc-tơ đủ nhỏ để nằm trong bộ nhớ đệm, các lần tham chiếu sau có thể không cần đọc lại từ RAM; nếu không, chi phí truyền thực tế có thể cao hơn. Kết quả có \(n\) phần tử cần được ghi.

**I/O.** Nếu ma trận được lưu theo từng hàng liên tiếp, việc duyệt \(A[i][0],\ldots,A[i][n-1]\) là tuần tự trong mỗi hàng. Với khối chứa \(B\) byte, phần đọc ma trận có cận theo lượt quét khoảng \(\Theta(n^2w/B)\) khối nếu mỗi phần tử chiếm \(w\) byte và các khối được tận dụng đầy đủ. Số khối thực tế còn phụ thuộc căn chỉnh, kích thước khối, bộ nhớ đệm và cách lưu véc-tơ.

Ví dụ này cho thấy một kết quả phân tích nên tách riêng thời gian, bộ nhớ phụ, đầu ra và truyền dữ liệu. Một con số \(O(n^2)\) duy nhất không mô tả hết hành vi của thuật toán.

## 9. Đo thực nghiệm các tài nguyên

Phân tích tiệm cận cho biết xu hướng khi kích thước đầu vào tăng lớn. Đo thực nghiệm cho biết chương trình cụ thể hoạt động thế nào trên phần cứng và dữ liệu cụ thể. Hai cách tiếp cận bổ sung cho nhau.

Khi đo, nên thực hiện có kiểm soát:

1. **Kiểm tra tính đúng đắn trước.** Chương trình nhanh nhưng trả kết quả sai không phải một lời giải hợp lệ.
2. **Chọn nhiều kích thước đầu vào.** Dùng một dãy kích thước tăng dần để quan sát tốc độ tăng, không chỉ đo một trường hợp.
3. **Tách phần cần đo.** Nếu mục tiêu là đo thuật toán, hãy phân biệt thời gian đọc tệp, phân tích cú pháp, tiền xử lý và phần tính toán.
4. **Lặp lại phép đo.** Thực hiện nhiều lần trong điều kiện tương tự; dùng trung vị hoặc thống kê phù hợp để giảm ảnh hưởng của dao động ngẫu nhiên.
5. **Kiểm soát môi trường.** Ghi nhận CPU, RAM, hệ điều hành, phiên bản trình biên dịch, cấu hình tối ưu và các tiến trình nền đáng kể.
6. **Đo đúng loại tài nguyên.** Thời gian thực, CPU, bộ nhớ cực đại, số byte đọc/ghi và số thông điệp là các chỉ số khác nhau.
7. **Báo cáo cả đầu vào.** Ghi kích thước, phân phối dữ liệu, cấu trúc dữ liệu và cách sinh dữ liệu thử nghiệm.

Nếu tăng kích thước đầu vào gấp đôi, một thuật toán tuyến tính lý tưởng có thời gian tăng gần gấp đôi, còn thuật toán bậc hai có thể tăng gần bốn lần. Đây chỉ là dấu hiệu thực nghiệm, không phải bằng chứng chứng minh độ phức tạp. Với kích thước nhỏ, chi phí khởi tạo và hằng số có thể che khuất xu hướng; với kích thước lớn, bộ nhớ đệm, phân trang hoặc giới hạn I/O có thể làm thay đổi đường cong.

Một báo cáo thực nghiệm hữu ích nên cho biết cách đo, môi trường, số lần lặp, cách tổng hợp kết quả và những yếu tố có thể ảnh hưởng. Không nên chỉ đưa ra một thời gian chạy mà không mô tả đầu vào và điều kiện đo.

## 10. Đánh đổi giữa các loại tài nguyên

Tối ưu một tài nguyên thường làm thay đổi tài nguyên khác:

- Lưu bảng tra cứu có thể tăng bộ nhớ nhưng giảm số phép tính lặp lại.
- Dùng thuật toán tại chỗ có thể giảm bộ nhớ phụ nhưng làm mã phức tạp hơn hoặc tăng số lần di chuyển phần tử.
- Nén dữ liệu giảm dung lượng lưu trữ và truyền tải, nhưng cần thêm phép toán để nén và giải nén.
- Tiền xử lý có thể tốn thời gian và bộ nhớ ban đầu nhưng giúp nhiều truy vấn sau đó trả lời nhanh hơn.
- Tăng số bộ xử lý có thể giảm thời gian tính toán nhưng tăng chi phí đồng bộ và truyền dữ liệu.

Vì vậy, “thuật toán tốt nhất” phụ thuộc vào giới hạn thực tế của bài toán. Nếu bộ nhớ rất hạn chế, ta có thể ưu tiên thuật toán ít không gian. Nếu dữ liệu nằm trên đĩa, giảm I/O có thể quan trọng hơn giảm vài phép cộng. Nếu hệ thống cần phản hồi nhanh, thời gian ở trường hợp xấu nhất hoặc độ trễ đầu cuối có thể quan trọng hơn thông lượng trung bình.

Một thuật toán được đánh giá tốt cần đáp ứng tính đúng đắn trước, sau đó mới so sánh các tài nguyên phù hợp với yêu cầu. Không nên tối ưu một con số mà bỏ qua giới hạn quan trọng nhất của hệ thống.

## 11. Các lỗi thường gặp khi phân tích tài nguyên

- **Đồng nhất số phép toán với giây thực tế.** Số bước là kết quả trong mô hình; thời gian chạy còn phụ thuộc môi trường và chi phí của từng bước.
- **Không nêu mô hình tính toán.** Một phép toán số nguyên lớn, một lần truy cập RAM và một lần đọc đĩa không có cùng chi phí.
- **Chỉ đếm số câu lệnh.** Cần tính số lần mỗi câu lệnh được thực hiện và chi phí của thân vòng lặp.
- **Nhầm tổng bộ nhớ với bộ nhớ phụ.** Hãy nêu rõ có tính đầu vào, đầu ra và ngăn xếp đệ quy hay không.
- **Cộng tất cả vùng nhớ đã cấp phát.** Bộ nhớ cực đại phụ thuộc vào các vùng tồn tại đồng thời.
- **Bỏ qua I/O.** Đọc và ghi dữ liệu lớn có thể chi phối thời gian dù số phép toán CPU không cao.
- **Đánh giá song song chỉ bằng số bộ xử lý.** Work, span, giao tiếp và đồng bộ đều ảnh hưởng đến thời gian.
- **Nhầm khấu hao với kỳ vọng xác suất.** Khấu hao giới hạn tổng chi phí của một chuỗi thao tác; kỳ vọng phụ thuộc vào một mô hình xác suất được xác định.
- **Kết luận độ phức tạp từ một lần benchmark.** Cần kết hợp phân tích lý thuyết với nhiều phép đo có kiểm soát.

## 12. Quy trình viết phần phân tích tài nguyên

Khi trình bày phân tích cho một thuật toán, có thể dùng trình tự sau:

1. Xác định kích thước đầu vào và các tham số cấu trúc cần thiết.
2. Nêu mô hình tính toán và đơn vị của phép toán cơ bản.
3. Đếm số phép toán theo vòng lặp, tổng, hệ thức truy hồi hoặc lập luận phù hợp.
4. Suy ra hàm thời gian và nói rõ trường hợp đang xét.
5. Xác định các vùng nhớ được giữ đồng thời, rồi tính bộ nhớ cực đại và bộ nhớ phụ theo quy ước đã chọn.
6. Nếu dữ liệu lớn hoặc phân tán, tính số lần I/O, lượng byte và chi phí giao tiếp.
7. Với thuật toán song song, trình bày work, span và các chi phí truyền dữ liệu.
8. Nếu có benchmark, mô tả môi trường và phương pháp đo để đối chiếu với phân tích.

Không phải bài toán nào cũng cần một phần dài cho mọi tài nguyên. Hãy tập trung vào các tài nguyên thực sự chi phối bài toán, nhưng luôn nêu giả định để người đọc biết giới hạn của kết luận.

## 13. Tự kiểm tra

**Câu 1.** Một vòng lặp chạy \(n\) lần, mỗi lần thực hiện 3 phép toán cơ bản. Độ phức tạp thời gian là bao nhiêu?

**Đáp án:** Tổng số phép toán là \(3n\), nên thời gian là \(\Theta(n)\) trong mô hình mỗi phép toán có chi phí hằng số.

**Câu 2.** Một thuật toán dùng mảng phụ \(n\) phần tử và ngăn xếp đệ quy sâu \(\log n\). Bộ nhớ phụ có bậc nào?

**Đáp án:** \(O(n+\log n)=O(n)\), vì mảng phụ chi phối.

**Câu 3.** Một chương trình đọc tuần tự \(N\) byte, mỗi khối I/O chứa \(B\) byte. Số lần đọc khối có bậc nào?

**Đáp án:** Khoảng \(\lceil N/B\rceil\), hay \(O(N/B+1)\) lần truyền khối trong mô hình I/O theo khối.

**Câu 4.** Trong thuật toán song song, vì sao tăng số bộ xử lý không thể làm thời gian nhỏ hơn span?

**Đáp án:** Các bước nằm trên đường phụ thuộc dài nhất phải được thực hiện theo thứ tự. Dù có nhiều bộ xử lý, chuỗi phụ thuộc này vẫn cần ít nhất \(D(n)\) bước.

**Câu 5.** Phân tích khấu hao có đồng nghĩa với lấy thời gian trung bình trên các đầu vào ngẫu nhiên không?

**Đáp án:** Không. Phân tích khấu hao giới hạn tổng chi phí của một chuỗi thao tác và suy ra chi phí khấu hao trên mỗi thao tác. Nó không cần giả định phân phối xác suất cho đầu vào.

**Câu 6.** Vì sao một thuật toán có \(O(n)\) phép toán vẫn có thể chạy chậm khi dữ liệu lớn?

**Đáp án:** Mỗi phép toán có thể không có chi phí hằng số trong mô hình thực tế; thuật toán còn có thể bị giới hạn bởi bộ nhớ, I/O, truy cập ngẫu nhiên hoặc giao tiếp mạng.

---

Khi đánh giá thuật toán, hãy xác định rõ đang đo thời gian, bộ nhớ, số phép toán hay truyền dữ liệu. Đếm đúng theo mô hình, phân biệt các vùng nhớ và các lượt di chuyển dữ liệu, rồi biểu diễn kết quả bằng các hàm tiệm cận. Cách làm này tạo cơ sở để so sánh thuật toán, giải thích kết quả đo và lựa chọn giải pháp phù hợp với quy mô cũng như giới hạn của hệ thống.
