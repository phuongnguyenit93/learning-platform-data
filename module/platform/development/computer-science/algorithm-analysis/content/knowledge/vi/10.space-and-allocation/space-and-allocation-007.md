# Chia sẻ dữ liệu, lát cắt và sao chép mảng con

*Chương: Không gian và cấp phát*

Khi một thuật toán chỉ cần xử lý một đoạn của mảng, ta có thể truyền cả mảng cùng hai chỉ số biên, tạo một lát cắt (slice), hoặc sao chép đoạn đó sang vùng nhớ mới. Ba cách viết có thể trông gần giống nhau, nhưng chi phí thời gian, bộ nhớ và hành vi khi sửa dữ liệu có thể rất khác.

Một lát cắt có thể là **view**: một đối tượng nhỏ mô tả vùng dữ liệu đang xem và chia sẻ vùng lưu trữ với mảng gốc. Nó cũng có thể là **bản sao**: một vùng chứa mới được cấp phát và nhận các phần tử từ đoạn nguồn. Không thể kết luận chỉ từ tên gọi slice; phải biết ngôn ngữ, kiểu dữ liệu và API đang dùng.

Phân biệt chia sẻ với sao chép là một phần quan trọng của phân tích không gian và cấp phát. Nó giúp nhận ra chi phí ẩn trong lời gọi hàm, tránh sao chép dữ liệu lớn không cần thiết, kiểm soát aliasing và vòng đời bộ nhớ, đồng thời giải thích vì sao hai thuật toán có cùng số phép toán vẫn có thể dùng lượng bộ nhớ rất khác nhau.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## 1. Mảng gốc, đoạn con và lát cắt

Giả sử mảng \(A\) có \(n\) phần tử, đánh chỉ số từ 0 đến \(n-1\). Một đoạn liên tiếp thường được mô tả bằng hai biên:

\[
A[l:r]=A[l],A[l+1],\ldots,A[r-1],
\]

với \(0\le l\le r\le n\). Đây là quy ước khoảng nửa mở: lấy phần tử ở vị trí \(l\), nhưng không lấy vị trí \(r\). Độ dài đoạn là:

\[
k=r-l.
\]

Nếu \(l=r\), đoạn rỗng. Nếu \(l=0,r=n\), đoạn là toàn bộ mảng.

Một lát cắt là cách biểu diễn hoặc truy cập một đoạn như vậy. Tùy ngôn ngữ và kiểu dữ liệu, lát cắt có thể:

- Chỉ lưu thông tin tham chiếu, vị trí bắt đầu, độ dài và có thể cả bước nhảy.
- Tạo một vùng chứa mới rồi sao chép các phần tử trong đoạn.
- Tạo một đối tượng view nhưng vẫn cần chi phí để xác định vị trí bắt đầu hoặc kiểm tra ràng buộc.

Vì thế, trước khi gán độ phức tạp cho thao tác lấy lát cắt, hãy xác định nó có sao chép dữ liệu hay chỉ tạo mô tả về dữ liệu.

## 2. Chia sẻ dữ liệu bằng tham chiếu

Giả sử một biến \(A\) tham chiếu đến vùng nhớ chứa mảng. Khi gán một tham chiếu khác \(B=A\), nhiều ngôn ngữ chỉ sao chép tham chiếu, không sao chép toàn bộ phần tử:

~~~python
A = [10, 20, 30, 40]
B = A
B[1] = 99
~~~

Sau thao tác trên, nội dung được quan sát qua \(A\) là:

~~~text
[10, 99, 30, 40]
~~~

Hai tên cùng truy cập một đối tượng. Việc tạo thêm tham chiếu thường có chi phí \(O(1)\), còn sửa một phần tử có chi phí \(O(1)\) trong mô hình mảng thông thường.

Chia sẻ giúp tránh sao chép một cấu trúc lớn. Nhưng nó cũng tạo ra quan hệ aliasing: hai hay nhiều biến có thể cùng tham chiếu đến một vùng dữ liệu. Một nơi sửa dữ liệu có thể làm thay đổi kết quả mà nơi khác quan sát được.

### 2.1. Tham chiếu không đồng nghĩa với bản sao

Trong một số ngôn ngữ, phép gán biến kiểu mảng hoặc danh sách sao chép tham chiếu. Trong ngôn ngữ khác, phép gán đối tượng giá trị có thể sao chép nội dung hoặc chuyển quyền sở hữu. Không nên suy luận từ cú pháp gán chung chung; cần hiểu quy tắc của kiểu dữ liệu.

Ngay cả khi tham chiếu được sao chép trong \(O(1)\), thao tác sử dụng dữ liệu qua tham chiếu vẫn có thể tốn thời gian tỷ lệ với số phần tử được duyệt. Chỉ tạo tham chiếu rẻ không có nghĩa mọi phép toán trên vùng dữ liệu đó đều rẻ.

## 3. View: lát cắt không sao chép phần tử

Một view là đối tượng mô tả một vùng con của dữ liệu hiện có. Với mảng liên tục, view có thể được mô tả bằng:

- Tham chiếu đến vùng lưu trữ gốc.
- Vị trí bắt đầu.
- Số phần tử.
- Bước nhảy (stride), nếu các phần tử được lấy cách quãng.

Ví dụ, view của đoạn từ \(l\) đến \(r-1\) có thể được biểu diễn khái niệm như:

\[
V=(A,l,r-l).
\]

Nếu tạo view chỉ cần ghi một số cố định trường mô tả, chi phí khởi tạo là \(O(1)\) và bộ nhớ riêng của mô tả cũng là \(O(1)\). Dữ liệu phần tử vẫn nằm trong vùng nhớ của \(A\).

Khi duyệt toàn bộ view có \(k=r-l\) phần tử, thời gian vẫn là \(O(k)\). View làm giảm chi phí tạo vùng con và tránh cấp phát mảng mới; nó không làm biến mất công việc xử lý từng phần tử.

### 3.1. View có thể cho phép sửa dữ liệu gốc

Nếu view có quyền ghi, thay đổi một phần tử qua view sẽ thay đổi phần tử tương ứng trong mảng gốc:

~~~text
Mảng gốc:  [4, 8, 12, 16, 20]
View [1:4]:     [8, 12, 16]
Sửa view[1] = 99
Mảng gốc:  [4, 8, 99, 16, 20]
~~~

Đây là hệ quả của việc chia sẻ vùng lưu trữ. Nếu thuật toán cần một bản chụp độc lập để sửa mà không ảnh hưởng dữ liệu nguồn, view có thể không phù hợp.

### 3.2. View không nhất thiết liên tục

Một số kiểu view hỗ trợ bước nhảy. Chẳng hạn, view lấy các phần tử ở chỉ số 0, 2, 4, 6 có thể được mô tả bằng vị trí bắt đầu và stride bằng 2. Nó vẫn chia sẻ dữ liệu gốc, nhưng các phần tử không nằm liền nhau trong bộ nhớ.

Việc duyệt view có stride lớn có thể có hiệu năng cache khác với duyệt mảng liên tục. Mô hình RAM cơ bản có thể tính mỗi lần truy cập là \(O(1)\), nhưng đo thực nghiệm có thể cho thấy sự khác biệt đáng kể do tính cục bộ bộ nhớ.

## 4. Copy: tạo vùng chứa mới cho đoạn con

Sao chép đoạn con tạo một vùng lưu trữ mới và đưa các phần tử của đoạn nguồn vào đó. Nếu đoạn có \(k\) phần tử, thao tác phải xử lý \(k\) phần tử:

\[
T_{\mathrm{copy}}(k)=\Theta(k),\qquad
S_{\mathrm{copy}}(k)=\Theta(k).
\]

Ở đây \(S_{\mathrm{copy}}\) là bộ nhớ của vùng chứa mới. Nếu phần tử có kích thước cố định và phép sao chép một phần tử có chi phí hằng số, tổng chi phí tỷ lệ với \(k\).

Ví dụ:

~~~python
A = [10, 20, 30, 40, 50]
B = A[1:4]
~~~

Với danh sách Python, phép cắt này tạo một danh sách mới chứa ba tham chiếu đến các phần tử được chọn. Danh sách ngoài là đối tượng riêng; việc tạo nó cần \(O(k)\) thời gian và \(O(k)\) chỗ lưu tham chiếu.

Nếu chỉ cần đọc một đoạn nhỏ đúng một lần, chi phí sao chép có thể chấp nhận được. Nếu tạo nhiều lát cắt lớn trong vòng lặp, tổng lượng dữ liệu sao chép có thể trở thành thành phần chi phối thời gian và bộ nhớ.

## 5. Sao chép nông và sao chép sâu

Khi phần tử của mảng là đối tượng có thể thay đổi, cần phân biệt hai loại bản sao.

### 5.1. Sao chép nông (shallow copy)

Sao chép nông tạo vùng chứa ngoài mới nhưng các phần tử bên trong vẫn có thể là tham chiếu đến cùng đối tượng.

~~~python
A = [[1, 2], [3, 4]]
B = A[0:2]

B[0][0] = 99
B[0] = [7, 8]
~~~

Sau hai thao tác:

- Thay đổi phần tử bên trong đối tượng con qua B[0][0] cũng được nhìn thấy qua A[0][0], vì hai danh sách ngoài đang giữ tham chiếu đến cùng danh sách con.
- Gán lại B[0] thay đổi ô đầu của danh sách B, không thay ô đầu của danh sách A, vì hai danh sách ngoài là khác nhau.

Sao chép nông thường tốn \(O(k)\) để sao chép \(k\) tham chiếu hoặc giá trị phần tử. Nó không đệ quy nhân bản toàn bộ cấu trúc đối tượng được tham chiếu.

### 5.2. Sao chép sâu (deep copy)

Sao chép sâu cố gắng tạo bản sao độc lập của cả các đối tượng con theo quy tắc của thư viện hoặc kiểu dữ liệu. Chi phí phụ thuộc số đối tượng và liên kết được duyệt, không chỉ số phần tử ở lớp ngoài.

Nếu cấu trúc lồng nhau có tổng cộng \(N\) đối tượng được sao chép, chi phí thời gian và bộ nhớ thường ít nhất tỷ lệ với \(N\), chưa kể xử lý đặc biệt cho chu trình tham chiếu, đối tượng dùng chung hoặc kiểu không thể sao chép.

Không nên gọi mọi phép cắt là sao chép sâu. Trong Python, cắt danh sách là sao chép nông: danh sách mới chứa các tham chiếu đến đối tượng phần tử.

## 6. Cùng tên slice nhưng ngữ nghĩa khác nhau giữa các ngôn ngữ

Không có một quy tắc chung cho mọi ngôn ngữ. Bảng sau mô tả một số trường hợp phổ biến; khi phân tích mã thực tế, cần đối chiếu kiểu dữ liệu và tài liệu API cụ thể.

| Ngôn ngữ hoặc thư viện | Thao tác điển hình | Hành vi thường gặp |
|---|---|---|
| Python list | A[l:r] | Tạo danh sách mới, sao chép nông \(r-l\) tham chiếu |
| NumPy ndarray | A[l:r] với lát cắt cơ bản | Thường tạo view chia sẻ vùng dữ liệu |
| NumPy ndarray | Lập chỉ số nâng cao bằng mảng chỉ số hoặc mặt nạ Boolean | Tạo bản sao dữ liệu |
| Java array | Arrays.copyOfRange | Tạo mảng mới và sao chép phần tử |
| Java List | subList(l, r) | Tạo view được hỗ trợ bởi danh sách gốc |
| C++ | std::span trên vùng mảng/vector | View không sở hữu dữ liệu |
| C++ | Tạo vector từ một đoạn iterator | Tạo vector mới và sao chép phần tử |
| Rust | &slice[l..r] | Borrow một lát cắt, không sao chép phần tử |

Các API có thể có điều kiện về kiểu phần tử, quyền sửa, cấu trúc bộ nhớ và thời gian truy cập. Một hàm tên là slice không tự nói lên nó là view hay copy.

### 6.1. Python list

Với danh sách Python:

~~~python
B = A[l:r]
~~~

Danh sách B mới được tạo. Số tham chiếu phần tử được đưa vào B tỷ lệ với \(k=r-l\), nên chi phí thời gian và bộ nhớ là \(O(k)\). Đây là chi phí cần tính khi lát cắt xuất hiện trong vòng lặp hoặc lời gọi đệ quy.

Nếu chỉ muốn truyền một đoạn cho hàm xử lý, có thể truyền danh sách cùng hai chỉ số biên:

~~~python
def tong_doan(a, left, right):
    tong = 0
    for i in range(left, right):
        tong += a[i]
    return tong
~~~

Hàm trên không tạo danh sách con. Nó duyệt trực tiếp đoạn trong mảng gốc và dùng \(O(1)\) bộ nhớ phụ trợ.

### 6.2. NumPy

Với ndarray, lát cắt cơ bản như A[l:r] thường trả về view. View có thể chia sẻ dữ liệu và giữ thông tin stride. Ngược lại, lập chỉ số nâng cao bằng danh sách chỉ số hoặc mặt nạ Boolean thường tạo bản sao.

Hai biểu thức nhìn có vẻ đều chọn một nhóm phần tử, nhưng chi phí và aliasing khác nhau. Nếu cần chắc chắn dữ liệu độc lập, hãy tạo bản sao tường minh; nếu muốn tránh cấp phát, hãy xác nhận thao tác tạo view và điều kiện vùng nhớ.

### 6.3. Java

Mảng Java không có cú pháp lát cắt tích hợp tương tự Python. Arrays.copyOfRange tạo mảng mới và sao chép các phần tử trong phạm vi.

Với List, subList trả về một view được hỗ trợ bởi danh sách gốc. Thay đổi phần tử qua view được phản ánh vào danh sách nền. Việc sửa cấu trúc danh sách nền ngoài view có thể làm hành vi của view không còn được bảo đảm theo hợp đồng API. Không nên giữ view lâu hơn vòng đời hoặc trạng thái ổn định của danh sách nền.

### 6.4. C++ và Rust

std::span trong C++ là một view không sở hữu vùng dữ liệu. Tạo span thường chỉ tạo mô tả con trỏ và độ dài, nhưng vùng dữ liệu mà nó trỏ tới phải còn sống trong suốt thời gian span được dùng.

Trong Rust, một lát cắt như &a[l..r] là một borrow đến vùng phần tử của cấu trúc gốc. Quy tắc mượn dữ liệu giúp kiểm soát nhiều trường hợp truy cập đồng thời, nhưng người viết vẫn phải hiểu thời gian sống và việc view không sở hữu bộ nhớ.

## 7. Chi phí thời gian: tạo view, sao chép và duyệt

Giả sử một đoạn có \(k\) phần tử trong mảng liên tục:

| Thao tác | Thời gian thường gặp | Bộ nhớ mới |
|---|---:|---:|
| Tạo view bằng mô tả biên và stride | \(O(1)\) | \(O(1)\) |
| Sao chép nông \(k\) phần tử | \(O(k)\) | \(O(k)\) |
| Sao chép sâu cấu trúc có \(N\) đối tượng | Phụ thuộc \(N\), thường \(O(N)\) nếu mỗi đối tượng xử lý hằng số | \(O(N)\) |
| Duyệt view gồm \(k\) phần tử | \(O(k)\) | Thường \(O(1)\) phụ trợ |
| Duyệt bản sao gồm \(k\) phần tử | \(O(k)\) | Bản sao đã cần \(O(k)\) |

Đây là các cận theo mô hình phổ biến, không phải bảo đảm cho mọi cấu trúc. Với danh sách liên kết, tìm vị trí bắt đầu có thể cần duyệt \(O(l)\) nút; với mảng có stride, truy cập từng phần tử vẫn cần công việc và có thể có hiệu năng cache khác.

### 7.1. Tạo view rẻ không làm việc xử lý rẻ hơn

Nếu tạo view trong \(O(1)\) rồi duyệt \(k\) phần tử, tổng thời gian vẫn là:

\[
O(1)+O(k)=O(k).
\]

Lợi ích là không phải sao chép thêm \(k\) phần tử và không cần vùng chứa mới. Nếu thuật toán chỉ cần đọc hoặc cập nhật đoạn một lần, việc tránh bản sao có thể giảm đáng kể lượng cấp phát.

### 7.2. Nhiều lần sao chép

Giả sử trong mỗi vòng lặp \(i=1,\ldots,n\), chương trình sao chép một đoạn có độ dài \(i\). Tổng số phần tử được sao chép là:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Mỗi lần sao chép riêng lẻ có thể là hợp lý, nhưng tổng chi phí của chuỗi thao tác là bậc hai. Đây là lý do cần đếm tổng lượng dữ liệu được cấp phát và sao chép, không chỉ số lần gọi cú pháp slice.

## 8. Chi phí bộ nhớ: vùng chứa, phần tử và tham chiếu

Khi nói một lát cắt cần \(O(k)\) bộ nhớ, cần xác định đang đếm loại dữ liệu nào.

- **Bản sao mảng giá trị:** nếu mỗi phần tử có kích thước cố định, \(k\) phần tử cần \(O(k)\) ô hoặc byte tỷ lệ với \(k\).
- **Bản sao danh sách tham chiếu:** vùng chứa mới cần \(O(k)\) ô tham chiếu; các đối tượng mà tham chiếu trỏ tới có thể vẫn là dữ liệu dùng chung.
- **View:** mô tả view thường cần \(O(1)\) bộ nhớ riêng, nhưng vùng dữ liệu gốc vẫn tồn tại và được giữ sống.
- **Sao chép sâu:** cần bộ nhớ theo tổng kích thước cấu trúc được nhân bản.

Không nên cộng bộ nhớ của dữ liệu dùng chung vào bộ nhớ mới của mỗi view như thể mỗi view có một bản dữ liệu riêng. Nhưng khi đo tổng bộ nhớ của tiến trình, vùng dữ liệu gốc vẫn chiếm chỗ và có thể bị giữ lại bởi các view.

### 8.1. Bộ nhớ phụ trợ và bộ nhớ đầu ra

Nếu hàm trả về một bản sao của đoạn con, vùng chứa mới là đầu ra. Trong phân tích không gian, cần nói rõ đang tính:

- Tổng bộ nhớ của thuật toán, bao gồm đầu vào và đầu ra.
- Bộ nhớ phụ trợ ngoài đầu vào.
- Bộ nhớ tạm trong quá trình xử lý.

Ví dụ, hàm tạo một mảng kết quả dài \(k\) có thể dùng \(O(k)\) bộ nhớ đầu ra, dù chỉ dùng \(O(1)\) biến phụ trợ ngoài kết quả.

## 9. Aliasing và tác động của việc sửa dữ liệu

Aliasing xảy ra khi nhiều biến hoặc đối tượng view cùng truy cập một vùng lưu trữ. Nó có thể gây lỗi logic nếu người lập trình tưởng rằng dữ liệu đã được sao chép độc lập.

Ví dụ:

~~~python
A = [1, 2, 3, 4]
V = A[1:3]
V[0] = 99
~~~

Với Python list, V là bản sao nông, nên A vẫn là [1, 2, 3, 4]. Nếu cùng thao tác trên một view thực sự của mảng NumPy, phần tử tương ứng trong mảng gốc có thể bị đổi. Cú pháp lát cắt tương tự không đảm bảo cùng ngữ nghĩa giữa hai kiểu dữ liệu.

Khi thiết kế hàm, hãy nêu rõ hợp đồng:

- Hàm chỉ đọc dữ liệu.
- Hàm được phép sửa dữ liệu gốc.
- Hàm tạo và trả về dữ liệu độc lập.
- Hàm trả về view và người gọi phải quản lý vòng đời dữ liệu nguồn.

Hợp đồng rõ ràng giúp người gọi tránh sửa nhầm dữ liệu, đồng thời cho phép chọn chiến lược cấp phát phù hợp.

## 10. View nhỏ có thể giữ lại mảng lớn

Một view thường giữ tham chiếu đến vùng lưu trữ gốc. Nếu mảng gốc rất lớn nhưng chỉ giữ một view nhỏ, vùng nhớ lớn vẫn có thể không được giải phóng vì view còn tham chiếu đến nó.

Ví dụ khái niệm:

~~~text
Mảng gốc: [-------------------------------- 1 GB --------------------------------]
View nhỏ:                          [ 100 phần tử ]
                                  |
                                  +---- vẫn tham chiếu vùng lưu trữ gốc
~~~

Giả sử chương trình chỉ cần giữ 100 phần tử cuối của một mảng có hàng triệu phần tử. Nếu tạo view và bỏ tham chiếu trực tiếp đến mảng gốc, view có thể vẫn giữ toàn bộ vùng lưu trữ lớn sống. Nếu tạo bản sao riêng của 100 phần tử rồi bỏ view và mảng gốc, vùng lớn có thể được thu hồi khi không còn tham chiếu nào khác.

Vì vậy:

- View thường tiết kiệm cấp phát và sao chép ngay lúc tạo.
- Copy có thể tốn \(O(k)\) nhưng cho phép dữ liệu nhỏ có vòng đời độc lập.
- Giữ view lâu dài có thể làm tăng bộ nhớ sống (live memory) do giữ cả vùng gốc.

Đây là một đánh đổi về vòng đời bộ nhớ, không chỉ về chi phí khởi tạo.

## 11. Ví dụ thuật toán: truyền biên thay vì cắt mảng con

Một cách viết đệ quy thường gặp là truyền lát cắt:

~~~python
def tong_de_quy(a):
    if len(a) == 0:
        return 0
    return a[0] + tong_de_quy(a[1:])
~~~

Với Python list, a[1:] tạo một danh sách mới có độ dài gần bằng độ dài đầu vào ở mỗi lời gọi. Nếu kích thước còn lại lần lượt là \(n,n-1,\ldots,1\), tổng số tham chiếu được sao chép là:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Ngoài ra, đệ quy sâu \(n\) mức còn dùng \(O(n)\) ngăn xếp lời gọi. Một thuật toán có vẻ chỉ làm một phép cộng ở mỗi lời gọi đã phát sinh chi phí sao chép bậc hai.

Có thể tránh sao chép bằng cách truyền chỉ số:

~~~python
def tong_doan(a, i, r):
    if i == r:
        return 0
    return a[i] + tong_doan(a, i + 1, r)
~~~

Phiên bản này không tạo danh sách con. Nó thực hiện \(n\) lời gọi và \(n\) phép đọc, nên thời gian \(O(n)\), bộ nhớ ngăn xếp \(O(n)\). Nếu chuyển sang vòng lặp, có thể giảm bộ nhớ ngăn xếp xuống \(O(1)\):

~~~python
def tong_doan_lap(a, l, r):
    tong = 0
    for i in range(l, r):
        tong += a[i]
    return tong
~~~

Phiên bản vòng lặp có thời gian \(O(r-l)\) và bộ nhớ phụ trợ \(O(1)\).

## 12. Ví dụ thuật toán: chia để trị và cấp phát lát cắt

Một thuật toán chia để trị có thể chia mảng thành hai nửa. Nếu mỗi lời gọi tạo hai bản sao của nửa trái và nửa phải, tổng lượng phần tử được sao chép ở mỗi mức đệ quy là \(O(n)\). Với khoảng \(\log n\) mức khi chia cân bằng, tổng lượng cấp phát hoặc sao chép qua toàn bộ quá trình có thể là:

\[
O(n\log n).
\]

Đây là lượng dữ liệu được sao chép tích lũy, không nhất thiết là bộ nhớ đỉnh (peak memory). Bộ nhớ đồng thời còn sống phụ thuộc thời điểm giải phóng lát cắt, kết quả trung gian và cách cài đặt lời gọi đệ quy.

Nếu dùng chỉ số \(l,r\) để biểu diễn mỗi đoạn, ta có thể tránh sao chép đầu vào ở các bước chia. Tuy nhiên, thuật toán vẫn có thể cần vùng tạm để ghép kết quả. Chẳng hạn merge sort chuẩn thường cần \(O(n)\) bộ nhớ phụ trợ cho mảng trộn, dù không cần sao chép hai nửa ở mỗi lời gọi.

Khi phân tích một thuật toán chia để trị, hãy tách:

- Chi phí chia đoạn và tạo view.
- Chi phí sao chép đầu vào.
- Chi phí xử lý mỗi phần tử.
- Chi phí tạo hoặc ghép kết quả.
- Bộ nhớ của các lời gọi đang hoạt động đồng thời.

## 13. Khi nào nên dùng view, khi nào nên copy?

Không có lựa chọn tốt nhất cho mọi trường hợp. Hãy dựa vào cách dữ liệu được sử dụng và vòng đời của nó.

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Đọc một đoạn lớn mà không cần sửa độc lập | View hoặc truyền biên | Tránh sao chép nhiều phần tử |
| Duyệt một đoạn đúng một lần | View hoặc chỉ số biên | Không cần vùng chứa mới |
| Cần sửa đoạn nhưng chấp nhận sửa nguồn | View có quyền ghi | Thay đổi được phản ánh vào dữ liệu gốc |
| Cần sửa độc lập, không ảnh hưởng nguồn | Copy | Tạo vùng chứa riêng |
| Cần snapshot ổn định khi nguồn có thể thay đổi | Copy hoặc cơ chế snapshot | Tránh kết quả thay đổi do aliasing |
| Cần giữ một đoạn nhỏ lâu dài từ mảng rất lớn | Cân nhắc copy đoạn nhỏ | Có thể giải phóng vùng gốc lớn |
| Truyền đoạn qua API yêu cầu dữ liệu sở hữu riêng | Copy theo hợp đồng API | Làm rõ quyền sở hữu và vòng đời |

Nếu dùng view, cần biết ai sở hữu vùng dữ liệu, ai được phép sửa và view sống bao lâu. Nếu dùng copy, cần tính chi phí cấp phát và sao chép vào thời gian, bộ nhớ.

## 14. Sao chép trong vòng lặp và chi phí tích lũy

Một thao tác copy có chi phí tỷ lệ với độ dài đoạn. Nếu thao tác này nằm trong vòng lặp, cần cộng độ dài các đoạn được sao chép.

### 14.1. Sao chép đoạn cố định

Nếu mỗi vòng lặp sao chép \(k\) phần tử và vòng lặp chạy \(n\) lần:

\[
T(n,k)=O(nk).
\]

Nếu \(k\) là hằng số độc lập với \(n\), cận rút gọn thành \(O(n)\). Nếu \(k=n\), tổng chi phí có thể là \(O(n^2)\).

### 14.2. Sao chép các hậu tố

Nếu ở bước \(i\), chương trình sao chép hậu tố có độ dài \(n-i\), tổng chi phí là:

\[
\sum_{i=0}^{n-1}(n-i)
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Ví dụ này thường xuất hiện trong mã xử lý chuỗi hoặc danh sách khi liên tục tạo phần còn lại bằng phép cắt.

### 14.3. Sao chép các đoạn rời nhau

Nếu các đoạn sao chép rời nhau và tổng độ dài của chúng không vượt \(n\), tổng chi phí sao chép có thể là \(O(n)\). Điều quan trọng là tổng độ dài, không phải số lần gọi copy riêng lẻ.

## 15. Cấp phát bộ nhớ và chi phí ẩn

Tạo một bản sao không chỉ sao chép phần tử. Nó còn có thể bao gồm:

- Tìm hoặc cấp phát vùng nhớ đủ lớn.
- Khởi tạo metadata của đối tượng.
- Tăng hoặc giảm bộ đếm tham chiếu.
- Sao chép giá trị hoặc tham chiếu của từng phần tử.
- Cập nhật bộ quản lý bộ nhớ hoặc bộ thu gom rác.

Trong mô hình phân tích cơ bản, ta thường gộp chi phí cố định vào hằng số và tính chi phí sao chép theo số phần tử. Trong hệ thống thực, cấp phát lặp đi lặp lại có thể gây phân mảnh, áp lực lên garbage collector hoặc làm tăng độ trễ.

Nếu cấu trúc hỗ trợ tái sử dụng vùng đệm, có thể giảm số lần cấp phát. Tuy nhiên, tái sử dụng cũng cần quản lý aliasing và đảm bảo vùng đệm không bị ghi đè khi người dùng còn giữ tham chiếu.

## 16. Chia sẻ dữ liệu và an toàn khi chạy song song

Khi nhiều luồng hoặc worker cùng truy cập một vùng dữ liệu:

- Chia sẻ chỉ đọc thường dễ quản lý hơn vì không có xung đột ghi.
- Chia sẻ có ghi cần đồng bộ hoặc quy tắc phân vùng dữ liệu rõ ràng.
- Copy riêng cho mỗi worker giảm aliasing nhưng có thể làm bộ nhớ tăng theo số worker.
- View không sao chép dữ liệu, nhưng nhiều view có thể trỏ đến các vùng chồng lấn.

Giả sử có \(p\) worker, mỗi worker tạo một bản sao của mảng \(n\) phần tử. Bộ nhớ bản sao có thể là \(O(pn)\). Nếu các worker dùng view chỉ đọc trên cùng mảng, bộ nhớ dữ liệu chung có thể chỉ là \(O(n)\), cộng \(O(p)\) hoặc \(O(p)\) mô tả view tùy cách triển khai.

Nếu các view chồng lấn và worker cùng sửa, có thể xảy ra race condition hoặc data race. Cần dùng khóa, phân vùng không chồng lấn, dữ liệu bất biến hoặc cơ chế đồng bộ phù hợp.

## 17. Đo thực nghiệm chi phí view và copy

Để so sánh hai cách triển khai, hãy đo riêng:

1. Thời gian tạo view hoặc bản sao.
2. Thời gian duyệt toàn bộ đoạn.
3. Thời gian sửa dữ liệu nếu có.
4. Bộ nhớ đỉnh và lượng cấp phát tích lũy.
5. Thời gian giải phóng hoặc thu gom bộ nhớ nếu có thể quan sát.

Chọn nhiều độ dài đoạn \(k\), nhiều kích thước mảng gốc \(n\), và thử cả đoạn nhỏ lẫn đoạn gần bằng toàn mảng. Một view có thể tạo nhanh nhưng giữ mảng lớn lâu hơn; một copy có thể tốn thời gian ban đầu nhưng giải phóng dữ liệu nguồn sớm hơn.

Khi đo, hãy tránh so sánh một phiên bản đã được cache hoặc đã khởi tạo với một phiên bản phải cấp phát mới ở mỗi lần chạy. Ghi rõ runtime, kiểu dữ liệu, thư viện, cách tạo dữ liệu và đơn vị đo. Kết quả thực nghiệm giải thích hành vi của một triển khai cụ thể; độ phức tạp lý thuyết vẫn cần được suy ra từ số phần tử và chi phí từng thao tác.

## 18. Quy trình phân tích một thao tác lát cắt

Khi gặp biểu thức lấy đoạn con hoặc truyền dữ liệu cho hàm, hãy trả lời lần lượt:

1. **Đầu vào là kiểu gì?** Mảng liên tục, danh sách, chuỗi, tensor, view hay cấu trúc liên kết?
2. **Thao tác trả về gì?** Tham chiếu, view, bản sao nông hay bản sao sâu?
3. **Có bao nhiêu phần tử được xử lý?** Với đoạn \([l,r)\), đặt \(k=\max(0,r-l)\).
4. **Chi phí tạo đối tượng là bao nhiêu?** Có chỉ tạo metadata hay phải duyệt và sao chép \(k\) phần tử?
5. **Dữ liệu có chia sẻ không?** Sửa qua một tên có ảnh hưởng đến tên khác không?
6. **Ai sở hữu vùng nhớ?** View có thể sống lâu hơn dữ liệu gốc không?
7. **Có stride hoặc bố trí không liên tục không?** Điều này có thể ảnh hưởng truy cập và cache.
8. **Thao tác xuất hiện bao nhiêu lần?** Cộng tổng độ dài các đoạn thay vì chỉ đếm số lệnh slice.
9. **Bộ nhớ đang đo là gì?** Bộ nhớ mới, bộ nhớ phụ trợ, đầu ra hay tổng vùng dữ liệu còn sống?
10. **Có nhiều luồng cùng truy cập không?** Nếu có, kiểm tra vùng chồng lấn và quyền ghi.

Sau khi trả lời, thay thao tác lát cắt bằng hàm chi phí phù hợp trong biểu thức thời gian và bộ nhớ.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi lát cắt đều là view | Ngữ nghĩa phụ thuộc ngôn ngữ, kiểu dữ liệu và API |
| Tạo slice luôn là \(O(1)\) | Nếu phải sao chép \(k\) phần tử, thời gian và bộ nhớ là \(O(k)\) |
| Bản sao nông tạo mọi đối tượng con độc lập | Nó thường chỉ tạo vùng chứa ngoài mới và sao chép tham chiếu |
| View không dùng bộ nhớ | View vẫn có metadata và có thể giữ vùng dữ liệu gốc sống |
| View nhỏ chỉ giữ lại phần nhỏ | View có thể giữ cả mảng nền lớn |
| Copy luôn tốt hơn vì độc lập | Copy có chi phí cấp phát, sao chép và bộ nhớ |
| Truyền tham chiếu làm hàm xử lý thành \(O(1)\) | Duyệt \(k\) phần tử vẫn tốn \(O(k)\) |
| Hai cú pháp slice giống nhau có cùng ngữ nghĩa | Python list, NumPy, Java, C++ và Rust có quy tắc khác nhau |
| Chỉ cần đếm số lần gọi slice | Cần cộng độ dài từng đoạn được sao chép |
| Thời gian tuyến tính đồng nghĩa bộ nhớ hằng số | Thuật toán có thể tạo đầu ra hoặc cấu trúc phụ tuyến tính |

## 20. Bài tập tự kiểm tra

### Bài 1

Một danh sách có \(n\) phần tử. Trong Python, tạo lát cắt chứa \(k\) phần tử bằng A[l:r] có chi phí thời gian và bộ nhớ mới ở bậc nào?

**Đáp án:** \(O(k)\) thời gian và \(O(k)\) bộ nhớ cho danh sách mới chứa các tham chiếu phần tử. Đây là sao chép nông.

### Bài 2

Một hàm tạo view của đoạn dài \(k\) bằng cách lưu tham chiếu, vị trí bắt đầu và độ dài. Chi phí tạo view là bao nhiêu? Nếu duyệt toàn bộ view thì sao?

**Đáp án:** Với mảng hỗ trợ truy cập theo chỉ số và view có metadata cố định, tạo view là \(O(1)\) thời gian và bộ nhớ riêng. Duyệt \(k\) phần tử vẫn là \(O(k)\).

### Bài 3

Một vòng lặp chạy \(n\) lần. Lần thứ \(i\) sao chép một hậu tố có độ dài \(n-i\), với \(i=0,\ldots,n-1\). Tổng số phần tử được sao chép là bao nhiêu?

**Đáp án:** \(\sum_{i=0}^{n-1}(n-i)=n(n+1)/2=\Theta(n^2)\).

### Bài 4

Vì sao giữ một view 100 phần tử có thể khiến mảng gốc 1 GB chưa được giải phóng?

**Đáp án:** View có thể giữ tham chiếu đến vùng lưu trữ nền của toàn bộ mảng. Khi còn view, vùng dữ liệu lớn vẫn còn được tham chiếu và có thể chưa được thu hồi.

### Bài 5

Với danh sách lồng nhau trong Python, vì sao thay đổi một phần tử con qua bản sao lát cắt nông có thể ảnh hưởng danh sách gốc?

**Đáp án:** Vì hai danh sách ngoài khác nhau nhưng các ô của chúng có thể cùng tham chiếu đến một danh sách con. Sửa nội dung đối tượng con được nhìn thấy qua cả hai tham chiếu.

### Bài 6

Một thuật toán chia mảng cân bằng qua \(\log n\) mức. Ở mỗi mức, tổng độ dài các lát cắt được sao chép là \(O(n)\). Tổng lượng dữ liệu sao chép qua toàn bộ quá trình có cận nào?

**Đáp án:** \(O(n\log n)\), vì mỗi mức sao chép tổng cộng \(O(n)\) phần tử và có \(O(\log n)\) mức. Đây là lượng cấp phát tích lũy; bộ nhớ đỉnh cần phân tích riêng theo vòng đời các vùng dữ liệu.

## 21. Kết luận

Lát cắt có thể là view chia sẻ dữ liệu hoặc bản sao tạo vùng lưu trữ mới. View thường giảm chi phí tạo đoạn và tránh sao chép phần tử, nhưng có thể tạo aliasing, cho phép sửa dữ liệu gốc và giữ vùng nhớ lớn sống lâu hơn dự kiến. Copy tạo dữ liệu độc lập hơn nhưng cần thời gian và bộ nhớ tỷ lệ với kích thước đoạn; bản sao nông còn có thể tiếp tục chia sẻ các đối tượng con.

Khi phân tích thuật toán, hãy xác định ngữ nghĩa thực tế của API, số phần tử được sao chép, chi phí duyệt, quyền sửa và vòng đời vùng dữ liệu. Đếm tổng độ dài các lát cắt trong toàn bộ chương trình để phát hiện chi phí tích lũy, và tách riêng bộ nhớ đầu ra, phụ trợ cùng dữ liệu dùng chung. Nhờ vậy, ta có thể chọn giữa truyền biên, view và copy dựa trên yêu cầu về hiệu năng, tính độc lập và quản lý bộ nhớ.
