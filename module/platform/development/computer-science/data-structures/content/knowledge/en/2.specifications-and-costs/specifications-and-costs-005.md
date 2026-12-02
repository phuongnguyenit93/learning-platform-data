# Chi phí truy cập, tìm kiếm, chèn, xóa và duyệt

## 1. Mục tiêu: đo đúng thao tác trước khi chọn cấu trúc

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng về **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**. Mục tiêu không dừng ở việc biết cách lưu dữ liệu: cần hiểu **bất biến**, **thao tác** và **độ phức tạp thời gian, bộ nhớ** để lựa chọn cấu trúc phù hợp với từng bài toán.

Ở chương **Đặc tả và chi phí**, năm thao tác phổ biến nhất là:

1. **Truy cập (access):** lấy phần tử tại một vị trí hoặc theo một khóa đã biết.
2. **Tìm kiếm (search):** xác định phần tử thỏa điều kiện khi chưa biết nó ở đâu.
3. **Chèn (insert):** đưa một phần tử mới hoặc cặp khóa–giá trị vào cấu trúc.
4. **Xóa (delete):** loại bỏ phần tử và giữ cấu trúc còn lại hợp lệ.
5. **Duyệt (traverse):** lần lượt thăm phần tử để đọc hoặc xử lý dữ liệu.

Giả sử hệ thống quản lý một triệu sản phẩm. Nếu cần lấy **phần tử thứ i**, mảng truy cập trực tiếp; danh sách liên kết phải đi theo các nút. Nếu cần tìm bằng **product_id**, bảng băm thường phù hợp. Nếu cần liệt kê **mã sản phẩm theo thứ tự tăng dần**, cây tìm kiếm cân bằng có lợi. Nếu liên tục lấy **công việc có ưu tiên cao nhất**, nên cân nhắc heap. Không có một cấu trúc tốt nhất cho mọi thao tác.

Sau bài học, bạn sẽ có thể:

- Nêu tiền điều kiện, hậu điều kiện và bất biến của từng thao tác.
- Phân biệt chi phí **xấu nhất**, **kỳ vọng/trung bình**, **khấu hao** và **bộ nhớ phụ**.
- Giải thích vì sao truy cập, tìm kiếm, chèn, xóa, duyệt có thể khác nhau trên cùng cấu trúc.
- So sánh các cấu trúc nền dựa trên tải truy vấn, mức dữ liệu, thứ tự yêu cầu và chi phí duy trì.

## 2. Điều kiện để một kết luận Big-O có ý nghĩa

### 2.1. Ký hiệu và mô hình chi phí

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(n\) | Số phần tử hiện có của mảng, danh sách, bảng băm, cây hoặc heap |
| \(i\) | Chỉ số trong dãy, đánh số từ 0 |
| \(h\) | Chiều cao cây hoặc độ dài đường từ gốc tới nút cần xử lý |
| \(V, E\) | Số đỉnh và số cạnh của đồ thị |
| \(\deg(u)\) | Số đỉnh/cạnh kề với đỉnh u trong biểu diễn đang xét |
| \(m\) | Dung lượng bảng băm (số ô lưu trữ), có thể lớn hơn n |
| \(L\) | Độ dài khóa, ví dụ số ký tự cần băm hoặc so sánh |

**Thời gian** đo mức tăng của số bước khi dữ liệu lớn lên; **bộ nhớ lưu trữ** đo phần không gian để giữ cấu trúc; **bộ nhớ phụ** đo các vùng tạm cần cho một thao tác. Ví dụ, duyệt mảng bằng vòng lặp chỉ cần O(1) biến phụ, nhưng tạo bản sao của n phần tử cần O(n) bộ nhớ đầu ra. Với khóa chuỗi dài L, việc tính hash hoặc so sánh khóa cũng có thể phụ thuộc L; phát biểu tra cứu O(1) thường giả định chi phí thao tác trên khóa là hằng số.

### 2.2. Ba loại chi phí cần phân biệt

| Loại | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Worst case** (xấu nhất) | Số bước lớn nhất đối với một đầu vào kích thước n | Không tìm thấy giá trị trong mảng chưa sắp xếp: O(n) |
| **Average/expected** (trung bình/kỳ vọng) | Chi phí theo phân bố dữ liệu hoặc ngẫu nhiên giả định | Hash map có hàm băm tốt: O(1) kỳ vọng theo khóa |
| **Amortized** (khấu hao) | Chi phí bình quân trên chuỗi thao tác dù một số lần riêng lẻ đắt | Thêm cuối mảng động: O(1) khấu hao dù có lần O(n) khi mở rộng |

**Khấu hao** không giống **kỳ vọng**: phân tích khấu hao phân bổ chi phí qua một chuỗi thao tác, còn kỳ vọng cần mô hình xác suất. Vì thế, không nên phát biểu “mọi lần thêm vào mảng động đều O(1)” hoặc “bảng băm luôn tìm O(1)”.

### 2.3. Đặc tả thao tác: tiền điều kiện, hậu điều kiện, bất biến

Trước khi phân tích, hãy trả lời ba câu hỏi:

1. **Tiền điều kiện:** cấu trúc rỗng hay không, chỉ số có hợp lệ không, khóa có tồn tại không, đã có tham chiếu tới vị trí cần sửa chưa?
2. **Hậu điều kiện:** trả về giá trị gì, kích thước thay đổi bao nhiêu, thứ tự phần tử còn được giữ không?
3. **Bất biến:** quan hệ liên kết, thứ tự khóa, tính chất heap, thứ tự FIFO/LIFO và số lượng phần tử còn đúng không?

Ví dụ, đặc tả xóa phần tử tại chỉ số i của mảng là: với \(0 \le i < n\), xóa giá trị cũ tại i, giảm kích thước một, giữ nguyên thứ tự những phần tử còn lại. Hậu điều kiện này thường yêu cầu dịch các phần tử phía sau i; nếu cho phép đổi thứ tự, có thể dùng cách xóa khác nhanh hơn.

## 3. Định nghĩa thao tác phải chính xác

| Thao tác | Cần làm rõ | Hai trường hợp có chi phí khác nhau |
| --- | --- | --- |
| **Truy cập** | Theo chỉ số, theo khóa hay chỉ xem phần tử đầu/cuối? | Mảng truy cập phần tử i với danh sách liên kết truy cập phần tử i |
| **Tìm kiếm** | Theo giá trị bất kỳ, khóa duy nhất hay điều kiện có thứ tự? | Tìm theo khóa trong hash map với tìm theo giá trị trong hash map |
| **Chèn** | Vào đầu/cuối, vị trí i, sau nút đã biết hay giữ thứ tự? | Mảng động thêm cuối với chèn đầu |
| **Xóa** | Xóa đầu/cuối, theo chỉ số, khóa hay giá trị? | Linked list xóa nút đã có con trỏ với tìm rồi xóa |
| **Duyệt** | Duyệt hết hay một phần, theo thứ tự nào, có tạo bản sao không? | Duyệt BST theo khóa tăng dần với duyệt bảng băm |

**Lưu ý:** Stack/queue có thể dùng mảng để hiện thực, nhưng giao diện trừu tượng của chúng không cam kết lấy phần tử thứ i. Khi phân tích cấu trúc dữ liệu, không nên đánh đồng khả năng của **cách lưu trữ bên dưới** với thao tác được **ADT** công bố.

## 4. Mảng động: truy cập O(1), chèn/xóa giữa thường O(n)

Trong mảng, địa chỉ của phần tử được tính từ chỉ số nên lấy phần tử thứ i là O(1) nếu i hợp lệ. Nếu dữ liệu chưa sắp xếp, tìm giá trị x bất kỳ có thể phải quét toàn bộ n phần tử: O(n) trường hợp xấu nhất.

### 4.1. Đếm phần tử phải dời

Khi chèn tại chỉ số i để **giữ thứ tự**, phải dịch \(n-i\) phần tử sang phải. Khi xóa tại i, phải dịch \(n-i-1\) phần tử sang trái. Nếu i gần đầu, số phần tử dịch tỷ lệ với n.

~~~text
Chèn X tại i = 2:
Trước: [A, B, C, D, E]
               C  D  E   <- phần tử phải dời sang phải
Sau:   [A, B, X, C, D, E]

Xóa tại i = 1:
Trước: [A, B, C, D, E]
            C  D  E      <- phần tử phải dời sang trái
Sau:   [A, C, D, E]
~~~

| Thao tác trên mảng động | Chi phí thời gian | Điều kiện |
| --- | --- | --- |
| Lấy phần tử thứ i | O(1) | Chỉ số hợp lệ |
| Tìm theo giá trị, dãy chưa sắp xếp | O(n) xấu nhất | Có thể phải kiểm tra tất cả phần tử |
| Thêm cuối | O(1) khấu hao | Có lần mở rộng và sao chép O(n) |
| Chèn đầu/giữa | O(n) xấu nhất | Cần dịch phần tử để giữ thứ tự |
| Xóa cuối | O(1) thường gặp | Không tính các công việc thu hồi đặc biệt |
| Xóa đầu/giữa | O(n) xấu nhất | Cần dịch phần tử để giữ thứ tự |
| Duyệt toàn bộ | O(n) | Đọc n phần tử |
| Bộ nhớ lưu trữ | O(n) | Có thể dự phòng sức chứa |

Nếu mảng **đã sắp xếp**, tìm kiếm nhị phân có thể O(log n), nhưng chèn/xóa giữ thứ tự vẫn thường O(n) do dịch phần tử. Nếu **không cần bảo toàn thứ tự**, có thể xóa phần tử đã biết chỉ số i bằng cách gán phần tử cuối vào vị trí i rồi giảm kích thước, chi phí O(1). Đây là **đặc tả khác** vì thứ tự đã thay đổi.

~~~python
values = ["A", "B", "C", "D", "E"]
values.insert(2, "X")  # O(n): dịch C, D, E
print(values)          # ['A', 'B', 'X', 'C', 'D', 'E']

values.pop(1)          # O(n): dịch phần tử sau vị trí 1
print(values)          # ['A', 'X', 'C', 'D', 'E']

values.append("F")     # O(1) khấu hao
last = values.pop()    # Thường O(1)
~~~

Trong CPython, kiểu **list** là mảng động chứa tham chiếu. Việc chèn/xóa chỉnh sửa trực tiếp có thể chỉ cần O(1) bộ nhớ phụ nếu đủ dung lượng, còn tạo bản sao mảng cần O(n) bộ nhớ phụ. Mảng thường có **tính cục bộ bộ nhớ** tốt khi duyệt tuần tự; hằng số thực tế có thể tốt hơn linked list dù cả hai có độ phức tạp duyệt O(n).

## 5. Danh sách liên kết: nhanh khi đã biết nút cần xử lý

**Singly linked list** lưu mỗi nút gồm giá trị và tham chiếu tới nút tiếp theo; **doubly linked list** có thêm tham chiếu tới nút trước. Chỉ có **head** thì không nhảy thẳng tới nút thứ i: cần lần theo liên kết, nên truy cập theo chỉ số hoặc tìm giá trị là O(n) trường hợp xấu nhất.

~~~text
head
 |
 v
[A | next] ---> [B | next] ---> [C | null]
~~~

Nếu **đã có con trỏ tới B**, chèn X sau B chỉ cần đổi vài liên kết: đặt X.next trỏ tới nút sau B rồi đặt B.next trỏ tới X. Đó là O(1). Nhưng nếu yêu cầu “tìm nút có giá trị B rồi chèn”, riêng bước tìm có thể tốn O(n). Khi **xóa nút B của danh sách đơn**, cần biết nút đứng trước B; nếu chỉ có tham chiếu tới B thì không tự động xóa được nút B theo cách tổng quát trong O(1). Với danh sách đôi, có thể nối nút trước và nút sau khi đã biết chính nút cần xóa.

| Thao tác trên linked list | Chi phí | Giả định |
| --- | --- | --- |
| Truy cập phần tử thứ i | O(n) xấu nhất | Không có chỉ mục phụ |
| Tìm theo giá trị | O(n) xấu nhất | Duyệt từ head |
| Chèn đầu | O(1) | Có head |
| Chèn sau nút đã biết | O(1) | Đã có tham chiếu trực tiếp tới nút |
| Thêm cuối | O(1) với tail; O(n) nếu phải tìm cuối | Duy trì tail chính xác |
| Xóa đầu | O(1) | Cập nhật head và tail khi danh sách rỗng |
| Xóa nút trong danh sách đôi | O(1) | Biết nút, sửa đủ prev/next, head/tail |
| Xóa theo giá trị/chỉ số | O(n) xấu nhất | Phải tìm vị trí |
| Duyệt toàn bộ | O(n) | Theo chuỗi các nút |
| Bộ nhớ lưu trữ | O(n) | Mỗi nút có thêm tham chiếu |

**Bất biến:** head là nút đầu hoặc rỗng; tail là nút cuối nếu được lưu; tail.next trống; nếu có liên kết đôi thì prev/next nhất quán; kích thước bằng số nút thực.

**Ví dụ:** Bộ nhớ đệm LRU thường phối hợp hash map và doubly linked list. Hash map tìm nút theo khóa **O(1) kỳ vọng**, danh sách đôi di chuyển nút đã biết lên đầu trong **O(1)**. Nếu chỉ có linked list, tìm nút theo khóa vẫn O(n). Chi phí cần tính là **cả hành trình thao tác**, không riêng lệnh đổi con trỏ.

## 6. Stack và queue: ràng buộc thứ tự LIFO/FIFO

**Stack** duy trì **LIFO**: phần tử vào sau ra trước, với các thao tác push, pop, peek. **Queue** duy trì **FIFO**: phần tử vào trước ra trước, với enqueue, dequeue, front.

| Cấu trúc | Các thao tác chính | Chi phí với cách cài thích hợp |
| --- | --- | --- |
| Stack dùng mảng động | Push, pop, peek ở cuối | O(1) khấu hao cho push; O(1) cho pop/peek thường gặp |
| Stack dùng linked list | Push, pop, peek ở head | O(1) |
| Queue dùng deque hoặc mảng vòng | Enqueue cuối, dequeue/front đầu | O(1), hoặc O(1) khấu hao nếu có mở rộng |
| Queue dùng singly linked list có head/tail | Thêm ở tail, lấy ở head | O(1) |

Điểm dễ nhầm: một queue cài bằng mảng động với cách xóa đầu tương tự **list.pop(0)** có thể tốn O(n) mỗi lần dequeue vì phải dịch các phần tử còn lại. Với n lượt xóa như vậy, tổng có thể O(n²). Dùng **collections.deque** trong Python giải quyết thao tác lấy đầu mà không dịch toàn dãy.

~~~python
from collections import deque

undo = []
undo.append("tạo")            # Push
undo.append("sửa")            # Push
assert undo.pop() == "sửa"    # LIFO

jobs = deque(["A", "B"])
jobs.append("C")              # Enqueue
assert jobs.popleft() == "A"  # FIFO
~~~

Tìm phần tử bất kỳ trong stack/queue **không phải thao tác cốt lõi của ADT**. Nếu cho phép quét cấu trúc bên dưới, tìm giá trị thường O(n). Muốn tìm theo mã công việc thường xuyên, cần thêm cấu trúc chỉ mục và chi phí duy trì chỉ mục tương ứng.

## 7. Bảng băm: truy cập theo khóa O(1) kỳ vọng

**Hash map** lưu cặp khóa–giá trị; **hash set** lưu các khóa không trùng. Hàm băm chuyển khóa thành vị trí ứng viên. Khi nhiều khóa rơi vào cùng vùng lưu trữ, cài đặt dùng cách xử lý **va chạm** như chaining hoặc open addressing. Khi quản lý **hệ số tải \(\alpha=n/m\)** hợp lý, việc tìm/chèn/xóa theo khóa thường có **O(1) kỳ vọng**.

Điều kiện cần chú ý:

- Va chạm nhiều có thể khiến một lần tra cứu thành **O(n) xấu nhất** trên bảng băm tổng quát.
- Mở rộng và **rehash** có thể mất O(n) cho **một lần chèn**, dù chuỗi chèn có thể đạt chi phí khấu hao tốt.
- Tìm **theo giá trị**, thay vì theo khóa, thường cần duyệt O(n).
- Duyệt n mục phải mất ít nhất O(n); ở cài đặt quét toàn bộ **m ô**, chi phí có thể là O(m).
- Duyệt bảng băm **không mặc nhiên cho thứ tự khóa tăng dần**; nếu phải sắp xếp n khóa, có thể cần thêm O(n log n).
- Khóa chuỗi dài hoặc phép so sánh khóa phức tạp làm tăng chi phí tính hash/so sánh.

| Thao tác | Thời gian tham khảo | Ghi chú |
| --- | --- | --- |
| Truy cập/tìm kiếm theo khóa | O(1) kỳ vọng | Worst case có thể O(n) |
| Chèn hoặc cập nhật theo khóa | O(1) kỳ vọng, với chi phí mở rộng được khấu hao trong cài đặt thông dụng | Một lần rehash O(n) |
| Xóa theo khóa | O(1) kỳ vọng | Phải xử lý va chạm và ô đã xóa đúng |
| Tìm theo giá trị | O(n) | Không có chỉ mục ngược |
| Duyệt toàn bảng | O(n) thường gặp; có thể O(m) | Không tự đảm bảo thứ tự đã sắp xếp |
| Bộ nhớ lưu trữ | O(n) với hệ số tải kiểm soát | Có ô trống và metadata |

~~~python
stock = {"sp-101": 12, "sp-205": 3}
stock["sp-300"] = 8     # Chèn theo khóa
stock["sp-101"] = 11    # Cập nhật
quantity = stock.get("sp-205")  # Tra cứu
del stock["sp-300"]     # Xóa theo khóa

for product_id, amount in stock.items():
    print(product_id, amount)
~~~

Một số thư viện giữ **thứ tự chèn** khi duyệt hash map, nhưng **thứ tự chèn không phải thứ tự khóa tăng dần**. Phải kiểm tra hợp đồng của thư viện thay vì suy từ tên cấu trúc.

## 8. Cây: tìm/chèn/xóa phụ thuộc chiều cao

**Cây tổng quát** mô tả quan hệ cha–con. Không có quy tắc tìm kiếm hoặc chỉ mục phụ, tìm một giá trị tùy ý có thể mất O(n).

**Binary Search Tree (BST)** duy trì quy tắc: mọi khóa ở nhánh trái nhỏ hơn khóa nút gốc; nhánh phải lớn hơn, với quy tắc thống nhất cho khóa trùng. Tìm, chèn, xóa theo khóa đi theo một đường từ gốc, có chi phí **O(h)** khi h là chiều cao cây.

| Thao tác BST | BST được cân bằng | BST bị suy biến |
| --- | --- | --- |
| Tìm khóa | O(log n) | O(n) |
| Chèn khóa | O(log n) | O(n) |
| Xóa khóa | O(log n) | O(n) |
| Duyệt n nút | O(n) | O(n) |
| Bộ nhớ lưu trữ | O(n) | O(n) |

Chèn lần lượt các khóa 10, 20, 30, 40, 50 vào một BST đơn giản có thể tạo chuỗi lệch phải nên h = O(n). **AVL** và **red–black tree** duy trì bất biến cân bằng để giữ h = O(log n), đổi lại có công việc tái cân bằng khi cập nhật.

### 8.1. Chi phí duyệt cây và bộ nhớ phụ

- **Preorder:** gốc → trái → phải.
- **Inorder:** trái → gốc → phải; với BST đúng bất biến sẽ cho khóa theo thứ tự tăng dần.
- **Postorder:** trái → phải → gốc.
- **Level-order:** từng tầng từ trên xuống, dùng queue.

Duyệt toàn bộ n nút cần **O(n) thời gian**. Duyệt sâu dùng stack hoặc đệ quy với **O(h) bộ nhớ phụ**. Duyệt theo tầng bằng queue dùng **O(w) bộ nhớ phụ**, w là độ rộng lớn nhất của một tầng. Nếu tạo danh sách chứa toàn bộ kết quả, riêng đầu ra chiếm O(n).

Xem khóa nhỏ nhất/lớn nhất trong BST thường cần đi theo nhánh trái/phải O(h). Tìm **phần tử có thứ hạng k** không mặc nhiên O(log n); muốn vậy thường phải duy trì thêm kích thước cây con hoặc metadata thích hợp.

## 9. Heap: chọn phần tử ưu tiên, không phải tìm mọi phần tử

**Binary min-heap** duy trì bất biến khóa cha không lớn hơn khóa con; max-heap đảo chiều. Heap thường biểu diễn bằng mảng, nhưng **không phải mảng được sắp xếp hoàn toàn**.

| Thao tác trên binary heap | Thời gian | Lý do |
| --- | --- | --- |
| Xem cực trị ở gốc | O(1) | Gốc luôn là phần tử ưu tiên nhất |
| Chèn phần tử | O(log n) | Điều chỉnh từ nút mới về phía gốc |
| Lấy và xóa gốc | O(log n) | Khôi phục bất biến qua các mức |
| Tìm phần tử bất kỳ theo giá trị | O(n) xấu nhất | Không có quy tắc tìm như BST |
| Xóa phần tử bất kỳ | O(n) tìm + O(log n) sửa | Nếu đã có chỉ số trong indexed heap, sửa O(log n) |
| Duyệt tất cả | O(n) | Thứ tự lưu trong mảng không phải thứ tự sắp xếp |
| Bộ nhớ | O(n) | Thường cài bằng mảng |

Ví dụ với bộ lập lịch: heap tốt khi cần lấy công việc có ưu tiên cao nhất. Nếu đồng thời cần cập nhật trạng thái theo **job_id** bất kỳ, chỉ dùng heap có thể phải quét O(n). Có thể kết hợp hash map từ ID tới chỉ số heap, nhưng phải cập nhật chỉ số sau mỗi lần hai phần tử đổi chỗ; hoặc dùng mục phiên bản cũ được bỏ qua khi lấy ra.

## 10. Đồ thị: phân biệt thao tác trên cạnh với duyệt đỉnh

Một đồ thị có **V đỉnh, E cạnh**. Hai cách biểu diễn phổ biến là:

- **Danh sách kề:** lưu các láng giềng của mỗi đỉnh, bộ nhớ O(V + E), phù hợp đồ thị thưa.
- **Ma trận kề:** bảng V × V biểu diễn có/không có cạnh, bộ nhớ O(V²), thuận tiện kiểm tra cạnh cụ thể.

Với đồ thị, “truy cập” thường là **kiểm tra cạnh u → v**, còn “duyệt” là thăm các đỉnh và cạnh có thể đến được. Bảng sau giả định đỉnh được đánh chỉ số sẵn, danh sách kề dùng **danh sách thông thường** (không có hash set phụ), và xử lý một cạnh trên đồ thị có hướng:

| Thao tác | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| Kiểm tra cạnh u → v | O(deg(u)) xấu nhất | O(1) |
| Thêm cạnh u → v | O(1) khấu hao nếu thêm cuối và không kiểm tra trùng | O(1) |
| Xóa cạnh u → v | O(deg(u)) để tìm/xóa | O(1) |
| Liệt kê láng giềng của u | O(deg(u)) | O(V) để quét hàng u |
| BFS/DFS toàn đồ thị | O(V + E) | O(V²) |
| Bộ nhớ biểu diễn | O(V + E) | O(V²) |

Nếu dùng hash set để lưu láng giềng thay vì danh sách, kiểm tra cạnh trên danh sách kề có thể là **O(1) kỳ vọng**, đổi lại cần thêm bộ nhớ. Với đồ thị **vô hướng**, thao tác thêm/xóa một cạnh thường phải cập nhật ở cả hai đỉnh. Thêm/xóa **đỉnh** phức tạp hơn thêm/xóa cạnh vì có thể phải sửa nhiều quan hệ hoặc đánh lại chỉ số; không thể dùng cùng chi phí một cách máy móc.

### 10.1. Tại sao BFS/DFS là O(V + E) với danh sách kề?

BFS dùng **queue**, DFS dùng **stack** hoặc đệ quy. Nếu đánh dấu mỗi đỉnh đã thăm, mỗi đỉnh được xử lý tối đa một lần và toàn bộ danh sách kề được đọc với tổng độ dài tỷ lệ E (hoặc 2E ở đồ thị vô hướng lưu cạnh hai chiều). Do đó duyệt **toàn bộ đồ thị** mất O(V + E). Nếu chỉ bắt đầu từ một đỉnh và duyệt phần đến được, có thể đánh giá chặt hơn bằng số đỉnh/cạnh thực sự được thăm.

~~~python
from collections import deque

def bfs(graph, source):
    visited = {source}
    pending = deque([source])
    order = []

    while pending:
        vertex = pending.popleft()
        order.append(vertex)
        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    return order

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
print(bfs(graph, "A"))  # ['A', 'B', 'C', 'D']
~~~

Bộ nhớ phụ của BFS gồm tập **visited**, queue và danh sách kết quả có thể lên tới O(V); phần đồ thị đầu vào dạng danh sách kề tốn O(V + E). Với ma trận kề, mỗi đỉnh được thăm phải quét V ô để tìm láng giềng, nên duyệt toàn bộ thường O(V²).

## 11. Bảng đối chiếu năm thao tác

**Cách đọc:** Mỗi ô chỉ đúng khi giữ nguyên **giả định** ở cột cuối; không phải mọi cấu trúc đều có cùng một ý nghĩa “truy cập” hoặc “tìm kiếm”. Ký hiệu **không thuộc ADT** nghĩa là giao diện trừu tượng không cam kết thao tác đó, dù cách cài cụ thể có thể cung cấp thêm.

| Cấu trúc | Truy cập | Tìm kiếm | Chèn | Xóa | Duyệt | Giả định |
| --- | --- | --- | --- | --- | --- | --- |
| Mảng động | O(1) theo chỉ số | O(n) tìm giá trị | O(1) khấu hao cuối; O(n) giữa | O(1) cuối; O(n) giữa | O(n) | Giữ thứ tự khi chèn/xóa giữa |
| Singly linked list | O(n) theo chỉ số | O(n) | O(1) đầu/sau nút đã biết | O(1) đầu/nút có prev đã biết; O(n) tìm rồi xóa | O(n) | Có tham chiếu cần thiết |
| Stack | O(1) xem đỉnh | Không thuộc ADT | O(1) khấu hao push bằng mảng động | O(1) pop cuối | O(n) nếu cho phép | Chỉ thao tác LIFO |
| Queue | O(1) xem đầu | Không thuộc ADT | O(1) enqueue bằng deque | O(1) dequeue bằng deque | O(n) nếu cho phép | Chỉ thao tác FIFO |
| Hash map | O(1) kỳ vọng theo khóa | O(1) kỳ vọng theo khóa; O(n) theo giá trị | O(1) kỳ vọng/khấu hao | O(1) kỳ vọng | O(n) điển hình | Hàm băm tốt và hệ số tải được quản lý |
| BST cân bằng | O(log n) theo khóa | O(log n) theo khóa | O(log n) | O(log n) | O(n) | Duy trì cân bằng |
| Binary heap | O(1) xem cực trị | O(n) tìm bất kỳ | O(log n) | O(log n) xóa gốc; tìm rồi xóa tùy ý O(n) | O(n) | Không sắp xếp hoàn toàn |
| Đồ thị danh sách kề | O(deg(u)) kiểm tra cạnh | O(V + E) khám phá toàn đồ thị | O(1) khấu hao thêm cạnh không kiểm tra trùng | O(deg(u)) xóa cạnh | O(V + E) | Láng giềng lưu dạng danh sách |

Với **mảng**, truy cập theo chỉ số và tìm theo giá trị là hai phép khác nhau. Với **BST** và **hash map**, truy cập/tìm theo khóa gần như là cùng một phép. Với **stack**, “chèn” chỉ là push theo vị trí được phép; với **đồ thị**, “chèn” có thể mang nghĩa thêm đỉnh hoặc thêm cạnh. Vì vậy, đừng chọn cấu trúc chỉ bằng cách so sánh các con số trong bảng nếu chưa thống nhất đặc tả.

## 12. Tính chi phí theo tải công việc thực tế

Nếu một ứng dụng phát sinh nhiều kiểu thao tác, có thể mô hình hóa tổng chi phí:

\[
T_{\text{tổng}}\approx
q_a T_a + q_s T_s + q_i T_i + q_d T_d + q_t T_t
\]

Trong đó mỗi \(q\) là **số lần** thao tác truy cập, tìm kiếm, chèn, xóa hoặc duyệt xuất hiện, còn mỗi \(T\) là **chi phí của một lần**. Đây là mô hình so sánh, không phải thời gian tính bằng giây. Cũng phải cộng chi phí xây dựng, duy trì chỉ mục và bộ nhớ nếu ứng dụng dùng nhiều cấu trúc cùng lúc.

### Tình huống A — Truy cập theo chỉ số và duyệt thường xuyên

Một công cụ phân tích dữ liệu liên tục đọc bản ghi ở chỉ số i, duyệt tuần tự, rất ít chèn ở giữa. **Mảng động** thường hợp lý nhờ truy cập O(1), duyệt O(n) và tính cục bộ bộ nhớ. Linked list có thể làm mỗi lần lấy phần tử thứ i tốn O(n).

### Tình huống B — Tra cứu theo mã định danh

Kho hàng có 100.000 sản phẩm, mỗi ngày cần tra cứu **product_id** rất nhiều lần. **Hash map** có tra cứu kỳ vọng O(1) theo khóa, tốt hơn quét dãy O(n) mỗi lần trong điều kiện giả định phù hợp. Nếu cần truy vấn khoảng theo khóa, cân nhắc **cây tìm kiếm cân bằng** hoặc chỉ mục bổ sung.

### Tình huống C — Luôn lấy công việc khẩn cấp nhất

Hàng nghìn công việc được thêm liên tục, hệ thống phải lấy công việc có độ ưu tiên tốt nhất. **Heap** thực hiện xem gốc O(1), chèn/xóa gốc O(log n). Khi cần tìm trạng thái theo **job_id**, có thể kết hợp hash map. Khi công việc phụ thuộc nhau, cần cấu trúc đồ thị và thuật toán phù hợp.

### Tình huống D — Duyệt mạng phụ thuộc

Một hệ thống có nhiều dịch vụ và quan hệ phụ thuộc, cần duyệt tất cả dịch vụ bị ảnh hưởng khi một dịch vụ gặp lỗi. **Đồ thị** biểu diễn quan hệ nhiều-nhiều. Danh sách kề thường tiết kiệm bộ nhớ khi E nhỏ so với V²; BFS/DFS cho phép duyệt vùng liên quan theo số đỉnh/cạnh thực sự được thăm.

## 13. Thực hành: đếm công việc thay vì chỉ đo đồng hồ

Đo thời gian trên dữ liệu nhỏ có thể nhiễu bởi runtime, cấp phát và cache. Trước hết hãy **đếm số phần tử phải dời** khi chèn/xóa trong mảng:

~~~python
def moved_when_insert(n, i):
    """Số phần tử phải dời khi chèn tại i."""
    assert 0 <= i <= n
    return n - i

def moved_when_delete(n, i):
    """Số phần tử phải dời khi xóa tại i."""
    assert 0 <= i < n
    return n - i - 1

for n in (10, 100, 1000):
    print(
        n,
        moved_when_insert(n, 0),  # Chèn đầu: n lần dời
        moved_when_insert(n, n),  # Chèn cuối: 0 lần dời
        moved_when_delete(n, 0),  # Xóa đầu: n - 1 lần dời
    )
~~~

Khi n tăng gấp 10, công việc dịch chuyển khi chèn/xóa đầu tăng xấp xỉ gấp 10. Đó là cách trực quan nhận ra O(n). Đoạn mã chỉ đếm chi phí **dời phần tử**, chưa tính một lần cấp phát lại của mảng động. Hãy thử sửa yêu cầu thành “xóa không cần giữ thứ tự” và giải thích vì sao số lần dời có thể giảm còn hằng số.

## 14. Bài tập vận dụng

**Bài 1 — Phân biệt truy cập và tìm kiếm.** Với mảng chưa sắp xếp n phần tử, so sánh: đọc phần tử tại chỉ số 7; tìm phần tử có giá trị 7; chèn vào chỉ số 7; xóa phần tử cuối; duyệt toàn bộ. *Gợi ý đáp án:* O(1), O(n) xấu nhất, O(n) xấu nhất, O(1) thường gặp và O(n).

**Bài 2 — Linked list có/không có tail.** So sánh thêm cuối với tail, thêm cuối khi chỉ có head, xóa đầu và xóa cuối danh sách liên kết đơn. *Gợi ý:* O(1), O(n), O(1), O(n) nếu không có con trỏ tới nút ngay trước tail.

**Bài 3 — Queue.** Vì sao việc xử lý n yêu cầu FIFO bằng cách xóa đầu Python list có thể kém nhiều so với dùng deque? *Gợi ý:* Phải dịch hàng loạt phần tử sau mỗi lần xóa đầu list.

**Bài 4 — Hash, BST hay heap?** Chọn cấu trúc chính cho: (a) tìm hồ sơ bằng ID; (b) duyệt các khóa tăng dần và lọc theo khoảng; (c) liên tục lấy tác vụ ưu tiên nhất. *Gợi ý:* hash map, BST cân bằng, heap.

**Bài 5 — Đồ thị.** Với V = 5.000 đỉnh và E = 8.000 cạnh, so sánh bộ nhớ danh sách kề với ma trận kề, chi phí tìm láng giềng và duyệt BFS. *Gợi ý:* O(V + E) so với O(V²) bộ nhớ; BFS dùng danh sách kề O(V + E), ma trận kề O(V²) nếu duyệt toàn đồ thị.

**Bài 6 — Khấu hao.** Một lần thêm cuối mảng động có thể sao chép n phần tử. Vì sao vẫn được nói chi phí O(1) khấu hao cho mỗi lần append trên một chuỗi n lần chèn khi chính sách tăng dung lượng phù hợp? *Gợi ý:* Tổng số phần tử sao chép trên toàn chuỗi là O(n) với chính sách mở rộng theo hệ số, dù một lần riêng lẻ có thể O(n).

## 15. Checklist đánh giá chi phí

1. **Đã thống nhất thao tác chưa?** Truy cập theo chỉ số khác tra cứu theo khóa; xóa theo giá trị khác xóa khi đã có nút.
2. **Có phải tìm vị trí trước khi chèn/xóa không?** Không được bỏ quên chi phí tìm của linked list hoặc heap.
3. **Cần giữ thứ tự không?** Điều này quyết định có phải dịch phần tử hay cần chỉ mục có thứ tự.
4. **Đang nói worst case, kỳ vọng hay khấu hao?** Nêu rõ với mảng động và bảng băm.
5. **Bộ nhớ lưu trữ và phụ trợ ra sao?** Cân nhắc ô trống, con trỏ, stack đệ quy, ma trận O(V²), kết quả sao chép.
6. **Dữ liệu có trường hợp bất lợi nào?** BST lệch, hash collision, đồ thị dày, khóa quá dài, tải cập nhật lớn.
7. **Có cấu trúc phụ trợ phải đồng bộ không?** Hash map kết hợp heap, linked list, cây hoặc đồ thị đều có chi phí cập nhật chỉ mục.
8. **Bất biến còn đúng sau thao tác không?** Độ phức tạp đẹp không có giá trị nếu thứ tự BST, liên kết, heap property hoặc số lượng phần tử bị phá vỡ.

**Kết luận:** Độ phức tạp của **truy cập, tìm kiếm, chèn, xóa và duyệt** phải luôn được gắn với **đặc tả**, **cấu trúc và cách cài đặt**, **loại chi phí** và **mức sử dụng bộ nhớ**. Bảng Big-O là công cụ lý giải và dự đoán khả năng mở rộng; quyết định cuối cùng cần dựa vào kiểu truy vấn thực tế, tần suất thao tác, bất biến và giới hạn tài nguyên.
