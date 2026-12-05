# Vì sao cùng một kết quả có thể đạt được với chi phí rất khác nhau

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích sự khác nhau giữa kết quả cần đạt được và cách thuật toán tạo ra kết quả đó.
- So sánh hai thuật toán cùng giải một bài toán bằng mô hình chi phí phù hợp.
- Phân tích ảnh hưởng của kích thước, cấu trúc đầu vào, điều kiện ban đầu và số lần truy vấn đến chi phí.
- Nhận biết các đánh đổi giữa thời gian, bộ nhớ và I/O.
- Phân biệt chi phí tốt nhất, xấu nhất, trung bình, chi phí khấu hao và chi phí của thuật toán ngẫu nhiên.
- Lựa chọn cách giải dựa trên yêu cầu đúng đắn, quy mô dữ liệu và giới hạn tài nguyên.

## 1. Kết quả giống nhau không có nghĩa cách thực hiện giống nhau

Một bài toán thường được mô tả bằng **đặc tả**: đầu vào được phép là gì, kết quả đầu ra phải thỏa điều kiện nào và những ràng buộc nào cần được giữ. Đặc tả cho biết thế nào là một lời giải đúng. Nó không bắt buộc thuật toán phải thực hiện theo một trình tự duy nhất.

Ví dụ, với một dãy số, yêu cầu tìm giá trị lớn nhất chỉ đòi hỏi trả về phần tử có giá trị lớn nhất trong dãy. Ta có thể duyệt dãy một lần để giữ lại giá trị lớn nhất đã gặp. Ta cũng có thể sắp xếp toàn bộ dãy rồi lấy phần tử cuối. Nếu cả hai cách xử lý đúng cùng một miền đầu vào và trả về cùng kết quả theo đặc tả, chúng đều là lời giải đúng. Tuy nhiên, cách thứ hai thực hiện thêm rất nhiều công việc không cần thiết nếu mục tiêu chỉ là tìm cực đại.

Cần phân biệt ba khái niệm:

- **Bài toán** xác định điều cần tính hoặc quyết định.
- **Thuật toán** mô tả một quy trình hữu hạn để giải bài toán.
- **Chi phí** đo lượng tài nguyên thuật toán sử dụng khi chạy quy trình đó.

Nhiều thuật toán có thể giải cùng một bài toán. Ngay cả khi dùng cùng một thuật toán, các đầu vào khác nhau cũng có thể dẫn đến số bước thực hiện khác nhau. Vì vậy, để đánh giá một lời giải, ta cần xét cả cách giải và loại đầu vào mà lời giải sẽ xử lý.

Phân tích thuật toán nghiên cứu tính đúng đắn và chi phí theo quy mô đầu vào. Nó giúp trả lời các câu hỏi như: thuật toán có luôn trả về kết quả đúng không, thời gian tăng nhanh đến đâu khi dữ liệu lớn lên, cần bao nhiêu bộ nhớ, và có giới hạn nào mà mọi thuật toán cho bài toán đó đều phải chịu?

## 2. Cùng tìm giá trị lớn nhất, hai lượng công việc khác nhau

Xét bài toán: cho một dãy gồm \(n\) số, hãy trả về giá trị lớn nhất. Giả sử \(n \geq 1\).

### Cách 1: duyệt một lần

Ta giữ một biến **maxValue**, ban đầu bằng phần tử đầu tiên. Mỗi phần tử tiếp theo được so sánh với giá trị đang giữ; nếu lớn hơn, ta cập nhật biến.

~~~text
MAX-ONE-PASS(A):
    maxValue = A[0]
    for i = 1 to length(A) - 1:
        if A[i] > maxValue:
            maxValue = A[i]
    return maxValue
~~~

Thuật toán thực hiện đúng \(n-1\) phép so sánh giữa các phần tử. Mỗi phần tử được xét một lần, nên thời gian là \(\Theta(n)\). Nếu chỉ tính bộ nhớ phụ, thuật toán dùng một số biến cố định, tức \(\Theta(1)\).

### Cách 2: sắp xếp rồi lấy phần tử cuối

Ta sắp xếp dãy theo thứ tự tăng dần, sau đó trả về phần tử cuối.

~~~text
MAX-BY-SORT(A):
    sort A in ascending order
    return A[length(A) - 1]
~~~

Với một thuật toán sắp xếp so sánh hiệu quả thông dụng, thời gian thường là \(\Theta(n \log n)\). Thuật toán đã giải một bài toán lớn hơn yêu cầu: nó xác định thứ tự tương đối của mọi cặp phần tử cần thiết cho việc sắp xếp, trong khi bài toán cực đại chỉ cần xác định một phần tử không nhỏ hơn phần tử nào khác.

| Tiêu chí | Duyệt một lần | Sắp xếp rồi lấy cuối |
|---|---:|---:|
| Kết quả | Giá trị lớn nhất | Giá trị lớn nhất |
| Thời gian điển hình | \(\Theta(n)\) | \(\Theta(n \log n)\) |
| Bộ nhớ phụ | \(\Theta(1)\) nếu cập nhật tại chỗ bằng biến | Phụ thuộc thuật toán sắp xếp |
| Công việc cần thiết | So sánh để tìm cực đại | Sắp thứ tự toàn bộ dãy |

Với đầu vào lớn, chênh lệch giữa \(n\) và \(n \log n\) ngày càng rõ. Chẳng hạn, khi \(n\) tăng gấp đôi, số bước của cách duyệt một lần tăng xấp xỉ gấp đôi; số bước của cách sắp xếp tăng xấp xỉ hơn gấp đôi một chút, theo hệ số \(\frac{2n\log(2n)}{n\log n}\).

Trong mô hình so sánh, tìm cực đại cần ít nhất \(n-1\) phép so sánh: mỗi phần tử không phải cực đại phải thua ít nhất một phép so sánh để bị loại khỏi khả năng là cực đại. Do đó, thuật toán duyệt một lần đạt cận dưới tiệm cận tối ưu \(\Theta(n)\) cho mô hình này. Sắp xếp toàn bộ dãy để tìm một giá trị cực đại đã làm nhiều công việc hơn mức cần thiết.

Bài học quan trọng là: **hãy xác định chính xác đầu ra cần có trước khi chọn lượng công việc phải thực hiện**. Một thuật toán giải một bài toán tổng quát hơn có thể đúng, nhưng thường phải trả chi phí cao hơn.

## 3. Cấu trúc đầu vào có thể làm thay đổi chi phí

Kích thước \(n\) là một thước đo quan trọng, nhưng không phải lúc nào cũng mô tả hết đầu vào. Hai đầu vào cùng có \(n\) phần tử vẫn có thể làm thuật toán đi qua các nhánh khác nhau hoặc dừng ở những thời điểm khác nhau.

### Ví dụ: tìm kiếm tuyến tính

Giả sử ta tìm một giá trị trong mảng bằng cách kiểm tra từ trái sang phải và dừng ngay khi tìm thấy.

- Nếu giá trị nằm ở vị trí đầu tiên, chỉ cần một phép so sánh.
- Nếu giá trị nằm ở vị trí cuối, cần \(n\) phép so sánh.
- Nếu giá trị không xuất hiện, cũng cần \(n\) phép so sánh.

Với cùng kích thước \(n\), chi phí trên đầu vào cụ thể phụ thuộc vào vị trí xuất hiện hoặc việc giá trị có xuất hiện hay không. Trường hợp tốt nhất là \(\Theta(1)\), trường hợp xấu nhất là \(\Theta(n)\).

Nếu phần tử chắc chắn xuất hiện và vị trí của nó phân phối đều trên \(n\) vị trí, số phép so sánh trung bình là

\[
\frac{1}{n}\sum_{j=1}^{n}j
=\frac{n+1}{2}
=\Theta(n).
\]

Kết quả trung bình này phụ thuộc vào giả định phân phối đều và giả định phần tử luôn xuất hiện. Nếu dữ liệu có xác suất không chứa phần tử cần tìm, hoặc các vị trí không đồng xác suất, kỳ vọng sẽ khác.

### Ví dụ: sắp xếp chèn và số nghịch thế

Sắp xếp chèn (insertion sort) xử lý một dãy bằng cách lần lượt chèn từng phần tử vào phần đã được sắp xếp. Chi phí phụ thuộc vào mức độ lộn xộn của đầu vào.

Số nghịch thế của dãy \(A\) là

\[
\operatorname{Inv}(A)
=\left|\{(i,j)\mid i<j,\ A[i]>A[j]\}\right|.
\]

Một nghịch thế là một cặp phần tử đang đứng sai thứ tự tương đối. Với cách cài đặt sắp xếp chèn chuẩn, số lần dịch phần tử liên hệ trực tiếp với số nghịch thế; tổng thời gian có dạng

\[
T(A)=\Theta(n+\operatorname{Inv}(A)).
\]

- Dãy đã tăng dần không có nghịch thế, nên thời gian là \(\Theta(n)\).
- Dãy giảm dần có \(n(n-1)/2\) nghịch thế, nên thời gian là \(\Theta(n^2)\).
- Dãy gần tăng dần có ít nghịch thế, nên sắp xếp chèn có thể xử lý nhanh hơn nhiều so với cận xấu nhất.

Điều này giải thích vì sao cùng một thuật toán có thể rất phù hợp với dữ liệu gần được sắp xếp nhưng không phù hợp với dữ liệu đảo thứ tự hoàn toàn.

## 4. Điều kiện ban đầu và chi phí chuẩn bị dữ liệu

Một thuật toán nhanh thường dựa vào một điều kiện nào đó của đầu vào. Nếu điều kiện ấy chưa có sẵn, ta có thể phải trả chi phí để tạo ra nó.

### Tìm kiếm tuyến tính và tìm kiếm nhị phân

Tìm kiếm tuyến tính có thể xử lý một mảng chưa sắp xếp và cần tối đa \(\Theta(n)\) phép so sánh cho một truy vấn.

Tìm kiếm nhị phân (binary search) cần mảng đã được sắp xếp. Mỗi bước so sánh với phần tử ở giữa rồi loại bỏ khoảng một nửa phạm vi còn lại, vì vậy thời gian là \(\Theta(\log n)\).

Nếu mảng đã được sắp xếp từ trước, tìm kiếm nhị phân có lợi thế rõ ràng. Nhưng nếu dữ liệu ban đầu chưa có thứ tự và ta chỉ tìm một lần, cần tính cả thời gian sắp xếp:

\[
T_{\text{sort-and-search}}(n)
=\Theta(n\log n)+\Theta(\log n)
=\Theta(n\log n).
\]

Trong trường hợp chỉ có một truy vấn, duyệt tuyến tính \(\Theta(n)\) thường rẻ hơn việc sắp xếp rồi tìm kiếm.

### Nhiều truy vấn trên cùng một dữ liệu

Giả sử có \(q\) truy vấn tìm kiếm trên cùng một mảng chưa sắp xếp. Có hai chiến lược:

1. Mỗi truy vấn duyệt tuyến tính: tổng chi phí xấu nhất \(O(qn)\).
2. Sắp xếp một lần, sau đó dùng tìm kiếm nhị phân: tổng chi phí \(O(n\log n+q\log n)\), chưa kể chi phí cập nhật nếu dữ liệu thay đổi.

Khi số truy vấn đủ lớn, chi phí chuẩn bị dữ liệu được chia sẻ cho nhiều truy vấn và chiến lược thứ hai có thể tiết kiệm thời gian tổng thể. Với các hệ số ẩn và giả định mô hình đơn giản, điểm hòa vốn thường ở quy mô số truy vấn cỡ \(\log n\); trong ứng dụng thực tế cần đo hoặc tính thêm chi phí xây dựng cấu trúc, bộ nhớ và cập nhật.

Đây là một ví dụ về **tiền xử lý**: trả chi phí một lần để làm cho các thao tác sau rẻ hơn. Khi đánh giá thuật toán trong hệ thống thực, phải tính tổng vòng đời sử dụng dữ liệu thay vì chỉ so sánh thời gian của một thao tác riêng lẻ.

## 5. Cùng kết quả nhưng thuật toán có thể lặp lại công việc khác nhau

Một ví dụ điển hình là tính số Fibonacci thứ \(n\), với

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad (n\geq 2).
\]

### Đệ quy trực tiếp

~~~text
FIB-RECURSIVE(n):
    if n <= 1:
        return n
    return FIB-RECURSIVE(n - 1)
         + FIB-RECURSIVE(n - 2)
~~~

Cách này thể hiện trực tiếp định nghĩa toán học, nhưng nhiều lời gọi tính lại cùng một giá trị. Chẳng hạn, để tính \(F(5)\), cả nhánh tính \(F(4)\) và nhánh tính \(F(3)\) đều cần tính \(F(3)\) hoặc các giá trị nhỏ hơn đã xuất hiện ở nhánh khác.

Số lời gọi thỏa mãn một hệ thức truy hồi tăng theo hàm mũ, với thời gian \(\Theta(\varphi^n)\) trong đó \(\varphi=(1+\sqrt{5})/2\). Độ sâu ngăn xếp là \(O(n)\).

### Quy hoạch động có ghi nhớ

Ta lưu kết quả của mỗi giá trị đã tính. Khi một giá trị được yêu cầu lần nữa, ta trả về kết quả đã lưu.

~~~text
FIB-MEMO(n):
    tạo bảng memo
    nếu n <= 1:
        return n
    nếu memo[n] đã có:
        return memo[n]
    memo[n] = FIB-MEMO(n - 1) + FIB-MEMO(n - 2)
    return memo[n]
~~~

Mỗi giá trị từ \(0\) đến \(n\) chỉ được tính một lần. Vì vậy, số phép cộng là \(O(n)\), thời gian trong mô hình phép toán số nguyên đơn vị là \(O(n)\), và bộ nhớ cho bảng cùng ngăn xếp là \(O(n)\).

### Cách lặp với bộ nhớ hằng

Ta chỉ cần giữ hai giá trị Fibonacci liền trước:

~~~text
FIB-ITERATIVE(n):
    if n <= 1:
        return n
    previous = 0
    current = 1
    for i = 2 to n:
        next = previous + current
        previous = current
        current = next
    return current
~~~

Cách lặp cũng cần \(O(n)\) phép cộng trong mô hình số nguyên đơn vị, nhưng chỉ dùng \(O(1)\) biến phụ. Cả ba cách đều trả về cùng \(F(n)\), song chênh lệch thời gian và bộ nhớ rất lớn.

**Lưu ý về mô hình số học:** phân tích \(O(n)\) phép cộng ở trên giả định mỗi phép cộng số nguyên có chi phí hằng số, như trong mô hình số nguyên máy có độ rộng cố định phù hợp. Số Fibonacci thứ \(n\) có \(\Theta(n)\) bit. Nếu tính chi phí theo bit với số nguyên độ dài tùy ý, mỗi phép cộng có thể tốn \(O(n)\) bit thao tác ở bước cuối; tổng chi phí của cách lặp đơn giản có thể là \(O(n^2)\) bit thao tác. Vì vậy, một kết quả phân tích cần nói rõ đơn vị chi phí.

Ví dụ Fibonacci cho thấy việc tránh tính lặp lại có thể cải thiện thời gian từ hàm mũ xuống tuyến tính. Sau đó, thay bảng ghi nhớ bằng một số biến có thể giảm bộ nhớ phụ từ tuyến tính xuống hằng số mà vẫn giữ thời gian tuyến tính.

## 6. Chi phí là một véc-tơ tài nguyên, không chỉ là thời gian

Khi nói một thuật toán nhanh hơn, ta thường đang so sánh thời gian chạy. Nhưng một giải pháp còn tiêu thụ nhiều loại tài nguyên:

- **Thời gian:** số phép toán hoặc thời gian chạy.
- **Bộ nhớ:** lượng bộ nhớ phụ cần dùng, có thể đo theo số phần tử, số từ máy hoặc số bit.
- **I/O:** số lần đọc và ghi, số khối dữ liệu truyền giữa bộ nhớ chính và thiết bị lưu trữ.
- **Giao tiếp và đồng bộ:** chi phí trao đổi dữ liệu, chờ đợi và phối hợp trong thuật toán song song.

Ta có thể mô tả chi phí của thuật toán \(A\) trên đầu vào \(x\) bằng một bộ đại lượng:

\[
C_A(x)=\big(T_A(x),S_A(x),IO_A(x)\big),
\]

trong đó \(T\) là thời gian, \(S\) là bộ nhớ phụ và \(IO\) là chi phí vào/ra theo mô hình đã chọn.

Một thuật toán có thể nhanh hơn nhưng dùng nhiều bộ nhớ hơn. Ví dụ, bảng băm có thể giúp tra cứu nhanh với bộ nhớ bổ sung; một thuật toán sắp xếp tại chỗ có thể tiết kiệm bộ nhớ nhưng có thời gian khác với thuật toán dùng bộ đệm. Không có một lựa chọn tốt nhất cho mọi mục tiêu nếu các tài nguyên bị giới hạn khác nhau.

### Khi dữ liệu lớn hơn bộ nhớ chính

Nếu dữ liệu nằm trên đĩa hoặc thiết bị lưu trữ ngoài, số lần đọc/ghi khối có thể quan trọng hơn số phép toán CPU. Một thuật toán quét tuần tự dữ liệu có thể thực hiện nhiều phép so sánh nhưng tận dụng truy cập tuần tự hiệu quả. Một thuật toán nhảy đến nhiều vị trí rời rạc có thể dùng ít phép so sánh hơn nhưng gây nhiều lần đọc khối đắt đỏ.

Do đó, khi xử lý dữ liệu lớn, nên hỏi:

- Dữ liệu có vừa trong bộ nhớ chính không?
- Thuật toán đọc dữ liệu tuần tự hay truy cập ngẫu nhiên?
- Có thể sắp xếp hoặc gom nhóm để giảm số lần I/O không?
- Chi phí ghi kết quả trung gian có đáng kể không?

Mô hình RAM phù hợp để phân tích nhiều thuật toán trong bộ nhớ, nhưng không luôn mô tả tốt các chương trình bị giới hạn bởi I/O. Chọn đúng mô hình chi phí là bước thiết yếu trước khi kết luận thuật toán nào tốt hơn.

### Khi có thể dùng nhiều bộ xử lý

Thuật toán song song có thể rút ngắn thời gian bằng cách phân chia công việc. Tuy nhiên, thời gian chạy còn phụ thuộc số bộ xử lý, phần công việc có thể song song, độ dài đường găng, giao tiếp và đồng bộ.

Gọi \(W\) là tổng công việc và \(D\) là độ dài đường găng. Trên \(p\) bộ xử lý, thời gian song song \(T_p\) có các cận dưới cơ bản:

\[
T_p\geq \max\left(\frac{W}{p},D\right).
\]

Nếu phần lớn công việc không thể song song hóa, tăng số bộ xử lý không làm thời gian giảm tương ứng. Một thuật toán có tổng công việc lớn hơn đôi khi vẫn có thời gian chạy ngắn hơn nhờ khả năng song song tốt hơn, nhưng phải tính đến chi phí tạo tác vụ và trao đổi dữ liệu.

## 7. Loại bảo đảm quyết định ý nghĩa của con số chi phí

Một con số chi phí chỉ có ý nghĩa khi biết nó mô tả trường hợp nào.

Với \(I_n\) là tập đầu vào hợp lệ có kích thước \(n\), ta có thể định nghĩa:

- **Tốt nhất:** \(T_{\mathrm{best}}(n)=\min_{x\in I_n}T_A(x)\).
- **Xấu nhất:** \(T_{\mathrm{worst}}(n)=\max_{x\in I_n}T_A(x)\).
- **Trung bình:** \(T_{\mathrm{avg}}(n)=\mathbb{E}_{x\sim D_n}[T_A(x)]\), trong đó \(D_n\) là phân phối đầu vào đã xác định.

Với chi phí không âm và phân phối nằm trên \(I_n\),

\[
T_{\mathrm{best}}(n)
\leq T_{\mathrm{avg}}(n)
\leq T_{\mathrm{worst}}(n).
\]

Phân tích xấu nhất đưa ra giới hạn cho mọi đầu vào có cùng kích thước. Phân tích trung bình mô tả kỳ vọng dưới một phân phối cụ thể; không được nói “trung bình” mà bỏ qua giả định dữ liệu được chọn như thế nào.

Với thuật toán ngẫu nhiên, ngay cả khi giữ nguyên đầu vào \(x\), các lần chạy có thể khác nhau. Khi đó cần phân biệt kỳ vọng theo ngẫu nhiên của thuật toán trên đầu vào cố định, trường hợp xấu nhất theo đầu vào của thời gian kỳ vọng, và kỳ vọng theo cả phân phối dữ liệu lẫn ngẫu nhiên nội bộ.

Phân tích khấu hao cũng có ý nghĩa riêng. Nó giới hạn chi phí trung bình trên mỗi thao tác trong một chuỗi thao tác, mà không cần giả định các thao tác được chọn ngẫu nhiên. Không nên nhầm bảo đảm khấu hao với kỳ vọng xác suất.

## 8. Ký pháp tiệm cận giúp so sánh khi quy mô tăng

Khi kích thước đầu vào lớn, ta thường quan tâm tốc độ tăng của chi phí hơn là thời gian chính xác trên một máy cụ thể.

- \(O(g(n))\) biểu diễn cận trên tiệm cận.
- \(\Omega(g(n))\) biểu diễn cận dưới tiệm cận.
- \(\Theta(g(n))\) biểu diễn cận trên và cận dưới cùng bậc.

Ví dụ, nếu một thuật toán có thời gian \(\Theta(n)\), khi kích thước tăng gấp đôi, thời gian tăng theo tỷ lệ tuyến tính trong mô hình tiệm cận. Với thời gian \(\Theta(n^2)\), kích thước tăng gấp đôi làm chi phí tăng xấp xỉ bốn lần. Với \(\Theta(n\log n)\), mức tăng nằm giữa hai trường hợp này.

Ký pháp tiệm cận bỏ qua hằng số nhân và các số hạng bậc thấp. Do đó, nó không đảm bảo thuật toán có bậc tăng thấp hơn sẽ luôn nhanh hơn ở mọi kích thước nhỏ. Một thuật toán \(1000n\) có thể chậm hơn \(n^2\) khi \(n\) còn nhỏ; khi \(n\) đủ lớn, xu hướng tăng mới quyết định ưu thế.

Khi so sánh hai giải pháp, nên kết hợp:

1. Phân tích tiệm cận để hiểu hành vi khi dữ liệu tăng.
2. Phân tích hằng số và chi phí khởi tạo để hiểu kích thước thực tế.
3. Đo thực nghiệm trên dữ liệu đại diện để kiểm tra giả định mô hình.
4. Đánh giá bộ nhớ, I/O và các giới hạn vận hành khác.

## 9. Cận dưới cho biết có thể cải thiện đến đâu

Nếu một thuật toán đang tốn nhiều thời gian, ta có thể tìm cách giảm số bước. Nhưng một số bài toán có cận dưới vốn dĩ đã cao trong mô hình tính toán đang xét.

Cận dưới của bài toán là giới hạn chi phí mà mọi thuật toán giải bài toán đó đều phải chịu, dưới các giả định của mô hình. Chẳng hạn, tìm cực đại trong mô hình so sánh cần ít nhất \(n-1\) phép so sánh. Thuật toán duyệt một lần dùng \(n-1\) phép so sánh, nên đạt cận dưới này.

Với sắp xếp so sánh, có \(n!\) thứ tự có thể có của \(n\) phần tử phân biệt. Một cây quyết định nhị phân cần đủ lá để phân biệt các thứ tự đó, dẫn đến cận dưới \(\Omega(n\log n)\) phép so sánh. Một thuật toán sắp xếp so sánh có thời gian \(O(n\log n)\) vì thế là tối ưu tiệm cận trong mô hình so sánh.

Cận dưới phụ thuộc vào mô hình. Nếu khóa là số nguyên trong miền đủ nhỏ và thuật toán khai thác cấu trúc miền khóa, có thể có thuật toán sắp xếp không dựa trên so sánh với chi phí khác. Vì vậy, khi nói một bài toán có cận dưới nào, phải nêu mô hình và các giả định liên quan.

## 10. Cách chọn giữa nhiều thuật toán cùng cho kết quả

Khi có nhiều lời giải đúng, hãy đánh giá theo trình tự:

1. **Đặc tả và tính đúng đắn:** các lời giải có xử lý cùng miền đầu vào và đáp ứng đầy đủ yêu cầu không? Có bảo toàn thứ tự, xử lý trùng lặp và trường hợp biên đúng không?
2. **Kích thước đầu vào:** dữ liệu có bao nhiêu phần tử, bao nhiêu bit, bao nhiêu đỉnh/cạnh, hay có nhiều tham số cần giữ riêng?
3. **Cấu trúc dữ liệu:** dữ liệu đã được sắp xếp, có nhiều giá trị lặp, gần có thứ tự, thưa hay dày, nằm trong RAM hay trên đĩa?
4. **Số lần sử dụng:** thao tác chỉ chạy một lần hay được lặp lại trên cùng dữ liệu? Có thể tiền xử lý để giảm chi phí truy vấn không?
5. **Mô hình tài nguyên:** giới hạn nào quan trọng nhất — thời gian, bộ nhớ, I/O, năng lượng, giao tiếp hay độ trễ?
6. **Loại bảo đảm:** cần giới hạn xấu nhất cho mọi đầu vào, hiệu năng kỳ vọng theo dữ liệu thực tế, hay bảo đảm xác suất?
7. **Cận dưới:** có thể cải thiện bậc tăng hay thuật toán đã đạt giới hạn của bài toán trong mô hình đang dùng?
8. **Đo thực nghiệm:** kiểm tra trên dữ liệu đại diện, đo nhiều lần, ghi rõ môi trường và tránh kết luận từ một mẫu quá nhỏ.

Không nên tối ưu một con số riêng lẻ khi yêu cầu hệ thống còn nhiều ràng buộc. Một giải pháp có thời gian thấp nhất nhưng vượt giới hạn bộ nhớ vẫn không phải lời giải khả dụng. Ngược lại, một thuật toán dùng thêm bộ nhớ để giảm độ trễ có thể là lựa chọn tốt nếu bộ nhớ còn dư và truy vấn diễn ra thường xuyên.

## 11. Các lỗi thường gặp

- **Chỉ nhìn vào kết quả đầu ra.** Cùng kết quả không cho biết thuật toán đã thực hiện bao nhiêu công việc.
- **So sánh thuật toán mà bỏ qua điều kiện đầu vào.** Tìm kiếm nhị phân chỉ áp dụng trực tiếp khi dữ liệu đã có thứ tự phù hợp.
- **Bỏ qua chi phí tiền xử lý.** Một chỉ mục giúp truy vấn nhanh nhưng phải được xây dựng và cập nhật.
- **Chỉ đo thời gian, bỏ qua bộ nhớ và I/O.** Nút thắt tài nguyên có thể nằm ngoài CPU.
- **Đồng nhất chi phí trung bình với khấu hao.** Kỳ vọng xác suất cần phân phối; khấu hao xét chuỗi thao tác.
- **Coi ký pháp tiệm cận là thời gian chạy chính xác.** Hằng số, chi phí khởi tạo và phần cứng ảnh hưởng đến kích thước thực tế.
- **Tối ưu trước khi xác nhận tính đúng đắn.** Một thuật toán nhanh nhưng vi phạm đặc tả không giải quyết được bài toán.

## 12. Tự kiểm tra

### Câu 1

Hai thuật toán đều tìm giá trị lớn nhất trong mảng \(n\) phần tử. Một thuật toán duyệt một lần, thuật toán kia sắp xếp rồi lấy phần tử cuối. Vì sao thuật toán thứ nhất thường hiệu quả hơn?

**Đáp án:** Bài toán chỉ cần xác định phần tử lớn nhất. Duyệt một lần cần \(n-1\) phép so sánh và thời gian \(\Theta(n)\). Sắp xếp xác định thứ tự của toàn bộ dãy, thường cần \(\Theta(n\log n)\) phép so sánh trong mô hình sắp xếp so sánh.

### Câu 2

Tìm kiếm nhị phân có thời gian \(O(\log n)\). Vì sao chưa chắc nó là lựa chọn rẻ nhất khi chỉ có một truy vấn trên mảng chưa sắp xếp?

**Đáp án:** Tìm kiếm nhị phân yêu cầu dữ liệu đã sắp xếp. Nếu phải sắp xếp trước, tổng chi phí là \(O(n\log n)\), trong khi tìm kiếm tuyến tính trên mảng chưa sắp xếp chỉ cần \(O(n)\).

### Câu 3

Vì sao cách đệ quy trực tiếp tính Fibonacci có thể chậm hơn rất nhiều so với cách quy hoạch động dù cùng trả về \(F(n)\)?

**Đáp án:** Đệ quy trực tiếp tính lặp lại nhiều giá trị con. Quy hoạch động lưu kết quả để mỗi giá trị chỉ tính một lần, giảm số phép toán từ hàm mũ xuống tuyến tính trong mô hình phép cộng số nguyên đơn vị.

### Câu 4

Một thuật toán dùng nhiều bộ nhớ hơn nhưng giảm đáng kể thời gian truy vấn. Khi nào lựa chọn này hợp lý?

**Đáp án:** Khi bộ nhớ còn trong giới hạn, truy vấn đủ thường xuyên và tổng lợi ích về độ trễ lớn hơn chi phí xây dựng, lưu trữ và cập nhật cấu trúc bổ sung.

### Câu 5

Một benchmark cho thấy thuật toán A nhanh hơn thuật toán B trên một bộ dữ liệu. Có thể kết luận A luôn tốt hơn B không?

**Đáp án:** Không. Kết quả chỉ phản ánh dữ liệu, kích thước, phân phối, môi trường và phương pháp đo đã dùng. Cần phân tích độ phức tạp, kiểm tra các trường hợp khác và đo trên dữ liệu đại diện cho ứng dụng mục tiêu.

## Kết luận

Cùng một bài toán và cùng một kết quả đầu ra có thể được tạo ra bằng nhiều thuật toán với lượng công việc rất khác nhau. Khác biệt đến từ số bước cần thiết, cấu trúc đầu vào, điều kiện ban đầu, số lần truy vấn và cách thuật toán sử dụng thời gian, bộ nhớ, I/O hoặc khả năng song song. Phân tích thuật toán giúp mô tả những khác biệt đó bằng hàm chi phí, ký pháp tiệm cận, cận dưới và các loại bảo đảm phù hợp. Một lựa chọn tốt phải vừa đúng theo đặc tả, vừa phù hợp với quy mô dữ liệu và giới hạn tài nguyên của môi trường sử dụng.
