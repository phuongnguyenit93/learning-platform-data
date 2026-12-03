# Hàng đợi bằng hai ngăn xếp và số lần di chuyển mỗi phần tử

Một hàng đợi (queue) tuân theo nguyên tắc FIFO: phần tử được đưa vào trước sẽ được lấy ra trước. Ngăn xếp (stack) lại tuân theo LIFO: phần tử được đưa vào sau sẽ được lấy ra trước. Dù hai cấu trúc có thứ tự phục vụ khác nhau, ta vẫn có thể xây dựng một hàng đợi chỉ bằng hai ngăn xếp.

Ý tưởng là dùng một ngăn xếp để nhận phần tử mới và một ngăn xếp để lấy phần tử ra. Khi ngăn xếp lấy ra rỗng, chuyển toàn bộ phần tử từ ngăn xếp nhận sang ngăn xếp lấy ra. Việc đảo thứ tự trong lần chuyển này khiến phần tử cũ nhất nằm trên đỉnh ngăn xếp lấy ra.

Một lần chuyển có thể tốn thời gian tuyến tính theo số phần tử đang chờ. Tuy nhiên, mỗi phần tử chỉ cần chuyển từ ngăn xếp nhận sang ngăn xếp lấy ra tối đa một lần trong toàn bộ vòng đời của nó. Nhờ đó, tổng chi phí của một chuỗi thao tác là tuyến tính theo số thao tác, và chi phí khấu hao của mỗi thao tác là \(O(1)\).

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, kết nối phân tích khấu hao với cấu trúc dữ liệu và cách đếm số lần một phần tử được di chuyển.

## 1. Ôn lại FIFO và LIFO

Hàng đợi phục vụ phần tử theo thứ tự đến trước:

- **enqueue(x):** đưa phần tử \(x\) vào cuối hàng đợi.
- **dequeue():** lấy phần tử ở đầu hàng đợi.
- **front():** xem phần tử đầu mà không loại bỏ nó.
- **is_empty():** kiểm tra hàng đợi có phần tử hay không.

Ngăn xếp chỉ cho phép thêm và lấy phần tử ở đỉnh:

- **push(x):** đặt \(x\) lên đỉnh.
- **pop():** lấy phần tử ở đỉnh.
- **top():** xem phần tử ở đỉnh.

Nếu thêm A, rồi B, rồi C vào một stack, thứ tự lấy ra là C, B, A. Nếu thêm A, rồi B, rồi C vào một queue, thứ tự lấy ra là A, B, C.

Hai ngăn xếp có thể đảo thứ tự hai lần để mô phỏng FIFO. Ngăn xếp thứ nhất nhận phần tử theo thứ tự đến; ngăn xếp thứ hai giữ thứ tự đảo để phần tử đến sớm nhất nằm trên đỉnh.

## 2. Cấu trúc hàng đợi bằng hai ngăn xếp

Dùng hai ngăn xếp:

- **in_stack:** nhận mọi phần tử mới được enqueue.
- **out_stack:** cung cấp phần tử cho dequeue.

Quy tắc:

**Enqueue(x)**

Đưa \(x\) lên đỉnh in_stack. Không cần thay đổi out_stack.

**Dequeue()**

1. Nếu out_stack không rỗng, lấy phần tử trên đỉnh out_stack.
2. Nếu out_stack rỗng, chuyển lần lượt tất cả phần tử từ in_stack sang out_stack.
3. Nếu cả hai ngăn xếp đều rỗng, hàng đợi đang rỗng và thao tác phải báo lỗi hoặc trả về trạng thái rỗng theo giao diện đã chọn.
4. Sau khi chuyển xong, lấy phần tử trên đỉnh out_stack.

Điểm quan trọng là chỉ chuyển khi out_stack rỗng. Nếu out_stack vẫn còn phần tử, chúng đến trước những phần tử mới hơn đang chờ trong in_stack, nên phải lấy hết chúng trước.

## 3. Vì sao hai ngăn xếp giữ đúng thứ tự FIFO?

Giả sử enqueue lần lượt A, B, C.

Sau ba thao tác, in_stack có thứ tự từ đáy lên đỉnh:

~~~text
in_stack:
đỉnh -> C
       B
đáy -> A
~~~

Khi out_stack rỗng, chuyển từng phần tử bằng cách pop khỏi in_stack rồi push vào out_stack:

~~~text
Lần chuyển 1: lấy C, đặt C vào out_stack
Lần chuyển 2: lấy B, đặt B lên C
Lần chuyển 3: lấy A, đặt A lên B

out_stack:
đỉnh -> A
       B
đáy -> C
~~~

Phần tử A đến đầu tiên hiện ở đỉnh out_stack, vì vậy dequeue lấy A trước, rồi B, rồi C. Thao tác chuyển đã đảo thứ tự của stack một lần; thao tác pop ở stack thứ hai phục vụ phần tử theo thứ tự FIFO.

### Khi có enqueue xen giữa các lần dequeue

Giả sử đã chuyển A, B, C sang out_stack và dequeue lấy A. Lúc này out_stack vẫn chứa B, C. Nếu enqueue D, D được đặt vào in_stack.

Hai ngăn xếp lúc này biểu diễn:

- out_stack phục vụ B rồi C.
- in_stack giữ D để phục vụ sau C.

Chỉ sau khi out_stack rỗng, thuật toán mới chuyển D sang đó. Như vậy D không thể vượt lên trước B hoặc C.

## 4. Mã giả và cài đặt Python

Mã giả:

~~~text
enqueue(x):
    push x vào in_stack

dequeue():
    nếu out_stack rỗng:
        trong khi in_stack không rỗng:
            x = pop(in_stack)
            push(x, out_stack)

    nếu out_stack rỗng:
        báo hàng đợi rỗng

    trả về pop(out_stack)
~~~

Một cài đặt Python đơn giản:

~~~python
class QueueWithTwoStacks:
    def __init__(self):
        self.in_stack = []
        self.out_stack = []

    def enqueue(self, value):
        self.in_stack.append(value)

    def dequeue(self):
        if not self.out_stack:
            while self.in_stack:
                self.out_stack.append(self.in_stack.pop())

        if not self.out_stack:
            raise IndexError("dequeue from empty queue")

        return self.out_stack.pop()

    def is_empty(self):
        return not self.in_stack and not self.out_stack
~~~

Ví dụ sử dụng:

~~~python
queue = QueueWithTwoStacks()
queue.enqueue("A")
queue.enqueue("B")
queue.enqueue("C")

print(queue.dequeue())  # A
queue.enqueue("D")
print(queue.dequeue())  # B
print(queue.dequeue())  # C
print(queue.dequeue())  # D
~~~

Cài đặt chỉ chuyển phần tử khi out_stack rỗng. Vì thế các phần tử mới trong in_stack không làm thay đổi thứ tự phục vụ của các phần tử cũ đang nằm trong out_stack.

Trong mô hình phân tích cấu trúc dữ liệu, giả sử mỗi thao tác push và pop trên stack có chi phí \(O(1)\). Nếu stack được cài bằng mảng động, thao tác thêm có thể có lần mở rộng tốn \(O(n)\), nhưng chi phí thêm cuối mảng thường là \(O(1)\) khấu hao. Có thể cộng phần phân tích khấu hao đó vào phân tích tổng thể của hàng đợi.

## 5. Phân tích chi phí của từng thao tác riêng lẻ

Gọi \(n\) là tổng số phần tử hiện có trong hàng đợi.

**Enqueue**

Mỗi lần enqueue chỉ push một phần tử vào in_stack:

\[
T_{\mathrm{enqueue}}(n)=O(1)
\]

**Dequeue khi out_stack không rỗng**

Chỉ cần pop một phần tử:

\[
T_{\mathrm{dequeue}}(n)=O(1)
\]

**Dequeue khi out_stack rỗng**

Giả sử in_stack đang chứa \(k\) phần tử. Thuật toán thực hiện:

- \(k\) lần pop từ in_stack.
- \(k\) lần push vào out_stack.
- Một lần pop để trả phần tử đầu hàng đợi.

Số thao tác stack là \(2k+1\), do đó:

\[
T_{\mathrm{dequeue}}(n)=\Theta(k)=O(n)
\]

Đây là trường hợp xấu nhất của một lần dequeue riêng lẻ.

| Thao tác | Điều kiện | Chi phí thực tế |
|---|---|---:|
| Enqueue | Mọi trạng thái | \(O(1)\) |
| Dequeue | out_stack không rỗng | \(O(1)\) |
| Dequeue | out_stack rỗng, in_stack có \(k\) phần tử | \(O(k)\) |
| Dequeue | Cả hai stack rỗng | \(O(1)\) để báo rỗng |

Nếu chỉ nhìn một thao tác dequeue, có thể kết luận thao tác đó đôi khi tốn tuyến tính. Phân tích khấu hao cần xét cả chuỗi enqueue và dequeue, vì chi phí chuyển phần tử không lặp lại vô hạn.

## 6. Mỗi phần tử được di chuyển tối đa một lần

Đây là quan sát then chốt.

Một phần tử được enqueue sẽ:

1. Được push đúng một lần vào in_stack.
2. Có thể được pop khỏi in_stack và push vào out_stack trong một lần chuyển.
3. Khi đến lượt dequeue, được pop khỏi out_stack.

Sau khi rời in_stack, phần tử không bao giờ quay lại in_stack. Thuật toán không chuyển phần tử ngược từ out_stack về in_stack.

Vì vậy, mỗi phần tử:

- Được push vào in_stack tối đa một lần.
- Được chuyển giữa hai stack tối đa một lần.
- Được push vào out_stack tối đa một lần.
- Được dequeue và pop khỏi out_stack tối đa một lần.

Nếu phần tử vẫn còn trong hàng đợi khi chuỗi thao tác kết thúc, nó có thể chưa từng được chuyển sang out_stack hoặc đã nằm ở đó chờ dequeue. Dù ở trạng thái nào, nó vẫn không bị chuyển qua lại nhiều lần.

### Đếm tổng số thao tác stack

Gọi:

- \(m\): số lần enqueue.
- \(q\): số lần gọi dequeue.
- \(d\): số lần dequeue thành công.
- \(t\): số phần tử đã được chuyển từ in_stack sang out_stack.

Ta có \(t\leq m\), vì mỗi phần tử được enqueue chỉ có thể chuyển một lần.

Tổng số thao tác stack:

- Push vào in_stack: \(m\).
- Pop khỏi in_stack để chuyển: \(t\).
- Push vào out_stack khi chuyển: \(t\).
- Pop khỏi out_stack để dequeue: \(d\).

Do đó:

\[
C_{\mathrm{total}}=m+2t+d
\]

Vì \(t\leq m\) và \(d\leq m\) đối với các dequeue thành công:

\[
C_{\mathrm{total}}\leq 3m+d=O(m+q)
\]

Các lần dequeue trên hàng đợi rỗng chỉ tốn chi phí hằng số để kiểm tra và báo lỗi. Nếu tính cả \(q\) lần gọi dequeue, kể cả gọi thất bại, tổng thời gian vẫn là \(O(m+q)\).

Nếu có \(s=m+q\) thao tác trong chuỗi, tổng chi phí là \(O(s)\), nên chi phí khấu hao trên mỗi thao tác là \(O(1)\).

## 7. Phân tích khấu hao bằng phương pháp tổng hợp

Phương pháp tổng hợp (aggregate method) tính tổng chi phí của cả chuỗi thao tác rồi chia cho số thao tác.

Giả sử có \(s\) thao tác enqueue/dequeue. Mỗi phần tử được enqueue nhiều nhất một lần và chỉ chuyển giữa hai stack tối đa một lần. Do đó, mỗi phần tử gây ra một số hữu hạn, bị chặn bởi hằng số, thao tác stack.

Với \(m\) lần enqueue và \(q\) lần gọi dequeue:

- Enqueue tạo ra \(m\) lần push vào stack nhận.
- Mỗi phần tử được chuyển tối đa một lần, tạo nhiều nhất hai thao tác stack.
- Mỗi dequeue thành công tạo một lần pop khỏi stack phục vụ.
- Mỗi dequeue thất bại chỉ cần kiểm tra rỗng và báo trạng thái.

Suy ra tổng chi phí bị chặn bởi một biểu thức tuyến tính theo \(m+q\):

\[
T(m,q)=O(m+q)
\]

Với \(s=m+q\):

\[
\frac{T(m,q)}{s}=O(1)
\]

Vậy chi phí khấu hao của mỗi thao tác là \(O(1)\).

Phương pháp này không khẳng định mỗi dequeue riêng lẻ đều có chi phí \(O(1)\). Nó chứng minh tổng chi phí của chuỗi thao tác có cận tuyến tính.

## 8. Phân tích bằng phương pháp kế toán

Phương pháp kế toán (accounting method) gán một khoản phí khấu hao cho mỗi thao tác. Khoản phí có thể lớn hơn chi phí thực tế hiện tại; phần dư được lưu thành tín dụng để trả cho thao tác tốn kém về sau.

Chọn quy tắc thu phí:

- Mỗi enqueue bị tính 3 đơn vị.
- Mỗi dequeue bị tính 1 đơn vị.

Với một enqueue:

- Dùng 1 đơn vị trả cho push vào in_stack.
- Giữ lại 2 đơn vị tín dụng gắn với phần tử vừa thêm.

Khi một phần tử được chuyển:

- Dùng 1 tín dụng trả cho pop khỏi in_stack.
- Dùng 1 tín dụng trả cho push vào out_stack.

Khi phần tử được dequeue, phí 1 đơn vị của thao tác dequeue trả cho pop khỏi out_stack.

Mỗi phần tử chỉ chuyển tối đa một lần nên hai tín dụng đã tích lũy đủ trả cho hai thao tác chuyển. Nếu phần tử chưa được chuyển khi chuỗi kết thúc, tín dụng của nó vẫn còn và không tạo ra khoản thiếu hụt.

Vì mỗi thao tác enqueue được thu 3 đơn vị và mỗi dequeue được thu 1 đơn vị, tổng phí khấu hao của chuỗi là:

\[
\widehat{T}\leq 3m+q
\]

Với \(m+q=s\), ta có \(\widehat{T}=O(s)\), tức chi phí khấu hao \(O(1)\) mỗi thao tác.

Cách nhìn kế toán cho thấy vì sao enqueue cần trả trước một phần chi phí: nó tạo ra phần tử có thể phải được chuyển trong tương lai. Hai tín dụng được lưu trên phần tử sẽ thanh toán việc pop khỏi stack nhận và push vào stack phục vụ.

## 9. Phân tích bằng phương pháp thế năng

Phương pháp thế năng (potential method) biểu diễn phần công việc đã được thanh toán trước bằng một hàm thế năng không âm của trạng thái cấu trúc dữ liệu.

Đặt:

\[
\Phi=2|in\_stack|
\]

Trong đó \(|in\_stack|\) là số phần tử hiện có trong stack nhận. Hệ số 2 tương ứng với hai thao tác stack cần thiết để chuyển mỗi phần tử: một pop khỏi in_stack và một push vào out_stack.

Chi phí khấu hao của thao tác thứ \(i\):

\[
\widehat{c_i}=c_i+\Phi_i-\Phi_{i-1}
\]

Trong đó:

- \(c_i\): chi phí thực tế của thao tác.
- \(\Phi_{i-1}\): thế năng trước thao tác.
- \(\Phi_i\): thế năng sau thao tác.

### Enqueue

Enqueue thực hiện một push vào in_stack:

\[
c_i=1
\]

Số phần tử trong in_stack tăng một, nên thế năng tăng 2:

\[
\Delta\Phi=2
\]

Do đó:

\[
\widehat{c_i}=1+2=3
\]

### Dequeue khi out_stack không rỗng

Thao tác chỉ pop một phần tử khỏi out_stack. Số phần tử trong in_stack không đổi:

\[
c_i=1,\qquad\Delta\Phi=0
\]

Suy ra:

\[
\widehat{c_i}=1
\]

### Dequeue khi out_stack rỗng

Giả sử in_stack có \(k>0\) phần tử. Chuyển toàn bộ phần tử tạo ra \(k\) pop và \(k\) push, sau đó dequeue thêm một pop:

\[
c_i=2k+1
\]

Trước thao tác, thế năng là \(2k\). Sau khi chuyển, in_stack rỗng, nên thế năng bằng 0:

\[
\Delta\Phi=0-2k=-2k
\]

Vì vậy:

\[
\widehat{c_i}
=(2k+1)-2k
=1
\]

Một thao tác dequeue có chi phí thực tế lớn vẫn có chi phí khấu hao bằng hằng số, vì nó tiêu thụ phần thế năng đã tích lũy qua các enqueue trước đó.

### Bảng tổng hợp

| Thao tác | Chi phí thực tế | Thay đổi thế năng | Chi phí khấu hao |
|---|---:|---:|---:|
| Enqueue | 1 | +2 | 3 |
| Dequeue, out_stack không rỗng | 1 | 0 | 1 |
| Dequeue, chuyển \(k\) phần tử rồi pop | \(2k+1\) | \(-2k\) | 1 |
| Dequeue trên queue rỗng | \(O(1)\) | 0 | \(O(1)\) |

Thế năng luôn không âm và ban đầu bằng 0. Với mọi chuỗi \(s\) thao tác:

\[
\sum_{i=1}^{s}c_i
=
\sum_{i=1}^{s}\widehat{c_i}
+\Phi_0-\Phi_s
\leq
\sum_{i=1}^{s}\widehat{c_i}
\]

Do mỗi thao tác có chi phí khấu hao bị chặn bởi hằng số, tổng chi phí thực tế của chuỗi là \(O(s)\).

## 10. Ví dụ đếm số lần di chuyển

Thực hiện chuỗi:

~~~text
enqueue(A)
enqueue(B)
enqueue(C)
dequeue()
enqueue(D)
dequeue()
dequeue()
dequeue()
~~~

Diễn biến:

| Bước | Thao tác | in_stack (đáy → đỉnh) | out_stack (đáy → đỉnh) | Kết quả |
|---:|---|---|---|---|
| 1 | enqueue(A) | A | rỗng | |
| 2 | enqueue(B) | A, B | rỗng | |
| 3 | enqueue(C) | A, B, C | rỗng | |
| 4 | dequeue() | rỗng | C, B | A |
| 5 | enqueue(D) | D | C, B | |
| 6 | dequeue() | D | C | B |
| 7 | dequeue() | D | rỗng | C |
| 8 | dequeue() | rỗng | rỗng | D |

Ở bước 4, A, B, C được chuyển từ in_stack sang out_stack. Mỗi phần tử trong ba phần tử này được chuyển đúng một lần. D được enqueue sau đó và chỉ được chuyển khi out_stack rỗng ở bước 8.

Tổng số phần tử di chuyển giữa hai stack là 4: A, B, C, D mỗi phần tử một lần. Nếu có thêm nhiều dequeue khi out_stack còn phần tử, các phần tử đó chỉ được pop ra; không cần chuyển lại.

## 11. Vì sao chuyển nhiều lần sẽ phá hỏng cận khấu hao?

Điều kiện chỉ chuyển khi out_stack rỗng là thiết yếu.

Giả sử mỗi lần dequeue, thuật toán lại chuyển toàn bộ phần tử từ stack này sang stack kia, kể cả khi stack phục vụ vẫn còn phần tử. Khi đó cùng một phần tử có thể bị chuyển đi chuyển lại nhiều lần. Số lần di chuyển không còn bị chặn bởi số lần enqueue.

Ví dụ, nếu có \(n\) phần tử và mỗi lần dequeue lại chuyển toàn bộ phần tử đang chờ, một phần tử có thể tham gia vào nhiều lượt chuyển. Tổng chi phí có thể tăng lên bậc hai.

Quy tắc chuyển có điều kiện bảo đảm mỗi phần tử chỉ đi theo một chiều:

\[
in\_stack \longrightarrow out\_stack
\]

Không có cạnh ngược từ out_stack về in_stack. Đây là lý do cấu trúc đạt được cận tổng tuyến tính.

## 12. Độ phức tạp và giới hạn của bảo đảm khấu hao

Với \(s\) thao tác trong chuỗi:

- Enqueue: chi phí thực tế \(O(1)\) theo mô hình stack cơ bản.
- Dequeue thông thường: \(O(1)\).
- Dequeue kích hoạt chuyển: có thể \(O(n)\) cho một lần.
- Tổng chi phí của chuỗi: \(O(s)\).
- Chi phí khấu hao mỗi thao tác: \(O(1)\).
- Bộ nhớ: \(O(n)\) cho hai stack chứa các phần tử đang chờ.

Phân tích khấu hao là bảo đảm trên chuỗi thao tác. Nó không có nghĩa mọi thao tác riêng lẻ đều chạy trong thời gian hằng số. Một dequeue có thể phải chuyển hàng nghìn phần tử nếu out_stack rỗng và in_stack chứa nhiều phần tử.

Nếu ứng dụng có yêu cầu thời gian phản hồi xấu nhất nghiêm ngặt cho từng thao tác, hàng đợi hai stack có thể chưa đáp ứng yêu cầu đó. Cần cân nhắc cấu trúc dữ liệu hoặc kỹ thuật phân bổ công việc khác để giới hạn độ trễ của từng lần gọi.

## 13. Những giả định cần nêu khi phân tích

Kết luận khấu hao dựa trên một số giả định:

1. Mỗi phần tử được enqueue vào in_stack một lần.
2. Chỉ chuyển phần tử khi out_stack rỗng.
3. Chuyển một phần tử gồm đúng một pop ở stack nhận và một push ở stack phục vụ.
4. Phần tử đã sang out_stack không quay lại in_stack.
5. Mỗi phần tử được dequeue nhiều nhất một lần.
6. Push và pop trên stack được mô hình hóa với chi phí hằng số.

Nếu dùng mảng động để cài stack, việc mở rộng mảng cũng có chi phí khấu hao riêng. Nếu dùng phép sao chép phần tử có kích thước lớn, chi phí di chuyển dữ liệu cần được tính theo kích thước phần tử thay vì chỉ đếm số lần push/pop.

Nếu enqueue/dequeue được gọi đồng thời từ nhiều luồng, cần thêm cơ chế đồng bộ để bảo đảm trạng thái hai stack nhất quán. Phân tích trong bài giả định thao tác được thực hiện tuần tự.

## 14. Quy trình phân tích khấu hao cho hàng đợi hai stack

Khi gặp một cấu trúc có thao tác đắt chỉ xảy ra thỉnh thoảng, hãy làm theo các bước:

1. Mô tả trạng thái cấu trúc dữ liệu trước và sau mỗi loại thao tác.
2. Xác định thao tác nào có chi phí lớn và điều kiện kích hoạt nó.
3. Theo dõi từng phần tử: nó có thể được di chuyển bao nhiêu lần trong toàn bộ vòng đời?
4. Đếm tổng số thao tác nguyên thủy trên một chuỗi dài.
5. Chọn phương pháp aggregate, accounting hoặc potential để chứng minh cận.
6. Phân biệt chi phí khấu hao với chi phí xấu nhất của một thao tác riêng lẻ.
7. Nêu rõ giả định về cài đặt stack, cấp phát bộ nhớ và thứ tự thực hiện thao tác.

Với hàng đợi hai stack, việc theo dõi từng phần tử là chìa khóa: một phần tử được thêm một lần, chuyển nhiều nhất một lần và lấy ra một lần. Từ đó có thể suy ra tổng chi phí tuyến tính mà không cần dựa vào việc phân phối đều chi phí chuyển cho từng lần dequeue.

## 15. Những nhầm lẫn thường gặp

- **Cho rằng mọi dequeue đều \(O(1)\) theo worst case:** một lần dequeue có thể chuyển \(k\) phần tử và tốn \(O(k)\).
- **Cho rằng tổng thời gian là \(O(1)\):** tổng chi phí là \(O(s)\) với \(s\) thao tác; chỉ chi phí khấu hao mỗi thao tác là \(O(1)\).
- **Chuyển phần tử ở mọi lần dequeue:** điều đó có thể khiến một phần tử bị di chuyển nhiều lần.
- **Chuyển khi out_stack vẫn còn phần tử:** làm sai thứ tự FIFO vì phần tử mới có thể đứng trước phần tử cũ.
- **Đếm mỗi phần tử chỉ có một thao tác stack:** một phần tử có thể cần push vào stack nhận, pop khỏi stack nhận, push vào stack phục vụ và pop khỏi stack phục vụ.
- **Bỏ qua dequeue trên hàng đợi rỗng:** thao tác này cần được định nghĩa rõ là báo lỗi hay trả về trạng thái rỗng.
- **Nhầm chi phí khấu hao với trung bình xác suất:** phân tích khấu hao không cần giả định dữ liệu ngẫu nhiên hay phân phối xác suất.
- **Quên chi phí của cài đặt stack:** nếu stack dùng mảng động, cần tính cả việc mở rộng vùng nhớ trong mô hình phù hợp.
- **Dùng cận khấu hao để cam kết độ trễ từng thao tác:** cận tổng chuỗi không loại bỏ một thao tác riêng lẻ có chi phí tuyến tính.

## 16. Tự kiểm tra

**Câu 1.** Vì sao cần hai stack để mô phỏng queue?

Đáp án: một stack nhận phần tử mới; stack còn lại đảo thứ tự để phần tử đến sớm nhất nằm trên đỉnh và được lấy ra trước.

**Câu 2.** Khi nào cần chuyển phần tử từ in_stack sang out_stack?

Đáp án: chỉ khi out_stack rỗng và cần thực hiện dequeue.

**Câu 3.** Một phần tử được chuyển giữa hai stack tối đa bao nhiêu lần?

Đáp án: một lần, theo chiều từ in_stack sang out_stack.

**Câu 4.** Một lần dequeue kích hoạt chuyển \(k\) phần tử có chi phí stack bao nhiêu?

Đáp án: \(k\) pop từ in_stack, \(k\) push vào out_stack và một pop để trả kết quả, tổng \(2k+1\).

**Câu 5.** Vì sao tổng chi phí của \(s\) thao tác là \(O(s)\)?

Đáp án: mỗi phần tử được enqueue một lần, chuyển tối đa một lần và dequeue tối đa một lần; tổng số thao tác stack bị chặn bởi một hằng số nhân với số thao tác queue.

**Câu 6.** Hàm thế năng \(\Phi=2|in\_stack|\) biểu diễn điều gì?

Đáp án: chi phí chuyển đã được tích lũy trước cho các phần tử còn nằm trong stack nhận; mỗi phần tử cần hai thao tác stack khi chuyển.

**Câu 7.** Dequeue kích hoạt chuyển có thể tốn \(O(n)\) không?

Đáp án: có. Bảo đảm \(O(1)\) là chi phí khấu hao trên chuỗi thao tác, không phải worst case của từng lần gọi.

**Câu 8.** Vì sao không được chuyển phần tử ngược từ out_stack về in_stack?

Đáp án: việc chuyển ngược có thể làm một phần tử di chuyển nhiều lần, phá vỡ lập luận mỗi phần tử chuyển tối đa một lần và làm mất cận tổng tuyến tính.

## 17. Kết nối với mục tiêu phân tích thuật toán

Hàng đợi bằng hai ngăn xếp là ví dụ điển hình về một cấu trúc dữ liệu có thao tác riêng lẻ đôi khi đắt nhưng tổng chi phí của cả chuỗi vẫn được kiểm soát. Một lần dequeue có thể phải chuyển nhiều phần tử, song mỗi phần tử chỉ chuyển từ stack nhận sang stack phục vụ tối đa một lần.

Phương pháp tổng hợp chứng minh tổng số thao tác stack là tuyến tính theo số lần enqueue và dequeue. Phương pháp kế toán giải thích cách mỗi enqueue tích lũy trước hai đơn vị chi phí chuyển. Phương pháp thế năng dùng hàm \(\Phi=2|in\_stack|\) để ghi nhận phần công việc đã được trả trước. Cả ba cách đều dẫn đến chi phí khấu hao \(O(1)\) cho mỗi thao tác queue, đồng thời vẫn giữ rõ sự khác biệt giữa cận khấu hao và worst case của một thao tác đơn lẻ.
