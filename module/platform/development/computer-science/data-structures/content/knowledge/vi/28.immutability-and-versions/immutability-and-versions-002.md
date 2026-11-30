# Cấu trúc bền vững (persistent): giữ phiên bản cũ sau cập nhật

Trong một cấu trúc dữ liệu thông thường, thao tác cập nhật thường sửa trực tiếp trạng thái hiện tại. Sau khi thay một giá trị trong mảng hoặc chèn một nút vào cây, trạng thái trước đó không còn truy cập được nếu ta không tự sao chép nó. **Cấu trúc dữ liệu bền vững (persistent data structure)** cho phép giữ lại các phiên bản cũ sau cập nhật. Mỗi lần thay đổi tạo ra một phiên bản mới, còn những phiên bản trước vẫn có thể được đọc và sử dụng.

Để làm được điều đó mà không sao chép toàn bộ cấu trúc ở mỗi lần cập nhật, nhiều cấu trúc persistent dùng **chia sẻ cấu trúc (structural sharing)**: chỉ tạo mới các nút hoặc đoạn dữ liệu bị ảnh hưởng, còn những phần không đổi được dùng chung giữa các phiên bản. Cách làm này kết hợp tính bất biến của nút với việc quản lý nhiều gốc phiên bản.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Cấu trúc persistent là ứng dụng quan trọng của cây, danh sách và tư duy bất biến: nó giúp quản lý lịch sử trạng thái mà vẫn kiểm soát chi phí sao chép.

## 1. Persistent có nghĩa gì?

Một cấu trúc dữ liệu được gọi là persistent khi thao tác cập nhật trả về một phiên bản mới và các phiên bản trước vẫn còn hợp lệ để truy vấn. Từ “persistent” ở đây nói về **khả năng tồn tại của nhiều phiên bản trong bộ nhớ hoặc trong mô hình dữ liệu**, không đồng nghĩa với việc dữ liệu đã được ghi bền vững xuống đĩa khi mất điện.

Ví dụ, xét một danh sách liên kết chứa:

~~~text
V0: 10 -> 20 -> 30 -> null
~~~

Thêm phần tử 5 vào đầu danh sách tạo phiên bản mới:

~~~text
V1: 5 -> 10 -> 20 -> 30 -> null
~~~

Phiên bản V0 vẫn bắt đầu bằng 10. V1 dùng nút mới chứa 5, còn phần đuôi 10 -> 20 -> 30 được chia sẻ với V0. Cả hai phiên bản đều có thể được duyệt độc lập.

Với cấu trúc mutable thông thường, nếu ta thay đổi con trỏ đầu danh sách hoặc sửa liên kết trực tiếp, V0 có thể bị thay đổi theo. Với cấu trúc persistent, các nút đã được chia sẻ không bị sửa tại chỗ.

### 1.1. Bất biến và phiên bản

Hai nguyên tắc nền tảng:

- **Bất biến của nút:** sau khi một nút được tạo và đưa vào một phiên bản, các trường của nút không bị sửa trực tiếp.
- **Gốc phiên bản:** mỗi phiên bản có một tham chiếu gốc riêng. Gốc xác định toàn bộ trạng thái có thể truy cập trong phiên bản đó.

Một phiên bản mới có thể trỏ tới các nút mới và các nút cũ được chia sẻ. Chỉ cần giữ gốc của phiên bản cũ, toàn bộ dữ liệu có thể truy cập từ gốc đó vẫn được bảo toàn.

## 2. Chia sẻ cấu trúc thay vì sao chép toàn bộ

Giả sử cây tìm kiếm nhị phân ban đầu có gốc 8, con trái 3, con phải 10. Ta chèn khóa 4. Đường tìm kiếm đi từ 8 sang trái tới 3, sang phải tới 6, rồi tới vị trí con trái của 6. Thuật toán tạo bản sao của các nút trên đường đi, cập nhật liên kết trong các bản sao, và giữ nguyên những cây con không bị ảnh hưởng.

Ví dụ với cây ban đầu:

~~~text
Phiên bản V0
        8
       / \
      3   10
     / \
    1   6
~~~

Sau khi chèn 4:

~~~text
Phiên bản V1
        8'
       /  \
      3'   10
     / \
    1   6'
       /
      4
~~~

Các nút 8, 3 và 6 trên đường cập nhật được tạo phiên bản mới (ký hiệu dấu phẩy). Nút 10 và nút 1 không thay đổi nên có thể được chia sẻ với V0. Cây V0 vẫn giữ nguyên cấu trúc ban đầu.

### 2.1. Path copying

Kỹ thuật tạo bản sao cho các nút trên đường cập nhật được gọi là **path copying**:

1. Tìm đường đi từ gốc tới vị trí cần cập nhật.
2. Tạo nút mới thay cho nút cuối đường đi.
3. Đi ngược lên đường đi, tạo bản sao mỗi nút cha với một liên kết trỏ tới nút con mới.
4. Giữ nguyên liên kết tới cây con không thay đổi.
5. Trả về gốc mới làm đại diện cho phiên bản mới.

Các nút cũ không bị chỉnh sửa. Gốc mới và gốc cũ có thể chia sẻ phần lớn cây con.

### 2.2. Giả mã chèn vào cây tìm kiếm persistent

~~~text
insert(node, key):
    if node == null:
        return Node(key, null, null)

    if key == node.key:
        return node

    if key < node.key:
        new_left = insert(node.left, key)
        return Node(node.key, new_left, node.right)
    else:
        new_right = insert(node.right, key)
        return Node(node.key, node.left, new_right)
~~~

Hàm không sửa node đầu vào. Khi đệ quy quay lui, nó tạo nút cha mới với một con mới và giữ nguyên con còn lại. Nếu khóa đã tồn tại, ví dụ trên trả lại chính nút cũ; một ánh xạ persistent có thể thay giá trị bằng cách tạo nút mới nhưng vẫn chia sẻ hai cây con.

Đây là giả mã cho cây tìm kiếm không tự cân bằng. Nếu cây cao h, tìm kiếm và cập nhật tốn O(h). Với cây cân bằng và cơ chế tái cân bằng persistent phù hợp, đường cập nhật có O(log n) nút; việc xoay cây cũng phải tạo phiên bản mới cho các nút bị ảnh hưởng thay vì sửa các nút đang được chia sẻ.

## 3. Persistent linked list

Danh sách liên kết đơn là cấu trúc tự nhiên để minh họa persistence. Nút chứa giá trị và con trỏ tới nút tiếp theo. Khi thêm đầu danh sách, ta chỉ cần tạo một nút mới trỏ tới đầu cũ:

~~~text
push_front(version, value):
    return Node(value, version.head)
~~~

Nếu danh sách cũ có n phần tử, thao tác này tạo đúng một nút mới, tốn O(1) thời gian và O(1) bộ nhớ bổ sung. Đuôi danh sách được chia sẻ hoàn toàn.

Ví dụ:

~~~text
V0: A -> B -> C
V1: X -> A -> B -> C
V2: Y -> A -> B -> C
~~~

V1 và V2 là hai nhánh cập nhật khác nhau từ V0. Cả ba phiên bản chia sẻ phần đuôi A -> B -> C.

Điểm hạn chế là các thao tác ở cuối danh sách hoặc cập nhật một nút giữa danh sách có thể cần duyệt và sao chép tiền tố. Chẳng hạn, thay giá trị ở vị trí thứ i thường cần tạo lại i nút từ đầu tới vị trí đó, rồi chia sẻ phần đuôi sau vị trí cập nhật. Vì vậy, persistent linked list rất phù hợp cho thao tác thêm đầu, stack bất biến và lịch sử trạng thái dạng ngăn xếp.

## 4. Persistent array và vector

Mảng thông thường lưu các phần tử liên tiếp. Nếu muốn giữ phiên bản cũ sau khi cập nhật một phần tử, cách đơn giản là sao chép toàn bộ mảng:

~~~text
new_array = copy(old_array)
new_array[i] = value
~~~

Với n phần tử, thao tác cập nhật tốn O(n) thời gian và O(n) bộ nhớ mới. Cách này dễ hiểu nhưng tốn kém khi mảng lớn và cập nhật thường xuyên.

### 4.1. Cây phân nhánh để lưu mảng persistent

Một cách hiệu quả hơn là biểu diễn mảng bằng trie hoặc cây phân nhánh cố định. Lá chứa phần tử, còn nút trong trỏ tới các nhóm phần tử. Để cập nhật vị trí i:

1. Dùng các nhóm bit của chỉ số i để đi từ gốc xuống lá.
2. Tạo bản sao các nút trên đường đi.
3. Thay giá trị tại lá mới.
4. Giữ nguyên các nhánh không nằm trên đường đi.

Nếu cây có hệ số phân nhánh B và chiều sâu khoảng log_B(n), mỗi lần cập nhật chỉ tạo O(log_B n) nút. Với B cố định, số nút mới tăng theo chiều cao cây thay vì toàn bộ kích thước mảng.

Truy cập phần tử cũng đi theo đường chỉ số và tốn O(log_B n) bước trong mô hình đơn giản. Một persistent vector thực tế có thể dùng nút phân nhánh lớn, tối ưu phần đuôi và các thao tác nối để giảm hằng số.

## 5. Persistent segment tree

Persistent segment tree là ví dụ quan trọng khi cần nhiều phiên bản của một mảng và truy vấn trên đoạn. Cây phân đoạn chia miền chỉ số thành các khoảng; mỗi nút lưu thông tin tổng hợp của khoảng tương ứng, chẳng hạn tổng, min hoặc max.

Giả sử mảng có n phần tử và mỗi nút lưu tổng của đoạn:

- Lá lưu giá trị tại một chỉ số.
- Nút trong lưu tổng của hai nút con.
- Gốc lưu tổng của toàn mảng.

Khi cập nhật một phần tử tại chỉ số i, chỉ những nút trên đường từ gốc tới lá i cần thay đổi. Ta tạo các nút mới trên đường đó và chia sẻ các cây con còn lại.

Với cây phân đoạn cân bằng:

- Tạo phiên bản mới sau một cập nhật điểm cần O(log n) nút mới.
- Truy vấn tổng trên đoạn cần O(log n) nút được thăm trong mô hình truy vấn chuẩn.
- Mỗi gốc phiên bản đại diện cho toàn bộ mảng tại một thời điểm.

### 5.1. Ví dụ lịch sử cập nhật

Giả sử mảng ban đầu:

~~~text
A0 = [2, 4, 6, 8]
~~~

Tạo phiên bản A1 bằng cách đổi phần tử ở chỉ số 1 thành 10:

~~~text
A1 = [2, 10, 6, 8]
~~~

Sau đó tạo A2 từ A0, đổi phần tử ở chỉ số 3 thành 1:

~~~text
A2 = [2, 4, 6, 1]
~~~

A1 và A2 đều được tạo từ A0 nhưng không ảnh hưởng lẫn nhau. Persistent segment tree lưu các gốc riêng và chia sẻ những nhánh không đổi. Ta có thể truy vấn tổng đoạn [0, 3] trên cả ba phiên bản:

| Phiên bản | Mảng | Tổng |
|---|---|---:|
| A0 | [2, 4, 6, 8] | 20 |
| A1 | [2, 10, 6, 8] | 26 |
| A2 | [2, 4, 6, 1] | 13 |

Đây là cách hữu ích để trả lời truy vấn lịch sử mà không cần sao chép toàn bộ mảng ở mỗi lần thay đổi.

## 6. Các mức persistence

Không phải cấu trúc persistent nào cũng cho phép cập nhật mọi phiên bản. Có ba mức thường gặp và một mức mở rộng:

| Mức | Đọc phiên bản cũ | Cập nhật phiên bản cũ | Hành vi |
|---|---|---|---|
| Ephemeral (tạm thời) | Không | Không | Chỉ trạng thái hiện tại được giữ |
| Partial persistence | Có | Chỉ cập nhật phiên bản mới nhất | Lịch sử có thể đọc, nhưng cập nhật đi theo một nhánh hiện tại |
| Full persistence | Có | Có | Có thể chọn bất kỳ phiên bản nào để tạo phiên bản con mới |
| Confluent persistence | Có | Tùy thiết kế | Có thể kết hợp hai phiên bản thành một phiên bản mới |

### 6.1. Partial persistence

Trong partial persistence, các phiên bản trước vẫn truy vấn được nhưng chỉ phiên bản mới nhất được cập nhật. Lịch sử tạo thành một chuỗi:

~~~text
V0 -> V1 -> V2 -> V3
~~~

Đây là mô hình phù hợp cho lịch sử cấu hình hoặc dữ liệu cần xem lại nhưng không cần tạo nhánh từ một phiên bản cũ.

### 6.2. Full persistence

Trong full persistence, có thể cập nhật bất kỳ phiên bản nào. Lịch sử trở thành một đồ thị phiên bản có nhánh:

~~~text
        V1 -> V3
       /
V0 ---+
       \
        V2 -> V4
~~~

V1 và V2 được tạo từ V0. V3 tiếp tục từ V1, còn V4 tiếp tục từ V2. Việc giữ các gốc phiên bản cho phép đọc lại từng nhánh độc lập.

### 6.3. Confluent persistence

Confluent persistence cho phép tạo phiên bản mới bằng cách kết hợp hai phiên bản trước. Ví dụ, hai nhánh cấu hình có thể được hợp nhất thành một trạng thái mới. Tuy nhiên, thao tác hợp nhất cần quy tắc rõ ràng để giải quyết xung đột và phụ thuộc vào loại cấu trúc. Không thể giả định mọi cây, mảng hoặc danh sách đều có phép merge tự nhiên.

## 7. Độ phức tạp và chi phí bộ nhớ

Chi phí của cấu trúc persistent phụ thuộc số nút cần sao chép cho mỗi cập nhật và lượng dữ liệu được chia sẻ.

Gọi n là số phần tử ban đầu, u là số lần cập nhật, h là chiều cao cấu trúc:

| Cấu trúc / thao tác | Thời gian cập nhật | Bộ nhớ mới mỗi cập nhật | Ghi chú |
|---|---:|---:|---|
| Persistent linked list: thêm đầu | O(1) | O(1) nút | Chia sẻ toàn bộ đuôi |
| Linked list: cập nhật vị trí i | O(i) | O(i) nút | Sao chép tiền tố tới vị trí đó |
| Cây tìm kiếm persistent cao h | O(h) | O(h) nút | Sao chép đường tìm kiếm |
| Cây cân bằng persistent | O(log n) | O(log n) nút | Cần sao chép các nút tái cân bằng |
| Mảng sao chép toàn bộ | O(n) | O(n) phần tử | Dễ cài đặt nhưng tốn bộ nhớ |
| Persistent vector dạng trie | O(log_B n) | O(log_B n) nút | B là hệ số phân nhánh cố định |
| Persistent segment tree: cập nhật điểm | O(log n) | O(log n) nút | Chia sẻ các đoạn không đổi |

Với một cây cân bằng có n nút ban đầu và u lần cập nhật, nếu mỗi lần chỉ sao chép O(log n) nút thì tổng bộ nhớ gần:

~~~text
O(n + u log n)
~~~

Đây là ước lượng cho một lịch sử cập nhật dạng chuỗi và giả định các nút cũ vẫn được giữ. Nếu có nhiều nhánh phiên bản, tổng số nút mới phụ thuộc tổng số cập nhật trên tất cả nhánh. Nếu các phiên bản cũ được bỏ tham chiếu và bộ thu gom bộ nhớ thu hồi được nút không còn dùng, bộ nhớ thực tế có thể thấp hơn.

Chia sẻ cấu trúc làm giảm chi phí so với sao chép toàn bộ, nhưng không làm chi phí bộ nhớ bằng 0. Giữ mọi phiên bản mãi mãi có thể khiến bộ nhớ tăng theo lịch sử cập nhật.

## 8. Lợi ích trong ứng dụng

### 8.1. Undo, redo và lịch sử trạng thái

Trình soạn thảo, công cụ thiết kế hoặc ứng dụng cấu hình có thể giữ gốc của mỗi trạng thái. Khi người dùng cập nhật, hệ thống tạo phiên bản mới. Undo chỉ cần chuyển về gốc cũ; redo chuyển lại gốc mới nếu phiên bản đó vẫn được giữ.

Với cấu trúc mutable, undo thường cần ghi lại thao tác ngược hoặc snapshot. Cấu trúc persistent giữ trực tiếp trạng thái trước đó nên việc quay lại phiên bản có thể chỉ là thay đổi tham chiếu gốc.

### 8.2. Snapshot nhất quán cho nhiều tác vụ đọc

Một tác vụ đọc có thể giữ gốc phiên bản tại thời điểm bắt đầu. Trong lúc đó, tác vụ ghi tạo phiên bản mới và công bố gốc mới. Tác vụ đọc tiếp tục thấy trạng thái cũ nhất quán, còn tác vụ mới có thể dùng trạng thái mới.

Vì các nút được chia sẻ là bất biến, nhiều tác vụ có thể đọc cùng lúc mà không cần khóa cho từng nút. Tuy nhiên, việc công bố gốc mới, quản lý bảng phiên bản và thu hồi bộ nhớ vẫn cần cơ chế đồng bộ phù hợp.

### 8.3. Nhánh thử nghiệm và cấu hình

Một hệ thống có thể tạo hai nhánh cấu hình từ cùng một phiên bản gốc để thử hai phương án. Mỗi nhánh cập nhật độc lập, so sánh kết quả rồi chọn một nhánh hoặc hợp nhất theo quy tắc nghiệp vụ. Full persistence giúp tránh sao chép toàn bộ cấu hình ở mỗi nhánh.

### 8.4. Truy vấn lịch sử

Persistent segment tree hoặc persistent map có thể trả lời câu hỏi dữ liệu tại thời điểm trước đó. Ví dụ, hệ thống phân tích có thể hỏi tổng điểm, số lượng hoặc trạng thái tại phiên bản thứ k mà không phải dựng lại toàn bộ dữ liệu từ đầu.

## 9. Cách triển khai và quản lý vòng đời

### 9.1. Tách dữ liệu bất biến khỏi gốc phiên bản

Một thiết kế thường dùng gồm:

- Các nút bất biến, chỉ được tạo mới.
- Một gốc đại diện cho mỗi phiên bản.
- Một bảng hoặc danh sách quản lý mã phiên bản và gốc tương ứng.
- Quy tắc tạo, xóa và truy vấn phiên bản.

Khi cập nhật, hàm nhận gốc cũ và dữ liệu thay đổi, rồi trả về gốc mới. Không sửa gốc cũ hoặc các nút đang được chia sẻ.

### 9.2. Quản lý bộ nhớ

Nhiều phiên bản có thể cùng tham chiếu một nút. Nút chỉ được giải phóng khi không còn phiên bản hoặc nút cha nào tham chiếu tới nó. Một số cách quản lý phổ biến:

- **Garbage collection:** bộ thu gom lần theo các gốc còn sống và thu hồi nút không thể truy cập.
- **Reference counting:** mỗi nút đếm số tham chiếu đang giữ nó; khi bộ đếm về 0, nút có thể được giải phóng và giảm tham chiếu tới các nút con.
- **Arena hoặc region theo thế hệ:** cấp phát theo nhóm phiên bản hoặc đợt xử lý, rồi giải phóng cả vùng khi mọi phiên bản trong vùng không còn được dùng.

Reference counting cần xử lý cập nhật bộ đếm an toàn khi nhiều luồng chia sẻ nút. Garbage collection có thể làm tăng độ trễ hoặc bộ nhớ đỉnh. Arena đơn giản nhưng chỉ phù hợp khi vòng đời các phiên bản có thể được quản lý theo nhóm.

### 9.3. Công bố phiên bản mới

Trong môi trường nhiều luồng, một mẫu phổ biến là tạo toàn bộ cây mới trước, sau đó công bố gốc mới bằng thao tác nguyên tử hoặc dưới khóa ngắn. Người đọc lấy một gốc ổn định rồi duyệt các nút bất biến. Cần bảo đảm gốc cũ chưa bị thu hồi khi vẫn có người đọc đang sử dụng.

### 9.4. Định danh phiên bản

Không nên chỉ dựa vào địa chỉ bộ nhớ của gốc làm định danh nghiệp vụ. Hãy dùng mã phiên bản, thời điểm hoặc mã giao dịch riêng. Hai phiên bản có thể chia sẻ cùng gốc nếu không có thay đổi thực sự; ngược lại, địa chỉ bộ nhớ có thể được tái sử dụng sau khi một phiên bản bị thu hồi.

## 10. So sánh với snapshot, copy-on-write và lưu lịch sử thao tác

| Cách tiếp cận | Cách giữ trạng thái cũ | Chi phí điển hình | Phù hợp khi |
|---|---|---|---|
| Sao chép toàn bộ snapshot | Tạo bản sao đầy đủ mỗi lần | O(n) mỗi snapshot | Cấu trúc nhỏ, số snapshot ít |
| Persistent với path copying | Chỉ sao chép đường hoặc vùng bị đổi | O(h) nút mỗi cập nhật | Cần nhiều phiên bản và cấu trúc có thể chia sẻ |
| Copy-on-write | Chia sẻ trang hoặc khối cho tới khi có ghi, rồi sao chép khối bị ghi | Phụ thuộc kích thước khối bị sao chép | Làm việc ở mức trang bộ nhớ, file hoặc hệ thống lưu trữ |
| Event log / undo log | Lưu thao tác hoặc thay đổi để phát lại hay đảo ngược | Theo số lượng và kích thước sự kiện | Cần kiểm toán, phát lại và lịch sử nghiệp vụ |

Persistent data structure là cách tổ chức dữ liệu trong đó các phiên bản là đối tượng có thể truy vấn trực tiếp. Snapshot và event log là chiến lược lưu lịch sử ở mức khác; chúng có thể được kết hợp với cấu trúc persistent nhưng không đồng nghĩa với nó.

Copy-on-write cũng chia sẻ dữ liệu cho tới khi ghi, nhưng thường hoạt động theo trang hoặc khối. Path copying trong cây persistent chia sẻ ở mức nút và đường đi của cấu trúc dữ liệu.

## 11. Các lỗi thiết kế thường gặp

### Sửa một nút đã được chia sẻ

Nếu cập nhật trực tiếp con trỏ trái của một nút được cả V0 và V1 tham chiếu, cả hai phiên bản có thể thay đổi. Đây là vi phạm bất biến nghiêm trọng. Hãy tạo bản sao nút và chỉ nối bản sao vào gốc mới.

### Sao chép nhiều hơn mức cần thiết

Sao chép toàn bộ cây ở mỗi lần cập nhật vẫn đúng về mặt phiên bản nhưng mất lợi ích của structural sharing. Hãy chỉ sao chép các nút trên đường cập nhật hoặc các vùng thực sự thay đổi.

### Giữ quá nhiều gốc phiên bản

Nếu mọi gốc đều còn được tham chiếu, các nút chỉ được dùng bởi phiên bản cũ sẽ không thể thu hồi. Cần chính sách lưu lịch sử, giới hạn số phiên bản hoặc đánh dấu phiên bản hết hạn theo yêu cầu sản phẩm.

### Tái cân bằng bằng cách sửa nút cũ

AVL, cây đỏ-đen hoặc treap có thể cần xoay và thay đổi liên kết. Trong bản persistent, phải tạo các nút mới cho phần bị xoay và nối chúng vào gốc mới. Sửa con trỏ của nút cũ sẽ làm hỏng phiên bản trước.

### Nhầm persistence với tính bền vững trên đĩa

Một cấu trúc persistent trong thuật toán có thể chỉ tồn tại trong RAM. Nếu cần phục hồi sau khi tiến trình dừng hoặc máy mất điện, phải bổ sung ghi log, snapshot hoặc lưu trữ bền vững. Hai yêu cầu này cần được thiết kế riêng.

### Không xác định quy tắc merge

Full persistence cho phép rẽ nhánh, nhưng không tự cung cấp cách hợp nhất hai nhánh. Nếu ứng dụng cần merge, phải định nghĩa xung đột, thứ tự cập nhật và cách kết hợp dữ liệu. Đây là phần cốt lõi của confluent persistence.

## 12. Khi nào nên dùng cấu trúc persistent?

Hãy cân nhắc cấu trúc persistent khi:

- Cần truy vấn hoặc quay lại trạng thái cũ sau nhiều lần cập nhật.
- Nhiều phiên bản có phần lớn dữ liệu giống nhau nên structural sharing tiết kiệm bộ nhớ.
- Nhiều tác vụ cần đọc snapshot ổn định trong khi tác vụ khác tạo phiên bản mới.
- Cần tạo nhánh thử nghiệm từ cùng một trạng thái gốc.
- Cấu trúc có đường cập nhật nhỏ so với toàn bộ dữ liệu, chẳng hạn cây cân bằng hoặc segment tree.

Không nên chọn persistence chỉ vì muốn “an toàn” mà không đo chi phí. Nếu chỉ cần một trạng thái hiện tại và không cần lịch sử, cấu trúc mutable thường đơn giản và tiết kiệm hơn. Nếu toàn bộ dữ liệu thay đổi ở hầu hết mỗi lần cập nhật, path copying có thể không tiết kiệm được nhiều so với sao chép toàn bộ.

## 13. Ghi nhớ

Cấu trúc persistent tạo phiên bản mới khi cập nhật và giữ nguyên các phiên bản cũ để truy vấn. Cách triển khai phổ biến là path copying kết hợp structural sharing: sao chép các nút trên đường thay đổi, còn phần không đổi được chia sẻ. Danh sách liên kết phù hợp với thêm đầu O(1); cây cân bằng và persistent segment tree thường cần O(log n) nút mới cho một cập nhật; mảng persistent có thể dùng trie phân nhánh để tránh sao chép toàn bộ.

Hãy phân biệt partial persistence, full persistence và confluent persistence theo quyền cập nhật phiên bản. Đồng thời quản lý gốc phiên bản, vòng đời nút, bộ nhớ và đồng bộ khi công bố trạng thái mới. Lựa chọn cấu trúc phải dựa trên số phiên bản cần giữ, số phần tử thay đổi mỗi lần và nhu cầu truy vấn lịch sử của ứng dụng.
