# Hai con trỏ, cửa sổ trượt và các vòng while lồng nhau

Nhiều thuật toán trên mảng, chuỗi và danh sách liên kết cần theo dõi hai vị trí cùng lúc. Nếu tổ chức các vòng lặp hợp lý, hai con trỏ có thể thay cho việc xét mọi cặp phần tử, còn cửa sổ trượt có thể xử lý các đoạn con liên tiếp chỉ trong một lượt duyệt. Một điểm dễ gây nhầm lẫn là mã nguồn có thể chứa vòng while bên trong vòng for nhưng tổng thời gian vẫn là tuyến tính.

Để phân tích đúng, không thể chỉ đếm số vòng lặp được viết trong mã. Ta cần theo dõi con trỏ bắt đầu ở đâu, di chuyển theo hướng nào, có bị đặt lại hay không và mỗi phần tử được thêm hoặc loại khỏi vùng đang xét bao nhiêu lần. Bài học này trình bày các mẫu hai con trỏ, cửa sổ trượt, bất biến vòng lặp và cách dùng phân tích tổng số lần dịch chuyển để xác định độ phức tạp.

## 1. Hai con trỏ là gì?

Hai con trỏ (two pointers) là kỹ thuật dùng hai biến chỉ vị trí trong một cấu trúc dữ liệu. Hai biến này thường đại diện cho:

- Hai đầu của một đoạn đang xét.
- Vị trí đọc và vị trí ghi.
- Một vị trí chậm và một vị trí nhanh.
- Hai vị trí đang duyệt trên hai mảng khác nhau.

“Con trỏ” ở đây thường là chỉ số mảng hoặc vị trí logic, không nhất thiết là địa chỉ bộ nhớ trong ngôn ngữ lập trình.

Ví dụ, với mảng a, hai chỉ số left và right có thể bắt đầu ở hai đầu:

    left = 0
    right = n - 1

Sau mỗi bước, thuật toán quyết định tăng left, giảm right hoặc dịch cả hai. Mục tiêu là loại bỏ những khả năng không cần xét nữa dựa trên tính chất của dữ liệu hoặc bài toán.

Kỹ thuật này đặc biệt hữu ích khi:

- Dữ liệu đã được sắp xếp.
- Cần tìm một cặp hoặc một đoạn liên tiếp thỏa điều kiện.
- Có thể chứng minh một đầu mút không còn khả năng tạo ra đáp án.
- Muốn xử lý tại chỗ, tránh tạo cấu trúc dữ liệu phụ lớn.

## 2. Hai con trỏ đi từ hai đầu trên mảng đã sắp xếp

Một ứng dụng kinh điển là tìm hai phần tử có tổng bằng mục tiêu X trong mảng tăng dần.

Cho mảng:

\[
a_0\leq a_1\leq\cdots\leq a_{n-1}
\]

Đặt left = 0, right = n - 1. Ở mỗi bước, tính:

\[
s=a[left]+a[right]
\]

Có ba trường hợp:

1. Nếu s = X, đã tìm được cặp cần tìm.
2. Nếu s < X, tăng left để thử một giá trị lớn hơn.
3. Nếu s > X, giảm right để thử một giá trị nhỏ hơn.

Mã giả:

    function find_pair_sum(a, X):
        left = 0
        right = length(a) - 1

        while left < right:
            s = a[left] + a[right]

            if s == X:
                return (left, right)
            else if s < X:
                left = left + 1
            else:
                right = right - 1

        return NOT_FOUND

### Vì sao có thể bỏ qua một đầu mút?

Nếu a[left] + a[right] < X, thì với mọi j <= right:

\[
a[left]+a[j]\leq a[left]+a[right]<X
\]

Vì vậy, a[left] không thể ghép với bất kỳ phần tử nào ở phía phải để đạt tổng X. Ta có thể bỏ left và tăng chỉ số.

Tương tự, nếu a[left] + a[right] > X, thì với mọi i >= left:

\[
a[i]+a[right]\geq a[left]+a[right]>X
\]

Do đó a[right] không thể ghép với phần tử nào còn lại ở phía trái. Ta giảm right.

Lập luận này dựa trực tiếp vào thứ tự tăng dần. Nếu mảng chưa được sắp xếp, không thể tùy tiện bỏ đầu mút theo cách trên.

### Độ phức tạp

Mỗi vòng lặp làm left tăng hoặc right giảm. Mỗi con trỏ chỉ đi qua tối đa n vị trí, và khoảng cách giữa chúng luôn thu hẹp. Vì vậy:

- Thời gian: O(n).
- Bộ nhớ phụ: O(1).

Nếu mảng ban đầu chưa sắp xếp, cần tính thêm chi phí sắp xếp O(n log n). Nếu phải trả về chỉ số trong mảng gốc, cần giữ thông tin vị trí ban đầu khi sắp xếp.

## 3. Hai con trỏ cùng đi theo một hướng

Không phải lúc nào hai con trỏ cũng xuất phát từ hai đầu. Trong mẫu cùng hướng, cả hai thường tăng dần nhưng có vai trò khác nhau.

### Con trỏ đọc và con trỏ ghi

Giả sử cần loại bỏ các phần tử bằng 0 khỏi mảng tại chỗ, giữ thứ tự các phần tử còn lại. Dùng:

- read: duyệt từng phần tử đầu vào.
- write: vị trí tiếp theo để ghi một phần tử được giữ lại.

    function remove_zeros(a):
        write = 0

        for read = 0 to length(a) - 1:
            if a[read] != 0:
                a[write] = a[read]
                write = write + 1

        return write

Sau khi chạy, đoạn a[0..write-1] chứa các phần tử khác 0 theo đúng thứ tự ban đầu. Mỗi phần tử được đọc một lần; mỗi phần tử được giữ lại được ghi tối đa một lần.

Thời gian là O(n), bộ nhớ phụ là O(1). Mảng được sửa trực tiếp, và phần sau vị trí write không được xem là kết quả hợp lệ.

### Bất biến của hai con trỏ

Trước mỗi lần đọc phần tử mới, có thể duy trì bất biến:

- Đoạn a[0..write-1] chứa đúng các phần tử khác 0 đã đọc, theo thứ tự ban đầu.
- read chỉ về phần tử tiếp theo chưa được xử lý.
- 0 <= write <= read.

Khi gặp phần tử khác 0, ta ghi nó vào a[write] rồi tăng write. Khi gặp 0, chỉ tăng read. Bất biến được giữ sau mỗi bước và kết thúc khi toàn bộ phần tử đã được đọc.

## 4. Cửa sổ trượt là gì?

Cửa sổ trượt (sliding window) là một đoạn liên tiếp của mảng hoặc chuỗi, thường được biểu diễn bằng hai đầu mút:

\[
[left,right]
\]

Kích thước cửa sổ là right - left + 1 khi cửa sổ không rỗng. Ta dịch đầu phải để đưa phần tử mới vào cửa sổ, rồi có thể dịch đầu trái để loại bỏ phần tử không còn phù hợp.

Khác với việc tính lại mọi đoạn con từ đầu, cửa sổ trượt cập nhật trạng thái dựa trên thay đổi nhỏ:

- Khi tăng right, thêm a[right] vào tổng, tần suất hoặc cấu trúc đang duy trì.
- Khi tăng left, loại a[left] khỏi trạng thái.

Nhờ vậy, mỗi phần tử thường được thêm một lần và loại ra tối đa một lần.

Có hai dạng phổ biến:

- **Cửa sổ kích thước cố định:** độ dài cửa sổ luôn bằng k.
- **Cửa sổ kích thước thay đổi:** độ dài được điều chỉnh để duy trì một điều kiện.

## 5. Cửa sổ kích thước cố định

Cho mảng số và số nguyên k. Tìm tổng lớn nhất của một đoạn liên tiếp có đúng k phần tử.

Nếu tính tổng từng cửa sổ từ đầu, mỗi cửa sổ cần O(k) phép cộng; có khoảng n-k+1 cửa sổ, tổng thời gian O(nk).

Ta có thể cải thiện bằng cách trượt cửa sổ:

1. Tính tổng của k phần tử đầu.
2. Khi dịch sang phải một vị trí, trừ phần tử rời cửa sổ.
3. Cộng phần tử mới đi vào cửa sổ.

Công thức:

\[
sum_{\text{new}}
=sum_{\text{old}}-a[left]+a[right+1]
\]

Mã giả:

    function max_fixed_window_sum(a, k):
        n = length(a)
        if k <= 0 or k > n:
            return INVALID

        window_sum = 0
        for i = 0 to k - 1:
            window_sum = window_sum + a[i]

        best = window_sum

        for right = k to n - 1:
            window_sum = window_sum - a[right - k] + a[right]
            best = max(best, window_sum)

        return best

Mỗi phần tử tham gia một số phép cộng và trừ hằng số lần:

- Thời gian: O(n).
- Bộ nhớ phụ: O(1).

Kỹ thuật này áp dụng được cả khi mảng có số âm, vì kích thước cửa sổ luôn cố định; không cần tính chất đơn điệu của tổng theo độ dài.

## 6. Cửa sổ thay đổi: tìm đoạn dài nhất có tổng không vượt quá K

Giả sử các phần tử đều không âm. Cần tìm đoạn liên tiếp dài nhất có tổng không vượt quá K.

Ta duy trì tổng của cửa sổ hiện tại:

1. Tăng right, thêm phần tử mới vào tổng.
2. Nếu tổng vượt K, tăng left và trừ các phần tử bị loại cho đến khi tổng không vượt K.
3. Cập nhật độ dài tốt nhất.

    function longest_sum_at_most_k(a, K):
        left = 0
        window_sum = 0
        best = 0

        for right = 0 to length(a) - 1:
            window_sum = window_sum + a[right]

            while left <= right and window_sum > K:
                window_sum = window_sum - a[left]
                left = left + 1

            best = max(best, right - left + 1)

        return best

### Vì sao yêu cầu phần tử không âm?

Khi mọi phần tử không âm:

- Mở rộng cửa sổ sang phải không làm tổng giảm.
- Thu hẹp cửa sổ từ trái sang phải không làm tổng tăng.

Do đó, nếu tổng đang vượt K, việc loại dần phần tử bên trái có thể khôi phục điều kiện. Nếu mảng có số âm, việc mở rộng có thể làm tổng giảm và việc thu hẹp có thể làm tổng tăng; quy tắc tham lam này không còn đúng nói chung.

Ví dụ, với mảng có cả số âm, một cửa sổ hiện tại có tổng lớn hơn K vẫn có thể trở nên hợp lệ khi thêm một phần tử âm ở bên phải. Nếu thuật toán đã loại các phần tử bên trái trước đó, nó có thể bỏ lỡ đoạn tối ưu.

### Ví dụ

Cho:

\[
a=[2,1,3,2,4],\qquad K=7
\]

Một số cửa sổ hợp lệ:

- [2,1,3], tổng 6, độ dài 3.
- [1,3,2], tổng 6, độ dài 3.
- [2,4], tổng 6, độ dài 2.

Độ dài lớn nhất là 3.

### Độ phức tạp

Vòng for làm right tăng từ 0 đến n-1, đúng n lần. Vòng while có thể chạy nhiều lần trong một lượt của for, nhưng left chỉ tăng từ 0 đến tối đa n. Tổng số lần chạy thân while trên toàn bộ thuật toán không vượt quá n.

Vì vậy, thời gian tổng thể là O(n), không phải O(n²). Bộ nhớ phụ là O(1).

## 7. Cửa sổ thay đổi: đoạn ngắn nhất có tổng ít nhất S

Với các phần tử dương, ta có thể tìm đoạn liên tiếp ngắn nhất có tổng ít nhất S.

Thuật toán mở rộng đầu phải cho đến khi tổng đạt ngưỡng. Khi cửa sổ đã đủ lớn, ghi nhận độ dài rồi liên tục thu hẹp đầu trái khi điều kiện vẫn còn đúng:

    function min_length_sum_at_least(a, S):
        n = length(a)
        if n == 0:
            return 0
        if S <= 0:
            return 1

        left = 0
        window_sum = 0
        best = INFINITY

        for right = 0 to n - 1:
            window_sum = window_sum + a[right]

            while window_sum >= S:
                best = min(best, right - left + 1)
                window_sum = window_sum - a[left]
                left = left + 1

        if best == INFINITY:
            return 0
        return best

Vì các phần tử dương, khi tăng right, tổng không giảm; khi tăng left, tổng giảm. Do đó, mỗi khi cửa sổ đạt ngưỡng, ta có thể thu hẹp nó để tìm đoạn ngắn hơn kết thúc tại right.

Ví dụ:

\[
a=[2,1,3,2,4],\qquad S=5
\]

Một số đoạn đạt ngưỡng:

- [2,1,3]: tổng 6, độ dài 3.
- [3,2]: tổng 5, độ dài 2.
- [2,4]: tổng 6, độ dài 2.

Độ dài nhỏ nhất là 2.

Mỗi phần tử được thêm vào một lần và bị loại khỏi cửa sổ tối đa một lần. Vì vậy, thời gian O(n), bộ nhớ phụ O(1).

Nếu có số âm, mẫu cửa sổ này không còn bảo đảm tìm được đoạn ngắn nhất. Với bài toán tổng đoạn con có số âm, có thể cần dùng tổng tiền tố kết hợp bảng băm hoặc deque đơn điệu, tùy yêu cầu cụ thể.

## 8. Cửa sổ trượt trên chuỗi: đoạn dài nhất không có ký tự lặp

Cho chuỗi s, tìm độ dài đoạn con liên tiếp dài nhất mà mọi ký tự đều khác nhau.

Ta dùng cửa sổ [left,right] và một bảng lưu tần suất ký tự trong cửa sổ. Khi thêm ký tự mới ở right, nếu ký tự đó bị lặp, dịch left và giảm tần suất các ký tự bị loại cho đến khi cửa sổ không còn ký tự lặp.

    function longest_unique_substring(s):
        frequency = empty_map()
        left = 0
        best = 0

        for right = 0 to length(s) - 1:
            ch = s[right]
            frequency[ch] = frequency.get(ch, 0) + 1

            while frequency[ch] > 1:
                old = s[left]
                frequency[old] = frequency[old] - 1
                left = left + 1

            best = max(best, right - left + 1)

        return best

Ví dụ với chuỗi abcaef:

- Khi thêm a ở vị trí thứ tư, cửa sổ đang chứa một a trước đó.
- Ta dịch left qua ký tự a cũ và các ký tự đứng trước nó.
- Cửa sổ mới không còn ký tự lặp và tiếp tục được mở rộng.

Mỗi ký tự được thêm một lần và bị loại tối đa một lần. Với bảng băm có thao tác trung bình O(1), thời gian kỳ vọng là O(n); bộ nhớ tối đa O(σ), trong đó σ là số ký tự khác nhau có thể xuất hiện trong cửa sổ, và cũng không vượt quá O(n).

Một cách khác là lưu vị trí xuất hiện gần nhất của từng ký tự. Khi gặp ký tự lặp, có thể nhảy left trực tiếp đến sau vị trí xuất hiện trước đó, miễn là vị trí cũ còn nằm trong cửa sổ hiện tại.

## 9. Vì sao while lồng nhau có thể chỉ tốn O(n)?

Xét cấu trúc:

    left = 0
    for right = 0 to n - 1:
        add(a[right])
        while window_is_invalid():
            remove(a[left])
            left = left + 1

Nhìn theo cú pháp, có một vòng for chứa một vòng while. Cách đếm máy móc n lần cho vòng ngoài nhân với tối đa n lần cho vòng trong sẽ cho O(n²), nhưng đó không phải cách đếm đúng cho cấu trúc này.

Ta cần đếm tổng số lần thân vòng while được thực hiện:

- right chỉ tăng, từ 0 đến n-1: tối đa n lần dịch.
- left chỉ tăng, từ 0 đến n: tối đa n lần dịch.
- Mỗi lần lặp của while làm left tăng ít nhất một đơn vị.

Vì left không quay lại vị trí cũ, tổng số lần chạy while trên toàn bộ chương trình không vượt quá n. Tổng công việc là:

\[
O(n)+O(n)=O(n)
\]

Đây là phân tích tổng số lần thực hiện (aggregate analysis). Vòng lặp trong có thể chạy nhiều lần ở một lượt ngoài, nhưng những lần chạy đó tiêu thụ một lượng dịch chuyển hữu hạn của left.

## 10. Dùng thế năng để nhìn số lần dịch chuyển

Ta cũng có thể diễn giải bằng phương pháp thế năng. Đặt thế năng:

\[
\Phi=right-left+1
\]

là kích thước cửa sổ hiện tại, với quy ước \(\Phi=0\) khi cửa sổ rỗng.

Khi tăng right, thế năng tăng nhiều nhất 1. Khi tăng left, thế năng giảm 1. Thế năng luôn không âm và không thể giảm vô hạn. Do đó, số lần thu hẹp cửa sổ bị chặn bởi tổng số lần mở rộng cộng với thế năng ban đầu.

Cách nhìn này hữu ích khi cần phân tích các cấu trúc có một số thao tác tốn kém nhưng được bù bởi những thay đổi trạng thái trước đó. Với cửa sổ trượt đơn giản, đếm tổng số lần con trỏ dịch chuyển thường đã đủ.

## 11. Khi nào vòng while lồng nhau thực sự là O(n²)?

Không phải mọi vòng while lồng nhau đều có thời gian tuyến tính. Xét:

    for i = 0 to n - 1:
        j = 0
        while j < n:
            process(a[i], a[j])
            j = j + 1

Ở mỗi vòng ngoài, j được đặt lại về 0 và chạy qua n vị trí. Có n lượt ngoài, mỗi lượt thực hiện n lần:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

Khác biệt nằm ở việc con trỏ j có được giữ tiến độ giữa các lượt ngoài hay không. Trong cửa sổ trượt, left tiếp tục từ vị trí trước đó và chỉ tăng. Trong ví dụ này, j bị khởi động lại nên tổng số lần dịch chuyển có thể là n².

Một ví dụ khác là:

    for i = 0 to n - 1:
        j = i + 1
        while j < n:
            compare(a[i], a[j])
            j = j + 1

Vòng trong xét mọi phần tử phía sau i. Tổng số lần so sánh là:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Vì vậy, cần theo dõi tổng số lần thực hiện thân vòng lặp, không chỉ nhìn độ sâu lồng nhau hoặc tên vòng lặp.

## 12. Bảng so sánh các mẫu hai con trỏ và cửa sổ

| Mẫu | Cách di chuyển | Điều kiện thường cần | Độ phức tạp điển hình |
|---|---|---|---|
| Hai đầu trên mảng tăng dần | left tăng, right giảm | Có thứ tự để loại bỏ đầu mút | O(n) |
| Đọc và ghi | Cả hai tăng, write không vượt read | Có thể quyết định giữ/bỏ từng phần tử | O(n) |
| Cửa sổ cố định | Cùng dịch sang phải | Kích thước k không đổi | O(n) |
| Cửa sổ biến đổi | right mở rộng, left thu hẹp | Điều kiện có tính đơn điệu phù hợp | O(n) |
| Hai vòng lặp đặt lại con trỏ trong | Con trỏ trong quay về đầu mỗi lượt | Không có tiến độ chung được giữ lại | Có thể O(n²) |

Các cận trong bảng là trường hợp điển hình khi mỗi thao tác cập nhật trạng thái có chi phí hằng số. Nếu dùng cây cân bằng, heap hoặc cấu trúc khác có chi phí O(log n) cho mỗi cập nhật, cần nhân thêm chi phí đó.

## 13. Điều kiện đơn điệu quyết định cửa sổ có đúng hay không

Một cửa sổ trượt hiệu quả thường dựa trên khả năng biết rằng khi thêm hoặc bỏ phần tử, điều kiện thay đổi theo một hướng có thể dự đoán.

Ví dụ với tổng các phần tử không âm:

- Thêm phần tử: tổng không giảm.
- Bỏ phần tử ở trái: tổng không tăng.

Nhờ vậy, khi tổng vượt K, việc bỏ dần phần tử bên trái có thể khôi phục điều kiện tổng không vượt K.

Với bài toán ký tự không lặp:

- Thêm ký tự có thể tạo ra vi phạm.
- Bỏ ký tự từ trái chỉ làm giảm tần suất trong cửa sổ.
- Khi ký tự bị lặp đã được loại đủ, điều kiện hợp lệ được khôi phục.

Nếu điều kiện không có tính chất này, việc bỏ đầu trái có thể làm mất một nghiệm tối ưu hoặc khiến thuật toán không thể biết khi nào nên dừng. Trước khi dùng sliding window, hãy chứng minh rằng mỗi lần mở rộng và thu hẹp có tác động phù hợp đến điều kiện.

## 14. Bất biến vòng lặp và chứng minh tính đúng

Một bất biến (loop invariant) là mệnh đề phải đúng trước và sau mỗi vòng lặp. Với hai con trỏ hoặc cửa sổ trượt, bất biến giúp giải thích thuật toán đang duy trì điều gì.

Một bất biến hữu ích thường gồm:

1. **Phạm vi:** left và right luôn nằm trong giới hạn hợp lệ.
2. **Nội dung cửa sổ:** tổng, tần suất hoặc trạng thái đang lưu đúng với đoạn [left,right].
3. **Tính hợp lệ:** sau bước điều chỉnh, cửa sổ thỏa điều kiện cần duy trì.
4. **Tính đầy đủ:** các vị trí đã bỏ qua không thể tạo ra đáp án tốt hơn, dựa trên tính chất của bài toán.

Chứng minh đúng thường có ba phần:

- **Khởi tạo:** bất biến đúng trước lần lặp đầu.
- **Duy trì:** nếu bất biến đúng trước một lượt, các phép cập nhật giữ nó đúng sau lượt đó.
- **Kết thúc:** khi vòng lặp dừng, bất biến và điều kiện dừng đủ để suy ra kết quả.

Ví dụ tìm cặp tổng trên mảng tăng dần: sau mỗi bước, mọi cặp bị loại đều đã được chứng minh không thể đạt tổng mục tiêu. Khi left >= right, không còn cặp chỉ số hợp lệ nào chưa xét; nếu chưa trả về kết quả thì không tồn tại cặp thỏa mãn.

## 15. Những lỗi thường gặp

**Dùng hai con trỏ trên dữ liệu chưa sắp xếp mà vẫn bỏ đầu mút.** Lập luận loại bỏ chỉ đúng khi thứ tự dữ liệu bảo đảm bất đẳng thức cần thiết.

**Dùng sliding window cho tổng có số âm mà không chứng minh tính đơn điệu.** Khi có số âm, mở rộng và thu hẹp có thể làm tổng đổi theo cả hai hướng.

**Tính lại toàn bộ tổng cửa sổ sau mỗi lần dịch.** Nếu mỗi lần lại duyệt k phần tử, thời gian có thể thành O(nk). Hãy cập nhật bằng cách thêm phần tử mới và loại phần tử cũ.

**Cho rằng hai vòng lặp lồng nhau luôn là O(n²).** Cần đếm tổng số lần thân vòng trong chạy; con trỏ đơn điệu có thể chỉ dịch chuyển O(n) lần.

**Cho rằng mọi while lồng nhau đều là O(n).** Nếu con trỏ trong bị đặt lại hoặc có thể duyệt lại cùng phạm vi ở mỗi lượt ngoài, tổng công việc có thể là O(n²).

**Cập nhật tổng hoặc tần suất sai thứ tự.** Khi tăng left, phải loại đúng phần tử cũ trước hoặc đồng thời với việc dịch chỉ số.

**Tràn số khi cộng hai phần tử.** Trong bài tìm cặp tổng, nếu giá trị phần tử lớn, phép cộng a[left] + a[right] có thể vượt miền của kiểu số đang dùng. Hãy dùng kiểu số đủ rộng hoặc kiểm tra phép cộng an toàn.

**Quên cửa sổ rỗng và đầu vào biên.** Cần kiểm tra mảng rỗng, k <= 0, k > n, không tồn tại đoạn thỏa điều kiện và trường hợp chỉ có một phần tử.

**Nhầm đoạn con liên tiếp với tập con bất kỳ.** Sliding window xử lý đoạn liên tiếp; bài toán chọn phần tử không cần liền nhau thường cần kỹ thuật khác.

## 16. Quy trình chọn và phân tích kỹ thuật

Khi gặp bài toán trên mảng hoặc chuỗi, hãy thực hiện:

1. **Xác định yêu cầu:** tìm cặp, đoạn liên tiếp, độ dài, tổng, tần suất hay biến đổi mảng?
2. **Kiểm tra dữ liệu:** mảng có được sắp xếp không? Có số âm không? Ký tự có miền giá trị hữu hạn không?
3. **Chọn mẫu con trỏ:** hai đầu, cùng hướng, đọc/ghi hay cửa sổ cố định/biến đổi?
4. **Định nghĩa trạng thái cửa sổ:** tổng, số phần tử khác nhau, tần suất hoặc đại lượng cần duy trì.
5. **Viết điều kiện mở rộng và thu hẹp:** xác định chính xác khi nào tăng right, khi nào tăng left.
6. **Nêu bất biến:** mô tả nội dung đoạn đang xét và tính chất được giữ.
7. **Chứng minh không bỏ sót nghiệm:** giải thích vì sao đầu mút bị loại không thể tạo ra đáp án tốt hơn.
8. **Đếm tổng số lần dịch chuyển:** mỗi con trỏ tăng hoặc giảm bao nhiêu lần trong toàn bộ thuật toán?
9. **Tính chi phí cập nhật:** phép toán trên tổng, bảng băm hoặc cấu trúc phụ có chi phí bao nhiêu?
10. **Kiểm tra trường hợp biên:** dữ liệu rỗng, đoạn không tồn tại, phần tử trùng, số âm và giá trị mục tiêu biên.

Một lời giải tốt cần giải thích cả điều kiện áp dụng lẫn lý do độ phức tạp. Chỉ viết “hai con trỏ nên O(n)” là chưa đủ nếu chưa chứng minh mỗi con trỏ chỉ di chuyển hữu hạn lần.

## 17. Bài tập tự kiểm tra

**Bài 1.** Một mảng tăng dần có n phần tử. Dùng hai con trỏ từ hai đầu để tìm cặp có tổng bằng X. Vì sao thuật toán có thời gian O(n)?

Đáp án: Mỗi bước tăng left hoặc giảm right; cả hai chỉ đi qua tối đa n vị trí, nên tổng số vòng lặp là O(n).

**Bài 2.** Một vòng for tăng right từ 0 đến n-1, bên trong có while tăng left; left không bao giờ giảm hoặc đặt lại. Tổng số lần thân while chạy tối đa là bao nhiêu?

Đáp án: Tối đa n lần, vì mỗi lần chạy làm left tăng ít nhất một và left chỉ có thể tăng đến n.

**Bài 3.** Với mảng có số âm, thuật toán cửa sổ trượt tìm đoạn dài nhất có tổng không vượt K có luôn đúng không?

Đáp án: Không. Số âm làm mất tính đơn điệu của tổng khi mở rộng hoặc thu hẹp cửa sổ; cần phương pháp khác hoặc một chứng minh bổ sung.

**Bài 4.** Cửa sổ cố định kích thước k có thể cập nhật tổng trong O(1) mỗi lần dịch như thế nào?

Đáp án: Lấy tổng cũ, trừ phần tử rời khỏi cửa sổ và cộng phần tử mới đi vào.

**Bài 5.** Vì sao đoạn mã đặt j = 0 ở đầu mỗi lượt for i, rồi chạy while j < n, có thời gian Θ(n²)?

Đáp án: Vì j bị đặt lại n lần; mỗi lượt ngoài chạy vòng trong n lần, tổng cộng n² lần.

## 18. Kết luận

Hai con trỏ và cửa sổ trượt giúp xử lý nhiều bài toán trên mảng, chuỗi và đoạn liên tiếp hiệu quả. Tìm cặp trên mảng đã sắp xếp dựa vào việc loại bỏ đầu mút không thể tạo nghiệm; cửa sổ trượt dựa vào việc cập nhật trạng thái khi thêm hoặc bỏ phần tử. Với các điều kiện đơn điệu phù hợp, mỗi con trỏ chỉ cần di chuyển qua dữ liệu một số lần bị chặn, nên thuật toán thường đạt O(n).

Một vòng while nằm trong vòng for không tự động làm thuật toán thành O(n²). Cần đếm tổng số lần dịch chuyển trong toàn bộ quá trình. Nếu con trỏ được giữ tiến độ và chỉ tăng, tổng số lần chạy vòng trong có thể là tuyến tính; nếu con trỏ bị đặt lại và duyệt lại phạm vi ở mỗi lượt ngoài, chi phí có thể là bậc hai. Bất biến vòng lặp và chứng minh tính đơn điệu là cơ sở để xác nhận cả tính đúng lẫn độ phức tạp.
