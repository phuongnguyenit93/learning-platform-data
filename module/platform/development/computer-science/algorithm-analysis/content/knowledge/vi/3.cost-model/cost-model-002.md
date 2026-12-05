# Mô hình máy truy cập ngẫu nhiên (RAM) và giả định về bộ nhớ

Khi nói một thuật toán chạy trong \(O(n)\), ta đang đếm một đại lượng nào đó: số phép toán, số lần truy cập bộ nhớ, số bit được xử lý hay thời gian thực tế. Để các kết quả phân tích có thể so sánh, cần thống nhất một mô hình tính toán và quy tắc tính chi phí. Mô hình máy truy cập ngẫu nhiên (Random Access Machine — RAM) là mô hình trừu tượng thường dùng để phân tích thời gian và bộ nhớ của thuật toán tuần tự.

RAM giúp ta tập trung vào cấu trúc thuật toán thay vì phụ thuộc vào một bộ xử lý, hệ điều hành hoặc ngôn ngữ lập trình cụ thể. Tuy vậy, mọi kết luận dựa trên RAM đều phụ thuộc vào các giả định về thao tác cơ bản, kích thước từ máy, số học và cách truy cập bộ nhớ. Nếu các giả định không phù hợp với dữ liệu hoặc hệ thống đang xét, số phép toán RAM có thể không phản ánh đúng chi phí thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích RAM là mô hình tính toán trừu tượng và nêu các thành phần cơ bản của mô hình.
- Hiểu giả định truy cập ngẫu nhiên và chi phí hằng số của thao tác cơ bản.
- Phân biệt mô hình chi phí đơn vị, mô hình chi phí theo độ dài toán hạng và mô hình word RAM.
- Xác định khi nào phép toán số học có thể được xem là \(O(1)\), và khi nào phải tính theo số bit.
- Phân biệt thời gian chạy, bộ nhớ phụ trợ, bộ nhớ đỉnh và số lần truy cập bộ nhớ.
- Nhận biết giới hạn của RAM khi phân tích cache, I/O, dữ liệu lớn và các hệ thống song song.
- Trình bày rõ giả định của mô hình trước khi đưa ra kết luận độ phức tạp.

## 2. Vì sao cần một mô hình tính toán?

Một chương trình thực thi trên máy thật gồm nhiều thành phần: bộ xử lý, thanh ghi, bộ nhớ chính, bộ nhớ đệm, thiết bị lưu trữ, hệ điều hành và trình biên dịch. Cùng một thuật toán có thể có thời gian chạy khác nhau khi thay đổi bộ xử lý, kích thước cache, tốc độ bộ nhớ, cách bố trí dữ liệu hoặc cách biên dịch.

Nếu chỉ đo thời gian bằng giây, rất khó rút ra một kết luận tổng quát về tốc độ tăng trưởng theo kích thước đầu vào. Thay vào đó, phân tích thuật toán thường xây dựng một mô hình tính toán, quy định những thao tác nào được phép và mỗi thao tác tốn bao nhiêu đơn vị chi phí.

Một mô hình tốt cần đủ đơn giản để suy luận, nhưng cũng cần giữ lại những đặc điểm quan trọng của bài toán. Mô hình RAM thường phù hợp khi muốn phân tích thuật toán tuần tự xử lý dữ liệu trong bộ nhớ chính và khi các thao tác trên một từ máy có thể được xem là thao tác cơ bản.

Ví dụ, khi phân tích việc duyệt một mảng \(n\) phần tử, ta thường muốn biết số lần đọc phần tử tăng tuyến tính theo \(n\). Không cần biết bộ xử lý cụ thể là loại nào để nhận ra rằng thuật toán phải truy cập từng phần tử. RAM cung cấp một cách đếm thống nhất cho kiểu phân tích đó.

## 3. RAM là gì?

RAM trong lý thuyết thuật toán là một máy tính trừu tượng có bộ xử lý thực hiện một chuỗi lệnh và một bộ nhớ gồm các ô có địa chỉ. Có thể hình dung mô hình gồm:

- **Bộ xử lý:** thực hiện lệnh, điều khiển luồng chương trình và duy trì trạng thái tính toán.
- **Thanh ghi:** lưu một số giá trị tạm thời như biến, chỉ số, địa chỉ hoặc kết quả trung gian.
- **Bộ nhớ truy cập theo địa chỉ:** lưu dữ liệu tại các ô nhớ; thuật toán có thể yêu cầu đọc hoặc ghi một ô bằng địa chỉ của nó.
- **Tập lệnh cơ bản:** quy định các phép toán được thực hiện và chi phí của chúng.

Tên “truy cập ngẫu nhiên” nói đến khả năng truy cập trực tiếp một ô nhớ theo địa chỉ. Trong mô hình cơ bản, đọc ô nhớ có địa chỉ \(i\) có chi phí như đọc ô nhớ có địa chỉ \(j\), miễn là cả hai địa chỉ hợp lệ. Chi phí không tăng theo khoảng cách giữa hai địa chỉ.

Điều này khác với thiết bị lưu trữ tuần tự, nơi muốn đọc một vùng dữ liệu có thể phải đi qua dữ liệu nằm trước nó. RAM trừu tượng hóa bộ nhớ thành một không gian địa chỉ có thể truy cập trực tiếp.

### 3.1. Một bước tính toán

Trong mô hình RAM đơn giản, mỗi lệnh cơ bản được tính là một bước. Một lệnh có thể là:

- Đọc một ô nhớ vào thanh ghi.
- Ghi giá trị từ thanh ghi vào một ô nhớ.
- Cộng, trừ hoặc so sánh hai giá trị thuộc phạm vi mô hình cho phép.
- Tính địa chỉ hoặc chỉ số.
- Thực hiện phép kiểm tra điều kiện và chuyển luồng điều khiển.
- Tăng hoặc giảm một biến đếm.

Một chương trình được xem như chuỗi các bước như vậy. Nếu chương trình thực hiện \(k(n)\) bước trên đầu vào kích thước \(n\), thời gian RAM của nó là \(T(n)=\Theta(k(n))\), theo quy ước mỗi bước cơ bản có chi phí đơn vị.

Trong một số tài liệu, lệnh được mô tả ở mức chi tiết khác nhau. Chẳng hạn, phép gán và phép cộng có thể được tính riêng, hoặc một lệnh máy có thể bao gồm nhiều thao tác vi mô. Điều quan trọng là phải dùng một quy ước nhất quán khi so sánh các thuật toán.

### 3.2. Truy cập bộ nhớ trực tiếp

Một đặc điểm quan trọng của RAM là truy cập theo địa chỉ có chi phí \(O(1)\). Với mảng \(A\), biểu thức \(A[i]\) được mô hình hóa bằng cách tính địa chỉ ô nhớ tương ứng và đọc ô đó. Phép tính địa chỉ và thao tác đọc được xem là hằng số trong mô hình cơ bản.

Ví dụ:

\[
x=A[17]
\]

có chi phí \(O(1)\) nếu chỉ xét một lần truy cập ô nhớ và địa chỉ hợp lệ. Điều này không có nghĩa toàn bộ thao tác tìm kiếm phần tử có giá trị \(x\) trong mảng cũng là \(O(1)\). Nếu chưa biết chỉ số của phần tử, thuật toán có thể phải kiểm tra nhiều ô.

Truy cập ngẫu nhiên cũng không có nghĩa các lần truy cập thực tế luôn nhanh như nhau. Trên máy thật, truy cập dữ liệu đã nằm trong cache thường nhanh hơn truy cập phải lấy từ bộ nhớ chính. RAM cơ bản bỏ qua khác biệt này.

## 4. Mô hình chi phí đơn vị

Mô hình chi phí đơn vị (unit-cost RAM) gán chi phí hằng số cho mỗi thao tác cơ bản. Một số phép toán thường được tính \(O(1)\) trong mô hình này là:

| Thao tác | Chi phí mô hình cơ bản |
|---|---:|
| Đọc hoặc ghi một ô nhớ | \(O(1)\) |
| Gán một giá trị vào biến | \(O(1)\) |
| Cộng hoặc trừ hai toán hạng hợp lệ | \(O(1)\) |
| So sánh hai giá trị hợp lệ | \(O(1)\) |
| Kiểm tra điều kiện và rẽ nhánh | \(O(1)\) |
| Truy cập phần tử mảng theo chỉ số | \(O(1)\) |
| Tăng một biến đếm | \(O(1)\) |

Từ bảng này, một vòng lặp thực hiện \(n\) lần và mỗi vòng có số thao tác hằng số sẽ có thời gian \(O(n)\). Hai vòng lặp lồng nhau, mỗi vòng chạy \(n\) lần, thường có thời gian \(O(n^2)\), nếu phần thân mỗi lần lặp có chi phí hằng số.

### 4.1. Ví dụ: tính tổng mảng

Xét thuật toán tính tổng các phần tử của mảng \(A\) có \(n\) phần tử:

~~~text
SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

Trong mô hình RAM cơ bản:

- Khởi tạo biến tổng và chỉ số cần số thao tác hằng số.
- Mỗi vòng lặp đọc một phần tử, cộng vào biến tổng, cập nhật chỉ số và kiểm tra điều kiện; số thao tác cho mỗi vòng là hằng số.
- Vòng lặp chạy \(n\) lần.
- Trả về kết quả cần số thao tác hằng số.

Vì vậy:

\[
T(n)=c_0+c_1n=\Theta(n)
\]

với các hằng số \(c_0,c_1>0\) phụ thuộc cách đếm lệnh.

Thuật toán dùng một số biến phụ cố định, không phụ thuộc \(n\), nên bộ nhớ phụ trợ là \(O(1)\) từ nếu không tính mảng đầu vào. Nếu tính cả vùng nhớ chứa đầu vào, tổng bộ nhớ được cấp phát cho mảng và biến phụ là \(O(n)\) từ.

### 4.2. Ví dụ: truy cập và tìm kiếm

Hai nhiệm vụ sau có chi phí khác nhau:

- Đọc phần tử đã biết chỉ số \(i\): \(A[i]\), chi phí \(O(1)\).
- Tìm phần tử có giá trị \(x\) khi chưa biết vị trí: có thể cần quét \(n\) phần tử, chi phí xấu nhất \(O(n)\).

Không nên suy luận rằng “mảng truy cập ngẫu nhiên nên tìm kiếm trong mảng là \(O(1)\)”. Truy cập ngẫu nhiên chỉ cho biết chi phí đọc một vị trí đã xác định. Nó không cho biết làm thế nào tìm ra vị trí chứa giá trị cần tìm.

## 5. Kích thước toán hạng và giới hạn của giả định chi phí đơn vị

Một câu hỏi quan trọng là: mỗi ô nhớ lưu được loại giá trị nào? Nếu một ô chứa số nguyên có hàng triệu bit, liệu cộng hai số đó vẫn chỉ tốn một bước?

Trong mô hình chi phí đơn vị thuần túy, có thể giả định mọi phép toán cơ bản trên toán hạng hợp lệ đều tốn \(O(1)\), bất kể giá trị lớn đến đâu. Cách nhìn này tiện lợi về mặt toán học nhưng có thể không phản ánh chi phí của số nguyên độ dài tùy ý trên máy thật.

Trên phần cứng, thanh ghi có kích thước hữu hạn. Một số nguyên vượt quá kích thước từ máy phải được biểu diễn bằng nhiều từ. Cộng, nhân, so sánh hoặc dịch chuyển các số nhiều từ thường cần nhiều thao tác hơn.

### 5.1. Mô hình chi phí theo độ dài (logarithmic-cost)

Mô hình chi phí theo độ dài toán hạng tính đến số bit cần để biểu diễn dữ liệu. Nếu một số nguyên có \(b\) bit, các phép toán trên số đó có thể có chi phí phụ thuộc \(b\).

Ví dụ, cộng hai số nguyên không âm có tối đa \(b\) bit cần xử lý các bit từ thấp lên cao và có thể truyền bit nhớ qua toàn bộ độ dài. Thuật toán cộng nhị phân cơ bản có thời gian \(O(b)\) bit. Vì vậy, không thể luôn xem phép cộng hai số nguyên độ dài tùy ý là \(O(1)\).

Đối với phép nhân số nguyên, chi phí còn phụ thuộc thuật toán nhân được sử dụng. Nhân kiểu phổ thông hai số có \(b\) bit thường cần \(O(b^2)\) phép toán bit; các thuật toán nhanh hơn có thể giảm bậc này. Kết luận chính là phải chỉ rõ đơn vị chi phí: một phép nhân trên từ máy hay số phép toán bit để nhân hai số nguyên dài.

### 5.2. Vì sao cách chọn mô hình làm thay đổi kết quả?

Giả sử thuật toán tính tổng \(n\) số nguyên, mỗi số có tối đa \(b\) bit.

- Nếu mỗi số vừa trong một từ máy và phép cộng trên từ được tính \(O(1)\), thời gian là \(O(n)\) thao tác từ.
- Nếu phải xử lý từng bit và số có độ dài \(b\), phép đọc và cộng có thể cần \(O(b)\) thao tác bit cho mỗi phần tử, nên cận đơn giản là \(O(nb)\) thao tác bit.
- Nếu kết quả trung gian tăng độ dài theo \(n\), cần tính cả số bit của tổng; không nên mặc định kết quả luôn vừa trong một từ.

Một thuật toán có thể là tuyến tính theo số phần tử nhưng không tuyến tính theo tổng số bit của đầu vào. Điều này đặc biệt quan trọng khi dữ liệu chứa số nguyên lớn, số hữu tỉ, số học chính xác hoặc chuỗi mã hóa dài.

## 6. Word RAM và kích thước từ máy

Word RAM là mô hình thường dùng để phân tích thuật toán trên dữ liệu máy tính hiện đại. Bộ nhớ được chia thành các từ (word), mỗi từ chứa \(w\) bit. Các phép toán cơ bản trên một hoặc một số cố định từ máy được tính là \(O(1)\).

Một từ \(w\) bit có thể biểu diễn \(2^w\) mẫu bit khác nhau. Vì vậy, nếu cần đánh địa chỉ \(M\) ô nhớ, kích thước từ phải đủ để biểu diễn địa chỉ, tức là:

\[
w\ge\lceil\log_2 M\rceil.
\]

Trong nhiều phân tích, ta giả sử \(w=\Theta(\log n)\) khi \(n\) là quy mô dữ liệu hoặc giới hạn số ô nhớ có thể đánh địa chỉ. Nếu giá trị dữ liệu nằm trong miền \([0,U)\), cần thêm điều kiện từ đủ rộng để biểu diễn giá trị, thường là \(w\ge\lceil\log_2 U\rceil\), hoặc dữ liệu được lưu qua nhiều từ.

### 6.1. Những phép toán nào được tính hằng số?

Trong word RAM, các phép toán thường được tính \(O(1)\) gồm:

- Đọc và ghi một từ tại địa chỉ hợp lệ.
- Cộng, trừ, so sánh các số nguyên nằm trong một từ.
- Các phép toán bit như AND, OR, XOR, dịch bit và kiểm tra bit.
- Một số phép toán nhân hoặc chia trên từ, tùy tập lệnh của mô hình.

Định nghĩa word RAM cần nêu rõ tập phép toán được hỗ trợ. Chẳng hạn, nếu phép chia nguyên không được đưa vào tập lệnh cơ bản thì không thể tự động tính nó là \(O(1)\). Các thuật toán khác nhau có thể dùng những biến thể word RAM khác nhau.

Các phép toán trên số có độ dài lớn hơn một từ phải được phân tích theo số từ cần xử lý. Nếu một số có \(b\) bit và \(w\) bit mỗi từ, biểu diễn của nó cần \(\lceil b/w\rceil\) từ. Một phép toán quét toàn bộ biểu diễn thường cần ít nhất số bước tỷ lệ với số từ đó.

### 6.2. Tràn số và biểu diễn số nguyên

Số nguyên \(w\) bit có thể được diễn giải theo kiểu không dấu hoặc có dấu. Khi kết quả vượt miền biểu diễn, phép cộng có thể tràn và quay vòng theo modulo \(2^w\), hoặc chương trình có thể báo lỗi tùy ngôn ngữ và kiểu dữ liệu.

Trong chứng minh thuật toán, phải bảo đảm các giá trị trung gian nằm trong miền biểu diễn nếu muốn dùng phép toán từ máy. Nếu thuật toán cần số nguyên chính xác lớn tùy ý, cần dùng biểu diễn nhiều từ và tính chi phí theo độ dài.

Ví dụ, phép tính chỉ số cộng một thường được xem là \(O(1)\) trong word RAM. Nhưng tính \(2^n\) dưới dạng số nguyên chính xác có \(n+1\) bit không thể được đánh giá đầy đủ chỉ bằng một phép dịch bit nếu kết quả phải được ghi ra dưới dạng nhiều từ hoặc nhiều bit.

## 7. Giả định về bộ nhớ và cách tính không gian

Mô hình RAM cũng cần quy định cách đếm bộ nhớ. Thông thường, mỗi ô nhớ hoặc mỗi từ máy chiếm một đơn vị không gian. Thuật toán sử dụng bao nhiêu ô nhớ đồng thời là một cách đo dung lượng cần thiết.

Một số khái niệm cần phân biệt:

- **Bộ nhớ đầu vào:** vùng chứa dữ liệu được cung cấp cho thuật toán.
- **Bộ nhớ phụ trợ (auxiliary space):** vùng nhớ thêm mà thuật toán sử dụng ngoài đầu vào, theo quy ước của bài toán.
- **Bộ nhớ đỉnh (peak space):** lượng bộ nhớ đồng thời được sử dụng lớn nhất trong quá trình thực thi.
- **Bộ nhớ tích lũy được cấp phát:** tổng kích thước các vùng nhớ từng được cấp phát trong toàn bộ quá trình; đại lượng này khác bộ nhớ đỉnh nếu vùng nhớ cũ được giải phóng.

Khi nói thuật toán dùng \(O(1)\) bộ nhớ phụ trợ, thường có nghĩa nó chỉ cần một lượng hằng số từ ngoài dữ liệu đầu vào. Nếu thuật toán tạo một mảng phụ dài \(n\), bộ nhớ phụ trợ là \(O(n)\) từ.

### 7.1. Bộ nhớ của lời gọi đệ quy

Mỗi lời gọi đệ quy thường cần một khung ngăn xếp để lưu tham số, biến cục bộ và vị trí tiếp tục sau khi lời gọi con trả về. Nếu độ sâu đệ quy là \(d(n)\) và mỗi khung có kích thước hằng số từ, bộ nhớ ngăn xếp là \(O(d(n))\) từ.

Ví dụ, tìm kiếm nhị phân đệ quy có độ sâu \(O(\log n)\), nên ngăn xếp cần \(O(\log n)\) từ. Phiên bản lặp có thể dùng \(O(1)\) từ phụ trợ nếu chỉ giữ một vài chỉ số và biến tạm.

Cần phân biệt số lượng lời gọi được tạo ra với số khung ngăn xếp tồn tại đồng thời. Một cây đệ quy có thể chứa nhiều nút nhưng chương trình tuần tự chỉ giữ một đường đi lời gọi đang hoạt động tại một thời điểm, nếu các nhánh được xử lý lần lượt.

### 7.2. Ví dụ: bộ nhớ của hai cách tính tổng

Cách tính tổng bằng vòng lặp:

~~~text
SUM-ITERATIVE(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

Cách đệ quy:

~~~text
SUM-RECURSIVE(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM-RECURSIVE(A, n - 1)
~~~

Cách lặp cần một số biến phụ cố định, nên dùng \(O(1)\) từ phụ trợ.

Cách đệ quy tạo độ sâu \(n\). Nếu mỗi khung lời gọi có kích thước hằng số, bộ nhớ ngăn xếp là \(O(n)\) từ. Hai cách có thể cùng thực hiện \(O(n)\) công việc nhưng có nhu cầu bộ nhớ phụ trợ khác nhau.

## 8. Những gì RAM cơ bản không mô hình hóa

RAM cơ bản là một mô hình hữu ích, nhưng nó không phản ánh đầy đủ mọi chi phí của máy tính hiện đại.

### 8.1. Cache và tính cục bộ

Bộ xử lý thường có nhiều tầng bộ nhớ đệm (cache). Dữ liệu được truy cập gần nhau về thời gian hoặc địa chỉ có thể được giữ trong cache, giúp những lần truy cập tiếp theo nhanh hơn. Ngược lại, truy cập dữ liệu không có trong cache có thể phải chờ lấy từ bộ nhớ chính.

RAM cơ bản xem mọi lần truy cập ô nhớ hợp lệ có chi phí bằng nhau, nên không thể biểu diễn trực tiếp:

- Cache hit và cache miss.
- Kích thước dòng cache.
- Chi phí chuyển dữ liệu giữa các tầng bộ nhớ.
- Tác động của bố trí dữ liệu liên tục hoặc rời rạc.
- Hiệu quả của tiền nạp dữ liệu (prefetching).

Hai thuật toán có cùng số phép toán RAM có thể có thời gian thực tế khác nhau vì một thuật toán truy cập tuần tự còn thuật toán kia truy cập bộ nhớ rời rạc.

### 8.2. Mô hình I/O và dữ liệu ngoài bộ nhớ

Khi dữ liệu lớn hơn bộ nhớ chính, thuật toán phải trao đổi dữ liệu với ổ đĩa hoặc thiết bị lưu trữ. Trong mô hình I/O, chi phí thường được đo bằng số lần truyền khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong.

Một mô hình phổ biến dùng:

- \(M\): số phần tử hoặc từ có thể chứa trong bộ nhớ trong.
- \(B\): số phần tử trong một khối truyền.
- Một lần đọc hoặc ghi một khối được tính là một thao tác I/O.

Trong mô hình này, đọc tuần tự \(n\) phần tử có thể cần \(\Theta(n/B)\) lần truyền khối khi dữ liệu được bố trí liên tục và bộ nhớ trong đủ để xử lý từng khối. Một thuật toán có ít phép tính CPU nhưng phải truy cập đĩa ngẫu nhiên nhiều lần có thể chậm hơn đáng kể.

Vì vậy, khi dữ liệu lớn và chi phí I/O chi phối, cần dùng mô hình I/O hoặc mô hình ngoài bộ nhớ thay vì chỉ đếm bước RAM.

### 8.3. Song song và đồng thời

RAM cơ bản mô tả một bộ xử lý thực hiện một chuỗi lệnh tuần tự. Nó không trực tiếp mô hình hóa nhiều lõi cùng làm việc, đồng bộ, tranh chấp bộ nhớ hoặc truyền thông giữa các bộ xử lý.

Với thuật toán song song, cần phân biệt:

- **Work:** tổng số thao tác mà tất cả bộ xử lý thực hiện.
- **Span (critical-path length):** độ dài đường phụ thuộc dài nhất, tức số bước tối thiểu theo chuỗi tuần tự phụ thuộc.
- **Thời gian song song:** phụ thuộc work, span, số bộ xử lý và mô hình truyền thông.

Một thuật toán có work thấp chưa chắc có span thấp. Vì vậy, kết quả RAM tuần tự không đủ để kết luận hiệu năng song song.

## 9. Chọn mô hình phù hợp với câu hỏi

Không có mô hình chi phí nào tốt nhất cho mọi tình huống. Hãy chọn mô hình dựa trên tài nguyên chi phối và dạng dữ liệu đang xử lý.

| Câu hỏi cần trả lời | Mô hình hoặc cách tính phù hợp |
|---|---|
| Đếm số thao tác cơ bản trên dữ liệu từ máy | RAM hoặc word RAM |
| Xử lý số nguyên có độ dài lớn tùy ý | Mô hình chi phí theo bit hoặc độ dài toán hạng |
| Đánh giá truy cập cache và bố trí dữ liệu | Mô hình cache hoặc phân tích thực nghiệm có kiểm soát |
| Xử lý dữ liệu lớn hơn bộ nhớ chính | Mô hình I/O hoặc ngoài bộ nhớ |
| Đánh giá nhiều bộ xử lý | Mô hình tính toán song song, work và span |
| So sánh thời gian thực tế trên thiết bị cụ thể | Đo benchmark, cùng với mô tả môi trường |

Trong thực tế, có thể dùng nhiều mô hình cho cùng một thuật toán. Ví dụ, với phép sắp xếp, ta có thể phân tích số phép so sánh trong RAM, số lần truy cập khối trong mô hình I/O và thời gian đo trên một máy thật. Mỗi kết quả trả lời một câu hỏi khác nhau.

## 10. Quy trình phân tích chi phí theo RAM

Khi phân tích một thuật toán, có thể làm theo các bước sau:

1. **Xác định kích thước đầu vào.** \(n\) là số phần tử, số ký tự, số bit, số đỉnh hay một đại lượng khác? Nếu có nhiều tham số, ghi riêng từng tham số.
2. **Chọn mô hình.** Dùng RAM đơn vị, word RAM, chi phí theo bit, I/O hay mô hình song song?
3. **Liệt kê thao tác cơ bản.** Nêu rõ thao tác đọc, ghi, so sánh, số học và điều khiển nào được tính hằng số.
4. **Kiểm tra kích thước toán hạng.** Các số có vừa trong một từ không? Có thể tràn số không? Phép toán có phải xử lý số bit tăng theo đầu vào không?
5. **Đếm số lần thực hiện.** Phân tích vòng lặp, nhánh, lời gọi đệ quy và các thao tác trên cấu trúc dữ liệu.
6. **Tính bộ nhớ.** Ghi riêng bộ nhớ đầu vào, bộ nhớ phụ trợ và bộ nhớ đỉnh theo đơn vị từ hoặc bit.
7. **Nêu giới hạn của mô hình.** Nếu cache, I/O hoặc song song có thể chi phối, giải thích vì sao kết quả RAM chưa mô tả toàn bộ chi phí.

Một kết luận rõ ràng có thể viết:

> Trong word RAM với từ \(w=\Theta(\log n)\) bit, giả sử mỗi phần tử của mảng vừa trong một từ và phép đọc, ghi, cộng, so sánh trên từ có chi phí hằng số, thuật toán tính tổng mảng dùng \(\Theta(n)\) thời gian và \(O(1)\) từ bộ nhớ phụ trợ.

Câu này cho biết mô hình, kích thước từ, các giả định về thao tác, tài nguyên được đo và kết quả. Nếu phần tử là số nguyên nhiều từ, cần điều chỉnh phân tích.

## 11. Những lỗi thường gặp

- **Coi RAM là một máy tính vật lý cụ thể.** RAM trong phân tích thuật toán là mô hình trừu tượng, không mô tả đầy đủ cache, hệ điều hành hay tốc độ phần cứng.
- **Cho rằng mọi phép toán số học luôn tốn \(O(1)\).** Điều này chỉ đúng theo giả định toán hạng thuộc phạm vi thao tác cơ bản, thường là một từ máy.
- **Nhầm truy cập mảng \(O(1)\) với tìm kiếm mảng \(O(1)\).** Đọc một vị trí đã biết có chi phí hằng số; tìm vị trí chứa một giá trị có thể cần nhiều lần đọc.
- **Bỏ qua kích thước từ.** Nếu không nêu số bit của một từ và miền giá trị, ta có thể vô tình giả định địa chỉ hoặc số nguyên lớn vừa trong một từ.
- **Đánh đồng số phần tử với kích thước bit.** Một mảng \(n\) số, mỗi số \(b\) bit, có tổng dữ liệu đầu vào cỡ \(nb\) bit.
- **Nhầm tổng số lời gọi với bộ nhớ ngăn xếp.** Bộ nhớ ngăn xếp phụ thuộc số lời gọi tồn tại đồng thời, thường liên quan đến độ sâu đệ quy.
- **Gộp bộ nhớ đầu vào và bộ nhớ phụ trợ.** Khi báo cáo \(O(1)\) bộ nhớ phụ trợ, phải nói rõ không tính vùng chứa đầu vào.
- **Bỏ qua I/O và cache.** Một thuật toán ít phép toán RAM vẫn có thể chậm nếu phải truyền nhiều khối dữ liệu hoặc gây nhiều cache miss.
- **Dùng kết quả tuần tự để kết luận về song song.** Cần phân tích work, span, số bộ xử lý và chi phí giao tiếp.
- **Không nêu giả định khi so sánh thuật toán.** Hai kết quả chỉ so sánh trực tiếp được khi dùng mô hình, đầu vào và đơn vị chi phí tương thích.

## 12. Bài tập tự kiểm tra

### Bài 1: Đọc một phần tử hay tìm một giá trị?

Cho mảng \(A\) có \(n\) phần tử. Hỏi chi phí RAM của hai thao tác sau:

1. Đọc \(A[25]\), giả sử chỉ số hợp lệ.
2. Tìm xem giá trị \(x\) có xuất hiện trong mảng hay không bằng cách quét từ đầu.

**Lời giải.** Thao tác thứ nhất truy cập một địa chỉ đã biết nên có chi phí \(O(1)\). Thao tác thứ hai có thể phải kiểm tra cả \(n\) phần tử, nên thời gian xấu nhất là \(O(n)\).

### Bài 2: Tổng số nguyên dài

Một mảng có \(n\) số nguyên, mỗi số có tối đa \(b\) bit. Vì sao kết luận thời gian \(O(n)\) cần nêu mô hình?

**Lời giải.** Trong word RAM, nếu mỗi số vừa trong một từ và cộng hai từ có chi phí hằng số, thời gian có thể là \(O(n)\) thao tác từ. Nếu phải tính chi phí theo bit, đọc và cộng số dài \(b\) bit có thể cần \(O(b)\) thao tác bit cho mỗi phần tử, dẫn đến cận đơn giản \(O(nb)\). Kích thước của tổng trung gian cũng cần được xét.

### Bài 3: Tìm kiếm nhị phân

Tìm kiếm nhị phân trên mảng đã sắp xếp có \(n\) phần tử. Mỗi vòng lặp thực hiện một số thao tác RAM hằng số và giảm khoảng tìm kiếm còn khoảng một nửa. Hãy xác định thời gian và bộ nhớ phụ trợ của phiên bản lặp.

**Lời giải.** Sau \(k\) vòng, kích thước khoảng tìm kiếm không vượt quá \(n/2^k\). Cần \(O(\log n)\) vòng để khoảng còn tối đa một phần tử, nên thời gian là \(O(\log n)\). Phiên bản lặp chỉ giữ một số chỉ số và biến tạm, nên dùng \(O(1)\) từ phụ trợ.

### Bài 4: Độ sâu đệ quy và bộ nhớ

Một thuật toán đệ quy có độ sâu tối đa \(n\), mỗi khung ngăn xếp chứa số lượng từ hằng số. Bộ nhớ ngăn xếp có bậc nào?

**Lời giải.** Có tối đa \(n\) khung tồn tại đồng thời trên đường gọi sâu nhất. Mỗi khung dùng \(O(1)\) từ, nên bộ nhớ ngăn xếp là \(O(n)\) từ.

### Bài 5: Khi nào RAM chưa đủ?

Một thuật toán xử lý tệp dữ liệu lớn hơn bộ nhớ chính và thực hiện nhiều lần đọc các khối nằm ở vị trí rời rạc. Vì sao chỉ đếm số phép toán RAM có thể chưa đủ?

**Lời giải.** RAM cơ bản xem truy cập ô nhớ có chi phí hằng số và không phân biệt cache hit, cache miss hoặc truy cập đĩa. Với dữ liệu ngoài bộ nhớ, số lần truyền khối giữa bộ nhớ trong và bộ nhớ ngoài có thể chi phối thời gian. Nên dùng mô hình I/O hoặc mô hình ngoài bộ nhớ để đếm số lần đọc và ghi khối.

## 13. Kết luận

Mô hình RAM cung cấp một máy tính trừu tượng để đếm các thao tác cơ bản và phân tích thời gian, bộ nhớ của thuật toán tuần tự. Giả định quan trọng của RAM cơ bản là truy cập trực tiếp một ô nhớ và thực hiện một thao tác cơ bản có chi phí hằng số.

Kết quả chỉ đáng tin cậy khi các giả định phù hợp với dữ liệu. Nếu số nguyên có độ dài tùy ý, cần tính chi phí theo bit hoặc theo số từ. Nếu cache, I/O hoặc nhiều bộ xử lý chi phối hiệu năng, cần dùng mô hình tương ứng. Khi trình bày độ phức tạp, hãy nêu rõ kích thước đầu vào, mô hình tính toán, tập thao tác cơ bản và cách đếm bộ nhớ để người đọc hiểu chính xác điều gì đã được bảo đảm.
