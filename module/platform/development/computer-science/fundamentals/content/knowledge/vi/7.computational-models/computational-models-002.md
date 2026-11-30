# Hệ chuyển trạng thái và cách mô tả một phép tính

Một chương trình có thể được mô tả bằng mã nguồn, nhưng mã nguồn chưa trực tiếp trả lời những câu hỏi như: **Máy tính đang ở tình huống nào? Bước tiếp theo có thể xảy ra là gì? Sau bao nhiêu bước chương trình dừng? Tại sao kết quả cuối cùng đúng?** Hệ chuyển trạng thái là mô hình toán học dùng để trả lời các câu hỏi ấy.

Ví dụ, bộ đếm từ 0 lên 3 trải qua các trạng thái 0, 1, 2, 3; một yêu cầu mạng đi qua các trạng thái chờ kết nối, đang trao đổi và đóng kết nối; một chương trình sắp xếp liên tục biến đổi bộ nhớ cho tới khi danh sách có thứ tự. Những hiện tượng rất khác nhau có thể cùng được mô tả bằng **trạng thái**, **quy tắc chuyển** và **chuỗi bước thực thi**.

Trong chương **Mô hình tính toán** của nền tảng khoa học máy tính, cách nhìn này kết nối tư duy tính toán và logic với thuật toán, cấu trúc dữ liệu, độ phức tạp, máy trừu tượng, cách chương trình chạy trên hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu của bài là hiểu một phép tính như một quá trình **thay đổi cấu hình có quy tắc**, không chỉ là một phép toán số học.

## 1. Phép tính là một quá trình biến đổi trạng thái

Trong toán học thông thường, ta có thể viết hàm:

\[
f(n)=1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\in\mathbb N.
\]

Biểu thức cho biết **đầu vào và kết quả**, nhưng chưa mô tả các bước mà một chương trình cụ thể thực hiện để tính kết quả. Cùng một hàm có thể được tính bằng vòng lặp, công thức trực tiếp hoặc cách chia để trị. Chúng có thể cùng kết quả nhưng khác số bước, bộ nhớ sử dụng và hành vi khi lỗi.

Một cách mô hình hóa chương trình là tách thành:

- **Trạng thái (state):** Những thông tin đang có và cần để quyết định bước tiếp theo.
- **Chuyển trạng thái (transition):** Quy tắc xác định cách một trạng thái biến thành trạng thái khác.
- **Trạng thái ban đầu (initial state):** Cấu hình khi bắt đầu với dữ liệu đầu vào.
- **Trạng thái kết thúc hoặc chấp nhận:** Cấu hình dùng để xác định phép tính đã hoàn tất hay đầu vào được chấp nhận.
- **Vết thực thi (execution trace):** Dãy trạng thái hoặc bước chuyển theo thời gian logic của mô hình.

Ví dụ đếm từ 0 tới 3:

~~~text
Trạng thái:       0       1       2       3
                   \-----> \-----> \----->
Quy tắc:         Nếu x < 3, thay x bằng x + 1
Bắt đầu:         x = 0
Kết thúc:        x = 3
Vết:             0 -> 1 -> 2 -> 3
~~~

Đây là một mô hình **rời rạc**: thời gian được chia thành các bước logic, không nhất thiết mỗi bước mất cùng số micro giây trên máy thật. Một bước có thể đại diện cho một phép gán, một lệnh máy, một giao dịch hoặc một sự kiện giao thức, tùy mức trừu tượng.

**Phép tính không đồng nghĩa với một giá trị:** đầu ra là điều ta quan sát ở cuối; còn một *quá trình tính* bao gồm cả những trạng thái trung gian, nhánh điều kiện, bước lặp và các khả năng không kết thúc.

## 2. Định nghĩa hình thức của hệ chuyển trạng thái

Một **hệ chuyển trạng thái không gắn nhãn (unlabelled transition system)** đơn giản có thể định nghĩa bằng bộ ba:

\[
\mathcal T=(S,I,\longrightarrow)
\]

với:

- \(S\) là tập các trạng thái có thể có.
- \(I\subseteq S\) là tập trạng thái ban đầu; trong một phép tính với đầu vào cố định, thường có một trạng thái ban đầu.
- \(\longrightarrow\subseteq S\times S\) là quan hệ chuyển. Ký hiệu \(s\longrightarrow t\) có nghĩa hệ thống có thể chuyển từ \(s\) sang \(t\) trong một bước.

Định nghĩa này không bắt buộc mọi trạng thái có bước tiếp theo, cũng không bắt buộc có duy nhất một bước tiếp theo. Nếu muốn mô tả **hành động** gây chuyển, có thể dùng quan hệ gắn nhãn:

\[
\longrightarrow\ \subseteq S\times Act\times S,
\qquad s\xrightarrow{a}t,
\]

trong đó \(a\in Act\) có thể là lệnh gán, gửi thông điệp, nhận dữ liệu hoặc sự kiện người dùng. Một số giáo trình dùng bộ bốn hoặc bộ năm có thêm nhãn quan sát và trạng thái kết thúc; các ký hiệu khác nhau không làm thay đổi ý tưởng cốt lõi.

### 2.1. Ví dụ mô hình bộ đếm

Đặt:

\[
S=\{0,1,2,3\},\quad I=\{0\},
\]

và quan hệ chuyển:

\[
\longrightarrow=\{(0,1),(1,2),(2,3)\}.
\]

Ta có \(0\to1\to2\to3\). Trong mô hình này, 3 không có trạng thái kế tiếp.

**Trạng thái tận cùng (terminal/dead-end)** là trạng thái không có bước chuyển ra. Nhưng cần cẩn thận: không phải mọi trạng thái không có bước chuyển đều là “kết thúc thành công”. Một chương trình có thể bị kẹt do lỗi hoặc một hệ thống có thể rơi vào deadlock. Nếu cần phân biệt kết thúc thành công, chấm dứt vì lỗi và bị kẹt, hãy đưa thêm **nhãn kết quả** hoặc tập trạng thái kết thúc hợp lệ \(F\subseteq S\).

Ví dụ, ta có thể định nghĩa \(F=\{3\}\). Khi đó 3 được đánh dấu là kết thúc thành công. Một trạng thái lỗi riêng như ERROR có thể là trạng thái tận cùng nhưng **không** thuộc \(F\).

### 2.2. Quan hệ nhiều bước và khả năng đạt tới

Ký hiệu \(s\to^*t\) nghĩa là có một chuỗi **không hoặc nhiều** bước từ \(s\) đến \(t\); đây là bao đóng **phản xạ–bắc cầu** của quan hệ chuyển. Ký hiệu \(s\to^+t\) thường dùng cho **một hoặc nhiều** bước.

\[
s\to^*t
\iff
\exists k\geq0,\ s=s_0\to s_1\to\cdots\to s_k=t.
\]

Khi \(k=0\), mọi trạng thái đều đạt tới chính nó qua không bước. Từ ví dụ bộ đếm:

- \(0\to^*0\), vì không cần bước nào.
- \(0\to^*2\), vì \(0\to1\to2\).
- \(0\to^*3\), vì có ba bước.
- \(3\not\to^*0\), vì không có quy tắc quay về.

**Khả đạt (reachability)** là câu hỏi: “Từ trạng thái ban đầu, liệu có một chuỗi chuyển dẫn tới trạng thái mục tiêu không?”. Khả đạt là nền tảng để phân tích chương trình, tìm lỗi, khám phá trạng thái của giao thức và kiểm thử hệ thống.

### 2.3. Trạng thái hữu hạn và vô hạn

Nếu \(S\) có hữu hạn phần tử, hệ gọi là **hữu hạn trạng thái**. Ví dụ bộ đếm có giới hạn 0–3 là hữu hạn. Nếu trạng thái chứa số nguyên không giới hạn, ngăn xếp hoặc bộ nhớ có thể tăng tùy ý, tập trạng thái thường **vô hạn**, ngay cả khi mã nguồn chỉ có vài dòng.

Một máy tính vật lý với bộ nhớ hữu hạn có số cấu hình vật lý hữu hạn, nhưng rất lớn. Khi nghiên cứu thuật toán, ta thường lý tưởng hóa số nguyên và bộ nhớ không bị chặn để phân tích tổng quát; khi triển khai thực tế phải xét giới hạn RAM, tràn số và tài nguyên.

## 3. Cấu hình của một chương trình cần chứa những gì?

Không thể mô tả đầy đủ chương trình chỉ bằng giá trị của một biến nếu hành vi tiếp theo còn phụ thuộc vào **vị trí lệnh**, **các biến khác** hoặc **đầu vào**.

Một mô hình điển hình dùng cấu hình:

\[
c=(pc,\sigma,\iota,\omega)
\]

trong đó:

- \(pc\) (*program counter*) chỉ vị trí lệnh hoặc nhãn điều khiển sắp được thực hiện.
- \(\sigma\) (*store/environment*) là ánh xạ từ tên biến hay địa chỉ bộ nhớ đến giá trị.
- \(\iota\) mô tả đầu vào còn lại hoặc dữ liệu đầu vào cố định.
- \(\omega\) là đầu ra đã tạo; có thể không cần trong bài toán thuần tính toán.

Nếu một thành phần không ảnh hưởng hành vi cần quan sát thì có thể bỏ khỏi mô hình. Ngược lại, **không được bỏ thông tin làm thay đổi khả năng chuyển**. Ví dụ hai trạng thái có cùng \(x=5\) nhưng \(pc\) khác nhau có thể dẫn tới hai bước hoàn toàn khác nhau.

### 3.1. Phân biệt trạng thái và sự kiện

- “Đã kết nối” là trạng thái.
- “Nhận gói ACK” là sự kiện/hành động.
- “Đang chờ truy vấn” là trạng thái.
- “Nhận kết quả truy vấn” là sự kiện.
- “Bộ đếm bằng 4” là trạng thái.
- “Tăng bộ đếm thêm 1” là chuyển trạng thái.

Trong hệ chuyển có nhãn, sự kiện được ghi trên **cạnh** chứ không nhất thiết là một thành phần của đỉnh. Nếu nội dung sự kiện ảnh hưởng về sau, tác động của nó cần được lưu vào trạng thái mới.

### 3.2. Trạng thái cụ thể và trừu tượng

Trạng thái cụ thể của một tiến trình có thể chứa thanh ghi CPU, byte bộ nhớ, con trỏ ngăn xếp và bảng mô tả tệp. Nhưng để phân tích quy tắc “không thể rút tiền khi số dư không đủ”, mô hình đơn giản có thể chỉ cần:

\[
(\text{balance},\text{requestedAmount},\text{phase}).
\]

Mức trừu tượng cao giúp giảm số trường hợp cần xét, nhưng có thể bỏ sót lỗi do đồng thời, thứ tự ghi, timeout hoặc tràn số. Muốn kiểm chứng một thuộc tính, phải giữ đủ thông tin để phân biệt các trạng thái ảnh hưởng đến thuộc tính đó.

## 4. Mô tả từng bước một thuật toán: tính tổng từ 1 tới n

Xét phép tính:

\[
f(n)=\sum_{k=1}^{n}k,\quad n\in\mathbb N_0.
\]

Một chương trình có thể là:

~~~python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    total = 0
    i = 1
    while i <= n:
        total += i
        i += 1
    return total
~~~

Ta sẽ biến đoạn mã thành một hệ chuyển trạng thái **nhỏ bước** (small-step), trong đó mỗi bước đại diện cho một thao tác điều khiển được mô hình hóa.

### 4.1. Chọn cấu hình và nhãn lệnh

Với đầu vào \(n\geq0\) cố định, đặt:

\[
c=(pc,i,t,n),
\]

trong đó \(t\) là tổng tạm thời. Các nhãn điều khiển là:

| Nhãn | Ý nghĩa |
| --- | --- |
| L0 | Khởi tạo \(i=1,t=0\) |
| L1 | Kiểm tra điều kiện \(i\leq n\) |
| L2 | Cộng \(i\) vào tổng \(t\) |
| L3 | Tăng \(i\) thêm 1 |
| L4 | Kết thúc và trả về \(t\) |

Trạng thái ban đầu là \((L0,\bot,\bot,n)\), trong đó \(\bot\) biểu thị giá trị chưa được khởi tạo và **không được đọc** trước lệnh L0. Tập kết thúc thành công gồm các cấu hình với \(pc=L4\) được chương trình đạt tới theo các quy tắc dưới đây.

### 4.2. Định nghĩa các quy tắc chuyển

Với \(n\geq0\):

\[
\begin{aligned}
(L0,\bot,\bot,n)&\to(L1,1,0,n),\\
(L1,i,t,n)&\to(L2,i,t,n)&&\text{khi }i\leq n,\\
(L1,i,t,n)&\to(L4,i,t,n)&&\text{khi }i>n,\\
(L2,i,t,n)&\to(L3,i,t+i,n),\\
(L3,i,t,n)&\to(L1,i+1,t,n).
\end{aligned}
\]

Không có quy tắc rời khỏi L4. Trong mô hình này, trạng thái L1 chọn **đúng một nhánh** vì điều kiện \(i\leq n\) hoặc \(i>n\) loại trừ nhau. Khi \(n\) cố định, mỗi trạng thái đạt tới có tối đa một bước tiếp theo, nên phép tính là **tất định (deterministic)**.

### 4.3. Vết thực thi với n = 3

~~~text
(L0, -, -, 3)     bắt đầu
    |
    v
(L1, 1, 0, 3)     kiểm tra 1 <= 3: đúng
    |
    v
(L2, 1, 0, 3)     t <- t + i
    |
    v
(L3, 1, 1, 3)     i <- i + 1
    |
    v
(L1, 2, 1, 3)     kiểm tra 2 <= 3: đúng
    |
    v
(L2, 2, 1, 3)
    |
    v
(L3, 2, 3, 3)
    |
    v
(L1, 3, 3, 3)     kiểm tra 3 <= 3: đúng
    |
    v
(L2, 3, 3, 3)
    |
    v
(L3, 3, 6, 3)
    |
    v
(L1, 4, 6, 3)     kiểm tra 4 <= 3: sai
    |
    v
(L4, 4, 6, 3)     kết thúc, trả về 6
~~~

Vết cho biết **cách** tính ra 6, chứ không chỉ cho biết \(f(3)=6\). Mỗi dòng là một cấu hình, mỗi mũi tên sử dụng một quy tắc. Kết quả là giá trị \(t=6\) trong cấu hình kết thúc.

Nếu \(n=0\), chương trình khởi tạo \(i=1,t=0\), kiểm tra \(1\leq0\) sai và dừng với 0. Đây là **trường hợp biên** cần được bảo toàn trong mô hình, không chỉ ví dụ với \(n>0\).

### 4.4. Phép tính như ánh xạ từ đầu vào đến đầu ra

Ta có thể định nghĩa ngữ nghĩa của chương trình theo kết quả cuối:

\[
\llbracket P\rrbracket(n)=t
\quad\text{nếu}\quad
c_{\mathrm{init}}(n)\to^*c_{\mathrm{final}}
\text{ và } \operatorname{output}(c_{\mathrm{final}})=t.
\]

Nếu một chương trình chạy vô hạn hoặc rơi vào trạng thái lỗi không có kết quả hợp lệ, ánh xạ kết quả có thể **không được xác định** ở đầu vào ấy. Vì vậy một chương trình tổng quát thường biểu diễn một **hàm bộ phận (partial function)**, trừ khi ta chứng minh nó kết thúc và có kết quả hợp lệ cho toàn bộ miền đầu vào quy định.

Cần phân biệt **một chương trình tính hàm nào** (kết quả cuối) với **chương trình tính bằng cách nào** (các bước trung gian, tài nguyên, sự kiện). Hai chương trình có thể cho cùng kết quả trên mọi đầu vào hợp lệ mà vẫn có hệ chuyển trạng thái nội bộ rất khác nhau.

## 5. Tính đúng của phép tính: bất biến và quy nạp

Một vết thực thi với \(n=3\) chứng minh chương trình cho kết quả đúng **ở ví dụ đó**, chưa chứng minh đúng cho mọi \(n\geq0\). Hệ chuyển trạng thái cho phép phát biểu và chứng minh một mệnh đề đúng ở **mọi trạng thái đạt tới một điểm chương trình**.

### 5.1. Bất biến vòng lặp

Ở mỗi lần tới nhãn L1 của chương trình tính tổng, ta kỳ vọng:

\[
\mathcal I(i,t,n):
\quad
1\leq i\leq n+1
\ \land\
t=\sum_{k=1}^{i-1}k
=\frac{(i-1)i}{2}.
\]

Đây là **bất biến tại đầu vòng lặp L1**, không phải một điều kiện phải đúng ở tất cả nhãn. Sau L2, tổng đã cộng thêm \(i\) nhưng chỉ số chưa tăng; công thức trên có thể chưa đúng tại nhãn L3. Chọn đúng **điểm quan sát** là điều thiết yếu khi chứng minh tính bất biến.

Chứng minh bằng quy nạp theo số lần quay lại L1:

**Cơ sở:** Sau khởi tạo, trạng thái là \((L1,1,0,n)\). Ta có \(1\leq1\leq n+1\) vì \(n\geq0\), và \(t=0=\sum_{k=1}^{0}k\).

**Bước quy nạp:** Giả sử tại L1 có \(1\leq i\leq n\) và \(t=\sum_{k=1}^{i-1}k\). Chương trình qua L2 và L3 để trở lại L1 với:

\[
i'=i+1,\qquad
t'=t+i=\sum_{k=1}^{i}k.
\]

Do \(i\leq n\), suy ra \(i'\leq n+1\). Vì vậy \(\mathcal I(i',t',n)\) vẫn đúng.

**Khi kết thúc:** Ở L1, nếu \(i>n\), kết hợp bất biến \(i\leq n+1\) và tính nguyên suy ra \(i=n+1\). Do đó:

\[
t=\sum_{k=1}^{i-1}k
=\sum_{k=1}^{n}k
=\frac{n(n+1)}2.
\]

Như vậy, **nếu chương trình dừng theo nhánh kết thúc**, nó cho kết quả đúng. Đây là phần **tính đúng bộ phận (partial correctness)**.

### 5.2. Chứng minh tính dừng

Bất biến chưa tự bảo đảm vòng lặp không chạy mãi. Để chứng minh dừng, ta dùng một **hàm biến thiên (ranking function/loop variant)** không âm, giảm nghiêm ngặt sau mỗi vòng lặp còn tiếp tục.

Tại L1, khi \(i\leq n\), đặt:

\[
V(i)=n-i+1\in\mathbb N_{>0}.
\]

Sau một lượt chạy thân vòng lặp, \(i'=i+1\), nên:

\[
V(i')=n-(i+1)+1=V(i)-1.
\]

Không thể có một chuỗi vô hạn các số nguyên không âm giảm nghiêm ngặt. Vì vậy, vòng lặp phải thoát. Kết hợp **tính đúng bộ phận** với **tính dừng** thu được **tính đúng toàn phần (total correctness)** cho mọi \(n\geq0\) trong mô hình số nguyên không tràn.

Thời gian chạy có số lượt lặp đúng bằng \(n\); theo mô hình một phép cộng và một phép so sánh là thao tác chi phí hằng số, thời gian là \(O(n)\), bộ nhớ phụ cho \(i,t,n\) là \(O(1)\) *ô dữ liệu*. Nếu xét chi phí bit với số nguyên tùy ý, các giá trị tăng đến bậc \(n^2\), nên chi phí lưu trữ và cộng số không còn hằng số theo **số bit**. Trong môi trường có số nguyên cố định, tràn số có thể phá vỡ chứng minh và cần kiểm tra ràng buộc đầu vào.

### 5.3. Tiền điều kiện và hậu điều kiện

Có thể tóm tắt một yêu cầu đúng đắn bằng bộ ba Hoare:

\[
\{\,n\geq0\,\}\ P\ \{\,t=n(n+1)/2\,\}.
\]

Theo quy ước thông dụng, bộ ba Hoare riêng nó diễn đạt **tính đúng bộ phận**: nếu chương trình bắt đầu trong trạng thái thỏa tiền điều kiện và kết thúc bình thường, hậu điều kiện được bảo đảm. Để khẳng định nó luôn kết thúc, cần thêm chứng minh tính dừng hoặc sử dụng một quy ước logic đặc tả tính đúng toàn phần.

Nếu đầu vào là \(n<0\), chương trình Python ở trên ném ngoại lệ. Ta phải mô tả hành vi ấy bằng điều kiện riêng; không được mở rộng kết luận “trả về \(n(n+1)/2\)” sang các đầu vào không thuộc miền quy định.

## 6. Ngữ nghĩa nhỏ bước và lớn bước

Trong lý thuyết ngôn ngữ lập trình, một chương trình có thể được mô tả ở nhiều mức chi tiết.

### 6.1. Ngữ nghĩa hoạt động nhỏ bước (small-step operational semantics)

Ngữ nghĩa nhỏ bước viết:

\[
\langle e,\sigma\rangle\to\langle e',\sigma'\rangle
\]

để diễn đạt **một bước tính** từ biểu thức/lệnh \(e\) và bộ nhớ \(\sigma\) sang biểu thức/lệnh mới \(e'\) và bộ nhớ \(\sigma'\). Đây là nền tảng phù hợp khi cần theo dõi thứ tự đánh giá, ngoại lệ, tác động phụ hoặc tính đồng thời.

Ví dụ, với biểu thức cộng đơn giản:

~~~text
(1 + 2) * 3
     |
     v
   3 * 3
     |
     v
      9
~~~

Ta đang chọn quy tắc rút gọn biểu thức số học. Với lệnh gán, một bước có thể cập nhật trạng thái bộ nhớ:

\[
\langle x:=5,\sigma\rangle
\to
\langle skip,\sigma[x\mapsto5]\rangle.
\]

Ở đây, \(skip\) nghĩa là không còn thao tác nào trong lệnh ấy; \(\sigma[x\mapsto5]\) là bộ nhớ giống \(\sigma\) nhưng giá trị của biến \(x\) được cập nhật thành 5. Ta đang **lý tưởng hóa** phép gán thành thao tác nguyên tử; trong môi trường nhiều luồng hoặc bộ nhớ phân tán, độ nguyên tử của thao tác thực cần được xác định lại.

### 6.2. Ngữ nghĩa lớn bước (big-step semantics)

Ngữ nghĩa lớn bước tóm tắt việc một biểu thức/chương trình được đánh giá đến kết quả:

\[
\langle e,\sigma\rangle\Downarrow v
\]

hoặc, với một lệnh thay đổi bộ nhớ:

\[
\langle c,\sigma\rangle\Downarrow\sigma'.
\]

Nó cho biết **kết quả sau toàn bộ quá trình**, không liệt kê từng cấu hình trung gian. Với biểu thức trên, có thể viết:

\[
\langle(1+2)\times3,\sigma\rangle\Downarrow9.
\]

Big-step ngắn gọn và tự nhiên khi nghiên cứu kết quả cuối của các chương trình kết thúc. Tuy nhiên, trong hệ tiên đề big-step cơ bản, một phép tính không dừng và một phép tính mắc kẹt thường đều **không có dẫn xuất kết quả**; muốn phân biệt phải bổ sung quy tắc ngữ nghĩa thích hợp. Small-step thuận lợi hơn để quan sát vết vô hạn, bế tắc và thay đổi xen kẽ giữa các tiến trình.

### 6.3. Hai kiểu mô tả không mâu thuẫn

Với các ngôn ngữ và quy tắc được định nghĩa tương thích, ta có thể chứng minh rằng kết quả big-step tương ứng với giá trị cuối thu được từ một vết small-step kết thúc hợp lệ. Nhưng không phải mọi mô hình small-step hoặc big-step tự nhiên đều tương đương nếu cách xử lý lỗi, không kết thúc, đầu ra hay cạnh tranh khác nhau.

Một bảng định hướng:

| Góc nhìn | Câu hỏi chủ đạo | Khi nào hữu ích |
| --- | --- | --- |
| **Hàm toán học** \(f(n)\) | Đầu vào nào cho đầu ra nào? | Đặc tả kết quả |
| **Big-step** | Chương trình hoàn tất cho kết quả gì? | Diễn giải biểu thức, chứng minh kết quả |
| **Small-step** | Từng bước biến đổi cấu hình thế nào? | Vết, thứ tự đánh giá, đồng thời, lỗi |
| **Máy trừu tượng** | Điều khiển và bộ nhớ được cập nhật qua lệnh nào? | So sánh mô hình tính toán, thiết kế trình thông dịch |
| **Hệ chuyển có nhãn** | Hành động/sự kiện nào gây chuyển? | Giao thức, tác vụ bất đồng bộ, hệ thống phản ứng |

## 7. Tất định, phi tất định và sự khác nhau giữa các vết

Một hệ chuyển được gọi là **tất định** khi mỗi trạng thái có tối đa một trạng thái kế tiếp theo quan hệ chuyển (với mô hình không gắn nhãn đã chọn). Nó **phi tất định (nondeterministic)** nếu từ một trạng thái có thể có nhiều bước chuyển khác nhau.

Ví dụ:

~~~text
           +----> A ----> C
           |
BẮT ĐẦU --+
           |
           +----> B ----> C
~~~

Từ BẮT ĐẦU có hai lựa chọn, nên có ít nhất hai vết khác nhau. Điều này không nhất thiết có nghĩa chương trình “ngẫu nhiên”. **Phi tất định** là cách biểu diễn nhiều khả năng hoặc yếu tố mà mô hình chưa xác định: thứ tự hai luồng được lập lịch, sự kiện mạng đến trước hay sau, hoặc lựa chọn trừu tượng trong thuật toán.

### 7.1. Khả đạt theo “tồn tại” và theo “mọi vết”

Hai câu hỏi khác nhau:

- **Có tồn tại một vết** đi tới trạng thái lỗi không? Đây là tìm phản ví dụ cho an toàn.
- **Mọi vết** có kết thúc thành công không? Đây là yêu cầu mạnh hơn nhiều.

Một hệ thống phi tất định có thể **có vết thành công** và **có vết thất bại** cùng lúc. Nếu kiểm thử chỉ chạy qua một vết thành công, ta chưa chứng minh an toàn cho mọi khả năng.

### 7.2. Ví dụ cạnh tranh cập nhật biến chung

Hai luồng A và B cùng thực hiện thao tác tăng biến chung \(x\) lên một, nhưng thao tác được chia thành **đọc**, **cộng trong biến cục bộ**, rồi **ghi**:

~~~text
Ban đầu: x = 0

Luồng A: đọc x vào a; a = a + 1; ghi a vào x
Luồng B: đọc x vào b; b = b + 1; ghi b vào x
~~~

Một lịch trình an toàn:

~~~text
A đọc x=0 -> a=0
A cộng -> a=1
A ghi x=1
B đọc x=1 -> b=1
B cộng -> b=2
B ghi x=2
Kết quả: x=2
~~~

Một lịch trình bị mất cập nhật:

~~~text
A đọc x=0 -> a=0
B đọc x=0 -> b=0
A cộng -> a=1
B cộng -> b=1
A ghi x=1
B ghi x=1
Kết quả: x=1
~~~

Nếu trạng thái hệ là \((pc_A,pc_B,x,a,b)\), mỗi bước chọn tiến hành một thao tác của A hoặc B. Hệ chuyển có nhiều khả năng vì **bộ lập lịch** có thể chọn luồng khác nhau. Ví dụ minh họa lỗi **lost update** khi ba thao tác không được thực thi nguyên tử cùng nhau.

Một cách sửa là dùng cơ chế cập nhật nguyên tử hoặc đồng bộ thích hợp (ví dụ khóa mutex hoặc giao dịch DB có kiểm soát đồng thời). Khi đặc tả yêu cầu “sau hai lần tăng thì \(x=2\)”, mô hình phải xét **mọi lịch trình được phép**, không chỉ lịch trình thuận lợi.

### 7.3. Sự kiện bên ngoài và phân nhánh

Với một dịch vụ mạng, trạng thái WAITING có thể nhận phản hồi, nhận thông báo lỗi hoặc hết timeout:

~~~text
                  nhận thành công
 WAITING ----------------------------> DONE
    |
    | timeout
    v
  RETRY
    |
    | hết số lần thử
    v
  FAILED
~~~

Nếu trạng thái còn chứa số lần thử và mã yêu cầu, ta có thể mô tả các quy tắc chuyển chính xác hơn. Cần phân biệt **timeout** với **giao dịch chắc chắn thất bại**: máy chủ có thể đã xử lý yêu cầu trước khi phản hồi bị mất. Một mô hình toàn vẹn có thể cần thêm trạng thái trên máy chủ và cơ chế idempotency để tránh thực hiện thao tác hai lần.

## 8. Ôtômat hữu hạn: hệ chuyển trạng thái đọc ký hiệu đầu vào

**Ôtômat hữu hạn xác định (DFA)** là một ví dụ quan trọng của hệ chuyển trạng thái có nhãn. Nó thường được định nghĩa bởi:

\[
M=(Q,\Sigma,\delta,q_0,F),
\]

trong đó:

- \(Q\) là tập trạng thái hữu hạn.
- \(\Sigma\) là bảng chữ cái đầu vào hữu hạn.
- \(\delta:Q\times\Sigma\to Q\) là hàm chuyển.
- \(q_0\in Q\) là trạng thái bắt đầu.
- \(F\subseteq Q\) là tập trạng thái chấp nhận.

Một DFA đọc dãy ký hiệu của đầu vào; với mỗi ký hiệu, nó dùng \(\delta\) để chuyển trạng thái. **DFA chấp nhận một chuỗi khi sau khi tiêu thụ hết đầu vào, trạng thái hiện tại thuộc \(F\).**

### 8.1. Ví dụ kiểm tra số bit 1 chẵn

Xét đầu vào chỉ gồm ký tự 0 và 1. Tạo hai trạng thái:

- \(E\): đã đọc số lượng bit 1 là **chẵn**.
- \(O\): đã đọc số lượng bit 1 là **lẻ**.

Ban đầu chưa đọc ký hiệu nào, số bit 1 là 0 (chẵn), nên \(q_0=E\). Trạng thái chấp nhận là \(F=\{E\}\).

| Trạng thái hiện tại | Đọc 0 | Đọc 1 |
| --- | --- | --- |
| \(E\) | \(E\) | \(O\) |
| \(O\) | \(O\) | \(E\) |

~~~text
       đọc 1                đọc 1
   E  ------->  O  ----------------> E
   ^             ^
   | đọc 0       | đọc 0
   +-- vòng E    +-- vòng O

E: chẵn, bắt đầu và chấp nhận
O: lẻ, không chấp nhận
~~~

Với chuỗi 1011:

~~~text
Đầu vào:        1       0       1       1
Trạng thái: E -> O  ->  O  ->  E  ->  O
Kết quả: O không thuộc F => từ chối
~~~

Với chuỗi 1010, ta đi \(E\to O\to O\to E\to E\): chấp nhận vì có hai bit 1. **Trạng thái chấp nhận không phải trạng thái tận cùng**: \(E\) vẫn có chuyển ra khi còn ký hiệu để đọc. Việc chấp nhận còn phụ thuộc **đã hết đầu vào**, vì vậy nếu muốn dùng hệ chuyển không gắn nhãn để mô tả đầy đủ phép đọc, cấu hình phải chứa ít nhất \((q,\text{phần đầu vào còn lại})\) hoặc vị trí đọc.

### 8.2. DFA biểu diễn được và không biểu diễn được gì?

DFA có số lượng trạng thái hữu hạn và không có bộ nhớ không giới hạn như ngăn xếp. Nó phù hợp cho kiểm tra mẫu chuỗi hữu hạn trạng thái, từ khóa, giao thức đơn giản và một số bộ phân tích từ vựng. Nhưng một DFA không thể nhận ngôn ngữ:

\[
L=\{0^n1^n\mid n\geq0\}
\]

khi \(n\) không bị chặn, bởi vì phải ghi nhớ số lượng 0 đã đọc để kiểm tra chính xác số lượng 1. **Máy tự động đẩy xuống (pushdown automaton)** với ngăn xếp phù hợp hơn cho kiểu đếm lồng nhau này. Giới hạn của mô hình xuất phát từ **cấu trúc bộ nhớ được cho phép**, không chỉ từ cách vẽ các trạng thái.

Một DFA sử dụng trạng thái hữu hạn không có nghĩa mọi hệ chuyển trạng thái đều là DFA: hệ chuyển trạng thái là khái niệm rộng hơn, có thể có dữ liệu số nguyên, bộ nhớ, các chuyển không nhãn hoặc nhiều thành phần chạy đồng thời.

## 9. Các mô hình tính toán khác nhau và sức biểu đạt

Hệ chuyển trạng thái là **khung mô tả**: chọn cấu trúc trạng thái và quy tắc chuyển khác nhau sẽ thu được nhiều mô hình tính toán với khả năng khác nhau.

| Mô hình | Trạng thái gồm những gì? | Dùng để nghiên cứu điều gì? |
| --- | --- | --- |
| **DFA** | Trạng thái điều khiển hữu hạn, đọc từng ký hiệu | Nhận dạng ngôn ngữ chính quy, xử lý mẫu |
| **Máy tự động đẩy xuống (PDA)** | Trạng thái điều khiển và ngăn xếp | Cú pháp lồng nhau, ngôn ngữ phi ngữ cảnh |
| **Máy Turing** | Trạng thái điều khiển, băng nhớ, vị trí đầu đọc/ghi | Khả năng tính toán tổng quát và giới hạn tính được |
| **Máy thanh ghi (register machine)** | Bộ đếm chương trình và các thanh ghi | Mô tả thuật toán qua lệnh và bộ nhớ trừu tượng |
| **Ngữ nghĩa chương trình** | Lệnh đang chạy, biến, heap, ngăn xếp gọi hàm | Thực thi và chứng minh chương trình |
| **Hệ chuyển có nhãn của giao thức** | Trạng thái giao tiếp và sự kiện gửi/nhận | Chuỗi tương tác, timeout, điều kiện an toàn |
| **Hệ sản phẩm của nhiều tiến trình** | Tích các trạng thái riêng, bộ nhớ và kênh chung | Đồng thời, deadlock, race condition |

Một mô hình không tự động “mạnh hơn” mô hình khác theo mọi mục đích. DFA phù hợp và dễ kiểm tra nếu chỉ cần nhận dạng chuỗi dạng chính quy; máy Turing có năng lực mô hình hóa tính toán tổng quát, nhưng phân tích các thuộc tính của nó thường khó hơn.

### 9.1. Máy Turing là một hệ chuyển trạng thái như thế nào?

Một máy Turing một băng (ở dạng cơ bản) có:

- Tập hữu hạn trạng thái điều khiển \(Q\).
- Bảng chữ cái của băng \(\Gamma\), ký hiệu trống.
- Băng nhớ được giả định có thể mở rộng không giới hạn.
- Một đầu đọc/ghi có thể di chuyển trái hoặc phải.
- Quy tắc chuyển tùy trạng thái điều khiển và ký hiệu đang đọc.

Một cấu hình có thể mô tả bởi:

\[
c=(q,\text{nội dung băng},\text{vị trí đầu đọc}).
\]

Bước chuyển của máy thay đổi ký hiệu ở ô hiện tại, di chuyển đầu đọc/ghi và cập nhật trạng thái điều khiển. Dữ liệu không chỉ nằm trong một số lượng hữu hạn trạng thái điều khiển, mà còn trên **băng nhớ**; vì thế tập cấu hình có thể là vô hạn.

Ví dụ quy tắc khái niệm:

~~~text
Nếu đang ở trạng thái q0 và đọc bit 0:
    ghi bit 1 vào ô hiện tại
    dịch đầu đọc sang phải
    chuyển sang q1
~~~

Máy Turing phù hợp để thảo luận khái niệm **hàm tính được**, sự tương đương giữa các mô hình tính toán tổng quát và những bài toán không thể giải bằng một thuật toán luôn đúng, luôn dừng.

### 9.2. Không phải mọi câu hỏi về vết đều quyết định được

**Bài toán dừng (halting problem)** hỏi: cho một chương trình và đầu vào bất kỳ, liệu chương trình có dừng không? Với mô hình tính toán tổng quát như máy Turing, không tồn tại một thuật toán quyết định đúng câu trả lời cho **mọi** cặp chương trình–đầu vào. Đây là một giới hạn toán học, không phải do máy tính hiện tại chưa đủ nhanh.

Điều đó không có nghĩa ta không thể chứng minh tính dừng của **một chương trình cụ thể**. Bất biến và hàm giảm trong mục 5 chứng minh được vòng lặp tính tổng luôn dừng trên miền \(n\geq0\). Giới hạn nằm ở việc **không thể có công cụ tổng quát quyết định hoàn toàn cho tất cả chương trình tùy ý**.

### 9.3. Các mô hình có cùng kết quả vẫn khác chi phí

Trong nghiên cứu khả năng tính toán, người ta thường cho phép bộ nhớ lý tưởng hóa không giới hạn và xem một bước lệnh máy trừu tượng có chi phí thống nhất. Trong thực tế, thao tác trên một số nguyên rất lớn không có chi phí giống cộng hai số 32 bit; đọc bộ nhớ đệm cũng khác đọc từ đĩa hoặc qua mạng.

Vì vậy, khi so sánh độ phức tạp phải nêu **mô hình chi phí**: mỗi phép cộng có giá cố định hay tính theo số bit? Bộ nhớ truy cập ngẫu nhiên hay tuần tự? Có nhiều bộ xử lý hay một bộ xử lý? Hệ chuyển giúp mô tả *đúng các bước*; mô hình chi phí bổ sung thông tin về *mỗi bước tốn bao nhiêu*.

## 10. Thuộc tính cần kiểm chứng trên hệ chuyển trạng thái

Một hệ chuyển có thể được sử dụng không chỉ để mô phỏng mà còn để **phát biểu và kiểm tra yêu cầu**. Hai nhóm quan trọng là **an toàn (safety)** và **tiến triển (liveness)**.

### 10.1. An toàn: “điều xấu không xảy ra”

Tính an toàn nói rằng không thể xuất hiện một tiền tố hữu hạn của vết chứng minh hệ thống đã vi phạm quy tắc. Ví dụ:

- Không có hai tác vụ cùng giữ một khóa độc quyền ở một thời điểm.
- Tồn kho không âm.
- Không giải ngân cho người dùng chưa xác thực.
- Không có bước chuyển từ trạng thái CANCELLED trực tiếp về trạng thái CONFIRMED nếu quy tắc cấm.

Nếu đặt \(Bad\subseteq S\) là tập trạng thái lỗi, một yêu cầu đơn giản:

\[
\forall s_0\in I,\quad
\neg\exists b\in Bad:\ s_0\to^*b.
\]

Nghĩa là **không có trạng thái xấu nào đạt tới được từ ban đầu**. Để bác bỏ yêu cầu, chỉ cần tìm một vết từ trạng thái ban đầu tới trạng thái lỗi. Đây là một **phản ví dụ (counterexample)** mà nhà phát triển có thể tái hiện và sửa.

Dưới dạng logic thời gian tuyến tính (LTL), nếu mệnh đề \(bad\) đánh dấu trạng thái lỗi, yêu cầu tương tự có thể viết \(G\neg bad\), nghĩa là “ở mọi thời điểm trên vết, không xảy ra bad”, với quy ước mở rộng hoặc xử lý các vết hữu hạn được xác định rõ.

### 10.2. Tiến triển: “điều tốt cuối cùng sẽ xảy ra”

**Liveness** nói rằng hệ thống không mãi trì hoãn một sự kiện cần thiết. Ví dụ:

> Với mỗi yêu cầu được chấp nhận xử lý, cuối cùng phải có phản hồi hoặc kết quả lỗi được thông báo.

Trong LTL, có thể diễn đạt ý tưởng:

\[
G(\text{requestAccepted}\Rightarrow F\,\text{response})
\]

trong đó \(G\) nghĩa là “luôn luôn”, \(F\) nghĩa là “cuối cùng”. Đây là một **yêu cầu lý tưởng hóa**: nếu mạng có thể mất gói mãi mãi, tiến trình có thể bị dừng vô thời hạn hoặc người gửi không bao giờ còn hoạt động, hệ không thể bảo đảm phản hồi mà thiếu giả định bổ sung.

Cần xác định **công bằng (fairness)** của bộ lập lịch hoặc môi trường nếu muốn suy từ “một bước luôn sẵn sàng” đến “bước đó cuối cùng được thực hiện”. Nếu không có giả định công bằng, mô hình phi tất định có thể luôn ưu tiên một tác vụ và bỏ đói tác vụ khác.

### 10.3. Deadlock, livelock và starvation

Ba hiện tượng khác nhau:

- **Deadlock (bế tắc):** Các tiến trình chờ điều kiện hoặc tài nguyên lẫn nhau và không thể tạo tiến triển. Trong một mô hình, trạng thái chung có thể không có chuyển hợp lệ dù chưa hoàn tất.
- **Livelock:** Hệ thống vẫn liên tục chuyển trạng thái nhưng không tiến gần tới mục tiêu; chẳng hạn hai tác vụ liên tục nhường nhau mà không hoàn tất việc nào.
- **Starvation (bỏ đói):** Một tác vụ có thể tiếp tục chờ vô thời hạn vì những tác vụ khác luôn được ưu tiên, dù toàn hệ vẫn tiến triển.

Một trạng thái không có cạnh ra chưa chắc là deadlock: có thể đó chính là trạng thái **DONE** hợp lệ. Cần nêu rõ tập trạng thái kết thúc và điều kiện tiến triển để phân biệt “đã hoàn tất” với “bị kẹt”.

### 10.4. Tính dừng và thành công không giống nhau

Một chương trình có thể dừng ở trạng thái ERROR; một chương trình khác có thể chạy mãi mà không gặp lỗi dữ liệu; một chương trình có thể không dừng nhưng vẫn liên tục đáp ứng các yêu cầu của dịch vụ. Vì vậy, câu hỏi “hệ thống dừng không?” phụ thuộc **loại hệ thống**:

- Với thuật toán tính một kết quả, dừng với kết quả đúng thường là mục tiêu.
- Với máy chủ mạng, trạng thái đang phục vụ có thể kéo dài vô hạn là bình thường; yêu cầu hợp lý hơn là không vi phạm an toàn và mọi yêu cầu hợp lệ được xử lý theo chính sách.
- Với một giao dịch DB, cần xác định các trạng thái commit, rollback hoặc không rõ kết quả khi mất kết nối để tránh kết luận sai.

## 11. Tìm vết dẫn tới một trạng thái bằng duyệt đồ thị

Với hệ chuyển **hữu hạn và đã liệt kê rõ cạnh**, câu hỏi khả đạt có thể giải bằng BFS hoặc DFS. BFS còn tìm một vết ngắn nhất theo **số cạnh** khi mỗi bước có trọng số bằng nhau. Đây là một ví dụ trực tiếp của việc chuyển bài toán ngữ nghĩa sang thuật toán đồ thị.

### 11.1. Ví dụ trạng thái tác vụ

~~~text
NEW -> READY -> RUNNING -> DONE
             \     |
              \    v
               --> ERROR
RUNNING -> WAITING -> READY
~~~

Các mũi tên là chuyển có thể xảy ra. Một tác vụ có thể bị lỗi khi chờ hoặc khi thực thi; một tác vụ đang WAITING có thể trở về READY. Nếu trạng thái chỉ gồm tên giai đoạn, mô hình này **chưa lưu số lần chạy, tài nguyên, lý do chờ hoặc dữ liệu tác vụ**. Nó là mô hình trừu tượng đủ để phân tích một số khả năng chuyển giai đoạn, chưa đủ để chứng minh mọi yêu cầu hệ điều hành.

### 11.2. Tìm đường tới trạng thái mục tiêu

~~~python
from collections import deque


def find_trace(
    edges: dict[str, list[str]],
    start: str,
    target: str,
) -> list[str] | None:
    queue = deque([start])
    previous: dict[str, str | None] = {start: None}

    while queue:
        state = queue.popleft()
        if state == target:
            trace = []
            while state is not None:
                trace.append(state)
                state = previous[state]
            return list(reversed(trace))

        for next_state in edges.get(state, []):
            if next_state not in previous:
                previous[next_state] = state
                queue.append(next_state)

    return None


edges = {
    "NEW": ["READY"],
    "READY": ["RUNNING", "ERROR"],
    "RUNNING": ["DONE", "WAITING", "ERROR"],
    "WAITING": ["READY"],
    "DONE": [],
    "ERROR": [],
}

trace = find_trace(edges, "NEW", "ERROR")
assert trace is not None
assert trace[0] == "NEW" and trace[-1] == "ERROR"
assert len(trace) == 3  # NEW -> READY -> ERROR.
~~~

Thuật toán dùng tập các trạng thái đã gặp để tránh lặp mãi trên chu trình READY → RUNNING → WAITING → READY. Với \(V\) trạng thái và \(E\) cạnh trong đồ thị hữu hạn, BFS có thời gian \(O(|V|+|E|)\) và bộ nhớ \(O(|V|)\) cho hàng đợi và bảng vết (chưa kể lưu đồ thị đầu vào).

**Giới hạn:** Nếu tập trạng thái vô hạn hoặc được sinh theo quy tắc, việc duyệt toàn bộ không khả thi. Nếu gặp một vết tới ERROR, nó là bằng chứng lỗi **trong mô hình**. Nếu không tìm thấy ERROR trong một **đồ thị hữu hạn đã khám phá đầy đủ**, ta có thể kết luận ERROR không đạt tới được trong đồ thị đó; không được suy ngay rằng phần mềm thật không có lỗi nếu mô hình bỏ sót hành vi.

### 11.3. Sinh vết từ chương trình bằng kiểm thử

Một cách kiểm tra mô hình là ghi log cấu hình ở các điểm có ý nghĩa trong chương trình, sau đó đối chiếu với quy tắc cho phép. Ví dụ ghi chuỗi trạng thái đơn hàng **CREATED → PAID → SHIPPED**, và phát hiện vết không hợp lệ **CREATED → SHIPPED** nếu chưa có thanh toán.

Nhưng log không mặc nhiên là thứ tự thực thi tuyệt đối trong hệ phân tán. Đồng hồ giữa máy có thể lệch, sự kiện có thể ghi trễ, thông điệp có thể đến lại theo thứ tự khác. Nếu cần kiểm tra thứ tự nhân quả, có thể phải dùng ID tương quan, số thứ tự, transaction ID hoặc các cơ chế ghi nhận sự kiện phù hợp.

## 12. Bùng nổ trạng thái và nghệ thuật trừu tượng hóa

Một mô hình có thể nhỏ ở từng thành phần nhưng rất lớn khi kết hợp:

- Có \(k\) thành phần, mỗi thành phần có 2 trạng thái độc lập ⇒ có tới \(2^k\) cấu hình tổ hợp.
- Một biến 32 bit có \(2^{32}\) giá trị khả dĩ, trước cả khi xét bộ đếm chương trình.
- Hai luồng có nhiều bước sẽ tạo ra nhiều **thứ tự xen kẽ** khác nhau.
- Thông điệp đang truyền, hàng đợi, dữ liệu dùng chung và thời hạn chờ có thể làm tăng số cấu hình rất nhanh.

Hiện tượng này gọi là **state-space explosion**. Không phải lúc nào cũng có thể liệt kê mọi trạng thái để kiểm chứng trực tiếp.

### 12.1. Giảm chi tiết nhưng giữ thuộc tính cần xét

Nếu cần kiểm tra “tài khoản có quyền hay không”, có thể trừu tượng hóa hàng nghìn người dùng thành hai loại AUTHORIZED và UNAUTHORIZED. Nếu cần kiểm tra race condition, phải giữ lại thông tin đủ để phân biệt các thao tác đọc/ghi đồng thời, thay vì gộp mọi thao tác thành một bước nguyên tử không có căn cứ.

Một vài kỹ thuật thường gặp:

- **Abstraction:** Gom nhiều trạng thái cụ thể vào một trạng thái trừu tượng theo thuộc tính cần xét.
- **Symmetry reduction:** Khai thác các thành phần tương tự nhau có thể hoán đổi mà không làm đổi thuộc tính.
- **Partial-order reduction:** Bỏ một số cách xen kẽ tương đương khi các thao tác độc lập theo điều kiện đã chứng minh.
- **Bounded exploration:** Chỉ duyệt đến số bước, số đối tượng hoặc giới hạn dữ liệu xác định; kết quả chỉ có giá trị trong phạm vi giới hạn.
- **Symbolic model checking:** Biểu diễn tập trạng thái và chuyển bằng công thức hoặc cấu trúc ký hiệu thay vì liệt kê từng cấu hình.

### 12.2. Tránh kết luận sai từ mô hình trừu tượng

Một mô hình **xấp xỉ trên (over-approximation)** có thể bao gồm cả hành vi không thực sự có ở hệ cụ thể. Nếu kiểm chứng được rằng *không có trạng thái lỗi* trong mô hình xấp xỉ trên được xây dựng đúng, kết luận an toàn có thể chuyển sang hệ thật theo quan hệ trừu tượng phù hợp. Nhưng một vết lỗi trong mô hình ấy có thể chỉ là **phản ví dụ giả (spurious counterexample)** và cần tinh chỉnh.

Ngược lại, mô hình chỉ chứa **một phần các vết có thể xảy ra** (xấp xỉ dưới) có thể tìm được lỗi thực khi vết được mô phỏng đúng, nhưng việc không thấy lỗi trong mẫu hạn chế **không chứng minh toàn hệ an toàn**.

Vì vậy, mô hình không chỉ cần dễ hiểu; cần ghi rõ **nó giữ và bỏ qua những gì**, cùng mối liên hệ giữa những kết luận từ mô hình và hệ thống được mô hình hóa.

## 13. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

Hệ chuyển trạng thái không chỉ là công cụ lý thuyết. Nó giúp thiết kế hành vi của những hệ thống mà một hành động riêng lẻ không giải thích hết kết quả.

### 13.1. Vòng đời tiến trình và bộ lập lịch hệ điều hành

Một mô hình giáo dục đơn giản của tiến trình:

~~~text
          cấp CPU
 READY -----------------> RUNNING
   ^                        |
   |                        | chờ I/O
   |                        v
   +----- I/O xong ------ WAITING
   ^
   |
   +---------- RUNNING bị thu hồi CPU

RUNNING -----------------> TERMINATED
          hoàn thành
~~~

Các sự kiện như “được cấp CPU”, “hết lượng thời gian”, “yêu cầu I/O” và “I/O hoàn tất” có thể là **nhãn cạnh**. Trong một hệ điều hành thật, còn có nhiều trạng thái và quy tắc khác, tùy mô hình tiến trình/luồng và cơ chế lập lịch.

Mô hình này hữu ích để trả lời:

- Tại sao tiến trình có thể **READY** nhưng chưa **RUNNING**?
- Một tiến trình ở **WAITING** có tiêu thụ CPU liên tục hay đang đợi sự kiện?
- Quy tắc nào khiến tiến trình đi từ RUNNING về READY?
- Hai tiến trình có thể cùng ở RUNNING không? Câu trả lời phụ thuộc số lõi CPU và mức trừu tượng mô hình.

Nếu chỉ lưu nhãn READY/RUNNING, ta không thể suy ra tính công bằng hay thời gian phản hồi. Để phân tích starvation, cần thêm thông tin về ưu tiên, bộ lập lịch, thời gian chờ hoặc quy tắc công bằng.

### 13.2. Giao thức mạng như một máy trạng thái

Một dịch vụ có thể dùng mô hình giao tiếp tối giản:

~~~text
DISCONNECTED --connect--> CONNECTING
CONNECTING   --success--> CONNECTED
CONNECTING   --timeout--> FAILED
CONNECTED    --close----> CLOSED
CONNECTED    --network-error--> FAILED
~~~

Ở đây, **lỗi timeout là một chuyển được quy định** và không cần khiến hệ thống “không xác định”. Tuy nhiên, mô hình gọn này không mô tả đầy đủ các trạng thái TCP hoặc mọi cách xử lý retry. Nếu cần kiểm chứng việc nhận thông điệp đúng một lần, ta còn phải biểu diễn mã định danh thông điệp, khả năng lặp, bộ đệm, phía gửi và phía nhận.

Một trạng thái chung cho hai bên có thể là:

\[
(\text{clientState},\text{serverState},
\text{messagesInFlight},\text{retryCount}).
\]

Nếu bỏ thành phần **messagesInFlight**, ta có thể vô tình suy ra rằng một thông điệp gửi đi được bên kia nhận ngay lập tức, trong khi mạng có độ trễ, mất gói hoặc nhận trùng. Đây là ví dụ cho thấy **chọn cấu hình quyết định sức mô tả**.

### 13.3. Giao dịch cơ sở dữ liệu và bất biến nghiệp vụ

Giả sử hệ đặt hàng cho phép một đơn đi từ CREATED sang CONFIRMED, rồi sang SHIPPED; hoặc từ CREATED sang CANCELLED:

~~~text
 CREATED --thanh toán hợp lệ--> CONFIRMED --gửi hàng--> SHIPPED
    |
    +--------hủy đơn---------> CANCELLED
~~~

Yêu cầu an toàn: **đơn đã hủy không được tự chuyển sang trạng thái đã gửi**, và **đơn chỉ được xác nhận khi việc thanh toán đã được xác minh theo quy tắc nghiệp vụ**.

Chỉ lưu biến trạng thái của đơn là chưa đủ nếu quy tắc còn phụ thuộc vào thanh toán, tồn kho và giao dịch đồng thời. Khi đó trạng thái trừu tượng có thể là:

\[
s=(\text{orderPhase},\text{paymentStatus},
\text{stockAvailable},\text{version}).
\]

Một quy tắc chuyển xác nhận có thể yêu cầu điều kiện bảo vệ (*guard*):

\[
\text{orderPhase}=\mathrm{CREATED}
\ \land\
\text{paymentStatus}=\mathrm{VERIFIED}
\ \land\
\text{stockAvailable}>0.
\]

Nếu điều kiện đúng, một thao tác nhất quán có thể cập nhật orderPhase và phần tồn kho tương ứng. Trong triển khai thực tế, phải quy định rõ mức **nguyên tử** của các cập nhật, ràng buộc DB, giao dịch và cách xử lý dịch vụ ngoài (thanh toán không nhất thiết nằm trong cùng giao dịch DB). Hai yêu cầu đồng thời có thể khiến một phép kiểm tra–ghi tách rời bị sai, dù mô hình một tiến trình đơn lẻ nhìn có vẻ đúng.

### 13.4. Từ mô hình đến log và giám sát

Có thể gắn một ID cho từng thực thể (đơn hàng, phiên kết nối, tác vụ) và ghi các chuyển quan trọng kèm phiên bản dữ liệu, thời điểm và kết quả. Nếu bộ giám sát thấy một chuyển không được phép, hệ thống có thể cảnh báo để điều tra.

Tuy nhiên, một log thiếu sự kiện hoặc bị ghi lệch thứ tự có thể tạo ra vết không tương ứng với thực thi. Cần phân biệt **vết lý thuyết**, **vết quan sát được** và **lịch sử dữ liệu đã được xác nhận**. Đối với hệ thống phân tán, thứ tự nhân quả và tính nhất quán của nguồn log đôi khi quan trọng hơn việc sắp xếp sự kiện theo timestamp.

## 14. Quy trình xây một hệ chuyển trạng thái cho bài toán mới

**Bước 1 — Phát biểu mục tiêu.** Cần tính một kết quả, nhận dạng một chuỗi, điều phối tác vụ hay duy trì một dịch vụ? Đầu vào và đầu ra hoặc tiêu chí chấp nhận là gì?

**Bước 2 — Xác định ranh giới và giả định.** Những tác nhân nào thuộc hệ, điều kiện nào thuộc môi trường? Thời gian, đồng thời, lỗi mạng và tràn số có được xét không? Không tự ý giả định “mọi thao tác nguyên tử” nếu bài toán không cho phép.

**Bước 3 — Chọn trạng thái đủ thông tin.** Viết cấu hình và giải thích từng thành phần. Nếu hai cấu hình có cùng thông tin đã giữ nhưng cần hành vi khác nhau, mô hình có thể đang thiếu thành phần.

**Bước 4 — Đặt trạng thái ban đầu và kết quả.** Quy định miền đầu vào, tập trạng thái ban đầu, trạng thái thành công, trạng thái lỗi và cách quan sát kết quả. Phân biệt trạng thái không còn chuyển với trạng thái chấp nhận.

**Bước 5 — Liệt kê quy tắc chuyển và điều kiện.** Mỗi quy tắc nên nêu: từ trạng thái nào, điều kiện nào cho phép chuyển, dữ liệu nào thay đổi, sang trạng thái nào và có tác động phụ nào. Nếu gắn nhãn, làm rõ sự kiện hoặc lệnh tương ứng.

**Bước 6 — Thử vết nhỏ và trường hợp biên.** Kiểm tra đầu vào rỗng, giá trị 0, lần thử lại, lỗi từng phần, đường đi tới lỗi và chu trình. Với chương trình tính toán, thử những đầu vào có thể tính kết quả bằng tay.

**Bước 7 — Phát biểu thuộc tính cần giữ.** Viết bất biến (an toàn), điều kiện dừng hoặc tiến triển, quy tắc về quyền truy cập, số tài nguyên và các kết quả mong đợi.

**Bước 8 — Chứng minh hoặc khám phá.** Dùng quy nạp và hàm giảm cho vòng lặp; BFS/DFS hoặc model checking cho hệ hữu hạn; phân tích phi tất định, công bằng và các vết không thuận lợi khi có đồng thời.

**Bước 9 — Đối chiếu với chương trình thật.** Định nghĩa mỗi bước lý thuyết tương ứng với thao tác nào trong mã hoặc hệ thống. Kiểm tra giả định về nguyên tử, kiểu số, khả năng lưu bền, timeout và biến đổi dữ liệu.

**Bước 10 — Cập nhật mô hình khi yêu cầu đổi.** Thêm sự kiện, trạng thái lỗi hoặc dữ liệu cần thiết; kiểm chứng lại các bất biến. Một mô hình phù hợp với phiên bản cũ chưa chắc còn đúng khi thêm retry, cache, nhiều tiến trình hoặc trạng thái mới.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao chưa chính xác | Cách hiểu đúng |
| --- | --- | --- |
| “Trạng thái chỉ là giá trị biến” | Vị trí lệnh, dữ liệu đầu vào, đầu ra hoặc bộ nhớ có thể quyết định bước sau | Trạng thái phải chứa đủ thông tin ảnh hưởng chuyển |
| “Chuyển trạng thái luôn mất một đơn vị thời gian thực” | Bước là đơn vị logic do mô hình chọn | Muốn phân tích thời gian cần mô hình chi phí hoặc đồng hồ |
| “Không có cạnh ra là thành công” | Có thể là lỗi hoặc deadlock | Phân biệt tập kết thúc hợp lệ và trạng thái bị kẹt |
| “Hệ phi tất định nghĩa là chương trình dùng số ngẫu nhiên” | Phi tất định có thể mô tả lịch trình, môi trường hoặc trừu tượng | Nhiều khả năng chuyển không đồng nghĩa ngẫu nhiên |
| “Một vết đúng chứng minh chương trình đúng” | Các đầu vào hoặc lịch trình khác có thể sai | Cần chứng minh cho miền đầu vào và mọi vết liên quan |
| “Bất biến đúng ở đầu vòng lặp phải đúng sau mọi lệnh” | Bất biến có thể chỉ được duy trì tại vị trí L1 | Ghi rõ điểm kiểm tra và chứng minh bảo toàn qua một lượt |
| “Có bất biến thì chương trình sẽ dừng” | Bất biến không loại trừ vòng lặp vô hạn | Chứng minh thêm bằng hàm biến thiên hoặc lập luận tiến triển |
| “DFA chấp nhận ngay khi đi vào trạng thái chấp nhận” | Có thể còn ký hiệu đầu vào làm đổi trạng thái | Với DFA, quyết định sau khi đọc hết chuỗi |
| “Không tìm thấy lỗi nghĩa là không thể có lỗi” | Duyệt có thể thiếu trạng thái, vết hoặc mô hình sai | Nêu rõ phạm vi khám phá và độ trung thực của mô hình |
| “Mô hình mạnh hơn luôn tốt hơn” | Mô hình phức tạp làm tăng chi phí chứng minh và kiểm thử | Chọn mức trừu tượng vừa đủ với câu hỏi cần trả lời |

## 16. Bài tập và lời giải có hướng dẫn

### Bài tập 1 — Mô tả phép tính đếm ngược

Đặt \(S=\{0,1,2,3\}\), trạng thái ban đầu là 3, quy tắc \(x\to x-1\) khi \(x>0\), trạng thái kết thúc là 0. Viết quan hệ chuyển và vết từ ban đầu.

**Đáp án:** Quan hệ gồm \((3,2),(2,1),(1,0)\). Vết là \(3\to2\to1\to0\). Có ba bước, kết thúc tại 0. Mỗi trạng thái có tối đa một bước ra nên hệ tất định.

### Bài tập 2 — Tìm bất biến của vòng lặp

Chương trình bắt đầu với \(x=0\), \(y=10\), và lặp khi \(x<10\): tăng \(x\) thêm 1 rồi giảm \(y\) đi 1. Hãy tìm một bất biến tại đầu vòng lặp và chứng minh dừng.

**Gợi ý:** \(x+y=10\) và \(0\leq x\leq10\). Sau một lượt, \(x'=x+1\), \(y'=y-1\), nên tổng vẫn 10. Hàm giảm \(V=10-x\) là số nguyên không âm và giảm 1 sau mỗi lượt có thân vòng lặp. Chương trình dừng khi \(x=10,y=0\).

### Bài tập 3 — Khả đạt và tính an toàn

Một hệ có các cạnh:

~~~text
START -> READY
READY -> DONE
READY -> ERROR
DONE  -> (không có cạnh ra)
ERROR -> (không có cạnh ra)
~~~

Đặt \(I=\{START\}\), \(Bad=\{ERROR\}\). Hệ có bảo đảm “không bao giờ tới ERROR” không?

**Đáp án:** Không. Vết \(START\to READY\to ERROR\) là một phản ví dụ. Việc tồn tại vết \(START\to READY\to DONE\) không xóa bỏ khả năng tới ERROR.

### Bài tập 4 — Mô hình đọc chuỗi nhị phân

Dùng DFA ở mục 8 để kiểm tra các chuỗi rỗng, 111 và 1100.

**Đáp án:** Chuỗi rỗng được chấp nhận vì ở \(E\) và chưa đọc bit 1 nào. Chuỗi 111 có ba bit 1 nên kết thúc ở \(O\), bị từ chối. Chuỗi 1100 có hai bit 1 nên kết thúc ở \(E\), được chấp nhận. Khi tính kết quả phải đợi **đọc hết chuỗi**.

### Bài tập 5 — Tìm lỗi do xen kẽ

Hai luồng độc lập cùng thực hiện “đọc \(x\), cộng 1, ghi lại”. Ban đầu \(x=5\). Hãy đưa ra một lịch trình khiến giá trị cuối là 6 thay vì 7.

**Gợi ý:** A đọc 5; B đọc 5; A cộng thành 6; B cộng thành 6; A ghi 6; B ghi 6. Cả hai luồng “đã thực hiện phép tăng” nhưng kết quả có **lost update** vì thiếu nguyên tử. Có thể dùng khóa, thao tác atomic hoặc giao dịch phù hợp.

### Bài tập 6 — Thiết kế máy trạng thái đơn hàng

Yêu cầu: đơn hàng bắt đầu ở CREATED; nếu thanh toán được xác minh thì sang CONFIRMED; người dùng chỉ được hủy trước khi CONFIRMED; sau khi giao hàng sang SHIPPED. Hãy xác định các trạng thái, nhãn chuyển, trạng thái nào được phép kết thúc, và ít nhất hai bất biến cần kiểm tra.

**Gợi ý đáp án:** Có thể dùng các trạng thái CREATED, CONFIRMED, SHIPPED, CANCELLED; chuyển CREATED → CONFIRMED cần điều kiện paymentVerified; CREATED → CANCELLED khi yêu cầu hủy hợp lệ; CONFIRMED → SHIPPED khi có xác nhận giao hàng. Bất biến 1: không có đường chuyển từ CANCELLED đến SHIPPED. Bất biến 2: không đạt tới CONFIRMED qua một chuyển hợp lệ nếu paymentVerified chưa đúng. Muốn kiểm chứng bất biến 2 cần đưa paymentVerified vào **trạng thái** hoặc định nghĩa rõ điều kiện của chuyển gắn nhãn; chỉ vẽ bốn ô tên giai đoạn là chưa đủ.

### Bài tập 7 — Phân biệt big-step và small-step

Cho biểu thức \((2+3)\times4\). Viết một vết small-step theo quy tắc tính phép cộng trước, rồi phát biểu kết quả big-step.

**Đáp án:** Vết \((2+3)\times4 \to 5\times4 \to20\). Big-step viết \(\langle(2+3)\times4,\sigma\rangle\Downarrow20\), với giả định phép nhân và phép cộng số nguyên thông thường.

### Bài tập 8 — Giới hạn của khám phá hữu hạn

Một hệ đếm bắt đầu từ 0, có quy tắc \(x\to x+1\) cho mọi số tự nhiên. Nếu duyệt tới độ sâu 100 bước mà không thấy trạng thái lỗi, có thể khẳng định lỗi không bao giờ xảy ra không?

**Đáp án:** Không. Hệ có vô hạn trạng thái, và lỗi có thể chỉ xuất hiện ở \(x=101\) hoặc lớn hơn. Duyệt có giới hạn cung cấp bằng chứng trong phạm vi đã khảo sát. Để chứng minh không bao giờ có lỗi phải dùng lập luận bất biến hoặc kỹ thuật kiểm chứng có khả năng bao phủ tất cả trạng thái liên quan.

## 17. Tóm tắt và định hướng học tiếp

Một **hệ chuyển trạng thái** mô tả phép tính bằng các thành phần \(S\), \(I\) và quan hệ \(\to\), có thể bổ sung nhãn hành động và trạng thái kết thúc. **Cấu hình** cho biết chương trình ở đâu và có dữ liệu gì; **vết** cho biết nó đã đi qua những bước nào; **khả đạt** và các bất biến giúp hỏi những trạng thái nào có thể xảy ra hoặc không thể xảy ra.

Ở cấp chương trình, **small-step** mô tả các biến đổi trung gian, còn **big-step** tóm tắt kết quả cuối khi phép tính hoàn tất. Chứng minh **tính đúng bộ phận** dựa vào bất biến và hậu điều kiện; chứng minh **tính dừng** cần thêm lập luận tiến triển. Với đa luồng và môi trường không xác định, phải xem xét **nhiều vết**, thay vì chỉ một đường đi thuận lợi.

Từ bộ đếm, vòng lặp, DFA tới máy Turing, các mô hình khác nhau cho phép nghiên cứu khả năng tính toán và giới hạn của nó. Khi đưa vào thực tế, cùng khung tư duy được dùng để thiết kế vòng đời tiến trình, giao thức mạng và giao dịch cơ sở dữ liệu, đồng thời buộc ta xác định điều gì là nguyên tử, cái gì có thể lỗi, tài nguyên nào bị giới hạn và thuộc tính nào cần bảo đảm.

**Thói quen quan trọng nhất:** trước khi khẳng định “chương trình đúng”, hãy hỏi **trạng thái gồm những gì, bước chuyển nào được phép, vết nào có thể xảy ra và bằng chứng nào bảo đảm kết quả**. Đó là cầu nối giữa logic toán học, thuật toán và kỹ nghệ các hệ thống máy tính đáng tin cậy.
