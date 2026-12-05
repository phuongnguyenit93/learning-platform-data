# Kiểm tra tiến triển và tính dừng trước khi phân tích thời gian

Muốn phân tích thời gian chạy của một thuật toán, trước hết phải xác định thuật toán có kết thúc hay không. Một vòng lặp có thể thực hiện vô hạn lần; một hàm đệ quy có thể tiếp tục gọi chính nó mà không bao giờ đi đến trường hợp cơ sở. Trong những tình huống đó, việc giải một công thức truy hồi thời gian hữu hạn không có ý nghĩa đối với lần chạy đang xét.

Chứng minh tính dừng bắt đầu bằng việc xác định một đại lượng phản ánh tiến triển của trạng thái. Đại lượng đó phải nằm trong một miền có thứ tự không thể giảm vô hạn, đồng thời phải giảm nghiêm ngặt sau mỗi bước chưa kết thúc. Với vòng lặp, đại lượng thường được gọi là biến thể vòng lặp; với đệ quy, nó thường là hàm xếp hạng của lời gọi. Khi chứng minh được tính dừng, ta mới có cơ sở để đếm số bước, lập truy hồi thời gian và giải truy hồi.

Bài học thuộc chương **Đệ quy và truy hồi** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất để đánh giá thời gian cùng bộ nhớ theo quy mô đầu vào. Bài học này tập trung vào điều kiện tiên quyết: xác định thuật toán tiến triển và kết thúc trên miền đầu vào đã công bố. Sau bài học, người học có thể:

- Phân biệt tính đúng đắn bộ phận với tính đúng đắn toàn phần.
- Xây dựng biến thể vòng lặp hoặc hàm xếp hạng cho thuật toán đệ quy.
- Dùng thứ tự tốt trên số tự nhiên và thứ tự từ điển để chứng minh không thể có chuỗi bước vô hạn.
- Kiểm tra trường hợp cơ sở, miền đầu vào và điều kiện tiến triển của lời gọi đệ quy.
- Chứng minh tính dừng của vòng lặp và các thuật toán như tìm kiếm nhị phân, Euclid.
- Nhận diện thuật toán không dừng hoặc chỉ dừng dưới một số giả định.
- Giải thích vì sao phải chứng minh tính dừng trước khi lập và giải truy hồi thời gian.

## 1. Tính dừng là một phần của tính đúng đắn

Một đặc tả thuật toán thường có:

- **Tiền điều kiện:** điều kiện phải đúng trước khi thuật toán chạy.
- **Hậu điều kiện:** điều cần đúng khi thuật toán kết thúc.

Một chương trình có thể bảo đảm rằng nếu nó kết thúc thì kết quả đúng, nhưng vẫn có thể chạy vô hạn trên một số đầu vào. Đây là sự khác nhau giữa hai khái niệm:

**Tính đúng đắn bộ phận (partial correctness):** nếu chương trình kết thúc trên một đầu vào thỏa tiền điều kiện, kết quả trả về thỏa hậu điều kiện.

**Tính đúng đắn toàn phần (total correctness):** chương trình kết thúc trên mọi đầu vào thỏa tiền điều kiện và kết quả trả về thỏa hậu điều kiện.

Tính dừng là thành phần bắt buộc của tính đúng đắn toàn phần. Ví dụ, một hàm có thể chỉ trả về giá trị đúng ở trường hợp cơ sở, nhưng nếu không bao giờ đạt đến trường hợp cơ sở thì điều đó không giúp bảo đảm thuật toán đúng trên đầu vào ban đầu.

### 1.1. Ví dụ: vòng lặp có thể không dừng

~~~text
i = 0
while i < n:
    process(i)
    i = i - 1
~~~

Nếu \(n>0\), biến \(i\) bắt đầu từ 0 và giảm dần. Điều kiện \(i<n\) vẫn đúng sau mỗi lượt, nên vòng lặp không kết thúc trong mô hình số nguyên không giới hạn.

Ngược lại, nếu cập nhật bằng \(i=i+1\), vòng lặp sẽ kết thúc với \(n\geq0\), vì sau đủ \(n\) lượt ta có \(i=n\) và điều kiện \(i<n\) sai.

Chỉ nhìn vào thân vòng lặp hoặc số phép toán trong một lượt không đủ để kết luận thời gian chạy. Phải chứng minh rằng điều kiện dừng cuối cùng sẽ được thỏa mãn.

## 2. Biến thể vòng lặp và hàm xếp hạng

Một cách chứng minh tính dừng phổ biến là tìm một hàm ánh xạ trạng thái hiện tại vào một tập có thứ tự tốt. Hàm đó được gọi là **hàm xếp hạng** (ranking function) hoặc, trong phân tích vòng lặp, **biến thể vòng lặp** (loop variant).

Một biến thể đơn giản có dạng:

\[
V:\text{States}\rightarrow\mathbb{N}
\]

với \(\mathbb{N}=\{0,1,2,\ldots\}\). Ta cần chứng minh:

1. Giá trị ban đầu \(V(s_0)\) hữu hạn.
2. Ở mọi trạng thái mà vòng lặp hoặc đệ quy còn tiếp tục, \(V(s)\geq0\).
3. Sau mỗi bước chưa kết thúc, giá trị mới giảm nghiêm ngặt:

\[
V(s_{i+1})<V(s_i)
\]

Không có dãy vô hạn các số nguyên không âm giảm nghiêm ngặt. Mỗi lần giảm ít nhất 1, nên nếu giá trị ban đầu là \(v_0\), số bước chưa kết thúc không vượt quá \(v_0\). Vì thế thuật toán phải kết thúc.

Đây là một chứng minh bằng **thứ tự tốt** (well-founded order). Tính chất quan trọng không phải chỉ là biến “có vẻ nhỏ dần”, mà là nó không thể giảm vô hạn trong miền giá trị đã chọn.

### 2.1. Vì sao chỉ giảm là chưa đủ?

Xét dãy:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

Dãy này giảm nghiêm ngặt nhưng không đạt 0 sau hữu hạn bước. Vì vậy, nếu biến thể được phép nhận giá trị thực không âm, tính chất giảm nghiêm ngặt đơn thuần chưa đủ để chứng minh kết thúc.

Một cách sửa là dùng một biến thể nguyên không âm, hoặc chứng minh mỗi bước giảm ít nhất một lượng dương cố định. Với dãy số thực, một chuỗi có thể giảm vô hạn lần và vẫn bị chặn dưới.

Ví dụ, nếu một vòng lặp cập nhật \(x\leftarrow x/2\) trên số thực và tiếp tục khi \(x>0\), về mặt toán học \(x\) không bao giờ bằng 0 sau hữu hạn lần chia. Trong máy tính dấu phẩy động, giá trị có thể bị làm tròn thành 0 hoặc số dưới chuẩn, nhưng đó là hành vi phụ thuộc biểu diễn số và không thay thế chứng minh trong mô hình toán học.

## 3. Chọn miền có thứ tự tốt

Số tự nhiên là miền đơn giản nhất để xây dựng biến thể, nhưng không phải thuật toán nào cũng có một biến tự nhiên giảm rõ ràng. Ta có thể dùng những tập có thứ tự tốt khác.

Một tập có thứ tự tốt là tập được sắp thứ tự sao cho mọi tập con không rỗng đều có phần tử nhỏ nhất. Theo chiều giảm của thứ tự đó, không tồn tại chuỗi vô hạn giảm nghiêm ngặt.

Các lựa chọn thường gặp:

- Một số tự nhiên biểu diễn số phần tử chưa xử lý.
- Một số nguyên không âm biểu diễn khoảng cách đến đích.
- Một bộ gồm nhiều số tự nhiên, so sánh theo thứ tự từ điển.
- Một cấu trúc hữu hạn có kích thước hoặc độ phức tạp giảm sau mỗi bước.

Với bài toán có nhiều giai đoạn, một biến thể đơn có thể không giảm ở mọi bước. Chẳng hạn một vòng lặp ngoài giảm biến \(i\), nhưng mỗi lần bắt đầu vòng lặp trong lại đặt \(j\) về giá trị lớn. Khi đó, có thể dùng một bộ có thứ tự từ điển.

### 3.1. Thứ tự từ điển

Với hai cặp số tự nhiên \((a,b)\) và \((c,d)\), ta nói:

\[
(a,b)<_{\mathrm{lex}}(c,d)
\]

nếu \(a<c\), hoặc \(a=c\) và \(b<d\).

Nói cách khác, so sánh thành phần thứ nhất trước. Chỉ khi hai thành phần thứ nhất bằng nhau mới so sánh thành phần thứ hai.

Thứ tự từ điển trên một bộ hữu hạn các số tự nhiên là thứ tự tốt. Vì vậy, nếu mỗi bước làm bộ giảm nghiêm ngặt theo thứ tự này và mọi thành phần vẫn là số tự nhiên, không thể có chuỗi bước vô hạn.

## 4. Chứng minh tính dừng của vòng lặp đếm ngược

Xét:

~~~text
Countdown(n):
    i = n
    while i > 0:
        process(i)
        i = i - 1
~~~

Giả sử tiền điều kiện là \(n\in\mathbb{N}\). Chọn biến thể:

\[
V(i)=i
\]

Khi vòng lặp tiếp tục, điều kiện \(i>0\) bảo đảm \(V(i)\) là số nguyên dương. Sau mỗi lượt:

\[
V(i-1)=i-1<V(i)
\]

Giá trị biến thể vẫn không âm. Do đó vòng lặp phải dừng. Chính xác có \(n\) lượt nếu thân vòng lặp không thay đổi \(i\) theo cách khác.

### 4.1. Từ chứng minh dừng đến cận thời gian

Vì mỗi lượt giảm \(i\) đúng 1, bắt đầu từ \(n\) và dừng tại 0, số lượt chính xác là \(n\). Nếu công việc mỗi lượt là \(O(1)\), tổng thời gian là:

\[
T(n)=\Theta(n)
\]

Ở đây, chứng minh tính dừng và phân tích thời gian dùng cùng một biến thể. Chứng minh dừng cho biết số lượt hữu hạn; mức giảm cụ thể cho biết cận số lượt.

Nếu biến thể chỉ được chứng minh giảm nghiêm ngặt mà không có cận giảm tối thiểu theo đơn vị, ta có thể kết luận dừng trong miền số tự nhiên nhưng chưa chắc đã có cận thời gian mong muốn theo kích thước đầu vào. Muốn phân tích thời gian, cần định lượng số bước hoặc xây dựng một cận trên cho số lần giảm.

## 5. Vòng lặp lồng nhau với biến thể từ điển

Xét vòng lặp ngoài đếm từ \(n\) xuống 1; với mỗi giá trị của \(i\), vòng lặp trong đếm từ \(m\) xuống 1:

~~~text
i = n
j = m
while i > 0:
    if j > 0:
        process(i, j)
        j = j - 1
    else:
        i = i - 1
        j = m
~~~

Biến \(j\) có thể tăng từ 0 trở lại \(m\), nên không thể dùng \(j\) làm biến thể đơn giảm ở mọi bước. Biến \(i\) không đổi trong vòng trong, nhưng giảm khi vòng trong hoàn tất.

Chọn bộ biến thể:

\[
V(i,j)=(i,j)
\]

và so sánh theo thứ tự từ điển.

- Nếu \(j>0\), bước tiếp theo giữ nguyên \(i\) và giảm \(j\) một đơn vị. Cặp mới nhỏ hơn theo thành phần thứ hai.
- Nếu \(j=0\), bước tiếp theo giảm \(i\) một đơn vị. Dù \(j\) được đặt lại thành \(m\), thành phần thứ nhất đã giảm, nên cặp mới vẫn nhỏ hơn theo thứ tự từ điển.

Trong khi vòng lặp tiếp tục, \(i\) và \(j\) đều là số nguyên không âm. Vì cặp \((i,j)\) giảm nghiêm ngặt theo một thứ tự tốt, vòng lặp kết thúc.

Nếu \(m,n\) là số nguyên không âm và mỗi cặp \((i,j)\) với \(1\leq i\leq n\), \(1\leq j\leq m\) được xử lý đúng một lần, số lần gọi process là \(nm\). Ngoài ra, vòng lặp còn thực hiện một lượt cho mỗi lần phát hiện \(j=0\) để giảm \(i\) và đặt lại \(j\), nên tổng số lượt kiểm tra thân là \(n(m+1)\). Vì vậy, với chi phí hằng số cho mỗi lượt:

\[
T(n,m)=\Theta(n(m+1))
\]

Khi \(m\geq1\), biểu thức trên tương đương \(\Theta(nm)\); nếu \(m=0\), vòng lặp vẫn cần \(\Theta(n)\) lượt điều khiển để giảm \(i\). Ví dụ này cho thấy biến thể từ điển vừa chứng minh tính dừng, vừa giúp nhận ra cấu trúc số lượt của vòng lặp lồng nhau.

## 6. Chứng minh đệ quy đạt đến trường hợp cơ sở

Với hàm đệ quy, cần kiểm tra hai điều:

1. Trường hợp cơ sở có tồn tại và được xử lý đúng.
2. Mọi lời gọi đệ quy từ một đầu vào hợp lệ đều tiến gần đến trường hợp cơ sở theo một biến thể có thứ tự tốt.

Xét hàm giai thừa:

~~~text
Factorial(n):
    if n == 0:
        return 1
    return n * Factorial(n - 1)
~~~

Tiền điều kiện là \(n\in\mathbb{N}\). Chọn biến thể \(V(n)=n\). Nếu \(n>0\), lời gọi con nhận \(n-1\), là số tự nhiên nhỏ hơn \(n\). Vì vậy, sau hữu hạn lần gọi, đối số đạt 0 và hàm kết thúc.

Điều kiện miền đầu vào rất quan trọng. Nếu cho phép \(n<0\), lời gọi \(n-1\) tiếp tục giảm và không bao giờ đạt 0. Hàm không dừng trên miền số nguyên âm. Một chứng minh chỉ đúng khi tiền điều kiện được nêu rõ.

### 6.1. Chứng minh bằng quy nạp theo biến thể

Một cách trình bày tương đương là quy nạp trên \(n\):

- **Cơ sở:** với \(n=0\), hàm trả về ngay.
- **Bước quy nạp:** giả sử lời gọi với \(n-1\) kết thúc. Với \(n>0\), lời gọi tại \(n\) gọi hàm với \(n-1\), nên lời gọi con kết thúc theo giả thiết quy nạp; sau đó lời gọi cha thực hiện phép nhân và trả về.

Đây là quy nạp mạnh theo một đại lượng giảm. Khi bài toán con có thể có nhiều kích thước khác nhau, cần giả sử kết thúc cho mọi kích thước nhỏ hơn thay vì chỉ một kích thước liền trước.

## 7. Ví dụ: tìm kiếm nhị phân

Tìm kiếm nhị phân duy trì một đoạn chỉ số có thể chứa giá trị cần tìm:

~~~text
BinarySearch(A, target):
    lo = 0
    hi = length(A) - 1
    while lo <= hi:
        mid = lo + floor((hi - lo) / 2)
        if A[mid] == target:
            return mid
        if A[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return NOT_FOUND
~~~

Chọn biến thể là số phần tử trong đoạn tìm kiếm:

\[
V=\max(0,hi-lo+1)
\]

Khi vòng lặp tiếp tục, \(lo\leq hi\), nên \(V=hi-lo+1\) là số nguyên dương. Nếu phần tử giữa không phải kết quả:

- Nếu \(A[mid]<target\), cập nhật \(lo=mid+1\), loại bỏ \(mid\) và toàn bộ vị trí bên trái.
- Nếu \(A[mid]>target\), cập nhật \(hi=mid-1\), loại bỏ \(mid\) và toàn bộ vị trí bên phải.

Trong cả hai trường hợp, đoạn mới có ít phần tử hơn đoạn cũ. Vì \(V\) là số nguyên không âm và giảm nghiêm ngặt, vòng lặp kết thúc.

Thực tế, sau mỗi lần so sánh không thành công, kích thước đoạn còn lại không vượt quá một nửa kích thước cũ, bỏ qua làm tròn. Vì vậy số lượt là \(O(\log n)\). Có những đầu vào cần tiếp tục chia đôi cho đến khi đoạn rỗng hoặc còn một phần tử, nên cận xấu nhất là \(\Theta(\log n)\).

Chứng minh dừng dựa vào việc đoạn giảm nghiêm ngặt. Chứng minh cận logarit mạnh hơn vì nó chỉ ra đoạn giảm theo một tỉ lệ cụ thể.

## 8. Ví dụ: thuật toán Euclid

Thuật toán Euclid tính ước chung lớn nhất:

~~~text
GCD(a, b):
    if b == 0:
        return a
    return GCD(b, a mod b)
~~~

Giả sử tiền điều kiện là \(a,b\) là số nguyên không âm. Nếu \(b=0\), thuật toán kết thúc. Nếu \(b>0\), phép chia có dư cho:

\[
0\leq a\bmod b<b
\]

Lời gọi tiếp theo là \(GCD(b,r)\), trong đó \(r=a\bmod b\). Chọn biến thể là đối số thứ hai:

\[
V(a,b)=b
\]

Ở mỗi lời gọi chưa kết thúc, \(b>0\) và đối số thứ hai mới \(r\) là số nguyên không âm nhỏ hơn \(b\). Vì vậy biến thể giảm nghiêm ngặt và thuật toán phải kết thúc.

Để phân tích thời gian, cần thêm một lập luận định lượng về số bước. Với \(a,b>0\), một kết quả chặt hơn cho biết số phép chia trong trường hợp xấu nhất là \(O(\log\min(a,b))\). Nếu \(b=0\), thuật toán kết thúc ngay; nếu \(a=0\) và \(b>0\), thuật toán thực hiện thêm một lời gọi với đối số thứ hai bằng 0 rồi kết thúc. Vì vậy các trường hợp có ít nhất một đối số bằng 0 đều cần thời gian hằng số. Chứng minh dừng chỉ bảo đảm hữu hạn bước, chưa tự nó chứng minh cận logarit.

Nếu \(a=b=0\), lời gọi đầu tiên có \(b=0\) và hàm trả về 0 theo mã giả. Tuy nhiên, ý nghĩa toán học của \(\gcd(0,0)\) tùy quy ước. Đặc tả nên nói rõ có cho phép cặp này hay không và giá trị trả về được định nghĩa thế nào.

## 9. Đệ quy nhiều nhánh: mọi lời gọi con đều phải tiến triển

Một lời gọi có thể tạo nhiều bài toán con. Chứng minh tính dừng phải áp dụng cho từng nhánh được gọi, không chỉ cho một nhánh thuận tiện.

Ví dụ:

~~~text
Solve(n):
    if n <= 1:
        return
    Solve(n - 1)
    Solve(n - 2)
~~~

Với tiền điều kiện \(n\in\mathbb{N}\), mọi lời gọi con được tạo khi \(n>1\) đều có đối số nhỏ hơn \(n\) và vẫn không âm. Dùng biến thể \(V(n)=n\), cả hai nhánh đều giảm. Cây có thể phân nhánh mạnh, nhưng mọi đường đi đều có độ sâu hữu hạn không quá \(n\), nên cây lời gọi hữu hạn.

Nếu một nhánh gọi lại cùng kích thước hoặc kích thước lớn hơn, biến thể đang chọn có thể không chứng minh được tính dừng. Điều đó chưa tự động chứng minh thuật toán không dừng; có thể cần tìm một biến thể khác. Nhưng nếu tồn tại một đường thực thi hợp lệ lặp vô hạn, thuật toán không dừng trên đầu vào tạo ra đường đó.

Với cây phân nhánh hữu hạn ở mỗi nút và độ sâu bị chặn bởi một số hữu hạn, tổng số nút cũng hữu hạn. Đây là cơ sở để từ một biến thể giảm theo số tự nhiên suy ra toàn bộ quá trình đệ quy hữu hạn, miễn là mỗi lời gọi tạo hữu hạn lời gọi con.

## 10. Đệ quy tương hỗ và nhiều loại trạng thái

Hai hàm có thể gọi lẫn nhau:

~~~text
Even(n):
    if n == 0:
        return true
    return Odd(n - 1)

Odd(n):
    if n == 0:
        return false
    return Even(n - 1)
~~~

Chỉ nhìn tên hàm không đủ để chứng minh dừng. Ta xét cả trạng thái gồm tên hàm và đối số. Chọn biến thể \(V(n)=n\), không phụ thuộc đang ở hàm Even hay Odd. Mỗi lời gọi chuyển sang hàm kia nhưng giảm đối số một đơn vị. Với \(n\in\mathbb{N}\), quá trình đạt trường hợp cơ sở sau đúng \(n\) lần chuyển lời gọi.

Trong các hệ thống đệ quy tương hỗ phức tạp hơn, có thể cần biến thể kết hợp loại hàm và dữ liệu. Chẳng hạn, một bộ \((p,n)\) có thể được so sánh từ điển: chuyển sang giai đoạn có thứ tự ưu tiên thấp hơn, hoặc giữ giai đoạn và giảm kích thước. Mục tiêu là bảo đảm mọi cạnh trong đồ thị lời gọi đều làm giảm cùng một thứ tự tốt.

## 11. Khi biến thể không giảm trong mọi bước

Không phải mọi biến trạng thái đều giảm ở mỗi thao tác. Một thuật toán có thể tăng một đại lượng trong khi giảm một đại lượng khác. Khi đó, cần chọn biến thể phản ánh tiến triển tổng thể.

Ví dụ, một thuật toán xử lý các phần tử theo hai giai đoạn:

- Giai đoạn 1 đưa các phần tử vào một hàng đợi.
- Giai đoạn 2 lấy phần tử ra và xử lý.

Số phần tử trong hàng đợi có thể tăng ở giai đoạn đầu rồi giảm ở giai đoạn sau. Chỉ dùng kích thước hàng đợi làm biến thể có thể không chứng minh được dừng. Có thể dùng bộ gồm số phần tử chưa được tạo và số phần tử còn chờ, nếu mỗi bước làm bộ này giảm theo một thứ tự từ điển phù hợp.

Một cách khác là xây dựng biến thể từ số công việc còn lại trong toàn bộ hệ thống, bao gồm cả công việc đang chờ và công việc chưa được sinh. Biến thể phải được định nghĩa sao cho mỗi bước chuyển trạng thái làm nó giảm nghiêm ngặt.

Không nên tự ý cộng các đại lượng tùy ý. Cần chứng minh công thức đã chọn luôn không âm và thực sự giảm ở mọi bước chưa kết thúc.

## 12. Phân biệt chứng minh dừng với chứng minh cận thời gian

Chứng minh dừng và phân tích thời gian có liên hệ nhưng trả lời hai câu hỏi khác nhau.

**Chứng minh dừng:** có tồn tại một số hữu hạn bước sau đó thuật toán kết thúc không?

**Phân tích thời gian:** số bước hoặc tổng chi phí tăng thế nào theo kích thước đầu vào?

Ví dụ, nếu một vòng lặp giảm một số nguyên dương \(x\) theo một hàm nào đó và chứng minh \(x\) giảm nghiêm ngặt, ta biết vòng lặp kết thúc. Nhưng để có cận thời gian, cần biết mức giảm:

- Nếu \(x\leftarrow x-1\), số bước có thể là \(\Theta(x_0)\).
- Nếu \(x\leftarrow\lfloor x/2\rfloor\), số bước là \(\Theta(\log x_0)\).
- Nếu mỗi bước trừ một số phụ thuộc dữ liệu, số bước cần được phân tích từ quy luật đó.

Một biến thể có thể chứng minh dừng nhưng cho cận trên rất lỏng. Ví dụ, nếu mỗi bước giảm ít nhất 1 từ giá trị ban đầu \(n^3\), ta có cận \(O(n^3)\), ngay cả khi thuật toán thực tế giảm nhanh hơn nhiều. Muốn có cận chặt, cần mô hình hóa chính xác hơn.

## 13. Vì sao phải kiểm tra tính dừng trước khi giải truy hồi?

Một công thức truy hồi thời gian thường được viết:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+g(n)
\]

Trong đó \(n_i\) là kích thước các bài toán con và \(g(n)\) là chi phí ngoài các lời gọi con. Công thức này giả định:

1. Mỗi lời gọi con được xác định và có kích thước hợp lệ.
2. Các lời gọi con đều kết thúc.
3. Số lời gọi con trong một nút là hữu hạn.
4. Chi phí cục bộ \(g(n)\) là hữu hạn.
5. Quá trình phân rã cuối cùng đạt đến trường hợp cơ sở.

Nếu một lời gọi không bao giờ đạt trường hợp cơ sở, tổng thời gian của nó không phải một nghiệm hữu hạn thông thường của truy hồi. Nếu một lời gọi tạo ra vô hạn lời gọi con, việc cộng hữu hạn các số hạng cũng không mô tả được quá trình.

### 13.1. Ví dụ truy hồi không có tiến triển

~~~text
Bad(n):
    if n == 0:
        return
    Bad(n)
~~~

Với \(n\neq0\), hàm gọi lại chính nó với cùng đối số. Không có sự giảm kích thước và không có đường đi đến trường hợp cơ sở. Một phương trình hình thức như \(T(n)=T(n)+O(1)\) không có nghiệm thời gian hữu hạn phù hợp với lần chạy này.

### 13.2. Truy hồi có tiến triển

~~~text
Good(n):
    if n <= 1:
        return
    Good(floor(n / 2))
~~~

Với \(n\in\mathbb{N}\), đối số giảm về 1 sau \(O(\log n)\) lời gọi. Khi mỗi lời gọi làm công việc hằng số:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
\]

Giải truy hồi cho:

\[
T(n)=\Theta(\log n)
\]

Ở đây, việc giảm đối số chứng minh dừng; quy luật chia đôi định lượng số mức; chi phí hằng số mỗi mức cho cận thời gian.

## 14. Quy nạp mạnh và thứ tự tốt trong chứng minh đệ quy

Khi chứng minh một hàm đệ quy kết thúc và trả về đúng kết quả, có thể dùng quy nạp mạnh trên biến thể:

1. Xác định miền giá trị của biến thể, thường là số tự nhiên.
2. Chứng minh các trường hợp cơ sở kết thúc và thỏa hậu điều kiện.
3. Xét một trạng thái có biến thể \(v>v_{\min}\).
4. Chứng minh mọi lời gọi con đều có biến thể nhỏ hơn \(v\).
5. Dùng giả thiết quy nạp mạnh để kết luận mọi lời gọi con kết thúc và đúng.
6. Chứng minh phần kết hợp của lời gọi hiện tại tạo kết quả thỏa hậu điều kiện.

Quy nạp mạnh thích hợp khi lời gọi con có thể giảm nhiều mức, chẳng hạn từ \(n\) xuống \(\lfloor n/2\rfloor\), hoặc tạo nhiều kích thước con khác nhau. Không cần các lời gọi phải giảm đúng một đơn vị; chỉ cần tất cả đều nhỏ hơn theo thứ tự tốt.

Với một thứ tự từ điển, bước quy nạp được hiểu theo thứ tự đó. Nếu cặp \((a,b)\) giảm vì \(a\) nhỏ hơn, ta không cần yêu cầu thành phần \(b\) cũng giảm.

## 15. Tính dừng trong mô hình số học máy

Các chứng minh trên thường giả sử số nguyên có độ chính xác không giới hạn. Máy tính thực tế dùng kiểu số có miền hữu hạn, nên phép toán có thể tràn hoặc quay vòng.

Ví dụ:

~~~text
i = 0
while i <= LIMIT:
    process(i)
    i = i + 1
~~~

Nếu kiểu số có giới hạn và phép tăng tại giá trị lớn nhất bị tràn về số âm, điều kiện có thể tiếp tục đúng và vòng lặp không kết thúc như mô hình số nguyên toán học dự đoán.

Tương tự, phép tính giữa, phép cộng kích thước hoặc cập nhật chỉ số có thể tràn trước khi biến thể giảm đúng như chứng minh. Khi triển khai, cần:

- Chọn kiểu số đủ miền cho mọi trạng thái hợp lệ.
- Tránh phép toán có thể tràn trước khi kiểm tra điều kiện.
- Dùng công thức cập nhật an toàn, chẳng hạn tính điểm giữa bằng \(lo+\lfloor(hi-lo)/2\rfloor\) khi miền giá trị và phép trừ đã được kiểm soát.
- Xử lý giá trị âm, giá trị cực đại và dữ liệu ngoài miền tiền điều kiện.

Một chứng minh toán học và một chương trình thực thi chỉ tương ứng khi các phép toán của chương trình tuân theo mô hình đã dùng trong chứng minh.

## 16. Lỗi thường gặp khi chứng minh tính dừng

- **Chỉ nói biến “tiến gần đến 0”.** Cần chỉ ra miền giá trị có thứ tự tốt và biến giảm nghiêm ngặt.
- **Dùng số thực không âm làm biến thể mà không có cận giảm cố định.** Một dãy thực có thể giảm vô hạn lần mà không đạt ngưỡng dừng.
- **Quên tiền điều kiện.** Hàm giai thừa giảm \(n\) chỉ dừng theo trường hợp cơ sở 0 trên miền \(n\in\mathbb{N}\), không phải mọi số nguyên.
- **Kiểm tra một nhánh đệ quy nhưng bỏ nhánh khác.** Mọi lời gọi con được tạo ra phải tiến triển.
- **Dùng biến thay đổi theo cả hai chiều.** Một biến có thể tăng khi vòng lặp vẫn tiến triển; cần chọn biến thể tổng hợp phù hợp.
- **Nhầm tính dừng với tốc độ nhanh.** Kết thúc sau hữu hạn bước không có nghĩa số bước là đa thức hoặc nhỏ.
- **Giải truy hồi trước khi xác định trường hợp cơ sở.** Truy hồi thời gian cần miền kích thước và điểm dừng hợp lệ.
- **Bỏ qua tràn số.** Biến thể có thể giảm trong số học toán học nhưng không giảm trong kiểu số máy.
- **Suy ra cận chặt từ một biến thể lỏng.** Biến thể cho cận số bước, nhưng có thể không phản ánh chính xác số lượt thực tế.

## 17. Quy trình kiểm tra tiến triển và tính dừng

Trước khi phân tích thời gian một vòng lặp hoặc thuật toán đệ quy, hãy làm theo quy trình:

1. **Nêu miền đầu vào:** kiểu và giới hạn của các tham số, kể cả trường hợp biên.
2. **Xác định trạng thái:** những biến nào thay đổi qua mỗi bước hoặc mỗi lời gọi.
3. **Xác định điều kiện kết thúc:** trường hợp cơ sở, điều kiện vòng lặp sai hoặc điều kiện trả về.
4. **Chọn biến thể:** một số tự nhiên hoặc bộ có thứ tự tốt phản ánh công việc còn lại.
5. **Chứng minh không âm:** biến thể hợp lệ ở mọi trạng thái còn tiếp tục.
6. **Chứng minh giảm nghiêm ngặt:** mọi bước hoặc mọi lời gọi con đều làm biến thể nhỏ hơn.
7. **Kết luận dừng:** dùng tính chất thứ tự tốt để loại trừ chuỗi bước vô hạn.
8. **Định lượng mức giảm:** tìm cận số bước, chẳng hạn giảm 1 hoặc giảm một nửa.
9. **Lập truy hồi thời gian:** chỉ sau khi đã xác định lời gọi con kết thúc và trường hợp cơ sở hợp lệ.
10. **Kiểm tra mô hình máy:** bảo đảm tràn số, phép chia và kiểu dữ liệu không phá vỡ lập luận.

Nếu chưa tìm được biến thể, không nên mặc nhiên kết luận thuật toán không dừng. Có thể cần hiểu rõ hơn cấu trúc trạng thái, tìm một thứ tự từ điển hoặc chứng minh một bất biến khác. Nhưng cho đến khi có chứng minh phù hợp, tính dừng vẫn chưa được xác lập.

## 18. Bài tập tự luyện

**Bài 1.** Xét vòng lặp:

~~~text
x = n
while x > 0:
    x = x - 3
~~~

Với tiền điều kiện \(n\in\mathbb{N}\), hãy chọn biến thể và chứng minh vòng lặp kết thúc. Số lượt tối đa có bậc nào?

**Gợi ý đáp án:** Chọn \(V(x)=x\). Khi vòng lặp tiếp tục, \(x>0\); sau mỗi lượt, \(x\) giảm 3. Nếu \(x\) trở thành số âm thì điều kiện sai. Số lượt là \(\lceil n/3\rceil\) khi \(n>0\), nên thời gian là \(\Theta(n)\) nếu mỗi lượt có chi phí hằng số.

**Bài 2.** Một hàm đệ quy gọi chính nó với \(n-2\) cho đến khi \(n\leq0\). Với miền đầu vào \(n\in\mathbb{N}\), hãy chứng minh tính dừng và ước lượng độ sâu.

**Gợi ý đáp án:** Chọn \(V(n)=n\). Khi \(n>0\), đối số mới \(n-2<n\) và vẫn là số nguyên; nếu nó âm, điều kiện \(n\leq0\) kết thúc. Mỗi lời gọi giảm 2, nên độ sâu là \(\Theta(n)\) khi \(n\) tăng.

**Bài 3.** Trong vòng lặp có trạng thái \((i,j)\), nếu \(j>0\) thì giảm \(j\); nếu \(j=0\) thì giảm \(i\) và đặt lại \(j=m\). Vì sao \(j\) không phải biến thể phù hợp, nhưng cặp \((i,j)\) theo thứ tự từ điển lại phù hợp?

**Gợi ý đáp án:** \(j\) có thể tăng từ 0 lên \(m\), nên không giảm ở mọi bước. Với thứ tự từ điển, nếu \(j>0\), thành phần thứ nhất giữ nguyên và thành phần thứ hai giảm; nếu \(j=0\), thành phần thứ nhất \(i\) giảm nên cặp mới nhỏ hơn bất kể \(j\) được đặt lại. Cả hai thành phần vẫn là số tự nhiên.

**Bài 4.** Một thuật toán đệ quy có truy hồi thời gian dự kiến \(T(n)=2T(n-1)+O(1)\), nhưng một lời gọi con nhận lại đúng \(n\) thay vì \(n-1\). Vì sao không thể áp dụng trực tiếp cách giải truy hồi thông thường để kết luận thời gian hữu hạn?

**Gợi ý đáp án:** Nhánh gọi lại kích thước \(n\) không tiến triển và có thể tạo chuỗi lời gọi vô hạn trước khi các nhánh khác được thực hiện. Cần chứng minh mọi lời gọi con giảm theo một thứ tự tốt và đạt trường hợp cơ sở. Nếu không, truy hồi không mô tả một cây lời gọi hữu hạn và không thể suy ra thời gian chạy hữu hạn bằng cách giải truy hồi thông thường.

## Kết luận

Chứng minh tiến triển và tính dừng phải đi trước việc phân tích thời gian của vòng lặp hoặc đệ quy. Một biến thể hợp lệ nằm trong miền có thứ tự tốt và giảm nghiêm ngặt sau mỗi bước chưa kết thúc; nhờ đó loại trừ được chuỗi thực thi vô hạn. Với thuật toán đệ quy, mọi lời gọi con phải tiến triển đến trường hợp cơ sở; với vòng lặp, biến thể phải phản ánh công việc còn lại ngay cả khi một số biến trạng thái tăng trở lại. Sau khi chứng minh dừng, ta mới định lượng mức giảm, lập truy hồi và giải cận thời gian. Cách làm này bảo đảm công thức độ phức tạp đang phân tích thực sự mô tả một phép tính hữu hạn trên miền đầu vào đã xác định.
