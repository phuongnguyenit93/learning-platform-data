# Không gian cực đại đang dùng khác với tổng lượng bộ nhớ đã cấp phát

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Không gian và cấp phát**. Khi phân tích bộ nhớ, có hai câu hỏi khác nhau: tại một thời điểm, thuật toán cần giữ đồng thời bao nhiêu bộ nhớ; và trong suốt lần chạy, thuật toán đã yêu cầu cấp phát tổng cộng bao nhiêu byte, kể cả các vùng tạm sau đó được giải phóng?

Đại lượng thứ nhất là **không gian cực đại đang dùng** (peak live space). Đại lượng thứ hai là **tổng lượng cấp phát tích lũy** (cumulative allocated volume). Chúng có thể tăng theo các bậc tiệm cận khác nhau. Một chương trình có thể chỉ cần \(O(n)\) bộ nhớ đồng thời nhưng yêu cầu cấp phát tổng cộng \(\Theta(n^2)\) byte trong suốt quá trình.

Phân biệt hai đại lượng giúp ta chọn đúng mô hình cho giới hạn RAM, thiết kế cấu trúc dữ liệu, đánh giá bộ cấp phát, bộ thu gom rác và đo hiệu năng thực tế.

## 1. Bộ nhớ tại một thời điểm và bộ nhớ trong cả vòng đời

Giả sử thuật toán chạy từ thời điểm bắt đầu đến khi kết thúc. Trong quá trình đó, nó có thể tạo ra nhiều vùng nhớ:

- Mảng hoặc đối tượng chứa dữ liệu đầu vào.
- Cấu trúc phụ như ngăn xếp, hàng đợi, bảng băm hoặc cây.
- Bộ đệm tạm để biến đổi dữ liệu.
- Kết quả được giữ lại để trả về.
- Khung lời gọi hàm trên ngăn xếp thực thi.
- Bộ nhớ nội bộ do thư viện hoặc bộ cấp phát sử dụng.

Một vùng nhớ có thể được tạo ra, sử dụng, rồi giải phóng trước khi vùng tiếp theo được tạo. Vì vậy, tổng kích thước tất cả vùng nhớ từng được cấp phát không nhất thiết bằng lượng bộ nhớ cần có cùng lúc.

### 1.1. Không gian cực đại đang dùng

Tại thời điểm t, gọi \(L(t)\) là tổng kích thước các vùng nhớ đang còn sống theo mô hình bộ nhớ đã chọn. Không gian cực đại đang dùng là:

\[
S_{\mathrm{peak}}(n)=\max_t L(t)
\]

Trong đó n là kích thước đầu vào. Đây là đại lượng thường dùng khi phân tích không gian của thuật toán: nó đo lượng bộ nhớ cần tồn tại đồng thời ở thời điểm tốn bộ nhớ nhất.

Nếu thuật toán cần một mảng phụ n phần tử và một số biến vô hướng, không gian phụ cực đại thường là \(O(n)\). Nếu thuật toán xử lý từng phần tử bằng một bộ đệm cố định B byte rồi tái sử dụng bộ đệm, phần bộ nhớ phụ đó có thể là \(O(B)\), bất kể số bản ghi cần xử lý là bao nhiêu.

### 1.2. Tổng lượng cấp phát tích lũy

Giả sử chương trình thực hiện m yêu cầu cấp phát. Yêu cầu thứ j xin cấp một vùng có kích thước \(a_j\) byte. Tổng lượng cấp phát tích lũy là:

\[
A_{\mathrm{total}}=\sum_{j=1}^{m}a_j
\]

Đại lượng này cộng kích thước của mọi yêu cầu cấp phát trong suốt lần chạy, kể cả khi vùng nhớ đã được giải phóng trước yêu cầu tiếp theo.

Ta cũng có thể đếm số lần cấp phát:

\[
N_{\mathrm{alloc}}=m
\]

Hai số đo này khác nhau. Một chương trình có thể cấp phát rất nhiều đối tượng nhỏ, hoặc một vài vùng rất lớn. Cả số lần gọi bộ cấp phát lẫn tổng số byte đều có thể ảnh hưởng hiệu năng.

### 1.3. Hai đại lượng trả lời hai câu hỏi

| Đại lượng | Đo điều gì? | Câu hỏi thực tế |
|---|---|---|
| \(S_{\mathrm{peak}}(n)\) | Bộ nhớ còn sống đồng thời lớn nhất | Có vượt giới hạn RAM hoặc heap tại một thời điểm không? |
| \(A_{\mathrm{total}}(n)\) | Tổng byte được yêu cầu cấp phát trong cả lần chạy | Chương trình tạo và loại bỏ bao nhiêu dữ liệu trong suốt quá trình? |
| \(N_{\mathrm{alloc}}(n)\) | Tổng số yêu cầu cấp phát | Có quá nhiều lần gọi bộ cấp phát hoặc tạo đối tượng nhỏ không? |
| RSS cực đại | Dung lượng trang bộ nhớ của tiến trình đang cư trú trong RAM | Hệ điều hành thực sự phải giữ bao nhiêu trang RAM cho tiến trình? |

Trong nhiều bài phân tích thuật toán, \(S_{\mathrm{peak}}\) là trọng tâm của độ phức tạp không gian. Khi đánh giá hiệu năng triển khai, \(A_{\mathrm{total}}\), \(N_{\mathrm{alloc}}\), dung lượng heap và RSS cũng có thể rất quan trọng.

Không nên gọi tất cả các đại lượng này bằng một tên chung rồi so sánh mà không nêu định nghĩa.

## 2. Ví dụ: cấp phát rồi giải phóng trong mỗi lượt

Xét thuật toán thực hiện n lượt. Ở lượt i, nó cấp phát một bộ đệm có i ô, sử dụng bộ đệm, rồi giải phóng trước khi sang lượt tiếp theo.

~~~text
PROCESS(n):
    for i = 1 to n:
        buffer = allocate(i elements)
        use(buffer)
        free(buffer)
~~~

Giả sử mỗi phần tử chiếm w byte và việc giải phóng hoàn tất trước lần cấp phát tiếp theo. Ở lượt i, kích thước bộ đệm là \(wi\) byte. Vì chỉ có một bộ đệm tạm đang sống tại một thời điểm:

\[
S_{\mathrm{peak}}(n)=wn=\Theta(n)
\]

Nhưng tổng lượng cấp phát tích lũy là:

\[
\begin{aligned}
A_{\mathrm{total}}(n)
&=w(1+2+\cdots+n)\\
&=w\frac{n(n+1)}2\\
&=\Theta(n^2)
\end{aligned}
\]

Vậy cùng một chương trình có \(S_{\mathrm{peak}}(n)=\Theta(n)\) và \(A_{\mathrm{total}}(n)=\Theta(n^2)\). Không có mâu thuẫn: tổng lượng cấp phát cộng dồn qua thời gian, còn không gian cực đại chỉ tính phần còn sống đồng thời.

### 2.1. Nếu giữ lại mọi bộ đệm thì sao?

Thay vì giải phóng bộ đệm ở cuối mỗi lượt, giả sử chương trình giữ chúng trong một danh sách đến khi kết thúc:

~~~text
PROCESS-AND-KEEP(n):
    buffers = empty list

    for i = 1 to n:
        buffer = allocate(i elements)
        use(buffer)
        buffers.append(buffer)

    return buffers
~~~

Lúc này, tất cả bộ đệm vẫn còn sống ở cuối chương trình. Không gian cực đại là:

\[
S_{\mathrm{peak}}(n)
=w\sum_{i=1}^{n}i
=\Theta(n^2)
\]

Tổng lượng cấp phát tích lũy cũng là \(\Theta(n^2)\). Sự khác biệt đến từ thời gian sống của các vùng nhớ. Nếu dữ liệu được giải phóng hoặc tái sử dụng, nó không nhất thiết làm tăng không gian cực đại. Nếu dữ liệu được giữ lại, nó góp vào lượng bộ nhớ đang sống.

### 2.2. Cùng kích thước bộ đệm, nhiều lượt

Nếu mỗi lượt cấp phát n byte rồi giải phóng ngay, lặp q lần, ta có:

\[
S_{\mathrm{peak}}(n,q)=\Theta(n)
\]

nhưng:

\[
A_{\mathrm{total}}(n,q)=\Theta(qn)
\]

Khi q tăng, không gian cực đại vẫn giữ nguyên nếu các lần cấp phát không chồng lấn. Tổng lượng cấp phát tăng tuyến tính theo q. Đây là tình huống thường gặp khi một tác vụ lặp đi lặp lại việc tạo bộ đệm tạm, chuỗi trung gian hoặc đối tượng phục vụ từng yêu cầu.

## 3. Cấp phát tạm thời trong thuật toán xử lý dữ liệu

Xét chương trình đọc n bản ghi. Với mỗi bản ghi, chương trình tạo một đối tượng tạm để chuẩn hóa dữ liệu, dùng nó để tính kết quả rồi bỏ tham chiếu.

~~~text
PROCESS-RECORDS(records):
    result = 0

    for each record in records:
        temporary = normalize(record)
        result = result + evaluate(temporary)
        release(temporary)

    return result
~~~

Giả sử mỗi bản ghi có kích thước tối đa L byte, đối tượng tạm có kích thước \(O(L)\), chỉ một đối tượng tạm được giữ tại một thời điểm và kết quả chỉ là một số vô hướng.

Không gian phụ cực đại là \(O(L)\), không phụ thuộc trực tiếp n. Nếu L bị chặn bởi một hằng số, có thể xem bộ nhớ phụ là \(O(1)\) theo n.

Nếu mỗi lần chuẩn hóa tạo một đối tượng có kích thước xấp xỉ L byte, tổng lượng cấp phát trong n lượt là:

\[
A_{\mathrm{total}}(n,L)=O(nL)
\]

Một chương trình như vậy có thể có không gian cực đại nhỏ nhưng tạo ra lượng dữ liệu tạm rất lớn trong một lần xử lý tập dữ liệu lớn.

### 3.1. Tái sử dụng bộ đệm

Nếu thao tác chuẩn hóa cho phép ghi kết quả vào một bộ đệm đã cấp phát, ta có thể tạo bộ đệm một lần rồi dùng lại:

~~~text
PROCESS-RECORDS-REUSE(records):
    buffer = allocate(MAX_RECORD_SIZE)
    result = 0

    for each record in records:
        normalize_into(record, buffer)
        result = result + evaluate(buffer)

    free(buffer)
    return result
~~~

Trong mô hình này, bộ đệm được cấp phát một lần. Nếu kích thước tối đa là L byte:

\[
S_{\mathrm{peak}}(n,L)=O(L)
\]

và phần cấp phát bộ đệm là:

\[
A_{\mathrm{total}}(n,L)=O(L)
\]

thay vì \(O(nL)\).

Việc tái sử dụng có thể giảm số lần gọi bộ cấp phát và lượng byte cấp phát tích lũy. Tuy nhiên, nó đòi hỏi quản lý vòng đời và trạng thái bộ đệm cẩn thận: không được ghi đè dữ liệu khi một thao tác khác vẫn cần dùng nó, và phải bảo đảm dung lượng đủ cho bản ghi lớn nhất.

## 4. Mảng động: tổng lượng cấp phát phụ thuộc chiến lược tăng dung lượng

Mảng động là ví dụ điển hình cho sự khác biệt giữa dung lượng cực đại và tổng lượng cấp phát. Giả sử ta cần thêm n phần tử vào một mảng.

### 4.1. Cấp phát lại đúng kích thước sau mỗi lần thêm

Một cách đơn giản nhưng tốn kém là mỗi lần thêm một phần tử, tạo một mảng mới có kích thước tăng thêm một, sao chép dữ liệu cũ rồi giải phóng mảng cũ.

~~~text
APPEND-EXACTLY(arr, x):
    newArr = allocate(arr.length + 1)
    copy all elements of arr into newArr
    newArr[arr.length] = x
    free(arr)
    arr = newArr
~~~

Sau n lần thêm, các yêu cầu cấp phát có kích thước 1, 2, ..., n phần tử. Nếu mỗi phần tử chiếm w byte, tổng lượng cấp phát là:

\[
A_{\mathrm{total}}(n)
=w\sum_{i=1}^{n}i
=\Theta(n^2)
\]

Tại thời điểm đang sao chép, mảng cũ và mảng mới cùng tồn tại. Ở lần thêm cuối, kích thước hai mảng là n - 1 và n phần tử, nên không gian cực đại của hai vùng này là:

\[
w(n-1)+wn=\Theta(n)
\]

Bộ nhớ đang dùng cực đại chỉ tuyến tính, dù tổng lượng cấp phát là bậc hai. Ngoài ra, tổng số phần tử được sao chép cũng là:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2)
\]

Vì vậy, chiến lược này vừa có nhiều byte cấp phát tích lũy, vừa có chi phí sao chép bậc hai.

### 4.2. Tăng dung lượng theo cấp số nhân

Một chiến lược phổ biến là tăng dung lượng gấp đôi khi mảng đầy. Dung lượng lần lượt có thể là 1, 2, 4, 8, ..., đến một giá trị C đủ chứa n phần tử.

Nếu C là lũy thừa của hai nhỏ nhất không nhỏ hơn n, thì:

\[
n\leq C<2n
\]

Tổng dung lượng các mảng được cấp phát qua các lần mở rộng là:

\[
1+2+4+\cdots+C<2C=O(n)
\]

Vì thế, tổng lượng cấp phát theo dung lượng mảng là \(O(n)\).

Khi mở rộng, mảng cũ và mảng mới có thể cùng tồn tại trong lúc sao chép. Nếu dung lượng cũ là C/2 và dung lượng mới là C, tổng dung lượng hai mảng là \(3C/2=O(n)\). Không gian cực đại vẫn là \(O(n)\).

Số phần tử được sao chép qua tất cả các lần mở rộng cũng có tổng là:

\[
1+2+4+\cdots+\frac C2<C=O(n)
\]

Do đó, tổng công việc sao chép trong n lần thêm là tuyến tính. Đây là cơ sở của kết quả chi phí khấu hao \(O(1)\) cho thao tác thêm vào cuối mảng động với chiến lược tăng dung lượng hình học.

### 4.3. So sánh hai chiến lược

| Đại lượng | Cấp phát đúng kích thước mỗi lần | Tăng dung lượng gấp đôi |
|---|---:|---:|
| Số lần cấp phát | \(\Theta(n)\) | \(O(\log n)\) lần mở rộng, cộng lần đầu |
| Tổng dung lượng các vùng mảng đã cấp phát | \(\Theta(n^2)\) | \(O(n)\) |
| Bộ nhớ cực đại khi sao chép | \(O(n)\) | \(O(n)\) |
| Tổng số phần tử được sao chép | \(\Theta(n^2)\) | \(O(n)\) |
| Chi phí khấu hao mỗi lần thêm | \(\Theta(n)\) trong mô hình này | \(O(1)\) |

Bảng giả định mảng cũ được giải phóng sau khi sao chép và chỉ tính dung lượng dữ liệu của các vùng mảng. Bộ cấp phát thực tế có thể giữ lại vùng đã giải phóng hoặc cộng thêm metadata, căn chỉnh và dung lượng dự phòng.

Ví dụ này cho thấy hai giải pháp có cùng bậc không gian cực đại nhưng khác nhau rất lớn về tổng lượng cấp phát và thời gian sao chép.

## 5. Đệ quy: độ sâu ngăn xếp khác với tổng số lời gọi

Với thuật toán đệ quy, bộ nhớ ngăn xếp thường được phân tích theo số khung lời gọi đang hoạt động đồng thời.

Giả sử mỗi khung lời gọi có kích thước \(O(1)\) và độ sâu đệ quy lớn nhất là h. Không gian ngăn xếp cực đại là:

\[
S_{\mathrm{stack,peak}}(n)=O(h)
\]

Nhưng tổng số lời gọi hàm trong cả lần chạy có thể lớn hơn nhiều so với h. Nếu mỗi lời gọi tạo một khung rồi trả về, các khung cũ được dùng lại theo thời gian; chúng không nhất thiết tồn tại đồng thời.

Ví dụ, duyệt một cây có n nút bằng đệ quy:

- Tổng số lời gọi có thể là \(\Theta(n)\), nếu mỗi nút được thăm một lần.
- Độ sâu ngăn xếp cực đại là \(O(h)\), với h là chiều cao cây.
- Nếu cây cân bằng, h có thể là \(O(\log n)\).
- Nếu cây lệch thành một đường, h có thể là \(O(n)\).

Vì vậy, tổng số khung lời gọi được tạo trong cả quá trình có thể là \(\Theta(n)\), trong khi số khung sống đồng thời chỉ là \(O(\log n)\) với cây cân bằng.

Cần phân biệt tổng số lời gọi với độ sâu đệ quy. Đếm tất cả lời gọi rồi coi đó là bộ nhớ ngăn xếp cực đại sẽ phóng đại không gian cần có đồng thời.

### 5.1. Khi các lời gọi giữ dữ liệu riêng

Nếu mỗi khung lời gọi giữ một mảng tạm kích thước phụ thuộc độ sâu hoặc kích thước bài toán con, không gian cực đại phải cộng các vùng còn sống ở mọi khung đang hoạt động.

Ví dụ, một thuật toán đệ quy chia đôi mảng và mỗi lời gọi tạo một mảng tạm có kích thước bằng bài toán con. Trên một nhánh đệ quy, các vùng tạm của lời gọi cha có thể vẫn còn sống khi lời gọi con chạy. Khi đó, không gian cực đại có thể là tổng theo các mức:

\[
n+\frac n2+\frac n4+\cdots=O(n)
\]

Không thể chỉ nhìn độ sâu \(O(\log n)\) rồi kết luận bộ nhớ là \(O(\log n)\); phải xét kích thước dữ liệu mà mỗi khung giữ.

## 6. Bộ thu gom rác và vùng nhớ đã hết sử dụng

Trong ngôn ngữ có bộ thu gom rác (garbage collector, GC), chương trình thường không giải phóng đối tượng ngay bằng một lời gọi tương ứng với free. Một đối tượng có thể không còn được chương trình tham chiếu nhưng vẫn chiếm chỗ trong heap cho đến khi GC chạy.

Do đó, cần phân biệt:

1. **Đối tượng còn sống về mặt logic:** vẫn có thể được chương trình truy cập thông qua các tham chiếu còn tồn tại.
2. **Đối tượng không còn được tham chiếu:** có thể được thu gom, nhưng chưa chắc đã được thu gom ngay.
3. **Bộ nhớ heap đã cấp cho runtime:** vùng mà bộ quản lý bộ nhớ giữ để phục vụ cấp phát, có thể chưa trả về hệ điều hành.
4. **Bộ nhớ cư trú của tiến trình:** các trang bộ nhớ hiện có trong RAM theo cách đo của hệ điều hành.

Nếu một vòng lặp tạo hàng triệu đối tượng tạm rồi bỏ tham chiếu, lượng bộ nhớ logic còn sống tại một thời điểm có thể nhỏ. Tuy nhiên, trước khi GC chạy, heap có thể chứa nhiều đối tượng rác chưa được thu gom. Runtime cũng có thể giữ vùng heap đã mở rộng để dùng lại cho các lần cấp phát sau.

Vì vậy, số đo heap hoặc RSS tại một thời điểm không nhất thiết bằng tổng lượng cấp phát tích lũy, và cũng không nhất thiết bằng tổng kích thước các đối tượng còn được chương trình tham chiếu.

### 6.1. Cấp phát nhanh có thể gây áp lực GC

Giả sử một dịch vụ tạo nhiều đối tượng nhỏ trong mỗi yêu cầu rồi bỏ chúng ngay sau khi xử lý. Peak live space có thể thấp nếu các đối tượng có thời gian sống ngắn. Nhưng tốc độ cấp phát có thể cao:

\[
R_{\mathrm{alloc}}=\frac{A_{\mathrm{total}}}{\Delta t}
\]

Trong đó \(\Delta t\) là khoảng thời gian chạy. Nếu tốc độ này lớn, GC có thể phải chạy thường xuyên hơn, làm tăng CPU dành cho thu gom và có thể tạo ra các khoảng dừng.

Một ứng dụng vì thế có thể không hết RAM nhưng vẫn chậm do allocation churn: tạo và bỏ quá nhiều đối tượng tạm. Tối ưu tái sử dụng bộ đệm hoặc giảm số đối tượng trung gian có thể cải thiện hiệu năng dù không làm thay đổi bậc không gian cực đại.

### 6.2. Tham chiếu còn giữ có thể làm tăng peak

Nếu một cấu trúc vô tình giữ tham chiếu đến các đối tượng không còn cần thiết, GC không thể thu gom chúng. Khi đó, số đối tượng còn sống tăng và peak live space có thể lớn hơn dự kiến.

Ví dụ, một cache không giới hạn kích thước có thể giữ lại mọi kết quả từng tính. Dù mỗi yêu cầu chỉ cần một kết quả tạm, cache làm cho các kết quả tích lũy vẫn còn được tham chiếu. Tổng dung lượng đang sống có thể tăng theo số yêu cầu.

Cần phân biệt tạo nhiều đối tượng tạm (allocation churn) với giữ lại quá nhiều đối tượng (retention). Hai vấn đề có cách xử lý khác nhau.

## 7. Bộ cấp phát và RSS: vì sao giải phóng chưa chắc làm RAM giảm ngay?

Trong chương trình dùng cấp phát động, gọi free hoặc bỏ tham chiếu không nhất thiết làm RSS giảm ngay.

Bộ cấp phát có thể giữ lại các khối đã giải phóng để tái sử dụng, giảm chi phí xin thêm bộ nhớ từ hệ điều hành. Nó cũng có thể quản lý các vùng theo lớp kích thước, căn chỉnh hoặc phân trang. Một số vùng không thể trả lại hệ điều hành ngay do còn các khối đang sử dụng hoặc do cách tổ chức heap.

Do đó, cần phân biệt ít nhất ba đại lượng:

- Byte đang được ứng dụng giữ và cần dùng.
- Byte mà bộ cấp phát hoặc runtime đang quản lý.
- Byte cư trú trong RAM theo số đo của tiến trình.

RSS có thể cao hơn peak live payload do metadata, vùng trống trong heap, phân mảnh, thư viện và các vùng ánh xạ khác. RSS cũng có thể thay đổi theo hoạt động của hệ điều hành và chính sách cấp phát.

Khi báo cáo bộ nhớ, nên nói rõ số đo là tổng dung lượng yêu cầu từ các hàm cấp phát, dung lượng đối tượng đang sống, dung lượng heap đã dùng hoặc đã cam kết, RSS hay working set của tiến trình, hoặc bộ nhớ phụ cực đại theo phân tích thuật toán.

Không nên dùng một con số RSS để khẳng định trực tiếp độ phức tạp không gian của thuật toán mà không giải thích các thành phần còn lại.

## 8. Bộ nhớ đầu vào, bộ nhớ phụ và bộ nhớ đầu ra

Trong phân tích thuật toán, cần thống nhất có tính bộ nhớ đầu vào và đầu ra hay không.

- **Bộ nhớ đầu vào:** vùng chứa dữ liệu mà thuật toán nhận.
- **Bộ nhớ phụ:** vùng bổ sung mà thuật toán cần trong khi xử lý, không tính đầu vào theo một quy ước thường dùng.
- **Bộ nhớ đầu ra:** vùng chứa kết quả được tạo ra.

Ví dụ, thuật toán sắp xếp tại chỗ có thể dùng \(O(1)\) bộ nhớ phụ, nhưng nếu đầu vào chiếm n phần tử thì tổng bộ nhớ của tiến trình vẫn ít nhất là \(O(n)\). Một thuật toán tạo danh sách kết quả gồm n phần tử cần \(O(n)\) bộ nhớ đầu ra nếu phải giữ toàn bộ kết quả.

Khi so sánh hai thuật toán, hãy dùng cùng một quy ước. Nếu một thuật toán được báo cáo không tính đầu vào còn thuật toán kia tính cả đầu vào, các con số không thể so sánh trực tiếp.

### 8.1. Bộ đệm tái sử dụng và xử lý streaming

Một chương trình có thể xử lý dữ liệu từng khối thay vì nạp toàn bộ dữ liệu vào bộ nhớ.

Giả sử có N bản ghi, mỗi khối chứa tối đa B bản ghi. Nếu chỉ giữ một khối đầu vào và một khối đầu ra, bộ nhớ phụ có thể là \(O(B)\) hoặc \(O(BL)\) nếu mỗi bản ghi có kích thước tối đa L.

Tổng số byte đọc và xử lý vẫn tỷ lệ với tổng kích thước dữ liệu, nhưng peak live space không cần tăng theo N.

Streaming là một cách thiết kế để giảm bộ nhớ đồng thời. Tuy nhiên, nếu chương trình giữ lại mọi kết quả hoặc mọi bản ghi đã xử lý, bộ nhớ cực đại vẫn có thể tăng theo N.

### 8.2. Đầu ra không thể luôn được loại khỏi mô hình

Nếu yêu cầu bài toán là trả về toàn bộ n phần tử, thuật toán phải giữ hoặc ghi chúng ở đâu đó. Nếu kết quả có thể được phát dần tới một luồng đầu ra, bộ nhớ có thể giảm, nhưng mô hình bài toán và giao diện trả kết quả đã thay đổi.

Khi báo cáo không gian phụ, hãy ghi rõ kết quả được giữ trong RAM, ghi ra đĩa hay truyền từng phần.

## 9. Bộ nhớ trong thuật toán song song

Trong chương trình song song, mỗi luồng hoặc tác vụ có thể có bộ đệm, ngăn xếp và dữ liệu tạm riêng.

Nếu có P tác vụ chạy đồng thời, mỗi tác vụ giữ một vùng tạm kích thước B, tổng bộ nhớ đồng thời có thể là:

\[
S_{\mathrm{peak}}=O(PB)
\]

Nếu các tác vụ được chạy tuần tự, cùng một bộ đệm có thể được tái sử dụng và peak chỉ là \(O(B)\).

Tổng lượng cấp phát tích lũy cũng cần xét số tác vụ và số lần thực thi. Một chương trình có thể giữ peak thấp bằng cách giới hạn số tác vụ đồng thời, nhưng tổng lượng cấp phát qua toàn bộ công việc vẫn lớn.

### 9.1. Giới hạn đồng thời là một tham số

Nếu P tăng theo kích thước đầu vào, không thể xem P là hằng số. Ví dụ, một tác vụ cho mỗi phần tử có thể tạo ra n tác vụ đồng thời nếu hệ thống không giới hạn concurrency. Mỗi tác vụ giữ một bộ đệm B byte thì peak có thể là \(O(nB)\).

Một bộ lập lịch giới hạn tối đa p tác vụ hoạt động cùng lúc có thể giữ peak ở \(O(pB)\), cộng phần dữ liệu chung. Đây là lý do giới hạn số worker hoặc kích thước batch thường quan trọng với hệ thống xử lý dữ liệu lớn.

### 9.2. Chia sẻ dữ liệu và sao chép dữ liệu

Nếu các tác vụ cùng tham chiếu một vùng dữ liệu bất biến, không gian không nhất thiết nhân P lần. Nếu mỗi tác vụ sao chép toàn bộ dữ liệu đầu vào, bộ nhớ có thể tăng theo P.

Cần phân biệt dữ liệu được chia sẻ với bản sao độc lập. Số luồng không tự quyết định bộ nhớ; cách tổ chức dữ liệu và vòng đời của từng bản sao mới quyết định.

## 10. Tổng lượng cấp phát liên quan đến hiệu năng như thế nào?

Tổng lượng cấp phát tích lũy không phải là độ phức tạp không gian cực đại, nhưng có thể ảnh hưởng nhiều tài nguyên khác.

### 10.1. Chi phí gọi bộ cấp phát

Mỗi lần cấp phát có thể cần tìm khối phù hợp, cập nhật metadata, căn chỉnh địa chỉ hoặc đồng bộ cấu trúc nội bộ. Nhiều yêu cầu nhỏ có thể tạo overhead đáng kể dù tổng dung lượng đang sống thấp.

### 10.2. Khởi tạo và sao chép

Một vùng nhớ mới có thể cần được khởi tạo hoặc ghi dữ liệu. Nếu chương trình cấp phát mảng lớn rồi sao chép nội dung nhiều lần, tổng byte cấp phát và tổng byte sao chép đều có thể lớn.

### 10.3. Áp lực bộ nhớ đệm

Tạo nhiều đối tượng trung gian có thể làm tăng lượng dữ liệu đi qua cache, gây thêm truy cập bộ nhớ và làm giảm tính cục bộ. Một giải pháp tái sử dụng vùng nhớ có thể giảm allocation churn và cải thiện locality.

### 10.4. Thu gom rác và phân mảnh

Trong runtime có GC, tổng lượng cấp phát lớn có thể làm GC chạy thường xuyên. Trong hệ thống cấp phát thủ công, nhiều kích thước và vòng đời khác nhau có thể tạo phân mảnh, khiến bộ cấp phát khó tìm vùng phù hợp dù tổng dung lượng trống còn đáng kể.

### 10.5. Tốc độ cấp phát

Hai chương trình có cùng tổng lượng cấp phát nhưng phân bố khác nhau theo thời gian có thể tạo áp lực khác nhau. Cấp phát dồn dập trong một khoảng ngắn có thể làm tăng đỉnh heap hoặc tần suất GC. Vì vậy, khi cần đánh giá sâu, hãy đo cả tổng byte, số lần cấp phát, tốc độ cấp phát và peak live space.

## 11. Cách đo hai đại lượng trong thực nghiệm

Để đo đúng, cần chọn công cụ có thể phân biệt cấp phát, giải phóng, đối tượng còn sống và bộ nhớ tiến trình.

Một quy trình thực nghiệm có thể gồm:

1. Ghi nhận kích thước đầu vào n và các tham số khác như độ dài bản ghi, số luồng hoặc số truy vấn.
2. Đo tổng số lần cấp phát và tổng byte được yêu cầu cấp phát trong một lần chạy.
3. Đo lượng bộ nhớ đang sống hoặc heap đang sử dụng theo thời gian.
4. Ghi lại peak live space hoặc peak heap.
5. Đo RSS/working set riêng nếu cần biết áp lực lên hệ điều hành.
6. Lặp lại với nhiều kích thước đầu vào và cùng một workload được xác định.
7. So sánh dự đoán tiệm cận với số liệu, đồng thời ghi rõ môi trường và công cụ đo.

### 11.1. Bảng kết quả mẫu

Bảng dưới đây là mẫu ghi nhận, không phải số đo thực nghiệm:

| n | Số lần cấp phát | Tổng byte cấp phát | Peak live space | RSS cực đại |
|---:|---:|---:|---:|---:|
| 1.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 10.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| 100.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Nếu peak live space tăng gần tuyến tính nhưng tổng byte cấp phát tăng gần bậc hai, có thể chương trình đang tạo nhiều vùng tạm rồi giải phóng. Nếu RSS không giảm sau khi các vùng tạm được giải phóng, bộ cấp phát hoặc runtime có thể đang giữ heap để tái sử dụng.

### 11.2. Đo theo từng giai đoạn

Với chương trình có tiền xử lý, xử lý chính và xuất kết quả, nên đo riêng:

- Bộ nhớ sau khi nạp đầu vào.
- Peak trong lúc xây dựng chỉ mục hoặc cấu trúc.
- Peak trong lúc xử lý truy vấn.
- Tổng byte cấp phát trong từng giai đoạn.
- Bộ nhớ còn lại sau khi hoàn thành.
- Bộ nhớ tiến trình sau khi giải phóng hoặc thu gom.

Cách đo theo giai đoạn giúp xác định phần nào gây peak và phần nào tạo nhiều allocation churn.

### 11.3. Cẩn thận với cách đo làm thay đổi chương trình

Profiler có thể thêm metadata, làm chậm chương trình hoặc thay đổi thời điểm GC. Ghi log mỗi lần cấp phát cũng có thể tạo thêm cấp phát và làm sai số đo.

Nên dùng công cụ phù hợp, đo nhiều lần, so sánh có và không có profiler khi cần, và ghi rõ cách thu thập số liệu. Kết quả thực nghiệm là bằng chứng về workload đã chạy; nó không thay thế chứng minh độ phức tạp cho mọi đầu vào.

## 12. Cách trình bày kết luận không gian

Một kết luận bộ nhớ nên nêu rõ đại lượng đang đo.

Ví dụ với chương trình cấp phát rồi giải phóng bộ đệm kích thước i trong lượt i:

- Peak live space của bộ đệm: \(\Theta(n)\).
- Tổng lượng cấp phát của các bộ đệm: \(\Theta(n^2)\).
- Số lần cấp phát: \(\Theta(n)\).
- Tổng chi phí sao chép: nếu sao chép i phần tử ở lượt i thì là \(\Theta(n^2)\).

Một cách viết đầy đủ:

> Với n lượt, mỗi lượt cấp phát một bộ đệm i phần tử rồi giải phóng trước lượt tiếp theo, không gian cực đại đang dùng là \(\Theta(n)\) phần tử. Tổng dung lượng được yêu cầu cấp phát qua cả lần chạy là \(\Theta(n^2)\) phần tử. Kết luận giả định bộ đệm cũ đã hết thời gian sống trước lần cấp phát tiếp theo và không tính metadata của bộ cấp phát.

Cách viết này tránh để người đọc hiểu nhầm \(\Theta(n^2)\) là lượng RAM phải có đồng thời.

### 12.1. Chọn ký hiệu phù hợp

Có thể dùng các ký hiệu riêng:

\[
S_{\mathrm{peak}}(n)
\]

cho không gian cực đại đang dùng, và:

\[
A_{\mathrm{total}}(n)
\]

cho tổng byte cấp phát tích lũy.

Nếu cần, có thể thêm:

\[
N_{\mathrm{alloc}}(n)
\]

cho số lần yêu cầu cấp phát.

Không nên viết chung \(S(n)\) nếu bài toán cần phân biệt các đại lượng này. Nếu dùng thuật ngữ “độ phức tạp không gian”, hãy nói rõ đang tính bộ nhớ phụ cực đại, tổng bộ nhớ cực đại hay một số đo khác.

## 13. Những lỗi thường gặp

**Cộng tất cả vùng nhớ từng được cấp phát để tính peak.** Cách đó tính tổng lượng cấp phát tích lũy. Các vùng đã được giải phóng không còn chiếm không gian logic đang sống cùng lúc.

**Chỉ nhìn peak rồi bỏ qua allocation churn.** Một chương trình có peak thấp vẫn có thể tạo hàng triệu đối tượng tạm, gây overhead cấp phát và GC.

**Cho rằng free luôn làm RSS giảm ngay.** Bộ cấp phát có thể giữ vùng trống để tái sử dụng; runtime và hệ điều hành quản lý bộ nhớ ở các lớp khác nhau.

**Nhầm tổng số lời gọi đệ quy với độ sâu ngăn xếp.** Peak stack phụ thuộc số khung hoạt động đồng thời, còn tổng số lời gọi là số khung được tạo trong suốt quá trình.

**Coi mỗi lần cấp phát có chi phí hằng số trong mọi môi trường.** Chi phí cấp phát phụ thuộc bộ cấp phát, đồng bộ, kích thước khối, GC và trạng thái heap. Mô hình thuật toán có thể dùng chi phí hằng số để đếm, nhưng benchmark cần kiểm tra overhead thực tế.

**Bỏ qua vùng nhớ cũ và mới cùng tồn tại khi mở rộng mảng.** Trong lúc sao chép, cả hai có thể còn sống. Peak cần tính cả hai, dù sau đó vùng cũ được giải phóng.

**Coi dữ liệu được chia sẻ là bản sao riêng.** Nhiều luồng cùng tham chiếu một vùng bất biến không nhất thiết nhân dung lượng theo số luồng. Ngược lại, sao chép riêng cho mỗi luồng có thể làm peak tăng theo concurrency.

**Không nói rõ có tính đầu vào và đầu ra hay không.** Bộ nhớ phụ \(O(1)\) không có nghĩa toàn bộ tiến trình chỉ dùng \(O(1)\) byte nếu đầu vào hoặc đầu ra có kích thước n.

**Dùng RSS làm đại diện duy nhất cho độ phức tạp không gian.** RSS bao gồm nhiều thành phần ngoài payload logic đang sống và phụ thuộc runtime, allocator, thư viện và hệ điều hành.

## 14. Quy trình phân tích bộ nhớ cho một thuật toán

Khi phân tích một thuật toán có cấp phát động, hãy làm theo các bước:

1. **Liệt kê vùng nhớ:** đầu vào, đầu ra, cấu trúc phụ, bộ đệm, đối tượng tạm và ngăn xếp lời gọi.
2. **Xác định thời gian sống:** vùng nào tồn tại đồng thời, vùng nào được giải phóng trước lần cấp phát tiếp theo?
3. **Tính peak live space:** cộng kích thước các vùng còn sống tại từng giai đoạn và lấy giá trị lớn nhất.
4. **Tính tổng lượng cấp phát:** cộng kích thước mọi yêu cầu cấp phát trong suốt lần chạy.
5. **Đếm số yêu cầu:** xác định số lần gọi allocator hoặc tạo đối tượng.
6. **Tính chi phí thao tác:** nếu có sao chép, khởi tạo hoặc giải phóng, hãy cộng cả công việc đó vào thời gian.
7. **Xét runtime:** nếu có GC, phân biệt đối tượng còn sống, đối tượng chờ thu gom và heap đã được runtime giữ.
8. **Xét concurrency:** cộng các vùng nhớ của tác vụ thực sự chạy đồng thời; phân biệt dữ liệu chia sẻ với dữ liệu sao chép.
9. **Chọn số đo thực nghiệm:** peak heap, tổng allocation, allocation count, RSS hoặc working set tùy câu hỏi.
10. **Ghi rõ giả định:** nêu quy ước tính đầu vào/đầu ra, kích thước phần tử, allocator và vòng đời dữ liệu.

Một bảng phân rã đơn giản:

| Thành phần | Peak cần xét | Tổng cấp phát cần xét |
|---|---|---|
| Đầu vào được nạp một lần | Kích thước đầu vào còn sống | Lần cấp phát ban đầu |
| Bộ đệm tạm tái sử dụng | Kích thước bộ đệm | Thường chỉ một lần cấp phát |
| Đối tượng tạm tạo mỗi lượt | Số đối tượng tạm đồng thời | Tổng kích thước qua mọi lượt |
| Kết quả được giữ lại | Toàn bộ kết quả còn sống | Tổng kích thước kết quả đã tạo |
| Ngăn xếp đệ quy | Tổng kích thước khung đang hoạt động | Số khung được tạo qua các lời gọi |
| Bộ nhớ mỗi worker | Số worker đồng thời | Tổng cấp phát của tất cả worker |

## 15. Bài tập tự kiểm tra

**Bài 1.** Một chương trình lặp n lần. Mỗi lượt cấp phát một mảng n phần tử, sử dụng rồi giải phóng trước lượt tiếp theo. Hãy xác định peak live space và tổng lượng cấp phát nếu mỗi phần tử chiếm w byte.

**Bài 2.** Một chương trình cũng cấp phát mảng n phần tử ở mỗi lượt nhưng giữ tất cả mảng trong danh sách đến khi kết thúc. Peak live space và tổng lượng cấp phát thay đổi thế nào?

**Bài 3.** Một mảng động tăng dung lượng đúng một phần tử sau mỗi lần append. Vì sao tổng dung lượng các mảng đã cấp phát là \(\Theta(n^2)\), dù peak khi sao chép chỉ là \(O(n)\)?

**Bài 4.** Nếu mảng động tăng dung lượng gấp đôi, hãy giải thích vì sao tổng dung lượng các vùng mảng được cấp phát là \(O(n)\).

**Bài 5.** Một thuật toán đệ quy trên cây có n nút và chiều cao h, mỗi nút được gọi đúng một lần. Tổng số lời gọi là bao nhiêu và peak stack phụ thuộc đại lượng nào?

**Bài 6.** Một dịch vụ tạo 1 KB đối tượng tạm cho mỗi yêu cầu, xử lý xong rồi bỏ tham chiếu. Sau q yêu cầu, hãy phân biệt tổng lượng cấp phát với peak live space nếu mỗi lần chỉ xử lý một yêu cầu.

**Bài 7.** Vì sao RSS có thể vẫn cao sau khi chương trình giải phóng nhiều đối tượng?

**Bài 8.** Có P worker đồng thời, mỗi worker giữ một bộ đệm B byte. Nếu các bộ đệm độc lập, peak của phần bộ đệm có bậc nào? Nếu tất cả worker dùng chung một bộ đệm bất biến thì sao?

### Gợi ý đáp án

1. Mỗi lượt có một mảng kích thước wn byte và không chồng lấn với lượt sau. Peak là \(\Theta(wn)=\Theta(n)\) byte; tổng lượng cấp phát là \(n\cdot wn=\Theta(n^2)\) byte.
2. Tất cả n mảng cùng còn sống ở cuối. Peak và tổng lượng cấp phát đều là \(n\cdot wn=\Theta(n^2)\) byte.
3. Các lần cấp phát có kích thước w, 2w, ..., nw byte. Tổng là \(w(1+2+\cdots+n)=\Theta(n^2)\). Trong lúc sao chép chỉ có mảng cũ và mới cùng sống, tổng kích thước của chúng là \(O(n)\).
4. Dung lượng cấp phát là các lũy thừa của hai. Tổng cấp số nhân \(1+2+4+\cdots+C\) nhỏ hơn \(2C\), và C nhỏ hơn \(2n\), nên tổng là \(O(n)\).
5. Có n lời gọi nếu mỗi nút được gọi đúng một lần. Peak stack phụ thuộc chiều cao h, thường là \(O(h)\) nếu mỗi khung có kích thước hằng số.
6. Tổng lượng cấp phát là q KB. Nếu chỉ có một yêu cầu hoạt động tại một thời điểm và đối tượng được thu hồi trước yêu cầu sau, peak payload tạm là khoảng 1 KB, cộng phần bộ nhớ nền và metadata.
7. Allocator hoặc runtime có thể giữ các vùng đã giải phóng để tái sử dụng; RSS còn gồm metadata, heap trống, phân mảnh và các vùng khác của tiến trình. Giải phóng logic không bắt buộc trả trang RAM ngay cho hệ điều hành.
8. Nếu mỗi worker có bộ đệm độc lập, peak phần này là \(O(PB)\). Nếu tất cả dùng chung một bộ đệm bất biến và không cần bản sao, phần dữ liệu đó có thể chỉ là \(O(B)\), cộng bộ nhớ riêng của từng worker.

## Kết luận

Không gian cực đại đang dùng đo lượng bộ nhớ cần tồn tại đồng thời tại thời điểm cao nhất. Tổng lượng cấp phát tích lũy cộng kích thước mọi yêu cầu cấp phát trong suốt lần chạy, kể cả vùng tạm đã được giải phóng. Hai đại lượng có thể khác bậc tiệm cận: một chương trình có thể giữ peak ở \(\Theta(n)\) nhưng yêu cầu cấp phát tổng cộng \(\Theta(n^2)\) byte.

Khi phân tích bộ nhớ, hãy theo dõi vòng đời từng vùng, tính các vùng còn sống đồng thời, rồi cộng riêng tổng lượng cấp phát và số lần gọi bộ cấp phát. Với mảng động, đệ quy, GC và xử lý song song, cần xét cả vùng tạm, khung đang hoạt động, dữ liệu được giữ lại và số worker đồng thời. Ghi rõ đại lượng và giả định sẽ giúp kết luận về không gian phản ánh đúng hành vi của thuật toán và hệ thống.
