# Truyền tham chiếu không có nghĩa mọi thao tác đều không sao chép

Khi một hàm nhận một đối tượng thông qua tham chiếu, chương trình thường không phải nhân đôi toàn bộ dữ liệu của đối tượng đó. Tuy nhiên, điều này không có nghĩa mọi thao tác tiếp theo đều miễn phí hoặc không tạo bản sao. Một phép gán có thể chỉ sao chép một tham chiếu, trong khi phép cắt danh sách, nối chuỗi, tạo bản sao nông, sao chép sâu hoặc tuần tự hóa có thể phải cấp phát vùng nhớ và di chuyển một lượng dữ liệu lớn.

Để phân tích đúng thời gian và bộ nhớ, cần phân biệt **sao chép tham chiếu**, **sao chép đối tượng**, **chia sẻ dữ liệu** và **tạo cấu trúc dữ liệu mới**. Ngữ nghĩa của các thao tác còn phụ thuộc vào ngôn ngữ, kiểu dữ liệu và thư viện đang sử dụng.

Bài học giải thích các khái niệm đó, cách nhận diện aliasing và những bản sao ẩn trong mã nguồn, rồi đưa ra mô hình chi phí để đánh giá thuật toán xử lý đối tượng và cấu trúc dữ liệu.

## 1. Biến, đối tượng và tham chiếu

Trong mô hình đối tượng phổ biến, cần phân biệt ba thành phần:

- **Biến** là tên hoặc vị trí lưu giá trị mà chương trình truy cập.
- **Đối tượng** là vùng dữ liệu có trạng thái và có thể chứa nhiều trường hoặc phần tử.
- **Tham chiếu** là giá trị cho phép truy cập đến một đối tượng.

Một biến có thể chứa trực tiếp một giá trị nhỏ, hoặc chứa tham chiếu đến một đối tượng nằm ở nơi khác trong bộ nhớ. Khi gán một tham chiếu sang biến khác, chương trình thường chỉ sao chép giá trị tham chiếu. Hai biến sau đó có thể cùng trỏ đến một đối tượng.

Ví dụ khái niệm:

~~~text
a = createObject()
b = a
~~~

Sau phép gán, a và b là hai biến tham chiếu đến cùng một đối tượng. Không nhất thiết có đối tượng thứ hai được tạo ra.

Nếu đối tượng có thể thay đổi, thao tác thông qua một tham chiếu có thể được quan sát qua tham chiếu còn lại:

~~~text
b.status = "ready"
print(a.status)  // "ready"
~~~

Chi phí gán tham chiếu thường là \(O(1)\) trong mô hình mà một tham chiếu có kích thước cố định. Nhưng kết luận đó chỉ áp dụng cho việc sao chép giá trị tham chiếu; nó không mô tả chi phí của những thao tác tiếp theo trên đối tượng.

### 1.1. Sơ đồ chia sẻ đối tượng

Hai biến a và b cùng giữ tham chiếu đến một đối tượng:

~~~text
    a --------\
               +----> [Một đối tượng]
    b --------/       status, fields, ...
~~~

Gán b sang a sao chép tham chiếu. Cả hai biến cùng truy cập một đối tượng.

### 1.2. Tham chiếu không phải bản sao của nội dung

Giả sử một đối tượng chứa một mảng có một triệu phần tử. Nếu biến chỉ giữ tham chiếu đến đối tượng, sao chép tham chiếu thường chỉ cần sao chép một giá trị có kích thước cố định.

Ngược lại, nếu chương trình tạo một mảng mới và chép một triệu phần tử vào đó, chi phí thời gian và bộ nhớ phụ thuộc vào số phần tử. Cả hai thao tác có thể được viết ngắn trong mã nguồn, nhưng chúng có mô hình chi phí khác nhau.

## 2. Truyền tham số: cần biết ngữ nghĩa của ngôn ngữ

Cụm từ “truyền bằng tham chiếu” thường được dùng không chính xác khi nói về nhiều ngôn ngữ. Một lời gọi hàm có thể sao chép giá trị tham chiếu vào tham số, hoặc tạo một bí danh (alias) trực tiếp cho biến của bên gọi. Hai cách này có hành vi khác nhau khi gán lại tham số.

### 2.1. Truyền giá trị tham chiếu

Trong Python, Java và các kiểu tham chiếu thông thường của C#, tham số nhận một bản sao của giá trị tham chiếu. Bản thân đối tượng không bị sao chép chỉ vì hàm được gọi.

Ví dụ Python:

~~~python
def update(record):
    record["count"] = 5

item = {"count": 1}
update(item)
print(item["count"])  # 5
~~~

Hàm update nhận tham chiếu đến cùng đối tượng từ điển, nên thay đổi nội dung được nhìn thấy bên ngoài.

Nhưng nếu hàm gán lại biến tham số:

~~~python
def replace(record):
    record = {"count": 99}

item = {"count": 1}
replace(item)
print(item["count"])  # 1
~~~

Phép gán record = ... chỉ đổi tham chiếu mà biến cục bộ record giữ. Nó không thay đổi biến item ở bên gọi.

Java có quy tắc tương tự đối với biến tham chiếu. Trong C#, tham số kiểu tham chiếu truyền theo giá trị cũng sao chép tham chiếu; từ khóa ref hoặc out thay đổi cách truyền và cho phép hàm cập nhật biến của bên gọi.

### 2.2. Con trỏ và tham chiếu trong C++

Trong C, con trỏ được truyền theo giá trị mặc định. Hàm nhận một bản sao địa chỉ, nhưng cả con trỏ gốc và bản sao vẫn có thể trỏ đến cùng vùng dữ liệu:

~~~c
void update(int *p) {
    *p = 7;
}
~~~

Sao chép giá trị con trỏ thường có chi phí \(O(1)\), còn thao tác giải tham chiếu con trỏ p truy cập vùng nhớ được trỏ đến.

Trong C++, cần phân biệt:

~~~cpp
void byValue(BigObject x);        // nhận đối tượng theo giá trị
void byReference(BigObject& x);   // tham chiếu đến đối tượng của bên gọi
void byConstReference(const BigObject& x); // tham chiếu chỉ đọc
~~~

- byValue nhận một đối tượng theo giá trị; nếu không có tối ưu hoặc cơ chế di chuyển phù hợp, việc khởi tạo tham số có thể sao chép nội dung đối tượng.
- byReference và byConstReference tạo bí danh cho đối tượng của bên gọi, không cần sao chép toàn bộ đối tượng để truyền tham số.
- Tham chiếu chỉ đọc giúp hàm không sửa đối tượng qua tham chiếu đó, nhưng không tự động bảo đảm không có bản sao ở những nơi khác trong hàm.

### 2.3. Quyền sở hữu và mượn trong Rust

Rust phân biệt chuyển quyền sở hữu và mượn tham chiếu:

- Truyền một giá trị không có đặc tính Copy thường chuyển quyền sở hữu sang biến hoặc hàm nhận.
- &T mượn tham chiếu chỉ đọc.
- &mut T mượn tham chiếu có thể thay đổi.
- clone() yêu cầu tạo bản sao theo cách triển khai của kiểu dữ liệu.

Một phép chuyển quyền sở hữu thường không cần nhân đôi payload của một cấu trúc lớn; trình biên dịch có thể chuyển quyền quản lý vùng dữ liệu. Tuy nhiên, chi phí cụ thể vẫn phụ thuộc vào kiểu và thao tác được thực hiện.

### 2.4. Bảng so sánh khái quát

| Cách truyền | Điều được truyền hoặc tạo | Có sao chép payload không? |
|---|---|---|
| Truyền tham chiếu đối tượng theo giá trị (Python, Java, C# mặc định) | Bản sao giá trị tham chiếu | Không, chỉ vì lời gọi hàm |
| Truyền con trỏ C theo giá trị | Bản sao địa chỉ | Không, chỉ vì lời gọi hàm |
| C++ truyền T theo giá trị | Một đối tượng tham số | Có thể có; tùy copy/move và tối ưu |
| C++ truyền T& hoặc const T& | Bí danh đến đối tượng bên gọi | Không cần sao chép payload để truyền |
| Rust truyền &T hoặc &mut T | Mượn tham chiếu | Không |
| Rust chuyển giá trị không Copy | Chuyển quyền sở hữu | Thường không nhân đôi payload |

Tên gọi và chi tiết ngữ nghĩa khác nhau giữa ngôn ngữ. Khi phân tích một chương trình cụ thể, hãy kiểm tra kiểu dữ liệu, chữ ký hàm và quy tắc của ngôn ngữ thay vì chỉ dựa vào cụm từ “truyền tham chiếu”.

## 3. Aliasing và tác động đến tính đúng đắn

Aliasing xảy ra khi nhiều biến hoặc đường truy cập cùng tham chiếu đến một vùng dữ liệu. Nó có thể tiết kiệm bộ nhớ vì không cần tạo nhiều bản sao, nhưng cũng làm thay đổi qua một đường truy cập ảnh hưởng đến những đường còn lại.

### 3.1. Chia sẻ dữ liệu có thể tạo tác dụng phụ

~~~python
original = [10, 20, 30]
alias = original

alias[0] = 99

print(original)  # [99, 20, 30]
~~~

alias và original là hai tên cho cùng một danh sách. Không có danh sách thứ hai được tạo ra.

Nếu lập trình viên tưởng rằng alias là bản sao độc lập, thuật toán có thể vô tình sửa dữ liệu đầu vào. Đây là lỗi về ngữ nghĩa, không chỉ là vấn đề hiệu năng.

### 3.2. Bí danh và bất biến thuật toán

Khi thiết kế thuật toán, cần xác định:

- Hàm có quyền sửa đối tượng đầu vào hay không?
- Hàm có thể giữ tham chiếu sau khi trả về không?
- Bên gọi có thể đồng thời sửa cùng đối tượng không?
- Có cần tạo bản sao để bảo toàn dữ liệu ban đầu không?
- Các cấu trúc dữ liệu có chia sẻ phần tử con hay không?

Ví dụ, thuật toán sắp xếp tại chỗ thường sửa mảng mà nó nhận. Nếu bên gọi cần giữ thứ tự ban đầu, phải tạo bản sao trước khi sắp xếp. Bản sao đó có chi phí cần đưa vào phân tích.

### 3.3. Aliasing và bộ nhớ sống

Một tham chiếu không tạo bản sao đối tượng, nhưng có thể kéo dài thời gian tồn tại của đối tượng. Trong môi trường quản lý bộ nhớ tự động, đối tượng còn được tham chiếu có thể chưa được thu hồi. Trong hệ thống sở hữu thủ công, một tham chiếu hoặc con trỏ được giữ lại có thể làm vùng dữ liệu chưa được giải phóng.

Do đó, số lượng bản sao và bộ nhớ sống là hai đại lượng khác nhau. Chia sẻ đối tượng giảm nhu cầu nhân đôi dữ liệu, nhưng giữ tham chiếu lâu hơn có thể làm tăng bộ nhớ đỉnh.

## 4. Các loại thao tác và chi phí sao chép

Muốn phân tích đúng, cần nhận diện thao tác thực hiện ở mức tham chiếu hay ở mức nội dung.

### 4.1. Sao chép một tham chiếu

Với tham chiếu có kích thước cố định:

\[
T_{\text{ref-copy}}=\Theta(1),\qquad
S_{\text{extra}}=\Theta(1).
\]

Chi phí này thường tương ứng với việc sao chép một địa chỉ hoặc handle. Nó không tăng theo kích thước payload mà đối tượng đang giữ.

### 4.2. Sao chép nông

Sao chép nông (shallow copy) tạo một vùng chứa mới, sau đó sao chép các trường hoặc tham chiếu cấp một. Các đối tượng con vẫn có thể được chia sẻ.

Ví dụ, một danh sách có n phần tử:

~~~python
source = [object_a, object_b, object_c]
copy = source.copy()
~~~

Danh sách copy là vùng chứa mới, nhưng các phần tử đối tượng bên trong vẫn được tham chiếu từ cả hai danh sách.

Với danh sách n tham chiếu có kích thước cố định:

\[
T_{\text{shallow}}(n)=\Theta(n),
\qquad
S_{\text{extra}}(n)=\Theta(n).
\]

Sao chép nông có thể nhanh hơn sao chép sâu nhiều lần, nhưng thay đổi một đối tượng con có thể được nhìn thấy qua cả hai vùng chứa.

### 4.3. Sao chép sâu

Sao chép sâu (deep copy) tạo bản sao cho các đối tượng con có thể truy cập theo quy tắc sao chép. Nếu cấu trúc đối tượng là một đồ thị, ta có thể dùng:

- \(V\): số đối tượng được duyệt.
- \(E\): số tham chiếu giữa các đối tượng.
- \(B\): tổng kích thước payload phải sao chép.

Nếu mỗi đối tượng và tham chiếu được xử lý một số lần hằng số, đồng thời dùng bảng ghi nhớ để không sao chép lặp các đối tượng dùng chung và xử lý chu trình, ta có mô hình:

\[
T_{\text{deep}}=\Theta(V+E+B).
\]

Bộ nhớ phụ có thể là \(\Theta(V+E+B)\) cho các bản sao và bảng ghi nhớ, tùy cách cài đặt.

Không phải mọi hàm có tên clone đều thực hiện sao chép sâu. Cần đọc hợp đồng của kiểu dữ liệu hoặc thư viện.

### 4.4. Sao chép toàn bộ byte hoặc phần tử

Nếu một mảng có n phần tử kích thước cố định và chương trình tạo mảng mới rồi chép mọi phần tử:

\[
T_{\text{copy}}(n)=\Theta(n),\qquad
S_{\text{extra}}(n)=\Theta(n).
\]

Nếu dữ liệu có B byte và sao chép toàn bộ:

\[
T_{\text{copy}}(B)=\Theta(B).
\]

Số phần tử và số byte là hai tham số khác nhau nếu phần tử có kích thước hoặc cấu trúc thay đổi.

### 4.5. Tuần tự hóa và giải tuần tự

Chuyển một đối tượng thành JSON, byte array hoặc định dạng lưu trữ thường phải duyệt nội dung và tạo biểu diễn mới. Nếu tổng kích thước biểu diễn là B, chi phí thường ít nhất tỷ lệ với B:

\[
T_{\text{serialize}}(B)=\Theta(B)
\]

trong mô hình xử lý từng byte một lần. Giải tuần tự cũng phải đọc biểu diễn và tạo đối tượng tương ứng, nên thường có chi phí theo kích thước đầu vào và cấu trúc được tạo.

Việc truyền một tham chiếu trong cùng tiến trình không tương đương với gửi đối tượng qua mạng hoặc ghi đối tượng ra tệp. Hai trường hợp có mô hình chi phí rất khác nhau.

## 5. Sao chép ẩn trong các thao tác quen thuộc

Một dòng mã có thể tạo ra vùng chứa mới dù không có từ khóa copy. Cần biết thư viện đang dùng trả về bản sao, view hay iterator.

### 5.1. Cắt danh sách

Trong Python, cắt một list thường tạo danh sách mới và sao chép các tham chiếu của đoạn được chọn:

~~~python
tail = items[1:]
~~~

Nếu danh sách có n phần tử, thao tác cắt có thể cần \(\Theta(n)\) thời gian và bộ nhớ cho bản sao trong trường hợp lấy gần toàn bộ danh sách.

Một số thư viện mảng cung cấp view hoặc slice không sao chép dữ liệu; chi phí tạo view có thể là \(O(1)\), nhưng dữ liệu vẫn được chia sẻ. Hãy kiểm tra ngữ nghĩa cụ thể của kiểu dữ liệu.

### 5.2. Nối chuỗi

Trong nhiều ngôn ngữ, chuỗi là bất biến. Khi nối hai chuỗi, kết quả có thể là một đối tượng chuỗi mới chứa nội dung của cả hai.

Nếu lặp lại việc nối một ký tự vào cuối chuỗi và mỗi lần đều sao chép toàn bộ tiền tố, tổng số ký tự được sao chép là:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Ví dụ dạng khái niệm:

~~~text
result = ""
for each character ch:
    result = result + ch
~~~

Một bộ đệm có thể thay đổi, builder hoặc danh sách ký tự rồi nối một lần có thể giảm chi phí tổng thể xuống tuyến tính trong các điều kiện phù hợp. Không nên mặc định trình biên dịch hoặc runtime luôn tối ưu chuỗi nối trong vòng lặp.

### 5.3. Các phép biến đổi tạo bộ sưu tập mới

Các thao tác như map, filter, sorted, concat hoặc chuyển đổi kiểu có thể tạo một vùng chứa mới. Nếu kết quả có n phần tử, chi phí thường ít nhất \(O(n)\) để ghi các phần tử kết quả.

Một số API có phiên bản lazy, chỉ tạo iterator và tính phần tử khi được yêu cầu. Phiên bản lazy có thể giảm bộ nhớ trung gian, nhưng nếu toàn bộ kết quả cuối cùng vẫn phải được tiêu thụ thì tổng công việc tính toán có thể vẫn tỷ lệ với n.

### 5.4. Thêm phần tử vào mảng động

Thêm một phần tử vào cuối mảng động thường có chi phí khấu hao \(O(1)\). Khi vùng chứa hết dung lượng, thư viện có thể cấp phát vùng mới và chép n tham chiếu hoặc phần tử sang đó, khiến một lần thêm riêng lẻ tốn \(O(n)\).

Nếu dung lượng tăng theo cấp số nhân, tổng số phần tử phải di chuyển qua n lần thêm là \(O(n)\), nên chi phí khấu hao mỗi lần thêm là \(O(1)\). Tuy nhiên, các lần mở rộng vẫn tạo ra thao tác sao chép thực tế và có thể gây đỉnh bộ nhớ tạm thời.

## 6. Ví dụ phân tích: truyền tham chiếu và cắt danh sách trong vòng lặp

Xét một danh sách có n phần tử. Hàm process chỉ đọc các phần tử:

~~~python
def process(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Gọi hàm:

~~~python
process(items)
~~~

Trong Python, lời gọi truyền giá trị tham chiếu đến danh sách. Không có bản sao toàn bộ danh sách chỉ vì hàm nhận tham số. Tuy nhiên, hàm duyệt n phần tử, nên thời gian là \(\Theta(n)\). Nếu không tạo cấu trúc phụ tỷ lệ với n, bộ nhớ phụ có thể là \(O(1)\).

Bây giờ xét:

~~~python
for i in range(n):
    process(items[i:])
~~~

Mỗi items[i:] tạo một danh sách mới có n-i tham chiếu. Tổng số tham chiếu được sao chép là:

\[
\begin{aligned}
C(n)
&=\sum_{i=0}^{n-1}(n-i)\\
&=n+(n-1)+\cdots+1\\
&=\frac{n(n+1)}{2}\\
&=\Theta(n^2).
\end{aligned}
\]

Bên trong process, tổng số phần tử được duyệt cũng là \(\Theta(n^2)\). Vì vậy, toàn bộ đoạn mã có thời gian \(\Theta(n^2)\). Các danh sách lát cắt được tạo rồi giải phóng theo từng vòng, nên bộ nhớ đỉnh của một lát cắt có thể là \(O(n)\), nhưng lượng cấp phát tích lũy qua tất cả vòng lặp là \(\Theta(n^2)\) tham chiếu.

Có thể tránh tạo bản sao bằng cách truyền danh sách cùng chỉ số bắt đầu:

~~~python
def process_from(values, start):
    total = 0
    for i in range(start, len(values)):
        total += values[i]
    return total

for i in range(n):
    process_from(items, i)
~~~

Cách viết này vẫn duyệt tổng cộng \(\Theta(n^2)\) phần tử, nhưng loại bỏ chi phí cấp phát và sao chép các lát cắt. Nếu bài toán cho phép tính trước tổng hậu tố, có thể xây dựng một mảng tổng hậu tố trong \(\Theta(n)\) thời gian và trả lời mỗi truy vấn trong \(O(1)\), tùy yêu cầu đầu ra.

Ví dụ này cho thấy hai vấn đề cần tách biệt: chi phí duyệt dữ liệu và chi phí sao chép dữ liệu.

## 7. Copy-on-write và chia sẻ cấu trúc

Một số hệ thống trì hoãn việc sao chép cho đến khi dữ liệu được sửa. Kỹ thuật này gọi là copy-on-write (COW).

### 7.1. Cách hoạt động

Giả sử hai biến ban đầu chia sẻ một vùng dữ liệu. Khi chỉ đọc, cả hai có thể dùng chung vùng đó. Khi một bên cần sửa, hệ thống tạo bản sao riêng hoặc tách vùng dữ liệu trước khi ghi.

Điều này có thể làm cho thao tác tạo bản sao logic ban đầu rất rẻ, nhưng lần ghi đầu tiên có thể phát sinh chi phí sao chép lớn.

Nếu vùng dữ liệu có n phần tử:

- Tạo một bản chia sẻ có thể gần \(O(1)\) theo mô hình tham chiếu.
- Lần ghi buộc tách toàn bộ vùng có thể tốn \(O(n)\).
- Các lần ghi sau đó có thể rẻ hơn nếu vùng đã tách.

### 7.2. Không nên giả định COW ở mọi kiểu dữ liệu

COW là chi tiết triển khai của một số hệ thống hoặc thư viện. Không phải mọi phép gán hay clone đều dùng COW. Hành vi có thể khác theo phiên bản runtime, loại đối tượng và cách truy cập.

Khi phân tích, cần dựa vào hợp đồng API hoặc tài liệu của kiểu dữ liệu. Nếu không có bảo đảm, hãy dùng mô hình chi phí theo ngữ nghĩa được công bố.

### 7.3. Chia sẻ cấu trúc trong cấu trúc dữ liệu bất biến

Một số cấu trúc dữ liệu bất biến tạo phiên bản mới bằng cách chia sẻ những phần không thay đổi và chỉ tạo lại đường đi hoặc nhánh bị ảnh hưởng. Đây là structural sharing.

Ví dụ, một cây cân bằng có thể tạo phiên bản mới bằng cách sao chép một đường từ gốc đến nút được sửa, thay vì sao chép toàn bộ cây. Nếu chiều cao là \(h=O(\log n)\), một thao tác cập nhật có thể cần \(O(\log n)\) nút mới, tùy cấu trúc.

Chia sẻ cấu trúc giảm lượng sao chép, nhưng làm tăng số quan hệ tham chiếu và yêu cầu quản lý vòng đời của các phiên bản.

## 8. Move semantics và chuyển quyền sở hữu

Một số ngôn ngữ hỗ trợ chuyển tài nguyên từ đối tượng này sang đối tượng khác mà không sao chép payload.

### 8.1. Chuyển tài nguyên trong C++

Trong C++, move constructor hoặc move assignment có thể chuyển quyền quản lý tài nguyên như vùng nhớ của vector hoặc string. Với những kiểu chuẩn và điều kiện allocator thích hợp, thao tác di chuyển thường gần \(O(1)\) vì chỉ chuyển các con trỏ, kích thước và dung lượng.

Tuy nhiên, không phải mọi thao tác move đều \(O(1)\). Kiểu dữ liệu tùy chỉnh có thể triển khai move bằng cách duyệt và di chuyển từng phần tử. Chi phí phụ thuộc vào định nghĩa của kiểu và điều kiện của thư viện.

Sau khi move, đối tượng nguồn vẫn ở trạng thái hợp lệ theo hợp đồng của kiểu, nhưng giá trị cụ thể có thể không còn như trước. Không nên tiếp tục giả định payload vẫn thuộc về đối tượng nguồn.

### 8.2. Chuyển quyền sở hữu trong Rust

Với giá trị không có trait Copy, phép gán hoặc truyền vào hàm thường chuyển quyền sở hữu. Sau khi chuyển, mã nguồn không thể tiếp tục sử dụng biến cũ theo cách thông thường.

Việc chuyển quyền sở hữu không đồng nghĩa với deep copy. Nó chuyển trách nhiệm quản lý giá trị sang vị trí mới. Nếu muốn nhân đôi dữ liệu theo ngữ nghĩa của kiểu, cần gọi clone() khi kiểu hỗ trợ.

### 8.3. Mô hình chi phí

| Thao tác | Chi phí điển hình |
|---|---:|
| Sao chép một tham chiếu cố định | \(O(1)\) |
| Chuyển handle hoặc quyền sở hữu tài nguyên | Có thể \(O(1)\) |
| Di chuyển từng phần tử trong cấu trúc | Có thể \(O(n)\) |
| Clone mảng n phần tử | \(\Theta(n)\) |
| Deep copy đồ thị đối tượng | Phụ thuộc \(V,E,B\) |

Không nên kết luận move luôn miễn phí hoặc clone luôn đắt. Hãy xem kiểu dữ liệu và hợp đồng của thao tác.

## 9. Chi phí thời gian, bộ nhớ và vòng đời

Phân tích thao tác tham chiếu cần xem xét ít nhất ba đại lượng:

1. **Thời gian thực hiện:** có bao nhiêu tham chiếu, phần tử hoặc byte được xử lý?
2. **Bộ nhớ bổ sung:** có tạo vùng chứa hoặc payload mới không?
3. **Bộ nhớ sống và thời gian tồn tại:** những tham chiếu nào giữ đối tượng còn được sử dụng?

### 9.1. Bộ nhớ đỉnh và lượng cấp phát tích lũy

Một thuật toán có thể tạo rất nhiều đối tượng tạm nhưng chỉ giữ một số ít tại mỗi thời điểm. Khi đó:

- Lượng cấp phát tích lũy có thể lớn.
- Bộ nhớ đỉnh có thể thấp hơn nhiều.
- Bộ thu gom rác hoặc bộ cấp phát vẫn phải xử lý lượng công việc đáng kể.

Ngược lại, một thuật toán có thể chỉ tạo một bản sao lớn nhưng giữ bản sao đó trong toàn bộ quá trình, khiến bộ nhớ đỉnh tăng đáng kể.

### 9.2. Tham chiếu có thể kéo dài vòng đời đối tượng

Ví dụ, một cache, closure hoặc danh sách lịch sử có thể giữ tham chiếu đến đối tượng lâu hơn dự kiến. Không có bản sao payload mới, nhưng đối tượng chưa thể được thu hồi vì vẫn còn đường tham chiếu đến nó.

Do đó, khi phân tích bộ nhớ, không chỉ đếm số lần copy. Cần xem cấu trúc nào giữ tham chiếu và khi nào các tham chiếu đó được giải phóng.

### 9.3. Sao chép có thể tạo đỉnh bộ nhớ tạm thời

Khi mở rộng mảng động, chương trình có thể cần giữ vùng cũ và vùng mới cùng lúc trong quá trình chuyển dữ liệu. Dù sau đó vùng cũ được giải phóng, bộ nhớ đỉnh trong giai đoạn chuyển đổi có thể lớn hơn dung lượng cuối cùng.

Tương tự, deep copy thường giữ cả đồ thị gốc và đồ thị bản sao trong cùng một khoảng thời gian. Nếu payload lớn, chi phí bộ nhớ tạm thời cần được tính vào giới hạn tài nguyên.

## 10. Quy trình đọc mã để tìm bản sao ẩn

Khi phân tích một hàm hoặc thuật toán làm việc với đối tượng, hãy kiểm tra:

1. Tham số nhận giá trị trực tiếp, tham chiếu, con trỏ hay quyền sở hữu?
2. Phép gán chỉ sao chép tham chiếu hay gọi copy constructor/clone?
3. Hàm có tạo danh sách, mảng, chuỗi hoặc đối tượng mới không?
4. Slice trả về view hay bản sao?
5. Các thao tác map, filter, sorted, concat có tạo bộ sưu tập mới không?
6. Có nối chuỗi lặp lại hoặc tạo bản sao trong vòng lặp không?
7. Có copy-on-write, move semantics hoặc structural sharing không?
8. Cấu trúc dữ liệu có thể mở rộng dung lượng và sao chép phần tử không?
9. Tham chiếu nào giữ đối tượng sống sau khi hàm kết thúc?
10. Bộ nhớ đỉnh và lượng cấp phát tích lũy là bao nhiêu?

Sau khi xác định ngữ nghĩa, gắn chi phí cho từng thao tác:

- Sao chép tham chiếu: thường \(O(1)\).
- Duyệt n phần tử: \(O(n)\).
- Sao chép n phần tử: \(\Theta(n)\).
- Sao chép B byte: \(\Theta(B)\).
- Deep copy đồ thị: thường \(\Theta(V+E+B)\) theo mô hình duyệt có ghi nhớ.
- Thao tác mở rộng mảng động: có thể \(O(n)\) cho một lần, nhưng \(O(1)\) khấu hao cho mỗi lần thêm trong chiến lược tăng dung lượng hình học.

## 11. Những lỗi thường gặp

- **Cho rằng truyền tham chiếu đồng nghĩa với deep copy.** Truyền một tham chiếu thường không sao chép payload của đối tượng.
- **Cho rằng truyền tham chiếu làm mọi thao tác đều miễn phí.** Hàm vẫn có thể clone, slice, nối chuỗi hoặc tạo cấu trúc dữ liệu mới.
- **Nhầm gán biến với sao chép đối tượng.** Hai biến có thể cùng trỏ đến một đối tượng.
- **Nhầm sửa đối tượng với gán lại tham số.** Sửa trạng thái đối tượng có thể được nhìn thấy bên ngoài; gán lại biến tham số thường chỉ đổi biến cục bộ nếu tham số nhận tham chiếu theo giá trị.
- **Giả định mọi slice đều là view.** Một số kiểu dữ liệu tạo bản sao, một số kiểu khác chia sẻ vùng dữ liệu.
- **Coi shallow copy là deep copy.** Vùng chứa mới vẫn có thể chia sẻ các đối tượng con.
- **Bỏ qua bản sao trong vòng lặp.** Một lát cắt hoặc chuỗi mới ở mỗi vòng có thể làm tổng chi phí tăng từ tuyến tính lên bậc hai.
- **Coi move luôn có chi phí \(O(1)\).** Kiểu dữ liệu có thể phải di chuyển từng phần tử.
- **Chỉ đếm số bản sao mà không xét vòng đời.** Một tham chiếu có thể giữ đối tượng sống và làm tăng bộ nhớ đỉnh.
- **Dựa vào tối ưu của trình biên dịch mà không có bảo đảm.** Copy elision, COW hoặc tối ưu chuỗi phụ thuộc ngôn ngữ và triển khai.

## 12. Câu hỏi tự kiểm tra

1. Khi gán b = a trong mô hình tham chiếu, điều gì được sao chép và hai biến có thể cùng trỏ đến đâu?
2. Vì sao thay đổi một đối tượng qua biến b có thể được nhìn thấy qua biến a?
3. Trong Python, tại sao truyền một danh sách vào hàm không tự tạo bản sao, nhưng items[1:] lại có thể tạo danh sách mới?
4. Sao chép nông khác sao chép sâu ở điểm nào?
5. Nếu deep copy duyệt một đồ thị đối tượng, vì sao cần bảng ghi nhớ để xử lý chu trình và tham chiếu dùng chung?
6. Vì sao vòng lặp gọi process(items[i:]) có thể tạo tổng chi phí sao chép \(\Theta(n^2)\)?
7. Copy-on-write có thể làm thao tác nào rẻ đi và chi phí có thể xuất hiện ở thời điểm nào?
8. Move semantics khác clone ở điểm nào về quyền sở hữu và lượng dữ liệu phải sao chép?
9. Vì sao số lượng đối tượng được cấp phát tích lũy có thể khác bộ nhớ đỉnh?
10. Khi đọc một API slice hoặc collection transformation, cần kiểm tra điều gì để biết nó trả về view hay bản sao?

Truyền tham chiếu giúp tránh nhân đôi payload trong nhiều tình huống, nhưng không loại bỏ chi phí của việc tạo cấu trúc mới, duyệt dữ liệu hoặc thay đổi quyền sở hữu. Phân biệt rõ tham chiếu, aliasing, sao chép nông, sao chép sâu và các thao tác của thư viện sẽ giúp xây dựng mô hình thời gian và bộ nhớ sát với hành vi thực tế của thuật toán.

