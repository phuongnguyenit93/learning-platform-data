# Phân biệt bài toán toán học với cách giải gần đúng

Phương trình \(x^2=2\) có nghiệm dương chính xác là \(\sqrt2\). Một chương trình có thể trả về `1.414213562373095`. Hai cách viết liên quan đến cùng một nghiệm, nhưng mang ý nghĩa khác nhau: một bên là đối tượng toán học được xác định chính xác, bên kia là giá trị hữu hạn dùng để xấp xỉ đối tượng đó.

Trong chương **Tính toán số** của nền tảng toán học cho khoa học máy tính, sự phân biệt này là điểm xuất phát. Ta cần tách câu hỏi cần giải, phương pháp tạo gần đúng và cách máy tính thực hiện phương pháp. Khi ba tầng được xác định rõ, mới có thể nói một kết quả đúng đến mức nào, vì sao thuật toán dừng và điều gì cần thay đổi nếu kết quả chưa đạt yêu cầu.

## 1. Bài toán nói cần tìm gì, chưa nói phải tìm bằng cách nào

Một bài toán toán học thường cần xác định:

1. Dữ liệu được cho.
2. Miền giá trị hợp lệ của dữ liệu và đáp án.
3. Điều kiện đáp án phải thỏa.
4. Đại lượng cần tối ưu nếu có nhiều đáp án hợp lệ.

Ví dụ:

> Cho số thực \(c>0\). Tìm số thực \(x\geq0\) sao cho \(x^2=c\).

Đề bài này xác định một nghiệm duy nhất là \(x=\sqrt c\). Nó chưa yêu cầu dùng tìm kiếm, chia đôi, Newton hay một hàm thư viện.

Nếu chỉ viết “giải \(x^2=c\)” mà không nói miền của \(x\), bài toán có thể có hai nghiệm thực khi \(c>0\). Nếu yêu cầu nghiệm dương, điều đó phải xuất hiện trong đặc tả.

Các ví dụ khác:

| Bài toán toán học | Đáp án được định nghĩa bởi |
|---|---|
| Tính tích phân \(\int_a^bf(x)\,dx\) | Đại lượng tích lũy của hàm trên khoảng |
| Giải hệ \(Ax=b\) | Véc-tơ thỏa mọi phương trình |
| Tìm giá trị nhỏ nhất của \(g(x)\) trên \(D\) | So sánh với mọi điểm trong miền |
| Tính tổng \(\sum_{i=1}^na_i\) | Tổng hữu hạn của các dữ liệu đã cho |

Mỗi bài toán có điều kiện riêng để đáp án tồn tại, duy nhất hoặc hữu hạn. Chọn một thuật toán không làm các điều kiện đó tự động đúng.

## 2. Đặc tả có thể viết bằng hàm hoặc quan hệ

Nếu mỗi dữ liệu hợp lệ \(d\in D\) có đúng một đầu ra, ta có thể mô tả bài toán bằng hàm:

\[
F:D\to Y.
\]

Với căn bậc hai dương:

\[
D=(0,\infty),\qquad F(c)=\sqrt c.
\]

Nếu có nhiều nghiệm hoặc không có nghiệm với một số đầu vào, dùng một quan hệ có thể phù hợp hơn:

\[
R\subseteq D\times Y,
\]

trong đó \(R(d,y)\) nói rằng \(y\) là đáp án hợp lệ cho dữ liệu \(d\).

Ví dụ, quan hệ \(R(c,x)\Leftrightarrow x^2=c\) trên số thực có hai đáp án khi \(c>0\), một đáp án khi \(c=0\), và không có đáp án khi \(c<0\).

Điều này giúp phân biệt hai tình huống:

- Thuật toán không tìm thấy nghiệm dù bài toán có nghiệm.
- Bài toán thực sự không có nghiệm trong miền đã chọn.

Tương tự, hai thuật toán trả về hai nghiệm khác nhau chưa chắc có bên sai nếu đặc tả chấp nhận cả hai. Ngược lại, một số thỏa phương trình nhưng nằm ngoài nhánh nghiệm yêu cầu vẫn là đầu ra không phù hợp.

## 3. Cách giải gần đúng là một quá trình xây dựng ứng viên

Một phương pháp số tạo giá trị hoặc dãy giá trị:

\[
x_0,x_1,x_2,\ldots
\]

để tiếp cận nghiệm, hoặc tạo các công thức hữu hạn \(Q_h\) để tiếp cận một đại lượng liên tục khi tham số phân giải \(h\) giảm.

Ví dụ:

- Chia đôi thu hẹp khoảng chứa nghiệm.
- Newton dùng giá trị hàm và đạo hàm để cập nhật ứng viên.
- Quy tắc hình thang dùng tổng hữu hạn để xấp xỉ tích phân.
- Sai phân dùng các giá trị hàm gần nhau để xấp xỉ đạo hàm.

Phương pháp cần nêu những lựa chọn mà bản thân bài toán chưa quyết định:

| Thành phần phương pháp | Ví dụ |
|---|---|
| Điểm hoặc trạng thái bắt đầu | \(x_0=1\), khoảng \([1,2]\) |
| Quy tắc cập nhật | Công thức Newton hoặc chia đôi |
| Tham số phân giải | Bước lưới, số khoảng chia |
| Tiêu chí dừng | Độ rộng khoảng, phần dư, giới hạn sai số |
| Ngân sách | Số vòng hoặc số lần đánh giá hàm tối đa |
| Cách xử lý thất bại | Ra ngoài miền, chững, giá trị không hữu hạn |

Không nên đưa một lựa chọn như “lặp đúng 100 lần” vào định nghĩa nghiệm toán học. Đó là quyết định của phương pháp hoặc cài đặt, cần được giải thích bằng độ chính xác và chi phí.

## 4. Cùng một bài toán có thể có phương pháp hội tụ và không hội tụ

### 4.1. Một công thức đúng về nghiệm chưa đủ tạo phép lặp tốt

Với \(x>0\), phương trình:

\[
x^2=2
\]

tương đương:

\[
x=\frac2x.
\]

Từ đó có thể nghĩ đến phép lặp:

\[
x_{k+1}=\frac2{x_k}.
\]

Nhưng bắt đầu từ \(x_0=1\), ta được:

\[
1,\;2,\;1,\;2,\ldots
\]

Dãy không hội tụ đến \(\sqrt2\). Phép biến đổi phương trình là đúng, nhưng cách dùng nó để lặp chưa tạo phương pháp phù hợp.

### 4.2. Newton tạo một dãy khác

Với \(f(x)=x^2-2\), Newton cho:

\[
x_{k+1}=x_k-\frac{x_k^2-2}{2x_k}
=\frac12\left(x_k+\frac2{x_k}\right).
\]

Từ cùng \(x_0=1\):

\[
1,\;1{,}5,\;1{,}416666\ldots,
\;1{,}414215\ldots,\ldots
\]

Trong trường hợp này, dãy tiến đến nghiệm dương. Tuy nhiên, khả năng hội tụ của Newton nói chung còn phụ thuộc hàm và điểm bắt đầu; công thức không bảo đảm thành công cho mọi phương trình.

### 4.3. Chia đôi dùng một kiểu thông tin khác

Với \(f(1)=-1\), \(f(2)=2\) và \(f\) liên tục trên \([1,2]\), khoảng này chứa một nghiệm. Chia đôi xét trung điểm rồi giữ nửa khoảng còn kẹp nghiệm.

Phương pháp có thể chậm hơn Newton trong vùng thuận lợi, nhưng độ rộng khoảng giảm theo một quy luật rõ ràng. Nó cung cấp thông tin về vị trí nghiệm mà chỉ nhìn hai bước Newton liên tiếp chưa chắc có được.

| Phương pháp cho bài toán ví dụ | Thông tin sử dụng | Điều cần xem xét |
|---|---|---|
| Lặp \(x\leftarrow2/x\) | Biến đổi điểm bất động | Có thể tạo chu kỳ như với \(x_0=1\) |
| Newton | Giá trị hàm và độ dốc | Điều kiện hội tụ, đạo hàm và điểm bắt đầu |
| Chia đôi | Liên tục và khoảng đổi dấu | Duy trì khoảng, độ tin cậy của dấu |

Bài toán vẫn là tìm \(\sqrt2\); khác biệt nằm ở cách tạo và đánh giá ứng viên.

## 5. “Chính xác” không đồng nghĩa “có nhiều chữ số thập phân”

### 5.1. Một biểu thức hữu hạn có thể xác định chính xác số vô tỷ

Ký hiệu \(\sqrt2\) là cách biểu diễn chính xác một số vô tỷ. Nó không cần viết hết vô hạn chữ số thập phân để có nghĩa chính xác.

Trong khi đó, số thập phân hữu hạn:

\[
1{,}414213562373095
\]

là một số hữu tỷ khác \(\sqrt2\), dù rất gần. Viết thêm chữ số có thể cải thiện xấp xỉ nếu các chữ số đó được tính đáng tin cậy; chỉ thêm số 0 hoặc in nhiều vị trí không tạo thêm thông tin.

### 5.2. Máy tính có thể dùng nhiều kiểu biểu diễn

- Số nguyên có thể được biểu diễn chính xác trong miền của kiểu hoặc bằng cấu trúc số nguyên tùy ý độ dài.
- Phân số có thể lưu bằng tử và mẫu nguyên, cho phép nhiều phép toán hữu tỷ chính xác.
- Biểu thức ký hiệu có thể giữ nguyên \(\sqrt2\) hoặc một công thức chưa khai triển.
- Số dấu phẩy động lưu một tập hữu hạn các giá trị, phù hợp cho nhiều phép tính gần đúng.

Tính toán số không có nghĩa mọi phép tính đều sai. Chẳng hạn, phép cộng 1 và 2 có thể được thực hiện chính xác bằng `double`. Quy tắc hình thang cũng tích phân chính xác hàm bậc nhất trong số học chính xác.

Ngược lại, có công thức nghiệm chính xác không bảo đảm máy tính đánh giá công thức đó chính xác. Biểu thức toán học và biểu thức chương trình cần được phân biệt.

### 5.3. Một ví dụ về biểu diễn nhị phân

Trong Java:

```java
double value = 0.1 + 0.2;
System.out.println(value);        // 0.30000000000000004
System.out.println(value == 0.3); // false
```

Các số thập phân này không đều có biểu diễn nhị phân hữu hạn đúng trong `double`, và phép cộng có làm tròn. Kết quả không phủ nhận đẳng thức toán học \(1/10+2/10=3/10\); nó cho thấy chương trình đang làm việc với các giá trị biểu diễn hữu hạn.

Nếu đầu vào là kết quả đo, ngay cả lưu phân số hoặc dùng nhiều chữ số cũng chỉ giữ chính xác **dữ liệu đã ghi**, chưa bảo đảm dữ liệu đó đúng với đại lượng ngoài thực tế.

## 6. Gần đúng phải đi cùng tiêu chí sai số

### 6.1. Sai số tuyệt đối và tương đối

Với đáp án đúng \(y\) và gần đúng \(\widehat y\):

\[
E_{\text{abs}}=|\widehat y-y|.
\]

Nếu \(y\neq0\), sai số tương đối là:

\[
E_{\text{rel}}=\frac{|\widehat y-y|}{|y|}.
\]

Sai số tuyệt đối cùng đơn vị với đầu ra; sai số tương đối không thứ nguyên. Một sai lệch 0,01 có ý nghĩa khác nhau tùy đầu ra đang ở thang một phần triệu hay một triệu.

Khi nghiệm gần 0, chỉ yêu cầu sai số tương đối có thể không phù hợp. Một tiêu chí thực dụng thường kết hợp thành phần tuyệt đối và tương đối, nhưng các ngưỡng phải được chọn theo mục đích sử dụng.

### 6.2. Không biết nghiệm vẫn có thể giới hạn sai số

Giả sử đã chứng minh \(x^*\in[a,b]\). Trung điểm \(m=(a+b)/2\) thỏa:

\[
|m-x^*|\leq\frac{b-a}{2}.
\]

Ví dụ:

\[
1{,}4142^2=1{,}99996164<2,
\]

\[
1{,}4143^2=2{,}00024449>2.
\]

Vì \(x^2\) liên tục và tăng trên khoảng dương, ta có:

\[
\sqrt2\in[1{,}4142,1{,}4143].
\]

Trung điểm \(1{,}41425\) có sai số không quá \(0{,}00005\). Đây là một kết luận có thể kiểm tra từ các bất đẳng thức, không cần biết toàn bộ khai triển thập phân của \(\sqrt2\).

Nếu các bất đẳng thức được đánh giá bằng số học hữu hạn, cần có căn cứ rằng dấu so sánh vẫn đúng. Trong ví dụ các số thập phân hữu hạn, cũng có thể kiểm tra chính xác bằng cách đưa về số nguyên sau khi nhân với lũy thừa của 10.

### 6.3. Phần dư và sai số đáp án khác nhau

Với phương trình \(f(x)=0\), phần dư là \(f(\widehat x)\). Nó đo mức vi phạm phương trình, không trực tiếp đo khoảng cách đến nghiệm.

Ví dụ, \(f(x)=10^{-12}(x-1)\) có nghiệm 1. Tại \(\widehat x=100\), phần dư chỉ là \(9{,}9\times10^{-11}\), nhưng sai số vị trí bằng 99.

Muốn suy ra sai số nghiệm từ phần dư cần thêm thông tin, chẳng hạn giới hạn dưới dương cho độ lớn đạo hàm trên khoảng liên quan. Vì vậy, “thay vào thấy gần 0” là phép kiểm tra hữu ích nhưng chưa đủ trong mọi bài toán.

## 7. Hội tụ của phương pháp khác với độ chính xác của một lần chạy

Một dãy hội tụ đến đáp án nếu:

\[
\lim_{k\to\infty}x_k=x^*.
\]

Định nghĩa này nói về giới hạn. Trong chương trình, ta chỉ chạy hữu hạn bước và dùng độ chính xác hữu hạn. Cần thêm câu trả lời cho hai vấn đề:

1. Sau bao nhiêu bước, sai số đủ nhỏ?
2. Số học máy có còn phản ánh quy luật đó không?

Với chia đôi, nếu khoảng ban đầu rộng \(L\), sau \(k\) lần thu hẹp nó rộng \(L/2^k\). Trung điểm có sai số không quá \(L/2^{k+1}\). Đây là mối liên hệ cụ thể giữa số bước và độ chính xác trong số học chính xác với khoảng hợp lệ.

Ngược lại, phát biểu “dãy hội tụ” mà không có tốc độ hoặc cách ước lượng sai số chưa cho biết 100 bước đã đủ hay chưa.

Trong số học hữu hạn, các giá trị liên tiếp có thể bằng nhau do làm tròn. Chương trình phải phân biệt đã đạt yêu cầu với không thể tiến thêm ở độ chính xác hiện tại.

## 8. Tính nhạy của bài toán khác với độ ổn định của cách giải

### 8.1. Bài toán có thể tự nhạy với dữ liệu

Một thay đổi nhỏ của dữ liệu có thể làm đáp án thay đổi nhiều theo thang đo quan tâm. Ví dụ, hiệu của hai phép đo gần nhau có thể có sai số tương đối lớn dù từng phép đo có sai số tương đối nhỏ.

Đặc tính này thuộc bài toán và chất lượng đầu vào. Một thuật toán không thể khôi phục thông tin chưa được đo hoặc đã mất trước khi dữ liệu được cung cấp.

Khi nói bài toán được đặt tốt, một bộ tiêu chí thường xét sự tồn tại nghiệm, tính duy nhất và sự phụ thuộc liên tục vào dữ liệu. Ngay cả khi phụ thuộc liên tục, mức nhạy vẫn có thể lớn trong miền đang xét; cần đánh giá định lượng nếu quyết định đòi hỏi.

### 8.2. Cách giải có thể thêm sai số không cần thiết

Thuật toán thực hiện những phép toán trung gian. Hai công thức tương đương trong số học thực có thể có hành vi khác nhau trên số dấu phẩy động do tràn, mất số hạng nhỏ hoặc triệt tiêu.

Một thuật toán ổn định cố gắng kiểm soát sai lệch do quá trình tính trong phạm vi phân tích đã nêu. Điều đó không bảo đảm đầu ra có nhiều chữ số đúng nếu bản thân bài toán quá nhạy hoặc dữ liệu kém chính xác.

Do đó cần hỏi riêng:

- Bài toán phản ứng thế nào với thay đổi đầu vào?
- Phương pháp gần đúng tạo thêm sai số bao nhiêu?
- Cài đặt thực hiện phương pháp có ổn định không?

## 9. Một mô hình ba tầng cho công việc thực tế

| Tầng | Ví dụ với căn bậc hai | Loại phát biểu cần kiểm tra |
|---|---|---|
| Bài toán toán học | Tìm \(x\geq0\) sao cho \(x^2=2\) | Có nghiệm duy nhất trong miền |
| Phương pháp | Newton hoặc chia đôi | Hội tụ và sai số sau hữu hạn bước dưới giả thiết |
| Cài đặt | Vòng lặp dùng `double` | Miền biểu diễn, phép tính, tiêu chí dừng và trạng thái |

Ví dụ mã giả cho một phương pháp có khoảng kẹp:

```text
Nhận bài toán, miền tìm kiếm và dung sai
Thiết lập khoảng có căn cứ chứa nghiệm

Trong ngân sách cho phép:
    Tạo ứng viên theo phương pháp
    Đánh giá các điều kiện cần để cập nhật
    Cập nhật khoảng nhưng giữ bất biến chứa nghiệm
    Nếu giới hạn sai số đạt dung sai:
        trả ứng viên, giới hạn sai số và trạng thái đạt yêu cầu
    Nếu không thể tiến thêm hoặc gặp lỗi đánh giá:
        trả thông tin hiện có và lý do chưa đạt

Trả thông tin hiện có và trạng thái hết ngân sách
```

Mã giả chưa quy định kiểu số, cách tính trung điểm hay cách đánh giá hàm. Những lựa chọn đó cần được giải quyết ở tầng cài đặt, phù hợp với phạm vi số mà chương trình hỗ trợ.

Nếu một vòng lặp dừng vì đủ số bước, không nên gắn nhãn “đã chính xác” khi chưa có tiêu chí tương ứng. Trả thêm lý do dừng và bằng chứng sai số giúp người dùng đánh giá kết quả.

## 10. Chính xác hơn phải đi cùng chi phí hợp lý

Độ chính xác là một yêu cầu của bài toán ứng dụng. Không phải lúc nào cũng cần càng nhiều chữ số càng tốt.

Với chia đôi trên khoảng cố định, số lần thu hẹp cần thiết tăng theo logarit của nghịch đảo dung sai. Với tích phân lưới đều, giảm bước có thể đòi hỏi nhiều lần đánh giá hàm hơn. Với số học nhiều chữ số, mỗi phép toán có thể đắt hơn và cần nhiều bộ nhớ hơn.

Vì vậy cần đánh giá đồng thời:

- Độ chính xác cần để đưa ra quyết định.
- Chi phí thời gian và bộ nhớ.
- Độ chính xác của dữ liệu đầu vào.
- Khả năng kiểm tra hoặc chứng nhận kết quả.

Một phương pháp nhanh nhưng thiếu điều kiện hội tụ có thể không phù hợp khi cần bảo đảm. Một phương pháp rất chính xác nhưng vượt ngân sách cũng có thể không đáp ứng hệ thống. Lựa chọn tốt phụ thuộc yêu cầu cụ thể đã được viết rõ.

Khi phân tích độ phức tạp, cũng cần nói mô hình chi phí: đếm mỗi phép toán là một bước khác với tính chi phí theo số bit khi độ chính xác tăng dần.

## 11. Cách kiểm tra một lời giải gần đúng

Một quy trình có thể dùng cho nhiều bài toán:

1. **Đọc lại đặc tả:** kết quả cần thuộc miền nào và thỏa điều kiện gì?
2. **Xác định đại lượng sai số:** theo đầu ra, phương trình, khoảng kẹp hay tiêu chí ứng dụng?
3. **Kiểm tra giả thiết phương pháp:** liên tục, tính trơn, đạo hàm, điều kiện điểm đầu hoặc cấu trúc dữ liệu.
4. **Dùng bài thử biết đáp án:** kiểm tra công thức và cách cài đặt trên trường hợp nhỏ.
5. **Đối chiếu có kiểm soát:** đổi số bước, độ phân giải hoặc độ chính xác, đồng thời biết đang kiểm tra nguồn sai số nào.
6. **Xem trạng thái dừng:** đạt dung sai, chững, hết ngân sách hay gặp lỗi miền?
7. **Báo phạm vi kết luận:** điều gì đã được chứng minh, điều gì chỉ có bằng chứng thực nghiệm?

Hai lần chạy gần nhau có thể cùng sai nếu dùng chung dữ liệu lệch hoặc cùng bỏ sót một cấu trúc. Một phép kiểm tra có ích cần liên hệ với điều kiện của bài toán, không chỉ so sánh số chữ số trùng nhau.

Ví dụ báo cáo tốt cho căn bậc hai không chỉ ghi “kết quả 1,41425”, mà còn nêu khoảng \([1{,}4142,1{,}4143]\), lý do khoảng chứa nghiệm dương và giới hạn sai số trung điểm \(5\times10^{-5}\).

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Điều cần phân biệt |
|---|---|
| “Phương trình đúng nên phép lặp từ nó sẽ hội tụ.” | Tương đương đại số khác với tính hội tụ của dãy |
| “Có công thức chính xác thì tính trên máy cũng chính xác.” | Đối tượng toán học khác với cách biểu diễn và đánh giá |
| “Lặp nhiều hơn luôn tốt hơn.” | Sai số làm tròn, chững và chi phí có thể chi phối |
| “Hai bước gần bằng nhau nghĩa là đã gần nghiệm.” | Thay đổi nhỏ khác với sai số vị trí nhỏ |
| “Phần dư rất nhỏ nghĩa là nghiệm rất chính xác.” | Còn phụ thuộc thang đo và tính nhạy |
| “Dùng nhiều chữ số sửa được dữ liệu đo sai.” | Độ chính xác tính toán khác độ chính xác đầu vào |
| “Thuật toán thất bại nghĩa là bài toán vô nghiệm.” | Có thể do điểm đầu, phương pháp hoặc cài đặt |

Mỗi nhận định đúng cần gắn với giả thiết cụ thể. Chính các giả thiết đó cho biết khi nào có thể tin kết quả và khi nào phải thay cách giải.

## 13. Bài tập tự thực hành

### Bài 1: Viết lại đặc tả

Yêu cầu “tính căn bậc hai của \(c\)” còn thiếu thông tin gì nếu muốn đưa thành hợp đồng cho một hàm chương trình?

**Gợi ý:** cần miền của \(c\), nhánh nghiệm, kiểu đầu ra, độ chính xác mong muốn và cách xử lý đầu vào ngoài miền. Nếu chỉ xét số thực và nghiệm không âm, có thể yêu cầu \(c\geq0\).

### Bài 2: Tách ba tầng

Với bài toán tính \(\int_0^1e^{-x^2}\,dx\), hãy phân biệt bài toán toán học, lựa chọn phương pháp hình thang và cài đặt bằng `double`.

**Gợi ý:** tích phân là đại lượng đích; số khoảng và công thức tổng thuộc phương pháp; kiểu số, thứ tự cộng và cách đánh giá hàm mũ thuộc cài đặt. Không có biểu thức sơ cấp đơn giản không làm tích phân mất ý nghĩa toán học.

### Bài 3: Phản ví dụ cho một phép lặp

Bắt đầu từ \(x_0=1\), viết bốn bước của \(x_{k+1}=2/x_k\). Vì sao việc nghiệm dương của \(x^2=2\) cũng là điểm bất động của phép lặp chưa đủ để kết luận dãy hội tụ?

**Gợi ý:** dãy lặp lại 1 và 2. Một điểm thỏa phương trình điểm bất động không có nghĩa mọi dãy bắt đầu từ nơi khác đều tiến về điểm đó.

### Bài 4: Dùng khoảng để báo độ chính xác

Giả sử đã chứng minh một nghiệm nằm trong \([3{,}1415,3{,}1417]\). Nếu trả trung điểm, giới hạn sai số tuyệt đối là bao nhiêu? Nếu trả đầu trái, có còn dùng cùng giới hạn đó không?

**Gợi ý:** trung điểm 3,1416 có sai số không quá 0,0001. Với đầu trái, chỉ từ khoảng đã cho thì giới hạn là 0,0002. Bằng chứng sai số phải khớp giá trị thực sự trả về.

Phân biệt bài toán với phương pháp gần đúng giúp giữ rõ điều cần đạt và bằng chứng đã có. Một lời giải số có chất lượng gồm ứng viên, tiêu chí sai số và phạm vi giả thiết, chứ không chỉ là một chuỗi chữ số.
