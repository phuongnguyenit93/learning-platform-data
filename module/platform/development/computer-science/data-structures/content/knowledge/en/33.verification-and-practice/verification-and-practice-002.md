# Kiểm tra bất biến sau từng thao tác cập nhật

Một cấu trúc dữ liệu có thể trả lời đúng một truy vấn ở thời điểm hiện tại nhưng đã chứa lỗi sẽ bộc lộ ở thao tác tiếp theo. Ví dụ, một hàng đợi vòng có thể trả đúng phần tử đầu dù biến head đã lệch một vị trí; lỗi chỉ xuất hiện khi buffer đầy và phải ghi đè hoặc mở rộng. Cách phát hiện sớm là xác định **bất biến (invariant)** của cấu trúc và kiểm tra lại sau mỗi thao tác làm thay đổi trạng thái.

Bất biến là điều kiện phải đúng ở mọi trạng thái ổn định hợp lệ. Một thao tác cập nhật đúng cần bắt đầu từ trạng thái thỏa bất biến, đáp ứng tiền điều kiện, thực hiện thay đổi và kết thúc ở trạng thái tiếp tục thỏa bất biến. Bộ kiểm tra nên xác minh cấu trúc thực tế từ các liên kết, ô lưu trữ và metadata; không chỉ tin vào các bộ đếm mà chính thao tác cập nhật vừa thay đổi.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Kiểm tra bất biến nối trực tiếp hai kỹ năng này: ta phải biết cấu trúc cần giữ điều gì, thao tác nào có thể phá vỡ điều kiện đó và chi phí xác minh có phù hợp với giai đoạn phát triển hay không.

## 1. Bất biến, tiền điều kiện và hậu điều kiện

Hãy mô tả một thao tác cập nhật bằng ba phần:

- **Tiền điều kiện (precondition):** điều kiện phải đúng trước khi gọi thao tác.
- **Hậu điều kiện (postcondition):** kết quả mà thao tác phải bảo đảm sau khi hoàn tất.
- **Bất biến (invariant):** điều kiện phải đúng với mọi trạng thái ổn định của cấu trúc.

Ví dụ với stack:

~~~text
push(x):
    precondition: stack đang ở trạng thái hợp lệ
    postcondition: size mới = size cũ + 1
                  top mới chứa x
    invariant: size >= 0
               size = số node có thể đi từ top
~~~

Với một thao tác hợp lệ, ta muốn chứng minh:

~~~text
I(S) AND Pre(S, input)
    => operation(S, input) returns S'
       AND I(S')
       AND Post(S, input, S')
~~~

Trong đó I là vị từ bất biến, S là trạng thái trước và S' là trạng thái sau. Kiểm tra bất biến xác minh I(S'); kiểm tra hậu điều kiện xác minh thao tác có đúng ý nghĩa hay không. Hai việc liên quan nhưng không thay thế nhau.

### 1.1. Bất biến cấu trúc và bất biến ngữ nghĩa

**Bất biến cấu trúc** mô tả cách dữ liệu được tổ chức:

- Số phần tử hợp lệ không vượt capacity của mảng.
- Trong danh sách liên kết đôi, next và prev phải trỏ ngược về nhau.
- Trong min-heap, khóa cha không lớn hơn khóa con.
- Trong cây tìm kiếm, khóa ở nhánh trái nhỏ hơn khóa nút theo quy tắc duplicate đã chọn.

**Bất biến ngữ nghĩa** mô tả ý nghĩa dữ liệu:

- Một hàng đợi chứa đúng các phần tử đã enqueue nhưng chưa dequeue, theo FIFO.
- Một bảng ánh xạ không có hai khóa logic trùng nhau.
- Đồ thị vô hướng có cạnh đối xứng trong danh sách kề.
- Một phiên bản persistent cũ không thay đổi sau khi tạo phiên bản mới.

Một cấu trúc có thể vượt qua kiểm tra liên kết nhưng vẫn sai ngữ nghĩa. Ví dụ, danh sách đôi có mọi con trỏ nhất quán nhưng thứ tự phần tử bị đảo sau thao tác splice. Vì vậy cần kiểm tra cả hình dạng lẫn nội dung.

### 1.2. Kiểm tra ở trạng thái ổn định

Một thuật toán cập nhật nhiều bước có thể tạm thời phá vỡ bất biến trong lúc chạy. Ví dụ, khi tách một node khỏi danh sách rồi nối sang danh sách khác, một vài con trỏ có thể chưa được cập nhật đồng thời. Điều đó không nhất thiết là lỗi nếu trạng thái trung gian không thể bị quan sát và thao tác luôn khôi phục đầy đủ trước khi trả về.

Quy tắc kiểm tra:

1. Gọi checker trước thao tác để xác nhận trạng thái đầu vào.
2. Thực hiện trọn thao tác cập nhật.
3. Chỉ sau khi thao tác hoàn tất, gọi checker trên trạng thái mới.
4. Nếu thao tác thất bại, xác minh cấu trúc vẫn hợp lệ theo chính sách lỗi đã định nghĩa.

Trong cấu trúc đồng thời, checker không được duyệt một cấu trúc đang bị sửa dở nếu không có khóa hoặc snapshot nhất quán. Nếu không, chính checker có thể đọc trạng thái trung gian và báo lỗi giả.

## 2. Thiết kế một bộ invariant checker tốt

Một checker đáng tin cậy cần độc lập với logic cập nhật ở mức có thể. Nếu hàm insert và hàm validate cùng dùng một helper tính vị trí sai, cả hai có thể đồng ý với cùng một kết quả sai.

### 2.1. Kiểm tra từ dữ liệu nền

Ưu tiên tính lại thông tin từ cấu trúc cơ sở:

- Đếm số node có thể đi tới rồi so với size.
- Duyệt các ô đang chiếm dụng rồi so với count.
- Tính lại quan hệ cha-con thay vì tin vào metadata chiều cao.
- Kiểm tra mọi cạnh từ cả hai đầu thay vì chỉ tin vào degree.
- Với aggregate của cây, tính lại từ các lá hoặc con để so với giá trị lưu tại node.

Không nhất thiết checker phải dùng một thuật toán hoàn toàn khác, nhưng nên tránh phụ thuộc vào cùng trạng thái dẫn xuất có khả năng bị cập nhật sai.

### 2.2. Kiểm tra phạm vi và tính duy nhất

Checker cần phát hiện:

- Con trỏ hoặc chỉ số nằm ngoài vùng hợp lệ.
- Node bị thăm lặp lại khi cấu trúc yêu cầu không có chu trình.
- Hai vị trí logic cùng tham chiếu một node mà không cho phép chia sẻ.
- Phần tử bị mất hoặc xuất hiện nhiều lần.
- Metadata âm, vượt giới hạn hoặc không tương ứng với nội dung.

Với cấu trúc có chia sẻ hợp lệ như persistent tree, việc một node có nhiều cha từ các phiên bản khác nhau không phải lỗi. Checker phải biết phạm vi kiểm tra là một phiên bản hay toàn bộ đồ thị phiên bản.

### 2.3. Báo lỗi có thể chẩn đoán

Một checker hữu ích nên báo điều kiện nào sai và vị trí liên quan:

~~~text
InvariantViolation:
    structure = DoublyLinkedList
    node_id = 17
    condition = node.next.prev == node
    observed = node.next.prev points to node 12
~~~

Thông báo cụ thể giúp tìm thao tác đầu tiên làm hỏng cấu trúc. Chỉ trả về false thường chưa đủ khi lỗi xảy ra trong một chuỗi dài hàng nghìn thao tác.

## 3. Bất biến của mảng động

Mảng động lưu các phần tử logic trong một vùng liên tục và có thể giữ thêm capacity để append hiệu quả.

Gọi:

- **size:** số phần tử logic hiện có.
- **capacity:** số ô đã cấp phát.
- **data:** vùng nhớ chứa các ô.

Bất biến cơ bản:

1. 0 <= size <= capacity.
2. Các vị trí từ 0 đến size - 1 chứa phần tử hợp lệ.
3. Các thao tác đọc logic không truy cập vị trí từ size trở đi.
4. Nếu capacity bằng 0 thì data phải ở trạng thái rỗng theo quy ước triển khai.
5. Mọi phần tử logic xuất hiện đúng một lần và đúng thứ tự.

### 3.1. Kiểm tra sau append

Sau append(x):

- size tăng đúng 1.
- Phần tử ở vị trí size cũ bằng x.
- Các phần tử trước đó giữ nguyên thứ tự và giá trị.
- Nếu resize xảy ra, capacity mới không nhỏ hơn size và dữ liệu cũ được sao chép đầy đủ.

Checker cấu trúc:

~~~text
validate_dynamic_array(a):
    assert 0 <= a.size
    assert a.size <= a.capacity

    if a.capacity == 0:
        assert a.data is EMPTY
    else:
        assert length_of_allocation(a.data) >= a.capacity

    for i in 0 .. a.size - 1:
        assert slot_is_initialized(a.data, i)
~~~

Trong ngôn ngữ quản lý bộ nhớ thủ công, slot_is_initialized cần dựa vào metadata khởi tạo hợp lệ; không đọc trực tiếp một ô chưa khởi tạo chỉ để kiểm tra nó.

### 3.2. Kiểm tra sau insert và delete

Với insert tại vị trí i, tiền điều kiện là 0 <= i <= size. Sau thao tác:

- size tăng 1.
- Phần tử mới nằm ở i.
- Các phần tử cũ trước i không đổi vị trí.
- Các phần tử cũ từ i trở đi dịch sang phải đúng một vị trí.

Với delete tại i, tiền điều kiện là 0 <= i < size. Sau thao tác:

- size giảm 1.
- Phần tử ở i cũ bị loại bỏ.
- Các phần tử sau i dịch sang trái đúng một vị trí.
- Không có phần tử logic bị mất ngoài phần tử được xóa.

Kiểm tra bất biến size <= capacity không đủ để chứng minh insert/delete đúng. Cần so sánh nội dung với mô hình tham chiếu hoặc xác minh hậu điều kiện về thứ tự.

## 4. Bất biến của danh sách liên kết

### 4.1. Danh sách liên kết đơn

Với danh sách đơn có head, tail và size:

1. Nếu size bằng 0 thì head và tail đều rỗng.
2. Nếu size lớn hơn 0 thì head và tail đều khác rỗng.
3. tail là node cuối cùng có thể đi tới từ head.
4. tail.next bằng rỗng.
5. Số node đi từ head tới cuối đúng bằng size.
6. Không có chu trình nếu cấu trúc được định nghĩa là danh sách tuyến tính.

Một checker cần phát hiện chu trình trước khi đếm vô hạn. Có thể dùng Floyd tortoise-hare hoặc một tập địa chỉ đã thăm.

~~~text
validate_singly_list(list):
    if list.size == 0:
        assert list.head == null
        assert list.tail == null
        return

    assert list.head != null
    assert list.tail != null
    assert list.tail.next == null
    assert no_cycle_from(list.head)

    count = 0
    node = list.head
    last = null
    while node != null:
        count = count + 1
        last = node
        node = node.next

    assert count == list.size
    assert last == list.tail
~~~

### 4.2. Danh sách liên kết đôi

Ngoài các điều kiện trên, mỗi cặp liên kết phải đối xứng:

- Nếu x.next = y thì y.prev = x.
- Nếu x.prev = y thì y.next = x.
- head.prev = null.
- tail.next = null.

~~~text
validate_doubly_list(list):
    assert (list.size == 0) == (list.head == null)
    assert (list.size == 0) == (list.tail == null)

    if list.size == 0:
        return

    assert list.head.prev == null
    assert list.tail.next == null
    assert no_cycle_from(list.head)

    count = 0
    previous = null
    node = list.head

    while node != null:
        assert node.prev == previous
        if node.next != null:
            assert node.next.prev == node

        previous = node
        node = node.next
        count = count + 1

    assert previous == list.tail
    assert count == list.size
~~~

Checker duyệt từ head phát hiện lỗi ở chiều next/prev. Có thể kiểm tra thêm chiều ngược từ tail để phát hiện tail không thuộc cùng chuỗi hoặc liên kết ngược bị sai.

### 4.3. Kiểm tra thao tác nối và tách

Các thao tác splice, split và remove thường làm thay đổi nhiều con trỏ. Sau mỗi thao tác, kiểm tra:

- Không còn node nào vừa thuộc hai danh sách độc lập, trừ khi cấu trúc cho phép chia sẻ.
- size của mỗi danh sách bằng số node thực tế.
- head/tail của từng danh sách đúng.
- Các node được chuyển vẫn giữ nguyên thứ tự tương đối.
- Node bị xóa không còn được tham chiếu từ danh sách.

Nếu thao tác chuyển node giữa hai danh sách, kiểm tra cả hai cấu trúc sau khi hoàn tất; chỉ kiểm tra danh sách nguồn có thể bỏ sót node bị rơi khỏi cả hai.

## 5. Bất biến của stack và queue

### 5.1. Stack

Với stack cài bằng danh sách liên kết:

- top là node đầu tiên.
- size bằng số node đi được từ top.
- pop chỉ bỏ node top.
- push đặt node mới lên trước top cũ.

Với stack cài bằng mảng:

- 0 <= size <= capacity.
- Phần tử trên đỉnh ở vị trí size - 1 nếu stack không rỗng.
- pop giảm size đúng một và trả về phần tử cũ ở đỉnh.

Hậu điều kiện ngữ nghĩa quan trọng là LIFO. Một checker có thể so sánh chuỗi pop sau một chuỗi push với thứ tự đảo ngược của các giá trị đã push.

### 5.2. Queue vòng

Queue vòng thường có:

- buffer: mảng dung lượng capacity.
- head: vị trí phần tử đầu tiên.
- size: số phần tử logic.

Với capacity lớn hơn 0:

1. 0 <= head < capacity.
2. 0 <= size <= capacity.
3. Phần tử logic thứ k nằm ở (head + k) mod capacity với 0 <= k < size.
4. Front là phần tử logic thứ 0.
5. Back là phần tử logic thứ size - 1 khi queue không rỗng.

~~~text
validate_ring_queue(q):
    if q.capacity == 0:
        assert q.size == 0
        assert q.head == 0
        return

    assert 0 <= q.head < q.capacity
    assert 0 <= q.size <= q.capacity

    for k in 0 .. q.size - 1:
        index = (q.head + k) mod q.capacity
        assert slot_is_initialized(q.buffer, index)

    if q.size == 0:
        assert q.front_is_empty()
    else:
        assert q.front() == q.buffer[q.head]
        back_index = (q.head + q.size - 1) mod q.capacity
        assert q.back() == q.buffer[back_index]
~~~

Nếu triển khai dùng hai chỉ số head/tail mà không có size, cần xác định rõ cách phân biệt rỗng và đầy: dành một ô trống, dùng bộ đếm, hoặc dùng cờ riêng. Checker phải phản ánh đúng quy ước đó.

Nhánh capacity bằng 0 trong ví dụ giả định queue chưa cấp phát dùng head = 0. Nếu triển khai dùng sentinel khác, hãy thay điều kiện bằng quy ước thực tế của nó.

### 5.3. Kiểm tra FIFO

Kiểm tra head, size và index chưa đủ để chứng minh FIFO. Dùng mô hình tham chiếu đơn giản như một danh sách hoặc queue chuẩn:

1. Sinh chuỗi enqueue/dequeue.
2. Thực hiện cùng thao tác trên queue đang kiểm tra và mô hình.
3. So sánh kết quả dequeue, front, size và trạng thái rỗng sau mỗi bước.

Kiểm tra sau từng thao tác giúp xác định chính xác enqueue hoặc dequeue đầu tiên làm sai thứ tự.

## 6. Bất biến của hash table

Hash table có nhiều cách xử lý va chạm. Checker phải phù hợp với cách triển khai.

### 6.1. Chaining

Với mỗi bucket:

- Mọi khóa trong bucket phải được ánh xạ tới bucket đó theo hash function và capacity hiện tại.
- Không có khóa trùng logic nếu map/set không cho phép duplicate.
- Tổng số entry trong mọi bucket bằng count.
- Mỗi entry chỉ xuất hiện một lần.
- Nếu bucket dùng danh sách liên kết, chuỗi node trong bucket không có chu trình.
- Hệ số tải được tính từ count và số bucket, không lấy từ giá trị cache chưa kiểm chứng.

~~~text
validate_chained_hash_table(t):
    if t.bucket_count == 0:
        assert t.count == 0
        return

    total = 0
    seen_keys = empty_set()

    for bucket_index in 0 .. t.bucket_count - 1:
        if t.buckets[bucket_index].uses_linked_nodes:
            assert no_cycle_from(t.buckets[bucket_index].head)
        for entry in t.buckets[bucket_index]:
            assert hash(entry.key) mod t.bucket_count == bucket_index
            assert entry.key not in seen_keys
            add entry.key to seen_keys
            total = total + 1

    assert total == t.count
    if t.caches_load_factor:
        assert abs(t.load_factor - total / t.bucket_count) <= EPSILON
~~~

Nếu triển khai cho phép bảng rỗng có bucket_count bằng 0, checker xử lý riêng trường hợp đó trước phép chia. Load factor là số thực nên nếu được cache, hãy so sánh với sai số phù hợp hoặc so sánh tử/mẫu nguyên thay vì yêu cầu hai số thực bằng tuyệt đối. Nếu hash function có seed hoặc trạng thái, checker phải dùng đúng cấu hình đang áp dụng cho bảng. Khi resize, tất cả entry phải được phân phối lại theo capacity mới.

### 6.2. Open addressing

Open addressing thường có ba trạng thái slot:

- EMPTY: chưa từng có entry trong chuỗi dò hiện tại.
- OCCUPIED: đang chứa entry.
- DELETED: tombstone, entry đã bị xóa nhưng slot vẫn phải giữ dấu để tìm kiếm tiếp tục dò.

Bất biến:

1. Count bằng số slot OCCUPIED.
2. Mỗi khóa logic xuất hiện tối đa một lần.
3. Mọi entry OCCUPIED có thể được tìm thấy bằng đúng probe sequence.
4. Trên đường dò từ vị trí bắt đầu tới slot của entry, không có EMPTY chặn trước nó.
5. DELETED không được xử lý như EMPTY khi tìm kiếm.
6. Bộ đếm tombstone khớp số slot DELETED nếu triển khai lưu bộ đếm đó.

Một checker có thể với mỗi entry OCCUPIED chạy lại lookup theo probe sequence và xác minh nó tìm thấy đúng slot. Không nên chỉ kiểm tra hash(key) mod capacity == slot, vì open addressing cho phép entry nằm ở vị trí dò tiếp theo.

### 6.3. Kiểm tra sau insert, delete và resize

Sau insert:

- Count tăng đúng một nếu khóa chưa tồn tại.
- Nếu khóa đã tồn tại trong map, giá trị được cập nhật nhưng count không tăng.
- Lookup trả về đúng giá trị mới.

Sau delete:

- Count giảm đúng một nếu khóa tồn tại.
- Lookup báo không tìm thấy khóa đã xóa.
- Những khóa nằm sau tombstone trong cùng probe sequence vẫn tìm thấy được.

Sau resize/rehash:

- Mọi khóa cũ vẫn truy cập được.
- Không có khóa trùng hoặc mất.
- Tất cả slot tuân theo probe sequence của capacity mới.
- Count và tombstone count được tính lại chính xác.

## 7. Bất biến của cây tìm kiếm

Với BST chứa khóa phân biệt và quy tắc trái nhỏ hơn, phải lớn hơn:

1. Mọi khóa trong cây con trái nhỏ hơn khóa node.
2. Mọi khóa trong cây con phải lớn hơn khóa node.
3. Không có chu trình.
4. Mỗi node chỉ có một parent trong một cây thông thường.
5. Nếu lưu parent pointer, quan hệ parent/child phải đối xứng.
6. Nếu lưu size hoặc height, metadata phải khớp cây con thực tế.

### 7.1. Kiểm tra thứ tự bằng khoảng giới hạn

Chỉ so sánh node với hai con trực tiếp là chưa đủ. Một node sâu bên trong có thể vi phạm giới hạn của tổ tiên nhưng vẫn lớn hơn cha trực tiếp.

Ví dụ:

~~~text
       10
      /  \
     5    20
         /
        7
~~~

Node 7 nhỏ hơn 20 nên thỏa quan hệ với cha, nhưng nó nằm trong cây con phải của 10 nên vi phạm BST.

Checker dùng khoảng giới hạn kế thừa và một tập visited để phát hiện chu trình hoặc một node bị gắn vào hai vị trí trong cùng một cây:

~~~text
validate_bst(node, lower, upper, visited):
    if node == null:
        return 0

    assert node not in visited
    add node to visited
    assert lower is null or lower < node.key
    assert upper is null or node.key < upper

    left_count = validate_bst(node.left, lower, node.key, visited)
    right_count = validate_bst(node.right, node.key, upper, visited)

    actual_count = 1 + left_count + right_count
    assert node.subtree_size == actual_count
    return actual_count
~~~

Nếu cho phép duplicate, phải định nghĩa nhất quán: duplicate luôn sang trái, luôn sang phải, hoặc lưu multiplicity tại node. Checker cần thay phép so sánh nghiêm ngặt bằng đúng quy tắc đó.

Khi gọi checker từ root, khởi tạo visited là một tập rỗng. Với cây có thể suy biến rất sâu, dùng stack tường minh thay đệ quy để tránh tràn call stack; tập visited vẫn giúp phát hiện chu trình và node dùng chung ngoài quy tắc.

### 7.2. AVL và Red-Black tree

Với AVL:

- Height lưu tại mỗi node phải đúng theo chiều cao tính lại từ hai cây con.
- abs(height(left) - height(right)) <= 1.
- Thứ tự BST vẫn phải đúng.

Với Red-Black tree:

- Root có màu đen.
- Node đỏ không có con đỏ.
- Mọi đường từ node tới lá NIL có cùng black height.
- NIL sentinel tuân theo quy ước màu và liên kết của triển khai.
- Thứ tự BST vẫn phải đúng.

Checker cần tính black height độc lập theo từng đường; chỉ kiểm tra không có hai node đỏ liên tiếp chưa đủ.

### 7.3. Kiểm tra sau rotate

Rotate thay đổi nhiều liên kết nhưng không được thay đổi thứ tự inorder. Sau mỗi thao tác rotate trong chế độ debug:

- Kiểm tra parent/child.
- Kiểm tra không có chu trình.
- Kiểm tra inorder vẫn tăng theo quy tắc khóa.
- Kiểm tra height, size hoặc màu theo loại cây.

Nếu chỉ kiểm tra sau insert/delete hoàn chỉnh, lỗi rotate có thể bị che bởi một bước tiếp theo. Trong giai đoạn phát triển thuật toán cân bằng, kiểm tra ngay sau từng primitive rotate giúp khoanh vùng tốt hơn.

## 8. Bất biến của heap

Với min-heap dạng mảng:

- Các phần tử nằm trong đoạn [0, size).
- Với mọi i lớn hơn 0, khóa cha tại (i - 1) // 2 không lớn hơn khóa tại i.
- Size không vượt capacity.
- Phần tử nhỏ nhất ở gốc nếu heap không rỗng.

~~~text
validate_min_heap(h):
    assert 0 <= h.size <= h.capacity

    for child in 1 .. h.size - 1:
        parent = (child - 1) // 2
        assert h.data[parent] <= h.data[child]
~~~

Sau insert, phần tử mới phải được sift-up tới vị trí hợp lệ. Sau extract-min, phần tử cuối được đưa lên gốc rồi sift-down. Checker heap-order sau thao tác xác minh quan hệ cha-con; kiểm tra hậu điều kiện cần xác minh giá trị trả về là minimum cũ.

Với heap có handle hoặc index map để cập nhật/xóa phần tử tùy ý, cần thêm bất biến giữa handle, vị trí mảng và map phụ. Một heap-order đúng vẫn có thể trả về sai handle nếu index map bị lệch.

## 9. Bất biến của Union-Find

Disjoint Set Union (Union-Find) dùng mảng parent và có thể dùng rank hoặc size:

1. Mỗi chỉ số có parent hợp lệ trong miền [0, n).
2. Quan hệ parent tạo thành các cây có gốc, không có chu trình.
3. Gốc là phần tử có parent[root] = root.
4. Nếu lưu size ở gốc, size bằng số phần tử trong thành phần.
5. Nếu lưu rank, rank tuân theo quy tắc tăng khi hợp hai cây cùng rank; không nhất thiết bằng chiều cao thực sau path compression.
6. Mỗi phần tử có đúng một gốc đại diện.

Checker có thể tìm gốc của mọi phần tử bằng thuật toán không nén đường đi, gom số lượng theo gốc rồi so với size lưu ở root. Không nên gọi find() có path compression trong checker nếu mục tiêu là quan sát trạng thái mà không làm thay đổi nó. Với union by rank, đường đi có độ dài O(log n), nên cách làm đơn giản tốn O(n log n); checker dùng memoization sau khi xác minh không có chu trình có thể tính root cho mọi phần tử trong O(n).

Sau union(a, b):

- Nếu hai phần tử khác thành phần, số thành phần giảm một.
- Nếu đã cùng thành phần, số thành phần không đổi.
- Mọi phần tử thuộc hai thành phần trước đó có cùng root sau union.
- Kích thước thành phần mới bằng tổng hai kích thước cũ nếu có lưu size.

## 10. Bất biến của đồ thị

Đồ thị cần quy ước rõ có hướng hay vô hướng, có trọng số hay không, có cho phép self-loop và cạnh trùng hay không.

### 10.1. Danh sách kề

Với đồ thị có n đỉnh:

- Mỗi đỉnh được định danh trong miền hợp lệ.
- Mỗi đích cạnh phải là đỉnh tồn tại.
- Nếu đồ thị vô hướng, cạnh u-v xuất hiện ở cả danh sách của u và v theo quy ước lưu trữ.
- Nếu đồ thị đơn, không có cạnh trùng và không có self-loop nếu đặc tả cấm.
- Nếu lưu degree, giá trị phải khớp số cạnh thực tế.

Với đồ thị có hướng, không yêu cầu cạnh u-v phải có cạnh v-u. Checker phải tránh áp đặt tính đối xứng sai.

### 10.2. Ma trận kề

Với ma trận n × n:

- Số hàng và cột đều bằng n.
- Mỗi ô biểu diễn đúng trạng thái cạnh theo quy ước.
- Với đồ thị vô hướng, ma trận phải đối xứng.
- Nếu không cho self-loop, đường chéo phải bằng 0 hoặc trạng thái không có cạnh.
- Trọng số phải nằm trong miền hợp lệ; cần phân biệt không có cạnh với cạnh có trọng số 0.

### 10.3. Kiểm tra sau add/remove edge

Sau thêm cạnh:

- Số cạnh tăng theo đúng quy ước đếm một lần hay hai lần trong đồ thị vô hướng.
- Cạnh có thể được tìm thấy từ đầu mút phù hợp.
- Không tạo cạnh trùng nếu cấu trúc không cho phép.
- Degree của các đỉnh liên quan được cập nhật đúng.

Sau xóa cạnh:

- Cạnh không còn xuất hiện.
- Các cạnh khác vẫn giữ nguyên.
- Degree giảm đúng.
- Với đồ thị vô hướng, cả hai bản ghi đối xứng đều bị xóa.

## 11. Bất biến của cấu trúc persistent

Persistent structure giữ nhiều phiên bản cùng tồn tại. Ngoài bất biến nội bộ của từng phiên bản, cần kiểm tra bất biến về chia sẻ:

1. Mỗi phiên bản có gốc xác định.
2. Node đã được công bố không bị sửa tại chỗ.
3. Cập nhật tạo node mới cho vùng thay đổi và chia sẻ vùng không đổi theo quy tắc.
4. Đọc phiên bản cũ sau cập nhật vẫn trả kết quả cũ.
5. Thu hồi node chỉ xảy ra khi không còn phiên bản hoặc reader nào tham chiếu.

Một bài kiểm tra quan trọng:

~~~text
old_snapshot = structure.snapshot()
old_value = query(old_snapshot, key)

new_version = update(old_snapshot, key, new_value)

assert query(old_snapshot, key) == old_value
assert query(new_version, key) == new_value
assert validate(old_snapshot)
assert validate(new_version)
~~~

Nếu giá trị lồng bên trong là mutable, cần xác định snapshot có bất biến sâu hay chỉ bất biến cấu trúc. Checker phải kiểm tra đúng hợp đồng đã chọn.

## 12. Kiểm tra sau mỗi thao tác trong một chuỗi

Một lỗi thường khó tái hiện khi chỉ kiểm tra trạng thái cuối. Nếu chuỗi thao tác gồm 500 bước, thao tác 37 có thể làm sai metadata nhưng thao tác 120 mới khiến chương trình crash.

Mẫu kiểm tra:

~~~text
assert_valid(structure)

for operation in operations:
    expected = reference_model.apply(operation)
    actual = structure.apply(operation)

    assert actual == expected
    assert_valid(structure)
    assert structure.logical_contents() == reference_model.contents()
~~~

Checker sau mỗi thao tác xác định điểm sai đầu tiên. So sánh với reference model kiểm tra ý nghĩa thao tác, còn invariant checker kiểm tra cấu trúc bên trong.

### 12.1. Kiểm tra trước và sau

Trong debug/test, có thể dùng:

~~~text
apply_checked(structure, operation):
    validate(structure)
    before = reference_model.snapshot()

    try:
        result = operation(structure)
    except ExpectedError:
        assert_valid(structure)
        assert structure.logical_contents() == before
        raise

    validate(structure)
    return result
~~~

Việc so sánh trạng thái trước sau khi có lỗi chỉ đúng nếu API hứa thao tác thất bại không làm thay đổi cấu trúc. Nếu API cho phép cập nhật một phần rồi trả lỗi, hợp đồng phải mô tả rõ trạng thái đó; tốt nhất là dùng giao dịch hoặc rollback để tránh trạng thái nửa chừng.

### 12.2. Không chỉ kiểm tra thao tác thành công

Hãy thử:

- Pop trên stack rỗng.
- Dequeue trên queue rỗng.
- Xóa khóa không tồn tại.
- Chèn vào chỉ số âm hoặc vượt size.
- Tạo cạnh với đỉnh không hợp lệ.
- Cập nhật node không thuộc cây.
- Resize khi cấp phát thất bại nếu môi trường cho phép mô phỏng.

Sau lỗi, kiểm tra invariant và trạng thái theo hợp đồng. Một thao tác từ chối đầu vào sai vẫn phải để cấu trúc ở trạng thái hợp lệ.

## 13. Property-based testing và sinh chuỗi thao tác

Property-based testing sinh nhiều đầu vào và chuỗi thao tác thay vì chỉ dùng một số ví dụ viết tay. Mỗi bước thực hiện một thao tác hợp lệ hoặc không hợp lệ có chủ đích, sau đó kiểm tra thuộc tính.

Ví dụ với stack:

~~~text
generate sequence of:
    push(random_value)
    pop()
    peek()

after every operation:
    assert_valid(stack)
    assert stack.contents == reference_stack.contents
~~~

Với queue, sinh enqueue/dequeue; với hash table, sinh put/get/delete; với cây, sinh insert/search/delete; với heap, sinh push/pop-min.

### 13.1. Sinh dữ liệu biên

Phân bố ngẫu nhiên đồng đều có thể bỏ qua các trường hợp quan trọng. Hãy tăng xác suất cho:

- Cấu trúc rỗng và cấu trúc có một phần tử.
- Capacity đúng bằng size.
- Chỉ số đầu và cuối.
- Khóa trùng hoặc giá trị bằng nhau.
- Nhiều va chạm hash.
- Cây lệch nếu không có cân bằng.
- Queue vòng wrap-around.
- Chuỗi insert rồi delete xen kẽ.
- Kích thước sát ngưỡng split, merge hoặc resize.

### 13.2. Shrinking để tìm chuỗi ngắn nhất

Khi một chuỗi 1.000 thao tác làm invariant sai, framework property-based có thể thử loại bỏ thao tác và rút gọn giá trị để tìm chuỗi nhỏ hơn vẫn tái hiện lỗi.

Ví dụ lỗi queue chỉ xảy ra sau:

~~~text
enqueue(A)
enqueue(B)
dequeue()
enqueue(C)
enqueue(D)
dequeue()
~~~

Một chuỗi tối giản dễ đọc và chuyển thành regression test hơn rất nhiều so với log dài. Khi tìm được lỗi, lưu seed và chuỗi thao tác để lỗi không biến mất sau lần chạy tiếp theo.

## 14. Differential testing và mô hình tham chiếu

Differential testing chạy cùng thao tác trên hai triển khai:

- Cấu trúc đang kiểm tra, có thể tối ưu và phức tạp.
- Mô hình tham chiếu đơn giản, dễ tin cậy.

Ví dụ:

| Cấu trúc cần kiểm tra | Mô hình tham chiếu đơn giản |
|---|---|
| Dynamic array | Danh sách chuẩn |
| Stack | Danh sách với push/pop cuối |
| Queue vòng | Danh sách với append/pop đầu |
| Hash table | Map chuẩn |
| BST / AVL | Set hoặc danh sách khóa đã sắp xếp |
| Heap | Danh sách và phép lấy min bằng quét |
| Union-Find | Nhãn thành phần tính lại bằng DFS/BFS trên đồ thị nhỏ |
| Graph adjacency | Set cạnh chuẩn |

Mô hình tham chiếu có thể chậm hơn nhưng dễ kiểm tra. Với dữ liệu nhỏ do test sinh ra, chi phí đó thường chấp nhận được.

Không nên dùng cùng code path hoặc cùng helper nội bộ của cấu trúc đang kiểm tra để tạo kết quả tham chiếu; nếu cùng một lỗi xuất hiện ở cả hai, so sánh sẽ không phát hiện được.

## 15. Metamorphic testing

Đôi khi khó biết đáp án đúng cho một đầu vào lớn. Metamorphic testing kiểm tra quan hệ giữa kết quả của các lần chạy có liên hệ.

Ví dụ:

- Nếu x ban đầu chưa có trong set, chèn x rồi xóa x phải khôi phục tập ban đầu.
- Nếu queue ban đầu rỗng, enqueue một chuỗi rồi dequeue hết phải trả đúng chuỗi đó.
- Với BST có khóa duy nhất, nếu key ban đầu chưa tồn tại, insert rồi delete key phải khôi phục tập khóa.
- Heap sau khi lấy min liên tục phải tạo dãy không giảm.
- Nếu cạnh ban đầu chưa tồn tại và đồ thị không cho cạnh trùng, thêm rồi xóa cạnh đó phải khôi phục tập cạnh ban đầu.
- Tạo snapshot rồi cập nhật phiên bản mới không được đổi kết quả truy vấn trên snapshot cũ.
- Resize hash table không được làm thay đổi tập cặp khóa-giá trị.

Quan hệ cần tính đến duplicate, thứ tự và chính sách lỗi. Ví dụ, insert/delete một khóa trong multiset phải khôi phục multiplicity ban đầu, không chỉ membership.

## 16. Checker nên chạy ở đâu?

Không phải mọi lần cập nhật trong production đều nên chạy checker O(n). Hãy chọn mức kiểm tra theo giai đoạn:

| Môi trường | Cách kiểm tra phù hợp | Mục tiêu |
|---|---|---|
| Phát triển cục bộ | Check trước/sau mọi mutation | Phát hiện lỗi ngay tại thao tác gây ra |
| Unit test | Check mọi bước trong test và so với model | Bao phủ trường hợp biên |
| Property-based test | Sinh chuỗi dài, check mỗi bước, shrink khi lỗi | Tìm tương tác thao tác khó dự đoán |
| Integration test | Check invariant tại ranh giới module hoặc giao dịch | Phát hiện sai lệch giữa các thành phần |
| Production debug build | Sampling hoặc kiểm tra theo ngưỡng | Thu thập dấu hiệu mà không làm chậm mọi request |
| Production thường | Giám sát metric rẻ và kiểm tra định kỳ phù hợp | Phát hiện suy giảm, giới hạn overhead |

Một số invariant rẻ có thể kiểm tra ở production sau mỗi thao tác, ví dụ size <= capacity. Checker duyệt toàn bộ cây hoặc hash table thường chỉ phù hợp với debug, test, tác vụ nền hoặc kiểm tra theo mẫu.

Không nên loại bỏ mọi kiểm tra ở production. Các kiểm tra đầu vào, biên mảng, overflow, quyền sở hữu và lỗi có thể làm hỏng dữ liệu cần được giữ lại theo yêu cầu an toàn của hệ thống.

## 17. Chi phí của invariant checker

Gọi n là số phần tử:

| Checker | Chi phí thường gặp | Ghi chú |
|---|---:|---|
| Mảng động: size/capacity | O(1) | Không xác minh toàn bộ nội dung |
| Mảng động: mọi slot logic đã khởi tạo | O(n) | Cần metadata an toàn để kiểm tra |
| Danh sách liên kết: đếm node và phát hiện chu trình | O(n) | Có thể dùng Floyd O(1) bộ nhớ phụ |
| Danh sách đôi: kiểm tra hai chiều | O(n) | Kiểm tra liên kết ngược và head/tail |
| Queue vòng: kiểm tra chỉ số và size | O(1) | Kiểm tra slot logic đầy đủ tốn O(size) |
| Hash table: đếm slot và kiểm tra probe | O(capacity + n) | Có thể cần chạy lại lookup |
| BST: thứ tự và metadata | O(n) | Duyệt toàn cây |
| Heap: quan hệ cha-con | O(n) | Một lần quét các node |
| Union-Find: parent/rank và size | O(n log n) nếu đi từng parent chain không nén; O(n) nếu memoize root sau khi kiểm tra chu trình | Có thể tính lại thành phần độc lập |
| Đồ thị: kiểm tra mọi cạnh | O(V + E) | Với đồ thị vô hướng cần kiểm tra đối xứng |

Checker có thể dùng thêm bộ nhớ O(n) nếu giữ tập node đã thăm hoặc tập khóa. Floyd phát hiện chu trình danh sách với O(1) bộ nhớ phụ nhưng không cung cấp ngay node trùng đầu tiên. Chọn phương án theo thông tin chẩn đoán cần thiết.

## 18. Kiểm tra invariant trong cấu trúc đồng thời

Một checker chạy song song với mutation có thể đọc các trường ở những thời điểm khác nhau. Ví dụ, người ghi cập nhật next trước rồi cập nhật prev; checker đọc giữa hai thao tác sẽ thấy quan hệ không khớp dù người ghi chưa hoàn tất.

Các cách kiểm tra an toàn:

- Giữ cùng khóa bảo vệ cấu trúc trong suốt lượt validate.
- Validate một snapshot bất biến.
- Dừng mutation trong môi trường test.
- Dùng version counter/seqlock: đọc version trước và sau; nếu đang ghi hoặc version đổi, bỏ kết quả và thử lại theo giao thức an toàn.

Version counter chỉ là một phần của giao thức. Trong ngôn ngữ có data race không được định nghĩa, đọc đồng thời trường không atomic vẫn có thể là hành vi không hợp lệ. Cần dùng primitive đồng bộ được ngôn ngữ hỗ trợ.

Với lock-free structure, checker không được tùy tiện dereference node có thể bị thu hồi. Cần hazard pointer, epoch hoặc cơ chế bảo vệ vòng đời giống như reader thật.

## 19. Ví dụ quy trình: kiểm tra BST sau insert và delete

Giả sử BST lưu khóa duy nhất và có lưu subtree_size tại mỗi node. Ta duy trì hai thành phần:

- validate_bst(root): kiểm tra thứ tự, không chu trình, parent nếu được lưu và subtree_size.
- reference_set: tập chuẩn lưu các khóa logic.

Khi gọi checker từ root, khởi tạo visited là một tập rỗng. Nếu BST không lưu subtree_size, bỏ phép so sánh metadata tương ứng.

Ở ví dụ này, validate_bst(root) là hàm bao; nó gọi hàm đệ quy ở phần trước với lower/upper không giới hạn và visited rỗng.

~~~text
insert_checked(tree, reference_set, key):
    assert validate_bst(tree.root)

    tree.insert(key)
    reference_set.add(key)

    assert validate_bst(tree.root)
    assert inorder(tree.root) == sorted(reference_set)
    assert tree.size == reference_set.size

delete_checked(tree, reference_set, key):
    assert validate_bst(tree.root)

    expected_found = key in reference_set
    result = tree.delete(key)

    if expected_found:
        reference_set.remove(key)

    assert result == expected_found
    assert validate_bst(tree.root)
    assert inorder(tree.root) == sorted(reference_set)
    assert tree.size == reference_set.size
~~~

Nếu insert hoặc delete dùng rotation, có thể gọi checker cục bộ sau mỗi rotation trong debug. Checker toàn cây sau thao tác vẫn cần thiết để xác minh metadata và thứ tự toàn cục.

Đối với cây lớn, validate O(n) sau từng thao tác làm test chậm. Có thể dùng cây nhỏ trong property test, kiểm tra cục bộ trong unit test rotation và chạy checker toàn cây theo chu kỳ ở test tích hợp.

## 20. Checklist thiết kế trước khi viết checker

Với mỗi cấu trúc, ghi lại:

1. Trạng thái logic được biểu diễn là gì?
2. Các trường metadata nào được lưu và trường nào có thể tính lại?
3. Điều kiện nào phải đúng ở mọi trạng thái ổn định?
4. Điều kiện nào chỉ đúng sau khi thao tác hoàn tất?
5. Tiền điều kiện của từng thao tác là gì?
6. Khi thao tác lỗi, trạng thái có được giữ nguyên không?
7. Có aliasing hoặc chia sẻ node giữa nhiều cấu trúc/phiên bản không?
8. Checker có thể độc lập với code cập nhật đến mức nào?
9. Chi phí thời gian và bộ nhớ của checker là bao nhiêu?
10. Checker chạy ở debug, test, production hay nhiều môi trường với mức khác nhau?

Hãy viết invariant thành các câu có thể kiểm tra được. “Cây cân bằng” quá mơ hồ; cần nói chính xác chênh lệch chiều cao tối đa là bao nhiêu, metadata height được tính thế nào và quy tắc duplicate ra sao.

## 21. Những lỗi thường gặp khi kiểm chứng

### Chỉ kiểm tra trạng thái cuối

Một lỗi có thể được thao tác sau che lấp hoặc chỉ phát tác nhiều bước sau. Hãy kiểm tra sau từng mutation trong test để tìm bước sai đầu tiên.

### Chỉ kiểm tra metadata

Nếu size và count cùng bị cập nhật sai theo một cách, chúng có thể khớp nhau nhưng không khớp số node thực. Hãy tính lại từ dữ liệu nền.

### Kiểm tra cục bộ nhưng bỏ qua giới hạn toàn cục

BST có thể đúng với cha trực tiếp nhưng sai giới hạn từ tổ tiên. Checker cần truyền lower/upper bound hoặc dùng inorder.

### Checker dùng lại chính logic có lỗi

Nếu validator và updater cùng dùng hàm tính index sai, chúng có thể cùng xác nhận trạng thái hỏng. Hãy dùng mô hình tham chiếu hoặc cách tính độc lập.

### Không kiểm tra trạng thái sau exception

Một thao tác thất bại do đầu vào không hợp lệ hoặc cấp phát lỗi vẫn có thể để lại node rơi rụng, count sai hoặc liên kết một nửa. Xác minh hợp đồng failure atomicity.

### Checker quan sát cấu trúc đang bị ghi

Kết quả có thể là false positive hoặc gây data race. Dùng khóa, snapshot hoặc giao thức version an toàn.

### Bỏ qua vòng đời con trỏ

Checker duyệt node đã bị giải phóng có thể gây lỗi nghiêm trọng hơn lỗi đang tìm. Bảo vệ memory reclamation trước khi kiểm tra.

### Dùng checker toàn phần ở đường nóng

Một lượt O(n) sau mỗi insert O(log n) có thể làm chi phí test hoặc production tăng thành O(n) cho mỗi thao tác. Hãy phân tầng kiểm tra và đo overhead.

## 22. Bài tập tự kiểm tra

### Bài 1

Một danh sách liên kết đôi có head, tail và size. Hãy nêu ít nhất năm invariant cần kiểm tra.

**Đáp án:** Empty tương đương head/tail đều null; non-empty có cả hai; head.prev null; tail.next null; quan hệ next.prev và prev.next đối xứng; không có chu trình trong danh sách tuyến tính; số node duyệt được bằng size; node cuối khi duyệt từ head là tail.

### Bài 2

Một BST có node 10, con phải 20 và con trái của 20 là 7. Vì sao kiểm tra từng cặp cha-con chưa đủ?

**Đáp án:** 7 nhỏ hơn cha 20 nhưng vẫn nằm trong cây con phải của 10, nên vi phạm giới hạn toàn cục. Checker phải truyền lower/upper bound từ tổ tiên hoặc kiểm tra inorder tăng theo quy tắc duplicate.

### Bài 3

Trong open-addressing hash table, vì sao không được xem tombstone như slot EMPTY?

**Đáp án:** Một khóa có thể nằm sau tombstone trên probe sequence. Nếu lookup dừng ở tombstone như EMPTY, khóa đó trở nên không thể tìm thấy dù vẫn còn trong bảng.

### Bài 4

Queue vòng có capacity 8, head = 6, size = 4. Những slot nào đang chứa phần tử logic?

**Đáp án:** Các vị trí (6 + k) mod 8 với k = 0, 1, 2, 3, tức 6, 7, 0, 1 theo thứ tự FIFO.

### Bài 5

Một heap thỏa quan hệ cha nhỏ hơn hoặc bằng con sau insert. Điều đó đã đủ chứng minh insert trả về đúng trạng thái không?

**Đáp án:** Chưa. Cần kiểm tra size tăng đúng, phần tử mới được thêm đúng một lần, không mất phần tử cũ và cấu trúc sau thao tác biểu diễn đúng multiset đầu vào. Khi extract-min, cần kiểm tra giá trị trả về là minimum cũ.

### Bài 6

Vì sao checker cho đồ thị vô hướng phải kiểm tra cạnh xuất hiện ở cả hai danh sách kề?

**Đáp án:** Biểu diễn danh sách kề thường lưu mỗi cạnh u-v ở cả u và v. Nếu chỉ có một phía, cấu trúc mất tính đối xứng và thuật toán duyệt có thể cho kết quả sai.

### Bài 7

Một thao tác insert ném exception sau khi đã nối node mới nhưng trước khi tăng size. Nên kiểm tra điều gì?

**Đáp án:** Kiểm tra invariant ngay sau lỗi: số node có khớp size không, head/tail và liên kết có đúng không, nội dung logic có thay đổi không. Nếu hợp đồng yêu cầu failure atomicity, trạng thái phải giống trước thao tác; nếu không, phải xác định và phục hồi trạng thái hợp lệ theo hợp đồng.

### Bài 8

Tại sao một checker O(n) sau mỗi thao tác có thể không phù hợp trong production?

**Đáp án:** Với m thao tác, chi phí có thể thành O(mn) nếu kích thước cấu trúc xấp xỉ n. Nên dùng kiểm tra O(1) rẻ trên đường nóng, checker toàn phần trong test/debug hoặc chạy định kỳ theo mẫu.

## 23. Ghi nhớ

Bất biến mô tả điều kiện phải đúng ở mọi trạng thái ổn định hợp lệ. Mỗi thao tác cập nhật cần giữ bất biến, thỏa hậu điều kiện và có chính sách rõ ràng khi thất bại. Checker tốt kiểm tra từ dữ liệu nền, phát hiện liên kết sai, chu trình, phần tử mất/trùng và metadata không khớp; nó độc lập đủ với logic cập nhật để tránh lặp lại cùng một lỗi.

Hãy kiểm tra sau từng thao tác trong debug và test, kết hợp invariant checker với mô hình tham chiếu, property-based testing, differential testing và metamorphic testing. Xác định đúng invariant cho mảng, danh sách, stack, queue, hash table, cây, heap, Union-Find và đồ thị. Với cấu trúc đồng thời hoặc persistent, cần kiểm tra trên snapshot nhất quán và bảo vệ vòng đời node. Chọn mức kiểm tra theo chi phí O(1), O(n) hoặc O(V + E) để phát hiện lỗi sớm mà vẫn giữ hiệu năng phù hợp với môi trường chạy.
