# Tính đúng bộ phận và tính đúng toàn phần

Một thuật toán chỉ có ích khi nó tạo ra kết quả đáp ứng yêu cầu của bài toán. Tuy nhiên, một chương trình có thể trả kết quả đúng trên một số đầu vào nhưng lại không bao giờ kết thúc trên những đầu vào khác. Vì vậy, khi chứng minh tính đúng đắn, cần trả lời hai câu hỏi riêng: **nếu thuật toán kết thúc thì kết quả có đúng không**, và **thuật toán có chắc chắn kết thúc trên mọi đầu vào hợp lệ không**.

Hai câu hỏi này tương ứng với tính đúng bộ phận và tính đúng toàn phần. Chúng là nền tảng để phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Một cận thời gian hữu hạn đòi hỏi thuật toán phải kết thúc trên miền đầu vào đang xét.

Sau bài học, người học có thể:

- Viết tiền điều kiện và hậu điều kiện cho một thuật toán.
- Diễn giải bộ ba Hoare và định nghĩa tính đúng bộ phận.
- Giải thích vì sao tính đúng bộ phận không bảo đảm thuật toán kết thúc.
- Chứng minh tính đúng toàn phần bằng cách kết hợp tính đúng bộ phận với chứng minh kết thúc.
- Dùng bất biến vòng lặp và hàm biến thiên để chứng minh một vòng lặp đúng và kết thúc.
- Phân biệt chứng minh tính đúng với phân tích hiệu năng.

## 1. Đặc tả bài toán: tiền điều kiện và hậu điều kiện

Trước khi chứng minh một thuật toán, cần mô tả chính xác đầu vào nào được xem là hợp lệ và kết quả nào được xem là đúng. Đặc tả thường được viết bằng hai mệnh đề logic:

- **Tiền điều kiện** \(P\): điều phải đúng trước khi thuật toán bắt đầu. Nó xác định miền đầu vào hợp lệ và những giả định mà thuật toán được phép sử dụng.
- **Hậu điều kiện** \(Q\): điều phải đúng sau khi thuật toán kết thúc bình thường. Nó mô tả tính chất của kết quả, không nhất thiết chỉ định cách tính ra kết quả.

Ví dụ, với thuật toán tìm ước chung lớn nhất của hai số nguyên, có thể đặt tiền điều kiện là hai đầu vào không đồng thời bằng 0. Hậu điều kiện yêu cầu kết quả là số nguyên dương chia hết cả hai đầu vào và mọi ước chung của chúng đều chia hết kết quả. Đặc tả này nói rõ điều cần đạt được mà không phụ thuộc thuật toán dùng phép chia lấy dư, phân tích thừa số hay một phương pháp khác.

Một đặc tả tốt cần tránh mơ hồ. Nếu thuật toán sắp xếp một mảng, hậu điều kiện không chỉ nói mảng đã thay đổi; nó cần khẳng định mảng kết quả có thứ tự không giảm và chứa đúng các phần tử ban đầu, kể cả số lần xuất hiện của từng phần tử. Nếu chỉ yêu cầu có thứ tự, thuật toán có thể xóa hết dữ liệu rồi trả về một mảng rỗng và vẫn thỏa mãn câu chữ quá yếu đó.

Với một đoạn chương trình \(C\), ký hiệu bộ ba Hoare:

\[
\{P\}\ C\ \{Q\}
\]

được đọc là: nếu trạng thái ban đầu thỏa mãn \(P\), thì khi \(C\) kết thúc bình thường, trạng thái cuối thỏa mãn \(Q\). Trong cách hiểu chuẩn của bộ ba Hoare dùng cho **tính đúng bộ phận**, ký hiệu này không tự khẳng định rằng \(C\) sẽ kết thúc.

## 2. Tính đúng bộ phận

Một chương trình \(C\) **đúng bộ phận** đối với tiền điều kiện \(P\) và hậu điều kiện \(Q\) khi thỏa mãn mệnh đề sau:

\[
\forall s,\quad P(s)\land \operatorname{Terminates}(C,s)
\Rightarrow Q(\operatorname{FinalState}(C,s))
\]

Nói bằng lời: với mọi trạng thái đầu vào hợp lệ, nếu chương trình kết thúc bình thường thì trạng thái cuối đáp ứng hậu điều kiện. Mệnh đề này tập trung vào chất lượng kết quả của những lần chạy đã kết thúc.

Ví dụ, giả sử một chương trình nhận số nguyên không âm \(n\), tính tổng các số từ 1 đến \(n\), rồi trả về biến **sum**. Ta muốn chứng minh khi chương trình kết thúc thì:

\[
\text{sum}=\frac{n(n+1)}{2}
\]

Nếu đã chứng minh được quan hệ này cho mọi lần chạy kết thúc, ta đã chứng minh tính đúng bộ phận. Nhưng riêng kết quả đó chưa chứng minh vòng lặp của chương trình sẽ dừng. Một chương trình có thể giữ nguyên biến đếm mãi mãi; khi ấy không có trạng thái cuối để kiểm tra hậu điều kiện.

Điểm dễ gây nhầm lẫn là một chương trình không bao giờ kết thúc có thể đúng bộ phận theo nghĩa logic trên: điều kiện “nếu chương trình kết thúc” không bao giờ xảy ra, nên không xuất hiện một trạng thái cuối vi phạm \(Q\). Đây là tính chất của định nghĩa, không phải khẳng định chương trình đó hữu ích.

Chẳng hạn, xét chương trình:

~~~text
while true:
    do_nothing()
~~~

Với một hậu điều kiện bất kỳ, chương trình này thỏa mãn tính đúng bộ phận theo cách hiểu trên vì không có lần chạy nào kết thúc bình thường. Nó không thỏa mãn yêu cầu thực tế của một thuật toán cần trả kết quả, bởi nó không hoàn thành công việc.

Do đó, khi chỉ chứng minh bộ ba Hoare theo ngữ nghĩa đúng bộ phận, không được tự suy ra rằng chương trình chắc chắn dừng.

## 3. Tính đúng toàn phần

Một chương trình **đúng toàn phần** đối với \(P\) và \(Q\) khi đồng thời thỏa mãn hai yêu cầu:

1. Chương trình kết thúc bình thường với mọi trạng thái đầu vào thỏa mãn \(P\).
2. Mỗi trạng thái cuối thu được đều thỏa mãn \(Q\).

Có thể biểu diễn ngắn gọn:

\[
\text{Đúng toàn phần}
=
\text{Đúng bộ phận}
+
\text{Kết thúc trên mọi đầu vào hợp lệ}
\]

Vì vậy, chứng minh tính đúng toàn phần thường được chia thành hai phần để dễ kiểm tra. Phần thứ nhất chứng minh nếu chương trình kết thúc thì kết quả đúng. Phần thứ hai chứng minh chương trình không thể chạy vô hạn trên miền đầu vào được đặc tả.

Ví dụ, một thuật toán sắp xếp phải kết thúc sau hữu hạn bước và trả về một hoán vị của đầu vào có thứ tự không giảm. Chứng minh rằng nếu nó kết thúc thì mảng có thứ tự mới chỉ giải quyết một nửa yêu cầu. Nếu thuật toán có thể lặp vô hạn khi gặp hai phần tử bằng nhau, nó chưa đúng toàn phần dù mọi kết quả được trả về đều đúng.

Tính đúng toàn phần luôn gắn với tiền điều kiện. Một thuật toán có thể được chứng minh đúng toàn phần khi \(n\geq 0\), nhưng không có bảo đảm tương tự nếu cho phép \(n<0\). Đầu vào ngoài miền \(P\) không thuộc phạm vi cam kết của đặc tả.

## 4. Bất biến vòng lặp và chứng minh tính đúng bộ phận

Với thuật toán có vòng lặp, **bất biến vòng lặp** là một mệnh đề \(I\) được duy trì đúng tại những điểm xác định trong mỗi lần lặp. Thông thường, ta chọn \(I\) sao cho nó mô tả mối quan hệ giữa dữ liệu ban đầu, trạng thái hiện tại và kết quả đang xây dựng.

Để chứng minh một bất biến, cần ba bước:

1. **Khởi tạo:** chứng minh bất biến đúng trước lần kiểm tra điều kiện lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng ở đầu một lần lặp; chứng minh nếu điều kiện lặp đúng và thân vòng lặp được thực hiện thì bất biến vẫn đúng ở đầu lần lặp tiếp theo.
3. **Kết thúc và suy ra hậu điều kiện:** khi điều kiện lặp sai, kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện cần chứng minh.

Nếu \(B\) là điều kiện tiếp tục lặp, các nghĩa vụ chứng minh thường được viết:

\[
P\Rightarrow I
\]

\[
\{I\land B\}\ \text{thân vòng lặp}\ \{I\}
\]

\[
I\land\neg B\Rightarrow Q
\]

Dòng thứ hai là bộ ba Hoare cho thân vòng lặp theo nghĩa đúng bộ phận: nếu bất biến và điều kiện lặp đúng trước khi thực hiện thân, thì nếu thân kết thúc, bất biến vẫn đúng. Khi làm bài bằng suy luận trực tiếp, người học có thể chứng minh bước duy trì bằng cách thay các giá trị được cập nhật vào biểu thức bất biến.

Bất biến phải đúng ở đúng thời điểm đã quy ước, thường là đầu mỗi lần kiểm tra điều kiện. Nếu chỉ đúng sau khi thân vòng lặp chạy nhưng không đúng ở lần kiểm tra đầu tiên, nó chưa đáp ứng bước khởi tạo. Một bất biến cũng cần đủ mạnh để khi kết hợp với điều kiện dừng, ta suy ra được toàn bộ hậu điều kiện.

### Ví dụ: tính tổng các số từ 1 đến n

Xét thuật toán:

~~~text
SumToN(n):
    sum = 0
    i = 1
    while i <= n:
        sum = sum + i
        i = i + 1
    return sum
~~~

Đặc tả:

- Tiền điều kiện: \(n\) là số nguyên và \(n\geq 0\).
- Hậu điều kiện: **sum** bằng \(1+2+\cdots+n\), tức \(n(n+1)/2\).

Chọn bất biến ở đầu mỗi lần kiểm tra điều kiện:

\[
I:\quad
\text{sum}=\frac{(i-1)i}{2}
\quad\land\quad
1\leq i\leq n+1
\]

**Khởi tạo.** Trước lần kiểm tra đầu tiên, **sum** bằng 0 và \(i=1\). Ta có:

\[
0=\frac{(1-1)\cdot 1}{2}
\]

Đồng thời \(1\leq 1\leq n+1\) do \(n\geq 0\). Bất biến đúng.

**Duy trì.** Giả sử bất biến đúng và điều kiện \(i\leq n\) còn đúng. Thân vòng lặp cộng \(i\) vào **sum**, sau đó tăng \(i\) lên 1. Gọi giá trị mới của chỉ số là \(i'=i+1\), còn tổng mới là \(\text{sum}'=\text{sum}+i\). Từ bất biến cũ:

\[
\text{sum}'=
\frac{(i-1)i}{2}+i
=\frac{i(i+1)}{2}
=\frac{(i'-1)i'}{2}
\]

Giới hạn chỉ số cũng được bảo toàn vì \(i\leq n\) trước khi tăng nên \(i'=i+1\leq n+1\), và \(i'\geq 1\). Bất biến đúng ở đầu lần kiểm tra kế tiếp.

**Kết thúc và hậu điều kiện.** Khi vòng lặp dừng, điều kiện \(i\leq n\) sai, tức \(i>n\). Kết hợp với bất biến \(i\leq n+1\) và \(i\) nguyên, ta có \(i=n+1\). Thay vào bất biến:

\[
\text{sum}=\frac{((n+1)-1)(n+1)}{2}
=\frac{n(n+1)}{2}
\]

Vậy nếu chương trình kết thúc, kết quả trả về thỏa mãn hậu điều kiện. Đây là chứng minh tính đúng bộ phận.

## 5. Chứng minh vòng lặp kết thúc bằng hàm biến thiên

Bất biến vòng lặp giúp chứng minh kết quả đúng, nhưng tự nó không chứng minh vòng lặp kết thúc. Để chứng minh kết thúc, ta thường xây dựng một **hàm biến thiên** (còn gọi là hàm xếp hạng) \(V\), thỏa mãn:

- \(V\) nhận giá trị trong một tập có thứ tự tốt, thường là các số nguyên không âm \(\mathbb{N}\).
- Mỗi lần điều kiện lặp còn đúng và thân vòng lặp được thực hiện, giá trị \(V\) giảm nghiêm ngặt.

Không thể có một dãy giảm nghiêm ngặt vô hạn trong tập số nguyên không âm. Vì vậy, vòng lặp chỉ có thể chạy hữu hạn lần.

Ví dụ, nếu \(V\) ban đầu bằng 12 và mỗi lần lặp giảm ít nhất 1, số lần lặp không vượt quá 12. Nếu \(V\) giảm ít nhất \(d\), với \(d\) là số nguyên dương, số lần lặp bị chặn bởi \(\lceil V_0/d\rceil\), trong đó \(V_0\) là giá trị ban đầu.

Một biến có vẻ giảm dần chưa chắc là hàm biến thiên hợp lệ. Cần chứng minh nó luôn nằm trong miền không có chuỗi giảm vô hạn, và thực sự giảm ở mọi lần lặp. Ví dụ, một đại lượng thực dương có thể giảm mãi theo dãy \(1,\frac12,\frac14,\ldots\) mà không bao giờ đạt 0. Chỉ chứng minh “giá trị giảm” là chưa đủ nếu miền giá trị không được chọn phù hợp.

Hàm biến thiên có thể là:

- Số vòng lặp còn lại.
- Khoảng cách giữa chỉ số hiện tại và giới hạn.
- Số phần tử chưa được xử lý.
- Giá trị của một biến nguyên không âm giảm qua mỗi lần gọi đệ quy.
- Một đại lượng kết hợp nhiều biến trạng thái, nếu một biến riêng lẻ không giảm đều.

Khi chứng minh bằng hàm biến thiên, cần nêu rõ điều kiện đầu vào bảo đảm giá trị ban đầu hợp lệ. Nếu đầu vào cho phép giá trị âm trong khi hàm biến thiên cần thuộc \(\mathbb{N}\), chứng minh chưa hoàn chỉnh.

## 6. Ví dụ đầy đủ: phép chia nguyên bằng phép trừ lặp

Ta xây dựng thương và số dư của phép chia nguyên không âm mà không dùng phép chia trực tiếp.

~~~text
DivideBySubtraction(a, b):
    q = 0
    r = a
    while r >= b:
        q = q + 1
        r = r - b
    return (q, r)
~~~

Đặc tả:

- Tiền điều kiện: \(a,b\) là số nguyên, \(a\geq 0\), \(b>0\).
- Hậu điều kiện: \(a=qb+r\) và \(0\leq r<b\).

Hậu điều kiện này xác định duy nhất thương \(q\) và số dư \(r\) theo phép chia Euclid. Ta giả sử các phép toán số nguyên trong mã giả được thực hiện chính xác, không tràn số.

**Chứng minh bất biến.** Chọn:

\[
I:\quad a=qb+r\quad\land\quad q\geq0\quad\land\quad r\geq 0
\]

Ở đầu vòng lặp, \(q\) và \(r\) là các số nguyên không âm.

- Khởi tạo: \(q=0\), \(r=a\), nên \(qb+r=0\cdot b+a=a\), và \(r\geq0\) theo tiền điều kiện.
- Duy trì: nếu \(r\geq b\), cập nhật \(q'=q+1\), \(r'=r-b\). Khi đó:

\[
q'b+r'=(q+1)b+(r-b)=qb+r=a
\]

Vì \(r\geq b\), ta cũng có \(r'=r-b\geq0\). Bất biến được bảo toàn.
- Khi kết thúc: điều kiện \(r\geq b\) sai, nên \(r<b\). Kết hợp với bất biến \(r\geq0\) và \(a=qb+r\), ta thu được đúng hậu điều kiện.

Như vậy, thuật toán đúng bộ phận.

**Chứng minh kết thúc.** Chọn hàm biến thiên \(V=r\). Theo bất biến, \(r\) là số nguyên không âm. Mỗi lần vòng lặp chạy, điều kiện \(r\geq b\) đúng và \(b\geq1\), do đó:

\[
V'=r-b\leq r-1<V
\]

Hàm biến thiên luôn thuộc \(\mathbb{N}\) và giảm ít nhất 1 sau mỗi lần lặp. Vì không thể giảm vô hạn trong \(\mathbb{N}\), vòng lặp kết thúc. Kết hợp với chứng minh tính đúng bộ phận ở trên, thuật toán đúng toàn phần đối với tiền điều kiện đã nêu.

**Liên hệ với chi phí.** Hàm biến thiên ban đầu có giá trị \(a\) và giảm ít nhất 1 mỗi vòng, nên số lần lặp không vượt quá \(a\). Trong thuật toán này, mỗi vòng giảm chính xác \(b\), vì thế số lần lặp bằng \(\lfloor a/b\rfloor\). Nếu mỗi vòng được tính là một đơn vị công việc, số lần lặp là \(\Theta(a/b)\) khi xét các đầu vào có \(a/b\) tăng. Chứng minh kết thúc cho biết thuật toán dừng; phân tích số lần lặp cho biết nó có thể tốn bao nhiêu công việc. Hai kết quả có liên quan nhưng không thay thế nhau.

## 7. Chứng minh tính đúng và kết thúc của đệ quy

Với thuật toán đệ quy, cách lập luận tương tự được áp dụng qua các lời gọi hàm.

Để chứng minh tính đúng, thường dùng quy nạp theo kích thước bài toán:

1. **Trường hợp cơ sở:** chứng minh lời gọi ở kích thước nhỏ nhất trả về kết quả đúng theo đặc tả.
2. **Bước quy nạp:** giả sử các lời gọi trên bài toán nhỏ hơn trả về kết quả đúng; chứng minh lời gọi hiện tại kết hợp các kết quả đó để tạo ra kết quả đúng.

Để chứng minh kết thúc, cần bảo đảm mỗi lời gọi đệ quy tiến gần hơn đến trường hợp cơ sở theo một đại lượng thuộc tập có thứ tự tốt. Ví dụ, nếu đầu vào là số nguyên không âm \(n\), mỗi lời gọi đệ quy phải dùng một giá trị nhỏ hơn \(n\), và cuối cùng đạt đến trường hợp cơ sở.

Ví dụ giai thừa:

~~~text
Factorial(n):
    if n == 0:
        return 1
    return n * Factorial(n - 1)
~~~

Với tiền điều kiện \(n\in\mathbb{N}\), hậu điều kiện là kết quả bằng \(n!\). Trường hợp cơ sở \(n=0\) trả về 1, đúng theo định nghĩa \(0!=1\). Với \(n>0\), giả sử lời gọi Factorial(n - 1) trả về \((n-1)!\), thì kết quả hiện tại là \(n\cdot(n-1)!=n!\). Đây là lập luận quy nạp cho tính đúng bộ phận. Đại lượng \(V=n\) là số nguyên không âm và giảm 1 ở mỗi lời gọi, nên dãy lời gọi phải đạt đến 0; thuật toán kết thúc. Do đó thuật toán đúng toàn phần trên miền \(n\in\mathbb{N}\).

Trong cài đặt số nguyên có độ rộng cố định, kết quả giai thừa có thể tràn phạm vi biểu diễn. Khi đó hậu điều kiện toán học không còn đúng cho mọi \(n\) trong miền tự nhiên. Cần thu hẹp tiền điều kiện, dùng số nguyên lớn hoặc đặc tả rõ hành vi khi tràn số. Chứng minh thuật toán trên số nguyên toán học không tự động chứng minh chương trình máy thực thi có cùng hành vi.

## 8. Phân biệt tính đúng với hiệu năng

Tính đúng toàn phần và độ phức tạp trả lời các câu hỏi khác nhau:

| Khía cạnh | Câu hỏi cần trả lời | Công cụ thường dùng |
|---|---|---|
| Đặc tả | Đầu vào hợp lệ và kết quả mong muốn là gì? | Tiền điều kiện, hậu điều kiện |
| Tính đúng bộ phận | Nếu kết thúc, kết quả có thỏa đặc tả không? | Bộ ba Hoare, bất biến, quy nạp |
| Tính kết thúc | Mọi lần chạy trên đầu vào hợp lệ có dừng không? | Hàm biến thiên, thứ tự tốt |
| Độ phức tạp thời gian | Số bước tăng thế nào theo kích thước đầu vào? | Đếm phép toán, hệ thức truy hồi, ký pháp tiệm cận |
| Độ phức tạp không gian | Cần bao nhiêu bộ nhớ trong quá trình chạy? | Đếm vùng nhớ phụ, ngăn xếp, cấu trúc dữ liệu |

Một thuật toán có thể đúng toàn phần nhưng quá chậm để sử dụng với dữ liệu thực tế. Một thuật toán có thể chạy rất nhanh trên nhiều bộ dữ liệu thử nhưng trả về kết quả sai ở một trường hợp biên. Vì vậy, cần chứng minh hoặc kiểm tra tính đúng trước khi dùng các con số hiệu năng để kết luận thuật toán phù hợp.

Hàm biến thiên đôi khi cũng cung cấp cận trên cho số vòng lặp. Tuy nhiên, nó chỉ cho cận thời gian khi ta biết thêm chi phí của mỗi vòng. Nếu một vòng lặp thực hiện một phép toán hằng số thì cận số vòng có thể chuyển thành cận thời gian tương ứng. Nếu mỗi vòng xử lý một chuỗi dài biến đổi, duyệt một danh sách hoặc gọi một thủ tục có chi phí riêng, phải tính cả phần chi phí đó.

## 9. Những lỗi thường gặp khi chứng minh

- **Nhầm tính đúng bộ phận với tính đúng toàn phần.** Chứng minh hậu điều kiện ở trạng thái cuối không chứng minh trạng thái cuối chắc chắn xuất hiện.
- **Chọn bất biến quá yếu.** Bất biến đúng nhưng không đủ thông tin để suy ra hậu điều kiện khi vòng lặp dừng.
- **Bỏ qua bước khởi tạo.** Một mệnh đề có thể đúng sau lần lặp đầu nhưng sai ở trạng thái trước lần kiểm tra đầu tiên.
- **Chứng minh duy trì không xét điều kiện lặp.** Thân vòng lặp chỉ chạy khi điều kiện \(B\) đúng; cần dùng giả thiết đó trong lập luận.
- **Suy ra kết quả từ điều kiện dừng mà quên bất biến.** Điều kiện dừng thường chỉ cho biết vòng lặp không tiếp tục; cần kết hợp nó với thông tin được bảo toàn.
- **Chỉ nói hàm biến thiên giảm.** Phải chứng minh nó thuộc một tập không có chuỗi giảm vô hạn, chẳng hạn số nguyên không âm.
- **Dùng số thực dương làm hàm biến thiên mà không chứng minh có cận rời rạc.** Một dãy số thực dương có thể giảm vô hạn mà không chạm 0.
- **Bỏ qua miền đầu vào.** Bất biến hoặc hàm biến thiên có thể chỉ hợp lệ khi đầu vào không âm, mẫu số dương hoặc cấu trúc dữ liệu thỏa một điều kiện cụ thể.
- **Bỏ qua tràn số và lỗi biểu diễn.** Lập luận trên số nguyên toán học có thể không đúng với kiểu số nguyên hữu hạn của ngôn ngữ lập trình.

## 10. Quy trình chứng minh tính đúng toàn phần

Khi phân tích một thuật toán có vòng lặp hoặc đệ quy, có thể sử dụng trình tự sau:

1. Viết tiền điều kiện và hậu điều kiện bằng các mệnh đề có thể kiểm tra.
2. Xác định trạng thái cần theo dõi, bao gồm các biến và cấu trúc dữ liệu liên quan.
3. Chọn bất biến thể hiện mối quan hệ cần được bảo toàn.
4. Chứng minh bất biến đúng lúc bắt đầu và được duy trì sau mỗi bước lặp.
5. Kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.
6. Chọn hàm biến thiên có giá trị trong tập có thứ tự tốt.
7. Chứng minh hàm biến thiên không âm và giảm nghiêm ngặt ở mỗi bước tiếp tục.
8. Kết hợp chứng minh đúng bộ phận và chứng minh kết thúc để kết luận đúng toàn phần.

Với đệ quy, thay các bước về bất biến vòng lặp bằng chứng minh trường hợp cơ sở và bước quy nạp; dùng kích thước bài toán hoặc một đại lượng khác giảm theo thứ tự tốt để chứng minh kết thúc.

## 11. Bài tập tự luyện

**Bài 1.** Một chương trình nhận số nguyên \(n\), với tiền điều kiện \(n\geq0\), đặt \(i=0\), rồi lặp khi \(i<n\) với thao tác \(i=i+1\). Hãy xác định một hàm biến thiên để chứng minh chương trình kết thúc.

**Gợi ý:** Chọn \(V=n-i\). Khi điều kiện lặp đúng, \(i<n\) nên \(V\) là số nguyên dương. Sau mỗi lần lặp, \(i\) tăng 1 nên \(V\) giảm 1. Khi \(V=0\), vòng lặp dừng.

**Bài 2.** Một thuật toán duyệt mảng và cập nhật biến **best** sao cho **best** luôn là giá trị nhỏ nhất trong các phần tử đã duyệt. Hãy đề xuất một bất biến vòng lặp có thể dùng để chứng minh kết quả là phần tử nhỏ nhất toàn mảng khi kết thúc.

**Gợi ý:** Ở đầu mỗi lần lặp, **best** bằng giá trị nhỏ nhất trong đoạn tiền tố đã duyệt. Cần xác định rõ đoạn tiền tố theo chỉ số vòng lặp, chứng minh khởi tạo đúng với phần tử đầu tiên, chứng minh phép cập nhật duy trì tính nhỏ nhất, rồi dùng điều kiện dừng để suy ra toàn bộ mảng đã được xét.

**Bài 3.** Một chương trình đệ quy gọi lại chính nó với tham số \(n-1\) khi \(n>0\), và dừng khi \(n=0\). Với \(n\in\mathbb{N}\), hãy giải thích vì sao chương trình kết thúc.

**Gợi ý:** Chọn hàm biến thiên \(V=n\). Khi \(n>0\), lời gọi tiếp theo có tham số \(n-1\), vẫn thuộc \(\mathbb{N}\) và nhỏ hơn nghiêm ngặt. Dãy số nguyên không âm không thể giảm vô hạn, nên lời gọi sẽ đạt đến \(n=0\) và dừng.

## Kết luận

Tính đúng bộ phận bảo đảm rằng mọi lần chạy kết thúc từ đầu vào hợp lệ đều tạo ra kết quả thỏa hậu điều kiện. Tính đúng toàn phần bổ sung yêu cầu mọi lần chạy trên miền đầu vào ấy phải kết thúc. Với vòng lặp, bất biến giúp chứng minh kết quả được bảo toàn, còn hàm biến thiên chứng minh quá trình không thể kéo dài vô hạn. Với đệ quy, quy nạp chứng minh kết quả và một đại lượng giảm theo thứ tự tốt chứng minh kết thúc. Khi tách bạch các nghĩa vụ này, việc đánh giá tính đúng đắn và phân tích hiệu năng của thuật toán trở nên rõ ràng, có thể kiểm tra từng bước.
