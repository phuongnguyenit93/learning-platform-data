# Ngăn xếp, hàng đợi và deque trên các cách cài đặt

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt ngăn xếp (stack), hàng đợi (queue) và hàng đợi hai đầu (deque) theo quy tắc truy cập phần tử.
- Mô tả các thao tác thêm, lấy và xem phần tử ở từng đầu cấu trúc.
- So sánh cách cài đặt bằng mảng động, bộ đệm vòng và danh sách liên kết.
- Phân tích thời gian xấu nhất, thời gian khấu hao và bộ nhớ của các thao tác.
- Giải thích vì sao xóa đầu mảng thường tốn \(O(n)\), trong khi dịch chỉ số trong bộ đệm vòng chỉ tốn \(O(1)\).
- Hiểu chi phí mở rộng mảng động và chứng minh thao tác thêm cuối có thời gian khấu hao \(O(1)\).
- Chọn cấu trúc phù hợp với mẫu truy cập, giới hạn dung lượng và yêu cầu hiệu năng.
- Nhận biết ảnh hưởng của cấp phát nút, con trỏ, tính cục bộ bộ nhớ và đồng bộ trong chương trình đa luồng.

## 1. Cấu trúc dữ liệu trừu tượng và cách cài đặt

Stack, queue và deque là các kiểu dữ liệu trừu tượng (ADT). ADT mô tả những thao tác mà người dùng được phép thực hiện và ý nghĩa của chúng. Cách lưu dữ liệu bên trong là một quyết định cài đặt.

Ba cấu trúc khác nhau chủ yếu ở vị trí được phép thêm và lấy phần tử:

- **Stack (ngăn xếp):** thêm và lấy ở cùng một đầu, tuân theo LIFO (Last In, First Out). Phần tử được thêm gần nhất sẽ được lấy ra trước.
- **Queue (hàng đợi):** thêm ở cuối và lấy ở đầu, tuân theo FIFO (First In, First Out). Phần tử đến trước được lấy ra trước.
- **Deque (double-ended queue):** cho phép thêm và lấy ở cả đầu trước lẫn đầu sau.

Một ADT có thể có nhiều cách cài đặt. Stack có thể dùng mảng động hoặc danh sách liên kết. Queue có thể dùng bộ đệm vòng hoặc danh sách liên kết có con trỏ đầu và cuối. Deque thường dùng mảng vòng hoặc danh sách liên kết kép.

Khi phân tích độ phức tạp, cần ghi rõ cách cài đặt. Câu nói “thêm vào queue là \(O(1)\)” chỉ đúng khi cấu trúc được thiết kế để thêm cuối trong thời gian hằng số, chẳng hạn queue dùng bộ đệm vòng hoặc danh sách liên kết có con trỏ cuối. Nếu dùng mảng thường và mỗi lần xóa đầu phải dịch toàn bộ phần tử còn lại, thao tác lấy đầu là \(O(n)\).

## 2. Ngăn xếp: LIFO và các thao tác cơ bản

Stack chỉ cho phép truy cập phần tử ở đỉnh (top). Các thao tác phổ biến:

- **push(x):** thêm \(x\) lên đỉnh.
- **pop():** lấy và loại bỏ phần tử ở đỉnh.
- **top() hoặc peek():** xem phần tử ở đỉnh nhưng không loại bỏ.
- **isEmpty():** kiểm tra stack có rỗng không.
- **size():** trả về số phần tử.

Ví dụ, lần lượt push A, push B, push C thì các phần tử nằm theo thứ tự từ đáy lên đỉnh là A, B, C. Ba lần pop trả về C, B, A.

Stack thường xuất hiện trong:

- Ngăn xếp lời gọi hàm và xử lý đệ quy.
- Kiểm tra dấu ngoặc và phân tích biểu thức.
- Duyệt đồ thị theo chiều sâu (DFS).
- Quay lui và lưu các lựa chọn cần hoàn tác.
- Bộ nhớ tạm cho thuật toán cần xử lý phần tử theo thứ tự ngược.

### Bất biến của stack

Một cài đặt stack đúng cần bảo đảm:

1. Chỉ phần tử ở đỉnh được lấy hoặc xem.
2. Sau push, phần tử mới trở thành đỉnh.
3. Sau pop, phần tử ngay dưới trở thành đỉnh mới.
4. Không đọc hoặc lấy phần tử khi stack rỗng.
5. Số phần tử luôn nằm trong giới hạn dung lượng của cấu trúc.

Các bất biến này giúp kiểm tra cả tính đúng đắn lẫn chi phí thao tác.

## 3. Cài đặt stack bằng mảng động

Mảng động lưu các phần tử liên tiếp trong bộ nhớ và duy trì hai đại lượng:

- **size:** số phần tử hiện có.
- **capacity:** số ô đã cấp phát.

Các phần tử hợp lệ nằm trong đoạn chỉ số từ 0 đến size - 1. Đỉnh stack nằm ở vị trí size - 1.

~~~text
push(x):
    if size == capacity:
        grow()
    data[size] = x
    size = size + 1

pop():
    if size == 0:
        report empty
    size = size - 1
    return data[size]

top():
    if size == 0:
        report empty
    return data[size - 1]
~~~

Nếu còn chỗ, push chỉ ghi vào ô kế tiếp và tăng size, nên tốn \(O(1)\). Nếu mảng đầy, grow phải cấp phát vùng lớn hơn và sao chép các phần tử hiện có. Lần push đó có thể tốn \(O(n)\).

Vì việc mở rộng không xảy ra ở mọi lần push, ta phân tích thêm chi phí khấu hao ở phần sau. Với chiến lược tăng capacity theo cấp số nhân, push có thời gian khấu hao \(O(1)\), dù thời gian xấu nhất của một lần push riêng lẻ vẫn là \(O(n)\).

Pop và top chỉ truy cập hoặc giảm size ở cuối mảng, nên tốn \(O(1)\) nếu không thực hiện thu nhỏ mảng. Nếu cài đặt tự động shrink khi mảng quá thưa, một lần pop có thể phải sao chép \(O(n)\) phần tử; chính sách ngưỡng phù hợp giúp chi phí khấu hao vẫn là \(O(1)\).

### Dung lượng và bộ nhớ

Nếu stack có \(n\) phần tử và capacity \(C\), bộ nhớ mảng là \(O(C)\), với \(C\geq n\). Khi capacity chỉ lớn hơn size một hệ số hằng số, bộ nhớ vẫn là \(O(n)\). Tuy nhiên, có thể tồn tại phần dung lượng chưa sử dụng do cấp phát dư.

Ưu điểm của mảng động là các phần tử nằm liên tiếp, ít overhead cho từng phần tử và thường có tính cục bộ bộ nhớ tốt. Nhược điểm là việc mở rộng phải sao chép dữ liệu và có thể cần một vùng nhớ mới đủ lớn trong lúc vùng cũ vẫn chưa được giải phóng.

## 4. Cài đặt stack bằng danh sách liên kết đơn

Danh sách liên kết đơn gồm các nút. Mỗi nút chứa giá trị và một con trỏ đến nút kế tiếp. Stack có thể dùng con trỏ head trỏ đến đỉnh.

~~~text
push(x):
    node = new Node(x)
    node.next = head
    head = node

pop():
    if head == null:
        report empty
    node = head
    result = node.value
    head = head.next
    node.next = null
    reclaim(node)
    return result

top():
    if head == null:
        report empty
    return head.value
~~~

Push tạo một nút mới và nối nó vào đầu danh sách. Pop bỏ nút đầu và cập nhật head. Cả hai thao tác chỉ cập nhật một số con trỏ, nên phần công việc cấu trúc là \(O(1)\). Top cũng là \(O(1)\).

Trong pseudocode, reclaim biểu thị việc trả nút đã tách khỏi danh sách về bộ cấp phát hoặc để runtime thu hồi khi nút không còn tham chiếu. Giá trị cần trả được lưu trước khi thu hồi nút.

Bộ nhớ cho \(n\) nút là \(O(n)\), nhưng mỗi nút cần thêm con trỏ và metadata cấp phát. So với mảng, danh sách thường có overhead bộ nhớ lớn hơn và các nút có thể nằm rải rác, làm giảm tính cục bộ cache CPU.

Danh sách liên kết không cần cấp phát lại toàn bộ khi số phần tử tăng. Tuy nhiên, tạo và hủy từng nút có chi phí allocator, có thể làm hiệu năng thực tế kém hơn mảng dù cận thao tác đều là \(O(1)\).

## 5. Hàng đợi: FIFO và các thao tác cơ bản

Queue có hai đầu với vai trò khác nhau:

- **front:** đầu lấy phần tử.
- **back hoặc rear:** đầu thêm phần tử.

Các thao tác phổ biến:

- **enqueue(x):** thêm \(x\) vào cuối queue.
- **dequeue():** lấy và loại bỏ phần tử ở đầu queue.
- **front():** xem phần tử đầu mà không loại bỏ.
- **isEmpty():** kiểm tra queue có rỗng không.
- **size():** trả về số phần tử.

Ví dụ, enqueue A, enqueue B, enqueue C tạo thứ tự lấy ra A, B, C.

Queue thường được dùng trong:

- BFS và duyệt theo từng lớp.
- Lập lịch tác vụ theo thứ tự đến.
- Hàng đợi thông điệp và sự kiện.
- Bộ đệm producer-consumer.
- Mô phỏng hệ thống phục vụ khách hoặc xử lý yêu cầu.

### Bất biến của queue

Queue đúng cần bảo đảm:

1. enqueue thêm phần tử sau phần tử hiện đang ở cuối.
2. dequeue lấy phần tử lâu nhất còn trong queue.
3. front luôn chỉ đến phần tử sẽ được lấy tiếp theo.
4. Khi queue rỗng, cả front và back phải được xử lý theo quy tắc nhất quán.
5. Mỗi phần tử được enqueue và chưa dequeue phải xuất hiện đúng một lần trong cấu trúc.

## 6. Vì sao mảng thường không phải cài đặt queue tốt?

Có thể lưu queue trong một mảng và dùng vị trí đầu. Tuy nhiên, nếu mỗi lần dequeue xóa phần tử đầu bằng cách dịch tất cả phần tử còn lại sang trái:

~~~text
dequeue():
    if size == 0:
        report empty
    result = data[0]
    for i = 1 .. size - 1:
        data[i - 1] = data[i]
    size = size - 1
    return result
~~~

Một lần dequeue phải dịch tối đa \(n-1\) phần tử, nên tốn \(O(n)\). Nếu thực hiện \(n\) lần dequeue liên tiếp, tổng công việc có thể là:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Đây là chi phí không cần thiết do cách biểu diễn. Queue chỉ cần biết phần tử đầu ở đâu; không cần đưa nó về chỉ số 0 sau mỗi lần lấy.

Một cách tốt hơn là giữ chỉ số đầu và cuối, cho phép chúng di chuyển trong mảng. Khi đạt cuối vùng nhớ, chỉ số quay lại đầu mảng. Cách này tạo thành bộ đệm vòng.

## 7. Queue bằng bộ đệm vòng

Bộ đệm vòng (circular buffer hoặc ring buffer) dùng một mảng có capacity \(C\), cùng hai đại lượng:

- **head:** chỉ số của phần tử đầu queue.
- **size:** số phần tử hiện có.

Vị trí phần tử thứ \(j\), tính từ đầu queue, là:

\[
index(j)=(head+j)\bmod C.
\]

Vì chỉ số được lấy modulo \(C\), vùng nhớ được xem như một vòng tròn. Khi đi qua ô cuối cùng, thao tác tiếp theo quay về ô đầu tiên.

Để enqueue:

1. Kiểm tra queue còn chỗ.
2. Tính vị trí cuối là \((head+size)\bmod C\).
3. Ghi phần tử vào vị trí đó.
4. Tăng size.

Để dequeue:

1. Kiểm tra queue không rỗng.
2. Lấy phần tử tại head.
3. Tăng head theo modulo capacity.
4. Giảm size.

~~~text
enqueue(x):
    if size == capacity:
        handle full buffer
    tail = (head + size) mod capacity
    data[tail] = x
    size = size + 1

dequeue():
    if size == 0:
        report empty
    result = data[head]
    head = (head + 1) mod capacity
    size = size - 1
    return result

front():
    if size == 0:
        report empty
    return data[head]
~~~

Mỗi thao tác chỉ tính một vài chỉ số và đọc hoặc ghi một ô, nên tốn \(O(1)\) khi capacity đã có sẵn và không cần mở rộng.

### Phân biệt rỗng và đầy

Nếu chỉ dùng head và tail, một số cách cài đặt có thể khó phân biệt queue rỗng với queue đầy khi hai chỉ số bằng nhau. Có ba cách phổ biến:

- Lưu thêm size.
- Dành riêng một ô trống để phân biệt hai trạng thái.
- Dùng một cờ riêng báo đầy hoặc rỗng.

Cách dùng head và size dễ mô tả:

- Rỗng khi size = 0.
- Đầy khi size = capacity.
- Vị trí cuối khi thêm là \((head+size)\bmod capacity\).

Cần xác định rõ quy ước này và dùng nhất quán ở mọi thao tác.

## 8. Queue vòng cố định và queue vòng có thể mở rộng

Một ring buffer cố định có capacity đặt trước. Enqueue khi đầy phải chọn một chính sách:

- Từ chối phần tử mới và báo lỗi.
- Chờ đến khi có chỗ, trong hệ thống đồng bộ.
- Ghi đè phần tử cũ nhất, nếu ngữ nghĩa ứng dụng cho phép.

Không được tự ý ghi đè trong queue FIFO thông thường, vì hành động đó làm mất dữ liệu chưa được lấy.

Queue vòng có thể mở rộng sẽ cấp phát mảng lớn hơn khi đầy, sau đó sao chép các phần tử theo đúng thứ tự logic vào vùng mới. Nếu tăng capacity theo cấp số nhân, enqueue có thời gian khấu hao \(O(1)\). Một lần mở rộng riêng lẻ vẫn có thể tốn \(O(n)\).

Khi sao chép, phải đặt phần tử đầu ở chỉ số 0 của mảng mới và giữ nguyên thứ tự từ front đến back. Không thể sao chép nguyên mảng cũ theo chỉ số vật lý nếu queue đã quấn qua cuối mảng.

## 9. Queue bằng danh sách liên kết có head và tail

Queue có thể dùng danh sách liên kết đơn với hai con trỏ:

- head trỏ đến nút đầu tiên, sẽ được dequeue.
- tail trỏ đến nút cuối cùng, nơi enqueue thêm nút mới.

~~~text
enqueue(x):
    node = new Node(x)
    node.next = null

    if tail == null:
        head = node
        tail = node
    else:
        tail.next = node
        tail = node

dequeue():
    if head == null:
        report empty

    node = head
    head = head.next
    node.next = null

    if head == null:
        tail = null

    result = node.value
    reclaim(node)
    return result
~~~

Enqueue nối nút vào tail, dequeue bỏ nút ở head. Cả hai đều chỉ cập nhật một số con trỏ, nên thời gian cấu trúc là \(O(1)\).

Sau khi lấy giá trị, nút đã tách cần được trả về bộ cấp phát hoặc để runtime thu hồi. Với môi trường quản lý bộ nhớ thủ công, bỏ qua bước này có thể làm rò rỉ bộ nhớ.

Trường hợp đặc biệt quan trọng là queue chỉ có một nút. Sau dequeue, head trở thành null và tail cũng phải được đặt về null. Nếu quên cập nhật tail, lần enqueue tiếp theo có thể nối vào một nút đã bị loại khỏi queue.

Bộ nhớ là \(O(n)\), cộng overhead của mỗi nút. Danh sách phù hợp khi kích thước queue biến động mạnh hoặc không muốn sao chép khi tăng dung lượng. Mảng vòng thường có lợi hơn về locality và overhead nếu biết giới hạn dung lượng hợp lý.

## 10. Deque: thêm và lấy ở cả hai đầu

Deque cho phép thực hiện bốn thao tác chính:

- **pushFront(x):** thêm \(x\) vào đầu trước.
- **pushBack(x):** thêm \(x\) vào đầu sau.
- **popFront():** lấy phần tử ở đầu trước.
- **popBack():** lấy phần tử ở đầu sau.

Ngoài ra thường có:

- **front():** xem phần tử đầu trước.
- **back():** xem phần tử đầu sau.
- **size() và isEmpty().**

Deque tổng quát hơn stack và queue:

- Stack có thể được mô phỏng bằng deque nhưng chỉ dùng một đầu.
- Queue có thể được mô phỏng bằng deque, thêm ở sau và lấy ở trước.
- Deque cho phép hai phía cùng thêm hoặc lấy, nên hữu ích trong thuật toán cửa sổ trượt, BFS 0-1 và lập lịch hai đầu.

### Bất biến của deque

Deque cần giữ thứ tự logic từ front đến back. Mọi thao tác ở một đầu không được làm thay đổi thứ tự tương đối của các phần tử còn lại. Khi chỉ có một phần tử, front và back cùng trỏ đến phần tử đó. Khi rỗng, cả hai thao tác xem hoặc lấy phải báo trạng thái rỗng theo giao diện đã định nghĩa.

## 11. Deque bằng mảng vòng

Mảng vòng là cách cài đặt deque phổ biến. Duy trì:

- Mảng data có capacity ô.
- head là chỉ số vật lý của phần tử đầu.
- size là số phần tử đang lưu.

Phần tử ở vị trí logic \(j\) nằm tại:

\[
(head+j)\bmod capacity,
\qquad 0\leq j<size.
\]

Để thêm vào đầu:

\[
head'=(head-1+capacity)\bmod capacity.
\]

Sau đó ghi giá trị vào data[head'] và tăng size.

Để thêm vào cuối, ghi tại:

\[
(head+size)\bmod capacity.
\]

Khi xóa đầu, tăng head theo modulo capacity và giảm size. Khi xóa cuối, chỉ giảm size; phần tử cuối cũ nằm tại:

\[
(head+size-1)\bmod capacity.
\]

~~~text
pushFront(x):
    ensureSpace()
    head = (head - 1 + capacity) mod capacity
    data[head] = x
    size = size + 1

pushBack(x):
    ensureSpace()
    tail = (head + size) mod capacity
    data[tail] = x
    size = size + 1

popFront():
    if size == 0:
        report empty
    result = data[head]
    head = (head + 1) mod capacity
    size = size - 1
    return result

popBack():
    if size == 0:
        report empty
    tail = (head + size - 1) mod capacity
    result = data[tail]
    size = size - 1
    return result
~~~

Nếu mảng còn chỗ, cả bốn thao tác đều tốn \(O(1)\). Nếu cần mở rộng và sao chép, một thao tác thêm có thể tốn \(O(n)\), nhưng với tăng capacity theo cấp số nhân, thời gian khấu hao vẫn là \(O(1)\).

Khi mở rộng, phải sao chép theo thứ tự logic. Nếu phần tử đang quấn qua cuối mảng, thao tác sao chép trực tiếp từ data[0] đến data[size-1] sẽ sai. Cách an toàn là với mỗi chỉ số logic \(j\), sao chép từ data[(head+j) mod capacity] sang mảng mới tại vị trí \(j\), rồi đặt head = 0.

## 12. Deque bằng danh sách liên kết kép

Danh sách liên kết kép có mỗi nút chứa:

- Giá trị.
- Con trỏ prev đến nút trước.
- Con trỏ next đến nút sau.

Deque giữ head và tail. Thêm hoặc lấy ở đầu nào cũng chỉ cần cập nhật một số liên kết.

~~~text
pushFront(x):
    node = new Node(x)
    node.prev = null
    node.next = head

    if head != null:
        head.prev = node
    else:
        tail = node

    head = node

pushBack(x):
    node = new Node(x)
    node.next = null
    node.prev = tail

    if tail != null:
        tail.next = node
    else:
        head = node

    tail = node

popFront():
    if head == null:
        report empty
    node = head
    result = node.value
    head = node.next
    if head != null:
        head.prev = null
    else:
        tail = null
    node.next = null
    reclaim(node)
    return result

popBack():
    if tail == null:
        report empty
    node = tail
    result = node.value
    tail = node.prev
    if tail != null:
        tail.next = null
    else:
        head = null
    node.prev = null
    reclaim(node)
    return result
~~~

Các cập nhật liên kết ở hai đầu có thời gian \(O(1)\). Bộ nhớ là \(O(n)\), nhưng mỗi nút cần hai con trỏ thay vì một. Danh sách kép phù hợp khi cần chèn và xóa ở cả hai đầu mà không di chuyển phần tử.

Pseudocode dùng reclaim để biểu thị việc thu hồi nút đã tách. Trong runtime có garbage collection, nút trở thành ứng viên thu gom khi không còn tham chiếu; trong mô hình thủ công, cần giải phóng đúng theo quy tắc sở hữu.

Nếu chỉ dùng danh sách liên kết đơn, xóa ở cuối thường cần tìm nút đứng trước tail, nên tốn \(O(n)\), trừ khi có cấu trúc bổ sung để truy cập nút trước. Đây là lý do deque dùng danh sách kép khi cần thao tác đối xứng ở hai đầu.

## 13. So sánh độ phức tạp các thao tác

Bảng dưới đây dùng các giả định:

- Mảng động tăng capacity theo cấp số nhân.
- Ring buffer có thể mở rộng khi đầy.
- Danh sách liên kết có các con trỏ đầu/cuối cần thiết.
- Các giá trị phần tử có kích thước hằng số.
- Chi phí cấp phát một nút được xem là \(O(1)\) cho mô hình thao tác cấu trúc; chi phí allocator thực tế có thể khác.
- Với thao tác lấy, worst-case trong bảng giả định không tự động shrink mảng; nếu có shrink, lần lấy kích hoạt thu nhỏ có thể tốn \(O(n)\).

| Cấu trúc và cài đặt | Thao tác | Thời gian khấu hao | Thời gian xấu nhất một lần |
|---|---|---:|---:|
| Stack bằng mảng động | push | \(O(1)\) | \(O(n)\) khi mở rộng |
| Stack bằng mảng động | pop, top | \(O(1)\) | \(O(1)\), nếu không shrink |
| Stack bằng danh sách đơn | push, pop, top | \(O(1)\) | \(O(1)\) cho cập nhật nút |
| Queue bằng mảng thường có dịch | enqueue cuối | \(O(1)\) | \(O(n)\) khi mở rộng |
| Queue bằng mảng thường có dịch | dequeue đầu | \(O(n)\) | \(O(n)\) |
| Queue bằng ring buffer động | enqueue | \(O(1)\) | \(O(n)\) khi mở rộng |
| Queue bằng ring buffer động | dequeue, front | \(O(1)\) | \(O(1)\), nếu không shrink |
| Queue bằng danh sách head/tail | enqueue, dequeue, front | \(O(1)\) | \(O(1)\) cho cập nhật nút |
| Deque bằng mảng vòng động | pushFront, pushBack | \(O(1)\) | \(O(n)\) khi mở rộng |
| Deque bằng mảng vòng động | popFront, popBack | \(O(1)\) | \(O(1)\), nếu không shrink |
| Deque bằng danh sách kép | thêm/lấy ở hai đầu | \(O(1)\) | \(O(1)\) cho cập nhật nút |

Các thao tác xem phần tử ở đầu hoặc cuối thường là \(O(1)\) nếu cài đặt có con trỏ hoặc chỉ số tương ứng. Kiểm tra rỗng và lấy size cũng thường là \(O(1)\) nếu size được lưu sẵn.

Nếu danh sách liên kết không lưu tail, enqueue cuối có thể cần duyệt toàn danh sách và tốn \(O(n)\). Nếu deque không có con trỏ prev, popBack có thể tốn \(O(n)\). Vì vậy, không nên ghi độ phức tạp chỉ theo tên ADT mà bỏ qua các trường và con trỏ mà cài đặt duy trì.

## 14. Chi phí khấu hao của mảng động

Mảng động có thể phải sao chép toàn bộ phần tử khi hết capacity. Nếu capacity tăng thêm đúng một ô mỗi lần, chuỗi thao tác thêm \(n\) phần tử có thể cần:

\[
1+2+\cdots+(n-1)=\Theta(n^2)
\]

phép sao chép. Vì vậy, chiến lược tăng theo cấp số nhân rất quan trọng.

Giả sử capacity ban đầu là 1 và mỗi lần đầy thì tăng gấp đôi:

\[
1,2,4,8,\ldots,2^k.
\]

Sau khi thêm \(n\) phần tử, số lần mở rộng là \(O(\log n)\). Tổng số phần tử được sao chép qua tất cả lần mở rộng bị chặn bởi:

\[
1+2+4+\cdots+2^{k-1}
=2^k-1
=O(n),
\]

vì \(2^k\) là capacity cuối và nhỏ hơn một hằng số nhân với \(n\).

Ngoài các lần sao chép, mỗi push thực hiện một thao tác ghi. Với \(n\) lần push, tổng số thao tác ghi cơ bản là \(n\). Tổng công việc là \(O(n)\), nên chi phí trung bình khấu hao cho một push là \(O(1)\).

### Ví dụ với 9 lần thêm

Giả sử capacity tăng gấp đôi từ 1:

| Số phần tử trước khi thêm | Capacity trước | Hành động |
|---:|---:|---|
| 0 | 1 | Ghi trực tiếp |
| 1 | 1 | Mở rộng lên 2, sao chép 1 phần tử |
| 2 | 2 | Mở rộng lên 4, sao chép 2 phần tử |
| 4 | 4 | Mở rộng lên 8, sao chép 4 phần tử |
| 8 | 8 | Mở rộng lên 16, sao chép 8 phần tử |

Chỉ một số lần push gây sao chép, nhưng mỗi lần đó có chi phí lớn. Phân tích khấu hao chia tổng chi phí của cả chuỗi thao tác cho số thao tác, thay vì lấy lần đắt nhất làm đại diện.

### Vì sao không phải mọi thao tác push đều là \(O(1)\) worst-case?

Một lần push đúng lúc mảng đầy phải cấp phát vùng mới và sao chép \(n\) phần tử, nên riêng thao tác đó là \(O(n)\). Kết quả khấu hao \(O(1)\) chỉ nói rằng tổng chi phí của một chuỗi \(n\) lần push là \(O(n)\), không đảm bảo từng thao tác đều có thời gian hằng số.

## 15. Chi phí khấu hao khi thu nhỏ mảng

Nếu mảng vừa đầy một nửa đã shrink hoặc shrink mỗi khi size giảm một ô, chương trình có thể liên tục mở rộng rồi thu nhỏ, gây sao chép nhiều lần.

Một chính sách phổ biến là:

- Grow khi size = capacity.
- Shrink khi size nhỏ hơn hoặc bằng một phần tư capacity.
- Khi shrink, giảm capacity còn một nửa, nhưng không nhỏ hơn dung lượng tối thiểu.

Ngưỡng một phần tư tạo khoảng cách giữa điều kiện grow và shrink. Sau khi mở rộng gấp đôi, cần nhiều lần xóa mới có thể chạm ngưỡng shrink; sau khi shrink một nửa, cần nhiều lần thêm mới chạm ngưỡng grow. Khoảng cách này tránh việc hai thao tác sao chép lớn xảy ra sát nhau liên tục.

Với chính sách ngưỡng phù hợp, push và pop trên mảng động có thể có chi phí khấu hao \(O(1)\). Tuy nhiên, một thao tác riêng lẻ vẫn có thể tốn \(O(n)\) khi xảy ra grow hoặc shrink.

Nếu ứng dụng cần độ trễ từng thao tác có giới hạn chặt, chẳng hạn xử lý thời gian thực, chi phí khấu hao trung bình chưa chắc đủ. Có thể cần cấu trúc có capacity cố định, cấp phát trước hoặc cấu trúc hỗ trợ tăng trưởng mà không sao chép toàn bộ.

## 16. Bộ nhớ và tính cục bộ dữ liệu

Hai cài đặt có cùng độ phức tạp tiệm cận vẫn có thể khác đáng kể về bộ nhớ và thời gian thực tế.

### Mảng động và mảng vòng

- Phần tử được lưu liên tiếp.
- Không cần con trỏ riêng cho từng phần tử.
- Truy cập tuần tự có tính cục bộ cache tốt.
- Capacity có thể lớn hơn size nên có vùng trống.
- Khi mở rộng, cần vùng mới và sao chép phần tử.

### Danh sách liên kết

- Mỗi nút có thêm một hoặc nhiều con trỏ.
- Nút có thể nằm rải rác trong heap.
- Duyệt tuần tự phải theo con trỏ, khó tận dụng prefetch và cache line.
- Thêm hoặc xóa ở đầu/cuối không cần di chuyển các phần tử khác.
- Cấp phát từng nút có thể tạo overhead và phân mảnh.

Với phần tử nhỏ và số lượng lớn, overhead con trỏ có thể chiếm tỷ lệ đáng kể. Với phần tử lớn hoặc thao tác chèn/xóa thường xuyên ở nhiều vị trí, lợi ích tránh sao chép có thể bù cho overhead đó.

Không thể kết luận mảng luôn nhanh hơn danh sách hoặc ngược lại chỉ từ Big-O. Cần xem kích thước phần tử, tần suất mở rộng, mẫu truy cập và allocator của môi trường chạy.

## 17. Trường hợp biên và lỗi cài đặt

Một số lỗi thường gặp khi cài stack, queue hoặc deque:

- **Pop hoặc dequeue khi rỗng:** phải báo lỗi, trả trạng thái thất bại hoặc dùng giá trị sentinel có quy ước rõ ràng.
- **Nhầm full với empty trong ring buffer:** cần size, cờ hoặc một ô dự phòng.
- **Quên cập nhật tail khi queue trở thành rỗng:** enqueue tiếp theo có thể nối sai.
- **Quên cập nhật cả head và tail khi deque xóa phần tử cuối:** cấu trúc có thể giữ con trỏ cũ.
- **Dùng modulo với capacity bằng 0:** phải cấp phát capacity ban đầu dương hoặc xử lý riêng.
- **Quên xử lý wrap-around khi mở rộng:** phải sao chép theo thứ tự logic.
- **Tính sai chỉ số âm khi lùi head trong deque vòng:** phép modulo trên số âm trong một số ngôn ngữ cho kết quả âm; cần cộng thêm capacity trước khi lấy dư.
- **Để capacity tăng tràn số nguyên:** cần giới hạn kích thước và kiểm tra trước khi nhân đôi.
- **Giữ tham chiếu đến phần tử đã loại bỏ:** trong môi trường có GC, cần xóa tham chiếu nếu không muốn đối tượng tiếp tục sống; trong quản lý thủ công, phải giải phóng theo quy tắc sở hữu.
- **Giả định thao tác đồng thời an toàn:** cấu trúc thông thường không tự động thread-safe.

Các trường hợp biên nên được kiểm tra bằng trạng thái rỗng, một phần tử, đầy capacity, wrap-around, mở rộng và thu nhỏ.

## 18. Cấu trúc dữ liệu trong thuật toán và hệ thống thực tế

Lựa chọn cấu trúc ảnh hưởng trực tiếp đến tổng chi phí của thuật toán.

### BFS dùng queue

BFS cần lấy đỉnh được phát hiện sớm nhất và thêm các đỉnh mới vào cuối. Queue với enqueue và dequeue \(O(1)\) giúp thời gian BFS đạt \(O(V+E)\) khi dùng danh sách kề và các thao tác đánh dấu đã thăm có chi phí hằng số.

Nếu dùng mảng thường và dịch toàn bộ phần tử sau mỗi dequeue, tổng chi phí queue có thể tăng lên đáng kể, làm mất cận mong muốn.

### DFS lặp dùng stack

DFS có thể dùng stack để lưu các đỉnh hoặc trạng thái cần xử lý. Push và pop ở cùng một đầu phù hợp với LIFO. Stack bằng mảng động thường đơn giản và có locality tốt; danh sách liên kết hữu ích khi muốn thêm/xóa đầu mà không cần capacity liên tục.

### Cửa sổ trượt dùng deque

Trong bài toán tìm giá trị lớn nhất hoặc nhỏ nhất của mỗi cửa sổ độ dài \(k\), deque có thể lưu chỉ số ứng viên theo thứ tự đơn điệu. Khi cửa sổ dịch:

- Loại chỉ số đã nằm ngoài cửa sổ ở đầu trước.
- Loại các ứng viên kém hơn ở đầu sau.
- Thêm chỉ số mới ở cuối.

Mỗi chỉ số được thêm và loại khỏi deque tối đa một lần, nên tổng thời gian là \(O(n)\), dù số thao tác trong một lần lặp có thể nhiều hơn một.

### BFS 0-1 dùng deque

Với đồ thị có trọng số cạnh chỉ là 0 hoặc 1, khi đi qua cạnh trọng số 0, trạng thái mới có thể được thêm vào đầu deque; với cạnh trọng số 1, thêm vào cuối. Cách dùng hai đầu này hỗ trợ xử lý theo thứ tự khoảng cách phù hợp và cho thuật toán có thời gian \(O(V+E)\) với biểu diễn đồ thị thích hợp.

Các ví dụ cho thấy hiệu quả thuật toán không chỉ phụ thuộc số phép toán trong công thức mà còn phụ thuộc việc cấu trúc dữ liệu hỗ trợ thao tác cần thiết với chi phí nào.

## 19. Queue và deque trong môi trường đồng thời

Trong hệ thống nhiều luồng, queue thường được dùng để chuyển công việc giữa producer và consumer. Tuy nhiên, cấu trúc queue thông thường không tự động an toàn khi nhiều luồng cùng cập nhật.

Một cài đặt đồng bộ có thể dùng mutex hoặc khóa để bảo vệ các thao tác. Khi đó, thời gian thao tác không chỉ gồm cập nhật chỉ số hoặc con trỏ mà còn có chi phí lấy khóa, chờ khóa và tranh chấp.

Một số queue lock-free hoặc wait-free có thể giảm chờ trong một số mô hình, nhưng thiết kế phức tạp hơn. Phải phân tích số thao tác nguyên tử, cơ chế xử lý bộ nhớ và điều kiện tiến triển (progress guarantee) thay vì mặc định mọi thao tác đều có thời gian hằng số thực tế.

Với ring buffer dùng một producer và một consumer, có thể thiết kế chuyên biệt để giảm đồng bộ. Nhưng nếu có nhiều producer hoặc nhiều consumer, cần cơ chế phối hợp bổ sung để tránh ghi đè, đọc trùng hoặc quan sát trạng thái chưa nhất quán.

## 20. Chọn cách cài đặt phù hợp

| Nhu cầu | Cách cài đặt thường phù hợp | Lý do |
|---|---|---|
| Stack tổng quát, truy cập đỉnh | Mảng động | Push khấu hao \(O(1)\), locality tốt |
| Stack thay đổi kích thước, cần thêm/xóa đầu | Danh sách liên kết đơn | Push/pop ở head \(O(1)\) |
| Queue có giới hạn dung lượng rõ | Ring buffer cố định | Enqueue/dequeue \(O(1)\), không sao chép |
| Queue có kích thước biến động | Ring buffer động | Hai đầu \(O(1)\) khấu hao |
| Queue cần cấp phát từng phần tử | Danh sách đơn có head/tail | Enqueue/dequeue \(O(1)\) |
| Deque tổng quát, ưu tiên locality | Mảng vòng động | Thao tác hai đầu khấu hao \(O(1)\) |
| Deque cần nút ổn định và chèn/xóa hai đầu | Danh sách liên kết kép | Cập nhật hai đầu \(O(1)\) |

Để lựa chọn, hãy xem:

1. Có biết trước giới hạn số phần tử không?
2. Có cần thêm/xóa ở một đầu hay cả hai đầu?
3. Có yêu cầu độ trễ worst-case hay chỉ cần tổng thời gian tốt?
4. Phần tử nhỏ hay lớn?
5. Bộ nhớ có giới hạn chặt không?
6. Cấu trúc có được truy cập từ nhiều luồng không?
7. Có cần giữ tham chiếu hoặc địa chỉ phần tử ổn định sau khi thêm phần tử mới không?

Nếu chỉ cần stack hoặc queue thông thường, một mảng động hoặc ring buffer thường là lựa chọn gọn. Nếu cần thao tác ở cả hai đầu và không muốn di chuyển phần tử, dùng deque bằng mảng vòng hoặc danh sách kép tùy yêu cầu locality và cấp phát.

## 21. Quy trình phân tích chi phí

Khi đánh giá một cài đặt stack, queue hoặc deque, hãy làm theo các bước:

1. **Liệt kê thao tác:** push, pop, enqueue, dequeue, thêm/lấy hai đầu, xem đầu và kiểm tra size.
2. **Xác định vị trí dữ liệu:** đầu mảng, cuối mảng, head, tail hoặc các chỉ số vòng.
3. **Đếm số phần tử bị di chuyển:** nếu một thao tác phải dịch hoặc sao chép \(n\) phần tử, chi phí là \(O(n)\).
4. **Tách thao tác thường và thao tác mở rộng:** ghi riêng chi phí bình thường và chi phí khi cấp phát lại.
5. **Phân tích khấu hao:** cộng tổng số phần tử sao chép qua một chuỗi thao tác rồi chia cho số thao tác.
6. **Đếm bộ nhớ:** payload, capacity dư, con trỏ, metadata và vùng tạm trong lúc mở rộng.
7. **Xem trường hợp biên:** rỗng, một phần tử, đầy, wrap-around, grow và shrink.
8. **Xem locality:** dữ liệu liên tục hay phân tán; allocator có thể tạo overhead nào?
9. **Xem đồng thời:** có khóa, thao tác nguyên tử hoặc tranh chấp không?
10. **Nêu giả định:** capacity ban đầu, hệ số tăng, chính sách shrink, kiểu phần tử và mô hình cấp phát.

Kết quả nên trình bày cả độ phức tạp của từng thao tác và tổng chi phí của chuỗi thao tác khi có mở rộng.

## 22. Những lỗi thường gặp

- **Gọi mọi thao tác queue là \(O(1)\).** Queue dùng mảng thường và dịch đầu có dequeue \(O(n)\).
- **Nhầm thời gian khấu hao với worst-case.** Push mảng động có thể tốn \(O(n)\) ở lần mở rộng.
- **Không nêu hệ số tăng capacity.** Chiến lược tăng từng ô có thể làm tổng sao chép thành \(\Theta(n^2)\).
- **Dùng ring buffer nhưng không xác định cách phân biệt đầy và rỗng.**
- **Sao chép sai thứ tự khi ring buffer đã wrap-around.**
- **Dùng danh sách đơn cho deque nhưng vẫn tuyên bố popBack \(O(1)\).** Nếu không có con trỏ predecessor, phải duyệt tìm nút trước tail.
- **Quên trường hợp chỉ còn một nút.** Khi xóa nút cuối cùng, head và tail đều phải được cập nhật.
- **Bỏ qua overhead của danh sách liên kết.** Con trỏ và cấp phát nút chiếm bộ nhớ.
- **Chỉ so sánh Big-O.** Cache locality và allocator có thể làm hiệu năng thực tế khác đáng kể.
- **Cho rằng cấu trúc dùng chung là thread-safe.** Cần đồng bộ hoặc một thiết kế chuyên biệt.
- **Không kiểm tra tràn chỉ số hoặc capacity.** Tăng gấp đôi và phép modulo cần xử lý giới hạn kiểu số.

## 23. Tự kiểm tra

### Câu 1

Stack tuân theo quy tắc nào? Nếu lần lượt push A, B, C thì ba lần pop trả về thứ tự nào?

**Đáp án:** Stack tuân theo LIFO. Thứ tự pop là C, B, A.

### Câu 2

Vì sao dequeue đầu trong mảng thường có thể tốn \(O(n)\)?

**Đáp án:** Nếu cài đặt giữ phần tử đầu ở chỉ số 0, sau khi lấy phần tử phải dịch tối đa \(n-1\) phần tử còn lại sang trái. Dùng chỉ số head hoặc ring buffer tránh việc dịch này.

### Câu 3

Một mảng động tăng capacity gấp đôi khi đầy. Vì sao \(n\) lần push có tổng chi phí \(O(n)\)?

**Đáp án:** Các lần mở rộng sao chép lần lượt khoảng \(1,2,4,\ldots\) phần tử. Tổng cấp số nhân này là \(O(n)\); cộng thêm \(n\) lần ghi, tổng là \(O(n)\), nên mỗi push có chi phí khấu hao \(O(1)\).

### Câu 4

Muốn cài deque bằng danh sách liên kết với thao tác thêm và lấy ở cả hai đầu \(O(1)\), nên dùng loại danh sách nào?

**Đáp án:** Danh sách liên kết kép có head và tail. Con trỏ prev cho phép xóa ở cuối mà không phải duyệt tìm nút đứng trước.

### Câu 5

Với ring buffer lưu head và size, vị trí vật lý của phần tử logic thứ \(j\) là gì?

**Đáp án:** \((head+j)\bmod capacity\), với \(0\leq j<size\).

## Kết luận

Stack, queue và deque khác nhau ở quy tắc truy cập: stack dùng một đầu theo LIFO, queue thêm cuối lấy đầu theo FIFO, còn deque hỗ trợ cả hai đầu. Mảng động phù hợp với stack và có thể hỗ trợ thao tác hai đầu thông qua ring buffer; danh sách liên kết hỗ trợ cập nhật đầu/cuối bằng con trỏ nhưng tốn thêm bộ nhớ và có locality kém hơn. Queue bằng mảng thường có thể mất \(O(n)\) cho mỗi lần xóa đầu, trong khi ring buffer giữ thao tác này ở \(O(1)\). Với mảng động tăng theo cấp số nhân, thao tác thêm có chi phí khấu hao \(O(1)\), dù một lần mở rộng riêng lẻ vẫn tốn \(O(n)\). Phân tích đúng phải nêu cách cài đặt, các thao tác được hỗ trợ, chi phí worst-case và khấu hao, bộ nhớ phụ và các trường hợp biên.
