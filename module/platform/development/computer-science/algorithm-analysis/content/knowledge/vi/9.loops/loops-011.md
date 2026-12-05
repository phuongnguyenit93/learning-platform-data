# Hai con trỏ, cửa sổ trượt và các vòng while lồng nhau

Nhiều thuật toán trên mảng và chuỗi cần xét các cặp vị trí, đoạn liên tiếp hoặc phần tử kế tiếp thỏa một điều kiện. Cách viết trực tiếp thường dùng hai vòng lặp lồng nhau, dẫn đến thời gian \(O(n^2)\). Trong một số bài toán, ta có thể dùng **hai con trỏ** (two pointers) hoặc **cửa sổ trượt** (sliding window) để tránh xét lại những phần tử đã biết, nhờ đó giảm thời gian xuống \(O(n)\).

Điểm quan trọng không nằm ở việc chương trình có hai biến chỉ số hay có một vòng while nằm trong vòng while. Điều quyết định độ phức tạp là **mỗi con trỏ di chuyển bao nhiêu lần**, có quay lui hay đặt lại hay không, và điều kiện bài toán có cho phép loại bỏ một phần miền tìm kiếm một cách an toàn hay không. Một vòng while lồng nhau vẫn có thể có tổng thời gian tuyến tính nếu con trỏ bên trong chỉ tiến về phía trước trong toàn bộ thuật toán. Ngược lại, nếu con trỏ được đặt lại ở mỗi lượt ngoài, tổng số bước có thể là bậc hai.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung vào cách tổ chức con trỏ, xác định bất biến và đếm tổng số lần di chuyển để phân tích vòng lặp.

## 1. Con trỏ trong thuật toán là gì?

Trong bài học này, **con trỏ** thường là một biến chỉ số xác định vị trí hiện tại trong mảng hoặc chuỗi. Nó không nhất thiết là con trỏ bộ nhớ trong ngôn ngữ lập trình.

Ví dụ:

- **left** chỉ vị trí đầu của một đoạn đang xét.
- **right** chỉ vị trí cuối hoặc vị trí phần tử vừa được thêm vào đoạn.
- **slow** di chuyển một bước mỗi lượt.
- **fast** di chuyển hai bước mỗi lượt.
- **i** và **j** duyệt hai dãy đã sắp xếp.

Một thuật toán hai con trỏ sử dụng hai vị trí để thu hẹp, mở rộng hoặc đồng bộ hóa miền xử lý. Mẫu này thường tận dụng một trong các đặc điểm:

1. Dữ liệu đã được sắp xếp.
2. Hai con trỏ chỉ di chuyển theo một chiều.
3. Khi điều kiện không thỏa, có thể chứng minh một vùng ứng viên không cần xét lại.
4. Cửa sổ hiện tại duy trì một thuộc tính có thể cập nhật nhanh khi thêm hoặc bỏ phần tử.

Nếu không có đặc điểm như vậy, việc dùng hai biến chỉ số không tự động làm thuật toán nhanh hơn.

## 2. Hai con trỏ ở hai đầu một dãy đã sắp xếp

### 2.1. Bài toán tìm cặp có tổng bằng mục tiêu

Cho mảng tăng dần \(A[0\ldots n-1]\) và số nguyên \(K\). Cần tìm hai chỉ số \(i<j\) sao cho:

\[
A[i]+A[j]=K.
\]

Cách vét cạn thử mọi cặp có hai vòng lặp, tốn \(O(n^2)\) thời gian và \(O(1)\) bộ nhớ phụ.

Vì mảng đã sắp xếp, ta có thể đặt một con trỏ ở đầu và một con trỏ ở cuối:

~~~text
left = 0
right = n - 1

while left < right:
    total = A[left] + A[right]

    if total == K:
        return (left, right)
    else if total < K:
        left = left + 1
    else:
        right = right - 1

return NOT_FOUND
~~~

Mỗi bước loại bỏ ít nhất một chỉ số khỏi miền tìm kiếm.

### 2.2. Vì sao cách di chuyển đúng?

Giả sử \(A[left]+A[right]<K\). Vì \(A\) tăng dần, với mọi \(j\le right\):

\[
A[left]+A[j]\le A[left]+A[right]<K.
\]

Do đó, **left** không thể ghép với bất kỳ phần tử nào từ **left+1** đến **right**. Ta có thể tăng **left** mà không bỏ sót nghiệm. Trong cài đặt thực tế, nên dùng kiểu số đủ rộng cho **total** để phép cộng không tràn miền biểu diễn.

Tương tự, nếu \(A[left]+A[right]>K\), với mọi \(i\ge left\):

\[
A[i]+A[right]\ge A[left]+A[right]>K.
\]

Vì vậy, **right** không thể tạo thành cặp hợp lệ với bất kỳ phần tử nào trong miền còn lại; ta giảm **right**.

Nếu tổng bằng \(K\), ta đã tìm thấy một cặp hợp lệ.

### 2.3. Phân tích độ phức tạp

**left** chỉ tăng và **right** chỉ giảm. Mỗi con trỏ di chuyển tối đa \(n\) lần, và mỗi lượt vòng lặp thực hiện một số thao tác hằng số. Vì vậy:

\[
T(n)=O(n),\qquad S(n)=O(1).
\]

Đây là thời gian tuyến tính sau khi mảng đã được sắp xếp. Nếu đầu vào ban đầu chưa sắp xếp và phải sắp xếp trước, tổng thời gian thường là \(O(n\log n)\), chưa kể lựa chọn thuật toán sắp xếp và yêu cầu giữ chỉ số gốc.

### 2.4. Ví dụ

Cho:

\[
A=[1,2,4,6,8,9],\qquad K=10.
\]

- Bắt đầu ở 1 và 9: tổng 10, tìm được cặp.
- Nếu \(K=11\), bắt đầu 1 và 9 có tổng 10 nhỏ hơn 11, tăng **left**.
- Khi đó 2 và 9 có tổng 11, tìm được cặp.

Cách tiếp cận không cần thử mọi cặp vì tính tăng dần cho phép loại bỏ một hàng hoặc một cột ứng viên trong không gian các cặp.

## 3. Hai con trỏ cùng chiều

Không phải mọi mẫu hai con trỏ đều bắt đầu ở hai đầu. Một mẫu phổ biến là hai con trỏ cùng di chuyển từ trái sang phải.

### 3.1. Hai dãy đã sắp xếp

Cho hai dãy tăng dần \(A\) và \(B\), có lần lượt \(n\) và \(m\) phần tử. Ta muốn trộn chúng thành một dãy tăng dần.

Dùng **i** cho dãy A và **j** cho dãy B:

~~~text
i = 0
j = 0
result = empty array

while i < n and j < m:
    if A[i] <= B[j]:
        append A[i] to result
        i = i + 1
    else:
        append B[j] to result
        j = j + 1

while i < n:
    append A[i] to result
    i = i + 1

while j < m:
    append B[j] to result
    j = j + 1
~~~

Ở mỗi lượt, ta chọn phần tử nhỏ hơn trong hai phần tử đầu chưa dùng. Vì hai dãy đã sắp xếp, phần tử được chọn chắc chắn không lớn hơn bất kỳ phần tử nào còn lại trong cả hai dãy.

Mỗi phần tử được đưa vào kết quả đúng một lần. Tổng thời gian là:

\[
O(n+m),
\]

và mảng kết quả cần \(O(n+m)\) bộ nhớ.

### 3.2. Nhanh và chậm

Một mẫu khác dùng hai con trỏ có tốc độ di chuyển khác nhau. Ví dụ, trong danh sách liên kết:

~~~text
slow = head
fast = head

while fast != null and fast.next != null:
    slow = slow.next
    fast = fast.next.next

return slow
~~~

Sau mỗi vòng lặp, **slow** đi một nút và **fast** đi hai nút. Khi **fast** đến cuối danh sách, **slow** nằm gần giữa danh sách.

Nếu danh sách có \(n\) nút, số vòng lặp là \(O(n)\), bộ nhớ phụ \(O(1)\). Mẫu này hữu ích khi muốn tìm nút giữa mà không cần đếm trước độ dài danh sách.

### 3.3. Phát hiện chu trình bằng Floyd

Trong danh sách liên kết có thể có chu trình. Dùng hai con trỏ bắt đầu cùng đầu danh sách; **slow** đi một bước và **fast** đi hai bước. Nếu có chu trình, hai con trỏ cuối cùng sẽ gặp nhau bên trong chu trình. Nếu không có chu trình, **fast** hoặc **fast.next** sẽ bằng null.

~~~text
slow = head
fast = head

while fast != null and fast.next != null:
    slow = slow.next
    fast = fast.next.next

    if slow == fast:
        return HAS_CYCLE

return NO_CYCLE
~~~

Thuật toán có thời gian \(O(n)\) và bộ nhớ phụ \(O(1)\). Để chứng minh phần phát hiện chu trình, có thể xét vị trí tương đối của hai con trỏ trong chu trình: mỗi lượt, khoảng cách có hướng giữa chúng thay đổi một đơn vị theo modulo độ dài chu trình, nên cuối cùng bằng 0.

Cần kiểm tra điều kiện **fast != null** trước khi truy cập **fast.next**; thứ tự kiểm tra là một phần của tính an toàn chương trình.

## 4. Cửa sổ trượt là gì?

Cửa sổ trượt là một đoạn liên tiếp của mảng hoặc chuỗi, được xác định bởi hai biên. Thay vì tính lại thuộc tính của đoạn từ đầu sau mỗi lần dịch, ta cập nhật trạng thái bằng cách:

- Thêm phần tử mới ở biên phải.
- Loại bỏ phần tử cũ ở biên trái.
- Duy trì một thông tin tóm tắt như tổng, số lượng, tần suất hoặc tập phần tử hiện có.

Ta thường biểu diễn cửa sổ bằng đoạn nửa mở:

\[
[left,right),
\]

bao gồm các chỉ số từ **left** đến **right-1**. Cách viết này giúp độ dài cửa sổ bằng **right-left**, và cửa sổ rỗng khi **left == right**.

Có hai nhóm phổ biến:

1. **Cửa sổ kích thước cố định:** độ dài cửa sổ luôn bằng \(k\).
2. **Cửa sổ kích thước thay đổi:** mở rộng hoặc thu hẹp để duy trì một điều kiện.

## 5. Cửa sổ trượt kích thước cố định

### 5.1. Bài toán tổng lớn nhất của đoạn dài k

Cho mảng số \(A\) có \(n\) phần tử và số nguyên \(k\), với \(1\le k\le n\). Tìm tổng lớn nhất của một đoạn liên tiếp có đúng \(k\) phần tử.

Cách trực tiếp tính tổng cho từng đoạn có thể tốn \(O(nk)\). Cửa sổ trượt giữ tổng hiện tại:

~~~text
window_sum = sum(A[0 .. k-1])
best = window_sum

for right = k to n - 1:
    window_sum = window_sum - A[right - k]
    window_sum = window_sum + A[right]
    best = max(best, window_sum)

return best
~~~

Khi dịch cửa sổ sang phải một vị trí, chỉ cần bỏ phần tử ở đầu cũ và thêm phần tử mới ở cuối. Mỗi bước mất \(O(1)\), có \(n-k\) bước, nên:

\[
T(n)=O(n),\qquad S(n)=O(1).
\]

### 5.2. Bất biến của cửa sổ cố định

Trước mỗi lần cập nhật, **window_sum** bằng tổng của đúng \(k\) phần tử trong cửa sổ hiện tại.

- Cơ sở: tổng ban đầu được tính từ \(A[0]\) đến \(A[k-1]\).
- Duy trì: bỏ phần tử đầu cũ và thêm phần tử mới ở cuối, nên tổng được cập nhật chính xác cho cửa sổ kế tiếp.
- Kết thúc: mọi cửa sổ độ dài \(k\) đã được xét và **best** là tổng lớn nhất.

Bất biến giúp chứng minh thuật toán không bỏ sót đoạn nào và không tính nhầm tổng.

### 5.3. Ví dụ

Cho \(A=[2,1,5,1,3,2]\) và \(k=3\).

Các tổng cửa sổ:

- \([2,1,5]\): 8.
- \([1,5,1]\): 7.
- \([5,1,3]\): 9.
- \([1,3,2]\): 6.

Kết quả là 9.

## 6. Cửa sổ trượt kích thước thay đổi

Với cửa sổ thay đổi, **right** mở rộng đoạn và **left** thu hẹp đoạn khi điều kiện không còn thỏa. Mẫu chung:

~~~text
left = 0
state = initial_state

for right = 0 to n - 1:
    add A[right] to state

    while left <= right and window is invalid:
        remove A[left] from state
        left = left + 1

    if left <= right:
        update answer using window [left, right]
~~~

Cấu trúc này thường có hai vòng lặp lồng nhau. Tuy nhiên, nếu **right** tăng từ 0 đến \(n-1\) và **left** chỉ tăng, tổng số lần chạy thân vòng while không vượt quá \(n\). Vì vậy tổng thời gian là \(O(n)\), với điều kiện mỗi thao tác thêm, bỏ và kiểm tra hợp lệ có chi phí \(O(1)\).

Điều kiện “cửa sổ không hợp lệ” phải có tính chất phù hợp. Khi bỏ phần tử ở trái, ta cần biết việc thu hẹp sẽ khôi phục điều kiện hoặc tiếp tục tiến gần đến một cửa sổ hợp lệ.

## 7. Ví dụ: đoạn dài nhất có tổng không vượt quá K

Giả sử mảng chứa các số nguyên không âm và cần tìm đoạn liên tiếp dài nhất có tổng không vượt quá \(K\), với \(K\ge0\).

~~~text
left = 0
window_sum = 0
best_length = 0

for right = 0 to n - 1:
    window_sum = window_sum + A[right]

    while window_sum > K:
        window_sum = window_sum - A[left]
        left = left + 1

    best_length = max(best_length, right - left + 1)

return best_length
~~~

### 7.1. Vì sao cần số không âm?

Với các phần tử không âm, khi mở rộng cửa sổ sang phải, tổng không giảm. Khi bỏ phần tử ở trái, tổng không tăng. Do đó, nếu tổng vượt \(K\), thu hẹp từ trái là cách phù hợp để khôi phục điều kiện.

Nếu mảng có số âm, tính đơn điệu này mất đi. Ví dụ, cửa sổ có tổng vượt \(K\) có thể trở thành hợp lệ khi thêm một số âm ở bên phải. Ngược lại, bỏ phần tử âm ở bên trái có thể làm tổng tăng. Vì vậy, mẫu trên không còn bảo đảm tìm được đoạn dài nhất khi có số âm.

Với dữ liệu có số âm, có thể cần tiền tố tổng kết hợp cấu trúc dữ liệu như deque đơn điệu, cây cân bằng hoặc một kỹ thuật khác tùy yêu cầu.

### 7.2. Bất biến và tính đúng đắn

Sau vòng while, cửa sổ \([left,right]\) có tổng không vượt \(K\), hoặc là cửa sổ rỗng nếu phần tử hiện tại lớn hơn \(K\).

Với số không âm, mọi điểm bắt đầu nhỏ hơn **left** đều đã bị loại bỏ vì tổng vượt \(K\). Nếu một điểm bắt đầu bị loại trong lượt **right** hiện tại, tổng của đoạn từ điểm đó đến **right** đã vượt \(K\) ngay trước khi bỏ phần tử trái. Nếu nó bị loại ở một lượt trước, tổng của đoạn tương ứng khi đó đã vượt \(K\); việc kéo dài đầu phải đến **right** hiện tại chỉ có thể làm tổng giữ nguyên hoặc tăng vì các phần tử không âm. Do đó, không có điểm bắt đầu nào nhỏ hơn **left** tạo được đoạn hợp lệ kết thúc tại **right**.

Do đó, **right-left+1** là độ dài lớn nhất của đoạn hợp lệ kết thúc tại **right**. Lấy cực đại qua mọi **right** cho đáp án toàn cục.

### 7.3. Phân tích tổng số lần lặp

Vòng for chạy \(n\) lần. Mỗi phần tử được thêm vào **window_sum** đúng một lần. Con trỏ **left** chỉ tăng, không bao giờ giảm, và tối đa tăng đến \(n\). Mỗi lần lặp của while làm **left** tăng một đơn vị.

Vì thế, tổng số lần thực hiện thân while trên toàn bộ thuật toán không quá \(n\), dù một lượt for có thể làm while chạy nhiều lần. Tổng thời gian là \(O(n)\), bộ nhớ phụ \(O(1)\).

## 8. Ví dụ: chuỗi con dài nhất không có ký tự lặp

Cho chuỗi \(s\) độ dài \(n\). Tìm độ dài chuỗi con liên tiếp dài nhất không chứa ký tự lặp.

Dùng cửa sổ \([left,right]\) và một bảng **last** lưu vị trí xuất hiện gần nhất của mỗi ký tự:

~~~text
left = 0
best = 0
last = empty map

for right = 0 to n - 1:
    ch = s[right]

    if ch in last:
        left = max(left, last[ch] + 1)

    last[ch] = right
    best = max(best, right - left + 1)

return best
~~~

Khi gặp ký tự đã xuất hiện trong cửa sổ, ta dịch **left** qua vị trí cũ của ký tự đó. Dùng max để bảo đảm **left** không lùi về phía trái nếu lần xuất hiện trước nằm ngoài cửa sổ hiện tại.

Mỗi ký tự được duyệt một lần. Với bảng băm có thao tác kỳ vọng \(O(1)\), thời gian kỳ vọng là \(O(n)\), bộ nhớ \(O(\min(n,|\Sigma|))\) theo số ký tự phân biệt được lưu. Nếu dùng bảng mảng kích thước bảng chữ cái cố định, thao tác tra cứu có thể là \(O(1)\) trong mô hình đó.

Bất biến: cửa sổ hiện tại không chứa ký tự lặp. Khi thêm ký tự mới, nếu ký tự đã xuất hiện trong cửa sổ, di chuyển **left** đến sau vị trí cũ gần nhất sẽ loại bỏ xung đột; sau đó cập nhật vị trí mới nhất và độ dài cửa sổ.

## 9. Đếm số đoạn thay vì tìm đoạn dài nhất

Cửa sổ trượt cũng có thể đếm số đoạn thỏa điều kiện. Với mảng số nguyên không âm và \(K\ge0\), ta muốn đếm số đoạn liên tiếp có tổng không vượt quá \(K\).

~~~text
left = 0
window_sum = 0
count = 0

for right = 0 to n - 1:
    window_sum = window_sum + A[right]

    while window_sum > K:
        window_sum = window_sum - A[left]
        left = left + 1

    count = count + (right - left + 1)

return count
~~~

Sau khi cửa sổ kết thúc tại **right** được thu hẹp hợp lệ, mọi đoạn kết thúc tại **right** và bắt đầu ở một vị trí từ **left** đến **right** đều hợp lệ. Có đúng **right-left+1** đoạn như vậy. Cộng số lượng này cho từng **right** sẽ đếm mỗi đoạn đúng một lần theo điểm kết thúc.

Nếu mảng có số âm, lập luận này không còn đúng vì tính đơn điệu của tổng bị mất.

Với số nguyên không âm, có thể đếm số đoạn có tổng đúng bằng \(K\) bằng công thức:

\[
\operatorname{exactly}(K)
=\operatorname{atMost}(K)-\operatorname{atMost}(K-1),
\]

trong đó **atMost(K)** là số đoạn có tổng không vượt quá \(K\). Nếu \(K<0\), quy ước **atMost(K) = 0** vì các phần tử không âm nên không có đoạn nào có tổng âm. Công thức dựa trên việc mọi tổng là số nguyên: các đoạn có tổng không vượt \(K\) nhưng không vượt \(K-1\) chính là những đoạn có tổng bằng \(K\). Giá trị đếm có thể đạt \(n(n+1)/2\), vì vậy nên dùng kiểu số nguyên đủ rộng.

## 10. Vì sao while lồng nhau đôi khi vẫn là O(n)?

Một đoạn mã có vòng while nằm trong vòng for không nhất thiết có độ phức tạp \(O(n^2)\). Ta phải đếm tổng số lần thân vòng lặp trong chạy trên toàn bộ chương trình.

Xét:

~~~text
left = 0

for right = 0 to n - 1:
    while left <= right and not valid(left, right):
        left = left + 1
~~~

Nếu **left** không bao giờ giảm và mỗi lượt của vòng while tăng **left** ít nhất một đơn vị, thì:

- Vòng ngoài chạy \(n\) lần.
- Vòng trong chạy tối đa \(n\) lần tổng cộng, vì **left** bắt đầu từ 0 và không vượt quá \(n\).
- Mỗi lượt ngoài còn có một chi phí kiểm tra hằng số.

Vậy tổng thời gian là \(O(n)\), giả sử **valid** có chi phí \(O(1)\).

Đây là cách phân tích khấu hao hoặc phương pháp đếm tổng số lần di chuyển. Không cần mỗi lượt vòng ngoài đều chỉ chạy một lần vòng trong; điều cần là tổng số lần chạy bị chặn tuyến tính.

### 10.1. Chứng minh bằng cách gán chi phí

Có thể gán mỗi lần tăng **left** cho một phần tử mà con trỏ vừa đi qua. Mỗi phần tử chỉ bị đi qua một lần, nên có tối đa \(n\) lần tăng **left**.

Tương tự, mỗi lần tăng **right** tương ứng với một phần tử mới được đưa vào cửa sổ, tối đa \(n\) lần. Tổng số bước của hai con trỏ không vượt quá \(2n\), cộng các thao tác hằng số ở mỗi lượt.

### 10.2. Chứng minh bằng thế năng

Để đếm số lượt của vòng while, có thể dùng đại lượng thế năng đơn giản:

\[
\Phi=left
\]

Với **left** khởi đầu bằng 0, mỗi lượt của vòng while làm \(\Phi\) tăng đúng 1. Vì **left** không giảm và không vượt quá \(n\), thế năng tăng tổng cộng không quá \(n\), nên vòng while thực hiện không quá \(n\) lượt. Vòng ngoài có \(n\) lượt, do đó tổng thời gian là \(O(n)\) nếu các thao tác trong thân vòng lặp có chi phí hằng số.

Trong bài toán cửa sổ trượt đơn giản, cách đếm số lần di chuyển thường dễ hiểu và chặt hơn việc xây dựng một hàm thế năng phức tạp.

## 11. Khi nào while lồng nhau thực sự là O(n²)?

Nếu con trỏ trong bị đặt lại ở mỗi lượt ngoài, nó có thể duyệt lại cùng một vùng dữ liệu nhiều lần.

Ví dụ:

~~~text
for i = 0 to n - 1:
    j = 0
    while j < n:
        process(A[i], A[j])
        j = j + 1
~~~

Với mỗi **i**, **j** chạy từ 0 đến \(n-1\), nên có \(n\) lượt ngoài và \(n\) lượt trong:

\[
T(n)=n\cdot n=\Theta(n^2).
\]

Một ví dụ khác:

~~~text
for i = 0 to n - 1:
    j = i
    while j < n:
        j = j + 1
~~~

Tổng số lượt là:

\[
n+(n-1)+\cdots+1
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Ở đây **j** được khởi tạo lại theo **i**, nên không thể dùng lập luận “con trỏ chỉ tăng tối đa \(n\) lần trong toàn bộ thuật toán”.

### 11.1. Quy tắc kiểm tra

Khi thấy hai vòng lặp lồng nhau, hãy hỏi:

1. Con trỏ trong bắt đầu ở đâu mỗi lần vòng ngoài chạy?
2. Nó có tiếp tục từ vị trí cũ hay bị đặt lại?
3. Nó chỉ di chuyển một chiều hay có thể quay lui?
4. Mỗi lần lặp trong có làm giảm một đại lượng hữu hạn không?
5. Tổng số lần giảm đại lượng đó trên toàn chương trình bị chặn bởi bao nhiêu?

Nếu mỗi vòng ngoài tạo ra một lượt quét dài gần \(n\), tổng thường là \(O(n^2)\). Nếu các con trỏ chỉ đi qua mỗi phần tử một số lần hằng số trong toàn bộ chương trình, tổng thường là \(O(n)\).

## 12. Điều kiện để dùng cửa sổ trượt

Cửa sổ trượt hiệu quả khi trạng thái cửa sổ có thể cập nhật nhanh và tính hợp lệ có cấu trúc phù hợp.

### 12.1. Điều kiện đơn điệu

Trong bài toán tổng không vượt \(K\) với phần tử không âm:

- Mở rộng sang phải không làm tổng giảm.
- Thu hẹp từ trái không làm tổng tăng.

Tính đơn điệu cho phép loại bỏ các điểm bắt đầu cũ một cách an toàn. Nếu có số âm, hai tính chất này không còn đúng.

### 12.2. Thuộc tính cập nhật được

Một cửa sổ có thể duy trì:

- Tổng các phần tử.
- Tích hoặc giá trị cực đại/cực tiểu trong những điều kiện phù hợp.
- Số lần xuất hiện của từng ký tự.
- Số lượng phần tử phân biệt.
- Số lượng phần tử thỏa một điều kiện.

Nếu cập nhật trạng thái tốn \(O(\log n)\) thay vì \(O(1)\), tổng thời gian có thể là \(O(n\log n)\), dù mỗi con trỏ chỉ đi qua dãy một lần.

Ví dụ, tìm cực đại của mọi cửa sổ độ dài \(k\) có thể dùng deque đơn điệu để đạt \(O(n)\), nhưng cấu trúc deque cần được phân tích riêng: mỗi chỉ số được thêm và loại bỏ tối đa một lần.

### 12.3. Điều kiện hợp lệ phải được kiểm tra đúng thời điểm

Một mẫu phổ biến là thêm phần tử phải, rồi thu hẹp cho đến khi cửa sổ hợp lệ. Nhưng một số bài toán yêu cầu cửa sổ không rỗng, hoặc phải xử lý riêng khi một phần tử đơn lẻ đã vi phạm điều kiện.

Cần xác định rõ đoạn đang xét là \([left,right]\) hay \([left,right)\), cửa sổ rỗng có hợp lệ không và đáp án được cập nhật trước hay sau vòng while.

## 13. Những sai lầm thường gặp

- **Cho rằng có hai vòng lặp lồng nhau thì luôn là \(O(n^2)\).** Phải đếm tổng số lần chạy thân vòng trong.
- **Cho rằng dùng hai con trỏ luôn là \(O(n)\).** Nếu con trỏ quay lui hoặc bị đặt lại nhiều lần, thời gian có thể cao hơn.
- **Áp dụng cửa sổ tổng cho mảng có số âm mà không chứng minh tính đơn điệu.** Khi có số âm, quy tắc thu hẹp không còn bảo đảm.
- **Quên điều kiện đã sắp xếp.** Hai con trỏ tìm cặp theo tổng dựa vào thứ tự tăng dần; nếu mảng chưa sắp xếp, phải tính cả bước sắp xếp hoặc dùng phương pháp khác.
- **Không cập nhật trạng thái khi dịch cửa sổ.** Tổng, tần suất hoặc số phần tử phân biệt có thể trở nên sai nếu bỏ sót phần tử vào/ra.
- **Dùng vị trí cũ của ký tự mà không lấy cực đại với biên hiện tại.** Biên trái có thể lùi về trước cửa sổ hiện tại; dùng max để giữ biên đơn điệu.
- **Truy cập ngoài biên.** Cần kiểm tra điều kiện chỉ số và nút rỗng trước khi đọc phần tử.
- **Bỏ qua chi phí cập nhật cấu trúc phụ.** Hai con trỏ chỉ đảm bảo số lần di chuyển; thao tác trên map, heap hoặc cây có thể tốn thêm thời gian.
- **Nhầm thời gian xử lý với thời gian tiền xử lý.** Nếu phải sắp xếp hoặc xây chỉ mục trước, cộng chi phí đó vào tổng.

## 14. Quy trình phân tích một thuật toán hai con trỏ

Khi thiết kế hoặc đánh giá thuật toán, hãy làm theo các bước:

1. **Xác định miền dữ liệu.** Mảng có sắp xếp không? Phần tử có âm không? Dữ liệu là mảng, chuỗi hay danh sách liên kết?
2. **Định nghĩa rõ hai con trỏ.** Mỗi con trỏ chỉ vị trí nào và đoạn hiện tại gồm những phần tử nào?
3. **Nêu bất biến.** Trạng thái cửa sổ hoặc miền tìm kiếm phải thỏa thuộc tính gì trước và sau mỗi lượt?
4. **Chứng minh quy tắc di chuyển.** Vì sao tăng hoặc giảm một con trỏ không bỏ sót đáp án?
5. **Xác định tính đơn điệu.** Con trỏ có chỉ tiến một chiều không? Có thể quay lui hay đặt lại không?
6. **Đếm tổng số lần di chuyển.** Mỗi phần tử được thêm, bỏ hoặc xét tối đa bao nhiêu lần?
7. **Tính chi phí thao tác phụ.** Cập nhật map, deque, cây hoặc cấu trúc khác tốn bao nhiêu?
8. **Tính bộ nhớ.** Có cần mảng kết quả, bảng tần suất hoặc deque phụ không?
9. **Nêu điều kiện áp dụng.** Nếu điều kiện như “mảng không âm” hoặc “dãy đã sắp xếp” bị vi phạm, thuật toán còn đúng không?

## 15. Bài tập tự kiểm tra

1. Cho mảng tăng dần và cần tìm hai phần tử có tổng bằng \(K\). Vì sao nếu tổng hiện tại nhỏ hơn \(K\), ta có thể tăng con trỏ trái?
2. Trộn hai dãy đã sắp xếp có độ dài \(n\) và \(m\) cần bao nhiêu thời gian?
3. Một cửa sổ cố định có độ dài \(k\). Vì sao có thể cập nhật tổng trong \(O(1)\) khi dịch cửa sổ một vị trí?
4. Vì sao thuật toán tìm đoạn dài nhất có tổng không vượt \(K\) bằng cửa sổ trượt cần giả định các phần tử không âm?
5. Trong thuật toán chuỗi con không lặp, vì sao phải cập nhật biên trái bằng giá trị lớn hơn giữa biên hiện tại và vị trí sau lần xuất hiện cũ?
6. Một vòng for chạy \(n\) lần và vòng while bên trong tăng một con trỏ đơn điệu từ 0 đến \(n\). Tổng số lượt thân while tối đa là bao nhiêu?
7. Đoạn mã đặt **j = 0** ở đầu mỗi lượt for **i**, rồi cho **j** chạy đến \(n-1\). Độ phức tạp là gì?
8. Nếu mỗi lần di chuyển con trỏ cần cập nhật một cây cân bằng trong \(O(\log n)\), tổng thời gian của hai con trỏ có thể là bao nhiêu?
9. Phát hiện chu trình Floyd dùng bao nhiêu bộ nhớ phụ?
10. Khi nào nên cộng chi phí sắp xếp trước vào phân tích của thuật toán hai con trỏ?

**Đáp án gợi ý**

1. Vì dãy tăng dần, phần tử ở trái cộng với mọi phần tử còn lại không vượt quá tổng hiện tại; nếu tổng hiện tại đã nhỏ hơn \(K\), con trỏ trái không thể tạo nghiệm với bất kỳ phần tử nào trong miền.
2. \(O(n+m)\), vì mỗi phần tử được đưa vào kết quả đúng một lần.
3. Bỏ phần tử đầu cũ và thêm phần tử cuối mới; chỉ cần hai phép cập nhật.
4. Vì số không âm làm tổng không giảm khi mở rộng và không tăng khi thu hẹp từ trái; số âm phá vỡ tính đơn điệu.
5. Để không lùi biên trái khi vị trí cũ nằm ngoài cửa sổ hiện tại, nhờ đó cửa sổ vẫn chỉ tiến về phía trước.
6. Tối đa \(n\) lần tăng, vì con trỏ chỉ tăng và không vượt quá \(n\).
7. \(\Theta(n^2)\), vì vòng trong chạy gần \(n\) lần cho mỗi lượt ngoài.
8. \(O(n\log n)\), nếu có tổng \(O(n)\) lần di chuyển và mỗi lần cập nhật cây tốn \(O(\log n)\).
9. \(O(1)\) bộ nhớ phụ, vì chỉ dùng một số lượng cố định con trỏ.
10. Khi dữ liệu đầu vào chưa được sắp xếp và tính đúng đắn của quy tắc hai con trỏ phụ thuộc vào thứ tự; sắp xếp thường tốn \(O(n\log n)\).

## 16. Ghi nhớ

Hai con trỏ và cửa sổ trượt là kỹ thuật tổ chức quá trình duyệt, không phải một bảo đảm độ phức tạp tự động. Chúng đạt thời gian tuyến tính khi mỗi con trỏ chỉ di chuyển đơn điệu và tổng số lần thêm, bỏ hoặc xét phần tử bị chặn bởi một hằng số nhân với \(n\). Vòng while lồng trong vòng for vẫn có thể chạy tổng cộng \(O(n)\) lần nếu con trỏ bên trong không bị đặt lại; nếu nó quét lại toàn bộ dãy ở mỗi lượt ngoài, chi phí có thể là \(O(n^2)\).

Trước khi dùng kỹ thuật này, hãy xác định điều kiện dữ liệu, bất biến cửa sổ, lý do di chuyển con trỏ là an toàn và chi phí cập nhật trạng thái. Đặc biệt, cửa sổ theo tổng thường dựa vào phần tử không âm, còn hai con trỏ tìm cặp theo tổng dựa vào mảng đã sắp xếp. Nêu rõ các giả định và đếm tổng số lần di chuyển sẽ giúp chứng minh cả tính đúng đắn lẫn độ phức tạp.
