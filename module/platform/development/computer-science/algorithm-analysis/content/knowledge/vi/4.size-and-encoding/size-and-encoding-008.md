# Chi phí theo đầu vào nén và theo dữ liệu sau giải nén

Một tệp nén có thể rất nhỏ nhưng khi giải nén lại tạo ra một lượng dữ liệu lớn. Vì vậy, khi phân tích thuật toán xử lý dữ liệu nén, chỉ dùng kích thước tệp đầu vào làm tham số có thể dẫn đến kết luận sai về thời gian và bộ nhớ.

Ta cần phân biệt ít nhất hai đại lượng:

- \(m\): kích thước của biểu diễn đã mã hóa hoặc đã nén.
- \(n\): kích thước của dữ liệu sau khi giải mã hoặc giải nén.

Một thuật toán có thể chỉ đọc và phân tích cấu trúc nén, hoặc có thể giải nén dữ liệu rồi xử lý từng phần tử. Hai cách làm này có chi phí khác nhau. Bài học trình bày cách xây dựng mô hình theo cả \(m\) và \(n\), tính chi phí giải nén, phân tích bộ nhớ khi xử lý theo luồng và nhận diện những trường hợp dữ liệu nở ra rất lớn.

## 1. Phân biệt kích thước biểu diễn và kích thước dữ liệu

Nén dữ liệu thay đổi cách biểu diễn thông tin. Với nén không mất dữ liệu, quá trình giải nén khôi phục chính xác dữ liệu ban đầu. Kích thước biểu diễn sau nén có thể nhỏ hơn nhiều so với kích thước dữ liệu gốc.

Gọi:

- \(m\) là số byte của tệp nén.
- \(n\) là số byte của dữ liệu sau giải nén.

Hai tham số này mô tả hai đối tượng khác nhau. Một tệp nén 2 MB có thể giải nén thành vài chục MB, vài GB hoặc lớn hơn, tùy định dạng và nội dung.

### 1.1. Hệ số nở dữ liệu

Có thể định nghĩa hệ số nở dữ liệu:

\[
\rho = \frac{n}{m}.
\]

Nếu \(\rho = 5\), mỗi byte đầu vào tương ứng trung bình với năm byte sau giải nén. Khi \(\rho\) lớn, một lượng dữ liệu nén nhỏ có thể tạo ra khối lượng xử lý lớn.

Một số tài liệu dùng tỷ lệ nén theo chiều ngược lại:

\[
c = \frac{m}{n}.
\]

Vì có nhiều quy ước, khi trình bày kết quả cần ghi rõ công thức đang dùng. Trong bài này, \(\rho\) là hệ số nở dữ liệu.

### 1.2. Không thể luôn suy ra \(n\) từ \(m\)

Một số định dạng lưu kích thước dữ liệu gốc trong phần đầu tệp. Với định dạng khác, muốn biết chính xác \(n\), chương trình có thể phải đọc và phân tích cấu trúc nén.

Ngay cả khi biết \(m\), kích thước sau giải nén vẫn có thể rất khác nhau giữa các đầu vào cùng độ dài. Vì vậy, nếu thuật toán tạo ra hoặc duyệt toàn bộ dữ liệu sau giải nén, cận thời gian theo riêng \(m\) có thể không đủ.

Ví dụ, một chuỗi ký hiệu lặp có thể mô tả một đoạn rất dài bằng cách lưu ký hiệu và số lần lặp. Phần biểu diễn chỉ cần lưu số lần lặp bằng số bit tỷ lệ với logarit của giá trị đó, trong khi dữ liệu giải nén có độ dài tỷ lệ với chính giá trị lặp.

### 1.3. Chọn đơn vị đo nhất quán

Khi lập mô hình, cần xác định \(m\) và \(n\) đo bằng gì:

- Byte: phù hợp khi mô tả tệp và vùng nhớ.
- Bit: phù hợp khi phân tích mã hóa và độ dài biểu diễn.
- Ký tự: phù hợp với thuật toán xử lý văn bản, nhưng cần quy định ký tự là byte, code point hay đơn vị khác.
- Phần tử: phù hợp với mảng, bản ghi hoặc cấu trúc dữ liệu sau giải nén.

Không nên cộng trực tiếp số byte với số ký tự nếu chưa quy đổi hoặc xác định rõ mô hình.

## 2. Mô hình chi phí tổng quát

Một chương trình xử lý dữ liệu nén có thể gồm nhiều giai đoạn:

1. Đọc tệp nén.
2. Phân tích header, bảng mã hoặc từ điển.
3. Giải mã và sinh dữ liệu.
4. Xử lý dữ liệu đã giải mã.
5. Ghi kết quả hoặc tạo cấu trúc dữ liệu đầu ra.

Gọi:

- \(T_{\text{read}}(m)\): chi phí đọc biểu diễn nén.
- \(T_{\text{parse}}(m)\): chi phí phân tích cấu trúc mã hóa.
- \(T_{\text{decode}}(m,n)\): chi phí giải mã và sinh dữ liệu.
- \(T_{\text{process}}(n)\): chi phí xử lý dữ liệu đã giải nén.
- \(T_{\text{write}}(q)\): chi phí ghi đầu ra có kích thước \(q\).

Mô hình tổng quát:

\[
T(m,n,q) =
T_{\text{read}}(m)
+ T_{\text{parse}}(m)
+ T_{\text{decode}}(m,n)
+ T_{\text{process}}(n)
+ T_{\text{write}}(q).
\]

Không phải chương trình nào cũng cần tất cả các giai đoạn. Nếu thuật toán xử lý trực tiếp cấu trúc nén, nó có thể không tạo toàn bộ dữ liệu sau giải nén. Khi đó, cần mô hình hóa chi phí thao tác trên biểu diễn nén thay vì cộng một chi phí giải nén đầy đủ.

### 2.1. Khi giải nén cần thời gian tuyến tính theo đầu vào và đầu ra

Với nhiều bộ giải nén thông dụng, nếu mỗi đơn vị mã hóa được phân tích trong thời gian hằng số và mỗi byte đầu ra được sinh trong thời gian hằng số, ta có:

\[
T_{\text{decode}}(m,n) = O(m+n).
\]

Thành phần \(m\) biểu diễn công việc đọc và phân tích mã nén. Thành phần \(n\) biểu diễn công việc sinh dữ liệu đầu ra.

Nếu phải ghi rõ từng byte đã giải nén vào bộ nhớ hoặc thiết bị đầu ra, bản thân thao tác ghi đã cần ít nhất \(\Omega(n)\) thời gian trong mô hình tính theo byte. Vì vậy, không thể kỳ vọng giải nén đầy đủ \(n\) byte trong thời gian chỉ phụ thuộc tuyến tính vào \(m\) khi \(n\) có thể lớn hơn \(m\) rất nhiều.

Cận \(O(m+n)\) là mô hình cho bộ giải nén có chi phí xử lý mã và sinh đầu ra tuyến tính. Một số định dạng có cấu trúc phức tạp, thuật toán giải mã đặc thù hoặc thao tác số học trên bộ đếm lớn có thể cần mô hình chi tiết hơn.

### 2.2. Cộng chi phí giải nén với chi phí thuật toán

Nếu giải nén toàn bộ trước rồi chạy thuật toán có thời gian \(T_A(n)\), ta có:

\[
T_{\text{total}}(m,n) =
T_{\text{decode}}(m,n) + T_A(n).
\]

Nếu giải nén tuyến tính và thuật toán sau giải nén cũng chạy tuyến tính, tổng thời gian là:

\[
T_{\text{total}}(m,n) = O(m+n).
\]

Nếu thuật toán sau giải nén cần \(O(n\log n)\), tổng thời gian là:

\[
T_{\text{total}}(m,n) = O(m+n\log n).
\]

Khi \(n\) lớn hơn nhiều so với \(m\), thành phần theo \(n\) có thể chi phối toàn bộ thời gian. Chỉ báo cáo \(O(m)\) cho chương trình như vậy sẽ bỏ qua chi phí giải nén và xử lý dữ liệu.

### 2.3. Khi nào có thể biểu diễn theo một tham số?

Chỉ khi có quan hệ đã biết giữa \(m\) và \(n\), ta mới có thể rút gọn hàm nhiều tham số.

- Nếu có bảo đảm \(n = O(m)\), một thuật toán \(O(m+n)\) có thể viết gọn thành \(O(m)\).
- Nếu có bảo đảm \(n \leq m^2\), cận \(O(m+n)\) có thể viết thành \(O(m^2)\).
- Nếu không có cận nở dữ liệu, không thể suy ra một cận chỉ theo \(m\) cho thuật toán phải tạo toàn bộ dữ liệu sau giải nén.

Quan hệ giữa \(m\) và \(n\) phải đến từ định dạng, giới hạn đầu vào hoặc giả định bài toán. Không nên mặc định mọi tệp nén đều có hệ số nở bị chặn bởi một hằng số.

## 3. Ví dụ: mã hóa độ dài dãy (Run-Length Encoding)

Mã hóa độ dài dãy (RLE) biểu diễn một chuỗi ký tự lặp bằng ký tự và số lần xuất hiện liên tiếp.

Ví dụ, chuỗi:

~~~text
AAAAABBBCC
~~~

có thể được biểu diễn thành:

~~~text
(A, 5), (B, 3), (C, 2)
~~~

Giả sử mỗi ký hiệu có kích thước cố định và số lần lặp được lưu ở dạng nhị phân. Với một dãy gồm \(n\) ký tự giống nhau, số lần lặp cần \(\Theta(\log n)\) bit để biểu diễn. Vì thế, một biểu diễn rất ngắn có thể mô tả một chuỗi dài.

### 3.1. Giải nén toàn bộ chuỗi

Với \(k\) đoạn lặp, gọi độ dài đoạn thứ \(i\) là \(r_i\). Kích thước dữ liệu sau giải nén là:

\[
n = \sum_{i=1}^{k} r_i.
\]

Bộ giải nén cần đọc \(k\) đoạn mã hóa và sinh tổng cộng \(n\) ký tự. Nếu mỗi ký tự được ghi ra một lần, thời gian là:

\[
T_{\text{decode}} = \Theta(k+n)
\]

trong mô hình mỗi bộ đếm được xử lý trong một từ máy. Nếu tính chi phí đọc các bit của bộ đếm, cần cộng thêm chi phí phân tích biểu diễn, tỷ lệ với số bit mã hóa \(m\).

Do đó, mô hình tổng quát là \(O(m+n)\) khi thao tác đọc mã và ghi từng ký tự đầu ra có chi phí hằng số trên mỗi đơn vị.

### 3.2. Xử lý trực tiếp biểu diễn RLE

Không phải bài toán nào cũng cần tạo lại toàn bộ chuỗi.

Ví dụ, nếu cần đếm tổng số ký tự A, ta có thể duyệt các đoạn RLE và cộng độ dài của những đoạn có ký hiệu A. Thuật toán chỉ cần xem xét \(k\) đoạn thay vì tạo \(n\) ký tự.

Mã giả:

~~~text
countA = 0

for (symbol, runLength) in encodedRuns:
    if symbol == "A":
        countA = countA + runLength

return countA
~~~

Nếu mỗi bộ đếm vừa một từ máy, thời gian xử lý các đoạn là \(O(k)\), cộng với chi phí đọc và phân tích biểu diễn nén. Nếu bộ đếm có thể lớn tùy ý, phép cộng cần chi phí phụ thuộc vào số bit của bộ đếm và kết quả.

Ví dụ này cho thấy một thuật toán có thể làm việc trực tiếp trên biểu diễn nén và tránh chi phí sinh từng phần tử. Việc có thể làm như vậy phụ thuộc vào cấu trúc mã hóa và câu hỏi cần trả lời.

### 3.3. Hai bài toán khác nhau

| Yêu cầu | Cách xử lý | Thành phần chi phí chính |
|---|---|---|
| Tạo lại toàn bộ chuỗi | Giải nén mọi ký tự | \(O(m+n)\) theo mô hình tuyến tính |
| Đếm số ký tự A trong RLE | Duyệt các đoạn và cộng bộ đếm | Đọc mã nén và xử lý \(k\) đoạn |
| Ghi toàn bộ chuỗi ra tệp | Sinh và ghi mọi ký tự | Ít nhất \(\Omega(n)\) thao tác ghi |
| Tính một thống kê có thể suy ra từ các đoạn | Làm việc trực tiếp trên RLE | Phụ thuộc số đoạn và phép tính trên bộ đếm |

Không nên gán cùng một độ phức tạp cho mọi chương trình chỉ vì chúng nhận cùng một tệp nén. Câu hỏi mà thuật toán cần trả lời quyết định liệu có phải mở rộng toàn bộ dữ liệu hay không.

## 4. Thuật toán xử lý trực tiếp dữ liệu nén

Một số thuật toán có thể thao tác trên biểu diễn nén mà không giải nén hoàn toàn. Cách này có thể giảm đáng kể thời gian và bộ nhớ khi cấu trúc nén giữ lại thông tin cần thiết cho phép tính.

### 4.1. Biểu diễn nén có cấu trúc

Các biểu diễn nén có thể lưu dữ liệu dưới dạng:

- Các đoạn lặp cùng độ dài.
- Các tham chiếu đến đoạn đã xuất hiện trước đó.
- Từ điển các chuỗi con và mã đại diện.
- Cây hoặc ngữ pháp mô tả các đoạn dữ liệu được ghép từ nhau.
- Các khối độc lập có thể giải mã riêng.

Mỗi dạng biểu diễn hỗ trợ các phép thao tác khác nhau. RLE thuận tiện cho thống kê theo từng đoạn. Biểu diễn từ điển có thể giúp tái sử dụng chuỗi con. Biểu diễn dạng cây có thể cho phép tính toán trên cấu trúc mà không tạo mọi ký tự.

### 4.2. Chi phí theo kích thước biểu diễn

Nếu thuật toán chỉ duyệt các token hoặc nút của biểu diễn nén, chi phí có thể được viết theo số token, số nút hoặc kích thước mã hóa:

\[
T_{\text{compressed}} = O(m)
\]

trong trường hợp mỗi đơn vị mã hóa được xử lý trong thời gian hằng số.

Tuy nhiên, không phải mọi phép tính trên dữ liệu gốc đều có thể thực hiện trong \(O(m)\). Một phép tính có thể cần biết nội dung của nhiều phần sau giải nén, hoặc cần xử lý một số nguyên biểu diễn độ dài rất lớn. Khi đó, chi phí còn phụ thuộc vào cấu trúc nén, số bit của các bộ đếm và bản chất phép toán.

### 4.3. Chi phí có thể phụ thuộc vào kích thước đầu ra

Giả sử thuật toán tìm và trả về toàn bộ các vị trí xuất hiện của một mẫu. Dù dữ liệu đầu vào được nén, nếu có \(z\) kết quả cần xuất, việc ghi danh sách kết quả cần ít nhất \(\Omega(z)\) thời gian.

Một mô hình tổng quát có thể là:

\[
T(m,n,z) =
T_{\text{search}}(m,n) + \Theta(z).
\]

Nếu thuật toán tìm kiếm trực tiếp trên cấu trúc nén, \(T_{\text{search}}\) có thể không cần tỷ lệ tuyến tính với \(n\). Nhưng phần đầu ra vẫn tạo ra một cận dưới theo \(z\).

Đây là một nguyên tắc quan trọng: thuật toán có thể tránh mở rộng toàn bộ đầu vào, nhưng không thể tránh chi phí cần thiết để tạo ra đầu ra mà bài toán yêu cầu.

## 5. Chi phí bộ nhớ: giải nén toàn bộ và xử lý theo luồng

Thời gian không phải tài nguyên duy nhất bị ảnh hưởng bởi kích thước sau giải nén. Bộ nhớ đỉnh có thể tăng mạnh nếu chương trình giữ đồng thời tệp nén và dữ liệu đã giải nén.

### 5.1. Giải nén toàn bộ vào bộ nhớ

Nếu chương trình đọc tệp nén kích thước \(m\), tạo một bộ đệm chứa toàn bộ dữ liệu sau giải nén kích thước \(n\), rồi xử lý dữ liệu đó, bộ nhớ có thể gồm:

- Bộ đệm đầu vào nén: \(O(m)\) nếu giữ toàn bộ tệp trong RAM.
- Bộ đệm dữ liệu đã giải nén: \(O(n)\).
- Bộ nhớ phụ của thuật toán: \(S_A(n)\).
- Bộ nhớ cửa sổ, từ điển và trạng thái nội bộ của bộ giải nén: gọi chung là \(W\).

Một cận tổng quát là:

\[
S_{\text{peak}} = O(m+n+W+S_A(n)).
\]

Nếu đầu vào được đọc từ tệp theo khối và không giữ toàn bộ trong RAM, thành phần \(O(m)\) có thể giảm xuống kích thước bộ đệm đọc.

### 5.2. Giải nén theo luồng

Giải nén theo luồng (streaming decompression) tạo từng khối đầu ra và chuyển khối đó ngay cho bước xử lý tiếp theo. Chương trình không cần giữ toàn bộ \(n\) byte cùng lúc nếu thuật toán có thể xử lý dữ liệu tuần tự.

Gọi:

- \(B\) là kích thước bộ đệm đầu ra.
- \(W\) là bộ nhớ cửa sổ hoặc từ điển cần cho bộ giải nén.
- \(S_A\) là bộ nhớ trạng thái của bước xử lý.

Một mô hình bộ nhớ có thể là:

\[
S_{\text{stream}} = O(B+W+S_A).
\]

Nếu bộ giải nén cần lưu một cửa sổ tham chiếu có kích thước giới hạn bởi định dạng, \(W\) có thể bị chặn độc lập với \(n\). Nếu thuật toán phía sau cũng chỉ cần trạng thái nhỏ, bộ nhớ đỉnh có thể nhỏ hơn rất nhiều so với việc lưu toàn bộ dữ liệu đã giải nén.

### 5.3. Không phải thuật toán nào cũng xử lý được theo luồng

Một số phép xử lý cần truy cập ngẫu nhiên hoặc phải biết toàn bộ dữ liệu trước khi đưa ra kết quả. Ví dụ:

- Sắp xếp toàn bộ dữ liệu thường cần lưu các phần tử hoặc dùng thuật toán ngoài bộ nhớ.
- Tính trung vị chính xác có thể cần cấu trúc dữ liệu giữ thông tin từ nhiều phần tử.
- Một phép biến đổi cần tham chiếu đến dữ liệu ở vị trí bất kỳ có thể phải lưu chỉ mục hoặc dữ liệu trung gian.

Vì vậy, streaming chỉ giảm bộ nhớ khi thuật toán phía sau hỗ trợ xử lý tuần tự hoặc có thể tổ chức thành các lượt đọc phù hợp.

### 5.4. So sánh hai cách tổ chức

| Cách tổ chức | Bộ nhớ dữ liệu giải nén | Đặc điểm |
|---|---:|---|
| Giải nén toàn bộ rồi xử lý | \(O(n)\) | Dễ truy cập ngẫu nhiên, tốn bộ nhớ |
| Giải nén theo khối rồi xử lý | \(O(B)\) cộng trạng thái | Phù hợp xử lý tuần tự |
| Xử lý trực tiếp cấu trúc nén | Có thể không cần vùng chứa \(n\) byte | Phụ thuộc phép toán và định dạng |
| Giải nén ra tệp tạm rồi xử lý ngoài bộ nhớ | Dùng ít RAM hơn nhưng phát sinh I/O | Hữu ích khi dữ liệu lớn hơn RAM |

## 6. Ví dụ tổng hợp: đọc tệp nén rồi tính tổng

Giả sử tệp nén mô tả một dãy \(n\) số nguyên. Kích thước biểu diễn nén là \(m\) byte. Ta cần tính tổng các số sau giải nén.

Có hai cách triển khai.

### 6.1. Giải nén toàn bộ rồi tính tổng

~~~text
data = decompress(file)
total = 0

for value in data:
    total = total + value

return total
~~~

Nếu giải nén có chi phí \(O(m+n)\) và duyệt dãy cần \(O(n)\), tổng thời gian là:

\[
T(m,n) = O(m+n).
\]

Nếu lưu toàn bộ dãy trong bộ nhớ, vùng chứa dữ liệu cần \(O(n)\) phần tử, chưa kể bộ đệm đầu vào và trạng thái.

### 6.2. Giải nén theo luồng và tính tổng

~~~text
total = 0

for value in decompressedStream(file):
    total = total + value

return total
~~~

Nếu bộ giải nén phát ra từng phần tử và bộ xử lý cộng ngay vào biến tổng, thời gian vẫn là \(O(m+n)\) trong mô hình tuyến tính. Bộ nhớ phụ có thể là \(O(W+B)\), ngoài bộ nhớ cần cho biến tổng.

Cách thứ hai giảm bộ nhớ vì không giữ toàn bộ dãy. Tuy nhiên, nó vẫn phải nhận và xử lý từng giá trị nếu định dạng nén không cho phép tính tổng trực tiếp trên mã.

### 6.3. Tính trực tiếp trên cấu trúc nén

Nếu định dạng lưu các đoạn lặp có giá trị \(x_i\) và số lần lặp \(r_i\), tổng có thể tính bằng:

\[
\text{sum} = \sum_{i=1}^{k} x_i r_i.
\]

Thuật toán có thể duyệt \(k\) đoạn và thực hiện phép nhân, phép cộng thay vì sinh \(n\) phần tử.

Trong mô hình số học từ máy, nếu mọi giá trị và tích vừa một từ máy, thời gian có thể là \(O(k)\) sau khi đọc mã. Nếu số nguyên có thể rất lớn, chi phí nhân và cộng phụ thuộc vào số bit của toán hạng và kết quả. Dù vậy, thuật toán vẫn có thể tránh chi phí \(\Theta(n)\) của việc tạo từng phần tử.

Ba cách giải quyết cùng một yêu cầu cho thấy cần xem xét cấu trúc biểu diễn trước khi quyết định có phải giải nén toàn bộ hay không.

## 7. Cận dưới và giới hạn do kích thước dữ liệu

Một số chi phí không thể loại bỏ vì chúng gắn với lượng dữ liệu phải đọc hoặc ghi.

### 7.1. Đọc toàn bộ biểu diễn nén

Nếu thuật toán phải kiểm tra toàn bộ tệp nén, nó cần ít nhất:

\[
\Omega(m)
\]

thời gian trong mô hình đọc từng byte hoặc bit.

### 7.2. Tạo toàn bộ dữ liệu sau giải nén

Nếu yêu cầu là xuất chính xác toàn bộ \(n\) byte, chương trình phải ghi ít nhất \(n\) byte:

\[
T = \Omega(n).
\]

Đây là cận dưới theo kích thước đầu ra, không phụ thuộc vào việc dữ liệu được nén gọn đến mức nào.

### 7.3. Chỉ tính một kết quả tóm tắt

Nếu bài toán chỉ yêu cầu một thống kê có thể suy ra trực tiếp từ mã nén, cận dưới theo \(n\) có thể không áp dụng. Ví dụ, với RLE, số lần xuất hiện của một ký hiệu có thể được tính bằng cách cộng độ dài các đoạn tương ứng mà không tạo từng ký tự.

Do đó, cận dưới phải gắn với yêu cầu đầu ra và mô hình truy cập dữ liệu. Không nên suy ra rằng mọi thuật toán nhận dữ liệu nén đều phải tốn \(\Omega(n)\).

## 8. Khi kích thước sau giải nén tăng rất lớn

Một đầu vào nhỏ có thể mô tả dữ liệu sau giải nén rất lớn. Đây là đặc điểm cần chú ý khi xử lý tệp từ nguồn không tin cậy, đặc biệt khi chương trình tự động giải nén hoặc xử lý nhiều lớp dữ liệu lồng nhau.

### 8.1. Bùng nổ kích thước

Giả sử một tệp nén có kích thước \(m\) nhưng tạo ra \(n\) byte sau giải nén, với \(\rho=n/m\) rất lớn. Nếu chương trình cấp phát bộ nhớ theo kích thước đầu ra mà không kiểm tra giới hạn, nó có thể:

- Dùng hết bộ nhớ.
- Tốn thời gian CPU để sinh dữ liệu không cần thiết.
- Ghi đầy vùng lưu trữ.
- Làm chậm hoặc từ chối phục vụ các yêu cầu khác.

Một số định dạng cho phép tham chiếu lặp lại các vùng dữ liệu trước đó hoặc mô tả các cấu trúc có mức mở rộng lớn. Không nên giả định kích thước đầu ra luôn gần kích thước đầu vào.

### 8.2. Giới hạn tài nguyên

Một chương trình xử lý dữ liệu nén an toàn có thể áp dụng các giới hạn:

- Kích thước đầu ra tối đa.
- Hệ số nở tối đa hoặc ngưỡng cảnh báo.
- Thời gian giải nén tối đa.
- Dung lượng bộ nhớ tối đa.
- Số lớp hoặc mức lồng nhau được phép.
- Số lượng mục, bản ghi hoặc đối tượng tối đa.

Nếu định dạng cung cấp kích thước gốc trong header, chương trình có thể kiểm tra trước khi cấp phát. Tuy nhiên, không nên tin tuyệt đối vào metadata do nguồn không tin cậy cung cấp; cần kiểm tra kích thước thực tế trong quá trình giải nén và dừng khi vượt giới hạn.

### 8.3. Kiểm tra giới hạn số học

Các bộ đếm kích thước và phép nhân giữa số lượng với độ dài phần tử có thể vượt miền biểu diễn của kiểu số nguyên. Ví dụ, khi tính dung lượng \(n \times w\), cần kiểm tra tràn số trước khi cấp phát.

Nếu kích thước được mã hóa bằng số nguyên có độ dài tùy ý, chi phí phân tích bộ đếm cũng phụ thuộc vào số bit của nó. Không nên giả định một số rất lớn luôn vừa một từ máy.

## 9. Biểu diễn đầu vào nén và độ phức tạp theo nhiều tham số

Khi nghiên cứu thuật toán trên dữ liệu nén, nên giữ các tham số riêng trong công thức:

- \(m\): kích thước biểu diễn nén.
- \(n\): kích thước dữ liệu sau giải nén.
- \(k\): số token, đoạn hoặc khối trong biểu diễn.
- \(z\): kích thước đầu ra mà thuật toán phải tạo.
- \(W\): kích thước cửa sổ giải nén hoặc bộ nhớ từ điển.
- \(B\): kích thước bộ đệm xử lý.

Ví dụ, một thuật toán có thể có:

\[
T(m,n,k) = O(m+k+n)
\]

nếu nó đọc mã nén, xử lý từng token và sinh toàn bộ dữ liệu.

Một thuật toán xử lý trực tiếp biểu diễn có thể có:

\[
T(m,k) = O(m+k)
\]

nếu phép tính chỉ cần duyệt các token.

Một bộ xử lý theo luồng có thể có bộ nhớ:

\[
S(m,n) = O(W+B+S_A)
\]

thay vì \(O(n)\), nếu nó không lưu toàn bộ dữ liệu sau giải nén.

Các biểu thức trên chỉ có ý nghĩa khi mô tả rõ giả định về cấu trúc mã hóa, kích thước token, phép toán trên bộ đếm và yêu cầu đầu ra.

## 10. Quy trình phân tích thuật toán với dữ liệu nén

Trước khi kết luận độ phức tạp, hãy thực hiện các bước sau:

1. Xác định \(m\) và đơn vị đo của biểu diễn nén.
2. Xác định \(n\) và đơn vị đo của dữ liệu sau giải nén.
3. Kiểm tra định dạng có cung cấp kích thước gốc hoặc số token hay không.
4. Xác định thuật toán giải nén có phải tạo toàn bộ dữ liệu hay không.
5. Đếm chi phí đọc, phân tích mã, giải nén và ghi dữ liệu.
6. Xác định bước xử lý sau giải nén có duyệt toàn bộ \(n\) phần tử hay không.
7. Kiểm tra có thể xử lý trực tiếp trên cấu trúc nén hay không.
8. Phân tích bộ nhớ đỉnh: đầu vào, bộ đệm, cửa sổ giải nén, dữ liệu đầu ra và trạng thái thuật toán.
9. Xác định cận nở dữ liệu hoặc giữ \(m,n\) như hai tham số độc lập.
10. Kiểm tra giới hạn thời gian, bộ nhớ, dung lượng đầu ra và tràn số khi đầu vào không tin cậy.

## 11. Những lỗi thường gặp

- **Chỉ dùng kích thước tệp nén làm tham số.** Thuật toán có thể phải xử lý lượng dữ liệu sau giải nén lớn hơn nhiều.
- **Giả định hệ số nở luôn bị chặn.** Điều này phải được bảo đảm bởi định dạng hoặc ràng buộc đầu vào.
- **Bỏ qua chi phí giải nén.** Giải nén và xử lý là các giai đoạn có thể chiếm phần lớn thời gian.
- **Coi mọi thuật toán đều cần giải nén toàn bộ.** Một số thống kê có thể được tính trực tiếp trên cấu trúc nén.
- **Không tính kích thước đầu ra.** Nếu phải ghi toàn bộ dữ liệu sau giải nén, thời gian ít nhất tỷ lệ với \(n\).
- **Đồng nhất bộ nhớ cấp phát với bộ nhớ đỉnh.** Xử lý theo luồng có thể tránh giữ toàn bộ dữ liệu cùng lúc.
- **Bỏ qua chi phí I/O.** Ghi \(n\) byte ra tệp có thể là phần tốn kém đáng kể.
- **Tin tuyệt đối vào kích thước khai báo trong header.** Dữ liệu thực tế có thể vượt giới hạn hoặc không khớp metadata.
- **Không kiểm tra tràn số.** Kích thước rất lớn có thể làm phép tính dung lượng sai trước khi cấp phát.

## 12. Câu hỏi tự kiểm tra

1. Vì sao cần hai tham số \(m\) và \(n\) khi phân tích thuật toán xử lý dữ liệu nén?
2. Trong điều kiện nào chi phí giải nén có thể được mô hình hóa là \(O(m+n)\)?
3. Vì sao một thuật toán xuất toàn bộ dữ liệu sau giải nén phải có thời gian ít nhất \(\Omega(n)\)?
4. Với RLE, tại sao có thể đếm số ký tự của một loại cụ thể mà không sinh toàn bộ chuỗi?
5. Bộ nhớ đỉnh thay đổi như thế nào giữa giải nén toàn bộ và giải nén theo luồng?
6. Khi nào có thể rút gọn \(O(m+n)\) thành \(O(m)\)?
7. Vì sao cần giới hạn kích thước đầu ra và kiểm tra tràn số khi xử lý dữ liệu nén từ nguồn không tin cậy?

Phân tích dữ liệu nén cần xem xét đồng thời độ dài biểu diễn và lượng dữ liệu mà biểu diễn mô tả. Khi giữ riêng \(m\) và \(n\), ta có thể đánh giá đúng chi phí giải nén, xử lý, bộ nhớ và I/O; đồng thời nhận ra khi nào thuật toán có thể khai thác trực tiếp cấu trúc nén để tránh tạo ra toàn bộ dữ liệu.

