# Đếm cấu hình bằng nhiều phương pháp để đối chiếu

Một bài toán đếm thường không khó ở phép cộng hoặc phép nhân cuối cùng. Khó khăn nằm ở việc xác định một cấu hình là gì, các ràng buộc loại bỏ trường hợp nào và liệu một cách xây dựng có tạo cùng cấu hình nhiều lần hay không.

Trong chương **Mô hình và thực hành** của nền tảng toán học cho khoa học máy tính, bài này dùng cùng một bài toán để đối chiếu liệt kê, chia trường hợp, bao hàm–loại trừ, đa thức sinh và duyệt bằng chương trình. Mục tiêu là rèn khả năng chuyển yêu cầu thành tập hợp hữu hạn, chứng minh phép đếm không thiếu hoặc trùng, rồi kiểm tra kết quả từ các cách nhìn khác nhau.

## 1. Chốt định nghĩa của một cấu hình

Giả sử một công cụ có sáu mô-đun phân biệt:

| Ký hiệu | Mô-đun | Vai trò trong bài toán |
|---|---|---|
| \(A\) | Xác thực | Tùy chọn |
| \(L\) | Ghi log | Tùy chọn |
| \(C\) | Cache | Không được bật đồng thời với \(Q\) |
| \(Q\) | Hàng đợi | Không được bật đồng thời với \(C\) |
| \(S\) | Lưu trữ SQL | Phải có ít nhất một trong \(S,K\) |
| \(K\) | Lưu trữ khóa–giá trị | Phải có ít nhất một trong \(S,K\) |

Yêu cầu cần đếm là:

> Có bao nhiêu cách bật **đúng ba mô-đun**, trong đó có ít nhất một mô-đun lưu trữ và không bật đồng thời cache với hàng đợi?

Các ràng buộc là quy ước của ví dụ để luyện mô hình hóa, không phải khẳng định rằng các thành phần tương ứng luôn xung đột trong hệ thống thực tế.

Một cấu hình được xem là **tập con** của:

\[
U=\{A,L,C,Q,S,K\}.
\]

Mỗi mô-đun xuất hiện tối đa một lần. Thứ tự viết không quan trọng: \(\{A,C,S\}\) và \(\{S,A,C\}\) là cùng một cấu hình. Các mô-đun có nhãn khác nhau nên \(\{A,C,S\}\) và \(\{L,C,S\}\) là hai cấu hình khác nhau.

Tập cấu hình hợp lệ là:

\[
\mathcal V=
\left\{
X\subseteq U:
|X|=3,\;
X\cap\{S,K\}\neq\varnothing,\;
\{C,Q\}\nsubseteq X
\right\}.
\]

Ta cần tìm \(|\mathcal V|\).

Cũng có thể mô hình hóa bằng các biến nhị phân \(x_A,\ldots,x_K\in\{0,1\}\):

\[
x_A+x_L+x_C+x_Q+x_S+x_K=3,
\]

\[
x_S+x_K\geq1,
\qquad
x_C+x_Q\leq1.
\]

Cách viết này giúp dịch điều kiện sang mã kiểm tra mà không dựa vào diễn giải mơ hồ như “chọn vài tính năng phù hợp”.

## 2. Phép đếm đúng cần bảo đảm điều gì?

Một cách đếm có thể được xem là tạo ra các mô tả cho cấu hình. Muốn số mô tả bằng số cấu hình hợp lệ, cần ba điều:

1. **Hợp lệ:** mỗi đối tượng được đếm thỏa mọi ràng buộc.
2. **Đầy đủ:** mỗi cấu hình hợp lệ đều xuất hiện.
3. **Duy nhất:** mỗi cấu hình chỉ xuất hiện một lần.

Trong ngôn ngữ tập hợp, nếu dựng ánh xạ từ các lựa chọn trung gian sang \(\mathcal V\), ta cần chứng minh ánh xạ đó là song ánh. Nếu nó chỉ toàn ánh, một cấu hình có thể bị đếm nhiều lần. Nếu nó chỉ đơn ánh, ta có thể đang bỏ sót cấu hình.

Hai nguyên lý thường dùng:

- **Quy tắc cộng:** chia tập cần đếm thành các phần đôi một rời nhau và phủ hết tập, rồi cộng số phần tử.
- **Quy tắc nhân:** xây dựng đối tượng bằng một dãy lựa chọn; số lựa chọn ở mỗi bước phải được xác định phù hợp với các bước trước. Trường hợp tích đơn giản áp dụng khi mỗi tổ hợp lựa chọn giữa các nhóm đều hợp lệ và tạo đúng một đối tượng.

Không phải cứ thấy hai điều kiện là có thể nhân hai con số. Điều kiện phụ thuộc nhau có thể khiến một tổ hợp lựa chọn không hợp lệ hoặc được tạo nhiều lần.

## 3. Cách 1: Liệt kê trực tiếp trên một không gian nhỏ

Với sáu mô-đun và chỉ chọn ba, ta có thể ghi đầy đủ danh sách hợp lệ:

```text
{A, L, S}   {A, C, S}   {A, Q, S}   {L, C, S}   {L, Q, S}
{A, L, K}   {A, C, K}   {A, Q, K}   {L, C, K}   {L, Q, K}
{A, S, K}   {L, S, K}   {C, S, K}   {Q, S, K}
```

Có 14 cấu hình trong danh sách. Mỗi cấu hình đều có ba phần tử, có \(S\) hoặc \(K\), và không có cả \(C,Q\).

Để danh sách là một chứng minh, ta còn cần giải thích tính đầy đủ. Mọi cấu hình hợp lệ chứa:

- Chỉ \(S\) trong nhóm lưu trữ;
- Chỉ \(K\) trong nhóm lưu trữ;
- Hoặc cả \(S,K\).

Ba nhóm này rời nhau. Danh sách đã liệt kê mọi cách bổ sung các mô-đun còn lại ở từng nhóm. Đây cũng chính là cầu nối sang cách đếm bằng chia trường hợp.

Liệt kê hữu ích để tạo ví dụ kiểm tra và tìm phản ví dụ cho công thức. Khi số mô-đun lớn, danh sách dài nhanh; ta cần một lập luận có cấu trúc hơn.

## 4. Cách 2: Chia theo số mô-đun lưu trữ

Đặt \(d=|X\cap\{S,K\}|\). Vì cần ít nhất một mô-đun lưu trữ nên \(d\in\{1,2\}\).

### 4.1. Trường hợp có đúng một mô-đun lưu trữ

Có:

\[
\binom21=2
\]

cách chọn mô-đun lưu trữ. Ta còn cần chọn hai mô-đun từ \(\{A,L,C,Q\}\), nhưng không được chọn cặp \(\{C,Q\}\).

Số cặp hợp lệ là:

\[
\binom42-1=6-1=5.
\]

Cụ thể, năm cặp là \(\{A,L\}\), \(\{A,C\}\), \(\{A,Q\}\), \(\{L,C\}\), \(\{L,Q\}\).

Mỗi lựa chọn lưu trữ có thể ghép với cả năm cặp này và tạo đúng một cấu hình. Vì vậy trường hợp này có:

\[
2\times5=10
\]

cấu hình.

### 4.2. Trường hợp có cả hai mô-đun lưu trữ

Sau khi chọn \(S,K\), chỉ còn chọn thêm một mô-đun từ \(\{A,L,C,Q\}\). Có:

\[
\binom41=4
\]

cách. Chọn một phần tử không thể tạo xung đột \(C,Q\).

### 4.3. Cộng hai trường hợp

Hai trường hợp không giao nhau vì số mô-đun lưu trữ khác nhau. Chúng phủ hết mọi cấu hình hợp lệ. Do đó:

\[
|\mathcal V|
=2\left(\binom42-1\right)+\binom41
=10+4=14.
\]

Lập luận này cho thấy rõ tại sao có phép nhân trong trường hợp đầu và phép cộng ở bước cuối. Đây là phần quan trọng hơn việc chỉ viết biểu thức \(2\times5+4\).

## 5. Cách 3: Đếm tất cả rồi loại bằng bao hàm–loại trừ

### 5.1. Chọn không gian nền

Gọi:

\[
\Omega=\{X\subseteq U:|X|=3\}.
\]

Chưa xét hai ràng buộc nội dung, có:

\[
|\Omega|=\binom63=20.
\]

Định nghĩa hai tập cấu hình sai:

- \(F\): không có mô-đun lưu trữ nào.
- \(G\): có cả \(C,Q\).

Khi đó:

\[
\mathcal V=\Omega\setminus(F\cup G).
\]

Theo bao hàm–loại trừ:

\[
|\mathcal V|
=|\Omega|-|F|-|G|+|F\cap G|.
\]

### 5.2. Tính từng thành phần

Không có lưu trữ nghĩa là chọn ba từ \(\{A,L,C,Q\}\):

\[
|F|=\binom43=4.
\]

Có cả \(C,Q\) nghĩa là cố định hai mô-đun này và chọn thêm một từ \(\{A,L,S,K\}\):

\[
|G|=\binom41=4.
\]

Vừa không có lưu trữ, vừa có cả \(C,Q\), phần tử thứ ba chỉ có thể là \(A\) hoặc \(L\):

\[
F\cap G=\{\{A,C,Q\},\{L,C,Q\}\},
\qquad |F\cap G|=2.
\]

Suy ra:

\[
|\mathcal V|=20-4-4+2=14.
\]

### 5.3. Vì sao phải cộng lại giao?

Mỗi cấu hình trong \(F\cap G\) nằm trong số 20 ban đầu nhưng bị trừ ở cả \(|F|\) và \(|G|\). Tổng đóng góp tạm thời của nó là \(1-1-1=-1\), trong khi cấu hình sai phải đóng góp 0. Cộng lại một lần sửa hệ số thành \(1-1-1+1=0\).

Nếu chỉ viết \(20-4-4=12\), ta đã loại quá nhiều. Sai số 2 chính là số cấu hình vi phạm đồng thời cả hai điều kiện.

Với nhiều điều kiện sai hơn, cần xét cả giao của ba, bốn hoặc nhiều tập. Không được dừng ở các giao đôi nếu những giao bậc cao có thể khác rỗng.

## 6. Cách 4: Mã hóa lựa chọn bằng đa thức sinh

### 6.1. Số mũ ghi số mô-đun được chọn

Ta dùng biến hình thức \(x\). Hệ số của \(x^j\) ghi số cách chọn \(j\) mô-đun trong một nhóm.

- Mô-đun \(A\) tùy chọn: \(1+x\).
- Mô-đun \(L\) tùy chọn: \(1+x\).
- Nhóm \(C,Q\) chỉ cho phép không chọn, chọn \(C\), hoặc chọn \(Q\): \(1+2x\).
- Nhóm \(S,K\) phải chọn ít nhất một: \(2x+x^2\).

Trong \(1+2x\), hệ số 2 nói rằng có hai lựa chọn khác nhau cùng chọn một mô-đun. Chúng không bị đồng nhất thành một cấu hình chỉ vì có cùng số phần tử.

Các nhóm mô-đun rời nhau và mọi cách ghép lựa chọn hợp lệ giữa chúng đều được phép. Vì vậy đa thức cho toàn bộ cấu hình thỏa hai ràng buộc nội dung là:

\[
P(x)=(1+x)^2(1+2x)(2x+x^2).
\]

Điều kiện “đúng ba mô-đun” được xử lý bằng cách lấy hệ số của \(x^3\), ký hiệu \([x^3]P(x)\).

### 6.2. Khai triển và đọc kết quả

Trước hết:

\[
(1+x)^2(1+2x)
=(1+2x+x^2)(1+2x)
=1+4x+5x^2+2x^3.
\]

Nhân với nhóm lưu trữ:

\[
P(x)=2x+9x^2+14x^3+9x^4+2x^5.
\]

Do đó:

\[
|\mathcal V|=[x^3]P(x)=14.
\]

Có thể nhìn riêng hệ số bậc ba:

\[
[x^3]P(x)=5\times2+4\times1=14.
\]

Hai số hạng tương ứng với hai mô-đun không phải lưu trữ cộng một lưu trữ, hoặc một mô-đun không phải lưu trữ cộng hai lưu trữ. Đây là cùng cấu trúc với cách chia trường hợp, được thể hiện bằng phép nhân đa thức.

### 6.3. Một lần đếm cho nhiều kích thước

Đa thức còn cung cấp cả bảng:

| Số mô-đun được bật | Số cấu hình hợp lệ |
|---:|---:|
| 0 | 0 |
| 1 | 2 |
| 2 | 9 |
| 3 | 14 |
| 4 | 9 |
| 5 | 2 |
| 6 | 0 |

Tổng các hệ số bằng \(P(1)\):

\[
P(1)=2^2\times3\times3=36.
\]

Đây là số cấu hình khi bỏ điều kiện đúng ba mô-đun nhưng vẫn giữ hai ràng buộc nội dung. Nó khác với 14 vì đang đếm một tập khác.

Hai đầu bảng cũng có giải thích trực tiếp: không thể chọn 0 vì thiếu lưu trữ; không thể chọn cả 6 vì khi ấy có cả \(C,Q\).

## 7. Từ đa thức sinh đến quy hoạch động

Nếu có nhiều nhóm lựa chọn, không cần khai triển biểu thức bằng tay. Đặt `dp[j]` là số cách chọn tổng cộng \(j\) mô-đun sau khi xử lý một số nhóm.

Nếu nhóm tiếp theo có \(a_t\) cách chọn \(t\) mô-đun, chuyển trạng thái là:

\[
\operatorname{next}[j+t]
\mathrel{+}=\operatorname{dp}[j]\,a_t.
\]

Khởi tạo `dp[0] = 1`: có đúng một cách chưa chọn gì khi chưa xử lý nhóm nào.

Với ví dụ đang xét:

| Các nhóm đã xử lý | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chưa có nhóm | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| \(A,L\) | 1 | 2 | 1 | 0 | 0 | 0 | 0 |
| Thêm nhóm \(C,Q\) | 1 | 4 | 5 | 2 | 0 | 0 | 0 |
| Thêm nhóm \(S,K\) | 0 | 2 | 9 | 14 | 9 | 2 | 0 |

Bất biến của thuật toán là: sau mỗi hàng, hệ số ở cột \(j\) đếm đúng các lựa chọn hợp lệ từ những nhóm đã xử lý có tổng kích thước \(j\).

Chứng minh bất biến dùng quy nạp theo số nhóm. Mỗi cấu hình sau bước mới được tách duy nhất thành cấu hình từ các nhóm cũ và lựa chọn từ nhóm mới. Sự tách duy nhất bảo đảm phép chuyển không đếm trùng.

Quy hoạch động này thực chất thực hiện phép nhân đa thức bằng các hệ số. Vì dùng cùng phân nhóm, nó kiểm tra tốt thao tác tính nhưng không hoàn toàn độc lập với lập luận đa thức sinh: nếu cả hai cùng mô hình hóa sai một ràng buộc, chúng có thể cùng cho một đáp án sai.

## 8. Cách 5: Duyệt mọi tập con bằng mặt nạ bit

Với sáu mô-đun, không gian mọi tập con có:

\[
2^6=64
\]

phần tử. Ta có thể dùng một số nguyên sáu bit để biểu diễn tập con. Bit bằng 1 nghĩa là mô-đun tương ứng được bật.

Ví dụ Java:

```java
static int countConfigurations(int requiredSize) {
    if (requiredSize < 0 || requiredSize > 6) {
        throw new IllegalArgumentException("Size must be between 0 and 6");
    }

    final int C = 1 << 2;
    final int Q = 1 << 3;
    final int S = 1 << 4;
    final int K = 1 << 5;
    // Bit 0 is A; bit 1 is L.

    int count = 0;
    for (int mask = 0; mask < (1 << 6); mask++) {
        if (Integer.bitCount(mask) != requiredSize) {
            continue;
        }

        boolean hasStorage = (mask & (S | K)) != 0;
        boolean hasConflict = (mask & C) != 0 && (mask & Q) != 0;

        if (hasStorage && !hasConflict) {
            count++;
        }
    }
    return count;
}
```

Các giá trị mong đợi để đối chiếu:

```text
requiredSize:  0  1  2   3  4  5  6
count:        0  2  9  14  9  2  0
```

Lý do phép duyệt không đếm trùng là mỗi tập con của sáu mô-đun có đúng một mặt nạ sáu bit. Mọi mặt nạ từ 0 đến 63 đều được xét đúng một lần, nên không bỏ sót tập con. Các điều kiện sau đó lọc theo chính định nghĩa tập \(\mathcal V\).

Điều kiện:

```java
(mask & (S | K)) != 0
```

nghĩa là có **ít nhất một** bit lưu trữ. Nếu thay bằng:

```java
(mask & (S | K)) == (S | K)
```

ta đã đổi yêu cầu thành phải có **cả hai** mô-đun lưu trữ. Chương trình vẫn chạy nhưng đang đếm bài toán khác.

Với \(m\) mô-đun, có \(2^m\) tập con. Nếu mỗi tập con được kiểm tra bằng cách đọc tối đa \(m\) thành phần, thời gian có thể là \(O(m2^m)\); với các phép bit cố định trong ví dụ nhỏ, phần kiểm tra mỗi mặt nạ có chi phí hằng theo mô hình thao tác đang dùng. Duyệt toàn bộ thích hợp để đối chiếu trên trường hợp nhỏ, không phải luôn là phương án cho quy mô lớn.

Không nên mở rộng `1 << m` của Java một cách máy móc sang mọi \(m\): kiểu số, quy tắc dịch bit và miền biểu diễn cần được xem xét riêng. Ví dụ này cố định \(m=6\), nên không gặp vấn đề đó.

## 9. Đối chiếu có giá trị khi hiểu các phương pháp dùng chung điều gì

Ta đã nhận được cùng kết quả:

| Phương pháp | Cấu trúc chính | Kết quả |
|---|---|---:|
| Liệt kê | Ghi mọi tập hợp hợp lệ | 14 |
| Chia trường hợp | Một hoặc hai mô-đun lưu trữ | 14 |
| Bao hàm–loại trừ | Tất cả trừ hợp các tập sai | 14 |
| Đa thức sinh | Lấy hệ số bậc ba của tích nhóm | 14 |
| Duyệt mặt nạ | Kiểm tra vị từ trên mọi tập con | 14 |

Sự thống nhất tăng độ tin cậy vì các cách tính bộc lộ các lỗi khác nhau:

- Liệt kê làm lộ cấu hình bị bỏ quên hoặc xuất hiện hai lần.
- Chia trường hợp làm lộ việc các nhóm chưa phủ hết hoặc chưa rời nhau.
- Bao hàm–loại trừ làm lộ giao của các điều kiện vi phạm.
- Đa thức sinh làm lộ việc điều kiện kích thước bị quên.
- Duyệt bằng chương trình giúp kiểm tra toàn bộ không gian nhỏ theo một vị từ cụ thể.

Tuy nhiên, tất cả vẫn có thể dùng chung một hiểu nhầm của đề bài. Nếu ngay từ đầu hiểu sai “ít nhất một” thành “đúng một”, nhiều cách đếm vẫn có thể thống nhất trên cùng mô hình sai.

Vì vậy cần đối chiếu ở hai mức: **mô hình có đúng yêu cầu không**, rồi **các phép đếm có đúng mô hình không**. Một con số giống nhau không thay thế việc đọc lại định nghĩa của cấu hình.

## 10. Các lỗi thường gặp và cách nhận ra

### 10.1. Nhầm tổ hợp với chỉnh hợp

\(\binom63\) đếm các tập con ba phần tử. Nếu ba vị trí có thứ tự và mọi hoán vị đều được phép, số bộ có thứ tự tương ứng với 14 tập hợp lệ là:

\[
14\times3!=84.
\]

Nhưng 84 không phải đáp án của bài toán cấu hình ban đầu vì thứ tự bật không được xem là khác nhau. Chỉ nhân \(3!\) khi thực sự có ba vị trí phân biệt và mỗi tập hợp tạo đúng \(3!\) đối tượng cần đếm.

### 10.2. Chọn một phần tử bắt buộc rồi vô tình đếm trùng

Một cách làm hấp dẫn là:

> Chọn một lưu trữ trước, rồi chọn thêm hai mô-đun từ năm mô-đun còn lại.

Số mô tả thu được là \(2\binom52=20\), nhưng một cấu hình có cả \(S,K\) được tạo hai lần: chọn \(S\) trước hoặc chọn \(K\) trước. Cấu hình chỉ có một lưu trữ được tạo một lần.

Số lần xuất hiện không đồng đều nên không thể sửa bằng cách chia toàn bộ cho 2. Cách chia theo **đúng một** hoặc **đúng hai** lưu trữ tránh lỗi này ngay từ cấu trúc.

### 10.3. Nhân các lựa chọn khi còn ràng buộc liên nhóm

Tích \((1+x)^2(1+2x)(2x+x^2)\) hợp lệ vì các ràng buộc hiện tại đã được xử lý bên trong từng nhóm rời nhau. Nếu thêm yêu cầu “bật \(A\) thì phải bật \(S\)”, lựa chọn ở nhóm \(A\) phụ thuộc vào lựa chọn lưu trữ. Giữ nguyên tích cũ sẽ cho phép những cấu hình mới bị cấm.

Khi đó cần gộp các nhóm có phụ thuộc, chia trường hợp theo trạng thái liên quan hoặc dùng thuật toán lưu đủ trạng thái để kiểm tra ràng buộc.

### 10.4. Đếm số cách tạo thay cho số đối tượng

Một cấu hình có thể có nhiều lịch sử xây dựng. Trước khi dùng quy tắc nhân, hãy thử trả lời:

> Từ cấu hình cuối cùng, có khôi phục duy nhất các lựa chọn trung gian đã đếm không?

Nếu không, cần xác định số lần mỗi cấu hình được tạo. Chỉ chia cho một hệ số chung khi đã chứng minh mọi cấu hình đều có đúng số cách biểu diễn đó.

## 11. Khi đề bài đổi, hãy sửa mô hình rồi đối chiếu lại

Thêm điều kiện:

\[
A\in X\Longrightarrow S\in X.
\]

Ta vẫn chọn đúng ba mô-đun. Trong 14 cấu hình cũ, các cấu hình có \(A\) nhưng không có \(S\) là:

\[
\{A,L,K\},\quad\{A,C,K\},\quad\{A,Q,K\}.
\]

Vì vậy số cấu hình mới là:

\[
14-3=11.
\]

Có thể kiểm tra bằng đa thức sinh sau khi gộp \(A,S,K\) thành một nhóm:

- Không có \(A\): cho phép \(\{S\}\), \(\{K\}\), \(\{S,K\}\), tạo \(2x+x^2\).
- Có \(A\): phải có \(S\), nên cho phép \(\{A,S\}\), \(\{A,S,K\}\), tạo \(x^2+x^3\).

Đa thức của nhóm gộp là \(2x+2x^2+x^3\). Hai nhóm còn lại là \(L\) và \(C,Q\). Do đó:

\[
P_{\text{mới}}(x)
=(2x+2x^2+x^3)(1+x)(1+2x).
\]

Vì \((1+x)(1+2x)=1+3x+2x^2\), hệ số bậc ba là:

\[
[x^3]P_{\text{mới}}(x)
=2\times2+2\times3+1\times1=11.
\]

Trong chương trình duyệt, có thể thêm kiểm tra tương ứng:

```java
final int A = 1 << 0;
boolean dependencySatisfied = (mask & A) == 0 || (mask & S) != 0;
```

rồi chỉ đếm khi điều kiện này cũng đúng. Phép kéo theo được chuyển thành \(\neg A\lor S\), giúp điều kiện toán học và điều kiện mã nguồn khớp nhau.

Ví dụ này cho thấy đối chiếu không chỉ để xác nhận đáp án cuối. Nó còn giúp nhận ra cấu trúc nào cần thay khi ràng buộc thay đổi.

## 12. Những kiểm tra nhanh trước khi tin vào kết quả

Với bài toán ban đầu, các giới hạn và quan hệ sau là những kiểm tra hữu ích:

1. Có \(\binom63=20\) tập con ba phần tử, nên đáp án phải nằm trong đoạn từ 0 đến 20.
2. Nếu bỏ điều kiện xung đột, số cấu hình có lưu trữ là \(20-\binom43=16\). Thêm điều kiện không thể làm số lượng vượt 16.
3. Nếu bỏ điều kiện lưu trữ, số cấu hình không có cả \(C,Q\) cũng là \(20-4=16\). Đáp án ban đầu không thể lớn hơn số này.
4. Nếu thêm điều kiện \(A\Rightarrow S\), tập mới là tập con của tập cũ, nên số lượng không thể tăng. Kết quả 11 phù hợp quan hệ này.
5. Tổng số cấu hình theo mọi kích thước phải bằng 36, đúng với phép nhân \(4\times3\times3\) giữa ba nhóm lựa chọn hợp lệ.

Các kiểm tra này thường phát hiện sai số lớn hoặc sai hướng. Chúng không đủ để phân biệt mọi đáp án sai: 13 và 14 đều nằm trong nhiều giới hạn trên. Cần kết hợp với phép đếm có chứng minh.

Khi hai phương pháp cho kết quả khác nhau, nên so sánh các **tập hợp mà chúng thực sự đếm**, thay vì chỉ sửa phép tính cuối. Hãy tìm một cấu hình được tính bên này nhưng không được tính bên kia; đối tượng cụ thể đó thường chỉ ra điều kiện bị quên hoặc nguồn đếm trùng.

## 13. Bài tập tự thực hành

### Bài 1: Thay đổi số mô-đun được chọn

Giữ hai ràng buộc ban đầu nhưng chọn đúng hai mô-đun. Hãy đếm bằng chia theo số mô-đun lưu trữ và đối chiếu hệ số \(x^2\) của \(P(x)\).

**Gợi ý:** đúng một lưu trữ cho \(2\times4=8\) cách; cả hai lưu trữ cho 1 cách. Tổng là 9.

### Bài 2: Làm rõ “ít nhất một” và “đúng một”

Nếu thay yêu cầu thành đúng một trong \(S,K\), vẫn chọn đúng ba mô-đun và không có cả \(C,Q\), đáp án là bao nhiêu? Các cấu hình nào bị loại so với bài toán ban đầu?

**Gợi ý:** còn 10 cấu hình. Bốn cấu hình chứa cả \(S,K\) và một trong \(A,L,C,Q\) bị loại.

### Bài 3: Tìm nguyên nhân của đáp án 12

Một người tính \(\binom63-\binom43-4=12\). Hãy chỉ ra chính xác các cấu hình bị trừ hai lần và viết phép sửa.

**Gợi ý:** \(\{A,C,Q\}\) và \(\{L,C,Q\}\) đều không có lưu trữ và có xung đột. Cần cộng lại 2 để được 14.

### Bài 4: Tổng quát hóa một nhóm tùy chọn

Thay \(A,L\) bằng \(r\) mô-đun tùy chọn phân biệt, vẫn giữ hai mô-đun xung đột \(C,Q\) và hai lưu trữ \(S,K\). Hãy lập công thức số cấu hình chọn đúng ba mô-đun.

**Gợi ý:** nếu có đúng một lưu trữ, chọn hai từ \(r+2\) mô-đun còn lại nhưng bỏ cặp \(C,Q\); nếu có cả hai lưu trữ, chọn thêm một từ \(r+2\). Với số nguyên \(r\geq0\):

\[
N(r)=2\left(\binom{r+2}{2}-1\right)+(r+2).
\]

Đa thức sinh tương ứng là:

\[
(1+x)^r(1+2x)(2x+x^2).
\]

Thay \(r=2\) phải thu lại 14. Thay \(r=0\) cho 2 cấu hình là \(\{C,S,K\}\) và \(\{Q,S,K\}\), một trường hợp nhỏ thuận tiện để kiểm tra.

Một lời giải đếm đáng tin cậy cần nêu được đối tượng, ràng buộc, lý do đầy đủ và không trùng. Các phương pháp khác nhau trở thành công cụ đối chiếu hữu ích khi ta hiểu chính xác mỗi phương pháp đang đếm tập nào.
