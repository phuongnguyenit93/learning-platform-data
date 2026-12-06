# Hàng đợi bằng hai ngăn xếp và số lần di chuyển mỗi phần tử

Một hàng đợi (queue) tuân theo nguyên tắc FIFO: phần tử được thêm trước sẽ được lấy ra trước. Ngăn xếp (stack) lại tuân theo LIFO: phần tử thêm sau được lấy ra trước. Dù hai nguyên tắc có vẻ trái ngược, ta có thể kết hợp hai ngăn xếp để cài đặt một hàng đợi đúng FIFO.

Cách cài đặt dùng một ngăn xếp nhận phần tử mới và một ngăn xếp cung cấp phần tử cũ nhất. Khi ngăn xếp cung cấp rỗng, ta chuyển toàn bộ phần tử từ ngăn xếp nhận sang ngăn xếp cung cấp. Một lần chuyển có thể cần \(O(n)\) thao tác, nhưng mỗi phần tử chỉ được chuyển tối đa một lần trong suốt vòng đời của nó. Vì vậy, tổng chi phí của một chuỗi m thao tác là \(O(m)\), tương ứng chi phí khấu hao \(O(1)\) mỗi thao tác.

Bài học thuộc chương **Phân tích khấu hao** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này dùng hàng đợi hai ngăn xếp để minh họa cách phân tích chi phí của cả chuỗi thao tác thay vì chỉ nhìn vào một thao tác đắt nhất.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nguyên tắc FIFO của queue và LIFO của stack.
- Thiết kế queue bằng hai stack và giải thích vì sao thứ tự lấy ra vẫn đúng.
- Viết giả mã cho enqueue, dequeue và peek.
- Phân biệt chi phí tệ nhất của một thao tác với chi phí khấu hao của một chuỗi thao tác.
- Chứng minh mỗi phần tử được chuyển giữa hai stack tối đa một lần.
- Dùng phương pháp tổng hợp, phương pháp kế toán và phương pháp thế năng để suy ra \(O(1)\) khấu hao.
- Xác định giả định của mô hình chi phí và ảnh hưởng của cách cài đặt stack bên dưới.

## 1. Queue và stack có thứ tự khác nhau

### Hàng đợi FIFO

Queue hỗ trợ hai thao tác cơ bản:

- **enqueue(x):** thêm x vào cuối hàng đợi.
- **dequeue():** lấy và loại bỏ phần tử ở đầu hàng đợi.

Nếu thêm A, rồi B, rồi C, thứ tự lấy ra phải là A, B, C.

~~~text
enqueue(A), enqueue(B), enqueue(C)

front                         rear
  |                             |
  v                             v
 [A] -> [B] -> [C]

dequeue() returns A
~~~

### Ngăn xếp LIFO

Stack hỗ trợ:

- **push(x):** đặt x lên đỉnh stack.
- **pop():** lấy và loại bỏ phần tử ở đỉnh stack.
- **top():** xem phần tử ở đỉnh mà không loại bỏ.

Nếu push A, rồi B, rồi C, các phần tử được pop theo thứ tự C, B, A.

~~~text
push(A), push(B), push(C)

       top
        |
        v
       [C]
       [B]
       [A]

pop() returns C
~~~

Một stack đơn không thể trực tiếp cung cấp phần tử cũ nhất khi các phần tử mới hơn nằm trên đỉnh. Cài đặt hai stack sẽ đảo thứ tự một lần để phần tử cũ nhất trở thành phần tử trên đỉnh của stack thứ hai.

## 2. Cấu trúc hai ngăn xếp

Ta sử dụng:

- **in:** ngăn xếp nhận; mọi enqueue đẩy phần tử mới vào đây.
- **out:** ngăn xếp lấy ra; dequeue lấy phần tử trên đỉnh của đây.

Quy tắc quan trọng:

1. Enqueue luôn push vào in.
2. Dequeue lấy từ out nếu out không rỗng.
3. Chỉ khi out rỗng mới chuyển tất cả phần tử từ in sang out.
4. Nếu cả hai stack đều rỗng, queue đang rỗng.

### Vì sao phải chuyển toàn bộ?

Giả sử enqueue A, B, C theo thứ tự đó. Stack in có C ở đỉnh:

~~~text
in:
top -> C
       B
       A
~~~

Chuyển lần lượt bằng cách pop in rồi push out:

~~~text
Lần 1: pop C, push C vào out
Lần 2: pop B, push B vào out
Lần 3: pop A, push A vào out

out:
top -> A
       B
       C
~~~

Phần tử cũ nhất A bây giờ nằm trên đỉnh out. Các lần dequeue tiếp theo lần lượt lấy A, B, C mà không cần chuyển lại.

## 3. Bất biến biểu diễn và tính đúng đắn FIFO

Để chứng minh queue hai stack đúng, cần xác định thứ tự logic của các phần tử đang lưu.

Gọi:

- out là dãy phần tử đọc từ đỉnh xuống đáy của stack out.
- in là dãy phần tử đọc từ đáy lên đỉnh của stack in.

Thứ tự phần tử logic trong queue luôn là:

\[
Q = \operatorname{topToBottom}(out)
\;\Vert\;
\operatorname{bottomToTop}(in)
\]

Ký hiệu \(\Vert\) biểu thị phép nối hai dãy.

Ví dụ, nếu out có A ở đỉnh rồi B, còn in có D ở đáy rồi E ở đỉnh, thì queue logic là:

~~~text
out (top -> bottom): A, B
in  (bottom -> top): D, E

queue front -> rear: A, B, D, E
~~~

Các phần tử trong out luôn cũ hơn các phần tử trong in. Điều này xảy ra vì khi out còn phần tử, enqueue mới chỉ thêm vào in; thuật toán không chuyển các phần tử mới qua trước những phần tử cũ còn lại ở out.

### Bảo toàn bất biến khi enqueue

Enqueue(x) push x lên đỉnh in. Dãy bottom-to-top của in tăng thêm x ở cuối. Vì vậy, dãy queue logic cũng tăng thêm x ở cuối, đúng với định nghĩa enqueue.

### Bảo toàn bất biến khi chuyển stack

Khi out rỗng, toàn bộ queue hiện tại nằm trong in. Dãy bottom-to-top của in là thứ tự từ cũ đến mới. Pop từng phần tử từ in và push vào out đảo thứ tự đó, nên dãy top-to-bottom của out trở thành đúng thứ tự từ cũ đến mới.

Sau khi chuyển, queue logic không đổi; chỉ vị trí lưu trữ thay đổi.

### Bảo toàn bất biến khi dequeue

Nếu out không rỗng, phần tử trên đỉnh out là phần tử đầu tiên của dãy queue logic. Pop nó loại bỏ đúng phần tử cũ nhất.

Nếu out rỗng nhưng in không rỗng, chuyển toàn bộ in sang out. Theo lập luận trên, đỉnh out là phần tử cũ nhất. Pop đỉnh cũng loại bỏ đúng phần tử đầu.

Do đó, enqueue thêm ở cuối và dequeue lấy ở đầu. Cấu trúc hai stack thực hiện đúng ngữ nghĩa FIFO.

## 4. Thuật toán và giả mã

### Enqueue

~~~text
enqueue(x):
    in.push(x)
~~~

Chỉ cần một thao tác push vào in.

### Chuẩn bị phần tử để lấy ra

~~~text
prepare_out():
    if out.is_empty():
        while not in.is_empty():
            out.push(in.pop())
~~~

Hàm chỉ chuyển phần tử khi out rỗng. Nếu out còn phần tử, giữ nguyên để không đảo thứ tự giữa các phần tử cũ và mới.

### Dequeue

~~~text
dequeue():
    prepare_out()

    if out.is_empty():
        error "queue is empty"

    return out.pop()
~~~

Nếu queue rỗng, thao tác báo lỗi hoặc trả về một giá trị biểu thị không có phần tử, tùy giao diện của chương trình.

### Peek

~~~text
peek():
    prepare_out()

    if out.is_empty():
        error "queue is empty"

    return out.top()
~~~

Peek cũng cần chuẩn bị out khi out rỗng, nhưng không pop phần tử. Sau lần chuyển đầu tiên, những lần peek tiếp theo có thể đọc trực tiếp đỉnh out.

## 5. Ví dụ chạy từng thao tác

Xét chuỗi thao tác:

~~~text
enqueue(A)
enqueue(B)
enqueue(C)
dequeue()
enqueue(D)
enqueue(E)
dequeue()
dequeue()
dequeue()
dequeue()
~~~

Ta biểu diễn stack theo thứ tự từ đáy đến đỉnh:

| Thao tác | in (đáy → đỉnh) | out (đáy → đỉnh) | Kết quả |
| --- | --- | --- | --- |
| Ban đầu | rỗng | rỗng | — |
| enqueue(A) | A | rỗng | — |
| enqueue(B) | A, B | rỗng | — |
| enqueue(C) | A, B, C | rỗng | — |
| dequeue() | rỗng | C, B | A |
| enqueue(D) | D | C, B | — |
| enqueue(E) | D, E | C, B | — |
| dequeue() | D, E | C | B |
| dequeue() | D, E | rỗng | C |
| dequeue() | rỗng | E | D |
| dequeue() | rỗng | rỗng | E |

Ở lần dequeue đầu tiên, ba phần tử A, B, C được chuyển từ in sang out; A được lấy ra ngay sau đó. Khi out vẫn còn B và C, D và E chỉ được thêm vào in. Sau khi out rỗng, D và E mới được chuyển sang out.

Kết quả dequeue là A, B, C, D, E, đúng FIFO.

## 6. Chi phí của một thao tác và chi phí của cả chuỗi

Giả sử mỗi stack push hoặc pop tốn một đơn vị thời gian. Bỏ qua chi phí cấp phát của stack nền để tập trung vào số thao tác phần tử.

### Chi phí tệ nhất của enqueue

Enqueue chỉ push một phần tử vào in:

\[
T_{\mathrm{enqueue}}=O(1)
\]

Trong mô hình stack có push \(O(1)\). Nếu stack được cài bằng mảng động, một lần push có thể kích hoạt resize và tốn \(O(n)\) trong trường hợp xấu nhất; chi phí resize đó được phân tích riêng.

### Chi phí tệ nhất của dequeue

Nếu out không rỗng, dequeue chỉ pop một phần tử, tốn \(O(1)\).

Nếu out rỗng và in chứa k phần tử, thuật toán thực hiện:

- k lần pop từ in.
- k lần push vào out.
- Một lần pop từ out để trả kết quả.

Số thao tác stack là \(2k+1\), do đó:

\[
T_{\mathrm{dequeue,worst}}=O(k)=O(n)
\]

Một lần dequeue riêng lẻ có thể tốn tuyến tính theo số phần tử đang chờ.

### Vì sao không kết luận mỗi dequeue đều O(n)?

Sau khi chuyển k phần tử sang out, chúng nằm ở đó và được lấy ra từng phần tử một. Mỗi lần dequeue tiếp theo chỉ pop một lần cho đến khi out rỗng.

Không thể lặp lại việc chuyển cùng k phần tử đó: mỗi phần tử đã rời in và sẽ không quay lại in. Vì vậy, chi phí chuyển lớn chỉ xảy ra một lần cho mỗi phần tử trong toàn bộ vòng đời của nó.

Để phân tích chính xác, cần xem một chuỗi thao tác thay vì nhân cận tệ nhất \(O(n)\) của dequeue với số lần dequeue.

## 7. Phương pháp tổng hợp: đếm số lần mỗi phần tử di chuyển

Xét một chuỗi bất kỳ gồm m thao tác queue, bắt đầu từ queue rỗng. Gọi N là số lần enqueue thành công trong chuỗi.

Mỗi phần tử được thêm vào có thể trải qua các sự kiện sau:

1. Một lần push vào in khi enqueue.
2. Không quá một lần pop khỏi in khi được chuyển sang out.
3. Không quá một lần push vào out trong cùng lần chuyển đó.
4. Không quá một lần pop khỏi out khi được dequeue.

Một phần tử không thể quay lại in sau khi đã chuyển sang out. Vì vậy, nó không thể bị chuyển lần thứ hai. Một phần tử chưa từng được dequeue có thể chưa được chuyển; điều đó chỉ làm số thao tác thực tế ít hơn.

Do đó, mỗi phần tử gây ra nhiều nhất bốn thao tác stack: một push vào in, một pop khỏi in, một push vào out và một pop khỏi out.

Với N phần tử được enqueue, tổng số thao tác stack bị chặn bởi:

\[
T_{\mathrm{total}}\leq 4N+O(m)=O(m)
\]

Phần \(O(m)\) bao gồm kiểm tra điều kiện, gọi thao tác queue và các công việc hằng số khác trong mỗi thao tác. Vì \(N\leq m\), tổng thời gian của m thao tác là \(O(m)\).

Chi phí khấu hao trung bình trên mỗi thao tác:

\[
\frac{T_{\mathrm{total}}}{m}=O(1)
\]

Đây là chứng minh tổng hợp: ta cộng tất cả công việc của chuỗi rồi chia cho số thao tác. Không cần giả định số phần tử trong queue luôn nhỏ hoặc mỗi dequeue đều rẻ.

### Một ví dụ đếm trực tiếp

Nếu enqueue 5 phần tử rồi dequeue cả 5:

- 5 push vào in.
- 5 pop khỏi in để chuyển.
- 5 push vào out.
- 5 pop khỏi out để trả kết quả.

Tổng cộng 20 thao tác stack, tức 4 thao tác cho mỗi phần tử. Nếu đo từng dequeue, lần đầu có thể chịu chi phí chuyển 5 phần tử; bốn lần sau chỉ pop. Tổng vẫn là tuyến tính theo số phần tử.

Nếu enqueue 5 phần tử nhưng không dequeue, chỉ có 5 push vào in. Các phần tử chưa cần chuyển, nên chi phí nhỏ hơn cận trên.

## 8. Phương pháp kế toán: dành tín dụng cho lần chuyển sau

Phương pháp kế toán gán một khoản phí khấu hao cho mỗi thao tác. Phần phí chưa dùng được giữ lại dưới dạng tín dụng để thanh toán cho công việc tương lai.

Với mô hình mỗi push/pop tốn một đơn vị:

- Mỗi enqueue thu 3 đơn vị: dùng 1 đơn vị trả cho push vào in và giữ lại 2 đơn vị trên phần tử.
- Mỗi dequeue thu 1 đơn vị: dùng 1 đơn vị trả cho pop khỏi out.

Hai tín dụng lưu trên mỗi phần tử trong in sẽ thanh toán cho một lần pop phần tử khỏi in và một lần push phần tử vào out. Khi chuyển phần tử, ta dùng hết hai tín dụng đã dành cho nó. Sau đó, phần tử nằm trong out và chờ một lần dequeue; khoản phí của thao tác dequeue trả cho pop cuối cùng.

Không có thời điểm nào cần tiêu nhiều tín dụng hơn số đã tích lũy:

- Phần tử trong in luôn mang đủ hai tín dụng để được chuyển.
- Phần tử trong out đã được chuyển và không cần chuyển lần nữa.
- Phần tử được lấy khỏi out bằng khoản phí của chính dequeue.

Vì vậy, tổng phí khấu hao của chuỗi thao tác không nhỏ hơn tổng chi phí thực tế. Enqueue có phí khấu hao 3, dequeue có phí khấu hao 1, đều là hằng số.

Nếu có peek:

- Peek khi out không rỗng chỉ đọc top, tốn hằng số.
- Peek khi out rỗng có thể kích hoạt chuyển; hai tín dụng trên mỗi phần tử trong in trả cho hai thao tác pop/push của lần chuyển.
- Peek không loại bỏ phần tử, nên không cần trả chi phí pop cuối cùng.

Do đó peek cũng có chi phí khấu hao \(O(1)\).

## 9. Phương pháp thế năng

Phương pháp thế năng gán cho trạng thái cấu trúc dữ liệu một giá trị không âm, gọi là thế năng. Thế năng biểu diễn lượng công việc tương lai đã được tích lũy hoặc đã được thanh toán trước.

Gọi:

- \(c_i\) là chi phí thực tế của thao tác thứ i.
- \(\Phi_i\) là thế năng sau thao tác thứ i.
- \(\Phi_0\) là thế năng ban đầu.

Chi phí khấu hao của thao tác i được định nghĩa:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

Nếu thao tác làm tăng thế năng, chi phí khấu hao cao hơn chi phí thực tế vì ta đang dành tín dụng cho tương lai. Nếu thao tác làm giảm thế năng, chi phí khấu hao thấp hơn chi phí thực tế vì thao tác đang dùng phần tín dụng đã tích lũy.

### Chọn hàm thế năng

Với queue hai stack, công việc chuyển trong tương lai tỷ lệ với số phần tử đang nằm trong in. Mỗi phần tử ở in sẽ cần một pop khỏi in và một push vào out, tổng cộng hai thao tác stack. Vì vậy, chọn:

\[
\boxed{\Phi=2|in|}
\]

Trong đó \(|in|\) là số phần tử hiện có trong ngăn xếp nhận.

Hàm thế năng luôn không âm và bằng 0 ở trạng thái ban đầu. Mỗi phần tử đang nằm trong in đóng góp hai đơn vị thế năng, đủ trả cho hai thao tác khi nó được chuyển.

### Trường hợp 1: enqueue

Enqueue thực hiện một push vào in:

- Chi phí thực tế: \(c=1\).
- Số phần tử trong in tăng một, nên \(\Delta\Phi=+2\).

Chi phí khấu hao:

\[
\hat c_{\mathrm{enqueue}}=1+2=3
\]

Mỗi enqueue có chi phí khấu hao hằng số.

### Trường hợp 2: dequeue khi out không rỗng

Thao tác chỉ pop một phần tử khỏi out. Số phần tử trong in không đổi:

- Chi phí thực tế: \(c=1\).
- Thay đổi thế năng: \(\Delta\Phi=0\).

Do đó:

\[
\hat c_{\mathrm{dequeue}}=1
\]

### Trường hợp 3: dequeue khi out rỗng và in có k phần tử

Thuật toán chuyển k phần tử:

- k lần pop khỏi in.
- k lần push vào out.
- Một lần pop khỏi out để trả phần tử đầu hàng đợi.

Chi phí thực tế:

\[
c=2k+1
\]

Trước thao tác, thế năng là \(2k\). Sau khi chuyển hết và pop một phần tử, in rỗng nên thế năng bằng 0. Vì vậy:

\[
\Delta\Phi=0-2k=-2k
\]

Chi phí khấu hao:

\[
\hat c=(2k+1)-2k=1
\]

Mặc dù chi phí thực tế là \(O(k)\), chi phí khấu hao chỉ bằng một đơn vị trong mô hình này. Phần công việc chuyển đã được thanh toán dần qua các enqueue trước đó.

### Trường hợp 4: dequeue khi queue rỗng

Nếu cả in và out đều rỗng, thao tác chỉ kiểm tra và báo queue rỗng. Chi phí thực tế là \(O(1)\), thế năng không đổi, nên chi phí khấu hao cũng \(O(1)\).

### Peek

Nếu out không rỗng, peek đọc top với chi phí hằng số và không đổi thế năng. Nếu out rỗng và in có k phần tử, peek chuyển k phần tử bằng \(2k\) thao tác stack, rồi đọc top. Thế năng giảm \(2k\), bù đúng phần chi phí chuyển; chi phí khấu hao còn lại là hằng số.

Chính xác hơn, trong trường hợp chuyển k phần tử, chi phí thực tế là \(2k+1\) nếu tính cả lần đọc top; thay đổi thế năng là \(-2k\). Chi phí khấu hao là:

\[
\hat c_{\mathrm{peek}}=(2k+1)-2k=1
\]

### Bảng tổng hợp thế năng

| Thao tác | Chi phí thực tế c | Thay đổi thế năng \(\Delta\Phi\) | Chi phí khấu hao \(\hat c\) |
| --- | ---: | ---: | ---: |
| enqueue | 1 | +2 | 3 |
| dequeue, out không rỗng | 1 | 0 | 1 |
| dequeue, chuyển k phần tử | \(2k+1\) | \(-2k\) | 1 |
| peek, out không rỗng | 1 | 0 | 1 |
| peek, chuyển k phần tử | \(2k+1\) | \(-2k\) | 1 |
| dequeue/peek khi queue rỗng | \(O(1)\) | 0 | \(O(1)\) |

### Tổng chi phí khấu hao

Với m thao tác, tổng chi phí khấu hao là:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0
\]

Sắp xếp lại:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Vì \(\Phi_0=0\) và \(\Phi_m\geq0\):

\[
\sum_{i=1}^{m}c_i
\leq \sum_{i=1}^{m}\hat c_i
=O(m)
\]

Vậy tổng chi phí thực tế của m thao tác là \(O(m)\), và chi phí khấu hao mỗi thao tác là \(O(1)\).

## 10. Bảng chi phí tệ nhất và chi phí khấu hao

Trong mô hình push/pop có chi phí đơn vị và bỏ qua cấp phát bên dưới:

| Thao tác | Chi phí tệ nhất của một lần | Chi phí khấu hao |
| --- | --- | --- |
| enqueue(x) | \(O(1)\) | \(O(1)\) |
| dequeue() | \(O(n)\) nếu phải chuyển n phần tử | \(O(1)\) |
| peek() | \(O(n)\) nếu phải chuyển n phần tử | \(O(1)\) |
| is_empty() | \(O(1)\) | \(O(1)\) |

Chi phí khấu hao là giới hạn trên cho tổng chi phí của mọi chuỗi thao tác hợp lệ, chia theo số thao tác. Nó không khẳng định từng lần dequeue đều chạy trong thời gian hằng số. Một lần dequeue vẫn có thể chậm khi phải chuyển nhiều phần tử.

### Khấu hao không phải trung bình xác suất

Hai khái niệm này khác nhau:

- **Phân tích khấu hao:** giới hạn tổng chi phí của một chuỗi thao tác. Bảo đảm đúng với mọi chuỗi thao tác hợp lệ, kể cả chuỗi do đối thủ chọn, không cần giả định xác suất.
- **Phân tích trung bình hoặc kỳ vọng:** lấy trung bình theo một phân bố xác suất trên đầu vào hoặc thao tác. Kết quả phụ thuộc mô hình xác suất đó.

Queue hai stack có chi phí khấu hao \(O(1)\) vì mỗi phần tử chỉ được chuyển tối đa một lần. Không cần giả định người dùng gọi enqueue và dequeue theo phân bố ngẫu nhiên.

### Một chuỗi có thao tác đắt

Nếu enqueue n phần tử rồi gọi dequeue một lần, lần dequeue đó phải chuyển n phần tử và tốn \(\Theta(n)\). Chi phí của chuỗi gồm n lần enqueue và một lần dequeue:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n)
\]

Số thao tác queue là \(n+1\), nên chi phí khấu hao vẫn \(O(1)\) mỗi thao tác. Phân tích khấu hao không loại bỏ đỉnh độ trễ của một thao tác; nó mô tả tổng công việc qua chuỗi.

## 11. Vì sao mỗi phần tử chỉ được chuyển tối đa một lần?

Tính chất cốt lõi của cấu trúc nằm ở quy tắc chỉ chuyển khi out rỗng:

1. Khi một phần tử được enqueue, nó vào in.
2. Khi out còn phần tử, không có thao tác nào chuyển in sang out.
3. Khi out rỗng, mọi phần tử đang chờ trong in được chuyển sang out.
4. Sau khi chuyển, các phần tử đó chỉ bị pop khỏi out; không có thao tác đưa chúng trở lại in.

Vì vậy, một phần tử có trạng thái lưu trữ theo chiều:

~~~text
chưa tồn tại
     |
     v
    in
     |
     | chuyển đúng một lần khi out rỗng
     v
    out
     |
     | dequeue loại bỏ
     v
  đã lấy ra
~~~

Không có cạnh nào trong luồng trạng thái đi từ out trở lại in. Đây là lý do số lần di chuyển của từng phần tử bị chặn bởi hằng số.

Nếu cài đặt sai bằng cách chuyển in sang out mỗi lần dequeue, các phần tử có thể bị đảo qua lại nhiều lần. Khi đó lập luận “mỗi phần tử chỉ chuyển một lần” không còn đúng và tổng chi phí có thể tăng lên.

### Chuyển khi out rỗng là điều kiện cần

Giả sử out đang chứa A, B theo thứ tự lấy ra, còn in chứa C, D mới được thêm. Nếu chuyển in sang out ngay lúc này, C và D sẽ nằm trên A và B, khiến dequeue lấy D hoặc C trước A. Điều đó vi phạm FIFO.

Chờ đến khi out rỗng bảo đảm mọi phần tử cũ trong out được lấy hết trước khi phần tử mới từ in được chuyển sang.

## 12. Bộ nhớ và cách cài đặt hai stack bên dưới

Gọi n là số phần tử hiện đang có trong queue. Mỗi phần tử nằm trong đúng một trong hai stack:

\[
|in|+|out|=n
\]

Hai stack không tạo bản sao logic của phần tử khi chuyển. Phần tử được pop khỏi in rồi push vào out. Vì vậy, số ô lưu dữ liệu đang hoạt động là \(O(n)\), cộng metadata của hai stack.

### Cài stack bằng danh sách liên kết

Nếu mỗi stack dùng danh sách liên kết, push và pop ở đầu danh sách thường tốn \(O(1)\) thao tác con trỏ. Cài đặt không cần dời các phần tử khác khi stack tăng hoặc giảm.

Chi phí thực tế còn có cấp phát và giải phóng từng nút. Bộ cấp phát có thể có chi phí không hằng trong một mô hình chi tiết hơn, nhưng trong mô hình cấu trúc dữ liệu cơ bản, ta thường xem push/pop là \(O(1)\).

### Cài stack bằng mảng động

Nếu mỗi stack dùng mảng động, push thường \(O(1)\) khấu hao và có thể \(O(n)\) trong lần resize. Pop thường \(O(1)\), trừ khi thư viện co mảng theo chính sách riêng.

Queue hai stack vẫn chỉ thực hiện \(O(m)\) thao tác push/pop của hai stack trong m thao tác queue. Nếu mỗi stack dùng mảng động tăng capacity theo cấp số nhân và không co liên tục, tổng chi phí resize của mỗi mảng qua chuỗi push cũng tuyến tính theo số lần push. Vì tổng số push vào cả hai stack là \(O(m)\), chi phí bổ sung khấu hao vẫn \(O(m)\).

Nếu triển khai tự co mảng, cần dùng ngưỡng tăng và giảm có khoảng cách đủ lớn để tránh resize liên tục khi kích thước dao động. Đây là một lớp phân tích khấu hao riêng của stack nền.

### Bộ nhớ đỉnh khi chuyển

Trong lúc chuyển, in giảm dần và out tăng dần. Tổng số phần tử logic vẫn không vượt quá n. Với hai mảng động, dung lượng đã cấp phát có thể lớn hơn số phần tử đang dùng và hai vùng nhớ có thể cùng tồn tại. Bộ nhớ vẫn \(O(n)\) nếu capacity của mỗi stack được quản lý tỷ lệ với số phần tử hoặc có giới hạn tăng hợp lý.

## 13. Mô hình chi phí và giả định của chứng minh

Chứng minh \(\Phi=2|in|\) dùng mô hình trong đó mỗi push và pop có chi phí đơn vị. Cần nêu rõ mô hình vì một chương trình thực tế còn có thể chịu chi phí:

- Kiểm tra rỗng, gọi hàm và quản lý ngoại lệ.
- Cấp phát hoặc giải phóng bộ nhớ.
- Sao chép đối tượng nếu phần tử không phải kiểu dữ liệu nhỏ.
- Resize vùng chứa của stack.
- Cache miss khi hai stack dùng các vùng nhớ khác nhau.

Nếu mỗi lần chuyển một phần tử thực chất phải sao chép một đối tượng có kích thước s byte, chi phí chuyển là \(O(s)\) cho phần tử đó. Khi đó tổng chi phí chuyển qua toàn bộ chuỗi là \(O(Ns)\), không phải \(O(N)\) theo byte. Nếu đối tượng được chuyển bằng tham chiếu hoặc con trỏ, chi phí di chuyển cấu trúc có thể là hằng số nhưng cần quản lý quyền sở hữu và vòng đời đối tượng.

Phân tích khấu hao không yêu cầu thời gian CPU của mọi lần push/pop bằng nhau tuyệt đối. Nó yêu cầu một mô hình chi phí nhất quán; nếu một thao tác nền có chi phí phụ, ta phải cộng hoặc phân tích lớp chi phí đó riêng.

## 14. Khi nào queue hai stack hữu ích?

Queue hai stack hữu ích khi:

- Ta có sẵn stack nhưng không có queue trong môi trường lập trình.
- Muốn cài queue bằng các thao tác push/pop đơn giản.
- Cần chứng minh hoặc thực hành phân tích khấu hao trên một cấu trúc dễ hiểu.
- Chấp nhận một số dequeue hoặc peek có độ trễ tuyến tính, miễn tổng chi phí qua chuỗi là tuyến tính.

Ví dụ, bộ xử lý sự kiện có thể nhận nhiều yêu cầu liên tiếp rồi xử lý chúng theo FIFO. Các yêu cầu mới được push vào in. Khi cần lấy yêu cầu tiếp theo và out rỗng, hệ thống chuyển một lô sang out rồi xử lý tuần tự.

Nếu yêu cầu độ trễ tệ nhất nghiêm ngặt cho từng dequeue, queue hai stack không bảo đảm \(O(1)\) tệ nhất vì lần chuyển có thể tốn \(O(n)\). Khi đó có thể cân nhắc queue vòng, deque hoặc một cấu trúc queue có bảo đảm phù hợp hơn.

## 15. Đo thực nghiệm và diễn giải độ trễ

Phân tích khấu hao nói về tổng chi phí, nên benchmark chỉ đo một lần dequeue có thể tạo kết luận sai. Nếu lần đo đúng lúc out rỗng và in có nhiều phần tử, kết quả sẽ phản ánh lần chuyển lớn chứ không phản ánh chi phí trung bình của cả chuỗi.

### Chuỗi benchmark nên có

1. Enqueue n phần tử rồi dequeue hết n phần tử.
2. Xen kẽ enqueue và dequeue để tạo nhiều đợt chuyển nhỏ.
3. Enqueue nhiều phần tử, gọi peek nhiều lần rồi dequeue.
4. Enqueue nhiều phần tử nhưng kết thúc khi một phần tử vẫn còn trong in.
5. Lặp chuỗi thao tác nhiều lần với kích thước tăng dần.

### Những gì nên ghi nhận

- Tổng thời gian của toàn chuỗi và số thao tác queue.
- Thời gian dài nhất của một dequeue hoặc peek.
- Số phần tử được chuyển từ in sang out.
- Tổng số push và pop trên mỗi stack.
- Dung lượng đã cấp phát của hai stack và bộ nhớ đỉnh.
- Số lần resize nếu stack nền dùng mảng động.
- Kích thước phần tử và việc chuyển giá trị hay chuyển tham chiếu.

Khi n tăng gấp đôi, tổng số push/pop của chuỗi enqueue rồi dequeue hết cũng tăng tuyến tính theo n. Nhưng thời gian của lần dequeue đầu tiên có thể tăng gấp đôi vì lần đó chuyển toàn bộ n phần tử. Đây không phải mâu thuẫn; hai phép đo trả lời hai câu hỏi khác nhau.

## 16. Những lỗi thường gặp

- **Kết luận dequeue luôn \(O(1)\):** một lần dequeue có thể chuyển k phần tử và tốn \(O(k)\).
- **Kết luận dequeue luôn \(O(n)\):** nhiều lần dequeue chỉ pop một phần tử; chuyển chỉ xảy ra khi out rỗng.
- **Nhầm khấu hao với trung bình xác suất:** bảo đảm khấu hao đúng cho mọi chuỗi thao tác, không cần giả định ngẫu nhiên.
- **Chuyển in sang out ở mọi lần dequeue:** điều này vừa lãng phí vừa có thể đảo sai thứ tự nếu out còn phần tử.
- **Chuyển khi out chưa rỗng:** phần tử mới có thể vượt lên trước phần tử cũ, phá vỡ FIFO.
- **Quên tính hai thao tác cho mỗi phần tử được chuyển:** mỗi lần chuyển gồm một pop khỏi in và một push vào out.
- **Dùng thế năng \(|in|\) mà không kiểm tra hệ số:** một phần tử chuyển cần hai thao tác stack; \(\Phi=2|in|\) mới cung cấp đủ phần thế năng giảm để trả chi phí chuyển.
- **Cho rằng thế năng có thể âm:** để suy ra tổng chi phí thực tế không vượt tổng chi phí khấu hao, cần hàm thế năng không âm và thế năng ban đầu được xác định.
- **Bỏ qua stack nền:** nếu stack dùng mảng động, chi phí resize cần được phân tích thêm.
- **Benchmark một thao tác riêng lẻ:** đo một lần dequeue không phản ánh chi phí khấu hao của chuỗi.
- **Bỏ qua peek:** peek cũng có thể kích hoạt chuyển khi out rỗng, nhưng không loại bỏ phần tử.

## 17. Quy trình phân tích một cấu trúc dữ liệu khấu hao

Có thể áp dụng quy trình sau cho queue hai stack và nhiều cấu trúc khác:

1. Xác định chính xác các thao tác công khai và trạng thái cấu trúc dữ liệu.
2. Chọn mô hình chi phí, chẳng hạn mỗi push/pop là một đơn vị.
3. Tìm thao tác có thể gây chi phí lớn trong một lần và xác định điều kiện kích hoạt.
4. Theo dõi vòng đời của từng phần tử để tìm giới hạn số lần di chuyển hoặc thay đổi.
5. Dùng phương pháp tổng hợp để chặn tổng chi phí của m thao tác.
6. Nếu cần, thiết kế hàm thế năng biểu diễn lượng công việc đã được trả trước.
7. Tính chi phí khấu hao cho từng loại thao tác và chứng minh thế năng luôn không âm.
8. Phân biệt cận khấu hao với cận tệ nhất và cận kỳ vọng.
9. Tính bộ nhớ và chi phí của cấu trúc dữ liệu nền.
10. Đo cả tổng thời gian chuỗi lẫn độ trễ của thao tác riêng lẻ trên workload đại diện.

## Kết luận

Queue bằng hai stack thực hiện FIFO bằng cách push phần tử mới vào in và chỉ chuyển toàn bộ in sang out khi out rỗng. Việc đảo thứ tự một lần khiến phần tử cũ nhất nằm trên đỉnh out; bất biến biểu diễn chứng minh enqueue thêm ở cuối và dequeue lấy ở đầu.

Một lần dequeue có thể tốn \(O(n)\) khi phải chuyển n phần tử. Tuy nhiên, mỗi phần tử chỉ được push vào in một lần, chuyển qua out tối đa một lần và pop khỏi out tối đa một lần. Phương pháp tổng hợp vì thế cho tổng chi phí \(O(m)\) trên m thao tác.

Với hàm thế năng \(\Phi=2|in|\), enqueue có chi phí khấu hao 3; dequeue có chi phí khấu hao 1, kể cả khi thao tác đó chuyển nhiều phần tử. Do đó queue hai stack có chi phí khấu hao \(O(1)\) cho enqueue, dequeue và peek trong mô hình stack push/pop đơn vị. Bảo đảm này áp dụng cho mọi chuỗi thao tác hợp lệ, nhưng không loại bỏ độ trễ tuyến tính của một lần chuyển riêng lẻ.
