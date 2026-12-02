# Danh sách bất biến và dùng chung phần đuôi

Danh sách liên kết bất biến là danh sách mà các nút đã được tạo không bị sửa giá trị hoặc thay đổi liên kết next. Khi cần cập nhật, chương trình tạo các nút mới cho phần thay đổi và có thể dùng lại những nút cũ không đổi. Nhờ vậy, nhiều phiên bản danh sách có thể cùng trỏ tới một phần đuôi mà vẫn giữ trạng thái độc lập.

Kỹ thuật này đặc biệt hiệu quả với danh sách liên kết đơn khi thao tác thường gặp là thêm hoặc bỏ phần tử ở đầu. Thêm đầu chỉ cần tạo một nút mới trỏ tới đầu cũ, tốn O(1) thời gian và O(1) bộ nhớ mới. Các phiên bản trước vẫn giữ nguyên vì nút cũ không bị sửa.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. Danh sách bất biến là ví dụ trực quan về cách kết hợp danh sách liên kết với tính bất biến và chia sẻ cấu trúc để quản lý nhiều trạng thái.

## 1. Cấu tạo của danh sách liên kết bất biến

Một nút của danh sách liên kết đơn có hai trường:

- **value:** giá trị của phần tử.
- **next:** tham chiếu tới nút tiếp theo hoặc null nếu đây là nút cuối.

Trong danh sách bất biến, hai trường này được thiết lập khi tạo nút và không thay đổi sau đó. Một danh sách được biểu diễn bằng tham chiếu tới nút đầu, thường gọi là head.

~~~text
Node(value, next)

head
  |
  v
[10 | *] -> [20 | *] -> [30 | null]
~~~

Danh sách rỗng có head = null. Danh sách có một phần tử có một nút mà next = null. Vì các nút không đổi, tham chiếu tới head đủ để xác định toàn bộ nội dung và thứ tự của danh sách.

### 1.1. Bất biến của nút

Sau khi một nút được tạo:

1. Giá trị của nút không bị gán lại.
2. Tham chiếu next không bị thay đổi.
3. Mọi nút có thể đi tới từ head đều tuân theo cùng quy tắc.
4. Danh sách là một chuỗi hữu hạn kết thúc bằng null, không có liên kết vòng nếu cấu trúc được định nghĩa là danh sách đơn thông thường.

Một thao tác cập nhật phải trả về một head mới. Nó không được thay đổi các nút đã được dùng bởi danh sách hiện có.

### 1.2. Bất biến của cấu trúc khác với bất biến của giá trị được lưu

Nếu value là số nguyên hoặc chuỗi bất biến, việc giữ nguyên trường value thường đủ để phiên bản cũ giữ nguyên nội dung. Nhưng nếu value là tham chiếu tới một đối tượng mutable, nút bất biến vẫn có thể trỏ tới một đối tượng bị thay đổi từ bên ngoài.

Ví dụ, hai phiên bản cùng chứa tham chiếu tới một đối tượng User. Nếu một nơi khác sửa User.name, cả hai phiên bản khi đọc tên đều thấy giá trị mới. Muốn snapshot giữ nguyên cả dữ liệu lồng bên trong, cần dùng giá trị bất biến, sao chép đối tượng, hoặc áp dụng chính sách quản lý trạng thái lồng phù hợp. Bất biến nông của nút không tự động làm toàn bộ đồ thị đối tượng bất biến.

## 2. Chia sẻ phần đuôi giữa nhiều phiên bản

Giả sử phiên bản V0 là:

~~~text
V0 -> [10] -> [20] -> [30] -> null
~~~

Thêm 5 vào đầu bằng cách tạo một nút mới:

~~~text
V1 -> [5] ----+
              |
              v
             [10] -> [20] -> [30] -> null
              ^
              |
V0 -----------+
~~~

V0 và V1 cùng trỏ tới nút chứa 10, rồi cùng đi qua các nút 20 và 30. Phần đuôi [10] -> [20] -> [30] chỉ được lưu một lần trong bộ nhớ. V1 có thêm một nút mới ở đầu.

Ta có thể tạo một nhánh khác từ V0:

~~~text
V2 -> [7] ----+
              |
              v
             [10] -> [20] -> [30] -> null
              ^
              |
V0 -----------+
~~~

Ba phiên bản V0, V1 và V2 cùng dùng chung phần đuôi. Việc tạo V2 không phụ thuộc vào V1 và cũng không thay đổi V0.

### 2.1. Vì sao việc chia sẻ an toàn?

Chia sẻ chỉ an toàn khi mọi bên đều coi các nút dùng chung là chỉ đọc. Nếu V1 sửa next của nút 10 để nối sang một nút khác, V0 cũng nhìn thấy liên kết mới vì cả hai đang tham chiếu cùng một đối tượng. Điều đó phá vỡ tính độc lập của phiên bản.

Vì vậy, quy tắc quan trọng là: **không sửa nút đã được chia sẻ; tạo nút mới và nối nó vào phiên bản mới**. Các phiên bản có thể chia sẻ tham chiếu, nhưng không chia sẻ quyền sửa đổi.

## 3. Các thao tác cơ bản

### 3.1. Thêm phần tử vào đầu

Thêm đầu (cons hoặc push-front) tạo nút mới có next trỏ tới đầu hiện tại:

~~~text
push_front(head, value):
    return Node(value, head)
~~~

Ví dụ:

~~~text
old = [20] -> [30] -> null
new = push_front(old, 10)

old: [20] -> [30] -> null
new: [10] -> [20] -> [30] -> null
~~~

Thao tác tạo một nút và không duyệt danh sách:

- Thời gian: O(1).
- Bộ nhớ mới: O(1) nút.
- Phiên bản cũ: giữ nguyên.

Đây là lý do danh sách bất biến thường được dùng để cài đặt stack bất biến: push thêm đầu, pop trả về phần đuôi.

### 3.2. Bỏ phần tử đầu

Nếu danh sách không rỗng, bỏ đầu chỉ trả về head.next:

~~~text
pop_front(head):
    if head == null:
        return EMPTY
    return (head.value, head.next)
~~~

Không cần xóa nút cũ ngay. Phiên bản mới bỏ qua nút đầu, còn phiên bản cũ vẫn tham chiếu nút đó. Khi không còn phiên bản nào sử dụng nút, bộ quản lý bộ nhớ mới có thể thu hồi nó.

Thao tác bỏ đầu tốn O(1) thời gian và không cần tạo nút mới. Nếu cần trả về cả giá trị đầu và danh sách còn lại, kết quả là cặp (head.value, head.next).

### 3.3. Đọc phần tử ở vị trí i

Danh sách liên kết không có truy cập chỉ số trực tiếp. Để đọc phần tử ở vị trí i, cần đi qua i liên kết:

~~~text
get(head, i):
    node = head
    repeat i times:
        if node == null:
            return OUT_OF_RANGE
        node = node.next

    if node == null:
        return OUT_OF_RANGE
    return node.value
~~~

Chi phí thời gian là O(i), tối đa O(n) nếu đọc phần tử cuối trong danh sách n nút. Chia sẻ phần đuôi không biến danh sách liên kết thành mảng; truy cập theo chỉ số vẫn cần duyệt.

## 4. Cập nhật phần tử ở giữa danh sách

Giả sử cần thay giá trị ở vị trí i bằng newValue. Các nút trước i phải được tạo lại để liên kết của phiên bản mới dẫn tới nút được cập nhật. Phần đuôi sau vị trí i có thể được chia sẻ.

Ví dụ:

~~~text
V0: [10] -> [20] -> [30] -> [40] -> null
                         ^
                    cập nhật vị trí 2

V1: [10'] -> [20'] -> [99] -> [40] -> null
                         ^
                    đuôi [40] được chia sẻ
~~~

Một thuật toán tạo phiên bản mới:

~~~text
set(head, i, newValue):
    if i < 0:
        return INVALID_INDEX

    if head == null:
        return OUT_OF_RANGE

    if i == 0:
        return Node(newValue, head.next)

    newNext = set(head.next, i - 1, newValue)
    if newNext is OUT_OF_RANGE:
        return OUT_OF_RANGE

    return Node(head.value, newNext)
~~~

Mỗi khung đệ quy tạo lại một nút trên tiền tố; khi tới vị trí i, tạo nút mang giá trị mới và trỏ tới phần đuôi cũ. Với chỉ số hợp lệ i:

- Thời gian: O(i + 1).
- Bộ nhớ mới: O(i + 1) nút.
- Phần đuôi sau vị trí i: được chia sẻ.
- Phiên bản cũ: không thay đổi.

Triển khai lặp có thể dùng một bộ đệm tạm lưu các giá trị của tiền tố, sau đó dựng lại tiền tố theo thứ tự ngược. Cách này tránh giới hạn độ sâu đệ quy nhưng vẫn cần O(i) bộ nhớ tạm hoặc O(i) nút mới.

## 5. Nối hai danh sách và giới hạn của chia sẻ

Giả sử cần nối danh sách A vào trước danh sách B:

~~~text
A: [1] -> [2] -> null
B: [8] -> [9] -> null

result: [1] -> [2] -> [8] -> [9] -> null
~~~

Vì nút cuối của A bất biến, ta không thể sửa next của nó để trỏ sang B. Cách làm persistent là sao chép các nút của A và cho nút cuối mới trỏ tới đầu B:

~~~text
concat(A, B):
    if A == null:
        return B

    prefix = copy all values from A
    return rebuild prefix with its last node pointing to B
~~~

Nếu A có p phần tử, nối theo cách này tốn O(p) thời gian và O(p) nút mới. Toàn bộ B được chia sẻ. A và B ban đầu đều không đổi.

Điều này cho thấy hướng chia sẻ có ý nghĩa: ta có thể chia sẻ phần đuôi, nhưng không thể nối thêm vào cuối một chuỗi đã bất biến mà không tạo lại đường dẫn từ đầu tới điểm nối. Nếu ứng dụng thường xuyên nối hai đầu hoặc thêm cuối, một cấu trúc khác như finger tree, rope, vector phân nhánh hoặc danh sách có đuôi mutable được quản lý riêng có thể phù hợp hơn.

### 5.1. Đảo ngược danh sách

Đảo ngược một danh sách bất biến bằng cách thêm lần lượt các phần tử vào đầu một danh sách mới:

~~~text
reverse(head):
    result = null
    node = head
    while node != null:
        result = Node(node.value, result)
        node = node.next
    return result
~~~

Thao tác tạo n nút mới và tốn O(n) thời gian, O(n) bộ nhớ mới. Không thể đảo ngược bằng cách đổi các liên kết next của nút cũ vì những nút đó có thể đang được nhiều phiên bản dùng chung.

## 6. Chia sẻ đuôi và các thao tác biến đổi

Không phải mọi thao tác trên danh sách đều có cùng mức chia sẻ:

| Thao tác | Cách tạo phiên bản mới | Phần được chia sẻ | Chi phí điển hình |
|---|---|---|---|
| Thêm đầu | Tạo một nút mới trỏ tới head cũ | Toàn bộ danh sách cũ | O(1) thời gian, O(1) nút |
| Bỏ đầu | Trả về head.next | Toàn bộ phần đuôi | O(1), không tạo nút |
| Cập nhật vị trí i | Tạo lại tiền tố và nút thay thế | Phần sau i | O(i) thời gian và nút mới |
| Nối A trước B | Sao chép A, cho đuôi mới trỏ tới B | Toàn bộ B | O(length(A)) |
| Đảo ngược | Dựng danh sách mới theo thứ tự ngược | Thường không chia sẻ nút | O(n) |
| Duyệt | Đọc lần lượt từ head | Không tạo phiên bản | O(n) |

Với một thao tác lọc, chương trình chỉ cần tạo nút cho các phần tử được giữ lại. Một triển khai có thể tối ưu để dùng lại một hậu tố nếu phát hiện từ một điểm nào đó trở đi toàn bộ phần còn lại được giữ nguyên theo đúng thứ tự. Tuy nhiên, nếu điều kiện lọc có thể loại phần tử ở bất kỳ vị trí nào, không thể mặc định rằng toàn bộ hậu tố sẽ được chia sẻ.

## 7. Danh sách bất biến như một stack persistent

Stack có hai thao tác chính:

- push(x): thêm x vào đỉnh.
- pop(): lấy phần tử ở đỉnh và chuyển sang stack còn lại.

Danh sách liên kết bất biến cài đặt trực tiếp các thao tác này:

~~~text
push(stack, x):
    return Node(x, stack)

pop(stack):
    if stack == null:
        return EMPTY
    return (stack.value, stack.next)
~~~

Ví dụ:

~~~text
S0 = empty
S1 = push(S0, "A")   // A
S2 = push(S1, "B")   // B -> A
S3 = push(S1, "C")   // C -> A
~~~

S2 và S3 đều được tạo từ S1 nhưng là hai nhánh độc lập:

~~~text
          S2: [B] --+
                   |
S1: [A] <----------+
       ^
       |
          S3: [C] --+
~~~

Thực tế, S2 và S3 cùng trỏ tới nút A. Thêm phần tử vào một nhánh không ảnh hưởng nhánh còn lại. push O(1), pop O(1), và mỗi thao tác push chỉ tạo một nút.

## 8. Chi phí bộ nhớ và vòng đời nút

Giả sử một danh sách gốc có n nút. Ta tạo u phiên bản mới, mỗi phiên bản thêm một phần tử vào đầu. Nếu mọi phiên bản còn được giữ, tổng số nút là:

~~~text
total_nodes = n + u
~~~

Không cần có u bản sao đầy đủ của n phần tử. Phần đuôi gốc chỉ tồn tại một lần và được nhiều phiên bản tham chiếu.

Nếu mỗi phiên bản cập nhật một vị trí i, mỗi cập nhật tạo khoảng i + 1 nút mới. Tổng số nút phụ thuộc tổng chiều dài các tiền tố bị sao chép:

~~~text
O(n + sum(i_j + 1))
~~~

trong đó i_j là chỉ số cập nhật ở lần j. Với các cập nhật gần cuối danh sách, lượng nút mới có thể lớn. Vì thế, chia sẻ cấu trúc tiết kiệm đáng kể nhất khi thao tác thay đổi phần đầu hoặc một phần nhỏ của cấu trúc.

### 8.1. Khi nào nút có thể được thu hồi?

Một nút dùng chung chỉ được thu hồi khi không còn phiên bản hoặc nút khác tham chiếu tới nó. Cách quản lý phụ thuộc ngôn ngữ và môi trường:

- **Garbage collector:** lần theo các gốc còn sống và thu hồi nút không thể truy cập.
- **Reference counting:** giải phóng nút khi số tham chiếu về 0.
- **Arena:** giải phóng cả nhóm nút khi mọi phiên bản trong nhóm hết vòng đời.

Danh sách đơn bất biến không có chu trình nếu tuân theo cấu trúc chuẩn, nên reference counting có thể quản lý đơn giản hơn đồ thị đối tượng có chu trình. Tuy vậy, bộ đếm tham chiếu vẫn cần cập nhật an toàn trong môi trường nhiều luồng.

### 8.2. Giữ một phiên bản cũ có thể giữ cả phần đuôi lớn

Giả sử một phiên bản cũ chỉ còn một nút đầu nhưng nút đó trỏ tới một đuôi dài một triệu phần tử. Chừng nào phiên bản cũ còn được tham chiếu, toàn bộ đuôi vẫn có thể còn sống. Do đó, giữ lịch sử phiên bản có chi phí bộ nhớ gián tiếp; cần xác định phiên bản nào phải được giữ và khi nào có thể bỏ tham chiếu.

## 9. Dùng chung danh sách trong môi trường nhiều luồng

Vì các nút bất biến, nhiều luồng có thể duyệt cùng một danh sách mà không cần khóa để bảo vệ từng trường value hoặc next. Một luồng có thể tạo phiên bản mới bằng cách cấp phát các nút riêng, trong khi các luồng khác tiếp tục đọc phiên bản cũ.

Tuy nhiên, việc công bố tham chiếu tới phiên bản mới vẫn cần cơ chế đồng bộ. Một mẫu phổ biến:

1. Luồng ghi tạo danh sách mới mà không sửa các nút cũ.
2. Sau khi dựng xong, luồng ghi công bố head mới bằng thao tác nguyên tử hoặc dưới khóa.
3. Luồng đọc lấy một head ổn định rồi duyệt các nút bất biến.
4. Bộ quản lý bộ nhớ chỉ thu hồi các nút cũ khi chắc chắn không còn luồng nào sử dụng.

Bất biến giúp giảm tranh chấp khi đọc, nhưng không tự giải quyết mọi vấn đề đồng thời. Vẫn phải quản lý an toàn tham chiếu gốc, vòng đời nút và thứ tự công bố.

## 10. So sánh danh sách bất biến với danh sách mutable

| Tiêu chí | Danh sách bất biến | Danh sách mutable |
|---|---|---|
| Thêm đầu | O(1), tạo một nút | O(1), sửa head và liên kết |
| Bỏ đầu | O(1), trả về đuôi | O(1), cập nhật head |
| Cập nhật giữa | Sao chép tiền tố tới vị trí thay đổi | Sửa nút tại chỗ nếu có tham chiếu |
| Giữ phiên bản cũ | Tự nhiên nhờ các nút không đổi | Cần snapshot, log hoặc sao chép |
| Chia sẻ giữa phiên bản | An toàn nếu không sửa nút dùng chung | Dễ gây thay đổi ngoài ý muốn nếu alias |
| Bộ nhớ | Có thể chia sẻ, nhưng tăng theo số nút mới và phiên bản còn sống | Thường chỉ lưu một chuỗi nút hiện tại |
| Đọc đồng thời | Nút bất biến thuận tiện cho nhiều người đọc | Cần đồng bộ nếu có cập nhật đồng thời |
| Thêm cuối | Thường phải sao chép tiền tố | O(1) nếu có tail pointer |

Danh sách mutable phù hợp khi một trạng thái hiện tại được cập nhật thường xuyên và không cần lịch sử. Danh sách bất biến phù hợp khi cần nhiều phiên bản, chia nhánh trạng thái hoặc chia sẻ dữ liệu giữa các tác vụ đọc.

## 11. Các lỗi thường gặp

### Sửa liên kết của nút dùng chung

Nếu hai phiên bản cùng tham chiếu nút 20 và một phiên bản sửa next của nút đó, phiên bản kia cũng thay đổi. Hãy tạo nút thay thế cho đường dẫn bị ảnh hưởng và giữ nguyên nút cũ.

### Nhầm bất biến nông với bất biến sâu

Nút không đổi không có nghĩa đối tượng mà nó trỏ tới cũng không đổi. Nếu cần snapshot sâu, phải quản lý cả giá trị lồng bên trong.

### Cho rằng mọi cập nhật đều O(1)

Thêm đầu và bỏ đầu là O(1), nhưng cập nhật vị trí i cần duyệt và sao chép tiền tố, còn nối hai danh sách phải tạo lại phần bên trái. Hãy phân tích theo vị trí thay đổi và phần được chia sẻ.

### Giữ phiên bản không cần thiết

Một gốc cũ có thể giữ sống một đuôi rất dài. Hãy bỏ tham chiếu tới phiên bản khi không còn cần truy vấn lịch sử và theo dõi lượng bộ nhớ do các phiên bản còn sống giữ lại.

### Dùng danh sách cho truy cập chỉ số dày đặc

Nếu ứng dụng liên tục đọc hoặc cập nhật phần tử theo chỉ số, danh sách liên kết có chi phí duyệt O(n). Mảng hoặc persistent vector có thể phù hợp hơn tùy nhu cầu giữ phiên bản.

## 12. Khi nào nên chọn danh sách bất biến?

Danh sách bất biến là lựa chọn phù hợp khi:

- Thao tác thêm hoặc bỏ đầu diễn ra thường xuyên.
- Cần giữ lại các trạng thái trước để undo, redo hoặc tạo nhánh.
- Nhiều phiên bản có chung phần đuôi và có thể tiết kiệm bộ nhớ nhờ chia sẻ.
- Cần cấu trúc stack đơn giản, an toàn cho nhiều người đọc.
- Giá trị trong nút là bất biến hoặc có chính sách quản lý riêng.

Nên cân nhắc cấu trúc khác khi thao tác chính là thêm cuối, truy cập theo chỉ số, cập nhật nhiều vị trí rải rác hoặc cần duyệt ngẫu nhiên. Persistent vector, cây phân nhánh hoặc rope có thể cung cấp cách chia sẻ phù hợp hơn cho những mẫu thao tác đó.

## 13. Ghi nhớ

Danh sách bất biến không sửa các nút đã tạo. Khi thêm đầu, nó tạo một nút mới trỏ tới head cũ; khi cập nhật ở giữa, nó tạo lại tiền tố bị ảnh hưởng và có thể chia sẻ phần đuôi không đổi. Nhờ vậy, nhiều phiên bản có thể cùng sử dụng một phần đuôi mà vẫn giữ trạng thái riêng.

Thêm đầu và bỏ đầu có chi phí O(1); cập nhật vị trí i và nối một danh sách trước danh sách khác thường cần O(i) hoặc O(length(prefix)) nút mới; đảo ngược cần dựng danh sách mới O(n). Hãy bảo vệ bất biến của nút, hiểu giới hạn của chia sẻ, quản lý vòng đời các gốc phiên bản và chọn danh sách bất biến khi mẫu cập nhật thực sự phù hợp.
