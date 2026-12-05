# Phần tử vào–ra cấu trúc hữu hạn lần và chi phí tổng

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Vòng lặp**. Một vòng lặp lồng nhau có thể khiến ta nghĩ rằng thời gian luôn là tích số lượt của vòng ngoài và số lượt tối đa của vòng trong. Nhưng kết luận đó không đúng nếu vòng trong dùng chung một trạng thái tiến triển đơn điệu: một phần tử đã bị loại khỏi cấu trúc sẽ không quay lại, hoặc một con trỏ chỉ di chuyển theo một hướng. Khi mỗi phần tử chỉ được đưa vào và lấy ra một số lần hữu hạn bị chặn bởi hằng số, tổng số sự kiện trên toàn bộ quá trình có thể chỉ tuyến tính.

Ý tưởng cốt lõi là **đếm tổng số lần một phần tử được xử lý**, thay vì chỉ nhìn số lần lặp tối đa ở một lượt của vòng ngoài. Cách lập luận này thường được gọi là đếm tổng thể (aggregate analysis). Nó giải thích vì sao nhiều thuật toán dùng hai con trỏ, ngăn xếp đơn điệu hoặc hàng đợi có thể chạy trong \(O(n)\), dù một vòng lặp while riêng lẻ đôi khi thực hiện rất nhiều bước.

## 1. Từ số lượt của từng vòng đến tổng số sự kiện

Giả sử đầu vào có n phần tử. Thuật toán có một cấu trúc dữ liệu đang lưu một số phần tử, chẳng hạn:

- Một cửa sổ gồm các phần tử liên tiếp của mảng.
- Một ngăn xếp lưu các chỉ số chưa được xử lý.
- Một hàng đợi chứa các phần tử đang chờ.
- Một tập ứng viên mà thuật toán duy trì trong quá trình quét.

Một phần tử có thể trải qua các sự kiện như:

1. Được đưa vào cấu trúc.
2. Được kiểm tra hoặc so sánh.
3. Được lấy ra khỏi cấu trúc.
4. Được ghi nhận là đã xử lý xong.

Nếu mỗi phần tử chỉ trải qua một số sự kiện bị chặn bởi hằng số, tổng số sự kiện trên n phần tử là \(O(n)\).

Cụ thể, giả sử mỗi phần tử được đưa vào nhiều nhất a lần và lấy ra nhiều nhất b lần, trong đó a và b không phụ thuộc n. Nếu mỗi lần vào hoặc ra có chi phí \(O(1)\), số thao tác liên quan đến các sự kiện đó không vượt quá:

\[
an+bn=(a+b)n=O(n)
\]

Nếu ngoài các sự kiện này thuật toán còn duyệt mỗi phần tử một số lần hằng số, tổng thời gian vẫn là \(O(n)\).

Điều cần chứng minh không phải là mỗi vòng while chỉ chạy một lần. Một vòng while có thể chạy nhiều lần ở một lượt của vòng ngoài. Ta cần chứng minh rằng **tổng số lượt chạy của thân while trên toàn bộ thuật toán** bị chặn tuyến tính.

### 1.1. Mô hình đếm tổng thể

Gọi:

- n là số phần tử đầu vào.
- \(e_i\) là số lần phần tử i được đưa vào cấu trúc.
- \(r_i\) là số lần phần tử i được lấy ra.
- \(c_{\text{in}}\) và \(c_{\text{out}}\) là chi phí mỗi sự kiện vào và ra.

Nếu mỗi sự kiện có chi phí hằng số, phần chi phí này là:

\[
C(n)=
c_{\text{in}}\sum_{i=1}^{n}e_i+
c_{\text{out}}\sum_{i=1}^{n}r_i
\]

Nếu \(e_i\leq a\) và \(r_i\leq b\) với a, b là hằng số, ta có:

\[
C(n)\leq
c_{\text{in}}an+c_{\text{out}}bn
=O(n)
\]

Có thể cộng thêm chi phí khởi tạo, kiểm tra và xuất kết quả. Nếu các phần đó cũng là \(O(n)\) hoặc nhỏ hơn, toàn bộ thuật toán vẫn có thời gian \(O(n)\).

### 1.2. Vì sao phải xét toàn bộ quá trình?

Một lượt của vòng ngoài có thể loại bỏ nhiều phần tử khỏi cấu trúc. Nếu ta chỉ xét số lần lặp tối đa của vòng trong tại một lượt, ta có thể thu được cận \(O(n)\) cho vòng trong, rồi nhân với n lượt ngoài và kết luận \(O(n^2)\).

Cách nhân đó chỉ hợp lệ nếu vòng trong thực sự có thể thực hiện \(O(n)\) bước ở **mỗi** lượt ngoài. Nếu mỗi bước loại bỏ vĩnh viễn một phần tử và mỗi phần tử chỉ có thể bị loại bỏ một lần, tổng số bước loại bỏ không thể vượt quá n. Cộng trên toàn bộ vòng ngoài mới cho cận đúng.

Đây là một dạng lập luận tương tự việc đếm số lần một đồng xu được chi tiêu: cùng một phần tử không thể tạo ra vô hạn khoản chi nếu nó chỉ được phép rời cấu trúc một số lần đã giới hạn.

## 2. Hai con trỏ cùng tiến về phía trước

Một mẫu phổ biến là dùng hai chỉ số left và right để mô tả một đoạn liên tiếp của mảng.

- right mở rộng đoạn bằng cách đưa phần tử mới vào.
- left thu hẹp đoạn bằng cách loại bỏ phần tử ở đầu.
- Cả hai chỉ tăng, không quay lui.

Nếu right bắt đầu từ 0 và tăng đến n - 1, nó tăng đúng n lần. Nếu left bắt đầu từ 0 và chỉ tăng, nó cũng không thể tăng quá n lần để đi qua các chỉ số của mảng.

Do đó, dù mỗi lần right tăng có thể kéo theo nhiều lần tăng left, tổng số lần tăng của cả hai con trỏ là không quá \(2n\).

### 2.1. Ví dụ: đoạn con dài nhất có tổng không vượt quá K

Cho mảng A gồm các số không âm. Tìm độ dài lớn nhất của một đoạn con liên tiếp có tổng không vượt quá K, với \(K\geq 0\).

Ta dùng cửa sổ [left,right]. Khi mở rộng đầu phải, tổng cửa sổ tăng hoặc giữ nguyên vì các phần tử không âm. Nếu tổng vượt K, ta liên tục bỏ phần tử đầu cho đến khi cửa sổ hợp lệ.

~~~text
LONGEST-WINDOW(A, n, K):
    left = 0
    windowSum = 0
    best = 0

    for right = 0 to n - 1:
        windowSum = windowSum + A[right]

        while left <= right and windowSum > K:
            windowSum = windowSum - A[left]
            left = left + 1

        best = max(best, right - left + 1)

    return best
~~~

Vòng for chạy đúng n lượt. Thoạt nhìn, vòng while nằm bên trong nên có thể chạy đến n lượt ở mỗi lượt của vòng ngoài. Nhưng left không bao giờ giảm. Mỗi lần thân while chạy, nó tăng left thêm một đơn vị và loại bỏ một phần tử khỏi cửa sổ. Tổng số lần tăng left trong cả chương trình không vượt quá n.

Vì vậy:

- Có n lần đưa phần tử mới vào cửa sổ.
- Có nhiều nhất n lần loại bỏ phần tử khỏi cửa sổ.
- Mỗi lần cập nhật tổng và độ dài cửa sổ có chi phí \(O(1)\).

Tổng thời gian là:

\[
T(n)=O(n)+O(n)=O(n)
\]

Nếu cần đọc mọi phần tử ít nhất một lần, thời gian cũng có cận dưới \(\Omega(n)\), nên với cách cài đặt này:

\[
T(n)=\Theta(n)
\]

Bộ nhớ phụ là \(O(1)\).

### 2.2. Vì sao điều kiện không âm quan trọng?

Tính đúng đắn của kỹ thuật cửa sổ trong ví dụ trên dựa vào việc các phần tử không âm. Khi thêm phần tử vào bên phải, tổng không giảm; khi bỏ phần tử bên trái, tổng không tăng. Vì vậy, nếu cửa sổ đang vượt K, bỏ dần đầu trái là cách phù hợp để khôi phục điều kiện.

Nếu mảng có số âm, tổng cửa sổ có thể giảm khi thêm phần tử mới. Một cửa sổ hiện tại vượt K có thể trở nên hợp lệ sau khi mở rộng. Khi đó, quy tắc loại bỏ left như trên không còn bảo đảm tìm được đoạn dài nhất. Cận thời gian tuyến tính của đoạn mã vẫn có thể đúng vì hai con trỏ vẫn chỉ tiến, nhưng kết quả thuật toán có thể sai với bài toán tổng quát có số âm.

Đây là một phân biệt quan trọng: chứng minh tổng số thao tác hữu hạn không tự chứng minh thuật toán trả kết quả đúng. Ta cần cả lập luận độ phức tạp lẫn lập luận tính đúng đắn.

## 3. Ngăn xếp đơn điệu: mỗi phần tử vào một lần, ra một lần

Ngăn xếp đơn điệu là một cấu trúc thường dùng để duy trì các ứng viên theo thứ tự tăng hoặc giảm. Một phần tử được đưa vào ngăn xếp khi nó trở thành ứng viên. Khi phần tử mới đến làm một số ứng viên cũ không còn cần thiết, ta lấy chúng ra.

Xét bài toán: với mỗi phần tử A[i], tìm phần tử đầu tiên lớn hơn nó ở bên phải; nếu không có, ghi -1.

~~~text
NEXT-GREATER(A, n):
    answer = array of n values, initialized to -1
    stack = empty stack

    for i = 0 to n - 1:
        while stack is not empty
              and A[stack.top] < A[i]:
            j = stack.pop()
            answer[j] = A[i]

        stack.push(i)

    return answer
~~~

Mỗi chỉ số i được đưa vào ngăn xếp đúng một lần. Khi bị lấy ra, chỉ số đó đã tìm được phần tử lớn hơn đầu tiên ở bên phải và không bao giờ được đưa trở lại.

Do đó:

- Tổng số lần push bằng n.
- Mỗi chỉ số bị pop nhiều nhất một lần, nên tổng số lần pop không vượt n.
- Mỗi lần kiểm tra điều kiện vòng while thành công tương ứng với một lần pop.
- Mỗi lượt của vòng for có thêm một số thao tác hằng số.

Tổng thời gian là \(O(n)\), không phải \(O(n^2)\). Ngăn xếp có thể chứa đến n chỉ số, nên bộ nhớ phụ là \(O(n)\).

### 3.1. Một lượt có thể lấy ra rất nhiều phần tử

Với mảng:

\[
A=[9,7,5,3,8]
\]

Khi xử lý phần tử cuối cùng là 8, ngăn xếp có thể lần lượt loại bỏ các chỉ số chứa 3, 5 và 7. Một lượt của vòng ngoài thực hiện nhiều lần pop.

Nếu chỉ nhìn riêng lượt đó, chi phí có thể là tuyến tính theo số phần tử đang nằm trong ngăn xếp. Nhưng mỗi phần tử bị lấy ra chỉ một lần trong toàn bộ quá trình. Những phần tử đã bị lấy ra ở lượt này không thể bị lấy ra lần nữa.

Vì thế, tổng số lần pop trên tất cả các lượt không vượt n. Một thao tác có thể đắt, nhưng tổng chuỗi thao tác vẫn có cận tuyến tính.

### 3.2. Biến thể tìm phần tử nhỏ hơn tiếp theo

Nếu muốn tìm phần tử nhỏ hơn tiếp theo ở bên phải, có thể đảo điều kiện so sánh để duy trì ngăn xếp đơn điệu theo hướng thích hợp. Lập luận tổng số thao tác không thay đổi nếu mỗi chỉ số vẫn được đưa vào một lần và lấy ra nhiều nhất một lần.

Điều cần xác định chính xác là quy tắc loại bỏ ứng viên có phù hợp với đặc tả hay không. Việc thay dấu so sánh có thể làm thay đổi cách xử lý phần tử bằng nhau và định nghĩa “lớn hơn” hay “lớn hơn hoặc bằng”. Phân tích thời gian cần dựa trên mã cụ thể, còn tính đúng đắn cần dựa trên đặc tả cụ thể.

## 4. Hàng đợi và duyệt đồ thị

Một hàng đợi thường hỗ trợ hai thao tác:

- enqueue(x): đưa phần tử x vào cuối hàng.
- dequeue(): lấy phần tử đầu hàng ra.

Nếu mỗi phần tử được đưa vào hàng đợi nhiều nhất một lần và lấy ra nhiều nhất một lần, tổng số thao tác hàng đợi trên n phần tử là \(O(n)\).

Trong duyệt đồ thị theo chiều rộng (BFS), ta đánh dấu đỉnh đã thăm ngay khi đưa nó vào hàng đợi:

~~~text
BFS(G, source):
    mark source as visited
    enqueue(source)

    while queue is not empty:
        u = dequeue()

        for each neighbor v of u:
            if v is not visited:
                mark v as visited
                enqueue(v)
~~~

Việc đánh dấu trước khi enqueue bảo đảm một đỉnh không được đưa vào hàng đợi lặp lại từ nhiều cạnh khác nhau. Mỗi đỉnh được enqueue và dequeue nhiều nhất một lần.

Ngoài thao tác hàng đợi, thuật toán duyệt danh sách kề. Tổng số lần xét cạnh là \(O(E)\) với đồ thị vô hướng theo cách lưu danh sách kề hai chiều, hoặc \(O(E)\) theo số cung trong đồ thị có hướng. Vì vậy tổng thời gian là:

\[
T(V,E)=O(V+E)
\]

Bộ nhớ phụ cho visited và hàng đợi là \(O(V)\), chưa tính bộ nhớ lưu đồ thị.

Nếu không đánh dấu đỉnh ngay khi đưa vào hàng đợi, cùng một đỉnh có thể được thêm nhiều lần trước khi lần đầu tiên được lấy ra. Khi đó, số lần enqueue có thể tăng lên đáng kể. Cận tuyến tính theo số đỉnh của hàng đợi dựa trên bất biến “mỗi đỉnh được đưa vào nhiều nhất một lần”.

## 5. Hàng đợi hai đầu và cửa sổ đơn điệu

Một biến thể mạnh hơn của cửa sổ trượt là hàng đợi hai đầu (deque). Nó hỗ trợ thêm và xóa ở cả hai đầu.

Trong bài toán tìm giá trị lớn nhất của mọi cửa sổ độ dài k, ta có thể giữ các chỉ số có giá trị giảm dần trong deque. Chỉ số ở đầu deque là ứng viên lớn nhất của cửa sổ hiện tại.

Với mỗi vị trí i:

1. Xóa ở đầu các chỉ số đã nằm ngoài cửa sổ.
2. Xóa ở cuối các chỉ số có giá trị không lớn hơn A[i], vì chúng không thể là cực đại của cửa sổ hiện tại hoặc tương lai khi A[i] còn tồn tại.
3. Đưa i vào cuối deque.
4. Khi cửa sổ đã đủ k phần tử, ghi nhận giá trị ở đầu deque.

~~~text
SLIDING-WINDOW-MAX(A, n, k):
    deque = empty deque
    result = empty list

    for i = 0 to n - 1:
        while deque is not empty and deque.front <= i - k:
            deque.pop_front()

        while deque is not empty
              and A[deque.back] <= A[i]:
            deque.pop_back()

        deque.push_back(i)

        if i >= k - 1:
            result.append(A[deque.front])

    return result
~~~

Mỗi chỉ số được đưa vào deque đúng một lần. Sau khi bị xóa khỏi đầu hoặc cuối, chỉ số đó không quay lại. Do đó:

- Có n lần push_back.
- Tổng số lần pop_front không vượt n.
- Tổng số lần pop_back không vượt n.

Tổng số thao tác trên deque là \(O(n)\). Mỗi cửa sổ sau cửa sổ đầu tiên chỉ cần một số thao tác hằng số ngoài các lần xóa đã được tính gộp. Thời gian toàn bộ là \(O(n)\), và bộ nhớ phụ tối đa \(O(k)\).

Một lần thêm có thể kích hoạt nhiều lần pop_back, nhưng các lần xóa đó được phân bổ trên các chỉ số đã từng được thêm. Đây chính là lý do tổng thời gian vẫn tuyến tính.

## 6. Bổ đề tổng quát về số lần vào và ra

Ta có thể phát biểu lập luận trên thành một bổ đề để dùng lại.

**Bổ đề.** Một thuật toán xử lý n phần tử. Mỗi phần tử được đưa vào một cấu trúc nhiều nhất a lần và bị lấy ra nhiều nhất b lần, trong đó a và b là các hằng số không phụ thuộc n. Giả sử:

- Mỗi lần đưa vào hoặc lấy ra có chi phí \(O(1)\).
- Mỗi phần tử có thêm nhiều nhất d thao tác xử lý cục bộ, với d là hằng số.
- Việc khởi tạo và kết thúc cấu trúc có chi phí \(O(n)\) hoặc nhỏ hơn.

Khi đó tổng thời gian liên quan đến các sự kiện này là \(O(n)\).

**Chứng minh.** Có n phần tử. Tổng số lần đưa vào không vượt \(an\), tổng số lần lấy ra không vượt \(bn\), và tổng số thao tác cục bộ không vượt \(dn\). Mỗi thao tác có chi phí hằng số, nên tổng chi phí không vượt một hằng số nhân với:

\[
an+bn+dn=(a+b+d)n
\]

Do đó tổng thời gian là \(O(n)\).

Bổ đề không yêu cầu mỗi lượt của vòng ngoài chỉ thực hiện một thao tác. Nó chỉ yêu cầu tổng số sự kiện trên mỗi phần tử được giới hạn bởi hằng số.

### 6.1. Nếu mỗi phần tử có số lần vào-ra tăng theo n

Giả sử mỗi phần tử có thể vào và ra tối đa \(O(\log n)\) lần. Khi đó tổng số sự kiện có thể là:

\[
O(n\log n)
\]

Nếu mỗi phần tử có thể bị xử lý \(O(n)\) lần, tổng có thể đạt \(O(n^2)\).

Vì vậy, cụm từ “hữu hạn lần” chưa đủ để kết luận tuyến tính. Với mỗi n hữu hạn, một vòng lặp hữu hạn luôn có số lần thực hiện hữu hạn. Điều quan trọng là số lần vào-ra của **mỗi phần tử có bị chặn bởi một hằng số độc lập với n hay không**.

### 6.2. Khi chi phí mỗi sự kiện không phải hằng số

Nếu mỗi lần đưa vào cấu trúc tốn \(O(\log n)\), còn mỗi phần tử chỉ được đưa vào một lần và lấy ra một lần, tổng chi phí có thể là:

\[
O(n\log n)
\]

Ví dụ, chèn và xóa trong cây tìm kiếm cân bằng thường có chi phí \(O(\log n)\). Số lần thao tác tuyến tính không có nghĩa tổng thời gian cũng tuyến tính nếu mỗi thao tác không có chi phí hằng số.

Phải nhân số sự kiện với chi phí của từng sự kiện hoặc tính tổng chi phí thực tế.

## 7. Đếm tổng thể khác với đếm từng lượt

Một cách chứng minh rõ ràng là lập hai cận:

- Cận số lượt của vòng ngoài.
- Cận tổng số lượt của vòng trong trên toàn bộ chương trình.

Ví dụ:

~~~text
for i = 1 to n:
    while condition:
        remove one previously inserted element
~~~

Nếu mỗi lượt của while loại bỏ một phần tử đã được đưa vào trước đó, và mỗi phần tử chỉ được đưa vào một lần, thì tổng số lượt của while không vượt n.

Ta có thể viết:

\[
C(n)=C_{\text{outer}}(n)+C_{\text{inner-total}}(n)
\]

Trong đó:

\[
C_{\text{outer}}(n)=O(n)
\]

và:

\[
C_{\text{inner-total}}(n)=O(n)
\]

Suy ra:

\[
C(n)=O(n)
\]

Không được viết:

\[
C_{\text{inner-total}}(n)
= n\cdot O(n)
\]

nếu cận \(O(n)\) chỉ là số lượt tối đa của vòng trong trong một lượt riêng lẻ, còn các lượt đó cùng tiêu thụ một tập phần tử hữu hạn. Phép nhân sẽ đếm lặp lại những phần tử đã bị loại khỏi cấu trúc.

### 7.1. Một cách kiểm tra bằng bộ đếm toàn cục

Khi chưa chắc tổng số lần lặp, ta có thể thêm bộ đếm vào mã giả để hiểu cấu trúc:

~~~text
totalPush = 0
totalPop = 0

for each element x:
    structure.push(x)
    totalPush = totalPush + 1

    while structure must discard an element:
        structure.pop()
        totalPop = totalPop + 1
~~~

Nếu mỗi phần tử được push đúng một lần và pop tối đa một lần, ta có:

\[
totalPush=n,\qquad totalPop\leq n
\]

Tổng số thao tác push và pop không vượt \(2n\). Bộ đếm này chỉ là công cụ lập luận; không cần thêm biến đếm vào chương trình thực tế nếu nó không phục vụ chức năng.

## 8. Cách dùng lập luận tính phí

Một cách diễn giải tương đương là gán “khoản phí” cho từng phần tử.

Khi một phần tử được đưa vào cấu trúc, ta ghi nhận một khoản phí đủ để trả cho lần đưa vào và lần lấy ra sau này. Khi phần tử bị loại bỏ, ta sử dụng khoản phí đã gắn với nó để giải thích chi phí của thao tác đó.

Ví dụ với ngăn xếp đơn điệu:

- Mỗi chỉ số trả một khoản phí cho lần push.
- Khoản phí còn lại dành cho tối đa một lần pop.
- Không có chỉ số nào phải trả cho lần pop thứ hai vì chỉ số đã rời ngăn xếp vĩnh viễn.

Đây là một cách trình bày trực quan của phương pháp đếm tổng thể. Ta không cần thực sự lưu tiền hoặc biến phí trong chương trình; việc gán phí chỉ là công cụ chứng minh.

Nếu một phần tử có thể được đưa vào nhiều lần, phải cấp đủ phí cho số lần vào-ra tối đa đã chứng minh. Nếu số lần đó phụ thuộc n, tổng phí cũng có thể tăng nhanh hơn tuyến tính.

## 9. Phân biệt tổng chi phí với chi phí của một thao tác

Một chuỗi thao tác có thể có một vài thao tác riêng lẻ rất đắt nhưng tổng chi phí vẫn nhỏ.

Ví dụ, trong ngăn xếp đơn điệu, một lần xử lý phần tử mới có thể loại bỏ hàng trăm phần tử cũ. Chi phí riêng của lượt đó là lớn. Nhưng trên toàn bộ n phần tử, mỗi chỉ số chỉ bị loại bỏ một lần, nên tổng số lần loại bỏ không vượt n.

Nếu chuỗi có m thao tác và tổng chi phí là \(O(m)\), ta nói chi phí trung bình trên mỗi thao tác của chuỗi là \(O(1)\) theo nghĩa khấu hao:

\[
\frac{O(m)}{m}=O(1)
\]

Điều này **không có nghĩa mọi thao tác riêng lẻ đều chạy trong \(O(1)\)**. Một thao tác vẫn có thể tốn \(O(n)\); cận khấu hao chỉ giới hạn tổng chi phí của chuỗi.

Cũng không cần giả định thao tác được chọn ngẫu nhiên. Đây là một bảo đảm theo cấu trúc của chuỗi thao tác, khác với kỳ vọng trong phân tích trung bình hoặc xác suất.

## 10. Khi nào lập luận mỗi phần tử vào-ra hữu hạn lần không áp dụng?

Không thể áp dụng cận tuyến tính nếu một trong các giả định cốt lõi bị vi phạm.

### 10.1. Phần tử được đưa vào lại nhiều lần

Nếu một phần tử bị lấy ra rồi đưa vào lại trong các lượt sau, số lần sự kiện có thể lớn hơn hằng số. Phải đếm tổng số lần tái nhập.

### 10.2. Con trỏ quay lui hoặc đặt lại

Nếu left có thể giảm hoặc được đặt về 0 nhiều lần, một chỉ số có thể được quét lại. Khi đó, lập luận “mỗi chỉ số được đi qua một lần” không còn đúng.

### 10.3. Một lần vào hoặc ra có chi phí lớn

Nếu xóa một phần tử đòi hỏi dịch chuyển toàn bộ mảng, mỗi lần xóa có thể tốn \(O(n)\). Dù chỉ xóa n lần, tổng vẫn có thể là \(O(n^2)\).

### 10.4. Một phần tử tạo ra nhiều bản sao

Nếu mỗi phần tử sinh ra nhiều bản sao và mỗi bản sao tiếp tục sinh thêm bản sao, tổng số đối tượng có thể tăng theo cấp số nhân. Cần đếm số đối tượng được tạo, không chỉ số phần tử ban đầu.

### 10.5. Vòng lặp có công việc khác ngoài vào-ra

Một vòng while có thể quét lại toàn bộ cấu trúc mà không loại bỏ phần tử nào. Khi đó, mỗi lượt không tiêu thụ một sự kiện hữu hạn gắn với phần tử. Cần phân tích riêng số lần quét và số phần tử được kiểm tra.

## 11. Quy trình chứng minh tổng thời gian tuyến tính

Khi gặp một thuật toán có vòng lặp lồng nhau, hãy thực hiện các bước sau:

1. **Xác định tập đối tượng:** có n phần tử nào được xử lý hoặc đưa vào cấu trúc?
2. **Liệt kê sự kiện:** phần tử có thể được thêm, xóa, đánh dấu, so sánh hoặc chuyển trạng thái bao nhiêu lần?
3. **Chọn bất biến tiến triển:** con trỏ có chỉ tăng không, phần tử đã pop có thể quay lại không, phần tử đã thăm có được enqueue lần nữa không?
4. **Chứng minh giới hạn theo từng phần tử:** mỗi phần tử có tối đa a lần vào và b lần ra với a, b là hằng số hay không?
5. **Đếm chi phí mỗi sự kiện:** push, pop, so sánh, cập nhật và xuất kết quả có chi phí bao nhiêu?
6. **Cộng chi phí toàn cục:** cộng số sự kiện trên tất cả phần tử và các phần công việc cố định khác.
7. **Kiểm tra cận dưới nếu cần:** thuật toán có bắt buộc phải đọc hoặc xử lý mọi phần tử không?
8. **Tách tính đúng đắn:** chứng minh cấu trúc dữ liệu và quy tắc loại bỏ vẫn giữ được kết quả mong muốn.

Một bảng đếm có thể giúp lập luận minh bạch:

| Loại sự kiện | Số lần tối đa | Chi phí mỗi lần | Tổng chi phí |
|---|---:|---:|---:|
| Đọc mỗi phần tử | n | \(O(1)\) | \(O(n)\) |
| Đưa vào cấu trúc | n | \(O(1)\) | \(O(n)\) |
| Lấy ra khỏi cấu trúc | n | \(O(1)\) | \(O(n)\) |
| Cập nhật kết quả | n | \(O(1)\) | \(O(n)\) |
| Tổng | \(O(n)\) | — | \(O(n)\) |

Bảng này chỉ hợp lệ nếu các thao tác thực sự có chi phí như đã nêu. Nếu cấu trúc dữ liệu có thao tác \(O(\log n)\), hãy thay cột chi phí tương ứng và tính lại tổng.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một vòng for duyệt n phần tử. Trong mỗi lượt, vòng while lấy phần tử khỏi ngăn xếp cho đến khi điều kiện dừng đúng. Mỗi phần tử được push đúng một lần và pop nhiều nhất một lần. Hãy tìm tổng số lần thực hiện thân while.

**Bài 2.** Một thuật toán dùng hai con trỏ left và right. Cả hai chỉ tăng và không vượt quá n. Hãy chứng minh tổng số lần tăng con trỏ không vượt \(2n\).

**Bài 3.** Trong thuật toán tìm phần tử lớn hơn tiếp theo, mỗi chỉ số được push một lần và pop tối đa một lần. Vì sao thời gian là \(O(n)\), dù một lượt vòng ngoài có thể pop nhiều phần tử?

**Bài 4.** Một phần tử có thể được đưa vào cấu trúc tối đa 3 lần và lấy ra tối đa 2 lần. Nếu mỗi thao tác có chi phí hằng số, tổng chi phí trên n phần tử có bậc nào?

**Bài 5.** Một hàng đợi lưu đỉnh trong BFS. Vì sao cần đánh dấu đỉnh đã thăm ngay khi enqueue để giữ giới hạn mỗi đỉnh chỉ được đưa vào một lần?

**Bài 6.** Một thuật toán xóa n phần tử khỏi mảng bằng cách dịch toàn bộ phần đuôi sau mỗi lần xóa. Mỗi phần tử chỉ bị xóa một lần. Vì sao chưa thể kết luận tổng thời gian là \(O(n)\)?

**Bài 7.** Một thuật toán có m thao tác, tổng chi phí \(O(m)\), nhưng một thao tác có thể tốn \(O(m)\). Có thể nói chi phí khấu hao trên mỗi thao tác là \(O(1)\) không? Điều đó có nghĩa từng thao tác đều \(O(1)\) hay không?

### Gợi ý đáp án

1. Mỗi lần chạy thân while pop một phần tử. Có n phần tử và mỗi phần tử pop tối đa một lần, nên tổng số lượt thân while không vượt n.
2. Mỗi con trỏ chỉ tăng từ 0 đến tối đa n. Mỗi con trỏ tăng không quá n lần; cộng hai con trỏ được không quá \(2n\) lần tăng.
3. Có n lần push và nhiều nhất n lần pop. Mỗi lần pop được gắn với một chỉ số đã push và chỉ số đó không quay lại ngăn xếp. Cộng các sự kiện cho tổng \(O(n)\).
4. Mỗi phần tử có nhiều nhất 3 lần vào và 2 lần ra, tức không quá 5 sự kiện. Tổng sự kiện không vượt \(5n\), nên tổng chi phí là \(O(n)\).
5. Nếu chỉ đánh dấu khi dequeue, một đỉnh có thể được nhiều đỉnh kề enqueue trước khi nó được lấy ra lần đầu. Đánh dấu ngay lúc enqueue ngăn việc thêm lặp.
6. Mỗi lần xóa có thể dịch chuyển một số phần tử còn lại, nên chi phí mỗi lần không phải hằng số. Tổng số phần tử bị dịch chuyển có thể là bậc \(\Theta(n^2)\).
7. Có thể nói tổng chi phí trên m thao tác là \(O(m)\), nên chi phí khấu hao là \(O(1)\) trên mỗi thao tác. Không thể suy ra từng thao tác đều \(O(1)\); một thao tác riêng lẻ vẫn có thể tốn \(O(m)\).

## Kết luận

Khi một phần tử chỉ được đưa vào và lấy ra khỏi cấu trúc một số lần bị chặn bởi hằng số, ta có thể đếm tổng số sự kiện trên tất cả n phần tử để chứng minh cận \(O(n)\). Vì vậy, vòng lặp lồng nhau không tự động có thời gian bậc hai. Điều quyết định là vòng trong tiêu thụ một tập sự kiện hữu hạn hay lặp lại cùng công việc nhiều lần.

Hai con trỏ, ngăn xếp đơn điệu, hàng đợi và cửa sổ trượt là những ví dụ điển hình. Để lập luận đúng, hãy chứng minh tính đơn điệu hoặc giới hạn số lần vào-ra, xác định chi phí của từng sự kiện và cộng tổng trên toàn bộ quá trình. Đồng thời, hãy kiểm tra riêng tính đúng đắn của quy tắc cập nhật; một cận thời gian tốt chỉ có ý nghĩa khi thuật toán vẫn giải đúng bài toán.
