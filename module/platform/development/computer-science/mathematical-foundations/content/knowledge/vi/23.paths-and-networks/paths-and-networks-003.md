# Đường đi Euler, chu trình Euler và điều kiện tồn tại

## 1. Đi qua mọi cạnh đúng một lần

Giả sử một mạng đường được mô hình hóa bằng đồ thị. Ta muốn tìm một hành trình đi qua mọi đoạn đường đúng một lần. Các giao lộ có thể được ghé nhiều lần, nhưng không được bỏ sót hoặc dùng lại một đoạn đường.

Đây là bài toán Euler. Đối tượng cần bao phủ là **cạnh**, khác với bài toán ghé mỗi đỉnh đúng một lần.

Trong chương **Đường đi và mạng**, bài học này xây dựng điều kiện tồn tại từ bậc đỉnh và tính liên thông, rồi giải thích cách ghép các hành trình khép kín để tạo một hành trình Euler. Lập luận kết nối bổ đề bắt tay, chứng minh điều kiện cần–đủ và thiết kế thuật toán trong nền tảng toán học cho khoa học máy tính.

Ta bắt đầu với đồ thị vô hướng hữu hạn. Có thể cho phép cạnh song song và khuyên nếu mỗi cạnh được nhận diện riêng; đồ thị đơn là một trường hợp đặc biệt. Khi có khuyên, nó đóng góp 2 vào bậc của đỉnh.

## 2. Quy ước thuật ngữ

### Vệt đi và đường đi Euler

Một **vệt đi** là dãy cạnh liên tiếp không lặp cạnh; các đỉnh vẫn có thể lặp.

Một **đường đi Euler** theo cách gọi của bài là một vệt đi dùng **mọi cạnh của đồ thị đúng một lần**.

Về thuật ngữ tiếng Anh, đối tượng này là *Euler trail*. Nó không bắt buộc là đường đi đơn không lặp đỉnh.

### Mở và khép kín

- **Đường đi Euler mở:** điểm đầu và điểm cuối khác nhau.
- **Chu trình Euler**, hay hành trình Euler khép kín: điểm đầu trùng điểm cuối và vẫn dùng mỗi cạnh đúng một lần.

Tên “chu trình Euler” ở đây không yêu cầu chỉ lặp đỉnh đầu–cuối. Một đỉnh có thể được đi qua nhiều lần trong quá trình bao phủ các cạnh.

### Ví dụ lặp đỉnh nhưng không lặp cạnh

Hai tam giác \(A-B-C-A\) và \(A-D-E-A\) chung đỉnh \(A\). Hành trình:

\[
A-B-C-A-D-E-A
\]

dùng sáu cạnh đúng một lần, nên là chu trình Euler. Nó ghé \(A\) nhiều lần và không phải chu trình đơn.

## 3. Chỉ phần đồ thị có cạnh mới cần tham gia hành trình

Đặt:

\[
V_+=\{v\in V:\deg(v)>0\}.
\]

Nếu đồ thị có ít nhất một cạnh, hành trình Euler phải nằm trong phần gồm các đỉnh \(V_+\). Các đỉnh cô lập không xuất hiện trong cạnh nào nên không cần được ghé để bao phủ cạnh.

Điều kiện liên thông đúng là:

\[
\boxed{\text{Mọi đỉnh bậc dương phải thuộc cùng một thành phần liên thông}.}
\]

Ví dụ, thêm một đỉnh cô lập vào đồ thị hai tam giác chung đỉnh không làm mất chu trình Euler đã có.

Ngược lại, hai tam giác rời nhau có mọi đỉnh bậc 2, nhưng không thể có một hành trình liên tục đi qua các cạnh của cả hai. Điều kiện bậc chẵn không thay thế được điều kiện liên thông của phần có cạnh.

## 4. Điều kiện cần từ việc vào và ra một đỉnh

Xét một đường đi Euler của đồ thị vô hướng.

Mỗi lần hành trình đi vào một đỉnh trung gian, nó cần rời đỉnh đó bằng một cạnh khác chưa dùng. Các lần đi vào và đi ra ghép thành cặp, nên các cạnh liên thuộc được sử dụng theo từng cặp.

### Nếu hành trình khép kín

Điểm xuất phát cũng là điểm kết thúc. Tại mọi đỉnh, kể cả đỉnh xuất phát, các lần vào–ra được cân bằng. Vì mọi cạnh được dùng hết:

\[
\boxed{\deg(v)\text{ chẵn với mọi }v.}
\]

### Nếu hành trình mở

Tại điểm đầu \(s\), có một lần rời đi không được ghép với một lần đi vào trước đó. Tại điểm cuối \(t\), có một lần đi vào không được ghép với một lần rời đi sau đó.

Vì vậy:

- \(s,t\) có bậc lẻ.
- Mọi đỉnh khác có bậc chẵn.

Do đó đường đi Euler mở đòi hỏi đúng hai đỉnh bậc lẻ, và chúng bắt buộc là hai đầu hành trình.

Khuyên không làm thay đổi kết luận chẵn lẻ vì mỗi khuyên đóng góp hai lần tham gia tại cùng đỉnh.

## 5. Định lý Euler cho đồ thị vô hướng

Giả sử đồ thị có ít nhất một cạnh. Khi đó:

### Chu trình Euler

\[
\boxed{
\text{Có chu trình Euler}
\Longleftrightarrow
\begin{cases}
\text{mọi đỉnh bậc dương nằm trong cùng một thành phần},\\
\text{mọi đỉnh có bậc chẵn}.
\end{cases}}
\]

### Đường đi Euler mở

\[
\boxed{
\text{Có đường đi Euler mở}
\Longleftrightarrow
\begin{cases}
\text{mọi đỉnh bậc dương nằm trong cùng một thành phần},\\
\text{có đúng hai đỉnh bậc lẻ}.
\end{cases}}
\]

Nếu dùng “đường đi Euler” để bao gồm cả mở và khép kín, điều kiện về số đỉnh bậc lẻ là **0 hoặc 2**, kèm điều kiện liên thông ở trên.

| Số đỉnh bậc lẻ | Nếu phần có cạnh liên thông |
|---:|---|
| 0 | Có chu trình Euler |
| 2 | Có đường đi Euler mở, hai đầu là hai đỉnh bậc lẻ |
| Từ 4 trở lên | Không có hành trình dùng mọi cạnh đúng một lần |

Theo bổ đề bắt tay, số đỉnh bậc lẻ luôn chẵn. Những trường hợp đúng 1 hoặc 3 đỉnh bậc lẻ không thể xuất hiện trong một đồ thị vô hướng hữu hạn hợp lệ.

## 6. Chứng minh tính đủ khi mọi bậc đều chẵn

Giả sử mọi đỉnh bậc dương nằm trong cùng thành phần và mọi bậc đều chẵn.

### Bước 1: tạo một hành trình khép kín

Bắt đầu tại một đỉnh có cạnh. Cứ đi theo một cạnh chưa dùng cho đến khi không thể đi tiếp.

Không thể bị kẹt ở một đỉnh khác điểm xuất phát: tại đỉnh đó, số cạnh đã dùng để vào–ra trước đây là chẵn, và lần vừa đi vào thêm một cạnh. Số cạnh đã dùng tại đỉnh đang là lẻ. Vì tổng bậc ban đầu chẵn, vẫn phải còn ít nhất một cạnh chưa dùng để đi ra.

Vậy khi dừng, ta phải quay về điểm xuất phát. Thu được một vệt đi khép kín.

### Bước 2: nếu còn cạnh, tìm một điểm để ghép tiếp

Nếu chưa dùng hết mọi cạnh, tính liên thông của phần có cạnh bảo đảm có một đỉnh trên hành trình hiện tại liên thuộc với cạnh chưa dùng. Nếu không, phần cạnh đã đi sẽ tách rời hoàn toàn phần còn lại.

Sau khi bỏ các cạnh của một vệt đi khép kín, số cạnh đã bỏ tại mỗi đỉnh là chẵn. Phần cạnh còn lại vì vậy vẫn có bậc chẵn ở mọi đỉnh.

Từ đỉnh được chọn, lặp lại bước 1 trên các cạnh chưa dùng để tạo một vệt đi khép kín mới.

### Bước 3: ghép hai hành trình

Chèn hành trình mới vào hành trình cũ tại đỉnh chung. Không cạnh nào bị dùng lại vì hành trình mới chỉ dùng các cạnh còn lại.

Lặp đến khi không còn cạnh chưa dùng. Số cạnh hữu hạn và mỗi lần ghép dùng thêm cạnh, nên quá trình kết thúc bằng một chu trình Euler.

Đây là ý tưởng của thuật toán Hierholzer.

## 7. Chứng minh tính đủ khi có đúng hai đỉnh bậc lẻ

Giả sử hai đỉnh bậc lẻ là \(s,t\), và phần có cạnh liên thông.

Thêm một cạnh phụ nối \(s\) với \(t\). Nếu chúng đã có cạnh, coi cạnh phụ là một cạnh song song có định danh riêng. Hai bậc lẻ đều tăng 1 và trở thành chẵn, còn các bậc khác không đổi.

Theo kết quả vừa chứng minh, đồ thị mới có chu trình Euler. Xem chu trình đó bắt đầu ngay sau cạnh phụ và kết thúc ngay trước cạnh phụ. Bỏ cạnh phụ đi, ta thu được hành trình:

- Bắt đầu ở một trong hai đỉnh \(s,t\).
- Kết thúc ở đỉnh còn lại.
- Dùng mọi cạnh ban đầu đúng một lần.

Vậy có đường đi Euler mở. Cạnh phụ chỉ là công cụ chứng minh và không thuộc kết quả cuối cùng.

## 8. Ví dụ nhận biết bằng bậc và liên thông

### Ví dụ 1: một đường bốn đỉnh

Đồ thị \(A-B-C-D\) có bậc \(1,2,2,1\). Có đúng hai đỉnh bậc lẻ \(A,D\), phần có cạnh liên thông.

Vì vậy có đường đi Euler mở từ \(A\) đến \(D\), hoặc theo chiều ngược lại, và không có chu trình Euler.

### Ví dụ 2: hai tam giác chung một đỉnh

Đỉnh chung có bậc 4, bốn đỉnh còn lại có bậc 2. Mọi bậc đều chẵn và đồ thị liên thông, nên có chu trình Euler:

\[
A-B-C-A-D-E-A.
\]

### Ví dụ 3: hình sao có ba lá

Đỉnh trung tâm bậc 3, ba lá đều bậc 1. Có bốn đỉnh bậc lẻ, nên không có đường đi Euler, dù đồ thị liên thông.

### Ví dụ 4: hai tam giác rời nhau

Mọi đỉnh đều bậc 2, nhưng phần có cạnh có hai thành phần. Không có hành trình Euler bao phủ toàn bộ đồ thị.

Các ví dụ cho thấy phải kiểm tra cả liên thông lẫn bậc. Chỉ một trong hai điều kiện là chưa đủ.

## 9. Chọn điểm xuất phát đúng

Nếu có đúng hai đỉnh bậc lẻ, một đường đi Euler mở phải xuất phát ở một đỉnh bậc lẻ và kết thúc ở đỉnh bậc lẻ còn lại. Không thể tùy ý chọn một đỉnh chẵn làm đầu của hành trình dùng hết cạnh.

Nếu mọi bậc đều chẵn và có cạnh, có thể bắt đầu chu trình Euler tại bất kỳ đỉnh bậc dương nào: một chu trình có thể được xoay điểm bắt đầu đến lần nó ghé đỉnh đó.

Điều này không có nghĩa cứ đi tùy ý rồi dừng là đã dùng hết cạnh. Ví dụ, tam giác \(A-B-C-A\) kèm cạnh \(A-D\) có hai đỉnh bậc lẻ là \(A,D\). Nếu bắt đầu \(A\to D\), ta sẽ bị kẹt ngay ở \(D\), trong khi còn cả tam giác chưa đi.

Đường Euler vẫn tồn tại, chẳng hạn:

\[
A-B-C-A-D.
\]

Cách xây dựng phải biết ghép những phần còn lại, thay vì xem lần bị kẹt đầu tiên là kết luận không có nghiệm.

## 10. Thuật toán Hierholzer ở mức triển khai

Một cách tổ chức dùng ngăn xếp:

```text
check the Euler existence conditions
choose a valid starting vertex s
stack = [s]
answer = empty list
mark every edge unused

while stack is not empty:
    v = top of stack
    if v has an unused incident edge e joining v to u:
        mark e used
        push u onto stack
    else:
        append v to answer
        pop stack

reverse answer
```

Quá trình ghi đỉnh khi không còn cạnh để đi tiếp giúp các đoạn khép kín được ghép đúng thứ tự khi đảo kết quả. Với điều kiện đầu vào đã đúng, danh sách cuối mô tả một hành trình qua mọi cạnh đúng một lần.

### Cần nhận diện từng cạnh

Trong đồ thị vô hướng, cùng một cạnh thường xuất hiện tại hai danh sách kề. Hai mục đó phải dùng chung một định danh và một cờ `used`; không được xem chúng là hai cạnh riêng.

Nếu có cạnh song song, mỗi cạnh cần định danh khác nhau. Chỉ đánh dấu cặp đầu mút đã dùng sẽ làm mất các cạnh song song còn lại. Nếu đầu ra phải phân biệt chúng, cần lưu cả định danh cạnh đã đi, bên cạnh dãy đỉnh.

Một khuyên có thể được lưu bằng hai mục đầu mút tại cùng đỉnh, nhưng cờ dùng chung bảo đảm cạnh chỉ được sử dụng một lần.

### Chi phí

Nếu dùng danh sách kề và một con trỏ tại mỗi đỉnh để bỏ qua các mục đã xử lý, mỗi cạnh và mỗi mục kề chỉ cần xét số lần hằng số. Cộng với kiểm tra liên thông và bậc, thời gian là:

\[
\boxed{O(|V|+|E|).}
\]

Dữ liệu đồ thị, cờ cạnh, ngăn xếp và kết quả dùng \(O(|V|+|E|)\) bộ nhớ. Với \(m>0\), hành trình Euler có \(m\) lần đi cạnh và \(m+1\) lần xuất hiện đỉnh.

## 11. Trường hợp không có cạnh

Khi \(E=\varnothing\), không có cạnh nào cần bao phủ. Ta xử lý riêng thay vì chọn một đỉnh bậc dương, vì đỉnh như vậy không tồn tại.

Theo quy ước của bài:

- Nếu \(V\ne\varnothing\), hành trình độ dài 0 tại một đỉnh là hành trình Euler khép kín.
- Không có hành trình Euler mở vì không có cạnh để đi từ hai đỉnh khác nhau.
- Nếu \(V=\varnothing\), không có hành trình có đỉnh bắt đầu theo định nghĩa dãy đỉnh đang dùng. Một chương trình có thể dùng danh sách cạnh rỗng để biểu diễn “không có việc cần thực hiện”, nhưng đó cần là quy ước đầu ra được nêu rõ.

Các định lý với điều kiện liên thông của \(V_+\) ở trên được phát biểu cho \(m>0\) để tránh nhập nhằng ở trường hợp rỗng.

## 12. Phiên bản có hướng

Với đồ thị có hướng, hành trình phải đi theo chiều cạnh. Bậc vào và bậc ra thay cho bậc vô hướng.

Giả sử có ít nhất một cạnh. Gọi điều kiện liên thông yếu của phần có cạnh là: bỏ hướng mọi cạnh thì mọi đỉnh tham gia cạnh thuộc cùng một thành phần.

### Chu trình Euler có hướng

Có chu trình Euler có hướng khi và chỉ khi:

\[
\boxed{
\begin{cases}
\text{phần có cạnh liên thông yếu},\\
\deg^+(v)=\deg^-(v)\text{ với mọi }v.
\end{cases}}
\]

Mỗi lần ghé một đỉnh trên hành trình khép kín sử dụng một cạnh đi vào và một cạnh đi ra. Điều kiện cân bằng đúng tại từng đỉnh, không chỉ đúng về hai tổng toàn đồ thị.

### Đường đi Euler mở có hướng

Có đường đi Euler mở từ \(s\) đến \(t\) khi và chỉ khi phần có cạnh liên thông yếu và:

\[
\boxed{\deg^+(s)=\deg^-(s)+1,}
\]

\[
\boxed{\deg^-(t)=\deg^+(t)+1,}
\]

còn mọi đỉnh khác có bậc vào bằng bậc ra.

Tính đủ có thể chứng minh bằng cách thêm cạnh có hướng \(t\to s\), tạo trường hợp cân bằng rồi bỏ cạnh phụ khỏi chu trình Euler.

### Ví dụ

Các cạnh:

\[
A\to B,\quad B\to C,\quad C\to A,\quad A\to D
\]

cho \(A\) thừa một cạnh ra, \(D\) thừa một cạnh vào, \(B,C\) cân bằng. Có đường Euler:

\[
A\to B\to C\to A\to D.
\]

Không được chỉ đếm số đỉnh bậc lẻ sau khi bỏ hướng để giải bài toán có hướng. Chiều cạnh là một phần bắt buộc của điều kiện.

## 13. Euler khác Hamilton và khác đường đi ngắn nhất

| Bài toán | Yêu cầu chính |
|---|---|
| Đường đi hoặc chu trình Euler | Dùng mỗi cạnh đúng một lần |
| Đường đi hoặc chu trình Hamilton | Ghé mỗi đỉnh đúng một lần, với điều chỉnh điểm đầu–cuối khi khép kín |
| Đường đi ngắn nhất giữa hai đỉnh | Tối thiểu tổng chi phí, không buộc dùng mọi cạnh |

Một hành trình Euler có thể lặp đỉnh nhiều lần. Một đường đi ngắn nhất thường không bao phủ mọi cạnh. Điều kiện bậc chẵn dành cho Euler không tự giải quyết bài toán Hamilton.

Nếu mọi cạnh đều phải được dùng đúng một lần và trọng số cố định cộng dồn, tổng trọng số của mọi hành trình Euler đều là:

\[
\sum_{e\in E}w(e).
\]

Lúc này câu hỏi Euler là tồn tại và xây dựng thứ tự đi, không phải lựa chọn tập cạnh rẻ hơn. Nếu cho phép lặp một số cạnh để tạo hành trình bao phủ tất cả cạnh, bài toán tối ưu mới có thêm yếu tố lựa chọn những lần lặp.

## 14. Quy trình giải một bài toán Euler

1. Xác định đỉnh, cạnh và việc các cạnh có hướng hay không.
2. Xác nhận mỗi cạnh có phải dùng đúng một lần và đỉnh có được lặp không.
3. Tách riêng trường hợp không có cạnh.
4. Kiểm tra liên thông của phần đỉnh có tham gia cạnh.
5. Với vô hướng, đếm đỉnh bậc lẻ; với có hướng, kiểm tra chênh lệch bậc ra–vào.
6. Chọn đúng điểm xuất phát theo các điều kiện đã xác định.
7. Xây dựng hành trình và kiểm tra số cạnh đã dùng.
8. Nếu có cạnh song song, xác minh theo định danh từng cạnh.

Điều kiện tồn tại giúp tránh tìm kiếm vô ích khi không có nghiệm. Ngược lại, khi điều kiện đã đủ, một lần đi tùy ý bị kẹt sớm chỉ cho thấy cần ghép lại hành trình, không bác bỏ được định lý.

## 15. Bài tập tự kiểm tra

### Bài 1 — Hai đỉnh lẻ

Một đồ thị vô hướng có phần có cạnh liên thông và dãy bậc \((3,3,2,2,2)\). Nó có chu trình Euler hay đường đi Euler mở?

**Lời giải.** Có đúng hai đỉnh bậc lẻ, nên có đường đi Euler mở giữa chúng, nhưng không có chu trình Euler.

### Bài 2 — Bậc chẵn nhưng không liên thông

Hai chu trình bốn đỉnh rời nhau có chu trình Euler bao phủ toàn bộ đồ thị không?

**Lời giải.** Không. Mọi bậc đều chẵn nhưng phần có cạnh có hai thành phần, không thể có một hành trình liên tục dùng cạnh của cả hai.

### Bài 3 — Đỉnh cô lập

Một chu trình ba đỉnh kèm hai đỉnh cô lập có chu trình Euler không?

**Lời giải.** Có. Ba cạnh của tam giác tạo chu trình Euler. Hai đỉnh cô lập không có cạnh cần đi qua.

### Bài 4 — Hướng cạnh

Đồ thị có hướng có các cạnh \(A\to B,B\to A,A\to C\). Xác định hai đầu của đường đi Euler mở.

**Lời giải.** \(A\) có bậc ra lớn hơn bậc vào 1; \(C\) có bậc vào lớn hơn bậc ra 1; \(B\) cân bằng. Hành trình là \(A\to B\to A\to C\), bắt đầu ở \(A\), kết thúc ở \(C\).

### Bài 5 — Nhận diện đối tượng bị cấm lặp

Vì sao hành trình Euler được phép quay lại một đỉnh đã ghé nhưng không được dùng lại cùng cạnh?

**Lời giải.** Định nghĩa đặt điều kiện “đúng một lần” lên cạnh. Một đỉnh có nhiều cạnh liên thuộc có thể cần được ghé nhiều lần để sử dụng hết các cạnh ấy.

Điều kiện Euler được tạo bởi hai yêu cầu bổ sung cho nhau: phần có cạnh phải nối được thành một mạng, và các lần vào–ra tại từng đỉnh phải ghép được theo quy tắc bậc. Khi hai yêu cầu cùng thỏa, việc ghép các hành trình khép kín cho một cách xây dựng cụ thể.