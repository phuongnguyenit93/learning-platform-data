# Chia sẻ dữ liệu, lát cắt và sao chép mảng con

Khi một thuật toán chỉ cần xử lý một phần của mảng, ta có thể tạo **lát cắt** (*slice*) để truy cập đoạn dữ liệu đó. Tùy ngôn ngữ và cấu trúc dữ liệu, lát cắt có thể là một **view** (đối tượng nhìn vào vùng dữ liệu gốc) hoặc là một **bản sao** chứa các phần tử được chọn. Hai cách này có hành vi và chi phí rất khác nhau.

Một view thường được tạo bằng cách lưu tham chiếu đến vùng dữ liệu gốc cùng vị trí bắt đầu, độ dài và có thể cả bước nhảy giữa các phần tử. Việc tạo view thường có chi phí hằng số. Bản sao phải cấp phát vùng chứa mới và chuyển các phần tử được chọn, nên thời gian và bộ nhớ tăng theo số phần tử được sao chép.

Phân tích thuật toán cần tính cả chi phí tạo lát cắt, thời gian truy cập, bộ nhớ phụ, vòng đời vùng dữ liệu gốc và tác động của việc chia sẻ lên tính đúng đắn. Một thao tác nhìn qua có vẻ ngắn như **sub = values[left:right]** có thể sao chép hàng triệu phần tử trong một ngôn ngữ, nhưng chỉ tạo một mô tả vùng dữ liệu trong ngôn ngữ khác.

## 1. Mảng con và lát cắt là gì?

Giả sử mảng có \(n\) phần tử:

\[
A = [a_0,a_1,\ldots,a_{n-1}]
\]

Một đoạn liên tiếp từ vị trí \(l\) đến trước vị trí \(r\) được ký hiệu là đoạn nửa mở:

\[
A[l:r] = [a_l,a_{l+1},\ldots,a_{r-1}]
\]

Độ dài đoạn là:

\[
k = r-l
\]

với điều kiện \(0\leq l\leq r\leq n\).

Đoạn nửa mở có một số ưu điểm:

- Độ dài bằng hiệu hai chỉ số \(r-l\).
- Hai đoạn liền nhau có thể ghép mà không lặp phần tử biên: \(A[l:m]\) và \(A[m:r]\).
- Đoạn rỗng được biểu diễn tự nhiên khi \(l=r\).
- Chỉ số cuối \(r\) chính là vị trí bắt đầu của phần tiếp theo.

Một **mảng con** có thể được biểu diễn bằng nhiều cách:

- Bản sao độc lập chứa \(k\) phần tử.
- View tham chiếu đến mảng gốc và mô tả đoạn cần truy cập.
- Một cặp chỉ số \((l,r)\) cùng tham chiếu đến mảng gốc, chưa cần tạo đối tượng lát cắt riêng.
- Một cấu trúc dữ liệu con dùng chung các nút hoặc vùng lưu trữ với cấu trúc ban đầu.

Vì vậy, cần phân biệt ý nghĩa logic “chọn một đoạn” với cách cài đặt vật lý “sao chép phần tử” hay “chia sẻ vùng nhớ”.

## 2. View và bản sao khác nhau như thế nào?

Xét một mảng gốc **values** và đoạn từ **left** đến **right**.

**View** lưu thông tin để truy cập vùng dữ liệu gốc. Nó không tạo bản lưu riêng cho từng phần tử. Khi đọc một phần tử qua view, chương trình thực chất đọc phần tử tương ứng trong vùng dữ liệu gốc.

**Bản sao** cấp phát vùng lưu trữ mới và chép các phần tử được chọn vào vùng đó. Việc thay đổi phần tử trong bản sao thường không làm thay đổi phần tử tương ứng trong mảng gốc.

| Đặc điểm | View chia sẻ dữ liệu | Bản sao mảng con |
|---|---|---|
| Tạo lát cắt | Thường \(O(1)\) nếu chỉ tạo metadata | \(O(k)\) để sao chép \(k\) phần tử |
| Bộ nhớ bổ sung lúc tạo | Thường \(O(1)\) metadata | \(O(k)\) vùng chứa mới |
| Đọc phần tử | Truy cập vùng gốc qua offset/bước nhảy | Truy cập vùng bản sao |
| Ghi phần tử | Có thể thay đổi dữ liệu gốc | Thay đổi vùng chứa riêng |
| Quan hệ vòng đời | View phụ thuộc vùng dữ liệu gốc | Bản sao có thể tồn tại độc lập |
| Tính cục bộ dữ liệu | Phụ thuộc cách view ánh xạ vùng gốc | Có thể tạo bố trí liên tiếp, thuận lợi cho quét |
| Rủi ro chính | Thay đổi ngoài ý muốn, giữ vùng gốc sống lâu | Tốn thời gian và bộ nhớ để sao chép |

Các mức \(O(1)\) và \(O(k)\) là mô hình phổ biến khi metadata có kích thước cố định và mỗi phần tử có thể được chuyển bằng một thao tác cơ bản. Nếu phần tử là đối tượng lớn, việc sao chép sâu có thể tốn thêm chi phí theo kích thước dữ liệu mà đối tượng tham chiếu đến.

## 3. Tạo view thường chỉ cần lưu metadata

Một view trên mảng một chiều có thể được mô tả bằng:

\[
V=(A,o,k,s)
\]

Trong đó:

- \(A\) là vùng dữ liệu gốc.
- \(o\) là offset của phần tử đầu tiên.
- \(k\) là số phần tử được nhìn thấy.
- \(s\) là bước nhảy giữa hai phần tử liên tiếp.

Phần tử thứ \(i\) trong view được ánh xạ đến:

\[
V[i]=A[o+i\cdot s]
\]

Với lát cắt liên tiếp, \(s=1\). Tạo view chỉ cần lưu tham chiếu, offset, độ dài và bước nhảy, nên thường mất \(O(1)\) thời gian và \(O(1)\) bộ nhớ metadata.

Ví dụ, nếu **A** có 1.000.000 phần tử và view chọn 100 phần tử từ vị trí 400.000, view không cần cấp phát thêm vùng chứa cho 100 phần tử. Nó chỉ cần mô tả rằng dữ liệu cần truy cập bắt đầu tại offset đó và có độ dài 100.

Tuy nhiên, mỗi lần truy cập view vẫn phải tính địa chỉ phần tử tương ứng. Với một view đơn giản, thao tác truy cập vẫn là \(O(1)\), nhưng hệ số thực tế có thể lớn hơn truy cập trực tiếp vì cần xử lý offset và stride. View nhiều chiều có thể cần tính toán ánh xạ phức tạp hơn.

## 4. Sao chép mảng con có chi phí theo độ dài đoạn

Nếu cần một bản sao độc lập của \(A[l:r]\), thuật toán phải đọc \(k=r-l\) phần tử và ghi chúng vào vùng mới.

~~~python
def copy_range(values, left, right):
    result = []
    for index in range(left, right):
        result.append(values[index])
    return result
~~~

Với \(k\) phần tử:

- Thời gian sao chép: \(\Theta(k)\).
- Bộ nhớ bổ sung cho mảng kết quả: \(\Theta(k)\).
- Nếu phần tử có kích thước cố định, lượng dữ liệu được chuyển tỷ lệ với \(k\).
- Nếu chỉ sao chép tham chiếu đến đối tượng, bản thân đối tượng không nhất thiết được nhân bản.

Nếu \(k=n\), sao chép toàn mảng tốn \(\Theta(n)\). Nếu \(k\) là hằng số, chi phí là \(O(1)\) theo \(n\), dù vẫn cần lưu ý chi phí cố định của cấp phát.

Một thuật toán đệ quy chia mảng thành hai nửa có thể tạo bản sao ở mỗi lần chia. Nếu ở mỗi mức tổng số phần tử được sao chép là \(n\) và có \(\log n\) mức, tổng chi phí sao chép có thể đạt:

\[
\Theta(n\log n)
\]

Chi phí này có thể làm thay đổi độ phức tạp của thuật toán nếu phân tích ban đầu chỉ đếm phép so sánh hoặc phép tính mà bỏ qua thao tác tạo mảng con.

## 5. Bản sao nông và bản sao sâu

Khi phần tử của mảng là các giá trị đơn giản như số nguyên hoặc ký tự, khái niệm sao chép thường dễ hiểu. Nhưng nếu phần tử là tham chiếu đến đối tượng, cần phân biệt:

- **Bản sao nông** (*shallow copy*): tạo vùng chứa mới nhưng chép các giá trị hoặc tham chiếu phần tử vào vùng mới. Các đối tượng được tham chiếu vẫn có thể dùng chung.
- **Bản sao sâu** (*deep copy*): sao chép cả những đối tượng được tham chiếu theo quy tắc của thư viện hoặc ngôn ngữ. Chi phí phụ thuộc vào toàn bộ đồ thị đối tượng có thể truy cập.

Ví dụ với Python:

~~~python
original = [[1, 2], [3, 4]]
shallow = original[:]

shallow[0] = [9, 9]       # Chỉ thay phần tử ở danh sách ngoài
shallow[1][0] = 8         # Sửa danh sách con đang được chia sẻ
~~~

Sau thao tác thứ nhất, phần tử đầu tiên của **original** vẫn là **[1, 2]**, vì danh sách ngoài của **shallow** là vùng chứa mới. Sau thao tác thứ hai, **original[1][0]** cũng thành **8**, vì cả hai danh sách ngoài vẫn tham chiếu đến cùng một danh sách con ở vị trí thứ hai.

Nếu cần độc lập cả cấu trúc lồng nhau, có thể dùng cơ chế sao chép sâu phù hợp. Nhưng bản sao sâu có thể tốn thời gian và bộ nhớ tỷ lệ với tổng số đối tượng và liên kết được sao chép, không chỉ số phần tử ở lớp ngoài.

Không nên gọi một bản sao là “độc lập hoàn toàn” nếu các đối tượng con vẫn được chia sẻ.

## 6. Cách các ngôn ngữ biểu diễn lát cắt

Từ khóa hoặc cú pháp giống nhau không bảo đảm ngữ nghĩa giống nhau. Cần biết API cụ thể trả về view hay bản sao.

| Ngôn ngữ/API | Hành vi thường gặp | Hệ quả phân tích |
|---|---|---|
| Python **list[a:b]** | Tạo danh sách mới, sao chép các tham chiếu phần tử | \(O(k)\) thời gian và \(O(k)\) vùng chứa; là bản sao nông |
| Python **array** hoặc thư viện mảng chuyên dụng | Phụ thuộc kiểu và API | Cần đọc tài liệu để xác định view hay copy |
| NumPy basic slicing, ví dụ **A[a:b]** | Thường tạo view chia sẻ vùng dữ liệu | Metadata thường \(O(1)\); thay đổi có thể thấy ở cả hai phía |
| NumPy advanced indexing, ví dụ chọn bằng danh sách chỉ số hoặc mặt nạ | Tạo bản sao | Chi phí tỷ lệ số phần tử được chọn |
| Java **Arrays.copyOfRange** | Tạo mảng mới | \(O(k)\) thời gian và bộ nhớ |
| JavaScript **TypedArray.subarray()** | Tạo view trên cùng **ArrayBuffer** | Không sao chép phần tử; có chia sẻ thay đổi |
| JavaScript **TypedArray.slice()** | Tạo bản sao mới | Chi phí theo số phần tử được sao chép |
| Go slice **a[l:r]** | Tạo slice header cùng chia sẻ backing array | Metadata \(O(1)\); ghi qua slice có thể sửa mảng gốc |
| C++ **std::span** hoặc **std::string_view** | View không sở hữu dữ liệu | Không sao chép; phải bảo đảm vùng gốc còn sống |

Các quy tắc trên là hành vi phổ biến của những API được nêu. Với kiểu dữ liệu, phiên bản thư viện hoặc thao tác khác, hãy kiểm tra tài liệu cụ thể. Đừng suy luận chỉ từ tên hàm **slice**, **subarray** hay cú pháp dấu ngoặc vuông.

### Ví dụ Python: list slice là bản sao nông

~~~python
values = [10, 20, 30, 40, 50]
part = values[1:4]

part[0] = 99

print(values)  # [10, 20, 30, 40, 50]
print(part)    # [99, 30, 40]
~~~

Danh sách **part** là vùng chứa mới. Việc thay một phần tử trong **part** không thay phần tử tương ứng của **values**. Nhưng nếu phần tử là đối tượng có thể thay đổi, các tham chiếu đến đối tượng đó có thể vẫn được chia sẻ như ví dụ bản sao nông ở trên.

### Ví dụ NumPy: basic slice là view

~~~python
import numpy as np

values = np.array([10, 20, 30, 40, 50])
part = values[1:4]

part[0] = 99

print(values)  # [10, 99, 30, 40, 50]
print(part)    # [99, 30, 40]
~~~

Ở đây, **part** nhìn vào vùng dữ liệu của **values**. Thay đổi qua view làm thay đổi dữ liệu gốc. Nếu cần một vùng độc lập, có thể gọi **copy()**.

## 7. Chia sẻ dữ liệu tạo ra aliasing

**Aliasing** xảy ra khi nhiều biến hoặc đối tượng truy cập cùng một vùng dữ liệu. Khi một phía ghi vào vùng đó, các phía còn lại có thể quan sát được thay đổi.

Ví dụ:

~~~python
values = [1, 2, 3, 4]
left = values[0:3]
right = values[1:4]
~~~

Với Python list, **left** và **right** là hai bản sao nông riêng biệt. Nhưng nếu đây là hai view trên cùng một mảng, chúng sẽ chồng lấn vùng dữ liệu: **left** và **right** cùng nhìn thấy một số phần tử.

Aliasing có thể hữu ích:

- Tránh sao chép các vùng dữ liệu lớn.
- Cho phép nhiều hàm đọc cùng dữ liệu.
- Chia sẻ một bộ đệm giữa các thành phần.
- Tạo view cho ma trận con hoặc cửa sổ trượt.
- Giảm chi phí truyền dữ liệu giữa các bước tính toán.

Nhưng nó cũng tạo rủi ro:

- Hàm thay đổi dữ liệu làm ảnh hưởng đến nơi gọi.
- Một phần của thuật toán ghi đè dữ liệu mà phần khác chưa xử lý.
- Hai luồng cùng ghi gây race condition.
- Kết quả phụ thuộc thứ tự thực hiện.
- Khó xác định thành phần nào chịu trách nhiệm cập nhật dữ liệu.

Một hợp đồng hàm nên nói rõ tham số được đọc, được sửa hay được giữ nguyên. Nếu hàm nhận view có thể ghi, người gọi cần biết rằng dữ liệu gốc có thể thay đổi.

## 8. View có thể giữ vùng nhớ gốc sống lâu hơn dự kiến

Một điểm dễ bị bỏ sót khi phân tích bộ nhớ là vòng đời của vùng dữ liệu gốc.

Giả sử mảng gốc có \(n\) phần tử nhưng chương trình chỉ giữ view gồm \(k\) phần tử, với \(k\ll n\). Nếu view giữ tham chiếu đến toàn bộ backing array, vùng nhớ chứa \(n\) phần tử có thể chưa được giải phóng dù chương trình không còn cần phần lớn dữ liệu.

Ví dụ về tình huống:

1. Đọc một bộ đệm lớn vào bộ nhớ.
2. Tạo view cho một đoạn nhỏ.
3. Lưu view trong cache hoặc danh sách kết quả lâu dài.
4. Bỏ tham chiếu trực tiếp đến bộ đệm gốc.
5. View vẫn giữ backing array sống.

Khi đó bộ nhớ được giữ lại có thể là \(O(n)\), dù độ dài view chỉ là \(O(k)\).

Nếu cần giữ đoạn nhỏ lâu dài và không cần truy cập phần còn lại, tạo bản sao \(O(k)\) có thể giảm lượng bộ nhớ được giữ. Như vậy, sao chép đôi khi tiết kiệm bộ nhớ dài hạn dù tốn thêm chi phí ban đầu.

Cần phân biệt:

- **Bộ nhớ cấp phát mới:** vùng chứa mới mà thao tác tạo ra.
- **Bộ nhớ được giữ sống:** tổng vùng nhớ chưa thể giải phóng vì còn tham chiếu.
- **Bộ nhớ đỉnh:** lượng bộ nhớ đồng thời được sử dụng trong giai đoạn cao nhất.

Ba số đo này có thể khác nhau. View giảm bộ nhớ cấp phát mới nhưng không nhất thiết giảm bộ nhớ được giữ sống.

## 9. Lát cắt không liên tiếp và bước nhảy (stride)

Một view không nhất thiết mô tả các phần tử liên tiếp. Nó có thể dùng bước nhảy \(s>1\):

\[
V[i]=A[o+i\cdot s]
\]

Ví dụ, chọn mỗi phần tử thứ hai tạo view có \(s=2\). Việc tạo view vẫn có thể là \(O(1)\), nhưng khi quét \(k\) phần tử, chương trình truy cập các vị trí cách nhau trong mảng gốc.

Bước nhảy lớn có thể làm giảm tính cục bộ cache:

- Một cache line được nạp nhưng chương trình chỉ sử dụng một phần nhỏ.
- Các lần truy cập có thể nằm trên nhiều trang bộ nhớ.
- Phần cứng khó dự đoán truy cập tuần tự hơn.
- SIMD hoặc các thao tác vector hóa có thể khó tận dụng hơn tùy bố trí dữ liệu.

Một bản sao liên tiếp có chi phí tạo \(O(k)\), nhưng sau đó có thể quét hiệu quả hơn nhờ bố trí liền kề. Đây là một đánh đổi giữa chi phí sao chép ban đầu và chi phí truy cập lặp lại.

## 10. Mảng hai chiều: view hàng, cột và khối con

Giả sử ma trận \(A\) có \(r\) hàng và \(c\) cột, lưu theo thứ tự hàng (*row-major*). Phần tử \(A[i][j]\) nằm tại vị trí tuyến tính tương ứng với:

\[
offset(i,j)=i\cdot c+j
\]

Một khối con gồm các hàng từ \(r_1\) đến trước \(r_2\) và cột từ \(c_1\) đến trước \(c_2\) có thể được biểu diễn bằng view với offset đầu, số hàng, số cột và stride.

Nếu khối con liên tiếp theo từng hàng, view có thể tránh sao chép toàn bộ phần tử. Nhưng một cột đơn lẻ trong bố trí row-major thường có các phần tử cách nhau \(c\) vị trí. View cột không cần sao chép nhưng truy cập có stride lớn.

Ví dụ, nếu cần quét nhiều lần một cột của ma trận rất lớn, có thể cân nhắc sao chép cột thành mảng liên tiếp. Chi phí sao chép là \(O(r)\); mỗi lượt quét sau đó vẫn là \(O(r)\) về số phép truy cập nhưng có thể có hằng số nhỏ hơn do cache locality tốt hơn.

Nếu chỉ cần đọc một lần, view có thể tiết kiệm chi phí chuẩn bị. Nếu cần nhiều lượt tính toán, bản sao liên tiếp có thể bù lại chi phí ban đầu.

Bố trí cột (*column-major*) có đặc điểm ngược lại: phần tử cùng cột liên tiếp trong bộ nhớ, còn quét theo hàng có stride. Phân tích phải dựa vào layout thật của mảng, không chỉ hình dạng logic của ma trận.

## 11. Sao chép vùng dữ liệu có chồng lấn

Khi nguồn và đích là hai lát cắt trên cùng một mảng, chúng có thể chồng lấn. Nếu sao chép theo thứ tự không phù hợp, thao tác ghi có thể phá hủy dữ liệu nguồn chưa được đọc.

Ví dụ, muốn dịch các phần tử sang phải một vị trí trong cùng mảng:

~~~text
Trước: [A, B, C, D, _]
Sau:   [A, A, B, C, D]
~~~

Nếu duyệt từ trái sang phải và ghi đè lên vị trí kế tiếp, giá trị cũ có thể bị mất trước khi được sao chép. Có hai cách thường dùng:

- Sao chép từ phải sang trái khi đích nằm sau nguồn.
- Dùng thao tác sao chép có bảo đảm xử lý vùng chồng lấn, tương tự ngữ nghĩa của **memmove**.

**memcpy** trong C yêu cầu vùng nguồn và đích không chồng lấn; nếu chồng lấn, hành vi không được bảo đảm. **memmove** được thiết kế để xử lý trường hợp chồng lấn. Với các ngôn ngữ/API khác, cần kiểm tra hợp đồng thao tác tương ứng.

Phân tích thời gian của việc di chuyển \(k\) phần tử vẫn là \(O(k)\), nhưng hướng sao chép và bảo đảm chồng lấn là điều kiện quan trọng để giữ tính đúng.

## 12. Chia sẻ dữ liệu an toàn giữa các hàm và luồng

Chia sẻ vùng nhớ giúp tránh sao chép, nhưng cần có quy tắc sở hữu và sửa đổi rõ ràng.

Một số nguyên tắc hữu ích:

- **Chia sẻ chỉ đọc:** nhiều thành phần có thể đọc cùng vùng dữ liệu mà không gây xung đột ghi.
- **Chuyển quyền sở hữu:** một thành phần chịu trách nhiệm sửa dữ liệu; các thành phần khác không sửa đồng thời.
- **Sao chép khi cần cô lập:** tạo bản sao cho thành phần cần thay đổi độc lập.
- **Đồng bộ hóa:** nếu nhiều luồng cần ghi vào cùng vùng dữ liệu, dùng khóa, atomic hoặc cơ chế đồng bộ phù hợp.
- **Bảo đảm vòng đời:** view không được sử dụng sau khi vùng dữ liệu gốc bị giải phóng hoặc tái sử dụng.
- **Ghi rõ hợp đồng API:** tài liệu hàm nên nói rõ dữ liệu được chia sẻ, được sao chép và có thể bị thay đổi hay không.

Với dữ liệu bất biến, chia sẻ thường đơn giản hơn vì không có thao tác ghi làm thay đổi quan sát của thành phần khác. Cấu trúc dữ liệu bất biến hoặc persistent data structure có thể chia sẻ các phần không đổi và chỉ tạo nút mới cho phần thay đổi. Cách này tránh sao chép toàn bộ cấu trúc, nhưng cần phân tích thêm số nút mới, quản lý bộ nhớ và chi phí truy cập.

Copy-on-write là một chiến lược khác: nhiều bên ban đầu chia sẻ dữ liệu; khi một bên cần sửa, hệ thống tạo bản sao của phần bị sửa trước khi ghi. Nó có thể tiết kiệm bộ nhớ nếu phần lớn dữ liệu chỉ đọc, nhưng chi phí ghi đầu tiên có thể tăng.

## 13. So sánh tổng chi phí: view hay bản sao?

Giả sử cần xử lý \(k\) phần tử và thực hiện \(q\) lượt quét.

Gọi:

- \(C_{\text{copy}}(k)\): chi phí tạo bản sao, thường \(\Theta(k)\).
- \(S_{\text{view}}(k)\): chi phí một lượt quét qua view.
- \(S_{\text{copy}}(k)\): chi phí một lượt quét qua bản sao liên tiếp.

Tổng chi phí của view:

\[
T_{\text{view}}=qS_{\text{view}}(k)
\]

Tổng chi phí của bản sao:

\[
T_{\text{copy}}=C_{\text{copy}}(k)+qS_{\text{copy}}(k)
\]

Bản sao có lợi về thời gian khi:

\[
q\big(S_{\text{view}}(k)-S_{\text{copy}}(k)\big)
>
C_{\text{copy}}(k)
\]

Nếu view liên tiếp và truy cập tốt, chênh lệch thời gian quét có thể nhỏ, nên bản sao khó bù chi phí. Nếu view có stride lớn và được quét nhiều lần, bản sao liên tiếp có thể đáng giá.

Đây là mô hình có xét hằng số thực tế; ký pháp tiệm cận đơn thuần có thể cho cả hai cách cùng \(O(qk)\) nhưng không thể hiện chênh lệch cache locality.

Ngoài thời gian, cần so sánh bộ nhớ:

- View cần metadata nhỏ nhưng có thể giữ backing array lớn sống lâu.
- Bản sao cần \(O(k)\) bộ nhớ mới, nhưng có thể cho phép giải phóng vùng gốc.
- Nếu nhiều view cùng chia sẻ một vùng gốc, tổng metadata có thể nhỏ nhưng vùng dữ liệu vẫn chỉ được giữ một lần.
- Nếu tạo nhiều bản sao, bộ nhớ có thể tăng theo tổng số phần tử được nhân bản.

## 14. Ví dụ tổng hợp: xử lý một cửa sổ con nhiều lần

Giả sử một ứng dụng nhận mảng cảm biến \(A\) có \(n\) mẫu và cần tính nhiều thống kê trên một cửa sổ gồm \(k\) mẫu.

**Phương án dùng view:**

~~~python
window = make_view(A, start, length=k)
for _ in range(q):
    analyze(window)
~~~

Nếu tạo view \(O(1)\), mỗi lượt phân tích đọc \(k\) phần tử, tổng chi phí lý thuyết là \(O(qk)\). Bộ nhớ metadata là \(O(1)\), nhưng view giữ tham chiếu đến vùng dữ liệu gốc.

**Phương án sao chép:**

~~~python
window = copy_range(A, start, start + k)
for _ in range(q):
    analyze(window)
~~~

Chi phí tạo bản sao là \(O(k)\), mỗi lượt phân tích vẫn \(O(k)\), tổng cộng:

\[
T(n,k,q)=O(k+qk)
\]

Bộ nhớ bổ sung là \(O(k)\). Nếu cửa sổ là đoạn liên tiếp, việc quét bản sao có thể có tính cục bộ tốt. Nếu view chỉ là một vùng liên tiếp trên mảng gốc, tốc độ quét có thể gần tương đương.

Nếu cửa sổ là các mẫu cách nhau theo stride lớn, bản sao liên tiếp có thể nhanh hơn ở các lượt quét sau. Nếu chỉ phân tích một lần, tạo view thường tránh được chi phí sao chép không cần thiết.

## 15. Cách chọn giữa chia sẻ và sao chép

Trước khi tạo lát cắt hoặc truyền mảng con cho hàm khác, hãy xem xét:

1. **Kích thước đoạn \(k\):** sao chép bao nhiêu phần tử, và chi phí đó có đáng kể so với phần xử lý tiếp theo không?
2. **Số lần sử dụng \(q\):** dữ liệu được đọc một lần hay nhiều lần?
3. **Ngữ nghĩa API:** thao tác tạo slice trả về view, bản sao nông hay bản sao sâu?
4. **Khả năng sửa đổi:** bên nhận có cần ghi dữ liệu không? Ghi có được phép ảnh hưởng đến nguồn không?
5. **Vòng đời:** view có giữ một backing array lớn sống lâu hơn dự kiến không?
6. **Bố trí dữ liệu:** vùng được chọn liên tiếp hay có stride? Cache locality có quan trọng không?
7. **Chồng lấn:** nguồn và đích có dùng chung vùng nhớ không? API có bảo đảm hành vi khi chồng lấn?
8. **Đồng thời:** có nhiều luồng hoặc thành phần cùng truy cập và sửa dữ liệu không?
9. **Giới hạn bộ nhớ:** hệ thống ưu tiên tránh cấp phát hay cần giải phóng vùng gốc sớm?

Một quy tắc thực tế là dùng view khi cần truy cập một vùng dữ liệu trong thời gian ngắn, chủ yếu đọc và vùng gốc có vòng đời rõ ràng. Dùng bản sao khi cần cô lập thay đổi, giữ đoạn nhỏ lâu dài mà không muốn giữ mảng lớn, hoặc cần bố trí liên tiếp để quét nhiều lần. Quyết định cuối cùng nên dựa trên hợp đồng API và workload thực tế.

## 16. Những lỗi thường gặp khi phân tích

**Cho rằng mọi cú pháp slice đều tạo view.** Python list slice tạo bản sao nông; NumPy basic slice thường tạo view; JavaScript TypedArray có **subarray()** và **slice()** với ngữ nghĩa khác nhau. Phải kiểm tra API cụ thể.

**Cho rằng bản sao nông là bản sao độc lập hoàn toàn.** Vùng chứa mới có thể vẫn tham chiếu đến cùng đối tượng con.

**Chỉ tính metadata của view.** View có thể giữ backing array lớn sống lâu, làm bộ nhớ thực tế được giữ lại cao hơn nhiều so với metadata.

**Bỏ qua chi phí sao chép trong đệ quy.** Tạo mảng con ở mỗi lời gọi có thể thêm một tầng chi phí, thậm chí làm tăng bậc độ phức tạp.

**Cho rằng view luôn nhanh hơn.** View tránh sao chép nhưng có thể có stride lớn, truy cập cache kém hoặc giữ vùng nhớ lớn.

**Cho rằng copy luôn tốn kém hơn về tổng thể.** Copy tốn chi phí ban đầu nhưng có thể cải thiện locality hoặc giảm bộ nhớ được giữ sống trong thời gian dài.

**Không xét aliasing.** Một hàm sửa view có thể thay đổi dữ liệu mà bên gọi đang sử dụng.

**Sao chép vùng chồng lấn sai hướng.** Thao tác ghi có thể phá hủy dữ liệu nguồn chưa được đọc.

**Không phân biệt thời gian với bộ nhớ.** View có thể tạo trong \(O(1)\) thời gian nhưng vẫn giữ \(O(n)\) vùng dữ liệu gốc; bản sao tốn \(O(k)\) thời gian và \(O(k)\) bộ nhớ mới.

## 17. Tự kiểm tra

**Câu 1.** Một view chọn \(k\) phần tử từ mảng \(n\) phần tử. Nếu view chỉ lưu tham chiếu, offset và độ dài, chi phí tạo view thường là bao nhiêu?

**Gợi ý:** \(O(1)\) thời gian và \(O(1)\) bộ nhớ metadata, giả sử mô tả view có số trường cố định.

**Câu 2.** Sao chép một đoạn gồm \(k\) phần tử có thời gian và bộ nhớ bổ sung bậc nào?

**Gợi ý:** \(\Theta(k)\) thời gian và \(\Theta(k)\) bộ nhớ cho vùng chứa mới, nếu mỗi phần tử được sao chép bằng thao tác hằng số.

**Câu 3.** Vì sao Python list slice là bản sao nông mà không phải bản sao sâu?

**Gợi ý:** Nó tạo danh sách ngoài mới nhưng chép các tham chiếu phần tử; các đối tượng con có thể vẫn được dùng chung.

**Câu 4.** Một view chỉ dài 20 phần tử nhưng được tạo từ mảng có 10 triệu phần tử. Vì sao bộ nhớ được giữ sống có thể vẫn rất lớn?

**Gợi ý:** View giữ tham chiếu đến backing array; vùng gốc có thể chưa được giải phóng khi view còn tồn tại.

**Câu 5.** Khi nào sao chép một cột ma trận row-major có thể nhanh hơn dùng view cột?

**Gợi ý:** Khi cột được quét nhiều lần, stride lớn làm truy cập kém cục bộ; bản sao liên tiếp có thể bù chi phí sao chép qua nhiều lượt.

**Câu 6.** Hai lát cắt trên cùng mảng có vùng chồng lấn. Vì sao phải chú ý hướng sao chép?

**Gợi ý:** Ghi vào đích có thể ghi đè phần nguồn chưa được đọc. Cần chọn hướng phù hợp hoặc dùng API có bảo đảm xử lý vùng chồng lấn.

**Câu 7.** Một hàm nhận view và sửa phần tử đầu tiên. Điều gì cần được ghi rõ trong hợp đồng hàm?

**Gợi ý:** Cần nói rằng hàm có thể thay đổi dữ liệu gốc qua view, để bên gọi biết tác động phụ và tránh chia sẻ ghi ngoài ý muốn.

