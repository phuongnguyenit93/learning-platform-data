# Chi phí cấp phát, sao chép, băm và so sánh đối tượng

Khi phân tích thuật toán, ta thường bắt đầu bằng mô hình RAM: truy cập một ô nhớ, gán một từ máy hoặc so sánh hai số nguyên có kích thước cố định được xem là thao tác hằng số. Giả định này rất hữu ích, nhưng có thể che khuất chi phí đáng kể trong chương trình hướng đối tượng và các cấu trúc dữ liệu hiện đại. Tạo một đối tượng có thể cần cấp phát bộ nhớ và khởi tạo nhiều trường; sao chép một giá trị có thể phải duyệt cả cấu trúc; băm một chuỗi có thể cần đọc mọi ký tự; so sánh hai đối tượng có thể phải đi qua nhiều cấp dữ liệu.

Bài học này thuộc chương **Mô hình tính chi phí** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó, xử lý song song, chi phí vào/ra và đo thực nghiệm. Để mô hình hóa chính xác các thuật toán sử dụng đối tượng, ta cần đếm cả cấp phát, sao chép, băm, so sánh và cách những thao tác này tương tác với cấu trúc dữ liệu.

## 1. Vì sao chi phí đối tượng cần được phân tích riêng?

Xét đoạn mã giả:

~~~text
for moi_phan_tu trong danh_sach:
    if phan_tu == muc_tieu:
        return phan_tu
~~~

Nếu mỗi phần tử là một số nguyên máy, phép so sánh thường có chi phí \(O(1)\). Nhưng nếu mỗi phần tử là một chuỗi dài, một danh sách lồng nhau hoặc một đối tượng có phép so sánh tùy chỉnh, chi phí của một lần so sánh có thể phụ thuộc vào kích thước của đối tượng.

Tương tự, một câu lệnh gán có thể chỉ sao chép một tham chiếu, nhưng một thao tác tạo bản sao có thể sao chép toàn bộ phần tử của một vùng chứa. Một lệnh thêm phần tử có thể chỉ ghi một tham chiếu vào vùng nhớ đã cấp phát, nhưng đôi khi phải cấp vùng mới và di chuyển nhiều phần tử khi dung lượng hiện tại đã hết.

Do đó, không nên mặc định mọi thao tác trông giống một dòng mã đều có cùng chi phí. Hãy phân biệt:

- **Số lần thao tác:** thuật toán gọi cấp phát, sao chép, băm hoặc so sánh bao nhiêu lần.
- **Chi phí mỗi lần:** một thao tác xử lý một từ máy hay một cấu trúc có \(k\) phần tử hoặc \(L\) ký tự.
- **Chi phí phụ của môi trường:** bộ cấp phát, bộ thu gom rác, bộ nhớ đệm, đồng bộ hoặc cấp phát lại vùng chứa.

Nếu có \(q(n)\) lần gọi một thao tác và mỗi lần tốn \(C(n)\), một mô hình đơn giản cho tổng chi phí là \(q(n)C(n)\). Trong trường hợp chi phí từng lần khác nhau, cần tính tổng theo các lần gọi thay vì nhân một giá trị trung bình thiếu căn cứ.

## 2. Cấp phát bộ nhớ và khởi tạo đối tượng

### 2.1. Cấp phát một đối tượng có kích thước cố định

Trong mô hình đơn giản, cấp phát một khối có kích thước cố định có thể được xem là \(O(1)\) trung bình hoặc theo giả định của bộ cấp phát. Tuy nhiên, đây là mô hình hóa một thao tác của bộ cấp phát, không phải định luật rằng mọi lần cấp phát trong mọi môi trường đều có thời gian như nhau.

Khi tạo một đối tượng, chương trình có thể cần:

1. Tìm một vùng nhớ đủ lớn hoặc yêu cầu vùng nhớ từ hệ thống.
2. Ghi thông tin quản lý như kích thước, loại đối tượng hoặc metadata của bộ cấp phát.
3. Khởi tạo các trường theo giá trị mặc định.
4. Cập nhật cấu trúc quản lý vùng nhớ hoặc thông tin của bộ thu gom rác.

Nếu đối tượng có \(k\) trường và mỗi trường cần được khởi tạo, phần khởi tạo có thể tốn \(O(k)\). Nếu đối tượng chứa một mảng có \(n\) phần tử và tất cả phần tử phải được đặt về giá trị mặc định, chi phí khởi tạo có thể là \(\Theta(n)\), ngay cả khi thao tác xin một vùng nhớ có chi phí gần hằng số.

Vì vậy, cần phân biệt chi phí xin khối nhớ với chi phí khởi tạo nội dung của khối đó.

### 2.2. Cấp phát vùng chứa có kích thước biến đổi

Một vùng chứa như mảng, vector hoặc danh sách động có thể cần bộ nhớ phụ thuộc vào số phần tử. Nếu tạo một vùng chứa gồm \(n\) ô và khởi tạo toàn bộ \(n\) ô, chi phí thời gian có thể là \(\Theta(n)\), bộ nhớ là \(\Theta(n)\).

Ví dụ:

~~~text
tao_mang(n):
    A = cap_phat(n_o_nho)
    for i = 0 to n - 1:
        A[i] = gia_tri_mac_dinh
    return A
~~~

Lệnh cấp phát có thể được mô hình hóa riêng, nhưng vòng lặp khởi tạo chắc chắn thực hiện \(n\) lần ghi. Tổng thời gian vì thế là \(\Theta(n)\), còn dung lượng mảng là \(\Theta(n)\).

Một số môi trường cung cấp cấp phát vùng nhớ chưa khởi tạo hoặc cấp phát ảo theo trang. Khi đó, chi phí xuất hiện ở thời điểm khác nhau: lần xin vùng nhớ ban đầu có thể nhanh, còn lần đầu chạm vào từng trang mới phát sinh công việc của hệ điều hành. Phân tích cần phù hợp với thao tác thực tế mà chương trình thực hiện.

### 2.3. Cấp phát lặp lại trong vòng lặp

Tạo nhiều đối tượng nhỏ trong một vòng lặp có thể làm tăng đáng kể số lần gọi bộ cấp phát:

~~~text
ket_qua = rong
for i = 1 to n:
    doi_tuong = tao_doi_tuong(i)
    them(ket_qua, doi_tuong)
~~~

Nếu mỗi đối tượng có kích thước cố định và mỗi lần cấp phát được xem là chi phí hằng số, tổng phần tạo đối tượng là \(O(n)\). Nếu hàm tạo còn sao chép một chuỗi dài \(L_i\), tổng chi phí tạo có thể là:

\[
O\left(n+\sum_{i=1}^{n}L_i\right).
\]

Khi \(L_i=L\) cho mọi đối tượng, biểu thức trở thành \(O(nL)\). Chỉ đếm số vòng lặp sẽ bỏ qua phần công việc sao chép dữ liệu.

### 2.4. Thu gom rác và thời điểm trả bộ nhớ

Trong ngôn ngữ có bộ thu gom rác, chương trình thường không tự giải phóng từng đối tượng ngay khi không còn dùng. Bộ thu gom có thể chạy định kỳ, quét các vùng nhớ hoặc di chuyển đối tượng. Chi phí này có thể xuất hiện thành những khoảng dừng không nằm ngay tại câu lệnh tạo đối tượng.

Trong ngôn ngữ quản lý bộ nhớ thủ công hoặc dùng quyền sở hữu, giải phóng cũng có thể có chi phí. Hủy một đối tượng có nhiều đối tượng con, đóng tài nguyên hoặc gọi hàm hủy lồng nhau có thể tốn thời gian tỉ lệ với số tài nguyên được giải phóng.

Khi phân tích thuật toán ở mức trừu tượng, có thể tách số đối tượng được tạo và lượng bộ nhớ tối đa còn sống. Khi phân tích hiệu năng ứng dụng, nên đo thêm thời gian cấp phát, thu gom, số lần thu gom, dung lượng heap và độ trễ đỉnh.

## 3. Mảng động và chi phí khấu hao của cấp phát lại

Mảng động thường lưu các phần tử trong một vùng nhớ liên tục có sức chứa lớn hơn hoặc bằng số phần tử hiện có. Khi vùng chứa đầy, nó cấp vùng lớn hơn rồi sao chép các phần tử cũ.

### 3.1. Chi phí của một lần thêm

Giả sử mảng hiện có \(n\) phần tử và sức chứa đúng bằng \(n\). Khi thêm phần tử mới, hệ thống phải:

1. Cấp vùng nhớ mới có sức chứa lớn hơn.
2. Sao chép \(n\) phần tử cũ.
3. Ghi phần tử mới.
4. Thu hồi hoặc bỏ vùng cũ.

Lần thêm này có thể tốn \(\Theta(n)\). Những lần thêm khi vẫn còn chỗ thường chỉ ghi phần tử mới, có chi phí \(O(1)\).

Vì vậy, nói một lần thêm phần tử luôn là \(O(1)\) là không chính xác nếu đang hỏi cận xấu nhất của một thao tác riêng lẻ.

### 3.2. Tổng chi phí của một chuỗi thêm phần tử

Giả sử sức chứa tăng gấp đôi mỗi khi đầy. Bắt đầu với sức chứa 1. Khi thêm \(n\) phần tử, số lần sao chép xảy ra ở các thời điểm có sức chứa cũ 1, 2, 4, 8, ... nhỏ hơn \(n\).

Tổng số phần tử được sao chép bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^r < 2^{r+1}=O(n).
\]

Ngoài các lần sao chép, mỗi lần thêm còn ghi một phần tử mới, tổng cộng \(n\) lần. Do đó tổng chi phí của \(n\) lần thêm là \(O(n)\), và chi phí khấu hao trung bình mỗi lần thêm là \(O(1)\).

Đây là một ví dụ về **phân tích khấu hao**: một thao tác riêng lẻ có thể đắt, nhưng tổng chi phí của cả chuỗi thao tác bị chặn tuyến tính.

### 3.3. Các cách tăng sức chứa khác nhau

Nếu mỗi lần đầy chỉ tăng sức chứa thêm một ô, thêm \(n\) phần tử có thể phải sao chép:

\[
1+2+\cdots+(n-1)=\Theta(n^2)
\]

phần tử. Trong trường hợp đó, chi phí khấu hao mỗi lần thêm là \(\Theta(n)\), không còn hằng số.

Với chiến lược tăng theo một tỉ lệ cố định lớn hơn 1, tổng kích thước các lần sao chép tạo thành cấp số nhân và có tổng \(O(n)\). Hệ số tăng ảnh hưởng đến lượng bộ nhớ dư và số lần cấp phát, nhưng vẫn cho chi phí khấu hao hằng số trên một lần thêm trong mô hình chuẩn.

### 3.4. Ví dụ cài đặt và cách diễn giải

~~~text
them(A, x):
    neu A.so_phan_tu == A.suc_chua:
        B = cap_phat(suc_chua_moi)
        sao_chep(A, B)
        A = B
    A[A.so_phan_tu] = x
    A.so_phan_tu = A.so_phan_tu + 1
~~~

Phần sao chép vùng chứa có chi phí phụ thuộc số phần tử hiện có. Khi phân tích một chuỗi thao tác, phải cộng cả các lần sao chép hiếm gặp. Khi đánh giá một lần gọi riêng lẻ, phải nêu rõ trường hợp thường hay trường hợp xấu nhất.

## 4. Chi phí sao chép dữ liệu

### 4.1. Sao chép một từ máy hoặc một tham chiếu

Gán một số nguyên máy hoặc sao chép một tham chiếu thường được xem là \(O(1)\):

~~~text
y = x
doi_tuong_b = doi_tuong_a
~~~

Trong dòng thứ hai, nếu doi_tuong_a là tham chiếu đến đối tượng, chương trình thường chỉ sao chép giá trị tham chiếu. Hai biến có thể cùng trỏ đến một đối tượng. Nội dung đối tượng không nhất thiết được sao chép.

Đây là điểm quan trọng trong các ngôn ngữ quản lý đối tượng: phép gán tham chiếu, sao chép nông và sao chép sâu là ba hành động khác nhau.

### 4.2. Sao chép nông

Sao chép nông (shallow copy) tạo một vùng chứa mới nhưng các phần tử bên trong thường vẫn là các tham chiếu đến đối tượng cũ.

Nếu vùng chứa có \(n\) phần tử, tạo bản sao nông thường cần đọc và ghi \(n\) tham chiếu, nên thời gian là \(\Theta(n)\), bộ nhớ mới cho vùng chứa cũng là \(\Theta(n)\). Các đối tượng được tham chiếu không bị nhân bản.

Ví dụ về ý nghĩa:

~~~text
A = [doi_tuong_1, doi_tuong_2, doi_tuong_3]
B = sao_chep_nong(A)
~~~

Sau thao tác, A và B là hai vùng chứa khác nhau, nhưng phần tử tương ứng có thể trỏ đến cùng các đối tượng. Thay đổi cấu trúc của B không nhất thiết thay đổi cấu trúc A; thay đổi một đối tượng dùng chung có thể được quan sát qua cả hai vùng chứa.

### 4.3. Sao chép sâu

Sao chép sâu (deep copy) tạo bản sao đệ quy của các đối tượng con theo quy tắc của thư viện hoặc kiểu dữ liệu. Chi phí phụ thuộc vào tổng số đối tượng và liên kết cần duyệt, không chỉ số phần tử ở lớp ngoài.

Nếu cấu trúc là cây có \(V\) nút và mỗi nút được sao chép một lần, thời gian và bộ nhớ mới thường là \(O(V)\). Nếu cấu trúc là đồ thị có \(V\) đối tượng và \(E\) liên kết, một phép sao chép sâu đúng cách có thể cần \(O(V+E)\).

Đồ thị có thể chứa chu trình hoặc nhiều tham chiếu cùng trỏ đến một đối tượng. Thuật toán sao chép sâu cần bảng ánh xạ từ đối tượng cũ sang bản sao đã tạo để:

- Không lặp vô hạn khi gặp chu trình.
- Bảo toàn quan hệ chia sẻ, nếu ngữ nghĩa sao chép yêu cầu.
- Tránh tạo nhiều bản sao khác nhau của cùng một đối tượng gốc.

Ví dụ, khi sao chép một danh sách liên kết vòng, nếu không đánh dấu đối tượng đã gặp, thủ tục đệ quy có thể quay lại nút đầu và tiếp tục sao chép mãi.

### 4.4. Sao chép chuỗi và phép nối

Chuỗi thường là dữ liệu bất biến trong nhiều ngôn ngữ. Phép gán tham chiếu đến chuỗi có thể là \(O(1)\), nhưng tạo chuỗi mới từ hai chuỗi có độ dài \(n\) và \(m\) thường cần sao chép nội dung, có chi phí \(\Theta(n+m)\).

Nếu nối lặp từng ký tự vào một chuỗi bất biến:

~~~text
ket_qua = ""
for ky_tu in dau_vao:
    ket_qua = ket_qua + ky_tu
~~~

Ở lần lặp thứ \(i\), chuỗi hiện tại có độ dài khoảng \(i\), nên có thể phải sao chép \(i\) ký tự. Tổng công việc:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Một bộ dựng chuỗi (string builder) hoặc vùng đệm có thể giảm chi phí bằng cách thêm vào bộ đệm và chỉ tạo chuỗi cuối cùng một lần. Nếu bộ đệm tăng sức chứa theo cấp số nhân, tổng chi phí thêm có thể là \(O(n)\) theo phân tích khấu hao.

### 4.5. Góc nhìn và lát cắt dữ liệu

Một số thư viện cho phép tạo view hoặc slice không sao chép dữ liệu. Tạo một view có thể chỉ cần lưu tham chiếu, vị trí bắt đầu và độ dài, nên chi phí tạo là \(O(1)\). Nhưng view có thể giữ cho toàn bộ vùng dữ liệu gốc còn sống, làm tăng bộ nhớ giữ lại.

Ngược lại, tạo một slice độc lập có thể cần sao chép \(k\) phần tử, tốn \(\Theta(k)\) thời gian và bộ nhớ. Vì vậy, cần kiểm tra ngữ nghĩa của API: trả về view, bản sao nông hay bản sao sâu.

### 4.6. Di chuyển quyền sở hữu và copy-on-write

Một số ngôn ngữ hỗ trợ move semantics hoặc chuyển quyền sở hữu. Khi đó, thay vì sao chép toàn bộ nội dung, chương trình chuyển quyền sử dụng một vùng nhớ và cập nhật một số metadata; chi phí có thể là \(O(1)\) với cấu trúc phù hợp. Điều này phụ thuộc kiểu dữ liệu và quy tắc của ngôn ngữ.

Một số thư viện dùng copy-on-write: nhiều tham chiếu chia sẻ cùng dữ liệu cho đến khi một bên cần sửa. Việc tạo tham chiếu chia sẻ có thể rẻ, nhưng lần sửa đầu tiên có thể phải sao chép toàn bộ vùng dữ liệu. Chi phí vì thế được trì hoãn đến thời điểm ghi.

Không nên suy luận chi phí chỉ từ tên thao tác gán, lát cắt hoặc sao chép. Cần xem hợp đồng của kiểu dữ liệu và thư viện đang sử dụng.

## 5. Chi phí băm đối tượng

Hàm băm ánh xạ một khóa thành giá trị số nguyên trong một miền hữu hạn. Bảng băm dùng giá trị này để chọn vị trí hoặc nhóm chứa khóa. Độ phức tạp của thao tác bảng băm phụ thuộc vào cả chi phí tính hàm băm và chi phí xử lý va chạm.

### 5.1. Băm khóa kích thước cố định

Nếu khóa là số nguyên máy hoặc một giá trị cố định kích thước một từ, hàm băm có thể được xem là \(O(1)\) trong mô hình RAM. Đây là giả định thường dùng khi nói thao tác tra cứu bảng băm có thời gian kỳ vọng hằng số.

Tuy nhiên, với khóa có kích thước biến đổi, tính hàm băm có thể cần đọc toàn bộ khóa. Không thể mặc định hàm băm chuỗi dài là \(O(1)\) nếu chưa có cơ chế lưu trước kết quả băm hoặc một giả định khác.

### 5.2. Băm chuỗi

Với chuỗi dài \(L\), một hàm băm thông thường phải đọc các ký tự hoặc byte để kết hợp chúng thành giá trị băm. Chi phí tính băm từ đầu thường là \(O(L)\).

Nếu bảng băm lưu khóa chuỗi và mỗi lần tra cứu đều phải tính lại hash, một thao tác tra cứu có thể tốn \(O(L)\) cho phần băm, cộng với chi phí dò ô và so sánh khóa khi có va chạm.

Nếu đối tượng bất biến và kết quả hash được lưu đệm sau lần tính đầu tiên, những lần sau có thể dùng hash đã lưu với chi phí gần \(O(1)\) để lấy giá trị. Nhưng việc tính lần đầu vẫn có chi phí theo chiều dài chuỗi; bộ nhớ lưu hash và chính sách cache cũng là một phần của thiết kế.

### 5.3. Băm đối tượng tổng hợp

Một đối tượng có thể gồm nhiều trường: số nguyên, chuỗi, tuple hoặc các đối tượng con. Hàm băm tổng hợp thường kết hợp hash của các trường.

Nếu đối tượng có \(k\) trường kích thước cố định, chi phí có thể là \(O(k)\). Nếu các trường chứa chuỗi có độ dài \(L_1,\ldots,L_k\), chi phí băm lần đầu có thể là:

\[
O\left(k+\sum_{i=1}^{k}L_i\right).
\]

Nếu trường là cấu trúc lồng nhau, phải tính tổng kích thước phần dữ liệu thực sự được duyệt. Một đối tượng có vài trường cấp ngoài vẫn có thể tốn nhiều thời gian để băm nếu một trường chứa cây hoặc danh sách lớn.

### 5.4. Băm và va chạm

Hai khóa khác nhau có thể có cùng giá trị hash. Đây gọi là va chạm. Bảng băm phải giải quyết va chạm bằng chaining, open addressing hoặc một chiến lược khác.

Trong mô hình bảng băm thông thường với hàm băm phân bố đủ tốt và hệ số tải được kiểm soát, tra cứu, thêm và xóa thường có thời gian kỳ vọng \(O(1)\) đối với số mục đã lưu. Nhưng cận xấu nhất của một thao tác có thể là \(O(n)\), chẳng hạn khi nhiều khóa rơi vào cùng một nhóm hoặc một chuỗi dò trở nên dài.

Đối với khóa có chi phí hash và equality không hằng số, phải cộng các chi phí này. Ví dụ, tra cứu một chuỗi có thể tốn \(O(L)\) để băm và thêm chi phí so sánh các chuỗi được kiểm tra khi va chạm.

### 5.5. Hệ số tải và mở rộng bảng

Hệ số tải thường được định nghĩa là:

\[
\alpha=\frac{\text{số khóa đang lưu}}{\text{số ô hoặc số bucket}}.
\]

Khi hệ số tải tăng, số va chạm hoặc độ dài chuỗi dò thường tăng. Nhiều triển khai mở rộng bảng khi hệ số tải vượt một ngưỡng, tạo bảng mới và phân bố lại các khóa.

Một lần mở rộng có thể phải băm lại hoặc chèn lại \(n\) khóa, tốn \(O(n)\). Nếu bảng tăng kích thước theo cấp số nhân, chi phí mở rộng của một chuỗi thao tác có thể được phân tích khấu hao; tổng chi phí chèn \(n\) khóa thường là \(O(n)\) trong mô hình băm kỳ vọng, nên chi phí khấu hao mỗi lần chèn là \(O(1)\).

Đây là hai tầng chi phí riêng:

- Một lần chèn riêng lẻ có thể tốn \(O(n)\) khi bảng mở rộng.
- Một chuỗi chèn có thể có chi phí kỳ vọng khấu hao \(O(1)\) mỗi lần nếu giả định về hàm băm và chiến lược mở rộng được đáp ứng.

### 5.6. Khóa có thể thay đổi sau khi chèn

Khóa trong bảng băm phải giữ ổn định theo những trường tham gia vào phép băm và phép so sánh. Nếu một đối tượng được chèn vào bảng rồi thay đổi trường làm thay đổi hash, nó có thể vẫn nằm ở bucket cũ trong khi tra cứu tìm bucket mới. Kết quả là khóa có thể không tìm thấy hoặc cấu trúc bảng hoạt động sai so với hợp đồng.

Vì vậy, khóa thường nên là giá trị bất biến hoặc không bị sửa trong thời gian nằm trong bảng. Nếu cần thay đổi khóa, cách an toàn là xóa khỏi bảng rồi chèn lại sau khi cập nhật.

## 6. Chi phí so sánh đối tượng

### 6.1. So sánh giá trị kích thước cố định

So sánh hai số nguyên máy hoặc hai giá trị có kích thước cố định thường được xem là \(O(1)\). Đây là giả định hợp lý trong mô hình RAM theo từ máy.

Khi dữ liệu có kích thước biến đổi, chi phí so sánh có thể phụ thuộc vào số phần tử phải kiểm tra trước khi phát hiện khác biệt hoặc xác nhận bằng nhau.

### 6.2. So sánh chuỗi

So sánh từ điển hai chuỗi thường đọc ký tự theo thứ tự cho đến khi:

- Gặp cặp ký tự khác nhau.
- Một chuỗi kết thúc.
- Hoặc đã kiểm tra hết cả hai chuỗi và kết luận bằng nhau.

Gọi \(L\) là độ dài phần tiền tố chung được kiểm tra. Chi phí là \(O(L+1)\) cho trường hợp phát hiện khác biệt ở ký tự kế tiếp; nếu hai chuỗi bằng nhau và có độ dài \(L\), chi phí là \(\Theta(L)\).

Trong trường hợp xấu nhất, so sánh hai chuỗi có độ dài tối đa \(n\) cần \(O(n)\). Vì vậy, thuật toán sắp xếp \(n\) chuỗi không thể luôn được mô tả chỉ bằng \(O(n\log n)\) nếu chi phí mỗi lần so sánh phụ thuộc vào độ dài chuỗi. Một cận tổng quát có thể là \(O(n\log n\cdot L)\) nếu mọi so sánh đều có thể đọc \(L\) ký tự.

### 6.3. So sánh tuple, danh sách và cấu trúc lồng nhau

So sánh từ điển một tuple thường so sánh trường đầu tiên, rồi trường tiếp theo nếu hai trường trước bằng nhau. Nếu các trường có chi phí khác nhau, tổng chi phí phụ thuộc vào số trường được kiểm tra và chi phí từng phép so sánh.

So sánh hai danh sách có thể cần duyệt đến phần tử đầu tiên khác nhau hoặc hết danh sách. Nếu hai danh sách dài \(n\) và bằng nhau, chi phí là \(\Theta(n)\). Với cây hoặc cấu trúc lồng nhau, so sánh cấu trúc có thể duyệt một phần lớn hoặc toàn bộ cây.

Một phép so sánh tùy chỉnh do lập trình viên định nghĩa có thể gọi cơ sở dữ liệu, chuẩn hóa chuỗi hoặc tính một giá trị phức tạp. Khi đó, cần phân tích thân phép so sánh như một thuật toán độc lập.

### 6.4. So sánh định danh và so sánh giá trị

So sánh định danh (identity) kiểm tra hai tham chiếu có trỏ đến cùng một đối tượng hay không. Trong nhiều mô hình, thao tác này có chi phí \(O(1)\).

So sánh giá trị (equality) kiểm tra nội dung có bằng nhau không. Với hai đối tượng phức tạp, thao tác có thể cần duyệt các trường hoặc phần tử. Hai đối tượng riêng biệt có thể bằng nhau về giá trị nhưng không cùng định danh.

Ví dụ, hai danh sách độc lập chứa cùng dãy số có thể bằng nhau theo giá trị, nhưng không phải cùng một đối tượng. Phân tích thuật toán cần biết chương trình đang sử dụng loại so sánh nào.

## 7. Hợp đồng giữa hàm băm và phép so sánh bằng

Khi dùng đối tượng làm khóa trong bảng băm, hàm băm và phép so sánh bằng phải tuân theo một hợp đồng nhất quán. Quy tắc cơ bản là:

\[
a=b\quad\Longrightarrow\quad hash(a)=hash(b).
\]

Hai đối tượng được xem là bằng nhau phải có cùng hash. Chiều ngược lại không bắt buộc: hai đối tượng có cùng hash vẫn có thể khác nhau, vì miền hash hữu hạn trong khi tập khóa có thể rất lớn.

Hợp đồng này giúp bảng băm dùng hash để tìm nhóm ứng viên, rồi dùng phép so sánh bằng để xác nhận khóa. Hash không chứng minh hai khóa bằng nhau.

Nếu lớp định nghĩa phép bằng nhưng không định nghĩa hash tương thích, hai đối tượng bằng nhau có thể được đặt vào các bucket khác nhau và tra cứu thất bại. Nếu hash phụ thuộc vào trường có thể thay đổi, khóa có thể trở nên không truy cập được sau khi sửa.

Một lớp khóa phù hợp thường có các đặc điểm:

- Các trường tham gia equality và hash được xác định rõ.
- Hash của hai giá trị bằng nhau luôn giống nhau.
- Những trường đó không thay đổi khi đối tượng đang được dùng làm khóa.
- Phép so sánh bằng có ngữ nghĩa ổn định, phản xạ, đối xứng và bắc cầu theo hợp đồng của kiểu dữ liệu.

## 8. Kết hợp chi phí đối tượng với thuật toán

### 8.1. Tìm kiếm tuyến tính trên các chuỗi

Giả sử có \(n\) chuỗi, mỗi chuỗi dài tối đa \(L\), và cần tìm chuỗi bằng với khóa \(x\). Thuật toán có thể kiểm tra tối đa \(n\) phần tử. Nếu mỗi phép so sánh tốn \(O(L)\), thời gian xấu nhất là:

\[
O(nL).
\]

Nếu các chuỗi thường khác nhau ngay ở ký tự đầu, thời gian thực tế có thể thấp hơn, nhưng cận xấu nhất vẫn cần xét các chuỗi có tiền tố chung dài.

### 8.2. Sắp xếp các đối tượng

Một thuật toán sắp xếp dựa trên so sánh thường thực hiện \(O(n\log n)\) phép so sánh. Nếu chi phí một phép so sánh là \(C(n)\), phần chi phí so sánh có thể được mô hình hóa là:

\[
O(n\log n\cdot C(n)).
\]

Nếu mỗi so sánh chuỗi dài tối đa \(L\), một cận đơn giản là \(O(nL\log n)\). Ngoài ra, thuật toán có thể di chuyển hoặc sao chép đối tượng. Nếu mỗi lần di chuyển là một tham chiếu \(O(1)\), phần này có thể thấp; nếu mỗi lần sao chép sâu cả cấu trúc \(S\) phần tử, cần cộng thêm chi phí tương ứng.

Một kỹ thuật thường dùng là tính khóa sắp xếp một lần cho mỗi đối tượng, rồi sắp xếp theo khóa đã tính. Nếu việc tính khóa tốn \(O(L)\), tổng tiền xử lý là \(O(nL)\); các phép so sánh sau đó có thể rẻ hơn nếu khóa có kích thước cố định hoặc được chuẩn hóa. Cách này hữu ích khi phép so sánh trực tiếp lặp lại nhiều công việc đắt tiền.

### 8.3. Dùng bảng băm với khóa chuỗi

Giả sử cần đếm tần suất \(n\) chuỗi, mỗi chuỗi dài tối đa \(L\). Với bảng băm có phân bố tốt, mỗi lần chèn hoặc tra cứu có số va chạm kỳ vọng hằng số. Tuy nhiên, tính hash cho một chuỗi chưa được cache có thể tốn \(O(L)\). Vì vậy tổng chi phí kỳ vọng cho \(n\) chuỗi có thể là \(O(nL)\), cộng chi phí xử lý va chạm và so sánh khóa.

Nếu các chuỗi rất dài và hash được tính lại nhiều lần, cache hash hoặc chuẩn hóa khóa có thể giảm công việc lặp lại. Nhưng cache cần bộ nhớ và chỉ có lợi khi chi phí tái sử dụng lớn hơn chi phí lưu, tra cứu và quản lý cache.

### 8.4. Tạo bản sao trong vòng lặp

Xét việc sao chép toàn bộ danh sách trong mỗi bước:

~~~text
ket_qua = rong
for i = 1 to n:
    tam = sao_chep_toan_bo(ket_qua)
    them(tam, phan_tu_moi(i))
    ket_qua = tam
~~~

Ở bước \(i\), danh sách có thể chứa \(i-1\) phần tử, nên số phần tử được sao chép qua tất cả bước là:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2).
\]

Nếu chỉ cần thêm phần tử, một danh sách có khả năng mở rộng hoặc một builder phù hợp có thể giảm tổng chi phí xuống \(O(n)\) theo mô hình khấu hao. Ví dụ này cho thấy sao chép một cấu trúc nhỏ ở mỗi bước có thể tạo ra tổng chi phí bậc hai.

## 9. Bộ nhớ, tham chiếu và tính cục bộ

Chi phí thời gian không phải yếu tố duy nhất. Một đối tượng thường có phần dữ liệu và phần metadata. Ngoài ra còn có chi phí cho tham chiếu, căn chỉnh bộ nhớ, vùng nhớ trống và cấu trúc quản lý của bộ cấp phát.

Một cấu trúc chứa \(n\) đối tượng nhỏ có thể dùng nhiều bộ nhớ hơn tổng kích thước trường dữ liệu, vì mỗi đối tượng có overhead riêng. Nếu thay bằng mảng các bản ghi liên tục hoặc cấu trúc dữ liệu phẳng, có thể giảm số lần cấp phát và tăng tính cục bộ.

**Tính cục bộ không gian** nghĩa là dữ liệu được truy cập gần nhau trong bộ nhớ. Khi các phần tử nằm liên tục, bộ nhớ đệm có thể nạp nhiều phần tử trong một lần. Khi thuật toán phải theo nhiều con trỏ đến các đối tượng rải rác, nó có thể gây nhiều lần cache miss và truy cập bộ nhớ chậm.

Trong mô hình RAM cơ bản, cả hai cách truy cập có thể đều được tính \(O(1)\) cho một lần đọc. Nhưng thời gian thực tế có thể khác nhau đáng kể. Vì vậy:

- Phân tích tiệm cận giúp hiểu số thao tác và xu hướng theo kích thước.
- Mô hình bộ nhớ chi tiết giúp hiểu cache, locality và truy cập con trỏ.
- Đo thực nghiệm cho biết mức ảnh hưởng trên phần cứng cụ thể.

Khi đánh giá cấu trúc dữ liệu hướng đối tượng, nên ghi cả số đối tượng, tổng số trường hoặc liên kết, dung lượng vùng chứa và số lần cấp phát nếu chúng ảnh hưởng đến hiệu năng.

## 10. Cách lập mô hình chi phí cho một thao tác đối tượng

Một quy trình có thể áp dụng cho cấp phát, sao chép, hash và equality:

1. **Xác định kiểu dữ liệu:** giá trị nguyên thủy, chuỗi, mảng, đối tượng phức tạp hay đồ thị tham chiếu.
2. **Xác định kích thước:** số trường, số phần tử, số byte, số ký tự, số bit hoặc số nút và cạnh.
3. **Xác định ngữ nghĩa thao tác:** tạo mới, gán tham chiếu, sao chép nông, sao chép sâu, băm từ đầu, dùng hash cache, so sánh định danh hay so sánh giá trị.
4. **Đếm lượng dữ liệu bị duyệt:** một từ máy, toàn bộ chuỗi, một danh sách hoặc toàn bộ đồ thị đối tượng.
5. **Tính số lần gọi:** một lần, mỗi phần tử, mỗi cặp hoặc mỗi lần so sánh trong thuật toán lớn.
6. **Cộng chi phí phụ:** cấp phát lại, khởi tạo, thu gom rác, xử lý va chạm, di chuyển đối tượng và ghi đầu ra.
7. **Nêu trường hợp phân tích:** tốt nhất, xấu nhất, kỳ vọng hay khấu hao trên một chuỗi thao tác.
8. **Báo cáo thời gian và bộ nhớ riêng:** số thao tác không thay thế cho dung lượng bộ nhớ cần dùng.

Ví dụ, nếu thuật toán so sánh \(n\) cặp chuỗi có độ dài tối đa \(L\), cần nói rõ có thể phải đọc đến \(L\) ký tự trong mỗi phép so sánh. Nếu thuật toán băm mỗi chuỗi một lần rồi cache hash, cần tính \(O(nL)\) cho giai đoạn hash ban đầu và phân tích riêng các lần tra cứu sau đó.

## 11. Bảng tham khảo chi phí thường gặp

Bảng dưới đây nêu các mô hình phổ biến, với điều kiện giả định được ghi rõ. Đây không phải cam kết cho mọi ngôn ngữ hoặc thư viện.

| Thao tác | Chi phí thường dùng | Giả định hoặc lưu ý |
|---|---:|---|
| Gán số nguyên máy hoặc tham chiếu | \(O(1)\) | Chỉ sao chép một từ máy/tham chiếu |
| Cấp phát một đối tượng cố định | \(O(1)\) theo mô hình đơn giản | Bỏ qua hoặc mô hình hóa riêng khởi tạo và GC |
| Khởi tạo \(n\) phần tử | \(\Theta(n)\) | Mỗi phần tử cần được ghi |
| Sao chép nông vùng chứa \(n\) phần tử | \(\Theta(n)\) | Sao chép các phần tử hoặc tham chiếu |
| Sao chép sâu cấu trúc \(V\) nút, \(E\) liên kết | \(O(V+E)\) | Mỗi nút/liên kết được xử lý hữu hạn lần |
| Nối hai chuỗi dài \(n,m\) | \(\Theta(n+m)\) | Tạo chuỗi kết quả độc lập |
| Băm số nguyên máy | \(O(1)\) | Khóa có kích thước một từ |
| Băm chuỗi dài \(L\) | \(O(L)\) | Tính hash từ nội dung |
| So sánh chuỗi | \(O(L)\) | \(L\) là độ dài phần cần kiểm tra tối đa |
| So sánh hai danh sách bằng nhau dài \(n\) | \(\Theta(n)\) | So sánh từng phần tử |
| Tra cứu bảng băm | Kỳ vọng \(O(1)\) theo số mục | Cần hash/equality phù hợp và phân bố tốt |
| Một lần mở rộng mảng động | \(O(n)\) | Sao chép \(n\) phần tử cũ |
| Thêm vào mảng động | Khấu hao \(O(1)\) | Dung lượng tăng theo cấp số nhân |

Nếu chi phí hash hoặc equality phụ thuộc kích thước khóa, cần cộng thêm chi phí đó vào thao tác bảng băm. Tương tự, nếu phần tử của mảng động là đối tượng lớn và thao tác mở rộng phải sao chép sâu, chi phí mở rộng không còn chỉ là số lượng tham chiếu.

## 12. Những nhầm lẫn thường gặp

- **Coi mọi phép gán đối tượng là sao chép sâu:** gán tham chiếu thường chỉ sao chép tham chiếu; nội dung đối tượng có thể vẫn dùng chung.
- **Coi cấp phát là toàn bộ chi phí tạo đối tượng:** khởi tạo các trường hoặc phần tử có thể cần thời gian tỉ lệ với kích thước.
- **Nói thêm vào mảng động luôn là \(O(1)\):** một lần thêm riêng lẻ có thể tốn \(O(n)\); \(O(1)\) thường là chi phí khấu hao.
- **Coi sao chép nông và sâu như nhau:** sao chép sâu có thể duyệt toàn bộ đồ thị đối tượng và cần bảng đánh dấu để xử lý chu trình.
- **Giả định băm chuỗi là \(O(1)\):** tính hash từ đầu thường phải đọc các ký tự.
- **Coi cùng hash là cùng khóa:** hash chỉ chọn nhóm ứng viên; equality mới xác nhận hai khóa bằng nhau.
- **Bỏ qua chi phí so sánh trong sắp xếp:** \(O(n\log n)\) phép so sánh có thể trở thành \(O(nL\log n)\) thời gian nếu mỗi so sánh chuỗi tốn \(O(L)\).
- **Sửa đối tượng sau khi dùng làm khóa:** thay đổi trường tham gia hash/equality có thể làm tra cứu sai.
- **Chỉ tính thời gian mà bỏ qua bộ nhớ:** bản sao, bảng băm, cache hash và metadata đều cần dung lượng.
- **Đồng nhất mô hình lý thuyết với thời gian máy thật:** bộ cấp phát, GC, cache và phân mảnh có thể làm thay đổi độ trễ thực tế.

## 13. Tự kiểm tra

**Câu 1.** Vì sao tạo một mảng có \(n\) phần tử và khởi tạo tất cả phần tử thường tốn \(\Theta(n)\), dù thao tác cấp phát có thể được mô hình hóa là \(O(1)\)?

**Đáp án:** Vì ngoài việc xin vùng nhớ, chương trình còn phải ghi giá trị khởi tạo cho \(n\) phần tử. Số lần ghi tăng tuyến tính theo \(n\).

**Câu 2.** Gán một biến tham chiếu sang biến khác có nhất thiết sao chép đối tượng không?

**Đáp án:** Không. Thông thường chỉ giá trị tham chiếu được sao chép; hai biến có thể cùng trỏ đến một đối tượng. Muốn nhân bản nội dung cần thao tác sao chép riêng.

**Câu 3.** Vì sao sao chép sâu một cấu trúc đồ thị cần xử lý chu trình?

**Đáp án:** Một nút có thể tham chiếu trở lại nút đã gặp. Nếu không lưu ánh xạ các đối tượng đã sao chép, thuật toán có thể lặp vô hạn hoặc tạo nhiều bản sao cho cùng một nút.

**Câu 4.** Vì sao thêm \(n\) phần tử vào mảng động tăng sức chứa gấp đôi có tổng chi phí \(O(n)\)?

**Đáp án:** Các lần mở rộng sao chép số phần tử theo cấp số nhân \(1+2+4+\cdots\), có tổng \(O(n)\). Cộng thêm \(n\) lần ghi phần tử mới vẫn là \(O(n)\), nên chi phí khấu hao mỗi lần thêm là \(O(1)\).

**Câu 5.** Băm một chuỗi dài \(L\) từ đầu thường tốn bao nhiêu thời gian?

**Đáp án:** \(O(L)\), vì hàm băm thông thường cần đọc nội dung chuỗi. Nếu hash đã được cache trên một đối tượng bất biến, lần lấy hash sau có thể rẻ hơn.

**Câu 6.** Nếu hai đối tượng có cùng hash, ta có thể kết luận chúng bằng nhau không?

**Đáp án:** Không. Va chạm là có thể xảy ra. Bảng băm phải dùng phép so sánh bằng để xác nhận khóa.

**Câu 7.** Vì sao khóa bảng băm không nên thay đổi sau khi chèn?

**Đáp án:** Nếu trường tham gia hash thay đổi, đối tượng có thể vẫn ở bucket cũ trong khi tra cứu tính bucket mới. Khóa có thể không được tìm thấy hoặc cấu trúc mất nhất quán.

**Câu 8.** Một thuật toán sắp xếp thực hiện \(O(n\log n)\) phép so sánh các chuỗi dài tối đa \(L\). Cận đơn giản cho phần so sánh là gì?

**Đáp án:** \(O(nL\log n)\), vì mỗi phép so sánh có thể phải đọc đến \(L\) ký tự và thuật toán thực hiện \(O(n\log n)\) phép so sánh.

## Kết luận

Trong mô hình chi phí thực tế hơn, cấp phát, khởi tạo, sao chép, băm và so sánh đối tượng đều có thể phụ thuộc vào kích thước dữ liệu. Cấp phát một khối cố định có thể được mô hình hóa là hằng số, nhưng khởi tạo một vùng chứa \(n\) phần tử là tuyến tính; sao chép tham chiếu có thể hằng số, trong khi sao chép sâu phải duyệt cấu trúc; hash và equality của chuỗi thường phụ thuộc độ dài; thao tác bảng băm còn chịu ảnh hưởng của va chạm và mở rộng dung lượng. Phân tích đúng cần nêu rõ ngữ nghĩa thao tác, kích thước đối tượng, số lần gọi, trường hợp đang xét và bộ nhớ sử dụng. Những chi tiết đó giúp dự đoán khả năng mở rộng và giải thích khác biệt giữa ký pháp tiệm cận với hiệu năng đo được.
