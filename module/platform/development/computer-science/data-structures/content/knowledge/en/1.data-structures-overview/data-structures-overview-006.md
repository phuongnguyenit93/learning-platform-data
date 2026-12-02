# Cấu trúc tĩnh, động, khả biến và bất biến

Trong học phần **Cấu trúc dữ liệu (COMPUTER_SCIENCE_DATA_STRUCTURES)**, việc chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hay đồ thị không chỉ phụ thuộc vào thao tác tìm kiếm hoặc chèn/xóa. Hai câu hỏi nền tảng khác cũng ảnh hưởng trực tiếp đến thiết kế: **kích thước cấu trúc có thể thay đổi như thế nào** và **trạng thái đã tạo có được sửa tại chỗ hay không**.

Bài này phân biệt bốn khái niệm thường dễ bị trộn lẫn: *tĩnh* (static), *động* (dynamic), *khả biến* (mutable) và *bất biến* (immutable). Từ đó, ta phân tích bất biến dữ liệu (*invariant*), chi phí thời gian/bộ nhớ và các tình huống lựa chọn cấu trúc phù hợp.

## 1. Hai trục phân loại độc lập

### 1.1. Tĩnh và động: khả năng thay đổi quy mô

- **Cấu trúc có kích thước cố định (tĩnh theo kích thước):** số vị trí chứa phần tử hoặc dung lượng tối đa của một đối tượng được xác định khi đối tượng được tạo và không tự mở rộng. Muốn chứa nhiều hơn, thường phải tạo vùng lưu trữ hoặc đối tượng khác.
- **Cấu trúc động:** số phần tử có thể tăng hoặc giảm trong lúc chương trình chạy. Cấu trúc có thể cấp phát/giải phóng nút, hoặc thay một vùng lưu trữ cũ bằng vùng lớn hơn khi cần.

Ví dụ, một mảng khai báo `int a[8]` trong C có tám ô; dù thay giá trị từng ô, nó vẫn có độ dài cố định. Một danh sách liên kết có thể thêm nút mới mà không cần dời toàn bộ các nút đang có. Một *dynamic array* như `list` của Python có thể tăng độ dài, nhưng khi hết sức chứa của bộ đệm nội bộ, nó có thể phải cấp phát lại và sao chép các tham chiếu.

**Phân biệt quan trọng:** “tĩnh/động” có nhiều nghĩa tùy ngữ cảnh. *Static allocation* và *dynamic allocation* nói về cách cấp phát bộ nhớ; *static array* và *dynamic array* thường nói về kích thước có thể thay đổi hay không. Một mảng có độ dài cố định vẫn có thể được cấp phát trên vùng nhớ động (*heap memory*). Đừng suy ra “cấp phát trên heap” thì cấu trúc nhất định co giãn được; **heap memory** cũng là khái niệm khác với **heap** — cấu trúc dữ liệu dùng trong hàng đợi ưu tiên.

### 1.2. Khả biến và bất biến: có thay đổi trạng thái cũ không?

- **Khả biến (mutable):** một đối tượng có thể được sửa *tại chỗ*, chẳng hạn gán lại phần tử, thêm hoặc xóa phần tử. Những tham chiếu khác trỏ đến cùng đối tượng sẽ quan sát được thay đổi.
- **Bất biến (immutable):** sau khi tạo, trạng thái được xem là không thay đổi. Thao tác “cập nhật” phải tạo ra **phiên bản/giá trị mới**, còn phiên bản cũ giữ nguyên.

Ví dụ: danh sách Python `[1, 2]` có thể `append(3)`; tuple `(1, 2)` không thể gán lại `tuple[0]`. Tuy nhiên, một tuple chứa danh sách vẫn có thể quan sát thấy thay đổi trong danh sách lồng bên trong: bất biến của **vỏ ngoài** chưa chắc là bất biến *sâu* của toàn bộ đồ thị đối tượng.

**Tĩnh không đồng nghĩa bất biến; động không đồng nghĩa khả biến.** Một mảng cố định vẫn sửa được phần tử. Ngược lại, một danh sách liên kết bất biến có thể tạo phiên bản dài hơn bằng cách thêm nút mới trỏ đến đuôi cũ.

### 1.3. Ma trận bốn trường hợp

| Quy mô của cấu trúc | Khả biến | Bất biến |
|---|---|---|
| **Cố định** | Mảng `int a[8]` trong C: luôn tám ô nhưng có thể thay giá trị từng ô. | Tuple Python gồm các giá trị bất biến: mỗi tuple giữ nguyên số phần tử và các tham chiếu trong nó. |
| **Thay đổi được** | `list` Python, `ArrayList` Java, danh sách liên kết hoặc bảng băm có API thêm/xóa. | Danh sách liên kết bền vững (*persistent list*), vector bất biến: tạo phiên bản với số phần tử khác nhau mà vẫn giữ phiên bản cũ. |

Tính “động” ở cột bất biến mô tả **độ dài của các phiên bản trong một chuỗi thao tác**. Bản thân từng phiên bản bất biến không đổi độ dài sau khi tạo.

## 2. Kích thước (size), sức chứa (capacity) và bất biến cấu trúc

Hai số đo rất dễ nhầm trong cấu trúc mảng:

- **`size` / `length`:** số phần tử đang được sử dụng.
- **`capacity`:** số ô có thể chứa ngay mà chưa cần cấp phát lại bộ đệm.

Một mảng động thường duy trì bất biến:

```text
0 <= size <= capacity
Các vị trí [0, size) chứa phần tử hợp lệ.
Vùng [size, capacity) chưa thuộc dãy phần tử logic.
```

Ví dụ giả định bộ đệm có `capacity = 4` và `size = 3`:

```text
Chỉ số:     0     1     2     3
Bộ đệm:   [ A ] [ B ] [ C ] [ - ]
            \___________/
             3 phần tử logic
```

Thêm `D` chỉ cần sử dụng ô trống. Khi thêm `E`, nếu bộ đệm đã đầy, cấu trúc phải xin bộ đệm mới (ví dụ sức chứa 8), sao chép bốn phần tử rồi ghi thêm `E`. Đây là mô hình minh họa; **mức tăng capacity cụ thể phụ thuộc cách triển khai và ngôn ngữ**, không phải mọi `list` đều tăng gấp đôi.

Nếu tăng sức chứa theo hệ số lớn hơn 1, chi phí sao chép của nhiều lần mở rộng được phân bổ trên nhiều lần `append`, cho độ phức tạp **O(1) trung bình khấu hao (amortized)** mỗi lần thêm cuối dãy. Nhưng một lần riêng lẻ trúng thời điểm mở rộng vẫn có thể tốn **O(n)**. Ngược lại, chèn tại đầu mảng động thường phải dịch chuyển khoảng `n` phần tử, nên có độ phức tạp O(n) ngay cả khi còn ô trống.

Với danh sách liên kết đơn, mỗi nút chứa dữ liệu và tham chiếu `next`. Thêm ở đầu có thể O(1) mà không dời các nút khác, nhưng tìm phần tử thứ `i` cần đi theo liên kết từ đầu, thường O(n). Đây là ví dụ điển hình của việc đánh đổi khả năng mở rộng và truy cập ngẫu nhiên.

## 3. Khả biến, tham chiếu dùng chung và bản sao

Xét đoạn Python:

```python
items = ["A", "B"]
alias = items           # Cả hai tên trỏ cùng một danh sách.

items[0] = "X"
items.append("C")

print(alias)            # ['X', 'B', 'C']
print(alias is items)   # True
```

Thay đổi `items` làm `alias` thấy dữ liệu mới. Điều này rất hữu ích khi nhiều thành phần chủ ý chia sẻ một trạng thái; nhưng nếu code tưởng `alias` là “ảnh chụp tại thời điểm cũ”, lỗi có thể khó phát hiện.

Sao chép danh sách là một lựa chọn khác:

```python
items = [["A"], ["B"]]
snapshot = items.copy()      # Chỉ sao chép danh sách ngoài.

items.append(["C"])
print(len(snapshot))         # 2: thêm ở tầng ngoài không ảnh hưởng.

items[0].append("X")
print(snapshot[0])           # ['A', 'X']: đối tượng lồng trong vẫn dùng chung.
```

`list.copy()` chỉ tạo **bản sao nông (shallow copy)**. Nếu muốn trạng thái cũ không thể bị sửa gián tiếp, cần xét từng phần tử lồng bên trong và chọn sao chép sâu có kiểm soát hoặc dùng các giá trị bất biến ở mọi cấp cần thiết.

Cùng bài toán với tuple bất biến chứa chuỗi:

```python
before = ("A", "B")
after = before + ("C",)      # Tạo một tuple mới.

print(before)                # ('A', 'B')
print(after)                 # ('A', 'B', 'C')
print(before is after)       # False
```

`before` vẫn có thể được lưu làm trạng thái trước thao tác. Tuy nhiên, nối tuple dài `n` phần tử thường phải tạo và chép khoảng `n` tham chiếu: **O(n) thời gian và O(n) bộ nhớ mới**. “Bất biến” không tự động bảo đảm rẻ hơn hay nhanh hơn.

Lưu ý thêm: việc gán tên khác (`x = new_value`) là **gán lại biến/tham chiếu**, không phải sửa trạng thái bên trong đối tượng cũ. Tương tự, `const` trong JavaScript ngăn gán lại *binding* nhưng không mặc nhiên làm mảng hay object được tham chiếu trở thành bất biến.

## 4. Cấu trúc bất biến bền vững và chia sẻ cấu trúc

Nếu cứ sao chép toàn bộ dữ liệu mỗi lần sửa, các cấu trúc bất biến lớn sẽ tốn thời gian và bộ nhớ. Một cách tổ chức khác là **persistent data structure** (*cấu trúc dữ liệu bền vững*): sau một cập nhật, cả phiên bản cũ và phiên bản mới vẫn dùng được; những phần không đổi có thể **chia sẻ cấu trúc**.

Ví dụ danh sách liên kết đơn bất biến:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Node:
    value: str
    next: "Node | None" = None

old = Node("B", Node("C"))
new = Node("A", old)      # A -> B -> C; old vẫn là B -> C.

assert old.value == "B"
assert new.next is old    # Hai phiên bản chia sẻ toàn bộ đuôi cũ.
```

Trong ví dụ này, thêm đầu danh sách mới tốn **O(1) thời gian và O(1) bộ nhớ bổ sung**, vì chỉ tạo một nút. Không có nút cũ nào bị sửa. Khi muốn thay nút ở sâu trong danh sách liên kết đơn, thường phải tạo lại đoạn đường đi đến nút đó, chi phí O(k) nếu nút ở vị trí `k` tính từ đầu.

Ý tưởng tương tự áp dụng cho một số cấu trúc cây cân bằng, vector bền vững và bản đồ băm dựa trên trie: phiên bản mới sao chép các nút nằm trên đường cập nhật nhưng chia sẻ các nhánh còn lại. Với **cây cân bằng** có chiều cao O(log n), một cập nhật có thể cần O(log n) nút mới thay vì sao chép toàn bộ `n` phần tử. Chi phí chính xác tùy cấu trúc, thao tác và triển khai.

Cần phân biệt hai tính từ:

- **Immutable:** trạng thái của một phiên bản không sửa tại chỗ.
- **Persistent:** các phiên bản trước vẫn truy cập được sau khi tạo phiên bản mới, thường nhờ chia sẻ cấu trúc để hiệu quả.

Một tuple là bất biến, nhưng việc nối hai tuple trong Python không tự động có cơ chế chia sẻ cấu trúc như danh sách liên kết bền vững ở trên.

## 5. So sánh độ phức tạp và chi phí bộ nhớ

Bảng sau giả định cấu trúc được triển khai theo cách phổ biến, `n` là số phần tử hiện có. Các giá trị O(1) hoặc O(log n) của thao tác cập nhật được nêu kèm điều kiện tương ứng.

| Cấu trúc và thao tác | Thời gian | Bộ nhớ bổ sung mỗi thao tác | Lưu ý |
|---|---:|---:|---|
| Mảng cố định: đọc/ghi phần tử tại chỉ số hợp lệ | O(1) | O(1) | Không tự tăng số ô; ghi tại chỉ số chỉ áp dụng nếu khả biến. |
| Mảng động khả biến: đọc theo chỉ số | O(1) | O(1) | Bộ đệm liên tiếp hỗ trợ truy cập ngẫu nhiên. |
| Mảng động khả biến: thêm cuối | O(1) khấu hao; O(n) khi mở rộng | O(1) thông thường; O(n) lúc mở rộng | Có thể giữ capacity lớn hơn size để tránh cấp phát liên tục. |
| Mảng động khả biến: chèn/xóa ở đầu hoặc giữa | O(n) | O(1) phụ trợ trong trường hợp không phải mở rộng | Phải dịch chuyển nhiều phần tử. |
| Danh sách liên kết đơn khả biến: thêm/xóa đầu | O(1) | O(1) khi thêm, không tính quản lý bộ nhớ | Truy cập phần tử theo chỉ số là O(n). |
| Tuple phẳng bất biến: tạo bản mới bằng nối/thay một vị trí | O(n) | O(n) | Tạo vùng lưu trữ mới cho các tham chiếu. |
| Danh sách liên kết đơn bền vững: thêm đầu | O(1) | O(1) | Chia sẻ phần đuôi cũ; giữ các phiên bản lâu sẽ giữ các nút liên quan trong bộ nhớ. |
| Cây tìm kiếm cân bằng bền vững: sửa theo khóa | O(log n) | O(log n) | Giả định cây cân bằng và sao chép đường đi; chi phí thực tế tùy triển khai. |

Từ bảng, không thể kết luận “động luôn tốt hơn tĩnh” hoặc “bất biến luôn chậm hơn khả biến”. Việc truy cập, chèn/xóa, bản sao lịch sử, khuôn dạng dữ liệu và tần suất cập nhật quyết định cấu trúc nào phù hợp.

### 5.1. Những chi phí ngoài Big-O

- **Tính cục bộ bộ nhớ:** phần tử của mảng thường nằm gần nhau trong bộ đệm, tận dụng cache tốt; nút danh sách liên kết có thể nằm rải rác và cần thêm con trỏ.
- **Phân mảnh và cấp phát:** cấp phát nhiều nút nhỏ hoặc nhiều phiên bản mới tạo thêm chi phí của bộ cấp phát và bộ thu gom rác (nếu có).
- **Bộ nhớ dự phòng:** mảng động có thể giữ các ô `capacity - size` chưa sử dụng để việc thêm cuối nhanh hơn.
- **Tham chiếu giữ lại:** cấu trúc bền vững có thể chia sẻ nút hiệu quả, nhưng giữ nhiều phiên bản cũ cũng ngăn giải phóng các nút mà chúng còn tham chiếu.
- **Tính dễ dự đoán:** một bộ đệm cố định thường cho giới hạn dung lượng rõ ràng; mảng động có thể phát sinh một lần cấp phát lại tốn thời gian trong thao tác cụ thể.
- **Đồng thời:** đối tượng bất biến giúp tránh lỗi do nhiều luồng sửa cùng một đối tượng, nhưng không tự giải quyết mọi vấn đề đồng bộ khi nhiều luồng cùng quyết định phiên bản mới nào là phiên bản hiện hành.

## 6. Bất biến dữ liệu (invariant) không phải là bất biến đối tượng (immutability)

Hai thuật ngữ tiếng Việt dễ giống nhau nhưng giải quyết hai việc khác nhau:

- **Invariant (điều kiện bất biến):** một mệnh đề phải đúng ở các thời điểm xác định của thuật toán, thường là trước và sau mỗi thao tác công khai.
- **Immutability (tính bất biến của đối tượng):** trạng thái của đối tượng không đổi sau khi tạo.

Một cấu trúc **khả biến** hoàn toàn có thể và cần duy trì **invariant**. Ví dụ với queue triển khai bằng mảng vòng dung lượng `C`, bất biến có thể là `0 <= size <= C` và vị trí chèn tiếp theo được xác định bởi `(head + size) % C`. Thao tác `enqueue` thay đổi `size` và phần tử chứa, nhưng phải giữ các điều kiện đó đúng sau khi kết thúc.

Một số bất biến hay gặp khi học các cấu trúc dữ liệu:

| Cấu trúc | Ví dụ invariant cần giữ |
|---|---|
| Mảng động | `0 <= size <= capacity`; các vị trí đang dùng nằm trong phạm vi hợp lệ. |
| Danh sách liên kết đơn | Con trỏ `head` dẫn đến đúng chuỗi nút, nút cuối có `next = None` nếu không dùng sentinel/cấu trúc vòng. |
| Stack | `pop` lấy phần tử được `push` vào gần nhất trong số những phần tử chưa lấy ra (LIFO). |
| Queue | `dequeue` lấy phần tử còn lại được `enqueue` sớm nhất (FIFO). |
| Bảng băm | Khóa được tra cứu ở vị trí hoặc chuỗi xung đột phù hợp quy tắc băm và chiến lược xử lý va chạm. |
| Cây tìm kiếm nhị phân | Mọi khóa trong nhánh trái nhỏ hơn nút và mọi khóa trong nhánh phải lớn hơn nút, với chính sách khóa trùng được xác định rõ. |
| Heap nhị phân tối thiểu (*min-heap*) | Giá trị cha không lớn hơn giá trị mỗi con; cây thỏa dạng gần hoàn chỉnh khi biểu diễn bằng mảng. |
| Đồ thị | Cấu trúc cạnh phải thống nhất với lựa chọn đồ thị có hướng/vô hướng; nếu lưu vô hướng bằng hai danh sách kề thì cạnh `u—v` xuất hiện từ cả hai phía. |

Một API thao tác khả biến có thể thực hiện nhiều bước trung gian làm một invariant tạm thời chưa đúng; điều thiết yếu là khôi phục invariant trước khi trả quyền điều khiển cho người gọi, hoặc dùng cơ chế đồng bộ khi đối tượng được chia sẻ đồng thời.

## 7. Chọn cách tổ chức qua bài toán thực tế

### 7.1. Bộ đệm 60 giá trị cảm biến gần nhất

Hệ thống chỉ cần tối đa 60 mẫu mới nhất. **Bộ đệm vòng có capacity cố định, khả biến** thường phù hợp: ghi đè vị trí cũ khi đầy, thời gian cập nhật O(1), giới hạn bộ nhớ rõ ràng. Không nhất thiết dùng danh sách động tăng mãi theo thời gian.

### 7.2. Hàng đợi yêu cầu dịch vụ

Số yêu cầu đang chờ biến động theo lưu lượng. Một **queue động, khả biến** có thể thêm ở cuối và lấy ở đầu hiệu quả, ví dụ triển khai bằng deque hoặc danh sách liên kết với con trỏ đầu/cuối. Chọn mảng động rồi xóa phần tử đầu bằng cách dịch cả dãy có thể gây O(n) mỗi lần lấy.

Nếu hệ thống cần giới hạn số việc chờ để kiểm soát tải, **queue dung lượng cố định** cũng có thể là thiết kế đúng; khi đầy phải có chính sách từ chối, chờ hoặc loại bỏ rõ ràng.

### 7.3. Hoàn tác trong trình biên tập

Mỗi lần chỉnh sửa cần giữ được phiên bản cũ để `undo`/`redo`. **Cấu trúc bất biến bền vững** phù hợp khi các phiên bản chia sẻ phần lớn nội dung: sửa một nhánh tạo nút mới trên đường đi, phần còn lại dùng lại. Nếu chỉ dùng mảng khả biến, cần ghi lịch sử thao tác hoặc tạo bản sao riêng để bảo toàn trạng thái cũ. Lưu mọi bản chụp đầy đủ có thể tốn O(n) bộ nhớ cho mỗi phiên bản.

### 7.4. Đồ thị quan hệ thường xuyên thay đổi

Ứng dụng thường xuyên thêm/xóa đỉnh và cạnh có thể dùng **danh sách kề khả biến** để thao tác nhanh và hạn chế tạo bản sao. Nếu hệ thống cần xử lý song song nhiều ảnh chụp nhất quán tại các thời điểm khác nhau, đồ thị bất biến hoặc cơ chế snapshot/phiên bản có thể hợp lý hơn; đổi lại cần xem xét chi phí duy trì phiên bản và thu hồi bộ nhớ.

### 7.5. Bảng dữ liệu được đọc nhiều, cập nhật ít

Một bảng tra cứu hình thành một lần rồi phục vụ hàng triệu lượt đọc có thể chọn biểu diễn **bất biến** để người dùng không vô tình sửa dữ liệu chung. Dạng lưu trữ liên tục, bảng băm hoặc cây được lựa chọn tiếp theo dựa trên thao tác: truy cập theo chỉ số, tra khóa, duyệt theo thứ tự, hay truy vấn khoảng. “Bất biến” là quyết định về trạng thái, không thay thế cho quyết định về cấu trúc tra cứu.

## 8. Quy trình ra quyết định

Khi gặp bài toán mới, hãy trả lời theo thứ tự:

1. **Có biết giới hạn số phần tử không?** Nếu giới hạn cố định và nhỏ, ưu tiên kiểm tra khả năng dùng bộ đệm cố định. Nếu số phần tử biến động hoặc không biết giới hạn, xem cấu trúc động.
2. **Truy cập theo chỉ số hay thêm/xóa ở đâu?** Mảng thường tốt cho truy cập ngẫu nhiên; danh sách liên kết tốt cho một số thay đổi con trỏ khi đã có vị trí; queue, stack, heap, hash table, tree và graph giải quyết những kiểu truy vấn khác nhau.
3. **Có cần giữ phiên bản cũ không?** Nếu cần hoàn tác, so sánh trạng thái, chia sẻ snapshot hoặc xử lý đồng thời dễ kiểm soát, xét cách tổ chức bất biến/bền vững.
4. **Ai nắm tham chiếu đến dữ liệu?** Nếu nhiều thành phần cùng giữ tham chiếu đến đối tượng khả biến, định nghĩa rõ quyền thay đổi, cơ chế sao chép và cách đồng bộ.
5. **Chi phí nào quan trọng nhất?** So sánh thời gian trung bình, trường hợp xấu nhất, bộ nhớ bổ sung, độ trễ cấp phát lại, khả năng tận dụng cache và độ phức tạp mã nguồn.
6. **Invariant nào phải được bảo toàn?** Viết điều kiện về `size`, liên kết, thứ tự, khóa, cây hoặc cạnh trước khi triển khai các thao tác thay đổi cấu trúc.

Đừng dùng nhãn “tĩnh”, “động”, “khả biến” hay “bất biến” làm đáp án thay cho đo đạc. Chúng là hai trục phân loại giúp thu hẹp lựa chọn, còn tính đúng đắn và hiệu năng phụ thuộc thao tác thực tế.

## 9. Tự kiểm tra kiến thức

**Câu 1.** Mảng có 100 ô được tạo khi chương trình chạy và có thể gán lại giá trị ở từng ô. Nó có nhất thiết là cấu trúc động không?

**Đáp án:** Không. Nếu độ dài luôn là 100 ô thì nó cố định theo kích thước dù được cấp phát lúc chạy; việc gán lại phần tử cho biết nó khả biến.

**Câu 2.** Vì sao một lần `append` vào mảng động có thể O(n), trong khi ta vẫn nói thêm cuối có O(1) khấu hao?

**Đáp án:** Lần mở rộng bộ đệm có thể phải sao chép `n` phần tử. Khi capacity được tăng theo chiến lược phù hợp, những lần sao chép hiếm đó được phân bổ trên nhiều lần thêm, khiến chi phí bình quân khấu hao là O(1).

**Câu 3.** Một tuple Python chứa `([1, 2],)` có hoàn toàn bất biến không?

**Đáp án:** Tuple không cho thay tham chiếu phần tử thứ nhất, nhưng có thể sửa danh sách mà nó tham chiếu. Đó là bất biến nông; đối tượng lồng trong vẫn khả biến.

**Câu 4.** Trong danh sách liên kết bất biến, thêm một nút vào đầu có buộc sao chép toàn bộ các nút cũ không?

**Đáp án:** Không. Nút mới có thể trỏ tới đầu cũ và chia sẻ cả đuôi, mất O(1) thời gian và bộ nhớ bổ sung. Việc cập nhật một nút ở sâu bên trong thì có thể phải sao chép đường đi đến nút đó.

**Câu 5.** “Queue giữ nguyên quy tắc FIFO” có nghĩa queue là đối tượng bất biến không?

**Đáp án:** Không. FIFO là **invariant/hành vi** của cấu trúc queue. Một queue khả biến vẫn có thể thêm và lấy phần tử trong khi duy trì quy tắc FIFO.

## Ghi nhớ

- **Tĩnh/động** trả lời: *quy mô hoặc khả năng chứa phần tử có thể thay đổi thế nào?*
- **Khả biến/bất biến** trả lời: *trạng thái của một phiên bản có được sửa tại chỗ không?*
- **Invariant** là điều kiện đúng mà thao tác phải bảo toàn, kể cả với cấu trúc khả biến.
- **Persistent data structure** cho phép giữ phiên bản cũ; chia sẻ cấu trúc giúp giảm chi phí tạo phiên bản mới trong nhiều trường hợp.
- Chọn cấu trúc dựa trên thao tác cần tối ưu, ràng buộc bộ nhớ và yêu cầu quản lý trạng thái, rồi kiểm chứng bằng độ phức tạp và phép đo phù hợp.
