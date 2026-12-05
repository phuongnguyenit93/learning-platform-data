# Nhận biết bài toán con trùng lặp trước khi cộng chi phí

Khi phân tích một thuật toán đệ quy, ta thường vẽ cây lời gọi và cộng chi phí của các nút để ước lượng tổng thời gian. Cách làm này phù hợp khi các lời gọi con giải những bài toán độc lập. Nhưng trong nhiều thuật toán, các nhánh khác nhau lại yêu cầu giải cùng một bài toán con nhiều lần. Nếu cứ cộng chi phí của mọi lời gọi như thể chúng đều là công việc mới, ta có thể dự đoán thời gian lớn hơn nhiều so với số trạng thái thực sự cần giải khi có lưu kết quả.

**Bài toán con trùng lặp (overlapping subproblems)** xuất hiện khi nhiều lời gọi đệ quy cùng cần kết quả của một trạng thái con giống nhau. Nhận biết sự trùng lặp trước khi cộng chi phí là bước quan trọng để phân biệt thuật toán chia để trị với quy hoạch động, ước lượng lợi ích của memoization và xác định đúng thời gian cũng như bộ nhớ.

Bài học thuộc chương **Đệ quy và truy hồi** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, trọng tâm là xác định trạng thái con, phát hiện những trạng thái được yêu cầu nhiều lần và chỉ cộng chi phí cho công việc thực sự cần thực hiện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt số lần gọi đệ quy với số bài toán con khác nhau.
- Định nghĩa một trạng thái con bằng đầy đủ thông tin ảnh hưởng đến kết quả.
- Nhận diện bài toán con trùng lặp trong cây đệ quy.
- Giải thích vì sao Fibonacci đệ quy trực tiếp có nhiều lời gọi lặp lại.
- Đếm số trạng thái duy nhất và số chuyển tiếp giữa các trạng thái.
- Dùng memoization hoặc tabulation để tránh tính lại cùng trạng thái.
- Phân tích thời gian, bộ nhớ lưu kết quả và stack đệ quy.
- Nhận biết khi việc lưu cache không có lợi hoặc không an toàn.

## 1. Cây lời gọi không phải lúc nào cũng là tập bài toán khác nhau

Một lời gọi đệ quy có thể tạo ra nhiều lời gọi con. Nếu mỗi lời gọi con giải một bài toán riêng, ta có thể cộng chi phí của từng nhánh. Tuy nhiên, nếu hai nhánh cùng yêu cầu một trạng thái giống nhau, cây lời gọi sẽ chứa nhiều nút biểu diễn cùng một công việc logic.

Hãy phân biệt ba đại lượng:

- **Số lần gọi:** tổng số lần hàm được thực thi, kể cả những lần có cùng tham số hoặc cùng trạng thái.
- **Số trạng thái khác nhau:** số bài toán con có nội dung đủ khác nhau để cần một kết quả riêng.
- **Số chuyển tiếp:** số quan hệ phụ thuộc mà thuật toán cần xét giữa các trạng thái.

Nếu không có lưu kết quả, một trạng thái có thể được tính lại nhiều lần. Nếu lưu kết quả theo trạng thái, mỗi trạng thái chỉ cần được giải một lần; những lần yêu cầu sau có thể lấy kết quả đã lưu.

### Thế nào là cùng một bài toán con?

Hai lời gọi chỉ được xem là cùng trạng thái khi toàn bộ thông tin quyết định kết quả của chúng giống nhau. Không nên kết luận hai lời gọi là giống nhau chỉ vì chúng có cùng kích thước.

Ví dụ:

- Trong Fibonacci, trạng thái được xác định bởi chỉ số \(n\). Hai lời gọi FIB(5) là cùng một trạng thái.
- Trong bài toán đường đi trên lưới, trạng thái có thể là tọa độ \((i,j)\). Hai đường đi khác nhau đến cùng ô \((i,j)\) vẫn yêu cầu cùng kết quả của trạng thái đó nếu phần còn lại của bài toán chỉ phụ thuộc tọa độ.
- Trong bài toán ba lô, trạng thái có thể cần cả chỉ số vật đang xét và sức chứa còn lại, chẳng hạn \((i,W)\). Chỉ dùng \(i\) làm khóa cache là không đủ vì cùng một vật nhưng sức chứa khác nhau có thể cho kết quả khác.

Một trạng thái phải chứa đủ thông tin để kết quả của nó không phụ thuộc vào lịch sử đã dẫn đến trạng thái đó. Nếu kết quả còn phụ thuộc vào một biến ngữ cảnh, cấu hình hoặc tập lựa chọn đã dùng, thông tin ấy phải được đưa vào trạng thái hoặc được xử lý rõ ràng.

## 2. Ví dụ điển hình: Fibonacci đệ quy trực tiếp

Dãy Fibonacci được định nghĩa:

\[
F(0)=0,\qquad F(1)=1
\]

và với \(n\geq2\):

\[
F(n)=F(n-1)+F(n-2)
\]

Cách cài đặt đệ quy trực tiếp:

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

Mỗi lời gọi FIB(n) ngoài trường hợp cơ sở tạo ra hai lời gọi con. Cây lời gọi có dạng:

~~~text
                 FIB(5)
                /      \
           FIB(4)       FIB(3)
           /   \        /   \
       FIB(3) FIB(2) FIB(2) FIB(1)
       /  \    / \     / \
    FIB(2) FIB(1) ...  ...
~~~

Các nhánh cùng gọi FIB(3) và FIB(2). Những lời gọi này có cùng đối số, do đó giải cùng một trạng thái, nhưng cách cài đặt trực tiếp vẫn tính lại kết quả.

### Hệ thức cho số lời gọi

Gọi \(C(n)\) là tổng số lần gọi hàm để tính FIB(n), bao gồm lời gọi hiện tại. Khi \(n\leq1\), có một lời gọi. Với \(n\geq2\):

\[
C(n)=C(n-1)+C(n-2)+1
\]

Hệ thức này có nghiệm tăng theo hàm mũ:

\[
C(n)\in\Theta(\varphi^n)
\]

với \(\varphi=(1+\sqrt5)/2\), là tỷ lệ vàng. Vì mỗi lời gọi chỉ thực hiện thêm một lượng công việc hằng số ngoài hai lời gọi con, thời gian của cách đệ quy trực tiếp cũng là \(\Theta(\varphi^n)\).

### Nhưng chỉ có bao nhiêu trạng thái khác nhau?

Để tính FIB(n), các trạng thái có thể xuất hiện chỉ là:

\[
F(0),F(1),F(2),\ldots,F(n)
\]

Có đúng \(n+1\) trạng thái chỉ số khác nhau. Số lần gọi tăng theo hàm mũ, nhưng số bài toán con khác nhau chỉ tăng tuyến tính.

Đây là dấu hiệu rõ ràng của bài toán con trùng lặp: cây lời gọi có rất nhiều nút, nhưng nhiều nút cùng đại diện cho một trạng thái.

## 3. Đếm trạng thái duy nhất trước khi cộng chi phí

Một cách phân tích hữu ích là chuyển từ cây lời gọi sang đồ thị trạng thái:

- Mỗi đỉnh là một trạng thái con khác nhau.
- Một cạnh có hướng từ trạng thái \(s\) đến trạng thái \(t\) nếu giải \(s\) cần kết quả của \(t\).
- Một trạng thái có thể có nhiều trạng thái cha.

Trong cây lời gọi không có chia sẻ, mỗi lần xuất hiện của trạng thái tạo thành một nút riêng. Trong đồ thị trạng thái, những lần xuất hiện có cùng trạng thái được gộp thành một đỉnh, còn các quan hệ phụ thuộc được biểu diễn bằng cạnh.

Nếu mỗi trạng thái chỉ cần được tính một lần, thời gian tổng quát có thể mô tả bằng:

\[
T=\sum_{s\in S}C(s)+\sum_{e\in E}C_{\mathrm{transition}}(e)
\]

Trong đó:

- \(S\) là tập trạng thái duy nhất cần giải.
- \(C(s)\) là chi phí tính trạng thái \(s\), không bao gồm phần chuyển tiếp đã tách riêng.
- \(E\) là tập chuyển tiếp được xét.
- \(C_{\mathrm{transition}}(e)\) là chi phí xử lý một chuyển tiếp.

Nếu mỗi trạng thái có số chuyển tiếp bị chặn bởi hằng số và tra cứu kết quả cache có chi phí kỳ vọng \(O(1)\), thời gian thường là \(O(|S|)\). Nếu số chuyển tiếp tăng theo trạng thái, phải cộng cả số cạnh hoặc tổng chi phí chuyển tiếp.

### Vì sao không thể chỉ đếm số trạng thái?

Hai bài toán có cùng số trạng thái vẫn có thể có thời gian khác nhau:

- Một trạng thái có hai chuyển tiếp, bài toán khác có hàng trăm chuyển tiếp.
- Một trạng thái có thể xử lý trong \(O(1)\), trạng thái khác phải quét một danh sách dài.
- Khóa cache có thể là chuỗi hoặc số nguyên lớn, khiến việc băm và so sánh khóa không còn hằng số.

Đếm trạng thái là bước đầu. Sau đó phải tính chi phí xử lý mỗi trạng thái, các chuyển tiếp và thao tác tra cứu/lưu kết quả.

## 4. Memoization: lưu kết quả khi tính lần đầu

**Memoization** là kỹ thuật lưu kết quả của một trạng thái sau khi tính xong. Khi trạng thái được yêu cầu lần nữa, thuật toán trả lại kết quả đã lưu thay vì giải lại từ đầu.

~~~text
FIB-MEMO(n):
    memo = empty map

    function solve(k):
        if k <= 1:
            return k
        if memo contains k:
            return memo[k]

        value = solve(k - 1) + solve(k - 2)
        memo[k] = value
        return value

    return solve(n)
~~~

Với cách cài đặt này:

- Mỗi trạng thái không phải cơ sở từ 2 đến \(n\) chỉ cần được tính một lần; các lời gọi đến hai trạng thái cơ sở có thể lặp lại nhưng mỗi lần chỉ làm công việc hằng số.
- Mỗi trạng thái không phải cơ sở có hai yêu cầu đến trạng thái nhỏ hơn.
- Mỗi lần tra cứu cache và phép cộng được xem là \(O(1)\) trong mô hình số nguyên từ máy.

Do đó thời gian là \(O(n)\) trong mô hình từ máy, nơi phép cộng hai số nguyên được xem là hằng số, và bảng memo cần \(O(n)\) mục. Độ sâu lời gọi đệ quy vẫn là \(O(n)\), nên stack cũng cần \(O(n)\) bộ nhớ. Tổng không gian phụ là \(O(n)\) từ máy.

Nếu xét độ dài bit của kết quả, giả định phép cộng hằng số không còn phù hợp. Số Fibonacci \(F(k)\) có \(\Theta(k)\) bit. Dùng phép cộng số nguyên lớn cơ bản, phép cộng ở trạng thái \(k\) có thể tốn \(O(k)\) thao tác bit. Tổng chi phí từ \(k=2\) đến \(n\) khi đó là:

\[
\sum_{k=2}^{n}O(k)=O(n^2)
\]

Bảng memo cũng lưu các số có độ dài tăng dần; tổng số bit của các giá trị Fibonacci từ \(F(0)\) đến \(F(n)\) là \(O(n^2)\). Vì vậy, phải nêu rõ đang phân tích theo số phép toán trên từ máy hay theo bit.

### Điều kiện để memoization đúng

Memoization chỉ an toàn nếu khóa cache nhận diện đầy đủ trạng thái và kết quả của trạng thái không thay đổi giữa các lần yêu cầu.

Ví dụ, với hàm solve(i, capacity), nếu kết quả phụ thuộc cả i và capacity, khóa phải chứa cả hai giá trị. Dùng riêng i có thể khiến một kết quả được tính ở sức chứa này bị dùng nhầm cho sức chứa khác.

Ngoài ra:

- Không nên cache kết quả phụ thuộc trạng thái toàn cục có thể thay đổi mà không đưa trạng thái đó vào khóa.
- Nếu đầu vào bị sửa trong quá trình tính, cần bảo đảm cache vẫn nhất quán.
- Với dữ liệu có thể thay đổi theo thời gian, cần chính sách vô hiệu hóa cache phù hợp.
- Nếu khóa là đối tượng lớn, chi phí băm và so sánh khóa phải được tính.

## 5. Tabulation: tính từng trạng thái theo thứ tự phụ thuộc

**Tabulation** là cách tiếp cận từ dưới lên: xác định các trạng thái cần thiết, sắp xếp chúng theo thứ tự sao cho các trạng thái phụ thuộc đã có kết quả trước khi tính trạng thái hiện tại, rồi lưu kết quả vào bảng.

Fibonacci có thể được tính như sau:

~~~text
FIB-TABULATION(n):
    if n <= 1:
        return n

    dp[0] = 0
    dp[1] = 1
    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

Mỗi trạng thái i được tính một lần từ hai trạng thái đã có. Có \(O(n)\) trạng thái, mỗi trạng thái làm công việc hằng số theo mô hình từ máy, nên thời gian \(O(n)\). Bảng dp dùng \(O(n)\) bộ nhớ.

Nếu chỉ cần hai giá trị trước, có thể tối ưu:

~~~text
FIB-SPACE-OPTIMIZED(n):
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

Cách này vẫn có \(O(n)\) thời gian nhưng chỉ dùng \(O(1)\) biến phụ trong mô hình từ máy.

Memoization và tabulation cùng khai thác việc chỉ tính một lần mỗi trạng thái, nhưng khác nhau ở cách duyệt:

| Tiêu chí | Memoization | Tabulation |
| --- | --- | --- |
| Cách tính | Từ trên xuống, theo yêu cầu | Từ dưới lên, theo thứ tự đã chọn |
| Trạng thái được tính | Thường chỉ tính trạng thái thật sự được yêu cầu | Thường tính toàn bộ vùng trạng thái đã lập bảng |
| Stack đệ quy | Có thể cần | Thường không cần |
| Kiểm soát thứ tự | Do lời gọi đệ quy dẫn dắt | Do vòng lặp xác định |
| Bộ nhớ kết quả | Cache/map hoặc bảng | Bảng DP, có thể nén chiều |

## 6. Ví dụ: đường đi trên lưới

Cho lưới có \(r\) hàng và \(c\) cột. Từ ô \((i,j)\), ta chỉ được đi sang phải hoặc đi xuống. Hãy đếm số đường đi từ góc trên bên trái đến ô \((r-1,c-1)\), giả sử mọi ô đều đi được.

Gọi \(P(i,j)\) là số đường đi đến ô \((i,j)\). Khi đó:

\[
P(0,0)=1
\]

Các ô ở hàng đầu hoặc cột đầu chỉ có một cách đi đến. Với ô bên trong:

\[
P(i,j)=P(i-1,j)+P(i,j-1)
\]

### Đệ quy trực tiếp lặp lại trạng thái

Nếu viết hàm đệ quy theo công thức trên, để tính \(P(i,j)\), ta gọi:

- \(P(i-1,j)\)
- \(P(i,j-1)\)

Hai nhánh có thể cùng cần các ô ở vùng phía trên bên trái. Chẳng hạn, nhiều đường đi khác nhau dẫn đến cùng một ô trung gian \((i-1,j-1)\). Nếu không lưu kết quả, trạng thái đó có thể được tính nhiều lần.

### Đếm trạng thái duy nhất

Chỉ có \(rc\) tọa độ ô trong lưới. Mỗi ô là một trạng thái. Mỗi trạng thái có tối đa hai chuyển tiếp đến ô phía trên và ô bên trái khi tính theo chiều ngược, hoặc hai phụ thuộc tương ứng trong công thức.

Với memoization hoặc tabulation:

- Số trạng thái là \(rc\).
- Mỗi trạng thái có tối đa hai phụ thuộc.
- Chi phí mỗi trạng thái là \(O(1)\) theo mô hình số nguyên từ máy.

Vì vậy, thời gian là \(O(rc)\). Bảng lưu kết quả cần \(O(rc)\) bộ nhớ; nếu chỉ cần một hàng kết quả trước đó, có thể giảm bộ nhớ xuống \(O(c)\).

### Khi có ô bị chặn

Nếu một số ô không thể đi qua, trạng thái vẫn là tọa độ \((i,j)\), nhưng công thức cần thêm điều kiện: kết quả bằng 0 nếu ô bị chặn. Các ô còn lại dùng tổng của những ô tiền nhiệm hợp lệ. Số trạng thái vẫn không vượt quá \(rc\), nhưng tập chuyển tiếp có thể ít hơn.

## 7. Ví dụ: edit distance

Cho hai chuỗi \(X\) và \(Y\) có độ dài lần lượt là \(m\) và \(n\). Khoảng cách chỉnh sửa Levenshtein là số thao tác chèn, xóa hoặc thay thế tối thiểu để biến chuỗi này thành chuỗi kia.

Đặt \(D(i,j)\) là chi phí tối thiểu để biến tiền tố gồm \(i\) ký tự của \(X\) thành tiền tố gồm \(j\) ký tự của \(Y\). Trạng thái đầy đủ là cặp \((i,j)\), không phải chỉ một chỉ số.

Điều kiện cơ sở:

\[
D(i,0)=i,\qquad D(0,j)=j
\]

Với \(i,j>0\), đặt:

\[
\delta=
\begin{cases}
0 & \text{nếu }X_i=Y_j\\
1 & \text{nếu }X_i\ne Y_j
\end{cases}
\]

Khi đó:

\[
D(i,j)=\min
\begin{cases}
D(i-1,j)+1 & \text{xóa}\\
D(i,j-1)+1 & \text{chèn}\\
D(i-1,j-1)+\delta & \text{khớp hoặc thay thế}
\end{cases}
\]

### Số trạng thái và thời gian

Có \((m+1)(n+1)\) trạng thái cặp chỉ số. Mỗi trạng thái xét tối đa ba chuyển tiếp, nên:

\[
T(m,n)=O(mn)
\]

Bảng đầy đủ dùng \(O(mn)\) bộ nhớ. Nếu chỉ cần giá trị khoảng cách, có thể tính theo từng hàng và giữ hàng hiện tại cùng hàng trước, giảm bộ nhớ xuống \(O(\min(m,n))\) bằng cách chọn chiều phù hợp.

Điểm quan trọng là nhiều đường đi trong cây đệ quy dẫn đến cùng cặp \((i,j)\). Khi nhận diện trạng thái là cặp chỉ số, ta chỉ tính mỗi ô một lần thay vì tính lại cùng tiền tố trong nhiều nhánh.

## 8. Phân biệt bài toán con trùng lặp với bài toán con độc lập

Không phải mọi thuật toán chia nhỏ bài toán đều có bài toán con trùng lặp.

### Chia để trị với các bài toán con độc lập

Merge sort chia mảng thành hai nửa không giao nhau, sắp xếp từng nửa rồi trộn. Hai bài toán con xử lý các phần tử khác nhau. Mặc dù kích thước có thể bằng nhau, chúng không phải cùng một trạng thái đầu vào.

Hệ thức truy hồi:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Hai nhánh cần giải hai mảng con khác nhau. Không thể chỉ vì cả hai có kích thước \(n/2\) mà gộp thành một bài toán con duy nhất.

### Bài toán con trùng lặp

Trong Fibonacci, hai nhánh có thể cùng yêu cầu FIB(k) với đúng cùng chỉ số k. Trong đường đi lưới, nhiều đường khác nhau có thể cùng yêu cầu kết quả của một tọa độ. Đây là những trạng thái giống nhau về mặt bài toán, nên kết quả có thể được chia sẻ.

### So sánh

| Đặc điểm | Chia để trị độc lập | Bài toán con trùng lặp |
| --- | --- | --- |
| Quan hệ giữa các nhánh | Giải dữ liệu con khác nhau | Có thể yêu cầu cùng trạng thái |
| Cấu trúc tự nhiên | Cây đệ quy | Đồ thị trạng thái có thể hội tụ |
| Cộng chi phí | Cộng chi phí các bài toán con | Cần tránh cộng lại trạng thái đã tính |
| Kỹ thuật thường dùng | Chia để trị | Memoization hoặc tabulation |
| Ví dụ | Merge sort | Fibonacci, edit distance, đường đi lưới |

Một thuật toán có thể kết hợp cả hai: chia bài toán thành các phần, nhưng các phần đó vẫn có thể cùng phụ thuộc vào một số trạng thái chung. Cần xét cấu trúc trạng thái thực tế, không chỉ dựa vào tên kỹ thuật.

## 9. Cách xác định trạng thái đúng

Chọn trạng thái là bước quan trọng nhất khi muốn nhận diện sự trùng lặp. Trạng thái quá ít thông tin có thể gộp nhầm hai bài toán khác nhau; trạng thái quá nhiều thông tin có thể bỏ lỡ cơ hội chia sẻ kết quả.

Một trạng thái tốt cần:

1. Chứa mọi thông tin ảnh hưởng đến kết quả bài toán con.
2. Không chứa lịch sử không còn ảnh hưởng đến tương lai của bài toán.
3. Có thể so sánh hoặc mã hóa thành khóa ổn định.
4. Có quan hệ chuyển tiếp đến những trạng thái nhỏ hơn hoặc đã biết kết quả.
5. Có điều kiện cơ sở rõ ràng.

### Ví dụ: ba lô 0/1

Một trạng thái phổ biến là:

\[
DP(i,w)=\text{giá trị lớn nhất từ }i\text{ vật đầu với sức chứa }w
\]

Kết quả phụ thuộc cả số vật đã xét \(i\) và sức chứa \(w\). Nếu cache chỉ theo \(i\), hai lời gọi có cùng số vật nhưng sức chứa khác nhau sẽ bị coi nhầm là một trạng thái.

Nếu \(n\) là số vật và \(W\) là sức chứa nguyên, có tối đa \((n+1)(W+1)\) trạng thái. Cách quy hoạch động cơ bản có thời gian và bộ nhớ \(O(nW)\). Khi \(W\) được mã hóa nhị phân, đây là ví dụ về thuật toán giả đa thức theo giá trị sức chứa.

### Trạng thái chứa tập hợp

Trong bài toán đường đi Hamilton hoặc người bán hàng, trạng thái có thể cần một tập đỉnh đã thăm và đỉnh hiện tại, chẳng hạn \((S,v)\). Chỉ lưu \(v\) là không đủ vì khả năng tiếp tục phụ thuộc những đỉnh đã được dùng.

Số trạng thái có thể lên đến \(O(n2^n)\), nên dù có memoization, thời gian vẫn có thể là hàm mũ. Memoization loại bỏ việc tính lại cùng trạng thái; nó không bảo đảm số trạng thái duy nhất là nhỏ.

## 10. Từ cây đệ quy sang đồ thị phụ thuộc

Để kiểm tra sự trùng lặp một cách có hệ thống:

1. Viết định nghĩa đệ quy hoặc hệ thức truy hồi.
2. Liệt kê trạng thái mà mỗi lời gọi đại diện.
3. Vẽ vài mức đầu của cây lời gọi.
4. Đánh dấu các nút có cùng trạng thái.
5. Gộp các nút cùng trạng thái thành một đỉnh trong đồ thị phụ thuộc.
6. Đếm số đỉnh duy nhất và số cạnh/chuyển tiếp.
7. Xác định thứ tự tính để mọi phụ thuộc được giải trước.
8. Tính chi phí của mỗi trạng thái và chi phí tra cứu/lưu kết quả.

Ví dụ Fibonacci:

~~~text
F(5)
  -> F(4), F(3)
F(4)
  -> F(3), F(2)
F(3)
  -> F(2), F(1)
F(2)
  -> F(1), F(0)
~~~

Trong cây lời gọi, F(3) và F(2) xuất hiện nhiều lần. Trong đồ thị trạng thái, mỗi chỉ số chỉ có một đỉnh F(k), với các cạnh phụ thuộc từ F(k) đến F(k-1) và F(k-2).

Nếu đồ thị phụ thuộc không có chu trình và số trạng thái hữu hạn, ta có thể tính theo thứ tự topo. Với trạng thái đệ quy giảm theo k, thứ tự từ nhỏ đến lớn là một thứ tự topo tự nhiên.

## 11. Ước lượng lợi ích và chi phí của cache

Memoization giảm số lần tính lại nhưng phải trả chi phí để lưu và tra cứu kết quả.

### Thời gian

Gọi \(N\) là số trạng thái duy nhất, \(E\) là số chuyển tiếp và \(C(s)\) là chi phí tính riêng trạng thái \(s\). Một mô hình tổng quát là:

\[
T_{\mathrm{memo}}
=O\left(
\sum_{s\in S}C(s)
+|E|\cdot C_{\mathrm{lookup}}
\right)
\]

Nếu mỗi trạng thái có tối đa \(d\) chuyển tiếp, \(d\) là hằng số và tra cứu cache có chi phí kỳ vọng \(O(1)\), thời gian có thể là \(O(N)\) khi xử lý mỗi trạng thái tốn hằng số.

Với khóa dài hoặc cấu trúc dữ liệu phức tạp, \(C_{\mathrm{lookup}}\) có thể phụ thuộc kích thước khóa. Ví dụ, băm một chuỗi dài \(L\) có thể cần \(O(L)\) thời gian nếu hash chưa được lưu sẵn.

### Bộ nhớ

Cache cần lưu kết quả cho các trạng thái đã tính. Nếu có \(N\) trạng thái và mỗi kết quả chiếm \(O(1)\) từ máy, bộ nhớ cache là \(O(N)\). Nếu kết quả có kích thước biến thiên, cần cộng kích thước thực tế:

\[
S_{\mathrm{cache}}=\sum_{s\in S}\operatorname{size}(\operatorname{result}(s))
\]

Ngoài cache còn có thể có:

- Metadata và khóa của bảng băm.
- Stack đệ quy.
- Bộ nhớ cho các trạng thái đang chờ.
- Bản sao dữ liệu đầu vào hoặc kết quả trung gian.

Vì vậy, memoization thường đánh đổi bộ nhớ để giảm thời gian. Với không gian trạng thái rất lớn, cache có thể vượt giới hạn RAM.

### Khi cache có thể không hữu ích

- Mỗi trạng thái chỉ được yêu cầu một lần.
- Số trạng thái duy nhất gần bằng số lời gọi ban đầu.
- Chi phí tra cứu và lưu cache lớn hơn phần công việc tiết kiệm.
- Bộ nhớ cache vượt giới hạn cho phép.
- Trạng thái không thể được mã hóa hoặc so sánh ổn định.
- Kết quả phụ thuộc dữ liệu thay đổi mà cache không theo dõi.

Không nên thêm memoization chỉ vì một hàm có đệ quy. Trước hết phải xác định có trạng thái lặp lại và lợi ích có lớn hơn chi phí lưu trữ hay không.

## 12. Đệ quy có thể có trạng thái lặp nhưng không có chu trình phụ thuộc

Trong quy hoạch động thông thường, một trạng thái thường phụ thuộc vào các trạng thái nhỏ hơn. Các quan hệ này tạo thành đồ thị có hướng không chu trình (DAG), nên có thể tính mỗi trạng thái một lần theo thứ tự phù hợp.

Nếu một trạng thái phụ thuộc vòng trở lại chính nó, chỉ memoization đơn giản có thể không đủ. Ví dụ, khi trạng thái solve(s) gọi lại solve(s) trước khi kết quả được ghi vào cache, thuật toán có thể đệ quy vô hạn.

Với bài toán có chu trình, cần mô hình khác, chẳng hạn:

- Phân tích trạng thái theo điểm cố định.
- Dùng thuật toán trên đồ thị để xử lý thành phần liên thông mạnh.
- Dùng quy hoạch động trên DAG sau khi biến đổi trạng thái.
- Dùng thuật toán lặp đến khi hội tụ nếu bài toán có tính chất bảo đảm.

Vì vậy, khi thiết kế memoization, hãy kiểm tra cả việc trạng thái có lặp lại lẫn cấu trúc phụ thuộc có tiến triển đến điều kiện cơ sở hay không.

## 13. Những lỗi thường gặp

- **Đồng nhất số lời gọi với số trạng thái:** cây lời gọi có thể có nhiều nút cùng trạng thái.
- **Gộp trạng thái chỉ theo kích thước:** hai bài toán cùng kích thước nhưng dữ liệu hoặc tham số khác nhau có thể cho kết quả khác.
- **Đếm số trạng thái mà bỏ qua chuyển tiếp:** một trạng thái có thể có nhiều cạnh hoặc chi phí xử lý lớn.
- **Cho rằng memoization luôn làm thuật toán tuyến tính:** số trạng thái duy nhất có thể vẫn là hàm mũ.
- **Quên chi phí cache:** khóa, băm, so sánh, cấp phát và lưu kết quả đều có chi phí.
- **Bỏ qua stack:** memoization giảm số lần tính nhưng lời gọi đệ quy sâu vẫn cần stack.
- **Dùng khóa cache thiếu tham số:** có thể trả kết quả sai cho một trạng thái khác.
- **Nhầm bài toán con có cùng kích thước với bài toán con giống nhau:** hai nửa khác nhau của mảng trong merge sort không phải cùng một trạng thái.
- **Tính mọi trạng thái không cần thiết:** tabulation có thể tính cả vùng trạng thái không thể đạt tới; memoization thường chỉ tính trạng thái được yêu cầu.
- **Bỏ qua chu trình phụ thuộc:** cache thông thường không tự giải quyết đệ quy vòng.
- **Quên kích thước kết quả:** số trạng thái ít nhưng mỗi kết quả lớn vẫn có thể dùng nhiều bộ nhớ.

## 14. Quy trình phân tích trước khi cộng chi phí đệ quy

Khi gặp một thuật toán đệ quy, hãy làm theo trình tự:

1. Viết rõ trạng thái mà mỗi lời gọi biểu diễn, gồm mọi tham số ảnh hưởng kết quả.
2. Xác định điều kiện cơ sở và cách trạng thái tiến gần điều kiện đó.
3. Vẽ cây lời gọi cho đầu vào nhỏ để quan sát những nhánh hội tụ.
4. Đánh dấu các lời gọi có cùng trạng thái, không chỉ cùng kích thước.
5. Xây dựng tập trạng thái duy nhất và đồ thị phụ thuộc.
6. Đếm số trạng thái, số chuyển tiếp và chi phí của mỗi trạng thái.
7. Nếu có trùng lặp, đánh giá memoization hoặc tabulation.
8. Tính thời gian sau khi loại bỏ việc giải lại trạng thái.
9. Tính bộ nhớ cache, stack và dữ liệu tạm tồn tại đồng thời.
10. Nêu rõ mô hình chi phí, giả định về khóa cache và kích thước kết quả.

## Kết luận

Trước khi cộng chi phí của một cây đệ quy, cần xác định mỗi nút có đại diện cho một bài toán con mới hay chỉ lặp lại trạng thái đã xuất hiện. Cây lời gọi đếm số lần thực thi; đồ thị trạng thái cho biết có bao nhiêu bài toán con khác nhau và chúng phụ thuộc vào nhau như thế nào.

Khi nhiều nhánh cùng yêu cầu một trạng thái, memoization hoặc tabulation có thể tính kết quả một lần rồi chia sẻ. Lợi ích phụ thuộc vào số trạng thái duy nhất, số chuyển tiếp, chi phí xử lý mỗi trạng thái và chi phí bộ nhớ. Xác định đúng trạng thái là điều kiện để vừa tránh tính lại vừa giữ tính đúng đắn; gộp thiếu tham số có thể làm sai kết quả, còn gộp quá ít thì bỏ lỡ cơ hội tiết kiệm. Sau khi nhận diện cấu trúc phụ thuộc, ta mới có cơ sở để lập hệ thức truy hồi và đánh giá thời gian, bộ nhớ chính xác hơn.
