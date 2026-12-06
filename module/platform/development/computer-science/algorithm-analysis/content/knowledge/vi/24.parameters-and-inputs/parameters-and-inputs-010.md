# Chia đôi không gian tìm kiếm (meet-in-the-middle) và đánh đổi bộ nhớ

Meet-in-the-middle (MITM), hay kỹ thuật chia đôi không gian tìm kiếm, là cách giải một số bài toán tổ hợp bằng cách tách các lựa chọn thành hai nhóm, liệt kê kết quả của từng nhóm rồi ghép hai nửa để tìm lời giải toàn cục. Thay vì duyệt mọi tổ hợp có thể, thuật toán xử lý khoảng \(2^{n/2}\) trạng thái ở mỗi nửa khi có n lựa chọn và chia cân bằng. Đổi lại, nó thường phải lưu một tập kết quả trung gian có kích thước mũ.

Bài toán tổng tập con (*Subset Sum*) là ví dụ tiêu biểu. Cho n số nguyên và mục tiêu T, ta cần xác định có tập con nào có tổng đúng bằng T hay không. Vét cạn trực tiếp xét \(2^n\) tập con. MITM chia các số thành hai nửa, liệt kê tổng tập con của từng nửa, rồi tìm hai tổng có tổng bằng T. Với cách cài đặt chuẩn, thời gian là \(O(n2^{n/2})\) và bộ nhớ là \(O(2^{n/2})\), bỏ qua chi phí số học trên số nguyên có độ dài bit lớn.

MITM không biến một bài toán có không gian nghiệm mũ thành bài toán đa thức. Nó giảm số mũ của phép vét cạn bằng cách tận dụng khả năng ghép các phần độc lập, thường phù hợp khi n ở mức vừa phải nhưng miền giá trị số rất lớn khiến quy hoạch động theo tổng không hiệu quả. Việc chọn MITM hay một phương pháp khác phụ thuộc vào số lượng phần tử, miền giá trị, bộ nhớ sẵn có, yêu cầu đầu ra và chi phí tạo/tra cứu các trạng thái trung gian.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Tham số và dữ liệu** và tập trung vào kỹ thuật MITM, đặc biệt là bài toán Subset Sum và sự đánh đổi giữa thời gian với bộ nhớ.

Sau bài học, bạn có thể:

- Mô tả ý tưởng tách n lựa chọn thành hai nhóm và ghép các kết quả trung gian.
- Xây dựng thuật toán MITM cho bài toán Subset Sum.
- Chứng minh tính đầy đủ của phép ghép hai nửa.
- Phân tích thời gian \(O(n2^{n/2})\) và bộ nhớ \(O(2^{n/2})\).
- Dùng sắp xếp và tìm kiếm nhị phân, hai con trỏ hoặc bảng băm để ghép tổng.
- Khôi phục một tập con, đếm số tập con hoặc tìm tổng gần mục tiêu.
- Xử lý số âm, tổng trùng nhau, tràn số và chi phí biểu diễn số nguyên.
- So sánh MITM với vét cạn, quy hoạch động giả đa thức và các kỹ thuật tham số hóa.
- Đánh giá các biến thể giảm bộ nhớ, xử lý song song và I/O ngoài bộ nhớ.
- Chọn phương pháp phù hợp theo n, miền giá trị, ngân sách bộ nhớ và yêu cầu đầu ra.

## 1. Ý tưởng chia đôi không gian tìm kiếm

Giả sử một bài toán có n quyết định nhị phân. Mỗi quyết định có hai khả năng: chọn hoặc không chọn. Số cấu hình tổng cộng là:

\[
2^n
\]

Vét cạn trực tiếp duyệt từng cấu hình. Nếu mỗi cấu hình cần O(n) để kiểm tra, thời gian có thể là \(O(n2^n)\).

MITM chia n quyết định thành hai nhóm A và B có kích thước gần bằng nhau:

\[
n_A=\left\lfloor\frac n2\right\rfloor,\qquad
n_B=\left\lceil\frac n2\right\rceil
\]

Mỗi nửa có số cấu hình:

\[
2^{n_A},\qquad 2^{n_B}
\]

Thuật toán tạo kết quả của từng nửa rồi ghép một kết quả từ A với một kết quả từ B. Nếu điều kiện toàn cục có thể kiểm tra bằng cách kết hợp hai kết quả tóm tắt, ta không cần liệt kê mọi cặp một cách ngây thơ.

### 1.1. Vì sao chia đôi giúp giảm số trạng thái?

Khi n chẵn, mỗi nửa có \(n/2\) phần tử. Tổng số trạng thái trung gian cần tạo là:

\[
2^{n/2}+2^{n/2}=2^{n/2+1}
\]

Bỏ hệ số hằng số:

\[
O(2^{n/2})
\]

So với \(2^n\), số trạng thái giảm rất mạnh. Chẳng hạn:

\[
2^n=(2^{n/2})^2
\]

MITM đổi việc xét một không gian có kích thước bình phương của mảng trung gian thành việc tạo và ghép các mảng có kích thước khoảng \(2^{n/2}\).

### 1.2. Không phải mọi bài toán đều ghép được

MITM hữu ích khi có thể biểu diễn điều kiện nghiệm theo dạng:

\[
F(a,b)=\text{đúng}
\]

trong đó a là kết quả của nửa A, b là kết quả của nửa B, và mỗi nửa có thể được tóm tắt bằng một lượng thông tin nhỏ.

Với Subset Sum, điều kiện ghép đơn giản:

\[
sum_A+sum_B=T
\]

Nếu bài toán có phụ thuộc phức tạp giữa các quyết định ở hai nửa, việc lưu một giá trị tóm tắt có thể không đủ. Khi đó, cần tìm một cách phân rã khác hoặc MITM không phù hợp.

### 1.3. Các bước tổng quát

Một lời giải MITM thường có bốn giai đoạn:

1. Chia các quyết định thành hai nhóm.
2. Liệt kê trạng thái hoặc kết quả có thể có của từng nhóm.
3. Sắp xếp, băm hoặc lập chỉ mục một tập kết quả trung gian.
4. Duyệt tập còn lại để tìm cặp kết quả thỏa điều kiện toàn cục.

Chi phí phụ thuộc vào số trạng thái mỗi nửa, kích thước bản ghi cần lưu và chi phí tra cứu khi ghép.

## 2. Mô hình hóa bài toán Subset Sum

Cho dãy số nguyên:

\[
a_1,a_2,\ldots,a_n
\]

và một số nguyên mục tiêu T. Bài toán quyết định Subset Sum hỏi có tập chỉ số \(S\subseteq\{1,\ldots,n\}\) sao cho:

\[
\sum_{i\in S}a_i=T
\]

hay không.

Ta dùng chỉ số để phân biệt các phần tử có cùng giá trị. Ví dụ, hai phần tử đều bằng 5 vẫn là hai lựa chọn riêng; tập con có thể chọn một, cả hai hoặc không chọn phần tử nào.

### 2.1. Vét cạn trực tiếp

Mỗi phần tử có hai lựa chọn. Vì vậy có \(2^n\) tập con.

Mã giả:

    for each subset S of {1, ..., n}:
        total = sum(a[i] for i in S)
        if total == T:
            return YES, S
    return NO

Nếu tính tổng lại từ đầu cho mỗi tập con, thời gian có thể là \(O(n2^n)\). Có thể cập nhật tổng theo cách duyệt Gray code hoặc đệ quy để giảm chi phí mỗi trạng thái, nhưng số trạng thái vẫn là \(2^n\).

### 2.2. Quy hoạch động theo tổng

Nếu mọi \(a_i\) không âm và tổng mục tiêu hoặc tổng tất cả phần tử S đủ nhỏ, có thể dùng quy hoạch động:

\[
dp[s]=\text{có thể tạo tổng s bằng các phần tử đã xét hay không}
\]

Với mỗi phần tử x, cập nhật các tổng theo chiều giảm để không dùng cùng phần tử nhiều lần:

    dp[0] = true

    for x in a:
        for s from S down to x:
            dp[s] = dp[s] OR dp[s - x]

Thời gian là \(O(nS)\), bộ nhớ có thể là O(S), với S là giới hạn tổng cần xét.

Phương pháp này phụ thuộc giá trị số S. Nếu các số được mã hóa bằng nhị phân và S rất lớn so với độ dài biểu diễn đầu vào, \(O(nS)\) có thể không khả thi. MITM phụ thuộc chủ yếu vào n, không phụ thuộc tuyến tính vào giá trị T hoặc tổng các số, ngoài chi phí số học.

### 2.3. Khi nào MITM đáng cân nhắc?

MITM thường đáng cân nhắc khi:

- n đủ nhỏ để \(2^{n/2}\) trạng thái có thể lưu hoặc xử lý.
- Giá trị các số có thể rất lớn.
- Quy hoạch động theo tổng có miền trạng thái quá rộng.
- Vét cạn \(2^n\) quá lớn.
- Điều kiện nghiệm có thể tách thành hai kết quả trung gian rồi ghép.

MITM vẫn là thuật toán mũ theo n. Nó hữu ích ở miền kích thước trung bình, không phải giải pháp đa thức tổng quát cho Subset Sum.

## 3. Chia dãy thành hai nửa

Ta chia dãy thành:

\[
A=(a_1,\ldots,a_{n_A})
\]

và:

\[
B=(a_{n_A+1},\ldots,a_n)
\]

Mọi tập con S của toàn bộ dãy có thể được biểu diễn duy nhất bằng một cặp:

\[
S=S_A\cup S_B
\]

trong đó \(S_A\subseteq A\), \(S_B\subseteq B\), và hai tập chỉ số thuộc hai nửa không giao nhau.

Tổng của S là:

\[
sum(S)=sum(S_A)+sum(S_B)
\]

Do đó, điều kiện Subset Sum trở thành:

\[
sum(S_A)+sum(S_B)=T
\]

### 3.1. Liệt kê tổng của nửa A

Đặt:

\[
L_A=\{sum(X):X\subseteq A\}
\]

Có \(2^{n_A}\) tập con, nên danh sách có đúng \(2^{n_A}\) bản ghi nếu giữ cả các tổng trùng nhau.

### 3.2. Liệt kê tổng của nửa B

Tương tự:

\[
L_B=\{sum(Y):Y\subseteq B\}
\]

Danh sách có \(2^{n_B}\) bản ghi.

### 3.3. Vì sao phải giữ tổng trùng nhau?

Nếu chỉ cần kiểm tra tồn tại, có thể loại bỏ một số bản ghi trùng tổng nếu không cần khôi phục tập con. Nhưng nếu cần:

- Đếm số tập con.
- Khôi phục một tập con theo chỉ số.
- Đếm số cách tạo một tổng.
- Phân biệt các lựa chọn phần tử có giá trị bằng nhau.

thì phải giữ thông tin số lần xuất hiện hoặc một đại diện phù hợp.

Ví dụ, A = [2,2]. Hai tập con khác nhau {phần tử thứ nhất} và {phần tử thứ hai} đều có tổng 2. Nếu chỉ lưu một giá trị 2 mà bỏ số lượng, ta sẽ đếm thiếu nghiệm.

## 4. Liệt kê tổng tập con

Có nhiều cách tạo tất cả tổng tập con. Cách đệ quy thường dễ hiểu và chỉ cần ngăn xếp độ sâu O(k) khi nửa đang xét có k phần tử.

### 4.1. Đệ quy chọn hoặc bỏ

Với mỗi phần tử, ta có hai nhánh:

- Không chọn phần tử: giữ nguyên tổng.
- Chọn phần tử: cộng giá trị vào tổng và thêm chỉ số vào mặt nạ lựa chọn.

Mã giả:

    function enumerate(i, current_sum, mask):
        if i == k:
            output (current_sum, mask)
            return

        enumerate(i + 1, current_sum, mask)

        enumerate(
            i + 1,
            current_sum + values[i],
            mask with bit i set
        )

    enumerate(0, 0, empty_mask)

Mỗi lá tương ứng với một tập con. Cây đệ quy có \(2^k\) lá và \(O(2^k)\) nút, nên thời gian liệt kê là \(O(2^k)\) phép cộng/ghi bản ghi trong mô hình mỗi phép toán số học và ghi bản ghi có chi phí O(1).

Ngăn xếp đệ quy có độ sâu O(k). Nếu lưu tất cả kết quả, bộ nhớ đầu ra là O(2^k).

### 4.2. Liệt kê không cần lưu mặt nạ

Nếu chỉ cần kiểm tra tồn tại và không cần trả về tập con, mỗi bản ghi có thể chỉ chứa tổng. Khi tìm thấy cặp tổng phù hợp, ta biết có nghiệm nhưng chưa thể khôi phục các chỉ số nếu không có cách dựng lại.

Có thể chạy lại quá trình liệt kê để tìm tập con tương ứng, hoặc lưu thêm mặt nạ ngay từ đầu. Việc bỏ mặt nạ giảm dung lượng bản ghi nhưng làm khôi phục phức tạp hơn.

### 4.3. Duyệt theo mặt nạ bit

Một tập con của k phần tử có thể được biểu diễn bằng số nguyên k bit. Bit i bằng 1 nếu chọn phần tử i.

Với mặt nạ mask, tổng là:

\[
sum(mask)=\sum_{i:\ bit_i(mask)=1}a_i
\]

Có thể tính tổng từ mặt nạ trước đó bằng cách bỏ bit 1 thấp nhất:

\[
sum(mask)=sum(mask\setminus\{i\})+a_i
\]

trong đó i là vị trí bit được bỏ.

Nếu lưu bảng tổng cho mọi mặt nạ, cần O(2^k) bộ nhớ. Nếu chỉ cần liệt kê theo Gray code, mỗi mặt nạ kế tiếp chỉ đổi một bit, nên có thể cập nhật tổng bằng một phép cộng hoặc trừ. Cần bảo đảm chỉ số bit thay đổi được xác định đúng.

### 4.4. Mặt nạ có giới hạn độ rộng

Nếu dùng một kiểu số nguyên cố định để lưu mặt nạ, số bit của kiểu đó giới hạn số phần tử có thể biểu diễn. Với nửa lớn hơn độ rộng từ, cần dùng nhiều từ, bitset hoặc lưu danh sách chỉ số.

Không được giả định một mặt nạ tùy ý dài n bit luôn vừa trong một số nguyên máy O(1).

## 5. Thuật toán quyết định bằng sắp xếp và tìm kiếm nhị phân

Một cách triển khai chuẩn là lưu tất cả tổng tập con của B, sắp xếp chúng, rồi với mỗi tổng x của A tìm xem \(T-x\) có xuất hiện hay không.

### 5.1. Mã giả

    right_sums = enumerate_all_subset_sums(B)
    sort(right_sums)

    for left_sum in enumerate_all_subset_sums(A):
        needed = T - left_sum

        if binary_search(right_sums, needed):
            return YES

    return NO

Nếu cần khôi phục tập con, mỗi phần tử của right_sums lưu cả tổng và mặt nạ tương ứng; phía A cũng phải giữ hoặc tái tạo mặt nạ khi tìm thấy kết quả.

### 5.2. Tại sao tìm kiếm nhị phân đúng?

Sau khi sắp xếp \(L_B\), tìm kiếm nhị phân kiểm tra xem giá trị cần thiết \(T-x\) có trong danh sách hay không.

Nếu tìm thấy y, ta có:

\[
x+y=T
\]

Vì x là tổng của một tập con A và y là tổng của một tập con B, hợp của hai tập con là một tập con của toàn bộ dãy có tổng đúng bằng T.

Ngược lại, giả sử tồn tại tập con S có tổng T. Ta phân tách S thành \(S_A\) và \(S_B\). Đặt \(x=sum(S_A)\), \(y=sum(S_B)\). Khi đó:

\[
x+y=T\Rightarrow y=T-x
\]

x được sinh trong quá trình duyệt A và y có trong danh sách \(L_B\). Tìm kiếm nhị phân sẽ tìm thấy y. Do đó thuật toán không bỏ sót nghiệm.

### 5.3. Mã giả có khôi phục nghiệm

    right_records = enumerate (sum, mask) for every subset of B
    sort right_records by sum

    for each (left_sum, left_mask) from subsets of A:
        needed = T - left_sum
        pos = lower_bound(right_records, needed)

        if pos exists and right_records[pos].sum == needed:
            right_mask = right_records[pos].mask
            return YES, combine(left_mask, right_mask)

    return NO

Khi ghép mặt nạ, cần dịch vị trí bit của nửa B để không trùng chỉ số với nửa A. Nếu lưu danh sách chỉ số thay vì mặt nạ, nối hai danh sách chỉ số là đủ.

## 6. Phân tích thời gian và bộ nhớ

Đặt:

\[
m_A=2^{n_A},\qquad m_B=2^{n_B}
\]

Liệt kê tổng A tốn O(m_A). Liệt kê tổng B tốn O(m_B). Sắp xếp danh sách B tốn:

\[
O(m_B\log m_B)
\]

Với mỗi tổng A, tìm kiếm nhị phân trong B tốn \(O(\log m_B)\), nên tổng chi phí truy vấn là:

\[
O(m_A\log m_B)
\]

Tổng thời gian:

\[
\boxed{
O(m_A+m_B\log m_B+m_A\log m_B)
}
\]

Với cách chia cân bằng, \(n_A,n_B\approx n/2\), ta có:

\[
m_A,m_B=\Theta(2^{n/2})
\]

và:

\[
\log m_B=\Theta(n)
\]

Do đó:

\[
\boxed{T(n)=O(n2^{n/2})}
\]

Bộ nhớ lưu danh sách B là:

\[
\boxed{S(n)=O(2^{n/2})}
\]

nếu mỗi bản ghi có kích thước O(1) từ máy và chỉ lưu một nửa trong bảng đã sắp xếp.

### 6.1. Vì sao có hệ số n?

Số trạng thái là \(2^{n/2}\), nhưng mỗi trạng thái có thể cần một lần tìm kiếm nhị phân với O(log \(2^{n/2}\)) phép so sánh. Vì logarit này là O(n), thời gian là O(n \(2^{n/2}\)).

Trong ký pháp thường dùng cho thuật toán mũ, người ta có thể viết:

\[
O^*(2^{n/2})
\]

Ký hiệu \(O^*\) ẩn các nhân tử đa thức theo n. Nó không có nghĩa thời gian chính xác là \(2^{n/2}\).

### 6.2. So sánh với vét cạn

| Phương pháp | Thời gian điển hình | Bộ nhớ phụ |
|---|---:|---:|
| Vét cạn trực tiếp | \(O(2^n)\) đến \(O(n2^n)\), tùy cách cập nhật và kiểm tra | O(n) hoặc O(1) ngoài trạng thái |
| MITM, sắp xếp + tìm kiếm nhị phân | \(O(n2^{n/2})\) | \(O(2^{n/2})\) |
| DP theo tổng | \(O(nS)\) | O(S) |
| DP bitset | Phụ thuộc số bit biểu diễn tổng và phép dịch bit | Phụ thuộc S |

Không có phương pháp nào luôn tốt nhất. MITM giảm thời gian so với vét cạn nhưng dùng bộ nhớ mũ; DP theo tổng có thể tốt nếu S nhỏ.

### 6.3. Chi phí số học

Phân tích trên giả sử tổng và phép cộng/trừ có chi phí O(1). Nếu các số có B bit hoặc tổng trung gian có nhiều bit, phép toán số nguyên lớn không còn là hằng số.

Gọi C(B) là chi phí một phép cộng/trừ số B bit. Khi đó chi phí liệt kê có thể tăng theo C(B), và so sánh/sắp xếp cũng phụ thuộc độ dài bit của tổng.

Trong mô hình bit, cần tính:
- Số bit của từng \(a_i\).
- Số bit tối đa của tổng tập con.
- Chi phí cộng, trừ và so sánh số nguyên.
- Dung lượng byte của mỗi bản ghi.

## 7. Ghép bằng hai con trỏ

Nếu lưu và sắp xếp cả hai danh sách tổng, có thể tìm cặp tổng bằng hai con trỏ.

Sắp xếp \(L_A\) và \(L_B\) tăng dần. Đặt i ở đầu A và j ở cuối B.

- Nếu \(L_A[i]+L_B[j]=T\), tìm thấy nghiệm.
- Nếu tổng nhỏ hơn T, tăng i để thử tổng A lớn hơn.
- Nếu tổng lớn hơn T, giảm j để thử tổng B nhỏ hơn.

Mã giả:

    sort(left_sums)
    sort(right_sums)

    i = 0
    j = len(right_sums) - 1

    while i < len(left_sums) and j >= 0:
        total = left_sums[i].sum + right_sums[j].sum

        if total == T:
            return YES, combine(left_sums[i], right_sums[j])

        if total < T:
            i = i + 1
        else:
            j = j - 1

    return NO

### 7.1. Vì sao hai con trỏ không bỏ sót?

Hai danh sách đã được sắp xếp.

Nếu tổng hiện tại nhỏ hơn T, giữ nguyên phần tử A hiện tại và giảm chỉ số j chỉ làm tổng B nhỏ hơn hoặc bằng giá trị hiện tại. Những cặp với B ở vị trí j hoặc phía sau đã không thể đạt T với A hiện tại theo hướng tăng tổng; ta cần thử một A lớn hơn, nên tăng i.

Nếu tổng hiện tại lớn hơn T, giữ nguyên B hiện tại và tăng i chỉ làm tổng lớn hơn. Ta cần thử B nhỏ hơn, nên giảm j.

Mỗi bước loại bỏ ít nhất một hàng hoặc cột của ma trận các cặp tổng mà không loại bỏ cặp nghiệm chưa xét. Vì vậy, thuật toán kết thúc sau O(m_A+m_B) bước và tìm được cặp nếu tồn tại.

### 7.2. Đánh đổi bộ nhớ

Hai con trỏ giảm chi phí ghép từ \(O(m_A\log m_B)\) xuống O(m_A+m_B), nhưng phải lưu và sắp xếp cả hai danh sách.

Với hai nửa cân bằng, bộ nhớ vẫn là O(\(2^{n/2}\)) nhưng hệ số có thể lớn hơn đáng kể so với chỉ lưu một danh sách.

### 7.3. Có cần lưu mặt nạ không?

Nếu cần khôi phục nghiệm, mỗi tổng nên gắn với mặt nạ hoặc danh sách chỉ số. Nếu chỉ cần quyết định YES/NO, có thể chỉ lưu tổng để giảm dung lượng.

Nếu nhiều tập con có cùng tổng, hai con trỏ vẫn tìm được một cặp tổng. Để đếm tất cả nghiệm, phải xử lý các nhóm giá trị bằng nhau và số lần xuất hiện của chúng, không chỉ di chuyển từng con trỏ một cách đơn giản.

## 8. Dùng bảng băm để ghép tổng

Một cách khác là lưu tổng của B vào bảng băm. Với mỗi tổng x của A, tra cứu khóa \(T-x\).

Mã giả:

    right_set = hash_set()

    for each subset of B:
        right_set.insert(subset_sum)

    for each subset of A:
        needed = T - subset_sum
        if right_set.contains(needed):
            return YES

    return NO

### 8.1. Độ phức tạp kỳ vọng

Nếu bảng băm có hành vi tốt và thao tác tra cứu/chèn có thời gian kỳ vọng O(1), thời gian kỳ vọng là:

\[
O(2^{n_A}+2^{n_B})
\]

với bộ nhớ O(\(2^{n_B}\)).

Đây là cận kỳ vọng theo mô hình băm và giả định về phân phối/hành vi hàm băm. Không nên trình bày nó như cận worst-case của mọi cài đặt bảng băm.

### 8.2. Trường hợp xấu nhất

Nếu nhiều khóa va chạm hoặc bảng băm bị suy giảm nghiêm trọng, thời gian tra cứu có thể tăng. Một cấu trúc sắp xếp và tìm kiếm nhị phân thường cho cận worst-case rõ hơn, dù có thêm hệ số logarit.

Lựa chọn phụ thuộc vào:
- Cần bảo đảm worst-case hay chấp nhận kỳ vọng.
- Chi phí hash số nguyên lớn.
- Dung lượng bản ghi.
- Bộ nhớ và cách xử lý va chạm.
- Yêu cầu tái lập kết quả.

### 8.3. Đếm số tập con

Nếu cần đếm số tập con có tổng T, bảng băm có thể lưu tần suất:

\[
freq_B[y]=
\#\{Y\subseteq B:sum(Y)=y\}
\]

Với mỗi tập con X của A, cộng:

\[
freq_B[T-sum(X)]
\]

vào đáp án. Cách này đếm đúng cả các tập con khác nhau có cùng tổng.

Cần dùng kiểu số nguyên đủ rộng cho đáp án vì số tập con có thể lên đến \(2^n\).

## 9. Khôi phục một nghiệm

Nếu bài toán chỉ hỏi có tồn tại tập con, có thể trả YES/NO. Nếu cần danh sách phần tử tạo tổng T, phải giữ đủ thông tin để tái tạo hai nửa.

### 9.1. Lưu mặt nạ cùng tổng

Mỗi bản ghi của nửa B có dạng:

\[
(sum_B,mask_B)
\]

Trong lúc duyệt nửa A, ta giữ:

\[
(sum_A,mask_A)
\]

Khi tìm thấy:

\[
sum_A+sum_B=T
\]

ta kết hợp hai mặt nạ.

### 9.2. Chuyển mặt nạ về chỉ số toàn cục

Nếu A chứa chỉ số 0 đến \(n_A-1\) và B chứa chỉ số \(n_A\) đến n-1, bit i của mask_B tương ứng chỉ số toàn cục \(n_A+i\).

Có thể:
- Dịch mask_B sang trái \(n_A\) bit rồi OR với mask_A, nếu kiểu bit hỗ trợ đủ độ rộng.
- Hoặc duyệt từng bit và tạo danh sách chỉ số.
- Hoặc lưu hai mặt nạ riêng trong kết quả.

### 9.3. Chứng minh nghiệm được khôi phục hợp lệ

Khi tìm thấy một cặp bản ghi, mỗi mặt nạ biểu diễn một tập con hợp lệ của nửa tương ứng. Hai nửa không giao nhau về chỉ số. Tổng của hợp bằng tổng hai bản ghi, tức T.

Vì vậy, kết quả trả về là tập con hợp lệ.

### 9.4. Khôi phục khi không lưu mặt nạ

Có thể lưu ít thông tin hơn, rồi chạy lại thuật toán liệt kê để tìm mặt nạ có tổng đã lưu. Nhưng việc này tăng thời gian và cần xác định chính xác bản ghi nào đã được chọn.

Một lựa chọn khác là lưu các điểm kiểm tra hoặc cấu trúc tiền nhiệm. Mọi cách giảm bộ nhớ bằng cách bỏ thông tin đều có thể làm tăng chi phí khôi phục; cần tính vào tổng thời gian.

## 10. Các biến thể tối ưu hóa bằng MITM

Khi đã có hai danh sách tổng, nhiều bài toán khác nhau có thể được giải bằng cách thay đổi phép ghép.

### 10.1. Tìm tổng lớn nhất không vượt T

Bài toán yêu cầu:

\[
\max\{sum(S):sum(S)\leq T\}
\]

Với mỗi tổng x từ A, cần tìm tổng y lớn nhất trong B sao cho:

\[
y\leq T-x
\]

Nếu B đã sắp xếp, dùng tìm kiếm nhị phân để tìm phần tử lớn nhất không vượt ngưỡng \(T-x\). Cập nhật đáp án bằng x+y.

Đây là truy vấn predecessor trên danh sách đã sắp xếp.

### 10.2. Tìm tổng gần T nhất

Nếu mục tiêu là tìm tổng gần T nhất, với mỗi x của A, tìm phần tử y trong B gần \(T-x\) nhất. Dùng lower_bound để tìm phần tử đầu tiên không nhỏ hơn \(T-x\), rồi kiểm tra phần tử đó và phần tử ngay trước nó.

Cập nhật:

\[
best=\min(best,|x+y-T|)
\]

Nếu cần trả tập con, giữ mặt nạ cho bản ghi được chọn.

### 10.3. Bài toán phân hoạch

Cho các số không âm, chia chúng thành hai nhóm để hiệu tuyệt đối giữa tổng hai nhóm nhỏ nhất. Gọi tổng tất cả là W. Nếu một nhóm có tổng s, hiệu là:

\[
|W-2s|
\]

Ta cần tìm s gần W/2 nhất nhưng không vượt hoặc có thể ở hai phía. MITM có thể tạo tổng tập con hai nửa rồi tìm tổng gần W/2.

Bài toán này có quan hệ trực tiếp với Subset Sum và là một ứng dụng phổ biến của kỹ thuật chia đôi.

### 10.4. Đếm số tập con có tổng T

Dùng tần suất tổng ở nửa B. Với mỗi tập con A có tổng x, cộng số tập con B có tổng \(T-x\).

Nếu có nhiều tổng trùng nhau, phải giữ tần suất. Không được chuyển danh sách thành tập hợp duy nhất nếu mục tiêu là đếm số cách.

### 10.5. Có giới hạn số phần tử được chọn

Nếu cần chọn đúng k phần tử, mỗi bản ghi có thể lưu thêm số lượng phần tử đã chọn:

\[
(sum,count,mask)
\]

Khi ghép, chỉ kết hợp các bản ghi thỏa:

\[
count_A+count_B=k
\]

Có thể nhóm danh sách theo count để giảm số cặp cần xét. Chi phí phụ thuộc số nhóm và cách tra cứu trong từng nhóm.

## 11. Xử lý số âm, số 0 và tổng trùng

MITM cho Subset Sum không yêu cầu các số phải không âm nếu chỉ dùng liệt kê tổng và tìm \(T-x\).

### 11.1. Số âm

Nếu có số âm, tổng tập con có thể âm. Sắp xếp và tìm kiếm nhị phân vẫn hoạt động vì thứ tự số nguyên vẫn được xác định.

Không dùng DP theo tổng chỉ số từ 0 đến S mà chưa điều chỉnh miền trạng thái cho tổng âm. MITM tránh được việc cần mảng trạng thái theo toàn miền tổng.

### 11.2. Số 0

Phần tử bằng 0 tạo hai lựa chọn khác nhau nhưng cùng đóng góp 0 vào tổng: chọn hoặc bỏ.

Nếu chỉ kiểm tra tồn tại, điều này không ảnh hưởng tính đúng. Nếu đếm số tập con, mỗi số 0 làm số cách có thể tăng gấp đôi khi không có ràng buộc khác.

### 11.3. Tổng trùng

Các tập con khác nhau có thể tạo cùng tổng. Có ba cách xử lý tùy yêu cầu:

- Giữ mọi bản ghi tổng và mặt nạ.
- Gộp theo tổng nhưng giữ tần suất.
- Gộp theo tổng và giữ một mặt nạ đại diện nếu chỉ cần một nghiệm.

Không chọn cách gộp trước khi xác định đầu ra cần gì.

### 11.4. Tràn số

Tổng tập con có thể vượt giới hạn kiểu số nguyên dùng để lưu. Tràn số làm phép so sánh và tìm kiếm nhị phân sai, dẫn đến kết luận sai.

Cần ước lượng cận tổng:

\[
\left|\sum_{i\in S}a_i\right|
\leq\sum_{i=1}^{n}|a_i|
\]

Chọn kiểu số đủ rộng hoặc số nguyên độ dài tùy ý. Nếu dùng số nguyên lớn, đưa chi phí thao tác bit vào phân tích.

## 12. Chọn cách chia hai nửa

Cách chia cân bằng thường tối ưu số trạng thái lớn nhất:

\[
\max(2^{n_A},2^{n_B})
\]

được giảm khi \(n_A\) và \(n_B\) gần bằng nhau.

### 12.1. Vì sao chia cân bằng?

Nếu n = 2k, hai nửa có k phần tử, mỗi nửa tạo \(2^k\) trạng thái.

Nếu chia thành k-1 và k+1, số trạng thái lớn nhất là \(2^{k+1}\), gấp đôi so với chia cân bằng. Bộ nhớ lưu nửa lớn cũng tăng gấp đôi.

Vì vậy, khi chi phí mỗi phần tử và mỗi trạng thái tương đương, chia cân bằng là lựa chọn tự nhiên.

### 12.2. Khi chi phí hai nửa khác nhau

Có thể có trường hợp:
- Một nửa có phần tử với biểu diễn lớn hơn.
- Một nửa có trạng thái dễ nén hơn.
- Một phía có thể được sinh trực tuyến.
- Một phía có thể dùng chỉ mục có sẵn.
- Một phía có chi phí đánh giá trạng thái cao hơn.

Khi đó, chia đều số phần tử chưa chắc tối ưu. Cần tối ưu theo kích thước bản ghi, thời gian sinh và dung lượng lưu, không chỉ số phần tử.

### 12.3. Chọn nửa nào để lưu?

Nếu dùng chiến lược lưu một danh sách rồi duyệt nửa còn lại, danh sách được lưu quyết định bộ nhớ. Để giảm bộ nhớ, lưu nửa nhỏ hơn. Nhưng nếu hai nửa rất lệch, số truy vấn từ nửa lớn có thể làm thời gian tăng.

Bài toán cân bằng tổng thể là đánh đổi giữa:
- Số bản ghi lưu.
- Số lần truy vấn.
- Chi phí sắp xếp.
- Kích thước mỗi bản ghi.

## 13. Đánh đổi thời gian và bộ nhớ

MITM cổ điển có độ phức tạp dạng:

\[
T=O^*(2^{n/2}),\qquad S=O^*(2^{n/2})
\]

Trong đó \(O^*\) ẩn các nhân tử đa thức. Đây là một điểm trên đường đánh đổi thời gian-bộ nhớ.

### 13.1. Chỉ lưu một phía

Lưu tổng nửa B, sắp xếp, rồi sinh từng tổng nửa A và tra cứu. Cách này không cần giữ toàn bộ danh sách A.

Bộ nhớ vẫn khoảng \(2^{n/2}\), nhưng hằng số và lượng bản ghi có thể giảm gần một nửa so với lưu cả hai danh sách.

### 13.2. Lưu hai phía

Lưu cả hai danh sách cho phép dùng hai con trỏ sau khi sắp xếp. Thời gian ghép tuyến tính theo số bản ghi sau khi sắp xếp, nhưng bộ nhớ tăng.

### 13.3. Bảng băm

Bảng băm có thể giảm chi phí ghép kỳ vọng, nhưng có overhead cho bucket, con trỏ, metadata và cấp phát. Một bản ghi trong hash map có thể lớn hơn một số nguyên đơn thuần trong mảng liên tục.

### 13.4. Nén bản ghi

Có thể giảm bộ nhớ bằng cách:
- Chỉ lưu tổng nếu không cần khôi phục nghiệm.
- Dùng kiểu số nguyên hẹp nhất nhưng vẫn an toàn.
- Lưu mặt nạ ở dạng bitset.
- Sắp xếp mảng số nguyên liên tục thay vì đối tượng có nhiều trường.
- Gộp tổng trùng và giữ tần suất khi phù hợp.

Mọi kỹ thuật nén cần giữ đủ thông tin cho yêu cầu đầu ra.

### 13.5. Kỹ thuật giảm bộ nhớ nâng cao

Một số thuật toán Subset Sum nâng cao tổ chức các tổng cặp theo thứ tự bằng heap và sinh chúng theo nhu cầu thay vì lưu toàn bộ danh sách. Họ thuật toán Schroeppel–Shamir là một ví dụ nổi tiếng: nó đạt thời gian dạng \(O^*(2^{n/2})\) với bộ nhớ dạng \(O^*(2^{n/4})\) trong mô hình Subset Sum tương ứng.

Đây là kỹ thuật phức tạp hơn MITM cơ bản. Ý tưởng là chia thành bốn nhóm nhỏ, tạo các tổng cặp theo thứ tự và dùng cấu trúc ưu tiên để duyệt các tổng kết hợp mà không lưu toàn bộ chúng cùng lúc. Khi viện dẫn cận này, phải nêu đúng biến thể bài toán, mô hình số học và các nhân tử đa thức bị ẩn trong \(O^*\).

### 13.6. Bộ nhớ thực tế có thể là nút thắt trước thời gian

Một danh sách \(2^{n/2}\) số nguyên không chỉ chiếm dung lượng của các giá trị. Nếu mỗi bản ghi là một object trong runtime, còn có header, con trỏ, căn chỉnh và chi phí bộ cấp phát.

Vì vậy, cần ước lượng:

\[
Memory\approx
N_{\text{records}}\times
Bytes_{\text{per record}}
\]

và cộng thêm bộ nhớ sắp xếp, bản sao tạm, stack, đầu vào và đầu ra.

## 14. MITM so với quy hoạch động và các tham số đầu vào

Việc chọn MITM hay DP phụ thuộc vào hai đại lượng khác nhau:

- n: số phần tử hoặc số quyết định.
- S hoặc U: miền tổng/giá trị cần xét.

### 14.1. Khi miền tổng nhỏ

Nếu mọi số không âm và S nhỏ, DP theo tổng có thời gian O(nS) và bộ nhớ O(S). Với S nhỏ hơn nhiều so với \(2^{n/2}\), DP thường có lợi.

### 14.2. Khi miền tổng rất lớn

Nếu các số có giá trị rất lớn nhưng n vừa phải, DP theo tổng có thể không khả thi vì cần trạng thái đến S. MITM không cần tạo mảng kích thước S; nó chỉ tạo \(2^{n/2}\) tổng.

### 14.3. Khi n lớn

Nếu n lớn, ngay cả \(2^{n/2}\) cũng có thể vượt giới hạn thời gian hoặc bộ nhớ. Khi đó cần xem:
- Có tham số nhỏ nào khác không?
- Có cấu trúc đặc biệt trong dữ liệu không?
- Có thể dùng xấp xỉ hoặc heuristic không?
- Có thể giảm miền tổng bằng gcd hoặc chuẩn hóa không?
- Có thuật toán chuyên biệt tốt hơn cho trường hợp đầu vào không?

MITM là một công cụ, không phải lời giải mặc định cho mọi Subset Sum.

### 14.4. Bảng quyết định sơ bộ

| Đặc điểm đầu vào | Hướng thường đáng thử |
|---|---|
| n nhỏ, miền tổng lớn | MITM hoặc vét cạn có cắt tỉa |
| n vừa, \(2^{n/2}\) vừa bộ nhớ | MITM |
| S nhỏ, số không âm | DP theo tổng hoặc bitset DP |
| n lớn, cấu trúc đặc biệt | Khai thác cấu trúc hoặc tham số hóa |
| Chấp nhận sai số | Thuật toán xấp xỉ hoặc randomized |
| Bộ nhớ rất hạn chế | Biến thể time-space tradeoff hoặc thuật toán ngoài bộ nhớ |

Đây là hướng lựa chọn ban đầu. Cần đo và phân tích theo giới hạn cụ thể của ứng dụng.

## 15. Phân tích theo tham số

MITM thường được xem là thuật toán mũ theo số phần tử n, nhưng nó có thể hữu ích khi n là tham số nhỏ của ứng dụng.

Nếu thời gian là:

\[
T(n)=O(n2^{n/2})
\]

thì giảm n một lượng nhỏ có thể làm giảm thời gian rất mạnh. Tuy nhiên, thuật toán vẫn không phải đa thức theo n.

### 15.1. Tham số hóa

Trong phân tích tham số hóa, ta có thể xem n là tham số k và biểu diễn thời gian:

\[
T(N,k)=f(k)\cdot N^c
\]

MITM cho Subset Sum có thời gian mũ theo số phần tử được chia đôi. Nếu n chính là toàn bộ kích thước đầu vào, đây vẫn là thuật toán mũ. Nếu bài toán còn có kích thước N khác và n là một tham số nhỏ, cách nhìn tham số có thể giúp đánh giá tính khả thi.

### 15.2. Kích thước bit của dữ liệu

Một đầu vào có n số nguyên, mỗi số B bit, có độ dài biểu diễn cỡ nB bit. MITM tạo \(2^{n/2}\) tổng. Nếu B lớn, mỗi tổng có thể cần O(B+log n) bit.

Do đó, bộ nhớ theo bit có thể là:

\[
O(2^{n/2}(B+\log n))
\]

và chi phí số học có thể phụ thuộc B. Không nên chỉ báo cáo số bản ghi mà bỏ qua kích thước mỗi tổng.

### 15.3. Đầu vào có phần tử bằng nhau hoặc cấu trúc lặp

Nếu nhiều phần tử bằng nhau, có thể có nhiều tổng trùng. Gộp theo tổng và giữ tần suất có thể giảm kích thước bảng thực tế.

Tuy nhiên, worst-case vẫn có thể có \(2^{n/2}\) tổng phân biệt. Không được thay cận worst-case bằng kích thước sau gộp quan sát được trong một bộ dữ liệu.

## 16. Song song hóa MITM

Hai nửa có thể được liệt kê độc lập, nên MITM có cơ hội song song hóa tự nhiên.

### 16.1. Liệt kê song song

Chia không gian mặt nạ của A và B thành các đoạn. Mỗi worker sinh tổng cho một đoạn. Sau đó hợp nhất hoặc sắp xếp các danh sách.

Tổng work của bước liệt kê vẫn là:

\[
O(2^{n_A}+2^{n_B})
\]

Nếu có đủ bộ xử lý, thời gian tường có thể giảm, nhưng cần tính chi phí điều phối, ghi dữ liệu và hợp nhất.

### 16.2. Sắp xếp song song

Danh sách tổng có thể được sắp xếp song song. Work và span của thuật toán sắp xếp song song phụ thuộc mô hình và thuật toán cụ thể.

Không được kết luận thời gian là O(log n) chỉ vì có nhiều worker. Phải tính số bộ xử lý, tổng work và độ sâu.

### 16.3. Truy vấn song song

Sau khi danh sách B đã được sắp xếp, các truy vấn \(T-x\) từ các tập con A có thể được xử lý độc lập. Có thể chia các truy vấn thành lô cho nhiều worker.

Nếu chỉ cần tìm một nghiệm, có thể dừng sớm khi một worker tìm thấy, nhưng phải đồng bộ kết quả và xử lý hủy các worker còn lại. Nếu cần đếm tất cả nghiệm, phải tổng hợp toàn bộ kết quả.

### 16.4. Bộ nhớ song song

Nếu mỗi worker tạo một vùng danh sách riêng, tổng bộ nhớ vẫn là tổng kích thước các danh sách. Việc tăng số worker không làm giảm số trạng thái phải tạo, và có thể làm tăng overhead bộ nhớ do buffer riêng.

Nếu dữ liệu lớn, cần cân nhắc chia lô, ghi kết quả trung gian ra đĩa và hợp nhất theo luồng.

## 17. Chi phí I/O và dữ liệu trung gian lớn

MITM tạo ra một tập kết quả trung gian có thể rất lớn. Khi tập này không vừa RAM, chi phí đọc/ghi có thể chi phối.

### 17.1. Lưu danh sách tổng ra đĩa

Có thể:
1. Sinh tổng theo từng lô.
2. Ghi các lô ra tệp.
3. Sắp xếp từng lô trong RAM.
4. Dùng external merge sort để hợp nhất.
5. Thực hiện truy vấn trên danh sách đã sắp xếp hoặc ghép hai luồng.

Cách này giảm yêu cầu RAM nhưng tăng số lần I/O và độ phức tạp cài đặt.

### 17.2. External merge

Nếu có M bản ghi vừa RAM và tổng cộng m bản ghi, có thể tạo các run đã sắp xếp rồi hợp nhất theo khối. Số lượt đọc/ghi phụ thuộc số run, kích thước khối và bộ nhớ dành cho buffer.

Không nên báo cáo chỉ O(m log m) phép so sánh mà bỏ qua chi phí truyền dữ liệu nếu danh sách nằm ngoài RAM.

### 17.3. Truy vấn trên luồng đã sắp xếp

Nếu cả hai danh sách tổng đã được sắp xếp trên đĩa, có thể dùng hai con trỏ theo luồng. Mỗi bản ghi được đọc theo thứ tự, tránh truy cập ngẫu nhiên.

Nếu dùng tìm kiếm nhị phân trên một tệp rất lớn, mỗi truy vấn có thể gây nhiều I/O ngẫu nhiên. Cách ghép luồng tuần tự có thể hiệu quả hơn dù số phép so sánh tương tự.

### 17.4. Định dạng bản ghi

Một bản ghi có thể chứa tổng và mặt nạ. Cần chọn biểu diễn cố định hoặc có thể tuần tự hóa hiệu quả. Nếu chỉ lưu tổng, dữ liệu nhỏ hơn nhưng có thể phải tái tạo nghiệm bằng một lượt tính bổ sung.

Chi phí ghi và đọc toàn bộ bản ghi là một phần của tổng chi phí thuật toán.

## 18. Các lỗi cài đặt và tính đúng đắn

MITM thường có vẻ đơn giản nhưng dễ mắc lỗi ở ranh giới chia, mặt nạ và tổng trùng.

### 18.1. Bỏ sót tập con rỗng

Tập con rỗng có tổng 0. Nếu bài toán cho phép chọn không phần tử nào, phải đưa tổng 0 vào cả hai danh sách.

Nếu T = 0, tập con rỗng có thể là nghiệm hợp lệ. Nếu yêu cầu tập con không rỗng, cần bổ sung điều kiện để loại nghiệm rỗng.

### 18.2. Sai chỉ số giữa hai nửa

Mặt nạ của nửa B thường bắt đầu từ bit 0 cục bộ. Khi khôi phục, phải ánh xạ bit i thành chỉ số toàn cục \(n_A+i\).

Nếu không dịch chỉ số, có thể trả về sai phần tử dù tổng tính toán đúng.

### 18.3. Dùng binary search sai điều kiện

Với tìm kiếm nhị phân, cần xác định rõ đang tìm:
- Giá trị bằng chính xác.
- Phần tử đầu tiên không nhỏ hơn x.
- Phần tử cuối cùng không lớn hơn x.

Các biến thể này khác nhau ở biên. Với bài toán tối ưu, tìm predecessor hoặc successor thường cần kiểm tra cả phần tử ngay trước/sau vị trí lower_bound.

### 18.4. Loại bỏ tổng trùng không đúng

Nếu chỉ cần một nghiệm, có thể giữ một mặt nạ đại diện cho mỗi tổng. Nếu cần đếm số nghiệm, phải giữ tần suất. Nếu cần tất cả nghiệm, phải giữ toàn bộ mặt nạ hoặc cấu trúc có thể sinh chúng.

### 18.5. Không kiểm tra tràn số

Nếu tổng bị tràn, thứ tự sắp xếp có thể không còn phản ánh thứ tự số học thật. Tìm kiếm nhị phân khi đó không đáng tin cậy.

### 18.6. Phân tích sai chi phí sắp xếp

Sắp xếp m bản ghi cần O(m log m) phép so sánh, không phải O(m). Vì \(\log m=\Theta(n)\) khi \(m=2^{n/2}\), cần giữ nhân tử n nếu không dùng \(O^*\).

## 19. Đo thực nghiệm MITM

Một benchmark hữu ích nên tách từng giai đoạn thay vì chỉ đo tổng thời gian.

Ghi nhận:
- Thời gian chia dữ liệu.
- Số trạng thái sinh ở mỗi nửa.
- Thời gian liệt kê tổng.
- Thời gian sắp xếp.
- Thời gian ghép/truy vấn.
- Số lần tìm thấy nghiệm.
- Bộ nhớ đỉnh.
- Số byte ghi/đọc nếu dùng đĩa.
- Kích thước bit của tổng lớn nhất.
- Thời gian khôi phục và xuất nghiệm.

### 19.1. Tăng n theo từng bước

Vì số trạng thái tăng theo \(2^{n/2}\), tăng n thêm 2 làm số trạng thái mỗi nửa tăng gấp đôi khi chia cân bằng.

Đo ở nhiều n giúp nhận diện tốc độ tăng và ngưỡng bộ nhớ. Không nên ngoại suy từ vài điểm nhỏ mà bỏ qua thời điểm hệ thống bắt đầu swap hoặc chuyển sang I/O.

### 19.2. Dữ liệu thử

Nên có:
- Số dương ngẫu nhiên.
- Số âm và số dương trộn lẫn.
- Nhiều số 0.
- Nhiều phần tử trùng.
- Miền giá trị rất lớn.
- Đầu vào có nghiệm và không có nghiệm.
- Nghiệm xuất hiện sớm hoặc chỉ được phát hiện ở cuối quá trình.

Nếu thuật toán dừng ngay khi tìm thấy một nghiệm, thứ tự duyệt có thể ảnh hưởng thời gian thực tế. Để so sánh công bằng, ghi rõ quy tắc duyệt và seed sinh dữ liệu.

### 19.3. Đo bộ nhớ thực

Đo số byte của mảng tổng, không chỉ số phần tử. Với ngôn ngữ có object, overhead mỗi bản ghi có thể đáng kể. So sánh:
- Mảng số nguyên liên tục.
- Mảng bản ghi (sum, mask).
- Hash map.
- Bản ghi nén.
- Danh sách trung gian trên đĩa.

### 19.4. Kiểm tra đúng đắn độc lập

Với các đầu vào nhỏ, có thể đối chiếu MITM với vét cạn để kiểm tra:
- Có tìm thấy nghiệm khi tồn tại không.
- Không báo YES khi không có nghiệm.
- Tập con khôi phục có tổng đúng T.
- Số nghiệm đếm được chính xác.
- Các trường hợp số âm, số 0 và tổng trùng.

Đối chiếu trên tập nhỏ là kiểm tra cài đặt, không phải chứng minh độ phức tạp. Chứng minh tính đúng cần lập luận phân hoạch hai nửa như các mục trước.

## 20. Quy trình thiết kế lời giải meet-in-the-middle

Khi áp dụng MITM, hãy thực hiện:

1. **Xác định không gian lựa chọn.** Có n quyết định, mỗi quyết định có bao nhiêu trạng thái?
2. **Tìm phép phân rã.** Có thể chia quyết định thành hai nhóm và tóm tắt mỗi nhóm không?
3. **Chọn thông tin cần lưu.** Tổng, mặt nạ, số lượng, chi phí hoặc các thuộc tính khác?
4. **Chia cân bằng.** Giảm kích thước danh sách lớn nhất, trừ khi có lý do về bộ nhớ hoặc chi phí khác.
5. **Liệt kê trạng thái.** Bảo đảm mỗi tập con được tạo đúng một lần.
6. **Chọn cấu trúc ghép.** Sắp xếp + binary search, hai con trỏ, hash map hoặc cấu trúc khác.
7. **Chứng minh tính đầy đủ.** Mọi nghiệm toàn cục phải tương ứng với một cặp trạng thái được xét.
8. **Chứng minh tính an toàn.** Mọi cặp được chấp nhận phải tạo ra nghiệm hợp lệ.
9. **Tính thời gian.** Cộng liệt kê, sắp xếp, truy vấn, khôi phục và I/O.
10. **Tính bộ nhớ.** Đếm bản ghi, kích thước byte, bản sao tạm và bộ nhớ đỉnh.
11. **Kiểm tra kiểu dữ liệu.** Bảo đảm tổng và mặt nạ không tràn.
12. **So sánh phương án.** Đặt MITM cạnh DP theo tổng, vét cạn và thuật toán xấp xỉ.
13. **Đo thực nghiệm.** Ghi thời gian từng giai đoạn và bộ nhớ thực.
14. **Báo cáo giới hạn.** Nêu rõ n tối đa có thể xử lý dưới ngân sách tài nguyên hiện có.

## 21. Bài tập tự kiểm tra

### Bài 1: Số trạng thái

Một bài toán có 20 quyết định nhị phân. Nếu chia đều thành hai nửa, mỗi nửa có bao nhiêu tập con?

**Đáp án tham khảo:**

\[
2^{10}=1024
\]

Mỗi nửa có 1.024 tập con; tổng cộng tạo 2.048 bản ghi trước khi ghép.

### Bài 2: Chia lệch

Với n = 20, chia thành 8 và 12 phần tử. Số trạng thái lớn nhất là bao nhiêu và so với chia đều thế nào?

**Đáp án tham khảo:** Nửa lớn có \(2^{12}=4096\) trạng thái; chia đều chỉ cần \(2^{10}=1024\) trạng thái ở mỗi nửa. Danh sách lớn nhất tăng gấp bốn lần.

### Bài 3: Điều kiện ghép

Với Subset Sum mục tiêu T, nếu tổng nửa A là x thì cần tìm tổng nào ở nửa B?

**Đáp án tham khảo:**

\[
T-x
\]

vì \(x+y=T\).

### Bài 4: Tính đầy đủ

Vì sao MITM không bỏ sót một tập con nghiệm?

**Đáp án tham khảo:** Mọi tập con toàn cục tách duy nhất thành phần thuộc A và phần thuộc B. Hai tổng tương ứng xuất hiện trong hai danh sách và thỏa \(sum_A+sum_B=T\), nên phép tra cứu sẽ tìm được cặp đó.

### Bài 5: Độ phức tạp

Với n chẵn, danh sách mỗi nửa có \(m=2^{n/2}\) phần tử. Sắp xếp một danh sách rồi tìm kiếm nhị phân cho mọi phần tử nửa kia tốn thời gian nào?

**Đáp án tham khảo:**

\[
O(m\log m)=O(n2^{n/2})
\]

cộng chi phí liệt kê cùng bậc hoặc thấp hơn.

### Bài 6: Bộ nhớ

Nếu chỉ lưu danh sách tổng của nửa B và duyệt nửa A trực tuyến, bộ nhớ phụ chính là bao nhiêu?

**Đáp án tham khảo:** O(\(2^{n/2}\)) bản ghi khi chia cân bằng, cộng O(n) cho ngăn xếp và dữ liệu phụ.

### Bài 7: Tổng trùng

A = [2,2]. Có bao nhiêu tập con tạo tổng 2?

**Đáp án tham khảo:** Hai tập con khác nhau: chọn phần tử thứ nhất hoặc chọn phần tử thứ hai. Nếu gộp tổng, cần giữ tần suất 2 để đếm đúng.

### Bài 8: Số âm

MITM dùng sắp xếp và tìm \(T-x\) có cần mọi số không âm không?

**Đáp án tham khảo:** Không. Tổng có thể âm; thứ tự số nguyên và tìm kiếm nhị phân vẫn đúng nếu phép toán không tràn và danh sách được sắp xếp theo thứ tự số học.

### Bài 9: Tối ưu tổng không vượt T

Với mỗi tổng x của A, cần tìm phần tử nào trong danh sách B đã sắp xếp?

**Đáp án tham khảo:** Phần tử lớn nhất không vượt \(T-x\), tức predecessor của ngưỡng đó.

### Bài 10: DP hay MITM

Nếu n = 30 nhưng tổng S chỉ khoảng vài nghìn, phương pháp nào đáng cân nhắc?

**Đáp án tham khảo:** DP theo tổng thường đáng cân nhắc vì O(nS) có thể nhỏ. MITM vẫn là phương án khác nhưng tạo khoảng \(2^{15}\) trạng thái mỗi nửa.

### Bài 11: Đếm nghiệm

Vì sao không thể chỉ lưu một tổng duy nhất trong hash set khi cần đếm số tập con có tổng T?

**Đáp án tham khảo:** Nhiều tập con khác nhau có thể tạo cùng tổng. Cần lưu tần suất của mỗi tổng để nhân và cộng số cách tương ứng.

### Bài 12: Đánh đổi hai con trỏ

Hai con trỏ sau khi sắp xếp cả hai danh sách giảm chi phí ghép xuống O(m_A+m_B). Đổi lại điều gì?

**Đáp án tham khảo:** Phải lưu và sắp xếp cả hai danh sách, nên bộ nhớ và chi phí sắp xếp có thể lớn hơn so với lưu một phía rồi tìm kiếm nhị phân.

### Bài 13: Chi phí số nguyên lớn

Nếu mỗi tổng có B bit, vì sao không thể luôn coi phép cộng là O(1)?

**Đáp án tham khảo:** Phép cộng số nguyên nhiều bit có chi phí phụ thuộc B trong mô hình bit. Cần tính chi phí số học và số byte mỗi bản ghi.

### Bài 14: Dữ liệu ngoài RAM

Nếu danh sách tổng không vừa bộ nhớ trong, điều gì cần được bổ sung vào phân tích?

**Đáp án tham khảo:** Chi phí ghi/đọc các lô, external sort, số lượt truyền khối và truy cập tuần tự/ngẫu nhiên. Chỉ đếm phép so sánh RAM là chưa đủ.

## 22. Ghi nhớ

Meet-in-the-middle chia n quyết định thành hai nhóm, liệt kê các kết quả của mỗi nhóm rồi ghép chúng để thỏa điều kiện toàn cục. Với Subset Sum, mọi tập con tách duy nhất thành hai phần và tổng toàn cục bằng tổng hai tổng thành phần. Ta có thể sắp xếp một danh sách và tìm kiếm nhị phân trong O(n \(2^{n/2}\)) thời gian, O(\(2^{n/2}\)) bộ nhớ; hoặc sắp xếp cả hai danh sách và dùng hai con trỏ để ghép tuyến tính sau bước sắp xếp.

MITM giảm số mũ so với vét cạn \(2^n\), nhưng vẫn là thuật toán mũ và cần bộ nhớ đáng kể. DP theo tổng có thể tốt hơn nếu miền tổng nhỏ; MITM thường hữu ích khi n vừa phải và giá trị số lớn. Việc chọn thuật toán cần dựa trên cả số phần tử lẫn kích thước miền giá trị.

Khi triển khai, hãy xác định có cần khôi phục nghiệm hay đếm tất cả nghiệm để quyết định lưu mặt nạ, tần suất hay chỉ tổng. Xử lý đúng tập con rỗng, số âm, số 0, tổng trùng, tràn số và giới hạn mặt nạ. Nếu bộ nhớ không đủ, cân nhắc sinh theo lô, I/O ngoài bộ nhớ hoặc biến thể giảm bộ nhớ; nếu có nhiều bộ xử lý, tính riêng work, span và bộ nhớ tổng.

Một phân tích đầy đủ phải tính cả liệt kê, sắp xếp, ghép, khôi phục, số học trên số nguyên lớn và I/O. MITM là một đánh đổi có chủ đích: dùng bộ nhớ để giảm thời gian tìm kiếm, rồi chọn cấu trúc dữ liệu và cách phân hoạch phù hợp với ngân sách thực tế.
