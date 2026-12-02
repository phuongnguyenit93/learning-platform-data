# Mảng động, dung lượng dự phòng và chi phí mở rộng

> **Chương:** Cấu trúc dữ liệu  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi viết `items.append(value)`, ta thường coi đó là thao tác đơn giản: đưa một phần tử vào cuối danh sách. Nhưng bộ nhớ máy tính không tự mở rộng một vùng liên tiếp vô hạn. Nếu các phần tử đang được lưu trong một vùng nhớ đã kín, cấu trúc dữ liệu phải tìm vùng mới đủ lớn, **sao chép hoặc di chuyển những phần tử cũ**, rồi thêm phần tử mới. Một lần thêm có thể rẻ, nhưng một lần khác có thể tốn thời gian tỉ lệ với số phần tử đã có.

**Mảng động (dynamic array, resizable array)** giải quyết vấn đề này bằng cách phân biệt **số phần tử đang sử dụng** với **dung lượng đã cấp phát**. Nó thường dành trước một số ô trống để tránh phải cấp phát lại sau mỗi lần thêm. Cơ chế tưởng như nhỏ này dẫn tới một ý tưởng quan trọng trong phân tích thuật toán: **chi phí khấu hao (amortized cost)** — một thao tác có thể đắt trong trường hợp riêng lẻ, nhưng cả một dãy thao tác vẫn có tổng chi phí thấp.

Bài học tập trung vào cách mảng động vận hành, phân tích tăng/giảm dung lượng, lựa chọn hệ số tăng, bộ nhớ dự phòng, những phép toán không được bảo đảm nhanh, và tác động tới con trỏ, hiệu năng, hệ điều hành và ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mảng có kích thước cố định**, **mảng động**, **danh sách liên kết** và cách nhìn trừu tượng của một dãy có thể thay đổi độ dài.
2. Giải thích ý nghĩa và bất biến của `size`, `capacity`, vùng dữ liệu đang dùng và vùng ô chưa sử dụng.
3. Mô phỏng từng bước phép `append`: thêm vào ô còn trống hoặc cấp phát vùng lớn hơn rồi di chuyển dữ liệu.
4. Phân tích đúng sự khác biệt giữa **\(O(1)\) trong trường hợp thường gặp/khấu hao** và **\(O(n)\) trong trường hợp xấu nhất** của một lần thêm.
5. Chứng minh tổng chi phí thêm n phần tử là \(O(n)\) khi dung lượng tăng theo một hệ số nhân cố định lớn hơn 1, với các giả định thích hợp.
6. So sánh các chiến lược tăng **một ô**, **gấp đôi**, **khoảng 1,5 lần**, **reserve trước**, và **giảm dung lượng khi thưa**.
7. Hiểu ảnh hưởng của việc mở rộng lên **tham chiếu/con trỏ/iterator**, tính liên tiếp của vùng nhớ, độ trễ đột biến và giới hạn RAM.
8. Chọn cấu trúc dữ liệu và cấu hình dung lượng phù hợp cho các bài toán như thu thập sự kiện, xử lý batch, hàng đợi và truy vấn dữ liệu.

## 2. Từ mảng cố định đến mảng động

### 2.1. Mảng cố định có gì thuận lợi?

Trong một **mảng lưu liên tiếp**, các phần tử có cùng kích thước lưu trữ hoặc các ô chứa tham chiếu có kích thước cố định được đặt theo chỉ số. Với mô hình bộ nhớ địa chỉ hóa, vị trí phần tử i có thể được xác định từ địa chỉ bắt đầu và độ rộng mỗi ô:

\[
\operatorname{address}(i)
=\operatorname{base}+i\cdot w,
\]

với \(w\) là kích thước mỗi ô. Vì vậy truy cập theo chỉ số thường có thời gian **\(O(1)\)** trong mô hình RAM khi chỉ số hợp lệ. Vùng nhớ liên tiếp cũng có lợi cho **tính cục bộ cache (cache locality)** khi duyệt tuần tự.

Nhược điểm: một vùng cấp phát cố định không thể tự tăng số ô ngay tại chỗ nếu phía sau đã có dữ liệu khác hoặc bộ cấp phát không mở rộng được. Nếu chương trình cần nhiều ô hơn, có thể phải **tạo vùng mới và chuyển nội dung**.

### 2.2. Mảng động bổ sung điều gì?

Mảng động giữ một vùng lưu trữ có **dung lượng hiện tại** và cho phép **độ dài logic** tăng hoặc giảm. Một mô hình khái niệm:

~~~text
size = 4, capacity = 8

Index:   0    1    2    3    4    5    6    7
       +----+----+----+----+----+----+----+----+
Value: | A  | B  | C  | D  |    |    |    |    |
       +----+----+----+----+----+----+----+----+
         \___________/      \_______________/
         4 ô có phần tử       4 ô dung lượng dự phòng
~~~

- **`size` (độ dài logic):** số phần tử hiện thuộc dãy; trong ví dụ là 4.
- **`capacity` (sức chứa đã cấp):** số ô lưu trữ có thể dùng mà **chưa cần cấp phát lại**; trong ví dụ là 8.
- **`capacity - size` (dung lượng dự phòng):** số vị trí trống dành cho các lần thêm tiếp theo; trong ví dụ là 4.
- **Vùng đang sử dụng:** các chỉ số từ `0` đến `size-1`.
- **Vùng dự phòng:** các chỉ số từ `size` đến `capacity-1`, **không phải phần tử hợp lệ của dãy**.

Một bất biến nền tảng là:

\[
0\le\texttt{size}\le\texttt{capacity}.
\]

Chỉ những chỉ số \(\;0\le i<\texttt{size}\;\) là hợp lệ đối với thao tác truy cập phần tử trong dãy. Việc vùng cấp phát còn trống không có nghĩa ứng dụng được phép đọc một “phần tử có sẵn” ở vị trí `size`.

### 2.3. Mảng động không phải danh sách liên kết

| Thuộc tính | Mảng động | Danh sách liên kết đơn |
| --- | --- | --- |
| Cách lưu | Các ô liên tiếp theo mô hình | Nhiều nút liên kết bằng con trỏ |
| Truy cập phần tử thứ i | \(O(1)\) | \(O(i)\) nếu đi từ đầu |
| Thêm cuối | Thường \(O(1)\) khấu hao với chiến lược tăng hình học | \(O(1)\) nếu duy trì con trỏ cuối |
| Chèn vào giữa | \(O(n)\) do dịch chuyển phần tử | \(O(1)\) **khi đã có vị trí nút cần chèn**; tìm nút thường \(O(n)\) |
| Bộ nhớ | Dự phòng một phần dung lượng; ít metadata trên mỗi ô theo mô hình | Mỗi nút cần thêm con trỏ/metadata |
| Tính cục bộ cache | Thường tốt khi duyệt tuần tự | Thường kém hơn do nút rải rác |
| Ảnh hưởng của mở rộng | Có thể di chuyển toàn bộ vùng lưu | Không cần di chuyển toàn bộ nút để thêm một nút |

Không nên kết luận “danh sách liên kết luôn nhanh khi chèn” mà quên **chi phí tìm đúng nút** và **chi phí cấp phát bộ nhớ cho từng nút**. Cũng không nên kết luận “mảng động luôn tốt hơn” trong mọi bài toán: thao tác ở đầu dãy và yêu cầu giữ tham chiếu ổn định có thể dẫn tới lựa chọn khác.

### 2.4. Kiểu dữ liệu và ô lưu trữ

Trong C++ `std::vector<int>`, các phần tử kiểu `int` được giữ liên tiếp dưới các quy tắc của container. Trong Python, `list` ở các triển khai thông dụng không phải một mảng giá trị số nguyên unboxed; nó giữ **tham chiếu đến đối tượng**. Vì vậy:

- Một mảng động chứa số nguyên 64-bit liên tiếp có thể dùng khoảng **8 byte/ô dữ liệu thô**, chưa kể metadata/allocator.
- Một `list` Python chứa n số nguyên có thể phải giữ **n tham chiếu** cộng thêm vùng nhớ của các đối tượng số nguyên, tùy cách tạo và chia sẻ đối tượng.
- Đối với cấu trúc có phần tử lớn, **sao chép/di chuyển phần tử** có thể tốn chi phí khác nhiều so với sao chép n con trỏ.

Khi phân tích độ phức tạp, ta thường coi một phép di chuyển ô có chi phí hằng số; khi đo hiệu năng thật, phải nêu rõ **phần tử là gì** và **chi phí di chuyển thực tế**.

## 3. Ba đại lượng quan trọng: size, capacity và số lần cấp phát

### 3.1. Bất biến biểu diễn

Một triển khai mảng động có thể giữ các trường:

~~~text
data      = vùng nhớ có capacity ô
size      = số phần tử đang có
capacity  = số ô đã cấp

Invariant:
  0 <= size <= capacity
  data[0 : size]  là các phần tử hợp lệ, theo đúng thứ tự dãy
  data[size : capacity] là vùng dự phòng, chưa có phần tử logic
~~~

Với ngôn ngữ quản lý đối tượng thủ công như C++, cần phân biệt **bộ nhớ thô được cấp phát** với **đối tượng đã được xây dựng (constructed)**. Những ô dự phòng có thể chỉ là vùng lưu trữ chưa có đối tượng phần tử; không được đọc hay hủy chúng như những phần tử đã được xây dựng.

Sau khi gọi `append(x)`, nếu thành công:

\[
\begin{aligned}
\texttt{size}_{\mathrm{new}}&=\texttt{size}_{\mathrm{old}}+1,\\
\texttt{data}_{\mathrm{new}}[i]&=\texttt{data}_{\mathrm{old}}[i]
\quad(0\le i<\texttt{size}_{\mathrm{old}}),\\
\texttt{data}_{\mathrm{new}}[\texttt{size}_{\mathrm{old}}]&=x.
\end{aligned}
\]

Vùng bộ nhớ vật lý có thể đổi khi mở rộng, nhưng **thứ tự giá trị logic** phải được giữ.

### 3.2. Dung lượng dự phòng không phải dữ liệu mất đi

Giả sử `size=5`, `capacity=8`. Ba ô dự phòng có thể được dùng trong ba lần thêm tiếp theo mà không phải mở rộng. Nếu xóa hai phần tử cuối, `size=3` nhưng `capacity` có thể **vẫn là 8**. Điều đó thường có chủ đích: giữ vùng nhớ để những lần thêm sau không phải cấp phát lại.

Nói “mảng có dung lượng 8” **không đồng nghĩa** “mảng đang có 8 phần tử”. Sai lầm này dẫn tới lỗi đọc ô chưa khởi tạo hoặc tính cả phần tử không thuộc dãy.

### 3.3. `capacity` có thể là thông tin không công khai

Một API có thể cho phép xem `len` nhưng không cung cấp `capacity` ổn định; ngay cả khi có công cụ đo kích thước bộ nhớ, không thể tự suy chính xác số ô dự phòng nếu không biết layout đối tượng. Chẳng hạn:

- C++ `std::vector` cung cấp `size()`, `capacity()` và `reserve()`.
- Java `ArrayList` công khai `size()` và `ensureCapacity(...)`, nhưng không cung cấp phương thức `capacity()` tiêu chuẩn như `std::vector`.
- Python `list` công khai `len(...)`, nhưng **không có thuộc tính `capacity` được bảo đảm trong giao diện ngôn ngữ**.

Vì vậy các ví dụ mô phỏng với `capacity=1,2,4,8,...` là **mô hình minh họa có quy tắc đã chọn**, không phải khẳng định mọi thư viện thực thi đúng chuỗi dung lượng ấy.

## 4. Một lần append diễn ra thế nào?

### 4.1. Khi còn dung lượng dự phòng

Nếu `size < capacity`, hệ thống đã có chỗ cho phần tử mới:

~~~text
Trước: size=3, capacity=4
          [A][B][C][ ]

append(D):
          [A][B][C][D]

Sau:   size=4, capacity=4
~~~

Thao tác lý tưởng gồm **ghi phần tử vào ô số size** rồi **tăng size**. Theo mô hình ô có chi phí thao tác hằng số, thời gian là **\(O(1)\)**, không cần di chuyển các phần tử trước đó.

Trong hiện thực thật, việc xây dựng phần tử, cấp phát đối tượng được tham chiếu, kiểm tra ngoại lệ hoặc đồng bộ có thể ảnh hưởng chi phí. Nhưng cơ chế cấp phát **vùng chứa mảng** không cần thay đổi trong trường hợp còn ô dự phòng.

### 4.2. Khi vùng chứa đã kín

Nếu `size == capacity`, muốn thêm phải có vùng đủ chỗ. Một chiến lược phổ biến là:

1. Tính dung lượng mới, ví dụ \(\max(1,2\cdot\texttt{capacity})\).
2. Yêu cầu cấp phát một vùng mới có dung lượng ấy.
3. Sao chép/di chuyển các phần tử đang có sang vùng mới theo thứ tự.
4. Đặt phần tử mới vào cuối phần đã sử dụng.
5. Giải phóng vùng cũ theo quy tắc quản lý bộ nhớ.
6. Cập nhật thông tin vùng chứa, capacity và size khi thao tác thành công.

~~~text
Trước: size=4, capacity=4
          [A][B][C][D]
                   |
                   | append(E)
                   v
Cấp vùng mới capacity=8:
          [A][B][C][D][E][ ][ ][ ]

Sau:   size=5, capacity=8
~~~

Một lần mở rộng có thể cần **di chuyển 4 phần tử cũ** và ghi **1 phần tử mới**. Với n phần tử cũ và thao tác di chuyển có chi phí hằng số, chi phí lần append gây mở rộng là **\(\Theta(n)\)**; vậy **không được nói mọi lần append đều tốn \(O(1)\) trong trường hợp xấu nhất**.

### 4.3. Mở rộng tại chỗ có thể xảy ra nhưng không được dựa vào

Một số bộ cấp phát có thể mở rộng một vùng tại chỗ khi còn không gian liền kề, hoặc triển khai có cách tái sử dụng vùng nhớ. Tuy nhiên, **bảo đảm hiệu năng** của mảng động thường được phân tích theo trường hợp **phải di chuyển nội dung**. Không nên dựa vào may mắn của allocator để thiết kế một deadline thời gian thực.

Nếu việc yêu cầu cấp phát thất bại, chương trình phải xử lý **lỗi hết bộ nhớ**, exception hoặc chính sách dừng tiến trình. “Mảng động có thể tăng theo lý thuyết” **không đồng nghĩa** thiết bị vật lý có RAM vô hạn.

### 4.4. Ví dụ theo từng lần thêm

Giả sử khởi tạo mảng rỗng với `capacity=1`, và cứ đầy là **gấp đôi**. Sau mỗi lần `append`:

| Lần thêm | Size sau thêm | Capacity sau thêm | Có mở rộng? | Số phần tử cũ phải chuyển |
| ---: | ---: | ---: | --- | ---: |
| 1 | 1 | 1 | Không | 0 |
| 2 | 2 | 2 | Có, 1 → 2 | 1 |
| 3 | 3 | 4 | Có, 2 → 4 | 2 |
| 4 | 4 | 4 | Không | 0 |
| 5 | 5 | 8 | Có, 4 → 8 | 4 |
| 6 | 6 | 8 | Không | 0 |
| 7 | 7 | 8 | Không | 0 |
| 8 | 8 | 8 | Không | 0 |
| 9 | 9 | 16 | Có, 8 → 16 | 8 |

Các lần mở rộng **thưa dần theo số lần thêm tuyệt đối**: sau khi capacity tăng từ 8 lên 16, có thể thêm nhiều phần tử liên tiếp trước khi cần mở rộng tiếp. Đây là nguồn gốc của chi phí khấu hao tốt.

## 5. Vì sao append được gọi là O(1) khấu hao?

### 5.1. Ba cách hiểu khác nhau về chi phí

Đọc một phát biểu “`append` là \(O(1)\)” cần hỏi người viết đang nói về **trường hợp nào**:

- **Trường hợp tốt nhất:** đã có ô dự phòng, chỉ ghi phần tử mới, nên \(O(1)\) theo mô hình ô.
- **Trường hợp xấu nhất của một lời gọi:** vùng đã kín, phải di chuyển n phần tử cũ, nên \(O(n)\).
- **Chi phí khấu hao của một dãy append:** với cách tăng dung lượng hình học, **tổng chi phí n lần thêm là \(O(n)\)**, nên trung bình theo dãy thao tác là \(O(1)\) **cho mỗi append**.

**Khấu hao (amortized)** khác với **kỳ vọng (expected)**. Chứng minh khấu hao chuẩn không cần giả sử thứ tự thêm là ngẫu nhiên: nó đặt cận cho **tổng chi phí của một dãy thao tác bất kỳ thuộc loại đã phân tích**. Kỳ vọng lại cần một mô hình xác suất cho đầu vào, hàm băm hoặc lựa chọn ngẫu nhiên.

Một lần append gây mở rộng vẫn có thể tốn hàng mili giây trên mảng lớn, dù chi phí khấu hao là \(O(1)\). Vì vậy **khấu hao không đồng nghĩa bảo đảm độ trễ từng lời gọi**, nhất là trong hệ thống thời gian thực.

### 5.2. Chứng minh bằng phương pháp tổng hợp (aggregate method)

Giả sử mảng rỗng có `capacity = 1`; chỉ thực hiện n lần append; khi đầy thì gấp đôi; mỗi lần ghi hoặc di chuyển **một ô** được tính là một đơn vị chi phí.

Có **n lần ghi phần tử mới**. Các lần phải sao chép phần tử cũ chỉ xảy ra tại các dung lượng:

\[
1,\ 2,\ 4,\ 8,\ldots,2^k,
\]

với dung lượng cuối cùng nhỏ hơn n ở lần mở rộng tương ứng. Tổng số lần di chuyển nội dung cũ:

\[
M(n)=1+2+4+\cdots+2^k<2n
\]

cho n ≥ 2; với n = 0 hoặc 1 thì không cần di chuyển. Do đó tổng chi phí trong mô hình:

\[
T(n)\le n+M(n)<3n.
\]

Đồng thời muốn thêm n phần tử thì ít nhất phải ghi n lần, nên tổng chi phí là \(\Theta(n)\). Chia cho n thao tác (n > 0) thu được **chi phí khấu hao \(\Theta(1)\)** cho append.

Kết quả không nói một append bất kỳ có chi phí tối đa 3. Nó nói **cả dãy n append**, tính cả các lần đắt do mở rộng, tốn tổng cộng dưới khoảng 3n thao tác theo mô hình đơn giản.

### 5.3. Trực giác “trả trước” (accounting method)

Hình dung mỗi lần append được thu **3 đơn vị chi phí khấu hao**, mặc dù lúc còn ô dự phòng chỉ cần 1 đơn vị để ghi. Phần còn lại được xem như **tín dụng dành cho việc di chuyển dữ liệu khi mảng đầy**.

Khi mảng từ sức chứa C được nhân đôi thành 2C, phải chuyển C phần tử cũ. Nhưng kể từ lần mở rộng trước, đã có đủ những lần thêm bình thường để dành tín dụng cho các phép di chuyển ấy. Những lần mở rộng càng lớn thì cũng càng xa nhau theo số phần tử mới được thêm.

Đây là **cách phân bổ chi phí trong chứng minh**, không phải chương trình thực sự lưu một ví tiền cho từng phần tử. Ý nghĩa của nó là: thao tác đắt không xuất hiện tùy tiện dày đặc; các thao tác rẻ ở giữa đủ “trả” cho nó trong giới hạn tổng thể.

### 5.4. Chứng minh bằng hàm thế năng (potential method)

Để diễn đạt chính xác hơn, với chiến lược nhân đôi và chỉ append, đặt:

\[
\Phi=\max(0,\ 2\cdot\texttt{size}-\texttt{capacity}).
\]

Hàm thế năng không âm, thể hiện một lượng **chi phí dành trước** tăng dần khi vùng lưu trữ tiến gần trạng thái đầy. Chi phí khấu hao của thao tác i được định nghĩa:

\[
\widehat{c_i}
=c_i+\Phi_i-\Phi_{i-1},
\]

trong đó \(c_i\) là chi phí thực tế tính theo số phép ghi/chuyển ô.

**Trường hợp chưa đầy:** append ghi 1 ô; size tăng 1, capacity không đổi. Thế năng tăng **không quá 2**, nên:

\[
\widehat c_i\le1+2=3.
\]

**Trường hợp đã đầy:** trước append, `size = capacity = C`. Thế năng trước là \(\Phi_{\mathrm{old}}=C\). Mở rộng thành 2C, chuyển C ô, ghi phần tử mới; size mới C+1, nên:

\[
\begin{aligned}
c_i &= C+1,\\
\Phi_{\mathrm{new}}
&=\max(0,\ 2(C+1)-2C)=2,\\
\widehat c_i
&=(C+1)+(2-C)=3.
\end{aligned}
\]

Vậy mọi append có **chi phí khấu hao không quá 3** trong mô hình này, dù có append có chi phí thực tế \(C+1\) rất lớn. Cộng qua n thao tác:

\[
\sum_{i=1}^{n}c_i
=\sum_{i=1}^{n}\widehat c_i
+\Phi_0-\Phi_n
\le3n+\Phi_0.
\]

Với mảng rỗng `capacity=1`, \(\Phi_0=0\) và \(\Phi_n\ge0\), suy ra tổng chi phí thực tế \(\le3n\). Phương pháp thế năng hữu ích cả khi phân tích các cấu trúc khác có thao tác đắt thỉnh thoảng như stack có giảm kích thước, bảng băm và một số chiến lược tái cân bằng.

### 5.5. Điều kiện của kết quả khấu hao

Chứng minh trên **không áp dụng nguyên xi** cho mọi API mang tên `append`. Nó dựa vào:

1. Dãy gồm các lần append theo mô hình, bắt đầu từ dung lượng hữu hạn.
2. Khi đầy, dung lượng tăng theo quy tắc nhân đôi.
3. Mỗi lần di chuyển một ô có chi phí hằng số theo mô hình.
4. Không có các thao tác phá chiến lược giữa chừng như buộc thu nhỏ còn đúng size sau mỗi lần thêm.
5. Cấp phát được vùng mới và không vượt giới hạn kích thước biểu diễn.

Nếu phần tử là đối tượng có phép copy hoặc destructor đắt theo kích thước dữ liệu bên trong, chi phí di chuyển không thể tự coi là 1 đơn vị. Nếu quá trình cấp phát gặp paging hoặc chờ khóa, độ trễ thật có thể khác mô hình. **Chứng minh Big-O mô tả mô hình đã chọn**; cần benchmark để hiểu môi trường thực tế.

## 6. Tại sao không tăng capacity đúng một ô mỗi lần?

### 6.1. Chiến lược cộng một

Giả sử khởi tạo `capacity=0` và mỗi khi đầy chỉ tăng đúng **1 ô**:

~~~text
Append lần 1: chuyển 0 ô cũ
Append lần 2: chuyển 1 ô cũ
Append lần 3: chuyển 2 ô cũ
Append lần 4: chuyển 3 ô cũ
...
Append lần n: chuyển n-1 ô cũ
~~~

Tổng số lần chuyển phần tử cũ là:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Thêm n phần tử tốn \(\Theta(n^2)\) công việc theo mô hình đơn giản, nên chi phí khấu hao mỗi lần append là \(\Theta(n)\) theo độ dài dãy. Ta tiết kiệm lượng ô dự phòng tối đa, nhưng phải trả giá bằng **quá nhiều lần cấp phát và sao chép**.

Một chiến lược tăng **một số ô cố định d** khi đầy cũng có tổng chi phí sao chép bậc \(\Theta(n^2/d)\) với d cố định và n đủ lớn, vẫn có bậc \(\Theta(n^2)\) theo n. Đó là lý do tăng **theo lượng cộng cố định** không phù hợp làm quy tắc chung cho mảng động kích thước không biết trước.

### 6.2. Chiến lược nhân theo hệ số g > 1

Giả sử capacity tăng từ C thành xấp xỉ \(gC\), với hằng số **\(g>1\)**, có làm tròn để luôn tăng ít nhất một ô. Các lần mở rộng có dung lượng:

\[
C_0,\quad gC_0,\quad g^2C_0,\quad\ldots
\]

nên số lần mở rộng để đạt n phần tử là **\(O(\log_g n)\)**, thay vì \(O(n)\) đối với tăng từng ô. Tổng số ô cũ phải chuyển tạo thành cấp số nhân; với g cố định lớn hơn 1:

\[
C_0+gC_0+g^2C_0+\cdots
=O\left(\frac{n}{g-1}\right)
=O(n).
\]

Do đó append vẫn có chi phí **\(O(1)\) khấu hao** với hệ số g cố định, nếu chi phí di chuyển ô hằng số. Nhưng **hằng số ẩn** có thể khác nhiều: g càng gần 1 thì số lần mở rộng và công việc di chuyển có xu hướng tăng.

Khi xét chính xác các dung lượng nhỏ, quy tắc làm tròn \(\lceil gC\rceil\), \(\lfloor gC\rfloor\) hoặc `max(C+1,...)` có thể làm dãy tăng khác nhau. Vì vậy công thức hình học là **mô hình tiệm cận**, không phải bảng capacity cứng cho mọi thư viện.

### 6.3. Đánh đổi dung lượng dự phòng

Ngay sau khi từ C ô mở rộng lên gần gC rồi thêm phần tử thứ C+1, có xấp xỉ:

\[
\text{unused}\approx gC-(C+1)\approx(g-1)C.
\]

Tỷ lệ ô chưa sử dụng trên tổng capacity ngay sau mở rộng xấp xỉ:

\[
\frac{\text{unused}}{\text{capacity}}
\approx\frac{g-1}{g}.
\]

Ví dụ **gấp đôi** (\(g=2\)) có thể để gần **50% ô dự phòng ngay sau mở rộng**; tăng khoảng **1,5 lần** có thể để gần **33%** trong tình huống tương tự. Khi size tăng dần mà chưa mở rộng tiếp, tỷ lệ dự phòng giảm dần về 0.

Đây là tỷ lệ **số ô trong vùng cấp phát**, không phải phần trăm tổng RAM của tiến trình. Tổng RAM còn có các đối tượng phần tử, bộ cấp phát, stack, code, bộ nhớ hệ điều hành và dữ liệu khác.

### 6.4. So sánh các chính sách tăng

| Chính sách | Số lần mở rộng đến n | Tổng chuyển ô cũ theo mô hình | Dự phòng sau mở rộng | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Tăng 1 ô | \(\Theta(n)\) | \(\Theta(n^2)\) | Rất ít | Tiết kiệm ô nhưng quá nhiều chuyển dữ liệu |
| Tăng d ô cố định | \(\Theta(n/d)\) | \(\Theta(n^2/d)\) | Tối đa khoảng d ô | Phù hợp chỉ khi n bị giới hạn nhỏ hoặc d được chọn theo workload |
| Nhân khoảng 1,5 | \(O(\log n)\) | \(O(n)\) | Có nhưng ít hơn nhân 2 theo tỷ lệ | Ít RAM dự phòng hơn, chuyển dữ liệu thường nhiều hơn |
| Nhân 2 | \(O(\log n)\) | \(O(n)\) | Gần nửa capacity ngay sau mở rộng | Ít lần mở rộng hơn, dự phòng lớn hơn |
| Biết trước n và reserve ≥ n | Có thể không mở rộng khi append đủ n phần tử | Không phải chuyển vì mở rộng sau reserve | Tùy mức dự báo | Tốt khi kích thước cuối được biết đáng tin |

Không có hệ số duy nhất tối ưu cho mọi ngôn ngữ hoặc workload. Hệ số tăng ảnh hưởng **độ trễ của lần mở rộng**, **RAM giữ lại**, **đỉnh RAM tạm thời** và **chi phí allocator**. Nhiều thư viện còn dùng quy tắc phụ thuộc kích thước hoặc nền tảng, không phải một giá trị g cố định.

### 6.5. Đỉnh bộ nhớ khi cấp phát lại

Trước khi giải phóng vùng cũ, có thể cần giữ **cả vùng cũ và vùng mới** trong một khoảng thời gian. Nếu vùng cũ có C ô và vùng mới có khoảng gC ô, chỉ tính phần lưu trữ ô thì đỉnh tạm thời có thể tới:

\[
(1+g)C\cdot w\ \text{byte},
\]

với w là kích thước ô. Với g = 2, trường hợp này tương ứng **3C ô** tồn tại cùng lúc, chưa kể metadata và vùng làm việc khác.

Không phải mọi allocator đều có cùng đỉnh này: một số trường hợp có thể mở rộng tại chỗ hoặc xử lý chuyển vùng khác nhau. Tuy nhiên, khi chạy trên thiết bị có **RAM rất chặt**, việc có đủ RAM cho vùng cuối cùng **không bảo đảm** có đủ RAM cho thời điểm tái cấp phát.

## 7. Xóa phần tử và thu nhỏ: làm sai chiến lược có thể gây rung lắc

### 7.1. Pop cuối thường không cần thu nhỏ ngay

Giả sử `size=5`, `capacity=8`. Khi thực hiện `pop_back`, một chính sách hợp lý là hủy/loại phần tử cuối, giảm size còn 4 và **giữ capacity=8**. Trong mô hình ô và destructor hằng số, phép pop cuối là **\(O(1)\)**, không cần di chuyển các phần tử trước đó.

Nhưng nếu chương trình luôn đòi `capacity == size` sau mỗi lần xóa, nó có thể tái cấp phát một vùng nhỏ hơn rồi chuyển toàn bộ phần tử còn lại; pop cuối sẽ không còn rẻ.

### 7.2. Thu nhỏ quá sớm gây thrashing

Một quy tắc có vấn đề: **gấp đôi khi đầy, giảm một nửa khi size xuống còn một nửa capacity**. Xét trạng thái có `size=2, capacity=2`:

~~~text
append(x): mảng đầy → mở rộng 2 → 4, size thành 3, chuyển 2 ô.
pop():      size từ 3 → 2, chạm ngưỡng bằng nửa 4 → thu 4 → 2,
            có thể phải chuyển 2 ô.
append(x): lại mở rộng 2 → 4, chuyển 2 ô.
pop():      lại thu 4 → 2, chuyển 2 ô.
...
~~~

Chỉ hai thao tác luân phiên đã có thể kích hoạt **cấp phát và sao chép liên tục**. Với vùng lớn, mỗi thao tác có thể gây \(\Theta(n)\) công việc, làm mất lợi ích khấu hao mong đợi.

### 7.3. Tạo khoảng cách giữa ngưỡng tăng và ngưỡng giảm

Một chiến lược minh họa:

- **Tăng:** khi cần thêm mà `size == capacity`, nhân đôi capacity.
- **Giảm:** sau xóa, chỉ khi \(\texttt{size}\le\texttt{capacity}/4\), giảm capacity xuống khoảng một nửa, nhưng không xuống dưới dung lượng tối thiểu.

Sau khi từ C ô thu còn C/2 ô khi size xấp xỉ C/4, vùng lưu trữ mới **mới chỉ đầy khoảng một nửa**. Muốn phải tăng lại cần một lượng đáng kể thao tác thêm; muốn giảm tiếp cũng phải xóa thêm một lượng đáng kể. Hai ngưỡng cách xa nhau tạo **hysteresis** và tránh rung lắc bởi vài thao tác append/pop.

Với mô hình chuẩn của stack động nhân đôi khi đầy và thu một nửa khi chỉ còn một phần tư, có thể chứng minh chuỗi m thao tác append/pop có **tổng chi phí \(O(m)\)** theo các giả định về ô và cấp phát; tức mỗi thao tác có **chi phí khấu hao \(O(1)\)**. Chứng minh có thể dùng hàm thế năng phụ thuộc mức độ đầy của mảng; không được lấy chứng minh “chỉ append” ở mục 5 rồi mặc nhiên áp dụng cho mọi chiến lược thu nhỏ.

### 7.4. Thu nhỏ còn có thể không cần thiết

Trong nhiều ứng dụng, sau khi xóa dữ liệu, mảng sẽ sớm đầy trở lại. Giữ capacity có thể là lựa chọn tốt hơn giảm ngay. Khi đã biết cấu trúc sẽ ít được dùng về sau, ứng dụng có thể **chủ động giải phóng bớt**, nhưng nên xem đặc tả API có bảo đảm giảm dung lượng thật hay chỉ coi đó là một **yêu cầu tối ưu hóa**.

Ví dụ, trong C++ `std::vector::shrink_to_fit()` chỉ là **yêu cầu thu nhỏ không ràng buộc**, thư viện không bắt buộc giảm capacity. Với những ngôn ngữ có garbage collector, việc bỏ tham chiếu tới một vùng nhớ cũng không bảo đảm **RAM được trả ngay cho hệ điều hành**. Cần phân biệt khả năng tái sử dụng trong tiến trình và lượng RAM quan sát ở hệ điều hành.

## 8. Bảng độ phức tạp của các thao tác mảng động

Để hiểu mảng động, không nên chỉ nhớ “append \(O(1)\)”. Tính chất **truy cập theo chỉ số** và **các phép chèn/xóa** cũng quan trọng.

| Thao tác | Thời gian điển hình theo mô hình | Trường hợp cần chú ý | Nguyên nhân |
| --- | --- | --- | --- |
| Đọc/ghi `a[i]` hợp lệ | \(O(1)\) | Có kiểm tra biên; chi phí phần tử có thể không hằng | Tính trực tiếp vị trí ô |
| Đọc `size`, `capacity` nếu API có | \(O(1)\) | Không phải API nào cũng công khai capacity | Trường metadata |
| `append(x)` | \(O(1)\) **khấu hao** với tăng hình học | \(O(n)\) khi phải di chuyển n phần tử | Thỉnh thoảng mở rộng |
| `pop_back()` không thu nhỏ | \(O(1)\) | Destructor/GC có thể tốn thêm chi phí | Bỏ ô cuối và giảm size |
| `pop_back()` có thu nhỏ hợp lý | \(O(1)\) **khấu hao** trong chính sách được chứng minh | \(O(n)\) ở lần thu nhỏ | Di chuyển phần tử khi đổi vùng |
| Chèn tại đầu | \(O(n)\) | Dù còn capacity | Dịch chuyển n phần tử sang phải |
| Chèn tại vị trí i | \(O(n-i)\) khi không cần mở rộng | Có thể \(O(n)\) vì mở rộng | Dịch phần hậu tố |
| Xóa tại vị trí i | \(O(n-i-1)\) khi không thu nhỏ | Có thể \(O(n)\) do thu nhỏ | Dịch phần hậu tố sang trái |
| Xóa hết nội dung | Thường \(O(n)\) với phần tử cần hủy | Chính sách giữ/giải phóng capacity khác nhau | Hủy hoặc bỏ các tham chiếu |
| Duyệt n phần tử | \(O(n)\) | Chi phí xử lý mỗi phần tử tính thêm | Phải truy cập n ô |
| Tìm giá trị không có chỉ mục | \(O(n)\) trường hợp xấu nhất | Dừng sớm nếu thấy giá trị | Kiểm tra lần lượt |
| Sắp xếp | Phụ thuộc thuật toán và thư viện | Không phải thao tác nguyên thủy của mảng động | So sánh và hoán đổi/di chuyển |
| `reserve(k)` nếu được hỗ trợ | \(O(n)\) khi phải cấp phát lại | Có thể không làm gì nếu k ≤ capacity | Di chuyển các phần tử hiện tại |

Các cận trong bảng dùng mô hình **mỗi thao tác đọc/ghi/di chuyển một ô có chi phí hằng số** và bỏ qua chi phí đặc biệt của phần tử. Trong thực tế, có thể cần thêm chi phí **cấp phát, destructor, phép sao chép/move và xử lý ngoại lệ**.

### 8.1. Tại sao chèn đầu vẫn O(n) dù còn chỗ?

Giả sử:

~~~text
Trước: [A][B][C][ ][ ]   size=3, capacity=5
Chèn X vào chỉ số 0:
       [X][A][B][C][ ]   size=4, capacity=5
~~~

Để giữ đúng thứ tự logic của A, B và C, các phần tử cũ phải dời sang phải. Có 3 phần tử cần chuyển. Nếu chèn vào vị trí i của mảng dài n, cần dời \(\;n-i\;\) phần tử. Nếu i = 0, đó là n phần tử; nếu i = n (chèn cuối), không có hậu tố cần dịch.

Vì vậy:

- Mảng động thích hợp khi **truy cập ngẫu nhiên**, duyệt tuần tự và **thêm cuối** là thao tác chính.
- Nếu liên tục **thêm/xóa đầu**, nên xem cấu trúc **deque**, **circular buffer** hoặc hàng đợi chuyên dụng.
- Nếu thường xuyên chèn giữa, cần cân nhắc mô hình dữ liệu và vị trí chèn; danh sách liên kết có lợi chỉ khi đã có vị trí nút, nhưng truy cập theo chỉ số không nhanh.

### 8.2. Chi phí không gian và trường hợp khởi tạo từ n phần tử

Nếu cấu trúc phải lưu n phần tử trong vùng liên tiếp, cần ít nhất n ô dữ liệu cho phần chứa. Với chiến lược tăng hình học g cố định, capacity thường cùng bậc với size sau khi mảng có phần tử, nên **không gian cấp phát cho ô là \(O(n)\)**. Dung lượng chưa dùng cũng có bậc \(O(n)\) trong trường hợp xấu nhất, dù tỷ lệ trung bình có thể thấp hơn.

Nếu cần thêm một triệu phần tử mà **biết trước kích thước cuối**, cấp phát một vùng đủ lớn ngay từ đầu có thể tránh những lần mở rộng. Nhưng đó có thể là một **đánh đổi bộ nhớ** nếu dự báo quá cao hoặc có nhiều mảng cùng được reserve nhưng ít sử dụng.

### 8.3. Không lẫn `append` với nối hai mảng

`append(x)` thêm **một phần tử**. Nối một dãy k phần tử vào cuối (ví dụ `extend` trong Python) phải tối thiểu xử lý k phần tử, nên không thể gọi toàn bộ thao tác ấy là \(O(1)\) nếu k tăng theo đầu vào. Với chiến lược cấp phát hợp lý, có thể đạt thời gian **\(O(k)\) khấu hao cho k phần tử được thêm**, cộng chi phí mở rộng khi cần.

Nếu nối hai chuỗi hoặc mảng bằng cách **tạo bản sao mới toàn bộ ở mỗi vòng lặp**, tổng chi phí có thể tăng bậc hai. Hãy phân biệt “thêm vào cấu trúc có sức chứa dự phòng” với “tạo ra một đối tượng dãy hoàn toàn mới rồi sao chép toàn bộ”.

## 9. Mô phỏng mảng động bằng Python để quan sát chi phí

### 9.1. Mục tiêu của bộ mô phỏng

Python đã có `list`, nhưng việc quan sát cách mở rộng từ bên ngoài phụ thuộc triển khai. Để học thuật toán, ta có thể xây một **mô hình mảng động riêng** bằng một danh sách đóng vai trò vùng các ô đã cấp phát.

Mô hình sau giữ:

- `_slots`: dãy có độ dài đúng bằng capacity; chỉ số dưới size là phần tử hợp lệ.
- `_size`: số phần tử đang thuộc mảng.
- `_copies`: **số lần di chuyển một ô cũ do tăng capacity**, làm đơn vị chi phí minh họa.
- `_resizes`: số lần cấp phát lại vùng chứa.

Chúng ta dùng một sentinel đặc biệt `_EMPTY` cho ô chưa sử dụng. Nhờ vậy `None` có thể là **phần tử hợp lệ**, không bị nhầm với ô trống. Đây là **bộ mô phỏng để học**, không phải triển khai mảng động hiệu năng cao trong Python; chính danh sách nền của Python vẫn có overhead riêng.

### 9.2. Hiện thực đơn giản

~~~python
_EMPTY = object()


class DynamicArray:
    def __init__(self, initial_capacity: int = 1):
        if initial_capacity < 1:
            raise ValueError("initial_capacity phải >= 1")

        self._slots = [_EMPTY] * initial_capacity
        self._size = 0
        self._copies = 0
        self._resizes = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def copies(self) -> int:
        return self._copies

    @property
    def resizes(self) -> int:
        return self._resizes

    def _grow_to(self, new_capacity: int) -> None:
        if new_capacity < self._size:
            raise ValueError("Dung lượng mới không đủ")
        if new_capacity == self.capacity:
            return

        new_slots = [_EMPTY] * new_capacity
        for i in range(self._size):
            new_slots[i] = self._slots[i]
            self._copies += 1

        self._slots = new_slots
        self._resizes += 1

    def reserve(self, requested_capacity: int) -> None:
        if requested_capacity > self.capacity:
            self._grow_to(requested_capacity)

    def append(self, value) -> None:
        if self._size == self.capacity:
            self._grow_to(2 * self.capacity)

        self._slots[self._size] = value
        self._size += 1

    def get(self, index: int):
        if not (0 <= index < self._size):
            raise IndexError("Chỉ số ngoài vùng dữ liệu")
        return self._slots[index]

    def pop(self):
        if self._size == 0:
            raise IndexError("Không thể pop mảng rỗng")
        self._size -= 1
        value = self._slots[self._size]
        self._slots[self._size] = _EMPTY
        return value

    def to_list(self) -> list:
        return self._slots[:self._size]


arr = DynamicArray()
for number in range(9):
    arr.append(number)

assert arr.size == 9
assert arr.capacity == 16
assert arr.copies == 1 + 2 + 4 + 8
assert arr.resizes == 4
assert arr.to_list() == list(range(9))

arr.append(None)
assert arr.get(9) is None
assert arr.pop() is None
assert arr.capacity == 16  # Pop không tự giảm capacity.
~~~

Đoạn code đặt `_slots` thành một `list` có độ dài cố định theo từng lần tăng. Nó **mô phỏng rõ ràng việc tạo vùng mới và di chuyển ô**; không đại diện cho hàm tăng capacity thật của Python `list.append`. Counter `copies` chỉ đếm thao tác di chuyển tham chiếu trong mô hình, không phải số byte CPU sao chép hoặc thời gian thực thi.

### 9.3. Kiểm tra bất biến trong mỗi bước

Để theo dõi chi phí và vùng dự phòng:

~~~python
def demo_growth(limit: int = 20) -> None:
    arr = DynamicArray()
    print("append", "size", "capacity", "copies", "resizes")

    for i in range(limit):
        arr.append(i)
        assert 0 <= arr.size <= arr.capacity
        assert arr.to_list() == list(range(i + 1))
        print(i + 1, arr.size, arr.capacity, arr.copies, arr.resizes)


demo_growth(9)
~~~

Thử theo dõi các mốc `size=2,3,5,9,17` để thấy mảng mở rộng khi phần tử mới không còn chỗ. Đối với `limit=n`, bộ mô phỏng dùng dung lượng bắt đầu 1 và nhân đôi có tổng số bản sao trước khi n phần tử được thêm **nhỏ hơn 2n**.

### 9.4. Thêm reserve để giảm số lần chuyển

~~~python
normal = DynamicArray()
reserved = DynamicArray()
reserved.reserve(1_000)

for value in range(1_000):
    normal.append(value)
    reserved.append(value)

assert normal.to_list() == reserved.to_list()
assert reserved.size == 1_000
assert reserved.capacity == 1_000
assert reserved.copies == 0
assert normal.copies > 0
~~~

Mô hình đã cấp đủ 1.000 ô trước khi thêm nên **không cần di chuyển phần tử đã lưu** trong 1.000 lần append. Dĩ nhiên việc **cấp phát ban đầu 1.000 ô** vẫn có chi phí về thời gian và RAM; bộ đếm `copies` không đo chi phí cấp phát, nên không được lấy `copies=0` để kết luận `reserve` hoàn toàn miễn phí.

### 9.5. Giới hạn của mô phỏng

Trong chương trình thật:

- Cấp phát có thể thất bại hoặc tạo các vùng tạm thời khác.
- Phần tử có thể cần copy/move/destructor, không chỉ gán một tham chiếu.
- Địa chỉ vùng nhớ có thể thay đổi; tham chiếu/iterator chịu quy tắc riêng.
- Python `list` nền có bộ cấp phát và metadata riêng, không phải một vùng ô “thô” tuyệt đối.
- Hiệu năng phụ thuộc CPU, cache, GC, phần cứng và kích thước dữ liệu.

Vì vậy mô hình này tốt để **chứng minh và đếm số lần di chuyển theo chính sách nhân đôi**, nhưng không nên dùng để benchmark rồi suy hiệu năng `std::vector` hay `ArrayList`.

## 10. Reserve trước: khi nào lợi, khi nào lãng phí?

### 10.1. Ngữ nghĩa cơ bản

Một thao tác `reserve(k)` thường yêu cầu vùng chứa đủ chỗ cho **ít nhất k phần tử** mà chưa phải tái cấp phát trong quá trình thêm cho tới ngưỡng ấy. Đối với một API điển hình:

- Nếu k ≤ capacity hiện tại, không cần tăng.
- Nếu k > capacity hiện tại, có thể cấp phát vùng mới và di chuyển phần tử đang có.
- **Reserve không đổi size**; nó chỉ chuẩn bị dung lượng.
- Những ô mới là **dự phòng**, không được đối xử như phần tử hợp lệ.

Trong C++ `std::vector`, `reserve(k)` có quy tắc đặc thù của container về capacity, ngoại lệ và iterator invalidation. Trong Java/Python, API có sự khác biệt; không nên giả định mọi dãy động đều có cùng phương thức `reserve`.

### 10.2. Vì sao reserve trước cải thiện độ trễ?

Nếu biết chắc sẽ đọc n bản ghi vào một vector, việc chuẩn bị capacity ≥ n ngay từ đầu giúp tránh nhiều lần mở rộng giữa các lượt thêm. Lợi ích thường gồm:

- Giảm số lần gọi allocator.
- Giảm số phần tử phải di chuyển do mở rộng.
- Giảm những **đỉnh độ trễ** trong lúc đang thu thập dữ liệu.
- Giữ ổn định địa chỉ lưu trữ **sau reserve**, miễn không có thao tác gây tái cấp phát.

Nhưng reserve có thể **làm đỉnh RAM tăng** ngay từ đầu, kể cả khi nhiều dữ liệu không bao giờ được thêm. Với hàng trăm nghìn vector nhỏ, dự báo dư mỗi vector vài trăm ô có thể gây lãng phí đáng kể.

### 10.3. Ước lượng điểm hòa vốn

Giả sử việc không reserve dẫn tới tổng cộng m phần tử phải di chuyển, mỗi lần di chuyển tốn trung bình \(c_m\). Reserve ban đầu có thêm chi phí cấp phát hoặc khởi tạo \(c_r\) so với chiến lược thông thường. Lợi ích mô hình hóa:

\[
\Delta T \approx m\,c_m - c_r.
\]

Nếu \(\Delta T>0\) và ngân sách RAM cho phép, reserve có thể đáng giá. Tuy nhiên \(c_m\) thay đổi theo loại phần tử, cache và hệ thống; việc reserve từ sớm cũng có chi phí giữ bộ nhớ lâu hơn. Đây là **mô hình ra quyết định**, không phải công thức đo được sẵn cho mọi môi trường.

### 10.4. Reserve nhiều lần với mức tăng nhỏ có thể phá khấu hao

Một lỗi tinh vi trong C++: gọi `reserve(size()+1)` **trước mỗi lần `push_back`**. Nếu mỗi lần yêu cầu lớn hơn capacity hiện tại đúng một ô, `reserve` có thể ép vector phải mở rộng **đúng một ô**, làm mất chiến lược tăng hình học của container và khiến tổng chi phí sao chép trở thành bậc hai trong trường hợp xấu.

~~~cpp
// Ví dụ KHÔNG nên áp dụng cho mỗi lần thêm:
std::vector<int> bad;
for (int i = 0; i < n; ++i) {
    bad.reserve(bad.size() + 1);
    bad.push_back(i);
}

// Tốt hơn nếu biết n:
std::vector<int> good;
good.reserve(n);
for (int i = 0; i < n; ++i) {
    good.push_back(i);
}
~~~

Nếu không biết n, thường nên **để container tự tăng capacity** theo chính sách triển khai của nó thay vì ép reserve nhiều lần với bước rất nhỏ. Một lần reserve với dự báo hợp lý có thể có ích; reserve lặp quá thường xuyên có thể phản tác dụng.

## 11. C++, Python và Java: cùng ý tưởng, khác hợp đồng API

### 11.1. C++ `std::vector`: size, capacity và reserve

`std::vector<T>` là ví dụ tiêu biểu của mảng động chứa các phần tử `T` liên tiếp. Các phần tử có chỉ số từ 0 đến `size()-1`; `capacity()` là số phần tử mà vùng cấp phát hiện tại có thể chứa trước khi cần tái cấp phát.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> values;
    values.reserve(10);

    assert(values.size() == 0);
    assert(values.capacity() >= 10);

    for (int i = 0; i < 10; ++i) {
        values.push_back(i);
    }

    assert(values.size() == 10);
    assert(values.capacity() >= 10);
    assert(values[0] == 0);
    assert(values[9] == 9);

    values.pop_back();
    assert(values.size() == 9);
}
~~~

Không nên viết `assert(values.capacity() == 10)` sau `reserve(10)` như một kỳ vọng di động giữa các triển khai: hợp đồng cần bảo đảm **ít nhất** dung lượng được yêu cầu. Tương tự, tiêu chuẩn ngôn ngữ **không yêu cầu mọi `std::vector` phải có hệ số tăng đúng bằng 2**.

**Phân biệt `reserve` với `resize`:**

- `reserve(100)`: chuẩn bị capacity ít nhất 100, **không thêm 100 phần tử**.
- `resize(100)`: thay đổi **size thành 100**; có thể xây dựng thêm hoặc hủy phần tử để đạt số lượng đó.

~~~cpp
std::vector<int> a;
a.reserve(100);
assert(a.size() == 0);

a.resize(3);
assert(a.size() == 3);
assert(a[0] == 0);  // int mới được value-initialize thành 0.
~~~

Không được truy cập `a[50]` sau `reserve(100)` nếu size vẫn bằng 3. Đọc hoặc ghi vượt phạm vi phần tử hợp lệ bằng `operator[]` có thể là **hành vi không xác định** theo quy tắc C++; `at(50)` kiểm tra phạm vi và ném `std::out_of_range`.

### 11.2. Tham chiếu, con trỏ và iterator có thể mất hiệu lực

Khi `std::vector` **tái cấp phát (reallocation)**, vùng lưu trữ cũ bị thay thế. Các **con trỏ, tham chiếu và iterator** tới phần tử cũ bị **vô hiệu hóa (invalidated)**. Dù dữ liệu logic còn giữ nguyên, vị trí vật lý có thể khác.

~~~cpp
#include <vector>

void example() {
    std::vector<int> values = {10, 20};

    // reserve được yêu cầu lớn hơn capacity hiện có.
    const auto previous_capacity = values.capacity();
    int* old_address = &values[0];
    values.reserve(previous_capacity + 1);

    // Không dereference old_address ở đây: reallocation đã xảy ra.
    // Hãy lấy lại vị trí từ vector sau khi reserve.
    int* current_address = &values[0];
    // old_address cố ý KHÔNG được sử dụng lại sau reallocation.
    (void)current_address;
}
~~~

Trong ví dụ, `reserve(previous_capacity + 1)` vượt capacity cũ nên phải tái cấp phát nếu lời gọi hoàn tất thành công. Khi đó **không được truy cập vùng cũ qua `old_address`**; con trỏ ấy không còn hợp lệ. Không nên cố xác minh bằng cách so địa chỉ cũ với địa chỉ mới hay dereference con trỏ cũ: hành vi phải được tuân theo hợp đồng container, không phải dựa vào quan sát may rủi.

Một số quy tắc đáng nhớ của `std::vector`:

- `push_back` **nếu tái cấp phát**: vô hiệu hóa tất cả iterator, con trỏ và tham chiếu đến phần tử, kể cả iterator `end()`.
- `push_back` **nếu không tái cấp phát**: các iterator/tham chiếu tới phần tử cũ vẫn hợp lệ, nhưng **iterator `end()` cũ bị vô hiệu hóa**.
- `insert` vào giữa, ngay cả khi không tái cấp phát, có thể vô hiệu hóa iterator/tham chiếu **tại và sau vị trí chèn** theo hợp đồng.
- `erase` làm các iterator/tham chiếu **tại và sau vị trí bị xóa** không còn hợp lệ theo quy tắc tương ứng.

Nếu chương trình giữ một tham chiếu vào phần tử rồi gọi hàm có thể mở rộng vector, phải xem lại vòng đời tham chiếu ấy. Đây là vấn đề **an toàn bộ nhớ**, không chỉ là chi phí \(O(n)\).

### 11.3. Exception safety và kiểu phần tử

Khi vector mở rộng, phần tử có thể được **move** hoặc **copy** sang vùng mới. Với kiểu có hàm khởi tạo copy/move tự định nghĩa, việc chuyển phần tử có thể tốn thời gian, cấp phát hoặc ném ngoại lệ. Các bảo đảm sau ngoại lệ còn phụ thuộc thao tác, thuộc tính của T và ngữ nghĩa container.

Vì vậy:

- Không suy rằng `std::vector<T>` **luôn memcpy toàn bộ byte** cho mọi T.
- Không tự dùng `memcpy` để di chuyển những đối tượng C++ bất kỳ.
- Với API có ngoại lệ, cần biết trạng thái container sau khi thất bại và nghĩa vụ của code gọi.
- Có thể cân nhắc `emplace_back` để xây phần tử tại vị trí đích trong một số trường hợp, nhưng **không tự động loại bỏ chi phí di chuyển phần tử cũ khi reallocation**.

Đối với xử lý thời gian thực hoặc thành phần nhạy cảm cấp phát, cần đo và kiểm soát những thao tác có thể tạo vùng mới, thay vì dựa vào amortized bound như cam kết thời gian đáp ứng tuyệt đối.

### 11.4. Python `list`: dùng như mảng động nhưng không nên gán quy tắc nội bộ

Trong Python:

~~~python
values = []
for x in range(5):
    values.append(x)

assert len(values) == 5
assert values[3] == 3
assert values.pop() == 4
values.insert(0, 99)
assert values == [99, 0, 1, 2, 3]
~~~

Một `list` hỗ trợ truy cập chỉ số hiệu quả, thêm cuối nhanh theo cách triển khai thông dụng và chèn/xóa giữa thường phải dịch các tham chiếu. Tuy vậy:

- **Không có API chuẩn `list.capacity` hoặc `list.reserve`.**
- Quy tắc **over-allocation** của CPython là chi tiết triển khai và có thể thay đổi giữa phiên bản; không phải một cam kết rằng capacity luôn nhân đôi.
- Các cách đo như `sys.getsizeof(list_obj)` không phải “số byte của toàn bộ đồ thị đối tượng được tham chiếu”.
- Python `list` giữ **tham chiếu đến đối tượng**. Việc mảng tham chiếu được cấp phát lại **không có nghĩa các đối tượng được tham chiếu phải đổi định danh**.
- Nhưng **vị trí chỉ số** có thể thay đổi khi chèn hoặc xóa. Một thuật toán lưu “phần tử ở chỉ số 3” không thể giả định chỉ số ấy vẫn chỉ cùng phần tử sau khi chèn đầu.

Với hàng đợi thực hiện nhiều `pop(0)`, thao tác xóa đầu từ `list` có thể phải dịch các phần tử còn lại. Dùng `collections.deque` thường phù hợp hơn khi cần append/pop ở **hai đầu**. Điều đó không biến `deque` thành thay thế hoàn hảo: truy cập ngẫu nhiên phần tử giữa bằng chỉ số không có cùng đặc trưng \(O(1)\) như `list`.

### 11.5. Java `ArrayList`: capacity là chi tiết nội bộ

~~~java
import java.util.ArrayList;

public class Example {
    public static void main(String[] args) {
        ArrayList<String> names = new ArrayList<>();
        names.ensureCapacity(100);

        names.add("An");
        names.add("Binh");
        System.out.println(names.size()); // 2, không phải 100.

        names.trimToSize(); // Yêu cầu giảm storage về kích thước hiện tại.
    }
}
~~~

`ArrayList` là danh sách triển khai bằng mảng có thể thay đổi độ dài. `ensureCapacity` có thể giảm số lần mở rộng khi biết số phần tử cần thêm, nhưng **không làm thay đổi số phần tử logic**. Chiến lược tăng dung lượng nội bộ và overhead phụ thuộc phiên bản/triển khai JVM; không nên giả định hệ số tăng cố định như một hợp đồng chung.

Java `ArrayList` cũng không tự đồng bộ cho các cập nhật đồng thời. Các iterator *fail-fast* thường phát hiện một số thay đổi cấu trúc và ném `ConcurrentModificationException`, nhưng **không phải cơ chế bảo đảm an toàn đồng thời**; cần cách đồng bộ hoặc cấu trúc phù hợp với truy cập nhiều luồng.

### 11.6. Bài học từ sự khác nhau giữa ba ngôn ngữ

| Tiêu chí | C++ `std::vector` | Python `list` | Java `ArrayList` |
| --- | --- | --- | --- |
| Xem size | `size()` | `len(x)` | `size()` |
| Xem capacity chuẩn | `capacity()` | Không có API chuẩn | Không có API `capacity()` chuẩn |
| Chuẩn bị capacity | `reserve(k)` | Không có `reserve` chuẩn | `ensureCapacity(k)` |
| Thêm cuối | `push_back`/`emplace_back` | `append` | `add` |
| Thay đổi số phần tử logic | `resize` | Thêm/xóa/slice và các thao tác tương ứng | Thêm/xóa/clear và các thao tác tương ứng |
| Lưu trữ | Phần tử T liên tiếp, trừ các chuyên biệt hóa cần đọc hợp đồng | Tham chiếu đối tượng theo cách triển khai thường gặp | Tham chiếu đối tượng |
| Hệ số tăng chuẩn tắc | Không có một hệ số cụ thể bắt buộc | Phụ thuộc triển khai | Phụ thuộc triển khai |
| Rủi ro mở rộng | Vô hiệu hóa con trỏ/iterator/tham chiếu theo hợp đồng | Không dùng con trỏ tới vùng chứa qua API Python thông thường; chỉ số có thể thay đổi vì chèn/xóa | Iterator và cập nhật đồng thời cần đúng quy tắc |

**Tên kiểu giống nhau về ý tưởng không bảo đảm cùng hành vi ở ranh giới API, bộ nhớ và concurrency.** Khi lựa chọn cấu trúc dữ liệu, hãy đọc hợp đồng của phiên bản thư viện thực sự đang dùng.

## 12. Mảng động dưới góc nhìn hệ điều hành và phần cứng

### 12.1. Vùng liên tiếp giúp truy cập tuần tự hiệu quả

Trong vòng lặp:

~~~cpp
long long total = 0;
for (int x : values) {
    total += x;
}
~~~

Nếu `values` là `std::vector<int>`, các giá trị thường được duyệt theo thứ tự lưu trữ liên tiếp. CPU và bộ nhớ đệm có thể tận dụng **spatial locality**: một dòng cache chứa nhiều phần tử kề nhau, giúp giảm số lượt nạp bộ nhớ.

Tuy nhiên, kích thước phần tử, cách truy cập, quy tắc vectorization, mức cache và hành vi branch đều ảnh hưởng thời gian thực. Không nên tuyên bố “mảng động luôn nhanh hơn danh sách liên kết đúng X lần” nếu chưa đo trên workload cụ thể.

### 12.2. Cấp phát, heap và phân mảnh

Một chương trình có nhiều mảng động lớn có thể:

- Yêu cầu và giải phóng nhiều khối vùng nhớ trên **heap**.
- Tạo trạng thái có nhiều **khối rời rạc** gây phân mảnh hoặc khó đáp ứng yêu cầu vùng liên tiếp lớn.
- Tăng **đỉnh bộ nhớ** khi sao chép vùng cũ sang vùng mới.
- Kích hoạt xử lý của allocator, hệ điều hành hoặc trình quản lý bộ nhớ.

Mảng động chỉ cần vùng ô liên tiếp theo **không gian địa chỉ ảo**; hệ điều hành có thể ánh xạ nó lên các trang bộ nhớ vật lý không liền kề. Vì vậy không nên hiểu “contiguous array” là yêu cầu tất cả byte phải nằm liên tiếp trên RAM vật lý.

### 12.3. Virtual memory không loại bỏ giới hạn tài nguyên

Trong hệ điều hành có **bộ nhớ ảo**, chương trình thao tác trên dải địa chỉ ảo và hệ điều hành quản lý ánh xạ tới RAM hoặc vùng lưu trữ khác. Nhưng:

- Không gian địa chỉ có giới hạn.
- Bộ cấp phát vẫn có thể từ chối yêu cầu lớn.
- Nếu hệ thống phải paging/swap nhiều, độ trễ có thể tăng rất mạnh.
- Cơ chế quản lý bộ nhớ của runtime hoặc container có thể đặt quota thấp hơn RAM toàn máy.

Một vùng 2 GiB có thể tạo được trên máy có không gian địa chỉ phù hợp nhưng **không bảo đảm việc truy cập toàn bộ sẽ đáp ứng thời gian thực**. Với dữ liệu lớn, đôi khi nên dùng chunked arrays, xử lý streaming hoặc cấu trúc ngoài bộ nhớ thay vì cố mở rộng một vùng lớn.

### 12.4. Cache locality và pointer-chasing

Mảng động thường có lợi cho thao tác:

~~~text
for i = 0..n-1:
    read data[i]
~~~

Với danh sách liên kết, mỗi nút chứa con trỏ đến nút tiếp theo; địa chỉ nút mới thường chỉ biết sau khi đọc nút hiện tại, có thể tạo chuỗi **pointer-chasing** và khó dự đoán truy cập. Đây là lý do một thuật toán trên mảng đôi khi nhanh hơn hẳn dù phân tích Big-O của hai cách đều \(O(n)\).

Nhưng khi phần tử mảng là **tham chiếu tới object nằm rải rác**, lợi ích locality có thể yếu hơn so với một mảng số nguyên hoặc struct nhỏ lưu liền nhau. Phải phân biệt **tính liên tiếp của các ô tham chiếu** với **tính liên tiếp của dữ liệu trong đối tượng được tham chiếu**.

### 12.5. Bộ nhớ đỉnh khi xử lý một batch lớn

Giả sử một tiến trình nhận lần lượt một triệu bản ghi và giữ tất cả trong một vector:

- Nếu biết số lượng chính xác, reserve có thể tránh những lần mở rộng trong quá trình nhận.
- Nếu số bản ghi không dự đoán được, tăng hình học giúp tổng di chuyển dữ liệu có cận tốt.
- Nếu bản ghi rất lớn, có thể cân nhắc giữ **tham chiếu/handle** hoặc thiết kế dữ liệu tách phần metadata cố định khỏi payload biến độ dài.
- Nếu batch vượt RAM, xử lý theo **khối (chunk)** hoặc ghi xuống đĩa sớm có thể tốt hơn tiếp tục mở rộng một mảng duy nhất.

Lựa chọn nào tốt nhất phụ thuộc nghiệp vụ: nếu cần truy cập ngẫu nhiên toàn bộ dữ liệu, xử lý streaming thuần có thể không cung cấp đủ thông tin; nếu chỉ cần tổng hợp, không cần giữ mọi bản ghi.

## 13. Những rủi ro không thể thấy chỉ qua Big-O

### 13.1. Vô hiệu hóa tham chiếu khi mở rộng

Mảng động bảo toàn **giá trị và thứ tự phần tử logic** khi mở rộng, nhưng có thể thay đổi **vị trí vùng nhớ**. Trong C++, việc tiếp tục dùng một pointer hoặc reference lấy từ vector trước lần tái cấp phát có thể gây lỗi nghiêm trọng:

~~~cpp
std::vector<int> values = {10, 20, 30};
int& ref = values[0];

// Nếu push_back khiến vector reallocate:
// values.push_back(40);
// std::cout << ref;  // KHÔNG an toàn nếu ref đã invalidated.
~~~

Một cách tránh lỗi là chỉ giữ **chỉ số**, rồi truy cập lại container sau khi mở rộng khi chỉ số ấy vẫn còn thuộc phạm vi. Nhưng cần nhớ **chèn/xóa ở trước vị trí ấy làm thay đổi ý nghĩa chỉ số**. Chỉ số ổn định khi chỉ thêm cuối, không có xóa/chèn làm thay đổi vị trí cũ và không sửa lại dữ liệu theo cách khác.

Nếu cần handle ổn định độc lập với việc dịch phần tử, có thể dùng các chiến lược như lưu object riêng và giữ con trỏ thông minh, định danh bền vững, bảng ánh xạ ID→object hoặc cấu trúc có chính sách ổn định tham chiếu phù hợp. Mỗi lựa chọn có chi phí bộ nhớ và tra cứu khác nhau.

### 13.2. Không đồng bộ tự động giữa các luồng

Các container mảng động thông dụng **không tự bảo đảm mọi thao tác cập nhật đồng thời là an toàn**. Nếu một luồng đang duyệt các phần tử trong khi luồng khác thêm khiến vector tái cấp phát, luồng đọc có thể quan sát tham chiếu cũ hoặc xảy ra data race. Với C++, data race không đồng bộ trên bộ nhớ được truy cập chung có thể dẫn tới **hành vi không xác định**.

Vì vậy cần xác định:

- Ai là chủ sở hữu vùng chứa?
- Có đồng thời đọc/ghi hay nhiều người ghi không?
- Điều kiện đồng bộ bằng mutex, sở hữu một luồng, snapshot bất biến hay cấu trúc concurrent chuyên dụng là gì?
- Có truyền tham chiếu đến phần tử qua các tác vụ bất đồng bộ không?

Không nên suy rằng vì `push_back` có chi phí khấu hao \(O(1)\) nên nhiều luồng có thể gọi nó đồng thời và an toàn. **Độ phức tạp** và **an toàn đồng thời** là hai loại bảo đảm riêng.

### 13.3. Lỗi tràn kích thước khi nhân đôi

Nếu `capacity` được biểu diễn bằng một kiểu số nguyên có giới hạn, phép tính `2 * capacity` có thể vượt phạm vi. Một triển khai chất lượng cần:

1. Kiểm tra số phần tử được phép tối đa theo bộ cấp phát/container.
2. Xác minh phép nhân hoặc phép cộng tính capacity không tràn.
3. Không cấp phát vùng nhỏ hơn `size+1` vì phép tính tràn.
4. Báo lỗi hoặc chọn quy tắc tăng khác nếu yêu cầu không thể đáp ứng.

Trong C++, `std::vector::max_size()` có thể giúp hiểu giới hạn lý thuyết của container theo allocator, nhưng **không bảo đảm hệ thống còn đủ RAM** để đạt giới hạn đó. Trong Python, số nguyên có thể tăng độ dài bit nhưng danh sách vẫn chịu giới hạn bộ nhớ và kích thước do runtime/hệ điều hành.

### 13.4. Phép di chuyển có thể ném ngoại lệ

Khi mở rộng vector các object, copy/move constructor có thể gây lỗi. Một triển khai phải quyết định cách giữ **tính nhất quán nội bộ** nếu quá trình di chuyển thất bại giữa chừng. Các thư viện chuẩn có hợp đồng exception safety cho từng thao tác với những điều kiện cụ thể; không thể tự kết luận mọi thao tác luôn có strong guarantee với mọi T.

Trong mã tự triển khai, một chiến lược an toàn thường là **chuẩn bị vùng mới và di chuyển/xây dựng theo quy tắc xử lý lỗi**, chỉ công bố vùng mới khi thao tác đã hoàn tất theo hợp đồng. Nếu thao tác thất bại, phải tránh rò rỉ tài nguyên hoặc để `size` và nội dung thực không nhất quán.

### 13.5. Tính bảo mật của dữ liệu đã xóa

`pop` làm giảm **size logic** nhưng không đồng nghĩa nội dung byte ở vùng cũ được **xóa an toàn**. Trong Python, bỏ một tham chiếu làm object có thể được giải phóng nếu không còn tham chiếu; nhưng không hứa byte bộ nhớ vật lý bị ghi đè ngay. Trong C++, hủy đối tượng cũng không mặc nhiên bảo đảm xóa sạch dấu vết dữ liệu nhạy cảm.

Nếu dùng mảng động để giữ khóa mã hóa, token hoặc mật khẩu, hãy dùng **cơ chế quản lý bí mật và xóa an toàn** phù hợp nền tảng thay vì chỉ gọi `clear` hay `shrink_to_fit` rồi giả định dữ liệu đã biến mất khỏi RAM.

### 13.6. Độ trễ thời gian thực và dự phòng dung lượng

Trong xử lý âm thanh, điều khiển hoặc hệ thống cần deadline nghiêm ngặt, một lần append gây cấp phát có thể làm **độ trễ vượt ngưỡng**, dù cả chương trình có thông lượng tốt. Một giải pháp là:

- Cấp phát hoặc reserve trước trong giai đoạn chuẩn bị.
- Sử dụng vùng đệm **bounded** với giới hạn dung lượng rõ ràng.
- Thiết kế chính sách khi đầy: từ chối, ghi xuống kho phụ, chờ hoặc bỏ dữ liệu theo đặc tả.
- Tránh cấp phát trong phần xử lý cần độ trễ dự đoán được.

Không nên gọi một phương pháp “thời gian thực” chỉ vì \(O(1)\) khấu hao; cần **giới hạn thời gian trường hợp xấu nhất** hoặc bằng chứng vận hành đáp ứng deadline.

## 14. Chọn mảng động hay cấu trúc khác cho bài toán thực tế?

### 14.1. Thu thập sự kiện rồi xử lý theo batch

Một dịch vụ nhận sự kiện và xử lý theo lô có thể thêm từng bản ghi vào vùng đệm. Nếu batch thường có khoảng vài nghìn bản ghi và biết giới hạn tối đa, dùng mảng động với **reserve hợp lý** sẽ giảm số lần mở rộng và có lợi khi duyệt tuần tự.

Nhưng nếu tốc độ đến lớn hơn tốc độ xử lý, mảng có thể tăng cho tới khi hết RAM. Khi đó cần cơ chế **backpressure**, giới hạn dung lượng, flush theo batch, hoặc ghi bền vững xuống hàng đợi ngoài tiến trình. Mảng động chỉ giải quyết việc **quản lý vùng ô**, không tự giải quyết điều tiết tải.

### 14.2. Hàng đợi FIFO: không dùng xóa đầu liên tục trên mảng

Một hàng đợi yêu cầu:

~~~text
enqueue(x) → thêm vào cuối
dequeue()  → lấy phần tử ở đầu
~~~

Nếu triển khai `dequeue()` bằng cách xóa `a[0]` rồi dời toàn bộ các phần tử còn lại, một lần dequeue có thể tốn \(O(n)\). Với Q lượt xử lý lớn, tổng thời gian dịch chuyển có thể rất cao.

**Deque (double-ended queue)** hoặc **circular buffer** thường phù hợp hơn. Trong circular buffer:

- Giữ `head` là vị trí đầu, `size` là số phần tử.
- Vị trí vật lý của phần tử logic i là \((\texttt{head}+i)\bmod\texttt{capacity}\).
- Thêm cuối/lấy đầu có thể đạt \(O(1)\) khi còn chỗ và không phải dịch toàn bộ.

Một circular buffer **cố định dung lượng** cho độ trễ dự đoán tốt hơn nhưng phải có **chính sách khi đầy**. Một deque động hoặc circular buffer mở rộng vẫn có thể cần cấp phát theo đợt; không được gọi mọi phiên bản đều có worst-case \(O(1)\) cho mọi thao tác.

### 14.3. Hệ thống có nhiều truy vấn chỉ số

Nếu bài toán thường xuyên cần `items[i]` trên nhiều vị trí khác nhau, mảng động là lựa chọn tự nhiên. Nó có chi phí truy cập theo chỉ số \(O(1)\) trong mô hình và thường có locality tốt.

Ví dụ:

- Danh sách điểm số của học viên cần lấy điểm theo vị trí.
- Vector tọa độ hoặc thành phần của một cấu trúc toán học.
- Bộ nhớ trung gian trong thuật toán sort, binary search hoặc quy hoạch động.
- Danh sách các kết quả truy vấn đã tải vào RAM để lặp lại nhiều lần.

Với dữ liệu số rất lớn, **mảng kiểu dữ liệu cố định (typed array)** có thể tiết kiệm hơn một dãy tham chiếu object. Nhưng nếu thường xuyên đổi độ dài và kiểu phần tử, API mảng động tổng quát có thể linh hoạt hơn.

### 14.4. Tập khóa cần kiểm tra có tồn tại

Nếu thường xuyên hỏi “giá trị x có nằm trong tập không?”, duyệt mảng động mất \(O(n)\) trong trường hợp xấu nhất. Với nhiều truy vấn, **hash set** có thể tốt hơn, đổi lấy RAM và chi phí xây/cập nhật cấu trúc.

Nếu dữ liệu đã sắp xếp và cập nhật ít, **binary search** trên mảng động trả kết quả \(O(\log n)\) mà vẫn tận dụng tính liên tiếp của vùng lưu. Nhưng việc duy trì thứ tự khi chèn phần tử mới có thể mất \(O(n)\) vì dời phần tử.

Tùy bài toán, một tập hợp không cần giữ thứ tự có thể ưu tiên hash set; một hệ thống muốn truy vấn phạm vi (range query) có thể ưu tiên cây hoặc cấu trúc chỉ mục theo thứ tự.

### 14.5. Truy cập dữ liệu từ cơ sở dữ liệu

Khi đọc nhiều hàng từ cơ sở dữ liệu vào một danh sách trong ứng dụng:

- Nếu `SELECT` trả số lượng không biết trước, append vào mảng động thường tiện.
- Nếu biết trước số lượng đáng tin, reserve có thể giảm chi phí mở rộng trong môi trường hỗ trợ.
- Nếu chỉ xử lý từng hàng rồi bỏ, **iterator/streaming cursor** có thể giảm RAM mạnh hơn là giữ toàn bộ danh sách.
- Nếu danh sách còn được dùng trong nhiều lần tính toán, giữ mảng có thể tiết kiệm truy vấn I/O.
- Phải cân nhắc dữ liệu **nhạy cảm**, snapshot và tính nhất quán khi query đang chạy song song với cập nhật.

Một truy vấn SQL không có `ORDER BY` thường không cam kết thứ tự hàng theo ý muốn. Nếu thuật toán mảng động dựa vào thứ tự đọc, cần đặt **quy tắc sắp xếp** hoặc định nghĩa thứ tự rõ ràng tại đầu vào.

### 14.6. Bộ đệm gói tin và mạng

Bộ đệm nhận dữ liệu từ mạng có thể tăng theo lượng byte đến, nhưng:

- Dữ liệu từ phía ngoài có thể không được tin cậy; không được để một header khai báo độ dài cực lớn buộc chương trình cấp phát quá mức.
- Có thể cần **giới hạn kích thước thông điệp** trước khi reserve.
- Một thông điệp lớn có thể được **xử lý theo chunk** thay vì nối vào mảng liên tục.
- Một lần mở rộng tại thời điểm nhận gói quan trọng có thể tăng độ trễ hoặc gây lỗi khi tải cao.

Đây là ví dụ lựa chọn mảng động phải gắn với **giới hạn tài nguyên và kiểm tra đầu vào**, không chỉ với độ phức tạp thuật toán.

### 14.7. Bảng chọn nhanh theo nhu cầu

| Nhu cầu chính | Cấu trúc nên cân nhắc | Vì sao |
| --- | --- | --- |
| Truy cập theo chỉ số, append cuối nhiều | Mảng động | \(O(1)\) chỉ số, append \(O(1)\) khấu hao |
| Thêm/xóa thường xuyên ở cả hai đầu | Deque/circular buffer | Tránh dịch toàn bộ phần tử như xóa đầu mảng |
| Số phần tử tối đa đã biết, deadline nghiêm | Mảng/buffer cố định | Tránh cấp phát bất ngờ; cần chính sách khi đầy |
| Nhiều truy vấn tồn tại khóa | Hash set/map | Tra cứu nhanh trung bình/kỳ vọng theo mô hình |
| Dữ liệu đã sắp xếp, truy vấn theo thứ tự | Mảng + binary search hoặc cây | Tối ưu tùy tỷ lệ đọc/ghi |
| Tập phần tử nhỏ, cần đơn giản và locality | Mảng động | Ít metadata, duyệt hiệu quả |
| Thường xuyên chèn/xóa tại vị trí đã có nút | Danh sách liên kết có iterator phù hợp | Có thể tránh dời hậu tố; đánh đổi truy cập chỉ số |
| Dữ liệu quá lớn để giữ toàn bộ RAM | Streaming/chunked/external-memory | Giảm đỉnh RAM, đổi chi phí truy cập/I/O |

Không nên chọn chỉ vì một hàng trong bảng. Cần định nghĩa n, tỷ lệ thao tác, giới hạn RAM, loại phần tử, tính đồng thời và ràng buộc API trước khi kết luận.

## 15. Đo chi phí mảng động: đếm thao tác trước, benchmark sau

### 15.1. Đo điều gì?

Có ít nhất bốn đại lượng nên tách:

1. **Số phần tử đã thêm n**: khối lượng công việc.
2. **Số lần tái cấp phát**: số lần thay vùng chứa.
3. **Số ô đã di chuyển vì mở rộng**: phần công việc bị ẩn đằng sau append.
4. **Thời gian/RAM thực tế**: phụ thuộc runtime, bộ cấp phát, phần cứng và kiểu phần tử.

Hai giải pháp có thể có cùng tổng số ô di chuyển nhưng khác thời gian nếu một bên di chuyển object lớn và bên kia chỉ di chuyển con trỏ. Ngược lại, một cách có ít lần tái cấp phát hơn có thể giữ quá nhiều RAM dự phòng.

### 15.2. Kiểm tra quy tắc tăng hình học trên mô hình

~~~python
def verify_geometric_growth(n: int) -> tuple[int, int]:
    arr = DynamicArray(initial_capacity=1)

    for i in range(n):
        arr.append(i)
        assert arr.size == i + 1
        assert arr.capacity >= arr.size

    if n > 0:
        assert arr.capacity < 2 * n or n == 1
        assert arr.copies < 2 * n

    return arr.resizes, arr.copies


for n in (0, 1, 2, 3, 4, 5, 8, 9, 100, 1_000):
    print(n, verify_geometric_growth(n))
~~~

Trong chiến lược **bắt đầu capacity 1, nhân đôi khi đầy**, sau khi có n ≥ 2 phần tử, dung lượng là lũy thừa 2 nhỏ nhất không nhỏ hơn n, và luôn **nhỏ hơn 2n**. Cần phân biệt điều kiện này với mọi mảng động có khả năng `reserve` lớn hơn n: nếu đã reserve dư, capacity có thể lớn hơn nhiều so với 2n nhưng vẫn hợp lệ.

### 15.3. Benchmark API thật không đồng nghĩa benchmark mô hình

Ví dụ đo thời gian `append` của Python `list`:

~~~python
from statistics import median
from time import perf_counter


def median_append_time(n: int, repeats: int = 5) -> float:
    if n < 0 or repeats < 1:
        raise ValueError("n không âm, repeats dương")

    samples = []
    for _ in range(repeats):
        data = []
        start = perf_counter()
        for value in range(n):
            data.append(value)
        samples.append(perf_counter() - start)

    return median(samples)


for n in (100, 1_000, 10_000, 100_000):
    print(n, median_append_time(n))
~~~

Đây là **mã thí nghiệm**, không phải số liệu benchmark đã được chạy. Nó bao gồm cả chi phí của vòng `range(n)`, tạo số nguyên, phân giải phương thức và quản lý bộ nhớ Python; không cô lập riêng **số lần tái cấp phát vùng `list`**.

Khi benchmark:

- Chạy nhiều lần, báo trung vị hoặc phân bố, không chỉ thời gian một lần.
- Tách **thời gian tạo dữ liệu** khỏi thao tác mảng nếu mục tiêu đo thuần chi phí vùng chứa.
- Đo các trường hợp không mở rộng và có mở rộng nếu cần phân tích đỉnh độ trễ.
- Ghi phiên bản ngôn ngữ, runtime, CPU, RAM, kích thước phần tử và tải hệ thống.
- Đo **bộ nhớ đỉnh** thay vì chỉ nhìn `capacity`, đặc biệt với object và GC.
- Thử một workload có **chèn/xóa giữa** để tránh tuyên bố mảng động phù hợp chỉ từ phép đo append cuối.

### 15.4. Phân tích độ phức tạp và benchmark trả lời hai câu hỏi khác nhau

Chứng minh \(O(1)\) khấu hao cho append theo chiến lược nhân đôi là một kết luận **về tổng số thao tác mô hình**; nó tiếp tục có giá trị khi n tăng rất lớn trong phạm vi mô hình.

Benchmark “thêm 100.000 phần tử mất X ms” là **quan sát trên một thiết bị, runtime và dữ liệu cụ thể**. Nó giúp dự đoán vận hành trong điều kiện gần giống phép đo, nhưng không phải chứng minh \(O(1)\) hay bảo đảm deadline của một lần mở rộng.

Kỹ năng thiết kế tốt là dùng **cả hai**: phân tích lý thuyết để chọn kiến trúc có khả năng mở rộng, và phép đo để phát hiện hằng số lớn, áp lực bộ nhớ, cache miss hoặc giới hạn hệ điều hành.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu? | Cách hiểu đúng |
| --- | --- | --- |
| “`size` và `capacity` luôn bằng nhau.” | Mảng động cố ý giữ các ô dự phòng để tránh mở rộng liên tục. | \(\texttt{size}\le\texttt{capacity}\), và thường nhỏ hơn. |
| “`capacity=100` nghĩa là có thể đọc phần tử thứ 99.” | Vùng dự phòng không phải phần tử logic đã tồn tại. | Chỉ số hợp lệ phụ thuộc **size**. |
| “Mảng động là danh sách liên kết.” | Mảng động dùng vùng ô liên tiếp theo mô hình, danh sách liên kết dùng các nút và con trỏ. | Đặc trưng truy cập chỉ số và locality khác nhau. |
| “Mọi lần append có worst-case \(O(1)\).” | Lần mở rộng có thể di chuyển toàn bộ n phần tử cũ. | Append **khấu hao \(O(1)\)** với tăng hình học, nhưng lần riêng lẻ có thể \(O(n)\). |
| “Khấu hao là lấy trung bình theo dữ liệu ngẫu nhiên.” | Chứng minh tổng chi phí của một dãy thao tác, không cần phân phối xác suất. | Phân biệt amortized với average/expected. |
| “Muốn tiết kiệm RAM thì chỉ tăng 1 ô mỗi lần.” | Chi phí cấp phát và sao chép có thể tăng bậc hai. | Tăng hình học đổi RAM dự phòng lấy tổng thời gian tuyến tính. |
| “Thêm càng nhiều RAM dự phòng thì luôn nhanh hơn.” | Cấp phát lớn tốn RAM, có thể gây paging và tăng áp lực cache. | Chọn chính sách theo kích thước dữ liệu và workload. |
| “Xóa cuối phải giải phóng ngay mọi ô không dùng.” | Thu nhỏ quá thường xuyên có thể gây rung lắc cấp phát. | Giữ capacity hoặc thu nhỏ theo ngưỡng cách xa. |
| “Khi size bằng nửa capacity thì nên thu ngay còn một nửa.” | Append/pop luân phiên tại ngưỡng dễ gây tăng/giảm lặp. | Dùng hysteresis, ví dụ giảm ở mức một phần tư. |
| “Reserve thêm 100 ô tức đã có thêm 100 phần tử.” | Reserve chuẩn bị không gian, không nhất thiết đổi size. | `reserve` khác `resize`. |
| “Reserve luôn giúp code nhanh hơn.” | Dự báo dư hoặc gọi reserve nhiều lần có thể lãng phí RAM và công việc. | Reserve hợp lý khi biết quy mô và có bằng chứng lợi ích. |
| “Một lần mở rộng chỉ cần bộ nhớ của vùng mới.” | Có thể phải cùng lúc giữ vùng cũ và vùng mới khi di chuyển. | Xét cả **RAM đỉnh**, không chỉ final capacity. |
| “Sau mở rộng, con trỏ cũ đến phần tử vẫn an toàn.” | `std::vector` có thể tái cấp phát, vô hiệu hóa con trỏ/reference/iterator. | Lấy lại tham chiếu theo hợp đồng container. |
| “Python list lưu mọi giá trị số nguyên liên tiếp như C array.” | List Python thông dụng lưu tham chiếu đến các object. | Phân biệt ô chứa tham chiếu và dữ liệu thực của object. |
| “Java/C++/Python đều tăng capacity theo hệ số 2.” | Quy tắc tăng cụ thể khác nhau và không luôn là hợp đồng API. | Chỉ dùng quy tắc nhân đôi như **mô hình khi đã quy định**. |
| “`append` nhanh thì `insert(0,x)` cũng nhanh.” | Chèn đầu phải dịch n phần tử, dù còn ô trống. | Chọn deque hoặc ring buffer nếu cần thao tác hai đầu. |
| “`O(n)` luôn có nghĩa n byte.” | Big-O chỉ bậc tăng; overhead và kiểu phần tử ảnh hưởng byte thực tế. | Định nghĩa ô, kiểu, metadata và đo RAM. |
| “Có bộ nhớ ảo nên mảng có thể mở rộng mãi.” | Không gian địa chỉ, RAM, quota và bộ cấp phát đều có giới hạn. | Xử lý lỗi tài nguyên và giới hạn đầu vào. |
| “Có thể dùng mảng động chung ở nhiều luồng mà không cần đồng bộ.” | Ghi đồng thời hoặc mở rộng khi đọc có thể gây data race. | Thiết kế đồng bộ và quyền sở hữu vùng chứa. |
| “`clear` nghĩa là dữ liệu nhạy cảm đã bị xóa khỏi bộ nhớ.” | Giảm size/giải phóng object không bảo đảm ghi đè byte nhạy cảm. | Dùng cơ chế xóa và quản lý bí mật được thiết kế phù hợp. |

### 16.1. Những khái niệm dễ nhầm khi đi phỏng vấn hoặc review code

**`O(1)\) worst-case** nghĩa là có một cận hằng số cho chi phí của **mỗi thao tác riêng lẻ** trong phạm vi mô hình. **`O(1)\) amortized** nghĩa là với một dãy m thao tác đã cho, **tổng chi phí bị chặn bởi \(O(m)\)**; vẫn có thao tác riêng lẻ đắt.

**Capacity** là số ô có thể chứa trước khi mở rộng, **không phải tổng RAM**. **Reserve** thường thay đổi hoặc bảo đảm capacity tối thiểu, **không phải size**. **Resize** thay đổi số phần tử logic, có thể khởi tạo/hủy giá trị.

**Xóa phần tử logic** khác với **trả vùng nhớ cho allocator**, lại khác với **trả RAM vật lý cho hệ điều hành**. Một phần tử không còn thuộc mảng chưa bảo đảm dấu vết byte của nó đã bị xóa an toàn.

### 16.2. Checklist khi viết vòng lặp append

Trước khi dùng một mảng động để lưu dữ liệu đang đến:

1. Có biết **giới hạn tối đa** số phần tử không?
2. Độ dài trung bình và kích thước phần tử là bao nhiêu?
3. Có thường xuyên chèn/xóa **đầu hoặc giữa** không?
4. Có cần giữ con trỏ/reference/iterator qua những lần thêm không?
5. Có bao nhiêu cấu trúc như vậy cùng tồn tại; tổng **RAM dự phòng** có đáng kể không?
6. Có thể bị **đầu vào đối kháng** làm phình dung lượng không?
7. Nếu vượt RAM hoặc bộ cấp phát thất bại, chính sách của hệ thống là gì?
8. Có yêu cầu **độ trễ giới hạn từng thao tác** không?
9. Có luồng khác cùng truy cập hoặc thay đổi nội dung không?
10. Có phải một cấu trúc khác như deque, ring buffer, chunked array hoặc stream phù hợp hơn không?

Nếu câu trả lời cho nhiều mục chưa rõ, kết luận “dùng mảng động vì append nhanh” vẫn còn thiếu cơ sở thiết kế.

## 17. Bài tập thực hành có hướng dẫn

### Bài 1 — Truy vết size, capacity và số lần di chuyển

**Đề:** Mảng rỗng bắt đầu với capacity 1, cứ đầy là nhân đôi. Thêm các giá trị từ 1 đến 9. Sau mỗi lần thêm, ghi `size`, `capacity`, số phần tử cũ phải chuyển trong chính lần ấy.

**Gợi ý đáp án:**

| Size sau thêm | Capacity | Số chuyển ô cũ ở lần đó |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 1 |
| 3 | 4 | 2 |
| 4 | 4 | 0 |
| 5 | 8 | 4 |
| 6 | 8 | 0 |
| 7 | 8 | 0 |
| 8 | 8 | 0 |
| 9 | 16 | 8 |

Tổng số chuyển là **15**, tổng số lần ghi phần tử mới là **9**, tổng mô hình là **24**, trung bình khoảng **2,67 thao tác/append** nếu chỉ đếm hai loại thao tác ấy. Có một lần append phải chuyển 8 phần tử cũ, nhưng toàn dãy vẫn có tổng chi phí tuyến tính theo n.

### Bài 2 — Chứng minh công thức tổng số bản sao

**Đề:** Với tăng gấp đôi bắt đầu từ capacity 1, chứng minh tổng số chuyển phần tử trong n lần append ít hơn 2n.

**Gợi ý:** mỗi lần mở rộng chuyển số ô cũ là lũy thừa 2. Tổng mọi lũy thừa 2 nhỏ hơn n có dạng:

\[
1+2+\cdots+2^k=2^{k+1}-1.
\]

Vì \(2^k<n\), tổng này nhỏ hơn 2n. Thêm n phép ghi phần tử mới được tổng chi phí nhỏ hơn 3n. Nêu rõ n = 0 và n = 1 là trường hợp không cần chuyển ô.

### Bài 3 — So sánh tăng đúng một ô

**Đề:** Với 1.000 lần append, một mảng bắt đầu capacity 0 và luôn chỉ tăng thêm 1 ô cần di chuyển bao nhiêu phần tử cũ theo mô hình? So sánh với tăng gấp đôi.

**Đáp án:** tăng một ô chuyển:

\[
\frac{1000\cdot999}{2}=499\,500\text{ ô}.
\]

Nếu khởi đầu capacity 1, tăng gấp đôi, các lần chuyển lần lượt 1,2,4,...,512, tổng là:

\[
1+2+\cdots+512=1023\text{ ô}.
\]

Mô hình nhân đôi dùng các ô dự phòng và ít lần cấp phát hơn nhiều, đổi lại có thể giữ capacity 1024 ngay sau phần tử thứ 1000. **Không nên cộng riêng chi phí cấp phát** bằng cùng một hằng số nếu chưa xác định mô hình chi phí; bảng so sánh trên chỉ đếm di chuyển ô cũ.

### Bài 4 — Hệ số tăng 1,5 lần và 2 lần

**Đề:** Bắt đầu capacity 1. Quy định nếu đầy thì tăng capacity thành \(\max(C+1,\lceil1.5C\rceil)\), hoặc chọn nhân 2. Duyệt tới khi mảng có 10 phần tử. Hãy ghi capacity cuối và số lần mở rộng.

**Gợi ý:** với 1,5 lần (theo quy tắc đã nêu), capacity lần lượt có thể là:

~~~text
1 → 2 → 3 → 5 → 8 → 12
~~~

Sau thêm 10 phần tử: **capacity 12**, đã mở rộng **5 lần**. Với nhân đôi:

~~~text
1 → 2 → 4 → 8 → 16
~~~

Sau thêm 10 phần tử: **capacity 16**, đã mở rộng **4 lần**. Cách nhân đôi để nhiều ô trống hơn nhưng ít lần cấp phát hơn trong ví dụ. Hai cách vẫn có chi phí append \(O(1)\) khấu hao nếu hệ số tăng cố định lớn hơn 1.

### Bài 5 — Một phản ví dụ cho thu nhỏ quá sớm

**Đề:** Chính sách tăng gấp đôi khi đầy và thu ngay một nửa khi size ≤ capacity/2. Hãy tìm chuỗi append/pop làm cấp phát liên tục.

**Gợi ý:** bắt đầu `size=2, capacity=2`. Thực hiện:

~~~text
append → size=3, capacity=4 (tăng)
pop    → size=2, capacity=2 (thu)
append → size=3, capacity=4 (tăng)
pop    → size=2, capacity=2 (thu)
~~~

Giải thích vì sao đây là **thrashing**, và tại sao thu ở ngưỡng **một phần tư** giúp tạo khoảng cách giữa hai loại lần mở rộng/thu nhỏ.

### Bài 6 — Tự bổ sung phương thức insert vào bộ mô phỏng

**Đề:** Thêm phương thức `insert(index, value)` vào lớp `DynamicArray` ở mục 9. Cho phép \(\;0\le index\le size\). Nếu đầy thì mở rộng trước, sau đó dịch các phần tử từ index đến size−1 **sang phải một ô**, theo **thứ tự từ phải sang trái**.

**Gợi ý hiện thực:**

~~~python
def insert_into_dynamic_array(arr: DynamicArray, index: int, value):
    if not (0 <= index <= arr.size):
        raise IndexError("Vị trí chèn không hợp lệ")

    if arr.size == arr.capacity:
        arr._grow_to(2 * arr.capacity)

    # Mô hình bài học cho phép thao tác thuộc tính nội bộ.
    for j in range(arr._size, index, -1):
        arr._slots[j] = arr._slots[j - 1]

    arr._slots[index] = value
    arr._size += 1


arr = DynamicArray()
for x in (1, 2, 3):
    arr.append(x)

insert_into_dynamic_array(arr, 1, 99)
assert arr.to_list() == [1, 99, 2, 3]
~~~

Vì sao phải dịch **từ phải sang trái**? Nếu bắt đầu từ trái và ghi đè phần tử kế tiếp trước khi đọc nó, có thể mất dữ liệu. Khi chèn tại index, số phần tử phải dịch là **`size - index`**, chưa tính việc di chuyển cả mảng nếu mở rộng; do đó worst-case \(O(n)\).

**Lưu ý:** hàm minh họa cố ý truy cập thuộc tính nội bộ `_slots` để dễ quan sát; API sản phẩm nên đóng gói thao tác chèn trong chính lớp và xử lý đầy đủ quy tắc kiểu/ngoại lệ.

### Bài 7 — Phân biệt reserve và resize

**Đề:** Đoạn C++ sau có lỗi không?

~~~cpp
std::vector<int> v;
v.reserve(100);
v[50] = 7;  // Sai: size vẫn bằng 0.
~~~

**Đáp án:** có. `reserve(100)` chỉ bảo đảm capacity tối thiểu, không tạo 100 phần tử `int`. Việc gán `v[50]` trong khi `size()==0` là ngoài phạm vi phần tử hợp lệ và có thể dẫn đến hành vi không xác định. Muốn tạo 100 phần tử, dùng `v.resize(100)` trước khi gán, hoặc dùng `push_back` để thêm phần tử theo thứ tự.

### Bài 8 — Chọn cấu trúc cho FIFO

**Đề:** Một hệ thống thực hiện hàng trăm nghìn lần `enqueue` và `dequeue` ở đầu. Một học viên dùng Python `list.append(x)` và `list.pop(0)`. Vấn đề gì sẽ xảy ra?

**Gợi ý:** append cuối thường nhanh; `pop(0)` phải dịch các phần tử còn lại, nên khi hàng đợi dài nó có thể tốn \(O(n)\) mỗi lần. Dùng `collections.deque` hoặc circular buffer có thể giảm chi phí thao tác hai đầu. Cần kiểm tra thêm giới hạn dung lượng và chính sách khi đầy nếu là hệ thống nhận dữ liệu liên tục.

### Bài 9 — Rủi ro lưu con trỏ vào vector

**Đề:** Một đoạn C++ lưu `int* p = &v[0]` khi v chưa rỗng, rồi gọi `v.reserve(k)` với k > capacity cũ. Sau đó code đọc `*p`. Vấn đề là gì?

**Đáp án:** reserve vượt capacity yêu cầu tái cấp phát; con trỏ p vào vùng cũ bị **invalidated**. Không được dereference p nữa. Cần lấy lại con trỏ/tham chiếu từ vector sau thao tác hoặc thiết kế cách sở hữu dữ liệu khác.

### Bài 10 — Reserve quá nhiều có luôn tốt?

**Đề:** Một dịch vụ có 10.000 danh sách nhỏ, mỗi danh sách bình thường chứa 5–10 phần tử nhưng được `reserve(1_000)` theo dự báo “an toàn”. Phân tích rủi ro.

**Gợi ý:** nếu mỗi ô lưu tham chiếu 8 byte theo một mô hình đơn giản, 10.000 danh sách × 1.000 ô có thể cần khoảng **80.000.000 byte ≈ 76,3 MiB chỉ cho các ô lưu trữ**, trước metadata và object. Nhưng thực tế chỉ dùng tối đa khoảng 100.000 ô trong ví dụ. Reserve quá cao làm nhiều vùng nhớ nhàn rỗi; nên dự báo theo phân phối kích thước, đặt giới hạn, đo RAM đỉnh hoặc để container tự tăng khi số phần tử khó biết.

### Bài 11 — Chọn giữa mảng động và streaming

**Đề:** Một chương trình chỉ cần **đếm số dòng hợp lệ** trong tệp 50 GiB. Có cần đọc toàn bộ tệp vào một mảng động trước khi đếm không?

**Gợi ý:** không cần. Có thể dùng một biến `count`, đọc từng dòng, kiểm tra rồi tăng đếm; bộ nhớ phụ **không tăng theo số dòng** nếu từng dòng được xử lý riêng và có giới hạn độ dài/đệm phù hợp. Mảng động lưu toàn bộ dữ liệu có thể làm hết RAM mà không tạo thêm lợi ích. Nhưng nếu bài toán cần truy cập ngẫu nhiên lại mọi dòng, có thể cần cơ chế chỉ mục hoặc lưu trữ khác.

### Bài 12 — Amortized và worst-case có mâu thuẫn?

**Đề:** Một vector có 1.000.000 phần tử, capacity cũng bằng 1.000.000. Một lần thêm có thể phải chuyển toàn bộ một triệu phần tử, vậy phát biểu “append \(O(1)\) khấu hao” là sai?

**Đáp án:** không. Phát biểu khấu hao không bảo đảm **mọi lời gọi** đều nhanh. Nó nói tổng chi phí một dãy append với chiến lược tăng hình học bị chặn tuyến tính theo tổng số phần tử thêm. Nếu có deadline nghiêm cho từng lời gọi, cần reserve đủ trước, chọn cấu trúc bounded hoặc tránh cấp phát trong pha nhạy cảm.

## 18. Tóm tắt và quy tắc lựa chọn

### 18.1. Các công thức cần nhớ

| Đại lượng/quy tắc | Kết quả trong mô hình đã nêu |
| --- | --- |
| Bất biến kích thước | \(0\le size\le capacity\) |
| Dung lượng dự phòng | \(capacity-size\) ô |
| Truy cập theo chỉ số | \(O(1)\) |
| Append khi còn ô | \(O(1)\) |
| Append gây mở rộng n phần tử | \(\Theta(n)\) cho lần đó |
| n append, nhân đôi khi đầy | Tổng \(\Theta(n)\), nên **\(O(1)\) khấu hao mỗi append** |
| Tổng chuyển ô cũ khi nhân đôi, bắt đầu cap 1 | Nhỏ hơn \(2n\) sau n append |
| n append, chỉ tăng 1 ô | Tổng \(\Theta(n^2)\) do di chuyển |
| Chèn/xóa tại đầu mảng | \(O(n)\) do dịch hậu tố |
| Pop cuối không thu nhỏ | \(O(1)\) theo mô hình đơn vị |
| Giảm khi còn khoảng 1/4 rồi thu một nửa | Có thể giữ \(O(1)\) khấu hao cho chuỗi append/pop với giả định chuẩn |
| Reserve đủ dung lượng trước | Có thể tránh tái cấp phát trong các lần thêm tới ngưỡng đã reserve |
| Bộ nhớ vùng ô với n phần tử, tăng hình học | \(O(n)\) theo bậc tăng |

**Lưu ý:** các cận này giả định đọc/ghi/di chuyển một ô có chi phí hằng số; nếu T chứa object lớn hoặc phép move/copy có chi phí phụ thuộc nội dung, phải thêm chi phí phần tử vào mô hình.

### 18.2. Năm câu hỏi trước khi tối ưu

**Một — Thao tác nào chiếm ưu thế?** Nếu chủ yếu append cuối và đọc theo chỉ số, mảng động rất phù hợp. Nếu chủ yếu pop đầu, deque/ring buffer có thể hơn.

**Hai — Có biết kích thước cuối không?** Nếu có, reserve hợp lý giúp giảm cấp phát; nếu không, tăng hình học giúp tổng di chuyển vẫn có cận tốt.

**Ba — Có đủ RAM và chấp nhận đỉnh cấp phát không?** Gấp đôi ít lần mở rộng nhưng giữ nhiều ô dự phòng, và trong lần chuyển vùng có thể đồng thời giữ cả vùng cũ và mới.

**Bốn — Có giữ tham chiếu qua lần mở rộng không?** Với C++ vector, phải xem lại pointer/iterator/reference invalidation; với mọi ngôn ngữ, việc chèn/xóa có thể thay đổi vị trí chỉ số.

**Năm — Có yêu cầu deadline, đồng thời hay dữ liệu không tin cậy không?** Nếu có, cần kiểm soát cấp phát, đồng bộ, giới hạn kích thước đầu vào và chính sách xử lý khi hết dung lượng.

### 18.3. Kết luận

**Mảng động** kết hợp **truy cập theo chỉ số hiệu quả** của mảng liên tiếp với khả năng **thay đổi độ dài logic**. Để không phải tái cấp phát sau mỗi lần thêm, nó dành trước capacity lớn hơn size; nhờ **tăng dung lượng hình học**, một chuỗi append có **tổng chi phí tuyến tính**, dù một lần append gây mở rộng có thể phải di chuyển toàn bộ phần tử cũ.

Thành quả ấy cần được hiểu đúng: **\(O(1)\) khấu hao không phải \(O(1)\) worst-case cho một lời gọi**; **reserve không phải resize**; **xóa phần tử không đồng nghĩa trả RAM ngay**; và **tái cấp phát có thể vô hiệu hóa tham chiếu tới vùng cũ**. Hệ số tăng, chiến lược thu nhỏ, cách lưu kiểu dữ liệu, mức tải và giới hạn bộ nhớ đều làm thay đổi hiệu năng thực tế.

Khi lựa chọn cấu trúc dữ liệu, hãy bắt đầu từ **đặc tả thao tác**, phân tích **độ phức tạp và bất biến**, rồi kiểm chứng bằng **mô phỏng, đo thời gian và RAM đỉnh**. Tư duy ấy liên kết mảng động với các chủ đề nền tảng của khoa học máy tính: **biểu diễn thông tin, thiết kế thuật toán, phân tích khấu hao, tính đúng chương trình**, cũng như cách các chương trình thực sự cấp phát, truy cập và bảo vệ dữ liệu trong **hệ điều hành, mạng và cơ sở dữ liệu**.
